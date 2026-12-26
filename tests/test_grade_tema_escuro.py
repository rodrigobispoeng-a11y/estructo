"""Pedido do Eng. Rodrigo (10/11/2026 01h09): no tema escuro, os modelos de vista com fundo "Claro" (Fôrmas,
Verificação) pintavam a grade quase branca sobre o fundo escuro do tema. As cores da planta seguem o fundo pintado."""
from estructo_ui.planta import vista as vp
from estructo_ui.tema import CORES_ESCURO


def test_grade_escura_no_tema_escuro_com_fundo_claro(qtbot, monkeypatch):
    planta = vp.VistaPlanta(fundo_escuro=False)
    qtbot.addWidget(planta)
    assert planta.cores["grade"] == vp._CORES[False]["grade"]          # tema claro, fundo claro: branco
    monkeypatch.setattr(vp, "CORES", CORES_ESCURO)                      # tema escuro: fundo_vista #161C24
    assert planta.fundo_e_escuro() and planta.cores["grade"] == vp._CORES[True]["grade"]
    planta.definir_fundo_escuro(True)
    assert planta.cores["grade"] == vp._CORES[True]["grade"]
