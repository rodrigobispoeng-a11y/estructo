"""LP.7b: cortante ao longo da RPU com a protensão (NBR 6118:2023, 19.4.1 e 11.7.1; hipóteses na D-1237).

Oráculo à mão, sem o código do Estructo. Faixa biapoiada de vão L = 8 m, largura 1 m, h = 20 cm, carga de cálculo
w = 10 kN/m²: M(s) = w·s·(L − s)/2, Vd = dM/ds = w·(L/2 − s) (em s = 1 m: 30 kN/m).
Cabo parabólico com flecha f = 6 cm para baixo no meio: z(s) = z0 − 4f·s·(L − s)/L², dz/ds = −4f·(L − 2s)/L²
(em s = 1: −0,0225; sen θ = −0,0225/√(1 + 0,0225²) = −0,022494). P∞ = 600 kN/m: Vp = P·sen θ = −13,4966 kN/m,
oposta a Vd (alivia, γp = 0,9): VSd = |30 − 0,9·13,4966| = 17,853 kN/m.
VRd1 (19.4.1): d = 20 − 3,5 = 16,5 cm; C30 fct,m = 0,3·30^(2/3) = 2,8965 MPa, fctd = 0,7·2,8965/1,4 = 1,44825 MPa,
τRd = 0,25·fctd = 0,36206 MPa; σcp = 0,9·600/0,20 = 2700 kN/m² = 2,7 MPa; k = 1, ρ1 = 0:
VRd1 = (0,36206·1,2 + 0,15·2,7)·1000·0,165 = 138,51 kN/m.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import pytest

from estructo.lajes import cortante_rpu as cr

L, W, F, P, H = 8.0, 10.0, 0.06, 600.0, 0.20


def _cabo(sinal=1.0):
    return SimpleNamespace(z=lambda x_cm: 100.0 * (0.10 - sinal * 4 * F * (x_cm / 100) * (L - x_cm / 100) / L ** 2))


def _ev(sinal=1.0, apoios=()):
    return SimpleNamespace(p_por_metro=P, comprimento=L, cabo=_cabo(sinal), apoios=list(apoios),
                           secao_em=lambda s: SimpleNamespace(altura=H), tensao_media=lambda s: P / H / 1000.0)


def _env(carga=W):
    s = [round(0.1 * i, 6) for i in range(81)]
    return SimpleNamespace(s=s, largura=1.0, combinacoes=["ELU1", "QP"],
                           total=[[carga * x * (L - x) / 2.0, 0.0] for x in s])


def _em(res, s):
    return next(e for e in res.estacoes if abs(e.s - s) < 1e-6)


def test_vrd1_a_mao():
    assert cr.vrd1(0.165, 30.0, 2.7) == pytest.approx((0.25 * 0.7 * 0.3 * 30 ** (2 / 3) / 1.4 * 1.2 + 0.405) * 165,
                                                       rel=1e-9)
    assert cr.vrd1(0.165, 30.0, 2.7) == pytest.approx(138.51, abs=0.01)


def test_cabo_alivia_com_gama_09():
    res = cr.verificar(_ev(), _env(), ["ELU1"], 30.0)
    e = _em(res, 1.0)
    sen = -0.0225 / math.sqrt(1 + 0.0225 ** 2)
    assert e.vd == pytest.approx(30.0, rel=1e-9)
    assert e.vp == pytest.approx(P * sen, rel=1e-6)
    assert e.vsd == pytest.approx(30.0 + 0.9 * P * sen, rel=1e-6)          # 17,853
    assert e.sigma_cp == pytest.approx(2.7)
    assert e.vrd1 == pytest.approx(138.51, abs=0.01) and e.ok and res.ok
    e7 = _em(res, 7.0)                                                    # do outro lado, os dois sinais trocam
    assert e7.vd == pytest.approx(-30.0, rel=1e-9) and e7.vsd == pytest.approx(e.vsd, rel=1e-6)


def test_cabo_ao_contrario_agrava_com_gama_12():
    res = cr.verificar(_ev(sinal=-1.0), _env(), ["ELU1"], 30.0)
    e = _em(res, 1.0)
    assert e.vsd == pytest.approx(30.0 + 1.2 * P * 0.0225 / math.sqrt(1 + 0.0225 ** 2), rel=1e-6)   # 46,196


def test_nao_verifica_perto_dos_apoios():
    """Viga até d = 16,5 cm da face; pilar até 2d = 33 cm (o resto é punção)."""
    ev = _ev(apoios=[(0.0, 0.2, "V1", "Viga"), (3.9, 4.1, "P1", "Pilar")])
    ss = {round(e.s, 6) for e in cr.verificar(ev, _env(), ["ELU1"], 30.0).estacoes}
    assert 0.3 not in ss and 0.4 in ss
    assert 3.6 not in ss and 3.5 in ss and 4.4 not in ss and 4.5 in ss


def test_falha_com_aviso():
    """w = 100 kN/m²: em s = 0,4, Vd = 100·(4 − 0,4) = 360 kN/m ≫ VRd1."""
    res = cr.verificar(_ev(apoios=[(0.0, 0.2, "V1", "Viga")]), _env(100.0), ["ELU1"], 30.0)
    assert not res.ok and res.avisos and "19.4.1" in res.avisos[0]


def test_sem_elu():
    res = cr.verificar(_ev(), _env(), ["X"], 30.0)
    assert not res.estacoes and res.avisos


# --- no Detalhar todas (grelha de verdade) ---------------------------------------------------------------------------
from test_lajes_protendidas_detalhar import exemplo  # noqa: E402,F401,F811  (fixture)


def test_detalhar_todas_leva_a_cortante_ao_relatorio(exemplo):
    """O relatório geral traz a linha da cortante de cada RPU; cada estação confere com a fórmula de 19.4.1 e com
    VSd = |Vd + γp·Vp| (γp 0,9 se alivia, 1,2 se agrava)."""
    from estructo.lajes import detalhar_rpus as dt
    _proj, ed, pav, _rpu, g, central = exemplo
    res = dt.detalhar_todas(g, ed, pav, 0, {**central, "cortante_com_protensao": "Sim"}, "06/12/2026")
    ct = res.rpus[0].cortante
    assert ct is not None and ct.estacoes
    for e in ct.estacoes:
        gama = 0.9 if e.vd * e.vp < 0 else 1.2
        assert e.vsd == pytest.approx(abs(e.vd + gama * e.vp), rel=1e-9, abs=1e-9)
        assert e.vrd1 == pytest.approx(cr.vrd1(e.d, float(ed.fck_do_pavimento(pav)), e.sigma_cp), rel=1e-12)
    texto = dt.relatorio(res, ed.nome, pav.nome, "06/12/2026")
    assert "Cortante (19.4.1, por metro)" in texto and "sem atender à cortante" in texto


def test_derivada_nas_pontas_usa_a_vizinha():
    """M = [0, 1, 4, 9, 2] (a última cai, efeito do corte na ponta): centrais 2, 4, −1 em s = 1, 2, 3; pontas copiam."""
    assert cr.derivada([0, 1, 2, 3, 4], [0, 1, 4, 9, 2]) == pytest.approx([2, 2, 4, -1, -1])


def test_padrao_sem_a_protensao_a_favor_como_o_tqs_d2240(exemplo):
    """D-2240 (Eng. Rodrigo, 13/12/2026, padrões = TQS; D-1237: o VRd1 das lajes do TQS não tem o 0,15·σcp): com o
    padrão, σcp = 0 e o cabo só entra quando agrava a cortante (γp 1,2); o alívio não entra (γp 0)."""
    from estructo.lajes import detalhar_rpus as dt
    _proj, ed, pav, _rpu, g, central = exemplo
    padrao = {k: v for k, v in central.items() if k != "cortante_com_protensao"}
    ct = dt.detalhar_todas(g, ed, pav, 0, padrao, "06/12/2026").rpus[0].cortante
    assert ct is not None and ct.estacoes
    fck = float(ed.fck_do_pavimento(pav))
    for e in ct.estacoes:
        gama = 0.0 if e.vd * e.vp < 0 else 1.2
        assert e.sigma_cp == 0.0
        assert e.vsd == pytest.approx(abs(e.vd + gama * e.vp), rel=1e-9, abs=1e-9)
        assert e.vrd1 == pytest.approx(cr.vrd1(e.d, fck, 0.0), rel=1e-12)
