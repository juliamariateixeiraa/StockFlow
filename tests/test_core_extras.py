"""Testes adicionais de regras de negócio e robustez da importação."""
import io
import sqlite3

import pandas as pd
import pytest

from core import (
    autenticar,
    cadastrar,
    caminho_banco,
    excluir_importacao,
    exportar_parquet,
    importar,
    inicializar,
    interpretar_arquivo,
    obter_importacoes,
    obter_vendas,
    planilha_exemplo,
    prever,
    reposicao,
)


@pytest.fixture
def bd(tmp_path):
    caminho = tmp_path / "dados.sqlite3"
    inicializar(caminho)
    return caminho


def test_banco_pode_ser_definido_por_variavel_de_ambiente(tmp_path, monkeypatch):
    caminho = tmp_path / "ambiente.sqlite3"
    monkeypatch.setenv("STOCKFLOW_DB", str(caminho))
    assert caminho_banco() == caminho
    inicializar()
    usuario = cadastrar("ambiente@teste.com", "Loja", "senha_muito_forte")
    assert caminho.exists()
    assert autenticar("ambiente@teste.com", "senha_muito_forte")["id"] == usuario


def test_cadastro_valida_email_nome_senha_e_duplicidade(bd):
    with pytest.raises(ValueError, match="e-mail"):
        cadastrar("sem-arroba", "Loja", "senha_muito_forte", bd)
    with pytest.raises(ValueError, match="nome"):
        cadastrar("a@teste.com", "   ", "senha_muito_forte", bd)
    with pytest.raises(ValueError, match="8 caracteres"):
        cadastrar("a@teste.com", "Loja", "1234567", bd)
    cadastrar("a@teste.com", "Loja", "senha_muito_forte", bd)
    with pytest.raises(ValueError, match="já está cadastrado"):
        cadastrar("A@TESTE.COM", "Outra", "senha_muito_forte", bd)


def test_senha_e_sal_individual_nao_ficam_em_texto(bd):
    primeiro = cadastrar("a@teste.com", "A", "mesma_senha_forte", bd)
    segundo = cadastrar("b@teste.com", "B", "mesma_senha_forte", bd)
    with sqlite3.connect(bd) as db:
        hashes = [linha[0] for linha in db.execute("SELECT senha_hash FROM usuarios ORDER BY id")]
    assert hashes[0] != hashes[1]
    assert all(h.startswith("pbkdf2_sha256$310000$") for h in hashes)
    assert all("mesma_senha_forte" not in h for h in hashes)
    assert {primeiro, segundo} == {1, 2}


def test_importacao_rejeita_arquivo_vazio_extensao_e_datas_invalidas():
    with pytest.raises(ValueError, match="vazio"):
        interpretar_arquivo(b"", "vazio.csv")
    with pytest.raises(ValueError, match="csv"):
        interpretar_arquivo(b"data,produto,quantidade_vendida\n", "arquivo.txt")
    with pytest.raises(ValueError, match="Data inválida"):
        interpretar_arquivo(b"data,produto,quantidade_vendida\n31/02/2026,Arroz,1", "erro.csv")
    with pytest.raises(ValueError, match="produtos sem identificação"):
        interpretar_arquivo(b"data,produto,quantidade_vendida\n2026-01-01,,1", "erro.csv")
    with pytest.raises(ValueError, match="negativos"):
        interpretar_arquivo(b"data,produto,quantidade_vendida\n2026-01-01,Arroz,-1", "erro.csv")


def test_importacao_rejeita_colunas_equivalentes():
    conteudo = b"data,produto,produto_id,quantidade_vendida\n2026-01-01,Arroz,P1,1"
    with pytest.raises(ValueError, match="duplicadas ou equivalentes"):
        interpretar_arquivo(conteudo, "duplicado.csv")


def test_importacao_e_exclusao_preservam_isolamento_e_cascata(bd):
    dono = cadastrar("dono@teste.com", "Dono", "senha_muito_forte", bd)
    outro = cadastrar("outro@teste.com", "Outro", "senha_muito_forte", bd)
    assert importar(dono, planilha_exemplo(), "modelo.csv", bd)["linhas"] == 200
    importacao = int(obter_importacoes(dono, bd).iloc[0]["id"])
    assert len(obter_vendas(dono, bd)) == 200
    assert obter_vendas(outro, bd).empty
    assert not excluir_importacao(outro, importacao, bd)
    assert excluir_importacao(dono, importacao, bd)
    assert obter_vendas(dono, bd).empty
    with sqlite3.connect(bd) as db:
        assert db.execute("SELECT COUNT(*) FROM importacoes").fetchone()[0] == 0


def test_previsao_e_reposicao_validam_entradas(bd):
    vendas = interpretar_arquivo(planilha_exemplo(), "modelo.csv")
    vendas["data"] = pd.to_datetime(vendas["data"])
    with pytest.raises(ValueError, match="Horizonte"):
        prever(vendas, "Arroz 1kg", 10)
    with pytest.raises(ValueError, match="Método desconhecido"):
        prever(vendas, "Arroz 1kg", 7, "Modelo inexistente")
    curto = vendas.groupby("produto").head(6)
    with pytest.raises(ValueError, match="pelo menos 7"):
        prever(curto[curto["produto"] == "Arroz 1kg"], "Arroz 1kg", 7, "Média móvel (7d)")
    resultado = prever(vendas, "Arroz 1kg", 7, "Média móvel (7d)")
    with pytest.raises(ValueError, match="cobrir"):
        reposicao(vendas, "Arroz 1kg", resultado, prazo=5, revisao=5)
    sem_estoque = vendas.drop(columns=["estoque_atual"])
    with pytest.raises(ValueError, match="estoque_atual"):
        reposicao(sem_estoque, "Arroz 1kg", resultado)


def test_exportacao_parquet_preserva_colunas_e_tipos():
    pytest.importorskip("pyarrow")
    dados = interpretar_arquivo(planilha_exemplo(), "modelo.csv")
    conteudo = exportar_parquet(dados)
    lido = pd.read_parquet(io.BytesIO(conteudo))
    assert list(lido.columns) == list(dados.columns)
    assert lido["quantidade_vendida"].sum() == dados["quantidade_vendida"].sum()
