"""P.1c: capturas do núcleo 2D sem a planta (ADR-0007). Oráculos à mão em cada teste."""
import math

import pytest
from PySide6.QtWidgets import QGraphicsScene, QVBoxLayout

from estructo import unidades as un
from estructo.geometria import snaps as sn
from estructo.geometria.coordenadas import Referencial
from estructo_ui.desenho2d import CanvasDesenho2D, VistaDesenho2D
from estructo_ui.desenho2d import captura as cap
from estructo_ui.planta import vista as vp


class _Editor(VistaDesenho2D):
    def __init__(self):
        super().__init__()
        self.cena = QGraphicsScene(self)
        self.canvas = CanvasDesenho2D(self)
        self.canvas.setScene(self.cena)
        QVBoxLayout(self).addWidget(self.canvas)
        self._escala = 100.0                       # 100 px por metro: raio de 10 px = 0,10 m
        self.snaps_ligados = {"Extremidade"}


@pytest.fixture
def editor(qtbot):
    e = _Editor()
    qtbot.addWidget(e)
    return e


def test_captura_pela_extremidade_dentro_do_raio(editor):
    """Linha de (0, 0) a (2, 0). Com 100 px/m e raio de 10 px, o cursor a 0,06 m da ponta (2, 0) cai nela; a 0,15 m,
    não."""
    refs = sn.referencias([(0.0, 0.0), (2.0, 0.0)], [((0.0, 0.0), (2.0, 0.0))])
    ponto, snap = editor.capturar((2.06, 0.0), refs)
    assert ponto == pytest.approx((2.0, 0.0)) and snap is not None
    ponto, snap = editor.capturar((2.15, 0.3), refs)
    assert snap is None and ponto == (2.15, 0.3)


def test_ortogonal_e_sistema_local(editor):
    """Ortogonal a partir de (0, 0) com o cursor em (3, 0,4): trava em (3, 0). Com o sistema local a 90°, a cruz é a
    mesma (0° e 90°); a 45°, o cursor (3, 2,9) vai para o eixo de 45°: projeção (2,95; 2,95)."""
    vazio = sn.referencias([], [])
    editor.snaps_ligados = {"Ortogonal"}
    ponto, _ = editor.capturar((3.0, 0.4), vazio, base=(0.0, 0.0))
    assert ponto == pytest.approx((3.0, 0.0))
    assert editor.angulo_ortogonal() == 0.0
    editor.sistema_local, editor.angulo_local = True, 45.0
    assert editor.angulo_ortogonal() == pytest.approx(math.pi / 4)
    ponto, _ = editor.capturar((3.0, 2.9), vazio, base=(0.0, 0.0))
    assert ponto == pytest.approx((2.95, 2.95))


def test_entrada_em_metros_na_unidade_da_tela():
    """Padrão do modelador: coordenadas em cm (pedido de 10/11/2026 00h15). 250 cm = 2,5 m; o ângulo polar não muda."""
    assert un.unidade_de_apresentacao("coordenada") == "cm"
    m = cap.CapturaNucleo.entrada_em_metros
    assert m(("distancia", 250.0)) == ("distancia", pytest.approx(2.5))
    assert m(("relativo", (100.0, -50.0))) == ("relativo", (pytest.approx(1.0), pytest.approx(-0.5)))
    assert m(("absoluto", (10.0, 20.0)))[1] == pytest.approx((0.1, 0.2))
    assert m(("polar", (200.0, 0.5))) == ("polar", (pytest.approx(2.0), 0.5))


def test_ponto_da_entrada_com_e_sem_compartilhada(editor):
    """Base (1, 1). "@1;0" (1 m em x) vai a (2, 1). Com a compartilhada girada de 90° (o X interno é o Y da
    arquitetura), o mesmo deslocamento digitado na arquitetura vira (0, −1) interno: (1, 0). O polar a 90° perde os
    90° da rotação: r = 1 em 0° interno, (2, 1). A distância pura segue o cursor."""
    base = (1.0, 1.0)
    assert editor.ponto_da_entrada(("relativo", (1.0, 0.0)), base, None) == pytest.approx((2.0, 1.0))
    editor.coordenadas_compartilhadas = True
    editor.referencial = Referencial(0.0, 0.0, math.pi / 2)
    assert editor.ponto_da_entrada(("relativo", (1.0, 0.0)), base, None) == pytest.approx((1.0, 0.0))
    assert editor.ponto_da_entrada(("polar", (1.0, math.pi / 2)), base, None) == pytest.approx((2.0, 1.0))
    assert editor.ponto_da_entrada(("distancia", 2.0), base, (1.0, 5.0)) == pytest.approx((1.0, 3.0))
    with pytest.raises(ValueError):
        editor.ponto_da_entrada(("distancia", 2.0), None, (1.0, 5.0))


def test_leitura_relativa():
    """De (1, 1) a (4, 5): DIST 5 (3-4-5), DX 3, DY 4, ANG atan2(4, 3) = 53,13°; de (0, 0) a (0, −2): 270°."""
    dist, dx, dy, ang = cap.CapturaNucleo.leitura_relativa((1.0, 1.0), (4.0, 5.0))
    assert (dist, dx, dy) == pytest.approx((5.0, 3.0, 4.0)) and ang == pytest.approx(53.1301, abs=1e-4)
    assert cap.CapturaNucleo.leitura_relativa((0.0, 0.0), (0.0, -2.0))[3] == pytest.approx(270.0)


def test_a_planta_usa_as_capturas_do_nucleo():
    assert issubclass(vp.VistaPlanta, cap.CapturaNucleo)
    assert vp.RAIO_SNAP_PX == cap.RAIO_SNAP_PX == 10
    assert vp.VistaPlanta.capturar is cap.CapturaNucleo.capturar
