"""Pedido do Eng. Rodrigo (23/11/2026 12h58): botão «Duplicar ferro». Oráculo à mão: N1 (posições já usadas: N1 e N3)
de (0; 0) a (2; 0) com as palavras «2», «N1», «ø 10» centradas acima, duplicado de (0; −0,5): a cópia é N4 (maior
N + 1), de (0; −0,5) a (2; −0,5), sem vínculo, e a chamada vem junto 0,5 abaixo, com «N4» no lugar de «N1»."""
from __future__ import annotations

import pytest

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import ferramentas_documento as fd
from estructo.desenho.ferro_desenho import Ferro
from estructo.desenho.fonte_romans import largura_do_texto
from estructo.modelo.elementos import DesenhoPlanta


def _doc():
    mm = 0.05
    palavras = ["2", "N1", "ø 10"]
    larguras = [largura_do_texto(p, 2.0) * mm for p in palavras]
    vao = 1.0 * mm
    total = sum(larguras) + vao * 2
    x = 1.0 - total / 2
    objs = [dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(0.0, 0.0), (2.0, 0.0)], marca=1), id="N1"),
            dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(0.0, 3.0), (2.0, 3.0)], marca=3), id="N3")]
    for p, w in zip(palavras, larguras):
        objs.append(dd.ObjetoDesenho(229, anotacao=DesenhoPlanta(tipo="Texto", pontos=[(x, 0.05)], texto=p,
                                                                 altura_texto=2.0)))
        x += w + vao
    doc = dd.DocumentoDesenho(objetos=objs, niveis=[dd.NivelDesenho(220, "Armaduras"),
                                                    dd.NivelDesenho(229, "Textos de armação")])
    doc.escala = 50
    return doc


def test_duplicar_ferro_com_posicao_nova_e_chamada():
    doc = _doc()
    t = fd.FERRAMENTAS["Duplicar ferro"]()
    assert t.clicar(doc, ["N1"], (0.0, 0.0)) is None
    dif = t.clicar(doc, ["N1"], (0.0, -0.5))
    cd.aplicar(doc, dif)
    novo = next(o for o in doc.objetos if o.ferro is not None and o.ferro.marca == 4)
    assert [v for q in novo.ferro.pontos for v in q] == pytest.approx([0, -0.5, 2, -0.5])
    assert novo.ferro.vinculo == ""
    textos = sorted((o.anotacao.texto, round(o.anotacao.pontos[0][1], 6)) for o in doc.objetos
                    if o.anotacao is not None and o.anotacao.pontos[0][1] < 0)
    assert textos == [("2", -0.45), ("N4", -0.45), ("ø 10", -0.45)]
    with pytest.raises(cd.ComandoRecusado):
        cd.duplicar_ferros(doc, [], 0, 1)


def test_duplicar_na_viga_entra_na_armacao_e_na_secao():
    """Pedido de 13h00: na viga, a cópia entra na armação (outra barra igual, mesma forma e mesmo N) e o corte a
    acomoda. Oráculo: a V1 de teste tem N2 = 2 ø 10 em cima; com a cópia, o corte do meio do vão passa de 2 a 4 barras
    ø 10 em cima, e a armação de 5 a 6 barras longitudinais."""
    from estructo.vigas import armacao as am
    from estructo.vigas import juncao
    from test_juntar_ferros import _processado
    vp = _processado()
    n2 = next(b for b in vp.armacao.barras if b.face == am.SUPERIOR and b.phi == 10)
    e = juncao.especificacao_duplicar(am.SUPERIOR, (n2.s0, n2.s1, 10.0))
    vp2 = _processado([e])
    assert len(vp2.armacao.barras) == len(vp.armacao.barras) + 1
    copias = [b for b in vp2.armacao.barras if b.face == am.SUPERIOR and b.phi == 10]
    assert len(copias) == 2 and len({vp2.armacao.marca(b) for b in copias}) == 1

    def de_cima_phi10(v):
        meio = min(am.cortes(v.armacao, v.dimensionamento), key=lambda c: abs(c.s - (n2.s0 + n2.s1) / 2))
        return sum(1 for p in meio.barras if p.phi == 10 and p.y > meio.h / 2)
    assert (de_cima_phi10(vp), de_cima_phi10(vp2)) == (2, 4)


def test_menu_duplicar_fora_da_viga(qtbot):
    """Fora da viga: a cópia vai uma fila para baixo (9 mm de papel = 0,45 m em 1:50), com a posição nova N4."""
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    doc = _doc()
    j = JanelaDocumentoProjeto(doc, None)
    qtbot.addWidget(j)
    acoes = dict(j.vista.acoes_de_contexto("N1"))
    acoes["Duplicar"]()
    novo = next(o for o in j.vista.doc.objetos if o.ferro is not None and o.ferro.marca == 4)
    assert [v for q in novo.ferro.pontos for v in q] == pytest.approx([0, -0.45, 2, -0.45])
