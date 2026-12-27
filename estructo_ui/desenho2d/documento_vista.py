"""Vista do documento de desenho (P.1d3, ADR-0007): a aplicação mínima do núcleo 2D sobre um `DocumentoDesenho`.

Desenha as primitivas dos níveis visíveis (o nível travado aparece esmaecido e não se seleciona), seleciona pelo
clique e pela caixa do núcleo, dá snaps nas pontas, nos meios, nos lados e nos círculos e arcos, mostra os grips de
vértice do objeto selecionado sozinho e executa os comandos da P.1d1 pelo histórico do documento (desfazer e refazer
voltam o desenho). As anotações usam o desenho do núcleo (`AnotacoesNucleo`, P.1e1), o mesmo da planta.

Toda mudança passa por um comando (PLANEJAMENTO 10.1): a vista nunca mexe no documento direto.
"""
from __future__ import annotations

import math
from contextlib import contextmanager

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainterPath, QPen
from PySide6.QtWidgets import QGraphicsPathItem, QGraphicsScene, QVBoxLayout

from estructo.desenho import comandos_documento as cd
from estructo_ui.desenho2d.texto_romans import TextoCad
from estructo.desenho.cores_tela import so_na_prancha
from estructo.desenho import documento as dd
from estructo.desenho import estilos_cota as _ec
from estructo.desenho import ferramentas_documento as fd
from estructo.desenho.indice_espacial import IndiceEspacial
from estructo.geometria import snaps as sn
from estructo_ui.desenho2d import grips as gr
from estructo_ui.desenho2d.grips import remover_itens
from estructo_ui.desenho2d import selecao as sel
from estructo_ui.desenho2d.selecao import ARRASTO_MINIMO_PX
from estructo_ui.desenho2d.vista import CanvasDesenho2D, VistaDesenho2D

COR_TRAVADO = "#9AA3AB"
COR_SELECAO = "#2F80ED"
RAIO_FACE_PX = 25.0     # ferro pela face: a face é reconhecida a até 25 px do cursor (22/11/2026)
Z_OBJETO, Z_SELECAO, Z_GRIP = 0.0, 5.0, 10.0
# o tracejado da costela na tela: o padrão do Qt (4, 2) × 2,5 (pedido de 22/11/2026)
ESCALA_TRACEJADO_COSTELA = 2.5
# o tipo de linha do nível na tela, como sai plotado (pedido do Eng. Rodrigo, 23/11/2026 19h50: «essas linhas
# auxiliares são do tipo traço curto traço longo, igual como plotado»): o padrão de papel do DXF (saida_folha), em mm,
# vezes PX_POR_MM_DE_PADRAO pixels (a caneta da tela é cosmética: o padrão fica no mesmo tamanho em qualquer zoom)
PX_POR_MM_DE_PADRAO = 2.0


def padrao_de_linha_na_tela(nome_nivel: str) -> list[float]:
    """Traços e vãos (px) do tipo de linha do nível; [] = contínua."""
    from estructo.desenho import saida_folha as sf
    t = sf.tipo_de_linha_do_nivel(nome_nivel or "")
    mm = {sf.LINHA_TQS_EIXO: sf.LINHA_TQS_EIXO_PADRAO_MM, sf.LINHA_TQS_LONGA: sf.LINHA_TQS_LONGA_PADRAO_MM,
          sf.LINHA_TQS: sf.LINHA_TQS_PADRAO_MM, sf.LINHA_TRACEJADA: sf.TRACEJADA_PAPEL_MM,
          "DASHDOT": (12.0, 6.0, -2.0, 0.5, -2.0)}.get(t)
    if not mm:
        return []
    return [max(abs(v), 0.5) * PX_POR_MM_DE_PADRAO for v in mm[1:]]
FOLGA_ORDEM = 1e-6     # menor vão de ordem para mais um objeto no meio (z = base + ordem × 1e-6 segue distinto)
DADO_OBJETO = "objeto"
# os modos ligados de início: os da planta (SNAPS_PADRAO) sem o "No eixo", que é do eixo das vigas
# + «Perpendicular» e «Mais próximo» (pedido do Eng. Rodrigo, 22/11/2026: no editor de armaduras os pontos reconhecem
# vértices, faces e linhas do desenho, como a hachura de canto a canto)
SNAPS_PADRAO = ("Extremidade", "Inserção", "Centro", "Centro geométrico", "Quadrante", "Nó", "Interseção",
                "Perpendicular", "Mais próximo")


def _caixa_folgada(pontos, folga: float) -> tuple[float, float, float, float]:
    xs, ys = [float(q[0]) for q in pontos], [float(q[1]) for q in pontos]
    return min(xs) - folga, min(ys) - folga, max(xs) + folga, max(ys) + folga


def caminho_da_primitiva(p, caminho: QPainterPath | None = None) -> QPainterPath:
    """O traço da primitiva em m do modelo. Arco: no Qt o y da cena cresce para baixo e a vista o inverte, então o
    anti-horário do modelo entra com os ângulos trocados de sinal (como o detalhe inserido na planta)."""
    caminho = QPainterPath() if caminho is None else caminho
    if p.tipo in ("Linha", "Polilinha"):
        caminho.moveTo(*p.pontos[0])
        for q in p.pontos[1:]:
            caminho.lineTo(*q)
        if p.fechada:
            caminho.closeSubpath()
    elif p.tipo == "Círculo":
        caminho.addEllipse(QPointF(*p.pontos[0]), p.raio, p.raio)
    else:
        cx, cy = p.pontos[0]
        caminho.moveTo(cx + p.raio * math.cos(p.inicio), cy + p.raio * math.sin(p.inicio))
        caminho.arcTo(QRectF(cx - p.raio, cy - p.raio, 2 * p.raio, 2 * p.raio),
                      -math.degrees(p.inicio), -math.degrees(p.varredura))
    return caminho


def caixa_do_snap(o) -> tuple[float, float, float, float] | None:
    """A caixa com que o objeto entra no índice do snap: a do desenho e, no arco, também o centro (o snap Centro o
    oferece, e o centro de um arco curto fica fora da caixa dos pontos do arco; revisão da P.1e3)."""
    c = dd.caixa_objeto(o)
    if c is None or o.primitiva is None or o.primitiva.tipo != "Arco":
        return c
    cx, cy = o.primitiva.pontos[0]
    return min(c[0], cx), min(c[1], cy), max(c[2], cx), max(c[3], cy)


def referencias_do_documento(doc: dd.DocumentoDesenho) -> sn.Referencias:
    """Snaps do desenho visível: pontas e vértices, lados (meio, interseção, perpendicular), círculos e arcos (centro,
    quadrante, tangente) com as pontas do arco, e o ponto de inserção das anotações."""
    return referencias_dos_objetos(doc.visiveis(), doc.escala)


def _linhas_da_anotacao(anotacao, escala: float) -> list:
    """Os traços de uma anotação que dão snap (pedido do Eng. Rodrigo, 24/11/2026 22h38: «as capturas devem ficar
    sempre habilitadas para todos os objetos do desenho»): na cota (inclusive a faixa de distribuição dos ferros), a
    linha de cota e as linhas de chamada da geometria da cota; nas outras anotações de vários pontos (chamada,
    inclinação), os lados entre os pontos. O texto só dá o ponto de inserção."""
    from estructo.desenho import cotas as ct
    pts = [(float(x), float(y)) for x, y in (anotacao.pontos or ())]
    if anotacao.tipo in ct.PONTOS_COTA:
        try:
            g = ct.geometria(anotacao.tipo, pts, _ec.parametros(_ec.DETALHE), lambda v: v * float(escala) / 1000.0,
                             getattr(anotacao, "orientacao", ""), modo=getattr(anotacao, "modo_cota", ""))
        except (ValueError, ZeroDivisionError):
            g = None
        return [] if g is None else [(tuple(a), tuple(b)) for a, b in g.linhas]
    if anotacao.tipo in ("Texto", "Nota", "Nível") or len(pts) < 2:
        return []
    return list(zip(pts, pts[1:]))


def referencias_dos_objetos(objetos, escala: float = 50.0) -> sn.Referencias:
    """As referências de snap só desses objetos (os perto do cursor, pelo índice espacial, P.1e3)."""
    pontos, segmentos, circulos, insercoes = [], [], [], []
    for o in objetos:
        if o.anotacao is not None:
            if o.anotacao.pontos:
                insercoes.append(tuple(o.anotacao.pontos[0]))
            linhas = _linhas_da_anotacao(o.anotacao, escala)
            segmentos += linhas
            pontos += [p for seg in linhas for p in seg]
            continue
        if o.tabela is not None:                  # P.3g2: a tabela dá snap no ponto de inserção
            insercoes.append(tuple(o.tabela.origem))
            continue
        p = dd.geometria(o)                       # o ferro dá snap pelo eixo (P.3d1)
        if p.tipo in ("Linha", "Polilinha"):
            pts = [tuple(q) for q in p.pontos]
            pontos += pts
            segmentos += list(zip(pts, pts[1:]))
            if p.fechada and len(pts) >= 3:
                segmentos.append((pts[-1], pts[0]))
        elif p.tipo == "Círculo":
            circulos.append((tuple(p.pontos[0]), p.raio, 0.0, 2 * math.pi))
        else:
            (cx, cy), r = p.pontos[0], p.raio
            circulos.append(((cx, cy), r, p.inicio, p.varredura))
            pontos += [(cx + r * math.cos(a), cy + r * math.sin(a)) for a in (p.inicio, p.inicio + p.varredura)]
    return sn.referencias(pontos, segmentos, circulos=circulos, insercoes=insercoes)


def _ids_da_diferenca(dif: cd.DiferencaDocumento) -> set:
    return {e.id for e in (*dif.criados, *dif.alterados, *dif.apagados)}


NIVEL_COTA_FERRO = 221            # «distribuição e cotas» (PADRAO-DESENHO-ARMACAO 3.2): pena da faixa e dos textos do ferro

class _CanvasDocumento(CanvasDesenho2D):
    """Botão esquerdo: grip de vértice (arrasta com snap e solta com o comando) ou seleção (Shift soma)."""

    def mousePressEvent(self, evento) -> None:  # noqa: N802
        if evento.button() == Qt.MouseButton.RightButton and (self.dona.ferramenta is not None
                                                               or self.dona._escolha is not None):
            self.dona.concluir_ferramenta()      # botão direito conclui o comando (regra de 11/11/2026)
            evento.accept()
            return
        if evento.button() == Qt.MouseButton.RightButton and self.dona.menu_de_contexto(evento.position()):
            evento.accept()                      # botão direito no ferro, sem comando: o menu dele (23/11/2026)
            return
        if evento.button() == Qt.MouseButton.LeftButton:
            self.dona.clique_esquerdo(evento.position(), bool(evento.modifiers() & Qt.KeyboardModifier.ShiftModifier))
            evento.accept()
            return
        super().mousePressEvent(evento)

    def mouseDoubleClickEvent(self, evento) -> None:  # noqa: N802
        # duplo clique no ferro (pedido do Eng. Rodrigo, 22/11/2026): a janela da forma real da barra
        if evento.button() == Qt.MouseButton.LeftButton and self.dona.duplo_clique(evento.position()):
            evento.accept()
            return
        super().mouseDoubleClickEvent(evento)

    def mouseMoveEvent(self, evento) -> None:  # noqa: N802
        self.dona.mover_cursor(evento.position())
        super().mouseMoveEvent(evento)

    def leaveEvent(self, evento) -> None:  # noqa: N802
        self.dona.apagar_pre_selecao()           # o brilho some quando o cursor sai da vista
        super().leaveEvent(evento)

    def mouseReleaseEvent(self, evento) -> None:  # noqa: N802
        if evento.button() == Qt.MouseButton.LeftButton:
            self.dona.soltar_esquerdo(evento.position())
            evento.accept()
            return
        super().mouseReleaseEvent(evento)


class VistaDocumento(VistaDesenho2D):
    """Vista de um `DocumentoDesenho` com o histórico dele."""

    mostrar_cadeado = False              # sem cota paramétrica no documento solto (D-135)
    # as cotas do documento no estilo dos detalhes (`estilos_cota.DETALHE`, Eng. Rodrigo 06/12/2026), não no da planta
    estilo_projeto = _ec.estilo_planta(_ec.DETALHE)

    def parametros_cota(self):
        return _ec.parametros(_ec.DETALHE)
    texto_pela_base = True               # textos apoiados pela linha de base, como no DXF e no PDF (23/11/2026)
    grade_ligada = False                 # Eng. Rodrigo, 23/11/2026: fundo do editor sem o quadriculado por padrão
    eixos_ligados = False                # Eng. Rodrigo, 22/11/2026: editor de armaduras sem os eixos da origem
    grips_alinhados = True               # ferro estica ou encurta na própria direção (Eng. Rodrigo, 22/11/2026)
    documentoMudou = Signal()            # um comando, desfazer ou refazer mudou o documento
    selecaoMudou = Signal(list)
    comandoRecusado = Signal(str)
    capturaLargada = Signal()            # outro comando, Esc ou Selecionar: o clique guardado (faixas, punção) não vale mais
    pedidoMudou = Signal(str)            # P.2a: a dica da barra de comando ("" = Selecionar)
    ferroDuploClique = Signal(str)       # id do ferro: abre a janela «Editar ferro» com a forma real (22/11/2026)
    textoDuploClique = Signal(str)       # id do texto: editar o texto, como um texto comum (23/11/2026)
    escalaMudou = Signal(int)            # N da escala 1:N do documento (comando, desfazer ou refazer)
    tituloDuploClique = Signal(str)      # id do título do detalhe: reescrever (23/11/2026 19h24)
    snapsMudaram = Signal(object)        # F8/F10 trocou o Ortogonal: a barra de capturas do editor acompanha
    duplicarPedido = Signal(str)         # id do ferro: «Duplicar» no botão direito (23/11/2026 13h00)
    # pedido de 16/11/2026: na tela dos editores de desenho, o esquema do CAD (fundo preto e as cores ACI dos níveis,
    # sem inverter); as fôrmas (Ctrl+P), o PDF e a folha seguem como estão
    fundo_escuro = True
    # Eng. Rodrigo, 23/11/2026 12h40: «os ferros e as linhas aparecem um pouco apagados na tela; no TQS vejo linhas muito
    # nítidas»: sem a suavização (antialiasing), o traço de 1 px cai inteiro num pixel na cor cheia do nível, como no
    # CAD; com ela, a linha fina se espalha em dois pixels de meia intensidade e parece apagada
    linhas_nitidas = True

    criterios = None                     # CriteriosPranchas do projeto (None: os do programa)

    def fundo_pintado(self) -> QColor:
        from estructo_ui.folha.desenho_vista import FUNDO_CAD
        return QColor("#FFFFFF" if self.modo_plotagem else FUNDO_CAD)

    def _nome_do_nivel(self, numero: int) -> str:
        from estructo.desenho import estilos_cota as ec
        padrao = ec.NOME_NIVEL_COTAS if numero == ec.NIVEL_COTAS else ""    # a prévia da cota num detalhe antigo
        return next((n.nome for n in self.doc.niveis if n.numero == numero), padrao)

    def _aci_na_tela(self, o) -> int:
        """Pedido de 16/11/2026: a cor da tela pelo tipo do detalhe, o nível e o tipo do objeto (`cores_tela`)."""
        from estructo.desenho.cores_tela import aci_na_tela
        tipo = (self.doc.aplicacao or {}).get("tipo", "")
        if tipo == "grelha_tqs":                 # GR.1: o desenho da grelha pinta cada nível com a cor dele no TQS
            from estructo.analitico.desenho_grelha import cor_na_tela
            return cor_na_tela(o.nivel)
        nome = self._nome_do_nivel(o.nivel)
        if o.ferro is not None:
            return aci_na_tela(tipo, nome, "ferro")
        if o.tabela is not None:
            return aci_na_tela(tipo, nome, "tabela")
        if o.anotacao is not None:
            t = getattr(o.anotacao, "tipo", "")
            objeto = "hachura" if t == "Hachura" else "cota" if t.startswith("Cota") else \
                "nivel" if t == "Nível" else "texto"
            return aci_na_tela(tipo, nome, objeto, getattr(o.anotacao, "texto", "") or "")
        aci = aci_na_tela(tipo, nome, "linha")
        if o.primitiva is not None and (cd.pontas_da_faixa_vazia(o) is not None
                                        or (o.conjunto or "").startswith(cd.PREFIXO_FAIXA_VAZIA)):
            from estructo.desenho.cores_tela import VERDE
            return VERDE                       # a faixa vazia é verde em qualquer nível, como a faixa dos ferros
        if "contorno" in nome.lower() and o.primitiva is not None and o.primitiva.pontos:
            # no nível do contorno (branco), a faixa vazia e o traço de chamada das faixas seguem verdes
            from estructo.desenho.cores_tela import VERDE, traco_de_faixa
            tol = cd.LEADER_TOLERANCIA_MM * self.doc.escala / 1000
            pontas, linhas = self._refs_de_cor or self._referencias_de_cor()
            # só o que está ao lado do traço (a conta trecho a trecho com o desenho inteiro era 3/4 do redesenho)
            x0, y0, x1, y1 = _caixa_folgada(o.primitiva.pontos, tol)
            pontas = [q for q in pontas if x0 <= q[0] <= x1 and y0 <= q[1] <= y1]
            if pontas and traco_de_faixa(o.primitiva.pontos, pontas, tol):
                return VERDE
            # o tique e as chamadas da cota da ponta (no nível do contorno) cruzam a linha da cota: verdes como ela
            from estructo.desenho.cores_tela import traco_de_cota
            cotas = [pontos for nivel, pontos, (a0, b0, a1, b1) in linhas
                     if nivel != o.nivel and a0 <= x1 and x0 <= a1 and b0 <= y1 and y0 <= b1]
            if cotas and traco_de_cota(o.primitiva.pontos, cotas, tol):
                return VERDE
            if self._seta_de_corte(o):
                return VERDE                     # a seta do símbolo de corte segue verde, como a letra dela
        return aci

    _refs_de_cor = None                          # as de `_referencias_de_cor`, só durante um redesenho

    def _referencias_de_cor(self) -> tuple[list, list]:
        """(pontas das faixas dos ferros, [(nível, pontos, caixa)] das linhas de cota): com elas, os traços do nível do
        contorno que são chamada de faixa ou tique de cota saem verdes."""
        pontas = [tuple(map(float, q)) for x in self.doc.objetos if x.ferro is not None and x.ferro.faixa
                  for q in x.ferro.faixa[:2]]
        de_cota = {n for n in {x.nivel for x in self.doc.objetos} if "cota" in self._nome_do_nivel(n).lower()}
        linhas = [(x.nivel, x.primitiva.pontos, _caixa_folgada(x.primitiva.pontos, 0.0)) for x in self.doc.objetos
                  if x.primitiva is not None and x.nivel in de_cota and len(x.primitiva.pontos) >= 2]
        return pontas, linhas

    @contextmanager
    def _cores_do_redesenho(self):
        """Dentro dele as referências de cor são juntadas uma vez só: o documento não muda no meio do redesenho."""
        self._refs_de_cor = self._referencias_de_cor()
        try:
            yield
        finally:
            self._refs_de_cor = None

    def _seta_de_corte(self, o) -> bool:
        """A seta do corte (polilinha aberta) junto da letra do corte (texto de uma letra no mesmo nível, a até 2 mm)."""
        p = o.primitiva
        if p.tipo != "Polilinha" or p.fechada or len(p.pontos) < 5:
            return False
        mm = self.doc.escala / 1000.0
        xs, ys = [float(q[0]) for q in p.pontos], [float(q[1]) for q in p.pontos]
        if max(max(xs) - min(xs), max(ys) - min(ys)) > 15 * mm:
            return False
        for x in self.doc.objetos:
            a = x.anotacao
            if (x.nivel == o.nivel and a is not None and a.tipo == "Texto" and len((a.texto or "").strip()) == 1
                    and a.pontos and min(xs) - 2 * mm <= float(a.pontos[0][0]) <= max(xs) + 2 * mm
                    and min(ys) - 2 * mm <= float(a.pontos[0][1]) <= max(ys) + 2 * mm):
                return True
        return False

    def __init__(self, doc: dd.DocumentoDesenho | None = None, parent=None) -> None:
        super().__init__(parent)
        self.cena = QGraphicsScene(self)
        self.cena.setSceneRect(-1e5, -1e5, 2e5, 2e5)
        self.canvas = _CanvasDocumento(self)
        self.canvas.setScene(self.cena)
        QVBoxLayout(self).addWidget(self.canvas)
        self.itens: dict[str, QGraphicsPathItem] = {}
        self.selecionados: list[str] = []
        self.grips_vertice: list = []
        # quem abriu a vista pode tratar o Delete (`ao_apagar(ids) -> bool`, True = tratado) e os ferros novos
        # (`ao_criar(dif) -> None`): o detalhe calculado da viga leva a edição à armação (24/11/2026)
        self.ao_apagar = None
        self.ao_menu = None          # botão direito: `ao_menu(acao, ids) -> bool` (True = tratado), 24/11/2026 22h41
        self.ao_criar = None
        self._arrasto_vertice: tuple[str, int, QPointF] | None = None   # objeto, vértice e pixel do pressionar
        self._refs = None
        self.indice = IndiceEspacial()          # P.1e3: objetos visíveis por região, para o snap perto do cursor
        self._visiveis: dict[str, dd.ObjetoDesenho] = {}
        self.snaps_ligados: set[str] = set(SNAPS_PADRAO)
        self.nivel_atual = dd.NIVEL_PADRAO               # P.2a: o nível corrente das ferramentas
        self.ferramenta: fd.Ferramenta | None = None     # P.2a: o comando de desenho ou edição em andamento
        self._itens_previa: list = []
        self.suavizar_linhas(not self.linhas_nitidas)
        self.abrir(doc if doc is not None else dd.DocumentoDesenho())

    # --- documento ------------------------------------------------------------------------------------------------
    def abrir(self, doc: dd.DocumentoDesenho) -> None:
        QTimer.singleShot(0, _aquecer_modulos)
        self.doc = doc
        self.historico = cd.HistoricoDocumento(doc)
        self.desfazer_externo = None
        self.ativar_selecionar()                 # a ferramenta e o grip eram do documento anterior
        self.selecionados = []
        self.escala_vista = float(doc.escala)
        self.limpar_linhas_temporarias()
        self.redesenhar()

    def _caixa_total(self):
        """O que Enquadrar mostra: os objetos visíveis, com a tabela de ferros no tamanho de agora (P.3g2)."""
        from estructo.desenho.relacao_ferros import caixa_do_objeto
        caixas = [c for c in (dd.caixa(self.doc),) if c is not None]
        caixas += [caixa_do_objeto(o.tabela, self.doc, self.escala_vista) for o in self.doc.visiveis()
                   if o.tabela is not None]
        if not caixas:
            return (0.0, 0.0, 10.0, 10.0)
        return (min(c[0] for c in caixas), min(c[1] for c in caixas), max(c[2] for c in caixas),
                max(c[3] for c in caixas))

    def _referencias_com_linhas(self):
        fundo = getattr(self, "_snaps_do_fundo", [])     # 04/12/2026: o original no fundo do ampliado
        if fundo:
            return self.referencias_temporarias(referencias_dos_objetos([*self.doc.visiveis(), *fundo],
                                                                        self.doc.escala))
        return self.referencias_temporarias(referencias_do_documento(self.doc))

    # --- referências de snap: refeitas só quando o cursor precisa delas (P.1e3) --------------------------------------
    @property
    def referencias(self):
        if getattr(self, "_refs", None) is None:
            self._refs = self._referencias_com_linhas()
        return self._refs

    @referencias.setter
    def referencias(self, valor) -> None:
        self._refs = valor

    # --- desenho ----------------------------------------------------------------------------------------------------
    def _desenhar_objeto(self, o, k: float, travados: set, livres: set):
        """O item de um objeto visível; `k` é a sua ordem de desenho (`_ordem`, crescente na ordem do documento)."""
        selecionado = o.id in self.selecionados
        # P.1e2: a cor e a pena do nível (na tela, a cor ACI; nas fôrmas, a pena impressa); a seleção e o nível
        # travado só na tela
        if selecionado and not self._marca_propria(o):
            caneta = self.caneta_do_nivel(o.nivel, QColor(COR_SELECAO), 2.0)
        elif o.nivel in travados and not self.modo_plotagem and getattr(self, "esmaecer_travados", True):
            caneta = self.caneta_do_nivel(o.nivel, QColor(COR_TRAVADO))
        elif self.modo_plotagem:
            caneta = self.caneta_do_nivel(o.nivel)
        else:                                    # pedido de 16/11/2026: as cores de tela das referências
            from estructo.desenho.esquema_plotagem import cor_aci
            if (self.doc.aplicacao or {}).get("tipo", "") == "grelha_tqs":
                # GR.6: o desenho da grelha na paleta do editor do TQS (RGB medido), não na ACI
                from estructo.analitico.desenho_grelha import rgb_na_tela
                caneta = self.caneta_do_nivel(o.nivel, QColor(*rgb_na_tela(o.nivel)))
            else:
                aci = self._aci_na_tela(o)
                caneta = self.caneta_do_nivel(o.nivel, QColor(cor_aci(aci, True)) if aci else QColor(0, 0, 0, 0))
            from estructo.desenho.cores_tela import pontilhado_na_tela
            if o.primitiva is not None and pontilhado_na_tela((self.doc.aplicacao or {}).get("tipo", ""),
                                                              self._nome_do_nivel(o.nivel), "linha"):
                caneta.setStyle(Qt.PenStyle.DotLine)
            from estructo.desenho.cores_tela import tracejado_na_tela
            if o.primitiva is not None and tracejado_na_tela((self.doc.aplicacao or {}).get("tipo", ""),
                                                             self._nome_do_nivel(o.nivel), "linha"):
                caneta.setDashPattern([v * ESCALA_TRACEJADO_COSTELA for v in (4.0, 2.0)])  # a costela da pele
        if o.primitiva is not None and caneta.style() == Qt.PenStyle.SolidLine:
            padrao = padrao_de_linha_na_tela(self._nome_do_nivel(o.nivel))
            if padrao:                           # o tipo de linha do nível, como plotado (23/11/2026 19h50)
                caneta.setDashPattern(padrao)
        if o.tabela is not None:
            item = self._item_da_tabela(o.tabela, QColor(caneta.color()))
        elif o.ferro is not None:
            item = self._item_do_ferro(o.ferro, QColor(caneta.color()))
        elif o.primitiva is not None:
            item = QGraphicsPathItem(caminho_da_primitiva(o.primitiva))
            self.cena.addItem(item)
        else:                                    # P.1e1: o mesmo desenho das anotações da planta (núcleo)
            anotacao = o.anotacao
            if not self.modo_plotagem and not selecionado and getattr(anotacao, "cor", ""):
                import dataclasses
                anotacao = dataclasses.replace(anotacao, cor="")      # na tela vale a paleta (16/11/2026)
            _dono, partes = self.desenhar_anotacao(anotacao, QColor(caneta.color()))
            if not self.modo_plotagem and not selecionado and getattr(anotacao, "tipo", "").startswith("Cota"):
                from estructo.desenho.cores_tela import AMARELO, texto_da_cota_na_tela
                from estructo.desenho.esquema_plotagem import cor_aci
                aci_texto = texto_da_cota_na_tela(getattr(anotacao, "texto", "") or "")
                if anotacao.modo_cota == "metalica":          # MET.30: amarelo, como as cotas que a folha escreve
                    aci_texto = AMARELO
                if aci_texto:                    # a distribuição na cota («2x14 N1 C/15»): o texto verde
                    verde = QColor(cor_aci(aci_texto, True))
                    for parte in partes:
                        if parte.data(7):        # o texto da cota (a cor do estilo fica na chave 7)
                            parte.setBrush(verde)
                            parte.setData(7, verde.name())
            item = partes[0]                     # a raiz; textos e símbolos são filhos dela
        item.setPen(caneta)
        item.setZValue((Z_SELECAO if selecionado else Z_OBJETO) + k * 1e-6)   # a ordem do documento
        item.setData(1, DADO_OBJETO)
        if o.nivel in livres and self._selecionavel(o):
            item.setData(0, o.id)                # só o editável escolhe na seleção
        self._espessura_impressa_dos_textos(o, item)
        self.itens[o.id] = item
        self._visiveis[o.id] = o
        c = caixa_do_snap(o)
        if c is not None:
            self.indice.inserir(o.id, c)
        return item

    # --- espessuras impressas dos detalhamentos de armaduras (05/12/2026, Eng. Rodrigo, estilo de plotagem) ----------
    def _espessura_impressa_detalhe(self, nivel: int) -> float | None:
        """No modo de plotagem de um detalhe de armadura, a espessura impressa do nível como no PDF (ferros da cor 160
        com 0,40 mm, textos e cotas com 0,20 mm: `saida_folha.espessura_impressa_do_nivel`); None fora disso."""
        from estructo.desenho import dxf_documento as dx
        if not self.modo_plotagem or not dx._e_detalhe(self.doc):
            return None
        from estructo.desenho import saida_folha as sf
        return sf.espessura_impressa_do_nivel(self.doc, self._nome_do_nivel(nivel))

    def caneta_do_nivel(self, nivel: int, cor: QColor | None = None, largura_px: float = 1.0) -> QPen:
        caneta = super().caneta_do_nivel(nivel, cor, largura_px)
        esp = self._espessura_impressa_detalhe(nivel)
        if esp is not None:
            from estructo import planta as pl
            caneta.setWidthF(pl.altura_no_modelo(esp, self.escala_vista))
        return caneta

    def _espessura_impressa_dos_textos(self, o, item) -> None:
        """Os textos do objeto (Romans de traço único) com o traço impresso: 0,20 mm (os do título, a pena do título),
        qualquer que seja o nível do objeto: os textos do ferro também saem finos, como no PDF."""
        if self._espessura_impressa_detalhe(o.nivel) is None:
            return
        from PySide6.QtCore import QLineF
        from estructo import planta as pl
        from estructo.desenho import saida_folha as sf
        esp = sf.ESPESSURA_TITULO_PDF if sf.categoria_do_nivel(self._nome_do_nivel(o.nivel)) == "titulos" \
            else sf.ESPESSURA_PADRAO_PDF
        mm = pl.altura_no_modelo(1.0, self.escala_vista)            # unidades da cena por mm de papel
        pilha = [item]
        while pilha:
            atual = pilha.pop()
            pilha.extend(atual.childItems())
            if isinstance(atual, TextoCad) and atual.espessura_papel is None:
                cap = atual._medidas()[0]
                t = atual.sceneTransform()
                altura = QLineF(t.map(QPointF(0.0, 0.0)), t.map(QPointF(0.0, cap))).length() / mm
                if altura > 0:
                    atual.espessura_papel = (esp, altura)

    def _textos_centrados(self, textos, pai, cor: QColor) -> None:
        """Textos em Romans com a âncora centro-baixo (ferro, tabela), filhos do traço: a seleção pega o conjunto."""
        from PySide6.QtGui import QFont, QTransform
        from estructo.modelo.elementos import fonte_na_tela
        for t in textos:
            familia, negrito = fonte_na_tela(t.fonte)
            fonte = QFont(familia)
            fonte.setPointSizeF(10.0)
            fonte.setBold(negrito)
            txt = TextoCad(t.texto, pai)
            txt.setFont(fonte)
            txt.setBrush(cor)
            r = txt.boundingRect()
            # 06/12/2026 (Eng. Rodrigo, tabela de ferros): a âncora é o meio da BASE, como no DXF e no PDF; com a
            # altura da caixa (que inclui a descida das letras) o texto subia e encostava na linha de cima
            txt.setTransform(QTransform().rotate(-math.degrees(t.angulo))
                             .translate(-r.width() / 2, -txt.linha_de_base()))
            self._anotacao(txt, t.altura_texto, fonte)
            txt.setPos(*t.pontos[0])
            txt.setData(1, DADO_OBJETO)

    def _item_da_tabela(self, tabela, cor: QColor) -> QGraphicsPathItem:
        """P.3g2: a tabela de ferros ou o resumo de aço com os ferros do documento de agora (`relacao_ferros`)."""
        from estructo.desenho.relacao_ferros import desenho_do_objeto
        rep = desenho_do_objeto(tabela, self.doc, self.escala_vista)
        caminho = QPainterPath()
        for p in rep.linhas:
            caminho_da_primitiva(p, caminho)
        item = QGraphicsPathItem(caminho)
        self.cena.addItem(item)
        self._textos_centrados(rep.textos, item, cor)
        return item

    def _item_do_ferro(self, ferro, cor: QColor) -> QGraphicsPathItem:
        """P.3d2: o ferro desenhado (`ferro_desenho.representacao`): eixo com as dobras no raio do pino, faixa com os
        marcadores e os textos em Romans, centrados no ponto, como filhos do traço (a seleção pega o conjunto)."""
        from estructo.desenho.ferro_desenho import formato_dos_ferros, representacao
        rep = representacao(ferro, self.escala_vista, formato_dos_ferros(self.doc))
        caminho = QPainterPath()
        # na impressão (fôrmas), só a barra sai na cor do nível; a faixa e os textos saem na pena das cotas (pedido do
        # Eng. Rodrigo, 12/11/2026: barra azul, linha de distribuição e textos em preto, como na S8 de referência)
        separar = True
        for p in rep.eixo:
            caminho_da_primitiva(p, caminho)
        item = QGraphicsPathItem(caminho)
        self.cena.addItem(item)
        if separar:
            if self.modo_plotagem:
                caneta = self.caneta_do_nivel(NIVEL_COTA_FERRO)
            else:                                # tela (16/11/2026): faixa verde e textos dos ferros amarelos
                from estructo.desenho.cores_tela import AMARELO, VERDE
                from estructo.desenho.esquema_plotagem import cor_aci
                caneta = self.caneta_do_nivel(NIVEL_COTA_FERRO, QColor(cor_aci(VERDE, True)))
            faixa = QPainterPath()
            for p in rep.faixa:
                caminho_da_primitiva(p, faixa)
            filho = QGraphicsPathItem(faixa, item)
            filho.setPen(caneta)
            cor = QColor(caneta.color()) if self.modo_plotagem else QColor(cor_aci(AMARELO, True))
        self._textos_centrados(rep.textos, item, cor)
        return item

    def _niveis(self) -> tuple[set, set, set]:
        """(visíveis, travados, livres): números dos níveis; livre = visível e não travado (a seleção pega)."""
        vis = {n.numero for n in self.doc.niveis if n.visivel}
        trav = {n.numero for n in self.doc.niveis if n.travado}
        return vis, trav, vis - trav

    def _selecionavel(self, o) -> bool:
        """Editor de armaduras (`so_armaduras`, pedido de 23/11/2026): só ferros, textos deles e das faixas."""
        if not getattr(self, "so_armaduras", False):
            return True
        from estructo.desenho.comandos_documento import selecionavel_no_editor
        return selecionavel_no_editor(self.doc, o)

    def _livre(self, ident: str, livres: set) -> bool:
        o = self._objetos.get(ident)
        return o is not None and o.nivel in livres and self._selecionavel(o)

    def _renumerar(self) -> None:
        """Ordem de desenho = posição no documento; `_objetos` = ID → objeto."""
        self._objetos = {o.id: o for o in self.doc.objetos}
        self._ordem = {o.id: float(k) for k, o in enumerate(self.doc.objetos)}

    def _ordenar_tocados(self, ids: set) -> bool:
        """P.1e3: dá a ordem de desenho aos objetos tocados sem mexer na dos outros: entre a do vizinho de antes e a do
        de depois no documento (criado, desfeito no meio da lista). False quando não cabe mais um número entre os dois
        (muitas inserções no mesmo lugar): aí a vista renumera tudo."""
        self._objetos = {o.id: o for o in self.doc.objetos}
        for ident in list(self._ordem):
            if ident not in self._objetos:
                del self._ordem[ident]
        objs = self.doc.objetos
        depois_de: list = [None] * len(objs)      # a ordem do próximo não tocado, de trás para a frente
        seguinte = None
        for p in range(len(objs) - 1, -1, -1):
            depois_de[p] = seguinte
            if objs[p].id not in ids and objs[p].id in self._ordem:
                seguinte = self._ordem[objs[p].id]
        for p, o in enumerate(objs):
            if o.id not in ids:
                continue
            antes = self._ordem.get(objs[p - 1].id, -1.0) if p > 0 else -1.0
            depois, atual = depois_de[p], self._ordem.get(o.id)
            if atual is not None and antes < atual and (depois is None or atual < depois):
                continue
            if depois is not None and depois - antes < FOLGA_ORDEM:
                return False
            novo = antes + 1.0 if depois is None else (antes + depois) / 2
            self._ordem[o.id] = novo
        return True

    def _remover_item(self, ident: str) -> None:
        self.indice.remover(ident)
        self._visiveis.pop(ident, None)
        item = self.itens.pop(ident, None)
        if item is not None and item.scene() is not None:
            self.cena.removeItem(item)

    def _depois_de_desenhar(self, antes: list) -> None:
        self._mostrar_grips_vertice()
        self.apagar_pre_selecao()
        self._marcar_selecao()
        self._refs = None
        self.redesenhar_linhas()
        if self.selecionados != antes:
            self.selecaoMudou.emit(list(self.selecionados))

    def _so_na_prancha(self, o) -> bool:
        """Tabelas e notas dos detalhes só saem na prancha (16/11/2026); a plotagem as mostra."""
        if self.modo_plotagem:
            return False
        ap = self.doc.aplicacao or {}
        # a tabela inserida pelo usuário no detalhe (fora dos objetos que a aplicação gerou) fica na tela (23/11/2026)
        inserida = o.tabela is not None and o.id not in set(ap.get("objetos", []) or [])
        return so_na_prancha(ap.get("tipo", ""), self._nome_do_nivel(o.nivel), o.tabela is not None, inserida)

    # --- só vista: objetos ocultos e sobreposições (grupo «Visualizar» do editor de lajes, 22/11/2026) -----------
    def ocultar_objetos(self, filtro) -> None:
        """`filtro(objeto) -> bool`: os objetos que a vista não mostra (None mostra todos); o documento não muda."""
        self._filtro_oculto = filtro
        self.redesenhar()

    def _oculto(self, o) -> bool:
        if self._limite_trocado(o):
            return True
        f = getattr(self, "_filtro_oculto", None)
        return bool(f is not None and f(o))

    def _limite_trocado(self, o) -> bool:
        """CD.3 (05/12/2026): no editor do ampliado com o original no projeto, o retângulo reto do limite sai e a
        linha de interrupção (`_fundo_do_ampliado`) fica no lugar dele, como na folha."""
        from estructo.desenho import chamada_detalhe as ch
        ed = self.edificio_perspectiva
        if ed is None or not ch.e_ampliado(self.doc) or o.id != ch.id_do_limite(self.doc):
            return False
        return any(d.id == ch.origem_id(self.doc) for d in ed.documentos)

    def mostrar_sobreposicao(self, nome: str, sobreposicao) -> None:
        """Desenha por cima do documento as linhas e os textos de `sobreposicao` (`lajes.visualizar.Sobreposicao`;
        None apaga a de `nome`). Os itens não entram na seleção nem no snap."""
        from PySide6.QtGui import QFont, QTransform
        sobre = self.__dict__.setdefault("_sobreposicoes", {})
        for item in sobre.pop(nome, []):
            if item.scene() is not None:
                self.cena.removeItem(item)
        if sobreposicao is None:
            return
        itens = []
        for linha in sobreposicao.linhas:
            pontos, cor = linha[0], linha[1]
            largura = float(linha[2]) if len(linha) > 2 else 1.4      # px de tela (brilho de seleção: mais larga)
            caminho = QPainterPath()
            caminho.moveTo(*pontos[0])
            for q in pontos[1:]:
                caminho.lineTo(*q)
            item = QGraphicsPathItem(caminho)
            caneta = QPen(QColor(cor), largura)
            caneta.setCosmetic(True)
            item.setPen(caneta)
            item.setZValue(Z_SELECAO - 0.5)
            self.cena.addItem(item)
            itens.append(item)
        for texto, ponto, angulo, altura, cor in sobreposicao.textos:
            fonte = QFont("Romans")
            fonte.setPointSizeF(10.0)
            txt = TextoCad(texto)
            txt.setFont(fonte)
            txt.setBrush(QColor(cor))
            r = txt.boundingRect()
            txt.setTransform(QTransform().rotate(-math.degrees(angulo))
                             .translate(-r.width() / 2, -txt.linha_de_base()))   # meio da base (06/12/2026)
            self.cena.addItem(txt)
            self._anotacao(txt, altura, fonte)
            txt.setPos(*ponto)
            txt.setZValue(Z_SELECAO - 0.4)
            itens.append(txt)
        sobre[nome] = itens

    def sobreposicao_ativa(self, nome: str) -> bool:
        return bool(self.__dict__.get("_sobreposicoes", {}).get(nome))

    def redesenhar(self) -> None:
        """Refaz o desenho inteiro (abrir, escala, fôrmas). As edições refazem só os objetos tocados (`_atualizar`)."""
        for ident in list(self.itens):
            self._remover_item(ident)
        self._renumerar()
        visiveis, travados, livres = self._niveis()
        antes = list(self.selecionados)
        self.selecionados = [k for k in self.selecionados if self._livre(k, livres)]   # apagado, desfeito, travado
        with self._cores_do_redesenho():
            for o in self.doc.objetos:
                if o.nivel in visiveis and not self._so_na_prancha(o) and not self._oculto(o):
                    self._desenhar_objeto(o, self._ordem[o.id], travados, livres)
        self._imagens_da_perspectiva()
        self._fundo_do_ampliado()
        self._depois_de_desenhar(antes)

    edificio_perspectiva = None          # o edifício do documento da perspectiva (o editor da folha põe)
    DPI_PERSPECTIVA = 100                # a imagem de fundo no editor (a folha e a emissão usam as delas)

    def _imagens_da_perspectiva(self) -> None:
        """28/11/2026 (pedido de mover as vistas 3D e pôr chamadas na prancha): no documento da perspectiva, a imagem
        de cada figura no fundo, dentro da moldura, para as chamadas novas apontarem para a peça certa."""
        from PySide6.QtGui import QPixmap, QTransform
        from PySide6.QtWidgets import QGraphicsPixmapItem

        from estructo.desenho import perspectivas_folha as pf
        for item in getattr(self, "_itens_imagem", []):
            if item.scene() is self.cena:
                self.cena.removeItem(item)
        self._itens_imagem = []
        if self.edificio_perspectiva is None or not pf.e_perspectiva(self.doc):
            return
        estilo = pf.estilo_do_documento(self.doc)
        estilo.dpi = self.DPI_PERSPECTIVA
        k = 1000.0 / self.doc.escala
        memo: dict = {}
        for f in pf.figuras(self.doc):
            x0, y0, x1, y1 = f.caixa
            try:
                caminho = pf.arquivo_da_figura(self.edificio_perspectiva, f, estilo, (x1 - x0) * k, (y1 - y0) * k,
                                               memo)
            except Exception:  # noqa: BLE001 — sem renderizador: fica só a moldura
                caminho = None
            pm = QPixmap(caminho) if caminho else QPixmap()
            if pm.isNull():
                continue
            item = QGraphicsPixmapItem(pm)
            # m do modelo, y para cima (a vista inverte): a imagem entra de cabeça para baixo e volta na inversão
            item.setTransform(QTransform((x1 - x0) / pm.width(), 0.0, 0.0, -(y1 - y0) / pm.height(), x0, y1))
            item.setZValue(-1000.0)
            if not self.modo_plotagem and self.fundo_escuro:
                item.setOpacity(0.4)         # no fundo preto do editor, as chamadas brancas continuam legíveis
            self.cena.addItem(item)
            self._itens_imagem.append(item)

    OPACIDADE_FUNDO_AMPLIADO = 0.55     # o traçado do original no editor do ampliado: visível, mas atrás
    ESPESSURA_INTERRUPCAO_PX = 1.4      # a linha de interrupção no editor (cosmética, como as sobreposições)

    def _fundo_do_ampliado(self) -> None:
        """Chamada de detalhe (04/12/2026): no editor do detalhe ampliado, o traçado vivo do original recortado na
        região fica no fundo, nas cores do CAD e esmaecido, sem seleção; os traços dele dão snap (`_snaps_do_fundo`),
        para cotar e chamar os elementos do original. As anotações do ampliado ficam por cima."""
        from estructo.desenho import chamada_detalhe as ch
        for item in getattr(self, "_itens_fundo", []) + [getattr(self, "_item_interrupcao", None)]:
            if item is not None and item.scene() is self.cena:
                self.cena.removeItem(item)
        self._itens_fundo = []
        self._snaps_do_fundo = []
        self._item_interrupcao = None
        ed = self.edificio_perspectiva
        if ed is None or not ch.e_ampliado(self.doc):
            return
        original = next((d for d in ed.documentos if d.id == ch.origem_id(self.doc)), None)
        if original is None:
            return
        criterios = getattr(self, "criterios", None)
        segmentos = []
        self._desenhar_fundo_do_ampliado(ch, original, criterios, segmentos)
        # CD.3: a linha de interrupção no lugar do retângulo do limite (sem o recorte, o contorno sem zigue-zague)
        self._interrupcao_do_ampliado(ch, segmentos)

    def _interrupcao_do_ampliado(self, ch, segmentos) -> None:
        """A linha de interrupção do ampliado (`chamada_detalhe.contorno_de_interrupcao`, a mesma da folha): cinza
        médio (ACI 8), opaca, acima do fundo e abaixo das anotações, sem seleção nem snap. Some com o nível do limite."""
        from ezdxf.colors import aci2rgb
        if ch.NIVEL_LIMITE not in self._niveis()[0]:
            return
        pts = ch.contorno_de_interrupcao(self.doc, segmentos)
        caminho = QPainterPath()
        caminho.moveTo(*pts[0])
        for q in pts[1:]:
            caminho.lineTo(*q)
        caminho.closeSubpath()
        item = QGraphicsPathItem(caminho)
        caneta = QPen(QColor(*aci2rgb(ch.COR_RUPTURA)), self.ESPESSURA_INTERRUPCAO_PX)
        caneta.setCosmetic(True)
        item.setPen(caneta)
        item.setZValue(-999.0)
        item.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        self.cena.addItem(item)
        self._item_interrupcao = item

    def _desenhar_fundo_do_ampliado(self, ch, original, criterios, segmentos) -> None:
        """O traçado do original recortado, no fundo; `segmentos` recebe os traços dele (mm do modelo)."""
        try:
            import ezdxf
            from ezdxf.addons.drawing import Frontend, RenderContext
            from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration
            from PySide6.QtGui import QTransform
            from PySide6.QtWidgets import QGraphicsScene

            from estructo.desenho.fonte_romans import registrar_no_ezdxf
            from estructo_ui.folha.desenho_vista import _fundo
            registrar_no_ezdxf()
            dxf = ezdxf.new("R2018", setup=True)
            segmentos += ch.recorte_no_dxf(dxf, original, ch.regiao(self.doc), self.doc.escala / float(original.escala),
                                           criterios, k=float(self.doc.escala))
            temporaria = QGraphicsScene()
            Frontend(RenderContext(dxf), _fundo(None)(temporaria),
                     config=Configuration(color_policy=ColorPolicy.COLOR, background_policy=BackgroundPolicy.BLACK)
                     ).draw_layout(dxf.modelspace(), finalize=True)
            itens = [i for i in temporaria.items(Qt.SortOrder.AscendingOrder) if i.parentItem() is None]
            self._snaps_do_fundo = [dd.ObjetoDesenho(primitiva=p)
                                    for p in ch.primitivas_do_recorte(original, ch.regiao(self.doc), criterios)]
        except Exception:  # noqa: BLE001 (sem o fundo, o editor continua com as anotações)
            return
        if not itens:
            return
        from PySide6.QtWidgets import QGraphicsItemGroup
        grupo = QGraphicsItemGroup()
        for item in itens:
            temporaria.removeItem(item)
            grupo.addToGroup(item)
        grupo.setTransform(QTransform(0.001, 0.0, 0.0, 0.001, 0.0, 0.0))     # mm do modelo → m do documento
        grupo.setZValue(-1000.0)
        grupo.setOpacity(self.OPACIDADE_FUNDO_AMPLIADO)
        grupo.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        self.cena.addItem(grupo)
        self._itens_fundo = [grupo]

    def _atualizar(self, ids) -> None:
        """P.1e3: refaz só os itens dos objetos `ids` (criados, alterados, apagados ou com a seleção trocada), para a
        edição não depender do tamanho do desenho (condição de revisão do ADR-0007: até 100 ms com 16 mil traços)."""
        ids = set(ids)
        if not ids:
            return
        # P.3g2: a tabela de ferros e o resumo saem dos ferros: quando a edição toca um ferro (criado, alterado ou
        # apagado; `_objetos` ainda é o mapa de antes), as tabelas vêm junto
        agora = {o.id: o for o in self.doc.objetos}
        if any(getattr(m.get(k), "ferro", None) is not None for k in ids for m in (agora, self._objetos)):
            ids |= {o.id for o in self.doc.objetos if o.tabela is not None}
        if not self._ordenar_tocados(ids):
            self.redesenhar()
            return
        visiveis, travados, livres = self._niveis()
        antes = list(self.selecionados)
        self.selecionados = [k for k in self.selecionados if self._livre(k, livres)]
        with self._cores_do_redesenho():
            for ident in ids:
                self._remover_item(ident)
                o = self._objetos.get(ident)
                if o is not None and o.nivel in visiveis and not self._so_na_prancha(o) and not self._oculto(o):
                    self._desenhar_objeto(o, self._ordem[ident], travados, livres)
        self._depois_de_desenhar(antes)

    # --- seleção --------------------------------------------------------------------------------------------------
    @staticmethod
    def _ident(item) -> str:
        """O ID do objeto do item; o texto ou o símbolo de uma anotação leva ao da raiz dela."""
        while item is not None:
            if item.data(0):
                return item.data(0)
            item = sel.pai_do_item(item)
        return ""

    def selecionar(self, ids, somar: bool = False) -> None:
        """Troca a seleção; com `somar` (Shift), o objeto já selecionado sai e o novo entra (alterna)."""
        livres = self._niveis()[2]
        if getattr(self, "so_armaduras", False) and len(ids) == 1:    # o texto inteiro, não a palavra (23/11/2026)
            ids = cd.bloco_do_texto(self.doc, ids[0])
        ids = cd.da_mesma_faixa_vazia(self.doc, ids)              # a faixa vazia com os círculos (24/11/2026 23h12)
        novos = [k for k in ids if self._livre(k, livres)]
        antes = list(self.selecionados)
        if somar:
            fica = [k for k in self.selecionados if k not in novos]
            self.selecionados = fica + [k for k in novos if k not in self.selecionados]
        else:
            self.selecionados = list(dict.fromkeys(novos))
        self._atualizar(set(antes) ^ set(self.selecionados))
        if not set(antes) ^ set(self.selecionados):
            self._mostrar_grips_vertice()
        self.apagar_pre_selecao()
        self.selecaoMudou.emit(list(self.selecionados))

    def duplo_clique(self, pos) -> bool:
        """Duplo clique no ferro, fora de comando: seleciona-o e avisa (`ferroDuploClique`) quem edita o documento."""
        if self.modo_plotagem or self.ferramenta is not None:
            return False
        ident = self.objeto_no_pixel(pos)
        o = next((x for x in self.doc.objetos if x.id == ident), None) if ident else None
        titulo = ident if o is not None and cd.e_titulo(self.doc, o) else ""
        if not ident:      # o título fica em nível travado e não se pega com o clique: procura pelo retângulo do texto
            titulo = cd.titulo_no_ponto(self.doc, self._modelo_no_pixel(float(pos.x()), float(pos.y())))
        if titulo:
            self.tituloDuploClique.emit(titulo)
            return True
        if o is not None and o.anotacao is not None and o.anotacao.tipo == "Chamada" and o.anotacao.estilo in ("ferro", "tag"):
            # tag do ferro (23/11/2026 19h48): o texto à direita do clique desce para a 2ª linha, centrado
            from estructo.desenho.ferramentas_ferro import quebrar_tag_no_ponto
            self.comando_documento(quebrar_tag_no_ponto, ident, self._modelo_no_pixel(float(pos.x()), float(pos.y())))
            self.selecionar([ident])
            return True
        if o is not None and o.ferro is None and o.anotacao is not None and o.anotacao.tipo == "Texto":
            self.selecionar([ident])
            self.textoDuploClique.emit(ident)
            return True
        if o is None or o.ferro is None:
            return False
        self.selecionar([ident])
        self.ferroDuploClique.emit(ident)
        return True

    def suavizar_linhas(self, ligar: bool) -> None:
        """Liga/desliga a suavização do traço na tela (os textos seguem suavizados)."""
        from PySide6.QtGui import QPainter
        self.canvas.setRenderHint(QPainter.RenderHint.Antialiasing, bool(ligar))
        self.canvas.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        self.canvas.viewport().update()

    def acoes_de_contexto(self, ident: str) -> list:
        """[(texto, ação)] do menu do botão direito no ferro. Pedido do Eng. Rodrigo (24/11/2026 22h41): com dois ferros
        selecionados, o botão direito sobre um deles dá Duplicar, Juntar, Agrupar e Apagar (a seleção fica); com um,
        Duplicar, Apagar e «Adicionar à faixa» (23/11/2026 12h35). Quem abriu a vista faz a ação (`ao_menu(acao,
        ids)`); sem ela, Duplicar e Apagar vão pelo documento."""
        o = next((x for x in self.doc.objetos if x.id == ident), None) if ident else None
        if o is None or o.ferro is None or self.modo_plotagem:
            return []
        por_id = {x.id: x for x in self.doc.objetos}
        if ident in self.selecionados:
            ids = [i for i in self.selecionados if i in por_id and por_id[i].ferro is not None]
        else:
            ids = [ident]
        if len(ids) > 1:
            # só ferros da mesma camada juntos (Eng. Rodrigo, 24/11/2026 23h11): negativo com negativo, positivo com
            # positivo, estribo com estribo; misturados, o menu é o do ferro clicado sozinho
            from estructo.desenho.ferramentas_ferro import categoria_do_ferro
            if len({categoria_do_ferro(self.doc, por_id[i].ferro) for i in ids}) > 1:
                ids = [ident]

        def fazer(acao):
            def rodar():
                self.selecionar(list(ids))
                if self.ao_menu is not None and self.ao_menu(acao, list(ids)):
                    return
                if acao == "duplicar":
                    for i in ids:
                        self.duplicarPedido.emit(i)
                elif acao == "apagar":
                    if self.ao_apagar is None or not self.ao_apagar(list(ids)):
                        self.comando(cd.apagar_e_renumerar)
                elif acao == "faixa":
                    self.iniciar_ferramenta("Adicionar à faixa")
            return rodar
        acoes = [("Duplicar", fazer("duplicar"))]
        if len(ids) == 2:
            acoes += [("Juntar", fazer("juntar")), ("Agrupar", fazer("agrupar"))]
        acoes.append(("Apagar", fazer("apagar")))
        if len(ids) == 1 and cd.aceita_faixa(self.doc, por_id[ids[0]]):   # viga/pilar: não a longitudinal gerada
            acoes.append(("Adicionar à faixa", fazer("faixa")))
        return acoes

    def menu_de_contexto(self, pos) -> bool:
        if self.ferramenta is not None:
            return False
        acoes = self.acoes_de_contexto(self.objeto_no_pixel(pos))
        if not acoes:
            return False
        from PySide6.QtWidgets import QMenu
        menu = QMenu(self)
        for texto, acao in acoes:
            menu.addAction(texto, acao)
        menu.exec(self.canvas.mapToGlobal(pos.toPoint()))
        return True

    def objeto_no_pixel(self, pos) -> str:
        """O objeto que o clique escolhe (pedido do Eng. Rodrigo, 27/11/2026 12h12: «às vezes tenho que clicar mais de
        uma vez sobre um ferro»). Só os SELECIONÁVEIS (no editor de armaduras, ferros e os textos deles) a até
        `RAIO_CLIQUE_PX` do traço desenhado, e o mais perto pela geometria do traço. Antes valia o item de cima no
        pixel pela forma do Qt, que engorda o traço pela caneta: o contorno da peça, a um cobrimento do ferro e
        desenhado por cima, era o escolhido, a seleção o descartava e o clique não pegava nada."""
        px, py = round(pos.x()), round(pos.y())
        r = sel.RAIO_CLIQUE_PX
        ponto = QPointF(self.canvas.mapToScene(px, py))
        livres = self._niveis()[2]
        melhor, chave_melhor = "", None
        vistos = set()
        for item in self.canvas.items(QRect(px - r, py - r, 2 * r + 1, 2 * r + 1)):
            ident = self._ident(item)
            if not ident or ident in vistos or not self._livre(ident, livres):
                continue
            vistos.add(ident)
            raiz = self.itens.get(ident)
            if raiz is None:
                continue
            traco, texto = (x * self._escala for x in self._distancia_ao_desenho(raiz, ponto))     # em pixels
            # o clique sobre o traço vale mais que dentro da caixa de um texto (a chamada de um ferro fica sobre o
            # vizinho): o texto conta como meio raio
            d = min(traco, max(texto, r / 2.0))
            if d > r:
                continue
            o = self._objetos.get(ident)
            chave = (round(d, 3), 0 if o is not None and o.ferro is not None else 1, -raiz.zValue())
            if chave_melhor is None or chave < chave_melhor:
                melhor, chave_melhor = ident, chave
        return melhor

    @staticmethod
    def _distancia_ao_desenho(raiz, ponto: QPointF) -> tuple[float, float]:
        """(ao traço, ao texto): distâncias (cena) do ponto ao traço desenhado do objeto (o caminho, não a forma
        engordada pela caneta) e ao retângulo dos textos dele (0 dentro)."""
        melhor = texto = math.inf
        for i in [raiz, *sel.descendentes(raiz)]:
            if not i.isVisible():
                continue
            if isinstance(i, TextoCad) or i.__class__.__name__ == "QGraphicsSimpleTextItem":
                r = i.mapToScene(i.boundingRect()).boundingRect()
                dx = max(r.left() - ponto.x(), 0.0, ponto.x() - r.right())
                dy = max(r.top() - ponto.y(), 0.0, ponto.y() - r.bottom())
                texto = min(texto, math.hypot(dx, dy))
            elif isinstance(i, QGraphicsPathItem) and not i.path().isEmpty():
                for poligono in i.path().toSubpathPolygons(i.sceneTransform()):
                    pts = [(q.x(), q.y()) for q in poligono]
                    if len(pts) == 1:
                        melhor = min(melhor, math.dist(pts[0], (ponto.x(), ponto.y())))
                    for a, b in zip(pts, pts[1:]):
                        melhor = min(melhor, sel._distancia_segmento((ponto.x(), ponto.y()), a, b))
        return melhor, texto

    # --- a metálica (MET.30) ----------------------------------------------------------------------------------------
    def partes_da_metalica(self, d):
        from estructo.desenho import cotas_metalica as cm
        return cm.partes(self.doc, d)

    # --- grips de vértice -----------------------------------------------------------------------------------------
    BLOCO_DE_TEXTO = "\x00bloco"

    def _ponto_do_bloco(self) -> tuple | None:
        """O grip do texto do ferro (grips do TQS V26 «no meio e no texto», 28/11/2026): com um bloco de texto inteiro
        escolhido (a chamada «2 N1 ø 16 C=154»), o ponto de inserção da primeira palavra; None se não é isso."""
        if len(self.selecionados) < 2:
            return None
        objs = {o.id: o for o in self.doc.objetos}
        textos = [objs.get(k) for k in self.selecionados]
        if not all(o is not None and o.anotacao is not None and o.anotacao.tipo == "Texto" and o.anotacao.pontos
                   for o in textos):
            return None
        if set(cd.bloco_do_texto(self.doc, self.selecionados[0])) != set(self.selecionados):
            return None
        primeiro = min(textos, key=lambda o: float(o.anotacao.pontos[0][0]))
        return tuple(map(float, primeiro.anotacao.pontos[0]))

    def _dif_do_grip(self, ident: str, k: int, ponto, **opcoes):
        """A diferença do grip levado ao ponto: o vértice (`mover_vertice`) ou, no grip do bloco de texto, o bloco
        inteiro transladado."""
        if ident == self.BLOCO_DE_TEXTO:
            p0 = self._ponto_do_bloco()
            if p0 is None:
                raise cd.ComandoRecusado("escolha o texto inteiro do ferro")
            return cd.mover(self.doc, list(self.selecionados), ponto[0] - p0[0], ponto[1] - p0[1])
        opcoes.setdefault("alinhado", self.grips_alinhados)
        return cd.mover_vertice(self.doc, ident, k, ponto, **opcoes)

    def vertices_do_grip(self) -> tuple[str, list] | None:
        """O objeto selecionado sozinho e os pontos dele (círculo e arco: o centro); o bloco de texto do ferro inteiro
        escolhido, o grip dele (`_ponto_do_bloco`)."""
        if getattr(self, "so_armaduras", False):
            p = self._ponto_do_bloco()
            if p is not None:
                return self.BLOCO_DE_TEXTO, [p]
        if len(self.selecionados) != 1:
            return None
        o = next((x for x in self.doc.objetos if x.id == self.selecionados[0]), None)
        if o is None:
            return None
        if o.ferro is not None:                  # P.3d4: vértices do eixo e pontas da faixa
            from estructo.desenho.ferro_desenho import pontos_do_grip
            return o.id, [tuple(q) for q in pontos_do_grip(o.ferro)]
        if o.tabela is not None:                 # P.3g2: a origem
            return o.id, [tuple(o.tabela.origem)]
        return o.id, [tuple(q) for q in (o.primitiva or o.anotacao).pontos]

    def _mostrar_grips_vertice(self) -> None:
        gr.remover_itens(self.cena, self.grips_vertice)
        self.grips_vertice = []
        alvo = self.vertices_do_grip()
        if alvo is not None:
            self.grips_vertice = self.criar_grips(alvo[1], COR_SELECAO, z=Z_GRIP)
            o = next((x for x in self.doc.objetos if x.id == alvo[0]), None)
            if o is not None and o.ferro is not None:        # a forma que não se desenha não tem grips (24/11/2026)
                from estructo.desenho.ferro_desenho import grips_escondidos
                fora = grips_escondidos(o.ferro)
                if fora:
                    gr.remover_itens(self.cena, [g for g in self.grips_vertice if g.data(2) in fora])
                    self.grips_vertice = [g for g in self.grips_vertice if g.data(2) not in fora]

    # --- comandos -------------------------------------------------------------------------------------------------
    def executar(self, dif: cd.DiferencaDocumento) -> bool:
        """Executa pelo histórico; recusado, avisa e não muda nada."""
        try:
            feito = self.historico.executar(dif)
        except cd.ComandoRecusado as erro:
            # revisão de 27/11/2026: a recusa da validação vem com o id interno do objeto («objeto 3dcc5e8ad794: ...»)
            import re
            self.comandoRecusado.emit(re.sub(r"objeto [0-9a-f]{6,}: ", "", str(erro)))
            return False
        if feito:
            dif = self.historico.desfazer_pilha[-1]       # CD.4: com as tags vivas que o histórico acrescentou
            tocados = _ids_da_diferenca(dif)
            criados = [e.id for e in dif.criados]
            if criados:
                tocados |= set(self.selecionados)
                self.selecionados = criados
            self._refazer_desenho(dif, tocados)
            self.documentoMudou.emit()
            # o ferro novo ou editado (grip, dobra, bitola, quebra) no detalhe calculado da viga vai à armação
            # (24/11/2026: os cortes seguem o croqui)
            if self.ao_criar is not None and (criados or any(
                    e.depois is not None and e.depois.ferro is not None for e in dif.alterados)):
                self.ao_criar(dif)
                feito = bool(self.historico.desfazer_pilha) and self.historico.desfazer_pilha[-1] is dif    # recusada: voltou
        return feito

    def _refazer_desenho(self, dif: cd.DiferencaDocumento, tocados: set) -> None:
        """Só os objetos tocados; mudou o próprio documento (níveis, P.2b2), o desenho inteiro."""
        if dif.propriedades:
            if float(self.doc.escala) != float(self.escala_vista):    # «Escala 1:N» do detalhe (23/11/2026)
                self.escala_vista = float(self.doc.escala)
                self._mostrar_escala()
                self.escalaMudou.emit(int(self.doc.escala))
            self.redesenhar()
        else:
            self._atualizar(tocados)

    def comando_documento(self, planejar, *args, **kwargs) -> bool:
        """P.2b2: um comando sobre o próprio documento (níveis, nome), `planejar(doc, *args)`, com desfazer."""
        try:
            dif = planejar(self.doc, *args, **kwargs)
        except cd.ComandoRecusado as erro:
            self.comandoRecusado.emit(str(erro))
            return False
        return self.executar(dif)

    def comando(self, planejar, *args, **kwargs) -> bool:
        """Planeja um comando de `comandos_documento` sobre a seleção (`planejar(doc, ids, *args)`) e executa."""
        try:
            dif = planejar(self.doc, list(self.selecionados), *args, **kwargs)
        except cd.ComandoRecusado as erro:
            self.comandoRecusado.emit(str(erro))
            return False
        return self.executar(dif)

    # revisão de 27/11/2026: depois de uma ação no modelo feita do editor (apagar barra da viga, grampo...), o Ctrl+Z com
    # a pilha do editor vazia desfaz essa ação (quem abriu o editor põe aqui a função; None sem ação)
    desfazer_externo = None

    def desfazer(self) -> bool:
        if not self.historico.pode_desfazer and self.desfazer_externo is not None:
            return bool(self.desfazer_externo())
        return self._voltar(self.historico.desfazer)

    def refazer(self) -> bool:
        return self._voltar(self.historico.refazer)

    def _voltar(self, acao) -> bool:
        try:
            dif = acao()
        except cd.ComandoRecusado as erro:
            self.comandoRecusado.emit(str(erro))
            return False
        if dif is None:
            return False
        self._soltar_grip()                      # o vértice preso ao cursor pode não existir mais
        self._refazer_desenho(dif, _ids_da_diferenca(dif))
        self.documentoMudou.emit()
        return True

    # --- mouse ----------------------------------------------------------------------------------------------------
    def _antes_de_plotar(self) -> None:
        self.ativar_selecionar()                # nas fôrmas não se desenha
        if self.selecionados:                   # as fôrmas são a folha impressa: sem seleção nem edição
            self.selecionados = []
            self.selecaoMudou.emit([])

    def alternar_plotagem(self) -> None:
        """Ctrl+P: fôrmas (a folha como sai impressa) e de volta ao modelador."""
        self.definir_estado_plotagem("modelador" if self.modo_plotagem else "formas")

    # --- ferramentas (P.2a) ---------------------------------------------------------------------------------------
    def iniciar_ferramenta(self, nome: str, **opcoes) -> bool:
        """Liga um comando de `ferramentas_documento` (Linha, Polilinha, Mover...); recusado, avisa e fica no
        Selecionar. Mover, Copiar e as outras de edição pedem a seleção antes."""
        self.ativar_selecionar()
        if self.modo_plotagem:
            return False
        opcoes.setdefault("nivel", self.nivel_corrente())
        try:
            ferramenta = fd.nova(nome, **opcoes)
        except cd.ComandoRecusado as erro:
            self.comandoRecusado.emit(str(erro))
            return False
        if hasattr(ferramenta, "edificio") and ferramenta.edificio is None:   # CD.2: a tag inteligente acha o
            ferramenta.edificio = self.edificio_perspectiva                    # original e os elementos do modelo
        if hasattr(ferramenta, "preparar"):              # ferro pela face: as faces do elemento e o cobrimento
            ferramenta.preparar(self.doc)
        self.ferramenta = ferramenta
        self.apagar_pre_selecao()
        # a ordem não importa (pedido do Eng. Rodrigo, 24/11/2026 22h39): com o ferro já selecionado, o comando o usa;
        # sem seleção, o comando pede o ferro (ou os objetos) antes e segue
        if self.selecionados and hasattr(ferramenta, "com_selecao"):
            self._passo(lambda f: f.com_selecao(self.doc, list(self.selecionados)))
            if self.ferramenta is None:
                return True
        if ferramenta.de_edicao and not self.selecionados:
            so_ferro = bool(getattr(ferramenta, "so_ferro", False))
            self.escolher_antes(("Clique no ferro" if so_ferro else "Selecione os objetos") +
                                ("" if getattr(ferramenta, "escolha_unica", False) else " (Enter conclui)"),
                                so_ferro=so_ferro, unica=bool(getattr(ferramenta, "escolha_unica", False)))
            return True
        self.pedidoMudou.emit(ferramenta.pedido)
        return True

    # --- escolher antes do comando (pedido do Eng. Rodrigo, 24/11/2026 22h39: «a ordem de utilização de um comando não
    # importa: posso estar com o ferro selecionado e então clicar no botão, ou clicar primeiro no botão e então clicar
    # no ferro a ser modificado») -----------------------------------------------------------------------------------
    _escolha = None          # (pedido, ao_escolher, só ferro, um clique só) enquanto o comando espera o objeto

    def escolher_antes(self, pedido: str, ao_escolher=None, so_ferro: bool = False, unica: bool = True) -> None:
        """O comando espera o objeto: o clique escolhe (com a pré-seleção sob o cursor); um clique só conclui a escolha,
        ou Enter/botão direito, com vários. Depois `ao_escolher()` (botões do editor) ou a ferramenta segue."""
        self._largar_pendencias()
        self._escolha = (pedido, ao_escolher, so_ferro, unica)
        self.pedidoMudou.emit(pedido)

    def _clique_na_escolha(self, pos, somar: bool) -> None:
        _pedido, _ao, so_ferro, unica = self._escolha
        ident = self.objeto_no_pixel(pos)
        if not ident or not self._no_traco(ident, pos):
            self.comandoRecusado.emit("clique sobre um ferro" if so_ferro else "clique sobre um objeto")
            return
        o = next((x for x in self.doc.objetos if x.id == ident), None)
        if o is not None and so_ferro and o.ferro is None and o.anotacao is not None:
            # como no TQS V26: o clique no texto do ferro (N1, a chamada, os valores dos trechos) escolhe o ferro
            from estructo.desenho.ferramentas_ferro import ferro_do_texto
            dono = ferro_do_texto(self.doc, tuple(self._modelo_no_pixel(float(pos.x()), float(pos.y()))))
            if dono is not None:
                o, ident = dono, dono.id
        if o is None or (so_ferro and o.ferro is None):
            self.comandoRecusado.emit("clique sobre um ferro")
            return
        self.selecionar([ident], somar=not unica or somar)
        if unica:
            self._terminar_escolha()

    def _terminar_escolha(self) -> None:
        _pedido, ao, _so, _un = self._escolha
        self._escolha = None
        self.apagar_pre_selecao()
        self.pedidoMudou.emit(self.ferramenta.pedido if self.ferramenta is not None else "")
        if ao is not None:
            ao()

    def mover_flutuante(self) -> bool:
        """F4 com seleção, como no modelador (pedido do Eng. Rodrigo, 23/11/2026, a tabela de ferros): o Mover já com o
        ponto base no cursor (sem cursor na vista, no centro da seleção); a seleção segue o mouse e o clique a larga."""
        if not self.iniciar_ferramenta("Mover"):
            return False
        base = getattr(self, "_ultimo_ponto", None)
        if base is None:
            caixas = [c for o in self.doc.objetos if o.id in set(self.selecionados)
                      for c in [dd.caixa_objeto(o)] if c is not None]
            if not caixas:
                return True
            base = ((min(c[0] for c in caixas) + max(c[2] for c in caixas)) / 2,
                    (min(c[1] for c in caixas) + max(c[3] for c in caixas)) / 2)
        self.clicar_ponto((float(base[0]), float(base[1])))
        return True

    def nivel_corrente(self) -> int:
        """O nível em que as ferramentas desenham: `nivel_atual`, se estiver visível e destravado; senão, o primeiro
        nível livre do documento (o comando recusa se não houver nenhum)."""
        livres = [n.numero for n in self.doc.niveis if n.visivel and not n.travado]
        if self.nivel_atual in livres or not livres:
            return self.nivel_atual
        return livres[0]

    def ativar_selecionar(self) -> None:
        """Esc e todo comando concluído: volta ao Selecionar (regra de 11/11/2026)."""
        self._largar_pendencias()
        self._limpar_previa()
        if self._escolha is not None:
            self._escolha = None
            self.pedidoMudou.emit("")
        if self.ferramenta is not None:
            self.ferramenta = None
            self.pedidoMudou.emit("")

    def _largar_pendencias(self) -> None:
        """O que esperava o próximo clique ou o próximo número não passa para o comando seguinte."""
        self._soltar_grip()
        self._valor_na_ferramenta = ""
        self.capturaLargada.emit()

    def _soltar_grip(self) -> None:
        """Larga o grip preso ao cursor (ou em arrasto) sem mudar nada."""
        if self._arrasto_vertice is None:
            return
        self._arrasto_vertice, self._grip_preso = None, False
        self._limpar_previa()
        if self._valor_no_grip:
            self._valor_no_grip = ""
            self.pedidoMudou.emit("")

    def _limpar_previa(self) -> None:
        remover_itens(self.cena, self._itens_previa)
        self._itens_previa = []
        for item in self.__dict__.pop("_ocultos_arrasto", []):
            item.setVisible(True)

    def _mostrar_arrasto(self, pos) -> None:
        """Grip arrastado: o ferro como vai ficar, com a chamada e os textos que andam com ele, em tempo real (pedido do
        Eng. Rodrigo, 23/11/2026: o texto se mantém centralizado enquanto o ferro estica ou encurta)."""
        self._limpar_previa()
        ident, k, inicio = self._arrasto_vertice
        if abs(pos.x() - inicio.x()) + abs(pos.y() - inicio.y()) < ARRASTO_MINIMO_PX:
            return
        ponto, _snap = self.ponto_do_cursor(pos)
        try:
            dif = self._dif_do_grip(ident, k, ponto)
        except (cd.ComandoRecusado, ValueError):
            return
        cor = QColor(COR_SELECAO)
        caneta = QPen(cor, 2.0)
        caneta.setCosmetic(True)
        ocultos = self.__dict__.setdefault("_ocultos_arrasto", [])
        for e in dif.alterados:
            o = e.depois
            if o.ferro is not None:
                item = self._item_do_ferro(o.ferro, cor)
            elif o.anotacao is not None:
                item = self.desenhar_anotacao(o.anotacao, cor)[1][0]
            elif o.primitiva is not None:                # a linha de chamada da ponta da faixa
                item = QGraphicsPathItem(caminho_da_primitiva(o.primitiva))
                self.cena.addItem(item)
            else:
                continue
            item.setPen(caneta)
            item.setZValue(Z_GRIP - 1)
            self._itens_previa.append(item)
            antigo = self.itens.get(e.id)
            if antigo is not None and antigo.isVisible():
                antigo.setVisible(False)
                ocultos.append(antigo)
            if e.id == ident and o.ferro is not None and not self._ponta_ja_cotada(ident, k):
                self._mostrar_cota_auxiliar(o.ferro, ponto)

    def _ponta_ja_cotada(self, ident: str, k: int) -> bool:
        """A ponta arrastada (vértice `k`) já tem a cota da ponta desenhada, que acompanha o grip: a auxiliar não se
        repete. A outra ponta cotada não conta (a viga cota uma ponta só da barra interna)."""
        from estructo.desenho import pecas_do_ferro as pf
        o = next((x for x in self.doc.objetos if x.id == ident), None)
        if o is None or o.ferro is None or not 0 <= k < len(o.ferro.pontos):
            return False
        vertice = tuple(map(float, o.ferro.pontos[k]))
        try:
            return any(math.dist(tuple(map(float, c.ponta)), vertice) < 1e-6 for c in pf.cotas_das_pontas(self.doc, o))
        except (AttributeError, TypeError, ValueError):
            return False

    cota_auxiliar = None

    def _mostrar_cota_auxiliar(self, ferro, ponto) -> None:
        """A cota da ponta até a face mais perto enquanto o grip anda (pedido do Eng. Rodrigo, 24/11/2026 22h41), só
        na tela, com as regras da cota da ponta solta (`desenho.cota_auxiliar`)."""
        from estructo.desenho import cota_auxiliar as ca
        pontas = [tuple(map(float, q)) for q in ferro.pontos]
        perto = min(pontas, key=lambda q: math.dist(q, ponto)) if pontas else None
        ident = self._arrasto_vertice[0] if self._arrasto_vertice is not None else ""
        cota = ca.cota_da_ponta_movida(self.doc, ferro, perto, ident) if perto is not None else None
        self.cota_auxiliar = cota
        if cota is None:
            return
        # no padrão da cota da ponta do detalhe (24/11/2026 23h11): os mesmos objetos, com a cor e o tipo de linha do
        # nível na tela, como `_desenhar_objeto` (sem entrar no documento nem no índice)
        from estructo.desenho.esquema_plotagem import cor_aci
        objetos = list(cota.objetos or ())
        # tiques e chamadas com a cor da linha da cota, como os da cota fixa (`_aci_na_tela`: os traços que cruzam a
        # linha de uma cota ficam verdes; esta linha não está no documento)
        aci_linha = self._aci_na_tela(objetos[0]) if objetos else 0
        for o in objetos:
            aci = aci_linha if o.primitiva is not None else self._aci_na_tela(o)
            cor = QColor(cor_aci(aci, True)) if aci else QColor("#00FF00")
            caneta = self.caneta_do_nivel(o.nivel, cor)
            if o.primitiva is not None:
                padrao = padrao_de_linha_na_tela(self._nome_do_nivel(o.nivel))
                if padrao:
                    caneta.setDashPattern(padrao)
                item = QGraphicsPathItem(caminho_da_primitiva(o.primitiva))
                self.cena.addItem(item)
            else:
                item = self.desenhar_anotacao(o.anotacao, cor)[1][0]
            item.setPen(caneta)
            item.setZValue(Z_GRIP - 1)
            self._itens_previa.append(item)

    def _raio_da_face(self) -> None:
        """«Perto da face» em pixels da tela, levado ao documento pelo zoom atual."""
        if self.ferramenta is not None and hasattr(self.ferramenta, "raio_face"):
            self.ferramenta.raio_face = RAIO_FACE_PX / self._escala

    def _mostrar_previa(self, cursor) -> None:
        self._limpar_previa()
        if self.ferramenta is None:
            return
        self._raio_da_face()
        caneta = QPen(QColor(self.cores["marcador"]), 1.0, Qt.PenStyle.DashLine)
        caneta.setCosmetic(True)
        self._previa_dos_objetos(cursor)
        self._previa_chamada_e_cota(cursor)
        for p in self.ferramenta.previa(cursor):
            item = QGraphicsPathItem(caminho_da_primitiva(p))
            item.setPen(caneta)
            item.setZValue(Z_GRIP - 1)
            self.cena.addItem(item)
            self._itens_previa.append(item)
        # os objetos já escolhidos pelo comando (Juntar, Agrupar, Unir: pedido do Eng. Rodrigo, 23/11/2026) ficam
        # realçados por uma faixa larga e translúcida na cor da seleção até o comando terminar
        if hasattr(self.ferramenta, "destacados"):
            cor = QColor(COR_SELECAO)
            cor.setAlpha(150)
            realce = QPen(cor, 9.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            realce.setCosmetic(True)
            for p in self.ferramenta.destacados(self.doc):
                item = QGraphicsPathItem(caminho_da_primitiva(p))
                item.setPen(realce)
                item.setZValue(Z_GRIP - 2)
                self.cena.addItem(item)
                self._itens_previa.append(item)

    def _previa_chamada_e_cota(self, cursor) -> None:
        """13/12/2026 (Eng. Rodrigo), em todos os editores: depois da ponta da chamada, a linha elástica, a ponta, o
        texto e a caixa tracejada onde ele vai ficar; nas cotas, com os pontos medidos, a linha da cota presa ao mouse
        com o número (`desenho2d.previa_chamada`, a mesma conta do modelador)."""
        from estructo import planta as pl
        from estructo_ui.desenho2d import previa_chamada as pcq
        f = self.ferramenta
        mm = pl.altura_no_modelo(1.0, self.escala_vista)
        cursor = (float(cursor[0]), float(cursor[1]))
        solido = caixa = cheios = None
        d = f.desenho_da_previa(self.doc, cursor) if hasattr(f, "desenho_da_previa") else None
        cantos = f.nuvem_da_previa(cursor) if hasattr(f, "nuvem_da_previa") else None
        if cantos is not None:                        # 20/12/2026: a nuvem de revisão até o cursor
            solido, cheios = QPainterPath(), pcq.nuvem(*cantos, mm)
        elif d is not None:
            previa = pcq.previa_do_desenho(d, cursor, mm)
            (solido, caixa), cheios = pcq.caminhos(previa), pcq.cheios(previa)
        elif hasattr(f, "cota_da_previa"):
            pedido = f.cota_da_previa(cursor)
            g = self.geometria_da_cota(*pedido) if pedido is not None else None
            if g is None:
                return
            solido, cheios = self._caminho_da_cota(g)
            solido.addPath(pcq.texto_da_cota(g, self.estilo_projeto.cota_texto_mm, mm))
        if solido is None:
            return
        cor = QColor(self.cores["marcador"])
        for caminho, estilo in ((solido, Qt.PenStyle.SolidLine), (caixa, Qt.PenStyle.DashLine)):
            if caminho is None or caminho.isEmpty():
                continue
            item = QGraphicsPathItem(caminho)
            caneta = QPen(cor, 1.0, estilo)
            caneta.setCosmetic(True)
            item.setPen(caneta)
            item.setZValue(Z_GRIP - 1)
            self.cena.addItem(item)
            self._itens_previa.append(item)
        if cheios is not None and not cheios.isEmpty():
            item = QGraphicsPathItem(cheios)
            item.setPen(Qt.PenStyle.NoPen)
            item.setBrush(cor)
            item.setZValue(Z_GRIP - 1)
            self.cena.addItem(item)
            self._itens_previa.append(item)

    def _previa_dos_objetos(self, cursor) -> None:
        """Mover, Copiar, Duplicar ferro, Rodar e Espelhar: os objetos escolhidos como vão ficar, presos ao cursor
        (pedido do Eng. Rodrigo, 24/11/2026 22h44: «ao mover um elemento, a prévia deve ficar junto ao cursor»). A
        diferença do próprio comando com o cursor no ponto final, desenhada na cor da seleção."""
        f = self.ferramenta
        if (f is None or not getattr(f, "de_edicao", False) or getattr(f, "n_pontos", 0) != 2 or len(f.pontos) != 1
                or not self.selecionados or not hasattr(f, "_planejar") or self._escolha is not None):
            return
        try:
            dif = f._planejar(self.doc, list(self.selecionados), f.pontos[0], (float(cursor[0]), float(cursor[1])))
        except (cd.ComandoRecusado, ValueError, ZeroDivisionError):
            return
        if dif is None:
            return
        cor = QColor(COR_SELECAO)
        caneta = QPen(cor, 1.5)
        caneta.setCosmetic(True)
        for e in (*dif.alterados, *dif.criados):
            o = getattr(e, "depois", None) or getattr(e, "objeto", None)
            if o is None:
                continue
            if o.ferro is not None:
                item = self._item_do_ferro(o.ferro, cor)
            elif o.anotacao is not None:
                item = self.desenhar_anotacao(o.anotacao, cor)[1][0]
            elif o.primitiva is not None:
                item = QGraphicsPathItem(caminho_da_primitiva(o.primitiva))
                self.cena.addItem(item)
            else:
                continue
            item.setPen(caneta)
            item.setZValue(Z_GRIP - 1)
            self._itens_previa.append(item)

    def _passo(self, acao) -> None:
        """Roda um passo da ferramenta (clique, Enter, fechar), executa a diferença e volta ao Selecionar no fim."""
        f = self.ferramenta
        recusa = None
        try:
            dif = acao(f)
        except (cd.ComandoRecusado, ValueError) as erro:     # ValueError: revisão de 27/11/2026, nunca escapa
            recusa = str(erro)
            dif = None
        if dif is not None:
            self.executar(dif)
        if f.terminou:
            self.ativar_selecionar()
        else:
            self.pedidoMudou.emit(f.pedido)
        if recusa is not None:           # depois do pedido, para a recusa ficar na barra (o pedido limpa a mensagem)
            self.comandoRecusado.emit(recusa)

    def clicar_ponto(self, ponto) -> None:
        """Um ponto (m, já com snap) para a ferramenta ativa."""
        if self.ferramenta is not None:
            self._valor_na_ferramenta = ""       # o clique respondeu no lugar do número começado
            self._raio_da_face()
            self._passo(lambda f: f.clicar(self.doc, self.selecionados, ponto))
            self._mostrar_previa(ponto)

    def concluir_ferramenta(self) -> None:
        """Enter ou botão direito: conclui o comando (Linha e Polilinha criam o que juntaram)."""
        if self._escolha is not None:            # termina a escolha dos objetos; sem nenhum, desiste do comando
            if self.selecionados:
                self._terminar_escolha()
            else:
                self.ativar_selecionar()
            return
        if self.ferramenta is not None:
            self._passo(lambda f: f.concluir(self.doc))

    def fechar_ferramenta(self) -> None:
        """C: fecha a polilinha (e o ferro genérico, P.3d3)."""
        if isinstance(self.ferramenta, (fd.FERRAMENTAS["Polilinha"], fd.FERRAMENTAS["Ferro genérico"])):
            self._passo(lambda f: f.fechar(self.doc))

    def desfazer_ponto(self) -> None:
        """U: tira o último ponto do comando."""
        if self.ferramenta is not None:
            self.ferramenta.desfazer_ponto()
            self.pedidoMudou.emit(self.ferramenta.pedido)

    _grip_preso = False

    def clique_esquerdo(self, pos, somar: bool = False) -> None:
        if self.modo_plotagem:
            return
        if self._grip_preso and self._arrasto_vertice is not None:
            # 2º clique do grip preso ao cursor (pedido do Eng. Rodrigo, 24/11/2026): o ponto final, com o snap
            ident, k, _inicio = self._arrasto_vertice
            self._soltar_grip()                  # com o valor digitado: não fica para o próximo grip (27/11/2026)
            ponto, _snap = self.ponto_do_cursor(pos)
            try:
                dif = self._dif_do_grip(ident, k, ponto)
            except (cd.ComandoRecusado, ValueError) as erro:
                self.comandoRecusado.emit(str(erro))
                return
            self.executar(dif)
            return
        if self._escolha is not None:            # o comando espera o objeto (24/11/2026 22h39)
            self._clique_na_escolha(pos, somar)
            return
        captura = getattr(self, "captura_clique", None)       # faixas das lajes no editor (22/11/2026)
        if captura is not None and self.ferramenta is None \
                and captura(self._modelo_no_pixel(float(pos.x()), float(pos.y())), somar):
            return
        if self.ferramenta is not None:
            ponto, _snap = self.ponto_do_cursor(pos)
            self.clicar_ponto(ponto)
            return
        alvo = self.vertices_do_grip()
        if alvo is not None:
            k = self.indice_do_grip(pos, self.grips_vertice)
            if k is not None:
                self._arrasto_vertice = (alvo[0], k, QPointF(pos))
                return
        ident = self.objeto_no_pixel(pos)
        if ident and self._no_traco(ident, pos):
            self.selecionar([ident], somar=somar)
            return
        # clique no vazio: começa a caixa de seleção (pedido do Eng. Rodrigo, 23/11/2026: «clicar e arrastar o mouse»,
        # para escolher vários ferros); sem arrasto, ao soltar, limpa a seleção como antes
        self._caixa = (QPointF(pos), somar)

    _caixa = None
    item_caixa = None

    def _no_traco(self, ident: str, pos) -> bool:
        """O clique está mesmo sobre o objeto: a até `RAIO_CLIQUE_PX` do traço, ou dentro do retângulo de um texto. A
        forma do item do Qt engorda o traço pela largura da caneta em unidades da cena (1 m na caneta cosmética), e
        o clique no vazio perto de um ferro o escolhia em vez de abrir a caixa de seleção."""
        from PySide6.QtGui import QPainterPathStroker
        item = self.itens.get(ident)
        if item is None:
            return True
        ponto = QPointF(self.canvas.mapToScene(round(pos.x()), round(pos.y())))
        traco = QPainterPathStroker()
        traco.setWidth(2.0 * sel.RAIO_CLIQUE_PX / max(self._escala, 1e-9))
        for i in [item, *sel.descendentes(item)]:
            if not i.isVisible():
                continue
            if isinstance(i, TextoCad) or i.__class__.__name__ == "QGraphicsSimpleTextItem":
                if i.mapToScene(i.boundingRect()).containsPoint(ponto, Qt.FillRule.OddEvenFill):
                    return True
            elif isinstance(i, QGraphicsPathItem) and not i.path().isEmpty():
                if traco.createStroke(i.mapToScene(i.path())).contains(ponto):
                    return True
        return False

    def _mostrar_caixa(self, pos) -> None:
        from PySide6.QtWidgets import QGraphicsRectItem
        inicio, _somar = self._caixa
        if (pos - inicio).manhattanLength() < ARRASTO_MINIMO_PX:
            if self.item_caixa is not None:
                self.item_caixa.setVisible(False)
            return
        if self.item_caixa is None or self.item_caixa.scene() is not self.cena:
            self.item_caixa = QGraphicsRectItem()
            self.item_caixa.setZValue(Z_GRIP)
            self.cena.addItem(self.item_caixa)
        retangulo, janela = self.retangulo_da_caixa(inicio, pos)
        self.pintar_caixa(self.item_caixa, retangulo, janela, "#FFFFFF" if self.fundo_escuro else COR_SELECAO)

    def ids_na_caixa(self, retangulo, janela: bool) -> list:
        """Os objetos escolhíveis que a caixa pega: janela (arrasto para a direita) os que ficam inteiros dentro;
        cruzamento (para a esquerda) os que ela toca. Na ordem do documento."""
        saida = []
        for o in self.doc.objetos:
            item = self.itens.get(o.id)
            if item is None or item.data(0) != o.id or not item.isVisible():
                continue
            if sel.pega_na_caixa(sel.formas_dos_itens([item], self.cena), retangulo, janela):
                saida.append(o.id)
        return saida

    def soltar_caixa(self, pos) -> None:
        inicio, somar = self._caixa
        self._caixa = None
        if self.item_caixa is not None:
            self.item_caixa.setVisible(False)
        if (pos - inicio).manhattanLength() < ARRASTO_MINIMO_PX:
            self.selecionar([], somar=somar)
            return
        retangulo, janela = self.retangulo_da_caixa(inicio, pos)
        ids = self.ids_na_caixa(retangulo, janela)
        if somar:
            ids = list(dict.fromkeys([*self.selecionados, *ids]))
        self.selecionar(ids)

    def captura_em_uso(self) -> bool:
        """Pedido do Eng. Rodrigo (27/11/2026 12h07): no Selecionar, as capturas só com algo selecionado ou com um
        comando em andamento (mover, copiar, grip arrastado...); com nada selecionado, o cursor não procura snap nem
        mostra o símbolo."""
        return bool(self.ferramenta is not None or self._arrasto_vertice is not None or self.selecionados)

    def mover_cursor(self, pos) -> None:
        if self.captura_em_uso():
            self._ultimo_ponto = self.ponto_do_cursor(pos)[0]
        else:
            self._ultimo_ponto = self._modelo_no_pixel(float(pos.x()), float(pos.y()))
            self.ultimo_snap = None
            self._mostrar_marcador_snap(None)
        if self._caixa is not None:
            self._mostrar_caixa(pos)
            return
        if self._escolha is not None:            # escolhendo o objeto do comando: a pré-seleção sob o cursor
            self._limpar_previa()
            self.pre_selecionar(self.objeto_no_pixel(pos))
            return
        if self.ferramenta is not None:
            self.apagar_pre_selecao()
            ponto, _snap = self.ponto_do_cursor(pos)
            self._mostrar_previa(ponto)
            return
        if self._arrasto_vertice is None:
            grip = self.grip_sob_cursor(pos, self.grips_vertice)
            self.brilhar_grip(grip)
            sob = None if grip is not None else self.objeto_no_pixel(pos)
            self.pre_selecionar(sob)
            self._dica_do_ferro(sob)
        else:
            self.apagar_pre_selecao()
            self._mostrar_arrasto(pos)

    # --- pré-seleção e marca da seleção no editor de armaduras (pedido do Eng. Rodrigo, 23/11/2026) -------------------
    # «Crie a pré-seleção igual ao modelador»; «brilho de seleção para os ferros e caixa pontilhada de seleção para
    # textos». Como o brilho da planta (`atualizar_brilho`): o que o clique escolheria brilha sob o cursor; o ferro com
    # um traço largo e claro por trás, o texto (o bloco inteiro, `bloco_do_texto`) com um retângulo pontilhado. A
    # seleção usa a mesma marca, mais forte, e o ferro e o texto selecionados guardam a cor do nível.
    ALFA_PRE, ALFA_SEL = 70, 150
    LARGURA_BRILHO_PX = 7.0
    MARGEM_CAIXA_MM = 1.0

    def _marca_propria(self, o) -> bool:
        return (bool(getattr(self, "so_armaduras", False)) and not self.modo_plotagem and o is not None
                and (o.ferro is not None or (o.anotacao is not None and o.anotacao.tipo == "Texto")))

    def _itens_da_marca(self, ids, alfa: int) -> list:
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QBrush
        cor = QColor("#FFFFFF" if self.fundo_escuro and not self.modo_plotagem else COR_SELECAO)
        cor.setAlpha(alfa)
        objetos = {o.id: o for o in self.doc.objetos}
        itens, caixa = [], None
        for ident in ids:
            o, item = objetos.get(ident), self.itens.get(ident)
            if item is None or not self._marca_propria(o):
                continue
            if o.ferro is not None:
                caminho = item.sceneTransform().map(item.path())
                for filho in item.childItems():
                    if isinstance(filho, QGraphicsPathItem):
                        caminho.addPath(filho.sceneTransform().map(filho.path()))
                brilho = QGraphicsPathItem(caminho)
                caneta = QPen(cor, self.LARGURA_BRILHO_PX)
                caneta.setCosmetic(True)
                caneta.setCapStyle(Qt.PenCapStyle.RoundCap)
                caneta.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                brilho.setPen(caneta)
                brilho.setZValue(Z_OBJETO - 0.5)          # por trás do ferro
                self.cena.addItem(brilho)
                itens.append(brilho)
            else:
                r = item.mapRectToScene(item.boundingRect() | item.childrenBoundingRect())
                caixa = r if caixa is None else caixa | r
        if caixa is not None:
            m = self.MARGEM_CAIXA_MM * self.escala_vista / 1000.0
            caminho = QPainterPath()
            caminho.addRect(QRectF(caixa).adjusted(-m, -m, m, m))
            quadro = QGraphicsPathItem(caminho)
            caneta = QPen(cor, 1.0, Qt.PenStyle.DotLine)
            caneta.setCosmetic(True)
            quadro.setPen(caneta)
            quadro.setBrush(QBrush(Qt.BrushStyle.NoBrush))
            quadro.setZValue(Z_SELECAO - 0.2)
            self.cena.addItem(quadro)
            itens.append(quadro)
        return itens

    def _remover_itens(self, itens) -> None:
        for item in itens:
            if item.scene() is not None:
                self.cena.removeItem(item)

    def _marcar_selecao(self) -> None:
        self._remover_itens(self.__dict__.get("marcas_selecao", []))
        self.marcas_selecao = self._itens_da_marca(self.selecionados, self.ALFA_SEL)
        # destaque cruzado (edição rápida de pilares do TQS V26, 28/11/2026): o ferro escolhido, ou o do texto
        # escolhido, acende também onde mais aparece (a seção e o detalhe), com a marca da pré-seleção
        self._remover_itens(self.__dict__.get("marcas_cruzadas", []))
        self.cruzados = []
        if self.selecionados and getattr(self, "so_armaduras", False) and not self.modo_plotagem:
            from estructo.desenho.ferramentas_ferro import mesma_marca
            self.cruzados = mesma_marca(self.doc, self.selecionados)
        self.marcas_cruzadas = self._brilho_das_linhas(self.cruzados, self.ALFA_PRE + 30) if self.cruzados else []

    def _brilho_das_linhas(self, ids, alfa: int) -> list:
        """O brilho largo por trás do ferro e das linhas e círculos do conjunto dele (o destaque cruzado), como o da
        pré-seleção do ferro."""
        cor = QColor("#FFFFFF" if self.fundo_escuro and not self.modo_plotagem else COR_SELECAO)
        cor.setAlpha(alfa)
        caminho = QPainterPath()
        for ident in ids:
            item = self.itens.get(ident)
            if item is None:
                continue
            for it in (item, *item.childItems()):
                if isinstance(it, QGraphicsPathItem):
                    caminho.addPath(it.sceneTransform().map(it.path()))
                elif hasattr(it, "shape"):
                    caminho.addPath(it.sceneTransform().map(it.shape()))
        if caminho.isEmpty():
            return []
        brilho = QGraphicsPathItem(caminho)
        caneta = QPen(cor, self.LARGURA_BRILHO_PX)
        caneta.setCosmetic(True)
        caneta.setCapStyle(Qt.PenCapStyle.RoundCap)
        caneta.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        brilho.setPen(caneta)
        brilho.setZValue(Z_OBJETO - 0.5)
        self.cena.addItem(brilho)
        return [brilho]

    dica = ""

    def _dica_do_ferro(self, ident) -> None:
        """Dica do ferro sob o cursor, como a edição rápida do TQS V26 (28/11/2026): «N1 1 ø 10», «Estribo N3 30 ø 5»."""
        o = next((x for x in self.doc.objetos if x.id == ident), None) if ident else None
        texto = ""
        if o is not None and o.ferro is not None and getattr(self, "so_armaduras", False):
            from estructo.desenho.ferramentas_ferro import dica_do_ferro
            texto = dica_do_ferro(o.ferro)
        if texto != self.dica:
            self.dica = texto
            self.canvas.setToolTip(texto)

    def apagar_pre_selecao(self) -> None:
        self._remover_itens(self.__dict__.get("marcas_pre", []))
        self.marcas_pre, self.pre_selecionado = [], ()

    def pre_selecionar(self, ident) -> None:
        """O brilho do que o clique escolheria (o bloco do texto); nada sob o cursor ou já selecionado: apaga."""
        if not ident or ident in self.selecionados or not getattr(self, "so_armaduras", False):
            self.apagar_pre_selecao()
            return
        ids = tuple(cd.bloco_do_texto(self.doc, ident))
        if ids == self.__dict__.get("pre_selecionado", ()):
            return
        self.apagar_pre_selecao()
        self.marcas_pre = self._itens_da_marca(ids, self.ALFA_PRE)
        self.pre_selecionado = ids if self.marcas_pre else ()

    # --- capturas: os mesmos modos e o Ortogonal do modelador (pedido do Eng. Rodrigo, 23/11/2026) ---------------
    def definir_snaps(self, ligados) -> None:
        self.snaps_ligados = {t for t in sn.normalizar_ativos(ligados) if t in sn.TIPOS_SNAP}
        self.linhas_adquiridas = ()

    def alternar_ortogonal(self) -> None:
        self.snaps_ligados = set(self.snaps_ligados) ^ {"Ortogonal"}
        self.snapsMudaram.emit(set(self.snaps_ligados))

    # pedido do Eng. Rodrigo (23/11/2026 19h46): as formas do desenho, mesmo travadas (não selecionáveis), são
    # capturáveis ao inserir linhas, hachuras, cotas e ferros; como no modelador (22/11/2026 20h48), com uma ferramenta
    # em andamento o meio, a perpendicular e o ponto mais próximo de qualquer lado entram além das capturas ligadas
    SNAPS_NAS_FORMAS = frozenset({"Ponto médio", "Perpendicular", "Mais próximo"})

    def snaps_ativos(self) -> set[str]:
        ativos = set(self.snaps_ligados)
        # pedido do Eng. Rodrigo (24/11/2026 22h38): as capturas valem também ao mover a ponta de um ferro pelo grip
        if self.ferramenta is not None or self._arrasto_vertice is not None:
            ativos |= self.SNAPS_NAS_FORMAS
        return ativos

    def referencias_perto(self, cursor, sem=()):
        """Referências dos objetos cuja caixa fica a até o raio de snap do cursor, mais as temporárias (P.1e3). `sem`:
        objetos que não dão snap (o ferro cujo grip está sendo arrastado não captura a si mesmo)."""
        r = self.raio_snap_px / self._escala
        perto = [k for k in self.indice.consultar((cursor[0] - r, cursor[1] - r, cursor[0] + r, cursor[1] + r))
                 if k not in sem and k in self._visiveis]
        objetos = [self._visiveis[k] for k in perto]
        janela = (cursor[0] - r, cursor[1] - r, cursor[0] + r, cursor[1] + r)
        for o in getattr(self, "_snaps_do_fundo", []):       # 04/12/2026: o original no fundo do ampliado
            c = caixa_do_snap(o)
            if c is not None and c[0] <= janela[2] and janela[0] <= c[2] and c[1] <= janela[3] and janela[1] <= c[3]:
                objetos.append(o)
        return self.referencias_temporarias(referencias_dos_objetos(objetos, self.doc.escala))

    def _base_do_grip(self):
        """(id, vértice vizinho) do grip arrastado: o vértice vizinho é a base do Ortogonal e da Perpendicular, como a
        ponta fixa do ferro no AutoCAD."""
        if self._arrasto_vertice is None:
            return None, None
        ident, k = self._arrasto_vertice[0], self._arrasto_vertice[1]
        o = next((x for x in self.doc.objetos if x.id == ident), None)
        if o is None:
            return ident, None
        try:
            pts = [tuple(map(float, q)) for q in dd.geometria(o).pontos]
        except (AttributeError, TypeError, ValueError):
            return ident, None
        if len(pts) < 2 or not 0 <= k < len(pts):
            return ident, None
        return ident, pts[k - 1] if k > 0 else pts[1]

    def ponto_do_cursor(self, pos):
        """Ponto (m) do cursor com os snaps do documento perto dele e das temporárias; o símbolo do snap aparece no
        ponto capturado (como no modelador)."""
        cursor = self._modelo_no_pixel(float(pos.x()), float(pos.y()))
        base = self.ferramenta.pontos[-1] if self.ferramenta is not None and self.ferramenta.pontos else None
        sem = ()
        if self.ferramenta is None:
            ident, vizinho = self._base_do_grip()
            if ident is not None:
                sem, base = (ident,), vizinho
        ponto, snap = self.capturar(cursor, self.referencias_perto(cursor, sem), base)   # base: Ortogonal, Perpendicular
        self.ultimo_snap = snap
        self._mostrar_marcador_snap(snap)
        return ponto, snap

    ultimo_snap = None
    item_marcador_snap = None

    def _mostrar_marcador_snap(self, snap) -> None:
        """O símbolo do modo de captura no ponto capturado (os do modelador, J.19), do tamanho fixo da tela."""
        from PySide6.QtWidgets import QGraphicsItem
        from estructo_ui.planta.vista import _marcador
        if snap is None or self.modo_plotagem:
            if self.item_marcador_snap is not None and self.item_marcador_snap.scene() is self.cena:
                self.item_marcador_snap.setVisible(False)
            return
        if self.item_marcador_snap is None or self.item_marcador_snap.scene() is not self.cena:
            self.item_marcador_snap = QGraphicsPathItem()
            self.item_marcador_snap.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
            self.item_marcador_snap.setZValue(Z_GRIP + 1)
            self.cena.addItem(self.item_marcador_snap)
        caneta = QPen(QColor(self.cores["marcador"]), 1.6)
        caneta.setCosmetic(True)
        self.item_marcador_snap.setPen(caneta)
        self.item_marcador_snap.setPath(_marcador(snap.tipo))
        self.item_marcador_snap.setPos(*snap.ponto)
        self.item_marcador_snap.setVisible(True)

    def soltar_esquerdo(self, pos) -> None:
        if self._caixa is not None:
            self.soltar_caixa(pos)
            return
        if self._arrasto_vertice is None:
            return
        ident, k, inicio = self._arrasto_vertice
        self._arrasto_vertice = None
        self._limpar_previa()
        if abs(pos.x() - inicio.x()) + abs(pos.y() - inicio.y()) < ARRASTO_MINIMO_PX:
            # clique sem arrasto no grip (pedido do Eng. Rodrigo, 24/11/2026): o grip fica preso ao cursor, deslizando,
            # até o clique no ponto final (com os snaps de face, vértice, meio...); Esc solta sem mudar nada
            self._arrasto_vertice, self._grip_preso = (ident, k, inicio), True
            return
        ponto, _snap = self.ponto_do_cursor(pos)
        try:
            dif = self._dif_do_grip(ident, k, ponto)
        except (cd.ComandoRecusado, ValueError) as erro:
            self.comandoRecusado.emit(str(erro))
            return
        self.executar(dif)

    # --- valor digitado no grip preso (pedido do Eng. Rodrigo, 24/11/2026 23h23): «clicar numa ponta do ferro para
    # estender e em seguida digitar um valor (ex.: 100) move a ponta na direção do mouse pelo valor digitado»; «o mesmo
    # vale para faixas de estribos». O valor é na unidade de coordenada da tela (cm por padrão) --------------------------
    _valor_no_grip = ""

    def _digitar_no_grip(self, evento) -> bool:
        texto = evento.text()
        if evento.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self._valor_no_grip:
            valor, self._valor_no_grip = self._valor_no_grip, ""
            try:
                self.estender_grip_por(float(valor.replace(",", ".")))
            except ValueError:
                self.comandoRecusado.emit(f"valor inválido: {valor}")
            return True
        if evento.key() == Qt.Key.Key_Backspace and self._valor_no_grip:
            self._valor_no_grip = self._valor_no_grip[:-1]
        elif texto and (texto.isdigit() or (texto in ",." and not any(c in self._valor_no_grip for c in ",."))):
            self._valor_no_grip += texto
        else:
            return False
        self.pedidoMudou.emit(f"Distância: {self._valor_no_grip} (Enter aplica, Esc cancela)")
        return True

    _valor_na_ferramenta = ""

    def _digitar_na_ferramenta(self, evento) -> bool:
        """O número digitado em resposta ao pedido da ferramenta (TQS V26: «Valor a esticar/encurtar (cm) ou pto
        final»): dígitos, sinal e vírgula juntam o valor; Enter o aplica pela `valor()` da ferramenta."""
        f = self.ferramenta
        if f is None or not getattr(f, "aceita_valor", False) or not getattr(f, "pontos", None):
            self._valor_na_ferramenta = ""
            return False
        texto, atual = evento.text(), self._valor_na_ferramenta
        if evento.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and atual:
            self._valor_na_ferramenta = ""
            try:
                numero = float(atual.replace(",", "."))
            except ValueError:
                self.comandoRecusado.emit(f"valor inválido: {atual}")
                return True
            self._passo(lambda fe: fe.valor(self.doc, self.selecionados, numero))
            return True
        if evento.key() == Qt.Key.Key_Backspace and atual:
            self._valor_na_ferramenta = atual[:-1]
        elif texto and (texto.isdigit() or (texto in "-+" and not atual)
                        or (texto in ",." and not any(c in atual for c in ",."))):
            self._valor_na_ferramenta += texto
        else:
            return False
        self.pedidoMudou.emit(f"{f.pedido}: {self._valor_na_ferramenta} (Enter aplica)")
        return True

    def _direcao_do_grip(self, ferro, k: int, p0, cursor):
        """A direção em que o grip anda: no ferro alinhado, a do trecho que termina no vértice (ou a da linha da faixa,
        na ponta dela), no sentido do mouse; nos outros, a do mouse."""
        mouse = (cursor[0] - p0[0], cursor[1] - p0[1])
        eixo = None
        n = len(ferro.pontos)
        if ferro.faixa is not None and k in (n, n + 1):
            a, b = ferro.faixa[0], ferro.faixa[1]
            eixo = (b[0] - a[0], b[1] - a[1])
        elif self.grips_alinhados and not ferro.fechada and n >= 2 and 0 <= k < n:
            viz = ferro.pontos[k - 1] if k == n - 1 else ferro.pontos[k + 1] if k == 0 else None
            if viz is not None:
                eixo = (p0[0] - viz[0], p0[1] - viz[1])
        if eixo is not None and math.hypot(*eixo) > 1e-12:
            m = math.hypot(*eixo)
            u = (eixo[0] / m, eixo[1] / m)
            return u if mouse[0] * u[0] + mouse[1] * u[1] >= 0 else (-u[0], -u[1])
        m = math.hypot(*mouse)
        return None if m < 1e-12 else (mouse[0] / m, mouse[1] / m)

    def estender_grip_por(self, valor) -> bool:
        """A ponta do grip preso anda `valor` (unidade de coordenada da tela) na direção do mouse, sem encaixe no
        cobrimento (o valor é exato)."""
        from estructo.desenho import ferro_desenho as fdz
        if self._arrasto_vertice is None:
            return False
        ident, k, _inicio = self._arrasto_vertice
        o = next((x for x in self.doc.objetos if x.id == ident), None)
        if o is None:
            return False
        pontos = fdz.pontos_do_grip(o.ferro) if o.ferro is not None else None
        if not pontos or not 0 <= k < len(pontos):
            self.comandoRecusado.emit("o valor digitado vale para a ponta do ferro ou da faixa")
            return False
        p0 = tuple(map(float, pontos[k]))
        cursor = getattr(self, "_ultimo_ponto", None) or p0
        u = self._direcao_do_grip(o.ferro, k, p0, cursor)
        if u is None:
            self.comandoRecusado.emit("leve o mouse para o lado em que a ponta deve andar")
            return False
        _t, d = self.entrada_em_metros(("distancia", float(valor)))
        alvo = (p0[0] + u[0] * d, p0[1] + u[1] * d)
        self._arrasto_vertice, self._grip_preso = None, False
        self._limpar_previa()
        try:
            dif = self._dif_do_grip(ident, k, alvo, cobrimento=False)
        except (cd.ComandoRecusado, ValueError) as erro:
            self.comandoRecusado.emit(str(erro))
            return False
        self.pedidoMudou.emit("")
        self.executar(dif)
        return True

    def keyPressEvent(self, evento) -> None:  # noqa: N802
        ctrl = bool(evento.modifiers() & Qt.KeyboardModifier.ControlModifier)
        if ctrl and evento.key() == Qt.Key.Key_Z:
            self.desfazer()
        elif ctrl and evento.key() == Qt.Key.Key_Y:
            self.refazer()
        elif ctrl and evento.key() == Qt.Key.Key_P:
            self.alternar_plotagem()
        elif evento.key() == Qt.Key.Key_Delete and self.selecionados and self.ferramenta is None:
            # o ferro sai inteiro (pedido do Eng. Rodrigo, 23/11/2026); no detalhe calculado da viga, a barra sai da
            # armação e o detalhe se refaz, com a seção transversal (`ao_apagar`, 24/11/2026)
            if self.ao_apagar is None or not self.ao_apagar(list(self.selecionados)):
                self.comando(cd.apagar_e_renumerar)
        elif self._grip_preso and self._arrasto_vertice is not None and self._digitar_no_grip(evento):
            pass                                 # o valor digitado no grip preso (24/11/2026 23h23)
        elif self._digitar_na_ferramenta(evento):
            pass                                 # o valor em resposta ao pedido, como no TQS (28/11/2026)
        elif (self.ferramenta is not None and not ctrl and evento.text() and hasattr(self.ferramenta, "opcao")
              and self.ferramenta.opcao(evento.text())):
            self.pedidoMudou.emit(self.ferramenta.pedido)   # W, C, R, A, P da escolha das barras (TQS V26)
        elif evento.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and (self.ferramenta is not None
                                                                        or self._escolha is not None):
            self.concluir_ferramenta()
        elif evento.key() == Qt.Key.Key_U and self.ferramenta is not None and not ctrl:
            self.desfazer_ponto()
        elif evento.key() == Qt.Key.Key_C and self.ferramenta is not None and not ctrl:
            self.fechar_ferramenta()
        elif evento.key() == Qt.Key.Key_F4 and self.selecionados and self.ferramenta is None:
            self.mover_flutuante()
        elif evento.key() in (Qt.Key.Key_F8, Qt.Key.Key_F10):    # como no modelador (23/11/2026)
            self.alternar_ortogonal()
        elif evento.key() == Qt.Key.Key_Escape:
            if self._grip_preso:
                self._soltar_grip()
            elif self.ferramenta is not None or self._escolha is not None:
                self.ativar_selecionar()
            else:
                self._largar_pendencias()
                self.selecionar([])
        else:
            super().keyPressEvent(evento)


# os módulos que a primeira prévia do grip, o Mover ponta e a conferência carregam (revisão do editor, 27/11/2026: o
# primeiro movimento do grip na viga levava 128 ms, quase tudo na carga do detalhe da viga); carregados logo depois de
# abrir, com a tela já desenhada, o primeiro arrasto fica como os outros (cerca de 20 ms)
MODULOS_DO_EDITOR = ("estructo.aplicacoes.viga_desenho", "estructo.desenho.cota_auxiliar", "estructo.desenho.mover_ponta",
                     "estructo.desenho.pecas_do_ferro", "estructo.desenho.relacao_ferros", "estructo.desenho.forma_ferro",
                     "estructo.desenho.ferramentas_ferro")


def _aquecer_modulos() -> None:
    import importlib
    for nome in MODULOS_DO_EDITOR:
        try:
            importlib.import_module(nome)
        except ImportError:          # módulo que saiu do projeto: só deixa de aquecer
            pass
