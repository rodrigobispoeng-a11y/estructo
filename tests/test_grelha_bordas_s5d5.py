"""S.5d5 (D-1058, 30/11/2026): bordas da treliçada e da nervurada como as sondas S5d-borda do TQS V26 (rodada da ponte;
números na pasta privada):
- treliçada: a faixa maciça de borda passa a duas linhas a partir de uma borda entre a de uma linha e a de duas das
  rodadas; com f = 0,4 do intereixo (D-1057) as três rodadas do TQS saem certas;
- treliçada: na sobra ao longo da vigota (da ponta das fileiras de blocos à face da viga), uma barra transversal no meio
  dela, de viga a viga, largura = sobra, altura = espessura − 0,03 (hipótese da D-1058: a seção do TQS é mais baixa que
  a laje), torção da vigota, ponta de 0,01 m com a flexão ÷ 200 (o mesmo divisor da faixa de borda; VI.11z32, D-2360: o .GRE do TQS V26 dá
  I/200 às transversais, seções 17, 19 e 21 da obra-padrão e 17 do EST-CT-D4-P3-TREL; antes ÷ 20, D-1057);
- nervurada (critério `grelha_nervurada_faixa_borda`, padrão 1 desde a K.3d5m2, D-1079, quando o detalhamento
  passou a tirar as nervuras das fôrmas): uma linha só no meio da faixa maciça da face ao primeiro vazio, b = w, retângulo b × espessura,
  torção das nervuras; as linhas de nervura dentro da faixa saem.

Treliçada: o caso do `test_grelha_trelicada_s5d4` (laje 3,00 × 2,40, vigas 20 × 50: faces x = 0,10 e 2,90, y = 0,10 e
2,30; blocos de 1,20 em x = 0,10–1,30 e 1,30–2,50, fileiras de 0,33 com nervura de 0,09). À mão:
- sobra em x: 2,90 − 2,50 = 0,40 → transversal em x = 2,70, b 0,40, h 0,16 − 0,03 = 0,13;
  I = 0,40 · 0,13³/12 = 7,3233e-5 m⁴; do lado de x = 0,10 o bloco encosta na face: sem transversal;
- ponta sobre a V1 (eixo y = 0, face 0,10): 0,10 com 0,01 a I/200: I_eq/I = 0,10/(0,09 + 0,01·200) = 0,047847
  (com o critério em 20: 0,10/(0,09 + 0,01·20) = 0,344828; Ghali, Neville e Brown, *Structural Analysis*, 6.ª ed., cap. 6, flexibilidades em série);
- fileiras deslocadas para começar em 0,33: borda de baixo w = 0,33 − 0,10 = 0,23; 0,23/(0,4 · 0,42 = 0,168) = 1,37
  → 2 linhas de 0,115, em 0,1575 e 0,2725 (o mesmo com f = 0,5; a borda de 0,19 separa as duas hipóteses).

Nervurada: o caso do `test_grelha_nervurada` (laje 2,60 × 1,95, vigas 20 × 50: faces x = 0,10 e 2,50, y = 0,10 e
1,85; vazios de 0,60 embaixo com centros (0,975; 0,975) e (1,625; 0,975): x de 0,675 a 1,925, y de 0,675 a 1,275;
espessura 0,25; intereixo 0,65, linhas de nervura em x = 0,65, 1,30, 1,95 e y = 0,65, 1,30). À mão:
- linhas em y (x = c): borda 0,675 − 0,10 = 0,575 → 0,3875; 2,50 − 1,925 = 0,575 → 2,2125; nervuras em 0,65 e 1,95
  caem nas faixas e saem; fica 1,30 → [0,3875; 1,30; 2,2125];
- linhas em x (y = c): bordas 0,575 e 1,85 − 1,275 = 0,575 → 0,3875 e 1,5625; 0,65 e 1,30 caem nas faixas;
- faixa: I = 0,575 · 0,25³/12 = 7,48698e-4 m⁴, torção ÷ 100.
"""
import dataclasses

import pytest

from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from tests.test_grelha_nervurada import _caso as caso_nervurada
from tests.test_grelha_pavimento import _de_tipo, _direcao, _gerar, _pontos
from tests.test_grelha_trelicada_s5a import _caso, _linhas

pytestmark = pytest.mark.usefixtures("faixa_larga_antes_d3136", "celulas_antes_d2414_modulo", "viga_apoiada_rotula_antes_d2302", "ponta_equivalente_antes_d2303")   # D-2302/D-2303: oráculos da regra anterior

FILEIRAS = [(0.26, 0.59), (0.68, 1.01), (1.10, 1.43), (1.52, 1.85)]


def _trelicada(fileiras=FILEIRAS):
    proj, ed, cob, laje = _caso()
    n = laje.nervura
    forma = dataclasses.replace(n.forma, comprimento=1.20)
    vazios = [el.VazioLaje((x, round((a + b) / 2, 6))) for a, b in fileiras for x in (0.70, 1.90)]
    laje.nervura = dataclasses.replace(n, forma=forma, vazios=vazios)
    return proj, ed, cob, laje


def _barra_em(s, direcao, c, t):
    """A barra de laje da `direcao` na linha c que passa por t (coordenada ao longo dela)."""
    k, kt = (1, 0) if direcao == "x" else (0, 1)
    for b in _de_tipo(s, "grelha_laje"):
        pa, pb = _pontos(s, b)
        if _direcao(s, b) == direcao and abs(pa[k] - c) < 1e-6 and min(pa[kt], pb[kt]) - 1e-9 <= t <= max(pa[kt], pb[kt]) + 1e-9:
            return b
    raise AssertionError(f"sem barra {direcao} em {c} passando por {t}")


def test_transversal_de_borda_na_sobra():
    proj, ed, cob, _laje = _trelicada()
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert _linhas(s, "y") == [2.7]
    secoes = {x.id: x for x in s.secoes}
    barra = _barra_em(s, "y", 2.7, 1.2)
    assert secoes[barra.secao_id].iy == pytest.approx(0.40 * 0.13 ** 3 / 12, rel=1e-9)
    assert 0.40 * 0.13 ** 3 / 12 == pytest.approx(7.3233e-5, rel=1e-4)
    assert dict(barra.modificadores)["grelha"][3] == pytest.approx(1 / 100)


def test_ponta_da_transversal_sobre_a_viga():
    proj, ed, cob, _laje = _trelicada()
    proj.criterios.append(Criterio("grelha_comprimento_plastificado", 1.0, "edifício", ed.id))   # toco face ao eixo
    s = _gerar(proj, ed, cob)
    toco = _barra_em(s, "y", 2.7, 0.05)
    assert dict(toco.modificadores)["grelha"][1] == pytest.approx(0.10 / (0.09 + 0.01 * 200), rel=1e-9)
    assert 0.10 / 2.09 == pytest.approx(0.047847, rel=1e-4)


def test_ponta_da_transversal_com_o_criterio_em_20():
    proj, ed, cob, _laje = _trelicada()
    proj.criterios.append(Criterio("grelha_comprimento_plastificado", 1.0, "edifício", ed.id))
    proj.criterios.append(Criterio("grelha_divisor_plastificacao_borda_trelicada", 20.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    toco = _barra_em(s, "y", 2.7, 0.05)
    assert dict(toco.modificadores)["grelha"][1] == pytest.approx(0.10 / (0.09 + 0.01 * 20), rel=1e-9)
    assert 0.10 / 0.29 == pytest.approx(0.344828, rel=1e-5)


def test_vigotas_ganham_no_na_transversal():
    proj, ed, cob, _laje = _trelicada()
    s = _gerar(proj, ed, cob)
    nos = {round(p[0], 6) for b in _de_tipo(s, "grelha_laje") if _direcao(s, b) == "x"
           and abs(_pontos(s, b)[0][1] - 1.055) < 1e-6 for p in _pontos(s, b)}
    assert 2.7 in nos


def test_transversal_desligada_pelo_criterio():
    proj, ed, cob, _laje = _trelicada()
    proj.criterios.append(Criterio("grelha_trelicada_transversal_borda", 0.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert _linhas(s, "y") == []


def test_borda_de_023_em_duas_linhas():
    fileiras = [(a + 0.07, b + 0.07) for a, b in FILEIRAS]           # primeira fileira de 0,33 a 0,66
    proj, ed, cob, _laje = _trelicada(fileiras)
    s = _gerar(proj, ed, cob)
    linhas = _linhas(s, "x")
    assert linhas[:2] == pytest.approx([0.1575, 0.2725])
    secoes = {x.id: x for x in s.secoes}
    assert secoes[_barra_em(s, "x", 0.1575, 1.5).secao_id].iy == pytest.approx(0.115 * 0.16 ** 3 / 12, rel=1e-9)


@pytest.mark.parametrize("criterio,linhas", [(None, [0.195, 0.665]), (0.4, [0.1475, 0.2425])])
def test_borda_de_019(criterio, linhas):
    """Borda de 0,19 (fileiras a partir de 0,29): por padrão uma linha só, em 0,10 + 0,19/2, como o TQS V26 nas bordas de
    0,165 a 0,205 do EST-OP-LAJES-JUSS (D-2632), e a vigota seguinte em 0,665; com f = 0,4 (a hipótese antiga, D-1057),
    0,19/0,168 = 1,13 → 2 linhas de 0,095."""
    proj, ed, cob, _laje = _trelicada([(a + 0.03, b + 0.03) for a, b in FILEIRAS])
    if criterio:
        proj.criterios.append(Criterio("grelha_trelicada_largura_faixa_borda", criterio, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert _linhas(s, "x")[:2] == pytest.approx(linhas)


def test_capa_na_sobra_sai():
    """Com `grelha_trelicada_transversais` = 1 (capa a cada 0,35: x = 0,35 … 2,80), a linha 2,80 cai na sobra (2,50 a
    2,90) e sai; fica a transversal de borda em 2,70."""
    proj, ed, cob, _laje = _trelicada()
    proj.criterios.append(Criterio("grelha_trelicada_transversais", 1.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    linhas = _linhas(s, "y")
    assert 2.7 in linhas and 2.8 not in linhas and 2.45 in linhas


def test_nervurada_sem_faixa_com_o_criterio_0():
    proj, ed, cob, _laje = caso_nervurada()
    proj.criterios.append(Criterio("grelha_nervurada_faixa_borda", 0.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert _linhas(s, "y") == [0.65, 1.3, 1.95]


@pytest.mark.usefixtures("malha_da_nervurada_antes_d2995")
@pytest.mark.usefixtures("faixa_nervurada_na_base_antes_d2333")
def test_nervurada_com_a_faixa_de_borda_por_padrao():
    """K.3d5m2 (D-1079): o detalhamento tira as nervuras das fôrmas; a faixa de borda passa a ser o padrão."""
    proj, ed, cob, _laje = caso_nervurada()
    s = _gerar(proj, ed, cob)
    assert _linhas(s, "y") == pytest.approx([0.3875, 1.3, 2.2125])


@pytest.mark.usefixtures("malha_da_nervurada_antes_d2995")
@pytest.mark.usefixtures("faixa_nervurada_na_base_antes_d2333")
def test_nervurada_com_a_faixa_de_borda():
    proj, ed, cob, _laje = caso_nervurada()
    proj.criterios.append(Criterio("grelha_nervurada_faixa_borda", 1.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert _linhas(s, "y") == pytest.approx([0.3875, 1.3, 2.2125])
    assert _linhas(s, "x") == pytest.approx([0.3875, 1.5625])
    secoes = {x.id: x for x in s.secoes}
    barra = _barra_em(s, "y", 0.3875, 0.975)
    assert secoes[barra.secao_id].iy == pytest.approx(0.575 * 0.25 ** 3 / 12, rel=1e-9)
    assert 0.575 * 0.25 ** 3 / 12 == pytest.approx(7.48698e-4, rel=1e-5)
    assert dict(barra.modificadores)["grelha"][3] == pytest.approx(1 / 100)


@pytest.mark.parametrize("sobra,primeira", [(0.043, None), (0.045, 0.1225), (0.09, 0.145)])
def test_d2947_sobra_estreita_ate_a_viga(sobra, primeira):
    """D-2947 (FOR*M.GRE do TQS V26 em sete obras, nervura de 0,09): sobra da fileira até a viga com menos de meia nervura não tem
    barra (L207 da OBRA-9, 0,043); com 0,045 tem o retângulo dela (L209); com a largura da nervura, 0,09, é uma vigota
    corrente, T de mesa 0,42 (o intereixo), e não um retângulo (L204). À mão: a 1ª vigota entre blocos fica a sobra + 0,33 +
    0,045 da face (0,10); a linha da sobra, no meio dela."""
    d = 0.10 + sobra - FILEIRAS[0][0]
    proj, ed, cob, _laje = _trelicada([(a + d, b + d) for a, b in FILEIRAS])
    s = _gerar(proj, ed, cob)
    linhas = _linhas(s, "x")
    assert linhas[0] == pytest.approx(primeira or 0.10 + sobra + 0.33 + 0.045, abs=1e-6)
    if primeira:
        sec = {x.id: x for x in s.secoes}[_barra_em(s, "x", linhas[0], 1.5).secao_id]
        if sobra == 0.09:
            assert sec.forma == "T_nervura" and dict(sec.dimensoes)["largura"] == pytest.approx(0.42)
        else:
            assert sec.iy == pytest.approx(sobra * 0.16 ** 3 / 12, rel=1e-6)
    # seções T dos .GRE (0,09 × h, mesa 0,49 na OBRA-3 e na OBRA-13): nenhuma vigota, nem a da borda, tem outra mesa
    mesas = [dict(x.dimensoes)["largura"] for x in s.secoes if x.forma == "T_nervura"]
    assert mesas and all(m == pytest.approx(0.42) for m in mesas)
    proj.criterios.append(Criterio("grelha_trelicada_borda_estreita_tqs", 0.0, "edifício", ed.id))
    assert _linhas(_gerar(proj, ed, cob), "x")[0] == pytest.approx(0.10 + sobra / 2)      # a regra anterior
