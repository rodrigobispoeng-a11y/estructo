"""O desenho da estrutura inteira em 3D, em que se lança por nós e barras (MET.20g).

Só pinta e capta o mouse; as contas da câmera e as capturas são de `aplicacoes.estrutura_3d`. Tem os mesmos sinais e métodos do quadro plano, e a
janela troca um pelo outro. Mouse: esquerdo escolhe, abre a janela de seleção ou marca o ponto; o direito gira, o do meio arrasta (com Shift, gira)
e a roda aproxima no cursor. Um clique do direito larga o traço.
"""
from __future__ import annotations

import math
from itertools import pairwise

import numpy as np
from PySide6.QtCore import QLineF, QPoint, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPixmap, QPolygonF
from PySide6.QtWidgets import QWidget

from estructo.aplicacoes import estrutura_3d as e3
from estructo.aplicacoes import face_no_3d as fc
from estructo.aplicacoes import lancar_pecas as lp
from estructo.aplicacoes import vista_de_trabalho as av
from estructo.modelo import nos_metalicos as nm
from estructo.unidades import em_apresentacao, formatar_numero, unidade_de_apresentacao
from estructo_ui.tema import CORES
from estructo_ui.vista_trabalho import alcas as al
from estructo_ui.vista_trabalho import ligar as lgr
from estructo_ui.vista_trabalho import quadro as qd
from estructo_ui.vista_trabalho.pontas import ANDOU_PX, AlcasDoQuadro
from estructo_ui.vista_trabalho.soldar import Simbolos

NO, MOVER = "no", "mover_no"
PONTOS = {qd.BARRA: 2, NO: 1, MOVER: 2, qd.AJUSTE_1: 1, qd.AJUSTE_2: 2, qd.AJUSTE_3: 3, qd.PARAFUSOS: 2}
CORES_DOS_EIXOS = ("#C0504D", "#4E9A57", "#4472C4")
NO_PX = 8.0
NOMES_PX = 70.0                               # tamanho na tela da barra mediana a partir do qual os rótulos aparecem
PERFIL_PX = 22.0                              # pixels por metro a partir dos quais o corpo do perfil aparece
SETA_PX = 38.0
MUITAS = 300


class Quadro3D(AlcasDoQuadro, QWidget):
    pecaClicada = Signal(str, bool)
    menuPedido = Signal(str, QPoint)             # MET.30
    pontosMarcados = Signal(str, object)
    cursorMudou = Signal(str)
    pontaMovida = Signal(str, int, object, object)         # IU.TM3: id, ponta, de onde e para onde
    alcaPega, alcaSolta = Signal(), Signal()
    nosEscolhidos = Signal(object, bool)      # pontos, somando
    passou = Signal(object)                   # MET.36b: (x, y) do cursor com a ferramenta das ligações; None ao sair
    janelaEscolheu = Signal(object, object, bool)          # ids, pontos dos nós, somando

    def __init__(self, pai=None) -> None:
        super().__init__(pai)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(420, 320)
        self.conteudo = e3.Estrutura()
        self.camera = e3.Camera()
        self.selecao: frozenset[str] = frozenset()
        self.em_conjunto = False                              # MET.26: a seleção é um conjunto inteiro, em vermelho
        self.nos_escolhidos: list = []
        self.ferramenta = qd.SELECIONAR
        self.rotulo_do_traco = None
        self.sem_nome: set[str] = set()
        self.cores: dict[str, str] = {}                       # do layer de cada peça de aço
        self.partes: dict[str, tuple] = {}                    # AS.8c: ((caixa, cor) de cada vão) da viga com vãos em lotes diferentes
        self._repartidas: dict[int, list] = {}
        self.previa: list = []
        self.destaque: tuple | None = None                    # AS.1: (linhas, ponto) do caso da conferência, em vermelho
        self.marcados: list = []
        self.apontado: e3.Apontado | None = None
        self.plano, self.cota, self.divisoes = e3.HORIZONTAL, 0.0, 2
        self.mostrar_nomes = True                             # dos nós
        self.mostrar_rotulos = True                           # MET.27: dos perfis
        self.mostrar_nos = self.mostrar_cargas = True        # IU.LM1: os layers «Nós» e «Cargas»
        self.ordem: list[tuple[str, tuple]] = []              # MET.36: as peças clicadas para ligar e onde vai o número
        self.ultimo_clique = self.ultimo_menu = None
        self.editor = al.Editor(self, self._t)                # as alças e as cotas da ligação
        self.simbolos = Simbolos(self)                        # MET.41
        self._ajustar, self._botao, self._de, self._ate, self._andou = True, None, None, None, False
        self._linhas = {}
        self.scu, self.scu_em_uso, self.onde_clicou = None, False, QPointF()             # MET.34
        self._fundo, self._estado_pintado = None, None
        self._iniciar_alcas()
        self.centro_de_gravidade: tuple | None = None         # AS.8: das peças escolhidas, em m
        # AS.7e: os furos e parafusos na face apontada. `faces` é de quem tem o edifício; a face fica até outra ser apontada, e parada com o primeiro ponto dado
        self.faces: fc.Faces | None = None
        self.face: fc.Face | None = None
        self.grade_de_parafusos = None                        # pontos na face → lugares e raio
        self.pontos_do_grupo, self.grupo_em_circulo = 1, False

    # --- o que a janela usa igual nos dois quadros --------------------------------------------------------------------
    def definir_conteudo(self, conteudo, enquadrar: bool = False) -> None:
        self.conteudo, self.apontado, self._estado_pintado = conteudo, None, None
        self._ajustar = self._ajustar or enquadrar
        self._linhas, self._repartidas = {}, {}
        tamanhos = sorted(math.dist(x.peca.a, x.peca.b) for x in conteudo.pecas if x.peca.id not in self.sem_nome)
        self._mediana = tamanhos[len(tamanhos) // 2] if tamanhos else math.inf
        for x in (*conteudo.pecas, *conteudo.detalhes):
            if x.arestas:
                self._linhas[id(x)] = np.asarray(x.arestas, dtype=float).reshape(-1, 6)
        self.update()

    def definir_partes(self, partes: dict[str, tuple]) -> None:
        self.partes, self._repartidas = partes, {}
        self.update()

    def definir_ferramenta(self, nome: str) -> None:
        if nome != self.ferramenta:
            self.ferramenta, self.marcados, self.apontado, self.face = nome, [], None, None
        self.setCursor(Qt.CursorShape.ArrowCursor if nome in qd.ESCOLHEM else Qt.CursorShape.CrossCursor)
        self.update()

    def largar_traco(self) -> bool:
        if self.largar_alca():
            self.apontado = None
            return True
        havia, self.marcados = bool(self.marcados), []
        self.update()
        return havia

    def enquadrar(self) -> None:
        self._ajustar = True
        self.update()

    def olhar(self, giro: float, altura: float) -> None:
        self.camera.giro, self.camera.altura = math.radians(giro), math.radians(altura)
        self.enquadrar()

    @property
    def ultimo_ponto(self):
        return self.origem_da_alca or (self.marcados[-1] if self.marcados else None)

    @property
    def cursor_no_espaco(self):
        return self.apontado.ponto if self.apontado is not None else None

    def marcar(self, ponto) -> None:
        """Mais um ponto na ferramenta. A barra continua do último ponto até o traço ser largado."""
        if self.ferramenta not in PONTOS:
            return
        self.marcados.append(tuple(ponto))
        if len(self.marcados) >= (self.pontos_do_grupo if self.ferramenta == qd.PARAFUSOS else PONTOS[self.ferramenta]):
            prontos, self.marcados = self.marcados, []
            if self.ferramenta == qd.BARRA:
                self.marcados = [prontos[-1]]
            self.pontosMarcados.emit(self.ferramenta, prontos)
        self.update()

    # --- mouse --------------------------------------------------------------------------------------------------------
    def _camera(self) -> e3.Camera:
        self.camera.largura, self.camera.alto = float(max(self.width(), 50)), float(max(self.height(), 50))
        if self._ajustar:
            self.camera.enquadrar(self.conteudo.pontos)
            self._ajustar = False
        return self.camera

    def wheelEvent(self, ev) -> None:  # noqa: N802
        self._camera().aproximar((ev.position().x(), ev.position().y()), 1.2 ** (ev.angleDelta().y() / 120.0))
        self.apontar(ev.position(), ev.modifiers())

    def mousePressEvent(self, ev) -> None:  # noqa: N802
        self.setFocus()
        self._camera()
        if self.simbolos.apertar(ev) or self.editor.apertar(ev):
            self._botao = None
            return
        self._botao, self._de, self._ate, self._andou = ev.button(), ev.position(), ev.position(), False
        if ev.button() == Qt.MouseButton.LeftButton and self.alca is not None:      # o segundo clique
            self._botao = None
            self.apontar(ev.position(), ev.modifiers())
            self.soltar_alca(self._destino())
        elif ev.button() == Qt.MouseButton.LeftButton and self.ferramenta == qd.SELECIONAR and (k := self.alca_em(ev.position())) is not None:
            self.pegar_alca(k)
        elif ev.button() == Qt.MouseButton.LeftButton and self.ferramenta not in qd.ESCOLHEM:
            self._botao = None
            self.apontar(ev.position(), ev.modifiers())
            if self.apontado is not None and not (self.ferramenta == MOVER and not self.marcados and self.apontado.tipo != "Nó"):
                self.marcar(self.apontado.ponto)

    def mouseMoveEvent(self, ev) -> None:  # noqa: N802
        if self._botao is None:
            if self.simbolos.mover(ev) or self.editor.mover(ev):
                return
            self.apontar(ev.position(), ev.modifiers())
            if self.ferramenta == qd.LIGACAO:
                self.passou.emit(ev.position().toTuple())
            return
        d = ev.position() - self._ate
        if not self._andou and math.hypot(*(ev.position() - self._de).toTuple()) < ANDOU_PX:
            return
        self._andou, self._ate = True, ev.position()
        gira = self._botao == Qt.MouseButton.RightButton or ev.modifiers() & Qt.KeyboardModifier.ShiftModifier
        if self.alca is not None and self._botao == Qt.MouseButton.LeftButton:
            self.apontar(ev.position(), ev.modifiers())
        elif self._botao == Qt.MouseButton.LeftButton:
            pass                                                   # a janela de seleção
        elif gira:
            self._camera().girar(d.x(), d.y())
        else:
            self._camera().arrastar(d.x(), d.y())
        self.update()

    def mouseReleaseEvent(self, ev) -> None:  # noqa: N802
        if self.editor.soltar(ev):
            return
        botao, self._botao = self._botao, None
        soma = bool(ev.modifiers() & Qt.KeyboardModifier.ControlModifier)
        if botao == Qt.MouseButton.RightButton and not self._andou:
            if not self.largar_traco():
                peca = e3.peca_na_tela(self.conteudo, self._camera(), ev.position().toTuple(), detalhes=self._com_corpo, linhas=self._linhas)
                if peca is not None:
                    self.ultimo_menu = ev.position().toTuple()
                    self.menuPedido.emit(peca.id, ev.globalPosition().toPoint())
        elif botao == Qt.MouseButton.LeftButton and self.alca is not None:
            if self._andou:                                        # sem arrasto, a ponta fica presa ao cursor até o segundo clique
                self.soltar_alca(self._destino())
        elif botao == Qt.MouseButton.LeftButton and self._andou:
            ids, nos = e3.na_janela(self.conteudo, self._camera(), self._de.toTuple(), ev.position().toTuple(), self._com_corpo)
            self.janelaEscolheu.emit(ids, nos, soma)
        elif botao == Qt.MouseButton.LeftButton:
            self._clicar(ev.position().toTuple(), soma)
        self.update()

    def _clicar(self, q, soma: bool) -> None:
        camera = self._camera()
        self.onde_clicou = QPointF(*q)
        self.ultimo_clique = QPointF(*q)
        no = None if self.ferramenta in (qd.LIGACAO, qd.AJUSTE) else min(((round(math.dist(camera.na_tela(n.ponto), q) / 3.0), camera.fundo(n.ponto), k) for k, n in enumerate(self.conteudo.nos if self.mostrar_nos else ())
                  if math.dist(camera.na_tela(n.ponto), q) <= NO_PX), default=None)
        if no is not None:
            self.nosEscolhidos.emit([self.conteudo.nos[no[2]].ponto], soma)
            return
        peca = e3.peca_na_tela(self.conteudo, camera, q, detalhes=self._com_corpo, linhas=self._linhas)
        self.pecaClicada.emit(peca.id if peca else "", soma)

    def mouseDoubleClickEvent(self, ev) -> None:  # noqa: N802
        if ev.button() == Qt.MouseButton.MiddleButton:
            self.enquadrar()
        else:
            self.mousePressEvent(ev)

    def leaveEvent(self, _ev) -> None:  # noqa: N802
        self.apontado = None
        self.passou.emit(None)
        self.update()

    def apontar(self, pos, modificadores=Qt.KeyboardModifier.NoModifier) -> None:
        camera = self._camera()
        if self.ferramenta == qd.PARAFUSOS:
            self._apontar_na_face((pos.x(), pos.y()))
            return
        self.apontado = None if self.ferramenta in qd.ESCOLHEM and self.alca is None else e3.apontar(
            self.outras or self.conteudo, camera, (pos.x(), pos.y()), self.ultimo_ponto, plano=self.plano, cota=self.cota, divisoes=self.divisoes,
            preso=bool(modificadores & Qt.KeyboardModifier.ShiftModifier) and self.ultimo_ponto is not None, fixo=self.fixo_da_alca)
        self._escrever_na_mao()
        self.cursorMudou.emit(self._texto_do_cursor())
        self.update()

    def _apontar_na_face(self, q) -> None:
        face = self.face
        if not self.marcados:
            face = self.faces.com_os_cantos(self._camera(), q) if self.faces is not None else None
            self.face = face or self.face                    # no vazio, a última fica para a coordenada digitada
        self.apontado = fc.apontar(face, self._camera(), q, self.ultimo_ponto, self.grupo_em_circulo) if face is not None else None
        self.cursorMudou.emit(self._texto_do_cursor())
        self.update()

    @property
    def cursor_na_face(self):
        return self.face.vista.no_plano(self.apontado.ponto)[:2] if self.face is not None and self.apontado is not None else None

    def _texto_do_cursor(self) -> str:
        a = self.apontado
        if a is None:
            return ""
        if self.ferramenta == qd.PARAFUSOS:
            x, y = self.cursor_na_face
            return f"{self.face.nome}   x {1000 * x + 0.0:.0f}   y {1000 * y + 0.0:.0f} mm   {a.tipo}".rstrip()
        x, y, z = a.ponto
        return f"X {_m(x)}   Y {_m(y)}   Z {_m(z)} m" + (f"   {a.tipo} {a.nome}".rstrip() if a.tipo else "")

    # --- desenho ------------------------------------------------------------------------------------------------------
    def paintEvent(self, _ev) -> None:  # noqa: N802
        self._camera()
        estado = self._estado_do_fundo()
        if estado != self._estado_pintado:                         # o cursor andando só repinta o que está na mão
            self._fundo, self._estado_pintado = self._pintar_fundo(), estado
        p = self._pintor(self)
        p.drawPixmap(0, 0, self._fundo)
        self._destaque(p)
        self._centro_de_gravidade(p)
        self._traco_do_grupo(p) if self.ferramenta == qd.PARAFUSOS else self._traco(p)
        self._desenhar_alcas(p)
        self.simbolos.pintar(p)
        self.editor.pintar(p)
        lgr.pintar_ordem(self, p, self._t)
        self._eixos(p)
        if self.scu is not None:
            qd.desenhar_scu(p, self.scu, self._t, self.scu_em_uso)
        if self._botao == Qt.MouseButton.LeftButton and self._andou and self.alca is None:
            corta = self._ate.x() < self._de.x()
            cor = QColor(CORES.petroleo)
            p.setPen(qd._caneta(cor, 1.2, Qt.PenStyle.DashLine if corta else Qt.PenStyle.SolidLine))  # noqa: SLF001
            cor.setAlpha(30)
            p.setBrush(cor)
            p.drawRect(QRectF(self._de, self._ate).normalized())
        p.end()

    def _pintor(self, onde) -> QPainter:
        p = QPainter(onde)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        fonte = QFont(self.font())
        fonte.setPixelSize(12)
        p.setFont(fonte)
        return p

    def _estado_do_fundo(self) -> tuple:
        """Tudo o que muda o desenho da estrutura."""
        c = self.camera
        return (self.size().toTuple(), self.devicePixelRatioF(), self.font().key(), CORES.fundo_vista, CORES.texto,
                c.giro, c.altura, c.escala, c.alvo, id(self.conteudo), self.selecao, tuple(self.nos_escolhidos), tuple(self.previa), tuple(self.marcados),
                frozenset(self.sem_nome), self.plano, self.cota, self.mostrar_nomes, self.mostrar_nos, self.mostrar_cargas, self._girando,
                self.em_conjunto, self.mostrar_rotulos, tuple(self.cores.items()), tuple(self.partes.items()), self.editor.esconde)

    def _pintar_fundo(self) -> QPixmap:
        """A estrutura com malha, níveis, nós, cargas e nomes, sem o que acompanha o cursor."""
        razao = self.devicePixelRatioF()
        imagem = QPixmap(self.size() * razao)
        imagem.setDevicePixelRatio(razao)
        imagem.fill(QColor(CORES.fundo_vista))
        p = self._pintor(imagem)
        self._ocupados = qd.Ocupados()
        self._malha(p)
        self._niveis(p)
        self._pecas(p)
        self._previa(p)
        if self.mostrar_nos:
            self._nos(p)
        if self.mostrar_cargas:
            self._cargas(p)
        self._nomes(p)
        p.end()
        return imagem

    def _t(self, ponto) -> QPointF:
        return QPointF(*self.camera.na_tela(ponto))

    _ponto_na_tela = _t

    def _destino(self):
        return self.apontado.ponto if self.apontado is not None else None

    def _reta(self, p, a, b) -> None:
        p.drawLine(self._t(a), self._t(b))

    def _caixa(self, folga: float):
        ps = [*self.conteudo.pontos, *((*q, 0.0) for _n, a, b in self.conteudo.eixos for q in (a, b)), *self.marcados]
        xs, ys, _zs = zip(*ps)
        return min(xs) - folga, min(ys) - folga, max(xs) + folga, max(ys) + folga

    def _malha(self, p) -> None:
        """O chão em que o ponto livre cai: a malha na cota de trabalho e os eixos de locação."""
        z = self.ultimo_ponto[2] if self.marcados and self.plano == e3.HORIZONTAL else self.cota
        passo = next((q for q in (1.0, 2.0, 5.0, 10.0, 50.0) if q * self.camera.escala >= 18.0), 100.0)
        x0, y0, x1, y1 = self._caixa(2.0)
        x0, y0, x1, y1 = (f(v / passo) * passo for f, v in ((math.floor, x0), (math.floor, y0), (math.ceil, x1), (math.ceil, y1)))
        cor = QColor(CORES.borda)
        cor.setAlpha(120)
        p.setPen(qd._caneta(cor, 1.0))  # noqa: SLF001
        for k in range(min(400, round((x1 - x0) / passo)) + 1):
            self._reta(p, (x0 + k * passo, y0, z), (x0 + k * passo, y1, z))
        for k in range(min(400, round((y1 - y0) / passo)) + 1):
            self._reta(p, (x0, y0 + k * passo, z), (x1, y0 + k * passo, z))
        fundo = QColor(CORES.fundo_vista)
        for nome, a, b in self.conteudo.eixos:
            p.setPen(qd._caneta(CORES.borda_forte, 1.0, Qt.PenStyle.DashDotLine))  # noqa: SLF001
            self._reta(p, (*a, z), (*b, z))
            c, raio = self._t((*a, z)), max(11.0, p.fontMetrics().horizontalAdvance(nome) / 2 + 5)
            p.setPen(qd._caneta(CORES.borda_forte, 1.2))  # noqa: SLF001
            p.setBrush(fundo)
            p.drawEllipse(c, raio, raio)
            p.setPen(QColor(CORES.texto))
            r = QRectF(c.x() - raio, c.y() - raio, 2 * raio, 2 * raio)
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, nome)
            self._ocupados.append(r)
        p.setBrush(Qt.BrushStyle.NoBrush)

    def _niveis(self, p) -> None:
        """A cota de cada pavimento, numa régua ao lado da estrutura."""
        if abs(self.camera.altura) > math.radians(80):
            return
        x0, y0, x1, y1 = self._caixa(0.6)
        cantos = [(x, y) for x in (x0, x1) for y in (y0, y1)]
        canto = min(cantos, key=lambda c: self.camera.na_tela((*c, 0.0))[0])
        ultimo = None
        for n in self.conteudo.niveis:
            q = self._t((*canto, n.cota))
            p.setPen(qd._caneta(CORES.borda_forte, 1.0))  # noqa: SLF001
            p.drawLine(QPointF(q.x() - 34, q.y()), QPointF(q.x() + 6, q.y()))
            if ultimo is not None:
                p.drawLine(ultimo, q)
                if abs(ultimo.y() - q.y()) < 15:
                    ultimo = q
                    continue
            ultimo = q
            texto = f"{n.nome}  {_m(n.cota)}"
            p.setPen(QColor(CORES.texto_secundario))
            x = max(6.0, q.x() - 40 - p.fontMetrics().horizontalAdvance(texto))
            p.drawText(QPointF(x, q.y() - 4), texto)
            self._ocupados.append(QRectF(x, q.y() - 16, p.fontMetrics().horizontalAdvance(texto), 15))

    def _cor(self, x) -> QColor:
        if x.peca.id in self.selecao:
            return QColor(CORES.vermelho if self.em_conjunto else CORES.selecao_vista)
        if x.peca.id in self.cores:
            return QColor(self.cores[x.peca.id])
        return QColor(CORES.ambar if x.peca.tipo in av.DETALHES else CORES.petroleo if x.peca.tipo == "Barra" else CORES.texto_secundario)

    @property
    def _girando(self) -> bool:
        """Com muita peça, o desenho em movimento leva só os eixos das barras."""
        return self._andou and self._botao in (Qt.MouseButton.RightButton, Qt.MouseButton.MiddleButton) and len(self.conteudo.pecas) > MUITAS

    def _na_tela_em_bloco(self, linhas) -> list[QLineF]:
        """As linhas (n × 6, no espaço) que tocam a tela."""
        direita, cima, _longe = self.camera.base()
        matriz, alvo = np.array([direita, [-c for c in cima]]).T * self.camera.escala, np.asarray(self.camera.alvo)
        meio = np.array([self.width() / 2, self.height() / 2])
        a, b = ((linhas[:, i:i + 3] - alvo) @ matriz + meio for i in (0, 3))
        tamanho = 2 * meio
        dentro = ((np.maximum(a, b) >= 0) & (np.minimum(a, b) <= tamanho)).all(axis=1) & (np.abs(a - b).max(axis=1) > 0.7)
        return [QLineF(*q) for q in np.concatenate([a, b], axis=1)[dentro].tolist()]

    @property
    def _com_corpo(self) -> bool:
        """Se o zoom já mostra o corpo dos perfis, as chapas e os parafusos."""
        return self.camera.escala >= PERFIL_PX

    def _pecas(self, p) -> None:
        corpo = self._com_corpo and not self._girando
        grupos: dict[tuple, list] = {}
        for x in self.conteudo.pecas:
            dentro = x.peca.id in self.selecao
            if x.peca.id in self.partes and not dentro:
                for cor, *linhas in self._em_partes(x):
                    grupos.setdefault((False, x.peca.tipo, cor), []).append((QColor(cor), *linhas))
            else:
                grupos.setdefault((dentro, x.peca.tipo, self.cores.get(x.peca.id, "")), []).append((self._cor(x), self._linhas.get(id(x)), _eixo(x.peca)))
        for (dentro, *_tipo), pecas in sorted(grupos.items(), key=lambda g: g[0]):
            cor = pecas[0][0]
            corpos = [c for _cor, c, _e in pecas if c is not None] if corpo else []
            if corpos:
                fina = QColor(cor)
                fina.setAlpha(150)
                p.setPen(qd._caneta(fina, 1.0))  # noqa: SLF001
                p.drawLines(self._na_tela_em_bloco(np.concatenate(corpos)))
            p.setPen(qd._caneta(cor, 2.4 if dentro else 1.8))  # noqa: SLF001
            p.drawLines(self._na_tela_em_bloco(np.concatenate([e for _cor, _c, e in pecas])))
        for x in self.conteudo.detalhes if not self._girando else ():            # MET.26: a chapa e o parafuso só têm corpo
            if id(x) in self._linhas and x.peca.id not in self.editor.esconde and (corpo or x.peca.id in self.selecao):
                p.setPen(qd._caneta(self._cor(x), 1.6 if x.peca.id in self.selecao else 1.0))  # noqa: SLF001
                p.drawLines(self._na_tela_em_bloco(self._linhas[id(x)]))

    def _em_partes(self, x) -> list[tuple]:
        """AS.8c: [(cor, linhas do corpo, eixo)] de cada vão da viga."""
        if id(x) not in self._repartidas:
            self._repartidas[id(x)] = e3.repartir(x.peca, self._linhas.get(id(x)), self.partes[x.peca.id])
        return self._repartidas[id(x)]

    def _previa(self, p) -> None:
        p.setPen(qd._caneta(CORES.ambar, 2.0))  # noqa: SLF001
        for a, b in self.previa:
            self._reta(p, a, b)

    def ir_ate(self, ponto, raio: float) -> None:
        """AS.1: `ponto` no meio da tela, com `raio` metros à vista para cada lado."""
        self._camera()
        self.camera.alvo = tuple(ponto)
        self.camera.escala = min(self.camera.largura, self.camera.alto) / (2.0 * max(raio, 0.05))
        self.update()

    def _destaque(self, p) -> None:
        if self.destaque is None:
            return
        linhas, ponto = self.destaque
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(qd._caneta(CORES.vermelho, 2.4))  # noqa: SLF001
        for a, b in linhas:
            self._reta(p, a, b)
        p.setPen(qd._caneta(CORES.vermelho, 1.6))  # noqa: SLF001
        p.drawEllipse(self._t(ponto), 26.0, 26.0)

    def _nos(self, p) -> None:
        escolhidos = {_chave(q) for q in self.nos_escolhidos}
        for k, n in enumerate(self.conteudo.nos):
            q, dentro = self._t(n.ponto), _chave(n.ponto) in escolhidos
            vinculo = n.guardado.vinculo if n.guardado is not None else nm.AUTOMATICO
            if vinculo != nm.AUTOMATICO:
                self._apoio(p, q, vinculo, QColor(CORES.texto))
            elif k in self.conteudo.apoiam:
                self._apoio(p, q, nm.ENGASTADO, QColor(CORES.texto_secundario))
            cor, d = QColor(CORES.selecao_vista if dentro else CORES.texto), 4.5 if dentro else 2.8
            p.setPen(qd._caneta(cor, 1.4))  # noqa: SLF001
            p.setBrush(cor if dentro or n.pecas else QColor(CORES.fundo_vista))
            p.drawRect(QRectF(q.x() - d, q.y() - d, 2 * d, 2 * d))
            self._ocupados.append(QRectF(q.x() - 5, q.y() - 5, 10, 10))
        p.setBrush(Qt.BrushStyle.NoBrush)

    def _apoio(self, p, q: QPointF, vinculo: str, cor: QColor) -> None:
        """Os símbolos da estática: hachura no engaste, triângulo na articulação, losango no personalizado e anel no livre."""
        x, y = q.x(), q.y() + 3
        p.setPen(qd._caneta(cor, 1.5))  # noqa: SLF001
        p.setBrush(Qt.BrushStyle.NoBrush)
        if vinculo == nm.LIVRE:
            p.drawEllipse(q, 7, 7)
            return
        if vinculo == nm.ARTICULADO:
            p.drawPolygon(QPolygonF([QPointF(x, y), QPointF(x - 8, y + 12), QPointF(x + 8, y + 12)]))
            y += 12
        elif vinculo == nm.OUTRO:
            p.drawPolygon(QPolygonF([QPointF(x, y), QPointF(x - 7, y + 7), QPointF(x, y + 14), QPointF(x + 7, y + 7)]))
            return
        p.drawLine(QPointF(x - 11, y), QPointF(x + 11, y))
        for i in range(-2, 4):
            p.drawLine(QPointF(x + 4 * i - 1, y), QPointF(x + 4 * i - 5, y + 5))

    def _cargas(self, p) -> None:
        """As forças de cada nó como setas na direção real; os momentos, no texto. O valor segue a regra dos outros rótulos."""
        escolhidos = {_chave(q) for q in self.nos_escolhidos}
        p.setPen(qd._caneta(CORES.vermelho, 1.8))  # noqa: SLF001
        for n in self.conteudo.nos:
            if n.guardado is None or not n.guardado.cargas:
                continue
            q, textos, escolhido = self._t(n.ponto), [], _chave(n.ponto) in escolhidos
            somas = {c: sum(getattr(x, c) for x in n.guardado.cargas) for c in nm.COMPONENTES}
            for i, (c, sinal) in enumerate((("fx", 1.0), ("fy", 1.0), ("fz", -1.0))):
                v = somas[c]
                if abs(v) < 1e-9:
                    continue
                d = tuple(sinal * math.copysign(1.0, v) if k == i else 0.0 for k in range(3))
                direita, cima, _longe = self.camera.base()
                ux, uy = sum(a * b for a, b in zip(d, direita)), -sum(a * b for a, b in zip(d, cima))
                if math.hypot(ux, uy) < 0.15:
                    textos.append(f"{c[0].upper()}{c[1]} {_valor(v, 'forca')}")
                    continue
                self._seta(p, QPointF(q.x() - SETA_PX * ux, q.y() - SETA_PX * uy), QPointF(q.x() - 5 * ux, q.y() - 5 * uy))
                if escolhido or self._de_perto:
                    self._texto(p, QPointF(q.x() - (SETA_PX + 6) * ux, q.y() - (SETA_PX + 6) * uy), _valor(abs(v), "forca"), QColor(CORES.vermelho),
                                True, sempre=escolhido)
            textos += [f"{c[0].upper()}{c[1]} {_valor(somas[c], 'momento')}" for c in ("mx", "my", "mz") if abs(somas[c]) > 1e-9]
            if textos and (escolhido or self._de_perto):
                self._texto(p, QPointF(q.x() + 12, q.y() + 20), "  ".join(textos), QColor(CORES.vermelho), sempre=escolhido)
            p.setPen(qd._caneta(CORES.vermelho, 1.8))  # noqa: SLF001

    def _seta(self, p, a: QPointF, b: QPointF) -> None:
        n = math.hypot(b.x() - a.x(), b.y() - a.y()) or 1.0
        ux, uy = (b.x() - a.x()) / n, (b.y() - a.y()) / n
        p.setPen(qd._caneta(CORES.vermelho, 1.8))  # noqa: SLF001
        p.drawLine(a, b)
        p.setBrush(QColor(CORES.vermelho))
        p.drawPolygon(QPolygonF([b, QPointF(b.x() - 8 * ux - 3.5 * uy, b.y() - 8 * uy + 3.5 * ux), QPointF(b.x() - 8 * ux + 3.5 * uy, b.y() - 8 * uy - 3.5 * ux)]))
        p.setBrush(Qt.BrushStyle.NoBrush)

    def _texto(self, p, onde: QPointF, texto: str, cor: QColor, centro: bool = False, sempre: bool = True) -> bool:
        """Escreve sem cobrir outro texto; `sempre` escreve de qualquer jeito."""
        m = p.fontMetrics()
        r = QRectF(onde.x() - (m.horizontalAdvance(texto) / 2 if centro else 0), onde.y() - m.ascent() / 2 - 1, m.horizontalAdvance(texto), m.height())
        if not sempre and self._ocupados.toca(r):
            return False
        self._ocupados.append(r)
        fundo = QColor(CORES.fundo_vista)
        fundo.setAlpha(200)
        p.fillRect(r, fundo)                                       # as linhas atrás não cortam o texto
        p.setPen(cor)
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, texto)
        return True

    @property
    def _de_perto(self) -> bool:
        """Se o zoom já dá lugar aos rótulos; de mais longe só saem os dos escolhidos."""
        return self._mediana * self.camera.escala >= NOMES_PX

    def _centro_de_gravidade(self, p) -> None:
        """AS.8: o círculo de quatro quartos, dois cheios, por cima das peças."""
        if self.centro_de_gravidade is None:
            return
        q, r = self._t(self.centro_de_gravidade), 9.0
        caixa, cor = QRectF(q.x() - r, q.y() - r, 2 * r, 2 * r), QColor(CORES.texto)
        p.setPen(qd._caneta(cor, 1.6))  # noqa: SLF001
        p.setBrush(QColor(CORES.fundo_vista))
        p.drawEllipse(caixa)
        p.setBrush(cor)
        for inicio in (0, 180):
            p.drawPie(caixa, inicio * 16, 90 * 16)
        p.setBrush(Qt.BrushStyle.NoBrush)
        texto = "CG  " + "  ".join(f"{e} {formatar_numero(v, 3)}" for e, v in zip("xyz", self.centro_de_gravidade)) + " m"
        self._texto(p, QPointF(q.x() + r + 6, q.y()), texto, cor)

    def _nomes(self, p) -> None:
        """Dos escolhidos sempre; dos outros, de perto, os que não caem sobre outro."""
        if self._girando:
            return
        escolhidos, m, perto = {_chave(q) for q in self.nos_escolhidos}, p.fontMetrics(), self._de_perto
        retangulo = QRectF(self.rect()).adjusted(4, 4, -4, -4)
        for n in sorted(self.conteudo.nos if self.mostrar_nos else (), key=lambda n: (_chave(n.ponto) not in escolhidos, self.camera.fundo(n.ponto))):
            q, dentro = self._t(n.ponto), _chave(n.ponto) in escolhidos
            if (self.mostrar_nomes and perto or dentro) and retangulo.contains(q):
                self._texto(p, QPointF(q.x() + 8, q.y() - 10), n.nome, QColor(CORES.petroleo if dentro else CORES.texto_secundario), sempre=dentro)
        for x in sorted(self.conteudo.pecas if self.mostrar_rotulos else (), key=lambda x: (x.peca.id not in self.selecao, self.camera.fundo(x.peca.a))):
            dentro = x.peca.id in self.selecao
            if not dentro and (not perto or x.peca.id in self.sem_nome):
                continue
            a, b = self._t(x.peca.a), self._t(x.peca.b)
            tamanho = math.hypot(b.x() - a.x(), b.y() - a.y())
            if x.peca.arco:                                # AS.4c: paralelo à corda, no meio do arco
                sai = self._t(x.peca.em(0.5)) - (a + b) / 2
                a, b = a + sai, b + sai
            if tamanho < 45 or not retangulo.contains((a + b) / 2):
                continue
            cheio = f"{x.peca.nome}  {x.peca.perfil}" if x.peca.perfil else x.peca.nome
            for texto in dict.fromkeys((cheio, x.peca.nome)):
                if m.horizontalAdvance(texto) < tamanho - 30 and self._na_barra(p, x, a, b, texto, dentro):
                    break

    def _na_barra(self, p, x, a: QPointF, b: QPointF, texto: str, dentro: bool) -> bool:
        """O texto alinhado com a barra, por fora do perfil e sempre lido da esquerda para a direita ou de baixo para cima. Onde não cabe no meio
        dela (as diagonais de um X se cruzam ali), vai a um dos terços."""
        ang = math.degrees(math.atan2(b.y() - a.y(), b.x() - a.x()))
        ang = ang - 180 if ang > 89.5 else ang + 180 if ang < -90.5 else ang
        ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        nx, ny = uy, -ux                                           # para cima do texto
        m = p.fontMetrics()
        largura, altura = m.horizontalAdvance(texto), m.height()
        sai = self._saliencia(x, a, (nx, ny)) + 3 + altura / 2
        for k in (0.5, 0.3, 0.7) if not x.peca.arco else (0.5,):
            c = QPointF(a.x() + k * (b.x() - a.x()) + nx * sai, a.y() + k * (b.y() - a.y()) + ny * sai)
            pedacos = qd.Ocupados.girado(c, ang, largura, altura)
            if any(self._ocupados.toca(r) for r in pedacos):
                if not dentro or k != 0.7 and not x.peca.arco:
                    continue
            for r in pedacos:
                self._ocupados.append(r)
            p.save()
            p.translate(c)
            p.rotate(ang)
            r = QRectF(-largura / 2, -altura / 2, largura, altura)
            fundo = QColor(CORES.fundo_vista)
            fundo.setAlpha(200)
            p.fillRect(r, fundo)
            p.setPen(QColor((CORES.vermelho if self.em_conjunto else CORES.petroleo) if dentro else CORES.texto))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, texto)
            p.restore()
            return True
        return False

    def _saliencia(self, x, a: QPointF, n) -> float:
        """Quanto o perfil desenhado sai do eixo da barra na tela, na direção `n`, em px."""
        if self.camera.escala < PERFIL_PX or (linhas := self._linhas.get(id(x))) is None:
            return 0.0
        direita, cima, _longe = self.camera.base()
        eixo = (n[0] * np.asarray(direita) - n[1] * np.asarray(cima)) * self.camera.escala
        pontos = np.concatenate([linhas[:, :3], linhas[:, 3:]]) - np.asarray(self.camera.alvo)
        if x.peca.arco:                                     # só o que fica junto do texto, no meio do arco
            meio = np.subtract(x.peca.em(0.5), self.camera.alvo)
            pontos = pontos[np.linalg.norm(pontos - meio, axis=1) <= x.peca.comprimento / 8]
            if not len(pontos):                             # MET.34d: o tubo curvo só tem linhas nas pontas
                return 0.0
        return max(0.0, float((pontos @ eixo).max()) + (self.width() / 2 - a.x()) * n[0] + (self.height() / 2 - a.y()) * n[1])

    def _traco_do_grupo(self, p) -> None:
        """AS.7e: a face em uso, com os eixos dela, e o que o próximo clique lança."""
        if self.face is None:
            return
        vista, a = self.face.vista, self.cursor_na_face
        fundo = QColor(CORES.ambar)
        fundo.setAlpha(28)
        p.setBrush(fundo)
        p.setPen(qd._caneta(CORES.ambar, 1.4))  # noqa: SLF001
        p.drawPolygon(QPolygonF([self._t(q) for q in self.face.no_espaco]))
        p.setBrush(Qt.BrushStyle.NoBrush)
        qd.desenhar_scu(p, vista, self._t, False)
        dados = [vista.no_plano(q)[:2] for q in self.marcados]
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(CORES.ambar))
        for q in self.marcados:
            p.drawEllipse(self._t(q), 4, 4)
        p.setBrush(Qt.BrushStyle.NoBrush)
        if a is None:
            return
        texto = f"{1000 * a[0] + 0.0:.0f}; {1000 * a[1] + 0.0:.0f}"
        if dados:
            de, raio = dados[-1], math.dist(dados[-1], a)
            p.setPen(qd._caneta(CORES.ambar, 1.2, Qt.PenStyle.DashLine))  # noqa: SLF001
            if self.grupo_em_circulo:
                p.drawPolygon(self._circulo_na_face(de, raio, 48))
                p.drawLine(self._t(vista.no_espaco(*de)), self._t(vista.no_espaco(*a)))
            else:
                p.drawPolygon(QPolygonF([self._t(vista.no_espaco(*q)) for q in lp.retangulo(de, a)]))
            texto = f"Raio {1000 * raio:.0f} mm" if self.grupo_em_circulo else lp.medidas(de, a)
        if self.grade_de_parafusos is not None:
            lugares, raio = self.grade_de_parafusos([*dados, a])
            p.setPen(qd._caneta(CORES.ambar, 1.6))  # noqa: SLF001
            for q in lugares:
                p.drawPolygon(self._circulo_na_face(q, max(raio, 3.0 / self.camera.escala)))
        q = self._t(self.apontado.ponto)
        marca = {"Centro": "Cruzamento", "Furo": "Cruzamento", "Eixo": "", "": ""}.get(self.apontado.tipo, self.apontado.tipo)
        if marca:
            qd.QuadroVista._marca(self, p, q, marca)  # noqa: SLF001
        else:
            p.setPen(qd._caneta(CORES.ambar, 1.6))  # noqa: SLF001
            p.drawLine(QPointF(q.x() - 7, q.y()), QPointF(q.x() + 7, q.y()))
            p.drawLine(QPointF(q.x(), q.y() - 7), QPointF(q.x(), q.y() + 7))
        qd.QuadroVista._etiqueta(self, p, QPointF(q.x() + 16, q.y() + 14), f"{texto}  {self.apontado.tipo}".rstrip())  # noqa: SLF001

    def _circulo_na_face(self, centro, raio: float, n: int = 24) -> QPolygonF:
        return QPolygonF([self._t(self.face.vista.no_espaco(centro[0] + raio * math.cos(2 * math.pi * k / n), centro[1] + raio * math.sin(2 * math.pi * k / n)))
                          for k in range(n)])

    def _traco(self, p) -> None:
        a = self.apontado
        if self.ferramenta in qd.ESCOLHEM and self.alca is None:
            return
        ultimo = self.ultimo_ponto
        if ultimo is not None and a is not None:
            if a.eixo is not None:                                 # a guia do eixo preso
                d = [0.6 * max(self.width(), self.height()) / self.camera.escala * c for c in e3.EIXOS[a.eixo]]
                p.setPen(qd._caneta(CORES_DOS_EIXOS[a.eixo], 1.0, Qt.PenStyle.DashLine))  # noqa: SLF001
                self._reta(p, [u - v for u, v in zip(ultimo, d)], [u + v for u, v in zip(ultimo, d)])
            else:                                                  # as três medidas até o ponto
                x, y, _z = a.ponto
                cantos = [ultimo, (x, ultimo[1], ultimo[2]), (x, y, ultimo[2]), a.ponto]
                for k, (u, v) in enumerate(zip(cantos, cantos[1:])):
                    p.setPen(qd._caneta(CORES_DOS_EIXOS[k], 1.0, Qt.PenStyle.DotLine))  # noqa: SLF001
                    self._reta(p, u, v)
            if self.alca is None:
                p.setPen(qd._caneta(CORES.ambar, 2.2))  # noqa: SLF001
                self._reta(p, ultimo, a.ponto)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(CORES.ambar))
        for q in self.marcados:
            p.drawEllipse(self._t(q), 4, 4)
        if a is None:
            return
        q = self._t(a.ponto)
        marca = {"Nó": "Extremo", "Eixo X": "", "Eixo Y": "", "Eixo Z": "", "": ""}.get(a.tipo, a.tipo)
        if marca:
            qd.QuadroVista._marca(self, p, q, marca)  # noqa: SLF001
        else:
            p.setPen(qd._caneta(CORES.ambar, 1.6))  # noqa: SLF001
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawLine(QPointF(q.x() - 7, q.y()), QPointF(q.x() + 7, q.y()))
            p.drawLine(QPointF(q.x(), q.y() - 7), QPointF(q.x(), q.y() + 7))
        texto = f"{a.tipo} {a.nome}".strip() if a.eixo is None else f"alinha com {a.nome}" if a.nome else ""
        if ultimo is not None and self.rotulo_do_traco is not None and self.ferramenta == qd.BARRA:
            texto = self.rotulo_do_traco(ultimo, a.ponto) + (f"  {'XYZ'[a.eixo]}" if a.eixo is not None else "") + (f"  {texto}" if texto else "")
        elif ultimo is not None:
            texto = "  ".join([*(f"d{'XYZ'[k]} {_m(v - u)}" for k, (u, v) in enumerate(zip(ultimo, a.ponto)) if abs(v - u) > 1e-6), *([texto] if texto else [])])
        if texto:
            qd.QuadroVista._etiqueta(self, p, QPointF(q.x() + 16, q.y() + 14), texto)  # noqa: SLF001

    def _eixos(self, p) -> None:
        c, (direita, cima, _longe) = QPointF(42, self.height() - 42), self.camera.base()
        for i, nome in enumerate("XYZ"):
            dx, dy = direita[i], cima[i]
            if math.hypot(dx, dy) < 0.12:
                continue
            fim = QPointF(c.x() + 28 * dx, c.y() - 28 * dy)
            p.setPen(qd._caneta(CORES_DOS_EIXOS[i], 2.0))  # noqa: SLF001
            p.drawLine(c, fim)
            p.drawText(QRectF(fim.x() + 9 * dx - 8, fim.y() - 9 * dy - 8, 16, 16), Qt.AlignmentFlag.AlignCenter, nome)


def _eixo(peca) -> np.ndarray:
    return np.array([(*a, *b) for a, b in pairwise(peca.linha)], dtype=float)


def _chave(p) -> tuple:
    return tuple(round(c, 3) + 0.0 for c in p)


def _m(v: float) -> str:
    return formatar_numero(v + 0.0, 2)


def _valor(v: float, grandeza: str) -> str:
    return f"{formatar_numero(em_apresentacao(v, grandeza), 2)} {unidade_de_apresentacao(grandeza)}"
