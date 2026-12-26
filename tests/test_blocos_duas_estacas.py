"""D-429 (Eng. Rodrigo, 21/11/2026: «Prancha 007 (BE25)»): bloco de 2 estacas armado como o BE25 da prancha 007.

Oráculo: o quadro de ferros do BE25 da prancha 007 do escritório (lido da prancha, não do código): bloco 170 × 70 cm,
h = 70 cm, cobrimento 3 cm, embutimento 5 cm, estacas a 100 cm, pilar 40 × 19:
- N1 5 ø6.3 C/15, anel 164 × 64, C = 472;
- N2 4 ø16, U 58 / 163 / 58, C = 279;
- N3 4 ø6.3 C/20, U 7 / 163 / 7, C = 177;
- N4 9 ø6.3 C/20, estribo 61 × 59, C = 256.
As áreas de entrada (tirante 8 cm², faces 1,5 cm²/m, bitola mínima do tirante 16) são as que levam às quantidades
da prancha; as medidas e os comprimentos saem só da geometria e das regras da D-429.
"""
import pytest

from estructo.fundacoes.blocos import armacao as ar
from estructo.fundacoes.blocos.contrato import Bloco, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos.reacoes import ForaDoDominio


def _be25(estacas=None):
    est = estacas or (Estaca("E1", -0.50, 0.0, 0.30), Estaca("E2", 0.50, 0.0, 0.30))
    cont = ((-0.85, -0.35), (0.85, -0.35), (0.85, 0.35), (-0.85, 0.35))
    return Bloco("BE25", cont, 0.70, est, (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.40, 0.19)),),
                 embutimento=0.05, cobrimento=0.03)


NEC = ar.Necessidades(as_face=1.5, faixas=(ar.Faixa("x", 0.0, 8.0),))


def test_bloco_de_2_estacas_igual_ao_be25_da_prancha_007():
    arm = ar.armar_duas_estacas(_be25(), NEC, ar.Parametros(bitola_min_inferior=16))
    got = [(p.marca, p.familia, p.quantidade, p.bitola, p.espacamento_cm, tuple(p.trechos), p.comprimento_cm)
           for p in arm.pecas]
    assert got == [
        (1, "anel pele", 5, 6.3, 15, (164, 64), 472),
        (2, "faixa x", 4, 16.0, None, (58, 163, 58), 279),
        (3, "superior x", 4, 6.3, 20, (7, 163, 7), 177),
        (4, "estribo transversal", 9, 6.3, 20, (61, 59), 256),
    ]


def test_armar_bloco_escolhe_o_arranjo_de_2_estacas_so_em_linha_x():
    par = ar.Parametros(bitola_min_inferior=16)
    assert ar.armar_bloco(_be25(), NEC, par).pecas[0].familia == "anel pele"
    em_y = (Estaca("E1", 0.0, -0.50, 0.30), Estaca("E2", 0.0, 0.50, 0.30))
    with pytest.raises(ForaDoDominio):
        ar.armar_duas_estacas(_be25(em_y), NEC, par)
