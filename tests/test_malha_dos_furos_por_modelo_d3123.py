"""D-3123: a malha pela partição dos furos (D-2934), lida nos superelementos do Modelo VI, não vale no Modelo IV.

Oráculo: no FOR*M.GRE do Modelo IV (seis plantas da OBRA-8, TQS V26) as linhas em volta dos furos são as do reticulado das células; na L5 do
modelo de lajes isso é a nervura x = 7,195 inteira de um lado ao outro do furo que lhe corta a borda (7,195 = 7,50 − 0,6095/2).
"""
import pytest

from tests import test_grelha_nervurada_bi_furo_d2616 as furo

FURO_NA_NERVURA = [(7.2, 7.0), (8.0, 7.0), (8.0, 8.0), (7.2, 8.0)]


@pytest.mark.parametrize("modelo, opcao, nervura_inteira", [("IV", None, True), ("VI", None, False), ("IV", 2.0, False), ("VI", 0.0, True)])
def test_a_nervura_cortada_pelo_furo(monkeypatch, modelo, opcao, nervura_inteira):
    original = furo.projeto_lajes

    def projeto():
        proj = original()
        proj.edificios[0].modelo_estrutural = modelo
        return proj
    monkeypatch.setattr(furo, "projeto_lajes", projeto)
    criterio = {} if opcao is None else {"grelha_nervurada_bi_particao_furos": opcao}
    linhas = furo._linhas(furo._grelha(furo=FURO_NA_NERVURA, **criterio)[0])
    assert any(d == "y" and abs(c - 7.195) < 1.5e-3 for d, c in linhas) is nervura_inteira
    assert any(d == "y" and abs(c - (7.115 + 7.2) / 2) < 1.5e-3 for d, c in linhas) is not nervura_inteira
