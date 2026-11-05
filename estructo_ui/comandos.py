"""Registro central de comandos (B.4): nome, ícone, atalho, aba do ribbon e ação.

Toda ação do programa passa por aqui: ribbon, pesquisa da barra superior, atalhos de teclado
e (depois) a linha de comando. Atalhos podem ser trocados pelo usuário e ficam salvos em
`QSettings` (chave `atalhos/<id>`). Comando sem ação registrada informa "em construção".
"""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from typing import Callable

from PySide6.QtCore import QObject, QSettings, Signal
from PySide6.QtGui import QAction, QKeySequence

from estructo_ui.modelador import AMBIENTE_MODELADOR, itens_do_modelador
from estructo_ui.ribbon import ABAS, COMANDO_ABRIR_MODELADOR
from estructo_ui.tema.qt import icone


@dataclass(frozen=True)
class Comando:
    id: str
    rotulo: str
    icone: str
    aba: str = ""
    grupo: str = ""
    atalho_padrao: str = ""


# Comandos fora do ribbon ou com atalho padrão (convenções do Windows)
ATALHOS_PADRAO = {
    "projeto.novo": "Ctrl+N",
    "projeto.abrir": "Ctrl+O",
    "projeto.salvar": "Ctrl+S",
    "editar.desfazer": "Ctrl+Z",
    "editar.refazer": "Ctrl+Y",
    "programa.pesquisar": "Ctrl+F",
    "programa.configuracoes": "Ctrl+,",     # D.1: convenção de "Preferências" em vários programas
    "modelagem.pilar": "P",
    "modelagem.viga": "V",
    "modelagem.laje": "L",
    COMANDO_ABRIR_MODELADOR: "F11",          # C.14.1: entra e sai do Modelador (alterna)
}
COMANDOS_EXTRAS = (
    Comando("editar.desfazer", "Desfazer", "desfazer"),
    Comando("editar.refazer", "Refazer", "refazer"),
    Comando("programa.pesquisar", "Pesquisar comando", "pesquisar"),
)


def normalizar(texto: str) -> str:
    """Minúsculas e sem acento, para a pesquisa achar 'analise' em 'Análise'."""
    decomposto = unicodedata.normalize("NFD", texto.casefold())
    return "".join(c for c in decomposto if unicodedata.category(c) != "Mn")


class ConflitoDeAtalho(ValueError):
    pass


def sequencia_normalizada(texto) -> str:
    """Texto canônico do atalho ("ctrl+s" → "Ctrl+S"); vazio se não for um atalho válido."""
    return QKeySequence(texto).toString() if isinstance(texto, str) and texto else ""


def conflitos_de_atalho(mapa: dict[str, str]) -> dict[str, list[str]]:
    """Para cada comando cujo atalho é igual ao de outro, a lista dos outros (D.1)."""
    por_sequencia: dict[str, list[str]] = {}
    for id_comando, texto in mapa.items():
        normalizada = sequencia_normalizada(texto)
        if normalizada:
            por_sequencia.setdefault(normalizada, []).append(id_comando)
    conflitos: dict[str, list[str]] = {}
    for ids in por_sequencia.values():
        if len(ids) > 1:
            for id_comando in ids:
                conflitos[id_comando] = [i for i in ids if i != id_comando]
    return conflitos


class RegistroComandos(QObject):
    executado = Signal(str)
    emConstrucao = Signal(str)
    atalhosAlterados = Signal()

    def __init__(self, configuracoes: QSettings, pai: QObject | None = None) -> None:
        super().__init__(pai)
        self.configuracoes = configuracoes
        self._comandos: dict[str, Comando] = {}
        self._acoes_executar: dict[str, Callable[[], None]] = {}
        self._qactions: dict[str, QAction] = {}
        for aba in ABAS:
            for grupo in aba.grupos:
                for item in grupo.itens:
                    self.registrar(Comando(item.id, item.rotulo, item.icone, aba.nome, grupo.nome,
                                           ATALHOS_PADRAO.get(item.id, "")))
        # C.14: comandos da ribbon do Modelador. Os de lançamento reaproveitam os ids das abas (já
        # cadastrados acima); só os ids novos (sair, selecionar, medir, modos do 3D) entram aqui.
        for grupo, item in itens_do_modelador():
            if item.id not in self._comandos:
                self.registrar(Comando(item.id, item.rotulo, item.icone, AMBIENTE_MODELADOR, grupo,
                                       ATALHOS_PADRAO.get(item.id, "")))
        for comando in COMANDOS_EXTRAS:
            self.registrar(Comando(comando.id, comando.rotulo, comando.icone, comando.aba, comando.grupo,
                                   ATALHOS_PADRAO.get(comando.id, "")))

    # --- cadastro -------------------------------------------------------------------
    def registrar(self, comando: Comando) -> None:
        if comando.id in self._comandos:
            raise ValueError(f"comando duplicado: {comando.id}")
        self._comandos[comando.id] = comando

    def definir_acao(self, id_comando: str, funcao: Callable[[], None]) -> None:
        self.obter(id_comando)
        self._acoes_executar[id_comando] = funcao

    def obter(self, id_comando: str) -> Comando:
        try:
            return self._comandos[id_comando]
        except KeyError:
            raise KeyError(f"comando inexistente: {id_comando}") from None

    def todos(self) -> list[Comando]:
        return list(self._comandos.values())

    def implementado(self, id_comando: str) -> bool:
        return id_comando in self._acoes_executar

    # --- execução -------------------------------------------------------------------
    def executar(self, id_comando: str) -> None:
        self.obter(id_comando)
        funcao = self._acoes_executar.get(id_comando)
        if funcao is None:
            self.emConstrucao.emit(id_comando)
            return
        funcao()
        self.executado.emit(id_comando)

    # --- pesquisa -------------------------------------------------------------------
    def texto_de_pesquisa(self, comando: Comando) -> str:
        return f"{comando.rotulo} — {comando.aba}" if comando.aba else comando.rotulo

    def pesquisar(self, texto: str) -> list[Comando]:
        """Comandos cujo rótulo, aba ou grupo contém o texto (sem acento, sem caixa).
        Os que começam pelo texto vêm primeiro."""
        alvo = normalizar(texto.strip())
        if not alvo:
            return []
        achados = []
        for c in self._comandos.values():
            rotulo = normalizar(c.rotulo)
            campos = " ".join((rotulo, normalizar(c.aba), normalizar(c.grupo)))
            if alvo in campos:
                achados.append((0 if rotulo.startswith(alvo) else 1, rotulo, c))
        return [c for _, _, c in sorted(achados, key=lambda t: (t[0], t[1]))]

    # --- atalhos --------------------------------------------------------------------
    def atalho(self, id_comando: str) -> str:
        """Atalho efetivo. Leitura tolerante (D.1): valor gravado que não é texto ou não é um atalho
        válido volta ao padrão; texto vazio gravado é "sem atalho" de propósito."""
        padrao = self.obter(id_comando).atalho_padrao
        valor = self.configuracoes.value(f"atalhos/{id_comando}", padrao)
        if not isinstance(valor, str):
            return padrao
        if valor == "":
            return ""
        return sequencia_normalizada(valor) or padrao

    def atalhos(self) -> dict[str, str]:
        """Atalho efetivo de todos os comandos, na ordem do registro."""
        return {id_comando: self.atalho(id_comando) for id_comando in self._comandos}

    def definir_atalhos(self, mapa: dict[str, str]) -> None:
        """Troca vários atalhos de uma vez (janela de configurações, D.1). Confere conflitos no
        resultado final, de modo que trocar os atalhos de dois comandos entre si é permitido.
        Atalho igual ao padrão não é gravado (segue o padrão se ele mudar numa versão futura)."""
        for id_comando in mapa:
            self.obter(id_comando)
        final = self.atalhos() | {i: sequencia_normalizada(t) for i, t in mapa.items()}
        conflitos = conflitos_de_atalho(final)
        if conflitos:
            id_comando = ([i for i in mapa if i in conflitos] or list(conflitos))[0]
            outro = conflitos[id_comando][0]
            raise ConflitoDeAtalho(f"{final[id_comando]} já é o atalho de '{self.obter(outro).rotulo}'")
        for id_comando, texto in mapa.items():
            normalizada = sequencia_normalizada(texto)
            if normalizada == sequencia_normalizada(self.obter(id_comando).atalho_padrao):
                self.configuracoes.remove(f"atalhos/{id_comando}")
            else:
                self.configuracoes.setValue(f"atalhos/{id_comando}", normalizada)
            if id_comando in self._qactions:
                self._qactions[id_comando].setShortcut(QKeySequence(normalizada))
        self.configuracoes.sync()
        self.atalhosAlterados.emit()

    def definir_atalho(self, id_comando: str, sequencia: str) -> None:
        normalizada = QKeySequence(sequencia).toString() if sequencia else ""
        if normalizada:
            for outro in self._comandos:
                if outro != id_comando and QKeySequence(self.atalho(outro)).toString() == normalizada:
                    raise ConflitoDeAtalho(f"{normalizada} já é o atalho de '{self.obter(outro).rotulo}'")
        self.configuracoes.setValue(f"atalhos/{id_comando}", normalizada)
        self.configuracoes.sync()
        if id_comando in self._qactions:
            self._qactions[id_comando].setShortcut(QKeySequence(normalizada))
        self.atalhosAlterados.emit()

    def restaurar_atalhos_padrao(self) -> None:
        self.configuracoes.remove("atalhos")
        self.configuracoes.sync()
        for id_comando, acao in self._qactions.items():
            acao.setShortcut(QKeySequence(self.atalho(id_comando)))
        self.atalhosAlterados.emit()

    def qaction(self, id_comando: str, pai: QObject) -> QAction:
        """QAction do comando, com ícone e atalho efetivo (criada uma vez)."""
        if id_comando not in self._qactions:
            comando = self.obter(id_comando)
            acao = QAction(icone(comando.icone), comando.rotulo, pai)
            acao.setObjectName(f"acao_{id_comando}")
            acao.setShortcut(QKeySequence(self.atalho(id_comando)))
            acao.triggered.connect(lambda _=False, i=id_comando: self.executar(i))
            self._qactions[id_comando] = acao
        return self._qactions[id_comando]
