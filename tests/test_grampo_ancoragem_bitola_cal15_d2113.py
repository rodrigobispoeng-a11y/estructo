"""CAL.15 (D-2113, 12/12/2026): bitola dos grampos horizontais de ancoragem no apoio extremo pela QUANTIDADE, como o TQS
(critério K4 = 1, caso 3, docs.tqs.com.br id 1903876504: a 2ª bitola da tabela de flexão com 1 ou 2 grampos, a 3ª com
até 4, a 4ª nos demais; tabela do TQS 5 / 6,3 / 8 / 10 mm). Conferido nos FLEXPS.LST da OBRA-2 e da OBRA-3 R02: «NB= 1
FI= 0.63», «NB= 3 FI= 0.80», «NB= 4/5/10/16 FI= 1.00». Antes (D-2003) o Estructo punha ø10 sempre, e continua
assim por padrão: o Eng. Rodrigo decidiu manter ø10 (13/12/2026); a regra do TQS fica como opção nos critérios.

Oráculo à mão: cada grampo ancora pelas duas pernas, n = ⌈As,rst/(2·A1)⌉ (D-409), A1 = π·φ²/4:
- A1(6,3) = 0,31172 cm² → 2 grampos cobrem 4·A1 = 1,2469 cm²;
- A1(8) = 0,50265 cm² → 4 grampos cobrem 8·A1 = 4,0212 cm²;
- A1(10) = 0,78540 cm².
| As,rst (cm²) | n ø6,3 | n ø8 | escolha          |
| 0,30         | 1      |      | 1 ø6,3           |
| 1,20         | 2      |      | 2 ø6,3           |
| 1,30         | 3 > 2  | 2    | 2 ø8             |
| 4,00         | 7      | 4    | 4 ø8             |
| 4,10         | 7      | 5 > 4| ⌈4,10/1,5708⌉ = 3 ø10 |
| 15,6         |        | 16   | ⌈15,6/1,5708⌉ = 10 ø10 (V116 da OBRA-2 no TQS) |
"""
import math

import pytest

from estructo.vigas import armacao as am

LIGADO = am.ParametrosArmacao(grampo_ancoragem_pela_quantidade=True)


def test_oraculo_areas():
    assert math.pi * 0.63 ** 2 / 4 == pytest.approx(0.31172, abs=1e-5)
    assert 4 * math.pi * 0.63 ** 2 / 4 == pytest.approx(1.2469, abs=1e-4)
    assert 8 * math.pi * 0.8 ** 2 / 4 == pytest.approx(4.0212, abs=1e-4)
    assert math.ceil(4.10 / (2 * math.pi / 4)) == 3 and math.ceil(15.6 / (2 * math.pi / 4)) == 10


@pytest.mark.parametrize("as_rst, esperado", [
    (0.30, (6.3, 1)), (1.20, (6.3, 2)), (1.30, (8.0, 2)), (4.00, (8.0, 4)), (4.10, (10.0, 3)), (15.6, (10.0, 10)),
    (0.0, (6.3, 1)),
])
def test_bitola_pela_quantidade(as_rst, esperado):
    assert am.bitola_grampo_ancoragem(as_rst, LIGADO) == esperado


@pytest.mark.parametrize("as_rst, n", [(0.30, 1), (1.30, 1), (4.10, 3), (15.6, 10)])
def test_desligado_phi10_sempre(as_rst, n):
    assert am.bitola_grampo_ancoragem(as_rst, am.ParametrosArmacao()) == (10.0, n)


def test_grampo_da_viga_usa_a_bitola_escolhida():
    """Caso da CAL.14 (viga 20/50 em pilares de 20 cm, M0 = 60 kN·m no P1): o grampo do P1 muda de ø10 para a bitola
    pela quantidade, com a mesma área a ancorar (n·2·A1 ≥ parte de As,rst que vai aos grampos)."""
    from tests.test_ancoragem_momento_apoio_cal14_d2112 import _caso
    _, a10 = _caso(ancoragem_momento_apoio=True, ancoragem_reta_no_apoio=True)
    _, aq = _caso(ancoragem_momento_apoio=True, ancoragem_reta_no_apoio=True, grampo_ancoragem_pela_quantidade=True)
    g10 = [g for g in a10.grampos_ancoragem if g.apoio == "P1"]
    gq = [g for g in aq.grampos_ancoragem if g.apoio == "P1"]
    assert g10 and gq and g10[0].phi == 10.0
    area10 = g10[0].qtd * 2 * math.pi * 1.0 ** 2 / 4
    # a parte que vai aos grampos é a mesma nos dois; a escolha pela quantidade é a do oráculo acima
    parte = next(float(c[2].split("n = ⌈")[1].split("/")[0].replace(",", ".")) for c in aq.comprimentos
                 if "grampo de ancoragem em P1" in c[0])
    assert (gq[0].phi, gq[0].qtd) == am.bitola_grampo_ancoragem(parte, LIGADO)
    assert gq[0].qtd * 2 * math.pi * (gq[0].phi / 10) ** 2 / 4 >= parte - 1e-6
    assert area10 >= parte - 1e-6
    assert any("D-2113" in c[2] for c in aq.comprimentos)


def test_criterio_no_catalogo_e_no_processamento():
    import inspect
    from estructo import criterios as cr
    from estructo.vigas import processamento as vpr
    assert cr.valor_efetivo("vigas_ancoragem_grampo_pela_quantidade", (), "NBR 6118:2023").valor is False
    assert ("grampo_ancoragem_pela_quantidade=bool(v(\"vigas_ancoragem_grampo_pela_quantidade\"))"
            in inspect.getsource(vpr))
