"""Leitura do snapshot publicado pelo controlador, conforme o contrato v1."""

import json
import os
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

# Mesmo limite documentado para a idade da aquisição no controlador.
LIMITE_OBSOLESCENCIA_SEGUNDOS = 180
SENSORES = {"LT-01": ("nivel", "%"), "TT-01": ("temperatura", "C")}


class TelemetriaInvalida(ValueError):
    """O arquivo não contém um snapshot utilizável conforme o contrato."""


@dataclass(frozen=True)
class LeituraTelemetria:
    dados: dict
    idade_segundos: float

    @property
    def obsoleta(self) -> bool:
        return self.idade_segundos > LIMITE_OBSOLESCENCIA_SEGUNDOS


def _percentual_valido(valor: object) -> bool:
    # As comparações também excluem NaN e infinitos.
    return type(valor) in (int, float) and 0 <= valor <= 100


def _rejeitar_constante(token: str) -> None:
    raise TelemetriaInvalida(f"Constante JSON inválida: {token}")


def _validar_leituras(leituras: object) -> None:
    if not isinstance(leituras, list):
        raise TelemetriaInvalida("leituras deve ser uma lista")

    tags = set()
    for leitura in leituras:
        if not isinstance(leitura, dict):
            raise TelemetriaInvalida("Leitura deve ser um objeto")
        tag = leitura.get("tag")
        if not isinstance(tag, str) or tag not in SENSORES or tag in tags:
            raise TelemetriaInvalida("Tag de sensor inválida ou duplicada")
        if (leitura.get("tipo"), leitura.get("unidade")) != SENSORES[tag]:
            raise TelemetriaInvalida(f"Tipo ou unidade inválidos em {tag}")

        status = leitura.get("status")
        valor = leitura.get("valor")
        if status == "operando":
            valido = _percentual_valido(valor)
        else:
            valido = status == "falha" and "valor" in leitura and valor is None
        if not valido:
            raise TelemetriaInvalida(f"Status ou valor inválido em {tag}")
        tags.add(tag)

    if tags != SENSORES.keys():
        raise TelemetriaInvalida("Sensor obrigatório ausente")


def _validar_documento(dados: object) -> datetime:
    if not isinstance(dados, dict):
        raise TelemetriaInvalida("Telemetria deve ser um objeto JSON")

    versao = dados.get("versao")
    sessao = dados.get("sessao")
    ciclo = dados.get("ciclo")
    if type(versao) is not int or versao != 1:
        raise TelemetriaInvalida("Versão de telemetria inválida")
    if not isinstance(sessao, str) or not sessao:
        raise TelemetriaInvalida("Sessão inválida")
    if type(ciclo) is not int or ciclo <= 0:
        raise TelemetriaInvalida("Ciclo deve ser um inteiro positivo")

    timestamp = dados.get("timestamp")
    if not isinstance(timestamp, str) or not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", timestamp
    ):
        raise TelemetriaInvalida("Timestamp deve estar no formato UTC do contrato")
    try:
        instante = datetime.fromisoformat(timestamp)
    except ValueError as erro:
        raise TelemetriaInvalida("Data ou horário inválido no timestamp") from erro

    _validar_leituras(dados.get("leituras"))
    atuadores = dados.get("atuadores")
    if not isinstance(atuadores, dict) or not all(
        _percentual_valido(atuadores.get(nome)) for nome in ("bomba", "aquecedor")
    ):
        raise TelemetriaInvalida("Percentuais dos atuadores inválidos")

    ultimo = dados.get("ultimo_comando")
    if type(ultimo) is not int or ultimo < 0:
        raise TelemetriaInvalida("ultimo_comando deve ser um inteiro não negativo")
    erro = dados.get("erro_comando")
    if "erro_comando" not in dados or (erro is not None and not isinstance(erro, str)):
        raise TelemetriaInvalida("erro_comando deve ser texto ou nulo")
    if "motivo_seguro" not in dados or dados["motivo_seguro"] not in (
        None, "sem_arquivo", "comando_invalido", "comando_expirado"
    ):
        raise TelemetriaInvalida("motivo_seguro inválido")

    alarmes = dados.get("alarmes")
    if not isinstance(alarmes, list) or not all(
        isinstance(alarme, dict)
        and all(isinstance(alarme.get(campo), str)
                for campo in ("codigo", "mensagem", "severidade"))
        for alarme in alarmes
    ):
        raise TelemetriaInvalida("Alarmes devem conter código, mensagem e severidade textuais")
    if "falha_simulada" in dados and (
        not isinstance(dados["falha_simulada"], str) or not dados["falha_simulada"]
    ):
        raise TelemetriaInvalida("falha_simulada deve ser texto não vazio")
    return instante


class LeitorTelemetria:
    def __init__(
        self,
        diretorio: Path | str | None = None,
        *,
        relogio: Callable[[], datetime] | None = None,
    ) -> None:
        if diretorio is None:
            diretorio = os.environ.get("POO_DADOS", "dados")
        self._caminho = Path(diretorio) / "telemetria.json"
        self._relogio = relogio if relogio is not None else lambda: datetime.now(timezone.utc)

    def ler(self) -> LeituraTelemetria:
        """Propaga falhas de acesso e sinaliza conteúdo inválido separadamente."""
        try:
            with self._caminho.open(encoding="utf-8") as arquivo:
                dados = json.load(arquivo, parse_constant=_rejeitar_constante)
        except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as erro:
            raise TelemetriaInvalida("Arquivo de telemetria não é JSON UTF-8 válido") from erro

        instante = _validar_documento(dados)
        idade = (self._relogio() - instante).total_seconds()
        if idade < 0:
            raise TelemetriaInvalida("Timestamp da aquisição está no futuro")
        return LeituraTelemetria(dados, idade)
