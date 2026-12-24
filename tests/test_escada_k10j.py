"""K.10j (pedido do Eng. Rodrigo de 13/11/2026 14h22 Cuiabá): no lançamento os degraus se ajustam ao conforto; depois
espelho e piso podem ser mudados no painel e, fora do conforto, a escada fica com aviso. As faixas são critérios
(categoria Escadas): Blondel 2e + p de 0,63 a 0,65 m (D-116), espelho de 0,16 a 0,18 e piso de 0,28 a 0,32 (NBR 9050,
6.8.2).

Oráculos à mão. K.10l (pedido de 13/11/2026 14h32) mudou a regra: piso múltiplo de 5 cm, e = subida / n, e a sobra
da linha (L − (n − 2)·p, positiva) no último piso; B = 2e + p; distância às três faixas somada, depois a do ajuste à
faixa do piso. Com as faixas padrão o único piso múltiplo de 5 cm dentro é 0,30.
- subida 3,06, linha 5,00: com p = 0,30, B na faixa pede e de 0,165 a 0,175 → n = 18 (e 0,17, B 0,64), atende;
  ajuste 5,00 − 16 × 0,30 = 0,20.
- subida 2,88, linha 4,50: n = 16 → e 0,18, p 0,30, B 0,66 (fora 0,01), ajuste 4,50 − 14 × 0,30 = 0,30; n = 17 com
  p 0,30 não deixa sobra (4,50 − 15 × 0,30 = 0) e com 0,25 ou 0,35 sai do piso (0,03) e de Blondel (0,0412 e
  0,0388); n = 15 → e 0,192 fora (0,012) e, com 0,25, piso fora (0,03); n = 18 com 0,30 não cabe. Nenhum atende;
  escolhido 16 (distância 0,01), atende = False. (Antes, K.10j, eram os pisos iguais à linha / (n − 1).)
- Faixa de Blondel mudada no critério para 0,64–0,66: no segundo caso n = 16 (B 0,66) passa a atender.
"""
import pytest

from estructo import criterios as cr
from estructo.modelo import escadas as esc


def test_criterios_de_conforto():
    lim = esc.limites_de_conforto()
    assert lim == pytest.approx({"blondel_min": 0.63, "blondel_max": 0.65, "espelho_min": 0.16, "espelho_max": 0.18,
                                 "piso_min": 0.28, "piso_max": 0.32, "modulo_piso": 0.05})
    assert {*esc.CRITERIOS_CONFORTO, "escadas_empuxo_no_portico", "rampa_carga_do_pe"} == set(cr.da_categoria("Escadas"))   # K.9d4: o empuxo


def test_escolhe_o_que_atende():
    n, e, p, ok = esc.degraus_por_conforto(3.06, 5.0)
    assert (n, ok) == (18, True) and e == pytest.approx(0.17) and p == pytest.approx(0.30)


def test_nenhum_atende_fica_o_mais_perto():
    n, e, p, ok = esc.degraus_por_conforto(2.88, 4.5)
    assert (n, ok) == (16, False) and e == pytest.approx(0.18) and p == pytest.approx(0.30)


def test_faixa_do_criterio_muda_a_escolha():
    lim = {**esc.limites_de_conforto(), "blondel_min": 0.64, "blondel_max": 0.66}
    assert esc.degraus_por_conforto(2.88, 4.5, lim)[0::3] == (16, True)


def test_criterio_do_projeto_vale():
    from estructo.modelo import Criterio, Edificio, Obra, Projeto
    ed = Edificio("E")
    proj = Projeto(obra=Obra("X", autores=["A"]), edificios=[ed])
    proj.criterios.append(Criterio("escadas_blondel_max", 0.66, "edifício", ed.id))
    assert esc.limites_de_conforto(proj, ed)["blondel_max"] == pytest.approx(0.66)


def test_recusa_subida_ou_linha_nula():
    with pytest.raises(ValueError):
        esc.degraus_por_conforto(0.0, 3.0)
