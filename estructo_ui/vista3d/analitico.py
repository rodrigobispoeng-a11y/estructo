"""K.5: vista analítica no 3D, em janela própria (como o visualizador de grelhas e pórticos do TQS).

O dado vem de `estructo.analitico.vista` (sem Qt): esta tela só pinta. O sólido físico fica desligado (ou
transparente) e por cima entram as barras por tipo, os trechos rígidos, os nós, os vínculos, os eixos locais, as setas
das cargas e as ligações do diafragma. Controles (pedido de 11/11/2026 23h38): camadas, tamanho dos símbolos e do texto,
sólido e transparência, fundo escuro, rotação livre, ocultar e mostrar elementos. Esforços em cores, diagramas,
isocurvas e discretização ficam para depois do solver (G04): sem resultado validado, nenhum número de esforço aparece.
Aviso permanente: "não comparado com o TQS" até o K.7.
K.5c (pedidos de 12/11/2026 00h07 e 00h08): no pórtico a volumetria aparece por padrão em cinza escuro, 85 %
transparente; nomes dos elementos sobre as barras, ligados por tipo (pilares, vigas, lajes) e no tamanho do texto.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton,
    QScrollArea, QSlider, QSplitter, QVBoxLayout, QWidget)

from estructo.analitico import vista as va
from estructo.analitico.visualizador_esforcos import direcao
from estructo_ui.tema import CORES
from estructo_ui.vista3d.widget import Vista3D
from estructo_ui.tema.qt import pintar

# camadas: chave → (rótulo, cor RGB 0–1). Cores na linha do visualizador do TQS: laje azul, viga amarela, apoio laranja
CAMADAS: dict[str, tuple[str, tuple[float, float, float]]] = {
    "laje": ("Barras de laje", (0.25, 0.45, 0.95)),
    "viga": ("Barras de viga", (0.95, 0.85, 0.35)),
    "pilar": ("Barras de pilar", (0.95, 0.45, 0.25)),
    "rigido": ("Trechos rígidos", (0.62, 0.64, 0.67)),
    "elo": ("Elos rígidos", (0.80, 0.35, 0.80)),
    "nos": ("Nós", (0.85, 0.85, 0.85)),
    "apoios": ("Vínculos", (0.93, 0.62, 0.30)),
    "eixos": ("Eixos locais", (1.0, 1.0, 1.0)),
    "cargas": ("Cargas", (0.90, 0.25, 0.25)),
    "diafragma": ("Diafragma", (0.55, 0.75, 0.55)),
    "muros": ("Cascas do muro", (0.40, 0.78, 0.74)),
}
# SE.7c: do pórtico com a fundação, que só o visualizador de esforços mostra (ficam fora da lista de camadas)
CORES_FUNDACAO = {"estaca": (0.80, 0.62, 0.42), "bloco": (0.62, 0.64, 0.67)}
LIGADAS_PADRAO = frozenset({"laje", "viga", "pilar", "rigido", "elo", "apoios", "cargas", "diafragma", "muros"})
# cubo dos apoios elásticos no visualizador de esforços, como no TQS V26 (cor medida nos pilares da grelha, captura
# 01: ~(205, 158, 100); pedido do Eng. Rodrigo, 28/11/2026 10h17: «cubos com transparência como no TQS»)
COR_CUBO_MOLA_TQS = (235 / 255, 208 / 255, 165 / 255)   # bege claro (pedido de 28/11 10h33)
OPACIDADE_CUBO_MOLA_TQS = 0.45
COR_MOLA_SOLO = (0.92, 0.30, 0.26)      # SE.7d: a mola do solo em ziguezague vermelho, como no programa de referência
COR_APOIO_MURO = (0.40, 0.78, 0.74)     # S.7a: apoio no topo do muro não integrado, na cor das cascas do muro
OPACIDADE_MURO = 0.35
SOLIDOS = (("Sólido desligado", "desligado"), ("Sólido transparente", "transparente"), ("Sólido normal", "normal"))
# K.5c (pedido de 12/11/2026 00h07): no pórtico, a volumetria aparece por padrão, cinza escuro e 85 % transparente
COR_VOLUMETRIA = (0.25, 0.25, 0.27)
TRANSPARENCIA_PADRAO = 85
SOLIDO_PADRAO = {"portico": "transparente", "grelha": "desligado"}
# K.5c (pedido de 12/11/2026 00h08): nomes dos elementos nas barras, por tipo
NOMES = (("pilar", "Pilares"), ("viga", "Vigas"), ("laje", "Lajes"))
NOMES_PADRAO = frozenset({"pilar", "viga"})


@dataclass
class OpcoesVista:
    camadas: set = field(default_factory=lambda: set(LIGADAS_PADRAO))
    escala: float = 1.0              # tamanho dos símbolos (nós, vínculos, setas, eixos)
    texto: int = 12                  # tamanho do texto (pt)
    caso: str | None = None
    ocultos: set = field(default_factory=set)       # elementos físicos ocultos na vista analítica
    nomes: set = field(default_factory=lambda: set(NOMES_PADRAO))   # tipos com o nome do elemento nas barras
    tipos_apoio: set | None = None   # só estes tipos de vínculo (engaste, articulado, mola, apoio_z, ...); None = todos
    direcoes: set | None = None      # só barras nestas direções (X, Y, Z, outras); None = todas
    molas_em_cubo: bool = False      # visualizador de esforços: mola como cubo bege translúcido (TQS)


def mola_do_solo(p, lado: float) -> list[tuple]:
    """SE.7d: os segmentos do símbolo da mola do solo num nó de estaca: um ziguezague horizontal e um vertical, que saem do nó, com um traço na
    ponta fixa, e um círculo no nó (no plano xz)."""
    x, y, z = p
    fio = [(0.0, 0.0), (0.2, 0.0), (0.275, 0.14), (0.425, -0.14), (0.575, 0.14), (0.725, -0.14), (0.8, 0.0), (1.0, 0.0)]     # (ao longo, atravessado)
    c = 2.2 * lado
    saida = []
    for ponto in (lambda s, t: (x + s * c, y, z + t * c), lambda s, t: (x + t * c, y, z - s * c)):
        saida += [(ponto(*a), ponto(*b)) for a, b in zip(fio, fio[1:])]
        saida.append((ponto(1.0, -0.14), ponto(1.0, 0.14)))
    volta = [(x + 0.22 * lado * math.cos(k * math.pi / 5), y, z + 0.22 * lado * math.sin(k * math.pi / 5)) for k in range(11)]
    return saida + list(zip(volta, volta[1:]))


def molas_da_sapata(pontos) -> list[tuple]:
    """SE.3f: um ziguezague vertical embaixo de cada nó da malha, do tamanho da célula dela, com um traço na ponta fixa."""
    pontos = [tuple(map(float, p)) for p in pontos]
    x0, y0 = pontos[0][:2]
    celula = min((math.hypot(x - x0, y - y0) for x, y, _z in pontos[1:]), default=0.2)
    c, fio = 2.0 * celula, [(0.0, 0.0), (0.2, 0.0), (0.275, 0.14), (0.425, -0.14), (0.575, 0.14), (0.725, -0.14), (0.8, 0.0), (1.0, 0.0)]
    return [((x + t0 * c, y, z - s0 * c), (x + t1 * c, y, z - s1 * c)) for x, y, z in pontos
            for (s0, t0), (s1, t1) in (*zip(fio, fio[1:]), ((1.0, -0.14), (1.0, 0.14)))]


def _cubos_tqs(ator):
    ator.GetProperty().SetOpacity(OPACIDADE_CUBO_MOLA_TQS)
    return ator


def tamanho_base(cena: va.CenaAnalitica) -> float:
    """Lado de referência dos símbolos: 1,2 % da diagonal da caixa do modelo (mínimo 5 cm)."""
    pts = [t.a for t in cena.tracos] + [t.b for t in cena.tracos] + [m.p for m in cena.marcas]
    if not pts:
        return 0.1
    d = math.dist(tuple(min(p[k] for p in pts) for k in range(3)), tuple(max(p[k] for p in pts) for k in range(3)))
    return max(0.05, 0.012 * d)


def atores(cena: va.CenaAnalitica, opcoes: OpcoesVista, nomes: dict[str, str] | None = None,
           cores_nomes: dict[str, tuple] | None = None) -> dict[str, list]:
    """Atores VTK por camada (só as ligadas). Linhas sem iluminação; vínculos como cubos (apoio) ou esferas (mola);
    setas como linha e cone. Sem Qt: serve à captura e aos testes."""
    from vtkmodules.vtkCommonCore import vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
    from vtkmodules.vtkFiltersCore import vtkAppendPolyData
    from vtkmodules.vtkFiltersSources import vtkConeSource, vtkCubeSource, vtkSphereSource
    from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper

    lado = tamanho_base(cena) * opcoes.escala
    ocultos = opcoes.ocultos
    saida: dict[str, list] = {}

    def ator_de(poly, cor, largura=1.5, pontos=0.0, iluminado=False):
        mapper = vtkPolyDataMapper()
        mapper.SetInputData(poly)
        a = vtkActor()
        a.SetMapper(mapper)
        pr = a.GetProperty()
        pr.SetColor(*cor)
        pr.SetLineWidth(largura)
        if pontos:
            pr.SetPointSize(pontos)
            pr.RenderPointsAsSpheresOn()
        if not iluminado:
            pr.LightingOff()
        return a

    def linhas(segmentos, cor, largura=1.5):
        pts, cel = vtkPoints(), vtkCellArray()
        for a, b in segmentos:
            cel.InsertNextCell(2)
            cel.InsertCellPoint(pts.InsertNextPoint(*a))
            cel.InsertCellPoint(pts.InsertNextPoint(*b))
        poly = vtkPolyData()
        poly.SetPoints(pts)
        poly.SetLines(cel)
        return ator_de(poly, cor, largura)

    def solidos(fontes, cor):
        juntar = vtkAppendPolyData()
        for f in fontes:
            f.Update()
            juntar.AddInputData(f.GetOutput())
        juntar.Update()
        return ator_de(juntar.GetOutput(), cor, iluminado=True)

    if "muros" in opcoes.camadas:
        # S.7a: cascas do muro integrado, faces translúcidas e arestas (a malha) na mesma cor
        pts, cel, arestas = vtkPoints(), vtkCellArray(), []
        for pn in cena.paineis:
            if pn.elemento_id in ocultos:
                continue
            cel.InsertNextCell(len(pn.vertices))
            for v in pn.vertices:
                cel.InsertCellPoint(pts.InsertNextPoint(*v))
            arestas.extend(zip(pn.vertices, pn.vertices[1:] + pn.vertices[:1]))
        if arestas:
            poly = vtkPolyData()
            poly.SetPoints(pts)
            poly.SetPolys(cel)
            faces = ator_de(poly, CAMADAS["muros"][1], iluminado=True)
            faces.GetProperty().SetOpacity(OPACIDADE_MURO)
            saida["muros"] = [faces, linhas(arestas, CAMADAS["muros"][1], 1.0)]
    for tipo in ("laje", "viga", "pilar", "rigido", "elo", *CORES_FUNDACAO):
        if tipo in opcoes.camadas:
            seg = [(t.a, t.b) for t in cena.tracos if t.tipo == tipo and t.elemento_id not in ocultos
                   and (opcoes.direcoes is None or direcao(t.a, t.b) in opcoes.direcoes)]
            if seg:
                cor = CORES_FUNDACAO[tipo] if tipo in CORES_FUNDACAO else CAMADAS[tipo][1]
                saida[tipo] = [linhas(seg, cor, 2.5 if tipo in ("viga", "pilar", "estaca", "bloco") else 1.5)]
    if "nos" in opcoes.camadas and cena.marcas:
        pts, cel = vtkPoints(), vtkCellArray()
        for m in cena.marcas:
            if m.elementos and m.elementos <= ocultos:       # nó que ficou sem nenhuma peça à mostra
                continue
            cel.InsertNextCell(1)
            cel.InsertCellPoint(pts.InsertNextPoint(*m.p))
        poly = vtkPolyData()
        poly.SetPoints(pts)
        poly.SetVerts(cel)
        saida["nos"] = [ator_de(poly, CAMADAS["nos"][1], pontos=max(2.0, 4.0 * opcoes.escala))]
    if "apoios" in opcoes.camadas:
        cubos, esferas, muro, do_solo, das_sapatas = [], [], [], [], {}
        for ap in cena.apoios:
            if ap.elemento_id in ocultos:
                continue
            if opcoes.tipos_apoio is not None and ap.tipo not in opcoes.tipos_apoio:
                continue
            if ap.tipo == "apoio_muro":                 # S.7a: placa sob a peça apoiada no muro não integrado
                f = vtkCubeSource()
                f.SetXLength(lado)
                f.SetYLength(lado)
                f.SetZLength(lado * 0.25)
                f.SetCenter(ap.p[0], ap.p[1], ap.p[2] - lado * 0.125)
                muro.append(f)
            elif ap.tipo == "mola" and opcoes.molas_em_cubo and ":estaca:" in ap.elemento_id:      # SE.7d
                do_solo += mola_do_solo(ap.p, lado)
            elif ap.tipo == "mola" and opcoes.molas_em_cubo and ap.na_sapata:
                das_sapatas.setdefault(ap.elemento_id, []).append(ap.p)
            elif ap.tipo == "mola" and opcoes.molas_em_cubo:
                f = vtkCubeSource()
                for setar in (f.SetXLength, f.SetYLength, f.SetZLength):
                    setar(lado * 1.3)
                f.SetCenter(*ap.p)
                esferas.append(f)
            elif ap.tipo == "mola":
                f = vtkSphereSource()
                f.SetRadius(lado * 0.6)
                f.SetThetaResolution(10)
                f.SetPhiResolution(8)
                f.SetCenter(*ap.p)
                esferas.append(f)
            else:
                f = vtkCubeSource()
                f.SetXLength(lado)
                f.SetYLength(lado)
                f.SetZLength(lado if ap.tipo != "articulado" else lado * 0.5)
                f.SetCenter(*ap.p)
                cubos.append(f)
        saida["apoios"] = ([solidos(cubos, CAMADAS["apoios"][1])] if cubos else []) + \
            ([_cubos_tqs(solidos(esferas, COR_CUBO_MOLA_TQS)) if opcoes.molas_em_cubo
              else solidos(esferas, (0.95, 0.75, 0.35))] if esferas else []) + \
            ([solidos(muro, COR_APOIO_MURO)] if muro else [])
        for pontos in das_sapatas.values():
            do_solo += molas_da_sapata(pontos)
        if do_solo:                             # camada à parte: as setas das reações entram no lugar dela
            saida["molas_solo"] = [linhas(do_solo, COR_MOLA_SOLO, 1.8)]
    elemento_da_barra = {t.barra_id: t.elemento_id for t in cena.tracos}
    elemento_da_barra.update({p.casca_id: p.elemento_id for p in cena.paineis})
    triedros = [t for t in cena.triedros if elemento_da_barra.get(t.barra_id) not in ocultos]
    setas_vis = [s for s in cena.setas if elemento_da_barra.get(s.barra_id) not in ocultos]
    if "eixos" in opcoes.camadas and triedros:
        k = opcoes.escala
        for nome, cor in (("x", (0.95, 0.30, 0.30)), ("y", (0.35, 0.85, 0.35)), ("z", (0.35, 0.55, 1.0))):
            seg = [(t.origem, tuple(o + k * v for o, v in zip(t.origem, getattr(t, nome)))) for t in triedros]
            saida.setdefault("eixos", []).append(linhas(seg, cor, 1.5))
    if "cargas" in opcoes.camadas and setas_vis:
        k = opcoes.escala
        seg, cones = [], []
        for s in setas_vis:
            cauda = tuple(p + k * (c - p) for p, c in zip(s.ponta, s.cauda))
            seg.append((cauda, s.ponta))
            d = tuple(p - c for p, c in zip(s.ponta, cauda))
            n = math.sqrt(sum(x * x for x in d)) or 1.0
            f = vtkConeSource()
            f.SetHeight(lado * 1.2)
            f.SetRadius(lado * 0.35)
            f.SetResolution(8)
            f.SetDirection(*d)
            f.SetCenter(*(p - 0.6 * lado * x / n for p, x in zip(s.ponta, d)))
            cones.append(f)
        saida["cargas"] = [linhas(seg, CAMADAS["cargas"][1], 1.2), solidos(cones, CAMADAS["cargas"][1])]
    if "diafragma" in opcoes.camadas and cena.diafragma:
        a = linhas(cena.diafragma, CAMADAS["diafragma"][1], 1.0)
        a.GetProperty().SetLineStipplePattern(0xF0F0) if hasattr(a.GetProperty(), "SetLineStipplePattern") else None
        a.GetProperty().SetOpacity(0.6)
        saida["diafragma"] = [a]
    if nomes and opcoes.nomes:
        saida.update(atores_de_nomes(va.rotulos(cena, nomes, tuple(t for t in (*dict(NOMES), "estaca") if t in opcoes.nomes),
                                                frozenset(ocultos)), opcoes.texto, cores_nomes))
    for lista in saida.values():
        for a in lista:
            a.PickableOff()
    return saida


def atores_de_nomes(rotulos, tamanho: int, cores: dict[str, tuple] | None = None) -> dict[str, list]:
    """Um ator por tipo: os nomes no ponto 3D, sempre de frente e do mesmo tamanho na tela; a colocação do VTK tira
    os que se sobrepõem (aproximando a câmera eles voltam)."""
    from vtkmodules.vtkCommonCore import vtkPoints, vtkStringArray
    from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
    from vtkmodules.vtkRenderingCore import vtkActor2D
    from vtkmodules.vtkRenderingLabel import vtkLabelPlacementMapper, vtkPointSetToLabelHierarchy

    saida = {}
    for tipo in (*dict(NOMES), "estaca"):
        do_tipo = [r for r in rotulos if r.tipo == tipo]
        if not do_tipo:
            continue
        pts, cel, txt = vtkPoints(), vtkCellArray(), vtkStringArray()
        txt.SetName("nome")
        for r in do_tipo:
            cel.InsertNextCell(1)
            cel.InsertCellPoint(pts.InsertNextPoint(*r.p))
            txt.InsertNextValue(r.texto)
        poly = vtkPolyData()
        poly.SetPoints(pts)
        poly.SetVerts(cel)
        poly.GetPointData().AddArray(txt)
        hier = vtkPointSetToLabelHierarchy()
        hier.SetInputData(poly)
        hier.SetLabelArrayName("nome")
        tp = hier.GetTextProperty()
        tp.SetFontSize(int(tamanho))
        tp.SetColor(*(cores or {}).get(tipo) or (CORES_FUNDACAO.get(tipo) or CAMADAS[tipo][1]))
        tp.BoldOn()
        tp.ShadowOn()
        tp.SetJustificationToCentered()
        tp.SetVerticalJustificationToBottom()
        mapper = vtkLabelPlacementMapper()
        mapper.SetInputConnection(hier.GetOutputPort())
        a = vtkActor2D()
        a.SetMapper(mapper)
        a.n_rotulos = len(do_tipo)          # para os testes e a contagem
        saida[f"nomes_{tipo}"] = [a]
    return saida


class VistaAnalitica3D(Vista3D):
    """A Vista3D com a cena analítica por cima. O clique escolhe a barra mais próxima (o elemento físico dela)."""
    barraClicada = Signal(str, str)      # elemento físico, barra
    modeloMudou = Signal()               # diferença do domínio ou remontagem: o snapshot mostrado ficou velho

    def __init__(self, parent=None, fundo_escuro: bool = True) -> None:
        super().__init__(parent, fundo_escuro)
        self.cena_analitica: va.CenaAnalitica | None = None
        self.opcoes = OpcoesVista()
        self._atores_analiticos: dict[str, list] = {}
        self._rotulo = None
        self.nomes_elementos: dict[str, str] = {}     # elemento físico → nome (K.5c)
        self.cores_nomes: dict[str, tuple] | None = None   # cor do nome por tipo (None: a da camada)
        self.renderer.cor_transparente = COR_VOLUMETRIA
        self.cena.mostrar_soltas = False                    # AS.2g: não entram na análise

    def aplicar(self, diferenca) -> set[str]:
        afetados = super().aplicar(diferenca)
        self.modeloMudou.emit()
        return afetados

    def carregar(self, *args, **kw) -> None:
        super().carregar(*args, **kw)
        if getattr(self, "cena_analitica", None) is not None:
            self.modeloMudou.emit()

    def mostrar(self, cena: va.CenaAnalitica | None) -> None:
        self.cena_analitica = cena
        self.redesenhar_analitico()

    def redesenhar_analitico(self) -> None:
        ren = self.renderer.ren
        for lista in self._atores_analiticos.values():
            for a in lista:
                ren.RemoveActor(a)
        self._atores_analiticos = {}
        if self._rotulo is not None:
            ren.RemoveActor(self._rotulo)
            self._rotulo = None
        if self.cena_analitica is not None:
            self._atores_analiticos = atores(self.cena_analitica, self.opcoes, self.nomes_elementos, self.cores_nomes)
            for lista in self._atores_analiticos.values():
                for a in lista:
                    ren.AddActor(a)
            from vtkmodules.vtkRenderingCore import vtkTextActor
            r = vtkTextActor()
            cascas = ", kN/m² nas cascas" if self.cena_analitica.paineis else ""
            r.SetInput("Unidades: m, kN/m" + cascas + (f"  •  caso {self.opcoes.caso}" if self.opcoes.caso else "")
                       + "\n" + self.cena_analitica.aviso)
            r.SetDisplayPosition(12, 12)
            tp = r.GetTextProperty()
            tp.SetFontSize(int(self.opcoes.texto))
            tp.SetColor(0.95, 0.75, 0.25)
            r.PickableOff()
            ren.AddActor(r)
            self._rotulo = r
        self.desenhar()

    def barra_no_pixel(self, x: int, y: int, raio: float = 8.0):
        """Traço visível mais perto do pixel (em pixels da tela, até `raio`): (elemento, barra) ou None. VE.6 (16/12/2026):
        os traços projetados todos de uma vez (numpy) pela mesma matriz da câmera que o `WorldToDisplay` usa; antes,
        um `pixel_do_ponto` por ponta (milhares por clique na grelha de um pavimento). O mais perto ganha, o primeiro
        no empate, como antes (`barra_no_pixel_um_a_um`, o oráculo do teste)."""
        if self.cena_analitica is None:
            return None
        import numpy as np
        tipos = {t for t in ("laje", "viga", "pilar", "estaca") if t in self.opcoes.camadas}
        tracos = [t for t in self.cena_analitica.tracos if t.tipo in tipos and t.elemento_id not in self.opcoes.ocultos]
        if not tracos:
            return None
        pts = np.array([(*t.a, *t.b) for t in tracos], dtype=np.float64).reshape(-1, 3)
        px = self.pixels_dos_pontos(pts)
        a, b = px[0::2], px[1::2]
        d_ = b - a
        L2 = (d_ * d_).sum(axis=1)
        u = np.where(L2 == 0, 0.0, ((x - a[:, 0]) * d_[:, 0] + (y - a[:, 1]) * d_[:, 1]) / np.where(L2 == 0, 1.0, L2))
        u = np.clip(u, 0.0, 1.0)
        dist = np.hypot(a[:, 0] + u * d_[:, 0] - x, a[:, 1] + u * d_[:, 1] - y)
        i = int(np.argmin(dist))
        if not dist[i] <= raio:
            return None
        return tracos[i].elemento_id, tracos[i].barra_id

    def pixels_dos_pontos(self, pontos):
        """Pixels (x, y) da tela de muitos pontos do mundo (n × 3): a projeção composta da câmera e a janela de vista,
        como `vtkRenderer.WorldToDisplay`."""
        import numpy as np
        ren = self.renderer.ren
        largura, altura = ren.GetSize()
        x0, y0 = ren.GetOrigin()
        aspecto = largura / altura if altura else 1.0
        m = ren.GetActiveCamera().GetCompositeProjectionTransformMatrix(aspecto, -1.0, 1.0)
        M = np.array([[m.GetElement(i, j) for j in range(4)] for i in range(4)], dtype=np.float64)
        h = np.column_stack([np.asarray(pontos, dtype=np.float64), np.ones(len(pontos))]) @ M.T
        w = np.where(h[:, 3] != 0.0, h[:, 3], 1.0)
        vx, vy = h[:, 0] / w, h[:, 1] / w
        return np.column_stack([(vx + 1.0) * largura / 2.0 + x0, (vy + 1.0) * altura / 2.0 + y0])

    def barra_no_pixel_um_a_um(self, x: int, y: int, raio: float = 8.0):
        """O caminho de antes do VE.6 (um `pixel_do_ponto` por ponta): oráculo do teste."""
        if self.cena_analitica is None:
            return None
        tipos = {t for t in ("laje", "viga", "pilar", "estaca") if t in self.opcoes.camadas}
        melhor = None
        for t in self.cena_analitica.tracos:
            if t.tipo not in tipos or t.elemento_id in self.opcoes.ocultos:
                continue
            a, b = self.pixel_do_ponto(t.a), self.pixel_do_ponto(t.b)
            dx, dy = b[0] - a[0], b[1] - a[1]
            L2 = dx * dx + dy * dy
            u = 0.0 if L2 == 0 else max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / L2))
            d = math.hypot(a[0] + u * dx - x, a[1] + u * dy - y)
            if d <= raio and (melhor is None or d < melhor[0]):
                melhor = (d, t.elemento_id, t.barra_id)
        return None if melhor is None else melhor[1:]

    def clicar(self, x: int, y: int, aditivo: bool = False) -> str:
        achado = self.barra_no_pixel(x, y)
        if achado is not None:
            self.barraClicada.emit(*achado)
            return achado[0]
        self.barraClicada.emit("", "")
        return ""


PRIMEIRO_CASO = ""        # a janela abre no primeiro caso de carga


class JanelaModeloAnalitico(QWidget):
    """Janela do modelo analítico: lista de modelos (pórtico e grelhas), objetos, camadas, controles e diagnósticos."""
    fechada = Signal(object)

    def __init__(self, projeto, edificio, pavimento_id: str | None = None, fundo_escuro: bool = True,
                 parent=None) -> None:
        super().__init__(parent, Qt.WindowType.Window)
        self.setObjectName("janelaModeloAnalitico")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.projeto, self.edificio = projeto, edificio
        self.setWindowTitle(f"Estructo • Modelo analítico • {edificio.nome}")
        self._cache: dict[str, object] = {}
        self.snapshot = None
        self.selecionado = ""

        divisao = QSplitter(Qt.Orientation.Horizontal, self)
        lado = QWidget()
        col = QVBoxLayout(lado)
        aviso = QLabel("Modelo analítico ainda não validado contra o TQS: use para conferência.")
        aviso.setWordWrap(True)
        aviso.setObjectName("avisoAnalitico")
        pintar(aviso, lambda: f"background: {CORES.ambar}; color: #1A1A1A; padding: 6px; border-radius: 3px;")
        col.addWidget(aviso)

        self.modelo = QComboBox()
        self.modelo.setObjectName("modeloAnalitico")
        for rotulo, chave in va.modelos_do_edificio(edificio):
            self.modelo.addItem(rotulo, chave)
        col.addWidget(QLabel("Modelo"))
        col.addWidget(self.modelo)
        self.atualizar = QPushButton("Atualizar modelo analítico")
        self.atualizar.setObjectName("atualizarAnalitico")
        self.atualizar.setToolTip("Gera de novo o pórtico e as grelhas a partir do modelo físico atual")
        self.atualizar.clicked.connect(self.atualizar_modelo)
        col.addWidget(self.atualizar)
        self.velho = QLabel("O modelo físico mudou depois desta geração: clique em Atualizar.")
        self.velho.setWordWrap(True)
        pintar(self.velho, lambda: f"color: {CORES.ambar};")
        self.velho.setVisible(False)
        col.addWidget(self.velho)

        self.objetos = QLabel()
        self.objetos.setObjectName("objetosAnalitico")
        caixa_obj = QGroupBox("Objetos")
        QVBoxLayout(caixa_obj).addWidget(self.objetos)
        col.addWidget(caixa_obj)

        caixa_cam = QGroupBox("Mostrar")
        cam = QVBoxLayout(caixa_cam)
        self.camadas: dict[str, QCheckBox] = {}
        for chave, (rotulo, _cor) in CAMADAS.items():
            c = QCheckBox(rotulo)
            c.setChecked(chave in LIGADAS_PADRAO)
            c.toggled.connect(self._camadas_mudaram)
            cam.addWidget(c)
            self.camadas[chave] = c
        col.addWidget(caixa_cam)

        caixa_nomes = QGroupBox("Nomes nas barras")
        nl = QHBoxLayout(caixa_nomes)
        self.nomes: dict[str, QCheckBox] = {}
        for chave, rotulo in NOMES:
            c = QCheckBox(rotulo)
            c.setChecked(chave in NOMES_PADRAO)
            c.toggled.connect(self._nomes_mudaram)
            nl.addWidget(c)
            self.nomes[chave] = c
        col.addWidget(caixa_nomes)

        caixa_ctl = QGroupBox("Visualização")
        form = QFormLayout(caixa_ctl)
        self.caso = QComboBox()
        self.caso.setObjectName("casoAnalitico")
        self.caso.currentIndexChanged.connect(self._caso_mudou)
        form.addRow("Cargas do caso", self.caso)
        self.escala = self._deslizante(25, 300, 100, self._escala_mudou)
        form.addRow("Tamanho dos símbolos", self.escala)
        self.texto = self._deslizante(8, 24, 12, self._texto_mudou)
        form.addRow("Tamanho do texto", self.texto)
        self.solido = QComboBox()
        for rotulo, chave in SOLIDOS:
            self.solido.addItem(rotulo, chave)
        self.solido.currentIndexChanged.connect(self._solido_mudou)
        form.addRow("Sólido", self.solido)
        self.transparencia = self._deslizante(5, 95, TRANSPARENCIA_PADRAO, self._solido_mudou)
        form.addRow("Transparência", self.transparencia)
        self.fundo_escuro = QCheckBox("Fundo escuro")
        self.fundo_escuro.setChecked(fundo_escuro)
        self.fundo_escuro.toggled.connect(lambda v: self.vista.definir_fundo_escuro(v))
        form.addRow(self.fundo_escuro)
        self.rotacao_livre = QCheckBox("Rotação livre")
        self.rotacao_livre.toggled.connect(self._rotacao_mudou)
        form.addRow(self.rotacao_livre)
        col.addWidget(caixa_ctl)

        caixa_el = QGroupBox("Elementos")
        el = QVBoxLayout(caixa_el)
        self.rotulo_selecao = QLabel("Clique numa barra para escolher o elemento")
        self.rotulo_selecao.setWordWrap(True)
        el.addWidget(self.rotulo_selecao)
        botoes = QHBoxLayout()
        self.botao_ocultar = QPushButton("Ocultar elemento")
        self.botao_ocultar.clicked.connect(self.ocultar_selecionado)
        self.botao_mostrar = QPushButton("Mostrar todos")
        self.botao_mostrar.clicked.connect(self.mostrar_todos)
        botoes.addWidget(self.botao_ocultar)
        botoes.addWidget(self.botao_mostrar)
        el.addLayout(botoes)
        col.addWidget(caixa_el)

        caixa_diag = QGroupBox("Diagnósticos do gerador e da checagem")
        dl = QVBoxLayout(caixa_diag)
        self.diagnosticos = QListWidget()
        self.diagnosticos.setObjectName("diagnosticosAnalitico")
        dl.addWidget(self.diagnosticos)
        col.addWidget(caixa_diag, 1)

        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setWidget(lado)
        rolagem.setMinimumWidth(300)
        divisao.addWidget(rolagem)
        self.vista = VistaAnalitica3D(divisao, fundo_escuro)
        self.vista.barraClicada.connect(self._barra_clicada)
        self.vista.modeloMudou.connect(lambda: self.velho.setVisible(True))
        divisao.addWidget(self.vista)
        divisao.setStretchFactor(1, 1)
        divisao.setSizes([320, 1080])
        QVBoxLayout(self).addWidget(divisao)
        self.layout().setContentsMargins(0, 0, 0, 0)

        self.vista.carregar(edificio, pavimento_id, modo="edificio")
        self.vista.nomes_elementos = self._nomes()
        self.vista.cena.definir_solido("desligado")
        if pavimento_id:
            i = self.modelo.findData(pavimento_id)
            if i >= 0:
                self.modelo.setCurrentIndex(i)
        self.modelo.currentIndexChanged.connect(lambda _i: self.carregar_modelo())
        self.carregar_modelo()
        self.resize(1400, 860)

    @staticmethod
    def _deslizante(minimo, maximo, valor, ao_mudar) -> QSlider:
        s = QSlider(Qt.Orientation.Horizontal)
        s.setRange(minimo, maximo)
        s.setValue(valor)
        s.valueChanged.connect(lambda _v: ao_mudar())
        return s

    # --- modelo ----------------------------------------------------------------------------------------------------
    def carregar_modelo(self) -> None:
        chave = self.modelo.currentData() or ""
        if chave not in self._cache:
            self._cache[chave] = va.gerar_modelo(self.projeto, self.edificio, chave)
        self.snapshot = self._cache[chave]
        casos = list(va.montar([self.snapshot], eixos=False).casos)     # S.7a: também os das cascas
        escolhido = self.caso.currentData() if self.caso.count() > 1 else PRIMEIRO_CASO
        self.caso.blockSignals(True)
        self.caso.clear()
        self.caso.addItem("Nenhum", None)
        for c in casos:
            self.caso.addItem(c, c)
        # o caso escolhido (ou «Nenhum») continua, se o modelo novo também tem; senão, o primeiro
        self.caso.setCurrentIndex(0 if escolhido is None or not casos else
                                  casos.index(escolhido) + 1 if escolhido in casos else 1)
        self.caso.blockSignals(False)
        self.vista.opcoes.caso = self.caso.currentData()
        self.vista.opcoes.ocultos = set()
        self._barra_clicada("", "")                 # o escolhido era do modelo de antes
        self.diagnosticos.clear()
        nomes = self._nomes()
        for d in self.snapshot.diagnosticos:
            item = QListWidgetItem(f"[{d.gravidade}] {d.codigo} {nomes.get(d.elemento_id, '')}: {d.mensagem}")
            item.setToolTip(d.mensagem)
            self.diagnosticos.addItem(item)
        self.vista.nomes_elementos = self._nomes()
        pav = va.chave_da_grelha(chave)[0] if chave else None
        self.vista.cena.definir_modo("isolado" if pav else "edificio", pav)
        # K.5c: sólido padrão de cada modelo (pórtico com a volumetria transparente, grelha sem); a transparência fica
        self.solido.blockSignals(True)
        self.solido.setCurrentIndex(self.solido.findData(SOLIDO_PADRAO["grelha" if pav else "portico"]))
        self.solido.blockSignals(False)
        self.vista.cena.definir_solido(self.solido.currentData(), 1.0 - self.transparencia.value() / 100.0)
        self._remontar(enquadrar=True)

    def atualizar_modelo(self) -> None:
        self._cache = {}
        self.velho.setVisible(False)
        self.carregar_modelo()

    def _remontar(self, enquadrar: bool = False) -> None:
        cena = va.montar([self.snapshot], caso=self.vista.opcoes.caso, eixos=True)
        self.cena = cena
        n = cena.contagem
        self.objetos.setText(f"Nós: {n['nós']}\nBarras: {n['barras']}\nVínculos: {n['vínculos']}\n"
                             f"Cargas no caso: {n['cargas']}\nCasos: {', '.join(cena.casos) or '—'}"
                             + (f"\nCascas do muro: {n['cascas']}" if "cascas" in n else ""))
        self.vista.mostrar(cena)
        if enquadrar:
            self.vista.enquadrar()

    def _nomes(self) -> dict[str, str]:
        nomes = {p.id: p.nome for p in (*self.edificio.pilares, *self.edificio.barras_metalicas)}
        for pav in self.edificio.pavimentos:
            nomes.update({v.id: v.nome for v in pav.vigas})
            nomes.update({x.id: x.nome for x in pav.lajes})
            nomes[pav.id] = pav.nome
        return nomes

    # --- controles -------------------------------------------------------------------------------------------------
    def _camadas_mudaram(self) -> None:
        self.vista.opcoes.camadas = {k for k, c in self.camadas.items() if c.isChecked()}
        self.vista.redesenhar_analitico()

    def _nomes_mudaram(self) -> None:
        self.vista.opcoes.nomes = {k for k, c in self.nomes.items() if c.isChecked()}
        self.vista.redesenhar_analitico()

    def _caso_mudou(self) -> None:
        self.vista.opcoes.caso = self.caso.currentData()
        self._remontar()

    def _escala_mudou(self) -> None:
        self.vista.opcoes.escala = self.escala.value() / 100.0
        self.vista.redesenhar_analitico()

    def _texto_mudou(self) -> None:
        self.vista.opcoes.texto = self.texto.value()
        self.vista.redesenhar_analitico()

    def _solido_mudou(self) -> None:
        self.vista.cena.definir_solido(self.solido.currentData(), 1.0 - self.transparencia.value() / 100.0)
        self.vista.desenhar()

    def _rotacao_mudou(self, livre: bool) -> None:
        self.vista.rotacao_livre = bool(livre)

    def _barra_clicada(self, elemento: str, _barra: str) -> None:
        self.selecionado = elemento
        nome = self._nomes().get(elemento, elemento)
        self.rotulo_selecao.setText(f"Escolhido: {nome}" if elemento else "Clique numa barra para escolher o elemento")

    def ocultar_selecionado(self) -> None:
        if self.selecionado:
            self.vista.opcoes.ocultos.add(self.selecionado)
            self.selecionado = ""
            self.rotulo_selecao.setText("Clique numa barra para escolher o elemento")
            self.vista.redesenhar_analitico()

    def mostrar_todos(self) -> None:
        self.vista.opcoes.ocultos = set()
        self.vista.redesenhar_analitico()

    def closeEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        self.vista.fechar()
        self.fechada.emit(self)
        super().closeEvent(evento)
