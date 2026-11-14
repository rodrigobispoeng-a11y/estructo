"""V.4b2c: vibração da viga (23.3) pela grelha, com a hipótese conservadora da D-292.

Oráculos à mão (EI constante, carga uniforme q, deformadas da resistência dos materiais):
- biapoiada: w = q·x·(L³ − 2Lx² + x³)/(24EI); ∫w = qL⁵/(120EI) e ∫w² = 31q²L⁹/(362880E²I²), então o Rayleigh da
  deformada estática dá ω² = g·∫w/∫w² = 362880/(120·31)·g·EI/(qL⁴); o vão biapoiado tem o 1º modo exato
  f = (π/(2L²))·√(EI·g/q);
- contínua de dois vãos iguais: em cada vão w = q·x·(L³ − 3Lx² + 2x³)/(48EI) (apoiada e engastada); o 1º modo da
  contínua de vãos iguais é o alternado, com a frequência do vão biapoiado (π/(2L²))·√(EI·g/q), que a hipótese do
  vão equivalente recupera pelo trabalho virtual e que governa sobre o Rayleigh da deformada no mesmo sentido.
Tolerância rel 1e-3: o diagrama de M é amostrado a cada 1/64 m (corda da parábola) e as integrais são numéricas.
"""
from __future__ import annotations

import dataclasses
import math

import pytest

from estructo.vigas import servico as sv
from estructo.vigas.esforcos import DIGITADO, ELS_FREQ, EsforcoViga

from tests.test_vigas_v6_armacao import PASSO, _biapoiada, _dois_vaos, _viga

G = 9.80665
EI = 2.68e7 * 0.20 * 0.50 ** 3 / 12                       # kN·m²
Q, L = 14.0, 5.0


def _esf(diag):
    return EsforcoViga("V1", DIGITADO, (dataclasses.replace(diag, nome="FREQ1", tipo=ELS_FREQ),))


def _deformada(ws, xs):
    return sv.Deformada("V1", "FREQ1", tuple(xs), tuple(ws))


def _f_vao(ei=EI):
    return math.pi / (2 * L ** 2) * math.sqrt(ei * G / Q)


def test_biapoiada_rayleigh_e_vao_equivalente():
    xs = [i * PASSO for i in range(int(L / PASSO) + 1)]
    w = [Q * x * (L ** 3 - 2 * L * x ** 2 + x ** 3) / (24 * EI) for x in xs]
    vib = sv.vibracao(_deformada(w, xs), _esf(_biapoiada(Q, L)), _viga([0.0, L]))
    f_ray = math.sqrt(362880 / (120 * 31) * G * EI / (Q * L ** 4)) / (2 * math.pi)
    assert vib.f_sistema == pytest.approx(f_ray, rel=1e-3)
    [(k, f)] = vib.f_vaos
    assert k == 1 and f == pytest.approx(_f_vao(), rel=1e-3)
    assert f < vib.f_sistema and vib.governa == "vão 1" and vib.f == f
    assert vib.f_crit == 4.0 and vib.ok and vib.avisos == ()


def test_continua_governa_o_modo_alternado():
    xs = [i * PASSO for i in range(int(2 * L / PASSO) + 1)]

    def w(x):
        u = x if x <= L else 2 * L - x
        return Q * u * (L ** 3 - 3 * L * u ** 2 + 2 * u ** 3) / (48 * EI)
    vib = sv.vibracao(_deformada([w(x) for x in xs], xs), _esf(_dois_vaos(Q, L)), _viga([0.0, L, 2 * L]))
    assert [k for k, _ in vib.f_vaos] == [1, 2]
    for _, f in vib.f_vaos:
        assert f == pytest.approx(_f_vao(), rel=1e-3)
    assert vib.f_sistema > 1.2 * vib.f and vib.governa.startswith("vão")


def test_abaixo_de_1_2_fcrit_vira_aviso():
    """EI/100: f = (π/(2L²))·√(EI·g/(100q)) ≈ 1,2 Hz < 1,2·4 Hz (escritórios)."""
    ei = EI / 100
    xs = [i * PASSO for i in range(int(L / PASSO) + 1)]
    w = [Q * x * (L ** 3 - 2 * L * x ** 2 + x ** 3) / (24 * ei) for x in xs]
    vib = sv.vibracao(_deformada(w, xs), _esf(_biapoiada(Q, L)), _viga([0.0, L]))
    assert vib.f == pytest.approx(_f_vao(ei), rel=1e-3) and vib.f < 4.8 and not vib.ok
    assert vib.f_min == pytest.approx(4.8)
    assert any("abaixo de 1,2·fcrit = 4,80 Hz" in a for a in vib.avisos)


def test_caso_desconhecido_e_sem_diagrama():
    xs = [0.0, L]
    with pytest.raises(ValueError):
        sv.vibracao(_deformada([0.0, 0.0], xs), _esf(_biapoiada(Q, L)), _viga([0.0, L]), caso="piscina")
    with pytest.raises(ValueError):
        sv.vibracao(_deformada([0.0, 0.0], xs), EsforcoViga("V1", DIGITADO, ()), _viga([0.0, L]))


def test_vibracao_excessiva_na_central():
    from types import SimpleNamespace

    from estructo import avisos as av
    from estructo.vigas import central
    ei = EI / 100
    xs = [i * PASSO for i in range(int(L / PASSO) + 1)]
    w = [Q * x * (L ** 3 - 2 * L * x ** 2 + x ** 3) / (24 * ei) for x in xs]
    vib = sv.vibracao(_deformada(w, xs), _esf(_biapoiada(Q, L)), _viga([0.0, L]))
    r = central.ResultadoVigaEdificio("T1", "V1", None, erro="teste", vibracao=vib)
    lista = central.avisos_de_vigas(None, SimpleNamespace(pavimentos=[]), [r])
    [a] = [a for a in lista if a.codigo == "VIG-08"]
    assert a.gravidade == av.ERRO and "4,80 Hz" in a.mensagem and "vão 1" in a.mensagem
    assert not any("Frequência natural de" in x.mensagem for x in lista if x.codigo == "VIG-06")
