"""IU.F95 (14/12/2026, Eng. Rodrigo: «no TQS, o grip de vigas e vértices de pilares gera somente uma linha elástica
com as coordenadas do ponto; só quando o clique no ponto final é feito, a planta se atualiza»): durante o grip da viga e
do pilar não há contorno de prévia, só a linha elástica do ponto de origem até o cursor (e as coordenadas na barra)."""
from __future__ import annotations

from pathlib import Path

import pytest

EXEMPLO = Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


@pytest.fixture()
def vista(qtbot):
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    from estructo.modelo import arquivo
    from estructo_ui.planta import VistaPlanta
    ed = arquivo.abrir(str(EXEMPLO)).edificios[0]
    pav = max(ed.pavimentos, key=lambda p: len(p.vigas))
    v = VistaPlanta(None)
    qtbot.addWidget(v)
    v.resize(900, 700)
    v.show()
    v.carregar(ed, pav.id)
    v.enquadrar()
    return v, ed, pav


@pytest.mark.parametrize("tipo", ["viga", "pilar"])
def test_grip_mostra_so_a_linha_elastica(vista, tipo):
    v, ed, pav = vista
    if tipo == "viga":
        el = pav.vigas[0]
        vertices = [tuple(p) for p in el.pontos]
    else:
        el = next(p for p in ed.pilares if p.id in v.itens)
        v.selecionar(frozenset({el.id}))
        vertices = [tuple(p) for p in v.vertices_do_grip()[1]]
    v.selecionar(frozenset({el.id}))
    origem = vertices[0]
    destino = (origem[0] + 0.37, origem[1] + 0.21)
    v._arrasto_vertice = (el.id, 0, vertices)
    v.ponto_cursor = destino
    v._previa_do_grip(el.id, 0, vertices, destino)
    assert v.previa.path().isEmpty() and not v.previa.isVisible(), "sem o contorno da prévia"
    v._atualizar_marcador()
    assert v.elastico.isVisible()
    linha = v.elastico.path()
    assert (linha.elementAt(0).x, linha.elementAt(0).y) == pytest.approx(origem)
    assert (linha.elementAt(1).x, linha.elementAt(1).y) == pytest.approx(destino)
    v._arrasto_vertice = None
