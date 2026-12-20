"""JA.16 (20/12/2026): a vista 3D do bloco escondida (o visualizador recém-criado no Calcular) não desenha o quadro na
hora; o 1º paintEvent do QVTKRenderWindowInteractor desenha a mesma cena. À mostra, desenha como antes."""
from estructo_ui.blocos.vista3d_bloco import Vista3DBloco


class _Janela:
    def __init__(self):
        self.quadros = 0

    def Render(self):                    # noqa: N802 (VTK)
        self.quadros += 1


class _Interator:
    def __init__(self, visivel):
        self.visivel = visivel

    def isVisible(self):                 # noqa: N802 (Qt)
        return self.visivel


def _vista(qtbot, visivel):
    v = Vista3DBloco()
    qtbot.addWidget(v)
    v.janela, v.interator = _Janela(), _Interator(visivel)
    return v


def test_escondida_nao_desenha(qtbot):
    v = _vista(qtbot, False)
    v.desenhar()
    assert v.janela.quadros == 0


def test_a_mostra_desenha(qtbot):
    v = _vista(qtbot, True)
    v.desenhar()
    assert v.janela.quadros == 1


def test_sem_opengl_desenha_fora_da_tela(qtbot):
    v = _vista(qtbot, False)
    v.interator = None                  # plataforma sem OpenGL: janela fora da tela, sem paintEvent
    v.desenhar()
    assert v.janela.quadros == 1
