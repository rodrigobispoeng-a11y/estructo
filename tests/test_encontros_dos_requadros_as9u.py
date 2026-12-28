"""AS.9u: os encontros das peças de contorno de um vão (requadro) nas «Ligações do projeto»: cada peça liga nas que a apoiam, e a que passa não se
liga à que termina nela.

Vão de 2,2 m por 1,4 m entre as vigas de piso V5 (x = 3 m) e V6 (x = 6 m): B1 e B2 vão de uma viga à outra, em y = 1,2 e 3,4 m; T1 e T2 vão de B1 a
B2, em x = 3,8 e 5,2 m, com 4 kN/m cada. As pontas são articuladas.
"""
from __future__ import annotations

import math

import pytest
from test_ligacoes_do_projeto_met29 import galpao, leitura

from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_projeto as lgp

REQUADRO = "W 200 × 15,0"
PONTAS = {("B1", "V5"), ("B1", "V6"), ("B2", "V5"), ("B2", "V6"), ("T1", "B1"), ("T1", "B2"), ("T2", "B1"), ("T2", "B2")}
PECAS = (("B1", (3.0, 1.2), (6.0, 1.2), 0.0), ("B2", (3.0, 3.4), (6.0, 3.4), 0.0),
         ("T1", (3.8, 1.2), (3.8, 3.4), 4.0), ("T2", (5.2, 1.2), (5.2, 3.4), 4.0))


def _viga(nome, a, b, q):
    solta = {"flexao": 0.0, "flexao_lateral": 0.0}
    return el.Viga(nome=nome, pontos=[a, b], perfil=REQUADRO, cargas=[el.CargaAplicada("Permanente", q)] if q else [],
                   articulacoes=[{"s": 0.0, "lado": "inicio", **solta}, {"s": math.dist(a, b), "lado": "fim", **solta}])


def _com_vao(perfil: str):
    g = galpao()
    m = g.e.pavimentos[-1]
    m.vigas += [el.Viga(nome=n, pontos=[(0.0, y), (12.0, y)], perfil="W 460 × 52,0") for n, y in (("V3", 0.0), ("V4", 5.0))]
    m.vigas += [el.Viga(nome=n, pontos=[(x, 0.0), (x, 5.0)], perfil=perfil) for n, x in (("V5", 3.0), ("V6", 6.0), ("V7", 9.0))]
    m.vigas += [_viga(*p) for p in PECAS]
    return g, {v.id: v.nome for v in m.vigas}


def _do_vao(lugares, nomes) -> list[tuple[str, str]]:
    pares = [tuple(nomes.get(i, "") for i in x.pecas) for x in lugares]
    return [p for p in pares if any(n[:1] in ("B", "T") for n in p)]


@pytest.mark.parametrize("perfil", [REQUADRO, "W 310 × 28,3"])
def test_so_os_oito_encontros_das_pontas(perfil):
    g, nomes = _com_vao(perfil)
    lugares = [x for x in lp.lugares(g.e) if x.no == lgp.VIGA and x.calculavel]
    assert sorted(_do_vao(lugares, nomes)) == sorted(PONTAS)


def test_forca_das_pontas_pela_conta_a_mao():
    """T: 4 kN/m permanentes (γ 1,5) e o peso próprio, 19,4 cm² × 78,5 kN/m³ = 0,1523 kN/m (γ 1,15), em 2,2 m: V = 6,1751 × 1,1 = 6,793 kN.
    B: as duas travessas, a 0,8 m de cada ponta, dão uma reação em cada apoio, mais o peso de 3 m: 6,793 + 0,1751 × 1,5 = 7,055 kN."""
    g, nomes = _com_vao("W 310 × 28,3")
    grupos = [x for x in lj.sugerir_grupos(leitura(g))[0] if _do_vao(x.lugares, nomes)]
    achado = {frozenset(_do_vao(x.lugares, nomes)): max(abs(c[2]) for c in x.entrada["casos"].values()) for x in grupos}
    das_travessas = frozenset(p for p in PONTAS if p[0][0] == "T")
    assert set(achado) == {das_travessas, frozenset(PONTAS - das_travessas)}
    assert achado[das_travessas] == pytest.approx(6.793, rel=2e-3)
    assert achado[frozenset(PONTAS - das_travessas)] == pytest.approx(7.055, rel=1e-2)
    assert lj.calcular(next(x for x in grupos if _do_vao(x.lugares, nomes)[0][0][0] == "T")).resultado["ok"]
