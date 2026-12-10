"""BOT.3 (D-1426, Botanique 01-TOPO-FUND1): pilar «NAS LAJE» na planta mais baixa do edifício.

No LDF do Botanique, P507, P508 e P510 nascem na laje L2 da 01-TOPO-FUND1 («P510 'PE10' 79 NAS LAJE»); no .GRE do TQS
o nó deles é solto (RESTRICOES EEEEEE com as 6 molas de 0,01), a laje não apoia neles. A importação pulava a planta mais
baixa e os deixava «Vinculado no solo»: a grelha os tomava como apoio da laje (G11) sem fórmula de mola (sem lance
abaixo) e o solver recusava a planta.

Caso (geometria à mão, LDF em cm): planta N0 (cota 0) com quatro pilares 20 × 20 nos cantos (0; 0), (500; 0),
(500; 400), (0; 400), vigas no contorno e a laje L1 maciça de 12 cm; P5 20 × 20 no centro (250; 200), «NAS LAJE», dentro
da L1. Planta N1 (3 m) com todos morrendo. Esperado: P5 nasce na laje; o P6 «NAS» sem LAJE, no mesmo lugar numa cópia,
continua vinculado no solo.
"""
from estructo.modelo import elementos as el
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

FATOR = 9.80665
NOS = """ 1 0.0, 0.0
 2 500.0, 0.0
 3 500.0, 400.0
 4 0.0, 400.0
 5 250.0, 200.0
"""
CANTOS = "".join(f"  P{n} R 20.000/20.000 BASE 10.000000,10.000000\n" for n in "ABCD")


def _edificio(situacao: str):
    base = ("GEOMETRIA\n" + NOS + "  V1 EIXO 1PA 2PB\n  V2 EIXO 2PB 3PC\n  V3 EIXO 4PD 3PC\n  V4 EIXO 1PA 4PD\n"
            "  PA 1 NAS\n  PB 2 NAS\n  PC 3 NAS\n  PD 4 NAS\n"
            f"  P5 5 {situacao}\n  L1 GRE AREA 20.0 1 2 3 4 ANG 0.000\nFIM\nDIMENSOES\n"
            "  V1 S1 20.0/50.0\n  V2 S1 20.0/50.0\n  V3 S1 20.0/50.0\n  V4 S1 20.0/50.0\n" + CANTOS +
            "  P5 R 20.000/20.000 BASE 10.000000,10.000000\n  L1 12.000\nFIM\n")
    topo = ("GEOMETRIA\n" + NOS + "  V1 EIXO 1PA 2PB\n  V2 EIXO 2PB 3PC\n  V3 EIXO 4PD 3PC\n  V4 EIXO 1PA 4PD\n"
            "  PA 1 MOR\n  PB 2 MOR\n  PC 3 MOR\n  PD 4 MOR\n  P5 5 MOR\nFIM\nDIMENSOES\n"
            "  V1 S1 20.0/50.0\n  V2 S1 20.0/50.0\n  V3 S1 20.0/50.0\n  V4 S1 20.0/50.0\n" + CANTOS +
            "  P5 R 20.000/20.000 BASE 10.000000,10.000000\nFIM\n")
    plantas = [PlantaTQS("N0", "Fundação", 0.0, 3.0, ler_ldf(base, FATOR, tolerante=True)),
               PlantaTQS("N1", "Outro", 3.0, 3.0, ler_ldf(topo, FATOR, tolerante=True))]
    e, _avisos = edificio_de_ldf("D1426", plantas, 25.0)
    return next(p for p in e.pilares if p.nome == "P5")


def test_nas_laje_na_planta_mais_baixa_nasce_na_laje():
    assert _edificio("NAS LAJE").nasce_em == el.APOIOS_PILAR[2]


def test_nas_sem_laje_continua_no_solo():
    assert _edificio("NAS").nasce_em == el.APOIOS_PILAR[0]
