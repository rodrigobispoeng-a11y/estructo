"""Tela inicial: itens da pasta, vista e editores (ADR-0003 rev. 2).

Métodos da `JanelaPrincipal` (item 10 da revisão de otimização, 24/11/2026), copiados sem mudança de
`janela_principal.py`; a janela herda deste mixin, e `self` é sempre a `JanelaPrincipal`.
"""
from __future__ import annotations

import copy
import time
from contextlib import contextmanager

import shiboken6
from PySide6.QtCore import QTimer
from PySide6.QtCore import Qt
from PySide6.QtGui import QStandardItem
from PySide6.QtWidgets import QApplication
from PySide6.QtWidgets import QCheckBox
from PySide6.QtWidgets import QDialog
from PySide6.QtWidgets import QLabel
from PySide6.QtWidgets import QMessageBox
from PySide6.QtWidgets import QVBoxLayout
from estructo_ui.navegador import ANOTACOES
from estructo_ui.navegador import Alvo
from estructo_ui.navegador import COMPATIBILIZACAO
from estructo_ui.navegador import EDITOR_ARMADURAS
from estructo_ui.navegador import EDITOR_FOLHAS
from estructo_ui.navegador import EditorEmConstrucao
from estructo_ui.navegador import LISTA_EMISSAO
from estructo_ui.navegador import RELATORIOS
from estructo_ui.navegador import DESENHO_GRELHA, VISUALIZADOR_GRELHA
from estructo_ui.navegador import alvo_do_item
from estructo_ui.navegador import disciplina_do_alvo
from estructo_ui.navegador import etapa_da_pasta
from estructo_ui.navegador import produtos_da_pasta
from estructo_ui.principal.comum import _edificio_do_local, _mesmo_editor
from estructo_ui.tema.qt import icone
from estructo_ui.inspector import LARGURA_PROPRIEDADES


class TelaInicialMixin:
    # --- tela inicial: itens da pasta, vista e editores (ADR-0003 rev. 2) ---------------------
    def _caminho(self, item: QStandardItem) -> list[tuple[str, object]]:
        """Caminho clicável da coluna; a pasta intermediária "Pavimentos" fica de fora para caber."""
        caminho, atual = [], item
        while item is not None and item is not self.item_projeto:
            dado = item.data()
            if item is atual or not (isinstance(dado, tuple) and dado[0] == "pavimentos"):
                caminho.append((item.text(), dado))
            item = item.parent()
        return list(reversed(caminho))

    def _edificio_da_vista(self, dado):
        """Edifício do nó (edifício ou pasta Pavimentos); na pasta Edifícios, o do pavimento de trabalho."""
        if self.projeto is None:
            return None
        if isinstance(dado, tuple) and len(dado) > 1:
            e = next((e for e in self.projeto.edificios if e.id == dado[1]), None)
            if e is not None:
                return e
        return self._edificio_de_trabalho()

    def _atualizar_vista(self, itens: list[QStandardItem]) -> None:
        if not shiboken6.isValid(self.vista_principal):
            return
        if len(itens) == 1 and itens[0] is self.item_projeto:
            itens = [self.nos["Edifícios"]]
        if len(itens) == 1 and alvo_do_item(itens[0].data(), self._rotulos) is not None:
            item = itens[0]
        elif itens:
            return   # critérios, materiais, várias seleções: a vista continua no que estava
        else:
            item = self.nos["Edifícios"]   # nada selecionado: a estrutura inteira
        if self.projeto is None:
            self.vista_principal.definir_modelo(None)
            self.vista_principal.mostrar(None)
            self.itens.mostrar([], [])
            self._atualizar_estado_navegacao()
            return
        alvo = alvo_do_item(item.data(), self._rotulos)
        self.vista_principal.mostrar(alvo)
        edificio = self._edificio_da_vista(item.data()) if alvo.titulo == "Estrutura 3D" else None
        pav = self.pavimento_atual if edificio is not None and any(p.id == self.pavimento_atual
                                                                    for p in edificio.pavimentos) else None
        self.vista_principal.definir_modelo(edificio, pav)
        if edificio is not None:
            self.vista_3d_do_inicio_no_mapa()                # R.12
        if alvo.origem and alvo.origem[0] == "pavimento":   # 29/11/2026: a planta viva, como no modelador
            e = next((x for x in self.projeto.edificios if x.id == alvo.origem[1]), None)
            self.vista_principal.definir_planta(e, alvo.origem[2], self.projeto.modelos_vista)
        if edificio is not None:                       # 26/11/2026: o 3D do edifício aberto vira a miniatura dele
            self.pedir_miniatura(("edificio", edificio.id))
        filhos = [item.child(i).data() for i in range(item.rowCount())]
        self._item_da_pasta = item
        self.itens.mostrar(self._caminho(item), produtos_da_pasta(item.data(), self._rotulos, filhos,
                                                                  self._detalhes_da_pasta(item.data()),
                                                                  self._extras_da_pasta(item.data()),
                                                                  self._processado(item.data())), atual=alvo)
        self._atualizar_estado_navegacao()

    # --- miniaturas estáticas do modelo (pedido do Eng. Rodrigo, 26/11/2026) ------------------------------------------
    def miniaturas_modelo(self):
        if getattr(self, "_miniaturas_modelo", None) is None:
            from estructo_ui.principal.miniaturas_modelo import MiniaturasModelo
            self._miniaturas_modelo = MiniaturasModelo()
            self._miniaturas_pedidas: list[tuple] = []
            self._miniaturas_feitas: set[tuple] = set()      # já desenhadas nesta sessão (abrir de novo não refaz)
        return self._miniaturas_modelo

    def _miniatura_do_modelo(self, origem: tuple, largura: int, altura: int):
        if origem and origem[0] in ("grelha", "folha"):        # PV.1: do resultado, desenhada fora do clique
            return self._miniatura_do_resultado(origem, largura, altura)
        from estructo_ui.principal.miniaturas_modelo import chave_da_origem
        chave = chave_da_origem(origem)
        return self.miniaturas_modelo().obter(chave, largura, altura) if chave else None

    # --- PV.1: produtos do pavimento (armaduras de lajes, grelha ELU/ELS, pranchas, quantitativos) -----------------
    def _extras_da_pasta(self, dado) -> dict:
        """PV.1: {seção: produtos} que o projeto dá à subpasta do pavimento: as pranchas da emissão dela (Vigas,
        Lajes, Plantas, pelo conteúdo da folha), com a miniatura da folha."""
        from estructo_ui.navegador import CONTEUDOS_DA_PASTA, produtos_das_folhas
        # a pasta mostrada de novo refaz as miniaturas do resultado (global novo, folha editada): os desenhos ficam
        # guardados em `miniaturas_pavimento` pela grelha e pela revisão dos documentos, e saem de lá sem custo
        self.__dict__["_miniaturas_resultado"] = {}
        if self.projeto is None or not (isinstance(dado, tuple) and len(dado) == 4 and dado[0] == "grupo"
                                        and dado[3] in CONTEUDOS_DA_PASTA):
            return {}
        e = next((x for x in self.projeto.edificios if x.id == dado[1]), None)
        if e is None:
            return {}
        conteudos = CONTEUDOS_DA_PASTA[dado[3]]
        folhas = [("folha", e.id, dado[2], f.id) for f in e.folhas
                  if f.pavimento_id == dado[2] and f.conteudo in conteudos]
        return {"Pranchas": produtos_das_folhas(folhas, self._rotulos)}

    def _processado(self, dado) -> bool:
        """PV.1: o edifício do nó tem o resultado do global desta sessão (a grelha do pavimento «em dia»)."""
        guardado = getattr(self, "resultado_global", None)
        return bool(guardado) and isinstance(dado, tuple) and len(dado) > 1 and guardado[0] == dado[1]

    def _miniatura_do_resultado(self, origem: tuple, largura: int, altura: int):
        """PV.1: a miniatura da grelha (ELU/ELS) ou da folha, se já desenhada; senão pede o desenho para a volta
        seguinte do laço de eventos (escolher o pavimento não espera) e devolve None (o esquema fixo, por ora)."""
        chave = (origem, largura, altura)
        feitas = self.__dict__.setdefault("_miniaturas_resultado", {})
        if chave in feitas:
            return feitas[chave]
        pedidas = self.__dict__.setdefault("_miniaturas_resultado_pedidas", [])
        if chave not in pedidas:
            pedidas.append(chave)
            if len(pedidas) == 1:
                QTimer.singleShot(0, self._desenhar_miniaturas_resultado)
        return None

    def _desenhar_miniaturas_resultado(self) -> None:
        pedidas = self.__dict__.get("_miniaturas_resultado_pedidas", [])
        feitas = self.__dict__.setdefault("_miniaturas_resultado", {})
        while pedidas:
            chave = pedidas.pop(0)
            feitas[chave] = self._desenhar_miniatura_resultado(*chave)
        if shiboken6.isValid(self.itens):
            self.itens.atualizar_miniaturas()
        alvo = getattr(self.vista_principal, "alvo", None)
        if alvo is not None and alvo.origem and alvo.origem[0] in ("grelha", "folha") and \
                shiboken6.isValid(self.vista_principal):
            self.vista_principal.mostrar(alvo)

    def _desenhar_miniatura_resultado(self, origem: tuple, largura: int, altura: int):
        from estructo_ui import miniaturas_pavimento as mp
        if self.projeto is None:
            return None
        e = next((x for x in self.projeto.edificios if x.id == origem[1]), None)
        if e is None:
            return None
        if origem[0] == "folha":
            folha = next((f for f in e.folhas if f.id == origem[2]), None)
            return mp.miniatura_da_folha(e, folha, self.projeto.criterios_pranchas, largura, altura) \
                if folha is not None else None
        from estructo_ui import resultado_do_global as rg
        proc = rg.grelha_do_global(self.projeto, e, origem[2], self)   # sem o global: o esquema fixo
        return mp.miniatura_da_grelha(proc, origem[3], largura, altura) if proc is not None else None

    def abrir_grelha_do_pavimento(self, alvo: Alvo):
        """PV.1: Grelha ELU ou ELS do pavimento escolhido: o visualizador de esforços (o do TQS: perspectiva, diagramas
        em pé, fundo grafite, paleta do TQS) na grelha dele, já na envoltória da finalidade (ELU: momento fletor My;
        ELS: deslocamentos). Pedido do Eng. Rodrigo de 15/12/2026 09h53 UTC: o mesmo visual do modelo espacial."""
        from estructo_ui.navegador import GRELHAS_DO_PAVIMENTO
        _tipo, edificio_id, pavimento_id, finalidade = alvo.origem
        resultado = next((r for _t, f, r, _d in GRELHAS_DO_PAVIMENTO if f == finalidade), "My")
        indice = self.barra_topo.pavimento.findData(pavimento_id)
        if indice >= 0:
            self.barra_topo.pavimento.setCurrentIndex(indice)
        return self.abrir_visualizador_esforcos(pavimento_id, resultado, finalidade)

    def abrir_desenho_grelha(self, alvo: Alvo):
        """GR.1 (Eng. Rodrigo, 15/12/2026): o desenho da grelha do pavimento como o GRE####.DWG do TQS (barras, ligações
        com os pilares e propriedades), numa janela com o fundo do CAD."""
        from estructo_ui.janelas.desenho_grelha import JanelaDesenhoGrelha
        _tipo, edificio_id, pavimento_id = alvo.origem
        edificio = next((e for e in self.projeto.edificios if e.id == edificio_id), None) if self.projeto else None
        if edificio is None:
            return None
        janela = JanelaDesenhoGrelha(self.projeto, edificio, pavimento_id, alvo.local, self)
        janela.show()
        return janela

    def pedir_miniatura(self, origem: tuple, refazer: bool = False) -> None:
        """O 3D do edifício ou a planta do pavimento foi aberto: desenha a miniatura dele (na volta seguinte do laço
        de eventos, uma por vez, para não atrasar a abertura). `refazer`: mesmo já feita nesta sessão (salvar)."""
        self.miniaturas_modelo()
        self._parada_desde = time.monotonic()     # M2a: abrir ou trocar de pavimento conta como uso (pode ser pelo teclado)
        if (not refazer and origem in self._miniaturas_feitas) or origem in self._miniaturas_pedidas:
            return
        self._miniaturas_pedidas.append(origem)
        # 29/11/2026: um temporizador só, religado sempre que há pedido e ele está parado. Antes só o primeiro pedido da
        # fila (len == 1) agendava o desenho; com a fila trocada no meio (definir_projeto) os pedidos ficavam parados
        # para sempre (lotes do CI: «pedidas=[...]», interface livre).
        self._agendar_miniatura(150)

    def _agendar_miniatura(self, ms: int) -> None:
        t = getattr(self, "_temporizador_miniatura", None)
        if t is None:
            t = self._temporizador_miniatura = QTimer(self)
            t.setSingleShot(True)
            t.timeout.connect(self._desenhar_miniatura_pedida)
        if not t.isActive() or ms < t.remainingTime():
            t.start(ms)

    def pedir_miniaturas_dos_edificios(self) -> None:
        """Projeto aberto: o 3D de cada edifício que ainda não tem miniatura guardada (Recentes do Início, 05/12/2026)."""
        from estructo_ui.principal.miniaturas_modelo import chave_edificio
        guardadas = self.miniaturas_modelo().chaves()
        for e in (self.projeto.edificios if self.projeto else []):
            if chave_edificio(e.id) not in guardadas:
                self.pedir_miniatura(("edificio", e.id))

    def refazer_miniaturas(self) -> None:
        """Projeto salvo: refaz o 3D de todos os edifícios (é a miniatura dos Recentes do Início, 05/12/2026) e as
        plantas que o projeto já tem (as dos pavimentos abertos alguma vez).

        IU.F37 (11/12/2026): Ctrl+S de novo sem nada mudado desde o último (mesma revisão do projeto, mesma posição das
        pilhas de desfazer, mesmo fundo) não refaz: o 3D da OBRA-7 custava ~1 s de tela parada logo depois de salvar."""
        from estructo_ui.principal.miniaturas_modelo import chave_pavimento
        projeto = self.projeto
        pilhas = tuple(p.index() for p in self._pilhas_do_modelo()) if hasattr(self, "_pilhas_do_modelo") else ()
        configuracoes = getattr(self, "pilha_configuracoes", None)
        vista = getattr(self, "vista_principal", None)
        chave = (id(projeto), getattr(projeto, "revisao", None), pilhas,
                 configuracoes.index() if configuracoes is not None else None,
                 getattr(vista, "fundo_escuro", None))
        if projeto is not None and chave == getattr(self, "_miniaturas_refeitas_em", None):
            return
        self._miniaturas_refeitas_em = chave
        guardadas = self.miniaturas_modelo().chaves()
        for e in (self.projeto.edificios if self.projeto else []):
            self.pedir_miniatura(("edificio", e.id), refazer=True)
            for p in e.pavimentos:
                if chave_pavimento(e.id, p.id) in guardadas or ("pavimento", e.id, p.id) in self._miniaturas_feitas:
                    self.pedir_miniatura(("pavimento", e.id, p.id), refazer=True)

    def _plantas_abertas(self) -> list:
        """As vistas de planta dos editores abertos (a miniatura do pavimento empresta as figuras delas)."""
        saida = []
        abas = getattr(self, "abas_centrais", None)
        for i in range(abas.count() if abas is not None and shiboken6.isValid(abas) else 0):
            plantas = getattr(abas.widget(i), "plantas", None)
            if isinstance(plantas, dict):
                saida.extend(v for v in plantas.values() if shiboken6.isValid(v))
        return saida

    INTERVALO_DESENHO_3D_MS = 30     # IU.F42: de quanto em quanto a linha da interface olha se o 3D ficou pronto
    # M2a (12/12/2026, meta do Eng. Rodrigo: trocar de pavimento abaixo de 100 ms): a miniatura da planta redesenha o
    # pavimento inteiro fora da tela (OBRA-7: 110–1.080 ms logo depois de cada 1ª visita, com o Início escondido).
    # Ela só é desenhada com o Início à vista ou com a máquina parada (mouse imóvel, sem botão apertado) há um tempo.
    PARADA_PARA_PLANTA_S = 3.0
    INTERVALO_ESPERA_PLANTA_MS = 500

    def _inicio_a_vista(self) -> bool:
        inicio = getattr(self, "inicio", None)
        return inicio is not None and shiboken6.isValid(inicio) and inicio.isVisible()

    def _plantas_podem_ser_desenhadas(self) -> bool:
        """M2a: o Início está à vista, ou o mouse está parado e sem botão apertado há `PARADA_PARA_PLANTA_S` (e, com os
        avisos de entrada da `prioridade_tela`, sem tecla nem roda há esse tempo, IU.F127). O relógio
        da parada volta a zero a cada pedido de miniatura (a troca de pavimento) e a cada movimento do mouse visto
        aqui. Sem filtro de eventos na aplicação: ele passaria cada evento do Qt pelo Python."""
        if self._inicio_a_vista():
            return True
        from PySide6.QtGui import QCursor
        agora = time.monotonic()
        posicao = QCursor.pos()
        if posicao != getattr(self, "_cursor_da_parada", None) or QApplication.mouseButtons() != Qt.MouseButton.NoButton:
            self._cursor_da_parada, self._parada_desde = posicao, agora
            return False
        # IU.F127: o teclado também conta como uso (Delete com o mouse parado: o 3D do Início não entra logo depois)
        from estructo import prioridade
        sem_entrada = prioridade.segundos_sem_entrada()
        if sem_entrada is not None and sem_entrada < self.PARADA_PARA_PLANTA_S:
            return False
        return agora - getattr(self, "_parada_desde", agora) >= self.PARADA_PARA_PLANTA_S

    def _plantas_em_edicao(self) -> set:
        """IU.F120 (15/12/2026, Eng. Rodrigo: nada trava a tela depois dos comandos): (edifício, pavimento) das plantas
        à vista no modelador. A miniatura desses pavimentos espera o Início aparecer (ou o engenheiro sair do
        pavimento): com a máquina parada ela refazia a planta inteira fora da tela a cada pausa entre comandos (cada
        comando muda o modelo e larga a de antes) e o último passo, a foto da planta, parava a tela 120–190 ms no LAZER
        da OBRA-7. A miniatura é estática (pedido de 26/11/2026): nasce ao abrir e é refeita ao salvar."""
        saida = set()
        for planta in self._plantas_abertas():
            try:
                if planta.isVisible() and planta.edificio is not None and planta.pavimento_ativo:
                    saida.add((planta.edificio.id, planta.pavimento_ativo))
            except RuntimeError:                          # vista já destruída pelo Qt
                continue
        return saida

    def _edificios_com_3d_atrasado(self) -> set:
        """IU.F127: ids dos edifícios cuja vista 3D escondida guarda diferenças ainda não aplicadas."""
        try:
            return {v.cena.edificio.id for v in self._vistas_3d()
                    if getattr(v, "_difs_escondida", None) and v.cena.edificio is not None}
        except AttributeError:          # janela sem vistas 3D (testes da tela inicial)
            return set()

    def _desenhar_miniatura_pedida(self) -> None:
        from estructo_ui.principal import miniaturas_modelo as mm
        desenhando = getattr(self, "_desenho_3d", None) is not None    # IU.F42: um 3D sendo desenhado noutra linha
        if desenhando and not self._desenho_3d.linha.is_alive():
            self._concluir_desenho_3d()
            desenhando = False
        pedidas = getattr(self, "_miniaturas_pedidas", None) or []
        if getattr(self, "_planta_em_passos", None) is not None:    # item 7: uma planta sendo desenhada aos poucos
            self._andar_planta_em_passos()
            return
        # com um 3D em curso, as plantas (linha da interface) seguem na ordem; os outros 3D esperam a vez
        plantas_agora = self._plantas_podem_ser_desenhadas()
        em_edicao = self._plantas_em_edicao() if plantas_agora and not self._inicio_a_vista() else ()
        # IU.F127 (16/12/2026): o 3D do edifício com diferenças guardadas na vista escondida do Início espera como as
        # plantas (Início à vista ou máquina parada): pô-la em dia logo depois do comando refazia no 3D, na linha da
        # tela, o que o comando mudou (apagar a V423 do LAZER da OBRA-7: +150 ms antes de a tela voltar)
        atrasados = set() if plantas_agora else self._edificios_com_3d_atrasado()
        proxima = next((o for o in pedidas if not (desenhando and o[0] == "edificio")
                        and (o[0] != "edificio" or o[1] not in atrasados)
                        and (o[0] != "pavimento" or (plantas_agora and o[1:] not in em_edicao))), None)
        if proxima is None:
            if desenhando:
                self._agendar_miniatura(self.INTERVALO_DESENHO_3D_MS)
            elif pedidas:                     # M2a: só plantas esperando o Início aparecer ou a máquina parar
                self._agendar_miniatura(self.INTERVALO_ESPERA_PLANTA_MS)
            return
        from estructo_ui.mcp_sessao import interface_ocupada
        if interface_ocupada():           # o desenho abre uma janela fora da tela e fecharia o menu ou o gesto aberto
            self._agendar_miniatura(500)
            return
        origem = proxima
        pedidas.remove(origem)
        e = next((x for x in (self.projeto.edificios if self.projeto else []) if x.id == origem[1]), None)
        img = None
        if e is not None:
            escuro = self.vista_principal.fundo_escuro
            try:
                if origem[0] == "edificio":
                    # IU.F42 (11/12/2026): a cena sai montada aqui (lê o modelo e a vista aberta) e o desenho vai
                    # para outra linha; a OBRA-7 parava a tela ~0,7 s a cada salvar com mudança
                    pronta = next((v for v in self._vistas_3d() if v.cena.edificio is e), None)
                    if pronta is not None:
                        # a do Início pode ter diferenças guardadas (escondida): uma por volta (IU.F127)
                        if pronta.em_dia_um_passo() or pronta.cena.recorte_pendente() or pronta.renderer.malhas_pendentes():
                            # MS.4 (11/12/2026): a vista ainda monta a cena ou as malhas noutra linha; a miniatura
                            # espera a vez (pegar agora seguraria a tela até a conta acabar)
                            pedidas.insert(0, origem)
                            self._agendar_miniatura(self.INTERVALO_DESENHO_3D_MS)
                            return
                        pronta = pronta.cena
                    desenho = mm.preparar_3d(e, escuro, cena_pronta=pronta)
                    if desenho is not None:
                        self._desenho_3d = _Desenho3D(origem, self.projeto, desenho)
                        self._agendar_miniatura(self.INTERVALO_DESENHO_3D_MS)
                        return
                else:
                    self._planta_em_passos = {
                        "origem": origem, "marca": self._marca_da_miniatura(),
                        "gerador": mm.passos_da_imagem_planta(e, origem[2], escuro,
                                                              plantas_abertas=self._plantas_abertas())}
                    self._andar_planta_em_passos()
                    return
            except Exception as erro:     # noqa: BLE001  a miniatura nunca derruba a janela: fica o esquema
                self.statusBar().showMessage(f"Miniatura não desenhada ({erro})", 4000)
        self._guardar_miniatura(origem, img)
        if self._miniaturas_pedidas or getattr(self, "_desenho_3d", None) is not None:
            self._agendar_miniatura(0 if self._miniaturas_pedidas else self.INTERVALO_DESENHO_3D_MS)

    # Item 7 do 3º ranking (13/12/2026): a miniatura da planta da OBRA-7 parava a tela ~1 s de uma vez (com a máquina
    # parada há 3 s, mas o próximo clique esperava). Agora anda em passos de até `PASSO_MINIATURA_PLANTA_MS` por volta
    # do laço de eventos; o modelo mudou no meio → larga e recomeça do zero.
    PASSO_MINIATURA_PLANTA_MS = 8.0

    def _marca_da_miniatura(self) -> tuple:
        marca = getattr(self, "_marca_do_modelo", None)
        return (id(self.projeto), marca() if marca is not None else getattr(self.projeto, "revisao", None),
                self.vista_principal.fundo_escuro)

    def _largar_planta_em_passos(self) -> dict | None:
        em_curso = getattr(self, "_planta_em_passos", None)
        self._planta_em_passos = None
        if em_curso is not None:
            em_curso["gerador"].close()               # o `finally` do gerador larga a vista fora da tela
        return em_curso

    def _andar_planta_em_passos(self) -> None:
        em_curso = self._planta_em_passos
        origem = em_curso["origem"]
        if em_curso["marca"] != self._marca_da_miniatura():
            self._largar_planta_em_passos()
            if self.projeto is not None and origem not in self._miniaturas_pedidas:
                self._miniaturas_pedidas.insert(0, origem)
            self._agendar_miniatura(0)
            return
        t0 = time.perf_counter()
        try:
            while True:
                next(em_curso["gerador"])
                if (time.perf_counter() - t0) * 1000 >= self.PASSO_MINIATURA_PLANTA_MS:
                    self._agendar_miniatura(0)
                    return
        except StopIteration as fim:
            img = fim.value
        except Exception as erro:     # noqa: BLE001  a miniatura nunca derruba a janela: fica o esquema
            img = None
            self.statusBar().showMessage(f"Miniatura não desenhada ({erro})", 4000)
        self._planta_em_passos = None
        self._guardar_miniatura(origem, img)
        if self._miniaturas_pedidas or getattr(self, "_desenho_3d", None) is not None:
            self._agendar_miniatura(0 if self._miniaturas_pedidas else self.INTERVALO_DESENHO_3D_MS)

    def _guardar_miniatura(self, origem: tuple, img) -> None:
        from estructo_ui.principal import miniaturas_modelo as mm
        if img is not None and not img.isNull():
            self.miniaturas_modelo().guardar(mm.chave_da_origem(origem), img)
            self._miniaturas_feitas.add(origem)
            if shiboken6.isValid(self.itens):
                self.itens.atualizar_miniaturas()
            alvo = self.vista_principal.alvo
            if alvo is not None and alvo.origem == origem and self.vista_principal.edificio is None:
                self.vista_principal.mostrar(alvo)

    def _concluir_desenho_3d(self) -> None:
        """IU.F42: o 3D desenhado noutra linha volta para a guarda, se o projeto ainda é o mesmo."""
        d, self._desenho_3d = self._desenho_3d, None
        d.linha.join()
        if d.erro is not None:
            self.statusBar().showMessage(f"Miniatura não desenhada ({d.erro})", 4000)
        elif d.projeto is self.projeto:
            self._guardar_miniatura(d.origem, d.imagem)

    def esperar_miniatura_3d(self) -> None:
        """IU.F42: fechar a janela espera o 3D em curso (o VTK fecha a janela dele na própria linha)."""
        d = getattr(self, "_desenho_3d", None)
        if d is not None:
            self._desenho_3d = None
            d.linha.join()

    def _miniatura_do_detalhe(self, alvo, tamanho: int, escuro: bool):
        from estructo_ui.folha.miniatura_documento import miniatura_do_alvo
        return miniatura_do_alvo(self.projeto.edificios if self.projeto else [], alvo, tamanho, escuro)

    def _previa_do_detalhe(self, alvo, largura: int, altura: int, escuro: bool):
        from estructo_ui.folha.desenho_vista import previa_do_documento
        for e in (self.projeto.edificios if self.projeto else []):
            doc = next((d for d in e.documentos if d.id == alvo.ref), None)
            if doc is not None:
                return previa_do_documento(doc, largura, altura, escuro, self.projeto.criterios_pranchas)
        return None

    def _detalhes_da_pasta(self, dado) -> list:
        """P.7i (DOC-15): os detalhes de armadura do projeto que a pasta mostra, com miniatura."""
        from estructo.desenho import arvore_detalhes as ad
        from estructo_ui.navegador import _local as _local_do_dado
        from estructo_ui.navegador import produto_do_detalhe
        if self.projeto is None or not isinstance(dado, tuple) or len(dado) < 2:
            return []
        e = next((x for x in self.projeto.edificios if x.id == dado[1]), None)
        if e is None or not e.documentos:
            return []
        if dado[0] == "pasta_edificio" and dado[2] in ad.PASTAS_DO_EDIFICIO:
            pasta, pav = dado[2], ""
        elif dado[0] == "grupo" and dado[3] in ("vigas", "lajes", "desenhos"):
            pasta, pav = dado[3], dado[2]
        elif dado[0] == "edificio":
            pasta, pav = ad.SEM_PAVIMENTO, ""
        else:
            return []
        local = _local_do_dado(dado, self._rotulos)
        return [produto_do_detalhe(d, f"{local} › {d.pavimento}" if d.pavimento and not pav else local)
                for d in ad.detalhes_da_pasta(e, pasta, pav)]

    def abrir_editor_da_pasta(self, alvo: Alvo) -> bool:
        """Pedido de 23/11/2026 («editor gráfico de vigas ainda aparece em construção»): a pasta de um tipo de elemento
        (Vigas, Lajes, Pilares, Fundações…) abre o editor de armaduras no primeiro detalhe dela; os outros ficam em
        «Itens da pasta». Sem detalhe, a barra diz como gerar, em vez da aba vazia."""
        item = getattr(self, "_item_da_pasta", None)
        dado = item.data() if item is not None and shiboken6.isValid(item) else None
        chave = alvo.miniatura
        if not (isinstance(dado, tuple) and dado and dado[-1] == chave):
            itens = [self.modelo_arvore.itemFromIndex(i) for i in self.arvore.selectionModel().selectedIndexes()]
            dado = itens[0].data() if itens else dado
        detalhes = []
        if isinstance(dado, tuple) and len(dado) >= 3:
            from estructo.desenho import arvore_detalhes as ad
            e = next((x for x in self.projeto.edificios if x.id == dado[1]), None)
            if e is not None:
                pav = "" if chave in ad.PASTAS_DO_EDIFICIO else (dado[2] if len(dado) > 3 else "")
                detalhes = ad.detalhes_da_pasta(e, chave, pav)
        if not detalhes:
            onde = f" em {alvo.local}" if alvo.local else ""
            self.statusBar().showMessage(f"Nenhum detalhe de {alvo.titulo.lower()}{onde}: Armaduras › Detalhar "
                                         "elementos gera os detalhes", 8000)
            return False
        self.abrir_detalhe(detalhes[0].documento_id)
        if len(detalhes) > 1:
            self.statusBar().showMessage(f"{detalhes[0].nome}: os outros {len(detalhes) - 1} detalhe(s) de "
                                         f"{alvo.titulo.lower()} estão em «Itens da pasta»", 6000)
        return True

    def atualizar_pasta(self) -> None:
        """Refaz a lista de itens da pasta escolhida (P.7i: um detalhe gravado ou apagado aparece na hora)."""
        item = getattr(self, "_item_da_pasta", None)
        if item is None or not shiboken6.isValid(self.itens):
            return
        try:
            dado = item.data()
        except RuntimeError:
            return
        filhos = [item.child(i).data() for i in range(item.rowCount())]
        alvo = alvo_do_item(dado, self._rotulos)
        self.itens.mostrar(self._caminho(item), produtos_da_pasta(dado, self._rotulos, filhos,
                                                                  self._detalhes_da_pasta(dado),
                                                                  self._extras_da_pasta(dado),
                                                                  self._processado(dado)), atual=alvo)

    def _ao_clicar_na_arvore(self, indice) -> None:
        """Clique do usuário numa pasta: a etapa (e a aba) dela vem junto, como a aba do sistema
        ativo no TQS (decisão 2a). Só no clique; trocar de pavimento ou selecionar por código não muda."""
        item = self.modelo_arvore.itemFromIndex(indice)
        destino = etapa_da_pasta(item.data()) if item is not None else None
        if destino is None:
            return
        numero, aba = destino
        if numero != self.etapa_atual:
            self.trocar_etapa(numero)
        if aba is not None:
            for i in range(self.ribbon.count()):
                if self.ribbon.tabText(i) == aba:
                    self.ribbon.setCurrentIndex(i)
                    break

    def abrir_editor_no_modelo(self, alvo: Alvo, modelo: str) -> None:
        """Clique na prévia da planta (Eng. Rodrigo, 29/11/2026: «abrir o modelador em verificação»): abre o modelador
        no pavimento da prévia e põe a janela da planta no modelo de vista pedido."""
        if alvo is not None and alvo.origem and alvo.origem[0] == "pavimento":
            indice = self.barra_topo.pavimento.findData(alvo.origem[2])
            if indice >= 0:
                self.barra_topo.pavimento.setCurrentIndex(indice)   # o modelador abre no pavimento da prévia
        self.abrir_editor(alvo)
        editor = self.abas_centrais.currentWidget()
        if isinstance(editor, EditorEmConstrucao) and "Planta" in editor.janelas:
            editor._trocar_modelo("Planta", modelo)

    def abrir_editor(self, alvo: Alvo) -> None:
        """Duplo clique na vista, botão "Abrir no …" ou duplo clique num item: abre o editor numa
        aba da janela (decisão 1a). Os editores ainda não existem (G05A e G10A): a aba avisa."""
        if self.projeto is None or alvo is None:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return
        if alvo.editor == VISUALIZADOR_GRELHA and alvo.origem:   # PV.1: grelha ELU/ELS do pavimento (janela)
            self.abrir_grelha_do_pavimento(alvo)
            return
        if alvo.editor == DESENHO_GRELHA and alvo.origem:        # GR.1: o desenho da grelha como o do TQS (janela)
            self.abrir_desenho_grelha(alvo)
            return
        if alvo.editor == RELATORIOS:                            # R.1: janela única de relatórios
            self.mostrar_relatorios(alvo.pagina or "inicio")
            return
        if alvo.editor == LISTA_EMISSAO:                         # D.2O.2: janela, não aba
            self.editar_lista_emissao()
            return
        if alvo.editor in (ANOTACOES, COMPATIBILIZACAO):         # D.2O.1: janela, não aba
            self.editar_anotacoes(disciplina_do_alvo(alvo) if alvo.editor == COMPATIBILIZACAO else "",
                                  compatibilizacao=alvo.editor == COMPATIBILIZACAO)
            return
        if alvo.editor in ("Dados do edifício", "Critérios"):   # pastas Dados e Critérios do pavimento
            if alvo.editor == "Critérios":
                self.editar_criterios()
            else:
                itens = [self.modelo_arvore.itemFromIndex(i) for i in self.arvore.selectionModel().selectedIndexes()]
                dado = itens[0].data() if itens else None
                self.editar_edificio(dado[1] if isinstance(dado, tuple) and len(dado) > 1 else None)
            return
        if alvo.editor == EDITOR_ARMADURAS and alvo.ref:                  # P.7i (DOC-16): o detalhe do projeto
            self.abrir_detalhe(alvo.ref)
            return
        if alvo.editor.startswith("Editor gráfico de "):  # pedido de 23/11/2026: sem a aba «em construção»
            self.abrir_editor_da_pasta(alvo)
            return
        if alvo.editor == EDITOR_FOLHAS and self.abrir_folha() is not None:   # P.7c: o editor de folhas
            self.trocar_etapa(alvo.etapa)
            return
        for i in range(1, self.abas_centrais.count()):
            aba = self.abas_centrais.widget(i)
            if isinstance(aba, EditorEmConstrucao) and _mesmo_editor(aba.alvo, alvo):
                self.abas_centrais.setCurrentIndex(i)
                break
        else:
            editor = EditorEmConstrucao(alvo, self.projeto.modelos_vista if self.projeto else None,
                                        self.arranjo_modelador(), self._fonte_3d)
            editor.elementoClicado.connect(self._ao_clicar_elemento)
            editor.areaEscolhida.connect(self._ao_escolher_area)
            self._ligar_menu_do_3d(editor)
            editor.comandoModelo.connect(self.comando_da_barra_3d)
            editor.propriedadesPedidas.connect(self._dois_cliques_no_elemento)            # dois cliques no elemento
            # o editor refaz as janelas: fora do evento de dois cliques da planta que vai ser apagada
            editor.arranjoPedido.connect(lambda a: QTimer.singleShot(0, lambda: self.definir_arranjo(a)))
            editor.abrirEmJanela.connect(self.abrir_vista3d_em_janela)
            editor.pedirEstilos.connect(self.editar_estilos_3d)
            editor.plantaCriada.connect(self._ligar_planta)
            editor.vista3dCriada.connect(self.layers.ligar_3d)
            for vista in editor.vistas3d.values():
                self.layers.ligar_3d(vista)
            for planta in editor.plantas.values():
                self._ligar_planta(planta)
            for vista in list(editor.vistas3d.values()) + list(editor.plantas.values()):
                vista.selecionar(self._selecao_3d)
            local = _edificio_do_local(alvo.local) if alvo.modelador else alvo.local   # um modelador por edifício
            rotulo = f"{'Modelador' if alvo.modelador else alvo.titulo} • {local}" if local else alvo.editor
            indice = self.abas_centrais.addTab(editor, rotulo)
            self.abas_centrais.setTabToolTip(indice, f"{alvo.editor} • {alvo.local}")
            self.abas_centrais.setCurrentIndex(indice)
        self.trocar_etapa(alvo.etapa)
        local = f" ({alvo.local})" if alvo.local else ""
        mensagem = f"{alvo.editor}{local}: em construção"
        self.lista_comandos.addItem(mensagem)   # a própria aba avisa; a barra de estado fica livre

    def abrir_folha(self, edificio_id: str | None = None, folha_id: str | None = None):
        """P.7c: a folha (a do nó selecionado na árvore, se nenhuma for dada) na aba do editor de folhas, uma aba por
        folha. As vistas mudam pelos comandos de domínio, no desfazer da janela. Devolve a aba (None sem folha)."""
        from estructo_ui.folha.vista_folha import AbaFolha
        if self.projeto is None:
            return None
        if folha_id is None:
            itens = [self.modelo_arvore.itemFromIndex(i) for i in self.arvore.selectionModel().selectedIndexes()]
            dado = itens[0].data() if itens else None
            if not (isinstance(dado, tuple) and dado and dado[0] == "folha"):
                return None
            edificio_id, folha_id = dado[1], dado[3]
        edificio = next((e for e in self.projeto.edificios if e.id == edificio_id), None)
        folha = next((f for f in edificio.folhas if f.id == folha_id), None) if edificio is not None else None
        if folha is None:
            return None
        for i in range(1, self.abas_centrais.count()):
            aba = self.abas_centrais.widget(i)
            if isinstance(aba, AbaFolha) and aba.folha_id == folha_id:
                self.abas_centrais.setCurrentIndex(i)
                return aba
        from estructo.desenho import folha as fl
        # GD.13 (14/12/2026): a aba nasce com as caixas dos documentos já contadas (comandos anteriores e as fatias de
        # `_caixas_em_fatias`, enquanto a tela está parada)
        aba = None
        with self._uma_pintura_ao_abrir(lambda: aba), fl.memoria(self.chave_memoria_folhas()):
            aba = self._abrir_folha(edificio, folha, folha_id)
        return aba

    @contextmanager
    def _uma_pintura_ao_abrir(self, aba_da_folha):
        """GD.28 (24/12/2026): a folha pintada uma vez ao abrir. O Qt pedia a pintura da janela no meio da montagem da
        aba, antes de assentar os tamanhos (`LayoutRequest`) e as mudanças da cena, e estes pediam outra: a planta
        inteira duas vezes (até ~70 ms a mais nas fôrmas grandes da OBRA-7). Aqui a área das abas não pinta enquanto a
        aba se monta; o que ficou na fila se resolve antes, e ela pinta no fim, já no lugar.
        GD.30: a pintura só volta na próxima volta do laço de eventos. No Windows o sistema devolve as mudanças de tamanho das
        janelas nativas depois da montagem, e religada na hora a folha pintava antes e depois delas.
        Até lá a área das abas não pinta e um `grab()` da janela sai preto: quem captura chama `processEvents()` antes.
        `aba_da_folha()`: a aba aberta (None se a montagem falhou), lida depois do bloco."""
        from PySide6.QtCore import QCoreApplication, QEvent, QTimer
        abas = self.abas_centrais
        if not abas.updatesEnabled():           # dentro de outra montagem, ou com a pintura ainda por voltar: ela volta por lá
            yield
            return
        abas.setUpdatesEnabled(False)
        montou = False
        try:
            yield
            aba = aba_da_folha()
            if aba is not None:
                for _ in range(2):              # assentar um tamanho pode pedir outro
                    QCoreApplication.sendPostedEvents(None, QEvent.Type.PolishRequest)
                    QCoreApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)
                QCoreApplication.sendPostedEvents(aba.vista.cena, QEvent.Type.MetaCall)
                montou = True
        finally:
            if montou:
                QTimer.singleShot(0, abas, lambda: abas.setUpdatesEnabled(True))
            else:                               # nada a mostrar, ou a montagem falhou: a tela volta já
                abas.setUpdatesEnabled(True)

    def _abrir_folha(self, edificio, folha, folha_id):
        from estructo_ui.folha.vista_folha import AbaFolha
        registro: list = []          # 26/11/2026: o que esta aba fez (pilha, ação), para «Descartar»

        def no_topo():
            pilha = self.pilha_desfazer
            return pilha.command(pilha.index() - 1) if pilha.index() else None

        def executar(diferenca, registro=registro):
            antes = no_topo()
            ok = self._executar_dominio(diferenca)
            if ok and (acao := no_topo()) is not antes:      # sem mudança, a do topo é outra, de antes
                registro.append((self.pilha_desfazer, acao))
            return ok
        aba = AbaFolha(self.projeto, edificio, folha_id, executar,
                       atualizar=lambda fid, data, e=edificio: self.atualizar_detalhamento_da_folha(e, fid, data),
                       salvar=lambda fid, e=edificio: self.salvar_folha(e, fid),
                       criar_folhas=lambda folhas, e=edificio: self.criar_folhas_de_continuacao(e, folhas),
                       sair_e_salvar=self.sair_e_salvar_folha,
                       escolher_detalhe=lambda e=edificio: self.escolher_detalhe_tipico(e),
                       alterar_criterios=self.alterar_criterios_pranchas,
                       caminho_espacamentos=self.caminho_espacamentos_folha(),
                       editar_carimbo=lambda fid, manuais, e=edificio: self.editar_carimbo_da_folha(e, fid, manuais))
        aba.registro = registro
        # SF.1: «Atualizar folha» na faixa âmbar da folha desatualizada
        aba.atualizar_folha = lambda fid, e=edificio: bool(self.atualizar_folhas(e, [fid]))
        from estructo.desenho import locacao_estacas as le
        aba.refazer_planta = lambda doc, n, e=edificio: self.planta_para_folha(
            e, doc.pavimento_id, n, le.locacao_do_documento(e, doc.id))[0]
        from estructo.desenho.planta_folha import fator_largura as plf_fator
        # 07/12/2026: com `fator`, o corte refeito mais fino (sem ele, a largura guardada no documento)
        aba.refazer_corte = lambda doc, n, fator=None, e=edificio: self.corte_para_folha(
            e, doc.pavimento_id, n, plf_fator(doc) if fator is None else fator)
        aba.refazer_metalica = lambda doc, n, e=edificio: self._escala_metalica_na_folha(e, doc, n)
        aba.vista.abrirDocumento.connect(lambda doc_id, e=edificio: self.abrir_documento_do_projeto(e, doc_id))
        aba.vista.selecaoMudou.connect(lambda *_, a=aba: self.propriedades_da_folha(a))
        aba.vista.folhaMudou.connect(lambda *_, a=aba: self.propriedades_da_folha(a))
        indice = self.abas_centrais.addTab(aba, self.texto_aba_folha(edificio, folha))
        aba.vista.folhaMudou.connect(lambda *_, a=aba, e=edificio: self._renomear_aba_folha(a, e))
        self.abas_centrais.setTabToolTip(indice, f"{EDITOR_FOLHAS} • {folha.formato} • {folha.status}")
        self.abas_centrais.setCurrentIndex(indice)
        return aba

    def texto_aba_folha(self, edificio, folha) -> str:
        """07/12/2026 (pedido do Eng. Rodrigo: número e código claros): «Folha 05 • EST-PE-TER-05 • título»."""
        from estructo.desenho.carimbo import codigo_da_folha, numero_da_folha
        n, _total = numero_da_folha(edificio, folha)
        try:
            codigo = codigo_da_folha(edificio, folha, self.projeto.criterios_pranchas, projeto=self.projeto)
        except Exception:  # noqa: BLE001 (modelo de código inválido nos critérios: a aba sai sem ele)
            codigo = ""
        return " • ".join(x for x in (f"Folha {n:02d}", codigo, folha.titulo or "(sem título)") if x)

    def _renomear_aba_folha(self, aba, edificio) -> None:
        folha = aba.vista.folha
        i = self.abas_centrais.indexOf(aba)
        if folha is not None and i >= 0:
            self.abas_centrais.setTabText(i, self.texto_aba_folha(edificio, folha))

    def caminho_espacamentos_folha(self):
        """Pedido de 25/11/2026: as predefinições de espaçamento da folha ficam na pasta das bibliotecas (com os
        detalhes típicos), para valerem em qualquer projeto."""
        from estructo.desenho import espacamentos_folha as ef
        return self.caminho_detalhes_tipicos().parent / ef.NOME_ARQUIVO

    def alterar_criterios_pranchas(self, criterios) -> bool:
        """Os critérios de pranchas novos, com desfazer (os espaçamentos mudados na barra da folha)."""
        from estructo_ui.janelas.criterios_pranchas import SubstituirCriteriosPranchas
        self._configurar(SubstituirCriteriosPranchas(self.projeto, criterios))
        return True

    def escolher_detalhe_tipico(self, edificio=None):
        """Pedido de 25/11/2026: a biblioteca de detalhes típicos do escritório para a folha (gancho dos testes);
        devolve a lista dos escolhidos (vazia se nada). 01/12/2026: com os detalhes BIM salvos no modelo numa
        categoria especial."""
        import base64

        from estructo.desenho import detalhe3d_folha as d3
        from estructo.desenho import perspectivas_folha as pf
        from estructo_ui.janelas.detalhes_tipicos import JanelaDetalhesTipicos
        do_modelo = d3.como_detalhes_tipicos(edificio) if edificio is not None else []
        imagens = {}
        for d in (d3.detalhes_bim(edificio) if edificio is not None else []):
            figs = pf.figuras(d)
            if figs and figs[0].imagem:
                imagens[d.id] = base64.b64decode(figs[0].imagem)
        editar_bim = None
        if edificio is not None:            # 05/12/2026: «Editar…» reabre o detalhe BIM salvo na janela 3D
            from PySide6.QtCore import QTimer
            editar_bim = lambda i, e=edificio: QTimer.singleShot(0, lambda: self.reabrir_detalhe_3d(e, i))  # noqa: E731
        janela = JanelaDetalhesTipicos(self.caminho_detalhes_tipicos(), None, pode_inserir=True, parent=self,
                                       varios=True, do_modelo=do_modelo, imagens_do_modelo=imagens,
                                       editar_bim=editar_bim)
        janela.exec()
        return janela.escolhidos

    def sair_e_salvar_folha(self, aba) -> bool:
        """«Sair» da folha (pedido de 26/11/2026 22h56 Cuiabá, que juntou «Salvar folha» e «Sair e salvar»): fecha a
        aba; com alterações pergunta antes (`_pode_fechar_folha`). Cancelado, a folha continua aberta."""
        indice = self.abas_centrais.indexOf(aba)
        if indice <= 0 or not self._pode_fechar_folha(aba):
            return False
        self._remover_aba(indice)
        return True

    def _pode_fechar_folha(self, aba) -> bool:
        """Sem nada a salvar, fecha. Salvar: sem conflitos, a folha em edição com desenhos passa a aguardar emissão e
        o projeto é gravado (pede o arquivo se for o primeiro; cancelado, não fecha). Descartar: desfaz o que a aba
        fez e fecha. Cancelar: fica."""
        from estructo.modelo.emissao import EM_EDICAO
        if not aba.precisa_salvar():
            return True
        resposta = aba.perguntar_sair()
        if resposta == "descartar":
            ficam = aba.alteracoes_feitas() - aba.descartar_alteracoes()
            if ficam:
                self.statusBar().showMessage(f"{ficam} alteração(ões) da folha não foram desfeitas: há ações de fora dela depois. "
                                             "Use Ctrl+Z para voltar.", 10000)
            return True
        if resposta != "salvar" or not aba._sem_conflitos("salvar"):
            return False
        folha = aba.vista.folha
        if folha is not None and folha.status == EM_EDICAO and aba.vista.vistas():
            self.salvar_folha(aba.vista.edificio, folha.id)
        if not self.salvar_projeto():
            return False
        aba.registro = []
        return True

    def propriedades_da_folha(self, aba) -> None:
        """Pedido de 14/11/2026: com a aba da folha à frente e nenhuma vista escolhida, o painel Propriedades mostra a
        folha (formato, carimbo, pavimentos, elementos detalhados) e, embaixo, a marcação vermelha de atualizar."""
        if self.abas_centrais.currentWidget() is not aba:
            return
        folha = aba.vista.folha
        if folha is None:
            self.inspector.limpar()
            return
        v = next((x for x in aba.vista.vistas() if x.id == aba.vista.selecionada), None)
        if v is not None:
            self.inspector.limpar(v.nome or "Vista", f"Vista na escala 1:{v.escala}. Arraste para mover, Delete apaga, "
                                  "duplo clique abre o detalhe. Clique fora das vistas para ver a folha.")
            return
        aba.propriedades.atualizar()
        self.inspector.mostrar_painel(f"Folha {folha.titulo or '(sem título)'}", aba.propriedades,
                                      aba.propriedades.sinal)

    def salvar_folha(self, edificio, folha_id: str) -> bool:
        """P.7k (DOC-18): a folha montada passa a «aguardando emissão», numa alteração da lista de emissão (desfazer)."""
        import copy

        from estructo.modelo.emissao import salvar_folha
        from estructo_ui.janelas.emissao import SubstituirFolhas
        folhas = copy.deepcopy(edificio.folhas)
        folha = next((f for f in folhas if f.id == folha_id), None)
        if folha is None or not salvar_folha(folha):
            return False
        self._configurar(SubstituirFolhas(self.projeto, edificio, folhas, f"Salvar folha {folha.titulo}"))
        self.statusBar().showMessage(f"{folha.titulo}: aguardando emissão", 5000)
        return True

    def editar_carimbo_da_folha(self, edificio, folha_id: str, manuais: dict) -> bool:
        """CB.1 (19/12/2026): os dados do carimbo editados à mão na folha, numa alteração da lista de emissão
        (desfazer); `manuais` = {campo: texto}, vazio = carimbo todo automático."""
        from estructo.desenho import carimbo as cb
        from estructo_ui.janelas.emissao import SubstituirFolhas
        try:
            folhas = cb.editar_carimbo(edificio.folhas, folha_id, manuais)
        except ValueError as erro:
            self.statusBar().showMessage(str(erro), 5000)
            return False
        folha = next(f for f in folhas if f.id == folha_id)
        self._configurar(SubstituirFolhas(self.projeto, edificio, folhas, f"Editar carimbo {folha.titulo}"))
        n = len(manuais)
        self.statusBar().showMessage(f"{folha.titulo}: carimbo com {n} campo(s) escrito(s) à mão" if n
                                     else f"{folha.titulo}: carimbo todo automático", 5000)
        return True

    def atualizar_detalhamento_da_folha(self, edificio, folha_id: str, data: str) -> bool:
        """P.7g (DOC-21): a revisão seguinte da folha, com a descrição das alterações, numa alteração da lista de
        emissão (como a janela da lista de emissão grava)."""
        import copy

        from estructo.modelo.emissao import atualizar_detalhamento
        from estructo_ui.janelas.emissao import SubstituirFolhas
        folhas = copy.deepcopy(edificio.folhas)
        folha = next((f for f in folhas if f.id == folha_id), None)
        if folha is None:
            return False
        try:
            revisao = atualizar_detalhamento(folha, data)
        except ValueError as erro:
            self.statusBar().showMessage(str(erro), 5000)
            return False
        self._configurar(SubstituirFolhas(self.projeto, edificio, folhas, f"Atualizar detalhamento {folha.titulo}"))
        self.statusBar().showMessage(f"{folha.titulo}: {revisao.rotulo} aguardando emissão ({revisao.descricao})", 6000)
        return True

    def abrir_detalhe(self, documento_id: str):
        """P.7i (DOC-16): duplo clique no detalhe da árvore abre o editor de armaduras dele. O detalhe feito por uma
        aplicação (sapata, viga alavanca) abre na janela da aplicação, com «Gravar no projeto»; o desenhado à mão, no
        editor gráfico do documento (OK grava). O editor completo de cada elemento, com Verificar, é a P.7j."""
        if self.projeto is None:
            return None
        e = next((x for x in self.projeto.edificios if any(d.id == documento_id for d in x.documentos)), None)
        if e is None:
            return None
        # pedido do Eng. Rodrigo (23/11/2026): sapata, viga alavanca, bloco e muro também no editor de armaduras comum
        # (as janelas antigas das aplicações ficam só para criar o detalhe que ainda não existe no projeto)
        return self.abrir_documento_do_projeto(e, documento_id)

    def _detalhe_gravado(self, e, tipo: str, elemento) -> str | None:
        """O id do detalhe gravado no projeto do elemento (`tipo` da aplicação e o nome dele), ou None."""
        nome = getattr(elemento, "nome", None)
        for d in (e.documentos if e is not None else ()):
            a = d.aplicacao if isinstance(d.aplicacao, dict) else {}
            if a.get("tipo") == tipo and (d.nome == nome or (a.get("dados") or {}).get("nome") == nome):
                return d.id
        return None

    def gravar_detalhe_no_projeto(self, doc) -> str:
        """P.7i: grava o detalhe da aplicação no projeto: o mesmo documento (pelo id) é alterado; um novo entra no
        edifício do pavimento de trabalho, com esse pavimento (D-262). Devolve a mensagem ("" se não gravou)."""
        import copy

        from estructo.desenho import folha as fl
        from estructo.modelo import comandos as cm
        if self.projeto is None or not self.projeto.edificios:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return ""
        dados = doc.aplicacao.get("dados") if isinstance(doc.aplicacao, dict) else None
        nome = dados.get("nome") if isinstance(dados, dict) else None
        if isinstance(nome, str) and nome.strip() and nome != doc.nome:     # o nome do elemento é o do detalhe
            doc = copy.copy(doc)
            doc.nome = nome.strip()
        e = next((x for x in self.projeto.edificios if any(d.id == doc.id for d in x.documentos)), None)
        if e is not None:
            atual = next(d for d in e.documentos if d.id == doc.id)
            campos = {c: copy.deepcopy(getattr(doc, c)) for c in ("nome", "escala", "niveis", "objetos", "aplicacao")
                      if getattr(doc, c) != getattr(atual, c)}
            if not campos:
                return f"{doc.nome}: nada mudou"
            from estructo.desenho import verificacao as vf
            aviso = vf.aviso_de_reedicao(e, doc.id)              # P.7j (DOC-22): verificado ou já emitido
            if aviso and not self._confirmar_reedicao(doc.nome, aviso):
                return ""
            ok = self._executar_dominio(vf.alterar_detalhe(e, doc.id, **campos))
            mensagem = f"{doc.nome} atualizado no projeto" if ok else ""
        else:
            e = self._edificio_de_trabalho() or self.projeto.edificios[0]
            novo = copy.deepcopy(doc)
            novo.pavimento_id = self.pavimento_atual if any(p.id == self.pavimento_atual for p in e.pavimentos) else ""
            # P.15a (D-391): o detalhe ajustado na janela da aplicação é trabalho do engenheiro: «Editada», para o
            # Detalhar elementos não o refazer com os dados iniciais
            from estructo.desenho import verificacao as vf
            novo.verificacao = vf.EDITADA
            try:
                ok = self._executar_dominio(fl.documento_no_projeto(e, novo))
            except cm.ComandoRecusado as recusa:
                self.statusBar().showMessage(str(recusa), 5000)
                return ""
            mensagem = f"{doc.nome} gravado no projeto ({e.nome})" if ok else ""
        if mensagem:
            self.statusBar().showMessage(mensagem, 5000)
            self.atualizar_pasta()
        return mensagem

    def perguntar_tipos_detalhar(self) -> tuple | None:
        """P.15a: quais elementos detalhar (todos marcados); None = cancelou."""
        from PySide6.QtWidgets import QDialogButtonBox

        from estructo.aplicacoes import detalhar as dtl
        caixa = QDialog(self)
        caixa.setWindowTitle("Detalhar elementos")
        coluna = QVBoxLayout(caixa)
        coluna.addWidget(QLabel("Gerar os detalhes de armação do edifício pelas aplicações. O detalhe editado ou "
                                "verificado não é sobrescrito."))
        marcas = {}
        for t in dtl.TIPOS:
            if t == "pecas":                         # PRE.4: só geometria; sai no «Gerar detalhamento»
                continue
            marcas[t] = QCheckBox(dtl.ROTULOS[t])
            marcas[t].setChecked(True)
            coluna.addWidget(marcas[t])
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(caixa.accept)
        botoes.rejected.connect(caixa.reject)
        coluna.addWidget(botoes)
        if not caixa.exec():
            return None
        return tuple(t for t, m in marcas.items() if m.isChecked())

    def detalhar_elementos(self, tipos=None, pavimentos=None):
        """P.15a: os detalhes dos elementos do edifício de trabalho pelas aplicações, num comando de domínio (um
        desfazer); devolve o `detalhar.Resultado` (None sem projeto ou cancelado). `pavimentos` (ids, R.16): só os
        detalhes dessas plantas."""
        from estructo.aplicacoes import detalhar as dtl
        if self.projeto is None or not self.projeto.edificios:
            self.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        if tipos is None:
            tipos = self.perguntar_tipos_detalhar()
            if not tipos:
                return None
        e = self._edificio_de_trabalho() or self.projeto.edificios[0]
        from estructo_ui.janelas import em_segundo_plano
        grelhas = self._grelhas_do_global(e)       # R.16: as do último global, se o modelo não mudou; senão, resolve

        def detalhar():
            # IU.F20 (06/12/2026): numa linha própria, com a janela de andamento (vigia de 05/12: 4 s de tela parada
            # no arranjo dos textos dos pilares)
            return em_segundo_plano.executar(
                lambda: dtl.detalhar(self.projeto, e, tipos, pilares=self.processamentos_pilares.get(e.id),
                                     sapatas=self.processamentos_sapatas.get(e.id),
                                     blocos=self.processamentos_blocos.get(e.id),
                                     radiers=self.processamentos_radier.get(e.id), grelhas=grelhas,
                                     pavimentos=pavimentos),
                "Detalhando os elementos…", self, titulo="Detalhar elementos")
        try:
            res = detalhar()
        except ValueError as erro:
            self.statusBar().showMessage(f"Detalhar elementos: {erro}", 8000)
            return None
        if self.perguntar_forma_tqs(e, res):          # T.9: mantida a armadura do TQS na fôrma nova, detalha de novo
            res = detalhar()
        if res.refeitos_emitidos:                 # P.15b (D-391): refazer em folha emitida pede confirmação
            nomes = ", ".join(res.refeitos_emitidos.values())
            if not self.confirmar_detalhar(f"O cálculo mudou {nomes}, que já está(ão) em folha emitida. Refazer? A "
                                           "folha passa a «Atualizar detalhamento». Não: o detalhe fica como está, "
                                           "marcado ⚠."):
                res = dtl.sem_refazer(res, list(res.refeitos_emitidos))
        if not res.diferenca.vazia and not self._executar_dominio(res.diferenca):
            return None
        self.statusBar().showMessage(f"Detalhar elementos: {res.resumo()}", 15000)
        self.atualizar_pasta()
        self.redesenhar_folhas()
        return res

    def _plantas_de_textos_rapidos(self, e, pavimentos=None, documento_ids=None) -> list:
        from estructo.aplicacoes import detalhar as dtl
        from estructo.desenho import verificacao as vf
        return [d for d in dtl.plantas_de_lajes_rapidas(e) if d.verificacao == vf.GERADA
                and (pavimentos is None or d.pavimento_id in pavimentos)
                and (documento_ids is None or d.id in documento_ids)]

    def _processos_dos_textos(self, grelhas) -> int:
        from estructo import execucao_global as eg
        return eg.processos_disponiveis(int(getattr(self.preferencias, "processos_global", 0) or 0)) if grelhas else 1

    def encomendar_textos_lajes(self, edificio, pavimentos=None, grelhas=None):
        """GD.10 (14/12/2026): os processos do `otimizar_textos_lajes` já com as plantas encomendadas, para quem chama
        fazer outra coisa na linha da tela enquanto eles trabalham (sem mudar o edifício); passar o resultado ao
        `otimizar_textos_lajes(encomendados=)`, que os fecha. None sem plantas a otimizar."""
        from estructo.aplicacoes import detalhar as dtl
        plantas = self._plantas_de_textos_rapidos(edificio, pavimentos)
        if self.projeto is None or not plantas:
            return None
        return dtl.encomendar_textos(self.projeto, edificio, {d.id for d in plantas}, grelhas,
                                     self._processos_dos_textos(grelhas))

    def otimizar_textos_lajes(self, edificio=None, pavimentos=None, documento_ids=None, grelhas=None, enquanto=None,
                              encomendados=None):
        """PG.34 (Eng. Rodrigo, 11/12/2026: «a otimização desses textos ocorre ao gerar o detalhamento (botão de
        emissão)», «ou se o usuário ajustar manualmente»): as plantas de lajes que o processamento global gerou sem o
        arranjo fino dos textos refeitas com ele, sem perguntar, num comando de domínio (um desfazer). Chamado pelo
        «Gerar detalhamento» (`pavimentos`) e pelo «Emitir» (`documento_ids`); a planta editada à mão fica como está.
        Devolve o `detalhar.Resultado` (None sem plantas rápidas). `grelhas` (GD.5): as do último global, se o modelo
        não mudou depois dele (None: cada pavimento resolve a sua). `enquanto()` (GD.8): conta que não muda o modelo,
        feita enquanto os processos refazem as plantas (sem plantas rápidas, não é chamada). `encomendados` (GD.10): os
        de `encomendar_textos_lajes`, com o edifício igual ao de quando foram encomendados."""
        from estructo.aplicacoes import detalhar as dtl
        if self.projeto is None or not self.projeto.edificios:
            if encomendados is not None:
                encomendados.close()
            return None
        e = edificio or self._edificio_de_trabalho() or self.projeto.edificios[0]
        plantas = self._plantas_de_textos_rapidos(e, pavimentos, documento_ids)
        if not plantas:
            if encomendados is not None:
                encomendados.close()
            return None
        ids = {d.id for d in plantas}
        # GD.6: com as grelhas do global, os pavimentos em paralelo, nos processos das Configurações (como o global)
        processos = self._processos_dos_textos(grelhas)
        from estructo_ui.janelas import em_segundo_plano
        res = em_segundo_plano.executar(
            lambda aviso: dtl.otimizar_textos_lajes(self.projeto, e, ids, aviso=aviso, grelhas=grelhas,
                                                    processos=processos, enquanto=enquanto,
                                                    encomendados=encomendados),
            "Otimizando os textos das lajes…", self, titulo="Otimizar textos das lajes", com_aviso=True)
        if not res.diferenca.vazia and not self._executar_dominio(res.diferenca):
            return None
        self.statusBar().showMessage(f"Textos das lajes otimizados: {len(res.refeitos)} planta(s)", 10000)
        self.atualizar_pasta()
        return res

    def confirmar_detalhar(self, texto: str) -> bool:
        return QMessageBox.question(self, "Detalhar elementos", texto) == QMessageBox.StandardButton.Yes

    def perguntar_forma_tqs(self, edificio, res) -> bool:
        """T.9 (PLANEJAMENTO 13.8, R15): detalhe com armadura do TQS cuja fôrma mudou depois da importação. O Estructo
        não refaz sozinho: pergunta. Sim = «Manter a armadura do TQS na fôrma nova» (`confirmar_forma_tqs`; quem chama
        detalha de novo); Não = o detalhe fica como está, marcado ⚠. Devolve se confirmou."""
        if not res.forma_tqs_alterada:
            return False
        nomes = ", ".join(res.forma_tqs_alterada.values())
        if not self.confirmar_detalhar(
                f"A fôrma de {nomes} mudou depois da importação do TQS, e a armadura importada foi desenhada para a "
                "fôrma antiga. Manter a armadura do TQS na fôrma nova? Sim: as posições do TQS vão para a fôrma nova "
                "(confira o detalhe). Não: o detalhe fica como está, marcado ⚠; no editor, «Liberar armadura do TQS» "
                "volta o elemento ao cálculo do Estructo."):
            return False
        existentes = {d.id for d in edificio.documentos}
        return self.confirmar_forma_tqs(edificio, [i for i in res.forma_tqs_alterada if i in existentes]
                                        + list(res.pendentes_tqs))

    def confirmar_forma_tqs(self, edificio, documento_ids) -> bool:
        """T.9: grava a fôrma de agora como a da armadura do TQS dos detalhes (`tqs.forma_importada.confirmar`): os
        elementos pelo comando de domínio, as lajes do pavimento com desfazer, como o «Liberar armadura do TQS»."""
        from estructo.tqs import forma_importada as fi
        dif, lajes = fi.confirmar(edificio, documento_ids)
        if not lajes:
            return dif.vazia or self._executar_dominio(dif)
        self.pilha_desfazer.beginMacro("Manter a armadura do TQS na fôrma nova")      # um Ctrl+Z desfaz tudo
        try:
            if not dif.vazia and not self._executar_dominio(dif):
                return False
            from estructo_ui.desfazer import AlterarValor
            for pav, valor in lajes:
                def escrever(v, pav=pav):
                    pav.armadura_lajes_tqs = v
                self.pilha_desfazer.push(AlterarValor(f"Manter a armadura do TQS na fôrma nova ({pav.nome})",
                                                      f"lajes_tqs:{pav.id}", lambda pav=pav: dict(pav.armadura_lajes_tqs),
                                                      escrever, valor))
        finally:
            self.pilha_desfazer.endMacro()
        return True

    def _edificio_do_documento(self, documento_id: str):
        return next((x for x in (self.projeto.edificios if self.projeto else [])
                     if any(d.id == documento_id for d in x.documentos)), None)

    def voltar_desenho_para_folha(self, documento_id: str) -> bool:
        """Botão direito no desenho fora do projeto (⛔), pedido de 25/11/2026: volta para a folha de onde saiu, que se
        reorganiza na ordem da numeração (`folha.voltar_para_folha`), e a folha abre."""
        from estructo.desenho import folha as fl
        from estructo.modelo import comandos as cm
        e = self._edificio_do_documento(documento_id)
        if e is None:
            return False
        try:
            dif = fl.voltar_para_folha(e, documento_id, self.projeto.criterios_pranchas)
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não voltou para a folha: {recusa}", 8000)
            return False
        if not self._executar_dominio(dif):
            return False
        folha_id = next(x.objeto.folha_id for x in dif.criados if x.tipo == "VistaFolha")
        self.abrir_folha(e.id, folha_id)
        self.statusBar().showMessage(dif.descricao, 5000)
        return True

    def por_desenho_em_folha_nova(self, documento_id: str):
        """Botão direito no desenho fora do projeto (⛔), pedido de 25/11/2026: cria a folha no formato preferido do
        tipo e com o nome padrão (Nomenclatura das folhas), põe o desenho nela e abre. Devolve a folha (None se não)."""
        from estructo.desenho import folha as fl
        from estructo.modelo import comandos as cm
        from estructo_ui.janelas.emissao import SubstituirFolhas
        e = self._edificio_do_documento(documento_id)
        if e is None:
            return None
        criterios = self.projeto.criterios_pranchas
        folha = fl.folha_nova_para(e, documento_id, criterios)
        e.folhas.append(folha)                         # a vista precisa da folha para achar o lugar
        try:
            dif = fl.inserir_vista(e, folha.id, documento_id, criterios=criterios)
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Não coube numa folha nova: {recusa}", 8000)
            return None
        finally:
            e.folhas.remove(folha)
        self._configurar(SubstituirFolhas(self.projeto, e, e.folhas + [folha], f"Criar folha {folha.titulo}"))
        if not self._executar_dominio(dif):
            return None
        self.abrir_folha(e.id, folha.id)
        self.statusBar().showMessage(f"Folha {folha.titulo} ({folha.formato}) criada com o desenho", 6000)
        return folha

    def refazer_detalhe_pelo_calculo(self, documento_id: str) -> bool:
        """P.15b (D-391): o detalhe volta ao cálculo de agora («Gerada», sem a marca); a edição se perde, por isso
        confirma; em folha emitida, a folha passa a «Atualizar detalhamento»."""
        from estructo.aplicacoes import detalhar as dtl
        from estructo.desenho import verificacao as vf
        from estructo.modelo import comandos as cm
        e = next((x for x in (self.projeto.edificios if self.projeto else [])
                  if any(d.id == documento_id for d in x.documentos)), None)
        if e is None:
            return False
        doc = next(d for d in e.documentos if d.id == documento_id)
        from estructo.tqs.forma_importada import forma_mudou
        if forma_mudou(e, doc):                 # T.9 (R15): a armadura do TQS só vai para a fôrma nova confirmada
            if not self.confirmar_detalhar(
                    f"A fôrma de {doc.nome} mudou depois da importação do TQS. Manter a armadura do TQS na fôrma nova "
                    "e refazer o detalhe com ela? Não: nada muda; «Liberar armadura do TQS» volta ao cálculo do "
                    "Estructo.") or not self.confirmar_forma_tqs(e, [doc.id]):
                return False
        from estructo_ui.janelas import em_segundo_plano
        try:                    # RR.10: as grelhas do último global, com o modelo igual ao do fim dele (D-16)
            grelhas = self._grelhas_do_global(e)
        except Exception:       # noqa: BLE001 (sem elas, o pavimento resolve a sua, como antes)
            grelhas = None
        try:      # a grelha do pavimento leva segundos: fora da linha da interface (revisão do editor, 27/11/2026)
            dif = em_segundo_plano.executar(lambda: dtl.refazer_pelo_calculo(self.projeto, e, documento_id,
                                                                             grelhas=grelhas),
                                            f"Refazendo {doc.nome} pelo cálculo…", QApplication.activeWindow() or self)
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Refazer pelo cálculo: {recusa}", 8000)
            return False
        reaplicar = getattr(self, "_reaplicar", None)
        if reaplicar is not None and reaplicar[0] == documento_id:      # ação no modelo feita do editor (27/11/2026)
            from estructo.aplicacoes import reaplicar_edicao as ra
            depois = dif.alterados[0].depois
            try:
                r = ra.reaplicar(reaplicar[1], reaplicar[2], depois)
            except Exception as erro:   # noqa: BLE001 (o detalhe refeito entra mesmo assim; a edição vira aviso)
                self._avisos_reaplicacao = [f"{doc.nome}: edição à mão não reaplicada ({type(erro).__name__}: {erro})"]
            else:
                depois.objetos, depois.niveis, depois.escala = r.objetos, r.niveis, r.escala
                if r.editado:
                    depois.verificacao = vf.EDITADA
                self._avisos_reaplicacao = [f"{doc.nome}: {a}" for a in r.avisos]
        texto = f"Refazer {doc.nome} pelo cálculo de agora? A edição feita no detalhe se perde."
        if vf.folhas_emitidas_com(e, documento_id):
            texto += " Ele está em folha emitida: a folha passa a «Atualizar detalhamento»."
        if getattr(self, "_refazer_sem_perguntar", False):     # edição feita no editor (24/11/2026): sem pergunta
            if not self._executar_dominio(dif):
                return False
        elif not self.confirmar_detalhar(texto) or not self._executar_dominio(dif):
            return False
        self.statusBar().showMessage(f"{doc.nome} refeito pelo cálculo", 5000)
        self.atualizar_pasta()
        self.redesenhar_folhas()
        return True

    def perguntar_tipo_estribo(self, nome: str, atual: str) -> str | None:
        from PySide6.QtWidgets import QInputDialog
        from estructo.modelo.elementos import TIPOS_ESTRIBO_VIGA
        t, ok = QInputDialog.getItem(self, "Tipo de estribo", f"Estribos de {nome}:", list(TIPOS_ESTRIBO_VIGA),
                                     TIPOS_ESTRIBO_VIGA.index(atual) if atual in TIPOS_ESTRIBO_VIGA else 0, False)
        return t if ok else None

    def escolher_tipo_estribo(self, documento_id: str) -> bool:
        """D-413 (pedido do Eng. Rodrigo, 18/11/2026): no detalhe da viga, o tipo do estribo (Automático, Normal,
        Fechado, Aberto, Em C) fica na viga (`Viga.tipo_estribo`, comando `alterar`) e o detalhe é refeito pelo cálculo."""
        e = next((x for x in (self.projeto.edificios if self.projeto else [])
                  if any(d.id == documento_id for d in x.documentos)), None)
        if e is None:
            return False
        doc = next(d for d in e.documentos if d.id == documento_id)
        viga_id = (doc.aplicacao or {}).get("viga_id") if isinstance(doc.aplicacao, dict) else None
        viga = next((v for p in e.pavimentos for v in p.vigas if v.id == viga_id), None)
        if viga is None:
            self.statusBar().showMessage("Tipo de estribo: o detalhe não é de uma viga do modelo", 8000)
            return False
        t = self.perguntar_tipo_estribo(viga.nome, viga.tipo_estribo)
        if t is None or t == viga.tipo_estribo:
            return False
        return self.aplicar_tipo_estribo(e, viga, documento_id, t)

    def aplicar_tipo_estribo(self, edificio, viga, documento_id: str, tipo: str) -> bool:
        """Grava o tipo na viga (comando `alterar`) e refaz o detalhe pelo cálculo (D-413)."""
        from estructo.modelo import comandos as cm
        if not self._executar_dominio(cm.alterar(edificio, viga.id, tipo_estribo=tipo)):
            return False
        return self.refazer_detalhe_pelo_calculo(documento_id)

    def _escala_metalica_na_folha(self, edificio, doc, n: int):
        """MET.28b: a diferença da troca de escala na folha, com o aviso do detalhe verificado ou emitido (DOC-22); None se foi recusada."""
        from estructo.aplicacoes import ligacoes_verificadas as lv
        from estructo.desenho import verificacao as vf
        aviso = vf.aviso_de_reedicao(edificio, doc.id)
        if aviso and not self._confirmar_reedicao(doc.nome, aviso):
            return None
        return self._metalica_na_escala(lambda ms, criterios: ms.trocar(edificio, criterios, doc.id, n, self.projeto.criterios_pranchas,
                                                                           lv.chave_do_modelo(self.projeto, edificio)), doc.nome)

    def _metalica_na_escala(self, fazer, nome: str):
        """MET.28b: `fazer(metalica_escala, critérios)` fora da linha da interface (monta a estrutura inteira); None, com o motivo na barra de
        estado, quando a escala é recusada."""
        from estructo.aplicacoes import metalica_escala as ms
        from estructo.modelo import comandos as cm
        from estructo_ui.janelas import em_segundo_plano
        criterios = tuple(self.projeto.criterios or ())
        try:
            return em_segundo_plano.executar(lambda: fazer(ms, criterios), f"Refazendo {nome} na escala nova…", QApplication.activeWindow() or self,
                                             "Escala do detalhe")
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(str(recusa), 8000)
            return None

    def _refeito_na_escala(self, edificio, doc, n: int):
        """Para a caixa de escala do editor; None: não é desenho metálico com escala ou já foi editado."""
        from estructo.aplicacoes import ligacoes_verificadas as lv
        from estructo.aplicacoes import metalica_escala as ms
        from estructo.desenho import verificacao as vf
        if doc.verificacao != vf.GERADA or not ms.tem_escala(doc):
            return None
        return self._metalica_na_escala(lambda ms, criterios: ms.na_escala(edificio, criterios, doc, n, lv.chave_do_modelo(self.projeto, edificio)), doc.nome)

    def _gravar_edicao(self, edificio, janela, doc, campos) -> None:
        """A edição do editor no projeto, com a escala nova nas vistas das folhas. O desenho metálico só refeito noutra escala continua «Gerada»."""
        from estructo.aplicacoes import ligacoes_verificadas as lv
        from estructo.aplicacoes import metalica_escala as ms
        from estructo.desenho import verificacao as vf
        refeito = janela.so_a_escala() if ms.tem_escala(doc) else None
        if refeito is not None and not set(campos) - {"objetos", "escala", "aplicacao", "verificacao"}:
            outros = {k: v for k, v in campos.items() if k == "verificacao"}
            self._executar_dominio(ms.diferenca(edificio, doc, refeito, self.projeto.criterios_pranchas, **outros))
            return
        if {"escala", "aplicacao"} & set(campos) and ms.tem_escala(doc):
            dif = self._metalica_na_escala(lambda ms, criterios: ms.editada(edificio, criterios, doc, campos, self.projeto.criterios_pranchas,
                                                                              lv.chave_do_modelo(self.projeto, edificio)), doc.nome)
            if dif is not None:
                self._executar_dominio(dif)
            return
        escala_antes = doc.escala
        self._executar_dominio(vf.alterar_detalhe(edificio, doc.id, **campos))
        if "escala" in campos:                      # a escala do detalhe vai para a prancha (23/11/2026 19h26)
            self._escala_nas_vistas(edificio, doc.id, escala_antes, int(campos["escala"]))

    def _escala_nas_vistas(self, edificio, documento_id: str, antes: int, depois: int) -> None:
        """As vistas do detalhe nas folhas que estavam na escala do documento passam para a escala nova (a vista com
        escala própria, trocada na folha, fica como está)."""
        from estructo.desenho import folha as fo
        for v in [v for v in edificio.vistas_folha if v.documento_id == documento_id and int(v.escala) == int(antes)]:
            self._executar_dominio(fo.alterar_vista(edificio, v.id, escala=int(depois)))

    def detalhe_3d_para_folha(self, edificio, documento_id, jpeg, largura, altura, largura_m, nome, **opcoes) -> str:
        """O detalhe 3D (estilo Detalhe BIM) na folha do detalhe 2D, num passo do desfazer (01/12/2026). Levanta
        ValueError com o motivo da recusa."""
        from estructo.desenho import detalhe3d_folha as d3
        from estructo.modelo import comandos as cm
        try:
            dif = d3.enviar_detalhe_3d(edificio, documento_id, jpeg, largura, altura, largura_m, nome,
                                       self.projeto.criterios_pranchas, **opcoes)
        except cm.ComandoRecusado as recusa:
            raise ValueError(str(recusa)) from recusa
        if not self._executar_dominio(dif):
            raise ValueError("o detalhe 3D não entrou na folha")
        self.statusBar().showMessage(dif.descricao, 6000)
        return dif.descricao

    def salvar_detalhe_bim(self, edificio, doc, substituir=None) -> str:
        """O Detalhe BIM guardado no modelo (01/12/2026), num passo do desfazer: fica na lista dos detalhes típicos
        da prancha, categoria «Detalhes BIM (do modelo)». Levanta ValueError com o motivo da recusa."""
        from estructo.desenho import detalhe3d_folha as d3
        from estructo.modelo import comandos as cm
        try:
            dif = d3.salvar_no_modelo(edificio, doc, substituir)
        except cm.ComandoRecusado as recusa:
            raise ValueError(str(recusa)) from recusa
        if not self._executar_dominio(dif):
            raise ValueError("o detalhe não foi salvo")
        aviso = f"Detalhe BIM «{doc.nome}» salvo no modelo (prancha: Detalhes típicos › {d3.CATEGORIA_BIM})"
        if substituir:                          # as cópias nas folhas acompanham o salvo (05/12/2026)
            self.redesenhar_folhas()
        self.statusBar().showMessage(aviso, 6000)
        return aviso

    def atualizar_detalhe_3d(self, edificio, alvo: str, jpeg: bytes, largura: int, altura: int, largura_m: float,
                             nome: str, **opcoes) -> str:
        """O detalhe 3D reaberto e reenviado refaz o documento da folha no lugar (05/12/2026), num passo do desfazer.
        Levanta ValueError com o motivo da recusa."""
        from estructo.desenho import detalhe3d_folha as d3
        from estructo.modelo import comandos as cm
        try:
            novo = d3.documento_do_detalhe(jpeg, largura, altura, largura_m, nome, **opcoes)
            dif = d3.atualizar_na_prancha(edificio, alvo, novo)
        except cm.ComandoRecusado as recusa:
            raise ValueError(str(recusa)) from recusa
        if not self._executar_dominio(dif):
            raise ValueError("o detalhe 3D não foi atualizado")
        self.redesenhar_folhas()
        self.statusBar().showMessage(dif.descricao, 6000)
        return dif.descricao

    def reabrir_detalhe_3d(self, edificio, documento_id: str):
        """Pedido de 05/12/2026: o detalhe 3D da prancha (enviado, ou cópia de um Detalhe BIM salvo) ou o salvo na
        lista dos detalhes típicos reabre na janela 3D única com o mesmo estado (estilo, corte, câmera, tags, cotas e
        textos); o envio refaz o mesmo detalhe no lugar. Nos ferros, a janela abre pelo detalhe 2D de origem. Devolve
        a janela 3D (None se não reabre)."""
        from estructo.desenho import detalhe3d_folha as d3
        achado = d3.estado_para_reabrir(edificio, documento_id)
        if achado is None:
            return None
        estado, salvo, alvo = achado
        aberta = []

        def restaurar(janela3d):
            if janela3d is None:
                return None
            janela3d.atualizar_prancha = lambda a, jpeg, w, h, lm, nome, e=edificio, **op: self.atualizar_detalhe_3d(
                e, a, jpeg, w, h, lm, nome, **op)
            janela3d.editor_bim.restaurar(estado, salvo, alvo)
            if "detalhe_bim" in janela3d.indices_paineis:      # o painel de edição já aberto
                janela3d.abrir_painel("detalhe_bim")
            self.statusBar().showMessage("Detalhe 3D reaberto: edite e use «Atualizar na prancha» para refazê-lo no "
                                         "mesmo lugar", 8000)
            aberta.append(janela3d)
            return janela3d

        origem = estado.get("origem")
        if estado.get("contexto") == "armaduras":
            if not any(d.id == origem for d in edificio.documentos):
                self.statusBar().showMessage("Reabrir o detalhe 3D: o detalhe 2D de origem não está mais no projeto",
                                             8000)
                return None
            self.abrir_documento_do_projeto(edificio, origem, ao_abrir=lambda j: restaurar(j.abrir_3d()))
            return aberta[0] if aberta else None
        if estado.get("contexto") == "compatibilizacao" and hasattr(self, "abrir_3d_compatibilizacao"):
            janela3d = self.abrir_3d_compatibilizacao(edificio)
        else:
            janela3d = self.abrir_vista3d_em_janela(edificio)
        return restaurar(janela3d)

    def abrir_documento_do_projeto(self, edificio, documento_id: str, continuar=None, ao_abrir=None):
        """P.7c: duplo clique numa vista da folha abre o documento numa janela do editor gráfico; OK grava a edição
        no projeto por um comando (desfazer da janela) e as folhas que mostram o documento se redesenham. O detalhe 3D
        reabre na janela 3D (05/12/2026). `ao_abrir(janela)`: chamado com o editor já aberto (reabrir os ferros em 3D)."""
        from estructo_ui.folha.editor_documento import janela_do_documento
        doc = next((d for d in edificio.documentos if d.id == documento_id), None)
        if doc is None:
            return None
        from estructo.desenho import detalhe3d_folha as d3
        if d3.e_reabrivel(edificio, documento_id):
            return self.reabrir_detalhe_3d(edificio, documento_id)
        from estructo.desenho import planta_folha as plf
        if plf.e_desenho_da_tela(doc):        # 27/11/2026: a planta e o corte se editam no modelo, não no desenho
            if (plf.e_planta(doc) or plf.e_tabela(doc)) and doc.pavimento_id:
                self.abrir_modelador(("pavimento", edificio.id, doc.pavimento_id))
            else:
                self.editar_edificio(edificio.id)
            return None
        from estructo.desenho import verificacao as vf
        janela = janela_do_documento(doc, self, projeto=self.projeto, edificio=edificio)
        if continuar is not None:            # outra planta do pavimento: mesma janela e mesmo zoom (23/11/2026)
            janela.continuar_de(continuar)
        janela.gravar_para_trocar = lambda j: self._gravar_ao_trocar_planta(edificio, j)
        janela.aplicar_no_modelo = lambda j: self.aplicar_no_editor(edificio, j)
        janela.refazer_na_escala = lambda d, n: self._refeito_na_escala(edificio, d, n)
        janela.esforcos_da_viga = lambda viga_id: self.esforcos_para_o_editor(edificio, viga_id)          # V.8a
        # Detalhe BIM (01/12/2026): os ferros em 3D vão para a prancha do detalhe 2D, ao lado dele
        janela.enviar_detalhe_3d = lambda jpeg, w, h, lm, nome, d=doc.id, **op: self.detalhe_3d_para_folha(
            edificio, d, jpeg, w, h, lm, nome, **op)
        janela.salvar_detalhe_bim = lambda d, substituir=None: self.salvar_detalhe_bim(edificio, d, substituir)
        if ao_abrir is not None:
            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, lambda: ao_abrir(janela))
        if not janela.exec():
            return janela
        doc = getattr(janela, "original", doc)    # a planta trocada na mesma janela é a que fica (23/11/2026)
        campos = janela.campos_alterados()                         # P.3h: objetos e níveis
        if campos:
            aviso = vf.aviso_de_reedicao(edificio, doc.id)          # P.7j (DOC-22)
            if aviso and not self._confirmar_reedicao(doc.nome, aviso):
                return janela
        if janela.verificar_pedido and doc.verificacao != vf.VERIFICADA:
            campos["verificacao"] = vf.VERIFICADA                     # P.7j (DOC-17): salvar e verificar
        if campos:
            antes_da_edicao = copy.deepcopy(doc) if "objetos" in campos else None
            self._gravar_edicao(edificio, janela, doc, campos)
            if antes_da_edicao is not None:
                self._barras_do_editor_no_reservatorio(edificio, antes_da_edicao, campos["objetos"])
            self.redesenhar_folhas()
        seguinte = self._pedido_de_arquivo(edificio, janela, doc.id)    # menu Arquivo do editor (23/11/2026)
        if seguinte is not None:
            return seguinte
        if getattr(janela, "igualar_pedido", False):
            from estructo_ui.folha.editor_documento import tipo_igualavel
            tipo = tipo_igualavel(doc)
            if tipo is not None:
                self.igualar_elementos_similares(edificio, tipo)
        if self._aplicar_pedidos_do_editor(edificio, janela, doc):
            return self.abrir_documento_do_projeto(edificio, doc.id)
        if getattr(janela, "diagramas_pedido", False):                     # «Diagramas» da aba Protensão
            viga_id = (doc.aplicacao or {}).get("viga_id") if isinstance(doc.aplicacao, dict) else None
            pav = next((p for p in edificio.pavimentos if any(v.id == viga_id for v in p.vigas)), None)
            if pav is not None:
                self.pavimento_atual = pav.id
                self.abrir_diagramas_viga(viga_id)
        secao = janela.secao_pedido() if hasattr(janela, "secao_pedido") and campos else {}
        if secao:                            # ferramentas de seção do pilar gravadas no modelo (22/11/2026)
            self.gravar_secao_editor(edificio, secao)
        planta = getattr(janela, "trocar_planta_pedido", None)
        if planta:                           # seletor de plantas do pavimento no editor de lajes (22/11/2026)
            return self.abrir_documento_do_projeto(edificio, planta, getattr(janela, "vista_ao_trocar", None))
        return janela

    def esforcos_para_o_editor(self, edificio, viga_id):
        """V.8a: (DiagramasViga ou None, aviso) da viga para o editor de armaduras, do processamento já feito: o editor não
        processa nada sozinho."""
        from estructo.analitico.steel_deck_por_ocorrencia import com_as_outras
        from estructo.vigas import diagramas as dg
        pav = next((p for p in edificio.pavimentos if any(v.id == viga_id for v in p.vigas)), None)
        proc = self.processamentos_vigas.get(pav.id) if pav is not None else None
        if proc is None or viga_id not in proc.vigas:
            return None, "Os esforços aparecem depois de processar o edifício (F5). Por ora, só a armadura."
        try:
            dados = dg.montar(com_as_outras(self.projeto, edificio, proc), viga_id)
        except ValueError as erro:
            return None, str(erro)
        antigo = self.processamento_desatualizado("processamentos_vigas", pav.id)
        return dados, ("Houve alteração depois do processamento: os esforços são os do último (F5 processa de novo)."
                       if antigo else "")

    def _barras_do_editor_no_reservatorio(self, edificio, antes, objetos) -> bool:
        """RS.4 (Eng. Rodrigo, 23/12/2026: «Haveria um vínculo: modelador, editor de armaduras, calculadora»): a bitola ou o
        espaçamento da malha mudado na folha do reservatório vira barra adotada dele; a calculadora e o próximo
        processamento global conferem com ela."""
        from estructo.aplicacoes import reservatorio_desenho as rd
        from estructo.modelo import comandos as cm
        novas = rd.barras_do_editor(antes, objetos)
        if not novas:
            return False
        nome = antes.aplicacao.get("piscina", "")
        pis = next((x for p in edificio.pavimentos if p.id == antes.pavimento_id for x in getattr(p, "piscinas", [])
                    if x.nome == nome), None)
        if pis is None or not self._executar_dominio(
                cm.alterar(edificio, pis.id, barras_adotadas={**pis.barras_adotadas, **novas})):
            return False
        self.statusBar().showMessage(f"{nome}: {len(novas)} face(s) com a barra do editor; o próximo processamento global "
                                     "confere", 8000)
        return True

    def _aplicar_pedidos_do_editor(self, edificio, janela, doc) -> bool:
        """Os pedidos do editor que mudam o elemento do modelo (comando de domínio, com desfazer) e refazem o detalhe
        pelo cálculo. True quando um pedido foi aplicado."""
        tipo_estribo = getattr(janela, "tipo_estribo_pedido", None)
        if tipo_estribo:                     # janela do estribo (22/11/2026): troca o tipo e refaz
            viga_id = (doc.aplicacao or {}).get("viga_id") if isinstance(doc.aplicacao, dict) else None
            viga = next((v for p in edificio.pavimentos for v in p.vigas if v.id == viga_id), None)
            if viga is not None and self.aplicar_tipo_estribo(edificio, viga, doc.id, tipo_estribo):
                return True
        if getattr(janela, "tornar_editavel_tqs_pedido", False) and self.tornar_editavel_tqs(edificio, doc):   # T.7b
            return True
        if getattr(janela, "liberar_tqs_pedido", False) and self.liberar_armadura_tqs(edificio, doc):   # T.5N2b
            return True
        juntar = getattr(janela, "juntar_pedido", None)
        if juntar and self.aplicar_edicao_armadura(edificio, doc, juntar):    # juntar/agrupar/apagar/inserir (23-24/11)
            return True
        furo = getattr(janela, "furo_pedido", None)
        if furo and self.aplicar_furo_da_viga(edificio, doc.id, *furo):   # furo desenhado no editor (22/11/2026)
            return True
        alojamento = getattr(janela, "alojamento_pedido", None)
        if alojamento and self.aplicar_alojamento(edificio, *alojamento):   # «Escolher alojamento» (23/11/2026)
            return True
        copia = getattr(janela, "copiar_lance_pedido", None)
        if copia and self.aplicar_copia_de_lance(edificio, *copia):         # «Copiar lance» (24/11/2026)
            return True
        grampo = getattr(janela, "grampo_pedido", None)
        if grampo and self.aplicar_grampo(edificio, *grampo):             # «Adicionar grampo» (22/11/2026)
            return True
        corte = getattr(janela, "corte_pedido", None)
        if corte and self.adicionar_corte_na_viga(edificio, doc, corte):    # «Adicionar corte» (23/11/2026)
            return True
        prot = getattr(janela, "protensao_pedido", None)
        if prot and self.aplicar_protensao(edificio, doc, prot):           # aba «Protensão» (W.7, 23/11/2026)
            return True
        bitolas = getattr(janela, "bitolas_pedido", None)
        if bitolas is not None and self.aplicar_bitolas_impostas(edificio, doc, bitolas):   # «Impor bitola» (28/11)
            return True
        bloco = getattr(janela, "bloco_armadura_pedido", None)
        if bloco and self.aplicar_armadura_bloco(edificio, *bloco):       # painel do bloco (TQS V26, 28/11/2026)
            return True
        editado = getattr(janela, "furo_editado_pedido", None)
        return bool(editado and self.alterar_furo_da_viga(edificio, doc.id, *editado))   # «Editar furo» (23/11/2026)

    def aplicar_bitolas_impostas(self, edificio, doc, bitolas: dict) -> bool:
        """«Impor bitola» do editor de vigas (TQS V26, 28/11/2026; D-726): as φ por seção entram na viga (comando
        `alterar`, com desfazer) e a viga se reprocessa com elas."""
        from estructo.modelo import comandos as cm
        viga_id = (doc.aplicacao or {}).get("viga_id") if isinstance(doc.aplicacao, dict) else None
        viga = next((v for p in edificio.pavimentos for v in p.vigas if v.id == viga_id), None)
        if viga is None:
            return False
        if not self._executar_dominio(cm.alterar(edificio, viga.id, bitolas_impostas=dict(bitolas))):
            return False
        return self.refazer_detalhe_pelo_calculo(doc.id)

    def aplicar_armadura_bloco(self, edificio, bloco_id: str, impostas: dict) -> bool:
        """Painel «Armadura longitudinal» do editor de blocos (TQS V26, 28/11/2026; D-723): a bitola, a quantidade e
        o espaçamento do corte A-A entram no bloco e nos igualados a ele (comando `alterar`, com desfazer) e os
        detalhes dos blocos se refazem (a armação imposta não muda o dimensionamento)."""
        from estructo.modelo import comandos as cm
        blocos = [b for p in edificio.pavimentos for b in getattr(p, "blocos", [])
                  if b.id == bloco_id or getattr(b, "igualado", "") == bloco_id]
        if not blocos:
            return False
        entradas = tuple(e for b in blocos for e in cm.alterar(edificio, b.id, armadura_editor=dict(impostas)).alterados)
        dif = cm.Diferenca(f"Armadura longitudinal de {blocos[0].nome}", edificio.id, alterados=entradas)
        if not self._executar_dominio(dif):
            return False
        return self.detalhar_elementos(("blocos",)) is not None

    def aplicar_no_editor(self, edificio, janela) -> bool:
        """Pedido do editor aplicado SEM fechar a janela (Eng. Rodrigo, 24/11/2026 22h26 Cuiabá: «a janela do editor
        está fechando ao fazer alterações nas armaduras»; ao apagar um ferro, fechava e perguntava se refazia o
        detalhe). A edição à mão é gravada como na troca de planta, o pedido vai ao modelo e o detalhe refeito pelo
        cálculo entra na mesma janela, com o mesmo zoom. A edição é do próprio engenheiro: não se pergunta se refaz."""
        doc = janela.original
        from estructo.desenho import verificacao as vf
        antes = copy.deepcopy(next((d for d in edificio.documentos if d.id == doc.id), doc))
        if not self._gravar_ao_trocar_planta(edificio, janela):
            janela.limpar_pedidos_do_modelo()
            return False
        # a edição à mão volta no detalhe refeito (decisão do Eng. Rodrigo, 27/11/2026: «ser reaplicada»): a base é o
        # detalhe do cálculo antes da ação (o gravado, se ainda «Gerada»; senão o cálculo de agora, antes da ação)
        editado = copy.deepcopy(next((d for d in edificio.documentos if d.id == doc.id), doc))
        self._reaplicar, self._avisos_reaplicacao = None, []
        if antes.verificacao != vf.GERADA or antes.desatualizado or editado.objetos != antes.objetos:
            base = antes
            if antes.verificacao != vf.GERADA or antes.desatualizado:
                base = self._detalhe_do_calculo(edificio, doc)
            if base is not None:
                self._reaplicar = (doc.id, base, editado)
        desenhada = getattr(janela, "edicao_do_pedido", None)
        tornar_editavel = bool(getattr(janela, "tornar_editavel_tqs_pedido", False))
        edicoes = self._edicoes_da_viga(edificio, doc)
        # revisão de 27/11/2026: o pedido e o detalhe refeito são uma ação só na pilha do modelo, que o Ctrl+Z do
        # editor desfaz (antes a pilha do editor recomeçava vazia e o Ctrl+Z não voltava nada)
        pilha = self.pilha_desfazer
        historico = janela.vista.historico
        topo = pilha.index()
        pilha.beginMacro("Edição no editor de armaduras")
        self._refazer_sem_perguntar = True
        self.statusBar().clearMessage()
        try:
            feito = self._aplicar_pedidos_do_editor(edificio, janela, doc)
        finally:
            self._refazer_sem_perguntar = False
            self._reaplicar = None
            pilha.endMacro()
            janela.limpar_pedidos_do_modelo()
        recusa = "" if feito else self.statusBar().currentMessage()
        avisos_reaplicacao, self._avisos_reaplicacao = getattr(self, "_avisos_reaplicacao", []), []
        atual = next((d for d in edificio.documentos if d.id == doc.id), None)
        if atual is None:                    # o detalhe saiu do projeto (grupo de iguais dividido, D-391)
            janela.accept()
            return feito
        janela.trocar_documento(atual)       # refeito, ou de volta ao gravado se o pedido foi recusado
        if not feito and desenhada is not None and self._edicoes_da_viga(edificio, doc) == edicoes:
            janela.desfazer_desenho(desenhada)       # o gravado tem a barra que a viga recusou: ela sai do desenho
        if getattr(janela, "abrir_3d_depois", False):     # «Gerar elevação e detalhamento dos cabos» (11/12/2026)
            janela.abrir_3d_depois = False
            if feito and hasattr(janela, "abrir_3d"):
                antiga = getattr(janela, "janela_3d", None)
                if antiga is not None:                    # o 3D aberto é o do detalhe de antes
                    antiga.close()
                    janela.janela_3d = None
                janela.abrir_3d()
        if feito and pilha.index() > topo:
            def desfazer_no_modelo():
                # a ação do modelo volta, o detalhe gravado antes dela entra no editor e o histórico das edições
                # feitas antes do pedido continua valendo (o desenho é o mesmo de antes do pedido)
                if pilha.index() <= topo:
                    return False
                pilha.undo()
                volta = next((d for d in edificio.documentos if d.id == doc.id), None)
                if volta is None:
                    return False
                janela.trocar_documento(volta)
                historico.doc = janela.vista.doc
                janela.vista.historico = historico
                janela.vista.desfazer_externo = None
                return True
            janela.vista.desfazer_externo = desfazer_no_modelo
        elif recusa and hasattr(janela, "mensagem"):
            # a recusa do modelo aparece no editor (antes ficava na barra da janela principal, atrás do editor)
            janela.mensagem.setText(recusa)
        if feito and avisos_reaplicacao and hasattr(janela, "mensagem"):
            janela.mensagem.setText("; ".join(avisos_reaplicacao))
        if feito and tornar_editavel and hasattr(janela, "avisar_tqs_ao_abrir"):
            janela.avisar_tqs_ao_abrir()
        return feito

    @staticmethod
    def _edicoes_da_viga(edificio, doc) -> list | None:
        """As edições da armadura gravadas na viga do detalhe; None se ele não é de viga."""
        viga_id = doc.aplicacao.get("viga_id") if isinstance(doc.aplicacao, dict) else None
        return next((list(v.edicoes_armadura) for p in edificio.pavimentos for v in p.vigas if v.id == viga_id), None)

    def _detalhe_do_calculo(self, edificio, doc):
        """O detalhe que o cálculo desenha agora (a base da reaplicação quando o gravado já tinha edição); None se o
        cálculo não o gera."""
        from estructo.aplicacoes import detalhar as dtl
        from estructo.modelo import comandos as cm
        from estructo_ui.janelas import em_segundo_plano
        try:
            dif = em_segundo_plano.executar(lambda: dtl.refazer_pelo_calculo(self.projeto, edificio, doc.id),
                                            f"Lendo o cálculo de {doc.nome}…", QApplication.activeWindow() or self)
        except cm.ComandoRecusado:
            return None
        return dif.alterados[0].depois

    def _gravar_ao_trocar_planta(self, edificio, janela) -> bool:
        """Troca de planta na mesma janela do editor (23/11/2026 19h41): grava a edição da planta atual como o OK faria
        (aviso de reedição, comando de domínio, escala nas vistas, folhas redesenhadas). False = o usuário desistiu."""
        from estructo.desenho import verificacao as vf
        doc = janela.original
        campos = janela.campos_alterados()
        if not campos:
            return True
        aviso = vf.aviso_de_reedicao(edificio, doc.id)
        if aviso and not self._confirmar_reedicao(doc.nome, aviso):
            return False
        self._gravar_edicao(edificio, janela, doc, campos)
        self.redesenhar_folhas()
        return True

    def _pedido_de_arquivo(self, edificio, janela, documento_id: str | None):
        """Menu Arquivo do editor de armaduras (pedido do Eng. Rodrigo, 23/11/2026): Salvar como (cópia no projeto,
        comando `criar`), Novo (desenho limpo em rascunho), Abrir (outro desenho) e Salvar (grava e reabre). None
        quando não há pedido."""
        from estructo.desenho import arquivo_editor as ae
        from estructo.desenho import documento as dd
        from estructo.modelo import comandos as cm
        destino = getattr(janela, "salvar_como_pedido", None)
        if destino:
            try:
                copia = ae.para_salvar(janela.documento(), copia=True, **destino)
            except (ValueError, dd.DocumentoInvalido) as erro:
                self.statusBar().showMessage(f"Salvar como: {erro}", 8000)
                return janela
            if self._executar_dominio(cm.criar(edificio, copia)):
                self.redesenhar_folhas()
                return self.abrir_documento_do_projeto(edificio, copia.id)
            return janela
        novo = getattr(janela, "novo_pedido", None)
        if novo:
            formato, nome, escala = novo
            try:
                return self.abrir_rascunho(edificio, ae.novo_documento(formato, nome, escala))
            except (ValueError, dd.DocumentoInvalido) as erro:
                self.statusBar().showMessage(f"Novo desenho: {erro}", 8000)
                return janela
        outro = getattr(janela, "abrir_pedido", None)
        if outro:
            return self.abrir_documento_do_projeto(edificio, outro)
        if getattr(janela, "reabrir_pedido", False) and documento_id:
            return self.abrir_documento_do_projeto(edificio, documento_id)
        return None

    def abrir_rascunho(self, edificio, doc):
        """O desenho novo do menu Arquivo, em rascunho: só entra no projeto (comando `criar`, com desfazer) quando é
        salvo com pavimento e pasta; fechado sem salvar, some."""
        from estructo.desenho import arquivo_editor as ae
        from estructo.desenho import documento as dd
        from estructo.modelo import comandos as cm
        from estructo_ui.folha.editor_documento import janela_do_documento
        janela = janela_do_documento(doc, self, projeto=self.projeto, edificio=edificio, rascunho=True)
        if not janela.exec():
            return janela
        salvo_id = None
        destino = janela.salvar_pedido or janela.salvar_como_pedido
        if destino and not janela.descartar_pedido:
            try:
                salvo = ae.para_salvar(janela.documento(), **destino)
            except (ValueError, dd.DocumentoInvalido) as erro:
                self.statusBar().showMessage(f"Salvar desenho: {erro}", 8000)
                return janela
            if self._executar_dominio(cm.criar(edificio, salvo)):
                salvo_id = salvo.id
                self.statusBar().showMessage(f"Desenho «{salvo.nome}» salvo no projeto", 8000)
        janela.salvar_como_pedido = None                  # já tratado acima (o rascunho não tem original a copiar)
        if janela.reabrir_pedido and salvo_id and not (janela.novo_pedido or janela.abrir_pedido):
            return self.abrir_documento_do_projeto(edificio, salvo_id)
        seguinte = self._pedido_de_arquivo(edificio, janela, salvo_id)
        return janela if seguinte is None else seguinte

    def lances_do_pilar(self, edificio, pilar) -> list:
        """[(lance_id, rótulo, arranjo atual)] dos lances dimensionados do pilar (o processamento dos pilares; sem ele,
        dimensiona antes, pelo processamento global)."""
        proc = self.processamentos_pilares.get(edificio.id) or self.dimensionar_pilares(mostrar=False)
        pp = proc.pilares.get(pilar.id) if proc is not None else None
        if pp is None:
            return []
        return [(la.lance_id, f"Lance até {la.nivel}", la.resultado.escolha.arranjo) for la in pp.lances
                if la.resultado is not None and not isinstance(la.resultado, Exception)
                and getattr(la.resultado, "escolha", None) is not None]

    def lance_processado(self, edificio, pilar, lance_id: str):
        """O `LanceProcessado` do lance (esforços, seção e solicitações do dimensionamento) para o «Verificar seção» e
        os «Efeitos locais» do editor (22/11/2026); dimensiona antes, pelo processamento global, se ainda não há."""
        proc = self.processamentos_pilares.get(edificio.id) or self.dimensionar_pilares(mostrar=False)
        pp = proc.pilares.get(pilar.id) if proc is not None else None
        if pp is None:
            return None
        return next((la for la in pp.lances if la.lance_id == lance_id), None)

    def opcoes_do_pilar(self, edificio, pilar, lance_id: str):
        """As `OpcoesPilar` dos critérios que valem para o lance (projeto, edifício, planta e pilar)."""
        from estructo.pilares.opcoes import opcoes_dos_criterios
        return opcoes_dos_criterios(getattr(self.projeto, "criterios", ()) or (), edificio.norma, edificio=edificio.id,
                                    pavimento=lance_id.partition("#")[0], elemento=pilar.id)

    def alternativas_de_alojamento(self, edificio, pilar, lance_id: str) -> list:
        """Os alojamentos que atendem ao lance (`pilares.alojamento.alternativas`), calculados fora da linha da
        interface com a janela de espera."""
        from estructo.pilares import alojamento as al
        proc = self.processamentos_pilares.get(edificio.id)
        if proc is None:
            return []
        # estabilidade (28/11/2026): numa linha própria com janela modal (o modelo não se edita enquanto o cálculo o
        # lê) e sem a coleta de lixo naquela linha (`em_segundo_plano`); antes era um ThreadPoolExecutor com
        # processEvents e a janela de espera não modal
        from estructo_ui.janelas import em_segundo_plano
        try:
            return em_segundo_plano.executar(
                lambda: al.alternativas(edificio, pilar, lance_id, proc.esforcos, opcoes=self.opcoes_do_pilar(edificio, pilar, lance_id)),
                f"Verificando os alojamentos de {pilar.nome}…", self)
        except ValueError as erro:
            self.statusBar().showMessage(f"Escolher alojamento: {erro}", 8000)
            return []

    def aplicar_alojamento(self, edificio, pilar_id: str, lance_id: str, arranjo: dict) -> bool:
        """«Escolher alojamento» (pedido do Eng. Rodrigo, 23/11/2026): o arranjo escolhido entra no pilar (comando
        `alterar`, com desfazer), os pilares são dimensionados de novo e os detalhes refeitos."""
        from estructo.modelo import comandos as cm
        pilar = next((p for p in edificio.pilares if p.id == pilar_id), None)
        if pilar is None:
            return False
        novos = {**(pilar.alojamentos or {}), lance_id: dict(arranjo)}
        if not self._executar_dominio(cm.alterar(edificio, pilar.id, alojamentos=novos)):
            return False
        if self.dimensionar_pilares(mostrar=False) is None:
            return False
        return self.detalhar_elementos(("pilares",)) is not None

    def aplicar_copia_de_lance(self, edificio, pilar_id: str, destino: str, campos: dict) -> bool:
        """«Copiar lance» do editor do pilar (pedido do Eng. Rodrigo, 24/11/2026): a armadura copiada entra no pilar
        (comando `alterar`, com desfazer), os pilares são dimensionados de novo e os detalhes refeitos. O alojamento
        copiado é o único aceito no destino: se não atende aos esforços de lá, o aviso diz e o erro fica na Central."""
        from estructo.modelo import comandos as cm
        pilar = next((p for p in edificio.pilares if p.id == pilar_id), None)
        if pilar is None:
            return False
        if not self._executar_dominio(cm.alterar(edificio, pilar.id, **campos)):
            return False
        if self.dimensionar_pilares(mostrar=False) is None:
            return False
        la = self.lance_processado(edificio, pilar, destino)
        if la is None or getattr(la.resultado, "escolha", None) is None:
            self.statusBar().showMessage(f"Copiar lance: a armadura copiada não atende ao lance de destino de "
                                         f"{pilar.nome}; veja a Central de avisos (Desfazer volta como estava)", 12000)
        return self.detalhar_elementos(("pilares",)) is not None

    def gravar_secao_editor(self, edificio, pedido: dict) -> bool:
        """Ferro em corte, barras em círculo e estribo circular do editor (Eng. Rodrigo, 22/11/2026: «sim, faça isso»)
        entram no pilar (comando `alterar`, com desfazer) e são refeitos a cada detalhamento; o desenho já os tem."""
        from estructo.modelo import comandos as cm
        ok = True
        for pid, por_lance in pedido.items():
            pilar = next((p for p in edificio.pilares if p.id == pid), None)
            if pilar is None:
                continue
            novos = {k: [dict(o) for o in v] for k, v in (pilar.secao_editor or {}).items()}
            for lance, ops in por_lance.items():
                novos.setdefault(lance, []).extend(ops)
            ok = bool(self._executar_dominio(cm.alterar(edificio, pilar.id, secao_editor=novos))) and ok
        return ok

    def aplicar_grampo(self, edificio, pilar_id: str, lance_id: str, pedido: dict) -> bool:
        """«Adicionar grampo» (pedido do Eng. Rodrigo, 22/11/2026): em todas as barras menos as de canto
        (`{"todas": True}`) ou o par escolhido à mão (`{"par": ["x" | "y", k]}`) entra no pilar (comando `alterar`, com
        desfazer) e os detalhes dos pilares são refeitos (o grampo não muda o dimensionamento)."""
        from estructo.modelo import comandos as cm
        pilar = next((p for p in edificio.pilares if p.id == pilar_id), None)
        if pilar is None:
            return False
        atual = dict((pilar.grampos_editor or {}).get(lance_id) or {})
        if pedido.get("todas"):
            atual["todas"] = True
        if pedido.get("par"):
            pares = [list(p) for p in atual.get("pares", [])]
            if list(pedido["par"]) not in pares:
                pares.append(list(pedido["par"]))
            atual["pares"] = pares
        if pedido.get("estribo"):           # estribo pelas barras (TQS V26, 28/11/2026)
            estribos = [list(e) for e in atual.get("estribos", [])]
            if list(pedido["estribo"]) not in estribos:
                estribos.append(list(pedido["estribo"]))
            atual["estribos"] = estribos
        novos = {**(pilar.grampos_editor or {}), lance_id: atual}
        if not self._executar_dominio(cm.alterar(edificio, pilar.id, grampos_editor=novos)):
            return False
        return self.detalhar_elementos(("pilares",)) is not None

    def adicionar_corte_na_viga(self, edificio, doc, corte: dict) -> bool:
        """«Adicionar corte» (pedido do Eng. Rodrigo, 23/11/2026): o corte entra na viga (comando `alterar`, com
        desfazer) e o detalhe se refaz pelo cálculo, com o corte ao lado dos existentes."""
        from estructo.modelo import comandos as cm
        viga_id = (doc.aplicacao or {}).get("viga_id") if isinstance(doc.aplicacao, dict) else None
        viga = next((v for p in edificio.pavimentos for v in p.vigas if v.id == viga_id), None)
        if viga is None:
            return False
        if not self._executar_dominio(cm.alterar(edificio, viga.id, cortes_extras=[*viga.cortes_extras, dict(corte)])):
            return False
        return self.refazer_detalhe_pelo_calculo(doc.id)

    def _grelha_para_protensao(self, edificio, pavimento_id: str):
        """RR.10 (15/12/2026): cópia da grelha do pavimento resolvida pelo último global, com o modelo igual ao do fim
        dele (`_grelhas_do_global`, assinaturas D-16; um cabo editado depois do global muda a assinatura e a grelha
        se resolve como antes), para as ações do editor de cabos não resolverem a grelha e as vigas da planta de
        novo. Cópia rasa com o dicionário das vigas novo: o cálculo das protendidas guarda nele, não no do global."""
        import dataclasses
        from estructo_ui import resultado_do_global as rg
        g = rg.grelha_do_global(self.projeto, edificio, pavimento_id, self)
        return None if g is None else dataclasses.replace(g, vigas=dict(g.vigas), avisos=list(g.avisos))

    def aplicar_protensao(self, edificio, doc, acao: dict) -> bool:
        """Aba «Protensão» do editor de armaduras (pedido do Eng. Rodrigo, 23/11/2026): a ação do editor de cabos vira
        os campos da viga (`protensao.editor.campos_da_acao`: ajustes do detalhe ou edições do cabo médio, que valem
        no cálculo), gravados pelo comando `alterar` (desfazer); o detalhe se refaz pelo cálculo."""
        from estructo.modelo import comandos as cm
        from estructo.protensao import editor as ped
        from estructo.protensao import processamento as ppr
        from estructo.vigas import processamento as pr
        viga_id = (doc.aplicacao or {}).get("viga_id") if isinstance(doc.aplicacao, dict) else None
        pav = next((p for p in edificio.pavimentos if any(v.id == viga_id for v in p.vigas)), None)
        if pav is None:
            return False
        viga = next(v for v in pav.vigas if v.id == viga_id)
        if acao.get("tipo") == "gerar_cabos":
            return self.gerar_cabos_da_viga(edificio, viga, doc, bool(acao.get("preservar", True)))
        vp = None
        if acao.get("tipo") not in ("cabo", "restaurar_cabo", "restaurar_detalhe"):
            try:                  # o detalhe dos cabos de agora (o cabo pode ter sido editado depois do cache)
                proc = self._grelha_para_protensao(edificio, pav.id) or pr.processar_pavimento(
                    self.projeto, edificio, pav.id)
                ppr.processar_protendidas(self.projeto, edificio, proc, vigas=[viga_id])
                vp = proc.vigas.get(viga_id)
            except Exception as erro:                       # noqa: BLE001 (grelha que não monta)
                self.statusBar().showMessage(f"Protensão: {str(erro)[:160]}", 8000)
                return False
            if vp is None or vp.protensao is None:
                self.statusBar().showMessage(f"Protensão: {viga.nome} sem cálculo de protensão", 8000)
                return False
        try:
            campos = ped.campos_da_acao(viga, vp, acao)
        except ValueError as erro:
            self.statusBar().showMessage(f"Protensão: {erro}", 8000)
            return False
        if not self._executar_dominio(cm.alterar(edificio, viga.id, **campos)):
            return False
        return self.refazer_detalhe_pelo_calculo(doc.id)

    def gerar_cabos_da_viga(self, edificio, viga, doc, preservar: bool) -> bool:
        """«Gerar elevação e detalhamento dos cabos» do editor da viga protendida (pedido do Eng. Rodrigo, 11/12/2026):
        sem preservar, os ajustes do detalhe e as edições do cabo voltam ao padrão (`gerar_cabos.campos_da_viga`,
        comando `alterar`) e a edição à mão do detalhe não é reaplicada; o detalhe (passiva, elevação e detalhe dos
        cabos e o 3D) se refaz pelo cálculo de agora. Preservando, a edição à mão é reaplicada (`aplicar_no_editor`)."""
        from estructo.modelo import comandos as cm
        from estructo.protensao import gerar_cabos as gc
        campos = gc.campos_da_viga(viga, preservar)
        if campos and not self._executar_dominio(cm.alterar(edificio, viga.id, **campos)):
            return False
        if not preservar:
            self._reaplicar = None
        return self.refazer_detalhe_pelo_calculo(doc.id)

    def gravar_cabo_da_viga(self, edificio, viga, edicoes) -> bool:
        """«Gravar cabo na viga» dos Diagramas da viga protendida (W.8): as edições do cabo médio entram na viga
        (comando `alterar`, com desfazer); o detalhe dela se refaz pelo cálculo, se já existe."""
        from estructo.modelo import comandos as cm
        if not self._executar_dominio(cm.alterar(edificio, viga.id, cabo_edicoes=[list(x) for x in edicoes])):
            return False
        doc = next((d for d in edificio.documentos if isinstance(d.aplicacao, dict)
                    and d.aplicacao.get("viga_id") == viga.id and d.tipo == "armadura_viga"), None)
        if doc is not None:
            self.refazer_detalhe_pelo_calculo(doc.id)
        return True

    def tornar_editavel_tqs(self, edificio, doc) -> bool:
        """«Tornar editável» do editor (T.7b): o detalhe aberto do TQS passa a ter os ferros livres, com desfazer; a
        armadura importada fica no elemento e o detalhe não é refeito pelo cálculo."""
        from estructo.modelo import comandos as cm
        from estructo.tqs.editor import levar_ao_editor
        try:
            res = levar_ao_editor(edificio, [doc.id], todas=True)
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(str(recusa), 8000)
            return False
        return self._executar_dominio(res.diferenca)

    def liberar_armadura_tqs(self, edificio, doc) -> bool:
        """«Liberar armadura do TQS» do editor (T.5N2b e T.5N3d, 24/11/2026): apaga a armadura importada do elemento
        do detalhe (viga, pilar e bloco pelo comando `alterar`; a face das lajes no pavimento), com desfazer, e refaz o
        detalhe pelo cálculo do Estructo."""
        from estructo.modelo import comandos as cm
        from estructo.tqs.trava import armadura_do_detalhe, lajes_sem_a_face
        achada = armadura_do_detalhe(edificio, doc)
        if achada is None:
            return False
        if achada.tipo == "laje":
            from estructo_ui.desfazer import AlterarValor
            pav = achada.pavimento

            def escrever(valor, pav=pav):
                pav.armadura_lajes_tqs = valor
            self.pilha_desfazer.push(AlterarValor(f"Liberar armadura do TQS ({pav.nome})", f"lajes_tqs:{pav.id}",
                                                  lambda pav=pav: dict(pav.armadura_lajes_tqs), escrever,
                                                  lajes_sem_a_face(pav, achada.face)))
        elif not self._executar_dominio(cm.alterar(edificio, achada.elemento.id, armadura_tqs={})):
            return False
        return self.refazer_detalhe_pelo_calculo(doc.id)

    def aplicar_edicao_armadura(self, edificio, doc, edicao: dict) -> bool:
        """«Juntar ferros»/«Agrupar» do editor de armaduras da viga (pedido do Eng. Rodrigo, 23/11/2026): a edição entra
        na viga (comando `alterar`, com desfazer) e o detalhe é refeito pelo cálculo com ela."""
        from estructo.modelo import comandos as cm
        viga_id = (doc.aplicacao or {}).get("viga_id") if isinstance(doc.aplicacao, dict) else None
        viga = next((v for p in edificio.pavimentos for v in p.vigas if v.id == viga_id), None)
        if viga is None:
            return False
        novas = list(edicao) if isinstance(edicao, (list, tuple)) else [edicao]    # apagar vários (24/11/2026)
        if not self._executar_dominio(cm.alterar(edificio, viga.id,
                                                 edicoes_armadura=[*viga.edicoes_armadura, *novas])):
            return False
        return self.refazer_detalhe_pelo_calculo(doc.id)

    def aplicar_furo_da_viga(self, edificio, documento_id: str, furo, pavimento_id: str) -> bool:
        """Furo inserido no editor de armaduras da viga (pedido do Eng. Rodrigo, 22/11/2026): cria o furo na viga
        (comando `criar`, com desfazer; `em_planta` diz se aparece na planta do modelador) e refaz o detalhe pelo
        cálculo, que passa a considerar o furo."""
        from estructo.modelo import comandos as cm
        try:
            dif = cm.criar(edificio, furo, pavimento_id)
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Inserir furo: {recusa}", 8000)
            return False
        if not self._executar_dominio(dif):
            return False
        if not self.refazer_detalhe_pelo_calculo(documento_id):
            return False
        self._avisar_furo(edificio, furo)
        return True

    def alterar_furo_da_viga(self, edificio, documento_id: str, furo_id: str, campos: dict) -> bool:
        """«Editar furo» do editor de armaduras (pedido do Eng. Rodrigo, 23/11/2026): comando `alterar` no furo (com
        desfazer), detalhe refeito pelo cálculo e o aviso se o furo ficou inadequado."""
        from estructo.modelo import comandos as cm
        try:
            dif = cm.alterar(edificio, furo_id, **campos)
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(f"Editar furo: {recusa}", 8000)
            return False
        if not self._executar_dominio(dif) or not self.refazer_detalhe_pelo_calculo(documento_id):
            return False
        furo = next((f for p in edificio.pavimentos for f in getattr(p, "furos_viga", []) if f.id == furo_id), None)
        if furo is not None:
            self._avisar_furo(edificio, furo)
        return True

    def verificacao_do_furo(self, edificio, viga_id: str, nome_furo: str):
        """(atende, linhas) do «Verificar furo» (pedido do Eng. Rodrigo, 23/11/2026), pelo processamento global das
        vigas (janela de andamento); None se a viga não fecha."""
        from estructo import execucao_global as eg
        from estructo.vigas import furos as fur
        pav = next((p for p in edificio.pavimentos if any(v.id == viga_id for v in p.vigas)), None)
        if pav is None or self.processar_global(eg.DIMENSIONAR["vigas"], "Verificar furo", edificio) is None:
            return None
        proc = self.processamentos_vigas.get(pav.id)
        vp = proc.vigas.get(viga_id) if proc is not None else None
        if vp is None or not getattr(vp, "calculada", vp.ok):      # D-1013: viga do TQS sem cálculo, sem relatório
            return None
        v = next((x for x in vp.dimensionamento.furos if x.furo.nome == nome_furo), None)
        return None if v is None else fur.relatorio(v)

    def _avisar_furo(self, edificio, furo) -> None:
        """Furo inadequado (pedido do Eng. Rodrigo, 23/11/2026: grande, cortando armadura, junto do cobrimento, na zona
        comprimida): o relatório da verificação vai para a tela."""
        r = self.verificacao_do_furo(edificio, furo.viga_id, furo.nome)
        if r is not None and not r[0]:
            self.avisar_furo(f"Furo {furo.nome} inadequado", r[1])

    def avisar_furo(self, titulo: str, linhas) -> None:
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.warning(self, titulo, "\n".join(linhas))

    def igualar_elementos_similares(self, edificio, tipo: str):
        """Pedido do Eng. Rodrigo (21/11/2026): o botão «Igualar elementos similares» do editor de armaduras. Iguala os
        elementos de `tipo` («blocos», «sapatas», «pilares», «vigas») com a mesma geometria e armação, até 5 por grupo (comando
        de domínio, com desfazer), e refaz os detalhes desse tipo (os igualados com a tarja). Devolve o
        `detalhar.Resultado` (None se nada mudou ou não deu)."""
        from estructo.aplicacoes import igualar as ig
        procs = {"pilares": self.processamentos_pilares.get(edificio.id),
                 "sapatas": self.processamentos_sapatas.get(edificio.id),
                 "blocos": self.processamentos_blocos.get(edificio.id)}
        try:     # vigas (item 9): sem processamento guardado, a grelha de cada planta é resolvida no contrato
            dif = ig.diferenca(self.projeto, edificio, tipo, procs.get(tipo))
        except ValueError as erro:
            self.statusBar().showMessage(f"Igualar elementos similares: {erro}", 8000)
            return None
        if dif.vazia:
            self.statusBar().showMessage("Igualar elementos similares: nenhum elemento similar a igualar", 8000)
            return None
        if not self._executar_dominio(dif):
            return None
        return self.detalhar_elementos((tipo,))

    def _processamentos_do_memorial(self, e, com_salvos: bool = True) -> dict:
        """M.1: os resultados do último processamento do edifício que o memorial usa: os pilares, (M.2b) o relatório
        de estabilidade global calculado nesta sessão, (M.3) as vigas, (M.4) as sapatas e os blocos, (M.6) os muros
        e as cortinas e (U.15e) o corte esquemático da folha de fôrmas. `com_salvos=False` (IU.F9, 05/12/2026): sem
        conferir as memórias do arquivo de resultados (a assinatura do edifício leva 0,8 s no edifício do Eng.
        Rodrigo), para quem não as usa, como a própria gravação dos resultados."""
        pavs = {p.id for p in e.pavimentos}
        return {"pilares": getattr(self, "processamentos_pilares", {}).get(e.id),
                "estabilidade": getattr(self, "relatorios_estabilidade", {}).get(e.id),
                "vigas": {k: v for k, v in getattr(self, "processamentos_vigas", {}).items() if k in pavs},   # M.3
                "sapatas": getattr(self, "processamentos_sapatas", {}).get(e.id),                            # M.4
                "blocos": getattr(self, "processamentos_blocos", {}).get(e.id),
                "radier": getattr(self, "processamentos_radier", {}).get(e.id),                               # SE.4b
                "muros": self._calculos_em_dia(e, "muros", getattr(self, "_calculos_muro", {})),           # M.6
                "cortinas": self._calculos_em_dia(e, "cortinas", getattr(self, "_calculos_cortina", {})),
                "salvos": self._memorias_salvas(e) if com_salvos else [],                                 # U.15p
                # U.15e: o corte esquemático da folha de fôrmas, feito na hora do PDF pelo modelo de hoje
                "corte": lambda e=e: self.corte_para_folha(e, None)}

    def _memorias_salvas(self, e) -> list:
        """U.15p (D-1040): as memórias do arquivo de resultados do projeto, se o modelo de hoje é o que foi processado;
        entram só nos grupos sem processamento nesta sessão. Modelo mudado: nenhuma, com o aviso na barra."""
        from estructo import resultados_salvos as rs
        dados = getattr(self, "_resultados_salvos", None)
        if not dados or self.projeto is None:
            return []
        ms, aviso = rs.memorias_validas(dados, self.projeto, e)
        if aviso:
            self.statusBar().showMessage(aviso, 8000)
        return ms

    @staticmethod
    def _calculos_em_dia(e, campo: str, guardados: dict) -> dict:
        """M.6: {id: resultado} dos muros ou cortinas calculados que não mudaram desde o cálculo (cópia guardada igual
        ao elemento de hoje); o que mudou fica fora e o memorial usa a memória do detalhe."""
        atuais = {x.id: x for p in e.pavimentos for x in getattr(p, campo, None) or []}
        return {i: res for i, (copia, res) in guardados.items() if i in atuais and atuais[i] == copia}

    def memorial_detalhado(self, documento_ids, caminho: str | None = None, nivel: str | None = None) -> list | None:
        """P.9d: o memorial detalhado dos detalhes escolhidos, em PDF (sem `caminho`, pergunta onde gravar). Não entra
        na lista de emissão nem gera revisão."""
        from datetime import date

        from estructo.desenho import emitir as emt
        ids = [i for i in documento_ids if i]
        e = next((x for x in (self.projeto.edificios if self.projeto else [])
                  if any(d.id in ids for d in x.documentos)), None)
        if e is None:
            return None
        if caminho is None:
            from PySide6.QtWidgets import QFileDialog
            nome = f"Memorial {(nivel or 'detalhado').lower()}"
            caminho, _ = QFileDialog.getSaveFileName(self, nome, f"{nome}.pdf", "PDF (*.pdf)")
            if not caminho:
                return None
        avisos = emt.memorial_da_selecao(self.projeto, e, ids, caminho, date.today().strftime("%d/%m/%Y"),
                                         self._processamentos_do_memorial(e), nivel)
        gravou = not any(a.startswith("Nenhum elemento") for a in avisos)
        self.statusBar().showMessage((f"Memorial detalhado gravado em {caminho}" if gravou else avisos[-1])
                                     + (f"; {len(avisos)} aviso(s)" if gravou and avisos else ""), 8000)
        return avisos

    def verificar_detalhe(self, documento_id: str) -> bool:
        """P.7j (DOC-17): marca o detalhe como verificado e detalhado (menu do detalhe na pasta ou o editor). Não mexe
        no desenho, por isso não marca folha para atualizar."""
        from estructo.desenho import verificacao as vf
        from estructo.modelo import comandos as cm
        e = next((x for x in (self.projeto.edificios if self.projeto else []) if any(d.id == documento_id
                                                                                       for d in x.documentos)), None)
        if e is None:
            return False
        try:
            ok = self._executar_dominio(vf.verificar(e, documento_id))
        except cm.ComandoRecusado as recusa:
            self.statusBar().showMessage(str(recusa), 5000)
            return False
        if ok:
            nome = next(d.nome for d in e.documentos if d.id == documento_id)
            self.statusBar().showMessage(f"{nome} verificado", 5000)
        return ok

    def _confirmar_reedicao(self, nome: str, aviso: str) -> bool:
        """DOC-22: a caixa que avisa, ao salvar, que o detalhe já foi verificado ou emitido."""
        resposta = QMessageBox.question(self, f"Salvar {nome}", f"{aviso}\n\nSalvar a edição?")
        return resposta == QMessageBox.StandardButton.Yes

    # EM.9 (13/12/2026, Eng. Rodrigo: abrir a folha «quase instantâneo»): os desenhos das folhas preparados numa
    # linha de fundo (`estructo_ui.folha.preparo_folhas`), um pouco depois de abrir o projeto ou de mudar um documento
    # (a espera deixa a abertura, o 3D e a miniatura passarem primeiro)
    ESPERA_PREPARO_FOLHAS_MS = 1500

    def pedir_preparo_das_folhas(self) -> None:
        from PySide6.QtCore import QTimer
        temporizador = getattr(self, "_temporizador_preparo_folhas", None)
        if temporizador is None:
            temporizador = self._temporizador_preparo_folhas = QTimer(self)
            temporizador.setSingleShot(True)
            temporizador.setInterval(self.ESPERA_PREPARO_FOLHAS_MS)
            temporizador.timeout.connect(self._preparar_folhas_agora)
        temporizador.start()

    def preparo_das_folhas(self):
        from estructo_ui.folha.preparo_folhas import PreparoDasFolhas
        preparo = getattr(self, "_preparo_folhas", None)
        if preparo is None:
            preparo = self._preparo_folhas = PreparoDasFolhas()
        return preparo

    def _preparar_folhas_agora(self) -> None:
        if getattr(self, "_emitindo", False):       # EM.12: durante a emissão, não; ela pede de novo no fim
            return
        if self.projeto is not None:
            self.preparo_das_folhas().pedir(self.projeto)
            self._caixas_em_fatias()

    FATIA_CAIXAS_MS = 8

    def _caixas_em_fatias(self) -> None:
        """GD.13 (14/12/2026): a caixa de cada documento posto nas folhas (`folha.caixa_ocupada`), contada em fatias
        de ~8 ms com a tela parada, no guardado do modelo que passa de uma operação a outra (`folha.memoria(chave)`):
        abrir uma folha não conta mais as caixas dos detalhes dela (OBRA-3, pilares: ~1/4 do abrir)."""
        from PySide6.QtCore import QTimer
        projeto, chave = self.projeto, self.chave_memoria_folhas()
        if projeto is None:
            return

        def passos():
            from estructo.desenho import folha as fl
            from estructo.desenho import perspectivas_folha as pf
            from estructo.desenho import relacao_prancha as rp
            from estructo.desenho.emitir import CONTEUDOS_DE_PLANTA
            from estructo.modelo.documentos_sob_demanda import itens_crus, montado
            from estructo_ui.folha import desenho_vista as dv
            criterios = getattr(projeto, "criterios_pranchas", None)
            preparo = self.preparo_das_folhas()
            for _ in range(2000):              # depois do preparo: ele monta os documentos e faz os DXF
                if not preparo.ocupado():
                    break
                yield "esperar"
            perspectivas = []
            for e in list(projeto.edificios):
                # só os documentos já montados (o preparo das folhas monta os das folhas; aqui nada se lê do arquivo)
                docs = {d.id: d for d in itens_crus(e.documentos) if montado(d)}
                conteudo = {f.id: getattr(f, "conteudo", None) for f in getattr(e, "folhas", ()) or ()}
                for v in list(e.vistas_folha):
                    d = docs.get(v.documento_id)
                    if d is not None:
                        fl.caixa_ocupada(d)
                        fl._referencia(d)
                        if conteudo.get(v.folha_id) == fl.CONTEUDO_VIGAS_PROTENDIDAS:
                            rp.cantos_dos_objetos(d)        # GD.25: o lugar das tabelas entre os objetos dos detalhes
                        if pf.e_perspectiva(fl.na_folha(d, criterios)):
                            cinzas = conteudo.get(v.folha_id) in CONTEUDOS_DE_PLANTA + ("Cortes",)
                            perspectivas.append((e, d, (float(v.escala), bool(cinzas))))
                        yield None
            # o molde das perspectivas (a imagem só na linha da tela), um por vez, quando o preparo deixou o DXF pronto
            for e, d, estilo in perspectivas:
                for _ in range(200):
                    if dv.dxf_pronto(d, criterios, e):
                        break
                    yield "esperar"
                else:
                    continue
                dv.molde_do_documento(d, criterios, dv.PRETO, e, estilo)
                yield None

        gerador = passos()
        self._caixas_gerador = gerador

        def fatia():
            import time as _t
            from estructo.desenho import folha as fl
            if getattr(self, "_caixas_gerador", None) is not gerador or self.projeto is not projeto \
                    or self.chave_memoria_folhas() != chave:
                return                                  # outra passada (ou o modelo mudou por fora): esta para
            fim = _t.perf_counter() + self.FATIA_CAIXAS_MS / 1000
            with fl.memoria(chave):
                for passo in gerador:
                    if passo == "esperar":              # o preparo ainda faz o DXF da perspectiva
                        QTimer.singleShot(300, fatia)
                        return
                    if _t.perf_counter() >= fim:
                        QTimer.singleShot(0, fatia)
                        return
            self._caixas_gerador = None
        QTimer.singleShot(0, fatia)

    def _trocar_preparo_das_folhas(self) -> None:
        """Projeto novo (ou nenhum): a passada do anterior para e os desenhos dele saem da memória."""
        from estructo_ui.folha import desenho_vista as dv
        preparo = getattr(self, "_preparo_folhas", None)
        if preparo is not None:
            preparo.pedir(None)
        dv.esquecer_moldes()
        if self.projeto is not None:
            self.pedir_preparo_das_folhas()

    def redesenhar_folhas(self) -> None:
        """As folhas abertas depois de uma mudança no modelo. EM.10 (13/12/2026): só a folha à frente se redesenha na
        hora; as outras ficam marcadas e se redesenham quando a aba for mostrada (`AbaFolha.showEvent`). Com 8 folhas
        abertas, mover um detalhe redesenhava as 8."""
        from estructo.desenho import folha as fl
        from estructo_ui.folha.vista_folha import AbaFolha
        atual = self.abas_centrais.currentWidget()
        # E2 (11/12/2026): as folhas abertas dividem as caixas dos documentos; GD.13: as de antes, se valem
        with fl.memoria(self.chave_memoria_folhas()):
            for i in range(1, self.abas_centrais.count()):
                aba = self.abas_centrais.widget(i)
                if isinstance(aba, AbaFolha):
                    if aba is atual or aba.isVisible():
                        aba.redesenhar_pendente = False
                        aba.vista.redesenhar()
                    else:
                        aba.redesenhar_pendente = True

    def fechar_editor(self, indice: int) -> None:
        from estructo_ui.folha.vista_folha import AbaFolha
        if indice > 0:
            editor = self.abas_centrais.widget(indice)
            if isinstance(editor, EditorEmConstrucao) and not self._pode_sair_do_modelador():
                return
            if isinstance(editor, AbaFolha) and not self._pode_fechar_folha(editor):   # o X da aba = «Sair»
                return
            self._remover_aba(indice)

    def _remover_aba(self, indice: int) -> None:
        if indice > 0:
            editor = self.abas_centrais.widget(indice)
            self.abas_centrais.removeTab(indice)
            if isinstance(editor, EditorEmConstrucao):
                editor.fechar_vistas3d()
            editor.deleteLater()

    def _pode_sair_do_modelador(self) -> bool:
        """J.23 (pedido de 11/11/2026 22h33): sair do modelador com alterações pergunta se salva. Salvar grava (pede o
        arquivo se for o primeiro); Fechar sem salvar só fecha (as alterações continuam no projeto aberto); Cancelar
        fica no modelador."""
        if not self.ha_alteracoes():
            return True
        resposta = self._perguntar_sair_do_modelador()
        if resposta == "salvar":
            return self.salvar_projeto()
        return resposta == "fechar"

    def _perguntar_sair_do_modelador(self) -> str:
        """"salvar", "fechar" (sem salvar) ou "cancelar"."""
        caixa = QMessageBox(QMessageBox.Icon.Question, "Sair do modelador",
                            f"Salvar as alterações em '{self.nome_do_projeto()}' antes de sair do modelador?",
                            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Cancel, self)
        caixa.setObjectName("caixaSairModelador")
        sem_salvar = caixa.addButton("Fechar sem salvar", QMessageBox.ButtonRole.DestructiveRole)
        caixa.setDefaultButton(QMessageBox.StandardButton.Save)
        caixa.exec()
        if caixa.clickedButton() is sem_salvar:
            return "fechar"
        if caixa.standardButton(caixa.clickedButton()) == QMessageBox.StandardButton.Save:
            return "salvar"
        return "cancelar"

    def no_editor(self) -> bool:
        return self.abas_centrais.currentIndex() > 0

    def _aplicar_perfil_de_area(self) -> None:
        """Perfil de área de trabalho: no Início, Itens da pasta e barra de estado de navegação;
        no editor, Propriedades e a barra de estado de desenho (decisões 3 e 5 do estudo)."""
        editor = self.no_editor()
        self.painel_itens.setVisible(not editor)
        self.painel_propriedades.setVisible(editor)
        if editor and not getattr(self, "_perfil_editor", False):
            # D.2R: ao entrar no modelador, Propriedades na proporção do Revit (≈ 13 % da tela); o painel Edifícios
            # começa recolhido numa faixa fina (Eng. Rodrigo, 09/11/2026: mais área útil)
            self.resizeDocks([self.painel_propriedades], [LARGURA_PROPRIEDADES], Qt.Orientation.Horizontal)
            self.recolher_painel_projeto()
        elif not editor and getattr(self, "_perfil_editor", False) and self.painel_projeto_recolhido:
            self.expandir_painel_projeto()                      # fora do modelador, a árvore volta inteira
        self._perfil_editor = editor
        from estructo_ui.folha.vista_folha import AbaFolha
        aba = self.abas_centrais.currentWidget()
        if isinstance(aba, AbaFolha):
            self.propriedades_da_folha(aba)
        elif getattr(self, "marcas", None) is not None and self.marcas.fora_do_painel():      # AS.2n: a peça de aço ainda escolhida
            self._selecionar_do_3d(self._selecao_3d)
        elif getattr(getattr(self, "inspector", None), "painel_externo", None) is not None:
            self.inspector.limpar()
        self._navegacao_visivel = not editor
        self._mostrar_estado_navegacao(self.statusBar().currentMessage())
        for w in self._estado_de_editor:
            w.setVisible(editor)
        self._atualizar_estado_navegacao()

    def _atualizar_estado_navegacao(self) -> None:
        alvo = self.vista_principal.alvo
        if self.projeto is None or alvo is None:
            self.estado_navegacao.setText("")
            return
        partes = alvo.local.split(" › ") if alvo.local else []
        rotulo = "Obra" if partes == [self._rotulos.get("")] else "Edifício"
        texto = f"{rotulo}: {partes[0]}" if partes else ""
        if len(partes) > 1:
            texto += f"   Pavimento: {partes[1]}"
        self.estado_navegacao.setText(f"{texto}   Item: {alvo.titulo}".strip())

    def _atualizar_no_criterios(self) -> None:
        no = self.nos["Critérios"]
        no.removeRows(0, no.rowCount())
        n = len(self.projeto.criterios) if self.projeto else 0
        no.setText(f"Critérios ({n} sobrescrita{'s' if n != 1 else ''})" if n else "Critérios")
        if self.projeto is None:
            return
        item = QStandardItem(icone("info"), "Durabilidade e incêndio")
        item.setData(("durabilidade",))
        no.appendRow(item)

    def _atualizar_no_materiais(self) -> None:
        no = self.nos["Materiais"]
        no.removeRows(0, no.rowCount())
        for m in (self.projeto.materiais if self.projeto else []):
            item = QStandardItem(icone("materiais"), m.nome)
            item.setData(("material", m.id))
            no.appendRow(item)
        no = self.nos["Seções"]
        no.removeRows(0, no.rowCount())
        for s in (self.projeto.secoes if self.projeto else []):
            item = QStandardItem(icone("viga"), s.nome)
            item.setData(("secao", s.id))
            no.appendRow(item)

    def _ao_clicar_duas_vezes(self, indice) -> None:
        item = self.modelo_arvore.itemFromIndex(indice)
        dado = item.data() if item is not None else None
        if item is self.nos["Edifícios"]:
            self.editar_edificio()
        elif item is self.nos["Materiais"] or (isinstance(dado, tuple) and dado[0] == "material"):
            self.editar_materiais()
        elif item is self.nos["Seções"] or (isinstance(dado, tuple) and dado[0] == "secao"):
            self.editar_secoes()
        elif item is self.nos["Critérios"]:
            self.editar_criterios()
        elif dado == ("durabilidade",):
            self.editar_durabilidade()
        elif isinstance(dado, tuple) and dado[0] == "pavimento":
            self.abrir_modelador(dado)
        elif isinstance(dado, tuple) and dado[0] == "edificio":
            self.editar_edificio(dado[1])
        elif isinstance(dado, tuple) and dado[0] == "grupo" and dado[-1] == "dados":
            self.editar_edificio(dado[1])
        elif isinstance(dado, tuple) and dado[0] == "grupo" and dado[-1] == "criterios_pavimento":
            self.editar_criterios()
        elif isinstance(dado, tuple) and dado[0] in ("grupo", "pasta_edificio"):
            self.abrir_editor(alvo_do_item(dado, self._rotulos))


class _Desenho3D:
    """IU.F42 (11/12/2026): a miniatura 3D de um edifício desenhada numa linha própria (`threading`, sem Qt além do
    QImage, que é reentrante). A cena já vem montada da linha da interface (`miniaturas_modelo.preparar_3d`): a linha
    não lê o modelo. A coleta de lixo só roda na linha da interface (`coleta_lixo.instalar`, no app.py e no conftest),
    como na gravação da cópia de recuperação (IU.F35): nenhum objeto do Qt é destruído nesta linha."""

    def __init__(self, origem: tuple, projeto, desenho) -> None:
        import threading
        self.origem, self.projeto, self.desenho = origem, projeto, desenho
        self.imagem = None
        self.erro: BaseException | None = None
        self.linha = threading.Thread(target=self._rodar, name="miniatura-3d")
        self.linha.start()

    def _rodar(self) -> None:
        from estructo.prioridade import baixa_prioridade
        baixa_prioridade()                  # M11: a miniatura cede a vez à tela (`estructo.prioridade`)
        try:
            self.imagem = self.desenho()
        except Exception as erro:       # noqa: BLE001  volta à linha da interface como aviso na barra de estado
            self.erro = erro
        finally:
            self.desenho = None
