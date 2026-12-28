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
from estructo_ui.observadores_vtk import fraco

COR_TEXTO = (0.13, 0.14, 0.16)
COR_LINHA = (0.25, 0.27, 0.30)
COR_ESCOLHIDA = (0.0, 0.47, 0.84)       # tag ou cota escolhida (para arrastar ou apagar com Delete)
LADO_GRIP_PX = 10.0                     # grips da escolhida (05/12/2026), quadrados como os das marcações 3D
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
        self.escolha: tuple | None = None       # ("tag" | "cota", índice) escolhido (azul, com grips; 05/12/2026)
        self.caixas: list = []                  # retângulo (px) do texto de cada tag, para o clique
        self.oculta = False                     # captura para a prancha: as anotações saem vetoriais, fora da imagem
        self.previa: an.Chamada3D | None = None  # 20/12/2026: a tag sendo inserida, com o texto preso ao cursor
        self._atores: list = []
        self._observador = renderer.ren.AddObserver("StartEvent", fraco(self.atualizar, com_args=False))

    @property
    def escolhida(self) -> int | None:
        """Índice da tag escolhida (compatível com o código de antes dos grips)."""
        return self.escolha[1] if self.escolha is not None and self.escolha[0] == "tag" else None

    @escolhida.setter
    def escolhida(self, i: int | None) -> None:
        self.escolha = None if i is None else ("tag", i)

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
        """(linhas, letras, linhas escolhidas, letras escolhidas): polilinhas na tela (px); os grips da escolhida
        entram nas linhas escolhidas."""
        linhas, letras, el, et = [], [], [], []
        self._h = self.altura_na_tela()
        for tipo, i, polis, texto, origem, ang in self.itens():
            escolhida = (tipo, i) == self.escolha
            (el if escolhida else linhas).extend(polis)
            p, _w = fr.tracos_do_texto(texto, self._h)
            (et if escolhida else letras).extend(an.girar_tracos(p, origem, ang))
        if self.previa is not None and self.previa.posicao is not None:
            # 20/12/2026 (Eng. Rodrigo): depois do clique na peça, a linha e o texto como vão ficar, presos ao cursor
            tela = self.renderer.ponto_na_tela
            w = fr.largura_do_texto(self.previa.texto, self._h)
            d = an.chamada_na_tela(tela(self.previa.ancora), tela(self.previa.posicao), w, self._h)
            el.append(list(d.linha))
            p, _w = fr.tracos_do_texto(self.previa.texto, self._h)
            et.extend(an.girar_tracos(p, d.texto_origem, 0.0))
        m = LADO_GRIP_PX / 2
        for _nome, (x, y) in self.grips():
            el.append([(x - m, y - m), (x + m, y - m), (x + m, y + m), (x - m, y + m), (x - m, y - m)])
        return linhas, letras, el, et

    # --- grips (pedido do Eng. Rodrigo de 05/12/2026: «faça grips de ajuste») ----------------------------------------
    def grips(self) -> list[tuple[str, tuple]]:
        """[(nome, (x, y) px)] da escolhida: na tag, «ponta» (onde a linha toca a peça) e «texto» (o cotovelo); na
        cota, «a» e «b» (os pontos medidos) e «linha» (o meio da linha de cota, que muda o afastamento)."""
        if self.escolha is None:
            return []
        tipo, i = self.escolha
        tela = self.renderer.ponto_na_tela
        if tipo == "tag" and i < len(self.chamadas) and self.chamadas[i].posicao is not None:
            c = self.chamadas[i]
            return [("ponta", tuple(tela(c.ancora))), ("texto", tuple(tela(c.posicao)))]
        if tipo == "cota" and i < len(self.cotas):
            c = self.cotas[i]
            la, lb = (tuple(tela(p)) for p in c.linha)
            return [("a", tuple(tela(c.a))), ("b", tuple(tela(c.b))),
                    ("linha", ((la[0] + lb[0]) / 2, (la[1] + lb[1]) / 2))]
        return []

    def grip_em(self, x: float, y: float, raio: float = LADO_GRIP_PX * 0.8) -> str | None:
        """O grip da escolhida sob o pixel (o mais perto, até `raio` px), ou None."""
        perto = [(abs(gx - x) + abs(gy - y), nome) for nome, (gx, gy) in self.grips()
                 if abs(gx - x) <= raio and abs(gy - y) <= raio]
        return min(perto)[1] if perto else None

    def cota_em(self, x: float, y: float, folga: float = 5.0) -> int | None:
        """Índice da cota cuja linha (ou texto) passa pelo pixel, ou None."""
        import math
        tela = self.renderer.ponto_na_tela
        for k, c in enumerate(self.cotas):
            (ax, ay), (bx, by) = (tela(p) for p in c.linha)
            dx, dy = bx - ax, by - ay
            n2 = dx * dx + dy * dy
            t = 0.0 if n2 < 1e-9 else max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / n2))
            # o texto fica até ~1,5 altura ao lado da linha: conta como a linha
            if math.hypot(x - (ax + t * dx), y - (ay + t * dy)) <= max(folga, 1.5 * self.altura_na_tela()):
                return k
        return None

    def atualizar(self) -> None:
        self._limpar()
        if self.oculta or (not self.chamadas and not self.cotas and self.previa is None):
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
