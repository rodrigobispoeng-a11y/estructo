"""U.15b (28/11/2026): αb, λ1, M1d,mín e M2 de cada direção escritos passo a passo na memória do pilar (15.8.2 e
15.8.3.3.2), pelo que o motor analisou na combinação que governa a seção intermediária. A memória não calcula: o motor
passa a guardar a análise de esbeltez de cada direção (`secoes_lance.DirecaoLance.esbeltez`), fora da comparação.

Oráculo à mão (sem o código), caso A do `test_memorial_m1_pilares`: pilar 20 × 50 cm, C30, ℓe = 3,00 m,
Nd = 1200 kN, Mx,topo = 20 kN·m, My,topo = 10 kN·m, base sem momento; pilar-padrão com curvatura aproximada.

Direção y (My, h = 0,20 m):
- M1d,mín = Nd·(0,015 + 0,03·h) = 1200·(0,015 + 0,006) = 25,20 kN·m = 2,57 tf·m;
- M_A = 10 kN·m < M1d,mín → αb = 1,00 (15.8.2, caso d);
- e1/h = (10/1200)/0,20 = 0,042; λ1 = (25 + 12,5·0,042)/1,00 = 25,5 → 35,0 (limite inferior);
- λ = 3,00·√12/0,20 = 52,0 ≥ 35,0: 2ª ordem calculada; M1d,A = máx(10; 25,20) = 25,20 kN·m;
- ν = Nd/(Ac·fcd) = 1200/(0,10·21 428,6) = 0,560; 1/r = 0,005/(h·(ν + 0,5)) = 0,005/(0,20·1,060) = 0,023585 1/m
  (≤ 0,005/h = 0,025);
- Md,tot = αb·M1d,A + Nd·ℓe²/10·1/r = 25,20 + 1200·0,90·0,023585 = 25,20 + 25,47 = 50,67 kN·m = 5,17 tf·m;
  M2 = 25,47 kN·m = 2,60 tf·m.

Direção x (Mx, h = 0,50 m):
- M1d,mín = 1200·(0,015 + 0,015) = 36,00 kN·m = 3,67 tf·m; M_A = 20 < 36 → αb = 1,00;
- e1/h = (20/1200)/0,50 = 0,033; λ1 = 25,4 → 35,0; λ = 3,00·√12/0,50 = 20,8 < 35,0: 2ª ordem dispensada;
  Md = M1d,A = 36,00 kN·m = 3,67 tf·m.
"""
from __future__ import annotations

import math

import pytest

from estructo import memoria as me
from estructo.pilares.calculadora import DadosPilar, calcular
from estructo.pilares.memoria_pilar import memoria_do_pilar
from estructo.pilares.processamento import LanceProcessado, PilarProcessado

KN_TF = 9.80665


def _br(v, casas=2):
    return f"{v:.{casas}f}".replace(".", ",")


@pytest.fixture(scope="module")
def memoria():
    return _memoria(False)


def _memoria(minimo_so_envoltoria):
    # D-1081: o oráculo acima é com o M1d,mín na seção intermediária (critério `pilares_minimo_so_envoltoria` = não)
    from estructo.pilares.opcoes import OpcoesPilar
    d = DadosPilar(b=0.20, h=0.50, comprimento=3.0, le_x=3.0, le_y=3.0, fck=30.0, cobrimento=0.03, n=1200.0,
                   mx_topo=20.0, my_topo=10.0, vx=20.0, vy=30.0,
                   opcoes=OpcoesPilar(minimo_so_envoltoria=minimo_so_envoltoria))
    la = LanceProcessado("T", "Térreo", 0.0, 3.0, 0.20, 0.50, [], calcular(d))
    return memoria_do_pilar(PilarProcessado("p1", "P1", [la]), fck=30.0, cobrimento=0.03)


def _direcao(m, rotulo):
    sec = next(s for s in m.secoes if s.titulo.startswith("Térreo: esbeltez"))
    cvs = [b for b in sec.blocos if isinstance(b, me.ChaveValor)]
    i = next(k for k, b in enumerate(sec.blocos) if isinstance(b, me.Paragrafo) and b.texto.startswith(rotulo))
    return dict(next(b for b in sec.blocos[i:] if isinstance(b, me.ChaveValor)).pares), cvs


def test_direcao_y_com_segunda_ordem(memoria):
    pares, _ = _direcao(memoria, "Direção y")
    m_min = 1200.0 * (0.015 + 0.03 * 0.20)
    assert pares["M1d,mín = Nd·(0,015 + 0,03·h)"] == f"{_br(m_min / KN_TF)} tf·m"           # 2,57
    assert pares["αb (15.8.2)"].startswith("1,00")
    assert pares["e1/h = M1d,A/(Nd·h)"] == _br(10.0 / 1200.0 / 0.20, 3)                    # 0,042
    assert pares["λ1 = (25 + 12,5·e1/h)/αb, 35 ≤ λ1 ≤ 90"] == "35,0"
    lam = 3.0 * math.sqrt(12) / 0.20
    assert pares["λ × λ1"] == f"{_br(lam, 1)} ≥ 35,0: 2ª ordem local calculada"
    nu = 1200.0 / (0.20 * 0.50 * 30e3 / 1.4)
    inv_r = min(0.005 / (0.20 * (nu + 0.5)), 0.005 / 0.20)
    m2 = 1200.0 * 3.0 ** 2 / 10.0 * inv_r
    assert pares["M1d,A (com o mínimo)"] == f"{_br(m_min / KN_TF)} tf·m"
    assert pares["Md,tot (15.8.3.3)"] == f"{_br((m_min + m2) / KN_TF)} tf·m"                # 5,17
    assert pares["M2 = Md,tot − M1d,A"] == f"{_br(m2 / KN_TF)} tf·m"                        # 2,60


def test_direcao_x_dispensada(memoria):
    pares, cvs = _direcao(memoria, "Direção x")
    m_min = 1200.0 * (0.015 + 0.03 * 0.50)
    assert pares["M1d,mín = Nd·(0,015 + 0,03·h)"] == f"{_br(m_min / KN_TF)} tf·m"           # 3,67
    assert pares["e1/h = M1d,A/(Nd·h)"] == _br(20.0 / 1200.0 / 0.50, 3)                    # 0,033
    lam = 3.0 * math.sqrt(12) / 0.50
    assert pares["λ × λ1"] == f"{_br(lam, 1)} < 35,0: 2ª ordem local dispensada"
    assert pares["Md,tot (15.8.3.3)"] == f"{_br(m_min / KN_TF)} tf·m"
    assert pares["M2 = Md,tot − M1d,A"] == "0,00 tf·m"
    assert len(cvs) == 3                                       # λ do lance + uma por direção


def test_resultado_do_motor_nao_muda():
    """O registro da análise fica fora da comparação: a seção é igual com ou sem ele."""
    from estructo.pilares.secoes_lance import DirecaoLance, SecaoLance
    a = SecaoLance("C1", "intermediaria", 1.0, 2.0, 3.0, "x")
    b = SecaoLance("C1", "intermediaria", 1.0, 2.0, 3.0, "x", (DirecaoLance(1, 0, 1, 1, nd=5.0, h=0.2),) * 2)
    assert a == b and hash(a) == hash(b)


def test_minimo_so_pela_envoltoria_d1081():
    """D-1081 (padrão, como o TQS): na seção intermediária entra o M1d,A real e o mínimo fica na envoltória mínima.
    À mão, direção y: M1d,A = 10 kN·m = 1,02 tf·m; Md,tot = 10 + 25,47 = 35,47 kN·m = 3,62 tf·m (M2 igual, a curvatura
    não depende de M1). Direção x (dispensada): Md = M1d,A = 20 kN·m = 2,04 tf·m."""
    m = _memoria(True)
    nu = 1200.0 / (0.20 * 0.50 * 30e3 / 1.4)
    m2 = 1200.0 * 3.0 ** 2 / 10.0 * min(0.005 / (0.20 * (nu + 0.5)), 0.005 / 0.20)
    rot = "M1d,A (real; o mínimo fica na envoltória mínima, 15.3.2)"
    pares, _ = _direcao(m, "Direção y")
    assert pares[rot] == f"{_br(10.0 / KN_TF)} tf·m"
    assert pares["Md,tot (15.8.3.3)"] == f"{_br((10.0 + m2) / KN_TF)} tf·m"
    assert pares["M2 = Md,tot − M1d,A"] == f"{_br(m2 / KN_TF)} tf·m"
    pares, _ = _direcao(m, "Direção x")
    assert pares[rot] == pares["Md,tot (15.8.3.3)"] == f"{_br(20.0 / KN_TF)} tf·m"
