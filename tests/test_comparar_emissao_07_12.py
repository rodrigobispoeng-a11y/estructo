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
    ("023-SCO-PE-CRT-FOR-GER-R00.PDF", "Cortes"),
    ("003-SCO-PE-ARM-BLC-GER-R00.pdf", "Fundações"),   # blocos emitidos pelo Estructo (OBRA-1, 10/12)
    ("002-SCO-PE-PLA-BLC-LOC-R00.pdf", "Locação"),     # OBRA-1 (10/12): CRT = cortes, antes de -FOR-
    ("EST-PE-TER-04_Planta_de_fôrmas_R--.pdf", "Fôrmas"),
    ("EST-PE-TER-22_Det_armadura_das_vigas_R--.pdf", "Vigas"),
    ("EST-PE-GER-13_Det_armadura_pilares_R--.pdf", "Pilares"),
    ("EST-PE-GER-09_Det_armadura_das_fundações_R--.pdf", "Fundações"),
    ("EST-PE-COB-37_Det_armadura_das_lajes_R--.pdf", "Lajes"),
    ("EST-PE-GER-08_Perspectivas_da_estrutura_R--.pdf", "Perspectivas"),
    ("003-EST-PE-ARM-FUN-LOC-R00.PDF", "Fundações"),
    ("003-ARMADURAS DAS SAPATAS-R00.pdf", "Fundações"),
    ("006-ARMADURAS DOS PILARES-R01.pdf", "Pilares"),
    ("013-ARMADURAS DAS VIGAS DO PAV. TERREO-R00.pdf", "Vigas"),
    ("027-EST-ARM-VIGA PROTENDIDA SUPERIOR-R00.pdf", "Vigas"),
    ("023_ARM_POSITIVA_LAJES_PAV.SUPERIOR_R00.pdf", "Lajes"),
    ("009-FÔRMAS DO PAVIMENTO TERREO-R01.pdf", "Fôrmas"),
    ("002-LOCAÇÃO DOS PILARES-R01.pdf", "Locação"),
    ("034-EST-MET-COB-METÁLICA-LOC-PONTALETES-R00.pdf", "Metálica"),
    ("022-SCO-PE-BOT-ARM-ESC-GAR-R00.pdf", "Escadas"),
    ("032-FÔRMAS E ARMADURAS DA ESCADA-R00.pdf", "Escadas"),
    ("214-SCO-PE-PROT-HOR-LZR-R00.PDF", "Lajes protendidas"),
    ("707-SCO-PE-ARM-NEG-PUN-LAJ-RFT-R00.PDF", "Lajes"),
    ("506-SCO-PE-ARM-POS-LAJ-03P-R00.PDF", "Lajes"),
    ("x.pdf", "?"),
])
def test_tipo_da_folha(nome, tipo):
    assert tipo_da_folha(nome) == tipo


@pytest.mark.parametrize("nome,local", [
    ("008-EST-PE-PLA-FÔRMAS-TÉRREO-R00.pdf", "TER"),
    ("014-EST-PE-ARM-VIG-SUP-R00.PDF", "SUP"),
    ("011-EST-PE-PLA-FÔRMAS-ÁTICO-R00.pdf", "ATC"),
    ("EST-PE-TER-22_Det_armadura_das_vigas_R--.pdf", "TER"),
    ("001-EST-PE-PERSPECTIVAS-R00.pdf", ""),
])
def test_local_da_folha(nome, local):
    from tools.comparar_emissao import local_da_folha
    assert local_da_folha(nome) == local


def test_casar_pelo_pavimento_antes_da_ordem():
    """Oráculo à mão: real TER, TER, SUP; Estructo SUP, TER → TER×TER, TER×(nada), SUP×SUP."""
    from pathlib import Path
    from tools.comparar_emissao import casar
    r = [Path(n) for n in ("012-X-ARM-VIG-TER-R00.PDF", "013-X-ARM-VIG-TER-R00.PDF", "014-X-ARM-VIG-SUP-R00.PDF")]
    e = [Path(n) for n in ("EST-PE-SUP-20_vigas.pdf", "EST-PE-TER-22_vigas.pdf")]
    assert casar(r, e) == [(r[0], e[1]), (r[1], None), (r[2], e[0])]
