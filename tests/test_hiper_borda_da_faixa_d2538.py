"""D-2538 (VI.11b2c3): a linha de laje na borda da faixa da RPU leva a parte inteira do P·e, como o TQS.

Lido do TQS (só leitura, «ENGAST» do caso «Hiperestático de protensão» das grelhas FOR0003M.GRE):
- EST-OP-PROTENDIDAS-19V, RPUs de 6,60 m com malha de 0,35 m: as 19 linhas de y = 0,70 (na borda exata da faixa,
  0,70 a 7,30) a 7,00 têm o mesmo momento; RPUs de 1,40 m (7,30 a 8,70): as 4 linhas de 7,35 a 8,40, iguais.
- EST-LAJE-PROT, RPU 4 (y = 23,70 a 31,35): as 22 linhas de 23,80 a 31,15 iguais, embora a faixa tributária da
  primeira (23,625 a 23,975) passe 7,5 cm da borda.

Oráculo à mão: P·e da RPU = m1 × largura, dividido pelo número de linhas com o eixo na faixa.
"""
from __future__ import annotations

from types import SimpleNamespace as NS

import pytest

from estructo.lajes import hiperestatico as hp
from estructo.modelo import protensao_lajes as pl


def _linhas(ys):
    """Uma barra de laje 35 × 20 de x = 1 a 2 m em cada y."""
    nos, barras = {}, []
    for y in ys:
        for x in (1.0, 2.0):
            nos[f"N{x}_{y}"] = NS(id=f"N{x}_{y}", x=x, y=y, z=0.0)
        barras.append(NS(id=y, tipo="grelha_laje", no_i=f"N1.0_{y}", no_j=f"N2.0_{y}", offset_i=None, offset_j=None,
                         secao_id="SL", largura_tributaria=0.35, origem=(NS(elemento_id="LAJE", ocorrencia=0),)))
    secao = NS(id="SL", forma="Retangular", iy=0.35 * 0.2 ** 3 / 12.0, dimensoes=(("b", 0.35), ("h", 0.20)))
    return NS(barras=barras, nos=list(nos.values()), offsets=(), secoes=(secao,)), nos


def _momentos(eixo_y, largura, ys):
    r = pl.RegiaoProtensaoUniforme(pontos=[(0.0, eixo_y), (24.0, eixo_y)], largura=largura, hiperestatico_calculado=True)
    r.hiperestatico = {"s": [0.0, 24.0], "m1": [-10.0, -10.0], "por_inercia": True}
    snap, nos = _linhas(ys)
    acumulado = {}
    hp._repartir_pela_inercia(snap, [r], "m1", {"LAJE"}, set(), nos, {}, acumulado)
    return {y: v[0] for y, v in acumulado.items()}


@pytest.mark.parametrize("eixo, largura, primeira, n", [
    (4.0, 6.60, 0.70, 19),        # 19V: a 1ª linha na borda exata; −10·6,60/19 = −3,4737 kN·m por linha
    (8.0, 1.40, 7.35, 4),         # 19V: a 1ª linha a 5 cm da borda; −10·1,40/4 = −3,50
    (27.525, 7.65, 23.80, 22),    # EST-LAJE-PROT, RPU 4: a 10 cm da borda; −10·7,65/22 = −3,4773
])
def test_todas_as_linhas_da_faixa_com_a_mesma_parte(eixo, largura, primeira, n):
    ys = [round(primeira + 0.35 * k, 3) for k in range(-3, n + 3)]          # três linhas a mais de cada lado
    m = _momentos(eixo, largura, ys)
    assert sorted(m) == ys[3:3 + n]                                         # nada fora da faixa
    assert all(v == pytest.approx(-10.0 * largura / n, rel=1e-9) for v in m.values())
    assert sum(m.values()) == pytest.approx(-10.0 * largura, rel=1e-9)      # o P·e inteiro
