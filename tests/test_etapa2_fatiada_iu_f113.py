"""IU.F113 (15/12/2026): a 2ª etapa do redesenho em duas voltas da tela (as figuras numa, o desenho na outra). Oráculo:
a planta desenhada inteira numa vista nova (retrato do MS.2), no caminho normal, com outro comando chegando entre as
duas voltas e com a vista mudando entre elas (as figuras guardadas não valem mais: o redesenho as refaz)."""
from __future__ import annotations

import pytest

from tests.test_duas_etapas_iu_f105 import _igual_a_inteira, montado  # noqa: F401  (fixture)


def _apagar(ed, h, cm, viga):
    from estructo.modelo.contorno_lajes import ajustar_lajes
    return h.executar(ajustar_lajes(ed, cm.apagar(ed, [viga.id])))


def test_etapa2_em_duas_voltas(qtbot, montado):  # noqa: F811
    ed, pav, vista, h, cm = montado
    assert vista.etapa2_fatiada
    vista.aplicar(_apagar(ed, h, cm, pav.vigas[len(pav.vigas) // 2]))
    assert vista._etapa2_pendente
    vista._etapa2_depois_do_quadro()               # 1ª volta: só as figuras
    assert vista._etapa2_pendente and vista._figuras_etapa2 is not None
    qtbot.waitUntil(lambda: not vista._etapa2_pendente, timeout=2000)
    assert vista._figuras_etapa2 is None
    _igual_a_inteira(vista)


def test_outro_comando_entre_as_voltas(qtbot, montado):  # noqa: F811
    ed, pav, vista, h, cm = montado
    vista.aplicar(_apagar(ed, h, cm, pav.vigas[len(pav.vigas) // 2]))
    vista._etapa2_depois_do_quadro()
    pilar = next(p for p in ed.pilares if p.id in vista.itens)
    vista.aplicar(h.executar(cm.mover(ed, [pilar.id], 0.05, 0.0)))   # chega antes da 2ª volta
    qtbot.waitUntil(lambda: not vista._etapa2_pendente and vista._figuras_etapa2 is None, timeout=2000)
    _igual_a_inteira(vista)


def test_vista_mudou_entre_as_voltas(qtbot, montado, monkeypatch):  # noqa: F811
    ed, pav, vista, h, cm = montado
    vista.aplicar(_apagar(ed, h, cm, pav.vigas[len(pav.vigas) // 2]))
    vista._etapa2_depois_do_quadro()
    guardadas = vista._figuras_etapa2[1]
    vista.invalidar_cenas()                        # a vista (ou o modelo, por fora) mudou no meio
    chamadas = []
    original = type(vista)._figuras_do_pavimento
    monkeypatch.setattr(type(vista), "_figuras_do_pavimento", lambda self: (chamadas.append(1), original(self))[1])
    vista._etapa2_desenhar()
    assert chamadas                               # as figuras foram refeitas, não as guardadas
    assert vista.figuras is not guardadas
    assert not vista._etapa2_pendente
    _igual_a_inteira(vista)


def test_desligada_de_uma_vez(qtbot, montado, monkeypatch):  # noqa: F811
    ed, pav, vista, h, cm = montado
    monkeypatch.setattr(type(vista), "etapa2_fatiada", False)
    vista.aplicar(_apagar(ed, h, cm, pav.vigas[len(pav.vigas) // 2]))
    vista._etapa2_depois_do_quadro()
    assert not vista._etapa2_pendente and vista._figuras_etapa2 is None
    _igual_a_inteira(vista)
