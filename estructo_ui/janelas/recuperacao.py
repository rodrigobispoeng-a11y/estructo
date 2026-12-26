"""Janela «Recuperar trabalho» (estabilidade, pedido do Eng. Rodrigo de 28/11/2026).

Aparece ao abrir o programa quando a sessão anterior terminou sem o fechamento normal (queda, «Não respondendo»
encerrado, falta de energia) ou quando sobrou cópia de recuperação de alterações não salvas. Mostra o que se sabe
da sessão interrompida e as cópias, da mais nova para a mais velha, com a hora e o projeto de origem; o engenheiro
escolhe abrir a cópia (o projeto volta com as alterações e o caminho do arquivo original, como «não salvo»), abrir o
arquivo salvo, apagar as cópias ou fechar e decidir depois (as cópias ficam).
"""
from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


@dataclass(frozen=True)
class Copia:
    caminho: Path
    obra: str
    original: str          # arquivo .estr de onde veio (vazio = projeto ainda sem arquivo)
    gravada: _dt.datetime


def _hora(t: _dt.datetime) -> str:
    return t.strftime("%d/%m/%Y %H:%M")


def _hora_iso(texto: str) -> str:
    try:
        return _hora(_dt.datetime.fromisoformat(texto))
    except (TypeError, ValueError):
        return texto or "?"


class JanelaRecuperacao(QDialog):
    ABRIR_COPIA, ABRIR_SALVO, APAGAR = 10, 11, 12

    def __init__(self, copias: list[Copia], interrompida=None, pasta_registro: str = "",
                 pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaRecuperacao")
        self.setWindowTitle("Recuperar trabalho")
        self.resize(620, 360)
        self.copias = sorted(copias, key=lambda c: c.gravada, reverse=True)
        self.interrompida = interrompida
        self.escolha = 0
        coluna = QVBoxLayout(self)

        if interrompida is not None:
            texto = ("<b>O Estructo fechou de forma inesperada na última sessão.</b><br>"
                     f"Sessão iniciada em {_hora_iso(interrompida.inicio)}, última atividade registrada em "
                     f"{_hora_iso(interrompida.ultima_atividade)}.")
            if interrompida.projeto:
                texto += f"<br>Projeto aberto: {interrompida.projeto}"
        else:
            texto = "<b>Há alterações não salvas de uma sessão anterior.</b>"
        if pasta_registro:
            texto += f"<br><span style='color:gray'>Registro de falhas: {pasta_registro}</span>"
        self.texto = QLabel(texto)
        self.texto.setObjectName("textoRecuperacao")
        self.texto.setWordWrap(True)
        self.texto.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        coluna.addWidget(self.texto)

        coluna.addWidget(QLabel("Cópias de recuperação (alterações que não chegaram a ser salvas):"
                                if self.copias else "Nenhuma cópia de recuperação: não havia alterações por salvar."))
        self.lista = QListWidget()
        self.lista.setObjectName("listaCopiasRecuperacao")
        self.lista.setWordWrap(True)
        self.lista.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.lista.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.lista.setSpacing(2)
        for c in self.copias:
            origem = c.original or "projeto ainda sem arquivo"
            item = QListWidgetItem(f"{c.obra or c.caminho.stem}  —  gravada em {_hora(c.gravada)}\n    {origem}")
            item.setToolTip(str(c.caminho))
            self.lista.addItem(item)
        if self.copias:
            self.lista.setCurrentRow(0)
        self.lista.itemDoubleClicked.connect(lambda _i: self._escolher(self.ABRIR_COPIA))
        coluna.addWidget(self.lista, 1)

        botoes = QDialogButtonBox()
        self.botao_abrir_copia = QPushButton("Abrir a cópia")
        self.botao_abrir_copia.setObjectName("abrirCopiaRecuperacao")
        self.botao_abrir_copia.setProperty("papel", "principal")
        self.botao_abrir_copia.setEnabled(bool(self.copias))
        self.botao_abrir_salvo = QPushButton("Abrir o projeto salvo")
        self.botao_abrir_salvo.setObjectName("abrirSalvoRecuperacao")
        self.botao_abrir_salvo.setEnabled(bool(self.arquivo_salvo()))
        self.botao_apagar = QPushButton("Apagar as cópias")
        self.botao_apagar.setObjectName("apagarCopiasRecuperacao")
        self.botao_apagar.setEnabled(bool(self.copias))
        fechar = QPushButton("Decidir depois")
        fechar.setObjectName("fecharRecuperacao")
        for b in (self.botao_abrir_copia, self.botao_abrir_salvo, self.botao_apagar):
            botoes.addButton(b, QDialogButtonBox.ButtonRole.ActionRole)
        botoes.addButton(fechar, QDialogButtonBox.ButtonRole.RejectRole)
        self.botao_abrir_copia.clicked.connect(lambda: self._escolher(self.ABRIR_COPIA))
        self.botao_abrir_salvo.clicked.connect(lambda: self._escolher(self.ABRIR_SALVO))
        self.botao_apagar.clicked.connect(lambda: self._escolher(self.APAGAR))
        self.lista.currentRowChanged.connect(lambda _i: self.botao_abrir_salvo.setEnabled(bool(self.arquivo_salvo())))
        fechar.clicked.connect(self.reject)
        coluna.addWidget(botoes)

    def copia_escolhida(self) -> Copia | None:
        i = self.lista.currentRow()
        return self.copias[i] if 0 <= i < len(self.copias) else None

    def arquivo_salvo(self) -> str:
        """O arquivo salvo a abrir: o da cópia escolhida ou, sem cópia, o projeto da sessão interrompida."""
        c = self.copia_escolhida() if hasattr(self, "lista") else None
        candidato = (c.original if c else "") or (self.interrompida.projeto if self.interrompida else "")
        return candidato if candidato and Path(candidato).is_file() else ""

    def showEvent(self, evento) -> None:  # noqa: N802 (API do Qt)
        # sempre em primeiro plano ao aparecer (03/12/2026): fora da tela de carregamento e com o foco
        from estructo_ui.splash import fechar_telas_de_carregamento, trazer_para_frente
        fechar_telas_de_carregamento()
        super().showEvent(evento)
        trazer_para_frente(self)

    def _escolher(self, escolha: int) -> None:
        self.escolha = escolha
        self.accept()
