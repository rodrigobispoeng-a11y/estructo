"""Duplo clique na marcação Texto da vista 3D edita o texto no lugar (pedido do Eng. Rodrigo de 05/12/2026, fatia
seguinte à seleção das marcações, #913): uma caixa de texto abre por cima das letras, com o texto atual escolhido;
Enter (ou clicar fora) confirma, Esc cancela; Ctrl+Z volta o texto anterior. Sem cálculo de engenharia: os oráculos são
o comportamento pedido."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, Qt


@pytest.fixture
def janela(qtbot):
    from estructo.modelo import arquivo
    from estructo_ui.vista3d.janela import JanelaVista3D
    projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    j = JanelaVista3D(projeto.edificios[0])
    qtbot.addWidget(j)
    j.resize(1200, 800)
    j.show()
    qtbot.waitExposed(j)
    j.vista.desenhar_agora()
    return j


def _meio(v):
    largura, altura = v.renderer.ren.GetSize()
    return largura // 2, altura // 2


def _texto(janela, texto="Conferir viga"):
    v = janela.vista
    janela.marcar(True)
    janela.barra_marcacao.escolher("Texto")
    v.pedir_texto = lambda: texto
    cx, cy = _meio(v)
    v.comecar_marcacao(cx, cy)
    m = v.terminar_marcacao(cx + 80, cy + 60)
    c = v.marcacoes()
    x0, y0, x1, y1 = c._caixa_texto(m)
    return m, ((x0 + x1) / 2, (y0 + y1) / 2)


def _clique_por_cima(v, x, y):
    """Um clique (apertar e soltar sem arrastar) sobre a marcação, pelo caminho do mouse da vista."""
    if v.pegar_marcacao(x, y):
        v.soltar_marcacao(x, y)
    else:
        v.clicar(int(x), int(y), False)


def test_duplo_clique_no_texto_abre_a_edicao_com_o_texto_escolhido(janela):
    v = janela.vista
    m, (x, y) = _texto(janela)
    janela.marcar(False)                                      # fora da Marcação: 1º clique pela seleção
    _clique_por_cima(v, x, y)
    assert v.marcacao_selecionada() is m and not v.editando_texto_marcacao()
    _clique_por_cima(v, x, y)                                 # 2º clique logo depois, no mesmo lugar
    ed = v.editor_texto_marcacao
    assert v.editando_texto_marcacao() and ed.isVisible()
    assert ed.text() == "Conferir viga" and ed.selectedText() == "Conferir viga"
    # a caixa abre por cima das letras: o centro do texto (pixel do VTK, origem embaixo) cai dentro dela
    area = v.area_desenho
    escala = area.devicePixelRatioF()
    centro = area.mapTo(v, QPoint(round(x / escala), round(v.renderer.ren.GetSize()[1] / escala - 1 - y / escala)))
    assert ed.geometry().adjusted(-2, -2, 2, 2).contains(centro)


def test_duplo_clique_tambem_na_marcacao_e_nao_em_outros_tipos(janela):
    v = janela.vista
    _m, (x, y) = _texto(janela)                               # na Marcação (ferramenta Texto ainda ligada)
    _clique_por_cima(v, x, y)
    _clique_por_cima(v, x, y)
    assert v.editando_texto_marcacao() and len(v.marcacoes().marcacoes) == 1   # não criou outro texto
    v.cancelar_texto_marcacao()
    janela.barra_marcacao.escolher("Nuvem")
    cx, cy = _meio(v)
    nuvem_ = (v.comecar_marcacao(cx - 260, cy - 40), v.terminar_marcacao(cx - 140, cy + 40))[1]
    _clique_por_cima(v, cx - 200, cy - 40)
    _clique_por_cima(v, cx - 200, cy - 40)
    assert v.marcacao_selecionada() is nuvem_ and not v.editando_texto_marcacao()


def test_dois_cliques_espacados_nao_abrem_a_edicao(janela, monkeypatch):
    import estructo_ui.vista3d.widget as w
    v = janela.vista
    m, (x, y) = _texto(janela)
    agora = [1000.0]
    monkeypatch.setattr(w.time, "monotonic", lambda: agora[0])
    _clique_por_cima(v, x, y)
    agora[0] += 2.0                                           # bem mais que o intervalo do duplo clique do sistema
    _clique_por_cima(v, x, y)
    assert v.marcacao_selecionada() is m and not v.editando_texto_marcacao()


def test_enter_confirma_e_ctrl_z_volta_o_texto(janela, qtbot):
    v = janela.vista
    m, _ = _texto(janela)
    c = v.marcacoes()
    assert v.editar_texto_marcacao(m)
    n_hist = len(c.historico)
    ed = v.editor_texto_marcacao
    ed.setText("  Conferir viga V3  ")
    qtbot.keyClick(ed, Qt.Key.Key_Return)
    assert not v.editando_texto_marcacao() and m.texto == "Conferir viga V3"
    assert len(c.historico) == n_hist + 1 and v.marcacao_selecionada() is m
    assert v.atalho_desfazer_marcacao.isEnabled()
    v.desfazer_marcacao()
    assert [k.texto for k in c.marcacoes] == ["Conferir viga"]
    assert v.marcacao_selecionada().id == m.id                # a escolha continua na mesma marcação


def test_esc_cancela_sem_mexer_e_sem_fechar_a_marcacao(janela, qtbot):
    v = janela.vista
    m, _ = _texto(janela)                                     # na Marcação: o Esc da janela concluiria
    c = v.marcacoes()
    v.editar_texto_marcacao(m)
    n_hist = len(c.historico)
    ed = v.editor_texto_marcacao
    ed.setText("Outro")
    qtbot.keyClick(ed, Qt.Key.Key_Escape)
    assert not v.editando_texto_marcacao() and m.texto == "Conferir viga" and len(c.historico) == n_hist
    assert janela.barra_marcacao.isVisible()                  # o Esc foi da caixa de texto, não da janela
    assert v.marcacao_selecionada() is m


def test_esc_cancela_com_o_filtro_da_janela_principal(janela, qtbot):
    """28/12/2026: com o filtro do Esc da janela principal na aplicação, a janela 3D ficava com a tecla e a caixa continuava aberta."""
    from PySide6.QtWidgets import QApplication, QMainWindow
    from estructo_ui import teclas_globais as tg

    class Principal(QMainWindow):
        pass
    principal = Principal()
    qtbot.addWidget(principal)
    filtro = tg.FiltroEsc(principal)
    v = janela.vista
    m, _ = _texto(janela)
    v.editar_texto_marcacao(m)
    v.editor_texto_marcacao.setText("Outro")
    QApplication.instance().installEventFilter(filtro)
    try:
        qtbot.keyClick(v.editor_texto_marcacao, Qt.Key.Key_Escape)
    finally:
        QApplication.instance().removeEventFilter(filtro)
    assert not v.editando_texto_marcacao() and m.texto == "Conferir viga" and janela.isVisible()


def test_texto_vazio_ou_igual_nao_muda_nem_registra(janela, qtbot):
    v = janela.vista
    m, _ = _texto(janela)
    c = v.marcacoes()
    n_hist = len(c.historico)
    for novo in ("   ", "Conferir viga"):                     # apagar o texto todo não apaga a marcação (Delete apaga)
        v.editar_texto_marcacao(m)
        v.editor_texto_marcacao.setText(novo)
        qtbot.keyClick(v.editor_texto_marcacao, Qt.Key.Key_Return)
        assert m.texto == "Conferir viga" and len(c.historico) == n_hist


def test_clicar_fora_confirma(janela, qtbot):
    v = janela.vista
    m, _ = _texto(janela)
    v.editar_texto_marcacao(m)
    v.editor_texto_marcacao.setText("Ver furo")
    v.editor_texto_marcacao.editingFinished.emit()            # o que o Qt manda quando a caixa perde o foco
    assert m.texto == "Ver furo" and not v.editando_texto_marcacao()


def test_teclas_da_caixa_nao_disparam_atalhos_da_vista(janela, qtbot):
    v = janela.vista
    m, _ = _texto(janela)
    v.selecionar_marcacao(m)
    v.editar_texto_marcacao(m)
    ed = v.editor_texto_marcacao
    ed.setCursorPosition(0)
    qtbot.keyClick(ed, Qt.Key.Key_Delete)                     # Delete apaga a letra, não a marcação
    assert ed.text() == "onferir viga" and m in v.marcacoes().marcacoes


def test_camera_que_muda_confirma_o_texto_em_edicao(janela):
    v = janela.vista
    m, _ = _texto(janela)
    v.editar_texto_marcacao(m)
    v.editor_texto_marcacao.setText("Ver pilar")
    v._camera_mudou()                                         # órbita, zoom ou panorama: a caixa não acompanha
    assert m.texto == "Ver pilar" and not v.editor_texto_marcacao.isVisible()
