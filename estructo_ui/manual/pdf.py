"""O manual em PDF A4, com capa e sumário, pela diagramação dos relatórios (`relatorio_pdf`)."""
from __future__ import annotations

from html import escape

from PySide6.QtGui import QImage, QTextBlockFormat, QTextCharFormat, QTextCursor, QTextDocument

from estructo import relatorio_completo as rc
from estructo_ui import relatorio_pdf as rp
from estructo_ui.manual.conteudo import Manual
from estructo_ui.manual.conversor import Estilo
from estructo_ui.manual.sumario import FIGURAS, PARTES, SUMARIO

PAPEL = Estilo(largura=int(rp.LARGURA), texto=rc.TEXTO, secundario=rc.SECUNDARIA, destaque="#17645F", fio=rc.FIO,
               cabecalho=rc.CABECALHO, quadro="#F3F7F6", corpo="20px", pequeno="17px", h1="30px", h2="24px", h3="20px",
               links=False)
FOLGA = 4.0                                       # px entre o alto da folha e o que desce para ela


def _figura(url: str, _contexto):
    return QImage(str(FIGURAS / url.removeprefix("figura:").partition("?")[0])) if url.startswith("figura:") else None


def _sumario(folhas: dict[str, int] | None) -> str:
    html = [f"<style>{PAPEL.css()}</style><h1>Sumário</h1>"]
    for parte, capitulos in PARTES:
        html.append(f"<h3>{escape(parte)}</h3><table width='100%' cellspacing='0' cellpadding='3'>")
        html += [f"<tr><td width='92%' style='font-size:20px'>{escape(c.nome)}{'' if c.pronto else ' (em redação)'}</td>"
                 f"<td align='right' style='font-size:20px'>{(folhas or {}).get(c.chave, '00')}</td></tr>" for c in capitulos]
        html.append("</table>")
    return "".join(html)


def juntar(doc: QTextDocument, altura: float) -> None:
    """Passa para a folha seguinte o que não pode se separar: título e o que vem depois dele, figura e legenda, título e
    primeiras linhas da tabela, linha de tabela e quadro. Desce com margem, porque a quebra de folha do Qt deixa folha em
    branco quando o bloco já está no fim dela."""
    layout = doc.documentLayout()
    doc.pageCount()                                     # diagrama o documento inteiro: mexido pela metade, o Qt perde os parágrafos do fim

    def topo(bloco) -> float:
        return layout.blockBoundingRect(bloco).top()

    def base(bloco) -> float:
        """O pé do bloco, contando a linha que o Qt já passou para a outra folha."""
        ret, linha = layout.blockBoundingRect(bloco), bloco.layout().lineAt(max(bloco.layout().lineCount() - 1, 0))
        return max(ret.bottom(), ret.top() + linha.y() + linha.height()) if linha.isValid() else ret.bottom()

    def fim(bloco) -> float:
        """Até onde `bloco` tem de ficar na mesma folha do que vem antes."""
        tabela = QTextCursor(bloco).currentTable()
        if tabela is not None:
            return fim_da_linha(tabela, min(tabela.rows() - 1, 2 if tabela.rows() > 4 else 3))
        if (bloco.blockFormat().headingLevel() or "\ufffc" in bloco.text()) and bloco.next().isValid():
            return fim(bloco.next())
        ret = layout.blockBoundingRect(bloco)
        return min(ret.bottom(), ret.top() + 60)

    def fim_da_linha(tabela, i: int) -> float:
        """O pé da linha; na última, com a borda: se só ela passa da folha, o Qt repete o cabeçalho sobre o texto seguinte."""
        pe = max(base(tabela.cellAt(i, j).lastCursorPosition().block()) for j in range(tabela.columns()))
        return pe if i < tabela.rows() - 1 else max(pe, layout.frameBoundingRect(tabela).bottom())

    def partido(de: float, ate: float) -> bool:
        return int((de + FOLGA) // altura) != int((ate + FOLGA) // altura)

    def sobra(y: float) -> float:
        """Quanto falta de `y` ao alto da folha seguinte."""
        return altura - y % altura

    def linhas_inteiras(tabela) -> None:
        """Aumenta a linha de cima até a seguinte não caber: o Qt então a leva inteira para a outra folha."""
        for i in range(2, tabela.rows()):
            y = min(topo(tabela.cellAt(i, j).firstCursorPosition().block()) for j in range(tabela.columns()))
            if partido(y, fim_da_linha(tabela, i)):
                for j in range(tabela.columns()):
                    cel = tabela.cellAt(i - 1, j)
                    formato = cel.format().toTableCellFormat()
                    formato.setBottomPadding(formato.bottomPadding() + max(sobra(y) - 8, 0))
                    cel.setFormat(formato)

    bloco = doc.begin()
    while bloco.isValid():
        cursor = QTextCursor(bloco)
        tabela = cursor.currentTable()
        if tabela is not None:
            ret = layout.frameBoundingRect(tabela)
            if partido(ret.top(), fim(bloco)):
                formato = tabela.format()
                formato.setTopMargin(formato.topMargin() + sobra(ret.top()) + FOLGA)
                tabela.setFormat(formato)
            linhas_inteiras(tabela)
            bloco = tabela.lastCursorPosition().block().next()
            continue
        formato = bloco.blockFormat()
        if bloco.position() and (formato.headingLevel() or "\ufffc" in bloco.text()):
            for _ in range(3):                          # a margem se funde com a do que vem antes: nem toda ela desce
                if not partido(topo(bloco), fim(bloco)):
                    break
                formato.setTopMargin(formato.topMargin() + sobra(topo(bloco)) + FOLGA)
                cursor.setBlockFormat(formato)
        bloco = bloco.next()
    if not doc.lastBlock().text():                      # o parágrafo vazio depois da última tabela abriria outra folha
        formato = doc.lastBlock().blockFormat()
        formato.setLineHeight(1, QTextBlockFormat.LineHeightTypes.FixedHeight.value)
        formato.setTopMargin(0)
        formato.setBottomMargin(0)
        fonte = QTextCharFormat()
        fonte.setFontPointSize(1)
        cursor = QTextCursor(doc.lastBlock())
        cursor.setBlockFormat(formato)
        cursor.setBlockCharFormat(fonte)
        if quadros := doc.rootFrame().childFrames():
            formato = quadros[-1].frameFormat()
            formato.setBottomMargin(0)
            quadros[-1].setFrameFormat(formato)


def exportar(caminho: str, manual: Manual, versao: str = "", data: str = "") -> rp.Resultado:
    capa = (f"<style>{PAPEL.css()}</style><p style='font-size:60px'>&nbsp;</p><p class='capa'>Manual do Estructo</p>"
            f"<p class='sub'>Modelagem, análise, dimensionamento e detalhamento de estruturas</p>"
            f"<p><img src='figura:exemplo_3d.png' width='{PAPEL.largura}'></p>"
            f"<p class='topo'>Versão {escape(versao or '—')}{f' · {escape(data)}' if data else ''}</p>")
    paginas = [(c.chave, f"<html><body>{manual.pagina(c, PAPEL).html}</body></html>") for c in SUMARIO]
    return rp.exportar(caminho, None, paginas, titulo="Manual do Estructo", edificio=f"versão {versao}" if versao else "",
                       rodape="Manual do Estructo" + (f" · {data}" if data else ""), recurso=_figura, capa_html=capa,
                       sumario=_sumario, como_na_tela=True, arrumar=juntar)
