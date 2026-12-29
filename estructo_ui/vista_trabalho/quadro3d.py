"""O desenho da estrutura inteira em 3D, em que se lança por nós e barras (MET.20g).

Só pinta e capta o mouse; as contas da câmera e as capturas são de `aplicacoes.estrutura_3d`. Tem os mesmos sinais e métodos do quadro plano, e a
janela troca um pelo outro. Mouse: esquerdo escolhe, abre a janela de seleção ou marca o ponto; o direito gira, o do meio arrasta (com Shift, gira)
e a roda aproxima no cursor. Um clique do direito larga o traço.
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
from PySide6.QtCore import QLineF, QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPixmap, QPolygonF, QRegion
from PySide6.QtWidgets import QWidget

from estructo.aplicacoes import estrutura_3d as e3
from estructo.aplicacoes import face_no_3d as fc
from estructo.aplicacoes import lancar_pecas as lp
from estructo.aplicacoes import vista_de_trabalho as av
from estructo.aplicacoes.cargas_em_3d import PESO_PROPRIO
from estructo.modelo import cargas_3d as c3
from estructo.modelo import nos_metalicos as nm
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.vistas_trabalho import pela_face
from estructo.unidades import em_apresentacao, formatar_numero, unidade_de_apresentacao
from estructo_ui.tema import CORES
from estructo_ui.vista_trabalho import alcas as al
from estructo_ui.vista_trabalho import cargas_desenho as cd
from estructo_ui.vista_trabalho import ligar as lgr
from estructo_ui.vista_trabalho import quadro as qd
from estructo_ui.vista_trabalho.pontas import ANDOU_PX, AlcasDoQuadro
from estructo_ui.vista_trabalho.soldar import Simbolos

NO, MOVER = "no", "mover_no"
CARGA_NO, CARGA_BARRA, CARGA_PLANO, EDITAR_CARGA = DE_CARGA = ("carga_no", "carga_barra", "carga_plano", "editar_carga")     # MET.35
ESCOLHEM = (*qd.ESCOLHEM, CARGA_NO, CARGA_BARRA, EDITAR_CARGA)
# o plano de carga fecha no primeiro ponto ou com Enter
PONTOS = {qd.BARRA: 2, NO: 1, MOVER: 2, qd.AJUSTE_1: 1, qd.AJUSTE_2: 2, qd.AJUSTE_3: 3, CARGA_PLANO: 1000, qd.PARAFUSOS: 2,
          qd.PLANO_2: 2, qd.PLANO_3: 3, qd.PLANO_FACE: 1}
NA_FACE = (qd.PARAFUSOS, qd.PLANO_FACE)          # as que apontam uma face, e não um ponto do espaço
CORES_DOS_EIXOS = ("#C0504D", "#4E9A57", "#4472C4")
NO_PX = 8.0
NOMES_PX = 70.0                               # tamanho na tela da barra mediana a partir do qual os rótulos aparecem
PERFIL_PX = 22.0                              # pixels por metro a partir dos quais o corpo do perfil aparece
SETA_PX = 38.0
MEIO_PLANO_PX = 170.0                         # metade do quadrado que mostra o plano da face apontada
MUITAS = 300
PARCIAL_ATE = 40                              # peças que mudam de cor até o qual só se repinta em volta delas
ASSENTA_MS = 150                              # sem girar a roda, até o corpo dos perfis voltar


class _Janelas:
    """Os retângulos da repintura parcial (MT.1), num mapa de quadrados: diz de milhares de linhas quais podem tocar em algum, com folga."""
    LADO = 8

    def __init__(self, tamanho, caixas: np.ndarray) -> None:
        self._fim = np.array([tamanho.width() // self.LADO + 1, tamanho.height() // self.LADO + 1])
        mapa = np.zeros(self._fim + 1, np.int32)                   # soma acumulada dos quadrados marcados, com a borda em zero
        for x0, y0, x1, y1 in (caixas // self.LADO).astype(int).tolist():
            mapa[max(x0, 0) + 1:x1 + 2, max(y0, 0) + 1:y1 + 2] = 1
        self._soma = mapa.cumsum(0).cumsum(1)

    def tocam(self, lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
        """Das caixas `lo` a `hi` (n × 2), as que têm um quadrado marcado."""
        i, j = (np.clip(v // self.LADO, -1, self._fim).astype(int) for v in (lo, hi))
        i, j = np.clip(i, 0, self._fim), np.clip(j + 1, 0, self._fim)
        s = self._soma
        return (s[j[:, 0], j[:, 1]] - s[i[:, 0], j[:, 1]] - s[j[:, 0], i[:, 1]] + s[i[:, 0], i[:, 1]] > 0) & np.all(j > i, axis=1)


class Quadro3D(AlcasDoQuadro, QWidget, qd.DepoisDoQuadro):
    pecaClicada = Signal(str, bool)
    menuPedido = Signal(str, QPoint)             # MET.30
    pontosMarcados = Signal(str, object)
    cursorMudou = Signal(str)
    pontaMovida = Signal(str, int, object, object)         # IU.TM3: id, ponta, de onde e para onde
    alcaPega, alcaSolta = Signal(), Signal()
    nosEscolhidos = Signal(object, bool)      # pontos, somando
    passou = Signal(object)                   # MET.36b: (x, y) do cursor com a ferramenta das ligações; None ao sair
    janelaEscolheu = Signal(object, object, bool)          # ids, pontos dos nós, somando
    cargaClicada = Signal(str, str, int)                   # MET.35: de quê, id, índice
    pontoRecusado = Signal(str)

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
        self.unifilar = False                                 # IU.EX3: as barras sem o corpo
        self.mostrar_nos = self.mostrar_cargas = True        # IU.LM1: os layers «Nós» e «Cargas»
        self.ordem: list[tuple[str, tuple]] = []              # MET.36: as peças clicadas para ligar e onde vai o número
        self.ultimo_clique = self.ultimo_menu = None
        self.editor = al.Editor(self, self._t)                # as alças e as cotas da ligação
        self.simbolos = Simbolos(self)                        # MET.41
        self._ajustar, self._botao, self._de, self._ate, self._andou = True, None, None, None, False
        self._linhas = {}
        self.figuras_de_carga: list = []                      # MET.35: `cargas_em_3d.Figura`
        self.alvos_de_carga: list = []                        # as da última pintura, para o clique
        self.casos_ocultos, self.casos_do_usuario = frozenset(), ()
        self.carga_escolhida: tuple | None = None
        self.tracejadas: frozenset[str] = frozenset()         # MET.35c: as peças que não recebem a carga em plano
        self.so_pecas = False                                 # o clique passa pelas cargas e pelos nós e vai à peça
        self.scu, self.scu_em_uso, self.onde_clicou = None, False, QPointF()             # MET.34
        self._fundo, self._estado_pintado, self._versao = None, None, 0
        self._das_pecas: tuple | None = None                  # MT.1: (estado, seleção, em conjunto, imagem, lugares com texto)
        self._vista_dos_textos, self._lugar_dos_textos = None, {}
        self._medidas = (None,)                               # MT.1: (letra, métrica, subida, altura, texto → largura)
        self._janelas: np.ndarray | None = None               # os retângulos que se repintam; None: a tela toda
        self._rodando = QTimer(self, singleShot=True, interval=ASSENTA_MS)
        self._rodando.timeout.connect(self.update)
        self._iniciar_alcas()
        self.centro_de_gravidade: tuple | None = None         # AS.8: das peças escolhidas, em m
        # AS.7e: os furos e parafusos na face apontada. `faces` é de quem tem o edifício; a face fica até outra ser apontada, e parada com o primeiro ponto dado
        self.faces: fc.Faces | None = None
        self.face: fc.Face | None = None
        self.grade_de_parafusos = None                        # pontos na face → lugares e raio
        self.pontos_do_grupo, self.grupo_em_circulo = 1, False

    # --- o que a janela usa igual nos dois quadros --------------------------------------------------------------------
    def definir_conteudo(self, conteudo, enquadrar: bool = False) -> None:
        self.conteudo, self.apontado = conteudo, None
        self._versao += 1
        self._ajustar = self._ajustar or enquadrar
        self._linhas, self._repartidas = {}, {}
        tamanhos = sorted(math.dist(x.peca.a, x.peca.b) for x in conteudo.pecas if x.peca.id not in self.sem_nome)
        self._mediana = tamanhos[len(tamanhos) // 2] if tamanhos else math.inf
        for x in (*conteudo.pecas, *conteudo.detalhes):
            if x.arestas:
                self._linhas[id(x)] = x.linhas
        self.update()

    def definir_partes(self, partes: dict[str, tuple]) -> None:
        self.partes, self._repartidas = partes, {}
        self.update()

    def definir_ferramenta(self, nome: str) -> None:
        if nome != self.ferramenta:
            self.ferramenta, self.marcados, self.apontado, self.face = nome, [], None, None
        self.setCursor(Qt.CursorShape.ArrowCursor if nome in ESCOLHEM else Qt.CursorShape.CrossCursor)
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
        if self.ferramenta == CARGA_PLANO and self._canto_do_plano(tuple(ponto)):
            return
        self.marcados.append(tuple(ponto))
        if len(self.marcados) >= (self.pontos_do_grupo if self.ferramenta == qd.PARAFUSOS else PONTOS[self.ferramenta]):
            prontos, self.marcados = self.marcados, []
            if self.ferramenta == qd.BARRA:
                self.marcados = [prontos[-1]]
            self.pontosMarcados.emit(self.ferramenta, prontos)
        self.update()

    def _canto_do_plano(self, ponto) -> bool:
        """MET.35: o ponto que fecha o plano da carga, ou o que não entra nele."""
        if any(math.dist(ponto, q) <= nm.MESMO_NO for q in self.marcados):
            if len(self.marcados) >= 3 and math.dist(ponto, self.marcados[0]) <= nm.MESMO_NO:
                self.fechar_plano()
            return True
        if len(self.marcados) >= 3 and c3.desvio_do_plano([*self.marcados, ponto]) > c3.PLANO:
            self.pontoRecusado.emit("Este ponto está fora do plano dos outros. Marque outro, ou feche com Enter.")
            return True
        return False

    def fechar_plano(self) -> None:
        if self.ferramenta == CARGA_PLANO and len(self.marcados) >= 3:
            prontos, self.marcados = self.marcados, []
            self.pontosMarcados.emit(CARGA_PLANO, prontos)
            self.update()

    def keyPressEvent(self, ev) -> None:  # noqa: N802
        if ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.ferramenta == CARGA_PLANO:
            self.fechar_plano()
        else:
            super().keyPressEvent(ev)

    # --- mouse --------------------------------------------------------------------------------------------------------
    def _camera(self) -> e3.Camera:
        self.camera.largura, self.camera.alto = float(max(self.width(), 50)), float(max(self.height(), 50))
        if self._ajustar:
            self.camera.enquadrar(self.conteudo.pontos)
            self._ajustar = False
        return self.camera

    def wheelEvent(self, ev) -> None:  # noqa: N802
        self._rodando.start()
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
        elif ev.button() == Qt.MouseButton.LeftButton and self.ferramenta not in ESCOLHEM:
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
                peca = e3.peca_na_tela(self.conteudo, self._camera(), ev.position().toTuple(), detalhes=self._com_corpo)
                if peca is not None:
                    self.ultimo_menu = ev.position().toTuple()
                    self.menuPedido.emit(peca.id, ev.globalPosition().toPoint())
        elif botao == Qt.MouseButton.LeftButton and self.alca is not None:
            if self._andou:                                        # sem arrasto, a ponta fica presa ao cursor até o segundo clique
                self.soltar_alca(self._destino())
        elif botao == Qt.MouseButton.LeftButton and self._andou:
            ids, nos = e3.na_janela(self.conteudo, self._camera(), self._de.toTuple(), ev.position().toTuple(), self._com_corpo)
            self.clicando(self.janelaEscolheu.emit, ids, nos, soma)
        elif botao == Qt.MouseButton.LeftButton:
            self._clicar(ev.position().toTuple(), soma)
        self.update()

    def _clicar(self, q, soma: bool) -> None:
        camera = self._camera()
        self.onde_clicou = QPointF(*q)
        self.ultimo_clique = QPointF(*q)
        if self.ferramenta == EDITAR_CARGA and not self.so_pecas and (carga := cd.alvo_no_ponto(self.alvos_de_carga, QPointF(*q))) is not None:
            self.cargaClicada.emit(*carga)
            return
        ver_nos = self.mostrar_nos and self.ferramenta not in (qd.LIGACAO, qd.AJUSTE, CARGA_BARRA) and not self.so_pecas
        no = e3.mais_perto(camera, self.conteudo.dos_nos, q, NO_PX) if ver_nos else None
        if no is not None:
            self.clicando(self.nosEscolhidos.emit, [self.conteudo.nos[no].ponto], soma)
            return
        peca = e3.peca_na_tela(self.conteudo, camera, q, detalhes=self._com_corpo)
        self.clicando(self.pecaClicada.emit, peca.id if peca else "", soma)

    def mouseDoubleClickEvent(self, ev) -> None:  # noqa: N802
        if ev.button() == Qt.MouseButton.MiddleButton:
            self.enquadrar()
        else:
            self.mousePressEvent(ev)

    def leaveEvent(self, _ev) -> None:  # noqa: N802
        self.editor.apontar_caixa(None)
        self.apontado = None
        self.passou.emit(None)
        self.update()

    def apontar(self, pos, modificadores=Qt.KeyboardModifier.NoModifier) -> None:
        camera = self._camera()
        if self.ferramenta in NA_FACE:
            self._apontar_na_face((pos.x(), pos.y()))
            return
        self.apontado = None if self.ferramenta in ESCOLHEM and self.alca is None else e3.apontar(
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
        if self.ferramenta in NA_FACE:
            x, y = self.cursor_na_face
            return f"{self.face.nome}   x {1000 * x + 0.0:.0f}   y {1000 * y + 0.0:.0f} mm   {a.tipo}".rstrip()
        x, y, z = a.ponto
        return f"X {_m(x)}   Y {_m(y)}   Z {_m(z)} m" + (f"   {a.tipo} {a.nome}".rstrip() if a.tipo else "")

    # --- desenho ------------------------------------------------------------------------------------------------------
    def paintEvent(self, _ev) -> None:  # noqa: N802
        self._camera()
        estado = self._estado_do_fundo()
        if estado != self._estado_pintado:                         # o cursor andando só repinta o que está na mão
            self._fundo, self._estado_pintado = qd.fundo_em_imagem(self, self._pintar_fundo, QPainter), estado
        p = qd.pintor(self, self, QPainter)
        p.drawPixmap(0, 0, self._fundo)
        self._destaque(p)
        self._centro_de_gravidade(p)
        self._traco_do_grupo(p) if self.ferramenta in NA_FACE else self._traco(p)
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
        self._pintado()

    def _estado_do_fundo(self) -> tuple:
        """Tudo o que muda o desenho da estrutura."""
        c = self.camera
        return (self.size().toTuple(), self.devicePixelRatioF(), self.font().key(), qd.cores_do_tema(), self._versao,
                c.giro, c.altura, c.escala, c.alvo, self.selecao, self.em_conjunto, tuple(self.nos_escolhidos), tuple(self.previa), tuple(self.marcados),
                self.cores, frozenset(self.sem_nome), self.plano, self.cota, self.mostrar_nomes, self.mostrar_rotulos, self.unifilar, self.mostrar_nos,
                self.mostrar_cargas, self._girando, tuple(self.partes.items()), self.editor.esconde,
                tuple(self.figuras_de_carga), self.casos_ocultos, self.casos_do_usuario, self.carga_escolhida, self.tracejadas)

    def _pintar_fundo(self, p) -> None:
        """A estrutura com malha, níveis, nós, cargas e nomes, sem o que acompanha o cursor."""
        p.drawPixmap(0, 0, self._camada_das_pecas())
        self._previa(p)
        if self.mostrar_nos:
            self._nos(p)
        self.alvos_de_carga = []
        if self.mostrar_cargas:
            self._cargas(p)
            if self.unifilar:                                      # as setas do peso do pilar correm em cima da linha dele
                self._pecas(p, so_eixos=True)
                if self.mostrar_nos:
                    self._nos(p)
        self._nomes(p)
        if self.mostrar_cargas:
            self._pintor_das_cargas.escrever_pesos()

    def _camada_das_pecas(self) -> QPixmap:
        """MT.1: malha, níveis e peças. Quando só mudam a seleção ou poucas peças, repinta em volta delas."""
        c = self.camera
        estado = (self.size().toTuple(), self.devicePixelRatioF(), self.font().key(), qd.cores_do_tema(), c.giro, c.altura, c.escala, c.alvo,
                  tuple(self.marcados), self.plano, self.cota, self._girando, self.conteudo.eixos, self.conteudo.niveis, self._caixa(0.0),
                  tuple(self.partes.items()), self.editor.esconde, self.tracejadas, self.unifilar)
        if self._das_pecas is not None and self._das_pecas[0] == estado:
            _estado, selecao, em_conjunto, imagem, ocupados, pintado = self._das_pecas
            mudaram = self.selecao ^ selecao if self.em_conjunto == em_conjunto else self.selecao | selecao
            janelas = self._que_mudaram(mudaram, *pintado) if len(mudaram) <= PARCIAL_ATE else None
            if janelas is not None:
                if len(janelas):
                    self._repintar(imagem, janelas)
                self._ocupados = ocupados.copia()
                self._das_pecas = estado, self.selecao, self.em_conjunto, imagem, ocupados, (self.conteudo, self._linhas, self.cores)
                return imagem
        imagem = qd.fundo_em_imagem(self, self._pintar_pecas, QPainter)
        self._das_pecas = estado, self.selecao, self.em_conjunto, imagem, self._ocupados.copia(), (self.conteudo, self._linhas, self.cores)
        return imagem

    def _pintar_pecas(self, p) -> None:
        self._ocupados = qd.Ocupados()
        self._malha(p)
        self._niveis(p)
        self._pecas(p)

    def _que_mudaram(self, ids, conteudo, linhas, cores) -> np.ndarray | None:
        """Os retângulos da tela a repintar: em volta das peças de `ids` e das que não são as mesmas de quando a camada foi pintada, onde estavam e
        onde estão. None quando são muitas."""
        if conteudo is self.conteudo and cores == self.cores:
            return self._em_volta(ids)
        antes, agora = ({(x.peca.id, id(x.arestas), x.peca.a, x.peca.b): x for x in (*e.pecas, *e.detalhes)} for e in (conteudo, self.conteudo))
        outras = {k[0] for k in antes.keys() ^ agora.keys()}
        if cores != self.cores:
            outras |= {i for i in cores.keys() | self.cores.keys() if cores.get(i) != self.cores.get(i)}
        ids = outras | ids
        if len(ids) > PARCIAL_ATE:
            return None
        return np.concatenate([self._em_volta(ids, conteudo, linhas), self._em_volta(ids)])

    def _em_volta(self, ids, conteudo=None, linhas=None) -> np.ndarray:
        """Os retângulos da tela (n × 4) que o desenho destas peças toca. O da barra vai em pedaços, para a inclinada não levar a tela toda."""
        saida, linhas = [], self._linhas if linhas is None else linhas
        conteudo = conteudo or self.conteudo
        for x in (*conteudo.pecas, *conteudo.detalhes) if ids else ():
            if x.peca.id not in ids:
                continue
            pontas, eixo = np.array([x.peca.a, x.peca.b], float), np.array(x.peca.linha, float)
            corpo = linhas.get(id(x))
            detalhe = x.peca.tipo in av.DETALHES
            na_tela = self.camera.em_bloco(eixo if corpo is None else np.concatenate([corpo.reshape(-1, 3), eixo]))[0]
            if detalhe or corpo is None and not np.any(pontas[0] != pontas[1]):
                saida.append([*na_tela.min(0), *na_tela.max(0)])
                continue
            (a, b), sai = self.camera.em_bloco(pontas)[0], 0.0
            if corpo is not None or x.peca.arco:                   # até onde o perfil sai do eixo, ou a curva, da corda
                d = b - a
                t = np.clip((na_tela - a) @ d / max(float(d @ d), 1e-9), 0.0, 1.0)
                sai = float(np.abs(na_tela - a - t[:, None] * d).max())
            n = max(1, min(12, int(np.abs(b - a).min() / 40)))
            passos = a + np.linspace(0.0, 1.0, n + 1)[:, None] * (b - a)
            saida += [[*(np.minimum(p, q) - sai), *(np.maximum(p, q) + sai)] for p, q in zip(passos, passos[1:])]
        caixas = np.array(saida, float).reshape(-1, 4) + (-4.0, -4.0, 4.0, 4.0)
        return caixas[(caixas[:, 2] >= 0) & (caixas[:, 3] >= 0) & (caixas[:, 0] <= self.width()) & (caixas[:, 1] <= self.height())]

    def _repintar(self, imagem: QPixmap, janelas: np.ndarray) -> None:
        regiao = QRegion()
        for x0, y0, x1, y1 in janelas.tolist():
            regiao += QRectF(x0, y0, x1 - x0, y1 - y0).toAlignedRect()
        self._janelas = _Janelas(self.size(), np.array([[q.left(), q.top(), q.right() + 1, q.bottom() + 1] for q in regiao], float).reshape(-1, 4))
        p = qd.pintor(self, imagem, QPainter)
        try:
            p.setClipRegion(regiao)
            p.fillRect(self.rect(), QColor(CORES.fundo_vista))
            self._pintar_pecas(p)
        finally:
            self._janelas = None
            p.end()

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
        movendo = self._andou and self._botao in (Qt.MouseButton.RightButton, Qt.MouseButton.MiddleButton) or self._rodando.isActive()
        return movendo and len(self.conteudo.pecas) > MUITAS

    def _na_tela_em_bloco(self, linhas) -> list[QLineF]:
        """As linhas (n × 6, no espaço) que tocam a tela."""
        direita, cima, _longe = self.camera.base()
        matriz, alvo = np.array([direita, [-c for c in cima]]).T * self.camera.escala, np.asarray(self.camera.alvo)
        meio = np.array([self.width() / 2, self.height() / 2])
        a, b = ((linhas[:, i:i + 3] - alvo) @ matriz + meio for i in (0, 3))
        tamanho = 2 * meio
        dentro = ((np.maximum(a, b) >= 0) & (np.minimum(a, b) <= tamanho)).all(axis=1) & (np.abs(a - b).max(axis=1) > 0.7)
        if self._janelas is not None:                              # só o que passa pelo que se repinta
            onde = np.flatnonzero(dentro)
            dentro = onde[self._janelas.tocam(np.minimum(a, b)[onde] - 3.0, np.maximum(a, b)[onde] + 3.0)]
        return [QLineF(*q) for q in np.concatenate([a, b], axis=1)[dentro].tolist()]

    @property
    def _com_corpo(self) -> bool:
        """Se o zoom já mostra o corpo dos perfis, as chapas e os parafusos."""
        return self.camera.escala >= PERFIL_PX

    def _nas_janelas(self) -> tuple[list[int], list[int]]:
        """As posições das peças e dos detalhes que podem passar pelo que se repinta; todas, fora da repintura parcial."""
        n, todos = len(self.conteudo.pecas), len(self.conteudo.pecas) + len(self.conteudo.detalhes)
        if self._janelas is None:
            return list(range(n)), list(range(n, todos))
        direita, cima, _longe = self.camera.base()
        matriz, caixas = np.array([direita, [-c for c in cima]]).T * self.camera.escala, self.conteudo.das_caixas
        meio = ((caixas[:, :3] + caixas[:, 3:]) / 2 - np.asarray(self.camera.alvo)) @ matriz + (self.width() / 2, self.height() / 2)
        sai = (caixas[:, 3:] - caixas[:, :3]) / 2 @ np.abs(matriz) + 4.0
        onde = np.flatnonzero(self._janelas.tocam(meio - sai, meio + sai))
        return onde[onde < n].tolist(), onde[onde >= n].tolist()

    def _pecas(self, p, so_eixos: bool = False) -> None:
        corpo = self._com_corpo and not self._girando
        grupos: dict[tuple, list] = {}
        das_pecas, dos_detalhes = self._nas_janelas()
        trechos, comeco = self.conteudo.dos_trechos
        fim = [*comeco[1:].tolist(), len(trechos)]
        for k in das_pecas:
            x = self.conteudo.pecas[k]
            if so_eixos and not x.peca.barra_de_aco:
                continue
            dentro, fora = x.peca.id in self.selecao, x.peca.id in self.tracejadas
            if x.peca.id in self.partes and not dentro:
                for cor, *linhas in self._em_partes(x):
                    grupos.setdefault((False, fora, x.peca.tipo, cor), []).append((QColor(cor), None if self.unifilar and x.peca.barra_de_aco else linhas[0], *linhas[1:]))
            else:
                grupos.setdefault((dentro, fora, x.peca.tipo, self.cores.get(x.peca.id, "")), []).append((None, None if self.unifilar and x.peca.barra_de_aco else self._linhas.get(id(x)), trechos[comeco[k]:fim[k]], x))
        for (dentro, fora, *_tipo), pecas in sorted(grupos.items(), key=lambda g: g[0]):
            cor = pecas[0][0] or self._cor(pecas[0][3])
            corpos = [q[1] for q in pecas if q[1] is not None] if corpo else []
            if corpos:
                fina = QColor(cor)
                fina.setAlpha(60 if fora else 150)
                p.setPen(qd._caneta(fina, 1.0))  # noqa: SLF001
                p.drawLines(self._na_tela_em_bloco(np.concatenate(corpos)))
            p.setPen(qd._caneta(cor, 2.4 if dentro else 1.8, Qt.PenStyle.DashLine if fora else Qt.PenStyle.SolidLine))  # noqa: SLF001
            p.drawLines(self._na_tela_em_bloco(np.concatenate([q[2] for q in pecas])))
        for k in dos_detalhes if not self._girando and not so_eixos else ():                      # MET.26: a chapa e o parafuso só têm corpo
            x = self.conteudo.detalhes[k - len(self.conteudo.pecas)]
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
        estilo, quadrados = None, []                               # MT.1: os quadrados seguidos do mesmo estilo saem juntos

        def soltar() -> None:
            if quadrados:
                cor, cheio = estilo
                p.setPen(qd._caneta(cor, 1.4))  # noqa: SLF001
                p.setBrush(QColor(cor if cheio else CORES.fundo_vista))
                p.drawRects(quadrados)
                quadrados.clear()
        for k, (n, (x, y)) in enumerate(zip(self.conteudo.nos, self.camera.em_bloco(self.conteudo.dos_nos)[0].tolist())):
            dentro = bool(escolhidos) and _chave(n.ponto) in escolhidos
            vinculo = n.guardado.vinculo if n.guardado is not None else nm.AUTOMATICO
            if vinculo != nm.AUTOMATICO or k in self.conteudo.apoiam:
                soltar()
                self._apoio(p, QPointF(x, y), *((vinculo, QColor(CORES.texto)) if vinculo != nm.AUTOMATICO else (nm.ENGASTADO, QColor(CORES.texto_secundario))))
            d, este = 4.5 if dentro else 2.8, (CORES.selecao_vista if dentro else CORES.texto, dentro or bool(n.pecas))
            if este != estilo:
                soltar()
                estilo = este
            quadrados.append(QRectF(x - d, y - d, 2 * d, 2 * d))
        soltar()
        self._ocupados.quadrados(self.camera.em_bloco(self.conteudo.dos_nos)[0], 5.0)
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
        figuras = [f for f in self.figuras_de_carga if f.indice != PESO_PROPRIO] if self._girando else self.figuras_de_carga      # o peso de tudo espera parar
        self._pintor_das_cargas = cd.Pintor(self, p, figuras, self.casos_do_usuario, self.carga_escolhida,                 # MET.35
                                 self._de_perto and not self._girando)
        self.alvos_de_carga = self._pintor_das_cargas.pintar()
        escolhidos = {_chave(q) for q in self.nos_escolhidos}
        p.setPen(qd._caneta(CORES.vermelho, 1.8))  # noqa: SLF001
        for n in self.conteudo.nos:
            cargas = [x for x in n.guardado.cargas if f"{x.natureza}|{x.caso}" not in self.casos_ocultos] if n.guardado is not None else ()
            if not cargas:
                continue
            casos = {f"{x.natureza}|{x.caso}" for x in cargas}                       # MET.35: na cor do caso, quando é um só
            cor = cd.cor_do_caso(casos.pop(), self.casos_do_usuario) if len(casos) == 1 else QColor(CORES.vermelho)
            q, textos, escolhido = self._t(n.ponto), [], _chave(n.ponto) in escolhidos
            somas = {c: sum(getattr(x, c) for x in cargas) for c in nm.COMPONENTES}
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
                self._seta(p, QPointF(q.x() - SETA_PX * ux, q.y() - SETA_PX * uy), QPointF(q.x() - 5 * ux, q.y() - 5 * uy), cor)
                if escolhido or self._de_perto:
                    self._texto(p, QPointF(q.x() - (SETA_PX + 6) * ux, q.y() - (SETA_PX + 6) * uy), _valor(abs(v), "forca"), cor,
                                True, sempre=escolhido)
            textos += [f"{c[0].upper()}{c[1]} {_valor(somas[c], 'momento')}" for c in ("mx", "my", "mz") if abs(somas[c]) > 1e-9]
            if textos and (escolhido or self._de_perto):
                self._texto(p, QPointF(q.x() + 12, q.y() + 20), "  ".join(textos), cor, sempre=escolhido)
            p.setPen(qd._caneta(CORES.vermelho, 1.8))  # noqa: SLF001

    def _seta(self, p, a: QPointF, b: QPointF, cor: QColor) -> None:
        n = math.hypot(b.x() - a.x(), b.y() - a.y()) or 1.0
        ux, uy = (b.x() - a.x()) / n, (b.y() - a.y()) / n
        p.setPen(qd._caneta(cor, 1.8))  # noqa: SLF001
        p.drawLine(a, b)
        p.setBrush(cor)
        p.drawPolygon(QPolygonF([b, QPointF(b.x() - 8 * ux - 3.5 * uy, b.y() - 8 * uy + 3.5 * ux), QPointF(b.x() - 8 * ux + 3.5 * uy, b.y() - 8 * uy - 3.5 * ux)]))
        p.setBrush(Qt.BrushStyle.NoBrush)

    def _texto(self, p, onde: QPointF, texto: str, cor: QColor, centro: bool = False, sempre: bool = True) -> bool:
        """Escreve sem cobrir outro texto; `sempre` escreve de qualquer jeito."""
        chave = onde.x(), onde.y(), texto, centro
        pronto = self._lugar_dos_textos.get(chave)
        if pronto is None:
            largura, sobe, altura = self._medida(p, texto)
            r = QRectF(onde.x() - (largura / 2 if centro else 0), onde.y() - sobe / 2 - 1, largura, altura)
            pronto = self._lugar_dos_textos[chave] = r, self._ocupados.lugar((r,))
        r, lugar = pronto
        if not sempre and not self._ocupados.cabe(lugar):
            return False
        self._ocupados.ocupar(lugar)
        fundo = QColor(CORES.fundo_vista)
        fundo.setAlpha(200)
        p.fillRect(r, fundo)                                       # as linhas atrás não cortam o texto
        p.setPen(cor)
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, texto)
        return True

    def _medida(self, p, texto: str) -> tuple[int, int, int]:
        """(largura, subida, altura) do texto na letra do pintor, medido uma vez por letra."""
        letra = p.font().key()
        if self._medidas[0] != letra:
            m = p.fontMetrics()
            self._medidas = letra, m, m.ascent(), m.height(), {}
        _letra, m, sobe, altura, larguras = self._medidas
        largura = larguras.get(texto)
        if largura is None:
            largura = larguras[texto] = m.horizontalAdvance(texto)
        return largura, sobe, altura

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
        c, escolhidos, perto = self.camera, {_chave(q) for q in self.nos_escolhidos}, self._de_perto
        vista = c.giro, c.altura, c.escala, c.alvo, self.size().toTuple(), p.font().key()
        if vista != self._vista_dos_textos or len(self._lugar_dos_textos) > 50_000:      # MT.1: com a câmera parada, onde cada texto cabe é o mesmo
            self._vista_dos_textos, self._lugar_dos_textos = vista, {}
        retangulo = QRectF(self.rect()).adjusted(4, 4, -4, -4)
        lugares, fundos = (v.tolist() for v in self.camera.em_bloco(self.conteudo.dos_nos))
        nos = [(_chave(n.ponto) not in escolhidos if escolhidos else True, fundos[k], k) for k, n in enumerate(self.conteudo.nos if self.mostrar_nos else ())]
        for fora, _fundo, k in sorted(nos):
            if not fora or self.mostrar_nomes and perto:
                q = QPointF(*lugares[k])
                if retangulo.contains(q):
                    self._texto(p, QPointF(q.x() + 8, q.y() - 10), self.conteudo.nos[k].nome,
                                QColor(CORES.texto_secundario if fora else CORES.petroleo), sempre=not fora)
        (pa, fundos), (pb, _fundos) = (tuple(v.tolist() for v in self.camera.em_bloco(self.conteudo.das_pecas[:, i:i + 3])) for i in (0, 3))
        com_nome = [(x.peca.id not in self.selecao, fundos[k], k) for k, x in enumerate(self.conteudo.pecas if self.mostrar_rotulos else ())
                    if x.peca.id in self.selecao or perto and x.peca.id not in self.sem_nome]
        for fora, _fundo, k in sorted(com_nome):
            x, dentro, a, b = self.conteudo.pecas[k], not fora, QPointF(*pa[k]), QPointF(*pb[k])
            tamanho = math.hypot(b.x() - a.x(), b.y() - a.y())
            if x.peca.arco:                                # AS.4c: paralelo à corda, no meio do arco
                sai = self._t(x.peca.em(0.5)) - (a + b) / 2
                a, b = a + sai, b + sai
            if tamanho < 45 or not retangulo.contains((a + b) / 2):
                continue
            cheio = f"{x.peca.nome}  {x.peca.perfil}" if x.peca.perfil else x.peca.nome
            for texto in dict.fromkeys((cheio, x.peca.nome)):
                if self._medida(p, texto)[0] < tamanho - 30 and self._na_barra(p, x, a, b, texto, dentro):
                    break

    def _na_barra(self, p, x, a: QPointF, b: QPointF, texto: str, dentro: bool) -> bool:
        """O texto alinhado com a barra, por fora do perfil e sempre lido da esquerda para a direita ou de baixo para cima. Onde não cabe no meio
        dela (as diagonais de um X se cruzam ali), vai a um dos terços."""
        linhas = self._linhas.get(id(x)) if self._com_corpo and not (self.unifilar and x.peca.barra_de_aco) else None
        chave = a.x(), a.y(), b.x(), b.y(), texto, id(linhas)
        pronto = self._lugar_dos_textos.get(chave)
        if pronto is None:
            pronto = self._lugar_dos_textos[chave] = *self._ao_longo(p, linhas, x.peca, a, b, texto), linhas          # segura as linhas, que estão na chave pelo id
        ang, r, lugares, _linhas = pronto
        for k, (c, lugar) in enumerate(lugares):
            if not self._ocupados.cabe(lugar) and not (dentro and k == len(lugares) - 1):
                continue
            self._ocupados.ocupar(lugar)
            p.save()
            p.translate(c)
            p.rotate(ang)
            fundo = QColor(CORES.fundo_vista)
            fundo.setAlpha(200)
            p.fillRect(r, fundo)
            p.setPen(QColor((CORES.vermelho if self.em_conjunto else CORES.petroleo) if dentro else CORES.texto))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, texto)
            p.restore()
            return True
        return False

    def _ao_longo(self, p, linhas, peca, a: QPointF, b: QPointF, texto: str) -> tuple:
        """(ângulo, retângulo do texto, [(meio, lugar)] no meio e nos terços da barra)."""
        ang = math.degrees(math.atan2(b.y() - a.y(), b.x() - a.x()))
        ang = ang - 180 if ang > 89.5 else ang + 180 if ang < -90.5 else ang
        ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        nx, ny = uy, -ux                                           # para cima do texto
        largura, _sobe, altura = self._medida(p, texto)
        sai = self._saliencia(linhas, peca, a, (nx, ny)) + 3 + altura / 2
        lugares = []
        for k in (0.5, 0.3, 0.7) if not peca.arco else (0.5,):
            c = QPointF(a.x() + k * (b.x() - a.x()) + nx * sai, a.y() + k * (b.y() - a.y()) + ny * sai)
            lugares.append((c, self._ocupados.lugar(qd.Ocupados.girado(c, ang, largura, altura))))
        return ang, QRectF(-largura / 2, -altura / 2, largura, altura), lugares

    def _saliencia(self, linhas, peca, a: QPointF, n) -> float:
        """Quanto o perfil desenhado sai do eixo da barra na tela, na direção `n`, em px."""
        if linhas is None:
            return 0.0
        direita, cima, _longe = self.camera.base()
        eixo = (n[0] * np.asarray(direita) - n[1] * np.asarray(cima)) * self.camera.escala
        pontos = np.concatenate([linhas[:, :3], linhas[:, 3:]]) - np.asarray(self.camera.alvo)
        if peca.arco:                                       # só o que fica junto do texto, no meio do arco
            meio = np.subtract(peca.em(0.5), self.camera.alvo)
            pontos = pontos[np.linalg.norm(pontos - meio, axis=1) <= peca.comprimento / 8]
            if not len(pontos):                             # o tubo circular só tem as arestas das pontas
                pontos = (meio + pf.perfil(peca.perfil).h / 2000 * eixo / np.linalg.norm(eixo))[None]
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
        if self.ferramenta == qd.PLANO_FACE:               # AS.9z: os eixos que o plano vai ter
            if self.apontado is not None:
                plano = replace(pela_face(vista), origem=self.apontado.ponto)
                meio = MEIO_PLANO_PX / self.camera.escala
                p.setBrush(fundo)
                p.setPen(qd._caneta(CORES.ambar, 1.0, Qt.PenStyle.DashLine))  # noqa: SLF001
                p.drawPolygon(QPolygonF([self._t(plano.no_espaco(i * meio, k * meio)) for i, k in ((-1, -1), (1, -1), (1, 1), (-1, 1))]))
                p.setBrush(Qt.BrushStyle.NoBrush)
                qd.desenhar_scu(p, plano, self._t, True)
                q = self._t(self.apontado.ponto)
                qd.QuadroVista._etiqueta(self, p, QPointF(q.x() + 16, q.y() + 44), f"Plano da face de {self.face.nome}")  # noqa: SLF001
            return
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
        if self.ferramenta in ESCOLHEM and self.alca is None:
            return
        ultimo = self.ultimo_ponto
        if self.ferramenta == CARGA_PLANO and self.marcados:       # MET.35: o contorno já marcado, com o fechamento
            cor = QColor(CORES.ambar)
            p.setPen(qd._caneta(cor, 2.0))  # noqa: SLF001
            p.drawPolyline(QPolygonF([self._t(q) for q in self.marcados]))
            cor.setAlpha(40)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(cor)
            p.drawPolygon(QPolygonF([self._t(q) for q in (*self.marcados, *([a.ponto] if a is not None else []))]))
            p.setBrush(Qt.BrushStyle.NoBrush)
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


def _chave(p) -> tuple:
    return tuple(round(c, 3) + 0.0 for c in p)


def _m(v: float) -> str:
    return formatar_numero(v + 0.0, 2)


def _valor(v: float, grandeza: str) -> str:
    return f"{formatar_numero(em_apresentacao(v, grandeza), 2)} {unidade_de_apresentacao(grandeza)}"
