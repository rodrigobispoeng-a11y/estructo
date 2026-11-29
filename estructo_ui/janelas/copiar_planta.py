"""Copiar planta (pedido do Eng. Rodrigo, 11/11/2026 19h14): escolha do que copiar da planta atual para a planta
imediatamente acima, nas mesmas coordenadas. A cópia é o comando de domínio `copiar_planta` (um Ctrl+Z)."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox, QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout, QWidget,
)
from PySide6.QtCore import Qt

from estructo.modelo.comandos import GRUPOS_COPIAR_PLANTA
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar


class JanelaCopiarPlanta(QDialog):
    def __init__(self, origem: str, destino: str, pai: QWidget | None = None,
                 pavimentos: list[tuple[str, str]] | None = None, destino_id: str | None = None) -> None:
        """`pavimentos`: (id, nome) das plantas que podem receber a cópia, de cima para baixo; `destino_id` vem
        escolhido (a planta imediatamente acima). Pedido de 23/11/2026: coluna para escolher o destino."""
        super().__init__(pai)
        self.setObjectName("janelaCopiarPlanta")
        self.setWindowTitle("Copiar planta")
        coluna_geral = QVBoxLayout(self)
        rotulo = QLabel(f"De <b>{origem}</b> para a planta escolhida ao lado (padrão: <b>{destino}</b>, a "
                        "imediatamente acima), nas mesmas coordenadas.")
        rotulo.setWordWrap(True)
        coluna_geral.addWidget(rotulo)
        colunas = QHBoxLayout()
        coluna_geral.addLayout(colunas)
        coluna = QVBoxLayout()
        colunas.addLayout(coluna, 1)
        destinos = QVBoxLayout()
        destinos.addWidget(QLabel("<b>Pavimento de destino</b>"))
        self.lista_destino = QListWidget()
        self.lista_destino.setObjectName("copiarDestino")
        for ident, nome in pavimentos or ():
            item = QListWidgetItem(nome)
            item.setData(Qt.ItemDataRole.UserRole, ident)
            self.lista_destino.addItem(item)
            if ident == destino_id:
                self.lista_destino.setCurrentItem(item)
        self.lista_destino.currentItemChanged.connect(lambda *_: self._atualizar())
        destinos.addWidget(self.lista_destino, 1)
        colunas.addLayout(destinos, 1)
        self.lista_destino.setVisible(bool(pavimentos))
        self.caixas: dict[str, QCheckBox] = {}
        for grupo in GRUPOS_COPIAR_PLANTA:
            caixa = QCheckBox(grupo)
            caixa.setObjectName(f"copiar_{grupo}")
            caixa.setChecked(grupo in ("Vigas", "Lajes"))
            caixa.toggled.connect(lambda *_: self._atualizar())
            self.caixas[grupo] = caixa
            coluna.addWidget(caixa)
        atalhos = QHBoxLayout()
        for texto, marcar in (("Todos", True), ("Nenhum", False)):
            b = QPushButton(texto)
            b.clicked.connect(lambda _=False, m=marcar: [c.setChecked(m) for c in self.caixas.values()])
            atalhos.addWidget(b)
        atalhos.addStretch(1)
        coluna.addLayout(atalhos)
        nota = QLabel("Os pilares não são copiados: eles continuam pelas plantas em que nascem e morrem (Dados do "
                      "pilar). Furo de viga só vai junto com a viga.")
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        coluna.addStretch(1)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("Copiar")
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        coluna_geral.addWidget(self.barra)
        self._atualizar()

    def grupos(self) -> list[str]:
        return [g for g, c in self.caixas.items() if c.isChecked()]

    def destino(self) -> str | None:
        """A planta de destino escolhida (None sem a coluna: a imediatamente acima)."""
        item = self.lista_destino.currentItem() if self.lista_destino.count() else None
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

    def _atualizar(self) -> None:
        sem_destino = self.lista_destino.count() > 0 and self.destino() is None
        ok = bool(self.grupos()) and not sem_destino
        self.barra.botao_aplicar.setEnabled(ok)
        self.barra.motivo.setText("" if ok else ("Escolha o pavimento de destino" if sem_destino
                                                 else "Escolha o que copiar"))
