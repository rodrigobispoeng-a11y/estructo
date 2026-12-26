"""SE.4a2 (D-2811, D-2817): o radier processado no TQS V26.8.42 (EST-RADIER, o modelo sintético de `tools/obra_padrao_radier_tqs.py`: 12 × 7 m × 60 cm,
BEL 249,83 tf/m por nó, Modelo VI) contra o Estructo. Oráculos lidos no FOR0002M.GRE, no FOR0002M.RSX e nas faixas do TQS, caso Permanente
(1 tf/m² nas lajes dos dois pisos)."""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico.grelha import MOTIVO_BASE_ELASTICA
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.fundacoes import radier as ra
from tools.obra_padrao_radier_tqs import KV, TF, projeto_radier

K = KV * 0.35 ** 2                                 # kN/m por nó: 249,83 tf/m
CASO = "Permanente"


def _projeto(kx: float = 0.0, ky: float = 0.0):
    proj = projeto_radier()
    fund = proj.edificios[0].pavimentos[0]
    fund.lajes[0] = replace(fund.lajes[0], base_elastica_kv=0.0, base_elastica=K, base_elastica_horizontal=[kx, ky])
    return proj, proj.edificios[0]


@pytest.fixture(scope="module")
def tqs():
    proj, ed = _projeto()
    portico = pm.portico_resolvido(proj, ed, "radier")
    return proj, ed, portico


def _do_solo(snap):
    return [v for v in snap.vinculos if any(o.motivo == MOTIVO_BASE_ELASTICA for o in v.origem)]


def test_molas_nos_mesmos_cruzamentos(tqs):
    """733 molas: os 35 × 21 cruzamentos da malha, bordos x = 0, y = 0 e y = 7 dentro, menos os cantos (0; 0) e (0; 7). As oito sob os pilares
    ficam somadas na base deles."""
    snap = tqs[2][0]
    solo, nos = _do_solo(snap), {n.id: n for n in snap.nos}
    assert sum(dict(v.molas)["UZ"] for v in solo) == pytest.approx(733 * K)
    assert all(v.restricoes == (True, True, False, False, False, False) for v in solo)          # RRE000
    xy = [(round(nos[v.no].x, 2), round(nos[v.no].y, 2)) for v in solo]
    assert sum(y == 0.0 for _x, y in xy) == sum(y == 7.0 for _x, y in xy) == 34 and sum(x == 0.0 for x, _y in xy) == 19
    assert not any(x == 12.0 for x, _y in xy)
    # nenhuma barra ao longo do bordo
    assert not [b for b in snap.barras if b.tipo == "grelha_laje" and nos[b.no_i].z == nos[b.no_j].z == 0.0
                and any(nos[b.no_i].y == nos[b.no_j].y == y for y in (0.0, 7.0))]


def test_molas_horizontais_digitadas():
    """«BEL 249.83,10,20»: o .GRE passa de RRE000 a EEE000 com 10 e 20 tf/m por nó."""
    solo = _do_solo(pm.portico_resolvido(*_projeto(10.0 * TF, 20.0 * TF), "radier")[0])
    assert all(v.restricoes == (False,) * 6 for v in solo)
    assert [sum(dict(v.molas)[g] for v in solo) for g in ("UX", "UY")] == pytest.approx([733 * 10.0 * TF, 733 * 20.0 * TF])


def test_recalque_reacao_e_momentos(tqs):
    """Recalque máximo 1,034 mm em (5,95; 7,00) e mínimo 0,272 mm em (0; 3,50); momentos de pico por metro: embaixo 7,46 (x) e 4,72 (y), em cima
    2,50 e 2,92 tf·m/m. Tolerância de 2 %, a dos esforços da obra-padrão."""
    snap, resultados = tqs[2][:2]
    nos, r = {n.id: n for n in snap.nos}, resultados[CASO]
    w = {(round(nos[v.no].x, 2), round(nos[v.no].y, 2)): -1000.0 * float(r.deslocamentos[v.no][2]) for v in _do_solo(snap)}
    assert w[5.95, 7.0] == max(w.values()) == pytest.approx(1.034, rel=0.02)
    assert w[0.0, 3.5] == min(w.values()) == pytest.approx(0.272, rel=0.02)
    # reação, tf, na linha x = 5,95: y → R
    for y, tf in ((0.0, 0.2579), (0.7, 0.2371), (1.75, 0.1743), (2.8, 0.1204), (4.2, 0.1205), (6.3, 0.2375)):
        assert w[5.95, y] * K / 1000.0 / TF == pytest.approx(tf, rel=0.02)
    radier = tqs[1].pavimentos[0].lajes[0].id
    pico = {}
    for b in snap.barras:
        if b.tipo != "grelha_laje" or b.origem[0].elemento_id != radier:
            continue
        direcao = "x" if abs(nos[b.no_i].y - nos[b.no_j].y) < 1e-6 else "y"
        ests = cm.estacoes(snap, b.id)
        for e in cm.esforcos_nas_estacoes(snap, r, b.id, [ests[0], ests[-1]]):
            m = -float(e[4]) / 0.35 / TF
            pico[direcao, m > 0] = max(pico.get((direcao, m > 0), 0.0), abs(m))
    assert [pico["x", True], pico["y", True], pico["x", False], pico["y", False]] == pytest.approx([7.46, 4.72, 2.50, 2.92], rel=0.02)


def test_armadura_como_a_do_tqs(tqs):
    """As calculada do TQS: embaixo em x Mk 16,13 tf·m/m → 9,31 cm²/m; o resto na mínima, 9,00. A malha mínima cobre o pico: sem reforço. Os seis
    pilares pedem armadura de punção, também como no TQS."""
    proj, ed, portico = tqs
    (r,) = ra.do_edificio(proj, ed, portico)
    pico = max(z.m["inferior"] for z in r.trechos if z.direcao == "x")
    assert 0.80 * pico / 1.4 / TF == pytest.approx(16.13, rel=0.02)
    assert [m.as_min for m in r.malhas] == pytest.approx([9.0] * 4)
    assert all(m.as_efetiva >= 9.31 for m in r.malhas) and not r.reforcos
    assert len(r.puncao) == 6 and all(p.resultado.precisa_armadura and p.ok for p in r.puncao)


def test_puncao_como_a_do_tqs(tqs):
    """SE.4c (D-2815): τSd a 2d nos seis pilares: 0,44, 0,43, 0,42, 0,42, 0,45 e 0,45 MPa. Tolerância de 6 %: aqui o d é o das barras reais, 54,6
    contra 56,5 cm, 1 tf vale 9,80665 kN (o TQS usa 10) e o TQS termina o contorno do P1 e do P2 num vértice junto de x = 0."""
    proj, ed, portico = tqs
    (r,) = ra.do_edificio(proj, ed, portico)
    assert [p.resultado.c1.tau_sd for p in r.puncao] == pytest.approx([0.44, 0.43, 0.42, 0.42, 0.45, 0.45], rel=0.06)


ESTACAS_TQS = {"E1": (3.43, 1.07, 8.4744), "E3": (3.5, 6.0, 8.7341), "E4": (8.5, 1.0, 8.3836), "E5": (8.5, 3.5, 6.8917), "E6": (8.5, 6.0, 8.3431)}


def test_carga_das_estacas_no_est_radier_est():
    """SE.5c (D-2819): o mesmo radier com estacas de 5000 tf/m, processado no TQS em 24/12/2026 (EST-RADIER-EST, FOR0002M.RSX, caso 1: peso próprio,
    permanente e variável). x, y e reação em tf. A E2, no nó (3,5; 3,5) da malha, ficou sem a mola dela no TQS: aqui ela não entra, para comparar
    os mesmos modelos. Tolerância de 2 %, a dos esforços da obra-padrão."""
    from types import SimpleNamespace

    from estructo.fundacoes import radier_estacas as re
    from estructo.modelo.elementos import EstacaRadier
    proj, ed = _projeto()
    pav = ed.pavimentos[0]
    laje = pav.lajes[0]
    laje.estacas = [EstacaRadier(n, x=x, y=y, comprimento=10.0, mola_vertical=5000.0 * TF) for n, (x, y, _r) in ESTACAS_TQS.items()]
    snap, resultados, combs = pm.portico_resolvido(proj, ed, "radier")[:3]
    lidas = re.ler(SimpleNamespace(snapshot=snap, resultados=resultados, combinacoes=combs), laje, re.do_radier(proj, ed, pav, laje, pav.cota))
    for e in lidas:
        assert e.cargas["CAR1"] / TF == pytest.approx(ESTACAS_TQS[e.nome][2], rel=0.02), e.nome
    # E5: ligada a (8,4; 3,5), (8,75; 3,5), (8,4; 3,15) e (8,4; 3,85)
    nos = {n.id: (round(n.x, 2), round(n.y, 2)) for n in snap.nos}
    ligados = {nos[b.no_j if nos[b.no_i] == (8.5, 3.5) else b.no_i] for b in snap.barras
               if b.tipo == "elo_rigido" and (8.5, 3.5) in (nos[b.no_i], nos[b.no_j])}
    assert ligados == {(8.4, 3.5), (8.75, 3.5), (8.4, 3.15), (8.4, 3.85)}
