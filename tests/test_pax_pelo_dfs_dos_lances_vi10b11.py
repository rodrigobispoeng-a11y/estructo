"""VI.10b11 (D-1770): desnível do nível auxiliar (PAX) pelo desnível real dos lances, não pelo nominal espelho × n.

Caso da OBRA-8 (04-TIPO_02), reduzido e com coordenadas inventadas: dois lances `LANCE 28.00 17.00 10` (nominal
10 × 17 = 1,70 m), um do piso de baixo ao patamar (cantos com DFS 306 e 153 cm) e outro do patamar ao piso (DFS 153 e
0); o patamar e a viga dele no PAX 1, sem desnível dado no LDF.

Oráculo (independente do código): o pórtico espacial do TQS da obra (ESPACIAL/FOR0001.POR) tem os pisos tipo a cada
3,06 m (9,49; 12,55; 15,61 ...) e quatro nós de patamar entre cada dois pisos, 1,53 m abaixo do de cima (11,02 =
12,55 − 1,53; 14,08 = 15,61 − 1,53). À mão: 306 − 153 = 153 cm = 1,53 m = DFS do canto do lance no patamar. Com 1,70 m o
patamar ficava 17 cm abaixo das pontas dos lances e as duas pontas no patamar não achavam grelha (a metade de cada lance
ficava fora do modelo).
"""
import pytest

from estructo.analitico import escadas as aesc
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

FATOR = 9.80665

BASE = """GEOMETRIA
 1 0.0, 0.0
 2 600.0, 0.0
 3 600.0, 600.0
 4 0.0, 600.0
  VB1 EIXO 1PA 2PB
  VB2 EIXO 2PB 3PC
  VB3 EIXO 3PC 4PD
  VB4 EIXO 4PD 1PA
  PA 1 NAS
  PB 2 NAS
  PC 3 NAS
  PD 4 NAS
  LB1 GRE AREA 1.0 1 PA 2 PB 3 PC 4 PD ANG 0.000
FIM
DIMENSOES
  VB1 S1 19.0/50.0
  VB2 S1 19.0/50.0
  VB3 S1 19.0/50.0
  VB4 S1 19.0/50.0
  PA R 19.000/40.000 BASE 0.0,0.0
  PB R 19.000/40.000 BASE 0.0,0.0
  PC R 19.000/40.000 BASE 0.0,0.0
  PD R 19.000/40.000 BASE 0.0,0.0
  LB1 12.000
FIM
"""

# lances de 122 cm de largura subindo em y; patamar de y = 350 a 480 com a viga VP1 (PAX 1) no bordo de cima
TIPO = """GEOMETRIA
 1 0.0, 0.0
 2 600.0, 0.0
 3 600.0, 600.0
 4 0.0, 600.0
 10 100.0, 100.0
 11 222.0, 100.0
 12 222.0, 350.0
 13 100.0, 350.0
 20 300.0, 100.0
 21 422.0, 100.0
 22 422.0, 350.0
 23 300.0, 350.0
 30 100.0, 480.0
 31 422.0, 480.0
 40 50.0, 480.0
 41 500.0, 480.0
  VT1 EIXO 1PA 2PB
  VT2 EIXO 2PB 3PC
  VT3 EIXO 3PC 4PD
  VT4 EIXO 4PD 1PA
  VP1 EIXO 40N 41N
  PA 1 MOR
  PB 2 MOR
  PC 3 MOR
  PD 4 MOR
  LE1 'E1' GRE LANCE 28.00 17.00 10 AREA 1.0 -
         INC 122.00 122.00 153.00 306.00 4 0 270.00 10 APO DFS 306.00 11 DFS 306.00 -
         12 LIV DFS 153.00 13 LIV DFS 153.00 ANG 0.000
  LE2 'E2' GRE LANCE 28.00 17.00 10 AREA 1.0 -
         INC 122.00 122.00 0.00 153.00 5 1 90.00 21 APO DFS 0.00 20 LIV DFS 0.00 -
         23 LIV DFS 153.00 22 LIV DFS 153.00 ANG 0.000
  LP1 'PT1' GRE PATAMAR AREA 1.0 13 LIV 22 LIV 31 30 ANG 0.000
FIM
DIMENSOES
  VT1 S1 19.0/50.0
  VT2 S1 19.0/50.0
  VT3 S1 19.0/50.0
  VT4 S1 19.0/50.0
  VP1 S1 19.0/30.0 PAX 1
  PA R 19.000/40.000 BASE 0.0,0.0
  PB R 19.000/40.000 BASE 0.0,0.0
  PC R 19.000/40.000 BASE 0.0,0.0
  PD R 19.000/40.000 BASE 0.0,0.0
  LE1 15.000 PAX -1
  LE2 15.000 PAX -1
  LP1 15.000 PAX 1
FIM
"""


@pytest.fixture(scope="module")
def importado():
    plantas = [PlantaTQS("Tipo", "Tipo", 3.06, 3.06, ler_ldf(TIPO, FATOR)),
               PlantaTQS("Base", "Tipo", 0.0, 3.06, ler_ldf(BASE, FATOR))]
    return edificio_de_ldf("Teste", plantas, 30.0)


def _pav(e, nome):
    return next(p for p in e.pavimentos if p.nome == nome)


def test_pax_pelo_desnivel_dos_lances(importado):
    e, avisos = importado
    tipo = _pav(e, "Tipo")
    assert [(n.numero, n.desnivel) for n in tipo.niveis_auxiliares] == [(1, pytest.approx(1.53))]
    assert any("Tipo: desnível do nível auxiliar 1 (PAX 1) pelo desnível dos lances LE1, LE2 (DFS dos cantos): "
               "1.530 m" in a for a in avisos)
    assert {v.nome: v.nivel_auxiliar for v in tipo.vigas}["VP1"] == 1


def test_pontas_no_patamar_acham_a_grelha(importado):
    """Cota do Tipo 3,06: o topo do E1 e o pé do E2 (DFS 153) ficam em 1,53 = cota do nível auxiliar 1."""
    e, _ = importado
    tipo = _pav(e, "Tipo")
    pontas = {(p.nome, p.ponta): p for p in aesc.pontas(e, pelos_patamares=False) if p.pavimento_id == tipo.id}
    assert pontas[("E1", "topo")].z == pytest.approx(1.53)
    assert pontas[("E1", "topo")].grelha == (tipo.id, 1, 1)
    assert pontas[("E2", "pé")].grelha == (tipo.id, 1, 1)
    assert pontas[("E2", "topo")].grelha == (tipo.id, 1, 0)
