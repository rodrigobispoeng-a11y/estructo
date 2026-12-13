"""Janela «Carga de empuxo» (VI.12 EMP.3, D-2274, como a carga de empuxo do Modelador do TQS).

Pedido do Eng. Rodrigo (13/12/2026): ao lançar ou editar a carga, o corte esquemático do edifício (o mesmo dos Dados do
edifício) mostra o trapézio da carga, com a base no nível da planta da base e o topo no nível da planta em que a carga
foi lançada. Um clique num nível abaixo do topo escolhe a planta da base; a lista embaixo também muda a escolha. As
pressões permanente e acidental na base e no topo são lidas na unidade do projeto (tf/m² no perfil TQS). Sem cálculo
aqui: monta a `CargaEmpuxo`; a janela principal grava pelo comando de domínio.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (QComboBox, QDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QSpinBox, QVBoxLayout,
                               QWidget)

from estructo.modelo import elementos as el
from estructo.unidades import de_interna, formatar_numero, ler_numero, para_interna, unidade_de_apresentacao
from estructo_ui.corte_esquematico import CorteEsquematico
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

COR_EMPUXO = "#D84343"
LARGURA_PAINEL = 360           # px, coluna da direita (campos e nota)
LARGURA_ROTULO = 110           # px, coluna dos rótulos, a mesma em todos os blocos
LARGURA_MAXIMA = 0.30          # fração da largura do edifício que o lado maior do trapézio ocupa no corte
NOTA = ("A linha da carga fica na planta do topo; o aterro fica à esquerda de quem vai do 1º ao 2º ponto. A carga vai "
        "aos pilares a até 1 m da linha, cada caso de empuxo combinado separadamente. Enquanto a repartição aos "
        "pilares não fica pronta, a carga não entra no pórtico e o processamento avisa.")


class EsquemaEmpuxo(CorteEsquematico):
    """Corte esquemático com o trapézio da carga de empuxo entre o nível da base e o do topo."""
    nivelClicado = Signal(str)            # ID da planta do nível clicado

    def __init__(self, pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("esquemaEmpuxo")
        self.setMinimumSize(360, 420)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.arrastar_com_esquerdo = False
        self.coluna_nomes = False         # sem a coluna com o nome das plantas (Rodrigo 13/12): TOPO e BASE dizem quais
        self.base_id, self.topo_id = "", ""
        self.pressoes = (0.0, 0.0)        # total (g + q) na base e no topo, só para a forma do trapézio
        self.rotulos = ("", "")           # textos da base e do topo

    def definir(self, base_id: str, topo_id: str, pressoes, rotulos) -> None:
        self.base_id, self.topo_id = base_id, topo_id
        self.pressoes, self.rotulos = tuple(pressoes), tuple(rotulos)
        self.update()

    def _nivel(self, g, ident: str) -> float | None:
        """y do nível da planta (a linha do esquema; a primeira ocorrência, como o nasce do pilar)."""
        return next((a.retangulo.bottom() for a in g.andares if a.pavimento_id == ident), None)

    def trapezio(self) -> QPolygonF | None:
        """O trapézio no corte, do lado de fora da face esquerda do edifício (no solo, pedido do Eng. Rodrigo de
        13/12/2026): base larga embaixo, topo no nível do topo, as setas empurrando a face."""
        g = self.geometria()
        if g is None or not g.andares:
            return None
        yb, yt = self._nivel(g, self.base_id), self._nivel(g, self.topo_id)
        if yb is None or yt is None or yb <= yt:
            return None
        faixas = [a.retangulo for a in g.andares if yt - 1e-6 <= a.retangulo.bottom() <= yb + 1e-6 or
                  yt <= a.retangulo.top() <= yb]
        faixas = faixas or [a.retangulo for a in g.andares]
        x0 = min(r.left() for r in faixas)
        largura = max(r.right() for r in faixas) - x0
        pb, pt = (max(float(v), 0.0) for v in self.pressoes)
        maior = max(pb, pt)
        espaco = min(LARGURA_MAXIMA * largura, x0 - 12.0)   # cabe entre a face e a borda da janela
        escala = max(espaco, 4.0) / maior if maior > 0 else 0.0
        wb, wt = max(pb * escala, 2.0), max(pt * escala, 2.0) if pt > 0 else 0.0
        return QPolygonF([QPointF(x0, yb), QPointF(x0 - wb, yb), QPointF(x0 - wt, yt), QPointF(x0, yt)])

    def nivel_no_ponto(self, ponto: QPointF) -> str:
        g = self.geometria()
        if g is None or not g.andares:
            return ""
        y = self.no_desenho(ponto).y()
        return min(g.andares, key=lambda a: abs(a.retangulo.bottom() - y)).pavimento_id

    def mousePressEvent(self, evento) -> None:  # noqa: N802
        if evento.button() == Qt.MouseButton.LeftButton:
            ident = self.nivel_no_ponto(evento.position())
            if ident:
                self.nivelClicado.emit(ident)
            evento.accept()
            return
        super().mousePressEvent(evento)

    def paintEvent(self, evento) -> None:  # noqa: N802
        super().paintEvent(evento)
        poli = self.trapezio()
        if poli is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setTransform(self.transformacao())
        cor = QColor(COR_EMPUXO)
        preenchimento = QColor(cor)
        preenchimento.setAlpha(60)
        caneta = QPen(cor, 1.4)
        caneta.setCosmetic(True)
        p.setPen(caneta)
        p.setBrush(preenchimento)
        p.drawPolygon(poli)
        (x0, yb), (xb, _), (xt, yt) = ((q.x(), q.y()) for q in (poli[0], poli[1], poli[2]))
        setas = QPainterPath()                      # setas do aterro para a face, a cada ~1/6 da altura
        n = 6
        ponta = min(6.0, (yb - yt) / 8)
        for k in range(1, n):
            y = yb - (yb - yt) * k / n
            x = xb + (xt - xb) * k / n
            if x0 - x < 2 * ponta:
                continue
            setas.moveTo(x, y)                          # do solo para a face, ponta na face
            setas.lineTo(x0, y)
            setas.moveTo(x0 - ponta, y - ponta * 0.5)
            setas.lineTo(x0, y)
            setas.lineTo(x0 - ponta, y + ponta * 0.5)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(setas)
        grossa = QPen(cor.darker(120), 2.4)          # os dois níveis escolhidos, na largura do edifício
        grossa.setCosmetic(True)
        p.setPen(grossa)
        g = self.geometria()
        x1 = max(a.retangulo.right() for a in g.andares)
        for y in (yb, yt):
            p.drawLine(QPointF(min(xb, x0), y), QPointF(x1, y))
        altura = QFontMetricsF(self.font()).height()
        metrica = QFontMetricsF(self.font())
        fundo = QColor(CORES.fundo_vista)
        for texto, y in zip(self.rotulos, (yb, yt)):     # logo acima de cada nível, com fundo para ler sobre o corte
            caixa = QRectF(x0 + 6, y - altura - 3, metrica.horizontalAdvance(texto) + 6, altura + 1)
            p.fillRect(caixa, fundo)
            p.setPen(QPen(cor.darker(150)))
            p.drawText(caixa.adjusted(3, 0, 0, 0), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, texto)
        p.end()


class JanelaEmpuxo(QDialog):
    """Lança ou edita a `CargaEmpuxo` da planta `topo_id`."""

    def __init__(self, carga: el.CargaEmpuxo, edificio, topo_id: str, perfil: str = "TQS",
                 pai: QWidget | None = None, titulo: str = "Carga de empuxo") -> None:
        super().__init__(pai)
        self.setObjectName("janelaEmpuxo")
        self.setWindowTitle(titulo)
        self._carga = carga
        self.edificio = edificio
        self.unidade = unidade_de_apresentacao("pressao", perfil)
        self.topo = next((p for p in edificio.pavimentos if p.id == topo_id), None)
        cota_topo = self.topo.cota if self.topo is not None else math.inf
        abaixo = sorted((p for p in edificio.pavimentos if p.cota < cota_topo - 1e-9), key=lambda p: p.cota)
        corpo = QHBoxLayout(self)
        corpo.setSpacing(12)
        self.esquema = EsquemaEmpuxo(self)
        self.esquema.mostrar(edificio, None)          # sem o hachurado do pavimento em edição: o trapézio é o destaque
        corpo.addWidget(self.esquema, 1)
        painel = QWidget()
        painel.setObjectName("painelEmpuxo")
        painel.setFixedWidth(LARGURA_PAINEL)
        corpo.addWidget(painel)
        coluna = QVBoxLayout(painel)
        coluna.setContentsMargins(0, 0, 0, 0)
        # uma grade só para o painel inteiro (pedido do Eng. Rodrigo de 13/12/2026: caixas alinhadas): os rótulos numa
        # coluna de largura fixa e os campos nas duas colunas iguais à direita, em blocos com título
        grade = QGridLayout()
        grade.setHorizontalSpacing(8)
        grade.setVerticalSpacing(6)
        grade.setColumnMinimumWidth(0, LARGURA_ROTULO)
        grade.setColumnStretch(1, 1)
        grade.setColumnStretch(2, 1)
        linha = 0

        def secao(titulo: str) -> None:
            nonlocal linha
            if linha:
                grade.setRowMinimumHeight(linha, 8)
                linha += 1
            rotulo = QLabel(titulo)
            rotulo.setObjectName("secaoEmpuxo")
            pintar(rotulo, lambda: f"font-weight:600; color:{CORES.texto}; border-bottom:1px solid {CORES.borda};"
                                   "padding-bottom:2px;")
            grade.addWidget(rotulo, linha, 0, 1, 3)
            linha += 1

        def campo(rotulo: str, widget: QWidget, colunas: int = 2) -> None:
            nonlocal linha
            grade.addWidget(QLabel(rotulo), linha, 0)
            grade.addWidget(widget, linha, 1, 1, colunas)
            linha += 1

        secao("Carga")
        self.nome = QLineEdit(carga.nome)
        self.nome.setObjectName("nomeEmpuxo")
        campo("Identificação", self.nome)
        self.caso = QSpinBox()
        self.caso.setObjectName("casoEmpuxo")
        self.caso.setRange(1, 99)
        self.caso.setValue(max(int(carga.caso), 1))
        self.caso.setToolTip("Caso de empuxo 1, 2...: cada um combina separadamente")
        campo("Caso de empuxo", self.caso, 1)
        secao("Trapézio")
        topo = QLabel(self.topo.nome if self.topo is not None else "?")
        topo.setObjectName("topoEmpuxo")
        topo.setToolTip("A planta em que a linha da carga foi lançada")
        campo("Topo", topo)
        self.base = QComboBox()
        self.base.setObjectName("baseEmpuxo")
        for p in reversed(abaixo):                     # a mais perto do topo primeiro, como no esquema de cima a baixo
            self.base.addItem(p.nome, p.id)
        k = self.base.findData(carga.pavimento_base_id)
        self.base.setCurrentIndex(k if k >= 0 else 0)
        campo("Base", self.base)
        secao(f"Pressões ({self.unidade})")
        for col, titulo in ((1, "Permanente"), (2, "Acidental")):
            cab = QLabel(titulo)
            cab.setAlignment(Qt.AlignmentFlag.AlignCenter)
            pintar(cab, lambda: f"color:{CORES.texto_secundario};")
            grade.addWidget(cab, linha, col)
        linha += 1
        self.campos = {}
        self._exibidos = {}
        for rotulo, sufixo in (("Topo", "topo"), ("Base", "base")):     # TOPO em cima, como na planta
            grade.addWidget(QLabel(rotulo), linha, 0)
            for col, natureza in enumerate(("g", "q"), start=1):
                atributo = f"{natureza}_{sufixo}"
                valor = float(getattr(carga, atributo))
                caixa = QLineEdit(formatar_numero(de_interna(valor, "pressao", self.unidade), 3))
                caixa.setObjectName(f"empuxo_{atributo}")
                caixa.setAlignment(Qt.AlignmentFlag.AlignRight)
                grade.addWidget(caixa, linha, col)
                self.campos[atributo] = caixa
                self._exibidos[atributo] = (caixa.text(), valor)
            linha += 1
        secao("Observações")
        self.descricao = QLineEdit(carga.descricao)
        self.descricao.setObjectName("descricaoEmpuxo")
        campo("Descrição", self.descricao)
        coluna.addLayout(grade)
        coluna.addSpacing(10)
        nota = QLabel(NOTA)
        nota.setObjectName("notaEmpuxo")
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario}; background:{CORES.fundo_painel}; "
                             f"border:1px solid {CORES.borda}; border-radius:4px; padding:8px;")
        coluna.addWidget(nota)
        coluna.addStretch(1)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.base.currentIndexChanged.connect(lambda *_: self._conferir())
        for caixa in self.campos.values():
            caixa.textChanged.connect(lambda *_: self._conferir())
        self.esquema.nivelClicado.connect(self.clicar_nivel)
        self.barra.aplicar.connect(self._aceitar)
        self.barra.cancelar.connect(self.reject)
        self._conferir()
        self.resize(1000, 640)

    def clicar_nivel(self, pavimento_id: str) -> None:
        """O clique num nível abaixo do topo escolhe a planta da base; no topo ou acima não muda nada."""
        k = self.base.findData(pavimento_id)
        if k >= 0:
            self.base.setCurrentIndex(k)

    def _valor(self, atributo: str) -> float:
        texto, interno = self._exibidos[atributo]
        atual = self.campos[atributo].text().strip()
        if atual == texto:
            return interno                              # sem arredondar o que veio do modelo
        try:
            v = para_interna(ler_numero(atual or "0"), "pressao", self.unidade)
        except ValueError:
            raise ValueError(atributo.replace("_", " na ").replace("g ", "permanente ").replace("q ", "acidental "))
        if not math.isfinite(v) or v < 0:
            raise ValueError("pressão negativa")
        return v

    def carga(self) -> el.CargaEmpuxo:
        c = self._carga
        valores = {k: self._valor(k) for k in self.campos}
        return el.CargaEmpuxo(list(c.pontos), self.base.currentData() or "", c.id, caso=int(self.caso.value()),
                              descricao=self.descricao.text().strip(), nome=self.nome.text().strip() or c.nome,
                              revisao=c.revisao, **valores)

    def _conferir(self) -> None:
        u = self.unidade
        try:
            c = self.carga()
        except ValueError as erro:
            self.barra.botao_aplicar.setEnabled(False)
            self.barra.motivo.setText(f"Valor inválido: {erro}")
            return
        base = self.base.currentText()
        topo = self.topo.nome if self.topo is not None else ""

        def txt(g, q):
            gs = formatar_numero(de_interna(g, "pressao", u), 3)
            return gs if q == 0 else f"{gs}/{formatar_numero(de_interna(q, 'pressao', u), 3)}"
        self.esquema.definir(c.pavimento_base_id, self.topo.id if self.topo is not None else "",
                             (c.g_base + c.q_base, c.g_topo + c.q_topo),
                             (f"BASE {base}  {txt(c.g_base, c.q_base)} {u}",
                              f"TOPO {topo}  {txt(c.g_topo, c.q_topo)} {u}"))
        ok = bool(c.pavimento_base_id) and (c.g_base + c.q_base + c.g_topo + c.q_topo) > 0
        self.barra.botao_aplicar.setEnabled(ok)
        self.barra.motivo.setText("" if ok else ("Não há planta abaixo do topo para a base" if not c.pavimento_base_id
                                                 else "Pressões nulas"))

    def _aceitar(self) -> None:
        try:
            self.carga()
        except ValueError:
            return
        self.accept()
