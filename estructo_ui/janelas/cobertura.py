"""Janela «Carga de cobertura» (frente de cargas, 22/11/2026, D-464): composição do telhado na lista suspensa (NBR
6120:2019, Tabela 6, peso na projeção horizontal) ou valor digitado, sobrecarga da cobertura e casos de carga. Sem
cálculo aqui: monta a `CargaCobertura`; a janela principal grava pelo comando de domínio."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QDialog, QFormLayout, QLabel, QLineEdit, QVBoxLayout, QWidget

from estructo.cargas.cobertura import FONTE_TELHADOS, TELHADOS, TELHADOS_POR_CODIGO, origem_telhado
from estructo.modelo import elementos as el
from estructo.modelo.casos_carga import casos_do_edificio
from estructo.unidades import de_interna, formatar_numero, ler_numero, para_interna, unidade_de_apresentacao
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.janelas.carga_pontual import rotulo_do_caso
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

NOTA = ("O retângulo é a projeção horizontal da cobertura. Sobre laje, a cobertura se apoia em pontaletes e a carga fica "
        "na laje; fora de laje, vai às vigas e aos pilares mais próximos, por área de influência.")


class JanelaCobertura(QDialog):
    def __init__(self, carga: el.CargaCobertura, edificio=None, perfil: str = "TQS", pai: QWidget | None = None,
                 titulo: str = "Carga de cobertura") -> None:
        super().__init__(pai)
        self.setObjectName("janelaCobertura")
        self.setWindowTitle(titulo)
        self._carga = carga
        self.unidade = unidade_de_apresentacao("pressao", perfil)
        coluna = QVBoxLayout(self)
        form = QFormLayout()
        self.nome = QLineEdit(carga.nome)
        form.addRow("Identificação", self.nome)
        self.composicao = QComboBox()
        self.composicao.setObjectName("composicaoCobertura")
        for t in TELHADOS:
            self.composicao.addItem(f"{t.descricao} ({formatar_numero(t.peso, 2)} kN/m²)", t.codigo)
        self.composicao.addItem("Valor digitado", "")
        self.composicao.setCurrentIndex(max(self.composicao.findData(carga.composicao or ""), 0)
                                        if carga.composicao or carga.permanente or carga.variavel else 0)
        form.addRow("Telhado", self.composicao)
        self.g = QLineEdit(formatar_numero(de_interna(carga.permanente, "pressao", self.unidade), 3))
        self.g.setObjectName("pesoCobertura")
        form.addRow(f"Permanente ({self.unidade})", self.g)
        self.q = QLineEdit(formatar_numero(de_interna(carga.variavel, "pressao", self.unidade), 3))
        self.q.setObjectName("sobrecargaCobertura")
        form.addRow(f"Acidental ({self.unidade})", self.q)
        self._exibidos = (self.g.text(), carga.permanente, self.q.text(), carga.variavel)
        casos = casos_do_edificio(edificio) if edificio is not None else []
        self.caso_g, self.caso_q = QComboBox(), QComboBox()
        for combo, natureza, atual in ((self.caso_g, "Permanente", carga.caso_permanente),
                                       (self.caso_q, "Variável", carga.caso_variavel)):
            for c in casos or [None]:
                if c is None:
                    combo.addItem(natureza, "")
                elif c.natureza == natureza:
                    combo.addItem(rotulo_do_caso(c), c.id)
            combo.setCurrentIndex(max(combo.findData(atual), 0))
        form.addRow("Caso permanente", self.caso_g)
        form.addRow("Caso acidental", self.caso_q)
        self.descricao = QLineEdit(carga.descricao)
        form.addRow("Descrição", self.descricao)
        coluna.addLayout(form)
        self.fonte = QLabel()
        self.fonte.setWordWrap(True)
        pintar(self.fonte, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.fonte)
        nota = QLabel(NOTA)
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.composicao.currentIndexChanged.connect(self._trocou)
        for campo in (self.g, self.q):
            campo.textChanged.connect(lambda *_: self._conferir())
        self.barra.aplicar.connect(self._aceitar)
        self.barra.cancelar.connect(self.reject)
        self._trocou(inicial=True)

    def _trocou(self, *_, inicial: bool = False) -> None:
        codigo = self.composicao.currentData()
        self.g.setReadOnly(bool(codigo))
        if codigo:
            t = TELHADOS_POR_CODIGO[codigo]
            if not (inicial and self._carga.composicao == codigo):
                self.g.setText(formatar_numero(de_interna(t.peso, "pressao", self.unidade), 3))
            self.fonte.setText(f"{FONTE_TELHADOS}: {formatar_numero(t.peso, 2)} kN/m², com a estrutura de suporte.")
        else:
            self.fonte.setText("Valor digitado na projeção horizontal.")
        self._conferir()

    def _valores(self) -> tuple[float, float]:
        mg, vg, mq, vq = self._exibidos
        codigo = self.composicao.currentData()
        try:
            g = (TELHADOS_POR_CODIGO[codigo].peso if codigo else
                 vg if self.g.text() == mg else para_interna(ler_numero(self.g.text() or "0"), "pressao", self.unidade))
        except ValueError:
            raise ValueError("permanente") from None
        try:
            q = vq if self.q.text() == mq else para_interna(ler_numero(self.q.text() or "0"), "pressao", self.unidade)
        except ValueError:
            raise ValueError("acidental") from None
        return g, q

    def carga(self) -> el.CargaCobertura:
        g, q = self._valores()
        codigo = self.composicao.currentData() or ""
        return el.CargaCobertura(self.nome.text().strip() or self._carga.nome, self._carga.id, list(self._carga.pontos),
                                 codigo, g, q, self.caso_g.currentData() or "", self.caso_q.currentData() or "",
                                 self.descricao.text().strip() or (TELHADOS_POR_CODIGO[codigo].descricao
                                                                   if codigo else ""),
                                 origem_telhado(codigo) if codigo else None, self._carga.revisao)

    def _conferir(self) -> None:
        try:
            g, q = self._valores()
        except ValueError as erro:
            self.barra.botao_aplicar.setEnabled(False)
            self.barra.motivo.setText(f"Valor inválido: {erro}")
            return
        ok = g != 0.0 or q != 0.0
        self.barra.botao_aplicar.setEnabled(ok)
        self.barra.motivo.setText("" if ok else "Informe a carga")

    def _aceitar(self) -> None:
        try:
            self.carga()
        except ValueError:
            return
        self.accept()
