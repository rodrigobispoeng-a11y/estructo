"""Pilar-padrão: curvatura aproximada e rigidez κ aproximada (U.6a, U.6b; NBR 6118:2023, 15.8.3.3.2 e 15.8.3.3.3).

Momento total máximo no lance, por direção, a partir do momento de 1ª ordem M1d,A e do αb da 15.8.2 (U.5). Cada
método recusa, com a razão, o caso fora do domínio de validade da norma (D-220): λ ≤ 90, seção constante e
armadura simétrica e constante; o κ aproximado exige ainda seção retangular. Unidades: kN, m, kN·m; fcd, como
tensão de cálculo, em kPa (como no núcleo de seção).
Matriz normativa (VI.2): NBR 6118:2023, itens 15.8.3.3.2 e 15.8.3.3.3.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

LAMBDA_MAX_APROXIMADOS = 90.0


class ForaDoDominio(ValueError):
    """O método não se aplica a este lance (a razão vai na mensagem)."""


def _checar_dominio(lam: float, *, secao_constante: bool, armadura_simetrica: bool,
                    retangular: bool | None = None) -> None:
    if lam > LAMBDA_MAX_APROXIMADOS:
        raise ForaDoDominio(f"λ = {lam:.1f} > 90")
    if not secao_constante:
        raise ForaDoDominio("seção ou armadura variável no lance")
    if not armadura_simetrica:
        raise ForaDoDominio("armadura não simétrica")
    if retangular is False:
        raise ForaDoDominio("seção não retangular (κ aproximado só para retângulo)")


def _checar_compressao(nd: float) -> None:
    if nd <= 0.0:
        raise ForaDoDominio("o pilar-padrão exige Nd de compressão (Nd > 0)")


def forca_normal_adimensional(nd: float, ac: float, fcd: float) -> float:
    """ν = Nd/(Ac·fcd) (15.8.3.3.2)."""
    return nd / (ac * fcd)


@dataclass(frozen=True)
class ResultadoCurvatura:
    nu: float
    curvatura: float        # 1/r (1/m)
    m2: float               # Nd·ℓe²/10·1/r
    md_tot: float


def curvatura_aproximada(*, nd: float, h: float, ac: float, fcd: float, le: float, lam: float, m1d_a: float,
                         alfa_b: float, secao_constante: bool = True, armadura_simetrica: bool = True,
                         piso_m1d_a: bool = True) -> ResultadoCurvatura:
    """15.8.3.3.2: 1/r = 0,005/[h·(ν + 0,5)] ≤ 0,005/h; Md,tot = αb·M1d,A + Nd·ℓe²/10·1/r ≥ M1d,A.
    `piso_m1d_a` = False (D-1760): sem o «≥ M1d,A», o momento da seção intermediária da flexão oblíqua (o piso fica
    nas seções de topo e base, verificadas com os momentos reais dos extremos)."""
    _checar_dominio(lam, secao_constante=secao_constante, armadura_simetrica=armadura_simetrica)
    _checar_compressao(nd)
    nu = forca_normal_adimensional(nd, ac, fcd)
    k = min(0.005 / (h * (nu + 0.5)), 0.005 / h)
    m2 = nd * le * le / 10.0 * k
    md = alfa_b * abs(m1d_a) + m2
    return ResultadoCurvatura(nu, k, m2, max(md, abs(m1d_a)) if piso_m1d_a else md)


@dataclass(frozen=True)
class ResultadoKappa:
    nu: float
    kappa: float
    md_tot: float
    iteracoes: int
    historico: tuple[float, ...]     # Md,tot de cada iteração (iterativo)


def kappa_aproximado_iterativo(*, nd: float, h: float, ac: float, fcd: float, lam: float, m1d_a: float,
                               alfa_b: float, retangular: bool = True, secao_constante: bool = True,
                               armadura_simetrica: bool = True, tol: float = 1e-12, max_iter: int = 200,
                               piso_m1d_a: bool = True) -> ResultadoKappa:
    """15.8.3.3.3, dimensionamento (MRd,tot = MSd,tot): κ = 32·(1 + 5·M/(h·Nd))·ν e
    M = αb·M1d,A/(1 − λ²/(120·κ/ν)), resolvidos juntos.

    A iteração simples da norma (M → κ → M) oscila e às vezes diverge quando λ passa de ~65 (a função iterada é
    decrescente em M), ou acusa instabilidade falsa na 1ª volta. Aqui o ponto fixo é achado com segurança: com
    x = 1 + 5M/(h·Nd) e L = λ²/3840 (ν se cancela), M·(1 − L/x) = αb·M1d,A equivale a F(M) = M·(x − L) − αb·M1d,A·x = 0,
    F(0) < 0 e F crescente para M grande; a raiz positiva é isolada por bisseção e refinada por secante. O
    histórico guarda os iterados. Vale para qualquer λ (não usa λ do retângulo). O ≥ M1d,A vem no fim; κ é o do
    ponto fixo (antes do mínimo). `piso_m1d_a` = False (D-1760): sem o «≥ M1d,A» (seção intermediária da oblíqua)."""
    _checar_dominio(lam, secao_constante=secao_constante, armadura_simetrica=armadura_simetrica,
                    retangular=retangular)
    _checar_compressao(nd)
    nu = forca_normal_adimensional(nd, ac, fcd)
    m_base = alfa_b * abs(m1d_a)
    if m_base == 0.0:
        return ResultadoKappa(nu, 32.0 * nu, abs(m1d_a) if piso_m1d_a else 0.0, 0, ())
    L = lam * lam / 3840.0

    def F(m):
        x = 1.0 + 5.0 * m / (h * nd)
        return m * (x - L) - m_base * x

    lo, hi = 0.0, max(m_base, 1e-9)
    while F(hi) <= 0.0:
        lo, hi = hi, 2.0 * hi
    hist = []
    for it in range(1, max_iter + 1):
        flo, fhi = F(lo), F(hi)
        m = hi - fhi * (hi - lo) / (fhi - flo)               # secante (regula falsi) dentro do intervalo
        if not lo < m < hi:
            m = 0.5 * (lo + hi)
        fm = F(m)
        hist.append(m)
        if fm < 0.0:
            lo = m
        else:
            hi = m
        mid = 0.5 * (lo + hi)                                 # passo de bisseção para garantir a redução
        if F(mid) < 0.0:
            lo = mid
        else:
            hi = mid
        if hi - lo <= tol * hi:
            break
    else:
        raise ForaDoDominio("κ aproximado iterativo não convergiu")
    md = 0.5 * (lo + hi)
    hist.append(md)
    kappa = 32.0 * (1.0 + 5.0 * md / (h * nd)) * nu
    return ResultadoKappa(nu, kappa, max(md, abs(m1d_a)) if piso_m1d_a else md, it, tuple(hist))


def kappa_aproximado_direto(*, nd: float, h: float, ac: float, fcd: float, le: float, lam: float, m1d_a: float,
                            alfa_b: float, retangular: bool = True, secao_constante: bool = True,
                            armadura_simetrica: bool = True, piso_m1d_a: bool = True) -> ResultadoKappa:
    """Forma direta do κ aproximado (15.8.3.3.3) para seção retangular (λ² = 12·ℓe²/h²): raiz positiva de
    5h·M² + (h²·Nd − Nd·ℓe²/320 − 5h·αb·M1d,A)·M − Nd·h²·αb·M1d,A = 0, resultado ≥ M1d,A.
    `lam` tem de ser o do retângulo, ℓe·√12/h. Com αb·M1d,A = 0 o resultado é M1d,A (a raiz positiva do 2º grau
    seria espúria). `piso_m1d_a` = False (D-1760): sem o «≥ M1d,A» (seção intermediária da oblíqua)."""
    _checar_dominio(lam, secao_constante=secao_constante, armadura_simetrica=armadura_simetrica,
                    retangular=retangular)
    _checar_compressao(nd)
    if not math.isclose(lam, le * math.sqrt(12.0) / h, rel_tol=1e-6):
        raise ValueError("λ não corresponde a ℓe·√12/h (forma direta só para seção retangular)")
    nu = forca_normal_adimensional(nd, ac, fcd)
    m_base = alfa_b * abs(m1d_a)
    if m_base == 0.0:
        return ResultadoKappa(nu, 32.0 * nu, abs(m1d_a) if piso_m1d_a else 0.0, 0, ())
    a = 5.0 * h
    b = h * h * nd - nd * le * le / 320.0 - 5.0 * h * m_base
    c = -nd * h * h * m_base
    md = (-b + math.sqrt(b * b - 4.0 * a * c)) / (2.0 * a)
    kappa = 32.0 * (1.0 + 5.0 * md / (h * nd)) * nu
    return ResultadoKappa(nu, kappa, max(md, abs(m1d_a)) if piso_m1d_a else md, 1, (md,))


# --- U.6c: pilar-padrão acoplado a diagramas N-M-1/r (15.8.3.3.4) --------------------------------------------
LAMBDA_MAX_ACOPLADO = 140.0


@dataclass(frozen=True)
class ResultadoAcoplado:
    md_tot: float
    curvatura: float         # 1/r na seção crítica (1/m), da curva de 2ª ordem
    m2: float


def acoplado_nm1r(secao, *, nd: float, beta: float, le: float, lam: float, m1d_a: float, alfa_b: float,
                  gama_f3: float = 1.1, secao_constante: bool = True, fluencia_incluida: bool = False,
                  tol: float = 1e-10, piso_m1d_a: bool = True) -> ResultadoAcoplado:
    """15.8.3.3.4: Md,tot = αb·M1d,A + Nd·ℓe²/10·1/r ≥ M1d,A, com 1/r da relação N-M-1/r da seção armada no
    momento Md,tot. Formulação de segurança da 15.3.1 (D-223): a curva usa o diagrama de 2ª ordem e N = Nd/γf3, e a
    curvatura é a do momento Md,tot/γf3 (efeitos calculados com as cargas divididas por γf3 e majorados no fim).

    O equilíbrio é a menor raiz de G(M) = M − αb·M1d,A − Nd·ℓe²/10·1/r(M/γf3): a primeira posição estável. Sem
    raiz (a curva não chega ao momento pedido) o pilar perde a estabilidade e a função recusa com a razão.
    `secao` é um `SecaoConcreto` com origem no centroide; o diagrama do concreto é trocado aqui pelo de 2ª ordem.
    λ ≤ 140 (acima, método geral obrigatório, 15.8.3.2). Para λ > 90 a fluência é obrigatória (15.8.4): quem chama
    tem de trazer M1d,A já com a excentricidade de fluência e marcar `fluencia_incluida=True` (U.7, D-229); sem
    isso a função recusa. A verificação da seção no ELU (diagrama de 0,85·fcd, Seção 17) com o Md,tot fica a cargo
    de quem chama: a recusa daqui só vê a curva de 2ª ordem. O "pilar-padrão melhorado" da mesma subseção não está
    implementado. `piso_m1d_a` = False (D-1760): sem o «≥ M1d,A» (seção intermediária da oblíqua)."""
    from dataclasses import replace

    from estructo.concreto.secao.materiais import DIAGRAMA_SEGUNDA_ORDEM
    from scipy.optimize import brentq

    from estructo.concreto.secao.momento_curvatura import SemEquilibrio, curva_momento_curvatura, ponto_com_curvatura

    if lam > LAMBDA_MAX_ACOPLADO:
        raise ForaDoDominio(f"λ = {lam:.1f} > 140: método geral obrigatório")
    if lam > LAMBDA_MAX_APROXIMADOS and not fluencia_incluida:
        raise ForaDoDominio(f"λ = {lam:.1f} > 90: fluência (15.8.4) obrigatória; traga M1d,A com ecc")
    if not secao_constante:
        raise ForaDoDominio("seção ou armadura variável no lance")
    _checar_compressao(nd)
    seg = replace(secao, concreto=replace(secao.concreto, diagrama=DIAGRAMA_SEGUNDA_ORDEM))
    n_c = nd / gama_f3
    m_base = alfa_b * abs(m1d_a)
    fator = nd * le * le / 10.0
    try:
        pts = curva_momento_curvatura(seg, n_c, beta, n_pontos=60)
    except SemEquilibrio as erro:
        raise ForaDoDominio(f"sem relação N-M-1/r para Nd/γf3 = {n_c:.1f} kN: {erro}") from erro
    if len(pts) < 2:
        raise ForaDoDominio("sem relação N-M-1/r para esta força normal")

    def curvatura(m_g):                       # 1/r na curva para o momento m_g (já dividido por γf3)
        for a, b in zip(pts, pts[1:]):
            if a.momento <= m_g <= b.momento:
                x = {"v": (a.plano.e0, a.alfa)}

                def h(k):
                    q = ponto_com_curvatura(seg, n_c, beta, k, inicial=x["v"])
                    x["v"] = (q.plano.e0, q.alfa)
                    return q.momento - m_g
                if a.momento == m_g:
                    return a.curvatura
                return brentq(h, a.curvatura, b.curvatura, xtol=1e-15, rtol=1e-14)
        return None

    def G(m):
        k = curvatura(m / gama_f3)
        return None if k is None else m - m_base - fator * k

    # varredura em M até o fim da curva (γf3·M máximo da curva) para achar a primeira troca de sinal
    m_max = gama_f3 * max(p.momento for p in pts)
    ms = [m_max * i / 200.0 for i in range(201)]
    anterior = (ms[0], G(ms[0]))
    raiz = None
    for m in ms[1:]:
        g = G(m)
        if g is None:
            break
        if anterior[1] is None:                  # G(0) fora da curva: segue a varredura
            anterior = (m, g)
            continue
        if anterior[1] <= 0.0 <= g:
            raiz = (anterior[0], m)
            break
        anterior = (m, g)
    if raiz is None:
        raise ForaDoDominio("sem equilíbrio no pilar-padrão acoplado: perda de estabilidade ou ruína da seção")
    lo, hi = raiz
    md = lo if G(lo) == 0.0 else brentq(lambda m: G(m), lo, hi, xtol=tol, rtol=1e-13)
    k = curvatura(md / gama_f3)
    return ResultadoAcoplado(max(md, abs(m1d_a)) if piso_m1d_a else md, k, fator * k)


# --- VI.11g4 (D-3510): N-M-1/r com a rigidez secante da linearização da Figura 15.1 --------------------------------------
@dataclass(frozen=True)
class ResultadoSecante:
    md_tot: float
    ei_sec: float            # kN·m², (MRd/γf3)/(1/r) no ponto B da Figura 15.1
    m1: float                # kN·m, o momento de 1ª ordem amplificado


def ei_secante(secao, nd: float, beta: float, gama_f3: float = 1.1) -> float:
    """(EI)sec da Figura 15.1 (15.3.1) com o pico literal 1,10·ηc·fcd, guardada na seção por (Nd, direção, γf3): o mesmo
    Nd volta na envoltória mínima e na intermediária. Recusa (ForaDoDominio) o Nd que a seção não resiste."""
    from dataclasses import replace

    from estructo.concreto.secao.elu import ForaDaCurva
    from estructo.concreto.secao.momento_curvatura import SemEquilibrio, rigidez_secante
    guardadas = secao.__dict__.setdefault("_ei_secante", {})
    chave = (nd, beta, gama_f3)
    if chave not in guardadas:
        try:
            guardadas[chave] = rigidez_secante(
                replace(secao, concreto=replace(secao.concreto, pico_1_10_fcd=True)), nd, beta, gama_f3).ei_sec
        except (SemEquilibrio, ForaDaCurva, ValueError) as erro:
            raise ForaDoDominio(f"sem rigidez secante N-M-1/r para Nd = {nd:.1f} kN: {erro}") from erro
    return guardadas[chave]


def secante_nm1r(secao, *, nd: float, beta: float, le: float, lam: float, m1: float,
                 gama_f3: float = 1.1) -> ResultadoSecante:
    """15.8.3.3.4 com a rigidez secante da 15.3.1: Md,tot = M1/(1 − λ²/(120·γf3·κ/ν)), ou seja
    M1/(1 − Nd·ℓe²/(10·γf3·EIsec)), com EIsec = (MRd/γf3)/(1/r) da curva de pico 1,10·fcd e N = Nd/γf3. É a forma que o
    TQS Pilar usa entre λ = 90 e 140 («N,M,1/r» do SELEC.LST; D-3510) e a do curso «Pilares de Concreto Armado» de
    A. E. Kimura («Pilar-padrão acoplado a diagramas N, M, 1/r», com o γf3).
    `m1`: αb·M1d,A já com a excentricidade de fluência da 15.8.4 quando λ > 90 (quem chama). A rigidez não depende do
    momento atuante nem do da outra direção. `beta` é a direção do momento (`elu`). λ ≤ 140."""
    if lam > LAMBDA_MAX_ACOPLADO + 1e-9:
        raise ForaDoDominio(f"λ = {lam:.1f} > 140: método geral obrigatório")
    _checar_compressao(nd)
    ei = ei_secante(secao, nd, beta, gama_f3)
    folga = 1.0 - nd * le * le / (10.0 * gama_f3 * ei)
    if folga <= 0.0:
        raise ForaDoDominio("sem equilíbrio no pilar-padrão N-M-1/r: perda de estabilidade")
    return ResultadoSecante(abs(m1) / folga, ei, abs(m1))
