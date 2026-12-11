"""D-1605 (OBRA-7, L8008 na 05-GARAGEM): a ligação pelas bordas (T.10) criava um nó novo no vértice do contorno onde já
havia o nó de apoio do pilar (nó separado pela marca do apoio) e a barra entre os dois tinha comprimento nulo: a grelha
parava em K6-BARRA-CURTA e, antes disso, a carga da laje dividia por zero (cargas._distribuir).

Caso: o base do K.4a (laje 4,00 × 2,50, vigas 20 × 50, pilares 20 × 20 nos cantos) mais a sacada L2 cujo contorno começa
pela cunha (3,50; −0,30) → (0; 0), com o vértice (0; 0) no centro do P1. Oráculo: nenhuma barra de comprimento nulo,
nenhum erro, e a borda da cunha chega ao nó de apoio do P1 em (0; 0)."""
import math

import pytest

from estructo.analitico import cargas, grelha
from estructo.modelo import Criterio
from estructo.modelo import elementos as el

from test_cargas_k4a import _caso, _pilares

SACADA = [(3.5, -0.3), (0.0, 0.0), (0.0, 2.5), (-0.3, 2.5), (-0.3, -0.3)]


@pytest.mark.parametrize("laje_no_pilar", [0.0, 1.0])
@pytest.mark.parametrize("vinculo", ["Conforme critérios", "Articulado independente"])
def test_borda_ligada_usa_o_no_do_pilar_no_vertice(vinculo, laje_no_pilar):
    proj, ed, tipo, _laje = _caso()
    proj.criterios.append(Criterio("grelha_laje_no_pilar_antes_da_viga", laje_no_pilar, "edifício", ed.id))
    _pilares(ed)
    for p in ed.pilares:
        p.vinculo = vinculo
    l2 = el.Laje("L2", contorno=list(SACADA), espessura=0.12)
    tipo.lajes.append(l2)
    snap = grelha.gerar(proj, ed, tipo.id, 1)
    nos = {n.id: n for n in snap.nos}
    assert snap.erros == []
    assert any(d.codigo == "K3-BORDA-LIGADA" for d in snap.diagnosticos)
    assert not {d.codigo for d in snap.diagnosticos} & {"K3-SEM-APOIO", "K6-BARRA-SEM-LIGACAO"}
    comp = lambda b: math.dist((nos[b.no_i].x, nos[b.no_i].y), (nos[b.no_j].x, nos[b.no_j].y))  # noqa: E731
    assert min(comp(b) for b in snap.barras) > 1e-3
    de_l2 = [b for b in snap.barras if b.tipo == "grelha_laje" and b.origem[0].elemento_id == l2.id]
    assert any(abs(nos[n].x) < 1e-9 and abs(nos[n].y) < 1e-9 for b in de_l2 for n in (b.no_i, b.no_j))
    # e a carga da laje se distribui sem divisão por zero
    assert cargas.carregar_grelha(proj, ed, snap, tipo.id, 1) is not None
