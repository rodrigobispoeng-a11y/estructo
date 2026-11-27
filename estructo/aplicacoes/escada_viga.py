"""D-543: armação das escadas com VIGA INCLINADA, espinha de peixe (viga central, degraus em balanço dos dois lados) e
balanço (viga lateral, degraus em balanço de um lado), pelas regras de detalhamento da rotina de escadas do Eng. Rodrigo
estendidas (pedido de 23/11/2026 20h43 UTC: «em seguida extrapole essas regras de detalhamento para as escadas espinha
de peixe e escada em balanço com viga lateral»). A rotina (lisa.lsp e plissada.lsp 1.9) não tem esses tipos. Sem Qt.

Regras (hipóteses da D-543, a validar):
- a viga inclinada é a laje da lisa com h = h_v e largura b_v: a principal, a negativa do pé, a chegada e o reforço saem
  de `escada_lisa._armar_com_apoios` com o topo da viga (`escadas.topo_da_viga_no_pe`) no lugar da linha dos cantos dos
  degraus (deslocamento `delta`); a quantidade de cada uma é a da rotina na largura da viga, q = 1 + ⌈(b_v − 2c)/s⌉;
  nos patamares a viga segue com a mesma seção até o apoio, como a laje da lisa;
- a distribuição da lisa vira estribo fechado (b_v − 2c) × (h_v − 2c), comprimento da plissada
  ⌈2(a + b) + 2·máx(5 cm; 0,5ø) − 0,05⌉ e quantidade 1 + ⌈(ℓ − 2c)/s⌉ no comprimento inclinado ℓ = L / cos α;
- porta-estribos: 2 barras no topo da viga, de apoio a apoio, ganchos de h_v − 2c para baixo (como a negativa);
- cada degrau: a negativa por cima, 1 + ⌈(p − 2c)/s⌉ barras por degrau, de ponta a ponta com ganchos de placa − 2c
  (espinha) ou da ponta livre até a face de trás da viga − c, com perna para baixo de máx(placa − 2c; ℓb − (b_v − c))
  limitada à altura da viga (balanço); a distribuição embaixo dela, máx(1, ⌊(b − 2c)/s⌋) barras retas de p − 2c por
  degrau (a regra dos círculos da rotina);
- comprimentos: soma dos trechos arredondados para cima (esc:compr-tqs); degraus e estribos agrupados «n×q».
Sem patamar, sem piso de ajuste e sem desnível manual da viga (fora do arranjo, como na lisa).
"""
from __future__ import annotations

import dataclasses
import math
from dataclasses import dataclass, field

from estructo.aplicacoes import escada_lisa as el
from estructo.aplicacoes.escada_plissada import PosicaoPlissada, _comp_estribo
from estructo.modelo import escadas as es


@dataclass
class ArmacaoViga:
    nome: str
    tipo: str
    largura: float          # m, dos degraus
    espessura: float        # m, da placa do degrau (ou o espelho no degrau maciço)
    cobrimento: float
    vao: float
    subida: float
    pecas: list = field(default_factory=list)
    geo: dict = field(default_factory=dict)

    def peca(self, familia: str) -> PosicaoPlissada:
        return next(p for p in self.pecas if p.familia == familia)


FOLGA = 0.001          # m, entre a negativa do degrau e as barras de cima da viga (como as famílias, D-554 item 2)


def _trechos_cm(pts) -> int:
    return sum(el._trechos(pts))


def armar(escada, cobrimento: float, par: el.ParametrosEscada, apoios, fck: float = 20.0) -> ArmacaoViga:
    tipo = es.tipo(escada)
    if not apoios:
        raise el.ForaDoArranjo(f"{escada.nome}: a escada de {tipo.lower()} precisa dos apoios no corte (D-543)")
    if any(abs(d) > 1e-9 for d in es.desniveis_da_viga(escada)):
        raise el.ForaDoArranjo(f"{escada.nome}: viga com desnível manual ainda não tem arranjo (D-543)")
    c = float(cobrimento)
    bv, hv = float(escada.viga_b), es.altura_da_viga(escada)
    b, e, p = float(escada.largura), float(escada.espelho), float(escada.piso)
    placa = es.espessura_do_degrau(escada)
    if bv - 2 * c <= 0 or hv - 2 * c <= 0 or placa - 2 * c <= 0:
        raise el.ForaDoArranjo(f"{escada.nome}: viga ou degrau menor que dois cobrimentos")
    delta = es.topo_da_viga_no_pe(escada, 0.0)
    pseudo = dataclasses.replace(escada, tipo="Lisa", espessura=hv, largura=bv)
    viga = el._armar_com_apoios(pseudo, c, par, tuple(apoios), fck, delta)
    r = viga.rotina
    u = viga.um_sobre_cos
    tg = math.sqrt(max(u * u - 1.0, 0.0))
    L, n = viga.vao, es.numero_de_espelhos(escada)
    s_k = es.inicios_dos_pisos(escada)
    pecas: list[PosicaoPlissada] = []

    def nova(fam, phi, s_, q, comp, pts, grupos=1):
        pecas.append(PosicaoPlissada(len(pecas) + 1, fam, phi, s_, q, int(comp),
                                     tuple((round(x, 6), round(z, 6)) for x, z in pts), grupos))

    # viga: as barras da lisa (sem a distribuição), na ordem da rotina, com os porta-estribos depois da principal
    a = r["a"]
    hk = hv - 2 * c
    y1, y4 = r["topo_i"] - a, r["ne"] - a
    xa, xb = viga.peca("inferior").pontos[0][0], viga.peca("inferior").pontos[-1][0]

    def yT(x):                                         # eixo dos porta-estribos, a `a` do topo da viga
        return delta + x * tg - a * u

    def xT(y):
        return (y - delta + a * u) / tg

    ini = (xa, y1) if xT(y1) >= xa else (xa, yT(xa))
    fim = (xb, y4) if xT(y4) <= xb else (xb, yT(xb))
    pe_pts = [ini]
    if xT(y1) > xa:
        pe_pts.append((xT(y1), y1))
    if xT(y4) < xb:
        pe_pts.append((xT(y4), y4))
    pe_pts.append(fim)
    pe_pts = [(ini[0], ini[1] - hk)] + pe_pts + [(fim[0], fim[1] - hk)]
    for pc in viga.pecas:
        if pc.familia == "distribuicao":
            continue
        nova({"chegada": "viga chegada", "inferior": "viga inferior", "negativa": "viga negativa",
              "reforco": "viga reforço"}[pc.familia], pc.bitola, 0.0, pc.quantidade, pc.comprimento_cm, pc.pontos)
        if pc.familia == "inferior":
            nova("viga porta-estribo", par.bitola_porta_estribo, 0.0, 2, _trechos_cm(pe_pts), pe_pts)
    # estribos da viga
    fe, se = par.bitola_estribo, par.espacamento_estribo
    ae, be = (bv - 2 * c) * 100.0, (hv - 2 * c) * 100.0
    q_est = el._qtd_rotina(L * u - 2 * c, se)
    ret = [(0.0, 0.0), (bv - 2 * c, 0.0), (bv - 2 * c, hv - 2 * c), (0.0, hv - 2 * c)]
    nova("estribo viga", fe, se, q_est, _comp_estribo(ae, be, fe), ret)
    # degraus (seção B-B no meio do degrau do meio, y na largura, + à esquerda da subida; z do corte A-A)
    km = (n - 1) // 2
    sm = 0.5 * (s_k[km] + s_k[km + 1])
    T = (km + 1) * e
    zt = delta + sm * tg                                # topo da viga na seção (vertical)
    zb = zt - hv * u
    fn, sn = par.bitola_negativa, par.espacamento_negativa
    fd, sd = par.bitola_distribuicao, par.espacamento_distribuicao
    ad = c + fn / 2000.0
    hkd = placa - 2 * c
    faixa = es.faixa_da_viga(escada)
    yv0, yv1 = faixa
    if tipo == "Espinha de peixe":
        dg = [(-b / 2 + c, T - ad - hkd), (-b / 2 + c, T - ad), (b / 2 - c, T - ad), (b / 2 - c, T - ad - hkd)]
    else:
        # balanço (Eng. Rodrigo, 27/11/2026, D-554 item 12, «pode fazer»): a negativa do degrau entra na viga POR BAIXO
        # das barras de cima da viga, por dentro do estribo, e desce a perna de ancoragem no meio da largura da viga,
        # no vão entre as barras longitudinais dos dois lados (`colocacao._ys_familias`); antes ela corria na altura
        # das barras de cima (reforço) e descia na face de trás, em cima do ramo do estribo
        lb = el.lb_cm(fck, fn) / 100.0
        fnm, ft = fn / 1000.0, par.bitola_estribo / 1000.0
        f1, fr = par.bitola_principal / 1000.0, par.bitola_reforco / 1000.0
        d_cima = a + max(f1, fn / 1000.0, par.bitola_porta_estribo / 1000.0) / 2.0     # face de baixo das de cima
        if any(pc.familia == "reforco" for pc in viga.pecas):
            d_cima = max(d_cima, a + (f1 + fr) / 2.0 + fr / 2.0)
        d_baixo = c + ft                                # face de cima do ramo de baixo do estribo

        def z_topo(s_):                                 # topo da viga no corte A-A (vertical)
            z = delta + s_ * tg
            z = min(z, r["ne"]) if r["temPS"] else z
            return max(z, r["topo_i"]) if r["temPI"] else z

        def z_fundo(s_):
            z = delta + s_ * tg - hv * u
            z = min(z, r["ne"] - hv) if r["temPS"] else z
            return max(z, r["topo_i"] - hv) if r["temPI"] else z

        # o mesmo desenho em todos os degraus (agrupados «n×q»): a altura (relativa ao topo T do degrau) que passa por
        # baixo das barras de cima em todos, na 1ª negativa de cada degrau (onde o topo da viga é mais baixo), e o
        # fundo da perna acima das barras de baixo na última (onde o fundo é mais alto); a inclinação conta por u
        rel = -ad
        lim = -1e9
        for k in range(n - 1):
            Tk = (k + 1) * e
            rel = min(rel, z_topo(s_k[k] + c + fnm / 2.0) - (d_cima + fnm / 2.0 + FOLGA) * u - Tk)
            lim = max(lim, z_fundo(s_k[k + 1] - c - fnm / 2.0) + (d_baixo + fnm / 2.0) * u - Tk)
        rel = max(rel, -(placa - c - fnm / 2.0))       # dentro da placa do degrau (o arranjo não desce além)
        yb = (yv0 + yv1) / 2.0                          # meio da viga
        ya = -b / 2 + c if yv0 >= b / 2 - 1e-9 else b / 2 - c       # ponta livre (viga à esquerda, +y, ou à direita)
        disp = rel - lim
        perna = min(disp, max(hkd, lb - bv / 2.0))
        gancho = max(hkd - (-ad - rel), 0.0)          # o gancho da ponta livre encurta o que a barra desceu
        dg = [(ya, T + rel - gancho), (ya, T + rel), (yb, T + rel), (yb, T + rel - perna)]
    q_d = el._qtd_rotina(p - 2 * c, sn)
    nova("degrau negativa", fn, sn, q_d * (n - 1), _trechos_cm(dg), dg, n - 1)
    k_dist = el._n_pontos(b - 2 * c, sd)
    k_lados = None
    if tipo == "Espinha de peixe" and es.com_espelho(escada):
        # degrau maciço (Eng. Rodrigo, 27/11/2026, D-554 item 13, «pode fazer»): a distribuição do degrau só fora da
        # largura da viga, de cada lado (por cima da viga ela cruzava o ramo de cima dos estribos)
        k_lados = (el._n_pontos(yv0 + b / 2 - c, sd), el._n_pontos(b / 2 - yv1 - c, sd))
        k_dist = sum(k_lados)
    nova("degrau distribuição", fd, sd, k_dist * (n - 1), el._ceil_rotina((p - 2 * c) * 100.0),
         [(0.0, 0.0), (p - 2 * c, 0.0)], n - 1)
    arm = ArmacaoViga(escada.nome, tipo, b, placa, c, L, viga.subida, pecas)
    arm.geo = {"rotina": r, "delta": delta, "tg": tg, "u": u, "bv": bv, "hv": hv, "faixa": (yv0, yv1), "s_k": s_k,
               "e": e, "p": p, "n": n, "km": km, "sm": sm, "T": T, "zt": zt, "zb": zb, "q_degrau": q_d,
               "k_dist": k_dist, "k_lados": k_lados, "ad": ad, "espelho": es.com_espelho(escada)}
    _ganchos_no_concreto(arm, apoios)
    return arm


def ys_distribuicao(arm, y0: float, y1: float) -> list[float]:
    """Posições (y) da distribuição dos degraus entre `y0` e `y1`, iguais no 2D (seção B-B) e no 3D: igualmente
    espaçadas; na espinha com degrau maciço, só fora da largura da viga, `k_lados` de cada lado, até a face dela
    (D-554 item 13)."""
    g = arm.geo
    k = int(g["k_dist"])

    def faixa(a_, b_, n_):
        return [] if n_ <= 0 else [(a_ + b_) / 2.0] if n_ == 1 else [a_ + (b_ - a_) * i / (n_ - 1) for i in range(n_)]

    if g.get("k_lados"):
        fd = float(arm.peca("degrau distribuição").bitola) / 1000.0
        yv0, yv1 = g["faixa"]
        return faixa(y0, yv0 - fd / 2.0, g["k_lados"][0]) + faixa(yv1 + fd / 2.0, y1, g["k_lados"][1])
    return faixa(y0, y1, k)


def _cruzamentos(polis, s):
    zs = []
    for pol in polis:
        for (ax, az), (bx, bz) in zip(pol, pol[1:] + pol[:1]):
            if abs(bx - ax) > 1e-12 and min(ax, bx) - 1e-9 <= s <= max(ax, bx) + 1e-9:
                zs.append(az + (s - ax) * (bz - az) / (bx - ax))
    return zs


def _ganchos_no_concreto(arm, apoios) -> None:
    """Os ganchos das pontas das barras da viga terminam a c da face do concreto (pedido do Eng. Rodrigo, 23/11/2026:
    «essa dobra para baixo está errada»: com a viga de apoio mais baixa que a inclinada, o gancho de h_v − 2c saía do
    concreto). O comprimento volta a ser a soma dos trechos."""
    from estructo.aplicacoes import escada_viga_desenho as evd
    polis = [evd._faixa_da_viga(arm, apoios)] + [list(a.retangulo()) for a in apoios]
    c = arm.cobrimento
    novas = []
    for p in arm.pecas:
        pts = [list(q) for q in p.pontos]
        if p.familia.startswith("viga") and len(pts) >= 3:
            for i, j in ((0, 1), (-1, -2)):
                e_, n_ = pts[i], pts[j]
                if abs(e_[0] - n_[0]) > 1e-6:
                    continue
                zs = _cruzamentos(polis, e_[0])
                if not zs:
                    continue
                hk = abs(n_[1] - e_[1])
                if e_[1] < n_[1]:
                    lim = min(zs) + c
                    if e_[1] < lim - 1e-4:
                        # não cabe para baixo: o gancho vira para cima, no concreto (como o do pé da principal), se
                        # couber mais para cima do que para baixo
                        cima, baixo = max(zs) - c - n_[1], n_[1] - lim
                        e_[1] = n_[1] + min(hk, cima) if cima > baixo else lim
                else:
                    e_[1] = min(e_[1], max(zs) - c)
            pts_t = tuple((round(x, 6), round(z, 6)) for x, z in pts)
            if pts_t != p.pontos:
                p = dataclasses.replace(p, pontos=pts_t, comprimento_cm=_trechos_cm(pts_t))
        novas.append(p)
    arm.pecas = novas
