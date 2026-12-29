"""Detalhes típicos (J.20).

Métodos da `JanelaPrincipal` (item 10 da revisão de otimização, 24/11/2026), copiados sem mudança de
`janela_principal.py`; a janela herda deste mixin, e `self` é sempre a `JanelaPrincipal`.
"""
from __future__ import annotations

import math
import shiboken6
from PySide6.QtCore import QModelIndex
from PySide6.QtCore import Qt
from PySide6.QtCore import QTimer
from PySide6.QtGui import QStandardItem
from PySide6.QtWidgets import QInputDialog
from estructo.modelo import elementos as el
from estructo.modelo.comandos import ComandoRecusado
from estructo.planta import marca_nivel_do_id as pl_marca_nivel_do_id
from estructo_ui import volumetria as vol_ui
from estructo_ui.desfazer import AlterarValor
from estructo_ui.desfazer import Avisar
from estructo_ui.desfazer import TrocarEstado
from estructo_ui.janelas import elementos as jel
from estructo_ui.navegador import alvo_do_item
from estructo_ui.principal.comum import FORMAS_DESENHO, ANOTACOES_DESENHO, CargaInternaPlanta, AVISO_LAJE_PRESA
from estructo_ui.tema.qt import icone
from pathlib import Path


class DetalhesTipicosMixin:
    # --- J.20 detalhes típicos (pedido de 11/11/2026 20h22) ------------------------------------------------------
    _detalhe_a_inserir = None

    def caminho_detalhes_tipicos(self) -> Path:
        """A biblioteca do escritório fica na pasta das bibliotecas (Configurações); sem pasta, na de recuperação do
        usuário, que sempre existe."""
        from estructo.desenho import detalhes_tipicos as dt
        pasta = self.preferencias.pasta_bibliotecas or self.preferencias.pasta_recuperacao_efetiva()
        caminho = Path(pasta) / ("detalhes-tipicos" + dt.EXTENSAO)
        padrao = dt.caminho_da_padrao()
        if not caminho.exists() and padrao is not None:   # DT.1: sem biblioteca do usuário, a padrão do escritório
            import shutil
            try:
                caminho.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(padrao, caminho)
            except OSError:
                pass                                      # pasta sem escrita: a janela abre a biblioteca vazia
        dt.definir_biblioteca_do_escritorio(caminho)      # P.6h3b: os detalhes típicos paramétricos do detalhamento
        return caminho

    # JA.22 (20/12/2026): biblioteca a partir da qual a leitura em segundo plano na partida compensa (a pequena abre
    # na hora) e espera depois da partida, para não disputar o disco e o processador com a abertura da janela
    BIBLIOTECA_EM_SEGUNDO_PLANO_BYTES = 2_000_000
    BIBLIOTECA_EM_SEGUNDO_PLANO_ATRASO_MS = 4000

    def preparar_biblioteca_em_segundo_plano(self, atraso_ms: int | None = None) -> None:
        """JA.22: a biblioteca de detalhes típicos do usuário lida num processo de trabalho depois da partida
        (`dt.copia_preparada`), para a 1ª abertura de Blocos de detalhes não esperar a leitura (notebook: 3,2 a 7,9 s
        com 22 MB). Chamada pelo `app.py`; a janela confere a chave com os bytes do arquivo ao abrir."""
        atraso = self.BIBLIOTECA_EM_SEGUNDO_PLANO_ATRASO_MS if atraso_ms is None else atraso_ms
        QTimer.singleShot(atraso, self, self._ler_biblioteca_em_segundo_plano)

    def _ler_biblioteca_em_segundo_plano(self):
        from concurrent.futures import ProcessPoolExecutor
        from estructo import processos_trabalho as pt
        from estructo.desenho import detalhes_tipicos as dt
        try:
            caminho = self.caminho_detalhes_tipicos()
            if caminho.stat().st_size < self.BIBLIOTECA_EM_SEGUNDO_PLANO_BYTES:
                return None
            import multiprocessing
            # «spawn» também fora do Windows: o fork de um processo com as linhas do Qt pode travar o filho
            executor = ProcessPoolExecutor(1, mp_context=multiprocessing.get_context("spawn"),
                                           initializer=pt.preparar_processo_de_trabalho)
            futuro = executor.submit(dt.copia_preparada, str(caminho))
        except (OSError, RuntimeError):     # sem arquivo, sem processo: a janela lê ao abrir, como antes
            return None

        def pronto(f):                      # na linha do executor: só guarda o par (troca de uma referência)
            try:
                dt.guardar_copia(f.result())
            except Exception:               # noqa: BLE001 (biblioteca inválida: a janela mostra o erro ao abrir)
                pass
            executor.shutdown(wait=False)
        futuro.add_done_callback(pronto)
        return futuro

    def perguntar_detalhe_tipico(self, planta=None):
        """Abre a janela da biblioteca (gancho dos testes); devolve o detalhe escolhido para inserir, ou None."""
        from estructo_ui.janelas.detalhes_tipicos import JanelaDetalhesTipicos
        janela = JanelaDetalhesTipicos(self.caminho_detalhes_tipicos(),
                                       (lambda n, c, k, p=planta: self.detalhe_da_selecao(p, n, c, k))
                                       if planta is not None else None,
                                       pode_inserir=planta is not None and planta.modo_plotagem, parent=self,
                                       redefinir=self.redefinir_detalhes_inseridos)
        janela.exec()
        return janela.escolhido

    def perguntar_redefinicao(self, detalhe, inseridos) -> list[str] | None:
        """Gancho dos testes (P.2c): os IDs que o usuário marcou, ou None se deixou como estão."""
        from estructo_ui.janelas.redefinir_detalhes import JanelaRedefinirDetalhes
        janela = JanelaRedefinirDetalhes(detalhe, inseridos, self)
        return janela.escolhidos() if janela.exec() else None

    def redefinir_detalhes_inseridos(self, detalhe) -> str | None:
        """P.2c: depois de salvar um detalhe no editor, oferece levar o conteúdo novo aos já inseridos no projeto
        (opcional, com a lista do que muda). Cada edifício é um comando de domínio com desfazer."""
        from estructo.modelo import comandos as cm
        if self.projeto is None:
            return None
        por_edificio = [(e, cm.detalhes_inseridos(e, detalhe.id)) for e in self.projeto.edificios]
        por_edificio = [(e, ins) for e, ins in por_edificio if ins]
        if not any(cm.diferenca_do_inserido(d, detalhe) for _e, ins in por_edificio for _p, d in ins):
            return None
        nomes = {p.id: f"{e.nome} › {p.nome}" for e, _ins in por_edificio for p in e.pavimentos}
        lista = [(nomes.get(pav, pav), d) for _e, ins in por_edificio for pav, d in ins]
        ids = self.perguntar_redefinicao(detalhe, lista)
        if not ids:
            return "Os inseridos ficaram como estavam"
        feitos = 0
        for e, ins in por_edificio:
            meus = [d.id for _p, d in ins if d.id in ids]
            if not meus:
                continue
            try:
                dif = cm.redefinir_detalhes(e, detalhe, meus)
            except cm.ComandoRecusado:
                continue
            if self._executar_dominio(dif):
                feitos += len(dif.alterados)
        return f"{feitos} inserido(s) redefinido(s)"

    def _fundacao_selecionada(self, lista: str):
        """P.6i3c: (edifício, pavimento, elemento) da única sapata ou viga alavanca (`lista`) selecionada na planta."""
        ids = set(self._ids_do_modelo())
        e = self._edificio_de_trabalho()
        achados = [(pav, x) for pav in (e.pavimentos if e else []) for x in getattr(pav, lista, []) if x.id in ids]
        return (e, *achados[0]) if len(achados) == 1 else (e, None, None)

    def abrir_sapata(self) -> bool:
        """Armaduras › Sapata (P.6a3b): a aplicação de sapata no editor gráfico, numa janela própria. P.6i3c: com uma
        sapata lançada selecionada na planta, a forma e os pilares vêm dela (`aplicacoes.do_modelo.dados_da_sapata`);
        o arranjo é o de partida da janela, salvo a malha inferior do último cálculo da mesma sapata (P.6i3d5c)."""
        from estructo.aplicacoes import do_modelo as dm
        from estructo.aplicacoes import sapata_desenho as sd
        from estructo_ui.janelas.sapata import JanelaSapata, dados_iniciais
        doc = None
        e, pav, sapata = self._fundacao_selecionada("sapatas")
        gravado = self._detalhe_gravado(e, "sapata", sapata) if sapata is not None else None
        if gravado is not None:                          # 23/11/2026: o detalhe gravado abre no editor comum
            self.abrir_detalhe(gravado)
            return True
        armadura = self.armadura_calculada_da_sapata(sapata) if sapata is not None else None
        if sapata is not None:
            try:
                doc = sd.novo(dm.dados_da_sapata(e, pav.id, sapata, dados_iniciais(), armadura=armadura))
            except (ValueError, KeyError, IndexError, ZeroDivisionError) as erro:
                self.statusBar().showMessage(f"{sapata.nome}: {erro}", 6000)
                return False
        janela = JanelaSapata(doc, parent=self,
                              gravar_no_projeto=self.gravar_detalhe_no_projeto if self.projeto else None)
        janela.show()
        self._janela_sapata = janela
        if sapata is not None and armadura:              # P.6i3d5c: malha inferior do último cálculo
            r = self._calculos_sapata[sapata.id][1]
            if r.motor is not None:                      # Q.9g4: associada pelo motor do SapataCalc
                ruim = r.flexao_atende is False or bool(armadura.get("falhas"))
                janela.setWindowTitle(f"Sapata {sapata.nome} (do modelo) — armaduras do SapataCalc"
                                      f"{', flexão não atende' if ruim else ''}")
            else:
                ruim = r.flexao_atende is False or any(not a.ok for a in armadura.values())
                janela.setWindowTitle(f"Sapata {sapata.nome} (do modelo) — malha inferior "
                                      f"{'do cálculo, flexão não atende' if ruim else 'dimensionada'}")
            origem = ("armaduras do SapataCalc" if r.motor is not None else "malha inferior do cálculo")
            avisos = "; ".join(armadura.get("avisos") or []) if r.motor is not None else ""
            self.statusBar().showMessage(f"{sapata.nome}: forma e pilares do modelo; {origem} "
                                         f"(Fundações › Calcular sapata){'. ' + avisos if avisos else ''}", 9000)
        elif sapata is not None:                         # revisão P.6i3c: o aviso fica no título, não só na barra
            janela.setWindowTitle(f"Sapata {sapata.nome} (do modelo) — armadura de partida, não dimensionada")
            self.statusBar().showMessage(f"{sapata.nome}: forma e pilares do modelo; armadura de partida até o "
                                         "cálculo (Fundações › Calcular sapata)", 6000)
        return True

    def abrir_muro(self) -> bool:
        """P.6c5a: Armaduras › Muro com um muro selecionado na planta: o detalhamento do muro no editor, com o arranjo
        do cálculo (D-270). Sem cálculo válido guardado, calcula agora (o mesmo do Calcular muro); cálculo com erro não
        abre. Com detalhe do muro já gravado no projeto, abre esse (uma cópia: gravar no projeto é o comando de domínio)
        e a janela mostra se ele ficou desatualizado (P.6c5b)."""
        import copy

        from estructo.aplicacoes import do_modelo as dmo
        from estructo.aplicacoes import muro_desenho as md
        from estructo.fundacoes.muros.central import calcular_muro
        from estructo_ui.janelas.muro import JanelaMuro
        e, pav, muro = self._fundacao_selecionada("muros")
        if muro is None:
            self.statusBar().showMessage("Selecione um muro de arrimo na planta para detalhar", 5000)
            return False
        dados = self.dados_do_detalhamento_do_muro(muro, pav)
        if dados is None:
            r = calcular_muro(self.projeto, e, muro)
            self._guardar_calculo_muro(muro, r)
            try:
                dados = dmo.dados_do_muro(muro, r, e, pav.id)
            except ValueError as erro:
                self.statusBar().showMessage(f"{muro.nome}: {r.erro or erro}", 8000)
                return False
        from estructo.fundacoes.muros.central import situacao_do_muro
        situacao = situacao_do_muro(muro, self._calculos_muro[muro.id][1])
        gravados = md.documentos_do_muro(e, muro.id)       # um detalhe por muro: o trecho se troca na janela
        if gravados:                                       # 23/11/2026: o detalhe gravado abre no editor comum
            self.abrir_detalhe(gravados[0].id)
            return True
        try:
            doc = copy.deepcopy(gravados[0]) if gravados else md.novo(dados)
        except ValueError as erro:
            self.statusBar().showMessage(f"{muro.nome}: {erro}", 8000)
            return False
        janela = JanelaMuro(doc, dados, parent=self,
                            gravar_no_projeto=self.gravar_detalhe_no_projeto if self.projeto else None,
                            situacao=situacao)
        janela.show()
        self._janela_muro = janela
        return True

    def abrir_escada(self) -> bool:
        """P.6g3: Armaduras › Escada com uma escada selecionada na planta: o detalhamento do lance no editor, com a
        armação de partida por arranjo (D-266/D-352) e o arranjo editável. Com detalhe da escada já gravado no projeto,
        abre esse (uma cópia: gravar no projeto é o comando de domínio) e a janela mostra se ele ficou desatualizado em
        relação à escada de hoje (reconciliação, como o muro)."""
        import copy

        from estructo.aplicacoes import escada_aplicacao as ea
        from estructo_ui.janelas.escada import JanelaEscada
        e, pav, escada = self._fundacao_selecionada("escadas")
        if escada is None:
            self.statusBar().showMessage("Selecione uma escada na planta para detalhar", 5000)
            return False
        if escada.tipo in el.TIPOS_ESCADA_GIRO:         # K.9d4: cálculo em cascas e detalhe na janela delas
            return self._abrir_escada_que_gira(e, pav, escada)
        if self._abrir_escada_com_patamar(e, escada):
            return True
        gravados = ea.documentos_da_escada(e, escada.id)
        try:
            doc = copy.deepcopy(gravados[0]) if gravados else ea.novo(ea.dados_da_escada(e, pav, escada))
            atuais = ea.dados_da_escada(e, pav, escada, ea.dados(doc).parametros)
        except ValueError as erro:
            self.statusBar().showMessage(f"{escada.nome}: {erro}", 8000)
            return False
        janela = JanelaEscada(doc, atuais, parent=self,
                              gravar_no_projeto=self.gravar_detalhe_no_projeto if self.projeto else None)
        janela.show()
        self._janela_escada = janela
        return True

    def _abrir_escada_com_patamar(self, e, escada) -> bool:
        """VI.10e8: o lance que sustenta um patamar solto não tem detalhe só dele: abre o do conjunto; sem ele, diz onde sai. False para
        os outros lances."""
        from estructo.aplicacoes import escada_aplicacao as ea
        from estructo.aplicacoes import escada_com_patamar as ecp
        conjunto = ecp.da_escada(e, escada.id)
        if conjunto is None:
            return False
        doc = next((d for d in e.documentos if escada.id in (((d.aplicacao or {}).get("conjunto") or {}).get("lances") or ())), None)
        if doc is None and ea.documentos_da_escada(e, escada.id):       # o cálculo em conjunto não fechou: cada lance com o seu
            return False
        if doc is None:
            self.statusBar().showMessage(f"{escada.nome} sustenta o patamar {conjunto.laje.nome}: os lances e o patamar saem num detalhe só, "
                                         "no «Gerar detalhamento»", 8000)
        else:
            self.abrir_detalhe(doc.id)
        return True

    def _abrir_escada_que_gira(self, e, pav, escada) -> bool:
        """K.9d4: a escada em L, em U ou helicoidal do modelo na janela das escadas especiais, com os dados dela."""
        from estructo.cargas.somatorios import escada_na_area_inclinada
        from estructo.aplicacoes import escada_especial_modelo as em
        inclinada = escada_na_area_inclinada(self.projeto, e)
        try:
            dados, parametros, _avisos = em.dados(e, pav, escada, inclinada)
            pe, topo, _avisos = em.apoios(e, pav, escada)
            armar = parametros, pe, topo, escada.giro
        except (TypeError, ValueError, ZeroDivisionError) as erro:
            self.statusBar().showMessage(f"{escada.nome}: {erro}", 8000)
            return False
        self.abrir_escadas_especiais(dados, escada.nome, inclinada, armar)
        return True

    def abrir_alavanca(self) -> bool:
        """Armaduras › Viga alavanca (P.6a4d2c): a sapata de divisa com viga alavanca no editor, numa janela própria.
        P.6i3c: com uma viga alavanca lançada selecionada, a geometria vem do modelo
        (`aplicacoes.do_modelo.dados_da_viga_alavanca`), com a sapata do equilíbrio quando ele é uma sapata."""
        from estructo.aplicacoes import alavanca_desenho as ad
        from estructo.aplicacoes import do_modelo as dm
        from estructo_ui.janelas.alavanca import JanelaAlavanca, dados_iniciais, sapata2_inicial
        doc = None
        e, pav, va = self._fundacao_selecionada("vigas_alavanca")
        gravado = self._detalhe_gravado(e, "alavanca", va) if va is not None else None
        if gravado is not None:                          # 23/11/2026: o detalhe gravado abre no editor comum
            self.abrir_detalhe(gravado)
            return True
        if va is not None:
            d0 = dados_iniciais()
            try:
                doc = ad.novo(*dm.dados_da_viga_alavanca(e, pav, va, d0, sapata2_inicial(d0)))
            except (ValueError, KeyError, IndexError, ZeroDivisionError) as erro:
                self.statusBar().showMessage(f"{va.nome}: {erro}", 6000)
                return False
        janela = JanelaAlavanca(doc, parent=self,
                                gravar_no_projeto=self.gravar_detalhe_no_projeto if self.projeto else None)
        janela.show()
        self._janela_alavanca = janela
        if va is not None:
            janela.setWindowTitle(f"Viga alavanca {va.nome} (do modelo) — armadura de partida, não dimensionada")
            self.statusBar().showMessage(f"{va.nome}: geometria do modelo; armadura de partida até o dimensionamento",
                                         6000)
        return True

    def abrir_detalhes_tipicos(self) -> bool:
        """Desenho › Detalhes típicos: só com a planta no modo fôrmas, como a hachura (o detalhe é da plotagem). A
        biblioteca abre; o detalhe escolhido fica no cursor até o clique do ponto de inserção."""
        planta = self._planta_de_trabalho()
        if planta is None:
            self.statusBar().showMessage("Abra o modelador na planta para inserir detalhes típicos", 4000)
            return False
        if not planta.modo_plotagem:
            self.statusBar().showMessage("Detalhes típicos: só no modo fôrmas (Ctrl+P)", 5000)
            return False
        detalhe = self.perguntar_detalhe_tipico(planta)
        if detalhe is None:
            return False
        self._detalhe_a_inserir = detalhe
        planta.iniciar_anotacao("detalhes_tipicos")
        self._ultimo_comando = "desenho.detalhes_tipicos"
        self.statusBar().showMessage(f"{detalhe.nome}: {ANOTACOES_DESENHO['detalhes_tipicos'][1]}", 6000)
        return True

    def gerenciar_detalhes_tipicos(self) -> bool:
        """Ferramentas › Blocos de detalhes: a mesma biblioteca, para cadastrar e organizar fora da planta."""
        planta = self._planta_de_trabalho()
        if planta is not None and planta.modo_plotagem:
            return self.abrir_detalhes_tipicos()
        self.perguntar_detalhe_tipico(planta)
        return True

    def detalhe_da_selecao(self, planta, nome: str, categoria: str, escala: int):
        """O detalhe com o que está na planta: as anotações selecionadas (textos, cotas, hachuras, notas…) e as linhas
        e formas de construção à vista. Base: o canto de baixo à esquerda de tudo. Devolve o detalhe ou a mensagem."""
        from estructo.desenho import detalhes_tipicos as dt
        pav = planta._pavimento_ativo_obj() if planta is not None else None
        if pav is None:
            return "Abra a planta do pavimento"
        anots = [d for d in pav.desenhos if d.id in planta.selecao and d.tipo != "Detalhe"]
        prims = [dt.Primitiva("Linha", [tuple(a), tuple(b)])
                 for a, b in list(planta.linhas_temporarias) + list(planta.curvas_temporarias)
                 if math.dist(a, b) > 1e-9]
        if not anots and not prims:
            return ("Nada para o detalhe: desenhe com Linha, Polilinha, Círculo… e selecione os textos, cotas e "
                    "hachuras antes")
        pontos = [q for p in prims for q in p.pontos] + [q for a in anots for q in a.pontos]
        base = (min(x for x, _ in pontos), min(y for _, y in pontos))
        try:
            return dt.de_selecao(nome, categoria, int(round(planta.escala_vista)), base, prims, anots, escala)
        except ValueError as erro:
            return str(erro)

    def _inserir_detalhe(self, planta, ponto) -> bool:
        from estructo.desenho import detalhes_tipicos as dt
        from estructo.modelo import comandos as cm
        e, pav_id = planta.edificio, planta.pavimento_ativo
        pav = next((p for p in e.pavimentos if p.id == pav_id), None) if e is not None else None
        if pav is None or self._detalhe_a_inserir is None:
            return False
        desenho = dt.desenho_de_insercao(self._detalhe_a_inserir, ponto)
        usados = {d.nome for d in pav.desenhos}
        n = 1
        while f"DT{n}" in usados:
            n += 1
        desenho.nome = f"DT{n}"
        return self._executar_dominio(cm.criar(e, desenho, pav_id))

    def perguntar_lados(self, atual: int) -> int | None:
        """Número de lados do polígono (gancho para os testes)."""
        n, ok = QInputDialog.getInt(self, "Polígono", "Número de lados:", atual, 3, 64)
        return n if ok else None

    def iniciar_forma(self, forma: str) -> bool:
        """J.3g: Polilinha, Retângulo, Polígono, Círculo, Arco ou Elipse na planta; temporários como a Linha
        (decisão de 09/11/2026 22h39): dão snap e somem no zoom ou no fim do próximo comando."""
        planta = self._planta_de_trabalho()
        if planta is None:
            self.statusBar().showMessage("Abra o modelador na planta para desenhar", 4000)
            return False
        if forma == "poligono":
            lados = self.perguntar_lados(planta.lados_poligono)
            if lados is None:
                return False
            planta.lados_poligono = lados
        planta.iniciar_forma(forma)
        self._ultimo_comando = f"desenho.{forma}"
        nome, dica = FORMAS_DESENHO[forma]
        self.statusBar().showMessage(f"{nome}: {dica}", 6000)
        return True

    def _ids_do_modelo(self) -> list[str]:
        """A seleção sem os cortes da planta (J.1h): o que Mover, Copiar e as propriedades levam."""
        return [i for i in self._selecao_3d if i and self._corte_e_dono(i)[0] is None
                and pl_marca_nivel_do_id(i) is None]           # marcas de nível: só Delete e grip (revisão m4)

    def _mover(self, planta, a, b) -> bool:
        from estructo.modelo import comandos as cm
        e = planta.edificio
        ids = self._ids_do_modelo()
        if e is None or not ids:
            return False
        ponta = None
        if len(ids) == 1:                       # D-576: o pilar inclinado escolhido leva só a ponta desta planta
            from estructo.modelo import pilar_inclinado
            try:
                tipo, _pav, _k, obj = cm.localizar(e, ids[0])
            except cm.ComandoRecusado:
                tipo = obj = None
            if tipo == "Pilar":
                ponta = pilar_inclinado.ponta_na_planta(e, obj, planta.pavimento_ativo)
        try:
            dif = (cm.mover_ponta_pilar(e, ids[0], ponta, b[0] - a[0], b[1] - a[1]) if ponta
                   else cm.mover(e, ids, b[0] - a[0], b[1] - a[1]))
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        presas = cm.lajes_presas(e, ids)
        ok = self._executar_dominio(dif)
        if ok and presas:
            self.statusBar().showMessage(AVISO_LAJE_PRESA, 6000)
        return ok

    def _mover_vertice(self, planta, ident: str, indice: int, ponto) -> bool:
        """Grip no vértice (09/11/2026): pilar vira poligonal, viga arrasta a extremidade; Ctrl+Z desfaz."""
        from estructo.modelo import comandos as cm
        from estructo.modelo import edicao_especial as ee
        if planta.edificio is None:
            return False
        try:
            tipo, _pav, _i, obj = cm.localizar(planta.edificio, ident)
            if tipo == "Viga" and indice in (0, len(obj.pontos) - 1):        # IU.TM3: esticar na mesma reta não tira furos e cargas do lugar
                dif = ee.mover_ponta(planta.edificio, ident, 0 if indice == 0 else 1, ponto)
            else:
                dif = cm.mover_vertice(planta.edificio, ident, indice, ponto, planta.pavimento_ativo,
                                       referencia=getattr(planta, "referencia_grip", None))
        except ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            planta.redesenhar()
            return False
        ok = self._executar_dominio(dif)
        if ok:
            self._selecionar_depois_do_comando(frozenset({ident}))
        return ok

    def _mudar_comprimento(self, planta, ident: str, comprimento: float, do_inicio: bool) -> bool:
        """IU.TM3: o comprimento digitado na cota da viga escolhida (Ctrl+Z desfaz)."""
        from estructo.modelo import edicao_especial as ee
        if planta.edificio is None:
            return False
        try:
            dif = ee.definir_comprimento(planta.edificio, ident, comprimento, do_inicio)
        except ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            planta.redesenhar()
            return False
        ok = self._executar_dominio(dif)
        if ok:
            self._selecionar_depois_do_comando(frozenset({ident}))
        return ok

    def _multiplicar_texto(self, planta, ident: str, fator: float) -> bool:
        """J.15m: número digitado no grip de escala do texto multiplica a altura (Ctrl+Z desfaz)."""
        from estructo.modelo import comandos as cm
        if planta.edificio is None:
            return False
        try:
            dif = cm.multiplicar_texto(planta.edificio, ident, fator)
        except ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            planta.redesenhar()
            return False
        ok = self._executar_dominio(dif)
        if ok:
            self._selecionar_depois_do_comando(frozenset({ident}))
        return ok

    def copiar_selecao(self) -> bool:
        """Ctrl+Shift+C: pede o ponto base da cópia (clique ou x;y digitado), PLA-41."""
        planta = self.aceitar_elemento_sob_o_cursor()
        if planta is None or not planta.iniciar_copia():
            self.statusBar().showMessage("Selecione na planta o que copiar", 4000)
            return False
        self.statusBar().showMessage("Copiar: clique ou digite (x;y) o ponto base", 6000)
        return True

    def _copia_base(self, planta, ponto) -> None:
        ids = tuple(self._ids_do_modelo())
        if planta.edificio is None or not ids:
            return
        self._area_copia = (planta.edificio.id, ids, (float(ponto[0]), float(ponto[1])), planta._contornos_da_selecao())
        self.statusBar().showMessage(f"{len(ids)} elemento(s) copiado(s); Ctrl+V cola", 5000)

    def colar(self) -> bool:
        """Ctrl+V: a cópia acompanha o cursor; o clique ou x;y digitado define onde fica o ponto base."""
        planta = self._planta_de_trabalho()
        if self._area_copia is None or planta is None:
            self.statusBar().showMessage("Nada copiado: selecione e Ctrl+Shift+C", 4000)
            return False
        planta.iniciar_colar(self._area_copia[2], self._area_copia[3])
        self.statusBar().showMessage("Colar: clique a posição do ponto base ou digite x;y (deslocamento) ou #x;y", 6000)
        return True

    def _colar(self, planta, ponto) -> bool:
        """Cópias transladadas de (ponto − base), nos mesmos pavimentos dos originais, com os próximos títulos livres
        (hipótese D-37); seleciona as cópias. Ação do modelo (Ctrl+Z desfaz)."""
        from estructo.modelo import comandos as cm
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        e = planta.edificio
        if e is None or self._area_copia is None:
            return False
        if self._area_copia[0] != e.id:
            self.statusBar().showMessage("A cópia é de outro edifício: copie neste edifício (Ctrl+Shift+C)", 5000)
            return False
        ids = []
        from estructo.modelo import enchimentos as en
        for ident in self._area_copia[1]:
            if en.cubeta_do_id(ident) is not None:          # P.14b: cubeta copiada dentro da laje dela
                ids.append(ident)
                continue
            try:
                cm.localizar(e, ident)
                ids.append(ident)
            except (KeyError, LookupError, ComandoRecusado):
                continue
        if not ids:
            self.statusBar().showMessage("Os elementos copiados não existem mais", 4000)
            return False
        padroes = self.projeto.padroes_titulo if self.projeto else []

        def nomear(obj, usados):
            tipo = type(obj).__name__
            if tipo in ("Pilar", "Viga", "Laje"):
                return proximo_titulo(padrao_do_tipo(padroes, tipo), usados)
            nome = obj.nome
            if tipo == "Eixo":                           # J.3i (revisor m2): 1 → 2, B → C
                from estructo.geometria.malha_eixos import proximo_nome
                while nome in usados:
                    nome = proximo_nome(nome)
                return nome
            while nome in usados:
                nome += "'"
            return nome
        base = self._area_copia[2]
        try:
            dif = cm.copiar(e, ids, ponto[0] - base[0], ponto[1] - base[1], nomear)
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        if not self._executar_dominio(dif):
            return False
        self._selecionar_do_3d(frozenset(c.id for c in dif.criados) | frozenset(en.ids_novos(dif, ids)))
        return True

    def executar_linha(self, texto: str | None = None) -> bool:
        """Linha de comando: abreviatura (M, CO, P, V…), ID ou nome do comando, + Enter."""
        from estructo_ui.comandos import ABREVIATURAS
        texto = (self.linha_comando.text() if texto is None else texto).strip()
        self.linha_comando.clear()
        if not texto:
            return False
        planta = self._planta_de_trabalho()
        if texto.upper() == "F" and planta is not None and planta.mover_por_dois_pontos():   # 11/11/2026: F+Enter
            self.mostrar_dica("editar.mover", "Mover: clique o ponto inicial e depois o final; a seleção anda pela "
                              "reta entre os dois (distância digitada vale). Esc cancela.")
            planta.canvas.setFocus()
            return True
        alvo = ABREVIATURAS.get(texto.upper())
        if alvo is None:
            alvo = next((c.id for c in self.registro.todos()
                         if texto.lower() in (c.id.lower(), c.rotulo.lower())), None)
        if alvo is None:
            self.statusBar().showMessage(f"Comando desconhecido: {texto}", 4000)
            return False
        self.registro.executar(alvo)
        planta = self._planta_de_trabalho()
        if planta is not None:
            planta.canvas.setFocus()
        return True

    def dicas_extras(self) -> dict[str, str]:
        """Dicas das formas e anotações da aba Desenho: as frases que a barra de estado já usava."""
        extras = {f"desenho.{k}": d for k, (_n, d) in FORMAS_DESENHO.items()}
        ids = {"nivel_laje": "lajes.nivel", "tipo_vazio": "lajes.tipo_vazio", "furo_viga": "vigas.furos", "consolo": "vigas.consolo", "dividir_viga": "vigas.dividir",
               "carga_pontual": "modelagem.carga_pontual", "cobertura": "cargas.plano_cobertura",
               "impacto_pilar": "cargas.impacto", "empuxo": "cargas.empuxo", "parede_laje": "cargas.parede_laje",
               "carga_viga": "cargas.linear_viga", "carga_regiao": "cargas.area_regiao",
               "adicional_laje": "cargas.adicional_laje", "reservatorio": "cargas.reservatorio",
               "reservatorio_concreto": "piscinas.reservatorio",
                 "ajustar_face": "vigas.ajustar_face", "viga_viga": "vigas.viga_viga", **vol_ui.COMANDOS}
        extras.update({ids.get(k, f"desenho.{k}"): d for k, (_n, d) in ANOTACOES_DESENHO.items()})
        return {k: d[0].upper() + d[1:] + ("" if d.endswith((".", ")")) else ".") for k, d in extras.items()}

    def atualizar_dicas_ribbon(self) -> None:
        """Dicas dos botões do ribbon: nome, atalho atual, o que o comando faz e onde ele mora (27/11/2026)."""
        from estructo_ui.dicas_comandos import dica_rica
        extras = self.dicas_extras()
        dicas = {}
        for id_ in self.ribbon.botoes:
            try:
                comando = self.registro.obter(id_)
            except KeyError:
                continue
            atalho = self.registro.atalho(comando.id) or ("Esc" if id_ == "comando.modificar" else "")
            dicas[id_] = dica_rica(comando, atalho, extras)
        self.ribbon.definir_dicas(dicas)

    def mostrar_dica(self, id_comando: str, texto: str | None = None) -> None:
        """Barra de comando: nome do comando (com o atalho) e a dica dele; `texto` troca a dica pelo passo atual."""
        from estructo_ui.dicas_comandos import dica
        try:
            comando = self.registro.obter(id_comando)
        except KeyError:
            return
        atalho = self.registro.atalho(comando.id)
        self.nome_comando.setText(comando.rotulo + (f"  ({atalho})" if atalho else ""))
        if texto is not None and ":" in texto.split(" ")[0]:
            texto = texto.split(":", 1)[1].strip()        # "Mover: clique…" → só a dica (o nome já está ao lado)
        self.dica_comando.setText(texto or dica(comando, self.dicas_extras()))

    def _atualizar_sugestoes(self, texto: str) -> None:
        """Lista suspensa da linha de comando: refaz a lista a cada letra; vazia, fecha."""
        popup = self.completador_comando.popup()
        planta = self._planta_de_trabalho()
        if texto.strip().upper() == "F" and planta is not None and getattr(planta, "mover_flutuante", False):
            popup.hide()                                       # F+Enter do Mover: não é comando novo
            return
        self.modelo_sugestoes.clear()
        for comando, rotulo in self.registro.sugestoes(texto):
            item = QStandardItem(icone(comando.icone), rotulo)
            item.setData(comando.id, Qt.ItemDataRole.UserRole)
            item.setEditable(False)
            self.modelo_sugestoes.appendRow(item)
        if self.modelo_sugestoes.rowCount() == 0:
            popup.hide()
            return
        self.completador_comando.complete()
        popup.setCurrentIndex(self.completador_comando.completionModel().index(0, 0))   # Enter direto: o acelerador

    def _executar_sugestao(self, indice: QModelIndex) -> None:
        ident = indice.data(Qt.ItemDataRole.UserRole)
        self.linha_comando.clear()
        if ident:
            self.executar_linha(ident)

    def _letra_para_linha(self, letra: str) -> None:
        self.linha_comando.setText(self.linha_comando.text() + letra)
        self.linha_comando.setFocus()

    def _dois_cliques_no_elemento(self, ident: str) -> None:
        """Dois cliques num elemento abrem as propriedades; num texto (pedido de 11/11/2026 18h30), a caixa flutuante
        do texto junto do cursor."""
        from estructo_ui.janelas.texto_flutuante import TIPOS_COM_TEXTO
        obj = self._elemento_fora_da_arvore(ident) if ident else None
        if type(obj).__name__ == "BlocoEstacas":
            self.editar_bloco(ident)                     # Q.2b3: a janela das dimensões, preenchida
            return
        if type(obj).__name__ == "Sapata":
            self.editar_sapata(ident)                    # P.6i3b: a janela do lançamento, preenchida
            return
        if type(obj).__name__ == "Tubulao":
            self.editar_tubulao(ident)                   # SE.6b1
            return
        if type(obj).__name__ == "VigaAlavanca":
            self.editar_viga_alavanca(ident)             # P.6i3b
            return
        if type(obj).__name__ == "Consolo":
            self.editar_consolo(ident)                   # P.12e1c
            return
        if type(obj).__name__ == "CargaPontual":
            self.editar_carga_pontual(ident)             # D-461: a janela da carga, preenchida
            return
        if type(obj).__name__ == "CargaCobertura":
            self.editar_cobertura(ident)                 # D-464
            return
        if type(obj).__name__ == "CargaEmpuxo":
            self.editar_empuxo(ident)                    # EMP.3 (D-2274)
            return
        if type(obj).__name__ == "ImpactoPilar":
            self.editar_impacto(ident)                   # D-465
            return
        if type(obj).__name__ == "CargaReservatorio":
            self.editar_reservatorio(ident)              # D-470
            return
        if isinstance(obj, CargaInternaPlanta):
            self.editar_carga_interna(ident)             # 23/11/2026: parede, região, adicional, carga na viga
            return
        if getattr(obj, "tipo", None) in TIPOS_COM_TEXTO and hasattr(obj, "texto"):
            self.abrir_caixa_texto(ident)
            return
        self._mostrar_propriedades(flutuante=True)

    def abrir_caixa_texto(self, ident: str, posicao=None):
        """A caixa flutuante do texto `ident`, perto de `posicao` (global; padrão: o cursor). Devolve a caixa."""
        from PySide6.QtGui import QCursor
        from estructo_ui.janelas.texto_flutuante import CaixaTextoFlutuante
        obj = self._elemento_fora_da_arvore(ident)
        if obj is None:
            return None
        planta = self._planta_de_trabalho()
        cor = planta.cores["titulo"] if planta is not None else "#FFFFFF"
        anterior = getattr(self, "_caixa_texto", None)
        if anterior is not None and shiboken6.isValid(anterior):
            anterior.close()
        caixa = CaixaTextoFlutuante(obj, cor, self)
        caixa.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)

        def aplicar(campos: dict) -> None:
            from estructo.modelo import comandos as cm
            e = self._edificio_de_trabalho()
            try:
                dif = cm.alterar(e, ident, **campos)
            except cm.ComandoRecusado as recusa:
                self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
                return
            if self._executar_dominio(dif):
                novo = self._elemento_fora_da_arvore(ident)
                if novo is not None:
                    caixa.desenho = novo                 # o próximo Aplicar compara com o gravado
        caixa.aplicado.connect(aplicar)
        caixa.adjustSize()
        ponto = posicao if posicao is not None else QCursor.pos()
        caixa.move(ponto.x() + 12, ponto.y() + 12)
        caixa.show()
        self._caixa_texto = caixa
        return caixa

    def _mostrar_propriedades(self, flutuante: bool = False) -> None:
        """Mostra o painel Propriedades. `flutuante` (pedidos de 11/11/2026 18h43 e 18h44: dois cliques no título ou
        no elemento e o menu Propriedades do botão direito): o painel sai da lateral e flutua no centro da janela; o
        OK (o Aplicar, que passa a se chamar OK) ou o Cancelar o devolvem à lateral."""
        painel = self.painel_propriedades
        painel.show()
        if flutuante and not painel.isFloating():
            painel.setFloating(True)
            painel.resize(max(painel.width(), 380), max(560, min(720, self.height() - 120)))
            centro = self.frameGeometry().center()
            painel.move(centro.x() - painel.width() // 2, centro.y() - painel.height() // 2)
            self.inspector.barra.botao_aplicar.setText("OK")
            self._propriedades_flutuando = True
        painel.raise_()
        if painel.isFloating():
            painel.activateWindow()

    def _devolver_propriedades(self) -> None:
        """OK ou Cancelar no painel flutuante: volta à lateral direita, onde ele fica."""
        if not getattr(self, "_propriedades_flutuando", False):
            return
        self._propriedades_flutuando = False
        self.inspector.barra.botao_aplicar.setText("Aplicar")
        self.painel_propriedades.setFloating(False)           # volta ao lugar de antes na lateral

    def _copiar_propriedades(self, ident: str, tipo: str | None) -> None:
        from estructo.modelo import comandos as cm
        e = self._edificio_de_trabalho()
        if e is None or tipo is None:
            return
        nome = cm.localizar(e, ident)[3].nome
        self._propriedades_copiadas = (ident, tipo, nome)
        if len(self.inspector.objetos) == 1:
            self.inspector.copiar_propriedades(avisar=False)      # IU.TM1: vale também no Colar do painel
        self.statusBar().showMessage(f"Propriedades de {nome} copiadas: selecione outros e Aplicar propriedades", 5000)

    def aplicar_propriedades(self) -> bool:
        """Leva as propriedades copiadas à seleção (só do mesmo tipo), numa ação do modelo (Ctrl+Z desfaz)."""
        from estructo.modelo import comandos as cm
        e = self._edificio_de_trabalho()
        if e is None or self._propriedades_copiadas is None:
            return False
        try:
            dif = cm.aplicar_propriedades(e, self._propriedades_copiadas[0], [i for i in self._selecao_3d if i])
        except (cm.ComandoRecusado, KeyError, LookupError) as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        if dif.vazia:
            self.statusBar().showMessage("Nada a aplicar: as propriedades já são iguais", 4000)
            return False
        if self._executar_dominio(dif):
            self.statusBar().showMessage(f"Propriedades de {self._propriedades_copiadas[2]} aplicadas em "
                                         f"{len(dif.alterados)} elemento(s)", 5000)
            self._selecionar_depois_do_comando(self._selecao_3d)   # o inspector relê os valores
            return True
        return False

    def _fixar_canto(self, planta, pilar_id: str, canto: str) -> bool:
        from estructo import planta as pl
        from estructo.modelo import comandos as cm
        e = planta.edificio
        pilar = next((p for p in e.pilares if p.id == pilar_id), None) if e is not None else None
        sit = pl.situacao_do_pilar(e, pilar, planta.pavimento_ativo) if pilar is not None else None
        pavimento = sit[1].id if sit is not None else planta.pavimento_ativo     # o lance que a planta mostra (revisão m1)
        try:
            dif = cm.fixar_canto_pilar(e, pilar_id, canto, pavimento)
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        if not self._executar_dominio(dif):
            return False
        if canto != "Centro":
            self.statusBar().showMessage("Ponto fixo: o pilar fica alinhado por este canto em todas as plantas", 5000)
        return True

    def apagar_selecao(self) -> bool:
        """Delete: apaga do modelo os elementos selecionados, como ação do modelo (Ctrl+Z desfaz). Quem depende deles
        perde a referência (viga apoiada, laje contornada) e as aberturas de uma laje apagada saem junto."""
        from estructo.modelo import comandos as cm
        from estructo_ui.folha.vista_folha import AbaFolha
        aba = self.abas_centrais.currentWidget() if hasattr(self, "abas_centrais") else None
        if isinstance(aba, AbaFolha):                # pedido de 25/11/2026: na folha, Delete tira o detalhe escolhido
            return aba.vista.apagar_selecionada()
        vista = next((v for v in self._vistas_3d() if getattr(v, "icone_plano_escolhido", False)), None)
        if vista is not None:                        # ícone do plano de corte escolhido: sai o plano (10/11/2026)
            return vista.excluir_plano()
        if not self._selecao_3d:
            self.aceitar_elemento_sob_o_cursor()     # J.15l2: Delete com o elemento brilhando sob o cursor
        ids = [i for i in self._selecao_3d if i]
        marcas = [i for i in ids if pl_marca_nivel_do_id(i) is not None]
        if marcas:                                   # marcas de nível: sai só a marca (10/11/2026)
            resto = [i for i in ids if i not in marcas]
            feito = self.apagar_marcas_nivel(marcas)
            if not resto:
                return feito
            self._selecionar_do_3d(frozenset(resto))   # seleção mista: o resto sai em seguida (revisão m2)
            return self.apagar_selecao() or feito
        e = self._edificio_de_trabalho()
        if e is not None and e.soldas_metalicas:     # MET.41: o símbolo leva todas as soldas dele
            from estructo.geometria.simbolo_de_solda import soldas_do_simbolo
            ids = list(dict.fromkeys([*ids, *soldas_do_simbolo(e, ids)]))
        cortes = [i for i in ids if self._corte_e_dono(i)[0] is not None]
        if cortes:                                   # J.1h: cortes da planta saem pela pilha (desenho, não modelo)
            return self._apagar_cortes(cortes, [i for i in ids if i not in cortes])
        if not ids or e is None:
            self.statusBar().showMessage("Selecione um elemento para apagar", 3000)
            return False
        planta = self._planta_de_trabalho()
        eixos = [i for i in ids if any(x.id == i for x in e.eixos)]
        if eixos and planta is not None and planta.edificio is e and planta.pavimento_ativo:
            # 21/11/2026: o eixo apagado numa planta some só dela; as cotas dos eixos da planta se refazem
            try:
                dif = cm.ocultar_eixos(e, planta.pavimento_ativo, eixos)
            except ComandoRecusado as recusa:
                self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
                return False
            if not self._executar_dominio(dif):
                return False
            resto = [i for i in ids if i not in eixos]
            self._selecionar_do_3d(frozenset(resto))
            self.statusBar().showMessage(f"{len(eixos)} eixo(s) apagado(s) desta planta; Ctrl+Z desfaz", 5000)
            return self.apagar_selecao() if resto else True
        existentes = []
        for ident in ids:
            if "#cubeta:" in ident or "#justaposta:" in ident or "#carga:" in ident:   # P.14 e cargas: sai só ele
                existentes.append(ident)
                continue
            try:
                cm.localizar(e, ident)
                existentes.append(ident)
            except (KeyError, LookupError, ComandoRecusado):
                continue
        if not existentes:
            return False
        try:
            diferenca = cm.apagar(e, existentes, propagar=True)
        except ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        if not self._executar_dominio(diferenca):
            return False
        self._selecionar_depois_do_comando_em_duas_etapas(frozenset())   # IU.F145
        if all(x.tipo == "SoldaMetalica" for x in diferenca.apagados):           # MET.41
            self.statusBar().showMessage("Solda apagada; as peças ficaram separadas, no lugar. Ctrl+Z desfaz", 5000)
            return True
        ajustados = f", {len(diferenca.alterados)} dependente(s) ajustado(s)" if diferenca.alterados else ""
        self.statusBar().showMessage(f"{len(diferenca.apagados)} elemento(s) apagado(s){ajustados}; Ctrl+Z desfaz",
                                     5000)
        return True

    def abrir_janela_copiar_planta(self, janela) -> list[str] | None:
        """Gancho dos testes: mostra a janela e devolve os grupos escolhidos (None: cancelou)."""
        return janela.grupos() if janela.exec() else None

    def copiar_planta(self) -> bool:
        """Copiar planta (pedido de 11/11/2026 19h14): da planta atual para a planta escolhida (padrão: a
        imediatamente acima), nas mesmas coordenadas, com a escolha do que copiar. Um comando de domínio (Ctrl+Z desfaz)."""
        from estructo.modelo import comandos as cm
        from estructo_ui.janelas.copiar_planta import JanelaCopiarPlanta
        planta = self._planta_de_trabalho()
        ed = planta.edificio if planta is not None else self._edificio_de_trabalho()
        pav_id = planta.pavimento_ativo if planta is not None else self.pavimento_atual
        origem = next((p for p in ed.pavimentos if p.id == pav_id), None) if ed is not None else None
        if origem is None:
            self.statusBar().showMessage("Abra a planta de um pavimento para copiar", 5000)
            return False
        outras = [p for p in sorted(ed.pavimentos, key=lambda p: -p.cota) if p.id != origem.id]
        if not outras:
            self.statusBar().showMessage(f"{origem.nome} é a única planta: não há para onde copiar", 5000)
            return False
        # 23/11/2026 (Eng. Rodrigo): coluna para escolher o destino; vem marcada a de cima (ou, na última, a de baixo)
        padrao = cm.pavimento_acima(ed, origem.id) or outras[0]
        janela = JanelaCopiarPlanta(origem.nome, padrao.nome, self, [(p.id, p.nome) for p in outras], padrao.id)
        grupos = self.abrir_janela_copiar_planta(janela)
        if not grupos:
            return False
        destino_id = janela.destino() or padrao.id
        try:
            dif = cm.copiar_planta(ed, origem.id, grupos, destino_id)
        except cm.ComandoRecusado as erro:
            self.statusBar().showMessage(str(erro), 6000)
            return False
        if not self._executar_dominio(dif):
            return False
        self.statusBar().showMessage(dif.descricao + "; Ctrl+Z desfaz", 6000)
        return True

    def _edificio_de_trabalho(self):
        """Edifício do pavimento de trabalho (ou o primeiro)."""
        if self.projeto is None or not self.projeto.edificios:
            return None
        return next((e for e in self.projeto.edificios if any(p.id == self.pavimento_atual for p in e.pavimentos)),
                    self.projeto.edificios[0])

    def _garantir_modelador(self, e) -> None:
        """Os comandos Criar são do modelador: fora dele, abre o modelador do pavimento de
        trabalho (onde o painel Propriedades fica visível, ADR-0003 rev. 2)."""
        if self.no_editor():
            return
        pav_id = self.pavimento_atual if any(p.id == self.pavimento_atual for p in e.pavimentos) else None
        if pav_id is None and e.pavimentos:
            pav_id = sorted(e.pavimentos, key=lambda p: p.cota)[0].id
        if pav_id is not None:
            aba = self.ribbon.currentIndex()
            self.abrir_editor(alvo_do_item(("pavimento", e.id, pav_id), self._rotulos))
            self.ribbon.setCurrentIndex(aba)

    def _selecionar_dado(self, dado: tuple) -> None:
        self.arvore.selectionModel().clearSelection()
        self._selecionar_por_dados(self.nos["Edifícios"], [dado])

    def _aplicar_propriedades(self, alteracoes: dict) -> None:
        if not self._licenca_permite_edicao():         # G15.2 (D-920): esta edição não passa por `_executar_dominio`
            self._ao_selecionar()                      # o painel volta ao valor do modelo
            return
        partes = self.inspector.partes
        if len(partes) > 1:                            # IU.TM1: peças de tipos diferentes
            self._aplicar_em_varios(partes, alteracoes)
            return
        self._aplicar_no_tipo(self.inspector.objetos, alteracoes)

    def _aplicar_no_tipo(self, objetos, alteracoes: dict) -> bool:
        """Grava as alterações do painel nos objetos (de um tipo só); False se o domínio recusou."""
        nervura = {k: alteracoes[k] for k in jel.CAMPOS_ALVEOLAR if k in alteracoes}
        if nervura and objetos and all(isinstance(o, jel.AtributosLaje) for o in objetos):    # P.11a: pelo domínio
            alteracoes = {k: v for k, v in alteracoes.items() if k not in nervura}
            if not self._aplicar_nervura(objetos, nervura):
                return False
            if not alteracoes:
                return True
        if objetos and all(getattr(o, "dominio", False) for o in objetos):
            return self._aplicar_pelo_dominio(objetos, alteracoes)
        if "ocorrencia" in alteracoes or any(getattr(o, "na_ocorrencia", lambda: False)() for o in objetos):
            return self._aplicar_na_ocorrencia(objetos, dict(alteracoes))
        if any(getattr(o, "_elemento", None) and getattr(o._elemento(), "grupo_perfil", "") for o in objetos):  # noqa: SLF001 (MET.21h)
            return self._aplicar_no_grupo(objetos, alteracoes)
        # o sinal do Qt devolve o dicionário em ordem alfabética: volta à ordem dos campos (o
        # escopo da seção do pilar vem antes das dimensões)
        ordem = [c for c in self.inspector.campos if c in alteracoes] + [c for c in alteracoes
                                                                       if c not in self.inspector.campos]
        # dados do projeto (obra, unidades) são configuração: fora do Ctrl+Z do modelo (MOD-21)
        # (o projeto aparece sozinho no inspector, nunca junto de elementos)
        do_projeto = self.projeto is not None and any(getattr(o, "objeto", None) is self.projeto for o in objetos)
        pilha = self.pilha_configuracoes if do_projeto else self.pilha_desfazer
        pilha.beginMacro("Alterar propriedades")
        if not do_projeto:      # I.3/I.5: as vistas 3D refazem só os elementos editados (ou remontam, se não souber)
            difs = self._diferencas_das_propriedades(objetos)
            atualizar_3d = ((lambda: [self._propagar_diferenca(d) for d in difs]) if difs is not None
                            else self._recarregar_3d)
            pilha.push(Avisar(ao_desfazer=atualizar_3d))
        for objeto in objetos:
            # desfazer por instantâneo (seções do pilar por planta, perfil da viga)
            if hasattr(objeto, "estado") and getattr(objeto, "por_estado", lambda _c: True)(ordem):
                antes = objeto.estado()
                for chave in ordem:
                    objeto[chave] = alteracoes[chave]
                pilha.push(TrocarEstado("Alterar propriedades", objeto.restaurar, antes,
                                                      objeto.estado()))
                continue
            for chave, valor in ((c, alteracoes[c]) for c in ordem):
                pilha.push(AlterarValor(
                    f"Alterar {chave}", f"{id(objeto)}:{chave}", lambda o=objeto, k=chave: o.get(k),
                    lambda v, o=objeto, k=chave: o.__setitem__(k, v), valor))
        if not do_projeto:
            pilha.push(Avisar(ao_refazer=atualizar_3d))
            self._refazer_ligacoes(objetos)
        pilha.endMacro()
        if self.projeto is not None:
            self.projeto.registrar_alteracao()
        return True

    def _refazer_ligacoes(self, objetos) -> None:
        """MET.28: as chapas acompanham o perfil mudado no painel, no mesmo Ctrl+Z."""
        from estructo.modelo.ligacoes_modelo import refazer
        ids = {i for o in objetos for i in [getattr(getattr(o, n, None), "id", None) for n in ("pilar", "viga", "obj")] if i}
        for e in self.projeto.edificios if self.projeto is not None else ():
            if e.ligacoes_metalicas and (dif := refazer(e, ids)) is not None:
                self._executar_dominio(dif)

    def _aplicar_no_grupo(self, objetos, alteracoes: dict) -> bool:
        """MET.21h: a viga ou o pilar de um grupo de perfis muda pelo domínio, que leva o que é comum às outras peças do grupo."""
        import copy

        from estructo.modelo import comandos as cm
        ids = {o._elemento().id for o in objetos}                               # noqa: SLF001
        e = next(x for x in self.projeto.edificios
                 if any(y.id in ids for y in (*x.pilares, *(v for pav in x.pavimentos for v in pav.vigas))))
        ordem = [c for c in self.inspector.campos if c in alteracoes] + [c for c in alteracoes if c not in self.inspector.campos]
        entradas = []
        for objeto in objetos:
            x = objeto._elemento()                                              # noqa: SLF001
            tipo, pav, _k, _o = cm.localizar(e, x.id)
            antes = copy.deepcopy(x)
            try:
                for chave in ordem:
                    objeto[chave] = alteracoes[chave]
                depois = copy.deepcopy(x)
            finally:
                for nome in vars(antes):                                        # o modelo só muda pelo comando
                    setattr(x, nome, copy.deepcopy(getattr(antes, nome)))
            entradas.append(cm.Entrada(x.id, tipo, pav, antes=antes, depois=depois))
        feito = self._executar_dominio(cm.Diferenca("Alterar propriedades", e.id, alterados=tuple(entradas)))
        self._ao_selecionar()
        return bool(feito)

    def _aplicar_nervura(self, objetos, campos: dict) -> bool:
        """P.11a: capa e ângulo das vigotas pelo `enchimentos.alterar_nervura` (diferença, desfazer e redistribuição)."""
        import math
        from estructo.modelo.enchimentos import alterar_nervura
        lajes = [o.laje for o in objetos]
        e = next((x for x in self.projeto.edificios if any(lajes[0] in p.lajes for p in x.pavimentos)), None)
        if e is None:
            return False
        angulo = math.degrees(campos["nervura_angulo"]) if "nervura_angulo" in campos else None
        try:
            if all(lj.nervura.painel is not None for lj in lajes):                      # PRE.8: redistribui os painéis
                from estructo.modelo import alveolares
                criterios = {k: campos[f"nervura_{k}"] for k in ("apoio", "ate") if f"nervura_{k}" in campos}
                if "nervura_armacao" in campos:
                    armacao = campos["nervura_armacao"]
                    criterios["armacao"] = "" if armacao == jel.ARMACAO_AUTOMATICA else armacao
                return bool(self._executar_dominio(alveolares.alterar(e, [lj.id for lj in lajes], campos.get("nervura_capa"), angulo,
                                                                      **criterios)))
            dif = alterar_nervura(e, [lj.id for lj in lajes], capa=campos.get("nervura_capa"),
                                  angulo=angulo)
        except (ValueError, ComandoRecusado) as recusa:
            self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
            return False
        return bool(self._executar_dominio(dif))

    def _aplicar_pelo_dominio(self, objetos, alteracoes: dict) -> bool:
        """N.2: o painel dos objetos de volumetria altera pelo comando de domínio `alterar_volumetria` (diferença,
        validação e desfazer do H.2; o caminho do MCP, PLANEJAMENTO 10.1), uma ação só no Ctrl+Z."""
        from estructo.modelo.comandos import alterar
        from estructo.modelo.volumetria import ObjetoVolumetria, alterar_volumetria
        if all(getattr(o, "referencia_externa", False) for o in objetos):     # P.17g: configuração da referência
            self._configurar_referencias(objetos, alteracoes)
            return True
        if all(hasattr(o, "comando") for o in objetos):          # P.14b: cubetas, uma diferença para todas
            e = getattr(objetos[0], "edificio", None) or next(          # o trecho de viga traz o edifício
                (x for x in self.projeto.edificios if any(objetos[0].laje in p.lajes for p in x.pavimentos)), None)
            try:
                dif = objetos[0].comando(e, objetos, alteracoes) if e is not None else None
            except (ValueError, ComandoRecusado) as recusa:
                self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
                return False
            return dif is None or bool(self._executar_dominio(dif))
        difs = []
        for o in objetos:
            volumetria = isinstance(o.obj, ObjetoVolumetria)
            lista = "volumetria" if volumetria else getattr(o, "lista", None) or (
                "muros" if type(o.obj).__name__ == "Muro" else "escadas")             # P.6i3b: sapatas e VA
            e = next((x for x in self.projeto.edificios if any(
                any(y is o.obj for y in getattr(p, lista)) for p in x.pavimentos)), None)
            try:
                campos = o.campos_do_dominio(alteracoes)
                if e is not None and campos:          # K.9b3: a escada pelo `alterar` (validação e desfazer do H.2)
                    difs.append(alterar_volumetria(e, o.obj.id, **campos) if volumetria
                                else alterar(e, o.obj.id, **campos))
            except (ValueError, ComandoRecusado) as recusa:
                self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
                return False
        if not difs:
            return True
        self.pilha_desfazer.beginMacro("Alterar volumetria" if all(isinstance(o.obj, ObjetoVolumetria) for o in objetos)
                                       else f"Alterar {objetos[0].obj.nome}" if len(objetos) == 1 else "Alterar")
        ok = all([self._executar_dominio(dif) for dif in difs])
        self.pilha_desfazer.endMacro()
        return ok

    def _aplicar_na_ocorrencia(self, objetos, alteracoes: dict) -> bool:
        """J.9: "Editar em" troca a ocorrência do painel (estado da tela, fora do Ctrl+Z); com uma ocorrência escolhida,
        os campos editados vão pelo comando de domínio `definir_na_ocorrencia`, um por elemento, numa ação só do Ctrl+Z
        (o tipo não muda; o valor igual ao do tipo tira a exceção)."""
        from estructo.modelo import pavimento_tipo as pt
        from estructo.modelo.comandos import ComandoRecusado
        ok = True
        if "ocorrencia" in alteracoes:
            n = alteracoes.pop("ocorrencia")
            for o in objetos:
                if getattr(o, "pavimento_ocorrencia", None):
                    self._ocorrencias_no_painel[o.pavimento_ocorrencia] = n
                    o.ocorrencia = n
        if alteracoes and not any(o.na_ocorrencia() for o in objetos):
            return self._aplicar_no_tipo(objetos, alteracoes)        # voltou a "todas": edição normal do tipo
        if alteracoes:
            difs = []
            for o in objetos:
                elemento = o._elemento()
                edificio = getattr(o, "edificio", None) or next(
                    (e for e in self.projeto.edificios if any(p.id == o.pavimento_ocorrencia for p in e.pavimentos)))
                campos = {k: v for k, v in alteracoes.items() if v != o.get(k)}
                if campos.get("base_articulada_portico") == jel.MOLA:        # MET.43c: a mola é do tipo; a ocorrência só deixa de ser articulada
                    campos["base_articulada_portico"] = False
                    if not o.get("base_articulada_portico"):             # sem a mola nem a exceção não há o que mudar neste pilar
                        del campos["base_articulada_portico"]
                if not campos:
                    continue
                try:
                    difs.append(pt.definir_na_ocorrencia(edificio, elemento.id, o.pavimento_ocorrencia, o.ocorrencia,
                                                         **campos))
                except ComandoRecusado as recusa:
                    self.statusBar().showMessage(f"Não foi possível: {recusa}", 6000)
                    return False
            if difs:
                self.pilha_desfazer.beginMacro(f"Alterar só na ocorrência {objetos[0].ocorrencia}")
                ok = all([self._executar_dominio(dif) for dif in difs])
                self.pilha_desfazer.endMacro()
        self._ao_selecionar()                              # o painel mostra a ocorrência escolhida
        return ok

    def _diferencas_das_propriedades(self, objetos) -> list | None:
        """Pilares e vigas do painel Propriedades como diferenças de "alterados" (uma por edifício), para as vistas 3D
        refazerem só esses elementos pelo estado do edifício. None se houver objeto de outro tipo (remonta tudo)."""
        from estructo.modelo.comandos import Diferenca, Entrada
        por_edificio: dict[str, list] = {}
        for o in objetos:                                # J.3h (revisor m5): o desenho vai por diferença (a planta
            alvo = (getattr(o, "pilar", None) or getattr(o, "viga", None) or getattr(o, "laje", None)   # refaz; o 3D
                    or getattr(o, "abertura", None) or getattr(o, "desenho", None) or getattr(o, "eixo", None)
                    or getattr(o, "furo", None))                     # não tem nada)
            if alvo is None or self.projeto is None:
                return None
            e = getattr(o, "edificio", None) or next(
                (e for e in self.projeto.edificios if any(v is alvo for p in e.pavimentos
                                                          for v in (*p.vigas, *p.lajes, *p.aberturas,
                                                                    *p.desenhos, *p.furos_viga))), None)
            if e is None:
                return None
            por_edificio.setdefault(e.id, []).append(Entrada(alvo.id, type(alvo).__name__, ""))
        return [Diferenca("Alterar propriedades", eid, alterados=tuple(v)) for eid, v in por_edificio.items()]

    def _apos_alteracao(self, _indice: int = 0) -> None:
        if not shiboken6.isValid(self.modelo_arvore):
            return  # janela sendo destruída
        if self._adiar_para_depois_do_quadro():
            return
        self._apos_alteracao_agora()

    def _adiar_para_depois_do_quadro(self) -> bool:
        """IU.F108 (15/12/2026, comandos ≤ 50 ms): com a planta em duas etapas (IU.F105: o elemento no quadro do
        clique, o resto logo depois), a árvore, o título, o painel de propriedades e as tabelas também esperam o quadro
        chegar à tela, e se refazem logo depois dele (na mesma ordem de sempre entre si; sem quadro, janela escondida,
        em 200 ms, como a 2ª etapa).
        Apagar uma viga no LAZER da OBRA-7 passava ~15 ms nelas antes do quadro. Vários comandos no mesmo quadro: uma
        atualização só, com o estado do último. True se ficou para depois."""
        planta = self._planta_de_trabalho() if hasattr(self, "_planta_de_trabalho") else None
        canvas = getattr(planta, "canvas", None) if planta is not None else None
        if not getattr(planta, "_etapa2_pendente", False) or not hasattr(canvas, "depois_de_pintar"):
            return False
        if not getattr(self, "_apos_alteracao_pendente", False):
            self._apos_alteracao_pendente = True
            QTimer.singleShot(200, self._apos_alteracao_adiada)
        self._selecao_do_comando = getattr(self, "_selecao_3d", None)
        canvas.depois_de_pintar(self._apos_alteracao_adiada)
        return True

    def _selecionar_depois_do_comando(self, ids) -> None:
        """IU.F112 (15/12/2026, comandos ≤ 50 ms): a seleção que o comando refaz com os mesmos elementos (grip, escala
        do texto, copiar propriedades: o inspector relê os valores) espera o quadro do clique junto com a árvore e o
        painel (IU.F108), e entra logo depois dele, no lugar da releitura da árvore. Grip de viga no LAZER da OBRA-7:
        ~14 ms antes do quadro (árvore percorrida, painel, seleção nas plantas). Outra seleção: na hora, como antes."""
        ids = frozenset(ids)
        if getattr(self, "_apos_alteracao_pendente", False) and getattr(self, "_selecao_3d", None) == ids:
            self._selecionar_adiado = ids
            return
        self._selecionar_do_3d(ids)

    def _apos_alteracao_adiada(self) -> None:
        if not getattr(self, "_apos_alteracao_pendente", False):
            return
        self._apos_alteracao_pendente = False
        adiado, self._selecionar_adiado = getattr(self, "_selecionar_adiado", None), None
        if shiboken6.isValid(self) and shiboken6.isValid(self.modelo_arvore):
            # a seleção trocada depois do comando (clique, realce da IA) já mostrou o painel dela: não volta à da árvore
            mesma = getattr(self, "_selecao_3d", None) == getattr(self, "_selecao_do_comando", None)
            if adiado is not None and mesma and adiado == getattr(self, "_selecao_3d", None):
                self._apos_alteracao_agora(selecionar=False)
                self._selecionar_do_3d(adiado)      # IU.F112: a seleção do comando, que relê a árvore e o painel
            else:
                self._apos_alteracao_agora(selecionar=mesma)

    def _apos_alteracao_agora(self, selecionar: bool = True) -> None:
        self._apos_alteracao_pendente = False
        self._selecionar_adiado = None
        if getattr(self, "central_edificio_id", None) is not None:   # P.13c: o modelo mudou depois da Central
            self.central_avisos.marcar_desatualizada(True)
        self.atualizar_estado_do_projeto()
        self.avisar_mapa_do_modelo_mudado()                                  # R.12
        self._atualizar_modelos_nos_editores()     # D.2M: desfazer/refazer dos parâmetros de visualização
        self._atualizar_tabelas()
        if selecionar and (pecas := self._pecas_de_aco_escolhidas()):       # MET.27: a barra ou a chapa segue escolhida, como o pilar e a viga
            self._selecionar_do_3d(pecas)
        elif selecionar:
            self._ao_selecionar()

    def _pecas_de_aco_escolhidas(self) -> frozenset[str]:
        """A seleção que ainda existe, se há nela barra, chapa ou parafuso, que não estão na árvore."""
        from estructo.modelo.barras_metalicas import BarraMetalica
        from estructo.modelo.pecas_soldadas import ChapaMetalica, ParafusosMetalicos
        fora = {i: self._elemento_fora_da_arvore(i) for i in getattr(self, "_fora_da_arvore", ())}
        if not any(isinstance(o, (BarraMetalica, ChapaMetalica, ParafusosMetalicos)) for o in fora.values()):
            return frozenset()
        return frozenset(i for i in self._selecao_3d if fora.get(i, i) is not None)
