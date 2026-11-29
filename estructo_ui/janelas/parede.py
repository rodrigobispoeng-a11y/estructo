"""Janela «Parede» (frente de cargas, 22/11/2026, D-463): escolhe a parede pré-definida na lista suspensa e pede só a
altura; mostra a conta q = peso × altura na unidade do perfil. Sem cálculo aqui: a conta é a de
`estructo.cargas.alvenarias.carga_linear`."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QDialog, QFormLayout, QLabel, QLineEdit, QVBoxLayout, QWidget

from estructo.cargas import alvenarias as alv
from estructo.unidades import de_interna, formatar_numero, ler_numero, unidade_de_apresentacao
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar


class JanelaParede(QDialog):
    def __init__(self, codigo: str = "", altura: float | None = None, perfil: str = "TQS",
                 pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaParede")
        self.setWindowTitle("Parede")
        self.unidade = unidade_de_apresentacao("forca_por_comprimento", perfil)
        coluna = QVBoxLayout(self)
        form = QFormLayout()
        self.tipo = QComboBox()
        self.tipo.setObjectName("tipoParede")
        for a in alv.ALVENARIAS:
            self.tipo.addItem(f"{a.descricao} ({formatar_numero(a.peso, 1)} kN/m²)", a.codigo)
        self.tipo.setCurrentIndex(max(self.tipo.findData(codigo), 0))
        form.addRow("Parede", self.tipo)
        self.altura = QLineEdit()
        self.altura.setObjectName("alturaParede")
        form.addRow("Altura (m)", self.altura)
        self.conta = QLabel()
        self.conta.setObjectName("contaParede")
        form.addRow("Carga", self.conta)
        coluna.addLayout(form)
        self.fonte = QLabel()
        self.fonte.setWordWrap(True)
        pintar(self.fonte, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.fonte)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self._altura_digitada = altura is not None
        self.altura.setText(formatar_numero(altura if altura is not None else self._escolhida().altura_padrao, 2))
        self.tipo.currentIndexChanged.connect(self._trocou_tipo)
        self.altura.textEdited.connect(self._digitou)
        self.altura.textChanged.connect(lambda *_: self._conferir())
        self.barra.aplicar.connect(self._aceitar)
        self.barra.cancelar.connect(self.reject)
        self._conferir()

    def _escolhida(self) -> alv.Alvenaria:
        return alv.alvenaria(self.tipo.currentData())

    def _digitou(self, *_):
        self._altura_digitada = True

    def _trocou_tipo(self, *_):
        if not self._altura_digitada:                  # a altura padrão acompanha a parede (parapeito 1,10 m)
            self.altura.setText(formatar_numero(self._escolhida().altura_padrao, 2))
        self._conferir()

    def escolha(self) -> tuple[str, float]:
        """(código, altura em m); ValueError se a altura não se lê ou não vale para a parede."""
        h = ler_numero(self.altura.text())
        alv.carga_linear(self.tipo.currentData(), h)
        return self.tipo.currentData(), h

    def _conferir(self) -> None:
        a = self._escolhida()
        self.fonte.setText(a.fonte)
        try:
            codigo, h = self.escolha()
        except ValueError as erro:
            self.conta.setText("")
            self.barra.botao_aplicar.setEnabled(False)
            self.barra.motivo.setText(str(erro) if "altura" in str(erro) or "caixilho" in str(erro)
                                      else "Altura inválida")
            return
        q = alv.carga_linear(codigo, h)
        self.conta.setText(f"{formatar_numero(a.peso, 2)} kN/m² × {formatar_numero(h, 2)} m = "
                           f"{formatar_numero(q, 2)} kN/m ({formatar_numero(de_interna(q, 'forca_por_comprimento', self.unidade), 3)} {self.unidade})")
        self.barra.botao_aplicar.setEnabled(True)
        self.barra.motivo.setText("")

    def _aceitar(self) -> None:
        try:
            self.escolha()
        except ValueError:
            return
        self.accept()
