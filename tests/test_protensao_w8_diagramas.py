"""W.8 (23/11/2026): protensão na tela «Diagramas da viga» (`estructo/protensao/diagramas.py`).

Oráculos à mão (biapoiada isostática, seção retangular 35 × 70, g = 25 e q = 10 kN/m em 10 m):
- hiperestático nulo na isostática: Mp = −P∞·e (e = yb − y, yb = h/2 = 35 cm);
- tensão na fibra inferior, combinação rara com q máximo, no meio do vão (resistência dos materiais, tração positiva,
  M positivo traciona embaixo): σinf = −P/A + (Mg + Mq + Mp)/W, A = b·h, W = b·h²/6.
"""
from __future__ import annotations

import pytest

from estructo.protensao import diagramas as pdg
from estructo.protensao import processamento as pp
from estructo.vigas import processamento as pr

from test_protensao_w1_processamento import _caso


@pytest.fixture(scope="module")
def caso():
    proj, ed, ter, v = _caso()
    v.b = 0.35
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    return proj, ed, ter, v, proc.vigas[v.id]


def test_momento_da_protensao_na_isostatica(caso):
    *_, vp = caso
    d = pdg.montar(vp.protensao)
    r = vp.protensao.dimensionamento
    s_meio = vp.protensao.s_origem + 5.0
    P = float(__import__("numpy").interp(5.0, r.x, r.p_total()))
    e = (35.0 - d.y_em(s_meio)) / 100.0
    assert d.yb == pytest.approx(35.0)
    assert float(__import__("numpy").interp(s_meio, d.s, d.mp)) == pytest.approx(-P * e, rel=1e-3)


def test_secao_no_meio_do_vao_rara(caso):
    *_, vp = caso
    import numpy as np
    r = vp.protensao.dimensionamento
    s_meio = vp.protensao.s_origem + 5.0
    linhas = {g: (v, ok) for g, v, ok in pdg.secao_em(vp.protensao, s_meio)}
    P = float(np.interp(5.0, r.x, r.p_total()))
    y = float(np.interp(5.0, r.x, r.y))
    A, W = 0.35 * 0.70, 0.35 * 0.70 ** 2 / 6
    m = 312.5 + 125.0 - P * (0.35 - y / 100.0)
    sigma = (-P / A + m / W) / 1000.0
    texto, _ok = linhas["σ inf (Rara)"]
    t_max = float(texto.split(" a ")[1].split(" MPa")[0])
    assert t_max == pytest.approx(sigma, abs=0.02)
    assert linhas["Cordoalhas"][0] == str(r.n)


def test_recalcular_com_o_cabo_editado(caso):
    proj, ed, ter, v, vp = caso
    novo = pdg.recalcular(vp, ed, ter, v, [["ponto", 5.0, 12.0]])
    assert novo.dimensionamento.tracado.y(5.0) == pytest.approx(12.0, abs=0.05)
    d = pdg.montar(novo, [["ponto", 5.0, 12.0]])
    assert d.edicoes == [["ponto", 5.0, 12.0]] and d.y_em(novo.s_origem + 5.0) == pytest.approx(12.0, abs=0.1)


def test_tela_diagramas_da_protendida(qtbot):
    """A tela aprovada em 18/11 com a elevação do cabo acima dos diagramas e Mp/σ depois; puxar o cabo recalcula a
    protensão, o clique verifica a seção e «Gravar cabo na viga» grava as edições (comando com desfazer)."""
    from PySide6.QtCore import QPointF, Qt
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import diagramas_viga as dvu
    proj, ed, ter, v = _caso()
    v.b = 0.35
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(proj)
    j._edificio_de_trabalho = lambda: ed
    j.pavimento_atual = ter.id
    j.abrir_diagramas_viga(v.id)
    jd = next(w for w in j.janelas_grelha if isinstance(w, dvu.JanelaDiagramasViga))
    jd.resize(1400, 1000)
    p = jd.painel
    p.resize(1100, 900)
    p.enquadrar_sempre = True
    p.enquadrar()
    # um diagrama de cada vez, com a elevação do cabo sempre em cima e o exagero vertical (pedidos de 23/11/2026)
    assert [k for k, _r in p.paineis()] == ["Cabo", "M"]
    for k in ("σqp", "σfreq", "σato", "σhip", "V", "Mp"):
        jd.mostrar_diagrama(k)
        assert [c for c, _r in p.paineis()] == ["Cabo", k]
        assert p.linhas_ponteiro() == [] and (k not in dvu.COMBO_DO_SIGMA or p.series_sigma(k)[0])
        p.grab()
    jd.exagero.setValue(3.0)
    (_c, rc), (_k, rk) = p.paineis()
    assert rc.top() < rk.top() and rk.height() == pytest.approx(3.0 * rc.height())
    jd.mostrar_diagrama("M")
    # momento do cabo invertido sobre o Mk (pedido de 23/11/2026): −Mp, positivo no meio do vão como o solicitante
    s_c, m_c = p.momento_do_cabo()
    assert m_c == tuple(-v for v in p.d.protensao.mp) and max(m_c) > 0
    assert p.limite("M") >= max(abs(dvu.na_tela("M", v)) for v in m_c) - 1e-9
    p.grab()
    assert jd.secao.rowCount() > 6                                   # seção do meio do vão já verificada
    p.grab()
    r = dict(p.paineis())["Cabo"]
    s = p.d.protensao.s_origem + 5.0
    xt, yt = p._x(s), p._y_cabo(r, p.d.protensao.y_em(s))
    qtbot.mousePress(p, Qt.MouseButton.LeftButton, pos=QPointF(xt, yt).toPoint())
    qtbot.mouseMove(p, QPointF(xt, p._y_cabo(r, 12.0)).toPoint())
    qtbot.mouseRelease(p, Qt.MouseButton.LeftButton, pos=QPointF(xt, p._y_cabo(r, 12.0)).toPoint())
    (ed1,) = p.d.protensao.edicoes
    assert ed1[0] == "ponto" and ed1[1] == pytest.approx(5.0, abs=0.05) and ed1[2] == pytest.approx(12.0, abs=1.0)
    assert jd.prot["prot"].dimensionamento.tracado.y(ed1[1]) == pytest.approx(ed1[2], abs=0.05)
    assert "não gravado" in jd.estado_prot.text()
    j.confirmar_detalhar = lambda texto: True
    assert jd.gravar_cabo() and v.cabo_edicoes == [ed1]
    assert jd.desfazer_cabo() and p.d.protensao.edicoes == []


def test_tensoes_do_hiperestatico_m_sobre_w():
    """σ = M/W nas fibras (resistência dos materiais, estádio I). Cálculo manual: seção 20 × 50 cm, W = 20·50²/6 =
    8 333,3 cm³; M = 10 kN·m = 1 000 kN·cm → σ = 1 000/8 333,3 = 0,12 kN/cm² = 1,20 MPa, tração embaixo."""
    w = 20.0 * 50.0 ** 2 / 6.0
    si, ss = pdg.tensoes_hiperestatico([10.0, -5.0], w, w)
    assert si == pytest.approx((1.20, -0.60)) and ss == pytest.approx((-1.20, 0.60))


def test_hiperestatico_nulo_na_biapoiada(caso):
    """Viga isostática: a protensão não gera reações, logo o hiperestático e as tensões dele são nulos."""
    *_, vp = caso
    si, ss = pdg.montar(vp.protensao).hip
    assert si and max(abs(v) for v in si + ss) < 1e-6
