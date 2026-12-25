"""R.16 (Eng. Rodrigo, 25/12/2026): «Abrir editor de armaduras» no botão direito da planta e do 3D (na peça de aço, «Abrir
detalhamento da peça»), e o botão Armaduras › Armaduras, que faz o mesmo com o elemento escolhido.

Métodos da `JanelaPrincipal`; `self` é sempre ela. O desenho do elemento é achado por `estructo.detalhe_do_elemento`. Sem ele, o
Detalhar elementos daquele tipo roda antes (vigas e lajes, só no pavimento do elemento); pilar, sapata e bloco sem processamento são
dimensionados primeiro, para não abrir com a armadura de partida.
"""
from __future__ import annotations

from PySide6.QtWidgets import QMenu, QMessageBox

SEM_FABRICACAO = "O detalhamento das peças de aço ainda não está nesta versão"


class ArmadurasElementoMixin:
    # tipo de detalhamento → (processamentos da janela, grupo do processamento, título)
    ANTES_DE_DETALHAR = {"pilares": ("processamentos_pilares", "pilares", "Dimensionar pilares"),
                         "sapatas": ("processamentos_sapatas", "sapatas", "Dimensionar sapatas"),
                         "blocos": ("processamentos_blocos", "blocos", "Dimensionar blocos")}

    def _elemento_armado(self, ident: str):
        """(tipo, id do pavimento, objeto) de quem leva a armadura de `ident`; None se nada nele se detalha."""
        from estructo import detalhe_do_elemento as de
        achado = self._elemento_do_modelo(ident)
        if achado is None:
            return None
        achado = de.dono(self._edificio_de_trabalho(), *achado)
        return achado if de.tipos_de_detalhe(achado[0], achado[2]) else None

    def acao_armaduras(self, menu: QMenu, ident: str, um_so: bool = True):
        """Põe no menu do botão direito a opção que abre o desenho do elemento, quando o tipo dele se detalha."""
        from estructo import detalhe_do_elemento as de
        achado = self._elemento_armado(ident)
        if achado is None:
            return None
        aco = de.de_aco(achado[2])
        acao = menu.addAction("Abrir detalhamento da peça" if aco else "Abrir editor de armaduras",
                              lambda: self.abrir_armaduras_do_elemento(ident))
        acao.setObjectName("abrirArmaduras")
        falta = aco and not self._ha_fabricacao()
        acao.setToolTip(SEM_FABRICACAO if falta else "O desenho de fabricação da peça" if aco else
                        "O detalhe do elemento no editor de armaduras; sem ele, é gerado antes")
        acao.setEnabled(um_so and not falta)
        return acao

    @staticmethod
    def _ha_fabricacao() -> bool:
        from estructo import detalhe_do_elemento as de
        from estructo.aplicacoes import detalhar as dtl
        return de.METALICAS in dtl.TIPOS

    def abrir_armaduras_da_selecao(self) -> bool:
        """Armaduras › Armaduras (pedido de 23/11/2026: «deixe liberado os editores de armadura para todos os
        elementos»): o elemento escolhido na planta ou no 3D."""
        ids = [i for i in self._selecao_3d if i] if self.projeto is not None else []
        if self._edificio_de_trabalho() is None or not ids:
            self.statusBar().showMessage("Armaduras: escolha um elemento na planta (pilar, viga, laje, sapata, bloco, "
                                         "muro ou escada); a pasta do tipo na árvore também abre o editor", 6000)
            return False
        return self.abrir_armaduras_do_elemento(ids[0])

    def abrir_armaduras_do_elemento(self, ident: str) -> bool:
        """Abre o desenho do elemento no editor de armaduras, gerando-o antes se preciso. False: não há o que abrir."""
        from estructo import detalhe_do_elemento as de
        e, achado = self._edificio_de_trabalho(), self._elemento_armado(ident)
        if achado is None:
            self.statusBar().showMessage("Armaduras: o escolhido não é um elemento armado", 5000)
            return False
        tipo, pav_id, obj = achado
        if de.de_aco(obj) and not self._ha_fabricacao():
            self.statusBar().showMessage(SEM_FABRICACAO, 6000)
            return False
        aqui = pav_id or self.pavimento_atual or ""
        docs, avisos = de.documentos(e, tipo, obj, pav_id, aqui), []
        for t in () if docs else de.tipos_de_detalhe(tipo, obj):
            if t in self.ANTES_DE_DETALHAR:
                guardados, grupo, titulo = self.ANTES_DE_DETALHAR[t]
                if self._do_processamento(lambda g=guardados: getattr(self, g).get(e.id), grupo, titulo) is None:
                    return False                        # cancelado, ou com o erro que o processamento já mostrou
            r = self.detalhar_elementos([t], pavimentos=frozenset({pav_id})) if t in de.DO_PAVIMENTO and pav_id else \
                self.detalhar_elementos([t])
            avisos += getattr(r, "avisos", ())
            docs = de.documentos(e, tipo, obj, pav_id, aqui)
            if docs:
                break
        if not docs:
            self._avisar_sem_detalhe(obj.nome, avisos)
            return False
        self.abrir_detalhe(docs[0].id)
        return True

    def _avisar_sem_detalhe(self, nome: str, avisos) -> None:
        from estructo_ui.textos_tela import nas_unidades_da_tela, sem_codigos
        dele = [a for a in avisos if nome in a.replace(":", " ").replace(",", " ").split()][:4]
        motivo = "\n".join(nas_unidades_da_tela(sem_codigos(a)) for a in dele) or \
            "O detalhamento não gerou o desenho deste elemento."
        QMessageBox.information(self, "Editor de armaduras", f"{nome}: sem detalhe para abrir.\n\n{motivo}")
