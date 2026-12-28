"""Listas do template de desenho do Tekla (TK.7): os quadros das pranchas metálicas no formato `.tpl` do editor de
modelos do Tekla. Mesmas colunas e larguras de `aplicacoes/metalica_desenho.py`. Sem Qt.

Os campos são os do manual «Template attributes» do Tekla 2025. `PROFILE_TYPE` dá "B" nas chapas.
"""
from __future__ import annotations

from itertools import accumulate, count, pairwise

from estructo.desenho.fonte_romans import largura_do_texto

LISTAS, CHAPA = "ESTRUCTO_Listas", "ESTRUCTO_Titulo_da_chapa"
# a RomanD é a Romans de traço duplo: no PDF do Tekla o traço da RomanS sai sem espessura, e o dela sai perto de 0,2 mm
FONTE, PRETO, TITULO = "RomanD", 153, 162
TEXTO_MM, TITULO_MM, LINHA_MM = 2.0, 4.0, 5.0
LARGURA_MM, LARGURA_NA_A4_MM = 188.0, 175.0        # a A4 do ambiente Brasil reserva 175 mm
LETRA = 0.848                           # largura do campo por letra e por mm de altura, medida no PDF do Tekla 2025 (28/12/2026)
AVANCO_DA_ROMAND = {"D": 0.988, "I": 0.428, "Â": 0.9415}   # largura da letra por mm de altura, lida no PDF (a da Romans é outra)

# coluna: título, largura, fórmula, tipo ("texto", "inteiro", "mm", "kg") e como soma ao juntar linhas iguais.
# SUM soma as linhas iguais; o CLOSESUM da lista do ambiente Brasil não soma (duas chapas por viga, duas vigas: ele deu 2, e são 4)
_TOTAL = 'GetValue("NUMBER")*GetValue("ASSEMBLY.MODEL_TOTAL")'


def _mm(campo: str, casas: int) -> str:
    return f'format(GetValue("{campo}"),"Length","mm",{casas})'


# comprimento, largura e espessura: o nome do perfil arredonda a espessura («PL12X165» para 12,5 mm)
MEDIDAS_DA_CHAPA = f'{_mm("LENGTH", 0)}+" x "+{_mm("HEIGHT", 0)}+" x "+{_mm("WIDTH", 1)}'
PECAS = (("MARCA", 16, 'GetValue("PART_POS")', "texto", "NONE"), ("QUANT.", 16, _TOTAL, "inteiro", "SUM"),
         ("PEÇA", 32, 'GetValue("NAME")', "texto", "NONE"), ("PERFIL", 48, 'GetValue("PROFILE")', "texto", "NONE"),
         ("COMPRIMENTO (mm)", 34, 'GetValue("LENGTH")', "mm", "NONE"), ("kg/un.", 20, 'GetValue("WEIGHT_NET")', "kg", "NONE"),
         ("kg", 22, f'{_TOTAL}*GetValue("WEIGHT_NET")', "kg", "SUM"))
CHAPAS = (*PECAS[:2], ("CHAPA", 52, MEDIDAS_DA_CHAPA, "texto", "NONE"), ("AÇO", 34, 'GetValue("MATERIAL")', "texto", "NONE"),
          *PECAS[5:])
PARAFUSOS = (("ITEM", 48, 'GetValue("BOLT_SHORT_NAME")', "texto", "NONE"), ("DIÂMETRO", 20, 'GetValue("DIAMETER")', "mm", "NONE"),
             ("COMPRIMENTO", 26, 'GetValue("LENGTH")', "mm", "NONE"), ("AÇO", 30, 'GetValue("MATERIAL")', "texto", "NONE"),
             ("QUANT.", 16, _TOTAL, "inteiro", "SUM"))


class _Modelo:
    def __init__(self):
        self.n = count(1)

    def bloco(self, tipo: str, corpo: list[str], nome: str = "", **campos) -> str:
        i = next(self.n)
        linhas = [f'name = "{nome or f"{tipo}_{i}"}";'] + [f"{k} = {v};" for k, v in campos.items()]
        dentro = "\n".join(linhas + [""] + corpo) if corpo else "\n".join(linhas)
        return f"{tipo} _tmp_{i}\n{{\n" + "\n".join("    " + x if x else "" for x in dentro.split("\n")) + "\n};\n"

    def linha(self, x1, y1, x2, y2, cor=PRETO, curva=0.0) -> str:
        return self.bloco("lineorarc", [], x1=x1, y1=y1, x2=x2, y2=y2, pen=-1, color=cor, linetype=1, linewidth=1, bulge=curva)

    def texto(self, x, y, texto, altura=TEXTO_MM, cor=PRETO, alinhar="LEFT") -> str:
        """O Tekla começa o texto fixo em `x` seja qual for o `justify`: o centro é descontado aqui, pela largura da Romans."""
        if alinhar == "CENTERED":
            x = round(x - largura_do_texto(texto, altura) / 2, 2)
        chapeu = []
        if "Â" in texto:                                               # o acento da RomanD sai quase sem traço no PDF
            antes = texto[:texto.index("Â")]
            c = round(x + altura * (sum(AVANCO_DA_ROMAND[q] for q in antes) + AVANCO_DA_ROMAND["Â"] / 2), 2)
            pontos = [(round(c + dx * altura, 2), round(y + dy * altura, 2)) for dx, dy in ((-0.17, 1.09), (0, 1.24), (0.17, 1.09))]
            chapeu += [self.linha(*a, *b, cor) for a, b in pairwise(pontos)]
        return self.bloco("text", [], x1=x, y1=y, x2=x, y2=y, string=f'"{texto}"', fontname=f'"{FONTE}"', fontcolor=cor, fonttype=2,
                          fontsize=altura, fontratio=1, fontslant=0, fontstyle=0, angle=0, justify=alinhar, pen=-1) + "".join(chapeu)

    def campo(self, nome, x, y, formula, tipo="texto", largura=20.0, altura=TEXTO_MM, cor=PRETO, soma="NONE", alinhar="CENTERED",
              visivel=True) -> str:
        """`x` é o centro, a esquerda ou a direita do valor, conforme `alinhar`. No arquivo vai sempre a esquerda do campo."""
        # o campo somado não ordena: se ordenar, o Tekla só junta as linhas em que ele é igual (visto no resumo de aço)
        letras = max(3, int(largura / (altura * LETRA)))
        x = round(x - letras * altura * LETRA * {"LEFT": 0.0, "CENTERED": 0.5, "RIGHT": 1.0}[alinhar], 2)
        dado, classe, casas, unidade = {"texto": ("STRING", "", 0, ""), "inteiro": ("INTEGER", "", 0, ""),
                                        "mm": ("DOUBLE", "Length", 0, "mm"), "kg": ("DOUBLE", "Weight", 2, "kg"),
                                        "cm": ("DOUBLE", "Length", 0, "cm"), "m": ("DOUBLE", "Length", 0, "m"),
                                        "kg inteiro": ("DOUBLE", "Weight", 0, "kg")}[tipo]
        extra = {"unit": f'"{unidade}"'} if unidade else {}
        formula = formula.replace('"', '\\"')
        return self.bloco("valuefield", [], nome, location=f"({x:g}, {y:g})", formula=f'"{formula}"', datatype=dado,
                          **{"class": f'"{classe}"'}, cacheable="TRUE", justify=alinhar, visibility="TRUE" if visivel else "FALSE", angle=0,
                          length=letras, decimals=casas, sortdirection="ASCENDING" if soma == "NONE" else "NONE",
                          fontname=f'"{FONTE}"', fontcolor=cor, fonttype=2, fontsize=altura, fontratio=1, fontstyle=0, fontslant=0, pen=-1,
                          oncombine=soma, **extra)

    def fila(self, nome, corpo, altura=LINHA_MM, conteudo="", regra="", junta=False) -> str:
        return self.bloco("row", corpo, nome, height=altura, visibility="TRUE", usecolumns="FALSE", rule=f'"{regra}"',
                          contenttype=f'"{conteudo}"', sorttype="COMBINE" if junta else "NONE")

    def grade(self, colunas) -> list[str]:
        xs = [0.0, *accumulate(float(c[1]) for c in colunas)]
        return [self.linha(x, LINHA_MM, x, 0) for x in xs] + [self.linha(0, 0, xs[-1], 0)]

    def item(self, sigla, corpo, conteudo, regra) -> str:
        """A linha de cada item. O Tekla só acha os parafusos dentro da linha da peça, que aqui não tem altura."""
        linha = self.fila(f"{sigla}_LINHA", corpo, conteudo=conteudo, regra=regra, junta=True)
        return self.fila(f"{sigla}_PECA", [linha], 0.0, "PART") if conteudo == "BOLT" else linha

    def quadro(self, titulo, sigla, colunas, conteudo, regra, total="") -> list[str]:
        """Título, cabeçalho, uma linha por item e o total."""
        meios = [a - c[1] / 2 for a, c in zip(accumulate(float(c[1]) for c in colunas), colunas)]
        y = (LINHA_MM - TEXTO_MM) / 2
        largura = sum(c[1] for c in colunas)
        corpo = [self.campo(f"{sigla}_{i}", x, y, c[2], c[3], c[1] - 2.0, soma=c[4]) for i, (x, c) in enumerate(zip(meios, colunas))]
        saida = [self.fila(f"{sigla}_TITULO", [self.texto(0, 1.5, titulo, 2.8)], 9.0),
                 self.fila(f"{sigla}_CABECALHO", [self.linha(0, LINHA_MM, largura, LINHA_MM), *self.grade(colunas),
                                                  *(self.texto(x, y, c[0], alinhar="CENTERED") for x, c in zip(meios, colunas))]),
                 self.item(sigla, [*corpo, *self.grade(colunas)], conteudo, regra)]
        if total:
            saida.append(self.fila(f"{sigla}_TOTAL", [
                self.texto(1.5, y, total), self.campo(f"{sigla}_SOMA", 48, y, f'Total("{sigla}_{len(colunas) - 1}")', "kg", 18.0, alinhar="RIGHT"),
                self.texto(49.5, y, "kg"), self.linha(0, LINHA_MM, 0, 0), self.linha(largura, LINHA_MM, largura, 0), self.linha(0, 0, largura, 0)]))
        return saida

    def titulo(self, conteudo: str, marca: str, principal: str) -> str:
        """«6X [VG1] W 200 × 15,0» e, embaixo, o aço, a escala e o peso, como nas pranchas."""
        x1, x2, y1, y2, r = 14.0, 40.0, 5.5, 12.5, 1.5
        b = 0.20710678        # um quarto de volta: no Tekla o `bulge` é a flecha sobre a corda, metade do valor do DXF
        moldura = [self.linha(x1 + r, y1, x2 - r, y1, TITULO), self.linha(x2 - r, y1, x2, y1 + r, TITULO, b),
                   self.linha(x2, y1 + r, x2, y2 - r, TITULO), self.linha(x2, y2 - r, x2 - r, y2, TITULO, b),
                   self.linha(x2 - r, y2, x1 + r, y2, TITULO), self.linha(x1 + r, y2, x1, y2 - r, TITULO, b),
                   self.linha(x1, y2 - r, x1, y1 + r, TITULO), self.linha(x1, y1 + r, x1 + r, y1, TITULO, b)]
        return self.fila("TITULO", [
            self.campo("T_QUANT", 8.5, 7, 'GetValue("MODEL_TOTAL")', "inteiro", 9, TITULO_MM, TITULO, alinhar="RIGHT"),
            self.texto(9, 7, "X", TITULO_MM, TITULO), *moldura,
            self.campo("T_MARCA", (x1 + x2) / 2, 7, f'GetValue("{marca}")', largura=30, altura=TITULO_MM, cor=TITULO),
            self.campo("T_PERFIL", x2 + 2, 7, f'GetValue("{principal}PROFILE")', largura=90, altura=2.8, alinhar="LEFT"),
            self.texto(0, 1.5, "Aço"), self.campo("T_ACO", 7, 1.5, f'GetValue("{principal}MATERIAL")', largura=40, alinhar="LEFT"),
            self.texto(50, 1.5, "Esc.:"), self.campo("T_ESCALA", 59, 1.5, 'GetValue("DRAWING.SCALE1")', largura=14, alinhar="LEFT"),
            self.campo("T_PESO", 90, 1.5, 'GetValue("WEIGHT_NET")', "kg", 18, alinhar="RIGHT"),
            self.texto(91.5, 1.5, "kg/conj" if principal else "kg/pç")], 14.0, conteudo, junta=True)

    def arquivo(self, nome: str, filas: list[str], largura: float = LARGURA_MM) -> str:
        cabeca = {"type": "GRAPHICAL", "width": f"{largura:g}", "maxheight": 800, "columns": "(1, 1)", "gap": 5, "fillpolicy": "EVEN",
                  "filldirection": "HORIZONTAL", "fillstartfrom": "TOPLEFT", "margins": "(0, 0, 0, 0)", "gridxspacing": 0.5,
                  "gridyspacing": 0.5, "version": 4, "created": '"28.12.2026 08:00"', "modified": '"28.12.2026 08:00"', "notes": '""'}
        return self.bloco("template", filas, nome, **cabeca)


def _so_se(condicao: str) -> str:
    return f'if ({condicao}) then\\n  Output()\\nelse\\n  StepOut()\\nendif'.replace('"', '\\"')


def listas() -> dict[str, str]:
    """Os dois quadros: o da folha de conjunto (título, peças, chapas e parafusos) e o da folha de chapa (título)."""
    m, c = _Modelo(), _Modelo()
    return {
        LISTAS: m.arquivo(LISTAS, [
            m.titulo("ASSEMBLY", "ASSEMBLY_POS", "MAINPART."),
            *m.quadro("LISTA DE PEÇAS", "PC", PECAS, "PART", _so_se('GetValue("PROFILE_TYPE") != "B"'), "PESO DAS PEÇAS"),
            *m.quadro("LISTA DE CHAPAS", "CH", CHAPAS, "PART", _so_se('GetValue("PROFILE_TYPE") == "B"'), "PESO DAS CHAPAS"),
            *m.quadro("PARAFUSOS", "PF", PARAFUSOS, "BOLT", "")]),
        CHAPA: c.arquivo(CHAPA, [c.titulo("PART", "PART_POS", "")], LARGURA_NA_A4_MM),
    }
