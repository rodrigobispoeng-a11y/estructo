"""P.3f: renumerar os ferros com prévia: ferros iguais (aço, bitola, uso, comprimento em cm e forma) recebem a mesma
marca, em sequência pela ordem do documento. Oráculo: a numeração montada à mão em cada teste."""
import math

import pytest

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fdz


def _girar(pts, ang, dx, dy):
    c, s = math.cos(ang), math.sin(ang)
    return [(dx + c * x - s * y, dy + s * x + c * y) for x, y in pts]


def _doc():
    l = [(0.0, 0.0), (1.0, 0.0), (1.0, 0.5)]
    doc = dd.DocumentoDesenho()
    doc.objetos = [
        dd.ObjetoDesenho(ferro=fdz.Ferro(pontos=l, bitola=10.0, marca=5), id="A"),
        dd.ObjetoDesenho(ferro=fdz.Ferro(pontos=[(0, 2), (1.51, 2)], bitola=10.0, marca=5), id="C"),   # reto 1,51
        dd.ObjetoDesenho(ferro=fdz.Ferro(pontos=_girar(l, math.pi / 2, 3, 3), bitola=10.0, marca=7), id="B"),
        dd.ObjetoDesenho(ferro=fdz.Ferro(pontos=l, bitola=12.5, marca=1), id="D"),                      # outra bitola
        # o L espelhado (dobra para o outro lado) tem a mesma forma: mesmo ferro
        dd.ObjetoDesenho(ferro=fdz.Ferro(pontos=[(0.0, 0.0), (1.0, 0.0), (1.0, -0.5)], bitola=10.0, marca=9), id="E"),
    ]
    return doc


def test_proposta():
    # ordem do documento: A → 1; C (reto, outra forma, mesmo C=151) → 2; B igual a A → 1; D (ø12,5) → 3; E igual a A → 1
    prop = cd.proposta_renumeracao(_doc())
    assert [(p.id, p.atual, p.nova) for p in prop] == [("A", 5, 1), ("C", 5, 2), ("B", 7, 1), ("D", 1, 3),
                                                       ("E", 9, 1)]


def test_renumerar_com_desfazer_e_vazio_quando_ja_numerado():
    doc = _doc()
    h = cd.HistoricoDocumento(doc)
    h.executar(cd.renumerar_ferros(doc))
    assert [o.ferro.marca for o in doc.objetos] == [1, 2, 1, 3, 1]
    assert cd.renumerar_ferros(doc).vazia
    h.desfazer()
    assert [o.ferro.marca for o in doc.objetos] == [5, 5, 7, 1, 9]


def test_renumerar_so_os_escolhidos_e_recusa():
    doc = _doc()
    # só B: N1 cairia também no D (ø12,5, marca atual 1) → recusa; B e D juntos: B N1 e D N3 sem conflito
    with pytest.raises(cd.ComandoRecusado):
        cd.renumerar_ferros(doc, ids=["B"])
    cd.aplicar(doc, cd.renumerar_ferros(doc, ids=["B", "D"]))
    assert [o.ferro.marca for o in doc.objetos] == [5, 5, 1, 3, 9]
    vazio = dd.DocumentoDesenho()
    with pytest.raises(cd.ComandoRecusado):
        cd.renumerar_ferros(vazio)


def test_estribo_fechado_igual_por_outro_vertice_e_sentido():
    # o mesmo retângulo 0,20 × 0,50 começando em outro canto e no outro sentido é o mesmo estribo; 0,20 × 0,40 não
    r1 = [(0, 0), (0.2, 0), (0.2, 0.5), (0, 0.5)]
    r2 = [(5.2, 0.5), (5.2, 0), (5, 0), (5, 0.5)]
    r3 = [(0, 0), (0.2, 0), (0.2, 0.4), (0, 0.4)]
    doc = dd.DocumentoDesenho(objetos=[
        dd.ObjetoDesenho(ferro=fdz.Ferro(pontos=r, bitola=5.0, aco="60A", uso="estribo", fechada=True, marca=9),
                         id=k) for k, r in (("R1", r1), ("R2", r2), ("R3", r3))])
    assert [p.nova for p in cd.proposta_renumeracao(doc)] == [1, 1, 2]


def _f(pts, fechada=False, **kw):
    return fdz.Ferro(pontos=pts, bitola=10.0, fechada=fechada, **kw)


def test_forma_com_sentido_de_giro():
    # U e Z: trechos 100/100/100 cm e dobras de 90° em módulo, mas U dobra duas vezes para o mesmo lado e Z para
    # lados opostos → posições diferentes. U espelhado e U percorrido ao contrário → a mesma posição de U.
    u = [(0, 0), (1, 0), (1, 1), (0, 1)]
    z = [(0, 3), (1, 3), (1, 4), (2, 4)]
    u_esp = [(x, -y) for x, y in u]
    u_inv = list(reversed(u))
    chave = cd._chave_do_ferro
    assert chave(_f(u)) != chave(_f(z))
    assert chave(_f(u)) == chave(_f(u_esp)) == chave(_f(u_inv))
    # fechado: o L côncavo, espelhado ou começando em outro vértice, é o mesmo; o retângulo 2 × 1 é outro
    l_fech = [(0, 0), (2, 0), (2, 1), (1, 1), (1, 2), (0, 2)]
    l_esp = [(-x, y) for x, y in l_fech]
    l_rod = l_fech[3:] + l_fech[:3]
    assert chave(_f(l_fech, True)) == chave(_f(l_esp, True)) == chave(_f(l_rod, True))


def test_vertice_sem_dobra_nao_muda_a_posicao():
    assert cd._chave_do_ferro(_f([(0, 0), (2, 0)])) == cd._chave_do_ferro(_f([(0, 0), (0.7, 0), (2, 0)]))
