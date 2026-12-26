"""Janela de análise da cortina de estacas (P.6h9), no estilo do visualizador do pórtico espacial, só com a cortina.

Pedido do Eng. Rodrigo (28/11/2026): «uma janela de análise exclusiva para a cortina de estacas, mostrando diagramas de
empuxo, diagrama de esforços, etc. No estilo do pórtico espacial, mas que mostre somente a cortina».

As mesmas regiões do visualizador do pórtico (`janelas.visualizador_esforcos`, layout do TQS):
1. área gráfica 3D com o cubo de vistas: a cortina (viga de coroamento e estacas até o pé calculado, translúcidas), o
   terreno contido, o fundo da escavação da fase, os apoios da fase (lajes e tirantes) com a reação, e o diagrama da
   grandeza escolhida com o gradiente de cores, a legenda e os máximos e mínimos (os mesmos atores do pórtico);
2. barra de seleção: fase (ou envoltória das fases) e trecho no acesso rápido; botões marcáveis em grupos;
3. árvore da cortina (trechos e fases) à esquerda;
4. tabela dos valores (z e grandeza) do trecho e da fase escolhidos, e a das reações dos apoios.

A tela não calcula: o resultado é o de `fundacoes.cortinas.dimensionamento.dimensionar_cortina` (recebido pronto ou
calculado numa linha de trabalho, fora da linha da interface) e os dados saem de `fundacoes.cortinas.visualizador`.
Valores na unidade de apresentação do projeto (tf, tf·m; deslocamento em cm), por estaca e característicos.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import (
    QComboBox, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QSlider, QSplitter, QTabWidget, QTableWidget,
    QTableWidgetItem, QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.fundacoes.cortinas import visualizador as vc
from estructo_ui.blocos.vista3d_bloco import Vista3DBloco
from estructo_ui.janelas import veredito_cortina as jvr
from estructo_ui.janelas import visualizador_esforcos as jve
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

# títulos curtos da legenda (cabem na barra de cores); o rótulo longo fica na tabela
LEGENDA = {"E": "Empuxo/estaca", "M": "Mk/estaca", "V": "Vk/estaca", "D": "Deslocamento"}
AVISO = "Resultados do motor do MuroCalc (conferido contra o próprio MuroCalc): por estaca, característicos"
BOTOES_RESULTADO = (("E", "Empuxo", "Empuxo ativo (lado contido), passivo (lado escavado) e água, por estaca."),
                    ("M", "M", "Momento fletor por estaca (característico)."),
                    ("V", "V", "Força cortante por estaca (característica)."),
                    ("D", "Desloc.", "Deslocamento horizontal da cortina (positivo para a escavação), em cm."))
COR_CONCRETO = (0.72, 0.72, 0.70)
COR_TERRENO = (0.62, 0.48, 0.32)
COR_ESCAVACAO = (0.45, 0.52, 0.58)
COR_LAJE = (0.55, 0.70, 0.85)
COR_TIRANTE = (0.95, 0.75, 0.25)
FAIXA_TERRENO = 3.0            # m: largura do terreno desenhado de cada lado


def apresentar(valor: float, grandeza: str) -> tuple[float, str]:
    """Valor interno → (valor, unidade) da tela: o deslocamento em cm; o resto na unidade do projeto (tf, tf·m)."""
    fisica = vc.GRANDEZAS[grandeza][1]
    if fisica == "comprimento":
        return valor * 100.0, "cm"
    u = un.unidade_de_apresentacao(fisica)
    return un.de_interna(valor, fisica, u), u


class _Calculo(QThread):
    """O cálculo da cortina fora da linha da interface."""
    pronto = Signal(object)

    def __init__(self, projeto, edificio, cortina) -> None:
        super().__init__()
        self.args = (edificio, cortina, projeto)

    def run(self) -> None:  # noqa: D401
        from estructo.fundacoes.cortinas import dimensionamento as dc
        try:
            r = dc.dimensionar_cortina(*self.args)
        except Exception as erro:  # noqa: BLE001 (o erro vai para a tela)
            r = dc.ResultadoCortina(erro=str(erro))
        self.pronto.emit(r)


class VistaCortina3D(Vista3DBloco):
    """A vista 3D da análise: fundo escuro como o do pórtico; a cortina, o terreno, os apoios e os diagramas."""
    ROTULOS_CUBO = None

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.atores_extra: list = []
        self.ren.AddObserver("StartEvent", lambda ren, _e: jve.ajustar_legendas(ren))      # VE.32
        self.definir_fundo(True)

    def definir_fundo(self, escuro: bool) -> None:
        self.escuro = escuro
        if escuro:
            self.ren.SetBackground(0.11, 0.12, 0.13)
            self.ren.SetBackground2(0.11, 0.12, 0.13)
        else:
            from estructo_ui.vista3d.renderer_vtk import fundo_trimble
            fundo_trimble(self.ren)             # regra 14: o fundo do Trimble no claro

    direcao = (1.0, 0.0)                     # eixo do primeiro trecho (planta)
    normal = (0.0, -1.0)                     # do lado contido para o escavado

    def vista_iso(self) -> None:
        """Vista inicial: de lado, do lado escavado e um pouco ao longo da cortina, de cima; os diagramas ficam no
        plano normal à cortina e aparecem abertos (de frente para a cortina eles ficariam de perfil)."""
        cam = self.ren.GetActiveCamera()
        self.ren.ResetCamera()
        foco = cam.GetFocalPoint()
        d = cam.GetDistance()
        ex, ey = self.direcao
        nx, ny = self.normal
        v = (-0.80 * ex + 0.55 * nx, -0.80 * ey + 0.55 * ny, 0.30)
        cam.SetViewUp(0, 0, 1)
        cam.SetPosition(foco[0] + v[0] * d, foco[1] + v[1] * d, foco[2] + v[2] * d)
        self.ren.ResetCamera()
        cam.Zoom(1.1)

    def mostrar_atores(self, atores: list, enquadrar: bool = False) -> None:
        self.ren.RemoveAllViewProps()
        for a in atores:
            self.ren.AddViewProp(a)
        if enquadrar or self._primeira:
            self.vista_iso()
            self._primeira = False
        self.desenhar()


def _ator(poly_ou_fonte, cor, opacidade=1.0, largura=None):
    from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
    m = vtkPolyDataMapper()
    if hasattr(poly_ou_fonte, "GetOutputPort"):
        m.SetInputConnection(poly_ou_fonte.GetOutputPort())
    else:
        m.SetInputData(poly_ou_fonte)
    a = vtkActor()
    a.SetMapper(m)
    p = a.GetProperty()
    p.SetColor(*cor)
    p.SetOpacity(opacidade)
    if largura is not None:
        p.SetLineWidth(largura)
    return a


def _poligono(pontos):
    from vtkmodules.vtkCommonCore import vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
    pts, cel = vtkPoints(), vtkCellArray()
    cel.InsertNextCell(len(pontos))
    for p in pontos:
        cel.InsertCellPoint(pts.InsertNextPoint(*p))
    poly = vtkPolyData()
    poly.SetPoints(pts)
    poly.SetPolys(cel)
    return poly


def _caixa(base4, z0, z1):
    """Prisma de base quadrilátera (planta) de z0 a z1, como polígonos."""
    from vtkmodules.vtkFiltersCore import vtkAppendPolyData
    ap = vtkAppendPolyData()
    em = [(x, y, z0) for x, y in base4]
    ec = [(x, y, z1) for x, y in base4]
    ap.AddInputData(_poligono(em))
    ap.AddInputData(_poligono(ec))
    for i in range(4):
        j = (i + 1) % 4
        ap.AddInputData(_poligono([em[i], em[j], ec[j], ec[i]]))
    ap.Update()
    return ap.GetOutput()


def _tubo(a, b, raio, lados=20):
    from vtkmodules.vtkFiltersCore import vtkTubeFilter
    from vtkmodules.vtkFiltersSources import vtkLineSource
    ln = vtkLineSource()
    ln.SetPoint1(*a)
    ln.SetPoint2(*b)
    t = vtkTubeFilter()
    t.SetInputConnection(ln.GetOutputPort())
    t.SetRadius(raio)
    t.SetNumberOfSides(lados)
    t.CappingOn()
    t.Update()
    return t


def _texto(p, s, cor, tamanho=12):
    from vtkmodules.vtkRenderingCore import vtkBillboardTextActor3D
    a = vtkBillboardTextActor3D()
    a.SetInput(s)
    a.SetPosition(*p)
    tp = a.GetTextProperty()
    tp.SetFontSize(tamanho)
    tp.SetColor(*cor)
    tp.SetJustificationToCentered()
    tp.SetShadow(True)
    a.ForceOpaqueOn()            # sem isso o texto entra na passada translúcida e fica apagado atrás das estacas
    return a


def atores_da_cortina(cortina, resultado, cota_planta: float, fase: str, trechos: set[str] | None,
                      camadas: set[str], cor_texto=(0.93, 0.95, 0.97)) -> list:
    """Atores do modelo da cortina (sem os diagramas): viga, estacas, terreno, escavação e apoios da fase."""
    from estructo.modelo import cortinas as mc
    topo = mc.cota_do_topo(cortina, cota_planta)
    saida = []
    esp_all = vc.trechos_no_espaco(cortina, resultado, cota_planta)
    for esp in esp_all:
        if trechos is not None and esp.nome not in trechos:
            continue
        (ax, ay), (bx, by) = esp.a, esp.b
        nx, ny = esp.normal
        L = math.hypot(bx - ax, by - ay) or 1.0
        ex, ey = (bx - ax) / L, (by - ay) / L
        if "modelo" in camadas:
            hb = esp.b_viga / 2
            base = [(ax - ex * hb + nx * hb, ay - ey * hb + ny * hb), (bx + ex * hb + nx * hb, by + ey * hb + ny * hb),
                    (bx + ex * hb - nx * hb, by + ey * hb - ny * hb), (ax - ex * hb - nx * hb, ay - ey * hb - ny * hb)]
            saida.append(_ator(_caixa(base, topo - esp.h_viga, topo), COR_CONCRETO, 0.30))
            for x, y in esp.estacas or (esp.meio,):
                saida.append(_ator(_tubo((x, y, topo - esp.h_viga), (x, y, topo - esp.z_pe), esp.D / 2), COR_CONCRETO,
                                   0.22))
            saida.append(_texto(((ax + bx) / 2, (ay + by) / 2, topo + 0.6), esp.nome, cor_texto, 13))
        if "terreno" in camadas:
            w = FAIXA_TERRENO
            contido = [(ax, ay, topo), (bx, by, topo), (bx - nx * w, by - ny * w, topo), (ax - nx * w, ay - ny * w, topo)]
            saida.append(_ator(_poligono(contido), COR_TERRENO, 0.35))
            nome_fase = fase if fase != vc.ENVOLTORIA else (esp.fases[-1] if esp.fases else "")
            z_f = esp.fundo.get(nome_fase)
            if z_f is not None:
                zf = topo - z_f
                esc = [(ax, ay, zf), (bx, by, zf), (bx + nx * w, by + ny * w, zf), (ax + nx * w, ay + ny * w, zf)]
                saida.append(_ator(_poligono(esc), COR_ESCAVACAO, 0.35))
                saida.append(_texto((ax - ex * 0.3 + nx * w, ay - ey * 0.3 + ny * w, zf + 0.3),
                                    f"escavação {un.formatar_numero(z_f, 2)} m",
                                    cor_texto, 11))
    if "apoios" in camadas:
        linhas = list(getattr(cortina, "linhas_tirante", None) or [])
        for ap in vc.apoios(cortina, resultado, cota_planta, fase):
            if trechos is not None and ap.trecho not in trechos:
                continue
            esp = next(e for e in esp_all if e.nome == ap.trecho)
            (ax, ay), (bx, by) = esp.a, esp.b
            nx, ny = esp.normal
            L = math.hypot(bx - ax, by - ay) or 1.0
            ex, ey = (bx - ax) / L, (by - ay) / L
            z = ap.base[2]
            uf = un.unidade_de_apresentacao("forca_por_comprimento")
            rot = "—" if ap.Rk_m is None else (
                f"{un.formatar_numero(un.de_interna(ap.Rk_m, 'forca_por_comprimento', uf), 2)} {uf}")
            if ap.tipo == "tirante" and ap.linha and 1 <= ap.linha <= len(linhas):
                lt = linhas[ap.linha - 1]
                al = float(lt.alpha)
                d = (-nx * math.cos(al), -ny * math.cos(al), -math.sin(al))
                p0 = ap.base
                p1 = tuple(p0[k] + d[k] * float(lt.L_l) for k in range(3))
                p2 = tuple(p1[k] + d[k] * float(lt.L_b) for k in range(3))
                saida.append(_ator(_tubo(p0, p1, 0.03, 8), COR_TIRANTE, 1.0))
                saida.append(_ator(_tubo(p1, p2, max(float(lt.D_b or 0.15) / 2, 0.06), 12), COR_TIRANTE, 0.9))
                saida.append(_texto(tuple(p0[k] + d[k] * 4.0 for k in range(3)), f"T{ap.linha}: {rot}", cor_texto, 12))
            else:
                w = 1.5
                placa = [(ax + nx * 0.4, ay + ny * 0.4), (bx + nx * 0.4, by + ny * 0.4),
                         (bx + nx * (0.4 + w), by + ny * (0.4 + w)), (ax + nx * (0.4 + w), ay + ny * (0.4 + w))]
                saida.append(_ator(_caixa(placa, z - 0.08, z + 0.08), COR_LAJE, 0.55))
                # no começo do trecho, fora da placa: a vista inicial olha ao longo da cortina a partir dele, e o texto
                # no meio ficaria atrás das estacas translúcidas
                pm = (ax - ex * 0.3 + nx * (0.4 + w), ay - ey * 0.3 + ny * (0.4 + w), z + 0.35)
                saida.append(_texto(pm, f"{ap.tipo}: {rot}", cor_texto, 12))
    return saida


class JanelaAnaliseCortina(QWidget):
    """A janela de análise da cortina. `resultado` pronto (da janela de cálculo) ou None: calcula fora da linha da
    interface ao abrir."""
    fechada = Signal(object)
    calculada = Signal(object)          # P.6h9c: o veredito, para a planta e o painel se atualizarem

    def __init__(self, projeto, edificio, cortina, cota_planta: float, resultado=None, parent=None) -> None:
        super().__init__(parent, Qt.WindowType.Window)
        self.setObjectName("janelaAnaliseCortina")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(f"Estructo • Análise da cortina {cortina.nome}")
        self.projeto, self.edificio, self.cortina, self.cota_planta = projeto, edificio, cortina, float(cota_planta)
        self.resultado = None
        self.grandeza = "M"
        self.colorido = True
        self.modo_valores = "extremos"
        self.em_todas = False
        self.camadas = {"modelo", "terreno", "apoios"}
        self.cena = None
        self._calculo = None
        self.veredito = None

        barra = QFrame()
        barra.setObjectName("barraSelecaoEsforcos")
        pintar(barra, jve.estilo_barra)
        linhas = QVBoxLayout(barra)
        linhas.setContentsMargins(8, 6, 8, 4)
        linhas.setSpacing(4)
        rapido = QHBoxLayout()
        rapido.setSpacing(6)
        self.fase = QComboBox()
        self.fase.setObjectName("faseAnaliseCortina")
        self.fase.setMinimumWidth(240)
        self.trecho = QComboBox()
        self.trecho.setObjectName("trechoAnaliseCortina")
        for rotulo, w in (("Fase", self.fase), ("Trecho", self.trecho)):
            r = QLabel(rotulo)
            r.setObjectName("rotuloRapido")
            rapido.addWidget(r)
            rapido.addWidget(w)
        rapido.addStretch(1)
        self.aviso = QLabel(AVISO)
        self.aviso.setObjectName("avisoAnaliseCortina")
        pintar(self.aviso, lambda: f"background: {CORES.ambar_fundo}; color: #5A3B00; border: 1px solid {CORES.ambar};"
                                   " padding: 2px 8px; border-radius: 3px;")
        rapido.addWidget(self.aviso)
        linhas.addLayout(rapido)
        grupos = QHBoxLayout()
        grupos.setSpacing(0)
        grupos.setContentsMargins(0, 0, 0, 0)
        self.botoes: dict[str, QToolButton] = {}
        self._criar_acoes()
        for i, (titulo, conteudo) in enumerate(self._grupos()):
            if i:
                sep = QFrame()
                sep.setObjectName("separadorGrupo")
                sep.setFrameShape(QFrame.Shape.VLine)
                grupos.addWidget(sep)
            grupos.addWidget(self._grupo(titulo, conteudo))
        grupos.addStretch(1)
        linhas.addLayout(grupos)

        self.arvore = QTreeWidget()
        self.arvore.setObjectName("arvoreAnaliseCortina")
        self.arvore.setHeaderLabel("Cortina")
        dados = QWidget()
        dl = QVBoxLayout(dados)
        dl.setContentsMargins(4, 4, 4, 4)
        self.titulo_dados = QLabel("Valores")
        self.titulo_dados.setObjectName("tituloDadosAnaliseCortina")
        self.titulo_dados.setWordWrap(True)
        self.titulo_dados.setStyleSheet("font-weight: 600;")
        self.tabela = QTableWidget(0, 0)
        self.tabela.setObjectName("tabelaAnaliseCortina")
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.titulo_apoios = QLabel("Apoios da fase")
        self.titulo_apoios.setStyleSheet("font-weight: 600;")
        self.tabela_apoios = QTableWidget(0, 0)
        self.tabela_apoios.setObjectName("tabelaApoiosAnaliseCortina")
        self.tabela_apoios.verticalHeader().setVisible(False)
        self.tabela_apoios.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela_apoios.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        dl.addWidget(self.titulo_dados)
        dl.addWidget(self.tabela, 3)
        dl.addWidget(self.titulo_apoios)
        dl.addWidget(self.tabela_apoios, 1)
        # P.6h9c: o veredito no topo e todas as verificações numa aba (pedido do Eng. Rodrigo, 28/11/2026)
        self.faixa_veredito = jvr.FaixaVeredito()
        self.verificacoes = jvr.ArvoreVerificacoes()
        self.abas = QTabWidget()
        self.abas.setObjectName("abasAnaliseCortina")
        self.abas.addTab(dados, "Valores")
        self.abas.addTab(self.verificacoes, "Verificações")
        self.faixa_veredito.clicada.connect(lambda: self.abas.setCurrentWidget(self.verificacoes))
        self.verificacoes.fase_escolhida.connect(self._ir_para_a_fase)
        esquerda = QSplitter(Qt.Orientation.Vertical)
        esquerda.addWidget(self.arvore)
        esquerda.addWidget(self.abas)
        esquerda.setSizes([140, 660])

        self.vista = VistaCortina3D()
        self.estado = QLabel("Calculando a cortina…")
        self.estado.setObjectName("estadoAnaliseCortina")
        direita = QWidget()
        dc_ = QVBoxLayout(direita)
        dc_.setContentsMargins(0, 0, 0, 0)
        dc_.setSpacing(0)
        dc_.addWidget(self.vista, 1)
        dc_.addWidget(self.estado)
        divisao = QSplitter(Qt.Orientation.Horizontal)
        divisao.addWidget(esquerda)
        divisao.addWidget(direita)
        divisao.setStretchFactor(1, 1)
        divisao.setSizes([480, 1120])
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        col.addWidget(barra)
        faixa = QHBoxLayout()
        faixa.setContentsMargins(8, 6, 8, 6)
        faixa.addWidget(self.faixa_veredito)
        col.addLayout(faixa)
        col.addWidget(divisao, 1)
        self.fase.currentIndexChanged.connect(lambda _i: self.redesenhar())
        self.trecho.currentIndexChanged.connect(lambda _i: self.redesenhar())
        self.arvore.itemClicked.connect(lambda it, _c: self._escolher(it))
        self.resize(1600, 900)
        if resultado is not None:
            self.carregar(resultado)
        else:
            self._calculo = _Calculo(projeto, edificio, cortina)
            self._calculo.pronto.connect(self.carregar)
            self._calculo.start()

    # --- barra de seleção -------------------------------------------------------------------------------------------
    def _acao(self, chave: str, texto: str, dica: str, grupo: QActionGroup | None = None, marcada: bool = False,
              ao_mudar=None) -> QToolButton:
        a = QAction(texto, self)
        a.setCheckable(True)
        a.setChecked(marcada)
        a.setToolTip(dica)
        if grupo is not None:
            grupo.addAction(a)
        if ao_mudar is not None:
            a.toggled.connect(ao_mudar)
        b = QToolButton()
        b.setDefaultAction(a)
        b.setObjectName("botaoSegmento")
        b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.botoes[chave] = b
        return b

    def _criar_acoes(self) -> None:
        g = QActionGroup(self)
        g.setExclusive(True)
        self._resultado = [self._acao(f"res_{k}", t, d, g, k == self.grandeza,
                                      (lambda on, k=k: on and self._resultado_mudou(k)))
                           for k, t, d in BOTOES_RESULTADO]
        self._diagrama = [self._acao("gradiente", "Gradiente", "Cores do mínimo (azul) ao máximo (vermelho), com a "
                                     "legenda; desligado: positivo vermelho, negativo azul.", None, True,
                                     lambda on: self._gradiente(on))]
        gv = QActionGroup(self)
        gv.setExclusive(True)
        for rot, modo, dica in jve.VALORES:
            self._diagrama.append(self._acao(f"valores_{modo}", rot, dica, gv, modo == self.modo_valores,
                                             (lambda on, m=modo: on and self._valores(m))))
        self.zoom = self._deslizante(25, 400, 100, "Zoom dos diagramas (%).")
        self.texto = self._deslizante(8, 20, 11, "Tamanho dos valores (pt).")
        ge = QActionGroup(self)
        ge.setExclusive(True)
        self._estacoes = [self._acao("meio", "Meio do trecho", "Um diagrama no meio de cada trecho.", ge, True,
                                     lambda on: on and self._estacao(False)),
                          self._acao("estacas", "Todas as estacas", "Um diagrama em cada estaca do trecho (o mesmo "
                                     "valor por estaca, como as barras do pórtico).", ge, False,
                                     lambda on: on and self._estacao(True))]
        self._vista = [self._acao("modelo", "Modelo 3D", "Viga de coroamento e estacas até o pé calculado.", None, True,
                                  lambda on: self._camada("modelo", on)),
                       self._acao("terreno", "Terreno", "Terreno contido e fundo da escavação da fase.", None, True,
                                  lambda on: self._camada("terreno", on)),
                       self._acao("apoios", "Apoios", "Lajes e tirantes da fase, com a reação por metro.", None, True,
                                  lambda on: self._camada("apoios", on)),
                       self._acao("fundo", "Fundo escuro", "Fundo escuro ou claro.", None, True,
                                  lambda on: self._fundo(on))]

    def _deslizante(self, minimo: int, maximo: int, valor: int, dica: str) -> QSlider:
        s = QSlider(Qt.Orientation.Horizontal)
        s.setRange(minimo, maximo)
        s.setValue(valor)
        s.setToolTip(dica)
        s.setFixedWidth(90)
        s.valueChanged.connect(lambda _v: self._desenhar())
        return s

    def _grupos(self) -> list[tuple[str, list]]:
        z = QWidget()
        gl = QGridLayout(z)
        gl.setContentsMargins(0, 0, 0, 0)
        for i, (rot, s) in enumerate((("Zoom", self.zoom), ("Texto", self.texto))):
            r = QLabel(rot)
            r.setObjectName("rotuloDeslizante")
            gl.addWidget(r, i, 0)
            gl.addWidget(s, i, 1)
        return [("Resultado", self._resultado), ("Diagrama", self._diagrama + [z]), ("Estações", self._estacoes),
                ("Vista", self._vista)]

    @staticmethod
    def _grupo(titulo: str, conteudo: list) -> QWidget:
        w = QWidget()
        col = QVBoxLayout(w)
        col.setContentsMargins(6, 0, 6, 0)
        col.setSpacing(2)
        grade = QGridLayout()
        grade.setSpacing(3)
        for i, c in enumerate(conteudo):
            grade.addWidget(c, i % 2, i // 2)
        col.addLayout(grade)
        t = QLabel(titulo)
        t.setObjectName("tituloGrupo")
        t.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        col.addWidget(t)
        return w

    # --- estado -----------------------------------------------------------------------------------------------------
    def carregar(self, resultado) -> None:
        self.resultado = resultado
        if resultado.erro or not resultado.trechos:
            self.faixa_veredito.mostrar(vc.veredito(resultado))
            self.estado.setText(f"Sem análise: {resultado.erro or 'a cortina não tem trechos calculados'}")
            return
        self.estado.setText(f"Situação da cortina: {resultado.estado}")
        self.veredito = jvr.guardar(self.cortina, resultado)
        self.faixa_veredito.mostrar(self.veredito)
        self.verificacoes.mostrar(vc.verificacoes(resultado), varios_trechos=len(resultado.trechos) > 1)
        self.calculada.emit(self.veredito)
        self.fase.blockSignals(True)
        self.trecho.blockSignals(True)
        self.fase.clear()
        fases = vc.nomes_das_fases(resultado.trechos[0])
        for f in fases:
            self.fase.addItem(f, f)
        self.fase.addItem(vc.ENVOLTORIA, vc.ENVOLTORIA)
        finais = [f["fase"]["nome"] for f in resultado.trechos[0].analise.get("fases") or () if f["fase"].get("final")]
        self.fase.setCurrentIndex(max(0, self.fase.findData(finais[-1] if finais else fases[-1])))
        self.trecho.clear()
        self.trecho.addItem("Todos", None)
        for t in resultado.trechos:
            self.trecho.addItem(t.nome, t.nome)
        self.fase.blockSignals(False)
        self.trecho.blockSignals(False)
        self.arvore.clear()
        raiz = QTreeWidgetItem([self.cortina.nome])
        self.arvore.addTopLevelItem(raiz)
        for t in resultado.trechos:
            it = QTreeWidgetItem([f"{t.nome} — {t.n_estacas} estacas, ficha {un.formatar_numero(t.ficha or 0.0, 2)} m"])
            it.setData(0, Qt.ItemDataRole.UserRole, (t.nome, None))
            raiz.addChild(it)
            for f in vc.nomes_das_fases(t) + [vc.ENVOLTORIA]:
                fi = QTreeWidgetItem([f])
                fi.setData(0, Qt.ItemDataRole.UserRole, (t.nome, f))
                it.addChild(fi)
        self.arvore.expandToDepth(0)
        esp = vc.trechos_no_espaco(self.cortina, resultado, self.cota_planta)
        if esp:
            (ax, ay), (bx, by) = esp[0].a, esp[0].b
            L = math.hypot(bx - ax, by - ay) or 1.0
            self.vista.direcao, self.vista.normal = ((bx - ax) / L, (by - ay) / L), esp[0].normal
        self.redesenhar(enquadrar=True)

    def _ir_para_a_fase(self, fase: str) -> None:
        i = self.fase.findData(fase)
        if i >= 0:
            self.fase.setCurrentIndex(i)

    def fase_atual(self) -> str:
        return self.fase.currentData() or vc.ENVOLTORIA

    def trechos_atuais(self) -> set[str] | None:
        t = self.trecho.currentData()
        return None if t is None else {t}

    def _escolher(self, item) -> None:
        dado = item.data(0, Qt.ItemDataRole.UserRole)
        if not dado:
            self.trecho.setCurrentIndex(0)
            return
        nome, fase = dado
        self.trecho.setCurrentIndex(max(0, self.trecho.findData(nome)))
        if fase:
            self.fase.setCurrentIndex(max(0, self.fase.findData(fase)))

    def _resultado_mudou(self, chave: str) -> None:
        self.grandeza = chave
        self.redesenhar()

    def _gradiente(self, ligado: bool) -> None:
        self.colorido = ligado
        self._desenhar()

    def _valores(self, modo: str) -> None:
        self.modo_valores = modo
        self._desenhar()

    def _estacao(self, todas: bool) -> None:
        self.em_todas = todas
        self.redesenhar()

    def _camada(self, nome: str, ligada: bool) -> None:
        (self.camadas.add if ligada else self.camadas.discard)(nome)
        self._desenhar()

    def _fundo(self, escuro: bool) -> None:
        self.vista.definir_fundo(escuro)
        self._desenhar()

    # --- desenho ----------------------------------------------------------------------------------------------------
    def redesenhar(self, enquadrar: bool = False) -> None:
        if self.resultado is None or self.resultado.erro or not self.resultado.trechos:
            return
        self.cena = vc.cena(self.cortina, self.resultado, self.cota_planta, self.grandeza, self.fase_atual(),
                            self.trechos_atuais(), self.em_todas)
        self._preencher_tabelas()
        self._desenhar(enquadrar)

    def escala(self) -> float:
        esp = vc.trechos_no_espaco(self.cortina, self.resultado, self.cota_planta)
        alt = max((e.z_pe for e in esp), default=1.0)
        comp = sum(math.hypot(e.b[0] - e.a[0], e.b[1] - e.a[1]) for e in esp)
        diag = math.hypot(alt, comp) or 1.0
        frac = 0.0 if self.grandeza == "D" else 0.12
        if self.grandeza == "D":
            m = max(abs(self.cena.maximo), abs(self.cena.minimo)) or 1.0
            return 0.10 * diag / m * self.zoom.value() / 100.0
        return self.cena.escala_automatica(diag, frac) * self.zoom.value() / 100.0

    def _desenhar(self, enquadrar: bool = False) -> None:
        if self.cena is None:
            return
        cor = (0.93, 0.95, 0.97) if self.vista.escuro else (0.12, 0.14, 0.16)
        atores = atores_da_cortina(self.cortina, self.resultado, self.cota_planta, self.fase_atual(),
                                   self.trechos_atuais(), self.camadas, cor)
        diag = jve.atores_diagramas(self.cena, self.escala(), self.colorido,
                                    "nenhum" if self.em_todas else self.modo_valores, self.texto.value(),
                                    titulo=LEGENDA[self.grandeza], conversor=apresentar)
        if self.em_todas and self.modo_valores != "nenhum":
            # em todas as estacas o valor é o mesmo: escrito só no diagrama do meio de cada trecho
            meio = vc.cena(self.cortina, self.resultado, self.cota_planta, self.grandeza, self.fase_atual(),
                           self.trechos_atuais(), False)
            meio.maximo, meio.minimo = self.cena.maximo, self.cena.minimo
            so = jve.atores_diagramas(meio, self.escala(), self.colorido, self.modo_valores, self.texto.value(),
                                      titulo=LEGENDA[self.grandeza], conversor=apresentar)
            if "valores" in so:
                diag["valores"] = so["valores"]
        for chave, lista in diag.items():
            if chave == "valores" and not self.vista.escuro:
                for a in lista:
                    a.GetMapper().GetInputConnection(0, 0).GetProducer().GetTextProperty().SetColor(0.1, 0.1, 0.1)
            atores += lista
        self.atores_diagramas = diag
        self.vista.mostrar_atores(atores, enquadrar)

    def _preencher_tabelas(self) -> None:
        nome = self.trecho.currentData() or self.resultado.trechos[0].nome
        t = next(x for x in self.resultado.trechos if x.nome == nome)
        fase = self.fase_atual()
        curvas, linhas = vc.tabela(t, fase, self.grandeza)
        uz = "m"
        un_ = apresentar(0.0, self.grandeza)[1]
        self.titulo_dados.setText(f"{t.nome} • {fase} • {vc.GRANDEZAS[self.grandeza][0]} ({un_})")
        self.tabela.setColumnCount(1 + len(curvas))
        self.tabela.setHorizontalHeaderLabels([f"z ({uz})"] + curvas)
        # a tabela mostra a estação mais próxima de cada 10 cm e as dos extremos (o motor tem até milhares)
        sel = []
        if linhas:
            k = 0
            for i in range(int(math.floor(linhas[-1][0] * 10 + 1e-9)) + 1):
                alvo = i / 10
                while k + 1 < len(linhas) and abs(linhas[k + 1][0] - alvo) <= abs(linhas[k][0] - alvo):
                    k += 1
                sel.append(linhas[k])
            sel += [linhas[0], linhas[-1]]
        for j in range(1, len(curvas) + 1):
            vals = [l for l in linhas if l[j] is not None]
            if vals:
                sel += [max(vals, key=lambda l: l[j]), min(vals, key=lambda l: l[j])]
        sel = sorted(set(sel), key=lambda l: l[0])
        self.tabela.setRowCount(len(sel))
        for i, l in enumerate(sel):
            self.tabela.setItem(i, 0, QTableWidgetItem(un.formatar_numero(l[0], 2)))
            for j, v in enumerate(l[1:], start=1):
                txt = "" if v is None else un.formatar_numero(apresentar(v, self.grandeza)[0], 2)
                self.tabela.setItem(i, j, QTableWidgetItem(txt))
        aps = [a for a in vc.apoios(self.cortina, self.resultado, self.cota_planta, fase) if a.trecho == t.nome]
        uf = un.unidade_de_apresentacao("forca_por_comprimento")
        uk = un.unidade_de_apresentacao("forca")
        self.tabela_apoios.setColumnCount(4)
        self.tabela_apoios.setHorizontalHeaderLabels(["Apoio", "z (m)", f"Rk ({uf})", f"Rk por estaca ({uk})"])
        self.tabela_apoios.setRowCount(len(aps))
        for i, a in enumerate(aps):
            nome_ap = f"tirante T{a.linha}" if a.tipo == "tirante" else a.tipo
            vals = (nome_ap, un.formatar_numero(a.z, 2),
                    "—" if a.Rk_m is None else un.formatar_numero(un.de_interna(a.Rk_m, "forca_por_comprimento", uf), 2),
                    "—" if a.Rk is None else un.formatar_numero(un.de_interna(a.Rk, "forca", uk), 2))
            for j, v in enumerate(vals):
                self.tabela_apoios.setItem(i, j, QTableWidgetItem(v))
        self.titulo_apoios.setText(f"Apoios da fase ({len(aps)})" if aps else "Apoios da fase: nenhum (em balanço)")

    def closeEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        if self._calculo is not None and self._calculo.isRunning():
            self._calculo.wait(30000)
        self.fechada.emit(self)
        super().closeEvent(evento)
