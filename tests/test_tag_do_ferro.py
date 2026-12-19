"""Pedido do Eng. Rodrigo (23/11/2026 19h47–19h48): «botão de TAG que insere a descrição do ferro com linha de
chamada», «no mesmo estilo de texto com chamada mas ao invés de texto é a descrição do ferro», «a origem da seta é o
próprio ferro» e «dois cliques em um trecho do texto faz com que o texto à direita do clique caia para a segunda linha
centralizado».

Oráculo à mão: ferro N2 ø 5 de (0; 0) a (5; 0) com faixa C/12 e 18 barras, formato do escritório: descrição
«18 N2 ø 5 C/12 C=500». Clique em (2; 0,03): a seta nasce no eixo, em (2; 0). Texto à direita da chamada a partir de
x = 3 + (2 + 1) mm × 0,05 = 3,15 (escala 1:50). Dois cliques sobre o «C/12» quebram antes dele."""
from __future__ import annotations

import pytest

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import ferramentas_ferro as ff
from estructo.desenho.ferro_desenho import FORMATO_ESCRITORIO, Ferro
from estructo.desenho.fonte_romans import largura_do_texto


def _doc():
    f = Ferro(pontos=[(0.0, 0.0), (5.0, 0.0)], bitola=5.0, aco="60A", marca=2,
              faixa=[(1.0, -1.0), (1.0, 1.0), 0.12, 18])
    doc = dd.DocumentoDesenho(niveis=[dd.NivelDesenho(9, "Armaduras"), dd.NivelDesenho(229, "Textos de armação")],
                              objetos=[dd.ObjetoDesenho(9, ferro=f, id="F", conjunto="N2")])
    doc.escala = 50
    doc.aplicacao = {"tipo": "viga", "objetos": ["F"], "formato": FORMATO_ESCRITORIO}
    return doc



def _criar_tag(doc):
    from estructo.desenho.ferramentas_ferro import FERRAMENTAS_FERRO as FERRAMENTAS
    t = FERRAMENTAS["Tag do ferro"](9)
    t.pontos.append((2.0, 0.03))
    assert t._depois_do_clique(doc, []) is None
    assert t.pontos[0] == pytest.approx((2.0, 0.0))                 # a seta nasce no próprio ferro
    t.pontos.append((3.0, 1.0))
    cd.aplicar(doc, t._depois_do_clique(doc, []))
    return doc.objetos[-1]


def test_tag_com_a_descricao_e_a_seta_no_ferro():
    doc = _doc()
    o = _criar_tag(doc)
    an = o.anotacao
    assert an.tipo == "Chamada" and an.estilo == "ferro" and an.texto == "18 N2 ø 5 C/12 C=500"
    assert an.pontos[0] == pytest.approx((2.0, 0.0)) and an.pontos[1] == pytest.approx((3.0, 1.0))
    assert o.nivel == 229 and o.conjunto == "N2"
    cd.aplicar(doc, cd.apagar_conjunto(doc, ["F"]))                   # sai junto com o ferro
    assert doc.objetos == []


def test_clique_fora_do_ferro_recusa():
    from estructo.desenho.ferramentas_ferro import FERRAMENTAS_FERRO as FERRAMENTAS
    t = FERRAMENTAS["Tag do ferro"](9)
    t.pontos.append((2.0, 1.0))
    with pytest.raises(cd.ComandoRecusado):
        t._depois_do_clique(_doc(), [])


def test_dois_cliques_quebram_a_linha_e_de_novo_juntam():
    doc = _doc()
    o = _criar_tag(doc)
    texto = o.anotacao.texto
    mm = 0.05
    x0 = 3.0 + 3.0 * mm
    k = texto.index("C/12")
    x = x0 + (largura_do_texto(texto[:k], 2.5) + 0.3 * largura_do_texto("C/12", 2.5)) * mm
    alt = o.anotacao.altura_texto
    x = x0 + (largura_do_texto(texto[:k], alt) + 0.3 * largura_do_texto("C/12", alt)) * mm
    cd.aplicar(doc, ff.quebrar_tag_no_ponto(doc, o.id, (x, 1.0)))
    assert doc.objetos[-1].anotacao.texto == "18 N2 ø 5\nC/12 C=500"
    cd.aplicar(doc, ff.quebrar_tag_no_ponto(doc, o.id, (x0, 1.0)))
    assert doc.objetos[-1].anotacao.texto == "18 N2 ø 5 C/12 C=500"


def test_constantes_da_chamada_iguais_as_da_tela():
    from estructo_ui.desenho2d.anotacoes import CHAMADA_MM
    assert (ff.PATAMAR_CHAMADA_MM, ff.FOLGA_CHAMADA_MM) == (CHAMADA_MM["patamar"], CHAMADA_MM["folga"])


def test_tag_na_tela_com_duas_linhas_centradas(qtbot):
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    doc = _doc()
    o = _criar_tag(doc)
    cd.aplicar(doc, cd.editar_anotacao(doc, o.id, texto="18 N2 ø 5\nC/12 C=500"))
    v = VistaDocumento(doc)
    qtbot.addWidget(v)
    # IU.F134: todo TextoCad tem `centrar_linhas` (propriedade, False por padrão): o da tag tem as duas linhas
    textos = [i for i in v.cena.items() if hasattr(i, "centrar_linhas") and "\n" in i.text()]
    assert textos and all(t.centrar_linhas for t in textos)


def test_tag_vai_para_o_dxf_com_seta_patamar_e_linhas_centradas():
    """A TAG sai na prancha (DXF e, pela folha, PDF): oráculo à mão, escala 1:50 (1 mm de papel = 0,05 m) e unidade
    m. Patamar de (3; 1) a (3 + 2 × 0,05; 1) = (3,10; 1); seta cheia com a ponta em (2; 0). Duas linhas, altura h:
    alinhadas pelo centro em x = 3,15 + (maior largura) / 2, a 1ª acima e a 2ª abaixo do patamar."""
    from estructo.desenho import dxf_documento as dx
    doc = _doc()
    an = _criar_tag(doc)
    an.anotacao.texto = "18 N2 ø 5\nC/12 C=500"
    dxf, _rel = dx.exportar(doc, unidade="m")
    msp = dxf.modelspace()
    textos = {e.dxf.text: e for e in msp.query("TEXT")}
    assert set(textos) >= {"18 N2 ø 5", "C/12 C=500"}
    h_mm = an.anotacao.altura_texto
    larg = max(largura_do_texto(t, h_mm) for t in ("18 N2 ø 5", "C/12 C=500")) * 0.05
    for t in ("18 N2 ø 5", "C/12 C=500"):
        assert textos[t].dxf.align_point[0] == pytest.approx(3.15 + larg / 2)
    assert textos["18 N2 ø 5"].dxf.align_point[1] > 1.0 > textos["C/12 C=500"].dxf.align_point[1]
    linhas = [((e.dxf.start[0], e.dxf.start[1]), (e.dxf.end[0], e.dxf.end[1])) for e in msp.query("LINE")]
    assert any(s == pytest.approx((3.10, 1.0)) and f == pytest.approx((3.0, 1.0)) for s, f in linhas)  # patamar
    setas = [e for e in msp.query("LWPOLYLINE") if e.closed]
    assert any(tuple(p[:2]) == pytest.approx((2.0, 0.0)) for s in setas for p in s.get_points())        # seta no ferro


def test_apagar_so_a_tag_deixa_o_ferro():
    """Pedido do Eng. Rodrigo (17/12/2026 8h39 Cuiabá): «apagar uma tag inteligente também está apagando o ferro; ao
    selecionar a tag e apagar, somente a tag deve ser apagada». Oráculo: o documento volta a ter só o ferro F; a tag
    continua no conjunto (apagar o ferro ainda a leva, teste acima)."""
    for estilo in ("ferro", "tag"):                 # «Tag do ferro» e «Tag inteligente»
        doc = _doc()
        tag = _criar_tag(doc)
        tag.anotacao.estilo = estilo
        cd.aplicar(doc, cd.apagar_e_renumerar(doc, [tag.id]))
        assert [o.id for o in doc.objetos] == ["F"]     # (a numeração fechada faz do N2 único o N1, como sempre)


def test_apagar_a_tag_e_o_ferro_juntos_leva_tudo():
    doc = _doc()
    tag = _criar_tag(doc)
    cd.aplicar(doc, cd.apagar_conjunto(doc, [tag.id, "F"]))
    assert doc.objetos == []
