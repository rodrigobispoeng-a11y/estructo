"""D-2080: inércia à flexão do pilar-parede nos casos verticais do pórtico, pelas faixas, como o pórtico do TQS.

No pórtico espacial do TQS V26 (FOR0001.POR/.RSX de uma obra real em Modelo VI, números só na pasta privada), a barra
do pilar marcado «DSC 1» («Inércia à torção aproximada», tipo «W» no FOR0001_BAR.LST) tem, nos casos de vento, a rigidez
à flexão da seção com o redutor de não linearidade (EI/(E·0,8·I) = 1,00); nos casos verticais, porém, a rigidez é a de
um feixe de faixas com a área multiplicada (MULAXI nos «VTN», max(MULAXI, MULETR) nos principais) e a inércia própria
com o redutor:

    I_vert = fA · Σ Aₖ·dₖ² + f · Σ Iₖ

com as faixas da torção laminar (`torcao_laminar.faixas_das_laminas`, critérios L103 e L117 do CRITPOR), dₖ a distância
do centro da faixa ao centroide e Iₖ a inércia própria da faixa (retângulo w × t: w·t·(w²·cos² + t²·sen²)/12 no eixo).
É a rigidez de um pilar-parede discretizado em barras ligadas por trechos rígidos (U.11d, D-232) com a área das barras
× fA e as inércias × f: a mesma regra das lâminas do «Discretizado» do Estructo. Parede reta de 351 × 30 com 4 faixas:
Σ A·d² = 1,0134 m⁴ e Σ Iₖ = 0,0676 m⁴; com fA = 3 e f = 0,8 dá 3,094 m⁴ = 3,58 × (0,8·I) — o .RSX do TQS dá 3,64
(VTN) e, com fA = 10, 11,78 contra 11,95 (casos principais). Com uma faixa só, Σ A·d² = 0 e fica f·I (o TQS dá 1,00 nas
paredes 40 × 95 e 70 × 70). Teoria: eixo paralelo (Steiner) de um feixe de barras ligadas por diafragmas rígidos
(McGuire, Gallagher e Ziemian, *Matrix Structural Analysis*, 2.ª ed., 13.4).

As faixas podem vir do «LAMINAS» do LDF (eixos e origem do TQS): o tensor delas é alinhado ao da seção do pórtico pelos
eixos principais (com fA = f = 1 o feixe dá a própria seção, partição exata). Sem Qt; m.
"""
from __future__ import annotations

import math

from estructo.pilares.torcao_laminar import Faixa

TOL_ALINHAMENTO = 0.02          # erro relativo máximo entre o tensor das faixas e o da seção (fA = f = 1)


def tensores(faixas: list[Faixa]) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """(Σ A·d², Σ Iₖ) como tensores (∫u², ∫v², ∫u·v) nos eixos das faixas, em torno do centroide do feixe (m⁴)."""
    area = sum(f.w * f.t for f in faixas)
    cx = sum(f.x * f.w * f.t for f in faixas) / area
    cy = sum(f.y * f.w * f.t for f in faixas) / area
    tuu = tvv = tuv = ouu = ovv = ouv = 0.0
    for f in faixas:
        a = f.w * f.t
        du, dv = f.x - cx, f.y - cy
        tuu += a * du * du
        tvv += a * dv * dv
        tuv += a * du * dv
        # retângulo w × t com o lado w na direção (dx, dy): ∫r·rᵀ dA = A/12·(w²·e·eᵀ + t²·n·nᵀ), n = (−dy, dx)
        ouu += a / 12.0 * (f.w ** 2 * f.dx ** 2 + f.t ** 2 * f.dy ** 2)
        ovv += a / 12.0 * (f.w ** 2 * f.dy ** 2 + f.t ** 2 * f.dx ** 2)
        ouv += a / 12.0 * (f.w ** 2 - f.t ** 2) * f.dx * f.dy
    return (tuu, tvv, tuv), (ouu, ovv, ouv)


def _girar(m, teta, espelho):
    """Tensor (∫u², ∫v², ∫uv) nos eixos girados de θ (e espelhados em u antes, se pedido)."""
    uu, vv, uv = m
    if espelho:
        uv = -uv
    c, s = math.cos(teta), math.sin(teta)
    return (c * c * uu + 2 * c * s * uv + s * s * vv,
            s * s * uu - 2 * c * s * uv + c * c * vv,
            (vv - uu) * c * s + uv * (c * c - s * s))


def _angulo(m) -> float:
    uu, vv, uv = m
    return 0.5 * math.atan2(2.0 * uv, uu - vv)


def _alinhados(faixas: list[Faixa], iy: float, iz: float, iyz: float):
    """(Σ A·d², Σ Iₖ) do feixe nos eixos locais da barra (u ↔ y local, v ↔ z local), alinhados à seção pelos eixos
    principais; None com menos de 2 faixas ou quando o feixe não reproduz a seção (2 %)."""
    if len(faixas) < 2 or iy <= 0.0 or iz <= 0.0:
        return None
    td, to = tensores(faixas)
    soma = tuple(a + b for a, b in zip(td, to))
    alvo = (iz, iy, iyz)                       # (∫y², ∫z², ∫yz): u ↔ y local, v ↔ z local
    escala = max(iy, iz)
    melhor = None
    for espelho in (False, True):
        base = _girar(soma, 0.0, espelho)
        for k in range(4):
            teta = _angulo(base) - _angulo(alvo) + k * math.pi / 2.0
            g = _girar(soma, teta, espelho)
            erro = max(abs(a - b) for a, b in zip(g, alvo)) / escala
            if melhor is None or erro < melhor[0]:
                melhor = (erro, teta, espelho)
    erro, teta, espelho = melhor
    if erro > TOL_ALINHAMENTO:
        return None
    return _girar(td, teta, espelho), _girar(to, teta, espelho)


def fatores(faixas: list[Faixa], iy: float, iz: float, iyz: float = 0.0) -> tuple[float, float, float, float] | None:
    """(ty, oy, tz, oz): I_vert,y = (fA·ty + f·oy)·iy e I_vert,z = (fA·tz + f·oz)·iz, com iy = ∫z² e iz = ∫y² da seção
    da barra (eixos locais do pórtico). None com menos de 2 faixas ou quando o feixe não reproduz a seção (2 %)."""
    r = _alinhados(faixas, iy, iz, iyz)
    if r is None:
        return None
    gd, go = r
    return gd[1] / iy, go[1] / iy, gd[0] / iz, go[0] / iz


def fatores_produto(faixas: list[Faixa], iy: float, iz: float, iyz: float) -> tuple[float, float] | None:
    """(tyz, oyz): o produto de inércia do feixe nas verticais, I_vert,yz = (fA·tyz + f·oyz)·iyz, para a seção com
    Iyz ≠ 0 (pilar-parede em L, U ou poligonal assimétrico). O feixe é um tensor: com fA ≠ f os fatores de Iy, Iz e
    Iyz diferem entre si e o tensor inteiro tem de ir ao pórtico, senão os eixos principais saem errados (I_vert =
    fA·Σ A·d·dᵀ + f·Σ Iₖ, eixo paralelo em forma tensorial: Pilkey, *Analysis and Design of Elastic Beams*, 2002,
    seção 1.3). None sem Iyz, com menos de 2 faixas ou com o feixe diferente da seção."""
    if iyz == 0.0:
        return None
    r = _alinhados(faixas, iy, iz, iyz)
    if r is None:
        return None
    gd, go = r
    return gd[2] / iyz, go[2] / iyz


__all__ = ["fatores", "fatores_produto", "tensores"]
