"""PG.19 (29/11/2026, «veja tudo que é possível desligar no processamento global»): opção de verificar a envoltória
mínima de 1ª ordem (11.3.3.4.3) do pilar retangular nos 8 vértices do octógono circunscrito à elipse (D-982), em
vez de 24 pontos sobre ela. Oráculo: as contas à mão abaixo."""
import math

import pytest

from estructo.pilares.secoes_lance import ENVOLTORIA_MINIMA, secoes_envoltoria_minima


def test_octogono_circunscrito_a_mao():
    # Mxx = 20, Myy = 10 kN·m. Raio do octógono circunscrito ao círculo unitário: 1/cos(22,5°) = 1,082392.
    # Vértice 0: (20 × 1,082392; 0) = (21,64784; 0). Vértice 1 (45°): (21,64784 × 0,707107; 10,82392 × 0,707107)
    # = (15,30734; 7,65367). Vértice 2 (90°): (0; 10,82392).
    s = secoes_envoltoria_minima("C1", 500.0, 20.0, 10.0, 8, circunscrita=True)
    assert len(s) == 8 and all(x.estacao == ENVOLTORIA_MINIMA and x.n == 500.0 for x in s)
    assert (s[0].mx, s[0].my) == pytest.approx((21.64784, 0.0), abs=1e-5)
    assert (s[1].mx, s[1].my) == pytest.approx((15.30734, 7.65367), abs=1e-5)
    assert (s[2].mx, s[2].my) == pytest.approx((0.0, 10.82392), abs=1e-5)
    assert "D-982" in s[0].porque


def test_elipse_inteira_dentro_do_octogono():
    # cada lado do octógono (afinidade do lado do polígono circunscrito ao círculo) deixa a elipse do lado de dentro:
    # no espaço (Mx/Mxx, My/Myy) a elipse é o círculo unitário e o lado entre os vértices k e k+1 fica à distância
    # cos(22,5°)/cos(22,5°) = 1 da origem, tangente ao círculo
    mxx, myy = 30.0, 12.0
    v = [(x.mx / mxx, x.my / myy) for x in secoes_envoltoria_minima("C1", 1.0, mxx, myy, 8, circunscrita=True)]
    for k in range(8):
        (x0, y0), (x1, y1) = v[k], v[(k + 1) % 8]
        dist = abs(x0 * y1 - x1 * y0) / math.hypot(x1 - x0, y1 - y0)
        assert dist == pytest.approx(1.0, abs=1e-12)


def test_padrao_sem_mudanca():
    a = secoes_envoltoria_minima("C1", 500.0, 20.0, 10.0)
    assert len(a) == 24 and (a[6].mx, a[6].my) == pytest.approx((0.0, 10.0), abs=1e-12)
    assert "D-982" not in a[0].porque


def test_criterio_liga_a_opcao():
    from dataclasses import replace

    from estructo.pilares.opcoes import OpcoesPilar, opcoes_dos_criterios
    o = opcoes_dos_criterios()
    # D-2448 (22/12/2026): o padrão são 8 pontos sobre a elipse, como o TQS; de 29/11 a 22/12 era o octógono por fora
    assert o.kw_lance()["n_pontos_envoltoria"] == 8 and o.kw_lance()["envoltoria_circunscrita"] is False
    assert "n_pontos_envoltoria" not in replace(o, envoltoria_octogono=False).kw_lance()    # elipse: como antes
    from estructo.criterios import POR_CHAVE
    assert POR_CHAVE["pilares_envoltoria_minima_pontos"].padrao == "Elipse com 8 pontos"
    kw = replace(OpcoesPilar(), envoltoria_circunscrita=True).kw_lance()
    assert kw["n_pontos_envoltoria"] == 8 and kw["envoltoria_circunscrita"] is True


def test_padrao_oito_pontos_sobre_a_elipse_como_o_tqs_d2448():
    # D-2448: PARTEPL.LST do TQS (P2 25 × 50 da obra-padrão, lance 1), Md,mín com 2ª ordem 335,3 tf·cm em x e 344,2 em
    # y; os outros pontos à mão: 335,3 × cos 45° = 237,1 e 344,2 × sen 45° = 243,4
    from estructo.pilares.opcoes import opcoes_dos_criterios
    kw = opcoes_dos_criterios().kw_lance()
    s = secoes_envoltoria_minima("C1", 114.7, 335.3, 344.2, kw["n_pontos_envoltoria"], kw["envoltoria_circunscrita"])
    tqs = [(335.3, 0.0), (237.1, 243.4), (0.0, 344.2), (-237.1, 243.4), (-335.3, 0.0), (-237.1, -243.4), (0.0, -344.2),
           (237.1, -243.4)]
    assert [(x.mx, x.my) for x in s] == [pytest.approx(p, abs=0.06) for p in tqs]
    assert "D-982" not in s[0].porque


def test_opcoes_antigas_continuam():
    from estructo.modelo import Criterio
    from estructo.pilares.opcoes import opcoes_dos_criterios
    fora = opcoes_dos_criterios([Criterio("pilares_envoltoria_minima_pontos", "Octógono circunscrito (8 pontos)")])
    assert fora.kw_lance()["envoltoria_circunscrita"] is True and fora.kw_lance()["n_pontos_envoltoria"] == 8
    elipse = opcoes_dos_criterios([Criterio("pilares_envoltoria_minima_pontos", "Elipse com 24 pontos")])
    assert "n_pontos_envoltoria" not in elipse.kw_lance()


def test_oito_e_vinte_e_quatro_pontos_dao_o_mesmo_arranjo_d2448():
    # 20 × 50, Nd = 1200 kN, governado pela envoltória mínima: 8 e 24 pontos sobre a elipse pedem o mesmo arranjo
    # (8 φ 10); o octógono por fora, com 8,2 % a mais de momento, 12 φ 10
    from estructo.pilares.calculadora import DadosPilar, calcular
    from estructo.pilares.opcoes import OpcoesPilar

    def barras(o):
        r = calcular(DadosPilar(b=0.20, h=0.50, comprimento=3.0, le_x=3.0, le_y=3.0, fck=30.0, cobrimento=0.03, n=1200.0,
                                mx_topo=20.0, my_topo=10.0, vx=20.0, vy=30.0, opcoes=o))
        return [b.bitola_mm for b in r.escolha.secao.barras]
    assert barras(OpcoesPilar()) == barras(OpcoesPilar(envoltoria_octogono=False)) == [10.0] * 8
    assert barras(OpcoesPilar(envoltoria_circunscrita=True)) == [10.0] * 12
