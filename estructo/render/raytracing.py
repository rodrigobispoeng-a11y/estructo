"""Ray tracing das vistas 3D (Eng. Rodrigo, 30/11/2026: «Seria interessante um Ray tracing»; cartão «Só o ray
tracing»). Sem Qt e sem VTK.

Motor: Mitsuba 3 (BSD-3-Clause, Wenzel Jakob et al., EPFL; dependência drjit, BSD-3-Clause), path tracing com o
integrador `path` (Kajiya, «The Rendering Equation», SIGGRAPH 1986), céu físico com sol `sunsky` (modelo de Hosek e
Wilkie, «An Analytic Model for Full Spectral Sky-Dome Radiance», ACM TOG 31(4), 2012) e material `principled`
(Burley, «Physically-Based Shading at Disney», SIGGRAPH 2012). Com placa NVIDIA, a variante CUDA (OptiX) e o removedor de
ruído do OptiX; sem ela, a LLVM (vetorizada), que exige a biblioteca do LLVM na máquina; sem LLVM, a escalar, mais lenta.

A imagem sai em passadas (cada uma com a sua semente): a média das passadas é a imagem com o total de amostras, o que
permite mostrar o andamento e cancelar entre uma passada e outra. Depois, exposição automática e o tone mapping ACES na
aproximação de Narkowicz («ACES Filmic Tone Mapping Curve», 2015) e a curva sRGB (IEC 61966-2-1).
Coordenadas em m, Z para cima.
"""
from __future__ import annotations

import math
import os
import sys
import time
from dataclasses import dataclass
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
    relevo: bool = True                    # usa o mapa de normais da textura (bump)
    forca_relevo: float = 1.0              # profundidade do relevo: < 1 mais raso, > 1 mais fundo
    repeticao: float = REPETICAO_TEXTURA   # m
    rugosidade_textura: bool = True        # rugosidade pela textura (senão o valor fixo)
    opacidade: float = 1.0                 # menor que 1: translúcido (concreto dos Ferros em 3D)


CONCRETO = Material()
ACO = Material(cor=(0.56, 0.57, 0.58), rugosidade=0.35, metalico=1.0, especular=0.5)
# estrutura metálica: pintura cinza neutra. O metal puro reflete o céu do preset e a peça sai azul; sem `metalico`, o preset
# «armaduras» não põe nela a textura das barras
ACO_PINTADO = Material(cor=(0.26, 0.26, 0.255), rugosidade=0.45, especular=0.5)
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
    tamanho_sol: float = 0.0               # 0 = sol (raios paralelos, sombra dura); > 0 = luz de área de meio lado
                                           # tamanho × diagonal do edifício (sombra macia)
    halo: float = 0.0                      # força do halo de brilho (bloom) em volta das partes claras (0 = sem)
    contorno: float = 0.0                  # força do contorno das arestas, estilo esboço (0 = sem)
    extras: tuple = ()                     # luzes de área a mais, presas à câmera: (azimute relativo, elevação,
                                           # irradiância, cor, tamanho)
    # preset «Armaduras» (10/12/2026): material único das barras e o concreto com textura também nas peças
    # translúcidas (os Ferros em 3D mandam a cor de cada barra e o concreto translúcido com material próprio)
    aco: Material | None = None
    concreto_nas_pecas: bool = False
    fator_opacidade_concreto: float = 1.0  # multiplica a opacidade do concreto translúcido (Armaduras: mais transparente)
    trecho_exposto: bool = False           # Armaduras: um trecho da peça sem concreto, com o aço exposto


LUZ_ENCOBERTO = (1.0, 1.0, 1.0)             # radiância do céu encoberto (o fundo estoura em branco na exposição fixa)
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
    # (01/12, Eng. Rodrigo: «superfície mais rugosa e com menos brilho»: concreto com o relevo dos poros e mais
    # contraste; piso fosco, sem o espelhamento polido; mapa de relevo (bump) de concreto novo, sem polir)
    "interno_branco": Preset("Interno, estúdio branco", "encoberto", "ceu",
                             Material(cor=(0.46, 0.47, 0.48), textura=_textura("concreto_granular"), contraste=0.6,
                                      cor_propria=0.0, relevo=True, forca_relevo=1.0, repeticao=3.0,
                                      rugosidade=0.95, especular=0.25, rugosidade_textura=False),
                             piso=Material(cor=(0.40, 0.41, 0.42), textura=_textura("concreto_desgastado"),
                                           contraste=0.8, cor_propria=0.0, relevo=True, forca_relevo=0.8, repeticao=3.0,
                                           rugosidade=0.6,
                                           especular=0.3, rugosidade_textura=False),
                             chao=Material(cor=(0.85, 0.85, 0.85), rugosidade=1.0, especular=0.0),
                             exposicao=("fixa", 0.35), folga_chao=0.02, ceu=LUZ_ENCOBERTO),
    # externo com fundo escuro em degradê (referência TRADE CENTER): concreto bege; luz principal quente de área (sombra
    # macia) pela esquerda, preenchimento frio do lado oposto, luz de recorte alta por trás e rebatimento quente baixo
    # (Eng. Rodrigo, 01/12: «sombras mais suaves ... fontes de luz vindo de diferentes direções»); céu frio fraco
    "externo_escuro": Preset("Externo, fundo escuro", "estudio", "degrade_escuro",
                             Material(cor=(0.74, 0.66, 0.56), rugosidade=0.6, especular=0.4),
                             exposicao=("fixa", -0.6), ceu=(0.09, 0.12, 0.18), sol=(-60.0, 45.0, 3.5),
                             cor_sol=(1.0, 0.86, 0.70), tamanho_sol=0.15,
                             extras=((120.0, 20.0, 1.6, (0.75, 0.85, 1.0), 0.5),     # preenchimento frio
                                     (170.0, 55.0, 1.0, (1.0, 0.97, 0.92), 0.3),     # recorte por trás
                                     (-150.0, 10.0, 0.5, (1.0, 0.86, 0.70), 0.5))),  # rebatimento quente
    # externo de fundo branco (referência Enscape em modo branco): concreto quase branco, sol de fim de tarde (golden
    # hour, dourado, mais baixo) como luz de área de sombra macia, céu azul forte que deixa as sombras e os vãos
    # azulados, halo de brilho nas partes claras e contorno das arestas estilo esboço (Eng. Rodrigo, 01/12); sem chão
    "externo_branco": Preset("Externo, fundo branco", "sol_camera", "branco",
                             Material(cor=(0.72, 0.72, 0.73), rugosidade=0.55, especular=0.35),
                             exposicao=("fixa", -0.2), ceu=(0.13, 0.15, 0.32), sol=(40.0, 40.0, 3.2),
                             cor_sol=(1.0, 0.84, 0.66), tamanho_sol=0.10, contorno=0.5, halo=0.35),
    # externo de fundo preto (referência de maquete cinza): concreto cinza neutro, sol branco forte pela esquerda e
    # sombras azul-ardósia; sem chão
    # armaduras (Eng. Rodrigo, 10/12/2026: «estilo de render específico para armaduras: textura de aço realista e
    # concreto»): aço com carepa de laminação e manchas leves de oxidação (textura gerada por tools/gerar_textura_aco.py),
    # concreto granular de fôrma, translúcido onde a vista o deixa translúcido; estúdio com luz de área macia pela
    # esquerda, preenchimento frio e recorte por trás (o brilho do aço nas nervuras); fundo branco
    "armaduras": Preset("Armaduras (aço e concreto realistas)", "estudio", "branco",
                        Material(cor=(0.50, 0.50, 0.49), textura=_textura("concreto_granular"), contraste=0.8,
                                 cor_propria=0.1, relevo=True, forca_relevo=1.0, repeticao=1.5, rugosidade=0.9,
                                 especular=0.25, rugosidade_textura=False),
                        exposicao=("fixa", -0.4), ceu=(0.36, 0.38, 0.42), sol=(-50.0, 45.0, 3.0),
                        cor_sol=(1.0, 0.96, 0.90), tamanho_sol=0.12,
                        extras=((120.0, 25.0, 1.2, (0.80, 0.88, 1.0), 0.5),
                                (175.0, 50.0, 1.4, (1.0, 1.0, 1.0), 0.25)),
                        aco=Material(cor=(0.22, 0.215, 0.21), textura=_textura("aco_laminado"), cor_propria=1.0,
                                     relevo=True, forca_relevo=1.0, repeticao=0.15, rugosidade=0.5, metalico=0.75,
                                     especular=0.5, rugosidade_textura=True),
                        concreto_nas_pecas=True,
                        # Eng. Rodrigo, 10/12/2026: «deixe o concreto mais transparente»
                        fator_opacidade_concreto=0.45,
                        # Eng. Rodrigo, 10/12/2026: «deixe um trecho com o aço exposto, sem concreto»
                        trecho_exposto=True),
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
    aresta: float = 1.0                     # espessura do traço do contorno desta malha (1 = normal, 0 = sem)


@dataclass(frozen=True)
class CameraRender:
    posicao: tuple
    alvo: tuple
    cima: tuple = (0.0, 0.0, 1.0)
    campo_visao: float = 30.0               # graus, vertical (como o do VTK)
    # > 0: projeção paralela (a da folha de perspectivas, 08/12/2026), com esta meia largura da imagem em m (a meia
    # altura sai pela proporção do filme); o campo de visão não conta
    meia_largura_paralela: float = 0.0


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
    # ajustes (Eng. Rodrigo, 01/12: «deixe a intensidade desses efeitos configuráveis ... intensidade da luz do sol,
    # posição do sol, suavidade da sombra»); None = o do preset. Nos presets de luz presa à câmera, azimute_sol é o
    # relativo à câmera (0 = atrás do observador); no céu físico, o azimute do mundo
    intensidade_sol: float = 1.0            # multiplica a luz principal
    contorno: float | None = None           # força do traço das arestas, 0 a 1
    halo: float | None = None               # força do halo de brilho, 0 a 1
    sombra_macia: float | None = None       # meio lado da luz principal / diagonal (0 = sol de sombra dura)
    luz_dourada: float | None = None        # 0 = luz branca; 1 = fim de tarde (golden hour)
    azul_sombra: float = 1.0                # multiplica o céu frio que azula a sombra
    relevo: float = 1.0                     # multiplica a profundidade do relevo (bump) do concreto e do piso
    motor: str = "auto"                     # MOTORES: "auto" | "gpu" | "cpu"
    remover_ruido: bool = True              # denoiser do OptiX (só com a placa NVIDIA; no processador é ignorado)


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


def revelar_preset(hdr, preset: "Preset", exposicao: float = 0.0, contorno=None) -> np.ndarray:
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
    if preset.halo > 0:
        s = halo(s, preset.halo)
    if contorno is not None and preset.contorno > 0:
        c = (preset.contorno * np.asarray(contorno, dtype=np.float64))[..., None]
        s = s * (1.0 - c) + COR_CONTORNO * c
    return np.round(np.clip(s, 0.0, 1.0) * 255.0).astype(np.uint8)


COR_CONTORNO = 0.22             # cinza do traço (sRGB 0 a 1)
LIMIAR_NORMAL = 0.25            # 1 − cos do ângulo entre normais vizinhas (≈ 41°) que vira aresta
LIMIAR_PROFUNDIDADE = 0.004     # variação da inclinação da profundidade, relativa à profundidade, que vira aresta


def arestas(aov, semente: int = 0, espessura=None) -> np.ndarray:
    """Máscara (H, W) de 0 a 1 do contorno, pelo passe de profundidade e normal (canais: d, nx, ny, nz):
    silhueta (pixel com geometria vizinho de pixel vazio), dobra (normais vizinhas com 1 − n·n' > LIMIAR_NORMAL) e
    degrau de profundidade (laplaciano da profundidade / profundidade > LIMIAR_PROFUNDIDADE: o plano tem laplaciano
    nulo na projeção, a quina não). O traço tem 1 px na resolução renderizada e intensidade variável suave (0,65 a 1), para o
    aspecto de esboço à mão (hipótese de aparência, pela referência Enscape do Eng. Rodrigo)."""
    a = np.asarray(aov, dtype=np.float64)
    z, n = a[..., 0], a[..., 1:4]
    cheio = z > 0
    nn = np.linalg.norm(n, axis=-1, keepdims=True)
    n = n / np.where(nn > 1e-9, nn, 1.0)
    m = np.zeros(z.shape, dtype=bool)
    for eixo in (0, 1):
        for passo in (1, -1):
            cv = np.roll(cheio, passo, eixo)
            m |= cheio & ~cv
        # dobra marcada de um lado só (traço de 1 px)
        nv, cv = np.roll(n, 1, eixo), np.roll(cheio, 1, eixo)
        m |= cheio & cv & (1.0 - (n * nv).sum(-1) > LIMIAR_NORMAL)
    lap = np.zeros_like(z)
    for eixo in (0, 1):
        lap += np.abs(np.roll(z, 1, eixo) + np.roll(z, -1, eixo) - 2 * z)
    viz = cheio & np.roll(cheio, 1, 0) & np.roll(cheio, -1, 0) & np.roll(cheio, 1, 1) & np.roll(cheio, -1, 1)
    m |= viz & (lap / np.where(z > 0, z, 1.0) > LIMIAR_PROFUNDIDADE)
    m[0, :] = m[-1, :] = m[:, 0] = m[:, -1] = False
    mf = m.astype(np.float64)
    gerador = np.random.default_rng(semente)
    ruido = gerador.random((max(2, z.shape[0] // 24), max(2, z.shape[1] // 24)))
    from PIL import Image
    ruido = np.asarray(Image.fromarray((ruido * 255).astype(np.uint8)).resize((z.shape[1], z.shape[0]),
                                                                            Image.BICUBIC), dtype=np.float64) / 255
    mf = mf * (0.65 + 0.35 * ruido)
    if espessura is not None:
        mf = engrossar(mf, np.where(cheio, np.asarray(espessura, dtype=np.float64), 1.0))
    return np.clip(mf, 0.0, 1.0)


def engrossar(traco, espessura) -> np.ndarray:
    """O traço (H, W) com a espessura de cada peça (Eng. Rodrigo, 01/12/2026: «ferro com aresta fina, concreto em corte
    com aresta grossa»). `espessura` (H, W) é a da peça vista em cada pixel: até 1, o traço de 1 px fica mais claro
    (× espessura; 0 apaga); acima de 1, a peça grossa vale também nos pixels vizinhos (a dobra entre duas peças é
    marcada de um lado só) e o traço é dilatado num quadrado de lado 2·round(e) − 1 px."""
    from PIL import Image, ImageFilter
    t = np.asarray(traco, dtype=np.float64)
    e = np.asarray(espessura, dtype=np.float64)
    grossa = np.where(e > 1.0, e, 0.0)
    viz = np.zeros_like(grossa)
    for eixo in (0, 1):
        for passo in (1, -1):
            viz = np.maximum(viz, np.roll(grossa, passo, eixo))
    e = np.maximum(e, viz)
    saida = t * np.clip(e, 0.0, 1.0)
    for k in sorted({int(np.rint(x)) for x in np.unique(e[(t > 0) & (e > 1.0)])}):
        lado = 2 * k - 1
        if lado <= 1:
            continue
        sel = np.where((np.round(e) == k) & (t > 0), t, 0.0)
        im = Image.fromarray(np.round(sel * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(lado))
        saida = np.maximum(saida, np.asarray(im, dtype=np.float64) / 255.0)
    return saida


LIMIAR_HALO = 0.70              # brilho (sRGB 0 a 1) a partir do qual a parte clara irradia o halo
RAIO_HALO = 0.012               # desvio-padrão do desfoque gaussiano, em fração do maior lado da imagem


def halo(s, forca: float) -> np.ndarray:
    """Halo de brilho (bloom) das câmeras e dos renderizadores em tempo real: a parte acima de LIMIAR_HALO, desfocada
    por um gaussiano de desvio RAIO_HALO × maior lado, somada de volta × forca (soma em tela: 1 − (1 − a)(1 − b), que
    não passa de 1)."""
    from PIL import Image, ImageFilter
    s = np.asarray(s, dtype=np.float64)
    claro = np.clip((s - LIMIAR_HALO) / (1.0 - LIMIAR_HALO), 0.0, 1.0)
    raio = max(1.0, RAIO_HALO * max(s.shape[:2]))
    im = Image.fromarray(np.round(claro * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(raio))
    b = forca * np.asarray(im, dtype=np.float64) / 255.0
    return 1.0 - (1.0 - s) * (1.0 - b)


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


def normal_com_forca(origem, destino, forca: float) -> Path:
    """Mapa de normais (tangente, OpenGL, RGB = (n + 1)/2) com o relevo `forca` vezes mais fundo: as componentes
    tangentes x, y vezes forca e z recalculado para o vetor unitário, z = √(1 − x² − y²) (com x² + y² limitado a 0,98)."""
    from PIL import Image
    n = np.asarray(Image.open(origem).convert("RGB"), dtype=np.float64) / 255.0 * 2.0 - 1.0
    xy = n[..., :2] * float(forca)
    r2 = (xy ** 2).sum(-1, keepdims=True)
    xy = np.where(r2 > 0.98, xy * np.sqrt(0.98 / np.maximum(r2, 1e-12)), xy)
    z = np.sqrt(np.clip(1.0 - (xy ** 2).sum(-1, keepdims=True), 0.0, 1.0))
    saida = np.concatenate([xy, z], axis=-1)
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.round((saida + 1.0) / 2.0 * 255.0).astype(np.uint8)).save(destino)
    return destino


# --- Mitsuba -----------------------------------------------------------------------------------------------------
# Motores (Eng. Rodrigo, 01/12/2026, cartão «Os dois, NVIDIA primeiro»): a placa NVIDIA pela variante CUDA do Mitsuba,
# que traça os raios no OptiX (NVIDIA, vem com o driver da placa: nada a mais no instalador); sem placa NVIDIA, a LLVM
# (vetorizada, todos os núcleos do processador); sem a biblioteca do LLVM, a escalar (um núcleo, lenta).
MOTORES = {"auto": "Automático (placa NVIDIA se houver)", "gpu": "Placa de vídeo NVIDIA", "cpu": "Processador"}
NOMES_VARIANTE = {"cuda_ad_rgb": "placa de vídeo NVIDIA (OptiX)", "llvm_ad_rgb": "processador (todos os núcleos)",
                  "scalar_rgb": "processador (um núcleo, lento)"}


def variantes_candidatas(motor: str = "auto") -> tuple[str, ...]:
    """A ordem de tentativa das variantes: «gpu» e «auto» começam pela placa NVIDIA; «cpu» nunca usa a placa. Pedir a
    placa numa máquina sem NVIDIA cai no processador (o render sai do mesmo jeito, só mais lento)."""
    cpu = ("llvm_ad_rgb", "scalar_rgb")
    return cpu if motor == "cpu" else ("cuda_ad_rgb",) + cpu


def _backend_existe(v: str) -> bool:
    """O set_variant da CUDA e da LLVM passa mesmo sem o motor na máquina (sem placa NVIDIA, sem LLVM instalado no
    Windows) e só falha no primeiro render: perguntar ao Dr.Jit se o motor existe antes de escolher."""
    import drjit as dr
    if v.startswith("cuda"):
        return bool(dr.has_backend(dr.JitBackend.CUDA))
    if v.startswith("llvm"):
        return bool(dr.has_backend(dr.JitBackend.LLVM))
    return True


def escolher_variante(motor: str = "auto") -> str:
    """A variante que `variante(motor)` vai usar, sem trocar a do Mitsuba (para a tela mostrar o motor)."""
    import mitsuba as mi
    existentes = set(mi.variants())
    for v in variantes_candidatas(motor):
        if v in existentes and _backend_existe(v):
            return v
    raise RuntimeError("Mitsuba sem variante RGB disponível")


# Sonda do OptiX: com driver da NVIDIA antigo o compilador do OptiX (dentro do driver) não compila os núcleos do Dr.Jit
# 1.5 («unimplemented PTX intrinsics») e o Dr.Jit encerra o processo sem exceção (Predator, RTX 3070, driver 546.01,
# 01/12/2026). Por isso a placa só é usada depois de um render pequeno do mesmo preset, com o removedor de ruído,
# rodar num processo à parte; o resultado fica guardado até o programa fechar.
SONDA_OPTIX = "--estructo-sondar-optix"
_SONDAS: dict = {}


def _sonda_optix(preset_nome: str = "externo_branco") -> int:
    """Roda no processo filho: render 8 × 8 do preset na variante CUDA e o removedor de ruído. 0 = funcionou."""
    import mitsuba as mi
    mi.set_variant("cuda_ad_rgb")
    tri = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], float)
    cam = CameraRender(posicao=(3.0, -4.0, 3.0), alvo=(0.3, 0.3, 0.3))
    op = OpcoesRender(largura=8, altura=8, amostras=2, passadas=1, preset=preset_nome, motor="gpu",
                      remover_ruido=True)
    img = renderizar([MalhaRender(tri, np.array([[0, 1, 2], [0, 1, 3], [0, 2, 3], [1, 2, 3]]))], cam, op,
                     _sem_sonda=True)
    return 0 if img is not None and img.shape == (8, 8, 3) else 1


def optix_funciona(preset_nome: str = "externo_branco", tempo: float = 300.0) -> bool:
    """Verdadeiro se a sonda do OptiX rodou sem erro num processo à parte (guardado por preset)."""
    import subprocess
    import sys
    if preset_nome in _SONDAS:
        return _SONDAS[preset_nome]
    if getattr(sys, "frozen", False):          # instalador (PyInstaller): o app.py atende o argumento da sonda
        cmd = [sys.executable, SONDA_OPTIX, preset_nome]
    else:
        codigo = ("import sys; from estructo.render.raytracing import _sonda_optix; "
                  f"sys.exit(_sonda_optix({preset_nome!r}))")
        cmd = [sys.executable, "-c", codigo]
    try:
        r = subprocess.run(cmd, cwd=str(Path(__file__).resolve().parents[2]), capture_output=True, timeout=tempo,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), check=False)
        ok = r.returncode == 0
        if not ok:
            # o motivo vai para o registro (saida-do-programa.log, pelo app.py): a sonda também falha por erro que não
            # é do OptiX (textura em caminho com acento, 01/12/2026)
            print(f"Sonda do OptiX ({preset_nome}) falhou, código {r.returncode}:\n"
                  f"{r.stderr.decode('utf-8', 'replace')[-4000:]}", file=sys.stderr)
    except (OSError, subprocess.SubprocessError):
        ok = False
    _SONDAS[preset_nome] = ok
    return ok


def sonda_pendente(motor: str = "auto", preset_nome: str | None = None) -> bool:
    """IU.F11b (05/12/2026): verdadeiro se `variante(motor, preset_nome)` ainda vai rodar a sonda do OptiX (placa NVIDIA
    presente, preset ainda não testado nesta sessão). A tela roda a sonda antes, fora da linha da interface
    (`optix_funciona` só abre um processo; o Dr.Jit fica nesta linha, como pede `variante`)."""
    if preset_nome is None or preset_nome in _SONDAS or "cuda_ad_rgb" not in variantes_candidatas(motor):
        return False
    try:
        return _backend_existe("cuda_ad_rgb")
    except Exception:                          # noqa: BLE001 — sem Dr.Jit: a variante decide (e avisa) como antes
        return False


def variante(motor: str = "auto", preset_nome: str | None = None) -> str:
    """Escolhe e ativa a variante do Mitsuba: placa NVIDIA (CUDA/OptiX), senão LLVM, senão a escalar. Com
    `preset_nome`, a placa só entra se a sonda do OptiX daquele preset funcionar."""
    import mitsuba as mi
    for v in variantes_candidatas(motor):
        if not _backend_existe(v):
            continue
        if v.startswith("cuda") and preset_nome is not None and not optix_funciona(preset_nome):
            continue
        try:
            mi.set_variant(v)
            return v
        except Exception:                      # noqa: BLE001 — variante sem suporte nesta máquina
            continue
    raise RuntimeError("Mitsuba sem variante RGB disponível")


def ha_placa_nvidia() -> bool:
    """Verdadeiro se o Dr.Jit acha o motor CUDA (placa NVIDIA com driver)."""
    try:
        return _backend_existe("cuda_ad_rgb")
    except Exception:                          # noqa: BLE001 — sem Mitsuba/Dr.Jit
        return False


# Removedor de ruído: o denoiser do OptiX (NVIDIA, rede neural treinada para path tracing; Chaitanya et al.,
# «Interactive Reconstruction of Monte Carlo Image Sequences using a Recurrent Denoising Autoencoder», ACM TOG 36(4),
# 2017), pela classe mi.OptixDenoiser do Mitsuba. Só roda na variante CUDA. Usa como guias o albedo e a normal da
# superfície (passe AOV), que preservam as arestas e a textura do concreto; a normal vai no referencial da câmera.
def remover_ruido(rgba, guias, para_camera) -> np.ndarray:
    """A imagem linear (H, W, 4) sem o ruído do path tracing. `guias` (H, W, 6): albedo (3) e normal no mundo (3);
    `para_camera`: a transformação mundo → câmera (inversa do to_world do sensor). O alfa passa sem mudança."""
    import mitsuba as mi
    img = np.ascontiguousarray(np.asarray(rgba, dtype=np.float32))
    g = np.asarray(guias, dtype=np.float32)
    h, w = img.shape[:2]
    den = mi.OptixDenoiser(input_size=mi.ScalarVector2u(w, h), albedo=True, normals=True, temporal=False)
    saida = den(mi.TensorXf(np.ascontiguousarray(img[..., :3])),
                albedo=mi.TensorXf(np.ascontiguousarray(g[..., 0:3])),
                normals=mi.TensorXf(np.ascontiguousarray(g[..., 3:6])), to_sensor=para_camera)
    out = img.copy()
    # a rede às vezes devolve valor negativo ou NaN num pixel isolado de borda (pontos pretos no Predator, 01/12/2026)
    out[..., :3] = np.maximum(np.nan_to_num(np.asarray(saida, dtype=np.float32)[..., :3], nan=0.0), 0.0)
    return out


def _malha_mi(nome, v, t, uv=None, n=None):
    import mitsuba as mi
    m = mi.Mesh(nome, vertex_count=len(v), face_count=len(t), has_vertex_normals=n is not None,
                has_vertex_texcoords=uv is not None)
    p = mi.traverse(m)
    # o tipo do próprio parâmetro: na variante escalar o mi.Float é um float do Python (não aceita vetor) e o buffer
    # é drjit.scalar.ArrayXf; nas vetorizadas, o Float do motor (queda no Windows sem LLVM, 01/12/2026)
    real, inteiro = type(p["vertex_positions"]), type(p["faces"])
    p["vertex_positions"] = real(np.ascontiguousarray(v, dtype=np.float32).ravel())
    p["faces"] = inteiro(np.ascontiguousarray(t, dtype=np.uint32).ravel())
    if uv is not None:
        p["vertex_texcoords"] = real(np.ascontiguousarray(uv, dtype=np.float32).ravel())
    if n is not None:
        p["vertex_normals"] = real(np.ascontiguousarray(n, dtype=np.float32).ravel())
    p.update()
    return m


def _nome_curto(caminho: str) -> str | None:
    """O nome curto 8.3 do Windows (só letras ASCII) de um caminho que existe; None fora do Windows ou sem nome curto."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetShortPathNameW.argtypes = (wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD)
    k32.GetShortPathNameW.restype = wintypes.DWORD
    buf = ctypes.create_unicode_buffer(1024)
    n = k32.GetShortPathNameW(str(caminho), buf, len(buf))
    return buf.value if 0 < n < len(buf) else None


def pasta_ascii(pasta: Path) -> Path:
    """Uma pasta de trabalho do render com caminho só ASCII (criada): o Mitsuba não abre arquivo em caminho com acento
    (pasta «.PROGRAMAÇÃO» do Eng. Rodrigo, Predator, 01/12/2026: «No such file or directory» na textura). Tenta a
    própria pasta, o nome curto dela e, por fim, uma pasta comum do sistema."""
    import tempfile
    candidatas = [Path(pasta), Path(tempfile.gettempdir()) / "estructo-render"]
    if sys.platform == "win32":
        candidatas.append(Path(os.environ.get("PUBLIC", r"C:\Users\Public")) / "Estructo" / "render")
    for c in candidatas:
        try:
            c.mkdir(parents=True, exist_ok=True)
        except OSError:
            continue
        if str(c).isascii():
            return c
        curto = _nome_curto(str(c))
        if curto and curto.isascii():
            return Path(curto)
    return Path(pasta)


def arquivo_para_mitsuba(arquivo: Path, cache: Path) -> str:
    """O caminho de um arquivo para o Mitsuba: ele mesmo, se ASCII; senão o nome curto do Windows; senão uma cópia
    na pasta de trabalho ASCII (refeita quando o original muda)."""
    s = str(arquivo)
    if s.isascii():
        return s
    curto = _nome_curto(s)
    if curto and curto.isascii():
        return curto
    import hashlib
    import shutil
    destino = pasta_ascii(cache) / (hashlib.sha1(s.encode("utf-8")).hexdigest()[:12] + "-" +
                                    (arquivo.name if arquivo.name.isascii() else "arquivo" + arquivo.suffix))
    try:
        if not destino.exists() or destino.stat().st_mtime < Path(arquivo).stat().st_mtime:
            shutil.copyfile(arquivo, destino)
    except OSError:
        return s
    return str(destino)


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
    base["base_color"] = {"type": "bitmap", "filename": arquivo_para_mitsuba(clara, cache)}
    if material.rugosidade_textura and (pasta / "rugosidade.png").exists():
        base["roughness"] = {"type": "bitmap", "filename": arquivo_para_mitsuba(pasta / "rugosidade.png", cache),
                             "raw": True}
    if material.relevo and (pasta / "normal.png").exists():
        normal = pasta / "normal.png"
        if abs(material.forca_relevo - 1.0) > 1e-9:
            normal = cache / f"{pasta.name}-normal-{material.forca_relevo:.2f}.png"
            if not normal.exists():
                normal_com_forca(pasta / "normal.png", normal, material.forca_relevo)
        return {"type": "normalmap", "normalmap": {"type": "bitmap", "filename": arquivo_para_mitsuba(normal, cache),
                                                   "raw": True},
                "bsdf": base}
    return base


def direcao_relativa(camera: CameraRender, azimute_relativo: float, elevacao: float) -> np.ndarray:
    """Vetor unitário para a luz, com o azimute medido a partir da direção do alvo para a câmera (graus, anti-horário
    visto de cima; 0 = luz atrás do observador, ±90 = de lado) e a elevação sobre o horizontal. Luz presa à câmera, como
    num estúdio: o edifício fica com a mesma aparência de qualquer ângulo."""
    d = np.asarray(camera.posicao, dtype=np.float64) - np.asarray(camera.alvo, dtype=np.float64)
    az = math.degrees(math.atan2(d[1], d[0])) + azimute_relativo
    a, e = math.radians(az), math.radians(elevacao)
    return np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])


DISTANCIA_LUZ = 3.0             # luzes de área a 3 diagonais do centro do edifício


def _luz_area(camera, lo, hi, azimute, elevacao, irradiancia, cor, tamanho) -> dict:
    """Painel quadrado emissor (Lambertiano) virado para o centro do edifício, a D = DISTANCIA_LUZ × diagonal, de meio
    lado a = tamanho × diagonal. A radiância sai da irradiância pedida no centro: E = L·A/D² para a fonte pequena
    vista de frente (ângulo sólido A/D²), A = (2a)², logo L = E·D²/(4a²)."""
    import mitsuba as mi
    ctr = (np.asarray(lo, float) + np.asarray(hi, float)) / 2.0
    dg = float(np.linalg.norm(np.asarray(hi, float) - np.asarray(lo, float))) or 1.0
    dist, a = DISTANCIA_LUZ * dg, max(float(tamanho), 1e-3) * dg
    u = direcao_relativa(camera, azimute, elevacao)
    pos = ctr + dist * u
    cima = [0.0, 0.0, 1.0] if abs(u[2]) < 0.99 else [1.0, 0.0, 0.0]
    radiancia = irradiancia * dist ** 2 / (4.0 * a * a)
    return {"type": "rectangle",
            "to_world": mi.ScalarTransform4f().look_at(origin=[float(c) for c in pos],
                                                       target=[float(c) for c in ctr], up=cima)
            @ mi.ScalarTransform4f().scale([a, a, 1.0]),
            "emitter": {"type": "area", "radiance": {"type": "rgb", "value": [radiancia * c for c in cor]}}}


COR_LUZ_BRANCA = (1.0, 0.97, 0.94)
COR_LUZ_DOURADA = (1.0, 0.76, 0.50)     # sol baixo de fim de tarde (hipótese de aparência)


def preset_ajustado(opcoes: "OpcoesRender") -> Preset:
    """O preset das opções com os ajustes aplicados (os que não são None ou 1)."""
    import dataclasses
    pr = preset(opcoes.preset)
    mudar = {}
    if opcoes.contorno is not None:
        mudar["contorno"] = float(np.clip(opcoes.contorno, 0.0, 1.0))
    if opcoes.halo is not None:
        mudar["halo"] = float(np.clip(opcoes.halo, 0.0, 1.0))
    if opcoes.sombra_macia is not None:
        mudar["tamanho_sol"] = max(0.0, float(opcoes.sombra_macia))
    if opcoes.luz_dourada is not None:
        t = float(np.clip(opcoes.luz_dourada, 0.0, 1.0))
        mudar["cor_sol"] = tuple((1 - t) * a + t * b for a, b in zip(COR_LUZ_BRANCA, COR_LUZ_DOURADA))
    if opcoes.relevo != 1.0:
        k = max(0.0, float(opcoes.relevo))
        mudar["concreto"] = dataclasses.replace(pr.concreto, forca_relevo=pr.concreto.forca_relevo * k)
        if pr.piso is not None:
            mudar["piso"] = dataclasses.replace(pr.piso, forca_relevo=pr.piso.forca_relevo * k)
    if opcoes.azul_sombra != 1.0:
        mudar["ceu"] = tuple(max(0.0, float(opcoes.azul_sombra)) * c for c in pr.ceu)
    az, el, e = pr.sol
    if pr.luz != "sol":
        az = az if opcoes.azimute_sol is None else float(opcoes.azimute_sol)
        el = el if opcoes.elevacao_sol is None else float(opcoes.elevacao_sol)
    if (az, el, e * opcoes.intensidade_sol) != pr.sol:
        mudar["sol"] = (az, el, e * max(0.0, float(opcoes.intensidade_sol)))
    return dataclasses.replace(pr, **mudar) if mudar else pr


def preset(nome: str) -> Preset:
    try:
        return PRESETS[nome]
    except KeyError:
        raise ValueError(f"preset desconhecido: {nome}") from None


INTERVALO_PREVIA = 3.0          # s: uma prévia a cada 3 s no máximo (Eng. Rodrigo, 05/12: «deixe mais espaçada»)
LARGURA_PREVIA = 640            # px: a imagem parcial do render ao vivo (a tela mostra ~480 px)


def media_em_blocos(img, largura: int) -> np.ndarray:
    """A imagem (H, W, C) reduzida pela média de blocos k × k (k inteiro), até a largura não passar de `largura`."""
    a = np.asarray(img)
    k = max(1, -(-a.shape[1] // int(largura)))
    if k == 1:
        return a
    h, w = a.shape[0] // k * k, a.shape[1] // k * k
    return a[:h, :w].reshape(h // k, k, w // k, k, *a.shape[2:]).mean(axis=(1, 3))


ALTURA_OLHO = 1.6               # m: o chão do preset abaixo da câmera, quando ela está abaixo do modelo


def material_da_malha(m: "MalhaRender", pr: Preset) -> Material:
    """O material de uma malha no preset: o dela; sem ele, o do papel. No preset com `aco` (Armaduras), toda malha de
    metal (aço das barras, colorido por bitola ou não) usa o aço do preset; com `concreto_nas_pecas`, o concreto
    translúcido dos Ferros em 3D usa o concreto do preset com a opacidade da peça."""
    import dataclasses
    if m.material is None:
        if m.papel == "aco":
            return pr.aco or ACO
        return pr.piso if m.papel == "piso" and pr.piso else pr.concreto
    if pr.aco is not None and m.material.metalico > 0:
        return dataclasses.replace(pr.aco, opacidade=m.material.opacidade)
    if pr.concreto_nas_pecas and m.material.opacidade < 1.0 and not m.material.textura:
        return dataclasses.replace(pr.concreto, opacidade=m.material.opacidade * pr.fator_opacidade_concreto)
    return m.material


def cena(malhas, camera: CameraRender, opcoes: OpcoesRender = OpcoesRender(), cache=None) -> dict:
    """O dicionário de cena do Mitsuba (já com a variante escolhida), com a luz, os materiais e o chão do preset."""
    import mitsuba as mi
    import tempfile
    pr = preset_ajustado(opcoes)
    cache = pasta_ascii(Path(cache) if cache is not None else Path(tempfile.gettempdir()) / "estructo-render")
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
    if camera.meia_largura_paralela > 0.0:
        # sensor «orthographic» do Mitsuba: o filme cobre x de −1 a 1 (e y pela proporção) no espaço da câmera; a
        # escala do to_world dá a meia largura em m (enquadramento conferido contra a imagem do VTK, 08/12/2026)
        s_ = float(camera.meia_largura_paralela)
        sensor = d["sensor"]
        del sensor["fov"], sensor["fov_axis"]
        sensor["type"] = "orthographic"
        sensor["to_world"] = sensor["to_world"] @ mi.ScalarTransform4f().scale([s_, s_, 1.0])
    lo = hi = None
    for i, m in enumerate(malhas):
        mat = material_da_malha(m, pr)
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
        d["ceu"] = {"type": "sunsky", "sun_direction": [float(c) for c in sol], "turbidity": float(opcoes.turbidez),
                    "sun_scale": max(0.0, float(opcoes.intensidade_sol)), "sky_scale": max(0.0, float(opcoes.azul_sombra))}
    elif pr.luz == "encoberto":
        d["ceu"] = {"type": "constant", "radiance": {"type": "rgb", "value": list(pr.ceu)}}
    elif pr.luz in ("sol_camera", "estudio"):
        # luz principal presa à câmera (sol de raios paralelos ou luz de área macia), luzes de área a mais vindas de
        # outras direções (preenchimento e recorte, como num estúdio) e céu uniforme frio que azula a sombra
        d["ceu"] = {"type": "constant", "radiance": {"type": "rgb", "value": list(pr.ceu)}}
        az, el, e = pr.sol
        if pr.tamanho_sol <= 0.0:
            s_ = direcao_relativa(camera, az, el)
            d["sol"] = {"type": "directional", "direction": [float(-c) for c in s_],
                        "irradiance": {"type": "rgb", "value": [e * c for c in pr.cor_sol]}}
            luzes = list(pr.extras)
        else:
            luzes = [(az, el, e, pr.cor_sol, pr.tamanho_sol), *pr.extras]
        if lo is not None:
            for k, luz in enumerate(luzes):
                d[f"luz{k}"] = _luz_area(camera, lo, hi, *luz)
    else:
        raise ValueError(f"luz desconhecida: {pr.luz}")
    if pr.chao is not None and lo is not None:
        r, z0 = RAIO_CHAO, float(lo[2]) - pr.folga_chao
        # câmera abaixo do chão (olhando a laje por baixo com os pavimentos de baixo ocultos): o chão tapava a cena e a
        # luz, e o render saía preto (CT-D4, Piso 2 nervurado, Predator, 05/12/2026). O chão desce para ALTURA_OLHO
        # abaixo da câmera, como o piso de quem olha para cima
        z0 = min(z0, float(camera.posicao[2]) - ALTURA_OLHO)
        q = np.array([[-r, -r, z0], [r, -r, z0], [r, r, z0], [-r, r, z0]])
        chao = _malha_mi("chao", q, np.array([[0, 1, 2], [0, 2, 3]]), (q[:, :2] + r) / pr.chao.repeticao,
                         np.tile([0.0, 0.0, 1.0], (4, 1)))
        chao.set_bsdf(mi.load_dict(_bsdf(pr.chao, cache)))
        d["chao"] = chao
    return d


# Memória: o Mitsuba (Dr.Jit, modo de frente de onda) cria de uma vez um caminho por amostra da passada, cerca de 45
# bytes por amostra medidos no edifício-exemplo (01/12/2026). Full HD com superamostragem 2× e 32 amostras numa passada
# são 265 milhões de caminhos, ~12 GB: o Windows mata o programa sem mensagem (queda do Eng. Rodrigo em 01/12/2026).
# Cada passada fica com no máximo LIMITE_CAMINHOS (~0,75 GB); imagem maior que isso vai em faixas horizontais.
LIMITE_CAMINHOS = 1 << 24
AMOSTRAS_GUIAS = 32            # albedo e normal do removedor de ruído (o passe AOV é barato: sem rebatimentos)


def plano_de_passadas(largura: int, altura: int, amostras: int, passadas: int,
                      limite: int | None = None) -> tuple[int, int, list[tuple[int, int]]]:
    """(amostras por passada, número de passadas, faixas (linha inicial, altura)) para que cada render do Mitsuba
    tenha no máximo `limite` caminhos (pixels da faixa × amostras da passada). Mais passadas, nunca menos amostras:
    o total de amostras por pixel fica igual ou maior que o pedido."""
    limite = LIMITE_CAMINHOS if limite is None else limite
    pixels = max(1, largura * altura)
    por = max(1, math.ceil(max(1, amostras) / max(1, passadas)))
    por = max(1, min(por, limite // pixels))
    total = max(1, math.ceil(max(1, amostras) / por))
    linhas = max(1, min(altura, limite // (max(1, largura) * por)))
    faixas = [(y, min(linhas, altura - y)) for y in range(0, altura, linhas)]
    return por, total, faixas


def _espessura_por_pixel(mi, sc, indice, por_id: dict) -> np.ndarray:
    """A espessura do traço (MalhaRender.aresta, pelo nome m<i> da malha) da peça vista em cada pixel, pelo canal
    shape_index do integrador aov. Nas variantes JIT (cuda, llvm) o índice é o do registro de objetos do Dr.Jit, que
    cresce a cada cena carregada (ShapePtr da malha); na escalar, a posição em scene.shapes() + 1. Vazio = 0."""
    import drjit as dr
    tabela = {}
    for k, sh in enumerate(sc.shapes()):
        try:
            chave = int(dr.reinterpret_array(mi.UInt32, mi.ShapePtr(sh))[0])
        except (TypeError, AttributeError):
            chave = k + 1
        tabela[chave] = por_id.get(sh.id(), 1.0)
    idx = np.round(np.asarray(indice, dtype=np.float64)).astype(np.int64)
    saida = np.ones(idx.shape)
    for chave, e in tabela.items():
        saida[idx == chave] = e
    return saida


def _cenas_em_faixas(mi, d: dict, faixas) -> list:
    """Uma cena por faixa horizontal do filme (recorte do hdrfilm); uma faixa só = a imagem inteira."""
    if len(faixas) == 1:
        return [mi.load_dict(d)]
    filme = d["sensor"]["film"]
    cenas = []
    for y, h in faixas:
        f = dict(filme, crop_offset_x=0, crop_offset_y=int(y), crop_width=int(filme["width"]), crop_height=int(h))
        cenas.append(mi.load_dict(dict(d, sensor=dict(d["sensor"], film=f))))
    return cenas


def renderizar(malhas, camera: CameraRender, opcoes: OpcoesRender = OpcoesRender(), cache=None, andamento=None,
               cancelado=None, hdr: bool = False, informar=None, _sem_sonda: bool = False,
               variante_pronta: str | None = None, previa=None):
    """Imagem RGB de 8 bits (H, W, 3), ou None se `cancelado()` ficou verdadeiro entre duas passadas.
    `andamento(feitas, total)` é chamado depois de cada passada; `informar(variante)` diz o motor escolhido. Com `hdr`, devolve a imagem linear RGBA do filme
    (antes da exposição, da curva e do fundo), na resolução renderizada. `previa(img)` recebe, depois de cada passada
    menos a última, a imagem RGB de 8 bits da média até ali (sem removedor de ruído nem contorno), para a tela mostrar
    o render se formando (Eng. Rodrigo, 05/12/2026: «ver em tempo real a imagem sendo renderizada»)."""
    import mitsuba as mi
    # `variante_pronta`: a tela já escolheu e ativou a variante na linha principal (o primeiro import do Dr.Jit numa
    # linha secundária, junto do gancho de import do shiboken, derrubou o Estructo sem mensagem no Predator em
    # 01/12/2026: «Fatal Python error: Aborted» no import do drjit dentro do QThread)
    if variante_pronta is not None:
        usada = variante_pronta
    else:
        usada = mi.variant() if _sem_sonda else variante(opcoes.motor, opcoes.preset)
    if informar is not None:
        informar(usada)
    pr = preset_ajustado(opcoes)
    tirar_ruido = opcoes.remover_ruido and usada.startswith("cuda")
    d = cena(malhas, camera, opcoes, cache)
    if tirar_ruido:
        # o filtro tenda espalha cada amostra nos pixels vizinhos e deixa o ruído correlacionado entre pixels, que o
        # removedor (treinado com ruído independente por pixel) quase não tira: medido no Predator em 01/12/2026, só
        # 18 % menos erro. Com o removedor, filtro caixa (cada amostra no seu pixel), como recomenda o Mitsuba.
        d["sensor"]["film"]["rfilter"] = {"type": "box"}
    filme = d["sensor"]["film"]
    largura, altura = int(filme["width"]), int(filme["height"])
    por_passada, total, faixas = plano_de_passadas(largura, altura, opcoes.amostras, opcoes.passadas)
    cenas = _cenas_em_faixas(mi, d, faixas)
    soma = None
    ultima_previa = -math.inf
    for k in range(total):
        partes = []
        for i, sc in enumerate(cenas):
            if cancelado is not None and cancelado():
                return None
            partes.append(np.array(mi.render(sc, spp=por_passada, seed=k), dtype=np.float64))
            if andamento is not None:
                andamento(k * len(cenas) + i + 1, total * len(cenas))
        img = np.concatenate(partes, axis=0)
        soma = img if soma is None else soma + img
        if previa is not None and k < total - 1 and not hdr and time.perf_counter() - ultima_previa >= INTERVALO_PREVIA:
            ultima_previa = time.perf_counter()
            # reduzida ANTES de revelar: revelar a média em 4K custava 2,4 s por passada e deixava o render 8× mais
            # lento (CT-D4 no Predator, 05/12/2026); na largura da prévia leva centésimos
            previa(revelar_preset(media_em_blocos(soma / (k + 1), LARGURA_PREVIA), pr, opcoes.exposicao))
    media = soma / total
    if tirar_ruido:
        # guias do removedor de ruído: albedo e normal (integrador aov) na mesma câmera, com amostras bastantes para
        # que a textura do concreto chegue limpa (guia granulada faz o removedor guardar o granulado como detalhe)
        d = cena(malhas, camera, opcoes, cache)
        d["integrator"] = {"type": "aov", "aovs": "al:albedo,nn:sh_normal"}
        d["sensor"]["film"]["rfilter"] = {"type": "box"}
        _, _, faixas_aov = plano_de_passadas(largura, altura, AMOSTRAS_GUIAS, 1)
        cenas_aov = _cenas_em_faixas(mi, d, faixas_aov)
        guias = np.concatenate([np.array(mi.render(sc, spp=AMOSTRAS_GUIAS), dtype=np.float64) for sc in cenas_aov],
                               axis=0)
        para_camera = cenas_aov[0].sensors()[0].world_transform().inverse()
        media = remover_ruido(media, guias, para_camera).astype(np.float64)
    if hdr:
        return media
    linhas = None
    if pr.contorno > 0:
        # passe de profundidade e normal (integrador aov) na mesma câmera, para o contorno das arestas: uma amostra
        # no centro de cada pixel (amostrador estratificado sem sorteio) e filtro caixa. Com 4 amostras sorteadas, a
        # profundidade média de cada pixel tinha ruído e o laplaciano dela marcava pontos pretos de «degrau» pela laje
        # vista de raspão (laje do topo no Rascunho, Predator, 01/12/2026)
        d = cena(malhas, camera, opcoes, cache)
        # A espessura do traço de cada peça (MalhaRender.aresta) vem do índice da malha vista em cada pixel
        d["integrator"] = {"type": "aov", "aovs": "dd:depth,nn:sh_normal,si:shape_index"}
        d["sensor"]["film"]["rfilter"] = {"type": "box"}
        d["sensor"]["sampler"] = {"type": "stratified", "sample_count": 1, "jitter": False}
        _, _, faixas_aov = plano_de_passadas(largura, altura, 1, 1)
        por_id = {f"m{i}": float(getattr(m, "aresta", 1.0)) for i, m in enumerate(malhas)}
        partes, esps = [], []
        for sc in _cenas_em_faixas(mi, d, faixas_aov):
            a = np.array(mi.render(sc, spp=1), dtype=np.float64)
            partes.append(a[..., :4])
            esps.append(_espessura_por_pixel(mi, sc, a[..., 4], por_id))
        aov = np.concatenate(partes, axis=0)
        esp = None if all(v == 1.0 for v in por_id.values()) else np.concatenate(esps, axis=0)
        linhas = arestas(aov, espessura=esp)
    return reduzir(revelar_preset(media, pr, opcoes.exposicao, linhas), max(1, int(opcoes.superamostragem)))
