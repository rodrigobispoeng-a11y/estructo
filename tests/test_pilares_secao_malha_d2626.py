"""D-2626 (VI.11d2s9): na seção retangular do pilar, o encurtamento limite do concreto vale no centro do quadro extremo de
uma malha de 20 × 20 e o Es das barras é 2100 tf/cm², como o TQS Pilar (critério `pilares_secao_malha_tqs`).

Oráculo à mão (NBR 6118:2023, 8.2.10.1, 17.2.2): 40 × 40, C40, 2 + 2 ø20 a 15 cm do centro, CA-50 em kgf/cm². O centro do
quadro extremo fica a 40/20/2 = 1 cm da face (z = ±19 cm). No plano com 3,5 ‰ em z = +19 e zero em z = −19:
- 2 ‰ a 38 · 2/3,5 = 21,714 cm do zero, z = +2,714 cm; o retângulo de tensões vai dali à face (17,286 cm);
- σ = 0,85 · 40/1,4 = 24,286 MPa; Nc = 24286 · 0,40 · (0,17286 + 2/3 · 0,21714) = 3085,4 kN;
- Mc = 24286 · 0,40 · (0,17286 · 0,11357 − 0,14476 · 0,05429) = 114,4 kN·m (parábola: centro a 5/8 do zero);
- barras: 3,1316 ‰ (escoa, 426,38 MPa) e 0,3684 ‰ · 205,94 GPa = 75,87 MPa; menos o concreto, 402,09 e 67,75 MPa;
  Ns = 295,2 kN e Ms = 31,5 kN·m.
N = 3380,7 kN; M = 145,9 kN·m.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np
import pytest

from estructo import criterios as cr
from estructo.concreto.secao import Aco, Barra, Concreto, SecaoConcreto
from estructo.concreto.secao.elu import momento_resistente, plano_de_ruina
from estructo.pilares.arranjos import ArranjoRetangular
from estructo.pilares.as_necessario import _passa, secao_escalada
from estructo.pilares.opcoes import OpcoesPilar, opcoes_dos_criterios

TF = 9.80665
OPCOES = OpcoesPilar(materiais_kgf_tqs=True, secao_malha_tqs=True)


def _secao(divisoes: int) -> SecaoConcreto:
    aco = OPCOES.aco_calculo()
    barras = [Barra(x, y, 20.0, aco) for x in (-0.15, 0.15) for y in (-0.15, 0.15)]
    return SecaoConcreto.retangular(Concreto(40.0), 0.40, 0.40, barras, divisoes_malha=divisoes)


def test_plano_de_ruina_no_centro_do_quadro_extremo():
    p = plano_de_ruina(_secao(20), math.pi / 2, 2.0)
    assert p.em(0.0, 0.19) == pytest.approx(3.5e-3)
    assert p.em(0.0, -0.19) == pytest.approx(0.0, abs=1e-12)
    assert p.em(0.0, 0.20) == pytest.approx(3.5e-3 * 0.39 / 0.38)           # a face passa dos 3,5 ‰


def test_momento_resistente_pela_conta_a_mao():
    sig = 0.85 * 40000.0 / 1.4
    par = 0.38 * 2.0 / 3.5
    ret = 0.39 - par
    nc = sig * 0.40 * (ret + 2.0 / 3.0 * par)
    mc = sig * 0.40 * (ret * (0.20 - ret / 2) + 2.0 / 3.0 * par * (-0.19 + 5.0 / 8.0 * par))
    a = 2 * math.pi * 0.02 ** 2 / 4
    s1 = 490332.5 / 1.15 - sig
    e2 = 3.5e-3 * 0.04 / 0.38
    s2 = e2 * 205939650.0 - sig * (1.0 - (1.0 - e2 / 2e-3) ** 2)
    n, m = nc + a * (s1 + s2), mc + a * 0.15 * (s1 - s2)
    assert (nc, mc, n, m) == (pytest.approx(3085.4, abs=0.1), pytest.approx(114.4, abs=0.1),
                              pytest.approx(3380.7, abs=0.1), pytest.approx(145.9, abs=0.1))
    r = momento_resistente(_secao(20), n, math.pi / 2)
    assert abs(r.mx) == pytest.approx(m, rel=1e-6)
    assert abs(momento_resistente(_secao(0), n, math.pi / 2).mx) < m          # na borda resiste menos


def test_so_a_secao_retangular_muda():
    retangulo = SecaoConcreto.retangular(Concreto(40.0), 0.40, 0.60, divisoes_malha=20)
    assert np.abs(retangulo.fibras_do_limite()).max(axis=0) == pytest.approx([0.19, 0.285])
    ele = [(0, 0), (0.6, 0), (0.6, 0.2), (0.2, 0.2), (0.2, 0.6), (0, 0.6)]
    trapezio = [(0, 0), (0.6, 0), (0.4, 0.3), (0.2, 0.3)]
    for contorno in (ele, trapezio):
        s = SecaoConcreto(Concreto(40.0), [np.array(contorno, dtype=float)], divisoes_malha=20)
        assert np.array_equal(s.fibras_do_limite(), s.extremos())
    circulo = SecaoConcreto.circular(Concreto(40.0), 0.40, divisoes_malha=20)
    assert np.array_equal(circulo.fibras_do_limite(), circulo.extremos())


def test_nucleo_compilado_igual_ao_python(monkeypatch):
    from estructo.concreto.secao import elu
    momentos = [(60.0, 80.0), (-90.0, 40.0), (0.0, 100.0)]
    com = [elu.aproveitamentos_n_constante(_secao(20), n, momentos) for n in (300.0, 1500.0, 3000.0)]
    monkeypatch.setattr(elu, "_elu_nucleo", lambda secao: None)
    for n, antes in zip((300.0, 1500.0, 3000.0), com):
        s = _secao(20)
        s.concreto = Concreto(40.0, gama_c=1.4000000001)          # outro conteúdo: não reaproveita a memória
        assert elu.aproveitamentos_n_constante(s, n, momentos) == pytest.approx(antes, rel=1e-7)


def test_das_opcoes_ate_a_secao_do_calculo():
    from estructo.pilares.calculadora import DadosPilar, calcular
    d = DadosPilar(b=0.40, h=0.40, comprimento=2.8, le_x=2.8, le_y=2.8, fck=40.0, n=2000.0, mx_topo=100.0, opcoes=OPCOES)
    r = calcular(d)
    assert r.escolha.secao.divisoes_malha == 20
    assert all(b.aco.es == pytest.approx(205939.65) for b in r.escolha.secao.barras)


# regressão, não oráculo: o 20 saiu do ajuste a estas e a outras linhas do TQS (D-2626)
# (fck, lado cm, barras paralelas a x e a y, ø, φt, N tf, Mx e My tf·cm, As nec. cm²) da LISPIL (só leitura)
LISPIL = [(40, 40, 5, 5, 12.5, 6.3, 297.1, 1249.8, -1506.7, 18.76), (40, 40, 4, 3, 16.0, 6.3, 297.1, 1249.8, -1506.7, 18.69),
          (40, 40, 3, 2, 20.0, 6.3, 297.1, 1249.8, -1506.7, 17.91), (40, 40, 3, 2, 25.0, 8.0, 297.1, 1249.8, -1506.7, 18.50),
          (40, 40, 5, 5, 12.5, 6.3, 292.5, 1204.0, 1522.6, 17.40), (40, 40, 4, 3, 16.0, 6.3, 292.5, 1204.0, 1522.6, 17.51),
          (40, 40, 3, 2, 20.0, 6.3, 292.5, 1204.0, 1522.6, 16.80), (40, 40, 3, 2, 25.0, 8.0, 292.5, 1204.0, 1522.6, 17.20)]


def _as_nec(caso, opcoes) -> float:
    fck, lado, nx, ny, phi, phi_t, n, mx, my, _ = caso
    h = lado / 100.0
    barras = ArranjoRetangular(nx, ny, phi).barras(h, h, cobrimento=0.03, estribo_mm=phi_t, aco=opcoes.aco_calculo())
    s = SecaoConcreto.retangular(Concreto(opcoes.fck_calculo(fck)), h, h, barras, divisoes_malha=opcoes.divisoes_malha)
    q = [SimpleNamespace(combinacao="", estacao="", n=n * TF, mx=mx * TF / 100, my=my * TF / 100)]
    lo, hi = 0.2, 2.0
    while hi - lo > 1e-3:
        f = 0.5 * (lo + hi)
        lo, hi = (lo, f) if _passa(secao_escalada(s, f), q) else (f, hi)
    return hi * s.area_aco * 1e4


@pytest.mark.parametrize("caso", LISPIL)
def test_as_necessario_como_a_lispil(caso):
    assert _as_nec(caso, OPCOES) == pytest.approx(caso[-1], rel=0.015)
    assert _as_nec(caso, OpcoesPilar(materiais_kgf_tqs=True)) > 1.015 * caso[-1]         # a borda pede mais aço


def test_criterio_e_opcoes():
    d = cr.POR_CHAVE["pilares_secao_malha_tqs"]
    assert d.tipo == "sim/não" and d.padrao is True
    o = opcoes_dos_criterios()
    assert o.divisoes_malha == 20 and o.aco_calculo().es == pytest.approx(205939.65)
    assert OpcoesPilar().divisoes_malha == 0 and "aco" not in OpcoesPilar().kw_arranjo()
    assert OpcoesPilar(secao_malha_tqs=True).aco_calculo() == Aco(500.0, es=2100.0 * 98.0665)


# VI.11g7 (D-2431, revisão): C70 com fcd = 700/1,4 kgf/cm² e εc2, εcu, n e ηc da classe 70. Regressão com a obra-padrão
# EST-OP-CAR (bx, by m; barras // x e // y; ø; φt; N tf; Mx, My tf·cm; As nec. cm² da ASFOCS)
ASFOCS_C70 = [(0.4, 0.5, 4, 4, 16.0, 6.3, 581.6, 0.0, 2062.7, 21.6), (0.4, 0.5, 4, 4, 16.0, 6.3, 581.6, 1233.8, 1458.6, 23.81),
              (0.4, 0.5, 3, 3, 20.0, 6.3, 581.6, 1233.8, 1458.6, 23.53), (0.4, 0.5, 2, 3, 25.0, 8.0, 581.6, 1233.8, 1458.6, 23.15)]


@pytest.mark.parametrize("caso", ASFOCS_C70)
def test_c70_com_os_coeficientes_da_classe(caso):
    bx, by, nx, ny, phi, phi_t, n, mx, my, alvo = caso

    def nec(classe):
        barras = ArranjoRetangular(nx, ny, phi).barras(bx, by, cobrimento=0.04, estribo_mm=phi_t, aco=OPCOES.aco_calculo())
        s = SecaoConcreto.retangular(Concreto(OPCOES.fck_calculo(70.0), fck_classe=classe), bx, by, barras,
                                     divisoes_malha=OPCOES.divisoes_malha)
        q = [SimpleNamespace(combinacao="", estacao="", n=n * TF, mx=mx * TF / 100, my=my * TF / 100)]
        lo, hi = 0.2, 2.0
        while hi - lo > 1e-3:
            f = 0.5 * (lo + hi)
            lo, hi = (lo, f) if _passa(secao_escalada(s, f), q) else (f, hi)
        return hi * s.area_aco * 1e4
    assert nec(70.0) == pytest.approx(alvo, rel=0.015)
    assert nec(0.0) < 0.93 * alvo                          # os coeficientes de 68,65 MPa pediam menos aço


def test_coeficientes_do_diagrama_saem_da_classe():
    """À mão, C70: ηc = (40/70)^(1/3) = 0,82983; εc2 = 2 + 0,085·20^0,53 = 2,4159 ‰; εcu = 2,6 + 35·0,2⁴ = 2,656 ‰;
    n = 1,4 + 23,4·0,2⁴ = 1,43744; σpico = 0,85·0,82983·68,64655/1,4 = 34,586 MPa."""
    fck = OPCOES.fck_calculo(70.0)
    c = Concreto(fck, fck_classe=OPCOES.fck_classe(fck))
    assert (c.fck, c.fck_classe) == (pytest.approx(68.64655), 70.0)
    assert c.eta_c == pytest.approx(0.82983, abs=1e-5) and c.n == pytest.approx(1.43744)
    assert (c.eps_c2, c.eps_cu) == (pytest.approx(2.4159e-3, abs=1e-7), pytest.approx(2.656e-3))
    assert c.sigma_pico == pytest.approx(34586.0, abs=2.0)
    assert OpcoesPilar().fck_classe(70.0) == 0.0 and OPCOES.fck_classe(68.5) == 0.0
