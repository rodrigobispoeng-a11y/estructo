"""D-2997 (VI.11h5): pilar que nenhuma linha da nervurada cruza, e a faixa larga dentro do capitel.

Oráculo: FOR0005M.GRE do TQS V26 da OBRA-8 (só no material privado), L201 do Tipo 1. O P938 fica dentro de uma célula: o nó do
centroide leva a mola do pilar e sai para os quatro nós da célula por quatro barras rígidas; a laje não ganha linha pelo pilar.

Caso à mão: L1 da sonda da D-2995 (intereixo 0,6095 m) sem a cubeta (6; 6). As nervuras em volta dela passam a meio intereixo
(0,30475 m) do centro e a célula maciça tem ainda a linha do centro nas duas direções. O pilar de 10 × 10 cm fica a 15 cm do
centro em x e em y (de 10 a 20 cm): não toca nenhuma, e os nós em volta dele são (xs ou xs + 0,30475; ys ou ys − 0,30475)."""
import pytest

from estructo.modelo import Criterio
from estructo.modelo.elementos import Pilar, sincronizar_lances
from tools.sonda_nervurada_recortada_tqs import projeto

MEIO = 0.6095 / 2


def _grelha(ligada=True):
    from estructo.vigas import processamento as vp
    proj = projeto()
    ed = proj.edificios[0]
    pav = ed.pavimentos[1]
    pav.lajes, pav.vigas, ed.pilares = pav.lajes[:1], pav.vigas[:4], ed.pilares[:4]
    n = pav.lajes[0].nervura
    xs, ys = (sorted({round(v.centro[k], 6) for v in n.vazios}) for k in (0, 1))
    cx, cy = xs[5], ys[5]
    n.vazios = [v for v in n.vazios if abs(v.centro[0] - cx) > 0.1 or abs(v.centro[1] - cy) > 0.1]
    p = Pilar("P9", x=cx + 0.15, y=cy - 0.15, nasce_pavimento_id=ed.pavimentos[0].id, morre_pavimento_id=pav.id)
    p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
    sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b = lc.h = 0.10
    ed.pilares.append(p)
    if not ligada:
        proj.criterios.append(Criterio("grelha_nervurada_linha_pilar_tqs", False, "edifício", ed.id))
    snap = vp.grelha_carregada(proj, ed, pav.id)
    return snap, {k.id: k for k in snap.nos}, p, (cx, cy)


def test_quatro_barras_rigidas_aos_nos_da_celula():
    snap, nos, p, (cx, cy) = _grelha()
    assert snap.erros == []
    (v,) = [v for v in snap.vinculos if v.origem[0].elemento_id == p.id]
    centro = nos[v.no]
    assert (centro.x, centro.y) == pytest.approx((cx + 0.15, cy - 0.15), abs=1e-3)
    ligadas = [b for b in snap.barras if v.no in (b.no_i, b.no_j)]
    assert {b.tipo for b in ligadas} == {"elo_rigido"}
    pontas = sorted((round(q.x, 3), round(q.y, 3)) for b in ligadas for q in [nos[b.no_j if b.no_i == v.no else b.no_i]])
    esperado = sorted((cx + i * MEIO, cy - j * MEIO) for i in (0, 1) for j in (0, 1))
    assert len(pontas) == 4
    for q, e in zip(pontas, esperado):
        assert q == pytest.approx(e, abs=2e-3)
    assert not [b for b in snap.barras if b.tipo == "grelha_laje" and nos[b.no_i].x == nos[b.no_j].x == centro.x]


def test_sem_o_criterio_o_pilar_ganha_linhas_proprias():
    snap, nos, p, (cx, _cy) = _grelha(False)
    assert [b for b in snap.barras if b.tipo == "grelha_laje" and abs(nos[b.no_i].x - nos[b.no_j].x) < 1e-6
            and abs(nos[b.no_i].x - cx - 0.15) < 2e-3]
