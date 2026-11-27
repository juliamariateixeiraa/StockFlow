from pathlib import Path
import pandas as pd
import streamlit as st

import vis_reposicao
from tema import aplicar_estilo, cabecalho

aplicar_estilo()


@st.cache_data
def carregar_dados():
    gold = Path(__file__).resolve().parents[2] / "data" / "gold"
    arquivos = {
        "reposicao": gold / "reposicao.parquet",
        "previsao": gold / "reposicao_previsao_diaria.parquet",
        "historico": gold / "vendas_analise.parquet",
    }
    faltando = [str(a) for a in arquivos.values() if not a.exists()]
    if faltando:
        st.error("Não encontrei as tabelas Gold da reposição.")
        st.code("\n".join(faltando))
        st.info("Rode o notebook notebooks/03_reposicao.ipynb para gerar as tabelas.")
        st.stop()

    reposicao = pd.read_parquet(arquivos["reposicao"])
    previsao = pd.read_parquet(arquivos["previsao"])
    historico = pd.read_parquet(arquivos["historico"], columns=["data", "loja_id", "produto_id", "demanda", "estoque"])
    return reposicao, previsao, historico


reposicao, previsao, historico = carregar_dados()
data_ref = pd.to_datetime(reposicao["data_referencia"].iloc[0])

cabecalho("O que comprar hoje")
st.markdown(f"""
<div class="info-box">
Recomendação de compra para <strong>{data_ref:%d/%m/%Y}</strong>, o último dia da base. Para cada loja × produto, a
previsão de demanda (regressão com calendário, escolhida na Sprint 4) vira um <strong>ponto de pedido</strong> e uma
<strong>quantidade sugerida</strong>, com um estoque de segurança que cobre o erro do modelo. Mude o prazo, a revisão
e o nível de serviço na barra lateral para ver como a sugestão muda.
</div>
""", unsafe_allow_html=True)

vis_reposicao.mostrar(reposicao, previsao, historico, chave="gold")

st.markdown("## A regra funciona?")
st.markdown("""
<div class="info-box">
<p>Teste com os últimos 84 dias da base (notebook 03, seção 10). A regra foi simulada com a demanda real e comparada
com a reposição que aconteceu de verdade. Prazo de 1 dia e nível de serviço de 95%:</p>
<ul>
    <li><strong>Reposição real da base:</strong> falta de produto em 14,3% dos dias, 93,9% da demanda atendida.</li>
    <li><strong>StockFlow, revisão diária:</strong> 3,4% dos dias com falta e estoque médio 24% <em>menor</em>.</li>
    <li><strong>StockFlow, revisão a cada 3 dias:</strong> 1,3% dos dias com falta, com menos pedidos que a base.</li>
    <li><strong>StockFlow, revisão semanal:</strong> 0,6% dos dias com falta, mas mais que o dobro de estoque.</li>
</ul>
<p>Dados sintéticos: os números mostram o comportamento da regra, não um resultado garantido em uma loja real.</p>
</div>
""", unsafe_allow_html=True)
