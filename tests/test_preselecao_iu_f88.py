"""IU.F88 (14/12/2026, «a pré-seleção não está funcionando sempre»): cotas, eixos e cargas desenhados por cima do pilar
tomavam o pixel do cursor; o pilar não brilhava e o clique escolhia a cota. Como no TQS, com o cursor dentro do pilar o
pilar brilha (quadrado branco) e é o que o clique escolhe; fora de elementos estruturais, o desenho se escolhe como antes.

Oráculo: no edifício-modelo, em toda planta com pilares sob cotas ou eixos, o centro de cada pilar visível brilha e
escolhe o próprio pilar (antes da correção, 26 de 39 alvos no pavimento mais cheio falhavam)."""
from __future__ import annotations

from pathlib import Path

import pytest

EXEMPLO = Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


def test_pilar_sob_cota_ou_eixo_brilha_e_se_escolhe(qtbot):
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    from PySide6.QtCore import QPoint, QPointF
    from estructo.modelo import arquivo
    from estructo_ui.planta import VistaPlanta
    ed = arquivo.abrir(str(EXEMPLO)).edificios[0]
    pav = max(ed.pavimentos, key=lambda p: len(p.vigas) + len(p.lajes))
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(1400, 900)
    vista.show()
    qtbot.waitExposed(vista)
    vista.carregar(ed, pav.id)
    vista.enquadrar()
    desenhos = {d.id for d in vista._desenhos_do_pavimento()} | {x.id for x in vista._eixos_visiveis()}
    sob_desenho = 0
    for f in vista.figuras:
        if f.camada != "ativo" or f.tipo != "Pilar" or not f.contornos:
            continue
        anel = f.contornos[0]
        c = vista.canvas.mapFromScene(QPointF(sum(p[0] for p in anel) / len(anel), sum(p[1] for p in anel) / len(anel)))
        pos = QPoint(round(c.x()), round(c.y()))
        if not vista.canvas.viewport().rect().contains(pos):
            continue
        do_topo = next((i.data(4) for i in vista.canvas.items(pos.x(), pos.y()) if i.data(4)), None)
        sob_desenho += do_topo in desenhos
        assert vista.elemento_em(pos) == f.elemento_id, f.titulo
        vista.mover_cursor(pos)
        assert vista.brilho.isVisible() and vista.brilho_id == f.elemento_id, f.titulo
    assert sob_desenho > 0, "o edifício-modelo tem pilar sob cota ou eixo (o caso do pedido)"


def test_caixa_do_titulo_sem_a_dimensao(qtbot):
    """Rodrigo, 14/12/2026 03h46 UTC: «a caixa pontilhada deve enquadrar só o título (sem a dimensão)»."""
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    from PySide6.QtCore import QPoint
    from estructo.modelo import arquivo
    from estructo_ui.planta import VistaPlanta
    ed = arquivo.abrir(str(EXEMPLO)).edificios[0]
    pav = max(ed.pavimentos, key=lambda p: len(p.vigas) + len(p.lajes))
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(1400, 900)
    vista.show()
    qtbot.waitExposed(vista)
    vista.carregar(ed, pav.id)
    vista.enquadrar()
    conferidos = 0
    for ident, (dim, _sup) in vista.rotulos_dim.items():
        titulo = vista.rotulos[ident]
        if dim is None or not dim.isVisible() or dim.parentItem() is not titulo:
            continue
        c = vista.canvas.mapFromScene(titulo.mapToScene(titulo.boundingRect().center()))
        achado = vista._titulo_no_pixel(QPoint(round(c.x()), round(c.y())))
        if achado is None or achado[0] != ident:
            continue
        caixa = achado[1].boundingRect()
        assert not caixa.contains(dim.sceneBoundingRect().center()), ident     # a folga de 15 % pode encostar
        assert caixa.contains(titulo.mapToScene(titulo.boundingRect()).boundingRect().center())
        conferidos += 1
    assert conferidos > 0
