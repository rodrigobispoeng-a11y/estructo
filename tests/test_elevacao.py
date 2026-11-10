"""J.5 (MOD-05): planta, elevação e 3D lado a lado, atualizados em tempo real. A elevação é a cena 3D do edifício
inteiro numa vista ortogonal (frente, direita, trás ou esquerda), com o modelo de fôrmas."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox

from estructo.modelo import Viga
from estructo.modelo import comandos as cm
from tests.test_cortes_edicao import _janela


def _editor(janela):
    return janela.abas_centrais.currentWidget()


def test_tres_janelas_e_elevacao_ortogonal_de_frente(qtbot):
    from estructo.vistas import janelas_do_arranjo
    assert janelas_do_arranjo("Planta, 3D e elevação") == ("Planta", "3D", "Elevação")
    janela, planta, ed, tipo = _janela(qtbot)
    janela.definir_arranjo("Planta, 3D e elevação")
    editor = _editor(janela)
    assert list(editor.janelas) == ["Planta", "3D", "Elevação"]
    elevacao = editor.vistas3d["Elevação"]
    assert elevacao.cena.modo == "edificio"
    cam = elevacao.renderer.camera()
    # de frente: a câmera fica do lado −Y do alvo, com Z para cima, em projeção ortogonal
    assert cam.ortogonal and cam.posicao[1] < cam.alvo[1] and cam.cima == (0.0, 0.0, 1.0)
    assert editor.vistas3d["3D"].cena.modo == "vizinhos"            # o 3D continua como antes
    # o lado da elevação: direita (câmera em +X)
    lado = editor.findChild(QComboBox, "ladoElevacao")
    lado.setCurrentIndex(lado.findData("direita"))
    cam = elevacao.renderer.camera()
    assert cam.posicao[0] > cam.alvo[0] and editor.lado_elevacao == "direita"
    for v in editor.vistas3d.values():
        v.fechar()


def test_elevacao_acompanha_o_comando_e_o_desfazer(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.definir_arranjo("Planta e elevação")
    editor = _editor(janela)
    elevacao = editor.vistas3d["Elevação"]
    planta = editor.plantas["Planta"]
    viga = Viga("V99", pontos=[(1.0, 2.0), (3.0, 2.0)], b=0.15, h=0.5)     # solta: erro grave C-04, mas lançada
    assert janela._executar_dominio(cm.criar(ed, viga, tipo.id))
    assert viga.id in {p.elemento_id for p in elevacao.cena.visiveis()}
    janela.pilha_desfazer.undo()
    assert viga.id not in {p.elemento_id for p in elevacao.cena.visiveis()}
    assert planta is editor.plantas["Planta"]
    elevacao.fechar()
