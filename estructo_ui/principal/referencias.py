"""Referências externas ligadas ao DXF (P.17g, D-392 item 10).

Métodos da `JanelaPrincipal` (item 10 da revisão de otimização, 24/11/2026), copiados sem mudança de
`janela_principal.py`; a janela herda deste mixin, e `self` é sempre a `JanelaPrincipal`.
"""
from __future__ import annotations

from contextlib import contextmanager

from PySide6.QtGui import QColor
from PySide6.QtWidgets import QMessageBox
from estructo.modelo.comandos import ComandoRecusado
from estructo.modelo.comandos import criar
from estructo_ui import preferencias as pref
from estructo_ui.janelas import elementos as jel
from estructo_ui.navegador import alvo_do_item


class ReferenciasExternasMixin:
    # --- títulos dos elementos (07/11/2026) ---------------------------------------------------
    # --- P.17g: referências externas ligadas ao DXF (D-392 item 10) ---------------------------------------------
    def _pasta_do_projeto(self):
        from pathlib import Path
        return Path(self.caminho_projeto).parent if getattr(self, "caminho_projeto", None) else None

    def _mostrar_referencias(self, dados: list) -> None:
        from estructo_ui.referencias_externas import DESCRICAO_REFERENCIA, AtributosReferencia
        objetos = []
        for d in dados:
            e = next((x for x in self.projeto.edificios if x.id == d[1]), None) if self.projeto else None
            pav = next((p for p in e.pavimentos if p.id == d[2]), None) if e is not None else None
            ref = next((x for x in pav.desenhos if x.id == d[3]), None) if pav is not None else None
            if ref is not None:
                objetos.append(AtributosReferencia(ref, e, self._pasta_do_projeto()))
        if objetos:
            self.inspector.mostrar(DESCRICAO_REFERENCIA, objetos, objetos[0].obj.nome)

    def _configurar_referencias(self, objetos, alteracoes: dict) -> None:
        """Visível, cores originais, bloqueio e escala pelo `configurar_referencia`, uma ação só no Ctrl+Z."""
        from estructo.desenho.referencia_externa import configurar_referencia
        difs = []
        for o in objetos:
            try:
                campos = o.campos_do_dominio(alteracoes)
                if campos:
                    difs.append(configurar_referencia(o.edificio, o.obj.id, **campos))
            except (ValueError, ComandoRecusado) as recusa:
                self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
                return
        if not difs:
            return
        self.pilha_desfazer.beginMacro(difs[0].descricao if len(difs) == 1 else "Configurar referências externas")
        for dif in difs:
            self._executar_dominio(dif)
        self.pilha_desfazer.endMacro()

    def pedir_arquivo_referencia(self):
        """Gancho dos testes: o DXF novo da referência (Trocar arquivo…) ou None."""
        from PySide6.QtWidgets import QFileDialog
        caminho, _ = QFileDialog.getOpenFileName(self, "Trocar arquivo da referência externa", "",
                                                 "Desenho DXF (*.dxf)")
        return caminho or None

    def recarregar_referencia(self, objeto, trocar: bool = False) -> bool:
        """Botões do painel: relê o DXF ligado, ou liga a referência a outro DXF (mesma configuração e inserção)."""
        from estructo.desenho.referencia_externa import recarregar_referencia
        caminho = None
        if trocar:
            caminho = self.pedir_arquivo_referencia()
            if not caminho:
                return False
        try:
            dif = recarregar_referencia(objeto.edificio, objeto.obj.id, caminho, self._pasta_do_projeto())
        except (ValueError, ComandoRecusado) as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        feito = bool(self._executar_dominio(dif))
        if feito:
            self.statusBar().showMessage(f"{dif.descricao}: em dia com o arquivo", 4000)
        return feito

    def _vigiar_referencias(self) -> None:
        """Vigia os DXF ligados (QFileSystemWatcher). Quando a lista de arquivos muda (projeto aberto, referência
        inserida ou trocada), confere todos e recarrega os que mudaram desde a última leitura."""
        from estructo.desenho import referencia_externa as rx
        arquivos = sorted({rx.config(d)["arquivo"] for e in (self.projeto.edificios if self.projeto else [])
                           for pav in e.pavimentos for d in rx.referencias_do_pavimento(pav)} - {""})
        if arquivos == getattr(self, "_arquivos_vigiados", None):
            return
        self._arquivos_vigiados = arquivos
        vigia = getattr(self, "_vigia_referencias", None)
        if vigia is None:
            from PySide6.QtCore import QFileSystemWatcher
            vigia = self._vigia_referencias = QFileSystemWatcher(self)
            vigia.fileChanged.connect(self._arquivo_de_referencia_mudou)
        if vigia.files():
            vigia.removePaths(vigia.files())
        from pathlib import Path
        existentes = [a for a in arquivos if Path(a).is_file()]
        if existentes:
            vigia.addPaths(existentes)
        self.recarregar_referencias_alteradas()

    def _arquivo_de_referencia_mudou(self, caminho: str) -> None:
        """O DXF mudou no disco: espera o programa que grava terminar (meio segundo) e recarrega."""
        from PySide6.QtCore import QTimer

        def depois() -> None:
            from pathlib import Path
            vigia = getattr(self, "_vigia_referencias", None)
            if vigia is not None and Path(caminho).is_file() and caminho not in vigia.files():
                vigia.addPath(caminho)                 # o CAD que grava trocando o arquivo tira o caminho do vigia
            self.recarregar_referencias_alteradas()
        QTimer.singleShot(500, depois)

    def recarregar_referencias_alteradas(self) -> int:
        """Recarrega as referências cujo DXF mudou; devolve quantas."""
        from estructo.desenho import referencia_externa as rx
        if self.projeto is None:
            return 0
        n = 0
        for e in self.projeto.edificios:
            for ident in rx.referencias_alteradas(e, self._pasta_do_projeto()):
                try:
                    dif = rx.recarregar_referencia(e, ident, pasta_projeto=self._pasta_do_projeto())
                except ComandoRecusado:
                    continue
                n += bool(self._executar_dominio(dif))
        if n:
            self.statusBar().showMessage(f"{n} referência(s) externa(s) recarregada(s): o DXF mudou", 5000)
        return n

    def _acao_campo(self, chave: str, acao: str, painel=None) -> None:
        """`painel`: o da vista de trabalho; sem ele, o da janela."""
        painel = painel or self.inspector
        objetos = painel.objetos
        if not objetos or self.projeto is None:
            return
        objeto = objetos[0]
        tipo = getattr(objeto, "tipo_titulo", None)
        if acao == "proximo_titulo" and tipo:
            from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
            atual = objeto.get("nome")
            titulo = proximo_titulo(padrao_do_tipo(self.projeto.padroes_titulo, tipo), objeto.titulos_em_uso(),
                                    ignorar=atual)
            painel.preencher(chave, titulo)
            self.statusBar().showMessage(f"Próximo título disponível: {titulo} (Aplicar para confirmar)", 5000)
        elif acao == "padrao_titulo":
            self.editar_padroes_titulo(tipo)
        elif acao == "etapas_muro":
            self.editar_etapas_muro(objeto)
        elif acao == "camadas_muro":
            self.editar_camadas_muro(objeto)
        elif acao in (jel.ACAO_COR_HACHURA, jel.ACAO_FUNDO_HACHURA, jel.ACAO_COR_BORDA_HACHURA):   # 22/11/2026
            from PySide6.QtWidgets import QColorDialog
            atual = objeto.get(chave) or "#808080"
            cor = QColorDialog.getColor(QColor(atual), self, "Cor da hachura")
            if cor.isValid():
                painel.preencher(chave, cor.name().upper())
        elif acao == jel.ACAO_DADOS_SONDAGEM:                              # P.17f
            self.editar_dados_sondagem(objeto)
        elif acao == jel.ACAO_SONDAGEM_CORTINA:                            # P.6h6 (D-683)
            self.escolher_sondagem_cortina(objeto)
        elif acao == jel.ACAO_TIRANTES_CORTINA:                            # P.6h8 (D-686)
            self.editar_tirantes_cortina(objeto)
        elif acao == jel.ACAO_ANALISE_CORTINA:                             # P.6h9
            self.abrir_analise_cortina(objeto)
        elif acao == jel.ACAO_APOIOS_ESCADA:
            self.editar_apoios_escada(objeto)
        elif acao in ("recarregar_referencia", "trocar_referencia"):       # P.17g
            self.recarregar_referencia(objeto, trocar=acao == "trocar_referencia")

    def editar_apoios_escada(self, objeto, apoios: list | None = None,
                             escolhido: tuple[int, str] | None = None) -> None:
        """K.10b: a tabela dos apoios da escada; o OK aplica pelo comando de domínio `alterar` (painel com `dominio`),
        uma ação só no Ctrl+Z. K.10c: «Escolher na planta» fecha a janela e espera o clique no elemento
        (`_escolha_apoio_escada`); o clique reabre a janela com a lista em edição (`apoios`) e o elemento na linha
        (`escolhido` = (linha, id))."""
        from estructo_ui.janelas.apoios_escada import ESCOLHER, JanelaApoiosEscada
        escada = objeto.obj
        if objeto.edificio is None or objeto.pavimento is None:
            return
        self.janela_apoios_escada = janela = JanelaApoiosEscada(escada, objeto.edificio, objeto.pavimento.id, self,
                                                                apoios=apoios)
        if escolhido is not None:
            janela.definir_elemento(*escolhido)
        resultado = janela.exec()
        self.janela_apoios_escada = None
        if resultado == ESCOLHER:
            self._escolha_apoio_escada = (objeto, janela.apoios(), janela.linha_a_escolher, janela.ids_candidatos())
            self.statusBar().showMessage(f"Apoios da {escada.nome}: clique no elemento de apoio (no vazio, volta à "
                                         "tabela)", 8000)
            return
        if resultado and janela.alterado():
            self._aplicar_pelo_dominio([objeto], {"apoios": janela.apoios()})
            self._ao_clicar_no_3d(escada.id, False)          # o painel volta com o resumo novo

    def _clique_na_escolha_de_apoio(self, ident: str) -> None:
        """K.10c: clique durante «Escolher na planta». Elemento que pode apoiar: volta à tabela com ele na linha;
        vazio: volta à tabela sem mudar; outro elemento: avisa e continua esperando."""
        objeto, apoios, linha, candidatos = self._escolha_apoio_escada
        if ident and ident not in candidatos:
            self.statusBar().showMessage("Esse elemento não pode apoiar a escada (vigas, lajes, muros, blocos e pilares "
                                         "das plantas dela); clique em outro ou no vazio", 6000)
            return
        self._escolha_apoio_escada = None
        self.editar_apoios_escada(objeto, apoios, (linha, ident) if ident else None)

    def editar_etapas_muro(self, objeto) -> None:
        """P.6c7b: a tabela das etapas construtivas do muro; o OK aplica pelo comando de domínio `alterar` (painel com
        `dominio`), uma ação só no Ctrl+Z."""
        from estructo_ui.janelas.etapas_muro import JanelaEtapasMuro
        muro = objeto.obj
        edificio = next((e for e in self.projeto.edificios if any(
            any(x is muro for x in p.muros) for p in e.pavimentos)), None)
        self.janela_etapas_muro = janela = JanelaEtapasMuro(muro, edificio, self)
        if janela.exec() and janela.alterado():
            self._aplicar_pelo_dominio([objeto], {"etapas": janela.etapas()})
            self._ao_clicar_no_3d(muro.id, False)            # o painel volta com o resumo novo
        self.janela_etapas_muro = None

    def escolher_sondagem_cortina(self, objeto, escolha: str | None = None) -> None:
        """P.6h6 (D-683): o furo das camadas do solo da cortina, entre as sondagens com camadas do edifício (com a
        distância à linha); «A mais próxima da linha» limpa a escolha. Aplica pelo comando de domínio `alterar`.
        `escolha` (o texto da lista) pula a pergunta, para os testes."""
        from estructo.fundacoes.cortinas.sondagem import distancia_ao_eixo
        c, e = objeto.obj, objeto.edificio
        if e is None:
            return
        furos = sorted(((s, distancia_ao_eixo(s, c.pontos)) for p in e.pavimentos for s in p.sondagens if s.camadas),
                       key=lambda sd: sd[1])
        if not furos:
            self.statusBar().showMessage("Não há sondagem com camadas no edifício: a cortina usa o solo homogêneo do "
                                         "empuxo", 6000)
            return
        proxima = "A mais próxima da linha"
        itens = [proxima] + [f"{s.nome} ({d:.2f} m da linha)".replace(".", ",") for s, d in furos]
        if escolha is None:
            from PySide6.QtWidgets import QInputDialog
            atual = next((i + 1 for i, (s, _d) in enumerate(furos) if s.id == c.sondagem), 0)
            escolha, ok = QInputDialog.getItem(self, "Sondagem da cortina", "Furo das camadas do solo:", itens, atual,
                                               False)
            if not ok:
                return
        novo = None if escolha == proxima else furos[itens.index(escolha) - 1][0].id
        if novo != c.sondagem:
            self._aplicar_pelo_dominio([objeto], {"sondagem": novo})
            self._ao_clicar_no_3d(c.id, False)

    def editar_dados_sondagem(self, objeto) -> None:
        """P.17f: o boletim do furo (NSPT, camadas, NA); o OK aplica pelo comando de domínio `alterar`, uma ação só no
        Ctrl+Z."""
        from estructo_ui.janelas.sondagem import JanelaDadosSondagem
        s = objeto.obj
        planta = self._planta_de_trabalho()
        e = getattr(planta, "edificio", None)
        pav = next((p for p in e.pavimentos if any(x is s for x in p.sondagens)), None) if e is not None else None
        self.janela_dados_sondagem = janela = JanelaDadosSondagem(
            s, self, cota_planta=float(pav.cota) if pav is not None else 0.0)   # boca vazia = cota da planta
        if self.executar_janela_esquema(janela) and janela.alterado():
            self._aplicar_pelo_dominio([objeto], janela.campos())
            self._ao_clicar_no_3d(s.id, False)
        self.janela_dados_sondagem = None

    def abrir_perfil_solo(self) -> bool:
        """P.17f: Geotecnia › Perfil do solo: o perfil pelas sondagens selecionadas na planta (duas ou mais), na ordem
        da reta do primeiro ao último furo escolhido; sem seleção, todas as sondagens da planta."""
        from estructo.modelo import sondagens as sg
        from estructo_ui.janelas.sondagem import JanelaPerfilSolo
        planta = self._planta_de_trabalho()
        e = getattr(planta, "edificio", None)
        pav = next((p for p in e.pavimentos if p.id == planta.pavimento_ativo), None) if e is not None else None
        if pav is None:
            self.statusBar().showMessage("Abra o modelador na planta das sondagens para ver o perfil do solo", 5000)
            return False
        escolhidas = set(getattr(planta, "selecao", ()) or ())
        furos = [s for s in pav.sondagens if s.id in escolhidas] or list(pav.sondagens)
        furos = [s for s in furos if not sg.validar_sondagem(s, "s") and s.camadas]
        if len(furos) < 2:
            self.statusBar().showMessage("O perfil do solo precisa de duas sondagens com camadas nesta planta "
                                         "(selecione as do perfil)", 6000)
            return False
        self.janela_perfil_solo = janela = JanelaPerfilSolo(sg.perfil(furos, float(pav.cota)), self)
        self.executar_janela_esquema(janela)
        return True

    def editar_tirantes_cortina(self, objeto) -> None:
        """P.6h8 (D-686): a tabela das linhas de tirantes da cortina; o OK aplica pelo comando de domínio `alterar`, uma
        ação só no Ctrl+Z."""
        from estructo_ui.janelas.tirantes_cortina import JanelaTirantesCortina
        cortina = objeto.obj
        edificio = getattr(objeto, "edificio", None) or next(
            (e for e in self.projeto.edificios if any(cortina in getattr(p, "cortinas", ()) for p in e.pavimentos)), None)
        self.janela_tirantes_cortina = janela = JanelaTirantesCortina(cortina, self, edificio, self.projeto)
        if janela.exec() and janela.alterado():
            self._aplicar_pelo_dominio([objeto], {"linhas_tirante": janela.linhas()})
            self._ao_clicar_no_3d(cortina.id, False)
        self.janela_tirantes_cortina = None

    def abrir_analise_cortina(self, objeto, resultado=None):
        """P.6h9: a janela de análise da cortina (diagramas por fase, no estilo do visualizador do pórtico). O cálculo
        roda fora da linha da interface quando a janela abre sem resultado. Devolve a janela."""
        from estructo_ui.janelas.analise_cortina import JanelaAnaliseCortina
        cortina = objeto.obj
        edificio = getattr(objeto, "edificio", None) or next(
            (e for e in self.projeto.edificios if any(cortina in getattr(p, "cortinas", ()) for p in e.pavimentos)), None)
        pav = getattr(objeto, "pavimento", None) or next(
            (p for p in edificio.pavimentos if cortina in getattr(p, "cortinas", ())), None)
        janela = JanelaAnaliseCortina(self.projeto, edificio, cortina, float(pav.cota), resultado)
        janela.calculada.connect(lambda _v: self._veredito_da_cortina_mudou())
        self.janela_analise_cortina = janela
        if janela.veredito is not None:                 # com o resultado pronto, o veredito já saiu no construtor
            self._veredito_da_cortina_mudou()
        janela.show()
        return janela

    def _veredito_da_cortina_mudou(self) -> None:
        """P.6h9c: a planta redesenha (contorno vermelho da cortina que não passa)."""
        for p in self._plantas() if hasattr(self, "_plantas") else ():
            p.redesenhar()

    def editar_camadas_muro(self, objeto) -> None:
        """P.6c8c2: a tabela das camadas do aterro do muro; o OK aplica pelo comando de domínio `alterar`, uma ação só
        no Ctrl+Z."""
        from estructo_ui.janelas.camadas_muro import JanelaCamadasMuro
        muro = objeto.obj
        edificio = next((e for e in self.projeto.edificios if any(
            any(x is muro for x in p.muros) for p in e.pavimentos)), None)
        self.janela_camadas_muro = janela = JanelaCamadasMuro(muro, edificio, self)
        if janela.exec() and janela.alterado():
            self._aplicar_pelo_dominio([objeto], {"camadas": janela.camadas()})
            self._ao_clicar_no_3d(muro.id, False)
        self.janela_camadas_muro = None

    def _edificio_selecionado(self):
        """Edifício do item escolhido na árvore; sem escolha, o do pavimento de trabalho."""
        indices = self.arvore.selectionModel().selectedIndexes() if self.projeto else []
        dado = self.modelo_arvore.itemFromIndex(indices[0]).data() if indices else None
        if isinstance(dado, tuple) and len(dado) > 1:
            for e in self.projeto.edificios:
                if e.id == dado[1]:
                    return e
        return self._edificio_de_trabalho()

    def editar_anotacoes(self, disciplina: str = "", *, compatibilizacao: bool = False) -> None:
        """Anotações e compatibilização do edifício (D.2O.1, ANO-01 e ANO-04)."""
        e = self._edificio_selecionado() if self.projeto else None
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto com um edifício", 4000)
            return
        from estructo.modelo.anotacoes import DISCIPLINAS
        from estructo_ui.janelas.anotacoes import JanelaAnotacoes, SubstituirAnotacoes
        if compatibilizacao and not disciplina:
            disciplina = DISCIPLINAS[0]
        self.janela_anotacoes = janela = JanelaAnotacoes(self.projeto, e, disciplina, self)
        if janela.exec() and janela.alterado():
            self._configurar(SubstituirAnotacoes(self.projeto, e, janela.anotacoes))
        self.janela_anotacoes = None

    def criar_folha(self):
        """Folha nova na pasta Desenhos da planta (D.2O.2, DOC-13); entra na lista de emissão "Em edição"."""
        e = self._edificio_selecionado() if self.projeto else None
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto com um edifício", 4000)
            return None
        from estructo_ui.janelas.emissao import DialogoCriarFolha, SubstituirFolhas
        indices = self.arvore.selectionModel().selectedIndexes()
        dado = self.modelo_arvore.itemFromIndex(indices[0]).data() if indices else None
        planta = dado[2] if isinstance(dado, tuple) and dado[0] in ("pavimento", "grupo", "folha") else self.pavimento_atual
        escritorio = getattr(self.projeto.criterios_pranchas, "modelo_carimbo", "") == "Escritório"
        dialogo = DialogoCriarFolha(e, planta or "", self, escritorio, self.projeto.criterios_pranchas)
        if not dialogo.exec():
            return None
        folha = dialogo.folha()
        self._configurar(SubstituirFolhas(self.projeto, e, e.folhas + [folha], f"Criar folha {folha.titulo}"))
        if folha.pavimento_id:
            self.selecionar_na_arvore(("folha", e.id, folha.pavimento_id, folha.id))
        self.statusBar().showMessage(f"Folha {folha.titulo} criada, em edição na lista de emissão", 5000)
        return folha

    def criar_folhas_de_continuacao(self, edificio, folhas) -> bool:
        """«Puxar detalhes» (DOC-18): as folhas de continuação entram na lista de emissão, em edição."""
        from estructo_ui.janelas.emissao import SubstituirFolhas
        if not folhas:
            return True
        self._configurar(SubstituirFolhas(self.projeto, edificio, edificio.folhas + list(folhas),
                                          "Criar folhas de continuação " + ", ".join(f.titulo for f in folhas)))
        self.statusBar().showMessage("Folhas de continuação criadas: " + ", ".join(f.titulo for f in folhas), 6000)
        return True

    def editar_lista_emissao(self) -> None:
        """Lista de emissão do edifício (D.2O.2, DOC-02)."""
        e = self._edificio_selecionado() if self.projeto else None
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto com um edifício", 4000)
            return
        from estructo_ui.janelas.emissao import JanelaListaEmissao, SubstituirFolhas
        janela = JanelaListaEmissao(self.projeto, e, self)
        # SF.2: «Atualizar folhas» na lista refaz as desatualizadas sem fechar a lista
        janela.definir_atualizar_desenhos(lambda ids, e=e: self.atualizar_folhas(e, ids))
        if janela.exec() and janela.alterado():
            self._configurar(SubstituirFolhas(self.projeto, e, janela.folhas, "Alterar lista de emissão"))
        if janela.folha_para_abrir:                    # pedido de 23/11/2026: «Abrir folha» na lista
            self.abrir_folha(e.id, janela.folha_para_abrir)

    def emitir_folhas(self, pasta: str | None = None, folha_ids=None, formatos=None, sem_revisao: bool | None = None,
                      data: str | None = None, pedido_ia=None, edificio=None):
        """P.7l (DOC-19, DOC-23): Emitir as folhas do edifício em DXF e PDF numa pasta; as emitidas ganham a revisão
        (numa alteração da lista de emissão), a não ser que «Emitir sem gerar revisão» esteja marcado. Os argumentos
        pulam a janela (testes e MCP). Devolve o `ResultadoEmissao` (None se cancelado)."""
        from estructo.desenho import emitir as emt
        e = edificio or (self._edificio_selecionado() if self.projeto else None)
        if e is None or not e.folhas:
            self.statusBar().showMessage("Crie as folhas na lista de emissão antes de emitir", 5000)
            return None
        # EM.26: os processos abrem e aquecem enquanto o engenheiro escolhe as folhas
        prontos = None
        try:
            if folha_ids is None or pedido_ia is not None:
                prontos = emt.processos_prontos(e, self._processos_da_emissao())
                if prontos is not None:
                    # EM.32: e já refazem as plantas que não são do modelo e do programa de agora
                    prontos.adiantar(self.projeto, e, self._desenho_no_processo(), self._conta_da_entrada())
            return self._emitir_folhas(e, pasta, folha_ids, formatos, sem_revisao, data, pedido_ia, prontos)
        finally:
            if prontos is not None:
                prontos.fechar()

    def _emitir_folhas(self, e, pasta, folha_ids, formatos, sem_revisao, data, pedido_ia, prontos):
        import datetime

        from estructo.desenho import emitir as emt
        from estructo_ui.janelas.emissao import SubstituirFolhas
        pela_janela = folha_ids is None or pedido_ia is not None
        if pela_janela:
            from estructo_ui.janelas.emitir import JanelaEmitir
            janela = JanelaEmitir(self.projeto, e, pasta or "", self)
            if pedido_ia is not None:          # M.4b: (folhas, formatos, cliente) pedidos pela IA; o engenheiro emite
                janela.pedido_da_ia(*pedido_ia)
            if not self.executar_janela_emitir(janela):
                return None
            if prontos is not None:
                prontos.parar_de_adiantar()         # daqui em diante o projeto pode mudar (textos das lajes)
            pasta, folha_ids, formatos = janela.pasta.text().strip(), janela.escolhidas(), janela.formatos()
            sem_revisao = janela.sem_revisao.isChecked()
            subpasta = janela.subpasta.isChecked()
        else:
            subpasta = False
        from estructo.tqs.forma_importada import detalhes_alterados_nas_folhas
        alterados = detalhes_alterados_nas_folhas(e, folha_ids) if pela_janela else []
        if alterados and not self.confirmar_emissao_tqs(
                "A fôrma de " + ", ".join(d.nome for d in alterados) + " mudou depois da importação do TQS, e a "
                "armadura importada foi desenhada para a fôrma antiga (detalhe marcado ⚠). Emitir assim mesmo?"):
            return None                     # T.9 (R15): confirmação antes de emitir
        if pela_janela and not self._conferir_aco_antes_de_emitir(e, folha_ids):
            return None
        if pela_janela and not self._otimizar_lajes_antes_de_emitir(e, folha_ids):
            return None
        data = data or datetime.date.today().strftime("%d/%m/%Y")
        from estructo_ui.janelas.andamento_passos import andamento
        # EM.12 (13/12/2026): a preparação das folhas em segundo plano (EM.9) para durante a emissão e volta depois:
        # as duas disputavam o interpretador (OBRA-3, 36 folhas: 63 s com ela rodando, 52 s sem)
        preparo = getattr(self, "_preparo_folhas", None)
        if preparo is not None and preparo.ocupado():
            preparo.parar()
        self._emitindo = True                   # e não recomeça no meio (as plantas refeitas pedem outra passada)
        # EM.19 (14/12/2026): a marca do modelo, uma vez; o desenho já refeito do mesmo modelo não é refeito
        entrada = self._entrada_do_modelo(e)
        nao_refeitas: dict[str, list[str]] = {}         # SF.6: o que saiu como estava, para avisar e manter a marca

        def refazer(excluir=frozenset(), folhas=None):
            self.refazer_plantas_das_folhas(e, folha_ids if folhas is None else folhas, excluir, entrada)
            for f_id, textos in self._folhas_nao_refeitas.items():
                nao_refeitas.setdefault(f_id, []).extend(textos)
        try:
            with andamento(self, "Emitir", "Refazendo as plantas e os cortes das folhas…", total=2) as a:  # 04/12/2026
                a.avisar(0, 2, "Refazendo as plantas e os cortes das folhas…")
                # EM.15 (14/12/2026): o refazer corre dentro da emissão, com as folhas sem plantas já nos processos
                r = emt.emitir(self.projeto, e, folha_ids, pasta, data, formatos or emt.FORMATOS, bool(sem_revisao),
                               self.projeto.criterios_pranchas,
                               lambda pav, caminho, e=e: self._gravar_planta(e, pav, caminho),
                               subpasta, self._processamentos_do_memorial(e), aviso=a.avisar,
                               # os prontos já ocupam memória: a conta da memória livre é a de antes deles
                               processos=self._processos_da_emissao() if prontos is None else prontos.n,
                               prontos=prontos, refazer=refazer,
                               desenho_no_processo=self._desenho_no_processo(), entrada=entrada)
            if r.trocas:
                # EM.16: as plantas, cortes e notas refeitos nos processos entram no modelo numa ação só, antes da
                # revisão das folhas (como o refazer daqui, que vem antes da emissão)
                from estructo.modelo import comandos as cm
                self._executar_dominio(r.trocas[0] if len(r.trocas) == 1 else cm.Diferenca(
                    "Refazer plantas e cortes das folhas", e.id,
                    alterados=tuple(a for d in r.trocas for a in d.alterados)))
        finally:
            self._emitindo = False
            if preparo is not None and hasattr(self, "pedir_preparo_das_folhas"):
                self.pedir_preparo_das_folhas()
        # SF.1: a emissão refez as plantas, os cortes e as notas e otimizou os textos das lajes das folhas escolhidas:
        # elas ficam em dia (a lista da emissão é uma cópia: marcar nela e na do edifício)
        from estructo.modelo.invalidacao import marcar_refeitas
        for f_id, textos in r.nao_refeitas.items():
            nao_refeitas.setdefault(f_id, []).extend(textos)
        travadas = {f.id for f in e.folhas if any(a.startswith(f"{f.titulo}: emissão travada") for a in r.avisos)}
        titulos = {f.id: f.titulo for f in e.folhas}
        r.avisos += [f"{titulos[i]}: saiu com o desenho guardado, não foi possível refazer "
                     + "; ".join(dict.fromkeys(textos)) + "." for i, textos in nao_refeitas.items() if i not in travadas]
        em_dia = set(folha_ids or ()) - nao_refeitas.keys()
        marcar_refeitas(self.projeto, e, em_dia, r.folhas)
        marcar_refeitas(self.projeto, e, em_dia)
        if r.emitidas:
            self._configurar(SubstituirFolhas(self.projeto, e, r.folhas, f"Emitir {len(r.emitidas)} folha(s)"))
        from estructo import resultados_grupos as rgp
        faltam = rgp.nao_conferidos(getattr(e, "processamento", None))     # R.1b: avisa, não bloqueia
        self.statusBar().showMessage(f"Emitidos {len(r.arquivos)} arquivo(s) em {r.pasta or pasta}"
                                     + (f"; {len(r.avisos)} aviso(s)" if r.avisos else "")
                                     + (f"; não conferido(s): {', '.join(faltam)}" if faltam else ""), 8000)
        if r.avisos and pela_janela:
            QMessageBox.information(self, "Emitir", "\n".join(r.avisos))
        return r

    def _desenho_no_processo(self):
        """EM.16: a conta que refaz a planta, o corte e as notas de uma folha num processo de trabalho da emissão (a
        tabela de camadas das Configurações vai junto, porque o processo não lê as Configurações)."""
        import functools

        from estructo_ui.principal import desenhos_da_folha as ddf
        from PySide6.QtWidgets import QApplication
        return functools.partial(ddf.refeito, tabela=pref.ler_tabelas_camadas(self.configuracoes).get("formas"),
                                 fonte=QApplication.font().toString(),
                                 pasta_fontes=getattr(self.preferencias, "pasta_fontes_shx", ""))

    def _conta_da_entrada(self):
        """EM.32: a conta da marca do modelo (`_entrada_do_modelo`) para um processo de trabalho da emissão."""
        import functools

        from estructo_ui.principal import desenhos_da_folha as ddf
        return functools.partial(ddf.entrada, extra=ddf.extra_da_marca(
            pref.ler_tabelas_camadas(self.configuracoes).get("formas")))

    def _entrada_do_modelo(self, edificio, so_estrutura: bool = False) -> str:
        """EM.19: a marca do modelo de onde as plantas, cortes e notas das folhas são refeitos, com a tabela de camadas
        das Configurações e a fonte do aplicativo (`desenhos_da_folha.extra_da_marca`)."""
        from estructo.desenho import planta_folha as plf
        from estructo_ui.principal import desenhos_da_folha as ddf
        conta = plf.entrada_da_estrutura if so_estrutura else plf.entrada_do_modelo
        return conta(self.projeto, edificio,
                     ddf.extra_da_marca(pref.ler_tabelas_camadas(self.configuracoes).get("formas")))

    def _processos_da_emissao(self) -> int:
        """EM.14: as folhas com vistas em processos de trabalho, quantos o processamento global usaria (Configurações ›
        Desempenho, ou a regra automática pela memória livre), e quantos cabem na memória livre e na meta de 3 GB além
        da obra aberta (EM.16, `processos_trabalho.processos_da_emissao`)."""
        from estructo import execucao_global as eg
        from estructo import processos_trabalho as pt
        fixo = int(getattr(getattr(self, "preferencias", None), "processos_global", 0) or 0)
        n = eg.processos_disponiveis(fixo)
        if fixo in pt.PROCESSOS_FIXOS:          # o número fixo das Configurações vale como no global, sem olhar a memória
            return n
        return pt.processos_da_emissao(n, pt.memoria_livre_mb(), self._memoria_da_obra_mb())   # EM.16

    def _memoria_da_obra_mb(self) -> float | None:
        """EM.19 (14/12/2026): a memória desta janela que mede os processos da emissão: a menor vista nesta obra. Depois
        de uma emissão a janela fica maior (OBRA-7: 0,9 → 1,9 GB, desenhos montados e memória não devolvida), mas cada
        processo continua do tamanho da obra (~1,2 GB), e a regra dos 3 GB caía para 1 processo (2ª emissão 134 s)."""
        from estructo import processos_trabalho as pt
        agora = pt.memoria_deste_processo_mb()
        guardada = getattr(self, "_memoria_vista_da_obra", None)
        obra = id(self.projeto)                 # o id, para não segurar a obra fechada
        if agora is None:
            return guardada[1] if guardada is not None and guardada[0] == obra else None
        if guardada is None or guardada[0] != obra or agora < guardada[1]:
            self._memoria_vista_da_obra = guardada = (obra, agora)
        return guardada[1]

    def _otimizar_lajes_antes_de_emitir(self, edificio, folha_ids) -> bool:
        """PG.34 (Eng. Rodrigo, 11/12/2026): as plantas de lajes das folhas escolhidas que saíram do processamento
        global com o arranjo rápido dos textos são otimizadas antes de emitir, sem perguntar."""
        from estructo.aplicacoes import laje_desenho as ld
        docs = {d.id: d for d in edificio.documentos}
        ids = {v.documento_id for v in edificio.vistas_folha if v.folha_id in folha_ids
               and v.documento_id in docs and ld.tem_textos_rapidos(docs[v.documento_id])}
        if ids:
            self.otimizar_textos_lajes(edificio, documento_ids=ids)
        return True

    def executar_janela_emitir(self, janela) -> bool:
        """Gancho dos testes."""
        return bool(janela.exec())

    def confirmar_emissao_tqs(self, texto: str) -> bool:
        """T.9: confirmação de emitir folha com detalhe importado do TQS de fôrma alterada (gancho dos testes)."""
        r = QMessageBox.question(self, "Emitir", texto, QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                 QMessageBox.StandardButton.No)
        return r == QMessageBox.StandardButton.Yes

    def _conferir_aco_antes_de_emitir(self, e, folha_ids) -> bool:
        """AS.1b: com folha da estrutura metálica na emissão, os choques e erros que ninguém ignorou aparecem antes. True: segue."""
        from estructo.aco import conferencia_modelo as cma
        from estructo.modelo.emissao import CONTEUDO_METALICA
        from estructo_ui.janelas import em_segundo_plano
        if not any(f.conteudo == CONTEUDO_METALICA for f in e.folhas if f.id in folha_ids):
            return True
        casos, fora = em_segundo_plano.executar(lambda: cma.conferir_tudo(e), "Conferindo as peças de aço...", self, "Emitir")
        texto, faltam = cma.abertos(casos), cma.fora_da_conferencia(fora)
        if not texto:                                # só com peças fora não há o que corrigir: o aviso não segura a emissão
            if faltam:
                self.statusBar().showMessage(f"{faltam}.", 10000)
            return True
        escolha = self.perguntar_erros_do_aco(f"O modelo de aço ainda tem {texto}.{f' {faltam}.' if faltam else ''} Emitir assim mesmo?")
        if escolha == "conferir":
            self.conferir_modelo_de_aco()
        return escolha == "emitir"

    def perguntar_erros_do_aco(self, texto: str) -> str:
        """«emitir», «conferir» ou «» (gancho dos testes)."""
        caixa = QMessageBox(QMessageBox.Icon.Warning, "Emitir", texto, parent=self)
        emitir = caixa.addButton("Emitir assim mesmo", QMessageBox.ButtonRole.AcceptRole)
        conferir = caixa.addButton("Conferir modelo", QMessageBox.ButtonRole.ActionRole)
        cancelar = caixa.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        caixa.setDefaultButton(conferir)
        caixa.setEscapeButton(cancelar)
        caixa.exec()
        return {emitir: "emitir", conferir: "conferir"}.get(caixa.clickedButton(), "")

    def _gravar_planta(self, edificio, pavimento_id: str, caminho: str) -> float:
        """P.7l: a planta de fôrmas do pavimento em DXF (P.7l1), numa vista da planta fora da tela. Devolve o N da
        escala 1:N da vista (a do PDF da folha, P.7l2)."""
        from estructo.desenho import config_dwg as cd
        from estructo.desenho import esquema_plotagem as ep
        from estructo_ui.planta import exportar_dxf as ex
        from estructo_ui.planta.vista import VistaPlanta
        vista = VistaPlanta()
        vista.arranjar_fundacao = True      # D-1549: títulos dos pilares sob o rótulo do bloco ou da sapata (Ctrl+P)
        try:
            vista.carregar(edificio, pavimento_id)
            try:
                config = cd.do_edificio(edificio.config_dwg, ep.do_edificio(edificio.esquema_plotagem))
            except (ep.EsquemaInvalido, cd.ConfigDwgInvalida):
                config = cd.padrao()
            tabela = pref.ler_tabelas_camadas(self.configuracoes).get("formas")
            ex.exportar_planta_formas(vista, caminho, config, tabela)
            return vista.escala_vista
        finally:
            vista.deleteLater()

    def editar_criterios_pranchas(self) -> None:
        """Critérios da distribuição de pranchas do projeto (D.2O.3, DOC-05)."""
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        from estructo_ui.janelas.criterios_pranchas import JanelaCriteriosPranchas, SubstituirCriteriosPranchas
        janela = JanelaCriteriosPranchas(self.projeto, self)
        if janela.exec() and janela.alterado():
            self._configurar(SubstituirCriteriosPranchas(self.projeto, janela.criterios()))

    @contextmanager
    def _preparo_parado(self):
        """GD.7 (14/12/2026): a preparação das folhas em segundo plano (EM.9) parada durante o «Gerar detalhamento»,
        como na emissão (EM.12): ela preparava as folhas que ele estava montando e disputava o interpretador."""
        preparo = getattr(self, "_preparo_folhas", None)
        if preparo is not None and preparo.ocupado():
            preparo.parar()
        self._emitindo = True                   # e não recomeça no meio (as plantas refeitas pedem outra passada)
        try:
            yield
        finally:
            self._emitindo = False
            if preparo is not None and hasattr(self, "pedir_preparo_das_folhas"):
                self.pedir_preparo_das_folhas()

    def gerar_detalhamento(self):
        """Documentação › Folhas › Gerar detalhamento: as etapas com a preparação das folhas em segundo plano parada
        (GD.7); o corpo em `_gerar_detalhamento`."""
        with self._preparo_parado():
            return self._gerar_detalhamento()

    def detalhar_selecao(self):
        """MET.22e: «Gerar detalhamento» com os desenhos das peças escolhidas já marcados."""
        if not self.vistas_desenho.cabe or not self._selecao_3d:
            self.statusBar().showMessage("Detalhar a seleção: escolha antes as peças de aço na planta, no 3D ou na vista de trabalho", 8000)
            return None
        with self._preparo_parado():
            return self._gerar_detalhamento(da_selecao=True)

    def _escolha_metalica(self, edificio):
        """MET.22e: a árvore dos desenhos do edifício metálico; None nos outros ou sem peças de aço."""
        from estructo.modelo.emissao import CONTEUDO_METALICA, formatos_preferidos
        from estructo.modelo.pre_moldado import e_metalico
        if not e_metalico(edificio) or edificio is not self.vistas_desenho.edificio or self.vistas_desenho.obra() is None:
            return None
        from estructo_ui.janelas.gerar_metalica import EscolhaMetalica
        return EscolhaMetalica(edificio, self.vistas_desenho.obra(), self.projeto.criterios_pranchas, self._selecao_3d,
                               formatos_preferidos(CONTEUDO_METALICA, self.projeto.criterios_pranchas)[0])

    def _numerar_pecas(self, edificio) -> bool:
        """AS.2b: guarda as marcas antes de desenhar; em dia, segue."""
        from estructo.aplicacoes import numerar_pecas as np
        from estructo.modelo.comandos import ComandoRecusado
        try:
            dif = np.numerar(edificio, self.projeto.criterios)
        except ComandoRecusado:
            return True
        return self._executar_dominio(dif)

    def _formatos_das_metalicas(self, edificio, metalica) -> None:
        """Grava os formatos escolhidos nos critérios de pranchas."""
        import copy

        from estructo_ui.janelas.criterios_pranchas import SubstituirCriteriosPranchas
        novos = metalica.arranjos()
        if novos != {g: list(a) for g, a in self.projeto.criterios_pranchas.arranjo_metalicas.items()}:
            criterios = copy.deepcopy(self.projeto.criterios_pranchas)
            criterios.arranjo_metalicas = novos
            self._configurar(SubstituirCriteriosPranchas(self.projeto, criterios))

    def _tirar_das_folhas(self, edificio, nomes) -> bool:
        """Os desenhos metálicos `nomes` saem das folhas não emitidas, para voltarem no formato escolhido; a folha que fica vazia sai."""
        from estructo.desenho import folhas_metalicas as fm
        from estructo.modelo import comandos as cm
        from estructo_ui.desfazer import AlterarValor
        vistas, vazias = fm.nas_folhas(edificio, nomes)
        if not vistas:
            return True
        lugares = [(edificio.folhas.index(f), f) for f in vazias]

        def escrever(com_elas: bool) -> None:
            fora = {f.id for f in vazias}
            edificio.folhas = [f for f in edificio.folhas if f.id not in fora]
            if com_elas:
                for k, f in lugares:
                    edificio.folhas.insert(k, f)
            self.projeto.registrar_alteracao()
            self._atualizar_no_edificios()
        self.pilha_desfazer.beginMacro("Refazer folhas da estrutura metálica")       # as vistas e as folhas voltam juntas no Ctrl+Z
        try:
            feito = self._executar_dominio(cm.apagar(edificio, vistas))
            if feito and vazias:
                self.pilha_desfazer.push(AlterarValor("Tirar folhas vazias", f"folhas:{edificio.id}", lambda: True, escrever, False))
        finally:
            self.pilha_desfazer.endMacro()
        return feito

    def _gerar_detalhamento(self, da_selecao: bool = False):
        """Documentação › Folhas › Gerar detalhamento (pedido de 25/11/2026): o usuário escolhe livremente o que vira
        folha (fôrmas, armaduras de fundações, pilares, vigas, lajes...) e de quais pavimentos; as folhas novas entram
        na lista de emissão e as vistas numa ação só do desfazer. Devolve o `ResultadoGerar` (None se cancelado)."""
        e = self._edificio_selecionado() if self.projeto else None
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto com um edifício", 4000)
            return None
        from estructo.aplicacoes import origem_armaduras as oa
        from estructo.desenho import gerar_folhas as gf
        from estructo_ui.janelas.emissao import SubstituirFolhas
        from estructo_ui.janelas.gerar_detalhamento import JanelaGerarDetalhamento
        self.janela_gerar = janela = JanelaGerarDetalhamento(e, self, self._escolha_metalica(e))
        if da_selecao and janela.metalica is not None:
            janela.marcar({gf.METALICAS})
            janela.metalica.marcar_selecao()
        if not janela.exec():
            self.janela_gerar = None
            return None
        self.janela_gerar = None
        opcao = janela.origem_das_armaduras()            # T.7e: a obra importada tem duas opções de armadura
        if not self.armaduras_da_opcao(e, opcao):
            return None
        so_tqs = opcao == oa.TQS         # nada se calcula: sem grelha dos textos e sem cabos
        a_atualizar = janela.folhas_a_atualizar()        # SF.1: as já geradas que ficaram para trás (antes de gerar)
        from estructo.desenho import folha as fl
        from estructo_ui.janelas.andamento_passos import andamento
        cabos = []
        formas = encomendados = cabos_no_processo = None
        etapas_do_calculo = set() if so_tqs else janela.categorias() & {"lajes", "protensao"}
        grelhas = self._grelhas_do_global(e) if "lajes" in etapas_do_calculo else None
        def planta(pav, escala=None, locacao="", e=e):
            return self.planta_para_folha(e, pav, escala, locacao)
        from estructo_ui.principal.desenhos_da_folha import escala_da_vista
        planta.escala_da_vista = escala_da_vista                   # GD.26
        planta.marca = lambda e=e: self._entrada_do_modelo(e)      # EM.21: a marca do refazer da emissão
        planta.marca_da_estrutura = lambda e=e: self._entrada_do_modelo(e, so_estrutura=True)       # EM.25
        corte = (lambda pav, escala=None, e=e: self.corte_para_folha(e, pav, escala))
        def processos(executor=None):
            """GD.23: as folhas de fôrmas nos processos dos textos das lajes, se abertos, ou em novos."""
            import functools

            from PySide6.QtWidgets import QApplication

            from estructo.desenho.formas_em_processos import Processos
            from estructo_ui.principal import desenhos_da_folha as ddf
            tabela = pref.ler_tabelas_camadas(self.configuracoes).get("formas")
            fontes = getattr(self.preferencias, "pasta_fontes_shx", "")
            desenhos = functools.partial(ddf.do_gerar, tabela=tabela, pasta_fontes=fontes,
                                         fonte=QApplication.font().toString())
            return Processos(self.projeto, desenhos,
                             0 if executor is not None else self._processos_da_emissao(), executor)
        try:
            if "lajes" in etapas_do_calculo:
                encomendados = self.encomendar_textos_lajes(e, janela.pavimentos(), grelhas)
            if "protensao" in etapas_do_calculo and getattr(encomendados, "executor", None) is not None:
                # GD.10: os cabos num dos processos dos textos, enquanto a tela monta as folhas de fôrmas (o mesmo
                # edifício de quando eram calculados junto dos textos, GD.8)
                from estructo.desenho import etapas_detalhamento as ed
                cabos_no_processo = encomendados.executor.submit(
                    ed.protensao_no_processo, e.id, janela.pavimentos(), *self._grelhas_da_protensao(e))
            if encomendados is not None and gf.FORMAS in janela.categorias():
                # GD.10 (14/12/2026): as folhas de fôrmas montadas enquanto os processos refazem os textos das lajes
                # (a planta de fôrmas não lê as plantas de lajes nem os cabos; o edifício volta como estava) e
                # entregues ao `gerar` de depois, como se tivessem sido feitas ali; OBRA-3: as fôrmas eram ~10 s
                with andamento(self, "Gerar detalhamento", "Preparando as folhas de fôrmas…") as a, fl.memoria():
                    formas = gf.gerar(e, janela.categorias(), janela.pavimentos(), self.projeto.criterios_pranchas,
                                      planta=planta, corte=corte, aviso=a.avisar, so_formas=True,
                                      processos=processos(getattr(encomendados, "executor", None)))
        except BaseException:
            if encomendados is not None:
                encomendados.close()
            raise
        if "lajes" in etapas_do_calculo:
            # PG.34: as plantas de lajes do processamento global (arranjo rápido dos textos) ganham o arranjo completo
            # antes de ir para as folhas
            # GD.8 (14/12/2026): os cabos calculados enquanto os processos refazem as plantas de lajes (a etapa não lê
            # as plantas de lajes nem as muda; a diferença dela entra depois, como antes); OBRA-3: −6 s
            calcular = None
            if cabos_no_processo is not None:
                def calcular(futuro=cabos_no_processo):
                    cabos.append(futuro.result())
            elif "protensao" in etapas_do_calculo:
                def calcular(e=e, pavs=janela.pavimentos()):
                    cabos.append(self._calcular_protensao(e, pavs))
            self.otimizar_textos_lajes(e, pavimentos=janela.pavimentos(), grelhas=grelhas, enquanto=calcular,
                                       encomendados=encomendados)
        if "protensao" in etapas_do_calculo and not self._etapa_protensao(e, janela.pavimentos(),
                                                                         cabos[0] if cabos else None):
            return None
        if gf.PRE_MOLDADOS in janela.categorias() and not self._etapa_pecas(e):
            return None
        from estructo.aplicacoes.metalica_folha import TIPO
        desenhos = None                                  # MET.22e: os nomes dos desenhos metálicos que vão para as folhas
        if gf.METALICAS in janela.categorias():
            if janela.metalica is not None:
                self._formatos_das_metalicas(e, janela.metalica)
            escolha = janela.metalica.escolha() if janela.metalica is not None else None
            if janela.metalica is not None and janela.metalica.numerar.isChecked() and not self._numerar_pecas(e):
                return None
            etapa = self._etapa_pecas(e, "estrutura_metalica", escolha=escolha)
            if not etapa:
                return None
            fora = {v.id for v in e.vistas_desenho if not v.emitir}
            if escolha is not None:
                desenhos = frozenset(etapa.nomes)
            elif fora:                               # a vista desmarcada na lista fica em dia, mas não entra em folha nova
                desenhos = frozenset(d.nome for d in e.documentos if d.tipo == TIPO and d.aplicacao.get("vista_id") not in fora)
            if janela.metalica is not None and janela.metalica.refazer.isChecked() and not self._tirar_das_folhas(e, etapa.nomes):
                return None
        # GD.7: as caixas dos documentos e da relação do aço contadas uma vez entre dois comandos (`folha.memoria`; o
        # `comandos.aplicar` esquece o que guardou)
        with andamento(self, "Gerar detalhamento", "Preparando as folhas…") as a, fl.memoria():
            r = gf.gerar(e, janela.categorias(), janela.pavimentos(), self.projeto.criterios_pranchas,
                         planta=planta, corte=corte, aviso=a.avisar, formas=formas, desenhos=desenhos,
                         processos=processos() if formas is None and gf.FORMAS in janela.categorias() else None)
        if r.novas or r.alteradas:
            # 27/11/2026: a folha de fôrmas que já existia pode voltar com a área do corte ajustada (`alteradas`)
            trocar = {f.id: f for f in r.alteradas}
            # 07/12/2026: na sequência padrão do projeto (perspectivas, locação, fundações, pilares, pavimentos de
            # baixo para cima, cortes); com folha já emitida, as novas vão no fim (a numeração emitida não muda)
            from estructo.modelo.emissao import lista_com_novas
            lista = lista_com_novas([trocar.get(f.id, f) for f in e.folhas], list(r.novas), e.pavimentos)
            self._configurar(SubstituirFolhas(self.projeto, e, lista, "Gerar detalhamento: "
                                              + ", ".join(f.titulo for f in r.novas + r.alteradas)))
        if not r.diferenca.vazia and not self._executar_dominio(r.diferenca):
            return None
        if r.cortes:
            # EO.2 (07/12/2026): os cortes automáticos do edifício (sem nenhum lançado) ficam no modelo, como os
            # lançados à mão: a linha e a letra aparecem nas plantas e a marca leva à folha de cortes
            from estructo_ui.desfazer import AlterarValor

            def escrever(cortes, e=e):
                e.cortes = list(cortes)
                if self.projeto is not None:
                    self.projeto.registrar_alteracao()
            self.pilha_desfazer.push(AlterarValor(f"Cortes do edifício {', '.join(c.titulo for c in r.cortes)}",
                                                  f"cortes:{e.id}", lambda e=e: list(e.cortes), escrever,
                                                  list(e.cortes) + list(r.cortes)))
            # SF.3: as plantas que já estavam em folha passam a ter as linhas novas (as desta geração já as têm)
            from estructo.modelo.invalidacao import marcar_cortes
            marcar_cortes(e, e, [c for c in e.cortes if c.id not in {x.id for x in r.cortes}], e.cortes,
                          exceto={f.id for f in r.novas})
        partes = r.resumo or ["nada novo a pôr em folha"]
        if gf.PERSPECTIVAS in janela.categorias():
            # GD.4 (Eng. Rodrigo, 11/12/2026): os renders das perspectivas ficam prontos aqui, não ao abrir/emitir
            from estructo.desenho import etapas_detalhamento as ed
            with andamento(self, "Gerar detalhamento", "Renderizando as perspectivas…") as a:
                n = ed.renderizar_perspectivas(e, self.projeto.criterios_pranchas,
                                               aviso=lambda t, i, k: a.avisar(i - 1, k, t))
            if n:
                partes.append(f"{n} perspectiva(s) renderizada(s)")
        self._conferir_tabela_de_cargas(e)       # SF.5: a tabela guardada que acabou de entrar na folha pode ser antiga
        if janela.atualizar_desatualizadas.isChecked():
            # SF.1: as folhas desatualizadas das etapas e as que esta geração marcou (cotas automáticas, textos e
            # cabos refeitos agora) ficam em dia com o modelo de agora
            ids = set(a_atualizar) | set(gf.desatualizadas_das_etapas(e, janela.categorias(), janela.pavimentos()))
            atualizadas = self.atualizar_folhas(e, ids, mensagem=False)
            if atualizadas:
                partes.append(f"{len(atualizadas)} folha(s) atualizada(s)")
        if r.nao_couberam:
            partes.append("maiores que uma folha vazia: " + ", ".join(r.nao_couberam))
        self.statusBar().showMessage("Gerar detalhamento: " + "; ".join(partes), 15000)
        self.mostrar_faltas_so_tqs()
        return r

    def atualizar_folhas(self, edificio, folha_ids=None, mensagem: bool = True) -> list[str]:
        """SF.1 (Eng. Rodrigo, 19/12/2026: «ao atualizar o detalhamento, as modificações feitas no modelador ou
        armaduras são refletidas nas pranchas geradas»): as folhas desatualizadas (`folha_ids`; None = todas) ficam em
        dia com o modelo sem perder o acabamento delas: a planta, o corte e as notas são refeitos pelo modelo de agora
        (as cotas e anotações são do modelo e vêm junto; a posição, a escala e o recorte de cada vista ficam), os
        textos rápidos das plantas de lajes (do processamento) são otimizados e as perspectivas renderizadas de novo
        quando mudaram. Os detalhes de armadura já são vivos na folha (P.7a): o que o processamento ou o editor mudou
        já está nela. A folha de armação com fôrma de elemento mudada depois do último processamento continua
        desatualizada até o processamento global refazer os detalhes (os esforços são os da fôrma antiga). Devolve os
        títulos das folhas que ficaram em dia."""
        from estructo.desenho import folha as fl
        from estructo.modelo.emissao import CONTEUDO_METALICA, CONTEUDO_PECAS
        from estructo.modelo.invalidacao import marcar_refeitas
        ids = [f.id for f in edificio.folhas if f.desatualizada and (folha_ids is None or f.id in set(folha_ids))]
        if not ids:
            return []
        for conteudo, etapa in ((CONTEUDO_PECAS, "pecas_pre_moldadas"), (CONTEUDO_METALICA, "estrutura_metalica_nas_folhas")):
            if any(f.conteudo == conteudo for f in edificio.folhas if f.id in ids) and not self._etapa_pecas(edificio, etapa):
                return []
        from estructo_ui.janelas.andamento_passos import andamento
        with self._preparo_parado(), andamento(self, "Atualizar folhas", "Refazendo as plantas e os cortes…",
                                               total=3) as a:
            a.avisar(0, 3, "Refazendo as plantas e os cortes…")
            self.refazer_plantas_das_folhas(edificio, ids, entrada=self._entrada_do_modelo(edificio))
            a.avisar(1, 3, "Otimizando os textos das lajes…")
            self._otimizar_lajes_antes_de_emitir(edificio, set(ids))
            if any(f.conteudo == "Perspectivas" for f in edificio.folhas if f.id in ids):
                a.avisar(2, 3, "Renderizando as perspectivas…")
                from estructo.desenho import etapas_detalhamento as ed
                ed.renderizar_perspectivas(edificio, self.projeto.criterios_pranchas)
        nao_refeitas = self._folhas_nao_refeitas
        em_dia, falta_global = marcar_refeitas(self.projeto, edificio, set(ids) - nao_refeitas.keys())
        conflitos = []
        with fl.memoria():
            for f in edificio.folhas:
                if f.titulo in em_dia and f.id in ids and fl.conflitos_da_folha(edificio, f,
                                                                                 self.projeto.criterios_pranchas):
                    conflitos.append(f.titulo)
        if self.projeto is not None:
            self.projeto.registrar_alteracao()
        if hasattr(self, "redesenhar_folhas"):
            self.redesenhar_folhas()
        if hasattr(self, "_atualizar_no_edificios"):
            self._atualizar_no_edificios()
        if mensagem:
            partes = [f"{len(em_dia)} folha(s) atualizada(s)"]
            if falta_global:
                partes.append("processe o edifício para refazer os detalhes de: " + ", ".join(falta_global))
            if nao_refeitas:
                partes.append("não foi possível refazer: " + "; ".join(t for ts in nao_refeitas.values() for t in ts))
            if conflitos:
                partes.append("confira a disposição (desenho sobreposto ou fora da área): " + ", ".join(conflitos))
            self.statusBar().showMessage("Atualizar folhas: " + "; ".join(partes), 12000)
        return em_dia

    def confirmar_atualizar_folhas_ia(self, titulos: list[str], cliente: str) -> bool:
        """SF.4: a IA pediu para atualizar as folhas no nível Proposta (gancho dos testes)."""
        r = QMessageBox.question(self, "Pedido da IA", f"A IA ({cliente}) pede para atualizar {len(titulos)} folha(s) "
                                 "pelo modelo de agora:\n\n" + "\n".join(titulos[:15])
                                 + (f"\n… e mais {len(titulos) - 15}" if len(titulos) > 15 else "")
                                 + "\n\nAtualizar?",
                                 QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                 QMessageBox.StandardButton.Yes)
        return r == QMessageBox.StandardButton.Yes

    def refazer_plantas_das_folhas(self, edificio, folha_ids, excluir=frozenset(), entrada=None) -> int:
        """27/11/2026: antes de emitir, a planta de fôrmas e o corte esquemático das folhas escolhidas são refeitos
        pelo modelo atual (o desenho guardado pode ser de antes da última alteração); só o que mudou entra no
        desfazer. Devolve quantos foram trocados. E3 (11/12/2026): as trocas vão juntas numa ação só (uma validação,
        um redesenho das folhas abertas; antes, uma ação por desenho: 2 × 20 s na planta de fôrmas da OBRA-7).
        `excluir` (EM.16): os documentos que os processos da emissão refazem (`emitir(desenho_no_processo=)`).
        `entrada` (EM.19): a marca do modelo (`_entrada_do_modelo`); o desenho já refeito dele fica, e o refeito igual
        ao guardado ganha só a marca."""
        from estructo.desenho import planta_folha as plf
        from estructo.modelo import comandos as cm
        from estructo.modelo.documentos_sob_demanda import campo_do_item, id_do_item, itens_crus, por_id
        # EM.25: monta só os desenhos que se refazem (montar os 517 documentos da OBRA-7 custava 2 s da emissão)
        docs = por_id(edificio.documentos)
        refaz = {id_do_item(d) for d in itens_crus(edificio.documentos)
                 if campo_do_item(d, "tipo") in (plf.TIPO_PLANTA, plf.TIPO_CORTE, plf.TIPO_NOTAS,
                                                *plf.TIPOS_DO_EDIFICIO)}
        difs = []
        self._folhas_nao_refeitas = {}          # SF.3: {id da folha: [o que não deu para refazer]}
        folhas = {f.id: f for f in edificio.folhas}

        def falhou(folha_id, doc, erro):           # o desenho guardado fica, e a folha segue desatualizada
            self._folhas_nao_refeitas.setdefault(folha_id, []).append(f"{doc.nome}: {erro}")
            self.statusBar().showMessage(f"{doc.nome}: não foi possível refazer ({erro})", 6000)

        def trocar(doc, dxf, chave):
            contada = []
            if not plf.mesmo_desenho(doc, dxf, contada=contada):
                difs.append(plf.trocar_dxf(edificio, doc.id, dxf, entrada=chave, assinatura=contada[0] if contada else None))
            elif chave is not None:
                difs.append(plf.marcar_entrada(edificio, doc.id, chave))
        from estructo.desenho import folha as fl
        with fl.memoria():      # EM.31: só leitura; os sólidos da tabela de consumo uma vez para todas as plantas
            for v in [x for x in edificio.vistas_folha if x.folha_id in set(folha_ids or ())]:
                if v.documento_id in excluir or v.documento_id not in refaz:
                    continue
                doc = docs.get(v.documento_id)
                folha = folhas.get(v.folha_id)
                chave = plf.chave_de_entrada(entrada, doc, v, folha) if doc is not None else None
                if plf.refeito_com_a_marca(doc, chave):
                    continue
                if doc is not None and doc.tipo == plf.TIPO_NOTAS:
                    # 07/12/2026: as notas do template do escritório com os campos do projeto de agora (fck, cobrimentos)
                    from estructo.desenho import template_escritorio as te
                    dxf = te.notas(edificio, v.escala)
                    if dxf is not None:
                        trocar(doc, dxf, chave)
                    continue
                if doc is not None and doc.tipo in plf.TIPOS_DO_EDIFICIO:
                    # SF.3 (23/12/2026): os cortes do edifício e a locação geral também seguem o modelo (só a planta e o
                    # corte esquemático eram refeitos, e a folha «Cortes» saía com o desenho do «Gerar detalhamento»)
                    from estructo_ui.principal import desenhos_da_folha as ddf
                    try:
                        dxf = ddf.refeito(self.projeto, edificio, folha, v, doc)
                    except (ValueError, KeyError) as erro:
                        falhou(v.folha_id, doc, erro)
                        continue
                    if dxf is not None:
                        trocar(doc, dxf, chave)
                    continue
                if doc is None or not (plf.e_planta(doc) or plf.e_corte(doc)) or not doc.pavimento_id:
                    continue
                try:
                    dxf = (self.planta_para_folha(edificio, doc.pavimento_id, v.escala,
                                                  getattr(folha, "locacao", ""))[0] if plf.e_planta(doc)
                           else self.corte_para_folha(edificio, doc.pavimento_id, v.escala, plf.fator_largura(doc)))
                except (ValueError, KeyError) as erro:
                    falhou(v.folha_id, doc, erro)
                    continue
                # EM.15 (14/12/2026): a planta igual à guardada é conferida sem separar a tabela; separa só quem troca
                trocar(doc, dxf, chave)
        # SF.5: a tabela geral de cargas, pelas reações do último global (com as opções guardadas no edifício)
        from estructo.desenho import tabela_cargas_folha as tcf
        for doc, folha_id in tcf.tabelas_nas_folhas(edificio, set(folha_ids or ())):
            try:
                dif = tcf.refeita(self.projeto, edificio, doc)
            except Exception as erro:  # noqa: BLE001 (global pendente ou pórtico que não monta: a tabela fica)
                falhou(folha_id, doc, erro)
                continue
            if dif is not None:
                difs.append(dif)
        if not difs:
            return 0
        dif = difs[0] if len(difs) == 1 else cm.Diferenca(
            "Refazer plantas e cortes das folhas", edificio.id,
            criados=tuple(a for d in difs for a in d.criados),
            alterados=tuple(a for d in difs for a in d.alterados),
            apagados=tuple(a for d in difs for a in d.apagados))
        return len(difs) if self._executar_dominio(dif) else 0

    def _grelhas_do_global(self, edificio) -> dict | None:
        """GD.5 (14/12/2026): {id do pavimento: grelha resolvida} do último global desta sessão, para o «Otimizar
        textos das lajes» do «Gerar detalhamento» não resolver de novo as grelhas (OBRA-3: 56 → 22 s; a etapa
        Protensão já as usa, com a sua própria conferência das assinaturas, D-1990). Só se o modelo não mudou depois
        dele (todas as assinaturas iguais: uma planta mudada muda as cargas das de baixo); senão None, e cada
        pavimento resolve a sua, como antes. Cópia do dicionário: quem usa guarda nele a que resolver."""
        guardado = getattr(self, "resultado_global", None)
        if not guardado or guardado[0] != edificio.id:
            # GD.9: sem o global nesta sessão, as grelhas guardadas de um global com o modelo igual ao de agora
            from estructo.analitico import memoria_grelhas as mg
            return mg.do_modelo(edificio, self.projeto.criterios) or None
        grelhas = getattr(guardado[1], "vigas", None)
        antes = (getattr(self, "assinaturas_global", None) or {}).get(edificio.id)
        if not grelhas or antes is None:
            return None
        from estructo import processamento as prc
        if prc.assinaturas_da_analise(edificio, self.projeto.criterios) != antes:     # RR.12: sem os cabos
            return None
        return dict(grelhas)

    def _calcular_protensao(self, edificio, pavimentos, aviso=None):
        """O `ResultadoEtapa` da etapa Protensão (`desenho.etapas_detalhamento.protensao`), sem aplicar, com as grelhas
        do último global desta sessão. Não muda o modelo (GD.8: roda enquanto os processos refazem as lajes)."""
        from estructo.desenho import etapas_detalhamento as ed
        grelhas, assinaturas = self._grelhas_da_protensao(edificio)
        return ed.protensao(self.projeto, edificio, pavimentos, grelhas, aviso=aviso,
                            assinaturas_do_global=assinaturas)

    def _grelhas_da_protensao(self, edificio) -> tuple:
        """(grelhas, assinaturas do global) da etapa Protensão: as do último global desta sessão ou, sem ele, as do
        último global guardado em disco (GD.9)."""
        guardado = getattr(self, "resultado_global", None)
        grelhas = dict(getattr(guardado[1], "vigas", {}) or {}) if guardado and guardado[0] == edificio.id else None
        assinaturas = (getattr(self, "assinaturas_global", None) or {}).get(edificio.id)
        if grelhas is None:
            # GD.9: sem o global nesta sessão, as grelhas do último global guardado deste edifício, como na sessão (a
            # RPU mudada depois dele é avisada pelas assinaturas dele, D-1990); OBRA-3 aberta de novo: 412 s → ~5 s
            from estructo.analitico import memoria_grelhas as mg
            salvas, assin = mg.do_ultimo_global(edificio)
            if salvas:
                grelhas, assinaturas = salvas, assin
        return grelhas, assinaturas

    def _etapa_protensao(self, edificio, pavimentos, calculada=None) -> bool:
        """GD.2 (Eng. Rodrigo, 11/12/2026): etapa Protensão do Gerar detalhamento: os cabos das lajes pelas RPUs e as
        vigas protendidas com os cabos (`desenho.etapas_detalhamento.protensao`), com as grelhas do último global
        desta sessão; um desfazer. Os avisos (D-1990: RPU depois do global) vão à barra de estado e à lista do
        Processamento. Falso se o comando foi recusado. `calculada` (GD.8): o resultado já calculado."""
        from estructo_ui.janelas.andamento_passos import andamento
        r = calculada
        if r is None:
            with andamento(self, "Gerar detalhamento", "Gerando os cabos de protensão…") as a:
                r = self._calcular_protensao(edificio, pavimentos, aviso=lambda t: a.avisar(texto=t))
        for t in r.avisos:
            lista = getattr(self, "lista_processamento", None)
            if lista is not None:
                lista.addItem(t)
        if r.avisos:
            self.statusBar().showMessage(r.avisos[0], 15000)
        return r.diferenca.vazia or self._executar_dominio(r.diferenca)

    def _etapa_pecas(self, edificio, etapa: str = "pecas_pre_moldadas", **opcoes):
        """PRE.4 e MET.22: os desenhos das peças (`etapa` de `etapas_detalhamento`) em dia com o modelo, num desfazer. Devolve o
        `ResultadoEtapa`; None se o comando foi recusado."""
        from estructo.desenho import etapas_detalhamento as ed
        r = getattr(ed, etapa)(self.projeto, edificio, **opcoes)
        for t in r.avisos:
            lista = getattr(self, "lista_processamento", None)
            if lista is not None:
                lista.addItem(t)
        return r if r.diferenca.vazia or self._executar_dominio(r.diferenca) else None

    def planta_para_folha(self, edificio, pavimento_id: str, escala: int | None = None, locacao: str = ""):
        """27/11/2026: a planta de fôrmas do pavimento como desenho da folha: o DXF (mm do modelo, as layers da
        emissão) e o N da escala 1:N. Sem `escala`, a da vista da planta; com ela, a planta é feita nessa escala
        (textos, cotas e símbolos com a mesma altura impressa, pedido de 27/11/2026 12h50). `locacao` "estacas"
        (10/12/2026, OBRA-7 002): a planta de locação das estacas (estilo próprio, número e cotas das estacas)."""
        from estructo_ui.principal import desenhos_da_folha as ddf
        tabela = pref.ler_tabelas_camadas(self.configuracoes).get("formas")
        return ddf.planta(self.projeto, edificio, pavimento_id, escala, locacao, tabela)   # EM.16: a conta no módulo

    def corte_para_folha(self, edificio, pavimento_id: str | None, escala: int | None = None, fator: float = 1.0):
        """27/11/2026: o corte esquemático do edifício (o dos Dados do edifício) com o pavimento da folha destacado,
        em mm do modelo. U.15e: sem pavimento (None), o do memorial, sem destaque. Com `escala` (04/12/2026), os
        textos saem com o texto impresso dos critérios de pranchas nessa escala."""
        from estructo_ui.principal import desenhos_da_folha as ddf
        return ddf.corte(self.projeto, edificio, pavimento_id, escala, fator)            # EM.16: a conta no módulo

    def editar_nomenclatura_folhas(self) -> None:
        """Documentação › Folhas › Nomenclatura das folhas (pedido de 25/11/2026): nome padrão e formatos preferidos
        por conteúdo, nos critérios de pranchas."""
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        from estructo_ui.janelas.criterios_pranchas import SubstituirCriteriosPranchas
        from estructo_ui.janelas.nomenclatura_folhas import JanelaNomenclaturaFolhas
        self.janela_nomenclatura = janela = JanelaNomenclaturaFolhas(self.projeto, self)
        if janela.exec() and janela.alterado():
            self._configurar(SubstituirCriteriosPranchas(self.projeto, janela.criterios()))
        self.janela_nomenclatura = None

    def editar_estilo_perspectivas(self) -> None:
        """Documentação › Folhas › Estilo das perspectivas (G.10, pedido de 26/11/2026 23h22 Cuiabá): cores e
        realismo das perspectivas da folha «Perspectivas», nos critérios de pranchas."""
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        from estructo_ui.janelas.criterios_pranchas import SubstituirCriteriosPranchas
        from estructo_ui.janelas.estilo_perspectiva import JanelaEstiloPerspectiva
        self.janela_estilo_perspectiva = janela = JanelaEstiloPerspectiva(
            self.projeto, self, self._edificio_selecionado())
        if janela.exec() and janela.alterado():
            self._configurar(SubstituirCriteriosPranchas(self.projeto, janela.criterios()))
            if hasattr(self, "redesenhar_folhas"):          # as folhas abertas refazem as imagens
                self.redesenhar_folhas()
        self.janela_estilo_perspectiva = None

    def abrir_memorial(self) -> None:
        e = self._edificio_selecionado() if self.projeto else None
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto com um edifício", 4000)
            return
        self.abrir_editor(alvo_do_item(("pasta_edificio", e.id, "memorial"), self._rotulos))

    def editar_padroes_titulo(self, tipo: str | None = None) -> None:
        if self.projeto is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        from estructo_ui.janelas.titulos import JanelaPadroesTitulo, SubstituirPadroesTitulo
        janela = JanelaPadroesTitulo(self.projeto, tipo if isinstance(tipo, str) else None, self)
        if janela.exec():
            self._configurar(SubstituirPadroesTitulo(self.projeto, janela.padroes()))

    def inserir_pilar(self, ajustar=None, selecionar: bool = True):
        """Cria um pilar pelos dados (ou pelo clique na planta, J.2) e o seleciona."""
        e = self._edificio_de_trabalho()
        if e is None:
            self.statusBar().showMessage("Crie ou abra um projeto com um edifício", 4000)
            return None
        self._garantir_modelador(e)
        pilar = jel.novo_pilar(e, self.projeto.padroes_titulo)
        if ajustar is not None:
            ajustar(pilar)                 # opções da barra, antes de entrar no desfazer
        if not self._executar_dominio(criar(e, pilar)):
            return None
        if selecionar:
            self._selecionar_dado(("pilar", e.id, pilar.id))
        return pilar

    def inserir_viga(self, ajustar=None, selecionar: bool = True):
        e = self._edificio_de_trabalho()
        pav = next((p for p in e.pavimentos if p.id == self.pavimento_atual), None) if e else None
        if pav is None:
            self.statusBar().showMessage("Escolha o pavimento de trabalho na barra superior", 4000)
            return None
        self._garantir_modelador(e)
        viga = jel.nova_viga(pav, self.projeto.padroes_titulo, e)
        if ajustar is not None:
            ajustar(viga)
        if len(viga.pontos) > 1:                       # 22/11/2026 21h25: lançada pela face, o eixo fica no CG
            from estructo.modelo.comandos_modelador import levar_eixo_ao_cg
            levar_eixo_ao_cg(viga)
        if not self._executar_dominio(criar(e, viga, pav.id)):
            return None
        if selecionar:
            self._selecionar_dado(("viga", e.id, pav.id, viga.id))
        return viga
