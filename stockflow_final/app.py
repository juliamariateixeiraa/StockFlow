"""StockFlow Web — executar na raiz: streamlit run stockflow_final/app.py"""
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
from core import (inicializar, cadastrar, autenticar, interpretar_arquivo,
    importar, obter_vendas, obter_importacoes, excluir_importacao, prever,
    reposicao, planilha_exemplo, exportar_parquet)

st.set_page_config(page_title='StockFlow | Previsão de estoque', page_icon='📦', layout='wide')
st.markdown('''<style>
.block-container {max-width: 1320px; padding-top: 2rem;}
[data-testid="stMetric"] {background:var(--secondary-background-color);border:1px solid var(--secondary-background-color);border-radius:12px;padding:14px;}
[data-testid="stSidebar"] {background:var(--secondary-background-color);}
h1,h2,h3 {letter-spacing:-.025em;}
</style>''', unsafe_allow_html=True)
inicializar()


def logar():
    st.title('📦 StockFlow')
    st.caption('Previsão de demanda e reposição de estoque para pequenos negócios')
    st.info('Versão acadêmica de demonstração. Contas e dados ficam no banco SQLite local. Não publique com dados reais antes de configurar armazenamento e segurança de produção.')
    a, b, c = st.columns([1, 2, 1])
    with b:
        entrar, criar = st.tabs(['Entrar', 'Criar conta'])
        with entrar:
            with st.form('form_entrar'):
                email = st.text_input('E-mail')
                senha = st.text_input('Senha', type='password')
                enviar = st.form_submit_button('Entrar', width='stretch', type='primary')
            if enviar:
                usuario = autenticar(email, senha)
                if usuario:
                    st.session_state.usuario = usuario
                    st.rerun()
                else:
                    st.error('E-mail ou senha incorretos.')
        with criar:
            with st.form('form_cadastro'):
                nome = st.text_input('Seu nome')
                email_novo = st.text_input('E-mail para cadastro')
                senha_nova = st.text_input('Senha (mínimo 8 caracteres)', type='password')
                confirmar = st.text_input('Confirme a senha', type='password')
                registrar = st.form_submit_button('Criar conta', width='stretch')
            if registrar:
                if senha_nova != confirmar:
                    st.error('As senhas não coincidem.')
                else:
                    try:
                        cadastrar(email_novo, nome, senha_nova)
                        st.success('Conta criada! Entre usando a aba Entrar.')
                    except ValueError as exc:
                        st.error(str(exc))


def visao_geral(vendas):
    st.title('Visão geral')
    st.caption('Indicadores extraídos exclusivamente das planilhas enviadas pela sua conta.')
    if vendas.empty:
        st.info('Sua loja ainda não possui dados. Abra **Importar dados** para enviar uma planilha ou experimentar nosso modelo.')
        return
    itens = vendas['produto'].nunique()
    registros = len(vendas)
    unidades = vendas['quantidade_vendida'].sum()
    data = vendas['data'].max()
    c1,c2,c3,c4 = st.columns(4)
    c1.metric('Produtos', f'{itens}')
    c2.metric('Linhas importadas', f'{registros:,}'.replace(',', '.'))
    c3.metric('Unidades vendidas no histórico', f'{unidades:,.0f}'.replace(',', '.'))
    c4.metric('Última venda registrada', data.strftime('%d/%m/%Y'))
    dia = vendas.groupby('data', as_index=False)['quantidade_vendida'].sum()
    fig = go.Figure(go.Scatter(x=dia['data'], y=dia['quantidade_vendida'], mode='lines', fill='tozeroy', name='Vendas'))
    fig.update_layout(title='Vendas registradas por dia', xaxis_title='Data', yaxis_title='Unidades vendidas', height=370)
    st.plotly_chart(fig, width='stretch')
    tabela = (vendas.groupby('produto',as_index=False)['quantidade_vendida']
             .sum().sort_values('quantidade_vendida', ascending=False))
    st.subheader('Produtos mais vendidos')
    st.dataframe(tabela.rename(columns={'produto':'Produto','quantidade_vendida':'Unidades vendidas'}), hide_index=True, width='stretch')
    st.caption('Estoque mais recente será usado na reposição; linhas de diferentes importações são somadas. Evite importar períodos sobrepostos.')


def importar_dados(usuario):
    st.title('Importar dados')
    st.write('Envie vendas do seu negócio em **CSV, Excel (.xlsx) ou Parquet (.parquet)**. Cada linha representa vendas de um produto em determinada data.')
    st.info('Datasets do projeto: **vendas_tratadas.parquet (Silver)** e **vendas_analise.parquet (Gold)** são históricos válidos. **reposicao.parquet** é um relatório agregado, não deve ser importado como vendas. O sistema diferencia produtos por loja automaticamente.')
    st.download_button('⬇️ Baixar planilha modelo (CSV)', planilha_exemplo(), 'stockflow_modelo.csv', 'text/csv')
    with st.expander('Formato aceito e dicas', expanded=True):
        st.markdown('**Obrigatórias:** `data`, `produto`, `quantidade_vendida`. **Opcionais:** `estoque_atual`, `preco_unitario`, `categoria`.')
        st.caption('Aceita também data, produto_id, loja_id, unidades_vendidas e estoque da base Silver/Gold. Limite: 100.000 linhas e 25 MB. Use datas AAAA-MM-DD ou DD/MM/AAAA, sem números negativos. Dias sem venda precisam ter linha com quantidade 0 para uma previsão contínua. Estoque atual deve refletir a posição na data registrada.')
        st.dataframe(pd.read_csv(__import__('io').BytesIO(planilha_exemplo())).head(5), hide_index=True, width='stretch')
    arquivo = st.file_uploader('Selecione seu arquivo', type=['csv','xlsx','parquet'], accept_multiple_files=False)
    if arquivo:
        conteudo = arquivo.getvalue()
        try:
            dados = interpretar_arquivo(conteudo, arquivo.name)
        except ValueError as exc:
            st.error(str(exc))
        else:
            st.success(f'Arquivo válido: {len(dados)} linhas e {dados.produto.nunique()} produtos.')
            st.dataframe(dados.head(20), hide_index=True, width='stretch')
            st.warning('Importe somente períodos ainda não cadastrados. Arquivos diferentes com vendas repetidas podem duplicar os totais.')
            if st.button('Confirmar importação', type='primary'):
                try:
                    resultado = importar(usuario['id'], conteudo, arquivo.name)
                    if resultado['duplicado']:
                        st.warning('Esse mesmo arquivo já foi importado nesta conta.')
                    else:
                        st.success(f"{resultado['linhas']} linhas importadas com sucesso.")
                        st.session_state.pop('previsao_atual', None)
                except ValueError as exc:
                    st.error(str(exc))
    vendas_atuais = obter_vendas(usuario['id'])
    if not vendas_atuais.empty:
        st.subheader('Exportar dados da sua loja')
        st.caption('Baixe somente as vendas desta conta, com colunas padronizadas, em formato Parquet.')
        try:
            st.download_button('⬇️ Exportar minhas vendas (Parquet)',
                data=exportar_parquet(vendas_atuais), file_name='stockflow_vendas.parquet',
                mime='application/octet-stream')
        except ValueError as exc:
            st.warning(str(exc))
    historico = obter_importacoes(usuario['id'])
    st.subheader('Arquivos importados')
    if historico.empty:
        st.caption('Nenhuma importação até o momento.')
    else:
        st.dataframe(historico.rename(columns={'id':'ID','nome_arquivo':'Arquivo','quantidade_linhas':'Linhas','criado_em':'Data de importação'}), hide_index=True, width='stretch')
        with st.expander('Excluir uma importação'):
            opcoes = {f"#{int(r.id)} · {r.nome_arquivo} ({r.quantidade_linhas} linhas)": int(r.id) for r in historico.itertuples()}
            selecionado = st.selectbox('Arquivo', list(opcoes))
            concorda = st.checkbox('Confirmo que quero excluir todas as vendas deste arquivo.')
            if st.button('Excluir arquivo', disabled=not concorda):
                if excluir_importacao(usuario['id'], opcoes[selecionado]):
                    st.session_state.pop('previsao_atual', None); st.success('Importação excluída.'); st.rerun()


def pagina_previsao(vendas):
    st.title('Previsão de demanda')
    if vendas.empty:
        st.info('Importe uma planilha primeiro.')
        return
    produtos = sorted(vendas['produto'].unique().tolist())
    a,b,c = st.columns([2,1,2])
    with a: produto = st.selectbox('Produto', produtos)
    with b: dias = st.selectbox('Prever próximos', [7,14,30], format_func=lambda d:f'{d} dias')
    metodos = ['Média móvel (7d)', 'Média de períodos', 'Holt / Holt-Winters',
               'Regressão Ridge', 'Ingênua (último dia)', 'Ingênua sazonal (7d)']
    metodos = ['Automático (melhor por produto)'] + metodos + ['ARIMA (1,1,1)']
    with c: metodo = st.selectbox('Método', metodos, help='Automático compara os métodos com períodos históricos não usados no treino. Métodos completos exigem 90 dias de histórico.')
    st.caption('A previsão é gerada ao clicar, usando as vendas da sua conta, sem consultar dados de outros comerciantes.')
    if st.button('Gerar previsão', type='primary'):
        try:
            resultado = prever(vendas, produto, dias, metodo)
            st.session_state['previsao_atual'] = (produto, dias, metodo, resultado)
        except Exception as exc:
            st.session_state.pop('previsao_atual', None)
            st.error(f'Não foi possível calcular: {exc}')
    guardado = st.session_state.get('previsao_atual')
    if guardado and guardado[:3] == (produto,dias,metodo):
        resultado = guardado[3]
        st.metric(f'Demanda prevista em {dias} dias', f"{resultado['total']:.1f} unidades")
        st.caption(f"Método selecionado: {resultado['metodo']} · Origem: {resultado['origem']} · Previsão total agregada")
        if resultado.get('aviso'):
            st.warning(resultado['aviso'])
        if resultado.get('comparacao'):
            st.subheader('Validação dos métodos neste produto')
            tabela_erros = pd.DataFrame(resultado['comparacao'])
            tabela_erros['mae_total'] = tabela_erros['mae_total'].round(2)
            st.dataframe(tabela_erros.rename(columns={'metodo':'Método',
                'mae_total':'Erro absoluto médio (unidades no período)',
                'janelas':'Janelas de validação'}), hide_index=True, width='stretch')
            st.caption('Comparação temporal por produto. Menor erro é melhor; o erro é do total previsto por horizonte, não de cada dia.')
        historico = resultado['historico']
        futuro = resultado['diaria']
        fig = go.Figure()
        fig.add_scatter(x=historico.tail(90).index, y=historico.tail(90).values, name='Vendas reais', mode='lines')
        fig.add_scatter(x=futuro['data'], y=futuro['demanda_prevista'], name='Média diária ilustrativa da previsão', mode='lines', line=dict(dash='dash'))
        fig.update_layout(height=410, title=f'Histórico e demanda estimada — {produto}', xaxis_title='Data', yaxis_title='Unidades')
        st.plotly_chart(fig, width='stretch')
        st.info('Os métodos originais estimam um TOTAL para o período. A linha futura mostra esse total distribuído uniformemente por dia apenas para visualização, não uma previsão diária independente.')
        st.subheader('Sugestão de reposição')
        prazo = st.number_input('Prazo de entrega (dias)', min_value=1, max_value=30, value=3, step=1)
        revisao = st.number_input('Intervalo entre revisões do estoque (dias)', min_value=1, max_value=30, value=4, step=1)
        seguranca = st.number_input('Estoque de segurança adicional (unidades)', min_value=0, max_value=100000, value=0, step=1)
        try:
            rep = reposicao(vendas, produto, resultado, prazo, revisao, seguranca)
            x,y,z = st.columns(3)
            x.metric('Estoque informado', f"{rep['estoque']:.0f} un.")
            y.metric('Cobertura calculada', f"{rep['cobertura']} dias")
            z.metric('Compra sugerida', f"{rep['sugestao']} un.")
            if rep['custo'] is not None:
                st.caption(f"Custo estimado (com base no preço informado): R$ {rep['custo']:,.2f}")
            st.caption('Regra simplificada: teto(demanda média prevista × (prazo + revisão) + segurança − estoque atual), mínimo zero. Não substitui o modelo probabilístico do notebook de reposição.')
            csv = pd.DataFrame([{'produto':produto, 'horizonte_dias':dias, 'metodo':resultado['metodo'],
                'demanda_prevista':round(resultado['total'],2), 'estoque_atual':rep['estoque'],
                'compra_sugerida':rep['sugestao']}]).to_csv(index=False).encode('utf-8-sig')
            st.download_button('⬇️ Exportar recomendação (CSV)', csv, f'reposicao_{produto[:30]}.csv', 'text/csv')
            dados_recomendacao = pd.DataFrame([{'produto': produto, 'horizonte_dias': dias,
                'metodo': resultado['metodo'], 'demanda_prevista': round(resultado['total'], 2),
                'estoque_atual': rep['estoque'], 'compra_sugerida': rep['sugestao']}])
            try:
                st.download_button('⬇️ Exportar recomendação (Parquet)',
                    data=exportar_parquet(dados_recomendacao),
                    file_name=f'reposicao_{produto[:30]}.parquet', mime='application/octet-stream')
            except ValueError as exc:
                st.warning(str(exc))
        except ValueError as exc:
            st.warning(str(exc))


usuario = st.session_state.get('usuario')
if not usuario:
    logar()
else:
    with st.sidebar:
        st.title('📦 StockFlow')
        st.write(f"Olá, **{usuario['nome']}**")
        st.caption(usuario['email'])
        pagina = st.radio('Navegação', ['Visão geral','Importar dados','Previsões e reposição'])
        st.divider()
        if st.button('Sair da conta'):
            st.session_state.clear(); st.rerun()
        st.caption('Protótipo acadêmico · Dados locais')
    vendas = obter_vendas(usuario['id'])
    if pagina == 'Visão geral':
        visao_geral(vendas)
    elif pagina == 'Importar dados':
        importar_dados(usuario)
    else:
        pagina_previsao(vendas)
