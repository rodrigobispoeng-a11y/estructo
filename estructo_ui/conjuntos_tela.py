"""MET.26: «Selecionar conjunto» na janela principal. A peça de aço escolhida leva o conjunto inteiro, que fica em vermelho na planta, no 3D
e nas vistas de trabalho, e pode ser oculto ou isolado pelo mesmo estado da caixa de layers (`layers_tela.ControleLayers`)."""
from __future__ import annotations

from PySide6.QtWidgets import QMenu

from estructo.modelo.conjunto_de_pecas import ConjuntoMarcado, anexadas
from estructo_ui.tema.qt import icone

ESCOLHA = "Escolha antes uma peça de aço (perfil, chapa ou parafuso) e repita o comando"


class ControleConjuntos:
    def __init__(self, janela) -> None:
        self.j = janela
        self.marcado = ConjuntoMarcado()

    def _da_selecao(self):
        e = self.j._edificio_de_trabalho()  # noqa: SLF001
        achado = anexadas(e, self.j._selecao_3d) if e is not None else None  # noqa: SLF001
        if achado is None or not achado.ids:
            self.j.statusBar().showMessage(ESCOLHA, 8000)
            return None
        return achado

    def selecionar(self) -> bool:
        """Marca todas as peças dos conjuntos das escolhidas. As que não se veem e as de layer bloqueado ficam de fora, como em toda seleção."""
        achado = self._da_selecao()
        if achado is None:
            return False
        layers = self.j.layers.atual()
        ids = frozenset(i for i in achado.ids if layers.escolhivel(i))
        self.marcado.ids = ids if len(ids) > 1 else frozenset()          # a peça sozinha não é conjunto
        self.j._chaves_3d = None  # noqa: SLF001 — o elemento inteiro, não a peça de um pavimento
        self.j._selecionar_do_3d(ids)  # noqa: SLF001
        fora = len(achado.ids) - len(ids)
        self.j.statusBar().showMessage(achado.texto + (f". {fora} fora da seleção, em layer oculto ou bloqueado" if fora else ""), 8000)
        return True

    def conferir(self) -> None:
        """A marca cai com a seleção: escolher de novo as mesmas peças, uma a uma, não é escolher o conjunto."""
        if not self.marcado.e_a_selecao(self.j._selecao_3d):  # noqa: SLF001
            self.marcado.ids = frozenset()

    def ocultar(self) -> bool:
        achado = self._da_selecao()
        if achado is None or not self.j.layers.aplicar("ocultar_pecas", achado.ids):
            return False
        self.j._selecionar_do_3d(frozenset())  # noqa: SLF001 — o Delete não pode apagar o que não se vê
        self.j.statusBar().showMessage(f"Oculto: {achado.texto}. «Reexibir peças» traz de volta", 8000)
        return True

    def isolar(self) -> bool:
        achado = self._da_selecao()
        if achado is None:
            return False
        self.j.layers.aplicar("isolar_pecas", achado.ids)
        self.selecionar()
        self.j.statusBar().showMessage(f"Isolado: {achado.texto}. «Reexibir peças» traz o resto de volta", 8000)
        return True

    def reexibir(self) -> bool:
        if self.j.layers.aplicar("reexibir_pecas"):
            return True
        self.j.statusBar().showMessage("Nenhuma peça oculta ou isolada", 5000)
        return False

    def menu(self, pai) -> QMenu:
        """O submenu do botão direito."""
        menu = QMenu("Conjunto de fábrica", pai)
        menu.setObjectName("menuConjunto")
        layers = self.j.layers.atual()
        for texto, desenho, funcao in (("Selecionar conjunto", "selecionar_conjunto", self.selecionar),
                                       ("Isolar conjunto", "isolar", self.isolar), ("Ocultar conjunto", "sel_ocultar", self.ocultar)):
            menu.addAction(icone(desenho), texto, funcao)
        menu.addSeparator()
        menu.addAction(icone("mostrar_tudo"), "Reexibir peças", self.reexibir).setEnabled(
            layers is not None and bool(layers.estado.pecas or layers.estado.so_pecas))
        return menu

    def tem_aco(self) -> bool:
        """Há peça de aço escolhida, num edifício metálico (D-4610)."""
        from estructo.modelo import pecas_soldadas as ps
        from estructo.modelo.pre_moldado import e_metalico
        e, ids = self.j._edificio_de_trabalho(), self.j._selecao_3d  # noqa: SLF001
        return e is not None and e_metalico(e) and bool(ids) and (any(i in ids for i in ps.pecas(e)) or any(g.id in ids for g in e.parafusos_metalicos))
