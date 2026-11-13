"""K.10j (pedido do Eng. Rodrigo de 13/11/2026 14h22 Cuiabá): no lançamento os degraus se ajustam ao conforto; depois
espelho e piso podem ser mudados no painel e, fora do conforto, a escada fica com aviso. As faixas são critérios
(categoria Escadas): Blondel 2e + p de 0,63 a 0,65 m (D-116), espelho de 0,16 a 0,18 e piso de 0,28 a 0,32 (NBR 9050,
6.8.2).

Oráculos à mão (e = subida / n, p = linha / (n − 1), B = 2e + p; distância às faixas somada):
- subida 3,06, linha 5,00: n = 17 → e 0,18, p 0,3125, B 0,6725 (fora); n = 18 → e 0,17, p 5/17 = 0,294118,
  B 0,634118 (dentro das três); n = 19 → p 0,277778 (piso fora). Escolhido 18, atende.
- subida 2,88, linha 5,00: n = 16 → B 0,36 + 0,3333 = 0,6933 (fora 0,0433); n = 17 → e 0,169412, p 0,3125,
  B 0,651324 (fora 0,001324, o resto dentro); n = 18 → e 0,16, p 0,294118, B 0,614118 (fora 0,015882). Nenhum atende;
  escolhido 17 (menor distância), atende = False.
- Faixa de Blondel mudada no critério para 0,64–0,66: no segundo caso n = 17 (B 0,6513) passa a atender.
"""
import pytest

from estructo import criterios as cr
from estructo.modelo import escadas as esc


def test_criterios_de_conforto():
    lim = esc.limites_de_conforto()
    assert lim == pytest.approx({"blondel_min": 0.63, "blondel_max": 0.65, "espelho_min": 0.16, "espelho_max": 0.18,
                                 "piso_min": 0.28, "piso_max": 0.32})
    assert set(esc.CRITERIOS_CONFORTO) == set(cr.da_categoria("Escadas"))


def test_escolhe_o_que_atende():
    n, e, p, ok = esc.degraus_por_conforto(3.06, 5.0)
    assert (n, ok) == (18, True) and e == pytest.approx(0.17) and p == pytest.approx(5.0 / 17)


def test_nenhum_atende_fica_o_mais_perto():
    n, e, p, ok = esc.degraus_por_conforto(2.88, 5.0)
    assert (n, ok) == (17, False) and e == pytest.approx(2.88 / 17) and p == pytest.approx(0.3125)


def test_faixa_do_criterio_muda_a_escolha():
    lim = {**esc.limites_de_conforto(), "blondel_min": 0.64, "blondel_max": 0.66}
    assert esc.degraus_por_conforto(2.88, 5.0, lim)[0::3] == (17, True)


def test_criterio_do_projeto_vale():
    from estructo.modelo import Criterio, Edificio, Obra, Projeto
    ed = Edificio("E")
    proj = Projeto(obra=Obra("X", autores=["A"]), edificios=[ed])
    proj.criterios.append(Criterio("escadas_blondel_max", 0.66, "edifício", ed.id))
    assert esc.limites_de_conforto(proj, ed)["blondel_max"] == pytest.approx(0.66)


def test_recusa_subida_ou_linha_nula():
    with pytest.raises(ValueError):
        esc.degraus_por_conforto(0.0, 3.0)
