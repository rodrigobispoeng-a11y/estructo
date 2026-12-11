"""D-2011 (11/12/2026, VI.10d8h, OBRA-4): a viga inclinada (rampa, `Viga.dfs_fim`) fica no pórtico na cota real, e o pilar
que ela cruza ganha nó na cota da rampa no centro dele, como a viga da escada em balanço (S.8a).

Oráculo do TQS: pórtico do TQS V26 da OBRA-4 (ESPACIAL/FOR0001.POR, pasta privada): as rampas V8003/V8004 do pódio
(«DFS 0.00 … DFS 171.00» por nó no LDF) são as barras 1155–1169, de 6,43 m a 4,72 m, e os pilares que elas cruzam têm nó
na cota da rampa (nó 865 a 5,04 m no pilar do meio, ligado à barra da viga). Com a rampa plana na cota da planta (regra
antiga, D-1555) os pilares do pódio levavam metade do cortante do vento X do TQS (18 × 32 kN) e o pódio andava 7–14 %
a mais.

Oráculo à mão: pavimentos a 0, 3 e 6 m; P1 (x = 0), P2 (x = 3) e P3 (x = 6), 25 × 25, do chão à cobertura. V1 14/40 na
cobertura de P1 a P3, dfs 0 no início e 1,00 m no fim. O eixo analítico vai de centro a centro (0 a 6 m), então no P2
(meio) o topo da viga está a 6 − 0,50 = 5,50 m e no P3 a 6 − 1,00 = 5,00 m: os pilares têm nó a 5,50 (P2) e 5,00 (P3),
e as barras da viga chegam a eles (sem braço vertical de 0,5 ou 1 m). Critério 0: nenhum nó de pilar fora das plantas.
"""
import pytest
from test_grelha_pavimento import _pilar

from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


def _rampa(criterio=None):
    ed = Edificio("R", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Térreo", 3.0, 3.0, "Tipo"),
                                                  Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    if criterio is not None:
        proj.criterios.append(Criterio("portico_rampa_cota_real", criterio, "edifício", ed.id))
    fund, ter, cob = ed.pavimentos
    for nome, x in (("P1", 0.0), ("P2", 3.0), ("P3", 6.0)):
        _pilar(ed, nome, x, 0.0, fund, ter, b=0.25, h=0.25)
    cob.vigas.append(el.Viga("V1", b=0.14, h=0.40, pontos=[(0.0, 0.0), (6.0, 0.0)], dfs=0.0, dfs_fim=1.0))
    snap = portico.gerar(proj, ed)
    assert snap.erros == []
    return snap


def _cotas_dos_pilares(snap, x):
    nos = {n.id: n for n in snap.nos}
    zs = set()
    for b in snap.barras:
        if b.origem[0].motivo == "trecho_viga":
            continue
        a, c = nos[b.no_i], nos[b.no_j]
        if abs(a.x - c.x) < 1e-6 and abs(a.y - c.y) < 1e-6 and abs(a.x - x) < 1e-6 and abs(a.z - c.z) > 1e-6:
            zs |= {round(a.z, 3), round(c.z, 3)}
    return zs


def test_pilares_com_no_na_cota_da_rampa():
    snap = _rampa()
    assert 5.5 in _cotas_dos_pilares(snap, 3.0)
    assert 5.0 in _cotas_dos_pilares(snap, 6.0)
    assert 6.0 in _cotas_dos_pilares(snap, 0.0)


def test_barras_da_rampa_chegam_nos_nos_da_rampa():
    snap = _rampa()
    nos = {n.id: n for n in snap.nos}
    zs = sorted(round(nos[n].z, 3) for b in snap.barras if b.origem[0].motivo == "trecho_viga"
                for n in (b.no_i, b.no_j))
    assert 5.5 in zs and 5.0 in zs


def test_criterio_desligado_rampa_na_planta():
    snap = _rampa(criterio=0.0)
    assert _cotas_dos_pilares(snap, 3.0) <= {0.0, 3.0, 6.0}
    assert _cotas_dos_pilares(snap, 6.0) <= {0.0, 3.0, 6.0}
