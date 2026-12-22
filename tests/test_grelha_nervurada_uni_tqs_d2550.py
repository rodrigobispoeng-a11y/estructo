"""D-2550 (VI.11e3e4): grelha da nervurada unidirecional × FOR0003M.GRE do TQS V26 (modelo-padrão
`python -m tools.obra_padrao_lajes_tqs --uni`, Piso 1, processado do zero; seis lajes de 5 × 5 m, nervura 12/60, h 30).

Oráculo: os números do .GRE. Cargas em tf/m com 3 casas (a tolerância é a do arredondamento, meia unidade da 3.ª casa,
mais 0,1 % da carga); comprimentos totais das barras fora das rígidas dos pilares; as duas faixas de cada laje.
"""
import math

import pytest

from estructo.modelo import Criterio
from tools.obra_padrao_lajes_tqs import projeto_lajes

TF = 9.80665
# laje: (nervura: PP, permanente, acidental; comprimento), (faixa: idem)
GRE = {"L1": ((0.117, 0.036, 0.054, 39.675), (0.305, 0.095, 0.142, 9.875)),
       "L2": ((0.116, 0.036, 0.054, 39.675), (0.304, 0.094, 0.142, 10.000))}
PP_GRE = {"L3": (0.117, 0.305), "L4": (0.116, 0.304), "L5": (0.117, 0.305), "L6": (0.117, 0.305)}


@pytest.fixture(scope="module")
def grelha():
    from estructo.vigas import processamento as vp
    proj = projeto_lajes(True)
    ed = proj.edificios[0]
    proj.criterios.append(Criterio("peso_especifico_concreto_armado", 2.5 * TF, "edifício", ed.id))     # tf/m³, o do TQS
    pav = ed.pavimentos[1]
    s = vp.grelha_carregada(proj, ed, pav.id)
    assert s.erros == []
    nomes = {x.id: x.nome for x in pav.lajes}
    nos = {n.id: (n.x, n.y) for n in s.nos}
    formas = {x.id: x.forma for x in s.secoes}
    cargas = {}
    for c in s.cargas:
        cargas[(c.barra_id, c.caso)] = cargas.get((c.barra_id, c.caso), 0.0) - c.q[2] / TF
    grupos = {}
    for b in s.barras:
        laje = nomes.get(b.origem[0].elemento_id)
        if b.tipo == "grelha_laje" and laje:
            grupos.setdefault((laje, formas[b.secao_id] == "T_nervura"), []).append(
                (nos[b.no_i], nos[b.no_j], [cargas[(b.id, k)] for k in ("PP", "Permanente", "Variável")]))
    return grupos


def _confere(barras, coluna, valor):
    for _a, _b, q in barras:
        assert q[coluna] == pytest.approx(valor, abs=0.0005 + 0.001 * valor)


@pytest.mark.parametrize("laje", sorted(GRE))
@pytest.mark.parametrize("nervura", (True, False))
def test_cargas_e_comprimentos_do_gre(grelha, laje, nervura):
    barras = grelha[(laje, nervura)]
    *cargas, comprimento = GRE[laje][0 if nervura else 1]
    assert sum(math.dist(a, b) for a, b, _q in barras) == pytest.approx(comprimento, abs=1e-6)
    for k, valor in enumerate(cargas):
        _confere(barras, k, valor)


@pytest.mark.parametrize("laje", sorted(PP_GRE))
def test_peso_proprio_das_outras_lajes(grelha, laje):
    _confere(grelha[(laje, True)], 0, PP_GRE[laje][0])
    _confere(grelha[(laje, False)], 0, PP_GRE[laje][1])


def test_no_da_nervura_com_a_faixa_junto_do_pilar(grelha):
    """P6 (face em x = 4,80): o nó 117 do .GRE, x = 4,7625 e y = 4,865, a 3,75 cm da face."""
    for nervura in (True, False):
        pontas = [p for a, b, _q in grelha[("L1", nervura)] for p in (a, b)]
        assert any(math.dist(p, (4.7625, 4.865)) < 1e-6 for p in pontas)
