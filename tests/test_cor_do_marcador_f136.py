"""IU.F136 (19/12/2026, o 1º movimento do mouse depois de um comando): a cor do marcador (snap, prévia, leitura do
cursor) sai das cores de apoio da tela, sem refazer o esquema da planta a cada leitura.

Oráculo: `cores["marcador"]`, o esquema inteiro de antes, no fundo claro e no escuro, nos estados modelador,
verificação e fôrmas, dentro e fora do redesenho (cores fixas); e a prévia e o marcador pintados com ela. O ganho: o
movimento do mouse num comando não refaz o esquema.
"""
from __future__ import annotations


def _vista(qtbot):
    from estructo_ui.planta import VistaPlanta
    v = VistaPlanta(None)
    qtbot.addWidget(v)
    return v


def test_cor_igual_a_do_esquema(qtbot):
    v = _vista(qtbot)
    conferidas = 0
    for escuro in (False, True):
        v.definir_fundo_escuro(escuro)
        for estado in ("modelador", "verificacao", "formas"):
            try:
                v.definir_estado_plotagem(estado)
            except (KeyError, ValueError):
                continue
            assert v.cor_do_marcador() == v.cores["marcador"], (escuro, estado)
            v._cores_fixas = v._cores_do_esquema()       # dentro do redesenho (cores fixas)
            try:
                assert v.cor_do_marcador() == v.cores["marcador"], (escuro, estado, "fixas")
            finally:
                v._cores_fixas = None
            conferidas += 1
    assert conferidas >= 4


def test_movimento_no_comando_sem_refazer_o_esquema(qtbot, monkeypatch):
    from PySide6.QtGui import QColor
    from estructo_ui.planta import desenho as dp
    v = _vista(qtbot)
    v.resize(800, 600)
    v.show()
    v.fonte_lancamento = lambda: {"b": 0.2, "h": 0.4, "angulo": 0.0, "insercao": "Centro"}
    v.iniciar_lancamento("Pilar")
    chamadas = []
    original = dp.DesenhoPlantaMixin._cores_do_esquema
    monkeypatch.setattr(dp.DesenhoPlantaMixin, "_cores_do_esquema", lambda self: chamadas.append(1) or original(self))
    from PySide6.QtCore import QPointF
    v.mover_cursor(QPointF(300.0, 200.0))
    v.mover_cursor(QPointF(310.0, 207.0))
    assert v.previa.isVisible()                 # a prévia do pilar no cursor
    assert chamadas == []
    cor = QColor(v.cor_do_marcador())
    for item in (v.previa, getattr(v, "marcador", None)):
        if item is not None and item.isVisible():
            assert item.pen().color().rgb() == cor.rgb()
