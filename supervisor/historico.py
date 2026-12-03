"""Repositório SQLite para snapshots validados da telemetria."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from supervisor.telemetria import LeituraTelemetria


class RepositorioHistorico:
    def __init__(self, caminho: Path | str) -> None:
        self._caminho = Path(caminho)
        with closing(sqlite3.connect(self._caminho)) as conexao, conexao:
            conexao.execute("""
                CREATE TABLE IF NOT EXISTS aquisicoes (
                    sessao TEXT NOT NULL,
                    ciclo TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    dados_json TEXT NOT NULL,
                    PRIMARY KEY (sessao, ciclo)
                )
            """)

    def registrar(self, leitura: LeituraTelemetria) -> bool:
        """Registra um snapshot validado e informa se ele foi inserido."""
        dados = leitura.dados
        conteudo = {
            chave: valor for chave, valor in dados.items()
            if chave not in ("sessao", "ciclo", "timestamp")
        }
        # O texto decimal preserva ciclos acima do limite de INTEGER do SQLite.
        with closing(sqlite3.connect(self._caminho)) as conexao, conexao:
            resultado = conexao.execute("""
                INSERT INTO aquisicoes (sessao, ciclo, timestamp, dados_json)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (sessao, ciclo) DO NOTHING
            """, (
                dados["sessao"],
                str(dados["ciclo"]),
                dados["timestamp"],
                json.dumps(conteudo, ensure_ascii=False, allow_nan=False),
            ))
            return resultado.rowcount == 1

    def listar(self) -> list[dict]:
        """Consulta em ordem cronológica, com desempate por sessão e ciclo."""
        with closing(sqlite3.connect(self._caminho)) as conexao:
            registros = conexao.execute("""
                SELECT sessao, ciclo, timestamp, dados_json
                FROM aquisicoes
                ORDER BY timestamp, sessao, length(ciclo), ciclo
            """)
            return [
                {"sessao": sessao, "ciclo": int(ciclo), "timestamp": timestamp,
                 **json.loads(conteudo)}
                for sessao, ciclo, timestamp, conteudo in registros
            ]
