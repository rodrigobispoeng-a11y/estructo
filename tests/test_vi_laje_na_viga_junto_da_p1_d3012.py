"""D-3012 (25/12/2026; superelemento FOR0006MSE.GRE do TQS, LAZER da OBRA-7, Modelo VI): a linha da malha da laje que cruza a viga
a menos de 0,10 m do nó do pilar (dentro do trecho da ligação P1). No TQS a viga é cortada nos dois pontos, o do pilar (nó 2996)
e o da linha (2994, a 9,4 cm), e a linha pende da viga, que segue contínua. O Estructo prendia a linha ao nó do pilar.

Caso: quadrado 6 × 6 m, pilares nos cantos, laje de 12 cm, V5 de 1,20 m no eixo y = 3 e P5 de 80 × 25 em (2,39; 3,18), fora do eixo da
viga; malha de 0,35 m, com a linha x = 7 × 0,35 = 2,45 a 6 cm do pilar.

Oráculo: a topologia do .GRE do TQS: a linha se liga a um nó da viga (a 0,11 m do pilar, 1 cm além da P1 de 0,10 m), não ao do pilar."""
import math

import numpy as np
import pytest

from estructo.analitico import modelo_vi, portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from test_modelo_vi_montagem import _com_cargas


def _vi(ligado: float, xp: float = 2.39, vizinho: float = 0.0):
    ed = Edificio("D-3012", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    ed.modelo_estrutural = "VI"
    fund, piso = ed.pavimentos
    p6 = (("P6", xp + vizinho, 2.82, 0.80, 0.25),) if vizinho else ()
    for nome, x, y, b, h in (*p6, ("P1", 0.0, 0.0, 0.40, 0.40), ("P2", 6.0, 0.0, 0.40, 0.40), ("P3", 0.0, 6.0, 0.40, 0.40),
                             ("P4", 6.0, 6.0, 0.40, 0.40), ("P5", xp, 3.18, 0.80, 0.25)):
        p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = b, h
        ed.pilares.append(p)
    for nome, pts in (("V1", [(0.0, 0.0), (6.0, 0.0)]), ("V2", [(0.0, 6.0), (6.0, 6.0)]),
                      ("V3", [(0.0, 0.0), (0.0, 6.0)]), ("V4", [(6.0, 0.0), (6.0, 6.0)])):
        piso.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    v5 = el.Viga("V5", b=1.20, h=0.50, pontos=[(0.0, 3.0), (6.0, 3.0)])
    piso.vigas.append(v5)
    for nome, ya, yb in (("L1", 0.0, 3.0), ("L2", 3.0, 6.0)):
        piso.lajes.append(el.Laje(nome, contorno=[(0.0, ya), (6.0, ya), (6.0, yb), (0.0, yb)], espessura=0.12))
    proj = Projeto(edificios=[ed])
    proj.criterios = [Criterio("portico_vi_laje_na_viga_junto_da_p1", ligado, "edifício", ed.id)]
    return modelo_vi.incorporar_lajes(proj, ed, portico.gerar(proj, ed)), v5.id


def _da_linha(vi, x=2.45):
    """(motivo, x do outro nó) dos elos rígidos do nó da linha da laje no eixo da V5."""
    no = next(n for n in vi.nos if math.dist((n.x, n.y), (x, 3.0)) < 1e-3 and abs(n.z - 3.0) < 1e-3)
    outro = lambda b: vi.no(b.no_j if b.no_i == no.id else b.no_i)                               # noqa: E731
    return [(b.origem[0].motivo, outro(b)) for b in vi.barras if b.tipo == "elo_rigido" and no.id in (b.no_i, b.no_j)]


def test_a_linha_junto_do_pilar_liga_a_viga():
    vi, v5 = _vi(1.0)
    (motivo, n), = _da_linha(vi)
    assert motivo == "vi_laje_junto_da_p1"
    assert (n.x, n.y) == pytest.approx((2.39 + 0.11, 3.0), abs=1e-4)
    da_viga = [b for b in vi.barras if b.tipo == "portico" and n.id in (b.no_i, b.no_j)]
    assert len(da_viga) == 2 and all(b.origem[0].elemento_id == v5 for b in da_viga)


def test_com_o_criterio_desligado_volta_ao_no_do_pilar():
    vi, _v5 = _vi(0.0)
    (motivo, n), = _da_linha(vi)
    assert motivo == "vi_laje_trecho_rigido" and n.x == pytest.approx(2.39, abs=1e-4)


def test_a_linha_no_eixo_do_pilar_nao_muda():
    pedir = [sorted((b.tipo, vi.no(b.no_i).x, vi.no(b.no_i).y, vi.no(b.no_j).x, vi.no(b.no_j).y) for b in vi.barras)
             for vi, _v in (_vi(1.0, xp=2.45), _vi(0.0, xp=2.45))]
    assert pedir[0] == pedir[1]


def test_a_carga_na_linha_chega_as_bases():
    """Equilíbrio (Beer e Johnston, *Estática*, 9.ª ed., 4.1): 40 kN no nó da linha; Σ reações = 40 kN."""
    vi, _v5 = _vi(1.0)
    _equilibrio(vi)


@pytest.mark.parametrize("dist", [0.13, 0.19, 0.21, 0.25])
def test_dois_pilares_quase_encostados_na_mesma_viga(dist):
    """O corte além da P1 de um pilar deixa lugar para a do outro; sem isso o solver recusava o pedaço entre eles."""
    _equilibrio(_vi(1.0, vizinho=dist)[0])


def _equilibrio(vi):
    no = next(n.id for n in vi.nos if math.dist((n.x, n.y), (2.45, 3.0)) < 1e-3 and abs(n.z - 3.0) < 1e-3)
    r = ss.resolver_snapshot(_com_cargas(vi, [(no, (0.0, 0.0, -40.0))]), "T")
    assert np.sum([v[:3] for v in r.reacoes.values()], axis=0) == pytest.approx([0.0, 0.0, 40.0], abs=1e-6)
