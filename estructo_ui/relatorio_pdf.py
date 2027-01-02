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
    QTextBlockFormat,
    QTextCursor,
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
                # cabeçalho escuro de `relatorios_resultados._tabela` (th com fundo), de uma ou de duas linhas (RE.1)
                altura = max(filho.cellAt(0, j).rowSpan() for j in range(filho.columns()))
                if fmt_cel.background().color().name().upper() == rc.CABECALHO.upper() and altura <= 2:
                    tf = filho.format()
                    tf.setHeaderRowCount(altura)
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
                      moldura: Callable[[int], None] | None, contador: list[int],
                      continua: bool = False) -> None:
    """`continua`: a primeira folha do documento é a que já está aberta (a da seção anterior)."""
    h = folha.altura_pagina
    for i in range(doc.pageCount()):
        if not (continua and i == 0):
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


ESPACO_ENTRE_SECOES = PX_POR_PT * 14         # entre uma seção e a que continua na mesma folha
SOBRA_MINIMA = 0.7                           # a seção que não cabe inteira só começa até 70 % da altura da folha


def _fim_do_conteudo(doc: QTextDocument) -> float:
    """Onde acaba o conteúdo do documento (px da página, contando as folhas de cima)."""
    layout = doc.documentLayout()
    bloco = doc.lastBlock()
    while bloco.isValid() and not bloco.text().strip():
        bloco = bloco.previous()
    fim = layout.blockBoundingRect(bloco).bottom() if bloco.isValid() else 0.0
    return max([fim, *(layout.frameBoundingRect(q).bottom() for q in doc.rootFrame().childFrames())])


def _comecar_em(doc: QTextDocument, y: float) -> None:
    """Desce o começo do documento para `y` na primeira folha, com um parágrafo vazio dessa altura (o Qt não aplica a
    margem de cima do primeiro parágrafo)."""
    cursor = QTextCursor(doc)
    cursor.movePosition(QTextCursor.MoveOperation.Start)
    cursor.insertBlock()
    cursor.movePosition(QTextCursor.MoveOperation.Start)
    formato = QTextBlockFormat()
    formato.setLineHeight(y, QTextBlockFormat.LineHeightTypes.FixedHeight.value)
    cursor.setBlockFormat(formato)


def _voltar_ao_topo(doc: QTextDocument) -> None:
    """Tira o parágrafo de `_comecar_em`."""
    cursor = QTextCursor(doc)
    cursor.movePosition(QTextCursor.MoveOperation.Start)
    cursor.deleteChar()


def _titulo_solto(doc: QTextDocument, altura: float) -> bool:
    """Um título no pé da folha com a tabela dele na folha seguinte, ou a tabela partida com pouco mais que o título das
    colunas no pé da folha."""
    layout = doc.documentLayout()
    quadros = [layout.frameBoundingRect(q) for q in doc.rootFrame().childFrames()]
    if any(int(q.top() // altura) != int((q.bottom() - 1) // altura) and altura - q.top() % altura < PX_POR_PT * 75
           for q in quadros):
        return True
    tabelas = sorted(q.top() for q in quadros)
    bloco = doc.begin()
    while bloco.isValid():
        if bloco.text().strip() and QTextCursor(bloco).currentTable() is None:
            fim = layout.blockBoundingRect(bloco).bottom()
            seguinte = next((t for t in tabelas if t >= fim - 1), None)
            if seguinte is not None and seguinte - fim < altura / 4 and int(seguinte // altura) != int((fim - 1) // altura):
                return True
        bloco = bloco.next()
    return False


@dataclass
class Resultado:
    folhas: int
    secoes: list            # [(Secao, folha inicial)]


def exportar(caminho: str, contexto, paginas: list[tuple[str, str]], *, titulo: str, edificio: str, rodape: str,
             recurso=None, capa_html: str | None = None,
             sumario: Callable[[dict[str, int] | None], str] | None = None,
             como_na_tela: bool = False, seguidas=(), arrumar=None) -> Resultado:
    """Grava o PDF. `paginas`: [(chave da seção, HTML da tela)]; cada uma começa em folha nova. Com `capa_html`, a
    capa sai na 1ª folha sem cabeçalho; com `sumario(folhas)`, o sumário sai depois da capa com a folha de cada seção
    (chamado uma vez com None para medir, outra com as folhas). `como_na_tela` (PL.4): as cores e o estilo da página
    ficam (os relatórios no layout do TQS), só os atalhos e a navegação saem. `seguidas` (RE.1): as seções que continuam
    na folha da anterior quando sobra espaço nela, sem deixar título separado da tabela. `arrumar(doc, altura)` (MA.1)
    acerta as quebras de folha de cada seção antes de contar as folhas."""
    escritor = _escritor(caminho, f"{titulo} — {edificio}")
    folha = folha_de(escritor)
    estilo = estilo_de_impressao(folha)

    def papel(html):
        if como_na_tela:
            return rc._NAVEGACAO.sub(lambda m: m.group(2), rc._ACAO.sub("", html))
        return rc.para_impressao(html, estilo=estilo)
    docs = [(chave, documento(papel(html), folha, contexto, recurso)) for chave, html in paginas]
    if arrumar is not None:
        for _chave, d in docs:
            arrumar(d, folha.altura_pagina)
    inicio = 1 if capa_html else 0
    doc_sumario = None
    if sumario is not None:
        doc_sumario = documento(rc.para_impressao(sumario(None), estilo=estilo), folha, contexto, recurso)
        inicio += doc_sumario.pageCount()
    folhas: dict[str, int] = {}
    n = inicio
    lugares: set[str] = set()               # as seções que começam na folha da anterior
    livre = 0.0                             # onde acaba o conteúdo da última folha
    for chave, d in docs:
        y = livre + ESPACO_ENTRE_SECOES
        if chave in seguidas and n > inicio:
            cabe = y + _fim_do_conteudo(d) <= folha.altura_pagina
            if cabe or y <= SOBRA_MINIMA * folha.altura_pagina:
                _comecar_em(d, y)
                if _titulo_solto(d, folha.altura_pagina):
                    _voltar_ao_topo(d)
                else:
                    lugares.add(chave)
        fim, paginas_d = _fim_do_conteudo(d), d.pageCount()
        folhas[chave] = n if chave in lugares else n + 1
        if chave in lugares:
            n -= 1                          # a primeira folha dela é a última da anterior
        n += paginas_d
        livre = fim - (paginas_d - 1) * folha.altura_pagina
    total = n
    if sumario is not None:
        doc_sumario = documento(rc.para_impressao(sumario(folhas), estilo=estilo), folha, contexto, recurso)
    esquerda = f"ESTRUTURAS | {titulo} | {edificio}".upper()
    p = QPainter(escritor)
    if not p.isActive():                    # pasta que não existe ou PDF aberto em outro programa: o Qt não avisa
        raise OSError("O arquivo está aberto em outro programa ou a pasta não aceita gravação.")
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

        for chave, d in ([("", doc_sumario)] if doc_sumario is not None else []) + docs:
            _desenhar_paginas(p, escritor, folha, d, primeira, moldura, contador, continua=chave in lugares)
            primeira = False
    finally:
        p.end()
    return Resultado(total, list(folhas.items()))


def exportar_relatorio_completo(caminho: str, contexto, opcoes: rc.Opcoes | None = None, *, data: str,
                                versao: str = "", recurso=None) -> Resultado:
    """O relatório completo do edifício (capa, sumário, capítulos e anexo) num PDF."""
    opcoes = opcoes or rc.Opcoes()
    secoes = rc.roteiro(contexto, opcoes)
    notas: dict[str, str] = {}
    paginas = [(s.numero, rc.para_impressao(rc.pagina_da_secao(s, contexto, opcoes.nivel, notas), s.numero, sufixo=s.situacao))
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
                 sumario=lambda folhas: rc.sumario(secoes, folhas),
                 seguidas={s.numero for s in secoes if s.nivel == 2} if opcoes.nivel != rc.COMPLETO else ())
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
