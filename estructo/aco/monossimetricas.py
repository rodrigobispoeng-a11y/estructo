"""Seções com um só eixo de simetria e barra composta pela NBR 8800:2024 (MET.4b): flexão do T (D.2.3), da dupla
cantoneira em T (D.2.4) e do I de mesas diferentes (Tabela D.1 e D.2.8); compressão da barra composta de dois perfis (5.3.6);
torção dos tubos (5.5.2). Unidades e resultado como em `barras.py`."""
from __future__ import annotations

import math

from estructo.aco import barras as ba
from estructo.aco.barras import KN, NaoPrevisto, Passo, Resistencia
from estructo.aco.materiais import GAMA_A1, Aco, E
from estructo.aco.secoes import SecaoAco, secao_l

FLT, FLM = "Flambagem lateral com torção (FLT)", "Flambagem local da mesa (FLM)"
FLA_T = "Flambagem local da alma comprimida (FLA)"


def flexao_x(s: SecaoAco, aco: Aco, lb: float, cb: float, comprime_em_cima: bool) -> Resistencia:
    if s.mesas:
        return _i_monossimetrico(s, aco, lb, cb, comprime_em_cima)
    return _t(s, aco, lb, comprime_em_cima)


# --- T e dupla cantoneira ------------------------------------------------------------------------------------------
def _t(s: SecaoAco, aco: Aco, lb: float, mesa_comprimida: bool) -> Resistencia:
    """D.2.3 e D.2.4. A norma não usa Cb nestas seções."""
    fy, raiz, dupla = aco.fy, math.sqrt(E / aco.fy), s.forma == "2L"
    w_mesa, w_alma = s.ix / (s.h - s.yg), s.ix / s.yg
    w = min(w_mesa, w_alma)
    mpl, my = s.zx * fy, w * fy
    teto = ("Limite de 1,50·W·fy", 1.5 * my)                                      # 5.4.2.2
    passos = [Passo("Zx", s.zx * 1e6, "cm³"), Passo("Wx", w * 1e6, "cm³"), Passo("Mpl", mpl * KN, "kN·m"), Passo("My", my * KN, "kN·m")]
    item = "D.2.4" if dupla else "D.2.3"
    modos = [("Plastificação da seção", mpl)]
    if lb > 0:
        torcao = 1.95 * E / lb * math.sqrt(s.iy * s.j)
        b = 2.3 * s.h / lb * math.sqrt(s.iy / s.j)
        if mesa_comprimida:
            lam, lp = lb / s.ry, 1.76 * raiz
            lr = 1.95 * E * math.sqrt(s.iy * s.j) / (s.ry * fy * w) * math.sqrt(2.36 * fy / E * s.h * w / s.j + 1)
            mcr = torcao * (b + math.sqrt(1 + b * b))
            m = min(ba._patamares(lam, lp, max(lr, lp), mpl, my, mcr), mpl)
            passos += [Passo("λ FLT", lam, "", item), Passo("λp FLT", lp), Passo("λr FLT", lr), Passo("Mcr", mcr * KN, "kN·m", item)]
        else:
            mcr = torcao * (-b + math.sqrt(1 + b * b))
            m = _lateral_da_cantoneira(my, mcr) if dupla else min(mcr, my)
            passos.append(Passo("Mcr", mcr * KN, "kN·m", item))
        modos.append((FLT, m))
    if mesa_comprimida:
        lam = (s.b - s.folga) / 2 / s.tf
        if dupla:
            m, ly, lr = _aba(lam, w_mesa, fy, raiz)
            passos += [Passo("λ FLM", lam, "", item), Passo("λy FLM", ly), Passo("λr FLM", lr)]
        else:
            lp, lr = 0.38 * raiz, 0.83 * math.sqrt(E / (0.7 * fy))
            m = ba._patamares(lam, lp, lr, mpl, min(0.7 * fy * w_mesa, fy * w_alma), 0.7 * E * w_mesa / lam ** 2)
            passos += [Passo("λ FLM", lam, "", item), Passo("λp FLM", lp), Passo("λr FLM", lr)]
        modos.append((FLM, m))
    else:
        lam = s.h / s.tw
        if dupla:
            m, ly, lr = _aba(lam, w, fy, raiz)
        else:
            ly, lr = 0.84 * raiz, 1.52 * raiz
            m = my if lam <= ly else (1.43 - 0.515 * lam / raiz) * my if lam <= lr else 1.52 * E * w / lam ** 2
        modos.append((FLA_T, m))
        passos += [Passo("λ FLA", lam, "", item), Passo("λy FLA", ly), Passo("λr FLA", lr)]
    return ba._momentos([*modos, teto], passos)


def _lateral_da_cantoneira(my: float, mcr: float) -> float:
    """D.2.4: momento da flambagem lateral com a aba comprimida."""
    return min((1.92 - 1.17 * math.sqrt(my / mcr)) * my, 1.5 * my) if my <= mcr else (0.92 - 0.17 * mcr / my) * mcr


def _aba(lam: float, w: float, fy: float, raiz: float) -> tuple[float, float, float]:
    """D.2.4: aba comprimida da cantoneira; momento, λy e λr."""
    ly, lr = 0.54 * raiz, 0.91 * raiz
    m = 1.5 * fy * w if lam <= ly else (2.43 - 1.72 * lam / raiz) * fy * w if lam <= lr else 0.7 * E * w / lam ** 2
    return m, ly, lr


# --- I de mesas diferentes ------------------------------------------------------------------------------------------
def _linha_plastica(s: SecaoAco) -> float:
    """Altura, a partir da face de baixo, da linha que divide a área ao meio."""
    (bs, ts), (bi, ti) = s.mesas
    alma, metade = ba.altura_plana(s) * s.tw, (bs * ts + bi * ti + ba.altura_plana(s) * s.tw) / 2
    if metade <= bi * ti:
        return metade / bi
    if metade <= bi * ti + alma:
        return ti + (metade - bi * ti) / s.tw
    return s.h - metade / bs


def _i_monossimetrico(s: SecaoAco, aco: Aco, lb: float, cb: float, comprime_em_cima: bool) -> Resistencia:
    """Tabela D.1 e D.2.8-b, e, f, h, i. Soldado: o catálogo de laminados não tem este I."""
    fy, raiz, h = aco.fy, math.sqrt(E / aco.fy), ba.altura_plana(s)
    (bc, tc), (bt, tt) = s.mesas if comprime_em_cima else s.mesas[::-1]
    if min(bc * tc, bt * tt) + h * s.tw <= max(bc * tc, bt * tt):
        raise NaoPrevisto("a menor mesa mais a alma têm de passar da área da maior mesa (D.2.8-i)")
    ate_c = s.h - s.yg if comprime_em_cima else s.yg                              # do centroide à face comprimida
    plastica = _linha_plastica(s)
    hc = 2 * (ate_c - tc)
    hp = 2 * ((s.h - plastica if comprime_em_cima else plastica) - tc)
    if hp <= 0:
        raise NaoPrevisto("linha neutra plástica dentro da mesa comprimida")
    wc, wt = s.ix / ate_c, s.ix / (s.h - ate_c)
    w, mpl = min(wc, wt), s.zx * fy
    alma = hc / s.tw
    if max(alma, h / s.tw) > 5.70 * raiz:
        raise NaoPrevisto("I de mesas diferentes com alma esbelta (Anexo E)")
    mr = min(0.7 * fy * wc, fy * wt)
    # T comprimido: mesa mais a parte comprimida da alma, em regime elástico
    i_tc = tc * bc ** 3 / 12 + hc / 2 * s.tw ** 3 / 12
    r_tc, alfa = math.sqrt(i_tc / (bc * tc + hc / 2 * s.tw)), i_tc / s.iy
    if not 0.1 <= alfa <= 0.9:
        raise NaoPrevisto("αy fora de 0,1 a 0,9 (D.2.8-i)")
    passos = [Passo("Zx", s.zx * 1e6, "cm³"), Passo("Wc", wc * 1e6, "cm³"), Passo("Wt", wt * 1e6, "cm³"), Passo("Mpl", mpl * KN, "kN·m"),
              Passo("Mr", mr * KN, "kN·m", "D.2.8-e"), Passo("Cb", cb, "", "5.4.2.3")]
    modos = []
    if lb > 0:
        b1 = mr / (E * s.j)
        b3 = 0.45 * (s.h - (tc + tt) / 2) * (2 * alfa - 1)
        b2 = 5.2 * b1 * b3 / cb + 1
        lam, lp = lb / r_tc, 1.76 * raiz
        lr = 1.38 * cb * math.sqrt(s.iy * s.j) / (r_tc * s.j * b1) * math.sqrt(
            b2 + math.sqrt(b2 ** 2 + 27 * s.cw * b1 ** 2 / (cb ** 2 * s.iy)))
        mcr = cb * math.pi ** 2 * E * s.iy / lb ** 2 * (b3 + math.sqrt(b3 ** 2 + s.cw / s.iy * (1 + 0.039 * s.j * lb ** 2 / s.cw)))
        modos.append((FLT, min(ba._patamares(lam, lp, max(lr, lp), mpl, mr, mcr), mpl)))
        passos += [Passo("αy", alfa, "", "D.2.8-i"), Passo("λ FLT", lam, "", "Tabela D.1"), Passo("λp FLT", lp),
                   Passo("λr FLT", lr, "", "D.2.8-b"), Passo("Mcr", mcr * KN, "kN·m", "D.2.8-b")]
    lam, kc = bc / 2 / tc, ba.kc(s)
    lp, lr = 0.38 * raiz, 0.95 * math.sqrt(E * kc / (0.7 * fy))
    modos.append((FLM, ba._patamares(lam, lp, lr, mpl, 0.7 * fy * wc, 0.90 * E * kc / lam ** 2 * wc)))
    passos += [Passo("λ FLM", lam, "", "Tabela D.1"), Passo("λp FLM", lp), Passo("λr FLM", lr, "", "D.2.8-f")]
    lr = 5.70 * raiz
    lp = min(hc / hp * raiz / (0.54 * mpl / (w * fy) - 0.09) ** 2, lr)
    modos.append(("Flambagem local da alma (FLA)", ba._patamares(alma, lp, lr, mpl, fy * w, 0.0)))
    passos += [Passo("λ FLA", alma, "", "Tabela D.1"), Passo("λp FLA", lp), Passo("λr FLA", lr)]
    return ba._momentos([*modos, ("Limite de 1,50·W·fy", 1.5 * w * fy)], passos)


# --- barra composta de dois perfis -----------------------------------------------------------------------------------
KI_2L = 0.50                                # duas cantoneiras em T (5.3.6.3-b)
KI_2U = 0.75                                # dois U em forma de I
KI = {"2L": KI_2L, "2UC": KI_2U}
ESBELTEZ_COMPONENTE = 300.0                 # 5.2.8.2: um dos perfis entre duas ligações, na tração
LIGACOES_MAXIMAS = 60


def ligacoes_minimas(s: SecaoAco, comprimento: float, klx: float, kly: float, comprimida: bool) -> int:
    """O menor número de ligações intermediárias que atende: na compressão, duas e ℓ/rmín até 3/4 da esbeltez da barra (5.3.6.1); na tração,
    ℓ/rmín até 300 (5.2.8.2)."""
    limite = min(0.75 * max(klx / s.rx, kly / s.ry), ESBELTEZ_COMPONENTE) if comprimida else ESBELTEZ_COMPONENTE
    return min(max(math.ceil(comprimento / (limite * s.rmin_componente) - 1 - 1e-9), 2 if comprimida else 0), LIGACOES_MAXIMAS)


def flexao_y_2l(s: SecaoAco, aco: Aco, lb: float) -> Resistencia:
    """Dupla cantoneira no plano das mesas, que a norma não traz (D-3502). A favor da segurança: as duas trabalham soltas, sem contar com as
    chapas intermediárias, só até o início do escoamento, com a flambagem local da aba e a lateral de D.2.4 para cantoneira."""
    fy = aco.fy
    w = 2 * secao_l(s.h, (s.b - s.folga) / 2, s.tf).wy
    my, lam = w * fy, max(s.h, (s.b - s.folga) / 2) / s.tf
    local, ly, lr = _aba(lam, w, fy, math.sqrt(E / fy))
    modos = [("Início de escoamento", my), (FLM, local)]
    passos = [Passo("Wy das duas soltas", w * 1e6, "cm³"), Passo("λ FLM", lam, "", "D.2.4"), Passo("λy FLM", ly), Passo("λr FLM", lr)]
    if lb > 0:
        mcr = math.pi / lb * math.sqrt(E * s.ix * ba.G * s.j)
        modos.append((FLT, _lateral_da_cantoneira(my, mcr)))
        passos.append(Passo("Mcr", mcr * KN, "kN·m"))
    return ba._momentos(modos, passos)


def compressao_composta(s: SecaoAco, aco: Aco, lx: float, ly: float, ligacoes: float, lz: float | None = None,
                        aperto_normal: bool = False, quantidade: int | None = None) -> Resistencia:
    """5.3.6 para a dupla cantoneira e os dois U pelas costas: `ligacoes` é a distância (m) entre as ligações intermediárias. Só a flambagem em torno
    de y corta essas ligações, e é nela que Ne diminui. `quantidade` delas, se conhecida; sem ela, sai do maior KL. As ligações das pontas são soldadas ou protendidas (5.3.6.2)."""
    if s.forma not in KI:
        raise NaoPrevisto("barra composta: só a dupla cantoneira em T e os dois U pelas costas")
    rmin = s.rmin_componente
    esbeltez_y, entre = ly / s.ry, ligacoes / rmin
    maxima = max(lx / s.rx, esbeltez_y)
    if entre > 0.75 * maxima + 1e-9:
        raise NaoPrevisto(f"ligações intermediárias afastadas demais: ℓ/rmín = {entre:.0f} passa de 3/4 da esbeltez da barra (5.3.6.1)")
    if (quantidade < 2) if quantidade is not None else (ligacoes > max(lx, ly) / 3 + 1e-9):
        raise NaoPrevisto("a barra composta pede pelo menos duas ligações intermediárias (5.3.6.1)")
    ney = math.pi ** 2 * E * s.iy / ly ** 2
    if aperto_normal:
        fator = esbeltez_y ** 2 / (esbeltez_y ** 2 + entre ** 2)
    else:
        fator = 1.0 if entre <= 40 else esbeltez_y ** 2 / (esbeltez_y ** 2 + (KI[s.forma] * entre) ** 2)
    nez = (math.pi ** 2 * E * s.cw / (lz or max(lx, ly)) ** 2 + ba.G * s.j) / s.r0 ** 2
    modos = [("Flexão em x", math.pi ** 2 * E * s.ix / lx ** 2)]
    modos += [("Flexo-torção", ba._flexo_torcao(ney * fator, nez, s.y0, s.r0))] if s.forma == "2L" else [("Flexão em y", ney * fator), ("Torção", nez)]
    return ba._compressao(s, aco, modos, [Passo("L/r", maxima, "", "5.3.7"), Passo("ℓ/rmín", entre, "", "5.3.6.1"),
                                          Passo("Ne,m/Ne,0", fator, "", "5.3.6.3")])


def compressao_sem_flambagem(s: SecaoAco, aco: Aco) -> Resistencia:
    """A seção com a flambagem local das abas e sem a da barra: o banzo do pilar treliçado."""
    return ba._compressao(s, aco, [("Escoamento com flambagem local", math.inf)], [])


# --- torção dos tubos -------------------------------------------------------------------------------------------------
def torcao(s: SecaoAco, aco: Aco, comprimento: float) -> Resistencia:
    """5.5.2.1, em kN·m."""
    fy, t = aco.fy, s.tw
    if s.forma == "TC":
        lam, wt = s.h / t, math.pi * (s.h - t) ** 2 * t / 2
        tcr = max(1.23 * wt * E / (lam ** 1.25 * math.sqrt(comprimento / s.h)), 0.60 * wt * E / lam ** 1.5)
        plastico = 0.60 * wt * fy
        t_n = min(tcr, plastico)
    elif s.forma == "TR":
        lam, raiz = (max(s.h, s.b) - 2 * s.raio) / t, math.sqrt(E / fy)
        wt = 2 * (s.b - t) * (s.h - t) * t - 4.5 * (4 - math.pi) * t ** 3
        plastico = 0.60 * wt * fy
        if lam > 260:
            raise NaoPrevisto("tubo retangular com h/t acima de 260 na torção (5.5.2.1.3)")
        t_n = plastico if lam <= 2.45 * raiz else plastico * 2.45 * raiz / lam if lam <= 3.07 * raiz else 0.46 * math.pi ** 2 * wt * E / lam ** 2
    else:
        raise NaoPrevisto("torção só em tubos (5.5.2.1)")
    modo = "Escoamento por torção" if t_n >= plastico * (1 - 1e-9) else "Instabilidade por torção"
    return ba._resistencia([(modo, t_n / GAMA_A1 * KN)], [Passo("WT", wt * 1e6, "cm³", "5.5.2.1"), Passo("λ", lam, "", "5.5.2.1")])


def interacao_com_torcao(axial: float, momento: float, cortante: float, torcao: float) -> float:
    """5.5.2.2, com as razões solicitante/resistente; até 20 % de torção vale 5.5.1.2."""
    if abs(torcao) <= 0.20:
        return ba.interacao(axial, 1.0, momento, 1.0)
    return abs(axial) + abs(momento) + (abs(cortante) + abs(torcao)) ** 2
