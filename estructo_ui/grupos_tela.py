"""MET.22g: os grupos com nome na janela principal. O que se escolhe na planta, no 3D ou na vista de trabalho entra e sai de um grupo, que se
oculta, bloqueia, isola e reexibe em todas as telas. São os mesmos do organizador da vista 3D (`modelo.organizador`), guardados no projeto;
cada mudança é um comando de domínio, com desfazer."""
from __future__ import annotations

import shiboken6
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QInputDialog, QMenu

from estructo.modelo import comandos as cm
from estructo.modelo import organizador as org
from estructo_ui.tema.qt import icone

ESCOLHA = "Escolha antes os elementos na planta, no 3D ou na vista de trabalho"


class ControleGrupos(QObject):
    mudou = Signal()

    def __init__(self, janela) -> None:
        super().__init__(janela)
        self.j = janela
        self.caixa = None
        self.com_conjunto = True                    # a peça de aço leva o conjunto soldado dela

    # --- estado -------------------------------------------------------------------------------------------------------
    @property
    def edificio(self):
        return self.j._edificio_de_trabalho()  # noqa: SLF001

    def grupos(self) -> list[org.GrupoOrganizador]:
        e = self.edificio
        return list(e.grupos_3d) if e is not None else []

    def grupo(self, ident: str) -> org.GrupoOrganizador | None:
        return next((g for g in self.grupos() if g.id == ident), None)

    def _escolhidos(self) -> frozenset[str]:
        """Os elementos da seleção que podem ficar num grupo, com o conjunto soldado das peças de aço."""
        from estructo.modelo.conjunto_de_pecas import anexadas
        from estructo.modelo.layers_modelo import dos_elementos
        e, ids = self.edificio, frozenset(self.j._selecao_3d)  # noqa: SLF001
        if e is not None and ids and self.com_conjunto:
            ids |= anexadas(e, ids).ids
        ids = ids & dos_elementos(e).keys() if e is not None else frozenset()
        if not ids:
            self.avisar(ESCOLHA)
        return ids

    def avisar(self, texto: str) -> None:
        self.j.statusBar().showMessage(texto, 8000)

    # --- comandos -----------------------------------------------------------------------------------------------------
    def pedir_nome(self, titulo: str, nome: str) -> str | None:
        """Gancho dos testes."""
        texto, ok = QInputDialog.getText(self.caixa if self._aberta() else self.j, titulo, "Nome do grupo:", text=nome)
        return texto.strip() if ok and texto.strip() else None

    def _nome_livre(self, nome: str, menos: str = "") -> bool:
        if any(g.nome.strip().casefold() == nome.casefold() and g.id != menos for g in self.grupos()):
            self.avisar(f"Já existe um grupo com o nome {nome}")
            return False
        return True

    def novo(self, nome: str | None = None) -> org.GrupoOrganizador | None:
        ids = self._escolhidos()
        if not ids:
            return None
        nome = nome or self.pedir_nome("Novo grupo da seleção", org.nome_livre(self.grupos(), "Grupo"))
        if not nome or not self._nome_livre(nome):
            return None
        g = org.GrupoOrganizador(nome, chaves=sorted(ids))
        if not self.j._executar_dominio(cm.criar(self.edificio, g)):  # noqa: SLF001
            return None
        self.avisar(f"Grupo «{nome}» criado com {_quantos(len(ids))}")
        return self.grupo(g.id)

    def incluir(self, ident: str) -> bool:
        g, ids = self.grupo(ident), self._escolhidos()
        if g is None or not ids or g.por_regra:
            return False
        novas = org.com(g, ids)
        if set(novas) == set(g.chaves):
            self.avisar(f"A seleção já está no grupo «{g.nome}»")
            return False
        entram = len(ids - org.elementos_do_grupo(self.edificio, g))
        return self._alterar(g, f"{_quantos(entram)} a mais no grupo «{g.nome}»", chaves=novas)

    def excluir(self, ident: str) -> bool:
        """Tira a seleção do grupo. Tirar tudo apaga o grupo, se nenhuma vista o usa."""
        g, ids = self.grupo(ident), self._escolhidos()
        if g is None or not ids or g.por_regra:
            return False
        ficam = org.sem(g, ids)
        if len(ficam) == len(g.chaves):
            self.avisar(f"Nenhum elemento da seleção está no grupo «{g.nome}»")
            return False
        if not ficam:
            self.avisar(f"O grupo «{g.nome}» ficaria vazio; para tirá-lo da lista, use Apagar")
            return False
        saem = len(org.elementos_do_grupo(self.edificio, g) & ids)
        return self._alterar(g, f"{_quantos(saem)} a menos no grupo «{g.nome}»", chaves=ficam)

    def renomear(self, ident: str, nome: str | None = None) -> bool:
        g = self.grupo(ident)
        nome = nome or (self.pedir_nome("Renomear grupo", g.nome) if g is not None else None)
        return bool(g and nome and nome != g.nome and self._nome_livre(nome, g.id)) and self._alterar(g, f"Grupo renomeado: {nome}", nome=nome)

    def apagar(self, ident: str) -> bool:
        """Só o grupo; os elementos continuam no modelo."""
        g = self.grupo(ident)
        if g is None:
            return False
        usam = [v.nome for v in self.edificio.vistas_desenho if v.grupo_id == g.id]
        if usam:
            self.avisar(f"O grupo «{g.nome}» é usado por {', '.join(usam)}; apague antes a vista ou troque o grupo dela")
            return False
        if not self.j._executar_dominio(cm.apagar(self.edificio, [g.id])):  # noqa: SLF001
            return False
        self.avisar(f"Grupo «{g.nome}» apagado; os elementos continuam no modelo")
        return True

    def mostrar(self, ident: str, visivel: bool) -> bool:
        g = self.grupo(ident)
        return g is not None and g.visivel != visivel and self._alterar(g, f"Grupo «{g.nome}» {'à vista' if visivel else 'oculto'}", visivel=visivel)

    def bloquear(self, ident: str, bloqueado: bool) -> bool:
        g = self.grupo(ident)
        if g is None or g.por_regra or g.bloqueado == bloqueado:
            return False
        feito = "bloqueado: não se escolhe nem se altera" if bloqueado else "desbloqueado"
        return self._alterar(g, f"Grupo «{g.nome}» {feito}", bloqueado=bloqueado)

    def mostrar_todos(self) -> bool:
        ocultos = [g for g in self.grupos() if not g.visivel]
        if not ocultos:
            self.avisar("Nenhum grupo oculto")
            return False
        alterados = tuple(x for g in ocultos for x in cm.alterar(self.edificio, g.id, visivel=True).alterados)
        return self.j._executar_dominio(cm.Diferenca("Reexibir todos os grupos", self.edificio.id, alterados=alterados))  # noqa: SLF001

    def _alterar(self, g, aviso: str, **campos) -> bool:
        if not self.j._executar_dominio(cm.alterar(self.edificio, g.id, **campos)):  # noqa: SLF001
            return False
        self.avisar(aviso)
        return True

    # --- usar o grupo -------------------------------------------------------------------------------------------------
    def elementos(self, ident: str) -> frozenset[str]:
        g = self.grupo(ident)
        return org.elementos_do_grupo(self.edificio, g) if g is not None else frozenset()

    def selecionar(self, ident: str) -> bool:
        layers = self.j.layers.atual()
        todos = self.elementos(ident)
        ids = frozenset(i for i in todos if layers is None or layers.escolhivel(i))
        if not ids:
            self.avisar("O grupo está oculto ou bloqueado" if todos else "O grupo não tem elementos no modelo")
            return False
        self.j._chaves_3d = None  # noqa: SLF001
        self.j._selecionar_do_3d(ids)  # noqa: SLF001
        fora = len(todos) - len(ids)
        self.avisar(f"{_quantos(len(ids))} do grupo «{self.grupo(ident).nome}»" + (f"; {fora} oculto(s) ou bloqueado(s) de fora" if fora else ""))
        return True

    def isolar(self, ident: str) -> bool:
        ids = self.elementos(ident)
        if not ids:
            return False
        if not self.grupo(ident).visivel:
            self.mostrar(ident, True)
        self.j.layers.aplicar("isolar_pecas", ids)
        self.avisar(f"Só o grupo «{self.grupo(ident).nome}» à vista. «Reexibir peças» traz o resto de volta")
        return True

    # --- telas --------------------------------------------------------------------------------------------------------
    def mudaram(self) -> None:
        """Depois do comando, do desfazer ou da mudança feita no organizador: as telas seguem o olho e o cadeado."""
        layers = self.j.layers.atual()
        if layers is not None:
            layers.esquecer()
            for tela in self.j.layers._telas():  # noqa: SLF001
                tela.layers_mudaram()
            self.j.layers._soltar_o_que_sumiu(layers)  # noqa: SLF001
            self.j.layers.avisar_estado()
        self.mudou.emit()

    def _aberta(self) -> bool:
        return self.caixa is not None and shiboken6.isValid(self.caixa) and self.caixa.isVisible()

    def abrir_caixa(self):
        from estructo_ui.janelas.caixa_grupos import CaixaGrupos
        if self.edificio is None:
            self.j.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        if self.caixa is None or not shiboken6.isValid(self.caixa):
            self.caixa = CaixaGrupos(self, self.j)
        self.caixa.atualizar()
        self.caixa.show()
        self.caixa.raise_()
        self.caixa.activateWindow()
        return self.caixa

    def menu(self, pai) -> QMenu:
        """O submenu do botão direito."""
        menu = QMenu("Grupos", pai)
        menu.setObjectName("menuGrupos")
        tem = bool(self.j._selecao_3d)  # noqa: SLF001
        menu.addAction(icone("grupo_selecao"), "Novo grupo da seleção…", self.novo).setEnabled(tem)
        grupos = [g for g in self.grupos() if not g.por_regra]
        dentro = {g.id for g in grupos if tem and org.elementos_do_grupo(self.edificio, g) & self.j._selecao_3d}  # noqa: SLF001
        for titulo, desenho, quais, funcao in (("Incluir no grupo", "grupo_incluir", grupos, self.incluir),
                                               ("Excluir do grupo", "grupo_excluir", [g for g in grupos if g.id in dentro], self.excluir)):
            sub = menu.addMenu(icone(desenho), titulo)
            sub.setEnabled(tem and bool(quais))
            for g in quais:
                sub.addAction(g.nome, lambda i=g.id, f=funcao: f(i))
        menu.addSeparator()
        for g in grupos:
            sub = menu.addMenu(icone("lampada_acesa" if g.visivel else "lampada_apagada"), g.nome)
            sub.addAction(icone("selecionar"), "Selecionar", lambda i=g.id: self.selecionar(i))
            sub.addAction(icone("isolar"), "Isolar", lambda i=g.id: self.isolar(i))
            sub.addAction(icone("lampada_apagada" if g.visivel else "lampada_acesa"), "Ocultar" if g.visivel else "Reexibir",
                          lambda i=g.id, v=not g.visivel: self.mostrar(i, v))
            sub.addAction(icone("cadeado_aberto" if g.bloqueado else "cadeado_fechado"), "Desbloquear" if g.bloqueado else "Bloquear",
                          lambda i=g.id, b=not g.bloqueado: self.bloquear(i, b))
        if grupos:
            menu.addSeparator()
        menu.addAction(icone("mostrar_tudo"), "Reexibir todos os grupos", self.mostrar_todos).setEnabled(any(not g.visivel for g in self.grupos()))
        menu.addAction(icone("grupos_nomeados"), "Caixa de grupos…", self.abrir_caixa)
        return menu


def _quantos(n: int) -> str:
    return f"{n} elemento" if n == 1 else f"{n} elementos"
