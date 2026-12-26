"""K.3d5k (D-1078): trecho rígido da viga dentro do pilar na grelha, até a face menos 0,3·h (NBR 6118, 14.6.2.1).

Oráculo (conta à mão, conferida no .GRE do Piso 2 do EST-CT-D4-P2, TQS V26): a V3 (15/50, eixo x = 0) passa pelo
pilar-parede P6 (20 × 200, y de 4,00 a 6,00, centro em y = 5,00). Rígido do nó do apoio até 4,00 + 0,3 × 0,50 = 4,15 e
até 6,00 − 0,15 = 5,85, como as barras de seção 1 do .GRE (4,15–5,00 e 5,00–5,85). Nos pilares 30 × 30 com viga de 50,
a face menos 0,15 cai no eixo do pilar: nenhum trecho rígido.
"""
import pytest

from estructo.analitico import grelha
from estructo.modelo import Criterio
from tools.edificio_teste_tqs import projeto_teste


def _grelha(ligado=True):
    """`ligado` None: o padrão do critério (1 desde a K.3d5k2, D-1078)."""
    proj = projeto_teste("nunca", parte2=True, horizontais=False)
    ed = proj.edificios[0]
    if ligado is not None:
        proj.criterios.append(Criterio("grelha_trecho_rigido_vigas", 1.0 if ligado else 0.0, "edifício", ed.id))
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 2")
    return grelha.carregada(proj, ed, *next(x for x in grelha.grelhas_da_transferencia(ed) if x[0] == pav.id))


def _elos_de_viga(g):
    nos = {n.id: n for n in g.nos}
    out = []
    for b in g.barras:
        if b.tipo == "elo_rigido" and any(o.motivo == "trecho_rigido_viga" for o in b.origem):
            a, e = nos[b.no_i], nos[b.no_j]
            out.append(tuple(sorted(((round(a.x, 3), round(a.y, 3)), (round(e.x, 3), round(e.y, 3))))))
    return sorted(out)


def test_viga_sobre_o_pilar_parede_tem_trecho_rigido_ate_a_face_menos_0_3h():
    assert _elos_de_viga(_grelha()) == [((0.0, 4.15), (0.0, 5.0)), ((0.0, 5.0), (0.0, 5.85))]


def test_criterio_desligado_sem_trecho_rigido():
    assert _elos_de_viga(_grelha(False)) == []


def test_trecho_rigido_ligado_por_padrao():
    assert _elos_de_viga(_grelha(None)) == [((0.0, 4.15), (0.0, 5.0)), ((0.0, 5.0), (0.0, 5.85))]
