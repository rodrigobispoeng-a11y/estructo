"""PRE.2 (D-2974): os padrões do pré-moldado contra os valores de fábrica do TQS, transcritos à mão do arquivo de critérios dele."""
import pytest

from estructo.criterios.catalogo.pre_moldados import CRITERIOS

FABRICA = {
    "comprimento_maximo": 12.0, "peso_maximo": 24.0 * 9.80665, "folga_viga": 0.02, "altura_aparelho": 0.01, "engaste_vigas": 0.0, "engaste_lateral_vigas": 0.0,
    "ponto_de_apoio": 0.6667, "furo_pilar": 0.1667, "furo_pilar_min": 0.90, "furo_pilar_max": 3.50, "alca_pilar": 0.20, "alca_viga": 0.20,
    "fck_saque": 0.30, "fck_saque_viga": 0.50, "fck_levantamento": 0.70, "dinamico": 1.50, "kapa_capa": 2.0, "taxa_minima_pilar": 0.01,
    "estribo_pilar": 0.15, "estribo_consolo": 0.05, "estribo_embutimento": 0.10, "consolo_gama_n": 1.2, "consolo_hk_min": 0.165,
    "hd_apoio": 0.20, "ponta_gama_n": 1.2, "calice_folga": 0.05, "calice_cobrimento": 0.03, "calice_alfa": 0.40, "calice_interface": "Rugosa",
    "solidarizada_no_consolo": False,
}


@pytest.mark.parametrize("chave, valor", FABRICA.items())
def test_padrao_igual_ao_de_fabrica(chave, valor):
    padrao = next(c.padrao for c in CRITERIOS if c.chave == "pre_moldados_" + chave)
    assert padrao == (valor if isinstance(valor, str) else pytest.approx(valor))
