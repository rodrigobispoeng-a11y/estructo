"""Aviso de cópias de recuperação na abertura do programa (D.1)."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

from estructo_ui.janela_principal_util import faixa_aviso
from estructo_ui.recuperacao import CopiaRecuperacao
from estructo_ui.tema.qt import icone

ABRIR, DESCARTAR, DEPOIS = "abrir", "descartar", "depois"


def _data_legivel(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso).strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return iso


def texto_da_copia(copia: CopiaRecuperacao) -> str:
    origem = Path(copia.origem).name if copia.origem else "projeto ainda não salvo"
    return f"{copia.obra or '(obra sem nome)'} — {_data_legivel(copia.data)} — {origem}"


TITULO_CONFIRMAR_DESCARTE = "Descartar cópias de recuperação"


def texto_confirmar_descarte(copias: list[CopiaRecuperacao]) -> str:
    linhas = "\n".join(f"• {texto_da_copia(c)}" for c in copias)
    return (f"Apagar {len(copias)} cópia(s) de recuperação? As alterações que só existem nelas serão "
            f"perdidas.\n\n{linhas}\n\nEsta ação não pode ser desfeita.")


def caixa_confirmar_descarte(pai: QWidget | None, copias: list[CopiaRecuperacao]):
    """Caixa com botões em português; o padrão (Enter/Esc) é manter as cópias."""
    caixa = QMessageBox(QMessageBox.Icon.Warning, TITULO_CONFIRMAR_DESCARTE, texto_confirmar_descarte(copias),
                        QMessageBox.StandardButton.NoButton, pai)
    caixa.setObjectName("caixaConfirmarDescarte")
    descartar = caixa.addButton(f"Descartar {len(copias)} cópia(s)", QMessageBox.ButtonRole.DestructiveRole)
    manter = caixa.addButton("Manter cópias", QMessageBox.ButtonRole.RejectRole)
    caixa.setDefaultButton(manter)
    caixa.setEscapeButton(manter)
    return caixa, descartar


def confirmar_descarte(pai: QWidget | None, copias: list[CopiaRecuperacao]) -> bool:
    """Pergunta antes de apagar (revisão do D.1). Só o botão "Descartar" confirma."""
    caixa, descartar = caixa_confirmar_descarte(pai, copias)
    caixa.exec()
    return caixa.clickedButton() is descartar


class JanelaRecuperacao(QDialog):
    def __init__(self, copias: list[CopiaRecuperacao], pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaRecuperacao")
        self.setWindowTitle("Recuperação automática")
        self.resize(720, 360)
        self.copias = list(copias)
        self.escolha = DEPOIS
        coluna = QVBoxLayout(self)
        aviso = faixa_aviso(f"O programa não foi fechado normalmente: há {len(copias)} cópia(s) de recuperação "
                            "com alterações que não chegaram a ser salvas.", "ambar", "aviso")
        for rotulo in aviso.findChildren(QLabel):
            rotulo.setWordWrap(True)
        coluna.addWidget(aviso)
        self.lista = QListWidget()
        self.lista.setObjectName("listaRecuperacao")
        for copia in self.copias:
            item = QListWidgetItem(icone("salvar"), texto_da_copia(copia))
            item.setToolTip(f"Cópia: {copia.caminho}\nOrigem: {copia.origem or '(nunca salvo)'}")
            self.lista.addItem(item)
        self.lista.setCurrentRow(0)
        coluna.addWidget(self.lista, 1)
        nota = QLabel("Abrir: a cópia vira o projeto aberto, marcado como alterado; salve para gravar sobre o "
                      "arquivo original. Descartar apaga todas as cópias. Decidir depois mantém as cópias.")
        nota.setWordWrap(True)
        nota.setProperty("papel", "secundario")
        coluna.addWidget(nota)
        linha = QHBoxLayout()
        self.botao_descartar = QPushButton(icone("fechar"), "Descartar todas")
        self.botao_depois = QPushButton("Decidir depois")
        self.botao_abrir = QPushButton(icone("abrir"), "Abrir selecionada")
        self.botao_abrir.setProperty("papel", "principal")
        self.botao_abrir.setDefault(True)
        linha.addWidget(self.botao_descartar)
        linha.addStretch(1)
        linha.addWidget(self.botao_depois)
        linha.addWidget(self.botao_abrir)
        coluna.addLayout(linha)
        self.botao_abrir.clicked.connect(lambda: self._fechar(ABRIR))
        self.botao_descartar.clicked.connect(lambda: self._fechar(DESCARTAR))
        self.botao_depois.clicked.connect(lambda: self._fechar(DEPOIS))
        self.lista.itemDoubleClicked.connect(lambda _i: self._fechar(ABRIR))

    def copia_escolhida(self) -> CopiaRecuperacao | None:
        linha = self.lista.currentRow()
        return self.copias[linha] if 0 <= linha < len(self.copias) else None

    def _fechar(self, escolha: str) -> None:
        if escolha == DESCARTAR and not confirmar_descarte(self, self.copias):
            return   # não confirmou: a janela continua aberta e nada é apagado
        self.escolha = escolha
        self.accept() if escolha != DEPOIS else self.reject()


__all__ = ["JanelaRecuperacao", "ABRIR", "DESCARTAR", "DEPOIS", "texto_da_copia", "confirmar_descarte",
           "texto_confirmar_descarte", "caixa_confirmar_descarte"]
