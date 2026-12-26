"""Item 11 do 3º ranking de desempenho (13/12/2026): Calcular da calculadora de laje com o arranjo rápido dos textos.

Como o PG.34 do processamento global: o Calcular desenha as plantas sem o arranjo fino dos textos (marcadas com
`TEXTOS_RAPIDOS`); «Otimizar textos» as refaz com o arranjo completo, e o «Detalhe DXF» e o «Memorial PDF» otimizam
sozinhos antes de gravar. Sem cálculo novo: o oráculo é o desenho de antes (`lajes.calculadora.plantas` sem o
arranjo rápido), e a planta otimizada tem de ser a MESMA, sem os ids que cada geração sorteia; o cálculo da laje (a
tabela das camadas) não muda.
"""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from estructo.aplicacoes import detalhar as dt
from estructo.aplicacoes import laje_desenho as ld
from estructo.lajes import calculadora as cl


def _mesmo(a, b) -> bool:
    from estructo.desenho import documento as dd
    da, db = dd.para_dict(a), dd.para_dict(b)
    return (all(dt._sem_ids(da[c]) == dt._sem_ids(db[c]) for c in dt.CAMPOS_DO_DESENHO if c != "aplicacao")
            and dt._calculo_pela_ordem(a) == dt._calculo_pela_ordem(b))


def _janela(qtbot):
    from estructo_ui.janelas.calculadora_laje import CalculadoraLaje
    w = CalculadoraLaje()
    qtbot.addWidget(w)
    return w


def _antes(w):
    """As plantas do mesmo resultado como o Calcular as desenhava antes do item 11 (arranjo completo)."""
    return cl.plantas(w._resolvida)


def test_calcular_desenha_rapido_e_otimizar_volta_ao_desenho_de_antes(qtbot):
    w = _janela(qtbot)
    docs = list(w.documentos.values())
    assert len(docs) == 2 and all(ld.tem_textos_rapidos(d) for d in docs)
    assert w.otimizar_bt.isEnabled()
    tabela = [[w.tabela.item(i, j).text() for j in range(w.tabela.columnCount())] for i in range(w.tabela.rowCount())]
    assert w.otimizar_textos()
    otimizadas = list(w.documentos.values())
    assert not any(ld.tem_textos_rapidos(d) for d in otimizadas) and not w.otimizar_bt.isEnabled()
    antes = _antes(w)
    assert [d.nome for d in antes] == [d.nome for d in otimizadas]
    assert all(_mesmo(a, b) for a, b in zip(antes, otimizadas, strict=True))
    # o cálculo não mudou: a mesma tabela das camadas
    assert tabela == [[w.tabela.item(i, j).text() for j in range(w.tabela.columnCount())]
                      for i in range(w.tabela.rowCount())]
    # otimizar de novo não refaz nada
    assert w.otimizar_textos() and all(a is b for a, b in zip(otimizadas, w.documentos.values(), strict=True))


def test_rapido_muda_so_os_textos(qtbot):
    w = _janela(qtbot)
    rapidas = list(w.documentos.values())
    antes = _antes(w)
    for a, b in zip(antes, rapidas, strict=True):
        assert dt._calculo_pela_ordem(a) == dt._calculo_pela_ordem(dt._sem_marca_rapida(b))


def test_detalhe_dxf_sai_otimizado(qtbot, tmp_path):
    w = _janela(qtbot)
    gravados = w.exportador.exportar_dxf(str(tmp_path / "laje.dxf"))
    assert gravados and len(gravados) == 2
    assert not any(ld.tem_textos_rapidos(d) for d in w.documentos.values())


def test_memorial_otimiza_antes_de_ler_a_tela(qtbot, monkeypatch):
    w = _janela(qtbot)
    chamado = []
    monkeypatch.setattr(w.exportador, "antes_do_memorial", lambda: chamado.append(w.otimizar_textos()))
    monkeypatch.setattr(w.exportador, "_memorial", lambda: (_ for _ in ()).throw(ValueError("parar aqui")))
    monkeypatch.setattr(w.exportador, "_aviso", lambda _t: None)
    w.exportador.exportar_pdf("x.pdf")
    assert chamado == [True]
