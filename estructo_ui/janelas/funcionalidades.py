"""Funcionalidades do projeto (ADR-0003, ACESSO-FERRAMENTAS 3.12), item D.2B.6.

Uma caixa por funcionalidade do catálogo; concreto armado fica marcado e travado. O que está
desligado sai do ribbon e aparece na busca com a oferta de ativar. Desligar não apaga dados.
"""
from __future__ import annotations

from PySide6.QtGui import QUndoCommand
from PySide6.QtWidgets import QCheckBox, QDialog, QLabel, QVBoxLayout, QWidget

from estructo import funcionalidades as fn
from estructo.modelo import Projeto
from estructo.modelo import pre_moldado as pm
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar


class SubstituirFuncionalidades(QUndoCommand):
    def __init__(self, projeto: Projeto, funcionalidades: list[str]) -> None:
        super().__init__("Alterar funcionalidades")
        self.projeto = projeto
        self.antes = list(projeto.funcionalidades)
        self.depois = list(funcionalidades)

    def _aplicar(self, lista: list[str]) -> None:
        self.projeto.funcionalidades = list(lista)
        self.projeto.registrar_alteracao()

    def redo(self) -> None:
        self._aplicar(self.depois)

    def undo(self) -> None:
        self._aplicar(self.antes)


class JanelaFuncionalidades(QDialog):
    def __init__(self, projeto: Projeto, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaFuncionalidades")
        self.setWindowTitle("Funcionalidades do projeto")
        self.projeto = projeto
        coluna = QVBoxLayout(self)
        explicacao = QLabel("O que estiver desligado sai do ribbon e aparece na busca com a opção de ativar. "
                            "Desligar não apaga nada do projeto.")
        explicacao.setWordWrap(True)
        coluna.addWidget(explicacao)
        ligadas = fn.ligadas(projeto.funcionalidades)
        self.caixas: dict[str, QCheckBox] = {}
        for f in fn.CATALOGO:
            caixa = QCheckBox(f.nome)
            caixa.setObjectName(f"funcionalidade_{f.chave}")
            caixa.setChecked(f.chave in ligadas)
            caixa.setEnabled(not f.obrigatoria)
            caixa.setToolTip(f.descricao + (" Sempre ligada." if f.obrigatoria else ""))
            if f.chave == pm.FUNCIONALIDADE:
                # PRE.3 e D-4610: quem manda é o tipo de estrutura de cada edifício; a caixa só informa
                nomes = [e.nome for e in projeto.edificios if pm.e_pre_moldado(e)]
                caixa.setChecked(bool(nomes))
                caixa.setEnabled(False)
                caixa.setToolTip(f"Ligada pelo tipo de estrutura de {', '.join(nomes)} (Dados do edifício)." if nomes else
                                 "Liga sozinha no edifício com o tipo de estrutura pré-moldado (Dados do edifício).")
            caixa.toggled.connect(lambda *_: self._atualizar())
            coluna.addWidget(caixa)
            descricao = QLabel(f.descricao)
            pintar(descricao, lambda: f"color:{CORES.texto_secundario}; margin-left: 22px;")
            coluna.addWidget(descricao)
            self.caixas[f.chave] = caixa
        # funcionalidades do arquivo que este catálogo não conhece ficam como estão
        self._desconhecidas = [c for c in projeto.funcionalidades if c not in fn.POR_CHAVE]
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        coluna.addWidget(self.barra)
        self._atualizar()

    def funcionalidades(self) -> list[str]:
        """Opcionais ligadas, na ordem do catálogo (concreto armado é implícito)."""
        def ligada(chave: str) -> bool:
            # a do pré-moldado gravada num projeto que já não tem edifício do tipo fica como está
            return self.caixas[chave].isChecked() or chave == pm.FUNCIONALIDADE and chave in self.projeto.funcionalidades
        return [f.chave for f in fn.CATALOGO if not f.obrigatoria and ligada(f.chave)] \
            + self._desconhecidas

    def _atualizar(self) -> None:
        alterado = sorted(self.funcionalidades()) != sorted(self.projeto.funcionalidades)
        self.barra.botao_aplicar.setEnabled(alterado)
        self.barra.motivo.setText("" if alterado else "Nada alterado")
