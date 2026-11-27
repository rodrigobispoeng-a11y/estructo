"""Renderizador VTK das perspectivas da folha (G.10, DOC-12). Sem Qt: desenha fora da tela e devolve o PNG.

Registra-se em `estructo.perspectiva` ao ser importado. Dois estilos (`estructo.perspectiva.EstiloPerspectiva`):

- Esquemático: o «Shaded» do AutoCAD da prancha 001 do escritório. Sem luz: cada triângulo na cor da orientação da
  face (`perspectiva.cor_da_face`), arestas finas por cima.
- Realista (pedido de 26/11/2026 23h22): luz do sol direcional (azimute e altura do estilo) com sombras projetadas
  (`vtkShadowMapPass`), luz de preenchimento do céu sem sombra, oclusão de ambiente em espaço de tela (`vtkSSAOPass`)
  e textura procedural de concreto aplicada por projeção triplanar (1 repetição por `TAMANHO_TEXTURA_M`).

Projeção paralela, como a referência; a câmera enquadra exatamente a extensão pedida (m no plano da vista), para a
imagem cair na caixa da folha na escala 1:N do documento.
"""
from __future__ import annotations

import math

import numpy as np

from estructo import perspectiva as pv
from estructo_ui.vista3d.malha import malha_de_prismas

TAMANHO_TEXTURA_M = 2.4          # m de concreto por repetição da textura (uma chapa de fôrma 1,20 × 2,40 por dois)
LADO_TEXTURA_PX = 1024
LADO_MAXIMO_PX = 8192            # o maior lado da imagem (limite usual de textura das placas)
LARGURA_ARESTA_PX_300DPI = 1.6   # ~0,13 mm no papel a 300 dpi


def textura_concreto(tipo: str = "Concreto aparente", lado: int = LADO_TEXTURA_PX, semente: int = 7) -> np.ndarray:
    """Textura de concreto em tons de cinza (lado × lado, uint8, valores em torno de 225): grão fino, manchas largas
    e poros; o «aparente» tem ainda as juntas das chapas de fôrma (a cada metade do lado: 1,20 m na escala da
    repetição). Repete sem emenda (as manchas são somas de senos de período inteiro)."""
    rng = np.random.default_rng(semente)
    y, x = np.mgrid[0:lado, 0:lado] / lado
    manchas = np.zeros((lado, lado))
    for k in range(1, 7):                       # ruído de período inteiro: emenda perfeita
        fx, fy = rng.integers(1, 3 * k + 1, 2)
        fase = rng.uniform(0, 2 * math.pi, 2)
        manchas += np.sin(2 * math.pi * fx * x + fase[0]) * np.sin(2 * math.pi * fy * y + fase[1]) / k
    manchas /= np.abs(manchas).max()
    grao = rng.normal(0.0, 1.0, (lado, lado))
    grao = (grao + np.roll(grao, 1, 0) + np.roll(grao, 1, 1) + np.roll(np.roll(grao, 1, 0), 1, 1)) / 4
    img = 0.90 + 0.035 * manchas + 0.025 * grao
    if tipo != "Concreto liso":
        n_poros = lado * lado // 900
        px, py = rng.integers(0, lado, n_poros), rng.integers(0, lado, n_poros)
        img[py, px] -= 0.18
        img[(py + 1) % lado, px] -= 0.08
        juntas = np.zeros((lado, lado), bool)
        for c in (0, lado // 2):
            juntas[:, c] = True
            juntas[c, :] = True
        img[juntas] -= 0.10
    return np.clip(img * 250, 0, 255).astype(np.uint8)


def _normais(pontos: np.ndarray, tris: np.ndarray) -> np.ndarray:
    v = pontos[tris]
    n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    tam = np.linalg.norm(n, axis=1)
    tam[tam == 0] = 1.0
    return n / tam[:, None]


def _coordenadas_triplanares(vertices: np.ndarray, normais: np.ndarray) -> np.ndarray:
    """(V, 2): cada vértice (já um por triângulo) projetado no plano dos eixos mais perpendicular à normal da face."""
    eixo = np.argmax(np.abs(normais), axis=1)
    eixo = np.repeat(eixo, 3)
    u = np.where(eixo == 0, vertices[:, 1], vertices[:, 0])
    v = np.where(eixo == 2, vertices[:, 1], vertices[:, 2])
    return np.column_stack([u, v]) / TAMANHO_TEXTURA_M


def _vtk_textura(img: np.ndarray):
    from vtkmodules.util.numpy_support import numpy_to_vtk
    from vtkmodules.vtkCommonDataModel import vtkImageData
    from vtkmodules.vtkRenderingCore import vtkTexture
    lado = img.shape[0]
    imagem = vtkImageData()
    imagem.SetDimensions(lado, lado, 1)
    arr = numpy_to_vtk(np.ascontiguousarray(img.ravel()), deep=True)
    arr.SetNumberOfComponents(1)
    imagem.GetPointData().SetScalars(arr)
    t = vtkTexture()
    t.SetInputData(imagem)
    t.InterpolateOn()
    t.RepeatOn()
    t.MipmapOn()
    t.SetBlendingMode(vtkTexture.VTK_TEXTURE_BLENDING_MODE_MODULATE)
    return t


def _ator_das_faces(prismas, estilo: pv.EstiloPerspectiva):
    """Ator único das faces: um vértice por canto de triângulo (cor e textura por face, sem interpolação)."""
    from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
    from vtkmodules.vtkCommonCore import vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
    from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
    m = malha_de_prismas(prismas)
    normais = _normais(m.pontos, m.triangulos)
    vert = m.pontos[m.triangulos].reshape(-1, 3)
    tipos = [p.tipo for p in prismas]
    realista = estilo.estilo == "Realista"
    if realista:
        por_prisma = np.array([pv.rgb(estilo.cor(t)) for t in tipos])
        cores = por_prisma[m.elemento]
    else:
        cores = np.array([pv.rgb(pv.cor_da_face(tuple(n), tipos[e], estilo))
                          for n, e in zip(normais, m.elemento)])
    cores_v = np.repeat(np.round(cores * 255).astype(np.uint8), 3, axis=0)
    vp = vtkPoints()
    vp.SetDataTypeToDouble()
    vp.SetData(numpy_to_vtk(np.ascontiguousarray(vert, dtype=np.float64), deep=True))
    n_t = len(m.triangulos)
    ca = vtkCellArray()
    ca.SetData(numpy_to_vtkIdTypeArray(np.arange(0, 3 * n_t + 1, 3, dtype=np.int64), deep=True),
               numpy_to_vtkIdTypeArray(np.arange(3 * n_t, dtype=np.int64), deep=True))
    poly = vtkPolyData()
    poly.SetPoints(vp)
    poly.SetPolys(ca)
    rgb = numpy_to_vtk(np.ascontiguousarray(cores_v), deep=True)
    rgb.SetName("cor")
    poly.GetPointData().SetScalars(rgb)
    nv = numpy_to_vtk(np.ascontiguousarray(np.repeat(normais, 3, axis=0)), deep=True)
    nv.SetName("Normals")
    poly.GetPointData().SetNormals(nv)
    textura = None
    if realista and estilo.textura != "Nenhuma":
        tc = numpy_to_vtk(np.ascontiguousarray(_coordenadas_triplanares(vert, normais)), deep=True)
        tc.SetName("TCoords")
        poly.GetPointData().SetTCoords(tc)
        textura = _vtk_textura(textura_concreto(estilo.textura))
    mp = vtkPolyDataMapper()
    mp.SetInputData(poly)
    mp.ScalarVisibilityOn()
    mp.SetColorModeToDirectScalars()
    mp.SetRelativeCoincidentTopologyPolygonOffsetParameters(1.0, 2.0)
    ator = vtkActor()
    ator.SetMapper(mp)
    pr = ator.GetProperty()
    pr.SetInterpolationToFlat()
    if realista:
        pr.SetAmbient(0.38)                  # a parte na sombra não fica preta (luz difusa do céu)
        pr.SetDiffuse(0.75)
        pr.SetSpecular(0.03)
        pr.SetSpecularPower(6.0)
        if textura is not None:
            ator.SetTexture(textura)
    else:
        pr.LightingOff()
    return ator, m


def _ator_das_arestas(m, estilo: pv.EstiloPerspectiva, escala_px: float):
    from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper

    from estructo_ui.vista3d.renderer_vtk import _poly
    ml = vtkPolyDataMapper()
    ml.SetInputData(_poly(m.pontos, m.arestas, "lines"))
    ml.ScalarVisibilityOff()
    ml.SetRelativeCoincidentTopologyLineOffsetParameters(0.0, 0.0)
    ator = vtkActor()
    ator.SetMapper(ml)
    pl = ator.GetProperty()
    pl.LightingOff()
    pl.SetColor(*pv.rgb(estilo.cor_aresta))
    pl.SetLineWidth(max(1.0, LARGURA_ARESTA_PX_300DPI * escala_px))
    return ator


def _luzes(ren, estilo: pv.EstiloPerspectiva, vista: str) -> None:
    from vtkmodules.vtkRenderingCore import vtkLight
    ren.AutomaticLightCreationOff()
    s = pv.sol(estilo, vista)
    sol = vtkLight()
    sol.SetLightTypeToSceneLight()
    sol.PositionalOff()
    sol.SetPosition(*s)
    sol.SetFocalPoint(0.0, 0.0, 0.0)
    sol.SetColor(1.0, 0.97, 0.92)
    sol.SetIntensity(0.85)
    ren.AddLight(sol)
    ceu = vtkLight()                         # preenchimento: a luz do céu, de cima e sem sombra
    ceu.SetLightTypeToSceneLight()
    ceu.PositionalOff()
    ceu.SetPosition(-s[0], -s[1], 1.0)
    ceu.SetFocalPoint(0.0, 0.0, 0.0)
    ceu.SetColor(0.92, 0.95, 1.0)
    ceu.SetIntensity(0.30)
    ceu.SetShadowAttenuation(0.0)
    ren.AddLight(ceu)


def _passos_realistas(ren, estilo: pv.EstiloPerspectiva, raio_ao: float):
    """Sombras do sol (mapa de sombra) dentro da oclusão de ambiente: SSAO(câmera(sequência(baker, sombras)))."""
    from vtkmodules.vtkRenderingOpenGL2 import (
        vtkCameraPass,
        vtkLightsPass,
        vtkRenderPassCollection,
        vtkRenderStepsPass,
        vtkSequencePass,
        vtkShadowMapPass,
        vtkSSAOPass,
    )
    if estilo.sombras:
        sombras = vtkShadowMapPass()
        sombras.GetShadowMapBakerPass().SetResolution(4096)
        passos = vtkRenderPassCollection()
        passos.AddItem(vtkLightsPass())
        passos.AddItem(sombras.GetShadowMapBakerPass())
        passos.AddItem(sombras)
        seq = vtkSequencePass()
        seq.SetPasses(passos)
        cam = vtkCameraPass()
        cam.SetDelegatePass(seq)
        base = cam
    else:
        base = vtkRenderStepsPass()
    if estilo.oclusao:
        ssao = vtkSSAOPass()
        ssao.SetRadius(raio_ao)
        ssao.SetBias(raio_ao * 0.02)
        ssao.SetKernelSize(128)
        ssao.BlurOn()
        ssao.SetDelegatePass(base)
        ren.SetPass(ssao)
    else:
        ren.SetPass(base)


def renderizar(prismas, vista: str, estilo: pv.EstiloPerspectiva, largura_px: int, altura_px: int,
               elevacao: float = pv.ELEVACAO_ISOMETRICA, extensao=None) -> bytes:
    """PNG (RGB) da perspectiva: `extensao` = (umin, vmin, umax, vmax) em m no plano da vista (None = a dos prismas),
    enquadrada exatamente em largura_px × altura_px (a razão deve ser a mesma; a altura manda)."""
    import vtkmodules.vtkRenderingOpenGL2  # noqa: F401
    from vtkmodules.vtkIOImage import vtkPNGWriter
    from vtkmodules.vtkRenderingCore import (
        vtkRenderer,
        vtkRenderWindow,
        vtkWindowToImageFilter,
    )
    if not prismas:
        raise ValueError("perspectiva sem elementos")
    fator = max(largura_px, altura_px) / LADO_MAXIMO_PX
    if fator > 1.0:                         # a imagem maior que a placa: renderiza menor (a folha estica)
        largura_px, altura_px = max(1, int(largura_px / fator)), max(1, int(altura_px / fator))
    d = pv.direcao_da_vista(vista, elevacao)
    direita, cima = pv.base_da_vista(d)
    if extensao is None:
        extensao = pv.extensao_projetada(pv.vertices_dos_prismas(prismas), vista, elevacao)
    u0, v0, u1, v1 = extensao
    uc, vc = (u0 + u1) / 2, (v0 + v1) / 2
    centro = tuple(uc * direita[i] + vc * cima[i] for i in range(3))   # o ponto do plano da vista que vai ao meio
    pontos = pv.vertices_dos_prismas(prismas)
    raio = max(math.dist(centro, p) for p in pontos) + 1.0
    ren = vtkRenderer()
    ren.SetBackground(*pv.rgb(estilo.fundo))
    faces, malha = _ator_das_faces(prismas, estilo)
    ren.AddActor(faces)
    m_px = altura_px / max(v1 - v0, 1e-9)                    # px por m
    escala_px = estilo.dpi / 300.0 if fator <= 1.0 else estilo.dpi / 300.0 / fator
    if estilo.arestas:
        ren.AddActor(_ator_das_arestas(malha, estilo, escala_px))
    if estilo.estilo == "Realista":
        _luzes(ren, estilo, vista)
        _passos_realistas(ren, estilo, raio_ao=max(0.25, 0.012 * max(u1 - u0, v1 - v0)))
    cam = ren.GetActiveCamera()
    cam.ParallelProjectionOn()
    cam.SetFocalPoint(*centro)
    cam.SetPosition(*(centro[i] + d[i] * raio * 2 for i in range(3)))
    cam.SetViewUp(*cima)
    cam.SetParallelScale((v1 - v0) / 2)
    cam.SetClippingRange(raio * 0.5, raio * 3.5)
    janela = vtkRenderWindow()
    janela.SetOffScreenRendering(1)
    janela.SetMultiSamples(0 if estilo.estilo == "Realista" else 8)
    janela.SetSize(int(largura_px), int(altura_px))
    janela.AddRenderer(ren)
    if estilo.estilo == "Realista":
        ren.UseFXAAOn()
    janela.Render()
    filtro = vtkWindowToImageFilter()
    filtro.SetInput(janela)
    filtro.SetInputBufferTypeToRGB()
    filtro.ReadFrontBufferOff()
    filtro.Update()
    escritor = vtkPNGWriter()
    escritor.WriteToMemoryOn()
    escritor.SetInputConnection(filtro.GetOutputPort())
    escritor.Write()
    dados = bytes(memoryview(escritor.GetResult()))
    janela.Finalize()
    del m_px
    return dados


pv.registrar_renderizador(renderizar)
