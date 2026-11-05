"""Aplicar biblioteca do escritório (C.8): mostra antes/depois e só aplica com OK."""
from __future__ import annotations

import copy

from PySide6.QtGui import QColor, QUndoCommand
from PySide6.QtWidgets import QDialog, QHeaderView, QLabel, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget

from estructo.criterios import POR_CHAVE, afetados
from estructo.modelo import Criterio, Material, Projeto
from estructo.modelo import biblioteca as bib
from estructo.unidades import de_interna, formatar_numero, unidade_de_apresentacao
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES

COLUNAS = ("Tipo", "Nome", "Ação", "Antes (projeto)", "Depois (biblioteca)")


def _num(v: float) -> str:
    return formatar_numero(v, 3 if abs(v) < 10 else 0)


def descrever(valor, chave: str, perfil: str) -> str:
    """Texto de um lado da comparação, nas unidades de apresentação do projeto."""
    if isinstance(valor, Material):
        un_r = unidade_de_apresentacao("resistencia", perfil)
        un_g = unidade_de_apresentacao("peso_especifico", perfil)
        partes = [valor.tipo, f"{formatar_numero(de_interna(valor.resistencia, 'resistencia', un_r), 1)} {un_r}"]
        if valor.tipo == "concreto" and valor.agregado:
            partes.append(valor.agregado)
        partes.append("E da norma" if valor.modulo is None else
                      f"E = {formatar_numero(de_interna(valor.modulo, 'resistencia', un_r), 0)} {un_r}")
        partes.append(f"γ = {formatar_numero(de_interna(valor.peso_especifico, 'peso_especifico', un_g), 3)} {un_g}")
        return ", ".join(partes)
    if valor is None:
        d = POR_CHAVE.get(chave)
        return f"{_num(d.padrao)} (padrão)" if d else "—"
    return _num(float(valor))


class SubstituirPorBiblioteca(QUndoCommand):
    def __init__(self, projeto: Projeto, materiais: list[Material], criterios: list[Criterio], nome: str) -> None:
        super().__init__(f"Aplicar biblioteca {nome}")
        self.projeto = projeto
        self.antes = (copy.deepcopy(projeto.materiais), copy.deepcopy(projeto.criterios))
        self.depois = (copy.deepcopy(materiais), copy.deepcopy(criterios))

    def _aplicar(self, par) -> None:
        self.projeto.materiais, self.projeto.criterios = copy.deepcopy(par[0]), copy.deepcopy(par[1])
        self.projeto.registrar_alteracao()

    def redo(self) -> None:
        self._aplicar(self.depois)

    def undo(self) -> None:
        self._aplicar(self.antes)


class JanelaAplicarBiblioteca(QDialog):
    def __init__(self, projeto: Projeto, biblioteca: bib.Biblioteca, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaAplicarBiblioteca")
        self.setWindowTitle(f"Aplicar biblioteca: {biblioteca.nome or '(sem nome)'}")
        self.resize(900, 480)
        self.projeto, self.biblioteca = projeto, biblioteca
        self.diferencas = bib.comparar(projeto, biblioteca)
        coluna = QVBoxLayout(self)
        coluna.addWidget(QLabel("Confira o que muda no projeto. Materiais e critérios que a biblioteca não traz ficam "
                                "como estão; material com o mesmo nome é substituído mantendo as referências."))
        self.tabela = QTableWidget(len(self.diferencas), len(COLUNAS))
        self.tabela.setObjectName("tabelaDiferencas")
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.verticalHeader().hide()
        for r, d in enumerate(self.diferencas):
            perfil = projeto.perfil_unidades
            antes = "—" if d.tipo == "material" and d.antes is None else descrever(d.antes, d.chave, perfil)
            for k, texto in enumerate((d.tipo, d.nome, d.acao, antes, descrever(d.depois, d.chave, perfil))):
                item = QTableWidgetItem(texto)
                item.setToolTip(texto)
                if d.acao == "igual":
                    item.setForeground(QColor(CORES.texto_secundario))
                self.tabela.setItem(r, k, item)
        self.tabela.resizeColumnsToContents()
        self.tabela.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        coluna.addWidget(self.tabela, 1)
        mudam = [d for d in self.diferencas if d.acao != "igual"]
        self.erros = bib.problemas(biblioteca)
        chaves = {c.chave for c in biblioteca.criterios}
        criterios_mudam = any(d.tipo == "critério" and d.acao != "igual" for d in self.diferencas)
        efeitos = afetados(chaves) if criterios_mudam else []
        self.resumo = QLabel(
            (f"{len(mudam)} alteração(ões)." if mudam else "A biblioteca não muda nada neste projeto.")
            + (" Serão invalidados: " + "; ".join(efeitos) + "." if efeitos else ""))
        if self.erros:
            self.resumo.setText("A biblioteca tem erros e não pode ser aplicada: " + " • ".join(self.erros))
        self.resumo.setObjectName("resumoBiblioteca")
        self.resumo.setWordWrap(True)
        coluna.addWidget(self.resumo)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("Aplicar")
        self.barra.botao_aplicar.setEnabled(bool(mudam) and not self.erros)
        self.barra.motivo.setText("Biblioteca com erros" if self.erros else ("" if mudam else "Nada a aplicar"))
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)

    def resultado(self) -> tuple[list[Material], list[Criterio]]:
        return bib.aplicar(self.projeto, self.biblioteca)
