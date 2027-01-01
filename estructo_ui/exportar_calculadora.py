"""P.12d6: «Detalhe DXF» e «Memorial PDF» em todas as calculadoras (pedido do Eng. Rodrigo, 07/12/2026: «para todas,
adicione um botão para exportar o detalhe em dxf» e «detalhe de armaduras e memorial de cálculo»).

- Detalhe DXF: os `DocumentoDesenho` que a calculadora já desenha (o mesmo detalhe do elemento lançado), gravados por
  `desenho.dxf_documento.exportar` (R2018, Romans, camadas do escritório). Mais de um documento (plantas positiva e
  negativa, trechos do muro): um arquivo por documento, com o nome dele no fim.
- Memorial PDF: o padrão de papel dos relatórios (`relatorio_pdf`, A4 do PADRAO-MEMORIAL-PDF), com os dados de
  entrada (os campos da lateral, como estão), a figura e os resultados da tela (memória, tabelas, indicadores e
  avisos), na ordem em que aparecem. Nada é recalculado: o memorial é o retrato do último Calcular.
- Só exporta o resultado em dia: com os dados mudados depois do Calcular (ou sem cálculo), o botão avisa e não grava.
"""
from __future__ import annotations

import datetime as _dt
import html
import re
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import (
    QAbstractButton,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTabWidget,
    QTextEdit,
    QWidget,
)

from estructo_ui.tema.qt import icone_claro

TITULO_PDF = "MEMORIAL DE CÁLCULO"
SEM_RESULTADO = "Clique em Calcular (F5) antes de exportar: o detalhe e o memorial saem do último cálculo em dia."
# classes de figura (croquis, seção, diagramas): entram no memorial como imagem
FIGURAS = ("Croqui", "DesenhoSecao", "DiagramaTensoes", "CroquiSecao", "SecaoEsquematica", "CroquiBarra", "FiguraDaLigacao", "DiagramaMomentoRotacao",
           "FiguraDaBarra", "CroquiTravessas")
TAMANHO_FIGURA = QSize(900, 560)


class ErroExportacao(Exception):
    """A exportação não tem o que gravar (sem resultado em dia ou o detalhe não sai); a mensagem vai para a tela."""


# --- memorial: a tela em HTML --------------------------------------------------------------------------------------
def _texto_do_campo(w: QWidget) -> str | None:
    """O valor que o campo mostra, com a unidade; None para o que não é campo de entrada."""
    from estructo_ui.entrada import CampoNumerico
    if isinstance(w, CampoNumerico):
        return f"{w.editor.text()} {w.rotulo_unidade.text()}".strip()
    if isinstance(w, (QDoubleSpinBox, QSpinBox)):
        return w.text().strip()
    if isinstance(w, QComboBox):
        return w.currentText()
    if isinstance(w, QCheckBox):
        return "Sim" if w.isChecked() else "Não"
    if isinstance(w, QLineEdit):
        return w.text()
    if hasattr(w, "valor") and hasattr(w, "texto_atual"):            # chaves e seletores da AB.6b
        return str(w.texto_atual())
    return None


def _visivel(w: QWidget, raiz: QWidget) -> bool:
    return w is raiz or w.isVisibleTo(raiz) or not w.isHidden()


def _e_figura(w: QWidget) -> bool:
    return any(c.__name__ in FIGURAS for c in type(w).__mro__)


def _corpo_html(texto: str) -> str:
    """O corpo do HTML de uma memória da tela, sem as fontes e tamanhos da tela (o papel usa o estilo do memorial)."""
    m = re.search(r"<body[^>]*>(.*)</body>", texto, re.S | re.I)
    corpo = m.group(1) if m else texto
    corpo = re.sub(r"font-(size|family):[^;\"']*;?", "", corpo)
    return re.sub(r"<table([^>]*)>", lambda t: "<table class='t' cellspacing='0' width='100%'>", corpo)


def _tabela(t: QTableWidget) -> str:
    if t.rowCount() == 0 or t.columnCount() == 0:
        return ""
    colunas = [c for c in range(t.columnCount()) if not t.isColumnHidden(c)]
    cab = []
    for c in colunas:
        item = t.horizontalHeaderItem(c)
        cab.append(html.escape((item.text() if item else "").replace("\n", " ")))
    vert = [t.verticalHeaderItem(r) for r in range(t.rowCount())]
    tem_vert = t.verticalHeader().isVisibleTo(t) and any(v is not None and v.text() for v in vert)
    linhas = []
    for r in range(t.rowCount()):
        if t.isRowHidden(r):
            continue
        cel = []
        if tem_vert:
            cel.append(f"<td><b>{html.escape(vert[r].text() if vert[r] else '')}</b></td>")
        for c in colunas:
            item, w = t.item(r, c), t.cellWidget(r, c)
            texto = item.text() if item is not None else (_texto_do_campo(w) or "") if w is not None else ""
            cel.append(f"<td>{html.escape(texto)}</td>")
        linhas.append("<tr>" + "".join(cel) + "</tr>")
    topo = ("<th></th>" if tem_vert else "") + "".join(f"<th>{c}</th>" for c in cab)
    return (f"<table class='t' cellspacing='0' width='100%'><thead><tr>{topo}</tr></thead>"
            + "".join(linhas) + "</table>")


class Memorial:
    """Percorre a tela na ordem visual e monta o HTML; as figuras viram imagens (`imagens`, url → QImage)."""

    def __init__(self) -> None:
        self.imagens: dict[str, QImage] = {}

    def figura(self, w: QWidget) -> str:
        if hasattr(w, "imagem_do_memorial"):                  # vista VTK: o `render` do Qt não a alcança
            img = w.imagem_do_memorial(TAMANHO_FIGURA.width(), TAMANHO_FIGURA.height())
        else:
            img = QImage(TAMANHO_FIGURA, QImage.Format.Format_ARGB32)
            img.fill(QColor("white"))
            antes = w.size()
            w.resize(TAMANHO_FIGURA)
            w.render(img)
            w.resize(antes)
        url = f"figura:{len(self.imagens) + 1}"
        self.imagens[url] = img
        return f"<p align='center'><img src='{url}' width='600'></p>"

    def html(self, w: QWidget, raiz: QWidget | None = None) -> str:
        raiz = raiz or w
        partes: list[str] = []
        self._widget(w, raiz, partes)
        return "\n".join(p for p in partes if p)

    def _layout(self, lay: QLayout, raiz: QWidget, partes: list[str]) -> None:
        if isinstance(lay, QFormLayout):
            linhas = []
            for i in range(lay.rowCount()):
                rot = lay.itemAt(i, QFormLayout.ItemRole.LabelRole)
                campo = lay.itemAt(i, QFormLayout.ItemRole.FieldRole) or lay.itemAt(i, QFormLayout.ItemRole.SpanningRole)
                cw = campo.widget() if campo is not None else None
                if cw is None or not _visivel(cw, raiz):
                    continue
                if not cw.isEnabled() and _texto_do_campo(cw) is not None:     # campo que não vale (ex.: mesa sem T)
                    continue
                valor = _texto_do_campo(cw)
                rotulo = rot.widget().text() if rot is not None and isinstance(rot.widget(), QLabel) else ""
                if valor is None:
                    if isinstance(cw, QCheckBox):
                        valor = "Sim" if cw.isChecked() else "Não"
                    else:
                        self._widget(cw, raiz, partes)
                        continue
                if isinstance(cw, QCheckBox) and not rotulo:
                    rotulo = cw.text()
                linhas.append(f"<tr><td width='60%'>{html.escape(rotulo)}</td><td>{html.escape(valor)}</td></tr>")
            if linhas:
                partes.append("<table class='t' cellspacing='0' width='100%'>" + "".join(linhas)
                              + "</table>")
            return
        for i in range(lay.count()):
            item = lay.itemAt(i)
            if item.widget() is not None:
                self._widget(item.widget(), raiz, partes)
            elif item.layout() is not None:
                self._layout(item.layout(), raiz, partes)

    def _widget(self, w: QWidget, raiz: QWidget, partes: list[str]) -> None:
        from estructo_ui.ferramenta_isolada import CartaoIndicador, FaixaAviso, FaixaEstado, SecaoRecolhivel
        from estructo_ui.janelas.esquema_3d import QuadroEsquema
        if not _visivel(w, raiz) or isinstance(w, QAbstractButton) and not isinstance(w, QCheckBox):
            return
        if isinstance(w, (FaixaEstado, FaixaAviso)):          # a situação já sai no topo dos resultados
            return
        if _e_figura(w):
            partes.append(self.figura(w))
            return
        if isinstance(w, QuadroEsquema):                      # a figura cotada, mesmo com o 3D à vista na tela
            partes.append(self.figura(w.plana))
            return
        if isinstance(w, CartaoIndicador):
            titulo = w.findChild(QLabel, "tituloIndicador")
            detalhe = w.detalhe.text() if not w.detalhe.isHidden() else ""
            partes.append(f"<p><b>{html.escape(titulo.text() if titulo else '')}:</b> {html.escape(w.valor.text())}"
                          + (f" — {html.escape(detalhe)}" if detalhe else "") + "</p>")
            return
        if isinstance(w, SecaoRecolhivel):
            partes.append(f"<h3>{html.escape(w.titulo)}</h3>")
            self._layout(w.layout_conteudo, raiz, partes)
            return
        if isinstance(w, QTabWidget):
            for i in range(w.count()):
                if not w.isTabVisible(i):
                    continue
                inicio = len(partes)
                self._widget(w.widget(i), w.widget(i), partes)
                if len(partes) > inicio:
                    partes.insert(inicio, f"<h3>{html.escape(w.tabText(i))}</h3>")
            return
        if isinstance(w, QStackedWidget):
            if w.currentWidget() is not None:
                self._widget(w.currentWidget(), raiz, partes)
            return
        if isinstance(w, QSplitter):
            for i in range(w.count()):
                self._widget(w.widget(i), raiz, partes)
            return
        if isinstance(w, QScrollArea):
            if w.widget() is not None:
                self._widget(w.widget(), w.widget(), partes)
            return
        if isinstance(w, QTableWidget):
            partes.append(_tabela(w))
            return
        if isinstance(w, QTextEdit):
            if w.toPlainText().strip():
                partes.append(_corpo_html(w.toHtml()))
            return
        if isinstance(w, QListWidget):
            itens = [w.item(i).text() for i in range(w.count()) if not w.item(i).isHidden()]
            if itens:
                partes.append("<ul>" + "".join(f"<li>{html.escape(t)}</li>" for t in itens) + "</ul>")
            return
        if isinstance(w, QLabel):
            texto = w.text().strip()
            if texto and w.objectName() not in ("simboloCartao", "simboloSecao", "chevronSecao"):
                rico = "<" in texto and w.textFormat() != Qt.TextFormat.PlainText
                partes.append(f"<p>{texto if rico else html.escape(texto)}</p>")
            return
        if _texto_do_campo(w) is not None:
            return
        if w.layout() is not None:
            self._layout(w.layout(), raiz, partes)


def paginas(titulo: str, nome: str, entrada: QWidget | None, resultados: QWidget | None,
            situacao: str = "") -> tuple[list[tuple[str, str]], dict[str, QImage]]:
    """([(chave, HTML)], imagens) do memorial: dados de entrada e resultados da tela."""
    m = Memorial()
    cab = (f"<h1>{html.escape(titulo)}{(' — ' + html.escape(nome)) if nome else ''}</h1>"
           "<p>Cálculo isolado, fora do modelo do edifício. Os valores são os do último Calcular da calculadora; "
           "as unidades são as da tela.</p>")
    saida = []
    if entrada is not None:
        saida.append(("Dados de entrada", cab + "<h2>1 Dados de entrada</h2>" + m.html(entrada)))
    if resultados is not None:
        topo = "" if entrada is not None else cab
        sit = f"<p><b>Situação:</b> {html.escape(situacao)}</p>" if situacao else ""
        saida.append(("Resultados", topo + "<h2>2 Resultados</h2>" + sit + m.html(resultados)))
    return [(c, f"<html><head><style></style></head><body>{h}</body></html>") for c, h in saida], m.imagens


def _atualizado() -> str:
    from estructo_ui.ferramenta_isolada import ATUALIZADO
    return ATUALIZADO


def _faixa(janela: QWidget):
    from estructo_ui.ferramenta_isolada import FaixaEstado
    return janela.findChild(FaixaEstado)


def _texto_da_faixa(janela: QWidget) -> str:
    f = _faixa(janela)
    if f is None:
        return ""
    textos = [w.text() for w in (f.titulo, f.texto) if w.text().strip()]
    return ": ".join(re.sub(r"<[^>]+>", "", t) for t in textos)


def lados_da_janela(janela: QWidget) -> tuple[QWidget | None, QWidget | None]:
    """(entrada, resultados) das calculadoras no padrão P.12d: o divisor com a lateral rolável à esquerda."""
    for d in janela.findChildren(QSplitter):
        if d.count() >= 2 and isinstance(d.widget(0), QScrollArea):
            return d.widget(0).widget(), d.widget(1)
    return None, None


# --- gravação ------------------------------------------------------------------------------------------------------
def _seguro(nome: str) -> str:
    return re.sub(r"[^\w\-]+", "_", nome, flags=re.UNICODE).strip("_") or "detalhe"


def gravar_dxf(documentos: list, caminho: str) -> list[str]:
    """Grava os documentos; mais de um: `<caminho sem .dxf>-<nome do documento>.dxf`. Devolve os arquivos gravados."""
    from estructo.desenho import dxf_documento as dx
    if not documentos:
        raise ErroExportacao("Esta calculadora não tem detalhe para exportar.")
    base = Path(caminho)
    if base.suffix.lower() != ".dxf":
        base = base.with_suffix(".dxf")
    gravados = []
    for k, doc in enumerate(documentos, 1):
        alvo = base if len(documentos) == 1 else base.with_name(
            f"{base.stem}-{_seguro(getattr(doc, 'nome', '') or str(k))}.dxf")
        dx.exportar(doc, str(alvo))
        gravados.append(str(alvo))
    return gravados


def gravar_pdf(pags: list[tuple[str, str]], imagens: dict, caminho: str, titulo: str, nome: str) -> str:
    from estructo_ui import relatorio_pdf as rp
    alvo = caminho if caminho.lower().endswith(".pdf") else caminho + ".pdf"
    data = _dt.date.today().strftime("%d/%m/%Y")
    rp.exportar(alvo, None, pags, titulo=TITULO_PDF, edificio=titulo.upper(),
                rodape=f"{titulo}{(' ' + nome) if nome else ''} · {data}",
                recurso=lambda url, _ctx: imagens.get(url))
    return alvo


class Exportador:
    """Os dois botões do cabeçalho de uma calculadora e as ações deles.

    `em_dia()`: há resultado do último Calcular com as entradas atuais. `documentos()`: os `DocumentoDesenho` do
    detalhe (None = a calculadora ainda não tem detalhe: o botão fica cinza, «em construção», como no ribbon).
    `memorial()`: (entrada, resultados) — os widgets da tela que o memorial percorre. `antes_do_memorial()`: chamado
    antes de o memorial ler a tela (a laje troca as plantas rápidas pelas otimizadas)."""

    def __init__(self, janela: QWidget, titulo: str, *, em_dia: Callable[[], bool] | None = None,
                 memorial: Callable[[], tuple[QWidget | None, QWidget | None]] | None = None,
                 documentos: Callable[[], list] | None = None, nome: Callable[[], str] = lambda: "",
                 situacao: Callable[[], str] | None = None,
                 antes_do_memorial: Callable[[], object] | None = None) -> None:
        self.janela, self.titulo = janela, titulo
        self.em_dia = em_dia or (lambda: _faixa(janela) is not None and _faixa(janela).estado == _atualizado())
        self._memorial = memorial or (lambda: lados_da_janela(janela))
        self._documentos = documentos
        self.nome = nome
        self.situacao = situacao or (lambda: _texto_da_faixa(janela))
        # item 11 (13/12/2026): o que a calculadora acaba antes de o memorial ler a tela (a laje otimiza os textos)
        self.antes_do_memorial = antes_do_memorial
        self.botao_dxf = QPushButton("Detalhe DXF")
        self.botao_dxf.setObjectName("botaoDetalheDxf")
        self.botao_dxf.setIcon(icone_claro("exportar_dxf"))
        self.botao_dxf.setToolTip("Exporta o detalhe de armaduras do último cálculo em DXF (R2018)")
        self.botao_dxf.clicked.connect(lambda *_: self.exportar_dxf())
        if documentos is None:
            self.botao_dxf.setEnabled(False)
            self.botao_dxf.setToolTip("Detalhe de armaduras desta calculadora em construção")
        self.botao_pdf = QPushButton("Memorial PDF")
        self.botao_pdf.setObjectName("botaoMemorialPdf")
        self.botao_pdf.setIcon(icone_claro("memorial"))
        self.botao_pdf.setToolTip("Exporta o memorial de cálculo do último cálculo em PDF (A4)")
        self.botao_pdf.clicked.connect(lambda *_: self.exportar_pdf())
        for b in (self.botao_dxf, self.botao_pdf):
            b.setProperty("papel", "secundario")
            b.setMinimumHeight(40)                       # botões grandes (AB.1), na altura do Calcular
            b.setIconSize(QSize(20, 20))

    def no_cabecalho(self, cabecalho) -> "Exportador":
        """Põe os dois botões no cabeçalho, antes do Calcular (a ação principal fica por último)."""
        lay = cabecalho.acoes
        for k, b in enumerate((self.botao_dxf, self.botao_pdf)):
            lay.insertWidget(k, b)
        return self

    def _caminho(self, extensao: str, filtro: str) -> str | None:
        sugestao = f"{_seguro(self.titulo)}{('-' + _seguro(self.nome())) if self.nome() else ''}.{extensao}"
        caminho, _f = QFileDialog.getSaveFileName(self.janela, f"Exportar {extensao.upper()}", sugestao, filtro)
        return caminho or None

    def _aviso(self, texto: str) -> None:
        QMessageBox.warning(self.janela, self.titulo, texto)

    def exportar_dxf(self, caminho: str | None = None) -> list[str] | None:
        try:
            if not self.em_dia():
                raise ErroExportacao(SEM_RESULTADO)
            try:
                docs = self._documentos() if self._documentos is not None else []
            except ValueError as erro:         # o detalhe não sai deste resultado (`calculadoras_detalhe.SemDetalhe`)
                raise ErroExportacao(str(erro)) from erro
            caminho = caminho or self._caminho("dxf", "DXF (*.dxf)")
            if caminho is None:
                return None
            return gravar_dxf(docs, caminho)
        except ErroExportacao as erro:
            self._aviso(str(erro))
        except (OSError, ValueError) as erro:
            self._aviso(f"Não foi possível gravar o DXF: {erro}")
        return None

    def exportar_pdf(self, caminho: str | None = None) -> str | None:
        try:
            if not self.em_dia():
                raise ErroExportacao(SEM_RESULTADO)
            caminho = caminho or self._caminho("pdf", "PDF (*.pdf)")
            if caminho is None:
                return None
            if self.antes_do_memorial is not None:
                self.antes_do_memorial()
            entrada, resultados = self._memorial()
            pags, imagens = paginas(self.titulo, self.nome(), entrada, resultados, self.situacao())
            return gravar_pdf(pags, imagens, caminho, self.titulo, self.nome())
        except ErroExportacao as erro:
            self._aviso(str(erro))
        except (OSError, ValueError) as erro:
            self._aviso(f"Não foi possível gravar o PDF: {erro}")
        return None
