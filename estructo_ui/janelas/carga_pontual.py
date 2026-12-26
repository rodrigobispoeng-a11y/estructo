"""Fatia 1 da frente de cargas (22/11/2026): janela «Carga pontual» (D-461, D-462), como a do TQS.

Uma linha por componente (FX, FY, FZ em força; MX, MY em momento, nas unidades do perfil: tf e tf·m no TQS), com a
parcela permanente e a acidental lado a lado, e o caso de carga de cada parcela (D-460). FZ positiva para baixo. Sem
cálculo aqui: a janela monta a `CargaPontual` e a janela principal grava pelo comando de domínio.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QGridLayout, QLabel, QLineEdit, QVBoxLayout, QWidget,
)

from estructo.modelo import elementos as el
from estructo.modelo.casos_carga import CODIGOS_PADRAO, casos_do_edificio
from estructo.unidades import de_interna, formatar_numero, ler_numero, para_interna, unidade_de_apresentacao
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

GRANDEZAS = ("forca", "forca", "forca", "momento", "momento")
DICAS = {"FX": "força na direção +x da planta", "FY": "força na direção +y da planta",
         "FZ": "força vertical, positiva para baixo (gravidade)", "MX": "momento em torno de +x (mão direita)",
         "MY": "momento em torno de +y (mão direita)"}


def rotulo_do_caso(caso) -> str:
    return f"{caso.nome} ({CODIGOS_PADRAO.get(caso.natureza, '')})"


class JanelaCargaPontual(QDialog):
    def __init__(self, carga: el.CargaPontual, edificio=None, perfil: str = "TQS", pai: QWidget | None = None,
                 titulo: str = "Carga pontual") -> None:
        super().__init__(pai)
        self.setObjectName("janelaCargaPontual")
        self.setWindowTitle(titulo)
        self._carga = carga
        self.unidades = [unidade_de_apresentacao(g, perfil) for g in GRANDEZAS]
        coluna = QVBoxLayout(self)
        topo = QGridLayout()
        topo.addWidget(QLabel("Identificação"), 0, 0)
        self.nome = QLineEdit(carga.nome)
        self.nome.setObjectName("nomeCargaPontual")
        topo.addWidget(self.nome, 0, 1, 1, 3)
        topo.addWidget(QLabel("Descrição"), 1, 0)
        self.descricao = QLineEdit(carga.descricao)
        topo.addWidget(self.descricao, 1, 1, 1, 3)
        coluna.addLayout(topo)
        grade = QGridLayout()
        grade.addWidget(QLabel(""), 0, 0)
        for k, texto in enumerate(("Permanente", "Acidental", "")):
            cab = QLabel(texto)
            cab.setAlignment(Qt.AlignmentFlag.AlignCenter)
            grade.addWidget(cab, 0, k + 1)
        self.campos: list[tuple[QLineEdit, QLineEdit]] = []
        self._exibidos: list[tuple[str, float, str, float]] = []
        for i, nome in enumerate(el.COMPONENTES_PONTUAL):
            rotulo = QLabel(nome)
            rotulo.setToolTip(DICAS[nome])
            grade.addWidget(rotulo, i + 1, 0)
            par = []
            for j, valores in enumerate((carga.permanente, carga.variavel)):
                v = float(valores[i]) if i < len(valores) else 0.0
                campo = QLineEdit(formatar_numero(de_interna(v, GRANDEZAS[i], self.unidades[i]), 3))
                campo.setObjectName(f"campo{nome}{'G' if j == 0 else 'Q'}")
                campo.setAlignment(Qt.AlignmentFlag.AlignRight)
                campo.setToolTip(DICAS[nome])
                campo.textChanged.connect(lambda *_: self._conferir())
                grade.addWidget(campo, i + 1, j + 1)
                par.append(campo)
            grade.addWidget(QLabel(self.unidades[i]), i + 1, 3)
            self.campos.append((par[0], par[1]))
            self._exibidos.append((par[0].text(), float(carga.permanente[i]), par[1].text(), float(carga.variavel[i])))
        grade.addWidget(QLabel("Caso"), len(el.COMPONENTES_PONTUAL) + 1, 0)
        casos = casos_do_edificio(edificio) if edificio is not None else []
        self.caso_g, self.caso_q = QComboBox(), QComboBox()
        for combo, natureza, atual, col in ((self.caso_g, "Permanente", carga.caso_permanente, 1),
                                            (self.caso_q, "Variável", carga.caso_variavel, 2)):
            for c in casos or [None]:
                if c is None:
                    combo.addItem(natureza, "")
                elif c.natureza == natureza:
                    combo.addItem(rotulo_do_caso(c), c.id)
            k = combo.findData(atual)
            combo.setCurrentIndex(max(k, 0))
            grade.addWidget(combo, len(el.COMPONENTES_PONTUAL) + 1, col)
        coluna.addLayout(grade)
        nota = QLabel("FZ positiva para baixo. A carga vai ao pilar, à viga ou à laje sob o ponto, nesta ordem.")
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self._aceitar)
        self.barra.cancelar.connect(self.reject)
        self._conferir()

    def _parcelas(self) -> tuple[list[float], list[float]]:
        g, q = [], []
        for i, (cg_, cq) in enumerate(self.campos):
            mg, vg, mq, vq = self._exibidos[i]
            try:
                g.append(vg if cg_.text() == mg else para_interna(ler_numero(cg_.text() or "0"), GRANDEZAS[i],
                                                                  self.unidades[i]))
                q.append(vq if cq.text() == mq else para_interna(ler_numero(cq.text() or "0"), GRANDEZAS[i],
                                                                 self.unidades[i]))
            except ValueError:
                raise ValueError(el.COMPONENTES_PONTUAL[i]) from None
        return g, q

    def carga(self) -> el.CargaPontual:
        """A carga com os valores na unidade interna (kN, kN·m); ValueError com a componente ilegível."""
        g, q = self._parcelas()
        c = el.CargaPontual(self.nome.text().strip() or self._carga.nome, self._carga.id, list(self._carga.pontos),
                            g, q, self.caso_g.currentData() or "", self.caso_q.currentData() or "",
                            self.descricao.text().strip(), self._carga.origem, self._carga.revisao)
        return c

    def _conferir(self) -> None:
        try:
            g, q = self._parcelas()
        except ValueError as erro:
            self.barra.botao_aplicar.setEnabled(False)
            self.barra.motivo.setText(f"Valor inválido em {erro}")
            return
        self.barra.botao_aplicar.setEnabled(any(v != 0.0 for v in (*g, *q)))
        self.barra.motivo.setText("" if any(v != 0.0 for v in (*g, *q)) else "Digite ao menos uma componente")

    def _aceitar(self) -> None:
        try:
            self.carga()
        except ValueError:
            return
        self.accept()
