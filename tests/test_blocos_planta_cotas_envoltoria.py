"""Q.8b8: cotas na planta do bloco (cadeia das estacas e total, em x e em y) e troca do rótulo das estacas entre a
reação da combinação e a envoltória."""
from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QImage  # noqa: E402

from estructo import unidades as un  # noqa: E402
from estructo_ui.blocos import visualizador as vz  # noqa: E402


@pytest.fixture
def janela(qtbot):
    j = vz.exemplo()
    qtbot.addWidget(j)
    j.resize(1200, 800)
    return j


def test_cadeias_de_cotas_somam_o_total(janela):
    """Bloco de exemplo 2,50 × 2,50 m com estacas a ±0,75 m (eixos a 0,50 m das bordas, como na planta): cadeia
    0,50 + 1,50 + 0,50 = 2,50 nas duas direções."""
    xs, ys = janela.planta.cadeias()
    for pts in (xs, ys):
        trechos = [b - a for a, b in zip(pts, pts[1:])]
        assert sum(trechos) == pytest.approx(pts[-1] - pts[0])
        assert trechos == pytest.approx([0.50, 1.50, 0.50])


def test_camada_de_cotas_liga_e_desliga(janela):
    p = janela.planta
    assert "cotas" in p.camadas
    janela.camadas["cotas"].setChecked(False)
    assert "cotas" not in p.camadas
    for vista in ("planta", "corte_xz"):
        p.mudar_vista(vista)
        img = QImage(p.size(), QImage.Format.Format_ARGB32)
        p.render(img)
        assert not img.isNull()


def test_rotulo_das_estacas_com_a_envoltoria(janela):
    p = janela.planta
    env = janela.envoltoria.estaca("E1")
    assert "máx" not in p.texto_estaca("E1")
    janela.reacoes_2d.setCurrentIndex(1)
    txt = p.texto_estaca("E1")
    f = lambda v: un.formatar_grandeza(v, "forca", com_unidade=True)
    curto = lambda n: n.split(" (")[0]                   # nome curto da combinação no rótulo
    assert txt == f"E1\nmáx {f(env.r_max)} ({curto(env.comb_max)})\nmín {f(env.r_min)} ({curto(env.comb_min)})"
    ctx = janela.contexto()
    outra = vz.exemplo()
    outra.aplicar_contexto(ctx)
    assert outra.planta.reacoes_da_envoltoria
