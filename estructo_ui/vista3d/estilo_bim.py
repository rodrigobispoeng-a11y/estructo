"""Estilo «Detalhe BIM» comum às janelas 3D (Eng. Rodrigo, 30/11 e 01/12/2026: «unifique as janelas 3D ... todas terão
os mesmos controles»): a sombra pelo sol dos sólidos mostrados e a captura em alta resolução para a prancha.

- `camadas_da_sombra`: os sólidos (malhas `SolidoMalha` ou prismas extrudados em z) projetados pelo sol no chão
  (`estructo.geometria.sombra`), o translúcido numa camada mais clara por baixo e o opaco por cima.
- `imagem_alta`: a vista em projeção paralela (a escala gráfica só vale nela), com 300 dpi ou mais no tamanho
  impresso, só com o modelo (o cubo de navegação e outras camadas sairiam repetidos em cada ladrilho do VTK); as tags e
  cotas do Detalhe BIM saem à parte, vetoriais. Devolve (QImage, largura da vista no plano da câmera em m, anotações).
"""
from __future__ import annotations

COR_SOMBRA = (0.74, 0.75, 0.77)                 # sombra dos opacos e dos ferros sobre o fundo branco
COR_SOMBRA_TRANSLUCIDA = (0.90, 0.91, 0.92)     # sombra do concreto translúcido: mais clara (passa luz)


def _malha(x):
    """(vértices, triângulos) do sólido: a malha pronta, ou o prisma extrudado de z0 a z1 (tampas em leque e lados)."""
    import numpy as np
    if len(getattr(x, "vertices", ())):
        return np.asarray(x.vertices, dtype=np.float64).reshape(-1, 3), np.asarray(x.triangulos, dtype=np.int64)
    c = list(getattr(x, "contorno", ()) or ())
    n = len(c)
    if n < 3 or x.z1 <= x.z0:
        return None
    v = [(p[0], p[1], x.z0) for p in c] + [(p[0], p[1], x.z1) for p in c]
    t = [(0, i, i + 1) for i in range(1, n - 1)] + [(n, n + i, n + i + 1) for i in range(1, n - 1)]
    for i in range(n):
        j = (i + 1) % n
        t += [(i, j, n + j), (i, n + j, n + i)]
    return np.asarray(v, dtype=np.float64), np.asarray(t, dtype=np.int64)


def camadas_da_sombra(solidos, z_chao: float | None = None, folga: float = 0.0, opacidade=None) -> list:
    """[(vértices, triângulos, cor)] da sombra no plano `z_chao` (padrão: a cota mais baixa menos `folga`).
    `opacidade(x)` diz a opacidade de cada sólido (padrão: o atributo dele, ou 1)."""
    import numpy as np

    from estructo.geometria.sombra import direcao_sol, projetar
    malhas = [(x, m) for x in solidos for m in [_malha(x)] if m is not None and len(m[0]) and len(m[1])]
    if not malhas:
        return []
    z0 = min(float(m[0][:, 2].min()) for _x, m in malhas) - folga if z_chao is None else z_chao
    sol = direcao_sol()
    op = opacidade or (lambda x: getattr(x, "opacidade", 1.0))
    camadas = []
    for translucida, cor in ((True, COR_SOMBRA_TRANSLUCIDA), (False, COR_SOMBRA)):
        vs, ts, n = [], [], 0
        for x, (v, t) in malhas:
            if (op(x) < 1.0) != translucida:
                continue
            vs.append(projetar(v, sol, z0))
            ts.append(t + n)
            n += len(v)
        if vs:
            camadas.append((np.vstack(vs), np.vstack(ts), cor))
    return camadas


def _renderers(janela) -> list:
    rs = janela.GetRenderers()
    rs.InitTraversal()
    return [rs.GetNextItem() for _ in range(rs.GetNumberOfItems())]


def _qimage(vtk_img):
    """vtkImageData RGB → QImage (linha de cima primeiro)."""
    import numpy as np
    from PySide6.QtGui import QImage
    from vtkmodules.util.numpy_support import vtk_to_numpy
    w, h, _ = vtk_img.GetDimensions()
    arr = vtk_to_numpy(vtk_img.GetPointData().GetScalars())
    n = arr.shape[1] if arr.ndim > 1 else 1
    arr = np.ascontiguousarray(arr.reshape(h, w, n)[::-1, :, :3])
    return QImage(arr.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()


def imagem_alta(vista, camada=None, fator: int | None = None, escala: int | None = None):
    """(QImage, largura da vista em m, anotações vetoriais). A imagem é a vista em projeção paralela, sem as
    anotações, com resolução para 300 dpi ou mais no tamanho impresso (1:escala; sem escala, a que cabe em 180 mm);
    as anotações (tags e cotas da `camada`) saem como linhas e textos em m do documento, com a origem no canto de
    baixo à esquerda da imagem (`detalhe3d_folha.documento_do_detalhe`)."""
    import math

    from vtkmodules.vtkFiltersHybrid import vtkRenderLargeImage

    from estructo.desenho import detalhe3d_folha as d3
    ren = vista.renderer
    cam = ren.ren.GetActiveCamera()
    paralela = bool(cam.GetParallelProjection())
    if not paralela:                   # escala gráfica só vale na projeção paralela: mantém o enquadramento
        cam.SetParallelScale(cam.GetDistance() * math.tan(math.radians(cam.GetViewAngle()) / 2))
        cam.ParallelProjectionOn()
    outros, anotacoes = [], []
    escolhida = getattr(camada, "escolhida", None)
    try:
        if hasattr(ren, "colher_malhas"):
            ren.colher_malhas(esperar=True)        # malhas montadas noutra linha entram antes da imagem
        ren.janela.Render()
        w, h = ren.janela.GetSize()
        largura_m = 2.0 * cam.GetParallelScale() * w / max(h, 1)
        e = int(escala or d3.escala_que_cabe(largura_m))
        if fator is None:
            fator = d3.fator_de_captura(w, largura_m, e)
        if camada is not None:
            camada.escolhida = None            # na prancha a tag escolhida sai como as outras (sem o azul)
            escala_antes = camada.escala
            camada.escala = e
            k = largura_m / max(w, 1)          # m de documento por px da tela
            for tipo, i, polis, texto, origem, ang in camada.itens():
                vinculo = getattr(camada.chamadas[i], "vinculo", "") if tipo == "tag" else ""
                anotacoes.append({"linhas": [[(x * k, y * k) for x, y in p] for p in polis], "texto": texto,
                                  "origem": (origem[0] * k, origem[1] * k), "angulo": ang, "vinculo": vinculo})
            camada.escala = escala_antes
            camada.oculta = True               # fora da imagem: vão vetoriais para o documento
            camada.atualizar()
        outros = [r for r in _renderers(ren.janela) if r is not ren.ren and r.GetDraw()]
        for r in outros:
            r.DrawOff()
        grande = vtkRenderLargeImage()
        grande.SetInput(ren.ren)
        grande.SetMagnification(int(fator))
        grande.Update()
        img = _qimage(grande.GetOutput())
    finally:
        for r in outros:
            r.DrawOn()
        if camada is not None:
            camada.oculta = False
            camada.escolhida = escolhida
        if not paralela:
            cam.ParallelProjectionOff()
        ren.janela.Render()
    return img, largura_m, anotacoes


def jpeg(img, qualidade: int = 95) -> bytes:
    from PySide6.QtCore import QBuffer, QIODevice
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "JPG", qualidade)
    return bytes(buf.data())
