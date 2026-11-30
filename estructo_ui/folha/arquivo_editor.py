"""Menu Arquivo do editor de armaduras (pedido do Eng. Rodrigo, 23/11/2026): Novo, Abrir, Fechar, Salvar, Salvar como,
Exportar DXF e Exportar PDF. As regras (formato, níveis, pavimento e pasta) ficam em `estructo.desenho.arquivo_editor`;
aqui só as caixas de diálogo e o mixin da janela. A gravação no projeto é da janela principal (comando com desfazer):
a janela do editor devolve o pedido (`novo_pedido`, `abrir_pedido`, `salvar_pedido`, `salvar_como_pedido`,
`reabrir_pedido`) e fecha, como o seletor de plantas."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QLineEdit,
    QMenuBar,
    QMessageBox,
    QSpinBox,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from estructo.desenho import arquivo_editor as ae

SIM, NAO, CANCELAR = "sim", "nao", "cancelar"


class DialogoNovo(QDialog):
    """Formato (o conjunto de ferramentas), nome e escala do desenho novo."""

    def __init__(self, parent=None, formato: str = "Viga") -> None:
        super().__init__(parent)
        self.setObjectName("dialogoNovoDesenho")
        self.setWindowTitle("Novo desenho")
        forma = QFormLayout(self)
        self.formato = QComboBox()
        self.formato.setObjectName("formatoDesenho")
        self.formato.addItems(list(ae.FORMATOS))
        self.formato.setCurrentText(formato)
        self.formato.setToolTip("Cada formato tem o seu conjunto de ferramentas no editor")
        self.nome = QLineEdit()
        self.nome.setObjectName("nomeDesenhoNovo")
        self.escala = QSpinBox()
        self.escala.setRange(1, 1000)
        self.escala.setPrefix("1:")
        self.formato.currentTextChanged.connect(lambda f: self.escala.setValue(ae.ESCALA_DO_FORMATO.get(f, 50)))
        self.escala.setValue(ae.ESCALA_DO_FORMATO.get(formato, 50))
        forma.addRow("Formato", self.formato)
        forma.addRow("Nome", self.nome)
        forma.addRow("Escala", self.escala)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        forma.addRow(botoes)

    def valores(self) -> tuple[str, str, int]:
        return self.formato.currentText(), self.nome.text(), self.escala.value()


class DialogoDestino(QDialog):
    """Nome, pavimento e pasta da árvore onde o desenho é salvo."""

    def __init__(self, edificio, doc, parent=None, titulo: str = "Salvar desenho") -> None:
        super().__init__(parent)
        self.setObjectName("dialogoDestinoDesenho")
        self.setWindowTitle(titulo)
        forma = QFormLayout(self)
        self.nome = QLineEdit(doc.nome)
        self.nome.setObjectName("nomeDestino")
        self.pavimento = QComboBox()
        self.pavimento.setObjectName("pavimentoDestino")
        self.pavimento.addItem("Edifício (sem pavimento)", "")
        for p in sorted(getattr(edificio, "pavimentos", []) or [], key=lambda p: -p.cota):
            self.pavimento.addItem(p.nome, p.id)
        self.pavimento.setCurrentIndex(max(0, self.pavimento.findData(doc.pavimento_id)))
        self.pasta = QComboBox()
        self.pasta.setObjectName("pastaDestino")
        for chave, rotulo in ae.PASTAS.items():
            self.pasta.addItem(rotulo, chave)
        self.pasta.setCurrentIndex(max(0, self.pasta.findData(ae.pasta_fixa(doc) or getattr(doc, "pasta", "")
                                                              or ae.pasta_padrao(doc.tipo))))
        if ae.pasta_fixa(doc):                     # arrimos e contenções: sempre Contenções (23/11/2026)
            self.pasta.setEnabled(False)
            self.pasta.setToolTip("Detalhes de arrimos e contenções ficam sempre na pasta Contenções")
        self.pasta.currentIndexChanged.connect(lambda _i: self._pavimento_da_pasta())
        forma.addRow("Nome", self.nome)
        forma.addRow("Pasta", self.pasta)
        forma.addRow("Pavimento", self.pavimento)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        forma.addRow(botoes)
        self._pavimento_da_pasta()

    def _pavimento_da_pasta(self) -> None:
        """Pilares, fundações e contenções ficam nas pastas do edifício: o pavimento não vale."""
        do_edificio = ae.pasta_do_edificio(self.pasta.currentData())
        self.pavimento.setEnabled(not do_edificio)
        if do_edificio:
            self.pavimento.setCurrentIndex(0)

    def valores(self) -> dict:
        return {"nome": self.nome.text(), "pavimento_id": self.pavimento.currentData() or "",
                "pasta": self.pasta.currentData()}


class DialogoAbrir(QDialog):
    """Os desenhos do edifício por pavimento e pasta."""

    def __init__(self, edificio, parent=None, atual: str = "") -> None:
        super().__init__(parent)
        self.setObjectName("dialogoAbrirDesenho")
        self.setWindowTitle("Abrir desenho")
        self.resize(520, 480)
        coluna = QVBoxLayout(self)
        self.lista = QTreeWidget()
        self.lista.setObjectName("listaDesenhos")
        self.lista.setHeaderLabels(["Desenho", "Pasta", "Pavimento"])
        for ident, nome, pav, pasta in ae.documentos_para_abrir(edificio):
            item = QTreeWidgetItem([nome, pasta, pav])
            item.setData(0, 256, ident)
            self.lista.addTopLevelItem(item)
            if ident == atual:
                item.setDisabled(True)                       # o desenho aberto já está na janela
        self.lista.itemDoubleClicked.connect(lambda *_: self.accept())
        coluna.addWidget(self.lista)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Open | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        coluna.addWidget(botoes)

    def escolhido(self) -> str | None:
        item = self.lista.currentItem()
        return item.data(0, 256) if item is not None and not item.isDisabled() else None


class ArquivoEditor:
    """Mixin da janela do editor: o menu Arquivo. A janela tem `vista`, `original`, `edificio`, `rascunho` e
    `mensagem`; `accept()` devolve o pedido à janela principal."""

    def montar_menu_arquivo(self, coluna) -> QMenuBar:
        self.novo_pedido = self.abrir_pedido = self.salvar_pedido = self.salvar_como_pedido = None
        self.reabrir_pedido = False
        self.descartar_pedido = False
        barra = QMenuBar(self)
        barra.setObjectName("menuEditorArmaduras")
        menu = barra.addMenu("&Arquivo")
        menu.setObjectName("menuArquivo")
        self.acoes_arquivo = {}
        for item in (
                ("novo", "Novo…", "Ctrl+N", self.arquivo_novo),
                ("abrir", "Abrir…", "Ctrl+O", self.arquivo_abrir),
                ("fechar", "Fechar", "Ctrl+F4", self.arquivo_fechar),
                None,
                ("salvar", "Salvar", "Ctrl+S", self.arquivo_salvar),
                ("salvar_como", "Salvar como…", "Ctrl+Shift+S", self.arquivo_salvar_como),
                None,
                ("exportar_dxf", "Exportar em DXF…", "", self.arquivo_exportar_dxf),
                ("exportar_pdf", "Exportar em PDF…", "", self.arquivo_exportar_pdf)):
            if item is None:
                menu.addSeparator()
                continue
            chave, rotulo, atalho, acao = item
            a = menu.addAction(rotulo)
            a.setObjectName(f"arquivo_{chave}")
            if atalho:
                a.setShortcut(atalho)
            a.triggered.connect(lambda _c=False, f=acao: f())
            self.acoes_arquivo[chave] = a
        self.acoes_arquivo["abrir"].setEnabled(self.edificio is not None)
        coluna.setMenuBar(barra)
        return barra

    # --- perguntas (os testes trocam) ---------------------------------------------------------------------------
    def perguntar_salvar_mudancas(self) -> str:
        r = QMessageBox.question(self, "Editor de armaduras", f"Salvar as mudanças em «{self.vista.doc.nome}»?",
                                 QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                                 | QMessageBox.StandardButton.Cancel)
        return {QMessageBox.StandardButton.Yes: SIM, QMessageBox.StandardButton.No: NAO}.get(r, CANCELAR)

    def perguntar_novo(self):
        d = DialogoNovo(self, ae.formato_do_tipo(self.vista.doc.tipo) or "Viga")
        return d.valores() if d.exec() else None

    def perguntar_destino(self, titulo: str):
        d = DialogoDestino(self.edificio, self.vista.doc, self, titulo)
        return d.valores() if d.exec() else None

    def perguntar_abrir(self):
        d = DialogoAbrir(self.edificio, self, self.original.id)
        return d.escolhido() if d.exec() else None

    def perguntar_arquivo_saida(self, extensao: str) -> str | None:
        filtro = {"dxf": "Desenho DXF (*.dxf)", "pdf": "Documento PDF (*.pdf)"}[extensao]
        caminho, _ = QFileDialog.getSaveFileName(self, f"Exportar em {extensao.upper()}",
                                                 f"{self.vista.doc.nome or 'desenho'}.{extensao}", filtro)
        return caminho or None

    # --- ações ----------------------------------------------------------------------------------------------------
    def _resolver_mudancas(self) -> bool:
        """Antes de trocar de desenho: com mudança, pergunta se salva. False = cancelado."""
        if not self.alterado():
            return True
        r = self.perguntar_salvar_mudancas()
        if r == CANCELAR:
            return False
        if r == NAO:
            self.descartar_pedido = True
            return True
        if self.rascunho:                                     # o rascunho só entra no projeto com pavimento e pasta
            destino = self.perguntar_destino("Salvar desenho")
            if destino is None:
                return False
            self.salvar_pedido = destino
        return True

    def arquivo_novo(self) -> bool:
        """Fecha o desenho atual (pergunta se salva) e abre um desenho limpo em rascunho no formato escolhido."""
        self.vista.ativar_selecionar()
        valores = self.perguntar_novo()
        if valores is None or not self._resolver_mudancas():
            return False
        self.novo_pedido = valores
        self.accept()
        return True

    def arquivo_abrir(self) -> bool:
        self.vista.ativar_selecionar()
        if self.edificio is None:
            return False
        ident = self.perguntar_abrir()
        if not ident or not self._resolver_mudancas():
            return False
        self.abrir_pedido = ident
        self.accept()
        return True

    def arquivo_fechar(self) -> bool:
        self.vista.ativar_selecionar()
        if not self._resolver_mudancas():
            return False
        if self.descartar_pedido or not self.alterado():
            self.descartar_pedido = True
            QDialog.reject(self)                              # sem perguntar de novo
        else:
            self.accept()
        return True

    def arquivo_salvar(self) -> bool:
        """Grava e continua no editor. Rascunho: pede o pavimento e a pasta."""
        self.vista.ativar_selecionar()
        if self.rascunho:
            destino = self.perguntar_destino("Salvar desenho")
            if destino is None:
                return False
            self.salvar_pedido = destino
        self.reabrir_pedido = True
        self.accept()
        return True

    def arquivo_salvar_como(self) -> bool:
        """Grava uma cópia (outro nome, pavimento e pasta) e continua nela; o desenho de origem fica como estava."""
        self.vista.ativar_selecionar()
        destino = self.perguntar_destino("Salvar como")
        if destino is None:
            return False
        self.salvar_como_pedido = destino
        self.descartar_pedido = not self.rascunho
        self.accept()
        return True

    def arquivo_exportar_dxf(self) -> bool:
        from estructo.desenho import dxf_documento as dx
        self.vista.ativar_selecionar()
        caminho = self.perguntar_arquivo_saida("dxf")
        if not caminho:
            return False
        try:
            _dxf, rel = dx.exportar(self.vista.doc, caminho)
        except (OSError, ValueError) as erro:
            self.mensagem.setText(f"Não foi possível exportar: {erro}")
            return False
        self.mensagem.setText(f"DXF gravado em {caminho}. {rel.resumo()}")
        return True

    def arquivo_exportar_pdf(self) -> bool:
        from estructo.desenho import saida_folha as sf
        self.vista.ativar_selecionar()
        caminho = self.perguntar_arquivo_saida("pdf")
        if not caminho:
            return False
        criterios = getattr(getattr(self, "projeto", None), "criterios_pranchas", None)
        try:
            largura, altura = sf.exportar_pdf_documento(self.vista.doc, caminho, criterios)
        except (OSError, ValueError) as erro:
            self.mensagem.setText(f"Não foi possível exportar: {erro}")
            return False
        self.mensagem.setText(f"PDF gravado em {caminho} ({largura:.0f} × {altura:.0f} mm, escala 1:{self.vista.doc.escala}).")
        return True
