"""Janelas pequenas dos comandos do modelador (thread «Interface e funções», 15/11/2026): seções do pilar por planta e
cota de topo ou base das fundações. Os valores voltam em unidades internas (m)."""
from __future__ import annotations

from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHeaderView, QLabel, QTableWidget,
                               QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo_ui.entrada import CampoNumerico


class JanelaSecoesPorPlanta(QDialog):
    """Tabela das seções do pilar: uma linha por lance (planta), b e h editáveis na unidade de seção."""

    def __init__(self, nome: str, linhas: list[tuple[str, str, float, float]], pai=None) -> None:
        """`linhas`: (id da planta, nome da planta, b, h) em m."""
        super().__init__(pai)
        self.setObjectName("janelaSecoesPorPlanta")
        self.setWindowTitle(f"Seções por planta: {nome}")
        self.ids = [l[0] for l in linhas]
        coluna = QVBoxLayout(self)
        unidade = un.unidade_de_apresentacao("dimensao_secao")
        self.tabela = QTableWidget(len(linhas), 3)
        self.tabela.setHorizontalHeaderLabels(["Planta", f"b ({unidade})", f"h ({unidade})"])
        self.tabela.verticalHeader().setVisible(False)
        self.campos: list[tuple[CampoNumerico, CampoNumerico]] = []
        for k, (_i, planta, b, h) in enumerate(linhas):
            self.tabela.setCellWidget(k, 0, QLabel(planta))
            cb, ch = CampoNumerico("dimensao_secao", b, casas=1), CampoNumerico("dimensao_secao", h, casas=1)
            self.tabela.setCellWidget(k, 1, cb)
            self.tabela.setCellWidget(k, 2, ch)
            self.campos.append((cb, ch))
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        coluna.addWidget(self.tabela)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        coluna.addWidget(botoes)
        self.resize(420, 120 + 34 * len(linhas))

    def secoes(self) -> dict[str, tuple[float, float]]:
        return {i: (cb.valor(), ch.valor()) for i, (cb, ch) in zip(self.ids, self.campos)
                if isinstance(cb.valor(), float) and isinstance(ch.valor(), float)}


class JanelaCotaFundacao(QDialog):
    """Fixar cota de topo ou base: a referência e a cota absoluta (m, em relação ao +0,00)."""

    def __init__(self, cota: float = 0.0, pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaCotaFundacao")
        self.setWindowTitle("Fixar cota de topo ou base")
        forma = QFormLayout(self)
        self.referencia = QComboBox()
        self.referencia.addItem("Topo da fundação", "topo")
        self.referencia.addItem("Base (fundo) da fundação", "base")
        forma.addRow("Cota de", self.referencia)
        self.cota = CampoNumerico("comprimento", cota, unidade="m", casas=3)
        forma.addRow("Cota (em relação ao +0,00)", self.cota)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        forma.addRow(botoes)

    def pedido(self) -> tuple[str, float] | None:
        v = self.cota.valor()
        return (self.referencia.currentData(), v) if isinstance(v, float) else None


class JanelaEstacaBroca(QDialog):
    """BR.2, Fundações › Estaca broca: o diâmetro (cm) e a profundidade, do fundo da viga baldrame à ponta (m, D-1401;
    Eng. Rodrigo, 09/12/2026: «normalmente com 2 a 2,5 m de profundidade»)."""

    def __init__(self, diametro: float = 0.25, profundidade: float = 2.0, pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaEstacaBroca")
        self.setWindowTitle("Estaca broca")
        forma = QFormLayout(self)
        self.diametro = CampoNumerico("comprimento", diametro, unidade="cm", casas=0,
                                      minimo=0.10, maximo=0.50)
        forma.addRow("Diâmetro", self.diametro)
        self.profundidade = CampoNumerico("comprimento", profundidade, unidade="m", casas=2,
                                          minimo=0.50, maximo=6.0)
        forma.addRow("Profundidade (do fundo da viga à ponta)", self.profundidade)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        forma.addRow(botoes)

    def pedido(self) -> tuple[float, float] | None:
        d, p = self.diametro.valor(), self.profundidade.valor()
        return (d, p) if isinstance(d, float) and isinstance(p, float) else None


class JanelaEditarEixos(QDialog):
    """Modelo › Editar eixos: uma linha por eixo, com o nome e as duas pontas (m) editáveis."""

    def __init__(self, linhas: list[tuple[str, str, float, float, float, float]], pai=None) -> None:
        """`linhas`: (id, nome, x1, y1, x2, y2) em m."""
        from PySide6.QtWidgets import QLineEdit
        super().__init__(pai)
        self.setObjectName("janelaEditarEixos")
        self.setWindowTitle("Editar eixos")
        self.originais = {l[0]: (l[1], [(l[2], l[3]), (l[4], l[5])]) for l in linhas}
        coluna = QVBoxLayout(self)
        self.tabela = QTableWidget(len(linhas), 5)
        self.tabela.setHorizontalHeaderLabels(["Eixo", "x início (m)", "y início (m)", "x fim (m)", "y fim (m)"])
        self.tabela.verticalHeader().setVisible(False)
        self.campos = []
        for k, (ident, nome, *coords) in enumerate(linhas):
            cn = QLineEdit(nome)
            self.tabela.setCellWidget(k, 0, cn)
            cs = [CampoNumerico("comprimento", v, unidade="m", casas=3) for v in coords]
            for c, campo in enumerate(cs, 1):
                self.tabela.setCellWidget(k, c, campo)
            self.campos.append((ident, cn, cs))
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        coluna.addWidget(self.tabela)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        coluna.addWidget(botoes)
        self.resize(560, 120 + 34 * len(linhas))

    def mudancas(self) -> dict[str, dict]:
        saida = {}
        for ident, cn, cs in self.campos:
            v = [c.valor() for c in cs]
            if not all(isinstance(x, float) for x in v):
                continue
            nome, pontos = cn.text().strip(), [(v[0], v[1]), (v[2], v[3])]
            if (nome, pontos) != self.originais[ident]:
                saida[ident] = {"nome": nome, "pontos": pontos}
        return saida


class _FiguraArticulacao(QWidget):
    """Croqui da janela «Vinculação de trecho de viga» (AT.1): a viga chegando ao apoio, o símbolo da articulação
    na ponta do trecho e, ao lado, cada restrição com o seu fator (atualiza ao editar)."""

    def __init__(self, pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("figuraArticulacao")
        self.setMinimumSize(360, 132)
        self.fatores = (0.0, 1.0, 1.0, 1.0)

    def definir(self, fatores) -> None:
        self.fatores = tuple(fatores)
        self.update()

    def paintEvent(self, _evento) -> None:  # noqa: N802 (Qt)
        from PySide6.QtCore import QPointF, QRectF, Qt
        from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF

        from estructo_ui.tema import CORES
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        texto, destaque = QColor(CORES.texto), QColor(CORES.petroleo)
        p.fillRect(self.rect(), QColor(CORES.fundo_vista))
        h = self.height()
        y = h / 2
        p.setPen(QPen(texto, 1.4))
        p.drawRect(QRectF(20, y - 26, 30, 52))                               # pilar
        p.setPen(QPen(QColor(CORES.texto_secundario), 1.0, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(20, y - 26), QPointF(50, y + 26))
        p.setPen(QPen(texto, 1.4))
        p.drawLine(QPointF(50, y - 9), QPointF(190, y - 9))                  # viga
        p.drawLine(QPointF(50, y + 9), QPointF(190, y + 9))
        p.setPen(QPen(texto, 1.0, Qt.PenStyle.DashDotLine))
        p.drawLine(QPointF(4, y), QPointF(196, y))
        articulada = any(f < 1.0 for f in self.fatores)
        cor = destaque if articulada else QColor(CORES.texto_secundario)
        p.setPen(QPen(cor, 2.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(64, y), 9, 9)                                   # símbolo da articulação
        p.setBrush(cor)
        p.drawPolygon(QPolygonF([QPointF(64, y - 6), QPointF(69, y + 4), QPointF(59, y + 4)]))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(texto))
        p.drawText(QRectF(54, y + 12, 120, 18), Qt.AlignmentFlag.AlignLeft, "ponta do trecho")
        nomes = ("Flexão", "Flexão lateral", "Torção", "Translação")
        for k, (nome, f) in enumerate(zip(nomes, self.fatores)):
            yy = 14 + k * (h - 20) / 4
            estado = "articulado" if f <= 0.0 else "engastado" if f >= 1.0 else "parcial"
            p.setPen(QPen(destaque if f < 1.0 else texto))
            p.drawText(QRectF(210, yy, self.width() - 214, 20), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                       f"{nome}: {f:.2f}  ({estado})".replace(".", ","))
        p.end()


class JanelaVinculacaoTrecho(QDialog):
    """AT.1 (D-2290), Vigas › Articular um trecho: a janela «Vinculação de trecho de viga» do Modelador do TQS
    (docs.tqs.com.br, doc. 3778). Os fatores de restrição da ponta do trecho à flexão, à flexão lateral, à torção e à
    translação, de 0 (articulado) a 1 (engastado); depois o clique escolhe a ponta, perto do apoio."""

    NOMES = (("flexao", "Flexão"), ("flexao_lateral", "Flexão lateral"), ("torcao", "Torção"),
             ("translacao", "Translação (força normal)"))

    def __init__(self, fatores: dict | None = None, pai=None) -> None:
        from PySide6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout
        super().__init__(pai)
        self.setObjectName("janelaVinculacaoTrecho")
        self.setWindowTitle("Vinculação de trecho de viga")
        fatores = {"flexao": 0.0, "flexao_lateral": 1.0, "torcao": 1.0, "translacao": 1.0} | dict(fatores or {})
        caixa = QVBoxLayout(self)
        self.figura = _FiguraArticulacao(self)
        caixa.addWidget(self.figura)
        explica = QLabel("Fator de restrição da ponta do trecho: 0 = articulado, 1 = engastado. Tudo vale no pórtico "
                         "espacial; na grelha só a flexão. A translação libera a força normal e só vale 0 ou 1. Depois "
                         "do OK, clique perto do apoio, do lado do trecho que vai articular; clicar de novo numa "
                         "articulação a retira.")
        explica.setWordWrap(True)
        caixa.addWidget(explica)
        forma = QFormLayout()
        self.campos: dict[str, CampoNumerico] = {}
        for chave, nome in self.NOMES:
            linha = QHBoxLayout()
            # AT.2 (D-2291): a translação não tem fator, só 0 ou 1
            casas = 0 if chave == "translacao" else 2
            campo = CampoNumerico("adimensional", fatores[chave], casas=casas, minimo=0.0, maximo=1.0)
            campo.setObjectName(f"fator_{chave}")
            campo.valorAlterado.connect(lambda _v: self._atualizar())
            linha.addWidget(campo, 1)
            for rotulo, valor in (("Articulado", 0.0), ("Engastado", 1.0)):
                b = QPushButton(rotulo)
                b.setObjectName(f"botao_{chave}_{rotulo.lower()}")
                b.setAutoDefault(False)
                b.clicked.connect(lambda _c=False, cp=campo, v=valor: (cp.definir_valor(v), self._atualizar()))
                linha.addWidget(b)
            self.campos[chave] = campo
            forma.addRow(nome, linha)
        caixa.addLayout(forma)
        atalhos = QHBoxLayout()
        for rotulo, valores in (("Rótula (só flexão)", (0.0, 1.0, 1.0, 1.0)),
                                ("Engaste parcial 0,5", (0.5, 1.0, 1.0, 1.0)),
                                ("Livre (sem torção nem flexão)", (0.0, 1.0, 0.0, 1.0))):
            b = QPushButton(rotulo)
            b.setAutoDefault(False)
            b.clicked.connect(lambda _c=False, vs=valores: self._preencher(vs))
            atalhos.addWidget(b)
        caixa.addLayout(atalhos)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        caixa.addWidget(botoes)
        self._atualizar()

    def _preencher(self, valores) -> None:
        for (chave, _n), v in zip(self.NOMES, valores):
            self.campos[chave].definir_valor(v)
        self._atualizar()

    def _atualizar(self) -> None:
        self.figura.definir(tuple(v if isinstance(v, float) else 1.0
                                  for v in (self.campos[c].valor() for c, _n in self.NOMES)))

    def pedido(self) -> dict | None:
        valores = {c: self.campos[c].valor() for c, _n in self.NOMES}
        if not all(isinstance(v, float) for v in valores.values()):
            return None
        return valores
