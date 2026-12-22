"""D-2445 (Eng. Rodrigo, 22/12/2026, cartão «Não, só informar»): no placar contra o TQS, barras e estribo diferentes dos
do TQS são informativos quando o aço necessário do lance bate (item 13, 3 %) e seguem fora quando não bate, ou quando
o estribo difere com a mesma bitola longitudinal."""
import pytest

from estructo.tqs import comparar_pilares as cp
from estructo.tqs import resultados_pilares as rp
from estructo.tqs.comparar_vigas import FORA, INFO, OK


def _situacoes(n_est, bit_est, estribo_est, nec_est, nec_tqs=9.6):
    s = rp.LanceSelec(3, "3o Andar", 40.0, 40.0, "40 × 40", 12, 10.0, 9.4, 0.59, 5.0, 12.0, "N", 40.0, 3.0, 117.5, 26.0,
                      0.41, "")
    li = rp.LanceLispil(3, 40.0, 40.0, bitolas=[(10.0, 9.42, nec_tqs)])
    e = cp.LanceEstructo(3, "Tipo", 40.0, 40.0, armadura=f"{n_est} ø{bit_est:g}", n_barras=n_est, bitola_mm=bit_est,
                         as_cm2=12.6, estribo=estribo_est, as_nec_cm2=nec_est, ok=True, piso=3)
    ls = {x.grandeza: x for x in cp.comparar_pilar("P1", [s], [li], [], [e], 1000.0).linhas}
    return ls["Armadura longitudinal"].situacao, ls["Estribo"].situacao, ls


def test_aco_necessario_igual_barras_e_estribo_informativos():
    arm, est, ls = _situacoes(4, 20.0, "ø6,3 c/20", 9.62)
    assert (arm, est) == (INFO, INFO)
    assert "D-2445" in ls["Armadura longitudinal"].criterio
    assert ls["Armadura longitudinal"].texto_estructo == "4 ø20"         # os dois arranjos continuam à vista


def test_aco_necessario_fora_continua_fora():
    assert _situacoes(4, 20.0, "ø6,3 c/20", 14.0)[:2] == (FORA, FORA)


def test_mesma_bitola_com_estribo_diferente_continua_fora():
    assert _situacoes(14, 10.0, "ø5 c/10", 9.62)[:2] == (INFO, FORA)


@pytest.mark.parametrize("nec", [9.62, 14.0])
def test_barras_iguais_seguem_dentro(nec):
    assert _situacoes(12, 10.0, "ø5 c/12", nec)[:2] == (OK, OK)
