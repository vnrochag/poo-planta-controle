import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from supervisor.historico import RepositorioHistorico
from supervisor.telemetria import LeitorTelemetria


class TestRepositorioHistorico(unittest.TestCase):
    def setUp(self):
        self.diretorio = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.caminho = self.diretorio / "historico.sqlite3"
        self.arquivo = self.diretorio / "telemetria.json"
        self.leitor = LeitorTelemetria(
            self.diretorio,
            relogio=lambda: datetime(2026, 12, 3, 12, 1, tzinfo=timezone.utc),
        )
        self.repositorio = RepositorioHistorico(self.caminho)

    def leitura(self, sessao="sessao-A", ciclo=1, segundo=0, nivel=63.25):
        dados = {
            "versao": 1,
            "sessao": sessao,
            "ciclo": ciclo,
            "timestamp": f"2026-12-03T12:00:{segundo:02d}Z",
            "leituras": [
                {"tag": "LT-01", "tipo": "nivel", "unidade": "%", "valor": nivel,
                 "status": "falha" if nivel is None else "operando"},
                {"tag": "TT-01", "tipo": "temperatura", "unidade": "C", "valor": 18,
                 "status": "operando"},
            ],
            "atuadores": {"bomba": 0, "aquecedor": 70},
            "ultimo_comando": 3,
            "erro_comando": None,
            "motivo_seguro": None,
            "alarmes": [
                {"codigo": "TEMP_BAIXA", "mensagem": "Temperatura abaixo de 22 °C",
                 "severidade": "aviso"}
            ],
        }
        self.arquivo.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
        return self.leitor.ler()

    def test_banco_vazio(self):
        self.assertEqual(self.repositorio.listar(), [])

    def test_reabre_banco_preservando_snapshot_e_nulo(self):
        leitura = self.leitura(nivel=None)
        self.assertTrue(self.repositorio.registrar(leitura))
        reaberto = RepositorioHistorico(self.caminho)
        self.assertEqual(reaberto.listar(), [leitura.dados])
        self.assertIsNone(reaberto.listar()[0]["leituras"][0]["valor"])

    def test_deduplica_sem_sobrescrever(self):
        original = self.leitura()
        self.assertTrue(self.repositorio.registrar(original))
        self.assertFalse(self.repositorio.registrar(original))
        alterada = self.leitura(segundo=1, nivel=90)
        self.assertFalse(self.repositorio.registrar(alterada))
        self.assertEqual(self.repositorio.listar(), [original.dados])

    def test_sessoes_distintas_com_o_mesmo_ciclo(self):
        primeira = self.leitura(sessao="sessao-A")
        segunda = self.leitura(sessao="sessão 'B'; --")
        self.assertTrue(self.repositorio.registrar(primeira))
        self.assertTrue(self.repositorio.registrar(segunda))
        self.assertEqual(self.repositorio.listar(), [primeira.dados, segunda.dados])

    def test_ordena_por_instante_e_desempata_por_sessao_e_ciclo_numerico(self):
        primeiro = self.leitura(sessao="sessao-B", segundo=0)
        menor = self.leitura(ciclo=2, segundo=1)
        maior = self.leitura(ciclo=10, segundo=1)
        grande = self.leitura(ciclo=2**63, segundo=1)
        outra_sessao = self.leitura(sessao="sessao-B", ciclo=2, segundo=1)
        esperados = [primeiro, menor, maior, grande, outra_sessao]
        for leitura in reversed(esperados):
            self.assertTrue(self.repositorio.registrar(leitura))
        self.assertEqual(self.repositorio.listar(), [item.dados for item in esperados])

    def test_falha_de_escrita_preserva_dados_existentes(self):
        anterior = self.leitura()
        self.repositorio.registrar(anterior)
        with closing(sqlite3.connect(self.caminho)) as conexao, conexao:
            conexao.execute("""
                CREATE TRIGGER bloquear_insercao
                BEFORE INSERT ON aquisicoes
                BEGIN
                    SELECT RAISE(ABORT, 'insercao bloqueada');
                END;
            """)
        nova = self.leitura(ciclo=2, segundo=1)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "insercao bloqueada"):
            self.repositorio.registrar(nova)
        self.assertEqual(self.repositorio.listar(), [anterior.dados])
        with closing(sqlite3.connect(self.caminho)) as conexao, conexao:
            conexao.execute("DROP TRIGGER bloquear_insercao")
        self.assertTrue(self.repositorio.registrar(nova))
        self.assertEqual(self.repositorio.listar(), [anterior.dados, nova.dados])

    def test_falha_ao_abrir_banco_em_diretorio_ausente(self):
        with self.assertRaises(sqlite3.OperationalError):
            RepositorioHistorico(self.diretorio / "ausente" / "historico.sqlite3")
