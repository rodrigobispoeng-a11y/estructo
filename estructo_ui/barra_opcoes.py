"""Barra de opções do comando ativo (ADR-0003, ACESSO-FERRAMENTAS 3.6).

Faixa fina entre o ribbon e as vistas, visível só enquanto um comando de criação está ativo.
Mostra os dados que o próximo elemento vai receber (o "Elemento atual" do TQS) com os mesmos
campos do inspector (B.5): unidade de apresentação do projeto e validação. Enter aceita, Esc
cancela. Os valores ficam guardados por comando enquanto o programa está aberto.

Nenhum valor padrão aqui é critério de norma: só zero para excentricidades e cargas, e campo
vazio (obrigatório) onde a escolha é do engenheiro.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QToolButton, QWidget

from estructo_ui.entrada import CampoEscolha, CampoNumerico
from estructo_ui.tema.qt import icone

FONTE_SECOES = "secoes"   # opções vindas do catálogo de seções do projeto


@dataclass(frozen=True)
class OpcaoNumerica:
    chave: str
    rotulo: str
    grandeza: str
    padrao: float | None = None       # unidade interna
    minimo: float | None = None
    minimo_inclusivo: bool = True


@dataclass(frozen=True)
class OpcaoEscolha:
    chave: str
    rotulo: str
    opcoes: tuple[tuple[str, Any], ...] = ()
    fonte: str = ""                   # FONTE_SECOES: preenchida com as seções do projeto


# alinhamento e inserção com os mesmos nomes do modelo (estructo.modelo.elementos, MOD-10 e MOD-11)
REFERENCIAS_VIGA = (("Eixo", "eixo"), ("Face inferior", "inferior"), ("Face superior", "superior"))
CAPTURA_VIGA = tuple((nome, nome) for nome in ("Vértice", "Meio da face", "Desligada"))   # PLA-46
INSERCAO_PILAR = tuple((nome, nome) for nome in ("Centro", "Canto 1", "Canto 2", "Canto 3", "Canto 4"))

# 3.6: Viga (tipo, b × h pela seção, DFS, referência, carga linear); Pilar (tipo, ângulo, inserção);
# Laje (h, carga). Nível vem do seletor de pavimento da barra superior.
OPCOES_DO_COMANDO: dict[str, tuple[OpcaoNumerica | OpcaoEscolha, ...]] = {
    "modelagem.viga": (
        OpcaoEscolha("secao", "Seção", fonte=FONTE_SECOES),
        OpcaoNumerica("dfs", "DFS", "dimensao_secao", 0.0),
        OpcaoEscolha("referencia", "Referência", REFERENCIAS_VIGA),
        OpcaoNumerica("carga", "Carga linear", "forca_por_comprimento", 0.0, minimo=0.0),
        OpcaoEscolha("captura", "Captura no pilar", CAPTURA_VIGA),
    ),
    "modelagem.pilar": (
        OpcaoEscolha("secao", "Seção", fonte=FONTE_SECOES),
        OpcaoNumerica("angulo", "Ângulo", "angulo", 0.0),
        OpcaoEscolha("insercao", "Inserção", INSERCAO_PILAR),
    ),
    "modelagem.laje": (
        OpcaoNumerica("h", "h", "dimensao_secao", None, minimo=0.0, minimo_inclusivo=False),
        OpcaoNumerica("carga", "Carga", "pressao", 0.0, minimo=0.0),
    ),
}


class BarraOpcoes(QFrame):
    aceito = Signal(str, dict)       # id do comando, valores em unidade interna
    recusado = Signal(str, list)     # id do comando, rótulos dos campos inválidos
    cancelado = Signal(str)

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("barraOpcoes")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._linha = QHBoxLayout(self)
        self._linha.setContentsMargins(8, 3, 8, 3)
        self._linha.setSpacing(6)
        self.comando: str | None = None
        self.campos: dict[str, CampoNumerico | CampoEscolha] = {}
        self._guardados: dict[str, dict[str, Any]] = {}
        self._widgets: list[QWidget] = []
        for tecla in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            atalho = QShortcut(QKeySequence(tecla), self)
            atalho.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            atalho.activated.connect(self.aceitar)
        self.hide()

    @property
    def ativo(self) -> bool:
        return self.comando is not None

    def iniciar(self, id_comando: str, rotulo: str, *, perfil: str, secoes: list[tuple[str, str]]) -> None:
        """Mostra os campos do comando. `secoes` = [(nome, id)] do catálogo do projeto."""
        self._limpar()
        self.comando = id_comando
        guardados = self._guardados.get(id_comando, {})
        titulo = QLabel(f"<b>{rotulo}</b>")
        titulo.setObjectName("tituloBarraOpcoes")
        self._adicionar(titulo)
        for opcao in OPCOES_DO_COMANDO[id_comando]:
            self._adicionar(QLabel(opcao.rotulo))
            if isinstance(opcao, OpcaoNumerica):
                from estructo.unidades import unidade_de_apresentacao
                campo = CampoNumerico(opcao.grandeza, guardados.get(opcao.chave, opcao.padrao),
                                      unidade=unidade_de_apresentacao(opcao.grandeza, perfil),
                                      minimo=opcao.minimo, minimo_inclusivo=opcao.minimo_inclusivo)
                campo.mensagem.setMaximumHeight(0)   # faixa fina: o erro vai na dica e na borda do campo
                campo.setFixedWidth(110)
            else:
                opcoes = tuple(secoes) if opcao.fonte == FONTE_SECOES else opcao.opcoes
                if not opcoes:
                    opcoes = (("(nenhuma seção no projeto)", None),)
                valor = guardados.get(opcao.chave, opcoes[0][1])
                campo = CampoEscolha(opcoes, valor if any(v == valor for _, v in opcoes) else opcoes[0][1])
                campo.setMinimumWidth(120)
            if isinstance(campo, CampoNumerico):
                campo.setFocusProxy(campo.editor)
            campo.setObjectName(f"opcao_{opcao.chave}")
            self.campos[opcao.chave] = campo
            self._adicionar(campo)
        self._linha.addStretch(1)
        dica = QLabel("Enter aceita • Esc cancela")
        dica.setObjectName("dicaBarraOpcoes")
        self._adicionar(dica)
        fechar = QToolButton()
        fechar.setObjectName("cancelarComando")
        fechar.setIcon(icone("fechar"))
        fechar.setToolTip("Cancelar o comando (Esc)")
        fechar.setAutoRaise(True)
        fechar.clicked.connect(self.cancelar)
        self._adicionar(fechar)
        self.show()
        primeiro = next(iter(self.campos.values()), None)
        if primeiro is not None:
            primeiro.setFocus()

    def guardar(self) -> None:
        """Lembra os valores atuais do comando (o próximo comando igual começa com eles)."""
        if self.ativo:
            self._guardados[self.comando] = self.valores()

    def valores(self) -> dict[str, Any]:
        return {chave: campo.valor() for chave, campo in self.campos.items()}

    def invalidos(self) -> list[str]:
        ruins = []
        for chave, campo in self.campos.items():
            if isinstance(campo, CampoNumerico):
                if not campo.valido() or campo.valor() is None:
                    ruins.append(chave)
            elif campo.valor() is None:
                ruins.append(chave)
        return ruins

    def aceitar(self) -> None:
        if not self.ativo:
            return
        invalidos = self.invalidos()
        if invalidos:
            rotulos = {o.chave: o.rotulo for o in OPCOES_DO_COMANDO[self.comando]}
            self.recusado.emit(self.comando, [rotulos[c] for c in invalidos])
            self.campos[invalidos[0]].setFocus()
            return
        valores = self.valores()
        self._guardados[self.comando] = valores
        self.aceito.emit(self.comando, valores)

    def cancelar(self) -> None:
        if not self.ativo:
            return
        comando = self.comando
        self._limpar()
        self.hide()
        self.cancelado.emit(comando)

    def _adicionar(self, widget: QWidget) -> None:
        self._linha.addWidget(widget)
        self._widgets.append(widget)

    def _limpar(self) -> None:
        for widget in self._widgets:
            widget.deleteLater()
        self._widgets.clear()
        while self._linha.count():
            self._linha.takeAt(0)
        self.campos.clear()
        self.comando = None
