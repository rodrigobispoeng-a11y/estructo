"""D-3379 (VI.11g3): faixa de laje que chega à parede do núcleo com o poço do elevador do outro lado, sem a ponta plastificada.

Oráculo: Tipo/FOR0004M.GRE e FOR0004MSE.GRE da EST-OP-NUCLEO no TQS V26.8. As faixas que chegam ao P13 (paredes de 20 cm, poço entre elas) têm a
inércia inteira até a face; as da linha x = 10,15, que corre por dentro da parede, têm a barra de 0,01 m com I/40, como as do P5 na borda."""
import math

import pytest

from estructo.analitico import grelha as gr
from tools.obra_padrao_nucleo_tqs import projeto_nucleo


@pytest.fixture(scope="module")
def pontas():
    proj = projeto_nucleo()
    ed = proj.edificios[0]
    s = gr.gerar(proj, ed, next(p for p in ed.pavimentos if p.nome == "Tipo").id)
    nos = {k.id: (k.x, k.y) for k in s.nos}
    saida = {}
    for b in s.barras:
        if b.tipo != "grelha_laje":
            continue
        for p, q in ((nos[b.no_i], nos[b.no_j]), (nos[b.no_j], nos[b.no_i])):
            d = (q[0] - p[0], q[1] - p[1])
            saida[round(p[0], 3), round(p[1], 3), "x" if abs(d[0]) > abs(d[1]) else "y", 1 if sum(d) > 0 else -1] = math.hypot(*d)
    return saida


def _curta(pontas, x, y, direcao, sentido):
    return pontas[x, y, direcao, sentido] == pytest.approx(0.01, abs=1e-6)


@pytest.mark.parametrize("ponta", [(7.8, 6.65, "x", -1), (10.2, 7.0, "x", 1), (8.4, 7.9, "y", 1), (9.8, 7.9, "y", 1)])
def test_com_o_poco_atras_a_faixa_vai_inteira_ate_a_parede(pontas, ponta):
    assert not _curta(pontas, *ponta)


@pytest.mark.parametrize("ponta", [(10.15, 7.9, "y", 1), (10.15, 5.9, "y", -1), (0.1, 6.65, "x", 1), (17.9, 5.6, "x", -1)])
def test_as_outras_seguem_com_a_ponta(pontas, ponta):
    assert _curta(pontas, *ponta)
