"""Cálculo de reposição independente da interface.

Mantém as mesmas fórmulas do notebook 03 e é usado pela página do dashboard e
pelos testes automatizados da Sprint 9.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# z da normal para os níveis de serviço oferecidos (evita depender do scipy)
Z_NIVEL = {"90%": 1.2816, "95%": 1.6449, "98%": 2.0537, "99%": 2.3263}


def desvio_periodo(sigma, rho, n):
    """Desvio do erro somado em n dias, com erros diários AR(1) (notebook 03, seção 4.2)."""
    rho = np.clip(rho, 0, 0.95)
    k = np.arange(1, n)
    soma = n + 2 * np.sum((n - k)[None, :] * np.power.outer(np.atleast_1d(rho), k), axis=1)
    return np.atleast_1d(sigma) * np.sqrt(soma)


def calcular_reposicao(reposicao, previsao, prazo, revisao, z):
    """Mesma conta do notebook 03 (seção 8), refeita com os parâmetros escolhidos."""
    base = reposicao.set_index(["loja_id", "produto_id"]).copy()
    prevista = previsao.pivot_table(index=["loja_id", "produto_id"], columns="dia", values="demanda_prevista")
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
