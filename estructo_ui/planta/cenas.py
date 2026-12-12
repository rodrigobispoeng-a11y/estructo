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
