"""Pedido do Eng. Rodrigo (22/11/2026, D-470): janela do reservatório circular. Modelo da lista (caixas d'água Fortlev,
`estructo.cargas.reservatorios`) ou dimensões digitadas; natureza, caso (D-460) e descrição. Mostra o peso da água e
a pressão na base."""
from __future__ import annotations

import copy

from PySide6.QtWidgets import QComboBox, QDialog, QFormLayout, QLabel, QLineEdit, QVBoxLayout, QWidget

from estructo.cargas import reservatorios as rs
from estructo.modelo import elementos as el
from estructo.modelo.casos_carga import casos_do_edificio
from estructo.unidades import de_interna, formatar_numero, ler_numero, unidade_de_apresentacao
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.janelas.carga_pontual import rotulo_do_caso
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar


class JanelaReservatorio(QDialog):
    def __init__(self, carga: el.CargaReservatorio, edificio=None, perfil: str = "TQS", pai: QWidget | None = None,
                 titulo: str = "Reservatório") -> None:
        super().__init__(pai)
        self.setObjectName("janelaReservatorio")
        self.setWindowTitle(titulo)
        self._carga = copy.deepcopy(carga)
        self._casos = casos_do_edificio(edificio) if edificio is not None else []
        self.unidade_forca = unidade_de_apresentacao("forca", perfil)
        self.unidade_pressao = unidade_de_apresentacao("pressao", perfil)
        coluna = QVBoxLayout(self)
        form = QFormLayout()
        self.modelo = QComboBox()
        self.modelo.setObjectName("modeloReservatorio")
        for r in rs.RESERVATORIOS:
            self.modelo.addItem(f"{r.descricao}: base ø {formatar_numero(r.diametro_base, 2)} m, "
                                f"h {formatar_numero(r.altura, 2)} m", r.codigo)
        self.modelo.addItem("Dimensões digitadas", "")
        form.addRow("Modelo", self.modelo)
        self.capacidade = QLineEdit(f"{float(carga.capacidade):.0f}")      # sem ponto de milhar (ler_numero)
        form.addRow("Capacidade (L)", self.capacidade)
        self.diametro = QLineEdit(formatar_numero(carga.diametro, 2))
        form.addRow("Diâmetro da base (m)", self.diametro)
        self.altura = QLineEdit(formatar_numero(carga.altura, 2))
        form.addRow("Altura com tampa (m)", self.altura)
        # (texto mostrado, valor exato): a medida que não foi editada não é relida arredondada
        self._exibidos = [(c.text(), float(v)) for c, v in ((self.capacidade, carga.capacidade), (self.diametro, carga.diametro),
                                                            (self.altura, carga.altura))]
        self.natureza = QComboBox()
        self.natureza.addItems(el.NATUREZAS_CARGA)
        self.natureza.setCurrentText(carga.natureza)
        form.addRow("Natureza", self.natureza)
        self.caso = QComboBox()
        form.addRow("Caso", self.caso)
        self.descricao = QLineEdit(carga.descricao)
        form.addRow("Descrição", self.descricao)
        coluna.addLayout(form)
        self.conta = QLabel()
        self.conta.setWordWrap(True)
        pintar(self.conta, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.conta)
        fonte = QLabel(f"Dimensões: {rs.FONTE}. Carga: só a água, γw = 10 kN/m³ (NBR 6120:2019, tabela 1).")
        fonte.setWordWrap(True)
        pintar(fonte, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(fonte)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.modelo.setCurrentIndex(max(self.modelo.findData(carga.modelo), 0) if carga.modelo else
                                    self.modelo.findData(""))
        self._encher_casos(carga.caso_id)
        self.modelo.currentIndexChanged.connect(self._trocou)
        self.natureza.currentTextChanged.connect(lambda *_: self._encher_casos())
        for campo in (self.capacidade, self.diametro, self.altura):
            campo.textChanged.connect(lambda *_: self._conferir())
        self.barra.aplicar.connect(self._aceitar)
        self.barra.cancelar.connect(self.reject)
        self._trocou(preencher=False)

    def _encher_casos(self, manter: str = "") -> None:
        self.caso.clear()
        for c in self._casos or []:
            if c.natureza == self.natureza.currentText():
                self.caso.addItem(rotulo_do_caso(c), c.id)
        if not self._casos:
            self.caso.addItem(self.natureza.currentText(), "")
        self.caso.setCurrentIndex(max(self.caso.findData(manter), 0))

    def _trocou(self, *_a, preencher: bool = True) -> None:
        codigo = self.modelo.currentData()
        for campo in (self.capacidade, self.diametro, self.altura):
            campo.setEnabled(not codigo)
        if codigo and preencher is not False:
            r = rs.POR_CODIGO[codigo]
            self.capacidade.setText(f"{r.capacidade:.0f}")
            self.diametro.setText(formatar_numero(r.diametro_base, 2))
            self.altura.setText(formatar_numero(r.altura, 2))
        self._conferir()

    def carga(self) -> el.CargaReservatorio:
        """O reservatório lido; ValueError com o campo ilegível."""
        c = copy.deepcopy(self._carga)
        codigo = self.modelo.currentData() or ""
        try:
            cap, d, h = (exato if campo.text() == mostrado else ler_numero(campo.text() or "0") for campo, (mostrado, exato) in
                         zip((self.capacidade, self.diametro, self.altura), self._exibidos, strict=True))
        except ValueError:
            raise ValueError("dimensões") from None
        if not (cap > 0 and d > 0 and h >= 0):
            raise ValueError("dimensões")
        if codigo:
            r = rs.POR_CODIGO[codigo]
            cap, d, h = r.capacidade, r.diametro_base, r.altura
        c.modelo, c.capacidade, c.diametro, c.altura = codigo, cap, d, h
        c.natureza, c.caso_id = self.natureza.currentText(), self.caso.currentData() or ""
        c.descricao = self.descricao.text().strip() or (rs.POR_CODIGO[codigo].descricao if codigo else "")
        return c

    def _conferir(self) -> None:
        try:
            c = self.carga()
        except ValueError as erro:
            self.conta.setText("")
            self.barra.botao_aplicar.setEnabled(False)
            self.barra.motivo.setText(f"Valor inválido: {erro}")
            return
        w = c.peso
        p = rs.pressao_na_base(c.capacidade, c.diametro)
        self.conta.setText(f"Peso da água = {formatar_numero(w, 2)} kN "
                           f"({formatar_numero(de_interna(w, 'forca', self.unidade_forca), 3)} {self.unidade_forca}); "
                           f"na base: {formatar_numero(p, 2)} kN/m² "
                           f"({formatar_numero(de_interna(p, 'pressao', self.unidade_pressao), 3)} "
                           f"{self.unidade_pressao})")
        self.barra.botao_aplicar.setEnabled(True)
        self.barra.motivo.setText("")

    def _aceitar(self) -> None:
        try:
            self.carga()
        except ValueError:
            return
        self.accept()
