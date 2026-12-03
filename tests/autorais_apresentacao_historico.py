import csv
import io
import json
import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from planta.simulador import Planta, gravar_json
from supervisor.apresentacao_historico import exportar_csv, grafico_sensor
from supervisor.historico import RepositorioHistorico
from supervisor.telemetria import LeitorTelemetria

APP = Path(__file__).resolve().parents[1] / "supervisor" / "app.py"


class TestApresentacaoHistorico(unittest.TestCase):
    def setUp(self):
        self.diretorio = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, {"POO_DADOS": str(self.diretorio)}))
        self.arquivo = self.diretorio / "telemetria.json"
        self.banco = self.diretorio / "historico.sqlite3"
        self.leitor = LeitorTelemetria(
            self.diretorio, relogio=lambda: datetime(2026, 12, 3, 12, 1, tzinfo=timezone.utc)
        )

    def leitura(self, sessao, ciclo, segundo, nivel):
        dados = Planta(seed=7, sessao=sessao).passo(self.diretorio / "ausente")
        dados.update(ciclo=ciclo, timestamp=f"2026-12-03T12:00:{segundo:02d}Z")
        dados["leituras"][0].update(valor=nivel, status="falha" if nivel is None else "operando")
        dados["leituras"][1]["valor"] = 18
        dados["atuadores"] = {"bomba": 75, "aquecedor": 20}
        dados["alarmes"] = [
            {"codigo": "TEMP_BAIXA", "mensagem": "Temperatura baixa, confira", "severidade": "aviso"}
        ]
        gravar_json(self.arquivo, dados)
        return self.leitor.ler()

    def preparar_historico(self):
        repositorio = RepositorioHistorico(self.banco)
        for argumentos in [
            ("A", 6, 5, 60), ("B", 1, 4, 70), ("A", 4, 3, 55),
            ("A", 3, 2, None), ("A", 2, 1, 0), ("A", 1, 0, 50),
        ]:
            repositorio.registrar(self.leitura(*argumentos))
        return repositorio.listar()

    def test_graficos_separam_falha_lacuna_e_sessao(self):
        registros = self.preparar_historico()
        nivel = grafico_sensor(registros, "LT-01").to_dict()
        temperatura = grafico_sensor(registros, "TT-01").to_dict()
        self.assertEqual(nivel["title"], "Nível do tanque · LT-01")
        self.assertEqual(temperatura["title"], "Temperatura · TT-01")
        self.assertEqual(nivel["encoding"]["x"]["scale"]["type"], "utc")
        self.assertEqual(nivel["encoding"]["y"]["title"], "Nível do tanque (%)")
        self.assertEqual(temperatura["encoding"]["y"]["title"], "Temperatura (°C)")
        self.assertEqual(nivel["encoding"]["detail"]["field"], "trecho")
        self.assertEqual(nivel["transform"], [{"filter": "isValid(datum.valor)"}])

        pontos = nivel["data"]["values"]
        self.assertEqual([p["timestamp"] for p in pontos], [r["timestamp"] for r in registros])
        self.assertEqual([p["valor"] for p in pontos], [50, 0, None, 55, 70, 60])
        self.assertEqual([p["trecho"] for p in pontos], [0, 0, None, 3, 4, 5])
        self.assertEqual([p["trecho"] for p in temperatura["data"]["values"]],
                         [0, 0, 0, 0, 4, 5])

    def test_csv_respeita_ordem_valor_nulo_status_e_alarmes(self):
        registros = self.preparar_historico()
        linhas = list(csv.DictReader(io.StringIO(exportar_csv(registros))))
        self.assertEqual([(x["sessao"], x["ciclo"]) for x in linhas],
                         [("A", "1"), ("A", "2"), ("A", "3"), ("A", "4"), ("B", "1"), ("A", "6")])
        self.assertEqual([x["timestamp"] for x in linhas], [x["timestamp"] for x in registros])
        self.assertEqual(linhas[1]["nivel_pct"], "0")
        falha = linhas[2]
        self.assertEqual((falha["nivel_pct"], falha["status_lt_01"]), ("", "falha"))
        self.assertEqual((falha["temperatura_c"], falha["status_tt_01"]), ("18", "operando"))
        self.assertEqual((falha["bomba_pct"], falha["aquecedor_pct"]), ("75", "20"))
        self.assertEqual(json.loads(falha["alarmes"]), registros[2]["alarmes"])

    def test_tela_mostra_historico_mesmo_sem_snapshot_atual(self):
        self.preparar_historico()
        self.arquivo.unlink()
        tela = AppTest.from_file(str(APP)).run(timeout=20)
        self.assertFalse(tela.exception)
        self.assertFalse(tela.metric)
        self.assertTrue(any("Telemetria indisponível" in aviso.value for aviso in tela.warning))
        self.assertEqual(len(tela.get("vega_lite_chart")), 2)
        self.assertEqual(len(tela.get("download_button")), 1)
        self.assertEqual(len(RepositorioHistorico(self.banco).listar()), 6)

    def test_tela_com_historico_vazio(self):
        tela = AppTest.from_file(str(APP)).run(timeout=20)
        self.assertFalse(tela.exception)
        self.assertTrue(any("Nenhuma aquisição registrada" in info.value for info in tela.info))
        self.assertFalse(tela.get("vega_lite_chart"))
        self.assertFalse(tela.get("download_button"))
        self.assertFalse(self.banco.exists())
