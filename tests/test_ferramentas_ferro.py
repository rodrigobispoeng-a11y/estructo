"""P.3d3: ferramentas do ferro no editor (reto, estribo, grampo, genérico, faixa). Oráculos à mão em cada teste."""
import math

import pytest

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import ferramentas_documento as fdoc
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import tipos_ferro as tf


def _r(pts):
    return [tuple(round(c, 9) for c in p) for p in pts]


def _usar(doc, nome, pontos, selecionados=(), concluir=False, **opcoes):
    f = fdoc.nova(nome, **opcoes)
    dif = None
    for p in pontos:
        dif = f.clicar(doc, list(selecionados), p) or dif
    if concluir:
        dif = f.concluir(doc)
    cd.aplicar(doc, dif)
    return f, doc.objetos[-1]


def test_ferro_reto_vertical_com_ganchos():
    # ø10 CA-50 de (1,1) a (1,3), ganchos de 90° para a esquerda do sentido (−x): local (0;0,11),(0,0),(2,0),(2;0,11)
    # girado 90° (x, y) → (−y, x) e levado a (1,1): (0,89;1),(1,1),(1,3),(0,89;3)
    doc = dd.DocumentoDesenho()
    f, o = _usar(doc, "Ferro reto", [(1, 1), (1, 3)], bitola=10.0, gancho_inicio=90, gancho_fim=90)
    assert f.terminou
    assert _r(o.ferro.pontos) == [(0.89, 1.0), (1.0, 1.0), (1.0, 3.0), (0.89, 3.0)]
    assert (o.ferro.tipo, o.ferro.marca, o.ferro.uso) == ("reto", 1, "longitudinal")


def test_estribo_por_dois_cantos_em_qualquer_ordem():
    doc = dd.DocumentoDesenho()
    _, o = _usar(doc, "Estribo", [(0.2, 0.5), (0.0, 0.0)], bitola=5.0, aco="60A")
    # desde 24/11/2026 (pedido do Eng. Rodrigo) a ferramenta grava o croqui padrão do escritório no retângulo dos dois
    # cantos, com o C do estribo real de 20 × 50 declarado
    ref = tf.estribo_retangular(0.2, 0.5, 5.0, "60A")
    xs, ys = [p[0] for p in o.ferro.pontos], [p[1] for p in o.ferro.pontos]
    assert min(xs) >= -0.02 and max(xs) <= 0.22 and min(ys) >= -0.02 and max(ys) <= 0.7   # ponta do gancho
    assert o.ferro.esquematico and o.ferro.comprimento_cm == 137 + 2 * 10   # C do estribo real: 20×40 dá 137; 10 cm a mais de altura somam 20
    assert o.ferro.uso == "estribo" and o.ferro.tipo == "estribo"


def test_grampo_entre_faces():
    # faces em x = 0 e x = 0,30 a y = 2, ø6,3: o eixo vai de 0,00315 a 0,29685
    doc = dd.DocumentoDesenho()
    _, o = _usar(doc, "Grampo", [(0.0, 2.0), (0.30, 2.0)], bitola=6.3)
    retos = [p for p in o.ferro.pontos if abs(p[1] - 2.0) < 1e-12]
    assert _r(retos) == [(0.00315, 2.0), (0.29685, 2.0)]
    assert all(p[1] >= 2.0 - 1e-12 for p in o.ferro.pontos)        # ganchos para a esquerda do sentido (+y)


def test_generico_enter_e_fechar_e_marca_seguinte():
    doc = dd.DocumentoDesenho()
    _usar(doc, "Ferro reto", [(0, 0), (1, 0)], marca=4)
    _, o = _usar(doc, "Ferro genérico", [(0, 1), (1, 1), (1, 2)], concluir=True, bitola=8.0)
    assert o.ferro.pontos == [(0.0, 1.0), (1.0, 1.0), (1.0, 2.0)] and o.ferro.marca == 5
    f = fdoc.nova("Ferro genérico", bitola=8.0)
    for p in [(3, 0), (4, 0), (4, 1)]:
        f.clicar(doc, [], p)
    cd.aplicar(doc, f.fechar(doc))
    assert doc.objetos[-1].ferro.fechada and doc.objetos[-1].ferro.marca == 6
    g = fdoc.nova("Ferro genérico")
    g.clicar(doc, [], (0, 0))
    with pytest.raises(cd.ComandoRecusado):
        g.concluir(doc)


def test_recusas_e_ponto_volta():
    doc = dd.DocumentoDesenho()
    f = fdoc.nova("Ferro reto", bitola=11.0)               # bitola que não existe: recusa no segundo clique
    f.clicar(doc, [], (0, 0))
    with pytest.raises(cd.ComandoRecusado):
        f.clicar(doc, [], (1, 0))
    assert f.pontos == [(0.0, 0.0)] and not f.terminou
    e = fdoc.nova("Estribo", bitola=5.0, aco="60A")
    e.clicar(doc, [], (0, 0))
    with pytest.raises(cd.ComandoRecusado):
        e.clicar(doc, [], (0.0, 0.5))                       # sem largura
    assert len(e.pontos) == 1


def test_faixa_no_ferro_selecionado():
    # faixa de (5,0) a (5;1,44) c/18 no estribo: 9 barras
    doc = dd.DocumentoDesenho()
    _, o = _usar(doc, "Estribo", [(0, 0), (0.2, 0.5)], bitola=5.0, aco="60A")
    _, o = _usar(doc, "Faixa", [(5.0, 0.0), (5.0, 1.44)], selecionados=[o.id], espacamento=0.18)
    assert fdz.quantidade_total(o.ferro) == 9
    # sem seleção: faixa vazia, como uma cota (pedido do Eng. Rodrigo, 23/11/2026 12h35; antes recusava)
    vazia = fdoc.nova("Faixa")
    vazia.clicar(doc, [], (0, 0))
    assert cd.pontas_da_faixa_vazia(vazia.clicar(doc, [], (1, 0)).criados[0].objeto) == ((0, 0), (1, 0))
    doc.objetos.append(dd.ObjetoDesenho(primitiva=__import__("estructo.desenho.detalhes_tipicos",
                                                             fromlist=["Primitiva"]).Primitiva("Linha", [(0, 0), (1, 0)])))
    fx = fdoc.nova("Faixa")
    fx.clicar(doc, [doc.objetos[-1].id], (0, 0))
    with pytest.raises(cd.ComandoRecusado):
        fx.clicar(doc, [doc.objetos[-1].id], (1, 0))        # o selecionado não é ferro


def test_bitola_de_ferro_com_ganchos_nao_se_troca():
    # reto ø10 com gancho de 90° no fim: ponta mínima 8ø = 0,08 m feita para ø10; com ø20 seria 0,16 m e o eixo não
    # muda sozinho, então a troca é recusada (marca e quantidade continuam livres); sem ganchos, a bitola troca
    doc = dd.DocumentoDesenho()
    _, o = _usar(doc, "Ferro reto", [(0, 0), (1, 0)], bitola=10.0, gancho_fim=90)
    assert o.ferro.ganchos_no_eixo
    for campos in ({"bitola": 20.0}, {"aco": "60A", "bitola": 10.0}, {"pino": 100.0}, {"uso": "estribo"}):
        with pytest.raises(cd.ComandoRecusado):
            cd.editar_ferro(doc, o.id, **campos)
    with pytest.raises(cd.ComandoRecusado):
        cd.editar_ferro(doc, o.id, ganchos_no_eixo=False)      # não se contorna a trava em dois passos
    cd.aplicar(doc, cd.editar_ferro(doc, o.id, marca=9, quantidade=3, bitola=10.0))
    f = next(x for x in doc.objetos if x.id == o.id).ferro
    assert (f.marca, f.quantidade) == (9, 3)
    _, s = _usar(doc, "Ferro reto", [(0, 1), (1, 1)], bitola=10.0)
    assert not s.ferro.ganchos_no_eixo
    cd.aplicar(doc, cd.editar_ferro(doc, s.id, bitola=20.0))
    assert next(x for x in doc.objetos if x.id == s.id).ferro.bitola == 20.0
    _, e = _usar(doc, "Estribo", [(2, 0), (2.2, 0.5)], bitola=5.0, aco="60A")
    _, g = _usar(doc, "Grampo", [(3, 0), (3.3, 0)], bitola=6.3)
    assert e.ferro.esquematico and g.ferro.ganchos_no_eixo   # o estribo é o croqui padrão, com o C declarado
