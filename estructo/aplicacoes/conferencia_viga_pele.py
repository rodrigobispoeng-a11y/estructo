"""V.8e: a armadura de pele na conferência da viga (`conferencia_viga`).

Por face lateral, em cada vão, entre as faces dos apoios: 0,10 % da área da alma com h > 60 cm (NBR 6118:2023, 17.3.5.2.3), ou o
ΔAsl da torção naquela face (17.5.1.6 b), o que for maior (D-408). A barra conta na pele se passa da seção ao menos o ℓb,mín
(9.4.2.5); na torção, pela fração de ℓb. Espaçamento de no máximo 20 cm e d/3 com pele (17.3.5.2.3 e 18.3.5), 35 cm só com torção
(18.3.4): a área pedida sobe na razão do espaçamento que passa. O pedido e o limite nunca são mais severos que o detalhe do
cálculo (D-4550). Uma linha por vão, só quando falta."""
from __future__ import annotations

import math

from estructo.aplicacoes import conferencia_viga as cv
from estructo.aplicacoes import conferencia_viga_ferros as vf
from estructo.aplicacoes.conferencia_armadura import LinhaConferencia, area_barra_cm2, arranjo_texto

PASSO = 0.10                # m
S_TORCAO = 35.0             # cm (18.3.4)


def exigencias(ex: dict, res, calculo) -> dict | None:
    """`exigido["pele"]` sem os ferros do desenho; None sem pele nem torção."""
    from estructo.vigas import detalhamento as dt
    from estructo.vigas.armacao import ParametrosArmacao
    ent, pv = res.entrada, res.parametros
    ini, fim = ex["pontas"]
    vaos = []
    for v in ent.vaos:
        bw, h = (x * 100.0 for x in ent.secao_vao(v))
        pele = dt.armadura_pele(bw, h) or 0.0
        torcao = max([0.0] + [t.torcao.asl_face(False) for t in res.cortante if t.vao == v.indice and t.torcao is not None
                              and t.tsd >= ParametrosArmacao().tsd_ruido])
        if pele <= 0.0 and torcao <= 0.0:
            continue
        d = h - pv.cobrimento * 100.0 - pv.phi_estribo / 10.0 - pv.phi_long / 20.0
        trecho = [max(ini, v.apoio_esq.s1 if v.apoio_esq is not None else v.s0),
                  min(fim, v.apoio_dir.s0 if v.apoio_dir is not None else v.s1)]
        # entre as camadas extremas de cima e de baixo, como `detalhamento.armar_pele`
        vaos.append({"vao": v.indice, "s0": float(trecho[0]), "s1": float(trecho[1]), "pele": round(float(pele), 4),
                     "torcao": round(float(torcao), 4), "y0": pv.cobrimento * 100.0 + 2.0, "y1": h - pv.cobrimento * 100.0 - 2.0,
                     "s_max": min(dt.S_PELE_MAX, d / 3.0) if pele > 0.0 else S_TORCAO})
    if not vaos:
        return None
    for v in vaos:
        v["calculo"] = [[round(s, 4), *(round(float(x), 4) for x in _em(ex, calculo, v, s)[:3])] for s in _estacoes(ex, calculo, v)]
    return {"vaos": vaos}


def _da_pele(ex: dict, doc) -> list:
    """[(ferro, x0, x1, ℓb, alturas)]; ℓb de má aderência."""
    ferros = vf.do_desenho(doc)
    ids = ferros.especiais(ex)[0]
    return [(f, *cv._intervalo(f), ex["lb_phi"]["superior"] * f.bitola, ids[i]) for i, f in ferros.lista if i in ids]


def _estacoes(ex: dict, doc, v: dict) -> list[float]:
    n = max(1, math.ceil((v["s1"] - v["s0"]) / PASSO - 1e-6))
    ss = {v["s0"] + (v["s1"] - v["s0"]) * k / n for k in range(n + 1)}
    ss |= {min(max(x + d, v["s0"]), v["s1"]) for _f, x0, x1, _lb, _a in _da_pele(ex, doc) for x, d in ((x0, -1e-3), (x1, 1e-3))}
    return sorted(ss)


def _em(ex: dict, doc, v: dict, s: float) -> tuple[float, float, float, list]:
    """(cm² por face para a pele, cm² para a torção, espaçamento em cm, as barras) em s."""
    pele = torcao = 0.0
    n, niveis, barras = 0, [], []
    for f, x0, x1, lb, alturas in _da_pele(ex, doc):
        dist = min(s - x0, x1 - s)
        fracao = cv._ancorada(dist, lb, f.bitola, True) if dist > 0.0 else 0.0
        if fracao <= 0.0:
            continue
        por_face = f.quantidade // 2
        pele += por_face * area_barra_cm2(f.bitola)
        torcao += por_face * area_barra_cm2(f.bitola) * fracao
        n += por_face
        niveis.append(alturas if alturas and len(alturas) == por_face else None)
        barras.append(f)
    livre = v["y1"] - v["y0"]
    if niveis and all(niveis):
        ys = [v["y0"], *sorted(y for a in niveis for y in a), v["y1"]]
        return pele, torcao, max(b - a for a, b in zip(ys, ys[1:])), barras
    return pele, torcao, livre / (n + 1), barras


def _falta(ex: dict, doc, v: dict, s: float, calculo: list) -> tuple[float, float, list] | None:
    """(adotada, pedida, barras) em s, se falta; `calculo`: a estação do detalhe do cálculo mais perto."""
    _s, pele_c, torcao_c, passo_c = calculo
    pele, torcao, passo, barras = _em(ex, doc, v, s)
    limite = max(v["s_max"], passo_c)
    pior = None
    for tem, pedida, teto in ((pele, v["pele"], pele_c), (torcao, v["torcao"], torcao_c)):
        req = min(pedida, teto)
        if req <= 1e-4:
            continue
        if passo > limite * 1.005:
            req = max(req, tem * passo / limite)
        if cv.falta_ao_longo((s, tem, req)) and (pior is None or req - tem > pior[1] - pior[0]):
            pior = (tem, req, barras)
    return pior


def linhas(doc, ex: dict) -> list[LinhaConferencia]:
    """Por vão, o ponto em que falta mais aço."""
    saida = []
    for v in (ex.get("pele") or {}).get("vaos", ()):
        faltas = []
        for s in _estacoes(ex, doc, v):
            # o que o cálculo tem em s é o da estação dele que tem menos entre as vizinhas
            perto = [c for c in v["calculo"] if abs(c[0] - s) <= PASSO + 1e-6]
            q = _falta(ex, doc, v, s, [s, min(c[1] for c in perto), min(c[2] for c in perto), max(c[3] for c in perto)])
            if q is not None:
                faltas.append((*q, s))
        if faltas:
            tem, req, barras, s = max(faltas, key=lambda q: q[1] - q[0])
            arranjo = " + ".join(arranjo_texto(f.quantidade // 2, f.bitola, None) for f in barras) or "— sem barras"
            saida.append(LinhaConferencia(f"pele_{v['vao']}", f"Vão {v['vao']}, pele (cm² por face)", arranjo, tem, req,
                                          f"pior em {s:.2f} m".replace(".", ",")))
    return saida
