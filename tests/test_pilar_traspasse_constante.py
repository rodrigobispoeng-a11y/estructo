"""Faixa de estribos constante no lance (critério `pilares_estribos_traspasse`, pedido de 15/11/2026 13h10 Cuiabá,
D-356), tique inclinado nas pontas da faixa e estribo suplementar preto na seção.

Oráculo (cálculo à mão): o pilar P6 de `test_secao_que_diminui_esperas_na_elevacao` tem a emenda de L2 no topo de L1
(55 cm, s,emenda = 9,2 cm, 8 estribos no traspasse, com s = 12 no lance). Com a faixa constante (decisão do Eng.
Rodrigo na D-356: o espaçamento do lance, sem adensamento e sem os 2 a mais), L1 (300 cm) fica com
⌈300 / 12⌉ = 25 estribos a 12 cm; L2 sem emenda também a 12 cm."""
import math

import pytest

from estructo import criterios as cr
from estructo.aplicacoes import pilar_desenho as pdz
from estructo.desenho import ferro_desenho as fd
from estructo.pilares import armacao as ar

LANCES = [ar.LanceArmacao("L1", 0.0, 3.00, 0.30, 0.60, 4, 10.0, 5.0, 0.12),
          ar.LanceArmacao("L2", 3.00, 6.00, 0.25, 0.50, 4, 10.0, 5.0, 0.12)]


def _arm(modo):
    return ar.armar_pilar(LANCES, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80, estribos_traspasse=modo)


def test_faixa_constante_usa_o_menor_espacamento_no_lance():
    arm = _arm(ar.TRASPASSE_CONSTANTE)
    est = {tuple(p.lances): (p.quantidade, p.espacamento_cm) for p in arm.posicoes if p.tipo == "estribo"}
    assert est[("L1",)] == (25, 12.0) and est[("L2",)][1] == 12.0
    (e,) = arm.emendas
    assert e.estribos == 0 and e.s_emenda_cm == 12.0         # sem trecho próprio
    mais = _arm(ar.TRASPASSE_MAIS_ESTRIBOS)
    assert mais.emendas[0].estribos == 8 and mais.emendas[0].s_emenda_cm == 9.2


def test_modo_invalido_recusado():
    with pytest.raises(ValueError):
        _arm("outro")


def test_criterio_padrao_e_faixa_constante():
    d = cr.POR_CHAVE["pilares_estribos_traspasse"]
    assert d.padrao == ar.TRASPASSE_CONSTANTE and set(d.opcoes) == {ar.TRASPASSE_CONSTANTE, ar.TRASPASSE_MAIS_ESTRIBOS}


def test_desenho_com_faixa_constante_sem_texto_de_traspasse():
    doc = pdz.documento("P6", LANCES, _arm(ar.TRASPASSE_CONSTANTE), nivel_base="FUN", cobrimento=0.025)
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert not any("traspasse" in t for t in textos)
    est = [o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.tipo == "estribo" and o.ferro.faixa]
    assert all(f.faixa[2] == pytest.approx(0.12) for f in est)       # a faixa com o espaçamento do lance


def test_tique_inclinado_na_ponta_da_faixa():
    a, b = fd.tique((1.0, 2.0), (0.0, 1.0), 0.05)
    # 2 mm de papel em 1:50 = 0,1 m, a 45° da faixa vertical: meio-comprimento 0,05 · (√½, √½)
    c = math.sqrt(0.5) * 0.05
    assert a == pytest.approx((1.0 + c, 2.0 - c)) and b == pytest.approx((1.0 - c, 2.0 + c))
    assert math.dist(a, b) == pytest.approx(0.1)


def test_suplementar_na_secao_e_preto():
    ls = [ar.LanceArmacao("L1", 0.0, 3.00, 0.20, 0.50, 6, 10.0, 5.0, 0.12, arranjo=(2, 3))]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80)
    assert any(p.tipo == "grampo" for p in arm.posicoes)          # a barra do meio de cada face longa pede grampo
    doc = pdz.documento("P2", ls, arm, nivel_base="FUN", cobrimento=0.025)
    lacos = [o for o in doc.objetos if o.primitiva is not None and o.primitiva.tipo == "Polilinha"
             and len(o.primitiva.pontos) > 10]
    assert lacos and all(o.nivel == pdz.N_FORMA for o in lacos)
