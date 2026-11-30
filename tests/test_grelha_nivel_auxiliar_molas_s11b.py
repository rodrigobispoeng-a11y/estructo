"""S.11b (D-1090): molas dos pilares na grelha do nível auxiliar que corta o lance (patamar a meia altura).

Medido no .GRE da escada do Mod-Padrão no TQS V26: os apoios do patamar (−1,40 num Tipo de pé-direito 2,80) nos pilares
que o atravessam têm as molas da planta: Z = E·A/2,80 e giros com Σ = 2/2,80. O Estructo parava em K3-G7-SEM-LANCE
(nenhum lance começa nem acaba na cota do nível), e o solver recusava a transferência (S2-MOLA-REGRA).

Caso do K.9a2: pilares 20 × 20 com um lance de 0 a 3,00 que morre no Tipo (3,00); VE1 20 × 35 em x = 0, de P1 a P3,
no nível auxiliar 1 (desnível 1,40, cota 1,60). Na planta, o pilar só tem o lance de baixo, e o pé-direito dá
L = 3,00 − 0 = 3,00 (D-794): Σ = 1/3,00. Fórmula G7 da D-183 (LEPMOL 1, REDMOL 4), coeficientes em múltiplos de E:
- flexão da VE1 (giro em X, a viga corre em Y): 4·Leqv·d³/12·Σ/REDMOL, Leqv = mín(0,20; 0,20), d = 0,20:
  4 · 0,20 · 0,008 / 12 / 3 / 4 = 4,4444e-5 m³;
- giro em torno da viga (Y): 4·I·Σ/REDMOL, I = 0,20⁴/12 = 1,3333e-4: 4 · 1,3333e-4 / 3 / 4 = 4,4444e-5 m³;
- Z: A/L = 0,04 / 3,00 = 0,013333 m.
"""
import pytest

from estructo.analitico import grelha

from test_nivel_auxiliar_k9a2 import _caso


def _diagonal(v):
    return {a: k for a, b, k in v.mola_regra.coeficientes if a == b}


def test_molas_do_patamar_com_os_lances_da_planta():
    proj, ed, tipo = _caso()
    g = grelha.gerar(proj, ed, tipo.id, nivel=1)
    assert len(g.vinculos) == 2
    assert "K3-G7-SEM-LANCE" not in {d.codigo for d in g.diagnosticos}
    assert "K3-MOLA-NIVEL-AUX" in {d.codigo for d in g.diagnosticos}
    for v in g.vinculos:
        d = _diagonal(v)
        assert d["RX"] == pytest.approx(4 * 0.20 * 0.20 ** 3 / 12 / 3.0 / 4, rel=1e-9)
        assert d["RY"] == pytest.approx(4 * (0.20 ** 4 / 12) / 3.0 / 4, rel=1e-9)
        assert d["UZ"] == pytest.approx(0.04 / 3.0, rel=1e-9)
    assert 4 * 0.20 * 0.20 ** 3 / 12 / 3.0 / 4 == pytest.approx(4.4444e-5, rel=1e-4)


def test_planta_nao_muda():
    """A grelha da planta (nível 0) não passa pela regra nova."""
    proj, ed, tipo = _caso()
    g = grelha.gerar(proj, ed, tipo.id)
    assert "K3-MOLA-NIVEL-AUX" not in {d.codigo for d in g.diagnosticos}


def test_tipo_repetido_como_o_medido():
    """O caso medido no TQS: Tipo repetido (pé-direito 3,00, pilares de 0 a 9) com o patamar a meia altura. Regra D1-4 da
    D-183: Σ = 2/h = 2/3,00 e Z = A/h = 0,04/3,00 (lance de cima tomado igual ao de baixo).
    - giro em X (flexão da VE1): 4 · 0,20 · 0,008/12 · (2/3)/4 = 8,8889e-5 m³;
    - giro em Y: 4 · 1,3333e-4 · (2/3)/4 = 8,8889e-5 m³; Z: 0,013333 m.
    O aviso sai uma vez por pilar."""
    from test_nivel_auxiliar_k9a2 import _caso_dois_pavimentos
    from estructo.modelo import NivelAuxiliar
    proj, ed, tipo = _caso_dois_pavimentos()
    tipo.niveis_auxiliares = [NivelAuxiliar(1, 1.50)]
    g = grelha.gerar(proj, ed, tipo.id, 1, nivel=1)
    assert len(g.vinculos) == 2
    for v in g.vinculos:
        d = _diagonal(v)
        assert d["RX"] == pytest.approx(4 * 0.20 * 0.20 ** 3 / 12 * (2 / 3.0) / 4, rel=1e-9)
        assert d["RY"] == pytest.approx(4 * (0.20 ** 4 / 12) * (2 / 3.0) / 4, rel=1e-9)
        assert d["UZ"] == pytest.approx(0.04 / 3.0, rel=1e-9)
    avisos = [x for x in g.diagnosticos if x.codigo == "K3-MOLA-NIVEL-AUX"]
    assert len(avisos) == len({x.elemento_id for x in avisos}) == 2
