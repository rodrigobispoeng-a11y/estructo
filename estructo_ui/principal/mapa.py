"""R.12: a planta e o 3D coloridos pelo aproveitamento ou pela situação do último processamento (`estructo.mapa_aproveitamento`).

Métodos da `JanelaPrincipal`; a janela herda deste mixin, e `self` é sempre a `JanelaPrincipal`. O mapa é um só: ligado numa
vista, vale para as plantas do modelador e para as vistas 3D do edifício, com o mesmo critério e as mesmas classes ligadas."""
from __future__ import annotations

import shiboken6
from PySide6.QtGui import QColor

from estructo import mapa_aproveitamento as ma

SEM_RESULTADO = "Processe o edifício para colorir pelo aproveitamento"


class MapaAproveitamentoMixin:
    mapa_ligado = False
    mapa_criterio = ma.APROVEITAMENTO
    _mapa_desligadas: dict | None = None           # critério → classes sem cor
    _mapa_lido = None                              # (contexto, Mapa)
    _versao_do_mapa = 0                            # muda quando o `Mapa` é outro
    _mapa_do_3d = None                             # (chave, notas, cores, soldas) das vistas 3D, iguais em todas
    _soldas_montadas = None                        # MET.25e: (`Mapa`, {chave: (sólido, peças)})

    janela_etapas = None
    _mapa_antes_das_etapas = False

    def abrir_etapas_montagem(self):
        """PRE.9b: as regiões e as etapas de montagem do edifício pré-moldado."""
        from estructo.modelo.pre_moldado import e_pre_moldado
        from estructo_ui.janelas.etapas_montagem import JanelaEtapasMontagem
        e = self._edificio_de_trabalho()
        if e is None or not e_pre_moldado(e):
            self.statusBar().showMessage("As etapas de montagem são do edifício pré-moldado", 6000)
            return None
        if self._etapas_a_vista():
            self.janela_etapas.close()
        self.janela_etapas = janela = JanelaEtapasMontagem(self, e)
        self._mapa_antes_das_etapas = self.mapa_ligado
        janela.finished.connect(lambda *_: self._etapas_fechadas())
        janela.show()
        self.atualizar_mapa()
        return janela

    def _etapas_fechadas(self) -> None:
        self.mapa_ligado, self._mapa_antes_das_etapas = self._mapa_antes_das_etapas, False
        self.atualizar_mapa()

    def _etapas_a_vista(self) -> bool:
        from estructo.modelo.pre_moldado import e_pre_moldado
        janela = self.janela_etapas
        if janela is None or not shiboken6.isValid(janela) or not janela.isVisible():
            return False
        if self.projeto is None or not any(x is janela.edificio and e_pre_moldado(x) for x in self.projeto.edificios):
            self.janela_etapas = None                    # outro projeto, edifício apagado ou que deixou de ser pré-moldado
            janela.close()
            return False
        return True

    def classes_desligadas(self) -> frozenset:
        return (self._mapa_desligadas or ma.DESLIGADAS)[self.mapa_criterio]

    def alternar_mapa(self, ligar: bool) -> bool:
        """O botão da barra da vista. Devolve se ficou ligado (sem processamento nesta sessão, não liga)."""
        if ligar and self._etapas_a_vista():
            self.statusBar().showMessage("Feche a janela «Etapas de montagem» para ver o aproveitamento", 8000)
            ligar = False
        if ligar and self._mapa_do_resultado() is None:
            self.statusBar().showMessage(SEM_RESULTADO, 8000)
            ligar = False
        self.mapa_ligado = bool(ligar)
        self.atualizar_mapa()
        return self.mapa_ligado

    def escolher_criterio_do_mapa(self, criterio: str) -> None:
        self.mapa_criterio = criterio
        self.atualizar_mapa()

    def ligar_classe_do_mapa(self, chave: str, ligada: bool) -> None:
        desligadas = dict(self._mapa_desligadas or ma.DESLIGADAS)
        atuais = desligadas[self.mapa_criterio]
        desligadas[self.mapa_criterio] = atuais - {chave} if ligada else atuais | {chave}
        self._mapa_desligadas = desligadas
        self.atualizar_mapa()

    def _mapa_do_resultado(self) -> ma.Mapa | None:
        guardado = self.contexto_do_resultado()
        if guardado is None or guardado[1] is None:
            self._mapa_lido = None
            return None
        if self._mapa_lido is None or self._mapa_lido[0] is not guardado[1]:
            self._mapa_lido = (guardado[1], ma.montar(guardado[1]))
            self._mapa_do_3d = None
            self._versao_do_mapa += 1
        return self._mapa_lido[1]

    def _vistas_3d_do_mapa(self) -> list:
        """As vistas 3D do edifício; o modelo analítico, o visualizador de esforços e os ferros têm as
        próprias cores."""
        vistas = self._vistas_3d()
        if self.janelas_3d:
            from estructo_ui.vista3d.janela import JanelaVista3D
            proprias = [j.vista for j in self.janelas_3d if shiboken6.isValid(j)
                        and not (isinstance(j, JanelaVista3D) and j.contexto == "modelo")]
            vistas = [v for v in vistas if v not in proprias]
        return vistas

    def atualizar_mapa(self) -> None:
        """Leva o mapa de agora às vistas abertas (ligar, trocar o critério, processar de novo, abrir outra vista)."""
        vistas = [(p, True) for p in self._plantas()] + [(v, False) for v in self._vistas_3d_do_mapa()]
        if self._etapas_a_vista():                       # PRE.9b: as cores são as da janela até ela fechar
            self.mapa_ligado = False
        for vista, _planta in vistas:
            self._ligar_botao_do_mapa(vista)
        mapa = self._mapa_do_resultado() if self.mapa_ligado else None
        if mapa is not None and self.mapa_criterio == ma.SOLDAS and not mapa.soldas:       # o resultado novo não tem soldas
            self.mapa_criterio = ma.APROVEITAMENTO
        if mapa is None:
            self.mapa_ligado = False
        if self._etapas_a_vista():
            for vista, _planta in vistas:
                self._esconder_legenda(vista)
                vista.botao_mapa.setChecked(False)
            self.janela_etapas.pintar()
            return
        for vista, planta in vistas:
            if planta:
                self._mapa_na_planta(vista, mapa)
            else:
                self._mapa_no_3d(vista, mapa)
            vista.botao_mapa.setChecked(self.mapa_ligado)
        self.pecas_exatas.atualizar()                  # MET.22f

    def vista_3d_do_inicio_no_mapa(self) -> None:
        """A vista 3D do Início nasce na primeira vez que o edifício é mostrado nela."""
        vista = self.vista_principal.vista3d
        if vista is not None and (self.mapa_ligado or not getattr(vista, "_mapa_conectado", False)):
            self.atualizar_mapa()

    def avisar_mapa_do_modelo_mudado(self) -> None:
        """Depois de um comando: só o aviso das legendas (as cores continuam as do último processamento)."""
        if self._etapas_a_vista():
            self.janela_etapas.atualizar_em_seguida()
            return
        if not self.mapa_ligado:
            return
        mudou = self.modelo_mudou_depois_do_resultado()
        for vista in (*self._plantas(), *self._vistas_3d_do_mapa()):
            legenda = getattr(vista, "legenda_mapa", None)
            if legenda is not None and not legenda.isHidden() and legenda.mudou.isHidden() == mudou:
                legenda.mudou.setVisible(mudou)
                legenda.posicionar()

    def _ligar_botao_do_mapa(self, vista) -> None:
        if getattr(vista, "_mapa_conectado", False):
            return
        vista._mapa_conectado = True
        vista.mostrar_botao_do_mapa()
        vista.botao_mapa.clicked.connect(lambda ligado: self.alternar_mapa(ligado))

    def _mapa_na_planta(self, planta, mapa) -> None:
        e = planta.edificio
        if mapa is None or e is None or e.id != self.resultado_global[0]:
            planta.definir_mapa(None)
            self._esconder_legenda(planta)
            return
        chave = (self._versao_do_mapa, self.mapa_criterio, self.classes_desligadas())

        def notas_da(pavimento_id: str) -> dict:
            return mapa.pecas_soldadas() if self.mapa_criterio == ma.SOLDAS else mapa.da_planta(pavimento_id)
        if planta.mapa is None or getattr(planta, "_chave_do_mapa", None) != chave:
            criterio, desligadas, guardadas = self.mapa_criterio, self.classes_desligadas(), {}

            def cores(pavimento_id: str) -> dict:
                if pavimento_id not in guardadas:
                    guardadas[pavimento_id] = ma.cores(notas_da(pavimento_id), criterio, desligadas)
                return guardadas[pavimento_id]
            planta._chave_do_mapa = chave
            planta.definir_mapa(cores)
        notas = notas_da(planta.pavimento_ativo)
        ids = {f.elemento_id for f in planta.figuras if f.camada == "ativo"}
        self._mostrar_legenda(planta, planta.canvas, [n for i, n in notas.items() if i in ids])

    def _mapa_no_3d(self, vista, mapa) -> None:
        e = vista.cena.edificio
        if mapa is None or e is None or e.id != self.resultado_global[0]:
            vista.definir_mapa(None)
            self._esconder_legenda(vista)
            return
        chave = (self._versao_do_mapa, self.mapa_criterio, self.classes_desligadas())
        if self._mapa_do_3d is None or self._mapa_do_3d[0] != chave:
            soldas = self._soldas_do_mapa(mapa, e) if self.mapa_criterio == ma.SOLDAS else {}
            notas = mapa.das_soldas() if soldas else mapa.das_pecas(e)
            self._mapa_do_3d = (chave, notas, {k: QColor(c).getRgbF()[:3] for k, c in
                                               ma.cores(notas, self.mapa_criterio, self.classes_desligadas()).items()}, soldas)
        _chave, notas, cores, soldas = self._mapa_do_3d
        vista.definir_mapa(cores, soldas)
        if self._ao_lado_da_planta(vista):           # a legenda da planta vale para as duas
            self._esconder_legenda(vista)
        else:
            self._mostrar_legenda(vista, vista.area_desenho, notas.values())

    def _soldas_do_mapa(self, mapa, edificio) -> dict:
        """MET.25e: chave → (sólido, peças), montados uma vez por processamento."""
        if self._soldas_montadas is None or self._soldas_montadas[0] is not mapa:
            from estructo.geometria.pecas_de_aco import solido_da_solda
            feitos = {k: (solido_da_solda(edificio, k, s.linhas, s.perna), s.pecas) for k, s in mapa.soldas.items()}
            self._soldas_montadas = (mapa, {k: v for k, v in feitos.items() if v[0] is not None})
        return self._soldas_montadas[1]

    def _ao_lado_da_planta(self, vista) -> bool:
        for i in range(1, self.abas_centrais.count()):
            aba = self.abas_centrais.widget(i)
            if vista in getattr(aba, "vistas3d", {}).values():
                return any(shiboken6.isValid(p) and not p.isHidden() for p in aba.plantas.values())
        return False

    def _mostrar_legenda(self, vista, area, notas) -> None:
        legenda = getattr(vista, "legenda_mapa", None)
        if legenda is None:
            from estructo_ui.legenda_mapa import LegendaMapa
            legenda = vista.legenda_mapa = LegendaMapa(vista, area)
            legenda.criterioEscolhido.connect(self.escolher_criterio_do_mapa)
            legenda.classeLigada.connect(self.ligar_classe_do_mapa)
            legenda.fecharPedido.connect(lambda: self.alternar_mapa(False))
        legenda.oferecer(self._mapa_lido[1].criterios())
        legenda.mostrar(self.mapa_criterio, self._mapa_lido[1].classes(self.mapa_criterio), ma.contar(notas, self.mapa_criterio), self.classes_desligadas(),
                        self.modelo_mudou_depois_do_resultado())

    @staticmethod
    def _esconder_legenda(vista) -> None:
        legenda = getattr(vista, "legenda_mapa", None)
        if legenda is not None:
            legenda.hide()
