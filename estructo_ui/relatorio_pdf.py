"""R.7: diagramação dos relatórios em PDF A4 (o mesmo HTML da janela de Relatórios, desenhado pelo Qt).

O conteúdo e a ordem vêm de `estructo.relatorio_completo` (sem Qt). Aqui:
- cada seção é um `QTextDocument` com os gráficos da janela (barras, roscas, croqui do arranjo…) como recursos;
- a página da tela (1150 px de largura) é reduzida para a largura útil do A4, e o Qt pagina o documento sem cortar
  linha de texto nem linha de tabela ao meio (a exportação antiga cortava a página a cada altura fixa);
- o cabeçalho de colunas de cada tabela se repete no topo da folha seguinte;
- cabeçalho e rodapé em todas as folhas, menos na capa: «ESTRUTURAS | <título> | <edifício>» e «Estructo <versão> ·
  <data>» com «folha / total», fios finos, como o padrão do memorial da família;
- o título de cada página com as maiúsculas de 4 mm no papel (regra 7 do projeto).
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import QMarginsF, QRectF, QSizeF, Qt, QUrl
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QPageLayout,
    QPageSize,
    QPainter,
    QPdfWriter,
    QPen,
    QTextDocument,
)

from estructo import relatorio_completo as rc
from estructo import relatorios_resultados as rr

LARGURA = 1000                         # px da página da tela na largura útil do A4 (corpo de 10 pt da tela ≈ 8 pt no papel)
MARGENS_MM = (15.0, 12.0, 12.0, 12.0)  # esquerda, direita, superior, inferior
FAIXA_CABECALHO_MM = 9.0               # cabeçalho acima do conteúdo
FAIXA_RODAPE_MM = 8.0                  # rodapé abaixo do conteúdo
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
    util: QRectF            # área entre as margens
    conteudo: QRectF        # área entre o cabeçalho e o rodapé
    escala: float           # px do escritor por px da página da tela
    px_por_mm: float        # px do escritor por mm

    @property
    def altura_pagina(self) -> float:
        """Altura da folha na unidade da página da tela (px)."""
        return self.conteudo.height() / self.escala


def _escritor(caminho: str, titulo: str) -> QPdfWriter:
    escritor = QPdfWriter(caminho)
    escritor.setResolution(RESOLUCAO)
    esq, dir_, sup, inf = MARGENS_MM
    escritor.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Portrait,
                                       QMarginsF(esq, sup, dir_, inf), QPageLayout.Unit.Millimeter))
    escritor.setTitle(titulo)
    escritor.setCreator("Estructo")
    return escritor


def folha_de(escritor: QPdfWriter) -> Folha:
    r = escritor.pageLayout().paintRectPixels(escritor.resolution())
    util = QRectF(0, 0, r.width(), r.height())
    px_mm = escritor.resolution() / 25.4
    conteudo = QRectF(0, FAIXA_CABECALHO_MM * px_mm, util.width(),
                      util.height() - (FAIXA_CABECALHO_MM + FAIXA_RODAPE_MM) * px_mm)
    return Folha(util, conteudo, util.width() / LARGURA, px_mm)


def fonte_padrao() -> QFont:
    return QTextDocument().defaultFont()


def estilo_de_impressao(folha: Folha, fonte: QFont | None = None) -> str:
    """CSS acrescentado ao da tela: o título (h1) com as maiúsculas de `ALTURA_TITULO_MM` no papel."""
    f = QFont(fonte or fonte_padrao())
    f.setPixelSize(100)
    f.setWeight(QFont.Weight.DemiBold)
    razao = QFontMetricsF(f).capHeight() / 100.0 or 0.716
    px_da_tela_por_mm = folha.px_por_mm / folha.escala
    h1 = rc.ALTURA_TITULO_MM * px_da_tela_por_mm / razao
    return (f"h1 {{ font-size: {h1:.0f}px; margin: 0 0 6px 0; }}"
            f"h1.capa {{ font-size: {h1 * 1.6:.0f}px; }}"
            "table.t { page-break-inside: auto; }")


def documento(html: str, folha: Folha, contexto, recurso=None) -> DocumentoRelatorio:
    doc = DocumentoRelatorio(contexto, recurso)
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
                if fmt_cel.background().color().name().upper() == rr.COR["cabecalho"].upper() and all(
                        filho.cellAt(0, j).rowSpan() == 1 for j in range(filho.columns())):
                    tf = filho.format()
                    tf.setHeaderRowCount(1)
                    filho.setFormat(tf)


def _cabecalho_e_rodape(p: QPainter, folha: Folha, esquerda: str, direita: str, rodape: str, numero: int,
                        total: int) -> None:
    px = folha.px_por_mm
    f = QFont(fonte_padrao())
    f.setPointSizeF(7.5)
    p.setFont(f)
    cinza = QColor(rr.COR["secundario"])
    p.setPen(cinza)
    topo = QRectF(0, 0, folha.util.width(), FAIXA_CABECALHO_MM * px - 2.5 * px)
    p.drawText(topo, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom), esquerda)
    p.drawText(topo, int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom), direita)
    p.setPen(QPen(QColor(rr.COR["borda"]), 0.25 * px))
    y = FAIXA_CABECALHO_MM * px - 1.5 * px
    p.drawLine(0, int(y), int(folha.util.width()), int(y))
    y2 = folha.conteudo.bottom() + 1.5 * px
    p.drawLine(0, int(y2), int(folha.util.width()), int(y2))
    p.setPen(cinza)
    base = QRectF(0, y2 + 1.0 * px, folha.util.width(), FAIXA_RODAPE_MM * px)
    p.drawText(base, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop), rodape)
    p.drawText(base, int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop), f"{numero} / {total}")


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
             sumario: Callable[[dict[str, int] | None], str] | None = None) -> Resultado:
    """Grava o PDF. `paginas`: [(chave da seção, HTML da tela)]; cada uma começa em folha nova. Com `capa_html`, a
    capa sai na 1ª folha sem cabeçalho; com `sumario(folhas)`, o sumário sai depois da capa com a folha de cada seção
    (chamado uma vez com None para medir, outra com as folhas)."""
    escritor = _escritor(caminho, f"{titulo} — {edificio}")
    folha = folha_de(escritor)
    estilo = estilo_de_impressao(folha)
    docs = [(chave, documento(rc.para_impressao(html, estilo=estilo), folha, contexto, recurso))
            for chave, html in paginas]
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
    esquerda = f"ESTRUTURAS  |  {titulo.upper()}  |  {edificio}"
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
    paginas = [(s.numero, rc.para_impressao(rc.pagina_da_secao(s, contexto), s.numero)) for s in secoes]
    nome = getattr(contexto.edificio, "nome", "") or "Edifício"
    revisao = ""
    reg = getattr(contexto, "registro", None)
    rev = getattr(reg, "revisao", None) if reg is not None else None
    if isinstance(rev, int) and rev >= 0:                  # -1 = processamento ainda não registrado
        revisao = f"R{rev:02d}"
    return exportar(caminho, contexto, paginas, titulo=opcoes.titulo, edificio=nome,
                    rodape=f"Estructo {versao} · {data}".replace("  ", " "), recurso=recurso,
                    capa_html=rc.capa(contexto, opcoes, data, revisao),
                    sumario=lambda folhas: rc.sumario(secoes, folhas))
