"""Editor de detalhe típico (P.2b, ADR-0007): abre um detalhe da biblioteca no documento de desenho, edita com as
ferramentas do núcleo 2D (Linha, Polilinha, Mover...) e grava de volta na biblioteca no mesmo lugar.

O desfazer vale até fechar a janela (o histórico é o do documento); Salvar grava a biblioteca na hora, como as outras
mudanças da janela Detalhes típicos. Os níveis do detalhe vão junto (D-137). As barras de edição são as de
`estructo_ui.folha.edicao_documento` (P.3h: as mesmas da janela do detalhe do elemento)."""
from __future__ import annotations

import copy
from pathlib import Path

from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from estructo.desenho import comandos_documento as cd
from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import documento as dd
from estructo_ui.desenho2d.documento_vista import VistaDocumento
from estructo_ui.folha.edicao_documento import (  # noqa: F401
    BOTOES_DESENHO,
    BOTOES_EDICAO,
    BOTOES_FERRO,
    OPCOES_FERRO,
    EdicaoDocumento,
)


class JanelaEditorDetalhe(EdicaoDocumento, QDialog):
    def __init__(self, biblioteca: dt.BibliotecaDetalhes, caminho: str | Path, detalhe: dt.DetalheTipico,
                 parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("editorDetalhe")
        self.resize(1100, 720)
        self.biblioteca = biblioteca
        self.caminho = Path(caminho)
        self.original = detalhe
        self.alterado = False
        self.salvo: dt.DetalheTipico | None = None
        coluna = QVBoxLayout(self)

        topo = QHBoxLayout()
        topo.addWidget(QLabel("Nome"))
        self.nome = QLineEdit(detalhe.nome)
        self.nome.setObjectName("nomeDetalheEditado")
        self.nome.editingFinished.connect(self._renomear)
        topo.addWidget(self.nome, 1)
        topo.addWidget(QLabel(f"{detalhe.categoria}, escala 1:{detalhe.escala}"))
        self.vista = VistaDocumento(dd.de_detalhe(detalhe))
        self.vista.setObjectName("vistaEditorDetalhe")
        self.vista.documentoMudou.connect(self._marcar)
        self.montar_edicao(coluna, topo)
        self.vista.documentoMudou.connect(lambda: self.nome.setText(self.vista.doc.nome))   # desfazer volta o nome

        rodape = QHBoxLayout()
        exportar = QPushButton("Exportar DXF…")             # P.5a
        exportar.setObjectName("exportarDxf")
        exportar.clicked.connect(self.exportar_dxf)
        rodape.addWidget(exportar)
        rodape.addStretch(1)
        self.botao_salvar = QPushButton("Salvar na biblioteca")
        self.botao_salvar.setObjectName("salvarDetalhe")
        self.botao_salvar.clicked.connect(self.salvar)
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.reject)
        rodape.addWidget(self.botao_salvar)
        rodape.addWidget(fechar)
        coluna.addLayout(rodape)
        self._listar_niveis()
        self._conferir()
        self._titulo()
        self.vista.enquadrar()

    # --- estado ----------------------------------------------------------------------------------------------------
    def _titulo(self) -> None:
        self.setWindowTitle(f"Editor de detalhe — {self.vista.doc.nome}"
                            + (" *" if self.alterado else ""))

    def _marcar(self) -> None:
        self.alterado = True
        self._titulo()

    def _renomear(self) -> bool:
        """O nome entra pelo histórico ao sair do campo (P.2b2); vazio é recusado e o campo volta."""
        if self.nome.text().strip() == self.vista.doc.nome:
            return True
        if not self.vista.comando_documento(cd.renomear_documento, self.nome.text()):
            self.nome.setText(self.vista.doc.nome)
            return False
        self._titulo()
        return True

    def perguntar_destino_dxf(self) -> str | None:
        from PySide6.QtWidgets import QFileDialog
        sugestao = str(self.caminho.parent / f"{self.vista.doc.nome or 'detalhe'}.dxf")
        caminho, _ = QFileDialog.getSaveFileName(self, "Exportar DXF", sugestao, "Desenho DXF (*.dxf)")
        return caminho or None

    def exportar_dxf(self) -> bool:
        """P.5a: o documento em DXF por níveis (cm), com a identidade de cada objeto para reabrir com os ferros."""
        from estructo.desenho import dxf_documento as dx
        self.vista.ativar_selecionar()
        caminho = self.perguntar_destino_dxf()
        if not caminho:
            return False
        try:
            _dxf, rel = dx.exportar(self.vista.doc, caminho)
        except (OSError, ValueError) as erro:
            self.mensagem.setText(f"Não foi possível exportar: {erro}")
            return False
        self.mensagem.setText(f"DXF gravado em {caminho}. {rel.resumo()}")
        return True

    def salvar(self) -> bool:
        """Grava o detalhe editado no lugar do original (mesmo id e categoria); a biblioteca vai para o disco na hora.
        Falhou a gravação: a biblioteca volta como estava."""
        self.vista.ativar_selecionar()
        doc = self.vista.doc
        if not self._renomear():                                  # o nome ainda no campo (P.2b2)
            self.mensagem.setText(f"Não foi possível salvar: {self.mensagem.text()}")
            return False
        try:
            novo = dd.para_detalhe(doc, self.original.categoria, self.original.descricao)
        except dd.DocumentoInvalido as erro:
            self.mensagem.setText(f"Não foi possível salvar: {erro}")
            return False
        antes = list(self.biblioteca.detalhes), list(self.biblioteca.categorias)
        try:
            dt.substituir(self.biblioteca, novo)
            dt.gravar(self.biblioteca, self.caminho)
        except (OSError, ValueError) as erro:
            self.biblioteca.detalhes[:], self.biblioteca.categorias[:] = antes
            self.mensagem.setText(f"Não foi possível salvar: {erro}")
            return False
        self.salvo = copy.deepcopy(novo)
        self.alterado = False
        self._titulo()
        self.mensagem.setText(f"{novo.nome} gravado na biblioteca")
        return True

    def reject(self) -> None:
        """Fechar: com mudança não salva, pergunta antes de descartar."""
        if self.alterado and not self.confirmar("Descartar as mudanças não salvas do detalhe?"):
            return
        super().reject()
