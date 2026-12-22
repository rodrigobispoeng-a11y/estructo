"""Item 11 do 3º ranking de desempenho (13/12/2026): calculadora de estaca, `armadura._esforcos` mais rápido.

Não há cálculo novo: as contas da flexão composta da seção circular (NBR 6118, 17.2.2, domínios com pivôs 10 ‰, 3,5 ‰
e 2 ‰ a 3h/7) são as mesmas, na mesma ordem. O oráculo é a própria rotina de antes, copiada aqui palavra por palavra
(`_esforcos_antes`): o (N, M) novo tem de ser IGUAL, bit a bit, ao de antes em todas as linhas neutras e ângulos, e
a verificação inteira da estaca (MRd, ângulo crítico, usos) tem de sair igual com uma e com a outra.
"""
import math
import random

import pytest

from estructo.fundacoes.estacas import calculadora as ce
from estructo.fundacoes.estacas.fundacalc import armadura as arm
from estructo.fundacoes.estacas.fundacalc.armadura import EPS_C2, EPS_CU, EPS_SU, ES_KPA


def _esforcos_antes(sec, x, ang, faixas=60):
    """A rotina de antes do item 11 (main 9e1a571), sem mudança."""
    h, r = 2 * sec.r, sec.r
    ys = [r - (bx * math.cos(ang) + by * math.sin(ang)) for bx, by in sec.barras]
    d = max(ys) if ys else h
    x23 = EPS_CU / (EPS_CU + EPS_SU) * d
    if x < x23:
        phi = EPS_SU / (d - x)
    elif x <= h:
        phi = EPS_CU / x
    else:
        phi = EPS_C2 / (x - (1 - EPS_C2 / EPS_CU) * h)
    n = m = 0.0
    dy = h / faixas
    for k in range(faixas):
        y = (k + 0.5) * dy
        e = phi * (x - y)
        if e > 0:
            s = sec.sig_c * (1 - (1 - min(e, EPS_C2) / EPS_C2) ** 2)
            f = s * 2 * math.sqrt(max(r * r - (y - r) ** 2, 0.0)) * dy
            n += f
            m += f * (r - y)
    for y in ys:
        f = max(-sec.fyd, min(sec.fyd, ES_KPA * phi * (x - y))) * sec.a_barra
        n += f
        m += f * (r - y)
    return n, m


def _secoes():
    for d_m, n, phi in ((0.30, 6, 10.0), (0.40, 6, 12.5), (0.50, 8, 16.0), (0.80, 12, 20.0), (0.25, 4, 8.0)):
        a = arm.Armadura(n_barras=n, phi_l_mm=phi)
        yield arm._secao(d_m, a, 0.85 * 25e3 / 1.4, 500e3 / 1.15)
    yield arm._Secao(0.2, [], 0.0, 0.85 * 20e3 / 1.4, 500e3 / 1.15)       # trecho sem armadura


def test_esforcos_iguais_bit_a_bit():
    rnd = random.Random(11)
    for sec in _secoes():
        h = 2 * sec.r
        xs = [-1e4 * h, 1e4 * h, 0.0, 1e-9, h, 3 * h / 7, 1.5 * h] + [rnd.uniform(-2 * h, 3 * h) for _ in range(300)]
        for ang in (0.0, math.pi / 12, math.pi / 7, 1.0):
            for x in xs:
                for _vez in range(2):                     # a segunda sai da memória da seção
                    assert arm._esforcos(sec, x, ang) == _esforcos_antes(sec, x, ang), (sec.r, x, ang)


def test_mrd_igual_ao_de_antes(monkeypatch):
    sec = next(_secoes())
    novos = [arm._mrd(sec, nd, a) for nd in (-200.0, 0.0, 150.0, 900.0) for a in (0.0, math.pi / 18)]
    monkeypatch.setattr(arm, "_esforcos", _esforcos_antes)
    sec2 = next(_secoes())
    antes = [arm._mrd(sec2, nd, a) for nd in (-200.0, 0.0, 150.0, 900.0) for a in (0.0, math.pi / 18)]
    assert novos == antes


@pytest.mark.parametrize("carga", [None, 250.0, 600.0])
def test_verificacao_da_calculadora_igual(monkeypatch, carga):
    """A armadura mínima e a verificação da calculadora (exemplo padrão), com e sem carga de projeto."""
    r = ce.calcular(ce.DadosEstacaIsolada())
    novo = ce.armar(r, carga)
    monkeypatch.setattr(arm, "_esforcos", _esforcos_antes)
    antes = ce.armar(ce.calcular(ce.DadosEstacaIsolada()), carga)
    assert novo.armadura == antes.armadura
    assert (novo.nrd_min, novo.nrd_max) == (antes.nrd_min, antes.nrd_max)
    assert novo.secoes == antes.secoes
    assert [(v.item, v.calculado, v.limite, v.ok) for v in novo.verificacoes] == \
        [(v.item, v.calculado, v.limite, v.ok) for v in antes.verificacoes]
