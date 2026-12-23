"""RS.1: as paredes do reservatório no próprio plano (viga-parede) e a parcela da membrana que fica na malha. Sem Qt.

A força horizontal de membrana na(z) de cada seção vertical da parede tem duas partes (D-2685):
- o esforço normal médio N = ∫na·dz (o empuxo da água nas paredes transversais, por exemplo), que fica na malha, com
  n = N/H por metro, somado à flexão da placa (flexo-tração);
- o momento no plano M = −∫na·(z − zm)·dz (a parede vencendo o vão entre os apoios), que vai para as barras
  concentradas na base (M > 0) e no topo (M < 0): As = M/(zi·fyd).
As duas partes somadas equilibram na(z) por inteiro (solução estaticamente admissível, teorema do limite inferior).

Braço de alavanca zi (Leonhardt e Mönnig, *Construções de Concreto*, v. 2, viga-parede biapoiada; NBR 6118:2023, 22.4):
zi = 0,6·l para l/h ≤ 1; 0,15·(l + 3h) para 1 < l/h < 2; limitado a 0,8·h nas vigas mais esbeltas. h: do eixo da laje de
fundo ao da tampa (D-2688; a borda saliente não conta); l: maior vão livre entre paredes transversais ou apoios.
Mínimo na base e no topo: ρmín·b·h (Tab. 17.3), o da viga de mesma seção.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field

import numpy as np

from estructo.fundacoes.muros.motor import dimensionamento as dm
from estructo.piscinas import analise as an

BITOLAS_VIGA = (10.0, 12.5, 16.0, 20.0, 25.0)
CAMADAS_MAX = 5
CAMADAS_FINA = 3                  # até ø12,5: a partir daí passa para a bitola maior, como a tabela de referência (D-2688)
PASSO_CAMADAS = 0.05       # m: as camadas a cada 5 cm


@dataclass
class VigaParede:
    superficie: str
    vao: float                 # m
    altura: float              # m
    braco: float               # m
    md_base: float             # kN·m, traciona a base
    md_topo: float             # kN·m, traciona o topo
    as_base: float             # cm², total das duas faces
    as_topo: float
    as_min: float
    diametro: float            # mm
    camadas_base: int          # cada camada tem uma barra em cada face
    camadas_topo: int
    pico: dict = field(default_factory=dict)
    atende: bool = True

    @property
    def area_da_camada(self) -> float:
        return 2.0 * math.pi * (self.diametro / 20.0) ** 2

    def texto(self, camadas: int) -> str:
        return f"{camadas}x2 ø{self.diametro:g} c/{PASSO_CAMADAS * 100:g}".replace(".", ",")


def braco_viga_parede(vao: float, h: float) -> float:
    if vao <= h:
        return 0.6 * vao
    return min(0.15 * (vao + 3.0 * h), 0.8 * h)


def _colunas(m: an.Malha, sup: an.Superficie, idx) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(coluna de cada elemento, z do centro, altura) dos elementos `idx` da parede."""
    a = np.array(sup.direcao_a)
    nos = np.array(m.nos)
    q = nos[np.array([m.cascas[k] for k in idx])]              # n × 4 × 3
    u = np.round(q.mean(axis=1) @ a, 6)
    z = q[:, :, 2]
    return np.unique(u, return_inverse=True)[1], z.mean(axis=1), z.max(axis=1) - z.min(axis=1)


def separar_membrana(m: an.Malha, sup: an.Superficie, idx, el: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(el dos elementos da parede com na trocado pelo médio da seção, M no plano de cada seção vertical em kN·m)."""
    col, zc, dz = _colunas(m, sup, idx)
    na = el[:, 3]
    n = np.bincount(col, na * dz)
    H = np.bincount(col, dz)
    zm = np.bincount(col, zc * dz) / H
    momento = -np.bincount(col, na * dz * (zc - zm[col]))
    out = el.copy()
    out[:, 3] = (n / H)[col]
    return out, momento


def vao_da_parede(e: an.EntradaPiscina, p: an.ParedeCalc) -> float:
    """Maior distância entre as paredes transversais que chegam em `p` ou a cruzam (eixos), com as pontas dela."""
    ux, uy = p.p1[0] - p.p0[0], p.p1[1] - p.p0[1]
    L = math.hypot(ux, uy)
    ux, uy = ux / L, uy / L
    s = {0.0, L}
    for w in e.paredes:
        if w is p:
            continue
        (t0, d0), (t1, d1) = (((q[0] - p.p0[0]) * ux + (q[1] - p.p0[1]) * uy,
                               (q[1] - p.p0[1]) * ux - (q[0] - p.p0[0]) * uy) for q in (w.p0, w.p1))
        if abs(d1 - d0) < 1e-4 or min(d0, d1) > 1e-4 or max(d0, d1) < -1e-4:
            continue                                      # paralela, ou toda de um lado só
        t = t0 - d0 * (t1 - t0) / (d1 - d0)
        if 1e-4 < t < L - 1e-4:
            s.add(t)
    s = sorted(s)
    return max(b - a for a, b in itertools.pairwise(s))


def escolher_barras(nec_base: float, nec_topo: float) -> tuple[float, int, int] | None:
    """(ø, camadas na base, camadas no topo) de menor área para as áreas necessárias (cm²): camadas de 2 barras, a mesma
    bitola em cima e embaixo; None se nenhuma cabe (D-2688)."""
    melhor = None
    for phi in BITOLAS_VIGA:
        a = 2.0 * math.pi * (phi / 20.0) ** 2
        nb, nt = (max(1, math.ceil(x / a - 1e-9)) for x in (nec_base, nec_topo))
        if max(nb, nt) > (CAMADAS_FINA if phi < 16.0 else CAMADAS_MAX):
            continue
        chave = (round((nb + nt) * a, 6), nb + nt)
        if melhor is None or chave < melhor[0]:
            melhor = (chave, (phi, nb, nt))
    return melhor[1] if melhor else None


def dimensionar_viga_parede(r: an.ResultadoPiscina, sup: an.Superficie, p: an.ParedeCalc, elu, crit) -> VigaParede:
    """`elu`: [(combinação, esforços de toda a malha)]."""
    e = r.entrada
    idx = np.array(sup.elementos, dtype=int)
    topo = min([p.z_topo] + [t.z_media for t in e.tampas])
    h = topo - p.z_base          # do eixo do fundo ao da tampa (ou ao topo livre), como o programa de referência (D-2688)
    vao = vao_da_parede(e, p)
    zi = braco_viga_parede(vao, h)
    mb = mt = 0.0
    pico = {}
    for comb, el in elu:
        _el, mom = separar_membrana(r.malha, sup, idx, el[idx])
        if mom.max() > mb:
            mb, pico["base"] = float(mom.max()), comb.nome
        if -mom.min() > mt:
            mt, pico["topo"] = float(-mom.min()), comb.nome
    fyd = crit.fyk / crit.gama_s * 1000.0
    as_min = dm.rho_min(e.fck, crit.fyk, crit.gama_c, crit.gama_s) * p.espessura * h * 1e4
    as_b, as_t = mb / (zi * fyd) * 1e4, mt / (zi * fyd) * 1e4
    barras = escolher_barras(max(as_b, as_min), max(as_t, as_min))
    atende = barras is not None
    phi, nb, nt = barras or (BITOLAS_VIGA[-1], CAMADAS_MAX, CAMADAS_MAX)
    return VigaParede(sup.nome, vao, h, zi, mb, mt, as_b, as_t, as_min, phi, nb, nt, pico, atende)
