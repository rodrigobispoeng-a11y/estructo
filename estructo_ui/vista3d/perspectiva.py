"""Renderizador VTK das perspectivas da folha (G.10, DOC-12). Sem Qt: desenha fora da tela e devolve o PNG.

Registra-se em `estructo.perspectiva` ao ser importado. Dois estilos (`estructo.perspectiva.EstiloPerspectiva`):

- Esquemático: o «Shaded» do AutoCAD da prancha 001 do escritório. Sem luz: cada triângulo na cor da orientação da
  face (`perspectiva.cor_da_face`), arestas finas por cima.
- Realista (pedidos de 26/11/2026 23h22 e 27/11 00h14): material físico (PBR, concreto fosco), sol direcional
  (azimute e altura do estilo) com sombras projetadas (`vtkShadowMapPass`), luz difusa do céu inteiro por mapa de
  ambiente (IBL), oclusão de ambiente em espaço de tela (`vtkSSAOPass`), curva fílmica de exposição
  (`vtkToneMappingPass`), textura procedural de concreto com relevo (mapa de normais) por projeção triplanar (1
  repetição por `TAMANHO_TEXTURA_M`) e a sombra do edifício no chão, macia, sobre o papel branco (`_chao_para_branco`).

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
INTENSIDADE_SOL = 2.2            # PBR: o sol pleno contra o céu difuso
EXPOSICAO = 1.35
BORDA_SOMBRA = 0.12             # fração do menor lado da figura em que a sombra do chão se apaga
LIMIAR_VERDE = 10.0              # G − max(R, B) acima disso é chão (o concreto é neutro: fica perto de 0)
CHAO_AO_SOL, SOMBRA_PLENA = 0.75, 0.3  # fração da luz do chão ao sol: papel a partir de, sombra plena até


def _ruido_periodico(rng, lado: int, expoente: float, corte: float = 0.0) -> np.ndarray:
    """Ruído fractal que repete sem emenda: ruído branco filtrado no espectro por 1/f^expoente (síntese espectral;
    a transformada discreta é periódica por construção). `corte` tira as frequências abaixo dele (manchas grandes
    demais para uma chapa). Normalizado em média 0 e desvio 1."""
    f = np.fft.fftfreq(lado)[:, None] ** 2 + np.fft.fftfreq(lado)[None, :] ** 2
    f = np.sqrt(f) * lado
    filtro = np.where(f > max(corte, 1e-9), 1.0 / np.maximum(f, 1.0) ** expoente, 0.0)
    r = np.real(np.fft.ifft2(np.fft.fft2(rng.normal(size=(lado, lado))) * filtro))
    return (r - r.mean()) / (r.std() or 1.0)


def textura_concreto(tipo: str = "Concreto aparente", lado: int = LADO_TEXTURA_PX, semente: int = 7) -> np.ndarray:
    """Textura de concreto em tons de cinza (lado × lado, uint8, valores em torno de 225), sem emenda: manchas de
    cura em várias escalas (ruído fractal), grão fino da areia e poros (bolhas de ar). O «aparente» tem ainda as
    juntas das chapas de fôrma (a cada metade do lado: 1,20 m na escala da repetição) e os furos dos tirantes."""
    rng = np.random.default_rng(semente)
    manchas = _ruido_periodico(rng, lado, 1.6, corte=1.5)
    nuvens = _ruido_periodico(rng, lado, 1.1, corte=6.0)
    grao = _ruido_periodico(rng, lado, 0.2)
    img = 0.90 + 0.030 * manchas + 0.012 * nuvens + 0.014 * grao
    if tipo != "Concreto liso":
        n_poros = lado * lado // 1400
        px, py = rng.integers(0, lado, n_poros), rng.integers(0, lado, n_poros)
        prof = rng.uniform(0.06, 0.16, n_poros)
        img[py, px] -= prof
        img[(py + 1) % lado, px] -= prof * 0.4
        img[py, (px + 1) % lado] -= prof * 0.3
        meio = lado // 2
        for c in (0, meio):                                    # juntas das chapas: linha fina e levemente escura
            img[:, c] -= 0.07
            img[c, :] -= 0.07
            img[:, (c + 1) % lado] += 0.015
            img[(c + 1) % lado, :] += 0.015
        r = max(2, lado // 300)                                 # furos dos tirantes: 4 por chapa
        yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
        disco = (xx ** 2 + yy ** 2) <= r * r
        for cx in (lado // 4, 3 * lado // 4):
            for cy in (lado // 4, 3 * lado // 4):
                ys, xs = (cy + yy[disco]) % lado, (cx + xx[disco]) % lado
                img[ys, xs] -= 0.20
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


def _vtk_textura_rgb(img: np.ndarray, srgb: bool):
    from vtkmodules.util.numpy_support import numpy_to_vtk
    from vtkmodules.vtkCommonDataModel import vtkImageData
    from vtkmodules.vtkRenderingCore import vtkTexture
    h, w = img.shape[:2]
    imagem = vtkImageData()
    imagem.SetDimensions(w, h, 1)
    arr = numpy_to_vtk(np.ascontiguousarray(img.reshape(h * w, -1)), deep=True)
    imagem.GetPointData().SetScalars(arr)
    t = vtkTexture()
    t.SetInputData(imagem)
    t.InterpolateOn()
    t.RepeatOn()
    t.MipmapOn()
    t.SetUseSRGBColorSpace(srgb)
    return t


def _vtk_textura_normal(altura: np.ndarray):
    """Mapa de normais (espaço tangente) do relevo da textura: poros e juntas afundam, o grão dá aspereza."""
    a = altura.astype(float) / 255.0
    dx = (np.roll(a, -1, 1) - np.roll(a, 1, 1)) * 2.0
    dy = (np.roll(a, -1, 0) - np.roll(a, 1, 0)) * 2.0
    n = np.dstack([-dx, -dy, np.ones_like(a)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return _vtk_textura_rgb(np.round((n * 0.5 + 0.5) * 255).astype(np.uint8), srgb=False)


def _tangentes_triplanares(normais: np.ndarray) -> np.ndarray:
    """(V, 3): a direção de u de `_coordenadas_triplanares` em cada vértice (y nas faces voltadas para x, x nas
    demais), para o mapa de normais."""
    eixo = np.repeat(np.argmax(np.abs(normais), axis=1), 3)
    t = np.zeros((len(eixo), 3))
    t[eixo == 0, 1] = 1.0
    t[eixo != 0, 0] = 1.0
    return t


def _ceu(lado: int = 256, brilho: float = 0.38):
    """Mapa de ambiente equirretangular do céu (sRGB): zênite azul claro, horizonte quase branco, chão
    acinzentado quente. Dá a luz difusa vinda de todo o céu (IBL) no lugar da luz de preenchimento."""
    h, w = lado, 2 * lado
    v = (np.arange(h) + 0.5) / h                           # 0 = zênite, 1 = nadir
    alt = (0.5 - v) * math.pi                               # altura angular
    zen = np.array([0.55, 0.68, 0.88])
    hor = np.array([0.93, 0.94, 0.95])
    chao = np.array([0.52, 0.50, 0.47])
    t = np.clip(np.sin(np.maximum(alt, 0.0)), 0, 1)[:, None] ** 0.6
    cor = np.where((alt >= 0)[:, None], hor * (1 - t) + zen * t, hor * 0.4 + chao * 0.6)
    img = np.repeat(cor[:, None, :], w, axis=1) * brilho
    return _vtk_textura_rgb(np.round(np.clip(img, 0, 1) * 255).astype(np.uint8)[::-1], srgb=True)


def _ator_do_chao(prismas, z: float):
    """Plano do chão sob o edifício, em verde puro: só serve para receber sombra e oclusão; depois da imagem
    pronta vira branco com a sombra em cinza (`_chao_para_branco`)."""
    from vtkmodules.vtkFiltersSources import vtkPlaneSource
    from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
    pts = np.array(pv.vertices_dos_prismas(prismas))
    x0, y0 = pts[:, 0].min(), pts[:, 1].min()
    x1, y1 = pts[:, 0].max(), pts[:, 1].max()
    folga = max(1.3 * (pts[:, 2].max() - z), 2.0)        # o comprimento da sombra com o sol a 40° (folgado)
    plano = vtkPlaneSource()
    plano.SetOrigin(x0 - folga, y0 - folga, z)
    plano.SetPoint1(x1 + folga, y0 - folga, z)
    plano.SetPoint2(x0 - folga, y1 + folga, z)
    mp = vtkPolyDataMapper()
    mp.SetInputConnection(plano.GetOutputPort())
    ator = vtkActor()
    ator.SetMapper(mp)
    pr = ator.GetProperty()
    pr.SetInterpolationToPBR()
    pr.SetColor(0.0, 0.3, 0.0)                      # escuro: fica no trecho linear da curva fílmica
    pr.SetMetallic(0.0)
    pr.SetRoughness(1.0)
    return ator


def _chao_para_branco(rgb: np.ndarray, fundo) -> np.ndarray:
    """Troca o chão verde pelo fundo, escurecendo para um cinza azulado onde havia sombra (sombra «suspensa» no
    papel, como nas renderizações de arquitetura). A luz do chão ao sol varia um pouco pela imagem (oclusão em espaço
    de tela, mapa de sombra); a referência de cada ponto é o chão mais claro na vizinhança de meia imagem (maior que
    qualquer sombra do edifício na vista), suavizada."""
    from scipy.ndimage import gaussian_filter, maximum_filter
    f = rgb.astype(float)
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    luz = g - np.maximum(r, b)                              # quanto de verde sobrou: luz que chegou ao chão
    chao = luz > LIMIAR_VERDE
    if not chao.any():
        return rgb
    h, w = luz.shape
    passo = max(1, max(h, w) // 256)                        # a referência num mapa reduzido (rápido)
    hh, ww = -(-h // passo), -(-w // passo)
    reduz = np.zeros((hh * passo, ww * passo))
    reduz[:h, :w] = np.where(chao, luz, 0.0)
    reduz = reduz.reshape(hh, passo, ww, passo).max(axis=(1, 3))
    janela = max(3, int(0.5 * max(hh, ww)))
    ref = gaussian_filter(maximum_filter(reduz, size=janela, mode="nearest"), janela / 4)
    ref = np.repeat(np.repeat(ref, passo, axis=0), passo, axis=1)[:h, :w]
    k = np.clip(luz / np.maximum(ref, 1.0), 0.0, 1.0)
    # sombra macia (penumbra do sol e do mapa de sombra): borra só dentro do chão (convolução normalizada)
    sigma = max(1.0, 0.003 * max(h, w))
    m = chao.astype(float)
    k = np.where(chao, gaussian_filter(k * m, sigma) / np.maximum(gaussian_filter(m, sigma), 1e-6), k)
    # rampa: o chão com 75 % ou mais da luz de referência é papel (sem cinza de fundo); 30 % ou menos, sombra plena
    k = np.clip((k - SOMBRA_PLENA) / (CHAO_AO_SOL - SOMBRA_PLENA), 0.0, 1.0)
    # a sombra some suavemente perto da borda da figura (não fica cortada reta pela caixa da imagem)
    d = BORDA_SOMBRA * min(h, w)
    yy = np.minimum(np.arange(h), np.arange(h)[::-1])[:, None]
    xx = np.minimum(np.arange(w), np.arange(w)[::-1])[None, :]
    perto = np.clip(np.minimum(yy, xx) / max(d, 1.0), 0.0, 1.0)
    k = 1.0 - (1.0 - k) * (perto * perto * (3 - 2 * perto))
    sombra = np.array([150.0, 156.0, 168.0])
    fundo = np.array(fundo, float) * 255
    novo = fundo * k[..., None] + sombra * (1 - k[..., None])
    out = f.copy()
    out[chao] = novo[chao]
    misto = (~chao) & (luz > 3)                             # borda do edifício contra o chão (FXAA): sem verde
    out[misto] = np.column_stack([r[misto], np.maximum(r, b)[misto], b[misto]])
    return np.clip(np.round(out), 0, 255).astype(np.uint8)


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
        cinza = textura_concreto(estilo.textura)
        textura = _vtk_textura_rgb(np.repeat(cinza[..., None], 3, axis=2), srgb=True)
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
        # material físico (PBR): concreto fosco, sem metal; a luz do céu vem do mapa de ambiente (`_ceu`)
        pr.SetInterpolationToPBR()
        pr.SetMetallic(0.0)
        pr.SetRoughness(0.88)
        if textura is not None:
            pr.SetBaseColorTexture(textura)
            pr.SetNormalTexture(_vtk_textura_normal(cinza))
            pr.SetNormalScale(0.6)
            tg = numpy_to_vtk(np.ascontiguousarray(_tangentes_triplanares(normais)), deep=True)
            tg.SetName("Tangents")
            poly.GetPointData().SetTangents(tg)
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
    sol.SetColor(1.0, 0.96, 0.88)
    sol.SetIntensity(INTENSIDADE_SOL)
    ren.AddLight(sol)
    ren.SetEnvironmentTexture(_ceu(), True)  # o céu inteiro ilumina (IBL); a imagem continua de fundo branco
    ren.SetEnvironmentUp(0.0, 0.0, 1.0)
    ren.SetEnvironmentRight(1.0, 0.0, 0.0)
    ren.UseImageBasedLightingOn()
    ren.UseSphericalHarmonicsOn()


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
        vtkToneMappingPass,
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
        base = ssao
    tom = vtkToneMappingPass()                # faixa dinâmica do sol e do céu levada ao papel (curva fílmica)
    tom.SetToneMappingType(vtkToneMappingPass.GenericFilmic)
    tom.SetGenericFilmicDefaultPresets()
    tom.SetExposure(EXPOSICAO)
    tom.SetDelegatePass(base)
    ren.SetPass(tom)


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
        if estilo.sombras:
            ren.AddActor(_ator_do_chao(prismas, min(p[2] for p in pontos)))
        _luzes(ren, estilo, vista)
        _passos_realistas(ren, estilo, raio_ao=max(0.25, 0.012 * max(u1 - u0, v1 - v0)))
    cam = ren.GetActiveCamera()
    cam.ParallelProjectionOn()
    cam.SetFocalPoint(*centro)
    cam.SetPosition(*(centro[i] + d[i] * raio * 2 for i in range(3)))
    cam.SetViewUp(*cima)
    cam.SetParallelScale((v1 - v0) / 2)
    cam.SetClippingRange(raio * 0.5, raio * 3.5)
    if estilo.estilo == "Realista" and estilo.sombras:
        cam.SetClippingRange(raio * 0.05, raio * 12.0)          # o chão vai longe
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
    if estilo.estilo == "Realista" and estilo.sombras:
        from vtkmodules.util.numpy_support import numpy_to_vtk, vtk_to_numpy
        img = filtro.GetOutput()
        arr = vtk_to_numpy(img.GetPointData().GetScalars()).reshape(-1, 3)
        lw, lh, _ = img.GetDimensions()
        arr = _chao_para_branco(arr.reshape(lh, lw, 3), pv.rgb(estilo.fundo)).reshape(-1, 3)
        img.GetPointData().SetScalars(numpy_to_vtk(np.ascontiguousarray(arr), deep=True))
        escritor.SetInputData(img)
    else:
        escritor.SetInputConnection(filtro.GetOutputPort())
    escritor.Write()
    dados = bytes(memoryview(escritor.GetResult()))
    janela.Finalize()
    del m_px
    return dados


pv.registrar_renderizador(renderizar)
