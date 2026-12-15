"""JA.2 (15/12/2026): Somatório de cargas sem testar cada vazio da nervurada contra todos os obstáculos da planta.

`somatorios._livres` passa a testar cada base só contra os obstáculos cuja caixa não fica separada da dela por mais de
pg.TOL, o mesmo teste com que `pg.se_sobrepoem` responde «não» de saída. Oráculo: a regra antiga, palavra por palavra
(cada base contra TODOS os obstáculos), em casos com obstáculos encostados nas bases a menos e a mais de pg.TOL."""
import random
from types import SimpleNamespace

import pytest

from estructo.cargas import somatorios as so
from estructo.geometria import poligonos as pg
from estructo.modelo.elementos import VazioLaje
from estructo.modelo.formas_nervura import FormaNervura


def _livres_de_antes(r, obstaculos):
    n = r.nervura
    contorno = [tuple(q) for q in r.contorno]
    return [c for c in n.vazios if pg.ponto_no_poligono(tuple(c.centro), contorno) == pg.DENTRO
            and all(pg.ponto_no_poligono(tuple(c.centro), [tuple(q) for q in f]) == pg.FORA
                    for f in r.furos if len(f) >= 3)
            and not any(pg.se_sobrepoem(so._base_do_vazio(n, c), o) for o in obstaculos)]


@pytest.mark.parametrize("semente", range(12))
def test_livres_iguais_a_regra_antiga_com_obstaculos_na_borda(semente):
    rng = random.Random(1000 + semente)
    forma = FormaNervura("ATEX 61/21", "Atex", "bidirecional", 0.21, 0.61, 0.52, 0.45, 0.61, 0.52, 0.45)
    vazios = [VazioLaje((0.61 * i + 0.3, 0.61 * j + 0.3), 0.0, 0.0) for i in range(10) for j in range(10)]
    nerv = SimpleNamespace(vazios=vazios, forma=forma, angulo=0.0)
    r = SimpleNamespace(nervura=nerv, contorno=[(0.0, 0.0), (6.2, 0.0), (6.2, 6.2), (0.0, 6.2)], furos=[])
    # obstáculos encostados na face de uma base, a ±0,5·TOL e ±2·TOL (o limite do teste de saída), e soltos
    obstaculos = []
    for _ in range(40):
        c = rng.choice(vazios)
        base = so._base_do_vazio(nerv, c)
        xmax = max(q[0] for q in base)
        folga = rng.choice((-2.0, -0.5, 0.0, 0.5, 2.0)) * pg.TOL
        x0, y0 = xmax + folga, c.centro[1] - 0.1
        obstaculos.append([(x0, y0), (x0 + 0.2, y0), (x0 + 0.2, y0 + 0.2), (x0, y0 + 0.2)])
    for _ in range(10):
        x, y = rng.uniform(0.0, 6.0), rng.uniform(0.0, 6.0)
        obstaculos.append([(x, y), (x + 0.2, y), (x + 0.2, y + 2.0), (x, y + 2.0)])
    assert so._livres(r, obstaculos) == _livres_de_antes(r, obstaculos)


def test_perto_contem_todo_obstaculo_que_se_sobrepoe():
    rng = random.Random(7)
    obstaculos = [[(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
                  for x, y, w, h in ((rng.uniform(0, 10), rng.uniform(0, 10), rng.uniform(0.1, 2), rng.uniform(0.1, 2))
                                     for _ in range(80))]
    caixas = so._caixas(obstaculos)
    for _ in range(300):
        x, y = rng.uniform(0, 10), rng.uniform(0, 10)
        p = [(x, y), (x + 0.5, y), (x + 0.5, y + 0.5), (x, y + 0.5)]
        perto = set(so._perto(p, caixas))
        assert {k for k, o in enumerate(obstaculos) if pg.se_sobrepoem(p, o)} <= perto
