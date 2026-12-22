"""D-2365: bloco em filas do formato 0 com SX ≠ SY no LDF (obra-padrão, B4 do TQS V26).

LDF da obra-padrão (B4 sob o pilar-parede P6 20 × 200): «R 240.000/230.000 … FUNDACAO 1 0 20.0 200.0 1 240.00 230.00
110.00 6 0 30.00 5.00 90.00 170.00 30.00 1200.00 0.000 …»; BLOCO.LST: «DisX = 90.0  DisY = 170.0 | Xbl = 240.0
Ybl = 230.0», DisF 30. Oráculo à mão: 3 × 2 estacas, x = 0, ±0,90 m (SX 90) e y = ±0,85 m (SY 170/2); a face fica a
1,20 − 0,90 = 0,30 m e 1,15 − 0,85 = 0,30 m das estacas de canto (= DisF). Antes o importador punha y = ±0,45 m (o SX
nas duas direções), com a face a 0,70 m em y.
"""
import pytest

from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

DADOS = ("FUNDACAO 1 0 20.0 200.0 1 240.00 230.00 110.00 6 0 30.00 5.00 90.00 170.00 30.00 1200.00 0.000 10.340 "
         "6.072")
BASE = f"""GEOMETRIA
 1 0.0, 0.0
  PA 1 NAS AP8006
  P8006 'B4' 1 FUNDACAO RPA
FIM
DIMENSOES
  PA R 20.000/200.000 BASE 10.000000,100.000000 HFUN 105.000
  P8006 R 240.000/230.000 BASE 120.000000,115.000000 {DADOS}
FIM
"""
TOPO = """GEOMETRIA
 1 0.0, 0.0
  PA 1 MOR
FIM
DIMENSOES
  PA R 20.000/200.000 BASE 10.000000,100.000000
FIM
"""


def test_filas_com_sy_do_ldf():
    plantas = [PlantaTQS("Fundacao", "Fundação", 0.0, 3.0, ler_ldf(BASE, 9.80665)),
               PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(TOPO, 9.80665))]
    e, _avisos = edificio_de_ldf("T", plantas, 30.0)
    (b,) = e.pavimentos[0].blocos
    pts = sorted((round(s.x, 6), round(s.y, 6)) for s in b.estacas)
    assert pts == sorted((x, y) for x in (-0.9, 0.0, 0.9) for y in (-0.85, 0.85))
    xs = [q[0] for q in b.contorno]
    ys = [q[1] for q in b.contorno]
    assert (max(xs) - min(xs), max(ys) - min(ys)) == pytest.approx((2.40, 2.30))
    assert b.folga_borda == pytest.approx(0.30 - 0.15)
