"""Renderizador VTK das perspectivas da folha (G.10, DOC-12). Sem Qt: desenha fora da tela e devolve o PNG.

Registra-se em `estructo.perspectiva` ao ser importado. Dois estilos (`estructo.perspectiva.EstiloPerspectiva`):

- Esquemático: o «Shaded» do AutoCAD da prancha 001 do escritório. Sem luz: cada triângulo na cor da orientação da
  face (`perspectiva.cor_da_face`), arestas finas por cima.
- Realista (pedidos de 26/11/2026 23h22 e 27/11 00h14): material físico (PBR, concreto fosco), sol direcional
  (azimute e altura do estilo) com sombras projetadas (`vtkShadowMapPass`), luz difusa do céu inteiro por mapa de
  ambiente (IBL), oclusão de ambiente em espaço de tela (`vtkSSAOPass`), curva fílmica de exposição
  (`vtkToneMappingPass`), textura procedural de concreto com relevo (mapa de normais) por projeção triplanar (1
  repetição por `TAMANHO_TEXTURA_M`) e a sombra de contato junto à base, sobre o papel branco (`renderizar`).

Projeção paralela, como a referência; a câmera enquadra exatamente a extensão pedida (m no plano da vista), para a
imagem cair na caixa da folha na escala 1:N do documento.
"""
from __future__ import annotations

import io
import math
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

import numpy as np

from estructo import perspectiva as pv
from estructo_ui.vista3d.malha import malha_de_prismas

TAMANHO_TEXTURA_M = 2.4          # m de concreto por repetição da textura (uma chapa de fôrma 1,20 × 2,40 por dois)
LADO_TEXTURA_PX = 1024
LADO_MAXIMO_PX = 8192            # o maior lado da imagem (limite usual de textura das placas)
LARGURA_ARESTA_PX_300DPI = 1.6   # ~0,13 mm no papel a 300 dpi
INTENSIDADE_SOL = 1.9            # PBR: o sol pleno contra o céu difuso
EXPOSICAO = 1.2
LADO_CONTATO_PX = 1400            # a passada do chão (só a sombra de contato) é menor: ela é macia
FOLGA_CONTATO = 0.06              # até 6 % a menos de luz no chão não marca o papel (variação da oclusão)
FORCA_CONTATO = 2.2               # (1 − luz do chão) × isto = quanto escurece o papel junto à base
BORDA_SOMBRA = 0.12             # fração do menor lado da figura em que a sombra do chão se apaga
LIMIAR_VERDE = 10.0              # G − max(R, B) acima disso é chão (o concreto é neutro: fica perto de 0)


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


def _coordenadas_triplanares(vertices: np.ndarray, normais: np.ndarray, tamanho_m: float = TAMANHO_TEXTURA_M) -> np.ndarray:
    """(V, 2): cada vértice (já um por triângulo) projetado no plano dos eixos mais perpendicular à normal da face,
    uma repetição da textura a cada `tamanho_m`."""
    eixo = np.argmax(np.abs(normais), axis=1)
    eixo = np.repeat(eixo, 3)
    u = np.where(eixo == 0, vertices[:, 1], vertices[:, 0])
    v = np.where(eixo == 2, vertices[:, 1], vertices[:, 2])
    return np.column_stack([u, v]) / tamanho_m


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


PASTA_TEXTURAS = Path(__file__).with_name("texturas")
TEXTURAS_FOTO = {                 # nome na tela: (pasta, metros por repetição); ver texturas/LEIA-ME.md
    "Concreto granular": ("concreto_granular", 2.0),
    "Concreto desgastado": ("concreto_desgastado", 2.0),
    "Reboco": ("reboco", 2.0),
}
SATURACAO_FOTO = 0.35             # quanto do matiz da foto fica (a cor do grupo soma o dela)
CLARIDADE_TEXTURA = 225.0          # média da cor depois de normalizada (a cor do grupo é quem dá o tom)


@lru_cache(maxsize=8)
def _mapas_da_textura(nome: str) -> dict:
    """Mapas PBR da textura: `cor` (RGB uint8), `normal` (RGB uint8, espaço tangente), `orm` (oclusão, rugosidade,
    metal) ou None, `tamanho` (m por repetição) e `relevo` (escala do mapa de normais).

    As fotos têm o albedo físico do concreto (escuro, média ~100). A cor é normalizada para a média
    `CLARIDADE_TEXTURA`, guardando as variações e o matiz da foto: o tom final é o da cor do grupo no estilo, que
    continua editável."""
    from PIL import Image
    if nome in TEXTURAS_FOTO:
        pasta, tamanho = TEXTURAS_FOTO[nome]
        d = PASTA_TEXTURAS / pasta
        cor = np.asarray(Image.open(d / "cor.jpg").convert("RGB"), float)
        lum_px = cor @ np.array([0.2126, 0.7152, 0.0722])
        cor = lum_px[..., None] + SATURACAO_FOTO * (cor - lum_px[..., None])     # o matiz da foto, atenuado
        cor = np.clip(np.round(cor * CLARIDADE_TEXTURA / max(lum_px.mean(), 1.0)), 0, 255).astype(np.uint8)
        normal = np.asarray(Image.open(d / "normal.png").convert("RGB"), np.uint8)
        rug = np.asarray(Image.open(d / "rugosidade.png").convert("L"), np.uint8)
        orm = np.dstack([np.full_like(rug, 255), rug, np.zeros_like(rug)])
        # a imagem vem de cima para baixo; a textura do VTK começa embaixo
        return {"cor": cor[::-1].copy(), "normal": normal[::-1].copy(), "orm": orm[::-1].copy(),
                "tamanho": tamanho, "relevo": 1.0}
    cinza = textura_concreto(nome)
    return {"cor": np.repeat(cinza[..., None], 3, axis=2), "normal": _normal_do_relevo(cinza), "orm": None,
            "tamanho": TAMANHO_TEXTURA_M, "relevo": 0.6}


def _normal_do_relevo(altura: np.ndarray) -> np.ndarray:
    """Mapa de normais (espaço tangente) do relevo da textura: poros e juntas afundam, o grão dá aspereza."""
    a = altura.astype(float) / 255.0
    dx = (np.roll(a, -1, 1) - np.roll(a, 1, 1)) * 2.0
    dy = (np.roll(a, -1, 0) - np.roll(a, 1, 0)) * 2.0
    n = np.dstack([-dx, -dy, np.ones_like(a)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return np.round((n * 0.5 + 0.5) * 255).astype(np.uint8)


def _tangentes_triplanares(normais: np.ndarray) -> np.ndarray:
    """(V, 3): a direção de u de `_coordenadas_triplanares` em cada vértice (y nas faces voltadas para x, x nas
    demais), para o mapa de normais."""
    eixo = np.repeat(np.argmax(np.abs(normais), axis=1), 3)
    t = np.zeros((len(eixo), 3))
    t[eixo == 0, 1] = 1.0
    t[eixo != 0, 0] = 1.0
    return t


def _ceu(lado: int = 256, brilho: float = 0.62):
    """Mapa de ambiente equirretangular do céu (sRGB): zênite azul claro, horizonte quase branco, chão
    acinzentado quente. Dá a luz difusa vinda de todo o céu (IBL) no lugar da luz de preenchimento."""
    h, w = lado, 2 * lado
    v = (np.arange(h) + 0.5) / h                           # 0 = zênite, 1 = nadir
    alt = (0.5 - v) * math.pi                               # altura angular
    zen = np.array([0.72, 0.78, 0.88])
    hor = np.array([0.93, 0.94, 0.95])
    chao = np.array([0.52, 0.50, 0.47])
    t = np.clip(np.sin(np.maximum(alt, 0.0)), 0, 1)[:, None] ** 0.6
    cor = np.where((alt >= 0)[:, None], hor * (1 - t) + zen * t, hor * 0.4 + chao * 0.6)
    img = np.repeat(cor[:, None, :], w, axis=1) * brilho
    return _vtk_textura_rgb(np.round(np.clip(img, 0, 1) * 255).astype(np.uint8)[::-1], srgb=True)


def _ator_do_chao(prismas, z: float):
    """Plano do chão sob o edifício, em verde puro: só serve para receber sombra e oclusão; depois da imagem
    pronta vira o papel, com a sombra de contato (`_luz_do_chao`)."""
    from vtkmodules.vtkFiltersSources import vtkPlaneSource
    from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
    pts = np.array(pv.vertices_dos_prismas(prismas))
    x0, y0 = pts[:, 0].min(), pts[:, 1].min()
    x1, y1 = pts[:, 0].max(), pts[:, 1].max()
    folga = max(0.6 * (pts[:, 2].max() - z), 3.0)        # o chão visível em volta da base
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


def _luz_do_chao(rgb: np.ndarray) -> np.ndarray:
    """Fração da luz que chega a cada ponto do chão verde (1 = chão livre; fora do chão também 1). A luz do chão
    livre varia um pouco pela imagem; a referência de cada ponto é o chão mais claro na vizinhança de meia imagem,
    suavizada. Borrada dentro do chão (sombra macia) e apagada perto da borda da figura."""
    from scipy.ndimage import gaussian_filter, maximum_filter
    f = rgb.astype(float)
    luz = f[..., 1] - np.maximum(f[..., 0], f[..., 2])      # quanto de verde sobrou: luz que chegou ao chão
    chao = luz > LIMIAR_VERDE
    if not chao.any():
        return np.ones(luz.shape)
    h, w = luz.shape
    passo = max(1, max(h, w) // 256)                        # a referência num mapa reduzido (rápido)
    hh, ww = -(-h // passo), -(-w // passo)
    reduz = np.zeros((hh * passo, ww * passo))
    reduz[:h, :w] = np.where(chao, luz, 0.0)
    reduz = reduz.reshape(hh, passo, ww, passo).max(axis=(1, 3))
    janela = max(3, int(0.5 * max(hh, ww)))
    ref = gaussian_filter(maximum_filter(reduz, size=janela, mode="nearest"), janela / 4)
    ref = np.repeat(np.repeat(ref, passo, axis=0), passo, axis=1)[:h, :w]
    k = np.where(chao, np.clip(luz / np.maximum(ref, 1.0), 0.0, 1.0), 1.0)
    sigma = max(1.0, 0.003 * max(h, w))
    m = chao.astype(float)
    k = np.where(chao, gaussian_filter(k * m, sigma) / np.maximum(gaussian_filter(m, sigma), 1e-6), 1.0)
    d = BORDA_SOMBRA * min(h, w)
    yy = np.minimum(np.arange(h), np.arange(h)[::-1])[:, None]
    xx = np.minimum(np.arange(w), np.arange(w)[::-1])[None, :]
    perto = np.clip(np.minimum(yy, xx) / max(d, 1.0), 0.0, 1.0)
    return 1.0 - (1.0 - k) * (perto * perto * (3 - 2 * perto))


def _ator_das_faces(prismas, estilo: pv.EstiloPerspectiva):
    """Ator único das faces: um vértice por canto de triângulo (cor e textura por face, sem interpolação)."""
    from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
    from vtkmodules.vtkCommonCore import vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
    from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
    from estructo.geometria.solidos import COR_ACO
    m = malha_de_prismas(prismas)
    normais = _normais(m.pontos, m.triangulos)
    vert = m.pontos[m.triangulos].reshape(-1, 3)
    tipos = [p.tipo for p in prismas]
    realista = estilo.estilo == "Realista"
    if realista:
        por_prisma = np.array([COR_ACO if getattr(p, "cor", None) == COR_ACO else pv.rgb(estilo.cor(p.tipo))        # MET.20b
                               for p in prismas])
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
    mapas = _mapas_da_textura(estilo.textura) if realista and estilo.textura != "Nenhuma" else None
    if mapas is not None:
        tc = numpy_to_vtk(np.ascontiguousarray(_coordenadas_triplanares(vert, normais, mapas["tamanho"])), deep=True)
        tc.SetName("TCoords")
        poly.GetPointData().SetTCoords(tc)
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
        if mapas is not None:
            pr.SetBaseColorTexture(_vtk_textura_rgb(mapas["cor"], srgb=True))
            pr.SetNormalTexture(_vtk_textura_rgb(mapas["normal"], srgb=False))
            pr.SetNormalScale(mapas["relevo"])
            if mapas.get("orm") is not None:
                pr.SetORMTexture(_vtk_textura_rgb(mapas["orm"], srgb=False))
                pr.SetRoughness(1.0)                  # a rugosidade vem do mapa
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


def _cena(prismas, vista: str, estilo: pv.EstiloPerspectiva, largura_px: int, altura_px: int, elevacao: float,
          extensao, fundo, chao: bool, escala_px: float) -> np.ndarray:
    """Renderiza uma vez e devolve a imagem (altura, largura, 3) uint8, de cima para baixo."""
    import vtkmodules.vtkRenderingOpenGL2  # noqa: F401
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkRenderingCore import (
        vtkRenderer,
        vtkRenderWindow,
        vtkWindowToImageFilter,
    )
    d = pv.direcao_da_vista(vista, elevacao)
    direita, cima = pv.base_da_vista(d)
    u0, v0, u1, v1 = extensao
    uc, vc = (u0 + u1) / 2, (v0 + v1) / 2
    centro = tuple(uc * direita[i] + vc * cima[i] for i in range(3))   # o ponto do plano da vista que vai ao meio
    pontos = pv.vertices_dos_prismas(prismas)
    raio = max(math.dist(centro, p) for p in pontos) + 1.0
    ren = vtkRenderer()
    ren.SetBackground(*fundo)
    faces, malha = _ator_das_faces(prismas, estilo)
    ren.AddActor(faces)
    if estilo.arestas:
        ren.AddActor(_ator_das_arestas(malha, estilo, escala_px))
    realista = estilo.estilo == "Realista"
    if realista:
        if chao:
            ren.AddActor(_ator_do_chao(prismas, min(p[2] for p in pontos)))
        _luzes(ren, estilo, vista)
        _passos_realistas(ren, estilo, raio_ao=max(0.25, 0.012 * max(u1 - u0, v1 - v0)))
    cam = ren.GetActiveCamera()
    cam.ParallelProjectionOn()
    cam.SetFocalPoint(*centro)
    cam.SetPosition(*(centro[i] + d[i] * raio * 2 for i in range(3)))
    cam.SetViewUp(*cima)
    cam.SetParallelScale((v1 - v0) / 2)
    cam.SetClippingRange(raio * (0.05 if chao else 0.5), raio * (6.0 if chao else 3.5))
    janela = vtkRenderWindow()
    janela.SetOffScreenRendering(1)
    janela.SetMultiSamples(0 if realista else 8)
    janela.SetSize(int(largura_px), int(altura_px))
    janela.AddRenderer(ren)
    if realista:
        ren.UseFXAAOn()
    janela.Render()
    filtro = vtkWindowToImageFilter()
    filtro.SetInput(janela)
    filtro.SetInputBufferTypeToRGB()
    filtro.ReadFrontBufferOff()
    filtro.Update()
    img = filtro.GetOutput()
    lw, lh, _ = img.GetDimensions()
    arr = vtk_to_numpy(img.GetPointData().GetScalars()).reshape(lh, lw, 3)[::-1].copy()
    janela.Finalize()
    return arr


LARGURA_ARESTA_TRIMBLE_PAPEL = 2.0     # px a 300 dpi: as arestas da tela (1,5 px a ~96 dpi) ficariam finas demais


def _cena_trimble(prismas, vista: str, estilo: pv.EstiloPerspectiva, largura_px: int, altura_px: int,
                  elevacao: float, extensao, fundo, escala_px: float) -> np.ndarray:
    """O estilo «Trimble» (pedido de 28/11/2026): o renderer da vista 3D da tela (`RendererVTK`, aparência do Trimble
    Connect: concreto único, luz presa à câmera, brilho rasante, arestas da cor da face escurecida), fora da tela, com
    a mesma câmera paralela das outras perspectivas e o fundo do papel."""
    import vtkmodules.vtkRenderingOpenGL2  # noqa: F401
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkRenderingCore import vtkRenderWindow, vtkWindowToImageFilter

    from estructo_ui.vista3d.renderer_vtk import RendererVTK
    janela = vtkRenderWindow()
    janela.SetOffScreenRendering(1)
    janela.SetMultiSamples(8)
    janela.SetSize(int(largura_px), int(altura_px))
    r = RendererVTK(janela, ssao=False)
    r.ren.SetBackground(*fundo)
    r.ren.GradientBackgroundOff()
    for p in prismas:
        r.adicionar(p)
    d = pv.direcao_da_vista(vista, elevacao)
    direita, cima = pv.base_da_vista(d)
    u0, v0, u1, v1 = extensao
    uc, vc = (u0 + u1) / 2, (v0 + v1) / 2
    centro = tuple(uc * direita[i] + vc * cima[i] for i in range(3))
    raio = max(math.dist(centro, q) for q in pv.vertices_dos_prismas(prismas)) + 1.0
    cam = r.ren.GetActiveCamera()
    cam.ParallelProjectionOn()
    cam.SetFocalPoint(*centro)
    cam.SetPosition(*(centro[i] + d[i] * raio * 2 for i in range(3)))
    cam.SetViewUp(*cima)
    cam.SetParallelScale((v1 - v0) / 2)
    r.atualizar()
    for lote in r.lotes.values():
        if lote.linhas is None:
            continue
        if not estilo.arestas:
            lote.linhas.VisibilityOff()
        else:
            pr = lote.linhas.GetProperty()
            pr.SetLineWidth(pr.GetLineWidth() / 1.5 * LARGURA_ARESTA_TRIMBLE_PAPEL * escala_px)
    cam.SetClippingRange(raio * 0.5, raio * 3.5)
    janela.Render()
    filtro = vtkWindowToImageFilter()
    filtro.SetInput(janela)
    filtro.SetInputBufferTypeToRGB()
    filtro.ReadFrontBufferOff()
    filtro.Update()
    img = filtro.GetOutput()
    lw, lh, _ = img.GetDimensions()
    arr = vtk_to_numpy(img.GetPointData().GetScalars()).reshape(lh, lw, 3)[::-1].copy()
    janela.Finalize()
    return arr


def _alfa_do_fundo(rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """O edifício renderizado sobre fundo magenta (o concreto é neutro): a fração de fundo de cada pixel, com as
    bordas suavizadas pelo FXAA, e a cor observada do fundo (depois da curva fílmica)."""
    f = rgb.astype(float)
    m = np.minimum(f[..., 0], f[..., 2]) - f[..., 1]          # magenta: R e B altos, G baixo
    puro = m >= np.percentile(m, 99.5) - 2
    cor_fundo = np.median(f[puro], axis=0)
    alfa = np.clip(m / max(min(cor_fundo[0], cor_fundo[2]) - cor_fundo[1], 1.0), 0.0, 1.0)
    return alfa, cor_fundo


def renderizar(prismas, vista: str, estilo: pv.EstiloPerspectiva, largura_px: int, altura_px: int,
               elevacao: float = pv.ELEVACAO_ISOMETRICA, extensao=None) -> bytes:
    """PNG (RGB) da perspectiva: `extensao` = (umin, vmin, umax, vmax) em m no plano da vista (None = a dos prismas),
    enquadrada exatamente em largura_px × altura_px (a razão deve ser a mesma; a altura manda).

    Realista com sombras: duas passadas. A do edifício, sozinho (o mapa de sombras cobre só o edifício: sombras
    nítidas, sem serrilhado), sobre fundo magenta; e a do chão, menor, sem sombra do sol, só com a oclusão de ambiente
    (a sombra de contato junto à base). O fundo da primeira vira o papel com a sombra de contato da segunda (pedido
    de 27/11/2026 00h28: sem a sombra projetada no chão)."""
    from PIL import Image
    if not prismas:
        raise ValueError("perspectiva sem elementos")
    fator = max(largura_px, altura_px) / LADO_MAXIMO_PX
    if fator > 1.0:                         # a imagem maior que a placa: renderiza menor (a folha estica)
        largura_px, altura_px = max(1, int(largura_px / fator)), max(1, int(altura_px / fator))
    if extensao is None:
        extensao = pv.extensao_projetada(pv.vertices_dos_prismas(prismas), vista, elevacao)
    escala_px = estilo.dpi / 300.0 if fator <= 1.0 else estilo.dpi / 300.0 / fator
    papel = pv.rgb(estilo.fundo)
    if estilo.estilo == "Ray tracing":
        return _ray_tracing(prismas, vista, estilo, largura_px, altura_px, elevacao, extensao)
    contato = estilo.estilo == "Realista" and estilo.sombras
    if estilo.estilo == "Trimble":
        arr = _cena_trimble(prismas, vista, estilo, largura_px, altura_px, elevacao, extensao, papel, escala_px)
    elif not contato:
        arr = _cena(prismas, vista, estilo, largura_px, altura_px, elevacao, extensao, papel, False, escala_px)
    else:
        arr = _cena(prismas, vista, estilo, largura_px, altura_px, elevacao, extensao, (1.0, 0.0, 1.0), False,
                    escala_px)
        alfa, cor_fundo = _alfa_do_fundo(arr)
        red = max(1, round(max(largura_px, altura_px) / LADO_CONTATO_PX))
        lw, lh = max(1, largura_px // red), max(1, altura_px // red)
        sem_sol = replace(estilo, sombras=False, oclusao=True, textura="Nenhuma", arestas=False)
        chao = _cena(prismas, vista, sem_sol, lw, lh, elevacao, extensao, (1.0, 1.0, 1.0), True, escala_px)
        k = _luz_do_chao(chao)
        k = np.asarray(Image.fromarray(np.round(k * 255).astype(np.uint8)).resize((largura_px, altura_px),
                                                                                   Image.BILINEAR)) / 255.0
        sombra = np.array([150.0, 156.0, 168.0])
        escurece = np.clip((1.0 - k - FOLGA_CONTATO) * FORCA_CONTATO, 0.0, 1.0)[..., None]
        papel_px = np.array(papel) * 255 * (1 - escurece) + sombra * escurece
        # pixel = (1 − α)·edifício + α·fundo  →  troca o fundo pelo papel com a sombra de contato
        arr = arr.astype(float) - alfa[..., None] * cor_fundo + alfa[..., None] * papel_px
        arr = np.clip(np.round(arr), 0, 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, "PNG")
    return buf.getvalue()


# Ray tracing na folha (08/12/2026): o maior lado da imagem; a folha estica a imagem até a caixa da figura. No
# processador, 1 600 px × 128 amostras levam ~30 s por quina (a 300 dpi a figura de uma folha A1 passaria de 3 000 px)
LADO_MAXIMO_RAYTRACING_PX = 1600
FOLGA_RAYTRACING = 0.02          # fração da caixa a mais em volta (o contorno das arestas não encosta na borda)


def _ray_tracing(prismas, vista, estilo, largura_px, altura_px, elevacao, extensao) -> bytes:
    """PNG do render físico (Mitsuba, preset do estilo) em projeção paralela, enquadrado na `extensao` como as outras
    perspectivas: a câmera olha o centro da caixa da vista pela direção da quina, com «cima» = o z do modelo no plano."""
    from PIL import Image

    from estructo.render import raytracing as rt
    from estructo_ui.vista3d.renderizar import malhas_dos_prismas
    fator = max(largura_px, altura_px) / LADO_MAXIMO_RAYTRACING_PX
    if fator > 1.0:
        largura_px, altura_px = max(1, round(largura_px / fator)), max(1, round(altura_px / fator))
    d = np.asarray(pv.direcao_da_vista(vista, elevacao), float)
    direita, cima = (np.asarray(v, float) for v in pv.base_da_vista(tuple(d)))
    pts = np.asarray(pv.vertices_dos_prismas(prismas), float)
    prof = pts @ d
    u0, v0, u1, v1 = extensao
    centro = (u0 + u1) / 2 * direita + (v0 + v1) / 2 * cima + (prof.min() + prof.max()) / 2 * d
    distancia = float(prof.max() - prof.min()) + 50.0
    # a folga em volta, com a imagem maior na mesma proporção, e depois recortada de volta à caixa
    k = 1.0 + 2.0 * FOLGA_RAYTRACING
    lf, af = round(largura_px * k), round(altura_px * k)
    cam = rt.CameraRender(posicao=tuple(centro + distancia * d), alvo=tuple(centro), cima=tuple(cima),
                          meia_largura_paralela=(u1 - u0) / 2 * lf / largura_px)
    op = rt.OpcoesRender(largura=lf, altura=af, amostras=int(estilo.amostras_raytracing), passadas=1,
                         preset=estilo.preset_raytracing)
    img = np.asarray(rt.renderizar(malhas_dos_prismas(prismas), cam, op))
    if img.shape[-1] == 4:                      # fundo transparente: o papel
        a = img[..., 3:4].astype(float) / 255.0
        img = np.round(img[..., :3] * a + np.array(pv.rgb(estilo.fundo)) * 255 * (1 - a)).astype(np.uint8)
    x0, y0 = (lf - largura_px) // 2, (af - altura_px) // 2
    img = img[y0:y0 + altura_px, x0:x0 + largura_px]
    buf = io.BytesIO()
    Image.fromarray(np.ascontiguousarray(img)).save(buf, "PNG")
    return buf.getvalue()


pv.registrar_renderizador(renderizar)
