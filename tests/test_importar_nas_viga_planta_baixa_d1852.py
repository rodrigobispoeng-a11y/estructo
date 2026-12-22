"""VI.10b3g (D-1852, OBRA-8 00-TOPO-FUND): pilar «NAS» sem AP na planta mais baixa, recebido por uma viga («RP»).

Oráculo (FOR0001.POR do TQS da OBRA-8, rodada de 11/11/2026, números só na pasta privada): os pilares P955–P959 da torre
da escada estão no LDF da 00-TOPO-FUND como «P957 'PE57' 35 NAS», sem AP, e o baldrame V23 lista «35RP957» (recebe o
pilar). No .POR a base deles (z = −0,60) é nó SEM restrição, ligado ao nó do baldrame por barra rígida (tipo 2); só o
P960, «NAS AP8960» sobre o bloco, tem apoio. Nos casos «- VTN» o baldrame recalca (P957 1,1 mm × 0,4 no principal) e o
P957 sai tracionado (−9 kN de PP), o que dá o momento da V327 sobre ele. A importação deixava os cinco «Vinculado no solo».

Caso (geometria à mão, LDF em cm): planta N0 (cota 0) com quatro pilares 20 × 20 nos cantos (0; 0), (500; 0),
(500; 400), (0; 400) e vigas no contorno; a V1 (y = 0) recebe o P5 (250; 0) com «RP5», o P6 (250; 400) é só «NAS» com a
V3 passando sem RP. Esperado: P5 nasce na viga; P6 e os cantos (apoios das vigas, sem RP) continuam no solo; um «RP» sem
viga embaixo do centro volta ao solo com aviso.
"""
from estructo.modelo import elementos as el
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

FATOR = 9.80665
NOS = """ 1 0.0, 0.0
 2 500.0, 0.0
 3 500.0, 400.0
 4 0.0, 400.0
 5 250.0, 0.0
 6 250.0, 400.0
 7 250.0, 200.0
"""
QUADRADO = "R 20.000/20.000 BASE 10.000000,10.000000\n"


def _edificio(no_p5: int = 5):
    vigas = "  V1 EIXO 1PA 5RP5 2PB\n  V2 EIXO 2PB 3PC\n  V3 EIXO 4PD 3PC\n  V4 EIXO 1PA 4PD\n"
    dims = "  V1 S1 20.0/50.0\n  V2 S1 20.0/50.0\n  V3 S1 20.0/50.0\n  V4 S1 20.0/50.0\n" + "".join(
        f"  P{n} {QUADRADO}" for n in ("A", "B", "C", "D", "5", "6"))
    base = ("GEOMETRIA\n" + NOS + vigas + "  PA 1 NAS\n  PB 2 NAS\n  PC 3 NAS\n  PD 4 NAS\n"
            f"  P5 {no_p5} NAS\n  P6 6 NAS\nFIM\nDIMENSOES\n" + dims + "FIM\n")
    topo = ("GEOMETRIA\n" + NOS + vigas.replace("5RP5 ", "5P5 ") +
            f"  PA 1 MOR\n  PB 2 MOR\n  PC 3 MOR\n  PD 4 MOR\n  P5 {no_p5} MOR\n  P6 6 MOR\nFIM\nDIMENSOES\n" + dims +
            "FIM\n")
    plantas = [PlantaTQS("N0", "Fundação", 0.0, 3.0, ler_ldf(base, FATOR, tolerante=True)),
               PlantaTQS("N1", "Outro", 3.0, 3.0, ler_ldf(topo, FATOR, tolerante=True))]
    e, avisos = edificio_de_ldf("D1852", plantas, 25.0)
    return {p.nome: p for p in e.pilares}, avisos


def test_rp_na_planta_mais_baixa_nasce_na_viga():
    pil, _ = _edificio()
    assert pil["P5"].nasce_em == el.APOIOS_PILAR[1]


def test_sem_rp_continua_no_solo():
    pil, _ = _edificio()
    assert pil["P6"].nasce_em == el.APOIOS_PILAR[0]
    assert all(pil[n].nasce_em == el.APOIOS_PILAR[0] for n in ("PA", "PB", "PC", "PD"))


def test_rp_sem_viga_sob_o_centro_volta_ao_solo_com_aviso():
    pil, avisos = _edificio(no_p5=7)          # P5 no meio do vão (250; 200), longe das vigas
    assert pil["P5"].nasce_em == el.APOIOS_PILAR[0]
    assert any("P5" in a and "RP" in a for a in avisos)
