"""Tags (chamadas) e cotas do «Detalhe BIM», presas ao modelo, por cima da vista 3D (Eng. Rodrigo, 30/11 e 01/12/2026:
«trava a vista, e daí pode inserir cotas, tags...»; «as cotas e textos permanecem em tamanho fixo do tamanho configurado
impresso»). Os pontos são 3D (`estructo.colisao.anotacoes3d`) e o traçado na tela se refaz a cada quadro. Os textos saem
em Romans (os traços da `estructo.desenho.fonte_romans`, como no 2D), afastados das linhas.

`altura_px` é a altura das letras na tela: com a vista travada, a janela passa a altura impressa (mm) vezes os pixels por
mm de papel da escala escolhida, então o que se vê é o tamanho que sai na prancha. `itens()` dá cada anotação como
(polilinhas, texto, origem, ângulo) em px, que a prancha converte em linhas e textos vetoriais (altura fixa em mm)."""
from __future__ import annotations

from estructo.colisao import anotacoes3d as an
from estructo.desenho import fonte_romans as fr

COR_TEXTO = (0.13, 0.14, 0.16)
COR_LINHA = (0.25, 0.27, 0.30)
COR_ESCOLHIDA = (0.0, 0.47, 0.84)       # tag escolhida (para arrastar ou apagar com Delete)
ALTURA_TEXTO_PX = 11.0                  # sem a vista travada: altura das maiúsculas na tela
LARGURA_TEXTO = 1.4
LARGURA_LINHA = 1.0


def largura_da_vista(renderer) -> tuple[float, int]:
    """(largura da vista em m no plano do foco, largura da tela em px)."""
    import math
    janela = getattr(renderer, "janela", None)
    if janela is None:
        return 0.0, 0
    w, h = janela.GetSize()
    cam = renderer.ren.GetActiveCamera()
    meia = cam.GetParallelScale() if cam.GetParallelProjection() else \
        cam.GetDistance() * math.tan(math.radians(cam.GetViewAngle()) / 2)
    return 2.0 * meia * w / max(h, 1), int(w)


class CamadaAnotacoesBIM:
    """Atores 2D do VTK com as tags e as cotas."""

    def __init__(self, renderer) -> None:
        self.renderer = renderer
        self.chamadas: list[an.Chamada3D] = []
        self.cotas: list[an.Cota3D] = []
        self.altura_px = ALTURA_TEXTO_PX
        self.escala: int | None = None          # com escala: a altura na tela é a impressa (altura_mm de papel)
        self.altura_mm = 2.5
        self.escolhida: int | None = None       # índice da tag escolhida (desenhada em azul)
        self.caixas: list = []                  # retângulo (px) do texto de cada tag, para o clique
        self.oculta = False                     # captura para a prancha: as anotações saem vetoriais, fora da imagem
        self._atores: list = []
        self._observador = renderer.ren.AddObserver("StartEvent", lambda *_: self.atualizar())

    def definir(self, chamadas=(), cotas=()) -> None:
        self.chamadas, self.cotas = list(chamadas), list(cotas)
        self.atualizar()

    def remover(self) -> None:
        self._limpar()
        if self._observador is not None:
            self.renderer.ren.RemoveObserver(self._observador)
            self._observador = None

    def _limpar(self) -> None:
        for ator in self._atores:
            self.renderer.ren.RemoveViewProp(ator)
        self._atores = []

    def altura_na_tela(self) -> float:
        """px: com a escala, altura_mm × px por mm de papel (largura da vista no plano do foco / largura da tela)."""
        if not self.escala:
            return self.altura_px
        larg_m, w = largura_da_vista(self.renderer)
        if larg_m <= 0:
            return self.altura_px
        from estructo.desenho.detalhe3d_folha import px_por_mm
        return self.altura_mm * px_por_mm(w, larg_m, self.escala)

    def itens(self) -> list[tuple]:
        """[(tipo, índice, polilinhas px, texto, origem px, ângulo rad)] das cotas e das tags."""
        h = self.altura_na_tela()
        tela = self.renderer.ponto_na_tela
        saida = []
        for k, c in enumerate(self.cotas):
            a, b = (tela(p) for p in c.linha)
            chs = [tuple(tela(p) for p in ch) for ch in c.chamadas()]
            t = an.cota_na_tela(a, b, chs, fr.largura_do_texto(c.texto, h), h)
            saida.append(("cota", k, [list(x) for x in t.tracos], c.texto, t.texto_origem, t.angulo))
        self.caixas = [None] * len(self.chamadas)
        for i, c in enumerate(self.chamadas):
            if c.posicao is None:
                continue
            w = fr.largura_do_texto(c.texto, h)
            d = an.chamada_na_tela(tela(c.ancora), tela(c.posicao), w, h)
            self.caixas[i] = an.caixa_do_texto(d, w, h)
            saida.append(("tag", i, [list(d.linha)], c.texto, d.texto_origem, 0.0))
        return saida

    def tracos(self) -> tuple[list, list, list, list]:
        """(linhas, letras, linhas escolhidas, letras escolhidas): polilinhas na tela (px)."""
        linhas, letras, el, et = [], [], [], []
        self._h = self.altura_na_tela()
        for tipo, i, polis, texto, origem, ang in self.itens():
            escolhida = tipo == "tag" and i == self.escolhida
            (el if escolhida else linhas).extend(polis)
            p, _w = fr.tracos_do_texto(texto, self._h)
            (et if escolhida else letras).extend(an.girar_tracos(p, origem, ang))
        return linhas, letras, el, et

    def atualizar(self) -> None:
        self._limpar()
        if self.oculta or (not self.chamadas and not self.cotas):
            return
        linhas, letras, el, et = self.tracos()
        for tracos, cor, largura in ((linhas, COR_LINHA, LARGURA_LINHA), (letras, COR_TEXTO, LARGURA_TEXTO),
                                     (el, COR_ESCOLHIDA, LARGURA_LINHA), (et, COR_ESCOLHIDA, LARGURA_TEXTO)):
            if tracos:
                self._ator(tracos, cor, largura)

    def chamada_em(self, x: float, y: float, folga: float = 4.0) -> int | None:
        """Índice da tag cujo texto está sob o pixel (x, y), ou None."""
        for i, r in enumerate(self.caixas):
            if r is not None and r[0] - folga <= x <= r[2] + folga and r[1] - folga <= y <= r[3] + folga:
                return i
        return None

    def ponto_no_plano(self, x: float, y: float, referencia) -> tuple:
        """O ponto 3D do pixel no plano da tela que passa por `referencia` (o texto fica na profundidade da ponta)."""
        ren = self.renderer.ren
        ren.SetWorldPoint(*referencia, 1.0)
        ren.WorldToDisplay()
        z = ren.GetDisplayPoint()[2]
        ren.SetDisplayPoint(float(x), float(y), z)
        ren.DisplayToWorld()
        wx, wy, wz, w = ren.GetWorldPoint()
        return (wx / w, wy / w, wz / w) if w else tuple(referencia)

    def _ator(self, tracos, cor, largura) -> None:
        from vtkmodules.vtkCommonCore import vtkPoints
        from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
        from vtkmodules.vtkRenderingCore import vtkActor2D, vtkPolyDataMapper2D
        pts, cel = vtkPoints(), vtkCellArray()
        for traco in tracos:
            if len(traco) < 2:
                continue
            cel.InsertNextCell(len(traco))
            for x, y in traco:
                cel.InsertCellPoint(pts.InsertNextPoint(float(x), float(y), 0.0))
        poly = vtkPolyData()
        poly.SetPoints(pts)
        poly.SetLines(cel)
        m = vtkPolyDataMapper2D()
        m.SetInputData(poly)
        ator = vtkActor2D()
        ator.SetMapper(m)
        pr = ator.GetProperty()
        pr.SetColor(*cor)
        pr.SetLineWidth(largura)
        self.renderer.ren.AddViewProp(ator)
        self._atores.append(ator)
