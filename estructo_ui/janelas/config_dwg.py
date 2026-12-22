"""Janela da configuração do DWG (J.14d): layer, cor, tipo de linha e espessura de cada parte de cada objeto. O
padrão são as layers da fôrma do esquema de plotagem do edifício; o edifício guarda só o que muda (D-67)."""
from __future__ import annotations

import copy

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QUndoCommand
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog, QHBoxLayout, QLabel,
                               QMessageBox, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from estructo.desenho import config_dwg as cd
from estructo.desenho import esquema_plotagem as ep
from estructo_ui.janelas.tabela_caixas import TabelaCaixas

COLUNAS = ("Objeto", "Parte", "Layer", "Cor (ACI)", "Tipo de linha", "Espessura (mm)", "Nível TQS")


class SubstituirConfigDwg(QUndoCommand):
    def __init__(self, projeto, edificio, sobreposicao: dict) -> None:
        super().__init__(f"Configuração do DWG de {edificio.nome}")
        self.projeto, self.edificio = projeto, edificio
        self.antes, self.depois = copy.deepcopy(edificio.config_dwg or {}), copy.deepcopy(sobreposicao)

    def _aplicar(self, valor: dict) -> None:
        self.edificio.config_dwg = copy.deepcopy(valor)
        if hasattr(self.projeto, "registrar_alteracao"):
            self.projeto.registrar_alteracao()

    def redo(self) -> None:
        self._aplicar(self.depois)

    def undo(self) -> None:
        self._aplicar(self.antes)


class JanelaConfigDwg(QDialog):
    def __init__(self, sobreposicao: dict | None, esquema: ep.Esquema | None = None,
                 pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaConfigDwg")
        self.setWindowTitle("Configuração do DWG")
        self.resize(820, 600)
        self._esquema = esquema
        self._original = copy.deepcopy(sobreposicao or {})
        self._cfg = cd.do_edificio(self._original, esquema)
        coluna = QVBoxLayout(self)
        aviso = QLabel("Nome da layer, cor, tipo de linha e espessura de cada parte no DWG e no DXF. O padrão são as "
                       "layers da fôrma (nível e pena do estado fôrmas do esquema de plotagem); o edifício guarda só "
                       "o que muda. Várias partes podem ir para a mesma layer. Cor 256 = BYLAYER.")
        aviso.setWordWrap(True)
        coluna.addWidget(aviso)
        # JA.8c (19/12/2026): as caixas de cada linha nascem quando a linha aparece (`TabelaCaixas`)
        self.tabela = TabelaCaixas(0, len(COLUNAS), self._caixas_da_linha, self._pintar_linha)
        self.tabela.setObjectName("configDwgTabela")
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.verticalHeader().setVisible(False)
        coluna.addWidget(self.tabela, 1)
        linha = QHBoxLayout()
        for rotulo, acao in (("Importar…", self._importar_arquivo), ("Exportar…", self._exportar_arquivo),
                             ("Restaurar as layers da fôrma", self.restaurar_padrao)):
            b = QPushButton(rotulo)
            b.clicked.connect(acao)
            linha.addWidget(b)
        linha.addStretch(1)
        coluna.addLayout(linha)
        caixa = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        caixa.accepted.connect(self._aceitar)
        caixa.rejected.connect(self.reject)
        coluna.addWidget(caixa)
        self._montar()

    def _linhas(self):
        return [(o, p) for o, partes in ep.PARTES.items() for p in partes]

    def linha_da_parte(self, objeto: str, parte: str) -> int:
        return self._linhas().index((objeto, parte))

    def _caixas_da_linha(self, _i: int) -> dict:
        """As caixas de uma linha (`TabelaCaixas`, JA.8c): cor, tipo de linha, espessura e nível do TQS."""
        cor = QSpinBox()
        cor.setRange(1, cd.COR_BYLAYER)
        cor.setSpecialValueText("")
        cor.valueChanged.connect(lambda v, w=cor: self._pintar(w, v))
        tipo = QComboBox()
        tipo.addItems(sorted(set(cd.TIPOS_LINHA_DWG.values())))
        esp = QDoubleSpinBox()
        esp.setRange(0.0, cd.LINEWEIGHTS_MM[-1])
        esp.setDecimals(2)
        esp.setSingleStep(0.01)
        nivel = QSpinBox()
        nivel.setRange(0, cd.NIVEL_TQS_MAXIMO)
        nivel.setSpecialValueText("—")            # 0 = sem nível do TQS (D-340)
        nivel.setToolTip("Nível do TQS-Formas: com o LAYERST.DAT importado, dá o nome e a cor da layer")
        return {3: cor, 4: tipo, 5: esp, 6: nivel}

    def _pintar_linha(self, i: int) -> None:
        w = QTableWidget.cellWidget(self.tabela, i, 3)
        self._pintar(w, w.value())

    def _montar(self) -> None:
        t = self.tabela
        t.setRowCount(len(self._linhas()))
        for i, (objeto, parte) in enumerate(self._linhas()):
            for j, texto in ((0, objeto), (1, ep.NOMES_PARTES.get(parte, parte))):
                item = QTableWidgetItem(texto)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                t.setItem(i, j, item)
            t.setItem(i, 2, QTableWidgetItem())
        self._carregar()
        t.resizeColumnsToContents()
        t.horizontalHeader().setStretchLastSection(True)

    @staticmethod
    def _pintar(widget: QSpinBox, cor: int) -> None:
        if 1 <= cor <= 255:
            c = QColor(ep.cor_aci(cor, True))
            texto = "#000000" if c.lightness() > 128 else "#FFFFFF"
            widget.setStyleSheet(f"QSpinBox {{ background:{c.name()}; color:{texto}; }}")
        else:
            widget.setStyleSheet("")

    def _carregar(self) -> None:
        t = self.tabela
        for i, (objeto, parte) in enumerate(self._linhas()):
            c = self._cfg.layer(objeto, parte)
            t.item(i, 2).setText(c.layer)
            for j, v in ((3, c.cor), (4, c.tipo_linha), (5, c.espessura_mm), (6, c.nivel_tqs)):
                t.definir(i, j, v)
            if t.criada(i):
                self._pintar_linha(i)

    def configuracao(self) -> cd.ConfigDwg:
        """A configuração como está na tabela; ConfigDwgInvalida com os nomes de layer inválidos."""
        t = self.tabela
        dados = {"partes": {}}
        for i, (objeto, parte) in enumerate(self._linhas()):
            dados["partes"].setdefault(objeto, {})[parte] = {
                "layer": t.item(i, 2).text().strip(), "cor": t.valor(i, 3),
                "tipo_linha": t.valor(i, 4), "espessura_mm": round(t.valor(i, 5), 3),
                "nivel_tqs": t.valor(i, 6)}
        return cd.aplicar_sobre(cd.padrao(self._esquema), dados)

    def sobreposicao(self) -> dict:
        return cd.diferencas(cd.padrao(self._esquema), self.configuracao())

    def alterado(self) -> bool:
        return self.sobreposicao() != self._original

    def definir_sobreposicao(self, sobreposicao: dict) -> None:
        self._cfg = cd.do_edificio(sobreposicao, self._esquema)
        self._carregar()

    def restaurar_padrao(self) -> None:
        self.definir_sobreposicao({})

    def importar(self, caminho) -> bool:
        try:
            self.definir_sobreposicao(cd.importar(caminho, self._esquema))
        except cd.ConfigDwgInvalida as erro:
            self._avisar("Importar configuração do DWG", "\n".join(erro.erros[:10]))
            return False
        return True

    def exportar(self, caminho):
        try:
            return cd.exportar(self.configuracao(), caminho)
        except (cd.ConfigDwgInvalida, OSError) as erro:
            self._avisar("Exportar configuração do DWG", str(erro))
            return None

    def _avisar(self, titulo: str, texto: str) -> None:
        QMessageBox.warning(self, titulo, texto)

    def pedir_arquivo(self, salvar: bool) -> str:
        """Gancho dos testes: o caminho escolhido (vazio = cancelado)."""
        filtro = f"Configuração do DWG (*{cd.EXTENSAO} *{cd.EXTENSAO.lower()})"
        if salvar:
            return QFileDialog.getSaveFileName(self, "Exportar configuração do DWG", f"dwg{cd.EXTENSAO}", filtro)[0]
        return QFileDialog.getOpenFileName(self, "Importar configuração do DWG", "", filtro)[0]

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
            self.configuracao()
        except cd.ConfigDwgInvalida as erro:
            self._avisar("Configuração do DWG", "\n".join(erro.erros[:10]))
            return
        self.accept()
