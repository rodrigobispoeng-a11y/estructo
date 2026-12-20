"""Pedidos do Eng. Rodrigo de 10/11/2026 04h59 a 05h01: caixa de nota com margem, letra e borda; título da planta com a
escala dinâmica; nuvem de revisão; texto com chamada; tag com chamada. Oráculos à mão nos comentários (mm de papel ×
escala = metros no modelo: 1 mm a 1:50 = 0,05 m)."""
from __future__ import annotations

import math

import pytest
from PySide6.QtGui import QColor
from PySide6.QtCore import QPointF, Qt
from PySide6.QtWidgets import QGraphicsSimpleTextItem, QGraphicsTextItem

from estructo.modelo import DesenhoPlanta
from estructo.modelo import comandos as cm
from estructo.modelo.elementos import validar_desenho
from estructo_ui.planta.vista import VistaPlanta
from estructo_ui.tema import CORES
from tests.test_cortes_edicao import _janela


def _textos(planta, d):
    return [i for i in planta.itens_desenho[d.id] if isinstance(i, QGraphicsSimpleTextItem)]


def _fechar(janela):
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_titulo_da_planta_tem_8_e_4_mm_e_a_escala_acompanha_a_vista(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    vistos = []
    # G.18 (05/12/2026): o texto padrão tem o campo {PAVIMENTO}, resolvido em cada planta, e vai a todas as plantas
    janela.perguntar_titulo = lambda titulo, atual="", em_todos=True: vistos.append(atual) or (atual, em_todos)
    planta.definir_escala(50)
    janela.registro.executar("desenho.titulo_planta")
    planta.ponto_escolhido((1.0, -2.0))
    titulo = tipo.desenhos[-1]
    assert vistos == ["PLANTA DE FÔRMAS DO PAVIMENTO {PAVIMENTO}"]
    assert (titulo.tipo, titulo.nome, titulo.altura_texto) == ("Título", "TP1", 8.0)
    assert titulo.grupo_titulo and all(any(d.grupo_titulo == titulo.grupo_titulo for d in p.desenhos)
                                       for p in ed.pavimentos)
    linha1, linha2 = _textos(planta, titulo)
    assert linha1.text() == f"PLANTA DE FÔRMAS DO PAVIMENTO {tipo.nome.upper()}" and linha2.text() == "ESCALA 1/50"
    # mesma fonte: a razão das alturas é 8 / 4 = 2; o título fica acima do ponto e a escala abaixo
    r1, r2 = linha1.sceneBoundingRect(), linha2.sceneBoundingRect()
    assert r1.height() / r2.height() == pytest.approx(2.0, rel=1e-6)
    # (no modelo o y cresce para cima: top() do retângulo é o menor y, o pé da caixa do texto)
    assert r1.top() == pytest.approx(-2.0, abs=1e-9) and r2.bottom() < -2.0
    # a escala muda com a vista
    planta.definir_escala(100)
    assert _textos(planta, titulo)[1].text() == "ESCALA 1/100"
    _fechar(janela)


def test_margem_letra_e_borda_da_nota(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    planta.definir_escala(50)
    janela.perguntar_texto = lambda titulo, atual="": "Conferir"
    janela.registro.executar("desenho.nota")
    planta.ponto_escolhido((2.0, 6.0))
    nota = tipo.desenhos[-1]

    def medidas():
        itens = planta.itens_desenho[nota.id]
        fundo = next(i for i in itens if i.data(1) == "fundo_nota")
        texto = next(i for i in itens if isinstance(i, QGraphicsTextItem))
        caixa = fundo.mapToScene(fundo.rect()).boundingRect()
        return caixa, texto.mapToScene(texto.boundingRect()).boundingRect(), fundo, texto

    janela._executar_dominio(cm.alterar(ed, nota.id, **{"margem": 0.0}))
    caixa, texto, _f, _t = medidas()
    assert caixa.width() == pytest.approx(texto.width(), abs=1e-9)          # margem zero: a caixa encosta no texto
    janela._executar_dominio(cm.alterar(ed, nota.id, **{"margem": 3.0}))
    caixa, texto, _f, _t = medidas()
    # 3 mm a 1:50 = 0,15 m de cada lado → 0,30 m a mais na largura e na altura
    assert caixa.width() - texto.width() == pytest.approx(0.30, abs=1e-9)
    assert caixa.height() - texto.height() == pytest.approx(0.30, abs=1e-9)
    janela._executar_dominio(cm.alterar(ed, nota.id, fonte="Times New Roman", negrito=True, italico=True,
                                                        borda="Tracejada", espessura_borda=0.5))
    _c, _t2, fundo, texto = medidas()
    assert texto.font().family() == "Times New Roman" and texto.font().bold() and texto.font().italic()
    assert fundo.pen().style() == Qt.PenStyle.CustomDashLine and not fundo.pen().isCosmetic()
    # 0,5 mm a 1:50 = 0,025 m no modelo (a caneta está no sistema do texto: vezes o fator de escala dele)
    assert fundo.pen().widthF() * texto.transform().m11() == pytest.approx(0.025, rel=1e-6)
    janela._executar_dominio(cm.alterar(ed, nota.id, **{"borda": "Sem borda"}))
    assert medidas()[2].pen().style() == Qt.PenStyle.NoPen
    _fechar(janela)


def test_nuvem_de_revisao_com_arcos_para_dentro_e_numero_vermelho(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    planta.definir_escala(50)
    janela.perguntar_revisao = lambda: "3"
    janela.registro.executar("desenho.nuvem")
    planta.ponto_escolhido((4.0, 2.0))
    planta.ponto_escolhido((0.0, 0.0))
    nuvem = tipo.desenhos[-1]
    assert (nuvem.tipo, nuvem.nome, nuvem.texto) == ("Nuvem", "R1", "3")
    raiz = planta.itens_desenho[nuvem.id][0]
    # formato do BricsCAD (Eng. Rodrigo, 20/12/2026): arco de 6 mm a 1:50 = 0,30 m; lado de 2 m → round(6,67) = 7
    # arcos de c = 2/7 m. Bulge 0,5: flecha c/4 PARA DENTRO; caligrafia 0,06·c no começo e 0,01·c no fim, então nada
    # passa do retângulo mais que meia largura inicial (0,03·c) nas pontas
    c = 2 / 7
    caixa = raiz.path().boundingRect()
    assert -0.03 * c - 1e-6 <= caixa.left() <= 1e-6 and 4 - 1e-6 <= caixa.right() <= 4 + 0.03 * c + 1e-6
    caminho = raiz.path()
    assert caminho.contains(QPointF(c / 4, c / 2))            # o fundo do 1º arco do lado esquerdo
    assert not caminho.contains(QPointF(-c / 4, c / 2))       # nada para fora (o formato antigo)
    assert raiz.brush().color() == raiz.pen().color()         # a caligrafia é o contorno preenchido
    numero, = _textos(planta, nuvem)
    assert numero.text() == "3" and numero.brush().color() == QColor(CORES.vermelho)
    centro = numero.sceneBoundingRect().center()
    assert (centro.x(), centro.y()) == pytest.approx((2.0, 1.0), abs=1e-6)
    janela._selecionar_do_3d(frozenset({nuvem.id}))
    assert numero.brush().color() == QColor(CORES.selecao_vista)
    janela._selecionar_do_3d(frozenset())
    assert numero.brush().color() == QColor(CORES.vermelho)
    _fechar(janela)


@pytest.mark.parametrize("ponta", ["Seta cheia", "Seta vazada", "Círculo", "Ponto"])
def test_texto_com_chamada_nas_quatro_pontas(qtbot, ponta):
    janela, planta, ed, tipo = _janela(qtbot)
    planta.definir_escala(50)
    janela.perguntar_chamada = lambda t: ("Viga invertida\nver corte", ponta, "Círculo")
    janela.registro.executar("desenho.chamada")
    planta.ponto_escolhido((1.0, 1.0))
    planta.ponto_escolhido((3.0, 2.0))
    d = tipo.desenhos[-1]
    assert (d.tipo, d.nome, d.terminacao) == ("Chamada", "TC1", ponta)
    texto, = _textos(planta, d)
    assert texto.text() == "Viga invertida\nver corte"
    # patamar 2 mm + folga 1 mm = 3 mm = 0,15 m à direita do ponto; texto centrado na altura do ponto
    r = texto.sceneBoundingRect()
    assert r.left() == pytest.approx(3.15, abs=1e-9) and r.center().y() == pytest.approx(2.0, abs=1e-9)
    cheios = [i for i in planta.itens_desenho[d.id] if i.data(5) == "cheio"]
    assert bool(cheios) == (ponta in ("Seta cheia", "Ponto"))
    raiz = planta.itens_desenho[d.id][0]
    if ponta == "Círculo":
        # círculo de 1 mm de raio (0,05 m) em volta da ponta
        assert raiz.path().boundingRect().left() == pytest.approx(1.0 - 0.05, abs=1e-6)
    _fechar(janela)


@pytest.mark.parametrize("forma", ["Círculo", "Slot", "Retangular"])
def test_tag_com_chamada_nas_tres_formas(qtbot, forma):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.perguntar_chamada = lambda t: ("V12", "Ponto", forma)
    janela.registro.executar("desenho.tag")
    planta.ponto_escolhido((0.0, 0.0))
    planta.ponto_escolhido((3.0, 3.0))
    d = tipo.desenhos[-1]
    assert (d.tipo, d.nome, d.forma_tag) == ("Tag", "TG1", forma)
    texto, = _textos(planta, d)
    assert texto.sceneBoundingRect().center().x() == pytest.approx(3.0, abs=1e-9)
    figura = next(i for i in planta.itens_desenho[d.id] if i.data(5) == "forma_tag")
    assert figura.path().boundingRect().contains(texto.sceneBoundingRect())   # a forma envolve o texto
    janela._executar_dominio(cm.alterar(ed, d.id, borda="Tracejada"))
    figura = next(i for i in planta.itens_desenho[d.id] if i.data(5) == "forma_tag")
    assert figura.pen().style() == Qt.PenStyle.CustomDashLine
    _fechar(janela)


def test_borda_da_forma_da_tag():
    # retângulo de meias medidas 1 × 0,5: na horizontal a borda está em x = 1
    _c = __import__("PySide6.QtGui", fromlist=["QPainterPath"]).QPainterPath()
    ret = VistaPlanta._forma_tag(_c, (0.0, 0.0), 1.0, 0.5, "Retangular")
    assert VistaPlanta._borda_da_forma(ret, (0.0, 0.0), (3.0, 0.0)) == pytest.approx((1.0, 0.0), abs=1e-9)
    # slot de meio comprimento 1 e raio 0,5: ponta em x = 1,5; em cima, y = 0,5; a 45° saindo do centro do
    # semicírculo da direita (1; 0): (1 + 0,5/√2; 0,5/√2)
    slot = VistaPlanta._forma_tag(_c, (0.0, 0.0), 1.0, 0.5, "Slot")
    assert VistaPlanta._borda_da_forma(slot, (0.0, 0.0), (3.0, 0.0)) == pytest.approx((1.5, 0.0), abs=1e-9)
    assert VistaPlanta._borda_da_forma(slot, (0.0, 0.0), (0.0, 3.0)) == pytest.approx((0.0, 0.5), abs=1e-9)
    assert VistaPlanta._borda_da_forma(slot, (1.0, 0.0), (3.0, 2.0)) == pytest.approx(
        (1 + 0.5 / math.sqrt(2), 0.5 / math.sqrt(2)), abs=1e-9)
    # círculo (texto quase quadrado): raio = a maior meia medida
    circ = VistaPlanta._forma_tag(_c, (0.0, 0.0), 1.0, 0.9, "Círculo")
    assert VistaPlanta._borda_da_forma(circ, (0.0, 0.0), (0.0, 5.0)) == pytest.approx((0.0, 1.0), abs=1e-9)


def test_grips_nos_dois_pontos_da_chamada_tag_e_nuvem(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.perguntar_chamada = lambda t: ("A", "Seta cheia", "Slot")
    janela.registro.executar("desenho.tag")
    planta.ponto_escolhido((0.0, 0.0))
    planta.ponto_escolhido((2.0, 1.0))
    tag = tipo.desenhos[-1]
    planta.ativar_selecionar()
    janela._selecionar_do_3d(frozenset({tag.id}))
    assert planta.vertices_do_grip() == (tag.id, [(0.0, 0.0), (2.0, 1.0)])
    dif = cm.mover_vertice(ed, tag.id, 0, (1.0, -1.0), tipo.id)
    assert dif.alterados[0].depois.pontos == [(1.0, -1.0), (2.0, 1.0)]
    with pytest.raises(cm.ComandoRecusado):
        cm.mover_vertice(ed, tag.id, 0, (2.0, 1.0), tipo.id)
    _fechar(janela)


def test_validacao_dos_campos_novos():
    base = dict(pontos=[(0.0, 0.0), (1.0, 1.0)])
    assert not validar_desenho(DesenhoPlanta("Tag", "TG1", texto="A", **base), "d")
    erros = lambda d: {p.caminho.split(".")[-1] for p in validar_desenho(d, "d")}     # noqa: E731
    assert "margem" in erros(DesenhoPlanta("Nota", "N", pontos=[(0.0, 0.0)], margem=-1.0))
    assert "borda" in erros(DesenhoPlanta("Nota", "N", pontos=[(0.0, 0.0)], borda="Ondulada"))
    assert "forma_tag" in erros(DesenhoPlanta("Tag", "T", texto="A", forma_tag="Estrela", **base))
    assert "terminacao" in erros(DesenhoPlanta("Chamada", "C", texto="A", terminacao="Flecha", **base))
    assert erros(DesenhoPlanta("Nuvem", "R", pontos=[(1.0, 1.0), (1.0, 1.0)]))
