"""Template de desenho do Tekla (TK.7). O ambiente é sintético: nenhum arquivo da Trimble entra no repositório.

Oráculos à mão: a caneta é a espessura sobre a linha de base de 0,1 mm (0,20 -> 2; 0,59 -> 6; 0,13 -> 1); o tique do Tekla vai de (-0,6; -0,6) a
(0,6; 0,6) por unidade, um traço de raiz(1,2² + 1,2²) = 1,697, e o do Estructo tem 1,5 mm de comprimento: 1,5 / 1,697 = 0,883883; a linha de cota fica a 4 x 2 mm = 8 mm.
"""
import re

import pytest

from estructo.tekla import template_desenho as td
from estructo.tekla import template_listas as tl

MARCA = '"<Mark><Element name="PART_POS" subType="23"><Format font="Arial" color="164" height="3.500"/></Element></Mark>"'
COTA = """dim_type 1\ndim_units 0\ndim_format 0\ndim_precision 1\ndim_text_on_line 1\ndim_arrow_shape 0\ndim_arrow_height 0.750000
dim_arrow_width 2.500000\nShortExtensionLine 1\nUseDigitGrouping 1\ndim_frame 1\ndimpl.dim_freepl_min 3.000000\ndim_text_height 2.500000
dim_line_colour 160\ndim_background_mask 150\nFontName "Arial" """.replace('" ', '"')


def _peca(p):
    linhas = ["draw_as 1", "draw_hidden 0", "draw_own 0", "visible_colour 161", "visible_linetype 5", "hidden_linetype 5",
              "reference_linetype 5", "FilletEdges 1", "SectionHatch.hatch_color 164", "SectionHatch.HatchBackgroundColor 0"]
    linhas += [f"cl_{q}_{t} 1" for q in ("main", "second") for t in ("beam", "plate", "polygon")]
    return "\n".join(f"{p}.{x}" for x in linhas)


def _marca(p):
    return "\n".join(f"{p}.{x}" for x in ("create 0", "frame_type 2", "height 3.500000", f"ContentString1 {MARCA}", 'ContentString2 ""'))


def _vista():
    rotulos = "\n".join(f'aViewLabelMarkA{k} ""\nViewLabelMarkA{k}.ContentString ""' for k in range(1, 6))
    return f"""encoding 1252\nin_file "x"\nStyleName "x"\nview_scale 25.000000\nxmax 6970.700000\n{_peca('vp')}\n{_peca('vnp')}\nvs.draw_as 5
{_marca('vpm')}\nvsm.create 1\nvsm.frame_type 2\nvsm.ContentString1 {MARCA}\nvwel.create 1\nlabel_colour 153\n{rotulos}\nViewDimensioning.in_file "x"\nViewDimensioning.aDimensioningPlugins ",x,"\n"""


def _desenho(vista, vizinha, com_vistas=True):
    cota = "\n".join("dd." + x for x in COTA.split("\n")) + "\ndd.DimensionLinesSpacing 10.000000\ndd.dim_type_x 1"
    corte = "\n".join(f'dc.SectionMark.ViewLabelMarkA{k}.ContentString "<Element name="NAME" value="" subType="81">"' for k in (1, 2))
    vistas = '\ndv.aDrawingViews "1,1,,a,7,1,,b,16,0,,c3d,"' if com_vistas else ""
    return f"""encoding 1252\nin_file "x"\nout_file "x"\ndescription "ç"\nStyleName "x"\ndl.layout "x"\ndl.view_scales "2"\ndl.cut_scales "2"
{vista}.main_scale 1.000000\ndc.cut_scale 1.000000{vistas}\n{cota}\n{_peca('dp')}\n{_peca(vizinha)}\nds.draw_as 5\n{_marca('dpm')}\n{corte}
dc.SectionMark.ViewLabelMarkSymbolColor 153\ndpm.in_all_views 3\ndpm.OutOfPlane 0\n{vista}.label_colour 153
dgrid.line_type 1\ndgrid.text_height 3.000000\n"""


@pytest.fixture
def ambiente(tmp_path):
    amb = tmp_path / "Brazil"
    regra = "\n".join(f'a{x}DimensionsAttributeName "x"' for x in ("Straight", "Angle", "Check"))
    textos = {".dim": f'in_file "x"\nout_file "x"\n{COTA}\nDimLineSpacing 0.000000\n', ".vi": _vista(),
              "cd": f'in_file "x"\nout_file "x"\n{regra}\nDimTypeInXDirection 1\n',
              ".ad": _desenho("dv", "dnp"), ".wd": _desenho("dv", "dnp"), ".gd": _desenho("dview", "dnpart", False)}
    for base in td.BASES:
        arq = amb / base
        arq.parent.mkdir(parents=True, exist_ok=True)
        if base.endswith(".lay"):
            arq.write_bytes(b"\x05\0" + td.LISTA_DO_AMBIENTE.encode().ljust(256, b"\0") + b"\x01\x02" + b"Carimbo".ljust(256, b"\0"))
        elif base.endswith(".xml"):
            arq.write_text("<PaperSize>A1</PaperSize>" + "".join(f'<LineThickness Color="{c}" Pen="3" /><PlotColor Color="{c}" PlotColor="FF0000" />'
                                   for c in (150, 153, 155, 162)), encoding="utf-8")
        else:
            texto = next(t for fim, t in textos.items() if base.endswith(fim))
            arq.write_bytes(texto.replace("\n", "\r\n").encode("cp1252"))
    return amb


def _ler(pasta, nome):
    return td.Atributos((pasta / "attributes" / nome).read_bytes())


def test_gera_os_arquivos_sem_mexer_no_ambiente(ambiente, tmp_path):
    antes = {p: p.read_bytes() for p in ambiente.rglob("*") if p.is_file()}
    r = td.gerar(ambiente, tmp_path / "saida")
    assert r.ausentes == {}
    assert {p.suffix for p in r.arquivos} == {".dim", ".adcd", ".wdcd", ".vi", ".ad", ".wd", ".gd", ".lay", ".xml", ".tpl", ".txt"}
    assert all(p.name.startswith("ESTRUCTO") or p.name == "LEIA-ME.txt" for p in r.arquivos)
    assert {p: p.read_bytes() for p in ambiente.rglob("*") if p.is_file()} == antes
    with pytest.raises(ValueError):
        td.gerar(ambiente, ambiente / "Steel")


def test_cota_do_estilo_aprovado(ambiente, tmp_path):
    td.gerar(ambiente, tmp_path)
    for nome, p in (("ESTRUCTO.dim", ""), ("ESTRUCTO_CONJUNTO.ad", "dd."), ("ESTRUCTO_MONTAGEM.gd", "dd.")):
        a = _ler(tmp_path, nome)
        v = {k: a.valor(p + k) for k in ("dim_text_height", "dim_arrow_shape", "dim_arrow_height", "dim_arrow_width", "dim_units",
                                         "dim_format", "dim_precision", "dim_text_on_line", "FontName", "dim_line_colour", "dim_background_mask")}
        assert v == {"dim_text_height": "2.000000", "dim_arrow_shape": "1", "dim_arrow_height": "0.883883", "dim_arrow_width": "0.883883",
                     "dim_units": "1", "dim_format": "1", "dim_precision": "10", "dim_text_on_line": "0", "FontName": '"RomanD"',
                     "dim_line_colour": "153", "dim_background_mask": "150"}
    assert _ler(tmp_path, "ESTRUCTO.dim").valor("DimLineSpacing") == "8.000000"
    assert _ler(tmp_path, "ESTRUCTO_CONJUNTO.ad").valor("dd.dim_type_x") == "3"


def test_vistas_ligadas_entre_si(ambiente, tmp_path):
    td.gerar(ambiente, tmp_path)
    ad = _ler(tmp_path, "ESTRUCTO_CONJUNTO.ad")
    assert ad.valor("dv.aDrawingViews") == '"1,1,,ESTRUCTO_CONJUNTO,7,1,,ESTRUCTO_CORTE,16,0,,c3d,"'
    assert ad.valor("dl.view_scales") == '"10 15 20 25 30 40 50 75 100"'
    assert _ler(tmp_path, "ESTRUCTO_CHAPA.wd").valor("dl.view_scales").startswith('"5 10 ')
    # cada nome citado num arquivo existe na pasta
    for nome, chave, fim in (("ESTRUCTO_CONJUNTO.ad", "dl.layout", ".lay"), ("ESTRUCTO_CHAPA.wd", "dl.layout", ".lay"),
                             ("ESTRUCTO_CONJUNTO.adcd", "aStraightDimensionsAttributeName", ".dim"),
                             ("ESTRUCTO_CHAPA.wdcd", "aAngleDimensionsAttributeName", ".dim"),
                             ("ESTRUCTO_CORTE.vi", "ViewDimensioning.aDimensioningPlugins", ".adcd"),
                             ("ESTRUCTO_CORTE_CHAPA.vi", "ViewDimensioning.aDimensioningPlugins", ".wdcd")):
        citado = _ler(tmp_path, nome).valor(chave).strip('",').removeprefix("albl_General,")
        assert (tmp_path / "attributes" / (citado + fim)).is_file()


def test_pecas_marcas_e_titulos(ambiente, tmp_path):
    td.gerar(ambiente, tmp_path)
    a = _ler(tmp_path, "ESTRUCTO_CORTE.vi")
    assert (a.valor("vp.draw_as"), a.valor("vnp.draw_as"), a.valor("vs.draw_as")) == ("8", "1", "8")
    assert (a.valor("vp.hidden_linetype"), a.valor("vp.SectionHatch.hatch_color"), a.valor("vp.SectionHatch.HatchBackgroundColor")) == ("2", "155", "0")
    assert re.findall(r'name="(\w+)"', a.valor("vpm.ContentString1")) == ["PART_POS"]
    assert 'height="2.000"' in a.valor("vpm.ContentString1") and a.valor("vpm.frame_type") == "0"
    titulo = a.valor("ViewLabelMarkA1.ContentString")
    assert "CORTE<" in titulo and titulo.count('name="NAME"') == 2 and set(re.findall(r'height="([\d.]+)"', titulo)) == {"2.800"}
    assert "CORTE" not in _ler(tmp_path, "ESTRUCTO_CONJUNTO.vi").valor("ViewLabelMarkA1.ContentString")
    gd = _ler(tmp_path, "ESTRUCTO_MONTAGEM.gd")
    assert re.findall(r'name="(\w+)"', gd.valor("dpm.ContentString1")) == ["ASSEMBLY_POS", "PROFILE"]
    assert gd.valor("dpm.ContentString2") == '""'                      # a chapa soldada não repete a marca do conjunto
    assert set(re.findall(r'name="NAME"[^>]*subType="(\d+)"', gd.valor("dc.SectionMark.ViewLabelMarkA1.ContentString"))) == {"81"}
    assert a.valor("vwel.create") == "3" and _ler(tmp_path, "ESTRUCTO_CHAPA.vi").valor("vwel.create") == "0"
    assert a.valor("vsm.frame_type") == "0" and set(re.findall(r'font="(\w+)"', a.valor("vsm.ContentString1"))) == {"ISOCPEUR"}
    assert (gd.valor("dpm.in_all_views"), gd.valor("dpm.OutOfPlane")) == ("1", "1")   # sem as duas a montagem sai sem marcas
    assert {a.valor("label_colour"), gd.valor("dview.label_colour"), gd.valor("dc.SectionMark.ViewLabelMarkSymbolColor")} == {"152"}
    assert gd.valor("dgrid.text_height") == "4.000000"
    assert a.valor("xmax") == "6970.700000"                            # o que não é do estilo fica como no Tekla


def test_penas_e_folha(ambiente, tmp_path):
    td.gerar(ambiente, tmp_path)
    xml = (tmp_path / "attributes/ESTRUCTO_A1.PdfPrintOptions.xml").read_text(encoding="utf-8")
    a4 = (tmp_path / "attributes/ESTRUCTO_A4.PdfPrintOptions.xml").read_text(encoding="utf-8")
    assert "<PaperSize>A1<" in xml and a4 == xml.replace("<PaperSize>A1<", "<PaperSize>A4<")
    assert dict(re.findall(r'Thickness Color="(\d+)" Pen="(\d+)"', xml)) == {"150": "2", "153": "2", "155": "1", "162": "6"}
    assert dict(re.findall(r'PlotColor Color="(\d+)" PlotColor="(\w+)"', xml)) == {"150": "FFFFFF", "153": "000000", "155": "000000", "162": "000000"}
    base = (ambiente / f"Steel/drawing_settings/{td.FOLHA_DO_DETALHE}.lay").read_bytes()
    novo = (tmp_path / "attributes/ESTRUCTO_CONJUNTO.lay").read_bytes()
    assert len(novo) == len(base) and novo[258:] == base[258:] and novo[2:258] == b"ESTRUCTO_Listas".ljust(256, b"\0")
    with pytest.raises(ValueError):
        td.folha(b"outra coisa", "ESTRUCTO_Listas")


def test_chave_que_falta_e_avisada(ambiente, tmp_path):
    arq = ambiente / "Steel/drawing_settings/standard_conjunto.dim"
    arq.write_bytes(arq.read_bytes().replace(b"dim_units 0\r\n", b""))
    assert td.gerar(ambiente, tmp_path).ausentes == {"ESTRUCTO.dim": ["dim_units"]}
    arq.unlink()
    with pytest.raises(FileNotFoundError, match=r"standard_conjunto\.dim"):
        td.gerar(ambiente, tmp_path)


def test_listas_com_as_colunas_da_prancha():
    import inspect

    from estructo.aplicacoes import metalica_desenho
    fonte = inspect.getsource(metalica_desenho)
    for colunas in (tl.PECAS, tl.CHAPAS, tl.PARAFUSOS):                 # os mesmos títulos e larguras do desenho aprovado
        assert ", ".join(f'("{c[0]}", {c[1]})' for c in colunas) in fonte
    assert [sum(c[1] for c in q) for q in (tl.PECAS, tl.CHAPAS, tl.PARAFUSOS)] == [188, 160, 140]
    for texto in tl.listas().values():
        texto.encode("cp1252")
        assert texto.count("{") == texto.count("}")
        nomes = re.findall(r"^\w+ (_tmp_\d+)$", texto.replace("    ", ""), re.MULTILINE)
        assert len(nomes) == len(set(nomes)) > 10
        for soma in re.findall(r'Total\(\\"(\w+)\\"\)', texto):         # o total cita um campo que existe
            assert f'name = "{soma}";' in texto


def test_quantidades_vezes_o_numero_de_conjuntos():
    """6 conjuntos com 8 parafusos e 2 chapas iguais de 3,92 kg: 48 parafusos, 12 chapas e 47,04 kg."""
    def conta(formula):
        for campo, v in (("NUMBER", 1), ("ASSEMBLY.MODEL_TOTAL", 6), ("WEIGHT_NET", 3.92)):
            formula = formula.replace(f'GetValue("{campo}")', str(v))
        return eval(formula, {})                                       # um objeto por vez; o Tekla soma os iguais
    q = {c[0]: c for c in tl.CHAPAS}
    assert (8 * conta(tl.PARAFUSOS[-1][2]), 2 * conta(q["QUANT."][2])) == (48, 12)
    assert 2 * conta(q["kg"][2]) == pytest.approx(47.04)
    # medido no Tekla em 28/12/2026: 2 vigas VG1 com 2 chapas de topo; o CLOSESUM deu 2 chapas, e são 2 x 2 = 4
    texto = tl.listas()[tl.LISTAS]
    assert (texto.count("oncombine = CLOSESUM;"), texto.count("oncombine = SUM;")) == (0, 5)


def test_textos_no_lugar_que_o_tekla_desenha():
    """O Tekla conta o `x` sempre da esquerda. Largura da letra, das posições impressas: campo de 8 letras de 2 mm posto em 1,47 saiu
    com o meio em 8,255: 2 x 6,785 / 16 = 0,848. Conferem o de 30 letras (33,50 e 58,94) e o de 9 letras de 4 mm (12,30 e 27,57).

    À mão, na coluna MARCA (0 a 16 mm, centro em 8), texto de 2 mm: a letra ocupa 1,696 mm; em 14 mm cabem 8 letras, 13,57 mm,
    e a esquerda fica em 8 - 6,78 = 1,22. A soma, cuja direita é 48, tem 10 letras em 18 mm: 16,96 mm, em 31,04."""
    texto = tl.listas()[tl.LISTAS]

    def campo(nome):
        bloco = texto[texto.index(f'name = "{nome}";'):]
        return float(re.search(r"location = \(([\d.]+),", bloco)[1]), int(re.search(r"length = (\d+);", bloco)[1])
    assert campo("PC_0") == (pytest.approx(1.22, abs=0.01), 8)
    assert campo("PC_SOMA") == (pytest.approx(31.04, abs=0.01), 10)


def test_canto_do_titulo_e_acento():
    """À mão. Quarto de círculo: flecha r(1 - cos 45°) sobre a corda r.raiz(2) = 0,29289 / 1,41421 = 0,2071. No PDF, 0,4142 deu um
    arco de 158° (raio 1,08 com corda 2,12), que é o de flecha 0,4142 da corda. Acento: no PDF o DIÂMETRO começa em 686,24 e o Â vai
    de 689,07 a 690,96: o meio fica 3,77 mm depois do começo."""
    texto = tl.listas()[tl.LISTAS]
    assert {round(float(b), 4) for b in re.findall(r"bulge = ([\d.]+);", texto)} == {0.0, 0.2071}
    bloco = re.search(r"x1 = ([\d.]+);[^{}]*DIÂMETRO[^{}]*\};\s*lineorarc \w+\s*\{[^{}]*x2 = ([\d.]+);", texto)
    assert float(bloco[2]) - float(bloco[1]) == pytest.approx(3.77, abs=0.02)


def test_parafuso_dentro_da_linha_da_peca():
    """Fora da linha da peça o Tekla não lista nenhum parafuso (conferido em 28/12/2026)."""
    texto = tl.listas()[tl.LISTAS]
    fora = texto.index('name = "PF_PECA";')
    dentro = texto.index('name = "PF_LINHA";')
    assert fora < dentro and 'contenttype = "PART";' in texto[fora:dentro] and "height = 0.0;" in texto[fora:dentro]
    assert re.search(r"^        row _tmp_\d+\n        \{\n            name = \"PF_LINHA\";", texto, re.MULTILINE)
