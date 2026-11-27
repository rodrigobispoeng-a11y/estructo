"""D-423: perna das barras da malha inferior pelo padrão das pranchas do escritório.

Oráculo independente: as pranchas 004 e 006 (DET. ARM. SAPATAS, privado/REF-PRANCHAS, fora do repositório), medidas
lidas do desenho e conferidas à mão, cobrimento 3 cm (a reta é B − 6: S45 com B = 105 tem reta 99):
- S45 (006): 105 × 130, h = 40, h0 = 30, ø10. 1ª camada 30 − 2·3 = 24; 2ª camada 24 − 2·1,0 = 22.
- S48 (006): 160 × 185, h = 65, h0 = 40, ø12,5. 1ª camada 40 − 6 = 34; 2ª 34 − 2·1,25 = 31,5 → 32 (para cima).
- S49+S50 (006): retangular, h = 40, ø10. 1ª camada 40 − 6 = 34; 2ª 32.
A perna NÃO é metade da altura: o 22 da S51 (h = 45) é a 2ª camada com h0 = 30.
"""
import pytest

from estructo.aplicacoes import sapata as sp


def _pernas(B, L, h, h0, phi, n=8, s=0.12):
    d = sp.SapataDados(nome="S", B=B, L=L, h=h, h0=h0, cobrimento=0.03,
                       malhas={"inferior_x": sp.Malha(phi, n, s), "inferior_y": sp.Malha(phi, n, s)})
    arm = sp.detalhar(d)
    return {p.chave: p.perna for p in arm.posicoes}


@pytest.mark.parametrize("B, L, h, h0, phi, p1, p2", [
    (1.05, 1.30, 0.40, 0.30, 10.0, 24, 22),     # S45
    (1.60, 1.85, 0.65, 0.40, 12.5, 34, 32),     # S48
    (1.25, 2.00, 0.40, None, 10.0, 34, 32),     # S49+S50, retangular
])
def test_pernas_como_as_pranchas_do_escritorio(B, L, h, h0, phi, p1, p2):
    pernas = _pernas(B, L, h, h0, phi)
    assert pernas["inferior_x"] == p1
    assert pernas["inferior_y"] == p2


def test_caso_da_fatia_120x120x60():
    # h = 60, c = 3, ø12,5: 60 − 6 = 54; 54 − 2,5 = 51,5 → 52 (prancha da fatia: C = 114 + 2·54 = 222 e 114 + 2·52 = 218)
    pernas = _pernas(1.20, 1.20, 0.60, None, 12.5, n=9, s=0.14)
    assert (pernas["inferior_x"], pernas["inferior_y"]) == (54, 52)


def test_modo_sapatacalc_mantem_um_o():
    d = sp.SapataDados(nome="S", B=1.05, L=1.30, h=0.40, h0=0.30, cobrimento=0.03, compativel_sapatacalc=True,
                       malhas={"inferior_x": sp.Malha(10.0, 8, 0.12), "inferior_y": sp.Malha(10.0, 8, 0.12)})
    pernas = {p.chave: p.perna for p in sp.detalhar(d).posicoes}
    assert pernas["inferior_y"] == 23           # 24 − 1,0 (SapataCalc, D-149)
