"""Janela «Renderizar» (ray tracing, 30/11/2026): escolhe o preset, o tamanho e a qualidade, renderiza a vista atual
fora da linha da tela (QThread, com andamento e Cancelar) e grava o PNG. O cálculo fica em estructo.render.raytracing.
"""
from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtGui import QAction, QImage, QPixmap
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout,
                               QGroupBox, QHBoxLayout, QLabel, QMenuBar, QMessageBox, QProgressBar, QPushButton, QSlider,
                               QVBoxLayout, QWidget)

from estructo.estilo3d import CORES_EXTRA
from estructo.geometria.solidos import e_de_aco
from estructo.render import raytracing as rt

TAMANHOS = (("HD (1280 × 720)", 1280, 720), ("Full HD (1920 × 1080)", 1920, 1080),
            ("2K (2560 × 1440)", 2560, 1440), ("4K (3840 × 2160)", 3840, 2160),
            ("Quadrado (1600 × 1600)", 1600, 1600))
# (rótulo, amostras por pixel, superamostragem): mais amostras = menos ruído; 2× = bordas mais nítidas
TEXTO_ENVIAR = "Enviar para a folha de perspectivas"
QUALIDADES = (("Rascunho (rápido, com ruído)", 64, 1), ("Boa", 256, 2), ("Alta (lenta)", 512, 2))
# ajustes (Eng. Rodrigo, 01/12): (chave, rótulo, mínimo, máximo, passo, casas, dica)
AJUSTES = (
    ("intensidade_sol", "Intensidade do sol", 0.0, 3.0, 0.1, 2, "Multiplica a luz principal (1 = a do preset)"),
    ("azimute_sol", "Posição do sol (azimute)", -180.0, 180.0, 5.0, 0,
     "Graus a partir da câmera, anti-horário visto de cima (0 = atrás de quem olha; no céu físico, o do mundo)"),
    ("elevacao_sol", "Altura do sol (elevação)", 2.0, 89.0, 1.0, 0, "Graus acima do horizonte"),
    ("sombra_macia", "Suavidade da sombra", 0.0, 0.5, 0.02, 2,
     "Tamanho da fonte de luz: 0 = sol de sombra dura; maior = sombra mais macia"),
    ("luz_dourada", "Luz dourada", 0.0, 1.0, 0.05, 2, "Cor da luz principal: 0 = branca; 1 = fim de tarde"),
    ("azul_sombra", "Azul da sombra", 0.0, 3.0, 0.1, 2, "Intensidade do céu frio que azula as sombras"),
    ("relevo", "Relevo do concreto", 0.0, 3.0, 0.1, 2,
     "Profundidade da rugosidade (mapa de relevo) do concreto e do piso: 0 = liso; 1 = a do preset"),
    ("halo", "Halo de brilho", 0.0, 1.0, 0.05, 2, "Brilho que se espalha em volta das partes claras (bloom)"),
    ("contorno", "Contorno das arestas", 0.0, 1.0, 0.05, 2, "Traço das arestas estilo esboço"),
    ("exposicao", "Exposição (EV)", -3.0, 3.0, 0.1, 1, "Clareia (+) ou escurece (−) a imagem toda"),
)


def valores_do_preset(nome: str) -> dict:
    """Os valores dos ajustes que reproduzem o preset sem mudança."""
    pr = rt.PRESETS[nome]
    az, el = (rt.AZIMUTE_SOL, rt.ELEVACAO_SOL) if pr.luz == "sol" else pr.sol[:2]
    b, d = np.asarray(rt.COR_LUZ_BRANCA), np.asarray(rt.COR_LUZ_DOURADA)
    t = float(np.clip(np.dot(np.asarray(pr.cor_sol) - b, d - b) / np.dot(d - b, d - b), 0.0, 1.0))
    return {"intensidade_sol": 1.0, "azimute_sol": az, "elevacao_sol": el, "sombra_macia": pr.tamanho_sol,
            "luz_dourada": t, "azul_sombra": 1.0, "relevo": 1.0, "halo": pr.halo, "contorno": pr.contorno, "exposicao": 0.0}


def _linear(cor) -> tuple:
    """Cor da tela (sRGB, 0 a 1) → albedo linear do render (IEC 61966-2-1)."""
    c = np.clip(np.asarray(cor, dtype=np.float64)[:3], 0.0, 1.0)
    return tuple(np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).tolist())


# cor própria da face cortada do concreto (Eng. Rodrigo, 01/12/2026: «sim, quero cor própria»): o verde-água do
# contorno do corte da vista 3D (estilo Trimble), para o corte do render casar com o da tela; muda na janela
COR_CORTE_PADRAO = (0.459, 0.788, 0.698)


# espessura do traço das arestas por tipo de peça, em vezes o traço normal (Eng. Rodrigo, 01/12/2026: «ferro com aresta
# fina, concreto em corte com aresta grossa»); vale nos presets com contorno das arestas
ARESTAS_PADRAO = {"ferro": 0.5, "concreto": 1.0, "corte": 3.0}
ARESTAS_ROTULOS = (("ferro", "Aresta dos ferros"), ("concreto", "Aresta do concreto"), ("corte", "Aresta do corte"))


def malhas_dos_prismas(prismas, corte=None, cor_corte=COR_CORTE_PADRAO, arestas=None, corte_concreto=()) -> list:
    """As malhas do render pelos sólidos mostrados. Edifício: a laje mais baixa com o papel «piso» (piso polido do
    preset interno) e o resto «concreto», com o material do preset; a estrutura metálica como aço pintado.
    Ferros em 3D: cada barra com a cor dela (aço colorido, como na vista) e o concreto translúcido com a opacidade da
    vista; os marcadores de colisão ficam de fora. Com `corte` (o da vista: plano, caixa ou região), cada sólido é
    recortado e a face cortada fechada (`estructo.render.corte`); a caixa em si não entra no render (Eng. Rodrigo,
    01/12/2026). A face cortada do concreto sai com `cor_corte` (sRGB, fosca; None = a cor da peça); a do aço fica com a cor da peça. `arestas`
    ({"ferro", "concreto", "corte"}: espessura do traço, ARESTAS_PADRAO) dá a aresta de cada malha. `corte_concreto`
    (planos): recortam só o concreto, com a face cortada (o trecho de aço exposto do preset Armaduras)."""
    esp = dict(ARESTAS_PADRAO, **(arestas or {}))
    from estructo.cena3d import planos_do_corte
    from estructo.render import corte as rc
    from estructo_ui.vista3d.malha import malha_de_prismas
    planos = planos_do_corte(corte)
    # a cubeta é fôrma recuperável: vazio depois da desforma, como a vista no estilo Trimble (Eng. Rodrigo, 05/12/2026:
    # «o renderizador não reconheceu os vazios de cubetas»). O enchimento (EPS, cerâmica, bloco da treliçada) é
    # material: fica, fosco, com a cor dele (estructo.estilo3d), para as nervuras aparecerem entre os blocos
    prismas = [p for p in prismas if p.tipo not in ("Colisão", "Cubeta")]
    lajes = [p for p in prismas if p.tipo == "Laje"]
    z_piso = min((p.z1 for p in lajes), default=None)
    grupos: dict = {}
    for p in prismas:
        cor, op = getattr(p, "cor", None), float(getattr(p, "opacidade", 1.0))
        if p.tipo == "Ferro" and cor is not None:
            chave = ("cor", rt.Material(cor=_linear(cor), rugosidade=0.35, metalico=0.2, especular=0.5,
                                        opacidade=op))
        elif e_de_aco(p):
            chave = ("cor", rt.ACO_PINTADO)
        elif cor is not None and op < 1.0:
            chave = ("cor", rt.Material(cor=_linear(cor), rugosidade=0.8, especular=0.3, opacidade=op))
        elif p.tipo == "Enchimento":
            chave = ("cor", rt.Material(cor=_linear(CORES_EXTRA["Enchimento"]), rugosidade=0.95, especular=0.1))
        elif p.tipo == "Laje" and z_piso is not None and abs(p.z1 - z_piso) < 1e-3:
            chave = ("papel", "piso")
        else:
            chave = ("papel", "concreto")
        grupos.setdefault(chave, []).append(p)
    saida = []
    cortes: dict = {}             # opacidade da peça → (vértices, triângulos, contagem) da face cortada
    todos_planos = planos
    for (modo, valor), lista in grupos.items():
        ferro = modo == "cor" and (valor.metalico > 0 or valor == rt.ACO_PINTADO)
        planos = todos_planos if ferro else (*todos_planos, *corte_concreto)
        if planos:
            # um sólido por vez: a tampa de cada um fecha só a seção dele (sólidos que se encostam ou se cruzam, como
            # a viga no pilar, não viram um contorno só)
            vs, ts, n = [], [], 0
            for p in lista:
                m = malha_de_prismas([p])
                v, t = np.asarray(m.pontos, float), np.asarray(m.triangulos)
                if len(t) == 0 or rc.fora_da_caixa(v, planos):
                    continue
                if not rc.dentro_da_caixa(v, planos):
                    v, t, tampa = rc.recortar(v, t, planos, com_tampa=True)
                    if cor_corte is not None and not ferro and tampa.any():
                        # a face cortada da peça translúcida segue a transparência dela (os ferros por trás
                        # continuam à vista: P39 cortado na vertical, Predator, 01/12/2026)
                        cv, ct, cn = cortes.setdefault(valor.opacidade if modo == "cor" else 1.0, ([], [], [0]))
                        cv.append(v)
                        ct.append(t[tampa] + cn[0])
                        cn[0] += len(v)
                        t = t[~tampa]
                if len(t):
                    vs.append(v)
                    ts.append(t + n)
                    n += len(v)
            if not ts:
                continue
            v, t = np.concatenate(vs), np.concatenate(ts)
        else:
            m = malha_de_prismas(lista)
            v, t = np.asarray(m.pontos), np.asarray(m.triangulos)
        a = esp["ferro"] if ferro else esp["concreto"]
        if modo == "cor":
            saida.append(rt.MalhaRender(v, t, material=valor, aresta=a))
        else:
            saida.append(rt.MalhaRender(v, t, papel=valor, aresta=a))
    for op, (cv, ct, _n) in sorted(cortes.items()):
        saida.append(rt.MalhaRender(np.concatenate(cv), np.concatenate(ct),
                                    material=rt.Material(cor=_linear(cor_corte), rugosidade=0.9, especular=0.2,
                                                         opacidade=op),
                                    aresta=esp["corte"]))
    return saida



FRACAO_EXPOSTA = 0.35       # preset Armaduras: fração do comprimento do concreto sem concreto (aço exposto)


def planos_trecho_exposto(prismas, alvo, fracao: float = FRACAO_EXPOSTA) -> tuple:
    """Preset Armaduras (Eng. Rodrigo, 10/12/2026: «deixe um trecho com o aço exposto, sem concreto»): o plano que tira
    o concreto do lado + do maior lado da caixa do concreto (no pilar, a parte de cima, como a espera antes da
    concretagem do lance), perpendicular a ele e passando pelo `alvo` da câmera, para a imagem mostrar as duas partes:
    concreto de um lado do centro, aço exposto do outro. Alvo fora da peça: tira a `fracao` da ponta +. Sem concreto,
    nenhum plano."""
    from estructo.cena3d import PlanoCorte
    caixas = [p.caixa for p in prismas if p.tipo not in ("Ferro", "Colisão", "Cubeta")]
    if not caixas or fracao <= 0.0:
        return ()
    c = np.array(caixas, dtype=np.float64)
    lo, hi = c[:, :3].min(axis=0), c[:, 3:].max(axis=0)
    k = int(np.argmax(hi - lo))
    a = float(alvo[k])
    folga = 0.02 * (hi[k] - lo[k])
    corte = a if lo[k] + folga < a < hi[k] - folga else hi[k] - fracao * (hi[k] - lo[k])
    ponto = (lo + hi) / 2.0
    ponto[k] = corte
    n = np.zeros(3)
    n[k] = -1.0                       # mantém o lado − (o resto da peça)
    return (PlanoCorte(ponto=tuple(map(float, ponto)), normal=tuple(map(float, n))),)

ORCAMENTO_NERVURAS_RENDER = 3_000_000     # triângulos de nervura no render (o dobro da vista: imagem maior)


def malhas_das_nervuras(nervuras, prismas, camera: rt.CameraRender, largura: int, altura: int, corte=None,
                        aresta: float | None = None) -> list:
    """Nervuras das barras no render (P.4e3d3b, 10/12/2026): os mesmos trechos da vista (`colisao.nervuras`), escolhidos
    pela câmera e pela resolução do render, com o material da barra (o de `malhas_dos_prismas`). A barra escondida,
    translúcida ou fora dos sólidos mostrados fica lisa. Com `corte`, recortadas sem tampa (a do tubo liso fecha)."""
    if nervuras is None or not nervuras.barras:
        return []
    from estructo.cena3d import planos_do_corte
    from estructo.colisao import nervuras as nv
    from estructo.render import corte as rc
    por_barra = {p.elemento_id: p for p in prismas if p.tipo == "Ferro"}
    fora = frozenset(i for i in nervuras.barras
                     if i not in por_barra or float(getattr(por_barra[i], "opacidade", 1.0)) < 1.0)
    paralela = camera.meia_largura_paralela > 0
    visada = nv.Visada(camera.posicao, camera.alvo, camera.cima, camera.campo_visao, paralela,
                       camera.meia_largura_paralela * altura / max(largura, 1), max(int(largura), 1),
                       max(int(altura), 1))
    if not nervuras.com_caixas:
        nervuras.definir_caixas({i: p.caixa for i, p in por_barra.items()})
    escolhidos = nv.escolher(nervuras.trechos(visada, fora=fora), visada, orcamento=ORCAMENTO_NERVURAS_RENDER,
                             fora=fora)
    planos = planos_do_corte(corte)
    grupos: dict = {}
    for t in escolhidos:
        p = por_barra[t.ident]
        cor = getattr(p, "cor", None) or (0.6, 0.6, 0.6)
        v, tri = nervuras.malha(t)
        if planos:
            if rc.fora_da_caixa(v, planos):
                continue
            if not rc.dentro_da_caixa(v, planos):
                v, tri = rc.recortar(v, tri, planos, tampar=False)
                if not len(tri):
                    continue
        grupos.setdefault(tuple(cor), []).append((v, tri))
    saida = []
    for cor, lista in grupos.items():
        base = np.concatenate(([0], np.cumsum([len(v) for v, _t in lista])[:-1]))
        v = np.concatenate([v for v, _t in lista])
        t = np.concatenate([tri + b for (_v, tri), b in zip(lista, base)])
        saida.append(rt.MalhaRender(v, t, material=rt.Material(cor=_linear(cor), rugosidade=0.35, metalico=0.2,
                                                               especular=0.5),
                                    aresta=ARESTAS_PADRAO["ferro"] if aresta is None else aresta))
    return saida

def camera_do_vtk(camera, largura: int, altura: int) -> rt.CameraRender:
    """A câmera da vista (estructo.cena3d.Camera) para o render. O ângulo do VTK é o vertical, como o do render. A
    projeção ortogonal vira perspectiva estreita (10°) recuada até ver a mesma altura (escala_ortogonal)."""
    if not camera.ortogonal:
        return rt.CameraRender(posicao=tuple(camera.posicao), alvo=tuple(camera.alvo), cima=tuple(camera.cima),
                               campo_visao=math.degrees(camera.campo_visao))
    alvo, pos = np.asarray(camera.alvo, float), np.asarray(camera.posicao, float)
    d = pos - alvo
    d /= max(np.linalg.norm(d), 1e-9)
    fov = 10.0
    dist = 0.5 * camera.escala_ortogonal / math.tan(math.radians(fov / 2))
    return rt.CameraRender(posicao=tuple(alvo + dist * d), alvo=tuple(alvo), cima=tuple(camera.cima), campo_visao=fov)


class _Trabalho(QThread):
    andamento = Signal(int, int)
    pronto = Signal(object)          # np.ndarray (H, W, 3) ou None (cancelado)
    falhou = Signal(str)
    motor_usado = Signal(str)        # a variante do Mitsuba que rodou
    parcial = Signal(object)         # a imagem até a passada que acabou (o render se formando na tela)

    def __init__(self, malhas, camera, opcoes, variante: str | None = None) -> None:
        super().__init__()
        self.malhas, self.camera, self.opcoes, self.variante = malhas, camera, opcoes, variante
        self.cancelar = False

    def run(self) -> None:
        try:
            img = rt.renderizar(self.malhas, self.camera, self.opcoes, andamento=self.andamento.emit,
                                cancelado=lambda: self.cancelar, informar=self.motor_usado.emit,
                                variante_pronta=self.variante, previa=self.parcial.emit)
        except Exception as e:      # noqa: BLE001 — a mensagem vai para a tela
            self.falhou.emit(str(e))
            return
        self.pronto.emit(img)


class DialogoRenderizar(QDialog):
    def __init__(self, pai, prismas, camera, enviar=None, corte=None, nervuras=None) -> None:
        """`enviar(jpeg, largura_px, altura_px)`: leva a imagem à folha de perspectivas (quem abriu a janela grava no
        projeto, com desfazer); devolve o aviso ou levanta ValueError com o motivo. Sem ele, o botão não aparece."""
        super().__init__(pai)
        self._enviar = enviar
        self.setObjectName("dialogoRenderizar")
        self.setWindowTitle("Renderizar (ray tracing)")
        self.prismas, self.camera_vista = list(prismas), camera
        self.corte = corte                 # o corte da vista (plano, caixa ou região): o render recorta as peças
        self.nervuras = nervuras           # P.4e3d3b: nervuras das barras perto da câmera (colisao.nervuras.Nervuras)
        self.cor_corte = COR_CORTE_PADRAO
        self.imagem: np.ndarray | None = None
        self.trabalho: _Trabalho | None = None
        col = QVBoxLayout(self)
        form = QFormLayout()
        self.preset = QComboBox()
        self.preset.setObjectName("renderPreset")
        for chave, p in rt.PRESETS.items():
            self.preset.addItem(p.rotulo, chave)
        self.preset.setToolTip("Estilo do render: luz, fundo e materiais (cada um feito por uma imagem de referência)")
        self.tamanho = QComboBox()
        self.tamanho.setObjectName("renderTamanho")
        for rotulo, w, h in TAMANHOS:
            self.tamanho.addItem(rotulo, (w, h))
        self.tamanho.setCurrentIndex(1)
        self.tamanho.setToolTip("Tamanho da imagem em pixels")
        self.qualidade = QComboBox()
        self.qualidade.setObjectName("renderQualidade")
        for rotulo, spp, k in QUALIDADES:
            self.qualidade.addItem(rotulo, (spp, k))
        self.qualidade.setCurrentIndex(1)
        self.qualidade.setToolTip("Amostras por pixel e superamostragem: mais qualidade, menos ruído e mais tempo")
        # motor (Eng. Rodrigo, 01/12: «Os dois, NVIDIA primeiro»): placa NVIDIA (OptiX) se houver, senão o processador
        self.motor = QComboBox()
        self.motor.setObjectName("renderMotor")
        for chave, rotulo in rt.MOTORES.items():
            self.motor.addItem(rotulo, chave)
        self.motor.setToolTip("Onde o render roda: a placa NVIDIA é muitas vezes mais rápida que o processador")
        self.ruido = QCheckBox("Remover ruído (OptiX, placa NVIDIA)")
        self.ruido.setObjectName("renderRemoverRuido")
        self.ruido.setChecked(True)
        self.ruido.setToolTip("Limpa o granulado do ray tracing com o removedor de ruído da NVIDIA, guiado pela cor e "
                              "pela normal das superfícies (só com a placa NVIDIA)")
        self.rotulo_motor = QLabel()
        self.rotulo_motor.setObjectName("renderMotorUsado")
        self.motor.currentIndexChanged.connect(lambda _i: self._atualizar_motor())
        form.addRow("Preset", self.preset)
        form.addRow("Tamanho", self.tamanho)
        form.addRow("Qualidade", self.qualidade)
        form.addRow("Motor", self.motor)
        if corte is not None:
            # cor própria da face cortada (Eng. Rodrigo, 01/12/2026); só aparece com a caixa ou o plano de corte
            self.b_cor_corte = QPushButton()
            self.b_cor_corte.setObjectName("renderCorCorte")
            self.b_cor_corte.setToolTip("Cor da face cortada do concreto pela caixa de corte")
            self.b_cor_corte.clicked.connect(self.escolher_cor_corte)
            self._mostrar_cor_corte()
            form.addRow("Cor do corte", self.b_cor_corte)
        form.addRow("", self.ruido)
        form.addRow("", self.rotulo_motor)
        self._atualizar_motor()
        col.addLayout(form)
        caixa = QGroupBox("Luz e efeitos")
        caixa.setObjectName("renderAjustes")
        f2 = QFormLayout(caixa)
        self.ajustes: dict[str, QDoubleSpinBox] = {}
        self.deslizantes: dict[str, QSlider] = {}
        self._luz_dourada_mexida = False
        for chave, rotulo, lo, hi, passo, casas, dica in AJUSTES:
            c = QDoubleSpinBox()
            c.setObjectName(f"render_{chave}")
            c.setRange(lo, hi)
            c.setSingleStep(passo)
            c.setDecimals(casas)
            c.setToolTip(dica)
            c.setFixedWidth(80)
            # controle deslizante (Eng. Rodrigo, 01/12): um passo do campo = um passo do deslizante
            d = QSlider(Qt.Horizontal)
            d.setObjectName(f"render_{chave}_deslizante")
            d.setRange(0, round((hi - lo) / passo))
            d.setToolTip(dica)
            d.valueChanged.connect(lambda i, c=c, lo=lo, passo=passo: c.setValue(lo + i * passo))
            c.valueChanged.connect(lambda v, d=d, lo=lo, passo=passo: self._mover(d, round((v - lo) / passo)))
            linha = QWidget()
            h = QHBoxLayout(linha)
            h.setContentsMargins(0, 0, 0, 0)
            h.addWidget(d, 1)
            h.addWidget(c)
            f2.addRow(rotulo, linha)
            self.ajustes[chave] = c
            self.deslizantes[chave] = d
            self._mover(d, round((c.value() - lo) / passo))      # o campo já nasce com valor (0)
        self.ajustes["luz_dourada"].valueChanged.connect(lambda _v: setattr(self, "_luz_dourada_mexida", True))
        self.arestas: dict[str, QDoubleSpinBox] = {}
        for chave, rotulo in ARESTAS_ROTULOS:
            if chave == "corte" and corte is None:
                continue
            c = QDoubleSpinBox()
            c.setObjectName(f"render_aresta_{chave}")
            c.setRange(0.0, 5.0)
            c.setSingleStep(0.5)
            c.setDecimals(1)
            c.setValue(ARESTAS_PADRAO[chave])
            c.setFixedWidth(80)
            c.setToolTip("Espessura do traço das arestas, em vezes o traço normal (0 = sem traço; vale com o "
                         "contorno das arestas ligado)")
            f2.addRow(rotulo, c)
            self.arestas[chave] = c
        padrao = QPushButton("Valores do preset")
        padrao.setObjectName("renderPadrao")
        padrao.setToolTip("Volta os ajustes aos valores do preset escolhido")
        padrao.clicked.connect(self.valores_do_preset)
        f2.addRow(padrao)
        col.addWidget(caixa)
        self.caixa_ajustes = caixa
        # menu das configurações avançadas (Eng. Rodrigo, 01/12): «Luz e efeitos» fica escondido até ser pedido
        self.menu = QMenuBar(self)
        self.menu.setObjectName("renderMenu")
        conf = self.menu.addMenu("&Configurações")
        self.acao_ajustes = QAction("&Luz e efeitos (avançado)", self)
        self.acao_ajustes.setObjectName("renderMostrarAjustes")
        self.acao_ajustes.setCheckable(True)
        self.acao_ajustes.setShortcut("Ctrl+L")
        self.acao_ajustes.setToolTip("Mostra ou esconde os ajustes de sol, sombra, cor da luz, relevo, halo, "
                                     "contorno e exposição")
        self.acao_ajustes.toggled.connect(caixa.setVisible)
        conf.addAction(self.acao_ajustes)
        acao_padrao = QAction("&Valores do preset", self)
        acao_padrao.setObjectName("renderMenuPadrao")
        acao_padrao.setToolTip("Volta os ajustes aos valores do preset escolhido")
        acao_padrao.triggered.connect(self.valores_do_preset)
        conf.addAction(acao_padrao)
        conf.setToolTipsVisible(True)
        col.setMenuBar(self.menu)
        caixa.hide()
        self.preset.currentIndexChanged.connect(lambda _i: self.valores_do_preset())
        self.valores_do_preset()
        self.previa = QLabel("A vista atual é renderizada com luz e sombras reais (pode levar alguns minutos).")
        self.previa.setObjectName("renderPrevia")
        self.previa.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.previa.setMinimumSize(480, 270)
        col.addWidget(self.previa, 1)
        self.barra = QProgressBar()
        self.barra.setObjectName("renderAndamento")
        self.barra.hide()
        col.addWidget(self.barra)
        botoes = QHBoxLayout()
        botoes.addStretch(1)
        self.b_render = QPushButton("Renderizar")
        self.b_render.setObjectName("renderIniciar")
        self.b_render.setToolTip("Renderiza a vista atual com o preset escolhido")
        self.b_render.clicked.connect(self.iniciar)
        self.b_cancelar = QPushButton("Cancelar")
        self.b_cancelar.setObjectName("renderCancelar")
        self.b_cancelar.setToolTip("Para o render na próxima passada")
        self.b_cancelar.setEnabled(False)
        self.b_cancelar.clicked.connect(self.cancelar)
        self.b_salvar = QPushButton("Salvar PNG…")
        self.b_salvar.setObjectName("renderSalvar")
        self.b_salvar.setToolTip("Grava a imagem renderizada em PNG")
        self.b_salvar.setEnabled(False)
        self.b_salvar.clicked.connect(self.salvar)
        self.b_folha = QPushButton(TEXTO_ENVIAR)
        self.b_folha.setObjectName("renderFolha")
        self.b_folha.setToolTip("Põe a imagem renderizada na folha «Perspectivas da estrutura» da emissão (a 001), no "
                                "primeiro lugar livre; desfaz com Ctrl+Z")
        self.b_folha.setEnabled(False)
        self.b_folha.setVisible(enviar is not None)
        self.b_folha.clicked.connect(self.enviar_para_folha)
        for b in (self.b_render, self.b_cancelar, self.b_salvar, self.b_folha):
            botoes.addWidget(b)
        col.addLayout(botoes)

    @staticmethod
    def _mover(deslizante: QSlider, i: int) -> None:
        """Acompanha o campo sem devolver o valor arredondado a ele."""
        deslizante.blockSignals(True)
        deslizante.setValue(i)
        deslizante.blockSignals(False)

    def _mostrar_cor_corte(self) -> None:
        r, g, b = (round(255 * c) for c in self.cor_corte)
        self.b_cor_corte.setStyleSheet(f"background-color: rgb({r}, {g}, {b}); min-width: 60px;")

    def escolher_cor_corte(self, cor=None) -> None:
        """A cor da face cortada: `cor` (sRGB 0 a 1) ou a do seletor de cores."""
        if cor is None:
            from PySide6.QtGui import QColor
            from PySide6.QtWidgets import QColorDialog
            q = QColorDialog.getColor(QColor.fromRgbF(*self.cor_corte), self, "Cor do corte")
            if not q.isValid():
                return
            cor = (q.redF(), q.greenF(), q.blueF())
        self.cor_corte = tuple(float(c) for c in cor)
        self._mostrar_cor_corte()

    def _atualizar_motor(self) -> None:
        """Mostra em que motor o render vai rodar; o removedor de ruído só fica ativo com a placa NVIDIA."""
        try:
            v = rt.escolher_variante(self.motor.currentData())
        except Exception:                      # noqa: BLE001 — sem Mitsuba neste computador
            v = None
        gpu = bool(v and v.startswith("cuda"))
        self.ruido.setEnabled(gpu)
        if v is None:
            self.rotulo_motor.setText("Mitsuba 3 não instalado")
        elif self.motor.currentData() == "gpu" and not gpu:
            self.rotulo_motor.setText(f"Sem placa NVIDIA: roda no {rt.NOMES_VARIANTE.get(v, v)}")
        else:
            # sem a placa (Eng. Rodrigo, 01/12: «Processador, com aviso do tempo»)
            self.rotulo_motor.setText(f"Roda na {rt.NOMES_VARIANTE[v]}" if gpu
                                      else f"Roda no {rt.NOMES_VARIANTE.get(v, v)}: lento, a qualidade Boa pode "
                                           "levar mais de uma hora (use o Rascunho)")

    def _motor_usado(self, v: str) -> None:
        """Depois de escolher o motor: avisa se a placa NVIDIA existe mas o OptiX não rodou (driver antigo)."""
        if not v.startswith("cuda") and self.motor.currentData() != "cpu" and rt.ha_placa_nvidia():
            self.rotulo_motor.setText(f"A placa NVIDIA não rodou o teste do OptiX (o motivo fica no registro; "
                                      f"pode ser o driver): rodou no {rt.NOMES_VARIANTE.get(v, v)}")
        elif v.startswith("cuda"):
            self.rotulo_motor.setText(f"Rodou na {rt.NOMES_VARIANTE[v]}")
        else:
            self.rotulo_motor.setText(f"Rodou no {rt.NOMES_VARIANTE.get(v, v)}")

    def valores_do_preset(self) -> None:
        for chave, v in valores_do_preset(self.preset.currentData()).items():
            self.ajustes[chave].setValue(v)
        self._luz_dourada_mexida = False

    def opcoes(self) -> rt.OpcoesRender:
        w, h = self.tamanho.currentData()
        spp, k = self.qualidade.currentData()
        a = {c: x.value() for c, x in self.ajustes.items()}
        if not self._luz_dourada_mexida:
            a["luz_dourada"] = None        # a cor do preset exata (a escala branca–dourada só a aproxima)
        return rt.OpcoesRender(largura=w, altura=h, amostras=spp, passadas=16, preset=self.preset.currentData(),
                               superamostragem=k, motor=self.motor.currentData(),
                               remover_ruido=self.ruido.isChecked() and self.ruido.isEnabled(), **a)

    def iniciar(self) -> None:
        if self.trabalho is not None:
            return
        import importlib.util
        if importlib.util.find_spec("mitsuba") is None or importlib.util.find_spec("drjit") is None:
            # ambiente sem o Mitsuba (requirements.txt ainda não instalado neste computador)
            self._falhou("O Mitsuba 3 não está instalado neste computador. Feche o Estructo e abra de novo pelo "
                         "«Abrir Estructo», que instala as dependências novas.")
            return
        op = self.opcoes()
        # o Mitsuba e o Dr.Jit são carregados e a variante é ativada AQUI, na linha da tela: o primeiro import do
        # Dr.Jit dentro do QThread derrubou o Estructo sem mensagem (queda nativa no Predator, 01/12/2026). Na
        # primeira vez, a placa NVIDIA é testada num processo à parte (alguns segundos)
        self.previa.setText("Preparando o motor do render…")
        QApplication.processEvents()
        try:
            if rt.sonda_pendente(op.motor, op.preset):
                # IU.F11b (05/12/2026): a sonda é só um processo à parte; esperar por ela fora da linha da tela (a
                # vigia mediu 2,4 s de tela parada no 1.º Renderizar). O resultado fica guardado para a `variante`
                from estructo_ui.janelas import em_segundo_plano
                em_segundo_plano.executar(lambda: rt.optix_funciona(op.preset), "Testando a placa de vídeo…",
                                          self, titulo="Renderizar")
            v = rt.variante(op.motor, op.preset)
        except Exception as e:      # noqa: BLE001 — a mensagem vai para a tela
            self._falhou(str(e))
            return
        camera = camera_do_vtk(self.camera_vista, op.largura, op.altura)
        exposto = (planos_trecho_exposto(self.prismas, camera.alvo)
                   if rt.preset(op.preset).trecho_exposto else ())
        malhas = malhas_dos_prismas(self.prismas, self.corte, self.cor_corte,
                                    {k: c.value() for k, c in self.arestas.items()}, corte_concreto=exposto)
        malhas += malhas_das_nervuras(self.nervuras, self.prismas, camera, op.largura * op.superamostragem,
                                      op.altura * op.superamostragem, self.corte, self.arestas["ferro"].value())
        self.trabalho = _Trabalho(malhas, camera, op, variante=v)
        self.trabalho.andamento.connect(self._andamento)
        self.trabalho.pronto.connect(self._pronto)
        self.trabalho.parcial.connect(self._mostrar)
        self.trabalho.falhou.connect(self._falhou)
        self.trabalho.motor_usado.connect(self._motor_usado)
        self.trabalho.finished.connect(self._terminou)
        self.barra.setRange(0, 1000)
        self.barra.setValue(0)
        self.barra.show()
        self.b_render.setEnabled(False)
        self.b_cancelar.setEnabled(True)
        self.trabalho.start()

    def cancelar(self) -> None:
        if self.trabalho is not None:
            self.trabalho.cancelar = True

    def _andamento(self, feitas: int, total: int) -> None:
        self.barra.setRange(0, total)
        self.barra.setValue(feitas)

    def _pronto(self, img) -> None:
        if img is None:
            if self.imagem is None:
                self.previa.setText("Render cancelado.")
            else:
                self._mostrar(self.imagem)          # a que «Salvar» e «Enviar» usam, não a parcial do cancelado
            return
        self.imagem = np.ascontiguousarray(img)
        self.b_folha.setText(TEXTO_ENVIAR)          # a imagem nova ainda não foi enviada
        self.previa.setToolTip("")
        self._mostrar(self.imagem)
        self.b_salvar.setEnabled(True)
        self.b_folha.setEnabled(True)

    def _mostrar(self, img) -> None:
        """A imagem na prévia: a parcial a cada passada (o render se formando) e a final."""
        im = np.ascontiguousarray(img)
        h, w = im.shape[:2]
        q = QImage(im.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()
        self.previa.setPixmap(QPixmap.fromImage(q).scaled(self.previa.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                                          Qt.TransformationMode.SmoothTransformation))

    def jpeg(self) -> bytes:
        """A imagem em JPEG (qualidade 92): é a que mora no projeto, na folha."""
        import io

        from PIL import Image
        buf = io.BytesIO()
        Image.fromarray(self.imagem).save(buf, "JPEG", quality=92)
        return buf.getvalue()

    @staticmethod
    def _confirmar(caixa, sim) -> bool:
        """Mostra a pergunta (botões em português) e diz se o usuário escolheu `sim` (separado para os testes)."""
        caixa.exec()
        return caixa.clickedButton() is sim

    def enviar_para_folha(self) -> str | None:
        if self.imagem is None or self._enviar is None:
            return None
        h, w = self.imagem.shape[:2]
        try:
            aviso = self._enviar(self.jpeg(), w, h)
        except ValueError as e:
            from estructo.desenho.perspectivas_folha import SEM_FOLHA
            if not str(e).startswith(SEM_FOLHA):
                QMessageBox.warning(self, "Enviar para a folha", str(e))
                return None
            # sem a folha (Eng. Rodrigo, 05/12/2026): oferece criar uma vazia e enviar nela
            caixa = QMessageBox(QMessageBox.Icon.Question, "Enviar para a folha",
                                "Não há folha de perspectivas no edifício.\n\n"
                                "Criar uma folha de perspectivas agora e enviar a imagem para ela?",
                                QMessageBox.StandardButton.NoButton, self)
            sim = caixa.addButton("Criar e enviar", QMessageBox.ButtonRole.YesRole)
            caixa.addButton("Cancelar", QMessageBox.ButtonRole.NoRole)
            caixa.setDefaultButton(sim)
            if not self._confirmar(caixa, sim):
                return None
            try:
                aviso = self._enviar(self.jpeg(), w, h, criar_folha=True)
            except ValueError as e2:
                QMessageBox.warning(self, "Enviar para a folha", str(e2))
                return None
        self.previa.setToolTip(aviso or "")
        self.b_folha.setText("Enviada à folha de perspectivas")
        return aviso

    def _falhou(self, msg: str) -> None:
        if self.imagem is not None:
            self._mostrar(self.imagem)
        QMessageBox.warning(self, "Renderizar", f"O render falhou: {msg}")

    def _terminou(self) -> None:
        self.trabalho = None
        self.barra.hide()
        self.b_render.setEnabled(True)
        self.b_cancelar.setEnabled(False)

    def salvar(self, caminho: str | None = None) -> str | None:
        if self.imagem is None:
            return None
        if not caminho:
            caminho, _ = QFileDialog.getSaveFileName(self, "Salvar render", "render.png", "PNG (*.png)")
        if not caminho:
            return None
        from PIL import Image
        Image.fromarray(self.imagem).save(caminho)
        return caminho

    def _parar_trabalho(self) -> None:
        if self.trabalho is not None:
            self.trabalho.cancelar = True
            self.trabalho.wait()

    def done(self, resultado) -> None:
        # 13/12/2026 (queda 0xC0000409 «QThread: Destroyed while thread is still running»): com WA_DeleteOnClose, Esc
        # e reject apagam a janela sem passar pelo closeEvent; a linha do render seguia solta até o programa fechar
        self._parar_trabalho()
        super().done(resultado)

    def closeEvent(self, ev) -> None:
        self._parar_trabalho()
        super().closeEvent(ev)
