"""VI.11r (D-2312, 15/12/2026): os 13 pontos de leitura do cortante vão de eixo EFETIVO a eixo efetivo dos apoios, como
as pontas da VGESFS do TQS V26 (obra-padrão, Piso 2, V3, h = 0,50: no P6 de 2,0 m o «DEPEV» é 0,85 e o vão 1 tem
3,975 m, do eixo efetivo do P1 (face 0,325 − 0,15 = 0,175) ao do P6 (face 4,00 + 0,15 = 4,15); P1 de 0,40, depev
0,05). Eixo efetivo: a = mín(t/2; 0,3·h) da face (NBR 6118 14.6.2.4). Sem ele, o ponto no eixo do P6 caía 1,0 m dentro
do pilar e lia o cortante da face (Vsd 64,65 kN contra 54,52 no TQS).

Caso (oráculo à mão, kN e m): viga 20 × 50 biapoiada, P1 de −1,00 a 1,00 (t = 2,0, eixo 0) e P2 de 5,90 a 6,10, ELU
digitado. Eixo efetivo do P1: 1,00 − mín(1,0; 0,15) = 0,85; do P2: 5,90 + mín(0,10; 0,15) = 6,00.
V(x) = 40·(3 − x) até x = 3, depois 0.
- De eixo a eixo (D-2306): ponto 0 em x = 0 → |V| = 120.
- De eixo efetivo a eixo efetivo: ponto 0 em 0,85 → 40·2,15 = 86 (o maior; do ponto 0 em diante |V| só cai)."""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

PASSO = 0.05                         # amostras em 0,85 e 6,00 (os eixos efetivos)


def _entrada():
    apoios = (ApoioViga("P1", PILAR, -1.0, 1.0), ApoioViga("P2", PILAR, 5.9, 6.1))
    return VigaEntrada("V1", "V1", 0.20, 0.50, 6.0, apoios, (VaoViga(1, 1.0, 5.9, apoios[0], apoios[1]),))


def _esforco():
    xs = [i * PASSO for i in range(int(round(6.0 / PASSO)) + 1)]
    v = [40.0 * (3.0 - x) if x <= 3.0 else 0.0 for x in xs]
    return EsforcoViga("V1", DIGITADO, (DiagramaViga("ELU1", ELU, tuple(xs), tuple(0.0 for _ in xs), tuple(v)),))


def _vsd(efetivo):
    par = replace(dm.ParametrosViga(fck=25.0), cortante_pontos_leitura=13, cortante_vao_efetivo=efetivo)
    return dm.dimensionar_viga(_entrada(), _esforco(), par).cortante[0].vsd


def test_de_eixo_a_eixo():
    assert _vsd(False) == pytest.approx(120.0, abs=1e-3)


def test_de_eixo_efetivo_a_eixo_efetivo():
    assert _vsd(True) == pytest.approx(40.0 * (3.0 - 0.85), abs=1e-3)        # 86 kN
