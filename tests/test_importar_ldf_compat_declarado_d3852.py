"""D-3852: o LDF diz se a viga se apoia no pilar de compatibilização que morre na planta.

Sintaxe do LDF do TQS V25: «2P3» no eixo da viga = apoia no P3; «2RP3» = só o recebe. OBRA-3 remontada (V312 e V315 no P108,
com «P»): há apoio na grelha do TQS. OBRA-13 (V207 no P901, com «RP»): não há. LDF sintético, em cm: V1 de 8 m sobre P1 e
P2, com o P3 «COMPAT» no meio, nascido na V1 do N1 e morto no N2."""
import pytest

from estructo.modelo.elementos import so_compatibiliza
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

FATOR = 9.80665


def _edificio(no_topo: str):
    def planta(fim, eixo, p3=""):
        return ("GEOMETRIA\n 1 0.0, 0.0\n 2 400.0, 0.0\n 3 800.0, 0.0\n" + eixo + f"  P1 1 {fim}\n  P2 3 {fim}\n" + p3 + "FIM\nDIMENSOES\n"
                "  V1 S1 14.0/60.0\n" + "".join(f"  {n} R 20.000/20.000 BASE 10.000000,10.000000\n" for n in ("P1", "P2", *(("P3",) if p3 else ())))
                + "FIM\n")
    plantas = [PlantaTQS("N0", "Fundação", 0.0, 3.0, ler_ldf(planta("NAS", ""), FATOR, tolerante=True)),
               PlantaTQS("N1", "Outro", 3.0, 3.0, ler_ldf(planta("CON", "  V1 EIXO 1P1 2RP3 3P2\n", "  P3 2 NAS COMPAT\n"), FATOR, tolerante=True)),
               PlantaTQS("N2", "Outro", 6.0, 3.0, ler_ldf(planta("MOR", f"  V1 EIXO 1P1 2{no_topo} 3P2\n", "  P3 2 MOR COMPAT\n"), FATOR, tolerante=True))]
    return edificio_de_ldf("D3852", plantas, 25.0)


@pytest.mark.parametrize(("no_topo", "apoia"), [("P3", True), ("RP3", False)])
def test_so_o_apoio_declarado_vai_a_viga(no_topo, apoia):
    e, avisos = _edificio(no_topo)
    p3 = next(p for p in e.pilares if p.nome == "P3")
    n1, n2 = (next(p for p in e.pavimentos if p.nome == n) for n in ("N1", "N2"))
    assert p3.trabalho == "Compatibilização"
    assert (p3.id in n2.vigas[0].apoios) is apoia and so_compatibiliza(n2, p3) is not apoia
    assert p3.id not in n1.vigas[0].apoios
    assert any("D-3852" in a for a in avisos) is apoia
