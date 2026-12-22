"""D-2416 (21/12/2026, FOR0003M.GRE do TQS V25 do modelo de geometria VI.11c, Piso 1, capitéis de 1,80 do P6 e do P7;
dados só no material privado).

Laje nervurada Atex 610 (intereixo 0,6095, bw médio 0,1605, célula 0,449), capitel do P6 de 5,10 a 6,90 nas duas
direções. Nervuras em x = 5,0382 + 0,6095k e y = 5,0857 + 0,6095k; centros das células em x = 5,343 + 0,6095k e
y = 5,3905 + 0,6095k. A caixa do capitel (K.3d5n, D-1082) vai de x 5,1185 a 6,947 e de y 5,166 a 6,834. No .GRE:
- a face do capitel (5,10) corta a nervura de antes da caixa (x 4,958–5,118 e y 5,006–5,166): a fileira de células
  de entrada (coluna x = 5,343 e linha y = 5,3905) não é capitel nas linhas dos centros que a atravessam: x = 5,343,
  5,9525 e 6,562 são a seção 6 (retângulo 0,449 × 0,30 da célula sem fôrma, D-1941) de y = 5,0857 a 5,615 (face da
  primeira nervura da caixa, 5,6952 − 0,0802) e capitel depois; y = 5,3905, 6,0 e 6,6095 idem de x = 5,0382 a 5,5675;
- nós nas faces da caixa: a nervura x = 5,6478 tem a T de 5,0857 a 5,166 e o capitel (seção 13, b = 0,3657) de 5,166
  a 6,834, e a T de novo até 6,9142; a y = 5,6952 tem a T de 5,0382 a 5,1185;
- a linha do centro que acaba numa célula do capitel (a fôrma vem logo depois) para na face da caixa: x = 5,343 vai
  até y = 6,834, não até a nervura 6,9142.
No CT-D4 (TQS V26, K.3d5n) a face do capitel corta a própria célula de entrada, e ela é capitel (fica como antes), e a
face da caixa a 4,75 cm da nervura 3,80 não dá nó (distância mínima de 5 cm).

Caso: o Piso 1 do modelo de geometria montado pelo Estructo (`tools/obra_padrao_geo_tqs.py`), sem o TQS.
"""
from collections import defaultdict

import pytest

from estructo import criterios as cr
from estructo.modelo import Criterio
from tests.test_grelha_pavimento import _de_tipo, _gerar, _pontos
from tools.obra_padrao_geo_tqs import projeto_geometria


def _linhas(valor):
    proj = projeto_geometria()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    if valor is not None:
        proj.criterios.append(Criterio("grelha_capitel_celula_de_entrada", valor, "edifício", ed.id))
    s = _gerar(proj, ed, pav)
    assert s.erros == []
    secoes = {x.id: x for x in s.secoes}
    linhas = defaultdict(list)
    for b in _de_tipo(s, "grelha_laje"):
        (xa, ya), (xb, yb) = _pontos(s, b)
        if not (4.9 <= min(xa, xb) and max(xa, xb) <= 7.2 and 4.9 <= min(ya, yb) and max(ya, yb) <= 7.2):
            continue
        sec = secoes[b.secao_id]
        d = dict(sec.dimensoes)
        capitel = dict(b.modificadores).get("grelha", (1, 1, 1, 1))[1] < 0.99
        tipo = "T" if sec.forma == "T_nervura" else ("capitel" if capitel else round(d.get("b", 0.0), 4))
        if abs(xa - xb) < 1e-6:
            linhas[("x", round(xa, 3))].append((round(min(ya, yb), 3), round(max(ya, yb), 3), tipo))
        else:
            linhas[("y", round(ya, 3))].append((round(min(xa, xb), 3), round(max(xa, xb), 3), tipo))
    return {k: sorted(v) for k, v in linhas.items()}


@pytest.fixture(scope="module")
def linhas():
    return {v: _linhas(v) for v in (0.0, None)}


def test_criterio_no_catalogo_ligado_por_padrao():
    d = cr.POR_CHAVE["grelha_capitel_celula_de_entrada"]
    assert d.padrao == 1.0 and (d.minimo, d.maximo) == (0.0, 1.0)


def test_linha_do_centro_na_celula_de_entrada(linhas):
    com = linhas[None]
    for x in (5.343, 5.952, 6.562):
        trechos = com[("x", x)]
        assert [t for t in trechos if t[1] <= 5.615] == [(5.086, 5.391, 0.449), (5.391, 5.615, 0.449)], x
        assert all(t[2] == "capitel" for t in trechos if t[0] >= 5.615 and t[1] <= 6.834), x
    for y in (5.391, 6.0, 6.609):
        trechos = com[("y", y)]
        assert [t for t in trechos if t[1] <= 5.567] == [(5.038, 5.343, 0.449), (5.343, 5.567, 0.449)], y
        assert (6.947, 7.171, 0.449) in trechos, y        # a coluna de células sem fôrma depois da caixa


def test_nos_nas_faces_da_caixa(linhas):
    com = linhas[None]
    assert com[("x", 5.648)][0] == (5.086, 5.166, "T")
    assert com[("x", 5.648)][1] == (5.166, 5.391, "capitel")
    assert com[("x", 5.648)][-2:] == [(6.609, 6.834, "capitel"), (6.834, 6.914, "T")]
    assert com[("y", 5.695)][:2] == [(5.038, 5.119, "T"), (5.119, 5.343, "capitel")]


def test_linha_do_centro_acaba_na_face_da_caixa(linhas):
    assert linhas[None][("x", 5.343)][-1][1] == 6.834
    assert linhas[0.0][("x", 5.343)][-1][1] == 6.914


def test_sem_o_criterio_como_antes(linhas):
    sem = linhas[0.0]
    assert sem[("x", 5.343)][0] == (5.086, 5.391, "capitel")
    assert all(t[0] != 5.166 for t in sem[("x", 5.648)])
