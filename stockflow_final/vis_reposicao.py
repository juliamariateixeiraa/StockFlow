"""Tela de reposição, usada com os dados do projeto (Gold) e com a planilha enviada pelo usuário."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from modelo import Z_NIVEL, calcular_reposicao
from planilha import exportar_parquet
from tema import ATENCAO, CRITICO, DEMANDA, NEUTRO, TEXTO_SECUNDARIO

CORES_ALERTA = {"Crítico": CRITICO, "Pedir agora": ATENCAO, "OK": NEUTRO}
SIMBOLO_ALERTA = {"Crítico": "▲ Crítico", "Pedir agora": "● Pedir agora", "OK": "○ OK"}


# ---------------------------------------------------
# FUNÇÕES
# ---------------------------------------------------
def formatar_numero(valor):
    return f"{valor:,.0f}".replace(",", ".")


def formatar_reais(valor):
    return "R$ " + f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def formatar_reais_curto(valor):
    for limite, sufixo in [(1e6, "mi"), (1e3, "mil")]:
        if valor >= limite:
            return f"R$ {valor / limite:.1f} {sufixo}".replace(".", ",")
    return formatar_reais(valor)


def nome_item(loja, produto):
    return produto if loja == "Loja única" else f"{loja} · {produto}"


def grafico_estoque_ponto(dff):
    fig = go.Figure()
    for alerta, cor in CORES_ALERTA.items():
        g = dff[dff["alerta"] == alerta]
        fig.add_trace(go.Scatter(
            x=g["ponto_pedido"], y=g["estoque_atual"], mode="markers", name=alerta,
            marker=dict(color=cor, size=9, line=dict(color="#ffffff", width=1)),
            customdata=np.stack([g["item"], g["categoria"]], axis=-1) if len(g) else None,
            hovertemplate="%{customdata[0]} (%{customdata[1]})<br>"
                          "Ponto de pedido: %{x:.0f}<br>Estoque atual: %{y:.0f}<extra></extra>"
        ))
    limite = max(dff["ponto_pedido"].max(), dff["estoque_atual"].max()) * 1.25
    fig.add_trace(go.Scatter(
        x=[0, limite], y=[0, limite], mode="lines", name="Estoque = ponto de pedido",
        line=dict(color=TEXTO_SECUNDARIO, dash="dash", width=1), hoverinfo="skip"
    ))
    fig.update_layout(title="Estoque atual × ponto de pedido",
        xaxis_title="Ponto de pedido (unidades)", yaxis_title="Estoque atual (unidades)",
        xaxis_range=[0, limite]
    )
    return fig


def grafico_item(hist, prev, linha, prazo, revisao):
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=hist["data"], y=hist["demanda"], mode="lines", name="Demanda registrada",
        line=dict(color=NEUTRO)
    ))
    fig.add_trace(go.Scatter(
        x=prev["data"], y=prev["demanda_prevista"], mode="lines+markers", name="Demanda prevista",
        line=dict(color=DEMANDA)
    ))
    meio_dia = pd.Timedelta(12, unit="h")
    fig.add_vrect(x0=prev["data"].iloc[0] - meio_dia, x1=prev["data"].iloc[prazo + revisao - 1] + meio_dia,
                  fillcolor=DEMANDA, opacity=0.08, line_width=0,
                  annotation_text=f"o pedido de hoje cobre {prazo + revisao} dias", annotation_position="top left",
                  annotation_font_color=TEXTO_SECUNDARIO)
    fig.update_layout(
        title=f"{linha['item']}: últimos 60 dias e previsão",
        xaxis_title="Data", yaxis_title="Unidades por dia", xaxis_tickformat="%d/%m",
    )
    return fig


# ---------------------------------------------------
# TELA
# ---------------------------------------------------
def mostrar(reposicao_base, previsao, historico, chave="gold"):
    """Parâmetros e filtros na barra lateral, depois KPIs, situação, lista de compras e detalhe do item."""
    data_ref = pd.to_datetime(reposicao_base["data_referencia"].iloc[0])

    st.sidebar.title("Parâmetros da reposição")
    prazo = st.sidebar.slider("Prazo de entrega do fornecedor (dias)", 1, 14, 1, key=f"prazo_{chave}",
                              help="Dias entre fazer o pedido e a mercadoria chegar. Na base do projeto, o pedido chega no dia seguinte.")
    revisao = st.sidebar.slider("Período de revisão (dias)", 1, 14, 7, key=f"revisao_{chave}",
                                help="De quantos em quantos dias você revisa e faz o pedido.")
    if prazo + revisao > 30:
        st.sidebar.warning("A previsão cobre 30 dias: prazo + revisão foi limitado a 30.")
        revisao = 30 - prazo
    nivel = st.sidebar.select_slider("Nível de serviço", options=list(Z_NIVEL), value="95%", key=f"nivel_{chave}",
                                     help="Chance de não faltar produto até a próxima entrega.")
    if nivel in ("98%", "99%"):
        st.sidebar.caption("Acima de 95% o valor é aproximado: o erro do modelo tem a cauda um pouco mais pesada que a normal.")

    st.sidebar.title("Filtros")
    lojas = sorted(reposicao_base["loja_id"].astype(str).unique().tolist())
    loja_sel = st.sidebar.selectbox("Loja", ["Todas"] + lojas, key=f"loja_{chave}") if len(lojas) > 1 else "Todas"
    categorias = ["Todas"] + sorted(reposicao_base["categoria"].astype(str).unique().tolist())
    categoria_sel = st.sidebar.selectbox("Categoria", categorias, key=f"categoria_{chave}")
    alertas_sel = st.sidebar.multiselect("Alerta", list(CORES_ALERTA), default=list(CORES_ALERTA), key=f"alerta_{chave}")

    reposicao = calcular_reposicao(reposicao_base, previsao, prazo, revisao, Z_NIVEL[nivel])
    reposicao["item"] = [nome_item(l, p) for l, p in zip(reposicao["loja_id"], reposicao["produto_id"])]

    dff = reposicao.copy()
    if loja_sel != "Todas":
        dff = dff[dff["loja_id"] == loja_sel]
    if categoria_sel != "Todas":
        dff = dff[dff["categoria"] == categoria_sel]
    dff = dff[dff["alerta"].isin(alertas_sel)]

    if dff.empty:
        st.warning("Nenhum item encontrado para os filtros selecionados.")
        return

    # KPIs
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Itens críticos", formatar_numero((dff["alerta"] == "Crítico").sum()),
              help="O estoque não cobre nem a demanda prevista até a entrega chegar.")
    c2.metric("Pedir agora", formatar_numero((dff["alerta"] == "Pedir agora").sum()),
              help="O estoque está abaixo do ponto de pedido.")
    c3.metric("Unidades sugeridas", formatar_numero(dff["quantidade_sugerida"].sum()))
    c4.metric("Valor da compra", formatar_reais_curto(dff["valor_compra"].sum()),
              help=formatar_reais(dff["valor_compra"].sum()))

    # 01 - Situação
    st.markdown("## Quais itens estão abaixo do ponto de pedido?")
    col1, col2 = st.columns([3, 2])
    with col1:
        st.plotly_chart(grafico_estoque_ponto(dff), width="stretch")
    with col2:
        st.markdown(f"""
<div class="info-box">
<ul>
    <li>Abaixo da linha tracejada, o estoque não atravessa o prazo de <strong>{prazo} dia(s)</strong> com
    {nivel} de segurança: é hora de pedir.</li>
    <li><strong style="color:{CRITICO}">Crítico</strong>: o estoque não cobre nem a demanda prevista até a entrega.
    Vai faltar mesmo pedindo hoje.</li>
    <li>O pedido de hoje cobre <strong>{prazo + revisao} dias</strong>: o prazo de entrega mais o período até a
    próxima revisão.</li>
</ul>
</div>
""", unsafe_allow_html=True)

    # 02 - Lista de compras
    st.markdown("## Lista de compras")
    ordem = {"Crítico": 0, "Pedir agora": 1, "OK": 2}
    lista = (
        dff.assign(_ordem=dff["alerta"].map(ordem), _folga=dff["estoque_atual"] - dff["ponto_pedido"])
           .sort_values(["_ordem", "_folga"])
           [["alerta", "item", "loja_id", "produto_id", "categoria", "estoque_atual", "demanda_prevista_L",
             "ponto_pedido", "estoque_seguranca", "quantidade_sugerida", "valor_compra"]]
    )
    st.dataframe(
        lista.drop(columns=["loja_id", "produto_id"]).assign(alerta=lista["alerta"].map(SIMBOLO_ALERTA))
             .style.apply(lambda col: [f"color: {CORES_ALERTA[v.split(' ', 1)[1]]}; font-weight: 600" for v in col],
                          subset=["alerta"]),
        width="stretch", hide_index=True,
        column_config={
            "alerta": "Alerta", "item": "Item", "categoria": "Categoria",
            "estoque_atual": st.column_config.NumberColumn("Estoque atual", format="localized"),
            "demanda_prevista_L": st.column_config.NumberColumn("Demanda até a entrega", format="%.0f"),
            "ponto_pedido": st.column_config.NumberColumn("Ponto de pedido", format="%.0f"),
            "estoque_seguranca": st.column_config.NumberColumn("Estoque de segurança", format="%.0f"),
            "quantidade_sugerida": st.column_config.NumberColumn("Comprar (un.)", format="localized"),
            "valor_compra": st.column_config.NumberColumn("Valor (R$)", format="localized"),
        },
    )
    exportar = lista.drop(columns=["item"]).assign(data_referencia=data_ref, prazo_entrega=prazo,
                                                   periodo_revisao=revisao, nivel_servico=nivel)
    b1, b2, _ = st.columns([1, 1, 3])
    b1.download_button("Baixar lista (CSV)", exportar.to_csv(index=False).encode("utf-8-sig"),
                       f"lista_compras_{data_ref:%Y%m%d}.csv", "text/csv", icon=":material/download:",
                       key=f"csv_{chave}")
    b2.download_button("Baixar lista (Parquet)", exportar_parquet(exportar),
                       f"lista_compras_{data_ref:%Y%m%d}.parquet", "application/octet-stream",
                       icon=":material/download:", key=f"parquet_{chave}")

    # 03 - Detalhe do item
    st.markdown("## De onde vem a sugestão de um item?")
    escolha = st.selectbox("Item", lista["item"].tolist(), key=f"item_{chave}")
    linha = reposicao[reposicao["item"] == escolha].iloc[0]

    hist = historico[(historico["loja_id"] == linha["loja_id"]) & (historico["produto_id"] == linha["produto_id"])]
    hist = hist[hist["data"] >= data_ref - pd.Timedelta(59, unit="D")]
    prev = previsao[(previsao["loja_id"] == linha["loja_id"]) & (previsao["produto_id"] == linha["produto_id"])]
    prev = prev[prev["dia"] <= prazo + revisao]

    col1, col2 = st.columns([3, 2])
    with col1:
        st.plotly_chart(grafico_item(hist, prev, linha, prazo, revisao), width="stretch")
    with col2:
        st.markdown(f"""
<div class="info-box">
<p><strong>Conta da quantidade sugerida</strong></p>
<ul>
    <li>Demanda prevista em {prazo + revisao} dias: <strong>{formatar_numero(linha['demanda_prevista_LR'])}</strong></li>
    <li>+ Estoque de segurança: <strong>{formatar_numero(linha['estoque_seguranca'])}</strong>
    (erro típico do modelo: {linha['sigma_erro']:.0f} un./dia)</li>
    <li>− Estoque atual: <strong>{formatar_numero(linha['estoque_atual'])}</strong></li>
    <li>= Comprar: <strong>{formatar_numero(linha['quantidade_sugerida'])} unidades</strong>
    ({formatar_reais(linha['valor_compra'])})</li>
</ul>
<p><strong>O que pesa na previsão:</strong> sazonalidade do ano de ±{linha['amplitude_ano']:.0f} un./dia,
dia da semana de ±{linha['amplitude_semana']:.0f} un./dia e tendência de {linha['tendencia_ano']:+.0f} un./dia por ano.
O modelo não conhece promoções futuras: em semana de promoção, reforce o pedido.</p>
</div>
""", unsafe_allow_html=True)
