import pandas as pd
import streamlit as st

import vis_reposicao
from modelo import MINIMO_DIAS, preparar_planilha
from planilha import interpretar_arquivo, planilha_exemplo
from tema import aplicar_estilo, cabecalho

aplicar_estilo()


@st.cache_data(show_spinner="Ajustando o modelo para cada produto...")
def processar(conteudo, nome_arquivo):
    return preparar_planilha(interpretar_arquivo(conteudo, nome_arquivo))


cabecalho("Teste com seus dados")
st.markdown(f"""
<div class="info-box">
Envie o histórico de vendas do seu negócio e o StockFlow aplica o mesmo modelo da página <strong>Reposição</strong>:
regressão com calendário por produto, erro medido nos últimos dias do histórico e estoque de segurança.
O arquivo é usado só nesta sessão e <strong>não fica salvo</strong>.
</div>
""", unsafe_allow_html=True)

with st.expander("Formato da planilha", expanded=False):
    st.markdown(f"""
- **Obrigatórias:** `data`, `produto`, `quantidade_vendida`.
- **Para a reposição:** `estoque_atual` (o estoque no último dia) e, se quiser o valor da compra, `preco_unitario`.
- **Opcionais:** `loja_id` e `categoria`.
- Uma linha por produto e dia, **sem pular dias**: dia sem venda entra com quantidade zero.
- Pelo menos **{MINIMO_DIAS} dias** de histórico por produto.
- Formatos: CSV, Excel (.xlsx) ou Parquet. Também aceita os nomes de coluna da base do projeto (Silver e Gold).
- A venda registrada é usada como demanda: em dias de falta de produto, ela subestima a procura real.
""")
    st.download_button("Baixar planilha de exemplo (CSV)", planilha_exemplo(), "stockflow_exemplo.csv", "text/csv",
                       icon=":material/download:")

arquivo = st.file_uploader("Planilha de vendas", type=["csv", "xlsx", "parquet"])
usar_exemplo = st.toggle("Usar a planilha de exemplo", disabled=arquivo is not None)

if arquivo is not None:
    conteudo, nome = arquivo.getvalue(), arquivo.name
elif usar_exemplo:
    conteudo, nome = planilha_exemplo(), "stockflow_exemplo.csv"
else:
    st.info("Envie uma planilha ou ative a planilha de exemplo para ver a recomendação.")
    st.stop()

try:
    tabelas, avisos = processar(conteudo, nome)
except ValueError as exc:
    st.error(str(exc))
    st.stop()

if avisos:
    with st.expander(f"{len(avisos)} produto(s) ficaram de fora", expanded=tabelas is None, icon=":material/warning:"):
        st.markdown("\n".join(f"- {a}" for a in avisos))
if tabelas is None:
    st.stop()

wape = tabelas["reposicao"]["wape_teste"]
data_ref = pd.to_datetime(tabelas["reposicao"]["data_referencia"].iloc[0])
st.caption(f"{len(tabelas['reposicao'])} produto(s) · recomendação para {data_ref:%d/%m/%Y}, o último dia da planilha · "
           f"erro médio do modelo no teste (WAPE): {100 * wape.mean():.1f}%".replace(".", ",", 1))
vis_reposicao.mostrar(tabelas["reposicao"], tabelas["previsao"], tabelas["historico"], chave="upload")
