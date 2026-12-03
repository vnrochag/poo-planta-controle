"""Integração da CLI com fontes de hora controladas no Linux/WSL."""

import os
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from planta.simulador import Planta, gravar_json


# O relógio antigo atrasa um segundo em relação ao relógio de tempo real.
INTERPOSITOR = r"""
#define _GNU_SOURCE
#include <errno.h>
#include <stdlib.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>

static const time_t agora = 1796335200;

time_t time(time_t *saida) {
    if (saida != NULL) {
        *saida = agora - 1;
    }
    return agora - 1;
}

int clock_gettime(clockid_t id, struct timespec *saida) {
    if (id != CLOCK_REALTIME) {
        return syscall(SYS_clock_gettime, id, saida);
    }
    if (getenv("POO_TESTE_FALHA_RELOGIO") != NULL) {
        errno = EIO;
        return -1;
    }
    saida->tv_sec = agora;
    saida->tv_nsec = 1000000;
    return 0;
}
"""


class TestRelogioControlador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        diretorio = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        fonte = diretorio / "relogio.c"
        cls.biblioteca = diretorio / "relogio.so"
        fonte.write_text(INTERPOSITOR, encoding="utf-8")
        subprocess.run(
            ["cc", "-shared", "-fPIC", str(fonte), "-o", str(cls.biblioteca)],
            check=True, capture_output=True, text=True, timeout=20,
        )

    def setUp(self):
        self.dados = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.binario = os.environ["POO_CONTROLADOR"]
        self.planta = Planta(seed=7, sessao="relogio-teste")
        self.agora = datetime.fromtimestamp(1796335200, timezone.utc)
        self.comando = self.dados / "comando_planta.json"
        self.telemetria = self.dados / "telemetria.json"
        self.estado = self.dados / "controlador_estado.json"

    def publicar(self, idade):
        snapshot = self.planta.passo(self.comando)
        snapshot["timestamp"] = (self.agora - timedelta(seconds=idade)).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
        gravar_json(self.dados / "planta.json", snapshot)

    def executar(self, *, falhar_relogio=False):
        ambiente = dict(os.environ, LD_PRELOAD=str(self.biblioteca))
        ambiente.pop("POO_TESTE_FALHA_RELOGIO", None)
        if falhar_relogio:
            ambiente["POO_TESTE_FALHA_RELOGIO"] = "1"
        return subprocess.run(
            [self.binario, "--dados", str(self.dados), "--uma-vez"],
            env=ambiente, capture_output=True, text=True, timeout=10,
        )

    def test_aquisicao_do_segundo_atual_com_time_defasado(self):
        self.publicar(idade=0)
        resultado = self.executar()
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        self.assertTrue(self.telemetria.is_file())
        self.assertTrue(self.comando.is_file())

    def test_aceita_limite_exato_de_180_segundos(self):
        self.publicar(idade=180)
        resultado = self.executar()
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        self.assertTrue(self.telemetria.is_file())
        self.assertTrue(self.comando.is_file())

    def test_rejeita_futuro_e_181_segundos(self):
        for idade, mensagem in [(-1, "Timestamp no futuro"), (181, "Aquisicao expirada")]:
            with self.subTest(idade=idade):
                self.publicar(idade=idade)
                resultado = self.executar()
                self.assertNotEqual(resultado.returncode, 0)
                self.assertIn(mensagem, resultado.stderr)
                self.assertFalse(self.comando.exists())
                self.assertFalse(self.telemetria.exists())
                self.assertFalse(self.estado.exists())

    def test_falha_na_consulta_preserva_saidas_anteriores(self):
        self.publicar(idade=1)
        inicial = self.executar()
        self.assertEqual(inicial.returncode, 0, inicial.stderr)
        arquivos = (self.comando, self.telemetria, self.estado)
        anteriores = [(arquivo.stat().st_ino, arquivo.read_bytes()) for arquivo in arquivos]

        self.publicar(idade=1)
        resultado = self.executar(falhar_relogio=True)
        self.assertNotEqual(resultado.returncode, 0)
        self.assertIn("Nao foi possivel consultar o relogio UTC", resultado.stderr)
        self.assertEqual([(arquivo.stat().st_ino, arquivo.read_bytes()) for arquivo in arquivos],
                         anteriores)
