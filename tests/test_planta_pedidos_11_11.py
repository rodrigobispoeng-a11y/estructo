"""Pedidos de 11/11/2026 na planta: pilar que nasce branco opaco nos dois fundos e o centro do pilar como ponto cheio."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QGraphicsEllipseItem

from tests.test_cortes_edicao import _janela
from tests.test_vista_planta import _pav


def test_pilar_que_nasce_branco_opaco_e_centro_em_ponto(qtbot):
    janela, planta, ed, _tipo = _janela(qtbot)
    fund = _pav(ed, "Fundação")
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(fund.id))
    nascem = [f for f in planta.figuras if f.tipo == "Pilar" and f.camada == "ativo" and f.situacao == "nasce"]
    assert nascem
    for escuro in (False, True):
        planta.definir_fundo_escuro(escuro)
        for f in nascem:
            pincel = planta.itens[f.elemento_id][0].brush()
            assert pincel.style() == Qt.BrushStyle.SolidPattern and pincel.color() == QColor("#FFFFFF")
        pontos = [i for f in nascem for i in planta.itens[f.elemento_id] if isinstance(i, QGraphicsEllipseItem)]
        assert len(pontos) == len(nascem)
        for p in pontos:                                   # ponto cheio, sem o anel vazado de antes
            assert p.pen().style() == Qt.PenStyle.NoPen and p.brush().style() == Qt.BrushStyle.SolidPattern
            assert p.brush().color().lightness() < 100      # escuro sobre o branco, também no fundo escuro


def test_u_desfaz_o_ultimo_segmento_da_linha_e_o_clique_da_forma(qtbot):
    """Pedido de 11/11/2026: U durante um comando desfaz o último ponto (Linha: o último segmento)."""
    janela, planta, ed, _tipo = _janela(qtbot)
    janela.registro.executar("desenho.linha")
    assert planta.comando == "linha"
    for p in ((0.0, 0.0), (2.0, 0.0), (2.0, 3.0)):
        planta.ponto_escolhido(p)
    assert planta.linhas_temporarias == [((0.0, 0.0), (2.0, 0.0)), ((2.0, 0.0), (2.0, 3.0))]
    qtbot.keyClick(planta.canvas, Qt.Key.Key_U)
    assert planta.linhas_temporarias == [((0.0, 0.0), (2.0, 0.0))] and planta.base == (2.0, 0.0)
    assert len([i for i in planta.cena.items() if i.data(1) == "linha_temporaria"]) >= 1
    planta.ponto_escolhido((5.0, 0.0))                     # a cadeia segue do ponto que voltou
    assert planta.linhas_temporarias[-1] == ((2.0, 0.0), (5.0, 0.0))
    qtbot.keyClick(planta.canvas, Qt.Key.Key_U)
    qtbot.keyClick(planta.canvas, Qt.Key.Key_U)
    assert planta.linhas_temporarias == [] and planta.base == (0.0, 0.0)
    qtbot.keyClick(planta.canvas, Qt.Key.Key_U)
    assert planta.base is None and planta.comando == "linha"
    assert not planta.desfazer_ponto()                     # nada mais a desfazer
    # forma de três cliques: o U tira o último
    planta.cancelar()
    planta.iniciar_forma("arco")
    planta.ponto_escolhido((0.0, 0.0))
    planta.ponto_escolhido((1.0, 1.0))
    assert planta.desfazer_ponto() and planta.cliques_forma == [(0.0, 0.0)] and planta.base == (0.0, 0.0)


def test_enter_e_botao_direito_concluem_a_linha(qtbot):
    """Pedidos de 11/11/2026 (00h16 e 00h17): Enter ou botão direito concluem a Linha e a Polilinha, como a viga, e
    já voltam ao Selecionar; as linhas de construção ficam."""
    janela, planta, ed, _tipo = _janela(qtbot)
    janela.registro.executar("desenho.linha")
    planta.ponto_escolhido((0.0, 0.0))
    planta.ponto_escolhido((2.0, 0.0))
    qtbot.keyClick(planta.canvas, Qt.Key.Key_Return)
    assert planta.comando is None and planta.base is None and len(planta.linhas_temporarias) == 1
    janela.registro.executar("desenho.polilinha")
    planta.ponto_escolhido((5.0, 5.0))
    planta.ponto_escolhido((6.0, 5.0))
    assert planta.botao_direito(_pixel_qualquer(planta)) and planta.comando is None
    assert len(planta.linhas_temporarias) == 2


def _pixel_qualquer(planta):
    from PySide6.QtCore import QPointF
    return QPointF(10.0, 10.0)
