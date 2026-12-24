"""A seção que trabalha na viga pré-moldada (PRE.6d, D-2920 e D-2921): a peça I, T, L, calha ou retangular mais o concreto
moldado no local sobre ela. Sem Qt.

Coordenadas como em `secoes_pecas`: u da direita para a esquerda e v do fundo da peça para cima, em m. O concreto do local
é menos rígido que o da peça: na flexão vertical a largura dele entra multiplicada por n = Ecs do local/(κ·Ecs da peça),
como o TQS faz na capa da viga solidarizada (κ = 2 no padrão). A área é a de verdade, e a mesa que só colabora (a da
capa e a da laje) fica fora da torção e da flexão lateral. As propriedades saem do teorema de Green e dos eixos
paralelos (Gere & Goodno, Mecânica dos Materiais, apêndice de propriedades de áreas planas).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.geometria import secoes as sec
from estructo.geometria import secoes_pecas as sp

TOL = 1e-6
Faixa = tuple[float, float, float, float]           # u0, u1, v0, v1


@dataclass(frozen=True)
class SecaoComposta:
    """Propriedades para a análise e as medidas da seção equivalente do dimensionamento, em m."""
    area: float                     # a de verdade
    iy: float                       # flexão vertical, com o concreto do local reduzido por n
    iz: float                       # flexão lateral, sem a mesa colaborante
    j: float                        # torção, idem
    zc: float                       # do topo ao centroide de iy
    h: float                        # altura total
    bw: float                       # alma; na calha, as duas paredes
    esquerda: tuple[float, float]   # (largura, espessura) da aba de cima, fora da alma
    direita: tuple[float, float]
    b_fundo: float                  # largura da face de baixo, onde ficam as barras do positivo
    b_topo: float                   # largura da face de cima dentro da caixa da viga
    w_inf: float                    # m³, módulo de resistência da seção bruta, sem reduzir o concreto do local
    w_sup: float
    perimetro: float                # exposto ao ar
    com_local: bool                 # há concreto do local na mesa
    h_peca: float
    area_peca: float                # sem a mesa da laje
    mesa_fundo: float               # espessura da mesa de baixo com a largura `b_fundo` inteira
    envolve_fundo: float            # espessuras das mesas de baixo e de cima, na largura `b_fundo` e na `b_topo`, com a
    envolve_topo: float             # mísula somada: o concreto em volta das barras da face


def faixas_da_capa(viga, contorno) -> list[Faixa]:
    """O concreto do local sobre a peça: a parte de baixo, com a largura da alma da capa, e a mesa (uma faixa só quando
    têm a mesma largura). Em branco, a largura da face de cima da peça."""
    altura, mesa = sp.altura_da_capa(viga), float(viga.capa_h)
    if altura <= TOL:
        return []
    topo = max(v for _u, v in contorno)
    us = [u for u, v in contorno if v > topo - TOL]

    def centrada(largura) -> tuple[float, float]:
        if largura is None:
            return min(us), max(us)
        centro = (min(us) + max(us)) / 2
        return centro - float(largura) / 2, centro + float(largura) / 2
    alma = centrada(viga.capa_alma_b)
    aba = alma if viga.capa_b is None else centrada(viga.capa_b)
    if max(abs(x - y) for x, y in zip(alma, aba)) <= TOL:
        return [(*alma, topo, topo + altura)]
    return [(u0, u1, v0, v1) for u0, u1, v0, v1 in ((*alma, topo, topo + altura - mesa),
                                                    (*aba, topo + altura - mesa, topo + altura))
            if v1 - v0 > TOL and u1 - u0 > TOL]


def compor(contorno, forma: str = sp.RETANGULAR, alma_da_peca: float = 0.0, capa=(), abas_da_laje=((0.0, 0.0), (0.0, 0.0)),
           n: float = 1.0) -> SecaoComposta:
    """`contorno`: a peça na caixa b × h; `capa`: `faixas_da_capa` da viga solidarizada, a última é a mesa;
    `abas_da_laje`: (largura, espessura) da mesa da laje à esquerda e à direita, com o topo no da peça, usadas só sem capa;
    `alma_da_peca`: a espessura de cada parede da calha."""
    capa = list(capa)
    b, h_peca = max(u for u, _v in contorno), max(v for _u, v in contorno)
    alma_capa, mesas = [], []
    if capa:
        alma_capa, mesas = ([], capa) if len(capa) == 1 else (capa[:-1], capa[-1:])
    else:
        (be, he), (bd, hd) = abas_da_laje
        mesas = [(u0, u1, h_peca - hf, h_peca) for u0, u1, hf in ((b, b + be, he), (-bd, 0.0, hd))
                 if u1 - u0 > TOL and hf > TOL]
    h = max([h_peca, *(f[3] for f in capa)])

    a_p, uc_p, vc_p, iy_p, iz_p, _iyz = sec._poligono(list(contorno))
    peca = (a_p, uc_p, vc_p, iy_p, iz_p)
    locais, da_alma = [_retangulo(f) for f in (*alma_capa, *mesas)], [_retangulo(f) for f in alma_capa]
    _a, vc, iy = _juntar([(1.0, peca), *((n, x) for x in locais)], 2, 3)
    _a, _uc, iz = _juntar([(1.0, peca), *((n, x) for x in da_alma)], 1, 4)
    _a, vb, ib = _juntar([(1.0, peca), *((1.0, x) for x in locais)], 2, 3)
    j = sec.propriedades_poligono(list(contorno)).j + n * sum(sec.j_retangulo(u1 - u0, v1 - v0) for u0, u1, v0, v1 in alma_capa)

    a0, a1 = _alma(contorno)
    paredes = forma == sp.CALHA
    bw = 2.0 * alma_da_peca if paredes else a1 - a0
    bw = min([bw, *(u1 - u0 for u0, u1, *_ in capa)])               # a capa mais estreita que a alma limita a seção
    if capa or forma not in (sp.RETANGULAR, sp.CALHA):
        esquerda, direita = _abas_de_cima(contorno, capa, h, a0, a1, bw, paredes)
    else:
        esquerda, direita = ((x, hf) if x > TOL and hf > TOL else (0.0, 0.0) for x, hf in abas_da_laje)
    fundo = [u for u, v in contorno if v < TOL]
    topo = mesas[-1][:2] if capa else [f([u for u, v in contorno if v > h_peca - TOL]) for f in (min, max)]
    b_topo = bw if paredes and not capa else min(topo[1], b) - max(topo[0], 0.0)      # a calha é aberta em cima
    perimetro = sum(math.dist(p, q) for p, q in zip(contorno, (*contorno[1:], contorno[0])))
    embaixo = max(u for u, v in contorno if v > h_peca - TOL) - min(u for u, v in contorno if v > h_peca - TOL)
    for u0, u1, v0, v1 in (*alma_capa, *mesas):      # menos o contato com o que está embaixo (a aba da laje, ao lado)
        perimetro += 2.0 * (u1 - u0 + v1 - v0) - 2.0 * (min(u1 - u0, embaixo) if capa else v1 - v0)
        embaixo = u1 - u0
    return SecaoComposta(a_p + sum(x[0] for x in locais), iy, iz, j, h - vc, h, bw, esquerda, direita,
                         max(fundo) - min(fundo), b_topo, ib / vb, ib / (h - vb), perimetro, bool(locais), h_peca,
                         a_p + (sum(x[0] for x in locais) if capa else 0.0), *_mesas_das_faces(contorno, capa, max(fundo) - min(fundo), b_topo, bw))


def _mesas_das_faces(contorno, capa, b_fundo: float, b_topo: float, bw: float) -> tuple[float, float, float]:
    """`mesa_fundo`, `envolve_fundo` e `envolve_topo`, com a largura de concreto de cada nível (sem o vazio da calha)."""
    larguras = [(*(sum(b - a for a, b in zip(us[::2], us[1::2])) for us in lados), v0, v1) for lados, v0, v1 in _lados(contorno)]
    medias = [(0.5 * (w0 + w1), v0, v1) for w0, w1, v0, v1 in larguras] + [(u1 - u0, v0, v1) for u0, u1, v0, v1 in capa]
    inteira = 0.0
    for w0, w1, v0, v1 in larguras:
        if min(w0, w1) < b_fundo - TOL:
            break
        inteira = v1

    def envolve(partes, largura: float) -> float:
        soma = 0.0
        for w, v0, v1 in partes:
            if w <= bw + TOL or largura <= bw + TOL:
                break
            soma += (min(w, largura) - bw) * (v1 - v0) / (largura - bw)
        return soma
    return inteira if b_fundo > bw + TOL else 0.0, envolve(medias, b_fundo), envolve(reversed(medias), b_topo)


def _retangulo(f: Faixa) -> tuple:
    u0, u1, v0, v1 = f
    b, h = u1 - u0, v1 - v0
    return b * h, (u0 + u1) / 2, (v0 + v1) / 2, b * h ** 3 / 12.0, h * b ** 3 / 12.0


def _juntar(partes, centro: int, inercia: int) -> tuple[float, float, float]:
    """(área, centroide, inércia) das partes ponderadas, pelos eixos paralelos."""
    area = sum(k * p[0] for k, p in partes)
    c = sum(k * p[0] * p[centro] for k, p in partes) / area
    return area, c, sum(k * (p[inercia] + p[0] * (p[centro] - c) ** 2) for k, p in partes)


def _camadas(contorno) -> list[Faixa]:
    """(u0, u1, v0, v1) entre os níveis dos vértices, com a menor largura de cada camada (a da alma, na mísula)."""
    return [(max(us[0] for us in lados), min(us[-1] for us in lados), v0, v1) for lados, v0, v1 in _lados(contorno)]


def _lados(contorno) -> list[tuple]:
    """((us embaixo, us em cima), v0, v1) de cada camada entre os níveis dos vértices: onde o contorno a cruza, em ordem."""
    niveis = sorted({round(v, 9) for _u, v in contorno})
    saida = []
    for v0, v1 in zip(niveis, niveis[1:]):
        if v1 - v0 <= TOL:
            continue
        lados = []
        for v in (v0, v1):
            us = [p[0] + (q[0] - p[0]) * (v - p[1]) / (q[1] - p[1]) for p, q in zip(contorno, (*contorno[1:], contorno[0]))
                  if min(p[1], q[1]) <= v0 + TOL and max(p[1], q[1]) >= v1 - TOL]
            lados.append(tuple(sorted(us)))
        saida.append((tuple(lados), v0, v1))
    return saida


def _alma(contorno) -> tuple[float, float]:
    u0, u1, *_ = min(_camadas(contorno), key=lambda f: round(f[1] - f[0], 6))
    return u0, u1


def _abas_de_cima(contorno, capa, h: float, a0: float, a1: float, bw: float, paredes: bool) -> tuple:
    """A aba de cada lado como um retângulo do topo para baixo que, em qualquer profundidade, não tem mais área que a
    aba real: a mesa da capa e a da peça podem ter larguras diferentes. A mísula fica de fora. A favor da segurança."""
    if paredes:                                      # na calha só a capa liga as duas paredes por cima
        lado = [((u1 - u0 - bw) / 2.0, v0, v1) for u0, u1, v0, v1 in reversed(capa)]
        return (_aba(lado, h),) * 2
    partes = sorted([*_camadas(contorno), *capa], key=lambda f: -f[3])
    # onde a capa não cobre a alma toda (a da L fica na borda), a aba do outro lado perde o que falta na alma
    return (_aba([(u1 - a1 + min(0.0, a0 - u0), v0, v1) for u0, u1, v0, v1 in partes], h),
            _aba([(a0 - u0 + min(0.0, u1 - a1), v0, v1) for u0, u1, v0, v1 in partes], h))


def _aba(lado, h: float) -> tuple[float, float]:
    melhor, area, menor = (0.0, 0.0), 0.0, math.inf
    for largura, v0, v1 in lado:
        if largura <= TOL:
            break
        area += largura * (v1 - v0)
        prof = h - v0
        menor = min(menor, area / prof)
        if menor * prof > melhor[0] * melhor[1] + 1e-12:
            melhor = (menor, prof)
    return melhor
