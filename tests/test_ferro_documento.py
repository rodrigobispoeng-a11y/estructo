"""P.3d1: o ferro como objeto do documento de desenho e do detalhe típico: dado, validação, gravação, caixa,
transformações (mover, rodar, espelhar, escalar, estender, vértice) pelos comandos com desfazer, e a ida e volta da
biblioteca. Oráculos: coordenadas e comprimentos calculados à mão em cada teste."""
import math

import pytest

from estructo.desenho import barra as br
from estructo.desenho import comandos_documento as cd
from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fd


def _l():
    return fd.Ferro(pontos=[(0.0, 0.0), (1.0, 0.0), (1.0, 0.5)], bitola=10.0, aco="50A", marca=1)


def test_ferro_valido_e_barra():
    f = _l()
    assert fd.validar_ferro(f) == []
    b = fd.barra_de(f)
    assert br.comprimento(b, "externas") == pytest.approx(1.51)
    assert fd.quantidade_total(f) == 1
    e = fd.Ferro(pontos=[(0, 0), (0.2, 0), (0.2, 0.5), (0, 0.5)], bitola=5.0, aco="60A", uso="estribo", fechada=True,
                 marca=3, faixa=[[0.0, 0.0], [0.0, 1.44], 0.18], tipo="estribo")
    assert fd.validar_ferro(e) == []
    assert fd.quantidade_total(e) == 9                      # 1,44/0,18 = 8 → 9


@pytest.mark.parametrize("mudar", [
    dict(bitola=11.0), dict(aco="25A"), dict(pontos=[(0, 0)]), dict(marca=0), dict(marca=True), dict(quantidade=0),
    dict(tipo="outro"), dict(faixa=[[0, 0], [1, 0]]), dict(faixa=[[0, 0], [1, 0], -0.1]), dict(pino=-3.0),
])
def test_ferro_invalido(mudar):
    f = _l()
    for k, v in mudar.items():
        setattr(f, k, v)
    assert fd.validar_ferro(f)


def _doc_com_ferro():
    doc = dd.DocumentoDesenho(nome="D")
    doc.objetos.append(dd.ObjetoDesenho(ferro=_l()))
    return doc


def test_documento_valida_grava_e_le():
    doc = _doc_com_ferro()
    assert dd.validar(doc) == []
    volta = dd.de_dict(dd.para_dict(doc))
    assert volta.objetos[0].ferro == doc.objetos[0].ferro
    assert dd.caixa_objeto(doc.objetos[0]) == pytest.approx((0.0, 0.0, 1.0, 0.5))
    # dois conteúdos no mesmo objeto é erro
    doc.objetos[0].primitiva = dt.Primitiva("Linha", [(0, 0), (1, 1)])
    assert dd.validar(doc)


def test_caixa_com_faixa():
    o = dd.ObjetoDesenho(ferro=fd.Ferro(pontos=[(0, 0), (0.2, 0)], bitola=8.0, faixa=[[0.5, -1.0], [0.5, 2.0], 0.2]))
    assert dd.caixa_objeto(o) == pytest.approx((0.0, -1.0, 0.5, 2.0))
    d = dt.DetalheTipico(nome="F", ferros=[o.ferro])
    assert dt.caixa(d) == pytest.approx((0.0, -1.0, 0.5, 2.0))
    assert fd.caixa(fd.Ferro(pontos=5)) is None


def _aplicar(doc, dif):
    cd.aplicar(doc, dif)
    return doc.objetos[0].ferro


def test_mover_rodar_espelhar_escalar():
    doc = _doc_com_ferro()
    ident = doc.objetos[0].id
    f = _aplicar(doc, cd.mover(doc, [ident], 2.0, 1.0))
    assert f.pontos == [(2.0, 1.0), (3.0, 1.0), (3.0, 1.5)]
    # rodar 90° em volta de (2, 1): (x, y) → (2 − (y − 1), 1 + (x − 2))
    f = _aplicar(doc, cd.rodar(doc, [ident], (2.0, 1.0), math.pi / 2))
    assert [tuple(round(c, 12) for c in p) for p in f.pontos] == [(2.0, 1.0), (2.0, 2.0), (1.5, 2.0)]
    # espelhar (apagando o original) pela reta x = 2: (x, y) → (4 − x, y)
    f = _aplicar(doc, cd.espelhar(doc, [ident], (2.0, 0.0), (2.0, 1.0), apagar_originais=True))
    assert [tuple(round(c, 12) for c in p) for p in f.pontos] == [(2.0, 1.0), (2.0, 2.0), (2.5, 2.0)]
    # escalar 2× em volta de (2, 1): a geometria dobra, a bitola fica
    f = _aplicar(doc, cd.escalar(doc, [ident], (2.0, 1.0), 2.0))
    assert [tuple(round(c, 12) for c in p) for p in f.pontos] == [(2.0, 1.0), (2.0, 3.0), (3.0, 3.0)]
    assert f.bitola == 10.0


def test_faixa_anda_junto_e_copiar():
    doc = dd.DocumentoDesenho(nome="D")
    doc.objetos.append(dd.ObjetoDesenho(ferro=fd.Ferro(pontos=[(0, 0), (0.2, 0)], bitola=8.0,
                                                       faixa=[[0.0, 0.0], [0.0, 1.0], 0.2])))
    ident = doc.objetos[0].id
    f = _aplicar(doc, cd.mover(doc, [ident], 1.0, 0.0))
    assert f.faixa[0] == pytest.approx((1.0, 0.0)) and f.faixa[1] == pytest.approx((1.0, 1.0)) and f.faixa[2] == 0.2
    dif = cd.copiar(doc, [ident], 0.0, 2.0)
    cd.aplicar(doc, dif)
    novo = doc.objetos[1]
    assert novo.id != ident and novo.ferro.pontos == [(1.0, 2.0), (1.2, 2.0)]
    assert novo.ferro.faixa[0] == pytest.approx((1.0, 2.0))
    assert dd.validar(doc) == []


def test_estender_e_vertice_com_recusa():
    doc = _doc_com_ferro()
    ident = doc.objetos[0].id
    f = _aplicar(doc, cd.estender(doc, [ident], (0.9, -0.1, 1.1, 0.6), 0.5, 0.0))
    assert f.pontos == [(0.0, 0.0), (1.5, 0.0), (1.5, 0.5)]
    f = _aplicar(doc, cd.mover_vertice(doc, ident, 2, (1.5, 1.0)))
    assert f.pontos[2] == (1.5, 1.0)
    with pytest.raises(cd.ComandoRecusado):
        cd.mover_vertice(doc, ident, 2, (1.5, 0.0))       # trecho sem comprimento


def test_historico_desfaz_e_recusa_ferro_invalido():
    doc = _doc_com_ferro()
    ident = doc.objetos[0].id
    h = cd.HistoricoDocumento(doc)
    h.executar(cd.mover(doc, [ident], 1.0, 0.0))
    assert doc.objetos[0].ferro.pontos[0] == (1.0, 0.0)
    h.desfazer()
    assert doc.objetos[0].ferro.pontos[0] == (0.0, 0.0)
    # volta de 180° (o vértice do meio sobre a reta de volta) não é barra: recusado e o documento fica como estava
    with pytest.raises((cd.ComandoRecusado, ValueError)):
        h.executar(cd.mover_vertice(doc, ident, 2, (0.5, 0.0)))
    assert doc.objetos[0].ferro.pontos[2] == (1.0, 0.5)


def test_criar_e_editar_ferro():
    doc = dd.DocumentoDesenho(nome="D")
    h = cd.HistoricoDocumento(doc)
    h.executar(cd.criar(doc, [dd.ObjetoDesenho(ferro=_l())]))
    ident = doc.objetos[0].id
    h.executar(cd.editar_ferro(doc, ident, bitola=12.5, marca=4))
    f = doc.objetos[0].ferro
    assert (f.bitola, f.marca) == (12.5, 4)
    with pytest.raises(cd.ComandoRecusado):
        cd.editar_ferro(doc, ident, bitola=11.0)
    with pytest.raises(cd.ComandoRecusado):
        cd.editar_ferro(doc, ident, campo_que_nao_existe=1)
    with pytest.raises(cd.ComandoRecusado):
        cd.editar_ferro(doc, ident, pontos=5)
    h.desfazer()
    assert doc.objetos[0].ferro.bitola == 10.0
    assert cd.editar_ferro(doc, ident, bitola=10.0).vazia


def test_detalhe_tipico_leva_os_ferros():
    doc = _doc_com_ferro()
    doc.objetos.insert(0, dd.ObjetoDesenho(primitiva=dt.Primitiva("Linha", [(0, 0), (0, 1)])))
    d = dd.para_detalhe(doc, "Gerais")
    assert len(d.ferros) == 1 and dt.validar_detalhe(d) == []
    d2 = dt.de_dict(dt.para_dict(d))
    assert d2.ferros[0] == d.ferros[0]
    volta = dd.de_detalhe(d2)
    assert [o.ferro is not None for o in volta.objetos] == [False, True]
    # só ferro também é detalhe não vazio; ferro inválido na biblioteca é erro
    so = dt.DetalheTipico(nome="S", ferros=[_l()])
    assert dt.validar_detalhe(so) == []
    so.ferros[0].bitola = 11.0
    assert dt.validar_detalhe(so)


def test_detalhe_expandido_mostra_o_ferro():
    # inserido a 1:50 com o detalhe a 1:25 (f = 2) em (10, 0): o L ø10 (r = 0,03 no detalhe) vira reta (10,0)-(11,94;0),
    # arco de raio 0,06 e centro (11,94; 0,06), reta (12; 0,06)-(12; 1) (P.3d2: dobras no raio, tudo vezes f)
    d = dt.DetalheTipico(nome="S", escala=25, ferros=[_l()])
    prims, _ = dt.expandir(dt.desenho_de_insercao(d, (10.0, 0.0)), 50)
    assert [p.tipo for p in prims] == ["Linha", "Arco", "Linha"]
    assert prims[0].pontos[0] == pytest.approx((10.0, 0.0)) and prims[0].pontos[1] == pytest.approx((11.94, 0.0))
    assert prims[1].pontos[0] == pytest.approx((11.94, 0.06)) and prims[1].raio == pytest.approx(0.06)
    assert prims[2].pontos[1] == pytest.approx((12.0, 1.0))


def test_niveis_dos_ferros_no_detalhe():
    doc = _doc_com_ferro()
    doc.niveis.append(dd.NivelDesenho(7, "Ferros"))
    doc.objetos[0].nivel = 7
    d = dd.para_detalhe(doc, "Gerais")
    assert d.nivel_objetos == [7]
    assert dd.de_detalhe(d).objetos[0].nivel == 7
