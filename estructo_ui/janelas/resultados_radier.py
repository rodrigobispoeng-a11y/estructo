"""SE.4b: resultados do radier (Dimensionamento › Fundações › Resultados): os mapas em cores da tensão no solo, do recalque e dos momentos nas
duas faces, e a tabela de todas as verificações, na unidade de apresentação do projeto (tf no perfil TQS). Só mostra: o cálculo é
`estructo.fundacoes.radier` e a leitura, `estructo.fundacoes.radier_resultados` (sem Qt)."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from estructo import unidades as un
from estructo.fundacoes import radier_resultados as rr
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone
from estructo_ui.textos_tela import nas_unidades_da_tela

ICONES = {"tensao": "tensoes_solo", "recalque": "recalques", "inferior_x": "momentos_positivos", "inferior_y": "momentos_positivos",
          "superior_x": "momentos_negativos", "superior_y": "momentos_negativos"}
TRACO = "#1F2A2A"                         # sobre o mapa, que é claro nos dois temas
ROTULOS = {"tensao": "Tensão\nno solo", "recalque": "Recalque", "inferior_x": "Inferior\nem x", "inferior_y": "Inferior\nem y",
           "superior_x": "Superior\nem x", "superior_y": "Superior\nem y"}
# um só matiz, do claro ao escuro: a intensidade é o valor
RAMPA = ((236, 243, 251), (184, 211, 240), (122, 171, 222), (63, 124, 189), (27, 79, 140), (10, 41, 84))
TRACAO = "#D9A441"                        # mola tracionada: fora da escala
COLUNAS = ("Verificação", "Solicitante", "Limite", "Razão", "Situação", "Combinação", "Observação")
COLUNAS_ESTACAS = (("Estaca", ""), ("Diâmetro", "dimensao_secao"), ("Comprimento", "m"), ("Mola\nvertical", "forca_por_comprimento"), ("Carga\nmínima", "forca"),
                   ("Carga\nmáxima", "forca"), ("Carga\nadmissível", "forca"), ("Razão", ""), ("Razão da\npunção", ""), ("Recalque", "mm"),
                   ("Força\nhorizontal", "forca"))          # título e unidade ou grandeza
MARGEM, LEGENDA = 34, 92


def _numero(v: float) -> str:
    if abs(v) < 5e-4:
        return "0"
    return un.formatar_numero(v, 3 if abs(v) < 1.0 else 2 if abs(v) < 100.0 else 1)


def unidade(grandeza: str, resto: str) -> str:
    return (un.unidade_de_apresentacao(grandeza) if grandeza else "") + resto


def valor(v: float, grandeza: str) -> float:
    return un.em_apresentacao(v, grandeza) if grandeza else v


def linhas(r) -> list[tuple[str, ...]]:
    """As linhas da tabela, na unidade de apresentação."""
    saida = []
    for v in rr.verificacoes(r):
        u = unidade(v.grandeza, v.unidade)
        sd, rd = (("—" if z is None or not math.isfinite(z) else f"{_numero(valor(z, v.grandeza))} {u}") for z in (v.solicitante, v.limite))
        razao = "—" if v.razao is None or not math.isfinite(v.razao) else un.formatar_numero(v.razao, 2)
        situacao = "Não verificado" if v.atende is None else "Atende" if v.atende else "Não atende"
        saida.append((v.nome, sd, rd, razao, situacao, v.combinacao, nas_unidades_da_tela(v.observacao)))
    return saida


def titulos_das_estacas() -> list[str]:
    return [t if not u else f"{t} ({u if u in ('m', 'mm') else unidade(u, '')})" for t, u in COLUNAS_ESTACAS]


def linhas_das_estacas(r) -> list[tuple[str, ...]]:
    """SE.5b: uma linha por estaca, nas unidades do título; cargas nas combinações características."""
    saida = []
    for e in r.estacas:
        m = e.mola
        cargas = [e.carga_minima, e.carga_maxima, m.admissivel]
        saida.append((e.nome, un.formatar_grandeza(m.diametro, "dimensao_secao", 0, com_unidade=False),
                      un.formatar_numero(m.comprimento, 2) if m.comprimento else "—", un.formatar_numero(valor(m.kv, "forca_por_comprimento"), 0),
                      *("—" if c is None else un.formatar_numero(valor(c, "forca"), 1) for c in cargas),
                      "—" if e.taxa is None else un.formatar_numero(e.taxa, 2),
                      "—" if e.puncao is None else un.formatar_numero(rr.verificacao_da_puncao(e.puncao).razao, 2),
                      un.formatar_numero(max(e.recalques.values()) * 1000.0, 1), _numero(valor(max(e.horizontais.values()), "forca"))))
    return saida


class MapaRadier(QWidget):
    """O mapa em cores com os pilares e a escala; o valor sob o cursor sai na dica."""

    def __init__(self, pai: QWidget | None = None):
        super().__init__(pai)
        self.setObjectName("mapaRadier")
        self.setMinimumSize(420, 320)
        self.setMouseTracking(True)
        self.radier = None

    def mostrar(self, r, chave: str, combinacao: str = "") -> None:
        import numpy as np
        self.radier, self.combinacao = r, combinacao
        self.cargas_nas_estacas = chave in rr.POR_COMBINACAO
        self.titulo, self.grandeza, resto, fator = rr.MAPAS[chave]
        self.unidade = unidade(self.grandeza, resto)
        self.x0, self.y0, self.passo, z = rr.grade_do_mapa(r, chave, combinacao)
        self.z = z * (fator * valor(1.0, self.grandeza))
        nos = [v * fator * valor(1.0, self.grandeza) for *_p, v in rr.pontos_do_mapa(r, chave, combinacao)]
        self.minimo, self.maximo = max(0.0, min(nos)) if chave in rr.POR_COMBINACAO else 0.0, max(nos)
        self._colorir()

    def _colorir(self) -> None:
        """A imagem de `z` na rampa, do `minimo` ao `maximo`."""
        import numpy as np
        t = np.clip((self.z - self.minimo) / max(self.maximo - self.minimo, 1e-12), 0.0, 1.0)
        pos = np.linspace(0.0, 1.0, len(RAMPA))
        cor = np.stack([np.interp(t, pos, [c[k] for c in RAMPA]) for k in range(3)] + [np.where(np.isnan(self.z), 0.0, 255.0)], axis=-1)
        cor[self.z < 0.0] = (*QColor(TRACAO).getRgb()[:3], 255)
        self._dados = np.ascontiguousarray(np.nan_to_num(cor[::-1]).astype("uint8"))
        alt, larg = self._dados.shape[:2]
        self._imagem = QImage(self._dados.data, larg, alt, 4 * larg, QImage.Format.Format_RGBA8888)
        self.update()

    def _escala(self) -> tuple[float, float, float]:
        alt, larg = (n * self.passo for n in self.z.shape)
        e = min((self.width() - 2 * MARGEM - LEGENDA) / larg, (self.height() - 2 * MARGEM) / alt)
        return e, MARGEM + (self.width() - 2 * MARGEM - LEGENDA - e * larg) / 2, self.height() - MARGEM - (self.height() - 2 * MARGEM - e * alt) / 2

    def _tela(self, x: float, y: float) -> QPointF:
        e, dx, dy = self._escala()
        return QPointF(dx + (x - self.x0) * e, dy - (y - self.y0) * e)

    def valor_em(self, ponto: QPointF) -> float | None:
        e, dx, dy = self._escala()
        j, i = int((ponto.x() - dx) / e // self.passo), int((dy - ponto.y()) / e // self.passo)
        if not (0 <= i < self.z.shape[0] and 0 <= j < self.z.shape[1]) or math.isnan(self.z[i, j]):
            return None
        return float(self.z[i, j])

    def mouseMoveEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        v = self.valor_em(evento.position()) if self.radier is not None else None
        self.setToolTip("" if v is None else f"{self.titulo}: {_numero(v)} {self.unidade}")

    def paintEvent(self, _evento) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        if self.radier is None:
            return
        alt, larg = (n * self.passo for n in self.z.shape)
        p.drawImage(QRectF(self._tela(self.x0, self.y0 + alt), self._tela(self.x0 + larg, self.y0)), self._imagem)
        self._sobre_o_mapa(p)
        p.setPen(QPen(QColor(TRACO), 1.4))
        for c in self.radier.contornos:
            p.drawPolygon(QPolygonF([self._tela(*q) for q in c]))
        for e in self.radier.estacas:                    # SE.5b: com a carga, nos mapas que seguem a combinação
            centro, raio = self._tela(e.mola.x, e.mola.y), e.mola.diametro / 2.0 * self._escala()[0]
            falha = not e.ok or (e.puncao is not None and not e.puncao.ok)
            p.setPen(QPen(QColor(CORES.vermelho if falha else TRACO), 2.0 if falha else 1.2))
            p.setBrush(QBrush(QColor(255, 255, 255, 235)))
            p.drawEllipse(centro, raio, raio)
            p.setBrush(Qt.BrushStyle.NoBrush)
            carga = e.cargas[self.combinacao] if self.combinacao else e.carga_maxima
            self._rotulo(p, QRectF(centro.x() - raio, centro.y() - raio, 2 * raio, 2 * raio),
                         f"{e.nome}: {_numero(valor(carga, 'forca'))} {unidade('forca', '')}" if self.cargas_nas_estacas else e.nome)
        for _i, nome, poli in self.radier.pilares:
            q = QPolygonF([self._tela(*z) for z in poli])
            p.setBrush(QBrush(QColor(255, 255, 255, 235)))
            p.setPen(QPen(QColor(TRACO), 1.2))
            p.drawPolygon(q)
            p.setBrush(Qt.BrushStyle.NoBrush)
            self._rotulo(p, q.boundingRect(), nome)
        self._legenda(p)

    def _sobre_o_mapa(self, p: QPainter) -> None:
        """O que vai entre as cores e os contornos."""

    def _rotulo(self, p: QPainter, caixa: QRectF, nome: str) -> None:
        """O nome num cartão branco embaixo do pilar, para se ler em qualquer cor do mapa."""
        w, h = p.fontMetrics().horizontalAdvance(nome) + 8, p.fontMetrics().height()
        fundo = QRectF(caixa.center().x() - w / 2, caixa.bottom() + 3, w, h)
        p.fillRect(fundo, QColor(255, 255, 255, 225))
        p.setPen(QColor("#1F2A2A"))
        p.drawText(fundo, Qt.AlignmentFlag.AlignCenter, nome)

    def _legenda(self, p: QPainter) -> None:
        n, x = 6, self.width() - LEGENDA
        topo = MARGEM + 20
        h = min(28.0, (self.height() - topo - MARGEM) / n)
        p.setPen(QColor(CORES.texto))
        p.drawText(QRectF(x - 60, MARGEM - 14, LEGENDA + 54, 20), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, self.unidade)
        for k, cor in enumerate(reversed(RAMPA)):
            v = self.maximo - k * (self.maximo - self.minimo) / (n - 1)
            p.fillRect(QRectF(x, topo + k * h, 16, h), QColor(*cor))
            p.drawText(QRectF(x + 22, topo + k * h, LEGENDA - 28, h), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, _numero(v))


class JanelaResultadosRadier(QDialog):
    def __init__(self, proc, edificio, parent=None):
        super().__init__(parent)
        self.proc, self.radiers = proc, list(proc.radiers.values())
        self.setObjectName("resultadosRadier")
        self.setWindowTitle(f"Resultados do radier • {edificio.nome}")
        self.escolha, self.combinacao = QComboBox(), QComboBox()
        self.escolha.setObjectName("radierEscolhido")
        self.combinacao.setObjectName("combinacaoRadier")
        self.escolha.addItems([r.nome for r in self.radiers])
        self.resumo = QLabel()
        self.resumo.setWordWrap(True)
        topo = QHBoxLayout()
        if len(self.radiers) > 1:
            topo.addWidget(QLabel("Radier"))
            topo.addWidget(self.escolha)
        topo.addWidget(self.resumo, 1)
        self.botoes = QButtonGroup(self)
        faixa = QHBoxLayout()
        for k, chave in enumerate(rr.MAPAS):
            b = QToolButton()
            b.setObjectName(f"mapa_{chave}")
            b.setIcon(icone(ICONES[chave]))
            b.setIconSize(QSize(32, 32))
            b.setText(ROTULOS[chave])
            b.setToolTip(rr.MAPAS[chave][0])
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setMinimumSize(76, 76)
            b.setCheckable(True)
            self.botoes.addButton(b, k)
            faixa.addWidget(b)
        faixa.addStretch(1)
        self.rotulo_comb = QLabel("Combinação")
        faixa.addWidget(self.rotulo_comb)
        faixa.addWidget(self.combinacao)
        self.mapa = MapaRadier()
        esquerda, direita = QWidget(), QWidget()
        col = QVBoxLayout(esquerda)
        col.setContentsMargins(0, 0, 0, 0)
        col.addLayout(faixa)
        col.addWidget(self.mapa, 1)
        self.tabela = QTableWidget(0, len(COLUNAS))
        self.tabela.setObjectName("tabelaResultadosRadier")
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tabela.horizontalHeader().setSectionResizeMode(len(COLUNAS) - 1, QHeaderView.ResizeMode.Stretch)
        self.avisos = QListWidget()
        self.avisos.setObjectName("avisosRadier")
        self.avisos.setWordWrap(True)
        col = QVBoxLayout(direita)
        col.setContentsMargins(0, 0, 0, 0)
        self.tabela_estacas = QTableWidget(0, len(COLUNAS_ESTACAS))
        self.tabela_estacas.setObjectName("tabelaEstacasDoRadier")
        self.tabela_estacas.setHorizontalHeaderLabels(titulos_das_estacas())
        self.tabela_estacas.verticalHeader().setVisible(False)
        self.tabela_estacas.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela_estacas.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabela_estacas.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.abas = QTabWidget()
        self.abas.setObjectName("abasRadier")
        self.abas.addTab(self.tabela, "Verificações")
        self.abas.addTab(self.tabela_estacas, "Estacas")
        col.addWidget(self.abas, 4)
        self.titulo_avisos = QLabel("Avisos do cálculo")
        col.addWidget(self.titulo_avisos)
        col.addWidget(self.avisos, 1)
        divisor = QSplitter()
        divisor.addWidget(esquerda)
        divisor.addWidget(direita)
        divisor.setSizes([640, 820])
        fechar = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        fechar.rejected.connect(self.reject)
        col = QVBoxLayout(self)
        col.addLayout(topo)
        col.addWidget(divisor, 1)
        col.addWidget(fechar)
        self.resize(1480, 700)
        self.botoes.button(0).setChecked(True)
        self.escolha.currentIndexChanged.connect(self._trocar)
        self.botoes.idClicked.connect(lambda _k: self._pintar())
        self.combinacao.currentIndexChanged.connect(lambda _k: self._pintar())
        self._trocar()

    def _trocar(self) -> None:
        self.avisos.clear()
        for nome, _pav, erro in self.proc.erros.values():
            self.avisos.addItem(nas_unidades_da_tela(f"{nome}: sem dimensionamento ({erro})"))
        r = self.radiers[self.escolha.currentIndex()] if self.radiers else None
        if r is not None:
            self._preencher(r)
        self.titulo_avisos.setVisible(self.avisos.count() > 0)
        self.avisos.setVisible(self.avisos.count() > 0)

    def _preencher(self, r) -> None:
        from estructo import memoria as me
        situacao = "atende a todas as verificações" if r.ok else "não atende ou tem verificação pendente"
        h = un.formatar_grandeza(r.h, "dimensao_secao", 0, com_unidade=True)
        self.resumo.setText(f"<b>{r.nome}</b>: h = {h}, concreto {_numero(r.volume)} m³, aço {un.formatar_numero(r.peso_aco, 0)} kg "
                            f"({un.formatar_numero(r.peso_aco / r.volume, 1)} kg/m³ sem a punção); <b>{situacao}</b>.")
        dados = linhas(r)
        self.tabela.setRowCount(len(dados))
        for i, ln in enumerate(dados):
            for j, t in enumerate(ln):
                it = QTableWidgetItem(t)
                it.setToolTip(t if j == len(ln) - 1 else "")
                if j in (1, 2, 3):
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if j == 4 and t != "Atende":
                    it.setIcon(icone("erro" if t == "Não atende" else "aviso"))
                self.tabela.setItem(i, j, it)
        self.abas.setTabVisible(1, bool(r.estacas))
        dados = linhas_das_estacas(r)
        self.tabela_estacas.setRowCount(len(dados))
        for i, (ln, e) in enumerate(zip(dados, r.estacas)):
            for j, t in enumerate(ln):
                it = QTableWidgetItem(t)
                if j:
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if (j == 7 and not e.ok) or (j == 8 and e.puncao is not None and not e.puncao.ok):
                    it.setIcon(icone("aviso" if j == 7 and e.taxa is None else "erro"))
                self.tabela_estacas.setItem(i, j, it)
        for a in dict.fromkeys(r.avisos):
            self.avisos.addItem(nas_unidades_da_tela(me.limpar(a)))
        self.combinacao.blockSignals(True)
        self.combinacao.clear()
        self.combinacao.addItem("Envoltória (máximo)", "")
        for c in r.solo.media:
            self.combinacao.addItem(c, c)
        self.combinacao.blockSignals(False)
        self._pintar()

    def _pintar(self) -> None:
        chave = list(rr.MAPAS)[self.botoes.checkedId()]
        por_comb = chave in rr.POR_COMBINACAO
        self.combinacao.setVisible(por_comb)
        self.rotulo_comb.setVisible(por_comb)
        self.mapa.mostrar(self.radiers[self.escolha.currentIndex()], chave, self.combinacao.currentData() or "" if por_comb else "")


__all__ = ["JanelaResultadosRadier", "MapaRadier", "linhas", "linhas_das_estacas"]
