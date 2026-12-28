"""MET.22f3: os nomes dos nós num desenho só, como os valores dos diagramas (`rotulos_em_bloco`).

O posicionador de rótulos do VTK manda cada nome à placa como uma imagem, em todos os quadros: com 440 nós é um terço do tempo do giro. Aqui cada
nome diferente («DET. 01») é uma imagem com a etiqueta dela, todas numa textura feita uma vez, e o quadro só escolhe onde aparecem: os da frente
primeiro, sem um sobre o outro."""
from __future__ import annotations

import numpy as np

MARGEM, CANTO, OPACIDADE = 4, 4, 0.85               # pontos da tela a 72 dpi, como a etiqueta do VTK
TAMANHO = 15


def _etiqueta(texto: np.ndarray, fundo, margem: int, canto: int) -> np.ndarray:
    """O texto (RGBA de 8 bits, de baixo para cima) sobre um retângulo de cantos redondos."""
    ny, nx = texto.shape[0] + 2 * margem, texto.shape[1] + 2 * margem
    x, y = np.arange(nx) + 0.5, np.arange(ny) + 0.5
    dx = np.maximum(np.maximum(canto - x, x - (nx - canto)), 0.0)
    dy = np.maximum(np.maximum(canto - y, y - (ny - canto)), 0.0)
    dentro = OPACIDADE * np.clip(canto + 0.5 - np.hypot(dx[None], dy[:, None]), 0.0, 1.0)
    cor = np.broadcast_to(np.asarray(fundo, float), (ny, nx, 3)).copy()
    alfa = dentro
    t = np.zeros((ny, nx, 4))
    t[margem:-margem, margem:-margem] = texto / 255.0
    total = t[..., 3] + alfa * (1.0 - t[..., 3])
    com = total > 0
    cor[com] = (t[com, :3] * t[com, 3:] + cor[com] * (alfa * (1.0 - t[..., 3]))[com, None]) / total[com, None]
    return np.round(np.dstack([cor, total]) * 255.0).astype(np.uint8)


class NomesEmBloco:
    """Os nomes à vista. O ator (`ator`) se refaz em `atualizar`, no começo de cada quadro, quando a câmera ou a janela mudam."""

    def __init__(self, rotulos, escuro: bool, centrado: bool = False) -> None:
        """`centrado`: o nome no meio do ponto, em cima da peça (AS.2n); senão, começando nele."""
        from vtkmodules.vtkCommonDataModel import vtkPolyData
        from vtkmodules.vtkRenderingCore import vtkPolyDataMapper2D, vtkTexturedActor2D
        self.centrado = centrado
        self.textos = sorted({r.texto for r in rotulos})
        numero = {t: k for k, t in enumerate(self.textos)}
        self.qual = np.array([numero[r.texto] for r in rotulos], int)
        self.pontos = np.array([(*r.ponto, 1.0) for r in rotulos], float)
        self.cor, self.fundo = ((1.0, 1.0, 1.0), (0.13, 0.18, 0.16)) if escuro else ((0.05, 0.12, 0.22), (1.0, 1.0, 1.0))
        self.malha, self.dpi, self.vista, self.a_vista = vtkPolyData(), None, None, np.zeros(0, int)
        mapa = vtkPolyDataMapper2D()
        mapa.SetInputData(self.malha)
        self.ator = vtkTexturedActor2D()
        self.ator.SetMapper(mapa)
        self.ator.GetPositionCoordinate().SetCoordinateSystemToDisplay()
        self.ator.PickableOff()
        self.ator.nomes = self
        self.de = (rotulos, escuro)
        self.numeros = {id(r): k for k, r in enumerate(rotulos)}
        self.mostrar(rotulos)

    def mostrar(self, rotulos) -> None:
        """Só estes, dos de `__init__`."""
        self.entram = np.zeros(len(self.qual), bool)
        self.entram[[self.numeros[id(r)] for r in rotulos]] = True
        self.ator.n_rotulos, self.vista = len(rotulos), None

    def _textura(self, dpi: int) -> None:
        from vtkmodules.util.numpy_support import numpy_to_vtk
        from vtkmodules.vtkCommonDataModel import vtkImageData
        from vtkmodules.vtkRenderingCore import vtkTextProperty, vtkTextRenderer, vtkTexture

        from estructo_ui.vista3d.rotulos_em_bloco import imagem_do_texto
        tp = vtkTextProperty()
        tp.SetFontSize(TAMANHO)
        tp.SetColor(*self.cor)
        tp.BoldOn()
        escala, tr = dpi / 72.0, vtkTextRenderer.GetInstance()
        imagens = [_etiqueta(imagem_do_texto(tr, tp, t, dpi), self.fundo, round(MARGEM * escala), round(CANTO * escala)) for t in self.textos]
        largura = 1 << (max(i.shape[1] for i in imagens) * max(1, round(len(imagens) ** 0.5 / 2)) - 1).bit_length()
        lugares, x, y, alto = [], 0, 0, 0
        for i in imagens:                                    # em fileiras, com um ponto vazio entre elas
            ny, nx = i.shape[:2]
            if x + nx > largura:
                x, y, alto = 0, y + alto + 1, 0
            lugares.append((x, y, nx, ny))
            x, alto = x + nx + 1, max(alto, ny)
        altura = 1 << (y + alto - 1).bit_length()
        folha = np.zeros((altura, largura, 4), np.uint8)
        for i, (x, y, nx, ny) in zip(imagens, lugares, strict=True):
            folha[y:y + ny, x:x + nx] = i
        img = vtkImageData()
        img.SetDimensions(largura, altura, 1)
        img.GetPointData().SetScalars(numpy_to_vtk(folha.reshape(-1, 4), deep=True))
        textura = vtkTexture()
        textura.SetInputData(img)
        textura.InterpolateOff()
        textura.MipmapOff()
        textura.RepeatOff()
        textura.SetColorModeToDirectScalars()
        self.ator.SetTexture(textura)
        q = np.array(lugares, float)
        self.medidas = q[:, 2:]
        self.uv = np.column_stack([q[:, 0] / largura, q[:, 1] / altura, (q[:, 0] + q[:, 2]) / largura, (q[:, 1] + q[:, 3]) / altura])
        self.dpi, self.vista = dpi, None

    def atualizar(self, ren) -> None:
        dpi = ren.GetRenderWindow().GetDPI()
        if dpi != self.dpi:
            self._textura(dpi)
        tela, m = ren.GetSize(), ren.GetActiveCamera().GetCompositeProjectionTransformMatrix(ren.GetTiledAspectRatio(), -1, 1)
        vista = (tuple(tela), tuple(m.GetElement(i, j) for i in range(4) for j in range(4)))
        if vista == self.vista:
            return
        self.vista = vista
        q = self.pontos @ np.array(vista[1]).reshape(4, 4).T
        with np.errstate(divide="ignore", invalid="ignore"):
            p = q[:, :3] / q[:, 3:]
        ks = np.flatnonzero(self.entram & (q[:, 3] > 0) & (np.abs(p) <= 1.0).all(1))
        ks = ks[np.argsort(p[ks, 2], kind="stable")]                         # os da frente primeiro
        recuo = np.floor(self.medidas[self.qual[ks]] / 2.0) if self.centrado else round(MARGEM * self.dpi / 72.0)      # o texto começa no ponto, como o do VTK
        canto = np.floor((p[ks, :2] + 1.0) / 2.0 * tela) - recuo
        fim = canto + self.medidas[self.qual[ks]]
        livre, ficam = np.ones(len(ks), bool), []
        for k in range(len(ks)):
            if livre[k]:
                ficam.append(k)
                livre &= ((canto >= fim[k]) | (fim <= canto[k])).any(1)
        self.a_vista = ks[ficam]
        self._montar(canto[ficam], fim[ficam], self.uv[self.qual[self.a_vista]])

    def _montar(self, canto, fim, uv) -> None:
        from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
        from vtkmodules.vtkCommonCore import vtkPoints
        from vtkmodules.vtkCommonDataModel import vtkCellArray
        n = len(canto)
        x, y = np.column_stack([canto[:, 0], fim[:, 0], fim[:, 0], canto[:, 0]]), np.column_stack([canto[:, 1], canto[:, 1], fim[:, 1], fim[:, 1]])
        pts, cel = vtkPoints(), vtkCellArray()
        pts.SetData(numpy_to_vtk(np.stack([x, y, np.zeros_like(x)], -1).reshape(-1, 3).astype(np.float32), deep=True))
        cel.SetData(numpy_to_vtkIdTypeArray(np.arange(0, 4 * n + 1, 4, dtype=np.int64), deep=True), numpy_to_vtkIdTypeArray(np.arange(4 * n, dtype=np.int64), deep=True))
        self.malha.SetPoints(pts)
        self.malha.SetPolys(cel)
        self.malha.GetPointData().SetTCoords(numpy_to_vtk(uv[:, [0, 1, 2, 1, 2, 3, 0, 3]].reshape(-1, 2).astype(np.float32), deep=True))
