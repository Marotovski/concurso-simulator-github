"""Calendário de atividade e evolução da taxa de acertos."""
from datetime import timedelta

import streamlit as st

from services.statistics_service import faixas_atividade, intervalo_dias

MESES = ("Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez")
DIAS = ("Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom")


def calendario(dias, inicio, fim):
    faixas = faixas_atividade(c.respondidas for c in dias.values())
    segunda = inicio - timedelta(days=inicio.weekday())
    semanas = ((fim - segunda).days // 7) + 1
    blocos = []
    for primeira in range(0, semanas, 28):
        n = min(semanas - primeira, 28)
        marco = segunda + timedelta(weeks=primeira)
        celulas = []
        for coluna in range(n):
            data = marco + timedelta(weeks=coluna)
            mes = min(data + timedelta(days=6), fim).month
            if coluna == 0 or mes != (data - timedelta(days=1)).month:
                celulas.append(f'<span class="bq-mes" style="grid-area:1/{coluna + 2}">{MESES[mes - 1]}</span>')
        for linha, nome in enumerate(DIAS, 2):
            celulas.append(f'<span class="bq-dia" style="grid-area:{linha}/1">{nome}</span>')
        for data in intervalo_dias(marco, marco + timedelta(days=7 * n - 1)):
            if inicio <= data <= fim:
                contagem = dias.get(data)
                qtd = contagem.respondidas if contagem else 0
                nivel = next(nivel for nivel, de, ate in faixas if de <= qtd and (ate is None or qtd <= ate))
                dica = f'{data:%d/%m/%Y} · {qtd} {"resposta" if qtd == 1 else "respostas"}'
                coluna = ((data - marco).days // 7) + 2
                celulas.append(f'<span class="bq-cel bq-n{nivel}" role="img" aria-label="{dica}" '
                               f'title="{dica}" style="grid-area:{data.weekday() + 2}/{coluna}"></span>')
        blocos.append(f'<div class="bq-cal" style="grid-template-columns:2.1rem repeat({n},1.04rem)">'
                      + "".join(celulas) + "</div>")
    def legenda_faixa(de, ate):
        if ate is None:
            return f"{de}+ (pico)"
        return str(de) if de == ate else f"{de}–{ate}"

    legenda = "".join(f'<span><i class="bq-cel bq-n{i}"></i>{legenda_faixa(de, ate)}</span>'
                     for i, de, ate in faixas)
    st.html("""
        <style>
        .bq-cal{display:grid;grid-template-rows:1.2rem repeat(7,1.04rem);gap:.23rem;
                width:max-content;margin:0 .3rem .7rem 0}
        .bq-cal-area{overflow-x:auto;padding:.25rem 0}
        .bq-mes,.bq-dia{font-size:.73rem;white-space:nowrap}
        .bq-cel{display:inline-block;width:1.04rem;height:1.04rem;border-radius:.2rem;
                box-shadow:inset 0 0 0 1px #80808038}
        .bq-n0{background:#8995a626}.bq-n1{background:#155239}.bq-n2{background:#218557}
        .bq-n3{background:#36bf7c}.bq-n4{background:#64e99f}.bq-n5{background:#bdffd9}
        .bq-legenda,.bq-legenda span{display:flex;gap:.42rem;align-items:center;flex-wrap:wrap}
        .bq-legenda{font-size:.78rem;gap:.8rem}
        </style>
        <div class="bq-cal-area" aria-label="Calendário de respostas">"""
        + "".join(blocos) + '</div><div class="bq-legenda">Respostas por dia: ' + legenda + "</div>")


def rosca(valores, cores=None, chave=None):
    positivos = [(rotulo, qtd) for rotulo, qtd in valores if qtd > 0]
    total = sum(qtd for _, qtd in positivos)
    if not total:
        return
    dados = [{"grupo": rotulo, "respostas": qtd, "parcela": qtd / total, "indice": i}
             for i, (rotulo, qtd) in enumerate(positivos)]
    dominio = [r for r, _ in positivos]
    escala = ({"domain": dominio, "range": [cores[r] for r in dominio]}
              if cores else {"domain": dominio, "scheme": "tableau10"})
    st.vega_lite_chart(dados, {
        "height": 285,
        "mark": {"type": "arc", "innerRadius": 51, "outerRadius": 76, "cornerRadius": 3,
                 "padAngle": 0.02},
        "encoding": {
            "theta": {"field": "respostas", "type": "quantitative"},
            "order": {"field": "indice", "type": "quantitative", "sort": "ascending"},
            "color": {"field": "grupo", "type": "nominal", "scale": escala,
                      "legend": {"title": None, "orient": "bottom", "columns": 2, "labelLimit": 190}},
            "tooltip": [
                {"field": "grupo", "type": "nominal", "title": "Grupo"},
                {"field": "respostas", "type": "quantitative", "title": "Respostas"},
                {"field": "parcela", "type": "quantitative", "title": "Parcela", "format": ".1%"},
            ],
        },
    }, use_container_width=True, key=chave)


def ritmo_semanal(grupos):
    dados = [{"dia": dia, "media": c.respondidas / n, "ativos": ativos, "ocorrencias": n,
              "respostas": c.respondidas} for dia, (n, ativos, c) in zip(DIAS, grupos) if n]
    st.vega_lite_chart(dados, {
        "height": 190,
        "mark": {"type": "bar", "cornerRadiusEnd": 4, "color": "#48bf87"},
        "encoding": {
            "x": {"field": "dia", "type": "nominal", "sort": list(DIAS),
                  "title": None, "axis": {"labelAngle": 0}},
            "y": {"field": "media", "type": "quantitative", "title": "Média de respostas"},
            "tooltip": [
                {"field": "dia", "type": "nominal", "title": "Dia da semana"},
                {"field": "media", "type": "quantitative", "title": "Média de respostas", "format": ".1f"},
                {"field": "ativos", "type": "quantitative", "title": "Dias ativos"},
                {"field": "ocorrencias", "type": "quantitative", "title": "Dias no recorte"},
                {"field": "respostas", "type": "quantitative", "title": "Respostas"},
            ],
        },
    }, use_container_width=True)


def evolucao(grupos, mensal):
    dados = [
        {"periodo": chave.isoformat(), "data_br": chave.strftime("%d/%m/%Y"),
         "taxa": c.taxa, "acertos": c.acertos,
         "corrigidas": c.corrigidas, "volume": c.respondidas}
        for chave, c in grupos.items()
    ]
    rotulo = ("substring(datum.label,5,7)+'/'+substring(datum.label,0,4)" if mensal
              else "substring(datum.label,8,10)+'/'+substring(datum.label,5,7)")
    eixo_x = {"field": "periodo", "type": "ordinal", "sort": "ascending", "title": None,
              "axis": {"labelExpr": rotulo, "labelAngle": 0, "labelOverlap": "greedy"}}
    tooltip = [
        {"field": "data_br", "type": "nominal", "title": "Início do período"},
        {"field": "taxa", "type": "quantitative", "title": "Taxa de acerto", "format": ".1%"},
        {"field": "acertos", "type": "quantitative", "title": "Acertos"},
        {"field": "corrigidas", "type": "quantitative", "title": "Objetivas corrigidas"},
        {"field": "volume", "type": "quantitative", "title": "Respostas"},
    ]
    st.vega_lite_chart(dados, {
        "height": 230,
        "mark": {"type": "line", "point": True, "invalid": "break-paths-show-domains"},
        "encoding": {
            "x": eixo_x,
            "y": {"field": "taxa", "type": "quantitative", "title": "Taxa de acerto",
                  "scale": {"domain": [0, 1]}, "axis": {"format": "%"}},
            "tooltip": tooltip,
        },
    }, use_container_width=True)
    st.vega_lite_chart(dados, {
        "height": 125, "mark": "bar",
        "encoding": {
            "x": eixo_x,
            "y": {"field": "volume", "type": "quantitative", "title": "Respostas"},
            "tooltip": [tooltip[0], tooltip[-1]],
        },
    }, use_container_width=True)
