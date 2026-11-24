"""Comportamento do ferro no editor de armaduras (pedidos do Eng. Rodrigo, 24/11/2026, manhã).

Oráculos à mão. Documento a 1:50: 1 mm de papel vale 0,05 m.
- Cota da ponta solta, desenhada como a do detalhe de viga: ferro N1 de (0; 0) a (3; 0) e face do pilar em x = 4.
  A cota vale 100. Com a ponta em x = 2,5 passa a 150: a chamada vai a x = 2,5 e a linha de cota vai de 2,41 a 4,09
  (passa 0,09 das chamadas). Com a ponta a menos de 1 cm da face (x = 3,996, 0,4 cm), a cota sai.
- Faixa de estribos da viga com L = 4,275 m, s = 16,5 cm e 26 posições (teto(4,275/0,165) = teto(25,9) = 26):
  - ponta arrastada 1 m para dentro: L = 3,275 e teto(19,85) = 20, com «(328)»;
  - espaçamento de 15 cm na janela: teto(4,275/0,15) = teto(28,5) = 29, com «C/15».
- Dois N2, um de cada lado (0 a 1 m e 5 a 6 m), com o rótulo do corte em x = 20: o Delete no da esquerda leva só ele e a
  chamada dele; o da direita e o rótulo do corte ficam.
- Juntar dois ferros alinhados com chamada em 2 linhas («2 N1 ø 10» e «C=100» 8,5 mm abaixo): as duas linhas saem. Um
  ferro de outra posição na mesma fila manda o ferro novo para a fila seguinte (9 mm = 0,45 m), para fora da peça.
- Viga calculada (caso de `test_juntar_ferros`, N2 = 2 ø 10 em cima): apagar o N2 tira as 2 barras ø 10 de cima do
  corte do meio do vão (2 → 0); inserir 2 ø 10 no mesmo trecho dá 4.
"""
from __future__ import annotations

import math

import pytest

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import ferramentas_ferro as ffe
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import pecas_do_ferro as pf
from estructo.desenho.ferro_desenho import Ferro
from estructo.desenho.fonte_romans import largura_do_texto
from estructo.modelo.elementos import DesenhoPlanta

MM = 0.05


def _texto(texto, x, y, conjunto="", angulo=0.0, nivel=221, altura=2.0, ident=None):
    o = dd.ObjetoDesenho(nivel, anotacao=DesenhoPlanta(tipo="Texto", pontos=[(x, y)], texto=texto,
                                                        altura_texto=altura, angulo=angulo), conjunto=conjunto)
    if ident:
        o.id = ident
    return o


def _linha(a, b, conjunto="", nivel=221, ident=None):
    from estructo.desenho.detalhes_tipicos import Primitiva
    o = dd.ObjetoDesenho(nivel, primitiva=Primitiva("Linha", [a, b]), conjunto=conjunto)
    if ident:
        o.id = ident
    return o


def _doc(objetos, tipo="armadura_viga"):
    return dd.DocumentoDesenho(tipo=tipo, nome="V1", escala=50, objetos=objetos,
                               niveis=[dd.NivelDesenho(220, "Armaduras"), dd.NivelDesenho(221, "Textos"),
                                       dd.NivelDesenho(229, "Textos de armação"), dd.NivelDesenho(236, "Cotas")])


# --- cota da ponta solta ---------------------------------------------------------------------------------------------
def _doc_cota():
    t = 0.15 * 0.5 ** 0.5
    objs = [dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(0.0, 0.0), (3.0, 0.0)], marca=1), id="F", conjunto="N1"),
            _linha((2.91, 0.2), (4.09, 0.2), "N1", 236, "L"),
            _linha((3.0, 0.05), (3.0, 0.29), "N1", ident="C"), _linha((4.0, 0.05), (4.0, 0.29), "N1", ident="K"),
            _linha((3.0 - t / 2, 0.2 - t / 2), (3.0 + t / 2, 0.2 + t / 2), "N1", ident="T1"),
            _linha((4.0 - t / 2, 0.2 - t / 2), (4.0 + t / 2, 0.2 + t / 2), "N1", ident="T2")]
    lt = largura_do_texto("100", 2.0) * MM
    objs.append(_texto("100", 3.5 - lt / 2, 0.06, "N1", ident="V"))
    return _doc(objs)


def test_cota_da_ponta_achada_pela_geometria():
    doc = _doc_cota()
    (cota,) = pf.cotas_das_pontas(doc, doc.objetos[0])
    assert (cota.linha.id, cota.chamada.id, cota.face.id, cota.texto.id) == ("L", "C", "K", "V")
    assert [o.id for o in cota.tiques] == ["T1"] and cota.t_face == pytest.approx(1.0)
    assert set(cota.todas(doc)) == {"L", "C", "K", "T1", "T2", "V"}


def test_cota_acompanha_a_ponta_arrastada():
    doc = _doc_cota()
    dif = cd.mover_vertice(doc, "F", 1, (2.5, 0.0))
    cd.aplicar(doc, dif)
    o = {x.id: x for x in doc.objetos}
    assert o["F"].ferro.pontos[1] == pytest.approx((2.5, 0.0))
    assert [p[0] for p in o["C"].primitiva.pontos] == pytest.approx([2.5, 2.5])
    assert [p[0] for p in o["L"].primitiva.pontos] == pytest.approx([2.41, 4.09])
    assert o["K"].primitiva.pontos == [(4.0, 0.05), (4.0, 0.29)]
    assert o["V"].anotacao.texto == "150"
    lt = largura_do_texto("150", 2.0) * MM
    assert o["V"].anotacao.pontos[0][0] == pytest.approx(3.25 - lt / 2)
    assert not dd.validar(doc)


def test_cota_sai_quando_a_ponta_chega_a_face():
    doc = _doc_cota()
    dif = cd.mover_vertice(doc, "F", 1, (3.996, 0.0))
    assert {e.id for e in dif.apagados} == {"L", "C", "K", "T1", "T2", "V"}


# --- faixa de estribos -----------------------------------------------------------------------------------------------
def _doc_faixa(forma_desenhada=True):
    f = Ferro(pontos=[(0.04, 0.95), (0.04, 0.07), (0.32, 0.07), (0.32, 0.95)], bitola=5.0, aco="60A", marca=9,
              tipo="estribo", faixa=[(0.1, 0.925), (4.375, 0.925), 0.165, 26], esquematico=True,
              forma_desenhada=forma_desenhada)
    objs = [dd.ObjetoDesenho(220, ferro=f, id="E", conjunto="N9")]
    x = 2.2375
    objs += [_texto("N9", x - 0.3, 1.03, "N9", ident="a"), _texto("C/16.5", x - 0.05, 1.03, "N9", ident="b"),
             _texto("26", x - 0.4, 0.75, "N9", ident="c"), _texto("ø 5", x - 0.15, 0.75, "N9", ident="d"),
             _texto("(428)", x + 0.15, 0.75, "N9", ident="e")]
    return _doc(objs)


def _textos(doc):
    return {o.id: o.anotacao.texto for o in doc.objetos if o.anotacao is not None}


def test_quantidade_e_textos_acompanham_o_comprimento_da_faixa():
    doc = _doc_faixa()
    n = len(doc.objetos[0].ferro.pontos)
    cd.aplicar(doc, cd.mover_vertice(doc, "E", n, (1.1, 0.925), alinhado=True))
    f = doc.objetos[0].ferro
    assert f.faixa[0] == pytest.approx((1.1, 0.925)) and f.faixa[2:] == [0.165, 20]
    assert _textos(doc) == {"a": "N9", "b": "C/16.5", "c": "20", "d": "ø 5", "e": "(328)"}
    # a linha de baixo fica centrada na faixa nova (meio em x = 2,7375)
    baixo = sorted((o for o in doc.objetos if o.id in "cde"), key=lambda o: o.anotacao.pontos[0][0])
    ini = baixo[0].anotacao.pontos[0][0]
    fim = baixo[-1].anotacao.pontos[0][0] + largura_do_texto("(328)", 2.0) * MM
    assert (ini + fim) / 2 == pytest.approx(2.7375)


def test_espacamento_na_janela_refaz_quantidade_e_textos():
    doc = _doc_faixa()
    f = doc.objetos[0].ferro
    cd.aplicar(doc, cd.editar_forma_ferro(doc, "E", faixa=[f.faixa[0], f.faixa[1], 0.15]))
    assert doc.objetos[0].ferro.faixa[2:] == [0.15, 29]
    assert _textos(doc) == {"a": "N9", "b": "C/15", "c": "29", "d": "ø 5", "e": "(428)"}


def test_estribo_sem_forma_so_tem_os_grips_da_faixa():
    doc = _doc_faixa(forma_desenhada=False)
    f = doc.objetos[0].ferro
    assert fdz.grips_escondidos(f) == {0, 1, 2, 3}
    assert not fdz.desliza_na_faixa(f)                     # sem grip do meio do corpo escondido
    assert fdz.direcao_da_distribuicao(f) == pytest.approx((1.0, 0.0))
    assert fdz.grips_escondidos(_doc_faixa().objetos[0].ferro) == set()


# --- Delete com a mesma posição em dois ferros -------------------------------------------------------------------------
def test_delete_leva_so_o_ferro_escolhido_e_a_chamada_dele():
    doc = _doc([dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(0.0, 0.0), (1.0, 0.0)], marca=2), id="E", conjunto="N2"),
                _texto("2 N2 ø 10", 0.2, -0.3, "N2", ident="tE"),
                dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(5.0, 0.0), (6.0, 0.0)], marca=2), id="D", conjunto="N2"),
                _texto("2 N2 ø 10", 5.2, -0.3, "N2", ident="tD"),
                _texto("2 ø 10", 20.0, 0.0, "N2", ident="corte")])
    assert cd.membros_do_conjunto(doc, ["E"]) == ["E", "tE"]
    # sem o outro ferro, a posição inteira sai, como antes
    doc.objetos = [o for o in doc.objetos if o.id not in ("D", "tD")]
    assert cd.membros_do_conjunto(doc, ["E"]) == ["E", "tE", "corte"]


def test_delete_sem_conjunto_leva_a_chamada_inteira_e_o_valor_do_croqui():
    """Documento gravado sem o conjunto: só «N3» tem a posição. O resto da chamada (a mesma linha e a de baixo) e o
    «14» encostado no croqui (2 mm) saem; o «300» da cota do pé-direito, longe, fica."""
    g = dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(1.0, 1.0), (1.0, 1.4)], marca=3, tipo="reto"), id="G")
    objs = [g, _texto("14", 0.9, 1.1, angulo=math.pi / 2, ident="v"), _texto("1x36", 1.2, 1.0, angulo=math.pi / 2, ident="q"),
            _texto("N3", 1.2, 1.0 + largura_do_texto("1x36", 2.0) * MM + 0.05, angulo=math.pi / 2, ident="n"),
            _texto("C/8", 1.3, 1.0, angulo=math.pi / 2, ident="s"), _texto("300", 2.5, 1.0, angulo=math.pi / 2, ident="pd")]
    doc = _doc(objs, tipo="armadura_pilar")
    doc.aplicacao = {"objetos": [o.id for o in objs]}
    assert set(cd.membros_do_conjunto(doc, ["G"])) == {"G", "v", "q", "n", "s"}


# --- textos de outros ferros não andam ---------------------------------------------------------------------------------
def test_grip_no_pilar_nao_desloca_a_barra_nem_textos_alheios():
    """Barra do pilar esticada até a vertical da barra do lance de cima: fica na mesma vertical (não há filas no
    pilar) e o «288» do pé-direito, centrado nela mas sem conjunto, não anda."""
    lt = largura_do_texto("288", 2.0) * MM
    doc = _doc([dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(2.0, 0.0), (2.0, 3.0)], marca=4), id="A", conjunto="N4"),
                dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(2.0, 3.0), (2.0, 6.0)], marca=5), id="B", conjunto="N5"),
                _texto("288", 1.7, 1.5 - lt / 2, angulo=math.pi / 2, ident="pd")], tipo="armadura_pilar")
    dif = cd.mover_vertice(doc, "A", 1, (2.0, 4.0), alinhado=True)
    assert [e.id for e in dif.alterados] == ["A"]
    assert dif.alterados[0].depois.ferro.pontos == [(2.0, 0.0), (2.0, 4.0)]


# --- juntar ------------------------------------------------------------------------------------------------------------
def test_juntar_tira_as_duas_linhas_da_chamada_e_vai_para_fila_livre():
    a = dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(0.0, 0.0), (2.0, 0.0)], marca=1), id="A", conjunto="N1")
    b = dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(3.0, 0.0), (5.0, 0.0)], marca=2), id="B", conjunto="N2")
    c = dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(1.0, 0.0), (1.5, 0.0)], marca=3), id="C", conjunto="N3")
    w = largura_do_texto("2 N2 ø 10", 2.0) * MM
    objs = [a, b, c, _texto("2 N1 ø 10", 0.5, -0.275, "N1", ident="a1"), _texto("C=100", 0.6, -0.425, "N1", ident="a2"),
            _texto("2 N2 ø 10", 4.0 - w / 2, -0.275, "N2", ident="b1"),
            _texto("C=100", 3.7, -0.425, "N2", ident="b2")]
    doc = _doc(objs)
    doc.aplicacao = {"elevacao_topo": 1.0}                # tudo abaixo do topo: positivos
    dif = ffe.juntar_no_documento(doc, "A", "B", True)
    assert {e.id for e in dif.apagados} == {"B", "a1", "a2", "b1", "b2"}
    novo = next(e.depois for e in dif.alterados if e.id == "A")
    # o N3 ocupa a fila de x 1 a 1,5: o ferro novo desce uma fila (positivo: para fora, para baixo)
    assert novo.ferro.pontos == [pytest.approx((0.0, -0.45)), pytest.approx((5.0, -0.45))]


# --- viga calculada: apagar e inserir mudam a seção --------------------------------------------------------------------
def test_apagar_e_inserir_na_viga_mudam_o_corte():
    from estructo.vigas import armacao as am
    from estructo.vigas import juncao

    from test_juntar_ferros import _processado
    vp = _processado()
    n2 = next(b for b in vp.armacao.barras if b.face == am.SUPERIOR and b.phi == 10)

    def de_cima_phi10(v):
        meio = min(am.cortes(v.armacao, v.dimensionamento), key=lambda c: abs(c.s - (n2.s0 + n2.s1) / 2))
        return sum(1 for p in meio.barras if p.phi == 10 and p.y > meio.h / 2)
    sem = _processado([juncao.especificacao_apagar(am.SUPERIOR, (n2.s0, n2.s1, 10.0))])
    assert len(sem.armacao.barras) == len(vp.armacao.barras) - 1
    com = _processado([juncao.especificacao_inserir(am.SUPERIOR, n2.s0, n2.s1, 10.0, 2)])
    assert len(com.armacao.barras) == len(vp.armacao.barras) + 1
    assert (de_cima_phi10(vp), de_cima_phi10(sem), de_cima_phi10(com)) == (2, 0, 4)
    with pytest.raises(ValueError):
        juncao.especificacao_inserir(am.PELE, 0.0, 1.0, 10.0, 2)


def test_edicoes_novas_validas_no_modelo():
    from estructo.modelo import elementos as el
    from estructo.vigas import armacao as am
    from estructo.vigas import juncao

    from test_juntar_ferros import caso
    _proj, _ed, _ter, v = caso(q=20.0)
    v.edicoes_armadura = [juncao.especificacao_apagar(am.SUPERIOR, (0.8, 4.2, 10.0)),
                          juncao.especificacao_inserir(am.INFERIOR, 0.5, 4.5, 12.5, 2, 0.0, 15.0)]
    assert not [p for p in el.validar_viga(v, "v") if "edicoes_armadura" in p.caminho]


# --- no editor -------------------------------------------------------------------------------------------------------
@pytest.fixture
def janela(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def test_delete_na_viga_calculada_vai_para_a_armacao(janela, qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto

    from test_juntar_ferros import caso
    proj, ed, _ter, v = caso(q=20.0)
    janela.definir_projeto(proj)
    janela.detalhar_elementos(("vigas",))
    doc = next(d for d in ed.documentos if d.tipo == "armadura_viga")
    ed_j = JanelaDocumentoProjeto(doc, janela, projeto=proj, edificio=ed)
    qtbot.addWidget(ed_j)
    topo = doc.aplicacao["elevacao_topo"]

    def de_cima(d):
        return sorted(o.ferro.bitola for o in d.objetos if o.ferro is not None and o.ferro.tipo == "reto"
                      and min(p[1] for p in o.ferro.pontos) > topo)
    n2 = next(o for o in ed_j.vista.doc.objetos if o.ferro is not None and o.ferro.tipo == "reto"
              and o.ferro.bitola == 10 and min(p[1] for p in o.ferro.pontos) > topo)
    texto = next(o for o in ed_j.vista.doc.objetos if o.anotacao is not None)
    assert not ed_j.apagar_na_viga([texto.id])               # texto: o Delete de sempre
    assert ed_j.vista.ao_apagar([n2.id])
    assert [e["modo"] for e in ed_j.juntar_pedido] == ["apagar"]
    antes = de_cima(doc)
    janela.confirmar_detalhar = lambda texto: True
    assert janela.aplicar_edicao_armadura(ed, doc, ed_j.juntar_pedido)
    assert len(v.edicoes_armadura) == 1
    depois = next(d for d in ed.documentos if d.id == doc.id)
    assert 10.0 in antes and 10.0 not in de_cima(depois)


# --- varredura automática em todos os editores (24/11/2026, «revisão geral no comportamento do ferro inteligente») ---
def test_faixa_do_pilar_refaz_a_chamada_comum_do_estribo_e_do_grampo():
    """No pilar o estribo e o grampo têm uma chamada só («N2 N3 / 24 ø 5 C/12», conjunto N2|N3), vertical ao lado da
    faixa. A faixa de 2,88 m tem 24 = 2,88/0,12 estribos; encurtada para 2,16 m, 2,16/0,12 = 18. O «N3» do grampo
    fica como está, e a faixa do grampo, sobre a do estribo, vai junto."""
    f = Ferro(pontos=[(0.0, 0.0), (0.3, 0.0), (0.3, 0.3), (0.0, 0.3)], bitola=5.0, aco="60A", marca=2,
              tipo="estribo", uso="estribo", faixa=[(2.9, 14.52), (2.9, 17.40), 0.12, 24])
    g = Ferro(pontos=[(0.0, 0.15), (0.3, 0.15)], bitola=5.0, aco="60A", marca=3, tipo="grampo", uso="estribo",
              faixa=[(2.9, 14.52), (2.9, 17.40), 0.12, 24])
    objs = [dd.ObjetoDesenho(220, ferro=f, id="E", conjunto="N2"), dd.ObjetoDesenho(220, ferro=g, id="G", conjunto="N3")]
    meia = math.pi / 2
    objs += [_texto("N2", 2.94, 15.8, "N2|N3", meia, ident="n2"), _texto("N3", 2.94, 16.0, "N2|N3", meia, ident="n3"),
             _texto("24", 3.01, 15.6, "N2|N3", meia, ident="q"), _texto("ø 5", 3.01, 15.8, "N2|N3", meia, ident="b"),
             _texto("C/12", 3.01, 16.0, "N2|N3", meia, ident="s")]
    doc = _doc(objs, tipo="armadura_pilar")
    doc.escala = 35
    n = len(f.pontos)
    cd.aplicar(doc, cd.mover_vertice(doc, "E", n + 1, (2.9, 16.68)))
    novo = doc.objetos[0].ferro.faixa[3]
    assert novo == 18
    t = _textos(doc)
    assert t["n2"] == "N2" and t["n3"] == "N3" and t["q"] == "18" and t["s"] == "C/12"
    # o grampo da mesma chamada acompanha a faixa do estribo
    assert next(o for o in doc.objetos if o.id == "G").ferro.faixa == [(2.9, 14.52), (2.9, 16.68), 0.12, 18]


def test_faixa_refaz_a_chamada_inteira_longe_dela():
    """Bloco: a chamada do estribo é um texto só no corte, longe da faixa («4 N1 C/15»)."""
    f = Ferro(pontos=[(0.0, 0.0), (0.3, 0.0), (0.3, 0.3), (0.0, 0.3)], bitola=8.0, marca=1, tipo="estribo",
              uso="estribo", faixa=[(-1.0, -2.1), (-1.0, -1.5), 0.15, 4])
    doc = _doc([dd.ObjetoDesenho(220, ferro=f, id="E", conjunto="N1"),
                _texto("4 N1 C/15", 1.45, -2.0, "N1", math.pi / 2, ident="c"),
                _texto("4 N2 C/15", 1.65, -2.0, "N2", math.pi / 2, ident="outro")], tipo="armadura_fundacao")
    cd.aplicar(doc, cd.mover_vertice(doc, "E", len(f.pontos) + 1, (-1.0, -1.8)))
    q = doc.objetos[0].ferro.faixa[3]
    assert q < 4 and _textos(doc)["c"] == f"{q} N1 C/15" and _textos(doc)["outro"] == "4 N2 C/15"


def test_grip_na_laje_nao_leva_o_nome_da_laje():
    """Na laje a chamada é do próprio ferro e o texto solto no meio da barra é o nome da laje («L3»): não anda."""
    doc = _doc([dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(0.0, 0.0), (4.0, 0.0)], marca=4), id="A"),
                _texto("L3", 2.0 - largura_do_texto("L3", 2.0) * MM / 2, 0.1, ident="nome")], tipo="armadura_laje")
    doc.aplicacao = {"tipo": "laje"}
    dif = cd.mover_vertice(doc, "A", 1, (5.0, 0.0), alinhado=True)
    assert [e.id for e in dif.alterados] == ["A"]


def test_juntar_no_pilar_renomeia_a_chamada_da_secao():
    """Juntar o N3 ao N1: a chamada que fica na seção («4 N3 ø 12.5», longe das barras) passa a dizer N1."""
    a = dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(2.0, -1.0), (2.0, 0.5)], bitola=12.5, marca=1), id="A",
                         conjunto="N1")
    b = dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(2.0, 0.0), (2.0, 3.5)], bitola=12.5, marca=3), id="B",
                         conjunto="N3")
    doc = _doc([a, b, _texto("4 N3 ø 12.5", 8.0, 1.0, "N3", ident="sec")], tipo="armadura_pilar")
    cd.aplicar(doc, ffe.juntar_no_documento(doc, "A", "B", False))
    sec = next(o for o in doc.objetos if o.id == "sec")
    assert sec.anotacao.texto == "4 N1 ø 12.5" and sec.conjunto == "N1"


def test_juntar_bitolas_de_acos_diferentes_fica_valido():
    """Laje: ø 5 (CA-60) com ø 6.3 (CA-50): o ferro novo tem a bitola maior e o aço dela (ø 6.3 não existe no 60A)."""
    a = dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(0.0, 0.0), (2.0, 0.0)], bitola=5.0, aco="60A", marca=2), id="A")
    b = dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(2.5, 0.0), (4.0, 0.0)], bitola=6.3, aco="50A", marca=6), id="B")
    doc = _doc([a, b], tipo="armadura_laje")
    cd.aplicar(doc, ffe.juntar_no_documento(doc, "A", "B", False))
    f = doc.objetos[0].ferro
    assert (f.bitola, f.aco) == (6.3, "50A") and dd.validar(doc) == []


def test_detalhe_do_furo_da_viga_e_de_conjuntos():
    """Det. F1 e Corte F1 da viga: as barras, os croquis e as chamadas do reforço do furo são do conjunto deles (o
    grip na barra do furo levava as cotas «10 15 10» do furo)."""
    from test_vigas_v6c4b2_furos_pecas import _caso

    from estructo.aplicacoes import viga_desenho as vd
    res, arm = _caso()
    doc = vd.documento(res, arm)
    assert all(o.conjunto for o in doc.objetos if o.ferro is not None)
    chamadas = [o for o in doc.objetos if o.anotacao is not None and o.anotacao.texto
                and o.anotacao.texto.startswith("C=")]
    assert chamadas and all(o.conjunto for o in chamadas)


# --- o «C=» acompanha a barra esticada (pedido do Eng. Rodrigo, 24/11/2026: «isso deve ser corrigido») ---------------
def test_c_da_viga_acompanha_a_barra_esticada():
    """Croqui esquemático da viga com o C da aplicação (481): esticada 0,50 m pelo grip, C = 481 + 50 = 531 no ferro
    e no texto dele; o «C=481» do outro N3, mais perto do outro ferro, fica."""
    def n3(y, ident):
        return dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(7.0, y), (11.8, y)], bitola=16.0, marca=3, tipo="reto",
                                                 comprimento_cm=481, esquematico=True), id=ident, conjunto="N3")
    doc = _doc([n3(3.475, "A"), _texto("C=481", 9.7, 3.3, "N3", ident="ca"),
                n3(1.0, "B"), _texto("C=481", 9.7, 0.82, "N3", ident="cb")])
    cd.aplicar(doc, cd.mover_vertice(doc, "A", 1, (12.3, 3.475), alinhado=True))
    assert doc.objetos[0].ferro.comprimento_cm == 531
    assert _textos(doc) == {"ca": "C=531", "cb": "C=481"}


def test_c_do_pilar_acompanha_a_barra_esticada():
    """Pilar (C pela geometria): barra de 3,28 m esticada 0,30 m → «6 N5 ø 10 C=358»."""
    doc = _doc([dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(2.485, 14.52), (2.485, 17.80)], bitola=10.0, marca=5,
                                                  tipo="reto"), id="A", conjunto="N5"),
                _texto("6 N5 ø 10 C=328", 2.6, 15.0, "N5", math.pi / 2, ident="t")], tipo="armadura_pilar")
    cd.aplicar(doc, cd.mover_vertice(doc, "A", 1, (2.485, 18.10), alinhado=True))
    assert _textos(doc)["t"] == "6 N5 ø 10 C=358"
