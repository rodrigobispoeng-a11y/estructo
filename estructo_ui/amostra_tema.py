"""Página de amostra do tema (B.1): todos os componentes básicos com os tokens do Conceito A.

Abrir: `python -m estructo_ui.amostra_tema`. Os valores mostrados são fictícios.
"""
from __future__ import annotations

import sys

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFrame, QGridLayout, QGroupBox, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QScrollArea, QTableWidget, QTableWidgetItem, QToolButton, QTreeView,
    QVBoxLayout, QWidget,
)

from estructo_ui.tema import CORES, icones_disponiveis, tokens
from estructo_ui.tema.qt import aplicar_tema, icone, pintar


def _faixa_aviso(tipo: str, nome_icone: str, texto: str) -> QFrame:
    quadro = QFrame()
    quadro.setProperty("aviso", tipo)
    linha = QHBoxLayout(quadro)
    rotulo_icone = QLabel()
    rotulo_icone.setPixmap(icone(nome_icone).pixmap(16, 16))
    linha.addWidget(rotulo_icone)
    linha.addWidget(QLabel(texto), 1)
    return quadro


class AmostraTema(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("amostraTema")
        self.setWindowTitle("Estructo — amostra do tema")
        conteudo = QWidget()
        coluna = QVBoxLayout(conteudo)

        cores = QGroupBox("Cores")
        grade = QGridLayout(cores)
        for i, (nome, valor) in enumerate(tokens().items()):
            amostra = QLabel()
            amostra.setFixedSize(28, 18)
            amostra.setStyleSheet(f"background:{valor}; border:1px solid {CORES.borda};")
            grade.addWidget(amostra, i // 4, (i % 4) * 2)
            grade.addWidget(QLabel(f"{nome}  {valor}"), i // 4, (i % 4) * 2 + 1)
        coluna.addWidget(cores)

        tipo = QGroupBox("Tipografia")
        caixa_tipo = QVBoxLayout(tipo)
        titulo = QLabel("Título de painel — Propriedades")
        titulo.setStyleSheet("font-size:11pt; font-weight:600;")
        caixa_tipo.addWidget(titulo)
        caixa_tipo.addWidget(QLabel("Texto normal: Viga V12, pavimento Tipo 03"))
        secundario = QLabel("Texto secundário: grupo do ribbon")
        pintar(secundario, lambda: f"color:{CORES.texto_secundario};")
        caixa_tipo.addWidget(secundario)
        coluna.addWidget(tipo)

        botoes = QGroupBox("Botões")
        linha_botoes = QHBoxLayout(botoes)
        principal = QPushButton("Aplicar")
        principal.setProperty("papel", "principal")
        linha_botoes.addWidget(principal)
        linha_botoes.addWidget(QPushButton("Cancelar"))
        desabilitado = QPushButton("Aplicar")
        desabilitado.setProperty("papel", "principal")
        desabilitado.setEnabled(False)
        linha_botoes.addWidget(desabilitado)
        for nome, rotulo in (("pilar", "Pilar"), ("viga", "Viga"), ("laje", "Laje")):
            grande = QToolButton()
            grande.setIcon(icone(nome))
            grande.setIconSize(QSize(32, 32))
            grande.setText(rotulo)
            grande.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            linha_botoes.addWidget(grande)
        marcado = QToolButton()
        marcado.setIcon(icone("selecionar"))
        marcado.setCheckable(True)
        marcado.setChecked(True)
        linha_botoes.addWidget(marcado)
        linha_botoes.addStretch(1)
        coluna.addWidget(botoes)

        campos = QGroupBox("Campos (unidade fora do campo)")
        grade_campos = QGridLayout(campos)
        def linha_campo(r: int, rotulo: str, campo: QWidget, unidade: str = "") -> None:
            grade_campos.addWidget(QLabel(rotulo), r, 0)
            grade_campos.addWidget(campo, r, 1)
            grade_campos.addWidget(QLabel(unidade), r, 2)
        linha_campo(0, "Largura (b)", QLineEdit("20"), "cm")
        somente = QLineEdit("20 × 60 cm")
        somente.setReadOnly(True)
        linha_campo(1, "Seção (calculado)", somente)
        invalido = QLineEdit("-5")
        invalido.setProperty("estado", "invalido")
        linha_campo(2, "Altura (h)", invalido, "cm")
        grade_campos.addWidget(_faixa_aviso("erro", "erro", "Valor inválido: a altura deve ser maior que zero."), 3, 1, 1, 2)
        escolha = QComboBox()
        escolha.addItems(["C25", "C30", "C35"])
        escolha.setCurrentIndex(1)
        linha_campo(4, "Material", escolha)
        linha_campo(5, "Ortogonal", QCheckBox("ativo"))
        coluna.addWidget(campos)

        avisos = QGroupBox("Avisos (ícone + texto, nunca só cor)")
        caixa_avisos = QVBoxLayout(avisos)
        caixa_avisos.addWidget(_faixa_aviso("ambar", "aviso", "Modelo alterado • análise pendente"))
        caixa_avisos.addWidget(_faixa_aviso("ambar", "aviso", "Prévia ilustrativa • não representa processamento executado"))
        caixa_avisos.addWidget(_faixa_aviso("erro", "erro", "Pilar P7 sem apoio na fundação"))
        caixa_avisos.addWidget(_faixa_aviso("info", "info", "Critério herdado do escritório"))
        coluna.addWidget(avisos)

        listas = QGroupBox("Árvore e tabela")
        linha_listas = QHBoxLayout(listas)
        modelo = QStandardItemModel()
        raiz = QStandardItem(icone("edificio"), "Edifício (exemplo)")
        pavs = QStandardItem(icone("pavimentos"), "Pavimentos")
        for nome in ("Cobertura", "Tipo 02", "Tipo 01", "Térreo"):
            pavs.appendRow(QStandardItem(icone("pavimento"), nome))
        raiz.appendRow(QStandardItem(icone("criterios"), "Critérios"))
        raiz.appendRow(QStandardItem(icone("materiais"), "Materiais"))
        raiz.appendRow(pavs)
        modelo.appendRow(raiz)
        arvore = QTreeView()
        arvore.setHeaderHidden(True)
        arvore.setModel(modelo)
        arvore.expandAll()
        arvore.setCurrentIndex(pavs.child(1).index())
        linha_listas.addWidget(arvore)
        tabela = QTableWidget(3, 3)
        tabela.setHorizontalHeaderLabels(["Pavimento", "Cota (m)", "Altura (m)"])
        for r, (n, cota, alt) in enumerate((("Tipo 02", "6,00", "3,00"), ("Tipo 01", "3,00", "3,00"), ("Térreo", "0,00", "3,00"))):
            for k, v in enumerate((n, cota, alt)):
                tabela.setItem(r, k, QTableWidgetItem(v))
        tabela.selectRow(1)
        linha_listas.addWidget(tabela)
        coluna.addWidget(listas)

        from estructo_ui.entrada import (
            VALOR_MISTO, BarraAplicarCancelar, CampoEscolha, CampoNumerico, Coluna, TabelaEditavel,
        )
        comp = QGroupBox("Componentes de entrada (B.5): valores internos em kN e m, tela em tf e cm")
        grade_comp = QGridLayout(comp)
        b = CampoNumerico("dimensao_secao", 0.20, minimo=0.0, minimo_inclusivo=False, casas=1)
        h = CampoNumerico("dimensao_secao", VALOR_MISTO, minimo=0.0, minimo_inclusivo=False, casas=1)
        n = CampoNumerico("forca", 98.0665, minimo=0.0)
        mat = CampoEscolha([("C25", "C25"), ("C30", "C30"), ("C35", "C35")], "C30")
        for r, (rotulo, campo) in enumerate((("Largura (b)", b), ("Altura (h), seleção múltipla", h),
                                             ("Carga (exemplo)", n), ("Material", mat))):
            grade_comp.addWidget(QLabel(rotulo), r, 0)
            grade_comp.addWidget(campo, r, 1)
        n.editor.setText("-1")
        n.editor.textEdited.emit("-1")
        tabela_ed = TabelaEditavel(
            [Coluna("nome", "Pavimento"), Coluna("cota", "Cota", grandeza="comprimento"),
             Coluna("altura", "Altura", grandeza="comprimento", minimo=0.5),
             Coluna("tipo", "Tipo", opcoes=("Tipo", "Térreo", "Cobertura"))],
            [{"nome": "Tipo 01", "cota": 3.0, "altura": 3.0, "tipo": "Tipo"},
             {"nome": "Térreo", "cota": 0.0, "altura": 3.0, "tipo": "Térreo"}])
        tabela_ed.modelo.setData(tabela_ed.modelo.index(0, 2), "0,2")
        tabela_ed.setMinimumHeight(110)
        grade_comp.addWidget(tabela_ed, 4, 0, 1, 2)
        grade_comp.addWidget(BarraAplicarCancelar([b, h, n, mat, tabela_ed]), 5, 0, 1, 2)
        coluna.addWidget(comp)

        grupo_icones = QGroupBox("Ícones")
        grade_icones = QGridLayout(grupo_icones)
        for i, nome in enumerate(icones_disponiveis()):
            rotulo = QLabel()
            rotulo.setPixmap(icone(nome).pixmap(20, 20))
            rotulo.setToolTip(nome)
            grade_icones.addWidget(rotulo, i // 13 * 2, i % 13, alignment=Qt.AlignmentFlag.AlignCenter)
            texto = QLabel(nome)
            pintar(texto, lambda: f"color:{CORES.texto_secundario}; font-size:7pt;")
            grade_icones.addWidget(texto, i // 13 * 2 + 1, i % 13, alignment=Qt.AlignmentFlag.AlignCenter)
        coluna.addWidget(grupo_icones)

        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setWidget(conteudo)
        externo = QVBoxLayout(self)
        externo.setContentsMargins(0, 0, 0, 0)
        externo.addWidget(rolagem)
        self.resize(1000, 1850)


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    aplicar_tema(app)
    janela = AmostraTema()
    janela.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
