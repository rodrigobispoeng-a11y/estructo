"""Negativo da nervurada bidirecional por faixa, como as FAN do TQS (VI.11e3r, 23/12/2026; D-2643). Sem Qt; kN·m, m, cm².

Sobre um apoio (borda ou viga comum a duas lajes) o TQS separa:
- as faixas maciças: a que fica entre a viga paralela e a 1ª fileira de cubetas, a que contorna um furo e a da linha do pilar onde faltam
  cubetas. Cada uma é um retângulo b × h com o momento da linha da grelha dela e a mínima ρmín·b·h;
- as nervuras, cada uma com o momento dela, a mesa tracionada e a compressão embaixo, na largura da nervura. Agrupam-se por comprimento e
  por momento com os percentuais das faixas negativas (`faixas_apoio`, D-2468), cada uma com pelo menos o Md,mín (D-2642) na média.

O Estructo usava o maior momento por metro do lado, quase sempre o da faixa junto da viga, na nervura e no lado inteiro: sobrava aço nas
nervuras e, com a largura tributária no lugar da largura da faixa, faltava nela."""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from estructo.lajes import dimensionamento as dm
from estructo.lajes import faixas as fxs
from estructo.lajes import faixas_apoio as fap
from estructo.lajes import trelicada as tl
from estructo.vigas import flexao as fx

S_MAX, S_MIN, S_MIN_APERTADO = 0.20, 0.08, 0.05       # m: 20.1 e o espaçamento das barras na faixa maciça (D-2552)
LARGURA_CHEIA = 0.95                                  # fração do intereixo a partir da qual a nervura tem a largura toda para as barras
NO_EIXO = 0.25                                        # fração do intereixo: até aí a linha da grelha é a da nervura


@dataclass
class Trecho:
    """Uma nervura (`b` = 0) ou faixa maciça (retângulo b × h) que chega ao apoio."""
    coord: float
    t0: float                        # m, a região dela na largura do lado
    t1: float
    b: float = 0.0
    md: float = 0.0                  # kN·m
    comprimento: float = 0.0         # m, do negativo ao longo da linha

    @property
    def macica(self) -> bool:
        return self.b > 0.0


@dataclass
class NegativoApoio:
    """O negativo de um lado: os trechos e as nervuras agrupadas (kN·m/m, por intereixo)."""
    trechos: list = field(default_factory=list)
    nervuras: fap.ApoioAgrupado | None = None


def trechos_do_apoio(nd, lado: str) -> list[Trecho]:
    """Nervuras e faixas maciças da laje `nd` (`nervurada.DimensionamentoNervurada`) que chegam ao `lado`, em ordem de coordenada e sem
    sobreposição."""
    d, ponta = lado[0], int(lado[1])
    p = nd.painel
    f0, f1 = p.faces("y" if d == "x" else "x")
    g = p.faces(d)[ponta]
    ts = []
    for n in nd.nervuras[d]:
        if n.pontas[ponta] is not None or n.tira_do_pilar:                  # para no furo, ou é a tira, que vem abaixo
            continue
        if not n.faixa:
            ts.append(Trecho(n.coord, f0, f1))
        elif n.eixo is None:                                              # faixa junto do furo
            ts.append(Trecho(n.coord, n.coord - n.faixa / 2, n.coord + n.faixa / 2, n.faixa))
        else:                                                             # junto da viga: a face dela é a borda reta
            meia = (n.b_barras or n.faixa) / 2
            t0 = n.coord - meia if n.coord < (f0 + f1) / 2 else n.coord + meia - n.faixa
            ts.append(Trecho(n.coord, t0, t0 + n.faixa, n.faixa))
    for t in nd.tiras:
        if t.direcao == d and any(abs(u[ponta] - g) < 1e-3 for u in t.trechos):
            ts.append(Trecho(t.coord, t.coord - t.b / 2, t.coord + t.b / 2, t.b))
    ts.sort(key=lambda t: t.coord)
    for a, b in zip(ts, ts[1:]):                                          # a divisa das nervuras: a borda da faixa ou o meio
        if a.macica and b.macica:
            meio = max(a.t1, min(b.t0, (a.t1 + b.t0) / 2))
            a.t1, b.t0 = min(a.t1, meio), max(b.t0, meio)
        elif a.macica or b.macica:
            a.t1 = b.t0 = a.t1 if a.macica else b.t0
        else:
            a.t1 = b.t0 = (a.coord + b.coord) / 2
    return ts


def _kn_m(f) -> float:
    return f.m * (f.base or f.largura)


def momentos_do_apoio(ts: list[Trecho], faixas, intereixo: float) -> list[tuple[float, float]]:
    """[(Md, comprimento)] de cada trecho com as linhas `faixas` da grelha de uma laje: a linha dentro da faixa maciça ou no eixo da nervura vai
    inteira para ela; a que passa entre duas nervuras vai metade para cada uma, como no positivo (D-503). Nenhum momento se perde."""
    md, comp = [0.0] * len(ts), [0.0] * len(ts)
    for f in faixas or ():
        i = min(range(len(ts)), key=lambda k: (max(ts[k].t0 - f.coord, f.coord - ts[k].t1, 0.0), abs(ts[k].coord - f.coord)))
        t, partes = ts[i], [(i, 1.0)]
        if not t.macica and abs(f.coord - t.coord) > NO_EIXO * intereixo:
            j = i + (1 if f.coord > t.coord else -1)
            if 0 <= j < len(ts) and not ts[j].macica and abs(ts[j].coord - t.coord) < 1.5 * intereixo:
                partes = [(i, 0.5), (j, 0.5)]
        for k, parte in partes:
            md[k] += parte * _kn_m(f)
            comp[k] = max(comp[k], f.comprimento)
    return list(zip(md, comp))


def _camada_macica(t: Trecho, lado: str, papel: str, h: float, par: dm.ParametrosLaje, existente: float = 0.0) -> dm.Camada:
    """O negativo do retângulo b × h, por metro da faixa: n barras espalhadas em b, a menor área com 8 ≤ s ≤ 20 cm. `existente`: cm² que já
    cruzam a faixa (as barras são só o que falta, e o aço necessário da camada também)."""
    d = lado[0]
    minima = dm.minima_da_faixa_tqs(h, d, par, h - par.cobrimento - min(par.bitolas) / 2000) if par.minima_md_min_tqs else \
        dm.rho_min_tabela(par.fck) * h * 1e4                                                        # D-4410
    as_min = max(minima * t.b - existente, 0.0)
    for s_min in (S_MIN, S_MIN_APERTADO):
        candidatos = []
        for phi in sorted(q for q in par.bitolas if q <= h * 1000 / 8):
            dd = par.altura_util(h, phi, d) if par.camadas_tqs else h - par.cobrimento - phi / 2000
            r = fx.dimensionar_md(t.b, h, h - dd, par.fck_flexao, -t.md, par.fyk_flexao) if t.md > 1e-9 else None
            if r is not None and (r.armadura_dupla or not math.isfinite(r.as_calc)):
                continue
            as_c = max((float(r.as_calc) if r is not None else 0.0) - existente, 0.0)
            area = dm.area_barra(phi)
            n = max(math.ceil(t.b / S_MAX - 1e-9), math.ceil(max(as_c, as_min) / area - 1e-9))
            s = max(math.floor(t.b / n / 0.005 + 1e-6), 1) * 0.005
            if n == 1 or s >= s_min - 1e-9:
                candidatos.append((round(n * area, 6), n, phi, s, as_c, dd))
        if candidatos:
            break
    else:
        raise tl.ErroTrelicada(f"negativo {lado}: Md = {t.md:.2f} kN·m não cabe na faixa maciça de {t.b * 100:.1f} cm: aumente a altura "
                               "da laje")
    _a, n, phi, s, as_c, dd = min(candidatos)
    largura = f"{t.b * 100:.1f}".replace(".", ",")
    taxa = "maior entre 0,15 %·b·h e o As do Md,mín" if par.minima_md_min_tqs else "ρs ≥ ρmín"
    regra = f"17.3.5.2.1: faixa maciça de {largura} cm, {taxa}" + (", além do que cruza o apoio" if existente > 0 else "")
    return dm.Camada(papel, d, dm.SUPERIOR, lado, t.md / t.b, dd, as_c / t.b, as_min / t.b, regra,
                     phi, s, S_MAX, regioes=((t.t0, t.t1, n),))


def _concentrada(cam: dm.Camada, largura: float, intereixo: float, par: dm.ParametrosLaje, h: float) -> dm.Camada:
    """A camada da nervura que só tem `largura` do intereixo, ao lado de uma faixa maciça: o aço da nervura inteiro nessa largura."""
    k = intereixo / largura
    c = replace(cam, as_calc=cam.as_calc * k, as_min=cam.as_min * k, avisos=[], regioes=(),
                regra_min=cam.regra_min + f"; o aço da nervura concentrado em {largura * 100:.0f} cm, ao lado da faixa sem cubetas")
    c.bitola, c.espacamento, c.avisos = dm.escolher(c.as_necessaria, c.s_max, h * 1000 / 8, par, dm.SUPERIOR)
    return c


def camadas(nd, lado: str, linhas: list, par: dm.ParametrosLaje, papel: str = dm.NEGATIVA_BORDA, minimas=()) -> list[dm.Camada] | None:
    """As camadas do negativo do `lado`, cada uma com as regiões dela: a das nervuras, a dos lados separados e as das faixas maciças que a
    das nervuras não cobre. `linhas`: as linhas da grelha de cada laje do apoio, a de `nd` primeiro; vale o maior momento em cada
    trecho. None sem nervura que chegue ao lado. Guarda o resumo em `nd.negativos_faixas`."""
    d = lado[0]
    sec = nd.secoes[d]
    ts = trechos_do_apoio(nd, lado)
    if not any(not t.macica for t in ts):
        return None
    for faixas in linhas:
        for t, (m, c) in zip(ts, momentos_do_apoio(ts, faixas, sec.intereixo)):
            t.md, t.comprimento = max(t.md, m), t.comprimento + c
    i = sec.intereixo
    vigota = sec.como_vigota()
    borda = papel == dm.NEGATIVA_BORDA

    def da_nervura(m: float) -> dm.Camada:
        return tl.negativo(nd.painel, lado, d, m, vigota, par, borda=borda, papel=papel, minimas=minimas,
                           materiais=(par.fck_flexao, par.fyk_flexao))

    nervuras = [fxs.Faixa(d, t.coord, i, t.md / i, comprimento=t.comprimento) for t in ts if not t.macica]
    if par.negativo_percentuais is not None:
        from estructo.lajes.nervurada import md_minimo
        # o Md,mín da média com o fck do As de flexão (D-2430), como o Mk das faixas das FAN
        piso = md_minimo(sec, par.fck_flexao, negativo=True) if sec.md_min_negativo else 0.0
        ap = fap.agrupar(nervuras, fap.Percentuais(*par.negativo_percentuais), piso / i)
    else:
        ap = fap.ApoioAgrupado([fap.FaixaApoio(tuple(nervuras), max(f.m for f in nervuras), fap.PICO)])
    central = da_nervura(ap.md)
    fap.homogeneizar(ap, central, da_nervura, par.faixas_largura_minima, par.faixas_economia_minima)
    nd.negativos_faixas[lado] = NegativoApoio(ts, ap)

    da_linha = {}                                             # coordenada da nervura → camada dela
    for nome, fs, _t0, _t1 in ap.trechos():
        for f in fs:
            da_linha[f.coord] = ap.lados.get(nome, central)
    saida, do_apoio, saida_estreitas = [], [], []
    for k, t in enumerate(ts):
        if not t.macica:
            largura, ao_lado = t.t1 - t.t0, any(q.macica for q in ts[max(k - 1, 0):k] + ts[k + 1:k + 2])
            if ao_lado and largura < LARGURA_CHEIA * i:           # a faixa maciça da linha do pilar ocupa parte do intereixo dela
                do_apoio.append(_concentrada(da_linha[t.coord], largura, i, par, nd.painel.h))
                saida_estreitas.append((do_apoio[-1], t))
            else:
                do_apoio.append(da_linha[t.coord])
            continue
        cam = _camada_macica(t, lado, papel, nd.painel.h, par)
        vizinhas = [da_linha[q.coord] for q in ts[k - 1:k] + ts[k + 1:k + 2] if not q.macica]
        coberta = next((v for v in vizinhas if v.as_efetiva * t.b >= cam.as_necessaria * t.b - 1e-9), None)
        do_apoio.append(coberta or cam)                       # a armadura das nervuras já basta na faixa: segue por ela
        if coberta is None:
            saida.append(cam)
    das_nervuras = []
    for cam in (central, *ap.lados.values()):
        regioes: list = []
        for t, c in zip(ts, do_apoio):
            if c is not cam:
                continue
            if regioes and abs(regioes[-1][1] - t.t0) < 1e-6:
                regioes[-1][1] = t.t1
            else:
                regioes.append([t.t0, t.t1, 0])
        if regioes:
            cam.regioes = tuple(tuple(r) for r in regioes)
            das_nervuras.append(cam)
    for cam, t in saida_estreitas:
        cam.regioes = ((t.t0, t.t1, 0),)
        das_nervuras.append(cam)
    return _iguais(das_nervuras) + _iguais(saida)


def faltam_nas_macicas(nd, lado: str, linhas: list, par: dm.ParametrosLaje, papel: str, existente: float) -> list[dm.Camada]:
    """Só as faixas maciças do `lado`: o que falta em cada uma além do `existente` (cm²/m) que cruza o apoio inteiro."""
    ts = trechos_do_apoio(nd, lado)
    for faixas in linhas:
        for t, (m, c) in zip(ts, momentos_do_apoio(ts, faixas, nd.secoes[lado[0]].intereixo)):
            t.md, t.comprimento = max(t.md, m), t.comprimento + c
    cams = [_camada_macica(t, lado, papel, nd.painel.h, par, existente * t.b) for t in ts if t.macica]
    return _iguais([c for c in cams if c.as_necessaria > 1e-6])


def _iguais(cams: list[dm.Camada]) -> list[dm.Camada]:
    """Junta as camadas de mesma armadura e mesma seção (as das duas pontas do lado) numa só, com o maior aço necessário delas."""
    saida: list = []
    for c in cams:
        k = next((k for k, q in enumerate(saida) if (q.bitola, q.espacamento, q.regra_min) == (c.bitola, c.espacamento, c.regra_min)), None)
        if k is None:
            saida.append(c)
            continue
        q = saida[k]
        pior = max((q, c), key=lambda k: (round(k.as_necessaria, 6), k.md))        # as duas na mínima: o maior momento
        saida[k] = replace(pior, regioes=tuple(sorted((*q.regioes, *c.regioes))))
    return saida


__all__ = ["NegativoApoio", "Trecho", "camadas", "faltam_nas_macicas", "momentos_do_apoio", "trechos_do_apoio"]
