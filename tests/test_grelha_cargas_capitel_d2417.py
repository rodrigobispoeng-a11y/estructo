"""D-2417 (21/12/2026, FOR0003M.GRE do TQS V26 do modelo de geometria VI.11c, Piso 1, nervurada Atex 610 h = 0,30 com
capitéis de 1,80 m do P6 e do P7; dados só no material privado).

No .GRE as cargas da nervurada com capitéis também são fixas por seção (como sem capitéis, D-2355 e D-2358):
- nervura (seção 7, T): 0,126 tf/m de PP e p·e/2 nos outros casos (0,030 e 0,046 tf/m com p = 0,10 e 0,15 tf/m²);
- barra do maciço do capitel: a metade da largura das barras internas da direção dela, também nas de borda. Capitel do
  P6, linhas y = c (barras em x): internas b = 0,417 (seção 9), de borda 0,2085 (seção 8); todas com 0,156 tf/m de PP
  (= 2,5 · 0,30 · 0,2085), 0,021 de permanente (0,10 · 0,2085) e 0,031 de variável (0,15 · 0,2085). Linhas x = c
  (barras em y): internas 0,3657 (seção 13), de borda 0,1828 (seção 12), 0,137 de PP (2,5 · 0,30 · 0,1828) e 0,018
  de permanente;
- soma de PP das barras de laje do .GRE: 93,95 tf (o Estructo, pela área tributária, dava 91,92; ΣFZ do PP da obra
  inteira 4556,9 × 4574,8 kN do TQS, fora da tolerância de ±4,6 kN; com a regra, 93,28 tf, −0,7 %).
As faixas de borda e as células sem fôrma ficam com o resto, uniforme, como na D-2358; no .GRE elas não são
uniformes (faixa 0,106, célula de 0,13 a 0,225 tf/m de PP), regra não achada (aberta na D-2417).

Caso: o Piso 1 do modelo de geometria montado pelo Estructo (`tools/obra_padrao_geo_tqs.py`), sem o TQS.
"""
import math
from collections import defaultdict

import pytest

from estructo import criterios as cr
from estructo.modelo import Criterio
from tools.obra_padrao_geo_tqs import projeto_geometria

TF = 9.80665            # kN por tf (o .GRE grava tf/m com 3 casas)


def _cargas(valor):
    from estructo.vigas import processamento as vp
    proj = projeto_geometria()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    # o TQS da geometria usa γ = 2,5 tf/m³ (o critério que a importação da pasta lê, `criterios_do_tqs`)
    proj.criterios.append(Criterio("peso_especifico_concreto_armado", 2.5 * TF, "edifício", ed.id))
    if valor is not None:
        proj.criterios.append(Criterio("grelha_cargas_nervurada_capitel_tqs", valor, "edifício", ed.id))
    snap = vp.grelha_carregada(proj, ed, pav.id)
    nos = {n.id: n for n in snap.nos}
    barras = {b.id: b for b in snap.barras}
    soma = defaultdict(float)
    for c in snap.cargas:
        soma[(c.caso, c.barra_id)] += -c.q[2] / TF
    saida = defaultdict(dict)
    total = defaultdict(float)
    for (caso, bid), q in soma.items():
        b = barras[bid]
        if b.tipo != "grelha_laje":
            continue
        a, d = nos[b.no_i], nos[b.no_j]
        saida[caso][((round(a.x, 3), round(a.y, 3)), (round(d.x, 3), round(d.y, 3)))] = q
        total[caso] += q * math.dist((a.x, a.y), (d.x, d.y))
    return saida, total


@pytest.fixture(scope="module")
def cargas():
    return {v: _cargas(v) for v in (False, None)}


def _na_barra(tabela, pa, pb):
    """A carga da barra de pontas pa e pb (em qualquer ordem), em tf/m."""
    for (a, b), q in tabela.items():
        if {a, b} == {pa, pb}:
            return q
    raise KeyError((pa, pb))


def test_criterio_no_catalogo_ligado_por_padrao():
    d = cr.POR_CHAVE["grelha_cargas_nervurada_capitel_tqs"]
    assert d.padrao is True


# (barra do .GRE, pontas, PP, permanente, variável) em tf/m
CAPITEL = [
    ("326 borda, seção 8", (5.648, 5.391), (5.952, 5.391), 0.156, 0.021, 0.031),
    ("330 borda, seção 8, até a face da caixa", (6.867, 5.391), (6.947, 5.391), 0.156, 0.021, 0.031),
    ("interna, seção 9", (6.257, 5.695), (6.562, 5.695), 0.156, 0.021, 0.031),
    ("969 borda, seção 12", (5.343, 5.695), (5.343, 6.0), 0.137, 0.018, 0.027),
    ("interna, seção 13", (5.648, 5.695), (5.648, 6.0), 0.137, 0.018, 0.027),
]


@pytest.mark.parametrize("nome, pa, pb, pp, perm, var", CAPITEL, ids=[c[0] for c in CAPITEL])
def test_barra_do_capitel_com_a_metade_da_largura_interna(cargas, nome, pa, pb, pp, perm, var):
    tabela, _t = cargas[None]
    for caso, tqs in (("PP", pp), ("Permanente", perm), ("Variável", var)):
        assert _na_barra(tabela[caso], pa, pb) == pytest.approx(tqs, abs=0.0015), (nome, caso)


def test_sem_o_criterio_a_borda_do_capitel_leva_menos(cargas):
    tabela, _t = cargas[False]
    assert _na_barra(tabela["PP"], (5.648, 5.391), (5.952, 5.391)) < 0.156 - 0.02


def test_nervura_com_meio_intereixo_tambem_com_capitel(cargas):
    tabela, _t = cargas[None]
    # nervura x = 7,476 ao lado do capitel do P6 (seção 7 do .GRE: 0,126 / 0,030 / 0,046)
    for caso, tqs in (("PP", 0.126), ("Permanente", 0.030), ("Variável", 0.046)):
        assert _na_barra(tabela[caso], (7.476, 5.391), (7.476, 5.695)) == pytest.approx(tqs, abs=0.0015), caso


def test_pp_total_das_barras_de_laje_como_o_gre(cargas):
    _tab, total = cargas[None]
    # 93,28 tf (−0,7 %): o resto vem do somatório × 1,01 (D-2355); a diferença que sobra fica para a D-2417 (aberta)
    assert total["PP"] == pytest.approx(93.95, rel=0.01)
    _tab0, total0 = cargas[False]
    assert abs(total0["PP"] - 93.95) > abs(total["PP"] - 93.95)
