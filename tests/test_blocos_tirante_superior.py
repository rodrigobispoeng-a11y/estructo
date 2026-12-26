"""Q.9c1 (D-668): tirante superior entre pilares, armado pela malha superior, e a ancoragem dele (NBR 6118:2023, 9.3.1,
9.4.2.5). Oráculo: conta à mão em cada teste."""
import math

import pytest

from estructo.fundacoes.blocos import armacao as ar
from estructo.fundacoes.blocos import bielas as bt
from estructo.fundacoes.blocos import nos as vn
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo


def bloco_dois_pilares():
    """Dois pilares 0,4 × 0,4 em x = ±1,0 por fora de duas estacas em x = ±0,5 (bloco 3,0 × 0,8, h = 0,8, C25)."""
    est = (Estaca("E1", -0.5, 0, 0.4), Estaca("E2", 0.5, 0, 0.4))
    pil = (PilarNoBloco("P1", -1.0, 0, retangulo(0.4, 0.4)), PilarNoBloco("P2", 1.0, 0, retangulo(0.4, 0.4)))
    return Bloco("B", ((-1.5, -0.4), (1.5, -0.4), (1.5, 0.4), (-1.5, 0.4)), 0.8, est, pil)


def calcular(solucao):
    return bt.calcular(bloco_dois_pilares(), Carregamento("C", {"P1": Esforcos(N=400), "P2": Esforcos(N=400)},
                                                           com_peso_proprio=False),
                       solucao=solucao, beta=1.0, d_linha=0.1, tg_min=0.5)


@pytest.mark.parametrize("solucao", ["elástica", "mínimo aço"])
def test_tirante_superior_pela_estatica(solucao):
    """Cada pilar em quatro sub-regiões de 100 kN nos centros (x = ∓1,1 e ∓0,9; y = ±0,1; z = 0,8) e bielas até a
    estaca do lado (z = 0,1, Δz = 0,7). Componente horizontal em x de cada biela = 100·Δx/0,7; no P1, Δx = 0,6 (duas) e
    0,4 (duas): H = 100/0,7·(2·0,6 + 2·0,4) = 285,71 kN, que só os tirantes superiores levam através do corte x = 0
    (o inferior E1–E2 fica comprimido, a mesma força). As = H/fyd = 285,71/43,478 = 6,571 cm². Faixa (D-668 item 1):
    pilar 0,4 em y + d = 0,8 − 0,1 = 0,7 → 1,1, no máximo o bloco, 0,8."""
    res = calcular(solucao)
    t = {s.direcao: s for s in ar.tirantes_superiores(res, bloco_dois_pilares())}
    assert t["x"].as_cm2 == pytest.approx(285.714 / (500 / 1.15 / 10), rel=1e-4)
    assert t["x"].faixa == pytest.approx(0.8)


def test_faixa_do_pilar_mais_d_sem_limite():
    """Mesmo caso num bloco de 2,0 em y: 0,4 + 0,7 = 1,1 < 2,0 → faixa 1,1 (D-668 item 1)."""
    from dataclasses import replace
    b = replace(bloco_dois_pilares(), contorno=((-1.5, -1.0), (1.5, -1.0), (1.5, 1.0), (-1.5, 1.0)))
    res = bt.calcular(b, Carregamento("C", {"P1": Esforcos(N=400), "P2": Esforcos(N=400)}, com_peso_proprio=False),
                      solucao="elástica", beta=1.0, d_linha=0.1, tg_min=0.5)
    t = {s.direcao: s for s in ar.tirantes_superiores(res, b)}
    assert t["x"].faixa == pytest.approx(1.1)


def test_malha_na_largura_toda_com_a_taxa_da_faixa():
    """As na largura toda = As·largura/faixa (nunca menos que As): 6,571·70/40 = 11,50 cm² em 70 cm; numa largura de
    30 cm, menor que a faixa, fica o próprio As."""
    nec = ar.Necessidades(superiores=(ar.TiranteSuperior("x", 6.571, 0.4),))
    assert ar.as_superior_total(nec, "x", 70) == pytest.approx(6.571 * 70 / 40)
    assert ar.as_superior_total(nec, "x", 30) == pytest.approx(6.571)
    assert ar.as_superior_total(nec, "y", 70) == 0.0


def test_boa_aderencia_9_3_1():
    assert vn.boa_aderencia(0.5, 0.25) and not vn.boa_aderencia(0.5, 0.35)
    assert vn.boa_aderencia(0.8, 0.5) and not vn.boa_aderencia(0.8, 0.74)


def test_ancoragem_do_tirante_superior_a_mao():
    """Mínimo aço: o tirante P1.3–P2.3 (y = −0,1 nos dois) sai do nó P1.3 em x = −0,9 para −x até a face x = −1,5:
    0,6 − cobrimento 0,05 = 0,55 m. Barra φ 20 a z = 0,8 − 0,05 − 0,01 = 0,74 do fundo, h = 0,8 ≥ 0,6 e só 0,06 abaixo
    do topo → má aderência (9.3.1), η2 = 0,7. fctd = 0,7·0,3·25^(2/3)/1,4 = 1,2825 MPa; fbd = 2,25·0,7·1·1,2825 = 2,0199;
    ℓb = 20/4·434,78/2,0199 = 1076,3 mm (≥ 25φ); α = 1 (sem gancho, D-668) → ℓb,nec = 1,0763 m, taxa 1,957 (não atende).
    Diagonal P1.1–P2.4: do nó (−1,1; −0,1) na direção (−2,2; −0,2)/2,2091 até x = −1,5: 0,4/0,99589 = 0,40165 − 0,05
    = 0,35165 m."""
    res = calcular("mínimo aço")
    v = vn.verificar(res, bloco_dois_pilares())
    sup = {(c.barra, c.no): c for c in v.ancoragens if c.barra.startswith("superior")}
    reta = sup[("superior P1.3–P2.3", "P1.3")]
    assert reta.lb_disp == pytest.approx(0.55)
    assert reta.lb_nec == pytest.approx(1.0763, abs=2e-4)
    assert not reta.atende
    diag = sup[("superior P1.1–P2.4", "P1.1")]
    assert diag.lb_disp == pytest.approx(0.4 / (2.2 / math.hypot(2.2, 0.2)) - 0.05, abs=1e-6)
    assert any("má aderência" in a and "D-668" in a for a in v.avisos)
    assert not any("não verificada" in a for a in v.avisos)


def test_bloco_raso_em_boa_aderencia():
    """Mesmo bloco com h = 0,35 (< 0,6): a barra a 0,35 − 0,05 − 0,01 = 0,29 ≤ 0,30 do fundo → boa aderência:
    fbd = 2,25·1,2825 = 2,8856 e ℓb = 20/4·434,78/2,8856 = 753,4 mm."""
    b = bloco_dois_pilares()
    from dataclasses import replace
    b = replace(b, altura=0.35)
    res = bt.calcular(b, Carregamento("C", {"P1": Esforcos(N=400), "P2": Esforcos(N=400)}, com_peso_proprio=False),
                      solucao="mínimo aço", beta=1.0, d_linha=0.1, tg_min=0.2)
    v = vn.verificar(res, b)
    sup = [c for c in v.ancoragens if c.barra.startswith("superior")]
    assert sup and all(c.lb_nec == pytest.approx(0.7534, abs=2e-4) for c in sup)
    assert not any("má aderência" in a for a in v.avisos)


def test_ponta_da_malha_superior_como_gancho():
    """D-668 (Eng. Rodrigo, 27/11/2026): no detalhe, a ponta da malha superior conta como gancho, α = 0,7, quando a
    perna tem o gancho a 90° (8ø + D/2 + ø, 9.4.2.3, ao cm mais próximo como o modelo do escritório) e o cobrimento é
    ≥ 3ø (9.4.2.5). Bloco de 2 estacas: superior x φ12.5, perna 14 cm (8·1,25 + 6,25/2 + 1,25 = 14,375 → 14) e
    c = 5 ≥ 3,75 cm. Má aderência (h = 0,8): fbd = 2,0199 MPa, ℓb = 12,5/4·434,78/2,0199 = 672,6 mm; ℓb,nec =
    0,7·672,6 = 470,8 mm (≥ 0,3·ℓb, 10φ e 100 mm; As,calc/As,ef = 1, conservador)."""
    from estructo.fundacoes.blocos import calculo as cl
    from estructo.fundacoes.blocos import processamento as pr
    from estructo.fundacoes.blocos.cargas import ELU, Combinacao
    from estructo.fundacoes.blocos.criterios import parametros
    b = bloco_dois_pilares()
    r = cl.calcular_bloco(b, [Combinacao("U1", ELU, (), Carregamento("U1", {"P1": Esforcos(N=400), "P2": Esforcos(N=400)},
                                                                      com_peso_proprio=False), False)])
    nec = ar.necessidades(r)
    arm = ar.armar_bloco(b, nec)
    sup = next(p for p in arm.pecas if p.familia == "superior x")
    assert sup.bitola == 12.5 and sup.trechos[0] == 14
    v = pr.ancoragem_detalhada(r, b, arm, nec, parametros()).combinacoes[0].nos
    ancs = [c for c in v.ancoragens if c.barra.startswith("superior")]
    assert ancs and all(c.lb_nec == pytest.approx(0.7 * 12.5 / 4 * 434.783 / 2.0199 / 1000, rel=1e-3) for c in ancs)
    assert any("α = 0,7" in a for a in v.avisos)
