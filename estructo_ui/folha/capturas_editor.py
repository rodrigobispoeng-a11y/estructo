"""Capturas no editor de armaduras (pedido do Eng. Rodrigo, 23/11/2026: «ortogonal e snaps iguais ao modelador»): os
mesmos modos, ícones e botões da barra de estado do modelador, a lista com todos os modos, a caixa de configuração e
o Ortogonal (F8/F10). O estado é o mesmo do modelador: o editor parte dos modos ligados na janela principal e, ao
mudar, grava neles (`definir_capturas`), como uma barra de estado só."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QHBoxLayout, QMenu, QToolButton

from estructo_ui.capturas_comuns import CAPTURAS_NA_BARRA, CAPTURAS_PADRAO, ICONES_CAPTURA, NOMES_CAPTURA
from estructo_ui.tema.qt import icone


class CapturasEditor:
    """Mixin da janela do editor (`vista` já existe). `principal`: a janela principal (dona dos modos), ou None."""

    def _principal_das_capturas(self):
        p = self.parent()
        while p is not None and not hasattr(p, "_snaps_das_capturas"):
            p = p.parent()
        return p

    def montar_capturas(self, linha: QHBoxLayout) -> None:
        principal = self._principal_das_capturas()
        ligadas = set(principal._snaps_das_capturas()) if principal is not None else set(CAPTURAS_PADRAO)
        if principal is not None:
            self.vista.raio_snap_px = principal.raio_de_captura()
        self.capturas: dict[str, QAction] = {}
        self.botoes_captura: dict[str, QToolButton] = {}
        for nome in ICONES_CAPTURA:
            acao = QAction(icone(ICONES_CAPTURA[nome]), NOMES_CAPTURA[nome], self)
            acao.setCheckable(True)
            acao.setChecked(nome in ligadas)
            acao.setToolTip(f"{NOMES_CAPTURA[nome]} (captura)")
            acao.toggled.connect(lambda _v: self._capturas_do_editor_mudaram())
            self.capturas[nome] = acao
            if nome in CAPTURAS_NA_BARRA:
                b = QToolButton()
                b.setDefaultAction(acao)
                b.setIconSize(QSize(16, 16))
                b.setAutoRaise(True)
                b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
                b.setObjectName(f"captura_{ICONES_CAPTURA[nome]}")
                linha.addWidget(b)
                self.botoes_captura[nome] = b
        self.menu_capturas = QMenu("Modos de captura", self)
        self.menu_capturas.setObjectName("menuCapturasEditor")
        for acao in self.capturas.values():
            self.menu_capturas.addAction(acao)
        self.menu_capturas.addSeparator()
        configurar = self.menu_capturas.addAction("Configurar capturas…")
        configurar.triggered.connect(lambda: self.configurar_capturas())
        lista = QToolButton()
        lista.setObjectName("listaCapturasEditor")
        lista.setArrowType(Qt.ArrowType.UpArrow)
        lista.setAutoRaise(True)
        lista.setToolTip("Modos de captura")
        lista.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        lista.setMenu(self.menu_capturas)
        linha.addWidget(lista)
        self.vista.definir_snaps(ligadas)
        self.vista.snapsMudaram.connect(self._snaps_da_vista)

    def snaps_do_editor(self) -> set[str]:
        return {n for n, a in self.capturas.items() if a.isChecked()}

    def _capturas_do_editor_mudaram(self) -> None:
        if getattr(self, "_sincronizando_capturas", False):
            return
        ligadas = self.snaps_do_editor()
        self.vista.definir_snaps(ligadas)
        principal = self._principal_das_capturas()
        if principal is not None and hasattr(principal, "definir_capturas"):
            principal.definir_capturas(ligadas)            # o mesmo estado do modelador

    def _snaps_da_vista(self, ligados) -> None:
        """F8/F10 na vista: os botões acompanham."""
        self._sincronizando_capturas = True
        try:
            for nome, acao in self.capturas.items():
                acao.setChecked(nome in ligados)
        finally:
            self._sincronizando_capturas = False
        self._capturas_do_editor_mudaram()

    def abrir_janela_capturas(self, janela) -> bool:
        """Gancho dos testes."""
        return bool(janela.exec())

    def configurar_capturas(self) -> None:
        from estructo_ui.janelas.capturas import JanelaCapturas
        janela = JanelaCapturas(ICONES_CAPTURA, self.snaps_do_editor(), self.vista.raio_snap_px, self)
        if not self.abrir_janela_capturas(janela):
            return
        self._sincronizando_capturas = True
        try:
            for nome, acao in self.capturas.items():
                acao.setChecked(nome in janela.ligadas())
        finally:
            self._sincronizando_capturas = False
        self.vista.raio_snap_px = janela.raio_px()
        ligadas = self.snaps_do_editor()
        self.vista.definir_snaps(ligadas)
        principal = self._principal_das_capturas()
        if principal is not None and hasattr(principal, "definir_capturas"):
            principal.definir_capturas(ligadas, janela.raio_px())
