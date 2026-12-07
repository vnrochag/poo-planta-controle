"""Projeções do histórico para os gráficos e o CSV do supervisório."""

import csv
import io
import json

import altair as alt

SENSORES = {"LT-01": ("Nível do tanque", "%"), "TT-01": ("Temperatura", "°C")}


def _sensores(registro: dict) -> dict:
    return {sensor["tag"]: sensor for sensor in registro["leituras"]}


def janela_sessao(registros: list[dict], sessao: str, limite: int) -> list[dict]:
    """Seleciona os ciclos mais recentes da sessão, em ordem crescente."""
    da_sessao = sorted(
        (registro for registro in registros if registro["sessao"] == sessao),
        key=lambda registro: registro["ciclo"],
    )
    return da_sessao[-limite:]


def grafico_sensor(
    registros: list[dict],
    tag: str,
    *,
    ao_vivo: bool = False,
    escala_detalhada: bool = False,
) -> alt.LayerChart:
    """Traça um sensor sem ligar pontos através de falhas ou lacunas."""
    nome, unidade = SENSORES[tag]
    pontos = []
    anteriores = {}
    for ordem, registro in enumerate(registros):
        sessao, ciclo = registro["sessao"], registro["ciclo"]
        valor = _sensores(registro)[tag]["valor"]
        ciclo_anterior, trecho = anteriores.get(sessao, (None, None))
        if valor is None:
            anteriores.pop(sessao, None)
            trecho = None
        else:
            if ciclo_anterior is None or ciclo != ciclo_anterior + 1:
                trecho = ordem
            anteriores[sessao] = (ciclo, trecho)
        pontos.append({
            "timestamp": registro["timestamp"], "sessao": sessao,
            "ciclo": str(ciclo), "valor": valor, "trecho": trecho, "ordem": ordem,
        })

    eixo_x = (
        alt.X("ciclo:Q", title="Ciclo", scale=alt.Scale(zero=False),
              axis=alt.Axis(format="d", tickMinStep=1, tickCount=6, labelOverlap=True))
        if ao_vivo else
        alt.X("timestamp:T", title="Horário da aquisição (UTC)", scale=alt.Scale(type="utc"),
              axis=alt.Axis(tickCount=5, labelOverlap=True))
    )
    selecao = alt.selection_point(
        fields=["sessao", "ciclo"],
        nearest=True, on="pointerover", clear="pointerout", empty=False,
    )
    # Para ambos os sensores, o contrato limita os valores válidos a 0–100.
    escala_y = alt.Scale(zero=False) if escala_detalhada else alt.Scale(domain=[0, 100])
    serie = (
        alt.Chart(alt.Data(values=pontos))
        .transform_filter("isValid(datum.valor)")
        .encode(
            x=eixo_x,
            y=alt.Y("valor:Q", title=f"{nome} ({unidade})", scale=escala_y),
            color=alt.Color(
                "sessao:N",
                legend=alt.Legend(title="Sessão") if len({ponto["sessao"] for ponto in pontos}) > 1 else None,
            ),
        )
    )
    linha = serie.mark_line(strokeWidth=2).encode(detail="trecho:N", order="ordem:Q")
    detalhes = serie.transform_joinaggregate(
        amostras="count()", groupby=["trecho"],
    ).mark_point(filled=True, size=42).encode(
        opacity=alt.when(selecao).then(alt.value(1))
        .when(alt.datum.amostras == 1).then(alt.value(0.65))
        .otherwise(alt.value(0)),
        tooltip=[
            alt.Tooltip("timestamp:N", title="Timestamp UTC"),
            alt.Tooltip("sessao:N", title="Sessão"),
            alt.Tooltip("ciclo:N", title="Ciclo"),
            alt.Tooltip("valor:Q", title=f"{nome} ({unidade})"),
        ],
    ).add_params(selecao)
    return (linha + detalhes).properties(title=f"{nome} · {tag}", height=250).configure_axis(
        labelPadding=6, titlePadding=10, gridOpacity=0.18,
    )


def exportar_csv(registros: list[dict]) -> str:
    """Exporta uma linha por aquisição consultada, na ordem do Repository."""
    arquivo = io.StringIO(newline="")
    escritor = csv.writer(arquivo)
    escritor.writerow([
        "sessao", "ciclo", "timestamp", "nivel_pct", "status_lt_01",
        "temperatura_c", "status_tt_01", "bomba_pct", "aquecedor_pct", "alarmes",
    ])
    for registro in registros:
        sensores = _sensores(registro)
        nivel, temperatura = sensores["LT-01"], sensores["TT-01"]
        escritor.writerow([
            registro["sessao"], registro["ciclo"], registro["timestamp"],
            nivel["valor"], nivel["status"], temperatura["valor"], temperatura["status"],
            registro["atuadores"]["bomba"], registro["atuadores"]["aquecedor"],
            json.dumps(registro["alarmes"], ensure_ascii=False, separators=(",", ":")),
        ])
    return arquivo.getvalue()
