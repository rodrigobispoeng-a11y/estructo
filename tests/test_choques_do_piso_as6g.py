"""AS.6g (D-3749): o parafuso do piso metálico longe da ligação do requadro, e o canto do rodapé do guarda-corpo. As contas de referência estão feitas
à mão em cada teste."""
from __future__ import annotations

import itertools
import math

import pytest

from estructo.aco import conferencia_modelo as cf
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import embaixo_do_piso
from estructo.modelo import macros_piso as mp
from tests.test_abertura_poligonal_as6e import CIRCULO, FORMAS, _chapas, _de_cima, _piso
from tests.test_macros_metalicas_met20d import _por
from tests.test_piso_metalico_as6 import COTA, PERFIL, _abertura, _mezanino

RETANGULO = [q[:2] for q in _abertura(1.8, 1.1, 2.7, 2.0)]


def _do_piso(e, c) -> list:
    """[(x, y)] dos parafusos que prendem as peças do piso nas vigas."""
    por = {g.id: g for g in e.parafusos_metalicos}
    return [q[:2] for k, i in c.criadas.items() if i in por and k.startswith("PL") for q in por[i].lugares]


def _entre_as_minhas(e, *conjuntos) -> list:
    """Os choques e os furos junto da borda só entre as peças destas macros: as barras soltas do modelo de teste não têm ligação."""
    ids = {i for c in conjuntos for i in (*c.criadas.values(), *c.barras.values())}
    return [(x.tipo, x.nomes, x.texto) for x in cf.conferir(e) if x.tipo in (cf.CHOQUE, cf.BORDA) and ids.issuperset(x.pecas)]


# --- o parafuso do piso junto da ligação do requadro -----------------------------------------------------------------------------------
@pytest.mark.parametrize("forma", [RETANGULO, CIRCULO, FORMAS["triângulo"]])
@pytest.mark.parametrize("v", [{}, {"piso": cj.DE_XADREZ, "fixacao": cj.PARAFUSADO}, {"diametro": '5/8"', "parafuso_requadro": '3/4"'}])
def test_parafuso_do_piso_nao_entra_na_ligacao_do_requadro(forma, v):
    _p, e, c = _piso(forma, **v)
    assert any(b.funcao == bm.REQUADRO for b in e.barras_metalicas)
    assert [x for x in _entre_as_minhas(e, c) if any("-A1" in n or ".A1" in n for n in x[1])] == []


def test_a_chave_do_parafuso_cabe_ao_lado_da_chapa():
    """Abertura circular de y = 1,10 a 1,90 m e requadro W 150 × 13,0 (mesa de 100 mm, alma de 4,3 mm): o eixo da barra fica em 1,05 m, a alma vai até
    1,05215 e a chapa de 6,35 mm encostada nela até 1,0585. O parafuso de 3/8" pede 1,5 · 9,5 + 3 = 17,25 mm livres: a partir de 1,07575 m. Do outro lado
    a face da alma está em 1,04785; a arruela e a porca do parafuso de 1/2" passam 21,5 mm dela, e a porca do 3/8" tem 0,92 · 9,5 = 8,74 mm: até 1,01761 m. A cabeça
    do 1/2" (0,63 · 12,7 = 8 mm) pede menos que a chave: 1,0585 + 0,0080 + 0,0087 = 1,0752 m."""
    _p, e, c = _piso(CIRCULO)
    na_viga = [y for x, y in _do_piso(e, c) if 1.5 < x < 1.55 and 0.95 < y < 1.15]
    assert na_viga and all(y <= 1.01761 + 1e-5 or y >= 1.07575 - 1e-5 for y in na_viga)
    s = mp.resolver(c, cj.conferir(c.tipo, c.parametros), e)
    apoio = next(x for x in s.apoios if abs(x.s - 1.5) < 1e-6)
    feito = mp.piso(c, cj.conferir(c.tipo, c.parametros), e).feito
    embaixo = embaixo_do_piso.do_piso(s, e, set(c.criadas.values()), feito)
    (faixa, outra) = mp._nas_ligacoes(s, embaixo, apoio, 1.0, '3/8"')  # noqa: SLF001
    assert faixa == pytest.approx((1.01761, 1.07575), abs=1e-5) and outra[0] > 1.9
    assert mp._nas_ligacoes(s, embaixo, apoio, -1.0, '3/8"') == []     # noqa: SLF001  do outro lado da alma não chega barra


def test_o_grampo_so_muda_de_vao_entre_barras():
    """Nenhum se perde nem encosta no outro: há um parafuso por chapinha, e a macro não avisa falta de lugar."""
    _p, e, c = _piso(RETANGULO)
    assert not any("sem lugar" in x for x in mp.piso(c, cj.conferir(c.tipo, c.parametros), e).avisos)
    chapinhas = [_de_cima(q) for k, q in _chapas(e, c).items() if k.startswith("PL") and "G" in k]
    assert len(chapinhas) == len(_do_piso(e, c))
    assert all(a.intersection(b).area < 1e-7 for a, b in itertools.combinations(chapinhas, 2))


def test_parafuso_da_chapa_vai_ao_lugar_livre_mais_perto():
    """Parafuso de 3/8": borda mínima de 19 mm e 2,7 · 9,5 = 25,65 mm entre centros."""
    onde = lambda ts, b=2.0: mp._ao_lado_das_ligacoes(ts, 1.0, b, [(1.015, 1.08)], '3/8"')     # noqa: SLF001
    assert onde([1.20, 1.50]) == [1.20, 1.50]
    assert onde([1.06, 1.50]) == [1.08, 1.50]
    assert onde([1.03, 1.50]) == [1.08, 1.50]                # 1,015 está a 15 mm da borda
    assert onde([1.06, 1.10]) == pytest.approx([1.10, 1.12565])                 # 1,08 está a 20 mm do vizinho
    assert onde([1.05], b=1.09) == []


@pytest.mark.parametrize("forma, v", [
    ([(2.929, 1.715), (3.426, 1.715)], {"diametro": '5/8"', "parafuso_requadro": '1/2"', "passo_fixacao": 0.1}),
    ([q[:2] for q in _abertura(2.776, 2.191, 4.194, 3.328)], {"diametro": '5/8"', "parafuso_requadro": '5/8"'}),
    ([q[:2] for q in _abertura(3.476, 1.302, 4.885, 1.931)], {"diametro": '3/8"', "parafuso_requadro": '1/2"', "passo_fixacao": 0.15}),
    ([q[:2] for q in _abertura(3.271, 1.057, 4.489, 2.092)], {"diametro": '1/2"', "parafuso_requadro": '3/4"'}),
    ([q[:2] for q in _abertura(2.185, 1.054, 3.267, 2.138)], {"diametro": '5/8"', "parafuso_requadro": '3/4"', "passo_fixacao": 0.15})])
def test_parafuso_movido_respeita_o_vizinho_e_a_borda(forma, v):
    _p, e, c = _piso(forma, piso=cj.DE_XADREZ, fixacao=cj.PARAFUSADO, **v)
    d = {'3/8"': 9.5, '1/2"': 12.7, '5/8"': 15.9}[v["diametro"]]
    por = {g.id: g for g in e.parafusos_metalicos}
    for k, i in c.criadas.items():
        if i in por and k.startswith("PL"):
            assert all(math.dist(a[:2], b[:2]) >= 2.7 * d / 1000 - 1e-6 for a, b in itertools.combinations(por[i].lugares, 2))
    assert [x for x in _entre_as_minhas(e, c) if any("-A1L" in n or ".A1L" in n for n in x[1])] == []
    movidos = [x for x in cf.conferir(e) if x.tipo == cf.BORDA and any(n.startswith("PM1.PL") and n.endswith("PF") for n in x.nomes) and not any("BB" in n for n in x.nomes)]
    assert [(x.nomes, x.texto) for x in movidos] == []


# --- o canto do rodapé do guarda-corpo ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("forma", [RETANGULO, CIRCULO])
def test_canto_do_rodape_no_piso(forma):
    _p, e, c = _piso(forma)
    g = _por(e, cj.GUARDA_CORPO, base=[c.id])
    c = next(x for x in e.conjuntos_metalicos if x.id == c.id)
    assert _entre_as_minhas(e, c, g) == []


@pytest.mark.parametrize("graus", [90.0, -90.0, 30.0, -30.0, 60.0, 120.0, -120.0])
def test_as_duas_chapas_do_canto_se_encostam(graus):
    """Duas barras que dobram `graus` em planta. Em 90°, com a chapa de 4,75 mm, a que chega passa 2,375 mm do encontro dos eixos e a que sai começa
    2,375 mm depois dele."""
    _p, e = _mezanino()
    rumo = (math.cos(math.radians(graus)), math.sin(math.radians(graus)))
    x0, z = 10.0, COTA
    for k, (a, b) in enumerate((((x0, 0.0, z), (x0 + 2, 0.0, z)), ((x0 + 2, 0.0, z), (x0 + 2 + 2 * rumo[0], 2 * rumo[1], z)))):
        e.barras_metalicas.append(bm.BarraMetalica(f"B{k}", inicio=a, fim=b, perfil=PERFIL, funcao="Barra"))
    g = _por(e, cj.GUARDA_CORPO, base=[b.id for b in e.barras_metalicas[-2:]])
    um, dois = (_de_cima(q) for k, q in sorted(_chapas(e, g).items()) if "RD" in k)
    assert um.intersection(dois).area < 1e-9 and um.distance(dois) < 1e-6
    if abs(graus) == 90.0:                                   # fecha a quina: juntas, enchem o canto do contorno
        assert um.union(dois.buffer(1e-7)).convex_hull.bounds[2] == pytest.approx(max(um.bounds[2], dois.bounds[2]), abs=1e-6)
        assert um.bounds[2] == pytest.approx(dois.bounds[2], abs=1e-6)
