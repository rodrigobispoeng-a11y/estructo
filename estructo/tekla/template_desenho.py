"""Template de desenho do Tekla no estilo das pranchas metálicas do Estructo (TK.7, pedido do Eng. Rodrigo em 28/12/2026).

Gera os arquivos de atributos de desenho do Tekla 2025 (conjuntos, chapas e montagem) a partir dos arquivos do ambiente
**instalado no computador de quem usa**: lê o arquivo de base, troca só as chaves do estilo e grava com outro nome. Nenhum
arquivo da Trimble fica no repositório, e nada é gravado na instalação do Tekla. Sem Qt.

O estilo não é copiado aqui: textos, títulos, espessuras e escalas vêm dos módulos das pranchas metálicas. Os códigos do
Tekla (tipo de cota, traço, representação) são os das enumerações da biblioteca oficial de desenho, `Tekla.Structures.
Drawing` 2025. Conferido no Tekla 2025 em 28/12/2026 (TK.7b); o que sai diferente da prancha está em `DIFERENCAS`.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path

from estructo.aplicacoes import metalica_folha as mf
from estructo.desenho import estilos_cota
from estructo.desenho.cotas_metalica import FOLGA_DA_CHAMADA_MM
from estructo.desenho.saida_folha import ESPESSURA_FERRO_PDF, ESPESSURA_FERROLONG_PDF, ESPESSURA_PADRAO_PDF, ESPESSURA_TITULO_PDF
from estructo.desenho.titulos import TITULO_DETALHE_MM
from estructo.tekla import template_listas as tl

NOME = "ESTRUCTO"
FONTE = tl.FONTE
FONTE_DOS_FUROS = "ISOCPEUR"             # o Ø da RomanD sai no PDF com a barra quase sem traço
TEXTO_MM, TITULO_DO_CORTE_MM = mf.sd.TEXTO_MM, mf.SUBTITULO_MM
ESPESSURA_HACHURA_MM = 0.13
LINHA_BASE_MM = 0.1                      # XS_BASE_LINE_WIDTH do ambiente, lido na tela de impressão: a caneta 2 imprime 0,2 mm

# cores do Tekla (`DrawingColors`)
PRETO, HACHURA, TITULO = 153, 155, 162
FERRO, FERROLONG = 160, 163              # as barras do template do concreto (`template_concreto`)
SEM_IMPRIMIR = 152
INTOCADAS = {0, 150, 151, 152}           # sem cor, fundo, especial e invisível
# `LineTypesEnum`, `Part.Representation`, `Bolt.Representation`, `DimensionTypes`, `DimensionValue*`
CONTINUA, TRACEJADA, TRACO_PONTO = 1, 2, 4
CONTORNO, EXATO = 1, 8
SIMBOLO_POR_DIAMETRO = 8
RELATIVA, RELATIVA_E_ACUMULADA = 1, 3
MARCA_EM_TODA_VISTA = 1                  # 3 é «nenhuma» na tela
SEM_SOLDA, SOLDA_FABRICA_E_OBRA = 0, 3                 # sem enumeração pública: é o valor das vistas de conjunto do ambiente
MILIMETRO, UMA_CASA_SE_HOUVER, UM_DECIMO = 1, 1, 10
TIQUE_A_45 = 1                           # `dimension_arrows.sym`, símbolo 1: traço de (-0,6; -0,6) a (0,6; 0,6)
MEIO_TIQUE_DO_TEKLA = 0.6

DIFERENCAS = (                           # vistas no Tekla em 28/12/2026, no modelo de teste
    "o carimbo é o do ambiente do Tekla",
    "o furo de 21 mm, o único testado, sai com círculo e cruz, e não com o símbolo do quadro do escritório",
    "as listas usam ponto na casa decimal; as cotas usam vírgula",
    "a linha de chamada passa 1,7 mm da linha de cota (na prancha, 1,8 mm)",
    "na folha A4 a peça tem só o quadro do ambiente, sem o título do Estructo",
    "várias peças na mesma folha A1 são arrumadas à mão",
)


@dataclass
class Relatorio:
    arquivos: list[Path] = field(default_factory=list)
    ausentes: dict[str, list[str]] = field(default_factory=dict)       # base -> chaves do estilo que ela não tem


class Atributos:
    """Um arquivo de atributos do Tekla: linhas `chave valor`, em cp1252. Tudo o que não é trocado sai como entrou."""

    def __init__(self, dados: bytes):
        self.linhas = dados.decode("cp1252").replace("\r\n", "\n").split("\n")
        self.onde = {}
        for i, linha in enumerate(self.linhas):
            chave, espaco, _v = linha.partition(" ")
            if espaco:
                self.onde.setdefault(chave, i)
        self.ausentes: list[str] = []

    def valor(self, chave: str) -> str:
        return self.linhas[self.onde[chave]].partition(" ")[2]

    def por(self, chave: str, valor) -> None:
        if chave not in self.onde:
            self.ausentes.append(chave)
            return
        texto = f'"{valor}"' if isinstance(valor, str) else f"{valor:.6f}" if isinstance(valor, float) else str(valor)
        self.linhas[self.onde[chave]] = f"{chave} {texto}"

    def bytes(self) -> bytes:
        return "\r\n".join(self.linhas).encode("cp1252")


def _formato(cor: int, altura: float) -> str:
    return f'<Format font="{FONTE}" color="{cor}" height="{altura:.3f}" hidden="0" override="1"/>'


def conteudo(*partes: str | tuple[str, int], cor: int = PRETO, altura: float = TEXTO_MM) -> str:
    """O conteúdo de uma marca: texto fixo ou elemento `(nome, subType)`."""
    f, xml = _formato(cor, altura), ""
    for p in partes:
        dentro = "<Space/>" if p == " " else f"<UserText>{p}{f}</UserText>" if isinstance(p, str) else \
            f'<Element name="{p[0]}" value="" subType="{p[1]}">{f}</Element>'
        xml += f'<MarkPart groupid="0">{dentro}</MarkPart>'
    return f'<?xml version="1.0" encoding="UTF-8" standalone="no"?><!DOCTYPE Mark><Mark>{xml}</Mark>'


POSICAO, CONJUNTO, PERFIL = ("PART_POS", 23), ("ASSEMBLY_POS", 22), ("PROFILE", 24)
NOME_DO_CORTE, ESCALA = ("NAME", 82), ("SCALE", 79)

_COR = re.compile(r"colou?r$", re.IGNORECASE)
_FONTE = re.compile(r"(^|\.)(FontName|font_name)$")
_ALTURA = re.compile(r"(^|\.)(dim_text_height|text_height|ReferenceTextHeight|FontAttr\.height)$")


def _de_todos(a: Atributos) -> None:
    """O que vale em todo arquivo: a fonte, texto de 2 mm e uma cor só, com a hachura à parte para a pena mais fina."""
    for chave in a.onde:
        if chave.endswith("_en"):
            continue
        v = a.valor(chave)
        if _FONTE.search(chave):
            a.por(chave, FONTE)
        elif _ALTURA.search(chave):
            a.por(chave, TEXTO_MM)
        elif _COR.search(chave) and "background" not in chave.lower() and v.isdigit() and int(v) not in INTOCADAS:
            a.por(chave, HACHURA if "hatch" in chave.lower() else PRETO)
        elif "ContentString" in chave and "<Format " in v:
            v = re.sub(r'font="[^"]*"', f'font="{FONTE}"', v)
            v = re.sub(r'( color=")\d+"', rf'\g<1>{PRETO}"', v)
            v = re.sub(r'( height=")[\d.]+"', rf'\g<1>{TEXTO_MM:.3f}"', v)
            a.linhas[a.onde[chave]] = f"{chave} {v}"


def _cotas(a: Atributos, p: str = "") -> None:
    e = estilos_cota.DETALHE
    tamanho = e.simbolo_mm / (2 * MEIO_TIQUE_DO_TEKLA * math.sqrt(2))   # `simbolo_mm` é o comprimento do traço a 45°
    linha = mf.COTA_1 * TEXTO_MM                                       # o passo das linhas de cota da prancha
    for chave, valor in (("dim_type", RELATIVA), ("dim_units", MILIMETRO), ("dim_format", UMA_CASA_SE_HOUVER),
                         ("dim_precision", UM_DECIMO), ("dim_text_on_line", 0), ("dim_arrow_shape", TIQUE_A_45),
                         ("dim_arrow_height", tamanho), ("dim_arrow_width", tamanho), ("ShortExtensionLine", 0),
                         ("UseDigitGrouping", 0), ("dim_frame", 0), ("dimpl.dim_freepl_min", linha)):
        a.por(p + chave, valor)
    a.por(p + ("DimensionLinesSpacing" if p else "DimLineSpacing"), linha)
    if p:
        a.por(p + "dim_type_x", RELATIVA_E_ACUMULADA)


def _pecas(a: Atributos, peca: str, vizinha: str, parafuso: str = "") -> None:
    for p, como in ((peca, EXATO), (vizinha, CONTORNO)):
        for chave, valor in (("draw_as", como), ("draw_hidden", 1), ("draw_own", 1), ("visible_linetype", CONTINUA),
                             ("hidden_linetype", TRACEJADA), ("reference_linetype", TRACO_PONTO)):
            a.por(f"{p}.{chave}", valor)
        if parafuso:                                                   # peça de aço: sem a linha da concordância dos perfis
            a.por(f"{p}.FilletEdges", 0)
        for tipo in ("beam", "plate", "polygon"):                      # a prancha não põe eixo na elevação da peça
            a.por(f"{p}.cl_main_{tipo}", 0)
            a.por(f"{p}.cl_second_{tipo}", 0)
    if parafuso:
        a.por(f"{parafuso}.draw_as", SIMBOLO_POR_DIAMETRO)


def _marcas(a: Atributos, p: str, *partes, secundarias: bool = True) -> None:
    """Marca em texto sobre a chamada, sem moldura. O conteúdo 1 é o da peça principal, e o 2, o das secundárias."""
    a.por(f"{p}.create", 1)
    a.por(f"{p}.frame_type", 0)
    a.por(f"{p}.height", TEXTO_MM)
    a.por(f"{p}.ContentString1", conteudo(*partes))
    a.por(f"{p}.ContentString2", conteudo(*partes) if secundarias else "")


def _titulo_da_vista(a: Atributos, corte: bool) -> None:
    rotulos = ([conteudo("CORTE", " ", NOME_DO_CORTE, "-", NOME_DO_CORTE, altura=TITULO_DO_CORTE_MM)] if corte else []) + \
        [conteudo("ESCALA", " ", ESCALA)]
    for k in range(1, 6):
        texto = rotulos[k - 1] if k <= len(rotulos) else ""
        a.por(f"aViewLabelMarkA{k}", "<< Mark >>" if texto else "")
        a.por(f"ViewLabelMarkA{k}.ContentString", texto)


def _titulo_do_corte(a: Atributos) -> None:
    """O título do corte pedido na folha: o mesmo dos cortes automáticos (o código do nome é o da base)."""
    p = "dc.SectionMark.ViewLabelMarkA"
    codigo = re.search(r'name="NAME"[^>]*subType="(\d+)"', a.valor(f"{p}1.ContentString"))
    nome = ("NAME", int(codigo[1]) if codigo else 25)
    a.por(f"{p}1.ContentString", conteudo("CORTE", " ", nome, "-", nome, altura=TITULO_DO_CORTE_MM))
    a.por(f"{p}2.ContentString", conteudo("ESCALA", " ", ESCALA))
    a.por("dc.SectionMark.ViewLabelMarkSymbolColor", SEM_IMPRIMIR)


def _vista(a: Atributos, nome: str, regra: str, corte: bool, escala: float, solda: int = SOLDA_FABRICA_E_OBRA) -> None:
    a.por("in_file", nome)
    a.por("StyleName", nome)
    a.por("view_scale", escala)
    _pecas(a, "vp", "vnp", "vs")
    _marcas(a, "vpm", POSICAO)
    a.por("vsm.frame_type", 0)                                         # quantidade e diâmetro dos furos, sem moldura
    a.por("vwel.create", solda)
    a.por("label_colour", SEM_IMPRIMIR)                                # é a cor do sublinhado, que a prancha não tem
    conteudo_do_furo = a.onde.get("vsm.ContentString1")
    if conteudo_do_furo is not None:
        a.linhas[conteudo_do_furo] = a.linhas[conteudo_do_furo].replace(f'font="{FONTE}"', f'font="{FONTE_DOS_FUROS}"')
    _titulo_da_vista(a, corte)
    a.por("ViewDimensioning.in_file", regra)
    a.por("ViewDimensioning.aDimensioningPlugins", f",albl_General,{regra},")


def _desenho(a: Atributos, nome: str, folha: str, vista: str, corte: str, escalas) -> None:
    a.por("in_file", nome)
    a.por("out_file", nome)
    a.por("StyleName", nome)
    a.por("dl.layout", folha)
    for chave in ("dl.view_scales", "dl.cut_scales"):
        a.por(chave, " ".join(map(str, escalas)))
    a.por("dv.main_scale", float(escalas[0]))
    a.por("dc.cut_scale", float(escalas[0]))
    vistas = [i.split(",") for i in re.findall(r"\d+,\d+,[^,]*,[^,]*", a.valor("dv.aDrawingViews"))]
    fora = {"16"}                                                      # a vista 3D fica com a do ambiente
    a.por("dv.aDrawingViews", "".join(
        ",".join((t, liga, rotulo, v if t in fora else corte if t in ("5", "7") else vista)) + ","
        for t, liga, rotulo, v in vistas))
    _cotas(a, "dd.")
    _pecas(a, "dp", "dnp", "ds")
    _marcas(a, "dpm", POSICAO)
    _titulo_do_corte(a)


def _montagem(a: Atributos, nome: str, folha: str) -> None:
    for chave in ("in_file", "out_file", "description", "StyleName"):
        a.por(chave, nome)
    a.por("dl.layout", folha)
    a.por("dview.main_scale", float(100))
    _cotas(a, "dd.")
    _pecas(a, "dp", "dnpart", "ds")
    _marcas(a, "dpm", CONJUNTO, " ", PERFIL, secundarias=False)
    a.por("dpm.in_all_views", MARCA_EM_TODA_VISTA)                     # a base não marca as peças
    a.por("dpm.OutOfPlane", 1)                                         # nem as que estão fora do plano da vista
    a.por("dview.label_colour", SEM_IMPRIMIR)
    _titulo_do_corte(a)
    a.por("dgrid.line_type", TRACO_PONTO)
    a.por("dgrid.text_height", TITULO_DETALHE_MM)                      # a letra do eixo


def _regra(a: Atributos, nome: str) -> None:
    a.por("in_file", nome)
    a.por("out_file", nome)
    a.por("aStraightDimensionsAttributeName", NOME)
    a.por("aAngleDimensionsAttributeName", NOME + "_ANGULO")
    a.por("aCheckDimensionsAttributeName", NOME)
    a.por("DimTypeInXDirection", RELATIVA_E_ACUMULADA)


def _dimensao(a: Atributos, nome: str) -> None:
    a.por("in_file", nome)
    a.por("out_file", nome)
    _cotas(a)


ESPESSURAS = {TITULO: ESPESSURA_TITULO_PDF, HACHURA: ESPESSURA_HACHURA_MM, FERRO: ESPESSURA_FERRO_PDF, FERROLONG: ESPESSURA_FERROLONG_PDF}


def penas(xml: str) -> str:
    """As opções de impressão: tudo preto, 0,2 mm; título 0,6 mm; ferro 0,4 mm e ferro na seção 0,3 mm; hachura 0,1 mm. A pena
    é um inteiro de décimos."""
    def pena(m: re.Match) -> str:
        mm = ESPESSURAS.get(int(m[2]), ESPESSURA_PADRAO_PDF)
        return f'{m[1]}{m[2]}" Pen="{round(mm / LINHA_BASE_MM)}"'
    xml = re.sub(r'(<LineThickness Color=")(\d+)" Pen="\d+"', pena, xml)
    return re.sub(r'(<PlotColor Color="(\d+)" PlotColor=")[0-9A-Fa-f]{6}"',
                  lambda m: f'{m[1]}{"FFFFFF" if m[2] == "150" else "000000"}"', xml)


CAMPO_DO_NOME = 256                      # bytes de cada nome de quadro no `.lay`, completados com zeros
LISTA_DO_AMBIENTE = "Lista de Material - Detalhamento Estruturas Metalicas"


def folha(dados: bytes, lista: str, do_ambiente: str = LISTA_DO_AMBIENTE) -> bytes:
    """A folha do ambiente com a nossa lista no lugar da dele. O arquivo é binário de campos fixos: só o nome muda, no
    mesmo campo, e o tamanho não. Recusa o arquivo que não for assim."""
    velho, novo = do_ambiente.encode("cp1252"), lista.encode("cp1252")
    partes = dados.split(velho.ljust(CAMPO_DO_NOME, b"\0"))
    if len(partes) == 1 or velho in b"".join(partes):
        raise ValueError("A folha do Tekla não tem a lista de material esperada; escolha o quadro na mão.")
    return novo.ljust(CAMPO_DO_NOME, b"\0").join(partes)


_AMB, _GER = "Steel/drawing_settings", "General/drawing_settings"
FOLHA_DO_DETALHE, FOLHA_DA_MONTAGEM = "Detalhamento - Estruturas Metálicas", "Engenharia - Estruturas Metálicas"
CONJ, CORTE, CHAPA, CORTE_CHAPA = (f"{NOME}_{x}" for x in ("CONJUNTO", "CORTE", "CHAPA", "CORTE_CHAPA"))
MONTAGEM = f"{NOME}_MONTAGEM"
ESCALAS_DE_CHAPA = (5, *mf.ESCALAS_DE_PECA)

# saída -> (base no ambiente, o que trocar)
ATRIBUTOS = {
    f"{NOME}.dim": (f"{_AMB}/standard_conjunto.dim", lambda a: _dimensao(a, NOME)),
    f"{NOME}_ANGULO.dim": (f"{_AMB}/standard_conjunto_ang.dim", lambda a: _dimensao(a, NOME + "_ANGULO")),
    f"{CONJ}.adcd": (f"{_AMB}/standard_conjunto.adcd", lambda a: _regra(a, CONJ)),
    f"{CHAPA}.wdcd": (f"{_AMB}/new_standard.wdcd", lambda a: _regra(a, CHAPA)),
    f"{CONJ}.vi": (f"{_AMB}/new_standard_5.vi", lambda a: _vista(a, CONJ, CONJ, False, 10.0)),
    f"{CORTE}.vi": (f"{_AMB}/new_standard_6.vi", lambda a: _vista(a, CORTE, CONJ, True, 10.0)),
    f"{CHAPA}.vi": (f"{_AMB}/new_standard.vi", lambda a: _vista(a, CHAPA, CHAPA, False, 5.0, SEM_SOLDA)),
    f"{CORTE_CHAPA}.vi": (f"{_AMB}/new_standard_2.vi", lambda a: _vista(a, CORTE_CHAPA, CHAPA, True, 5.0, SEM_SOLDA)),
    f"{CONJ}.ad": (f"{_AMB}/standard.ad", lambda a: _desenho(a, CONJ, CONJ, CONJ, CORTE, mf.ESCALAS_DE_PECA)),
    f"{CHAPA}.wd": (f"{_AMB}/standard.wd", lambda a: _desenho(a, CHAPA, CHAPA, CHAPA, CORTE_CHAPA, ESCALAS_DE_CHAPA)),
    f"{MONTAGEM}.gd": (f"{_AMB}/ESTRUTURAS METÁLICAS - MONTAGEM.gd", lambda a: _montagem(a, MONTAGEM, FOLHA_DA_MONTAGEM)),
}
FOLHAS = {f"{CONJ}.lay": tl.LISTAS, f"{CHAPA}.lay": tl.CHAPA}
PENAS = (f"{NOME}_A1.PdfPrintOptions.xml", f"{_GER}/standard_A1.PdfPrintOptions.xml")
PENAS_A4 = f"{NOME}_A4.PdfPrintOptions.xml"
BASES = sorted({b for b, _f in ATRIBUTOS.values()} | {f"{_AMB}/{FOLHA_DO_DETALHE}.lay", PENAS[1]})


def conferir(ambiente: Path, destino: Path, bases) -> None:
    if destino.resolve().is_relative_to(ambiente.resolve()):
        raise ValueError("O destino não pode ficar dentro da instalação do Tekla.")
    faltam = [b for b in bases if not (ambiente / b).is_file()]
    if faltam:
        raise FileNotFoundError("Faltam arquivos do ambiente do Tekla: " + "; ".join(faltam))


def trocados(ambiente: Path, atributos: dict, r: Relatorio) -> dict[str, bytes]:
    """Os arquivos de atributos já no estilo; as chaves que a base não tem ficam no relatório."""
    pronto = {}
    for nome, (base, trocar) in atributos.items():
        a = Atributos((ambiente / base).read_bytes())
        _de_todos(a)
        trocar(a)
        if a.ausentes:
            r.ausentes[nome] = a.ausentes
        pronto[f"attributes/{nome}"] = a.bytes()
    return pronto


def impressao(ambiente: Path) -> dict[str, bytes]:
    xml = penas((ambiente / PENAS[1]).read_bytes().decode("utf-8"))
    return {f"attributes/{PENAS[0]}": xml.encode("utf-8"),
            f"attributes/{PENAS_A4}": xml.replace("<PaperSize>A1<", "<PaperSize>A4<").encode("utf-8")}


def gravar(destino: Path, pronto: dict[str, bytes], leia: str, texto: str, r: Relatorio) -> Relatorio:
    for nome, dados in pronto.items():
        (destino / nome).parent.mkdir(parents=True, exist_ok=True)
        (destino / nome).write_bytes(dados)
        r.arquivos.append(destino / nome)
    (destino / leia).write_text(texto, encoding="utf-8-sig", newline="\r\n")
    r.arquivos.append(destino / leia)
    return r


def gerar(ambiente: Path, destino: Path) -> Relatorio:
    """Grava em `destino` a pasta para copiar no modelo: `attributes/` e as listas na raiz. `ambiente` é só lido."""
    ambiente, destino = Path(ambiente), Path(destino)
    conferir(ambiente, destino, BASES)
    r = Relatorio()
    pronto = trocados(ambiente, ATRIBUTOS, r)
    for nome, lista in FOLHAS.items():
        pronto[f"attributes/{nome}"] = folha((ambiente / f"{_AMB}/{FOLHA_DO_DETALHE}.lay").read_bytes(), lista)
    pronto |= impressao(ambiente)
    for lista, texto in tl.listas().items():
        pronto[f"{lista}.tpl"] = texto.replace("\n", "\r\n").encode("cp1252")
    return gravar(destino, pronto, "LEIA-ME.txt", leia_me(), r)


def leia_me() -> str:
    folga = f"{FOLGA_DA_CHAMADA_MM:.1f}"
    diferencas = "\n".join(f"   - {x}" for x in DIFERENCAS)
    return f"""TEMPLATE DE DESENHO DO TEKLA NO ESTILO DO ESTRUCTO (metálica)

Use primeiro num modelo de teste. Nada aqui vai na pasta do ambiente do Tekla.

1. Com o modelo fechado, copie a pasta "attributes" e os arquivos .tpl para dentro da pasta do modelo.
2. Abra o modelo. Em Arquivo > Configurações > Opções avançadas, confira:
   - XS_DIMENSION_EXTENSION_LINE_ORIGIN_OFFSET = {folga}
   - XS_BASE_LINE_WIDTH = {LINHA_BASE_MM} (a caneta 2 imprime 0,2 mm)
   Feche e abra o modelo se mudar alguma.
3. Conjuntos: nas propriedades do desenho de conjunto, carregue {CONJ}.
4. Chapas e peças soltas: nas propriedades do desenho de peça, carregue {CHAPA}.
5. Montagem: nas propriedades do desenho de arranjo geral, carregue {MONTAGEM}.
6. Impressão em PDF: em Imprimir desenhos, carregue {NOME}_A1, e {NOME}_A4 nas chapas em folha A4.
   As duas opções só aparecem na lista um tempo depois de o modelo abrir.

As fontes {FONTE} e {FONTE_DOS_FUROS} vêm com o AutoCAD. Sem elas no Windows, o Tekla troca a letra.
Os parafusos de obra entram na lista do conjunto que os recebe (o pilar). Para passar à viga, a opção avançada é
XS_REPORT_BOLTS_WITH_SUPPORTING_MEMBER.

O QUE SAI DIFERENTE DA PRANCHA DO ESTRUCTO
{diferencas}
"""
