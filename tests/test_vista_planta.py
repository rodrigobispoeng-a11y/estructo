"""J.1: planta de lançamento em `QGraphicsView` (fora da tela), no edifício de exemplo.

Oráculos manuais:
- Zoom com fator 2 no pixel (100; 80): o ponto do modelo sob esse pixel continua nele (tolerância de 1 px, o
  centerOn do Qt anda em pixels inteiros) e a escala dobra.
- Arrastar 120 px para a direita e 60 px para baixo: o centro anda −120/escala em x e +60/escala em y (y para cima).
- Medir de (0; 0) com 3 digitado e o cursor para +x: o segundo ponto é (3; 0) e a medida 3,00 m.
- Fundação (só pilares): P1 em (0; 0), 20×40 → face direita em x = 0,10; 3 px à direita dela ainda é P1 (raio de
  5 px), 9 px já é o vazio.
"""
import math

import pytest
from PySide6.QtCore import QPointF, Qt

from estructo_ui.planta import VistaPlanta
from estructo_ui.tema import CORES
from tools.exemplo_3d import edificio_exemplo


def _pav(ed, nome):
    return next(p for p in ed.pavimentos if p.nome == nome)


def _el(ed, nome, pav=None):
    if nome.startswith("P"):
        return next(p for p in ed.pilares if p.nome == nome)
    return next(v for v in _pav(ed, pav).vigas if v.nome == nome)


@pytest.fixture
def planta(qtbot):
    v = VistaPlanta()
    qtbot.addWidget(v)
    v.resize(900, 650)
    v.show()
    qtbot.waitExposed(v)
    ed = edificio_exemplo()
    v.carregar(ed, _pav(ed, "Tipo").id)
    return v, ed


def _pixel(v, x, y) -> QPointF:
    return QPointF(v.canvas.mapFromScene(x, y))


def _modelo(v, p: QPointF):
    return v._modelo_no_pixel(p.x(), p.y())


def test_desenha_o_ativo_e_os_vizinhos(planta):
    v, ed = planta
    ativos = [f for f in v.figuras if f.camada == "ativo"]
    assert set(v.itens) == {f.elemento_id for f in ativos}
    vizinhos = [i for i in v.cena.items() if i.data(1) == "abaixo"]
    assert len(vizinhos) == 14
    v.definir_vizinhos("Nenhum")
    assert not [i for i in v.cena.items() if i.data(1) == "abaixo"] and v.combo_vizinhos.currentText() == "Nenhum"
    v.combo_vizinhos.setCurrentText("Abaixo e acima")
    assert {i.data(1) for i in v.cena.items() if i.data(1) in ("abaixo", "acima")} == {"abaixo", "acima"}
    # desnível no círculo: sacada rebaixada 5 cm → "-5"
    assert [i.text() for i in v.cena.items() if i.data(1) == "desnivel"] == ["-5"]
    # nível das lajes em relação ao +0,00 (Tipo na cota 3,00; sacada rebaixada 5 cm)
    assert {i.text() for i in v.cena.items() if i.data(1) == "nivel"} == {"+3,00 m", "+2,95 m"}
    # rótulos: viga vertical gira 90° na tela
    v4 = next(i for i in v.cena.items() if i.data(1) == "rotulo" and i.text() == "V4")
    assert abs(v4.data(3)) == pytest.approx(90.0) and v4.transform().m11() == pytest.approx(0.0, abs=1e-12) and abs(v4.transform().m12()) > 0


def test_enquadrar_zoom_no_cursor_e_arrasto(planta):
    v, ed = planta
    xmin, ymin, xmax, ymax = -0.10, -0.20, 14.10, 12.075
    vp = v.canvas.viewport().rect()
    for x, y in ((xmin, ymin), (xmax, ymax)):
        p = _pixel(v, x, y)
        assert 0 <= p.x() <= vp.width() and 0 <= p.y() <= vp.height()
    escala = v.escala()
    pos = QPointF(100, 80)
    antes = _modelo(v, pos)
    v.zoom_em(pos, 2.0)
    assert v.escala() == pytest.approx(2 * escala)
    depois = _pixel(v, *antes)
    assert math.dist((depois.x(), depois.y()), (100, 80)) <= 1.5
    cx, cy = v._centro()
    v.arrastar(120, 60)
    nx, ny = v._centro()
    assert nx == pytest.approx(cx - 120 / v.escala(), abs=1.5 / v.escala())
    assert ny == pytest.approx(cy + 60 / v.escala(), abs=1.5 / v.escala())
    v.zoom_em(pos, 1e9)
    assert v.escala() == pytest.approx(20000.0)        # limite do zoom
    v.enquadrar()
    p = _pixel(v, 7.0, 6.0)
    assert 0 <= p.x() <= vp.width() and 0 <= p.y() <= vp.height()


def test_grade_adapta_ao_zoom(planta):
    v, _ = planta
    passo = v.passo_da_grade()
    assert passo * v.escala() >= 24
    v.zoom_em(QPointF(10, 10), 10.0)
    assert v.passo_da_grade() < passo and v.passo_da_grade() * v.escala() >= 24
    v.botao_grade.setChecked(False)
    assert not v.grade_ligada
    v.canvas.viewport().grab()                           # desenha sem a grade, sem erro


def test_clique_escolhe_e_vizinho_nao_pega(planta, qtbot):
    v, ed = planta
    p6 = _el(ed, "P6")
    with qtbot.waitSignal(v.elementoClicado) as sinal:      # a seleção se resolve ao soltar (sem arrasto: clique)
        v.clique(_pixel(v, 4.5, 5.0))
        v.soltar_caixa(_pixel(v, 4.5, 5.0))
    assert sinal.args == [p6.id, False]
    # dentro da laje com furo, longe de vigas e pilares: nada (13/12/2026, como no TQS V26: a laje só pelo título)
    laje = next(lj for lj in _pav(ed, "Tipo").lajes if lj.furos)
    assert v.elemento_em(_pixel(v, 5.5, 4.0)) == ""
    titulo = v.rotulos[laje.id].sceneBoundingRect().center()
    assert v.elemento_em(v.canvas.mapFromScene(titulo)) == laje.id
    # no furo da laje (6,5–7,5 × 2,0–3,2) não há laje; fora do título da L6 que fica no furo (o título escolhe o
    # elemento desde 10/11/2026)
    assert v.elemento_em(_pixel(v, 6.65, 3.0)) == ""      # acima e à esquerda do título e da marca de nível
    # fundação: só pilares; o térreo de cima esmaecido não pega o clique
    v.definir_pavimento(_pav(ed, "Fundação").id)
    v.definir_vizinhos("Acima")
    assert v.elemento_em(_pixel(v, 2.25, 5.0)) == ""                     # viga do térreo, esmaecida
    face = _pixel(v, 0.10, 0.0)
    p1 = _el(ed, "P1")
    assert v.elemento_em(QPointF(face.x() + 3, face.y())) == p1.id
    assert v.elemento_em(QPointF(face.x() + 9, face.y())) == ""
    with qtbot.waitSignal(v.elementoClicado) as sinal:
        v.clique(QPointF(face.x() + 3, face.y()), aditivo=True)
        v.soltar_caixa(QPointF(face.x() + 3, face.y()))
    assert sinal.args == [p1.id, True]


def test_selecao_destacada(planta):
    v, ed = planta
    v1 = _el(ed, "V1", "Tipo")
    assert v.selecionar({v1.id, "outro"}) == {v1.id, "outro"}
    caneta = v.itens[v1.id][0].pen()
    assert caneta.color().name().lower() == CORES.selecao_vista.lower() and caneta.widthF() > 2
    v.selecionar(set())
    assert v.itens[v1.id][0].pen().color().name().lower() != CORES.selecao_vista.lower()
    v.definir_pavimento(_pav(ed, "Cobertura").id)
    apoios = [i for i in v.cena.items() if i.data(1) == "apoio"]
    # V20 apoiada na V4 e na V7; D-991: no X sem escolha, V5 e V6 (15/40) apoiadas na V20 (15/60), a mais alta
    assert sorted(i.data(2) for i in apoios).count("viga") == 4
    giros = sorted(round(abs(i.childItems()[0].rotation())) % 180 for i in apoios if i.data(2) == "viga")
    assert giros == [0, 0, 90, 90]                                        # ao longo da viga apoiada
    morre = v.itens[_el(ed, "P1").id][0]                # legenda do TQS: morre = cinza cheio
    assert morre.brush().style() == Qt.BrushStyle.SolidPattern and not morre.childItems()
    continua = v.itens[_el(ed, "P6").id][0]             # continua com variação de seção: a de baixo em cinza atrás
    abaixo = [c for c in continua.childItems() if c.data(1) == "secao_abaixo"]
    assert len(abaixo) == 1 and abaixo[0].brush().style() == Qt.BrushStyle.SolidPattern
    assert {"30/60", "25/50 (sup)"} <= {i.text() for i in v.cena.items() if i.data(1) == "rotulo"}
    assert v.elemento_em(_pixel(v, 4.5, 4.72)) == _el(ed, "P6").id        # na parte que só a seção de baixo tem
    v.definir_pavimento(_pav(ed, "Tipo").id)
    continua = v.itens[_el(ed, "P6").id][0]             # continua = hachura sobre o fundo opaco (seção sólida, 09/11)
    assert continua.brush().style() == Qt.BrushStyle.SolidPattern and continua.childItems()
    v.definir_pavimento(_pav(ed, "Fundação").id)
    nasce = v.itens[_el(ed, "P1").id][0]                # nasce = vazio, com os traços nos cantos
    assert nasce.brush().style() == Qt.BrushStyle.SolidPattern and nasce.childItems()   # sólida também


def test_snaps_e_medir_com_distancia_digitada(planta, qtbot):
    v, ed = planta
    # 1 px = 5 mm: com o acabamento dos encontros (09/11/2026) há cantos de viga a 7,5 cm do ponto do P6, que no
    # zoom de enquadrar caem a poucos pixels; aqui o cursor fica claramente sobre o ponto de inserção
    v.zoom_em(_pixel(v, 4.5, 5.0), 200.0 / v._escala)
    v.comando = "medir"                          # 04/12/2026: só o Selecionar não captura
    v.mover_cursor(QPointF(_pixel(v, 4.5, 5.0).x() + 3, _pixel(v, 4.5, 5.0).y() - 2))
    # J.19: o ponto de inserção do pilar é a captura Inserção (antes, "Ponto")
    # (é também vértice do eixo da viga: na mesma distância, a Extremidade vem antes)
    assert v.ultimo_snap.tipo == "Extremidade" and v.ultimo_snap.ponto == pytest.approx((4.5, 5.0))
    assert v.marcador.isVisible() and v.ultimo_snap.tipo in v.texto_cursor
    v.definir_snaps(set())
    v.mover_cursor(QPointF(_pixel(v, 4.5, 5.0).x() + 3, _pixel(v, 4.5, 5.0).y() - 2))
    assert v.ultimo_snap is None
    v.definir_snaps({"Ponto", "Interseção", "Perpendicular"})      # o nome antigo ainda vale (J.19)
    # Medir: clique em (0; 0) com snap, cursor para +x, 3 digitado
    v.botao_medir.setChecked(True)
    pontos = []
    v.pontoClicado.connect(lambda x, y: pontos.append((x, y)))
    origem = _pixel(v, 0.0, 0.0)
    v.clique(QPointF(origem.x() + 0.4, origem.y()))
    assert v.base == pytest.approx((0.0, 0.0))
    v.mover_cursor(_pixel(v, 2.0, 0.0))
    assert v.elastico.isVisible() and "d = " in v.texto_cursor
    assert v.digitar("300")                                   # cm na tela (10/11/2026): 3 m
    assert pontos[-1] == pytest.approx((3.0, 0.0)) and v.medida == pytest.approx(3.0) and v.base is None
    assert "medida: 300,0 cm" in v.texto_cursor
    assert v.comando is None and not v.botao_medir.isChecked()   # medida feita: volta ao Selecionar (11/11/2026)
    # relativo e polar a partir de uma base nova
    v.botao_medir.setChecked(True)
    v.ponto_escolhido((1.0, 1.0))
    assert v.digitar("@200;50")
    assert pontos[-1] == pytest.approx((3.0, 1.5)) and v.medida == pytest.approx(math.hypot(2, 0.5))
    v.botao_medir.setChecked(True)
    v.ponto_escolhido((0.0, 0.0))
    assert v.digitar("200<90") and pontos[-1] == pytest.approx((0.0, 2.0))
    assert not v.digitar("abc")
    # ortogonal (F10; o F8 da planta é a janela transparente do TQS desde 13/12/2026) a partir da base
    v.botao_medir.setChecked(True)
    v.ponto_escolhido((1.0, 1.0))
    with qtbot.waitSignal(v.snapsMudaram) as sinal:
        qtbot.keyClick(v.canvas, Qt.Key.Key_F10)
    assert "Ortogonal" in sinal.args[0] and "Ortogonal" in v.snaps_ativos()
    v.definir_snaps({"Ortogonal"})
    v.mover_cursor(_pixel(v, 3.3, 1.7))
    assert v.ultimo_snap.tipo == "Ortogonal" and v.ponto_cursor[1] == pytest.approx(1.0)
    # 21/11/2026: um único Esc larga a base e sai do Medir; sem comando, clique volta a escolher elemento
    qtbot.keyClick(v.canvas, Qt.Key.Key_Escape)
    assert v.base is None and not v.botao_medir.isChecked() and v.comando is None
    assert not v.digitar("3")                             # sem comando, o digitado não vira ponto


def test_digitar_na_planta_vai_para_a_entrada(planta, qtbot):
    v, _ = planta
    v.canvas.setFocus()
    qtbot.keyClicks(v.canvas, "2")
    assert v.entrada.text() == "2"


def test_diferenca_e_troca_de_pavimento(planta):
    from estructo.modelo.elementos import Viga
    v, ed = planta
    tipo = _pav(ed, "Tipo")
    nova = Viga("V99", b=0.15, h=0.5, pontos=[(1.0, 2.0), (3.0, 2.0)])
    tipo.vigas.append(nova)
    v.selecionar({nova.id})
    v.aplicar(None)
    assert nova.id in v.itens and v.selecao == {nova.id}
    tipo.vigas.remove(nova)
    v.aplicar(None)
    assert nova.id not in v.itens and v.selecao == frozenset()
    v.definir_pavimento(_pav(ed, "Reservatório").id)
    assert {f.nome for f in v.figuras if f.tipo == "Pilar"} == {"P6", "P7", "P10", "P11"}


def test_fundo_escuro(planta):
    v, ed = planta
    v.definir_fundo_escuro(True)
    v1 = _el(ed, "V1", "Tipo")
    # PLA-49: a viga desenha as linhas num filho (sem as do encontro); a cor do contorno vai nele
    linhas = next(i for i in v.itens[v1.id] if i.data(1) == "linhas_viga")
    assert linhas.pen().color().name().lower() == v.cor_parte("Viga", "face").lower() == "#ffffff"   # J.14b: nível 7
    imagem = v.canvas.viewport().grab().toImage()
    canto = imagem.pixelColor(2, 2)
    assert canto.lightness() < 80


def test_planta_no_modelador_segue_selecao_diferenca_e_pavimento(qtbot):
    from estructo.modelo import Obra, Projeto
    from estructo.modelo import comandos as cm
    from estructo.modelo.elementos import Viga
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    ed = edificio_exemplo()
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    janela.definir_arranjo("Só planta")
    janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
    janela.abrir_editor(janela.vista_principal.alvo)
    editor = janela.abas_centrais.currentWidget()
    planta = editor.plantas["Planta"]
    assert planta.edificio is ed and planta.figuras
    # pavimento de trabalho → planta
    tipo = _pav(ed, "Tipo")
    combo = janela.barra_topo.pavimento
    combo.setCurrentIndex(combo.findData(tipo.id))
    assert planta.pavimento_ativo == tipo.id
    # clique na planta → árvore e vistas 3D; seleção na árvore → planta
    v1 = _el(ed, "V1", "Tipo")
    planta.elementoClicado.emit(v1.id, False)
    assert planta.selecao == {v1.id}
    p1 = _el(ed, "P1")
    janela.selecionar_na_arvore(("pilar", ed.id, p1.id))
    assert planta.selecao == {p1.id}
    # comando de domínio, desfazer e refazer chegam à planta (C-04: a V99 apoia em dois pilares de teste)
    from tests.apoios_de_teste import pilares_em
    pilares_em(ed, (1.0, 2.0), (3.0, 2.0))
    assert janela._executar_dominio(cm.criar(ed, Viga("V99", b=0.15, h=0.5, pontos=[(1.0, 2.0), (3.0, 2.0)]),
                                             pavimento_id=tipo.id))
    nova = next(v for v in tipo.vigas if v.nome == "V99")
    assert nova.id in planta.itens
    janela.pilha_desfazer.undo()
    assert nova.id not in planta.itens
    janela.pilha_desfazer.redo()
    assert nova.id in planta.itens
    # Capturas da barra de estado ↔ snaps da planta; coordenadas na barra de estado
    # J.19: o antigo "Ponto" é Extremidade, Inserção, Centro, Quadrante e Nó; "No eixo" nasce marcado (10/11/2026)
    assert planta.snaps_ativos() == {"Extremidade", "Inserção", "Centro", "Centro geométrico", "Quadrante", "Nó",
                                     "Interseção", "No eixo"}
    janela.capturas["Perpendicular"].setChecked(True)
    assert "Perpendicular" in planta.snaps_ativos()
    planta.alternar_ortogonal()                          # F8
    assert janela.capturas["Ortogonal"].isChecked() and "Ortogonal" in planta.snaps_ativos()
    janela.capturas["Extremidade"].setChecked(False)
    assert "Extremidade" not in planta.snaps_ativos()
    planta.mover_cursor(QPointF(_pixel(planta, 2.0, 3.0)))
    assert janela.coordenadas.text().startswith("X = ")
    # trocar o arranjo refaz a planta e mantém a seleção
    janela.definir_arranjo("Planta e elevação")
    planta2 = editor.plantas["Planta"]
    assert planta2 is not planta and planta2.selecao == janela._selecao_3d
    assert planta2.snaps_ativos() == {"Interseção", "Perpendicular", "No eixo", "Ortogonal", "Inserção", "Centro",
                                      "Centro geométrico", "Quadrante", "Nó"}
    # modelo de vista sem hachuras → a planta refeita nasce com a hachura desligada
    import copy
    modelos = copy.deepcopy(editor.modelos)
    for m in modelos:
        m.hachuras = False
    editor.definir_modelos(modelos)
    planta3 = editor.plantas["Planta"]
    assert not planta3.hachuras_ligadas and not planta3.botao_hachuras.isChecked()
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_escala_da_vista_muda_so_as_anotacoes(planta, qtbot):
    from PySide6.QtGui import QFontMetricsF
    v, ed = planta
    assert v.denominador() == 50 and v.combo_escala.currentText() == "1:50"

    def titulo(nome):
        return next(i for i in v.cena.items() if i.data(1) == "rotulo" and getattr(i, "text", lambda: "")() == nome)

    def altura_no_modelo(item):                      # altura das maiúsculas da fonte do item, em metros do modelo
        h = QFontMetricsF(item.font()).capHeight()
        return abs(item.sceneTransform().map(QPointF(0, h)).y() - item.sceneTransform().map(QPointF(0, 0)).y())

    escala, centro = v.escala(), v._centro()
    p1 = titulo("P1")
    # 1:50, como no DXF do escritório: título 3,2 mm × 50 = 0,16 m; seção 2,4 mm × 50 = 0,12 m; nível 0,125 m
    assert altura_no_modelo(p1) == pytest.approx(0.16, rel=1e-3)
    dim = next(i for i in p1.childItems() if i.data(1) == "rotulo")
    def altura_filho(filho):
        t = filho.sceneTransform()
        h = QFontMetricsF(filho.font()).capHeight()
        return abs(t.map(QPointF(0, h)).y() - t.map(QPointF(0, 0)).y())
    assert altura_filho(dim) == pytest.approx(0.12, rel=1e-3)
    nivel = next(i for i in v.cena.items() if i.data(1) == "nivel")
    assert altura_filho(nivel) == pytest.approx(0.125, rel=1e-3)
    v.definir_escala(100)
    assert v.combo_escala.currentText() == "1:100"
    assert altura_no_modelo(titulo("P1")) == pytest.approx(0.32, rel=1e-3)    # o dobro
    assert v.escala() == escala and v._centro() == pytest.approx(centro)     # não é zoom
    # a geometria não muda: o contorno do P1 é o mesmo
    p1_id = _el(ed, "P1").id
    assert v.itens[p1_id][0].path().boundingRect().width() == pytest.approx(0.20)
    # o zoom não muda a escala da vista; a anotação cresce na tela junto com o desenho
    px_antes = altura_no_modelo(titulo("P1")) * v.escala()
    v.zoom_em(QPointF(100, 80), 2.0)
    assert v.combo_escala.currentText() == "1:100"
    assert altura_no_modelo(titulo("P1")) * v.escala() == pytest.approx(2 * px_antes, rel=1e-6)
    # lista e digitada
    v.combo_escala.activated.emit(v.combo_escala.findText("1:25"))
    assert v.denominador() == 25
    v.combo_escala.setEditText("1:75")
    qtbot.keyClick(v.combo_escala.lineEdit(), Qt.Key.Key_Return)
    assert v.denominador() == 75 and v.combo_escala.currentText() == "1:75"
    v.combo_escala.setEditText("2:abc")                 # inválida: fica a atual
    qtbot.keyClick(v.combo_escala.lineEdit(), Qt.Key.Key_Return)
    assert v.denominador() == 75 and v.combo_escala.currentText() == "1:75"
    # símbolos de apoio também seguem a escala da vista (não ignoram mais a transformação)
    apoio = next(i for i in v.cena.items() if i.data(1) == "apoio")
    assert not apoio.flags() & apoio.GraphicsItemFlag.ItemIgnoresTransformations


def test_hachura_clara_e_rodape(planta):
    v, ed = planta
    assert v.rodape.objectName() == "rodapePlanta"
    for w in (v.combo_escala, v.combo_vizinhos, v.botao_exibir):
        assert w.parentWidget() is v.rodape or v.rodape.isAncestorOf(w)
    # PLA-40: Grade e Hachuras agrupadas no Exibir
    # pedidos de 11/11/2026 10h02 e 10h16: os Parâmetros de visualização entraram no mesmo menu
    assert [a.text() for a in v.botao_exibir.menu().actions()] == ["Grade", "Hachuras", "Cota da viga escolhida", "Parâmetros de visualização…"]
    assert v.rodape.geometry().top() >= v.canvas.geometry().bottom()      # barra no rodapé, abaixo do desenho
    v.definir_pavimento(_pav(ed, "Cobertura").id)

    def hachurados():
        ids = set()
        for item in v.cena.items():
            if item.data(1) == "hachura_clara":
                dono = item.topLevelItem()        # sem parentItem() no topo (defeito de posse do PySide 6.12)
                ids.add(dono.data(0))
        return ids

    cob = _pav(ed, "Cobertura")
    v20 = next(x for x in cob.vigas if x.nome == "V20").id
    com_variacao = {f.elemento_id for f in v.figuras if f.tipo == "Pilar" and f.contorno_abaixo}
    assert len(com_variacao) == 4
    assert hachurados() == {v20} | com_variacao
    v.botao_hachuras.setChecked(False)                     # controle rápido do rodapé
    assert not v.hachuras_ligadas and hachurados() == set()
    v.definir_hachuras(True)
    assert v.botao_hachuras.isChecked() and hachurados() == {v20} | com_variacao


def test_modelo_de_vista_controla_a_hachura(qtbot):
    from estructo.vistas import ModeloVista, modelos_iniciais
    # 23/11/2026 10h26 (Eng. Rodrigo): o modelo Fôrmas nasce sem as hachuras; os outros, com
    assert ModeloVista("x").hachuras
    assert {m.nome: m.hachuras for m in modelos_iniciais()} == {"Modelagem": True, "Fôrmas": False,
                                                                "Verificação": True}


def test_ortogonal_f10_e_sistema_local(planta, qtbot):
    v, ed = planta
    v.definir_snaps({"Ortogonal"})                       # só o ortogonal, para o oráculo não pegar outro snap
    assert v.botao_ortogonal.isChecked()
    v.definir_snaps(set())
    assert not v.botao_ortogonal.isChecked()
    qtbot.keyClick(v.canvas, Qt.Key.Key_F10)
    assert "Ortogonal" in v.snaps_ativos() and v.botao_ortogonal.isChecked()
    v.botao_ortogonal.setChecked(False)                  # o botão do rodapé também troca
    assert "Ortogonal" not in v.snaps_ativos()
    v.botao_ortogonal.setChecked(True)
    v.base = (2.0, 3.0)
    # padrão 0° e 90°: cursor em (5; 4) → (5; 3)  (|dx| = 3 > |dy| = 1)
    p, snap = v.resolver_ponto(_pixel(v, 5.0, 4.0))
    assert snap.tipo == "Ortogonal" and p == pytest.approx((5.0, 3.0), abs=0.05)
    # sistema local a 45°: u = (√2/2; √2/2). d = (3; 1): d·u = 4/√2 = 2,828; d·v = (−3 + 1)/√2 = −1,414 →
    # fica no eixo u: base + 2,828·u = (2 + 2; 3 + 2) = (4; 5)
    v.definir_snaps(set())
    v.definir_sistema_local(True, 45.0)
    assert v.botao_local.isChecked() and v.angulo.isEnabled() and v.angulo.value() == pytest.approx(45.0)
    assert "Ortogonal" in v.snaps_ativos()               # ligar o sistema local liga o ortogonal
    p, _ = v.resolver_ponto(_pixel(v, 5.0, 4.0))
    assert p == pytest.approx((4.0, 5.0), abs=0.05)
    # o ângulo digitado no rodapé vale na hora: 90° → cruz igual à global, (5; 3)
    v.angulo.setValue(90.0)
    p, _ = v.resolver_ponto(_pixel(v, 5.0, 4.0))
    assert p == pytest.approx((5.0, 3.0), abs=0.05)
    v.botao_local.setChecked(False)                      # desligar volta a 0° e 90°
    assert not v.sistema_local and not v.angulo.isEnabled() and v.angulo_ortogonal() == 0.0


def test_vazio_com_x_azul(planta):
    v, ed = planta
    assert v.vazios == [] and not [i for i in v.cena.items() if i.data(1) == "vazio"]
    tipo = _pav(ed, "Tipo")
    laje = tipo.lajes.pop(0)
    try:
        v.aplicar()
        itens = [i for i in v.cena.items() if i.data(1) == "vazio"]
        assert len(v.vazios) == 1 and len(itens) == 1
        # azul da abertura: a cor do contorno da abertura no esquema de plotagem (J.14b)
        assert itens[0].pen().color().name().upper() == "#0080FF"     # nível 150 da abertura (ACI, matiz 210°)
        assert itens[0].path().elementCount() == 4                       # duas diagonais
        cx, cy = pl_centro(v.vazios[0])
        assert v.elemento_em(_pixel(v, cx, cy)) == ""                    # o X não pega clique
    finally:
        tipo.lajes.insert(0, laje)


def pl_centro(contorno):
    return sum(p[0] for p in contorno) / len(contorno), sum(p[1] for p in contorno) / len(contorno)


def test_grip_move_o_titulo_da_viga(qtbot):
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    ed = edificio_exemplo()
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    janela.definir_arranjo("Só planta")
    janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
    janela.abrir_editor(janela.vista_principal.alvo)
    planta = janela.abas_centrais.currentWidget().plantas["Planta"]
    tipo = _pav(ed, "Tipo")
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(tipo.id))
    planta.resize(900, 650)
    planta.enquadrar()
    v1 = _el(ed, "V1", "Tipo")
    assert not planta.grip.isVisible()
    planta.elementoClicado.emit(v1.id, False)
    assert planta.viga_do_grip() == v1.id and planta.grip.isVisible()
    # título acima da face de cima: V1 15 cm no eixo y = 0 → ponto em y = 0,075
    inicio = planta.rotulos[v1.id].pos()
    assert inicio.y() == pytest.approx(0.075)
    # arrastar o grip 1 m para cima e 0,5 m para a direita
    a = _pixel(planta, inicio.x(), inicio.y())
    b = _pixel(planta, inicio.x() + 0.5, inicio.y() + 1.0)
    planta.clique(a)
    planta.arrastar_rotulo(b)
    planta.soltar_rotulo(b)
    assert v1.deslocamento_titulo == pytest.approx((0.5, 1.0), abs=2 / planta.escala())
    novo = planta.rotulos[v1.id].pos()
    assert (novo.x(), novo.y()) == pytest.approx((inicio.x() + 0.5, inicio.y() + 1.0), abs=2 / planta.escala())
    assert planta.viga_do_grip() == v1.id                    # continua selecionada, grip no lugar novo
    janela.pilha_desfazer.undo()                              # desfaz
    assert v1.deslocamento_titulo is None
    assert planta.rotulos[v1.id].pos().y() == pytest.approx(0.075)
    janela.pilha_desfazer.redo()
    # Ctrl + clique no grip: volta ao automático
    g = planta.canvas.mapFromScene(planta.grip.pos())
    planta.clique(QPointF(g), aditivo=True)
    assert v1.deslocamento_titulo is None
    # clique simples no grip sem arrastar não muda nada
    g = planta.canvas.mapFromScene(planta.grip.pos())
    planta.clique(QPointF(g))
    planta.soltar_rotulo(QPointF(g))
    assert v1.deslocamento_titulo is None
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_ctrl_clique_no_grip_sem_deslocamento_nao_emite(planta):
    v, ed = planta
    v1 = _el(ed, "V1", "Tipo")
    v.selecionar({v1.id})
    emitidos = []
    v.rotuloMovido.connect(lambda i, d: emitidos.append((i, d)))
    g = v.canvas.mapFromScene(v.grip.pos())
    assert v.clique(QPointF(g), aditivo=True) is None and emitidos == []
    assert not v.no_grip(QPointF(g.x() + 8, g.y()))           # fora da alça (lado 9 px + 2 px de folga)


def test_corte_rebatido_desenhado_na_planta(qtbot):
    """J.1c: botão Corte, duas pontas → corte "A" no pavimento, seções cheias e linha de corte; desfaz e refaz."""
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    ed = edificio_exemplo()
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    janela.definir_arranjo("Só planta")
    janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
    janela.abrir_editor(janela.vista_principal.alvo)
    planta = janela.abas_centrais.currentWidget().plantas["Planta"]
    tipo = _pav(ed, "Tipo")
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(tipo.id))
    assert tipo.cortes == []
    # 21/11/2026: um único Esc larga o ponto pendente e sai do comando
    planta.botao_corte.setChecked(True)
    assert planta.comando == "corte"
    planta.ponto_escolhido((2.0, -1.0))
    planta.cancelar()
    assert planta.base is None and planta.comando is None and not planta.botao_corte.isChecked()
    # Corte e Medir não ficam ligados juntos
    planta.botao_corte.setChecked(True)
    planta.botao_medir.setChecked(True)
    assert planta.comando == "medir" and not planta.botao_corte.isChecked()
    planta.botao_corte.setChecked(True)
    assert planta.comando == "corte" and not planta.botao_medir.isChecked()
    # duas pontas iguais não criam corte
    planta.ponto_escolhido((2.0, -1.0))
    planta.ponto_escolhido((2.0, -1.0))
    assert tipo.cortes == []
    planta.ponto_escolhido((2.0, -1.0))
    planta.ponto_escolhido((2.0, 3.0))
    assert [c.titulo for c in tipo.cortes] == ["A"]
    assert tipo.cortes[0].a == pytest.approx((2.0, -1.0)) and tipo.cortes[0].b == pytest.approx((2.0, 3.0))
    secoes = [i for i in planta.cena.items() if i.data(1) == "corte"]
    assert secoes                                         # só a seção: sem linha nem título no corte local
    assert not [i for i in planta.cena.items() if i.data(1) in ("linha_corte", "titulo_corte")]
    assert planta.comando is None and not planta.botao_corte.isChecked()   # volta ao Selecionar (11/11/2026)
    # o segundo corte ganha a letra seguinte
    planta.botao_corte.setChecked(True)
    planta.ponto_escolhido((0.0, 1.0))
    planta.ponto_escolhido((4.0, 1.0))
    assert [c.titulo for c in tipo.cortes] == ["A", "B"]
    janela.pilha_desfazer.undo()
    assert [c.titulo for c in tipo.cortes] == ["A"]
    janela.pilha_desfazer.undo()
    assert tipo.cortes == []
    assert not [i for i in planta.cena.items() if i.data(1) == "corte"]
    janela.pilha_desfazer.redo()
    assert [c.titulo for c in tipo.cortes] == ["A"]
    assert [i for i in planta.cena.items() if i.data(1) == "corte"]
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_tipos_de_corte_completo_abaixo_e_do_edificio(qtbot):
    """Pedidos de 09/11/2026: corte do pavimento inteiro abaixo da planta (título "CORTE B-B") e corte do edifício
    (só a linha e a letra, no edifício, em todas as plantas)."""
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    ed = edificio_exemplo()
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    janela.definir_arranjo("Só planta")
    janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
    janela.abrir_editor(janela.vista_principal.alvo)
    planta = janela.abas_centrais.currentWidget().plantas["Planta"]
    tipo = _pav(ed, "Tipo")
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(tipo.id))
    caixa = planta.caixa_do_desenho()
    # local (padrão): sobre a planta; 10/12/2026 (Eng. Rodrigo, OBRA-3 R02 folha 023: «elimine essa linha de
    # fechamento dos cortes (lado de continuidade da laje)»): a ponta cortada da laje fica aberta, sem o símbolo
    planta.botao_corte.setChecked(True)
    planta.ponto_escolhido((2.0, -1.0))
    planta.ponto_escolhido((2.0, 3.0))
    assert [i for i in planta.cena.items() if i.data(1) == "borda_corte"]
    assert not [i for i in planta.cena.items() if i.data(1) == "interrupcao"]
    # completo: escolher no menu liga o comando; a seção vai toda abaixo da planta
    planta.botao_corte.setChecked(False)
    planta.acoes_corte["completo"].trigger()
    assert planta.botao_corte.isChecked() and planta.tipo_corte == "completo"
    planta.ponto_escolhido((-1.0, 1.0))
    planta.ponto_escolhido((11.0, 1.0))
    assert len(tipo.cortes) == 1                         # falta a profundidade
    planta.ponto_escolhido((5.0, 1.0))                   # sobre a própria linha: continua esperando
    assert len(tipo.cortes) == 1 and planta.base2 == (11.0, 1.0)
    planta.ponto_escolhido((5.0, -0.5))                  # 1,5 m para a direita de a → b: o sentido se inverte
    corte_b = tipo.cortes[1]
    assert (corte_b.titulo, corte_b.tipo) == ("B", "completo")
    assert (corte_b.a, corte_b.b, corte_b.profundidade) == ((11.0, 1.0), (-1.0, 1.0), pytest.approx(1.5))
    (escopo,) = [i for i in planta.cena.items() if i.data(1) == "escopo_corte" and i.data(2) == corte_b.id]
    r = escopo.path().boundingRect()
    assert (r.left(), r.right(), r.top(), r.bottom()) == pytest.approx((-1.0, 11.0, -0.5, 1.0))
    secoes_b = [i for i in planta.cena.items() if i.data(1) == "corte" and i.data(2) == corte_b.id]
    # vista para −y (n = (0; −1)): a seção vai para o outro lado, +y, toda além da planta, paralela à linha de corte.
    # D-41 (21h09): girada 180° para a vista verdadeira (quem olha para −y tem a direita em −x), u medido a partir de
    # b: x = 11 + (−1)·(12 − u) = u − 1 (a = (11; 1), d = (−1; 0), comprimento 12)
    from estructo import corte_rebatido as cr
    contornos = [i.path().boundingRect() for i in secoes_b]
    assert secoes_b and all(r.top() > caixa.bottom() for r in contornos)
    esperados = sorted((x.u0 - 1.0, x.u1 - 1.0) for x in
                       cr.secoes_do_pavimento(ed, tipo.id, corte_b.a, corte_b.b, "completo"))
    assert sorted((r.left(), r.right()) for r in contornos) == [pytest.approx(e) for e in esperados]
    assert planta.cena.sceneRect().contains(planta.caixa_cortes)          # dá para rolar e enquadrar até o corte
    assert all(planta.caixa_cortes.contains(r) for r in contornos)          # a caixa tem a seção inteira
    # segundo corte completo, paralelo, com a mesma vista: empilha além do primeiro, sem área em comum
    planta.acoes_corte["completo"].trigger()
    for ponto in ((11.0, 2.0), (-1.0, 2.0), (5.0, 0.5)):
        planta.ponto_escolhido(ponto)
    corte_d = tipo.cortes[2]
    novos = [i.path().boundingRect() for i in planta.cena.items() if i.data(1) == "corte" and i.data(2) == corte_d.id]
    antigos = [i.path().boundingRect() for i in planta.cena.items() if i.data(1) == "corte" and i.data(2) == corte_b.id]
    assert novos and min(r.top() for r in novos) > max(r.bottom() for r in antigos)
    janela.pilha_desfazer.undo()                          # tira o segundo: o resto do teste segue com A e B
    titulos = [i.text() for i in planta.cena.items() if i.data(1) == "titulo_corte" and i.data(2) == corte_b.id]
    assert "CORTE B-B" in titulos
    # edifício: vai para o edifício, letra C, sem seção, e aparece na planta de outro pavimento
    planta.acoes_corte["edificio"].trigger()
    planta.ponto_escolhido((5.0, -2.0))
    planta.ponto_escolhido((5.0, 12.0))
    planta.ponto_escolhido((3.0, 4.0))                   # 2 m à esquerda de a → b (para −x)
    assert len(tipo.cortes) == 2 and ed.cortes[0].profundidade == pytest.approx(2.0) and [(c.titulo, c.tipo) for c in ed.cortes] == [("C", "edificio")]
    corte_c = ed.cortes[0]
    assert not [i for i in planta.cena.items() if i.data(1) == "corte" and i.data(2) == corte_c.id]
    cobertura = _pav(ed, "Cobertura")
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(cobertura.id))
    assert [i for i in planta.cena.items() if i.data(1) == "linha_corte" and i.data(2) == corte_c.id]
    assert not [i for i in planta.cena.items() if i.data(2) == corte_b.id]       # corte B é só do Tipo
    # J.22 (pedido de 11/11/2026 22h31): o corte C foi feito com o Tipo ativo; na Cobertura, Desfazer não o alcança
    assert not janela.desfazer_modelo() and len(ed.cortes) == 1
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(tipo.id))
    assert janela.desfazer_modelo()
    assert ed.cortes == []
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_nivel_da_laje_centrado_sob_o_titulo(planta):
    """Pedido de 09/11/2026: o símbolo de nível da laje (círculo com cruz) fica centrado sob o título, que é centrado
    no ponto do rótulo: o eixo vertical da cruz cai no x do ponto do rótulo."""
    from estructo import planta as pl
    v, ed = planta
    l3 = next(lj for lj in _pav(ed, "Tipo").lajes if lj.nome == "L3")
    titulo = v.rotulos[l3.id]
    marca = v.marcas_nivel_itens[pl.id_da_marca_nivel(l3.id, 0)]   # desde 10/11/2026 a marca é um item próprio
    caminho = marca.path()
    cruz = caminho.elementAt(caminho.elementCount() - 2)          # moveTo do traço vertical da cruz
    x_cena = marca.mapToScene(QPointF(cruz.x, cruz.y)).x()
    assert x_cena == pytest.approx(titulo.pos().x(), abs=1e-6)


def test_secao_do_pilar_e_solida(planta):
    """Pedido de 09/11/2026: a seção do pilar é sólida, as linhas das vigas que chegam nele não aparecem dentro dela:
    o pilar fica acima das vigas e dos eixos e tem preenchimento opaco, também selecionado."""
    from PySide6.QtCore import Qt as _Qt
    v, ed = planta
    p6 = _el(ed, "P6")
    item = v.itens[p6.id][0]
    eixos = [i for i in v.cena.items() if i.data(1) == "eixo"]
    vigas = [i for i in v.cena.items() if i.data(2) == "Viga" and i.data(1) == "ativo"]
    assert eixos and vigas and item.zValue() > max(i.zValue() for i in eixos + vigas)
    assert item.brush().style() == _Qt.BrushStyle.SolidPattern and item.brush().color().alpha() == 255
    v.selecionar({p6.id})
    item = v.itens[p6.id][0]
    assert item.brush().style() == _Qt.BrushStyle.SolidPattern and item.brush().color().alpha() == 255


def test_painel_edificios_recolhido_no_modelador(qtbot):
    """Pedido de 09/11/2026: no modelador, o painel Edifícios começa recolhido numa faixa fina com Expandir e Fechar;
    fora do modelador volta inteiro."""
    from PySide6.QtWidgets import QToolButton
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[edificio_exemplo()]))
    assert not janela.painel_projeto_recolhido
    janela.definir_arranjo("Só planta")
    janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
    janela.abrir_editor(janela.vista_principal.alvo)
    assert janela.painel_projeto_recolhido
    assert janela.painel_projeto.maximumWidth() == janela.LARGURA_FAIXA
    expandir = janela.painel_projeto.findChild(QToolButton, "painelProjetoExpandir")
    fechar = janela.painel_projeto.findChild(QToolButton, "painelProjetoFechar")
    assert expandir is not None and fechar is not None
    expandir.click()
    assert not janela.painel_projeto_recolhido and janela.painel_projeto.maximumWidth() > 1000
    janela.recolher_painel_projeto()
    janela.abas_centrais.setCurrentIndex(0)                 # Início: a árvore volta inteira
    assert not janela.painel_projeto_recolhido
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_delete_apaga_o_elemento_selecionado(qtbot):
    """Pedido de 09/11/2026: selecionar um elemento e teclar Delete apaga do modelo; Ctrl+Z traz de volta."""
    from PySide6.QtTest import QTest
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    ed = edificio_exemplo()
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    janela.definir_arranjo("Só planta")
    janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
    janela.abrir_editor(janela.vista_principal.alvo)
    planta = janela.abas_centrais.currentWidget().plantas["Planta"]
    tipo = _pav(ed, "Tipo")
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(tipo.id))
    janela.show()
    janela.activateWindow()
    qtbot.waitActive(janela)
    v1 = _el(ed, "V1", "Tipo")
    planta.elementoClicado.emit(v1.id, False)
    planta.canvas.setFocus()
    QTest.keyClick(planta.canvas, Qt.Key.Key_Delete)
    assert v1.id not in {v.id for v in tipo.vigas}
    assert v1.id not in planta.itens
    janela.pilha_desfazer.undo()
    assert v1.id in {v.id for v in tipo.vigas}
    # laje: o clique na laje (no título) e Delete apagam a laje
    l3 = next(lj for lj in tipo.lajes if lj.nome == "L3")
    planta.elementoClicado.emit(l3.id, False)
    assert janela.apagar_selecao()
    assert l3.id not in {lj.id for lj in tipo.lajes}
    assert not janela.apagar_selecao()                      # nada selecionado: nada muda
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_selecionar_e_caixa_de_selecao(qtbot):
    """Pedido de 09/11/2026: botão Selecionar (Esc volta a ele); caixa da esquerda para a direita pega o que fica 100 %
    dentro, da direita para a esquerda o que ela cruza; vários do mesmo tipo editam juntos; tipos diferentes, o que têm
    em comum (IU.TM1, 25/12/2026)."""
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    ed = edificio_exemplo()
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    janela.definir_arranjo("Só planta")
    janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
    janela.abrir_editor(janela.vista_principal.alvo)
    planta = janela.abas_centrais.currentWidget().plantas["Planta"]
    tipo = _pav(ed, "Tipo")
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(tipo.id))
    janela.resize(1600, 900)
    janela.show()
    qtbot.waitExposed(janela)
    planta.enquadrar()
    assert planta.escala() > 20                             # px por m: a caixa de 1,2 m tem dezenas de pixels
    # Selecionar ligado por padrão; um comando desliga; Esc volta
    assert planta.botao_selecionar.isChecked() and planta.comando is None
    planta.botao_medir.setChecked(True)
    assert not planta.botao_selecionar.isChecked()
    planta.cancelar()
    assert planta.botao_selecionar.isChecked() and planta.comando is None and not planta.botao_medir.isChecked()
    planta.botao_corte.setChecked(True)
    planta.botao_selecionar.click()
    assert planta.comando is None and not planta.botao_corte.isChecked()
    p1, v1, v4 = _el(ed, "P1"), _el(ed, "V1", "Tipo"), _el(ed, "V4", "Tipo")
    # caixa em volta do P1 (no canto (0;0)): de (−0,6; −0,6) a (0,6; 0,6)
    esq, dir_ = _pixel(planta, -0.6, 0.6), _pixel(planta, 0.6, -0.6)
    planta.clique(esq)
    planta.arrastar_caixa(dir_)
    assert planta.caixa_selecao.isVisible() and planta.caixa_selecao.pen().style() == Qt.PenStyle.SolidLine
    planta.soltar_caixa(dir_)
    assert janela._selecao_3d == {p1.id}                    # janela: só o que está todo dentro
    planta.clique(dir_)
    planta.arrastar_caixa(esq)
    assert planta.caixa_selecao.pen().style() == Qt.PenStyle.DashLine
    planta.soltar_caixa(esq)
    assert {p1.id, v1.id, v4.id} <= janela._selecao_3d      # cruzamento: também as vigas que a caixa corta
    # IU.TM1 (25/12/2026): pilar, vigas e laje juntos; só pilar e vigas na lista de tipos: editam o que é comum
    assert janela.inspector.botao_tipos.text() == "3 tipos"
    janela.escolher_tipos_da_selecao(["Pilar", "Viga"])
    assert "b" in janela.inspector.campos and "nome" not in janela.inspector.campos
    # só vigas (V1 e V3): o inspector mostra as duas juntas e a alteração vale para as duas
    v3 = _el(ed, "V3", "Tipo")
    planta.caixaSelecionou.emit([v1.id, v3.id], False)
    assert janela._selecao_3d == {v1.id, v3.id}
    assert janela.inspector.titulo.text().startswith("2 ×")
    janela._aplicar_propriedades({"h": 0.60})
    assert v1.h == pytest.approx(0.60) and v3.h == pytest.approx(0.60)
    janela.pilha_desfazer.undo()
    assert v1.h == pytest.approx(0.50) and v3.h == pytest.approx(0.50)
    # Ctrl soma; clique no vazio sem arrastar limpa; Esc no Selecionar também limpa
    planta.clique(esq, aditivo=True)
    planta.arrastar_caixa(dir_)
    planta.soltar_caixa(dir_)
    assert p1.id in janela._selecao_3d and v1.id in janela._selecao_3d
    vazio = _pixel(planta, -3.0, 6.0)                       # fora do edifício
    planta.clique(vazio)
    planta.soltar_caixa(vazio)
    assert not janela._selecao_3d
    planta.elementoClicado.emit(p1.id, False)
    planta.cancelar()
    assert not janela._selecao_3d
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_grip_no_titulo_do_pilar_e_da_laje_com_linha_de_chamada(qtbot):
    """PLA-37: pilar e laje também têm grip no título; levado para longe, ganha linha de chamada com seta."""
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    ed = edificio_exemplo()
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    janela.definir_arranjo("Só planta")
    janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
    janela.abrir_editor(janela.vista_principal.alvo)
    planta = janela.abas_centrais.currentWidget().plantas["Planta"]
    tipo = _pav(ed, "Tipo")
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(tipo.id))
    planta.resize(900, 650)
    planta.enquadrar()
    pilar = ed.pilares[0]
    planta.elementoClicado.emit(pilar.id, False)
    assert planta.elemento_do_grip() == pilar.id and planta.grip.isVisible()
    chamadas = lambda: [i for i in planta.cena.items() if i.data(1) == "chamada"]   # noqa: E731
    assert chamadas() == []
    inicio = planta.rotulos[pilar.id].pos()
    a = _pixel(planta, inicio.x(), inicio.y())
    b = _pixel(planta, inicio.x() + 1.5, inicio.y() - 1.0)          # 1,8 m: bem mais que 5 mm na escala 1:50
    planta.clique(a)
    planta.arrastar_rotulo(b)
    planta.soltar_rotulo(b)
    assert pilar.deslocamento_titulo == pytest.approx((1.5, -1.0), abs=2 / planta.escala())
    (linha,) = chamadas()
    assert linha.data(2) == pilar.id and len(linha.childItems()) == 1          # a linha e a seta
    janela.pilha_desfazer.undo()
    assert pilar.deslocamento_titulo is None and chamadas() == []
    laje = tipo.lajes[0]
    planta.elementoClicado.emit(laje.id, False)
    assert planta.elemento_do_grip() == laje.id


def test_botao_direito_menu_propriedades_e_ponto_fixo(qtbot):
    """J.1k (PLA-38 e PLA-42): botão direito sobre um elemento seleciona e pede o menu; Copiar/Aplicar propriedades
    entre pilares; no canto do pilar, Ponto fixo (o pilar não sai do lugar e ganha o triângulo)."""
    from estructo.modelo import Obra, Projeto
    from estructo.geometria.solidos import retangulo_pilar
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    ed = edificio_exemplo()
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    janela.definir_arranjo("Só planta")
    janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
    janela.abrir_editor(janela.vista_principal.alvo)
    planta = janela.abas_centrais.currentWidget().plantas["Planta"]
    tipo = _pav(ed, "Tipo")
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(tipo.id))
    planta.resize(900, 650)
    planta.enquadrar()
    p0, p5 = ed.pilares[0], ed.pilares[5]
    pedidos = []
    planta.menuPedido.connect(lambda g, i, c: pedidos.append((i, c)))
    lance = p0.lance(tipo.id)
    canto1 = retangulo_pilar(p0.x, p0.y, lance.b, lance.h, p0.angulo, p0.insercao)[0]
    assert planta.botao_direito(_pixel(planta, *canto1))
    assert pedidos[-1] == (p0.id, "Canto 1") and planta.selecao == {p0.id}
    menu = janela.menu_da_planta(planta, p0.id, "Canto 1")
    acoes = {a.text().split("\t")[0]: a for a in menu.actions() if a.text()}
    assert {"Propriedades", "Mover", "Copiar", "Apagar", "Copiar propriedades", "Aplicar propriedades",
            "Ponto fixo neste vértice"} <= set(acoes)
    assert acoes["Mover"].isEnabled() and not acoes["Aplicar propriedades"].isEnabled()   # J.2d liga o Mover
    # ponto fixo no canto 1: o pilar não sai do lugar e aparece o triângulo
    antes = sorted(retangulo_pilar(p0.x, p0.y, lance.b, lance.h, p0.angulo, p0.insercao))
    acoes["Ponto fixo neste vértice"].trigger()
    assert p0.insercao == "Canto 1" and (p0.x, p0.y) == pytest.approx(canto1)
    depois = sorted(retangulo_pilar(p0.x, p0.y, lance.b, lance.h, p0.angulo, p0.insercao))
    assert [c for q in depois for c in q] == pytest.approx([c for q in antes for c in q])
    marcas = [i for i in planta.cena.items() if i.data(1) == "ponto_fixo"]
    assert len(marcas) == 1
    # PLA-47: triângulo cheio com o vértice no canto fixo e os outros dois dentro da seção (catetos nas arestas)
    poligono = marcas[0].mapToScene(marcas[0].path().toFillPolygon())
    vertices = {(round(q.x(), 4), round(q.y(), 4)) for q in poligono}
    assert len(vertices) == 3 and (round(canto1[0], 4), round(canto1[1], 4)) in vertices
    xs, ys = [c[0] for c in depois], [c[1] for c in depois]
    assert all(min(xs) - 1e-6 <= x <= max(xs) + 1e-6 and min(ys) - 1e-6 <= y <= max(ys) + 1e-6 for x, y in vertices)
    janela.pilha_desfazer.undo()
    assert p0.insercao == "Centro"
    # copiar do P0 e aplicar no P5
    p0.fck = 45.0
    acoes["Copiar propriedades"].trigger()
    planta.elementoClicado.emit(p5.id, False)
    menu = janela.menu_da_planta(planta, p5.id)
    aplicar = next(a for a in menu.actions() if a.text() == "Aplicar propriedades")
    assert aplicar.isEnabled()
    aplicar.trigger()
    assert p5.fck == 45.0
    janela.pilha_desfazer.undo()
    assert p5.fck != 45.0
    # viga selecionada: não aplica propriedade de pilar
    planta.elementoClicado.emit(tipo.vigas[0].id, False)
    menu = janela.menu_da_planta(planta, tipo.vigas[0].id)
    assert not next(a for a in menu.actions() if a.text() == "Aplicar propriedades").isEnabled()
    # com comando ativo, o botão direito não abre menu
    planta.botao_medir.setChecked(True)
    assert not planta.botao_direito(_pixel(planta, *canto1))
