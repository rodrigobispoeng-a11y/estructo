"""Janela do esquema de plotagem (J.14c, pedido do Eng. Rodrigo de 11/11/2026 00h57, respostas de 01h06).

Os três estados (modelador, verificação e fôrmas) ficam na mesma janela: para cada parte de cada objeto, visível, nível
(cor de 1 a 255), hachura (nível e transparência), estilo de linha e espessura na tela. A aba Conversão é a tabela
nível → pena impressa, que só vale no estado fôrmas (Ctrl+P). Exportar grava o esquema completo num .LAYER; importar
lê um .LAYER (completo ou parcial). O que sai da janela é a sobreposição do edifício: só o que difere do padrão
(D-64)."""
from __future__ import annotations

import copy

from PySide6.QtGui import QColor, QUndoCommand
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog, QHBoxLayout, QLabel,
                               QMessageBox, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QTabWidget,
                               QVBoxLayout, QWidget)
from PySide6.QtCore import Qt

from estructo.desenho import esquema_plotagem as ep

COLUNAS_PARTES = ("Objeto", "Parte", "Visível", "Nível", "Hachura", "Transparência (%)", "Estilo de linha",
                  "Espessura (px)", "Padrão da hachura")
COLUNAS_CONVERSAO = ("Nível", "Cor na tela", "Cor impressa", "Espessura impressa (mm)")


class SubstituirEsquemaPlotagem(QUndoCommand):
    """Troca a sobreposição do esquema do edifício (pilha das configurações, como os estilos da planta)."""

    def __init__(self, projeto, edificio, sobreposicao: dict) -> None:
        super().__init__(f"Esquema de plotagem de {edificio.nome}")
        self.projeto, self.edificio = projeto, edificio
        self.antes, self.depois = copy.deepcopy(edificio.esquema_plotagem or {}), copy.deepcopy(sobreposicao)

    def _aplicar(self, valor: dict) -> None:
        self.edificio.esquema_plotagem = copy.deepcopy(valor)
        if hasattr(self.projeto, "registrar_alteracao"):
            self.projeto.registrar_alteracao()

    def redo(self) -> None:
        self._aplicar(self.depois)

    def undo(self) -> None:
        self._aplicar(self.antes)


def _amostra(nivel: int) -> QColor:
    return QColor(ep.cor_aci(nivel, True))


class JanelaEsquemaPlotagem(QDialog):
    def __init__(self, sobreposicao: dict | None, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaEsquemaPlotagem")
        self.setWindowTitle("Esquema de plotagem")
        self.resize(900, 620)
        self._original = copy.deepcopy(sobreposicao or {})
        self._esquema = ep.do_edificio(self._original)
        self._estado = ep.ESTADOS[0]
        coluna = QVBoxLayout(self)
        aviso = QLabel("Cada parte tem nível (cor de 1 a 255), hachura, estilo de linha e espessura em cada estado. "
                       "A conversão nível → pena impressa só vale nas fôrmas (Ctrl+P). O edifício guarda só o que "
                       "difere do padrão do programa.")
        aviso.setWordWrap(True)
        coluna.addWidget(aviso)
        topo = QHBoxLayout()
        topo.addWidget(QLabel("Estado:"))
        self.estado = QComboBox()
        self.estado.setObjectName("esquemaEstado")
        for e in ep.ESTADOS:
            self.estado.addItem(ep.NOMES_ESTADOS[e], e)
        self.estado.currentIndexChanged.connect(self._trocar_estado)
        topo.addWidget(self.estado)
        topo.addStretch(1)
        coluna.addLayout(topo)
        self.abas = QTabWidget()
        self.tabela_partes = QTableWidget(0, len(COLUNAS_PARTES))
        self.tabela_partes.setObjectName("esquemaPartes")
        self.tabela_partes.setHorizontalHeaderLabels(COLUNAS_PARTES)
        self.tabela_partes.verticalHeader().setVisible(False)
        self.abas.addTab(self.tabela_partes, "Partes dos objetos")
        # JA.5 (15/12/2026): as 255 linhas da conversão (uma caixa de número cada) nascem quando a aba é mostrada ou
        # a tabela é lida; até lá a conversão do esquema fica como veio (Esquema de plotagem ~0,6 s na OBRA-7)
        self._tabela_conversao = QTableWidget(0, len(COLUNAS_CONVERSAO))
        self._tabela_conversao.setObjectName("esquemaConversao")
        self._tabela_conversao.setHorizontalHeaderLabels(COLUNAS_CONVERSAO)
        self._tabela_conversao.verticalHeader().setVisible(False)
        self._conversao_montada = False
        self.abas.addTab(self._tabela_conversao, "Conversão nível → pena (fôrmas)")
        self.abas.currentChanged.connect(lambda i: i == 1 and self.tabela_conversao)
        coluna.addWidget(self.abas, 1)
        botoes_arquivo = QHBoxLayout()
        self.botao_importar = QPushButton("Importar .LAYER…")
        self.botao_exportar = QPushButton("Exportar .LAYER…")
        self.botao_padrao = QPushButton("Restaurar o padrão")
        self.botao_importar.clicked.connect(self._importar_arquivo)
        self.botao_exportar.clicked.connect(self._exportar_arquivo)
        self.botao_padrao.clicked.connect(self.restaurar_padrao)
        for b in (self.botao_importar, self.botao_exportar, self.botao_padrao):
            botoes_arquivo.addWidget(b)
        botoes_arquivo.addStretch(1)
        coluna.addLayout(botoes_arquivo)
        caixa = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        caixa.accepted.connect(self._aceitar)
        caixa.rejected.connect(self.reject)
        coluna.addWidget(caixa)
        self._montar_partes()

    @property
    def tabela_conversao(self) -> QTableWidget:
        """A tabela da conversão, montada no primeiro uso (JA.5)."""
        if not self._conversao_montada:
            self._conversao_montada = True
            self._montar_conversao()
        return self._tabela_conversao

    # --- partes ------------------------------------------------------------------------------------------------
    def _linhas(self):
        return [(o, p, tipo) for o, partes in ep.PARTES.items() for p, tipo in partes.items()]

    def _montar_partes(self) -> None:
        linhas = self._linhas()
        t = self.tabela_partes
        t.setRowCount(len(linhas))
        for i, (objeto, parte, tipo) in enumerate(linhas):
            for j, texto in ((0, objeto), (1, ep.NOMES_PARTES.get(parte, parte))):
                item = QTableWidgetItem(texto)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                t.setItem(i, j, item)
            visivel = QTableWidgetItem()
            visivel.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            t.setItem(i, 2, visivel)
            nivel = QSpinBox()
            nivel.setRange(*ep.NIVEIS)
            nivel.valueChanged.connect(lambda v, w=nivel: self._pintar(w, v))
            t.setCellWidget(i, 3, nivel)
            hachura = QSpinBox()
            hachura.setRange(0, ep.NIVEIS[1])
            hachura.setSpecialValueText("sem")
            hachura.valueChanged.connect(lambda v, w=hachura: self._pintar(w, v))
            t.setCellWidget(i, 4, hachura)
            transp = QSpinBox()
            transp.setRange(0, 100)
            t.setCellWidget(i, 5, transp)
            estilo = QComboBox()
            estilo.addItems(ep.TIPOS_LINHA)
            t.setCellWidget(i, 6, estilo)
            espessura = QSpinBox()
            espessura.setRange(*ep.ESPESSURA_TELA_PX)
            t.setCellWidget(i, 7, espessura)
            padrao = QComboBox()                    # 11/11/2026 09h12: padrão da hachura (o desnível, por exemplo)
            padrao.addItems(ep.PADROES_HACHURA)
            t.setCellWidget(i, 8, padrao)
            if tipo == "texto":                     # texto: só visível e nível
                for w in (hachura, transp, estilo, espessura, padrao):
                    w.setEnabled(False)
            elif tipo == "linha" or not parte.startswith("desnivel_"):
                padrao.setEnabled(False)            # o padrão só vale, por ora, na hachura de desnível (D-70)
        self._carregar_partes()
        t.resizeColumnsToContents()

    @staticmethod
    def _pintar(widget: QSpinBox, nivel: int) -> None:
        if nivel:
            cor = _amostra(nivel)
            texto = "#000000" if cor.lightness() > 128 else "#FFFFFF"
            widget.setStyleSheet(f"QSpinBox {{ background:{cor.name()}; color:{texto}; }}")
        else:
            widget.setStyleSheet("")

    def _carregar_partes(self) -> None:
        t = self.tabela_partes
        for i, (objeto, parte, _tipo) in enumerate(self._linhas()):
            p = self._esquema.propriedades(objeto, parte, self._estado)
            t.item(i, 2).setCheckState(Qt.CheckState.Checked if p.visivel else Qt.CheckState.Unchecked)
            t.cellWidget(i, 3).setValue(p.nivel)
            t.cellWidget(i, 4).setValue(p.hachura_nivel)
            t.cellWidget(i, 5).setValue(p.hachura_transparencia)
            t.cellWidget(i, 6).setCurrentText(p.estilo_linha)
            t.cellWidget(i, 7).setValue(p.espessura_px)
            t.cellWidget(i, 8).setCurrentText(p.hachura_padrao)

    def _ler_partes(self) -> None:
        t = self.tabela_partes
        for i, (objeto, parte, _tipo) in enumerate(self._linhas()):
            p = self._esquema.partes[objeto][parte][self._estado]
            p.visivel = t.item(i, 2).checkState() == Qt.CheckState.Checked
            p.nivel = t.cellWidget(i, 3).value()
            p.hachura_nivel = t.cellWidget(i, 4).value()
            p.hachura_transparencia = t.cellWidget(i, 5).value()
            p.estilo_linha = t.cellWidget(i, 6).currentText()
            p.espessura_px = t.cellWidget(i, 7).value()
            p.hachura_padrao = t.cellWidget(i, 8).currentText()

    def _trocar_estado(self, _indice: int) -> None:
        self._ler_partes()
        self._estado = self.estado.currentData()
        self._carregar_partes()

    def linha_da_parte(self, objeto: str, parte: str) -> int:
        return next(i for i, (o, p, _t) in enumerate(self._linhas()) if (o, p) == (objeto, parte))

    # --- conversão ---------------------------------------------------------------------------------------------
    def _montar_conversao(self) -> None:
        t = self._tabela_conversao
        t.setRowCount(ep.NIVEIS[1])
        for i, nivel in enumerate(range(ep.NIVEIS[0], ep.NIVEIS[1] + 1)):
            item = QTableWidgetItem(str(nivel))
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            t.setItem(i, 0, item)
            amostra = QTableWidgetItem("")
            amostra.setFlags(amostra.flags() & ~Qt.ItemFlag.ItemIsEditable)
            amostra.setBackground(_amostra(nivel))
            t.setItem(i, 1, amostra)
            t.setItem(i, 2, QTableWidgetItem())
            espessura = QDoubleSpinBox()
            espessura.setRange(*ep.ESPESSURA_IMPRESSA_MM)
            espessura.setDecimals(2)
            espessura.setSingleStep(0.01)
            t.setCellWidget(i, 3, espessura)
        self._carregar_conversao()
        t.resizeColumnsToContents()
        t.horizontalHeader().setStretchLastSection(True)

    def _carregar_conversao(self) -> None:
        if not self._conversao_montada:                     # monta já com o esquema da vez (JA.5)
            return
        t = self._tabela_conversao
        for i, nivel in enumerate(range(ep.NIVEIS[0], ep.NIVEIS[1] + 1)):
            pena = self._esquema.pena_impressa(nivel)
            t.item(i, 2).setText(pena.cor)
            t.item(i, 2).setBackground(QColor(pena.cor))
            t.item(i, 2).setForeground(QColor("#FFFFFF" if QColor(pena.cor).lightness() < 128 else "#000000"))
            t.cellWidget(i, 3).setValue(pena.espessura_mm)

    def _ler_conversao(self) -> list[str]:
        erros = []
        if not self._conversao_montada:                     # não mostrada: a conversão do esquema não mudou (JA.5)
            return erros
        t = self._tabela_conversao
        for i, nivel in enumerate(range(ep.NIVEIS[0], ep.NIVEIS[1] + 1)):
            cor = t.item(i, 2).text().strip().upper()
            if not ep._cor_valida(cor):
                erros.append(f"nível {nivel}: cor impressa {cor!r} (use #RRGGBB)")
                continue
            self._esquema.conversao[nivel] = ep.Conversao(cor, round(t.cellWidget(i, 3).value(), 3))
        return erros

    # --- resultado, arquivos -----------------------------------------------------------------------------------
    def esquema(self) -> ep.Esquema:
        """O esquema como está na janela (lê as tabelas); ValueError com as cores inválidas."""
        self._ler_partes()
        erros = self._ler_conversao()
        if erros:
            raise ValueError("; ".join(erros))
        return copy.deepcopy(self._esquema)

    def sobreposicao(self) -> dict:
        """O que o edifício grava: só o que difere do padrão do programa."""
        return ep.diferencas(ep.padrao(), self.esquema())

    def alterado(self) -> bool:
        return self.sobreposicao() != self._original

    def definir_sobreposicao(self, sobreposicao: dict) -> None:
        self._esquema = ep.do_edificio(sobreposicao)
        self._carregar_partes()
        self._carregar_conversao()

    def restaurar_padrao(self) -> None:
        self.definir_sobreposicao({})

    def importar(self, caminho) -> bool:
        try:
            self.definir_sobreposicao(ep.importar(caminho))
        except ep.EsquemaInvalido as erro:
            self._avisar("Importar .LAYER", "\n".join(erro.erros[:10]))
            return False
        return True

    def exportar(self, caminho):
        try:
            return ep.exportar(self.esquema(), caminho)
        except (ValueError, OSError) as erro:
            self._avisar("Exportar .LAYER", str(erro))
            return None

    def _avisar(self, titulo: str, texto: str) -> None:
        QMessageBox.warning(self, titulo, texto)

    def pedir_arquivo(self, salvar: bool) -> str:
        """Gancho dos testes: o caminho escolhido (vazio = cancelado)."""
        filtro = "Esquema de plotagem (*.LAYER *.layer)"
        if salvar:
            return QFileDialog.getSaveFileName(self, "Exportar esquema de plotagem", "esquema.LAYER", filtro)[0]
        return QFileDialog.getOpenFileName(self, "Importar esquema de plotagem", "", filtro)[0]

    def _importar_arquivo(self) -> None:
        caminho = self.pedir_arquivo(False)
        if caminho:
            self.importar(caminho)

    def _exportar_arquivo(self) -> None:
        caminho = self.pedir_arquivo(True)
        if caminho:
            self.exportar(caminho)

    def _aceitar(self) -> None:
        try:
            self.esquema()
        except ValueError as erro:
            self._avisar("Esquema de plotagem", str(erro))
            return
        self.accept()
