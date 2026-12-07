import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from planta.simulador import Planta, gravar_json
from supervisor.historico import RepositorioHistorico

APP = Path(__file__).resolve().parents[1] / "supervisor" / "app.py"


class TestInterfaceSupervisor(unittest.TestCase):
    def setUp(self):
        self.diretorio = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, {"POO_DADOS": str(self.diretorio)}))
        self.arquivo = self.diretorio / "telemetria.json"
        self.banco = self.diretorio / "historico.sqlite3"
        self.planta = Planta(seed=7, sessao="teste-interface")
        self.tela = AppTest.from_file(str(APP))

    def snapshot(self):
        dados = self.planta.passo(self.diretorio / "comando_planta.json")
        dados["alarmes"] = []
        return dados

    def publicar(self, dados):
        gravar_json(self.arquivo, dados)

    def executar(self):
        self.tela.run(timeout=20)
        self.assertFalse(self.tela.exception)
        return self.tela

    def test_importa_supervisor_em_processo_novo(self):
        resultado = subprocess.run(
            [sys.executable, "-c", "import supervisor.app"],
            cwd=APP.parents[1],
            capture_output=True, text=True, timeout=20,
        )
        self.assertEqual(resultado.returncode, 0, resultado.stderr)

    def test_mostra_medicoes_atuacao_origem_e_alarmes(self):
        dados = self.snapshot()
        dados["leituras"][0]["valor"] = 4.5
        dados["leituras"][1]["valor"] = 41
        dados["atuadores"] = {"bomba": 70, "aquecedor": 25}
        dados["alarmes"] = [
            {"codigo": "TEMP_ALTA", "mensagem": "Temperatura elevada", "severidade": "aviso"},
            {"codigo": "NIVEL_CRITICO", "mensagem": "Nível crítico", "severidade": "critico"},
        ]
        self.publicar(dados)
        tela = self.executar()
        self.assertEqual({m.label: m.value for m in tela.metric}, {
            "Nível do tanque": "4.5 %", "Temperatura": "41 °C",
            "Bomba aplicada": "70 %", "Aquecedor aplicado": "25 %",
        })
        tabela = tela.dataframe[0].value.set_index("tag")
        self.assertEqual(tabela.loc["LT-01", ["valor", "unidade", "status"]].tolist(),
                         [4.5, "%", "operando"])
        self.assertEqual(tabela.loc["TT-01", "unidade"], "C")
        origem = tela.caption[0].value
        for texto in (dados["sessao"], "Ciclo 1", dados["timestamp"], "Idade"):
            self.assertIn(texto, origem)
        self.assertIn("NIVEL_CRITICO", tela.error[0].value)
        self.assertIn("TEMP_ALTA", tela.warning[0].value)

    def test_tanque_atualiza_a_altura_a_partir_da_medicao_anterior(self):
        for nivel in (0, 100):
            dados = self.snapshot()
            dados["leituras"][0]["valor"] = nivel
            self.publicar(dados)
            tela = self.executar()
            tanque = tela.get("html")[0].proto.body
            self.assertIn(f'aria-valuenow="{nivel}"', tanque)
            self.assertIn(f"--nivel:{nivel}%", tanque)
            self.assertIn("--nivel-inicial:0%", tanque)

    def test_confirmacao_com_id_zero(self):
        self.publicar(self.snapshot())
        tela = self.executar()
        confirmacao = tela.markdown[0].value
        self.assertIn("Confirmação do comando pela planta", confirmacao)
        self.assertIn("Nenhum comando confirmado nesta sessão", confirmacao)

    def test_confirmacao_com_id_positivo_e_atuadores_zerados(self):
        dados = self.snapshot()
        dados.update(ultimo_comando=17, motivo_seguro="comando_expirado", erro_comando=None)
        dados["atuadores"] = {"bomba": 0, "aquecedor": 0}
        self.publicar(dados)
        tela = self.executar()
        self.assertIn("Último comando aceito pela planta: ID 17", tela.markdown[0].value)
        atuadores = {m.label: m.value for m in tela.metric}
        self.assertEqual(atuadores["Bomba aplicada"], "0 %")
        self.assertEqual(atuadores["Aquecedor aplicado"], "0 %")

    def test_confirmacao_obsoleta_identifica_a_aquisicao_observada(self):
        dados = self.snapshot()
        dados["ultimo_comando"] = 23
        dados["timestamp"] = (datetime.now(timezone.utc) - timedelta(minutes=10)).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
        self.publicar(dados)
        tela = self.executar()
        confirmacao = tela.markdown[0].value
        self.assertIn("Confirmação na última aquisição observada", confirmacao)
        self.assertIn("Último comando aceito pela planta: ID 23", confirmacao)
        self.assertNotIn("Aquisição atual", [item.value for item in tela.subheader])

    def test_fluxo_da_planta_ate_tela_com_confirmacao_e_expiracao(self):
        comando = self.diretorio / "comando_planta.json"
        entrada = self.diretorio / "planta.json"

        def passo_planta():
            dados = self.planta.passo(comando)
            gravar_json(entrada, dados)
            return dados

        def executar_controlador():
            resultado = subprocess.run(
                [os.environ["POO_CONTROLADOR"], "--dados", str(self.diretorio), "--uma-vez"],
                capture_output=True, text=True, timeout=10,
            )
            self.assertEqual(resultado.returncode, 0, resultado.stderr)

        inicial = passo_planta()
        executar_controlador()
        pedido = comando.read_bytes()
        executar_controlador()
        self.assertEqual(comando.read_bytes(), pedido)
        tela = self.executar()
        self.assertIn("Nenhum comando confirmado", tela.markdown[0].value)
        self.assertEqual(tela.dataframe[0].value.iloc[0]["valor"], inicial["leituras"][0]["valor"])

        confirmado = passo_planta()
        self.assertEqual(confirmado["ultimo_comando"], 1)
        self.assertEqual(confirmado["atuadores"], {"bomba": 100, "aquecedor": 100})
        for _ in range(4):
            ainda_aplicado = passo_planta()
            self.assertEqual(ainda_aplicado["atuadores"], confirmado["atuadores"])
        expirado = passo_planta()
        self.assertEqual(expirado["motivo_seguro"], "comando_expirado")
        self.assertEqual(expirado["ultimo_comando"], 1)
        self.assertEqual(expirado["atuadores"], {"bomba": 0, "aquecedor": 0})

        executar_controlador()
        tela = self.executar()
        self.assertIn("Último comando aceito pela planta: ID 1", tela.markdown[0].value)
        self.assertEqual(tela.metric[2].value, "0 %")
        self.assertEqual(tela.metric[3].value, "0 %")
        registros = RepositorioHistorico(self.banco).listar()
        self.assertEqual([r["ciclo"] for r in registros], [inicial["ciclo"], expirado["ciclo"]])
        self.assertEqual(registros[-1]["motivo_seguro"], "comando_expirado")

    def test_falha_preserva_nulo_apos_leitura_valida(self):
        dados = self.snapshot()
        self.publicar(dados)
        self.executar()
        dados = self.snapshot()
        dados["leituras"][0].update(status="falha", valor=None)
        self.publicar(dados)
        self.tela.button[0].click()
        tela = self.executar()
        self.assertEqual(tela.metric[0].value, "Indisponível")
        self.assertFalse(tela.get("html"))
        nivel = tela.dataframe[0].value.set_index("tag").loc[["LT-01"]]
        self.assertTrue(nivel["valor"].isna().iloc[0])
        self.assertEqual(nivel["status"].iloc[0], "falha")
        self.assertIsNone(RepositorioHistorico(self.banco).listar()[-1]["leituras"][0]["valor"])

    def test_obsoleto_e_identificado_e_registrado_como_snapshot_observado(self):
        dados = self.snapshot()
        dados["timestamp"] = (datetime.now(timezone.utc) - timedelta(minutes=10)).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
        self.publicar(dados)
        tela = self.executar()
        self.assertTrue(any("obsoleta" in item.value for item in tela.warning))
        self.assertIn("Última aquisição observada", [item.value for item in tela.subheader])
        self.assertNotIn("Aquisição atual", [item.value for item in tela.subheader])
        self.assertEqual(RepositorioHistorico(self.banco).listar(), [dados])

    def test_ausencia_e_json_invalido_nao_publicam_medicao_ou_historico(self):
        self.assertTrue(self.executar().warning)
        self.assertFalse(self.banco.exists())
        self.arquivo.write_text("{", encoding="utf-8")
        tela = self.executar()
        self.assertIn("Telemetria inválida", tela.error[0].value)
        self.assertFalse(tela.metric)
        self.assertFalse(tela.dataframe)
        self.assertFalse(self.banco.exists())

    def test_reexecucao_deduplica_e_nova_sessao_registra_mesmo_ciclo(self):
        primeiro = self.snapshot()
        self.publicar(primeiro)
        self.executar()
        self.executar()
        self.assertEqual(RepositorioHistorico(self.banco).listar(), [primeiro])
        self.planta = Planta(seed=7, sessao="teste-interface-reiniciada")
        segundo = self.snapshot()
        self.publicar(segundo)
        self.executar()
        self.assertCountEqual(RepositorioHistorico(self.banco).listar(), [primeiro, segundo])
        self.assertFalse((self.diretorio / "comando_planta.json").exists())

    def test_banco_inacessivel_preserva_tabela_e_diagnostica_historico(self):
        self.banco.mkdir()
        dados = self.snapshot()
        self.publicar(dados)
        tela = self.executar()
        self.assertTrue(any("Histórico indisponível" in item.value for item in tela.warning))
        self.assertEqual(tela.dataframe[0].value.iloc[0]["valor"], dados["leituras"][0]["valor"])
