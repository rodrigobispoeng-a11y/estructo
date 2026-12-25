"""D-3130 (VI.11f4f): o pilar que nasce ao lado do que morre embaixo dele, listado com «RP» pela viga, faz dela uma viga de
transição inteira, como o TQS. LDF inventado: o PA (30 × 20) morre no Tipo em x = 0 e o PC (14 × 20) nasce em x = 0,13, ainda
dentro da seção do PA e sobre a V1.
"""
import pytest

from estructo.modelo import elementos as el
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf
from test_importar_ldf import FATOR

NOS = "GEOMETRIA\n 1 0.0, 0.0\n 2 500.0, 0.0\n 3 {x}, 0.0\n"
SECOES = {"PA": "R 30.000/20.000  BASE 15.000000,10.000000", "PB": "R 30.000/20.000  BASE 15.000000,10.000000",
          "PC": "R 14.000/20.000  BASE 7.000000,10.000000"}


def _ldf(viga, pilares, x):
    return (NOS.format(x=x) + f"  V1 EIXO {viga}\n" + "".join(f"  {p} {no} {sit}\n" for p, no, sit in pilares)
            + "FIM\nDIMENSOES\n  V1 S1 14.0/50.0 TOR 100.00\n" + "".join(f"  {p} {SECOES[p]}\n" for p, _n, _s in pilares) + "FIM\n")


def _tipo(no="3RPC", situacao="NAS", x=13.0):
    """(nascimento do PC, transição da V1 do Tipo, transição da V1 da Cobertura)."""
    base = _ldf("1PA 2PB", (("PA", 1, "NAS"), ("PB", 2, "NAS")), x)
    tipo = _ldf(f"1PA {no} 2PB", (("PA", 1, "MOR"), ("PB", 2, "CON"), ("PC", 3, situacao)), x)
    topo = _ldf("3PC 2PB", (("PB", 2, "MOR"), ("PC", 3, "MOR")), x)
    e, avisos = edificio_de_ldf("Teste", [PlantaTQS(n, t, c, 3.0, ler_ldf(texto, FATOR)) for n, t, c, texto in (
        ("Topo", "Cobertura", 6.0, topo), ("Tipo", "Tipo", 3.0, tipo), ("Base", "Fundação", 0.0, base))], 25.0)
    assert any("D-3130" in a for a in avisos) == (e.pavimentos[1].vigas[0].transicao == "Sempre")
    vigas = {p.nome: p.vigas[0].transicao for p in e.pavimentos}
    return next(p for p in e.pilares if p.nome == "PC").nasce_em, vigas["Tipo"], vigas["Topo"]


def test_viga_que_recebe_o_pilar_ao_lado_do_de_baixo_e_transicao_inteira():
    assert _tipo() == (el.APOIOS_PILAR[3], "Sempre", el.TRANSICAO_VIGA[0])


@pytest.mark.parametrize("caso", [{"no": "3PC"}, {"situacao": "NAS COMPAT"}, {"situacao": "NAS TRACAO"}, {"situacao": "NAS APPA"}])
def test_sem_receber_ou_com_outro_trabalho_fica_pela_geometria(caso):
    assert _tipo(**caso) == (el.APOIOS_PILAR[3], el.TRANSICAO_VIGA[0], el.TRANSICAO_VIGA[0])


def test_longe_do_pilar_de_baixo_nasce_na_viga_e_vale_a_geometria():
    assert _tipo(x=200.0) == (el.APOIOS_PILAR[1], el.TRANSICAO_VIGA[0], el.TRANSICAO_VIGA[0])
