"""Testes do cálculo de reposição compartilhado pela página e pelos testes."""
import numpy as np
import pandas as pd
import pytest

from reposicao_calc import Z_NIVEL, calcular_reposicao, desvio_periodo


def test_desvio_periodo_sem_autocorrelacao_e_igual_a_sigma_raiz_de_n():
    assert desvio_periodo([2.0], [0.0], 7)[0] == pytest.approx(2.0 * np.sqrt(7))


def test_desvio_periodo_cresce_com_autocorrelacao_e_limita_rho():
    sem_rho = desvio_periodo([2.0], [0.0], 7)[0]
    com_rho = desvio_periodo([2.0], [0.5], 7)[0]
    assert com_rho > sem_rho
    assert desvio_periodo([1.0], [2.0], 7)[0] == pytest.approx(desvio_periodo([1.0], [0.95], 7)[0])
    assert desvio_periodo([1.0], [-1.0], 7)[0] == pytest.approx(desvio_periodo([1.0], [0.0], 7)[0])


def _previsao_uniforme(pares, dias=7, demanda=10.0):
    linhas = []
    for loja, produto in pares:
        for dia in range(1, dias + 1):
            linhas.append({"loja_id": loja, "produto_id": produto, "dia": dia, "demanda_prevista": demanda})
    return pd.DataFrame(linhas)


def test_reposicao_classifica_critico_pedir_agora_e_ok():
    pares = [("S1", "OK"), ("S1", "CRITICO"), ("S1", "PEDIR")]
    reposicao = pd.DataFrame({
        "loja_id": ["S1", "S1", "S1"],
        "produto_id": ["OK", "CRITICO", "PEDIR"],
        "sigma_erro": [0.0, 0.0, 10.0],
        "rho_erro": [0.0, 0.0, 0.0],
        "estoque_atual": [100.0, 0.0, 15.0],
        "preco_atual": [10.0, 10.0, 10.0],
    })
    resultado = calcular_reposicao(reposicao, _previsao_uniforme(pares), prazo=1, revisao=6, z=Z_NIVEL["95%"])
    alerta = resultado.set_index("produto_id")["alerta"].to_dict()
    assert alerta == {"OK": "OK", "CRITICO": "Crítico", "PEDIR": "Pedir agora"}
    quantidades = resultado.set_index("produto_id")["quantidade_sugerida"].to_dict()
    assert quantidades["OK"] == 0
    assert quantidades["CRITICO"] == 70
    assert quantidades["PEDIR"] > 0


def test_reposicao_calcula_custo_e_nunca_sugere_quantidade_negativa():
    reposicao = pd.DataFrame({
        "loja_id": ["S1"], "produto_id": ["A"], "sigma_erro": [0.0],
        "rho_erro": [0.0], "estoque_atual": [500.0], "preco_atual": [2.5],
    })
    resultado = calcular_reposicao(reposicao, _previsao_uniforme([("S1", "A")]), prazo=1, revisao=6, z=1.6449)
    assert resultado.loc[0, "quantidade_sugerida"] == 0
    assert resultado.loc[0, "valor_compra"] == 0


def test_calculo_do_dashboard_reproduz_o_notebook_com_os_parametros_padrao(arquivos_gold):
    reposicao = pd.read_parquet(arquivos_gold["reposicao"])
    previsao = pd.read_parquet(arquivos_gold["previsao"])
    calculado = calcular_reposicao(reposicao, previsao, prazo=1, revisao=7, z=Z_NIVEL["95%"])
    comparado = reposicao.merge(calculado, on=["loja_id", "produto_id"], suffixes=("_notebook", "_dashboard"))
    for coluna in ["demanda_prevista_L", "demanda_prevista_LR"]:
        assert (comparado[f"{coluna}_notebook"] - comparado[f"{coluna}_dashboard"]).abs().max() < 1e-9
    for coluna in ["estoque_seguranca", "ponto_pedido"]:
        assert (comparado[f"{coluna}_notebook"] - comparado[f"{coluna}_dashboard"]).abs().max() < 0.02
    assert (comparado["quantidade_sugerida_notebook"] == comparado["quantidade_sugerida_dashboard"]).all()
    assert (comparado["alerta_notebook"] == comparado["alerta_dashboard"]).all()
