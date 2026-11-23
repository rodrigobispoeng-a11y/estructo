"""Hachura de desenho (pedido do Eng. Rodrigo, 11/11/2026 19h27): padrão, cor e transparência da hachura que o usuário
desenha por polígono fechado ou retângulo, só no modo fôrmas (Ctrl+P).

22/11/2026 20h49: os padrões são os do CAD (`estructo.desenho.padroes_hachura`), com a amostra de cada um na lista."""
from __future__ import annotations

from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QColorDialog, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QHBoxLayout, QInputDialog,
    QMessageBox, QPushButton, QSlider, QLabel,
    QVBoxLayout, QWidget,
)
from PySide6.QtCore import QLineF, QSize, Qt

from estructo.desenho import biblioteca_hachuras as bh
from estructo.desenho import padroes_hachura as ph
from estructo.modelo.elementos import ESTILOS_BORDA, PADROES_HACHURA
from estructo_ui.entrada import BarraAplicarCancelar


AMOSTRA_PX = (60, 24)
AMOSTRA_MM = (24.0, 9.6)                # a amostra mostra o padrão como sai no papel, 2,5 px por mm


def amostra(nome: str) -> QIcon:
    """Ícone com o padrão em tamanho de papel (escala 1:1000 com o modelo em m = mm de papel)."""
    w, h = AMOSTRA_PX
    k = w / AMOSTRA_MM[0]
    imagem = QPixmap(w, h)
    imagem.fill(QColor("#FFFFFF"))
    pintor = QPainter(imagem)
    pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
    pintor.setPen(QPen(QColor("#000000"), 1.0))
    cantos = [(0.0, 0.0), (AMOSTRA_MM[0] / 1000, 0.0), (AMOSTRA_MM[0] / 1000, AMOSTRA_MM[1] / 1000),
              (0.0, AMOSTRA_MM[1] / 1000)]
    if nome == "Sólida":
        pintor.fillRect(0, 0, w, h, QColor("#000000"))
    for (ax, ay), (bx, by) in ph.segmentos(cantos, nome, 1.0):
        pintor.drawLine(QLineF(ax * 1000 * k, h - ay * 1000 * k, bx * 1000 * k, h - by * 1000 * k))
    pintor.setPen(QPen(QColor("#808080"), 1.0))
    pintor.drawRect(0, 0, w - 1, h - 1)
    pintor.end()
    return QIcon(imagem)


class _BotaoCor(QWidget):
    """Botão com a cor escolhida e o botão da alternativa (sem cor própria)."""

    def __init__(self, nome: str, cor: str, alternativa: str, titulo: str) -> None:
        super().__init__()
        self._cor, self.alternativa, self.titulo = cor, alternativa, titulo
        self.botao = QPushButton()
        self.botao.setObjectName(nome)
        self.botao.clicked.connect(self._escolher)
        sem = QPushButton(alternativa)
        sem.clicked.connect(lambda: self.definir(""))
        linha = QHBoxLayout(self)
        linha.setContentsMargins(0, 0, 0, 0)
        linha.addWidget(self.botao, 1)
        linha.addWidget(sem)
        self.definir(cor)

    def cor(self) -> str:
        return self._cor

    def definir(self, cor: str) -> None:
        self._cor = cor
        self.botao.setText(cor.upper() if cor else self.alternativa.replace("Usar a", "A"))
        if cor:
            claro = QColor(cor).lightness() > 128
            self.botao.setStyleSheet(f"background:{cor}; color:{'#000000' if claro else '#FFFFFF'};")
        else:
            self.botao.setStyleSheet("")

    def _escolher(self) -> None:
        cor = QColorDialog.getColor(QColor(self._cor or "#808080"), self, self.titulo)
        if cor.isValid():
            self.definir(cor.name().upper())


def _transparencia(nome: str, opacidade: float) -> tuple[QSlider, QHBoxLayout]:
    barra = QSlider(Qt.Orientation.Horizontal)
    barra.setObjectName(nome)
    barra.setRange(0, 100)
    barra.setValue(round((1.0 - opacidade) * 100))
    rotulo = QLabel(f"{barra.value()} %")
    barra.valueChanged.connect(lambda v: rotulo.setText(f"{v} %"))
    linha = QHBoxLayout()
    linha.addWidget(barra, 1)
    linha.addWidget(rotulo)
    return barra, linha


class JanelaHachura(QDialog):
    """Toda a aparência da hachura (pedidos de 22/11/2026 21h01 a 21h05): padrão, escala e ângulo; cor e transparência
    das linhas; fundo sólido com cor e transparência próprias; borda (cor, espessura, estilo ou sem borda); e a lista
    de hachuras predefinidas do usuário (escolher, gravar a atual com um nome, apagar)."""

    def __init__(self, campos: dict | str | None = None, biblioteca=(), pai: QWidget | None = None) -> None:
        super().__init__(pai)
        if isinstance(campos, str):
            campos = {"padrao_hachura": campos}
        v = {**bh.campos(bh.Predefinida("")), **(campos or {})}
        self.biblioteca = tuple(biblioteca)
        self.setObjectName("janelaHachura")
        self.setWindowTitle("Hachura")
        coluna = QVBoxLayout(self)
        # predefinidas do usuário
        linha_p = QHBoxLayout()
        self.predefinida = QComboBox()
        self.predefinida.setObjectName("predefinidaHachura")
        self.predefinida.setIconSize(QSize(*AMOSTRA_PX))
        self.predefinida.activated.connect(self._usar_predefinida)
        self.botao_gravar = QPushButton("Gravar como…")
        self.botao_gravar.setObjectName("gravarPredefinida")
        self.botao_gravar.clicked.connect(self._gravar_predefinida)
        self.botao_apagar = QPushButton("Apagar")
        self.botao_apagar.setObjectName("apagarPredefinida")
        self.botao_apagar.clicked.connect(self._apagar_predefinida)
        linha_p.addWidget(self.predefinida, 1)
        linha_p.addWidget(self.botao_gravar)
        linha_p.addWidget(self.botao_apagar)
        linha_e = QHBoxLayout()                          # a lista vai para o template, o padrão do usuário ou um arquivo
        self.gravar_como_padrao = False
        for rotulo, nome, acao in (("Exportar…", "exportarHachuras", self._exportar),
                                   ("Importar…", "importarHachuras", self._importar),
                                   ("Gravar como meu padrão", "padraoHachuras", self._marcar_padrao)):
            b = QPushButton(rotulo)
            b.setObjectName(nome)
            b.clicked.connect(acao)
            linha_e.addWidget(b)
        linha_e.addStretch(1)
        forma = QFormLayout()
        forma.addRow("Minhas hachuras", linha_p)
        forma.addRow("", linha_e)
        self.padrao = QComboBox()
        self.padrao.setObjectName("padraoHachura")
        self.padrao.setIconSize(QSize(*AMOSTRA_PX))
        for nome in ph.ORDEM:
            if nome in PADROES_HACHURA:
                self.padrao.addItem(amostra(nome), ph.rotulo(nome), nome)
        forma.addRow("Padrão original (CAD)", self.padrao)
        self.escala = QDoubleSpinBox()
        self.escala.setObjectName("escalaHachura")
        self.escala.setRange(0.01, 100.0)
        self.escala.setDecimals(2)
        self.escala.setSingleStep(0.25)
        forma.addRow("Escala do padrão", self.escala)
        self.angulo = QDoubleSpinBox()
        self.angulo.setObjectName("anguloHachura")
        self.angulo.setRange(-360.0, 360.0)
        self.angulo.setDecimals(1)
        self.angulo.setSingleStep(15.0)
        self.angulo.setSuffix("°")
        forma.addRow("Ângulo do padrão", self.angulo)
        self.cor = _BotaoCor("corHachura", "", "Da layer", "Cor da hachura")
        self.botao_cor = self.cor.botao
        forma.addRow("Cor das linhas", self.cor)
        self.transparencia, linha_t = _transparencia("transparenciaHachura", 1.0)
        forma.addRow("Transparência das linhas", linha_t)
        self.fundo = _BotaoCor("fundoHachura", "", "Sem fundo", "Cor do fundo da hachura")
        forma.addRow("Fundo sólido", self.fundo)
        self.transparencia_fundo, linha_f = _transparencia("transparenciaFundoHachura", 1.0)
        forma.addRow("Transparência do fundo", linha_f)
        self.borda = QComboBox()
        self.borda.setObjectName("bordaHachura")
        self.borda.addItems(ESTILOS_BORDA)
        forma.addRow("Borda", self.borda)
        self.espessura_borda = QDoubleSpinBox()
        self.espessura_borda.setObjectName("espessuraBordaHachura")
        self.espessura_borda.setRange(0.0, 2.0)
        self.espessura_borda.setDecimals(2)
        self.espessura_borda.setSingleStep(0.05)
        self.espessura_borda.setSuffix(" mm")
        self.espessura_borda.setSpecialValueText("Fina")
        forma.addRow("Espessura da borda", self.espessura_borda)
        self.cor_borda = _BotaoCor("corBordaHachura", "", "Usar a das linhas", "Cor da borda")
        forma.addRow("Cor da borda", self.cor_borda)
        coluna.addLayout(forma)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        self.barra.botao_aplicar.setEnabled(True)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        coluna.addWidget(self.barra)
        self.definir_campos(v)
        self._listar_predefinidas()

    # --- campos -----------------------------------------------------------------------------------------------
    def definir_campos(self, v: dict) -> None:
        k = self.padrao.findData(v.get("padrao_hachura") if v.get("padrao_hachura") in PADROES_HACHURA else "Diagonal")
        self.padrao.setCurrentIndex(max(k, 0))
        self.escala.setValue(float(v.get("escala_hachura") or 1.0))
        self.angulo.setValue(float(v.get("angulo_hachura") or 0.0))
        self.cor.definir(v.get("cor") or "")
        self.transparencia.setValue(round((1.0 - float(v.get("opacidade", 1.0))) * 100))
        self.fundo.definir(v.get("fundo_hachura") or "")
        self.transparencia_fundo.setValue(round((1.0 - float(v.get("opacidade_fundo", 1.0))) * 100))
        self.borda.setCurrentText(v.get("borda_hachura") or "Contínua")
        self.espessura_borda.setValue(float(v.get("espessura_borda_hachura") or 0.0))
        self.cor_borda.definir(v.get("cor_borda") or "")

    def campos(self) -> dict:
        """Os campos da hachura (os do `DesenhoPlanta`)."""
        return {"padrao_hachura": self.padrao.currentData(), "escala_hachura": round(self.escala.value(), 4),
                "angulo_hachura": round(self.angulo.value(), 4), "cor": self.cor.cor(),
                "opacidade": round(1.0 - self.transparencia.value() / 100.0, 4), "fundo_hachura": self.fundo.cor(),
                "opacidade_fundo": round(1.0 - self.transparencia_fundo.value() / 100.0, 4),
                "borda_hachura": self.borda.currentText(),
                "espessura_borda_hachura": round(self.espessura_borda.value(), 4), "cor_borda": self.cor_borda.cor()}

    def definir_cor(self, cor: str) -> None:
        self.cor.definir(cor)

    def valores(self) -> tuple[str, str, float]:
        """(padrão, cor "#RRGGBB" ou "" = a da layer, opacidade de 0 a 1)."""
        c = self.campos()
        return c["padrao_hachura"], c["cor"], c["opacidade"]

    # --- predefinidas -----------------------------------------------------------------------------------------
    def _listar_predefinidas(self, escolher: str = "") -> None:
        self.predefinida.clear()
        self.predefinida.addItem("— escolha para preencher —", "")
        for p in self.biblioteca:
            self.predefinida.addItem(amostra(p.padrao_hachura), p.nome, p.nome)
        self.predefinida.setCurrentIndex(max(self.predefinida.findData(escolher), 0))
        self.botao_apagar.setEnabled(bool(self.biblioteca))

    def _usar_predefinida(self, *_args) -> None:
        nome = self.predefinida.currentData()
        p = next((x for x in self.biblioteca if x.nome == nome), None)
        if p is not None:
            self.definir_campos(bh.campos(p))

    def usar_predefinida(self, nome: str) -> bool:
        k = self.predefinida.findData(nome)
        if k <= 0:
            return False
        self.predefinida.setCurrentIndex(k)
        self._usar_predefinida()
        return True

    def gravar_predefinida(self, nome: str) -> bool:
        """Grava a hachura atual na lista com o nome (substitui a de mesmo nome)."""
        if not nome.strip():
            return False
        try:
            self.biblioteca = bh.gravar(self.biblioteca, nome, bh.Predefinida(nome, **self.campos()))
        except bh.BibliotecaInvalida:
            return False
        self._listar_predefinidas(nome.strip())
        return True

    def _gravar_predefinida(self) -> None:
        atual = self.predefinida.currentData() or ""
        nome, ok = QInputDialog.getText(self, "Gravar hachura predefinida", "Nome:", text=atual)
        if ok:
            self.gravar_predefinida(nome)

    def _apagar_predefinida(self) -> None:
        nome = self.predefinida.currentData()
        if nome:
            self.biblioteca = bh.apagar(self.biblioteca, nome)
            self._listar_predefinidas()

    def _exportar(self) -> None:
        caminho, _f = QFileDialog.getSaveFileName(self, "Exportar hachuras", f"hachuras{bh.EXTENSAO}",
                                                  f"Hachuras do Estructo (*{bh.EXTENSAO})")
        if caminho:
            bh.exportar(self.biblioteca, caminho)

    def importar(self, caminho) -> bool:
        """Junta as do arquivo à lista (a de mesmo nome é trocada pela do arquivo)."""
        try:
            novas = bh.importar(caminho)
        except (OSError, bh.BibliotecaInvalida) as erro:
            QMessageBox.warning(self, "Importar hachuras", str(erro))
            return False
        for p in novas:
            self.biblioteca = bh.gravar(self.biblioteca, p.nome, p)
        self._listar_predefinidas()
        return True

    def _importar(self) -> None:
        caminho, _f = QFileDialog.getOpenFileName(self, "Importar hachuras", "", f"Hachuras do Estructo (*{bh.EXTENSAO})")
        if caminho:
            self.importar(caminho)

    def _marcar_padrao(self) -> None:
        self.gravar_como_padrao = True
        self.botao_gravar.setToolTip("A lista vira o seu padrão ao fechar a janela")
