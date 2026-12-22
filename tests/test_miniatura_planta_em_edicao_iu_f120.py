"""IU.F120 (15/12/2026, Eng. Rodrigo: nada trava a tela depois dos comandos do modelador): a miniatura da planta do
pavimento à vista no modelador não é desenhada com a máquina parada; espera o Início aparecer ou o engenheiro sair do
pavimento. Na OBRA-7 ela refazia o LAZER fora da tela a cada pausa entre comandos e o último passo (a foto da planta)
parava a tela 120–190 ms. Teste de tela, sem cálculo; oráculo: a miniatura existe ou não na guarda em cada situação."""
from __future__ import annotations

from PySide6.QtCore import QPoint

from estructo_ui.principal import miniaturas_modelo as mm


def _janela(qtbot, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    from tools.exemplo_3d import projeto_exemplo
    p = projeto_exemplo(recursos_recentes=False)
    e = p.edificios[0]
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    j.definir_projeto(p)
    monkeypatch.setattr(type(j), "PARADA_PARA_PLANTA_S", 0.3)
    monkeypatch.setattr(type(j), "INTERVALO_ESPERA_PLANTA_MS", 100)
    monkeypatch.setattr("PySide6.QtGui.QCursor.pos", staticmethod(lambda: QPoint(7, 7)))   # mouse parado
    return j, e


def test_planta_em_edicao_espera_o_inicio(qtbot, monkeypatch):
    j, e = _janela(qtbot, monkeypatch)
    pav = e.pavimentos[0]
    j.abrir_modelador(("pavimento", e.id, pav.id))
    qtbot.waitUntil(lambda: not j._inicio_a_vista(), timeout=5000)
    assert (e.id, pav.id) in j._plantas_em_edicao()
    chave = mm.chave_pavimento(e.id, pav.id)
    j.pedir_miniatura(("pavimento", e.id, pav.id), refazer=True)
    qtbot.wait(1500)                                   # máquina parada, mas a planta está à vista no modelador
    assert j.miniaturas_modelo().obter_imagem(chave) is None
    assert ("pavimento", e.id, pav.id) in j._miniaturas_pedidas
    j.abas_centrais.setCurrentWidget(j.inicio)         # o Início aparece: a miniatura sai
    qtbot.waitUntil(lambda: j.miniaturas_modelo().obter_imagem(chave) is not None, timeout=10000)
    j.close()


def test_planta_sai_quando_o_engenheiro_troca_de_pavimento(qtbot, monkeypatch):
    j, e = _janela(qtbot, monkeypatch)
    pav, outro = e.pavimentos[0], e.pavimentos[1]
    j.abrir_modelador(("pavimento", e.id, pav.id))
    qtbot.waitUntil(lambda: not j._inicio_a_vista(), timeout=5000)
    chave = mm.chave_pavimento(e.id, pav.id)
    j.pedir_miniatura(("pavimento", e.id, pav.id), refazer=True)
    qtbot.wait(1000)
    assert j.miniaturas_modelo().obter_imagem(chave) is None
    j._ir_para_pavimento(outro.id)                     # saiu do pavimento: com a máquina parada, a dele sai
    qtbot.waitUntil(lambda: j.miniaturas_modelo().obter_imagem(chave) is not None, timeout=10000)
    j.close()
