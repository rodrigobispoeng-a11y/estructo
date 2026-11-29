"""Nasce / morre do pilar pelo esquema dos pavimentos (pedido do Eng. Rodrigo, 10/11/2026).

O botão Nasce / morre abre esta janela com o corte esquemático do edifício (o mesmo dos Dados do edifício). Um clique
num andar escolhe a planta em que o pilar nasce; o clique seguinte, a planta em que morre (o seletor "O clique escolhe"
diz qual vem). Os andares em que o pilar existe ficam com o pilar central na cor da seleção, com "Nasce" e "Morre"
escritos ao lado. As duas listas embaixo mostram e também mudam a escolha.

Convenção do TQS (pedidos do Eng. Rodrigo, 26/11/2026; D-590): cada nível é uma linha do esquema; o pilar nasce no
nível do pé do primeiro lance (a fundação, por exemplo) e morre no nível em que o último lance chega (a cobertura, por
exemplo). O clique escolhe o nível mais próximo. É a mesma convenção do modelo (`elementos.plantas_do_pilar`).
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel,
                               QRadioButton, QVBoxLayout)

from estructo.modelo import Edificio
from estructo.modelo.elementos import Pilar, plantas_do_pilar
from estructo_ui.corte_esquematico import CorteEsquematico
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar


class EsquemaNasceMorre(CorteEsquematico):
    """Corte esquemático clicável: devolve a planta do andar clicado e mostra o trecho do pilar."""
    andarClicado = Signal(str)          # ID da planta (pavimento) do andar clicado

    def __init__(self, pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("esquemaNasceMorre")
        self.setMinimumSize(360, 420)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.nasce_id = ""
        self.morre_id = ""               # planta em que o último lance chega (convenção do TQS)
        self.arrastar_com_esquerdo = False   # o clique esquerdo escolhe o andar; o do meio arrasta o zoom

    def definir_trecho(self, nasce_id: str, morre_id: str) -> None:
        self.nasce_id, self.morre_id = nasce_id, morre_id
        self.update()

    def plantas_do_trecho(self) -> list[str]:
        """IDs das plantas com lance do pilar (os lances que chegam a elas, `elementos.plantas_do_pilar`); vazio se a
        escolha não forma trecho."""
        if self.edificio is None:
            return []
        teste = Pilar(nasce_pavimento_id=self.nasce_id, morre_pavimento_id=self.morre_id)
        return [p.id for p in plantas_do_pilar(self.edificio, teste)]

    def faixas_do_trecho(self) -> list:
        """Os andares do esquema cuja faixa (acima do nível deles) o pilar ocupa, de baixo para cima."""
        g = self.geometria()
        if g is None or not self.plantas_do_trecho():
            return []
        k0 = next(k for k, a in enumerate(g.andares) if a.pavimento_id == self.nasce_id)
        k1 = max(k for k, a in enumerate(g.andares) if a.pavimento_id == self.morre_id)
        return g.andares[k0:k1]

    def andar_no_ponto(self, ponto: QPointF) -> str:
        """A planta do nível (linha) mais próximo do clique."""
        g = self.geometria()
        if g is None or not g.andares:
            return ""
        y = self.no_desenho(ponto).y()          # o clique na tela, nas coordenadas do desenho sem zoom
        return min(g.andares, key=lambda a: abs(a.retangulo.bottom() - y)).pavimento_id

    def mousePressEvent(self, evento) -> None:  # noqa: N802
        if evento.button() == Qt.MouseButton.LeftButton:
            ident = self.andar_no_ponto(evento.position())
            if ident:
                self.andarClicado.emit(ident)
            evento.accept()
            return
        super().mousePressEvent(evento)

    def paintEvent(self, evento) -> None:  # noqa: N802
        super().paintEvent(evento)
        no_trecho = [a for a in self.faixas_do_trecho() if a.pilares]
        if not no_trecho:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setTransform(self.transformacao())
        cor = QColor(CORES.selecao_vista)
        caneta = QPen(cor.darker(130), 1.2)
        caneta.setCosmetic(True)
        p.setPen(caneta)
        for a in no_trecho:                              # o pilar central de cada andar do trecho
            p.fillRect(a.pilares[len(a.pilares) // 2], cor)
            p.drawRect(a.pilares[len(a.pilares) // 2])
        if no_trecho:
            baixo, cima = no_trecho[0], no_trecho[-1]
            x = max(r.right() for r in (baixo.pilares[len(baixo.pilares) // 2], cima.pilares[len(cima.pilares) // 2]))
            altura = QFontMetricsF(self.font()).height()     # texto do desenho: cresce com o zoom, como o corte
            p.setPen(QPen(cor.darker(150)))
            p.drawText(QRectF(x + 4, baixo.retangulo.bottom() - altura, 80, altura),
                       Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, "Nasce")
            p.drawText(QRectF(x + 4, cima.retangulo.top() + (cima.laje.height() if cima.laje else 0), 80, altura),
                       Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, "Morre")
        p.end()


class JanelaNasceMorre(QDialog):
    """Escolha gráfica de onde o pilar (ou os pilares escolhidos) nasce e morre."""

    def __init__(self, edificio: Edificio, nomes: list[str], nasce_id: str, morre_id: str, pai=None,
                 diferentes: bool = False) -> None:
        super().__init__(pai)
        self.setObjectName("janelaNasceMorre")
        self.setWindowTitle("Nasce / morre")
        self.edificio = edificio
        plantas = sorted(edificio.pavimentos, key=lambda p: p.cota)
        layout = QVBoxLayout(self)
        cabecalho = f"Pilar{'es' if len(nomes) > 1 else ''}: {', '.join(nomes)}"
        if diferentes:                                   # revisão: a janela abre com os valores do primeiro
            cabecalho += f" (nascem e morrem em plantas diferentes; abre com as do {nomes[0]}, o OK vale para todos)"
        rotulo = QLabel(cabecalho)
        rotulo.setWordWrap(True)
        layout.addWidget(rotulo)
        self.esquema = EsquemaNasceMorre(self)
        self.esquema.mostrar(edificio, None)
        layout.addWidget(self.esquema, 1)
        escolha = QHBoxLayout()
        escolha.addWidget(QLabel("O clique no esquema escolhe:"))
        self.grupo = QButtonGroup(self)
        self.opcao_nasce = QRadioButton("onde nasce")
        self.opcao_morre = QRadioButton("onde morre")
        for k, botao in enumerate((self.opcao_nasce, self.opcao_morre)):
            self.grupo.addButton(botao, k)
            escolha.addWidget(botao)
        escolha.addStretch(1)
        self.opcao_nasce.setChecked(True)
        layout.addLayout(escolha)
        formulario = QFormLayout()
        self.nasce = QComboBox()
        self.nasce.setObjectName("nascePlanta")
        self.morre = QComboBox()
        self.morre.setObjectName("morrePlanta")
        for combo in (self.nasce, self.morre):
            for p in plantas:
                combo.addItem(p.nome, p.id)
        formulario.addRow("Nasce na planta", self.nasce)
        formulario.addRow("Morre na planta", self.morre)
        layout.addLayout(formulario)
        self.aviso = QLabel()
        self.aviso.setObjectName("avisoNasceMorre")
        self.aviso.setWordWrap(True)
        layout.addWidget(self.aviso)
        self.botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.botoes.accepted.connect(self.accept)
        self.botoes.rejected.connect(self.reject)
        layout.addWidget(self.botoes)
        self._colocar(self.nasce, nasce_id or (plantas[0].id if plantas else ""))
        self._colocar(self.morre, morre_id or (plantas[-1].id if plantas else ""))
        self.nasce.currentIndexChanged.connect(self._atualizar)
        self.morre.currentIndexChanged.connect(self._atualizar)
        self.esquema.andarClicado.connect(self.clicar_andar)
        self._atualizar()
        self.resize(520, 640)

    @staticmethod
    def _colocar(combo: QComboBox, ident: str) -> None:
        k = combo.findData(ident)
        if k >= 0:
            combo.setCurrentIndex(k)

    def clicar_andar(self, pavimento_id: str) -> None:
        """Clique perto de um nível: no Nasce, o pilar nasce nele; no Morre, chega a ele. Depois do Nasce, a vez é do
        Morre."""
        if self.opcao_nasce.isChecked():
            self._colocar(self.nasce, pavimento_id)
            self.opcao_morre.setChecked(True)
        else:
            self._colocar(self.morre, pavimento_id)
            self.opcao_nasce.setChecked(True)

    def escolha(self) -> tuple[str, str]:
        """(nasce, morre): o nível do pé do primeiro lance e o nível em que o último chega (D-590)."""
        return self.nasce.currentData() or "", self.morre.currentData() or ""

    def _atualizar(self) -> None:
        self.esquema.definir_trecho(self.nasce.currentData() or "", self.morre.currentData() or "")
        trecho = self.esquema.plantas_do_trecho()
        n = len(trecho)
        ok = n > 0
        andares = sum(1 for i in self.edificio.instancias() if i.pavimento_id in trecho)
        repetidas = [p.nome for p in self.edificio.pavimentos
                     if p.id in trecho and isinstance(p.repeticoes, int) and p.repeticoes > 1]
        texto = (f"{n} planta{'s' if n != 1 else ''} ({andares} andar{'es' if andares != 1 else ''}) com o pilar."
                 if ok else "A planta em que o pilar morre precisa ficar acima da que ele nasce.")
        if ok and repetidas:                             # nasce e morre são por planta (revisão)
            texto += (f" {', '.join(repetidas)} vale para todas as repetições: o pilar não nasce nem morre numa "
                      "repetição só.")
        self.aviso.setText(texto)
        pintar(self.aviso, lambda: "" if ok else f"color: {CORES.vermelho};")
        self.botoes.button(QDialogButtonBox.StandardButton.Ok).setEnabled(ok)
