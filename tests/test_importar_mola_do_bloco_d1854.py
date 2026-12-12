"""VI.10b3g (D-1854, OBRA-8 00-TOPO-FUND): mola vertical do bloco do TQS («ELA TZ k» nas dimensões da FUNDACAO).

Oráculo (OBRA-8, rodada de 11/11/2026; números só na pasta privada): no LDF «P8003 R 390.000/240.000 … EMCONTSOL ELA TZ
331626.000 FUNDACAO …» (tf/m), com o P3 «NAS AP8003» sozinho no bloco. No FOR0001.POR do TQS o nó 3, no centro do P3 na
cota do bloco, tem RESTRICOES «EEERRE» com UZ = 331600 (o mesmo k arredondado), giros X e Y travados e as molas
horizontais dos critérios; o bloco «0012» (P2 e P954) tem um nó só, ligado aos dois pilares por trechos rígidos.

Caso: o B1 do teste T.1c (R 135/60, 2 estacas) com «ELA TZ 221084.000» e o PA sozinho nele; esperado no PA
`mola_base_vertical` = 221084 × 9,80665 kN/m (o fator tf → kN do LDF). Com o PB também no B1, as duas bases ficam com os
critérios (None) e a mola vai ao bloco (VI.10b3h3, D-1858: o UZ do apoio único da D-1964, tests/test_portico_bloco_com_mola_d1858.py).
Sem o ELA, nada muda."""
import pytest

from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf
from estructo.unidades import KN_POR_TF

DADOS_B1 = "FUNDACAO 1 0 0.0 0.0 0 135.00 60.00 50.00 2 0 25.00 5.00 75.00 0.00 30.00 800.00 0.000 1.950 0.405"


def _edificio(ela: str, dois_pilares: bool = False):
    pb_geo = "  PB 2 NAS AP9001\n" if dois_pilares else ""
    pb_dim = "  PB R 20.000/20.000 BASE 10.000000,10.000000 HFUN 45.000\n" if dois_pilares else ""
    base = ("GEOMETRIA\n 1 0.0, 0.0\n 2 40.0, 0.0\n  PA 1 NAS AP9001\n" + pb_geo +
            "  P9001 'B1' 1 FUNDACAO RPA\nFIM\nDIMENSOES\n"
            "  PA R 20.000/20.000 BASE 10.000000,10.000000 HFUN 45.000\n" + pb_dim +
            f"  P9001 R 135.000/60.000 BASE 67.500000,30.000000 EMCONTSOL {ela} {DADOS_B1}\nFIM\n")
    topo = ("GEOMETRIA\n 1 0.0, 0.0\n 2 40.0, 0.0\n  PA 1 MOR\n" + ("  PB 2 MOR\n" if dois_pilares else "") +
            "FIM\nDIMENSOES\n  PA R 20.000/20.000 BASE 10.000000,10.000000\n" + pb_dim.replace(" HFUN 45.000", "") +
            "FIM\n")
    plantas = [PlantaTQS("Fundacao", "Fundação", 0.0, 3.0, ler_ldf(base, 9.80665)),
               PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(topo, 9.80665))]
    e, avisos = edificio_de_ldf("T", plantas, 25.0)
    return {p.nome: p for p in e.pilares}, avisos


def test_bloco_com_um_pilar_passa_a_mola_vertical_a_base():
    pil, avisos = _edificio("ELA TZ 221084.000")
    assert pil["PA"].mola_base_vertical == pytest.approx(221084.0 * KN_POR_TF)
    assert pil["PA"].mola_base_rotacao is None and pil["PA"].mola_base_horizontal is None
    assert any("PA" in a and "D-1854" in a for a in avisos)


def test_bloco_com_dois_pilares_deixa_as_bases_sem_mola_propria():
    pil, avisos = _edificio("ELA TZ 221084.000", dois_pilares=True)
    assert pil["PA"].mola_base_vertical is None and pil["PB"].mola_base_vertical is None
    assert any("2 pilares" in a and "D-1858" in a for a in avisos)


def test_sem_ela_nada_muda():
    pil, avisos = _edificio("")
    assert pil["PA"].mola_base_vertical is None
    assert not any("D-1854" in a for a in avisos)
