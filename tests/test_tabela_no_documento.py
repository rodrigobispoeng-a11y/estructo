"""P.3g2: tabela de ferros e resumo de aço como objetos do documento, refeitos a cada mudança dos ferros."""
import math

import pytest

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import ferramentas_documento as fdoc
from estructo.desenho import relacao_ferros as rf
from estructo.desenho import tabela_aco as ta
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.ferro_desenho import Ferro


def _reto(marca=1, qtd=3):
    return Ferro(pontos=[(0.0, 0.0), (2.0, 0.0)], bitola=10.0, aco="50A", marca=marca, quantidade=qtd, tipo="reto")


def _doc():
    return dd.DocumentoDesenho(escala=50, objetos=[dd.ObjetoDesenho(ferro=_reto(), id="F")])


def _aplicar(doc, dif):
    cd.aplicar(doc, dif)
    return dif


def _tabela(doc):
    return next(o for o in doc.objetos if o.tabela is not None)


def _corpo(doc, o):
    rep = rf.desenho_do_objeto(o.tabela, doc, doc.escala)
    return [t.texto for t in rep.textos]


def test_ferramenta_poe_a_tabela_num_clique():
    doc = _doc()
    _aplicar(doc, fdoc.nova("Tabela de ferros").clicar(doc, [], (5.0, 3.0)))
    o = _tabela(doc)
    # pedido do Eng. Rodrigo (23/11/2026, «tabela + resumo»): a tabela de ferros sai com o resumo embaixo
    assert o.tabela == rf.TabelaFerros(tipo="tabela_resumo", origem=(5.0, 3.0))
    assert dd.validar(doc) == []
    _aplicar(doc, fdoc.nova("Resumo de aço").clicar(doc, [], (5.0, 1.0)))
    assert [o.tabela.tipo for o in doc.objetos if o.tabela is not None] == ["tabela_resumo", "resumo"]


def test_a_tabela_sai_dos_ferros_de_agora():
    # sempre atualizada: muda a quantidade do ferro, a tabela desenhada muda junto, sem comando na tabela
    doc = _doc()
    _aplicar(doc, fdoc.nova("Tabela de ferros").clicar(doc, [], (5.0, 3.0)))
    o = _tabela(doc)
    n = len(ta.TEXTOS_CABECALHO)
    assert ["50A", "1", "10", "3", "200", "600"] == _corpo(doc, o)[n:n + 6]
    assert "RESUMO DE AÇO" in _corpo(doc, o)[n + 6:]
    _aplicar(doc, cd.editar_ferro(doc, "F", quantidade=4))
    assert ["50A", "1", "10", "4", "200", "800"] == _corpo(doc, o)[n:n + 6]
    # a grade começa na origem (canto de cima à esquerda)
    rep = rf.desenho_do_objeto(o.tabela, doc, doc.escala)
    assert min(p[0] for l in rep.linhas for p in l.pontos) == pytest.approx(5.0)
    assert max(p[1] for l in rep.linhas for p in l.pontos) == pytest.approx(3.0)


def test_resumo_no_documento_usa_as_perdas_do_objeto():
    doc = _doc()
    doc.objetos.append(dd.ObjetoDesenho(tabela=rf.TabelaFerros(tipo="resumo", origem=(0.0, 0.0), perdas=0.0)))
    textos = _corpo(doc, doc.objetos[-1])
    # 6,00 m de ø10 × 0,6165 kg/m = 3,70 kg → 4 sem perdas; no modelo do escritório o total sai em dois textos
    assert "Peso Total        50A =" in textos and "4 kgf" in textos


def test_gravar_e_ler_com_a_tabela():
    doc = _doc()
    doc.objetos.append(dd.ObjetoDesenho(tabela=rf.TabelaFerros(tipo="resumo", origem=(1.0, 2.0), elemento="V1",
                                                               perdas=0.1)))
    lido = dd.de_dict(dd.para_dict(doc))
    assert lido.objetos[-1].tabela == rf.TabelaFerros(tipo="resumo", origem=(1.0, 2.0), elemento="V1", perdas=0.1)


@pytest.mark.parametrize("tabela, trecho", [
    (rf.TabelaFerros(tipo="outra"), "tipo"),
    (rf.TabelaFerros(origem=(math.nan, 0.0)), "origem"),
    (rf.TabelaFerros(tipo="resumo", perdas=1.5), "perdas"),
    (rf.TabelaFerros(elemento=3), "elemento"),
])
def test_tabela_invalida_e_recusada(tabela, trecho):
    doc = dd.DocumentoDesenho(objetos=[dd.ObjetoDesenho(tabela=tabela)])
    assert any(trecho in e for e in dd.validar(doc))


def test_objeto_com_ferro_e_tabela_e_invalido():
    doc = dd.DocumentoDesenho(objetos=[dd.ObjetoDesenho(ferro=_reto(), tabela=rf.TabelaFerros())])
    assert any("um só" in e for e in dd.validar(doc))


def test_mover_copiar_rodar_e_grip_levam_so_a_origem():
    doc = _doc()
    _aplicar(doc, fdoc.nova("Tabela de ferros").clicar(doc, [], (5.0, 3.0)))
    t = _tabela(doc).id
    _aplicar(doc, cd.mover(doc, [t], 1.0, -1.0))
    assert _tabela(doc).tabela.origem == (6.0, 2.0)
    _aplicar(doc, cd.rodar(doc, [t], (0.0, 0.0), math.pi / 2))          # (6, 2) → (−2, 6); a tabela fica de pé
    assert _tabela(doc).tabela.origem == pytest.approx((-2.0, 6.0))
    _aplicar(doc, cd.mover_vertice(doc, t, 0, (1.0, 1.0)))
    assert _tabela(doc).tabela.origem == (1.0, 1.0)
    _aplicar(doc, cd.copiar(doc, [t], 0.0, -2.0))
    origens = [o.tabela.origem for o in doc.objetos if o.tabela is not None]
    assert origens == [(1.0, 1.0), (1.0, -1.0)]
    with pytest.raises(cd.ComandoRecusado):
        cd.mover_vertice(doc, t, 1, (0.0, 0.0))


def test_caixa_da_tabela_e_a_origem():
    o = dd.ObjetoDesenho(tabela=rf.TabelaFerros(origem=(2.0, 3.0)))
    assert dd.caixa_objeto(o) == (2.0, 3.0, 2.0, 3.0)
    assert dd.geometria(o) is None


def test_biblioteca_nao_leva_a_tabela():
    # D-147: o detalhe típico guarda primitivas, anotações e ferros; a tabela é da folha e fica de fora
    doc = _doc()
    doc.nome = "Detalhe com tabela"
    doc.objetos.append(dd.ObjetoDesenho(primitiva=Primitiva("Linha", [(0.0, 0.0), (1.0, 0.0)])))
    doc.objetos.append(dd.ObjetoDesenho(tabela=rf.TabelaFerros()))
    det = dd.para_detalhe(doc, "Gerais")
    assert len(det.ferros) == 1 and len(det.primitivas) == 1
    assert len(dd.de_detalhe(det).objetos) == 2


def test_caixa_da_tabela_desenhada():
    # modelo do escritório (tabela_aco): cabeçalho de 13,12 mm e 2 linhas de 3,5 mm (sem elemento, sem a faixa do
    # título) = 20,12 mm de altura e 110 mm de largura; na escala 1:50, × 0,05 m/mm
    doc = _doc()
    doc.objetos.append(dd.ObjetoDesenho(ferro=Ferro(pontos=[(0.0, 1.0), (1.0, 1.0)], bitola=8.0, marca=2)))
    t = rf.TabelaFerros(origem=(1.0, 2.0))
    x0, y0, x1, y1 = rf.caixa_do_objeto(t, doc, 50)
    assert (x0, y1) == pytest.approx((1.0, 2.0))
    assert x1 - x0 == pytest.approx(110.0 * 0.05)
    assert y1 - y0 == pytest.approx(20.12 * 0.05)
