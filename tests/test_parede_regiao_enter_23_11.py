"""Pedido do Eng. Rodrigo (23/11/2026 10h46): «ao tentar inserir uma parede sobre laje, nada acontece». Os comandos
Parede sobre laje e Carga em região da laje pediam vértices até o Enter, mas não estavam entre os que concluem: o Enter
e o botão direito não faziam nada. Pela ribbon, com cliques e Enter, a carga entra na laje."""
from __future__ import annotations

from PySide6.QtCore import Qt

from tests.test_cortes_edicao import _janela


def _laje_l1(tipo):
    lj = next(x for x in tipo.lajes if x.nome == "L1")
    xs, ys = [q[0] for q in lj.contorno], [q[1] for q in lj.contorno]
    return lj, (min(xs), min(ys), max(xs), max(ys))


def test_parede_sobre_laje_pela_ribbon_conclui_no_enter(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.perguntar_carga_linear = lambda titulo, onde="": ("Permanente", 7.56, "", {"alvenaria": "CER14",
                                                                                      "altura": 2.8}, "")
    lj, (x0, y0, x1, y1) = _laje_l1(tipo)
    antes = len(lj.cargas_lineares)
    janela.registro.executar("cargas.parede_laje")
    assert planta.comando == "parede_laje"
    ym = (y0 + y1) / 2
    planta.ponto_escolhido((x0 + 0.5, ym))
    planta.ponto_escolhido((x1 - 0.5, ym))
    qtbot.keyClick(planta.canvas, Qt.Key.Key_Return)
    lj, _ = _laje_l1(tipo)
    assert len(lj.cargas_lineares) == antes + 1 and planta.comando is None
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_carga_em_regiao_pela_ribbon_conclui_no_botao_direito_com_dois_cantos(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.perguntar_carga_area = lambda titulo, onde="": ("Permanente", 1.0, "", "")
    lj, (x0, y0, x1, y1) = _laje_l1(tipo)
    antes = len([c for c in lj.cargas if getattr(c, "regiao", None)])
    janela.registro.executar("cargas.area_regiao")
    assert planta.comando == "carga_regiao"
    planta.ponto_escolhido((x0 + 0.5, y0 + 0.5))
    planta.ponto_escolhido((x0 + 1.5, y0 + 1.5))
    assert planta.botao_direito(None)
    lj, _ = _laje_l1(tipo)
    regioes = [c for c in lj.cargas if getattr(c, "regiao", None)]
    assert len(regioes) == antes + 1 and len(regioes[-1].regiao) == 4
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()
