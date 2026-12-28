"""Fatia 2 da frente de cargas (22/11/2026, D-467): janela da carga linear lançada na planta (parede sobre laje ou
carga num trecho da viga). Parede pré-definida (D-463: escolhe o tipo e informa só a altura) ou valor digitado, com
natureza, caso (D-460) e descrição. Sem cálculo aqui: q = peso × altura vem de `estructo.cargas.alvenarias`."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QDialog, QFormLayout, QLabel, QLineEdit, QVBoxLayout, QWidget

from estructo.cargas import alvenarias as alv
from estructo.modelo import elementos as el
from estructo.modelo.casos_carga import casos_do_edificio
from estructo.unidades import de_interna, formatar_numero, ler_numero, para_interna, unidade_de_apresentacao
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.janelas.carga_pontual import rotulo_do_caso
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar


class JanelaCargaLinear(QDialog):
    def __init__(self, edificio=None, perfil: str = "TQS", pai: QWidget | None = None, titulo: str = "Carga linear",
                 onde: str = "", anterior=None, editando: bool = False) -> None:
        super().__init__(pai)
        self.setObjectName("janelaCargaLinear")
        self.setWindowTitle(titulo)
        self.unidade = unidade_de_apresentacao("forca_por_comprimento", perfil)
        self._casos = casos_do_edificio(edificio) if edificio is not None else []
        coluna = QVBoxLayout(self)
        if onde:
            rot = QLabel(onde)
            rot.setWordWrap(True)
            coluna.addWidget(rot)
        form = QFormLayout()
        self.tipo = QComboBox()
        self.tipo.setObjectName("tipoCargaLinear")
        # antes de encher a lista: a parede da carga que o catálogo daqui não tem (ou tem com outro peso) entra nela
        par = alv.da_origem(getattr(anterior, "origem", None))
        for a in alv.paredes_disponiveis():
            self.tipo.addItem(alv.rotulo(a), a.codigo)
        self.tipo.addItem("Valor digitado", "")
        form.addRow("Carga", self.tipo)
        self.altura = QLineEdit(formatar_numero(alv.ALTURA_PADRAO, 2))
        self.altura.setObjectName("alturaCargaLinear")
        form.addRow("Altura (m)", self.altura)
        self.valor = QLineEdit("0")
        self.valor.setObjectName("valorCargaLinear")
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
        self.conta.setWordWrap(True)
        coluna.addWidget(self.conta)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self._altura_digitada = False
        self._altura_exibida: tuple[str, float] | None = None      # (texto mostrado, valor exato): sem edição, vale o exato
        self._valor_exibido: tuple[str, float] | None = None
        self._origem = None                              # (natureza, origem) da carga da biblioteca em edição
        if anterior is not None:                         # a última escolha volta (natureza, caso, tipo, altura)
            if par:
                self.tipo.setCurrentIndex(max(self.tipo.findData(par[0]), 0))
                self.altura.setText(formatar_numero(par[1], 2))
                self._altura_exibida = (self.altura.text(), par[1])
                self._altura_digitada = True
            else:
                self.tipo.setCurrentIndex(self.tipo.findData(""))
                self.valor.setText(formatar_numero(de_interna(anterior.valor, "forca_por_comprimento", self.unidade), 3))
                self._valor_exibido = (self.valor.text(), float(anterior.valor))
                self.natureza.setCurrentText(anterior.natureza)
                if editando:
                    self._origem = (anterior.natureza, getattr(anterior, "origem", None))
        self._encher_casos(getattr(anterior, "caso", "") if anterior is not None else "")
        if editando and anterior is not None:            # 23/11/2026: edição da carga lançada: a descrição dela
            self.descricao.setText(getattr(anterior, "descricao", "") or "")
        self.tipo.currentIndexChanged.connect(self._trocou)
        self.natureza.currentTextChanged.connect(lambda *_: self._encher_casos())
        self.altura.textEdited.connect(lambda *_: setattr(self, "_altura_digitada", True))
        for campo in (self.altura, self.valor):
            campo.textChanged.connect(lambda *_: self._conferir())
        self.barra.aplicar.connect(self._aceitar)
        self.barra.cancelar.connect(self.reject)
        self._trocou()

    def _encher_casos(self, manter: str = "") -> None:
        self.caso.clear()
        for c in self._casos or []:
            if c.natureza == self.natureza.currentText():
                self.caso.addItem(rotulo_do_caso(c), c.id)
        if not self._casos:
            self.caso.addItem(self.natureza.currentText(), "")
        self.caso.setCurrentIndex(max(self.caso.findData(manter), 0))

    def _trocou(self, *_) -> None:
        codigo = self.tipo.currentData()
        parede = bool(codigo)
        self.altura.setEnabled(parede)
        self.valor.setEnabled(not parede)
        if parede:
            self.natureza.setCurrentText(el.NATUREZAS_CARGA[0])        # parede é permanente
            if not self._altura_digitada:
                self.altura.setText(formatar_numero(alv.alvenaria(codigo).altura_padrao, 2))
        self.natureza.setEnabled(not parede)
        self._conferir()

    @staticmethod
    def _lido(texto: str, exibido: tuple[str, float] | None, ler) -> float:
        return exibido[1] if exibido is not None and texto == exibido[0] else ler(texto)

    def carga(self) -> tuple[str, float, str, dict | None, str]:
        """(natureza, valor kN/m, descrição, origem, caso); ValueError com o campo ilegível."""
        codigo = self.tipo.currentData()
        if codigo:
            try:
                h = self._lido(self.altura.text(), self._altura_exibida, ler_numero)
                q = alv.carga_linear(codigo, h)
            except ValueError as erro:
                raise ValueError(str(erro) if "caixilho" in str(erro) else "altura") from None
            texto = self.descricao.text().strip() or alv.descricao(codigo, h)
            return el.NATUREZAS_CARGA[0], q, texto, alv.origem(codigo, h), self.caso.currentData() or ""
        try:
            q = self._lido(self.valor.text(), self._valor_exibido,
                           lambda t: para_interna(ler_numero(t), "forca_por_comprimento", self.unidade))
        except ValueError:
            raise ValueError("valor") from None
        natureza = self.natureza.currentText()
        # a carga da biblioteca continua sendo ela enquanto a natureza e o valor não mudam
        da_biblioteca = self._origem and self._origem[0] == natureza and self.valor.text() == self._valor_exibido[0]
        return (natureza, q, self.descricao.text().strip(), self._origem[1] if da_biblioteca else None,
                self.caso.currentData() or "")

    def _conferir(self) -> None:
        try:
            _n, q, _t, _o, _c = self.carga()
        except ValueError as erro:
            self.conta.setText("")
            self.barra.botao_aplicar.setEnabled(False)
            self.barra.motivo.setText(f"Valor inválido: {erro}")
            return
        self.conta.setText(f"q = {formatar_numero(q, 2)} kN/m "
                           f"({formatar_numero(de_interna(q, 'forca_por_comprimento', self.unidade), 3)} {self.unidade})")
        self.barra.botao_aplicar.setEnabled(q != 0.0)
        self.barra.motivo.setText("" if q != 0.0 else "Carga nula")

    def _aceitar(self) -> None:
        try:
            self.carga()
        except ValueError:
            return
        self.accept()
