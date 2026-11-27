"""Pedido do Eng. Rodrigo (27/11/2026 12h07 Cuiabá): «no editor de armaduras, com a seleção ativada, não faça as
capturas de snaps em tudo, apenas quando algo estiver selecionado ou quando um comando de mover, copiar, arrastar grip
etc. estiver em execução».

Oráculo à mão: ferro F1 de (0; 0) a (2; 0) (documento de `test_editor_capturas_ordem_25_11`). O cursor a 2 cm da
ponta (2,02; 0,0): no Selecionar sem nada selecionado não há snap (o ponto é o próprio cursor e o símbolo não aparece);
com F1 selecionado, com a Linha em andamento ou com o grip arrastado, a extremidade (2; 0) é capturada.
"""
from __future__ import annotations

import pytest

from test_editor_capturas_ordem_25_11 import _pixel, vista  # noqa: F401  (fixture)

CURSOR = (2.02, 0.0)


def _capturou(v) -> bool:
    v.mover_cursor(_pixel(v, *CURSOR))
    return v.ultimo_snap is not None


def test_selecionar_sem_nada_selecionado_nao_captura(vista):  # noqa: F811
    vista.definir_snaps({"Extremidade"})
    vista.selecionar([])
    assert not vista.captura_em_uso()
    assert not _capturou(vista)
    assert vista.item_marcador_snap is None or not vista.item_marcador_snap.isVisible()
    assert vista._ultimo_ponto == (pytest.approx(CURSOR[0], abs=0.005), pytest.approx(CURSOR[1], abs=0.005))


def test_com_selecao_comando_ou_grip_captura(vista):  # noqa: F811
    vista.definir_snaps({"Extremidade"})
    vista.selecionar(["F1"])
    assert _capturou(vista) and vista.ultimo_snap.ponto == pytest.approx((2.0, 0.0))
    assert vista.item_marcador_snap.isVisible()
    vista.selecionar([])
    assert not _capturou(vista) and not vista.item_marcador_snap.isVisible()     # o símbolo some com a seleção
    vista.iniciar_ferramenta("Linha")
    assert _capturou(vista)
    vista.ativar_selecionar()
    vista._arrasto_vertice = ("F2", 1, _pixel(vista, 2.0, -1.0))
    assert _capturou(vista)
    vista._arrasto_vertice = None
