"""Bug relatado pelo Eng. Rodrigo (16/11/2026, 0.1.807): no edifício-modelo, clicar num detalhe da pasta Fundações faz
a janela «andar» para a direita sem parar e a seleção demora. Causa: a prévia do detalhe é desenhada do tamanho livre
do corpo da vista; o QLabel da figura pedia esse tamanho como mínimo, o corpo crescia alguns pixels, o resizeEvent
redesenhava a prévia maior e a janela crescia de novo (laço de redimensionar e redesenhar)."""
from PySide6.QtGui import QPixmap

from estructo_ui.navegador import Alvo, VistaPrincipal


def test_previa_do_detalhe_nao_empurra_a_janela(qtbot):
    vista = VistaPrincipal()
    qtbot.addWidget(vista)
    pedidos = []

    def previa(_alvo, largura, altura, _escuro):
        pedidos.append((largura, altura))
        return QPixmap(largura, altura)

    vista.previa_de = previa
    vista.resize(900, 600)
    vista.show()
    qtbot.waitExposed(vista)
    alvo = Alvo("B2", "Fundações", "Editor de armaduras", 5, "detalhe", ref="doc-b2")
    vista.mostrar(alvo)
    tamanho = vista.size()
    qtbot.wait(800)                                   # mais de 6 ciclos do relógio de 120 ms da prévia
    assert vista.size() == tamanho
    assert vista.minimumSizeHint().width() < 900 and vista.minimumSizeHint().height() < 600
    assert len(pedidos) <= 2                          # sem redesenho em laço (o atraso da seleção)


def _doc_com_linha():
    from estructo.desenho import detalhes_tipicos as dt
    from estructo.desenho import documento as dd
    doc = dd.DocumentoDesenho(niveis=[dd.NivelDesenho(7, "Contorno")])
    doc.objetos.append(dd.ObjetoDesenho(7, dt.Primitiva("Linha", [(0.0, 0.0), (5.0, 0.0)])))
    doc.objetos.append(dd.ObjetoDesenho(7, dt.Primitiva("Linha", [(0.0, 0.0), (0.0, 2.0)])))
    return doc


def test_editor_de_desenho_tem_fundo_preto_e_cores_do_cad(qtbot):
    """Pedido de 16/11/2026: na tela dos editores, fundo preto e a cor ACI do nível sem inverter (7 → branco); nas
    fôrmas (Ctrl+P), o fundo continua branco."""
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    vista = VistaDocumento(_doc_com_linha())
    qtbot.addWidget(vista)
    assert vista.fundo_pintado().name() == "#000000"
    assert vista.fundo_e_escuro()
    linha = vista.doc.objetos[0]
    assert vista._aci_na_tela(linha) == 7                    # o contorno: branco no preto (cores_tela)
    assert vista.itens[linha.id].pen().color().name() == "#ffffff"

def test_previa_do_detalhe_em_fundo_preto_com_traco_visivel(qtbot):
    """A prévia sai em fundo preto (o canto) e o traço (cor 7) sai claro, também no tema escuro."""
    from estructo_ui.folha.desenho_vista import previa_do_documento
    from estructo_ui.tema import definir_tema, tema_atual
    antes = tema_atual()
    try:
        definir_tema("escuro")
        imagem = previa_do_documento(_doc_com_linha(), 200, 100).toImage()
    finally:
        definir_tema(antes)
    assert imagem.pixelColor(2, 2).name() == "#000000"
    brilho = [imagem.pixelColor(x, y).value() for x in range(imagem.width()) for y in range(imagem.height())]
    assert max(brilho) >= 80                              # o traço (cor da camada) aparece no preto; antes, 0 (preto)

