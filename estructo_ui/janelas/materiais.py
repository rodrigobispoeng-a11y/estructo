"""Materiais (ENT-04), item C.4.

Tabela de materiais do projeto e, ao lado, os valores efetivos do material selecionado com a
origem de cada um (item da norma ou "usuário"). Módulo em branco = calculado pela norma.
"""
from __future__ import annotations

import copy

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QUndoCommand
from PySide6.QtWidgets import (
    QDialog, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QPushButton, QSplitter, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from estructo.modelo import AGREGADOS, ERRO, TIPOS_MATERIAL, Material, Projeto, validar
from estructo.normas import materiais_6118 as n
from estructo.unidades import de_interna, formatar_numero, unidade_de_apresentacao
from estructo_ui.entrada import BarraAplicarCancelar, Coluna, TabelaEditavel
from estructo_ui.tema import CORES

COLUNAS_MATERIAIS = [
    Coluna("nome", "Nome", obrigatorio=True),
    Coluna("tipo", "Tipo", opcoes=TIPOS_MATERIAL),
    Coluna("resistencia", "fck/fyk", grandeza="resistencia", casas=1, minimo=0.001, obrigatorio=True),
    Coluna("agregado", "Agregado", opcoes=AGREGADOS),
    Coluna("modulo", "E (vazio=norma)", grandeza="resistencia", casas=0, minimo=1.0),
    Coluna("peso_especifico", "γ", grandeza="peso_especifico", casas=3, minimo=0.001, obrigatorio=True),
]


def concreto(fck: float) -> Material:
    return Material(f"C{fck:g}", "concreto", float(fck), None, n.PESO_ESPECIFICO_CONCRETO_ARMADO,
                    origens={"peso_especifico": "NBR 6118:2014 8.2.2 (concreto armado)"})


def aco(categoria: str) -> Material:
    return Material(categoria, "aço passivo", n.CATEGORIAS_ACO[categoria], None, n.PESO_ESPECIFICO_ACO,
                    agregado="", origens={"resistencia": f"{categoria} (NBR 7480)",
                                          "peso_especifico": "NBR 6118:2014 8.3.3"})


BIBLIOTECA_PADRAO = (concreto(25), concreto(30), concreto(35), concreto(40), aco("CA-50"), aco("CA-60"))


def valores_efetivos(material: Material, norma: str) -> list[n.ValorNormativo]:
    """Valores usados no cálculo, com origem. Vazio se o material ainda é inválido."""
    if not isinstance(material.resistencia, float) or material.resistencia <= 0:
        return []
    if material.tipo == "concreto":
        if material.agregado not in n.ALFA_E or not 20.0 <= material.resistencia <= 90.0 \
                or n.fck_em_faixa_indefinida(material.resistencia):
            return []
        valores = n.propriedades_concreto(material.resistencia, material.agregado, norma, material.modulo)
    elif material.tipo == "aço passivo":
        valores = n.propriedades_aco_passivo(material.resistencia, norma, material.modulo)
    else:
        valores = [n.ValorNormativo("fptk", material.resistencia, "MPa", "usuário")]
        if material.modulo is not None:
            valores.append(n.ValorNormativo("Ep", material.modulo, "MPa", "usuário"))
    origem_peso = material.origens.get("peso_especifico", "usuário")
    return valores + [n.ValorNormativo("γ", material.peso_especifico, "kN/m³", origem_peso)]


class SubstituirMateriais(QUndoCommand):
    def __init__(self, projeto: Projeto, novos: list[Material]) -> None:
        super().__init__("Alterar materiais")
        self.projeto = projeto
        self.antes, self.depois = copy.deepcopy(projeto.materiais), copy.deepcopy(novos)

    def redo(self) -> None:
        self.projeto.materiais = copy.deepcopy(self.depois)
        self.projeto.registrar_alteracao()

    def undo(self) -> None:
        self.projeto.materiais = copy.deepcopy(self.antes)
        self.projeto.registrar_alteracao()


class EditorMateriais(QWidget):
    """Conteúdo editável dos materiais do projeto (C.4), usado na janela própria e na aba
    "Materiais" da janela Dados do edifício (C.9.2). Não grava no projeto: quem o usa monta o
    comando `SubstituirMateriais` com `materiais()`."""

    estadoAlterado = Signal()

    def __init__(self, projeto: Projeto, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("editorMateriais")
        self.projeto = projeto
        self.norma = projeto.norma      # a aba do edifício troca quando a norma escolhida muda
        self._originais = {m.id: m for m in projeto.materiais}
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(0, 0, 0, 0)

        self.tabela = TabelaEditavel(COLUNAS_MATERIAIS, [self._linha(m) for m in projeto.materiais])
        self.tabela.setObjectName("tabelaMateriais")
        self.efetivos = QTableWidget(0, 4)
        self.efetivos.setObjectName("valoresEfetivos")
        self.efetivos.setHorizontalHeaderLabels(["Grandeza", "Valor", "Unidade", "Origem"])
        self.efetivos.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.efetivos.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.efetivos.verticalHeader().hide()
        lado = QGroupBox("Valores efetivos do material selecionado")
        caixa_lado = QVBoxLayout(lado)
        caixa_lado.addWidget(self.efetivos)
        divisor = QSplitter()
        divisor.addWidget(self.tabela)
        divisor.addWidget(lado)
        divisor.setSizes([640, 540])
        self.divisor = divisor
        coluna.addWidget(divisor, 1)

        botoes = QHBoxLayout()
        self.botao_concreto = QPushButton("Adicionar concreto")
        self.botao_aco = QPushButton("Adicionar aço CA-50")
        self.botao_remover = QPushButton("Remover")
        self.botao_padrao = QPushButton("Incluir biblioteca padrão")
        self.botao_padrao.setToolTip("C25, C30, C35, C40, CA-50 e CA-60 (só os que faltam)")
        for b in (self.botao_concreto, self.botao_aco, self.botao_remover, self.botao_padrao):
            botoes.addWidget(b)
        botoes.addStretch(1)
        coluna.addLayout(botoes)
        self.pendencias = QLabel()
        self.pendencias.setWordWrap(True)
        self.pendencias.setStyleSheet(f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.pendencias)

        self.botao_concreto.clicked.connect(lambda: self._adicionar(concreto(30)))
        self.botao_aco.clicked.connect(lambda: self._adicionar(aco("CA-50")))
        self.botao_remover.clicked.connect(self._remover)
        self.botao_padrao.clicked.connect(self.incluir_biblioteca_padrao)
        self.tabela.dadosAlterados.connect(self._atualizar)
        self.tabela.selectionModel().currentRowChanged.connect(lambda *_: self._mostrar_efetivos())
        if projeto.materiais:
            self.tabela.selectRow(0)
        self._atualizar()

    # --- conversão ---------------------------------------------------------------------
    @staticmethod
    def _linha(m: Material) -> dict:
        return {"nome": m.nome, "tipo": m.tipo, "resistencia": m.resistencia, "agregado": m.agregado,
                "modulo": m.modulo, "peso_especifico": m.peso_especifico, "id": m.id}

    def materiais(self) -> list[Material]:
        resultado = []
        for linha in self.tabela.modelo.linhas:
            def num(chave):
                v = linha.get(chave)
                return v if isinstance(v, float) else float("nan")
            # material novo: a base é o que _adicionar criou (revisão C.4, item 1)
            original = self._originais.get(linha.get("id")) or linha.get("_base")
            origens = dict(original.origens) if original else dict(linha.get("_origens", {}))
            m = Material(str(linha.get("nome") or ""), str(linha.get("tipo") or "concreto"), num("resistencia"),
                         linha.get("modulo") if isinstance(linha.get("modulo"), float) else None,
                         num("peso_especifico"), str(linha.get("agregado") or ""), origens)
            if original:
                # valor mudado à mão deixa de ter a origem normativa
                for campo in ("resistencia", "peso_especifico"):
                    if getattr(original, campo) != getattr(m, campo):
                        m.origens[campo] = "usuário"
            if linha.get("id"):
                m.id = linha["id"]
            resultado.append(m)
        return resultado

    # --- ações -------------------------------------------------------------------------
    def _adicionar(self, material: Material) -> None:
        nomes = {str(l.get("nome")) for l in self.tabela.modelo.linhas}
        base, k = material.nome, 2
        while material.nome in nomes:
            material.nome = f"{base} ({k})"
            k += 1
        linha = self._linha(material)
        linha["_origens"] = material.origens
        linha["_base"] = copy.deepcopy(material)
        self.tabela.modelo.adicionar_linha(linha)
        self.tabela.selectRow(self.tabela.modelo.rowCount() - 1)

    def incluir_biblioteca_padrao(self) -> None:
        nomes = {str(l.get("nome")) for l in self.tabela.modelo.linhas}
        for material in BIBLIOTECA_PADRAO:
            if material.nome not in nomes:
                self._adicionar(copy.deepcopy(material))

    def _remover(self) -> None:
        linha = self.tabela.currentIndex().row()
        if linha >= 0:
            self.tabela.modelo.remover_linha(linha)

    # --- estado ------------------------------------------------------------------------
    def erros(self) -> list[str]:
        teste = Projeto(materiais=self.materiais())
        return [p.mensagem for p in validar(teste) if p.severidade == ERRO and p.caminho.startswith("materiais")]

    def alterado(self) -> bool:
        return self.tabela.alterado()

    def valido(self) -> bool:
        return self.tabela.valido() and not self.erros()

    def definir_norma(self, norma: str) -> None:
        """Valores efetivos segundo a norma escolhida (ainda não gravada) na janela do edifício."""
        self.norma = norma
        self._mostrar_efetivos()

    def _atualizar(self) -> None:
        erros = self.erros()
        self.pendencias.setText(("Pendências: " + " • ".join(erros)) if erros else "Sem pendências nos materiais.")
        self._mostrar_efetivos()
        self.estadoAlterado.emit()

    def _mostrar_efetivos(self) -> None:
        linha = self.tabela.currentIndex().row()
        materiais = self.materiais()
        self.efetivos.setRowCount(0)
        if not 0 <= linha < len(materiais):
            return
        valores = valores_efetivos(materiais[linha], self.norma)
        self.efetivos.setRowCount(len(valores))
        for r, v in enumerate(valores):
            valor, unidade = v.valor, v.unidade
            if unidade == "kN/m³":   # mesma unidade de apresentação da tabela
                unidade = unidade_de_apresentacao("peso_especifico", self.projeto.perfil_unidades)
                valor = de_interna(v.valor, "peso_especifico", unidade)
            casas = 3 if unidade in ("", "kN/m³", "tf/m³") or valor < 10 else 1
            itens = (v.nome, formatar_numero(valor, casas), unidade, v.origem)
            for k, texto in enumerate(itens):
                item = QTableWidgetItem(texto)
                if k == 1:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if k == 3:
                    item.setToolTip(texto)
                self.efetivos.setItem(r, k, item)
        self.efetivos.resizeColumnsToContents()


class JanelaMateriais(QDialog):
    """Janela própria (C.4): o editor mais a barra OK/Cancelar."""

    _EXPOSTOS = ("tabela", "efetivos", "botao_concreto", "botao_aco", "botao_remover", "botao_padrao",
                 "pendencias", "materiais", "incluir_biblioteca_padrao")

    def __init__(self, projeto: Projeto, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaMateriais")
        self.setWindowTitle("Materiais")
        self.projeto = projeto
        self.resize(1180, 560)
        coluna = QVBoxLayout(self)
        self.editor = EditorMateriais(projeto)
        for nome in self._EXPOSTOS:
            setattr(self, nome, getattr(self.editor, nome))
        coluna.addWidget(self.editor, 1)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.editor.estadoAlterado.connect(self._atualizar_barra)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self._atualizar_barra()

    def _atualizar_barra(self) -> None:
        valido, alterado = self.editor.valido(), self.editor.alterado()
        self.barra.botao_aplicar.setEnabled(valido and alterado)
        if not self.tabela.valido():
            self.barra.motivo.setText("Corrija o(s) campo(s) inválido(s)")
        else:
            self.barra.motivo.setText("" if alterado else "Nada alterado")
