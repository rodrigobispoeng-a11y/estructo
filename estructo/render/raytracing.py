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


PASTA_TEXTURAS = Path(__file__).resolve().parents[2] / "estructo_ui" / "vista3d" / "texturas"


@dataclass(frozen=True)
class Material:
    cor: tuple = (0.42, 0.42, 0.40)        # albedo linear (0 a 1); com textura, a média dela
    textura: str | None = None             # pasta com cor.jpg, normal.png e rugosidade.png (Poly Haven, CC0)
    rugosidade: float = 0.85
    metalico: float = 0.0
    especular: float = 0.35
    contraste: float = 1.0                 # relevo da textura (menor que 1: concreto liso de fôrma, só os poros)
    cor_propria: float = 0.15              # quanto da cor original da textura fica
    relevo: bool = True                    # usa o mapa de normais da textura
    repeticao: float = REPETICAO_TEXTURA   # m
    rugosidade_textura: bool = True        # rugosidade pela textura (senão o valor fixo)
    opacidade: float = 1.0                 # menor que 1: translúcido (concreto dos Ferros em 3D)


CONCRETO = Material()
ACO = Material(cor=(0.56, 0.57, 0.58), rugosidade=0.35, metalico=1.0, especular=0.5)
CHAO = Material(cor=(0.30, 0.30, 0.29), rugosidade=0.95, especular=0.2)
PAPEIS = ("concreto", "piso", "aco")       # papel de cada malha: o preset escolhe o material


@dataclass(frozen=True)
class Preset:
    """Um jeito de renderizar: luz, fundo, materiais e exposição."""
    rotulo: str
    luz: str                               # "sol" (céu físico) | "encoberto" | "estudio" (painel) | "sol_camera"
    fundo: str                             # "branco" | "preto" | "degrade_escuro" | "ceu" (o próprio céu, branco)
    concreto: Material
    piso: Material | None = None           # laje vista por cima no térreo (interno); None = o concreto
    chao: Material | None = None           # None = sem chão (edifício solto no fundo)
    exposicao: tuple = ("alto", 1.8)       # ("alto", x): o 90º percentil do edifício em x; ("fixa", ev)
    folga_chao: float = 0.0                # m abaixo da cota mais baixa
    ceu: tuple = (1.0, 1.0, 1.0)           # radiância do céu uniforme (encoberto, estúdio e sol_camera)
    sol: tuple = (0.0, 50.0, 3.0)          # luz principal presa à câmera: (azimute relativo, elevação, intensidade)
    cor_sol: tuple = (1.0, 0.95, 0.86)     # cor da luz principal (multiplica a intensidade)


LUZ_ENCOBERTO = (1.0, 1.0, 1.0)             # radiância do céu encoberto (o fundo estoura em branco na exposição fixa)
LUZ_PREENCHIMENTO = (0.22, 0.30, 0.42)      # estúdio: céu frio de todas as direções (painel macio)
FUNDO_ESCURO = (0.06, 0.46)                 # degradê do canto de cima à esquerda ao de baixo à direita (cinza 0 a 1)


def _textura(nome):
    return str(PASTA_TEXTURAS / nome)


# Presets pedidos pelo Eng. Rodrigo em 30/11/2026, cada um pela imagem de referência que ele mandou
PRESETS = {
    # externo ao sol, fundo branco (pedido «deixe o fundo branco», com o concreto PBR)
    "externo_sol": Preset("Externo ao sol, fundo branco", "sol", "branco",
                          Material(cor=(0.42, 0.42, 0.40), textura=_textura("concreto_granular")),
                          chao=Material(cor=(0.80, 0.80, 0.80), rugosidade=0.95, especular=0.2),
                          exposicao=("alto", 1.8)),
    # interno de céu encoberto (referência do térreo de concreto aparente com piso polido e fundo estourado)
    "interno_branco": Preset("Interno, estúdio branco", "encoberto", "ceu",
                             Material(cor=(0.46, 0.47, 0.48), textura=_textura("concreto_granular"), contraste=0.35,
                                      cor_propria=0.0, relevo=False, repeticao=3.0, rugosidade_textura=False),
                             piso=Material(cor=(0.40, 0.41, 0.42), textura=_textura("concreto_desgastado"),
                                           contraste=0.6, cor_propria=0.0, relevo=False, repeticao=3.0, rugosidade=0.22,
                                           especular=0.6, rugosidade_textura=False),
                             chao=Material(cor=(0.85, 0.85, 0.85), rugosidade=1.0, especular=0.0),
                             exposicao=("fixa", 0.35), folga_chao=0.02, ceu=LUZ_ENCOBERTO),
    # externo com fundo escuro em degradê (referência TRADE CENTER): concreto bege, sol quente pela esquerda e céu frio
    # que deixa a face na sombra azul-acinzentada e o interior escuro; sem chão. (O painel de estúdio macio da 1ª
    # versão deixava tudo igual; a comparação em 4 ângulos pediu a sombra nítida do sol.)
    "externo_escuro": Preset("Externo, fundo escuro", "sol_camera", "degrade_escuro",
                             Material(cor=(0.74, 0.66, 0.56), rugosidade=0.6, especular=0.4),
                             exposicao=("fixa", -0.6), ceu=(0.12, 0.16, 0.26), sol=(-60.0, 45.0, 3.5),
                             cor_sol=(1.0, 0.86, 0.70)),
    # externo de fundo branco (referência Enscape em modo branco): concreto quase branco, sol quente de lado e céu
    # azul forte, que deixa as sombras e os vãos azulados; sem chão
    "externo_branco": Preset("Externo, fundo branco", "sol_camera", "branco",
                             Material(cor=(0.72, 0.72, 0.73), rugosidade=0.55, especular=0.35),
                             exposicao=("fixa", -0.2), ceu=(0.16, 0.19, 0.34), sol=(40.0, 55.0, 4.5)),
    # externo de fundo preto (referência de maquete cinza): concreto cinza neutro, sol branco forte pela esquerda e
    # sombras azul-ardósia; sem chão
    "externo_preto": Preset("Externo, fundo preto", "sol_camera", "preto",
                            Material(cor=(0.52, 0.53, 0.50), rugosidade=0.6, especular=0.35),
                            exposicao=("fixa", -1.2), ceu=(0.24, 0.27, 0.34), sol=(-60.0, 50.0, 4.0)),
}
PRESET_PADRAO = "externo_sol"


@dataclass
class MalhaRender:
    vertices: np.ndarray                    # (N, 3) m
    triangulos: np.ndarray                  # (M, 3) índices
    material: Material | None = None        # None = o do preset pelo papel
    papel: str = "concreto"                 # concreto | piso | aco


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
    preset: str = PRESET_PADRAO
    azimute_sol: float | None = None        # None = o da sombra do Detalhe BIM (estructo.geometria.sombra)
    elevacao_sol: float | None = None
    turbidez: float = TURBIDEZ
    superamostragem: int = 1                # renderiza em k× a resolução e reduz (nitidez sem serrilhado)
    exposicao: float = 0.0                  # EV somado ao do preset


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


def fundo(tipo: str, altura: int, largura: int) -> np.ndarray | None:
    """O fundo (H, W, 3) em sRGB de 0 a 1 por trás do edifício; None = sem fundo (o próprio céu da cena aparece).
    degrade_escuro: cinza de FUNDO_ESCURO[0] no canto de cima à esquerda a FUNDO_ESCURO[1] no de baixo à direita,
    g = (x + y) / 2 com x, y em 0 a 1 pelo maior lado, valor = a + (b − a)·g^1,3 (aparência da referência)."""
    if tipo == "ceu":
        return None
    if tipo == "branco":
        return np.ones((altura, largura, 3))
    if tipo == "preto":
        return np.zeros((altura, largura, 3))
    if tipo == "degrade_escuro":
        a, b = FUNDO_ESCURO
        yy, xx = np.mgrid[0:altura, 0:largura] / float(max(altura, largura))
        g = np.clip(0.5 * (xx + yy), 0.0, 1.0)
        return (a + (b - a) * g ** 1.3)[..., None] * np.ones(3)
    raise ValueError(f"fundo desconhecido: {tipo}")


def revelar_preset(hdr, preset: "Preset", exposicao: float = 0.0) -> np.ndarray:
    """HDR RGBA (H, W, 4) do filme do Mitsuba → RGB de 8 bits pelo preset: exposição («fixa»: 2^ev; «alto»: o 90º
    percentil da luminância do edifício vai a x), ACES, sRGB e o edifício sobre o fundo do preset pela cobertura
    (canal alfa; composição «over» de Porter e Duff, SIGGRAPH 1984)."""
    h = np.asarray(hdr, dtype=np.float64)
    rgb = h[..., :3]
    alfa = np.clip(h[..., 3:4], 0.0, 1.0) if h.shape[-1] > 3 else np.ones(rgb.shape[:2] + (1,))
    modo, valor = preset.exposicao
    if modo == "fixa":
        k = 2.0 ** valor
    elif modo == "alto":
        lum = rgb @ LUMINANCIA
        cobre = lum[alfa[..., 0] > 0.5]
        ref = float(np.percentile(cobre, 90)) if cobre.size else 0.0
        k = valor / ref if ref > 1e-12 else 1.0
    else:
        raise ValueError(f"exposição desconhecida: {modo}")
    # o Mitsuba guarda a cor já multiplicada pela cobertura: dividir antes da curva, que não é linear
    cor = rgb / np.where(alfa > 1e-6, alfa, 1.0)
    s = srgb(aces(cor * k * 2.0 ** exposicao))
    f = fundo(preset.fundo, *rgb.shape[:2])
    if f is not None:
        s = s * alfa + f * (1.0 - alfa)
    return np.round(np.clip(s, 0.0, 1.0) * 255.0).astype(np.uint8)


def reduzir(img: np.ndarray, fator: int) -> np.ndarray:
    """Superamostragem: reduz a imagem renderizada em `fator`× pelo filtro de Lanczos (a = 3) e devolve a nitidez da
    redução com a máscara de desfoque (unsharp mask: raio 1 px, 60 %, limiar 2)."""
    if fator <= 1:
        return img
    from PIL import Image, ImageFilter
    im = Image.fromarray(img)
    im = im.resize((max(1, im.width // fator), max(1, im.height // fator)), Image.LANCZOS)
    return np.asarray(im.filter(ImageFilter.UnsharpMask(radius=1.0, percent=60, threshold=2)))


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


def _bsdf(material: Material, cache: Path):
    """O material principled; com textura, a cor clareada (textura_clara) e, se pedido, a rugosidade e o relevo.
    Translúcido (opacidade < 1): a máscara de opacidade do Mitsuba (`mask`), que deixa passar 1 − opacidade da luz."""
    b = _bsdf_opaco(material, cache)
    if material.opacidade < 1.0:
        return {"type": "mask", "opacity": {"type": "rgb", "value": [float(material.opacidade)] * 3}, "material": b}
    return b


def _bsdf_opaco(material: Material, cache: Path):
    base = {"type": "principled", "base_color": {"type": "rgb", "value": list(material.cor)},
            "roughness": material.rugosidade, "metallic": material.metalico, "specular": material.especular}
    if not material.textura:
        return base
    pasta = Path(material.textura)
    if not (pasta / "cor.jpg").exists():
        return base
    chave = "-".join(f"{c:.3f}" for c in (*material.cor, material.cor_propria, material.contraste))
    clara = cache / f"{pasta.name}-{chave}.jpg"
    if not clara.exists():
        textura_clara(pasta, clara, material.cor, material.cor_propria, material.contraste)
    base["base_color"] = {"type": "bitmap", "filename": str(clara)}
    if material.rugosidade_textura and (pasta / "rugosidade.png").exists():
        base["roughness"] = {"type": "bitmap", "filename": str(pasta / "rugosidade.png"), "raw": True}
    if material.relevo and (pasta / "normal.png").exists():
        return {"type": "normalmap", "normalmap": {"type": "bitmap", "filename": str(pasta / "normal.png"),
                                                  "raw": True}, "bsdf": base}
    return base


def direcao_relativa(camera: CameraRender, azimute_relativo: float, elevacao: float) -> np.ndarray:
    """Vetor unitário para a luz, com o azimute medido a partir da direção do alvo para a câmera (graus, anti-horário
    visto de cima; 0 = luz atrás do observador, ±90 = de lado) e a elevação sobre o horizontal. Luz presa à câmera, como
    num estúdio: o edifício fica com a mesma aparência de qualquer ângulo."""
    d = np.asarray(camera.posicao, dtype=np.float64) - np.asarray(camera.alvo, dtype=np.float64)
    az = math.degrees(math.atan2(d[1], d[0])) + azimute_relativo
    a, e = math.radians(az), math.radians(elevacao)
    return np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])


def preset(nome: str) -> Preset:
    try:
        return PRESETS[nome]
    except KeyError:
        raise ValueError(f"preset desconhecido: {nome}") from None


def cena(malhas, camera: CameraRender, opcoes: OpcoesRender = OpcoesRender(), cache=None) -> dict:
    """O dicionário de cena do Mitsuba (já com a variante escolhida), com a luz, os materiais e o chão do preset."""
    import mitsuba as mi
    import tempfile
    pr = preset(opcoes.preset)
    cache = Path(cache) if cache is not None else Path(tempfile.gettempdir()) / "estructo-render"
    k = max(1, int(opcoes.superamostragem))
    d = {"type": "scene",
         "integrator": {"type": "path", "max_depth": PROFUNDIDADE, "hide_emitters": pr.fundo != "ceu"},
         "sensor": {"type": "perspective", "fov": float(camera.campo_visao), "fov_axis": "y",
                    "to_world": mi.ScalarTransform4f().look_at(origin=[float(c) for c in camera.posicao],
                                                               target=[float(c) for c in camera.alvo],
                                                               up=[float(c) for c in camera.cima]),
                    "film": {"type": "hdrfilm", "width": k * int(opcoes.largura), "height": k * int(opcoes.altura),
                             "rfilter": {"type": "tent"}, "pixel_format": "rgba"},
                    "sampler": {"type": "independent", "sample_count": 1}}}
    lo = hi = None
    for i, m in enumerate(malhas):
        mat = m.material or (pr.piso if m.papel == "piso" and pr.piso else
                             ACO if m.papel == "aco" else pr.concreto)
        v, t, uv, n = desdobrar(m.vertices, m.triangulos, mat.repeticao)
        if not len(t):
            continue
        lo = v.min(axis=0) if lo is None else np.minimum(lo, v.min(axis=0))
        hi = v.max(axis=0) if hi is None else np.maximum(hi, v.max(axis=0))
        malha = _malha_mi(f"m{i}", v, t, uv, n)
        malha.set_bsdf(mi.load_dict(_bsdf(mat, cache)))
        d[f"m{i}"] = malha
    if pr.luz == "sol":
        # céu físico: o «para cima» do sunsky é o +Z do mundo e a direção do sol vai em coordenadas do mundo
        sol = direcao_sol(AZIMUTE_SOL if opcoes.azimute_sol is None else opcoes.azimute_sol,
                          ELEVACAO_SOL if opcoes.elevacao_sol is None else opcoes.elevacao_sol)
        d["ceu"] = {"type": "sunsky", "sun_direction": [float(c) for c in sol], "turbidity": float(opcoes.turbidez)}
    elif pr.luz == "encoberto":
        d["ceu"] = {"type": "constant", "radiance": {"type": "rgb", "value": list(pr.ceu)}}
    elif pr.luz == "sol_camera":
        # sol direcional (irradiância constante, raios paralelos) preso à câmera + céu uniforme frio que azula a sombra
        az, el, e = pr.sol
        s = direcao_relativa(camera, az, el)
        cor = pr.cor_sol
        d["sol"] = {"type": "directional", "direction": [float(-c) for c in s],
                    "irradiance": {"type": "rgb", "value": [e * c for c in cor]}}
        d["ceu"] = {"type": "constant", "radiance": {"type": "rgb", "value": list(pr.ceu)}}
    elif pr.luz == "estudio":
        # painel retangular grande (luz principal macia) preso à câmera + céu uniforme frio de preenchimento
        d["ceu"] = {"type": "constant", "radiance": {"type": "rgb", "value": list(pr.ceu)}}
        if lo is not None:
            ctr, dg = (lo + hi) / 2.0, float(np.linalg.norm(hi - lo))
            az, el, e = pr.sol
            kp = ctr + 2.2 * dg * direcao_relativa(camera, az, el)
            d["chave"] = {"type": "rectangle",
                          "to_world": mi.ScalarTransform4f().look_at(origin=[float(c) for c in kp],
                                                                     target=[float(c) for c in ctr], up=[0, 0, 1])
                          @ mi.ScalarTransform4f().scale([0.9 * dg, 0.9 * dg, 1.0]),
                          "emitter": {"type": "area", "radiance": {"type": "rgb", "value": [e * c for c in pr.cor_sol]}}}
    else:
        raise ValueError(f"luz desconhecida: {pr.luz}")
    if pr.chao is not None and lo is not None:
        r, z0 = RAIO_CHAO, float(lo[2]) - pr.folga_chao
        q = np.array([[-r, -r, z0], [r, -r, z0], [r, r, z0], [-r, r, z0]])
        chao = _malha_mi("chao", q, np.array([[0, 1, 2], [0, 2, 3]]), (q[:, :2] + r) / pr.chao.repeticao,
                         np.tile([0.0, 0.0, 1.0], (4, 1)))
        chao.set_bsdf(mi.load_dict(_bsdf(pr.chao, cache)))
        d["chao"] = chao
    return d


def renderizar(malhas, camera: CameraRender, opcoes: OpcoesRender = OpcoesRender(), cache=None, andamento=None,
               cancelado=None, hdr: bool = False):
    """Imagem RGB de 8 bits (H, W, 3), ou None se `cancelado()` ficou verdadeiro entre duas passadas.
    `andamento(feitas, total)` é chamado depois de cada passada. Com `hdr`, devolve a imagem linear RGBA do filme
    (antes da exposição, da curva e do fundo), na resolução renderizada."""
    import mitsuba as mi
    variante()
    pr = preset(opcoes.preset)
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
    if hdr:
        return soma / total
    return reduzir(revelar_preset(soma / total, pr, opcoes.exposicao), max(1, int(opcoes.superamostragem)))
