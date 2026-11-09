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
    assert abs(v4.data(3)) == pytest.approx(90.0) and abs(v4.transform().m12()) == pytest.approx(1.0)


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
    with qtbot.waitSignal(v.elementoClicado) as sinal:
        v.clique(_pixel(v, 4.5, 5.0))
    assert sinal.args == [p6.id, False]
    # dentro da laje com furo, longe de vigas e pilares: a laje
    laje = next(lj for lj in _pav(ed, "Tipo").lajes if lj.furos)
    assert v.elemento_em(_pixel(v, 5.5, 4.0)) == laje.id
    # no furo da laje (6,5–7,5 × 2,0–3,2) não há laje
    assert v.elemento_em(_pixel(v, 7.0, 2.6)) == ""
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
    assert sorted(i.data(2) for i in apoios).count("viga") == 2           # V20 apoiada na V4 e na V7
    barra = next(i for i in apoios if i.data(2) == "viga").childItems()[0]
    assert abs(barra.rotation()) == pytest.approx(90.0)                   # ao longo das vigas verticais
    morre = v.itens[_el(ed, "P1").id][0]                # legenda do TQS: morre = cinza cheio
    assert morre.brush().style() == Qt.BrushStyle.SolidPattern and not morre.childItems()
    continua = v.itens[_el(ed, "P6").id][0]             # continua com variação de seção: a de baixo em cinza atrás
    abaixo = [c for c in continua.childItems() if c.data(1) == "secao_abaixo"]
    assert len(abaixo) == 1 and abaixo[0].brush().style() == Qt.BrushStyle.SolidPattern
    assert {"30/60", "25/50 (sup)"} <= {i.text() for i in v.cena.items() if i.data(1) == "rotulo"}
    assert v.elemento_em(_pixel(v, 4.5, 4.72)) == _el(ed, "P6").id        # na parte que só a seção de baixo tem
    v.definir_pavimento(_pav(ed, "Tipo").id)
    continua = v.itens[_el(ed, "P6").id][0]             # continua = hachura, sem preenchimento
    assert continua.brush().style() == Qt.BrushStyle.NoBrush and continua.childItems()
    v.definir_pavimento(_pav(ed, "Fundação").id)
    nasce = v.itens[_el(ed, "P1").id][0]                # nasce = vazio, com os traços nos cantos
    assert nasce.brush().style() == Qt.BrushStyle.NoBrush and nasce.childItems()


def test_snaps_e_medir_com_distancia_digitada(planta, qtbot):
    v, ed = planta
    v.mover_cursor(QPointF(_pixel(v, 4.5, 5.0).x() + 3, _pixel(v, 4.5, 5.0).y() - 2))
    assert v.ultimo_snap.tipo == "Ponto" and v.ultimo_snap.ponto == pytest.approx((4.5, 5.0))
    assert v.marcador.isVisible() and "Ponto" in v.texto_cursor
    v.definir_snaps(set())
    v.mover_cursor(QPointF(_pixel(v, 4.5, 5.0).x() + 3, _pixel(v, 4.5, 5.0).y() - 2))
    assert v.ultimo_snap is None
    v.definir_snaps({"Ponto", "Interseção", "Perpendicular"})
    # Medir: clique em (0; 0) com snap, cursor para +x, 3 digitado
    v.botao_medir.setChecked(True)
    pontos = []
    v.pontoClicado.connect(lambda x, y: pontos.append((x, y)))
    origem = _pixel(v, 0.0, 0.0)
    v.clique(QPointF(origem.x() + 0.4, origem.y()))
    assert v.base == pytest.approx((0.0, 0.0))
    v.mover_cursor(_pixel(v, 2.0, 0.0))
    assert v.elastico.isVisible() and "d = " in v.texto_cursor
    assert v.digitar("3")
    assert pontos[-1] == pytest.approx((3.0, 0.0)) and v.medida == pytest.approx(3.0) and v.base is None
    assert "medida: 3,00 m" in v.texto_cursor
    # relativo e polar a partir de uma base nova
    v.ponto_escolhido((1.0, 1.0))
    assert v.digitar("@2;0,5")
    assert pontos[-1] == pytest.approx((3.0, 1.5)) and v.medida == pytest.approx(math.hypot(2, 0.5))
    v.ponto_escolhido((0.0, 0.0))
    assert v.digitar("2<90") and pontos[-1] == pytest.approx((0.0, 2.0))
    assert not v.digitar("abc")
    # ortogonal (F8) a partir da base: o cursor anda só em x ou y
    v.ponto_escolhido((1.0, 1.0))
    with qtbot.waitSignal(v.snapsMudaram) as sinal:
        qtbot.keyClick(v.canvas, Qt.Key.Key_F8)
    assert "Ortogonal" in sinal.args[0] and "Ortogonal" in v.snaps_ativos()
    v.definir_snaps({"Ortogonal"})
    v.mover_cursor(_pixel(v, 3.3, 1.7))
    assert v.ultimo_snap.tipo == "Ortogonal" and v.ponto_cursor[1] == pytest.approx(1.0)
    # Esc larga a base; outro Esc sai do Medir; sem comando, clique volta a escolher elemento
    qtbot.keyClick(v.canvas, Qt.Key.Key_Escape)
    assert v.base is None and v.botao_medir.isChecked()
    qtbot.keyClick(v.canvas, Qt.Key.Key_Escape)
    assert not v.botao_medir.isChecked() and v.comando is None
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
    assert v.itens[v1.id][0].pen().color().name().lower() == "#c9d3cf"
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
    # comando de domínio, desfazer e refazer chegam à planta
    assert janela._executar_dominio(cm.criar(ed, Viga("V99", b=0.15, h=0.5, pontos=[(1.0, 2.0), (3.0, 2.0)]),
                                             pavimento_id=tipo.id))
    nova = next(v for v in tipo.vigas if v.nome == "V99")
    assert nova.id in planta.itens
    janela.pilha_desfazer.undo()
    assert nova.id not in planta.itens
    janela.pilha_desfazer.redo()
    assert nova.id in planta.itens
    # Capturas da barra de estado ↔ snaps da planta; coordenadas na barra de estado
    assert planta.snaps_ativos() == {"Ponto", "Interseção"}
    janela.capturas["Perpend."].setChecked(True)
    assert "Perpendicular" in planta.snaps_ativos()
    planta.alternar_ortogonal()                          # F8
    assert janela.capturas["Ortog."].isChecked() and "Ortogonal" in planta.snaps_ativos()
    janela.capturas["Ponto"].setChecked(False)
    assert "Ponto" in planta.snaps_ativos()               # "Extrem." continua ligando o snap de ponto
    janela.capturas["Extrem."].setChecked(False)
    assert "Ponto" not in planta.snaps_ativos()
    planta.mover_cursor(QPointF(_pixel(planta, 2.0, 3.0)))
    assert janela.coordenadas.text().startswith("X = ")
    # trocar o arranjo refaz a planta e mantém a seleção
    janela.definir_arranjo("Planta e elevação")
    planta2 = editor.plantas["Planta"]
    assert planta2 is not planta and planta2.selecao == janela._selecao_3d
    assert planta2.snaps_ativos() == {"Interseção", "Perpendicular", "Ortogonal"}
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()
