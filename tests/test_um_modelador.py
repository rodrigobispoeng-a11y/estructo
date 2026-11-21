"""Pedido de 10/11/2026 00h18: um só modelador por edifício (abrir outro pavimento troca a planta nele) e o seletor de
pavimento sempre à vista na barra da planta, ligado ao do topo."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox

from tests.test_cortes_edicao import _janela


def test_abrir_outro_pavimento_usa_o_mesmo_modelador(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    n = janela.abas_centrais.count()
    outro = next(p for p in ed.pavimentos if p.id != tipo.id)
    janela.abrir_modelador(("pavimento", ed.id, outro.id))
    assert janela.abas_centrais.count() == n
    editor = janela.abas_centrais.currentWidget()
    planta = editor.plantas["Planta"]
    assert planta.pavimento_ativo == outro.id
    assert "›" not in janela.abas_centrais.tabText(janela.abas_centrais.currentIndex())
    combo = janela.linha_contexto.findChild(QComboBox, "pavimentoModelador")   # 21/11: linha de contexto
    assert combo is not None and combo.currentData() == outro.id
    combo.setCurrentIndex(combo.findData(tipo.id))
    combo.activated.emit(combo.currentIndex())                       # escolha do usuário na barra
    assert janela.barra_topo.pavimento.currentData() == tipo.id and planta.pavimento_ativo == tipo.id
    janela.mudar_pavimento(+1)                                       # Pavimento abaixo: a barra acompanha
    assert combo.currentData() == janela.barra_topo.pavimento.currentData() == planta.pavimento_ativo
    # revisor M1: um comando do modelo refaz a lista do topo; a barra continua no pavimento da planta
    from estructo.modelo import comandos as cm
    janela._executar_dominio(cm.mover(ed, [ed.pilares[0].id], 0.1, 0.0))
    assert combo.currentData() == planta.pavimento_ativo
    assert combo.count() == len(ed.pavimentos)                       # só os pavimentos deste edifício
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_pavimento_acima_e_abaixo_sempre_a_vista(qtbot):
    """21/11/2026: os botões Pavimento acima/abaixo ficam na linha de contexto do modelador, ao lado do seletor."""
    from PySide6.QtWidgets import QToolButton
    janela, planta, ed, tipo = _janela(qtbot)
    linha = janela.linha_contexto
    acima = linha.findChild(QToolButton, "botao_pavimento_acima")
    abaixo = linha.findChild(QToolButton, "botao_pavimento_abaixo")
    assert acima is not None and abaixo is not None
    antes = janela.barra_topo.pavimento.currentIndex()
    abaixo.click()
    depois = janela.barra_topo.pavimento.currentIndex()
    acima.click()
    assert janela.barra_topo.pavimento.currentIndex() == antes and (depois != antes
                                                                   or antes == janela.barra_topo.pavimento.count() - 1)
