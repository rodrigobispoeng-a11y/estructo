"""D-1860 (11/12/2026, VI.10d9g): pilar que nasce num bloco do TQS numa planta elevada («NAS AP<fundação>») tem a base do
pórtico abaixo da planta pelo «DFS» dele, como o TQS.

Oráculo: ESPACIAL/FOR0001.POR do TQS V26 da OBRA-4 (pasta privada), planta 02-01_PAV-LAZER na cota 3,01: os 16 pilares
que nascem nos blocos dela têm o apoio (RESTRICOES, «EERRRE») na cota 3,01 − DFS e uma barra de pilar dele até o nó da
planta. P913 «NAS AP8913», «HFUN 65 DFS 150»: barra 1060 do nó 502 (3,01) ao 413 (1,51); P911 «DFS 50»: apoio 411 em
2,51; P8 «DFS 90» (P8 da LAZER): 435 em 2,11. A HFUN não entra (D-1552). Caso à mão abaixo: planta N1 na cota 3,00 com
o bloco B13 e o P13 «NAS AP8913 … HFUN 65 DFS 150» → base em 3,00 − 1,50 = 1,50; o P14 com «DFS 50» → 2,50; o P15 sem
DFS → 3,00 (como antes).
"""
import pytest

from estructo.analitico import portico
from estructo.modelo import Obra, Projeto
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

FATOR = 9.80665

N0 = """GEOMETRIA
 1 0.0, 0.0
  P1 1 NAS
FIM
DIMENSOES
  P1 R 30.000/30.000 BASE 15.000000,15.000000
FIM
"""

N1 = """GEOMETRIA
 1 0.0, 0.0
 2 400.0, 0.0
 3 800.0, 0.0
 4 1200.0, 0.0
  V1 EIXO 1P1 2P13 3P14 4P15
  P1 1 MOR
  P8913 2 FUNDACAO RP13 SVENTO
  P13 2 NAS AP8913
  P8914 3 FUNDACAO RP14 SVENTO
  P14 3 NAS AP8914
  P8915 4 FUNDACAO RP15 SVENTO
  P15 4 NAS AP8915
FIM
DIMENSOES
  V1 S1 20.0/50.0
  P1 R 30.000/30.000 BASE 15.000000,15.000000
  P8913 R 70.000/70.000 BASE 35.000000,35.000000 DFS 150.000 -
         FUNDACAO 1 1 50.0 25.0 1 70.00 70.00 70.00 1 0 40.00 -
         5.00 0.00 0.00 35.00 1200.00 0.000 1.960 0.343
  P13    R 25.000/50.000 BASE 12.500000,25.000000 HFUN 65.000 -
         DFS 150.000
  P8914 R 70.000/70.000 BASE 35.000000,35.000000 DFS 50.000 -
         FUNDACAO 1 1 50.0 25.0 1 70.00 70.00 70.00 1 0 40.00 -
         5.00 0.00 0.00 35.00 1200.00 0.000 1.960 0.343
  P14    R 25.000/50.000 BASE 12.500000,25.000000 HFUN 65.000 DFS 50.000
  P8915 R 70.000/70.000 BASE 35.000000,35.000000 -
         FUNDACAO 1 1 50.0 25.0 1 70.00 70.00 70.00 1 0 40.00 -
         5.00 0.00 0.00 35.00 1200.00 0.000 1.960 0.343
  P15    R 25.000/50.000 BASE 12.500000,25.000000 HFUN 65.000
FIM
"""

N2 = """GEOMETRIA
 1 0.0, 0.0
 2 400.0, 0.0
 3 800.0, 0.0
 4 1200.0, 0.0
  V2 EIXO 1N 4N
  P13 2 MOR
  P14 3 MOR
  P15 4 MOR
FIM
DIMENSOES
  V2 S1 20.0/50.0
  P13 R 25.000/50.000 BASE 12.500000,25.000000
  P14 R 25.000/50.000 BASE 12.500000,25.000000
  P15 R 25.000/50.000 BASE 12.500000,25.000000
FIM
"""


def _edificio():
    plantas = [PlantaTQS(f"N{k}", "Outro", 3.0 * k, 3.0, ler_ldf(t, FATOR)) for k, t in enumerate((N0, N1, N2))]
    e, _avisos = edificio_de_ldf("T", plantas, 25.0)
    return e


def _base_do_pilar(e, nome):
    s = portico.gerar(Projeto(obra=Obra("T", autores=["x"]), edificios=[e]), e)
    pid = next(p.id for p in e.pilares if p.nome == nome)
    zs = [n.z for b in s.barras if any(o.elemento_id == pid for o in b.origem)
          for n in s.nos if n.id in (b.no_i, b.no_j)]
    return min(zs)


def test_importa_o_dfs_do_pilar_que_nasce_no_bloco():
    e = _edificio()
    p = {q.nome: q for q in e.pilares}
    assert p["P13"].rebaixo_base == pytest.approx(1.50)
    assert p["P14"].rebaixo_base == pytest.approx(0.50)
    assert p["P15"].rebaixo_base == pytest.approx(0.0)
    assert p["P13"].altura_fundacao == pytest.approx(0.65)      # a HFUN continua guardada (desenho, D-276)


def test_base_do_portico_desce_o_dfs_como_o_tqs():
    e = _edificio()
    assert _base_do_pilar(e, "P13") == pytest.approx(3.0 - 1.50)
    assert _base_do_pilar(e, "P14") == pytest.approx(3.0 - 0.50)
    assert _base_do_pilar(e, "P15") == pytest.approx(3.0)


# D-1963 (OBRA-4, ESPACIAL/FOR0001.POR do TQS V26, 00-TOPO-FUND na cota −0,60): os núcleos P8 e P9 «NAS AP8008», bloco
# 0014 com «DFS 130», têm a barra do pilar de −0,60 a −1,90 (barras 102 e 104 do .POR). Caso à mão: o P1 da planta mais
# baixa N0 (cota 0,00) nasce no bloco B1 com «DFS 130» → base em 0,00 − 1,30 = −1,30; o P2 sem DFS fica em 0,00.
M0 = """GEOMETRIA
 1 0.0, 0.0
 2 400.0, 0.0
  V1 EIXO 1P1 2P2
  P8001 1 FUNDACAO RP1 SVENTO
  P1 1 NAS AP8001
  P8002 2 FUNDACAO RP2 SVENTO
  P2 2 NAS AP8002
FIM
DIMENSOES
  V1 S1 20.0/50.0
  P8001 R 70.000/70.000 BASE 35.000000,35.000000 DFS 130.000 -
         FUNDACAO 1 1 50.0 25.0 1 70.00 70.00 70.00 1 0 40.00 -
         5.00 0.00 0.00 35.00 1200.00 0.000 1.960 0.343
  P1     R 25.000/50.000 BASE 12.500000,25.000000 HFUN 230.000 DFS 130.000
  P8002 R 70.000/70.000 BASE 35.000000,35.000000 -
         FUNDACAO 1 1 50.0 25.0 1 70.00 70.00 70.00 1 0 40.00 -
         5.00 0.00 0.00 35.00 1200.00 0.000 1.960 0.343
  P2     R 25.000/50.000 BASE 12.500000,25.000000 HFUN 230.000
FIM
"""

M1 = """GEOMETRIA
 1 0.0, 0.0
 2 400.0, 0.0
  V2 EIXO 1P1 2P2
  P1 1 MOR
  P2 2 MOR
FIM
DIMENSOES
  V2 S1 20.0/50.0
  P1 R 25.000/50.000 BASE 12.500000,25.000000
  P2 R 25.000/50.000 BASE 12.500000,25.000000
FIM
"""


def test_d1963_planta_mais_baixa_tambem_desce_o_dfs():
    plantas = [PlantaTQS(f"M{k}", "Outro", 3.0 * k, 3.0, ler_ldf(t, FATOR)) for k, t in enumerate((M0, M1))]
    e, _avisos = edificio_de_ldf("T", plantas, 25.0)
    p = {q.nome: q for q in e.pilares}
    assert p["P1"].rebaixo_base == pytest.approx(1.30)
    assert p["P2"].rebaixo_base == pytest.approx(0.0)
    assert _base_do_pilar(e, "P1") == pytest.approx(0.0 - 1.30)
    assert _base_do_pilar(e, "P2") == pytest.approx(0.0)


def test_d2946_pilar_sem_elemento_de_fundacao_tambem_desce_o_dfs():
    """OBRA-10 limpa, ESPACIAL/FOR0001.POR: o P21 «NAS» sem AP, com «DFS 70» na planta mais baixa (0,00), tem o apoio no
    nó 18, cota −0,7000. Caso à mão: o P1 da M0 sem a fundação e com «DFS 70» → base em 0,00 − 0,70 = −0,70."""
    m0 = M0.replace("  P8001 1 FUNDACAO RP1 SVENTO\n", "").replace("  P1 1 NAS AP8001\n", "  P1 1 NAS\n")
    a, b = m0.index("  P8001 R"), m0.index("  P1     R")
    m0 = (m0[:a] + m0[b:]).replace("HFUN 230.000 DFS 130.000", "DFS 70.000")
    plantas = [PlantaTQS(f"M{k}", "Outro", 3.0 * k, 3.0, ler_ldf(t, FATOR)) for k, t in enumerate((m0, M1))]
    e, _avisos = edificio_de_ldf("T", plantas, 25.0)
    assert {q.nome: q.rebaixo_base for q in e.pilares} == {"P1": pytest.approx(0.70), "P2": pytest.approx(0.0)}
    assert _base_do_pilar(e, "P1") == pytest.approx(0.0 - 0.70)
