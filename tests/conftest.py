"""Configuração comum da suíte de testes da Sprint 9."""
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
for caminho in [RAIZ / "stockflow_final", RAIZ / "experiments" / "dashboard_inicial"]:
    if str(caminho) not in sys.path:
        sys.path.insert(0, str(caminho))


@pytest.fixture(scope="session")
def raiz():
    return RAIZ


@pytest.fixture(scope="session")
def arquivos_gold(raiz):
    arquivos = {
        "silver": raiz / "data" / "silver" / "vendas_tratadas.parquet",
        "gold": raiz / "data" / "gold" / "vendas_analise.parquet",
        "reposicao": raiz / "data" / "gold" / "reposicao.parquet",
        "previsao": raiz / "data" / "gold" / "reposicao_previsao_diaria.parquet",
    }
    faltando = [str(p) for p in arquivos.values() if not p.exists()]
    if faltando:
        pytest.skip("Tabelas Gold ausentes: " + ", ".join(faltando))
    pytest.importorskip("pyarrow")
    return arquivos
