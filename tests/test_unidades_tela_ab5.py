"""AB.5 (06/12/2026, thread «APARÊNCIA E BOTÕES»): o texto da tela na unidade do campo.

Oráculo à mão: 1 tf = 9,80665 kN (unidades.KN_POR_TF). 400,00 kN·m = 40,79 tf·m; 354,17 kN·m = 36,12 tf·m;
150 kN = 15,30 tf. Rótulo do catálogo «em kN/m» com o campo em tf/m passa a dizer «em tf/m»."""
import pytest

from estructo import unidades as un
from estructo.criterios import CATALOGO
from estructo_ui.textos_tela import nas_unidades_da_tela, rotulo_na_unidade


@pytest.fixture(autouse=True)
def tqs():
    antes = {g: un.unidade_de_apresentacao(g) for g in ("forca", "momento", "forca_por_comprimento", "pressao")}
    un.definir_apresentacao(un.tabela_de_unidades("TQS"))
    yield
    un.definir_apresentacao(antes)


def test_aviso_do_nucleo_em_tf():
    assert nas_unidades_da_tela("Md = 400,00 kN·m maior que MRd = 354,17 kN·m.") == \
        "Md = 40,79 tf·m maior que MRd = 36,12 tf·m."
    assert nas_unidades_da_tela("carga 150 kN") == "carga 15,30 tf"
    assert nas_unidades_da_tela("fck 30 MPa, 3 kNx, Ø 10 mm") == "fck 30 MPa, 3 kNx, Ø 10 mm"     # nada a trocar


def test_rotulo_do_catalogo_na_unidade_do_campo():
    assert rotulo_na_unidade("mola UX, em kN/m (0 = restrito)", "forca_por_comprimento") == "mola UX, em tf/m (0 = restrito)"
    assert rotulo_na_unidade("mola RZ, em kN·m/rad", "momento") == "mola RZ, em tf·m/rad"
    assert rotulo_na_unidade("força em kN e kN/m", "forca") == "força em tf e kN/m"
    assert rotulo_na_unidade("bitola (mm)", "adimensional") == "bitola (mm)"


def test_nenhum_rotulo_de_numero_fica_com_a_unidade_interna_na_tela():
    for d in CATALOGO:
        if d.tipo != "número" or not d.grandeza:
            continue
        interna = un.grandeza(d.grandeza).interna
        tela = un.unidade_de_apresentacao(d.grandeza)
        if interna and interna != tela:
            assert f"em {interna}" not in rotulo_na_unidade(d.rotulo, d.grandeza).replace(f"em {interna}/rad", ""), \
                d.chave
