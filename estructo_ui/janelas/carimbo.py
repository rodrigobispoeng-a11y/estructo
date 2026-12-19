"""CB.1 (19/12/2026, pedido do Eng. Rodrigo): editar os dados do carimbo da folha.

«Deixe um campo de texto editável para todos os dados do carimbo; ao clicar duas vezes em cima do carimbo abre a edição
(ou botão direito › Editar dados do carimbo). Os dados preenchidos ou modificados manualmente ficam com uma cor vermelha
na tela (mas pretos na impressão).»

Um campo por dado do carimbo (`carimbo.CAMPOS_EDITAVEIS`), já com o valor de hoje. O campo que ficar diferente do
automático vira manual e fica em vermelho aqui e na folha; o botão ↺ de cada campo e «Tudo automático» devolvem o valor
automático (o campo volta a acompanhar o projeto). OK devolve os manuais em `manuais()`; quem chama grava na lista de
emissão, com desfazer (`carimbo.editar_carimbo`).
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QScrollArea, QVBoxLayout,
    QWidget,
)

from estructo.desenho import carimbo as cb
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

COR_MANUAL = "#D11A1A"        # o mesmo vermelho da folha (dado escrito à mão)
# com o template do escritório, autores e escritório são os do template (desenhados fixos)
DO_TEMPLATE = ("autores_lista", "escritorio")


class JanelaCarimbo(QDialog):
    def __init__(self, automaticos: dict, editados: dict | None = None, titulo_folha: str = "",
                 com_template: bool = False, pai: QWidget | None = None, campos=None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaCarimbo")
        self.setWindowTitle(f"Dados do carimbo — {titulo_folha}" if titulo_folha else "Dados do carimbo")
        self.resize(640, 720)
        self.automaticos = automaticos
        editados = dict(editados or {})
        self.editores: dict[str, QWidget] = {}
        self._tudo_limpo = False
        self.rotulos: dict[str, QLabel] = {}
        coluna = QVBoxLayout(self)
        aviso = QLabel("O campo mudado à mão fica em vermelho na tela e sai em preto na impressão. ↺ volta ao valor "
                       "automático, que acompanha o projeto.")
        aviso.setWordWrap(True)
        pintar(aviso, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(aviso)
        area = QScrollArea()
        area.setWidgetResizable(True)
        miolo = QWidget()
        grade = QGridLayout(miolo)
        grade.setColumnStretch(1, 1)
        self.editados_antes = editados
        for linha, (chave, rotulo, varias) in enumerate(campos or cb.CAMPOS_EDITAVEIS):
            texto = editados.get(chave, cb.texto_do_campo(automaticos, chave))
            if varias:
                editor = QPlainTextEdit(texto)
                editor.setTabChangesFocus(True)
                editor.setFixedHeight(84 if chave in ("revisoes", "observacoes") else 64)
                editor.textChanged.connect(lambda c=chave: self._pintar(c))
            else:
                editor = QLineEdit(texto)
                editor.textChanged.connect(lambda _t, c=chave: self._pintar(c))
            editor.setObjectName(f"carimbo_{chave}")
            rot = QLabel(rotulo)
            rot.setWordWrap(True)
            voltar = QPushButton("↺")
            voltar.setObjectName(f"automatico_{chave}")
            voltar.setToolTip("Voltar ao valor automático")
            voltar.setFixedWidth(30)
            voltar.clicked.connect(lambda _c=False, c=chave: self.voltar_ao_automatico(c))
            if com_template and chave in DO_TEMPLATE:
                editor.setEnabled(False)
                voltar.setEnabled(False)
                editor.setToolTip("Com o carimbo do escritório, este dado é o do template.")
            grade.addWidget(rot, linha, 0)
            grade.addWidget(editor, linha, 1)
            grade.addWidget(voltar, linha, 2)
            self.editores[chave] = editor
            self.rotulos[chave] = rot
            self._pintar(chave)
        area.setWidget(miolo)
        coluna.addWidget(area, 1)
        botoes = QHBoxLayout()
        tudo = QPushButton("Tudo automático")
        tudo.setObjectName("tudoAutomatico")
        tudo.clicked.connect(self.tudo_automatico)
        cancelar = QPushButton("Cancelar")
        ok = QPushButton("OK")
        ok.setProperty("papel", "principal")
        ok.setDefault(True)
        cancelar.clicked.connect(self.reject)
        ok.clicked.connect(self.accept)
        botoes.addWidget(tudo)
        botoes.addStretch(1)
        botoes.addWidget(cancelar)
        botoes.addWidget(ok)
        coluna.addLayout(botoes)

    # --- valores ----------------------------------------------------------------------------------------------------
    def texto(self, chave: str) -> str:
        editor = self.editores[chave]
        return editor.toPlainText() if isinstance(editor, QPlainTextEdit) else editor.text()

    def definir(self, chave: str, texto: str) -> None:
        editor = self.editores[chave]
        if isinstance(editor, QPlainTextEdit):
            editor.setPlainText(texto)
        else:
            editor.setText(texto)

    def manuais(self) -> dict:
        """Os campos diferentes do automático ({chave: texto}), a gravar na folha. Os campos desabilitados (do template)
        e os que o modelo de carimbo não mostra ficam como estavam, a não ser que «Tudo automático» os tenha limpado."""
        textos = {c: self.texto(c) for c, editor in self.editores.items() if editor.isEnabled()}
        manuais = cb.manuais_editados(self.automaticos, textos)
        if not self._tudo_limpo:
            manuais.update({c: t for c, t in self.editados_antes.items()
                            if c not in self.editores or not self.editores[c].isEnabled()})
        return manuais

    def e_manual(self, chave: str) -> bool:
        return chave in cb.manuais_editados(self.automaticos, {chave: self.texto(chave)})

    def voltar_ao_automatico(self, chave: str) -> None:
        self.definir(chave, cb.texto_do_campo(self.automaticos, chave))

    def tudo_automatico(self) -> None:
        """Todos os campos voltam ao automático (também os escondidos e os do template)."""
        for chave in self.editores:
            self.voltar_ao_automatico(chave)
        self._tudo_limpo = True

    def _pintar(self, chave: str) -> None:
        manual = self.e_manual(chave)
        estilo = f"color:{COR_MANUAL};" if manual else ""
        self.editores[chave].setStyleSheet(estilo)
        self.rotulos[chave].setStyleSheet(f"color:{COR_MANUAL};font-weight:bold;" if manual else "")
