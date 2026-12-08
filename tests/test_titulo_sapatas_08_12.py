"""OBRA-3 R02, folha 003 (08/12/2026): a folha da armadura das fundações de um edifício só com sapatas tem o assunto
da entrega do escritório, «Armadura das sapatas» (continuações e outros tipos de fundação como antes)."""
from types import SimpleNamespace

from estructo.desenho.gerar_folhas import TITULO_SAPATAS, _titulo_das_sapatas

C = "Armação de fundações"


def test_sapatas_no_modelo_do_escritorio():
    ed = SimpleNamespace(fundacao="Sapatas")
    assert _titulo_das_sapatas(ed, C, "Det. armadura das fundações", True, None) == TITULO_SAPATAS
    assert _titulo_das_sapatas(ed, C, "Det. armadura das fundações (2)", True, None) == TITULO_SAPATAS + " (2)"


def test_blocos_outros_conteudos_e_fora_do_escritorio_ficam():
    assert _titulo_das_sapatas(SimpleNamespace(fundacao="Blocos sobre estacas"), C, "Det. armadura das fundações",
                               True, None) == "Det. armadura das fundações"
    ed = SimpleNamespace(fundacao="Sapatas")
    assert _titulo_das_sapatas(ed, "Armação de vigas", "Det. armadura das vigas", True, None) == \
        "Det. armadura das vigas"
    assert _titulo_das_sapatas(ed, C, "Armação de fundações — Fundação", False, None) == \
        "Armação de fundações — Fundação"
    proprio = SimpleNamespace(nomes_folhas={C: "Fundações"})
    assert _titulo_das_sapatas(ed, C, "Fundações", True, proprio) == "Fundações"
