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
from supervisor.apresentacao_historico import exportar_csv, grafico_sensor, janela_sessao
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
        dados_nivel, dados_temperatura = nivel["data"], temperatura["data"]
        nivel, detalhes = nivel["layer"]
        temperatura = temperatura["layer"][0]
        self.assertEqual(nivel["mark"], {"type": "line", "strokeWidth": 2})
        opacidade = detalhes["encoding"]["opacity"]
        self.assertEqual(opacidade["value"], 0)
        self.assertEqual(opacidade["condition"][1]["test"], "(datum.amostras === 1)")
        self.assertGreater(opacidade["condition"][1]["value"], 0)
        self.assertEqual(detalhes["transform"][-1]["groupby"], ["trecho"])
        self.assertIn("timestamp", [item["field"] for item in detalhes["encoding"]["tooltip"]])
        self.assertEqual(nivel["encoding"]["x"]["scale"]["type"], "utc")
        self.assertEqual(nivel["encoding"]["y"]["title"], "Nível do tanque (%)")
        self.assertEqual(temperatura["encoding"]["y"]["title"], "Temperatura (°C)")
        self.assertEqual(nivel["encoding"]["detail"]["field"], "trecho")
        self.assertEqual(nivel["transform"], [{"filter": "isValid(datum.valor)"}])

        pontos = dados_nivel["values"]
        self.assertEqual([p["timestamp"] for p in pontos], [r["timestamp"] for r in registros])
        self.assertEqual([p["valor"] for p in pontos], [50, 0, None, 55, 70, 60])
        self.assertEqual([p["trecho"] for p in pontos], [0, 0, None, 3, 4, 5])
        self.assertEqual([p["trecho"] for p in dados_temperatura["values"]],
                         [0, 0, 0, 0, 4, 5])

    def test_janela_ao_vivo_limita_a_sessao_e_avanca_pelo_ciclo(self):
        modelo = self.preparar_historico()[0]
        registros = [dict(modelo, ciclo=ciclo) for ciclo in range(1, 122)]
        registros.append(dict(modelo, sessao="B", ciclo=1))
        for limite in (30, 60, 120):
            janela = janela_sessao(registros, "A", limite)
            self.assertEqual([r["ciclo"] for r in janela], list(range(122 - limite, 122)))
            self.assertEqual({r["sessao"] for r in janela}, {"A"})
        registros.append(dict(modelo, ciclo=122))
        janela = janela_sessao(registros, "A", 60)
        self.assertEqual((janela[0]["ciclo"], janela[-1]["ciclo"]), (63, 122))
        self.assertEqual(janela_sessao(registros, "B", 60), [registros[-2]])

    def test_grafico_ao_vivo_usa_ciclo_sem_legenda_e_permite_escala_detalhada(self):
        registros = janela_sessao(self.preparar_historico(), "A", 60)
        geral = grafico_sensor(registros, "LT-01", ao_vivo=True).to_dict()
        detalhada = grafico_sensor(
            registros, "TT-01", ao_vivo=True, escala_detalhada=True
        ).to_dict()
        eixo = geral["layer"][0]["encoding"]
        self.assertEqual(eixo["x"]["field"], "ciclo")
        self.assertEqual(eixo["x"]["type"], "quantitative")
        self.assertIsNone(eixo["color"]["legend"])
        self.assertEqual(eixo["y"]["scale"]["domain"], [0, 100])
        self.assertEqual(detalhada["layer"][0]["encoding"]["y"]["scale"], {"zero": False})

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

    def test_tela_alterna_entre_janela_da_sessao_e_historico_completo(self):
        registros = self.preparar_historico()
        tela = AppTest.from_file(str(APP))
        with patch(
            "supervisor.apresentacao_historico.grafico_sensor", wraps=grafico_sensor
        ) as grafico:
            tela.run(timeout=20)
            self.assertFalse(tela.exception)
            self.assertEqual(tela.selectbox[0].value, "Últimas 60")
            for chamada in grafico.call_args_list:
                self.assertEqual(chamada.args[0], [r for r in registros if r["sessao"] == "A"])
                self.assertTrue(chamada.kwargs["ao_vivo"])

            grafico.reset_mock()
            tela.selectbox[0].set_value("Histórico completo")
            tela.radio[0].set_value("Detalhada")
            tela.run(timeout=20)
            self.assertFalse(tela.exception)
            self.assertEqual(grafico.call_count, 2)
            sessao_padrao = registros[-1]["sessao"]
            for chamada in grafico.call_args_list:
                self.assertEqual(chamada.args[0], [r for r in registros if r["sessao"] == sessao_padrao])
                self.assertFalse(chamada.kwargs["ao_vivo"])

            grafico.reset_mock()
            tela.selectbox[1].set_value("Todas as sessões")
            tela.run(timeout=20)
            self.assertFalse(tela.exception)
            self.assertEqual(grafico.call_count, 2)
            for chamada in grafico.call_args_list:
                self.assertEqual(chamada.args[0], registros)
                self.assertFalse(chamada.kwargs["ao_vivo"])
                self.assertTrue(chamada.kwargs["escala_detalhada"])

    def test_tela_com_historico_vazio(self):
        tela = AppTest.from_file(str(APP)).run(timeout=20)
        self.assertFalse(tela.exception)
        self.assertTrue(any("Nenhuma aquisição registrada" in info.value for info in tela.info))
        self.assertFalse(tela.get("vega_lite_chart"))
        self.assertFalse(tela.get("download_button"))
        self.assertFalse(self.banco.exists())
