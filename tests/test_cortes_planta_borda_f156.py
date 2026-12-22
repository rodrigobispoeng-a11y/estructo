"""IU.F156 (20/12/2026, cortar os tempos do modelador): a borda da seção rebatida na planta fica guardada pelos pontos.
Oráculo independente: a conta de antes do IU.F156, escrita aqui (união das partes no Qt, `simplified`, pontas abertas
tiradas por `sem_os_trechos`); a borda guardada tem os mesmos elementos, e a segunda chamada não refaz a conta."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF  # noqa: E402
from PySide6.QtGui import QPainterPath, QPolygonF  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from estructo_ui.planta import VistaPlanta  # noqa: E402
from estructo_ui.planta.desenho import sem_os_trechos  # noqa: E402

app = QApplication.instance() or QApplication([])

# viga 20 × 50 e a laje de 12 cm dos dois lados (como a seção rebatida local), pontas da laje abertas
VIGA = [(0.0, 0.0), (0.2, 0.0), (0.2, -0.5), (0.0, -0.5)]
LAJE_E = [(-0.8, 0.0), (0.0, 0.0), (0.0, -0.12), (-0.8, -0.12)]
LAJE_D = [(0.2, 0.0), (1.0, 0.0), (1.0, -0.12), (0.2, -0.12)]
ABERTAS = [((-0.8, 0.0), (-0.8, -0.12)), ((1.0, 0.0), (1.0, -0.12))]


def _como_antes(contornos, abertas):
    uniao = QPainterPath()
    for pontos in contornos:
        parte = QPainterPath()
        parte.addPolygon(QPolygonF([QPointF(*q) for q in pontos]))
        parte.closeSubpath()
        uniao = uniao.united(parte)
    borda = uniao.simplified()
    return sem_os_trechos(borda, abertas) if abertas else borda


def _elementos(caminho):
    return [(caminho.elementAt(i).type, round(caminho.elementAt(i).x, 9), round(caminho.elementAt(i).y, 9))
            for i in range(caminho.elementCount())]


def test_borda_guardada_igual_a_conta_de_antes():
    planta = VistaPlanta(None)
    for contornos, abertas in (([VIGA, LAJE_E, LAJE_D], ABERTAS), ([VIGA, LAJE_E, LAJE_D], []), ([VIGA], [])):
        primeira = planta._borda_da_secao_rebatida(contornos, abertas)
        assert _elementos(primeira) == _elementos(_como_antes(contornos, abertas))
        assert primeira.elementCount() > 0
        # a segunda vez vem da memória (o mesmo objeto), mesmo com listas novas dos mesmos pontos
        assert planta._borda_da_secao_rebatida([list(p) for p in contornos], list(abertas)) is primeira


def test_pontos_diferentes_refazem_a_borda():
    planta = VistaPlanta(None)
    antes = planta._borda_da_secao_rebatida([VIGA, LAJE_E], [])
    viga_mais_alta = [(x, y if y == 0.0 else -0.6) for x, y in VIGA]
    depois = planta._borda_da_secao_rebatida([viga_mais_alta, LAJE_E], [])
    assert _elementos(depois) == _elementos(_como_antes([viga_mais_alta, LAJE_E], []))
    assert _elementos(depois) != _elementos(antes)


def test_sem_partes_nao_tem_borda():
    assert VistaPlanta(None)._borda_da_secao_rebatida([], []) is None
