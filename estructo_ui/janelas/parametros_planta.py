"""Parâmetros de visualização da planta (pedidos do Eng. Rodrigo, 11/11/2026 10h02 e 10h16; modelo: a janela do TQS).

Abas Vigas, Pilares, Lajes e Outros, com uma caixa por item (`estructo.desenho.parametros_visualizacao`). À direita,
os grupos padrão: Modelo, Fôrmas e Verificação carregam o que o esquema de plotagem mostra em cada estado; Predefinido 1 e
Predefinido 2 carregam o que o usuário gravou neles (o botão ao lado grava). Ler padrão e Gravar padrão usam o padrão do
usuário; Limpar desmarca tudo. OK aplica na planta (só na vista, não muda o modelo).
"""
from __future__ import annotations

import copy

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QPushButton, QTabWidget, QToolButton,
    QSizePolicy, QVBoxLayout, QWidget,
)

from estructo.desenho import parametros_visualizacao as pv
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar


LARGURA_COLUNA_GRUPOS = 280     # px: a coluna dos grupos padrão, OK e Cancelar (05/12/2026: largura fixa)


class JanelaParametrosPlanta(QDialog):
    grupoGravado = Signal(str, dict)       # "Predefinido 1"/"Predefinido 2"/"padrao" → itens (a janela principal grava)
    tituloMudou = Signal(str, str)         # "Predefinido 1"/"Predefinido 2" → título dado pelo usuário (D-72, 19h00)

    def __init__(self, atuais: dict, esquema, grupos_usuario: dict | None = None, pai: QWidget | None = None,
                 titulos: dict[str, str] | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaParametrosPlanta")
        self.setWindowTitle("Parâmetros de visualização")
        self.resize(820, 420)
        self.esquema = esquema
        self.grupos_usuario = copy.deepcopy(grupos_usuario or {})
        self._original = dict(atuais)
        self.titulos = {n: t for n, t in (titulos or {}).items() if n in pv.GRUPOS_DO_USUARIO and t}
        linha = QHBoxLayout(self)
        esquerda = QVBoxLayout()
        self.abas = QTabWidget()
        self.abas.setObjectName("abasParametrosPlanta")
        self.caixas: dict[str, QCheckBox] = {}
        for nome, itens in pv.ABAS.items():
            pagina = QWidget()
            grade = QGridLayout(pagina)
            metade = (len(itens) + 1) // 2
            for k, (chave, rotulo, _partes) in enumerate(itens):
                caixa = QCheckBox(rotulo)
                caixa.setObjectName(f"item_{chave}")
                caixa.setChecked(bool(atuais.get(chave, False)))
                caixa.toggled.connect(lambda *_: self._atualizar())
                self.caixas[chave] = caixa
                grade.addWidget(caixa, k % metade, k // metade)
            grade.setRowStretch(metade, 1)
            grade.setColumnStretch(2, 1)
            self.abas.addTab(pagina, nome)
        esquerda.addWidget(self.abas, 1)
        self.aviso = QLabel("Só esta vista muda; o modelo e o esquema de plotagem ficam como estão. Trocar o modo "
                            "(Ctrl+P, Ctrl+Shift+V) volta aos itens do modo.")
        self.aviso.setWordWrap(True)
        pintar(self.aviso, lambda: f"color:{CORES.texto_secundario};")
        esquerda.addWidget(self.aviso)
        linha.addLayout(esquerda, 3)

        direita = QVBoxLayout()
        grupos = QGroupBox("Grupos padrão")
        coluna = QVBoxLayout(grupos)
        self.botoes: dict[str, QPushButton] = {}
        for nome in (*pv.GRUPOS_DO_ESQUEMA, *pv.GRUPOS_DO_USUARIO):
            fila = QHBoxLayout()
            b = QPushButton(self.titulos.get(nome, nome))
            b.setObjectName(f"grupo_{nome}")
            b.clicked.connect(lambda _=False, n=nome: self.carregar_grupo(n))
            self.botoes[nome] = b
            fila.addWidget(b, 1)
            if nome in pv.GRUPOS_DO_USUARIO:
                gravar = QToolButton()
                gravar.setText("💾")
                gravar.setToolTip(f"Gravar as caixas marcadas no {nome}")
                gravar.setObjectName(f"gravar_{nome}")
                gravar.clicked.connect(lambda _=False, n=nome: self.gravar_grupo(n))
                self.botoes[f"gravar {nome}"] = gravar
                fila.addWidget(gravar)
                renomear = QToolButton()                # D-72 (Eng. Rodrigo, 11/11/2026 19h00): título editável
                renomear.setText("✎")
                renomear.setToolTip(f"Dar outro título ao {nome}")
                renomear.setObjectName(f"renomear_{nome}")
                renomear.clicked.connect(lambda _=False, n=nome: self._pedir_titulo(n))
                self.botoes[f"renomear {nome}"] = renomear
                fila.addWidget(renomear)
            coluna.addLayout(fila)
        for chave, rotulo, acao in (("ler", "Ler padrão", lambda: self.carregar_grupo("padrao")),
                                    ("gravar", "Gravar padrão", lambda: self.gravar_grupo("padrao")),
                                    ("limpar", "Limpar", self.limpar)):
            b = QPushButton(rotulo)
            b.setObjectName(f"botao_{chave}")
            b.clicked.connect(lambda _=False, f=acao: f())
            self.botoes[chave] = b
            coluna.addWidget(b)
        coluna.addStretch(1)
        direita.addWidget(grupos, 1)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        self.barra.botao_aplicar.setEnabled(True)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        direita.addWidget(self.barra)
        # 05/12/2026 22h52 Cuiabá (Eng. Rodrigo): a coluna dos grupos com largura fixa; antes o texto de estado
        # («Fôrmas carregado», «O padrão ainda não foi gravado») mudava a largura a cada botão
        self.barra.motivo.setWordWrap(True)
        self.barra.motivo.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        coluna_direita = QWidget()
        coluna_direita.setObjectName("colunaGruposPadrao")
        coluna_direita.setLayout(direita)
        direita.setContentsMargins(0, 0, 0, 0)
        coluna_direita.setFixedWidth(LARGURA_COLUNA_GRUPOS)
        linha.addWidget(coluna_direita)
        self._atualizar()

    def valores(self) -> dict[str, bool]:
        return {chave: caixa.isChecked() for chave, caixa in self.caixas.items()}

    def definir(self, valores: dict[str, bool]) -> None:
        for chave, caixa in self.caixas.items():
            caixa.setChecked(bool(valores.get(chave, False)))

    def carregar_grupo(self, nome: str) -> None:
        if nome in pv.GRUPOS_DO_ESQUEMA:
            self.definir(pv.do_estado(self.esquema, pv.GRUPOS_DO_ESQUEMA[nome]))
        elif nome in self.grupos_usuario:
            self.definir(pv.ler(self.grupos_usuario[nome], self.valores()))
        else:
            self.barra.motivo.setText(f"{'O padrão' if nome == 'padrao' else self.titulos.get(nome, nome)} ainda não "
                                      "foi gravado")
            return
        self.barra.motivo.setText(f"{'Padrão' if nome == 'padrao' else self.titulos.get(nome, nome)} carregado")

    def gravar_grupo(self, nome: str) -> None:
        self.grupos_usuario[nome] = self.valores()
        self.grupoGravado.emit(nome, dict(self.grupos_usuario[nome]))
        self.barra.motivo.setText(f"{'Padrão' if nome == 'padrao' else self.titulos.get(nome, nome)} gravado")

    def _pedir_titulo(self, nome: str) -> None:
        from PySide6.QtWidgets import QInputDialog
        texto, ok = QInputDialog.getText(self, "Título do grupo", f"Título do {nome}:",
                                         text=self.titulos.get(nome, nome))
        if ok:
            self.renomear_grupo(nome, texto)

    def renomear_grupo(self, nome: str, titulo: str) -> None:
        """Título do Predefinido mostrado no botão; vazio volta ao nome de fábrica. Gravado no programa."""
        titulo = titulo.strip()
        if titulo and titulo != nome:
            self.titulos[nome] = titulo
        else:
            self.titulos.pop(nome, None)
        self.botoes[nome].setText(self.titulos.get(nome, nome))
        self.tituloMudou.emit(nome, self.titulos.get(nome, ""))

    def limpar(self) -> None:
        self.definir(pv.limpos())

    def alterado(self) -> bool:
        return self.valores() != self._original

    def _atualizar(self) -> None:
        if not self.barra.motivo.text().endswith(("carregado", "gravado")):
            self.barra.motivo.setText("" if self.alterado() else "Nada alterado")
