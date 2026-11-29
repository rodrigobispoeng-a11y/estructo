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
    assert o.envoltoria_octogono and o.kw_lance()["n_pontos_envoltoria"] == 8          # padrão desde 29/11/2026
    assert "n_pontos_envoltoria" not in replace(o, envoltoria_octogono=False).kw_lance()    # elipse: como antes
    from estructo.criterios import POR_CHAVE
    assert POR_CHAVE["pilares_envoltoria_minima_pontos"].padrao == "Octógono circunscrito (8 pontos)"   # 29/11
    kw = replace(OpcoesPilar(), envoltoria_octogono=True).kw_lance()
    assert kw["n_pontos_envoltoria"] == 8 and kw["envoltoria_circunscrita"] is True
