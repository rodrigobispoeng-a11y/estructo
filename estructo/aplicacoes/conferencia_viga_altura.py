"""V.8d: a altura útil das camadas desenhadas na conferência da viga (`conferencia_viga`).

A área pedida vale para a altura útil com que foi calculada, d_ref. Se as barras desenhadas formam mais camadas, ou são mais
grossas, o centro delas sobe Δ = d_ref − d e cada cm² resiste a menos momento. Com a = λ·x a altura do bloco comprimido que a
área adotada A pede (NBR 6118:2023, 17.2.2), a área que trabalha é r·A, r = 1 − Δ/(d_ref − a): r·F·(d_ref − r·a/2) fica no máximo
em F·(d_ref − Δ − a/2), o momento das barras mais afastadas da face (D-4552). O que passa do limite de x/d (14.6.4.3) não entra no bloco.
As camadas são as do arranjo do detalhamento (18.3.2.2), com a maior bitola das barras. Cada barra entra com a área que já ancorou na
seção, as que mais resistem nas posições mais perto da face (ordem suposta: D-4552, item 1); vale o conjunto de barras que resiste
mais, de modo que uma barra a mais não tira o que as outras já resistiam."""
from __future__ import annotations

from collections.abc import Iterator
from functools import lru_cache


@lru_cache(maxsize=4096)
def _profundidades(n: int, phi: float, largura: float, c: float, phi_t: float, brita: float, vibrador: float) -> tuple[float, ...]:
    """cm, da face tracionada a cada uma das n barras arrumadas em camadas, da mais perto à mais longe."""
    from estructo.vigas import detalhamento as dt
    try:
        return tuple(sorted(b.prof for b in dt.arranjar(n, phi, largura, c, phi_t, brita, vibrador).barras))
    except dt.ErroDetalhamento:                      # uma barra só, ou largura em que nem duas cabem: uma por camada
        passo = phi / 10.0 + dt.espacamentos(phi, brita)[1]
        return tuple(c + phi_t / 10.0 + phi / 20.0 + i * passo for i in range(n))


def dados(ent, pv, par) -> dict:
    """`exigido["concreto"]`: o que a altura útil precisa, sem as seções (`indice`)."""
    from estructo.vigas import armacao as am
    from estructo.vigas import flexao as fx
    conc = fx.concreto(pv.fck, pv.crit)
    da_mesa = am.concreto_da_mesa(ent, pv)
    return {"secoes": [], "c": pv.cobrimento * 100.0, "phi_t": float(pv.phi_estribo), "brita": float(par.brita),
            "vibrador": {f: float(par.vibrador_na(f)) for f in (am.INFERIOR, am.SUPERIOR)},
            "sigma": {am.INFERIOR: min(conc.sigma_cd, da_mesa.sigma_cd), am.SUPERIOR: conc.sigma_cd},       # kN/cm²
            "fyd": pv.fyk / pv.crit.gama_s / 10.0, "bloco_max": conc.lam * conc.xd_lim}


def indice(concreto: dict, secao: tuple) -> int:
    """A posição de (largura das barras, bw, h, bf, hf), em cm, na lista das seções da viga."""
    secao = [round(float(v), 4) for v in secao]
    if secao not in concreto["secoes"]:
        concreto["secoes"].append(secao)
    return concreto["secoes"].index(secao)


def secao_em(ent, x: float, face: str) -> tuple:
    """(largura das barras, bw, h, bf, hf) em cm em x, como a `armacao.capacidade`."""
    from estructo.vigas import armacao as am
    from estructo.vigas.dimensionamento import mesa_flexao
    caixa, h = am.secao_no_ponto(ent, x)
    bw = ent.alma(caixa / 100.0) * 100.0
    if face == am.INFERIOR:
        mesa = mesa_flexao(ent, x, next((a for a in ent.apoios if a.s0 - 1e-9 <= x <= a.s1 + 1e-9), None))
    else:
        mesa = ent.mesa_inf_vao(ent.vao_em(x)) if ent.mesas_inf else None
    abas, hf = (mesa[0] * 100.0, mesa[1] * 100.0) if mesa and 0.0 < mesa[1] * 100.0 < h else (0.0, 0.0)
    return ent.largura_das_barras(caixa / 100.0, face == am.INFERIOR) * 100.0, bw, h, bw + abas, hf


def d_do_pedido(concreto: dict, k: int, face: str, n: int, phi: float, outros: tuple) -> float:
    """cm, d das n barras principais do pedido, nas posições mais afastadas da face, com as outras da face
    (`armacao.arranjo_misto`)."""
    from estructo.vigas import armacao as am
    from estructo.vigas import detalhamento as dt
    largura, _bw, h, _bf, _hf = concreto["secoes"][k]
    try:
        _arr, principais = am.arranjo_misto(n, phi, outros, largura, concreto["c"], concreto["phi_t"], concreto["brita"],
                                            concreto["vibrador"][face])
        return h - sum(b.prof for b in principais) / len(principais)
    except dt.ErroDetalhamento:
        ys = _profundidades(n + outros[0], max(phi, outros[1]), largura, concreto["c"], concreto["phi_t"], concreto["brita"],
                            concreto["vibrador"][face])
        return h - sum(ys[-n:]) / n


def _conjuntos(partes: list[tuple]) -> Iterator[tuple[float, list[float]]]:
    """(maior bitola, [cm² de cada barra]) dos conjuntos a comparar: todas as barras primeiro; depois, até cada bitola, as que mais
    resistem."""
    barras = sorted(((a / n, f.bitola) for f, a, n in partes for _k in range(n)), reverse=True)
    for limite in sorted({phi for _a, phi in barras}, reverse=True):
        ate = [(a, phi) for a, phi in barras if phi <= limite]
        for m in range(len(ate), 0, -1):
            yield max(phi for _a, phi in ate[:m]), [a for a, _phi in ate[:m]]


def fracao(ex: dict, partes: list[tuple], face: str, d_ref: float | None, k: int | None) -> float:
    """r, no máximo 1, das `partes` [(ferro, cm² que trabalham na seção, barras)] (`conferencia_viga._parcelas`)."""
    concreto, tem = ex.get("concreto"), sum(a for _f, a, _n in partes)
    if concreto is None or d_ref is None or tem <= 0.0:
        return 1.0
    largura, bw, h, bf, hf = concreto["secoes"][k]
    melhor = 0.0
    for phi, areas in _conjuntos(partes):
        area = sum(areas)
        if area <= melhor:
            continue
        ys = _profundidades(len(areas), phi, largura, concreto["c"], concreto["phi_t"], concreto["brita"], concreto["vibrador"][face])
        delta = d_ref - h + sum(a * y for a, y in zip(areas, ys)) / area
        if delta > 1e-6:
            forca = area * concreto["fyd"] / concreto["sigma"][face]                   # cm² de concreto comprimido
            bloco = forca / bf if forca <= bf * hf else (forca - (bf - bw) * hf) / bw
            area *= max(0.0, 1.0 - delta / (d_ref - min(bloco, concreto["bloco_max"] * d_ref)))
        melhor = max(melhor, area)
        if melhor >= tem - 1e-9:
            break
    return min(1.0, melhor / tem)
