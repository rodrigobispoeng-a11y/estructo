"""P.14: catálogo de enchimentos das lajes nervuradas e treliçadas (pedido do Eng. Rodrigo de 13/11/2026 16h27).

Lista os tamanhos do catálogo do TQS da instalação (FABNER.DAT e ENCHTRE.DAT, pela pasta dos critérios) e os itens
próprios do usuário; o usuário escolhe o tipo de laje, o tamanho, a capa e o ângulo e sai por "Distribuir nas lajes"
ou "Inserir cubeta". A conta e os comandos ficam em `estructo/modelo/enchimentos.py`; aqui só a tela."""
from __future__ import annotations

import math

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout,
                               QHeaderView, QLabel, QLineEdit, QPushButton, QTableWidget, QTableWidgetItem,
                               QVBoxLayout)

from estructo.modelo import enchimentos as en
from estructo.unidades import KN_POR_TF
from estructo_ui.entrada import CampoNumerico
from estructo_ui.janelas.esquema_enchimento import QuadroEnchimento

COLUNAS = ("Fabricante", "Nome", "Vazio em x (cm)", "Vazio em y (cm)", "Altura (cm)", "Intereixo x × y (cm)",
           "Capa (cm)", "Peso (kgf/m³)", "Origem")
TODOS = "Todos os fabricantes"
# D-2541: as vigotas correm numa direção e a calha das pontas do bloco forma a nervura da outra
BIDIRECIONAL = ("Bloco bidirecional: as vigotas são lançadas numa direção; na outra, a calha das pontas do bloco forma "
                "uma nervura de {b} cm a cada {passo} cm, que entra na grelha e no peso próprio.")
SEM_CALHA = ("Bloco bidirecional sem calha no catálogo: as vigotas são lançadas numa direção; as nervuras da outra entram "
             "pelo critério da nervura transversal, não pelo bloco.")


def _cm(v: float) -> str:
    return f"{v * 100:.4g}".replace(".", ",")


class JanelaItemProprio(QDialog):
    """Novo tamanho do usuário: medidas do vazio em planta embaixo e em cima, passos (intereixos) e altura."""

    def __init__(self, tipo_laje: str, pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaItemEnchimento")
        self.setWindowTitle("Novo enchimento")
        self.tipo_laje = tipo_laje
        forma = QFormLayout(self)
        self.nome, self.fabricante = QLineEdit(), QLineEdit()
        forma.addRow("Nome", self.nome)
        forma.addRow("Fabricante", self.fabricante)
        trelicada = tipo_laje == "Treliçada"
        self.campos = {}
        for chave, rotulo in (("altura", "Altura do enchimento"),
                              ("x_inferior", "Comprimento do bloco (ao longo das vigotas)" if trelicada
                               else "Em x, embaixo"),
                              ("x_superior", "" if trelicada else "Em x, em cima"),
                              ("y_inferior", "Largura embaixo" if trelicada else "Em y, embaixo"),
                              ("y_superior", "Largura em cima" if trelicada else "Em y, em cima"),
                              ("passo_x", "" if trelicada else "Intereixo em x"),
                              ("passo_y", "Intereixo das vigotas" if trelicada else "Intereixo em y")):
            if not rotulo:
                continue
            self.campos[chave] = CampoNumerico("dimensao_secao", None, minimo=0.0)
            forma.addRow(rotulo, self.campos[chave])
        self.aviso = QLabel("")
        self.aviso.setWordWrap(True)
        forma.addRow(self.aviso)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(self._aceitar)
        botoes.rejected.connect(self.reject)
        forma.addRow(botoes)
        self.item: en.ItemEnchimento | None = None

    def _aceitar(self) -> None:
        v = {k: (c.valor() or 0.0) for k, c in self.campos.items()}
        if self.tipo_laje == "Treliçada":
            v["x_superior"], v["passo_x"] = v["x_inferior"], 0.0
        try:
            self.item = en.item_proprio(self.nome.text().strip() or "Sem nome", self.fabricante.text().strip(),
                                        self.tipo_laje, **v)
        except ValueError as erro:
            self.aviso.setText(f"Medidas inválidas: {erro}")
            return
        self.accept()


class JanelaEnchimentos(QDialog):
    """Escolha do enchimento. `acao` sai "distribuir" ou "inserir"; `escolha()` dá (item, capa, ângulo em graus)."""

    def __init__(self, itens_tqs, itens_usuario, avisos=(), capas=None, atual=None, pai=None,
                 altura_vigota: float = 0.03) -> None:
        super().__init__(pai)
        self.setObjectName("janelaEnchimentos")
        self.setWindowTitle("Catálogo de enchimentos")
        self.resize(1400, 700)
        self.itens_tqs = list(itens_tqs)
        self.itens_usuario = list(itens_usuario)
        self.capas = dict(capas or {"Nervurada": 0.05, "Treliçada": 0.04})
        self.acao = ""
        caixa = QVBoxLayout(self)
        topo = QHBoxLayout()
        topo.addWidget(QLabel("Tipo de laje"))
        self.tipo = QComboBox()
        self.tipo.setObjectName("tipoLajeEnchimento")
        self.tipo.addItems(en.TIPOS_LAJE_ENCHIMENTO)
        topo.addWidget(self.tipo)
        topo.addWidget(QLabel("Fabricante"))
        self.fabricante = QComboBox()                    # CT.1: 588 tamanhos; o fabricante encurta a lista
        self.fabricante.setObjectName("fabricanteEnchimento")
        topo.addWidget(self.fabricante)
        topo.addStretch(1)
        caixa.addLayout(topo)
        self.tabela = QTableWidget(0, len(COLUNAS))
        self.tabela.setObjectName("tabelaEnchimentos")
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabela.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tabela.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tabela.horizontalHeader().setStretchLastSection(True)
        lista = QHBoxLayout()
        lista.addWidget(self.tabela, 1)
        self.quadro = QuadroEnchimento(altura_vigota)     # CT.2: o bloco escolhido em 3D e a seção da laje, cotados
        lista.addWidget(self.quadro)
        caixa.addLayout(lista, 1)
        proprios = QHBoxLayout()
        self.botao_novo = QPushButton("Novo tamanho…")
        self.botao_apagar = QPushButton("Apagar tamanho próprio")
        proprios.addWidget(self.botao_novo)
        proprios.addWidget(self.botao_apagar)
        proprios.addStretch(1)
        caixa.addLayout(proprios)
        dados = QFormLayout()
        self.capa = CampoNumerico("dimensao_secao", None, minimo=0.0, minimo_inclusivo=False)
        self.angulo = CampoNumerico("angulo", 0.0)
        dados.addRow("Capa (mesa)", self.capa)
        dados.addRow("Ângulo das nervuras (x da fôrma)", self.angulo)
        self.fracionamento = QComboBox()                 # D-320: depende do fabricante (meia cubeta, recorte de EPS)
        self.fracionamento.setObjectName("fracionamentoEnchimento")
        self.fracionamento.addItems(en.FRACIONAMENTOS)
        dados.addRow("Peças menores nas bordas", self.fracionamento)
        caixa.addLayout(dados)
        self._avisos = "; ".join(avisos)
        self.aviso = QLabel(self._avisos)
        self.aviso.setObjectName("avisoEnchimentos")
        self.aviso.setWordWrap(True)
        caixa.addWidget(self.aviso)
        botoes = QDialogButtonBox()
        self.botao_distribuir = botoes.addButton("Distribuir nas lajes", QDialogButtonBox.ButtonRole.AcceptRole)
        self.botao_inserir = botoes.addButton("Inserir cubeta", QDialogButtonBox.ButtonRole.AcceptRole)
        botoes.addButton(QDialogButtonBox.StandardButton.Cancel)
        botoes.rejected.connect(self.reject)
        self.botao_distribuir.clicked.connect(lambda: self._sair("distribuir"))
        self.botao_inserir.clicked.connect(lambda: self._sair("inserir"))
        caixa.addWidget(botoes)
        self.capa.valorAlterado.connect(lambda _v: self._mostrar_quadro())
        self.tipo.currentTextChanged.connect(self._trocou_tipo)
        self.fabricante.currentTextChanged.connect(self._preencher)
        self.tabela.itemSelectionChanged.connect(self._ao_escolher)
        self.botao_novo.clicked.connect(self.novo_item)
        self.botao_apagar.clicked.connect(self.apagar_item)
        if atual is not None:
            item, capa, angulo = atual
            self.tipo.setCurrentText(item.tipo_laje)
            self._trocou_tipo()
            self.escolher(item.chave)
            self.capa.definir_valor(capa)
            self.angulo.definir_valor(math.radians(angulo))
            self.fracionamento.setCurrentText(item.fracionamento)
            self._mostrar_quadro()                        # com a capa guardada
        else:
            self._trocou_tipo()

    # --- lista ---------------------------------------------------------------------------------------------------
    def _do_tipo(self) -> list[en.ItemEnchimento]:
        t = self.tipo.currentText()
        return [i for i in (*self.itens_usuario, *self.itens_tqs) if i.tipo_laje == t]

    def visiveis(self) -> list[en.ItemEnchimento]:
        f = self.fabricante.currentText()
        return [i for i in self._do_tipo() if f in ("", TODOS) or i.fabricante == f]

    def _trocou_tipo(self) -> None:
        """Os fabricantes do tipo de laje, na ordem do catálogo; a lista volta com todos."""
        self.fabricante.blockSignals(True)
        self.fabricante.clear()
        self.fabricante.addItems([TODOS, *dict.fromkeys(i.fabricante for i in self._do_tipo() if i.fabricante)])
        self.fabricante.blockSignals(False)
        self._preencher()

    def _preencher(self) -> None:
        itens = self.visiveis()
        self.tabela.setRowCount(len(itens))
        for r, item in enumerate(itens):
            ex, ey, h = item.medidas
            px, py = en.passo(item.forma)
            for c, texto in enumerate((item.fabricante, item.nome, _cm(ex), _cm(ey), _cm(h), f"{_cm(px)} × {_cm(py)}",
                                       _cm(item.capa) if item.capa > 0 else "",
                                       f"{item.peso_enchimento / KN_POR_TF * 1000:.4g}".replace(".", ",")
                                       if item.peso_enchimento > 0 else "", item.origem)):
                celula = QTableWidgetItem(texto)
                celula.setData(Qt.ItemDataRole.UserRole, item.chave)
                if 2 <= c <= 7:
                    celula.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.tabela.setItem(r, c, celula)
        if itens:
            self.tabela.selectRow(0)
        self._ao_escolher()

    def escolher(self, chave: str) -> bool:
        for r in range(self.tabela.rowCount()):
            if self.tabela.item(r, 0).data(Qt.ItemDataRole.UserRole) == chave:
                self.tabela.selectRow(r)
                return True
        return False

    def item_escolhido(self) -> en.ItemEnchimento | None:
        linhas = self.tabela.selectionModel().selectedRows()
        if not linhas:
            return None
        chave = self.tabela.item(linhas[0].row(), 0).data(Qt.ItemDataRole.UserRole)
        return next((i for i in self.visiveis() if i.chave == chave), None)

    def _ao_escolher(self) -> None:
        item = self.item_escolhido()
        self.botao_apagar.setEnabled(item is not None and item.origem == "usuário")
        erros = en.validar_item(item) if item is not None else []    # CT.1: o do catálogo com medidas incoerentes
        for b in (self.botao_distribuir, self.botao_inserir):
            b.setEnabled(item is not None and not erros)
        if erros:
            texto = "Só consulta: " + "; ".join(erros)
        elif item is not None and item.tipo_laje == "Treliçada" and item.forma.calha > 0:
            f = item.forma
            texto = BIDIRECIONAL.format(b=_cm(2 * f.calha), passo=_cm(f.comprimento + 2 * f.calha))
        elif item is not None and item.tipo_laje == "Treliçada" and "bidirecional" in item.fabricante.casefold():
            texto = SEM_CALHA
        else:
            texto = self._avisos
        self.aviso.setText(texto)
        if item is not None:
            self.capa.definir_valor(item.capa if item.capa > 0 else self.capas.get(item.tipo_laje, 0.05))
            self.fracionamento.setCurrentText(item.fracionamento)
        self._mostrar_quadro()

    def _mostrar_quadro(self) -> None:
        self.quadro.mostrar(self.item_escolhido(), self.capa.valor() or 0.0)

    # --- itens próprios ------------------------------------------------------------------------------------------
    def novo_item(self, item: en.ItemEnchimento | None = None) -> en.ItemEnchimento | None:
        if item is None:
            janela = JanelaItemProprio(self.tipo.currentText(), self)
            if janela.exec() != QDialog.DialogCode.Accepted:
                return None
            item = janela.item
        self.itens_usuario = [i for i in self.itens_usuario if i.chave != item.chave] + [item]
        self.tipo.setCurrentText(item.tipo_laje)
        self._trocou_tipo()
        self.escolher(item.chave)
        return item

    def apagar_item(self) -> None:
        item = self.item_escolhido()
        if item is None or item.origem != "usuário":
            return
        self.itens_usuario = [i for i in self.itens_usuario if i.chave != item.chave]
        self._trocou_tipo()

    # --- saída ---------------------------------------------------------------------------------------------------
    def escolha(self) -> tuple[en.ItemEnchimento, float, float] | None:
        item = self.item_escolhido()
        capa = self.capa.valor()
        if item is None or not capa:
            return None
        from dataclasses import replace
        item = replace(item, fracionamento=self.fracionamento.currentText())
        return item, float(capa), math.degrees(self.angulo.valor() or 0.0)

    def _sair(self, acao: str) -> None:
        if self.escolha() is None:
            self.aviso.setText("Escolha um tamanho e informe a capa.")
            return
        self.acao = acao
        self.accept()
