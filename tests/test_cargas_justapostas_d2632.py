"""D-2632 (23/12/2026): cargas da laje treliçada com vigotas justapostas na grelha, como o FOR0003M.GRE do TQS V26.8 do
EST-OP-LAJES-JUS2 (Piso 1, G 0,20 e Q 0,30 tf/m²): toda barra leva a mesma carga por largura da seção (a mesa da T, a largura
do retângulo) e a laje fecha 1,01 · p · área entre as faces das vigas (4,85 × 4,85 m; D-2355)."""
import collections

import pytest

from estructo.vigas import processamento as pr
from tools.obra_padrao_lajes_tqs import projeto_lajes

TF = 9.80665
# laje: {(alma, mesa) em cm: Q em tf/m lido no .GRE do TQS}
LIDO = {"L1": {(9.0, 42.0): 0.142, (13.0, 13.0): 0.044}, "L2": {(9.0, 42.0): 0.132, (11.67, 22.67): 0.071}}


@pytest.fixture(scope="module")
def grelha():
    proj = projeto_lajes(justapostas=True)
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    return pav, pr.resolver_grelha(proj, ed, pav.id).snapshot


def _barras(pav, snap, nome):
    """[(alma, largura de carga, comprimento, {caso: tf/m})] das barras da laje."""
    laje = next(x for x in pav.lajes if x.nome == nome)
    xy = {n.id: (n.x, n.y) for n in snap.nos}
    secoes = {s.id: dict(s.dimensoes) for s in snap.secoes}
    q = collections.defaultdict(lambda: collections.defaultdict(float))
    for c in snap.cargas:
        q[c.barra_id][c.caso] -= c.q[2] / TF
    saida = []
    for b in snap.barras:
        if b.tipo == "grelha_laje" and b.origem[0].elemento_id == laje.id:
            d = secoes[b.secao_id]
            largura = d.get("mesa", d.get("largura", d.get("b")))
            (xa, ya), (xb, yb) = xy[b.no_i], xy[b.no_j]
            saida.append((d.get("bw", d.get("bw_inferior", d.get("b"))), largura, abs(xa - xb) + abs(ya - yb), q[b.id]))
    return saida


@pytest.mark.parametrize("nome", ["L1", "L2", "L3", "L4", "L5", "L6"])
def test_total_da_laje_e_fator_unico(grelha, nome):
    barras = _barras(*grelha, nome)
    assert sum(c * q["Variável"] for _a, _l, c, q in barras) == pytest.approx(1.01 * 0.30 * 4.85 * 4.85, rel=5e-3)
    assert sum(c * q["Permanente"] for _a, _l, c, q in barras) == pytest.approx(1.01 * 0.20 * 4.85 * 4.85, rel=5e-3)
    if nome != "L5":                                                    # a L5 não tem justapostas: D-2412
        por_largura = [q["Variável"] / larg for _a, larg, c, q in barras if c > 0.02]
        assert max(por_largura) == pytest.approx(min(por_largura), rel=1e-6)


@pytest.mark.parametrize("nome", sorted(LIDO))
def test_carga_das_vigotas_igual_a_do_tqs(grelha, nome):
    vistas = set()
    for alma, larg, _c, q in _barras(*grelha, nome):
        chave = (round(100 * alma, 2), round(100 * larg, 2))
        if chave in LIDO[nome]:
            vistas.add(chave)
            assert q["Variável"] == pytest.approx(LIDO[nome][chave], abs=1e-3)
    assert vistas == set(LIDO[nome])


def test_pp_da_t_e_do_retangulo(grelha):
    """PP do .GRE em tf/m: T de 11,67 com 0,041 e vigota corrente com 0,076 (0,54 = 22,67/42, com o bloco incluído); retângulo de
    13 × 16 com 0,055 e corrente com 0,074. À mão: 0,13 · 0,16 contra 0,42 · 0,04 + 0,09 · 0,12 m² de concreto = 0,754."""
    def media(nome, alma):
        v = [q["PP"] for a, _l, _c, q in _barras(*grelha, nome) if round(100 * a, 2) == alma]
        return sum(v) / len(v)
    assert media("L2", 11.67) / media("L2", 9.0) == pytest.approx(22.667 / 42.0, rel=1e-3)
    assert 0.0405 / 0.0765 < 22.667 / 42.0 < 0.0415 / 0.0755
    assert media("L1", 13.0) / media("L1", 9.0) == pytest.approx(0.13 * 0.16 / (0.42 * 0.04 + 0.09 * 0.12), rel=1e-3)
    assert 0.0545 / 0.0745 < 0.7536 < 0.0555 / 0.0735
