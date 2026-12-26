"""Lançamento, mover/copiar e desenhos gravados (`VistaPlanta`).

Métodos da `VistaPlanta` (item 10b da revisão de otimização, 27/11/2026), copiados sem mudança de
`planta/vista.py`; a vista herda deste mixin, e `self` é sempre a `VistaPlanta`.
"""
from __future__ import annotations

import math
from PySide6.QtCore import QPointF
from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor
from PySide6.QtGui import QFont
from PySide6.QtGui import QFontMetricsF
from PySide6.QtGui import QPainterPath
from PySide6.QtGui import QPen
from PySide6.QtGui import QPolygonF
from PySide6.QtGui import QTransform
from PySide6.QtWidgets import QGraphicsPathItem
from estructo import planta as pl
from estructo.geometria.poligonos import FORA as pg_FORA
from estructo.geometria.poligonos import ponto_no_poligono as pg_ponto_no_poligono
from estructo.modelo.elementos import FONTE_PADRAO
from estructo_ui.desenho2d.anotacoes import SIMBOLO_NIVEL_PLANTA_MM
from estructo_ui.desenho2d.texto_romans import TextoCad
from estructo_ui.planta.comum import ESPESSURA_DIMENSAO_MM, Z_ROTULO


class LancamentoDesenhosMixin:
    # --- lançamento de pilares e vigas (J.2, PLA-39, PLA-46) -----------------------------------------
    def iniciar_lancamento(self, tipo: str, modo_laje: str = "auto", modo_viga: str = "linha") -> None:
        """Pilar: cada clique lança um pilar no ponto. Viga: cada clique é um vértice do eixo; Enter ou o botão
        direito concluem (dois pontos, viga reta; mais, uma viga contínua poligonal); U desfaz o último vértice.
        As opções (seção, ângulo, inserção, alinhamento, captura) vêm de `fonte_lancamento`."""
        for botao in (self.botao_medir, self.botao_corte):
            if botao.isChecked():
                botao.blockSignals(True)
                botao.setChecked(False)
                botao.blockSignals(False)
        self.comando = {"Pilar": "pilar", "Viga": "viga", "Muro": "muro", "Parede": "parede", "CortePiscina": "corte_piscina", "Corrida": "corrida", "Cortina": "cortina", "Sondagem": "sondagem", "Laje": "laje", "Bordo": "bordo", "Abertura": "abertura",
                        "Escada": "escada", "Rampa": "rampa", "PilarInclinado": "pilar_inclinado"}[tipo]
        self.lancamento = {"tipo": tipo}
        self.pontos_viga = []
        com_forma = self.comando in self.formas_por_comando
        if com_forma:
            self.combo_forma.blockSignals(True)
            self.combo_forma.setCurrentIndex(self.combo_forma.findData(self.formas_por_comando[self.comando]))
            self.combo_forma.blockSignals(False)
        self.acao_forma.setVisible(com_forma)
        self.auxiliar, self.pontos_auxiliares, self.referencia = None, [], None
        self.vazio_escolhido, self.fase_laje = None, "vazio"
        self.modo_laje = modo_laje if tipo == "Laje" else "auto"
        self.modo_viga = modo_viga if tipo == "Viga" else "linha"
        self.base = self.base2 = None
        self.medida = None
        self._atualizar_selecionar()
        self._atualizar_marcador()
        self.canvas.setFocus()

    # --- mover, copiar e colar (J.2d, PLA-16, PLA-41) -----------------------------------------------
    def _ids_do_mover(self) -> set:
        """Revisão J.16: a prévia do Mover mostra o que o domínio leva (eixos do grupo). Os elos da cadeia
        acrescentados só andam na linha e ficam fora da prévia."""
        if self.edificio is None:
            return set(self.selecao)
        from estructo.modelo.comandos import grupo_de_mover
        todos, so_linha = grupo_de_mover(self.edificio, list(self.selecao))
        return {i for i in todos if i in self.selecao or i not in so_linha}

    def _contornos_da_selecao(self, ids=None) -> list:
        ids = self.selecao if ids is None else ids
        contornos = [c for f in self.figuras if f.camada == "ativo" and f.elemento_id in ids for c in f.contornos]
        hachuras = {d.id: d.pontos for d in self._desenhos_visiveis() if d.tipo == "Hachura" and d.id in ids}
        hachuras.update(self._geometria_das_cargas(ids))  # 23/11/2026: parede e região seguem o mouse com a forma
        for ident, itens in getattr(self, "itens_desenho", {}).items():   # J.3h: a caixa do texto ou do símbolo
            if ident in hachuras:                       # 22/11/2026: a hachura segue o mouse com o próprio contorno
                contornos.append([tuple(q) for q in hachuras[ident]])
                continue
            if ident in ids and itens:
                r = itens[0].sceneBoundingRect()
                for filho in itens[1:]:
                    r = r.united(filho.sceneBoundingRect())
                contornos.append([(r.left(), r.top()), (r.right(), r.top()), (r.right(), r.bottom()),
                                  (r.left(), r.bottom())])
        return contornos

    def _geometria_das_cargas(self, ids) -> dict:
        """{ID: pontos} das paredes e regiões de carga escolhidas (as que andam com o Mover)."""
        from estructo.modelo import cargas_internas as ci
        saida = {}
        if self.edificio is None:
            return saida
        for ident in ids:
            partes = ci.carga_do_id(ident)
            if partes is None:
                continue
            try:
                _pav, _dono, lista, _ks, cargas = ci.localizar(self.edificio, ident)
            except Exception:                           # noqa: BLE001 - ID velho na seleção: fica de fora
                continue
            pts = cargas[0].pontos if lista == "cargas_lineares" else getattr(cargas[0], "regiao", None)
            if pts:
                saida[ident] = [tuple(map(float, q)) for q in pts]
        return saida

    def _iniciar_comando_de_ponto(self, comando: str) -> None:
        self.auxiliar, self.pontos_auxiliares, self.referencia = None, [], None   # revisor m1 (J.3d)
        for botao in (self.botao_medir, self.botao_corte):
            if botao.isChecked():
                botao.blockSignals(True)
                botao.setChecked(False)
                botao.blockSignals(False)
        self.comando = comando
        self.campos_chamada = None                      # 13/12/2026: texto e estilo da chamada, pedidos antes
        self.cota_mae = ""                              # 13/12/2026: cota solta que a contínua passa a encadear
        self._tag_reconhecida = None
        self.base = self.base2 = None
        self.cliques_forma = []
        self.cadeia_cota = None
        self.medida = None
        self._atualizar_selecionar()
        self._atualizar_marcador()
        self.canvas.setFocus()

    def iniciar_apoios(self) -> None:
        """J.2c: os encontros de vigas sem pilar ficam marcados (círculo); o clique perto de um pede a escolha de qual
        viga apoia em qual."""
        self._iniciar_comando_de_ponto("apoio")

    def encontros(self) -> list:
        """Encontros de vigas sem pilar do pavimento ativo, guardados até o próximo redesenho (a prévia do comando
        Apoios roda a cada movimento do cursor)."""
        if getattr(self, "_encontros_guardados", None) is None:
            pilares = [f for f in self.figuras if f.camada == "ativo" and f.tipo == "Pilar"]
            self._encontros_guardados = pl.encontros_de_vigas(self.figuras, pilares)
        return self._encontros_guardados

    def encontro_em(self, ponto, raio_px: float = 12.0):
        """O encontro de vigas (sem pilar) mais perto do ponto do modelo, até `raio_px` pixels; None se nenhum."""
        raio = raio_px / max(self._escala, 1e-9)
        perto = [(math.dist(e[0], ponto), e) for e in self.encontros()]
        perto = [x for x in perto if x[0] <= raio]
        return min(perto, key=lambda x: x[0])[1] if perto else None

    # --- Desenhos gravados: texto, nível, inclinação e nota (J.3h) ----------------------------------
    def mapa_de_ancoras(self) -> dict:
        """Vértices de pilar e viga do pavimento ativo para amarrar e resolver as cotas paramétricas."""
        from estructo.desenho import cotas as ct
        pav = self._pavimento_ativo_obj()
        if pav is None:
            return {}
        return ct.mapa_de_ancoras(self.edificio, pav, getattr(self, "figuras", None))

    def _pavimento_ativo_obj(self):
        if self.edificio is None or not self.pavimento_ativo:
            return None
        return next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None)

    def _desenhos_do_pavimento(self) -> list:
        if self.edificio is None or not self.pavimento_ativo:
            return []
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None)
        return list(getattr(pav, "desenhos", ())) if pav is not None else []

    def _desenhos_visiveis(self) -> list:
        """Os desenhos que a planta mostra: a hachura só no modo de plotagem (pedido do Eng. Rodrigo, 22/11/2026 21h04:
        «a hachura só é visível e editável no modo de visualização de plotagem»)."""
        desenhos = [d for d in self._desenhos_do_pavimento() if d.tipo != "Hachura" or self.modo_plotagem]
        lm = self._layers_em_uso()                    # IU.LM1
        return desenhos if lm is None or not lm.estado.esconde else [d for d in desenhos if lm.visivel(d.id)]

    def desnivel_no_ponto(self, ponto) -> float:
        """Desnível do topo do elemento sob o ponto, em relação à cota da planta (pedido de 11/11/2026 09h17: o nível
        em planta acompanha o DFS da viga e o rebaixo da laje). A viga vale sobre a laje, como no desenho; fora de
        viga e laje, 0."""
        p = (float(ponto[0]), float(ponto[1]))
        for tipo in ("Viga", "Laje"):
            for f in self.figuras:
                if (f.tipo == tipo and f.camada == "ativo"
                        and any(len(c) >= 3 and pg_ponto_no_poligono(p, c) != pg_FORA for c in f.contornos)):
                    return f.desnivel or 0.0
        return 0.0

    def ponto_do_texto_do_nivel(self, d) -> tuple[float, float]:
        """Grip do texto do nível em planta: o começo do traço sob o texto (o segundo ponto) ou, sem chamada, o
        começo do texto junto do símbolo."""
        if len(d.pontos) >= 2:
            return tuple(d.pontos[1])
        x, y = d.pontos[0]
        sm = SIMBOLO_NIVEL_PLANTA_MM
        return (x + pl.altura_no_modelo(sm["raio"] + sm["folga"], self.escala_vista), y)

    def texto_do_nivel(self, d) -> str:
        """O texto do nível: o digitado ou, vazio, a cota da planta (planta: "+3,00"; vista: "N: +3,00m")."""
        if d.texto:
            return d.texto
        inst = self.edificio.instancias_de(self.pavimento_ativo) if self.edificio else []
        cota = inst[0].cota if inst else 0.0
        if d.estilo == "vista":
            return self._texto_nivel_corte(cota)
        cota += self.desnivel_no_ponto(d.pontos[0]) if d.pontos else 0.0
        return f"{'+' if cota >= -5e-4 else ''}{self._formatar(cota)}".replace("+-", "-")

    def texto_exibido(self, d) -> str:
        """G.18 (05/12/2026): os campos do texto ({pavimento}, {PAVIMENTO}, {nivel}, {escala}) com os dados desta
        planta; o título replicado em todas as plantas diz o nome e o nível de cada uma."""
        if "{" not in (d.texto or ""):
            return d.texto
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None) if self.edificio \
            else None
        if pav is None:
            return d.texto
        from estructo.modelo.titulos_planta import resolver_campos
        return resolver_campos(d.texto, pav, self.denominador())

    def _desenhar_desenhos(self, antigos: list | None = None, antes: list = ()) -> list | None:
        """Desenhos do pavimento (textos, cotas, detalhes). MS.2 (11/12/2026): gravando a cena por partes
        (`CenaPlanta.gravados`), devolve as partes de cada desenho; com `antigos` (as do desenho anterior), a cota
        igual à desenhada (mesmo conteúdo e mesmos pontos resolvidos) fica com os itens dela, e os itens de `antes`
        (vazios, capitéis e cortes, refeitos) vão para antes da primeira que ficou. `self._desenhos_mantidos`: os donos
        que ficaram inteiros."""
        from estructo_ui.planta.passos import esgotar
        return esgotar(self._desenhar_desenhos_em_passos(antigos, antes))

    def _repr_do_desenho(self, d) -> str:
        """IU.F97 (14/12/2026): o repr de cada cota guardado pelo objeto (o comando troca o desenho alterado por uma
        cópia, `comandos.aplicar`); ~300 cotas da OBRA-7 a cada comando."""
        guardados = getattr(self, "_reprs_desenhos", None)
        if guardados is None:
            guardados = self._reprs_desenhos = {}
        par = guardados.get(id(d))
        if par is None or par[0] is not d:
            if len(guardados) > 20000:
                guardados.clear()
            par = guardados[id(d)] = (d, repr(d))
        return par[1]

    def _desenhar_desenhos_em_passos(self, antigos: list | None = None, antes: list = ()):
        """`_desenhar_desenhos` em passos, um por desenho (item 7 do 3º ranking, `estructo_ui.planta.passos`)."""
        from estructo.desenho import cotas as ct
        self.itens_desenho: dict[str, list] = {}
        self.itens_referencia_bloqueada: dict[str, list] = {}       # P.17g: referência externa sem seleção
        self.pontos_auto_furo: dict[str, tuple[float, float]] = {}   # ponto automático do texto de cada furo (m)
        self._desenhos_mantidos = set()
        cor_layer = QColor(self.cores["titulo"])
        visiveis = self._desenhos_visiveis()
        cena = self.cena
        gravados = getattr(cena, "gravados", None)
        # só as cotas se repõem; um detalhe típico desenha a geometria em `_expandir_detalhes` (tudo refeito)
        por_partes = gravados is not None and not any(d.tipo == "Detalhe" for d in visiveis)
        desenhos = self._expandir_detalhes(visiveis, cor_layer)
        mapa = self.mapa_de_ancoras() if any(getattr(d, "ancoras", None) for d in desenhos) else {}
        if not por_partes:
            for d in desenhos:
                if not d.pontos:
                    continue
                dono, itens = self.desenhar_anotacao(d, cor_layer, mapa)
                self.itens_desenho.setdefault(dono, []).extend(itens)
                yield
            return None
        contexto = (repr(self.estilo_projeto), self.mostrar_cadeado, self.texto_pela_base, self.z_anotacao,
                    cor_layer.name())
        velhos: dict = {}
        for k, seg in enumerate(antigos or ()):
            velhos.setdefault(seg[0], []).append((k, seg))
        plano, ultimo = [], -1
        for d in desenhos:
            if not d.pontos:
                continue
            valor = ((contexto, self._repr_do_desenho(d), ct.pontos_da_cota(d, mapa))
                     if d.tipo in ct.TIPOS_COTA and not hasattr(d, "_dono") else None)
            fila = velhos.get(d.id)
            k, velho = fila.pop(0) if fila else (-1, None)
            fica = velho is not None and valor is not None and k > ultimo and velho[1] == valor
            if fica:
                ultimo = k
            elif velho is not None:
                self._tirar_itens(velho[3])
            plano.append((d, valor, velho if fica else None))
        for fila in velhos.values():
            for _k, velho in fila:
                self._tirar_itens(velho[3])
        proximo, alvo = [None] * len(plano), None
        for i in range(len(plano) - 1, -1, -1):
            proximo[i] = alvo
            if plano[i][2] is not None and plano[i][2][3]:
                alvo = plano[i][2][3][0]
        if alvo is not None:            # o que veio antes dos desenhos fica antes da primeira cota que ficou
            for item in antes:
                if item.scene() is cena:
                    item.stackBefore(alvo)
        partes, refeitos = [], set()
        for i, (d, valor, velho) in enumerate(plano):
            if velho is not None:
                self.itens_desenho.setdefault(velho[2], []).extend(velho[4])
                partes.append(velho)
                continue
            cena.gravados = topo = []
            dono, itens = self.desenhar_anotacao(d, cor_layer, mapa)
            cena.gravados = gravados
            if proximo[i] is not None:
                for item in topo:
                    item.stackBefore(proximo[i])
            self.itens_desenho.setdefault(dono, []).extend(itens)
            refeitos.add(dono)
            partes.append((d.id, valor, dono, topo, list(itens)))
            yield
        # as cotas que ficaram inteiras (nenhum item do dono refeito) não precisam de estilo de novo
        self._desenhos_mantidos = {seg[2] for seg in partes if seg[2] not in refeitos} if antigos is not None else set()
        return partes

    def _expandir_detalhes(self, desenhos: list, cor_layer: QColor) -> list:
        """J.20: cada detalhe típico desenha a geometria (linhas, polilinhas, círculos e arcos) aqui e devolve as
        anotações dele, na posição da planta, para o laço dos desenhos; todas as partes respondem pelo ID do detalhe.
        A geometria cresce com a escala da vista (estructo.desenho.detalhes_tipicos); textos e cotas ficam em mm de
        papel, e a cota mostra a medida do objeto detalhado."""
        from estructo.desenho import detalhes_tipicos as dt
        from estructo.desenho import referencia_externa as rx
        saida = []
        for d in desenhos:
            if d.tipo != "Detalhe" or not d.pontos:
                saida.append(d)
                continue
            referencia = isinstance(d.conteudo, dict) and bool(d.conteudo.get("tamanho_real"))
            cfg = rx.config(d) if referencia else None
            if referencia and (not getattr(self, "referencias_visiveis", True) or not cfg["visivel"]):
                continue                                      # Ligar/desligar referências; P.17g: a própria oculta
            try:
                prims, anots = dt.expandir(d, self.escala_vista)
            except (dt.ArquivoInvalido, TypeError, ValueError):
                continue                                      # a validação do projeto acusa o conteúdo ruim
            cor = QColor(d.cor) if d.cor else cor_layer
            if referencia and cfg["cores_originais"] and len(cfg["cores"]) == len(d.conteudo.get("primitivas", [])):
                # P.17g: as cores do DXF, um caminho por cor; branco/preto (ACI 7) na cor do texto do fundo atual
                grupos: dict[str, list] = {}
                for p, c in zip(prims, cfg["cores"]):
                    grupos.setdefault(self.cores["texto"] if c in ("#FFFFFF", "#000000") else c, []).append(p)
                grupos_de_cor = list(grupos.items())
            else:
                grupos_de_cor = [("", prims)]
            for cor_grupo, prims_grupo in grupos_de_cor:
                self._desenhar_primitivas_do_detalhe(d, prims_grupo, QColor(cor_grupo) if cor_grupo else cor,
                                                     bloqueada=bool(referencia and cfg["bloqueada"]))
            for parte, original in anots:
                if parte.tipo.startswith("Cota "):           # a medida do objeto, não a do modelo aumentado
                    g = self.geometria_da_cota(original.tipo, original.pontos, original.orientacao, "")
                    if g is not None:
                        parte.texto = original.texto.replace("<>", g.texto) if original.texto else g.texto
                if not parte.cor and d.cor:
                    parte.cor = d.cor
                parte._dono = d.id
                saida.append(parte)
        return saida

    def _desenhar_primitivas_do_detalhe(self, d, prims: list, cor: QColor, bloqueada: bool = False) -> None:
        """Geometria do detalhe (ou de uma cor da referência externa) num caminho; P.17g: a referência com a seleção
        bloqueada não leva o ID (o clique e a janela não a pegam) e fica em `itens_referencia_bloqueada`."""
        caminho = QPainterPath()
        for p in prims:
            if p.tipo in ("Linha", "Polilinha"):
                caminho.moveTo(*p.pontos[0])
                for q in p.pontos[1:]:
                    caminho.lineTo(*q)
                if p.fechada:
                    caminho.closeSubpath()
            elif p.tipo == "Círculo":
                caminho.addEllipse(QPointF(*p.pontos[0]), p.raio, p.raio)
            else:                                         # Arco: no Qt o y da cena cresce para cima (vista)
                cx, cy = p.pontos[0]
                caminho.moveTo(cx + p.raio * math.cos(p.inicio), cy + p.raio * math.sin(p.inicio))
                caminho.arcTo(QRectF(cx - p.raio, cy - p.raio, 2 * p.raio, 2 * p.raio),
                              -math.degrees(p.inicio), -math.degrees(p.varredura))
        raiz = QGraphicsPathItem(caminho)
        caneta = QPen(cor, 1.0)
        caneta.setCosmetic(True)
        raiz.setPen(caneta)
        raiz.setZValue(Z_ROTULO)
        self.cena.addItem(raiz)
        if bloqueada:
            raiz.setData(1, "referencia_bloqueada")
            self.itens_referencia_bloqueada.setdefault(d.id, []).append(raiz)
            return
        raiz.setData(4, d.id)
        raiz.setData(1, "desenho")
        if d.cor:
            raiz.setData(6, cor.name().upper())
        self.itens_desenho.setdefault(d.id, []).append(raiz)

    def _desenhar_hospedados(self) -> None:
        """Furos em vigas e consolos: o que fica preso a um pilar ou viga da planta."""
        self.contornos_furo_viga = {}
        self._desenhar_furos_viga()
        self._desenhar_consolos()

    def _desenhar_consolos(self) -> None:
        """P.12e1c: o contorno do consolo na face do pilar ou da viga e o nome dele junto da ponta, na altura da seção do pilar, fora
        dos outros títulos da planta e com linha de chamada quando fica afastado (`titulos_consolos`). Vai em
        `itens_desenho`, como o furo."""
        from estructo import titulos_consolos as tc
        from estructo.modelo import consolos as cs
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None) if self.edificio else None
        if pav is None or not pav.consolos or not self.visivel_no_modelo("Pilar") or not self._layer_ligado("consolos"):
            return
        familias = {f.id: f for f in self.edificio.familias_consolo}
        cor_titulo = self.cor_parte("Consolo", "titulo")
        titulo_visivel = self.parte_visivel("Consolo", "titulo")
        fonte = QFont(FONTE_PADRAO)
        fonte.setStyleHint(QFont.StyleHint.SansSerif)
        fonte.setPointSizeF(10.0)
        altura_mm = pl.ALTURAS_TEXTO_MM["consolo"]
        titulos, partes = [], []
        for c in pav.consolos:
            onde = cs.lugar(self.edificio, pav, c)
            if onde is None:
                continue
            familia = familias[c.familia_id]
            contorno = onde.contorno(familia)
            caminho = QPainterPath()
            caminho.addPolygon(QPolygonF([QPointF(*q) for q in contorno]))
            caminho.closeSubpath()
            raiz = QGraphicsPathItem(caminho)
            raiz.setData(4, c.id)
            raiz.setData(1, "consolo")
            raiz.setZValue(Z_ROTULO)
            raiz.setPen(self.caneta_parte("Consolo", "contorno", QColor(self.cor_parte("Consolo", "contorno"))))
            self.contornos_furo_viga[c.id] = [tuple(q) for q in contorno]
            itens = [raiz]
            if titulo_visivel:
                t = TextoCad(c.nome, raiz)
                t.setFont(fonte)
                t.setBrush(QColor(cor_titulo))
                t.setData(7, cor_titulo)
                k = self._anotacao(t, altura_mm, t.font())
                t.setData(5, "texto_furo")
                if self.modo_plotagem:                     # o traço da seção do pilar
                    t.espessura_papel = (ESPESSURA_DIMENSAO_MM, altura_mm)
                itens.append(t)
                r = t.boundingRect()
                titulos.append(tc.Titulo(tuple(contorno), onde.direcao, r.width() * k, r.height() * k))
                partes.append(itens)
            self.cena.addItem(raiz)
            self.itens_desenho[c.id] = itens
        if not titulos:
            return
        k = pl.altura_no_modelo(1.0, self.escala_vista)
        ocupados = tc.obstaculos(self.figuras, self.escala_vista,
                                 lambda tipo, parte: self.visivel_no_modelo(tipo) and self.parte_visivel(tipo, parte))
        ocupados += getattr(self, "_secoes_postas", [])         # na folha, a seção da viga levada para o outro lado
        for itens in self.itens_desenho.values():
            if itens[0].data(1) == "furo_viga":                 # «Furo», a seção e a altura, já desenhados
                for r in (t.mapRectToScene(t.boundingRect()) for t in itens[1:]):
                    ocupados.append((r.left(), r.top(), r.right(), r.bottom()))
        for titulo, itens, canto in zip(titulos, partes, tc.colocar(titulos, ocupados, k)):
            itens[1].setPos(*canto)
            if (chamada := tc.chamada(titulo, canto, k)) is not None:
                (de, ate), sublinhado = chamada
                linha = self._itens_da_chamada(de, ate, sublinhado, QColor(cor_titulo))
                linha.setParentItem(itens[0])
                for item in (linha, *linha.childItems()):
                    item.setData(6, cor_titulo)              # fora da seleção, a cor do título
                    itens.append(item)

    def _desenhar_furos_viga(self) -> None:
        """J.3b (PLA-09): o quadro do furo com o X na faixa da viga e o título vermelho embaixo, em três linhas
        ("Furo", "20×20", "H25"), 2 mm no papel e sem linha de chamada (pedido de 11/11/2026), justificadas à esquerda
        no vértice inferior direito do furo (pedido de 11/11/2026 01h25). Vai em
        `itens_desenho` (o clique escolhe; a seleção pinta)."""
        if self.edificio is None or not self.pavimento_ativo or not self.visivel_no_modelo("Viga") \
                or not self._layer_ligado("furos_viga"):
            return
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None)
        if pav is None:
            return
        vigas = {v.id: v for v in pav.vigas}
        cor = QColor(self.cor_parte("Furo de viga", "quadro"))           # J.14b: partes do esquema
        cor_titulo = self.cor_parte("Furo de viga", "titulo")
        titulo_visivel = self.parte_visivel("Furo de viga", "titulo")
        fonte = QFont(FONTE_PADRAO)
        fonte.setStyleHint(QFont.StyleHint.SansSerif)
        fonte.setPointSizeF(10.0)
        metricas = QFontMetricsF(fonte)
        altura_mm = pl.ALTURAS_TEXTO_MM["furo_viga"]
        folga = pl.altura_no_modelo(altura_mm / 2, self.escala_vista)       # 1 mm no papel entre o furo e o texto
        for furo in getattr(pav, "furos_viga", ()):
            if not getattr(furo, "em_planta", True):      # furo só do detalhe da viga (editor de armaduras, 22/11)
                continue
            viga = vigas.get(furo.viga_id)
            contorno = pl.contorno_do_furo(viga, furo) if viga is not None else None
            if not contorno:
                continue
            caminho = QPainterPath()
            caminho.moveTo(*contorno[0])
            for q in contorno[1:]:
                caminho.lineTo(*q)
            caminho.closeSubpath()
            caminho.moveTo(*contorno[0])                  # o X
            caminho.lineTo(*contorno[2])
            caminho.moveTo(*contorno[1])
            caminho.lineTo(*contorno[3])
            direita = max(q[0] for q in contorno)        # x do vértice inferior direito (na tela)
            base = min(q[1] for q in contorno) - folga    # embaixo do furo na tela (y do modelo para cima)
            raiz = QGraphicsPathItem(caminho)
            raiz.setData(4, furo.id)
            raiz.setData(1, "furo_viga")
            self.contornos_furo_viga[furo.id] = [tuple(q) for q in contorno]
            raiz.setZValue(Z_ROTULO)
            raiz.setPen(self.caneta_parte("Furo de viga", "quadro", cor))
            itens = [raiz]
            self.pontos_auto_furo[furo.id] = (direita, base)
            dx, dy = furo.deslocamento_texto or (0.0, 0.0)     # grips do texto (pedido de 11/11/2026 18h27)
            for n, linha in enumerate(furo.linhas_titulo() if titulo_visivel else ()):
                t = TextoCad(linha, raiz)
                t.setFont(fonte)
                t.setBrush(QColor(cor_titulo))
                t.setData(7, cor_titulo)                  # título na cor da parte fora da seleção (PLA-09, J.14b)
                # justificada à esquerda no x do vértice inferior direito; a linha de cima encosta na folga (o topo
                # da caixa é o ascendente)
                t.setTransform(QTransform().translate(0.0, n * metricas.lineSpacing()))
                self._anotacao(t, altura_mm, t.font())
                # o Qt gira antes da transformação do item, que inverte o y (texto legível): o ângulo vai negativo para
                # o texto girar no sentido anti-horário do modelo
                t.setRotation(-math.degrees(furo.angulo_texto))
                t.setPos(direita + dx, base + dy)
                t.setData(5, "texto_furo")
                itens.append(t)
            self.cena.addItem(raiz)
            self.itens_desenho[furo.id] = itens
