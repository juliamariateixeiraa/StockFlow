"""Leitura e validação da planilha de vendas enviada na página "Seus dados"."""
import io
from pathlib import Path

import numpy as np
import pandas as pd

COLUNAS = ['data', 'loja_id', 'produto_id', 'quantidade_vendida', 'estoque_atual', 'preco_unitario', 'categoria']
_ALIASES = {
    'data': ['data', 'date', 'data_venda'],
    'produto_id': ['produto', 'product id', 'product_id', 'produto_id', 'nome_produto'],
    'quantidade_vendida': ['quantidade_vendida', 'quantidade vendida', 'unidades_vendidas', 'units sold', 'units_sold', 'vendas'],
    'estoque_atual': ['estoque_atual', 'estoque atual', 'inventory level', 'inventory_level', 'estoque'],
    'preco_unitario': ['preco_unitario', 'preco', 'preço', 'price', 'valor_unitario'],
    'categoria': ['categoria', 'category'],
    'loja_id': ['loja_id', 'store_id', 'store id', 'loja'],
}


def _normalizar_nome(nome):
    import unicodedata
    return ''.join(c for c in unicodedata.normalize('NFKD', str(nome).lower().strip()) if not unicodedata.combining(c)).replace('-', '_').replace(' ', '_')


def interpretar_arquivo(conteudo: bytes, nome_arquivo: str):
    extensao = Path(nome_arquivo).suffix.lower()
    if not conteudo:
        raise ValueError('O arquivo está vazio.')
    if len(conteudo) > 25 * 1024 * 1024:
        raise ValueError('Limite de 25 MB por arquivo.')
    try:
        if extensao == '.csv':
            try:
                df = pd.read_csv(io.BytesIO(conteudo), sep=None, engine='python', encoding='utf-8-sig')
            except UnicodeDecodeError:
                df = pd.read_csv(io.BytesIO(conteudo), sep=None, engine='python', encoding='latin1')
        elif extensao == '.xlsx':
            df = pd.read_excel(io.BytesIO(conteudo), engine='openpyxl')
        elif extensao == '.parquet':
            try:
                df = pd.read_parquet(io.BytesIO(conteudo), engine='pyarrow')
            except ImportError as exc:
                raise ValueError('Para ler Parquet, instale pyarrow: python -m pip install pyarrow') from exc
        else:
            raise ValueError('Envie um arquivo .csv, .xlsx ou .parquet.')
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f'Não foi possível ler a planilha: {exc}') from exc
    if df.empty:
        raise ValueError('A planilha não contém vendas.')
    normalizadas = {_normalizar_nome(c): c for c in df.columns}
    renomear = {}
    for destino, aliases in _ALIASES.items():
        for alias in aliases:
            chave = _normalizar_nome(alias)
            if chave in normalizadas:
                renomear[normalizadas[chave]] = destino
                break
    df = df.rename(columns=renomear)
    # Gold reposicao é um relatório agregado, não contém histórico diário.
    if {'loja_id', 'produto_id', 'quantidade_sugerida'}.issubset(df.columns) and 'data' not in df.columns:
        raise ValueError('reposicao.parquet é um relatório de recomendações, não um histórico de vendas. Envie vendas_tratadas.parquet (Silver) ou vendas_analise.parquet (Gold).')
    obrigatorias = ['data','produto_id','quantidade_vendida']
    faltantes = [c for c in obrigatorias if c not in df.columns]
    if faltantes:
        raise ValueError('Colunas obrigatórias ausentes: ' + ', '.join(faltantes).replace('produto_id', 'produto'))
    if df.columns.duplicated().any():
        raise ValueError('A planilha possui colunas duplicadas ou equivalentes.')
    df = df.copy()
    # Dados originais têm 5 lojas com produtos de mesmo ID: o item é o par loja × produto.
    # Sem a coluna de loja, a planilha é tratada como de uma loja só.
    if 'loja_id' in df.columns:
        if df['loja_id'].isna().any() or df['loja_id'].astype('string').str.strip().eq('').any():
            raise ValueError('Há lojas sem identificação em loja_id.')
    else:
        df['loja_id'] = 'Loja única'
    for coluna in COLUNAS:
        if coluna not in df:
            df[coluna] = None
    df = df[COLUNAS]
    datas = pd.to_datetime(df['data'], errors='coerce', format='mixed', dayfirst=True)
    if datas.isna().any():
        raise ValueError(f'Data inválida na linha {int(np.flatnonzero(datas.isna())[0]) + 2}. Use AAAA-MM-DD ou DD/MM/AAAA.')
    df['data'] = datas.dt.strftime('%Y-%m-%d')
    for coluna in ['loja_id', 'produto_id']:
        df[coluna] = df[coluna].astype('string').str.strip()
    if df['produto_id'].isna().any() or (df['produto_id'] == '').any():
        raise ValueError('Há produtos sem identificação.')
    if df['produto_id'].str.len().gt(120).any():
        raise ValueError('Identificação de produto excede 120 caracteres.')
    for coluna in ['quantidade_vendida','estoque_atual','preco_unitario']:
        bruto = df[coluna]
        convertido = pd.to_numeric(bruto, errors='coerce')
        if coluna == 'quantidade_vendida' and convertido.isna().any():
            raise ValueError('Há quantidades vendidas inválidas. Use números sem letras.')
        if coluna != 'quantidade_vendida' and convertido.isna().any() and bruto.notna().sum() != convertido.notna().sum():
            raise ValueError(f'Valores inválidos em {coluna}.')
        if (convertido.dropna() < 0).any() or (~np.isfinite(convertido.dropna())).any():
            raise ValueError(f'Valores negativos ou infinitos não são permitidos em {coluna}.')
        df[coluna] = convertido.astype(float)
    df['categoria'] = df['categoria'].fillna('Sem categoria').astype(str).str.strip().str.slice(0, 120)
    if len(df) > 100000:
        raise ValueError('Máximo de 100.000 linhas por planilha.')
    return df.reset_index(drop=True)


def exportar_parquet(df: pd.DataFrame) -> bytes:
    """Gera arquivo Parquet em memória preservando colunas e tipos de dados."""
    saida = io.BytesIO()
    try:
        df.to_parquet(saida, engine='pyarrow', index=False)
    except ImportError as exc:
        raise ValueError('Para exportar Parquet, instale pyarrow: python -m pip install pyarrow') from exc
    return saida.getvalue()


def planilha_exemplo():
    datas = pd.date_range('2026-01-01', periods=100)
    linhas = []
    for dia, data in enumerate(datas):
        for produto, base, estoque in [('Arroz 1kg', 12, 80), ('Feijão 1kg', 8, 45)]:
            linhas.append({'data': data.strftime('%Y-%m-%d'), 'produto': produto,
                           'quantidade_vendida': base + (dia % 7) * 2,
                           'estoque_atual': estoque, 'preco_unitario': 7.5 if produto.startswith('Arroz') else 9.9,
                           'categoria': 'Mercearia'})
    return pd.DataFrame(linhas).to_csv(index=False).encode('utf-8-sig')
