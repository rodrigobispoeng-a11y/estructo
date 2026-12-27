"""Pedidos do Eng. Rodrigo no editor de armaduras (24/11/2026, tarde). Oráculos à mão.

- Dobra nova pela janela do ferro (croqui esquemático da viga, N3 reto de 481 cm, 1:50): dobra de 30 cm no início,
  a 270°. O trecho novo mostra «30» e o C vira 481 + 30 = 511.
- «Quebrar ferro»: N1 ø 10 de 0 a 6 m quebrado em x = 3. O traspasse é 40φ = 40 cm (D-517), então a parte da
  esquerda vai de 0 a 3,20 e a da direita, N2, de 2,80 a 6. No formato do TQS, cada parte escreve a própria chamada.
- Viga calculada (caso de `test_juntar_ferros`, N2 = 2 ø 10 em cima): trocar a bitola do N2 para ø 16 pelo croqui
  muda o corte do meio do vão de 2 ø 10 em cima para 2 ø 16.
- Tabela de ferros sem nome gravado: o título traz o nome do detalhe («V1 (x2)» com o multiplicador 2).
- Bitola no texto: «2 N1 ø 16» → 16; trocada por 12,5 → «2 N1 ø 12.5»; ø 5 é fio CA-60 (NBR 7480).
- Pilar (fatia 3: P1 com 3 lances, s = 12 cm, faixa do 2º lance com 40 estribos em 3 m = 25 + 15 a mais): encurtada
  para 2,40 m, ⌈2,40 / 0,12⌉ = 20 + 15 = 35 estribos, na faixa e no croqui do lance; o croqui do 1º lance fica.
"""
from __future__ import annotations

import math

import pytest

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import ferramentas_ferro as ffe
from estructo.desenho import ferros as fe
from estructo.desenho.ferro_desenho import Ferro

from test_ferro_inteligente_24_11 import MM, _doc, _texto, _textos


# --- (a) medida da dobra nova --------------------------------------------------------------------------------------
def test_dobra_nova_mostra_a_medida_e_o_c():
    f = Ferro(pontos=[(7.0, 3.475), (11.8, 3.475)], bitola=16.0, marca=3, tipo="reto", comprimento_cm=481,
              esquematico=True)
    doc = _doc([dd.ObjetoDesenho(220, ferro=f, id="A", conjunto="N3"), _texto("C=481", 9.7, 3.3, "N3", ident="c"),
                _texto("2 N3 ø 16", 9.0, 3.55, "N3", nivel=229, ident="t")])
    doc.aplicacao = {"formato": "tqs", "elevacao_topo": 4.0}
    dif = cd.editar_forma_ferro(doc, "A", dobras=[("inicio", 270.0, 30.0)])
    cd.aplicar(doc, dif)
    assert [o.anotacao.texto for o in (e.objeto for e in dif.criados)] == ["30"]
    assert doc.objetos[0].ferro.comprimento_cm == 511
    assert _textos(doc)["c"] == "C=511"


# --- (b) bitola pelo texto --------------------------------------------------------------------------------------------
def test_bitola_no_texto_so_entre_as_reais():
    assert fe.bitola_do_texto("2 N1 ø 16") == 16.0 and fe.bitola_do_texto("ø 12.5") == 12.5
    assert fe.bitola_do_texto("C=100") is None
    assert fe.texto_com_bitola("2 N1 ø 16", 12.5) == "2 N1 ø 12.5"
    assert fe.aco_da_bitola(5.0, "50A") == "60A" and fe.aco_da_bitola(16.0, "50A") == "50A"


# --- (c) quebrar ferro ----------------------------------------------------------------------------------------------
def test_quebrar_ferro_com_traspasse_de_40_fi():
    f = Ferro(pontos=[(0.0, 0.0), (6.0, 0.0)], bitola=10.0, marca=1, tipo="reto")
    doc = _doc([dd.ObjetoDesenho(220, ferro=f, id="A", conjunto="N1"),
                _texto("2 N1 ø 10 C=600", 2.5, -0.275, "N1", nivel=229, ident="t")])
    doc.aplicacao = {"formato": "tqs", "elevacao_topo": 1.0}
    dif = ffe.quebrar_no_documento(doc, "A", (3.0, 0.0))
    (esq,) = [e.depois for e in dif.alterados if e.id == "A"]
    (dir_,) = [e.objeto for e in dif.criados]
    xs_e = sorted(p[0] for p in esq.ferro.pontos)
    xs_d = sorted(p[0] for p in dir_.ferro.pontos)
    assert (xs_e[0], xs_e[-1]) == (pytest.approx(0.0), pytest.approx(3.2))
    assert (xs_d[0], xs_d[-1]) == (pytest.approx(2.8), pytest.approx(6.0))
    assert dir_.ferro.marca == 2 and dir_.conjunto == "N2"
    assert esq.ferro.cotas_trechos and dir_.ferro.cotas_trechos
    assert [e.id for e in dif.apagados] == ["t"]
    with pytest.raises(cd.ComandoRecusado):
        est = Ferro(pontos=[(0, 0), (0, 1), (1, 1), (1, 0)], bitola=5.0, marca=9, tipo="estribo",
                    faixa=[(0, 0), (2, 0), 0.1, 20])
        ffe.quebrar_no_documento(_doc([dd.ObjetoDesenho(220, ferro=est, id="E")]), "E", (0.0, 0.5))


# --- viga calculada: o croqui muda a armação ----------------------------------------------------------------------
def test_editar_barra_da_viga_muda_o_corte():
    from estructo.vigas import armacao as am
    from estructo.vigas import juncao

    from test_juntar_ferros import _processado
    vp = _processado()
    n2 = next(b for b in vp.armacao.barras if b.face == am.SUPERIOR and b.phi == 10)

    def de_cima(v, phi):
        meio = min(am.cortes(v.armacao, v.dimensionamento), key=lambda c: abs(c.s - (n2.s0 + n2.s1) / 2))
        return sum(1 for p in meio.barras if p.phi == phi and p.y > meio.h / 2)
    e = juncao.especificacao_editar(am.SUPERIOR, (n2.s0, n2.s1, 10.0), n2.s0, n2.s1, 16.0, 2)
    assert e["gancho_e"] is None and e["gancho_d"] is None
    com = _processado([e])
    nova = next(b for b in com.armacao.barras if b.face == am.SUPERIOR and abs(b.s0 - n2.s0) < 1e-3
                and abs(b.s1 - n2.s1) < 1e-3)
    assert (nova.phi, nova.qtd, nova.gancho_e, nova.gancho_d) == (16.0, 2, n2.gancho_e, n2.gancho_d)
    assert (de_cima(vp, 10), de_cima(com, 10), de_cima(com, 16) - de_cima(vp, 16)) == (2, 0, 2)
    with pytest.raises(ValueError):
        juncao.especificacao_editar(am.PELE, (0, 1, 10), 0, 1, 10, 2)


# --- tabela com o nome do elemento --------------------------------------------------------------------------------
def test_tabela_sem_nome_usa_o_nome_do_detalhe():
    from estructo.desenho import relacao_ferros as rf
    doc = _doc([dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(0.0, 0.0), (2.0, 0.0)], bitola=10.0, marca=1,
                                                  quantidade=2), id="A", conjunto="N1")])
    doc.multiplicador = 2
    rep = rf.desenho_do_objeto(rf.TabelaFerros(tipo="tabela", origem=(0.0, 0.0), elemento=""), doc, 50)
    assert "V1 (x2)" in [t.texto for t in rep.textos]


# --- pilar ----------------------------------------------------------------------------------------------------------
def _pilar():
    from estructo.aplicacoes import pilar_detalhe as pdt

    from test_fatia_pilar_3 import _armar, _lances
    return pdt.documentos("P1", _lances(), _armar(), nivel_base="Fundação", cobrimento=0.03,
                          embutimento_arranque=0.57)[0]


@pytest.mark.parametrize("outro_conjunto", [False, True])
def test_pilar_faixa_encurtada_muda_a_quantidade_do_croqui_do_lance(outro_conjunto):
    """Também com as faixas dos outros lances gravadas noutro conjunto («N2|N3»): o croqui deles não muda (pedido do
    Eng. Rodrigo, 24/11/2026: «a faixa está alterando quantitativo de outros lances»)."""
    from estructo.desenho import pecas_do_ferro as pf
    doc = _pilar()
    est = [o for o in doc.objetos if o.ferro is not None and pf.e_faixa_de_estribos(o.ferro) and o.conjunto == "N2"]
    o = min((x for x in est if min(p[1] for p in x.ferro.faixa[:2]) > 2.9), key=lambda x: x.ferro.faixa[0][1])
    assert o.ferro.faixa[3] == 40
    if outro_conjunto:
        for x in est:
            if x is not o:
                x.conjunto = "N2|N3"
    n = len(o.ferro.pontos)
    k = n if o.ferro.faixa[0][1] > o.ferro.faixa[1][1] else n + 1
    topo = max(o.ferro.faixa[:2], key=lambda p: p[1])
    cd.aplicar(doc, cd.mover_vertice(doc, o.id, k, (topo[0], topo[1] - 0.6), alinhado=True))
    assert next(x for x in doc.objetos if x.id == o.id).ferro.faixa[3] == 35

    def croqui(y):                           # a quantidade da chamada do croqui do lance (ao lado do «N2»)
        return next(x.anotacao.texto for x in doc.objetos if x.anotacao is not None and x.conjunto == "N2"
                    and x.anotacao.texto.isdigit() and abs(x.anotacao.angulo) < 1e-9
                    and abs(x.anotacao.pontos[0][1] - y) < 0.05 and x.anotacao.pontos[0][0] < 0.2)
    assert (croqui(0.97), croqui(3.97), croqui(7.04)) == ("44", "35", "40")

    def grampo(y):                           # a quantidade do croqui do grampo N3 do lance («2x40», «40»), em pé
        return next(x.anotacao.texto for x in doc.objetos if x.anotacao is not None and x.conjunto == "N3"
                    and x.anotacao.texto[:1].isdigit() and "C" not in x.anotacao.texto
                    and abs(x.anotacao.pontos[0][1] - y) < 0.05 and abs(x.anotacao.pontos[0][0] - 1.131) < 0.01)
    # o grampo do lance segue a faixa do estribo (chamada comum «N2 N3»); o do outro lance fica
    assert (grampo(1.577), grampo(4.577)) == ("2x40", "35")


def test_pilar_apagar_barra_de_um_lance_leva_a_secao_e_a_legenda_dele():
    doc = _pilar()
    n5 = sorted((o for o in doc.objetos if o.ferro is not None and o.ferro.marca == 5),
                key=lambda o: min(p[1] for p in o.ferro.pontos))
    assert len(n5) == 2                                  # N5 morre no térreo e no primeiro
    dif = cd.apagar_conjunto(doc, [n5[0].id])
    saem = {e.id for e in dif.apagados}
    y0, y1 = (f(p[1] for p in n5[0].ferro.pontos) for f in (min, max))
    circulos = [o for o in doc.objetos if o.primitiva is not None and o.primitiva.tipo == "Círculo"
                and "N5" in cd.chaves_do_conjunto(o)]

    def y(o):
        ys = [p[1] for p in o.primitiva.pontos]
        return (min(ys) + max(ys)) / 2
    do_lance = [o for o in circulos if y0 <= y(o) <= y1]
    assert do_lance and all(o.id in saem for o in do_lance)
    assert n5[1].id not in saem and any(o.id not in saem for o in circulos)


def test_pilar_barra_esticada_nao_leva_o_pe_direito():
    from estructo.aplicacoes import pilar_desenho as pdz
    from estructo.pilares import armacao as ar

    from test_pilar_traspasse_constante import LANCES, _arm
    doc = pdz.documento("P6", LANCES, _arm(ar.TRASPASSE_CONSTANTE), nivel_base="FUN", cobrimento=0.025)
    o = next(o for o in doc.objetos if o.ferro is not None and o.ferro.marca == 3 and len(o.ferro.pontos) == 2)
    k = max(range(2), key=lambda i: o.ferro.pontos[i][1])
    p = o.ferro.pontos[k]
    dif = cd.mover_vertice(doc, o.id, k, (p[0], p[1] - 0.5), alinhado=True)
    assert not [e for e in dif.alterados if e.depois.anotacao is not None and e.depois.anotacao.texto == "300"]


# --- grip preso ao cursor ------------------------------------------------------------------------------------------
def test_clique_no_grip_prende_e_o_segundo_clique_solta_no_ponto(qtbot):
    from PySide6.QtCore import QPointF

    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    doc = _doc([dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(0.0, 0.0), (3.0, 0.0)], bitola=10.0, marca=1),
                                 id="A", conjunto="N1")])
    v = VistaDocumento(doc)
    qtbot.addWidget(v)
    v.resize(800, 600)
    v.show()
    v.selecionar(["A"])
    grip = v.grips_vertice[1]
    pos = v.mapFromScene(grip.sceneBoundingRect().center()) if hasattr(v, "mapFromScene") else None
    if pos is None:
        pos = v.canvas.mapFromScene(grip.sceneBoundingRect().center())
    pos = QPointF(pos)
    v.clique_esquerdo(pos)
    v.soltar_esquerdo(pos)                               # sem arrasto: o grip fica preso
    assert v._grip_preso and doc.objetos[0].ferro.pontos[1] == (3.0, 0.0)
    v.ponto_do_cursor = lambda _p: ((4.0, 0.0), None)    # o snap no ponto final
    v.clique_esquerdo(QPointF(pos.x() + 50, pos.y()))
    v.soltar_esquerdo(QPointF(pos.x() + 50, pos.y()))
    assert not v._grip_preso
    assert v.doc.objetos[0].ferro.pontos[1] == pytest.approx((4.0, 0.0))


def test_esc_solta_o_grip_preso(qtbot):
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtWidgets import QDialog

    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    doc = _doc([dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(0.0, 0.0), (3.0, 0.0)], bitola=10.0, marca=1), id="A")])
    # dentro de um diálogo, como no programa: solta, o filtro do Esc de uma janela principal que outro teste deixou viva no mesmo processo a fecharia
    janela = QDialog()
    qtbot.addWidget(janela)
    v = VistaDocumento(doc)
    v.setParent(janela)
    v._arrasto_vertice, v._grip_preso = ("A", 1, QPointF(0, 0)), True
    qtbot.keyClick(v, Qt.Key.Key_Escape)
    assert not v._grip_preso and v._arrasto_vertice is None
    assert math.isclose(doc.objetos[0].ferro.pontos[1][0], 3.0)


def test_apagar_croqui_do_bloco_leva_as_barras_em_corte_dele():
    """Bloco com o N3 desenhado em dois croquis (um em cada corte): apagar um croqui leva as barras em corte (círculos
    do N3) que ficam mais perto dele que do outro; as do outro corte ficam."""
    from tests.test_blocos_titulo_planta import _comum
    _b, doc = _comum()
    n3 = [o for o in doc.objetos if o.ferro is not None and o.ferro.marca == 3]
    assert len(n3) == 2
    circ = [o for o in doc.objetos if o.primitiva is not None and o.primitiva.tipo == "Círculo"
            and "N3" in cd.chaves_do_conjunto(o)]
    saem = {e.id for e in cd.apagar_conjunto(doc, [n3[0].id]).apagados}
    meus = [o for o in circ if cd._dist_ao_ferro(o, n3[0].ferro) < cd._dist_ao_ferro(o, n3[1].ferro)]
    assert meus and all(o.id in saem for o in meus)
    assert all(o.id not in saem for o in circ if o not in meus)


def test_pilar_gravado_sem_conjunto_apagar_leva_a_secao_do_lance():
    """Pilar gravado antes dos conjuntos (o exemplo de 23/11): apagar a barra da cobertura (N6, de 6 a 9 m) leva as
    barras da seção e os símbolos daquele lance (nível 224) que ficam na altura só dela; os dos outros lances ficam."""
    doc = _pilar()
    for o in doc.objetos:
        o.conjunto = ""
    n6 = next(o for o in doc.objetos if o.ferro is not None and o.ferro.marca == 6)
    y0, y1 = (f(p[1] for p in n6.ferro.pontos) for f in (min, max))
    outros = [o.ferro for o in doc.objetos if o.ferro is not None and o is not n6 and not o.ferro.faixa
              and o.ferro.tipo != "estribo"]
    saem = {e.id for e in cd.apagar_conjunto(doc, [n6.id]).apagados}

    def y(o):
        ys = [p[1] for p in o.primitiva.pontos]
        return (min(ys) + max(ys)) / 2
    simb = [o for o in doc.objetos if o.nivel == 224 and o.primitiva is not None]
    so_dela = [o for o in simb if y0 <= y(o) <= y1
               and all(y(o) < min(p[1] for p in f.pontos) or y(o) > max(p[1] for p in f.pontos) for f in outros)]
    assert so_dela and all(o.id in saem for o in so_dela)
    assert all(o.id not in saem for o in simb if y(o) < y0 - 1e-9)


def test_quebrar_no_pilar_defasa_a_barra_e_a_chamada_fica_em_pe():
    """Barra do pilar (vertical, 0 a 3 m, ø 10) quebrada em y = 1,5: a parte nova vai uma fila para a direita
    (0,9 mm × 50 = 0,045 m) e a chamada de cada parte fica ao longo dela (90°), não deitada."""
    f = Ferro(pontos=[(2.0, 0.0), (2.0, 3.0)], bitola=10.0, marca=4, tipo="reto")
    doc = _doc([dd.ObjetoDesenho(220, ferro=f, id="A", conjunto="N4")], tipo="armadura_pilar")
    doc.aplicacao = {"formato": "tqs"}
    dif = ffe.quebrar_no_documento(doc, "A", (2.0, 1.5))
    (novo,) = [e.objeto for e in dif.criados]
    assert {round(p[0], 4) for p in novo.ferro.pontos} == {round(2.0 + cd.PASSO_FILA_MM * 50 / 1000, 4)}
    from estructo.desenho import ferro_desenho as fdz
    rep = fdz.representacao(novo.ferro, 50, fdz.FORMATO_TQS)
    chamada = [t for t in rep.textos if "N5" in t.texto]
    assert chamada and all(abs(t.angulo - math.pi / 2) < 1e-6 for t in chamada)


# --- ferramenta Estribo no formato padrão do escritório (pedido de 24/11/2026, fim da tarde) -----------------------
@pytest.mark.parametrize("tipo", ["armadura_viga", "armadura_pilar"])
def test_ferramenta_estribo_usa_o_croqui_padrao_com_o_c_do_real(tipo):
    from estructo.desenho import tipos_ferro as tf
    doc = _doc([], tipo=tipo)
    e = tf.estribo_retangular(0.2, 0.4, 5.0, "60A")
    from estructo.desenho import ferro_desenho as fdz
    b = tf.generico([(x + 1.0, y + 2.0) for x, y in e.pontos], e.bitola, e.aco, "estribo", pino=e.pino)
    real = fdz.Ferro(pontos=list(b.pontos), bitola=b.bitola, aco=b.aco, uso="estribo", pino=b.pino, tipo="estribo",
                     ganchos_no_eixo=True, pontas_gancho=[1, 1])
    croqui = ffe.croqui_do_estribo(doc, real, 1.0, 2.0, 0.2, 0.4)
    # o C é o do estribo real, declarado no croqui (esquemático)
    assert croqui.esquematico and croqui.comprimento_cm == fdz.comprimento_cm(real)
    # o croqui é aberto (com os ganchos desenhados), não o retângulo fechado da ferramenta antiga
    assert not croqui.fechada and len(croqui.pontos) > 4
    xs, ys = [p[0] for p in croqui.pontos], [p[1] for p in croqui.pontos]
    assert min(xs) >= 1.0 - 0.02 and min(ys) >= 2.0 - 0.02     # só a ponta do gancho passa um pouco
