import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from supervisor.telemetria import LeitorTelemetria, TelemetriaInvalida


class TestLeitorTelemetria(unittest.TestCase):
    def setUp(self):
        self.diretorio = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.caminho = self.diretorio / "telemetria.json"
        self.instante = datetime(2026, 12, 3, 12, tzinfo=timezone.utc)
        self.agora = self.instante
        self.leitor = LeitorTelemetria(self.diretorio, relogio=lambda: self.agora)
        self.dados = {
            "versao": 1,
            "sessao": "sessao-teste",
            "ciclo": 2,
            "timestamp": "2026-12-03T12:00:00Z",
            "leituras": [
                {"tag": "LT-01", "tipo": "nivel", "unidade": "%", "status": "operando", "valor": 63.25},
                {"tag": "TT-01", "tipo": "temperatura", "unidade": "C", "status": "operando", "valor": 30},
            ],
            "atuadores": {"bomba": 0, "aquecedor": 100},
            "ultimo_comando": 0,
            "erro_comando": None,
            "motivo_seguro": None,
            "alarmes": [],
        }

    def gravar(self, dados):
        self.caminho.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")

    def test_usa_poo_dados_e_preserva_snapshot(self):
        self.dados["alarmes"] = [
            {"codigo": "NIVEL_BAIXO", "mensagem": "Atenção", "severidade": "aviso"}
        ]
        self.gravar(self.dados)
        with patch.dict(os.environ, {"POO_DADOS": str(self.diretorio)}):
            leitura = LeitorTelemetria(relogio=lambda: self.agora).ler()
        self.assertEqual(leitura.dados, self.dados)
        self.assertEqual(leitura.idade_segundos, 0)
        self.assertFalse(leitura.obsoleta)

    def test_falha_preserva_nulo_mesmo_apos_leitura_operacional(self):
        self.gravar(self.dados)
        self.assertEqual(self.leitor.ler().dados["leituras"][0]["valor"], 63.25)
        self.dados["leituras"][0].update(status="falha", valor=None)
        self.dados["leituras"][1]["valor"] = 0
        self.gravar(self.dados)
        leitura = self.leitor.ler()
        self.assertEqual(leitura.dados["leituras"], self.dados["leituras"])
        self.assertFalse(leitura.obsoleta)

    def test_limite_de_obsolescencia(self):
        self.gravar(self.dados)
        for segundos, obsoleta in [(179, False), (180, False), (180.001, True), (181, True)]:
            with self.subTest(segundos=segundos):
                self.agora = self.instante + timedelta(seconds=segundos)
                leitura = self.leitor.ler()
                self.assertAlmostEqual(leitura.idade_segundos, segundos)
                self.assertEqual(leitura.obsoleta, obsoleta)
                self.assertEqual(leitura.dados, self.dados)

    def test_timestamp_futuro(self):
        self.gravar(self.dados)
        self.agora = self.instante - timedelta(seconds=1)
        with self.assertRaisesRegex(TelemetriaInvalida, "futuro"):
            self.leitor.ler()

    def test_arquivo_ausente_ou_inacessivel(self):
        with self.assertRaises(FileNotFoundError):
            self.leitor.ler()
        self.caminho.mkdir()
        with self.assertRaises(IsADirectoryError):
            self.leitor.ler()

    def test_json_malformado_ou_utf8_invalido(self):
        for conteudo in (b"{", b"null", bytes([255]), b'{"extra":NaN}'):
            with self.subTest(conteudo=conteudo):
                self.caminho.write_bytes(conteudo)
                with self.assertRaises(TelemetriaInvalida):
                    self.leitor.ler()

    def test_campos_incorretos(self):
        for campo, valor in [
            ("versao", True), ("sessao", ""), ("ciclo", 0), ("ciclo", True),
            ("timestamp", "2026-12-03T12:00:00+00:00"),
            ("timestamp", "2026-02-30T12:00:00Z"),
            ("atuadores", {"bomba": True, "aquecedor": 100}),
            ("atuadores", {"bomba": 10}),
            ("ultimo_comando", -1), ("erro_comando", False),
            ("motivo_seguro", "desconhecido"), ("alarmes", {}),
            ("alarmes", [{"codigo": "A", "mensagem": "A", "severidade": 2}]),
        ]:
            with self.subTest(campo=campo, valor=valor):
                self.gravar({**self.dados, campo: valor})
                with self.assertRaises(TelemetriaInvalida):
                    self.leitor.ler()

    def test_campos_nulos_obrigatorios(self):
        for campo in ("erro_comando", "motivo_seguro"):
            with self.subTest(campo=campo):
                dados = self.dados.copy()
                del dados[campo]
                self.gravar(dados)
                with self.assertRaises(TelemetriaInvalida):
                    self.leitor.ler()

    def test_leituras_incorretas(self):
        nivel, temperatura = self.dados["leituras"]
        for leituras in [
            [nivel], [nivel, nivel], [None, temperatura],
            [{**nivel, "tag": "LT-02"}, temperatura],
            [{**nivel, "tipo": "temperatura"}, temperatura],
            [{**nivel, "unidade": "C"}, temperatura],
            [{**nivel, "valor": None}, temperatura],
            [{**nivel, "valor": -0.1}, temperatura],
            [{**nivel, "valor": 100.1}, temperatura],
            [{**nivel, "valor": float("inf")}, temperatura],
            [{**nivel, "status": "falha"}, temperatura],
            [{k: v for k, v in {**nivel, "status": "falha"}.items() if k != "valor"}, temperatura],
        ]:
            with self.subTest(leituras=leituras):
                self.gravar({**self.dados, "leituras": leituras})
                with self.assertRaises(TelemetriaInvalida):
                    self.leitor.ler()
