"""Tabela de ferros, resumo de aço e conferência tirados dos ferros do documento (P.3g1). Sem Qt.

O documento é a fonte: a tabela e o resumo não guardam nada, saem de novo dos ferros a cada pedido, então ficam sempre
iguais ao desenho (ROADMAP P.3g). Os ferros com a mesma marca formam uma posição; a quantidade é a soma (a faixa conta
pela `distribuicao`), o comprimento é o da chamada, pelas medidas externas em cm inteiros (D-139). Tabela e resumo
seguem `docs/desenho/PADRAO-DESENHO-ARMACAO.md` 7.1 e 7.2 pelo módulo `ferros` (F.3); o desenho deles sai em Romans,
com as alturas do catálogo de armação (texto 2,0 mm e cabeçalho 2,5 mm).

Conferência contínua: cada aviso aponta os objetos do documento.
- MARCA-DIVERGENTE: ferros diferentes com a mesma marca. Hipótese (D-146): o resumo de aço soma ferro a ferro, cada
  um na sua bitola e no seu aço (o peso é o do desenho); a linha da tabela é a do ferro de maior massa por barra, com a
  quantidade da marca toda.
- ESPACAMENTO-DIVERGENTE: a mesma marca com faixas de espaçamentos diferentes (a chave da D-144 não olha a faixa).
- MESMA-FORMA: o mesmo ferro (critério da renumeração, D-144) com marcas diferentes; o Renumerar resolve.
- ESTRIBO-SEM-GANCHOS: estribo fechado sem os ganchos do item 9.4.6.1 da NBR 6118 no eixo (D-143).
- BARRA: o que `barra.verificar` acusa (pino abaixo do mínimo dos itens 9.4.2.3 e 9.4.6.1, trecho curto para a dobra).
- INVALIDO: ferro que não forma barra; fica fora da tabela.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.desenho import barra as br
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import ferros as fe

CABECALHO_TABELA = ("AÇO", "POS", "BIT (mm)", "QUANT", "C. UNIT (cm)", "C. TOTAL (cm)")
LARGURAS_TABELA_MM = (16.0, 12.0, 22.0, 18.0, 32.0, 34.0)
CABECALHO_RESUMO = ("AÇO", "BIT (mm)", "COMPR (m)", "PESO (kgf)")
LARGURAS_RESUMO_MM = (16.0, 22.0, 26.0, 28.0)
ALTURA_LINHA_MM = 5.0             # linha do corpo: texto de 2,0 mm com folga
ALTURA_CABECALHO_MM = 6.0         # cabeçalho: texto de 2,5 mm com folga
FOLGA_BASE_MM = 1.5               # da linha de baixo da célula até a base do texto


@dataclass(frozen=True)
class Aviso:
    codigo: str
    mensagem: str
    ids: tuple                    # objetos do documento


@dataclass
class DesenhoTabela:
    linhas: list                  # dt.Primitiva "Linha": a grade
    textos: list                  # elementos.DesenhoPlanta "Texto" em Romans; o ponto é o meio da base (centro-baixo)


def _ferros(doc) -> list:
    """(id, ferro) dos ferros que formam barra, na ordem do documento."""
    saida = []
    for o in doc.objetos:
        if o.ferro is not None and not fdz.validar_ferro(o.ferro):
            saida.append((o.id, o.ferro))
    return saida


def _comprimento_cm(f) -> int:
    return fdz.comprimento_cm(f)          # meio cm sobe, como a chamada; o declarado pela aplicação, se houver (P.6c4)


def _chave(f) -> tuple:
    from estructo.desenho.comandos_documento import _chave_do_ferro
    return _chave_do_ferro(f)


def _massa_unitaria(f) -> float:
    return fe.massa_linear(f.bitola) * _comprimento_cm(f)


def _cm(v: float) -> int:
    return math.floor(round(v * 100, 6) + 0.5)        # meio cm sobe; o round limpa o ruído (0,175 → 18)


def posicoes(doc, elemento: str = "") -> list[fe.Posicao]:
    """Uma `ferros.Posicao` por marca, na ordem das marcas. Na marca com ferros diferentes (D-146), a linha é a do
    ferro de maior massa por barra, com a quantidade da marca toda."""
    por_marca: dict[int, list] = {}
    for _, f in _ferros(doc):
        por_marca.setdefault(f.marca, []).append(f)
    saida = []
    for marca in sorted(por_marca):
        fs = por_marca[marca]
        maior = max(fs, key=_massa_unitaria)
        # espaçamento nominal da faixa, o mesmo que o texto da faixa escreve (D-141)
        esp = {_cm(f.faixa[2]) if f.faixa is not None else None for f in fs}
        espacamento = esp.pop() if len(esp) == 1 else None
        saida.append(fe.Posicao(elemento=elemento, marca=marca, aco=maior.aco, bitola_mm=float(maior.bitola),
                                quantidade=sum(fdz.quantidade_total(f) for f in fs),
                                comprimento_cm=_comprimento_cm(maior),
                                espacamento_cm=espacamento if espacamento else None))
    return saida


def tabela(doc, elemento: str = "") -> list[fe.LinhaTabela]:
    return fe.tabela_ferros(posicoes(doc, elemento))


def resumo(doc, elemento: str = "", perdas: float = fe.PERDAS_PADRAO) -> fe.Resumo:
    """Resumo de aço (7.2) ferro a ferro: cada ferro entra no seu aço e na sua bitola, com a sua quantidade e o seu
    comprimento, mesmo numa marca com ferros diferentes (D-146); assim o peso é sempre o do desenho."""
    linhas = [fe.Posicao(elemento=f"{elemento}#{k}", marca=1, aco=f.aco, bitola_mm=float(f.bitola),
                         quantidade=fdz.quantidade_total(f), comprimento_cm=_comprimento_cm(f))
              for k, (_, f) in enumerate(_ferros(doc))]
    return fe.resumo_aco(linhas, perdas)


def conferir(doc) -> list[Aviso]:
    avisos = []
    for o in doc.objetos:
        if o.ferro is not None and fdz.validar_ferro(o.ferro):
            avisos.append(Aviso("INVALIDO", "; ".join(fdz.validar_ferro(o.ferro)), (o.id,)))
    ferros = _ferros(doc)
    chaves = {i: _chave(f) for i, f in ferros}
    por_marca: dict[int, list] = {}
    por_chave: dict[tuple, list] = {}
    for i, f in ferros:
        por_marca.setdefault(f.marca, []).append(i)
        por_chave.setdefault(chaves[i], []).append((i, f.marca))
    for marca in sorted(por_marca):
        ids = por_marca[marca]
        if len({chaves[i] for i in ids}) > 1:
            avisos.append(Aviso("MARCA-DIVERGENTE", f"N{marca}: ferros diferentes com a mesma marca; a tabela usa o "
                                                    "ferro de maior massa", tuple(ids)))
        else:
            esp = {None if f.faixa is None else _cm(f.faixa[2]) for i, f in ferros if f.marca == marca}
            if len(esp) > 1:
                avisos.append(Aviso("ESPACAMENTO-DIVERGENTE", f"N{marca}: faixas com espaçamentos diferentes na "
                                                              "mesma marca; a chamada fica sem espaçamento",
                                    tuple(ids)))
    for itens in por_chave.values():
        marcas = sorted({m for _, m in itens})
        if len(marcas) > 1:
            nomes = ", ".join(f"N{m}" for m in marcas)
            avisos.append(Aviso("MESMA-FORMA", f"{nomes}: o mesmo ferro com marcas diferentes; use Renumerar",
                                tuple(i for i, _ in itens)))
    for i, f in ferros:
        if f.uso == "estribo" and f.fechada and not f.ganchos_no_eixo:
            avisos.append(Aviso("ESTRIBO-SEM-GANCHOS", f"N{f.marca}: estribo sem ganchos (NBR 6118 9.4.6.1)", (i,)))
        for problema in br.verificar(fdz.barra_de(f)):
            avisos.append(Aviso("BARRA", f"N{f.marca}: {problema}", (i,)))
        if f.comprimento_cm is not None:
            # o declarado soma cada trecho reto para cima em cm (até 1 cm por trecho) e o total para cima: o eixo
            # editado que se afasta disso deixou o número velho (P.6c4)
            b = fdz.barra_de(f)
            eixo = br.comprimento(b, "eixo") * 100
            folga = len(br._trechos(b.pontos, b.fechada)) + 1.0
            if not (-0.5 <= f.comprimento_cm - eixo <= folga + 0.5):
                avisos.append(Aviso("COMPRIMENTO-DECLARADO", f"N{f.marca}: C declarado de {f.comprimento_cm} cm não "
                                    f"confere com o eixo desenhado ({eixo:.1f} cm); refaça o desenho da aplicação", (i,)))
    return avisos


# --- desenho --------------------------------------------------------------------------------------------------------
def _altura(chave: str) -> float:
    from estructo.desenho import estilos_armacao as ea
    return ea.padrao().estilo(chave).altura_mm


def _grade(origem, larguras, alturas, mm) -> list:
    """Linhas da grade com o canto de cima à esquerda em `origem`; `alturas` de cima para baixo, em mm de papel."""
    from estructo.desenho.detalhes_tipicos import Primitiva
    x0, y0 = origem
    largura = sum(larguras) * mm
    ys = [y0]
    for h in alturas:
        ys.append(ys[-1] - h * mm)
    saida = [Primitiva("Linha", [(x0, y), (x0 + largura, y)]) for y in ys]
    x = x0
    for w in (0.0, *larguras):
        x += w * mm
        saida.append(Primitiva("Linha", [(x, ys[0]), (x, ys[-1])]))
    return saida


def _celulas(textos, origem, larguras, y_base, altura_mm, mm, campos) -> None:
    from estructo.desenho.ferro_desenho import _texto
    x = origem[0]
    for w, campo in zip(larguras, campos):
        textos.append(_texto(str(campo), (x + w * mm / 2, y_base), 0.0, altura_mm))
        x += w * mm


def _tabela_generica(cabecalho, larguras, linhas, origem, escala) -> DesenhoTabela:
    mm = escala / 1000.0
    h_cab, h_txt = _altura("texto.apoio"), _altura("texto.corrente")
    alturas = [ALTURA_CABECALHO_MM] + [ALTURA_LINHA_MM] * len(linhas)
    textos: list = []
    y = origem[1] - ALTURA_CABECALHO_MM * mm
    _celulas(textos, origem, larguras, y + FOLGA_BASE_MM * mm, h_cab, mm, cabecalho)
    for campos in linhas:
        y -= ALTURA_LINHA_MM * mm
        _celulas(textos, origem, larguras, y + FOLGA_BASE_MM * mm, h_txt, mm, campos)
    return DesenhoTabela(_grade(origem, larguras, alturas, mm), textos)


def desenho_tabela(linhas: list[fe.LinhaTabela], origem, escala: float) -> DesenhoTabela:
    """A tabela de ferros (7.1) desenhada com o canto de cima à esquerda em `origem` (m), na escala 1:`escala`."""
    campos = [(l.aco, l.pos, l.bitola, l.quantidade, l.comprimento_unit_cm, l.comprimento_total_cm) for l in linhas]
    return _tabela_generica(CABECALHO_TABELA, LARGURAS_TABELA_MM, campos, origem, escala)


def desenho_resumo(r: fe.Resumo, origem, escala: float) -> DesenhoTabela:
    """O resumo de aço (7.2) com o mesmo arredondamento de `ferros.texto_resumo`, e embaixo da grade os totais por
    aço e a linha das perdas (sempre à vista, D-06)."""
    from estructo.desenho.ferro_desenho import _texto
    campos = [(l.aco, l.bitola, round(l.comprimento_m), round(l.peso_kgf)) for l in r.linhas]
    rep = _tabela_generica(CABECALHO_RESUMO, LARGURAS_RESUMO_MM, campos, origem, escala)
    mm = escala / 1000.0
    h = _altura("texto.corrente")
    meio = origem[0] + sum(LARGURAS_RESUMO_MM) * mm / 2
    y = origem[1] - (ALTURA_CABECALHO_MM + ALTURA_LINHA_MM * len(campos)) * mm
    rodape = fe.texto_resumo(r)[1 + len(r.linhas):]
    for texto in rodape:
        y -= ALTURA_LINHA_MM * mm
        rep.textos.append(_texto(texto, (meio, y + FOLGA_BASE_MM * mm), 0.0, h))
    return rep


# --- formato da família (SapataCalc `armacao._tabela`, pedido de 12/11/2026, D-149) ---------------------------------
# Medidas em mm de papel, tiradas do DXF do SapataCalc (1:50): colunas da tabela de ferros e do resumo, linhas de 3,4
# mm, cabeçalho de duas linhas com as unidades (1,6 mm) embaixo, números alinhados à direita
LARGURAS_FAMILIA_MM = (8.84, 8.70, 8.24, 12.58, 10.78, 13.28)
LARGURAS_RESUMO_FAMILIA_MM = (17.82, 12.18, 17.66, 14.76)
LINHA_FAMILIA_MM = 3.4
TEXTO_FAMILIA_MM = 2.0
UNIDADE_FAMILIA_MM = 1.6
LARGURA_ALGARISMO = 0.78          # Romans: algarismo/altura (cotas.py), para alinhar à direita


def _texto_meio(textos, texto, x, y_meio, altura, mm, alinhar="centro"):
    """Texto com o meio da altura em y_meio; alinhar "direita" põe o fim em x (largura estimada pelo algarismo)."""
    from estructo.desenho.ferro_desenho import _texto
    if alinhar == "direita":
        x -= len(texto) * LARGURA_ALGARISMO * altura / 2 * mm
    elif alinhar == "esquerda":
        x += len(texto) * LARGURA_ALGARISMO * altura / 2 * mm
    textos.append(_texto(texto, (x, y_meio - altura / 2 * mm), 0.0, altura))



def _num(v: str) -> str:
    return str(v).replace(".", ",")


def desenho_tabela_familia(linhas: list[fe.LinhaTabela], elemento: str, origem, escala: float) -> DesenhoTabela:
    """Tabela de ferros como a do SapataCalc: AÇO, POS, BIT (mm), QUANT, COMPRIMENTO (UNIT e TOTAL, cm), a linha do
    elemento e as posições."""
    from estructo.desenho.detalhes_tipicos import Primitiva
    mm = escala / 1000.0
    x0, y0 = origem
    xs = [x0]
    for w in LARGURAS_FAMILIA_MM:
        xs.append(xs[-1] + w * mm)
    L = LINHA_FAMILIA_MM * mm
    y_cab, y_elem = y0 - 3 * L, y0 - 4 * L
    y_fim = y_elem - L * len(linhas)
    fundo = y_fim - 0.6 * mm
    grade = [Primitiva("Polilinha", [(xs[0], y0), (xs[-1], y0), (xs[-1], fundo), (xs[0], fundo)], fechada=True),
             Primitiva("Linha", [(xs[4], y0 - L), (xs[-1], y0 - L)]),
             Primitiva("Linha", [(xs[0], y_cab), (xs[-1], y_cab)]),
             Primitiva("Linha", [(xs[0], y_elem), (xs[-1], y_elem)])]
    for k in (1, 2, 3, 4):
        grade.append(Primitiva("Linha", [(xs[k], y0), (xs[k], y_cab)]))
    grade.append(Primitiva("Linha", [(xs[5], y0 - L), (xs[5], y_cab)]))
    if linhas:
        for k in range(1, 6):
            grade.append(Primitiva("Linha", [(xs[k], y_elem), (xs[k], y_fim)]))
    textos: list = []
    centro = [(a + b) / 2 for a, b in zip(xs, xs[1:])]
    t, u = TEXTO_FAMILIA_MM, UNIDADE_FAMILIA_MM
    for k, nome in ((0, "AÇO"), (1, "POS"), (2, "BIT"), (3, "QUANT")):
        _texto_meio(textos, nome, centro[k], y0 - 0.5 * L, t, mm)
    _texto_meio(textos, "COMPRIMENTO", (xs[4] + xs[6]) / 2, y0 - 0.5 * L, t, mm)
    _texto_meio(textos, "UNIT", centro[4], y0 - 1.5 * L, t, mm)
    _texto_meio(textos, "TOTAL", centro[5], y0 - 1.5 * L, t, mm)
    for k, unidade in ((2, "mm"), (4, "cm"), (5, "cm")):
        _texto_meio(textos, unidade, centro[k], y0 - 2.5 * L, u, mm)
    _texto_meio(textos, elemento, xs[0] + 1.12 * mm, y_cab - 0.5 * L, t, mm, "esquerda")
    for i, l in enumerate(linhas):
        y = y_elem - (i + 0.5) * L
        for k, v in enumerate((l.aco, l.pos, _num(l.bitola), l.quantidade, l.comprimento_unit_cm,
                               l.comprimento_total_cm)):
            _texto_meio(textos, str(v), xs[k + 1] - 1.4 * mm, y, t, mm, "direita")
    return DesenhoTabela(grade, textos)


def desenho_resumo_familia(r: fe.Resumo, origem, escala: float) -> DesenhoTabela:
    """Resumo de aço como o do SapataCalc: título, AÇO, BIT (mm), COMPR (m), PESO (kgf) e a linha "Peso Total" de
    cada aço dentro da grade (sem a linha das perdas: a aplicação usa 0 %, como o app)."""
    from estructo.desenho.detalhes_tipicos import Primitiva
    mm = escala / 1000.0
    x0, y0 = origem
    xs = [x0]
    for w in LARGURAS_RESUMO_FAMILIA_MM:
        xs.append(xs[-1] + w * mm)
    L = LINHA_FAMILIA_MM * mm
    y_tit, y_cab = y0 - L, y0 - 3 * L
    y_fim = y_cab - L * len(r.linhas) - 0.6 * mm        # folga embaixo das linhas, como na tabela e no DXF do app
    totais = sorted(r.total_por_aco.items())
    fundo = y_fim - L * len(totais)
    grade = [Primitiva("Polilinha", [(xs[0], y0), (xs[-1], y0), (xs[-1], fundo), (xs[0], fundo)], fechada=True),
             Primitiva("Linha", [(xs[0], y_tit), (xs[-1], y_tit)]),
             Primitiva("Linha", [(xs[0], y_cab), (xs[-1], y_cab)]),
             Primitiva("Linha", [(xs[0], y_fim), (xs[-1], y_fim)])]
    for k in (1, 2, 3):
        grade.append(Primitiva("Linha", [(xs[k], y_tit), (xs[k], y_fim)]))
    textos: list = []
    centro = [(a + b) / 2 for a, b in zip(xs, xs[1:])]
    t, u = TEXTO_FAMILIA_MM, UNIDADE_FAMILIA_MM
    _texto_meio(textos, "RESUMO DE AÇO", (xs[0] + xs[-1]) / 2, y0 - 0.5 * L, t, mm)
    for k, nome in enumerate(("AÇO", "BIT", "COMPR", "PESO")):
        _texto_meio(textos, nome, centro[k], y_tit - 0.5 * L, t, mm)
    for k, unidade in ((1, "mm"), (2, "m"), (3, "kgf")):
        _texto_meio(textos, unidade, centro[k], y_tit - 1.5 * L, u, mm)
    for i, l in enumerate(r.linhas):
        y = y_cab - (i + 0.5) * L
        for k, v in enumerate((l.aco, _num(l.bitola), round(l.comprimento_m), round(l.peso_kgf))):
            _texto_meio(textos, str(v), xs[k + 1] - 2.8 * mm, y, t, mm, "direita")
    for i, (aco, peso) in enumerate(totais):
        y = y_fim - (i + 0.5) * L
        if i == 0:
            _texto_meio(textos, "Peso Total", xs[0] + 1.4 * mm, y, t, mm, "esquerda")
        _texto_meio(textos, f"{aco} =", xs[2] - 2.8 * mm, y, t, mm, "direita")
        _texto_meio(textos, f"{round(peso)} kgf", xs[4] - 2.8 * mm, y, t, mm, "direita")
    return DesenhoTabela(grade, textos)


# --- a tabela como objeto do documento (P.3g2) ----------------------------------------------------------------------
TIPOS_TABELA = ("ferros", "resumo")


@dataclass
class TabelaFerros:
    """A tabela de ferros ("ferros") ou o resumo de aço ("resumo") no documento. Só guarda onde ela fica (o canto de
    cima à esquerda, m), o nome do elemento e as perdas do resumo; o conteúdo sai dos ferros do documento a cada
    desenho (`desenho_do_objeto`), então acompanha qualquer mudança neles."""
    tipo: str = "ferros"
    origem: tuple = (0.0, 0.0)
    elemento: str = ""
    perdas: float = fe.PERDAS_PADRAO
    formato: str = ""                 # "familia": o desenho do SapataCalc (D-149); vazio: o do Estructo


def _numero(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def validar_tabela(t) -> list[str]:
    if not isinstance(t, TabelaFerros):
        return ["tabela inválida"]
    erros = []
    if t.tipo not in TIPOS_TABELA:
        erros.append(f"tipo de tabela desconhecido ({t.tipo}); ferros ou resumo")
    if not (isinstance(t.origem, (tuple, list)) and len(t.origem) == 2 and all(_numero(c) for c in t.origem)):
        erros.append("origem da tabela deve ser um ponto (x, y)")
    if not isinstance(t.elemento, str):
        erros.append("elemento da tabela deve ser texto")
    if not (_numero(t.perdas) and 0.0 <= t.perdas < 1.0):
        erros.append("perdas da tabela devem ser fração entre 0 e 1")
    if t.formato not in ("", "familia"):
        erros.append("formato da tabela deve ser vazio ou familia")
    return erros


def tabela_de_dict(dados, caminho: str = "tabela") -> TabelaFerros:
    if not isinstance(dados, dict):
        raise ValueError(f"{caminho}: esperado objeto")
    desconhecidos = set(dados) - {"tipo", "origem", "elemento", "perdas", "formato"}
    if desconhecidos:
        raise ValueError(f"{caminho}: campos desconhecidos {sorted(desconhecidos)}")
    t = TabelaFerros(**dados)
    if isinstance(t.origem, list):
        t.origem = tuple(t.origem)
    return t


def desenho_do_objeto(t: TabelaFerros, doc, escala: float) -> DesenhoTabela:
    """O desenho da tabela com os ferros do documento de agora."""
    if t.formato == "familia":
        if t.tipo == "resumo":
            return desenho_resumo_familia(resumo(doc, t.elemento, t.perdas), tuple(t.origem), escala)
        return desenho_tabela_familia(tabela(doc, t.elemento), t.elemento, tuple(t.origem), escala)
    if t.tipo == "resumo":
        return desenho_resumo(resumo(doc, t.elemento, t.perdas), tuple(t.origem), escala)
    return desenho_tabela(tabela(doc, t.elemento), tuple(t.origem), escala)


def caixa_do_objeto(t: TabelaFerros, doc, escala: float) -> tuple[float, float, float, float]:
    """A caixa (xmin, ymin, xmax, ymax) em m da tabela desenhada agora: a grade e, no resumo, as linhas de baixo (uma
    altura de linha por texto, centradas na largura da grade)."""
    rep = desenho_do_objeto(t, doc, escala)
    xs = [p[0] for l in rep.linhas for p in l.pontos]
    ys = [p[1] for l in rep.linhas for p in l.pontos] + [x.pontos[0][1] - FOLGA_BASE_MM * escala / 1000.0
                                                          for x in rep.textos]
    return (min(xs), min(ys), max(xs), max(ys))
