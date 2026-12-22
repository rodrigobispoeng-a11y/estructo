"""IU.F94 (14/12/2026, pedido do Eng. Rodrigo com a tela do TQS): o OK nas propriedades da viga (seção, nome,
excentricidade) com a tela parada só redesenha a viga.

- a viga nova aparece na hora, desenhada sozinha; a antiga fica em linha pontilhada e os itens dela se escondem;
- os demais itens da planta são os mesmos objetos de antes (nada foi refeito);
- no zoom a planta inteira é refeita: sem pontilhados nem itens escondidos, figuras iguais às do modelo (oráculo:
  `figuras_da_planta` calculada do zero);
- mudança fora da seção (o traçado, por exemplo) e desfazer seguem o redesenho de sempre.
"""
from __future__ import annotations

from pathlib import Path

import pytest

EXEMPLO = Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


@pytest.fixture()
def obra():
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    from estructo.modelo import arquivo
    return arquivo.abrir(str(EXEMPLO))


def _esperar(qtbot, ms: int = 30) -> None:
    from PySide6.QtWidgets import QApplication
    QApplication.processEvents()
    qtbot.wait(ms)
    QApplication.processEvents()


def _montar(qtbot, obra):
    from estructo.modelo import comandos as cm
    from estructo_ui.planta import VistaPlanta
    ed = obra.edificios[0]
    pav = max(ed.pavimentos, key=lambda p: len(p.vigas) + len(p.lajes))
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(1100, 760)
    vista.show()
    qtbot.waitExposed(vista)
    vista.carregar(ed, pav.id)
    vista.enquadrar()
    _esperar(qtbot)
    return ed, pav, vista, cm.Historico(obra)


def _fantasmas(vista):
    return [i for i in vista.cena.items() if i.data(1) == "fantasma_mover"]


def _zero(ed, pav, vista):
    from estructo import planta as pl
    zero = [pl.figura_na_escala(g, vista.escala_vista) for g in pl.figuras_da_planta(ed, pav.id, vista.vizinhos)]
    return zero + pl.figuras_das_cubetas(ed, pav.id)


def test_largura_da_viga_so_redesenha_a_viga(qtbot, obra):
    from PySide6.QtCore import QPointF
    from estructo.modelo import comandos as cm
    ed, pav, vista, h = _montar(qtbot, obra)
    viga = next(v for v in pav.vigas if vista._itens_dos_ids({v.id}))
    proprios = vista._itens_dos_ids({viga.id})
    outros = [i for i in vista.cena.items() if i.parentItem() is None and i not in proprios]
    vista.aplicar(h.executar(cm.alterar(ed, viga.id, b=round(viga.b + 0.30, 3))))
    _esperar(qtbot)
    assert vista._planta_desatualizada
    assert _fantasmas(vista), "a viga antiga fica em linha pontilhada"
    assert all(not i.isVisible() for i in proprios), "os itens da viga antiga saem de vista"
    nova = next(f for f in vista.figuras if f.elemento_id == viga.id and f.camada == "ativo")
    assert any(i.isVisible() and i.data(0) == viga.id for i in vista.cena.items() if i.parentItem() is None), \
        "a viga nova aparece na hora"
    assert nova.contornos, "a figura da viga nova vale para snaps e seleção até o redesenho"
    vivos = [i for i in outros if i.scene() is vista.cena and i.isVisible() == i.isVisible()]
    assert len(vivos) == len(outros), "o resto da planta não foi refeito"

    vista.zoom_em(QPointF(vista.canvas.viewport().rect().center()), 1.2)
    _esperar(qtbot)
    assert not vista._planta_desatualizada
    assert not _fantasmas(vista)
    assert all(i.isVisible() for i in vista._itens_dos_ids({viga.id}))
    assert not [i for i in vista.cena.items() if i.parentItem() is None and i.data(0) == viga.id
                and not i.isVisible()], "nenhum item escondido da viga antiga fica na cena"
    assert vista.figuras == _zero(ed, pav, vista)


def test_desfazer_antes_do_zoom_e_traçado_seguem_o_redesenho_de_sempre(qtbot, obra):
    from estructo.modelo import comandos as cm
    ed, pav, vista, h = _montar(qtbot, obra)
    viga = next(v for v in pav.vigas if vista._itens_dos_ids({v.id}))
    figuras_antes = list(vista.figuras)
    vista.aplicar(h.executar(cm.alterar(ed, viga.id, h=round(viga.h + 0.20, 3))))
    _esperar(qtbot)
    assert vista._planta_desatualizada
    vista.aplicar(h.desfazer())
    _esperar(qtbot)
    assert not _fantasmas(vista) and not vista._planta_desatualizada
    assert vista.figuras == figuras_antes
    # o traçado da viga muda os encontros e as lajes: redesenho de sempre
    pontos = [tuple(p) for p in viga.pontos]
    pontos[-1] = (pontos[-1][0] + 0.01, pontos[-1][1])
    vista.aplicar(h.executar(cm.alterar(ed, viga.id, pontos=pontos)))
    _esperar(qtbot)
    assert not _fantasmas(vista) and not vista._planta_desatualizada
    assert vista.figuras == _zero(ed, pav, vista)


def _estilos(vista):
    saida = []
    for i in vista.cena.items():
        caneta = i.pen() if hasattr(i, "pen") else None
        pincel = i.brush() if hasattr(i, "brush") else None
        saida.append((id(i), caneta.color().rgba() if caneta else None, caneta.widthF() if caneta else None,
                      pincel.color().rgba() if pincel else None))
    return sorted(saida)


def test_estilo_da_selecao_sem_pintar_tudo_de_novo(qtbot, obra):
    """Depois do OK, a seleção reaplicada (a janela reaplica a cada comando) pinta só a viga nova: o estilo de todos os
    itens fica igual ao da pintura inteira (oráculo: `_estilo_selecao()` sem `somente`)."""
    from estructo.modelo import comandos as cm
    ed, pav, vista, h = _montar(qtbot, obra)
    viga = next(v for v in pav.vigas if vista._itens_dos_ids({v.id}))
    vista.selecionar(frozenset({viga.id}))
    _esperar(qtbot)
    vista.aplicar(h.executar(cm.alterar(ed, viga.id, b=round(viga.b + 0.30, 3))))
    assert vista._planta_desatualizada
    assert getattr(vista, "_estilo_pintado", None) == vista._assinatura_do_estilo()
    vista.selecionar(frozenset({viga.id}))
    parcial = _estilos(vista)
    vista._estilo_selecao()
    assert _estilos(vista) == parcial
