"""JA.25 (20/12/2026): Blocos de detalhes não prepara a cópia seguinte da biblioteca (JA.23) durante a abertura.

A linha de fundo que desfaz a cópia disputava a linha da tela enquanto a janela se montava e deixava ~1 milhão de
objetos novos para a coleta cair na 1ª pintura. Agora a janela abre com `dt.abrir(..., preparar_seguinte=False)` e a
cópia seguinte começa no `done` (fechar, OK ou Cancelar). Item de desempenho, sem cálculo: o oráculo é a leitura
estrita do texto (`_de_texto`), como no JA.23; confere também que nenhuma linha de fundo nasce na abertura.
"""
from __future__ import annotations

import pytest

from estructo.desenho import detalhes_tipicos as dt
from tests.test_detalhes_tipicos_tela import _biblioteca


@pytest.fixture(autouse=True)
def _sem_memoria(monkeypatch, tmp_path):
    monkeypatch.setenv("ESTRUCTO_MEMORIA_LANCES", str(tmp_path / "memoria-lances"))
    _esperar()
    dt._COPIAS.update(par=None, proxima=None, linha=None)
    yield
    _esperar()
    dt._COPIAS.update(par=None, proxima=None, linha=None)


def _esperar():
    linha = dt._COPIAS["linha"]
    if linha is not None:
        linha.join(30)


def _chave(b):
    return b.categorias, [dt.para_dict(d) for d in b.detalhes], b.camadas


def test_abrir_sem_preparar_seguinte_nao_cria_linha(tmp_path):
    arq = _biblioteca(tmp_path)
    estrita = dt._de_texto(open(arq, encoding="utf-8").read(), tmp_path / "x")
    a = dt.abrir(arq, preparar_seguinte=False)
    assert dt._COPIAS["linha"] is None and dt._COPIAS["proxima"] is None
    dt.preparar_seguinte()
    _esperar()
    b = dt.abrir(arq, preparar_seguinte=False)
    assert dt._COPIAS["proxima"] is None                          # levou a pronta e não começou outra
    assert _chave(a) == _chave(b) == _chave(estrita) and a is not b and a.detalhes[0] is not b.detalhes[0]


def test_janela_prepara_a_copia_seguinte_so_ao_fechar(qtbot, tmp_path):
    from estructo_ui.janelas.detalhes_tipicos import JanelaDetalhesTipicos
    arq = _biblioteca(tmp_path)
    dt.abrir(arq)                                                 # a leitura da partida (JA.22) e a cópia pronta
    _esperar()
    pronta = dt._COPIAS["proxima"][1]
    linha = dt._COPIAS["linha"]
    j = JanelaDetalhesTipicos(arq, pode_inserir=False)
    qtbot.addWidget(j)
    j.show()
    qtbot.waitExposed(j)
    assert j.biblioteca is pronta                                 # levou a cópia pronta
    assert dt._COPIAS["linha"] is linha and dt._COPIAS["proxima"] is None   # e nada novo com a janela aberta
    j.reject()
    assert dt._COPIAS["linha"] is not linha                       # fechou: a cópia seguinte começa
    _esperar()
    seguinte = dt._COPIAS["proxima"][1]
    assert seguinte is not pronta and _chave(seguinte) == _chave(pronta)
