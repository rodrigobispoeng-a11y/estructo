"""Gera a textura do aço das armaduras para o render (preset «Armaduras», 10/12/2026): carepa de laminação cinza-azulada
com riscos finos no sentido da laminação e manchas de oxidação (a barra exposta na obra), feita por
código (ruído fractal periódico, sem material de terceiros). Grava em estructo_ui/vista3d/texturas/aco_laminado/:
cor.jpg (sRGB), rugosidade.png (linear) e normal.png (tangente, OpenGL). A imagem é periódica (repete sem emenda).

Uso: python tools/gerar_textura_aco.py [tamanho_px]
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "estructo_ui" / "vista3d" / "texturas" / "aco_laminado"
SEMENTE = 7480                    # fixa: a textura sai sempre igual


def ruido(n: int, inclinacao: float, rng, esticar: float = 1.0) -> np.ndarray:
    """Ruído periódico n × n com espectro 1/f^inclinacao (fractal), média 0 e desvio 1. `esticar` > 1 alonga os
    grãos no sentido x (riscos da laminação)."""
    fx = np.fft.fftfreq(n)[None, :] / esticar
    fy = np.fft.fftfreq(n)[:, None]
    f = np.sqrt(fx ** 2 + fy ** 2)
    f[0, 0] = 1.0
    espectro = (rng.normal(size=(n, n)) + 1j * rng.normal(size=(n, n))) / f ** inclinacao
    espectro[0, 0] = 0.0
    r = np.real(np.fft.ifft2(espectro))
    return (r - r.mean()) / r.std()


def suave(x, a, b):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def gerar(n: int = 1024) -> None:
    from PIL import Image
    rng = np.random.default_rng(SEMENTE)
    grande = ruido(n, 1.6, rng)                     # manchas
    medio = ruido(n, 1.2, rng)
    fino = ruido(n, 0.6, rng)                       # grão
    riscos = ruido(n, 0.9, rng, esticar=12.0)       # laminação
    pontos = ruido(n, 0.3, rng)
    # aço de obra (Eng. Rodrigo, 10/12/2026, «mais ferrugem»): óxido em ~40 % da área, em manchas grandes, mais
    # pontinhos e um véu fino de óxido sobre a carepa
    oxido = suave(0.75 * grande + 0.35 * medio + 0.20 * fino, -0.45, 0.65)
    oxido = np.maximum(oxido, 0.8 * suave(pontos, 1.6, 2.6))
    oxido = np.clip(0.18 + 0.82 * oxido, 0.0, 1.0)
    # cores lineares: carepa cinza-azulada escura; óxido do marrom escuro (antigo) ao laranja (novo), fosco
    carepa = np.array([0.105, 0.110, 0.120])
    escuro = np.array([0.11, 0.045, 0.020])
    laranja = np.array([0.30, 0.115, 0.035])
    tom = suave(0.7 * medio + 0.5 * fino, -0.8, 0.9)[..., None]
    ferrugem = escuro * (1 - tom) + laranja * tom
    var = 1.0 + 0.10 * medio + 0.08 * fino + 0.05 * riscos
    cor = (carepa * (1 - oxido[..., None]) + ferrugem * oxido[..., None]) * var[..., None]
    cor = np.clip(cor, 0.0, 1.0)
    srgb = np.where(cor <= 0.0031308, 12.92 * cor, 1.055 * cor ** (1 / 2.4) - 0.055)
    rug = np.clip(0.38 + 0.05 * fino + 0.04 * riscos + 0.45 * oxido, 0.0, 1.0)
    altura = 0.35 * fino + 0.25 * riscos + 0.8 * oxido * (0.5 + 0.5 * fino)
    gy, gx = np.gradient(altura)
    k = 0.9
    nrm = np.stack([-k * gx, -k * gy, np.ones_like(gx)], axis=-1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    DESTINO.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.round(srgb * 255).astype(np.uint8)).save(DESTINO / "cor.jpg", quality=92)
    Image.fromarray(np.round(rug * 255).astype(np.uint8)).save(DESTINO / "rugosidade.png")
    Image.fromarray(np.round((nrm + 1) / 2 * 255).astype(np.uint8)).save(DESTINO / "normal.png")


if __name__ == "__main__":
    gerar(int(sys.argv[1]) if len(sys.argv) > 1 else 1024)
