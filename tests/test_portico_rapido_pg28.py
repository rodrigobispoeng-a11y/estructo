"""PG.28 (11/12/2026): o pórtico da OBRA-7 mais rápido, com o mesmo resultado.

- `capacidades` do snapshot: as barras com carga num conjunto (antes, cada elo rígido varria todas as cargas);
- `_partes_espalhadas` das cargas de linha: a distância só às barras cuja caixa fica a menos do raio.

Oráculo: a função de antes, copiada aqui, comparada bit a bit em malhas sorteadas.
"""
from __future__ import annotations

import math
import random
from collections import defaultdict
from types import SimpleNamespace

import pytest

from estructo.analitico import cargas as cg
from estructo.geometria import poligonos as pg


def _partes_de_antes(geo, barras, vigas, pedacos, nome, laje_id):
    """`_partes_espalhadas` como era antes do PG.28 (a distância a todas as barras da laje), palavra por palavra."""
    avisos = []
    comps = sorted(geo.trecho(b.id)[2] for b in barras)
    da_laje = {b.id: geo.trecho(b.id) for b in barras}
    das_vigas = {bid: geo.trecho(bid) for bid in vigas}
    trechos = {**da_laje, **das_vigas}
    raio = comps[len(comps) // 2] if comps else 0.0
    total = sum(math.dist(p0, p1) for p0, p1 in pedacos)
    pesos: dict[str, float] = defaultdict(float)
    sx = sy = 0.0
    for p0, p1 in pedacos:
        q = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
        w = math.dist(p0, p1) / total
        sx, sy = sx + w * q[0], sy + w * q[1]
        dist = {bid: pg.distancia_ponto_segmento(q, a[:2], c[:2]) for bid, (a, c, _l) in da_laje.items()}
        if not dist:
            dist = {bid: pg.distancia_ponto_segmento(q, a[:2], c[:2]) for bid, (a, c, _l) in trechos.items()}
        perto = {bid: 1.0 - d / raio for bid, d in dist.items() if raio > 0.0 and d < raio}
        if not perto:
            perto = {min(dist, key=lambda b: (dist[b], b)): 1.0}
        soma = sum(perto.values())
        for bid, v in perto.items():
            pesos[bid] += w * v / soma
    meio = {bid: ((a[0] + c[0]) / 2 - sx, (a[1] + c[1]) / 2 - sy) for bid, (a, c, _l) in trechos.items()}
    m = [[0.0] * 3 for _ in range(3)]
    for bid, w in pesos.items():
        v = (1.0, *meio[bid])
        for i in range(3):
            for j in range(3):
                m[i][j] += w * v[i] * v[j]
    fatores = None
    for coef in (cg._resolver(m, [1.0, 0.0, 0.0]), *cg._resolver_reduzido(m)):
        if coef is None:
            continue
        a, b_, c = coef
        tentativa = {bid: a + b_ * meio[bid][0] + c * meio[bid][1] for bid in pesos}
        if all(f > 0.0 for f in tentativa.values()) and cg._preserva(pesos, tentativa, meio):
            fatores = tentativa
            break
    if fatores is None:
        fatores = {bid: 1.0 for bid in pesos}
        avisos.append(cg.ct.Diagnostico("aviso", "K4-LINHA-MOMENTO", f"{nome}: a malha perto da linha não permite "
                                     "preservar os momentos; a carga preserva só a resultante (D-111)", laje_id))
    soma = sum(w * fatores[bid] for bid, w in pesos.items())
    return [(bid, pesos[bid] * fatores[bid] / soma) for bid in sorted(pesos)], avisos



class _Geo:
    def __init__(self, trechos):
        self.t = trechos

    def trecho(self, bid):
        return self.t[bid]


def _malha(rng, nx, ny, passo, buraco):
    trechos = {}
    for i in range(nx):
        for j in range(ny):
            if buraco and nx // 3 <= i <= 2 * nx // 3 and ny // 3 <= j <= 2 * ny // 3:
                continue
            x, y = i * passo + rng.uniform(-1e-3, 1e-3), j * passo
            for k, (dx, dy) in enumerate(((passo, 0.0), (0.0, passo * rng.uniform(0.7, 1.3)))):
                a, c = (x, y, 0.0), (x + dx, y + dy, 0.0)
                trechos[f"B{i:03d}{j:03d}{k}"] = (a, c, math.dist(a[:2], c[:2]))
    return trechos


@pytest.mark.parametrize("semente", range(16))
def test_partes_iguais_as_de_antes(semente):
    rng = random.Random(semente)
    trechos = _malha(rng, rng.randint(3, 14), rng.randint(3, 14), rng.choice((0.25, 0.5, 1.0)), semente % 3 == 0)
    ids = list(trechos)
    rng.shuffle(ids)
    barras = [SimpleNamespace(id=b) for b in ids]
    vigas = []
    if semente % 4 == 1:
        trechos["V1"] = ((-5.0, -5.0, 0.0), (-5.0, 20.0, 0.0), 25.0)
        vigas = ["V1"]
    geo = _Geo(trechos)
    pedacos = []
    for _ in range(rng.randint(1, 40)):       # dentro da malha, no buraco e longe dela (sem barra a menos do raio)
        x, y = rng.uniform(-3.0, 12.0), rng.uniform(-3.0, 12.0)
        ang, comp = rng.uniform(0.0, math.pi), rng.uniform(0.01, 2.0)
        pedacos.append(((x, y), (x + comp * math.cos(ang), y + comp * math.sin(ang))))
    assert cg._partes_espalhadas(geo, barras, vigas, pedacos, "L1", "L1") == \
        _partes_de_antes(geo, barras, vigas, pedacos, "L1", "L1")


def test_perto_da_caixa_nao_perde_barra_a_menos_do_raio():
    rng = random.Random(7)
    trechos = _malha(rng, 10, 10, 0.5, False)
    caixas = cg._caixas_dos_trechos(trechos)
    for _ in range(300):
        q, raio = (rng.uniform(-1.0, 6.0), rng.uniform(-1.0, 6.0)), rng.uniform(0.01, 1.0)
        filtrados = [b for b, _t in cg._perto_da_caixa(caixas, q, raio)]
        todos = [b for b, (a, c, _l) in trechos.items() if pg.distancia_ponto_segmento(q, a[:2], c[:2]) < raio]
        assert [b for b in filtrados if b in todos] == todos      # nenhuma perdida, a ordem de antes


def test_capacidades_elo_rigido_com_carga():
    """O elo com carga continua acusado (S2-ELO), e só ele; sem a carga no elo, nenhum S2-ELO."""
    from dataclasses import replace

    from estructo.analitico import contrato as ct
    from estructo.analitico.solver import snapshot as ss
    from tests.test_solver_snapshot import _portico_canto_com_diafragma
    s = _portico_canto_com_diafragma()
    elo = next(b for b in s.barras if b.tipo == "elo_rigido")
    assert not [e for e in ss.capacidades(s, "Lateral")[0] if e.codigo == "S2-ELO"]
    s2 = replace(s, cargas=s.cargas + (ct.CargaBarra("Q2", "Lateral", elo.id, (1.0, 0.0, 0.0), ()),))
    erros = [e for e in ss.capacidades(s2, "Lateral")[0] if e.codigo == "S2-ELO"]
    assert len(erros) == 1 and elo.id in erros[0].mensagem


def _livres_de_antes(r, obstaculos):
    """`somatorios._livres` como era antes do PG.28 (a base refeita para cada obstáculo), palavra por palavra."""
    from estructo.cargas import somatorios as so
    n = r.nervura
    contorno = [tuple(q) for q in r.contorno]
    return [c for c in n.vazios if pg.ponto_no_poligono(tuple(c.centro), contorno) == pg.DENTRO
            and all(pg.ponto_no_poligono(tuple(c.centro), [tuple(q) for q in f]) == pg.FORA
                    for f in r.furos if len(f) >= 3)
            and not any(pg.se_sobrepoem(so._base_do_vazio(n, c), o) for o in obstaculos)]


@pytest.mark.parametrize("semente", range(8))
def test_vazios_livres_iguais_aos_de_antes(semente):
    from estructo.cargas import somatorios as so
    from estructo.modelo.elementos import VazioLaje
    from estructo.modelo.formas_nervura import FormaNervura
    rng = random.Random(semente)
    forma = FormaNervura("ATEX 61/21", "Atex", "bidirecional", 0.21, 0.61, 0.52, 0.45, 0.61, 0.52, 0.45)
    vazios = [VazioLaje((rng.uniform(-0.5, 6.5), rng.uniform(-0.5, 6.5)), rng.choice((0.0, 0.3)), 0.0)
              for _ in range(rng.randint(0, 60))]
    nerv = SimpleNamespace(vazios=vazios, forma=forma, angulo=rng.choice((0.0, 30.0)))
    furos = [[(2.0, 2.0), (3.0, 2.0), (3.0, 3.0), (2.0, 3.0)]] if semente % 2 else []
    r = SimpleNamespace(nervura=nerv, contorno=[(0.0, 0.0), (6.0, 0.0), (6.0, 6.0), (0.0, 6.0)], furos=furos)
    obstaculos = []
    for _ in range(rng.randint(0, 6)):
        x, y = rng.uniform(0.0, 6.0), rng.uniform(0.0, 6.0)
        obstaculos.append([(x, y), (x + 0.2, y), (x + 0.2, y + 3.0), (x, y + 3.0)])
    assert so._livres(r, obstaculos) == _livres_de_antes(r, obstaculos)
