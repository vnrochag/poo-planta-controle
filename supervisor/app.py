"""Supervisório da telemetria, com histórico em `POO_DADOS/historico.sqlite3`."""

import os
import sqlite3
from pathlib import Path

import streamlit as st

from supervisor.apresentacao_historico import exportar_csv, grafico_sensor, janela_sessao
from supervisor.historico import RepositorioHistorico
from supervisor.telemetria import LeitorTelemetria, LeituraTelemetria, TelemetriaInvalida


def mostrar_tanque(nivel: float | None, sessao: str, obsoleta: bool) -> None:
    anterior = st.session_state.get("nivel_anterior")
    if nivel is None:
        st.session_state.pop("nivel_anterior", None)
        st.info("LT-01 em falha. Nível indisponível.")
        return

    origem = (sessao, obsoleta)
    nivel_inicial = anterior[1] if anterior is not None and anterior[0] == origem else nivel
    st.session_state.nivel_anterior = (origem, nivel)
    st.html(f"""
        <style>
            .poo-tanque {{
                position: relative;
                height: 12rem;
                border: 2px solid #64748b;
                border-radius: 0.75rem;
                overflow: hidden;
                background: repeating-linear-gradient(
                    to top, transparent 0 calc(25% - 1px), #64748b55 calc(25% - 1px) 25%
                );
            }}
            .poo-agua {{
                position: absolute;
                inset: auto 0 0;
                height: var(--nivel);
                background: linear-gradient(180deg, #38bdf8, #0369a1);
                animation: poo-nivel 550ms ease-out;
            }}
            @keyframes poo-nivel {{
                from {{ height: var(--nivel-inicial); }}
                to {{ height: var(--nivel); }}
            }}
            @media (prefers-reduced-motion: reduce) {{
                .poo-agua {{ animation: none; }}
            }}
        </style>
        <div class="poo-tanque" role="meter" aria-label="Nível do tanque LT-01"
             aria-valuemin="0" aria-valuemax="100" aria-valuenow="{nivel}">
            <div class="poo-agua" style="--nivel-inicial:{nivel_inicial}%;--nivel:{nivel}%"></div>
        </div>
    """)
    st.caption("Escala do tanque: 0% a 100%")


def mostrar_atuador(rotulo: str, potencia: float, estado_ativo: str, estado_inativo: str) -> None:
    st.metric(rotulo, f"{potencia:g} %", border=True)
    st.badge(estado_ativo if potencia > 0 else estado_inativo,
             color="green" if potencia > 0 else "gray")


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

    if "falha_simulada" in dados:
        origem_falha = "Falha simulada na última aquisição" if leitura.obsoleta else "Falha simulada"
        cenario = dados["falha_simulada"].replace("-", " ")
        mensagem = f"{origem_falha} · {cenario}"
        if dados["motivo_seguro"] is not None:
            mensagem += " · Estado seguro prioritário. Atuadores zerados."
        st.text(mensagem)

    sensores = {item["tag"]: item["valor"] for item in dados["leituras"]}
    nivel, temperatura = sensores["LT-01"], sensores["TT-01"]
    tanque, termico, atuacao = st.columns([2, 1, 1])
    with tanque:
        st.metric("Nível do tanque", "Indisponível" if nivel is None else f"{nivel:g} %")
        mostrar_tanque(nivel, dados["sessao"], leitura.obsoleta)
    with termico:
        st.metric("Temperatura", "Indisponível" if temperatura is None else f"{temperatura:g} °C",
                  border=True)
        st.caption("TT-01")
    with atuacao:
        atuadores = dados["atuadores"]
        mostrar_atuador("Bomba aplicada", atuadores["bomba"], "Ligada", "Desligada")
        mostrar_atuador("Aquecedor aplicado", atuadores["aquecedor"], "Ligado", "Desligado")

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


    with st.expander("Leituras dos sensores"):
        st.dataframe(
            [
                {campo: sensor[campo] for campo in ("tag", "valor", "unidade", "status")}
                for sensor in dados["leituras"]
            ],
            hide_index=True,
        )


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

    janela, escala = st.columns(2)
    janelas = {"Últimas 30": 30, "Últimas 60": 60, "Últimas 120": 120, "Histórico completo": None}
    limite = janelas[janela.selectbox("Aquisições no gráfico", list(janelas), index=1)]
    detalhada = escala.radio("Escala vertical", ["Geral", "Detalhada"], horizontal=True) == "Detalhada"
    visiveis = registros
    if limite is not None:
        sessao = leitura.dados["sessao"] if leitura is not None else registros[-1]["sessao"]
        visiveis = janela_sessao(registros, sessao, limite)
        origem = (
            "Última sessão observada" if leitura is None or leitura.obsoleta else "Sessão atual"
        )
        st.caption(f"{origem} · {len(visiveis)} de até {limite} aquisições no gráfico")
    else:
        inicios = {}
        for registro in registros:
            inicios.setdefault(registro["sessao"], registro["timestamp"])
        sessoes = list(dict.fromkeys(registro["sessao"] for registro in reversed(registros)))
        rotulos = {
            sessao: f"Sessão {len(sessoes) - i} · {inicios[sessao].replace('T', ' ').removesuffix('Z')} UTC"
            for i, sessao in enumerate(sessoes)
        }
        escolhas = {rotulos[sessao]: sessao for sessao in sessoes}
        escolhas["Todas as sessões"] = None
        sessao = escolhas[st.selectbox("Sessão do histórico", list(escolhas))]
        if sessao is not None:
            visiveis = [registro for registro in registros if registro["sessao"] == sessao]
    st.caption("Pontos isolados são leituras sem vizinho observado. As linhas respeitam as lacunas. O CSV inclui o histórico completo.")
    nivel, temperatura = st.columns(2)
    for coluna, tag in ((nivel, "LT-01"), (temperatura, "TT-01")):
        coluna.altair_chart(grafico_sensor(
            visiveis, tag, ao_vivo=limite is not None, escala_detalhada=detalhada,
        ))
    st.download_button(
        "Baixar histórico CSV",
        data=exportar_csv(registros),
        file_name="historico.csv",
        mime="text/csv",
    )


@st.fragment(run_every="2s")
def mostrar_painel(diretorio: Path) -> None:
    st.button("Atualizar leitura")
    leitura = obter_snapshot(diretorio)
    if leitura is None:
        st.session_state.pop("nivel_anterior", None)
    else:
        mostrar_snapshot(leitura)
    st.divider()
    mostrar_historico(diretorio / "historico.sqlite3", leitura)


def main() -> None:
    st.set_page_config(page_title="Supervisório do tanque", layout="wide")
    st.title("Supervisório do tanque")
    mostrar_painel(Path(os.environ.get("POO_DADOS", "dados")))


if __name__ == "__main__":
    main()
