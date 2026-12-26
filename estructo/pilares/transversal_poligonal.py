"""Cortante e torção do pilar em L, em U, em T e vazado (U.10b2f; NBR 6118:2023 com a Emenda 1:2026, 17.4, 17.5 e
17.7.2; D-303). Geometria como em `secao_avulsa.contorno_poligonal`: caixa b × h, espessuras esp_x (pernas, abas,
alma da T e paredes laterais, medidas em x) e esp_y (perna de baixo, alma da U, mesa da T e paredes de cima e de
baixo, medidas em y).

Cortante (17.4, modelo I) por direção, só com as almas paralelas à cortante:
  Vx (plano x-z, altura b, momento My): bw = esp_y na L, na U e na T (a perna de baixo, a alma ou a mesa); 2·esp_y
  na vazada;
  Vy (plano y-z, altura h, momento Mx): bw = esp_x na L e na T (a perna da esquerda ou a alma); 2·esp_x na U (as
  abas) e na vazada (soma das almas mais externas, como diz a 17.5.1.2 para a vazada). No Vc, M0 = N·W/Ac com o
  menor W/Ac da seção real nas bordas da direção (17.4.2.2), e não o h/6 do retângulo bw × h (que seria contra a segurança na L e na U).
Torção (17.5):
  L e U, seção composta de retângulos (17.5.1.4.2): TSd,i = TSd·ai³·bi/Σ(a³·b) (`vigas.torcao.repartir`) e cada
  retângulo pela seção vazada equivalente (17.5.1.4.1). Retângulos: a perna (ou alma) de baixo b × esp_y inteira e as
  pernas (abas) verticais esp_x × (h − esp_y);
  vazada (17.5.1.4.3): he = menor entre a parede real (mín(esp_x, esp_y)) e A/u da seção cheia de mesmo contorno.
HIPÓTESES CONSERVADORAS (D-303):
  - sem a dispensa da 17.4.1.1.2 c) (o mínimo da 17.4.1.1.1 vale sempre): a tensão do estádio I numa alma com o N da
    seção inteira seria contra a segurança;
  - interação das bielas (17.7.2.2) com a maior TSd,i/TRd2,i dos retângulos em cada direção, e o ramo do estribo com
    a maior A90/s dos retângulos somada à da cortante;
  - vazada: Ae e ue pela linha a m/2 das faces externas, m = máx(esp_x, esp_y, 2·c1) (a menor das linhas médias
    reais ou a dos eixos das barras de canto), com o he da 17.5.1.4.3;
  - Asl de torção não é descontada do arranjo poligonal: com TSd ≠ 0 fica a pendência (a calculadora não dá "atende").
Unidades: kN, m, kN·m; mm nas bitolas.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from estructo.concreto.ancoragem import fctm
from estructo.pilares.transversal import (
    FYWD_MAX,
    TORCAO_RESIDUAL_TRD2,
    Cortante,
    Torcao,
    TransversalCombinacao,
    cortante_modelo_i,
    torcao_modelo_i,
)

FORMAS_POLIGONAIS = ("L", "U", "T", "vazada")


@dataclass(frozen=True)
class GeometriaTransversal:
    forma: str
    b: float
    h: float
    esp_x: float
    esp_y: float
    bw_x: float                    # m, almas paralelas a x (cortante Vx)
    bw_y: float                    # m, almas paralelas a y (cortante Vy)
    retangulos: tuple              # ((a, b), ...) da seção composta; vazio na vazada
    w_ac_x: float = 0.0            # m, menor W/Ac da seção real nas bordas em x (M0 do Vc da cortante Vx, 17.4.2.2)
    w_ac_y: float = 0.0            # m, menor W/Ac nas bordas em y (M0 da cortante Vy)
    caixas: tuple = ()             # (x0, y0, x1, y1) no sistema do centroide, uma por parte da torção (17.7.1.2)
    esp_x2: float = 0.0            # m, U: aba da direita (0 = esp_x; U.10b2k)
    altura_y: float = 0.0          # m, altura da cortante Vy (0 = h); U de abas desiguais: a aba menor (D-303, item 9)

    @property
    def menor(self) -> float:
        """Menor espessura (bmín da 18.4.3 e de φt ≤ bw/10, D-301)."""
        return min(self.esp_x, self.esp_y, self.esp_x2 or self.esp_x)


def geometria_transversal(forma: str, b: float, h: float, esp_x: float, esp_y: float, esp_x2: float = 0.0,
                          h2: float = 0.0) -> GeometriaTransversal:
    """U de abas desiguais (U.10b2k): `esp_x2` e `h2` são a espessura e a altura da aba da direita (0 = as da
    esquerda); bw da Vy = esp_x + esp_x2 e a altura da Vy é a da aba menor (D-303, item 9, CONSERVADOR)."""
    if forma not in FORMAS_POLIGONAIS:
        raise ValueError(f"forma {forma!r} sem cortante poligonal (use {', '.join(FORMAS_POLIGONAIS)})")
    if min(b, h, esp_x, esp_y) <= 0.0:
        raise ValueError("dimensões e espessuras devem ser positivas")
    e2, a2 = (esp_x2 or esp_x, h2 or h) if forma == "U" else (0.0, 0.0)
    if forma == "L":
        geo = GeometriaTransversal(forma, b, h, esp_x, esp_y, esp_y, esp_x, ((b, esp_y), (esp_x, h - esp_y)))
    elif forma == "T":          # fatia 4 de pilares (20/11/2026): mesa b × esp_y em cima, alma esp_x centrada
        geo = GeometriaTransversal(forma, b, h, esp_x, esp_y, esp_y, esp_x, ((b, esp_y), (esp_x, h - esp_y)))
    elif forma == "U":
        geo = GeometriaTransversal(forma, b, max(h, a2), esp_x, esp_y, esp_y, esp_x + e2,
                                   ((b, esp_y), (esp_x, h - esp_y), (e2, a2 - esp_y)), esp_x2=e2,
                                   altura_y=min(h, a2))
    else:
        geo = GeometriaTransversal(forma, b, h, esp_x, esp_y, 2.0 * esp_y, 2.0 * esp_x, ())
    (w_x, w_y), (xc, yc) = _w_ac(forma, b, h, esp_x, esp_y, e2, a2)
    return replace(geo, w_ac_x=w_x, w_ac_y=w_y, caixas=tuple((float(x0 - xc), float(y0 - yc), float(x1 - xc), float(y1 - yc))
                                                            for x0, y0, x1, y1 in _caixas(forma, b, h, esp_x, esp_y, e2, a2)))


def _caixas(forma, b, h, esp_x, esp_y, esp_x2=0.0, h2=0.0) -> tuple:
    """Regiões das barras de cada parte da torção, na ordem de `torcoes` (origem no canto inferior esquerdo). As pernas
    e abas verticais vão até a base: a barra do canto é das duas partes e paga a parcela de cada uma (D-303).
    Vazada: a seção toda."""
    if forma == "L":
        return ((0.0, 0.0, b, esp_y), (0.0, 0.0, esp_x, h))
    if forma == "T":
        xa = (b - esp_x) / 2.0
        return ((0.0, h - esp_y, b, h), (xa, 0.0, xa + esp_x, h))
    if forma == "U":
        e2, a2 = esp_x2 or esp_x, h2 or h
        return ((0.0, 0.0, b, esp_y), (0.0, 0.0, esp_x, h), (b - e2, 0.0, b, a2))
    return ((0.0, 0.0, b, h),)


def _w_ac(forma, b, h, esp_x, esp_y, esp_x2=0.0, h2=0.0) -> tuple[tuple[float, float], tuple[float, float]]:
    """Menor W/Ac da seção real em cada direção: Iy/(xmáx·A) para Vx e Ix/(ymáx·A) para Vy, com a borda mais
    afastada do centroide (o sinal de MSd não é guardado: a borda tracionada mais desfavorável, 17.4.2.2)."""
    from estructo.concreto.secao import Concreto, SecaoConcreto
    from estructo.pilares.secao_avulsa import DadosSecaoAvulsa, contorno_poligonal

    cont, furos = contorno_poligonal(DadosSecaoAvulsa(forma=forma, b=b, h=h, esp_x=esp_x, esp_y=esp_y, esp_x2=esp_x2,
                                                      h2=h2))
    a, _, _, ixx, iyy, _ = SecaoConcreto(Concreto(30.0), cont, furos).momentos_de_area()   # centroide na origem
    xs, ys = [p[0] for p in cont[0]], [p[1] for p in cont[0]]
    # o canto inferior esquerdo da caixa (0, 0) foi levado a (min xs, min ys): o centroide fica em (−min xs, −min ys)
    return (iyy / (max(-min(xs), max(xs)) * a), ixx / (max(-min(ys), max(ys)) * a)), (-min(xs), -min(ys))


def torcao_vazada(*, tsd: float, b: float, h: float, esp_x: float, esp_y: float, c1: float, fck: float,
                  gama_c: float = 1.4, fywk: float = 500.0, gama_s: float = 1.15) -> Torcao:
    """Torção na seção vazada retangular b × h com paredes esp_x (laterais) e esp_y (cima e baixo) (17.5.1.4.3),
    θ = 45° como no modelo I (17.7.2.1)."""
    a_u = b * h / (2.0 * (b + h))                                    # A/u da seção cheia de mesmo contorno
    he = min(esp_x, esp_y, a_u)
    m = max(esp_x, esp_y, 2.0 * c1)                                  # CONSERVADOR (D-303)
    lx, ly = b - m, h - m
    if lx <= 0.0 or ly <= 0.0:
        from estructo.vigas.flexao import ErroEntrada
        raise ErroEntrada("seção vazada sem núcleo para a parede equivalente (17.5.1.4.3)")
    ae, ue = lx * ly, 2.0 * (lx + ly)
    t = abs(tsd)
    fcd = fck * 1000.0 / gama_c
    fywd = min(fywk * 1000.0 / gama_s, FYWD_MAX)
    trd2 = 0.5 * (1.0 - fck / 250.0) * fcd * ae * he                 # 17.5.1.5, sen 2θ = 1
    a90 = t / (2.0 * ae * fywd)                                      # 17.5.1.6 a), cotg θ = 1
    asl = t / (2.0 * ae * fywd)                                      # 17.5.1.6 b), tg θ = 1
    rho = 0.2 * fctm(fck) / min(fywk, 500.0)                         # 17.5.1.2
    txt = (f"vazada: he = mín(parede {min(esp_x, esp_y) * 100:.1f} cm; A/u = {a_u * 100:.2f} cm) = {he * 100:.2f} cm, "
           f"Ae = {ae * 1e4:.1f} cm², ue = {ue * 100:.1f} cm (17.5.1.4.3; Ae pela linha a {m * 50:.1f} cm das faces, "
           f"CONSERVADOR, D-303); TSd = {t:.2f} kN·m; TRd2 = {trd2:.2f} kN·m; A90/s = {a90 * 1e4:.2f} cm²/m por "
           f"ramo; Asl/ue = {asl * 1e4:.2f} cm²/m")
    return Torcao(t, he, ae, ue, False, trd2, a90, asl, rho * he, txt, (lx, ly))


def torcoes(geo: GeometriaTransversal, tsd: float, c1: float, **kw) -> tuple[Torcao, ...]:
    """Torção de cada retângulo (L, U; 17.5.1.4.2) ou da parede da vazada (17.5.1.4.3)."""
    if tsd == 0.0:
        return ()
    if geo.forma == "vazada":
        return (torcao_vazada(tsd=tsd, b=geo.b, h=geo.h, esp_x=geo.esp_x, esp_y=geo.esp_y, c1=c1, **kw),)
    from estructo.vigas.torcao import Retangulo, repartir

    partes = repartir([Retangulo(str(i), a, b) for i, (a, b) in enumerate(geo.retangulos)], abs(tsd))
    return tuple(torcao_modelo_i(tsd=ti, b=r.b, h=r.h, c1=c1, **kw) for r, _, ti in partes)


def transversal_poligonal(sol, geo: GeometriaTransversal, *, phi_t: float, phi_l: float, cobrimento: float,
                          fck: float, gama_c: float = 1.4, fywk: float = 500.0, gama_s: float = 1.15,
                          gama_f_max: float = 1.5, ramos: int = 2,
                          dispensa_pela_cortante: bool = False) -> TransversalCombinacao:
    """`TransversalCombinacao` de uma `SolicitacaoTransversal` na L, na U ou na vazada (para `estribo_do_lance`)."""
    c1 = cobrimento + (phi_t + phi_l / 2.0) / 1000.0
    kw = {"fck": fck, "gama_c": gama_c, "fywk": fywk, "gama_s": gama_s}
    ay = geo.altura_y or geo.h                                       # U de abas desiguais: a aba menor (D-303)
    dx, dy = geo.b - c1, ay - c1                                     # d = h − (c + φt + φℓ/2), barra de canto

    def cortante(vsd, m_sd, bw, altura, d, w_ac) -> Cortante:
        c = cortante_modelo_i(vsd=vsd, n_sd=sol.n, m_sd=m_sd, bw=bw, h=altura, d=d, gama_f_max=gama_f_max,
                              n_gama_1=sol.n_gama_1, w_ac=w_ac, dispensa_pela_cortante=dispensa_pela_cortante, **kw)
        if dispensa_pela_cortante:                                   # D-2282: a dispensa da D-1374 também na L, U e
            return c                                                 # vazada (17.4.1.1.2 c, N de compressão, V ≤ Vc)
        return replace(c, dispensa_minimo=False)                     # CONSERVADOR (D-303) sem o critério

    cx = cortante(sol.vx, sol.my_max, geo.bw_x, geo.b, dx, geo.w_ac_x)
    cy = cortante(sol.vy, sol.mx_max, geo.bw_y, ay, dy, geo.w_ac_y)
    ts = torcoes(geo, sol.t, c1, **kw)
    if dispensa_pela_cortante and ts and all(t.tsd < TORCAO_RESIDUAL_TRD2 * t.trd2 for t in ts):
        ts = ()                     # D-2282: resíduo de torção desprezado, como no retângulo (D-1374) e nas vigas
    t_rel = max((t.tsd / t.trd2 for t in ts), default=0.0)
    a90 = max((t.a90_s for t in ts), default=0.0)

    def por_ramo(c: Cortante) -> float:                             # 17.7.2.3 com o mínimo da 17.4.1.1.1; com a
        minimo = c.asw_s_min / ramos if (ts or not c.dispensa_minimo) else 0.0   # dispensa só sem torção (D-2282)
        return max(c.asw_s_calc / ramos + a90, minimo)

    def s_max(interacao: float, d: float) -> float:                  # 18.3.3.2 com a interação (D-239)
        return min(0.6 * d * 1000.0, 300.0) if interacao <= 0.67 else min(0.3 * d * 1000.0, 200.0)

    ix, iy = abs(sol.vx) / cx.vrd2 + t_rel, abs(sol.vy) / cy.vrd2 + t_rel
    governante = max(ts, key=lambda t: t.a90_s) if ts else None
    return TransversalCombinacao(sol.combinacao, cx, cy, governante, ix, iy, por_ramo(cx), por_ramo(cy),
                                 s_max(ix, dx), s_max(iy, dy), ts)


def _delta_u(pts) -> tuple[list[int], list[float]]:
    """(ordem, Δu) das barras `pts` no contorno do retângulo dos eixos delas (o contorno de Ae pelas barras de canto,
    17.5.1.4.1): cada barra vai ao lado mais próximo, a posição é a distância percorrida no contorno (anti-horário a
    partir do canto inferior esquerdo) e Δu é a metade dos trechos às duas vizinhas."""
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
    w, h = x1 - x0, y1 - y0
    perim = 2.0 * (w + h)

    def pos(p):
        x, y = p
        lados = [(y - y0, x - x0), (x1 - x, w + (y - y0)), (y1 - y, w + h + (x1 - x)), (x - x0, 2 * w + h + (y1 - y))]
        return min(lados)[1]
    s = [pos(p) for p in pts]
    ordem = sorted(range(len(pts)), key=lambda k: s[k])
    n = len(ordem)
    if n == 1 or perim <= 0.0:
        return ordem, [1.0] * n
    gap = [(s[ordem[(k + 1) % n]] - s[ordem[k]]) % perim for k in range(n)]
    return ordem, [(gap[k - 1] + gap[k]) / 2.0 for k in range(n)]


def secao_sem_torcao_poligonal(secao, caixas, asl, tol: float = 1e-6):
    """Seção para as solicitações normais com a Asl de torção descontada das barras (17.7.1.2), L, U e vazada
    (U.10b2g). A Asl de cada parte (`asl[i]`, m²) sai das barras dentro da caixa dela (`caixas[i]`, sistema do
    centroide) com área proporcional ao trecho Δu de cada barra (17.5.1.6: ω·Asl/Δu constante na parte), medido no
    contorno do retângulo dos eixos das barras da parte (`_delta_u`), e a barra paga asl[i]·Δu/ΣΔu (D-303). Uma barra em duas caixas paga as duas partes. Também nas comprimidas (sem a 17.7.1.3:
    CONSERVADOR, D-239). Barra consumida: ValueError."""
    if not any(a > 0.0 for a in asl):
        return secao
    barras = list(secao.barras)
    resta = [b.area for b in barras]
    for (x0, y0, x1, y1), a in zip(caixas, asl):
        if a <= 0.0:
            continue
        dentro = [i for i, b in enumerate(barras) if x0 - tol <= b.x <= x1 + tol and y0 - tol <= b.y <= y1 + tol]
        if not dentro:
            raise ValueError("parte da seção sem barra para a Asl de torção (17.7.1.2)")
        ordem, du = _delta_u([(barras[i].x, barras[i].y) for i in dentro])
        ordem = [dentro[k] for k in ordem]
        n = len(ordem)
        soma = sum(du)
        for k, i in enumerate(ordem):
            resta[i] -= a * (du[k] / soma if soma > 0.0 else 1.0 / n)
    novas = []
    for b, r in zip(barras, resta):
        phi = math.sqrt(4.0 * max(r, 0.0) / math.pi) * 1000.0
        if phi < 3.0:
            raise ValueError(f"a torção consome a barra em ({b.x:.3f}; {b.y:.3f}) (17.7.1.2)")
        novas.append(replace(b, bitola_mm=phi) if r < b.area else b)
    return replace(secao, barras=novas)
