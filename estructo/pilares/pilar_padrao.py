"""Pilar-padrão: curvatura aproximada e rigidez κ aproximada (U.6a, U.6b; NBR 6118:2023, 15.8.3.3.2 e 15.8.3.3.3).

Momento total máximo no lance, por direção, a partir do momento de 1ª ordem M1d,A e do αb da 15.8.2 (U.5). Cada
método recusa, com a razão, o caso fora do domínio de validade da norma (D-220): λ ≤ 90, seção constante e
armadura simétrica e constante; o κ aproximado exige ainda seção retangular. Unidades: kN, m, kN·m; fcd, como
tensão de cálculo, em kPa (como no núcleo de seção).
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
                         alfa_b: float, secao_constante: bool = True, armadura_simetrica: bool = True
                         ) -> ResultadoCurvatura:
    """15.8.3.3.2: 1/r = 0,005/[h·(ν + 0,5)] ≤ 0,005/h; Md,tot = αb·M1d,A + Nd·ℓe²/10·1/r ≥ M1d,A."""
    _checar_dominio(lam, secao_constante=secao_constante, armadura_simetrica=armadura_simetrica)
    _checar_compressao(nd)
    nu = forca_normal_adimensional(nd, ac, fcd)
    k = min(0.005 / (h * (nu + 0.5)), 0.005 / h)
    m2 = nd * le * le / 10.0 * k
    return ResultadoCurvatura(nu, k, m2, max(alfa_b * abs(m1d_a) + m2, abs(m1d_a)))


@dataclass(frozen=True)
class ResultadoKappa:
    nu: float
    kappa: float
    md_tot: float
    iteracoes: int
    historico: tuple[float, ...]     # Md,tot de cada iteração (iterativo)


def kappa_aproximado_iterativo(*, nd: float, h: float, ac: float, fcd: float, lam: float, m1d_a: float,
                               alfa_b: float, retangular: bool = True, secao_constante: bool = True,
                               armadura_simetrica: bool = True, tol: float = 1e-12, max_iter: int = 200
                               ) -> ResultadoKappa:
    """15.8.3.3.3, dimensionamento (MRd,tot = MSd,tot): κ = 32·(1 + 5·M/(h·Nd))·ν e
    M = αb·M1d,A/(1 − λ²/(120·κ/ν)), resolvidos juntos.

    A iteração simples da norma (M → κ → M) oscila e às vezes diverge quando λ passa de ~65 (a função iterada é
    decrescente em M), ou acusa instabilidade falsa na 1ª volta. Aqui o ponto fixo é achado com segurança: com
    x = 1 + 5M/(h·Nd) e L = λ²/3840 (ν se cancela), M·(1 − L/x) = αb·M1d,A equivale a F(M) = M·(x − L) − αb·M1d,A·x = 0,
    F(0) < 0 e F crescente para M grande; a raiz positiva é isolada por bisseção e refinada por secante. O
    histórico guarda os iterados. Vale para qualquer λ (não usa λ do retângulo). O ≥ M1d,A vem no fim; κ é o do
    ponto fixo (antes do mínimo)."""
    _checar_dominio(lam, secao_constante=secao_constante, armadura_simetrica=armadura_simetrica,
                    retangular=retangular)
    _checar_compressao(nd)
    nu = forca_normal_adimensional(nd, ac, fcd)
    m_base = alfa_b * abs(m1d_a)
    if m_base == 0.0:
        return ResultadoKappa(nu, 32.0 * nu, abs(m1d_a), 0, ())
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
    return ResultadoKappa(nu, kappa, max(md, abs(m1d_a)), it, tuple(hist))


def kappa_aproximado_direto(*, nd: float, h: float, ac: float, fcd: float, le: float, lam: float, m1d_a: float,
                            alfa_b: float, retangular: bool = True, secao_constante: bool = True,
                            armadura_simetrica: bool = True) -> ResultadoKappa:
    """Forma direta do κ aproximado (15.8.3.3.3) para seção retangular (λ² = 12·ℓe²/h²): raiz positiva de
    5h·M² + (h²·Nd − Nd·ℓe²/320 − 5h·αb·M1d,A)·M − Nd·h²·αb·M1d,A = 0, resultado ≥ M1d,A.
    `lam` tem de ser o do retângulo, ℓe·√12/h. Com αb·M1d,A = 0 o resultado é M1d,A (a raiz positiva do 2º grau
    seria espúria)."""
    _checar_dominio(lam, secao_constante=secao_constante, armadura_simetrica=armadura_simetrica,
                    retangular=retangular)
    _checar_compressao(nd)
    if not math.isclose(lam, le * math.sqrt(12.0) / h, rel_tol=1e-6):
        raise ValueError("λ não corresponde a ℓe·√12/h (forma direta só para seção retangular)")
    nu = forca_normal_adimensional(nd, ac, fcd)
    m_base = alfa_b * abs(m1d_a)
    if m_base == 0.0:
        return ResultadoKappa(nu, 32.0 * nu, abs(m1d_a), 0, ())
    a = 5.0 * h
    b = h * h * nd - nd * le * le / 320.0 - 5.0 * h * m_base
    c = -nd * h * h * m_base
    md = (-b + math.sqrt(b * b - 4.0 * a * c)) / (2.0 * a)
    kappa = 32.0 * (1.0 + 5.0 * md / (h * nd)) * nu
    return ResultadoKappa(nu, kappa, max(md, abs(m1d_a)), 1, (md,))
