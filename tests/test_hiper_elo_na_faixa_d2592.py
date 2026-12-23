"""D-2592 (VI.11b2c4): o elo rígido do pilar que entra na faixa da RPU leva quase todo o P·e da seção, como no TQS.

Lido do TQS (só leitura, «ENGAST» do FOR0003M.GRE do Tipo 1 da EST-OP-PROTENDIDAS-19V, RPU 1 de 6,60 m, y = 0,70 a 7,30, 19
linhas de laje 35 × 20): o RIGID do P6 vai de (8,05; 7,20) a (8,00; 8,00). Na barra de x = 7,70 a 8,05 o momento cai de
0,938 para 0,050 tf·m, e a barra seguinte, de 8,05 a 8,40, começa em 0,995.

Oráculo à mão: inércia da linha 0,35·0,20³/12 = 2,3333e-4 m⁴ e do RIGID 1,00·1,00³/12 = 8,3333e-2 m⁴ (357,14 linhas). A parte de
cada linha é 1/19 sem o RIGID e 1/(19 + 357,14) = 1/376,14 com ele: 0,995 · 19/376,14 = 0,0503 tf·m, o 0,050 lido."""
from __future__ import annotations

from types import SimpleNamespace as NS

import pytest

from estructo.lajes import hiperestatico as hp
from estructo.modelo import protensao_lajes as pl

YS = [round(0.70 + 0.35 * k, 2) for k in range(19)]
XS = (7.70, 8.05, 8.40)


def _momentos(elo, m1=-10.0):
    """{(x da ponta i, y): (Mi, Mj)} das barras de 7,70 a 8,05 e de 8,05 a 8,40 nas 19 linhas, com um elo de `elo[0]` a
    `elo[1]`."""
    nos, barras = {}, []

    def no(x, y):
        return nos.setdefault((x, y), NS(id=f"N{x}_{y}", x=x, y=y, z=0.0)).id
    for y in YS:
        for a, b in zip(XS, XS[1:]):
            barras.append(NS(id=(a, y), tipo="grelha_laje", no_i=no(a, y), no_j=no(b, y), offset_i=None, offset_j=None,
                             secao_id="SL", largura_tributaria=0.35, origem=(NS(elemento_id="LAJE", ocorrencia=0),)))
    if elo:
        barras.append(NS(id="ELO", tipo="elo_rigido", no_i=no(*elo[0]), no_j=no(*elo[1]), offset_i=None, offset_j=None,
                         secao_id="SR", largura_tributaria=None, origem=(NS(elemento_id="P6", ocorrencia=0),)))
    secoes = (NS(id="SL", forma="Retangular", iy=0.35 * 0.2 ** 3 / 12, dimensoes=(("b", 0.35), ("h", 0.20))),
              NS(id="SR", forma="Retangular", iy=1.0 / 12, dimensoes=(("b", 1.0), ("h", 1.0))))
    snap = NS(barras=barras, nos=list(nos.values()), offsets=(), secoes=secoes)
    r = pl.RegiaoProtensaoUniforme(pontos=[(0.0, 4.0), (24.0, 4.0)], largura=6.60, hiperestatico_calculado=True)
    r.hiperestatico = {"s": [0.0, 24.0], "m1": [m1, m1], "por_inercia": True}
    acumulado = {}
    hp._repartir_pela_inercia(snap, [r], "m1", {"LAJE"}, set(), {n.id: n for n in snap.nos}, {}, acumulado)
    assert "ELO" not in acumulado
    return {k: (v[0], v[1]) for k, v in acumulado.items()}


INTEIRA, COM_ELO = -66.0 / 19, -66.0 / (19 + (1 / 12) / (0.35 * 0.2 ** 3 / 12))


def test_a_ponta_com_o_elo_na_secao_perde_o_momento():
    m = _momentos(((8.05, 7.20), (8.00, 8.00)))
    for y in YS:
        assert m[(7.70, y)] == pytest.approx((INTEIRA, COM_ELO), rel=1e-6)       # o elo está logo à esquerda de 8,05
        assert m[(8.05, y)] == pytest.approx((INTEIRA, INTEIRA), rel=1e-9)       # e não à direita
    assert 0.995 * COM_ELO / INTEIRA == pytest.approx(0.050, abs=0.0005)         # o valor lido no TQS


@pytest.mark.parametrize("elo", [
    None,
    ((8.05, 7.35), (8.00, 8.00)),        # inteiro fora da faixa (7,30)
    ((8.05, 7.20), (8.05, 8.00)),        # perpendicular ao cabo: a seção não o corta
])
def test_sem_elo_na_secao_nada_muda(elo):
    m = _momentos(elo)
    assert all(v == pytest.approx((INTEIRA, INTEIRA), rel=1e-9) for v in m.values())
