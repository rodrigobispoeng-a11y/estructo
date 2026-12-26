"""MET.22g e MET.22e: as vistas criadas para a prancha, na janela principal. Cria a vista da seleção, de um grupo, de um eixo, de uma região ou
de uma ligação; a janela «Vistas da prancha» mostra e edita. Cada mudança é um comando de domínio, com desfazer."""
from __future__ import annotations

import copy
import math
from dataclasses import replace

import shiboken6
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication

from estructo.modelo import comandos as cm
from estructo.modelo import vistas_desenho as vd
from estructo_ui.tema.qt import icone

ESCOLHA = "Escolha antes as peças na planta, no 3D ou na vista de trabalho"
DESENHOS = {vd.ELEVACAO: "vista_elevacao", vd.CORTE: "vista_corte", vd.PLANTA: "vista_topo", vd.PERSPECTIVA: "vista_iso", vd.LIGACAO: "vista_ligacao"}


class ControleVistasDesenho:
    def __init__(self, janela) -> None:
        self.j = janela
        self.janela = None
        self._obra = None                           # (edifício, `metalica_desenho.Obra`): a estrutura montada, até o modelo mudar

    # --- estado -------------------------------------------------------------------------------------------------------
    @property
    def edificio(self):
        return self.j._edificio_de_trabalho()  # noqa: SLF001

    @property
    def cabe(self) -> bool:
        from estructo.modelo.pre_moldado import e_metalico
        return self.edificio is not None and e_metalico(self.edificio)

    def vistas(self) -> list[vd.VistaDesenho]:
        return self.edificio.vistas_desenho if self.edificio is not None else []

    def vista(self, ident: str) -> vd.VistaDesenho | None:
        return next((v for v in self.vistas() if v.id == ident), None)

    def obra(self):
        """A estrutura montada para os desenhos, uma vez por estado do modelo. None sem peças de aço."""
        from estructo.aplicacoes import metalica_desenho as md
        e = self.edificio
        if self._obra is None or self._obra[0] is not e:
            QGuiApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)       # ~2 s numa obra de 440 ligações
            try:
                self._obra = (e, md.montar(e, getattr(self.j.projeto, "criterios", ())))
            finally:
                QGuiApplication.restoreOverrideCursor()
        return self._obra[1]

    def obra_pronta(self, edificio, obra) -> None:
        """A que outra parte da janela já montou para o estado atual do modelo."""
        if edificio is self.edificio:
            self._obra = (edificio, obra)

    def modelo_mudou(self, so_elas: bool = False) -> None:
        if not so_elas:
            self._obra = None
        if self._aberta():
            self.janela.atualizar_logo()

    def _aberta(self) -> bool:
        return self.janela is not None and shiboken6.isValid(self.janela) and self.janela.isVisible()

    def avisar(self, texto: str) -> None:
        self.j.statusBar().showMessage(texto, 8000)

    # --- comandos -----------------------------------------------------------------------------------------------------
    def criar(self, vista: vd.VistaDesenho) -> str:
        """Põe a vista no projeto, com nome livre, e a escolhe na janela. Devolve o id; vazio se foi recusada."""
        vista = replace(vista, nome=vd.nome_livre(self.vistas(), vista.nome or vista.tipo))
        if not self.j._executar_dominio(cm.criar(self.edificio, vista)):  # noqa: SLF001
            return ""
        self.avisar(f"Vista «{vista.nome}» criada. Ela entra na folha pelo «Gerar detalhamento»")
        self.abrir(vista.id)
        return vista.id

    def alterar(self, ident: str, nova: vd.VistaDesenho) -> bool:
        antiga = self.vista(ident)
        campos = {c: v for c, v in vars(nova).items() if c not in ("id", "revisao") and v != getattr(antiga, c)} if antiga is not None else {}
        if not campos:
            return False
        if "nome" in campos and any(v.nome.strip().casefold() == nova.nome.strip().casefold() and v.id != ident for v in self.vistas()):
            self.avisar(f"Já existe uma vista com o nome {nova.nome}")
            return False
        return self.j._executar_dominio(cm.alterar(self.edificio, ident, **campos))  # noqa: SLF001

    def duplicar(self, ident: str) -> str:
        v = self.vista(ident)
        return self.criar(replace(copy.deepcopy(v), id=vd.VistaDesenho().id)) if v is not None else ""

    def apagar(self, ident: str) -> bool:
        return self.vista(ident) is not None and self.j._executar_dominio(cm.apagar(self.edificio, [ident]))  # noqa: SLF001

    # --- vistas novas -------------------------------------------------------------------------------------------------
    def _ajustada(self, vista: vd.VistaDesenho) -> vd.VistaDesenho:
        from estructo.aplicacoes import metalica_criadas as mk
        obra = self.obra()
        return mk.ajustada(self.edificio, obra.cena, vista) if obra is not None else vista

    def _escolhidos(self) -> list[str]:
        from estructo.modelo.layers_modelo import dos_elementos
        return sorted(self.j._selecao_3d & dos_elementos(self.edificio).keys()) if self.cabe else []  # noqa: SLF001

    def _do_tipo(self, vista: vd.VistaDesenho, tipo: str) -> vd.VistaDesenho:
        return self._ajustada(vd.com_tipo(vista, tipo))

    def nova_da_selecao(self, tipo: str = vd.PERSPECTIVA) -> str:
        """Só as peças escolhidas aparecem; a caixa as acompanha."""
        ids = self._escolhidos()
        if not ids:
            self.avisar(ESCOLHA)
            return ""
        return self.criar(self._do_tipo(vd.VistaDesenho(nome=f"{tipo} da seleção", elementos=ids, acompanha=True), tipo))

    def nova_do_grupo(self, grupo_id: str, tipo: str = vd.PERSPECTIVA) -> str:
        g = next((g for g in self.edificio.grupos_3d if g.id == grupo_id), None)
        if g is None:
            return ""
        return self.criar(self._do_tipo(vd.VistaDesenho(nome=g.nome, grupo_id=g.id, acompanha=True), tipo))

    def nova_do_eixo(self, plano, tipo: str = vd.ELEVACAO) -> str:
        return self.criar(vd.do_eixo(self.edificio, plano, tipo))

    def nova_da_regiao(self, a, b, tipo: str = vd.ELEVACAO) -> str:
        return self.criar(replace(vd.da_regiao(self.edificio, a, b, tipo), nome=f"{tipo} da região"))

    def nova_da_ligacao(self, lugar, vistas=None) -> str:
        from estructo.aplicacoes import metalica_criadas as mk
        return self.criar(mk.da_ligacao(lugar, mk.titulo_do_lugar(lugar), vistas))

    def ligacoes_da_selecao(self) -> list:
        """Os nós das peças escolhidas: primeiro os que têm mais delas, depois os mais perto."""
        from estructo.aplicacoes import metalica_criadas as mk
        from estructo.modelo.conjunto_de_pecas import anexadas
        obra, ids = self.obra() if self.cabe else None, frozenset(self._escolhidos())
        if obra is None or not ids:
            return []
        achados = [x for x in obra.lugares if ids & set(x.elementos)]
        if not achados:                              # a chapa e o parafuso não são do nó: vale o conjunto deles
            ids_nos = anexadas(self.edificio, ids).ids
            achados = [x for x in obra.lugares if ids_nos & set(x.elementos)]
        cantos = [c.caixa for p in obra.cena.pecas if mk._da_peca(p, ids) for c in p.corpos]  # noqa: SLF001
        if cantos:
            meio = [(min(c[0][k] for c in cantos) + max(c[1][k] for c in cantos)) / 2 for k in range(3)]
        else:
            meio = [0.0] * 3
        return sorted(achados, key=lambda x: (-len(ids & set(x.elementos)), round(math.dist(meio, x.ponto), 3)))

    def pedir_ligacao(self) -> str:
        """A lista dos nós, com os da seleção na frente, e as vistas que vão para a folha."""
        from estructo_ui.janelas.vistas_desenho import EscolherLigacao
        obra = self.obra() if self.cabe else None
        if obra is None or not obra.lugares:
            self.avisar("O modelo ainda não tem ligações nem bases de pilar para detalhar")
            return ""
        d = EscolherLigacao(obra.lugares, self.ligacoes_da_selecao(), self.janela if self._aberta() else self.j)
        return self.nova_da_ligacao(d.lugar(), d.vistas()) if d.exec() and d.lugar() is not None else ""

    def angulo_da_tela(self) -> tuple[float, float] | None:
        """(azimute, elevação) em graus de onde se olha a vista 3D aberta."""
        vista = next((v for v in reversed(self.j._vistas_3d()) if v.isVisible()), None)  # noqa: SLF001
        if vista is None:
            return None
        cam = vista.renderer.camera()
        x, y, z = (p - a for p, a in zip(cam.posicao, cam.alvo))
        plano = math.hypot(x, y)
        if plano < 1e-9:                             # de cima: o lado de baixo da tela é o de quem olha
            return (math.degrees(math.atan2(-cam.cima[1], -cam.cima[0])), 90.0 if z > 0 else -90.0)
        return round(math.degrees(math.atan2(y, x)), 1), round(math.degrees(math.atan2(z, plano)), 1)

    # --- telas --------------------------------------------------------------------------------------------------------
    def abrir(self, ident: str = ""):
        from estructo_ui.janelas.vistas_desenho import JanelaVistasDesenho
        if not self.cabe:
            self.avisar("As vistas da prancha são do edifício metálico")
            return None
        if self.janela is None or not shiboken6.isValid(self.janela):
            self.janela = JanelaVistasDesenho(self, self.j)
        self.janela.show()
        self.janela.raise_()
        self.janela.activateWindow()
        self.janela.atualizar(ident)
        return self.janela

    def no_menu(self, menu) -> None:
        """O que o botão direito oferece no edifício metálico."""
        if not self.cabe:
            return
        tem = bool(self._escolhidos())
        sub = menu.addMenu(icone("vista_desenho"), "Vista para a prancha")
        sub.setObjectName("menuVistasDesenho")
        for tipo in (vd.PERSPECTIVA, vd.ELEVACAO, vd.CORTE, vd.PLANTA):
            sub.addAction(icone(DESENHOS[tipo]), f"{tipo} da seleção", lambda t=tipo: self.nova_da_selecao(t)).setEnabled(tem)
        sub.addAction(icone(DESENHOS[vd.LIGACAO]), "Detalhe de uma ligação…", self.pedir_ligacao)
        sub.addSeparator()
        sub.addAction(icone("vista_desenho"), "Vistas da prancha…", self.abrir)
        menu.addAction(icone("detalhar_selecao"), "Detalhar a seleção…", self.j.detalhar_selecao).setEnabled(tem)
