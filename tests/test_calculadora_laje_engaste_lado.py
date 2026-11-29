"""P.12c-laje5: engaste por lado na calculadora de laje (D-892).

O lado «engaste perfeito» tira a plastificação G12 só da viga comum (critério `grelha_plastifica_lajes_vigas` com escopo
de elemento nessa viga); as bordas simples e os lados de «laje vizinha igual» seguem plastificados.

Oráculo (independente do código, método das forças no próprio teste): faixa em x de lajes 3 × 12 m sobre vigas muito
rígidas (20 × 300), só o peso próprio q = 25·0,10 = 2,5 kN/m². Longe das bordas curtas, a faixa é uma viga contínua.

1. Só x1 engastado (x0 borda simples): dois vãos iguais L = 3 m, com trechos de EI/40 de 0,10 m junto dos apoios
   extremos e nenhum junto do apoio comum. Por simetria a rotação no apoio comum é nula: X ≈ −q·L²/8 = −2,8125 kN·m/m
   (Timoshenko, Resistência dos Materiais; viga engastada-apoiada). Tolerância 2 %, a do P.12c-laje3.
2. x0 vizinha igual e x1 engaste: três vãos iguais (vizinha x0 | laje | vizinha x1), apoios internos em x = 0 (trechos
   de EI/40 de 0,10 m dos dois lados, G12) e x = 3 m (sem os trechos), extremos com os trechos. Duas incógnitas
   hiperestáticas (momentos nos apoios internos), δ·X = −δ0 com δij = ∫ mi·mj/EI dx integrado pelos trapézios.
   Tolerância 3 %, a do teste da vizinha plastificada (`test_fatia_laje_continuidade`), conferida no apoio do
   engaste (x = 3 m, o objeto desta fatia). No apoio plastificado (x = 0) a grelha dá −0,607 contra −0,580 do oráculo
   (4,4 %, com a torção das vigas zerada para ler os dois lados iguais); o G12 não mudou nesta fatia (o caso de dois
   vãos do `test_fatia_laje_continuidade` passa a 1,9 %), e a diferença fica registrada no D-893 para a frente de
   análise, sem alargar a tolerância.
"""
from __future__ import annotations

import pytest

from estructo.lajes import calculadora as cl

# o oráculo plastifica o trecho todo da face ao eixo da viga (G12 de antes da D-377); ver conftest
pytestmark = pytest.mark.usefixtures("plastifica_face_ao_eixo")

Q, L, TOCO, DIV = 2.5, 3.0, 0.10, 40.0


def _tres_vaos(n=60001):
    """Momentos (kN·m/m) nos apoios internos x = 0 (plastificado) e x = L (sem plastificação) da viga contínua de três
    vãos iguais de −L a 2L; método das forças, EI = 1 fora dos trechos plastificados."""
    def w(x, a, b, plast_a, plast_b):        # peso 1/EI do vão [a, b] (EI = 1; trecho plastificado EI/40)
        return DIV if ((plast_a and x < a + TOCO) or (plast_b and x > b - TOCO)) else 1.0
    vaos = [(-L, 0.0, True, True), (0.0, L, True, False), (L, 2 * L, False, True)]
    d = [[0.0, 0.0], [0.0, 0.0]]
    d0 = [0.0, 0.0]
    for k, (a, b, pa, pb) in enumerate(vaos):
        h = (b - a) / (n - 1)
        for i in range(n):
            x = a + i * h
            peso = (0.5 if i in (0, n - 1) else 1.0) * h * w(x, a, b, pa, pb)
            s = (x - a) / (b - a)
            m0 = Q * (x - a) * (b - x) / 2
            # mj: momento do par unitário no apoio interno j (j = 0 em x = 0, j = 1 em x = L)
            m = [(s if k == 0 else (1 - s) if k == 1 else 0.0), (s if k == 1 else (1 - s) if k == 2 else 0.0)]
            for i1 in range(2):
                d0[i1] += m0 * m[i1] * peso
                for j1 in range(2):
                    d[i1][j1] += m[i1] * m[j1] * peso
    det = d[0][0] * d[1][1] - d[0][1] * d[1][0]
    x0 = (-d0[0] * d[1][1] + d0[1] * d[0][1]) / det
    x1 = (-d0[1] * d[0][0] + d0[0] * d[1][0]) / det
    return x0, x1


def test_oraculo_tres_vaos_sem_plastificacao_da_teoria_classica():
    """Conferência do próprio oráculo: sem os trechos plastificados, a contínua de três vãos iguais dá −q·L²/10 nos
    apoios internos (Timoshenko; equação dos três momentos)."""
    global DIV
    antigo, DIV = DIV, 1.0
    try:
        x0, x1 = _tres_vaos()
    finally:
        DIV = antigo
    assert x0 == pytest.approx(-Q * L ** 2 / 10, rel=1e-4) and x1 == pytest.approx(-Q * L ** 2 / 10, rel=1e-4)


def _dados(**kw):
    return cl.DadosLajeIsolada(vao_x=3.0, vao_y=12.0, h=0.10, permanente=0.0, variavel=0.0, h_viga=3.0, **kw)


def test_tipo_do_lado():
    d = _dados(continuos=("x0", "x1"), continuidade={"x1": "engaste"})
    assert [d.tipo_do_lado(lado) for lado in ("x0", "x1", "y0", "y1")] == ["vizinha", "engaste", "simples", "simples"]
    assert _dados(continuos=("y1",), continuidade="engaste").tipo_do_lado("y1") == "engaste"
    with pytest.raises(ValueError, match="continuidade"):
        cl.modelo(_dados(continuos=("x1",), continuidade={"x1": "rótula"}))
    with pytest.raises(ValueError, match="desconhecido"):
        cl.modelo(_dados(continuos=("x1",), continuidade={"z": "engaste"}))


def test_criterio_so_na_viga_comum():
    proj, ed, ter, _ = cl.modelo(_dados(continuos=("x0", "x1"), continuidade={"x1": "engaste"}))
    crit = [c for c in proj.criterios if c.chave == "grelha_plastifica_lajes_vigas"]
    assert len(crit) == 1 and crit[0].escopo == "elemento" and crit[0].valor == 0.0
    viga = next(v for v in ter.vigas if v.id == crit[0].alvo)
    assert sorted(viga.pontos) == [(3.0, 0.0), (3.0, 12.0)]


def _plastificadas_em(snap, x):
    """Barras plastificadas (G12) da malha em x que tocam a reta x = `x`."""
    nos = {n.id: n for n in snap.nos}
    return [b for b in snap.barras if b.origem[0].motivo == "malha_x_plastificada"
            and any(abs(nos[i].x - x) < 1e-6 for i in (b.no_i, b.no_j))]


def test_borda_simples_e_vizinha_continuam_plastificadas():
    from estructo.vigas import processamento as vp
    proj, ed, ter, _ = cl.modelo(_dados(continuos=("x0", "x1"), continuidade={"x1": "engaste"}))
    snap = vp.resolver_grelha(proj, ed, ter.id).snapshot
    assert _plastificadas_em(snap, 0.0) and _plastificadas_em(snap, -3.0) and _plastificadas_em(snap, 6.0)
    assert not _plastificadas_em(snap, 3.0)
    assert any(p.chave == f"grelha_plastifica_lajes_vigas@{proj.criterios[-1].alvo}" for p in snap.parametros)


def test_so_x1_engastado_contra_engastada_apoiada():
    from test_fatia_laje_continuidade import _m_na_faixa_do_meio
    proj, ed, ter, _ = cl.modelo(_dados(continuos=("x1",), continuidade={"x1": "engaste"}))
    assert _m_na_faixa_do_meio(proj, ed, ter, 3.0) == pytest.approx(-Q * L ** 2 / 8, rel=0.02)


def test_vizinha_e_engaste_contra_metodo_das_forcas_tres_vaos():
    from test_fatia_laje_continuidade import _m_na_faixa_do_meio
    x0, x1 = _tres_vaos()
    assert x0 == pytest.approx(-0.580, abs=0.002) and x1 == pytest.approx(-2.661, abs=0.002)
    proj, ed, ter, _ = cl.modelo(_dados(continuos=("x0", "x1"), continuidade={"x0": "vizinha", "x1": "engaste"}))
    m1 = _m_na_faixa_do_meio(proj, ed, ter, 3.0)
    assert m1 == pytest.approx(x1, rel=0.03)
    # o lado de vizinha igual segue plastificado: muito abaixo do engaste (oráculo: 0,580 contra 2,661)
    assert abs(_m_na_faixa_do_meio(proj, ed, ter, 0.0)) < 0.3 * abs(m1)


def test_engaste_por_lado_no_dimensionamento():
    from estructo.lajes import dimensionamento as dm
    lp = cl.calcular(_dados(continuos=("x0", "x1"), continuidade={"x0": "vizinha", "x1": "engaste"}))
    assert lp.erro is None
    viz = lp.dimensionamento.camada(dm.NEGATIVA_CONTINUIDADE, "x0")
    eng = lp.dimensionamento.camada(dm.NEGATIVA_CONTINUIDADE, "x1")
    assert viz is not None and eng is not None and eng.md > viz.md
