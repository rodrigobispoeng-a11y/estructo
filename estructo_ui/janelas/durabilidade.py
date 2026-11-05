"""Durabilidade e incêndio (ENT-09, ENT-10), item C.6.

Regiões com classe de agressividade (CAA); cobrimento nominal vem da norma com o item; o
usuário pode substituir por elemento com justificativa. TRRF informado com a origem; a
verificação em incêndio ainda não existe, e a janela diz isso.
"""
from __future__ import annotations

import copy

from PySide6.QtCore import Signal
from PySide6.QtGui import QUndoCommand
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QVBoxLayout, QWidget,
)

from estructo.modelo import ERRO, Incendio, Projeto, RegiaoDurabilidade, validar
from estructo.normas import durabilidade_6118 as d
from estructo.unidades import formatar_numero
from estructo_ui.entrada import BarraAplicarCancelar, CampoNumerico, Coluna, TabelaEditavel
from estructo_ui.janela_principal_util import faixa_aviso
from estructo_ui.tema import CORES

COLUNAS_REGIOES = [
    Coluna("nome", "Região", obrigatorio=True),
    Coluna("caa", "CAA", opcoes=d.CLASSES_AGRESSIVIDADE),
    Coluna("controle", "Controle rigoroso (Δc = 5 mm)", opcoes=("não", "sim")),
    Coluna("justificativa", "Justificativa (se alterar cobrimento)"),
]


class SubstituirDurabilidade(QUndoCommand):
    def __init__(self, projeto: Projeto, regioes: list[RegiaoDurabilidade], incendio: Incendio) -> None:
        super().__init__("Alterar durabilidade e incêndio")
        self.projeto = projeto
        self.antes = (copy.deepcopy(projeto.regioes), copy.deepcopy(projeto.incendio))
        self.depois = (copy.deepcopy(regioes), copy.deepcopy(incendio))

    def _aplicar(self, par) -> None:
        self.projeto.regioes, self.projeto.incendio = copy.deepcopy(par[0]), copy.deepcopy(par[1])
        self.projeto.registrar_alteracao()

    def redo(self) -> None:
        self._aplicar(self.depois)

    def undo(self) -> None:
        self._aplicar(self.antes)


class EditorDurabilidade(QWidget):
    """Conteúdo editável de durabilidade e incêndio (C.6), usado na janela própria e na aba
    "Durabilidade e incêndio" da janela Dados do edifício (C.9.2). Não grava no projeto: quem
    o usa monta o comando `SubstituirDurabilidade` com `regioes()` e `incendio()`."""

    estadoAlterado = Signal()

    def __init__(self, projeto: Projeto, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("editorDurabilidade")
        self.projeto = projeto
        self.norma = projeto.norma      # a aba do edifício troca quando a norma escolhida muda
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(0, 0, 0, 0)

        grupo_r = QGroupBox("Regiões e classe de agressividade ambiental (NBR 6118 tabela 6.1)")
        caixa_r = QVBoxLayout(grupo_r)
        self.tabela = TabelaEditavel(COLUNAS_REGIOES, [self._linha(r) for r in projeto.regioes])
        self.tabela.setObjectName("tabelaRegioes")
        caixa_r.addWidget(self.tabela)
        botoes = QHBoxLayout()
        self.botao_adicionar = QPushButton("Adicionar região")
        self.botao_remover = QPushButton("Remover região")
        botoes.addWidget(self.botao_adicionar)
        botoes.addWidget(self.botao_remover)
        botoes.addStretch(1)
        self.legenda_caa = QLabel(" • ".join(f"{k}: {v}" for k, v in d.DESCRICAO_CAA.items()))
        self.legenda_caa.setWordWrap(True)
        self.legenda_caa.setStyleSheet(f"color:{CORES.texto_secundario};")
        caixa_r.addLayout(botoes)
        caixa_r.addWidget(self.legenda_caa)
        coluna.addWidget(grupo_r)

        self.grupo_cob = QGroupBox("Cobrimento nominal da região selecionada (NBR 6118 tabela 7.2)")
        grade = QGridLayout(self.grupo_cob)
        for k, titulo in enumerate(("Elemento", "Concreto armado", "Concreto protendido", "Substituir por (opcional)",
                                    "Origem")):
            grade.addWidget(QLabel(f"<b>{titulo}</b>"), 0, k)
        # A tabela 7.2 tem valores diferentes para armado e protendido; as duas colunas aparecem
        # sempre, para a tela nunca mostrar o cobrimento do armado num elemento protendido.
        self.rotulos_norma: dict[str, QLabel] = {}        # concreto armado
        self.rotulos_protendido: dict[str, QLabel] = {}   # concreto protendido
        self.campos_usuario: dict[str, CampoNumerico] = {}
        self.rotulos_origem: dict[str, QLabel] = {}
        for r, elemento in enumerate(d.ELEMENTOS, start=1):
            grade.addWidget(QLabel(elemento.capitalize()), r, 0)
            self.rotulos_norma[elemento] = QLabel("—")
            self.rotulos_norma[elemento].setObjectName(f"cobrimento_armado_{elemento}")
            grade.addWidget(self.rotulos_norma[elemento], r, 1)
            self.rotulos_protendido[elemento] = QLabel("—")
            self.rotulos_protendido[elemento].setObjectName(f"cobrimento_protendido_{elemento}")
            grade.addWidget(self.rotulos_protendido[elemento], r, 2)
            campo = CampoNumerico("comprimento_armadura", None, minimo=0.0, minimo_inclusivo=False, casas=0,
                                  obrigatorio=False)
            campo.setObjectName(f"cobrimento_{elemento}")
            self.campos_usuario[elemento] = campo
            grade.addWidget(campo, r, 3)
            origem = QLabel()
            origem.setWordWrap(True)
            origem.setStyleSheet(f"color:{CORES.texto_secundario};")
            self.rotulos_origem[elemento] = origem
            grade.addWidget(origem, r, 4)
            campo.editor.textEdited.connect(lambda *_, e=elemento: self._ao_editar_cobrimento(e))
        self.nota_protendido = QLabel("Elemento com armadura ativa (pré ou pós-tração) usa a coluna "
                                      "\u201cConcreto protendido\u201d. Valor do usuário vale para os dois.")
        self.nota_protendido.setWordWrap(True)
        self.nota_protendido.setStyleSheet(f"color:{CORES.texto_secundario};")
        grade.addWidget(self.nota_protendido, len(d.ELEMENTOS) + 1, 0, 1, 5)
        grade.setColumnStretch(4, 1)
        coluna.addWidget(self.grupo_cob)

        grupo_f = QGroupBox("Situação de incêndio")
        form = QFormLayout(grupo_f)
        self.trrf = QComboBox()
        self.trrf.setObjectName("trrf")
        self.trrf.addItem("não informado", 0)
        trrf_projeto = projeto.incendio.trrf
        opcoes = sorted(set(d.TRRF_PADRAO) | ({trrf_projeto} if trrf_projeto else set()))
        for minutos in opcoes:
            # valor fora da lista padrão (ex.: IT estadual) é preservado, marcado como do projeto
            texto = f"{minutos} min" if minutos in d.TRRF_PADRAO else f"{minutos} min (valor do projeto)"
            self.trrf.addItem(texto, minutos)
        self.trrf.setCurrentIndex(max(self.trrf.findData(projeto.incendio.trrf), 0))
        self.origem_trrf = QLineEdit(projeto.incendio.origem_trrf)
        self.origem_trrf.setPlaceholderText("ex.: NBR 14432 tabela A.1, ocupação A-2, altura 23 m")
        self.metodo = QComboBox()
        self.metodo.addItems(d.METODOS_INCENDIO)
        if projeto.incendio.metodo in d.METODOS_INCENDIO:
            self.metodo.setCurrentText(projeto.incendio.metodo)
        form.addRow("TRRF exigido", self.trrf)
        form.addRow("Origem do TRRF", self.origem_trrf)
        form.addRow("Método de verificação", self.metodo)
        form.addRow(faixa_aviso("A verificação em situação de incêndio ainda não está implementada: o Estructo "
                                "não confere dimensões mínimas nem distância ao eixo (NBR 15200)."))
        coluna.addWidget(grupo_f)

        self.pendencias = QLabel()
        self.pendencias.setWordWrap(True)
        self.pendencias.setStyleSheet(f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.pendencias)

        self.tabela.dadosAlterados.connect(self._atualizar)
        self.tabela.selectionModel().currentRowChanged.connect(lambda *_: self._carregar_cobrimentos())
        self.botao_adicionar.clicked.connect(self._adicionar)
        self.botao_remover.clicked.connect(self._remover)
        self.trrf.activated.connect(lambda *_: self._atualizar())
        self.metodo.activated.connect(lambda *_: self._atualizar())
        self.origem_trrf.textEdited.connect(lambda *_: self._atualizar())
        if projeto.regioes:
            self.tabela.selectRow(0)
        self._atualizar()

    # --- conversão ---------------------------------------------------------------------
    @staticmethod
    def _linha(r: RegiaoDurabilidade) -> dict:
        return {"nome": r.nome, "caa": r.caa, "controle": "sim" if r.controle_rigoroso else "não",
                "justificativa": r.justificativa, "_cobrimentos": dict(r.cobrimentos_usuario), "id": r.id}

    def regioes(self) -> list[RegiaoDurabilidade]:
        resultado = []
        for linha in self.tabela.modelo.linhas:
            r = RegiaoDurabilidade(str(linha.get("nome") or ""), str(linha.get("caa") or ""),
                                   linha.get("controle") == "sim", dict(linha.get("_cobrimentos", {})),
                                   str(linha.get("justificativa") or ""))
            if linha.get("id"):
                r.id = linha["id"]
            resultado.append(r)
        return resultado

    def incendio(self) -> Incendio:
        return Incendio(int(self.trrf.currentData()), self.origem_trrf.text().strip(), self.metodo.currentText())

    # --- ações -------------------------------------------------------------------------
    def _adicionar(self) -> None:
        nomes = {l.get("nome") for l in self.tabela.modelo.linhas}
        k = len(nomes) + 1
        while f"Região {k}" in nomes:
            k += 1
        self.tabela.modelo.adicionar_linha(self._linha(RegiaoDurabilidade(f"Região {k}")))
        self.tabela.selectRow(self.tabela.modelo.rowCount() - 1)

    def _remover(self) -> None:
        linha = self.tabela.currentIndex().row()
        if linha >= 0:
            self.tabela.modelo.remover_linha(linha)

    def _linha_atual(self) -> dict | None:
        r = self.tabela.currentIndex().row()
        linhas = self.tabela.modelo.linhas
        return linhas[r] if 0 <= r < len(linhas) else None

    def _ao_editar_cobrimento(self, elemento: str) -> None:
        linha = self._linha_atual()
        if linha is None:
            return
        campo = self.campos_usuario[elemento]
        cobrimentos = linha.setdefault("_cobrimentos", {})
        if campo.valido() and isinstance(campo.valor(), float) and campo.editor.text().strip():
            cobrimentos[elemento] = campo.valor()
        else:
            cobrimentos.pop(elemento, None)
        self._atualizar()

    # --- estado ------------------------------------------------------------------------
    def _carregar_cobrimentos(self) -> None:
        linha = self._linha_atual()
        for elemento, campo in self.campos_usuario.items():
            campo.setEnabled(linha is not None)
            campo.definir_valor((linha or {}).get("_cobrimentos", {}).get(elemento))
        self._mostrar_cobrimentos()

    def _mostrar_cobrimentos(self) -> None:
        linha = self._linha_atual()
        for elemento in d.ELEMENTOS:
            if linha is None or linha.get("caa") not in d.CLASSES_AGRESSIVIDADE:
                self.rotulos_norma[elemento].setText("—")
                self.rotulos_protendido[elemento].setText("—")
                self.rotulos_origem[elemento].setText("")
                continue
            controle = linha.get("controle") == "sim"
            ca = d.cobrimento_nominal(linha["caa"], elemento, self.norma, controle_rigoroso=controle)
            cp = d.cobrimento_nominal(linha["caa"], elemento, self.norma, protendido=True,
                                      controle_rigoroso=controle)
            self.rotulos_norma[elemento].setText(f"{formatar_numero(ca.valor, 0)} mm")
            self.rotulos_protendido[elemento].setText(f"{formatar_numero(cp.valor, 0)} mm")
            usuario = linha.get("_cobrimentos", {}).get(elemento)
            # origens iguais nas duas colunas, exceto a hipótese do protendido em contato com o solo,
            # cujo texto já cita a tabela 7.2 e diz que a hipótese é só do protendido
            origem = cp.origem
            self.rotulos_origem[elemento].setText(
                f"usuário: {linha.get('justificativa') or '(falta justificativa)'}" if usuario is not None else origem)
            self.rotulos_origem[elemento].setToolTip(f"Concreto armado: {ca.origem}\nConcreto protendido: {cp.origem}")

    def definir_norma(self, norma: str) -> None:
        """Cobrimentos mostrados segundo a norma escolhida (ainda não gravada) na janela do edifício."""
        self.norma = norma
        self._mostrar_cobrimentos()

    def erros(self) -> list[str]:
        teste = Projeto(regioes=self.regioes(), incendio=self.incendio())
        return [p.mensagem for p in validar(teste)
                if p.severidade == ERRO and p.caminho.startswith(("regioes", "incendio"))]

    def alterado(self) -> bool:
        return self.regioes() != self.projeto.regioes or self.incendio() != self.projeto.incendio

    def valido(self) -> bool:
        return self.tabela.valido() and not self.erros()

    def _atualizar(self) -> None:
        erros = self.erros()
        self.pendencias.setText(("Pendências: " + " • ".join(erros)) if erros else "Sem pendências.")
        self._mostrar_cobrimentos()
        self.estadoAlterado.emit()


class JanelaDurabilidade(QDialog):
    """Janela própria (C.6): o editor mais a barra OK/Cancelar."""

    # atributos do editor expostos na janela (os testes e a janela principal usam estes nomes)
    _EXPOSTOS = ("tabela", "botao_adicionar", "botao_remover", "legenda_caa", "grupo_cob", "rotulos_norma",
                 "rotulos_protendido", "campos_usuario", "rotulos_origem", "nota_protendido", "trrf",
                 "origem_trrf", "metodo", "pendencias", "regioes", "incendio")

    def __init__(self, projeto: Projeto, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaDurabilidade")
        self.setWindowTitle("Durabilidade e incêndio")
        self.resize(1000, 700)
        self.projeto = projeto
        coluna = QVBoxLayout(self)
        self.editor = EditorDurabilidade(projeto)
        for nome in self._EXPOSTOS:
            setattr(self, nome, getattr(self.editor, nome))
        coluna.addWidget(self.editor)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.editor.estadoAlterado.connect(self._atualizar_barra)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self._atualizar_barra()

    def _atualizar(self) -> None:
        self.editor._atualizar()

    def _atualizar_barra(self) -> None:
        alterado = self.editor.alterado()
        self.barra.botao_aplicar.setEnabled(self.editor.valido() and alterado)
        self.barra.motivo.setText("" if alterado else "Nada alterado")
