"""Ray tracing das vistas 3D (Eng. Rodrigo, 30/11/2026: «Seria interessante um Ray tracing»; cartão «Só o ray
tracing»). Sem Qt e sem VTK.

Motor: Mitsuba 3 (BSD-3-Clause, Wenzel Jakob et al., EPFL; dependência drjit, BSD-3-Clause), path tracing com o
integrador `path` (Kajiya, «The Rendering Equation», SIGGRAPH 1986), céu físico com sol `sunsky` (modelo de Hosek e
Wilkie, «An Analytic Model for Full Spectral Sky-Dome Radiance», ACM TOG 31(4), 2012) e material `principled`
(Burley, «Physically-Based Shading at Disney», SIGGRAPH 2012). A variante LLVM (vetorizada) exige a biblioteca do LLVM
na máquina; sem ela usa a escalar, mais lenta.

A imagem sai em passadas (cada uma com a sua semente): a média das passadas é a imagem com o total de amostras, o que
permite mostrar o andamento e cancelar entre uma passada e outra. Depois, exposição automática e o tone mapping ACES na
aproximação de Narkowicz («ACES Filmic Tone Mapping Curve», 2015) e a curva sRGB (IEC 61966-2-1).
Coordenadas em m, Z para cima.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from estructo.geometria.sombra import AZIMUTE_SOL, ELEVACAO_SOL, direcao_sol

LUMINANCIA = np.array([0.2126, 0.7152, 0.0722])     # Rec. 709 / sRGB (ITU-R BT.709-6, item 3.2)
ALVO_EXPOSICAO = 0.30          # luminância mediana da imagem antes da curva (hipótese de aparência, calibrada no exemplo)
TURBIDEZ = 4.0                 # céu claro com um pouco de bruma (Hosek–Wilkie aceita 1 a 10)
RAIO_CHAO = 20000.0            # m: chão até o horizonte (sem ele, abaixo do horizonte o céu do Mitsuba é preto)
REPETICAO_TEXTURA = 2.0        # m: uma repetição da textura de concreto (a mesma das perspectivas, D-595)
PROFUNDIDADE = 8               # rebatimentos da luz


@dataclass(frozen=True)
class Material:
    cor: tuple = (0.42, 0.42, 0.40)        # albedo linear (0 a 1)
    textura: str | None = None             # pasta com cor.jpg, normal.png e rugosidade.png (Poly Haven, CC0)
    rugosidade: float = 0.85
    metalico: float = 0.0
    especular: float = 0.35


CONCRETO = Material()
ACO = Material(cor=(0.56, 0.57, 0.58), rugosidade=0.35, metalico=1.0, especular=0.5)
CHAO = Material(cor=(0.30, 0.30, 0.29), rugosidade=0.95, especular=0.2)


@dataclass
class MalhaRender:
    vertices: np.ndarray                    # (N, 3) m
    triangulos: np.ndarray                  # (M, 3) índices
    material: Material = CONCRETO


@dataclass(frozen=True)
class CameraRender:
    posicao: tuple
    alvo: tuple
    cima: tuple = (0.0, 0.0, 1.0)
    campo_visao: float = 30.0               # graus, vertical (como o do VTK)


@dataclass(frozen=True)
class OpcoesRender:
    largura: int = 1600
    altura: int = 900
    amostras: int = 256                     # por pixel, no total
    passadas: int = 8                       # a imagem sai em tantas passadas (andamento e cancelar)
    azimute_sol: float | None = None        # None = o da sombra do Detalhe BIM (estructo.geometria.sombra)
    elevacao_sol: float | None = None
    turbidez: float = TURBIDEZ
    chao: bool = True
    exposicao: float = 0.0                  # EV somado à exposição automática


# --- geometria ---------------------------------------------------------------------------------------------------
def desdobrar(vertices, triangulos, repeticao: float = REPETICAO_TEXTURA):
    """Malha com os vértices repetidos por triângulo (faces planas), a normal da face e as coordenadas de textura pela
    projeção na caixa (box mapping): cada face usa o plano coordenado mais perpendicular à normal dela (o maior
    componente da normal), u, v = as duas outras coordenadas / repetição. Devolve (vértices, triângulos, uv, normais)."""
    v = np.asarray(vertices, dtype=np.float64).reshape(-1, 3)
    t = np.asarray(triangulos, dtype=np.int64).reshape(-1, 3)
    p = v[t]                                                       # (M, 3, 3)
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    comp = np.linalg.norm(n, axis=1)
    n = n / np.where(comp > 0, comp, 1.0)[:, None]
    eixo = np.abs(n).argmax(axis=1)
    uv = np.empty((len(t), 3, 2))
    for k, (a, b) in enumerate(((1, 2), (0, 2), (0, 1))):         # normal em X: plano YZ; em Y: XZ; em Z: XY
        s = eixo == k
        uv[s] = p[s][:, :, [a, b]] / repeticao
    return (p.reshape(-1, 3), np.arange(3 * len(t), dtype=np.int64).reshape(-1, 3), uv.reshape(-1, 2),
            np.repeat(n, 3, axis=0))


# --- imagem ------------------------------------------------------------------------------------------------------
def aces(x):
    """Curva ACES filmic na aproximação de Narkowicz (2015): (x(2,51x + 0,03)) / (x(2,43x + 0,59) + 0,14), limitada a
    0 a 1."""
    x = np.asarray(x, dtype=np.float64)
    return np.clip((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0)


def srgb(y):
    """Linear → sRGB (IEC 61966-2-1): 12,92·y até 0,0031308; acima, 1,055·y^(1/2,4) − 0,055."""
    y = np.clip(np.asarray(y, dtype=np.float64), 0.0, 1.0)
    return np.where(y <= 0.0031308, 12.92 * y, 1.055 * np.power(y, 1.0 / 2.4) - 0.055)


def revelar(hdr, exposicao: float = 0.0) -> np.ndarray:
    """Imagem HDR linear (H, W, 3) → RGB de 8 bits: exposição automática (luminância mediana em ALVO_EXPOSICAO) vezes
    2^exposicao, ACES e sRGB."""
    h = np.asarray(hdr, dtype=np.float64)[..., :3]
    mediana = float(np.median(h @ LUMINANCIA))
    k = (ALVO_EXPOSICAO / mediana if mediana > 1e-12 else 1.0) * 2.0 ** exposicao
    return np.round(srgb(aces(h * k)) * 255.0).astype(np.uint8)


def textura_clara(pasta, destino, albedo=(0.42, 0.42, 0.40), cor_propria: float = 0.15,
                  contraste: float = 1.0) -> Path:
    """A cor da textura de concreto (marrom, albedo médio ~0,13) clareada para o concreto da estrutura: o relevo em
    tons de cinza na média `albedo` (linear), com `cor_propria` da cor original e o desvio em relação à média vezes
    `contraste` (menor que 1: concreto liso de fôrma, só os poros). Grava `destino` (JPEG) e devolve."""
    from PIL import Image
    im = np.asarray(Image.open(Path(pasta) / "cor.jpg").convert("RGB"), dtype=np.float64) / 255.0
    lin = np.where(im <= 0.04045, im / 12.92, ((im + 0.055) / 1.055) ** 2.4)        # sRGB → linear
    alvo = np.asarray(albedo, dtype=np.float64)
    cinza = lin.mean(axis=2, keepdims=True)
    cinza = cinza.mean() + contraste * (cinza - cinza.mean())
    saida = (1 - cor_propria) * cinza / cinza.mean() * alvo + cor_propria * lin / lin.mean(axis=(0, 1)) * alvo
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.round(srgb(saida) * 255).astype(np.uint8)).save(destino, quality=92)
    return destino


# --- Mitsuba -----------------------------------------------------------------------------------------------------
def variante() -> str:
    """A variante do Mitsuba: a LLVM (vetorizada, todos os núcleos) se a biblioteca do LLVM existir, senão a escalar."""
    import mitsuba as mi
    for v in ("llvm_ad_rgb", "scalar_rgb"):
        try:
            mi.set_variant(v)
            return v
        except Exception:                      # noqa: BLE001 — sem LLVM na máquina
            continue
    raise RuntimeError("Mitsuba sem variante RGB disponível")


def _malha_mi(nome, v, t, uv=None, n=None):
    import mitsuba as mi
    m = mi.Mesh(nome, vertex_count=len(v), face_count=len(t), has_vertex_normals=n is not None,
                has_vertex_texcoords=uv is not None)
    p = mi.traverse(m)
    p["vertex_positions"] = mi.Float(np.ascontiguousarray(v, dtype=np.float32).ravel())
    p["faces"] = mi.UInt32(np.ascontiguousarray(t, dtype=np.uint32).ravel())
    if uv is not None:
        p["vertex_texcoords"] = mi.Float(np.ascontiguousarray(uv, dtype=np.float32).ravel())
    if n is not None:
        p["vertex_normals"] = mi.Float(np.ascontiguousarray(n, dtype=np.float32).ravel())
    p.update()
    return m


def _bsdf(material: Material, cache: Path | None):
    cor = {"type": "rgb", "value": list(material.cor)}
    base = {"type": "principled", "base_color": cor, "roughness": material.rugosidade,
            "metallic": material.metalico, "specular": material.especular}
    if material.textura and cache is not None:
        pasta = Path(material.textura)
        clara = cache / f"{pasta.name}-{'-'.join(f'{c:.3f}' for c in material.cor)}.jpg"
        if not clara.exists():
            textura_clara(pasta, clara, material.cor)
        base["base_color"] = {"type": "bitmap", "filename": str(clara)}
        if (pasta / "rugosidade.png").exists():
            base["roughness"] = {"type": "bitmap", "filename": str(pasta / "rugosidade.png"), "raw": True}
        if (pasta / "normal.png").exists():
            return {"type": "normalmap", "normalmap": {"type": "bitmap", "filename": str(pasta / "normal.png"),
                                                      "raw": True}, "bsdf": base}
    return base


def cena(malhas, camera: CameraRender, opcoes: OpcoesRender = OpcoesRender(), cache=None) -> dict:
    """O dicionário de cena do Mitsuba (já com a variante escolhida)."""
    import mitsuba as mi
    cache = Path(cache) if cache is not None else None
    sol = direcao_sol(AZIMUTE_SOL if opcoes.azimute_sol is None else opcoes.azimute_sol,
                      ELEVACAO_SOL if opcoes.elevacao_sol is None else opcoes.elevacao_sol)
    d = {"type": "scene",
         "integrator": {"type": "path", "max_depth": PROFUNDIDADE},
         "sensor": {"type": "perspective", "fov": float(camera.campo_visao), "fov_axis": "y",
                    "to_world": mi.ScalarTransform4f().look_at(origin=[float(c) for c in camera.posicao],
                                                               target=[float(c) for c in camera.alvo],
                                                               up=[float(c) for c in camera.cima]),
                    "film": {"type": "hdrfilm", "width": int(opcoes.largura), "height": int(opcoes.altura),
                             "rfilter": {"type": "gaussian"}},
                    "sampler": {"type": "independent", "sample_count": 1}},
         # céu: no Mitsuba o «para cima» do sunsky é o +Z do mundo, e a direção do sol vai em coordenadas do mundo
         "ceu": {"type": "sunsky", "sun_direction": [float(c) for c in sol], "turbidity": float(opcoes.turbidez)}}
    z0 = None
    for k, m in enumerate(malhas):
        v, t, uv, n = desdobrar(m.vertices, m.triangulos)
        if not len(t):
            continue
        z0 = float(v[:, 2].min()) if z0 is None else min(z0, float(v[:, 2].min()))
        malha = _malha_mi(f"m{k}", v, t, uv, n)
        malha.set_bsdf(mi.load_dict(_bsdf(m.material, cache)))
        d[f"m{k}"] = malha
    if opcoes.chao and z0 is not None:
        r = RAIO_CHAO
        q = np.array([[-r, -r, z0], [r, -r, z0], [r, r, z0], [-r, r, z0]])
        chao = _malha_mi("chao", q, np.array([[0, 1, 2], [0, 2, 3]]), (q[:, :2] + r) / 4.0,
                         np.tile([0.0, 0.0, 1.0], (4, 1)))
        chao.set_bsdf(mi.load_dict(_bsdf(CHAO, cache)))
        d["chao"] = chao
    return d


def renderizar(malhas, camera: CameraRender, opcoes: OpcoesRender = OpcoesRender(), cache=None, andamento=None,
               cancelado=None):
    """Imagem RGB de 8 bits (H, W, 3), ou None se `cancelado()` ficou verdadeiro entre duas passadas.
    `andamento(feitas, total)` é chamado depois de cada passada."""
    import mitsuba as mi
    variante()
    sc = mi.load_dict(cena(malhas, camera, opcoes, cache))
    total = max(1, int(opcoes.passadas))
    por_passada = max(1, math.ceil(opcoes.amostras / total))
    soma = None
    for k in range(total):
        if cancelado is not None and cancelado():
            return None
        img = np.array(mi.render(sc, spp=por_passada, seed=k), dtype=np.float64)
        soma = img if soma is None else soma + img
        if andamento is not None:
            andamento(k + 1, total)
    return revelar(soma / total, opcoes.exposicao)
