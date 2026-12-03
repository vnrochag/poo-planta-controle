"""Supervisório da telemetria, com histórico em `POO_DADOS/historico.sqlite3`."""

import os
import sqlite3
from pathlib import Path

import streamlit as st

from supervisor.apresentacao_historico import exportar_csv, grafico_sensor
from supervisor.historico import RepositorioHistorico
from supervisor.telemetria import LeitorTelemetria, LeituraTelemetria, TelemetriaInvalida


def mostrar_snapshot(leitura: LeituraTelemetria) -> None:
    dados = leitura.dados
    if leitura.obsoleta:
        st.warning("Telemetria obsoleta. Os dados abaixo são da última aquisição observada.")
        st.subheader("Última aquisição observada")
    else:
        st.subheader("Aquisição atual")

    st.caption(
        f"Sessão {dados['sessao']} · Ciclo {dados['ciclo']} · "
        f"Timestamp {dados['timestamp']} (UTC) · Idade {leitura.idade_segundos:.1f} s"
    )

    origem_confirmacao = (
        "Confirmação na última aquisição observada" if leitura.obsoleta
        else "Confirmação do comando pela planta"
    )
    ultimo_comando = dados["ultimo_comando"]
    if ultimo_comando == 0:
        confirmacao = "Nenhum comando confirmado nesta sessão."
    else:
        confirmacao = f"Último comando aceito pela planta: ID {ultimo_comando}."
    st.markdown(f"**{origem_confirmacao}** · {confirmacao}")

    nivel, temperatura, bomba, aquecedor = st.columns(4)
    sensores = {item["tag"]: item for item in dados["leituras"]}
    for coluna, rotulo, tag in (
        (nivel, "Nível do tanque", "LT-01"),
        (temperatura, "Temperatura", "TT-01"),
    ):
        sensor = sensores[tag]
        valor = sensor["valor"]
        coluna.metric(rotulo, "Indisponível" if valor is None else f"{valor:g} {sensor['unidade']}")

    atuadores = dados["atuadores"]
    bomba.metric("Bomba aplicada", f"{atuadores['bomba']:g} %")
    aquecedor.metric("Aquecedor aplicado", f"{atuadores['aquecedor']:g} %")

    st.subheader("Leituras dos sensores")
    st.dataframe(
        [
            {campo: sensor[campo] for campo in ("tag", "valor", "unidade", "status")}
            for sensor in dados["leituras"]
        ],
        hide_index=True,
    )

    st.subheader("Alarmes da aquisição" if leitura.obsoleta else "Alarmes ativos")
    alarmes = sorted(dados["alarmes"], key=lambda alarme: alarme["severidade"] != "critico")
    if not alarmes:
        st.info("Nenhum alarme nesta aquisição.")
    for alarme in alarmes:
        mensagem = f"{alarme['codigo']} · {alarme['mensagem']}"
        if alarme["severidade"] == "critico":
            st.error(f"Crítico · {mensagem}")
        else:
            st.warning(f"{alarme['severidade'].capitalize()} · {mensagem}")


def obter_snapshot(diretorio: Path) -> LeituraTelemetria | None:
    try:
        return LeitorTelemetria(diretorio).ler()
    except FileNotFoundError:
        st.warning("Telemetria indisponível. Aguardando a publicação de telemetria.json.")
        return
    except TelemetriaInvalida as erro:
        st.error(f"Telemetria inválida. {erro}")
        return
    except OSError:
        st.error("Não foi possível acessar telemetria.json. Confira o arquivo e as permissões.")
        return

def mostrar_historico(caminho: Path, leitura: LeituraTelemetria | None) -> None:
    st.subheader("Histórico")

    try:
        registros = []
        if leitura is not None or caminho.exists():
            repositorio = RepositorioHistorico(caminho)
            if leitura is not None:
                repositorio.registrar(leitura)
            registros = repositorio.listar()
    except (sqlite3.Error, OSError):
        st.warning("Histórico indisponível. Confira o acesso ao banco historico.sqlite3.")
        return

    if not registros:
        st.info("Nenhuma aquisição registrada no histórico.")
        return

    st.caption("Snapshots observados pelo supervisório. Falhas e ciclos não observados interrompem as linhas.")
    st.altair_chart(grafico_sensor(registros, "LT-01"))
    st.altair_chart(grafico_sensor(registros, "TT-01"))
    st.download_button(
        "Baixar histórico CSV",
        data=exportar_csv(registros),
        file_name="historico.csv",
        mime="text/csv",
    )


def main() -> None:
    st.set_page_config(page_title="Supervisório do tanque", layout="wide")
    st.title("Supervisório do tanque")
    st.button("Atualizar leitura")
    diretorio = Path(os.environ.get("POO_DADOS", "dados"))
    leitura = obter_snapshot(diretorio)
    if leitura is not None:
        mostrar_snapshot(leitura)
    mostrar_historico(diretorio / "historico.sqlite3", leitura)


if __name__ == "__main__":
    main()
