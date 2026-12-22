"""M2a (12/12/2026, meta do Eng. Rodrigo: trocar de pavimento no modelador abaixo de 100 ms): a miniatura da planta do
pavimento redesenhava o pavimento inteiro fora da tela logo depois de cada 1ª visita (OBRA-7: 110–1.080 ms de tela
parada com o Início escondido). Agora ela espera o Início aparecer ou a máquina parar (mouse imóvel, sem botão).
Teste de tela, sem cálculo; oráculo: a miniatura existe ou não na guarda em cada situação."""
from __future__ import annotations

import itertools

from PySide6.QtCore import QPoint

from estructo_ui.principal import miniaturas_modelo as mm


def _janela(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    from tools.exemplo_3d import projeto_exemplo
    p = projeto_exemplo(recursos_recentes=False)
    e = p.edificios[0]
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    j.definir_projeto(p)
    return j, e


def _mouse_andando(monkeypatch):
    passos = itertools.count()
    monkeypatch.setattr("PySide6.QtGui.QCursor.pos", staticmethod(lambda: QPoint(next(passos), 0)))


def test_planta_espera_com_o_mouse_andando_e_sai_quando_ele_para(qtbot, monkeypatch):
    j, e = _janela(qtbot)
    monkeypatch.setattr(type(j), "PARADA_PARA_PLANTA_S", 0.6)
    monkeypatch.setattr(type(j), "INTERVALO_ESPERA_PLANTA_MS", 100)
    # IU.F120: a planta pedida é a de outro pavimento (a do pavimento à vista no modelador espera o Início)
    aberto, pav = e.pavimentos[0], e.pavimentos[1]
    j.abrir_modelador(("pavimento", e.id, aberto.id))
    qtbot.waitUntil(lambda: not j._inicio_a_vista(), timeout=5000)
    chave = mm.chave_pavimento(e.id, pav.id)
    _mouse_andando(monkeypatch)
    j.pedir_miniatura(("pavimento", e.id, pav.id))
    qtbot.wait(1500)                                   # mouse andando: nada desenhado, pedido continua na fila
    assert j.miniaturas_modelo().obter_imagem(chave) is None
    assert ("pavimento", e.id, pav.id) in j._miniaturas_pedidas
    monkeypatch.setattr("PySide6.QtGui.QCursor.pos", staticmethod(lambda: QPoint(7, 7)))   # parou
    qtbot.waitUntil(lambda: j.miniaturas_modelo().obter_imagem(chave) is not None, timeout=10000)
    j.close()


def test_planta_sai_quando_o_inicio_aparece(qtbot, monkeypatch):
    j, e = _janela(qtbot)
    monkeypatch.setattr(type(j), "INTERVALO_ESPERA_PLANTA_MS", 100)
    pav = e.pavimentos[0]
    j.abrir_modelador(("pavimento", e.id, pav.id))
    qtbot.waitUntil(lambda: not j._inicio_a_vista(), timeout=5000)
    chave = mm.chave_pavimento(e.id, pav.id)
    _mouse_andando(monkeypatch)
    j.pedir_miniatura(("pavimento", e.id, pav.id))
    qtbot.wait(800)
    assert j.miniaturas_modelo().obter_imagem(chave) is None
    j.abas_centrais.setCurrentWidget(j.inicio)         # o engenheiro volta ao Início: a miniatura sai mesmo com o mouse
    qtbot.waitUntil(lambda: j.miniaturas_modelo().obter_imagem(chave) is not None, timeout=10000)
    j.close()
