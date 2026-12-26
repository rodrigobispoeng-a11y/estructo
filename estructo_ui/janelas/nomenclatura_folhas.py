"""Nomenclatura das folhas (pedido do Eng. Rodrigo, 25/11/2026, Documentação › Folhas): por conteúdo da folha, o nome
padrão das folhas novas e os formatos em ordem de preferência («A1», ou «A0, A1»). Grava nos critérios de pranchas
(`nomes_folhas`, `formatos_folhas`); o nome vazio fica com o de sempre e os formatos vazios com o da prancha."""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHeaderView, QLabel, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget

from estructo.modelo import Projeto
from estructo.modelo.emissao import CONTEUDO_MEMORIAL, CONTEUDOS_FOLHA, formatos_preferidos, nome_padrao
from estructo.modelo.pranchas import CriteriosPranchas, validar_criterios_pranchas
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

CONTEUDOS = tuple(c for c in CONTEUDOS_FOLHA if c != CONTEUDO_MEMORIAL)
COL_CONTEUDO, COL_NOME, COL_FORMATOS = range(3)


def _formatos(texto: str) -> list[str]:
    return [t.strip().upper() for t in texto.replace(";", ",").replace(" e ", ",").split(",") if t.strip()]


class JanelaNomenclaturaFolhas(QDialog):
    def __init__(self, projeto: Projeto, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaNomenclaturaFolhas")
        self.setWindowTitle("Nomenclatura das folhas")
        self.resize(760, 440)
        self._original = projeto.criterios_pranchas
        escritorio = self._original.modelo_carimbo == "Escritório"
        coluna = QVBoxLayout(self)
        aviso = QLabel("Nome padrão e formatos das folhas novas, por conteúdo. No nome, {planta} entra com o nome do "
                       "pavimento; vazio fica o nome de sempre. Formatos em ordem de preferência, separados por "
                       "vírgula (ex.: A0, A1): a folha nova usa o primeiro em que o desenho cabe.")
        aviso.setWordWrap(True)
        pintar(aviso, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(aviso)
        self.tabela = QTableWidget(len(CONTEUDOS), 3)
        self.tabela.setObjectName("tabelaNomenclatura")
        self.tabela.setHorizontalHeaderLabels(("Conteúdo da folha", "Nome padrão", "Formatos (preferência)"))
        self.tabela.verticalHeader().setVisible(False)
        cab = self.tabela.horizontalHeader()
        cab.setSectionResizeMode(COL_CONTEUDO, QHeaderView.ResizeMode.ResizeToContents)
        cab.setSectionResizeMode(COL_NOME, QHeaderView.ResizeMode.Stretch)
        cab.setSectionResizeMode(COL_FORMATOS, QHeaderView.ResizeMode.ResizeToContents)
        sem_nomes = replace(self._original, nomes_folhas={}, formatos_folhas={})
        for k, conteudo in enumerate(CONTEUDOS):
            fixo = QTableWidgetItem(conteudo)
            fixo.setFlags(fixo.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.tabela.setItem(k, COL_CONTEUDO, fixo)
            nome = QTableWidgetItem(self._original.nomes_folhas.get(conteudo, ""))
            nome.setToolTip(f"Vazio: {nome_padrao(conteudo, escritorio, sem_nomes)}")
            self.tabela.setItem(k, COL_NOME, nome)
            formatos = QTableWidgetItem(", ".join(self._original.formatos_folhas.get(conteudo, [])))
            formatos.setToolTip(f"Vazio: {', '.join(formatos_preferidos(conteudo, sem_nomes))}")
            self.tabela.setItem(k, COL_FORMATOS, formatos)
        coluna.addWidget(self.tabela)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self.tabela.itemChanged.connect(lambda *_: self._atualizar())
        self._atualizar()

    def definir(self, conteudo: str, nome: str | None = None, formatos: str | None = None) -> None:
        """Preenche uma linha (testes e MCP)."""
        k = CONTEUDOS.index(conteudo)
        if nome is not None:
            self.tabela.item(k, COL_NOME).setText(nome)
        if formatos is not None:
            self.tabela.item(k, COL_FORMATOS).setText(formatos)

    def criterios(self) -> CriteriosPranchas:
        nomes, formatos = {}, {}
        for k, conteudo in enumerate(CONTEUDOS):
            nome = self.tabela.item(k, COL_NOME).text().strip()
            if nome:
                nomes[conteudo] = nome
            lista = _formatos(self.tabela.item(k, COL_FORMATOS).text())
            if lista:
                formatos[conteudo] = lista
        return replace(self._original, nomes_folhas=nomes, formatos_folhas=formatos)

    def erros(self) -> list[str]:
        return [m for campo, m in validar_criterios_pranchas(self.criterios())
                if campo in ("nomes_folhas", "formatos_folhas")]

    def alterado(self) -> bool:
        return self.criterios() != self._original

    def _atualizar(self) -> None:
        erros = self.erros()
        self.barra.botao_aplicar.setEnabled(not erros)
        self.barra.motivo.setText(erros[0] if erros else "")
