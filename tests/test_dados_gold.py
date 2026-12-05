"""Contratos de dados da camada Gold conferidos contra o log de tratamento.

Estes testes protegem os números divulgados na documentação (76.000 linhas,
100 séries loja × produto, 14,7% de dias com ruptura, 100 recomendações).
"""
import pandas as pd
import pytest


@pytest.fixture(scope="module")
def tabelas(arquivos_gold):
    return {nome: pd.read_parquet(caminho) for nome, caminho in arquivos_gold.items()}


def test_bronze_silver_gold_tem_o_mesmo_volume(tabelas):
    silver, gold = tabelas["silver"], tabelas["gold"]
    assert silver.shape == (76000, 21)
    assert gold.shape == (76000, 37)
    assert len(gold) == len(silver)
    assert list(gold.columns[:21]) == list(silver.columns)


def test_gold_cobre_760_dias_e_100_series(tabelas):
    gold = tabelas["gold"]
    assert gold["data"].min() == pd.Timestamp("2022-01-01")
    assert gold["data"].max() == pd.Timestamp("2024-01-30")
    assert gold["data"].nunique() == 760
    assert gold["loja_id"].nunique() == 5
    assert gold["produto_id"].nunique() == 20
    assert gold.groupby(["loja_id", "produto_id"]).ngroups == 100
    assert not gold.duplicated(["data", "loja_id", "produto_id"]).any()
    assert not gold[["data", "loja_id", "produto_id"]].isna().any().any()


def test_rotulo_de_ruptura_segue_a_regra_documentada(tabelas):
    gold = tabelas["gold"]
    esperado = ((gold["unidades_vendidas"] >= gold["estoque"]) |
                (gold["demanda"] > gold["estoque"])).astype(int)
    assert (esperado == gold["ruptura"]).all()
    assert int(gold["ruptura"].sum()) == 11200
    assert round(100 * gold["ruptura"].mean(), 1) == 14.7


def test_cobertura_e_defasagens_nao_usam_o_proprio_dia(tabelas):
    gold = tabelas["gold"]
    serie = (gold[(gold["loja_id"] == "S001") & (gold["produto_id"] == "P0001")]
             .sort_values("data")
             .reset_index(drop=True))
    assert serie["venda_lag1"].iloc[1:].to_numpy().tolist() == serie["unidades_vendidas"].iloc[:-1].to_numpy().tolist()
    media_anterior = serie["unidades_vendidas"].shift(1).rolling(7).mean()
    assert (serie["venda_mm7"] - media_anterior).abs().max() < 1e-9
    validos = serie["venda_mm7"] > 0
    cobertura = (serie.loc[validos, "estoque"] / serie.loc[validos, "venda_mm7"]).round(2)
    assert (serie.loc[validos, "cobertura_estoque"] - cobertura).abs().max() < 1e-9
    assert serie["venda_mm7"].isna().sum() == 7


def test_reposicao_tem_uma_linha_por_item_e_parametros_padrao(tabelas):
    reposicao = tabelas["reposicao"]
    assert reposicao.shape == (100, 22)
    assert reposicao.groupby(["loja_id", "produto_id"]).ngroups == 100
    assert not reposicao.duplicated(["loja_id", "produto_id"]).any()
    assert reposicao["data_referencia"].nunique() == 1
    assert pd.Timestamp(reposicao["data_referencia"].iloc[0]) == pd.Timestamp("2024-01-30")
    assert set(reposicao["alerta"].unique()) <= {"Crítico", "Pedir agora", "OK"}
    assert reposicao["alerta"].value_counts().to_dict() == {"OK": 63, "Pedir agora": 26, "Crítico": 11}
    assert (reposicao["quantidade_sugerida"] >= 0).all()
    assert (reposicao["prazo_entrega"] == 1).all()
    assert (reposicao["periodo_revisao"] == 7).all()
    assert (reposicao["nivel_servico"] == 0.95).all()


def test_previsao_diaria_cobre_30_dias_por_item(tabelas):
    previsao = tabelas["previsao"]
    assert previsao.shape == (3000, 5)
    assert previsao.groupby(["loja_id", "produto_id"]).size().eq(30).all()
    assert (previsao.groupby(["loja_id", "produto_id"])["dia"].min() == 1).all()
    assert (previsao.groupby(["loja_id", "produto_id"])["dia"].max() == 30).all()
    assert previsao["data"].min() == pd.Timestamp("2024-01-30")
    assert previsao["data"].max() == pd.Timestamp("2024-02-28")
    for _, serie in previsao.groupby(["loja_id", "produto_id"]):
        assert serie.sort_values("dia")["data"].diff().dropna().dt.days.eq(1).all()
