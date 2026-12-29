"""Template de desenho do Tekla para o concreto (TK.7c). O ambiente é sintético: nenhum arquivo da Trimble entra no repositório."""
import json
import math
import re
from html import unescape
from pathlib import Path

import pytest

from estructo.desenho import ferros as fe
from estructo.desenho import tabela_aco as ta
from estructo.desenho.fonte_romans import largura_do_texto
from estructo.tekla import template_concreto as tc
from estructo.tekla import template_desenho as td
from estructo.tekla import template_ferros as tf
from tests.test_tekla_template_tk7 import COTA, _vista
from tests.test_tekla_template_tk7 import _desenho as _desenho_metalico

DIM_XML = """<rule name="x"><settings><dimPropertiesHorizontal>x</dimPropertiesHorizontal>
<dimPropertiesVertical>x</dimPropertiesVertical></settings></rule>"""


def _barra(p, m):
    chaves = ["visibility 0", "representation 5", "straight_symbol 2", "hooked_symbol 2", "visibility_in_groups 7", "line_colour 160",
              "line_type 1", "HiddenLineColour 152", "HiddenLineType 0"]
    linhas = [f"{p}.BarAttr.{x}" for x in chaves] + [f"{p}.MeshAttr.line_colour 165", f"{p}.MeshAttr.visibility 0"]
    return "\n".join(linhas + [f"{m}.{x}" for x in ("create 1", "in_all_views 0", "frame_type 2", "MergeMarks 1",
                                                   'ContentString1 ""', 'ContentString2 ""', 'ContentString3 ""')])


def _sem_vistas(texto):
    return re.sub(r'dv\.aDrawingViews ".*"', 'dv.aDrawingViews "1,2,VISTA 1,a,2,2,VISTA 2,b,5,2,,c,7,2,,d,16,0,,e,"', texto)


@pytest.fixture
def ambiente(tmp_path):
    amb = tmp_path / "Brazil"
    dimensao = f'in_file "x"\nout_file "x"\n{COTA}\nDimLineSpacing 0.000000\n'
    ligadas = "\n".join(f"dv.cre_{x} 2" for x in ("top_view", "back_view", "bottom_view", "end_views"))
    referencia = "\n".join(f"{p}.rl_main_{t} 1" for p in ("dp", "dnpart") for t in ("beam", "plate", "polygon"))
    itens = "".join(f"<{x}>9</{x}>" for x in ("LineColor", "mark1Items", "textMark1", "SegCreate", "SegUnits", "SegTextProp", "bMark1"))
    prefixo = "\n".join(f'PrefixMark.ContentString{k} ""' for k in range(1, 5))
    textos = {".dim": dimensao, ".rdim": f'{dimensao}aPrefix ""\n{prefixo}\n', ".vi": _vista() + _barra("vrebar", "vrm"),
              ".drtxt": 'in_file "x"\nout_file "x"\nfont_name "Arial"\nheight 2.500000\n',
              ".viewdim": 'in_file "x"\nout_file "x"\naDimensioningPlugins ",x,"\n',
              ".cud": _sem_vistas(_desenho_metalico("dv", "dnp")) + f"{ligadas}\n" + _barra("drebar", "drmark"),
              ".gd": f"{_desenho_metalico('dview', 'dnpart', False)}{referencia}\ndgrid.text_frame 0\n" + _barra("drebar", "drebar_mark"),
              ".OverallDimXml": DIM_XML, ".ShapeDimXml": DIM_XML, "Form.xml": f"<config>{itens}</config>",
              ".dwgsetting": "<DwgExportOptions><Preferences /><LayerRules>x</LayerRules></DwgExportOptions>",
              "Options.xml": "<PaperSize>A1</PaperSize>" + "".join(f'<LineThickness Color="{c}" Pen="3" />' for c in (153, 155, 160, 162, 163))}
    for base in tc.BASES:
        arq = amb / base
        arq.parent.mkdir(parents=True, exist_ok=True)
        if base.endswith(".lay"):
            arq.write_bytes(b"\x05\0" + tc.LISTA_DO_AMBIENTE.encode().ljust(256, b"\0") + b"\x01\x02")
        else:
            arq.write_bytes(next(t for fim, t in textos.items() if base.endswith(fim)).replace("\n", "\r\n").encode("cp1252"))
    return amb


def _ler(pasta, nome):
    return td.Atributos((pasta / "attributes" / nome).read_bytes())


def _marca(xml):
    """O texto da marca como o Tekla o compõe: um espaço entre os pedaços, menos depois de `BackSpace`."""
    texto = ""
    for pedaco in re.findall(r"<MarkPart[^>]*>(.*?)</MarkPart>", xml):
        if pedaco == "<BackSpace/>":
            texto = texto.rstrip() + "\0"
            continue
        valor = re.search(r"<UserText>([^<]*)<|subType=\"(\d+)\"", pedaco)
        texto += ("" if not texto or texto.endswith("\0") else " ") + (valor[1] or f"[{valor[2]}]")
    return texto.replace("\0", "").encode("cp1252").decode("utf-8")


def test_gera_sem_mexer_no_ambiente_e_tudo_o_que_e_citado_existe(ambiente, tmp_path):
    antes = {p: p.read_bytes() for p in ambiente.rglob("*") if p.is_file()}
    r = tc.gerar(ambiente, tmp_path / "saida")
    assert r.ausentes == {}
    assert all(p.name.startswith("ESTRUCTO") or p.name == tc.LEIA_ME for p in r.arquivos)
    assert {p: p.read_bytes() for p in ambiente.rglob("*") if p.is_file()} == antes
    pasta = tmp_path / "saida" / "attributes"
    for nome in ("ESTRUCTO_VIGA", "ESTRUCTO_PILAR"):
        cud = _ler(tmp_path / "saida", f"{nome}.cud")
        assert (pasta / (cud.valor("dl.layout").strip('"') + ".lay")).is_file()
        # frente e corte ligados; planta, ponta e 3D desligados
        assert cud.valor("dv.aDrawingViews") == f'"1,2,VISTA 1,{nome},2,0,VISTA 2,{nome},5,0,,{nome},7,2,,{nome}_CORTE,16,0,,{nome},"'
        for vista in (nome, f"{nome}_CORTE"):
            regras = _ler(tmp_path / "saida", f"{vista}.vi").valor("ViewDimensioning.aDimensioningPlugins").strip('",').split(",,")
            for tipo, regra in (x.split(",") for x in regras):
                xml = (pasta / f"{regra}.{ {'albl_AddShapeDimensions': 'ShapeDimXml', 'albl_AddOverallDimensions': 'OverallDimXml'}[tipo]}")
                citadas = set(re.findall(r"<dimProperties\w+>([^<]*)<", xml.read_text(encoding="utf-8")))
                assert len(citadas) == 1 and (pasta / f"{citadas.pop()}.dim").is_file()
    for nome in (tc.FERRO_LONGO, tc.ESTRIBO):
        xml = (pasta / f"{nome}.{tc._REBATIDA}").read_text(encoding="utf-8")
        assert "15.ø;;;2;;;15.C=;;;23;;;4.2.0.0.2" in xml and "<bMark1>" in xml
        assert (pasta / (re.search(r"<textMark1>(\w+)<", xml)[1] + ".drtxt")).is_file()
    with pytest.raises(ValueError):
        tc.gerar(ambiente, ambiente / "Concrete")


def test_armadura_como_na_prancha(ambiente, tmp_path):
    """À mão: a chamada da prancha é «2 N1 ø 10 C=225»: quantidade, nome, ø, bitola e comprimento em cm, junto do «C=»."""
    tc.gerar(ambiente, tmp_path)
    for vista, representa, quantas in (("ESTRUCTO_VIGA.vi", "0", "5"), ("ESTRUCTO_PILAR_CORTE.vi", "2", "1")):
        a = _ler(tmp_path, vista)
        assert (a.valor("vrebar.BarAttr.representation"), a.valor("vrebar.BarAttr.visibility_in_groups")) == (representa, quantas)
        assert a.valor("vrebar.BarAttr.line_colour") == "163" and a.valor("vrm.frame_type") == "0"
        for k in (1, 2):
            xml = a.valor(f"vrm.ContentString{k}")
            assert _marca(xml) == "[41] [35] ø [37] C=[40]"
            assert re.search(r'subType="40"><Format font="RomanD" unit="2"', xml) and re.search(r'>Ã¸<Format font="ISOCPEUR"', xml)
            # na folha impressa em 28/12/2026 o nome e o comprimento saíram vazios: o Tekla os procura por `name`, não só pelo `subType`
            assert 'name="NAME" value="" subType="35"' in xml and 'name="LENGTH" value="" subType="40"' in xml
        # dois grupos iguais juntos: «2 x 2 N1 ø 10 C=275» (sem isto saiu «22 ø 10», que se lê 22 barras)
        assert re.findall(r'MergeElement subType="(\d+)"(?: \w+="([^"]*)")?', a.valor("vrm.ContentString3")) == \
            [("53", "%NUMBER% x"), ("54", ""), ("56", " + ")]
    assert _marca(_ler(tmp_path, "ESTRUCTO_ESTRIBO.rdim").valor("PrefixMark.ContentString4")) == "[35] C/[45]"
    gd = _ler(tmp_path, "ESTRUCTO_FORMAS.gd")                          # a fôrma não tem armadura
    assert (gd.valor("drebar.BarAttr.visibility"), gd.valor("drebar_mark.create")) == ("1", "0")


def test_titulos_com_4_mm_e_escalas_da_prancha(ambiente, tmp_path):
    tc.gerar(ambiente, tmp_path)
    viga, corte = _ler(tmp_path, "ESTRUCTO_VIGA.vi"), _ler(tmp_path, "ESTRUCTO_VIGA_CORTE.vi")
    # «V1» com 4 mm na pena de título; «Corte A» com 3,4 mm na pena de texto, como na folha das vigas
    for xml, cor, altura in ((viga.valor("vpm.ContentString1"), "162", "4.000"), (corte.valor("ViewLabelMarkA1.ContentString"), "153", "3.400")):
        assert set(re.findall(r'color="(\d+)" height="([\d.]+)"', xml)) == {(cor, altura)}
    assert (viga.valor("vpm.create"), corte.valor("vpm.create")) == ("1", "0")
    assert (viga.valor("view_scale"), corte.valor("view_scale")) == ("50.000000", "25.000000")
    assert _ler(tmp_path, "ESTRUCTO_FORMAS.gd").valor("dgrid.text_height") == "4.000000"


def test_cotas_em_cm(ambiente, tmp_path):
    """Detalhe sem casa decimal; fôrma com uma casa quando a medida não é inteira (12/2026). Tique de 1,5 mm: 1,5 / 1,697 = 0,883883."""
    tc.gerar(ambiente, tmp_path)
    for nome, p, formato, precisao in (("ESTRUCTO_CONCRETO.dim", "", "0", "1"), ("ESTRUCTO_VIGA.cud", "dd.", "0", "1"),
                                       ("ESTRUCTO_FORMAS.gd", "dd.", "1", "10")):
        a = _ler(tmp_path, nome)
        assert [a.valor(p + k) for k in ("dim_units", "dim_format", "dim_precision", "dim_text_height", "dim_arrow_height")] == \
            ["2", formato, precisao, "2.000000", "0.883883"]


def test_nivel_do_pilar_em_metros(ambiente, tmp_path):
    tc.gerar(ambiente, tmp_path)
    a = _ler(tmp_path, "ESTRUCTO_NIVEIS.dim")
    assert [a.valor(k) for k in ("dim_units", "dim_format", "dim_precision")] == ["3", "4", "100"]


def test_chamada_do_estribo_longe_da_medida_do_trecho(ambiente, tmp_path):
    """No corte 1:25, a -100 mm (4 mm no papel) a chamada cobria o «15» do trecho; a -200 mm (8 mm) saiu livre na folha de 28/12/2026."""
    tc.gerar(ambiente, tmp_path)
    estribo, barra = ((tmp_path / f"attributes/{n}.{tc._REBATIDA}").read_text(encoding="utf-8") for n in (tc.ESTRIBO, tc.FERRO_LONGO))
    assert "<bMark1><Millimeters>-200</Millimeters></bMark1>" in estribo and "<bMark1>9</bMark1>" in barra


def test_linhas_da_mesma_bitola_se_juntam_no_resumo():
    """Impresso em 28/12/2026: com o campo somado ordenando, N1 e N2 de 10 mm saíram em duas linhas, 6 m e 9 m, em vez de 15 m."""
    campos = re.findall(r"sortdirection = (\w+);.*?oncombine = (\w+);", tf.tabela(), re.DOTALL)
    assert len(campos) > 10 and {s: o for o, s in campos} == {"NONE": "ASCENDING", "SUM": "NONE"}


def test_penas_dos_ferros(ambiente, tmp_path):
    tc.gerar(ambiente, tmp_path)
    xml = (tmp_path / "attributes/ESTRUCTO_A1.PdfPrintOptions.xml").read_text(encoding="utf-8")
    assert dict(re.findall(r'Color="(\d+)" Pen="(\d+)"', xml)) == {"153": "2", "155": "1", "160": "4", "162": "6", "163": "3"}


def test_layers_do_escritorio_no_dwg(ambiente, tmp_path):
    tc.gerar(ambiente, tmp_path)
    dados = Path(td.__file__).parents[1] / "desenho/dados"
    for nome, arq in (("ESTRUCTO_ARMACAO", "layers-escritorio-armaduras.json"), ("ESTRUCTO_FORMAS", "layers-escritorio.json")):
        existem = {q["nome"] for q in json.loads((dados / arq).read_text(encoding="utf-8"))["layers"]}
        xml = (tmp_path / f"attributes/{nome}.dwgsetting").read_text(encoding="utf-8")
        dentro = unescape(re.search(r"<LayerRules>(.*)</LayerRules>", xml, re.DOTALL)[1])
        layers = re.findall(r'LayerName="([^"]*)"', dentro)
        objetos = re.findall(r'ObjectType="([^"]*)"', dentro)
        assert set(layers) <= existem and len(layers) == len(objetos)
        assert objetos[-1] == "DrawingObject" and "DrawingObject" not in objetos[:-1]      # a geral por último, senão pega tudo
        assert "<Preferences />" in xml
    onde = {objeto: layer for objeto, _parte, layer in tc.LAYERS[tc.ARMACAO]}
    # como na folha das vigas: barra no lugar em FERROLONG, barra rebatida (linhas) em FERRO, cotas, chamadas e «Corte A» em TEXTARM
    assert [onde[k] for k in ("ReinforcementBase", "GraphicObject", "DimensionBase", "MarkBase", "ViewLabel")] == \
        ["FERROLONG", "FERRO", "TEXTARM", "TEXTARM", "TEXTARM"]


# --- tabela de ferros ------------------------------------------------------------------------------------------------------------

def _blocos(texto, recuo):
    e = " " * recuo
    return re.findall(rf"^{e}(\w+) _tmp_\d+\n{e}\{{\n(.*?)\n{e}\}};", texto, re.MULTILINE | re.DOTALL)


def _montar(valores):
    """A tabela como o Tekla a monta: (traços horizontais, verticais, textos), em mm, `y` para baixo a partir do topo."""
    y0, tracos, textos = 0.0, [], []
    for _t, fila in _blocos(tf.tabela(), 4):
        nome, altura = re.search(r'name = "(\w+)"', fila)[1], float(re.search(r"height = ([\d.]+)", fila)[1])
        for linha in valores.get(nome, [{}]):
            y0 += altura
            for tipo, corpo in _blocos(fila, 8):
                k = dict(re.findall(r"(\w+) = (.*);", corpo))
                if tipo == "lineorarc":
                    tracos.append((float(k["x1"]), y0 - float(k["y1"]), float(k["x2"]), y0 - float(k["y2"])))
                elif k.get("visibility") != "FALSE":
                    h = float(k["fontsize"])
                    if tipo == "text":
                        t = k["string"].strip('"')
                        meio, y = float(k["x1"]) + largura_do_texto(t, h) / 2, float(k["y1"])
                    else:
                        t = linha.get(k["name"].strip('"'), "")
                        x, y = map(float, k["location"].strip("()").split(","))
                        campo = float(k["length"]) * h * 0.848
                        w = largura_do_texto(t, h)
                        meio = x + {"LEFT": w / 2, "CENTERED": campo / 2, "RIGHT": campo - w / 2}[k["justify"]]
                    textos.append((t, meio, y0 - y, h))
    return tracos, textos


def _cobertura(tracos):
    """Os pontos de 0,5 em 0,5 mm cobertos por algum traço, para comparar desenhos partidos em pedaços diferentes."""
    pontos = set()
    for x1, y1, x2, y2 in tracos:
        n = max(1, round(math.hypot(x2 - x1, y2 - y1) / 0.05))
        pontos |= {(round((x1 + (x2 - x1) * i / n) * 2), round((y1 + (y2 - y1) * i / n) * 2)) for i in range(n + 1)}
    return pontos


def test_tabela_igual_a_do_estructo():
    """O mesmo exemplo desenhado pela tabela aprovada (`tabela_aco`) e montado com o arquivo do Tekla."""
    posicoes = [fe.Posicao("V1", 1, "50A", 10.0, 2, 225), fe.Posicao("V1", 2, "50A", 10.0, 3, 318), fe.Posicao("V1", 3, "60A", 5.0, 16, 127)]
    linhas, resumo = fe.tabela_ferros(posicoes), fe.resumo_aco(posicoes)
    d = ta.desenho([("V1", linhas)], resumo, (0.0, 0.0), 1000.0)
    acos = ta._ordem_aco(fe.Resumo(tuple(ta.linhas_resumo(resumo)), resumo.total_por_aco, resumo.perdas))
    tracos, textos = _montar({
        "ELEMENTO": [{"E_NOME": "V1"}],
        "FERROS": [{f"F_{i}": str(v) for i, v in enumerate((q.aco, q.pos, q.bitola, q.quantidade, q.comprimento_unit_cm,
                                                           q.comprimento_total_cm))} for q in linhas],
        "RESUMO": [{f"R_{i}": str(v) for i, v in enumerate((q.aco, q.bitola, round(q.comprimento_m), round(q.peso_kgf)))}
                   for q in ta.linhas_resumo(resumo)],
        "PESO_TOTAL": [{"PT_ACO": a, "PT_PESO": str(round(resumo.total_por_aco[a]))} for a in acos]})
    esperados = [(*p.pontos[0], *p.pontos[1]) for p in d.linhas]
    nossa, dele = _cobertura(tracos), _cobertura([(a, -b, c, -e) for a, b, c, e in esperados])
    assert nossa == dele
    # os textos soltos, menos os do «Peso Total», que lá são uma frase só
    la = sorted((str(t.texto), round(t.pontos[0][0], 1), round(-t.pontos[0][1], 1)) for t in d.textos if "Peso" not in t.texto and "kgf" not in t.texto)
    aqui = sorted((t, x, y) for t, x, y, _h in textos if t not in ("Peso Total", "=", "kgf"))
    aqui = [q for q in aqui if q[2] < min(y for t, _x, y, _h in textos if t == "Peso Total") - 0.01]
    assert [q[0] for q in aqui] == [q[0] for q in la]
    for (_t, x, y), (_u, xe, ye) in zip(aqui, la):
        assert (x, y) == (pytest.approx(xe, abs=0.15), pytest.approx(ye, abs=0.1))


def _calcular(formula, **campos):
    """As funções do Tekla usadas nas fórmulas: `find` conta do zero e dá -1 sem achar; `round` arredonda ao múltiplo."""
    formula = formula.replace("\\n", " ")
    while " endif" in formula:                                         # de dentro para fora
        formula = re.sub(r"if \(((?:(?!\bif \().)*?)\) then\s+((?:(?!\bif \().)*?)\s+else\s+((?:(?!\bif \().)*?)\s+endif",
                         lambda m: f"(({m[2]}) if_ ({m[1].replace('&&', ' and ')}) else_ ({m[3]}))", formula)
    formula = formula.replace("if_", "if").replace("else_", "else")
    return eval(formula, {"GetValue": lambda c: campos[c.replace(".", "__")], "find": lambda t, p: t.find(p), "length": len, "pow": pow,
                          "mid": lambda t, i, n: t[i:i + n], "round": lambda v, p: math.floor(v / p + 0.5) * p})


def test_formulas_da_tabela():
    """À mão: 6 estribos N3 ø 5 de 1.273 mm em 2 vigas iguais. Unitário 127 cm; 12 barras; 12 x 127 = 1.524 cm. A barra de 5 mm pesa
    7850 x π x 0,005² / 4 = 0,154134 kg/m: 15,24 x 0,154134 = 2,3490 kg, e com 7,5 % de perdas 2,5252 kg."""
    barra = dict(NAME="N3", REBAR_POS="N31", GRADE="CA-60", SIZE="5", NUMBER=6, PART__CAST_UNIT__MODEL_TOTAL=2, LENGTH=1273.0, DIAMETER_ACTUAL=5.0)
    aco, pos, bitola, quantas, unitario, total = (_calcular(q[0], **barra) for q in tf.POR_POSICAO)
    assert (aco, pos, bitola, quantas, unitario, total) == ("60A", "3", "5", 12, 1270, 15240)
    assert _calcular(tf.PESO, **barra) == pytest.approx(2.5252, abs=1e-4)


@pytest.mark.parametrize("nome, do_tekla, sai, algarismos", [
    ("N7", "N71", "7", 1), ("N12", "N121", "12", 2), ("ARMADURA", "4", "4", 1), ("NEGATIVO", "10", "10", 2),
    ("NEG", "5", "5", 1), ("NERV", "6", "6", 1), ("N1A", "8", "8", 1), ("N", "9", "9", 1)])
def test_posicao_pelo_nome_da_barra(nome, do_tekla, sai, algarismos):
    assert _calcular(tf.POSICAO, NAME=nome, REBAR_POS=do_tekla) == sai
    assert _calcular(tf.ALGARISMOS, NAME=nome, REBAR_POS=do_tekla) == algarismos


@pytest.mark.parametrize("no_tekla, sai, ordem", [("CA-50", "50A", 1), ("CA50", "50A", 1), ("CA-50-A", "50A", 1), ("CA-60", "60A", 0),
                                                  ("CA60", "60A", 0), ("CA-25", "CA-25", 1), ("Undefined", "Undefined", 1), ("CP150RB", "CP150RB", 1)])
def test_aco_da_barra(no_tekla, sai, ordem):
    assert _calcular(tf.ACO, GRADE=no_tekla) == sai
    assert _calcular(tf.ORDEM_DO_ACO, GRADE=no_tekla) == ordem          # o Tekla põe em ordem crescente: 60A antes de 50A


def test_linha_do_peso_total():
    """A faixa do peso total: a ordem é o primeiro campo, e os textos começam e acabam onde a prancha os põe."""
    fila = next(c for _t, c in _blocos(tf.tabela(), 4) if 'name = "PESO_TOTAL"' in c)
    assert re.findall(r'name = "(PT_\w+)"', fila) == ["PT_ORDEM", "PT_ACO", "PT_PESO"]
    _tr, textos = _montar({"PESO_TOTAL": [{"PT_ACO": "60A", "PT_PESO": "3"}]})
    faixa = {t: (meio - largura_do_texto(t, h) / 2, meio + largura_do_texto(t, h) / 2) for t, meio, _y, h in textos[-5:]}
    # campo de largura fixa da prancha: letra de 0,78 x 2,5 = 1,95 mm; «60A» acaba em 2,93 + 21 x 1,95 = 43,88, e o peso, em 76,57 + 8 x 1,95 = 92,17
    assert (faixa["Peso Total"][0], faixa["60A"][1], faixa["3"][1]) == (pytest.approx(2.93, abs=0.01), pytest.approx(43.88, abs=0.02),
                                                                       pytest.approx(92.17, abs=0.02))


def test_leia_me_cita_o_que_a_pasta_tem(ambiente, tmp_path):
    r = tc.gerar(ambiente, tmp_path)
    nomes = {p.name.split(".")[0] for p in r.arquivos}
    assert set(re.findall(r"ESTRUCTO_\w+", tc.leia_me())) <= nomes


def test_leia_me_avisa_o_que_nao_foi_testado():
    texto = tc.leia_me()
    for aviso in ("AINDA SEM TESTE NA FOLHA", "comprimento variável e peças iguais", "sem o contorno do concreto"):
        assert aviso in texto
