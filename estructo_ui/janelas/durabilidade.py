"""Durabilidade e incêndio (ENT-09, ENT-10), item C.6.

Regiões com classe de agressividade (CAA); cobrimento nominal vem da norma com o item; o
usuário pode substituir por elemento com justificativa. TRRF informado com a origem; a
verificação em incêndio é a do processamento global (`estructo.incendio`, INC.3).
"""
from __future__ import annotations

import copy

from PySide6.QtGui import QUndoCommand
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QVBoxLayout, QWidget,
)

from estructo.modelo import ERRO, Incendio, Projeto, RegiaoDurabilidade, validar
from estructo.normas import durabilidade_6118 as d
from estructo.unidades import formatar_numero
from estructo_ui.entrada import BarraAplicarCancelar, CampoNumerico, Coluna, TabelaEditavel
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar
from estructo_ui.textos_tela import sem_codigos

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


class JanelaDurabilidade(QDialog):
    def __init__(self, projeto: Projeto, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaDurabilidade")
        self.setWindowTitle("Situação de incêndio")
        self.resize(760, 320)   # 22/11: só o incêndio
        self.projeto = projeto
        coluna = QVBoxLayout(self)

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
        pintar(self.legenda_caa, lambda: f"color:{CORES.texto_secundario};")
        caixa_r.addLayout(botoes)
        caixa_r.addWidget(self.legenda_caa)
        coluna.addWidget(grupo_r)
        # 22/11/2026 (Eng. Rodrigo): regiões e cobrimentos repetiam a aba Cobrimentos dos Dados do edifício (onde vale o
        # cálculo); saem da tela. Os dados do arquivo ficam como estão (padrão do edifício novo, `edificio_padrao`)
        grupo_r.setVisible(False)

        self.grupo_cob = QGroupBox("Cobrimento nominal da região selecionada")
        grade = QGridLayout(self.grupo_cob)
        for k, titulo in enumerate(("Elemento", "Norma", "Substituir por (opcional)", "Origem")):
            grade.addWidget(QLabel(f"<b>{titulo}</b>"), 0, k)
        self.rotulos_norma: dict[str, QLabel] = {}
        self.campos_usuario: dict[str, CampoNumerico] = {}
        self.rotulos_origem: dict[str, QLabel] = {}
        for r, elemento in enumerate(d.ELEMENTOS, start=1):
            grade.addWidget(QLabel(elemento.capitalize()), r, 0)
            self.rotulos_norma[elemento] = QLabel("—")
            grade.addWidget(self.rotulos_norma[elemento], r, 1)
            campo = CampoNumerico("comprimento_armadura", None, minimo=0.0, minimo_inclusivo=False, casas=0,
                                  obrigatorio=False)
            campo.setObjectName(f"cobrimento_{elemento}")
            self.campos_usuario[elemento] = campo
            grade.addWidget(campo, r, 2)
            origem = QLabel()
            origem.setWordWrap(True)
            pintar(origem, lambda: f"color:{CORES.texto_secundario};")
            self.rotulos_origem[elemento] = origem
            grade.addWidget(origem, r, 3)
            campo.editor.textEdited.connect(lambda *_, e=elemento: self._ao_editar_cobrimento(e))
        grade.setColumnStretch(3, 1)
        coluna.addWidget(self.grupo_cob)
        self.grupo_cob.setVisible(False)

        grupo_f = QGroupBox("Situação de incêndio")
        self.grupo_incendio = grupo_f
        form = QFormLayout(grupo_f)
        self.trrf = QComboBox()
        self.trrf.setObjectName("trrf")
        self.trrf.addItem("não informado", 0)
        for minutos in d.TRRF_PADRAO:
            self.trrf.addItem(f"{minutos} min", minutos)
        if self.trrf.findData(projeto.incendio.trrf) < 0:   # valor do arquivo fora da lista: mantém (revisão)
            self.trrf.addItem(f"{projeto.incendio.trrf} min (do projeto)", projeto.incendio.trrf)
        self.trrf.setCurrentIndex(max(self.trrf.findData(projeto.incendio.trrf), 0))
        self.origem_trrf = QLineEdit(projeto.incendio.origem_trrf)
        self.origem_trrf.setPlaceholderText("ex.: NBR 14432 tabela A.1, ocupação A-2, altura 23 m")
        self.metodo = QComboBox()
        self.metodo.addItems(d.METODOS_INCENDIO)
        if projeto.incendio.metodo not in d.METODOS_INCENDIO:
            self.metodo.addItem(projeto.incendio.metodo)
        self.metodo.setCurrentText(projeto.incendio.metodo)
        form.addRow("TRRF exigido", self.trrf)
        form.addRow("Origem do TRRF", self.origem_trrf)
        form.addRow("Método de verificação", self.metodo)
        form.addRow(self._nota_incendio())
        coluna.addWidget(grupo_f)
        # D.2B.6: com a funcionalidade Incêndio desligada o bloco sai da tela; o que estava no
        # projeto fica como está (incendio() devolve o valor do arquivo sem alteração).
        funcs = projeto.funcionalidades if isinstance(projeto.funcionalidades, list) else []
        grupo_f.setVisible("incendio" in funcs)

        self.pendencias = QLabel()
        self.pendencias.setWordWrap(True)
        pintar(self.pendencias, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.pendencias)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)

        self.tabela.dadosAlterados.connect(self._atualizar)
        self.tabela.selectionModel().currentRowChanged.connect(lambda *_: self._carregar_cobrimentos())
        self.botao_adicionar.clicked.connect(self._adicionar)
        self.botao_remover.clicked.connect(self._remover)
        self.trrf.activated.connect(lambda *_: self._atualizar())
        self.metodo.activated.connect(lambda *_: self._atualizar())
        self.origem_trrf.textEdited.connect(lambda *_: self._atualizar())
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        if projeto.regioes:
            self.tabela.selectRow(0)
        self._atualizar()

    @staticmethod
    def _nota_incendio() -> QLabel:
        nota = QLabel("O processamento global confere as dimensões e a distância do eixo das barras à face de vigas, "
                      "lajes e pilares para o TRRF informado. O resultado sai em Relatórios › Situação de incêndio e na "
                      "Central de avisos; revestimento, faces expostas e método dos pilares ficam nos critérios "
                      "«Incêndio».")
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        return nota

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
                self.rotulos_origem[elemento].setText("")
                continue
            c = d.cobrimento_nominal(linha["caa"], elemento, self.projeto.norma,
                                     controle_rigoroso=linha.get("controle") == "sim")
            self.rotulos_norma[elemento].setText(f"{formatar_numero(c.valor, 0)} mm")
            usuario = linha.get("_cobrimentos", {}).get(elemento)
            self.rotulos_origem[elemento].setText(
                f"usuário: {linha.get('justificativa') or '(falta justificativa)'}" if usuario is not None else c.origem)

    def _atualizar(self) -> None:
        regioes, incendio = self.regioes(), self.incendio()
        teste = Projeto(regioes=regioes, incendio=incendio)
        erros = [p.mensagem for p in validar(teste)
                 if p.severidade == ERRO and p.caminho.startswith(("regioes", "incendio"))]
        alterado = regioes != self.projeto.regioes or incendio != self.projeto.incendio
        self.barra.botao_aplicar.setEnabled(self.tabela.valido() and alterado and not erros)
        self.barra.motivo.setText("" if alterado else "Nada alterado")
        self.pendencias.setText(("Pendências: " + " • ".join(map(sem_codigos, erros))) if erros else "Sem pendências.")
        self._mostrar_cobrimentos()
