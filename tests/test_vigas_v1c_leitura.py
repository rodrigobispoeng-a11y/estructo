"""V.1c: posição das estações pela projeção do ponto físico no eixo da viga (pórtico com ligação no pilar), barra no
sentido contrário ao eixo e aviso de dupla redução (D-288).

Oráculos à mão:
- fixture da frente Análise (`test_ponto_estacao.snapshot_com_offsets`): offsets (0,15; 0,10; 0) e (−0,20; 0,10;
  −0,25) na barra de x = 0 a 1; o trecho deformável vai de x = 0,15 a 0,80, e a estação no meio projeta em s = 0,475;
- pórtico de dois pilares 40 × 20 a 5 m (`test_portico_espacial._portico_simples`): trecho rígido até a face menos
  0,3·h = 0,05 m, trecho deformável de s = 0,05 a 4,95 (Ld = 4,90). A carga Q da viga nos 5 m vai toda para o trecho
  deformável (D-59): w = Q·5/Ld. Com simetria, só a estática: V(0,05) = −V(4,95) = w·Ld/2 = Q·5/2 e M(meio) − M(ponta) = w·Ld²/8 = V(0,05)·Ld/4, sem depender
  da rigidez dos pilares;
- viga biapoiada da grelha com uma barra invertida: M(x) = q·x·(L − x)/2 e V = q·(L/2 − x) (estática).
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico import portico
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import elementos as el
from estructo.vigas import dimensionamento as dm
from estructo.vigas import leitura as lt
from estructo.vigas.esforcos import DIGITADO, ELU, SOLVER, EsforcoViga
from test_ponto_estacao import L as L_DEF, snapshot_com_offsets
from test_portico_espacial import _portico_simples
from test_solver_snapshot import _grelha_v1

# D-2238: oráculos com a carga da viga inteira no trecho deformável (padrão anterior)
pytestmark = pytest.mark.usefixtures("carga_viga_no_rigido_antes_d2238")

Q = 10.0
ELU1 = cm.CombinacaoAnalise("ELU1", cb.ELU, (("Permanente", 1.4),))
EIXO_V1 = ((0.0, 0.0), (4.0, 0.0))


def _vid(s):
    return next(o.elemento_id for b in s.barras if b.tipo == "grelha_viga" for o in b.origem if o.papel == "barra")


def test_posicao_pela_projecao_do_ponto_fisico_com_offsets():
    """Só a geometria (a grelha com offset horizontal não se resolve: a fixture serve à posição). Viga em +x; na barra
    com offsets, x local vai de A a C."""
    s, b = snapshot_com_offsets()
    eixos = {x.id: ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)) for x in s.barras}     # viga em +x
    eixos[b.id] = ((0.65 / L_DEF, 0.0, -0.25 / L_DEF),) + eixos[b.id][1:]
    vid = _vid(s)
    pontos, _ = lt.estacoes_da_viga(s, eixos, lt.barras_da_viga(s, vid), vid, 4, EIXO_V1)
    da_barra = [(sv, e) for sv, bb, e in pontos if bb.id == b.id]
    assert da_barra[0][0] == pytest.approx(0.15) and da_barra[-1][0] == pytest.approx(0.80)
    meio = next(sv for sv, e in da_barra if abs(e.x - L_DEF / 2) < 1e-9)
    assert meio == pytest.approx(0.475)
    outras = [sv for sv, bb, _e in pontos if bb.id != b.id]
    assert min(outras) == pytest.approx(1.0) and max(outras) == pytest.approx(4.0)


def test_portico_com_ligacao_no_pilar_pela_estatica():
    proj, ed, _p1, _p2, v1 = _portico_simples()
    v1.cargas.append(el.CargaAplicada("Permanente", Q))
    s = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    r = cm.resolver_casos(s)
    c = cm.CombinacaoAnalise("G", cb.ELU, (("Permanente", 1.0),))
    with pytest.raises(lt.ErroLeitura, match="informe o eixo"):
        lt.esforco_do_solver(s, r, [c], v1.id, tipo=lt.PORTICO)
    e = lt.esforco_do_solver(s, r, [c], v1.id, tipo=lt.PORTICO, divisoes=10, eixo=((0.0, 0.0), (5.0, 0.0)))
    d = e.diagramas[0]
    ld = 4.90
    assert d.x[0] == pytest.approx(0.05, abs=1e-9) and d.x[-1] == pytest.approx(4.95, abs=1e-9)
    v0 = d.v[0]
    assert v0 == pytest.approx(Q * 5.0 / 2, rel=1e-9) and d.v[-1] == pytest.approx(-v0, rel=1e-9)
    assert d.valor("v", 2.5) == pytest.approx(0.0, abs=1e-9)
    assert d.m[0] == pytest.approx(d.m[-1], rel=1e-9) and d.m[0] < 0          # engastamento parcial nos pilares
    assert d.valor("m", 2.5) - d.m[0] == pytest.approx(v0 * ld / 4, rel=1e-9)


def _invertida():
    """`_grelha_v1` com a segunda barra da viga (x de 1 a 2) do nó j para o nó i (sentido −1 na origem)."""
    s = _grelha_v1(Q)
    vid = _vid(s)
    alvo = next(b for b in lt.barras_da_viga(s, vid) if abs(s.no(b.no_i).x - 1.0) < 1e-9)
    origem = tuple(replace(o, sentido=-1) if o.elemento_id == vid and o.papel == "barra" else o for o in alvo.origem)
    barras = tuple(replace(b, no_i=b.no_j, no_j=b.no_i, origem=origem) if b.id == alvo.id else b for b in s.barras)
    return ct.com_hash(replace(s, barras=barras)), vid


@pytest.mark.parametrize("com_eixo", [False, True])
def test_barra_invertida_na_convencao_da_viga(com_eixo):
    s, vid = _invertida()
    r = cm.resolver_casos(s)
    e = lt.esforco_do_solver(s, r, [ELU1], vid, divisoes=4, eixo=EIXO_V1 if com_eixo else None)
    d = e.do_tipo(ELU)[0]
    L = 4.0
    assert list(d.x) == sorted(d.x) and d.x[0] == pytest.approx(0.0) and d.x[-1] == pytest.approx(L)
    for x, m, v, t in zip(d.x, d.m, d.v, d.t):
        assert m == pytest.approx(1.4 * Q * x * (L - x) / 2, abs=1e-9)
        assert v == pytest.approx(1.4 * Q * (L / 2 - x), abs=1e-9)
        assert t == pytest.approx(0.0, abs=1e-9)


def test_aviso_de_dupla_reducao_so_no_solver_com_delta():
    diag = ()
    solver = EsforcoViga("V", SOLVER, diag, "solver", ())
    digitado = EsforcoViga("V", DIGITADO, diag, "digitado", ())
    assert "D-288" in dm.aviso_dupla_reducao(solver, 0.85)
    assert dm.aviso_dupla_reducao(solver, 1.0) is None
    assert dm.aviso_dupla_reducao(digitado, 0.85) is None
