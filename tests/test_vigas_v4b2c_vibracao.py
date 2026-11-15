"""V.4b2c: vibração da viga (23.3) pela grelha, com a hipótese conservadora da D-292.

Oráculos à mão (EI constante, deformadas da resistência dos materiais):
- Rayleigh da deformada estática, ω² = g·∫p·w/∫p·w²: na biapoiada uniforme, w = q·x·(L³ − 2Lx² + x³)/(24EI),
  ∫w = qL⁵/(120EI), ∫w² = 31q²L⁹/(362880E²I²), ω² = 362880/(120·31)·g·EI/(qL⁴); na contínua de dois vãos iguais,
  w = q·x·(L³ − 3Lx² + 2x³)/(48EI) em cada vão (apoiada e engastada), integrais dos polinômios;
- Dunkerley no vão biapoiado, 1/ω² = ∫(μ/1)·ξ²(L − ξ)²/(3EIL) dξ: uniforme dá ω² = 90·EI·g/(qL⁴); com P no meio,
  soma P·L³/(48EI·g); no balanço engastado, 1/ω² = (q/g)·∫ξ³/(3EI) dξ = qL⁴/(12EI·g).
Tolerâncias: rel 1e-4 no Rayleigh (diagrama a cada 1/64 m, regra do ponto médio) e rel 1e-3 no Dunkerley e no EI
pelo trabalho virtual (M amostrado a cada 1/64 m: erro da corda q·Δ²/8); o Rayleigh e o Dunkerley da biapoiada
diferem 4 %, bem acima delas.
"""
from __future__ import annotations

import dataclasses
import math
from types import SimpleNamespace

import pytest
from numpy.polynomial import Polynomial as Pol

from estructo import avisos as av
from estructo.vigas import central
from estructo.vigas import servico as sv
from estructo.vigas.esforcos import DIGITADO, ELS_FREQ, DiagramaViga, EsforcoViga

from tests.test_vigas_v6_armacao import PASSO, _biapoiada, _dois_vaos, _viga

G = 9.80665
EI = 2.68e7 * 0.20 * 0.50 ** 3 / 12                       # kN·m²
Q, L = 14.0, 5.0


def _esf(diag):
    return EsforcoViga("V1", DIGITADO, (dataclasses.replace(diag, nome="FREQ1", tipo=ELS_FREQ),))


def _deformada(ws, xs):
    return sv.Deformada("V1", "FREQ1", tuple(xs), tuple(ws))


def _dunk(ei=EI, q=Q, ell=L):
    return math.sqrt(90 * ei * G / (q * ell ** 4)) / (2 * math.pi)


def _w_biap(x, ei=EI):
    return Q * x * (L ** 3 - 2 * L * x ** 2 + x ** 3) / (24 * ei)


def _grade(c):
    return [i * PASSO for i in range(int(round(c / PASSO)) + 1)]


def test_biapoiada_rayleigh_e_dunkerley():
    xs = _grade(L)
    vib = sv.vibracao(_deformada([_w_biap(x) for x in xs], xs), _esf(_biapoiada(Q, L)), _viga([0.0, L]))
    f_ray = math.sqrt(362880 / (120 * 31) * G * EI / (Q * L ** 4)) / (2 * math.pi)
    assert vib.f_sistema == pytest.approx(f_ray, rel=1e-4)
    [(k, f)] = vib.f_vaos
    assert k == 1 and f == pytest.approx(_dunk(), rel=1e-3)
    assert f < vib.f_sistema and vib.governa == "vão 1" and vib.f == f
    assert vib.f_crit == 4.0 and vib.ok and vib.avisos == () and vib.pulados == ()


def test_continua_rayleigh_e_dunkerley_por_vao():
    xs = _grade(2 * L)
    forma = Pol([0, L ** 3, 0, -3 * L, 2]) * (Q / (48 * EI))   # w(u) no vão, u da ponta apoiada

    def w(x):
        return forma(x if x <= L else 2 * L - x)
    vib = sv.vibracao(_deformada([w(x) for x in xs], xs), _esf(_dois_vaos(Q, L)), _viga([0.0, L, 2 * L]))
    i1, i2 = forma.integ(), (forma * forma).integ()
    f_ray = math.sqrt(G * (i1(L) - i1(0)) / (i2(L) - i2(0))) / (2 * math.pi)
    assert vib.f_sistema == pytest.approx(f_ray, rel=1e-4)
    assert [k for k, _ in vib.f_vaos] == [1, 2]
    for _, f in vib.f_vaos:
        assert f == pytest.approx(_dunk(), rel=1e-3)
    assert vib.f_sistema > vib.f and vib.governa == "vão 1"


def test_carga_concentrada_no_meio_entra_em_dunkerley():
    """Biapoiada com q e P = q·L no meio: 1/ω² = qL⁴/(90EI·g) + P·L³/(48EI·g); a média uniforme da carga
    (q + P/L) daria frequência maior, contra a segurança."""
    P = Q * L
    xs = _grade(L)
    i = xs.index(L / 2)
    ms = [Q * x * (L - x) / 2 + P * min(x, L - x) / 2 for x in xs]
    vs = [Q * (L / 2 - x) + (P / 2 if x < L / 2 else -P / 2) for x in xs]
    xs2, ms2, vs2 = xs[:i + 1] + xs[i:], ms[:i + 1] + ms[i:], vs[:i] + [Q * 0 + P / 2, -P / 2] + vs[i + 1:]
    diag = DiagramaViga("F", ELS_FREQ, tuple(xs2), tuple(ms2), tuple(vs2))

    def w(x):
        u = min(x, L - x)
        return _w_biap(x) + P * u * (3 * L ** 2 - 4 * u ** 2) / (48 * EI)
    vib = sv.vibracao(_deformada([w(x) for x in xs], xs), EsforcoViga("V1", DIGITADO, (diag,)), _viga([0.0, L]))
    inv = Q * L ** 4 / (90 * EI * G) + P * L ** 3 / (48 * EI * G)
    [(_, f)] = vib.f_vaos
    assert f == pytest.approx(1 / math.sqrt(inv) / (2 * math.pi), rel=1e-3)
    assert f < _dunk(q=2 * Q)                                 # a massa no meio baixa a frequência


def test_balanco_dunkerley_engastado():
    """Balanço de 2 m a partir do centro do pilar: w = q·x²(6L² − 4Lx + x²)/(24EI), raiz sem giro;
    1/ω² = qL⁴/(12EI·g)."""
    lb = 2.0
    xs = _grade(lb)
    ms = [-Q * (lb - x) ** 2 / 2 for x in xs]
    vs = [Q * (lb - x) for x in xs]
    diag = DiagramaViga("F", ELS_FREQ, tuple(xs), tuple(ms), tuple(vs))
    w = [Q * x ** 2 * (6 * lb ** 2 - 4 * lb * x + x ** 2) / (24 * EI) for x in xs]
    viga = _viga([0.0], balanco_dir=lb)
    vib = sv.vibracao(_deformada(w, xs), EsforcoViga("V1", DIGITADO, (diag,)), viga)
    [(_, f)] = vib.f_vaos
    assert f == pytest.approx(math.sqrt(12 * EI * G / (Q * lb ** 4)) / (2 * math.pi), rel=1e-3)
    # a raiz girando (corpo rígido θ·x somado) não muda o EI equivalente nem a frequência do balanço
    girada = sv.vibracao(_deformada([wi + 0.002 * x for wi, x in zip(w, xs)], xs),
                         EsforcoViga("V1", DIGITADO, (diag,)), viga)
    assert girada.f_vaos[0][1] == pytest.approx(f, rel=1e-6)


def test_abaixo_de_1_2_fcrit_vira_aviso_e_erro_na_central():
    """EI/100: Dunkerley ≈ 1,2 Hz < 1,2·4 Hz (escritórios)."""
    ei = EI / 100
    xs = _grade(L)
    vib = sv.vibracao(_deformada([_w_biap(x, ei) for x in xs], xs), _esf(_biapoiada(Q, L)), _viga([0.0, L]))
    assert vib.f == pytest.approx(_dunk(ei), rel=1e-3) and not vib.ok and vib.f_min == pytest.approx(4.8)
    assert any("abaixo de 1,2·fcrit = 4,80 Hz" in a for a in vib.avisos)
    r = central.ResultadoVigaEdificio("T1", "V1", None, erro="teste", vibracao=vib)
    lista = central.avisos_de_vigas(None, SimpleNamespace(pavimentos=[]), [r])
    [a] = [a for a in lista if a.codigo == "VIG-08"]
    assert a.gravidade == av.ERRO and "4,80 Hz" in a.mensagem and "vão 1" in a.mensagem
    assert not any("Frequência natural de" in x.mensagem for x in lista if x.codigo == "VIG-06")


def test_vao_sem_flecha_para_baixo_nao_fica_verificado():
    """Vão 2 levantado (deformada para cima): fica sem estimativa e a vibração não é dada como verificada."""
    xs = _grade(2 * L)
    w = [_w_biap(x) if x <= L else -_w_biap(x - L) for x in xs]
    vib = sv.vibracao(_deformada(w, xs), _esf(_dois_vaos(Q, L)), _viga([0.0, L, 2 * L]))
    assert vib.pulados == (2,) and not vib.ok
    assert any(a.startswith("Vão 2: sem flecha") for a in vib.avisos)


def test_entradas_invalidas():
    xs = [0.0, L]
    with pytest.raises(ValueError):
        sv.vibracao(_deformada([0.0, 0.0], xs), _esf(_biapoiada(Q, L)), _viga([0.0, L]), caso="piscina")
    with pytest.raises(ValueError):
        sv.vibracao(_deformada([0.0, 0.0], xs), EsforcoViga("V1", DIGITADO, ()), _viga([0.0, L]))
    sem_v = DiagramaViga("F", ELS_FREQ, (0.0, L), (0.0, 0.0))
    with pytest.raises(ValueError, match="não traz V"):
        sv.vibracao(_deformada([0.0, 0.0], xs), EsforcoViga("V1", DIGITADO, (sem_v,)), _viga([0.0, L]))


def test_piso_nunca_abaixo_de_3_hz_e_aviso_da_modal():
    """Emenda 1:2026 de 23.3: a frequência do piso nunca abaixo de 3 Hz. Com fcrit = 2 Hz (hipotético, fora da Tabela
    23.1), 1,2·fcrit = 2,4 Hz e o mínimo fica 3 Hz: 2,9 Hz não passa. A Central lembra que a frequência é estimativa
    até a análise modal (23.3 pede a modal)."""
    vib = sv.VibracaoViga("escritorio", 2.0, 2.9, (), (), ())
    assert vib.f_min == 3.0 and not vib.ok
    assert sv.VibracaoViga("escritorio", 2.0, 3.0, (), (), ()).ok           # 3,0 Hz atende (só abaixo é vedado)
    assert sv.VibracaoViga("escritorio", 4.0, 4.9, (), (), ()).f_min == pytest.approx(4.8)
    r = central.ResultadoVigaEdificio("T1", "V1", None, erro="teste", vibracao=sv.VibracaoViga("escritorio", 4.0, 9.0,
                                                                                               (), (), ()))
    lista = central.avisos_de_vigas(None, SimpleNamespace(pavimentos=[]), [r])
    assert not [a for a in lista if a.codigo == "VIG-08"]
    assert any(a.codigo == "VIG-06" and "análise modal" in a.mensagem for a in lista)
