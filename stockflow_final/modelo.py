"""Previsão e reposição do StockFlow: as mesmas contas do notebooks/03_reposicao.ipynb.

Usado pelas páginas de reposição (dados do projeto e planilha enviada) e pelos testes.
"""
import numpy as np
import pandas as pd

ITEM = ["loja_id", "produto_id"]

# z da normal para os níveis de serviço oferecidos (evita depender do scipy)
Z_NIVEL = {"90%": 1.2816, "95%": 1.6449, "98%": 2.0537, "99%": 2.3263}

DIAS_TESTE = 182       # últimos ~6 meses antes de hoje, para medir o erro do modelo (notebook 03, seção 2)
HORIZONTE = 30         # dias de previsão diária
MINIMO_DIAS = 84       # histórico mínimo para separar treino e teste numa planilha enviada


def matriz_calendario(datas, origem):
    """Intercepto, tendência, dia da semana e mês em seno e cosseno (notebook 03, seção 3)."""
    d = pd.DatetimeIndex(datas)
    t = (d - origem).days.to_numpy(dtype=float)
    w = d.day_of_week.to_numpy(dtype=float)
    m = d.month.to_numpy(dtype=float)
    return np.column_stack([
        np.ones(len(d)), t / 365.25,
        np.sin(2 * np.pi * w / 7), np.cos(2 * np.pi * w / 7),
        np.sin(2 * np.pi * (m - 1) / 12), np.cos(2 * np.pi * (m - 1) / 12),
    ])


def ajustar(y):
    """Coeficientes da regressão para a série diária y (índice = data)."""
    beta = np.linalg.lstsq(matriz_calendario(y.index, y.index[0]), y.to_numpy(dtype=float), rcond=None)[0]
    return beta, y.index[0]


def prever(beta, origem, datas):
    return np.maximum(matriz_calendario(datas, origem) @ beta, 0)


def desvio_periodo(sigma, rho, n):
    """Desvio do erro somado em n dias, com erros diários AR(1) (notebook 03, seção 4.2)."""
    rho = np.clip(rho, 0, 0.95)
    k = np.arange(1, n)
    soma = n + 2 * np.sum((n - k)[None, :] * np.power.outer(np.atleast_1d(rho), k), axis=1)
    return np.atleast_1d(sigma) * np.sqrt(soma)


def modelar(series, hoje, dias_teste=DIAS_TESTE, horizonte=HORIZONTE):
    """Erro no teste (σ, ρ), previsão a partir de hoje e coeficientes, por item (notebook 03, seções 4, 6 e 7).

    series: {(loja_id, produto_id): demanda diária com índice de data, sem dias faltando}.
    """
    inicio_teste = hoje - pd.Timedelta(dias_teste - 1, unit="D")
    datas_futuras = pd.date_range(hoje, periods=horizonte, freq="D")
    erros, previsao, coeficientes = [], [], []
    for (loja, produto), y in series.items():
        treino, teste = y[y.index < inicio_teste], y[y.index >= inicio_teste]
        beta, origem = ajustar(treino)
        erro = pd.Series(teste.to_numpy() - prever(beta, origem, teste.index))
        erros.append({"loja_id": loja, "produto_id": produto, "sigma_erro": erro.std(),
                      "rho_erro": max(erro.autocorr(1), 0) if erro.std() > 0 else 0.0,
                      "wape_teste": erro.abs().sum() / teste.sum() if teste.sum() > 0 else np.nan})

        beta, origem = ajustar(y[y.index < hoje])
        previsao.append(pd.DataFrame({"loja_id": loja, "produto_id": produto, "data": datas_futuras,
                                      "dia": np.arange(1, horizonte + 1),
                                      "demanda_prevista": prever(beta, origem, datas_futuras)}))
        coeficientes.append({"loja_id": loja, "produto_id": produto, "tendencia_ano": beta[1],
                             "amplitude_semana": np.hypot(beta[2], beta[3]),
                             "amplitude_ano": np.hypot(beta[4], beta[5])})
    erro_item = pd.DataFrame(erros).merge(pd.DataFrame(coeficientes), on=ITEM)
    return erro_item, pd.concat(previsao, ignore_index=True)


def calcular_reposicao(reposicao, previsao, prazo, revisao, z):
    """Estoque de segurança, ponto de pedido, quantidade sugerida e alerta (notebook 03, seção 8)."""
    base = reposicao.set_index(ITEM).copy()
    prevista = previsao.pivot_table(index=ITEM, columns="dia", values="demanda_prevista")
    base["demanda_prevista_L"] = prevista.loc[base.index, range(1, prazo + 1)].sum(axis=1)
    base["demanda_prevista_LR"] = prevista.loc[base.index, range(1, prazo + revisao + 1)].sum(axis=1)
    sigma, rho = base["sigma_erro"].to_numpy(), base["rho_erro"].to_numpy()
    base["estoque_seguranca"] = z * desvio_periodo(sigma, rho, prazo + revisao)
    base["ponto_pedido"] = base["demanda_prevista_L"] + z * desvio_periodo(sigma, rho, prazo)
    base["quantidade_sugerida"] = np.ceil(np.maximum(
        base["demanda_prevista_LR"] + base["estoque_seguranca"] - base["estoque_atual"], 0)).astype("int64")
    base["alerta"] = np.select(
        [base["estoque_atual"] < base["demanda_prevista_L"], base["estoque_atual"] < base["ponto_pedido"]],
        ["Crítico", "Pedir agora"], "OK")
    base["valor_compra"] = base["quantidade_sugerida"] * base["preco_atual"]
    return base.reset_index()


def preparar_planilha(vendas):
    """Planilha já validada (planilha.interpretar_arquivo) → as três tabelas que a página de reposição lê.

    Mesmo formato das tabelas Gold: reposicao (uma linha por item), previsao (30 dias) e historico.
    Hoje é o último dia da planilha, e o estoque atual é o estoque informado nesse dia.
    """
    vendas = vendas.copy()
    vendas["data"] = pd.to_datetime(vendas["data"])
    diario = (vendas.groupby(ITEM + ["data"], as_index=False)
                    .agg(demanda=("quantidade_vendida", "sum"), estoque=("estoque_atual", "last"),
                         preco=("preco_unitario", "last"), categoria=("categoria", "last")))
    hoje = diario["data"].max()

    series, avisos = {}, []
    for chave, g in diario.groupby(ITEM):
        nome = " · ".join(chave) if chave[0] != "Loja única" else chave[1]
        y = g.set_index("data")["demanda"].astype(float)
        dias = pd.date_range(y.index.min(), y.index.max(), freq="D")
        if y.index.max() < hoje:
            avisos.append(f"{nome}: não tem registro em {hoje:%d/%m/%Y}, o último dia da planilha.")
        elif len(dias) != len(y):
            avisos.append(f"{nome}: há dias sem registro. Inclua os dias sem venda com quantidade zero.")
        elif len(y) < MINIMO_DIAS:
            avisos.append(f"{nome}: tem {len(y)} dias de histórico; são necessários pelo menos {MINIMO_DIAS}.")
        elif pd.isna(g["estoque"].iloc[-1]):
            avisos.append(f"{nome}: informe o estoque_atual de {hoje:%d/%m/%Y}.")
        else:
            series[chave] = y
    if not series:
        return None, avisos

    erro_item, previsao = modelar(series, hoje, dias_teste=min(DIAS_TESTE, max(28, len(min(series.values(), key=len)) // 3)))
    ultimo = diario[diario["data"] == hoje].set_index(ITEM)
    reposicao = erro_item.set_index(ITEM).join(
        ultimo[["categoria", "estoque", "preco"]].rename(columns={"estoque": "estoque_atual", "preco": "preco_atual"}))
    reposicao["preco_atual"] = reposicao["preco_atual"].fillna(0.0)
    reposicao.insert(0, "data_referencia", hoje)
    historico = diario.set_index(ITEM).loc[list(series)].reset_index()[["data", *ITEM, "demanda", "estoque"]]
    return {"reposicao": reposicao.reset_index(), "previsao": previsao, "historico": historico}, avisos
