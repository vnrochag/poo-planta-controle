import json
import os
import pty
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from supervisor.historico import RepositorioHistorico

from planta.falhas import FalhaAtuador
from planta.simulador import Planta, gravar_json


def ler_json(caminho):
    return json.loads(caminho.read_text(encoding="utf-8"))


class TestFalhasAtuadores(unittest.TestCase):
    def verificar_cenario(self, politica, tipo, travados, duracao, alarmes, simultaneos=()):
        inicio = 30
        fim = inicio + duracao
        falha = FalhaAtuador(tipo, inicio, duracao) if tipo is not None else None
        with tempfile.TemporaryDirectory() as pasta:
            dados = Path(pasta)
            planta = Planta(seed=7, falha=falha)
            comando = dados / "comando_planta.json"
            controlador = [
                os.environ["POO_CONTROLADOR"], "--dados", str(dados),
                "--politica", politica, "--uma-vez",
            ]
            pedido = None
            ordem_alarmes = []
            divergencias = set()
            combinacoes = set()
            telemetria_simultanea = None
            for ciclo in range(1, fim + 80):
                snapshot = planta.passo(comando)
                ativa = falha is not None and inicio <= ciclo < fim
                self.assertEqual(snapshot.get("falha_simulada"), tipo if ativa else None)
                self.assertEqual("falha_simulada" in snapshot, ativa)
                if pedido is not None:
                    esperado = pedido["atuadores"].copy()
                    if ativa:
                        divergencias.update(
                            nome for nome, potencia in travados.items() if esperado[nome] != potencia
                        )
                        esperado.update(travados)
                    self.assertEqual(snapshot["atuadores"], esperado, f"ciclo {ciclo}")
                    self.assertEqual(snapshot["ultimo_comando"], pedido["id"])
                    self.assertIsNone(snapshot["motivo_seguro"])

                gravar_json(dados / "planta.json", snapshot)
                resultado = subprocess.run(controlador, capture_output=True, text=True, timeout=10)
                self.assertEqual(resultado.returncode, 0, resultado.stderr)
                telemetria = ler_json(dados / "telemetria.json")
                for campo, valor in snapshot.items():
                    self.assertEqual(telemetria[campo], valor)
                self.assertEqual("falha_simulada" in telemetria, ativa)
                pedido = ler_json(comando)
                self.assertNotIn("falha_simulada", pedido)
                codigos = [alarme["codigo"] for alarme in telemetria["alarmes"]]
                if falha is None or ciclo < inicio:
                    self.assertFalse(codigos, f"ciclo {ciclo}")
                elif ciclo < fim:
                    combinacoes.add(frozenset(codigos))
                    if "NIVEL_CRITICO" in codigos and "TEMP_BAIXA" in codigos:
                        telemetria_simultanea = telemetria
                    for alarme in telemetria["alarmes"]:
                        severidade = "critico" if alarme["codigo"] == "NIVEL_CRITICO" else "aviso"
                        self.assertEqual(alarme["severidade"], severidade)
                    for codigo in codigos:
                        if codigo not in ordem_alarmes:
                            ordem_alarmes.append(codigo)

            self.assertEqual(divergencias, set(travados))
            self.assertCountEqual(ordem_alarmes, alarmes)
            if "NIVEL_CRITICO" in alarmes:
                self.assertLess(ordem_alarmes.index("NIVEL_BAIXO"),
                                ordem_alarmes.index("NIVEL_CRITICO"))
            for esperados in simultaneos:
                self.assertTrue(any(set(esperados) <= grupo for grupo in combinacoes), esperados)
            self.assertFalse(codigos, "alarme ainda ativo após a recuperação")
            if tipo == "ambos-travados-desligados":
                self.assertIsNotNone(telemetria_simultanea)
                self.verificar_painel(dados, telemetria_simultanea, telemetria)

    def verificar_painel(self, dados, em_falha, recuperada):
        caminho = dados / "telemetria.json"
        banco = dados / "historico.sqlite3"
        app = Path(__file__).resolve().parents[1] / "supervisor" / "app.py"
        with patch.dict(os.environ, {"POO_DADOS": str(dados)}):
            tela = AppTest.from_file(str(app))
            gravar_json(caminho, em_falha)
            tela.run(timeout=20)
            self.assertFalse(tela.exception)
            self.assertTrue(any("Falha simulada · ambos travados desligados" in x.value
                                for x in tela.text))
            self.assertTrue(any("NIVEL_CRITICO" in x.value for x in tela.error))
            self.assertTrue(any("TEMP_BAIXA" in x.value for x in tela.warning))
            tela.run(timeout=20)
            gravar_json(caminho, recuperada)
            tela.run(timeout=20)
            self.assertFalse(tela.exception)
            self.assertFalse(any("Falha simulada" in x.value for x in tela.text))
            self.assertEqual(len(tela.get("download_button")), 1)
            self.assertEqual(RepositorioHistorico(banco).listar(), [em_falha, recuperada])

    def test_operacao_normal_sem_metadado_ou_alarmes(self):
        for politica in ("on-off", "faixas"):
            with self.subTest(politica=politica):
                self.verificar_cenario(politica, None, {}, 0, [])

    def test_cenarios_geram_alarmes_e_recuperam_nas_duas_politicas(self):
        cenarios = [
            ("bomba-travada-desligada", {"bomba": 0}, 80, ["NIVEL_BAIXO", "NIVEL_CRITICO"]),
            ("bomba-travada-ligada", {"bomba": 100}, 30, ["NIVEL_ALTO"]),
            ("aquecedor-travado-desligado", {"aquecedor": 0}, 65, ["TEMP_BAIXA"]),
            ("aquecedor-travado-ligado", {"aquecedor": 100}, 35, ["TEMP_ALTA"]),
            (
                "ambos-travados-desligados", {"bomba": 0, "aquecedor": 0}, 80,
                ["NIVEL_BAIXO", "NIVEL_CRITICO", "TEMP_BAIXA"],
                [("NIVEL_BAIXO", "TEMP_BAIXA"), ("NIVEL_CRITICO", "TEMP_BAIXA")],
            ),
            (
                "ambos-travados-ligados", {"bomba": 100, "aquecedor": 100}, 35,
                ["NIVEL_ALTO", "TEMP_ALTA"], [("NIVEL_ALTO", "TEMP_ALTA")],
            ),
        ]
        for politica in ("on-off", "faixas"):
            for cenario in cenarios:
                with self.subTest(politica=politica, cenario=cenario[0]):
                    self.verificar_cenario(politica, *cenario)

    def test_estado_seguro_prevalece_e_comando_repetido_nao_renova(self):
        with tempfile.TemporaryDirectory() as pasta:
            comando = Path(pasta) / "comando_planta.json"
            planta = Planta(
                sessao="teste", timeout_comando=2,
                falha=FalhaAtuador("ambos-travados-ligados", 1, 10),
            )
            sem_arquivo = planta.passo(comando)
            self.assertEqual(sem_arquivo["atuadores"], {"bomba": 0, "aquecedor": 0})
            self.assertEqual(sem_arquivo["motivo_seguro"], "sem_arquivo")
            pedido = {
                "versao": 1, "sessao": "teste", "id": 1,
                "atuadores": {"bomba": 0, "aquecedor": 0},
            }
            gravar_json(comando, pedido)
            for _ in range(2):
                em_falha = planta.passo(comando)
                self.assertEqual(em_falha["atuadores"], {"bomba": 100, "aquecedor": 100})
                self.assertEqual(em_falha["ultimo_comando"], 1)
            expirado = planta.passo(comando)
            self.assertEqual(expirado["atuadores"], {"bomba": 0, "aquecedor": 0})
            self.assertEqual(expirado["motivo_seguro"], "comando_expirado")
            self.assertEqual(expirado["ultimo_comando"], 1)

            gravar_json(comando, {**pedido, "id": 2})
            retomado = planta.passo(comando)
            self.assertEqual(retomado["ultimo_comando"], 2)
            self.assertEqual(retomado["atuadores"], {"bomba": 100, "aquecedor": 100})
            comando.write_text("{", encoding="utf-8")
            invalido = planta.passo(comando)
            self.assertEqual(invalido["motivo_seguro"], "comando_invalido")
            self.assertEqual(invalido["atuadores"], {"bomba": 0, "aquecedor": 0})
            self.assertEqual(invalido["ultimo_comando"], 2)
            self.assertEqual(invalido["falha_simulada"], "ambos-travados-ligados")

    def iniciar_pelo_make(self, entrada=None, extras=""):
        with tempfile.TemporaryDirectory() as pasta:
            dados = Path(pasta)
            argumentos = [
                "make", "--no-print-directory", "planta", f"PYTHON={sys.executable}",
                f"DADOS={dados}", f"PLANTA_ARGS=--passos 1 {extras}",
            ]
            if entrada is None:
                resultado = subprocess.run(
                    argumentos, stdin=subprocess.DEVNULL, capture_output=True,
                    text=True, timeout=10,
                )
            else:
                mestre, terminal = pty.openpty()
                try:
                    os.write(mestre, entrada.encode())
                    resultado = subprocess.run(
                        argumentos, stdin=terminal, capture_output=True, text=True, timeout=10,
                    )
                finally:
                    os.close(terminal)
                    os.close(mestre)
            self.assertEqual(resultado.returncode, 0, resultado.stderr)
            snapshot = ler_json(dados / "planta.json")
            self.assertEqual(snapshot["ciclo"], 1)
            self.assertNotIn("falha_simulada", snapshot)
            return resultado.stdout

    def test_make_planta_oferece_operacao_normal_e_seis_cenarios_no_terminal(self):
        for entrada in ("0\n", "\n"):
            with self.subTest(entrada=entrada):
                saida = self.iniciar_pelo_make(entrada)
                self.assertIn("0 — Operação normal", saida)
                self.assertNotIn("Cenário ", saida)
        for numero, tipo, fim in (
            (1, "bomba-travada-desligada", 109),
            (2, "bomba-travada-ligada", 59),
            (3, "aquecedor-travado-desligado", 94),
            (4, "aquecedor-travado-ligado", 64),
            (5, "ambos-travados-desligados", 109),
            (6, "ambos-travados-ligados", 64),
        ):
            with self.subTest(numero=numero):
                entrada = f"{numero}\n" if numero != 6 else "9\n6\n"
                saida = self.iniciar_pelo_make(entrada)
                self.assertIn(f"Cenário {tipo}: ciclos 30 a {fim}; intervalo=3s", saida)
                if numero == 6:
                    self.assertIn("Digite um número de 0 a 6", saida)

    def test_make_planta_nao_interativo_e_cli_explicita_pulam_menu(self):
        saida = self.iniciar_pelo_make()
        self.assertNotIn("0 — Operação normal", saida)
        self.assertNotIn("Cenário ", saida)
        saida = self.iniciar_pelo_make(
            "6\n", "--falha bomba-travada-ligada --falha-inicio 2 --falha-duracao 3",
        )
        self.assertNotIn("0 — Operação normal", saida)
        self.assertIn("Cenário bomba-travada-ligada: ciclos 2 a 4; intervalo=1s", saida)

    def test_cli_rejeita_configuracao_incompleta_e_duracao_zero(self):
        base = [sys.executable, "-m", "planta.simulador", "--passos", "1"]
        for args, erro in [
            (["--falha-inicio", "30"], "juntos"),
            (["--falha", "bomba-travada-ligada", "--falha-inicio", "30",
              "--falha-duracao", "0"], "inteiros positivos"),
        ]:
            with self.subTest(args=args):
                resultado = subprocess.run(base + args, capture_output=True, text=True, timeout=10)
                self.assertEqual(resultado.returncode, 2)
                self.assertIn(erro, resultado.stderr)

