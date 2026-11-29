"""Janela «Versões anteriores» (estabilidade, pedido do Eng. Rodrigo de 28/11/2026: cópia e restauração de modelos).

O salvamento automático (J.23, `estructo_ui.versoes`) guarda, antes de cada gravação, o arquivo como estava em
`Obra_versoes/Obra.0001.estr`, `.0002`… Até aqui elas só se viam pelo explorador. A janela lista as versões do projeto
aberto, da mais nova para a mais velha, com data, hora e tamanho, e deixa:
- abrir uma versão como cópia (o projeto aberto vira «sem arquivo»: Salvar pede o nome; o original não muda);
- restaurar uma versão sobre o projeto (o arquivo atual vira versão nova antes, então nada se perde);
- abrir a pasta das versões.
"""
from __future__ import annotations

import datetime as _dt
from pathlib import Path

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)


def _tamanho(n: int) -> str:
    return f"{n / 1024 / 1024:.1f} MB" if n >= 1024 * 1024 else f"{max(n // 1024, 1)} KB"


class JanelaVersoes(QDialog):
    ABRIR_COPIA, RESTAURAR, ABRIR_PASTA = 20, 21, 22

    def __init__(self, caminho_projeto: str, versoes: list[tuple[int, Path]], pai: QWidget | None = None,
                 quantas: int = 0) -> None:
        super().__init__(pai)
        self.setObjectName("janelaVersoes")
        self.setWindowTitle("Versões anteriores")
        self.resize(640, 380)
        self.versoes = sorted(versoes, reverse=True)
        self.escolha = 0
        coluna = QVBoxLayout(self)
        texto = (f"<b>{Path(caminho_projeto).name}</b><br>Versões guardadas pelo salvamento automático antes de cada "
                 f"gravação, em {Path(caminho_projeto).stem}_versoes"
                 + (f" (ficam as {quantas} mais novas; o número está em Preferências)." if quantas else "."))
        self.texto = QLabel(texto)
        self.texto.setObjectName("textoVersoes")
        self.texto.setWordWrap(True)
        coluna.addWidget(self.texto)
        self.lista = QTreeWidget()
        self.lista.setObjectName("listaVersoes")
        self.lista.setRootIsDecorated(False)
        self.lista.setHeaderLabels(("Versão", "Gravada em", "Tamanho"))
        for numero, caminho in self.versoes:
            st = caminho.stat()
            quando = _dt.datetime.fromtimestamp(st.st_mtime).strftime("%d/%m/%Y %H:%M")
            self.lista.addTopLevelItem(QTreeWidgetItem((f"{numero:04d}", quando, _tamanho(st.st_size))))
        for k in range(3):
            self.lista.resizeColumnToContents(k)
        if self.versoes:
            self.lista.setCurrentItem(self.lista.topLevelItem(0))
        else:
            coluna.addWidget(QLabel("Nenhuma versão guardada ainda: elas aparecem a partir do segundo salvamento "
                                    "automático (ou depois de Ctrl+S com o salvamento automático ligado)."))
        self.lista.itemDoubleClicked.connect(lambda *_: self._escolher(self.ABRIR_COPIA))
        coluna.addWidget(self.lista, 1)

        botoes = QDialogButtonBox()
        self.botao_abrir = QPushButton("Abrir como cópia")
        self.botao_abrir.setObjectName("abrirVersaoComoCopia")
        self.botao_abrir.setProperty("papel", "principal")
        self.botao_restaurar = QPushButton("Restaurar sobre o projeto")
        self.botao_restaurar.setObjectName("restaurarVersao")
        self.botao_pasta = QPushButton("Abrir a pasta")
        self.botao_pasta.setObjectName("abrirPastaVersoes")
        fechar = QPushButton("Fechar")
        for b in (self.botao_abrir, self.botao_restaurar):
            b.setEnabled(bool(self.versoes))
            botoes.addButton(b, QDialogButtonBox.ButtonRole.ActionRole)
        botoes.addButton(self.botao_pasta, QDialogButtonBox.ButtonRole.ActionRole)
        botoes.addButton(fechar, QDialogButtonBox.ButtonRole.RejectRole)
        self.botao_abrir.clicked.connect(lambda: self._escolher(self.ABRIR_COPIA))
        self.botao_restaurar.clicked.connect(lambda: self._escolher(self.RESTAURAR))
        self.botao_pasta.clicked.connect(lambda: self._escolher(self.ABRIR_PASTA))
        fechar.clicked.connect(self.reject)
        coluna.addWidget(botoes)

    def versao_escolhida(self) -> Path | None:
        i = self.lista.indexOfTopLevelItem(self.lista.currentItem()) if self.lista.currentItem() else -1
        return self.versoes[i][1] if 0 <= i < len(self.versoes) else None

    def _escolher(self, escolha: int) -> None:
        self.escolha = escolha
        self.accept()
