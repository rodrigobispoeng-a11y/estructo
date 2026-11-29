"""Prainha (degrau no fundo): duas lajes de fundo em cotas diferentes, conferido à mão (D-833).

Geometria: a piscina padrão de `test_piscina_ps3_modelo._edificio` (topo das paredes 1,20 m, h = 25 cm, t = 20 cm),
com o fundo em dois níveis:
- LF1 de x = −2,20 a 0,10, topo na cota 0; LF2 (a prainha) de x = 0,10 a 2,20, topo na cota 0,60;
- lançada como o Eng. Rodrigo modela (28/11/2026 16h40): primeiro o perímetro (PA1, o retângulo todo) e a parede
  divisória (PA2, o degrau em x = 0, topo 0,60 m); as lajes de fundo dão o nível e as paredes acompanham a laje embaixo
  delas, com a altura lançada ignorada (aqui 9 m, de propósito). O perímetro se divide no degrau: PA1.1a (sobre a LF1,
  base na superfície média dela, −0,125) e PA1.1b (sobre a LF2, base 0,475); o mesmo na PA1.3; PA2 nasce na LF1.

Contas à mão (fck 30, CA-50, ℓb,má ø10 = 47,65 cm, ver `test_piscina_ps5_armacao`):
- cada laje do fundo tem as plantas positiva e negativa: 4 plantas;
- PA1.1a e PA1.1b estão na mesma linha (y = −1,10) e se encontram em (0; −1,10): não é canto, então não há L de reforço
  parede-parede ali; a parede externa é contínua (cartão de 17h52): a horizontal corre de canto a canto, sem emenda,
  nas cotas em que as duas partes têm horizontais (z ≥ 0,60, topo da LF2); abaixo, só a PA1.1a, até o canto com a PA2.
"""
import math
import sys

import pytest

sys.path.insert(0, "tests")
from test_piscina_ps3_modelo import _edificio

from estructo.aplicacoes import piscina_desenho as pd
from estructo.aplicacoes import piscina_fundo_desenho as pf
from estructo.modelo.elementos import Laje
from estructo.modelo.piscinas import Parede
from estructo.piscinas import armacao as ar
from estructo.piscinas import processamento as pp


def _prainha():
    e, pav, pis = _edificio()
    lf1 = pav.lajes[0]
    lf1.contorno = [(-2.2, -1.2), (0.1, -1.2), (0.1, 1.2), (-2.2, 1.2)]
    lf2 = Laje(nome="LF2", contorno=[(0.1, -1.2), (2.2, -1.2), (2.2, 1.2), (0.1, 1.2)], espessura=0.25, rebaixo=0.6)
    pav.lajes.append(lf2)
    pis.lajes.append(lf2.id)
    pav.paredes[0].altura = 9.0                                   # ignorada: a parede acompanha o fundo
    pa2 = Parede(nome="PA2", pontos=[(0.0, -1.1), (0.0, 1.1)], espessura=0.20, altura=9.0, dfs=0.6)
    pav.paredes.append(pa2)
    pis.paredes.append(pa2.id)
    return e, pav, pis


@pytest.fixture(scope="module")
def calc():
    return pp.calcular(None, *_prainha())


def test_paredes_acompanham_o_fundo(calc):
    par = {p.nome: (p.p0, p.p1, round(p.z_base, 6), p.z_topo) for p in calc.entrada.paredes}
    assert par == {"PA1.1a": ((-2.1, -1.1), (0.0, -1.1), -0.125, 1.2), "PA1.1b": ((0.0, -1.1), (2.1, -1.1), 0.475, 1.2),
                   "PA1.2": ((2.1, -1.1), (2.1, 1.1), 0.475, 1.2), "PA1.3a": ((2.1, 1.1), (0.0, 1.1), 0.475, 1.2),
                   "PA1.3b": ((0.0, 1.1), (-2.1, 1.1), -0.125, 1.2), "PA1.4": ((-2.1, 1.1), (-2.1, -1.1), -0.125, 1.2),
                   "PA2": ((0.0, -1.1), (0.0, 1.1), -0.125, 0.6)}


def test_cada_laje_do_fundo_tem_as_suas_plantas(calc):
    docs = pf.documentos(calc)
    assert [d.nome for d in docs] == ["PIS1 LF1 - Armadura positiva", "PIS1 LF1 - Armadura negativa",
                                      "PIS1 LF2 - Armadura positiva", "PIS1 LF2 - Armadura negativa"]


def test_paredes_na_mesma_linha_nao_sao_canto(calc):
    arm = ar.armar(calc)
    cantos = {t.superficie for p in arm.posicoes for t in p.trechos if t.direcao == "canto"}
    assert cantos == {"PA1.1b/PA1.2", "PA1.2/PA1.3a", "PA1.3b/PA1.4", "PA1.1a/PA1.4"}


def test_horizontais_continuas_de_canto_a_canto_a_mao(calc):
    """A parede externa é contínua (cartão de 28/11/2026 17h52, «contínuas de canto a canto»): acima do topo da LF2
    (z ≥ 0,60) a horizontal da PA1.1 vai do canto com a PA1.4 ao canto com a PA1.2 sem emenda; abaixo, só a PA1.1a tem
    horizontais, do canto com a PA1.4 ao canto com a PA2. À mão (ℓb,má ø10 = 47,65 → perna 48; c = 5 cm):
    - contínua: L = 2,10 − (−2,10) = 4,20; reto = 4,20 + 0,20 − 2·0,05 = 4,30 m → U 48/430/48;
    - só na PA1.1a: L = 2,10; reto = 2,20 → U 48/220/48;
    - a fileira contínua conta uma vez só, na parte de maior As da face (empate: a mais alta, a PA1.1a)."""
    arm = ar.armar(calc)
    fa = {a.superficie: a for a in calc.dimensionamento.armaduras if a.direcao == "a" and a.rotulo == "interna"}
    area = {k: f.barra.diametro ** 2 / f.barra.espacamento for k, f in fa.items()}
    dona = "PA1.1b" if area["PA1.1b"] > area["PA1.1a"] + 1e-9 else "PA1.1a"
    outra = "PA1.1a" if dona == "PA1.1b" else "PA1.1b"
    s = fa["PA1.1a"].barra.espacamento
    n = math.floor((1.20 - 0.045) / s + 1e-6) + 1
    n_cont = math.floor((1.155 - 0.60) / s + 1e-6) + 1             # fileiras da PA1.1a com z ≥ 0,60
    faixas = sorted(((t.primeira, t.quantidade, t.desenhadas, p) for p in arm.posicoes for t in p.trechos
                     if (t.superficie, t.direcao, t.rotulo) == ("PA1.1a", "a", "interna")), key=lambda x: x[0])
    assert [(k0, d) for k0, _q, d, _p in faixas] == [(0, n_cont), (n_cont, n - n_cont)]
    continua, canto = faixas[0][3], faixas[1][3]
    assert continua.forma == "U" and continua.pernas == (48, 430, 48)
    assert canto.forma == "U" and canto.pernas == (48, 220, 48)
    assert faixas[1][1] == n - n_cont                                # abaixo da LF2 a PA1.1a é dona
    # a contínua conta só na dona; na outra parte ela é só desenhada
    t_outra = [t for p in arm.posicoes for t in p.trechos if (t.superficie, t.direcao, t.rotulo) == (outra, "a",
                                                                                                    "interna")]
    t_dona = [t for p in arm.posicoes for t in p.trechos if (t.superficie, t.direcao, t.rotulo) == (dona, "a",
                                                                                                   "interna")]
    assert t_outra and all(t.quantidade == 0 for t in t_outra if t.primeira == 0)
    assert any(t.quantidade > 0 and t.primeira == 0 for t in t_dona)
    assert all(p.forma == "U" for p in arm.posicoes for t in p.trechos if t.direcao == "a" and p.parte == "parede")


def test_detalhe_sai_com_as_faixas(calc):
    doc = pd.documento(calc)
    assert doc is not None
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None]
    arm = ar.armar(calc)
    continua = next(p for p in arm.posicoes if p.forma == "U" and p.parte == "parede" and p.pernas[1:2] == (430,))
    assert any(t.endswith(f" {continua.nome}") for t in textos)


def test_planta_da_prainha_so_com_as_paredes_dela(calc):
    """Na planta da LF2: PA2 (o degrau, que nasce na LF1: 0,60 − (0 − 0,25) = 85 cm), PA1.1b, PA1.2 e PA1.3a
    (1,20 − 0,35 = 85 cm); as partes do perímetro sobre a LF1 ficam de fora."""
    doc = pf.documentos(calc)[2]
    rotulos = sorted(o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.texto[:2] == "PA")
    assert rotulos == ["PA1.1b 20/85", "PA1.2 20/85", "PA1.3a 20/85", "PA2 20/85"]


def test_3d_da_parede_acompanha_o_fundo():
    """No 3D, o perímetro desce até a face inferior de cada laje: −0,25 sobre a LF1 e 0,60 − 0,25 = 0,35 sobre a LF2;
    o topo fica na cota 1,20."""
    from estructo.geometria import solidos as so
    e, pav, _pis = _prainha()
    sol = so.solidos_do_elemento(e, pav.paredes[0].id)
    assert sorted({round(p.z0, 6) for p in sol}) == [-0.25, 0.35]
    assert {round(p.z1, 6) for p in sol} == {1.2}
    assert len(sol) == 6                                           # PA1.1a, 1.1b, 1.2, 1.3a, 1.3b, 1.4


def test_textos_das_plantas_nao_se_tocam(calc):
    """Regra de textos afastados (22/11/2026): na planta da prainha pequena, nenhum texto encosta em outro (0,5 mm de
    papel de folga), com a planta em 1:25 (pedido de 28/11/2026 17h11)."""
    for d in pf.documentos(calc):
        assert d.escala == 25
        assert pf._colisoes(d.objetos, d.escala, d.escala / 1000.0) == 0


def test_cortes_nas_posicoes_escolhidas():
    """Cortes escolhidos em planta (pedido de 28/11/2026 17h17): «C» ao longo de x em y = 0,50 e «D» ao longo de y em
    x = 1,00 (pela prainha). O detalhe sai com «CORTE C-C» e «CORTE D-D» e sem os A-A e B-B automáticos; no corte D-D
    só a LF2 é cortada (topo 0,60) e as paredes PA1.1b e PA1.3a, que nascem nela."""
    e, pav, pis = _prainha()
    pis.cortes = [{"nome": "C", "p0": [-2.5, 0.5], "p1": [2.5, 0.5]}, {"nome": "D", "p0": [1.0, -1.5], "p1": [1.0, 1.5]}]
    calc = pp.calcular(None, e, pav, pis)
    assert calc.cortes == [("C", "x", 0.5), ("D", "y", 1.0)]
    textos = [o.anotacao.texto for o in pd.documento(calc).objetos if o.anotacao is not None]
    assert "CORTE C-C" in textos and "CORTE D-D" in textos
    assert "CORTE A-A" not in textos and "CORTE B-B" not in textos
    assert [lj.nome for lj, _a, _b in pd._lajes_cortadas(calc, "y", 1.0)] == ["LF2"]
    assert [p.nome for p, _u in pd._paredes_cortadas(calc, "y", 1.0)] == ["PA1.1b", "PA1.3a"]


def test_corte_inclinado_recusado():
    from estructo.modelo.piscinas import validar_piscina
    _e, pav, pis = _prainha()
    pis.cortes = [{"nome": "E", "p0": [0.0, 0.0], "p1": [1.0, 1.0]}]
    assert any("corte 1" in p.mensagem for p in validar_piscina(pis, pav, "p"))


def test_barras_do_fundo_da_prainha_vao_ate_o_apoio(calc):
    """Pedido do Eng. Rodrigo (28/11/2026 17h28): «o ferro horizontal não está indo até o apoio». A LF2 começa em
    x = 0,10, na face da PA2 (o degrau, de −0,10 a 0,10, que nasce na LF1): as barras em x vão até a face de lá da PA2.
    À mão: de −0,10 + c a 2,20 − c, com c = 5 cm: reto = 2,30 − 0,10 = 2,20 m = 220 cm (antes, 2,10 − 0,10 = 200);
    as barras em y não mudam (de −1,20 + c a 1,20 − c = 230). No corte A-A a barra da LF2 começa em −0,10 + 0,05."""
    arm = ar.armar(calc)
    assert ar.caixa_de_armacao(calc.entrada, next(lj for lj in calc.entrada.lajes if lj.nome == "LF2")) == \
        pytest.approx((-0.1, -1.2, 2.2, 1.2))
    for rot in ("inferior", "superior"):
        assert arm.posicao("LF2", "a", rot).pernas[1] == 220
        assert arm.posicao("LF2", "b", rot).pernas[1] == 230
    lf2 = arm.posicao("LF2", "a", "inferior").nome
    f = pd.sd._Folha(25)
    pd._corte(f, calc, arm, "x", 0.0)
    xs = {round(p[0], 6) for o in f.objetos if o.primitiva is not None and o.conjunto == lf2
          and o.primitiva.tipo == "Polilinha" for p in o.primitiva.pontos}
    assert -0.05 in xs and 0.15 not in xs                  # LF2 de −0,05 (dentro da PA2); antes começava em 0,15
