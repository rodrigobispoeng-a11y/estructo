"""Verificação de um arranjo de armadura longitudinal do pilar (U.10a; NBR 6118:2023, 17.3.5.3, 18.4.2 e Seção 17).

Cada verificação devolve o item da norma, o valor, o limite e o "por quê" (texto curto para a tela e o memorial).
Unidades: m, mm nas bitolas e no agregado, kN e kN·m; a seção é um `SecaoConcreto` nos eixos locais, com origem no
centroide, e os esforços já estão no sistema do núcleo (ver `contrato.EsforcoPilar.no_nucleo`), com a 2ª ordem
incluída (Md,tot) nas seções de verificação.

- 17.3.5.3.1: As ≥ As,mín = 0,15·Nd/fyd ≥ 0,004·Ac (Nd o maior de compressão entre as combinações);
- 17.3.5.3.2: As ≤ 0,08·Ac, contando a sobreposição nas emendas por traspasse (`emenda_traspasse`: 2·As);
- 18.4.2.1: 10 mm ≤ φ ≤ bmín/8, bmín a menor dimensão transversal (menor largura do contorno convexo);
- 18.4.2.2: espaçamento livre entre barras ≥ máx(20 mm, φ, 1,2·dmáx); espaçamento entre eixos de barras vizinhas no
  perímetro ≤ mín(2·bmín, 400 mm); barra em cada vértice da seção poligonal; seis barras na circular;
  na seção não convexa ou vazada (L, U, vazadas; U.10b2c), bmín é a menor espessura (`arranjo_poligonal.menor_espessura`)
  e as vizinhas são as consecutivas ao longo de cada contorno e de cada furo;
- Seção 17: aproveitamento na superfície de interação com N constante (D-224) ≤ 1 em cada combinação.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.geometria import nucleo

_MENOR_LIVRE_RS = getattr(nucleo.modulo(), "pilar_menor_livre", None)      # PG.78: a mesma conta no núcleo em Rust


@dataclass(frozen=True)
class Verificacao:
    item: str
    ok: bool
    valor: float
    limite: float
    porque: str


def _casco(pontos: np.ndarray, colineares: bool = False) -> np.ndarray:
    """Contorno convexo (cadeia monotônica de Andrew), anti-horário; com `colineares`, mantém os pontos sobre as
    arestas."""
    p = sorted(map(tuple, pontos.tolist() if isinstance(pontos, np.ndarray) else pontos))   # floats do Python (PG.70)
    if len(p) < 3:
        return np.array(p)

    def giro(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    baixo, cima = [], []
    for q in p:
        while len(baixo) >= 2 and (giro(baixo[-2], baixo[-1], q) < 0 if colineares
                                   else giro(baixo[-2], baixo[-1], q) <= 0):
            baixo.pop()
        baixo.append(q)
    for q in reversed(p):
        while len(cima) >= 2 and (giro(cima[-2], cima[-1], q) < 0 if colineares
                                  else giro(cima[-2], cima[-1], q) <= 0):
            cima.pop()
        cima.append(q)
    return np.array(baixo[:-1] + cima[:-1])


def menor_dimensao(secao) -> float:
    """Menor largura do contorno convexo da seção (m): mínimo, sobre as arestas do casco, da extensão na normal."""
    c = _casco(secao.extremos())
    larg = math.inf
    for i in range(len(c)):
        a, b = c[i], c[(i + 1) % len(c)]
        t = b - a
        nrm = np.array([-t[1], t[0]]) / math.hypot(*t)
        proj = c @ nrm
        larg = min(larg, float(proj.max() - proj.min()))
    return larg


def _vizinhas_no_perimetro(barras) -> list[tuple[int, int]]:
    """Pares de barras consecutivas no contorno convexo das barras, com as colineares nas arestas (barras internas,
    fora desse contorno, não entram)."""
    xy = np.array([(b.x, b.y) for b in barras])
    if len(xy) < 3:
        return [(0, 1)] if len(xy) == 2 else []
    casco = _casco(xy, colineares=True)
    # cada ponto do casco é uma das barras: a primeira na posição dele (a de distância zero; PG.70, sem o laço de distâncias)
    primeira: dict = {}
    for k, p in enumerate(xy.tolist()):
        primeira.setdefault(tuple(p), k)
    idx = [primeira[tuple(p)] for p in casco.tolist()]
    return [(idx[i], idx[(i + 1) % len(idx)]) for i in range(len(idx))]


def _vizinhas_nos_aneis(secao, barras, alcance: float) -> list[tuple[int, int]] | None:
    """Seção não convexa ou vazada (U.10b2c): cada barra a até `alcance` de um anel fica nele, na posição do ponto
    mais próximo ao longo do anel; vizinhas = consecutivas em cada anel (barras mais para dentro não entram).
    `alcance` é o maior entre √2·(c + φt + φ) (a barra do vértice reentrante fica a √2·d do vértice) e a tolerância
    de barra no vértice. None quando algum anel fica com menos de duas barras: a face dele não está armada e o
    espaçamento não tem como ser medido (reprova)."""
    aneis = [np.asarray(c, dtype=float) for c in list(secao.contornos) + list(secao.furos)]
    por_anel: dict[int, list[tuple[float, int]]] = {}
    for k, b in enumerate(barras):
        melhor = None
        for ia, c in enumerate(aneis):
            pos = 0.0
            for i in range(len(c)):
                a, f = c[i], c[(i + 1) % len(c)]
                t = f - a
                L = math.hypot(*t)
                s = min(max(float(((b.x, b.y) - a) @ t) / (L * L), 0.0), 1.0)
                dist = math.hypot(b.x - (a[0] + s * t[0]), b.y - (a[1] + s * t[1]))
                if melhor is None or dist < melhor[0] - 1e-12:
                    melhor = (dist, ia, pos + s * L)
                pos += L
        if melhor is not None and melhor[0] <= alcance + 1e-9:
            por_anel.setdefault(melhor[1], []).append((melhor[2], k))
    if len(por_anel) < len(aneis) or any(len(v) < 2 for v in por_anel.values()):
        return None
    pares = []
    for lista in por_anel.values():
        idx = [k for _, k in sorted(lista)]
        if len(idx) >= 2:
            pares += [(idx[i], idx[(i + 1) % len(idx)]) for i in range(len(idx) if len(idx) > 2 else 1)]
    return pares


def chave_dos_aneis(secao) -> tuple:
    """Os contornos e os furos da seção pelo conteúdo exato (tipo, forma e bytes), para guardar o que só depende deles."""
    return tuple(tuple((a.dtype.str, a.shape, a.tobytes()) for a in aneis) for aneis in (secao.contornos, secao.furos))


_FORMAS: dict = {}
_FORMAS_MAX = 256


def _forma(secao) -> tuple[bool, float, float]:
    """(convexa e cheia, bmín, Ac) do contorno da seção. PG.70: guardado pelo conteúdo dos anéis, porque a busca do
    arranjo verifica centenas de armaduras no mesmo contorno."""
    chave = chave_dos_aneis(secao)
    r = _FORMAS.get(chave)
    if r is None:
        casco = _casco(secao.extremos())
        x, y = casco[:, 0], casco[:, 1]
        ac = secao.area
        convexa = (not secao.furos and len(secao.contornos) == 1
                   and 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)) <= ac * (1.0 + 1e-9))
        if convexa:
            bmin = menor_dimensao(secao)
        else:
            from estructo.pilares.arranjo_poligonal import menor_espessura
            bmin = menor_espessura(secao)
        if len(_FORMAS) >= _FORMAS_MAX:
            _FORMAS.clear()
        r = _FORMAS[chave] = (convexa, bmin, ac)
    return r


def _menor_livre(barras) -> tuple[float, tuple | None]:
    """Menor espaçamento livre (mm) entre quaisquer duas barras e o primeiro par que o tem. PG.70: a distância só é
    calculada quando as projeções em x e em y permitem um valor menor (folga de 1e-6 mm para o arredondamento)."""
    livre_min, par = math.inf, None
    d = [(b.x, b.y, b.bitola_mm) for b in barras]
    if _MENOR_LIVRE_RS is not None and (r := _MENOR_LIVRE_RS(d)) is not None:
        return r[0], (barras[r[1]], barras[r[2]])
    for i, (xi, yi, pi) in enumerate(d):
        for j in range(i + 1, len(d)):
            xj, yj, pj = d[j]
            dx, dy, meio = xi - xj, yi - yj, (pi + pj) / 2.0
            alcance = livre_min + meio + 1e-6
            if abs(dx) * 1000.0 > alcance or abs(dy) * 1000.0 > alcance:
                continue
            livre = math.hypot(dx, dy) * 1000.0 - meio
            if livre < livre_min:
                livre_min, par = livre, (i, j)
    return livre_min, None if par is None else (barras[par[0]], barras[par[1]])


ESPACAMENTO_MAXIMO_MM = 400.0      # 18.4.2.2, entre eixos (com 2·bmín)


def limite_dos_eixos(bmin_m: float, maximo_mm: float = ESPACAMENTO_MAXIMO_MM) -> float:
    """Maior distância entre eixos de barras vizinhas (mm): mín(2·bmín; 400) da 18.4.2.2 e o critério, que só pode apertar (D-4539)."""
    return min(2.0 * bmin_m * 1000.0, ESPACAMENTO_MAXIMO_MM, maximo_mm)


def verificar_arranjo(secao, esforcos, *, dmax_agregado_mm: float = 19.0, emenda_traspasse: bool = False,
                      circular: bool = False, cobrimento: float = 0.03, estribo_mm: float = 5.0,
                      tol_vertice: float | None = None, aproveitamento: bool = True,
                      fator_vertice: float = 1.25, taxa_maxima: float = 0.08,
                      espacamento_maximo_mm: float = ESPACAMENTO_MAXIMO_MM) -> list[Verificacao]:
    """Verificações do arranjo da `secao` para `esforcos` = [(nome, N, Mx, My), ...] no sistema do núcleo, com Md,tot.

    `tol_vertice` (m): distância máxima do eixo da barra ao vértice para contar como "barra no vértice"; padrão
    k·√2·(c + φt + φl/2), com k = `fator_vertice` (1,25; critério `pilares_tolerancia_vertice`), o cobrimento c (da
    classe de agressividade do projeto, Tabela 7.2; 0,03 é só o padrão) e o estribo φt (barra encostada no canto do
    estribo; critério de projeto, D-237).
    `aproveitamento=False`: só o detalhamento (os esforços ainda dão o Nd do As,mín); a busca do U.10b verifica as
    seções do lance à parte. `circular`: a seção é circular (seis barras no mínimo em vez de barra por vértice)."""
    from estructo.concreto.secao.elu import aproveitamento_n_constante

    barras = list(secao.barras)
    if not barras:
        raise ValueError("seção sem barras")
    # seção convexa e cheia: bmín = menor largura do contorno convexo e vizinhas no contorno convexo das barras (U.10a);
    # L, U, vazadas e outras não convexas (U.10b2c): bmín = menor espessura e vizinhas ao longo de cada anel
    convexa, bmin, ac = _forma(secao)
    as_ = secao.area_aco
    fyd = min(b.aco.fyd for b in barras)
    phi_max = max(b.bitola_mm for b in barras)
    phi_min = min(b.bitola_mm for b in barras)
    out = []

    nd = max((e[1] for e in esforcos), default=0.0)
    as_min = max(0.15 * max(nd, 0.0) / fyd, 0.004 * ac)
    out.append(Verificacao("17.3.5.3.1", as_ >= as_min - 1e-12, as_, as_min,
                           f"As = {as_ * 1e4:.2f} cm² contra As,mín = máx(0,15·Nd/fyd; 0,4%·Ac) = "
                           f"{as_min * 1e4:.2f} cm²"))
    as_conta = 2.0 * as_ if emenda_traspasse else as_
    # D-2065: `taxa_maxima` = critério `pilares_taxa_maxima` (8 % da 17.3.5.3.2 por padrão; o TQS do escritório usa 9 %)
    out.append(Verificacao("17.3.5.3.2", as_conta <= taxa_maxima * ac + 1e-12, as_conta, taxa_maxima * ac,
                           f"As{' na emenda (2·As)' if emenda_traspasse else ''} = {as_conta * 1e4:.2f} cm² contra "
                           f"{100 * taxa_maxima:g}%·Ac = {taxa_maxima * ac * 1e4:.2f} cm²"))
    out.append(Verificacao("18.4.2.1 (φ mín)", phi_min >= 10.0, phi_min, 10.0, f"menor bitola {phi_min:g} mm ≥ 10 mm"))
    out.append(Verificacao("18.4.2.1 (φ máx)", phi_max <= bmin * 1000.0 / 8.0 + 1e-9, phi_max, bmin * 1000.0 / 8.0,
                           f"maior bitola {phi_max:g} mm ≤ bmín/8 = {bmin * 1000.0 / 8.0:.1f} mm"))

    # espaçamento livre mínimo entre quaisquer duas barras
    livre_min, par = _menor_livre(barras)
    if par is not None:
        lim = max(20.0, max(par[0].bitola_mm, par[1].bitola_mm), 1.2 * dmax_agregado_mm)
        out.append(Verificacao("18.4.2.2 (livre mín)", livre_min >= lim - 1e-9, livre_min, lim,
                               f"menor espaçamento livre {livre_min:.1f} mm ≥ máx(20; φ; 1,2·dmáx) = {lim:.1f} mm"))
    # espaçamento máximo entre eixos de barras vizinhas no perímetro
    if len(barras) >= 2:
        tol_v = (fator_vertice * math.sqrt(2.0) * (cobrimento + (estribo_mm + phi_max / 2.0) / 1000.0)
                 if tol_vertice is None else tol_vertice)
        alcance = max(math.sqrt(2.0) * (cobrimento + (estribo_mm + phi_max) / 1000.0), tol_v)
        pares = _vizinhas_no_perimetro(barras) if convexa else _vizinhas_nos_aneis(secao, barras, alcance)
        smax = math.inf if not pares else max(
            math.hypot(barras[i].x - barras[j].x, barras[i].y - barras[j].y) for i, j in pares) * 1000.0
        lim = limite_dos_eixos(bmin, espacamento_maximo_mm)
        teto = min(ESPACAMENTO_MAXIMO_MM, espacamento_maximo_mm)
        txt = (f"maior distância entre eixos de barras vizinhas {smax:.0f} mm ≤ mín(2·bmín; {teto:g}) = {lim:.0f} mm"
               if math.isfinite(smax) else
               f"face (contorno ou furo) sem duas barras junto dela: espaçamento entre eixos sem medida, limite "
               f"mín(2·bmín; {teto:g}) = {lim:.0f} mm")
        out.append(Verificacao("18.4.2.2 (eixos máx)", smax <= lim + 1e-9, smax, lim, txt))
    if circular:
        out.append(Verificacao("18.4.2.2 (circular)", len(barras) >= 6, len(barras), 6,
                               f"{len(barras)} barras na seção circular (mínimo 6)"))
    else:
        tol = (fator_vertice * math.sqrt(2.0) * (cobrimento + (estribo_mm + phi_max / 2.0) / 1000.0)
               if tol_vertice is None else tol_vertice)
        xy = np.array([(b.x, b.y) for b in barras])
        vert = [v for c in list(secao.contornos) + list(secao.furos) for v in c]     # furos: face interna (U.10b2c)
        v_ = np.array(vert)
        perto = np.hypot(xy[:, 0] - v_[:, :1], xy[:, 1] - v_[:, 1:]).min(axis=1)
        sem = perto[perto > tol]
        out.append(Verificacao("18.4.2.2 (vértices)", not len(sem), len(vert) - len(sem), len(vert),
                               f"{len(vert) - len(sem)} de {len(vert)} vértices com barra a até {tol * 1000:.0f} mm"))

    for nome, n, mx, my in (esforcos if aproveitamento else ()):
        u = aproveitamento_n_constante(secao, n, mx, my)
        out.append(Verificacao(f"17.2 ({nome})", u <= 1.0 + 1e-9, u, 1.0,
                               f"aproveitamento {u:.3f} na superfície de interação com N = {n:.1f} kN (D-224)"))
    return out
