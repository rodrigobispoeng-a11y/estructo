"""PL.9 (22/12/2026): o que faltava do relatório de pilares do TQS V26, pelos dados do PILAR.REP (formato em
`docs/inventario/TQS-PILAR-REP.md`): Sd/Rd e o cálculo da 2ª ordem na página da combinação, a página de cisalhamento do
lance e o σ da combinação só com as permanentes (D-2572). Oráculos à mão em cada teste."""
from __future__ import annotations

import re
from types import SimpleNamespace as NS

import pytest

from estructo import relatorios_pilares_tqs as rpt
from estructo.pilares.secoes_lance import DirecaoLance
from estructo.pilares.transversal import cortante_modelo_i

from test_pl7_relatorio_pilares_tqs import transicao  # noqa: F401  (o caso isostático com pilar na viga)

G = 9.80665


def _texto(html):
    return re.sub(r"<[^>]+>", "", html)


# Ac = 0,125 m², fcd = 30/1,4 MPa; Nd = 1000 kN → ν = 1000/(0,125·21428,57) = 0,3733
def _lance(metodo):
    return NS(metodo=metodo, area=0.125, sigma=8000.0, nu=8000.0 / (30000.0 / 1.4))


def _calculo(metodo, md):
    d = DirecaoLance(20.0, 20.0, 20.0, md, nd=1000.0, h=0.25)
    return _texto(rpt._calculo_2a_ordem(_lance(metodo), d, NS(alfa_b=1.0, le=3.0)))


def test_segunda_ordem_com_kappa_aproximado():
    """h = 0,25; ℓe = 3,00 → λ² = 1728; M1d,A = 20 kN·m. A 15.8.3.3.3 dá M·(1 + 0,02·M − 0,45) = 20·(1 + 0,02·M):
    0,02·M² + 0,15·M − 20 = 0 → M = 28,094; κ = 32·(1 + 5·28,094/250)·0,3733 = 18,66; M2 = 8,094 kN·m = 0,83 tfm."""
    t = _calculo("kappa_iterativo", 28.0943)
    assert "rigidez κ aproximada" in t and "ν = 0.373" in t and "κ = 18.66" in t and "M2d = 0.83 tfm" in t


def test_segunda_ordem_com_curvatura_aproximada():
    """1/r = 0,005/(0,25·0,8733) = 0,0229 ≤ 0,005/0,25 = 0,020; M2 = 1000·9/10·0,02 = 18 kN·m = 1,84 tfm."""
    t = _calculo("curvatura", 38.0)
    assert "curvatura aproximada" in t and "1/r = 0.02000 m" in t and "M2d = 1.84 tfm" in t and "κ" not in t


def test_pagina_do_cisalhamento_com_a_conta_a_mao(monkeypatch):
    """bw = 0,50; h = 0,20; d = 0,16; C30; NSd = 150 kN, MSd = 10 kN·m, VSd = 20 kN, γf = 1,5 no M0:
    M0 = 100·0,20/6 = 3,333; fctd = 0,7·0,3·30^(2/3)/1,4 = 1,4482 MPa; Vc0 = 0,6·1448,2·0,08 = 69,51;
    Vc = 69,51·1,3333 = 92,69 kN; VSd/Vc = 21,6 %; VRd2 = 0,27·0,88·21428,57·0,08 = 407,3 kN; VSd/VRd2 = 0,049."""
    c = cortante_modelo_i(vsd=20.0, n_sd=150.0, m_sd=10.0, bw=0.50, h=0.20, d=0.16, fck=30.0)
    fraca = cortante_modelo_i(vsd=5.0, n_sd=150.0, m_sd=10.0, bw=0.50, h=0.20, d=0.16, fck=30.0)
    trans = NS(combinacoes=(NS(combinacao="A", cortante_x=c, cortante_y=fraca),
                            NS(combinacao="B", cortante_x=fraca, cortante_y=fraca)))
    ctx = NS(lance_processado=lambda p, n: NS(erro=None, resultado=NS(transversal=trans)),
             lances=lambda p: [NS(numero=1, estribo="φ5 c/12", phi_t=5.0)])
    monkeypatch.setattr(rpt, "_combinacoes", lambda ctx: {})
    html = rpt.pagina(["corte", "p", "1"], ctx)
    t = _texto(html)
    assert "Ø 5 mm c/ 12 cm" in t and "Direção X" in t and "Direção Y" in t
    assert "bw = 50 cm" in t and "d = 16 cm" in t
    x = html[html.index("Direção X"):html.index("Direção Y")]
    for v in (150 / G, 20 / G, 10 / G, 3.3333 / G, 92.69 / G, 407.31 / G):
        assert f">{v:.2f}<" in x, v
    assert "<b>21.6</b>" in x and "<b>0.049</b>" in x             # a maior relação da direção, em negrito


def test_lance_sem_transversal():
    ctx = NS(lance_processado=lambda p, n: None)
    assert "sem verificação de cisalhamento" in rpt.pagina(["corte", "p", "1"], ctx)


def test_sigma_so_com_as_permanentes(transicao):  # noqa: F811
    """P3 (20 × 20) recebe da VB 40 kN de permanente, 10 do peso dela e 3 do próprio: 53 kN na base (os 20 da variável
    ficam fora). σ = 1,4·53/0,04 = 1855 kPa = 18,92 kgf/cm²; ν = 1855/fcd."""
    p3 = next(p for p in transicao.edificio.pilares if p.nome == "P3")
    (la,) = transicao.lances(p3.id)
    sigma, nu = rpt.sigma_e_nu(transicao, p3.id, la)
    assert sigma == pytest.approx(1855.0, rel=2e-3)
    assert nu == pytest.approx(sigma * la.nu / la.sigma)
    html = rpt.pagina(["pilar", p3.id], transicao)
    assert "18.9" in html and "só as permanentes na ELU" in html
    assert f"estructo:tqs/corte/{p3.id}/1" in html
    assert "Carga Vertical" in rpt.listagem_selec(transicao)
    assert rpt.trilha(["corte", p3.id, "1"], transicao)[-1] == ("Lance 2 (Cisalhamento)", None)  # PL.10: nasce no Piso 1
