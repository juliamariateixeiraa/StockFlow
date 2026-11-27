"""StockFlow — executar dentro da pasta (para carregar o tema):
cd stockflow_final && streamlit run app.py"""
import streamlit as st

st.set_page_config(page_title="StockFlow | Previsão de estoque", page_icon=":material/inventory_2:", layout="wide")

navegacao = st.navigation([
    st.Page("paginas/panorama.py", title="Panorama", icon=":material/bar_chart:", default=True),
    st.Page("paginas/reposicao.py", title="Reposição", icon=":material/shopping_cart:"),
    st.Page("paginas/seus_dados.py", title="Teste com seus dados", icon=":material/upload_file:"),
])
navegacao.run()
