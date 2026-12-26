"""K.3d5i (D-1077): mola G11 do pilar de borda na laje nervurada com a largura da alma da nervura, como o TQS.

Oráculo (conta à mão, D-186: k_z = E·b·d/L/div_z, divisor 4, lance de baixo L = 3,00 m, d = mín(corda 0,30; 1,5·h)
= 0,30 m), conferido no .GRE do Piso 2 do EST-CT-D4-P2 (TQS V26, R4): as molas dos pilares de borda P2, P4, P12, P14
saem com 6374 tf/m = E·0,095·0,30/3/4 com E = 26,32 GPa, isto é, b = 0,095 m (alma média da fôrma 60 × 60), e não
o intereixo de 0,60 m da faixa maciça entre a face da viga e o primeiro cruzamento de nervuras.
"""
import pytest

from estructo.analitico import grelha
from estructo.modelo import Criterio
from tools.edificio_teste_tqs import projeto_teste


@pytest.fixture(scope="module")
def piso2():
    proj = projeto_teste("nunca", parte2=True, horizontais=False)
    ed = proj.edificios[0]
    # D-1079: oráculo escrito com as linhas da grelha no intereixo até a face (antes da faixa de borda única)
    proj.criterios.append(Criterio("grelha_nervurada_faixa_borda", 0.0, "edifício", ed.id))
    # D-2415: oráculo do canto escrito com a T da nervura de borda escalada pela largura tributária
    proj.criterios.append(Criterio("grelha_nervura_mesa_minima_intereixo", 0.0, "edifício", ed.id))
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 2")
    args = next(x for x in grelha.grelhas_da_transferencia(ed) if x[0] == pav.id)
    g = grelha.carregada(proj, ed, *args)
    nome = {p.id: p.nome for p in ed.pilares}
    nos = {n.id: n for n in g.nos}
    molas = {}
    for v in g.vinculos:
        m = v.mola_regra
        if m is None or not m.regra.startswith("G11:"):
            continue
        n = nos[v.no]
        kz = dict(((a, b), c) for a, b, c in m.coeficientes)[("UZ", "UZ")]
        molas[(nome[v.origem[0].elemento_id], round(n.x, 3), round(n.y, 3))] = kz
    return molas


def test_mola_g11_da_borda_com_a_alma_da_nervura(piso2):
    # nervura cheia (intereixo 0,60): b = bw médio 0,095 m
    esperado = 0.095 * 0.30 / 3.0 / 4.0                     # 0,002375 (× E = 6374 tf/m do .GRE)
    for chave in (("P2", 4.9, 0.15), ("P4", 15.1, 0.15), ("P12", 4.9, 9.85), ("P14", 15.1, 9.85), ("P10", 19.85, 5.0)):
        assert piso2[chave] == pytest.approx(esperado, rel=1e-6), chave


def test_mola_g11_do_canto_com_a_nervura_de_borda(piso2):
    # nervura de borda x = 0,10: largura tributária 0,325 m (meio intereixo 0,30 + 0,025 até o contorno da laje
    # no eixo da viga de borda, x = 0,075),
    # b = 0,095 × 0,325 / 0,60 = 0,051458 m
    esperado = 0.095 * 0.325 / 0.60 * 0.30 / 3.0 / 4.0      # 0,0012865
    assert piso2[("P1", 0.1, 0.15)] == pytest.approx(esperado, rel=1e-6)
