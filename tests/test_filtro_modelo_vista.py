"""Pedido de 10/11/2026 00h28: os Parâmetros de visualização valem na planta. Só Pilares marcado: a planta mostra só
os pilares; sem "Seções junto do título", a seção (25/50) some e o título fica."""
from __future__ import annotations

import copy

from PySide6.QtWidgets import QGraphicsSimpleTextItem

from tests.test_cortes_edicao import _janela


def _tipos_desenhados(planta):
    return {i.data(2) for i in planta.cena.items() if i.data(1) == "ativo" and i.data(2)}


def test_so_pilares_visiveis_e_sem_secao(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    assert {"Pilar", "Viga", "Laje"} <= _tipos_desenhados(planta)
    modelos = copy.deepcopy(janela.projeto.modelos_vista)
    modelagem = next(m for m in modelos if m.nome == "Modelagem")
    modelagem.elementos = ["Pilares"]
    modelagem.secoes = False
    from estructo_ui.janelas.parametros_visualizacao import SubstituirModelosVista
    janela._configurar(SubstituirModelosVista(janela.projeto, modelos))          # o OK da janela
    planta = janela.abas_centrais.currentWidget().plantas["Planta"]
    assert _tipos_desenhados(planta) == {"Pilar"}
    textos = [i for i in planta.cena.items() if isinstance(i, QGraphicsSimpleTextItem) and i.isVisible()]
    nomes = {t.text() for t in textos}
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    assert p1.nome in nomes and not any("/" in n for n in nomes)        # título fica; seção b/h some
    assert not any(n.startswith("V") or n.startswith("L") for n in nomes)
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_oculto_nao_da_snap(qtbot):
    """Revisor m1: com só Lajes visíveis, as faixas das vigas (faces) não entram nos segmentos de snap."""
    janela, planta, ed, tipo = _janela(qtbot)
    antes = set(planta.referencias.segmentos)
    modelos = copy.deepcopy(janela.projeto.modelos_vista)
    m = next(x for x in modelos if x.nome == "Modelagem")
    m.elementos = ["Lajes"]
    from estructo_ui.janelas.parametros_visualizacao import SubstituirModelosVista
    janela._configurar(SubstituirModelosVista(janela.projeto, modelos))
    planta = janela.abas_centrais.currentWidget().plantas["Planta"]
    depois = set(planta.referencias.segmentos)
    assert depois < antes                                   # só sai (as vigas e os pilares), nada entra
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()
