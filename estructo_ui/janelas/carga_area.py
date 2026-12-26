"""Fatia 3 da frente de cargas (22/11/2026, D-468): janela da carga por área lançada na planta (adicional na laje
inteira, por clique, ou numa região da laje, por polígono). Valor (tf/m² no perfil TQS), natureza, caso (D-460) e
descrição. A biblioteca da NBR 6120 continua na janela de cargas da laje."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QDialog, QFormLayout, QLabel, QLineEdit, QVBoxLayout, QWidget

from estructo.modelo import elementos as el
from estructo.modelo.casos_carga import casos_do_edificio
from estructo.unidades import de_interna, formatar_numero, ler_numero, para_interna, unidade_de_apresentacao
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.janelas.carga_pontual import rotulo_do_caso
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar


class JanelaCargaArea(QDialog):
    def __init__(self, edificio=None, perfil: str = "TQS", pai: QWidget | None = None, titulo: str = "Carga por área",
                 onde: str = "", anterior=None, editando: bool = False) -> None:
        super().__init__(pai)
        self.setObjectName("janelaCargaArea")
        self.setWindowTitle(titulo)
        self.unidade = unidade_de_apresentacao("pressao", perfil)
        self._casos = casos_do_edificio(edificio) if edificio is not None else []
        coluna = QVBoxLayout(self)
        if onde:
            rot = QLabel(onde)
            rot.setWordWrap(True)
            coluna.addWidget(rot)
        form = QFormLayout()
        self.valor = QLineEdit("0")
        self.valor.setObjectName("valorCargaArea")
        form.addRow(f"Valor ({self.unidade})", self.valor)
        self.natureza = QComboBox()
        self.natureza.addItems(el.NATUREZAS_CARGA)
        form.addRow("Natureza", self.natureza)
        self.caso = QComboBox()
        form.addRow("Caso", self.caso)
        self.descricao = QLineEdit()
        form.addRow("Descrição", self.descricao)
        coluna.addLayout(form)
        self.conta = QLabel()
        pintar(self.conta, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.conta)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self._exibido: tuple[str, float] | None = None   # (texto mostrado, valor exato): sem edição, vale o exato
        if anterior is not None:                         # a última escolha volta (valor, natureza, caso)
            self.valor.setText(formatar_numero(de_interna(anterior.valor, "pressao", self.unidade), 3))
            self._exibido = (self.valor.text(), float(anterior.valor))
            self.natureza.setCurrentText(anterior.natureza)
        self._encher_casos(getattr(anterior, "caso", "") if anterior is not None else "")
        if editando and anterior is not None:            # 23/11/2026: edição da carga lançada: a descrição dela
            self.descricao.setText(getattr(anterior, "descricao", "") or "")
        self.natureza.currentTextChanged.connect(lambda *_: self._encher_casos())
        self.valor.textChanged.connect(lambda *_: self._conferir())
        self.barra.aplicar.connect(self._aceitar)
        self.barra.cancelar.connect(self.reject)
        self._conferir()

    def _encher_casos(self, manter: str = "") -> None:
        self.caso.clear()
        for c in self._casos or []:
            if c.natureza == self.natureza.currentText():
                self.caso.addItem(rotulo_do_caso(c), c.id)
        if not self._casos:
            self.caso.addItem(self.natureza.currentText(), "")
        self.caso.setCurrentIndex(max(self.caso.findData(manter), 0))

    def carga(self) -> tuple[str, float, str, str]:
        """(natureza, valor kN/m², descrição, caso); ValueError se o valor é ilegível."""
        texto = self.valor.text()
        try:
            q = self._exibido[1] if self._exibido and texto == self._exibido[0] else para_interna(
                ler_numero(texto), "pressao", self.unidade)
        except ValueError:
            raise ValueError("valor") from None
        return self.natureza.currentText(), q, self.descricao.text().strip(), self.caso.currentData() or ""

    def _conferir(self) -> None:
        try:
            _n, q, _t, _c = self.carga()
        except ValueError as erro:
            self.conta.setText("")
            self.barra.botao_aplicar.setEnabled(False)
            self.barra.motivo.setText(f"Valor inválido: {erro}")
            return
        self.conta.setText(f"q = {formatar_numero(q, 2)} kN/m² "
                           f"({formatar_numero(de_interna(q, 'pressao', self.unidade), 3)} {self.unidade})")
        self.barra.botao_aplicar.setEnabled(q != 0.0)
        self.barra.motivo.setText("" if q != 0.0 else "Carga nula")

    def _aceitar(self) -> None:
        try:
            self.carga()
        except ValueError:
            return
        self.accept()
