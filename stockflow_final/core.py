"""Regras de negócio do StockFlow Web, independentes da interface."""
from __future__ import annotations

import hashlib
import io
import math
import os
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

DB_DEFAULT = Path(__file__).resolve().parents[1] / 'db' / 'stockflow_web.sqlite3'
COLUNAS = ['data', 'produto', 'quantidade_vendida', 'estoque_atual', 'preco_unitario', 'categoria']
_ALIASES = {
    'data': ['data', 'date', 'data_venda'],
    'produto': ['produto', 'product id', 'product_id', 'produto_id', 'nome_produto'],
    'quantidade_vendida': ['quantidade_vendida', 'quantidade vendida', 'unidades_vendidas', 'units sold', 'units_sold', 'vendas'],
    'estoque_atual': ['estoque_atual', 'estoque atual', 'inventory level', 'inventory_level', 'estoque'],
    'preco_unitario': ['preco_unitario', 'preco', 'preço', 'price', 'valor_unitario'],
    'categoria': ['categoria', 'category'],
    'loja_id': ['loja_id', 'store_id', 'store id', 'loja'],
}


def caminho_banco(caminho=None):
    """Resolve o banco em tempo de chamada, permitindo testes e implantação."""
    return Path(caminho) if caminho is not None else Path(os.environ.get('STOCKFLOW_DB', DB_DEFAULT))


def conectar(caminho=None):
    caminho = caminho_banco(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(caminho, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys=ON')
    conn.execute('PRAGMA busy_timeout=15000')
    return conn


def inicializar(caminho=None):
    with conectar(caminho) as db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS usuarios(
          id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE,
          nome TEXT NOT NULL, senha_hash TEXT NOT NULL, criado_em TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS importacoes(
          id INTEGER PRIMARY KEY, usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
          nome_arquivo TEXT NOT NULL, hash_arquivo TEXT NOT NULL,
          quantidade_linhas INTEGER NOT NULL, criado_em TEXT NOT NULL,
          UNIQUE(usuario_id,hash_arquivo));
        CREATE TABLE IF NOT EXISTS vendas(
          id INTEGER PRIMARY KEY, usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
          importacao_id INTEGER NOT NULL REFERENCES importacoes(id) ON DELETE CASCADE,
          data TEXT NOT NULL, produto TEXT NOT NULL,
          quantidade_vendida REAL NOT NULL, estoque_atual REAL,
          preco_unitario REAL, categoria TEXT);
        CREATE INDEX IF NOT EXISTS idx_vendas_usuario_produto_data
          ON vendas(usuario_id,produto,data);
        ''')


def _senha_hash(senha, sal=None):
    sal = sal or __import__('secrets').token_bytes(16)
    resultado = hashlib.pbkdf2_hmac('sha256', senha.encode('utf-8'), sal, 310_000)
    return f'pbkdf2_sha256$310000${sal.hex()}${resultado.hex()}'


def cadastrar(email, nome, senha, caminho=None):
    email = email.strip().lower()
    nome = nome.strip()
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email):
        raise ValueError('Informe um e-mail válido.')
    if not nome:
        raise ValueError('Informe seu nome.')
    if len(senha) < 8:
        raise ValueError('A senha deve ter pelo menos 8 caracteres.')
    try:
        with conectar(caminho) as db:
            cur = db.execute('INSERT INTO usuarios(email,nome,senha_hash,criado_em) VALUES (?,?,?,?)',
                (email, nome, _senha_hash(senha), datetime.now(timezone.utc).isoformat()))
            return cur.lastrowid
    except sqlite3.IntegrityError as exc:
        raise ValueError('Este e-mail já está cadastrado.') from exc


def autenticar(email, senha, caminho=None):
    import hmac
    with conectar(caminho) as db:
        linha = db.execute('SELECT id,nome,email,senha_hash FROM usuarios WHERE email=?',
                           (email.strip().lower(),)).fetchone()
    if not linha:
        return None
    try:
        algoritmo, iteracoes, sal, _ = linha['senha_hash'].split('$')
        if algoritmo != 'pbkdf2_sha256':
            return None
        esperado = _senha_hash(senha, bytes.fromhex(sal))
        if not hmac.compare_digest(esperado, linha['senha_hash']):
            return None
    except (ValueError, TypeError):
        return None
    return {'id': linha['id'], 'nome': linha['nome'], 'email': linha['email']}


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
    colunas_normalizadas = [_normalizar_nome(c) for c in df.columns]
    repetidas = sorted({nome for nome in colunas_normalizadas if colunas_normalizadas.count(nome) > 1})
    if repetidas:
        raise ValueError('A planilha possui colunas duplicadas ou equivalentes: ' + ', '.join(repetidas))
    renomear = {}
    equivalentes = []
    for destino, aliases in _ALIASES.items():
        encontradas = []
        for alias in aliases:
            chave = _normalizar_nome(alias)
            if chave in normalizadas and normalizadas[chave] not in encontradas:
                encontradas.append(normalizadas[chave])
        if len(encontradas) > 1:
            equivalentes.append(f"{destino} ({', '.join(encontradas)})")
        if encontradas:
            renomear[encontradas[0]] = destino
    if equivalentes:
        raise ValueError('A planilha possui colunas duplicadas ou equivalentes: ' + '; '.join(equivalentes))
    df = df.rename(columns=renomear)
    # Gold reposicao é um relatório agregado, não contém histórico diário.
    if {'loja_id', 'produto', 'quantidade_sugerida'}.issubset(df.columns) and 'data' not in df.columns:
        raise ValueError('reposicao.parquet é um relatório de recomendações, não um histórico de vendas. Importe vendas_tratadas.parquet (Silver) ou vendas_analise.parquet (Gold).')
    obrigatorias = ['data','produto','quantidade_vendida']
    faltantes = [c for c in obrigatorias if c not in df.columns]
    if faltantes:
        raise ValueError('Colunas obrigatórias ausentes: ' + ', '.join(faltantes))
    if df.columns.duplicated().any():
        raise ValueError('A planilha possui colunas duplicadas ou equivalentes.')
    df = df.copy()
    # Dados originais têm 5 lojas com produtos de mesmo ID. Preservar loja no identificador
    # evita misturar demandas e estoques de estabelecimentos diferentes.
    if 'loja_id' in df.columns:
        lojas = df['loja_id'].astype('string').str.strip()
        if lojas.isna().any() or lojas.eq('').any():
            raise ValueError('Há lojas sem identificação em loja_id.')
        df['produto'] = lojas + ' · ' + df['produto'].astype('string').str.strip()
    for coluna in COLUNAS:
        if coluna not in df:
            df[coluna] = None
    df = df[COLUNAS]
    datas = pd.to_datetime(df['data'], errors='coerce', format='mixed', dayfirst=True)
    if datas.isna().any():
        raise ValueError(f'Data inválida na linha {int(np.flatnonzero(datas.isna())[0]) + 2}. Use AAAA-MM-DD ou DD/MM/AAAA.')
    df['data'] = datas.dt.strftime('%Y-%m-%d')
    df['produto'] = df['produto'].astype('string').str.strip()
    if df['produto'].isna().any() or (df['produto'] == '').any():
        raise ValueError('Há produtos sem identificação.')
    if df['produto'].str.len().gt(120).any():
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
        raise ValueError('Máximo de 100.000 linhas por importação.')
    return df.reset_index(drop=True)


def exportar_parquet(df: pd.DataFrame) -> bytes:
    """Gera arquivo Parquet em memória preservando colunas e tipos de dados."""
    saida = io.BytesIO()
    try:
        df.to_parquet(saida, engine='pyarrow', index=False)
    except ImportError as exc:
        raise ValueError('Para exportar Parquet, instale pyarrow: python -m pip install pyarrow') from exc
    return saida.getvalue()


def importar(usuario_id, conteudo, nome_arquivo, caminho=None):
    # Valida o conteúdo antes de iniciar transação. Importação idempotente por arquivo/usuário.
    df = interpretar_arquivo(conteudo, nome_arquivo)
    digest = hashlib.sha256(conteudo).hexdigest()
    with conectar(caminho) as db:
        ja = db.execute('SELECT id FROM importacoes WHERE usuario_id=? AND hash_arquivo=?',
                        (usuario_id, digest)).fetchone()
        if ja:
            return {'linhas': 0, 'duplicado': True}
        cur = db.execute('INSERT INTO importacoes(usuario_id,nome_arquivo,hash_arquivo,quantidade_linhas,criado_em) VALUES (?,?,?,?,?)',
            (usuario_id, Path(nome_arquivo).name[:255], digest, len(df), datetime.now(timezone.utc).isoformat()))
        importacao_id = cur.lastrowid
        valores = []
        for item in df.itertuples(index=False, name=None):
            vals = [None if pd.isna(v) else v for v in item]
            valores.append((usuario_id,importacao_id,*vals))
        db.executemany('''INSERT INTO vendas(usuario_id,importacao_id,data,produto,
          quantidade_vendida,estoque_atual,preco_unitario,categoria)
          VALUES (?,?,?,?,?,?,?,?)''', valores)
    return {'linhas': len(df), 'duplicado': False}


def obter_vendas(usuario_id, caminho=None):
    with conectar(caminho) as db:
        df = pd.read_sql_query('''SELECT data,produto,quantidade_vendida,estoque_atual,
            preco_unitario,categoria FROM vendas WHERE usuario_id=? ORDER BY data, id''',
            db, params=(usuario_id,))
    if not df.empty:
        df['data'] = pd.to_datetime(df['data'])
    return df


def obter_importacoes(usuario_id, caminho=None):
    with conectar(caminho) as db:
        return pd.read_sql_query('''SELECT id,nome_arquivo,quantidade_linhas,criado_em
            FROM importacoes WHERE usuario_id=? ORDER BY id DESC''', db, params=(usuario_id,))


def excluir_importacao(usuario_id, importacao_id, caminho=None):
    with conectar(caminho) as db:
        # Usuário precisa ser dono da importação (delete em cascata).
        cur = db.execute('DELETE FROM importacoes WHERE id=? AND usuario_id=?', (importacao_id,usuario_id))
        return cur.rowcount == 1


def serie_produto(vendas, produto):
    dados = vendas[vendas['produto'] == produto].copy()
    if dados.empty:
        raise ValueError('Produto não encontrado.')
    agrupado = dados.groupby('data')['quantidade_vendida'].sum().sort_index()
    indice = pd.date_range(agrupado.index.min(), agrupado.index.max(), freq='D')
    # Dia sem registro NÃO é necessariamente dia sem vendas: exige série contínua para previsão.
    y = agrupado.reindex(indice)
    return y


def _motor_previsao():
    from importlib.util import module_from_spec, spec_from_file_location
    motor_path = Path(__file__).resolve().parents[1] / 'experiments' / 'sprint4_previsao' / 'motor.py'
    spec = spec_from_file_location('stockflow_motor_original', motor_path)
    modulo = module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def selecionar_melhor_metodo(y, dias, max_janelas=3):
    """Backtesting por produto, sem vazamento temporal; compara erros absolutos dos totais.

    Usa janelas consecutivas de tamanho `dias`, todas com treino >= 90 dias.
    Só compara modelos avaliados nas mesmas janelas (método com falhas é excluído).
    """
    motor = _motor_previsao()
    janelas = min(max_janelas, (len(y) - 90) // dias)
    if janelas < 1:
        return {'metodo': 'Média móvel (7d)', 'comparacao': [],
                'aviso': 'Não há histórico suficiente para validar métodos: são necessários pelo menos 90 dias de treino e mais um horizonte completo. Aplicada média móvel (7d).'}
    resultados = []
    for i in range(janelas, 0, -1):
        fim_treino = len(y) - i * dias
        treino = y.iloc[:fim_treino]
        real = float(y.iloc[fim_treino:fim_treino + dias].sum())
        try:
            previsoes = motor.modelos(treino, dias, sazonal=False)
        except Exception as exc:
            raise ValueError(f'Falha ao avaliar os métodos: {exc}') from exc
        resultados.append((real, previsoes))
    comparacao = []
    for metodo in motor.METODOS:
        if all(metodo in previsoes for _, previsoes in resultados):
            erros = [abs(previsoes[metodo] - real) for real, previsoes in resultados]
            comparacao.append({'metodo': metodo, 'mae_total': sum(erros) / len(erros),
                               'janelas': janelas})
    comparacao.sort(key=lambda r: (r['mae_total'], motor.METODOS.index(r['metodo'])))
    if not comparacao:
        raise ValueError('Não foi possível comparar os métodos de previsão.')
    aviso = ('Comparação preliminar: apenas 1 janela histórica disponível. '
             'O método escolhido pode variar com novos dados.' if janelas == 1 else None)
    return {'metodo': comparacao[0]['metodo'], 'comparacao': comparacao, 'aviso': aviso}


def prever(vendas, produto, dias=7, metodo='Automático (melhor por produto)'):
    """Previsão individual com escolha automática via backtesting temporal."""
    if dias not in (7, 14, 30):
        raise ValueError('Horizonte deve ser 7, 14 ou 30 dias.')
    y = serie_produto(vendas, produto)
    if y.isna().any():
        raise ValueError('Há dias sem registro no histórico. Preencha as datas faltantes (inclusive vendas zero) para não confundir ausência de dados com venda zero.')
    if len(y) < 7:
        raise ValueError('São necessários pelo menos 7 dias consecutivos de vendas para gerar uma previsão.')
    selecao = None
    if metodo == 'Automático (melhor por produto)':
        selecao = selecionar_melhor_metodo(y, dias)
        escolhido = selecao['metodo']
    else:
        escolhido = metodo
    if len(y) >= 90:
        motor = _motor_previsao()
        if escolhido not in motor.METODOS:
            raise ValueError('Método desconhecido.')
        resultados = motor.modelos(y, dias, sazonal=False)
        if escolhido not in resultados:
            raise ValueError(f'Não foi possível ajustar o método {escolhido} para este produto. Escolha outro método.')
        total = float(resultados[escolhido])
        origem = 'Modelo do experimento Sprint 4 (ARIMA incluído)'
    else:
        if escolhido != 'Média móvel (7d)':
            raise ValueError('Com menos de 90 dias, use o método automático ou a média móvel (7d).')
        total = float(y.tail(7).mean() * dias)
        origem = 'Média móvel simples (histórico curto)'
    media = max(0.0, total / dias)
    datas = pd.date_range(y.index[-1] + pd.DateOffset(days=1), periods=dias)
    futuro = pd.DataFrame({'data': datas, 'demanda_prevista': [media] * dias})
    return {'total': max(0.0, total), 'diaria': futuro, 'historico': y,
            'origem': origem, 'metodo': escolhido, 'dias': dias,
            'comparacao': selecao['comparacao'] if selecao else [],
            'aviso': selecao['aviso'] if selecao else None}


def reposicao(vendas, produto, resultado, prazo=3, revisao=7, seguranca=0):
    """Sugestão simplificada: cobertura do prazo + revisão e estoque de segurança manual.
    Não é o algoritmo com sigma/rho do notebook 03.
    """
    if prazo < 1 or revisao < 1 or seguranca < 0:
        raise ValueError('Prazo, revisão e segurança devem ser válidos.')
    if 'estoque_atual' not in vendas.columns:
        raise ValueError('Informe estoque_atual na planilha para calcular reposição.')
    dados = vendas[vendas['produto'] == produto].sort_values('data')
    ultimo = dados[dados['estoque_atual'].notna()]
    if ultimo.empty:
        raise ValueError('Informe estoque_atual na planilha para calcular reposição.')
    estoque = float(ultimo.iloc[-1]['estoque_atual'])
    cobertura = prazo + revisao
    if cobertura > resultado['dias']:
        raise ValueError('O horizonte previsto deve cobrir prazo de entrega + revisão.')
    necessidade = resultado['total'] * cobertura / resultado['dias'] + seguranca
    sugestao = max(0, math.ceil(necessidade - estoque))
    precos = dados[dados['preco_unitario'].notna()]
    preco = float(precos.iloc[-1]['preco_unitario']) if not precos.empty else None
    return {'estoque': estoque, 'cobertura': cobertura, 'necessidade': necessidade,
            'sugestao': sugestao, 'custo': sugestao * preco if preco is not None else None,
            'preco': preco}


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
