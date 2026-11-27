import io
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / 'stockflow_final'))
from modelo import ITEM, Z_NIVEL, calcular_reposicao, modelar, preparar_planilha
from planilha import exportar_parquet, interpretar_arquivo, planilha_exemplo

GOLD = RAIZ / 'data' / 'gold'


@pytest.fixture(scope='module')
def gold():
    return (pd.read_parquet(GOLD / 'reposicao.parquet'),
            pd.read_parquet(GOLD / 'reposicao_previsao_diaria.parquet'),
            pd.read_parquet(GOLD / 'vendas_analise.parquet'))


def test_reposicao_reproduz_notebook_03(gold):
    reposicao, previsao, _ = gold
    r = calcular_reposicao(reposicao, previsao, 1, 7, Z_NIVEL['95%'])
    assert (r['quantidade_sugerida'].to_numpy() == reposicao['quantidade_sugerida'].to_numpy()).all()
    assert (r['alerta'].to_numpy() == reposicao['alerta'].to_numpy()).all()
    assert np.allclose(r['ponto_pedido'], reposicao['ponto_pedido'], rtol=1e-4)


def test_modelo_reproduz_erro_e_previsao_do_notebook_03(gold):
    reposicao, previsao, historico = gold
    series = {k: g.set_index('data')['demanda'].astype(float)
              for k, g in historico.sort_values('data').groupby(ITEM)}
    erro_item, prevista = modelar(series, historico['data'].max())
    esperado = reposicao.set_index(ITEM)
    obtido = erro_item.set_index(ITEM).loc[esperado.index]
    assert np.allclose(obtido['sigma_erro'], esperado['sigma_erro'])
    assert np.allclose(obtido['rho_erro'], esperado['rho_erro'])
    assert np.allclose(obtido['amplitude_ano'], esperado['amplitude_ano'])
    assert np.allclose(prevista.sort_values(ITEM + ['dia'])['demanda_prevista'],
                       previsao.sort_values(ITEM + ['dia'])['demanda_prevista'])


def test_planilha_exemplo_vira_recomendacao():
    tabelas, avisos = preparar_planilha(interpretar_arquivo(planilha_exemplo(), 'modelo.csv'))
    assert avisos == []
    rep = calcular_reposicao(tabelas['reposicao'], tabelas['previsao'], 1, 7, Z_NIVEL['95%'])
    assert set(rep['produto_id']) == {'Arroz 1kg', 'Feijão 1kg'}
    assert (rep['quantidade_sugerida'] >= 0).all()
    assert not rep[['sigma_erro', 'ponto_pedido', 'valor_compra']].isna().any().any()
    assert len(tabelas['previsao']) == 2 * 30


def test_itens_sem_condicao_de_prever_viram_aviso():
    vendas = interpretar_arquivo(planilha_exemplo(), 'modelo.csv')
    vendas = vendas[~((vendas['produto_id'] == 'Feijão 1kg') & (vendas['data'] == '2026-02-10'))]
    tabelas, avisos = preparar_planilha(vendas)
    assert set(tabelas['reposicao']['produto_id']) == {'Arroz 1kg'}
    assert 'dias sem registro' in avisos[0]
    curta = interpretar_arquivo(planilha_exemplo(), 'modelo.csv').head(40)
    tabelas, avisos = preparar_planilha(curta)
    assert tabelas is None and 'pelo menos' in avisos[0]


def test_validacao_planilha():
    original = planilha_exemplo()
    assert len(interpretar_arquivo(original, 'arquivo.csv')) == 200
    xlsx = io.BytesIO()
    pd.read_csv(io.BytesIO(original)).to_excel(xlsx, index=False)
    assert len(interpretar_arquivo(xlsx.getvalue(), 'arquivo.xlsx')) == 200
    with pytest.raises(ValueError, match='obrigatórias'):
        interpretar_arquivo(b'data,produto\n2026-01-01,Arroz', 'erro.csv')
    with pytest.raises(ValueError, match='negativos'):
        interpretar_arquivo(b'data,produto,quantidade_vendida\n2026-01-01,Arroz,-1', 'erro.csv')


def test_parquet_ida_e_volta():
    modelo = interpretar_arquivo(planilha_exemplo(), 'modelo.csv')
    recebido = interpretar_arquivo(exportar_parquet(modelo), 'VENDAS.PARQUET')
    assert len(recebido) == len(modelo)
    assert recebido['quantidade_vendida'].sum() == modelo['quantidade_vendida'].sum()
    with pytest.raises(ValueError, match='obrigatórias'):
        interpretar_arquivo(exportar_parquet(pd.DataFrame({'produto': ['Arroz'], 'quantidade_vendida': [3]})), 'sem_data.parquet')


def test_colunas_originais_silver_gold_e_lojas():
    dados = pd.DataFrame({
        'data': pd.date_range('2024-01-01', periods=5).tolist() * 2,
        'loja_id': ['S001'] * 5 + ['S002'] * 5,
        'produto_id': ['P0001'] * 10,
        'unidades_vendidas': [3] * 5 + [4] * 5,
        'estoque': [20] * 10,
        'preco': [7.5] * 10,
        'categoria': ['Mercearia'] * 10,
    })
    df = interpretar_arquivo(dados.to_csv(index=False).encode(), 'silver.csv')
    assert set(zip(df['loja_id'], df['produto_id'])) == {('S001', 'P0001'), ('S002', 'P0001')}
    assert df['quantidade_vendida'].sum() == 35


def test_reposicao_nao_e_historico():
    with pytest.raises(ValueError, match='relat.rio de recomenda'):
        interpretar_arquivo(b'loja_id,produto_id,quantidade_sugerida\nS001,P0001,12', 'reposicao.csv')
