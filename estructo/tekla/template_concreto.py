"""Template de desenho do Tekla no estilo das pranchas de concreto do Estructo (TK.7c, continuação da TK.7 metálica).

Mesmo caminho de `template_desenho`: lê os arquivos do ambiente **instalado no computador de quem usa**, troca só as chaves do
estilo e grava com outro nome. Nenhum arquivo da Trimble fica no repositório, e nada é gravado na instalação do Tekla. Sem Qt.

Armação de viga e pilar (`.cud`, com elevação e corte), fôrmas e fundação (`.gd`), cotas em cm, tabela de ferros (`template_ferros`),
penas, layers do DWG e as opções da barra rebatida e da distribuição de estribos, que o Tekla põe a pedido.
"""
from __future__ import annotations

import re
from html import escape
from pathlib import Path

from estructo.aplicacoes import viga_desenho as vd
from estructo.desenho import estilos_cota
from estructo.desenho.titulos import TITULO_DETALHE_MM
from estructo.tekla import template_desenho as td
from estructo.tekla import template_ferros as tf
from estructo.tekla.template_desenho import FERRO, FERROLONG, PRETO, SEM_IMPRIMIR, TEXTO_MM, TITULO, Atributos

NOME = f"{td.NOME}_CONCRETO"
VIGA, VIGA_CORTE, PILAR, PILAR_CORTE, NIVEIS = (f"{td.NOME}_{x}" for x in ("VIGA", "VIGA_CORTE", "PILAR", "PILAR_CORTE", "NIVEIS"))
FORMAS, FUNDACAO, ARMACAO = (f"{td.NOME}_{x}" for x in ("FORMAS", "FUNDACAO", "ARMACAO"))
FERRO_LONGO, ESTRIBO = f"{td.NOME}_BARRA", f"{td.NOME}_ESTRIBO"

TITULO_DO_CORTE_MM = round(10 * vd.T_CORTE, 1)                             # «Corte A», em pena de texto

CENTIMETRO, INTEIRO, UM_INTEIRO = 2, 0, 1
METRO, DUAS_CASAS, UM_CENTESIMO = 3, 4, 100
VISIVEL, ESCONDIDA = 0, 1
UMA_LINHA, CHEIA = 0, 2                  # no arquivo, `ReinforcementRepresentationTypes` menos 1
TODAS, UMA_NO_MEIO = 1, 5                # `visibility_in_groups`
SEM_SIMBOLO = 1
LIGADA, DESLIGADA = 2, 0                 # vistas em `dv.aDrawingViews`
FRENTE, CORTE = "1", "7"
SEM_MOLDURA, CIRCULO = 0, 4

# elementos da marca da armadura (`subType`) e a letra: o ø da RomanD sai sem a barra no PDF
NOME_DA_PECA, NOME_DA_BARRA, BITOLA, COMPRIMENTO, QUANTIDADE, ESPACAMENTO = 25, 35, 37, 40, 41, 45
EM_CM = {COMPRIMENTO, ESPACAMENTO}
NOME_DO_ELEMENTO = {NOME_DA_PECA: "NAME", NOME_DA_BARRA: "NAME", COMPRIMENTO: "LENGTH", ESPACAMENTO: "CC"}    # sem ele, o valor sai vazio
DIAMETRO = "ø"
OUTRA_LINHA = object()
JUNTO = object()                         # tira o espaço que o Tekla põe entre dois pedaços da marca

DIFERENCAS = (
    "o carimbo é o do ambiente do Tekla",
    "o título da viga e do pilar traz só o nome; as medidas da seção ficam nas cotas do corte",
    "o Tekla marca cada barra ou grupo no próprio lugar; a barra rebatida e a distribuição dos estribos são postas à mão",
    "de cada grupo aparece uma barra só na elevação, a do meio, também nas longitudinais",
    "no corte a chamada é a completa (2 N1 ø 10 C=225), e as barras cortadas saem com a bitola real, na cor do estribo",
    "dois grupos iguais, um atrás do outro (as duas faces do pilar), saem numa chamada só, com «2 x» na frente",
    "com peças iguais, a chamada conta as barras de uma peça e a tabela conta as de todas",
    "o grupo de barras de comprimento variável entra na tabela numa linha só",
    "o pilar tem as cotas de nível da base e do topo, sem as do nível das vigas",
    "o corte sai sem a hachura do concreto",
    "na elevação da viga os vizinhos aparecem só pelo contorno, sem a linha de quebra; na do pilar não aparecem",
    "a elevação do pilar sai sem o contorno do concreto, como na prancha",
    "a chamada do estribo cruza a barra de cima e o contorno na elevação da viga, e as do corte do pilar passam sobre a cota: afaste à mão",
    "a linha de chamada da cota começa a 1 mm da peça também na armação (na prancha, 2 mm)",
    "no DWG o Tekla separa por tipo de objeto: o título da peça sai na TEXTARM, e pilares, lajes e sapatas saem na layer das vigas",
    "no DWG a cor é a do objeto no Tekla",
)


def _utf8(texto: str) -> str:
    """O conteúdo das marcas é UTF-8 dentro de um arquivo cp1252: o «ø» vira os dois bytes dele."""
    return texto.encode("utf-8").decode("cp1252")


def chamada(*partes, cor: int = PRETO, altura: float = TEXTO_MM) -> str:
    """Conteúdo de marca: texto fixo, `subType` de um elemento, `JUNTO` ou `OUTRA_LINHA`. O Tekla separa os pedaços com um espaço."""
    xml = ""
    for p in partes:
        if p is JUNTO:
            dentro = "<BackSpace/>"
        elif p is OUTRA_LINHA:
            dentro = "<LineFeed/>"
        else:
            fonte = td.FONTE_DOS_FUROS if p == DIAMETRO else td.FONTE
            unidade = f' unit="{CENTIMETRO}" format="1"' if p in EM_CM else ""
            f = f'<Format font="{fonte}"{unidade} color="{cor}" height="{altura:.3f}" hidden="0" override="1"/>'
            dentro = f"<UserText>{_utf8(p)}{f}</UserText>" if isinstance(p, str) else \
                f'<Element name="{NOME_DO_ELEMENTO.get(p, "")}" value="" subType="{p}">{f}</Element>'
        xml += f'<MarkPart groupid="0">{dentro}</MarkPart>'
    return f'<?xml version="1.0" encoding="UTF-8" standalone="no"?><!DOCTYPE Mark><Mark>{xml}</Mark>'


def juntadas(cor: int = PRETO, altura: float = TEXTO_MM) -> str:
    """Conteúdo da marca que o Tekla faz de grupos iguais, um atrás do outro: «2 x » antes da chamada de um deles."""
    f = f'<Format font="{td.FONTE}" color="{cor}" height="{altura:.3f}" hidden="0" override="1"/>'
    partes = ('subType="53" BlockPrefixMulti="%NUMBER% x" BlockPrefixSingle=""', 'subType="54"', 'subType="56" BlockSeparator=" + "')
    xml = "".join(f'<MarkPart groupid="0"><MergeElement {p}>{f}</MergeElement></MarkPart>' for p in partes)
    return f'<?xml version="1.0" encoding="UTF-8" standalone="no"?><!DOCTYPE Mark><Mark>{xml}</Mark>'


BARRA = (QUANTIDADE, NOME_DA_BARRA, DIAMETRO, BITOLA, "C=", JUNTO, COMPRIMENTO)             # «2 N1 ø 10 C=225»
FAIXA = (NOME_DA_BARRA, "C/", JUNTO, ESPACAMENTO)                                           # «N3 C/22»


def _cotas(a: Atributos, estilo: estilos_cota.EstiloCota, p: str = "") -> None:
    """A cota em cm. Os dois estilos de concreto têm o mesmo tique e a mesma altura de texto da cota metálica."""
    td._cotas(a, p)
    a.por(p + "dim_units", CENTIMETRO)
    a.por(p + "dim_format", td.UMA_CASA_SE_HOUVER if estilo.casa_se_fracionaria else INTEIRO)
    a.por(p + "dim_precision", td.UM_DECIMO if estilo.casa_se_fracionaria else UM_INTEIRO)
    a.por(p + "dimpl.dim_freepl_min", estilo.afastamento_linha_mm)
    if p:
        a.por(p + "dim_type_x", td.RELATIVA)


def _concreto(a: Atributos, peca: str, vizinha: str, ocultas: int) -> None:
    td._pecas(a, peca, vizinha)
    a.por(f"{peca}.draw_as", td.CONTORNO)
    for p in (peca, vizinha):
        a.por(f"{p}.draw_hidden", ocultas)
        a.por(f"{p}.draw_own", ocultas)


def _armadura(a: Atributos, barra: str, marca: str, corte: bool) -> None:
    b = f"{barra}.BarAttr."
    for chave, valor in (("visibility", VISIVEL), ("representation", CHEIA if corte else UMA_LINHA), ("straight_symbol", SEM_SIMBOLO),
                         ("hooked_symbol", SEM_SIMBOLO), ("visibility_in_groups", TODAS if corte else UMA_NO_MEIO),
                         ("line_colour", FERROLONG), ("line_type", td.CONTINUA), ("HiddenLineColour", FERROLONG),
                         ("HiddenLineType", td.CONTINUA)):
        a.por(b + chave, valor)
    a.por(f"{barra}.MeshAttr.line_colour", FERRO)
    for chave, valor in (("create", 1), ("in_all_views", 1), ("frame_type", SEM_MOLDURA), ("MergeMarks", 0)):
        a.por(f"{marca}.{chave}", valor)
    for k in (1, 2):                                                       # a barra solta e o grupo
        a.por(f"{marca}.ContentString{k}", chamada(*BARRA))
    a.por(f"{marca}.ContentString3", juntadas())


def _titulo_da_peca(a: Atributos, p: str, aparece: bool) -> None:
    a.por(f"{p}.create", int(aparece))
    a.por(f"{p}.frame_type", SEM_MOLDURA)
    # as linhas em branco levantam o título: o Tekla o encosta na peça, por cima das chamadas dos ferros
    a.por(f"{p}.ContentString1", chamada(NOME_DA_PECA, OUTRA_LINHA, " ", OUTRA_LINHA, " ", cor=TITULO, altura=TITULO_DETALHE_MM))
    a.por(f"{p}.ContentString2", "")


def _rotulos(a: Atributos, corte: bool) -> None:
    textos = ([td.conteudo("Corte", " ", td.NOME_DO_CORTE, altura=TITULO_DO_CORTE_MM)] if corte else []) + \
        [td.conteudo("ESCALA", " ", td.ESCALA)]
    for k in range(1, 6):
        texto = textos[k - 1] if k <= len(textos) else ""
        a.por(f"aViewLabelMarkA{k}", "<< Mark >>" if texto else "")
        a.por(f"ViewLabelMarkA{k}.ContentString", texto)


def _vista(a: Atributos, nome: str, corte: bool, regra: str = NOME) -> None:
    a.por("in_file", nome)
    a.por("StyleName", nome)
    a.por("view_scale", float(vd.S if corte else vd.E))
    _concreto(a, "vp", "vnp", 0)
    _titulo_da_peca(a, "vpm", not corte)
    _armadura(a, "vrebar", "vrm", corte)
    a.por("label_colour", SEM_IMPRIMIR)
    _rotulos(a, corte)
    a.por("ViewDimensioning.in_file", regra)
    a.por("ViewDimensioning.aDimensioningPlugins", REGRAS[regra])


def _armacao(a: Atributos, nome: str, elevacao: str, corte: str) -> None:
    for chave in ("in_file", "out_file", "StyleName"):
        a.por(chave, nome)
    a.por("dl.layout", NOME)
    a.por("dl.view_scales", " ".join(str(e) for e in (vd.E, 75, 100)))
    a.por("dl.cut_scales", " ".join(str(e) for e in (vd.S, vd.E)))
    a.por("dv.main_scale", float(vd.E))
    a.por("dc.cut_scale", float(vd.S))
    for vista in ("top", "back", "bottom"):
        a.por(f"dv.cre_{vista}_view", DESLIGADA)
    a.por("dv.cre_end_views", DESLIGADA)
    vistas = [i.split(",") for i in re.findall(r"\d+,\d+,[^,]*,[^,]*", a.valor("dv.aDrawingViews"))]
    a.por("dv.aDrawingViews", "".join(
        ",".join((t, str(LIGADA if t in (FRENTE, CORTE) else DESLIGADA), rotulo, corte if t == CORTE else elevacao)) + ","
        for t, _liga, rotulo, _v in vistas))
    _cotas(a, estilos_cota.DETALHE, "dd.")
    _concreto(a, "dp", "dnp", 0)
    _titulo_da_peca(a, "dpm", True)
    _armadura(a, "drebar", "drmark", False)
    a.por("dc.SectionMark.ViewLabelMarkA1.ContentString",
          td.conteudo("Corte", " ", ("NAME", 81), altura=TITULO_DO_CORTE_MM))
    a.por("dc.SectionMark.ViewLabelMarkA2.ContentString", td.conteudo("ESCALA", " ", td.ESCALA))
    a.por("dc.SectionMark.ViewLabelMarkSymbolColor", SEM_IMPRIMIR)


def _planta(a: Atributos, nome: str) -> None:
    for chave in ("in_file", "out_file", "description", "StyleName"):
        a.por(chave, nome)
    a.por("dl.layout", FOLHA_DO_AMBIENTE)
    a.por("dview.main_scale", float(vd.E))
    _cotas(a, estilos_cota.FORMA, "dd.")
    _concreto(a, "dp", "dnpart", 1)
    for p in ("dp", "dnpart"):
        for tipo in ("beam", "plate", "polygon"):                          # o ponto de referência do Tekla não vai à prancha
            a.por(f"{p}.rl_main_{tipo}", 0)
    a.por("dpm.create", 1)
    a.por("dpm.frame_type", SEM_MOLDURA)
    a.por("dpm.in_all_views", td.MARCA_EM_TODA_VISTA)
    a.por("dpm.OutOfPlane", 1)
    a.por("dpm.ContentString1", td.conteudo(("NAME", NOME_DA_PECA), " ", td.PERFIL))
    a.por("dpm.ContentString2", "")
    a.por("drebar.BarAttr.visibility", ESCONDIDA)
    a.por("drebar.MeshAttr.visibility", ESCONDIDA)
    a.por("drebar_mark.create", 0)
    a.por("dview.label_colour", SEM_IMPRIMIR)
    a.por("dgrid.line_type", td.TRACO_PONTO)
    a.por("dgrid.text_height", TITULO_DETALHE_MM)
    a.por("dgrid.text_frame", CIRCULO)


def _dimensao(a: Atributos, nome: str, cota: bool = True) -> None:
    a.por("in_file", nome)
    a.por("out_file", nome)
    if cota:
        _cotas(a, estilos_cota.DETALHE)


def _niveis(a: Atributos) -> None:
    """A cota de nível do pilar, em metros com duas casas."""
    _dimensao(a, NIVEIS, cota=False)
    for chave, valor in (("dim_units", METRO), ("dim_format", DUAS_CASAS), ("dim_precision", UM_CENTESIMO)):
        a.por(chave, valor)


def _regra(a: Atributos, nome: str) -> None:
    a.por("in_file", nome)
    a.por("out_file", nome)
    a.por("aDimensioningPlugins", REGRAS[nome])


def _distribuicao(a: Atributos) -> None:
    """A linha de distribuição dos estribos, posta a pedido no grupo: «N3 C/22» na faixa."""
    _dimensao(a, ESTRIBO)
    a.por("aPrefix", "<< Mark >>")
    for k in (1, 2, 3, 4):
        a.por(f"PrefixMark.ContentString{k}", chamada(*FAIXA))


def _texto(a: Atributos) -> None:
    _dimensao(a, NOME, cota=False)
    a.por("height", TEXTO_MM)


def _dim_xml(xml: str, nome: str, cota: str) -> str:
    """A regra de cotagem do ambiente com o nosso nome e o nosso estilo de cota."""
    xml = re.sub(r'(<rule name=")[^"]*"', rf'\g<1>{nome}"', xml)
    return re.sub(r"(<dimProperties(?:Horizontal|Vertical)>)[^<]*<", rf"\g<1>{cota}<", xml)


def rebatida(xml: str, longe: float | None = None) -> str:
    """As opções da barra rebatida, com a marca do Estructo e as medidas de cada trecho. Itens da marca: 5 quantidade, 0 nome,
    15 texto, 2 bitola, 23 sem espaço, 4 comprimento (em cm; o último número, 2, pede o comprimento da tabela, e o 0 dava a soma
    dos trechos: 133 em vez de 129). `longe` (mm no modelo, negativo para baixo) afasta a chamada da medida do trecho."""
    trocas = {"LineColor": "2",                                            # vermelha, a cor 160: ferro, 0,4 mm
              "mark1Items": f"5.0;;;0;;;15.{DIAMETRO};;;2;;;15.C=;;;23;;;4.2.0.0.2", "textMark1": NOME,
              "SegCreate": "0", "SegUnits": "2", "SegTextProp": NOME}
    for chave, valor in trocas.items():
        xml, n = re.subn(rf"<{chave}>[^<]*</{chave}>", f"<{chave}>{valor}</{chave}>", xml)
        if n != 1:
            raise ValueError(f"As opções da barra rebatida do Tekla não têm {chave}.")
    if longe is not None:
        xml, n = re.subn(r"<bMark1>.*?</bMark1>", f"<bMark1><Millimeters>{longe:g}</Millimeters></bMark1>", xml, flags=re.DOTALL)
        if n != 1:
            raise ValueError("As opções da barra rebatida do Tekla não têm bMark1.")
    return xml


# objeto do desenho do Tekla, parte dele (`GroupingStyle`) e a layer do escritório; vale a primeira linha que serve
LAYERS = {
    ARMACAO: (("ReinforcementBase", "All", "FERROLONG"), ("DimensionBase", "All", "TEXTARM"), ("ViewLabel", "All", "TEXTARM"),
              ("GraphicObject", "All", "FERRO"), ("Text", "All", "TEXTARM"),           # a barra rebatida é feita de linhas e textos
              ("SectionMarkBase", "All", "INDICACAO"), ("MarkBase", "All", "TEXTARM"), ("Part", "SectionFills", "HACHURA"),
              ("Part", "Fills", "HACHURA"), ("Part", "All", "TEXTARM"), ("DrawingObject", "All", "0")),
    FORMAS: (("GridLine", "Text", "TITEIXOS"), ("GridLine", "All", "EIXOS"), ("DimensionBase", "All", "COTAS"),
             ("ViewLabel", "All", "TITULOS"), ("SectionMarkBase", "All", "LINCORTES"), ("MarkBase", "All", "NOMEVIGA"),
             ("Part", "SectionFills", "HACHURA"), ("Part", "Fills", "HACHURA"), ("Part", "All", "VIGAS"), ("DrawingObject", "All", "0")),
}


def layers_do_dwg(xml: str, regras) -> str:
    """As opções de exportação do ambiente com as nossas layers. As regras são um XML dentro de um texto do outro."""
    linhas = "\n".join(
        '    <MappingRule>\n      <Setting IncludeInExport="true" Color="AsTSObject" LineStyle="AsTSObject" LineWeight="AsTSObject" '
        f'PaperSpace="false" LayerName="{layer}" />\n      <Filter ObjectType="{objeto}" FilterName="" GroupingStyle="{parte}" />\n    </MappingRule>'
        for objeto, parte, layer in regras)
    novo = ('<?xml version="1.0" encoding="utf-16"?>\n<ObjectMappingRules xmlns:xsd="http://www.w3.org/2001/XMLSchema" '
            'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">\n  <LayerTemplate />\n  <Version>1.0</Version>\n  <MappingRules>\n'
            f"{linhas}\n  </MappingRules>\n</ObjectMappingRules>")
    xml, n = re.subn(r"<LayerRules>.*?</LayerRules>", lambda _m: f"<LayerRules>{escape(novo, quote=False)}</LayerRules>", xml, flags=re.DOTALL)
    if n != 1:
        raise ValueError("As opções de exportação do Tekla não têm as regras de layers.")
    return xml


_AMB, _GER = "Concrete/drawing_settings", "General/drawing_settings"
FOLHA_DO_AMBIENTE, LISTA_DO_AMBIENTE = "Engenharia", "Lista_pre-fabricado_geral"
REGRAS = {
    NOME: f",albl_AddShapeDimensions,{NOME},,albl_AddOverallDimensions,{NOME},",
    PILAR: f",albl_AddOverallDimensions,{NIVEIS},,albl_AddOverallDimensions,{NOME},",
}
ATRIBUTOS = {
    f"{NOME}.dim": (f"{_AMB}/moldado in-loco.dim", lambda a: _dimensao(a, NOME)),
    f"{NIVEIS}.dim": (f"{_AMB}/moldado in-loco (niveis).dim", _niveis),
    f"{ESTRIBO}.rdim": (f"{_AMB}/Estribos.rdim", _distribuicao),
    f"{NOME}.drtxt": (f"{_AMB}/standard_barra_armadura.drtxt", _texto),
    f"{NOME}.viewdim": (f"{_AMB}/Viga moldada in-loco.viewdim", lambda a: _regra(a, NOME)),
    f"{PILAR}.viewdim": (f"{_AMB}/Pilar moldado in-loco (principal).viewdim", lambda a: _regra(a, PILAR)),
    f"{VIGA}.vi": (f"{_AMB}/Viga moldada in-loco (principal).vi", lambda a: _vista(a, VIGA, False)),
    f"{VIGA_CORTE}.vi": (f"{_AMB}/Viga moldada in-loco (cortes).vi", lambda a: _vista(a, VIGA_CORTE, True)),
    f"{PILAR}.vi": (f"{_AMB}/Pilar moldado in-loco (principal).vi", lambda a: _vista(a, PILAR, False, PILAR)),
    f"{PILAR_CORTE}.vi": (f"{_AMB}/Pilar moldado in-loco (cortes).vi", lambda a: _vista(a, PILAR_CORTE, True)),
    f"{VIGA}.cud": (f"{_AMB}/Viga (moldada in loco).cud", lambda a: _armacao(a, VIGA, VIGA, VIGA_CORTE)),
    f"{PILAR}.cud": (f"{_AMB}/Pilar (moldado in loco).cud", lambda a: _armacao(a, PILAR, PILAR, PILAR_CORTE)),
    f"{FORMAS}.gd": (f"{_AMB}/CONCRETO ARMADO - ARRANJO GERAL.gd", lambda a: _planta(a, FORMAS)),
    f"{FUNDACAO}.gd": (f"{_AMB}/CONCRETO ARMADO - PLANTA DE FUNDACAO.gd", lambda a: _planta(a, FUNDACAO)),
}
_DE_COTA = {                                                               # saída -> (base, nosso nome, estilo de cota)
    f"{NOME}.OverallDimXml": (f"{_AMB}/Viga moldada in-loco.OverallDimXml", NOME, NOME),
    f"{NOME}.ShapeDimXml": (f"{_AMB}/Viga moldada in-loco.ShapeDimXml", NOME, NOME),
    f"{NIVEIS}.OverallDimXml": (f"{_AMB}/Pilar moldado in-loco (niveis).OverallDimXml", NIVEIS, NIVEIS),
}
_REBATIDA = "RebarPulloutPictureAndMarking.RebarPulloutPictureAndMarkingForm.xml"
REBATIDAS = {f"{FERRO_LONGO}.{_REBATIDA}": (f"{_AMB}/standard_barra_principal.{_REBATIDA}", None),
             f"{ESTRIBO}.{_REBATIDA}": (f"{_AMB}/standard_estribos.{_REBATIDA}", -200)}          # a -100 o texto cobria a medida (1:25)
FOLHA, DWG = f"{_AMB}/{FOLHA_DO_AMBIENTE}.lay", f"{_GER}/standard.dwgsetting"
BASES = sorted({b for b, _f in ATRIBUTOS.values()} | {b for b, _n, _c in _DE_COTA.values()} | {b for b, _l in REBATIDAS.values()}
               | {FOLHA, DWG, td.PENAS[1]})
LEIA_ME = "LEIA-ME-CONCRETO.txt"


def gerar(ambiente: Path, destino: Path) -> td.Relatorio:
    """Grava em `destino` a pasta para copiar no modelo: `attributes/` e a tabela de ferros na raiz. `ambiente` é só lido."""
    ambiente, destino = Path(ambiente), Path(destino)
    td.conferir(ambiente, destino, BASES)
    r = td.Relatorio()

    def ler(base: str) -> str:
        return (ambiente / base).read_bytes().decode("utf-8")
    pronto = td.trocados(ambiente, ATRIBUTOS, r)
    textos = {nome: _dim_xml(ler(base), nosso, cota) for nome, (base, nosso, cota) in _DE_COTA.items()}
    textos |= {nome: rebatida(ler(base), longe) for nome, (base, longe) in REBATIDAS.items()}
    textos |= {f"{nome}.dwgsetting": layers_do_dwg(ler(DWG), regras) for nome, regras in LAYERS.items()}
    pronto |= {f"attributes/{nome}": texto.encode("utf-8") for nome, texto in textos.items()}
    pronto[f"attributes/{NOME}.lay"] = td.folha((ambiente / FOLHA).read_bytes(), tf.FERROS, LISTA_DO_AMBIENTE)
    pronto |= td.impressao(ambiente)
    pronto[f"{tf.FERROS}.tpl"] = tf.tabela().replace("\n", "\r\n").encode("cp1252")
    return td.gravar(destino, pronto, LEIA_ME, leia_me(), r)


def leia_me() -> str:
    diferencas = "\n".join(f"   - {x}" for x in DIFERENCAS)
    return f"""TEMPLATE DE DESENHO DO TEKLA NO ESTILO DO ESTRUCTO (concreto)

Use primeiro num modelo de teste. Nada aqui vai na pasta do ambiente do Tekla.

1. Com o modelo fechado, copie a pasta "attributes" e o arquivo {tf.FERROS}.tpl para dentro da pasta do modelo.
2. Abra o modelo. Em Arquivo > Configurações > Opções avançadas, confira:
   - XS_DIMENSION_EXTENSION_LINE_ORIGIN_OFFSET = {estilos_cota.FORMA.afastamento_origem_mm:.1f}
   - XS_BASE_LINE_WIDTH = {td.LINHA_BASE_MM} (a caneta 2 imprime 0,2 mm)
   Feche e abra o modelo se mudar alguma.
3. Nomes. O desenho usa o nome da peça (V1, P1) e o nome da barra (N1, N2, ...).
   - Vigas e pilares enviados pelo Estructo: os nomes já vão certos. Nas lajes, o nome da barra vai com a face («N3 positiva»).
   - Modelo feito no Tekla: ponha V1, P1 no nome da peça e N1, N2 no nome de cada barra. Barra sem esse nome entra na tabela com o
     número de posição do Tekla, e a chamada mostra o nome que ela tiver.
4. Armação de viga: numere, crie o desenho de unidade moldada e carregue {VIGA} nas propriedades.
5. Armação de pilar: o mesmo, com {PILAR}.
6. Fôrmas: no desenho de arranjo geral, carregue {FORMAS}. Na planta de fundação, {FUNDACAO}.
7. A pedido, com o desenho aberto:
   - barra rebatida: selecione a barra na vista, escreva "plugin." no Início rápido e escolha Plugin.Imagem extraída e marcação da
     barra. Clique num ponto dentro da moldura da vista, com o ajuste "qualquer posição" ligado. Dê dois cliques no desenho da barra,
     carregue {FERRO_LONGO} (ou {ESTRIBO} para o estribo) e clique em Modificar;
   - distribuição dos estribos: no comando Adicionar marca de dimensão de armadura, carregue {ESTRIBO}.
8. Impressão em PDF: em Imprimir, carregue {td.NOME}_A1, que traz as espessuras de linha. O papel é A1: numa folha menor, troque
   as dimensões do papel, senão a moldura sai no meio da A1.
9. DWG: na exportação de desenhos, carregue {ARMACAO} nas folhas de armação e {FORMAS} nas de fôrmas. Os nomes das layers são os
   do escritório.

As fontes {td.FONTE} e {td.FONTE_DOS_FUROS} vêm com o AutoCAD. Sem elas no Windows, o Tekla troca a letra.
O peso da tabela usa o diâmetro do catálogo de barras do Tekla e inclui {f"{100 * tf.fe.PERDAS_PADRAO:g}".replace(".", ",")} % de perdas, como no Estructo.

CONFERIDO NO TEKLA 2025 (28/12/2026): viga e pilar, com elevação, corte, tabela de ferros, barra rebatida do estribo e PDF.
AINDA SEM TESTE NA FOLHA: fôrmas, planta de fundação, distribuição dos estribos, {FERRO_LONGO} e DWG.
Também sem teste, e mudam a quantidade de aço: grupo de barras de comprimento variável e peças iguais (a tabela multiplica pelo número
de peças). Nesses casos, confira à mão a quantidade, o comprimento e o peso da tabela.

O QUE SAI DIFERENTE DA PRANCHA DO ESTRUCTO
{diferencas}
"""
