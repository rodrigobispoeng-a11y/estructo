"""Seções de verificação do lance com a 2ª ordem local pelo método geral em flexão oblíqua (U.10b2d; NBR 6118:2023
com a Emenda 1:2026, 15.8.3.2, 11.3.3.4.3 e 15.3.2; D-226 e D-302).

Para qualquer seção (L, U, vazada, retângulo com armadura não simétrica), onde o pilar-padrão da 15.8.3.3.5 não
vale. Sistema do núcleo (`contrato.EsforcoPilar.no_nucleo`), seção com origem no centroide. Por combinação de ELU:
- barra biapoiada de comprimento ℓe com os M1 de base e topo nas duas direções e o maior N de compressão do lance
  (`metodo_geral_obliquo.analisar_barra_obliqua`, lei M-1/r da própria seção com o diagrama de 2ª ordem e γf3,
  15.3.1);
- imperfeição local pelo momento mínimo (11.3.3.4.3): na direção em que o maior M1 dos extremos fica abaixo de
  M1d,mín = Nd·(a + b·h), os dois extremos passam a M1d,mín com o sinal do maior (h = altura da caixa da seção na
  direção; HIPÓTESE CONSERVADORA, D-302);
- seções: topo e base com o M1 real, e cada nó interno da barra com os (Mx, My) do método geral no mesmo ponto,
  verificadas com o N do topo e com o N da base;
- envoltória mínima (15.3.2): Md,mín,xx e Md,mín,yy do método geral com M1d,mín uniforme em cada direção isolada,
  elipse da 11.3.3.4.3 (a norma a define para seção retangular; aqui com a caixa da seção, D-302).
HIPÓTESES CONSERVADORAS (D-302): ℓe = máx(ℓe,x; ℓe,y), porque a barra oblíqua tem um comprimento só; a 2ª ordem é
sempre calculada (sem a dispensa da 15.8.2); molas dos extremos ignoradas (barra biapoiada, só com ℓe ≤ ℓ). Fora do
alcance (recusa com ForaDoDominio): ℓe > ℓ (balanço), carga no lance (momento no vão fora da reta dos extremos),
λ > 90 sem fluência (15.8.4) e λ > 140 (γn1 da 15.8.1 ainda não aplicado); λ > 200 com Nd ≥ 0,10·fcd·Ac é
EsbeltezExcessiva (15.8.1).
Unidades: kN, m, kN·m.
"""
from __future__ import annotations

import math

from estructo.pilares.esbeltez import M1D_MIN_COEF, envoltoria_minima, momento_minimo
from estructo.pilares.pilar_padrao import ForaDoDominio
from estructo.pilares.secoes_lance import (
    BASE,
    ENVOLTORIA_MINIMA,
    INTERMEDIARIA,
    TOPO,
    SecaoLance,
    _tem_carga_no_vao,
    por_comprimento,
    verificar_secoes_lance,
)

LAMBDA_FLUENCIA = 90.0          # 15.8.4: acima disso a fluência é obrigatória
LAMBDA_GAMA_N1 = 140.0          # 15.8.1 (Emenda 1:2026): acima disso entra o majorador γn1 (ainda não aplicado aqui)
LAMBDA_DISPENSA = 35.0          # 15.8.2: o menor λ1 (35 ≤ λ1 ≤ 90); abaixo dele a 2ª ordem local é sempre dispensada
LAMBDA_MAXIMO = 200.0           # 15.8.1: limite, salvo Nd < 0,10·fcd·Ac


def esbeltez_minima(secao, le: float) -> float:
    """λ = ℓe/i com o menor raio de giração principal (eixos principais centrais; CONSERVADOR na L e na U)."""
    a, sx, sy, ixx, iyy, ixy = secao.momentos_de_area()
    xc, yc = sy / a, sx / a
    ixx_c, iyy_c, ixy_c = ixx - a * yc * yc, iyy - a * xc * xc, ixy - a * xc * yc
    i_min = (ixx_c + iyy_c) / 2.0 - math.hypot((ixx_c - iyy_c) / 2.0, ixy_c)
    return le / math.sqrt(i_min / a)


def _caixa(secao) -> tuple[float, float]:
    ext = secao.extremos()
    return float(ext[:, 0].max() - ext[:, 0].min()), float(ext[:, 1].max() - ext[:, 1].min())


def _com_minimo(m_t: float, m_b: float, m_min: float) -> tuple[float, float, bool]:
    """Extremos com o mínimo (11.3.3.4.3): abaixo dele, os dois passam a M1d,mín com o sinal do maior."""
    m_a = m_t if abs(m_t) >= abs(m_b) else m_b
    if abs(m_a) >= m_min:
        return m_t, m_b, False
    s = -1.0 if m_a < 0.0 else 1.0
    return s * m_min, s * m_min, True


@por_comprimento
def analisar_lance_metodo_geral(lance, esforcos, rotacao: float, *, gama_f3: float = 1.1,
                                m1d_min_coef: tuple[float, float] = M1D_MIN_COEF, fluencia_ef: float = 0.0,
                                n_elementos: int = 16, n_pontos_envoltoria: int = 24, verificar: bool = True,
                                lei=None, le_entre_travamentos: bool = False, passos: int = 10, tol: float = 1e-10,
                                minimo_so_envoltoria: bool = False, fluencia_phi: float = 0.0,
                                le_da_direcao_esbelta: bool = False, pico_1_10_fcd: bool = False,
                                fator_as_tracao: float = 1.0):
    """Seções de verificação de todas as combinações de ELU do `lance` (`contrato.LancePilar`) com a 2ª ordem pelo
    método geral. `lei(n)` (para os oráculos): lei M-1/r da barra no N dado; padrão, a `LeiSecao2D` da seção com
    γf3 e `fluencia_ef`. Devolve (secoes, ResultadoLance | None), como o `analisar_lance_pilar_padrao`.
    `le_entre_travamentos` (D-1842): o ℓe maior que o lance vem do ℓe por direção (D-1841), entre dois níveis que travam
    o pilar, e não de balanço: a barra biapoiada de comprimento ℓe vale. `passos` e `tol`: os da continuação da barra
    (`metodo_geral_obliquo.analisar_barra_obliqua`). `minimo_so_envoltoria` (D-1081, como no pilar-padrão): a barra de
    cada combinação leva os M1 reais dos extremos e o M1d,mín fica só na envoltória mínima (duas flexões isoladas).
    `fluencia_phi` (D-1842): fluência obrigatória da 15.8.4 (λ > 90) pelo diagrama tensão-deformação do concreto
    alongado por (1 + φef), com φef = φ·Msg/Md por barra (Eurocode 2, 5.8.4(2), a forma que o TQS-Pilar usa no método
    geral): o M1d,mín, que não é carga permanente, não aumenta a fluência.
    `le_da_direcao_esbelta` (D-2021): com uma direção de λ ≤ 35 (o menor λ1 da 15.8.2, que dispensa a 2ª ordem dela em
    qualquer combinação) e a outra acima, a barra usa o ℓe da direção esbelta em vez do máximo da D-302 (a 2ª ordem que
    a barra ainda calcula na direção dispensada fica a favor da segurança). `pico_1_10_fcd` (D-2021, D-223): a lei da
    seção com o pico do diagrama da 2ª ordem em 1,10·ηc·fcd (Figura 15.1), em vez de 1,10·0,85·ηc·fcd.
    `fator_as_tracao` (D-3131): como no `analisar_lance_pilar_padrao`."""
    from estructo.pilares.metodo_geral_obliquo import LeiSecao2D, analisar_barra_obliqua
    from estructo.pilares.tracao import secoes_na_tracao

    from estructo.pilares.secoes_lance import EsbeltezExcessiva

    secao = lance.secao
    bx, hy = _caixa(secao)
    le = max(lance.le_x, lance.le_y)
    if le_da_direcao_esbelta:
        lam_dx, lam_dy = lance.le_x * math.sqrt(12.0) / hy, lance.le_y * math.sqrt(12.0) / bx
        if lam_dx <= LAMBDA_DISPENSA + 1e-9 < lam_dy:
            le = lance.le_y
        elif lam_dy <= LAMBDA_DISPENSA + 1e-9 < lam_dx:
            le = lance.le_x
    if le > lance.comprimento + 1e-9 and not le_entre_travamentos:
        # balanço ou ℓe > ℓ: a barra biapoiada de comprimento ℓe com os M1 dos extremos não representa o lance e
        # perderia a 2ª ordem do balanço (contra a segurança); fica para o método geral com APOIO_BALANCO
        raise ForaDoDominio(f"{lance.id}: ℓe = {le:.2f} m > ℓ = {lance.comprimento:.2f} m (balanço) fora do método "
                            f"geral do lance biapoiado")
    lam = esbeltez_minima(secao, le)
    if lam > LAMBDA_FLUENCIA + 1e-9 and fluencia_ef <= 0.0 and fluencia_phi <= 0.0 and lei is None:
        raise ForaDoDominio(f"λ = {lam:.0f} > 90: a fluência é obrigatória (15.8.4)")
    kw_lei = {"pico_1_10_fcd": True} if pico_1_10_fcd else {}
    fazer_lei = lei or (lambda n: LeiSecao2D(secao, n, gama_f3, fluencia_ef, **kw_lei))

    lam_x, lam_y = le * math.sqrt(12.0) / hy, le * math.sqrt(12.0) / bx

    def phi_ef(aplic, real):
        """φef = φ·Msg/Md (D-1842) na direção esbelta: Msg = M1 real da combinação / 1,4 (hipótese da D-229) e Md = o
        momento de 1ª ordem aplicado na barra (com o M1d,mín quando ele governa); sem momento, Msg/Md = 1/1,4."""
        rs = [min(re, ap) / 1.4 / ap for lam_d, ap, re in ((lam_x, aplic[0], real[0]), (lam_y, aplic[1], real[1]))
              if lam_d > LAMBDA_FLUENCIA + 1e-9 and ap > 1e-9]
        return fluencia_phi * (max(rs) if rs else 1.0 / 1.4)

    def barra(n, mx_b, mx_t, my_b, my_t, real=None):
        if fluencia_phi > 0.0 and lei is None:
            aplic = (max(abs(mx_b), abs(mx_t)), max(abs(my_b), abs(my_t)))
            lei_n = LeiSecao2D(secao, n, gama_f3, phi_ef(aplic, real or aplic), **kw_lei)
        else:                       # PG.37: a lei sem fluência só quando é ela que vale (antes, montada e descartada)
            lei_n = fazer_lei(n)
        return analisar_barra_obliqua(lei_n, n=n, comprimento=le, mx_base=mx_b, mx_topo=mx_t, my_base=my_b,
                                      my_topo=my_t, n_elementos=n_elementos, passos=passos, tol=tol)

    por_comb: dict[str, dict[str, tuple]] = {}
    cotas: dict[str, dict[str, float]] = {}
    for e in esforcos:
        if e.estado_limite != "ELU" or e.lance != lance.id:
            continue
        d = por_comb.setdefault(e.combinacao, {})
        if e.estacao in d:
            raise ValueError(f"{lance.id}: estação {e.estacao} repetida na combinação {e.combinacao}")
        d[e.estacao] = e.no_nucleo(rotacao)
        cotas.setdefault(e.combinacao, {})[e.estacao] = e.cota
    secoes: list[SecaoLance] = []
    for comb, d in por_comb.items():
        if TOPO not in d or BASE not in d:
            raise ValueError(f"{lance.id}: combinação {comb} sem topo ou sem base")
        (n_t, mx_t, my_t), (n_b, mx_b, my_b) = d[TOPO], d[BASE]
        vao = d.get(INTERMEDIARIA)
        if vao is not None:
            frac = (cotas[comb][INTERMEDIARIA] - lance.cota_base) / lance.comprimento
            if _tem_carga_no_vao(mx_t, mx_b, vao[1], frac) or _tem_carga_no_vao(my_t, my_b, vao[2], frac):
                raise ForaDoDominio(f"{lance.id} ({comb}): carga no lance ainda fora do método geral do lance")
        secoes.append(SecaoLance(comb, TOPO, n_t, mx_t, my_t, "1ª ordem no topo"))
        secoes.append(SecaoLance(comb, BASE, n_b, mx_b, my_b, "1ª ordem na base"))
        nd = max(n_t, n_b)
        if nd <= 0.0:
            continue
        if lam > LAMBDA_MAXIMO + 1e-9 and nd >= 0.10 * secao.concreto.fcd * secao.area:
            raise EsbeltezExcessiva(f"{lance.id}: λ = {lam:.0f} > 200 com Nd ≥ 0,10·fcd·Ac (15.8.1)")
        if lam > LAMBDA_GAMA_N1 + 1e-9:
            raise ForaDoDominio(f"{lance.id}: λ = {lam:.0f} > 140: o majorador γn1 da 15.8.1 ainda não entra no método "
                                f"geral do lance")
        ns = [n for n in ([n_t, n_b] if n_b != n_t else [n_t]) if n > 0.0]
        mmin_x, mmin_y = momento_minimo(nd, hy, m1d_min_coef), momento_minimo(nd, bx, m1d_min_coef)
        if minimo_so_envoltoria:
            (ax_t, ax_b, minx), (ay_t, ay_b, miny) = (mx_t, mx_b, False), (my_t, my_b, False)
        else:
            ax_t, ax_b, minx = _com_minimo(mx_t, mx_b, mmin_x)
            ay_t, ay_b, miny = _com_minimo(my_t, my_b, mmin_y)
        real = (max(abs(mx_t), abs(mx_b)), max(abs(my_t), abs(my_b)))
        r = barra(nd, ax_b, ax_t, ay_b, ay_t, real)
        txt = "método geral (15.8.3.2)" + (", M1d,mín em x" if minx else "") + (", M1d,mín em y" if miny else "")
        for i in range(1, len(r.x) - 1):
            for n in ns:
                secoes.append(SecaoLance(comb, INTERMEDIARIA, n, float(r.mx[i]), float(r.my[i]),
                                         f"{txt}, nó a x/ℓe = {r.x[i] / le:.2f} da base, N = {n:.1f} kN"))
        # envoltória mínima: M1d,mín uniforme em cada direção isolada, com a 2ª ordem do método geral
        rx = barra(nd, mmin_x, mmin_x, 0.0, 0.0, real)
        ry = barra(nd, 0.0, 0.0, mmin_y, mmin_y, real)
        mdx = float(max(abs(m) for m in rx.mx))
        mdy = float(max(abs(m) for m in ry.my))
        # estados completos dos dois cálculos isolados (com a componente cruzada da seção sem simetria), ±
        ix, iy = int(max(range(len(rx.mx)), key=lambda i: abs(rx.mx[i]))), int(max(range(len(ry.my)),
                                                                                      key=lambda i: abs(ry.my[i])))
        cruzados = [(float(rx.mx[ix]), float(rx.my[ix])), (float(ry.mx[iy]), float(ry.my[iy]))]
        for n in ns:
            for mx, my in cruzados:
                for sg in (1.0, -1.0):
                    secoes.append(SecaoLance(comb, ENVOLTORIA_MINIMA, n, sg * mx, sg * my,
                                             "envoltória mínima com o método geral: estado do M1d,mín isolado com a "
                                             "componente cruzada"))
            for mx, my in envoltoria_minima(mdx, mdy, n_pontos_envoltoria):
                secoes.append(SecaoLance(comb, ENVOLTORIA_MINIMA, n, mx, my,
                                         f"envoltória mínima com o método geral: Md,mín,xx = {mdx:.2f}, "
                                         f"Md,mín,yy = {mdy:.2f} kN·m"))
    secoes_t = secoes_na_tracao(secoes, lance, fator_as_tracao, m1d_min_coef)
    return secoes_t, (verificar_secoes_lance(secao, secoes_t) if verificar else None)
