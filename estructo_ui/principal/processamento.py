"""Processamento global com janela de andamento (22/11/2026).

Métodos da `JanelaPrincipal` (item 10 da revisão de otimização, 24/11/2026), copiados sem mudança de
`janela_principal.py`; a janela herda deste mixin, e `self` é sempre a `JanelaPrincipal`.
"""
from __future__ import annotations

import copy
import shiboken6
import sqlite3
import weakref
from PySide6.QtWidgets import QFileDialog
from PySide6.QtWidgets import QMessageBox
from estructo import versao as versao_programa
from estructo.modelo import Projeto
from estructo.modelo import arquivo as arquivo_projeto
from estructo.modelo import arquivo_provisorio
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo.comandos import ComandoRecusado
from estructo.modelo.comandos import Historico
from estructo.modelo.comandos import criar
from estructo_ui.janelas.durabilidade import JanelaDurabilidade
from estructo_ui.janelas.durabilidade import SubstituirDurabilidade
from estructo_ui.janelas.projeto import AssistenteNovoProjeto
from estructo_ui.navegador import EditorEmConstrucao, alvo_do_item
from estructo_ui.principal.comum import TIPOS_SELECIONAVEIS, _edificio_do_local
from estructo_ui.teclas_globais import vigiar_verificacao
from estructo_ui.tema.qt import icone
from pathlib import Path


class ProcessamentoMixin:
    # --- processamento global com janela de andamento (pedido do Eng. Rodrigo, 22/11/2026) ---------------------------
    # «Ao clicar em calcular ou nos botões verificar, o programa trava» e «o dimensionamento do edifício sempre deve
    # passar pelo processamento global; quero uma janela de progresso e andamento». Todo Dimensionar passa pelo
    # `processar_global`: o cálculo roda fora da linha da interface (`janelas.andamento`), o pórtico se resolve uma
    # vez para pilares, sapatas e blocos, e os resultados voltam aqui (Central, comandos de domínio, tabelas).
    def processar_global(self, grupos, titulo: str = "Processamento global", edificio=None, detalhar: bool = False,
                         pavimento: str = ""):
        """Roda o global de `grupos` (chaves de `estructo.processamento`) do edifício de trabalho na janela de
        andamento e aplica o resultado. Devolve o `execucao_global.ResultadoGlobal` (None sem edifício). `detalhar`:
        o Processar do plano também gera os detalhes dos grupos escolhidos (22/11/2026). Usa todos os processadores
        da máquina (pedido do Eng. Rodrigo, 22/11/2026): o cálculo roda em processos de trabalho, a tela não disputa
        com eles. `pavimento` (id, G.9): só os detalhes dessa planta, com os esforços do edifício."""
        from estructo import execucao_global as eg
        from estructo_ui.janelas.andamento import JanelaAndamento
        e = edificio or self._edificio_de_trabalho()
        if e is None or self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        self.salvar_recuperacao(forcar=True)     # 28/11/2026: o que não foi salvo fica guardado antes de um cálculo longo
        # Configurações › Geral › Processos do global (24/11/2026): 0 = automático, 1 a 15 = número fixo
        processos = eg.processos_disponiveis(int(getattr(self.preferencias, "processos_global", 0) or 0))
        self.janela_andamento = janela = JanelaAndamento(self.projeto, e, grupos, self, processos=processos,
                                                         titulo=titulo, configuracoes=self.configuracoes,
                                                         detalhar=detalhar, pavimento=pavimento)
        janela.exec()
        self.janela_andamento = None
        r = janela.resultado
        fim = getattr(janela, "_fim", None)
        duracao = None if fim is None else fim - janela._inicio
        # a janela fechada sai de vez, com a linha do cálculo terminada (pedido do Eng. Rodrigo, 24/11/2026: «ao
        # inserir um furo na viga, o programa travava e fechava»): a janela ficava filha da principal sem a referência
        # do Python, e a memória se corrompia (o Inserir furo roda o global duas vezes seguidas)
        janela.linha.wait()
        janela.setParent(None)
        janela.deleteLater()
        if r is None:
            return None
        self._aplicar_global(e, r)
        self._marcar_processamentos(e, r)
        if pavimento and r.cancelado:
            return r                   # G.9: os Relatórios e as grelhas guardadas continuam os do último global
        assinaturas_antes = (getattr(self, "assinaturas_global", None) or {}).get(e.id)
        # GD.2 (D-1990): as assinaturas do modelo ao fim do global; o Gerar detalhamento avisa a RPU mudada depois
        from estructo import processamento as prc
        # RR.12: as da análise (sem os cabos em planta, que o Gerar acrescenta e a grelha não lê)
        self.assinaturas_global = {**(getattr(self, "assinaturas_global", None) or {}),
                                   e.id: prc.assinaturas_da_analise(e, self.projeto.criterios)}
        if pavimento:                  # G.9: os grupos com detalhamento não são do edifício inteiro; só os esforços
            self._registrar_global(e, r, prc.SOMENTE_ESFORCOS, self.assinaturas_global[e.id])
            anterior = getattr(self, "resultado_global", None)
            if (anterior is not None and anterior[0] == e.id and not anterior[1].cancelado
                    and assinaturas_antes == self.assinaturas_global[e.id]):
                eg.completar(e, r, anterior[1])
        else:
            self._guardar_para_nlfg(e, r, self.assinaturas_global[e.id])   # o do pavimento isolado não serve ao NLFG
            self._registrar_global(e, r, grupos, self.assinaturas_global[e.id])
        # GD.5 (14/12/2026): o último global guardado antes da janela dos relatórios (que também o guarda): o «Gerar
        # detalhamento» reaproveita as grelhas dele mesmo sem a janela (emissão sem tela, `tools/emitir_obra`)
        self.resultado_global = (e.id, r, titulo, duracao)
        if not r.cancelado:
            self._conferir_tabela_de_cargas(e)
            self._marcar_processamentos(e, r)          # a tabela de cargas desatualizada muda a revisão, não o modelo
        # GD.9: e em disco, fora do projeto, para o «Gerar detalhamento» do projeto aberto de novo
        from estructo.analitico import memoria_grelhas as mg
        mg.guardar(e, self.assinaturas_global[e.id], dict(getattr(r, "vigas", None) or {}))
        from estructo_ui import coleta_lixo
        coleta_lixo.congelar_resultados()   # VE.14: o resultado guardado sai das coletas de ciclos depois da completa
        self.mostrar_relatorio_global(e, r, titulo, duracao)
        return r

    # atributo da janela com os processamentos → campo do `ResultadoGlobal`; os das vigas são por pavimento, os outros por edifício
    PROCESSAMENTOS_DO_EDIFICIO = {"processamentos_pilares": "pilares", "processamentos_sapatas": "sapatas",
                                  "processamentos_blocos": "blocos", "processamentos_radier": "radiers"}

    def _marcar_processamentos(self, e, r) -> None:
        """A marca do modelo de cada processamento guardado agora: um global seguinte de outros grupos não o deixa em dia."""
        marcas, marca = self.__dict__.setdefault("_marcas_processamentos", {}), self._marca_do_calculo()
        for pav_id in r.vigas:
            marcas["processamentos_vigas", pav_id] = marca
        for nome, campo in self.PROCESSAMENTOS_DO_EDIFICIO.items():
            if getattr(r, campo, None) is not None:
                marcas[nome, e.id] = marca

    def processamento_desatualizado(self, nome: str, chave: str) -> bool:
        """O modelo mudou depois do processamento guardado em `nome` (id do pavimento ou do edifício)."""
        marca = getattr(self, "_marcas_processamentos", {}).get((nome, chave))
        return self.modelo_mudou_depois_do_resultado() if marca is None else marca != self._marca_do_calculo()

    def _avisar_processamento_antigo(self, nome: str, chave: str, do_que: str) -> bool:
        """Antes de mostrar um resultado guardado: se o modelo mudou depois, a barra de estado e a lista do processamento dizem."""
        if not self.processamento_desatualizado(nome, chave):
            return False
        texto = f"O modelo mudou depois do processamento {do_que}: os valores mostrados são os de antes. Processe de novo (F5)"
        self.statusBar().showMessage(texto, 12000)
        self.lista_processamento.addItem(texto)
        return True

    def _largar_processamentos_com_erro(self, e, r) -> None:
        """O grupo ou pavimento que deu erro não mostra o resultado do processamento anterior como se fosse o de agora."""
        for pav_id in r.erros_vigas:
            self.processamentos_vigas.pop(pav_id, None)
        for nome, campo in self.PROCESSAMENTOS_DO_EDIFICIO.items():
            if {"radiers": "radier"}.get(campo, campo) in r.erros and getattr(r, campo, None) is None:
                getattr(self, nome).pop(e.id, None)

    def _esquecer_processamentos(self) -> None:
        """Outro projeto (ou o mesmo arquivo aberto de novo, com os mesmos IDs): os resultados eram do modelo anterior."""
        from estructo_ui.folha.vista_folha import AbaFolha
        for nome in ("processamentos_vigas", *self.PROCESSAMENTOS_DO_EDIFICIO, "relatorios_estabilidade", "assinaturas_global",
                     "globais_nlfg", "chaves_recalques", "_marcas_processamentos", "_calculos_muro", "_calculos_cortina",
                     "_calculos_sapata"):
            guardados = self.__dict__.get(nome)
            if guardados:
                setattr(self, nome, {})
        self.resultado_global = self._contexto_do_painel = None
        janela, self.janela_relatorio_global = getattr(self, "janela_relatorio_global", None), None
        if janela is not None and shiboken6.isValid(janela):
            janela.close()
        for i in range(self.abas_centrais.count() - 1, 0, -1):   # a folha é do edifício anterior; o modelador troca de edifício
            aba = self.abas_centrais.widget(i)
            if isinstance(aba, AbaFolha):
                self._remover_aba(i)

    def _modelador_no_edificio_novo(self) -> None:
        """O modelador que ficou aberto mostra o edifício de trabalho do projeto novo: a aba leva o nome dele, e só uma fica."""
        e = self._edificio_de_trabalho() if self.projeto is not None else None
        alvo = alvo_do_item(("pavimento", e.id, self.pavimento_atual), self._rotulos) if e is not None and self.pavimento_atual else None
        abertas = [aba for aba in map(self.abas_centrais.widget, range(1, self.abas_centrais.count()))
                   if isinstance(aba, EditorEmConstrucao) and aba.alvo.modelador]
        if alvo is None or not abertas:
            return
        for aba in abertas[1:]:
            self._remover_aba(self.abas_centrais.indexOf(aba))
        aba = abertas[0]
        aba.alvo = alvo
        i = self.abas_centrais.indexOf(aba)
        self.abas_centrais.setTabText(i, f"Modelador • {_edificio_do_local(alvo.local)}")
        self.abas_centrais.setTabToolTip(i, f"{alvo.editor} • {alvo.local}")

    def _guardar_para_nlfg(self, e, r, da_analise) -> None:
        """NLFG.2: (assinatura do modelo, pilares, vigas) do último global, se ele deu os dois até o fim. Não servem os
        `processamentos_*`: uma rodada cancelada, com erro ou só de um grupo deixa neles o do modelo antigo."""
        from estructo import execucao_global as eg
        from estructo import processamento as prc
        guardados = dict(getattr(self, "globais_nlfg", None) or {})
        guardados.pop(e.id, None)
        if (not r.cancelado and {eg.VIGAS, eg.PILARES} <= set(r.passos) and r.pilares is not None
                and r.pilares.portico is not None):
            guardados[e.id] = (prc.assinatura_do_detalhamento(e, self.projeto.criterios, da_analise), r.pilares,
                               dict(r.vigas))
        self.globais_nlfg = guardados

    def base_do_nlfg(self, e):
        """NLFG.2: (pilares, vigas) do último global completo se o modelo é o mesmo dele; senão None."""
        from estructo import processamento as prc
        guardado = (getattr(self, "globais_nlfg", None) or {}).get(e.id)
        if guardado is None or guardado[0] != prc.assinatura_do_detalhamento(e, self.projeto.criterios):
            return None
        return guardado[1:]

    def _registrar_global(self, e, r, grupos, da_analise) -> None:
        """SF.7: o edifício guarda que o global foi processado, para o plano do Processar (PRC-03); vai com o projeto
        salvo, então o registro que mudou pede salvar."""
        from estructo import execucao_global as eg
        mudou = eg.registrar(self.projeto, e, grupos, r, da_analise)
        if mudou:
            self._alteracoes_fora_das_pilhas = True
        elif mudou is None and not r.cancelado and (eg.PORTICO in r.erros or eg.VIGAS in r.erros or r.erros_vigas):
            self.lista_processamento.addItem("Global não registrado como processado: há erro no pórtico ou nas "
                                             "grelhas; corrija e processe de novo")

    def _conferir_tabela_de_cargas(self, e) -> None:
        """SF.5: as reações do global contra as da tabela geral de cargas na prancha de locação; se mudaram, a folha
        fica desatualizada."""
        from estructo.desenho import tabela_cargas_folha as tcf
        try:
            titulos = tcf.conferir(self.projeto, e)
        except Exception as erro:                 # noqa: BLE001 (a conferência não derruba o processamento)
            self.lista_processamento.addItem(f"Tabela geral de cargas: não conferida ({erro})")
            return
        if titulos:
            self.projeto.registrar_alteracao()
            self.lista_processamento.addItem("Tabela geral de cargas: as reações mudaram; atualize a folha "
                                             + ", ".join(titulos))
            if hasattr(self, "_atualizar_no_edificios"):
                self._atualizar_no_edificios()

    def mostrar_relatorio_global(self, e, r, titulo: str = "Processamento global", duracao: float | None = None):
        """Pedido do Eng. Rodrigo (22/11/2026): ao fim do global, a janela com a lista de erros, elementos sem
        dimensionamento e avisos (`estructo.relatorio_global`). Não modal; a anterior é substituída."""
        from estructo import relatorio_global as rg
        from estructo import relatorios_resultados as rr
        from estructo import resultados_grupos as rgp
        self.resultado_global = (e.id, r, titulo, duracao)
        contexto = None
        try:
            contexto = rr.Contexto(e, r, getattr(self, "central", None), e.processamento,
                                   getattr(self, "projeto", None))
            contexto.caminho_base = self.caminho_base_indices()
            rgp.registrar_grupos(e.processamento, contexto.grupos)        # R.1: assinatura de cada grupo
        except Exception as erro:                 # noqa: BLE001 (o relatório não derruba o processamento)
            self.lista_processamento.addItem(f"Relatórios: não montados ({erro})")
            contexto = None
        self._contexto_do_painel = (r, contexto, self._marca_do_calculo())
        self.mostrar_resultado_da_selecao()
        self.atualizar_mapa()                     # R.12
        return self._abrir_relatorios(rg.ocorrencias(e, r), titulo, duracao, contexto)

    def _marca_do_calculo(self) -> tuple:
        """A `_marca_do_modelo` sem as alterações fora das pilhas (o aceite de um grupo não muda o modelo)."""
        return self._marca_do_modelo()[:-1]

    def abrir_otimizar_perfis(self):
        """MET.21b: o perfil mais leve que atende em cada grupo de peças de aço; o Aplicar troca no modelo e processa de novo."""
        from estructo.modelo import barras_de_aco as ba
        from estructo_ui.janelas.otimizar_perfis import JanelaOtimizarPerfis
        e = self._edificio_de_trabalho()
        de_aco = {x.id for x in ba.barras_do_edificio(e)} if e is not None else set()
        if not de_aco:
            self.statusBar().showMessage("O edifício não tem peça em perfil de aço", 6000)
            return None
        self.janela_otimizar = janela = JanelaOtimizarPerfis(self.projeto, e, de_aco & self._selecao_3d,
                                                             lambda trocas: self._trocar_perfis(e, trocas), self)
        aceito = bool(janela.exec())
        self.janela_otimizar = None
        if aceito:
            self._processar_com_os_perfis_novos(e)
        return janela

    def posicionar_perfis(self):
        """MET.32: a janela «Posição do perfil», que acompanha a seleção."""
        from estructo_ui.janelas.posicao_perfis import JanelaPosicao
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        aberta = self._janela_da_posicao()
        if aberta is not None and aberta.edificio is not e:
            aberta.close()
            aberta = None
        if aberta is None:
            aberta = self.janela_posicao = JanelaPosicao(e, self._selecao_3d, self._executar_dominio, self._selecionar_do_3d, self)
            aberta.finished.connect(lambda _r: setattr(self, "janela_posicao", None))
        aberta.show()
        aberta.raise_()
        return aberta

    def curvar_perfis(self):
        """AS.4c: a janela «Curvar perfil», que acompanha a seleção."""
        from estructo_ui.janelas.curvar_perfil import JanelaCurvar
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        aberta = getattr(self, "janela_curva", None)
        if aberta is not None and aberta.edificio is not e:
            aberta.close()
            aberta = None
        if aberta is None:
            aberta = self.janela_curva = JanelaCurvar(e, self._selecao_3d, self._executar_dominio, self)
            aberta.finished.connect(lambda _r: setattr(self, "janela_curva", None))
        aberta.show()
        aberta.raise_()
        return aberta

    def _janela_da_posicao(self):
        return getattr(self, "janela_posicao", None)

    def agrupar_perfis(self) -> bool:
        """MET.21h: as peças de aço selecionadas num grupo só, como no CYPE 3D."""
        from estructo.modelo import grupos_de_perfis as gp
        return self._comando_do_grupo(gp.agrupar)

    def desagrupar_perfis(self) -> bool:
        from estructo.modelo import grupos_de_perfis as gp
        return self._comando_do_grupo(gp.desagrupar)

    def _comando_do_grupo(self, comando) -> bool:
        e = self._edificio_de_trabalho()
        if e is None:
            return False
        try:
            dif = comando(e, self._selecao_3d)
        except ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        if not self._executar_dominio(dif):
            return False
        self._ao_selecionar()                     # o grupo novo no painel Propriedades
        self.statusBar().showMessage(dif.descricao, 6000)
        return True

    def _trocar_perfis(self, e, trocas) -> bool:
        from estructo.modelo import barras_de_aco as ba
        try:
            return self._executar_dominio(ba.trocar_perfis(e, trocas))
        except ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False

    def _adotar_contraflechas(self, e, resultado) -> bool:
        """AS.9l: a contraflecha sugerida em cada viga de aço, numa ação só; a flecha com ela sai no próximo processamento."""
        from estructo.aco.relatorio import sugestoes_de_contraflecha
        from estructo.modelo import barras_de_aco as ba
        try:
            dif = ba.dar_contraflechas(e, sugestoes_de_contraflecha(resultado.metalicas))
        except (ComandoRecusado, KeyError) as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        if not self._executar_dominio(dif):
            return False
        self.statusBar().showMessage(f"{dif.descricao}. Processe de novo para ver a flecha com ela", 8000)
        return True

    def _processar_com_os_perfis_novos(self, e) -> None:
        from estructo.processamento import ESFORCOS_E_ARMADURAS, METALICAS
        self.processar_global((*ESFORCOS_E_ARMADURAS, METALICAS), "Processamento global com os perfis novos", e)

    def abrir_lista_de_perfis(self, elemento_id: str):
        """MET.21g: «Aproveitamento» no cartão da peça de aço: os perfis da família com o aproveitamento; clicar num deles troca no modelo."""
        from estructo_ui.janelas import lista_de_perfis as jl
        e = self._edificio_de_trabalho()
        if e is None:
            return None
        janela = jl.JanelaListaDePerfis(self.projeto, e, elemento_id, lambda trocas: self._trocar_perfis(e, trocas), self)
        if not janela.grupos:
            self.statusBar().showMessage("A peça não tem perfil de aço", 6000)
            return None
        self.janela_perfis = janela
        janela.calcular()
        aceito = bool(janela.exec())
        self.janela_perfis = None
        if aceito and janela.escolha == jl.PROCESSAR:
            self._processar_com_os_perfis_novos(e)
        return janela

    def contexto_do_resultado(self) -> tuple | None:
        """R.11/R.12: (resultado, `Contexto` dos relatórios ou None, marca do modelo) do último processamento desta sessão;
        None sem processamento."""
        guardado = getattr(self, "resultado_global", None)
        if guardado is None or self.projeto is None:
            self._contexto_do_painel = None
            return None
        contexto = getattr(self, "_contexto_do_painel", None)
        if contexto is None or contexto[0] is not guardado[1]:
            from estructo import relatorios_resultados as rr
            e = next((x for x in self.projeto.edificios if x.id == guardado[0]), None)
            contexto = self._contexto_do_painel = (
                guardado[1], rr.Contexto(e, guardado[1], getattr(self, "central", None), None, self.projeto)
                if e is not None else None, self._marca_do_calculo())
        return contexto

    def modelo_mudou_depois_do_resultado(self) -> bool:
        contexto = self.contexto_do_resultado()
        return contexto is not None and contexto[2] != self._marca_do_calculo()

    def mostrar_resultado_da_selecao(self, itens=None) -> None:
        """R.11: o resultado do elemento selecionado (um só) no alto do painel Propriedades, se ele entrou no último
        processamento desta sessão; com o modelo mudado depois, o cartão avisa."""
        if getattr(self, "resultado_global", None) is None or self.projeto is None:
            self._contexto_do_painel = None
            self.inspector.cartao.mostrar(None)
            return
        if self.inspector.painel_externo is not None:            # as propriedades da folha
            return
        if itens is None:
            itens = [self.modelo_arvore.itemFromIndex(i) for i in self.arvore.selectionModel().selectedIndexes()]
        dados = [i.data() for i in itens] or [("fora", i) for i in self._fora_da_arvore]
        resultado = None
        if len(dados) == 1 and isinstance(dados[0], tuple) and isinstance(dados[0][-1], str):
            from estructo import resultado_do_elemento as rde
            contexto = self.contexto_do_resultado()
            if contexto[1] is not None:
                resultado = rde.do_elemento(contexto[1], dados[0][-1])
        self.inspector.cartao.mostrar(resultado, resultado is not None and self.modelo_mudou_depois_do_resultado())

    def _abrir_relatorios(self, ocorrencias, titulo, duracao, contexto, inicio: str = "inicio"):
        from estructo_ui.janelas.relatorio_global import JanelaRelatorioGlobal
        anterior = getattr(self, "janela_relatorio_global", None)
        if anterior is not None:
            anterior.close()
        self.janela_relatorio_global = janela = JanelaRelatorioGlobal(
            ocorrencias, self, titulo, duracao=duracao, contexto=contexto, ao_conferir=self.conferir_grupo,
            inicio=inicio, ao_acao=self.acao_do_relatorio)
        janela.show()
        janela.raise_()
        return janela

    def mostrar_relatorios(self, inicio: str = "inicio"):
        """Janela única de Relatórios (R.1, pedido do Eng. Rodrigo de 28/11/2026): a do último processamento desta
        sessão, aberta na página `inicio` (ex.: «grupo/pilares» pela pasta do grupo no navegador)."""
        from estructo import relatorio_global as rg
        from estructo import relatorios_resultados as rr
        e = self._edificio_de_trabalho()
        guardado = getattr(self, "resultado_global", None)
        if e is not None and guardado is not None and guardado[0] == e.id:
            _id, r, titulo, duracao = guardado
            janela = getattr(self, "janela_relatorio_global", None)
            if janela is not None and janela.isVisible() and janela.contexto is not None:
                janela.ir(inicio)
                janela.abas.setCurrentIndex(0)
                janela.raise_()
                return janela
            contexto = rr.Contexto(e, r, getattr(self, "central", None), e.processamento,
                                   getattr(self, "projeto", None))
            return self._abrir_relatorios(rg.ocorrencias(e, r), titulo, duracao, contexto, inicio)
        contexto = None
        if e is not None:                          # sem processamento: o resumo de materiais já vale (R.6)
            contexto = rr.Contexto(e, None, getattr(self, "central", None), e.processamento,
                                   getattr(self, "projeto", None))
            contexto.caminho_base = self.caminho_base_indices()
        return self._abrir_relatorios([], "Relatórios", None, contexto, inicio)

    def contexto_dos_relatorios(self):
        """O `Contexto` dos relatórios do último processamento do edifício de trabalho, ou None sem processamento."""
        from estructo import relatorios_resultados as rr
        e = self._edificio_de_trabalho()
        guardado = getattr(self, "resultado_global", None)
        if e is None or guardado is None or guardado[0] != e.id:
            return None
        return rr.Contexto(e, guardado[1], getattr(self, "central", None), e.processamento,
                           getattr(self, "projeto", None))

    def pedir_caminho_exportacao(self, nome: str, formato: str) -> str:
        """Gancho dos testes: onde gravar o relatório exportado ("" cancela)."""
        from PySide6.QtWidgets import QFileDialog
        filtro = "PDF (*.pdf)" if formato == "pdf" else "Texto (*.txt)"
        caminho, _f = QFileDialog.getSaveFileName(self, "Exportar relatório", f"{nome}.{formato}", filtro)
        return caminho

    def pedir_pasta_exportacao(self) -> str:
        """Gancho dos testes: a pasta onde gravar os relatórios da pasta Pilares ("" cancela)."""
        from PySide6.QtWidgets import QFileDialog
        return QFileDialog.getExistingDirectory(self, "Exportar relatórios de pilares")

    def exportar_relatorio_pilares(self, pagina: str, formato: str, caminho: str | None = None,
                                   contexto=None) -> str:
        """PL.4 (Eng. Rodrigo, 15/12/2026: «possibilite exportar os relatórios em PDF e TXT», «ao clicar com o direito
        na árvore»): grava a página `tqs/…` (relatório inteiro ou listagem) em PDF ou TXT. Devolve o caminho ("" sem
        processamento ou cancelado)."""
        from estructo import relatorios_pilares_tqs as rpt
        ctx = contexto or self.contexto_dos_relatorios()
        if ctx is None:
            self.statusBar().showMessage("Exportar: rode o processamento global antes (sem resultado nesta sessão).",
                                         6000)
            return ""
        nome = rpt.nome_do_arquivo(pagina, ctx)
        caminho = caminho or self.pedir_caminho_exportacao(nome, formato)
        if not caminho:
            return ""
        if formato == "txt":
            texto = rpt.texto_para_exportar(pagina, ctx)
            # UTF-8 com BOM (o Bloco de Notas reconhece): σ, ν, λ e ρ do relatório não cabem no Latin-1 do .LST
            with open(caminho, "w", encoding="utf-8-sig", newline="") as f:
                f.write(texto)
        else:
            from estructo_ui import relatorio_pdf as rp
            from estructo_ui.janelas.relatorio_global import JanelaRelatorioGlobal, imagem_do_recurso
            edificio = getattr(ctx.edificio, "nome", "") or "Edifício"
            rp.exportar(caminho, ctx, rpt.paginas_para_exportar(pagina, ctx), titulo=rpt.titulo_da_pagina(pagina),
                        edificio=edificio, rodape=JanelaRelatorioGlobal._rodape_pdf(), recurso=imagem_do_recurso,
                        como_na_tela=True)
        self.statusBar().showMessage(f"Relatório gravado em {caminho}", 6000)
        return caminho

    def exportar_pasta_pilares(self, dado, formato: str, pasta: str | None = None) -> list[str]:
        """PL.4: todos os relatórios e listagens da pasta Pilares do pavimento, um arquivo cada, na pasta escolhida."""
        from pathlib import Path

        from estructo import relatorios_pilares_tqs as rpt
        from estructo_ui.navegador import paginas_exportaveis
        ctx = self.contexto_dos_relatorios()
        if ctx is None:
            self.statusBar().showMessage("Exportar: rode o processamento global antes (sem resultado nesta sessão).",
                                         6000)
            return []
        pasta = pasta or self.pedir_pasta_exportacao()
        if not pasta:
            return []
        Path(pasta).mkdir(parents=True, exist_ok=True)
        return [self.exportar_relatorio_pilares(pag, formato, str(Path(pasta) / f"{rpt.nome_do_arquivo(pag, ctx)}"
                                                                                 f".{formato}"), ctx)
                for _t, pag in paginas_exportaveis(dado)]

    def caminho_base_indices(self) -> str:
        """Base de índices do escritório (faixa típica): na pasta de bibliotecas, se houver, ou na do usuário."""
        from pathlib import Path

        from estructo.base_indices import NOME_ARQUIVO
        from estructo.mcp.http_local import pasta_do_usuario
        prefs = getattr(self, "preferencias", None)
        pasta = getattr(prefs, "pasta_bibliotecas", "") or str(pasta_do_usuario())
        return str(Path(pasta) / NOME_ARQUIVO)

    def acao_do_relatorio(self, acao: str, alvo: str):
        """Atalhos das páginas dos relatórios (pedido do Eng. Rodrigo, 28/11/2026: «ao clicar em um pilar ver ele em 3D
        com as vigas chegando nele com transparência; poder entrar nas curvas resistentes, visualizar os diagramas de
        normal, momento»; «faça o mesmo para os outros elementos»).
        - `3d/<id>` ou `3d/<pilar>/<lance>`: vista 3D própria com o elemento e os que tocam nele (vizinhos em
          transparência), recortada pela caixa de escopo em volta do elemento (ou do lance) e enquadrada;
        - `interacao/<pilar>/<lance>`: o visualizador das curvas de interação do lance (o mesmo dos Efeitos locais);
        - `esforcos/<id>`: o visualizador de esforços do pórtico com o elemento escolhido (N, M, V);
        - `diagramas/<viga>`: os Diagramas da viga, no pavimento dela."""
        janela_rel = getattr(self, "janela_relatorio_global", None)
        ctx = getattr(janela_rel, "contexto", None)
        e = getattr(ctx, "edificio", None)
        if acao == "3d":
            # 3d/<id> ou 3d/<pilar>/<lance>: caixa de escopo em volta do elemento (do lance), vizinhos só junto aos nós
            alvo, _, n = alvo.partition("/")
            faixa = None
            if n.isdigit() and ctx is not None:
                la = ctx.lance_processado(alvo, int(n))
                faixa = (la.cota_base, la.cota_topo) if la is not None else None
            janela = self.abrir_vista3d_em_janela(e)
            if janela is None:
                return None
            vista = janela.vista
            if not vista.cena.existe(alvo):
                self.statusBar().showMessage("Elemento sem sólido na vista 3D", 5000)
                return janela
            vizinhos = vista.cena.focar(alvo, faixa_z=faixa)
            escopo = vista.cena.caixa_de_escopo(alvo, faixa_z=faixa)
            if escopo is not None:
                vista.ajustar_caixa_corte(*escopo)       # a caixa com as faces de arrastar, como a do menu Corte
            vista.selecionar([alvo])
            if escopo is not None:                       # a câmera na caixa de escopo, não nas vigas inteiras
                vista.cena.camera = vista.renderer.camera()
                vista.cena.enquadrar(caixa=(*escopo[0], *escopo[1]))
                vista.desenhar()
            else:
                vista.enquadrar([alvo, *vizinhos])
            return janela
        if acao == "interacao" and ctx is not None:
            pilar_id, _, n = alvo.partition("/")
            la = ctx.lance_processado(pilar_id, int(n)) if n.isdigit() else None
            p = ctx.pilar(pilar_id)
            if la is None or la.resultado is None:
                self.statusBar().showMessage("Lance sem dimensionamento", 5000)
                return None
            from PySide6.QtCore import Qt

            from estructo_ui.pilares.visualizador import VisualizadorInteracao
            v = VisualizadorInteracao(la.resultado.escolha.secao, la.resultado.solicitacoes,
                                      titulo=f"Pilar {p.nome} — lance {ctx.numero_do_lance(pilar_id, int(n))} — curvas de interação", parent=self)
            v.setWindowFlag(Qt.WindowType.Window, True)
            v.resize(1200, 760)
            v.show()
            self._visualizador_interacao = v
            return v
        if acao == "contraflechas" and e is not None:         # AS.9l
            return self._adotar_contraflechas(e, ctx.resultado)
        if acao == "precos":
            return self.editar_precos_materiais()
        if acao == "esforcos":
            janela = self.abrir_visualizador_esforcos()
            if janela is not None and getattr(janela, "dados", None) is not None:
                janela.escolher(alvo)
            return janela
        if acao == "diagramas" and ctx is not None:
            pav_id, _vp = ctx.viga(alvo)
            combo = self.barra_topo.pavimento
            k = combo.findData(pav_id) if pav_id is not None else -1
            if k >= 0 and combo.currentIndex() != k:
                combo.setCurrentIndex(k)
            return self.abrir_diagramas_viga(alvo)
        if acao == "memorial" and e is not None:              # M.7: memorial do grupo ou do elemento
            chave, _, elemento_id = alvo.partition("/")
            return self.memorial_do_relatorio(e, chave, elemento_id or None)
        return None

    def editar_precos_materiais(self):
        """Preços dos materiais pela janela de Relatórios (pedido do Eng. Rodrigo, 29/11/2026): grava os critérios
        «Custo estimado» com desfazer, como a Central de critérios, e refaz a página aberta."""
        from estructo_ui.janelas.criterios import SubstituirCriterios
        from estructo_ui.janelas.precos_materiais import DialogoPrecos
        janela_rel = getattr(self, "janela_relatorio_global", None)
        e = getattr(getattr(janela_rel, "contexto", None), "edificio", None) or self._edificio_de_trabalho()
        if self.projeto is None or e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        dialogo = DialogoPrecos(self.projeto, e, janela_rel or self)
        self._dialogo_precos = dialogo
        if dialogo.exec() == dialogo.DialogCode.Accepted:
            self._configurar(SubstituirCriterios(self.projeto, dialogo.criterios(), self.projeto.norma))
            if janela_rel is not None and janela_rel.isVisible():
                janela_rel.ir(janela_rel.endereco, guardar=False)
        return dialogo

    def memorial_do_relatorio(self, e, chave: str, elemento_id: str | None = None, caminho: str | None = None):
        """M.7 (28/11/2026): o memorial de cálculo de um grupo dos Relatórios, ou de um elemento dele, pelo último
        processamento (sem `caminho`, pergunta onde gravar), com o aviso do grupo não conferido."""
        from datetime import date

        from estructo.desenho import emitir as emt
        from estructo.resultados_grupos import TITULOS
        if caminho is None:
            from PySide6.QtWidgets import QFileDialog
            nome = f"Memorial {TITULOS.get(chave, chave)}"
            caminho, _ = QFileDialog.getSaveFileName(self, nome, f"{nome}.pdf", "PDF (*.pdf)")
            if not caminho:
                return None
        avisos = emt.memorial_do_relatorio(self.projeto, e, chave, caminho, self._processamentos_do_memorial(e),
                                           elemento_id, date.today().strftime("%d/%m/%Y"))
        gravou = not any(a.startswith("Nenhum elemento") for a in avisos)
        self.statusBar().showMessage((f"Memorial gravado em {caminho}" if gravou else avisos[-1])
                                     + (f"; {len(avisos)} aviso(s)" if gravou and avisos else ""), 8000)
        return avisos

    def conferir_grupo(self, chave: str, conferido: bool) -> None:
        """Aceite do engenheiro (R.1): marca ou desfaz a conferência do grupo no registro do processamento. O aceite
        guarda a assinatura do resultado mostrado; um novo processamento que mude o grupo o desfaz sozinho."""
        import datetime
        import getpass
        from estructo import resultados_grupos as rgp
        janela = getattr(self, "janela_relatorio_global", None)
        ctx = getattr(janela, "contexto", None)
        if ctx is None or ctx.edificio is None:
            return
        registro = ctx.edificio.processamento
        if conferido:
            g = ctx.grupo(chave)
            if g is None:
                return
            try:
                quem = getpass.getuser()
            except Exception:                     # noqa: BLE001
                quem = ""
            rgp.marcar_conferido(registro, g, datetime.datetime.now().strftime("%d/%m/%Y %H:%M"), quem)
            self.statusBar().showMessage(f"{g.titulo}: grupo marcado como conferido", 5000)
        else:
            rgp.desmarcar(registro, chave)
            self.statusBar().showMessage(f"{rgp.TITULOS.get(chave, chave)}: aceite desfeito", 5000)
        self._alteracoes_fora_das_pilhas = True               # o registro mudou fora do desfazer: pede salvar

    def _aplicar_global(self, e, r) -> None:
        """Os resultados do global no estado da janela (na linha da interface): processamentos guardados para o
        «Detalhar elementos», listas da Central, alturas de bloco pelos comandos (D-428) e o painel Processamento."""
        from estructo import avisos as av
        from estructo import execucao_global as eg
        from estructo.analitico import central as ca
        from estructo.fundacoes.blocos import processamento as pb
        from estructo.vigas import central as vc
        nomes = {p.id: p.nome for p in e.pavimentos}
        for aviso in r.avisos_portico:
            self.lista_processamento.addItem(f"Pórtico: {aviso}")
        if eg.PORTICO in r.erros:
            self.lista_processamento.addItem(f"Pórtico não resolvido ({r.erros[eg.PORTICO]})")
        self.atualizar_central(mostrar=False)
        modelo_mudou = False        # RR.5: as alturas de bloco (D-428) mudam o modelo depois da Central refeita
        estado, mensagens = "ok", []
        self._largar_processamentos_com_erro(e, r)
        for pav_id, erro in r.erros_vigas.items():
            self.lista_processamento.addItem(f"{nomes.get(pav_id, pav_id)}: grelha não resolvida ({erro})")
            estado = "erro"
        for pav_id, proc in r.vigas.items():
            self.processamentos_vigas[pav_id] = proc
            if r.pavimento not in ("", pav_id):
                continue                          # G.9: as outras plantas vieram do último global, sem mudança
            n_ok = sum(1 for vp in proc.vigas.values() if getattr(vp, "calculada", vp.ok))
            mensagem = (f"{nomes.get(pav_id, pav_id)}: {n_ok} de {len(proc.vigas)} viga(s) dimensionada(s) pela "
                        "grelha do pavimento")
            self.lista_processamento.addItem(mensagem)
            mensagens.append(mensagem)
            if n_ok < len(proc.vigas) and estado == "ok":
                estado = "aviso"
        if r.vigas:
            vc.registrar(self.central, self.projeto, e, [vp.resultado_central(pid)
                                                         for pid, pp in self.processamentos_vigas.items() if pid in nomes
                                                         for vp in pp.vigas.values()])
            grelhas = {p.nome: (*self.processamentos_vigas[p.id].snapshot.diagnosticos,
                                *self.processamentos_vigas[p.id].deslocamentos_absurdos)
                       for p in e.pavimentos if p.id in self.processamentos_vigas}
            resolvido = getattr(r.pilares, "portico", None)
            portico = () if resolvido is None else (*resolvido[0].diagnosticos, *getattr(resolvido, "deslocamentos_absurdos", ()))
            av.montar_central(self.projeto, e, {av.ANALISE: ca.diagnosticos_do_global(grelhas, portico)}, self.central,
                              modelo=False)
        if r.pilares is not None:
            self.processamentos_pilares[e.id] = r.pilares
            # RR.5: as frentes do modelo acabaram de ser refeitas (atualizar_central acima) e o modelo não mudou
            av.montar_central(self.projeto, e, {av.PILARES: r.pilares.resultados}, self.central, modelo=False)
            lances = [la for p in r.pilares.pilares.values() for la in p.lances]
            n_ok = sum(1 for la in lances if la.ok)
            mensagem = f"Pilares: {n_ok} de {len(lances)} lance(s) dimensionado(s) pelo pórtico"
            self.lista_processamento.addItem(mensagem)
            mensagens.append(mensagem)
            if n_ok < len(lances) and estado == "ok":
                estado = "aviso"
        if r.sapatas is not None:
            self.processamentos_sapatas[e.id] = r.sapatas
            n_ok = sum(1 for s in r.sapatas.sapatas.values() if s.ok)
            mensagem = f"Sapatas: {n_ok} de {len(r.sapatas.sapatas)} sapata(s) dimensionada(s) pelo pórtico"
            self.lista_processamento.addItem(mensagem)
            mensagens.append(mensagem)
            if n_ok < len(r.sapatas.sapatas) and estado == "ok":
                estado = "aviso"
        if r.blocos is not None:
            # D-428: a altura automática aumentada para a treliça fechar vai ao modelo pelos comandos (desfazer)
            for dif in pb.diferencas_das_alturas(e, r.blocos):
                self._executar_dominio(dif)
                modelo_mudou = True
            self.processamentos_blocos[e.id] = r.blocos
            n_ok = sum(1 for b in r.blocos.blocos.values() if b.ok)
            mensagem = f"Blocos: {n_ok} de {len(r.blocos.blocos)} bloco(s) dimensionado(s) pelo pórtico"
            self.lista_processamento.addItem(mensagem)
            mensagens.append(mensagem)
            if n_ok < len(r.blocos.blocos) and estado == "ok":
                estado = "aviso"
        if getattr(r, "radiers", None) is not None:
            # SE.4b: o radier sobre base elástica; os avisos vão à Central (origem «radier»)
            self.processamentos_radier[e.id] = r.radiers
            av.montar_central(self.projeto, e, {av.RADIER: r.radiers}, self.central, modelo=modelo_mudou)
            total = len(r.radiers.radiers) + len(r.radiers.erros)
            n_ok = sum(1 for z in r.radiers.radiers.values() if z.ok)
            mensagem = f"Radier: {n_ok} de {total} dimensionado(s) sobre a base elástica"
            self.lista_processamento.addItem(mensagem)
            mensagens.append(mensagem)
            if n_ok < total and estado == "ok":
                estado = "aviso"
        if getattr(r, "recalques", None) is not None:            # SE.10
            av.montar_central(self.projeto, e, {av.RECALQUES: r.recalques}, self.central, modelo=modelo_mudou)
            self._marcar_recalques(e, r.recalques)
        elif av.RECALQUES in self.central.por_origem and not self._recalques_valem(e):
            self.central.registrar(av.RECALQUES, [])              # a lista é da interação solo-estrutura de um modelo que mudou
        if getattr(r, "brocas", None) is not None and r.brocas.brocas:
            # BR.3: a broca pela reação e pela sondagem (FundaCalc); os avisos vão à Central (origem «estacas broca»)
            av.montar_central(self.projeto, e, {av.BROCAS: r.brocas.brocas}, self.central, modelo=modelo_mudou)
            vs = list(r.brocas.brocas.values())
            n_ok = sum(1 for v in vs if v.atende)
            mensagem = f"Estacas broca: {n_ok} de {len(vs)} verificada(s) pela reação (FundaCalc)"
            self.lista_processamento.addItem(mensagem)
            mensagens.append(mensagem)
            if n_ok < len(vs) and estado == "ok":
                estado = "aviso"
        if getattr(r, "metalicas", None) is not None:             # MET.21
            from estructo.aco import relatorio as ra
            av.montar_central(self.projeto, e, {av.PERFIS_DE_ACO: r.metalicas}, self.central, modelo=modelo_mudou)
            mensagem = ra.mensagem(r.metalicas)
            self.lista_processamento.addItem(mensagem)
            mensagens.append(mensagem)
            if r.metalicas.pendente and estado == "ok":
                estado = "aviso"
        elif av.PERFIS_DE_ACO in self.central.por_origem:
            self.central.registrar(av.PERFIS_DE_ACO, [])
        if getattr(r, "incendio", None) is not None:              # INC.3
            from estructo.incendio import relatorio as ri
            av.montar_central(self.projeto, e, {av.INCENDIO: r.incendio}, self.central, modelo=modelo_mudou)
            mensagem = ri.mensagem(r.incendio)
            self.lista_processamento.addItem(mensagem)
            mensagens.append(mensagem)
            if r.incendio.situacao != "Atende" and estado == "ok":
                estado = "aviso"
        elif av.INCENDIO in self.central.por_origem:
            self.central.registrar(av.INCENDIO, [])               # não rodou: a lista do processamento anterior não vale mais
        if r.detalhes is not None:
            mensagem = self._aplicar_detalhes_do_global(e, r)
            if mensagem:
                self.lista_processamento.addItem(mensagem)
                mensagens.append(mensagem)
        for passo, erro in r.erros.items():
            if passo != eg.PORTICO:
                self.lista_processamento.addItem(f"{eg.TITULOS.get(passo, 'Processamento')}: {erro}")
            estado = "erro"
        self.central_avisos.mostrar(self.central, nomes)
        if r.cancelado:
            self._estado("aviso", "Processamento cancelado pelo usuário")
        elif estado == "erro":
            self._estado("erro", f"Processamento com {len(r.erros) + len(r.erros_vigas)} erro(s)")
        else:
            self._estado(estado, mensagens[-1] if len(mensagens) == 1 else f"Processamento {'do pavimento' if r.pavimento else 'global'} concluído")
        if not r.cancelado:
            self._gravar_resultados(e)

    def registrar_recalques(self, e, modelo) -> None:
        """SE.10: os avisos da bacia de recalques, da janela da interação solo-estrutura para a Central do edifício dela."""
        from estructo import avisos as av
        self._marcar_recalques(e, modelo)
        if self.central_edificio_id != e.id:
            return
        av.montar_central(self.projeto, e, {av.RECALQUES: modelo}, self.central, modelo=False)
        self.central_avisos.mostrar(self.central, {p.id: p.nome for p in e.pavimentos})
        self._atualizar_marcadores()

    def _marcar_recalques(self, e, modelo=None) -> None:
        """O modelo de que saiu a lista de recalques da Central: enquanto ele não muda, a lista vale, e o cálculo também serve ao visualizador."""
        from estructo.fundacoes.interacao import modelo_conjunto as mc
        self.chaves_recalques = {**getattr(self, "chaves_recalques", {}), e.id: mc.chave(self.projeto, e)}
        if modelo is not None:
            mc.guardar(self.chaves_recalques[e.id], modelo)

    def _recalques_valem(self, e) -> bool:
        from estructo.fundacoes.interacao import modelo_conjunto as mc
        chave = getattr(self, "chaves_recalques", {}).get(e.id)
        guardado = mc.guardado(chave)
        return chave is not None and chave == mc.chave(self.projeto, e) and (guardado is None or mc.serve(self.projeto, e, guardado))

    def _gravar_resultados(self, e=None) -> bool:
        """U.15p (D-1040): as memórias do último processamento no arquivo «.resultados» ao lado do projeto, com a
        assinatura do modelo, para o memorial sair depois de reabrir. Sem projeto salvo, fica pendente até salvar.
        Uma falha aqui não desfaz o processamento: só avisa."""
        from datetime import date

        from estructo import resultados_salvos as rs
        edificios = [e] if e is not None else list(self.projeto.edificios if self.projeto else [])
        por_edificio = {ed.id: {k: v for k, v in self._processamentos_do_memorial(ed, com_salvos=False).items()
                                if k not in ("salvos", "corte")}
                        for ed in edificios}
        por_edificio = {k: v for k, v in por_edificio.items() if any(v.values())}
        if not por_edificio:
            return False
        if self.caminho_projeto is None:
            self._resultados_pendentes = True
            return False
        # IU.F9 (05/12/2026): montar as memórias (lajes refeitas por pavimento) levava 2,9 s na linha da tela depois do
        # dimensionamento das vigas no edifício do Eng. Rodrigo; agora em segundo plano, com a janela de andamento
        from estructo_ui.janelas import em_segundo_plano
        projeto, destino, hoje = self.projeto, self.caminho_projeto, date.today().strftime("%d/%m/%Y")
        try:
            caminho = em_segundo_plano.executar(lambda: rs.gravar(destino, projeto, por_edificio, hoje),
                                                "Guardando os resultados com o projeto…", self, "Gravar resultados")
        except Exception as erro:                 # noqa: BLE001 - disco, permissão ou memória que não serializa
            self.statusBar().showMessage(f"Resultados não guardados com o projeto ({erro})", 8000)
            return False
        self._resultados_pendentes = False
        self._resultados_salvos = rs.abrir(self.caminho_projeto) if caminho else getattr(self, "_resultados_salvos", {})
        return caminho is not None

    def _copiar_resultados(self, de, para) -> None:
        import shutil

        from estructo import resultados_salvos as rs
        origem = rs.caminho_dos_resultados(de)
        if origem.exists():
            try:
                shutil.copyfile(origem, rs.caminho_dos_resultados(para))
            except OSError as erro:
                self.statusBar().showMessage(f"Resultados não copiados com o projeto ({erro})", 8000)

    def _aplicar_detalhes_do_global(self, e, r) -> str:
        """O passo de detalhamento do global no projeto: a mesma regra e o mesmo comando do «Detalhar elementos» (um
        desfazer; editado e verificado não se sobrescrevem; folha emitida pede confirmação, D-391). Os muros
        calculados ficam guardados para o editor do muro. Devolve a mensagem do painel Processamento."""
        from estructo.aplicacoes import detalhar as dtl
        for muro_id, res in r.muros.items():
            muro = next((m for p in e.pavimentos for m in getattr(p, "muros", None) or [] if m.id == muro_id), None)
            if muro is not None:
                self._guardar_calculo_muro(muro, res)
        if not hasattr(self, "_calculos_cortina"):           # M.6: as cortinas calculadas, para o memorial
            self._calculos_cortina = {}
        for cortina_id, res in getattr(r, "cortinas", {}).items():
            cortina = next((c for p in e.pavimentos for c in getattr(p, "cortinas", None) or [] if c.id == cortina_id),
                           None)
            if cortina is not None:
                self._calculos_cortina[cortina_id] = (copy.deepcopy(cortina), res)
        from estructo_ui.janelas import em_segundo_plano

        def detalhar():                               # IU.F20: fora da linha da tela, com a janela de andamento
            return em_segundo_plano.executar(
                lambda: dtl.detalhar(self.projeto, e, r.tipos_detalhados, docs=r.detalhes, avisos=r.avisos_detalhes,
                                     pavimentos=frozenset({r.pavimento}) if r.pavimento else None),
                "Aplicando os detalhes ao projeto…", self, titulo="Detalhamento")
        res = detalhar()
        if self.perguntar_forma_tqs(e, res):          # T.9: mantida a armadura do TQS na fôrma nova, detalha de novo
            res = detalhar()
        if res.refeitos_emitidos:
            nomes = ", ".join(res.refeitos_emitidos.values())
            if not self.confirmar_detalhar(f"O cálculo mudou {nomes}, que já está(ão) em folha emitida. Refazer? A "
                                           "folha passa a «Atualizar detalhamento». Não: o detalhe fica como está, "
                                           "marcado ⚠."):
                res = dtl.sem_refazer(res, list(res.refeitos_emitidos))
        if not res.diferenca.vazia and not self._executar_dominio(res.diferenca):
            r.detalhes_aplicados = False              # SF.7: os grupos não ficam em dia
            return "Detalhamento: não aplicado ao projeto"
        from estructo.modelo.invalidacao import detalhes_refeitos
        detalhes_refeitos(e, r.detalhes)          # SF.6: as folhas de armação que esperavam este global
        for aviso in res.avisos:
            self.lista_processamento.addItem(f"Detalhamento: {aviso}")
        self.atualizar_pasta()
        self.redesenhar_folhas()
        return f"Detalhamento: {res.resumo()}"

    def dimensionar_vigas(self, mostrar: bool = True):
        """Fatia 1 (17/11/2026): Dimensionamento › Vigas › Dimensionar: vigas pela grelha de cada pavimento
        (esforços → V.5 → V.6 → flecha), avisos na Central (VIG-) e os resultados. Desde 22/11/2026 pelo processamento
        global, na janela de andamento. Devolve o processamento do pavimento atual."""
        from estructo import execucao_global as eg
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        pav = next((p for p in e.pavimentos if p.id == self.pavimento_atual), None)
        if pav is None or not pav.vigas:
            self.statusBar().showMessage("O pavimento atual não tem vigas para dimensionar", 5000)
            return None
        if self.processar_global(eg.DIMENSIONAR["vigas"], "Dimensionar vigas", e) is None:
            return None
        proc = self.processamentos_vigas.get(pav.id)
        if proc is not None and mostrar:
            self.mostrar_resultados_vigas()
        return proc

    def dimensionar_pilares(self, mostrar: bool = True):
        """Fatia de pilares (19/11/2026): Dimensionamento › Pilares › Dimensionar: pórtico do edifício de trabalho,
        dimensionamento de todos os lances (`pilares.processamento`), avisos PIL- na Central e a tabela de resultados.
        O processamento fica guardado para o «Detalhar elementos» sair com a armação dimensionada. Desde 22/11/2026
        pelo processamento global, na janela de andamento (lance a lance)."""
        from estructo import execucao_global as eg
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        if not e.pilares:
            self.statusBar().showMessage("O edifício não tem pilares para dimensionar", 5000)
            return None
        r = self.processar_global(eg.DIMENSIONAR["pilares"], "Dimensionar pilares", e)
        if r is None or r.pilares is None:
            return None
        if mostrar:
            self.mostrar_resultados_pilares()
        return r.pilares

    def dimensionar_fundacoes(self, mostrar: bool = True):
        """Dimensionamento › Fundações › Dimensionar: as sapatas (fatia de sapatas) e os blocos sobre estacas (fatia
        de blocos, 21/11/2026) do edifício de trabalho, pelo pórtico. Cada processamento fica guardado para o
        «Detalhar elementos» sair com a armadura dimensionada. Desde 22/11/2026 pelo processamento global (um pórtico
        só para as duas), na janela de andamento."""
        from estructo import execucao_global as eg
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        tem_sapatas = any(getattr(p, "sapatas", None) for p in e.pavimentos)
        tem_blocos = any(getattr(p, "blocos", None) for p in e.pavimentos)
        from estructo.fundacoes.radier import lajes_radier
        tem_radier = bool(lajes_radier(e))
        if not (tem_sapatas or tem_blocos or tem_radier):
            self.statusBar().showMessage("O edifício não tem sapatas, blocos nem radier para dimensionar", 5000)
            return None
        r = self.processar_global(eg.DIMENSIONAR["fundacoes"], "Dimensionar fundações", e)
        if r is None:
            return None
        feitos = [x for x, tem in ((r.sapatas, tem_sapatas), (r.blocos, tem_blocos), (r.radiers, tem_radier)) if tem]
        # ES.6 (28/11/2026, varredura de comandos): cancelado ou sem resultado, «Resultados» não pode voltar a pedir o
        # Dimensionar, que chamava o «Resultados» de novo (um global atrás do outro até estourar a pilha e o programa
        # fechar). Só mostra o que ficou guardado.
        if mostrar and any(e.id in x for x in (self.processamentos_sapatas, self.processamentos_blocos, self.processamentos_radier)):
            self.mostrar_resultados_fundacoes()
        return feitos

    def mostrar_resultados_fundacoes(self):
        """Dimensionamento › Fundações › Resultados: a janela das sapatas, a dos blocos e a do radier (as que houver)."""
        e = self._edificio_de_trabalho()
        if e is None:
            return None
        if not any(e.id in x for x in (self.processamentos_sapatas, self.processamentos_blocos, self.processamentos_radier)):
            return self.dimensionar_fundacoes(mostrar=True)
        janelas = []
        if e.id in self.processamentos_sapatas:
            janelas.append(self.mostrar_resultados_sapatas())
        if e.id in self.processamentos_blocos:
            janelas.append(self.mostrar_resultados_blocos())
        if e.id in self.processamentos_radier:
            janelas.append(self.mostrar_resultados_radier())
        return janelas

    def mostrar_resultados_radier(self):
        """SE.4b: verificações e mapas em cores dos radiers já calculados."""
        from estructo_ui.janelas.resultados_radier import JanelaResultadosRadier
        e = self._edificio_de_trabalho()
        proc = self.processamentos_radier.get(e.id) if e is not None else None
        if proc is None:
            return None
        self.janela_resultados_radier = janela = JanelaResultadosRadier(proc, e, self)
        janela.show()
        self._avisar_processamento_antigo("processamentos_radier", e.id, "dos radiers")
        return janela

    def mostrar_resultados_blocos(self):
        from estructo_ui.janelas.resultados_blocos import JanelaResultadosBlocos
        e = self._edificio_de_trabalho()
        proc = self.processamentos_blocos.get(e.id) if e is not None else None
        if e is None or proc is None:
            return self.dimensionar_blocos(mostrar=True) if e is not None else None
        self.janela_resultados_blocos = janela = JanelaResultadosBlocos(proc, e, self)
        janela.show()
        self._avisar_processamento_antigo("processamentos_blocos", e.id, "dos blocos")
        return janela

    def dimensionar_blocos(self, mostrar: bool = True):
        """Fatia de blocos (21/11/2026): pórtico do edifício de trabalho, ações na fundação e o cálculo de todos os
        blocos sobre estacas (`fundacoes.blocos.processamento`). Desde 22/11/2026 pelo processamento global."""
        from estructo import execucao_global as eg
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        if not any(getattr(p, "blocos", None) for p in e.pavimentos):
            self.statusBar().showMessage("O edifício não tem blocos para dimensionar", 5000)
            return None
        r = self.processar_global(eg.DIMENSIONAR["blocos"], "Dimensionar blocos", e)
        if r is None or r.blocos is None:
            return None
        if mostrar:
            self.mostrar_resultados_blocos()
        return r.blocos

    def dimensionar_sapatas(self, mostrar: bool = True):
        """Fatia de sapatas (19/11/2026): pórtico do edifício de trabalho, ações na fundação e o cálculo de todas as
        sapatas pelo motor do SapataCalc (`fundacoes.sapatas.processamento`). O processamento fica guardado para o
        «Detalhar elementos» sair com a armadura dimensionada. Desde 22/11/2026 pelo processamento global."""
        from estructo import execucao_global as eg
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        if not any(getattr(p, "sapatas", None) for p in e.pavimentos):
            self.statusBar().showMessage("O edifício não tem sapatas para dimensionar", 5000)
            return None
        r = self.processar_global(eg.DIMENSIONAR["sapatas"], "Dimensionar sapatas", e)
        if r is None or r.sapatas is None:
            return None
        if mostrar:
            self.mostrar_resultados_sapatas()
        return r.sapatas

    def mostrar_resultados_sapatas(self):
        from estructo_ui.janelas.resultados_sapatas import JanelaResultadosSapatas
        e = self._edificio_de_trabalho()
        proc = self.processamentos_sapatas.get(e.id) if e is not None else None
        if e is None or proc is None:
            return self.dimensionar_sapatas(mostrar=True) if e is not None else None
        self.janela_resultados_sapatas = janela = JanelaResultadosSapatas(proc, e, self)
        janela.show()
        self._avisar_processamento_antigo("processamentos_sapatas", e.id, "das sapatas")
        return janela

    def mostrar_resultados_pilares(self):
        from estructo_ui.janelas.resultados_pilares import JanelaResultadosPilares
        e = self._edificio_de_trabalho()
        proc = self.processamentos_pilares.get(e.id) if e is not None else None
        if e is None or proc is None:
            return self.dimensionar_pilares(mostrar=True) if e is not None else None
        self.janela_resultados_pilares = janela = JanelaResultadosPilares(proc, e.nome, self)
        janela.show()
        self._avisar_processamento_antigo("processamentos_pilares", e.id, "dos pilares")
        return janela

    def mostrar_resultados_vigas(self):
        from estructo_ui.janelas.resultados_vigas import JanelaResultadosVigas
        e = self._edificio_de_trabalho()
        proc = self.processamentos_vigas.get(self.pavimento_atual)
        if e is None or proc is None:
            return self.dimensionar_vigas(mostrar=True) if e is not None else None
        pav = next(p for p in e.pavimentos if p.id == proc.pavimento_id)
        self.janela_resultados_vigas = janela = JanelaResultadosVigas(proc, pav.nome, self)
        janela.show()
        self._avisar_processamento_antigo("processamentos_vigas", pav.id, "das vigas")
        return janela

    def mostrar_somatorio_cargas(self) -> None:
        from estructo_ui.janelas.somatorio_cargas import JanelaSomatorioCargas
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        JanelaSomatorioCargas(self.projeto, e, self.projeto.perfil_unidades, self, aos_poucos=True).exec()

    def editar_durabilidade(self) -> None:
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        janela = JanelaDurabilidade(self.projeto, self)
        if janela.exec():
            self._configurar(SubstituirDurabilidade(self.projeto, janela.regioes(), janela.incendio()))

    def _estado(self, nome_icone: str, texto: str) -> None:
        self.simbolo_estado.setPixmap(icone(nome_icone).pixmap(16, 16))
        self.texto_estado.setText(texto)
        self.texto_estado.setToolTip(texto)

    def _aplicar_opcoes_ia(self, antes, depois) -> None:
        """M.2b2: só o que mudou no diálogo vale já; gravar outra opção não mexe no nível escolhido no painel."""
        if depois.ia_mcp_nivel != antes.ia_mcp_nivel:
            self.sessao_ia.trocar_nivel(depois.ia_mcp_nivel)
        if depois.ia_mcp_ao_abrir and not antes.ia_mcp_ao_abrir:
            self._ligar_ia_ao_abrir(depois)            # marcou: liga já, se há projeto aberto
        elif antes.ia_mcp_ao_abrir and not depois.ia_mcp_ao_abrir and self.sessao_ia.ligada:
            self.sessao_ia.desligar()                  # desmarcou: desliga

    def _ligar_ia_ao_abrir(self, preferencias=None) -> None:
        """M.2b2: com a opção "ligar ao abrir um projeto", o servidor MCP sobe quando há projeto aberto."""
        if self.projeto is None or not (preferencias or self.preferencias).ia_mcp_ao_abrir or self.sessao_ia.ligada:
            return
        try:
            self.sessao_ia.ligar()
        except Exception as erro:  # noqa: BLE001 - porta ou permissão: o projeto abre do mesmo jeito
            self.statusBar().showMessage(f"IA (MCP): o servidor não ligou ({erro})", 8000)

    def definir_projeto(self, projeto: Projeto | None, caminho=None, memo_documentos: dict | None = None) -> None:
        """`memo_documentos` (M11): a conferência dos documentos já feita na leitura (`modelo.conferir_documentos`)."""
        if hasattr(self, "esperar_salvamento_automatico"):
            self.esperar_salvamento_automatico()     # IU.F43: o salvamento do projeto anterior termina antes
        self.barra_opcoes.cancelar()   # seções e unidades eram do projeto anterior (revisão D.2B)
        if projeto is not self.projeto:
            self._esquecer_processamentos()
        self.projeto, self.caminho_projeto = projeto, caminho
        from estructo.aco import biblioteca as perfis_proprios
        perfis_proprios.assumir(projeto)   # BP.1: valem as medidas que vieram no arquivo
        from estructo.bim import leitura_ifc   # V3 (10/12/2026): os IFC de coordenação eram do projeto anterior
        leitura_ifc.esquecer()
        from estructo import resultados_salvos as rs   # U.15p: as memórias do último processamento, ao lado do projeto
        self._resultados_salvos = rs.abrir(caminho) if caminho else {}
        self._resultados_pendentes = False
        self.miniaturas_modelo().definir_projeto(str(caminho) if caminho else None)   # 26/11/2026
        self._miniaturas_pedidas, self._miniaturas_feitas = [], set()
        self._largar_planta_em_passos()        # item 7: a planta do projeto anterior
        self.historico = Historico(projeto) if projeto is not None else None   # comandos de domínio (H.2)
        if self.historico is not None:
            self.historico.conferir_depois = self.CONFERIR_DEPOIS   # MS.5d: a conferência inteira vem logo depois
        if memo_documentos is not None and projeto is not None and hasattr(self, "memo_documentos"):
            self.memo_documentos()                   # M11: a chave do projeto novo, com o memo que veio da leitura
            self._memo_documentos = memo_documentos
        self._escolha_apoio_escada = None                # K.10c: a espera do clique era do projeto anterior
        if hasattr(self, "central_avisos"):              # P.13b: a Central era do projeto anterior
            from estructo import avisos as av
            self.central, self.central_edificio_id = av.Central(), None
            self.central_avisos.mostrar(self.central)
        if getattr(self, "sessao_ia", None) is not None:     # M.2b: propostas eram do projeto anterior
            self.sessao_ia.sessao = None
            self.sessao_ia.mudou.emit()
            self._ligar_ia_ao_abrir()
        if shiboken6.isValid(self.vista_principal):
            self.vista_principal.definir_modelo(None)    # I.3: limpar as pilhas não remonta o edifício anterior
        self._limpar_pilhas()
        self._recarregar_3d()                            # janelas 3D do modelador: o edifício do projeto novo
        self.atualizar_estado_do_projeto()
        self._modelador_no_edificio_novo()
        self.arvore.selectionModel().clearSelection()
        self._ao_selecionar()
        self.definir_filtro_selecao(TIPOS_SELECIONAVEIS)   # filtro e referências não passam de um projeto a outro
        self._definir_referencias(True)
        from estructo_ui import coleta_lixo
        coleta_lixo.congelar_projeto(projeto)    # M11: o modelo lido sai das coletas de ciclos (vive até a troca)
        if hasattr(self, "_trocar_preparo_das_folhas"):
            self._trocar_preparo_das_folhas()        # EM.9: os desenhos das folhas preparados em segundo plano

    def pode_descartar_alteracoes(self) -> bool:
        """Pergunta antes de perder alterações não salvas. True = pode seguir."""
        vigas = [w.d.nome for w in getattr(self, "janelas_grelha", ())
                 if shiboken6.isValid(w) and w.isVisible() and getattr(w, "cabo_por_gravar", lambda: False)()]
        if vigas and QMessageBox.question(
                self, "Cabo não gravado", f"O cabo de {', '.join(vigas)} foi editado nos diagramas e não foi gravado na viga. "
                "Seguir e perder a edição?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return False
        if not self.ha_alteracoes():
            return True
        resposta = QMessageBox.question(
            self, "Alterações não salvas", f"Salvar as alterações em '{self.nome_do_projeto()}'?",
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save)
        if resposta == QMessageBox.StandardButton.Save:
            return self.salvar_projeto()
        if resposta == QMessageBox.StandardButton.Discard:
            self._apagar_recuperacao()   # descartar foi escolha do usuário
            return True
        return False

    def fechar_projeto(self) -> bool:
        """Pedido de 23/11/2026: «Fechar projeto» no botão direito do nó do projeto. Pede para salvar o que mudou (como
        Novo e Abrir), fecha as abas dos editores e deixa a janela sem projeto."""
        if self.projeto is None or not self.pode_descartar_alteracoes():
            return False
        for i in range(self.abas_centrais.count() - 1, 0, -1):   # a aba Início (0) fica
            aba = self.abas_centrais.widget(i)
            if isinstance(aba, EditorEmConstrucao):
                aba.fechar_vistas3d()
            self.abas_centrais.removeTab(i)
            aba.deleteLater()
        self.definir_projeto(None)
        self.pilha_configuracoes.clear()
        self.atualizar_estado_do_projeto()
        self.statusBar().showMessage("Projeto fechado", 4000)
        return True

    def novo_projeto(self) -> None:
        if not self.pode_descartar_alteracoes():
            return
        assistente = AssistenteNovoProjeto(self, self.preferencias.perfil_unidades)
        if assistente.exec():
            self.definir_projeto(assistente.projeto())
            self.pilha_configuracoes.resetClean()  # projeto novo ainda não está em disco
            self.atualizar_estado_do_projeto()
            if self.projeto.edificios:      # parâmetros do edifício definidos já na criação (07/11/2026)
                self.editar_edificio(self.projeto.edificios[0].id)

    def abrir_projeto(self, caminho: str | None = None) -> bool:
        if not self.pode_descartar_alteracoes():
            return False
        if caminho is None:
            caminho, _ = QFileDialog.getOpenFileName(
                self, "Abrir projeto", self.preferencias.pasta_projetos,
                f"Projeto Estructo (*{arquivo_projeto.EXTENSAO} *{arquivo_provisorio.EXTENSAO});;JSON (*.json)")
            if not caminho:
                return False
        # 04/12/2026 (pedido do Eng. Rodrigo): abrir um projeto grande leva segundos; a janela de andamento mostra o
        # passo (ler o arquivo, montar as vistas) em vez da tela parada
        from estructo_ui.janelas.andamento_passos import Andamento
        andamento = Andamento(self, "Abrir projeto", f"Lendo {Path(caminho).name}…", total=2)
        try:
            return self._abrir_projeto_com_andamento(caminho, andamento)
        finally:
            andamento.fechar()

    def _abrir_projeto_com_andamento(self, caminho, andamento) -> bool:
        andamento.avisar(0, 2, f"Lendo {Path(caminho).name}…")
        try:
            # IU.F24 (06/12/2026): a leitura e o recorte/malha do 3D numa linha de cálculo; a tela responde
            from estructo_ui import coleta_lixo
            from estructo_ui.janelas import em_segundo_plano
            with coleta_lixo.adiada():     # M11: o temporizador não percorre o modelo que a outra linha está montando
                aberto, memo_documentos = em_segundo_plano.executar(
                    lambda: _ler_e_preparar(caminho), f"Lendo {Path(caminho).name}…", self, titulo="Abrir projeto",
                    janela=False)
            if aberto.somente_leitura:   # emissão registrada e esquema antigo (ADR-0004)
                andamento.fechar()
                resposta = QMessageBox.question(
                    self, "Migrar projeto emitido",
                    f"{caminho}\n\nO projeto tem folhas emitidas e foi gravado numa versão anterior do arquivo. "
                    "Migrar para a versão atual? O arquivo em disco só muda quando você salvar.")
                if resposta != QMessageBox.StandardButton.Yes:
                    return False
                aberto = arquivo_projeto.abrir_detalhado(caminho, confirmar_migracao=True)
                memo_documentos = None
        except arquivo_projeto.ArquivoMaisNovo as erro:     # 14/11/2026: programa mais antigo que o arquivo
            andamento.fechar()
            QMessageBox.warning(self, "Projeto de uma versão mais nova", f"{caminho}\n\n{erro}")
            return False
        except (OSError, sqlite3.Error, arquivo_provisorio.ArquivoInvalido) as erro:
            andamento.fechar()
            QMessageBox.critical(self, "Não foi possível abrir", f"{caminho}\n\n{erro}")
            return False
        projeto = aberto.projeto
        este = versao_programa.atual().numero
        if versao_programa.mais_nova(aberto.versao_programa, este):
            self.lista_comandos.addItem(f"Projeto salvo pelo Estructo {aberto.versao_programa}, mais novo que este "
                                        f"({este}). Atualize o Estructo pelo atalho para ver as novidades.")
        from estructo.modelo import completar_criterios_dos_edificios
        criados = completar_criterios_dos_edificios(projeto)   # projetos anteriores a 07/11/2026
        # JSON provisório: importado com os mesmos IDs; o primeiro Salvar pede o nome do .estr
        andamento.avisar(1, 2, "Montando a planta, o 3D e a árvore do projeto…")
        self.definir_projeto(projeto, caminho if aberto.origem == "estructo" else None, memo_documentos)
        if aberto.origem == "json_provisorio":
            self.lista_comandos.addItem(f"Projeto importado do formato provisório: {Path(caminho).name}. "
                                        f"Salve como {arquivo_projeto.EXTENSAO}.")
        from estructo_ui import recentes as rec
        rec.registrar(self.configuracoes, projeto, str(caminho))
        if aberto.origem == "estructo":
            self.pedir_miniaturas_dos_edificios()      # 05/12/2026: a vista 3D dos Recentes do Início
        if criados:
            self.lista_comandos.addItem(f"Critérios próprios criados para os edifícios ({criados} valores, "
                                        "cópia do padrão)")
        return True

    def abrir_recente(self, recente) -> bool:
        """Duplo clique numa miniatura: abre o projeto e seleciona o edifício no Início."""
        from estructo_ui import recentes as rec
        if not Path(recente.caminho).is_file():
            QMessageBox.critical(self, "Projeto não encontrado", f"{recente.caminho}\n\nO arquivo foi movido ou apagado; "
                                 "ele sai da lista de recentes.")
            rec.remover(self.configuracoes, recente.caminho)
            self.pagina_recentes.mostrar(rec.ler(self.configuracoes))
            return False
        if not self.abrir_projeto(recente.caminho):
            return False
        self.abas_centrais.setCurrentIndex(0)
        self.selecionar_na_arvore(("edificio", recente.edificio_id))
        return True

    def salvar_projeto(self, como: bool = False, silencioso: bool = False) -> bool:
        if self.projeto is None:
            self.statusBar().showMessage("Nenhum projeto aberto para salvar", 4000)
            return False
        self.esperar_salvamento_automatico()    # IU.F43: um salvamento automático em curso termina antes
        caminho = self.caminho_projeto
        if como or caminho is None:
            sugestao = str(Path(self.preferencias.pasta_projetos or ".")
                           / ((self.projeto.obra.nome or "projeto") + arquivo_projeto.EXTENSAO))
            caminho, _ = QFileDialog.getSaveFileName(
                self, "Salvar projeto", sugestao, f"Projeto Estructo (*{arquivo_projeto.EXTENSAO})")
            if not caminho:
                return False
            if not caminho.endswith(arquivo_projeto.EXTENSAO):
                caminho += arquivo_projeto.EXTENSAO
        try:
            # IU.F37 (11/12/2026): o texto de cada documento de desenho vem guardado do salvar anterior (renovado
            # quando um comando mexe em documento); OBRA-7 3,5 → 0,8 s, o arquivo é o mesmo byte a byte
            memo_textos = self.memo_textos_documentos("estr")
            if silencioso:                     # salvamento automático: sem janela no meio do trabalho
                arquivo_projeto.salvar(self.projeto, caminho, memo_textos)
            else:                              # 04/12/2026: projeto grande leva segundos; a tela não fica parada
                from estructo_ui.janelas import em_segundo_plano
                projeto, destino = self.projeto, caminho
                em_segundo_plano.executar(lambda: arquivo_projeto.salvar(projeto, destino, memo_textos),
                                          f"Gravando {Path(caminho).name}…", self, "Salvar projeto")
        except (OSError, ValueError) as erro:
            if silencioso:                     # J.23: o salvamento automático não abre caixa no meio do trabalho
                self.statusBar().showMessage(f"Salvamento automático falhou: {caminho} ({erro})", 10000)
            else:
                QMessageBox.critical(self, "Não foi possível salvar", f"{caminho}\n\n{erro}")
            return False
        self._depois_de_salvar(caminho, silencioso)
        return True

    def _depois_de_salvar(self, caminho, silencioso: bool) -> None:
        """O que segue a gravação do arquivo (IU.F43: também ao fim do salvamento automático em segundo plano)."""
        self._apagar_recuperacao()   # a cópia de recuperação perde a razão de existir
        anterior = self.caminho_projeto
        novo_caminho = str(caminho) != str(anterior)
        self.caminho_projeto = caminho
        if getattr(self, "_resultados_pendentes", False) or (novo_caminho and not silencioso):
            # U.15p: o processamento feito antes de salvar, ou «Salvar como» (sem processamento na sessão, o arquivo de
            # resultados do caminho anterior vai junto, com a assinatura de quando foi gravado)
            if not self._gravar_resultados() and novo_caminho and anterior is not None:
                self._copiar_resultados(anterior, caminho)
        self.miniaturas_modelo().projeto_salvo_em(str(caminho))   # 26/11/2026: refaz as miniaturas do modelo
        self.refazer_miniaturas()
        from estructo_ui import recentes as rec
        rec.registrar(self.configuracoes, self.projeto, str(caminho))
        for pilha in self._pilhas_do_modelo():
            pilha.setClean()
        self.pilha_configuracoes.setClean()
        self._alteracoes_fora_das_pilhas = False
        incompleto = self.incompleto_conhecido()      # IU.F37: a validação do último comando, sem validar de novo
        if incompleto is None:
            incompleto = self.projeto.incompleto(self.memo_documentos())
        situacao = " (incompleto)" if incompleto else ""
        self.statusBar().showMessage(f"Projeto salvo{situacao}: {caminho}", 6000)
        self.atualizar_estado_do_projeto()

    def lancar_bloco(self, aceitar=None) -> bool:
        """Q.2b2/Q.2b4 (fluxo do Eng. Rodrigo, 13/11/2026): Modelagem › Fundação abre a janela com as dimensões do bloco
        (estacas, arranjo, diâmetro, espaçamento, folga, altura); "Aplicar" passa à planta, que pede o pilar ou os
        pilares (caixa ou Shift soma); Enter ou o botão direito confirmam (`concluir_bloco`). `aceitar(dialogo) ->
        bool` substitui o exec (testes e captura)."""
        from PySide6.QtWidgets import QDialog
        from estructo.fundacoes.blocos.criterios import parametros
        from estructo_ui.blocos.lancamento import DialogoBloco
        self._encerrar_espera_de_selecao(silencioso=True)
        planta = self._planta_de_trabalho()
        e = planta.edificio if planta else None
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e else None
        if pav is None:
            self.statusBar().showMessage("Abra o modelador na planta para lançar o bloco", 4000)
            return False
        if self.barra_opcoes.ativo:
            self.barra_opcoes.cancelar()
        dialogo = DialogoBloco(parametros(self.projeto.criterios, e.norma, edificio=e.id),
                               getattr(self, "_valores_bloco", None), self)
        ok = aceitar(dialogo) if aceitar is not None else dialogo.exec() == QDialog.DialogCode.Accepted
        if not ok:
            return False
        self._valores_bloco = dialogo.valores()            # a próxima janela repete as escolhas
        self._bloco_por_selecao = dict(self._valores_bloco)
        self._ultimo_comando = "modelagem.fundacao"
        for p in self._plantas():
            p.ativar_selecionar()
            p.confirma_selecao = True                      # o botão direito com seleção confirma (não abre o menu)
        self.mostrar_dica("modelagem.fundacao", "Selecione o pilar ou os pilares do bloco (caixa ou Shift soma) e "
                          "tecle Enter ou o botão direito. Esc cancela.")
        self.statusBar().showMessage("Bloco: selecione o pilar ou os pilares e tecle Enter", 6000)
        planta.canvas.setFocus()
        return True

    def _pilares_para_fundacao(self, id_comando: str, minimo: int = 1):
        """Pilares da seleção para a fundação (outros elementos juntos não impedem): (edifício, pavimento, pilares), ou
        None depois de avisar na barra de comando (sem pilares bastantes, pilar que não nasce na planta ou que já tem
        bloco); o comando continua esperando."""
        planta = self._planta_de_trabalho()
        e = planta.edificio if planta else None
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e else None
        if pav is None:
            return None
        ids = set(self._ids_do_modelo())
        banzos = cj.banzos_por_pilar(e)
        escolhidos = [p for p in cj.pilares_da_fundacao(e) if p.id in ids or ids & banzos.get(p.id, set())]

        def avisar(texto):
            self.statusBar().showMessage(texto, 6000)
            self.mostrar_dica(id_comando, f"{texto}. Esc cancela.")
            return None
        if len(escolhidos) < minimo:
            return avisar("Selecione ao menos um pilar e tecle Enter" if minimo == 1 else
                          f"Selecione ao menos {minimo} pilares e tecle Enter ({len(escolhidos)} escolhido"
                          f"{'s' if len(escolhidos) != 1 else ''})")
        fora = [p.nome for p in escolhidos if p.nasce_pavimento_id != pav.id]
        if fora:
            return avisar(f"{', '.join(fora)} não nasce{'m' if len(fora) > 1 else ''} nesta planta")
        for lista, nome in ((pav.blocos, "bloco"), (getattr(pav, "sapatas", []), "sapata"),
                            (getattr(pav, "tubuloes", []), "tubulão")):
            ocupados = {i for b in lista for i in b.pilares}
            com = [p.nome for p in escolhidos if p.id in ocupados]
            if com:
                return avisar(f"{', '.join(com)} já {'têm' if len(com) > 1 else 'tem'} {nome}")
        return e, pav, escolhidos

    def _inserir_bloco(self, valores: dict, e, pav, pilares, id_comando: str) -> bool:
        """Monta o bloco pelo domínio e o põe no modelo pelo comando `criar` (com desfazer)."""
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        from estructo.fundacoes.blocos.criterios import parametros
        from estructo_ui.blocos.lancamento import montar_bloco
        nome = proximo_titulo(padrao_do_tipo(self.projeto.padroes_titulo if self.projeto else [], "Bloco"),
                              [x.nome for x in pav.blocos])
        try:
            bloco = montar_bloco(valores, e, pav.id, [p.id for p in pilares], nome,
                                 parametros(self.projeto.criterios, e.norma, edificio=e.id))
        except ValueError as erro:
            self.statusBar().showMessage(f"Bloco: {erro}", 6000)
            self.mostrar_dica(id_comando, f"{str(erro)[0].upper()}{str(erro)[1:]}. Esc cancela.")
            return False
        if not self._executar_dominio(criar(e, bloco, pav.id)):
            return False
        self._encerrar_espera_de_selecao(silencioso=True)
        self._planta_de_trabalho().selecionar({bloco.id})
        self.statusBar().showMessage(f"{bloco.nome} lançado: {len(bloco.estacas)} estaca(s), h = "
                                     f"{bloco.altura:.2f} m (Enter repete)".replace(".", ",", 1), 6000)
        return True

    def concluir_bloco(self) -> bool:
        """Enter ou botão direito do bloco: os pilares da seleção que nascem na planta. Sem pilar, ou com pilar já num
        bloco, o comando avisa e continua esperando."""
        valores = getattr(self, "_bloco_por_selecao", None)
        if valores is None:
            return False
        escolha = self._pilares_para_fundacao("modelagem.fundacao")
        return escolha is not None and self._inserir_bloco(valores, *escolha, "modelagem.fundacao")

    def editar_bloco(self, ident: str, aceitar=None) -> bool:
        """Q.2b3: dois cliques num bloco lançado abrem a janela das dimensões preenchida com as do bloco
        (`modelo.blocos.parametros_do_bloco`); Aplicar refaz estacas, contorno e altura pelo domínio, mantendo a posição,
        o ângulo e os pilares, e o comando `alterar` põe a mudança no modelo, com desfazer."""
        from PySide6.QtWidgets import QDialog
        from estructo.fundacoes.blocos.criterios import parametros
        from estructo.modelo import blocos as bl
        from estructo.modelo import comandos as cm
        from estructo_ui.blocos.lancamento import DialogoBloco, montar_bloco
        e = self._edificio_de_trabalho()
        achado = None
        for pav in (e.pavimentos if e else []):
            achado = next(((pav, b) for b in pav.blocos if b.id == ident), None)
            if achado:
                break
        if achado is None:
            return False
        pav, bloco = achado
        try:
            valores = bl.parametros_do_bloco(bloco)
        except ValueError as erro:
            self.statusBar().showMessage(f"{bloco.nome}: {erro}", 6000)
            return False
        nomes = {p.id: p.nome for p in cj.pilares_da_fundacao(e)}
        crit = parametros(self.projeto.criterios, e.norma, edificio=e.id)
        dialogo = DialogoBloco(crit, valores, self, pilares=tuple(nomes.get(i, i) for i in bloco.pilares),
                               editar=bloco.nome)
        aceitar = aceitar or getattr(self, "_aceitar_dialogo_teste", None)
        ok = aceitar(dialogo) if aceitar is not None else dialogo.exec() == QDialog.DialogCode.Accepted
        if not ok:
            return False
        try:
            novo = montar_bloco(dialogo.valores(), e, pav.id, bloco.pilares, bloco.nome, crit, origem=bloco.origem,
                                angulo=bloco.angulo, embutimento=bloco.embutimento)
            novo.estacas = bl.manter_dados_das_estacas(novo.estacas, bloco.estacas)
            dif = cm.alterar(e, ident, contorno=novo.contorno, estacas=novo.estacas, altura=novo.altura,
                             arranjo=novo.arranjo, espacamento_d=novo.espacamento_d, folga_borda=novo.folga_borda,
                             altura_automatica=novo.altura_automatica, forma_contorno=novo.forma_contorno,
                             altura_solo=novo.altura_solo)
        except (ValueError, cm.ComandoRecusado) as erro:
            self.statusBar().showMessage(f"{bloco.nome}: {erro}", 6000)
            return False
        if not self._executar_dominio(dif):
            return False
        self.statusBar().showMessage(f"{bloco.nome} alterado: {len(novo.estacas)} estaca(s), h = "
                                     f"{novo.altura:.2f} m".replace(".", ",", 1), 6000)
        return True

    def iniciar_associar_pilares(self) -> bool:
        """Fundações › Associar pilares (Eng. Rodrigo, 13/11/2026): a barra de comando pede os pilares que vão nascer
        na mesma fundação (caixa ou Shift soma); Enter ou botão direito abrem a janela com o tipo (bloco sobre estacas;
        a sapata associada vem com o elemento sapata) e as dimensões; Aplicar insere (`concluir_associar_pilares`)."""
        planta = self._planta_de_trabalho()
        if planta is None or planta.edificio is None:
            self.statusBar().showMessage("Abra o modelador na planta para associar pilares", 4000)
            return False
        self._encerrar_espera_de_selecao(silencioso=True)
        if self.barra_opcoes.ativo:
            self.barra_opcoes.cancelar()
        for p in self._plantas():
            p.ativar_selecionar()
            p.confirma_selecao = True
        self._associar_pilares = True
        self._ultimo_comando = "fundacoes.associar_pilares"
        self.mostrar_dica("fundacoes.associar_pilares", "Selecione os pilares a associar (caixa ou Shift soma) e tecle "
                          "Enter ou o botão direito. Esc cancela.")
        self.statusBar().showMessage("Associar pilares: selecione os pilares e tecle Enter", 6000)
        planta.canvas.setFocus()
        return True

    def concluir_associar_pilares(self, aceitar=None) -> bool:
        """Enter ou botão direito do Associar pilares: ao menos dois pilares; a janela das dimensões (com a prévia) e o
        tipo; Aplicar insere o bloco. Cancelar na janela mantém o comando esperando. `aceitar(dialogo) -> bool`
        substitui o exec (testes e captura)."""
        from PySide6.QtWidgets import QDialog
        from estructo.fundacoes.blocos.criterios import parametros
        from estructo_ui.blocos.lancamento import DialogoBloco
        if not getattr(self, "_associar_pilares", False):
            return False
        escolha = self._pilares_para_fundacao("fundacoes.associar_pilares", minimo=2)
        if escolha is None:
            return False
        e, pav, pilares = escolha
        dialogo = DialogoBloco(parametros(self.projeto.criterios, e.norma, edificio=e.id),
                               getattr(self, "_valores_bloco", None), self, pilares=tuple(p.nome for p in pilares))
        aceitar = aceitar or getattr(self, "_aceitar_dialogo_teste", None)
        ok = aceitar(dialogo) if aceitar is not None else dialogo.exec() == QDialog.DialogCode.Accepted
        if not ok:
            return False
        if dialogo.tipo is not None and dialogo.tipo.currentData() == "sapata":   # P.6i2: sapata associada
            return self._associar_em_sapata(e, pav, pilares, aceitar)
        self._valores_bloco = dialogo.valores()
        return self._inserir_bloco(self._valores_bloco, e, pav, pilares, "fundacoes.associar_pilares")

    def _associar_em_sapata(self, e, pav, pilares, aceitar=None) -> bool:
        """P.6i2: a janela da sapata associada, com a prévia sobre as seções dos pilares escolhidos."""
        from PySide6.QtWidgets import QDialog
        from estructo.modelo import sapatas as sp
        from estructo_ui.sapatas.lancamento import DialogoSapata
        try:
            locais = sp.secoes_locais(e, pav.id, pilares)
            previa = sp.sapata_sob_pilares(e, pav.id, [p.id for p in pilares], "Associada")
        except (ValueError, ZeroDivisionError) as erro:
            self.statusBar().showMessage(f"Sapata: {erro}", 6000)
            return False
        dialogo = DialogoSapata(getattr(self, "_valores_sapata", None), self,
                                pilares=[(p.nome, s) for p, s in zip(pilares, locais)], tipo_fixo="Associada",
                                metalico=sp.sob_pilar_metalico(e, pav.id, previa),
                                da_placa=lambda lado: sp.afastamento_da_divisa(e, pav.id, previa, True, lado, None))
        ok = aceitar(dialogo) if aceitar is not None else dialogo.exec() == QDialog.DialogCode.Accepted
        if not ok:
            return False
        self._valores_sapata = dialogo.valores()
        return self._inserir_sapata(self._valores_sapata, e, pav, pilares, "fundacoes.associar_pilares", "Associada")

    def lancar_sapata(self, aceitar=None) -> bool:
        """P.6i2: Fundações › Sapata abre a janela (tipo, base por abas ou B × L, lado da divisa, h1/h0, prévia);
        "Aplicar" passa à planta, que pede o pilar (ou os pilares da associada); Enter ou o botão direito inserem
        (`concluir_sapata`). `aceitar(dialogo) -> bool` substitui o exec (testes e captura)."""
        from PySide6.QtWidgets import QDialog
        from estructo_ui.sapatas.lancamento import DialogoSapata
        self._encerrar_espera_de_selecao(silencioso=True)
        planta = self._planta_de_trabalho()
        if planta is None or planta.edificio is None:
            self.statusBar().showMessage("Abra o modelador na planta para lançar a sapata", 4000)
            return False
        if self.barra_opcoes.ativo:
            self.barra_opcoes.cancelar()
        e, pav_id = planta.edificio, planta.pavimento_ativo
        metalico = any(p.nasce_pavimento_id == pav_id and cj.perfis_do_pilar(e, p, pav_id) for p in cj.pilares_da_fundacao(e))
        dialogo = DialogoSapata(getattr(self, "_valores_sapata", None), self, metalico=metalico)
        aceitar = aceitar or getattr(self, "_aceitar_dialogo_teste", None)
        ok = aceitar(dialogo) if aceitar is not None else dialogo.exec() == QDialog.DialogCode.Accepted
        if not ok:
            return False
        self._valores_sapata = dialogo.valores()
        self._sapata_por_selecao = dict(self._valores_sapata)
        self._ultimo_comando = "fundacoes.sapata"
        for p in self._plantas():
            p.ativar_selecionar()
            p.confirma_selecao = True
        associada = self._valores_sapata["tipo"] == "Associada"
        texto = ("Selecione os pilares da sapata associada (caixa ou Shift soma)" if associada else
                 "Selecione o pilar da sapata")
        self.mostrar_dica("fundacoes.sapata", f"{texto} e tecle Enter ou o botão direito. Esc cancela.")
        self.statusBar().showMessage(f"Sapata: {texto[0].lower()}{texto[1:]} e tecle Enter", 6000)
        planta.canvas.setFocus()
        return True

    def lancar_sapata_corrida(self, aceitar=None) -> bool:
        """Sapatas especiais, fatia 3 (27/11/2026): Fundações › Sapata corrida abre a janela da parede e do solo;
        "Aplicar" passa à planta, que pede os pontos do eixo da parede como o muro (Enter ou o botão direito concluem,
        U desfaz o ponto, Esc sai); cada trecho reto vira uma corrida (`_lancar_corrida`)."""
        from PySide6.QtWidgets import QDialog
        from estructo_ui.sapatas.lancamento import DialogoCorrida
        self._encerrar_espera_de_selecao(silencioso=True)
        planta = self._planta_de_trabalho()
        if planta is None or planta.edificio is None:
            self.statusBar().showMessage("Abra o modelador na planta para lançar a sapata corrida", 4000)
            return False
        if self.barra_opcoes.ativo:
            self.barra_opcoes.cancelar()
        dialogo = DialogoCorrida(getattr(self, "_valores_corrida", None), self)
        aceitar = aceitar or getattr(self, "_aceitar_dialogo_teste", None)
        ok = aceitar(dialogo) if aceitar is not None else dialogo.exec() == QDialog.DialogCode.Accepted
        if not ok:
            return False
        self._valores_corrida = dialogo.valores()
        if self._valores_corrida["sob"] == "Pilar-parede":      # como a sapata: a planta pede o pilar
            self._sapata_por_selecao = {**self._valores_corrida, "tipo": "Corrida"}
            self._ultimo_comando = "fundacoes.sapata_corrida"
            for p in self._plantas():
                p.ativar_selecionar()
                p.confirma_selecao = True
            self.mostrar_dica("fundacoes.sapata_corrida", "Selecione o pilar-parede e tecle Enter ou o botão direito. "
                                                          "Esc cancela.")
            planta.canvas.setFocus()
            return True
        planta.iniciar_lancamento("Corrida")
        self._ultimo_comando = "fundacoes.sapata_corrida"
        self.mostrar_dica("fundacoes.sapata_corrida", "Clique os pontos do eixo da parede; Enter ou o botão direito "
                                                      "concluem, U desfaz o ponto, Esc sai.")
        return True

    def _lancar_corrida(self, pontos) -> bool:
        """Uma corrida por trecho do eixo, pelo domínio (`modelo.sapatas.sapata_corrida`), no comando `criar`."""
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        from estructo_ui.sapatas.lancamento import montar_corridas
        planta = self._planta_de_trabalho()
        e = planta.edificio if planta else None
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e else None
        valores = getattr(self, "_valores_corrida", None)
        if pav is None or valores is None or len(pontos) < 2:
            return False
        padrao = padrao_do_tipo(self.projeto.padroes_titulo if self.projeto else [], "Sapata")
        existentes = [x.nome for x in getattr(pav, "sapatas", [])]
        nomes = []
        for _ in range(len(pontos) - 1):
            nomes.append(proximo_titulo(padrao, existentes + nomes))
        try:
            corridas = montar_corridas(valores, [(float(x), float(y)) for x, y in pontos], nomes, e, pav.id)
        except ValueError as erro:
            self.statusBar().showMessage(f"Sapata corrida: {erro}", 6000)
            return False
        for sapata in corridas:
            if not self._executar_dominio(criar(e, sapata, pav.id)):
                return False
        nomes = [c.nome for c in corridas]
        self.statusBar().showMessage(f"{', '.join(nomes)} lançada(s); clique a próxima parede (Esc encerra)", 4000)
        return True

    def concluir_sapata(self) -> bool:
        """Enter ou botão direito da sapata: os pilares da seleção (um; dois ou mais na associada). Sem pilar, ou com
        pilar já numa fundação, o comando avisa e continua esperando."""
        valores = getattr(self, "_sapata_por_selecao", None)
        if valores is None:
            return False
        escolha = self._pilares_para_fundacao("fundacoes.sapata", minimo=2 if valores["tipo"] == "Associada" else 1)
        return escolha is not None and self._inserir_sapata(valores, *escolha, "fundacoes.sapata")

    def _inserir_sapata(self, valores: dict, e, pav, pilares, id_comando: str, tipo: str | None = None) -> bool:
        """Monta a sapata pelo domínio e a põe no modelo pelo comando `criar` (com desfazer)."""
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        from estructo_ui.sapatas.lancamento import montar_sapata
        nome = proximo_titulo(padrao_do_tipo(self.projeto.padroes_titulo if self.projeto else [], "Sapata"),
                              [x.nome for x in getattr(pav, "sapatas", [])])
        try:
            sapata = montar_sapata(valores, e, pav.id, [p.id for p in pilares], nome, tipo)
        except ValueError as erro:
            self.statusBar().showMessage(f"Sapata: {erro}", 6000)
            self.mostrar_dica(id_comando, f"{str(erro)[0].upper()}{str(erro)[1:]}. Esc cancela.")
            return False
        if not self._executar_dominio(criar(e, sapata, pav.id)):
            return False
        self._encerrar_espera_de_selecao(silencioso=True)
        self._planta_de_trabalho().selecionar({sapata.id})
        xs, ys = [q[0] for q in sapata.contorno], [q[1] for q in sapata.contorno]
        self.statusBar().showMessage(f"{sapata.nome} lançada ({sapata.tipo.lower()}): {max(xs) - min(xs):.2f} × "
                                     f"{max(ys) - min(ys):.2f} m, h = {sapata.altura:.2f}/{sapata.altura_borda:.2f} m "
                                     "(Enter repete)".replace(".", ","), 6000)
        return True

    def lancar_tubulao(self, aceitar=None) -> bool:
        """SE.6b1: Fundações › Tubulão: a janela pede a geometria; a planta, o pilar; Enter ou o botão direito inserem (`concluir_tubulao`)."""
        from PySide6.QtWidgets import QDialog
        from estructo_ui.tubuloes.lancamento import DialogoTubulao
        self._encerrar_espera_de_selecao(silencioso=True)
        planta = self._planta_de_trabalho()
        if planta is None or planta.edificio is None:
            self.statusBar().showMessage("Abra o modelador na planta para lançar o tubulão", 4000)
            return False
        if self.barra_opcoes.ativo:
            self.barra_opcoes.cancelar()
        dialogo = DialogoTubulao(getattr(self, "_valores_tubulao", None), self)
        aceitar = aceitar or getattr(self, "_aceitar_dialogo_teste", None)
        ok = aceitar(dialogo) if aceitar is not None else dialogo.exec() == QDialog.DialogCode.Accepted
        if not ok:
            return False
        self._valores_tubulao = dialogo.valores()
        self._tubulao_por_selecao = dict(self._valores_tubulao)
        self._ultimo_comando = "fundacoes.tubulao"
        for p in self._plantas():
            p.ativar_selecionar()
            p.confirma_selecao = True
        self.mostrar_dica("fundacoes.tubulao", "Selecione o pilar do tubulão e tecle Enter ou o botão direito. Esc cancela.")
        self.statusBar().showMessage("Tubulão: selecione o pilar e tecle Enter", 6000)
        planta.canvas.setFocus()
        return True

    def concluir_tubulao(self) -> bool:
        """Enter ou botão direito: o tubulão sob o pilar (ou no centro dos pilares) da seleção, pelo comando `criar`."""
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        from estructo.modelo.tubuloes import tubulao_sob_pilares
        valores = getattr(self, "_tubulao_por_selecao", None)
        escolha = self._pilares_para_fundacao("fundacoes.tubulao") if valores is not None else None
        if escolha is None:
            return False
        e, pav, pilares = escolha
        nome = proximo_titulo(padrao_do_tipo(self.projeto.padroes_titulo if self.projeto else [], "Tubulao"), [x.nome for x in pav.tubuloes])
        try:
            tubulao = tubulao_sob_pilares(e, pav.id, [p.id for p in pilares], nome=nome, **valores)
        except ValueError as erro:
            self.statusBar().showMessage(f"Tubulão: {erro}", 6000)
            self.mostrar_dica("fundacoes.tubulao", f"{str(erro)[0].upper()}{str(erro)[1:]}. Esc cancela.")
            return False
        if not self._executar_dominio(criar(e, tubulao, pav.id)):
            return False
        self._encerrar_espera_de_selecao(silencioso=True)
        self._planta_de_trabalho().selecionar({tubulao.id})
        self.statusBar().showMessage(f"{tubulao.nome} lançado: fuste {tubulao.fuste * 100:.0f} cm, base {tubulao.base * 100:.0f} cm "
                                     "(Enter repete)", 6000)
        return True

    def editar_tubulao(self, ident: str, aceitar=None) -> bool:
        """Dois cliques no tubulão: a janela do lançamento preenchida; Aplicar muda a geometria pelo comando `alterar`."""
        from PySide6.QtWidgets import QDialog
        from estructo.modelo import comandos as cm
        from estructo_ui.tubuloes.lancamento import CAMPOS, DialogoTubulao
        e, _pav, tubulao = self._achar_na_fundacao("tubuloes", ident)
        if tubulao is None:
            return False
        dialogo = DialogoTubulao({c: getattr(tubulao, c) for c in CAMPOS}, self, editar=tubulao.nome)
        aceitar = aceitar or getattr(self, "_aceitar_dialogo_teste", None)
        ok = aceitar(dialogo) if aceitar is not None else dialogo.exec() == QDialog.DialogCode.Accepted
        if not ok:
            return False
        try:
            dif = cm.alterar(e, ident, **dialogo.valores())
        except cm.ComandoRecusado as erro:
            self.statusBar().showMessage(f"{tubulao.nome}: {erro}", 6000)
            return False
        if not self._executar_dominio(dif):
            return False
        self.statusBar().showMessage(f"{tubulao.nome} alterado", 6000)
        return True

    def lancar_viga_alavanca(self, aceitar=None) -> bool:
        """P.6i2: Fundações › Viga alavanca: a janela pede a seção; a planta pede a sapata de divisa e o equilíbrio
        (outra sapata ou um pilar); Enter ou o botão direito inserem (`concluir_viga_alavanca`)."""
        from PySide6.QtWidgets import QDialog
        from estructo_ui.sapatas.lancamento import DialogoVigaAlavanca
        self._encerrar_espera_de_selecao(silencioso=True)
        planta = self._planta_de_trabalho()
        if planta is None or planta.edificio is None:
            self.statusBar().showMessage("Abra o modelador na planta para lançar a viga alavanca", 4000)
            return False
        if self.barra_opcoes.ativo:
            self.barra_opcoes.cancelar()
        dialogo = DialogoVigaAlavanca(getattr(self, "_valores_viga_alavanca", None), self)
        aceitar = aceitar or getattr(self, "_aceitar_dialogo_teste", None)
        ok = aceitar(dialogo) if aceitar is not None else dialogo.exec() == QDialog.DialogCode.Accepted
        if not ok:
            return False
        self._valores_viga_alavanca = dialogo.valores()
        self._viga_alavanca_por_selecao = dict(self._valores_viga_alavanca)
        self._ultimo_comando = "fundacoes.viga_alavanca"
        for p in self._plantas():
            p.ativar_selecionar()
            p.confirma_selecao = True
        self.mostrar_dica("fundacoes.viga_alavanca", "Selecione a sapata de divisa e o equilíbrio (outra sapata ou um "
                          "pilar) e tecle Enter ou o botão direito. Esc cancela.")
        self.statusBar().showMessage("Viga alavanca: selecione a sapata de divisa e o equilíbrio e tecle Enter", 6000)
        planta.canvas.setFocus()
        return True

    def concluir_viga_alavanca(self) -> bool:
        """Enter ou botão direito da viga alavanca: na seleção, uma sapata de divisa e um equilíbrio (outra sapata ou
        um pilar). Fora disso, o comando avisa e continua esperando."""
        from estructo.modelo import sapatas as sp
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        valores = getattr(self, "_viga_alavanca_por_selecao", None)
        if valores is None:
            return False
        planta = self._planta_de_trabalho()
        e = planta.edificio if planta else None
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e else None
        if pav is None:
            return False
        ids = set(self._ids_do_modelo())
        sapatas = [s for s in getattr(pav, "sapatas", []) if s.id in ids]
        banzos = cj.banzos_por_pilar(e)
        pilares = [p for p in cj.pilares_da_fundacao(e) if p.id in ids or ids & banzos.get(p.id, set())]
        divisas = [s for s in sapatas if s.tipo == "Divisa"]
        texto = ""
        if len(sapatas) + len(pilares) != 2 or not divisas:
            texto = "Selecione uma sapata de divisa e o equilíbrio (outra sapata ou um pilar)"
        elif len(divisas) == 2:
            livres = [s for s in divisas if not any(v.sapata_divisa == s.id for v in pav.vigas_alavanca)]
            if len(livres) != 1:
                texto = "Duas sapatas de divisa: a viga alavanca sai da que ainda não tem; escolha uma só"
            divisas = livres
        if not texto:
            divisa = divisas[0]
            outro = next(x.id for x in (*sapatas, *pilares) if x.id != divisa.id)
            nome = proximo_titulo(padrao_do_tipo(self.projeto.padroes_titulo if self.projeto else [], "VigaAlavanca"),
                                  [x.nome for x in pav.vigas_alavanca])
            try:
                va = sp.viga_alavanca_entre(e, pav, divisa.id, outro, valores["b"], valores["h"], nome)
            except ValueError as erro:
                texto = f"{str(erro)[0].upper()}{str(erro)[1:]}"
        if texto:
            self.statusBar().showMessage(texto, 6000)
            self.mostrar_dica("fundacoes.viga_alavanca", f"{texto}. Esc cancela.")
            return False
        if not self._executar_dominio(criar(e, va, pav.id)):
            return False
        self._encerrar_espera_de_selecao(silencioso=True)
        planta.selecionar({va.id})
        self.statusBar().showMessage(f"{va.nome} lançada: {divisa.nome} → equilíbrio, {va.b * 100:.0f}x{va.h * 100:.0f} "
                                     "(Enter repete)", 6000)
        return True

    def _achar_na_fundacao(self, lista: str, ident: str):
        e = self._edificio_de_trabalho()
        for pav in (e.pavimentos if e else []):
            obj = next((x for x in getattr(pav, lista, []) if x.id == ident), None)
            if obj is not None:
                return e, pav, obj
        return e, None, None

    def editar_sapata(self, ident: str, aceitar=None) -> bool:
        """P.6i3b: dois cliques numa sapata lançada abrem a janela do lançamento preenchida
        (`sapatas.parametros_da_sapata`); Aplicar refaz a base em volta dos mesmos pilares, na mesma posição e ângulo
        (`sapatas.campos_redimensionados`), pelo comando `alterar` (desfazer). `aceitar(dialogo) -> bool` substitui o
        exec (testes e captura)."""
        from PySide6.QtWidgets import QDialog
        from estructo.modelo import comandos as cm
        from estructo.modelo import sapatas as sp
        from estructo_ui.sapatas.lancamento import DialogoSapata
        e, pav, sapata = self._achar_na_fundacao("sapatas", ident)
        if sapata is None:
            return False
        try:
            valores = sp.parametros_da_sapata(e, pav.id, sapata)
            _p, locais = sp.secoes_no_sistema_da_sapata(e, pav.id, sapata)
        except (ValueError, ZeroDivisionError) as erro:
            self.statusBar().showMessage(f"{sapata.nome}: {erro}", 6000)
            return False
        nomes = {p.id: p.nome for p in cj.pilares_da_fundacao(e)}
        dialogo = DialogoSapata(valores, self, pilares=[(nomes.get(i, i), s) for i, s in zip(sapata.pilares, locais)],
                                tipo_fixo="Associada" if sapata.tipo == "Associada" else "", editar=sapata.nome,
                                metalico=sp.sob_pilar_metalico(e, pav.id, sapata),
                                da_placa=lambda lado: sp.afastamento_da_divisa(e, pav.id, sapata, True, lado, None))
        aceitar = aceitar or getattr(self, "_aceitar_dialogo_teste", None)
        ok = aceitar(dialogo) if aceitar is not None else dialogo.exec() == QDialog.DialogCode.Accepted
        if not ok:
            return False
        try:
            dif = cm.alterar(e, ident, **sp.campos_redimensionados(e, pav.id, sapata, dialogo.valores()))
        except (ValueError, cm.ComandoRecusado) as erro:
            self.statusBar().showMessage(f"{sapata.nome}: {erro}", 6000)
            return False
        if not self._executar_dominio(dif):
            return False
        self.statusBar().showMessage(f"{sapata.nome} alterada", 6000)
        return True

    def editar_viga_alavanca(self, ident: str, aceitar=None) -> bool:
        """P.6i3b: dois cliques na viga alavanca abrem a janela da seção preenchida; Aplicar muda b e h pelo comando
        `alterar` (desfazer)."""
        from PySide6.QtWidgets import QDialog
        from estructo.modelo import comandos as cm
        from estructo_ui.sapatas.lancamento import DialogoVigaAlavanca
        e, _pav, va = self._achar_na_fundacao("vigas_alavanca", ident)
        if va is None:
            return False
        dialogo = DialogoVigaAlavanca({"b": va.b, "h": va.h}, self, editar=va.nome)
        aceitar = aceitar or getattr(self, "_aceitar_dialogo_teste", None)
        ok = aceitar(dialogo) if aceitar is not None else dialogo.exec() == QDialog.DialogCode.Accepted
        if not ok:
            return False
        try:
            dif = cm.alterar(e, ident, **dialogo.valores())
        except cm.ComandoRecusado as erro:
            self.statusBar().showMessage(f"{va.nome}: {erro}", 6000)
            return False
        if not self._executar_dominio(dif):
            return False
        self.statusBar().showMessage(f"{va.nome} alterada: {va.b * 100:.0f}x{va.h * 100:.0f} → "
                                     f"{dif.alterados[0].depois.b * 100:.0f}x{dif.alterados[0].depois.h * 100:.0f}", 6000)
        return True

    def _encerrar_espera_de_selecao(self, silencioso: bool = False) -> None:
        """Esc ou outro comando: encerra o que espera seleção na planta (viga entre pilares, bloco)."""
        self._escolha_apoio_escada = None                 # K.10c: «Escolher na planta» dos apoios da escada
        if getattr(self, "_bloco_por_selecao", None) is not None:
            self._bloco_por_selecao = None
            if not silencioso:
                self.statusBar().showMessage("Bloco cancelado", 3000)
        if getattr(self, "_associar_pilares", False):
            self._associar_pilares = False
            if not silencioso:
                self.statusBar().showMessage("Associar pilares cancelado", 3000)
        for attr, texto in (("_sapata_por_selecao", "Sapata"), ("_viga_alavanca_por_selecao", "Viga alavanca"),
                            ("_tubulao_por_selecao", "Tubulão")):
            if getattr(self, attr, None) is not None:   # P.6i2
                setattr(self, attr, None)
                if not silencioso:
                    self.statusBar().showMessage(f"{texto} cancelad{'o' if texto == 'Tubulão' else 'a'}", 3000)
        self._encerrar_viga_entre_pilares(silencioso)
        for p in self._plantas():
            p.confirma_selecao = False

    def calcular_bloco_selecionado(self, esforcos: dict | None = None):
        """Q.8b1: Fundações › Calcular bloco com um bloco selecionado na planta: abre a janela de cálculo do bloco do
        modelo (geometria do modelo, esforços por pilar e caso, visualizador). Devolve a janela (ou None)."""
        e = self._edificio_de_trabalho()
        ids = set(self._ids_do_modelo())
        achado = next(((pav, b) for pav in (e.pavimentos if e else []) for b in pav.blocos if b.id in ids), None)
        if achado is None:
            self.statusBar().showMessage("Selecione um bloco na planta para calcular", 5000)
            return None
        pav, bloco = achado
        try:
            janela = self._janela_do_bloco(e, pav, bloco, esforcos)
        except ValueError as erro:
            self.statusBar().showMessage(f"{bloco.nome}: {erro}", 6000)
            return None
        self._janela_bloco = janela
        janela.show()
        return janela

    def _janela_do_bloco(self, e, pav, bloco, esforcos: dict | None = None):
        """A `JanelaBlocoDoModelo` com os critérios e coeficientes do projeto (ValueError: bloco sem o que calcular)."""
        from estructo.analitico.combinacoes import coeficientes_do_projeto
        from estructo.fundacoes.blocos.criterios import parametros
        from estructo_ui.blocos.calculo_modelo import JanelaBlocoDoModelo
        return JanelaBlocoDoModelo(e, pav.id, bloco,
                                   parametros(self.projeto.criterios, e.norma, edificio=e.id, elemento=bloco.id),
                                   esforcos, coeficientes=coeficientes_do_projeto(self.projeto, e),
                                   executar_dominio=self._executar_dominio)

    def calcular_sapata_selecionada(self, esforcos: dict | None = None):
        """P.6i3d5b: Fundações › Calcular sapata com uma sapata selecionada na planta: abre a janela de cálculo da
        sapata do modelo (esforços por pilar e caso, resumo e avisos). Devolve a janela (ou None)."""
        e = self._edificio_de_trabalho()
        ids = set(self._ids_do_modelo())
        achado = next(((pav, s) for pav in (e.pavimentos if e else []) for s in getattr(pav, "sapatas", ())
                       if s.id in ids), None)
        if achado is None:
            self.statusBar().showMessage("Selecione uma sapata na planta para calcular", 5000)
            return None
        janela = self._janela_da_sapata(e, *achado, esforcos)
        self._janela_calculo_sapata = janela
        janela.show()
        return janela

    def _janela_da_sapata(self, e, pav, sapata, esforcos: dict | None = None):
        """A `JanelaSapataDoModelo` com os critérios do projeto, ligada ao editor da sapata e ao comando de centrar a base."""
        from estructo.analitico.combinacoes import coeficientes_do_projeto
        from estructo.criterios import valor_efetivo
        from estructo_ui.sapatas.calculo_modelo import JanelaSapataDoModelo
        from estructo.fundacoes.sapatas import processamento as psp
        crit = self.projeto.criterios

        def criterio(chave):
            return float(valor_efetivo(chave, crit, e.norma, edificio=e.id, elemento=sapata.id).valor)

        janela = JanelaSapataDoModelo(e, pav.id, sapata, criterio("peso_especifico_concreto_armado"),
                                      criterio("sapatas_gama_reaterro"), esforcos,
                                      coeficientes=coeficientes_do_projeto(self.projeto, e),
                                      modelo_contato=str(valor_efetivo("sapatas_modelo_contato", crit, e.norma,
                                                                       edificio=e.id, elemento=sapata.id).valor),
                                      flexao_tqs=psp.escolhas_tqs(self.projeto, e, sapata))
        janela.calculado.connect(lambda r, s=sapata: self._guardar_calculo_sapata(s, r))
        janela.base_na_resultante.connect(lambda campos, j=janela: self._centrar_sapata_na_resultante(j, campos))
        if janela.resultado is not None:
            self._guardar_calculo_sapata(sapata, janela.resultado)
        return janela

    def _centrar_sapata_na_resultante(self, janela, campos: dict) -> bool:
        """Sapatas especiais, fatia 1 (27/11/2026): a base da associada centrada na resultante pelo comando `alterar`
        (desfazer); a janela de cálculo recalcula com a sapata nova."""
        from estructo.modelo import comandos as cm
        e = self._edificio_de_trabalho()
        try:
            dif = cm.alterar(e, janela.sapata.id, **campos)
        except cm.ComandoRecusado as erro:
            self.statusBar().showMessage(f"{janela.sapata.nome}: {erro}", 6000)
            return False
        if not self._executar_dominio(dif):
            return False
        nova = next((s for pav in e.pavimentos for s in getattr(pav, "sapatas", ()) if s.id == janela.sapata.id), None)
        if nova is not None:
            janela.trocar_sapata(nova)
        self.statusBar().showMessage(f"{janela.sapata.nome}: base centrada na resultante das cargas", 6000)
        return True

    def _assinatura_sapata(self, sapata):
        """P.6i3d5c: o que o cálculo da sapata usou do modelo: ela mesma, os materiais efetivos (fck, fyk, cobrimento,
        que podem vir do edifício) e as seções dos pilares que nascem nela."""
        import copy
        from estructo.fundacoes.sapatas.calculo import materiais
        from estructo.modelo.sapatas import secao_do_pilar
        e = self._edificio_de_trabalho()
        pav = next((p for p in (e.pavimentos if e else []) if sapata in getattr(p, "sapatas", ())), None)
        try:
            secoes = tuple(tuple(map(tuple, secao_do_pilar(e, p, pav.id))) for p in cj.pilares_da_fundacao(e) if p.id in sapata.pilares)
            return copy.deepcopy(sapata), materiais(e, sapata), secoes
        except (AttributeError, ValueError, TypeError, IndexError):
            return None

    def calcular_muro_selecionado(self):
        """P.6c8d1: Geotecnia › Contenções › Calcular muro com um muro selecionado na planta: abre a janela de cálculo
        (estabilidade e dimensionamento em cada etapa, `fundacoes.muros.central`). Devolve a janela (ou None)."""
        from estructo_ui.janelas.calculo_muro import JanelaCalculoMuro
        e, pav, muro = self._fundacao_selecionada("muros")
        if muro is None:
            e, pav, cortina = self._fundacao_selecionada("cortinas")        # P.6h3: a cortina de estacas
            if cortina is not None:
                return self.calcular_cortina(e, pav, cortina)
            self.statusBar().showMessage("Selecione um muro de arrimo ou uma cortina de estacas na planta para calcular",
                                         5000)
            return None
        janela = JanelaCalculoMuro(self.projeto, e, pav.id, muro)
        self._janela_calculo_muro = janela
        janela.calculado.connect(lambda r, m=muro: self._guardar_calculo_muro(m, r))
        if janela.resultado is not None:
            self._guardar_calculo_muro(muro, janela.resultado)
        janela.show()
        return janela

    def calcular_cortina(self, e, pav, cortina):
        """P.6h3: a janela de cálculo da cortina de estacas (`fundacoes.cortinas.dimensionamento`, motor do MuroCalc)."""
        from estructo_ui.janelas.calculo_cortina import JanelaCalculoCortina
        janela = JanelaCalculoCortina(self.projeto, e, pav.id, cortina)
        janela.calculado.connect(lambda _r: self._veredito_da_cortina_mudou())   # P.6h9c
        self._janela_calculo_cortina = janela
        self._veredito_da_cortina_mudou()               # o construtor já calculou
        janela.show()
        return janela

    def _guardar_calculo_muro(self, muro, resultado) -> None:
        """P.6c8d1: o último cálculo do muro, com uma cópia dele na hora (o arranjo só vale para o mesmo muro)."""
        import copy
        if not hasattr(self, "_calculos_muro"):
            self._calculos_muro = {}
        self._calculos_muro[muro.id] = (copy.deepcopy(muro), resultado)

    def dados_do_detalhamento_do_muro(self, muro, pav=None):
        """P.6c8d2: os dados do detalhamento do muro (`aplicacoes.do_modelo.dados_do_muro`) com o arranjo do último
        cálculo, se ele ainda vale; senão None (o P.6c5 abre o editor com eles). Vale quando o muro é o mesmo e o
        cálculo refeito agora, com o edifício e os critérios atuais (fck das fundações, CAA, empuxo, γ…), dá o mesmo
        arranjo com os mesmos materiais: o que o muro herda do edifício também invalida o arranjo guardado."""
        from estructo.aplicacoes.do_modelo import dados_do_muro
        from estructo.fundacoes.muros.central import calcular_muro
        guardado = getattr(self, "_calculos_muro", {}).get(muro.id)
        e = self._edificio_de_trabalho()
        if guardado is None or guardado[0] != muro or guardado[1].erro is not None or e is None:
            return None
        agora = calcular_muro(self.projeto, e, muro)
        try:
            pid = pav.id if pav is not None else None
            antes, depois = dados_do_muro(muro, guardado[1], e, pid), dados_do_muro(muro, agora, e, pid)
        except ValueError:
            return None
        return antes if antes == depois else None

    def _guardar_calculo_sapata(self, sapata, resultado) -> None:
        """P.6i3d5c: o último cálculo da sapata, com a assinatura dela na hora (a armadura só vale para a mesma)."""
        if not hasattr(self, "_calculos_sapata"):
            self._calculos_sapata = {}
        self._calculos_sapata[sapata.id] = (self._assinatura_sapata(sapata), resultado)

    def armadura_calculada_da_sapata(self, sapata) -> dict | None:
        """P.6i3d5c: a envoltória da armadura inferior do último cálculo, se nada do que ele usou mudou desde então."""
        guardado = getattr(self, "_calculos_sapata", {}).get(sapata.id)
        if (guardado is None or guardado[0] is None or guardado[0] != self._assinatura_sapata(sapata)
                or guardado[1].erro is not None):
            return None
        if guardado[1].motor is not None:                  # Q.9g4: associada pelo motor do SapataCalc
            return guardado[1].motor["envoltoria"]
        arm = {eixo: arr for eixo, (arr, _comb) in guardado[1].armadura.items() if arr is not None}
        return arm or None

    def abrir_calculadora_bloco(self) -> None:
        """P.12c: calculadora de bloco sobre estacas isolado, em janela própria (não altera o modelo)."""
        from estructo_ui.blocos.calculadora import CalculadoraBloco
        self._calculadora_bloco = vigiar_verificacao(CalculadoraBloco())
        self._calculadora_bloco.show()

    def abrir_calculadora_sapata(self):
        """P.12b1: calculadora de sapata isolada, em janela própria (não altera o modelo). γc, γ do reaterro e os
        coeficientes das combinações vêm dos critérios do projeto aberto; sem projeto, dos padrões."""
        from estructo.criterios import POR_CHAVE, valor_efetivo
        from estructo_ui.sapatas.calculadora import CalculadoraSapata
        chaves = ("peso_especifico_concreto_armado", "sapatas_gama_reaterro")
        gama_c, gama_r = (float(POR_CHAVE[k].padrao) for k in chaves)
        coef = None
        e = self._edificio_de_trabalho() if self.projeto else None
        if e is not None:
            from estructo.analitico.combinacoes import coeficientes_do_projeto
            crit = self.projeto.criterios
            gama_c, gama_r = (float(valor_efetivo(k, crit, e.norma, edificio=e.id).valor) for k in chaves)
            coef = coeficientes_do_projeto(self.projeto, e)
        self._calculadora_sapata = vigiar_verificacao(CalculadoraSapata(gama_c, gama_r, coef))
        self._calculadora_sapata.show()
        return self._calculadora_sapata

    def abrir_calculadora_muro(self):
        """P.12b3: calculadora de muro de arrimo isolado (motor do MuroCalc, o mesmo do muro lançado), em janela própria;
        os critérios (FS mínimos, e/B, γsat, CAA) são os do projeto aberto, ou os padrões. Nada entra no projeto."""
        from estructo_ui.janelas.calculadora_muro import CalculadoraMuro
        criterios = list(self.projeto.criterios) if self.projeto else []
        self._calculadora_muro = _mostrar_e_calcular(vigiar_verificacao(CalculadoraMuro(criterios, calcular_ao_abrir=False)))
        return self._calculadora_muro

    def abrir_calculadora_reservatorio(self):
        """RS.3: calculadora de reservatórios isolada; «Lançar no modelador» (RS.4) leva o reservatório à planta aberta."""
        from estructo_ui.janelas.calculadora_reservatorio import CalculadoraReservatorio
        criterios = list(self.projeto.criterios) if self.projeto else []
        self._calculadora_reservatorio = _mostrar_e_calcular(vigiar_verificacao(CalculadoraReservatorio(
            criterios, calcular_ao_abrir=False, lancar=self.lancar_reservatorio_da_calculadora)))
        return self._calculadora_reservatorio

    def abrir_reservatorio_na_calculadora(self, edificio, pavimento, piscina):
        """RS.4: o reservatório lançado na calculadora, vinculado: calcula com o edifício e «Aplicar no modelo» grava as medidas
        e as barras. None quando a forma dele não é a da calculadora (quem chama abre a janela de cálculo da piscina)."""
        from estructo.modelo import modelos_reservatorio as mr
        from estructo_ui.janelas.calculadora_reservatorio import CalculadoraReservatorio
        try:
            mr.dados_do_modelo(edificio, pavimento, piscina)
        except ValueError as erro:
            self.statusBar().showMessage(str(erro), 8000)
            return None
        janela = CalculadoraReservatorio(
            self.projeto.criterios, calcular_ao_abrir=False, vinculo=(self.projeto, edificio, pavimento, piscina),
            aplicar=lambda d, barras: self.aplicar_reservatorio(edificio, piscina.id, d, barras),
            abrir_detalhe=lambda nome: self._abrir_folha_do_reservatorio(edificio, pavimento.id, nome))
        self._calculadora_reservatorio = _mostrar_e_calcular(vigiar_verificacao(janela))
        return self._calculadora_reservatorio

    def _abrir_folha_do_reservatorio(self, edificio, pavimento_id: str, nome: str) -> bool:
        """A folha `nome` gerada no processamento global, no editor de armaduras; False se não há ou está desatualizada."""
        doc = next((d for d in edificio.documentos if d.nome == nome and d.pavimento_id == pavimento_id
                    and not d.desatualizado), None)
        if doc is None:
            return False
        self.abrir_documento_do_projeto(edificio, doc.id)
        return True

    def aplicar_reservatorio(self, edificio, piscina_id: str, dados, barras: dict) -> bool:
        """RS.4: as medidas e as barras da calculadora no reservatório lançado (uma ação no desfazer)."""
        from estructo.modelo import comandos_reservatorio as cr
        try:
            dif = cr.atualizar(edificio, piscina_id, dados, barras)
        except ValueError as erro:
            self.statusBar().showMessage(f"Reservatório: {erro}", 8000)
            return False
        if dif.vazia:
            self.statusBar().showMessage(f"{dados.nome}: o modelo já está com estas medidas e barras", 6000)
            return True
        if not self._executar_dominio(dif):
            return False
        self.statusBar().showMessage(f"{dados.nome}: medidas e barras gravadas no modelo; o detalhe sai no próximo "
                                     "processamento global", 8000)
        return True

    def lancar_reservatorio_da_calculadora(self, dados, barras: dict) -> bool:
        """RS.4: o reservatório da calculadora preso ao cursor na planta aberta, até o clique do canto externo de baixo, à
        esquerda (`criar_reservatorio_concreto`)."""
        planta = self._planta_de_trabalho()
        if planta is None or planta.edificio is None:
            self._estado("erro", "Abra o modelador na planta do pavimento do reservatório e clique de novo em Lançar")
            self.statusBar().showMessage("Abra o modelador na planta do pavimento do reservatório para lançar", 8000)
            return False
        t, X, Y = dados.parede, dados.comprimento, dados.largura
        linhas, y = [[(0.0, 0.0), (X, 0.0), (X, Y), (0.0, Y)]], t
        for b in dados.vaos_y:
            x = t
            for a in dados.vaos_x:
                linhas.append([(x, y), (x + a, y), (x + a, y + b), (x, y + b)])
                x += a + t
            y += b + t
        self._reservatorio_a_lancar = (dados, dict(barras))
        planta.linhas_reservatorio = linhas
        if not self.iniciar_anotacao("reservatorio_concreto"):
            return False
        self.raise_()
        self.activateWindow()
        return True

    def criar_reservatorio_concreto(self, planta, ponto) -> bool:
        """RS.4: lança o reservatório da calculadora com o canto externo no clique e reabre a calculadora vinculada a ele."""
        from estructo.modelo import comandos_reservatorio as cr
        escolhido = getattr(self, "_reservatorio_a_lancar", None)
        if escolhido is None:
            return False
        dados, barras = escolhido
        e, pav_id = planta.edificio, planta.pavimento_ativo
        try:
            dif = cr.lancar(e, pav_id, dados, (round(float(ponto[0]), 4), round(float(ponto[1]), 4)), barras)
        except ValueError as erro:
            self.statusBar().showMessage(f"Reservatório: {erro}", 8000)
            return False
        if not self._executar_dominio(dif):
            return False
        self._reservatorio_a_lancar, planta.linhas_reservatorio = None, None
        planta.ativar_selecionar()
        pis = dif.criados[-1].objeto
        solta = getattr(self, "_calculadora_reservatorio", None)
        if solta is not None and solta.isVisible():
            pav = next(p for p in e.pavimentos if p.id == pav_id)
            solta.vincular((self.projeto, e, pav, pis),
                           lambda d, b: self.aplicar_reservatorio(e, pis.id, d, b),
                           lambda nome: self._abrir_folha_do_reservatorio(e, pav_id, nome))
        self.statusBar().showMessage(f"{pis.nome} lançado, vinculado ao edifício: Calcular piscina reabre a calculadora com "
                                     "ele", 8000)
        return True

    def abrir_calculadora_mef(self):
        """MF.3: calculadora de elementos finitos 2D e 3D isolada, em janela própria. Nada entra no projeto."""
        from estructo_ui.mef.janela import CalculadoraMEF
        self._calculadora_mef = vigiar_verificacao(CalculadoraMEF())
        self._calculadora_mef.show()
        return self._calculadora_mef

    def abrir_calculadora_puncao(self):
        """P.12b4: calculadora de punção isolada (motor do CalcPunc, o mesmo da punção do modelo), em janela própria.
        Nada entra no projeto."""
        from estructo_ui.janelas.calculadora_puncao import CalculadoraPuncao
        self._calculadora_puncao = _mostrar_e_calcular(vigiar_verificacao(CalculadoraPuncao(calcular_ao_abrir=False)))
        return self._calculadora_puncao

    def abrir_calculadora_estaca(self):
        """P.12c-estaca: calculadora de estaca isolada (motor do FundaCalc), em janela própria. Nada entra no projeto."""
        from estructo_ui.janelas.calculadora_estaca import CalculadoraEstaca
        self._calculadora_estaca = _mostrar_e_calcular(vigiar_verificacao(CalculadoraEstaca(calcular_ao_abrir=False)))
        return self._calculadora_estaca

    def abrir_calculadora_molas(self):
        """P.12e4: calculadora de molas de fundação (sapata ou bloco até 4 estacas), em janela própria. Nada entra no
        projeto."""
        from estructo_ui.janelas.calculadora_molas import CalculadoraMolas
        self._calculadora_molas = _mostrar_e_calcular(vigiar_verificacao(CalculadoraMolas(calcular_ao_abrir=False)))
        return self._calculadora_molas

    def abrir_calculadora_laje(self):
        """P.12c-laje: calculadora de laje maciça isolada (grelha e dimensionamento das lajes do modelo)."""
        from estructo_ui.janelas.calculadora_laje import CalculadoraLaje
        self._calculadora_laje = _mostrar_e_calcular(vigiar_verificacao(CalculadoraLaje(calcular_ao_abrir=False)))
        return self._calculadora_laje

    def abrir_calculadora_escada(self):
        """P.12c-escada: calculadora de escada lisa isolada (motor da escada lisa, D-891)."""
        from estructo_ui.janelas.calculadora_escada import CalculadoraEscada
        self._calculadora_escada = _mostrar_e_calcular(vigiar_verificacao(CalculadoraEscada(calcular_ao_abrir=False)))
        return self._calculadora_escada

    def abrir_escadas_especiais(self, dados=None, nome: str = "", inclinada: bool = False, armar=None):
        """K.9d2: escadas especiais em cascas (helicoidal, em L, em U, em balanço e com viga central), fora do modelo
        ou, com `dados`, a escada `nome` do modelo (K.9d4)."""
        from estructo_ui.janelas.escadas_especiais import JanelaEscadasEspeciais
        janela = JanelaEscadasEspeciais(calcular_ao_abrir=False)
        if dados is not None:
            janela.definir_dados(dados, nome, inclinada, armar)
        self._escadas_especiais = _mostrar_e_calcular(vigiar_verificacao(janela))
        return self._escadas_especiais

    def abrir_calculadora_chumbamento(self):
        """FR.8: calculadora de chumbamento de barras em concreto existente (procedimento França 9406, D-1243)."""
        from estructo_ui.janelas.calculadora_chumbamento import CalculadoraChumbamento
        self._calculadora_chumbamento = _mostrar_e_calcular(vigiar_verificacao(CalculadoraChumbamento(calcular_ao_abrir=False)))
        return self._calculadora_chumbamento

    def abrir_calculadora_consolo(self):
        """P.12e1: calculadora de consolo com almofada de elastômero (NBR 9062:2017). Nada entra no projeto."""
        from estructo_ui.janelas.calculadora_consolo import CalculadoraConsolo
        self._calculadora_consolo = _mostrar_e_calcular(vigiar_verificacao(CalculadoraConsolo(calcular_ao_abrir=False)))
        return self._calculadora_consolo

    def abrir_calculadora_dente(self):
        """PRE.12: calculadora do dente Gerber e do apoio da viga pré-moldada (NBR 9062:2017). Nada entra no projeto."""
        from estructo_ui.janelas.calculadora_dente import CalculadoraDente
        self._calculadora_dente = _mostrar_e_calcular(vigiar_verificacao(CalculadoraDente(calcular_ao_abrir=False)))
        return self._calculadora_dente

    def abrir_calculadora_calice(self):
        """PRE.14: calculadora do cálice de fundação do pilar pré-moldado (NBR 9062:2017). Nada entra no projeto."""
        from estructo_ui.janelas.calculadora_calice import CalculadoraCalice
        self._calculadora_calice = _mostrar_e_calcular(vigiar_verificacao(CalculadoraCalice(calcular_ao_abrir=False)))
        return self._calculadora_calice

    def abrir_calculadora_ligacao(self, ponta=None, ao_aplicar=None):
        """PRE.6c: calculadora da ligação viga-pilar pré-moldada (NBR 9062:2017), isolada ou, com `ponta`, na ponta de uma viga do modelo."""
        from estructo_ui.janelas.calculadora_ligacao import CalculadoraLigacao
        self._calculadora_ligacao = _mostrar_e_calcular(vigiar_verificacao(
            CalculadoraLigacao(calcular_ao_abrir=False, ponta=ponta, ao_aplicar=ao_aplicar)))
        return self._calculadora_ligacao

    def abrir_calculadora_furo_viga(self):
        """P.12e2: calculadora de furo em viga (motor das vigas do edifício, V.6c4), com os critérios de furo do edifício
        aberto, ou os padrões. Nada entra no projeto."""
        from estructo.vigas.calculadora_furo import criterios_do_projeto
        from estructo_ui.janelas.calculadora_furo_viga import CalculadoraFuroViga
        e = self._edificio_de_trabalho() if self.projeto else None
        criterios = criterios_do_projeto(self.projeto, e) if e is not None else None
        self._calculadora_furo_viga = _mostrar_e_calcular(vigiar_verificacao(
            CalculadoraFuroViga(calcular_ao_abrir=False, criterios=criterios)))
        return self._calculadora_furo_viga

    def abrir_calculadora_vento(self):
        """VN.1: calculadora de vento em edificações (NBR 6123:2023), com o telhado e o vento do edifício aberto. Só «Levar ao edifício»
        muda o projeto (VN.6): V0, S1, terreno, S3, classe e pressão interna."""
        from estructo.modelo import pre_moldado as pm
        from estructo_ui.janelas.calculadora_vento import CalculadoraVento
        from estructo_ui.janelas.edificio import SubstituirEdificio
        aberto = self._edificio_de_trabalho() if self.projeto else None

        def edificio():
            """O edifício em que a calculadora abriu, enquanto o projeto dele estiver aberto."""
            return next((e for e in self.projeto.edificios if e is aberto and e.tipo_estrutura == pm.METALICA), None) if self.projeto else None

        def levar(vento) -> bool:
            novo = copy.copy(aberto)
            novo.vento = vento
            self._configurar(SubstituirEdificio(self.projeto, aberto, novo))
            return aberto.vento == vento
        self._calculadora_vento = _mostrar_e_calcular(vigiar_verificacao(
            CalculadoraVento(calcular_ao_abrir=False, edificio=edificio if aberto is not None else None, levar=levar)))
        return self._calculadora_vento

    def abrir_calculadora_perfil_metalico(self):
        """MET.5: calculadora de barra de aço laminada, soldada ou tubular (NBR 8800:2024). Nada entra no projeto."""
        from estructo_ui.janelas.calculadora_perfil_metalico import CalculadoraPerfilMetalico
        self._calculadora_perfil_metalico = _mostrar_e_calcular(vigiar_verificacao(CalculadoraPerfilMetalico(calcular_ao_abrir=False)))
        return self._calculadora_perfil_metalico

    def abrir_calculadora_travessas(self):
        """MET.14l2g: calculadora das travessas de perfis duplos (NBR 8800:2024 e EN 1993-1-1). Nada entra no projeto."""
        from estructo_ui.janelas.calculadora_travessas import CalculadoraTravessas
        self._calculadora_travessas = _mostrar_e_calcular(vigiar_verificacao(CalculadoraTravessas(calcular_ao_abrir=False)))
        return self._calculadora_travessas

    def abrir_calculadora_ligacao_metalica(self, tipo: str = ""):
        """MET.13: calculadora de ligação metálica por elementos finitos (NBR 8800:2024). Abre na modelagem, sem calcular, já no `tipo` pedido.
        Nada entra no projeto."""
        from PySide6.QtCore import Qt

        from estructo_ui.janelas.calculadora_ligacao_metalica import CalculadoraLigacaoMetalica
        self._calculadora_ligacao_metalica = c = vigiar_verificacao(CalculadoraLigacaoMetalica(calcular_ao_abrir=False))
        # fechada, não reabre (o botão cria outra): sai da memória com a malha e o resultado, em vez de ficar até a próxima
        c.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        eu, ref = weakref.ref(self), weakref.ref(c)
        c.destroyed.connect(lambda *_: eu() is not None and eu()._esquecer_calculadora_ligacao_metalica(ref()))
        if tipo:
            c.tipo.setCurrentIndex(c.tipo.findData(tipo))
        c.show()
        return c

    def _esquecer_calculadora_ligacao_metalica(self, fechada) -> None:
        if fechada is self._calculadora_ligacao_metalica:       # com outra aberta depois dela, fica a outra
            self._calculadora_ligacao_metalica = None

    def abrir_conversor_unidades(self):
        """P.12e3: conversor de unidades, em janela própria. Nada entra no projeto."""
        from estructo_ui.janelas.conversor_unidades import ConversorUnidades
        self._conversor_unidades = ConversorUnidades()
        self._conversor_unidades.show()
        return self._conversor_unidades

    def abrir_calculadora_alavanca(self):
        """P.12b2: calculadora de viga alavanca isolada. Ainda não há motor de dimensionamento da viga alavanca (os
        esforços chegam com o G04T/G10A): abre o editor da sapata de divisa com viga alavanca (P.6a4) fora do modelo,
        com a armadura informada, e o título diz que ela não foi dimensionada. Nada entra no projeto."""
        from estructo_ui.janelas.alavanca import JanelaAlavanca
        janela = JanelaAlavanca(None, parent=self)
        janela.setWindowTitle("Calculadora — viga alavanca (armadura informada, não dimensionada)")
        vigiar_verificacao(janela)
        janela.show()
        self._calculadora_alavanca = janela
        return janela


def _ler_e_preparar(caminho):
    """Lê o projeto e já deixa pronto o 3D do primeiro edifício (`cena3d.preparar`); sem Qt, roda fora da linha da
    interface. Uma falha na preparação não impede a abertura: a vista refaz a conta no lugar de sempre.
    M11 (13/12/2026): também a conferência dos documentos de desenho (`modelo.conferir_documentos`, o memo que a
    janela passa a usar) e os traços da fonte Romans (a primeira planta desenhada os pedia: 0,1 a 0,2 s, com o import
    do ezdxf). Devolve (aberto, memo dos documentos ou None)."""
    aberto = arquivo_projeto.abrir_detalhado(caminho)
    projeto = aberto.projeto
    memo = None
    if not aberto.somente_leitura and projeto is not None and projeto.edificios:
        from estructo.cena3d import preparar
        try:
            preparar(projeto.edificios[0])
        except Exception:   # noqa: BLE001 (só adianta conta; o erro, se houver, aparece na vista como antes)
            pass
    if not aberto.somente_leitura and projeto is not None:
        from estructo.modelo import conferir_documentos
        try:
            memo = conferir_documentos(projeto, {})
        except Exception:   # noqa: BLE001 (idem: a janela confere no lugar de sempre e mostra o erro como antes)
            memo = None
        try:
            from estructo.desenho.fonte_romans import _glifos
            _glifos()
        except Exception:   # noqa: BLE001 (idem)
            pass
    return aberto, memo


def _mostrar_e_calcular(janela):
    """JA.6 (15/12/2026): a calculadora aparece já com os dados padrão e o primeiro Calcular roda logo depois, com a
    janela de andamento sobre ela (antes a janela só aparecia depois do cálculo: laje ~1,9 s, estaca ~0,9 s na nuvem).
    O resultado é o mesmo Calcular de antes.

    JA.12 (20/12/2026, notebook): o temporizador de 0 ms podia vencer a 1ª pintura (no Windows a pintura da janela
    nova chega depois), e o Calcular entrava antes de a janela aparecer (estaca e punção ~100 ms a mais na nuvem). Agora
    o Calcular espera a 1ª pintura da janela (sem pintura, como no `offscreen`, 300 ms depois de mostrada)."""
    from PySide6.QtCore import QEvent, QObject, QTimer

    class _DepoisDaPintura(QObject):
        def __init__(self) -> None:
            super().__init__(janela)
            self.feito = False

        def eventFilter(self, obj, evento) -> bool:          # noqa: N802 (Qt)
            if obj is janela and evento.type() == QEvent.Type.Paint:
                self.disparar()
            return False

        def disparar(self) -> None:
            if self.feito:
                return
            self.feito = True
            janela.removeEventFilter(self)
            QTimer.singleShot(0, janela, janela.calcular)

    vigia = _DepoisDaPintura()
    janela.installEventFilter(vigia)
    janela.show()
    QTimer.singleShot(300, vigia, vigia.disparar)
    return janela
