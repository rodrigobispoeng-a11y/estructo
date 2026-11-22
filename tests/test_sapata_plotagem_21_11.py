"""Pedido do Eng. Rodrigo (21/11/2026): sapata no modo de plotagem com faces cinza (duas claras e duas escuras) e
hachura de concreto; pilar que nasce na fundação sem os traços a 45° e branco.

Caso do P.6i3a: P1 40 × 40 em (5; 2) nascendo na Fundação, sapata S1 2,00 × 2,00 com h0 = 0,25 (chanfrada).
Oráculos à mão: base de (4; 1) a (6; 3); plataforma de (4,75; 1,75) a (5,25; 2,25). Luz de cima e da esquerda: as
faces de cima e da esquerda claras, as de baixo e da direita escuras; a plataforma clara."""
import pytest

from estructo import planta as pl
from estructo.desenho import hachura_concreto as hc
from estructo.geometria import poligonos as pg

from test_sapata_p6i3a import _caso


def _face(faces, ponto):
    return next(tom for anel, tom in faces if pg.ponto_no_poligono(ponto, anel) == pg.DENTRO)


def test_faces_da_sapata_chanfrada():
    ed, fund, s = _caso()
    (fig,) = [f for f in pl.figuras_da_planta(ed, fund.id) if f.elemento_id == s.id]
    assert len(fig.faces) == 5
    assert _face(fig.faces, (5.0, 2.9)) == "clara"        # de cima
    assert _face(fig.faces, (4.1, 2.0)) == "clara"        # da esquerda
    assert _face(fig.faces, (5.0, 1.1)) == "escura"       # de baixo
    assert _face(fig.faces, (5.9, 2.0)) == "escura"       # da direita
    assert _face(fig.faces, (5.1, 2.1)) == "clara"        # plataforma
    plataforma = fig.faces[-1][0]
    assert [v for p in sorted(plataforma) for v in p] == pytest.approx(   # approx não aceita tuplas aninhadas
        [v for p in sorted([(4.75, 1.75), (5.25, 1.75), (5.25, 2.25), (4.75, 2.25)]) for v in p])


def test_sapata_reta_uma_face_clara():
    ed, fund, s = _caso(h0=0.60)
    (fig,) = [f for f in pl.figuras_da_planta(ed, fund.id) if f.elemento_id == s.id]
    assert len(fig.faces) == 1 and fig.faces[0][1] == "clara"


def test_pilar_que_nasce_na_sapata():
    ed, fund, _s = _caso()
    assert pl.pilares_sobre_fundacao(pl.figuras_da_planta(ed, fund.id)) == {"P1"}     # o P2 não tem sapata


def test_hachura_de_concreto_cabe_no_poligono_e_e_estavel():
    quadrado = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))
    tri, pts = hc.marcas(quadrado, 0.1, 0.03)
    assert tri and pts
    assert all(pg.ponto_no_poligono(q, quadrado) == pg.DENTRO for t in tri for q in t)
    assert all(pg.ponto_no_poligono(q, quadrado) == pg.DENTRO for q in pts)
    for t in tri:                                          # lado 0,03 (equilátero)
        assert pg.area(t) == pytest.approx(3 ** 0.5 / 4 * 0.03 ** 2, rel=1e-6)
    assert hc.marcas(quadrado, 0.1, 0.03) == (tri, pts)    # determinística


def test_vista_em_plotagem_pinta_as_faces(qtbot):
    from PySide6.QtGui import QColor

    from estructo_ui.planta.vista import CINZA_FACE_SAPATA, VistaPlanta
    ed, fund, s = _caso()
    v = VistaPlanta()
    qtbot.addWidget(v)
    v.carregar(ed, fund.id)
    faces = lambda: [i for i in v.cena.items() if i.data(1) == "face_sapata"]          # noqa: E731
    assert faces() == []                                   # fora da plotagem: como antes
    v.definir_estado_plotagem("formas")
    cores = sorted(i.brush().color().name().upper() for i in faces())
    assert cores == sorted([CINZA_FACE_SAPATA["clara"]] * 3 + [CINZA_FACE_SAPATA["escura"]] * 2)
    assert any(i.data(1) == "concreto_sapata" for i in v.cena.items())
    p1 = v.itens["P1"][0]
    assert not any(f.data(1) == "detalhe" for f in p1.childItems())     # sem os traços a 45°
    assert p1.brush().color() == QColor("#FFFFFF")
    v.definir_estado_plotagem("modelador")
    assert faces() == []
    assert any(f.data(1) == "detalhe" for f in v.itens["P1"][0].childItems())


def test_titulo_da_fundacao_na_face_direita():
    """Pedido de 21/11/2026 22h56: título e dimensões da sapata e do bloco por fora, na face lateral direita: o ponto
    do rótulo é o canto superior direito do contorno (base de (4; 1) a (6; 3) → (6; 3)); o texto sai à direita dele."""
    ed, fund, s = _caso()
    (fig,) = [f for f in pl.figuras_da_planta(ed, fund.id) if f.elemento_id == s.id]
    assert fig.posicao_rotulo == pytest.approx((6.0, 3.0)) and fig.ancora_rotulo == "inicio"


def test_rotulo_da_sapata():
    """Pedido de 21/11/2026 22h58: título, dimensão em planta e alturas. S1 2,00 × 2,00, h = 60, h0 = 25 (chanfrada):
    "200/200" e "HF=60/H0=25"; reta (h0 = 60): só "HF=60"."""
    ed, fund, s = _caso()
    (fig,) = [f for f in pl.figuras_da_planta(ed, fund.id) if f.elemento_id == s.id]
    assert (fig.titulo, fig.dimensao, fig.dimensao_superior) == ("S1", "200/200", "HF=60/H0=25")
    ed, fund, s = _caso(h0=0.60)
    (fig,) = [f for f in pl.figuras_da_planta(ed, fund.id) if f.elemento_id == s.id]
    assert fig.dimensao_superior == "HF=60"
