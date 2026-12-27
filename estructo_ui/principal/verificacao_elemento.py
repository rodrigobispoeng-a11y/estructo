"""R.15 (Eng. Rodrigo, 25/12/2026): «Abrir verificação» no botão direito da planta e do 3D: a calculadora do elemento com os
dados e os resultados dele no último processamento (`estructo.verificacao_do_elemento`).

Métodos da `JanelaPrincipal`; a janela herda deste mixin, e `self` é sempre a `JanelaPrincipal`. Viga, pilar, laje, sapata e
bloco abrem a calculadora com o painel dos resultados no alto; os que já têm janela própria pela seleção (viga protendida,
muro, cortina, piscina, escada, viga alavanca) abrem essa janela. Elemento sem dimensionamento: o motivo, sem abrir a
calculadora com os números de exemplo dela.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMenu, QMessageBox

from estructo_ui.teclas_globais import vigiar_verificacao

CALCULADORAS = ("Viga", "Pilar", "Laje", "Sapata", "BlocoEstacas")
PELA_SELECAO = {"Muro": "calcular_muro_selecionado", "CortinaEstacas": "calcular_muro_selecionado",
                "Piscina": "calcular_piscina", "Escada": "abrir_escada", "VigaAlavanca": "abrir_alavanca"}


class SemVerificacao(ValueError):
    """O elemento não tem resultado para mostrar (a mensagem diz o motivo)."""


class VerificacaoElementoMixin:
    def _elemento_do_modelo(self, ident: str):
        """(tipo, id do pavimento, objeto) ou None."""
        from estructo.modelo import comandos as cm
        e = self._edificio_de_trabalho()
        try:
            tipo, pav_id, _i, obj = cm.localizar(e, ident)
        except (AttributeError, LookupError, cm.ComandoRecusado):
            return None
        return tipo, pav_id, obj

    def tem_verificacao(self, ident: str) -> bool:
        """O elemento é de um tipo com calculadora ou janela de cálculo."""
        achado = self._elemento_do_modelo(ident)
        return achado is not None and (achado[0] in CALCULADORAS or achado[0] in PELA_SELECAO)

    def abrir_verificacao_do_elemento(self, ident: str):
        """Abre a calculadora do elemento com os resultados dele e devolve a janela (None quando não há o que mostrar)."""
        from estructo.modelo import elementos as el
        achado = self._elemento_do_modelo(ident)
        if achado is None or not (achado[0] in CALCULADORAS or achado[0] in PELA_SELECAO):
            self.statusBar().showMessage("Este elemento não tem janela de verificação", 5000)
            return None
        tipo, pav_id, obj = achado
        aberta = self._verificacoes_abertas().get(ident)
        if aberta is not None:
            aberta.close()                              # o resultado pode ser outro: a de antes sai
        if tipo == "Viga" and el.viga_protendida(obj):
            return self.abrir_calculadora_vpro(ident)
        if tipo in PELA_SELECAO:
            if self._ids_do_modelo() != [ident]:        # essas janelas leem a seleção
                self._selecionar_do_3d_agora({ident})
            return getattr(self, PELA_SELECAO[tipo])()
        e = self._edificio_de_trabalho()
        pav = next((p for p in e.pavimentos if p.id == pav_id), None)
        try:
            janela = {"Viga": self._verificacao_da_viga, "Pilar": self._verificacao_do_pilar,
                      "Laje": self._verificacao_da_laje, "Sapata": self._verificacao_da_sapata,
                      "BlocoEstacas": self._verificacao_do_bloco}[tipo](e, pav, obj)
        except SemVerificacao as motivo:
            self._avisar_sem_verificacao(obj.nome, str(motivo))
            return None
        if janela is None:                              # cancelado, ou aberta pela viga alavanca
            return None
        vigiar_verificacao(janela)
        janela.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self._verificacoes_abertas()[ident] = janela
        janela.destroyed.connect(lambda *_, i=ident, j=janela: self._verificacoes_abertas().get(i) is j
                                 and self._verificacoes_abertas().pop(i))
        janela.show()
        janela.raise_()
        janela.activateWindow()
        return janela

    def _verificacoes_abertas(self) -> dict:
        return self.__dict__.setdefault("_janelas_verificacao", {})

    def _avisar_sem_verificacao(self, nome: str, motivo: str) -> None:
        from estructo_ui.textos_tela import nas_unidades_da_tela, sem_codigos
        QMessageBox.information(self, "Verificação do elemento",
                                f"{nome}: não há resultado para mostrar.\n\n{nas_unidades_da_tela(sem_codigos(motivo))}")

    # --- os resultados do processamento ------------------------------------------------------------------------------
    def _unidades_da_verificacao(self) -> dict:
        from estructo import unidades as un
        return {"um": un.unidade_de_apresentacao("momento"), "uf": un.unidade_de_apresentacao("forca")}

    def _do_processamento(self, ler, grupo: str, titulo: str):
        """`ler()` do que está guardado; sem ele, processa o grupo no edifício (janela de andamento, com Cancelar) e lê de
        novo. None: cancelado ou com o erro que o próprio processamento mostrou."""
        achado = ler()
        if achado is not None:
            return achado
        from estructo import execucao_global as eg
        r = self.processar_global(eg.DIMENSIONAR[grupo], titulo, self._edificio_de_trabalho())
        return None if r is None or r.cancelado else ler()

    def _verificacao_da_viga(self, e, pav, viga):
        from estructo import verificacao_do_elemento as ve
        from estructo.vigas import processamento as pv
        from estructo_ui.janelas.calculadora_viga import JanelaCalculadoraViga
        proc = self._do_processamento(lambda: self.processamentos_vigas.get(pav.id), "vigas", "Dimensionar vigas")
        if proc is None:
            return None
        vp = proc.vigas.get(viga.id)
        if vp is None:
            raise SemVerificacao("a viga não entrou no último processamento; processe o edifício de novo.")
        v = ve.da_viga(vp, pav.nome, **self._unidades_da_verificacao(), caa=e.caa_projeto,
                       brita=pv.parametros_armacao(self.projeto, e, viga).brita)
        if not v.linhas:
            raise SemVerificacao("; ".join(v.motivos))
        janela = JanelaCalculadoraViga(self)
        janela.mostrar_elemento(v, self.processamento_desatualizado("processamentos_vigas", pav.id))
        return janela

    def _verificacao_do_pilar(self, e, _pav, pilar):
        from estructo import verificacao_do_elemento as ve
        from estructo_ui.janelas.calculadora_pilar import JanelaCalculadoraPilar
        proc = self._do_processamento(lambda: self.processamentos_pilares.get(e.id), "pilares", "Dimensionar pilares")
        if proc is None:
            return None
        pp = proc.pilares.get(pilar.id)
        if pp is None or not pp.lances:
            raise SemVerificacao("o pilar não entrou no último processamento; processe o edifício de novo.")
        janela = JanelaCalculadoraPilar(self)
        janela.mostrar_elemento(
            ve.do_pilar(pp, **self._unidades_da_verificacao()),
            lambda la: ve.dados_do_lance(e, pilar, la, self.opcoes_do_pilar(e, pilar, la.lance_id)),
            self.processamento_desatualizado("processamentos_pilares", e.id))
        return janela

    def _verificacao_da_laje(self, e, pav, laje):
        from estructo import unidades as un
        from estructo import verificacao_do_elemento as ve
        from estructo_ui.janelas.calculadora_laje import CalculadoraLaje
        lp = self._laje_processada(e, pav, laje)
        if lp is None:
            return None
        v = ve.da_laje(lp, pav.nome, un.unidade_de_apresentacao("momento"))
        if not v.linhas:
            raise SemVerificacao("; ".join(v.motivos))
        janela = CalculadoraLaje(calcular_ao_abrir=False)      # janela própria: é um QWidget
        janela.mostrar_elemento(v, ve.LajeDoEdificio(self.projeto, e, pav, lp), ve.dados_da_laje(e, pav, laje, lp),
                                self.modelo_mudou_depois_do_resultado())
        return janela

    def _laje_processada(self, e, pav, laje):
        """A `LajeProcessada` do último global ou, se ele foi só de esforços, a laje dimensionada agora com a grelha dele."""
        guardado = getattr(self, "resultado_global", None)
        if guardado is not None and guardado[0] == e.id:
            proc = (getattr(guardado[1], "lajes", None) or {}).get(pav.id)
            if proc is not None and laje.id in proc.lajes:
                return proc.lajes[laje.id]
        from estructo.lajes import processamento as pl
        from estructo_ui.janelas import em_segundo_plano
        from estructo_ui.resultado_do_global import grelha_do_global
        vigas = self._do_processamento(lambda: self.processamentos_vigas.get(pav.id), "vigas", "Resolver a grelha")
        if vigas is None:
            return None
        grelha = grelha_do_global(self.projeto, e, pav.id, self) or vigas
        proc = em_segundo_plano.executar(
            lambda: pl.processar_pavimento(self.projeto, e, pav.id, proc=grelha, lajes=[laje.id]),
            f"Dimensionando a laje {laje.nome}…", self, titulo="Verificação da laje")
        lp = proc.lajes.get(laje.id)
        if lp is None:
            raise SemVerificacao("a laje não foi dimensionada; confira os avisos do processamento.")
        return lp

    def _verificacao_da_sapata(self, e, pav, sapata):
        from estructo import verificacao_do_elemento as ve
        alavanca = next((va for va in pav.vigas_alavanca if sapata.id in (va.sapata_divisa, va.equilibrio)), None)
        if alavanca is not None:                        # a sapata é calculada junto com a viga alavanca
            self.abrir_verificacao_do_elemento(alavanca.id)
            return None
        proc = self._do_processamento(lambda: self.processamentos_sapatas.get(e.id), "sapatas", "Dimensionar sapatas")
        if proc is None:
            return None
        corrida = proc.corridas.get(sapata.id)
        if corrida is not None:
            if corrida.erro:
                raise SemVerificacao(corrida.erro)
            raise SemVerificacao("a sapata corrida é verificada por metro: veja a página dela em Relatórios.")
        sp = proc.sapatas.get(sapata.id)
        if sp is None or sp.resultado is None:
            raise SemVerificacao(sp.erro if sp is not None else
                                 "a sapata não entrou no último processamento; processe o edifício de novo.")
        janela = self._janela_da_sapata(e, pav, sapata)
        janela.mostrar_elemento(
            ve.das_combinacoes(sapata.id, f"Sapata {sapata.nome}", sp.combinacoes, {p.id: p.nome for p in e.pilares},
                               **self._unidades_da_verificacao(), ok=sp.ok, motivos=[sp.erro] if sp.erro else ()),
            sp, self.processamento_desatualizado("processamentos_sapatas", e.id))
        return janela

    def _verificacao_do_bloco(self, e, pav, bloco):
        from estructo import verificacao_do_elemento as ve
        proc = self._do_processamento(lambda: self.processamentos_blocos.get(e.id), "blocos", "Dimensionar blocos")
        if proc is None:
            return None
        bp = proc.blocos.get(bloco.id)
        if bp is None or bp.resultado is None or not bp.combinacoes:
            raise SemVerificacao((bp.erro if bp is not None else None) or
                                 "o bloco não entrou no último processamento; processe o edifício de novo.")
        try:
            janela = self._janela_do_bloco(e, pav, bloco)
        except ValueError as erro:
            raise SemVerificacao(str(erro)) from erro
        janela.mostrar_elemento(
            ve.das_combinacoes(bloco.id, f"Bloco {bloco.nome}", bp.combinacoes, {p.id: p.nome for p in e.pilares},
                               **self._unidades_da_verificacao(), ok=bp.ok, motivos=[bp.erro] if bp.erro else ()),
            bp, self.processamento_desatualizado("processamentos_blocos", e.id))
        return janela

    # --- menu do botão direito no 3D ---------------------------------------------------------------------------------
    def acao_verificacao(self, menu: QMenu, ident: str, um_so: bool = True):
        """Põe «Abrir verificação» no menu do botão direito quando o tipo do elemento tem calculadora."""
        if not self.tem_verificacao(ident):
            return None
        acao = menu.addAction("Abrir verificação", lambda: self.abrir_verificacao_do_elemento(ident))
        acao.setObjectName("abrirVerificacao")
        acao.setToolTip("A calculadora do elemento com os dados e os resultados do último processamento")
        acao.setEnabled(um_so)
        return acao

    def menu_do_3d(self, vista, ident: str) -> QMenu:
        """Botão direito num elemento da vista 3D (já selecionado): verificação, armaduras, propriedades e o que aparece na vista."""
        menu = QMenu(vista)
        menu.setObjectName("menuVista3d")
        self.acao_verificacao(menu, ident, len(self._ids_do_modelo()) == 1)
        self.acao_armaduras(menu, ident, len(self._ids_do_modelo()) == 1)
        menu.addAction("Propriedades", lambda: self._mostrar_propriedades(flutuante=True)).setEnabled(
            bool(self._ids_do_modelo()))
        menu.addSeparator()
        menu.addAction("Ocultar", vista.ocultar_selecao)
        menu.addAction("Isolar", vista.isolar_selecao)
        menu.addAction("Mostrar tudo", vista.mostrar_tudo)
        return menu

    def _ligar_menu_do_3d(self, emissor) -> None:
        """`emissor`: a vista 3D ou o editor que repassa o `menuPedido3d` dela."""
        emissor.menuPedido3d.connect(lambda vista, gpos, ident: self.menu_do_3d(vista, ident).popup(gpos))
