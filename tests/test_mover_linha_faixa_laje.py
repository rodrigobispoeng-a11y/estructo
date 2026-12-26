"""Pedido do Eng. Rodrigo (23/11/2026 19h32, editor da laje): «adicione a opção de mover a própria linha da faixa das
lajes (para tirar de sobreposição de textos por exemplo)». Grip no meio da linha da faixa (índice n + 3): a faixa
anda inteira, paralela, ao longo do trecho reto do ferro; o ferro e o comprimento da faixa ficam; não sai do trecho.

Oráculo à mão: ferro reto de (0; 0) a (5; 0), faixa vertical de (1; −2) a (1; 3). O grip do meio da faixa, (1; 0,5),
arrastado para (3; 2,0) leva a faixa para x = 3 (só a componente ao longo do ferro): (3; −2)–(3; 3). Arrastado para
(9; 0) para em x = 5, a ponta do trecho reto."""
from __future__ import annotations

import math

import pytest

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho.ferro_desenho import Ferro


def _doc():
    f = Ferro(pontos=[(0.0, 0.0), (5.0, 0.0)], bitola=8.0, marca=1, faixa=[(1.0, -2.0), (1.0, 3.0), 0.12, 42])
    return dd.DocumentoDesenho(objetos=[dd.ObjetoDesenho(1, ferro=f, id="F")])


def test_grip_do_meio_da_faixa_a_leva_ao_longo_do_ferro():
    doc = _doc()
    f = doc.objetos[0].ferro
    grips = fdz.pontos_do_grip(f)
    n = len(f.pontos)
    assert grips[n + 3] == pytest.approx((1.0, 0.5))
    dif = cd.mover_vertice(doc, "F", n + 3, (3.0, 2.0), alinhado=True)
    cd.aplicar(doc, dif)
    f = doc.objetos[0].ferro
    assert [*f.faixa[0], *f.faixa[1]] == pytest.approx([3.0, -2.0, 3.0, 3.0])
    assert f.faixa[2:] == [0.12, 42]
    assert f.pontos == [(0.0, 0.0), (5.0, 0.0)]
    cd.aplicar(doc, cd.mover_vertice(doc, "F", n + 3, (9.0, 0.0), alinhado=True))
    assert [*doc.objetos[0].ferro.faixa[0], *doc.objetos[0].ferro.faixa[1]] == pytest.approx([5.0, -2.0, 5.0, 3.0])


def test_na_laje_gerada_a_faixa_anda_e_o_resto_fica():
    import copy

    from test_fatia_laje_continuidade import caso_duas

    from estructo.aplicacoes import laje_desenho as ld
    proj, ed, _ter = caso_duas(hv=0.60, peso_vigas=True, carga=2.0)
    docs, _ = ld.documentos(proj, ed)
    doc = copy.deepcopy(next(d for d in docs if (d.aplicacao or {}).get("tipo") == "laje"))
    o = next(x for x in doc.objetos if x.ferro is not None and fdz.desliza_na_faixa(x.ferro))
    n = len(o.ferro.pontos)
    m = fdz.pontos_do_grip(o.ferro)[n + 3]
    pts = o.ferro.pontos
    k = max(range(n - 1), key=lambda i: math.dist(pts[i], pts[i + 1]))          # o trecho reto da barra
    a, b = pts[k], pts[k + 1]
    lc = math.dist(a, b)
    w = ((b[0] - a[0]) / lc, (b[1] - a[1]) / lc)
    alvo = (m[0] + 0.3 * w[0], m[1] + 0.3 * w[1])
    outros = copy.deepcopy([x for x in doc.objetos if x.id != o.id])
    dif = cd.mover_vertice(doc, o.id, n + 3, alvo, alinhado=True)
    assert [e.id for e in dif.alterados] == [o.id]                           # vigas, textos e outros ferros ficam
    cd.aplicar(doc, dif)
    novo = next(x for x in doc.objetos if x.id == o.id).ferro
    assert fdz.pontos_do_grip(novo)[n + 3] == pytest.approx(alvo)
    assert novo.pontos == o.ferro.pontos
    assert [x for x in doc.objetos if x.id != o.id] == outros
