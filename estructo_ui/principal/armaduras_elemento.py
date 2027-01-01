"""R.16 (Eng. Rodrigo, 25/12/2026): «Abrir editor de armaduras» no botão direito da planta e do 3D (na peça de aço, MET.30, «Editar desenho do
conjunto» e «Editar desenho da peça»), e o botão Armaduras › Armaduras, que faz o mesmo com o elemento escolhido.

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
        if de.de_aco(achado[2]):
            return self._acoes_da_peca_metalica(menu, ident, achado[2], um_so)
        acao = menu.addAction("Abrir editor de armaduras", lambda: self.abrir_armaduras_do_elemento(ident))
        acao.setObjectName("abrirArmaduras")
        acao.setToolTip("O detalhe do elemento no editor de armaduras; sem ele, é gerado antes")
        acao.setEnabled(um_so)
        return acao

    def _acoes_da_peca_metalica(self, menu: QMenu, ident: str, obj, um_so: bool):
        """MET.30: o editor do desenho da peça metálica, direto no do conjunto ou no da peça simples. Devolve a primeira ação."""
        from estructo import detalhe_do_elemento as de
        falta, acoes = not self._ha_fabricacao(), []
        for qual in de.opcoes_da_peca(self._edificio_de_trabalho(), obj):
            conjunto = qual == de.CONJUNTO
            a = menu.addAction("Editar desenho do conjunto" if conjunto else "Editar desenho da peça simples" if acoes else "Editar desenho da peça",
                               lambda qual=qual: self.abrir_desenho_da_peca(ident, qual))
            a.setObjectName("editarConjunto" if conjunto else "editarPecaSimples")
            a.setToolTip(SEM_FABRICACAO if falta else "A peça com o que se solda nela na fábrica" if conjunto else "Só a peça, como sai do corte e da furação")
            a.setEnabled(um_so and not falta)
            acoes.append(a)
        return acoes[0]

    def abrir_desenho_da_peca(self, ident: str, qual: str) -> bool:
        """Abre no editor o desenho do conjunto ou o da peça simples, gerando-o antes se preciso."""
        from estructo import detalhe_do_elemento as de
        e, achado = self._edificio_de_trabalho(), self._elemento_armado(ident)
        if achado is None or not self._ha_fabricacao():
            self.statusBar().showMessage(SEM_FABRICACAO if achado else "O escolhido não é uma peça metálica com desenho", 6000)
            return False
        obj, avisos = achado[2], []
        if de.desenhos_da_peca(e, obj) == (None, None):
            avisos = list(getattr(self.detalhar_elementos([de.METALICAS]), "avisos", ()))
        conjunto, simples = de.desenhos_da_peca(e, obj)
        doc = conjunto if qual == de.CONJUNTO else simples
        if doc is None and qual == de.PECA and conjunto is not None and not de.e_chapa(obj):
            doc = self._gerar_peca_simples(e, conjunto)
        doc = doc or conjunto or simples
        if doc is None:
            self._avisar_sem_detalhe(obj.nome, avisos)
            return False
        self.abrir_detalhe(doc.id)
        return True

    def _gerar_peca_simples(self, e, conjunto):
        """O desenho só do perfil do conjunto, criado com desfazer; None se a peça não tem perfil próprio (a barra da treliça)."""
        from dataclasses import replace

        from estructo.aplicacoes import metalica_desenho as md
        from estructo.desenho import etapas_detalhamento as etapas
        from estructo.desenho import verificacao as vf
        from estructo.modelo import comandos as cm
        doc = md.peca_simples(e, getattr(self.projeto, "criterios", ()) or (), conjunto.aplicacao.get("marca", ""))
        if doc is None:
            return None
        titulo = f"Desenho da peça simples {doc.aplicacao['marca']}"
        ja = next((d for d, m in md.so_do_perfil(e, getattr(self.projeto, "criterios", ()) or ()) if m is not None and m.marca == doc.aplicacao["marca"]), None)
        if ja is None:
            dif = cm.Diferenca(titulo, e.id, criados=(cm.Entrada(doc.id, "DocumentoDesenho", "", len(e.documentos), doc),))
        elif ja.verificacao != vf.GERADA:                     # AS.2w: o do mesmo perfil, feito antes de a peça existir e já editado
            self.statusBar().showMessage(f"{ja.nome} foi editado ou verificado e ainda não conta esta peça: use «Refazer do modelo» para incluí-la", 8000)
            return ja
        else:
            # o mesmo desenho, com esta peça, o nome de agora e a escala que ele tinha
            dif = replace(etapas.estrutura_metalica(self.projeto, e, md.Escolha(desenhos=frozenset({doc.nome}))).diferenca, descricao=titulo)
        return next((d for d in e.documentos if d.id == (doc if ja is None else ja).id), None) if self._executar_dominio(dif) else None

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
        if de.de_aco(obj):
            return self.abrir_desenho_da_peca(ident, de.CONJUNTO)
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
