"""T.7e: as duas opções de armadura do «Gerar detalhamento» na obra importada do TQS (`aplicacoes.origem_armaduras`).

Mixin da `JanelaPrincipal`, como os outros de `estructo_ui.principal`.
"""
from __future__ import annotations

from estructo.aplicacoes import origem_armaduras as oa


class OrigemDasArmadurasMixin:
    def armaduras_da_opcao(self, edificio, opcao: str) -> bool:
        """Põe os detalhes do edifício na `opcao` escolhida na janela; False = parou (cancelado, bloqueado ou recusado) e nada
        mudou. "" (obra sem armadura do TQS): segue o fluxo de sempre."""
        self.faltas_so_tqs = []
        if opcao == oa.TQS:
            return self._so_armaduras_do_tqs(edificio)
        if opcao == oa.ESTRUCTO and (oa.origem(edificio) != oa.ESTRUCTO or oa.tem_armadura_em_uso(edificio)):
            return self._armaduras_do_processamento(edificio)
        return True

    def _confirmar_emitidos(self, edificio, diferenca) -> bool:
        nomes = oa.em_folha_emitida(edificio, diferenca)
        return not nomes or self.confirmar_detalhar(
            f"A troca muda {', '.join(nomes[:12])}{' e mais ' + str(len(nomes) - 12) if len(nomes) > 12 else ''}, que já "
            "está(ão) em folha emitida. Continuar? A folha passa a «Atualizar detalhamento». Não: nada muda.")

    def _so_armaduras_do_tqs(self, edificio) -> bool:
        from estructo_ui.janelas import em_segundo_plano
        troca = em_segundo_plano.executar(lambda: oa.trocar(self.projeto, edificio, oa.TQS),
                                          "Montando os detalhes com as armaduras importadas…", self, titulo="Gerar detalhamento")
        if not self._confirmar_emitidos(edificio, troca.diferenca):
            return False
        if not troca.diferenca.vazia and not self._executar_dominio(troca.diferenca):
            return False
        self.faltas_so_tqs = troca.faltas
        for aviso in troca.avisos:
            self.lista_processamento.addItem(f"Detalhamento: {aviso}")
        self.atualizar_pasta()
        self.redesenhar_folhas()
        return True

    def _armaduras_do_processamento(self, edificio) -> bool:
        antes = self.pilha_desfazer.index()
        from estructo_ui.janelas import em_segundo_plano
        troca = em_segundo_plano.executar(lambda: oa.trocar(self.projeto, edificio, oa.ESTRUCTO),
                                          "Guardando as armaduras importadas…", self, titulo="Gerar detalhamento")
        if not self._confirmar_emitidos(edificio, troca.diferenca) or not self._executar_dominio(troca.diferenca):
            return False
        self.processar()
        r = self.global_do_processar
        if r is None or r.cancelado or not r.tipos_detalhados:
            self.pilha_desfazer.setIndex(antes)                 # sem o processamento, a armadura do TQS volta para os elementos
            self.statusBar().showMessage("Gerar detalhamento: o edifício não foi processado; as armaduras importadas continuam", 10000)
            return False
        for aviso in troca.avisos:
            self.lista_processamento.addItem(f"Detalhamento: {aviso}")
        dif, tirados, ficaram = oa.sobras(edificio, r.tipos_detalhados)
        if not dif.vazia:
            self._executar_dominio(dif)
            self.lista_processamento.addItem("Detalhamento: sem detalhe calculado: " + ", ".join(tirados))
        if ficaram:
            self.lista_processamento.addItem("Detalhamento: ainda com a armadura importada (tipo não processado ou folha emitida): "
                                             + ", ".join(ficaram))
        return True

    def mostrar_faltas_so_tqs(self) -> None:
        """A lista do que ficou de fora ou incompleto na opção das armaduras do TQS; sem faltas, nada."""
        if not self.faltas_so_tqs:
            return
        from estructo_ui.janelas.consultas import JanelaResultadoConsulta
        linhas = oa.linhas_das_faltas(self.faltas_so_tqs)
        for rotulo, texto in linhas:
            self.lista_processamento.addItem(f"{rotulo}: {texto}")
        JanelaResultadoConsulta("Só com as armaduras do TQS: o que faltou", linhas,
                                "De fora: o elemento não tem detalhe nas folhas. Incompleto: o detalhe saiu, mas não traz toda a "
                                "armadura do TQS. Nada foi calculado nem completado.", self,
                                colunas=("Elementos", "Situação")).exec()
