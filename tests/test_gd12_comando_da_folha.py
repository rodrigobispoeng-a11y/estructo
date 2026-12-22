"""GD.12 (14/12/2026): o comando na folha sem contas repetidas nem pintura a mais.

- `folha.memoria(chave)`: o guardado do modelo passa de uma operação a outra com a mesma chave; uma diferença que
  mexe em mais que vistas o apaga, com ou sem memória aberta (o desfazer chega por fora dela).
- O pincel com padrão do ezdxf vai só ao pintor: pintar não marca o item como alterado (a folha não se pinta duas vezes).
"""
from __future__ import annotations

import pytest

from estructo.desenho import folha as fl


def _contador():
    chamadas = []

    def conta():
        chamadas.append(1)
        return (0.0, 0.0, 1.0, 1.0)
    return chamadas, conta


class _Doc:
    def __init__(self):
        self.objetos, self.niveis, self.escala = [], [], 50


def test_guardado_do_modelo_passa_de_uma_operacao_a_outra_com_a_mesma_chave():
    doc = _Doc()
    chamadas, conta = _contador()
    with fl.memoria(("p", 1)):
        fl._do_documento("ocupada", doc, None, conta)
    with fl.memoria(("p", 1)):
        fl._do_documento("ocupada", doc, None, conta)
    assert len(chamadas) == 1
    with fl.memoria(("p", 2)):              # outra revisão do projeto: conta de novo
        fl._do_documento("ocupada", doc, None, conta)
    assert len(chamadas) == 2
    with fl.memoria():                      # sem chave: a memória só da operação
        fl._do_documento("ocupada", doc, None, conta)
    assert len(chamadas) == 3


def test_diferenca_so_de_vistas_mantem_e_as_outras_apagam_mesmo_fora_da_memoria():
    doc = _Doc()
    chamadas, conta = _contador()
    with fl.memoria(("q", 1)):
        fl._do_documento("ocupada", doc, None, conta)
    fl.esquecer({"VistaFolha"})
    with fl.memoria(("q", 1)):
        fl._do_documento("ocupada", doc, None, conta)
    assert len(chamadas) == 1
    fl.esquecer({"DocumentoDesenho"})       # o desfazer de um documento, sem memória aberta
    with fl.memoria(("q", 1)):
        fl._do_documento("ocupada", doc, None, conta)
    assert len(chamadas) == 2


def test_documento_com_lista_nova_conta_de_novo():
    doc = _Doc()
    chamadas, conta = _contador()
    with fl.memoria(("r", 1)):
        fl._do_documento("ocupada", doc, None, conta)
        doc.objetos = []                    # `comandos._copiar_campos` põe listas novas
        fl._do_documento("ocupada", doc, None, conta)
    assert len(chamadas) == 2


def test_pintar_hachura_nao_altera_o_item():
    pytest.importorskip("PySide6")
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QBrush, QImage, QPainter, QPainterPath, QTransform
    from PySide6.QtWidgets import QApplication, QGraphicsScene, QStyleOptionGraphicsItem
    QApplication.instance() or QApplication([])
    from ezdxf.addons.drawing import pyqt as eq

    from estructo_ui.folha import desenho_vista as dv
    dv._pincel_sem_atualizar()
    caminho = QPainterPath()
    caminho.addRect(0, 0, 50, 50)
    item = eq._CosmeticPath(caminho)
    item.setBrush(QBrush(Qt.BrushStyle.BDiagPattern))
    cena = QGraphicsScene()
    cena.addItem(item)
    QApplication.processEvents()            # o `changed` de pôr o item na cena
    mudou = []
    cena.changed.connect(lambda r: mudou.append(r))
    antes = QBrush(item.brush())
    img = QImage(100, 100, QImage.Format.Format_RGB32)
    pintor = QPainter(img)
    pintor.setTransform(QTransform().scale(2, 2))
    item.paint(pintor, QStyleOptionGraphicsItem())
    pintor.end()
    assert item.brush() == antes            # o pincel do item fica como estava (antes o ezdxf o regravava)
    QApplication.processEvents()
    assert not mudou
