"""S.7b1: cascas no contrato do snapshot (`CascaAnalitica`, `CargaSuperficie`), no solver por caso, nas combinações, no
mecanismo localizado e na checagem K.6. Oráculos independentes, à mão:

1. Placa quadrada apoiada de lado a sob carga uniforme q (Timoshenko e Woinowsky-Krieger, *Theory of Plates and
   Shells*, 2.ª ed., 1959, tabela 8): w = 0,00406·q·a⁴/D no centro, com D = E·t³/(12(1 − ν²)); o coeficiente da placa
   apoiada (solução de Navier) não depende de ν. Aqui a carga entra como vetor global (peso), não como pressão.
2. Modificador de flexão f: a flecha da placa (flexão + cortante transversal, os dois multiplicados por f) é 1/f da
   flecha com f = 1 (linearidade, exata).
3. Muro em balanço (largura b, altura H, engastado na base, plano XZ), pressão triangular p0 na base a 0 no topo e peso
   próprio γ·t: por equilíbrio, exato, Σ reações horizontais = p0·b·H/2, Σ reações verticais = γ·t·b·H e momento das
   reações em torno da linha da base = p0·b·H²/6; na faixa do centro da 1.ª fileira (z = zc), a resultante de my na
   largura é p0·b·(H − zc)³/(6H) (estática do corpo livre acima do corte).
4. Combinação: 1,4·PP + 1,2·E é a soma linear dos esforços de casca dos dois casos (superposição).
"""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.analitico import checagem
from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico.solver import casca as cs
from estructo.analitico.solver import snapshot as ss

E_C30 = 0.875 * 5600.0 * math.sqrt(30.0) * 1000.0      # Ecs C30, granito (NBR 6118 8.2.8), kN/m²
NU = 0.2                                               # NBR 6118 8.2.9


def _origem(el="MURO1"):
    return (ct.OrigemAnalitica(el, 1, "casca", None, 0, 1, "teste"),)


def _no(ident, x, y, z, gl=ct.TODOS_GL):
    return ct.NoAnalitico(ident, x, y, z, gl, "C1", "P1", 0, _origem())


def _vinc(no, r):
    return ct.Vinculo(f"V{no}", no, tuple(r), (), "kN/m", False, _origem())


def _snap(nos, cascas, vinculos, cargas=(), casos=(("PP", "ELU"),), mods=None, materiais=("M",)):
    cs_ = tuple(ct.CascaAnalitica(f"S{k}", q, t, mat, mods or (("ELU", (1.0, 1.0)),), _origem())
                for k, (q, t, mat) in enumerate(cascas))
    snap = ct.AnalysisSnapshot(ct.VERSAO_ESQUEMA, 1, "h", "IV", "teste", (), tuple(nos), (), (),
                               tuple(ct.MaterialAnalitico(m, 30.0) for m in materiais), (), tuple(vinculos),
                               (ct.ConjuntoRigidez("ELU", "teste"),), (),
                               tuple(ct.CasoAnalise(c, j) for c, j in casos), (), (), (), cs_, tuple(cargas))
    return ct.com_hash(snap)


def _placa(n=16, a=1.0, t=0.01, q=1.0, mods=None):
    h = a / n
    nome = lambda i, j: f"N{i}_{j}"    # noqa: E731
    nos = [_no(nome(i, j), i * h, j * h, 3.0) for j in range(n + 1) for i in range(n + 1)]
    cascas = [((nome(i, j), nome(i + 1, j), nome(i + 1, j + 1), nome(i, j + 1)), t, "M")
              for j in range(n) for i in range(n)]
    vinc = []
    for j in range(n + 1):
        for i in range(n + 1):
            r = [True, True, False, False, False, True]
            if i in (0, n):
                r[2] = r[3] = True
            if j in (0, n):
                r[2] = r[4] = True
            vinc.append(_vinc(nome(i, j), r))
    cargas = [ct.CargaSuperficie(f"G{k}", "PP", f"S{k}", (0.0,) * 4, (0.0, 0.0, -q), _origem())
              for k in range(len(cascas))]
    return _snap(nos, cascas, vinc, cargas, mods=mods), nome(n // 2, n // 2)


def test_placa_apoiada_pelo_snapshot_com_carga_global():
    snap, centro = _placa()
    r = ss.resolver_snapshot(snap, "PP")
    d = E_C30 * 0.01 ** 3 / (12 * (1 - NU ** 2))
    assert -r.deslocamentos[centro][2] / (1.0 / d) == pytest.approx(0.00406, rel=0.02)
    assert len(r.cascas) == 256 and len(r.cascas["S0"]) == len(cs.ESFORCOS)
    assert r.eixos_cascas["S0"][2] == pytest.approx((0.0, 0.0, 1.0))


def test_modificador_de_flexao_do_conjunto():
    s1, centro = _placa(n=8)
    s2, _ = _placa(n=8, mods=(("ELU", (1.0, 0.5)),))
    w1 = ss.resolver_snapshot(s1, "PP").deslocamentos[centro][2]
    w2 = ss.resolver_snapshot(s2, "PP").deslocamentos[centro][2]
    assert w2 == pytest.approx(2.0 * w1, rel=1e-9)


def _muro(b=2.0, H=3.0, t=0.2, p0=30.0, gama=25.0, nx=2, nz=20):
    nome = lambda i, j: f"M{i}_{j}"    # noqa: E731
    nos = [_no(nome(i, j), i * b / nx, 0.0, j * H / nz) for j in range(nz + 1) for i in range(nx + 1)]
    # ordem 1-2-3-4 com x e z crescendo: e3 = (x3 − x1) × (x4 − x2) = −Y (conferido no teste)
    cascas = [((nome(i, j), nome(i + 1, j), nome(i + 1, j + 1), nome(i, j + 1)), t, "M")
              for j in range(nz) for i in range(nx)]
    vinc = [_vinc(nome(i, 0), ct.TODOS_GL) for i in range(nx + 1)]
    p = lambda z: p0 * (1 - z / H)     # noqa: E731
    cargas = []
    for k, (q, _t, _m) in enumerate(cascas):
        zs = [float(q_.split("_")[1]) * H / nz for q_ in q]
        cargas.append(ct.CargaSuperficie(f"E{k}", "E", f"S{k}", tuple(p(z) for z in zs), (0.0, 0.0, 0.0), _origem()))
        cargas.append(ct.CargaSuperficie(f"G{k}", "PP", f"S{k}", (0.0,) * 4, (0.0, 0.0, -gama * t), _origem()))
    snap = _snap(nos, cascas, vinc, cargas, casos=(("PP", "ELU"), ("E", "ELU")))
    return snap, nome, nx, nz


def test_muro_em_balanco_equilibrio_e_momento():
    b, H, t, p0, gama = 2.0, 3.0, 0.2, 30.0, 25.0
    snap, nome, nx, nz = _muro(b, H, t, p0, gama)
    e3 = ss.resolver_snapshot(snap, "E").eixos_cascas["S0"][2]
    assert e3 == pytest.approx((0.0, -1.0, 0.0))            # (x3 − x1) × (x4 − x2) com x e z crescendo: −Y
    re = ss.resolver_snapshot(snap, "E")
    rp = ss.resolver_snapshot(snap, "PP")
    base = [nome(i, 0) for i in range(nx + 1)]
    # empuxo na direção −Y (normal +e3): as reações somam +p0·b·H/2 em Y
    assert sum(re.reacoes[n][1] for n in base) == pytest.approx(p0 * b * H / 2, rel=1e-9)
    assert sum(rp.reacoes[n][2] for n in base) == pytest.approx(gama * t * b * H, rel=1e-9)
    # momento das reações em torno do eixo X na base (z = 0, y = 0): Σ RX dos nós (os braços em z são nulos)
    # o empuxo em −Y a altura z dá momento (z·e3) × (−Y) = +X na base: a reação é o oposto, em −X
    assert sum(re.reacoes[n][3] for n in base) == pytest.approx(-p0 * b * H ** 2 / 6, rel=1e-9)
    # resultante de my na 1.ª fileira (faixa de 2 elementos de largura b/2): momento do corpo livre acima de zc
    zc = H / nz / 2
    m = sum(re.cascas[f"S{i}"][cs.ESFORCOS.index("my")] for i in range(nx)) * b / nx
    # my < 0: traciona a face −e3 (+Y), a do aterro que empurra para −Y, como no muro em balanço
    assert m == pytest.approx(-p0 * b * (H - zc) ** 3 / (6 * H), rel=0.02)


def test_combinacao_soma_os_esforcos_de_casca():
    snap, _nome, _nx, _nz = _muro()
    res = cm.resolver_casos(snap)
    c = cm.CombinacaoAnalise("ELU1", "ELU", (("PP", 1.4), ("E", 1.2)))
    rc = cm.combinar(res, c)
    for k in ("S0", "S7", "S39"):
        esperado = tuple(1.4 * a + 1.2 * b for a, b in zip(res["PP"].cascas[k], res["E"].cascas[k]))
        assert rc.cascas[k] == pytest.approx(esperado, rel=1e-12, abs=1e-9)


def test_mecanismo_localizado_com_casca_sem_apoio():
    nos = [_no("A", 0, 0, 0), _no("B", 1, 0, 0), _no("C", 1, 1, 0), _no("D", 0, 1, 0)]
    snap = _snap(nos, [(("A", "B", "C", "D"), 0.2, "M")], [_vinc("A", ct.TODOS_GL), _vinc("B", (False,) * 6)])
    assert not [d for d in checagem.checar(snap) if d.codigo == "K6-NO-SOLTO"]
    snap = _snap(nos, [(("A", "B", "C", "D"), 0.2, "M")], [])
    assert any(d.codigo == "K6-SEM-APOIO" for d in checagem.checar(snap))
    with pytest.raises(ss.MecanismoLocalizado) as e:
        ss.resolver_snapshot(snap, "PP")
    assert {n for n, _gl, _els in e.value.locais} <= {"A", "B", "C", "D"}
    assert all(els == ("MURO1",) for _n, _gl, els in e.value.locais)


def test_bloqueios_da_casca():
    nos = [_no("A", 0, 0, 0), _no("B", 1, 0, 0), _no("C", 1, 1, 0), _no("D", 0, 1, 0),
           _no("E", 1, 1, 0.3), _no("G", 0, 0, 1, (False, False, True, True, True, False))]
    vinc = [_vinc("A", ct.TODOS_GL)]

    def codigos(cascas, cargas=(), mods=None):
        with pytest.raises(ss.Bloqueado) as e:
            ss.resolver_snapshot(_snap(nos, cascas, vinc, cargas, mods=mods), "PP")
        return {d.codigo for d in e.value.diagnosticos}

    assert "S2-MATERIAL" in codigos([(("A", "B", "C", "D"), 0.2, "X")])
    assert "S2-CONJUNTO" in codigos([(("A", "B", "C", "D"), 0.2, "M")], mods=(("ELS", (1.0, 1.0)),))
    assert "S7-CASCA" in codigos([(("A", "B", "E", "D"), 0.2, "M")])            # empenada
    assert "S7-CASCA" in codigos([(("A", "B", "C", "D"), 0.0, "M")])            # espessura nula
    assert "S7-CASCA" in codigos([(("A", "B", "B", "D"), 0.2, "M")])            # nó repetido
    dup = _snap(nos, [(("A", "B", "C", "D"), 0.2, "M")], vinc)
    dup = ct.com_hash(replace(dup, cascas=dup.cascas * 2))                       # id S0 repetido
    with pytest.raises(ss.Bloqueado, match="S7-CASCA"):
        ss.resolver_snapshot(dup, "PP")
    assert "S7-CASCA-GL" in codigos([(("A", "B", "C", "G"), 0.2, "M")])         # nó de grelha
    carga = ct.CargaSuperficie("X", "PP", "S9", (1.0,) * 4, (0.0,) * 3, _origem())
    assert "S7-CARGA" in codigos([(("A", "B", "C", "D"), 0.2, "M")], [carga])
