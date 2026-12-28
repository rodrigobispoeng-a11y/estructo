"""M2b (12/12/2026, modelador abaixo de 100 ms): uma cena guardada por pavimento na planta do modelador.

Ao sair de um pavimento, a cena do Qt dele fica guardada com o estado da vista que o desenho preenche (figuras, itens
por elemento, rótulos, partes do redesenho MS.2). Ao voltar:
- nada mudou desde que foi guardada (mesma geração da vista, mesmo contexto de desenho e mesmo zoom): a cena volta
  como estava e só o transitório é refeito (seleção, marcadores da consistência, grip, prévia da IA);
- o modelo ou o contexto mudou: a cena guardada volta e o redesenho por partes do MS.2 refaz só as figuras que
  mudaram (o mesmo desenho do zero, conferido nos testes do MS.2).

A geração (`_geracao_cenas`) sobe em toda diferença aplicada e em todo `redesenhar` pedido de fora; a troca de
pavimento não a muda. É conservadora: qualquer mudança invalida todas as cenas guardadas para o caminho rápido.
As cenas guardadas respeitam um orçamento em bytes (estimado pelos itens); passou dele, sai a usada há mais tempo.
Só a planta de trabalho do modelador liga (`guardar_cenas`): as plantas de miniatura, folha e exportação não guardam.
"""
from __future__ import annotations

import os
import time
from collections import OrderedDict

from estructo_ui.planta.comum import CenaPlanta

# Orçamento das cenas guardadas (MB) e custo estimado de um item da cena (bytes: objeto C++ do Qt, caminho, invólucro
# do Python e as entradas nos dicionários da vista), medido na OBRA-7 (privado/DESEMPENHO/m2b, 12/12/2026)
ORCAMENTO_CENAS_MB = float(os.environ.get("ESTRUCTO_ORCAMENTO_CENAS_MB", "320"))
BYTES_POR_ITEM = 12_000

# o que o desenho da planta preenche na vista e que pertence à cena de um pavimento (conferido com um diff de
# `vars(vista)` antes e depois de trocar de pavimento na OBRA-7)
ESTADO_DA_CENA = (
    "figuras", "itens", "rotulos", "rotulos_dim", "partes_rotulo", "marcas_nivel_itens", "linhas_vizinhos",
    "vazios", "contornos_furo_viga", "pontos_auto_furo", "itens_capitel", "itens_paineis", "itens_corte", "itens_desenho",
    "itens_referencia_bloqueada", "itens_marcadores", "_arestas_laje", "_chaves_desenhos", "_desenhos_mantidos",
    "_estilo_pintado", "_lajes_circulo_ao_lado", "_lajes_com_carga", "_marca_desenhos", "_partes",
    "_pilares_na_fundacao", "_secoes_postas", "caixa_cortes", "_cargas_guardadas", "_claros",
)


# M2b2 (12/12/2026, cartão do Eng. Rodrigo «Com a máquina parada, um por vez»): com o mouse parado e sem botão há
# PARADA_PARA_PRE_AQUECER_S, a planta monta (fora da tela) a cena de um pavimento ainda sem cena guardada, ou com cena
# velha; um por volta do temporizador, e nada enquanto o mouse anda. Um pavimento em curso não se interrompe no meio
# (100–600 ms na OBRA-7)
PARADA_PARA_PRE_AQUECER_S = 1.5
# IU.F74 (13/12/2026): «parada» é também sem comando e sem entrada na planta. Clique sem mexer o mouse, tecla, roda,
# comando pelo teclado (Ctrl+Z) ou pela IA não mexem no cursor: o relógio volta a zero com qualquer entrada no canvas e
# com qualquer mudança da geração, do pavimento ou da seleção (OBRA-7: o pré-aquecimento caía logo depois do comando)
INTERVALO_PRE_AQUECER_MS = 400
# Item 7 do 3º ranking (13/12/2026, OBRA-7: um pavimento pré-aquecido parava a tela 0,1–1,3 s de uma vez; o comando
# logo depois esperava o bloco inteiro): o redesenho fora da tela anda em passos (`estructo_ui.planta.passos`) de até
# PASSO_PRE_AQUECER_MS e devolve a vez à tela entre um passo e outro; a primeira entrada do usuário pausa a montagem
# (ela continua na próxima parada) e qualquer mudança do modelo ou da vista a larga
PASSO_PRE_AQUECER_MS = 8.0
# o estado da vista que o desenho mexe e que não é da cena (é do pavimento à vista): guardado e reposto em volta
ESTADO_DA_VISTA = ("selecao", "_referencias_valor", "_encontros_guardados", "grips_vertice", "grips_corte",
                   "_esquema_conferido")


class CenasGuardadasMixin:
    _aquecendo = False             # montando fora da tela a cena de outro pavimento
    guardar_cenas = False          # a janela liga na planta de trabalho do modelador
    _geracao_cenas = 0
    _cenas_guardadas: OrderedDict | None = None
    ultima_troca: str | None = None     # «rapida», «por partes» ou «inteira» (medida e testes)

    def _estado_do_desenho(self, nomes) -> dict:
        """Os nomes que a vista tem (as memórias preguiçosas podem ainda não existir)."""
        dados = vars(self)
        return {nome: dados[nome] for nome in nomes if nome in dados}

    def _repor_estado(self, estado: dict, nomes) -> None:
        """Põe o estado guardado; o nome que não existia quando foi guardado volta a não existir (o padrão da classe)."""
        dados = vars(self)
        for nome in nomes:
            if nome in estado:
                setattr(self, nome, estado[nome])
            elif nome in dados:
                delattr(self, nome)

    def ligar_pre_aquecimento(self) -> None:
        """Liga o temporizador que monta as cenas dos outros pavimentos com a máquina parada (planta de trabalho)."""
        from PySide6.QtCore import QTimer
        if getattr(self, "_relogio_pre_aquecer", None) is not None:
            return
        self._relogio_pre_aquecer = QTimer(self)
        self._relogio_pre_aquecer.setInterval(INTERVALO_PRE_AQUECER_MS)
        self._relogio_pre_aquecer.timeout.connect(self._volta_do_pre_aquecimento)
        self._relogio_pre_aquecer.start()
        canvas = getattr(self, "canvas", None)
        if canvas is not None:
            self._vigia_de_entrada = _VigiaDeEntrada(self)
            for alvo in (canvas, getattr(canvas, "viewport", lambda: None)()):
                if alvo is not None:
                    alvo.installEventFilter(self._vigia_de_entrada)

    def marcar_atividade(self) -> None:
        """O usuário (ou um comando) mexeu agora: o pré-aquecimento espera PARADA_PARA_PRE_AQUECER_S de novo."""
        self._parado_desde = time.monotonic()

    def _maquina_parada(self) -> bool:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QCursor
        from PySide6.QtWidgets import QApplication
        agora = time.monotonic()
        posicao = QCursor.pos()
        marca = (self._geracao_cenas, getattr(self, "pavimento_ativo", None), id(getattr(self, "selecao", None)),
                 getattr(self, "comando", None))
        if (posicao != getattr(self, "_cursor_parado", None) or marca != getattr(self, "_marca_parada", None)
                or QApplication.mouseButtons() != Qt.MouseButton.NoButton
                or QApplication.activePopupWidget() is not None):
            self._cursor_parado, self._marca_parada, self._parado_desde = posicao, marca, agora
            return False
        return agora - getattr(self, "_parado_desde", agora) >= PARADA_PARA_PRE_AQUECER_S

    def _volta_do_pre_aquecimento(self) -> None:
        if not self._maquina_parada() or not self.isVisible():
            return
        self._andar_pre_aquecimento()

    def _andar_pre_aquecimento(self) -> None:
        """Um passo do pré-aquecimento (item 7): continua a cena em montagem, ou começa a do próximo pavimento; sem
        terminar, pede a vez de novo logo depois dos eventos pendentes da tela."""
        from PySide6.QtCore import QTimer
        em_curso = getattr(self, "_pre_aquecimento", None)
        if em_curso is not None and not self._pre_aquecimento_vale(em_curso):
            self._largar_pre_aquecimento()
            em_curso = None
        if em_curso is None:
            alvo = self.proximo_a_pre_aquecer()
            if alvo is None:
                return
            em_curso = self._comecar_pre_aquecimento(alvo)
            if em_curso is None:
                return
        elif not self._vista_livre_para_pre_aquecer():
            return
        if not self._passo_do_pre_aquecimento(em_curso, PASSO_PRE_AQUECER_MS):
            QTimer.singleShot(0, self, self._continuar_pre_aquecimento)

    def _continuar_pre_aquecimento(self) -> None:
        if getattr(self, "_pre_aquecimento", None) is None or not self._maquina_parada() or not self.isVisible():
            return                      # pausado: a volta do temporizador retoma na próxima parada
        self._andar_pre_aquecimento()

    def _vista_livre_para_pre_aquecer(self) -> bool:
        return not (not self.guardar_cenas or self.edificio is None or self.pavimento_ativo is None
                    or self.comando is not None or getattr(self, "_partes", None) is None or self.tem_temporarias
                    or self._arrasto_rotulo is not None or self._arrasto_corte is not None
                    or self._arrasto_vertice is not None or self._grip_pendente is not None
                    or getattr(self, "_caixa", None) is not None or getattr(self, "_redesenhar_ao_aparecer", False)
                    or self._contexto_das_partes() is None)

    def proximo_a_pre_aquecer(self) -> str | None:
        """O pavimento cuja cena vale montar agora: sem cena guardada ou com cena velha, do mais perto do pavimento à
        vista para o mais longe; None se nada falta, se a vista está ocupada ou se o orçamento não cabe mais uma."""
        if not self._vista_livre_para_pre_aquecer():
            return None
        guardadas = self._cenas_guardadas or {}
        if self.bytes_das_cenas() >= 0.8 * ORCAMENTO_CENAS_MB * 1024 * 1024:
            return None
        ids = [p.id for p in self.edificio.pavimentos]
        if self.pavimento_ativo not in ids:
            return None
        k = ids.index(self.pavimento_ativo)
        for pav in sorted(ids, key=lambda i: abs(ids.index(i) - k)):
            if pav == self.pavimento_ativo:
                continue
            g = guardadas.get(pav)
            if g is None or g["geracao"] != self._geracao_cenas:
                return pav
        return None

    def pre_aquecer(self, pavimento_id: str) -> bool:
        """Monta fora da tela a cena de `pavimento_id` (inteira, ou por partes sobre a cena velha dele) e a guarda, de
        uma vez; o pavimento à vista fica como estava (cena, estado do desenho, seleção, grip e marcador). O
        temporizador faz o mesmo em passos (`_andar_pre_aquecimento`)."""
        if pavimento_id == self.pavimento_ativo or not self.guardar_cenas:
            return False
        if getattr(self, "_pre_aquecimento", None) is not None:
            self._largar_pre_aquecimento()
        em_curso = self._comecar_pre_aquecimento(pavimento_id)
        return em_curso is not None and self._passo_do_pre_aquecimento(em_curso, None) and em_curso["feita"]

    def _comecar_pre_aquecimento(self, pavimento_id: str) -> dict | None:
        """O estado inicial da cena de `pavimento_id` (a guardada dele, ou uma nova) e o gerador do redesenho dela; a
        conta só anda em `_passo_do_pre_aquecimento`."""
        if pavimento_id == self.pavimento_ativo or not self.guardar_cenas:
            return None
        nomes = ESTADO_DA_CENA + ESTADO_DA_VISTA
        estado = self._estado_do_desenho(nomes)
        guardada = self._cenas_guardadas.pop(pavimento_id, None) if self._cenas_guardadas else None
        if guardada is not None:
            cena = guardada["cena"]
            for nome in ESTADO_DA_CENA:             # a cena guardada volta com o estado dela (o que não havia, sai)
                estado.pop(nome, None)
            estado.update(guardada["estado"])
            estado["selecao"] = guardada["selecao"]
        else:
            cena = CenaPlanta(self)
            estado["_partes"] = None
            estado["itens_marcadores"] = []        # os do pavimento à vista ficam na cena dele
        contexto = self._contexto_das_partes()
        self._pre_aquecimento = {
            "pavimento": pavimento_id, "cena": cena, "estado": estado, "gerador": None, "cores": None,
            "feita": False, "marca": (self._geracao_cenas, id(self.edificio), self.pavimento_ativo,
                                      None if contexto is None else contexto[3:])}
        return self._pre_aquecimento

    def _pre_aquecimento_vale(self, em_curso: dict) -> bool:
        """A montagem em curso ainda serve: nada mudou no modelo nem na vista desde que começou (a geração sobe em
        toda diferença e em todo redesenho pedido de fora; o resto do contexto do desenho, igual)."""
        contexto = self._contexto_das_partes()
        return em_curso["marca"] == (self._geracao_cenas, id(self.edificio), self.pavimento_ativo,
                                     None if contexto is None else contexto[3:])

    def _largar_pre_aquecimento(self) -> None:
        em_curso = getattr(self, "_pre_aquecimento", None)
        self._pre_aquecimento = None
        if em_curso is None:
            return
        gerador = em_curso["gerador"]
        if gerador is not None:
            gerador.close()
        if em_curso["cena"] is not self.cena:
            em_curso["cena"].clear()
            em_curso["cena"].deleteLater()

    def _passo_do_pre_aquecimento(self, em_curso: dict, limite_ms: float | None) -> bool:
        """Anda a montagem até `limite_ms` (None: até o fim) com a cena dela no lugar da cena à vista, e põe de volta a
        cena e o estado à vista. Devolve True quando a montagem acabou (guardada, ou largada por erro ou contexto)."""
        import time
        nomes_visivel = ESTADO_DA_CENA + ESTADO_DA_VISTA
        visivel = self._estado_do_desenho(nomes_visivel)
        cena_visivel, pav_visivel = self.cena, self.pavimento_ativo
        externas = self._cores_fixas
        # os fixos (brilho e grips) ficam na cena à vista: só o último passo do redesenho os põe na cena dele, e eles
        # voltam logo abaixo (tirá-los e repô-los a cada passo mudaria a ordem de empilhamento na tela)
        fixos = self._itens_fixos()
        acabou = False
        feita = None
        self._aquecendo = True              # IU.TM3: a cota da viga escolhida é da planta à vista e não acompanha esta cena
        try:
            self.cena = em_curso["cena"]
            self.pavimento_ativo = em_curso["pavimento"]
            self._repor_estado(em_curso["estado"], nomes_visivel)
            self._esquema_conferido = False     # J.14b, como em `_redesenhar_sem_invalidar`
            if externas is None:
                if em_curso["cores"] is None:
                    em_curso["cores"] = self._cores_do_esquema()
                self._cores_fixas = em_curso["cores"]
            if em_curso["gerador"] is None:
                em_curso["gerador"] = self._passos_do_redesenho(None, com_fixos=False)
            gerador = em_curso["gerador"]
            fim = None if limite_ms is None else time.perf_counter() + limite_ms / 1000.0
            while True:
                try:
                    next(gerador)
                except StopIteration:
                    acabou = True
                    break
                if fim is not None and time.perf_counter() > fim:
                    break
            if acabou:
                for item in fixos:
                    if item.scene() is self.cena:
                        self.cena.removeItem(item)
                if self._partes is not None:
                    feita = {"cena": self.cena, "geracao": self._geracao_cenas, "selecao": self.selecao,
                             "zoom": getattr(self, "_escala", None),
                             "estado": self._estado_do_desenho(ESTADO_DA_CENA),
                             "bytes": self._itens_da_cena(self._partes) * BYTES_POR_ITEM}
            else:
                em_curso["estado"] = self._estado_do_desenho(nomes_visivel)
        except BaseException:
            acabou = True
            raise
        finally:
            self._aquecendo = False
            self._cores_fixas = externas
            if acabou:
                self._pre_aquecimento = None
                em_curso["feita"] = feita is not None
                if feita is None and self.cena is not cena_visivel:     # não deu (contexto, erro): a cena sai
                    self.cena.clear()
                    self.cena.deleteLater()
            for item in fixos:
                if item.scene() is not None and item.scene() is not cena_visivel:
                    item.scene().removeItem(item)
            self.cena, self.pavimento_ativo = cena_visivel, pav_visivel
            self._repor_estado(visivel, nomes_visivel)
            for item in fixos:
                if item.scene() is None:
                    cena_visivel.addItem(item)
            if feita is not None:
                if self._cenas_guardadas is None:
                    self._cenas_guardadas = OrderedDict()
                self._cenas_guardadas[em_curso["pavimento"]] = feita
                self._cenas_guardadas.move_to_end(em_curso["pavimento"], last=False)    # a primeira a sair
                self._respeitar_orcamento()
            if acabou:
                self.apagar_brilho()
                self._desenhar_previa_ia()          # a prévia da IA é do pavimento à vista
                self._mostrar_grip()
                self._atualizar_marcador()
        return acabou

    def invalidar_cenas(self) -> None:
        """O modelo ou a vista mudou: nenhuma cena guardada volta sem passar pelo redesenho por partes."""
        self._geracao_cenas += 1

    def esquecer_cenas(self) -> None:
        """Larga todas as cenas guardadas (outro edifício, vista fechada)."""
        self._largar_pre_aquecimento()
        guardadas = self._cenas_guardadas
        self._cenas_guardadas = None
        if guardadas:
            for g in guardadas.values():
                g["cena"].clear()
                g["cena"].deleteLater()

    def bytes_das_cenas(self) -> int:
        return sum(g["bytes"] for g in (self._cenas_guardadas or {}).values())

    @staticmethod
    def _itens_da_cena(partes: dict) -> int:
        n = sum(len(seg[2]) for seg in partes["figuras"])
        n += len(partes.get("resto") or ())
        n += len((partes.get("vazios") or ((), ()))[1])        # IU.F91: os X dos vazios mantidos
        n += sum(len(itens) for _v, itens in (partes.get("paineis") or ((), ()))[1])       # MT.2i: os painéis mantidos
        n += sum(len(i) for i in (partes.get("eixos") or ((), {}, ()))[1].values())   # IU.F91b: os eixos mantidos
        n += sum(len(seg[3]) for seg in partes.get("desenhos") or () if len(seg) > 3)
        return n

    def _guardar_cena_atual(self) -> bool:
        """Guarda a cena do pavimento ativo (só a desenhada por partes, no contexto comum). False: não guardou e a
        cena atual serve para o próximo pavimento, como antes."""
        if not self.guardar_cenas or self.pavimento_ativo is None:
            return False
        partes = getattr(self, "_partes", None)
        if partes is None or not isinstance(self.cena, CenaPlanta) or partes["contexto"][0] != id(self.cena):
            return False
        fixos = self._itens_fixos()
        for item in fixos:
            if item.scene() is self.cena:
                self.cena.removeItem(item)
        guardada = {
            "cena": self.cena, "geracao": self._geracao_cenas, "selecao": self.selecao,
            "zoom": getattr(self, "_escala", None),
            "estado": self._estado_do_desenho(ESTADO_DA_CENA),
            "bytes": self._itens_da_cena(partes) * BYTES_POR_ITEM,
        }
        if self._cenas_guardadas is None:
            self._cenas_guardadas = OrderedDict()
        self._largar_cena_guardada(self.pavimento_ativo)
        self._cenas_guardadas[self.pavimento_ativo] = guardada
        self._cenas_guardadas.move_to_end(self.pavimento_ativo)
        self._respeitar_orcamento()
        return True

    def _largar_cena_guardada(self, pavimento_id) -> None:
        guardada = self._cenas_guardadas.pop(pavimento_id, None) if self._cenas_guardadas else None
        if guardada is not None and guardada["cena"] is not self.cena:
            guardada["cena"].clear()
            guardada["cena"].deleteLater()

    def _respeitar_orcamento(self) -> None:
        guardadas = self._cenas_guardadas
        limite = ORCAMENTO_CENAS_MB * 1024 * 1024
        while guardadas and sum(g["bytes"] for g in guardadas.values()) > limite:
            _pav, velha = guardadas.popitem(last=False)          # a usada há mais tempo
            velha["cena"].clear()
            velha["cena"].deleteLater()

    def _trocar_cena(self, cena) -> None:
        self.cena = cena
        self.canvas.setScene(cena)

    def _cena_do_pavimento(self, pavimento_id: str, guardou: bool) -> None:
        """Depois de `pavimento_ativo` mudar: põe a cena guardada do pavimento (rápida ou por partes) ou uma cena nova,
        e desenha o que for preciso."""
        # a posição das barras de rolagem (escondidas) é a da tela, em pixels: repostas depois do desenho, a vista fica
        # onde estava, como na troca de sempre (a mesma cena com outra caixa); o centerOn arredondava meio pixel
        barras = (self.canvas.horizontalScrollBar(), self.canvas.verticalScrollBar())
        posicao = [b.value() for b in barras]
        try:
            self._trazer_cena_do_pavimento(pavimento_id, guardou)
        finally:
            for barra, valor in zip(barras, posicao):
                barra.setValue(valor)

    def _trazer_cena_do_pavimento(self, pavimento_id: str, guardou: bool) -> None:
        guardada = self._cenas_guardadas.pop(pavimento_id, None) if self._cenas_guardadas else None
        if guardada is None:
            if guardou:                         # a cena de antes ficou guardada: este pavimento ganha uma nova
                self._trocar_cena(CenaPlanta(self))
            self.ultima_troca = "inteira"
            self._redesenhar_sem_invalidar()
            return
        if not guardou:
            # a cena atual não fica guardada (isolamento, ocultos, plotagem): os itens fixos saem dela e ela é largada
            for item in self._itens_fixos():
                if item.scene() is self.cena:
                    self.cena.removeItem(item)
            antiga = self.cena
            antiga.clear()
            antiga.deleteLater()
        self._trocar_cena(guardada["cena"])
        self._repor_estado(guardada["estado"], ESTADO_DA_CENA)
        partes = self._partes
        # o zoom de quando a cena saiu do canvas: sem zoom no meio, ela volta com os mesmos pixels (os tracejados de
        # tela dependem do zoom e, como dentro de um pavimento, só se refazem no próximo redesenho)
        rapida = (guardada["geracao"] == self._geracao_cenas and partes is not None
                  and guardada["zoom"] == getattr(self, "_escala", None)
                  and partes["contexto"] == self._contexto_das_partes())
        if not rapida:
            self.ultima_troca = "por partes"
            self._redesenhar_sem_invalidar()
            return
        self.ultima_troca = "rapida"
        externas = self._cores_fixas
        if externas is None:            # as cores saem uma vez, como no redesenho (o estilo pede ~100 vezes)
            self._cores_fixas = self._cores_do_esquema()
        try:
            self._voltar_cena_como_estava(guardada["selecao"])
        finally:
            self._cores_fixas = externas

    def _voltar_cena_como_estava(self, selecao_antes: frozenset) -> None:
        """O fim de `_redesenhar_cena` sem refazer o desenho: o que entrou fora do redesenho sai, o transitório volta."""
        cena = self.cena
        partes = self._partes
        for item in partes.get("avulsos") or ():
            if item.scene() is cena:
                cena.removeItem(item)
        self._arrasto_rotulo = None
        self._arrasto_corte = None
        self.grips_corte = []
        self._arrasto_vertice = None
        self._grip_pendente = None
        self.grips_vertice = []
        existentes = self._ids_existentes(self.selecao) if self.selecao else ()     # IU.F104: sem seleção, nada a conferir
        self.selecao = frozenset(i for i in self.selecao
                                 if (i in existentes or not self.figuras) and self._layer_deixa_escolher(i))
        self._referencias_valor = None
        self._encontros_guardados = None
        # marcadores e linhas temporárias de agora entram como avulsos: o próximo redesenho por partes os tira
        zoom = getattr(self, "_escala", None)
        if partes.get("zoom") != zoom:              # as canetas de tela que dependem do zoom, como o redesenho por partes
            for seg in partes["figuras"]:
                self._canetas_do_zoom(seg[2])
            partes["zoom"] = zoom
        partes["avulsos"] = avulsos = cena.gravados = []
        self._desenhar_linhas_temporarias()
        self._desenhar_marcadores()
        cena.gravados = None
        for item in self._itens_fixos():
            cena.addItem(item)
        self.apagar_brilho()
        self._desenhar_previa_ia()
        cena.gravados = avulsos
        self._estilo_das_partes(set(), selecao_antes)
        self._mostrar_grip()
        self._atualizar_marcador()


def _tipos_de_entrada():
    from PySide6.QtCore import QEvent
    t = QEvent.Type
    return frozenset((t.MouseButtonPress, t.MouseButtonRelease, t.MouseButtonDblClick, t.MouseMove, t.Wheel,
                      t.KeyPress, t.KeyRelease, t.ShortcutOverride))


def _VigiaDeEntrada(vista):
    """Filtro de eventos SÓ no canvas da planta (não na aplicação): qualquer entrada ali zera o relógio da parada."""
    from PySide6.QtCore import QObject

    class Vigia(QObject):
        tipos = _tipos_de_entrada()

        def eventFilter(self, _alvo, evento) -> bool:  # noqa: N802
            if evento.type() in self.tipos:
                vista.marcar_atividade()
            return False

    return Vigia(vista)
