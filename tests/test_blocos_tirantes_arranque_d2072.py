"""D-2072 (OBRA-7, 11/12/2026): tirantes diagonais da base do arranque tracionado (Q.5d3) até as estacas vão à malha
inferior, decompostos em x e y. Antes o detalhe recusava «tirante fora das direções x e y (D-249)» (7 blocos da OBRA-7
depois do D-2070, B5: arranque do P5 no centro de 4 estacas, tirantes de 2,4 a 6,4 cm² até as estacas).

Oráculo à mão: base do arranque A em (0, 0); estacas em (±1, ±1); tirantes (cm²) E1 (−1, −1) 2, E2 (1, −1) 2,
E3 (−1, 1) 1, E4 (1, 1) 1; cada componente = área/√2.
  +x: E2 + E4 = 3/√2 = 2,1213; −x: E1 + E3 = 3/√2 = 2,1213 → As,x = 2,1213
  +y: E3 + E4 = 2/√2 = 1,4142; −y: E1 + E2 = 4/√2 = 2,8284 → As,y = 2,8284
Um tirante alinhado em x da base A até uma base A2 em (0,5; 0) com 0,8 cm² entra só em x (+x: 2,1213 + 0,8 = 2,9213).
O tirante entre estacas E1 e E2 (1,5 cm²) continua faixa ("x", −1)."""
import math
from types import SimpleNamespace as NS

import pytest

from estructo.fundacoes.blocos import armacao as ar


def _trelica():
    nos = [NS(id="A", tipo="arranque", xyz=(0.0, 0.0, 0.1))] + [
        NS(id=f"E{k + 1}", tipo="estaca", xyz=(x, y, 0.1)) for k, (x, y) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)])]
    def tir(i, j, cm2):
        return NS(barra=NS(i=i, j=j, tipo="tirante"), forca=cm2 * 43.48, as_nec=cm2 / 1e4)
    nos.append(NS(id="A2", tipo="arranque", xyz=(0.5, 0.0, 0.1)))
    barras = [tir(0, 1, 2.0), tir(0, 2, 2.0), tir(0, 3, 1.0), tir(4, 0, 1.0), tir(1, 2, 1.5), tir(0, 5, 0.8)]
    return NS(modelo=NS(nos=nos), barras=barras)


def test_componentes_dos_tirantes_do_arranque():
    ax, ay = ar.tirantes_dos_arranques(_trelica())
    assert ax == pytest.approx(3 / math.sqrt(2) + 0.8) and ay == pytest.approx(4 / math.sqrt(2))


def test_diagonais_do_arranque_saem_das_linhas():
    assert ar.linhas_tirantes(_trelica()) == {("x", -1.0): pytest.approx(1.5)}
