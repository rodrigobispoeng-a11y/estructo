"""Carga e desenho da planta, e hachuras (`VistaPlanta`).

Métodos da `VistaPlanta` (item 10b da revisão de otimização, 27/11/2026), copiados sem mudança de
`planta/vista.py`; a vista herda deste mixin, e `self` é sempre a `VistaPlanta`.
"""
from __future__ import annotations

from itertools import accumulate, compress, islice
from operator import is_not, itemgetter, or_

import math
from PySide6.QtCore import QPointF
from PySide6.QtCore import QRectF
from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush
from PySide6.QtGui import QColor
from PySide6.QtGui import QFont
from PySide6.QtGui import QFontMetricsF
from PySide6.QtGui import QLinearGradient
from PySide6.QtGui import QPainterPath
from PySide6.QtGui import QPen
from PySide6.QtGui import QPolygonF
from PySide6.QtGui import QTransform
from PySide6.QtWidgets import QGraphicsEllipseItem
from PySide6.QtWidgets import QGraphicsItem
from PySide6.QtWidgets import QGraphicsLineItem
from PySide6.QtWidgets import QGraphicsPathItem
from PySide6.QtWidgets import QGraphicsPolygonItem
from PySide6.QtWidgets import QGraphicsRectItem
from PySide6.QtWidgets import QGraphicsSimpleTextItem
from PySide6.QtWidgets import QGraphicsTextItem
from estructo import planta as pl
from estructo_ui.planta.passos import esgotar
from estructo_ui.planta import cubetas_juntas
from estructo.desenho.fonte_romans import tracos_do_texto
from estructo.geometria.poligonos import FORA as pg_FORA
from estructo.geometria.poligonos import centroide as pg_centroide
from estructo.geometria.poligonos import ponto_no_poligono as pg_ponto_no_poligono
from estructo_ui.desenho2d.anotacoes import ESTILOS_HACHURA
from estructo_ui.desenho2d.anotacoes import SIMBOLO_NIVEL_MM
from estructo_ui.desenho2d.anotacoes import TEXTO_NOTA
from estructo_ui.desenho2d.texto_romans import TextoCad, eh_tracos_do_texto, filhos_desenhados
from estructo_ui.tema import CORES
from estructo_ui.planta.comum import (BRANCO_PILAR_NASCE, CenaPlanta, CHAVES_DO_ESQUEMA, CINZA_FACE_SAPATA, CORES_CARGAS, COR_CONCRETO,
    ESPESSURA_DIMENSAO_MM, ESPESSURA_TITULO_MM, FOLGA_ROTULO_PILAR_MM, FOLGA_TITULO_VIGA, MARGEM_CENA,
    NIVEL_HACHURA_CLARA, PARTES_DA_FIGURA, PASSO_CONCRETO_MM, PONTO_CONCRETO_MM, RAIO_APOIO,
    RAIO_CANTO_CUBETA, SIMBOLO_CORTE_MM, TEXTO_NIVEL_X, TRIANGULO_CONCRETO_MM, Z,
    Z_ROTULO, Z_VIZINHO, _CORES, _ItemTraco, item_da_figura,
    _aneis, _caneta_1px, _detalhes, _misturar, _poligono_arredondado,
    _simbolo_de_nivel, _triangulo_do_canto)


def sem_os_trechos(caminho: QPainterPath, trechos, tol: float = 1e-4) -> QPainterPath:
    """O contorno do caminho (polígonos fechados) sem as arestas que caem sobre algum dos segmentos (p, q) dados: a
    ponta cortada da laje na seção rebatida fica aberta (10/12/2026)."""
    def sobre(p, q, a, b) -> bool:
        dx, dy = b[0] - a[0], b[1] - a[1]
        n = math.hypot(dx, dy)
        if n <= tol:
            return False
        for r in (p, q):
            if abs((r[0] - a[0]) * dy - (r[1] - a[1]) * dx) / n > tol:
                return False
            t = ((r[0] - a[0]) * dx + (r[1] - a[1]) * dy) / (n * n)
            if t < -tol / n or t > 1 + tol / n:
                return False
        return True
    saida = QPainterPath()
    for poligono in caminho.toSubpathPolygons():
        pts = [(poligono[i].x(), poligono[i].y()) for i in range(poligono.size())]
        if len(pts) > 1 and math.dist(pts[0], pts[-1]) > tol:
            pts.append(pts[0])
        arestas = list(zip(pts, pts[1:]))
        cortadas = [k for k, (p, q) in enumerate(arestas) if any(sobre(p, q, a, b) for a, b in trechos)]
        if cortadas:                     # começa depois de uma aresta tirada: a borda aberta sai numa peça só
            arestas = arestas[cortadas[0]:] + arestas[:cortadas[0]]
        caneta = False
        for p, q in arestas:
            if any(sobre(p, q, a, b) for a, b in trechos):
                caneta = False
                continue
            if not caneta:
                saida.moveTo(*p)
                caneta = True
            saida.lineTo(*q)
    return saida


def _caminho_da_rampa(f: pl.Figura) -> QPainterPath:
    cheio = QPainterPath()
    cheio.addPolygon(QPolygonF([QPointF(x, y) for x, y in f.rampa]))
    cheio.closeSubpath()
    return cheio


# IU.F123: bits de cada dicionário da figura na contagem do segmento (`_marcar_segmento`)
ALTURA_NOME_ESTACA_MM = 2.0             # no papel, como na planta de locação
_BITS_CONTAGEM = 32
_SEXTO = itemgetter(5)

SEM_MAPA: dict = {}                  # R.12: o mapa do aproveitamento está desligado (ligado e sem cores é outro dicionário)


class DesenhoPlantaMixin:
    # --- carga e desenho -------------------------------------------------------------------------
    # MS.2 (11/12/2026): as referências de snap da planta (~70 ms na OBRA-7) só se calculam quando alguém as consulta
    # (snap de um comando); o redesenho só as marca como vencidas (None)
    _referencias_valor = None

    @property
    def referencias(self):
        valor = self._referencias_valor
        if valor is None:
            valor = self._referencias_valor = self._referencias_com_linhas()
        return valor

    @referencias.setter
    def referencias(self, valor) -> None:
        self._referencias_valor = valor

    @property
    def cores(self) -> dict:
        """Cores pelo fundo que de fato se pinta: no tema escuro o fundo "claro" da vista também é escuro, e as cores
        claras (grade quase branca) ficavam gritando sobre ele (Eng. Rodrigo, 10/11/2026, Fôrmas e Verificação)."""
        fixas = self._cores_fixas
        return fixas if fixas is not None else self._cores_do_esquema()

    def cores_da_grade(self) -> dict:
        """IU.F133: a grade e os eixos da origem leem só as cores de apoio da tela, que seguem o tema (as mesmas de
        `cores`; no papel a grade não é pintada). Antes cada pintura do fundo refazia o esquema inteiro (~1 ms)."""
        fixas = self._cores_fixas
        return fixas if fixas is not None else _CORES[self.fundo_e_escuro()]

    def cor_do_marcador(self) -> str:
        """IU.F136 (19/12/2026, o 1º movimento depois de um comando): a cor do marcador (snap, prévia, leitura do
        cursor) é de apoio da tela, a mesma de `cores["marcador"]`, que fora do redesenho refazia o esquema inteiro a
        cada leitura (1–4 ms, até 6 leituras por movimento do mouse num comando)."""
        return self.cores_da_grade()["marcador"]

    # M.2d3: dentro de um `redesenhar` o esquema não muda; as cores saem uma vez por desenho (antes, uma vez por figura
    # e por rótulo: ~2 ms cada, a maior parte dos 100 ms de redesenho do edifício-modelo depois de cada comando)
    _cores_fixas: dict | None = None

    def _sobreposicao_esquema(self) -> dict:
        """O esquema de plotagem gravado no edifício (sobreposição ao padrão do programa)."""
        return getattr(self.edificio, "esquema_plotagem", None) or {}

    def _antes_de_plotar(self) -> None:
        if self.comando is not None:
            self.ativar_selecionar()                    # fôrmas sem edição (resposta 6 de 01h06)

    def _cores_do_esquema(self) -> dict:
        """As cores da planta (chaves de `_CORES`) pelo esquema no estado atual; as de apoio da tela (grade, eixos da
        origem, marcador) seguem o tema, e somem no papel."""
        cores = dict(_CORES[self.fundo_e_escuro()])
        for chave, (objeto, parte) in CHAVES_DO_ESQUEMA.items():
            cores[chave] = self.cor_parte(objeto, parte)
        for tipo, (contorno, fundo) in PARTES_DA_FIGURA.items():
            cores[tipo] = (self.cor_parte(tipo, contorno),
                           self.fundo_parte(tipo, fundo) if fundo else
                           ("#00000000" if tipo != "Abertura" else self.fundo_pintado().name()))
        for tipo in ("Pilar", "Viga", "Laje", "Muro", "Parede", "Bloco", "Cortina", "Sondagem"):
            cores[f"titulo.{tipo}"] = self.cor_parte(tipo, "titulo")
            cores[f"dimensao.{tipo}"] = self.cor_parte(tipo, "dimensao")
        if self.modo_plotagem:
            for chave in ("grade", "grade_forte", "x", "y"):
                cores[chave] = "#FFFFFF"
        else:
            # 22/11/2026 21h19: o pilar que continua e o que morre ficaram vermelhos no modelador; a hachura clara
            # (variação de seção e desnível) continua no cinza de antes (nível 11)
            cores["hachura_clara"] = self._cor_do_nivel(NIVEL_HACHURA_CLARA)
        return cores

    def grade_visivel(self) -> bool:
        return self.grade_ligada and not self.modo_plotagem

    def definir_plotagem(self, ligada: bool, _penas=None) -> None:
        """Ctrl+P: estado fôrmas (ligada) ou de volta ao modelador."""
        self.definir_estado_plotagem("formas" if ligada else "modelador")

    def _penas_nos_itens(self) -> None:
        """Depois de pintar: o que ainda tem cor (saturada) vai para a pena de texto, como sai na impressão."""
        if not self.modo_plotagem:
            return
        tinta = QColor(self.cor_parte("Texto", "texto"))
        for item in self.cena.items():
            if item.data(5) == "hachura" or eh_tracos_do_texto(item):   # 19h27: a hachura sai na cor e transparência
                continue                                # escolhidas; IU.F138: o filho que pinta o texto segue o texto
            if isinstance(item, (QGraphicsSimpleTextItem, QGraphicsPathItem, QGraphicsRectItem, QGraphicsEllipseItem,
                                 QGraphicsLineItem, QGraphicsPolygonItem)):
                caneta = item.pen()
                if caneta.style() != Qt.PenStyle.NoPen and caneta.color().saturation() > 0:
                    caneta.setColor(tinta)
                    item.setPen(caneta)
                pincel = item.brush()
                if pincel.style() != Qt.BrushStyle.NoBrush and pincel.color().saturation() > 0:
                    pincel.setColor(QColor("#FFFFFF") if not isinstance(item, QGraphicsSimpleTextItem) else tinta)
                    item.setBrush(pincel)
            elif isinstance(item, QGraphicsTextItem) and item.defaultTextColor().saturation() > 0:
                item.setDefaultTextColor(tinta)

    def carregar(self, edificio, pavimento_id: str | None = None, enquadrar: bool = True) -> None:
        self._redesenhar_ao_aparecer = False
        if edificio is not self.edificio:
            self.esquecer_cenas()                       # M2b: as cenas guardadas eram de outro edifício
        self.edificio = edificio
        if edificio is not None and (pavimento_id is None or not any(p.id == pavimento_id for p in edificio.pavimentos)):
            pavimento_id = edificio.pavimentos[0].id if edificio.pavimentos else None
        if self._cenas_guardadas and pavimento_id != self.pavimento_ativo:
            self._largar_cena_guardada(pavimento_id)   # M2b: o pavimento é desenhado na cena atual
        self.pavimento_ativo = pavimento_id
        self.redesenhar()
        if enquadrar:
            self.enquadrar()
            self._enquadrar_pendente = True

    TIPOS_SO_FIGURAS = frozenset({"Pilar", "Viga", "Laje", "Abertura", "Bordo", "Escada", "Muro", "Parede", "Bloco",
                                  "CortinaEstacas", "Sondagem"})

    def aplicar(self, diferenca=None) -> None:
        """Diferença do modelo (executar, desfazer, refazer): a planta do pavimento é refeita, sem mexer no zoom.
        J.7 (latência do G05A): se a diferença só tem elementos que a planta mostra como figuras, não há corte
        desenhado e as figuras saem iguais às desenhadas (exceção numa ocorrência que não é a da planta, por exemplo),
        o desenho fica como está.

        11/12/2026 (modelador sem travar): escondida atrás de outra aba com a janela na tela (a planta do Início com o
        modelador aberto), a planta só anota que mudou e se redesenha ao aparecer: é o mesmo desenho do fim."""
        self.invalidar_cenas()                          # M2b: o modelo mudou
        if self._escondida_na_janela():
            self._mover_adiado = None
            self._redesenhar_ao_aparecer = True
            return
        if self._etapa2_pendente:                   # IU.F105: dois comandos no mesmo quadro: a 2ª etapa antes
            self._completar_etapa2()
        if self._aplicar_adiado(diferenca):         # IU.F87: Mover com a tela parada, como o TQS
            return
        if self._aplicar_adiado_viga(diferenca):    # IU.F94: propriedades da viga, como o TQS
            return
        # IU.F141 (19/12/2026, notebook): a planta com cortes (as obras importadas do TQS trazem os rebatidos) também
        # vai em duas etapas: a 2ª é o redesenho inteiro, que refaz os cortes. Os caminhos curtos que deixam o resto da
        # planta como está (só desenhos, figuras iguais) continuam sem cortes: o corte lê o modelo e a caixa da planta
        if self._aplicar_em_duas_etapas(diferenca):         # IU.F105: o elemento já, o resto no quadro seguinte
            return
        if diferenca is not None and self.edificio is not None and self.pavimento_ativo and not self.ids_dos_cortes():
            entradas = (*diferenca.criados, *diferenca.alterados, *diferenca.apagados)
            # 23/11/2026: carga da laje ou da viga mudou (lançar, mover, editar, apagar): as figuras saem iguais, mas
            # o desenho das cargas não
            cargas = any(getattr(e.antes, nome, None) != getattr(e.depois, nome, None)
                         for e in diferenca.alterados for nome in ("cargas", "cargas_lineares"))
            # PRE.8d: idem com os painéis alveolares, que se desenham à parte das figuras
            cargas = cargas or any(getattr(getattr(e.antes, "nervura", None), "paineis", None)
                                   != getattr(getattr(e.depois, "nervura", None), "paineis", None) for e in diferenca.alterados)
            if entradas and all(e.tipo in self.TIPOS_SO_ANOTACAO for e in entradas) and self._so_desenhos_cabem():
                self._redesenhar_so_desenhos()
                return
            if entradas and not cargas and all(e.tipo in self.TIPOS_SO_FIGURAS for e in entradas):
                figuras = self._figuras_do_pavimento()
                if figuras == self.figuras:
                    return
                self.redesenhar(figuras)          # as figuras já calculadas (sem a conta de novo)
                return
        self.redesenhar()

    def _escondida_na_janela(self) -> bool:
        janela = self.window()
        return janela is not self and janela.isVisible() and not self.isVisible()

    def showEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        super().showEvent(evento)
        if getattr(self, "_redesenhar_ao_aparecer", False):
            self._redesenhar_ao_aparecer = False
            self.redesenhar()

    # 11/12/2026 (fluidez, título automático): a diferença só de anotações (títulos, textos, cotas) não muda as
    # figuras da planta (nenhuma conta delas lê `pavimento.desenhos`): refaz só os desenhos, no mesmo lugar da pilha
    TIPOS_SO_ANOTACAO = frozenset({"DesenhoPlanta", "GrupoTitulosPlanta"})

    def _so_desenhos_cabem(self) -> bool:
        """O caminho curto vale com a planta já desenhada do jeito comum (sem a folha arranjada nem isolamento)."""
        return (getattr(self, "_marca_desenhos", None) is not None and self._marca_desenhos.scene() is self.cena
                and not (self.modo_plotagem and getattr(self, "arranjar_fundacao", False))
                and not self.ids_ocultos and self.ids_isolados is None)

    def _redesenhar_so_desenhos(self) -> None:
        """Tira da cena os itens dos desenhos e dos furos de viga (os dois vão em `itens_desenho`) e os desenha de
        novo logo antes da marca que `_redesenhar_cena` deixa depois deles: a ordem de empilhamento entre itens de
        mesmo Z (cargas, eixos) fica a da planta inteira. O resto do fim de `_redesenhar_cena` (seleção, referências,
        estilo da seleção, grip e marcador) é refeito como lá."""
        self._esquema_conferido = False
        partes = getattr(self, "_partes", None)
        if partes is not None:              # MS.2: os desenhos refeitos aqui entram como avulsos (tirados no próximo)
            for seg in partes.get("desenhos") or ():
                self._tirar_itens(seg[3])
            partes["desenhos"] = None
        externas = self._cores_fixas
        if externas is None:
            self._cores_fixas = self._cores_do_esquema()
        try:
            # `itens_desenho` também guarda as cargas, a volumetria e os eixos (desenhados depois da marca): esses ficam
            chaves = self._chaves_desenhos
            resto = {k: v for k, v in self.itens_desenho.items() if k not in chaves}
            for grupo in ({k: v for k, v in self.itens_desenho.items() if k in chaves},
                          getattr(self, "itens_referencia_bloqueada", {})):
                for itens in grupo.values():
                    for item in itens:
                        if item.parentItem() is None and item.scene() is self.cena:
                            self.cena.removeItem(item)
            self._arrasto_rotulo = None
            self._arrasto_vertice = None
            self._grip_pendente = None
            self.grips_vertice = []
            self._desenhar_desenhos()
            self._desenhar_hospedados()
            self._chaves_desenhos = frozenset(self.itens_desenho)
            # na ordem em que foram desenhados (sem `cena.items()`: no PySide, o conjunto dos invólucros criados por ele
            # apagava, ao sair, itens da planta feitos em Python sem referência guardada)
            novos = [i for grupo in (self.itens_desenho, getattr(self, "itens_referencia_bloqueada", {}))
                     for itens in grupo.values() for i in itens if i.parentItem() is None]
            for item in novos:
                item.stackBefore(self._marca_desenhos)
            for k, v in resto.items():
                self.itens_desenho.setdefault(k, v)
            existentes = ({f.elemento_id for f in self.figuras if f.camada == "ativo" and self.visivel_no_modelo(f.tipo)}
                          | self.ids_dos_cortes()
                          | {d.id for d in self._desenhos_do_pavimento()}
                          | {o.id for o in self._volumetria_do_pavimento()}
                          | {x.id for x in self._eixos_visiveis()}
                          | self.ids_das_cargas())
            self.selecao = frozenset(i for i in self.selecao
                                     if (i in existentes or not self.figuras) and self._layer_deixa_escolher(i))
            self._referencias_valor = None              # MS.2: na primeira consulta
            self._esmaecer_bloqueados()
            self._estilo_selecao()
            self._mostrar_grip()
            self._atualizar_marcador()
        finally:
            self._cores_fixas = externas

    def definir_pavimento(self, pavimento_id: str | None) -> None:
        if pavimento_id != self.pavimento_ativo:
            self.atualizar_planta_adiada()           # IU.F87: a cena guardada não leva o desenho atrasado
            self.limpar_linhas_temporarias()         # as linhas de construção são do pavimento em que nasceram
            self.cliques_forma = []                  # revisor M1 (J.3g): a forma em andamento também
            self._caixa = None                       # troca de pavimento larga só o transitório (caixa e base)
            self.caixa_selecao.setVisible(False)
            self.base = self.base2 = None
            self.pontos_viga = []                    # J.2: a viga em curso era do outro pavimento; o comando segue
            self.vazio_escolhido, self.fase_laje = None, "vazio"     # J.2e/J.2g: o vazio era do outro pavimento
            # M2b (12/12/2026): a cena deste pavimento fica guardada; a do outro volta guardada, se houver
            guardou = self._guardar_cena_atual()
            self.pavimento_ativo = pavimento_id
            if self.guardar_cenas:
                self._cena_do_pavimento(pavimento_id, guardou)
            else:
                self._redesenhar_sem_invalidar()

    def definir_vizinhos(self, vizinhos: str) -> None:
        if vizinhos not in pl.VIZINHOS or vizinhos == self.vizinhos:
            return
        self.vizinhos = vizinhos
        if self.combo_vizinhos.currentText() != vizinhos:
            self.combo_vizinhos.setCurrentText(vizinhos)
        self.redesenhar()

    def definir_fundo_escuro(self, escuro: bool) -> None:
        self.fundo_escuro = escuro
        self.redesenhar()

    def _figuras_do_pavimento(self) -> list:
        """Figuras da planta e, entre as lajes e as vigas, as cubetas das nervuradas e treliçadas (P.14)."""
        figuras = pl.figuras_da_planta(self.edificio, self.pavimento_ativo, self.vizinhos)
        if getattr(self, "locacao_conjunta", False):
            figuras += self._figuras_das_outras_fundacoes()
        if getattr(self, "forma_sem_locacao", False):      # D-1691: na folha de fôrmas, sem o que vai na locação
            from estructo.desenho import locacao_estacas as le
            pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None)
            if pav is not None:
                figuras = le.figuras_da_forma(self.edificio, pav, figuras)
        # o título levado pelo grip na escala da vista (gravado em 1:50, vale N/50; fila CD de 05/12/2026)
        figuras = [pl.figura_na_escala(f, self.escala_vista) for f in figuras]
        return figuras + pl.figuras_das_cubetas(self.edificio, self.pavimento_ativo)

    def _figuras_das_outras_fundacoes(self) -> list:
        """10/12/2026 (OBRA-7, D-1494): na folha de locação, os blocos, sapatas, vigas e os pilares que nascem nos
        outros pavimentos de fundação (`locacao_estacas.outras_fundacoes`), como a entrega leva os dois níveis de topo
        de bloco numa planta só."""
        from estructo.desenho import locacao_estacas as le
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None)
        saida = []
        for outro in le.outras_fundacoes(self.edificio, pav) if pav is not None else []:
            for f in pl.figuras_da_planta(self.edificio, outro.id, "Nenhum"):
                if f.camada != "ativo" or f.tipo in ("Laje", "Abertura", "Bordo", "Escada"):
                    continue
                if f.tipo == "Pilar" and f.situacao != "nasce":
                    continue
                saida.append(f)
        return saida

    def redesenhar(self, figuras: list | None = None) -> None:
        self.invalidar_cenas()          # M2b: quem pede o redesenho de fora mudou o modelo ou a vista
        self._redesenhar_sem_invalidar(figuras)

    def _passos_de_redesenhar(self, figuras: list | None = None):
        """`redesenhar` em passos (item 7 do 3º ranking): a miniatura da planta do Início anda aos poucos."""
        self.invalidar_cenas()
        self._esquema_conferido = False
        externas = self._cores_fixas
        if externas is None:
            self._cores_fixas = self._cores_do_esquema()
        try:
            yield from self._passos_do_redesenho(figuras)
        finally:
            self._cores_fixas = externas

    def _redesenhar_sem_invalidar(self, figuras: list | None = None) -> None:
        self._esquema_conferido = False                 # J.14b: a sobreposição do edifício pode ter mudado
        externas = self._cores_fixas
        if externas is None:
            self._cores_fixas = self._cores_do_esquema()
        try:
            self._redesenhar_cena(figuras)
        finally:
            self._cores_fixas = externas

    def _itens_fixos(self) -> tuple:
        """Itens da vista que passam de uma cena para a outra (brilho e grips). M1a (12/12/2026): o cursor, as
        prévias, o elástico, a leitura e a caixa de seleção ficam na camada transitória (`itens_da_camada`), fora
        das cenas da planta."""
        return (self.brilho, self.grip, self.grip_dim)

    def _ids_existentes(self, dentre=None) -> set:
        """O que a seleção pode guardar depois do desenho: elementos do ativo, cortes, desenhos, volumetria, eixos e
        cargas (23/11/2026: as cargas se escolhem como os elementos). IU.F124: com `dentre` (a seleção), só os ids
        dela que existem (pelos ids de cada tipo do ativo; o conjunto de todos custava ~1,5 ms no LAZER da OBRA-7)."""
        figuras = self.figuras
        tipos = [t for t in pl.tipos_ativos(figuras) if self.visivel_no_modelo(t)]     # IU.F104: uma vez por tipo
        if dentre is not None:
            conjuntos = [pl.elementos_ativos(figuras, t) for t in tipos]
            ativos = {i for i in dentre if any(i in c for c in conjuntos)}
            if len(ativos) == len(dentre):
                return ativos
        else:
            ativos = set().union(*(pl.elementos_ativos(figuras, t) for t in tipos))
        return (ativos
                | self.ids_dos_cortes()
                | {d.id for d in self._desenhos_do_pavimento()}
                | {o.id for o in self._volumetria_do_pavimento()}
                | {x.id for x in self._eixos_visiveis()}
                | self.ids_das_cargas())

    def _redesenhar_cena(self, figuras: list | None) -> None:
        esgotar(self._passos_do_redesenho(figuras))

    def _passos_do_redesenho(self, figuras: list | None, com_fixos: bool = True):
        """O redesenho da cena em passos (item 7 do 3º ranking, `estructo_ui.planta.passos`): `_redesenhar_cena` esgota
        de uma vez; o pré-aquecimento das cenas anda aos poucos, entre um evento e outro da tela, com `com_fixos`
        False: o brilho e os grips ficam na cena à vista (a cena montada fora da tela os largaria no fim, e entre um
        passo e outro a tela ficaria sem eles)."""
        fixos = self._itens_fixos() if com_fixos else ()
        if com_fixos:                                   # IU.F87: a planta inteira refeita tira os pontilhados
            self._tirar_fantasmas()
            self._planta_desatualizada = False
            self._etapa2_pendente = False               # IU.F105
        for item in fixos:
            if item.scene() is not None:
                self.cena.removeItem(item)
        if figuras is None:
            figuras = (self._figuras_do_pavimento() if self.edificio is not None and self.pavimento_ativo else [])
            yield
        # MS.2 (11/12/2026, modelador sem travar): com o mesmo contexto de desenho, as figuras iguais às já desenhadas
        # ficam na cena com os itens delas; só as que mudaram (e o que vem depois das figuras) são refeitas
        contexto = self._contexto_das_partes()
        partes = getattr(self, "_partes", None)
        if partes is not None and (contexto is None or partes["contexto"] != contexto and not self._so_mudaram_os_layers(partes["contexto"], contexto)):
            partes = None
        cena = self.cena
        gravar = isinstance(cena, CenaPlanta)
        selecao_antes = self.selecao
        if partes is None:
            if self._layers_em_uso() is not None:       # IU.LM1: o edifício pode ter mudado por fora dos comandos
                self._layers_em_uso().esquecer()
            if gravar:
                cena.gravados = None
            self._partes = None
            cena.clear()
        else:
            self._tirar_o_que_nao_fica(partes)
        self.itens = {}
        self.rotulos = {}
        self.rotulos_dim = {}
        self.partes_rotulo = {}
        self.marcas_nivel_itens = {}
        self._arrasto_rotulo = None
        self._arrasto_corte = None
        self.grips_corte = []
        self._arrasto_vertice = None
        self._grip_pendente = None                      # o modelo pode ter mudado: o grip do clique-clique é largado
        self.grips_vertice = []
        self.itens_marcadores = []
        self.figuras = figuras
        existentes = self._ids_existentes(self.selecao) if self.selecao else ()     # IU.F104, IU.F124
        self.selecao = frozenset(i for i in self.selecao
                                 if (i in existentes or not self.figuras) and self._layer_deixa_escolher(i))
        self._referencias_valor = None                  # MS.2: as referências de snap saem na primeira consulta
        self._encontros_guardados = None             # J.2c: recalculados só depois de redesenhar
        fonte = self._fonte_base()
        yield
        # 10/11/2026: as arestas dos vizinhos escondidas pelo pavimento ativo saem da geometria (não só da ordem de
        # desenho), para não reaparecerem com o zoom longe
        # IU.F121 (15/12/2026): com a guarda da vista, só os vizinhos perto do que mudou passam pelo Clipper de novo
        # IU.F126 (16/12/2026): as contas que só leem as figuras já feitas na volta anterior da 2ª etapa
        previas = self._contas_previas_de(self.figuras)
        self.linhas_vizinhos = self._linhas_dos_vizinhos(self.figuras, previas)
        yield
        # pedido de 11/11/2026 10h01: a laje desenha só as arestas que não estão sobre viga ou pilar (a face é deles)
        self._arestas_laje = self._arestas_das_lajes(self.figuras, previas)
        yield
        # 21/11/2026: no modo de plotagem o pilar que nasce sobre a sapata ou o bloco fica sem os traços a 45°
        self._pilares_na_fundacao = pl.pilares_sobre_fundacao(self.figuras) if self.modo_plotagem else set()
        if self.modo_plotagem:       # 09/12/2026 (OBRA-3 folha 012): títulos de pilares próximos afastados
            self.figuras = pl.afastar_titulos_de_pilares(self.figuras, self.escala_vista)
            # 10/12/2026 (OBRA-3 folha 023): título de laje fora de cima dos pilares e dos títulos deles
            self.figuras = pl.afastar_titulos_de_lajes(self.figuras, self.escala_vista)
        self._lajes_com_carga = self._lajes_carregadas()           # D-461: laje com carga fica verde
        self._secoes_postas = []        # seções de vigas levadas para o outro lado (`_secao_da_viga_do_outro_lado`)
        self._patamares_marca_acima = set()     # patamares de rampa com a marca de nível em cima do título
        self._lajes_circulo_ao_lado = set()     # lajes pequenas com o círculo do desnível ao lado do nome
        refeitos = yield from self._desenhar_as_figuras_em_passos(fonte, partes, contexto if gravar else None)
        if gravar:
            cena.gravados = resto = []
        desenhos = yield from self._depois_das_figuras_em_passos(
            fonte, partes.get("desenhos") if partes is not None else None,
            vazios_antigos=partes.get("vazios") if partes is not None and gravar else None,
            paineis_antigos=partes.get("paineis") if partes is not None and gravar else None,
            eixos_antigos=partes.get("eixos") if partes is not None and gravar else None)
        if gravar:
            cena.gravados = None
        caixa = self._caixa_total()
        self.cena.setSceneRect(QRectF(caixa[0] - MARGEM_CENA, caixa[1] - MARGEM_CENA,
                                      caixa[2] - caixa[0] + 2 * MARGEM_CENA, caixa[3] - caixa[1] + 2 * MARGEM_CENA))
        for item in fixos:
            self.cena.addItem(item)
        self.apagar_brilho()
        self._desenhar_previa_ia()
        if gravar and self._partes is not None:
            self._partes["resto"] = resto
            self._partes["desenhos"] = desenhos
            self._partes["vazios"] = getattr(self, "_vazios_da_cena", None)
            self._partes["paineis"] = getattr(self, "_paineis_da_cena", None)
            self._partes["eixos"] = getattr(self, "_eixos_da_cena", None)
            self._partes["avulsos"] = cena.gravados = []    # o que entra na cena até o próximo redesenho
        yield
        if refeitos is None:
            yield from self._estilo_selecao_em_passos()
        else:
            self._estilo_das_partes(refeitos, selecao_antes)
        self._mostrar_grip()
        self._atualizar_marcador()

    # --- IU.F126 (16/12/2026): contas puras do redesenho numa volta própria da 2ª etapa ----------------------------------
    # O mover da V423 no LAZER da OBRA-7 parava a tela ~40 ms no redesenho da 2ª etapa e logo depois ~30–40 ms na
    # pintura. As contas que só leem as figuras (linhas dos vizinhos, arestas livres das lajes, caixa da planta, índices
    # das figuras do ativo) passam para a volta entre as figuras e o desenho (`_etapa2_preparar`); o redesenho usa o que
    # foi feito se as figuras são as mesmas (o objeto) e a visibilidade que entra em cada conta é a mesma. Mesmas contas,
    # mesmos argumentos: a planta é a mesma.
    _contas_previas = None

    def _tipos_dos_vizinhos(self) -> set:
        return {t for t in ("Pilar", "Viga", "Laje", "Abertura", "Bordo", "Escada", "Muro", "Parede")
                if self.visivel_no_modelo(t)}

    def _apoios_visiveis(self) -> tuple:
        return tuple(t for t in ("Viga", "Pilar") if self.visivel_no_modelo(t))

    def _linhas_dos_vizinhos(self, figuras: list, previas: dict | None = None) -> dict:
        # 10/11/2026: as arestas dos vizinhos escondidas pelo pavimento ativo saem da geometria (não só da ordem de
        # desenho), para não reaparecerem com o zoom longe. IU.F121 (15/12/2026): com a guarda da vista, só os vizinhos
        # perto do que mudou passam pelo Clipper de novo
        tipos = self._tipos_dos_vizinhos()
        achado = previas.get("vizinhos") if previas else None
        if achado is not None and achado[0] == (tipos, self._chave_dos_layers()):
            return achado[1]
        figuras = self._figuras_visiveis(figuras) if self._layers_em_uso() is not None else figuras
        guarda = getattr(self, "_guarda_vizinhos", None)
        if guarda is None:
            guarda = self._guarda_vizinhos = {}
        return pl.linhas_visiveis_dos_vizinhos(figuras, tipos, guarda=guarda)

    def _arestas_das_lajes(self, figuras: list, previas: dict | None = None) -> dict:
        visiveis = self._apoios_visiveis()
        achado = previas.get("arestas") if previas else None
        if achado is not None and achado[0] == (visiveis, self._chave_dos_layers()):
            return achado[1]
        figuras = self._figuras_visiveis(figuras) if self._layers_em_uso() is not None else figuras
        apoios = [f for f in pl.figuras_ativas(figuras, ("Viga", "Pilar")) if f.tipo in visiveis]
        return pl.arestas_livres_das_lajes(list(pl.figuras_ativas(figuras, ("Laje",))), apoios) if apoios else {}

    def _preparar_contas(self, figuras: list) -> None:
        """As contas que só leem as figuras, para o redesenho com elas (`_contas_previas_de`)."""
        pl.figuras_ativas(figuras, ("Laje",))           # o índice das figuras do ativo por tipo (`figuras_ativas`)
        contas = {"vizinhos": ((self._tipos_dos_vizinhos(), self._chave_dos_layers()), self._linhas_dos_vizinhos(figuras)),
                  "arestas": ((self._apoios_visiveis(), self._chave_dos_layers()), self._arestas_das_lajes(figuras)),
                  "caixa": pl.caixa(figuras)}
        self._indice_das_figuras_do_estilo(figuras)
        self._contas_previas = (figuras, len(figuras), contas)

    def _contas_previas_de(self, figuras: list) -> dict | None:
        """As contas de `_preparar_contas` se foram feitas com estas figuras (o mesmo objeto, sem mudança); valem uma vez."""
        previas, self._contas_previas = self._contas_previas, None
        if previas is None or previas[0] is not figuras or previas[1] != len(figuras):
            return None
        self._caixa_previa = (figuras, previas[2]["caixa"])
        return previas[2]

    def _caixa_das_figuras(self):
        """`pl.caixa(self.figuras)`, a da volta das contas se as figuras são as mesmas."""
        previa = getattr(self, "_caixa_previa", None)
        self._caixa_previa = None
        if previa is not None and previa[0] is self.figuras and self._layers_em_uso() is None:
            return previa[1]
        lm = self._layers_em_uso()
        if lm is not None and lm.estado.congelados:           # IU.LM1: o layer congelado não conta no enquadrar
            congelados = lm.estado.congelados
            return pl.caixa([f for f in self.figuras if lm.layer(f.elemento_id, f.tipo) not in congelados])
        return pl.caixa(self.figuras)

    def _desenhar_depois_das_figuras(self, fonte: QFont, desenhos_antigos: list | None = None) -> list | None:
        """O que vem depois das figuras: vazios, capitéis, cortes, desenhos, furos de viga, cargas, volumetria, eixos,
        linhas temporárias e marcadores da consistência. Tudo refeito, menos as cotas iguais às de `desenhos_antigos`
        (MS.2, `_desenhar_desenhos`); devolve as partes dos desenhos (None sem gravação)."""
        return esgotar(self._depois_das_figuras_em_passos(fonte, desenhos_antigos))

    def _depois_das_figuras_em_passos(self, fonte: QFont, desenhos_antigos: list | None = None,
                                      vazios_antigos: tuple | None = None, eixos_antigos: tuple | None = None,
                                      paineis_antigos: tuple | None = None):
        if self.modo_plotagem and getattr(self, "arranjar_fundacao", False):
            self.arranjar_fundacao_na_folha()         # D-1549: a folha com o arranjo do Ctrl+P
        self._desenhar_vazios(vazios_antigos)
        yield
        self._desenhar_capiteis(fonte)
        paineis_novos = self._desenhar_paineis(fonte, paineis_antigos)
        yield
        # IU.F141: os desenhos e os eixos que o redesenho por partes (MS.2) mantém ainda estão na cena aqui; no desenho
        # inteiro eles só entram depois dos cortes: a caixa dos cortes completos fica sem eles nos dois casos
        mantidos = [i for seg in desenhos_antigos or () if len(seg) > 3 for i in seg[3] or ()]
        if eixos_antigos is not None:
            mantidos += list(eixos_antigos[2])
        self._desenhar_cortes(fonte, fora_da_caixa=mantidos)
        yield
        antes = list(self.cena.gravados) if getattr(self.cena, "gravados", None) is not None else ()
        partes = yield from self._desenhar_desenhos_em_passos(desenhos_antigos, antes)
        self._desenhar_hospedados()
        yield
        # a marca (invisível, fora da caixa do desenho) separa os desenhos do que vem depois, para o caminho curto
        # `_redesenhar_so_desenhos` repor os desenhos no mesmo lugar da pilha
        self._chaves_desenhos = frozenset(self.itens_desenho)
        self._marca_desenhos = QGraphicsRectItem()
        self._marca_desenhos.setVisible(False)
        self._marca_desenhos.setData(1, "marca")
        self.cena.addItem(self._marca_desenhos)
        # IU.F98: o que entrou neste redesenho antes das cargas (as que ficam na cena vêm depois disso na pilha)
        gravados = getattr(self.cena, "gravados", None)
        mantidos = getattr(self, "_desenhos_mantidos", set())
        self._desenhar_cargas([*(gravados or ()), *paineis_novos, *(i for seg in partes or () if len(seg) > 3 and seg[2] not in mantidos
                                                  for i in seg[3])])
        yield
        self._desenhar_volumetria()
        yield
        if self.visivel_no_modelo("Eixo") and self._layer_ligado("eixos"):
            self._desenhar_eixos(eixos_antigos)
        else:
            self._eixos_da_cena = None
            if eixos_antigos is not None:
                self._tirar_itens(eixos_antigos[2])
        yield
        self._desenhar_linhas_temporarias()
        yield
        self._desenhar_marcadores()
        yield
        self._aplicar_isolamento()
        self._esmaecer_bloqueados()
        return partes

    # --- MS.2: redesenho por partes --------------------------------------------------------------------
    # o que cada figura grava nos dicionários da vista ao ser desenhada (para repor quando a figura fica)
    _DICIONARIOS_DA_FIGURA = ("itens", "rotulos", "rotulos_dim", "partes_rotulo", "marcas_nivel_itens")
    # itens da figura com a caneta da parte feita no desenho (o traço depende do zoom): refeitos quando o zoom muda
    _CANETAS_DO_ZOOM = {"eixo": ("Viga", "eixo"), "nos_viga": ("Viga", "no")}

    def _contexto_das_partes(self) -> tuple | None:
        """Tudo, fora a própria figura, que decide os itens de uma figura desenhada. None: o redesenho por partes não
        vale (plotagem, isolamento, elementos ocultos), a planta é refeita inteira como antes."""
        if self.modo_plotagem or self.ids_ocultos or self.ids_isolados is not None or self.edificio is None:
            return None
        from estructo import unidades as un
        modelo = self.modelo_vista
        cores = self.cores
        self.esquema()
        return (id(self.cena), id(self.edificio), self.pavimento_ativo, self.vizinhos, self.estado_plotagem,
                self.escala_vista, self.hachuras_ligadas, self.fundo_pintado().name(QColor.NameFormat.HexArgb),
                tuple(sorted((k, repr(c)) for k, c in cores.items())), self._cache_esquema[0],
                # IU.F90 (14/12/2026): os parâmetros de visualização saem do contexto; cada figura guarda as partes
                # que leu (`_partes_lidas`) e fica se elas saem iguais (OBRA-7: OK dos parâmetros refazia ~1.900)
                self.estilo_plotagem_escolhido,
                None if modelo is None else repr(modelo),
                getattr(self, "locacao_conjunta", False), getattr(self, "forma_sem_locacao", False),
                un.unidade_de_apresentacao("comprimento"), un.casas_de_apresentacao("comprimento", 2),
                self._fonte_base().toString(), self._chave_dos_layers())

    def _so_mudaram_os_layers(self, antes: tuple, agora: tuple) -> bool:
        """MT.2e: os layers só escolhem as figuras que aparecem e as que ficam mais claras; as que continuam à vista ficam na cena."""
        if antes[:-1] != agora[:-1]:
            return False
        self._voltar_dos_bloqueados()
        return True

    def _valor_da_figura(self, f: pl.Figura, apoios_iguais: bool):
        """O que decide os itens da figura além do contexto; None: refeita sempre (a cortina lê o último cálculo)."""
        if f.tipo == "Cortina":
            return None
        if f.camada != "ativo":
            return (f, self.linhas_vizinhos.get((f.elemento_id, f.camada)))
        if f.tipo == "Laje":
            # IU.F93 (14/12/2026): a hachura do desnível e a da rampa tiram as faces das vigas e dos pilares perto delas
            # (`_faces_dos_apoios` pela caixa): a laje fica se esses apoios saem iguais. Antes tiravam as de todos, e
            # qualquer apoio mexido refazia todas as lajes com hachura (OBRA-7 LAZER: 9 lajes a cada pilar movido)
            perto = ()
            if f.hachura_clara and self.hachuras_ligadas:
                perto += (tuple(a.contornos for a in self._apoios_perto(_aneis(f).boundingRect())),)
            if f.rampa and self.hachuras_ligadas:
                perto += (tuple(a.contornos for a in self._apoios_perto(_caminho_da_rampa(f).boundingRect())),)
            return (f, self._arestas_laje.get(f.elemento_id), f.elemento_id in self._lajes_com_carga, perto)
        return (f, None)

    def _tirar_o_que_nao_fica(self, partes: dict) -> None:
        """Tira da cena os itens de depois das figuras e os que entraram fora do redesenho (grips, avisos); os das
        figuras ficam até `_desenhar_as_figuras` decidir."""
        for grupo in (partes.get("resto") or (), partes.get("avulsos") or ()):
            for item in grupo:
                if item.scene() is self.cena:
                    self.cena.removeItem(item)
        partes["resto"] = partes["avulsos"] = None

    def _desenhar_as_figuras(self, fonte: QFont, partes: dict | None, contexto) -> set | None:
        """Desenha as figuras; com `partes` (o desenho anterior no mesmo contexto) só as que mudaram, cada uma no lugar
        dela na pilha (antes do primeiro item da próxima figura que ficou). Devolve os ids refeitos, ou None se tudo
        foi desenhado (o estilo da seleção passa por tudo)."""
        return esgotar(self._desenhar_as_figuras_em_passos(fonte, partes, contexto))

    def _desenhar_as_figuras_em_passos(self, fonte: QFont, partes: dict | None, contexto):
        cena = self.cena
        self._primeira_cota_mantida = self._primeiro_painel_mantido = None
        gravar = contexto is not None
        visiveis = self._figuras_visiveis(self.figuras)
        if not gravar:
            for f in visiveis:
                self._desenhar_figura(f, fonte)
                yield
            return None
        apoios = tuple(f.contornos for f in pl.figuras_ativas(self.figuras, ("Viga", "Pilar")) if f.contornos)
        apoios_iguais = partes is not None and partes["apoios"] == apoios
        atuais: dict = {}                    # IU.F90: parte → Propriedades agora (uma conta por parte no redesenho)

        conferidas: dict = {}                # IU.F101: id das partes lidas → iguais (as figuras iguais dividem o dicionário)

        def partes_iguais(lidas) -> bool:
            achado = conferidas.get(id(lidas))
            if achado is not None:
                return achado
            iguais = True
            for chave_parte, antes in lidas.items():
                agora = atuais.get(chave_parte)
                if agora is None:
                    agora = atuais[chave_parte] = self.parte(*chave_parte)
                if agora != antes:
                    iguais = False
                    break
            conferidas[id(lidas)] = iguais
            return iguais
        segs = partes["figuras"] if partes is not None else ()
        # IU.F123 (15/12/2026): o plano em blocos (só as figuras que mudaram passam pelo laço); None: o caminho de sempre
        plano = self._plano_em_blocos(visiveis, partes, apoios_iguais, partes_iguais) if partes is not None else None
        if plano is None:
            plano = [("u", *p) for p in self._plano_figura_a_figura(visiveis, partes, apoios_iguais, partes_iguais)]
        # o primeiro item da próxima figura que fica, para cada figura refeita (as refeitas entram antes dele)
        proximo: dict = {}
        alvo = None
        for o in range(len(plano) - 1, -1, -1):
            op = plano[o]
            if op[0] == "u":
                velho = op[4]
                if velho is None:
                    proximo[o] = alvo
                elif velho[2]:
                    alvo = velho[2][0]
            else:
                for s in islice(segs, op[1], op[2]):
                    if s[2]:
                        alvo = s[2][0]
                        break
        # IU.F90 (14/12/2026): a figura refeita sem figura mantida depois dela vai para antes da primeira cota mantida
        # do redesenho anterior (as cotas iguais ficam na cena, `_desenhar_desenhos`); no fim da cena ela ficava por
        # cima das cotas, e a planta desenhada inteira as põe depois de todas as figuras
        fim = None
        for seg in (partes.get("desenhos") or ()) if partes is not None else ():
            if len(seg) > 3 and seg[3] and seg[3][0].scene() is cena:
                fim = seg[3][0]
                break
        if fim is None:             # IU.F91b: sem cota mantida, o primeiro eixo mantido (também vem depois das figuras)
            eixos = partes.get("eixos") if partes is not None else None
            if eixos and eixos[2] and eixos[2][0].scene() is cena:
                fim = eixos[2][0]
        self._primeira_cota_mantida = fim
        # MT.2i: os painéis do redesenho anterior vêm antes das cotas (`_desenhar_paineis`). As cargas levam os textos deles para
        # outro ponto da pilha, longe das linhas: o primeiro item é posto de novo antes do primeiro texto, e as figuras vão antes dele
        paineis = partes.get("paineis") if partes is not None else None
        primeiros = self._primeiros_dos_paineis([itens for _valor, itens in paineis[1]] if paineis else ())
        for item in primeiros.values():
            if self._primeiro_painel_mantido is None:
                fim = self._primeiro_painel_mantido = item
            else:
                fim.stackBefore(item)
        # IU.F91: os X dos vazios do redesenho anterior ficam entre as figuras e as cotas (`_desenhar_vazios`)
        vazios = partes.get("vazios") if partes is not None else None
        if vazios and vazios[1] and vazios[1][0].scene() is cena:
            fim = vazios[1][0]
        zoom = getattr(self, "_escala", None)
        zoom_mudou = partes is not None and partes.get("zoom") != zoom
        dicionarios = [getattr(self, nome) for nome in self._DICIONARIOS_DA_FIGURA]
        segmentos = []
        refeitos: set = set()
        lidas_anteriores = None
        circulo_ao_lado = self._lajes_circulo_ao_lado
        # IU.F123: as marcas de cada segmento para o próximo redesenho (blocos copiados por fatias)
        marcas_antes = partes.get("marcas") if partes is not None else None
        objetos, lentos, chaves, contagens = [], [], [], []
        total = 0
        for o, op in enumerate(plano):
            if op[0] == "b":
                a, b = op[1], op[2]
                bloco = segs[a:b]
                for seg in bloco:
                    for j, entradas in seg[3]:
                        dicionarios[j].update(entradas)
                    if seg[4]:
                        circulo_ao_lado.add(seg[1][0].elemento_id)
                if zoom_mudou:
                    for seg in bloco:
                        self._canetas_do_zoom(seg[2])
                segmentos += bloco
                objetos += marcas_antes[0][a:b]
                lentos += marcas_antes[1][a:b]
                chaves += marcas_antes[2][a:b]
                contagens += marcas_antes[3][a:b]
                prefixo = marcas_antes[4]
                total += prefixo[b] - prefixo[a]
                continue
            _u, f, chave, valor, velho = op
            if velho is not None:
                # M3 (13/12/2026): a maioria das figuras (cubetas) só grava em `itens`. IU.F101 (15/12/2026): o segmento
                # guarda só os dicionários com entrada, (índice, entradas): ~3.300 cubetas no OBRA-7 LAZER
                for j, entradas in velho[3]:
                    dicionarios[j].update(entradas)
                if velho[4]:
                    circulo_ao_lado.add(f.elemento_id)
                if zoom_mudou:
                    self._canetas_do_zoom(velho[2])
                segmentos.append(velho)
                total += self._marcar_segmento(velho, objetos, lentos, chaves, contagens)
                continue
            antes = [len(d) for d in dicionarios]
            cena.gravados = itens = []
            self._partes_lidas = lidas = {}
            try:
                self._desenhar_figura(f, fonte)
            finally:
                self._partes_lidas = None
            cena.gravados = None
            entradas = []
            for j, (d, n) in enumerate(zip(dicionarios, antes)):
                # item 7 do 3º ranking (13/12/2026): só as entradas novas, do fim do dicionário (a ordem é a de
                # inserção); `list(d.items())[n:]` copiava o dicionário inteiro a cada figura (OBRA-7 GARAGEM, ~13 mil
                # cubetas: 0,9 s de 1,3 s do redesenho)
                novas = len(d) - n
                if novas > 0:
                    entradas.append((j, dict(reversed(list(islice(reversed(d.items()), novas))))))
            entradas = tuple(entradas)
            if alvo := proximo[o] or fim:
                for item in itens:
                    item.stackBefore(alvo)
            refeitos.add(f.elemento_id)
            # IU.F101: as partes lidas iguais às da figura anterior (as cubetas de uma laje) ficam no mesmo dicionário
            # (só lido depois daqui), e `partes_iguais` confere uma vez por dicionário
            if lidas == lidas_anteriores:
                lidas = lidas_anteriores
            lidas_anteriores = lidas
            seg = (chave, valor, itens, entradas, f.elemento_id in circulo_ao_lado, lidas)
            segmentos.append(seg)
            total += self._marcar_segmento(seg, objetos, lentos, chaves, contagens)
            yield
        # uma figura que regrava a entrada de outra (mesmo id) não se repõe sozinha: o próximo redesenho é inteiro.
        # IU.F123: as entradas de cada dicionário somadas no laço (`_marcar_segmento`, um campo de bits por dicionário),
        # em vez de passar de novo por todos os segmentos
        mascara = (1 << _BITS_CONTAGEM) - 1
        coerente = all(len(d) == (total >> (_BITS_CONTAGEM * j)) & mascara for j, d in enumerate(dicionarios))
        marcas = (objetos, lentos, chaves, contagens, list(accumulate(contagens, initial=0)))
        self._partes = ({"contexto": contexto, "figuras": segmentos, "apoios": apoios, "zoom": zoom,
                         "sujos": set(), "resto": None, "avulsos": None, "marcas": marcas} if coerente else None)
        return refeitos if partes is not None else None

    @staticmethod
    def _marcar_segmento(seg, objetos: list, lentos: list, chaves: list, contagens: list) -> int:
        """IU.F123: as marcas do segmento para o plano em blocos do próximo redesenho: a figura do valor (None sem
        valor), se ele passa pelo laço figura a figura (laje, cortina, vizinho, valor que não depende só da figura), a
        chave e as entradas gravadas em cada dicionário (um inteiro, `_BITS_CONTAGEM` bits por dicionário)."""
        valor = seg[1]
        f = valor[0] if valor is not None else None
        objetos.append(f)
        lentos.append(f is None or valor[1] is not None or f.camada != "ativo" or f.tipo == "Laje" or f.tipo == "Cortina")
        chaves.append(seg[0])
        n = 0
        for j, entradas in seg[3]:
            n += len(entradas) << (_BITS_CONTAGEM * j)
        contagens.append(n)
        return n

    def _plano_figura_a_figura(self, visiveis, partes, apoios_iguais, partes_iguais) -> list:
        """O plano do redesenho por partes, figura a figura: (figura, chave, valor, segmento que fica ou None)."""
        antigos: dict = {}
        if partes is not None:
            for k, seg in enumerate(partes["figuras"]):
                antigos.setdefault(seg[0], []).append((k, seg))
        plano = []
        ultimo = -1
        # IU.F122 (15/12/2026): a figura que é o MESMO objeto da figura do mesmo lugar no desenho anterior (quase todas:
        # ~3.500 no LAZER da OBRA-7 para 1 mexida) e cujo valor só depende dela (do ativo, fora laje e cortina) ou das
        # linhas do vizinho tem o mesmo valor de antes sem a conta de `_valor_da_figura`, e a mesma chave (a do segmento)
        # sem montar a tupla; o segmento sai da fila só se for o primeiro dela, como no caminho de sempre
        segs = partes["figuras"] if partes is not None else ()
        nsegs = len(segs)
        sujos = partes["sujos"] if partes is not None else ()
        linhas_vizinhos = self.linhas_vizinhos
        for i, f in enumerate(visiveis):
            seg = segs[i] if i < nsegs else None
            v = seg[1] if seg is not None else None
            if v is not None and v[0] is f and f.tipo != "Laje" and f.tipo != "Cortina":
                chave = seg[0]
                fila = antigos.get(chave)
                if fila and fila[0][1] is seg and (
                        v[1] is None if f.camada == "ativo"
                        else v[1] == linhas_vizinhos.get((f.elemento_id, f.camada))):
                    fila.pop(0)
                    fica = i > ultimo and f.elemento_id not in sujos and partes_iguais(seg[5])
                    if fica:
                        ultimo = i
                    else:
                        self._tirar_itens(seg[2])
                    plano.append((f, chave, v, seg if fica else None))
                    continue
            chave = (f.elemento_id, f.camada, f.tipo)
            valor = self._valor_da_figura(f, apoios_iguais)
            fila = antigos.get(chave)
            k, velho = fila.pop(0) if fila else (-1, None)
            fica = (velho is not None and valor is not None and k > ultimo and velho[1] == valor
                    and f.elemento_id not in partes["sujos"] and partes_iguais(velho[5]))
            if fica:
                ultimo = k
            elif velho is not None:
                self._tirar_itens(velho[2])
            plano.append((f, chave, valor, velho if fica else None))
        for fila in antigos.values():
            for _k, velho in fila:
                self._tirar_itens(velho[2])
        return plano

    def _plano_em_blocos(self, visiveis, partes: dict, apoios_iguais: bool, partes_iguais) -> list | None:
        """IU.F123 (15/12/2026, comandos ≤ 50 ms): o mesmo plano de `_plano_figura_a_figura`, com as figuras que ficam
        em blocos. No grip de viga do LAZER da OBRA-7 ~3.500 figuras são o MESMO objeto da do mesmo lugar no desenho
        anterior e só dependem dela; o laço figura a figura (fila por chave, conferência, o primeiro item da próxima)
        custava ~7 ms por comando. Aqui a comparação dos objetos é feita em C (`map(is_not, ...)`), e só passam pelo
        laço as figuras «lentas»: as que mudaram, as que o laço sempre confere (laje, cortina, vizinho, valor que não
        depende só da figura, marcadas no desenho anterior), as dos elementos sujos (o grip marca a viga mexida) e as
        que uma lenta tira da fila. Entre duas lentas, as figuras ficam todas (`("b", início, fim)`, os segmentos
        `início:fim` do desenho anterior), menos as até a última que ficou (`ultimo`), como no laço.

        Figura a mais ou a menos (lançar, apagar): depois do primeiro lugar diferente, cada figura é comparada com a do
        desenho anterior deslocada pela diferença (`d`); no laço ela não passava no teste pelo lugar e achava o mesmo
        segmento pela chave, com o mesmo valor (a figura do ativo fora laje e cortina: `(f, None)`).

        Devolve None (o laço de sempre) com chaves repetidas no desenho anterior ou partes lidas que mudaram: nesses
        casos a fila e a conferência de cada figura mudam o resultado."""
        marcas = partes.get("marcas")
        if marcas is None:
            return None
        sujos = partes["sujos"]
        segs = partes["figuras"]
        nsegs = len(segs)
        objetos, lentos, chaves = marcas[0], marcas[1], marcas[2]
        primeiro = dict(zip(chaves, range(nsegs)))
        if len(primeiro) != nsegs:               # chave repetida: a fila dela tem mais de um segmento
            return None
        lidas = list(map(_SEXTO, segs))
        if not all(map(partes_iguais, dict(zip(map(id, lidas), lidas)).values())):
            return None
        n = len(visiveis)
        d = nsegs - n                            # figuras a menos (positivo) ou a mais (negativo)
        m = min(n, nsegs)
        # o lugar de cada figura no desenho anterior: o mesmo até `corte`, depois deslocado por `d`
        corte = next(compress(range(m), map(is_not, visiveis, objetos)), m)
        lentas = set(compress(range(min(corte, m)), lentos))
        if corte < n:
            de = max(corte, corte - d)            # o lugar deslocado começa depois do corte (`segs[i + d]`)
            lentas.update(range(corte, de))
            lentas.update(compress(range(de, n), map(or_, map(is_not, islice(visiveis, de, n),
                                                              islice(objetos, de + d, None)),
                                                      islice(lentos, de + d, None))))
        else:
            de = n

        def lugar(i):                            # o segmento da figura i que fica (None: não há)
            if i < corte:
                return i
            return i + d if i >= de else None

        def dono(p):                             # a figura cujo segmento é p (None: nenhuma)
            if p < corte:
                return p
            i = p - d
            return i if de <= i < n else None
        if sujos:
            lentas.update(i for i in (dono(p) for p, chave in enumerate(chaves) if chave[0] in sujos) if i is not None)
        # a lenta tira da fila o segmento da chave dela: se ele é de uma figura que fica mais adiante, ela também passa
        # pelo laço (a fila dela já está vazia quando chega a vez dela, como no laço de sempre)
        tiradas = []
        for i in lentas:
            f = visiveis[i]
            p = primeiro.get((f.elemento_id, f.camada, f.tipo))
            j = dono(p) if p is not None else None
            if j is not None and j > i and j not in lentas:
                tiradas.append(j)
        lentas.update(tiradas)
        tirados: set = set()                     # segmentos tirados da fila pelas lentas

        def da_fila(chave, i):
            p = primeiro.get(chave)
            if p is None or p in tirados:
                return None
            j = dono(p)
            if j is not None and j < i and j not in lentas:     # já saiu com a figura dele, que fica
                return None
            return p
        linhas_vizinhos = self.linhas_vizinhos
        plano: list = []
        ultimo = -1
        a = 0
        limites = sorted(lentas)
        if 0 < corte < n and corte not in lentas:
            limites = sorted({*limites, corte})
        limites.append(n)
        for i in limites:
            if i > a:                            # as figuras de a até i - 1 ficam, menos as até `ultimo`
                desloc = 0 if a < corte else d
                ini = max(a, ultimo + 1 - desloc)
                for k in range(a, min(ini, i)):
                    seg = segs[k + desloc]
                    self._tirar_itens(seg[2])
                    plano.append(("u", visiveis[k], seg[0], seg[1], None))
                if ini < i:
                    plano.append(("b", ini + desloc, i + desloc))
                    ultimo = i - 1 + desloc
            if i >= n:
                break
            a = i + 1
            if i in lentas:
                ref = [ultimo]
                self._passo_lento(i, visiveis[i], segs, nsegs, sujos, linhas_vizinhos, da_fila, tirados, plano,
                                  partes_iguais, apoios_iguais, ref)
                ultimo = ref[0]
        # os segmentos que ninguém tirou da fila (figuras que saíram) saem da cena
        restos = {lugar(i) for i in lentas} | set(range(corte, corte + d) if d > 0 else ())
        for p in sorted(restos - {None}):
            if p < nsegs and p not in tirados and (dono(p) is None or dono(p) in lentas):
                self._tirar_itens(segs[p][2])
        return plano

    def _passo_lento(self, i, f, segs, nsegs, sujos, linhas_vizinhos, da_fila, tirados, plano, partes_iguais,
                     apoios_iguais, ultimo_ref) -> None:
        """IU.F123: a figura lenta do plano em blocos, pelo mesmo passo do laço figura a figura."""
        ultimo = ultimo_ref[0]
        seg = segs[i] if i < nsegs else None
        v = seg[1] if seg is not None else None
        if v is not None and v[0] is f and f.tipo != "Laje" and f.tipo != "Cortina":
            chave = seg[0]
            if da_fila(chave, i) == i and (
                    v[1] is None if f.camada == "ativo"
                    else v[1] == linhas_vizinhos.get((f.elemento_id, f.camada))):
                tirados.add(i)
                fica = i > ultimo and f.elemento_id not in sujos and partes_iguais(seg[5])
                if fica:
                    ultimo_ref[0] = i
                else:
                    self._tirar_itens(seg[2])
                plano.append(("u", f, chave, v, seg if fica else None))
                return
        chave = (f.elemento_id, f.camada, f.tipo)
        valor = self._valor_da_figura(f, apoios_iguais)
        k = da_fila(chave, i)
        velho = None
        if k is not None:
            tirados.add(k)
            velho = segs[k]
        fica = (velho is not None and valor is not None and k > ultimo and velho[1] == valor
                and f.elemento_id not in sujos and partes_iguais(velho[5]))
        if fica:
            ultimo_ref[0] = k
        elif velho is not None:
            self._tirar_itens(velho[2])
        plano.append(("u", f, chave, valor, velho if fica else None))

    def _tirar_itens(self, itens) -> None:
        for item in itens:
            if item.scene() is self.cena:
                self.cena.removeItem(item)

    def _canetas_do_zoom(self, itens) -> None:
        for item in itens:
            parte = self._CANETAS_DO_ZOOM.get(item.data(1))
            if parte is not None:
                item.setPen(self.caneta_parte(*parte))

    def marcar_sujo(self, ident: str) -> None:
        """Os itens do elemento mudaram na tela fora do redesenho (arrasto do título): ele é refeito no próximo."""
        partes = getattr(self, "_partes", None)
        if partes is not None:
            partes["sujos"].add(ident)

    def _estilo_das_partes(self, refeitos: set, selecao_antes: frozenset) -> None:
        """Estilo da seleção depois do redesenho por partes: só os itens refeitos e os que entraram ou saíram da
        seleção, se as cores, o estado e o zoom são os da última pintura inteira; senão, tudo."""
        assinatura = self._assinatura_do_estilo()
        pintado = getattr(self, "_estilo_pintado", None)
        if pintado is None or pintado[6:] != assinatura[6:]:
            self._estilo_selecao()
            return
        somente = set(refeitos) | (selecao_antes ^ self.selecao)
        somente |= {k for k in self.marcas_nivel_itens if (pl.marca_nivel_do_id(k) or (None,))[0] in refeitos}
        somente |= set(getattr(self, "itens_desenho", {})) - getattr(self, "_desenhos_mantidos", set())
        somente |= {item.data(2) for item, _c, _p in getattr(self, "itens_corte", ())}
        self._estilo_pintado = assinatura
        self._estilo_selecao(frozenset(somente))

    modelo_vista = None                               # ModeloVista da janela (None: tudo visível)
    CATEGORIA_DO_TIPO = {"Pilar": "Pilares", "Viga": "Vigas", "Laje": "Lajes", "Bordo": "Lajes", "Escada": "Lajes",
                         "Cubeta": "Lajes", "Carga": "Cargas",
                         "Abertura": "Furos", "Eixo": "Eixos", "Bloco": "Fundações"}

    def _tudo_visivel_no_modelo(self) -> bool:
        """IU.F123: todo tipo de figura visível no modelo de vista (`visivel_no_modelo` dá True para qualquer tipo)."""
        modelo = self.modelo_vista
        return modelo is None or self._CATEGORIAS.issubset(modelo.elementos)
    _CATEGORIAS = frozenset(CATEGORIA_DO_TIPO.values())

    def visivel_no_modelo(self, tipo: str) -> bool:
        """Elementos visíveis do modelo de vista (pedido de 10/11/2026 00h28: o filtro vale na planta)."""
        cat = self.CATEGORIA_DO_TIPO.get(tipo)
        return self.modelo_vista is None or cat is None or cat in self.modelo_vista.elementos

    def _texto_no_modelo(self, chave: str) -> bool:
        return self.modelo_vista is None or bool(getattr(self.modelo_vista, chave, True))

    def caixa_do_desenho(self, fora=()) -> QRectF:
        """Retângulo (m) do que está desenhado, pela geometria: o contorno dos caminhos sem a largura da caneta
        cosmética (que o Qt soma em unidades do item) e o retângulo dos textos. `fora`: itens (e os filhos) que não
        contam."""
        caixa = QRectF()
        fora = set(fora)
        for item in self.cena.items():
            if fora and (item in fora or (item.topLevelItem() in fora)):
                continue
            # IU.F131: o item que pinta as cubetas juntas fica fora (as cubetas, na cena, já entram pelo caminho)
            if (not item.isVisible() or item.data(1) in ("grip", cubetas_juntas.PAPEL_JUNTAS)
                    or eh_tracos_do_texto(item)):           # IU.F138: o filho que pinta o texto (dentro da caixa dele)
                continue
            if isinstance(item, QGraphicsPathItem):
                r = item.mapToScene(item.path().boundingRect()).boundingRect()
            elif isinstance(item, QGraphicsRectItem):
                r = item.mapToScene(item.rect()).boundingRect()
            else:
                r = item.sceneBoundingRect()
            caixa = caixa.united(r)
        return caixa

    def _desenhar_cortes(self, fonte: QFont, fora_da_caixa=()) -> None:
        """Cortes da planta (J.1c). Tipo "local": só a seção cheia em cinza sobre a planta, a laje só junto das vigas,
        com o símbolo de interrupção, sem linha nem título. Os outros: linha de corte traço-ponto com o título (letra)
        nas duas pontas e um traço perpendicular para o lado da vista; tipo "completo": a seção inteira do pavimento abaixo da planta, com o
        título "CORTE A-A"; tipo "edificio": só a linha e a letra, em todas as plantas (pedidos de 09/11/2026)."""
        from estructo import corte_rebatido as cr
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None) if self.edificio else None
        self.caixa_cortes = None
        self.itens_corte = []                        # J.1h: (item, caneta, pincel) para a cor da seleção
        if pav is None or not (pav.cortes or self.edificio.cortes) or not self._layer_ligado("cortes"):
            return
        instancias = self.edificio.instancias_de(pav.id)
        cota = instancias[0].cota if instancias else pav.cota
        cores = self.cores
        # 22/11/2026 (Eng. Rodrigo): a linha do corte rebatido é branca (ACI 7; preta no fundo claro), não na cor do pilar
        from estructo.desenho.esquema_plotagem import cor_aci
        branca = cor_aci(7, self.fundo_e_escuro())
        fina = QPen(QColor(branca), 1.0)
        fina.setCosmetic(True)
        sem_borda = QPen(Qt.PenStyle.NoPen)
        # 23/11/2026 10h23 (Eng. Rodrigo): seção rebatida em cinza médio, mais claro que a laje; na plotagem, mais claro
        cinza_secao = self.fundo_parte("Corte", "secao")
        linha = QPen(QColor(cores["marcador"]), 1.4, Qt.PenStyle.DashDotLine)
        linha.setCosmetic(True)
        escopo = QPen(QColor(cores["marcador"]), 0.8, Qt.PenStyle.DashLine)
        escopo.setCosmetic(True)
        margem = pl.altura_no_modelo(10.0, self.escala_vista)      # 10 mm no papel entre a planta e o corte
        traco = pl.altura_no_modelo(pl.ALTURAS_TEXTO_MM["eixo"], self.escala_vista) * 1.5
        # IU.F141 (19/12/2026): a caixa só posiciona os cortes completos; sem eles (os rebatidos do TQS são locais) a
        # varredura da cena inteira (~60 ms no LAZER da OBRA-7, a cada redesenho) fica de fora
        completos = any(c.tipo == "completo" for c in (*pav.cortes, *self.edificio.cortes))
        caixa = self.caixa_do_desenho(fora_da_caixa) if completos else QRectF()   # a planta, antes dos cortes: os completos abaixo
        for corte in list(pav.cortes) + list(self.edificio.cortes) if completos else ():   # linhas, letras e escopos
            if corte.tipo == "local":
                continue
            pontos = [tuple(corte.a), tuple(corte.b)]
            if corte.tipo != "local" and corte.profundidade > 0 and math.dist(*pontos) > 1e-9:
                (ax, ay), (bx, by) = pontos
                c = math.dist(pontos[0], pontos[1])
                nx, ny = -(by - ay) / c * corte.profundidade, (bx - ax) / c * corte.profundidade
                pontos += [(ax + nx, ay + ny), (bx + nx, by + ny)]
            for x, y in pontos:
                caixa = caixa.united(QRectF(x - 2 * traco, y - 2 * traco, 4 * traco, 4 * traco))

        def poligono(pontos, caneta, cheio: bool, tipo_item: str, corte_id: str, pincel: str | None = None) -> None:
            caminho = QPainterPath()
            caminho.moveTo(*pontos[0])
            for q in pontos[1:]:
                caminho.lineTo(*q)
            if cheio:
                caminho.closeSubpath()
            item = QGraphicsPathItem(caminho) if cheio else _ItemTraco(caminho)
            item.setPen(caneta)
            if cheio:
                item.setBrush(QColor(pincel or cores["morre"]))
            item.setZValue(Z["Pilar"] + (0.2 if cheio else 0.15 if tipo_item == "vista_corte" else 0.25))
            item.setData(1, tipo_item)
            item.setData(2, corte_id)
            self.cena.addItem(item)
            self.itens_corte.append((item, QPen(caneta), item.brush()))

        def secao_rebatida(contornos, corte_id: str, abertas=()) -> None:
            """Pedido de 23/11/2026 10h23: a seção rebatida é uma peça só. Cada parte (viga, laje) é preenchida sem
            borda, e a borda é o contorno da união, em 1 px: some a linha no encontro da laje com a viga. `abertas`:
            os segmentos (p, q) das pontas cortadas da laje, que ficam sem a linha (10/12/2026)."""
            for pontos in contornos:
                poligono(pontos, sem_borda, True, "corte", corte_id, cinza_secao)
            borda = self._borda_da_secao_rebatida(contornos, abertas)
            if borda is None:
                return
            item = _ItemTraco(borda) if abertas else QGraphicsPathItem(borda)
            item.setPen(fina)
            item.setZValue(Z["Pilar"] + 0.21)
            item.setData(1, "borda_corte")
            item.setData(2, corte_id)
            self.cena.addItem(item)
            self.itens_corte.append((item, QPen(fina), item.brush()))

        def texto(conteudo: str, centro, altura_mm: float, corte_id: str, tipo_item: str,
                  esquerda: bool = False, angulo: float = 0.0) -> None:
            t = TextoCad(conteudo)
            t.setFont(fonte)
            t.setBrush(QColor(cores["marcador"]))
            bw, bh = t.boundingRect().width(), t.boundingRect().height()
            # centrado no ponto; com esquerda, o ponto é o meio da borda esquerda (texto alinhado à esquerda). Girado
            # do ângulo do modelo (graus, anti-horário), como os títulos: a tela tem y para baixo, o ângulo vira o
            # oposto e a última operação escrita é a primeira aplicada (desloca e depois gira)
            t.setTransform(QTransform().rotate(-angulo).translate(0.0 if esquerda else -bw / 2, -bh / 2))
            t.setData(3, angulo)
            self._anotacao(t, altura_mm, t.font())
            t.setPos(*centro)
            t.setZValue(Z_ROTULO)
            t.setData(1, tipo_item)
            t.setData(2, corte_id)
            self.cena.addItem(t)
            self.itens_corte.append((t, None, t.brush()))

        prismas = None
        for corte in list(pav.cortes) + list(self.edificio.cortes):
            a, b = tuple(corte.a), tuple(corte.b)
            angulo = self.angulo_de_leitura(a, b)       # textos giram com o corte (Eng. Rodrigo, 09/11/2026 20h53)
            if corte.tipo != "edificio" and prismas is None:
                prismas = cr.prismas_do_pavimento(self.edificio, pav.id)    # IU.F156: uma vez para todos os cortes
            secoes = ([] if corte.tipo == "edificio"          # corte do edifício: só a linha e a letra na planta
                      else cr.secoes_do_pavimento(self.edificio, pav.id, a, b, corte.tipo, prismas=prismas))
            if corte.tipo == "completo" and secoes:
                # alinhado com a planta e paralelo à linha de corte, do lado oposto ao da vista (Eng. Rodrigo)
                cantos = [(caixa.left(), caixa.top()), (caixa.right(), caixa.top()),
                          (caixa.left(), caixa.bottom()), (caixa.right(), caixa.bottom())]
                vista = (cr.vista_alem_do_plano(self.edificio, pav.id, a, b, corte.profundidade)
                         if corte.profundidade > 0 else [])
                sinal = cr.sinal_de_leitura(a, b)          # de pé no sentido de leitura da planta (20h22)
                z_min = min([x.z0 for x in secoes] + [x.z0 for x in vista])
                # reserva o lugar do título, embaixo do desenho (no sentido de leitura)
                fora, dist = cr.fora_da_planta(secoes, a, b, cota, cantos, margem,
                                               [z for x in vista for z in (x.z0, x.z1)] + [z_min - 1.2 * margem],
                                               sinal)
                comp = math.dist(a, b)
                d = ((b[0] - a[0]) / comp, (b[1] - a[1]) / comp)
                n = (-d[1], d[0])
                desloc = (-n[0] * dist, -n[1] * dist)

                def no_desenho(u, z, desloc=desloc, a=a, b=b, sinal=sinal):
                    x, y = cr.rebater(a, b, u, z, cota, sinal, girar=True)     # vista verdadeira (D-41)
                    return x + desloc[0], y + desloc[1]
                # J.1p: o que está além do plano, em vista (contorno fino); pilares segmentados com interrupção
                e = pl.altura_no_modelo(1.5, self.escala_vista)
                vistos = []
                for x in vista:
                    for borda in self._bordas_da_vista(x, e):
                        vistos.append([no_desenho(u, z) for u, z in borda])
                for pontos in vistos:
                    poligono(pontos, fina, False, "vista_corte", corte.id)
                secao_rebatida([list(x.contorno) for x in fora], corte.id)
                # pedido de 09/11/2026: a cota do nível de cada laje cortada, linha tracejada com o triângulo
                if secoes:
                    u_ini = min([x.u0 for x in secoes] + [x.u0 for x in vista])
                    u_fim = max([x.u1 for x in secoes] + [x.u1 for x in vista])
                    mm = lambda v: pl.altura_no_modelo(v, self.escala_vista)     # noqa: E731 (mm de papel)
                    # símbolo de nível do Eng. Rodrigo (bloco DXF de 09/11/2026, em cm na escala 1:75, aqui em mm
                    # de papel): triângulo vazado de 2 × 2 mm com a ponta no nível, haste de 1 mm, linha de chamada
                    # de 9 mm e o texto "N: +5,02m" de 1,8 mm, 0,45 mm acima da linha (SIMBOLOS_MM)
                    sm = SIMBOLO_NIVEL_MM
                    # a marca fica na ponta da direita do desenho, no sentido de leitura
                    s_u = 1.0                     # girado (D-41), u cresce sempre para a direita da leitura
                    ini, fim = (u_ini, u_fim) if s_u > 0 else (u_fim, u_ini)
                    for nivel in cr.niveis_das_lajes(secoes):
                        ponta = fim + s_u * mm(5.0)
                        linha_nivel = [no_desenho(ini - s_u * mm(3.0), nivel), no_desenho(ponta, nivel)]
                        poligono(linha_nivel, escopo, False, "nivel_corte", corte.id)
                        topo_tri = nivel + mm(sm["triangulo"])
                        chamada = topo_tri + mm(sm["haste"])
                        triangulo = [no_desenho(ponta, nivel), no_desenho(ponta + mm(sm["triangulo"] / 2), topo_tri),
                                     no_desenho(ponta - mm(sm["triangulo"] / 2), topo_tri), no_desenho(ponta, nivel)]
                        poligono(triangulo, fina, False, "nivel_corte", corte.id)
                        poligono([no_desenho(ponta, topo_tri), no_desenho(ponta, chamada),
                                  no_desenho(ponta + s_u * mm(sm["chamada"]), chamada)], fina, False, "nivel_corte",
                                 corte.id)
                        vistos.append(linha_nivel + [no_desenho(ponta + s_u * mm(sm["chamada"]),
                                                                chamada + mm(sm["texto"] * 2))])
                        texto(self._texto_nivel_corte(nivel),         # alinhado à esquerda na haste, como no bloco
                              no_desenho(ponta, chamada + mm(sm["folga_texto"] + sm["texto"] / 2)),
                              sm["texto"], corte.id, "nivel_corte", esquerda=True, angulo=angulo)
                umeio = (min(x.u0 for x in secoes) + max(x.u1 for x in secoes)) / 2
                centro = no_desenho(umeio, z_min - margem * 0.6)          # título embaixo do desenho
                texto(f"CORTE {corte.titulo}-{corte.titulo}", centro, pl.ALTURAS_TEXTO_MM["titulo"], corte.id,
                      "titulo_corte", angulo=angulo)
                # retângulo nulo some no united do Qt: a caixa sai do polígono de todos os cantos (revisor M1)
                ocupado = QPolygonF([QPointF(*q) for x in fora for q in x.contorno]
                                    + [QPointF(*q) for pontos in vistos for q in pontos]).boundingRect().united(
                    QRectF(QPointF(*centro), QPointF(*centro)).adjusted(-margem, -margem, margem, margem))
                self.caixa_cortes = ocupado if self.caixa_cortes is None else self.caixa_cortes.united(ocupado)
                caixa = caixa.united(ocupado)                    # o próximo corte completo vai além deste
            else:
                # 10/12/2026 (Eng. Rodrigo, OBRA-3 R02 folha 023: «elimine essa linha de fechamento dos cortes (lado de
                # continuidade da laje)»): como a entrega, a ponta cortada da laje fica aberta, sem a linha e sem o
                # símbolo de interrupção (substitui o contorno que seguia o símbolo, de 23/11/2026)
                sinal_l = cr.sinal_de_leitura(a, b)
                partes = [[cr.rebater(a, b, u, z, cota, sinal_l) for u, z in
                           ((x.u0, x.z0), (x.u1, x.z0), (x.u1, x.z1), (x.u0, x.z1))] for x in secoes]
                abertas = [(cr.rebater(a, b, u, x.z0, cota, sinal_l), cr.rebater(a, b, u, x.z1, cota, sinal_l))
                           for x in secoes for u, ligado in ((x.u0, x.interrompida_inicio), (x.u1, x.interrompida_fim))
                           if ligado]
                secao_rebatida(partes, corte.id, abertas)
            if corte.tipo == "local":          # só a seção, sem linha nem título (Eng. Rodrigo, 09/11/2026)
                continue
            comp = math.dist(a, b)
            d = ((b[0] - a[0]) / comp, (b[1] - a[1]) / comp)
            n = (-d[1], d[0])
            # 22/11/2026 (Eng. Rodrigo): na plotagem só o símbolo e a letra; sem a linha tracejada nem a caixa de escopo
            if corte.tipo != "local" and corte.profundidade > 0 and not self.modo_plotagem:   # caixa de escopo
                h = corte.profundidade
                fundo = [(b[0] + n[0] * h, b[1] + n[1] * h), (a[0] + n[0] * h, a[1] + n[1] * h)]
                poligono([a, b] + fundo + [a], escopo, False, "escopo_corte", corte.id)
            if not self.modo_plotagem:
                caminho = QPainterPath()
                caminho.moveTo(*a)
                caminho.lineTo(*b)
                item = _ItemTraco(caminho)
                item.setPen(linha)
                item.setZValue(Z["Pilar"] + 0.3)
                item.setData(1, "linha_corte")
                item.setData(2, corte.id)
                self.cena.addItem(item)
                self.itens_corte.append((item, QPen(linha), item.brush()))
            # símbolo de corte do Eng. Rodrigo (bloco DXF _CORTEA de 09/11/2026, 1:75, em mm de papel): em cada ponta,
            # um trecho cheio da linha, o triângulo cheio na ponta de fora apontando para o lado da vista e a letra
            # entre a linha e o triângulo, acima da linha (SIMBOLO_CORTE_MM; as medidas do bloco contam do lado de
            # dentro do trecho, correção do Eng. Rodrigo de 09/11/2026 20h54)
            sc = SIMBOLO_CORTE_MM
            mm = lambda v: pl.altura_no_modelo(v, self.escala_vista) if v else 0.0     # noqa: E731
            cheia = QPen(QColor(cores["marcador"]), 1.4)
            cheia.setCosmetic(True)
            for p, para_dentro in ((a, d), (b, (-d[0], -d[1]))):
                def em(t, h, p=p, para_dentro=para_dentro):          # t para dentro da linha, h para o lado da vista
                    return (p[0] + para_dentro[0] * mm(t) + n[0] * mm(h), p[1] + para_dentro[1] * mm(t) + n[1] * mm(h))
                trecho = QPainterPath()
                trecho.moveTo(*em(0.0, 0.0))
                trecho.lineTo(*em(sc["trecho"], 0.0))
                peca = QGraphicsPathItem(trecho)
                peca.setPen(cheia)
                peca.setZValue(Z["Pilar"] + 0.3)
                peca.setData(1, "seta_corte")
                peca.setData(2, corte.id)
                self.cena.addItem(peca)
                self.itens_corte.append((peca, QPen(cheia), peca.brush()))
                ponta = QPainterPath()
                fora = lambda t: sc["trecho"] - t        # noqa: E731  medidas do bloco, de dentro para a ponta
                t0, t1 = fora(sc["tri_fim"]), fora(sc["tri_ini"])           # ao longo da linha, a partir da ponta
                ponta.addPolygon(QPolygonF([QPointF(*em(t0, 0.0)), QPointF(*em(t1, 0.0)),
                                            QPointF(*em((t0 + t1) / 2, sc["tri_altura"]))]))
                ponta.closeSubpath()
                # hachura: paralelas à linha de corte, entre os dois lados do triângulo na altura de cada uma
                k, alt, meio = 1, sc["tri_altura"], (t1 - t0) / 2
                while k * sc["passo_hachura"] < alt - 1e-9:
                    hh = k * sc["passo_hachura"]
                    recuo = meio * hh / alt
                    ponta.moveTo(*em(t0 + recuo, hh))
                    ponta.lineTo(*em(t1 - recuo, hh))
                    k += 1
                tri = QGraphicsPathItem(ponta)
                fina_tri = QPen(QColor(cores["marcador"]), 1.0)
                fina_tri.setCosmetic(True)
                tri.setPen(fina_tri)
                tri.setBrush(Qt.BrushStyle.NoBrush)
                tri.setZValue(Z["Pilar"] + 0.3)
                tri.setData(1, "seta_corte")
                tri.setData(2, corte.id)
                tri.setData(7, "triangulo")
                self.cena.addItem(tri)
                self.itens_corte.append((tri, QPen(fina_tri), tri.brush()))
                texto(corte.titulo, em(fora(sc["letra"]), sc["folga_letra"] + sc["texto"] / 2), sc["texto"], corte.id,
                      "titulo_corte", angulo=angulo)

    # IU.F156 (20/12/2026, cortar os tempos do modelador): a borda de cada seção rebatida (a união das partes, sem as
    # pontas abertas) guardada pelos pontos que a fazem. A união do Qt custa ~0,4 ms por corte, e a planta refaz todos os
    # cortes a cada comando (13 no TÉRREO da OBRA-7 importada do TQS). O mesmo caminho: a conta é a mesma, dos mesmos
    # pontos; o item copia o caminho.
    _bordas_guardadas: dict | None = None
    LIMITE_BORDAS_GUARDADAS = 512

    def _borda_da_secao_rebatida(self, contornos, abertas) -> QPainterPath | None:
        chave = (tuple(tuple((float(q[0]), float(q[1])) for q in pontos) for pontos in contornos),
                 tuple((tuple(map(float, p)), tuple(map(float, q))) for p, q in abertas))
        guardadas = self._bordas_guardadas
        if guardadas is None:
            guardadas = self._bordas_guardadas = {}
        if chave in guardadas:
            return guardadas[chave]
        uniao = QPainterPath()
        for pontos in contornos:
            parte = QPainterPath()
            parte.addPolygon(QPolygonF([QPointF(*q) for q in pontos]))
            parte.closeSubpath()
            uniao = uniao.united(parte)
        if uniao.isEmpty():
            borda = None
        else:
            borda = uniao.simplified()
            if abertas:
                borda = sem_os_trechos(borda, abertas)
        if len(guardadas) >= self.LIMITE_BORDAS_GUARDADAS:
            guardadas.clear()
        guardadas[chave] = borda
        return borda

    @staticmethod
    def angulo_de_leitura(a, b) -> float:
        """Ângulo (graus, anti-horário, no modelo) dos textos de um corte de a a b: a direção da linha no sentido de
        leitura da planta (`corte_rebatido.sinal_de_leitura`): mais horizontal, da esquerda para a direita; mais
        vertical, de baixo para cima. Fica em (−90°, 90°]."""
        from estructo import corte_rebatido as cr
        c = math.dist(a, b)
        if c <= 1e-12:
            return 0.0
        s = cr.sinal_de_leitura(a, b)
        return math.degrees(math.atan2(s * (b[1] - a[1]) / c, s * (b[0] - a[0]) / c))

    @staticmethod
    def _bordas_da_vista(x, e: float) -> list[list[tuple[float, float]]]:
        """Linhas (u, z) do elemento visto além do plano (J.1p): os lados e, onde o pilar continua, a aresta trocada
        pelo símbolo de interrupção (zigue-zague de amplitude e, um pouco além dos lados, como no exemplo do Eng.
        Rodrigo de 09/11/2026)."""
        if x.poligono:                                       # VI.10e4: a rampa em vista
            return [[*x.poligono, x.poligono[0]]]
        u0, u1, z0, z1 = x.u0, x.u1, x.z0, x.z1
        largura = u1 - u0

        def quebra(z: float) -> list[tuple[float, float]]:
            m = (u0 + u1) / 2
            return [(u0 - e, z), (m - largura * 0.15, z), (m - largura * 0.05, z + e), (m + largura * 0.05, z - e),
                    (m + largura * 0.15, z), (u1 + e, z)]
        bordas = [[(u0, z0), (u0, z1)], [(u1, z0), (u1, z1)]]
        bordas.append(quebra(z0) if x.quebra_baixo else [(u0, z0), (u1, z0)])
        bordas.append(quebra(z1) if x.quebra_cima else [(u0, z1), (u1, z1)])
        return bordas

    def _desenhar_vazios(self, antigos: tuple | None = None) -> None:
        """Painel fechado por vigas sem laje: X fino em azul, de canto a canto (como no TQS); não pega clique.

        IU.F91 (14/12/2026, cortar os tempos do modelador): no redesenho por partes (`antigos` = os X do redesenho
        anterior, no mesmo contexto) os X iguais ficam na cena. Eles eram tirados e postos de novo a cada comando, e
        os X grandes sujavam a planta quase toda: mover um pilar no TÉRREO da OBRA-7 repintava ~700 textos (~75 ms).
        A ordem de empilhamento fica figuras → X → cotas, como na planta inteira (o X novo sem X mantido depois dele
        vai antes da primeira cota mantida)."""
        self.vazios = pl.vazios_da_plotagem(self.figuras) if self.modo_plotagem else pl.vazios(self.figuras)
        pav = next((p for p in getattr(self.edificio, "pavimentos", ()) if p.id == self.pavimento_ativo), None)
        pisos, tipos = getattr(pav, "pisos_sobre_solo", ()), getattr(pav, "tipos_vazios", ())
        # D-2391 (20/12/2026, Eng. Rodrigo: «só na emissão isso deverá ser representado dessa forma»): o vazio marcado
        # «Não é vazio» (piso sobre o solo, contrapiso) perde o X só na emissão e no Ctrl+P; no modelador continua com
        # o X e o aviso «NÃO É VAZIO», para se ver o que foi marcado
        emissao = self.modo_plotagem or getattr(self, "na_emissao", False)
        com_x = [c for c in (pl.vazios_com_x(self.figuras, pisos) if emissao else self.vazios) if c in self.vazios] \
            if self._layer_ligado("vaos") else []
        nomes = []
        for c in com_x:
            tipo = pl.tipo_do_vazio(c, pisos, tipos)
            nomes.append("" if tipo == pl.NAO_E_VAZIO and emissao else tipo)
        # a união das faces uma vez para todos (fluidez, 11/12/2026); MS.2: o X guardado pelo valor
        todas = [(tuple(tuple(d) for d in diagonais), nome)
                 for diagonais, nome in zip(pl.diagonais_dos_vazios(com_x, self.figuras), nomes)]
        cena = self.cena
        gravados = getattr(cena, "gravados", None)
        # IU.F98 (14/12/2026): X por X. Mover ou apagar uma viga refazia os 28 X do OBRA-7 TÉRREO (todos ou nenhum):
        # a região a repintar pegava metade da planta. Agora fica cada X igual a um do redesenho anterior, na ordem; o
        # que mudou sai, e o novo entra antes do próximo que ficou (a ordem da planta inteira: a de `todas`)
        velhos: dict = {}
        if antigos is not None:
            for k, (valor, item) in enumerate(zip(*antigos)):
                velhos.setdefault(valor, []).append((k, item))
        plano, ultimo = [], -1
        for diagonais in todas:
            fila = velhos.get(diagonais)
            k, item = fila.pop(0) if fila else (-1, None)
            if item is not None and (k <= ultimo or item.scene() is not cena):
                if item.scene() is cena:
                    cena.removeItem(item)
                item = None
            if item is not None:
                ultimo = k
            plano.append((diagonais, item))
        for fila in velhos.values():
            for _k, item in fila:
                if item.scene() is cena:
                    cena.removeItem(item)
        if all(item is not None for _d, item in plano) and antigos is not None and len(plano) == len(antigos[1]):
            self._vazios_da_cena = antigos
            return
        caneta = QPen(QColor(self.cores["Abertura"][0]), 0.8)
        caneta.setCosmetic(True)
        n = len(gravados) if gravados is not None else 0
        fim = (getattr(self, "_primeiro_painel_mantido", None) or getattr(self, "_primeira_cota_mantida", None)) \
            if gravados is not None else None
        if fim is not None and fim.scene() is not cena:
            fim = None
        proximo, alvo = [None] * len(plano), fim
        for i in range(len(plano) - 1, -1, -1):
            proximo[i] = alvo
            if plano[i][1] is not None:
                alvo = plano[i][1]
        itens = []
        for i, (diagonais, item) in enumerate(plano):
            if item is None:
                segmentos, nome = diagonais
                caminho = QPainterPath()
                quadro = self._nome_do_vazio(segmentos, nome) if nome else None
                if quadro is not None:
                    segmentos = pl.x_fora_do_quadro(segmentos, quadro[1])      # o X interrompe no quadro do nome
                for a, b in segmentos:
                    caminho.moveTo(*a)
                    caminho.lineTo(*b)
                item = QGraphicsPathItem(caminho)
                item.setPen(caneta)
                if quadro is not None:
                    quadro[0].setParentItem(item)
                item.setZValue(Z["Laje"] + 0.5)
                item.setData(1, "vazio")
                cena.addItem(item)
                if gravados is not None and proximo[i] is not None:
                    item.stackBefore(proximo[i])
            itens.append(item)
        if gravados is not None:              # fora do `resto` (que sai a cada redesenho): ficam com os seus
            del gravados[n:]
            self._vazios_da_cena = (todas, itens)
        else:
            self._vazios_da_cena = None

    def _nome_do_vazio(self, segmentos, nome: str):
        """D-2391: o nome do vazio (FOSSO DO / ELEVADOR, SHAFT, D.E....) no centro do vão livre, em maiúsculas, dentro de
        um quadro (exemplo do escritório, 20/12/2026); devolve (item, caixa do quadro em m) ou None. O «Não é vazio» só
        aparece no modelador, em cinza."""
        pontos = [q for s in segmentos for q in s]
        if len(pontos) < 2:
            return None
        xs, ys = [q[0] for q in pontos], [q[1] for q in pontos]
        # o centro do vão: o encontro das diagonais (o vão livre é a caixa dos cantos)
        cantos = [(min(xs), min(ys)), (max(xs), min(ys)), (max(xs), max(ys)), (min(xs), max(ys))]
        cx, cy = pl.centro_do_vazio(cantos)
        fonte = QFont(self._fonte_base())
        linhas = pl.linhas_do_nome(nome)
        grupo = QGraphicsPathItem()
        grupo.setData(1, "vazio_nome")
        cor = QColor("#808080" if nome == pl.NAO_E_VAZIO else self.cores["texto"])
        textos, largura, altura = [], 0.0, 0.0
        for linha in linhas:
            t = TextoCad(linha, grupo)
            t.setFont(fonte)
            t.setBrush(cor)
            t.setData(1, "vazio_nome")
            r = t.boundingRect()
            textos.append((t, r.width(), r.height()))
            largura, altura = max(largura, r.width()), altura + r.height()
        folga = QFontMetricsF(fonte).capHeight() * 0.6
        y = -altura / 2
        for t, lt, at in textos:
            t.setPos(-lt / 2, y)
            y += at
        moldura = QPainterPath()
        moldura.addRect(QRectF(-largura / 2 - folga, -altura / 2 - folga / 2, largura + 2 * folga, altura + folga))
        grupo.setPath(moldura)
        caneta = QPen(cor, 0.8)
        caneta.setCosmetic(True)
        grupo.setPen(caneta)
        k = self._anotacao(grupo, pl.ALTURA_TEXTO_MM, fonte)
        grupo.setPos(cx, cy)
        grupo.setZValue(Z_ROTULO - 0.6)
        mx, my = (largura / 2 + folga) * k, (altura / 2 + folga / 2) * k
        return grupo, (cx - mx, cy - my, cx + mx, cy + my)

    def _desenhar_capiteis(self, fonte: QFont) -> None:
        """P.17g (pedido de 21/11/2026, D-392 item 11): o capitel da nervurada com o contorno e a altura ("CAPITEL
        h=32", no centro). Liga e desliga com as lajes; não pega clique (edita-se pela laje)."""
        self.itens_capitel: list = []
        if not self.visivel_no_modelo("Laje") or self.edificio is None or not self.pavimento_ativo or not self._layer_ligado("lajes"):
            return
        caneta = QPen(QColor(self.cores["Laje"][0]), 1.2)
        caneta.setCosmetic(True)
        caneta.setStyle(Qt.PenStyle.DashLine)
        for ident, contorno, centro, rotulo in pl.capiteis_do_pavimento(self.edificio, self.pavimento_ativo):
            caminho = QPainterPath()
            caminho.addPolygon(QPolygonF([QPointF(*p) for p in contorno]))
            caminho.closeSubpath()
            item = QGraphicsPathItem(caminho)
            item.setPen(caneta)
            item.setZValue(Z["Cubeta"] + 0.25)
            item.setData(1, "capitel")
            item.setData(2, ident)
            self.cena.addItem(item)
            texto = TextoCad(rotulo)
            texto.setFont(fonte)
            texto.setBrush(QColor(self.cores["texto"]))
            bw, bh = texto.boundingRect().width(), texto.boundingRect().height()
            texto.setTransform(QTransform().translate(-bw / 2, -bh / 2))
            self._anotacao(texto, pl.ALTURA_TEXTO_MM, texto.font())
            texto.setPos(*centro)
            texto.setZValue(Z_ROTULO)
            texto.setData(1, "capitel")
            texto.setData(2, ident)
            self.cena.addItem(texto)
            self.itens_capitel += [item, texto]

    def _desenhar_paineis(self, fonte: QFont, antigos: tuple | None = None) -> list:
        """PRE.8: os painéis alveolares, com a posição de cada um. Não pegam clique (editam-se pela laje).

        MT.2i (28/12/2026): `antigos` são os do redesenho anterior, (caneta, [(valor da laje, itens)]). A laje com as mesmas
        linhas e posições fica na cena com os itens dela; a que mudou entra antes da próxima que ficou, e a última, antes da
        primeira cota mantida: a pilha é a da planta desenhada inteira. Devolve os itens novos."""
        cena = self.cena
        gravados = getattr(cena, "gravados", None)
        n = len(gravados) if gravados is not None else 0
        visiveis = (self.visivel_no_modelo("Laje") and self.edificio is not None and self.pavimento_ativo
                    and self.parte_visivel("Laje", "paineis"))
        valores = pl.paineis_do_pavimento(self.edificio, self.pavimento_ativo) if visiveis else []
        caneta = self.caneta_parte("Laje", "paineis") if valores else None
        com_textos = self._texto_no_modelo("secoes")
        velhos = {valor[0]: (k, valor, itens) for k, (valor, itens) in enumerate(antigos[1])} if antigos is not None else {}
        plano, ultimo = [], -1
        for valor in valores:
            k, antes, itens = velhos.get(valor[0], (-1, None, None))
            if k > ultimo and antes == valor and antigos[0] == caneta and itens[0].scene() is cena:
                ultimo = k
                del velhos[valor[0]]
            else:
                itens = None
            plano.append((valor, itens))
        for _k, _valor_antes, itens in velhos.values():
            self._tirar_itens(itens)
        fim = getattr(self, "_primeira_cota_mantida", None) if gravados is not None else None
        if fim is not None and fim.scene() is not cena:
            fim = None
        # o item novo vai antes do próximo de mesmo Z que ficou; os capitéis, refeitos agora, antes dos painéis
        primeiros = self._primeiros_dos_paineis([itens for _valor, itens in plano if itens is not None])
        for item in self.itens_capitel:
            if (alvo := primeiros.get(item.zValue()) or fim) is not None:
                item.stackBefore(alvo)
        proximos, primeiros = [None] * len(plano), {}
        for i in range(len(plano) - 1, -1, -1):
            proximos[i] = primeiros
            if plano[i][1] is not None:
                primeiros = {**primeiros, **self._primeiros_dos_paineis([plano[i][1]])}
        feitos, novos = [], []
        for (valor, itens), depois_dele in zip(plano, proximos):
            if itens is None:
                itens = self._itens_dos_paineis(valor, caneta, fonte, com_textos)
                novos += itens
                for item in itens:
                    cena.addItem(item)
                    if (alvo := depois_dele.get(item.zValue()) or fim) is not None:
                        item.stackBefore(alvo)
            feitos.append((valor, itens))
        self.itens_paineis: list = [item for _valor_da_laje, itens in feitos for item in itens]
        if gravados is not None:                            # fora do `resto`, que sai a cada redesenho
            del gravados[n:]
        self._paineis_da_cena = (caneta, feitos) if gravados is not None else None
        return novos

    def _primeiros_dos_paineis(self, grupos) -> dict:
        """Z → o primeiro item dele em `grupos`, os itens de cada laje (as linhas e depois os textos), na ordem, que estão na cena."""
        primeiros: dict = {}
        for itens in grupos:
            for item in itens[:2]:
                if item.scene() is self.cena:
                    primeiros.setdefault(item.zValue(), item)
            if len(primeiros) == 2:
                break
        return primeiros

    def _itens_dos_paineis(self, valor: tuple, caneta: QPen, fonte: QFont, com_textos: bool) -> list:
        """As linhas dos painéis de uma laje e a posição de cada um, ainda fora da cena."""
        ident, linhas, rotulos = valor
        caminho = QPainterPath()
        for linha in linhas:
            caminho.addPolygon(QPolygonF([QPointF(*p) for p in linha]))
        item = QGraphicsPathItem(caminho)
        item.setPen(caneta)
        item.setZValue(Z["Viga"] + 0.2)                # PRE.8d: o painel apoiado aparece sobre a viga
        item.setData(1, "painel")
        item.setData(2, ident)
        itens = [item]
        cor = QColor(self.cores["texto"])
        for nome, ponto, angulo in rotulos if com_textos else ():
            texto = TextoCad(nome)
            texto.setFont(fonte)
            texto.setBrush(cor)
            caixa = texto.boundingRect()
            texto.setTransform(QTransform().rotate(-angulo).translate(-caixa.width() / 2, -caixa.height() / 2))
            self._anotacao(texto, pl.ALTURA_TEXTO_MM, fonte)
            texto.setPos(*ponto)
            texto.setZValue(Z_ROTULO)
            texto.setData(1, "painel")
            texto.setData(2, ident)
            itens.append(texto)
        return itens

    def _faces_da_sapata(self, f: pl.Figura, item) -> list:
        """Pedido do Eng. Rodrigo (21/11/2026), modo de plotagem: as faces da sapata em cinza (duas claras e duas
        escuras, luz de cima e da esquerda, sensação de volume) com a hachura de concreto por cima; o contorno é
        traçado de novo por cima delas. Filhos do item: acompanham a seleção e não pegam clique."""
        from estructo.desenho import hachura_concreto as hc
        mm = lambda v: pl.altura_no_modelo(v, self.escala_vista)     # noqa: E731 (mm de papel)
        saida = []
        marcas = QPainterPath()
        pontos = QPainterPath()
        for anel, tom in f.faces:
            caminho = QPainterPath()
            caminho.addPolygon(QPolygonF([QPointF(*q) for q in anel]))
            caminho.closeSubpath()
            face = QGraphicsPathItem(caminho, item)
            face.setPen(Qt.PenStyle.NoPen)
            face.setBrush(QColor(CINZA_FACE_SAPATA[tom]))
            face.setData(1, "face_sapata")
            saida.append(face)
            # 13/12/2026: agregado graúdo e miúdo misturados (`hachura_concreto.marcas_variadas`)
            pedras, graos_ = hc.marcas_variadas(anel, mm(PASSO_CONCRETO_MM), mm(TRIANGULO_CONCRETO_MM),
                                                mm(PONTO_CONCRETO_MM))
            for forma in pedras:
                marcas.addPolygon(QPolygonF([QPointF(*q) for q in forma]))
                marcas.closeSubpath()
            for q, raio in graos_:
                pontos.addEllipse(QPointF(*q), raio, raio)
        concreto = QGraphicsPathItem(marcas, item)
        concreto.setPen(_caneta_1px(QColor(COR_CONCRETO)))
        concreto.setData(1, "concreto_sapata")
        graos = QGraphicsPathItem(pontos, item)
        graos.setPen(Qt.PenStyle.NoPen)
        graos.setBrush(QColor(COR_CONCRETO))
        graos.setData(1, "concreto_sapata")
        borda = QGraphicsPathItem(_aneis(f), item)
        borda.setBrush(Qt.BrushStyle.NoBrush)
        borda.setData(1, "borda_por_cima")
        return saida + [concreto, graos, borda]

    def _falha_da_cortina(self, f: pl.Figura, item) -> list:
        """P.6h9c: a cortina que NÃO PASSA no último cálculo (e não mudou desde então) ganha o círculo com «!» da
        consistência no meio, só na tela; a cortina fica com as cores dela (Eng. Rodrigo, 28/11/2026: «não mostre a
        cortina em vermelho se não passa, indique apenas o símbolo de erro que já existe hoje»)."""
        from estructo_ui.janelas import veredito_cortina as jvr
        edificio = getattr(self, "edificio", None)
        if edificio is None:
            return []
        cortina = next((c for p in edificio.pavimentos for c in getattr(p, "cortinas", ()) if c.id == f.elemento_id),
                       None)
        v = jvr.ultimo(cortina) if cortina is not None else None
        if v is None or not v.falhas:
            return []
        eixo = list(getattr(f, "eixo", None) or ())
        ponto = None
        if len(eixo) >= 2:                                  # no meio do comprimento da linha da cortina
            lados = [math.dist(a, b) for a, b in zip(eixo, eixo[1:])]
            resto = sum(lados) / 2
            for (a, b), l in zip(zip(eixo, eixo[1:]), lados):
                if resto <= l and l > 0:
                    ponto = (a[0] + (b[0] - a[0]) * resto / l, a[1] + (b[1] - a[1]) * resto / l)
                    break
                resto -= l
        if ponto is None:
            c = item.path().boundingRect().center()
            ponto = (c.x(), c.y())
        falha = self.bola_de_aviso(ponto, CORES.vermelho, jvr.resumo(v), item)
        falha.setData(1, "falha_cortina")
        falha.setData(4, f.elemento_id)
        return [falha]

    def _desenhar_figura(self, f: pl.Figura, fonte: QFont) -> None:
        cores = self.cores
        item = item_da_figura(f)
        item.setData(0, f.elemento_id)
        item.setData(1, f.camada)
        item.setData(2, f.tipo)
        itens = [item]
        if f.camada != "ativo":
            linhas = getattr(self, "linhas_vizinhos", {}).get((f.elemento_id, f.camada))
            if linhas is not None:                      # só as arestas que o pavimento ativo não cobre
                caminho = QPainterPath()
                for linha in linhas:
                    caminho.moveTo(*linha[0])
                    for p in linha[1:]:
                        caminho.lineTo(*p)
                item.setPath(caminho)
            caneta = QPen(QColor(cores["vizinho"]), 1.0)
            caneta.setCosmetic(True)
            item.setPen(caneta)
            item.setBrush(Qt.BrushStyle.NoBrush)
            item.setZValue(Z_VIZINHO)
            self.cena.addItem(item)
            return
        item.setZValue(Z[f.tipo])
        self.cena.addItem(item)
        if f.tipo == "Bordo" and len(f.eixo) > 1:        # J.2f: linha tracejada do fechamento de bordo
            eixo = QPainterPath()
            eixo.moveTo(*f.eixo[0])
            for p in f.eixo[1:]:
                eixo.lineTo(*p)
            linha = QGraphicsPathItem(eixo, item)
            caneta = QPen(QColor(cores["Bordo"][0]), 1.4, Qt.PenStyle.DashLine)
            caneta.setCosmetic(True)
            linha.setPen(caneta)
            linha.setData(1, "linha_bordo")
            itens.append(linha)
        if f.tipo == "Viga" and f.arestas is not None:   # PLA-49: sem a linha no encontro de fundos alinhados
            caminho = QPainterPath()
            for a, b in f.arestas:
                caminho.moveTo(*a)
                caminho.lineTo(*b)
            linhas = QGraphicsPathItem(caminho, item)
            linhas.setData(1, "linhas_viga")
            itens.append(linhas)
        if f.tipo == "Viga" and f.arestas_ocultas:      # T.10f: face rente ao fundo da laje, tracejada (nível 201)
            caminho = QPainterPath()
            for a, b in f.arestas_ocultas:
                caminho.moveTo(*a)
                caminho.lineTo(*b)
            linhas = QGraphicsPathItem(caminho, item)
            linhas.setData(1, "linhas_viga_oculta")
            itens.append(linhas)
        if f.tipo == "Muro" and f.arestas:              # P.6c2: projeção da base (e o pé do fuste trapezoidal)
            caminho = QPainterPath()
            for a, b in f.arestas:
                caminho.moveTo(*a)
                caminho.lineTo(*b)
            linhas = QGraphicsPathItem(caminho, item)
            linhas.setData(1, "linhas_muro")
            itens.append(linhas)
        # 21/11/2026: na plotagem, cantos arredondados (as duas linhas); 05/12/2026 (Eng. Rodrigo): o bloco de EPS da
        # treliçada fica com os cantos vivos (só a treliçada; a nervurada com EPS segue como antes)
        arredondar = (f.tipo == "Cubeta" and self.modo_plotagem and "#justaposta:" not in f.elemento_id
                      and f.situacao != "enchimento_trelicada")
        if arredondar:
            caminho = QPainterPath()
            for anel in f.contornos:
                caminho.addPath(_poligono_arredondado(anel, RAIO_CANTO_CUBETA))
            item.setPath(caminho)
        if f.tipo == "Cubeta" and f.arestas:            # P.14: a outra face da cubeta (tracejada)
            caminho = QPainterPath()
            if arredondar:
                caminho = _poligono_arredondado([a for a, _b in f.arestas], RAIO_CANTO_CUBETA)
            else:
                for a, b in f.arestas:
                    caminho.moveTo(*a)
                    caminho.lineTo(*b)
            linhas = QGraphicsPathItem(caminho, item)
            linhas.setData(1, "linhas_cubeta")
            itens.append(linhas)
        if (f.tipo == "Cubeta" and cubetas_juntas.JUNTAR and not self.modo_plotagem and isinstance(self.cena, CenaPlanta)
                and self.cena.placa is None):          # com a placa de vídeo (protótipo), cada cubeta sozinha
            cubetas_juntas.cubeta_desenhada(self.cena, f.elemento_id, item)    # IU.F131: pintada junto com as da laje
        if (f.tipo == "Bloco" and f.faces and self.modo_plotagem
                and self.parte("Bloco", "contorno").estilo_linha != "Tracejada"):
            # D-1741 (Eng. Rodrigo, 10/12/2026 23h21 UTC): na planta de locação das estacas o bloco sai tracejado e
            # SEM hachura: com o contorno do bloco tracejado no estilo (`locacao_estacas.ESTILO_FOLHA`), sem as faces
            # cinza da D-1621 e sem o contorno cheio traçado por cima delas
            itens += self._faces_da_sapata(f, item)
        if f.tipo == "Bloco" and f.arestas:            # Q.2b2: estacas sob o bloco (tracejadas no esquema padrão)
            caminho = QPainterPath()
            for a, b in f.arestas:
                caminho.moveTo(*a)
                caminho.lineTo(*b)
            linhas = QGraphicsPathItem(caminho, item)
            linhas.setData(1, "linhas_sapata" if f.arestas_continuas else "linhas_bloco")   # P.6i3b: o chanfro
            itens.append(linhas)
        if f.linhas_calice:                            # PRE.14b
            caminho = QPainterPath()
            for a, b in f.linhas_calice:
                caminho.moveTo(*a)
                caminho.lineTo(*b)
            linhas = QGraphicsPathItem(caminho, item)
            linhas.setData(1, "linhas_sapata")
            itens.append(linhas)
        if f.tipo == "Laje" and f.nomes_estacas:       # SE.5b: estacas do radier, como as dos blocos, e o nome de cada uma
            caminho = QPainterPath()
            for a, b in f.arestas:
                caminho.moveTo(*a)
                caminho.lineTo(*b)
            if not getattr(self, "locacao", ""):       # a planta de locação escreve os nomes dela
                h = pl.altura_no_modelo(ALTURA_NOME_ESTACA_MM, self.escala_vista)
                for nome, (x, y), r in f.nomes_estacas:
                    for traco in tracos_do_texto(nome, h)[0]:
                        caminho.moveTo(x + 0.75 * r + 0.5 * h + traco[0][0], y - 0.75 * r - 1.5 * h + traco[0][1])
                        for q in traco[1:]:
                            caminho.lineTo(x + 0.75 * r + 0.5 * h + q[0], y - 0.75 * r - 1.5 * h + q[1])
            linhas = QGraphicsPathItem(caminho, item)
            linhas.setData(1, "estacas_radier")
            itens.append(linhas)
        if f.tipo == "Sondagem" and f.arestas:         # P.17f: a cruz do furo, com a caneta do contorno
            caminho = QPainterPath()
            for a, b in f.arestas:
                caminho.moveTo(*a)
                caminho.lineTo(*b)
            linhas = QGraphicsPathItem(caminho, item)
            linhas.setData(1, "linhas_sondagem")
            itens.append(linhas)
        if f.tipo == "Cortina" and f.arestas:          # P.6h1: estacas sob a viga de coroamento
            caminho = QPainterPath()
            fim = None
            for a, b in f.arestas:                      # círculo num traço só: o tracejado não recomeça a cada lado
                if fim is None or abs(a[0] - fim[0]) > 1e-9 or abs(a[1] - fim[1]) > 1e-9:
                    caminho.moveTo(*a)
                caminho.lineTo(*b)
                fim = b
            linhas = QGraphicsPathItem(caminho, item)
            linhas.setData(1, "linhas_cortina")
            itens.append(linhas)
            itens += self._falha_da_cortina(f, item)
        if f.tipo == "Escada" and f.arestas:            # K.9b3: degraus e seta de subida
            caminho = QPainterPath()
            for a, b in f.arestas:
                caminho.moveTo(*a)
                caminho.lineTo(*b)
            linhas = QGraphicsPathItem(caminho, item)
            linhas.setData(1, "linhas_escada")
            itens.append(linhas)
        if f.tipo == "Laje" and f.direcao:              # P.11a: direção das vigotas (linha com setas)
            caminho = QPainterPath()
            for a, b in f.direcao:
                caminho.moveTo(*a)
                caminho.lineTo(*b)
            linhas = QGraphicsPathItem(caminho, item)
            linhas.setData(1, "direcao_vigotas")
            itens.append(linhas)
        if f.descida and self.parte_visivel("Laje", "rampa_interrupcao"):       # VI.10e4: a seta de descida da rampa de escada
            caminho = QPainterPath()
            for a, b in f.descida:
                caminho.moveTo(*a)
                caminho.lineTo(*b)
            linhas = QGraphicsPathItem(caminho, item)
            linhas.setPen(self.caneta_parte("Laje", "rampa_interrupcao"))
            linhas.setData(1, "seta_rampa")
            itens.append(linhas)
        if f.tipo == "Laje" and f.elemento_id in getattr(self, "_arestas_laje", {}):
            caminho = QPainterPath()
            for a, b in self._arestas_laje[f.elemento_id]:
                caminho.moveTo(*a)
                caminho.lineTo(*b)
            for furo in f.furos:                        # o X do furo
                if len(furo) == 4:
                    caminho.moveTo(*furo[0])
                    caminho.lineTo(*furo[2])
                    caminho.moveTo(*furo[1])
                    caminho.lineTo(*furo[3])
            linhas = QGraphicsPathItem(caminho, item)
            linhas.setData(1, "linhas_laje")
            itens.append(linhas)
        if f.tipo == "Viga" and len(f.eixo) > 1 and self.parte_visivel("Viga", "no"):
            nos = QPainterPath()                        # J.14b: nós da viga (verificação), no centroide (J.15a)
            for p in (f.eixo_centroide or f.eixo):
                nos.addEllipse(QPointF(*p), pl.altura_no_modelo(1.0, self.escala_vista),
                               pl.altura_no_modelo(1.0, self.escala_vista))
            marca_nos = QGraphicsPathItem(nos)
            marca_nos.setPen(self.caneta_parte("Viga", "no"))
            marca_nos.setZValue(Z_ROTULO - 0.4)        # acima dos pilares (revisor J.14b)
            marca_nos.setData(1, "nos_viga")
            self.cena.addItem(marca_nos)
        # 07/12/2026 (Eng. Rodrigo): o pavimento vizinho (as vigas da cobertura vistas do ático) só em cinza-claro, sem
        # o eixo da viga
        if f.tipo == "Viga" and len(f.eixo) > 1 and self.parte_visivel("Viga", "eixo") and \
                getattr(f, "camada", "ativo") == "ativo":
            eixo = QPainterPath()
            centro = f.eixo_centroide or f.eixo         # J.15a: o eixo desenhado passa no centroide da seção
            eixo.moveTo(*centro[0])
            for p in centro[1:]:
                eixo.lineTo(*p)
            linha = QGraphicsPathItem(eixo)
            linha.setPen(self.caneta_parte("Viga", "eixo"))
            linha.setZValue(Z["Viga"] + 0.5)
            linha.setData(0, f.elemento_id)
            linha.setData(1, "eixo")
            self.cena.addItem(linha)
        if f.contorno_abaixo:                           # variação de seção: a de baixo, atrás, em cinza
            abaixo = QGraphicsPathItem(_aneis(pl.Figura(f.elemento_id, "Pilar", "", (f.contorno_abaixo,))), item)
            abaixo.setFlag(QGraphicsItem.GraphicsItemFlag.ItemStacksBehindParent)
            abaixo.setData(1, "secao_abaixo")
            itens.append(abaixo)
        protendida_visivel = f.protendida and self.hachuras_ligadas and self.parte_visivel("Viga", "protendida")
        # D-1748 (Eng. Rodrigo, 11/12/2026: «no caso da viga protendida com desnível: deixe apenas a hachura da
        # protendida, sem o cinza do desnível»)
        if f.hachura_clara and self.hachuras_ligadas and not (f.tipo == "Viga" and protendida_visivel):
            # padrão do Qt em pixels de tela: o espaçamento não muda com o zoom (como no TQS)
            # pilar com variação de seção: só a parte da seção de cima fora da de baixo; o trecho da de baixo que morre
            # aqui fica cinza sólido, como o pilar que morre (pedido de 11/11/2026 09h07), sem a hachura inclinada
            regiao = _aneis(f).subtracted(_aneis(pl.Figura(f.elemento_id, "Pilar", "", (f.contorno_abaixo,)))) \
                if f.contorno_abaixo else _aneis(f)
            if f.tipo == "Laje" and f.camada == "ativo":
                # D-1620 (Eng. Rodrigo, 10/12/2026, fôrma da Cobertura da OBRA-2: «a hachura deve ir até a face e não
                # até o eixo»): o contorno da laje vai aos eixos das vigas; a hachura do desnível para nas faces das
                # vigas e dos pilares do pavimento
                regiao = regiao.subtracted(self._faces_dos_apoios(regiao.boundingRect()))
            hachura = QGraphicsPathItem(regiao, item)
            hachura.setPen(Qt.PenStyle.NoPen)
            hachura.setBrush(self.pincel_do_desnivel(f) if f.parte_do_desnivel else
                             QBrush(QColor(cores["hachura_clara"]), Qt.BrushStyle.BDiagPattern))
            hachura.setData(1, "hachura_clara")
            itens.append(hachura)
        if f.protendida and self.hachuras_ligadas:
            # 09/12/2026 (Eng. Rodrigo, folha 012 da OBRA-3): a viga protendida com o fundo amarelo e as listras
            # laranja, transparentes (cor, opacidade e padrão das partes «protendida» e «protendida_listras»)
            for parte in ("protendida", "protendida_listras"):
                if not self.parte_visivel("Viga", parte):
                    continue
                p = self.parte("Viga", parte)
                camada_h = QGraphicsPathItem(_aneis(f), item)
                camada_h.setPen(Qt.PenStyle.NoPen)
                camada_h.setBrush(QBrush(QColor(self.fundo_parte("Viga", parte)),
                                         ESTILOS_HACHURA.get(p.hachura_padrao, Qt.BrushStyle.SolidPattern)))
                camada_h.setData(1, parte)
                itens.append(camada_h)
        if f.tipo == "Laje" and f.rampa and self.hachuras_ligadas and self.parte_visivel("Laje", "rampa"):
            # 13/12/2026 (Eng. Rodrigo): a rampa com hachura laranja, 60 % transparente (cor, opacidade e padrão da parte
            # «rampa»), na metade do lado da planta, até a linha de interrupção
            p = self.parte("Laje", "rampa")
            cheio = _caminho_da_rampa(f)
            if f.camada == "ativo":                 # como o desnível (D-1620): a hachura para nas faces das vigas
                cheio = cheio.subtracted(self._faces_dos_apoios(cheio.boundingRect()))
            h_rampa = QGraphicsPathItem(cheio, item)
            h_rampa.setPen(Qt.PenStyle.NoPen)
            # laranja também na plotagem (a pena impressa do nível 30 é preta): a cor ACI da hachura, com a opacidade
            from estructo.desenho import esquema_plotagem as ep_
            cor_r = QColor(ep_.cor_aci(p.hachura_nivel, self.fundo_e_escuro()))
            cor_r.setAlpha(round(255 * (100 - p.hachura_transparencia) / 100))
            h_rampa.setBrush(QBrush(cor_r, ESTILOS_HACHURA.get(p.hachura_padrao, Qt.BrushStyle.SolidPattern)))
            h_rampa.setData(1, "rampa")
            h_rampa.setData(5, "hachura")           # a plotagem mantém a cor e a transparência (_penas_nos_itens)
            itens.append(h_rampa)
        if f.tipo == "Laje" and f.interrupcao and self.parte_visivel("Laje", "rampa_interrupcao"):
            corte = QPainterPath()
            corte.moveTo(*f.interrupcao[0])
            for q in f.interrupcao[1:]:
                corte.lineTo(*q)
            linha_i = QGraphicsPathItem(corte, item)
            linha_i.setPen(self.caneta_parte("Laje", "rampa_interrupcao"))
            linha_i.setBrush(Qt.BrushStyle.NoBrush)
            linha_i.setData(1, "rampa_interrupcao")
            itens.append(linha_i)
        detalhes = _detalhes(f, f.elemento_id in getattr(self, "_pilares_na_fundacao", ()))
        if not detalhes.isEmpty():
            traco = QGraphicsPathItem(detalhes, item)       # filho: acompanha o item e não tem ID (não pega clique)
            traco.setData(1, "detalhe")
            itens.append(traco)
            if f.preenchimento == "hachura":
                # 11/11/2026 19h00: a hachura inclinada não passa por cima da linha de borda do pilar; a borda é
                # traçada de novo, com a caneta do contorno, por cima dela
                borda = QGraphicsPathItem(_aneis(f), item)
                borda.setBrush(Qt.BrushStyle.NoBrush)
                borda.setData(1, "borda_por_cima")
                itens.append(borda)
        if f.tipo == "Pilar" and self.parte_visivel("Pilar", "centro"):
            # ponto do centro (CG) sem dimensão, verde (pedido de 11/11/2026 01h45): um ponto de CAD, do tamanho da
            # caneta em pixels, que não cresce com o zoom; cor, espessura e visibilidade pela parte do esquema
            cx, cy = pg_centroide(f.contornos[0])
            marca_cg = QPainterPath()
            marca_cg.moveTo(cx, cy)
            marca_cg.lineTo(cx + 1e-6, cy)
            ponto = QGraphicsPathItem(marca_cg)
            caneta_cg = self.caneta_parte("Pilar", "centro")
            caneta_cg.setCapStyle(Qt.PenCapStyle.RoundCap)
            caneta_cg.setCosmetic(True)
            caneta_cg.setWidthF(max(self.parte("Pilar", "centro").espessura_px, 1))
            ponto.setPen(caneta_cg)
            ponto.setZValue(Z["Pilar"] + 0.5)
            ponto.setData(1, "centro_pilar")
            self.cena.addItem(ponto)
            itens.append(ponto)
        if f.ponto_fixo is not None and f.camada == "ativo":   # PLA-42/PLA-47: triângulo vermelho no canto fixo
            marca = QGraphicsPathItem(_triangulo_do_canto(f.contornos[0], f.ponto_fixo))
            marca.setPen(QPen(QColor(CORES.vermelho), 0.3))
            marca.setBrush(QBrush(QColor(CORES.vermelho)))
            self._anotacao(marca)                       # tamanho de papel, y para baixo
            marca.setPos(*f.ponto_fixo)
            marca.setZValue(Z_ROTULO)
            marca.setData(1, "ponto_fixo")
            self.cena.addItem(marca)
            itens.append(marca)
        marcas = (*f.apoios, *((t, q, 0.0) for t, q in f.marcas_apoio))
        for tipo, ponto, angulo in (marcas if self.parte_visivel("Viga", "apoio") else ()):
            # J.15b, símbolos menores (pedidos de 11/11/2026 01h45–01h52). 05/12/2026 (thread «LAYOUT E INTERFACE»,
            # «símbolo de apoio de vigas deve ser como no TQS»): a legenda do Modelador Estrutural do TQS (TQS Docs,
            # Modelador Estrutural › Vigas, «Representação dos dados das vigas no Modelador»): ponta livre ou
            # cruzamento simples = círculo; apoio em pilar = círculo com triângulo (hachura sólida, pedido das 22h50), vértice no centro e base
            # abaixo do círculo; recebe viga = retângulo cheio mais comprido que o círculo, ao longo da viga que
            # recebe a carga; cruzamento indefinido = "*" sem círculo (o X do TQS não: Rodrigo manteve o asterisco)
            r = RAIO_APOIO
            simbolo = QPainterPath()
            if tipo != "indefinido":                    # encontro indefinido: só o "*", sem círculo (Rodrigo 22h51)
                simbolo.addEllipse(QPointF(0, 0), r, r)
            marca = QGraphicsPathItem(simbolo)
            marca.setPen(QPen(QColor(cores["apoio_circulo"]), 0.8))
            self._anotacao(marca)
            marca.setPos(*ponto)
            marca.setZValue(Z_ROTULO - 0.5)
            marca.setData(1, "apoio")
            marca.setData(2, tipo)
            dentro = QPainterPath()
            hachurado = tipo in ("pilar", "viga")
            if tipo == "pilar":
                dentro.moveTo(0, 0)
                dentro.lineTo(0.6 * r, 1.15 * r)
                dentro.lineTo(-0.6 * r, 1.15 * r)
                dentro.closeSubpath()
            elif tipo == "viga":
                dentro.addRect(QRectF(-1.3 * r, -0.5 * r, 2.6 * r, r))
            elif tipo == "indefinido":
                for k in range(3):
                    a = math.radians(90 + 60 * k)
                    dentro.moveTo(r * math.cos(a), -r * math.sin(a))
                    dentro.lineTo(-r * math.cos(a), r * math.sin(a))
            if not dentro.isEmpty():
                cheio = QGraphicsPathItem(dentro, marca)
                cheio.setPen(QPen(QColor(cores["apoio"]), 0.6 if hachurado else 0.9))
                if hachurado:                           # preenchimento sólido (Rodrigo 05/12/2026 22h50 Cuiabá)
                    cheio.setBrush(QColor(cores["apoio"]))
                if tipo == "viga":
                    cheio.setRotation(-angulo)          # ao longo da viga que recebe (local com y para baixo)
            self.cena.addItem(marca)
            itens.append(marca)
        for ponto, _angulo, texto in (f.articulacoes if self.parte_visivel("Viga", "apoio") else ()):
            itens += self._simbolo_articulacao(ponto, texto, fonte)
        titulo_visivel = f.tipo not in ("Pilar", "Viga", "Laje", "Muro", "Parede", "Bloco", "Cortina", "Sondagem") or self.parte_visivel(f.tipo, "titulo")
        if f.titulo and f.tipo != "Abertura" and self._texto_no_modelo("nomes") and titulo_visivel:
            # abertura: só o quadro com o X
            self._rotular(f, fonte)
        if f.tipo == "Laje" and f.nivel is not None and not f.sem_contorno and self._texto_no_modelo("nomes"):
            self._marcas_nivel(f, fonte)
        self.itens[f.elemento_id] = itens

    def _simbolo_articulacao(self, ponto, texto: str, fonte: QFont) -> list:
        """AT.1 (D-2290): articulação em trecho na planta, como no Modelador do TQS (doc. 3778: «um símbolo com o valor
        do fator de engastamento»): círculo vazado sobre o eixo, ao lado do apoio, e o fator ao lado (a flexão; as
        outras restrições abaixo de 1 com a inicial). Tamanho de papel, como as marcas de apoio."""
        cor = QColor(CORES.vermelho)
        r = RAIO_APOIO * 0.8
        circulo = QPainterPath()
        circulo.addEllipse(QPointF(0, 0), r, r)
        marca = QGraphicsPathItem(circulo)
        marca.setPen(QPen(cor, 0.8))
        self._anotacao(marca)
        marca.setPos(*ponto)
        marca.setZValue(Z_ROTULO - 0.4)
        marca.setData(1, "articulacao_trecho")
        rotulo = QGraphicsSimpleTextItem(texto, marca)
        f = QFont(fonte)
        f.setPointSizeF(max(fonte.pointSizeF() * 0.55, 1.0))
        rotulo.setFont(f)
        rotulo.setBrush(cor)
        rotulo.setPos(r * 1.3, -r * 2.6)
        rotulo.setData(1, "articulacao_trecho_fator")
        self.cena.addItem(marca)
        return [marca]

    def posicoes_marcas_nivel(self, f: pl.Figura) -> tuple:
        """Onde ficam as marcas de nível da laje (m): as gravadas, ou a automática abaixo do título."""
        if f.marcas_nivel is not None:
            return tuple(f.marcas_nivel)
        if f.pontas_rampa:                                   # VI.10e4: uma no pé e outra no topo, para dentro da rampa
            return f.marcas_da_rampa(pl.altura_no_modelo(pl.LARGURA_NIVEL_LAJE_MM, self.escala_vista))
        x, y = f.posicao_rotulo
        y -= pl.altura_no_modelo(pl.MARCA_NIVEL_ABAIXO_MM, self.escala_vista)
        titulo = self.rotulos.get(f.elemento_id) if f.desnivel is not None else None
        circulo = next((c for c in titulo.childItems() if c.data(1) == "circulo_desnivel"), None) \
            if titulo is not None and titulo.scene() is not None else None
        if circulo is not None:
            # pedido de 11/11/2026 09h22: com DFS (rebaixo), o círculo do desnível fica embaixo do h; a marca automática
            # desce para baixo dele (o texto do nível vai em cima do traço)
            embaixo = circulo.sceneBoundingRect().top()
            y = min(y, embaixo - pl.altura_no_modelo(pl.MARCA_NIVEL_FOLGA_CIRCULO_MM, self.escala_vista))
        # 10/12/2026 (fôrma do Ático da OBRA-3 R02, L401 estreita): a marca que passaria da laje à direita fica
        # centrada no ponto do título
        largura = pl.altura_no_modelo(pl.LARGURA_NIVEL_LAJE_MM, self.escala_vista)
        if f.elemento_id in getattr(self, "_lajes_circulo_ao_lado", ()) and \
                pg_ponto_no_poligono((x + largura, y), f.contornos[0]) == pg_FORA:
            x -= largura / 2
        ponto = pl.marca_acima_no_patamar(f, (x, y), self.figuras, self.escala_vista)
        if ponto != (x, y):
            self.__dict__.setdefault("_patamares_marca_acima", set()).add(f.elemento_id)
        return (ponto,)

    def _marcas_nivel(self, f: pl.Figura, fonte: QFont) -> None:
        """Marca de nível do topo da laje (círculo com cruz, traço e o nível em cima), independente do título
        (pedido de 10/11/2026): escolhe-se, arrasta-se pelo grip e apaga-se sozinha; a laje pode ter várias."""
        cores = self.cores
        fonte_nivel = QFont(fonte)
        fonte_nivel.setPointSizeF(fonte.pointSizeF() * pl.ALTURAS_TEXTO_MM["nivel"] / pl.ALTURA_TEXTO_MM)
        for k, pos in enumerate(self.posicoes_marcas_nivel(f)):
            marca = QGraphicsPathItem()
            marca.setPen(_caneta_1px(cores["nivel"]))   # 22/11/2026: 1 px na tela (Eng. Rodrigo)
            marca.setBrush(Qt.BrushStyle.NoBrush)
            marca.setZValue(Z_ROTULO)
            marca.setData(1, "marca_nivel")
            ident = pl.id_da_marca_nivel(f.elemento_id, k)
            marca.setData(4 if f.camada == "ativo" else 5, ident)
            texto = TextoCad(self._nivel(f.nivel_em(pos, pl.altura_no_modelo(pl.LARGURA_NIVEL_LAJE_MM, self.escala_vista))), marca)
            texto.setFont(fonte_nivel)
            texto.setBrush(QColor(cores["titulo"]))
            texto.setPos(TEXTO_NIVEL_X, -texto.boundingRect().height() - 1)
            texto.setData(1, "nivel")
            marca.setPath(_simbolo_de_nivel(0.0, 0.0, texto.boundingRect().width()))
            self._anotacao(marca, pl.ALTURAS_TEXTO_MM["nivel"], fonte_nivel)
            if f.pontas_rampa:                               # VI.10e4: no sentido da rampa, como o título
                marca.setRotation(-f.angulo_rotulo)
            marca.setPos(*pos)
            self.cena.addItem(marca)
            if f.camada == "ativo":
                self.rotulos[ident] = marca
                self.marcas_nivel_itens[ident] = marca

    def _rotular(self, f: pl.Figura, fonte: QFont) -> None:
        """Título e seção como no TQS: viga "V304 19/60" no início, acima e paralela; pilar "P1" com "25/100" embaixo,
        em azul, ao lado; laje com o título e a espessura no centro."""
        cores = self.cores
        grande = QFont(fonte)
        grande.setPointSizeF(fonte.pointSizeF() * pl.ALTURAS_TEXTO_MM["titulo"] / pl.ALTURA_TEXTO_MM)
        dupla = f.tipo in ("Viga", "Pilar", "Laje", "Muro", "Parede", "Bloco", "Cortina", "Sondagem")
        titulo = TextoCad(f.titulo if dupla else f.rotulo)
        titulo.setFont(grande if dupla else fonte)
        titulo.setBrush(QColor(cores[f"titulo.{f.tipo}"] if dupla else cores["texto"]))
        titulo.setZValue(Z_ROTULO)
        lt, at = titulo.boundingRect().width(), titulo.boundingRect().height()
        largura = lt
        dim = sup = None
        if dupla and f.dimensao:
            dim = TextoCad(f.dimensao, titulo)
            dim.setVisible(self._texto_no_modelo("secoes") and self.parte_visivel(f.tipo, "dimensao"))
            # "Seções junto do título" do modelo (10/11/2026) e a parte "dimensão" do esquema (J.14b)
            dim.setFont(fonte)
            dim.setBrush(QColor(cores[f"dimensao.{f.tipo}"]))
            ld, ad = dim.boundingRect().width(), dim.boundingRect().height()
            if f.tipo in ("Viga", "Muro", "Parede", "Cortina"):   # P.6c2, PS.3b: o muro (e a cortina) como a viga
                dim.setPos(lt + 5, at - ad - 1)          # na mesma linha, menor, alinhado embaixo
                largura = lt + 5 + ld
                if f.desnivel is not None:              # desnível no círculo, depois da seção
                    largura += 4 + self._circulo_desnivel(titulo, f.desnivel, fonte, largura + 4, at - ad / 2 - 1)
            else:
                dim.setPos(0, at - 2)                    # na linha de baixo
                if f.dimensao_superior:                 # variação de seção: a de cima numa terceira linha
                    sup = TextoCad(f.dimensao_superior, titulo)   # acompanha a dimensão
                    sup.setFont(fonte)
                    sup.setBrush(QColor(cores["dim_pilar"] if f.tipo == "Pilar" else cores[f"dimensao.{f.tipo}"]))
                    sup.setPos(0, at - 2 + ad)
                    sup.setData(1, "rotulo")
                    sup.setVisible(dim.isVisible())
            dim.setData(1, "rotulo")
            dim.setData(6, QPointF(dim.pos()))           # lugar automático (grip da dimensão e Ctrl)
            if sup is not None:
                sup.setData(6, QPointF(sup.pos()))
            y = at - 2 + ad
            if f.tipo == "Laje" and f.desnivel is not None:     # desnível no círculo, embaixo do h
                y += 4 + self._circulo_desnivel(titulo, f.desnivel, fonte, 0.0, y + 4 + (ad / 2 + 3))
            if f.nivel is not None and f.tipo != "Laje":   # laje: marcas de nível próprias (10/11/2026)
                y += 10
                cx = lt / 2                             # centrado sob o título (Eng. Rodrigo, 09/11/2026)
                texto_nivel = TextoCad(self._nivel(f.nivel), titulo)
                fonte_nivel = QFont(fonte)
                fonte_nivel.setPointSizeF(fonte.pointSizeF() * pl.ALTURAS_TEXTO_MM["nivel"] / pl.ALTURA_TEXTO_MM)
                texto_nivel.setFont(fonte_nivel)
                texto_nivel.setBrush(QColor(cores["titulo"]))
                texto_nivel.setPos(cx + TEXTO_NIVEL_X, y - texto_nivel.boundingRect().height() - 1)
                marca = QGraphicsPathItem(_simbolo_de_nivel(cx, y, texto_nivel.boundingRect().width()), titulo)
                marca.setPen(_caneta_1px(cores["nivel"]))   # 22/11/2026: 1 px na tela (Eng. Rodrigo)
                marca.setData(1, "simbolo_nivel")
                texto_nivel.setData(1, "nivel")
        if f.tipo in ("Viga", "Muro", "Parede", "Cortina"):
            dx = 0.0 if f.ancora_rotulo == "inicio" else -largura
            # linha de base a FOLGA_TITULO_VIGA da face (pedido de 11/11/2026 02h40: mais perto da face; era a caixa
            # inteira, com a descida da fonte, 2 unidades acima)
            dy = -QFontMetricsF(titulo.font()).ascent() - FOLGA_TITULO_VIGA
        elif f.tipo in ("Pilar", "Bloco", "Sondagem"):
            dx, dy = 1.0, 0.5      # abaixo e à direita, junto do vértice (J.15c, pedido de 11/11 01h45; Q.2b2 bloco)
        elif f.tipo == "Laje":
            dx, dy = -lt / 2, -at
        else:
            dx, dy = -lt / 2, -at / 2
        # a tela tem y para baixo: o ângulo do modelo vira o oposto (no QTransform a última operação escrita é a
        # primeira aplicada ao ponto: primeiro desloca, depois gira em volta do ponto do rótulo)
        titulo.setTransform(QTransform().rotate(-f.angulo_rotulo).translate(dx, dy))
        k = self._anotacao(titulo, pl.ALTURAS_TEXTO_MM["titulo"] if dupla else pl.ALTURA_TEXTO_MM, titulo.font())
        for filho in titulo.childItems():           # seção, nível e desnível na altura de papel de cada um
            if isinstance(filho, QGraphicsSimpleTextItem):
                alvo = pl.ALTURAS_TEXTO_MM["nivel"] if filho.data(1) == "nivel" else pl.ALTURA_TEXTO_MM
                filho.setScale(pl.altura_no_modelo(alvo, self.escala_vista) / (QFontMetricsF(filho.font()).capHeight() * k))
        if self.modo_plotagem:     # 21/11/2026 23h: títulos 0,3 mm e dimensões 0,2 mm no papel
            titulo.espessura_papel = (ESPESSURA_TITULO_MM, pl.ALTURAS_TEXTO_MM["titulo"] if dupla else pl.ALTURA_TEXTO_MM)
            for filho in (dim, sup):
                if filho is not None:
                    filho.espessura_papel = (ESPESSURA_DIMENSAO_MM, pl.ALTURA_TEXTO_MM)
        titulo.setPos(*f.posicao_rotulo)
        if f.tipo == "Laje" and f.desnivel is not None and f.nivel is not None and f.marcas_nivel is None:
            self._circulo_da_laje_ao_lado(f, titulo, lt, at)
        if f.tipo == "Viga" and dim is not None and self.modo_plotagem and f.deslocamento_dimensao is None \
                and not f.titulo_movido:
            self._secao_da_viga_do_outro_lado(f, titulo, dim, lt, largura, k)
        titulo.setData(1, "rotulo")
        titulo.setData(3, f.angulo_rotulo)
        if dim is not None and f.deslocamento_dimensao is not None:   # dimensão levada pelo grip dela (10/11/2026)
            self._colocar_dimensao(titulo, dim, sup, pl.deslocamento_na_escala(f.deslocamento_dimensao,
                                                                                self.escala_vista))
        if (f.sem_contorno or f.titulo_sobre_vazio) and f.camada == "ativo":   # J.3c, J.15p (C-08): título vermelho
            for parte in (titulo, *titulo.childItems()):
                if isinstance(parte, QGraphicsSimpleTextItem):
                    parte.setBrush(QColor(CORES.vermelho))
        if f.camada == "ativo":                         # o clique (e os dois cliques) no título escolhe o elemento
            titulo.setData(4, f.elemento_id)
        self.cena.addItem(titulo)
        self._linha_de_chamada(f, titulo)
        for pos, ang, anc, texto, desnivel, abaixo in f.dimensoes_trecho:   # T.1b (D-411): seção do trecho
            dim_t = TextoCad(texto)
            dim_t.setFont(fonte)
            dim_t.setBrush(QColor(cores[f"dimensao.{f.tipo}"]))
            dim_t.setZValue(Z_ROTULO)
            dim_t.setVisible(self._texto_no_modelo("secoes") and self.parte_visivel(f.tipo, "dimensao"))
            largura_t = dim_t.boundingRect().width()
            if desnivel is not None:                    # D-798: desnível do trecho no círculo, depois da seção
                altura_t = dim_t.boundingRect().height()
                largura_t += 4 + self._circulo_desnivel(dim_t, desnivel, fonte, largura_t + 4, altura_t / 2)
            dx_t = 0.0 if anc == "inicio" else -largura_t
            # D-798: no trecho do título, sob a face de baixo (o texto desce a partir da face)
            dy_t = FOLGA_TITULO_VIGA if abaixo else -QFontMetricsF(fonte).ascent() - FOLGA_TITULO_VIGA
            dim_t.setTransform(QTransform().rotate(-ang).translate(dx_t, dy_t))
            self._anotacao(dim_t, pl.ALTURA_TEXTO_MM, fonte)
            if self.modo_plotagem:
                dim_t.espessura_papel = (ESPESSURA_DIMENSAO_MM, pl.ALTURA_TEXTO_MM)
            dim_t.setPos(*pos)
            dim_t.setData(1, "rotulo")
            if f.camada == "ativo":                     # 13/12/2026: o clique na seção do vão escolhe o trecho
                dim_t.setData(11, f.elemento_id)
            self.cena.addItem(dim_t)
        if f.camada == "ativo":
            self.rotulos[f.elemento_id] = titulo
            if dim is not None:
                self.rotulos_dim[f.elemento_id] = (dim, sup)
            self.partes_rotulo[f.elemento_id] = [(parte, parte.brush()) for parte in (titulo, *titulo.childItems())
                                                 if isinstance(parte, QGraphicsSimpleTextItem)]

    def _secao_da_viga_do_outro_lado(self, f: pl.Figura, titulo, dim, lt: float, largura: float, k: float) -> None:
        """Título de viga que não cabe no trecho livre (`pl.rotulo_da_viga_cabe`; OBRA-3 R02, fôrma do Ático,
        10/12/2026: V403/V404 de 1,23 m entre pilares): o nome fica onde está e a seção, com o círculo do desnível
        depois dela, vai para o outro lado da viga, começando sob o nome, como o TQS na entrega (029). Só na
        plotagem; a dimensão levada pelo grip fica onde o engenheiro pôs."""
        pilares = [x for x in self.figuras if x.tipo == "Pilar" and x.camada == "ativo" and x.contornos]
        self._viga_da_secao = f.elemento_id
        inicio = 0.0 if f.ancora_rotulo == "inicio" else -largura * k
        cabe, larg_viga = pl.rotulo_da_viga_cabe(f, pilares, inicio, largura * k)
        if cabe or larg_viga <= 0.0:
            return
        sobe = QFontMetricsF(titulo.font()).ascent() + FOLGA_TITULO_VIGA     # da face de cima até o topo do texto
        y_face_baixo = sobe + larg_viga / k                                    # a outra face, no texto do título
        x = 0.0                                          # sob o começo do nome (o texto começa em 0 nas duas âncoras)
        circulo = [p for p in titulo.childItems() if p.data(1) in ("desnivel", "circulo_desnivel")]
        todas = [dim] + circulo
        originais = [QPointF(p.pos()) for p in todas]
        pilares_ativos = pilares
        ang = math.radians(f.angulo_rotulo or 0.0)
        u = (math.cos(ang), math.sin(ang))
        x0m, y0m = f.posicao_rotulo

        def canto(partes) -> QPointF:                    # canto de cima à esquerda do grupo, no texto do título
            r = partes[0].mapRectToParent(partes[0].boundingRect())
            for parte in partes[1:]:
                r = r.united(parte.mapRectToParent(parte.boundingRect()))
            return r.topLeft()

        def caixa(partes) -> tuple:
            r = partes[0].sceneBoundingRect()
            for parte in partes[1:]:
                r = r.united(parte.sceneBoundingRect())
            return (r.left(), r.top(), r.right(), r.bottom())

        def no_trecho(c) -> bool:                       # o grupo inteiro dentro do trecho livre da viga
            ts = [(px - x0m) * u[0] + (py - y0m) * u[1] for px in (c[0], c[2]) for py in (c[1], c[3])]
            return pl.rotulo_da_viga_cabe(f, pilares_ativos, min(ts), max(ts) - min(ts))[0]

        # a cada 1 mm de papel ao longo da viga: sem pilar, título de pilar ou de laje nem outra seção já posta
        passo = pl.altura_no_modelo(1.0, self.escala_vista) / k
        obstaculos = self._obstaculos_da_secao()

        # a seção levada não aumenta a planta (o encarte do Hall na folha do Superior já tem o lugar dele): fica a
        # até `pl.MARGEM_SECAO_FORA_MM` de papel da estrutura
        m = pl.altura_no_modelo(pl.MARGEM_SECAO_FORA_MM, self.escala_vista)
        estrutura = [pl._caixa_de(x.contornos) for x in self.figuras
                     if x.camada == "ativo" and x.contornos and x.tipo in ("Viga", "Pilar", "Laje")]
        limite = (min(c[0] for c in estrutura) - m, min(c[1] for c in estrutura) - m,
                  max(c[2] for c in estrutura) + m, max(c[3] for c in estrutura) + m) if estrutura else None

        cv, mv = pl._caixa_de(f.contornos), pl.altura_no_modelo(pl.FOLGA_CIRCULO_FORA_MM, self.escala_vista)
        perto_da_viga = (cv[0] - mv, cv[1] - mv, cv[2] + mv, cv[3] + mv)

        def dentro_da_planta(c) -> bool:
            return limite is None or (c[0] >= limite[0] and c[1] >= limite[1] and c[2] <= limite[2]
                                      and c[3] <= limite[3])

        def tentar(partes, x_ini: float, y: float, preso: bool = True, sentido: float = 1.0) -> bool:
            if not partes:
                return True
            # fora do trecho, o círculo fica perto da viga: até `pl.ALCANCE_CIRCULO_FORA_MM` (a V101 do Superior o
            # levava para junto do P104)
            for n in range(int(pl.ALCANCE_AFASTAR_LAJE_MM if preso else pl.ALCANCE_CIRCULO_FORA_MM)):
                delta = QPointF(x_ini + sentido * n * passo, y) - canto(partes)
                for parte in partes:
                    parte.setPos(parte.pos() + delta)
                c = caixa(partes)
                if preso and not no_trecho(c):
                    if n:
                        return False
                    continue
                if not any(pl._tocam(c, o) for o in obstaculos) and dentro_da_planta(c) \
                        and (preso or pl._tocam(c, perto_da_viga)):
                    obstaculos.append(c)
                    self.__dict__.setdefault("_secoes_postas", []).append(c)
                    return True
            return False

        y_baixo = y_face_baixo + FOLGA_TITULO_VIGA
        y_titulo = canto(circulo).y() if circulo else 0.0
        if not tentar(todas, x, y_baixo):
            # a seção e o círculo juntos não cabem (V403 entre os títulos do P11 e do P12): a seção embaixo e o círculo
            # no primeiro lugar livre, embaixo depois dela ou em cima depois do nome, como a entrega
            desceu = tentar([dim], x, y_baixo)
            if not desceu:
                # vão curto entre os títulos dos pilares (V404 do Ático, entre P14 e P15): a seção desce com só
                # `pl.FOLGA_TITULO_PILAR_SECAO_CURTA_MM` de papel dos títulos dos pilares
                obstaculos[:] = self._obstaculos_da_secao(pl.FOLGA_TITULO_PILAR_SECAO_CURTA_MM)
                desceu = tentar([dim], x, y_baixo)
            if not desceu:
                for parte, pos in zip(todas, originais):
                    parte.setPos(pos)
            if circulo:
                r = circulo[0].mapRectToParent(circulo[0].boundingRect())
                fim_dim = canto([dim]).x() + dim.mapRectToParent(dim.boundingRect()).width() + 4
                if desceu:
                    posto = (tentar(circulo, x, y_baixo) or tentar(circulo, lt + 4, y_titulo)
                             or tentar(circulo, fim_dim, y_baixo, preso=False)
                             or tentar(circulo, lt + 4, y_titulo, preso=False))
                else:
                    posto = False
                # sem lugar depois: o círculo, que passava do trecho, vai para antes do nome, do mesmo lado (V406)
                if not posto:
                    for parte, pos in zip(circulo, originais[1:]):
                        parte.setPos(pos)
                    if not tentar(circulo, -r.width() - 4, y_titulo, preso=False, sentido=-1.0):
                        for parte, pos in zip(circulo, originais[1:]):
                            parte.setPos(pos)
            if not desceu:
                return
        dim.setData(6, QPointF(dim.pos()))

    def _obstaculos_da_secao(self, folga_pilar_mm: float = 2.0) -> list:
        """Caixas (m) que a seção levada para o outro lado da viga não pode tocar; os títulos dos pilares com
        `folga_pilar_mm` de papel dos lados."""
        k = pl.altura_no_modelo(1.0, self.escala_vista)
        saida = list(getattr(self, "_secoes_postas", []))
        for x in self.figuras:
            if x.camada != "ativo" or not x.contornos:
                continue
            if x.tipo == "Pilar":
                saida.append(pl._caixa_de(x.contornos))
                if x.titulo:          # com 2 mm de papel dos lados: a seção não lê como a do pilar (023, V303/P102)
                    c = pl._caixa_titulo_pilar(x, x.posicao_rotulo, k)
                    saida.append((c[0] - folga_pilar_mm * k, c[1], c[2] + folga_pilar_mm * k, c[3]))
            elif x.tipo == "Laje" and x.titulo and not x.sem_contorno:
                saida.append(pl.caixa_titulo_laje(x, x.posicao_rotulo, k))
            elif x.tipo == "Viga" and x.titulo and x.elemento_id != getattr(self, "_viga_da_secao", None):
                saida.append(pl._caixa_titulo_viga(x, k))      # V308 × V319 da Cobertura (023)
                rotulo = self.rotulos.get(x.elemento_id)
                if rotulo is not None:        # seção e círculo já postos de outra viga (V408 × círculo da V404)
                    for parte in filhos_desenhados(rotulo):     # IU.F138: sem o filho que pinta o texto
                        r = parte.sceneBoundingRect()
                        saida.append((r.left(), r.top(), r.right(), r.bottom()))
        return saida

    def _circulo_da_laje_ao_lado(self, f: pl.Figura, titulo, lt: float, at: float) -> None:
        """Laje pequena com desnível (OBRA-3 R02, fôrma do Ático, 10/12/2026: L401 de 1,64 m com −150): o círculo
        embaixo do h e a marca de nível automática embaixo dele saíam da laje e caíam sobre a viga de baixo. Quando a
        marca não cabe dentro da laje, o círculo vai à direita do nome, como na entrega do TQS, e a marca sobe para
        logo abaixo do título (`posicoes_marcas_nivel`)."""
        partes = [c for c in titulo.childItems() if c.data(1) in ("circulo_desnivel", "desnivel")]
        circulo = next((c for c in partes if c.data(1) == "circulo_desnivel"), None)
        if circulo is None or not f.contornos:
            return
        k = pl.altura_no_modelo(1.0, self.escala_vista)            # 1 mm de papel no modelo
        x, _y = f.posicao_rotulo
        marca = min(f.posicao_rotulo[1] - pl.MARCA_NIVEL_ABAIXO_MM * k,
                    circulo.sceneBoundingRect().top() - pl.MARCA_NIVEL_FOLGA_CIRCULO_MM * k)
        if pl.cabe_abaixo_na_laje(f.contornos[0], (x, marca), pl.ALTURA_SIMBOLO_NIVEL_MM * k):
            return
        self.__dict__.setdefault("_lajes_circulo_ao_lado", set()).add(f.elemento_id)
        caixa = circulo.boundingRect()
        alvo = QPointF(lt + 4 + caixa.width() / 2, at / 2)       # à direita do nome, na altura do meio dele
        delta = alvo - caixa.center()
        for parte in partes:
            parte.setPos(parte.pos() + delta)

    def campo_do_titulo(self, ident: str) -> str:
        """Campo do modelo que o grip do título grava: o da figura (21/11/2026 23h37, o do nascimento na fundação)."""
        f = next((x for x in self.figuras if x.elemento_id == ident and x.camada == "ativo"), None)
        return getattr(f, "campo_titulo", "deslocamento_titulo") if f is not None else "deslocamento_titulo"

    def _apoios_perto(self, caixa: QRectF) -> tuple:
        """As figuras das vigas e dos pilares do pavimento ativo cuja caixa toca `caixa` (com 1 cm de folga), na ordem
        das figuras. As caixas ficam guardadas para a lista de figuras desenhada."""
        guardadas = getattr(self, "_caixas_apoios", None)
        if guardadas is None or guardadas[0] is not self.figuras:
            # IU.F123: a caixa de cada figura (imutável) guardada pelo objeto entre um redesenho e outro
            antes = getattr(self, "_caixas_dos_apoios", None) or {}
            agora = {}
            lista = []
            for f in pl.figuras_ativas(self.figuras, ("Viga", "Pilar")):
                if f.contornos:
                    g = antes.get(id(f))
                    if g is None or g[0] is not f:
                        g = (f, _aneis(f).boundingRect())
                    agora[id(f)] = g
                    lista.append(g)
            self._caixas_dos_apoios = agora
            guardadas = self._caixas_apoios = (self.figuras, lista)
        c = caixa.adjusted(-0.01, -0.01, 0.01, 0.01)
        return tuple(f for f, r in guardadas[1] if r.intersects(c))

    def _faces_dos_apoios(self, caixa: QRectF) -> QPainterPath:
        """D-1620: as seções das vigas e dos pilares do pavimento ativo perto de `caixa`, juntas, para tirar da hachura
        das lajes. IU.F93 (14/12/2026): só as perto (`_apoios_perto`); a união de todas as faces da planta custava a
        cada laje com hachura refeita e fazia toda laje com hachura ser refeita a cada apoio mexido."""
        caminho = QPainterPath()
        caminho.setFillRule(Qt.FillRule.WindingFill)
        for f in self._apoios_perto(caixa):
            caminho.addPath(_aneis(f))
        return caminho.simplified()

    def arranjo_na_fundacao(self) -> dict[str, tuple[float, float]]:
        """Ctrl+P (pedidos de 21/11/2026 23h29 e 23h37): o título e a dimensão do pilar que nasce na sapata ou no bloco
        vão para logo abaixo do rótulo da fundação, alinhados à esquerda com ele (folga de `FOLGA_ROTULO_PILAR_MM`).
        Devolve {pilar: deslocamento_titulo_nascimento} só dos pilares ainda sem ele (o arranjo gravado e o que o grip
        ajustou ficam); a janela grava no modelo e o arranjo vale também no modelador."""
        novos: dict[str, tuple[float, float]] = {}
        for pilar, (el, delta) in self._deltas_na_fundacao().items():
            atual = el.deslocamento_titulo or (0.0, 0.0)
            novos[pilar] = (float(atual[0] + delta.x()), float(atual[1] + delta.y()))
        return novos

    def arranjar_fundacao_na_folha(self) -> None:
        """D-1549 (Eng. Rodrigo, 10/12/2026, locação da OBRA-1: «Alinhe os títulos de pilares com os títulos de
        blocos», «O ctrl + p no modelador já faz esse alinhamento»): a planta da folha, feita fora da tela, leva o mesmo
        arranjo do Ctrl+P (`arranjo_na_fundacao`) nos pilares que ainda não o têm gravado; só os textos da cena se
        movem, o modelo não muda."""
        for pilar, (_el, delta) in self._deltas_na_fundacao().items():
            item = self.rotulos[pilar]
            item.setPos(item.pos() + delta)

    def _deltas_na_fundacao(self) -> dict:
        """{pilar: (elemento, deslocamento na cena)} do arranjo do Ctrl+P, só dos pilares sem
        `deslocamento_titulo_nascimento`."""
        novos: dict = {}
        if self.edificio is None:
            return novos
        pilares_ed = {p.id: p for p in self.edificio.pilares}
        def visivel(t):                               # das maiúsculas da 1ª linha à base da última (sem folgas)
            m = QFontMetricsF(t.font())
            n = t.text().count("\n")
            r = QRectF(0.0, m.ascent() - m.capHeight(), t.boundingRect().width(), m.capHeight() + n * m.height())
            return t.mapRectToScene(r)

        def caixa(item):
            r = visivel(item)
            for filho in item.childItems():
                if isinstance(filho, QGraphicsSimpleTextItem) and filho.isVisible() and filho.text():
                    r = r.united(visivel(filho))
            return r
        folga = pl.altura_no_modelo(FOLGA_ROTULO_PILAR_MM, self.escala_vista)
        por_fundacao: dict[str, list] = {}
        for pilar, fundacao in pl.fundacao_de_cada_pilar(self.figuras).items():
            if pilar in self.rotulos and fundacao in self.rotulos:
                por_fundacao.setdefault(fundacao, []).append(pilar)
        for fundacao, pilares in por_fundacao.items():
            base = caixa(self.rotulos[fundacao])
            topo = base.top() - folga                 # y do modelo para cima: o «de baixo» é o menor y
            for pilar in sorted(pilares, key=lambda i: -caixa(self.rotulos[i]).center().y()):
                item = self.rotulos[pilar]
                c = caixa(item)
                delta = QPointF(base.left() - c.left(), topo - c.bottom())
                topo = c.translated(delta).top() - folga
                el = pilares_ed.get(pilar)
                if el is None or el.deslocamento_titulo_nascimento is not None:
                    continue                          # já arranjado (ou ajustado pelo grip): fica
                novos[pilar] = (el, delta)
        return novos

    @staticmethod
    def _colocar_dimensao(titulo, dim, sup, deslocamento) -> None:
        """Leva a dimensão (e a linha de cima da variação de seção) ao lugar automático mais o deslocamento (m, no
        modelo). A dimensão é filha do título: mover o título a leva junto."""
        auto = dim.data(6)                                # lugar automático (no título), gravado no _rotular
        alvo = titulo.mapFromScene(titulo.mapToScene(auto) + QPointF(*deslocamento))
        delta = alvo - auto
        dim.setPos(auto + delta)
        if sup is not None:
            sup.setPos(sup.data(6) + delta)
        for parte in titulo.childItems():               # o círculo do desnível fica junto da seção (revisão, 10/11)
            if parte.data(1) in ("desnivel", "circulo_desnivel"):
                if parte.data(6) is None:
                    parte.setData(6, QPointF(parte.pos()))
                parte.setPos(parte.data(6) + delta)


    def _linha_de_chamada(self, f: pl.Figura, titulo=None) -> None:
        """PLA-37: título levado para longe do elemento ganha linha de chamada com seta no elemento."""
        seg = pl.linha_de_chamada(f, pl.altura_no_modelo(pl.DISTANCIA_CHAMADA_MM, self.escala_vista))
        if seg is None:
            return
        (x0, y0), (x1, y1) = seg
        sublinhado = self._sublinhado_do_titulo(titulo)
        if sublinhado is not None:
            # pedido de 10/11/2026: a linha fica sob o título (primeira linha) e a chamada sai da ponta dele que fica
            # mais perto do elemento
            a, b = sublinhado
            pa, pb = pl.ponto_mais_perto_do_contorno(f, a), pl.ponto_mais_perto_do_contorno(f, b)
            (x0, y0), (x1, y1) = (a, pa) if math.dist(a, pa) <= math.dist(b, pb) else (b, pb)
            # ponta do sublinhado dentro do elemento: o título encosta nele e não leva chamada (revisão m6)
            if any(pg_ponto_no_poligono((x0, y0), c) != pg_FORA for c in f.contornos):
                return
        linha = self._itens_da_chamada((x0, y0), (x1, y1), sublinhado, QColor(self.cores["titulo"]))
        if linha is not None:
            linha.setData(2, f.elemento_id)
            self.cena.addItem(linha)

    def _itens_da_chamada(self, de, ate, sublinhado, cor: QColor):
        """A linha de chamada de `de` até `ate` (m), com a seta vazada na ponta (item filho) e o traço sob o título; None sem comprimento."""
        (x0, y0), (x1, y1) = de, ate
        comp = math.hypot(x1 - x0, y1 - y0)
        if comp <= 1e-9:
            return None
        seta = min(pl.altura_no_modelo(pl.SETA_CHAMADA_MM, self.escala_vista), comp)
        ux, uy = (x1 - x0) / comp, (y1 - y0) / comp
        bx, by = x1 - ux * seta, y1 - uy * seta              # base da seta, com meia largura de seta/3
        caminho = QPainterPath(QPointF(x0, y0))
        caminho.lineTo(bx, by)
        if sublinhado is not None:
            caminho.moveTo(*sublinhado[0])
            caminho.lineTo(*sublinhado[1])
        ponta = QPainterPath(QPointF(x1, y1))
        ponta.lineTo(bx - uy * seta / 3, by + ux * seta / 3)
        ponta.lineTo(bx + uy * seta / 3, by - ux * seta / 3)
        ponta.closeSubpath()
        caneta = QPen(cor, 1.0)
        caneta.setCosmetic(True)
        linha = QGraphicsPathItem(caminho)
        linha.setPen(caneta)
        cabeca = QGraphicsPathItem(ponta, linha)
        cabeca.setPen(caneta)
        cabeca.setBrush(Qt.BrushStyle.NoBrush)           # seta vazada (pedido de 10/11/2026)
        cabeca.setData(1, "seta_chamada")
        linha.setZValue(Z_ROTULO)
        linha.setData(1, "chamada")
        return linha

    @staticmethod
    def _sublinhado_do_titulo(titulo):
        """Pontas (m) da linha sob a primeira linha do título (o nome, sem a seção), no ângulo do título; None se o
        título não está desenhado."""
        if titulo is None or titulo.scene() is None:
            return None
        r = titulo.boundingRect()
        a, b = titulo.mapToScene(QPointF(r.left(), r.bottom())), titulo.mapToScene(QPointF(r.right(), r.bottom()))
        return (a.x(), a.y()), (b.x(), b.y())

    # --- mapa do aproveitamento (R.12) ---------------------------------------------------------------
    _versao_do_mapa = 0
    mapa = None                      # função pavimento → {elemento: #RRGGBB}; None = desligado

    def definir_mapa(self, mapa) -> None:
        """R.12: pinta os elementos do pavimento pelas cores do mapa (só na tela: a plotagem não muda)."""
        if mapa is self.mapa:
            return
        self.mapa = mapa
        self._versao_do_mapa += 1
        self.invalidar_cenas()                       # as cenas guardadas têm as cores de antes
        if getattr(self, "itens", None):
            self._estilo_selecao()

    def _cores_do_mapa(self) -> dict:
        if self.mapa is None or self.modo_plotagem or self.pavimento_ativo is None:
            return SEM_MAPA
        return self.mapa(self.pavimento_ativo)

    def _neutro_do_mapa(self) -> QColor:
        fundo = self.fundo_pintado()
        return _misturar(fundo, QColor("#FFFFFF" if fundo.lightnessF() < 0.5 else "#000000"), 0.7)

    def _pintar_do_mapa(self, item, tipo: str, cor) -> None:
        """`cor`: "#RRGGBB" ou, no elemento com trechos em lotes diferentes (AS.8c), ((caixa em m, cor) de cada um)."""
        if not isinstance(cor, str):
            if len(cor) > 1:
                item.setBrush(QBrush(self._em_faixas(cor)))
                return
            cor = cor[0][1]
            if not cor:                              # a classe dele está desligada
                return
        cheio = QColor(cor)
        if tipo in ("Pilar", "Viga"):                # opacos: o pilar esconde as linhas das vigas que chegam nele
            cheio = _misturar(self.fundo_pintado(), cheio, 0.9 if tipo == "Pilar" else 0.65)
        else:
            cheio.setAlpha(100)
        item.setBrush(QBrush(cheio))

    def _em_faixas(self, trechos) -> QLinearGradient:
        """Cada vão da viga na cor dele, com a troca no meio do apoio."""
        meios = [QPointF((c[0] + c[3]) / 2, (c[1] + c[4]) / 2) for c, _cor in trechos]
        saida, d = QLinearGradient(meios[0], meios[-1]), meios[-1] - meios[0]
        n = QPointF.dotProduct(d, d) or 1.0
        em = [(QPointF.dotProduct(m - meios[0], d) / n, (abs(d.x()) * (c[3] - c[0]) + abs(d.y()) * (c[4] - c[1])) / 2 / n) for m, (c, _cor) in zip(meios, trechos)]
        trocas = [min(1.0, max(0.0, (a + b + u - v) / 2)) for (a, b), (u, v) in zip(em, em[1:])]
        fundo = self.fundo_pintado()
        for (_c, cor), a, b in zip(trechos, (0.0, *(t + 1e-6 for t in trocas)), (*trocas, 1.0)):
            cheio = _misturar(fundo, QColor(cor), 0.65) if cor else QColor(Qt.GlobalColor.transparent)
            saida.setColorAt(min(1.0, a), cheio)
            saida.setColorAt(b, cheio)
        return saida

    def _assinatura_do_estilo(self) -> tuple:
        """O que, além da seleção, decide o estilo dos itens: os próprios itens (refeitos a cada redesenho), cores,
        estado e modo de plotagem e o zoom (o tracejado na tela é em pixels)."""
        return (id(self.figuras), id(getattr(self, "itens", None)), id(getattr(self, "itens_desenho", None)),
                id(getattr(self, "itens_corte", None)), id(getattr(self, "partes_rotulo", None)),
                id(getattr(self, "marcas_nivel_itens", None)),
                tuple(sorted((k, repr(c)) for k, c in self.cores.items())), self.estado_plotagem,
                self.modo_plotagem, getattr(self, "_escala", None), getattr(self, "escala_vista", None),
                self._versao_do_mapa)

    def _estilo_selecao(self, somente: frozenset | None = None) -> None:
        """Pinta cada item pela seleção. I11 (fluidez, 11/12/2026: 0,28 s por clique na OBRA-7, ~6 mil itens): com
        `somente` (os ids que entraram ou saíram da seleção), só os itens deles, e só se nada mais mudou desde a
        última pintura inteira (`_assinatura_do_estilo`) e fora da plotagem (as penas passam por todos os itens);
        senão pinta tudo, como antes. O estilo de cada item depende só de ele estar ou não na seleção."""
        esgotar(self._estilo_selecao_em_passos(somente))

    def _cubetas_em_dia(self) -> None:
        """IU.F131: as lajes com cubetas marcadas se juntam de novo (na plotagem, nada se junta)."""
        cena = self.cena
        est = getattr(cena, "cubetas", None)
        if est is None or not (est.sujas or self.modo_plotagem):
            return
        cubetas_juntas.em_dia(cena, not self.modo_plotagem, self._indice_das_figuras_do_estilo(self.figuras),
                              abs(getattr(self, "_escala", 0.0)) or None)

    def _aplicar_escala(self, escala: float) -> None:
        super()._aplicar_escala(escala)
        self._por_a_cota_direta()
        # IU.F131: com o zoom longe, as lajes em que cubetas vizinhas dividiriam pixel se soltam (e se juntam de volta)
        if cubetas_juntas.na_escala(getattr(self, "cena", None), abs(self._escala)):
            self._cubetas_em_dia()

    def _ordem_das_chaves(self, dicionario: dict) -> dict:
        """IU.F121: posição de cada chave no dicionário, guardada enquanto ele for o mesmo objeto com o mesmo tamanho
        (os dicionários da vista são trocados a cada redesenho; dentro de um, só crescem)."""
        guardadas = getattr(self, "_ordens_guardadas", None)
        if guardadas is None:
            guardadas = self._ordens_guardadas = {}
        achada = guardadas.get(id(dicionario))
        if achada is None or achada[0] is not dicionario or achada[1] != len(dicionario):
            achada = (dicionario, len(dicionario), {k: i for i, k in enumerate(dicionario)})
            if len(guardadas) > 16:
                guardadas.clear()
            guardadas[id(dicionario)] = achada
        return achada[2]

    def _figuras_do_estilo(self, somente: frozenset | None):
        """IU.F121: as figuras do ativo a pintar, na ordem da planta: todas sem `somente`; com ele, só as dos ids dele
        (pelo índice id → posições, guardado para a lista de figuras da vez)."""
        figuras = self.figuras
        if somente is None or len(somente) * 4 >= len(figuras):
            return figuras
        if not somente:
            return ()
        indice = self._indice_das_figuras_do_estilo(figuras)
        return [figuras[i] for i in sorted(i for k in somente for i in indice.get(k, ()))]

    def _indice_das_figuras_do_estilo(self, figuras: list) -> dict:
        """IU.F121: id do elemento → posições das figuras do ativo dele, guardado para a lista de figuras da vez
        (IU.F126: feito antes, na volta das contas da 2ª etapa, `_preparar_contas`)."""
        guardado = getattr(self, "_indice_do_estilo", None)
        if guardado is None or guardado[0] is not figuras or guardado[1] != len(figuras):
            indice: dict = {}
            for i, f in enumerate(figuras):
                if f.camada == "ativo":
                    indice.setdefault(f.elemento_id, []).append(i)
            guardado = self._indice_do_estilo = (figuras, len(figuras), indice)
        return guardado[2]

    def _estilo_selecao_em_passos(self, somente: frozenset | None = None):
        if somente is not None and (self.modo_plotagem
                                    or getattr(self, "_estilo_pintado", None) != self._assinatura_do_estilo()):
            somente = None

        def conta(ident) -> bool:
            return somente is None or ident in somente

        def entradas(dicionario: dict):
            """IU.F121 (15/12/2026): com `somente` pequeno, só as entradas dele, na ordem do dicionário (o grip no LAZER
            da OBRA-7 passava duas vezes pelas ~3.500 figuras e ~1.000 desenhos para pintar 0 a 3 ids: ~3 ms cada)."""
            if somente is None:
                return dicionario.items()
            if not somente:
                return ()
            if len(somente) * 4 >= len(dicionario):
                return [(k, v) for k, v in dicionario.items() if k in somente]
            ordem = self._ordem_das_chaves(dicionario)
            fim = len(ordem)              # chave que entrou depois da conta da ordem: está no fim do dicionário
            return [(k, dicionario[k]) for k in sorted((k for k in somente if k in dicionario),
                                                       key=lambda k: ordem.get(k, fim))]
        cores = self.cores
        cores_do_mapa = self._cores_do_mapa()                               # R.12
        cor_selecao = QColor(self.cor_da_selecao())
        for ident, partes in entradas(getattr(self, "partes_rotulo", {})):   # título e dimensão do escolhido (10/11/2026)
            if not conta(ident):
                continue
            escolhido = ident in self.selecao
            for parte, pincel in partes:
                parte.setBrush(QBrush(cor_selecao) if escolhido else pincel)
        for ident, marca in entradas(getattr(self, "marcas_nivel_itens", {})):   # marcas de nível da laje
            if not conta(ident):
                continue
            escolhida = ident in self.selecao
            caneta = QPen(cor_selecao if escolhida else QColor(cores["nivel"]), 2.0 if escolhida else 1.0)
            caneta.setCosmetic(True)                         # 22/11/2026: 1 px na tela, sem crescer com o zoom
            marca.setPen(caneta)
            for filho in marca.childItems():
                filho.setBrush(cor_selecao if escolhida else QColor(cores["titulo"]))
        for item, caneta, pincel in getattr(self, "itens_corte", ()):     # J.1h: o corte escolhido na cor da seleção
            if not conta(item.data(2)):
                continue
            escolhido = item.data(2) in self.selecao
            if caneta is None:                                         # texto (letra, título)
                item.setBrush(QBrush(cor_selecao) if escolhido else pincel)
                continue
            nova = QPen(caneta)
            if escolhido:
                nova.setColor(cor_selecao)
                nova.setWidthF(caneta.widthF() + 1.0)
            item.setPen(nova)
            if pincel.style() != Qt.BrushStyle.NoBrush:
                item.setBrush(QBrush(cor_selecao) if escolhido else pincel)
        for ident, itens in entradas(getattr(self, "itens_desenho", {})):   # J.3h: textos e símbolos
            if not conta(ident):
                continue
            yield
            base = itens[0].data(6) or cores["titulo"]                       # eixo: a cor dos eixos (J.3i)
            cor = QColor(self.cor_da_selecao()) if ident in self.selecao else QColor(base)
            for item in itens:
                if isinstance(item, QGraphicsSimpleTextItem):
                    fixa = item.data(7)                        # número da nuvem: vermelho fora da seleção
                    item.setBrush(QColor(fixa) if fixa and ident not in self.selecao else cor)
                elif isinstance(item, QGraphicsTextItem):      # nota: texto escuro sobre o fundo claro
                    item.setDefaultTextColor(cor if ident in self.selecao else QColor(TEXTO_NOTA))
                elif isinstance(item, (QGraphicsPathItem, QGraphicsRectItem)):
                    caneta = QPen(item.pen())
                    # P.17g: cada cor da referência externa volta à dela (dado 6 por item)
                    caneta.setColor(cor if ident in self.selecao or not item.data(6) else QColor(item.data(6)))
                    item.setPen(caneta)
                    if item.data(5) == "cheio":
                        item.setBrush(cor)
        for f in self._figuras_do_estilo(somente):
            if f.camada != "ativo" or f.elemento_id not in self.itens or not conta(f.elemento_id):
                continue
            yield
            item = self.itens[f.elemento_id][0]
            selecionado = f.elemento_id in self.selecao
            if f.tipo == "Cubeta":
                cubetas_juntas.marcar_laje(self.cena, f.elemento_id)     # IU.F131: a laje junta confere as canetas
            contorno, preenchimento = cores[f.tipo]
            cor = QColor(self.cor_da_selecao()) if selecionado else QColor(contorno)
            if selecionado:
                caneta = QPen(cor, 2.6)
                caneta.setCosmetic(True)
            else:                                           # J.14b: estilo e espessura da parte no esquema
                eps = f.tipo == "Cubeta" and f.situacao in ("enchimento", "enchimento_trelicada")   # P.14b2
                caneta = self.caneta_parte(f.tipo, f.situacao if eps else PARTES_DA_FIGURA[f.tipo][0])
                if f.elemento_id in cores_do_mapa:          # R.12: contorno neutro, que o vermelho do pilar já é cor do mapa
                    caneta = QPen(caneta)
                    caneta.setColor(self._neutro_do_mapa())
            so_arestas = f.tipo == "Bordo" or (f.tipo == "Viga" and f.arestas is not None) or (
                f.tipo == "Laje" and f.elemento_id in getattr(self, "_arestas_laje", {}))
            item.setPen(caneta if not so_arestas or selecionado else QPen(Qt.PenStyle.NoPen))
            if not selecionado and self.estado_plotagem == "formas":
                # 21/11/2026 23h40 (estilos de plotagem): parte oculta não desenha; o pilar sem seção some inteiro
                linha_p, cheio_p = PARTES_DA_FIGURA[f.tipo]
                if f.tipo == "Pilar":
                    item.setVisible(self.parte_visivel("Pilar", linha_p) or self.parte_visivel("Pilar", cheio_p))
                if not self.parte_visivel(f.tipo, linha_p):
                    item.setPen(QPen(Qt.PenStyle.NoPen))
            for filho in item.childItems():                  # hachura e traços dos cantos
                if filho.data(1) == "hachura_clara":         # R.12: o cinza do desnível não disfarça a cor do mapa
                    filho.setOpacity(0.25 if cores_do_mapa is not SEM_MAPA else 1.0)
                if filho.data(1) in ("hachura_clara", "face_sapata", "concreto_sapata", "falha_cortina", "protendida",
                                    "protendida_listras", "rampa", "rampa_interrupcao", "seta_rampa"):   # cores fixas
                    continue
                if filho.data(1) == "linhas_laje":          # 11/11/2026 10h01: só as arestas livres da laje
                    filho.setPen(QPen(Qt.PenStyle.NoPen) if selecionado else caneta)
                    continue
                if filho.data(1) == "linhas_viga":          # PLA-49: as linhas da viga, com a caneta do contorno
                    filho.setPen(caneta)
                    continue
                if filho.data(1) == "linhas_viga_oculta":   # T.10f: a face oculta, tracejada (parte própria)
                    oculta = self.caneta_parte("Viga", "oculta")
                    if not selecionado and self.estado_plotagem == "formas" and not self.parte_visivel("Viga", "oculta"):
                        oculta = QPen(Qt.PenStyle.NoPen)
                    if selecionado:
                        oculta = QPen(cor, 2.6, Qt.PenStyle.DashLine)
                        oculta.setCosmetic(True)
                    filho.setPen(oculta)
                    continue
                if filho.data(1) == "linhas_muro":          # P.6c2: a base com a caneta da parte (tracejada)
                    filho.setPen(caneta if selecionado else self.caneta_parte("Muro", "base"))
                    continue
                if filho.data(1) == "linhas_cubeta":        # P.14: a face menor, com a caneta da parte
                    filho.setPen(caneta if selecionado else self.caneta_parte("Cubeta", "interno"))
                    continue
                if filho.data(1) == "direcao_vigotas":      # P.11a: direção das vigotas, com a caneta da parte
                    filho.setPen(caneta if selecionado else self.caneta_parte("Laje", "direcao"))
                    continue
                if filho.data(1) == "linhas_sapata":        # P.6i3b: o chanfro da sapata, com a caneta do contorno
                    filho.setPen(caneta if selecionado else self.caneta_parte("Bloco", "contorno"))
                    continue
                if filho.data(1) in ("linhas_bloco", "estacas_radier"):         # Q.2b2: estacas com a caneta da parte
                    filho.setPen(caneta if selecionado else self.caneta_parte("Bloco", "estacas"))
                    continue
                if filho.data(1) == "linhas_sondagem":      # P.17f: a cruz com a caneta do contorno
                    filho.setPen(caneta if selecionado else self.caneta_parte("Sondagem", "contorno"))
                    continue
                if filho.data(1) == "linhas_cortina":       # P.6h1: estacas da cortina com a caneta da parte
                    filho.setPen(caneta if selecionado else self.caneta_parte("Cortina", "estacas"))
                    continue
                if filho.data(1) == "linhas_escada":        # K.9b3: degraus e seta, com a caneta da parte
                    filho.setPen(caneta if selecionado else self.caneta_parte("Escada", "degraus"))
                    continue
                if filho.data(1) == "borda_por_cima":       # a borda do pilar acima da hachura
                    filho.setPen(item.pen())
                    continue
                if filho.data(1) == "linha_bordo":          # J.2f: tracejada, na cor da seleção quando escolhido
                    if selecionado:
                        tracejada = QPen(cor, 1.4, Qt.PenStyle.DashLine)
                        tracejada.setCosmetic(True)
                    else:                                   # J.14b: o estilo da linha do bordo no esquema
                        tracejada = self.caneta_parte("Bordo", "linha", minimo_px=1.4)
                    filho.setPen(tracejada)
                    continue
                if filho.data(1) == "secao_abaixo":         # a parte da seção de baixo que acaba aqui: cinza cheio
                    filho.setPen(caneta)
                    filho.setBrush(QBrush(QColor(self.cor_da_selecao()) if selecionado else QColor(cores["morre"])))
                    continue
                # 22/11/2026 21h19: linhas do pilar que continua com a espessura da parte (1 px no modelador)
                fina = QPen(QColor(self.cor_da_selecao()) if selecionado else
                            QColor(cores["hachura"] if f.preenchimento == "hachura" else contorno),
                            max(self.parte("Pilar", "hachura_continua").espessura_px, 1) if f.preenchimento == "hachura"
                            else 0.9)
                fina.setCosmetic(True)
                if self.modo_plotagem and f.preenchimento == "hachura":
                    # 05/12/2026 (Eng. Rodrigo): na plotagem, a hachura do pilar que continua com a pena impressa do
                    # nível dela (mais grossa que o 1 px da tela)
                    fina = self.caneta_parte("Pilar", "hachura_continua",
                                             QColor(self.cor_da_selecao()) if selecionado else None)
                elif not selecionado and f.elemento_id in cores_do_mapa:
                    fina.setColor(self._neutro_do_mapa())
                filho.setPen(fina)
            if f.preenchimento == "cheio":
                item.setBrush(QBrush(QColor(self.cor_da_selecao()) if selecionado else QColor(cores["morre"])))
            elif f.preenchimento in ("hachura", "vazio"):
                fundo = QColor(self.cor_da_selecao())
                fundo.setAlpha(70)
                tampa = self.fundo_pintado()
                if f.contorno_abaixo:                       # tampa o cinza de baixo onde a seção continua
                    item.setBrush(QBrush(QColor(self.cor_da_selecao()) if selecionado else tampa))
                elif f.tipo == "Pilar" and f.situacao == "nasce":
                    branco = QColor(BRANCO_PILAR_NASCE)
                    item.setBrush(QBrush(_misturar(branco, QColor(self.cor_da_selecao()), 70 / 255) if selecionado
                                         else branco))
                elif f.tipo == "Pilar":
                    # seção do pilar sólida (Eng. Rodrigo, 09/11/2026): o fundo opaco esconde as linhas das vigas
                    # que chegam nele; selecionado, a cor da seleção já misturada com o fundo
                    item.setBrush(QBrush(_misturar(tampa, QColor(self.cor_da_selecao()), 70 / 255) if selecionado
                                         else tampa))
                else:
                    item.setBrush(QBrush(fundo) if selecionado else Qt.BrushStyle.NoBrush)
            else:
                fundo = QColor(preenchimento)
                if f.tipo == "Laje" and f.elemento_id in getattr(self, "_lajes_com_carga", ()):
                    fundo = QColor(CORES_CARGAS[self.fundo_e_escuro()]["laje"])     # D-461: laje com carga, verde
                if selecionado:
                    fundo = QColor(self.cor_da_selecao())
                    fundo.setAlpha(70)
                # 22/11/2026 00h28: o padrão da hachura de preenchimento (esquema ou estilo de plotagem)
                parte_cheia = PARTES_DA_FIGURA[f.tipo][1]
                padrao = self.parte(f.tipo, parte_cheia).hachura_padrao if parte_cheia and not selecionado else ""
                item.setBrush(QBrush(fundo, ESTILOS_HACHURA.get(padrao, Qt.BrushStyle.SolidPattern)))
            if not selecionado and f.elemento_id in cores_do_mapa:
                self._pintar_do_mapa(item, f.tipo, cores_do_mapa[f.elemento_id])
            elif not selecionado and cores_do_mapa is not SEM_MAPA and f.tipo == "Laje":
                item.setBrush(QBrush(Qt.BrushStyle.NoBrush))       # a cor de sempre da laje pareceria uma classe
        self._penas_nos_itens()
        self._cubetas_em_dia()                          # IU.F131: as lajes marcadas se juntam de novo
        if somente is None:
            self._estilo_pintado = self._assinatura_do_estilo()

    # --- hachuras ------------------------------------------------------------------------------------
    def definir_hachuras(self, ligadas: bool) -> None:
        if ligadas == self.hachuras_ligadas:
            return
        self.hachuras_ligadas = ligadas
        self.botao_hachuras.blockSignals(True)
        self.botao_hachuras.setChecked(ligadas)
        self.botao_hachuras.blockSignals(False)
        self.redesenhar()
        self._estilo_selecao()
