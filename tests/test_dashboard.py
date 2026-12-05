"""Smoke tests: as três interfaces Streamlit abrem sem exceção."""
import os
import sys
from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402


def _rodar(caminho, monkeypatch, tmp_path):
    monkeypatch.setenv("STOCKFLOW_DB", str(tmp_path / "app.sqlite3"))
    at = AppTest.from_file(str(caminho), default_timeout=240)
    at.run()
    assert not at.exception, [str(e.value) for e in at.exception]
    return at


def test_dashboard_principal_abre_na_pagina_panorama(raiz, monkeypatch, tmp_path):
    at = _rodar(raiz / "experiments" / "dashboard_inicial" / "app.py", monkeypatch, tmp_path)
    assert [t.value for t in at.title]
    assert not at.error


def test_pagina_de_reposicao_renderiza_com_a_base_gold(raiz, monkeypatch, tmp_path):
    at = _rodar(raiz / "experiments" / "dashboard_inicial" / "paginas" / "reposicao.py", monkeypatch, tmp_path)
    assert [t.value for t in at.title]
    assert not at.error


def test_pagina_de_panorama_renderiza_com_a_base_gold(raiz, monkeypatch, tmp_path):
    at = _rodar(raiz / "experiments" / "dashboard_inicial" / "paginas" / "panorama.py", monkeypatch, tmp_path)
    assert [t.value for t in at.title]
    assert not at.error


def test_web_app_abre_na_tela_de_acesso(raiz, monkeypatch, tmp_path):
    at = _rodar(raiz / "stockflow_final" / "app.py", monkeypatch, tmp_path)
    assert [t.value for t in at.title]
    assert not at.error
