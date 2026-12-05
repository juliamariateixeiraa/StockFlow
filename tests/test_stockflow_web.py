import io
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'stockflow_final'))
from core import (inicializar,cadastrar,autenticar,interpretar_arquivo,
                  importar,obter_vendas,excluir_importacao,obter_importacoes,
                  planilha_exemplo,prever,reposicao,exportar_parquet)


@pytest.fixture
def bd(tmp_path):
    caminho = tmp_path / 'dados.sqlite3'
    inicializar(caminho)
    return caminho


def test_contas_senhas_e_isolamento(bd):
    a = cadastrar('a@teste.com','Loja A','senha_a_forte',bd)
    b = cadastrar('b@teste.com','Loja B','senha_b_forte',bd)
    assert autenticar('A@TESTE.COM','senha_a_forte',bd)['id'] == a
    assert autenticar('a@teste.com','senha_incorreta',bd) is None
    assert autenticar('inexistente@teste.com','senha_incorreta',bd) is None
    importar(a,planilha_exemplo(),'modelo.csv',bd)
    assert len(obter_vendas(a,bd)) == 200
    assert obter_vendas(b,bd).empty
    imp = obter_importacoes(a,bd).iloc[0]['id']
    assert not excluir_importacao(b,int(imp),bd)
    assert len(obter_vendas(a,bd)) == 200
    assert excluir_importacao(a,int(imp),bd)
    assert obter_vendas(a,bd).empty


def test_validacao_planilha():
    original = planilha_exemplo()
    assert len(interpretar_arquivo(original,'arquivo.csv')) == 200
    xlsx = io.BytesIO()
    pd.read_csv(io.BytesIO(original)).to_excel(xlsx,index=False)
    assert len(interpretar_arquivo(xlsx.getvalue(),'arquivo.xlsx')) == 200
    with pytest.raises(ValueError, match='obrigatórias'):
        interpretar_arquivo(b'data,produto\n2026-01-01,Arroz','erro.csv')
    with pytest.raises(ValueError, match='negativos'):
        interpretar_arquivo(b'data,produto,quantidade_vendida\n2026-01-01,Arroz,-1','erro.csv')


def test_previsao_reposicao_e_arquivo_duplicado(bd):
    uid=cadastrar('teste@teste.com','Loja','senha_muito_forte',bd)
    assert importar(uid,planilha_exemplo(),'modelo.csv',bd)['linhas'] == 200
    assert importar(uid,planilha_exemplo(),'modelo.csv',bd)['duplicado']
    vendas=obter_vendas(uid,bd)
    assert len(vendas)==200
    resultado=prever(vendas,'Arroz 1kg',7,'Média móvel (7d)')
    assert resultado['total']>0
    assert len(resultado['diaria'])==7
    compra=reposicao(vendas,'Arroz 1kg',resultado,prazo=3,revisao=4)
    assert compra['sugestao']>=0
    with pytest.raises(ValueError,match='cobrir'):
        reposicao(vendas,'Arroz 1kg',resultado,prazo=5,revisao=5)


def test_lacunas_na_serie_impedem_previsao():
    datas=pd.to_datetime(['2026-01-01','2026-01-03','2026-01-04',
        '2026-01-05','2026-01-06','2026-01-07','2026-01-08'])
    vendas=pd.DataFrame({'data':datas,'produto':['Arroz']*7,'quantidade_vendida':[1]*7})
    with pytest.raises(ValueError,match='dias sem registro'):
        prever(vendas,'Arroz',7)


def test_arima_e_escolha_automatica_por_produto():
    from importlib.util import module_from_spec, spec_from_file_location
    motor_path = Path(__file__).resolve().parents[1] / 'experiments' / 'sprint4_previsao' / 'motor.py'
    spec = spec_from_file_location('teste_motor_sf', motor_path)
    motor = module_from_spec(spec)
    spec.loader.exec_module(motor)
    assert 'ARIMA (1,1,1)' in motor.METODOS
    assert 'Regressão (calendário)' not in motor.METODOS
    df = interpretar_arquivo(planilha_exemplo(), 'modelo.csv')
    df['data'] = pd.to_datetime(df['data'])
    automatico = prever(df, 'Arroz 1kg', 7, 'Automático (melhor por produto)')
    assert automatico['metodo'] in motor.METODOS
    assert len(automatico['comparacao']) >= 2
    assert automatico['comparacao'][0]['metodo'] == automatico['metodo']
    assert automatico['comparacao'][0]['mae_total'] <= automatico['comparacao'][-1]['mae_total']
    arima = prever(df, 'Feijão 1kg', 7, 'ARIMA (1,1,1)')
    assert arima['total'] >= 0
    assert arima['metodo'] == 'ARIMA (1,1,1)'
    fallback = prever(df, 'Feijão 1kg', 30, 'Automático (melhor por produto)')
    assert fallback['metodo'] == 'Média móvel (7d)'
    assert fallback['aviso']


def test_arquivo_parquet_importacao_exportacao_e_isolamento(bd):
    pytest.importorskip('pyarrow')
    modelo = interpretar_arquivo(planilha_exemplo(), 'modelo.csv')
    conteudo = exportar_parquet(modelo)
    recebido = interpretar_arquivo(conteudo, 'VENDAS.PARQUET')
    assert len(recebido) == len(modelo)
    assert set(recebido['produto']) == set(modelo['produto'])
    assert recebido['quantidade_vendida'].sum() == modelo['quantidade_vendida'].sum()
    usuario_a = cadastrar('parquet_a@teste.com', 'Loja A', 'senha_muito_forte', bd)
    usuario_b = cadastrar('parquet_b@teste.com', 'Loja B', 'senha_muito_forte', bd)
    assert importar(usuario_a, conteudo, 'vendas.parquet', bd)['linhas'] == 200
    assert importar(usuario_a, conteudo, 'vendas.parquet', bd)['duplicado']
    assert obter_vendas(usuario_b, bd).empty
    exportadas = exportar_parquet(obter_vendas(usuario_a, bd))
    assert len(pd.read_parquet(io.BytesIO(exportadas))) == 200

def test_parquet_sem_colunas_necessarias():
    pytest.importorskip('pyarrow')
    conteudo = exportar_parquet(pd.DataFrame({'produto': ['Arroz'], 'quantidade_vendida': [3]}))
    with pytest.raises(ValueError, match='obrigatórias'):
        interpretar_arquivo(conteudo, 'sem_data.parquet')


def test_colunas_originais_silver_gold_e_lojas(bd):
    dados = pd.DataFrame({
        'data': pd.date_range('2024-01-01', periods=5).tolist()*2,
        'loja_id': ['S001']*5+['S002']*5,
        'produto_id': ['P0001']*10,
        'unidades_vendidas': [3]*5+[4]*5,
        'estoque': [20]*10,
        'preco': [7.5]*10,
        'categoria': ['Mercearia']*10,
        'demanda': [999]*10,
    })
    raw = dados.to_csv(index=False).encode()
    df = interpretar_arquivo(raw, 'silver.csv')
    assert set(df['produto']) == {'S001 · P0001','S002 · P0001'}
    assert df['quantidade_vendida'].sum() == 35
    uid = cadastrar('lojas@teste.com','Teste','senha_muito_forte',bd)
    assert importar(uid,raw,'silver.csv',bd)['linhas'] == 10
    assert len(obter_vendas(uid,bd)) == 10


def test_limite_76000_linhas_csv():
    data = '2024-01-01,S001,P0001,1,20'
    conteudo = ('data,loja_id,produto_id,unidades_vendidas,estoque\n' +
                '\n'.join([data] * 76000)).encode()
    df = interpretar_arquivo(conteudo, 'silver.csv')
    assert len(df) == 76000
    assert df['produto'].iloc[0] == 'S001 · P0001'


def test_reposicao_nao_e_historico():
    conteudo = b'loja_id,produto_id,quantidade_sugerida\nS001,P0001,12'
    with pytest.raises(ValueError, match='relat.rio de recomenda'):
        interpretar_arquivo(conteudo,'reposicao.csv')
