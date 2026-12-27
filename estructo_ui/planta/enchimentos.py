"""Enchimentos das lajes (`VistaPlanta`).

Métodos da `VistaPlanta` (item 10b da revisão de otimização, 27/11/2026), copiados sem mudança de
`planta/vista.py`; a vista herda deste mixin, e `self` é sempre a `VistaPlanta`.
"""
from __future__ import annotations

import math
from PySide6.QtCore import QPointF
from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush
from PySide6.QtGui import QColor
from PySide6.QtGui import QPainterPath
from PySide6.QtGui import QPen
from PySide6.QtGui import QPolygonF
from estructo import planta as pl
from estructo.geometria import formas as fm
from estructo.geometria.poligonos import DENTRO as pg_DENTRO
from estructo.geometria.poligonos import FORA as pg_FORA
from estructo.geometria.poligonos import ponto_no_poligono as pg_ponto_no_poligono
from estructo.geometria.solidos import retangulo_pilar
from estructo_ui.comandos_modelador import COMANDOS_POLIGONO_MODELADOR
from estructo_ui.tema import CORES
from estructo_ui.planta import cubetas_juntas
from estructo_ui.planta.comum import (COMANDOS_ANOTACAO, COMANDOS_CHAMADA, COMANDOS_COTA, COMANDOS_VOLUMETRIA, el_escada_largura)

OPACIDADE_BLOQUEADO = 0.4          # IU.LM1: o elemento em layer bloqueado


class EnchimentosMixin:
    rotulo_enchimento = "Distribuir enchimentos"

    # --- enchimentos das lajes (P.14, pedido de 13/11/2026 16h27) ---------------------------------------------------
    def iniciar_enchimento(self, lajes=(), rotulo: str = "Distribuir enchimentos") -> None:
        """Distribuir enchimentos: os cliques escolhem as lajes (as já selecionadas entram); Enter ou o botão direito
        concluem e a planta volta ao Selecionar."""
        self.ativar_selecionar()
        self.comando = "enchimento"
        self.rotulo_enchimento = rotulo                     # PRE.8: a laje alveolar escolhe as lajes do mesmo modo
        self.lajes_enchimento = [i for i in lajes if self._figura_da_laje(i) is not None]
        self.selecionar(self.lajes_enchimento)
        self._atualizar_selecionar()
        self.canvas.setFocus()

    def iniciar_cubeta(self) -> None:
        """Inserir cubeta: cada clique dentro de uma laje insere uma cubeta com o centro no ponto (snaps valem)."""
        self.ativar_selecionar()
        self.comando = "cubeta"
        self._atualizar_selecionar()
        self.canvas.setFocus()

    def iniciar_justapostas(self) -> None:
        """P.14e: Definir vigotas justapostas: dois cliques dão a linha (no alinhamento da alvenaria, paralela às
        vigotas); cada linha vira um grupo e os blocos se redistribuem. Enter ou botão direito concluem."""
        self.ativar_selecionar()
        self.comando = "justapostas"
        self.base = None
        self._atualizar_selecionar()
        self.canvas.setFocus()

    def _figura_da_laje(self, ident: str):
        return next((f for f in self.figuras if f.camada == "ativo" and f.tipo == "Laje" and f.elemento_id == ident
                     and f.contornos), None)

    def laje_no_ponto(self, ponto) -> str:
        """ID da laje do pavimento ativo que contém o ponto (m); a de cima, se houver mais de uma; "" fora delas."""
        dentro = [f for f in self.figuras if f.camada == "ativo" and f.tipo == "Laje" and f.contornos
                  and pg_ponto_no_poligono(tuple(ponto), f.contornos[0]) != pg_FORA
                  and not any(pg_ponto_no_poligono(tuple(ponto), furo) == pg_DENTRO for furo in f.furos)]
        return dentro[-1].elemento_id if dentro else ""

    def escolher_laje_do_enchimento(self, pos) -> str:
        ponto = self._modelo_no_pixel(float(pos.x()), float(pos.y()))
        ident = self.laje_no_ponto(ponto)
        if not ident:
            self.cursorMudou.emit(f"{self.rotulo_enchimento}: clique dentro de uma laje; Enter ou botão direito conclui")
            return ""
        if ident in self.lajes_enchimento:
            self.lajes_enchimento.remove(ident)
        else:
            self.lajes_enchimento.append(ident)
        self.selecionar(self.lajes_enchimento)
        n = len(self.lajes_enchimento)
        self.cursorMudou.emit(f"{self.rotulo_enchimento}: {n} laje(s) escolhida(s); Enter ou botão direito distribui, "
                              "Esc cancela")
        return ident

    def concluir_enchimento(self) -> bool:
        lajes = list(getattr(self, "lajes_enchimento", []))
        self.lajes_enchimento = []
        self.ativar_selecionar()
        if lajes:
            self.enchimentoConcluido.emit(lajes)
        return True

    def concluir_cadeia(self) -> bool:
        """Linha e Polilinha: a cadeia em andamento termina (as linhas de construção ficam)."""
        if self.comando not in ("linha", "polilinha"):
            return False
        pendente = self.base is not None or bool(self.cliques_forma)
        self.base, self.cliques_forma = None, []
        self._atualizar_marcador()
        return pendente

    def concluir_e_selecionar(self) -> bool:
        """Enter ou botão direito na viga, bordo, abertura, linha e polilinha (pedidos de 11/11/2026 00h16 e 00h17):
        conclui o que está sendo desenhado e já volta ao Selecionar. A abertura com menos de três pontos continua
        desenhando (não fecha polígono)."""
        if self.comando == "enchimento":
            return self.concluir_enchimento()
        if self.comando == "hachura":
            return self.concluir_hachura()
        if self.comando in ("parede_laje", "carga_regiao"):
            return self.concluir_carga_por_vertices()
        if self.comando in COMANDOS_POLIGONO_MODELADOR:
            return self.concluir_poligono_modelador()
        if self.comando == "vol_extrusao":
            return self.concluir_extrusao()
        if self.comando == "vol_varredura":
            return self.concluir_varredura()
        if self.comando == "abertura" and 0 < len(self.pontos_viga) < 3:
            return False
        self.concluir_viga()
        self.ativar_selecionar()
        return True

    def concluir_carga_por_vertices(self) -> bool:
        """Enter ou botão direito na parede sobre laje (D-467: dois vértices ou mais) e na carga em região da laje
        (D-468: três ou mais; dois são os cantos opostos de um retângulo). Até 23/11/2026 esses comandos não estavam
        entre os que concluem, e o Enter não fazia nada."""
        pontos = [tuple(q) for q in self.cliques_forma]
        if self.comando == "carga_regiao" and len(pontos) == 2:
            (x0, y0), (x1, y1) = pontos
            if abs(x1 - x0) > 1e-9 and abs(y1 - y0) > 1e-9:
                pontos = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        minimo = 2 if self.comando == "parede_laje" else 3
        if len(pontos) < minimo:
            self.cursorMudou.emit("Parede: clique dois vértices ou mais e Enter" if self.comando == "parede_laje"
                                  else "Região: clique três vértices ou mais (ou dois cantos opostos) e Enter")
            return False
        self.cliques_forma, self.base = [], None
        tipo, estilo, _n = COMANDOS_ANOTACAO[self.comando]
        self.desenhoPedido.emit(tipo, estilo, pontos)
        return True

    def concluir_extrusao(self) -> bool:
        """N.2, Enter na extrusão de volumetria: três vértices ou mais fecham o contorno; dois são os cantos opostos de
        um retângulo, como na hachura."""
        pontos = [tuple(q) for q in self.cliques_forma]
        if len(pontos) == 2:
            (x0, y0), (x1, y1) = pontos
            pontos = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        from estructo.modelo.volumetria import campos_dos_pontos
        if campos_dos_pontos("Extrusão", pontos) is None:
            self.cursorMudou.emit("Extrusão: clique os vértices de um contorno simples (dois cantos opostos e Enter "
                                  "fazem um retângulo)")
            return False
        self.cliques_forma, self.base = [], None
        self.desenhoPedido.emit("Volumetria", "Extrusão", pontos)
        return True

    def concluir_varredura(self) -> bool:
        """N.4c1, Enter na varredura de volumetria: os pontos clicados são o caminho (dois ou mais), com a seção
        padrão (muda no painel)."""
        from estructo.modelo.volumetria import campos_dos_pontos
        pontos = [tuple(q) for q in self.cliques_forma]
        if campos_dos_pontos("Varredura", pontos) is None:
            self.cursorMudou.emit("Varredura: clique dois pontos ou mais do caminho, sem voltar nem cruzar, e Enter")
            return False
        self.cliques_forma, self.base = [], None
        self.desenhoPedido.emit("Volumetria", "Varredura", pontos)
        return True

    def concluir_poligono_modelador(self) -> bool:
        """Enter nos comandos de polígono do modelador (Inércia por pontos, Capitel, Furo em capa, Radier): três
        vértices ou mais fecham o polígono; dois são os cantos opostos de um retângulo; menos, continua pedindo."""
        pontos = [tuple(q) for q in self.cliques_forma]
        if len(pontos) == 2:
            (x0, y0), (x1, y1) = pontos
            if abs(x1 - x0) <= 1e-9 or abs(y1 - y0) <= 1e-9:
                self.cursorMudou.emit("O retângulo precisa de largura e altura")
                return False
            pontos = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        elif len(pontos) < 3:
            self.cursorMudou.emit("Clique os vértices e Enter (dois cantos opostos e Enter fazem um retângulo)")
            return False
        self.cliques_forma, self.base = [], None
        tipo, estilo, _n = COMANDOS_ANOTACAO[self.comando]
        self.desenhoPedido.emit(tipo, estilo, pontos)
        return True

    # Ver › Isolar / ocultar (thread «Interface e funções», 15/11/2026): só esta planta; o modelo não muda
    ids_ocultos: frozenset = frozenset()
    ids_isolados: frozenset | None = None

    def definir_isolamento(self, ocultos=frozenset(), isolados=None) -> None:
        """Esconde os elementos `ocultos` ou mostra só os `isolados` (None: todos); os escondidos não se escolhem."""
        self.ids_ocultos = frozenset(ocultos)
        self.ids_isolados = None if isolados is None else frozenset(isolados)
        self.selecao = frozenset(i for i in self.selecao if self.visivel_pelo_isolamento(i))
        self.redesenhar()

    def visivel_pelo_isolamento(self, ident: str) -> bool:
        if ident in self.ids_ocultos:
            return False
        return self.ids_isolados is None or ident in self.ids_isolados

    # IU.LM1 (25/12/2026): edifício → `modelo.layers_modelo.LayersDoEdificio`, posto pela janela nas plantas de lançamento. A planta da
    # emissão e a das miniaturas ficam sem (None), e o Ctrl+P, que mostra como sai impresso, não segue os layers
    layers_de = None

    def _layers_em_uso(self):
        if self.layers_de is None or self.edificio is None or self.modo_plotagem:
            return None
        lm = self.layers_de(self.edificio)
        return None if lm.estado.padrao else lm

    _claros: list = []                 # os itens esmaecidos por `_esmaecer_bloqueados`

    def _chave_dos_layers(self) -> tuple | None:
        """O que os layers decidem no desenho (entra no contexto do redesenho por partes)."""
        lm = self._layers_em_uso()
        return None if lm is None else lm.estado.chave

    def layers_mudaram(self) -> None:
        self._guarda_vizinhos = None
        self._contas_previas = None
        if (lm := self._layers_em_uso()) is not None:       # o edifício pode ter mudado por fora dos comandos
            lm.esquecer()
        self.selecao = frozenset(i for i in self.selecao if self._layer_deixa_escolher(i))
        self.redesenhar()

    def _layer_visivel(self, ident: str, tipo: str = "") -> bool:
        lm = self._layers_em_uso()
        return lm is None or lm.visivel(ident, tipo)

    def _layer_ligado(self, layer: str) -> bool:
        lm = self._layers_em_uso()
        return lm is None or lm.desenhado(layer)

    def _layer_deixa_escolher(self, ident: str) -> bool:
        lm = self._layers_em_uso()
        return lm is None or (lm.visivel(ident) and not lm.bloqueado(ident))

    def _figuras_visiveis(self, figuras: list) -> list:
        """As figuras que o modelo de vista e os layers mostram; a própria lista quando está tudo ligado (IU.F123)."""
        if not self._tudo_visivel_no_modelo():
            por_tipo: dict = {}          # IU.F101: a resposta é a mesma para todas as figuras de um tipo
            figuras = [f for f in figuras
                       if (por_tipo[f.tipo] if f.tipo in por_tipo else por_tipo.setdefault(f.tipo, self.visivel_no_modelo(f.tipo)))]
        lm = self._layers_em_uso()
        if lm is not None and lm.estado.esconde:
            figuras = [f for f in figuras if lm.visivel(f.elemento_id, f.tipo)]
        return figuras

    def _esmaecer_bloqueados(self) -> None:
        """Como no AutoCAD, o que está em layer bloqueado aparece mais claro."""
        lm = self._layers_em_uso()
        if lm is None or not lm.estado.prende:
            return
        self._claros = claros = []
        tipos = {f.elemento_id: f.tipo for f in self.figuras if "#" in f.elemento_id}
        for grupo in (self.itens, getattr(self, "itens_desenho", {}), getattr(self, "rotulos", {}), getattr(self, "rotulos_dim", {})):
            for ident, itens in grupo.items():
                if lm.bloqueado(ident, tipos.get(ident, "")):
                    for item in itens if isinstance(itens, (list, tuple)) else (itens,):
                        if item is not None and item.parentItem() is None:            # o filho segue a opacidade do pai
                            item.setOpacity(OPACIDADE_BLOQUEADO)
                            claros.append(item)
        cubetas_juntas.marcar_itens(self.cena, claros)      # as cubetas pintadas juntas se soltam para clarear

    def _voltar_dos_bloqueados(self) -> None:
        for item in self._claros:
            if item.scene() is self.cena:
                item.setOpacity(1.0)
        cubetas_juntas.marcar_itens(self.cena, self._claros)
        self._claros = []

    def _aplicar_isolamento(self) -> None:
        if not self.ids_ocultos and self.ids_isolados is None:
            return
        for grupo in (self.itens, getattr(self, "itens_desenho", {})):
            for ident, itens in grupo.items():
                if not self.visivel_pelo_isolamento(ident):
                    for item in itens:
                        item.setVisible(False)
        for ident, item in list(getattr(self, "rotulos", {}).items()):
            if not self.visivel_pelo_isolamento(ident):
                for parte in (item if isinstance(item, (list, tuple)) else (item,)):
                    parte.setVisible(False)

    def concluir_hachura(self) -> bool:
        """Enter na hachura: três vértices ou mais fecham o polígono; dois são os cantos opostos do retângulo; menos,
        continua pedindo pontos."""
        pontos = [tuple(q) for q in self.cliques_forma]
        if len(pontos) > 3 and math.dist(pontos[0], pontos[-1]) <= 1e-9:
            pontos.pop()                                # clicou de novo no primeiro vértice: fecha
        if len(pontos) == 2:
            (x0, y0), (x1, y1) = pontos
            if abs(x1 - x0) <= 1e-9 or abs(y1 - y0) <= 1e-9:
                self.cursorMudou.emit("Hachura: o retângulo precisa de largura e altura")
                return False
            pontos = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        elif len(pontos) < 3:
            self.cursorMudou.emit("Hachura: clique os vértices (dois cantos opostos e Enter fazem um retângulo)")
            return False
        self.cliques_forma, self.base = [], None
        self.desenhoPedido.emit("Hachura", "", pontos)  # criada, a janela volta ao Selecionar
        return True

    def concluir_viga(self) -> bool:
        """Enter ou botão direito no lançamento da viga: com dois pontos ou mais, lança a viga e segue no comando."""
        if self.comando in ("linha", "polilinha"):
            return self.concluir_cadeia()
        if self.comando not in ("viga", "muro", "parede", "corte_piscina", "corrida", "cortina", "bordo", "abertura"):
            return False
        minimo = 3 if self.comando == "abertura" else 2      # J.3: a abertura é um polígono fechado
        if self.comando == "abertura" and 0 < len(self.pontos_viga) < minimo:
            return False                                # poucos pontos: continua desenhando
        pontos, self.pontos_viga, self.base = list(self.pontos_viga), [], None
        if len(pontos) >= minimo:
            self.elementoLancado.emit({"viga": "Viga", "muro": "Muro", "parede": "Parede", "corte_piscina": "CortePiscina", "corrida": "Corrida", "cortina": "Cortina", "bordo": "Bordo", "abertura": "Abertura"}[self.comando],
                                      pontos)
        self._atualizar_marcador()
        return len(pontos) >= minimo

    def desfazer_ponto(self) -> bool:
        """U (MOD-22): tira o último vértice sem sair do comando. Viga, bordo, abertura e laje; desde 11/11/2026 também a
        Linha e a Polilinha (o último segmento sai e o ponto volta ao início dele), as formas e as anotações de vários
        cliques (o último clique sai)."""
        if self.comando == "rampa" and self.fluxo_escada is not None:
            self.fluxo_escada("desfazer", None)           # VI.10e7: a janela conduz (pode voltar à planta do pé)
        elif self.comando in ("viga", "muro", "parede", "corte_piscina", "corrida", "cortina", "bordo", "abertura", "laje", "escada"):
            if not self.pontos_viga:
                return False
            self.pontos_viga.pop()
            self.base = self.pontos_viga[-1] if self.pontos_viga else None
        elif self.comando in ("linha", "polilinha"):
            if self.comando == "polilinha" and self.cliques_forma:
                self.cliques_forma.pop()
            ultimo = self.linhas_temporarias[-1] if self.linhas_temporarias else None
            if ultimo is not None and self.base is not None and math.dist(ultimo[1], self.base) <= 1e-9:
                self.linhas_temporarias.pop()
                self.redesenhar_linhas()
                self.referencias = self._referencias_com_linhas()
                self.base = tuple(ultimo[0])
            elif self.base is not None:              # só o primeiro ponto: a cadeia recomeça
                self.base = None
                if self.comando == "polilinha":
                    self.cliques_forma = []
            else:
                return False
        elif self.comando in ("rodar", "escalar"):        # J.13 (revisor): a referência sai, depois o ponto base
            if self.base2 is not None:
                self.base2 = None
            elif self.base is not None:
                self.base = None
            else:
                return False
        elif self.comando in fm.CLIQUES or self.comando in COMANDOS_ANOTACAO:
            if not self.cliques_forma:
                return False
            self.cliques_forma.pop()
            self.base = self.cliques_forma[-1] if self.cliques_forma else None
            if self.comando in ("circulo", "poligono") and self.cliques_forma:
                self.base = self.cliques_forma[0]
        else:
            return False
        self._atualizar_marcador()
        return True

    def _desenhar_previa(self) -> None:
        """Prévia tracejada: a seção do pilar no cursor, com o ponto de inserção e o ângulo; ou o eixo da viga pelos
        vértices já clicados até o cursor."""
        caminho = QPainterPath()
        op = self._opcoes_lancamento()
        if self.comando == "pilar" and self.ponto_cursor is not None and op.get("b") and op.get("h"):
            cantos = retangulo_pilar(self.ponto_cursor[0], self.ponto_cursor[1], op["b"], op["h"],
                                     op.get("angulo") or 0.0, op.get("insercao") or "Centro")
            forma = op.get("forma") or "Retangular"
            if forma != "Retangular":                   # 20/11/2026: a prévia já com o L, o U, o T ou o círculo
                from types import SimpleNamespace

                from estructo.geometria.solidos import contorno_do_pilar
                from estructo.modelo import elementos as el
                abas = el.abas_padrao(forma, op["b"], op["h"]) if forma in el.FORMAS_COM_ABAS else None
                cantos = contorno_do_pilar(
                    SimpleNamespace(x=self.ponto_cursor[0], y=self.ponto_cursor[1], angulo=op.get("angulo") or 0.0,
                                    insercao=op.get("insercao") or "Centro", forma=forma, canto_abas="Canto 1"),
                    SimpleNamespace(b=op["b"], h=op["h"], poligono=None, abas=abas))
            caminho.addPolygon(QPolygonF([QPointF(*c) for c in cantos]))
            caminho.closeSubpath()
        elif (self.comando == "reservatorio" and self.ponto_cursor is not None
              and getattr(self, "diametro_reservatorio", 0.0) > 0):
            # 23/11/2026 (Eng. Rodrigo): a caixa d'água escolhida fica presa ao cursor, tracejada, como o pilar
            r = self.diametro_reservatorio / 2
            caminho.addEllipse(QPointF(*self.ponto_cursor), r, r)
        elif (self.comando == "reservatorio_concreto" and self.ponto_cursor is not None
              and getattr(self, "linhas_reservatorio", None)):
            x, y = self.ponto_cursor                 # RS.4: o contorno e as células presos ao cursor pelo canto
            for pts in self.linhas_reservatorio:
                caminho.addPolygon(QPolygonF([QPointF(x + a, y + b) for a, b in pts]))
                caminho.closeSubpath()
        elif (self.comando in ("bordo", "abertura") and self.forma_lancamento() != "Poligonal"
              and self.base is not None and self.ponto_cursor is not None):
            forma = self._forma_ate(self.ponto_cursor)
            if forma is not None:
                caminho.addPolygon(QPolygonF([QPointF(*q) for q in forma.pontos]))
                caminho.closeSubpath()
        elif self.comando == "pilar_inclinado" and self.ponto_cursor is not None:
            # D-576 (Eng. Rodrigo, 27/11/2026): a seção no cursor; depois do 1º clique, a ponta de cima presa ao mouse,
            # com a linha do eixo desde a base
            b_, h_, forma_ = getattr(self, "secao_inclinado", None) or (0.20, 0.40, "Retangular")
            pontos_sec = [tuple(self.ponto_cursor)] + ([tuple(self.pontos_viga[0])] if self.pontos_viga else [])
            for c in pontos_sec:
                if forma_ == "Circular":
                    from estructo.geometria.solidos import circulo_pilar
                    cantos = circulo_pilar(c[0], c[1], b_, 0.0)
                else:
                    cantos = retangulo_pilar(c[0], c[1], b_, h_, 0.0, "Centro")
                caminho.addPolygon(QPolygonF([QPointF(*q) for q in cantos]))
                caminho.closeSubpath()
            if self.pontos_viga:
                caminho.moveTo(*self.pontos_viga[0])
                caminho.lineTo(*self.ponto_cursor)
        elif self.comando == "rampa" and self.pontos_viga and self.ponto_cursor is not None:       # VI.10e7
            pts = self.forma_da_rampa([tuple(q) for q in self.pontos_viga], tuple(self.ponto_cursor))
            caminho.addPolygon(QPolygonF([QPointF(*q) for q in pts]))
            if len(pts) > 2:
                caminho.closeSubpath()
        elif self.comando == "escada" and self.pontos_viga and self.ponto_cursor is not None:
            a, b = self.pontos_viga[0], self.ponto_cursor   # K.9b3: o lance com a largura da barra, e a linha de subida
            comp = math.dist(a, b)
            if comp > 1e-9:
                meia = el_escada_largura() / 2              # a largura padrão da escada criada (revisor)
                nx, ny = -(b[1] - a[1]) / comp * meia, (b[0] - a[0]) / comp * meia
                caminho.addPolygon(QPolygonF([QPointF(a[0] - nx, a[1] - ny), QPointF(b[0] - nx, b[1] - ny),
                                              QPointF(b[0] + nx, b[1] + ny), QPointF(a[0] + nx, a[1] + ny)]))
                caminho.closeSubpath()
                caminho.moveTo(*a)
                caminho.lineTo(*b)
        elif self.comando in ("viga", "muro", "parede", "corte_piscina", "corrida", "cortina", "bordo") and self.pontos_viga and self.ponto_cursor is not None:
            caminho.moveTo(*self.pontos_viga[0])
            for q in self.pontos_viga[1:] + [self.ponto_cursor]:
                caminho.lineTo(*q)
        elif (self.comando == "laje" and self.modo_laje == "retangulo" and len(self.pontos_viga) == 1
              and self.ponto_cursor is not None):      # P.16a: o retângulo até o cursor
            (x0, y0), (x1, y1) = self.pontos_viga[0], self.ponto_cursor
            caminho.addPolygon(QPolygonF([QPointF(x0, y0), QPointF(x1, y0), QPointF(x1, y1), QPointF(x0, y1)]))
            caminho.closeSubpath()
        elif self.comando in ("abertura", "laje") and self.pontos_viga and self.ponto_cursor is not None:
            caminho.addPolygon(QPolygonF([QPointF(*q) for q in self.pontos_viga + [self.ponto_cursor]]))
            caminho.closeSubpath()                      # J.3: contorno desenhado, fechado até o cursor
        elif self.comando == "laje" and self.vazio_escolhido is not None:
            c = self.vazio_escolhido
            caminho.addPolygon(QPolygonF([QPointF(x, y) for x, y in c]))
            caminho.closeSubpath()
            if self.fase_laje == "titulo" and self.ponto_cursor is not None:
                x, y = self.ponto_cursor                # marca do título: cruz de 2 mm no papel
                r = pl.altura_no_modelo(2.0, self.escala_vista)
                caminho.moveTo(x - r, y)
                caminho.lineTo(x + r, y)
                caminho.moveTo(x, y - r)
                caminho.lineTo(x, y + r)
        elif self.comando == "hachura_retangulo" and len(self.cliques_forma) == 1 and self.ponto_cursor is not None:
            (x0, y0), (x1, y1) = self.cliques_forma[0], self.ponto_cursor     # 22/11/2026 20h48: o canto no cursor
            caminho.addPolygon(QPolygonF([QPointF(x0, y0), QPointF(x1, y0), QPointF(x1, y1), QPointF(x0, y1)]))
            caminho.closeSubpath()
        elif self.comando == "hachura" and self.cliques_forma and self.ponto_cursor is not None:
            caminho.addPolygon(QPolygonF([QPointF(*q) for q in list(self.cliques_forma) + [self.ponto_cursor]]))
            caminho.closeSubpath()                      # o contorno fechado até o cursor
        elif self.comando in COMANDOS_VOLUMETRIA and self.ponto_cursor is not None:   # N.2: a silhueta do sólido
            from estructo.geometria.volumetria import projecao_planta
            from estructo.modelo.volumetria import objetos_dos_pontos
            pts = [tuple(q) for q in self.cliques_forma] + [tuple(self.ponto_cursor)]
            objetos = objetos_dos_pontos(COMANDOS_ANOTACAO[self.comando][1], pts)     # N.4c2: o paramétrico tem vários
            for obj in objetos:
                for anel in projecao_planta(obj):
                    caminho.addPolygon(QPolygonF([QPointF(*q) for q in anel]))
                    caminho.closeSubpath()
            if not objetos and len(pts) > 1:            # extrusão com menos de três vértices: a linha até o cursor
                caminho.moveTo(*pts[0])
                for q in pts[1:]:
                    caminho.lineTo(*q)
        elif self.comando == "apoio":                  # J.2c: círculo de 2 mm de papel em cada encontro sem pilar
            r = pl.altura_no_modelo(2.0, self.escala_vista)
            for ponto, *_ in self.encontros():
                caminho.addEllipse(QPointF(*ponto), r, r)
        elif (self.comando == "espelhar" and self.base is not None and self.ponto_cursor is not None
              and math.dist(self.base, self.ponto_cursor) > 1e-9):
            (ax, ay), (bx, by) = self.base, self.ponto_cursor
            th = math.atan2(by - ay, bx - ax)
            c2, s2 = math.cos(2 * th), math.sin(2 * th)
            for c in self.moveis:                       # reflexão pela reta: Ref = R(2θ)·diag(1, −1)
                caminho.addPolygon(QPolygonF([QPointF(ax + c2 * (x - ax) + s2 * (y - ay),
                                                      ay + s2 * (x - ax) - c2 * (y - ay)) for x, y in c]))
                caminho.closeSubpath()
        elif self.comando == "rodar" and self.base is not None and self.ponto_cursor is not None:
            caminho.moveTo(*self.base)                  # J.4: linha do centro ao cursor e, com a referência, o giro
            caminho.lineTo(*self.ponto_cursor)
            if self.base2 is not None and math.dist(self.base, self.ponto_cursor) > 1e-9:
                ang = self.angulo_do_rodar(self.base, self.base2, self.ponto_cursor)
                c, s_ = math.cos(ang), math.sin(ang)
                cx, cy = self.base
                caminho.moveTo(*self.base)
                caminho.lineTo(*self.base2)
                for contorno in self.moveis:
                    caminho.addPolygon(QPolygonF([QPointF(cx + c * (x - cx) - s_ * (y - cy),
                                                          cy + s_ * (x - cx) + c * (y - cy)) for x, y in contorno]))
                    caminho.closeSubpath()
        elif self.comando == "escalar" and self.base is not None and self.ponto_cursor is not None:
            caminho.moveTo(*self.base)                  # J.13: a referência e, depois dela, as caixas escaladas
            caminho.lineTo(*self.ponto_cursor)
            if self.base2 is not None:
                f = math.dist(self.base, self.ponto_cursor) / math.dist(self.base, self.base2)
                cx, cy = self.base
                caminho.moveTo(*self.base)
                caminho.lineTo(*self.base2)
                for contorno in self.moveis:
                    caminho.addPolygon(QPolygonF([QPointF(cx + f * (x - cx), cy + f * (y - cy)) for x, y in contorno]))
                    caminho.closeSubpath()
        elif self.comando in fm.CLIQUES and self.cliques_forma and self.ponto_cursor is not None:
            cliques = self.cliques_forma + [tuple(self.ponto_cursor)]
            forma = fm.forma_dos_cliques(self.comando, cliques, self.lados_poligono)
            if forma is not None:                       # J.3g: a forma até o cursor
                caminho.addPolygon(QPolygonF([QPointF(*q) for q in forma.pontos]))
                if forma.fechada:
                    caminho.closeSubpath()
            elif len(cliques) == 2:                     # arco e elipse antes do terceiro clique: a corda ou o eixo
                caminho.moveTo(*cliques[0])
                caminho.lineTo(*cliques[1])
        elif self.comando in COMANDOS_COTA:
            if self.ponto_cursor is not None:             # 11/11/2026: a cota até o cursor
                tipo, _e, cliques = COMANDOS_ANOTACAO[self.comando]
                cursor = tuple(self.ponto_cursor)
                if self.comando == "cota_continua" and self.cadeia_cota is not None:
                    anterior, posicao, orientacao = self.cadeia_cota
                    pontos = [anterior, cursor, posicao]
                else:
                    pontos, orientacao = self.cliques_forma + [cursor], ""
                g = self.geometria_da_cota(tipo, pontos, orientacao) if len(pontos) == cliques else None
                if g is not None:
                    tracos, cheios = self._caminho_da_cota(g)
                    caminho.addPath(tracos)
                    caminho.addPath(cheios)
                elif len(pontos) >= 2:
                    caminho.moveTo(*pontos[0])
                    for q in pontos[1:]:
                        caminho.lineTo(*q)
        elif self.comando in ("mover", "colar") and self.base_moveis is not None and self.ponto_cursor is not None:
            dx, dy = self.ponto_cursor[0] - self.base_moveis[0], self.ponto_cursor[1] - self.base_moveis[1]
            # IU.F87 (como o TQS): no Mover, a cópia idêntica dos itens segue o cursor no lugar dos contornos
            if not (self.comando == "mover" and self._posicionar_copia_mover(dx, dy)):
                for c in self.moveis:
                    caminho.addPolygon(QPolygonF([QPointF(x + dx, y + dy) for x, y in c]))
                    caminho.closeSubpath()
        elif self.comando == "estender" and self.base_moveis is not None and self.ponto_cursor is not None:
            dx, dy = self.ponto_cursor[0] - self.base_moveis[0], self.ponto_cursor[1] - self.base_moveis[1]
            x0, y0, x1, y1 = self.caixa_cruzamento
            t = 1e-6                                    # a mesma tolerância do domínio (pg.TOL)
            for c in self.moveis:                       # só os vértices dentro da caixa andam
                caminho.addPolygon(QPolygonF([QPointF(x + dx, y + dy) if x0 - t <= x <= x1 + t and y0 - t <= y <= y1 + t
                                              else QPointF(x, y) for x, y in c]))
                caminho.closeSubpath()
        self.previa.setPath(caminho)
        self._desenhar_previa_chamada()
        self._avisar_previa()
        texto_laje = self.comando == "laje" and self.fase_laje == "titulo" and self.ponto_cursor is not None
        if texto_laje:
            h = op.get("h")
            self.previa_texto.setText(f"h={h * 100:.4g}" if h else "h=?")
            sobre_vazio = self.titulo_sobre_vazio(self.ponto_cursor)     # J.15p: ali a laje não fecha (vermelho)
            self.previa_texto.setBrush(QColor(CORES.vermelho if sobre_vazio else self.cor_do_marcador()))
            self.previa_texto.setPos(*self.ponto_cursor)
        self.previa_texto.setVisible(texto_laje)
        caneta = QPen(QColor(self.cor_do_marcador()), 1.4, Qt.PenStyle.DashLine)
        caneta.setCosmetic(True)
        self.previa.setPen(caneta)
        cor = QColor(self.cor_do_marcador())
        cor.setAlpha(60)
        self.previa.setBrush(QBrush(cor) if self.comando in ("pilar", "pilar_inclinado") else Qt.BrushStyle.NoBrush)
        self.previa.setVisible(not caminho.isEmpty())
        # pedido de 10/11/2026 01h08: a viga em lançamento mostra a faixa (largura b) transparente, na posição da
        # referência (eixo ou face) em relação aos pontos clicados
        faixa = QPainterPath()
        faixa.setFillRule(Qt.FillRule.WindingFill)
        for f in self.faixas_da_previa_viga():
            faixa.addPolygon(QPolygonF([QPointF(*c) for c in f]))
            faixa.closeSubpath()
        self.previa_faixa.setPath(faixa)
        caneta = QPen(QColor(self.cor_do_marcador()), 1.0)
        caneta.setCosmetic(True)
        self.previa_faixa.setPen(caneta)
        self.previa_faixa.setBrush(QBrush(cor))
        self.previa_faixa.setVisible(not faixa.isEmpty())

    campos_chamada: dict | None = None
    _tag_reconhecida = None
    cota_mae = ""

    def continuar_cota(self, preferida: str = "") -> bool:
        """13/12/2026 (Eng. Rodrigo): a cota contínua segue a última cota linear feita (a `preferida`, a última desta
        sessão, ou a mais nova do pavimento): o próximo clique já é o ponto do próximo elo, na mesma linha e na mesma
        cadeia. Sem cota para seguir, começa do zero (três cliques)."""
        from estructo.desenho import cotas as ct
        d = ct.ultima_cota_continuavel(self._desenhos_do_pavimento(), preferida)
        if d is None:
            return False
        anterior, posicao, orientacao = ct.sequencia_da_cota(d)
        self.cadeia_cota = (anterior, posicao, orientacao)
        self.base = anterior
        if d.cadeia:
            self.cadeia_cota_id, self.cota_mae = d.cadeia, ""
        else:
            import uuid
            self.cadeia_cota_id, self.cota_mae = uuid.uuid4().hex, d.id
        self._atualizar_marcador()
        self.cursorMudou.emit(f"Cota contínua: seguindo {d.nome}; clique o próximo ponto (Enter conclui)")
        return True

    def desenho_da_chamada(self):
        """O texto com chamada (ou a tag) que o próximo clique grava, com a ponta já clicada e o cursor no lugar do
        texto; None fora disso. A tag inteligente reconhece o elemento da ponta uma vez (CD.2)."""
        if (self.comando not in COMANDOS_CHAMADA or len(self.cliques_forma) != 1 or self.ponto_cursor is None
                or self.edificio is None):
            return None
        from estructo.modelo import DesenhoPlanta
        ponta, cursor = tuple(self.cliques_forma[0]), tuple(self.ponto_cursor)
        campos = dict(self.campos_chamada or {})
        tipo = "Tag" if self.comando in ("tag", "chamada_detalhe") else "Chamada"
        if self.comando == "chamada_detalhe":           # 20/12/2026: a tag circular «DET. n» que o clique grava
            from estructo_ui.comandos_modelador import campos_chamada_detalhe
            campos = campos_chamada_detalhe(self._desenhos_do_pavimento())
        if self.comando == "tag_inteligente":
            if self._tag_reconhecida is None or self._tag_reconhecida[0] != ponta:
                from estructo.desenho import tag_inteligente as ti
                try:
                    r = ti.elemento_na_planta(self.edificio, self.pavimento_ativo, ponta)
                except Exception:                       # noqa: BLE001 - só a prévia: sem elemento, a caixa vazia
                    r = None
                self._tag_reconhecida = (ponta, r)
            r = self._tag_reconhecida[1]
            if r is not None:
                ponta, campos["texto"] = tuple(r.ponta), r.texto
        if not str(campos.get("texto", "")).strip():
            campos["texto"] = ""
        validos = {k: v for k, v in campos.items() if k in DesenhoPlanta.__dataclass_fields__ and k not in (
            "tipo", "nome", "pontos")}
        try:
            return DesenhoPlanta(tipo, "previa", pontos=[ponta, cursor], **validos)
        except TypeError:
            return DesenhoPlanta(tipo, "previa", pontos=[ponta, cursor], texto=campos["texto"])

    def _desenhar_previa_chamada(self) -> None:
        """13/12/2026 (Eng. Rodrigo): depois do 1º clique da chamada, a linha elástica até o cursor e a prévia da caixa
        de texto onde o texto vai ficar; nas cotas, com os pontos medidos, a linha da cota já vem com o número."""
        from estructo_ui.desenho2d import previa_chamada as pcq
        mm = pl.altura_no_modelo(1.0, self.escala_vista)
        solido = caixa = cheio = None
        d = self.desenho_da_chamada()
        if d is not None:
            previa = pcq.previa_do_desenho(d, d.pontos[1], mm)
            (solido, caixa), cheio = pcq.caminhos(previa), pcq.cheios(previa)
        elif self.comando == "nuvem" and len(self.cliques_forma) == 1 and self.ponto_cursor is not None:
            cheio = pcq.nuvem(self.cliques_forma[0], self.ponto_cursor, mm)    # 20/12/2026: os arcos até o cursor
        elif self.comando in COMANDOS_COTA and self.ponto_cursor is not None:
            g = self._geometria_da_previa_cota()
            if g is not None:
                solido = pcq.texto_da_cota(g, self.estilo_projeto.cota_texto_mm, mm)
        for item, caminho in ((self.previa_chamada, solido), (self.previa_caixa, caixa)):
            vazio = caminho is None or caminho.isEmpty()
            if not vazio:
                item.setPath(caminho)
                caneta = QPen(QColor(self.cor_do_marcador()), 1.0,
                              Qt.PenStyle.DashLine if item is self.previa_caixa else Qt.PenStyle.SolidLine)
                caneta.setCosmetic(True)
                item.setPen(caneta)
            if item.isVisible() == vazio:
                item.setVisible(not vazio)
        vazio = cheio is None or cheio.isEmpty()
        if not vazio:
            self.previa_cheia.setPath(cheio)
            self.previa_cheia.setBrush(QColor(self.cor_do_marcador()))
        if self.previa_cheia.isVisible() == vazio:
            self.previa_cheia.setVisible(not vazio)

    def _geometria_da_previa_cota(self):
        tipo, _e, cliques = COMANDOS_ANOTACAO[self.comando]
        cursor = tuple(self.ponto_cursor)
        if self.comando == "cota_continua" and self.cadeia_cota is not None:
            anterior, posicao, orientacao = self.cadeia_cota
            pontos = [anterior, cursor, posicao]
        else:
            pontos, orientacao = list(self.cliques_forma) + [cursor], ""
        return self.geometria_da_cota(tipo, pontos, orientacao) if len(pontos) == cliques else None

    def faixas_da_previa_viga(self) -> tuple:
        """Faixas (largura b) da viga em lançamento, dos vértices clicados até o cursor, na posição que a referência
        da barra dá (eixo, face inferior ou superior) e com os vértices em esquadria, como a viga lançada."""
        from estructo.geometria.solidos import faixas_da_polilinha
        op = self._opcoes_lancamento()
        b = op.get("b")
        if self.comando != "viga" or not self.pontos_viga or self.ponto_cursor is None or not b:
            return ()
        try:
            return faixas_da_polilinha(list(self.pontos_viga) + [tuple(self.ponto_cursor)], b,
                                       op.get("alinhamento") or "Eixo", op.get("excentricidade") or 0.0)
        except (TypeError, ValueError):
            return ()

    def previa_do_lancamento(self):
        """(tipo, pontos) do elemento que o próximo clique (ou Enter) cria, para a prévia fantasma no 3D (J.2g)."""
        if self.comando == "pilar" and self.ponto_cursor is not None:
            return ("Pilar", (tuple(self.ponto_cursor),))
        if self.comando == "viga" and self.pontos_viga and self.ponto_cursor is not None:
            return ("Viga", tuple(tuple(p) for p in self.pontos_viga) + (tuple(self.ponto_cursor),))
        if self.comando == "laje" and self.vazio_escolhido is not None:
            return ("Laje", tuple(tuple(p) for p in self.vazio_escolhido))
        if self.comando in COMANDOS_VOLUMETRIA and self.ponto_cursor is not None:      # N.2
            return ("Volumetria:" + COMANDOS_ANOTACAO[self.comando][1],
                    tuple(tuple(p) for p in self.cliques_forma) + (tuple(self.ponto_cursor),))
        return None

    def _avisar_previa(self) -> None:
        atual = self.previa_do_lancamento()
        if atual != getattr(self, "_previa_avisada", None):
            self._previa_avisada = atual
            self.previaMudou.emit(atual)

    def _atualizar_selecionar(self) -> None:
        self.botao_selecionar.blockSignals(True)
        self.botao_selecionar.setChecked(self.comando is None)
        self.botao_selecionar.blockSignals(False)
