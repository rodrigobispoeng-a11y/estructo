"""MET.31: «Exportar para CNC» — escolher as peças da estrutura metálica, conferir o contorno e os furos de cada uma e gravar os arquivos da
máquina (NC no padrão DSTV e DXF das chapas) e a lista de peças para o programa de produção. A janela não muda o modelo."""
from __future__ import annotations

import math
from itertools import groupby
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from estructo.aco import cnc_dstv as nc
from estructo.aco import fabricacao as fb
from estructo.aplicacoes import exportar_cnc as ec
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

COLUNAS = ("Marca", "Tipo", "Peça", "Aço", "Qtd.", "Conjuntos", "Observação")
FACES = {"v": "Alma", "o": "Mesa de cima", "u": "Mesa de baixo", "h": "Alma"}
NOMES = {"L": {"v": "Aba em pé", "u": "Aba deitada"}, "B": {"v": "Chapa"}, "RO": {"v": "Tubo desenvolvido"}, "C": {"v": "Enrijecedores"},
         "M": {"v": "Frente", "h": "Trás"}}
OBSERVACAO = len(COLUNAS) - 1


def _caminho(c: nc.Contorno) -> QPainterPath:
    """O contorno em mm, com os arcos."""
    caminho = QPainterPath(QPointF(c.pontos[0].x, c.pontos[0].y))
    mao = -1.0 if c.face in nc.ESPELHADAS else 1.0
    for p, q in zip(c.pontos, c.pontos[1:]):
        corda = math.dist((p.x, p.y), (q.x, q.y))
        if not p.raio or corda < 1e-6 or p.marca == "w" or q.marca == "w":
            caminho.lineTo(q.x, q.y)
            continue
        r, s = abs(p.raio), math.copysign(1.0, p.raio) * mao
        meia = math.asin(min(1.0, corda / 2 / r))
        ax, ay = (q.x - p.x) / corda, (q.y - p.y) / corda
        k = r * math.cos(meia) * s
        cx, cy = (p.x + q.x) / 2 - ay * k, (p.y + q.y) / 2 + ax * k
        inicio = math.degrees(math.atan2(p.y - cy, p.x - cx))
        # o Qt conta os ângulos com o y para baixo
        caminho.arcTo(QRectF(cx - r, cy - r, 2 * r, 2 * r), -inicio, -math.degrees(2 * meia) * s)
    return caminho


class FacesDaPeca(QWidget):
    """As faces da peça escolhida, uma embaixo da outra e numa escala só, como a máquina as recebe."""
    MARGEM, ENTRE, TITULO = 16.0, 14.0, 18.0

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("facesDaPeca")
        self.setMinimumSize(320, 200)
        self.peca: nc.PecaCNC | None = None
        self.gabaritos: list = []
        self.recado = "Clique numa peça para ver as faces dela."

    def mostrar(self, peca, recado: str = "", gabaritos=()) -> None:
        self.peca, self.recado, self.gabaritos = peca, recado, list(gabaritos)
        self.update()

    def _faces(self) -> list[tuple[str, float]]:
        p = self.peca
        usadas = {c.face for c in p.contornos}
        altura = {f: max(q.y for c in p.contornos if c.face == f for q in c.pontos) for f in usadas}
        return [(f, altura[f]) for f in "ovuh" if f in usadas]

    def paintEvent(self, _evento) -> None:
        g = QPainter(self)
        g.setRenderHint(QPainter.RenderHint.Antialiasing)
        g.fillRect(self.rect(), QColor(CORES.fundo_vista))
        if self.peca is None and self.gabaritos:
            self._gabaritos(g)
            return
        if self.peca is None:
            g.setPen(QColor(CORES.texto_secundario))
            g.drawText(self.rect().adjusted(16, 16, -16, -16), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self.recado)
            return
        faces = self._faces()
        w, h = self.width() - 2 * self.MARGEM, self.height() - 2 * self.MARGEM - len(faces) * self.TITULO - (len(faces) - 1) * self.ENTRE
        soma = sum(a for _f, a in faces)
        escala = min(h / soma, w / self.peca.comprimento)
        y = self.MARGEM
        nomes = {**FACES, **NOMES.get(self.peca.codigo, {})}
        for face, altura in faces:
            g.setPen(QColor(CORES.texto_secundario))
            furos = sum(f.face == face for f in self.peca.furos)
            g.drawText(QRectF(self.MARGEM, y, w, self.TITULO), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                       f"{nomes[face]}" + (f", {furos} furo{'s' if furos > 1 else ''}" if furos else "") + (self._dobras() if face == "v" else ""))
            y += self.TITULO
            self._face(g, face, altura, escala, y)
            y += altura * escala + self.ENTRE

    def _dobras(self) -> str:
        """Ângulo e raio de cada linha de dobra, na ordem em que aparecem."""
        from estructo.unidades import formatar_numero as n
        partes = [f"{n(abs(d.angulo), 1).removesuffix(',0')}° para {'cima' if d.angulo > 0 else 'baixo'}, raio {n(d.raio, 1).removesuffix(',0')}"
                  for d in self.peca.dobras]
        varias, juntas = len(partes) > 1, [(x, len(list(xs))) for x, xs in groupby(partes)]
        partes = [f"{vezes} × {x}" if vezes > 1 else x for x, vezes in juntas]
        return f"; {'dobras' if varias else 'dobra'}: " + "; ".join(partes) if partes else ""

    def _gabaritos(self, g: QPainter) -> None:
        """MET.34c: as pontas do tubo abertas no papel, lado a lado e na mesma escala."""
        n, entre = len(self.gabaritos), 40.0
        w, h = self.width() - 2 * self.MARGEM - (n - 1) * entre, self.height() - 2 * self.MARGEM - self.TITULO
        escala = min(w / sum(x.largura for x in self.gabaritos), h / max(x.altura for x in self.gabaritos))
        x0 = self.MARGEM
        for x in self.gabaritos:
            g.setPen(QColor(CORES.texto_secundario))
            g.drawText(QRectF(x0, self.MARGEM, max(x.largura * escala, 240.0), self.TITULO), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                       f"Gabarito, {x.nome}: {x.largura:.0f} × {x.altura:.0f} mm")
            g.save()
            g.translate(x0, self.MARGEM + self.TITULO + x.altura * escala)
            g.scale(escala, -escala)
            for largura, cor, linhas in ((1.3, CORES.texto, False), (0.8, CORES.texto_secundario, True)):
                caneta = QPen(QColor(cor), largura)
                caneta.setCosmetic(True)
                g.setPen(caneta)
                cheio = QColor(CORES.petroleo)
                cheio.setAlpha(46)
                g.setBrush(cheio)
                for f in x.faixas:
                    if linhas:
                        for a, b, _nome in f.geratrizes:
                            g.drawLine(QPointF(a, 0.0), QPointF(a, b))
                    else:
                        g.drawPolygon([QPointF(f.x0, 0.0), *(QPointF(*q) for q in f.curva), QPointF(f.x1, 0.0)])
            g.restore()
            x0 += x.largura * escala + entre

    def _face(self, g: QPainter, face: str, altura: float, escala: float, y: float) -> None:
        g.save()
        # vista de fora: em cima e atrás a face está espelhada
        if face in nc.ESPELHADAS:
            g.translate(self.MARGEM, y)
            g.scale(escala, escala)
        else:
            g.translate(self.MARGEM, y + altura * escala)
            g.scale(escala, -escala)
        corpo = QPainterPath()
        for c in self.peca.contornos:
            if c.face == face:
                corpo = corpo.united(_caminho(c)) if c.bloco == nc.EXTERNO else corpo.subtracted(_caminho(c))
        for f in self.peca.furos:
            if f.face == face:
                corpo = corpo.subtracted(self._furo(f))
        caneta = QPen(QColor(CORES.texto), 1.3)
        caneta.setCosmetic(True)
        g.setPen(caneta)
        cheio = QColor(CORES.petroleo)
        cheio.setAlpha(46)
        g.setBrush(cheio)
        g.drawPath(corpo)
        if face == "v" and self.peca.dobras:
            caneta.setStyle(Qt.PenStyle.DashDotLine)
            g.setPen(caneta)
            for d in self.peca.dobras:
                g.drawLine(QPointF(d.x1, d.y1), QPointF(d.x2, d.y2))
        g.restore()

    @staticmethod
    def _furo(f: nc.FuroNC) -> QPainterPath:
        caminho, r = QPainterPath(), f.d / 2
        if not f.alongado:
            caminho.addEllipse(QPointF(f.x, f.y), r, r)
            return caminho
        caminho.addRoundedRect(QRectF(-r, -r, f.alongado + f.d, f.d), r, r)
        from PySide6.QtGui import QTransform
        return QTransform().translate(f.x, f.y).rotate(f.angulo).map(caminho)


def pasta_padrao(pai: QWidget | None) -> str:
    """«CNC», ao lado do projeto aberto; vazia se ele ainda não foi salvo."""
    while pai is not None:
        if caminho := getattr(pai, "caminho_projeto", None):
            return str(Path(caminho).parent / "CNC")
        pai = pai.parentWidget()
    return ""


def abrir(projeto, edificio, pai: QWidget | None = None, marcas=()) -> JanelaExportarCNC:
    QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
    try:
        janela = JanelaExportarCNC(projeto, edificio, pasta_padrao(pai), pai, marcas)
    finally:
        QApplication.restoreOverrideCursor()
    janela.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    janela.show()
    return janela


class JanelaExportarCNC(QDialog):
    def __init__(self, projeto, edificio, pasta: str = "", pai: QWidget | None = None, marcas=()) -> None:
        """`marcas`: as peças ou conjuntos que já abrem marcados; vazio marca tudo o que sai."""
        super().__init__(pai)
        self.setObjectName("janelaExportarCNC")
        self.setWindowTitle(f"Exportar para CNC: {edificio.nome}")
        self.resize(1180, 820)
        self.edificio = edificio
        fabrica = fb.fabricacao(edificio, projeto.criterios)
        self.linhas = ec.linhas(edificio, projeto.criterios, fabrica)
        coluna = QVBoxLayout(self)
        coluna.setSpacing(8)
        coluna.addWidget(QLabel("Uma peça por arquivo, com a marca no nome e a quantidade da obra dentro dele.", wordWrap=True))
        meio = QSplitter(Qt.Orientation.Vertical)
        self.tabela = t = QTableWidget(len(self.linhas), len(COLUNAS), alternatingRowColors=True)
        t.setObjectName("pecasCNC")
        t.setHorizontalHeaderLabels(COLUNAS)
        t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        t.verticalHeader().hide()
        marcas = set(marcas)
        for r, x in enumerate(self.linhas):
            obs = "; ".join(x.avisos)
            textos = (x.marca, "Chapa" if x.chapa else "Perfil", x.descricao, x.aco, str(x.quantidade), ", ".join(x.conjuntos),
                      ("Não sai: " if not x.sai else "Só o gabarito das pontas: " if x.peca is None else "") + (obs if x.peca is None else obs[:1].upper() + obs[1:]))
            for c, texto in enumerate(textos):
                item = QTableWidgetItem(texto)
                item.setToolTip(texto)
                if c == 4:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if not x.sai:
                    item.setForeground(QColor(CORES.texto_secundario))
                t.setItem(r, c, item)
            caixa = t.item(r, 0)
            if not x.sai:
                caixa.setFlags(caixa.flags() & ~Qt.ItemFlag.ItemIsUserCheckable)
            else:
                dentro = not marcas or x.marca in marcas or bool(marcas & set(x.conjuntos))
                caixa.setCheckState(Qt.CheckState.Checked if dentro else Qt.CheckState.Unchecked)
        t.resizeColumnsToContents()
        t.setColumnWidth(5, min(140, t.columnWidth(5)))
        t.horizontalHeader().setSectionResizeMode(OBSERVACAO, QHeaderView.ResizeMode.Stretch)
        self.faces = FacesDaPeca()
        meio.addWidget(t)
        meio.addWidget(self.faces)
        meio.setStretchFactor(0, 3)
        meio.setStretchFactor(1, 2)
        meio.setSizes([330, 260])
        coluna.addWidget(meio, 1)
        lote = QHBoxLayout()
        self.botoes_de_marcar = []
        for nome, texto, criterio in (("cncTodas", "Marcar todas", lambda x: True), ("cncPerfis", "Só os perfis", lambda x: not x.chapa),
                                      ("cncChapas", "Só as chapas", lambda x: x.chapa), ("cncNenhuma", "Nenhuma", lambda x: False)):
            b = QPushButton(texto, objectName=nome)
            b.clicked.connect(lambda _=False, k=criterio: self.marcar(k))
            lote.addWidget(b)
            self.botoes_de_marcar.append(b)
        lote.addStretch(1)
        self.contagem = QLabel()
        lote.addWidget(self.contagem)
        coluna.addLayout(lote)
        opcoes = QHBoxLayout()
        self.nc = QCheckBox("NC dos perfis e das chapas (DSTV, .nc1)", checked=True, objectName="cncNC")
        self.dxf = QCheckBox("DXF das chapas e dos gabaritos de tubo", checked=True, objectName="cncDXF",
                             toolTip="O gabarito é a ponta do tubo aberta no papel, em tamanho real, para enrolar no tubo e riscar o corte")
        self.gravar = QCheckBox("Gravar a marca na peça", objectName="cncMarca",
                                toolTip="Pede à máquina para escrever a marca na alma ou na chapa, longe dos furos")
        self.lista = QCheckBox("Lista de peças para a produção (MIS, .xsr)", checked=True, objectName="cncLista",
                               toolTip="Os conjuntos das peças marcadas, com as peças, as quantidades, o peso e a pintura de cada um")
        for c in (self.nc, self.dxf, self.lista, self.gravar):
            opcoes.addWidget(c)
        opcoes.addStretch(1)
        coluna.addLayout(opcoes)
        linha = QHBoxLayout()
        linha.addWidget(QLabel("Pasta:"))
        self.pasta = QLineEdit(pasta, objectName="cncPasta")
        linha.addWidget(self.pasta, 1)
        escolher = QPushButton("Escolher…")
        escolher.clicked.connect(lambda *_: self.escolher_pasta())
        linha.addWidget(escolher)
        coluna.addLayout(linha)
        self.aviso = QLabel(wordWrap=True, openExternalLinks=False)
        self.aviso.linkActivated.connect(lambda u: QDesktopServices.openUrl(QUrl(u)))
        pintar(self.aviso, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.aviso)
        rodape = QHBoxLayout()
        rodape.addStretch(1)
        self.botao = QPushButton("Exportar", default=True, objectName="cncExportar")
        self.botao.clicked.connect(lambda *_: self.exportar())
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.close)
        rodape.addWidget(self.botao)
        rodape.addWidget(fechar)
        coluna.addLayout(rodape)
        t.currentCellChanged.connect(lambda r, *_: self._ver(r))
        t.itemChanged.connect(lambda *_: self._atualizar())
        self.pasta.textChanged.connect(lambda *_: self._atualizar())
        for c in (self.nc, self.dxf, self.lista):
            c.toggled.connect(lambda *_: self._atualizar())
        # o que ainda não foi verificado não vai para a fábrica em silêncio
        por_conferir = [a[:1].upper() + a[1:] for a in fabrica.avisos if any(x in a for x in ("sem verificação", "sem o furo", "cortando a borda"))]
        self.aviso.setText("\n".join(por_conferir) if any(x.sai for x in self.linhas) else "O edifício não tem peças metálicas para exportar.")
        self._atualizar()
        if self.linhas:
            t.setCurrentCell(next((r for r, x in enumerate(self.linhas) if x.sai), 0), 0)

    def _ver(self, r: int) -> None:
        if 0 <= r < len(self.linhas):
            x = self.linhas[r]
            self.faces.mostrar(x.peca, f"{x.marca}: {'; '.join(x.avisos)}.", x.gabaritos)

    def marcar(self, criterio) -> None:
        self.tabela.blockSignals(True)
        for r, x in enumerate(self.linhas):
            if x.sai:
                self.tabela.item(r, 0).setCheckState(Qt.CheckState.Checked if criterio(x) else Qt.CheckState.Unchecked)
        self.tabela.blockSignals(False)
        self.tabela.viewport().update()
        self._atualizar()

    def escolhidas(self) -> list[ec.Linha]:
        return [x for r, x in enumerate(self.linhas) if x.sai and self.tabela.item(r, 0).checkState() == Qt.CheckState.Checked]

    def formatos(self) -> tuple[str, ...]:
        return tuple(f for f, c in ((ec.NC, self.nc), (ec.DXF, self.dxf), (ec.LISTA, self.lista)) if c.isChecked())

    def _atualizar(self) -> None:
        xs, formatos = self.escolhidas(), self.formatos()
        arquivos = sum(x.arquivos(formatos) for x in xs) + (ec.LISTA in formatos and any(x.peca is not None for x in xs))
        fora = sum(not x.sai for x in self.linhas)
        self.contagem.setText(f"{len(xs)} peça{'' if len(xs) == 1 else 's'}, {arquivos} arquivo{'' if arquivos == 1 else 's'}" + (f"; {fora} não {'saem' if fora > 1 else 'sai'}" if fora else ""))
        self.botao.setEnabled(bool(arquivos and self.pasta.text().strip()))

    def escolher_pasta(self) -> None:
        pasta = QFileDialog.getExistingDirectory(self, "Pasta dos arquivos para CNC", self.pasta.text())
        if pasta:
            self.pasta.setText(pasta)

    def exportar(self) -> ec.Gravados | None:
        pasta = self.pasta.text().strip()
        try:
            r = ec.gravar(self.escolhidas(), pasta, self.formatos(), self.gravar.isChecked(), self.edificio.nome, self.linhas)
        except OSError as erro:
            self.aviso.setText(f"Não foi possível gravar em «{pasta}»: {erro.strerror or erro}. Escolha outra pasta.")
            return None
        url = QUrl.fromLocalFile(pasta).toString()
        texto = f"{len(r.arquivos)} {'arquivo gravado' if len(r.arquivos) == 1 else 'arquivos gravados'} em <a href=\"{url}\">{pasta}</a>."
        if r.sem_marca:
            texto += " A marca não coube e não será gravada em: " + ", ".join(r.sem_marca) + "."
        if r.fora_da_lista:
            texto += " A lista de peças não traz, por falta da medida de fabricação: " + ", ".join(r.fora_da_lista) + "."
        self.aviso.setText(texto)
        return r
