"""Emitir (P.7l, DOC-19 e DOC-23): as folhas do edifício a emitir, os formatos (só DXF e PDF: decisão do Eng. Rodrigo de
14/11/2026, ADR-0013; a folha de fôrmas sai como a planta do pavimento), a pasta e a opção «Emitir sem gerar revisão», desligada por padrão e com aviso em vermelho. A emissão em si
é `estructo.desenho.emitir`; a janela principal grava a lista de folhas nova."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from estructo.desenho.emitir import AVISO_SEM_REVISAO, e_de_planta
from estructo.modelo.emissao import ATUALIZAR, EMITIDA, ROTULO_ATUALIZAR, e_memorial
from estructo_ui.janelas.tabela_de_folhas import TabelaDeFolhas

COLUNAS = ("Folha", "Conteúdo", "Status", "Revisão", "Sai como")
VERMELHO = "#C62828"


class JanelaEmitir(QDialog):
    def __init__(self, projeto, edificio, pasta: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("janelaEmitir")
        self.setWindowTitle(f"Emitir — {edificio.nome}")
        self.resize(860, 520)
        self.projeto, self.edificio = projeto, edificio
        coluna = QVBoxLayout(self)
        # R.1b: grupos sem aceite do engenheiro no último processamento; avisa, não bloqueia (cartão de 28/11/2026)
        from estructo import resultados_grupos as rgp
        texto = rgp.aviso_de_emissao(getattr(edificio, "processamento", None))
        self.aviso_conferencia = QLabel(
            f"⚠ {texto} <a href='relatorios'>Abrir os Relatórios</a>" if texto else "")
        self.aviso_conferencia.setObjectName("avisoNaoConferidos")
        self.aviso_conferencia.setWordWrap(True)
        self.aviso_conferencia.setTextFormat(Qt.TextFormat.RichText)
        self.aviso_conferencia.setStyleSheet("color: #B26A00; padding: 6px 8px; background: #FFF6E5; "
                                             "border: 1px solid #F0D29A; border-radius: 4px;")
        self.aviso_conferencia.linkActivated.connect(self._abrir_relatorios)
        self.aviso_conferencia.setVisible(bool(texto))
        coluna.addWidget(self.aviso_conferencia)
        coluna.addWidget(QLabel("Folhas a emitir (as que não estão emitidas em dia vêm marcadas):"))
        self.tabela = TabelaDeFolhas(len(edificio.folhas), len(COLUNAS), edificio)      # LF.1: elementos por folha
        self.tabela.setObjectName("tabelaEmitir")
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.verticalHeader().hide()
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        for r, f in enumerate(edificio.folhas):
            status = f"● {ROTULO_ATUALIZAR}" if f.status == ATUALIZAR else f.status
            saida = ("Memorial em PDF" if e_memorial(f) else "Planta do pavimento" if e_de_planta(edificio, f)
                     else "Folha")
            for k, texto in enumerate((f.titulo, f.conteudo, status, f.rotulo_revisao, saida)):
                item = QTableWidgetItem(texto)
                if k == 0:
                    item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                    item.setCheckState(Qt.CheckState.Unchecked if f.status == EMITIDA else Qt.CheckState.Checked)
                    item.setData(Qt.ItemDataRole.UserRole, f.id)
                if f.status == ATUALIZAR:
                    item.setForeground(Qt.GlobalColor.red)
                self.tabela.setItem(r, k, item)
            self.tabela.por_folha(r, f)
        self.tabela.resizeColumnsToContents()
        self.tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        coluna.addWidget(self.tabela, 1)
        # P.7p: emitir em lote pela lista — marcar todas ou só as pendentes (as que não estão emitidas em dia)
        lote = QHBoxLayout()
        self.todas, self.pendentes = QPushButton("Marcar todas"), QPushButton("Só as pendentes")
        self.todas.setObjectName("emitirTodas")
        self.pendentes.setObjectName("emitirPendentes")
        self.todas.clicked.connect(lambda: self._marcar(lambda f: True))
        self.pendentes.clicked.connect(lambda: self._marcar(lambda f: f.status != EMITIDA))
        lote.addWidget(self.todas)
        lote.addWidget(self.pendentes)
        lote.addWidget(self.tabela.botao_todas)
        lote.addStretch(1)
        coluna.addLayout(lote)
        formatos = QHBoxLayout()
        formatos.addWidget(QLabel("Formatos:"))
        self.dxf, self.pdf = QCheckBox("DXF"), QCheckBox("PDF")
        self.dxf.setObjectName("formatoDxf")
        self.pdf.setObjectName("formatoPdf")
        for c in (self.dxf, self.pdf):
            c.setChecked(True)
            formatos.addWidget(c)
        formatos.addStretch(1)
        coluna.addLayout(formatos)
        linha = QHBoxLayout()
        linha.addWidget(QLabel("Pasta:"))
        self.pasta = QLineEdit(pasta)
        self.pasta.setObjectName("pastaEmitir")
        linha.addWidget(self.pasta, 1)
        escolher = QPushButton("Escolher…")
        escolher.clicked.connect(self._escolher_pasta)
        linha.addWidget(escolher)
        coluna.addLayout(linha)
        self.subpasta = QCheckBox("Cada emissão numa pasta própria («Emissão aaaa-mm-dd»)")
        self.subpasta.setObjectName("emitirSubpasta")
        self.subpasta.setChecked(bool(getattr(projeto.criterios_pranchas, "pasta_por_emissao", True)))
        coluna.addWidget(self.subpasta)
        self.sem_revisao = QCheckBox("Emitir sem gerar revisão")
        self.sem_revisao.setObjectName("emitirSemRevisao")
        coluna.addWidget(self.sem_revisao)
        self.aviso = QLabel(AVISO_SEM_REVISAO)
        self.aviso.setObjectName("avisoSemRevisao")
        self.aviso.setWordWrap(True)
        self.aviso.setStyleSheet(f"color:{VERMELHO}; font-weight:600;")
        self.aviso.hide()
        coluna.addWidget(self.aviso)
        self.botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.botoes.button(QDialogButtonBox.StandardButton.Ok).setText("Emitir")
        self.botoes.accepted.connect(self.accept)
        self.botoes.rejected.connect(self.reject)
        coluna.addWidget(self.botoes)
        self.sem_revisao.toggled.connect(self.aviso.setVisible)
        for sinal in (self.dxf.toggled, self.pdf.toggled, self.pasta.textChanged, self.tabela.itemChanged):
            sinal.connect(lambda *_: self._atualizar_ok())
        self._atualizar_ok()

    def pedido_da_ia(self, folha_ids, formatos, cliente: str) -> None:
        """M.4b (D-872): a IA pediu a emissão; a janela abre com as folhas e os formatos dela marcados e um aviso no
        topo. Só o engenheiro emite (o botão Emitir)."""
        ids = set(folha_ids)
        self._marcar(lambda f: f.id in ids)
        self.dxf.setChecked("dxf" in formatos)
        self.pdf.setChecked("pdf" in formatos)
        aviso = QLabel(f"Pedido da IA ({cliente}): confira as folhas, os formatos e a pasta; nada é emitido sem o "
                       "seu Emitir.")
        aviso.setObjectName("pedidoIA")
        aviso.setWordWrap(True)
        aviso.setStyleSheet(f"color: {VERMELHO}; font-weight: bold;")
        self.layout().insertWidget(0, aviso)

    def _marcar(self, criterio) -> None:
        folhas = {f.id: f for f in self.edificio.folhas}
        for r in self.tabela.linhas_de_folhas():
            item = self.tabela.item(r, 0)
            f = folhas.get(item.data(Qt.ItemDataRole.UserRole))
            item.setCheckState(Qt.CheckState.Checked if f is not None and criterio(f) else Qt.CheckState.Unchecked)

    def _abrir_relatorios(self, _link: str = "") -> None:
        principal = self.parent()
        if principal is not None and hasattr(principal, "mostrar_relatorios"):
            principal.mostrar_relatorios()

    def _escolher_pasta(self) -> None:
        pasta = QFileDialog.getExistingDirectory(self, "Pasta da emissão", self.pasta.text())
        if pasta:
            self.pasta.setText(pasta)

    def escolhidas(self) -> list[str]:
        return [self.tabela.item(r, 0).data(Qt.ItemDataRole.UserRole) for r in self.tabela.linhas_de_folhas()
                if self.tabela.item(r, 0).checkState() == Qt.CheckState.Checked]

    def formatos(self) -> list[str]:
        return [f for f, c in (("dxf", self.dxf), ("pdf", self.pdf)) if c.isChecked()]

    def _atualizar_ok(self) -> None:
        self.botoes.button(QDialogButtonBox.StandardButton.Ok).setEnabled(
            bool(self.escolhidas() and self.formatos() and self.pasta.text().strip()))
