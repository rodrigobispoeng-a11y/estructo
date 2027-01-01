"""V.8d: a altura útil das camadas desenhadas na conferência da viga (`conferencia_viga`).

A área pedida vale para a altura útil com que foi calculada, d_ref. Se as barras desenhadas formam mais camadas, ou são mais
grossas, o centro delas sobe Δ = d_ref − d e cada cm² resiste a menos momento. Com a = λ·x a altura do bloco comprimido que a
área adotada A pede (NBR 6118:2023, 17.2.2), a área que trabalha é r·A, r = 1 − Δ/(d_ref − a): r·F·(d_ref − r·a/2) fica no máximo
em F·(d_ref − Δ − a/2), o momento das barras mais afastadas da face (D-4552). O que passa do limite de x/d (14.6.4.3) não entra no bloco.
As camadas são as do arranjo do detalhamento (18.3.2.2), com todas as barras da face que passam na seção e a maior bitola delas."""
from __future__ import annotations

from functools import lru_cache

FOLGA_PONTA = 0.02          # m, a de `conferencia_viga`


@lru_cache(maxsize=4096)
def _centro(n: int, phi: float, largura: float, c: float, phi_t: float, brita: float, vibrador: float) -> float:
    """cm, da face tracionada ao centro das n barras arrumadas em camadas."""
    from estructo.vigas import detalhamento as dt
    try:
        arranjo = dt.arranjar(n, phi, largura, c, phi_t, brita, vibrador)
        return sum(b.prof for b in arranjo.barras) / n
    except dt.ErroDetalhamento:                      # uma barra só, ou largura em que nem duas cabem: uma por camada
        passo = phi / 10.0 + dt.espacamentos(phi, brita)[1]
        return c + phi_t / 10.0 + phi / 20.0 + (n - 1) / 2.0 * passo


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
        return h - _centro(n + outros[0], max(phi, outros[1]), largura, concreto["c"], concreto["phi_t"], concreto["brita"],
                           concreto["vibrador"][face])


def fracao(ex: dict, barras: list, face: str, s: float, d_ref: float | None, k: int | None, area: float) -> float:
    """r, no máximo 1, para a `area` (cm²) que trabalha em s; `barras`: as da face (`conferencia_viga._barras`)."""
    concreto = ex.get("concreto")
    if concreto is None or d_ref is None or area <= 0.0:
        return 1.0
    aqui = [f for _i, f, x0, x1, _lb in barras if x0 - FOLGA_PONTA <= s <= x1 + FOLGA_PONTA]
    n = sum(f.quantidade for f in aqui)
    if not n:
        return 1.0
    largura, bw, h, bf, hf = concreto["secoes"][k]
    delta = d_ref - h + _centro(n, max(f.bitola for f in aqui), largura, concreto["c"], concreto["phi_t"], concreto["brita"],
                                concreto["vibrador"][face])
    if delta <= 1e-6:
        return 1.0
    forca = area * concreto["fyd"] / concreto["sigma"][face]                           # cm² de concreto comprimido
    a = forca / bf if forca <= bf * hf else (forca - (bf - bw) * hf) / bw
    braco = d_ref - min(a, concreto["bloco_max"] * d_ref)
    return max(0.0, 1.0 - delta / braco)
