"""Tipo da folha pelo código do arquivo (tools/comparar_emissao.py, 07/12/2026). Oráculo: os nomes de arquivo das
duas variantes do código do escritório (entrega real e Estructo), classificados à mão pelo campo PLANOS/CODELEM."""
import pytest

from tools.comparar_emissao import tipo_da_folha


@pytest.mark.parametrize("nome,tipo", [
    ("001-SCO-PE-PERSPECTIVAS-R00.pdf", "Perspectivas"),
    ("001-SCO-PE-O3B-PER-GER-GER-R00.pdf", "Perspectivas"),
    ("002-SCO-PE-FOR-LOC-R01.PDF", "Locação"),
    ("002-SCO-PE-O3B-PLA-FUN-LOC-R00.pdf", "Locação"),
    ("003-SCO-PE-ARM-FUN-GER-R00.PDF", "Fundações"),
    ("006-SCO-PE-O3B-ARM-PIL-GER-R00.pdf", "Pilares"),
    ("009-SCO-PE-FORMAS-TERREO-R01.PDF", "Fôrmas"),
    ("012-SCO-PE-O3B-FOR-FOR-TER-R00.pdf", "Fôrmas"),
    ("010-SCO-PE-ARM-VIG-TER-R00.PDF", "Vigas"),
    ("027-SCO-PE-ARM-LAJ-COB-R00.PDF", "Lajes"),
    ("031-SCO-PE-CORTES-A-B-R00.PDF", "Cortes"),
    ("EST-PE-TER-04_Planta_de_fôrmas_R--.pdf", "Fôrmas"),
    ("EST-PE-TER-22_Det_armadura_das_vigas_R--.pdf", "Vigas"),
    ("EST-PE-GER-13_Det_armadura_pilares_R--.pdf", "Pilares"),
    ("EST-PE-GER-09_Det_armadura_das_fundações_R--.pdf", "Fundações"),
    ("EST-PE-COB-37_Det_armadura_das_lajes_R--.pdf", "Lajes"),
    ("EST-PE-GER-08_Perspectivas_da_estrutura_R--.pdf", "Perspectivas"),
    ("003-EST-PE-ARM-FUN-LOC-R00.PDF", "Fundações"),
    ("x.pdf", "?"),
])
def test_tipo_da_folha(nome, tipo):
    assert tipo_da_folha(nome) == tipo
