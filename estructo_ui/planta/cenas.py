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
    "vazios", "contornos_furo_viga", "pontos_auto_furo", "itens_capitel", "itens_corte", "itens_desenho",
    "itens_referencia_bloqueada", "itens_marcadores", "_arestas_laje", "_chaves_desenhos", "_desenhos_mantidos",
    "_estilo_pintado", "_faces_apoios", "_lajes_circulo_ao_lado", "_lajes_com_carga", "_marca_desenhos", "_partes",
    "_pilares_na_fundacao", "_secoes_postas", "caixa_cortes",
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
# o estado da vista que o desenho mexe e que não é da cena (é do pavimento à vista): guardado e reposto em volta
ESTADO_DA_VISTA = ("selecao", "_referencias_valor", "_encontros_guardados", "grips_vertice", "grips_corte",
                   "_esquema_conferido")


class CenasGuardadasMixin:
    guardar_cenas = False          # a janela liga na planta de trabalho do modelador
    _geracao_cenas = 0
    _cenas_guardadas: OrderedDict | None = None
    ultima_troca: str | None = None     # «rapida», «por partes» ou «inteira» (medida e testes)

    def _estado_do_desenho(self, nomes) -> dict:
        """Os nomes que a vista tem (as memórias preguiçosas, como `_faces_apoios`, podem ainda não existir)."""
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
        alvo = self.proximo_a_pre_aquecer()
        if alvo is not None:
            self.pre_aquecer(alvo)

    def proximo_a_pre_aquecer(self) -> str | None:
        """O pavimento cuja cena vale montar agora: sem cena guardada ou com cena velha, do mais perto do pavimento à
        vista para o mais longe; None se nada falta, se a vista está ocupada ou se o orçamento não cabe mais uma."""
        if (not self.guardar_cenas or self.edificio is None or self.pavimento_ativo is None
                or self.comando is not None or getattr(self, "_partes", None) is None or self.tem_temporarias
                or self._arrasto_rotulo is not None or self._arrasto_corte is not None
                or self._arrasto_vertice is not None or self._grip_pendente is not None
                or getattr(self, "_caixa", None) is not None or getattr(self, "_redesenhar_ao_aparecer", False)
                or self._contexto_das_partes() is None):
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
        """Monta fora da tela a cena de `pavimento_id` (inteira, ou por partes sobre a cena velha dele) e a guarda; o
        pavimento à vista fica como estava (cena, estado do desenho, seleção, grip e marcador)."""
        if pavimento_id == self.pavimento_ativo or not self.guardar_cenas:
            return False
        nomes_visivel = ESTADO_DA_CENA + ESTADO_DA_VISTA
        visivel = self._estado_do_desenho(nomes_visivel)
        cena_visivel, pav_visivel = self.cena, self.pavimento_ativo
        fixos = self._itens_fixos()
        guardada = self._cenas_guardadas.pop(pavimento_id, None) if self._cenas_guardadas else None
        feita = None
        for item in fixos:                      # o redesenho tira os fixos da cena dele (a de fora da tela)
            if item.scene() is cena_visivel:
                cena_visivel.removeItem(item)
        try:
            if guardada is not None:
                self.cena = guardada["cena"]
                self._repor_estado(guardada["estado"], ESTADO_DA_CENA)
                self.selecao = guardada["selecao"]
            else:
                self.cena = CenaPlanta(self)
                self._partes = None
                self.itens_marcadores = []      # os do pavimento à vista ficam na cena dele
            self.pavimento_ativo = pavimento_id
            self._redesenhar_sem_invalidar()
            for item in fixos:
                if item.scene() is self.cena:
                    self.cena.removeItem(item)
            if self._partes is not None:
                feita = {"cena": self.cena, "geracao": self._geracao_cenas, "selecao": self.selecao,
                         "zoom": getattr(self, "_escala", None),
                         "estado": self._estado_do_desenho(ESTADO_DA_CENA),
                         "bytes": self._itens_da_cena(self._partes) * BYTES_POR_ITEM}
        finally:
            if feita is None and self.cena is not cena_visivel:     # não deu (contexto, erro): a cena montada sai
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
                self._cenas_guardadas[pavimento_id] = feita
                self._cenas_guardadas.move_to_end(pavimento_id, last=False)    # a primeira a sair no orçamento
                self._respeitar_orcamento()
            self.apagar_brilho()
            self._desenhar_previa_ia()          # a prévia da IA é do pavimento à vista
            self._mostrar_grip()
            self._atualizar_marcador()
        return feita is not None

    def invalidar_cenas(self) -> None:
        """O modelo ou a vista mudou: nenhuma cena guardada volta sem passar pelo redesenho por partes."""
        self._geracao_cenas += 1

    def esquecer_cenas(self) -> None:
        """Larga todas as cenas guardadas (outro edifício, vista fechada)."""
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
        existentes = self._ids_existentes()
        self.selecao = frozenset(i for i in self.selecao if i in existentes or not self.figuras)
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
