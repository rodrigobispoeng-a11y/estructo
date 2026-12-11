"""D-2013 (11/12/2026, VI.10d8i, OBRA-4): o bloco do TQS com dois ou mais pilares e mola elástica («ELA TZ k» da
FUNDACAO) é um nó só no pórtico com UZ = k. A importação guarda o k no `BlocoEstacas.mola_vertical` (as bases dos
pilares seguem com os critérios, D-1854) e o apoio único do bloco (D-1964) recebe a mola no lugar do Z preso.

Oráculo do TQS: pórtico do TQS V26 da OBRA-4 (ESPACIAL/FOR0001.POR, pasta privada): o nó do centro do bloco 0013 (P5 e
P6) tem nas RESTRICOES o UZ igual ao «ELA TZ» do LDF do bloco, como os blocos de um pilar da D-1854.

Caso: o B1 do teste da D-1854 (R 135/60, 2 estacas) com «ELA TZ 221084.000» tf/m e PA e PB nascendo nele: esperado
`mola_vertical` = 221084 × 9,80665 kN/m no bloco e, no pórtico, um apoio com UZ em mola desse valor; critério 0 volta
ao Z preso."""
import pytest
from test_importar_mola_do_bloco_d1854 import DADOS_B1  # noqa: F401  (o mesmo bloco)

from estructo.analitico import portico
from estructo.modelo import Criterio, Projeto
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf
from estructo.unidades import KN_POR_TF

K = 221084.0 * KN_POR_TF


def _edificio():
    base = ("GEOMETRIA\n 1 0.0, 0.0\n 2 40.0, 0.0\n  PA 1 NAS AP9001\n  PB 2 NAS AP9001\n"
            "  P9001 'B1' 1 FUNDACAO RPA\nFIM\nDIMENSOES\n"
            "  PA R 20.000/20.000 BASE 10.000000,10.000000 HFUN 45.000\n"
            "  PB R 20.000/20.000 BASE 10.000000,10.000000 HFUN 45.000\n"
            f"  P9001 R 135.000/60.000 BASE 67.500000,30.000000 EMCONTSOL ELA TZ 221084.000 {DADOS_B1}\nFIM\n")
    topo = ("GEOMETRIA\n 1 0.0, 0.0\n 2 40.0, 0.0\n  PA 1 MOR\n  PB 2 MOR\n  VA EIXO 1PA 2PB\nFIM\nDIMENSOES\n"
            "  PA R 20.000/20.000 BASE 10.000000,10.000000\n  PB R 20.000/20.000 BASE 10.000000,10.000000\n"
            "  VA S1 15.0/40.0\nFIM\n")
    plantas = [PlantaTQS("Fundacao", "Fundação", 0.0, 3.0, ler_ldf(base, 9.80665)),
               PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(topo, 9.80665))]
    e, avisos = edificio_de_ldf("T", plantas, 25.0)
    return e, avisos


def test_bloco_guarda_a_mola_e_as_bases_seguem_com_os_criterios():
    e, avisos = _edificio()
    (bloco,) = [b for p in e.pavimentos for b in p.blocos]
    assert bloco.mola_vertical == pytest.approx(K)
    assert all(p.mola_base_vertical is None for p in e.pilares)
    assert any("D-2013" in a for a in avisos)


def _apoios(criterio=None):
    e, _ = _edificio()
    proj = Projeto(edificios=[e])
    if criterio is not None:
        proj.criterios.append(Criterio("portico_bloco_mola_ela", criterio, "edifício", e.id))
    snap = portico.gerar(proj, e)
    return [v for v in snap.vinculos if any(o.motivo == "base_bloco" for o in v.origem)]


def test_apoio_unico_do_bloco_com_a_mola_vertical():
    (v,) = _apoios()
    assert v.restricoes[2] is False
    assert dict(v.molas)["UZ"] == pytest.approx(K)


def test_criterio_desligado_z_preso():
    (v,) = _apoios(0.0)
    assert v.restricoes[2] is True and "UZ" not in dict(v.molas)
