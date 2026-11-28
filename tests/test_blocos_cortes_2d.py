"""Q.8b6: cortes 2D (x–z e y–z) do visualizador do bloco, na mesma vista da planta."""
from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QImage  # noqa: E402

from estructo_ui.blocos import visualizador as vz  # noqa: E402
from estructo_ui.blocos.planta_bloco import VISTAS  # noqa: E402


@pytest.fixture
def janela(qtbot):
    j = vz.exemplo()
    qtbot.addWidget(j)
    j.resize(1200, 800)
    return j


def _pintar(w) -> QImage:
    img = QImage(w.size(), QImage.Format.Format_ARGB32)
    img.fill(0)
    w.render(img)
    return img


def test_vistas_trocam_pela_caixa(janela):
    caixa = janela.vista2d
    assert [caixa.itemData(k) for k in range(caixa.count())] == list(VISTAS)
    for chave in VISTAS:
        caixa.setCurrentIndex(caixa.findData(chave))
        assert janela.planta.vista == chave
        assert not _pintar(janela.planta).isNull()
    with pytest.raises(ValueError):
        janela.planta.mudar_vista("corte_xy")


def test_corte_escala_cobre_bloco_e_estacas(janela):
    """No corte x–z o eixo vertical é z: o topo do arranque fica acima do topo do bloco, e a ponta desenhada da
    estaca abaixo do fundo, todos dentro da vista."""
    p = janela.planta
    p.resize(500, 400)
    p.mudar_vista("corte_xz")
    T, esc = p._transformacao()
    c = p.cena
    bloco = next(q for q in c.prismas if q.tipo == "bloco")
    pilar = next(q for q in c.prismas if q.tipo == "pilar")
    estaca = c.cilindros[0]
    topo_bloco = T(0.0, bloco.z1).y()
    assert T(0.0, pilar.z1).y() < topo_bloco < T(0.0, bloco.z0).y() < T(0.0, estaca.b[2]).y()
    for q in (T(min(x for x, _ in bloco.contorno), pilar.z1), T(max(x for x, _ in bloco.contorno), estaca.b[2])):
        assert 0 <= q.x() <= p.width() and 0 <= q.y() <= p.height()
    # a escala é a mesma nas duas direções (corte sem distorção): h do bloco em px = h × esc
    assert T(0.0, bloco.z0).y() - topo_bloco == pytest.approx((bloco.z1 - bloco.z0) * esc)


def test_contexto_guarda_a_vista_2d(janela):
    janela.vista2d.setCurrentIndex(janela.vista2d.findData("corte_yz"))
    ctx = janela.contexto()
    assert ctx["vista2d"] == "corte_yz"
    outra = vz.exemplo()
    outra.aplicar_contexto(ctx)
    assert outra.planta.vista == "corte_yz"


def test_rotulos_sobrepostos_juntam_valores_diferentes():
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QColor

    from estructo_ui.blocos.planta_bloco import juntar_rotulos

    azul = QColor(0, 0, 255)
    r = juntar_rotulos([(QPointF(100, 50), "28,9", azul), (QPointF(102, 51), "40,9", azul),
                        (QPointF(101, 50), "28,9", azul), (QPointF(200, 50), "34,6", azul)])
    assert [t for _, t, _ in r] == ["28,9 / 40,9", "34,6"]


def test_barra_perpendicular_ao_corte_nao_tem_rotulo(janela):
    """No corte x–z os tirantes paralelos a y viram ponto; o rótulo deles fica só no corte y–z."""
    from PySide6.QtGui import QPainter

    p = janela.planta
    p.resize(500, 400)
    img = QImage(p.size(), QImage.Format.Format_ARGB32)
    pintor = QPainter(img)
    p.mudar_vista("corte_xz")
    T, _ = p._transformacao()
    rot_xz = p._barras(pintor, T, 0, 2)
    p.mudar_vista("corte_yz")
    T, _ = p._transformacao()
    rot_yz = p._barras(pintor, T, 1, 2)
    pintor.end()
    tir = [b for b in p.cena.barras if b.tipo == "tirante" and abs(b.forca) >= 0.05 * p.cena.fmax]
    em_x = [b for b in tir if abs(b.a[1] - b.b[1]) < 1e-9]
    em_y = [b for b in tir if abs(b.a[0] - b.b[0]) < 1e-9]
    assert em_x and em_y
    assert len(rot_xz) == len(em_x) and len(rot_yz) == len(em_y)
