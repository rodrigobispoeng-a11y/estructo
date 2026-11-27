"""D-542: armação da escada PLISSADA pela rotina de escadas do Eng. Rodrigo para o AutoCAD (plissada.lsp 1.9, pedido de
23/11/2026 20h34 UTC: «faça também os detalhes de escada plissada», seguindo fielmente a rotina). Sem Qt.

A rotina (fora do repositório; `pl:lance`, `pl:posicoes`, `pl:desenha-item`), um lance, coordenadas em cm com x = X1 na
face do 1º espelho e y = 0 no piso de baixo:
- cada espelho e cada piso tem estribo fechado (h − 2c × altura/largura, a eixo a c das faces); o do 1º espelho sai
  com viga sob o 1º degrau ou laje de piso no pé, o do último com laje de piso no topo; espelhos agrupados pela altura;
- em cada dobra, 3 barras transversais nos cantos do quadrado comum aos dois estribos (sem o canto interno);
- nas pontas, duas barras que cruzam na dobra (o canto reentrante faz laço, o saliente dobra direto), conforme o apoio:
  0 patamar com viga, 1 patamar livre, 2 viga sob o 1º degrau / no topo, 3 laje de piso (ancoragem `la`);
- transversais dos patamares a cada `sp`, da face do degrau para fora;
- comprimentos: barras ⌈ℓ − 0,05⌉ (cm, o total); estribo 2(a + b) + 2·máx(5 cm; 5Ø) e ⌈ − 0,05⌉;
  quantidades máx(2, ⌈(b − 2c)/s⌉); transversais das dobras 3 × nº de dobras, sem espaçamento.

Ordem das posições (a da rotina): pontas de baixo (2), estribos dos espelhos (um por altura), estribo dos pisos,
pontas de cima (2), transversais das dobras, transversais dos patamares.

Apoios do Estructo (corte A-A, `escada_apoios`): viga no pé até a face de trás do 1º espelho (s1 ≥ 0) = viga sob o
1º degrau (2); viga recuada com laje entre ela e o lance = patamar com viga (0); só laje = laje de piso (3). No topo:
viga a menos de h do último espelho = viga no topo (2); recuada com laje = patamar com viga (0); só laje = laje de piso
(3). O patamar livre (1) não aparece no modelo (não há laje de escada sem apoio).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.aplicacoes import escada_lisa as el
from estructo.modelo import escadas as es


@dataclass(frozen=True)
class PosicaoPlissada:
    marca: int
    familia: str            # "ponta inferior", "estribo espelho", "estribo piso", "ponta superior", "transversal",
    #                         "transversal patamar"
    bitola: float           # mm
    espacamento: float      # m (0 nas transversais das dobras)
    quantidade: int
    comprimento_cm: int
    pontos: tuple           # m: forma no corte (pontas e estribos: no corte; transversais: reta local)
    grupos: int = 1         # estribos: quantos espelhos (pisos) com a mesma forma


@dataclass
class ArmacaoPlissada:
    nome: str
    largura: float
    espessura: float
    cobrimento: float
    vao: float
    subida: float
    pecas: list = field(default_factory=list)
    geo: dict = field(default_factory=dict)        # geometria da rotina, em m e (s, z) do corte

    def peca(self, familia: str) -> PosicaoPlissada:
        return next(p for p in self.pecas if p.familia == familia)


def _ceil(x):
    return el._ceil_rotina(x)


def _compr(pts) -> float:
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))


def _comp(pts) -> int:
    """pl:comp: ⌈ℓ − 0,05⌉ (cm)."""
    return _ceil(_compr(pts) - 0.05)


def _comp_estribo(a, b, fi_mm) -> int:
    """pl:comp-estribo: perímetro + 2 ganchos de máx(5 cm; 5Ø) (cm)."""
    return _ceil(2.0 * (a + b) + 2.0 * max(5.0, 0.5 * fi_mm) - 0.05)


def _qtd(larg, s, cc) -> int:
    return max(2, _ceil((larg - 2.0 * cc) / s))


def _ret(x1, y1, x2, y2):
    return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]


def tipos_dos_apoios(escada, apoios, h: float, L: float) -> dict:
    """ti/ts da rotina e as medidas (m) a partir dos apoios do corte A-A."""
    vi, _ti, li = el._apoios_da_ponta(apoios, "Início")
    vf, _tf, lf = el._apoios_da_ponta(apoios, "Fim")
    r = {}
    if vi is not None:
        if vi.s1 >= -1e-6:
            r.update(ti=2, bI=vi.s1 - vi.s0, hI=vi.altura, LI=0.0)
        else:
            r.update(ti=0, bI=vi.s1 - vi.s0, hI=vi.altura, LI=-vi.s1)
    elif li:
        r.update(ti=3, bI=0.0, hI=0.0, LI=0.0)
    else:
        raise el.ForaDoArranjo(f"{escada.nome}: plissada sem apoio no pé no corte A-A")
    if vf is not None:
        if vf.s0 <= L + h + 1e-6:
            r.update(ts=2, bS=vf.s1 - (L + h), hS=vf.altura, LS=0.0)
        else:
            r.update(ts=0, bS=vf.s1 - vf.s0, hS=vf.altura, LS=vf.s0 - L)
    elif lf:
        r.update(ts=3, bS=0.0, hS=0.0, LS=0.0)
    else:
        raise el.ForaDoArranjo(f"{escada.nome}: plissada sem apoio no topo no corte A-A")
    return r


def armar(escada, cobrimento: float, par: el.ParametrosEscada, apoios) -> ArmacaoPlissada:
    if es.tipo(escada) != "Plissada":
        raise el.ForaDoArranjo(f"{escada.nome}: não é plissada")
    if es.indice_do_patamar(escada) is not None or len(es.trechos_da_linha(escada)) != 1:
        raise el.ForaDoArranjo(f"{escada.nome}: plissada com patamar ou pisos diferentes ainda não tem arranjo")
    if not apoios:
        raise el.ForaDoArranjo(f"{escada.nome}: plissada sem apoios no corte A-A")
    hh, bb, cc = float(escada.espessura) * 100, float(escada.largura) * 100, float(cobrimento) * 100
    pp, ee = float(escada.piso) * 100, float(escada.espelho) * 100
    L = es.comprimento(escada)
    nn = es.numero_de_espelhos(escada)
    if hh - 2.5 * cc <= 0 or bb - 2 * cc <= 0:
        raise el.ForaDoArranjo(f"{escada.nome}: espessura ou largura pequena para o cobrimento")
    ap = tipos_dos_apoios(escada, apoios, hh / 100, L)
    ti, ts = ap["ti"], ap["ts"]
    bI, hI, LI = ap["bI"] * 100, ap["hI"] * 100, ap["LI"] * 100
    bS, hS, LS = ap["bS"] * 100, ap["hS"] * 100, ap["LS"] * 100
    fe, se = par.bitola_principal, par.espacamento_principal * 100
    fa, sa = par.bitola_negativa, par.espacamento_negativa * 100
    ft, fp, sp = par.bitola_transversal, par.bitola_patamar, par.espacamento_patamar * 100
    la, lg = par.ancoragem_laje * 100, par.perna_viga * 100
    dd = hh - 2.0 * cc
    y0 = 0.0
    x0 = 0.0

    def lv(j):
        return y0 + (0.0 if j <= 0 else (nn * ee if j >= nn else j * ee))

    LIe = LI if ti in (0, 1) else (la + 15.0 if ti == 3 else 0.0)
    LSe = LS if ts in (0, 1) else (la + 15.0 if ts == 3 else hh)
    X1 = x0 + LIe + (bI if ti == 0 else 0.0) + (bI - hh if ti == 2 else 0.0)
    Xn = X1 + (nn - 1) * pp
    yN = lv(nn)

    def xw(k):
        return X1 + (k - 1) * pp + cc

    def xs(k):
        return X1 + (k - 1) * pp + (hh - cc)

    def yt(j):
        return lv(j) - cc

    def yb(j):
        return lv(j) - hh + cc

    # concreto
    if ti == 0:
        conc = [(X1 - LIe - bI, y0)]
    elif ti == 2:
        conc = [(X1 + hh - bI, y0)]
    else:
        conc = [(X1 - LIe, y0)]
    for k in range(1, nn + 1):
        conc += [(X1 + (k - 1) * pp, lv(k - 1)), (X1 + (k - 1) * pp, lv(k))]
    if ts in (0, 2):
        conc += [(Xn + LSe, yN), (Xn + LSe, yN), (Xn + LSe + bS, yN), (Xn + LSe + bS, yN - hS), (Xn + LSe, yN - hS),
                 (Xn + LSe, yN - hh)]
    else:
        conc += [(Xn + LSe, yN), (Xn + LSe, yN - hh)]
    for k in range(nn, 0, -1):
        conc += [(X1 + (k - 1) * pp + hh, lv(k) - hh), (X1 + (k - 1) * pp + hh, lv(k - 1) - hh)]
    if ti == 0:
        conc += [(X1 - LIe, y0 - hh), (X1 - LIe, y0 - hI), (X1 - LIe - bI, y0 - hI)]
    elif ti == 2:
        conc += [(X1 + hh, y0 - hI), (X1 + hh - bI, y0 - hI)]
    else:
        conc += [(X1 - LIe, y0 - hh)]
    conc = _limpa(conc)
    # estribos
    er, et = [], []
    for k in range(1, nn + 1):
        if not ((k == 1 and ti in (2, 3)) or (k == nn and ts == 3)):
            er.append(_ret(xw(k), yb(k - 1), xs(k), yt(k)))
        if k < nn:
            et.append(_ret(xw(k), yb(k), xs(k + 1), yt(k)))
    # pontas inferiores
    legT, legB, ybv = min(lg, hI - 2 * cc), min(lg, hI - hh), y0 - hI + cc
    if ti in (0, 1):
        xa = (X1 - LIe - bI + cc) if ti == 0 else (X1 - LIe + cc)
        pI = [([(xa, yt(0) - legT)] if ti == 0 else [(xa, yb(0))])
              + [(xa, yt(0)), (xs(1), yt(0)), (xs(1), yb(0)), (xw(1), yb(0)), (xw(1), yt(1)), (xs(1), yt(1))],
              ([(xa, yb(0) - legB)] if ti == 0 else [(xa, yt(0))])
              + [(xa, yb(0)), (xs(1), yb(0)), (xs(1), yt(1)), (xw(1), yt(1))]]
    elif ti == 2:
        pI = [[(xs(2), yt(1)), (xw(1), yt(1)), (xw(1), ybv), (xs(1), ybv)],
              [(xs(2), yb(1)), (xw(1), yb(1)), (xw(1), yt(1)), (xs(1), yt(1)), (xs(1), ybv), (xw(1), ybv)]]
    else:
        pI = [[(xs(2), yt(1)), (xw(1), yt(1)), (xw(1), yb(0)), (xs(1), yb(0)), (xs(1), yt(0)), (xs(1) - la, yt(0))],
              [(xs(1) - la, yb(0)), (xs(1), yb(0)), (xs(1), yt(1)), (xw(1), yt(1)), (xw(1), yb(1)), (xs(2), yb(1))]]
    # pontas superiores
    legT, legB = min(lg, hS - 2 * cc), min(lg, hS - hh)
    if ts in (0, 1, 2):
        xb = (Xn + LSe + bS - cc) if ts in (0, 2) else (Xn + LSe - cc)
        pS = [([(xb, yt(nn) - legT)] if ts != 1 else [(xb, yb(nn))])
              + [(xb, yt(nn)), (xw(nn), yt(nn)), (xw(nn), yb(nn - 1)), (xs(nn), yb(nn - 1))],
              ([(xb, yb(nn) - legB)] if ts != 1 else [(xb, yt(nn))])
              + [(xb, yb(nn)), (xw(nn), yb(nn)), (xw(nn), yt(nn)), (xs(nn), yt(nn)), (xs(nn), yb(nn - 1)),
                 (xw(nn), yb(nn - 1))]]
    else:
        pS = [[(xw(nn - 1), yb(nn - 1)), (xs(nn), yb(nn - 1)), (xs(nn), yt(nn)), (xw(nn), yt(nn)), (xw(nn), yb(nn)),
               (xw(nn) + la, yb(nn))],
              [(xw(nn) + la, yt(nn)), (xw(nn), yt(nn)), (xw(nn), yb(nn - 1)), (xs(nn), yb(nn - 1)),
               (xs(nn), yt(nn - 1)), (xw(nn - 1), yt(nn - 1))]]
    # quadrados das dobras: (x1, y1, x2, y2, canto excluído, lado do rótulo)
    sqs = []
    for k in range(1, nn + 1):
        sqs.append((xw(k), yb(k), xs(k), yt(k), 3, 1))
        if not (k == 1 and ti == 2):
            sqs.append((xw(k), yb(k - 1), xs(k), yt(k - 1), 1, -1))
    # pontos dos patamares
    dots = []
    if ti in (0, 1):
        x = xw(1) - sp
        while x > X1 - LIe + cc + 1.0:
            dots += [(x, yt(0), -1), (x, yb(0), 1)]
            x -= sp
    if ts in (0, 1):
        x = xs(nn) + sp
        while x < Xn + LSe - cc - 1.0:
            dots += [(x, yt(nn), -1), (x, yb(nn), 1)]
            x += sp
    # posições (pl:posicoes, um lance)
    qa, qe = _qtd(bb, sa, cc), _qtd(bb, se, cc)
    pos = []                    # (familia, fi, q, s, comp, pts, grupos)
    for k, pts in enumerate(pI):
        pos.append(("ponta inferior", fa, qa, sa, _comp(pts), pts, 1))
    if er:
        grp = {}
        for a in er:
            Lc = _comp_estribo(dd, a[2][1] - a[0][1], fe)
            if Lc in grp:
                grp[Lc][0] += 1
            else:
                grp[Lc] = [1, a]
        for Lc, (n_, a) in grp.items():
            pos.append(("estribo espelho", fe, n_ * qe, se, Lc, a, n_))
    if et:
        a = et[0]
        Lc = _comp_estribo(dd, a[2][0] - a[0][0], fe)
        pos.append(("estribo piso", fe, len(et) * qe, se, Lc, a, len(et)))
    for k, pts in enumerate(pS):
        pos.append(("ponta superior", fa, qa, sa, _comp(pts), pts, 1))
    larg = bb - 2.0 * cc
    reta = [(0.0, 0.0), (larg, 0.0)]
    pos.append(("transversal", ft, 3 * len(sqs), 0.0, _comp(reta), reta, 1))
    if dots:
        pos.append(("transversal patamar", fp, len(dots), sp, _comp(reta), reta, 1))
    # para metros e (s, z): s = (x − X1)/100
    m = lambda q: (round((q[0] - X1) / 100.0, 6), round(q[1] / 100.0, 6))
    ml = lambda q: (round(q[0] / 100.0, 6), round(q[1] / 100.0, 6))
    pecas = []
    for i, (fam, fi, q, s, c_, pts, g) in enumerate(pos, start=1):
        conv = ml if fam.startswith("transversal") else m
        pecas.append(PosicaoPlissada(i, fam, fi, s / 100.0, q, c_, tuple(conv(p) for p in pts), g))
    # marca de cada estribo de espelho (pelo comprimento, que segue a altura) e a do estribo dos pisos
    marca_er = {p_.comprimento_cm: p_.marca for p_ in pecas if p_.familia == "estribo espelho"}
    er_marca = [marca_er[_comp_estribo(dd, a[2][1] - a[0][1], fe)] for a in er]
    et_marca = next((p_.marca for p_ in pecas if p_.familia == "estribo piso"), None)
    geo = {"er_marca": er_marca, "et_marca": et_marca, "conc": [m(q) for q in conc], "er": [[m(q) for q in r] for r in er], "et": [[m(q) for q in r] for r in et],
           "pI": [[m(q) for q in r] for r in pI], "pS": [[m(q) for q in r] for r in pS],
           "sq": [(m((s_[0], s_[1])), m((s_[2], s_[3])), s_[4], s_[5]) for s_ in sqs],
           "dots": [(m((d[0], d[1])), d[2]) for d in dots],
           "X1": 0.0, "Xn": (Xn - X1) / 100, "yN": yN / 100, "x0": (x0 - X1) / 100,
           "xf": (Xn + LSe + (bS if ts in (0, 2) else 0.0) - X1) / 100, "ti": ti, "ts": ts, "dd": dd / 100,
           "fxI": ((m((X1 - LIe, y0 - hh)), m((X1 + hh, y0 - hh)), -math.pi / 2) if ti in (0, 1) else None),
           "fxS": ((m((Xn, yN)), m((Xn + LSe, yN)), math.pi / 2) if ts in (0, 1) else None),
           "ee": ee / 100, "pp": pp / 100}
    return ArmacaoPlissada(escada.nome, bb / 100, hh / 100, cc / 100, L, es.subida(escada), pecas, geo)


def _limpa(pts):
    """pl:limpa: sem pontos repetidos e sem pontos no meio de trechos alinhados (polígono fechado)."""
    out = []
    for q in pts:
        if not (out and math.dist(q, out[-1]) <= 1e-6):
            out.append(q)
    if len(out) > 1 and math.dist(out[0], out[-1]) <= 1e-6:
        out.pop()
    mudou = True
    while mudou:
        mudou = False
        res = []
        for i, a in enumerate(out):
            if res and i + 1 < len(out):
                p0, b = res[-1], out[i + 1]
                if abs((a[0] - p0[0]) * (b[1] - a[1]) - (a[1] - p0[1]) * (b[0] - a[0])) <= 1e-6:
                    mudou = True
                    continue
            res.append(a)
        out = res
    return out
