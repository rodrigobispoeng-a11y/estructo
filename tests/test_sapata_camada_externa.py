"""D-423 (Eng. Rodrigo, 20/11/2026): a malha da direção de maior momento por metro vai por baixo (camada externa,
d maior); no empate, x. As pranchas 004 e 006 do escritório seguem essa regra (S51: x por baixo com o balanço maior em
x; S45: y por baixo).

Oráculo à mão: exemplo «Centrada» do SapataCalc, B = 2,00 (x), L = 3,00 (y), pilar 0,40 × 0,40 no centro, h = 0,60,
c = 0,04, Ø 12,5, combinação de cálculo C2 com Nd = 1,4·600 = 840 kN, sem peso próprio (fator 0):
- p = 840/(2·3) = 140 kPa uniforme (carga centrada, contato rígido);
- seção S1 do CEB-70 a 0,15·b dentro da face: balanço até S1 a_x = (2,00 − 0,40)/2 + 0,15·0,40 = 0,86 m;
  a_y = (3,00 − 0,40)/2 + 0,06 = 1,36 m;
- momento das barras em x (largura L = 3): M = p·L·a_x²/2 = 140·3·0,86²/2 = 155,32 kN·m → 51,77 kN·m/m;
  barras em y (largura B = 2): M = 140·2·1,36²/2 = 258,94 kN·m → 129,47 kN·m/m. Maior em y: y por baixo;
- d da camada externa (y) = 0,60 − 0,04 − 0,0125/2 = 0,55375 m; da interna (x) = 0,60 − 0,04 − 1,5·0,0125 = 0,54125 m.
Com B e L trocados, x por baixo e os d como no SapataCalc original.
"""
import copy

import pytest

from estructo.aplicacoes import sapata as sp
from estructo.fundacoes.sapatas import motor as mt
from estructo.fundacoes.sapatas.sapatacalc import analysis as an
from estructo.fundacoes.sapatas.sapatacalc import project as pj


def _exemplo(B=2.0, L=3.0):
    p = pj.example("Centrada")
    p["footing"].update(B=B, L=L)
    return p


def _secoes(analise):
    r = next(r for r in analise["results"] if r["case"] == "C2")
    return {s["eixo"]: s for s in r["design"]["secoes"]}, r["design"]["d_camadas"]


def test_momentos_do_motor_conferem_com_a_mao():
    sec, _ = _secoes(an.analyze(_exemplo()))
    assert sec["x"]["M"] == pytest.approx(140 * 3 * 0.86 ** 2 / 2, rel=1e-3)
    assert sec["y"]["M"] == pytest.approx(140 * 2 * 1.36 ** 2 / 2, rel=1e-3)


def test_maior_momento_por_metro_em_y_vai_por_baixo():
    p = _exemplo()
    assert mt.camada_externa(p, an.analyze(p)) == "y"
    p2 = copy.deepcopy(p)
    p2["materials"]["outer_layer"] = "y"
    _sec, d = _secoes(an.analyze(p2))
    assert d["y"] == pytest.approx(0.55375, abs=1e-9)
    assert d["x"] == pytest.approx(0.54125, abs=1e-9)


def test_maior_em_x_fica_x_e_d_do_sapatacalc():
    p = _exemplo(B=3.0, L=2.0)
    a = an.analyze(p)
    assert mt.camada_externa(p, a) == "x"
    _sec, d = _secoes(a)
    assert (d["x"], d["y"]) == (pytest.approx(0.55375), pytest.approx(0.54125))


def test_empate_fica_x():
    p = _exemplo(B=2.0, L=2.0)
    assert mt.camada_externa(p, an.analyze(p)) == "x"


def test_detalhe_com_y_por_baixo():
    """Pranchas 004/006: numeração N1 = paralelas a x sempre; a de baixo tem a perna cheia h − 2c e a de cima 2ø a
    menos. B = 1,05, L = 1,30, h0 = 30 (S45): y por baixo → N2 (y) com 24, N1 (x) com 22."""
    d = sp.SapataDados(nome="S45", B=1.05, L=1.30, h=0.40, h0=0.30, cobrimento=0.03, camada_externa="y",
                       malhas={"inferior_x": sp.Malha(10.0, 11, 0.12), "inferior_y": sp.Malha(10.0, 9, 0.12)})
    pos = {p.chave: p for p in sp.detalhar(d).posicoes}
    assert (pos["inferior_x"].nome, pos["inferior_y"].nome) == ("N1", "N2")
    assert (pos["inferior_x"].perna, pos["inferior_y"].perna) == (22, 24)
    # C da prancha 006: N1 = 99 + 2·22 = 143; N2 = 124 + 2·24 = 172
    assert (pos["inferior_x"].comprimento, pos["inferior_y"].comprimento) == (143, 172)


def test_camada_externa_gravada_e_lida():
    d = sp.SapataDados(nome="S", B=1.0, L=1.3, h=0.4, cobrimento=0.03, camada_externa="y",
                       malhas={"inferior_x": sp.Malha(10.0, 8, 0.12)})
    assert sp.de_dict(sp.para_dict(d)).camada_externa == "y"
    assert "camada_externa" not in sp.para_dict(sp.SapataDados(nome="S", B=1.0, L=1.3, h=0.4, cobrimento=0.03))
    with pytest.raises(ValueError):
        sp.detalhar(sp.SapataDados(nome="S", B=1.0, L=1.3, h=0.4, cobrimento=0.03, camada_externa="z"))
