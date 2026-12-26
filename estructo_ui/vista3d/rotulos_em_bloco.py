"""VE.29 (22/12/2026): os valores dos diagramas num desenho só, com as letras de uma textura guardada.

O posicionador de rótulos do VTK (`vtkLabelPlacementMapper`) desenha a imagem de cada valor, cria a textura e a manda à
placa, uma por uma, em todos os quadros: 7 a 10 ms por quadro numa grelha com centenas de valores. Aqui a escolha dos
valores que cabem na tela é a mesma dele (`estructo_nucleo.RotulosEmBloco`, com a mesma ordem e o mesmo teste de
sobreposição) e as letras saem de uma textura só, feita uma vez pelo próprio VTK para cada tamanho de texto. A imagem é a
mesma, pixel a pixel (`tests/test_ve29_rotulos_em_bloco.py`).

Sem o núcleo compilado, ou quando a letra não se compõe assim (tamanhos em que as letras vizinhas se encostam: 8 e 10 pt
a 72 pontos por polegada), `criar` devolve None e quem chama fica com o posicionador do VTK."""
from __future__ import annotations

LETRAS = "0123456789-,."
_FONTES: dict[tuple, "Letras | None"] = {}


def _propriedade(tamanho: int, cor):
    from vtkmodules.vtkRenderingCore import vtkTextProperty
    tp = vtkTextProperty()
    tp.SetFontSize(int(tamanho))
    tp.SetColor(*cor)
    tp.SetBold(False)
    tp.SetShadow(False)
    return tp


def imagem_do_texto(tr, tp, texto: str, dpi: int):
    """A imagem RGBA do texto, de baixo para cima, sem a sobra em volta."""
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkCommonDataModel import vtkImageData
    img, dims = vtkImageData(), [0, 0]
    tr.RenderString(tp, texto, img, dims, dpi)
    nx, ny, _ = img.GetDimensions()
    return vtk_to_numpy(img.GetPointData().GetScalars()).reshape(ny, nx, -1)[:dims[1], :dims[0]].copy()


def _imagem(tp, texto: str, dpi: int):
    """A imagem RGBA (linhas de baixo para cima) do texto como o VTK a desenha, ou None se a caixa não começa em 0, 0."""
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkCommonDataModel import vtkImageData
    from vtkmodules.vtkRenderingCore import vtkTextRenderer
    tr = vtkTextRenderer.GetInstance()
    img, dims, caixa = vtkImageData(), [0, 0], [0, 0, 0, 0]
    if tr is None or not tr.RenderString(tp, texto, img, dims, dpi) or not tr.GetBoundingBox(tp, texto, caixa, dpi):
        return None
    if caixa != [0, dims[0] - 1, 0, dims[1] - 1]:
        return None
    nx, ny, _ = img.GetDimensions()
    a = vtk_to_numpy(img.GetPointData().GetScalars()).reshape(ny, nx, -1)
    return a[:dims[1], :dims[0]].copy() if a.shape[2] == 4 else None


class Letras:
    """A imagem com as letras dos valores num tamanho, numa cor e numa resolução, e as medidas delas em pixels. Só a
    imagem é guardada: a textura é de cada ator, porque a de uma janela não serve na placa para outra."""

    def __init__(self, imagem, medidas, altura: int, v1: float) -> None:
        self.imagem, self.medidas, self.altura, self.v1 = imagem, medidas, altura, v1

    def nova_textura(self):
        from vtkmodules.vtkRenderingCore import vtkTexture
        textura = vtkTexture()
        textura.SetInputData(self.imagem)
        textura.InterpolateOff()
        textura.MipmapOff()
        textura.RepeatOff()
        textura.SetColorModeToDirectScalars()
        return textura

    @classmethod
    def do_vtk(cls, tamanho: int, cor, dpi: int) -> "Letras | None":
        import numpy as np
        from vtkmodules.util.numpy_support import numpy_to_vtk
        from vtkmodules.vtkCommonDataModel import vtkImageData
        tp = _propriedade(tamanho, cor)
        imagens = {c: _imagem(tp, c, dpi) for c in LETRAS}
        dois_zeros = _imagem(tp, "00", dpi)
        if dois_zeros is None or any(i is None for i in imagens.values()):
            return None
        altura = dois_zeros.shape[0]
        avanco = {}
        for c in LETRAS:
            meio = _imagem(tp, f"0{c}0", dpi)
            if meio is None or imagens[c].shape[0] != altura:
                return None
            avanco[c] = meio.shape[1] - dois_zeros.shape[1]
            if avanco[c] <= 0 or (c.isdigit() and avanco[c] != imagens[c].shape[1]):
                return None
        # a prova: cada par terminado em algarismo é a imagem de uma ao lado da outra, sem pixel que as duas pintem
        for a in LETRAS:
            for b in LETRAS:
                if not b.isdigit():                       # depois de sinal ou vírgula vem algarismo
                    continue
                par = _imagem(tp, a + b, dpi)
                ia, ib, x = imagens[a], imagens[b], avanco[a]
                if par is None or par.shape[:2] != (altura, x + ib.shape[1]):
                    return None
                junto = np.zeros((altura, max(x + ib.shape[1], ia.shape[1]), 4), dtype=np.uint8)
                junto[:, :ia.shape[1]] = ia
                sobre = junto[:, x:x + ib.shape[1]]
                if (np.minimum(sobre[..., 3], ib[..., 3]) > 0).any():
                    return None
                pinta = ib[..., 3] > 0
                sobre[pinta] = ib[pinta]
                com = par[..., 3] > 0
                if (not np.array_equal(junto[:, :par.shape[1], 3], par[..., 3])
                        or not np.array_equal(junto[:, :par.shape[1]][com], par[com])):
                    return None
        largura = sum(i.shape[1] for i in imagens.values()) + len(LETRAS)      # uma coluna vazia entre elas
        nx, ny = (1 << (n - 1).bit_length() for n in (largura, altura))
        folha = np.zeros((ny, nx, 4), dtype=np.uint8)
        medidas, x = [], 0
        for c in LETRAS:
            w = imagens[c].shape[1]
            folha[:altura, x:x + w] = imagens[c]
            medidas.append((avanco[c], w, x / nx, (x + w) / nx))
            x += w + 1
        img = vtkImageData()
        img.SetDimensions(nx, ny, 1)
        img.GetPointData().SetScalars(numpy_to_vtk(folha.reshape(-1, 4), deep=True))
        return cls(img, medidas, altura, altura / ny)


def letras(tamanho: int, cor, dpi: int) -> "Letras | None":
    chave = (int(tamanho), tuple(cor), int(dpi))
    if chave not in _FONTES:
        _FONTES[chave] = Letras.do_vtk(*chave)
    return _FONTES[chave]


class RotulosEmBloco:
    """Os valores de uma combinação e a escolha dos que cabem na tela, refeita quando a câmera ou o tamanho da janela
    mudam (`atualizar`, antes de cada quadro). O ator (`novo_ator`) guarda este objeto em `em_bloco`."""

    def __init__(self, pontos, prioridade, textos: list[str], tamanho: int, cor) -> None:
        from vtkmodules.vtkCommonDataModel import vtkPolyData
        self.dados = (pontos, prioridade, "\n".join(textos))
        self.tamanho, self.cor = tamanho, cor
        self.malha = vtkPolyData()
        self.arvore = self.fonte = self.dpi = self.vista = None

    def preparar(self, dpi: int) -> bool:
        """As letras na resolução `dpi` da janela; False (e nada muda) quando só o posicionador do VTK serve."""
        import numpy as np
        from vtkmodules.vtkRenderingLabel import vtkPointSetToLabelHierarchy

        from estructo.geometria import nucleo
        rs = getattr(nucleo.modulo(), "RotulosEmBloco", None)
        fonte = letras(self.tamanho, self.cor, dpi) if rs is not None else None
        if fonte is None:
            return False
        padrao = vtkPointSetToLabelHierarchy()
        try:
            arvore = rs(*self.dados, LETRAS, fonte.medidas, fonte.altura, fonte.v1, padrao.GetTargetLabelCount(),
                        padrao.GetMaximumDepth())
        except ValueError:                 # todos na mesma cota (outra árvore no VTK) ou letra fora da textura
            return False
        n = arvore.n_letras
        self.arvore, self.fonte, self.dpi, self.vista = arvore, fonte, dpi, None
        self.xyz = np.empty((4 * n, 3), dtype=np.float32)
        self.uv = np.empty((4 * n, 2), dtype=np.float32)
        return True

    def novo_ator(self):
        from vtkmodules.vtkRenderingCore import vtkPolyDataMapper2D, vtkTexturedActor2D
        mapa = vtkPolyDataMapper2D()
        mapa.SetInputData(self.malha)
        ator = vtkTexturedActor2D()
        ator.SetMapper(mapa)
        ator.SetTexture(self.fonte.nova_textura())
        ator.GetPositionCoordinate().SetCoordinateSystemToDisplay()
        ator.em_bloco = self
        ator.n_rotulos = len(self.arvore)
        return ator

    def atualizar(self, ren, ator) -> bool:
        """Os valores que cabem na vista de agora. Chamado no começo de cada quadro (`StartEvent` da cena). A resolução da
        janela muda depois de ela aparecer (escala do Windows, outro monitor): as letras mudam junto. False quando nessa
        resolução só o posicionador do VTK serve: quem chama refaz os valores."""
        dpi = ren.GetRenderWindow().GetDPI()
        if dpi != self.dpi:
            if not self.preparar(dpi):
                return False
            ator.SetTexture(self.fonte.nova_textura())
        cam, tela = ren.GetActiveCamera(), tuple(ren.GetSize())
        razao = ren.GetTiledAspectRatio()
        planos = [0.0] * 24
        cam.GetFrustumPlanes(razao, planos)
        m = cam.GetCompositeProjectionTransformMatrix(razao, 0, 1)
        vista = (tela, tuple(m.GetElement(i, j) for i in range(4) for j in range(4)), cam.GetPosition(),
                 cam.GetViewPlaneNormal(), tuple(planos))
        if vista == self.vista:
            return True
        n = self.arvore.colocar(vista[1], vista[2], vista[3], vista[4], tela, self.xyz, self.uv)
        self._montar(n)
        self.vista = vista
        return True

    def _montar(self, n: int) -> None:
        import numpy as np
        from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
        from vtkmodules.vtkCommonCore import vtkPoints
        from vtkmodules.vtkCommonDataModel import vtkCellArray
        pts, cel = vtkPoints(), vtkCellArray()
        pts.SetData(numpy_to_vtk(self.xyz[:4 * n], deep=True))
        cel.SetData(numpy_to_vtkIdTypeArray(np.arange(0, 4 * n + 1, 4, dtype=np.int64), deep=True),
                    numpy_to_vtkIdTypeArray(np.arange(4 * n, dtype=np.int64), deep=True))
        self.malha.SetPoints(pts)
        self.malha.SetPolys(cel)
        self.malha.GetPointData().SetTCoords(numpy_to_vtk(self.uv[:4 * n], deep=True))


def criar(pontos, prioridade, textos: list[str], tamanho: int, cor, dpi: int):
    """O ator dos rótulos `textos` nos `pontos` (n × 3, float32), os de maior `prioridade` (int32) primeiro; None quando só o
    posicionador do VTK serve (ver o cabeçalho)."""
    if not textos:
        return None
    bloco = RotulosEmBloco(pontos, prioridade, textos, tamanho, cor)
    return bloco.novo_ator() if bloco.preparar(dpi) else None
