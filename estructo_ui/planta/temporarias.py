"""Linha temporária e espelhar (`VistaPlanta`).

Métodos da `VistaPlanta` (item 10b da revisão de otimização, 27/11/2026), copiados sem mudança de
`planta/vista.py`; a vista herda deste mixin, e `self` é sempre a `VistaPlanta`.
"""
from __future__ import annotations

import math
from PySide6.QtGui import QColor
from PySide6.QtGui import QFont
from PySide6.QtGui import QPainterPath
from PySide6.QtGui import QPen
from PySide6.QtGui import QTransform
from PySide6.QtWidgets import QGraphicsEllipseItem
from PySide6.QtWidgets import QGraphicsPathItem
from estructo import planta as pl
from estructo.geometria import formas as fm
from estructo.geometria import snaps as sn
from estructo.modelo.elementos import FONTE_PADRAO
from estructo_ui.desenho2d.texto_romans import TextoCad
from estructo_ui.planta.comum import (COMANDOS_ANOTACAO, COMANDOS_DESENHO, ESPESSURA_TITULO_MM, LINHAS_EIXO_MM, Z_ROTULO)


class LinhasTemporariasMixin:
    # --- Linha (temporária) e Espelhar (pedidos de 09/11/2026 22h34 a 22h36) ---------------------------
    def _eixos_visiveis(self) -> list:
        """Eixos do edifício que aparecem nesta planta (21/11/2026: o apagado numa planta só some dela)."""
        from estructo.modelo.elementos import eixo_visivel
        return [x for x in (self.edificio.eixos if self.edificio is not None else ())
                if eixo_visivel(x, self.pavimento_ativo)]

    def _planta_de_locacao(self) -> bool:
        from estructo.modelo.emissao import TIPO_FUNDACAO
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None) \
            if self.edificio is not None else None
        return getattr(pav, "tipo", "") == TIPO_FUNDACAO

    def _segmentos_dos_eixos(self) -> list:
        return [tuple(tuple(q) for q in x.pontos) for x in self._eixos_visiveis() if len(x.pontos) == 2]

    def _desenhar_eixos(self, antigos: tuple | None = None) -> None:
        """J.3i: eixos de locação do edifício (em todas as plantas): traço-ponto com a bolha do nome nas duas pontas.

        IU.F91b (14/12/2026, cortar os tempos do modelador): no redesenho por partes (`antigos` = os eixos do redesenho
        anterior, no mesmo contexto) os eixos ficam na cena se os valores que o desenho lê saem iguais (todos ou
        nenhum). Eram refeitos a cada comando (~13 ms na OBRA-7), e as linhas que cruzam a planta inteira sujavam
        faixas dela toda na pintura."""
        self._eixos_da_cena = None
        if self.edificio is None:
            return
        mm = lambda v: pl.altura_no_modelo(v, self.escala_vista)     # noqa: E731
        estilo = self.estilo_projeto                                 # Estilos da planta (10/11/2026 05h11)
        nome_cor = estilo.eixo_cor or self.cor_parte("Eixo", "linha")      # J.14b: parte do esquema
        so_um_lado = self.modo_plotagem and getattr(self, "eixos_de_um_lado", False) and self._planta_de_locacao()
        visiveis = self._eixos_visiveis()
        cena = self.cena
        gravados = getattr(cena, "gravados", None)
        valor = None
        if gravados is not None:
            valor = (tuple((x.id, x.nome, tuple(tuple(q) for q in x.pontos)) for x in visiveis), nome_cor,
                     self.fundo_parte("Eixo", "bolha"), estilo.eixo_raio_bolha_mm, estilo.eixo_espessura_mm,
                     estilo.eixo_tipo_linha, estilo.eixo_texto_mm, self.escala_vista, so_um_lado, self.modo_plotagem)
        if antigos is not None:
            if valor is not None and antigos[0] == valor and all(r.scene() is cena for r in antigos[2]):
                self._eixos_da_cena = antigos
                self.itens_desenho.update(antigos[1])
                self._desenhos_mantidos = set(getattr(self, "_desenhos_mantidos", ())) | set(antigos[1])
                return
            self._tirar_itens(antigos[2])
        n = len(gravados) if gravados is not None else 0
        cor = QColor(nome_cor)
        fonte = QFont(FONTE_PADRAO)
        fonte.setStyleHint(QFont.StyleHint.SansSerif)
        fonte.setPointSizeF(10.0)
        r = mm(estilo.eixo_raio_bolha_mm)
        por_eixo: dict = {}
        for eixo in visiveis:
            if len(eixo.pontos) != 2 or math.dist(*eixo.pontos) <= 1e-9:
                continue
            (ax, ay), (bx, by) = eixo.pontos
            comp = math.hypot(bx - ax, by - ay)
            ux, uy = (bx - ax) / comp, (by - ay) / comp
            linha = QPainterPath()
            linha.moveTo(ax, ay)
            linha.lineTo(bx, by)
            raiz = QGraphicsPathItem(linha)
            raiz.setData(4, eixo.id)
            raiz.setData(1, "eixo_locacao")
            raiz.setData(6, nome_cor)
            raiz.setZValue(Z_ROTULO - 0.5)
            # espessura impressa (mm de papel): a caneta fica no modelo e o traço segue a escala, como no papel
            caneta = QPen(cor, mm(estilo.eixo_espessura_mm))
            padrao = LINHAS_EIXO_MM.get(estilo.eixo_tipo_linha, LINHAS_EIXO_MM["Traço-ponto"])
            if padrao:                                   # o Qt mede o padrão em larguras da caneta
                caneta.setDashPattern([v / estilo.eixo_espessura_mm for v in padrao])
            raiz.setPen(caneta)
            itens = [raiz]
            pontas = (((ax, ay), -1.0), ((bx, by), 1.0))
            if so_um_lado:
                # EO.3 (07/12/2026, planta de locação da entrega): a bolha só na ponta de cima (eixo vertical) ou da
                # esquerda (horizontal); a planta em 1:50 cabe na altura da folha A1
                vertical = abs(by - ay) >= abs(bx - ax)
                pontas = (max(pontas, key=lambda q: q[0][1]),) if vertical else (min(pontas, key=lambda q: q[0][0]),)
            for (px, py), s_ in pontas:   # a bolha fica para fora da ponta
                c = (px + s_ * ux * r, py + s_ * uy * r)
                bolha = QGraphicsEllipseItem(c[0] - r, c[1] - r, 2 * r, 2 * r, raiz)
                cheia = QPen(cor, 1.0)
                cheia.setCosmetic(True)
                bolha.setPen(cheia)
                # 21/11/2026 23h07: hachura cinza-escuro (nível 251) no círculo, pelo esquema (Eixo, bolha)
                bolha.setBrush(QColor(self.fundo_parte("Eixo", "bolha")))
                bolha.setData(1, "bolha_eixo")
                t = TextoCad(eixo.nome, raiz)
                t.setFont(fonte)
                t.setBrush(cor)
                bw, bh = t.boundingRect().width(), t.boundingRect().height()
                t.setTransform(QTransform().translate(-bw / 2, -bh / 2))
                self._anotacao(t, estilo.eixo_texto_mm, t.font())
                if self.modo_plotagem:          # 21/11/2026 23h27: o traço do título dos elementos (0,3 mm)
                    t.espessura_papel = (ESPESSURA_TITULO_MM, estilo.eixo_texto_mm)
                t.setPos(*c)
                itens += [bolha, t]
            self.cena.addItem(raiz)
            self.itens_desenho[eixo.id] = itens
            por_eixo[eixo.id] = itens
        if valor is not None:                 # fora do `resto` (que sai a cada redesenho): ficam com os seus
            raizes = list(gravados[n:])
            del gravados[n:]
            self._eixos_da_cena = (valor, por_eixo, raizes)

    def _referencias_com_linhas(self):
        # ocultos: sem snap. IU.F137: tudo visível (o comum), as figuras como estão; senão, a conferência por tipo
        # (não por figura: ~3.500 chamadas a `visivel_no_modelo` no LAZER da OBRA-7, ~1,3 ms)
        if self._tudo_visivel_no_modelo():
            figuras = self.figuras
        else:
            por_tipo: dict = {}
            figuras = [f for f in self.figuras
                       if (por_tipo[f.tipo] if f.tipo in por_tipo else por_tipo.setdefault(f.tipo, self.visivel_no_modelo(f.tipo)))]
        base = pl.referencias_de_snap(figuras)
        eixos = self._segmentos_dos_eixos() if self.visivel_no_modelo("Eixo") else []           # J.3i: os eixos dão snap (pontas e cruzamentos)
        if eixos:
            base = sn.somar(base, sn.referencias([p for seg in eixos for p in seg], eixos))
        base = sn.somar(base, self._referencias_dos_desenhos())
        return self.referencias_temporarias(base)

    def _referencias_dos_desenhos(self):
        """J.19: Nó nos pontos de definição das cotas e nas marcas de nível; Inserção no ponto dos textos, notas,
        títulos e símbolos; as hachuras dão os lados e o centro geométrico."""
        from estructo.desenho.cotas import TIPOS_COTA
        nos, insercoes, segmentos, desenhados = [], [], [], []
        for d in self._desenhos_visiveis() if self.edificio is not None else ():
            pts = [tuple(q) for q in d.pontos or ()]
            if not pts:
                continue
            if d.tipo in TIPOS_COTA:
                nos += pts
            elif d.tipo == "Hachura":
                desenhados.append(pts)
                segmentos += list(zip(pts, pts[1:] + pts[:1]))
            elif d.tipo == "Nível":
                nos.append(pts[0])
            else:
                insercoes.append(pts[0])
        return sn.referencias(segmentos=segmentos, desenhados=desenhados, insercoes=insercoes, nos=nos)

    def iniciar_anotacao(self, comando: str) -> None:
        """J.3h: Texto, Nível (planta ou vista), Inclinação (dois pontos) ou Nota; cada clique pede um desenho."""
        if comando not in COMANDOS_ANOTACAO:
            raise ValueError(comando)
        self._iniciar_comando_de_ponto(comando)

    def iniciar_forma(self, comando: str) -> None:
        """J.3g: Polilinha, Retângulo, Polígono, Círculo, Arco ou Elipse (temporários, decisão de 09/11/2026 22h39)."""
        if comando not in COMANDOS_DESENHO:
            raise ValueError(comando)
        self._iniciar_comando_de_ponto(comando)

    def _ao_limpar_temporarias(self) -> None:
        self.linha_escolhida = None
        self.largar_grip_pendente()

    def _limpar_temporarias_depois(self) -> None:
        if getattr(self, "grips_vertice", None):
            self._mostrar_grips_vertice()

    def iniciar_linha(self) -> None:
        """Linha (L): cliques encadeados desenham linhas de construção (snaps, ortogonal, M/A/F, distância digitada)."""
        self._iniciar_comando_de_ponto("linha")

    def iniciar_espelhar(self) -> bool:
        """Espelhar a seleção: dois pontos do eixo de simetria (como a Linha); a prévia mostra o espelho."""
        if not self.elementos_escolhidos():
            return False
        self._iniciar_comando_de_ponto("espelhar")
        self.moveis, self.base_moveis = self._contornos_da_selecao(), None
        return True

    def iniciar_rodar(self) -> bool:
        """J.4 Rodar a seleção: o centro, um ponto da direção de referência e um da direção final (como no CAD);
        a prévia gira os contornos com o cursor."""
        if not self.elementos_escolhidos():
            return False
        self._iniciar_comando_de_ponto("rodar")
        self.moveis, self.base_moveis = self._contornos_da_selecao(), None
        return True

    def ids_escalaveis(self) -> frozenset[str]:
        """J.13: da seleção, o que escala (textos, desenhos e anotações); os elementos estruturais ficam."""
        return frozenset(i for i in self.elementos_escolhidos() if self.itens_desenho.get(i))

    def iniciar_escalar(self) -> bool:
        """J.13 Escalar a seleção: o ponto base e o fator digitado, ou dois cliques (o comprimento de referência e o
        novo; fator = novo / referência). A prévia escala as caixas dos desenhos com o cursor. False sem desenho."""
        escalaveis = self.ids_escalaveis()
        if not escalaveis:
            return False
        self._iniciar_comando_de_ponto("escalar")
        selecao = self.selecao
        self.selecao = escalaveis                       # a prévia mostra só o que escala
        self.moveis, self.base_moveis = self._contornos_da_selecao(), None
        self.selecao = selecao
        return True

    def _concluir_escalar(self, fator: float) -> None:
        base = self.base
        self.ativar_selecionar()
        self.escalarPedido.emit(base, float(fator))

    @staticmethod
    def angulo_do_rodar(centro, referencia, final) -> float:
        """Ângulo (rad, anti-horário, em (−π, π]) da direção centro→referência até centro→final."""
        a = math.atan2(final[1] - centro[1], final[0] - centro[0]) - math.atan2(referencia[1] - centro[1],
                                                                                   referencia[0] - centro[0])
        while a <= -math.pi:
            a += 2 * math.pi
        while a > math.pi:
            a -= 2 * math.pi
        return a

    def iniciar_estender(self) -> bool:
        """F12 ou S+Enter (pedido de 10/11/2026): com a seleção feita pela caixa da direita para a esquerda, ponto base
        e destino; os vértices dentro da caixa andam (os pilares inteiros). False sem a caixa de cruzamento."""
        escolhidos = self.elementos_escolhidos()
        if not escolhidos or self.caixa_cruzamento is None or not escolhidos <= self.ids_da_caixa:
            return False                                # sem caixa, ou a seleção mudou por outra via
        caixa = self.caixa_cruzamento
        self._iniciar_comando_de_ponto("estender")
        self.caixa_cruzamento = caixa
        self.moveis, self.base_moveis = self._contornos_da_selecao(), None
        return True

    def iniciar_mover(self) -> bool:
        """F4 ou M+Enter com seleção (pedido de 11/11/2026): a seleção "descola" e segue o mouse, presa pelo ponto onde
        o cursor estava (sem cursor na planta, pelo centro da seleção); o clique (ou x;y digitado) é a posição final.
        F (ou F+Enter na linha de comando) devolve a seleção ao lugar e pede o ponto inicial e o final: o deslocamento
        é o da reta entre os dois (snaps, ortogonal, distância digitada; depois do ponto inicial, F volta a ser a
        referência)."""
        if not self.elementos_escolhidos():   # cortes não se movem nem copiam (J.1h)
            return False
        self._iniciar_comando_de_ponto("mover")
        ids = self._ids_do_mover()
        self.moveis = self._contornos_da_selecao(ids)
        self._criar_copia_mover(ids)                    # IU.F87: a cópia idêntica acompanha o cursor
        pixel = getattr(self, "_ultimo_pixel", None)
        if pixel is not None and self.cursor_na_planta:
            # IU.F88: pelo pixel do mouse (o zoom da roda ou o arrasto mudam o ponto do modelo sob o cursor parado; o
            # `ponto_cursor` guardado ficava do quadro anterior e a cópia nascia longe do cursor)
            base = self._modelo_no_pixel(*pixel)
        elif self.ponto_cursor is not None and self.cursor_na_planta:
            base = (float(self.ponto_cursor[0]), float(self.ponto_cursor[1]))
        else:
            xs = [x for c in self.moveis for x, _y in c] or [0.0]
            ys = [y for c in self.moveis for _x, y in c] or [0.0]
            base = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
        self.base = self.base_moveis = base
        self.mover_flutuante = True
        self._atualizar_marcador()
        return True

    mover_flutuante = False

    def mover_por_dois_pontos(self) -> bool:
        """F durante o Mover flutuante: a seleção volta ao lugar; o próximo clique é o ponto inicial e o seguinte o
        final."""
        if self.comando != "mover" or not self.mover_flutuante:
            return False
        self.mover_flutuante = False
        self.base = self.base_moveis = None
        if self._copia_mover is not None:
            self._copia_mover.setVisible(False)
        self.cursorMudou.emit("Mover: clique o ponto inicial (F de novo: ponto de referência)")
        self._atualizar_marcador()
        return True

    def iniciar_copia(self) -> bool:
        """Ctrl+Shift+C com seleção: pede o ponto base (clique ou x;y digitado)."""
        if not self.elementos_escolhidos():   # cortes não se movem nem copiam (J.1h)
            return False
        self._iniciar_comando_de_ponto("copiar")
        return True

    def iniciar_colar(self, base, contornos) -> None:
        """Ctrl+V: a cópia acompanha o cursor pelo ponto base; o clique (ou x;y digitado) fixa onde ele vai."""
        self._iniciar_comando_de_ponto("colar")
        self.moveis, self.base_moveis = list(contornos), tuple(base)

    def _opcoes_lancamento(self) -> dict:
        if self.lancamento is None:
            return {}
        return dict(self.fonte_lancamento() if self.fonte_lancamento is not None else {})

    def confirmar_vazio(self) -> bool:
        """Enter ou botão direito no comando Laje: confirma o vazio escolhido; o título passa a seguir o cursor e o
        próximo clique dentro do contorno fixa a posição (e cria a laje)."""
        if self.comando != "laje":
            return False
        if self.pontos_viga:                            # J.3: contorno desenhado, fechado pelo Enter
            if len(self.pontos_viga) < 3:
                return False
            self.vazio_escolhido = [tuple(p) for p in self.pontos_viga]
            self.pontos_viga, self.base = [], None
        if self.vazio_escolhido is None:
            return False
        self.fase_laje = "titulo"
        self._atualizar_marcador()
        return True

    def forma_lancamento(self) -> str:
        """Forma da abertura ou do fechamento de bordo: "Retangular", "Circular" ou "Poligonal"."""
        return self.combo_forma.currentData() or "Poligonal"

    def definir_forma(self, forma: str) -> None:
        self.combo_forma.setCurrentIndex(self.combo_forma.findData(forma))

    def _forma_escolhida(self) -> None:
        if self.comando in self.formas_por_comando:
            self.formas_por_comando[self.comando] = self.forma_lancamento()
            self.pontos_viga, self.base = [], None      # troca de forma recomeça o desenho
            self._atualizar_marcador()
            self.canvas.setFocus()

    def _forma_ate(self, ponto):
        """Retângulo (cantos base e ponto) ou círculo (centro na base, ponto no círculo), como no Desenho (J.3g)."""
        if self.forma_lancamento() == "Retangular":
            return fm.retangulo(tuple(self.base), tuple(ponto))
        return fm.circulo(tuple(self.base), tuple(ponto))
