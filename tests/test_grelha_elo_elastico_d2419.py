"""D-2419 (21/12/2026, .GRE do TQS V25 do modelo de geometria VI.11c e da obra-padrão; dados só no material privado).

No .GRE do TQS as barras que ligam a laje e a viga ao pilar são RIGID: material 2 com 10 vezes o E e o G do concreto
(MATERIAIS: CONCR 2,684E+06, RIGID 2,684E+07 tf/m²) e a seção 1 (1 × 1 m, I = b·h³/12; torção do retângulo sem
divisor); 34 no Piso 1 da geometria, 57 no Piso 2 da obra-padrão. Elas são elásticas: junto do P2 girado da geometria a
nervura x = 6,257 entre duas delas leva 4,75 tf ao nó da V1 e o trecho da V1 dentro do pilar 0,279 tf (soma dos casos
2 a 4 do FOR0003M.GRE, pelo `tools/bench/gre_tqs_solver.py`, igual ao RSX); com as RIGID 1000 vezes mais rígidas, 0 e
0,015 tf, os números do Estructo com o elo de corpo rígido (Vk esq. da V1 7,46 × 5,01 kN). Critério
`grelha_elo_elastico_tqs` (1, como o TQS; 0 corpo rígido).

Oráculos:
1. solver: viga biapoiada (V1 20×50 de `test_solver_snapshot`, C30, q = 5 kN/m, L = 4, barras de 1 m) com o trecho
   x = 1..2 trocado por um elo elástico (1 × 1 m, 10·E): flecha no meio pelo trabalho virtual,
   δ = ∫ M·m / (E·I(x)) dx, com a carga só fora do trecho (o elo não leva carga), m = x/2 até o meio e (L − x)/2
   depois, exata por Simpson nos trechos (integrando até cúbico); com o elo de corpo rígido, 1/(E·I) = 0 no trecho;
2. gerador: no Piso 1 do modelo de geometria montado pelo Estructo, com o critério, todo elo com comprimento tem a seção
   1 × 1 m e o material de 10·E; sem ele, nenhum.
"""
import math
from dataclasses import replace

import pytest

from estructo.analitico import contrato as ct
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio
from test_grelha_pavimento import _gerar
from test_solver_snapshot import E_C30, _grelha_v1
from tools.obra_padrao_geo_tqs import projeto_geometria

Q, L = 5.0, 4.0
I_VIGA = 0.20 * 0.50 ** 3 / 12
I_RIGID = 1.0 / 12


def _simpson(f, a, b):
    return (b - a) / 6 * (f(a) + 4 * f((a + b) / 2) + f(b))


def _com_elo(elastico: bool):
    s = _grelha_v1(Q)
    alvo = next(b for b in s.barras if {round(s.no(b.no_i).x, 6), round(s.no(b.no_j).x, 6)} == {1.0, 2.0})
    secao = ct.SecaoAnalitica("S_RIGID", "Retangular", 1.0, I_RIGID, I_RIGID, 0.0, 0.0,
                              1.0 * 1.0 ** 3 * (1 / 3 - 0.21 * (1 - 1 / 12)), False, (("b", 1.0), ("h", 1.0)))
    concreto = s.materiais[0]
    rigid = replace(concreto, id="C30_RIGID", fator_e=10.0)
    elo = replace(alvo, tipo="elo_rigido", secao_id="S_RIGID" if elastico else "",
                  material_id=rigid.id if elastico else "", modificadores=(("grelha", (1.0, 1.0, 1.0, 1.0)),))
    cargas = tuple(c for c in s.cargas if c.barra_id != alvo.id)
    return replace(s, barras=tuple(elo if b.id == alvo.id else b for b in s.barras), cargas=cargas,
                   secoes=(*s.secoes, secao), materiais=(concreto, rigid), hash=""), alvo


@pytest.mark.parametrize("elastico", [True, False])
def test_flecha_no_meio_pelo_trabalho_virtual(elastico):
    s, elo = _com_elo(elastico)
    assert ss.elo_elastico(next(b for b in s.barras if b.id == elo.id)) is elastico
    r = ss.resolver_snapshot(s, "Permanente")
    meio = next(n.id for n in s.nos if abs(n.x - 2.0) < 1e-9 and abs(n.y) < 1e-9)
    # a carga do trecho 1..2 sai com a barra (o elo não leva carga, `snapshot.capacidades`)
    esperado = _flecha_sem_carga_no_trecho(E_C30 * 10 * I_RIGID if elastico else None)
    assert r.deslocamentos[meio][2] == pytest.approx(-esperado, rel=1e-6)


def _flecha_sem_carga_no_trecho(ei_trecho):
    """Como `_flecha_meio`, com a carga q só fora do trecho 1..2 (o elo não leva carga, `snapshot.capacidades`).
    Reações: R1 = q·(1·3,5 + 2·1) / 4 = 6,875 kN; R2 = q·3 − R1 = 8,125 kN. M(x) por trechos."""
    r1 = Q * (1 * 3.5 + 2 * 1.0) / L
    assert r1 == pytest.approx(6.875)

    def M(x):
        carga = Q * min(x, 1.0) * (x - min(x, 1.0) / 2)                 # 0..1
        if x > 2.0:
            carga += Q * (x - 2.0) ** 2 / 2                               # 2..x
        return r1 * x - carga

    def m(x):
        return x / 2 if x <= L / 2 else (L - x) / 2
    ei = E_C30 * I_VIGA
    total = 0.0
    for a, b in ((0, 1), (1, 2), (2, 3), (3, 4)):
        f = (lambda x: M(x) * m(x))
        if (a, b) == (1, 2):
            if ei_trecho is not None:
                total += _simpson(f, a, b) / ei_trecho
        else:
            total += _simpson(f, a, b) / ei
    return total


def test_elo_elastico_mais_flexivel_que_o_rigido():
    flex = _flecha_sem_carga_no_trecho(E_C30 * 10 * I_RIGID)
    rig = _flecha_sem_carga_no_trecho(None)
    assert flex > rig and flex / rig - 1 < 1e-2      # 10·E e 1 × 1 m: quase rígido, mas não corpo rígido


def _elos(valor):
    proj = projeto_geometria()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    if valor is not None:
        proj.criterios.append(Criterio("grelha_elo_elastico_tqs", valor, "edifício", ed.id))
    s = _gerar(proj, ed, pav)
    assert s.erros == []
    pos = {n.id: (n.x, n.y) for n in s.nos}
    return s, [b for b in s.barras if b.tipo == "elo_rigido" and math.dist(pos[b.no_i], pos[b.no_j]) > 1e-4]


def test_gerador_com_o_criterio_elos_como_a_barra_rigid_do_tqs():
    s, elos = _elos(None)                      # padrão: ligado
    assert elos
    secoes = {x.id: x for x in s.secoes}
    mats = {x.id: x for x in s.materiais}
    for b in elos:
        assert ss.elo_elastico(b)
        assert dict(secoes[b.secao_id].dimensoes) == {"b": 1.0, "h": 1.0}
        assert mats[b.material_id].fator_e == 10.0 and mats[b.material_id].fck == mats[s.materiais[0].id].fck


def test_gerador_sem_o_criterio_corpo_rigido():
    _s, elos = _elos(0.0)
    assert elos and not any(ss.elo_elastico(b) for b in elos)
