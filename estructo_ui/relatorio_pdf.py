"""R.7: diagramação dos relatórios em PDF A4, no padrão do memorial de cálculo da família.

Pedido do Eng. Rodrigo (29/11/2026 18h25 Cuiabá): «o relatório na janela pode ficar dessa forma, mas em PDF, quero o
layout igual aos de memorial de cálculo»; 18h26: «as barras de aproveitamento podem ficar coloridas».

O conteúdo e a ordem vêm de `estructo.relatorio_completo` (sem Qt), que também deixa cada página monocromática. Aqui,
como `desenho/memorial_pdf.py` (PADRAO-MEMORIAL-PDF):
- A4 retrato, margens 25/20/22/23 mm; Arial (Liberation Sans fora do Windows, mesma métrica);
- cabeçalho «ESTRUTURAS | RELATÓRIO DE RESULTADOS | <EDIFÍCIO>» e rodapé «<título> · Rev. NN · <data>» com
  «folha / total», em 8 pt cinza, com fios cinza-claro; corpo 10 pt, tabelas 9 pt, título 14 pt e subtítulo 12 pt
  em negrito; tabelas com o cabeçalho cinza-claro (#F0F0F0) e fios finos;
- cada seção é um `QTextDocument` com os gráficos da janela (barras de aproveitamento coloridas, roscas, croquis)
  como recursos, paginado pelo Qt sem cortar linha de tabela, e o título das colunas se repete no topo da folha.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import QMarginsF, QPointF, QRectF, QSizeF, QUrl
from PySide6.QtGui import (
    QColor,
    QFont,
    QPageLayout,
    QPageSize,
    QPainter,
    QPdfWriter,
    QPen,
    QTextDocument,
)

from estructo import relatorio_completo as rc

MARGENS_MM = (25.0, 20.0, 22.0, 23.0)  # esquerda, direita, superior, inferior (as do memorial)
A4_MM = (210.0, 297.0)
PT_POR_MM = 72.0 / 25.4
PX_POR_PT = 2.0                        # px da página por pt no papel (o Qt só lê tamanho de fonte em px inteiro)
LARGURA = PX_POR_PT * (A4_MM[0] - MARGENS_MM[0] - MARGENS_MM[1]) * PT_POR_MM   # ≈ 935,4 px nos 165 mm úteis
FONTE = "Arial"                        # como o memorial; o Qt troca pela Liberation Sans onde não há Arial
RESOLUCAO = 300


class DocumentoRelatorio(QTextDocument):
    """Uma página dos relatórios com os gráficos da janela (`imagem_do_recurso`) como recursos de imagem."""

    def __init__(self, contexto, recurso: Callable[[str, object], object] | None = None) -> None:
        super().__init__()
        self.contexto = contexto
        self.recurso = recurso

    def loadResource(self, tipo, url: QUrl):  # noqa: N802 (nome do Qt)
        if tipo == QTextDocument.ResourceType.ImageResource and self.recurso is not None:
            img = self.recurso(url.toString(), self.contexto)
            if img is not None:
                return img
        return super().loadResource(tipo, url)


@dataclass
class Folha:
    """Geometria da folha em pixels do escritor (300 dpi) e a escala da página da tela para o papel."""
    util: QRectF            # a folha inteira
    conteudo: QRectF        # entre as margens
    escala: float           # px do escritor por px da página
    px_por_mm: float        # px do escritor por mm

    @property
    def altura_pagina(self) -> float:
        """Altura útil da folha na unidade da página (px)."""
        return self.conteudo.height() / self.escala


def _escritor(caminho: str, titulo: str) -> QPdfWriter:
    escritor = QPdfWriter(caminho)
    escritor.setResolution(RESOLUCAO)
    escritor.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Portrait,
                                       QMarginsF(0, 0, 0, 0), QPageLayout.Unit.Millimeter))
    escritor.setTitle(titulo)
    escritor.setCreator("Estructo")
    return escritor


def folha_de(escritor: QPdfWriter) -> Folha:
    px_mm = escritor.resolution() / 25.4
    util = QRectF(0, 0, A4_MM[0] * px_mm, A4_MM[1] * px_mm)
    e, d, s_, i = MARGENS_MM
    conteudo = QRectF(e * px_mm, s_ * px_mm, (A4_MM[0] - e - d) * px_mm, (A4_MM[1] - s_ - i) * px_mm)
    return Folha(util, conteudo, conteudo.width() / LARGURA, px_mm)


def fonte_padrao() -> QFont:
    f = QFont(FONTE)
    f.setStyleHint(QFont.StyleHint.SansSerif)
    return f


def _px(pt: float) -> str:
    return f"{round(pt * PX_POR_PT)}px"


def estilo_de_impressao(folha: Folha | None = None, fonte: QFont | None = None) -> str:
    """CSS acrescentado ao da tela: os tamanhos e o desenho das tabelas do memorial (em px da página, com a
    conversão exata para pt no papel)."""
    t, sec, fio, cab = rc.TEXTO, rc.SECUNDARIA, rc.FIO, rc.CABECALHO
    return (f"body {{ font-family: '{FONTE}', 'Liberation Sans', sans-serif; font-size: {_px(10)}; color: {t}; }}"
            f"p.h1 {{ font-size: {_px(14)}; font-weight: bold; color: {t}; margin: {_px(2)} 0 {_px(6)} 0; }}"
            f"p.capa {{ font-size: {_px(22)}; font-weight: bold; color: {t}; margin: {_px(30)} 0 {_px(12)} 0; }}"
            f"p.h2 {{ font-size: {_px(12)}; font-weight: bold; color: {t}; margin: {_px(10)} 0 {_px(4)} 0; }}"
            f"p.h3 {{ font-size: {_px(10)}; font-weight: bold; color: {t}; margin: {_px(6)} 0 {_px(3)} 0; }}"
            f"p {{ font-size: {_px(10)}; }}"
            f"td, th, li {{ font-family: '{FONTE}', 'Liberation Sans', sans-serif; font-size: {_px(9)}; }}"
            f"p.sub {{ font-size: {_px(10)}; color: {sec}; margin: 0 0 {_px(6)} 0; }}"
            f"p.nota {{ font-size: {_px(8)}; color: {sec}; margin: {_px(1)} 0; }}"
            f"p.topo {{ font-size: {_px(10)}; color: {sec}; margin: 0; }}"
            f"p.corpo {{ font-size: {_px(10)}; margin: {_px(10)} 0 0 0; }}"
            f"table.t th, table.m th {{ background: {cab}; color: {t}; font-weight: bold; font-size: {_px(8.5)};"
            f" padding: {_px(3)} {_px(4)}; border-bottom: 1px solid {sec}; }}"
            f"table.t td, table.m td {{ font-size: {_px(8.5)}; padding: {_px(2.5)} {_px(4)};"
            f" border-bottom: 1px solid {fio}; }}"
            f"table.m td {{ font-size: {_px(10)}; padding: {_px(3)} {_px(4)}; }}"
            f"table.tl th {{ background: {cab}; color: {t}; font-weight: bold; font-size: {_px(7.5)};"
            f" padding: {_px(2)} {_px(2.5)}; border-bottom: 1px solid {sec}; }}"
            f"table.tl td {{ font-size: {_px(7.5)}; padding: {_px(2)} {_px(2.5)}; border-bottom: 1px solid {fio}; }}"
            f"table.tl td b {{ font-size: {_px(7.5)}; }}"
            f"a {{ color: {t}; font-weight: normal; text-decoration: none; }}"
            "table.t, table.m, table.tl { border-collapse: collapse; }")


def documento(html: str, folha: Folha, contexto, recurso=None) -> DocumentoRelatorio:
    doc = DocumentoRelatorio(contexto, recurso)
    doc.setDefaultFont(fonte_padrao())
    doc.setHtml(html)
    _repetir_cabecalhos(doc)
    doc.setPageSize(QSizeF(LARGURA, folha.altura_pagina))
    return doc


def _repetir_cabecalhos(doc: QTextDocument) -> None:
    """A 1ª linha das tabelas de dados (a que só tem títulos de coluna) se repete no topo de cada folha."""
    from PySide6.QtGui import QTextTable
    raiz = doc.rootFrame()
    pilha = [raiz]
    while pilha:
        quadro = pilha.pop()
        for filho in quadro.childFrames():
            pilha.append(filho)
            if isinstance(filho, QTextTable) and filho.rows() > 2:
                cel = filho.cellAt(0, 0)
                fmt_cel = cel.format()
                # cabeçalho escuro de `relatorios_resultados._tabela` (th com fundo); 1 linha só (com rowspan, nada)
                if fmt_cel.background().color().name().upper() == rc.CABECALHO.upper() and all(
                        filho.cellAt(0, j).rowSpan() == 1 for j in range(filho.columns())):
                    tf = filho.format()
                    tf.setHeaderRowCount(1)
                    filho.setFormat(tf)


def _cabecalho_e_rodape(p: QPainter, folha: Folha, esquerda: str, direita: str, rodape: str, numero: int,
                        total: int) -> None:
    """Como o `_pagina` do memorial: texto 8 pt a 10 pt acima da margem superior e 16 pt abaixo da inferior, fios
    cinza-claro de 0,6 pt a 6 pt e a 8 pt das margens."""
    px = folha.px_por_mm
    pt = px / PT_POR_MM
    c = folha.conteudo
    f = QFont(fonte_padrao())
    f.setPointSizeF(8)
    p.setFont(f)
    p.setPen(QColor(rc.SECUNDARIA))
    p.drawText(QPointF(c.left(), c.top() - 10 * pt), esquerda)
    p.drawText(QPointF(c.left(), c.bottom() + 16 * pt), rodape)
    num = f"{numero} / {total}"
    p.drawText(QPointF(c.right() - p.fontMetrics().horizontalAdvance(num), c.bottom() + 16 * pt), num)
    if direita:
        p.drawText(QPointF(c.right() - p.fontMetrics().horizontalAdvance(direita), c.top() - 10 * pt), direita)
    p.setPen(QPen(QColor(rc.FIO), 0.6 * pt))
    p.drawLine(QPointF(c.left(), c.top() - 6 * pt), QPointF(c.right(), c.top() - 6 * pt))
    p.drawLine(QPointF(c.left(), c.bottom() + 8 * pt), QPointF(c.right(), c.bottom() + 8 * pt))


def _desenhar_paginas(p: QPainter, escritor: QPdfWriter, folha: Folha, doc: QTextDocument, primeira: bool,
                      moldura: Callable[[int], None] | None, contador: list[int]) -> None:
    h = folha.altura_pagina
    for i in range(doc.pageCount()):
        if not (primeira and i == 0):
            escritor.newPage()
        contador[0] += 1
        if moldura is not None:
            moldura(contador[0])
        p.save()
        p.translate(folha.conteudo.left(), folha.conteudo.top())
        p.scale(folha.escala, folha.escala)
        p.translate(0, -i * h)
        p.setClipRect(QRectF(0, i * h, LARGURA, h))
        doc.drawContents(p, QRectF(0, i * h, LARGURA, h))
        p.restore()


@dataclass
class Resultado:
    folhas: int
    secoes: list            # [(Secao, folha inicial)]


def exportar(caminho: str, contexto, paginas: list[tuple[str, str]], *, titulo: str, edificio: str, rodape: str,
             recurso=None, capa_html: str | None = None,
             sumario: Callable[[dict[str, int] | None], str] | None = None,
             como_na_tela: bool = False) -> Resultado:
    """Grava o PDF. `paginas`: [(chave da seção, HTML da tela)]; cada uma começa em folha nova. Com `capa_html`, a
    capa sai na 1ª folha sem cabeçalho; com `sumario(folhas)`, o sumário sai depois da capa com a folha de cada seção
    (chamado uma vez com None para medir, outra com as folhas). `como_na_tela` (PL.4): as cores e o estilo da página
    ficam (os relatórios no layout do TQS), só os atalhos e a navegação saem."""
    escritor = _escritor(caminho, f"{titulo} — {edificio}")
    folha = folha_de(escritor)
    estilo = estilo_de_impressao(folha)

    def papel(html):
        if como_na_tela:
            return rc._NAVEGACAO.sub(lambda m: m.group(2), rc._ACAO.sub("", html))
        return rc.para_impressao(html, estilo=estilo)
    docs = [(chave, documento(papel(html), folha, contexto, recurso)) for chave, html in paginas]
    inicio = 1 if capa_html else 0
    doc_sumario = None
    if sumario is not None:
        doc_sumario = documento(rc.para_impressao(sumario(None), estilo=estilo), folha, contexto, recurso)
        inicio += doc_sumario.pageCount()
    folhas: dict[str, int] = {}
    n = inicio
    for chave, d in docs:
        folhas[chave] = n + 1
        n += d.pageCount()
    total = n
    if sumario is not None:
        doc_sumario = documento(rc.para_impressao(sumario(folhas), estilo=estilo), folha, contexto, recurso)
    esquerda = f"ESTRUTURAS | {titulo} | {edificio}".upper()
    p = QPainter(escritor)
    contador = [0]
    try:
        primeira = True
        if capa_html:
            capa = documento(rc.para_impressao(capa_html, estilo=estilo), folha, contexto, recurso)
            contador[0] += 1
            p.save()
            p.translate(folha.conteudo.left(), folha.conteudo.top())
            p.scale(folha.escala, folha.escala)
            capa.drawContents(p, QRectF(0, 0, LARGURA, folha.altura_pagina))
            p.restore()
            primeira = False

        def moldura(numero: int) -> None:
            _cabecalho_e_rodape(p, folha, esquerda, "", rodape, numero, total)

        for d in ([doc_sumario] if doc_sumario is not None else []) + [d for _c, d in docs]:
            _desenhar_paginas(p, escritor, folha, d, primeira, moldura, contador)
            primeira = False
    finally:
        p.end()
    return Resultado(total, list(folhas.items()))


def exportar_relatorio_completo(caminho: str, contexto, opcoes: rc.Opcoes | None = None, *, data: str,
                                versao: str = "", recurso=None) -> Resultado:
    """O relatório completo do edifício (capa, sumário, capítulos e anexo) num PDF."""
    opcoes = opcoes or rc.Opcoes()
    secoes = rc.roteiro(contexto, opcoes)
    paginas = [(s.numero, rc.para_impressao(rc.pagina_da_secao(s, contexto), s.numero, sufixo=s.situacao))
               for s in secoes]
    nome = getattr(contexto.edificio, "nome", "") or "Edifício"
    revisao = ""
    reg = getattr(contexto, "registro", None)
    rev = getattr(reg, "revisao", None) if reg is not None else None
    if isinstance(rev, int) and rev >= 0:                  # -1 = processamento ainda não registrado
        revisao = f"{rev:02d}"
    r = exportar(caminho, contexto, paginas, titulo=opcoes.titulo, edificio=nome,
                 rodape=f"{opcoes.titulo} · Rev. {revisao or '--'} · {data}", recurso=recurso,
                 capa_html=rc.capa(contexto, opcoes, data, revisao),
                 sumario=lambda folhas: rc.sumario(secoes, folhas))
    # R.7b: marcadores (sumário lateral) com a capa, o sumário e cada seção na folha onde começa
    from estructo.pdf_marcadores import Marcador, gravar_marcadores
    folhas = dict(r.secoes)
    marcadores = [Marcador("Capa", 1)]
    if secoes:
        marcadores.append(Marcador("Sumário", 2))
    marcadores += [Marcador(f"{s.numero} {s.titulo}" + (f" — {s.situacao}" if s.situacao else ""),
                            folhas[s.numero], s.nivel) for s in secoes if s.numero in folhas]
    gravar_marcadores(caminho, marcadores)
    return r
