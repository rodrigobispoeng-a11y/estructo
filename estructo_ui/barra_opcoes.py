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

from estructo.modelo import barras_de_aco
from estructo_ui.entrada import CampoEscolha, CampoNumerico
from estructo_ui.tema.qt import icone

FONTE_SECOES = "secoes"   # opções vindas do catálogo de seções do projeto
PELAS_DIMENSOES = ""       # MOD-17: sem seção do catálogo, valem b e h digitados (a seção entra no catálogo no lançamento)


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
# 20/11/2026 (pedido do Eng. Rodrigo): forma (com o T) e trabalho do pilar já no lançamento
FORMA_PILAR = tuple((nome, nome) for nome in ("Retangular", "Em L", "Em U", "Em T", "Circular"))
TRABALHO_PILAR = tuple((nome, nome) for nome in ("Compressão", "Tração e compressão", "Compatibilização",
                                                  "Só tração (tirante)", "Só compressão (escora)"))

# 3.6: Viga (tipo, b × h pela seção, DFS, referência, carga linear); Pilar (tipo, ângulo, inserção);
# Laje (h, carga). Nível vem do seletor de pavimento da barra superior.
OPCOES_DO_COMANDO: dict[str, tuple[OpcaoNumerica | OpcaoEscolha, ...]] = {
    "modelagem.viga": (
        OpcaoEscolha("secao", "Seção", fonte=FONTE_SECOES),
        OpcaoNumerica("b", "b", "dimensao_secao", None, minimo=0.0, minimo_inclusivo=False),
        OpcaoNumerica("h", "h", "dimensao_secao", None, minimo=0.0, minimo_inclusivo=False),
        OpcaoNumerica("dfs", "DFS", "dimensao_secao", 0.0),
        OpcaoEscolha("referencia", "Referência", REFERENCIAS_VIGA),
        OpcaoNumerica("carga", "Carga linear permanente", "forca_por_comprimento", 0.0, minimo=0.0),
        OpcaoEscolha("captura", "Captura no pilar", CAPTURA_VIGA),
    ),
    "modelagem.pilar": (
        OpcaoEscolha("secao", "Seção", fonte=FONTE_SECOES),
        OpcaoNumerica("b", "b", "dimensao_secao", None, minimo=0.0, minimo_inclusivo=False),
        OpcaoNumerica("h", "h", "dimensao_secao", None, minimo=0.0, minimo_inclusivo=False),
        OpcaoNumerica("angulo", "Ângulo", "angulo", 0.0),
        OpcaoEscolha("insercao", "Inserção", INSERCAO_PILAR),
        OpcaoEscolha("forma", "Forma", FORMA_PILAR),
        OpcaoEscolha("trabalho", "Trabalha em", TRABALHO_PILAR),
    ),
    "modelagem.laje": (
        OpcaoNumerica("h", "h", "dimensao_secao", None, minimo=0.0, minimo_inclusivo=False),
        OpcaoNumerica("carga", "Carga permanente", "pressao", 0.0, minimo=0.0),
    ),
}


# MET.20b: no edifício metálico, a família e o perfil do catálogo no lugar da seção b × h e da forma
_PERFIL = (OpcaoEscolha("familia", "Série", ()), OpcaoEscolha("perfil", "Perfil"))
OPCOES_DE_ACO = {c: (*_PERFIL, *(o for o in OPCOES_DO_COMANDO[c] if o.chave not in ("secao", "b", "h", "forma", "trabalho")))
                 for c in ("modelagem.viga", "modelagem.pilar")}


def ligar_familia(campos: dict) -> None:
    """Trocar a série refaz a lista de perfis, com o de altura mais próxima escolhido."""
    familia, perfil = campos["familia"], campos["perfil"]

    def trocar(_valor=None) -> None:
        novo = barras_de_aco.parecido(perfil.valor() if isinstance(perfil.valor(), str) else "", familia.valor())
        perfil.trocar_opcoes([(n, n) for n in barras_de_aco.opcoes_da_familia(familia.valor(), novo)], novo)
        perfil.escolhaAlterada.emit(novo)
    familia.escolhaAlterada.connect(trocar)


# MOD-18 a MOD-20: as teclas do lançamento também como botões na barra
TECLAS_DO_COMANDO: dict[str, tuple[tuple[str, str, str], ...]] = {
    "modelagem.pilar": (("Inserção (F2)", "F2", "Próximo ponto de inserção: centro, canto 1 a 4"),
                        ("Girar 90° (F4)", "F4", "Gira o pilar 90° no sentido anti-horário")),
    "modelagem.viga": (("Alinhamento (F2)", "F2", "Próxima linha de inserção: eixo, face inferior, face superior"),),
}


class BarraOpcoes(QFrame):
    aceito = Signal(str, dict)       # id do comando, valores em unidade interna
    recusado = Signal(str, list)     # id do comando, rótulos dos campos inválidos
    cancelado = Signal(str)
    tecla = Signal(str)              # F2 ou F4 pelos botões da barra (os mesmos das teclas na planta)

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("barraOpcoes")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._linha = QHBoxLayout(self)
        self._linha.setContentsMargins(8, 3, 8, 3)
        self._linha.setSpacing(6)
        self.comando: str | None = None
        self.de_aco = False
        self.campos: dict[str, CampoNumerico | CampoEscolha] = {}
        self._guardados: dict[str, dict[str, Any]] = {}
        self._widgets: list[QWidget] = []
        self._dimensoes: dict[str, tuple[float, float]] = {}
        for tecla in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            atalho = QShortcut(QKeySequence(tecla), self)
            atalho.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            atalho.activated.connect(self.aceitar)
        self.hide()

    @property
    def ativo(self) -> bool:
        return self.comando is not None

    def iniciar(self, id_comando: str, rotulo: str, *, perfil: str, secoes: list[tuple[str, str]],
                dimensoes: dict[str, tuple[float, float]] | None = None, padroes: dict[str, float] | None = None,
                de_aco: bool = False) -> None:
        """Mostra os campos do comando. `secoes` = [(nome, id)] do catálogo do projeto; `dimensoes` = id → (b, h) das
        seções retangulares (escolher uma preenche b e h, MOD-17); `padroes` = valores iniciais de b e h (os do
        modelo) quando o comando ainda não tem valores lembrados."""
        self._limpar()
        self.comando = id_comando
        self.de_aco = de_aco and id_comando in OPCOES_DE_ACO
        self._dimensoes = dict(dimensoes or {})
        guardados = {**(padroes or {}), **self.lembrados(id_comando, self.de_aco)}
        if self.de_aco:
            guardados.setdefault("perfil", barras_de_aco.PADRAO[id_comando])
            guardados["familia"] = barras_de_aco.familia_de(guardados["perfil"])
        titulo = QLabel(f"<b>{rotulo}</b>")
        titulo.setObjectName("tituloBarraOpcoes")
        self._adicionar(titulo)
        for opcao in self.opcoes:
            self._adicionar(QLabel(opcao.rotulo))
            if isinstance(opcao, OpcaoNumerica):
                from estructo.unidades import unidade_de_apresentacao
                campo = CampoNumerico(opcao.grandeza, guardados.get(opcao.chave, opcao.padrao),
                                      unidade=unidade_de_apresentacao(opcao.grandeza, perfil),
                                      minimo=opcao.minimo, minimo_inclusivo=opcao.minimo_inclusivo)
                campo.mensagem.setMaximumHeight(0)   # faixa fina: o erro vai na dica e na borda do campo
                campo.setFixedWidth(110)
            else:
                opcoes = (((("Pelas dimensões (b × h)", PELAS_DIMENSOES),) + tuple(secoes))
                          if opcao.fonte == FONTE_SECOES else opcao.opcoes)
                if opcao.chave == "familia":
                    opcoes = [(f, f) for f in barras_de_aco.familias(guardados["familia"])]
                if opcao.chave == "perfil":
                    opcoes = [(n, n) for n in barras_de_aco.da_familia(guardados["familia"], guardados.get("perfil", ""))]
                valor = guardados.get(opcao.chave, opcoes[0][1])
                campo = CampoEscolha(opcoes, valor if any(v == valor for _, v in opcoes) else opcoes[0][1])
                campo.setMinimumWidth({"trabalho": 160, "forma": 100, "insercao": 100}.get(opcao.chave, 120))
            if isinstance(campo, CampoNumerico):
                campo.setFocusProxy(campo.editor)
            campo.setObjectName(f"opcao_{opcao.chave}")
            self.campos[opcao.chave] = campo
            self._adicionar(campo)
        for texto, tecla, dica_botao in TECLAS_DO_COMANDO.get(id_comando, ()):
            botao = QToolButton()
            botao.setText(texto)
            botao.setObjectName(f"tecla_{tecla}")
            botao.setToolTip(dica_botao)
            botao.setAutoRaise(True)
            botao.clicked.connect(lambda _c=False, t=tecla: self.tecla.emit(t))
            self._adicionar(botao)
        if "secao" in self.campos and "b" in self.campos and "h" in self.campos:
            self.campos["secao"].escolhaAlterada.connect(self._secao_escolhida)
            for chave in ("b", "h"):
                self.campos[chave].valorAlterado.connect(self._dimensao_digitada)
            self._dimensao_digitada()
        if "familia" in self.campos:
            ligar_familia(self.campos)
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

    def _secao_escolhida(self, ident) -> None:
        """Seção do catálogo escolhida: b e h passam a ser os dela (MOD-17)."""
        if ident in self._dimensoes:
            b, h = self._dimensoes[ident]
            for chave, valor in (("b", b), ("h", h)):
                self.campos[chave].blockSignals(True)
                self.campos[chave].definir_valor(valor)
                self.campos[chave].blockSignals(False)

    def _dimensao_digitada(self, _valor=None) -> None:
        """b ou h digitados: a seção do catálogo que tiver essas dimensões fica escolhida; nenhuma, "Pelas
        dimensões" (a seção nova entra no catálogo no lançamento)."""
        from estructo.modelo.catalogo_secoes import TOLERANCIA
        b, h = self.campos["b"].valor(), self.campos["h"].valor()
        secao = self.campos["secao"]
        atual = secao.valor()
        if atual in self._dimensoes and isinstance(b, float) and isinstance(h, float):
            ab, ah = self._dimensoes[atual]
            if abs(ab - b) <= TOLERANCIA and abs(ah - h) <= TOLERANCIA:
                return
        igual = next((i for i, (sb, sh) in self._dimensoes.items() if isinstance(b, float) and isinstance(h, float)
                      and abs(sb - b) <= TOLERANCIA and abs(sh - h) <= TOLERANCIA), PELAS_DIMENSOES)
        secao.definir_valor(igual)

    @property
    def opcoes(self) -> tuple:
        return (OPCOES_DE_ACO if self.de_aco else OPCOES_DO_COMANDO)[self.comando]

    @staticmethod
    def _chave(id_comando: str, de_aco: bool) -> str:
        return f"{id_comando}:aco" if de_aco and id_comando in OPCOES_DE_ACO else id_comando

    def lembrados(self, id_comando: str, de_aco: bool = False) -> dict[str, Any]:
        return self._guardados.get(self._chave(id_comando, de_aco), {})

    def tem_guardados(self, id_comando: str) -> bool:
        """O comando já tem valores lembrados nesta sessão."""
        return id_comando in self._guardados

    def guardar(self) -> None:
        """Lembra os valores atuais do comando (o próximo comando igual começa com eles)."""
        if self.ativo:
            self._guardados[self._chave(self.comando, self.de_aco)] = self.valores()

    def valores(self) -> dict[str, Any]:
        return {chave: campo.valor() for chave, campo in self.campos.items()}

    def invalidos(self) -> list[str]:
        ruins = []
        for chave, campo in self.campos.items():
            if chave == "secao":            # opcional (MOD-17): valem b e h
                continue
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
            rotulos = {o.chave: o.rotulo for o in self.opcoes}
            self.recusado.emit(self.comando, [rotulos[c] for c in invalidos])
            self.campos[invalidos[0]].setFocus()
            return
        valores = self.valores()
        self._guardados[self._chave(self.comando, self.de_aco)] = valores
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
