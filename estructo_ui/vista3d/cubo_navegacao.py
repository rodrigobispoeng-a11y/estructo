"""Cubo de navegação (view cube) ÚNICO de todas as janelas 3D do Estructo (Eng. Rodrigo, 26/11/2026, thread
«Padronizar view cube nas janelas 3D»; toda janela 3D nova usa este componente, nunca um cubo próprio).

Aparência copiada da referência enviada por ele: cubo cinza claro com arestas e quinas chanfradas, nome em cada face,
contornos escuros finos, quatro setas triangulares (giro de um passo), duas setas curvas (giro no plano da tela),
círculo no canto superior direito (vista do lado oposto), cubo pequeno com seta no canto inferior direito (lista das
vistas padrão) e os eixos X vermelho, Y verde e Z azul saindo da quina de trás. O conjunto entra na vista com a
transparência do critério `vista3d_cubo_transparencia` (padrão 70 %).

Comportamento: clique numa face olha de frente para ela; numa aresta ou quina, na diagonal correspondente. O mouse
sobre uma parte do cubo (ou sobre um botão) acende um brilho suave amarelo claro no que será escolhido.

O desenho é 2D (QPainter, projeção própria do cubo pela direção da câmera principal) e entra no VTK como uma imagem
RGBA numa camada de cima; assim sai igual na tela, no desenho fora da tela e nas capturas, e a escolha do clique é um
teste de polígono em 2D, sem picker. Eixos do cubo: X = direita, Y = para trás, Z = para cima (os do modelo).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo_ui.observadores_vtk import fraco

# --- geometria do cubo chanfrado (lado 2, centro na origem) -----------------------------------------------------------
# Vértices = permutações com sinal de (1, P, Q): faces octogonais (|x| = 1), arestas retangulares (x + y = 1 + P) e
# quinas hexagonais (x + y + z = 1 + P + Q), como o cubo da referência.
P, Q = 0.80, 0.56

ROTULOS = {(1, 0, 0): "DIREITA", (-1, 0, 0): "ESQUERDA", (0, 1, 0): "TRÁS", (0, -1, 0): "FRENTE",
           (0, 0, 1): "TOPO", (0, 0, -1): "FUNDO"}

# Vistas padrão da lista do cubo pequeno (nomes do Eng. Rodrigo, 26/11/2026) → direção de onde a câmera olha
VISTAS_PADRAO = (("planta", "Planta", (0.0, 0.0, 1.0)), ("frontal", "Frontal", (0.0, -1.0, 0.0)),
                 ("direita", "Direita", (1.0, 0.0, 0.0)), ("esquerda", "Esquerda", (-1.0, 0.0, 0.0)),
                 ("posterior", "Posterior", (0.0, 1.0, 0.0)), ("fundo", "Fundo", (0.0, 0.0, -1.0)),
                 ("isometrica", "Isométrica", (1.0, -1.0, 1.0)))

# Cores (0–255) tiradas da referência
COR_CUBO = (214, 214, 214)
COR_CONTORNO = (40, 40, 40)
COR_TEXTO = (10, 10, 10)
COR_BOTAO = (205, 205, 205)
COR_BOTAO_CONTORNO = (120, 120, 120)
COR_BRILHO = (255, 241, 150)            # amarelo claro do brilho de seleção (pedido de 26/11/2026)
COR_EIXOS = {"x": (220, 30, 30), "y": (40, 200, 40), "z": (30, 30, 230)}

DIST_CAMERA = 7.0                       # distância da câmera do cubo (perspectiva suave, como na referência)
ESCALA = 0.19                           # 1 unidade do cubo = ESCALA × lado do quadro
ORIGEM_EIXOS = -1.18                    # quina (−a, −a, −a) de onde saem os eixos
COMPR_EIXOS = 1.45


def _poligonos() -> list[tuple[tuple[int, int, int], np.ndarray]]:
    """[(direção em sinais, vértices em ordem anti-horária vistos de fora)] das 6 faces, 12 arestas e 8 quinas."""
    out = []
    for eixo in range(3):                                   # faces
        for s in (1, -1):
            a, b = (eixo + 1) % 3, (eixo + 2) % 3
            pts = []
            for u, v in ((P, Q), (Q, P), (-Q, P), (-P, Q), (-P, -Q), (-Q, -P), (Q, -P), (P, -Q)):
                p = [0.0, 0.0, 0.0]
                p[eixo], p[a], p[b] = s, u, v
                pts.append(p)
            d = [0, 0, 0]
            d[eixo] = s
            out.append((tuple(d), _ordenar(np.array(pts), np.array(d, float))))
    for e1 in range(3):                                     # arestas
        for e2 in range(e1 + 1, 3):
            livre = 3 - e1 - e2
            for s1 in (1, -1):
                for s2 in (1, -1):
                    pts = []
                    for t in (Q, -Q):
                        for (c1, c2) in ((1.0, P), (P, 1.0)):
                            p = [0.0, 0.0, 0.0]
                            p[e1], p[e2], p[livre] = s1 * c1, s2 * c2, t
                            pts.append(p)
                    d = [0, 0, 0]
                    d[e1], d[e2] = s1, s2
                    out.append((tuple(d), _ordenar(np.array(pts), np.array(d, float))))
    for sx in (1, -1):                                      # quinas
        for sy in (1, -1):
            for sz in (1, -1):
                s = np.array([sx, sy, sz], float)
                pts = [s * np.array(perm) for perm in ((1, P, Q), (1, Q, P), (P, 1, Q), (Q, 1, P), (P, Q, 1),
                                                       (Q, P, 1))]
                out.append(((sx, sy, sz), _ordenar(np.array(pts), s)))
    return out


def _ordenar(pts: np.ndarray, normal: np.ndarray) -> np.ndarray:
    """Vértices do polígono convexo em ordem anti-horária em torno da normal externa."""
    c = pts.mean(axis=0)
    n = normal / np.linalg.norm(normal)
    u = pts[0] - c
    u -= n * (u @ n)
    u /= np.linalg.norm(u)
    v = np.cross(n, u)
    ang = np.arctan2((pts - c) @ v, (pts - c) @ u)
    return pts[np.argsort(ang)]


POLIGONOS = _poligonos()


def base_da_camera(direcao, cima) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(direita, cima, para o observador) da tela, pela direção de onde a câmera olha e pelo «para cima»."""
    d = np.asarray(direcao, float)
    d = d / (np.linalg.norm(d) or 1.0)
    up = np.asarray(cima, float)
    r = np.cross(up, d)
    if np.linalg.norm(r) < 1e-9:                            # «para cima» paralelo à direção: escolhe outro
        r = np.cross((0.0, 1.0, 0.0) if abs(d[1]) < 0.9 else (1.0, 0.0, 0.0), d)
    r /= np.linalg.norm(r)
    up = np.cross(d, r)
    return r, up, d


@dataclass(frozen=True)
class Botao:
    nome: str              # "cima", "baixo", "esquerda", "direita", "anti_horario", "horario", "oposta", "menu"
    poligono: tuple        # vértices em fração do quadro (x para a direita, y para baixo)


def _arco(cx, cy, r_ext, r_int, a0, a1, ponta_no_fim: bool, n=14) -> tuple:
    """Seta curva (faixa de anel de a0 a a1 graus, sentido trigonométrico na tela, y para baixo) com ponta."""
    def ponto(r, a):
        return (cx + r * math.cos(math.radians(a)), cy - r * math.sin(math.radians(a)))
    passo = (a1 - a0) / n
    fora = [ponto(r_ext, a0 + i * passo) for i in range(n + 1)]
    dentro = [ponto(r_int, a0 + i * passo) for i in range(n + 1)]
    rm, larg = (r_ext + r_int) / 2, (r_ext - r_int)
    ext = 9.0 if a1 > a0 else -9.0                          # a ponta avança 9° além do arco
    if ponta_no_fim:
        ponta = [ponto(rm + larg * 1.05, a1), ponto(rm, a1 + ext), ponto(rm - larg * 1.05, a1)]
        return tuple(fora + ponta + dentro[::-1])
    ponta = [ponto(rm - larg * 1.05, a0), ponto(rm, a0 - ext), ponto(rm + larg * 1.05, a0)]
    return tuple(fora + dentro[::-1] + ponta)


def _botoes() -> tuple[Botao, ...]:
    t = 0.065                                               # meia base dos triângulos
    h = 0.075
    return (
        Botao("cima", ((0.5 - t, 0.115), (0.5 + t, 0.115), (0.5, 0.115 - h))),
        Botao("baixo", ((0.5 - t, 0.885), (0.5 + t, 0.885), (0.5, 0.885 + h))),
        Botao("esquerda", ((0.115, 0.5 - t), (0.115, 0.5 + t), (0.115 - h, 0.5))),
        Botao("direita", ((0.885, 0.5 - t), (0.885, 0.5 + t), (0.885 + h, 0.5))),
        # setas curvas na parte de cima, como na referência: a da esquerda gira no sentido anti-horário
        Botao("anti_horario", _arco(0.5, 0.5, 0.41, 0.355, 108.0, 154.0, True)),
        Botao("horario", _arco(0.5, 0.5, 0.41, 0.355, 72.0, 26.0, True)),
        Botao("oposta", tuple((0.915 + 0.045 * math.cos(a), 0.085 + 0.045 * math.sin(a))
                              for a in np.linspace(0, 2 * math.pi, 24, endpoint=False))),
        Botao("menu", ((0.80, 0.80), (0.995, 0.80), (0.995, 0.995), (0.80, 0.995))),
    )


BOTOES = _botoes()


def _dentro(pt, pol) -> bool:
    """Ponto no polígono (regra par-ímpar)."""
    x, y = pt
    dentro = False
    n = len(pol)
    for i in range(n):
        x1, y1 = pol[i]
        x2, y2 = pol[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            dentro = not dentro
    return dentro


class DesenhoCubo:
    """Projeção, escolha pelo pixel e pintura do cubo num quadro quadrado de `lado` px."""

    def __init__(self, lado: int = 150, rotulos: dict | None = None) -> None:
        self.lado = int(lado)
        self.rotulos = dict(ROTULOS if rotulos is None else rotulos)

    # ------------------------------------------------------------------ projeção
    def projetar(self, pts, base) -> np.ndarray:
        """Pontos 3D do cubo → frações do quadro (x à direita, y para baixo), em perspectiva."""
        r, up, d = base
        pts = np.atleast_2d(np.asarray(pts, float))
        z = pts @ d
        s = DIST_CAMERA / (DIST_CAMERA - z)
        x = 0.5 + ESCALA * (pts @ r) * s
        y = 0.5 - ESCALA * (pts @ up) * s
        return np.column_stack([x, y])

    def visiveis(self, base) -> list[tuple[tuple, np.ndarray, np.ndarray]]:
        """[(direção, vértices 3D, vértices 2D)] das partes voltadas para a câmera, de trás para a frente."""
        d = base[2]
        olho = d * DIST_CAMERA
        out = []
        for direcao, pts in POLIGONOS:
            n = np.asarray(direcao, float)
            c = pts.mean(axis=0)
            if n @ (olho - c) > 1e-9:
                out.append((c @ d, direcao, pts, self.projetar(pts, base)))
        out.sort(key=lambda t: t[0])
        return [(dr, p3, p2) for _z, dr, p3, p2 in out]

    # ------------------------------------------------------------------ escolha
    def alvo(self, fx: float, fy: float, base) -> tuple | None:
        """O que está sob o ponto (fração do quadro, y para baixo): ("cubo", direção) ou ("botao", nome)."""
        if not (0.0 <= fx <= 1.0 and 0.0 <= fy <= 1.0):
            return None
        for direcao, _p3, p2 in reversed(self.visiveis(base)):
            if _dentro((fx, fy), p2):
                return ("cubo", direcao)
        for b in BOTOES:
            if _dentro((fx, fy), b.poligono):
                return ("botao", b.nome)
        return None

    # ------------------------------------------------------------------ pintura
    def imagem(self, base, destaque: tuple | None = None, escala_px: float = 1.0):
        """QImage ARGB (fundo transparente) do cubo, dos botões e dos eixos; `destaque` = alvo sob o mouse."""
        from PySide6.QtCore import QPointF, QRectF, Qt
        from PySide6.QtGui import (
            QColor,
            QFont,
            QImage,
            QPainter,
            QPen,
            QPolygonF,
            QTransform,
        )

        lado = max(8, round(self.lado * escala_px))
        img = QImage(lado, lado, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        pt = QPainter(img)
        pt.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pt.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        def poli(pts):
            return QPolygonF([QPointF(x * lado, y * lado) for x, y in pts])

        def caneta(cor, largura=1.0):
            p = QPen(QColor(*cor))
            p.setWidthF(largura * max(1.0, lado / 150.0))
            p.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            return p

        # botões (por baixo do cubo)
        for b in BOTOES:
            if b.nome == "menu":
                continue
            ativo = destaque == ("botao", b.nome)
            pt.setPen(caneta(COR_BOTAO_CONTORNO, 0.8))
            pt.setBrush(QColor(*(COR_BRILHO if ativo else COR_BOTAO)))
            if b.nome == "oposta":
                cx, cy = 0.915 * lado, 0.085 * lado
                pt.drawEllipse(QPointF(cx, cy), 0.045 * lado, 0.045 * lado)
            else:
                pt.drawPolygon(poli(b.poligono))
        self._pintar_cubo_menu(pt, lado, destaque == ("botao", "menu"), caneta, poli)

        # eixos (atrás do cubo): X vermelho, Y verde, Z azul, a partir da quina de trás à esquerda embaixo
        o = np.full(3, ORIGEM_EIXOS)
        p0 = self.projetar(o, base)[0]
        for k, nome in enumerate("xyz"):
            fim = o.copy()
            fim[k] += COMPR_EIXOS
            p1 = self.projetar(fim, base)[0]
            pt.setPen(caneta(COR_EIXOS[nome], 1.6))
            pt.drawLine(QPointF(*(p0 * lado)), QPointF(*(p1 * lado)))

        # cubo: partes visíveis de trás para a frente, sombreadas por uma luz fixa na tela
        r, up, d = base
        luz = np.array([-0.35, 0.55, 1.0])
        luz /= np.linalg.norm(luz)
        fonte = QFont("Arial")
        fonte.setBold(True)
        fonte.setPixelSize(100)
        for direcao, p3, p2 in self.visiveis(base):
            n = np.asarray(direcao, float)
            n /= np.linalg.norm(n)
            nc = np.array([n @ r, n @ up, n @ d])
            k = 0.80 + 0.20 * max(0.0, float(nc @ luz))
            cinza = np.array(COR_CUBO) * k
            if destaque == ("cubo", direcao):                # brilho suave: cinza sombreado misturado ao amarelo
                cinza = 0.25 * cinza + 0.75 * np.array(COR_BRILHO) * (0.9 + 0.1 * k)
            cor = QColor(*(min(255, int(c)) for c in cinza))
            pt.setPen(caneta(COR_CONTORNO, 0.9))
            pt.setBrush(cor)
            pt.drawPolygon(poli(p2))
            rotulo = self.rotulos.get(direcao)
            if rotulo:
                self._pintar_rotulo(pt, lado, direcao, rotulo, base, fonte, QTransform, QRectF, QColor, Qt)
        pt.end()
        return img

    def _pintar_rotulo(self, pt, lado, direcao, texto, base, fonte, QTransform, QRectF, QColor, Qt) -> None:
        """Nome da face na própria face (em perspectiva): retângulo 200 × 200 do texto → quadrado ±0,78 da face."""
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QFontMetricsF, QPolygonF
        n = np.asarray(direcao, float)
        if n[2] > 0:                                         # topo: lê-se de frente (X à direita, Y para cima)
            dx, dy = np.array([1.0, 0, 0]), np.array([0, 1.0, 0])
        elif n[2] < 0:                                       # fundo: visto por baixo, X à direita, −Y para cima
            dx, dy = np.array([1.0, 0, 0]), np.array([0, -1.0, 0])
        else:                                                # laterais: Z para cima
            dy = np.array([0, 0, 1.0])
            dx = np.cross(dy, n)
        m = 0.78
        cantos3 = [n + m * (-dx + dy), n + m * (dx + dy), n + m * (dx - dy), n + m * (-dx - dy)]
        cantos2 = self.projetar(cantos3, base) * lado
        destino = QPolygonF([QPointF(x, y) for x, y in cantos2])
        origem = QPolygonF([QPointF(0, 0), QPointF(200, 0), QPointF(200, 200), QPointF(0, 200)])
        tr = QTransform()
        if not QTransform.quadToQuad(origem, destino, tr):
            return
        fm = QFontMetricsF(fonte)
        larg = fm.horizontalAdvance(texto)
        esc = min(176.0 / larg, 60.0 / fm.capHeight())      # cabe na largura; altura da letra ≈ 25 % da face
        pt.save()
        pt.setTransform(tr)
        pt.translate(100.0, 100.0)
        pt.scale(esc, esc)
        pt.setFont(fonte)
        pt.setPen(QColor(*COR_TEXTO))
        pt.drawText(QRectF(-larg, -fm.height(), 2 * larg, 2 * fm.height()), Qt.AlignmentFlag.AlignCenter, texto)
        pt.restore()

    @staticmethod
    def _pintar_cubo_menu(pt, lado, ativo, caneta, poli) -> None:
        """Cubo pequeno sombreado com a seta da lista ao lado, no canto inferior direito (referência)."""
        from PySide6.QtGui import QColor
        cx, cy, a = 0.875, 0.895, 0.055                      # centro e meio lado do cubo pequeno (fração)
        topo = ((cx - a, cy - a * 0.55), (cx, cy - a * 1.1), (cx + a, cy - a * 0.55), (cx, cy))
        esq = ((cx - a, cy - a * 0.55), (cx, cy), (cx, cy + a * 1.1), (cx - a, cy + a * 0.55))
        dir_ = ((cx, cy), (cx + a, cy - a * 0.55), (cx + a, cy + a * 0.55), (cx, cy + a * 1.1))
        pt.setPen(caneta(COR_BOTAO_CONTORNO, 0.8))
        for face, k in ((topo, 1.0), (esq, 0.86), (dir_, 0.74)):
            base = COR_BRILHO if ativo else COR_BOTAO
            pt.setBrush(QColor(*(int(c * k) for c in base)))
            pt.drawPolygon(poli(face))
        seta = ((0.945, 0.885), (0.99, 0.885), (0.9675, 0.915))
        pt.setBrush(QColor(*(COR_BRILHO if ativo else COR_BOTAO)))
        pt.drawPolygon(poli(seta))


# --- movimentos da câmera (VTK), usados por todas as janelas -----------------------------------------------------------
def cima_da_vista(direcao) -> tuple[float, float, float]:
    """«Para cima» da vista: Z, exceto nas vistas de topo e de fundo (Y, como a planta)."""
    return (0.0, 1.0, 0.0) if direcao[0] == 0 and direcao[1] == 0 else (0.0, 0.0, 1.0)


def oposta(direcao) -> tuple[float, float, float]:
    return tuple(-float(c) for c in direcao)


class CuboNavegacao:
    """O cubo numa janela VTK: camada de cima com a imagem RGBA, escolha pelo mouse e os movimentos da câmera.

    `orientar(direcao)`, `projecao(ortogonal)`, `enquadrar()` e `depois()` são ganchos da janela: sem eles, o cubo
    mexe direto na câmera VTK do renderizador principal e redesenha."""

    def __init__(self, janela, ren_principal, interator=None, *, rotulos: dict | None = None, orientar=None,
                 projecao=None, enquadrar=None, depois=None, widget=None) -> None:
        from vtkmodules.vtkRenderingCore import vtkActor2D, vtkImageMapper, vtkRenderer

        from estructo.criterios import valor_efetivo

        norma = "NBR 6118:2023 + Emenda 2026"
        self.transparencia = float(valor_efetivo("vista3d_cubo_transparencia", (), norma).valor)
        self.passo = float(valor_efetivo("vista3d_cubo_passo_giro", (), norma).valor)
        lado = int(valor_efetivo("vista3d_cubo_tamanho", (), norma).valor)
        self.janela, self.ren, self.interator, self.widget = janela, ren_principal, interator, widget
        self.desenho = DesenhoCubo(lado, rotulos)
        self._orientar, self._projecao, self._enquadrar, self._depois = orientar, projecao, enquadrar, depois
        self.destaque: tuple | None = None
        self.travado = False                        # vista do Detalhe BIM travada: o cubo só mostra a orientação
        self.mapper = vtkImageMapper()
        self.mapper.SetColorWindow(255.0)
        self.mapper.SetColorLevel(127.5)
        self.ator = vtkActor2D()
        self.ator.SetMapper(self.mapper)
        self.ator.GetProperty().SetOpacity(1.0 - self.transparencia)
        self.ren_cubo = vtkRenderer()               # camada de cima, a janela inteira; só o ator 2D do cubo
        self.ren_cubo.SetLayer(1)
        self.ren_cubo.InteractiveOff()
        self.ren_cubo.AddViewProp(self.ator)
        janela.SetNumberOfLayers(max(2, janela.GetNumberOfLayers()))
        janela.AddRenderer(self.ren_cubo)
        self._ultima = None
        ren_principal.GetActiveCamera().AddObserver("ModifiedEvent", fraco(self.seguir, com_args=False))
        janela.AddObserver("StartEvent", fraco(self.seguir, com_args=False))
        if interator is not None:
            self._instalar(interator)
        self.seguir()

    # ------------------------------------------------------------------ quadro e imagem
    def escala_px(self) -> float:
        if self.widget is not None:
            try:
                return float(self.widget.devicePixelRatioF())
            except (AttributeError, RuntimeError):
                pass
        return 1.0

    def lado_px(self) -> int:
        return max(8, round(self.desenho.lado * self.escala_px()))

    def quadro(self) -> tuple[int, int, int]:
        """(x0, y0 de baixo, lado) do quadro do cubo em pixels do VTK: canto superior direito, margem de 4 px."""
        w, h = (max(1, v) for v in self.janela.GetSize())
        s = self.lado_px()
        m = round(4 * self.escala_px())
        return w - s - m, h - s - m, s

    def base(self):
        cam = self.ren.GetActiveCamera()
        d = np.subtract(cam.GetPosition(), cam.GetFocalPoint())
        return base_da_camera(d, cam.GetViewUp())

    def seguir(self) -> None:
        """Refaz a imagem quando a câmera, o destaque ou o tamanho mudam, e a põe no canto."""
        from vtkmodules.util.numpy_support import numpy_to_vtk
        from vtkmodules.vtkCommonDataModel import vtkImageData
        x0, y0, s = self.quadro()
        cam = self.ren.GetActiveCamera()
        chave = (tuple(np.round(cam.GetPosition(), 9)), tuple(np.round(cam.GetFocalPoint(), 9)),
                 tuple(np.round(cam.GetViewUp(), 9)), self.destaque, s)
        self.ator.SetPosition(x0, y0)
        if chave == self._ultima:
            return
        self._ultima = chave
        img = self.desenho.imagem(self.base(), self.destaque, s / self.desenho.lado)
        arr = rgba_da_imagem(img)
        vtk_img = vtkImageData()
        vtk_img.SetDimensions(arr.shape[1], arr.shape[0], 1)
        dados = numpy_to_vtk(arr[::-1].reshape(-1, 4).copy(), deep=True)
        vtk_img.GetPointData().SetScalars(dados)
        self._img = vtk_img
        self.mapper.SetInputData(vtk_img)

    # ------------------------------------------------------------------ mouse
    def contem(self, x: int, y: int) -> bool:
        x0, y0, s = self.quadro()
        return x0 <= x <= x0 + s and y0 <= y <= y0 + s

    def alvo_no_pixel(self, x: int, y: int):
        """Alvo sob o pixel do VTK (origem embaixo à esquerda); None fora do cubo e dos botões."""
        x0, y0, s = self.quadro()
        return self.desenho.alvo((x - x0) / s, 1.0 - (y - y0) / s, self.base())

    def _instalar(self, interator) -> None:
        """Observadores de prioridade alta no interator: o clique no cubo não chega ao estilo da janela."""
        self._apertado = None

        self._arrastando = False                    # órbita/pan começada fora do cubo: o cubo não rouba o mouse

        self._obs = {"aperta": interator.AddObserver("LeftButtonPressEvent", fraco(self._aperta), 10.0),
                     "solta": interator.AddObserver("LeftButtonReleaseEvent", fraco(self._solta), 10.0),
                     "move": interator.AddObserver("MouseMoveEvent", fraco(self._move), 10.0),
                     "sai": interator.AddObserver("LeaveEvent", fraco(self._sai), 10.0)}
        for ev in ("MiddleButtonPressEvent", "MiddleButtonReleaseEvent", "RightButtonPressEvent",
                   "RightButtonReleaseEvent"):
            interator.AddObserver(ev, fraco(self._outro_botao), 10.0)

    def _aperta(self, obj, evento):
        x, y = obj.GetEventPosition()
        alvo = self.alvo_no_pixel(x, y)
        if alvo is None:
            self._arrastando = True
            return
        self._apertado = alvo
        obj.GetCommand(self._obs["aperta"]).SetAbortFlag(1)

    def _solta(self, obj, evento):
        self._arrastando = False
        if self._apertado is None:
            return
        alvo, self._apertado = self._apertado, None
        obj.GetCommand(self._obs["solta"]).SetAbortFlag(1)
        x, y = obj.GetEventPosition()
        if self.alvo_no_pixel(x, y) == alvo:
            self.acionar(alvo, posicao=(x, y))

    def _outro_botao(self, _obj, evento):
        self._arrastando = evento.endswith("PressEvent")

    def _move(self, obj, evento):
        if self._arrastando:
            if self.destaque is not None:
                self.destaque = None
                self.seguir()
            return
        x, y = obj.GetEventPosition()
        alvo = self.alvo_no_pixel(x, y) if self._apertado is None else self._apertado
        if alvo != self.destaque and not self.travado:
            self.destaque = alvo
            self.seguir()
            self.janela.Render()
        if alvo is not None:
            obj.GetCommand(self._obs["move"]).SetAbortFlag(1)

    def _sai(self, _obj, _evento):
        if self.destaque is not None:
            self.destaque = None
            self.seguir()
            self.janela.Render()

    # ------------------------------------------------------------------ ações
    def acionar(self, alvo, posicao=None) -> None:
        if self.travado:
            return
        tipo, valor = alvo
        if tipo == "cubo":
            self.orientar(tuple(float(c) for c in valor))
        elif valor in ("cima", "baixo", "esquerda", "direita"):
            self.girar(valor)
        elif valor in ("anti_horario", "horario"):
            self.rolar(valor)
        elif valor == "oposta":
            cam = self.ren.GetActiveCamera()
            d = np.subtract(cam.GetPosition(), cam.GetFocalPoint())
            self._mover_para(-d, cam.GetViewUp())
        elif valor == "menu":
            self.abrir_menu(posicao)

    def orientar(self, direcao) -> None:
        """Face: de frente (ortogonal); aresta ou quina: na diagonal (perspectiva), como no cubo anterior."""
        if self._orientar is not None:
            self._orientar(direcao)
            self.seguir()
            return
        cam = self.ren.GetActiveCamera()
        cam.SetParallelProjection(sum(1 for c in direcao if c) == 1)
        self._mover_para(np.asarray(direcao, float), cima_da_vista(direcao), enquadrar=True)

    def vista_padrao(self, nome: str) -> None:
        for chave, _rot, d in VISTAS_PADRAO:
            if chave == nome:
                self.orientar(d)
                return
        raise KeyError(nome)

    def _mover_para(self, d, cima, enquadrar: bool = False) -> None:
        cam = self.ren.GetActiveCamera()
        f = np.asarray(cam.GetFocalPoint())
        dist = cam.GetDistance()
        d = np.asarray(d, float)
        d = d / (np.linalg.norm(d) or 1.0)
        cam.SetPosition(*(f + d * dist))
        cam.SetViewUp(*cima)
        cam.OrthogonalizeViewUp()
        if enquadrar:
            self._enquadrar_ou_reset()
        self._fim()

    def girar(self, sentido: str) -> None:
        """Setas triangulares: o modelo gira um passo no sentido da seta (a câmera, no contrário)."""
        cam = self.ren.GetActiveCamera()
        if sentido == "esquerda":
            cam.Azimuth(self.passo)
        elif sentido == "direita":
            cam.Azimuth(-self.passo)
        elif sentido == "cima":
            cam.Elevation(-self.passo)
        else:
            cam.Elevation(self.passo)
        cam.OrthogonalizeViewUp()
        self._fim()

    def rolar(self, sentido: str) -> None:
        """Setas curvas: o modelo gira um passo no plano da tela, no sentido da seta."""
        cam = self.ren.GetActiveCamera()
        cam.Roll(self.passo if sentido == "anti_horario" else -self.passo)
        self._fim()

    def definir_projecao(self, ortogonal: bool) -> None:
        if self._projecao is not None:
            self._projecao(ortogonal)
        else:
            self.ren.GetActiveCamera().SetParallelProjection(bool(ortogonal))
            self._enquadrar_ou_reset()
            self._fim()

    def enquadrar(self) -> None:
        self._enquadrar_ou_reset()
        self._fim()

    def _enquadrar_ou_reset(self) -> None:
        if self._enquadrar is not None:
            self._enquadrar()
        else:
            self.ren.ResetCamera()

    def _fim(self) -> None:
        self.ren.ResetCameraClippingRange()
        self.seguir()
        if self._depois is not None:
            self._depois()
        else:
            self.janela.Render()

    def menu(self):
        """Lista suspensa do cubo pequeno: as vistas padrão, a projeção e o Enquadrar."""
        from PySide6.QtWidgets import QMenu
        m = QMenu(self.widget)
        m.setObjectName("cubo_navegacao_menu")
        for chave, rotulo, _d in VISTAS_PADRAO:
            if chave == "isometrica":
                m.addSeparator()
            a = m.addAction(rotulo)
            a.setObjectName(f"cubo_vista_{chave}")
            a.triggered.connect(lambda _=False, c=chave: self.vista_padrao(c))
        m.addSeparator()
        orto = self.ren.GetActiveCamera().GetParallelProjection()
        for rotulo, valor in (("Ortogonal", True), ("Perspectiva", False)):
            a = m.addAction(rotulo)
            a.setCheckable(True)
            a.setChecked(bool(orto) == valor)
            a.triggered.connect(lambda _=False, v=valor: self.definir_projecao(v))
        m.addSeparator()
        m.addAction("Enquadrar").triggered.connect(self.enquadrar)
        return m

    def abrir_menu(self, posicao=None) -> None:
        from PySide6.QtCore import QPoint
        m = self.menu()
        self._menu = m
        if self.widget is None:
            return
        x0, y0, s = self.quadro()
        k = self.escala_px()
        h = self.janela.GetSize()[1]
        canto = QPoint(int((x0 + s) / k), int((h - y0) / k))     # abaixo do canto inferior direito do cubo
        m.popup(self.widget.mapToGlobal(canto))


def rgba_da_imagem(img) -> np.ndarray:
    """QImage → matriz (altura, largura, 4) RGBA sem pré-multiplicação (a mistura é a do ator 2D)."""
    from PySide6.QtGui import QImage
    q = img.convertToFormat(QImage.Format.Format_RGBA8888)
    w, h = q.width(), q.height()
    arr = np.frombuffer(q.constBits(), np.uint8, count=q.sizeInBytes()).reshape(h, q.bytesPerLine())[:, :w * 4]
    return arr.reshape(h, w, 4).copy()
