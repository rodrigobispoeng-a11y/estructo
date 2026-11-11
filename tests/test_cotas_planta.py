"""Cotas na planta (pedidos do Eng. Rodrigo, 11/11/2026 00h28 a 00h32): botão Cota linear com a lista das cotas,
lançamento por cliques, cota paramétrica que acompanha o pilar, cota contínua, estilo de cota e tamanhos na escala
da vista."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGraphicsSimpleTextItem

from tests.test_cortes_edicao import _janela


def _textos(planta, ident):
    return [i.text() for i in planta.itens_desenho.get(ident, []) if isinstance(i, QGraphicsSimpleTextItem)]


def _p1(ed):
    return next(p for p in ed.pilares if p.nome == "P1")


def test_botao_de_cotas_com_lista_suspensa(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    botao = janela.ribbon.botoes["desenho.cota_linear"]
    menu = botao.menu()
    assert menu is not None
    assert [a.data() for a in menu.actions()] == ["desenho.cota_linear", "desenho.cota_alinhada",
                                                   "desenho.cota_continua", "desenho.cota_angular",
                                                   "desenho.cota_arco", "desenho.cota_raio", "desenho.cota_diametro"]
    for ident in ("desenho.cota_alinhada", "desenho.cota_raio", "desenho.estilo_cota", "desenho.cota_parametrica"):
        assert janela.registro.implementado(ident)
    next(a for a in menu.actions() if a.data() == "desenho.cota_raio").trigger()
    assert planta.comando == "cota_raio"
    assert janela.nome_comando.text().startswith("Cota de raio") and "centro" in janela.dica_comando.text()


def test_cota_parametrica_acompanha_o_pilar_na_planta(qtbot):
    """Dois cantos de baixo do P1 (20/40 no centro (0;0): (−0,1;−0,2) e (0,1;−0,2)) e a linha abaixo: cota horizontal
    "20" amarrada ao pilar; b passa a 30 cm e o pilar anda 1 m: a cota mostra "30" e anda junto."""
    janela, planta, ed, tipo = _janela(qtbot)
    janela.alternar_cota_parametrica(True)
    n = len(tipo.desenhos)
    assert janela.registro.executar("desenho.cota_linear") is not False and planta.comando == "cota_linear"
    for q in ((-0.1, -0.2), (0.1, -0.2), (0.0, -0.8)):
        planta.ponto_escolhido(q)
    assert len(tipo.desenhos) == n + 1 and planta.comando is None        # concluída: volta ao Selecionar
    cota = tipo.desenhos[-1]
    assert cota.tipo == "Cota linear" and cota.orientacao == "horizontal" and cota.nome.startswith("CT")
    p1 = _p1(ed)
    assert all(a.startswith(p1.id + "|n4v") for a in cota.ancoras) and len(cota.ancoras) == 2
    assert _textos(planta, cota.id) == ["20"]
    for lance in p1.lances:
        lance.b = 0.30
    p1.x += 1.0
    planta.redesenhar()
    assert _textos(planta, cota.id) == ["30"]
    raiz = planta.itens_desenho[cota.id][0]
    assert raiz.data(5) == "cota" and raiz.path().boundingRect().center().x() == pytest.approx(1.0, abs=0.01)
    # pilar apagado: a cota fica nos pontos gravados, marcada como perdida
    ed.pilares.remove(p1)
    planta.redesenhar()
    raiz = planta.itens_desenho[cota.id][0]
    assert raiz.data(5) == "cota_perdida" and raiz.pen().style() == Qt.PenStyle.DashLine   # não só a cor
    assert _textos(planta, cota.id) == ["20 ?"]                  # nos pontos gravados na criação
    # desligada, a cota nova fica solta
    janela.alternar_cota_parametrica(False)
    janela.registro.executar("desenho.cota_linear")
    for q in ((4.4, 0.0), (4.6, 0.0), (4.5, -0.6)):
        planta.ponto_escolhido(q)
    assert tipo.desenhos[-1].ancoras == []
    janela.pilha_desfazer.undo()
    assert len(tipo.desenhos) == n + 1


def test_cota_continua_segue_na_mesma_linha_ate_o_enter(qtbot):
    """De (0;0) a (2;0) com a linha em y = −1; depois (4,5;0) e (7;0): três cotas 200, 250, 250 na mesma linha."""
    janela, planta, ed, tipo = _janela(qtbot)
    janela.alternar_cota_parametrica(False)
    n = len(tipo.desenhos)
    janela.registro.executar("desenho.cota_continua")
    for q in ((0.0, 0.0), (2.0, 0.0), (1.0, -1.0), (4.5, 0.0), (7.0, 0.0)):
        planta.ponto_escolhido(q)
    novas = tipo.desenhos[n:]
    assert [d.tipo for d in novas] == ["Cota linear"] * 3 and planta.comando == "cota_continua"
    assert [_textos(planta, d.id) for d in novas] == [["200"], ["250"], ["250"]]
    assert all(d.pontos[2] == pytest.approx((1.0, -1.0)) and d.orientacao == "horizontal" for d in novas)
    assert novas[1].pontos[0] == pytest.approx((2.0, 0.0))
    planta.canvas.setFocus()
    qtbot.keyClick(planta.canvas, Qt.Key.Key_Return)
    assert planta.comando is None


def test_outras_cotas_e_o_texto_na_escala_da_vista(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.alternar_cota_parametrica(False)
    janela.registro.executar("desenho.cota_raio")
    planta.ponto_escolhido((10.0, 10.0))
    planta.ponto_escolhido((10.3, 10.4))
    raio = tipo.desenhos[-1]
    assert raio.tipo == "Cota de raio" and _textos(planta, raio.id) == ["R50"]
    janela.registro.executar("desenho.cota_angular")
    for q in ((20.0, 0.0), (22.0, 0.0), (20.0, 2.0), (21.0, 1.0)):
        planta.ponto_escolhido(q)
    assert _textos(planta, tipo.desenhos[-1].id) == ["90°"]
    janela.registro.executar("desenho.cota_alinhada")
    for q in ((30.0, 0.0), (33.0, 4.0), (29.2, 0.6)):
        planta.ponto_escolhido(q)
    assert _textos(planta, tipo.desenhos[-1].id) == ["500"]
    # o texto acompanha a escala da vista: em 1:100 tem o dobro da altura no modelo que em 1:50
    planta.definir_escala(50)
    t50 = [i for i in planta.itens_desenho[raio.id] if isinstance(i, QGraphicsSimpleTextItem)][0]
    h50 = t50.sceneBoundingRect().height()
    planta.definir_escala(100)
    t100 = [i for i in planta.itens_desenho[raio.id] if isinstance(i, QGraphicsSimpleTextItem)][0]
    assert t100.sceneBoundingRect().height() == pytest.approx(2 * h50, rel=1e-3)


def test_janela_estilo_de_cota(qtbot):
    """Unidade em metro com duas casas e seta cheia: a cota de 20 cm passa a "0,20" e a planta ganha o preenchido da
    seta; o resto do estilo da planta (eixos) fica como estava; Ctrl+Z das configurações volta."""
    from estructo_ui.janelas.estilo_cota import JanelaEstiloCota
    janela, planta, ed, tipo = _janela(qtbot)
    janela.alternar_cota_parametrica(False)
    janela.registro.executar("desenho.cota_linear")
    for q in ((0.0, 5.0), (0.2, 5.0), (0.1, 5.6)):
        planta.ponto_escolhido(q)
    cota = tipo.desenhos[-1]
    assert _textos(planta, cota.id) == ["20"]
    janela.projeto.estilo_planta.eixo_texto_mm = 4.0
    dialogo = JanelaEstiloCota(janela.projeto.estilo_planta, janela)
    qtbot.addWidget(dialogo)
    assert not dialogo.barra.botao_aplicar.isEnabled()                 # nada alterado
    dialogo.campos["cota_unidade"].setCurrentIndex(dialogo.campos["cota_unidade"].findData("m"))
    dialogo.campos["cota_precisao"].setValue(2)
    dialogo.campos["cota_simbolo"].setCurrentText("Seta cheia")
    dialogo.campos["cota_texto_mm"].setValue(2.5)
    dialogo.definir_cor("cota_cor_texto", "#FF0000")
    assert dialogo.exemplo.text() == "4,50" and dialogo.barra.botao_aplicar.isEnabled()
    dialogo.amostra.grab()                                              # a amostra desenha sem erro
    novo = dialogo.estilo()
    assert novo.eixo_texto_mm == 4.0 and novo.cota_unidade == "m" and novo.cota_cor_texto == "#FF0000"
    janela.aplicar_estilo_planta(novo)
    assert _textos(planta, cota.id) == ["0,20"]
    itens = planta.itens_desenho[cota.id]
    assert any(i.data(5) == "cheio" for i in itens)                    # seta cheia
    texto = [i for i in itens if isinstance(i, QGraphicsSimpleTextItem)][0]
    assert texto.brush().color().name().upper() == "#FF0000"
    janela.pilha_configuracoes.undo()
    assert _textos(planta, cota.id) == ["20"]


def test_cota_no_painel_de_propriedades(qtbot):
    """Cada tipo de cota tem a descrição no painel; a direção da linear troca pelo painel e a cota redesenha."""
    from estructo.desenho.cotas import TIPOS_COTA
    from estructo_ui.janelas import elementos as jel
    assert set(TIPOS_COTA) <= set(jel.DESCRICOES_DESENHO)
    janela, planta, ed, tipo = _janela(qtbot)
    janela.alternar_cota_parametrica(False)
    janela.registro.executar("desenho.cota_linear")
    for q in ((0.0, 5.0), (0.3, 5.4), (0.15, 6.0)):
        planta.ponto_escolhido(q)
    cota = tipo.desenhos[-1]
    assert cota.orientacao == "horizontal" and _textos(planta, cota.id) == ["30"]
    janela._selecionar_do_3d(frozenset({cota.id}))
    assert janela.inspector.findChildren(object)                     # o painel montou os campos da cota
    adaptador = jel.AtributosDesenho(cota, tipo)
    assert adaptador.get("orientacao") == "horizontal"
