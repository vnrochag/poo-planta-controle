"""Projeções do histórico para os gráficos e o CSV do supervisório."""

import csv
import io
import json

import altair as alt

SENSORES = {"LT-01": ("Nível do tanque", "%"), "TT-01": ("Temperatura", "°C")}


def _sensores(registro: dict) -> dict:
    return {sensor["tag"]: sensor for sensor in registro["leituras"]}


def grafico_sensor(registros: list[dict], tag: str) -> alt.Chart:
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

    return (
        alt.Chart(alt.Data(values=pontos), title=f"{nome} · {tag}")
        .transform_filter("isValid(datum.valor)")
        .mark_line(point=True)
        .encode(
            x=alt.X("timestamp:T", title="Horário da aquisição (UTC)", scale=alt.Scale(type="utc")),
            y=alt.Y("valor:Q", title=f"{nome} ({unidade})", scale=alt.Scale(zero=False)),
            color=alt.Color("sessao:N", title="Sessão"),
            detail="trecho:N",
            order="ordem:Q",
            tooltip=[
                alt.Tooltip("timestamp:N", title="Timestamp UTC"),
                alt.Tooltip("sessao:N", title="Sessão"),
                alt.Tooltip("ciclo:N", title="Ciclo"),
                alt.Tooltip("valor:Q", title=f"{nome} ({unidade})"),
            ],
        )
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
