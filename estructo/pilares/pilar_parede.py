"""U.11a1: pilar-parede, a dispensa da análise dos efeitos localizados de 2ª ordem (15.9.2) por lâmina. Sem Qt; m.

- Pilar-parede (14.4.2.4): em alguma lâmina a maior dimensão da seção passa de 5 vezes a menor.
- Lâminas (`laminas.laminas_da_secao`) e as extremidades verticais de cada uma: uma extremidade é "apoiada" quando
  outra lâmina encosta nela (a perna da L, a alma e as abas da U); senão é "livre". O usuário pode trocar qualquer uma
  por "livre", "apoiada" ou "engastada" (`vinculos`).
- Largura b da lâmina na Figura 15.4: o comprimento do eixo dela estendido até a face externa da lâmina que a apoia
  (a aba da U vai até a face de fora da alma). HIPÓTESE CONSERVADORA (D-306): b maior dá β = ℓ/b menor e ℓe maior nos
  casos B e C.
- ℓe pela Figura 15.4, com β = ℓ/b:
  A (as duas livres): ℓe = ℓ;
  B (uma apoiada, a outra livre): ℓe = ℓ/(1 + (β/3)²) ≥ 0,3·ℓ;
  C (as duas apoiadas): ℓe = ℓ/(1 + β²) se β ≤ 1; ℓe = ℓ/(2β) se β > 1;
  D (uma engastada, a outra livre): ℓe = 2b ≤ ℓ se β ≥ 7; o caso B se β < 7.
  Engastada com a outra apoiada ou engastada vai como C (a figura não traz o caso; o engaste só reduziria ℓe:
  CONSERVADOR, D-306).
- λi = 3,46·ℓe/hi; dispensa se λi < 35 em todas as lâminas e a condição a) (base e topo fixados nas lajes, que fazem
  o diafragma) vale. Com topo e base engastados e β ≤ 1, λi × 0,85 (15.9.2).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

LIVRE, APOIADA, ENGASTADA = "livre", "apoiada", "engastada"
VINCULOS = (LIVRE, APOIADA, ENGASTADA)
LIMITE_DISPENSA = 35.0      # 15.9.2 b)
LIMITE_PROCESSO = 90.0      # 15.9.3: processo aproximado só com λi < 90


def eh_pilar_parede(laminas) -> bool:
    """14.4.2.4: alguma lâmina com a maior dimensão maior que 5 vezes a menor."""
    return any(max(lam.comprimento, lam.espessura) > 5.0 * min(lam.comprimento, lam.espessura) + 1e-9 for lam in laminas)


def comprimento_equivalente(ell: float, b: float, vinculos: tuple[str, str]) -> tuple[float, str]:
    """(ℓe, caso da Figura 15.4) da lâmina de largura `b` e altura `ell` (m) com os vínculos das duas extremidades
    verticais."""
    if any(v not in VINCULOS for v in vinculos):
        raise ValueError(f"vínculo desconhecido: {vinculos}")
    beta = ell / b
    presos = [v for v in vinculos if v != LIVRE]
    if not presos:
        return ell, "A"

    def caso_b():
        return max(ell / (1.0 + (beta / 3.0) ** 2), 0.3 * ell), "B"
    if len(presos) == 1:
        if presos[0] == ENGASTADA and beta >= 7.0:
            return min(2.0 * b, ell), "D"
        return caso_b()
    return (ell / (1.0 + beta ** 2) if beta <= 1.0 else ell / (2.0 * beta)), "C"


@dataclass(frozen=True)
class LaminaVerificada:
    id: str
    b: float                     # m, largura na Figura 15.4
    espessura: float             # m, hi
    vinculos: tuple[str, str]    # extremidades do eixo: (u0, v0) e (u1, v1)
    caso: str                    # A, B, C ou D da Figura 15.4
    le: float                    # m
    lam: float                   # λi (já com o 0,85, se couber)
    reduzida: bool               # λi × 0,85 (topo e base engastados, β ≤ 1)

    @property
    def dispensa(self) -> bool:
        return self.lam < LIMITE_DISPENSA


@dataclass(frozen=True)
class DispensaLocalizados:
    pilar_parede: bool
    fixado_nas_lajes: bool
    laminas: tuple[LaminaVerificada, ...]

    @property
    def dispensa(self) -> bool:
        """15.9.2: dispensa a análise dos efeitos localizados (a) e b) em todas as lâminas)."""
        return self.fixado_nas_lajes and all(lam.dispensa for lam in self.laminas)

    @property
    def processo_aproximado(self) -> bool:
        """15.9.3: o processo aproximado das faixas vale (λi < 90 em todas as lâminas)."""
        return all(lam.lam < LIMITE_PROCESSO for lam in self.laminas)

    @property
    def porque(self) -> str:
        if self.dispensa:
            return "efeitos localizados dispensados (15.9.2): λi < 35 em todas as lâminas"
        if not self.fixado_nas_lajes:
            return "efeitos localizados não dispensados: base e topo sem fixação às lajes (15.9.2 a)"
        ruins = ", ".join(f"{lam.id} (λ = {lam.lam:.1f})".replace(".", ",") for lam in self.laminas
                          if not lam.dispensa)
        return f"efeitos localizados a considerar (15.9.2 b): λi ≥ 35 em {ruins}"


def _eixo(lam):
    L = lam.comprimento
    return (lam.u1 - lam.u0) / L, (lam.v1 - lam.v0) / L, L


def _cantos(lam):
    du, dv, _L = _eixo(lam)
    nu, nv = -dv * lam.espessura / 2.0, du * lam.espessura / 2.0
    return [(lam.u0 + nu, lam.v0 + nv), (lam.u0 - nu, lam.v0 - nv), (lam.u1 + nu, lam.v1 + nv),
            (lam.u1 - nu, lam.v1 - nv)]


def _caixa(lam):
    us, vs = zip(*_cantos(lam))
    return min(us), min(vs), max(us), max(vs)


def _encostam(a, b, tol=1e-9) -> bool:
    (au0, av0, au1, av1), (bu0, bv0, bu1, bv1) = _caixa(a), _caixa(b)
    return au0 <= bu1 + tol and bu0 <= au1 + tol and av0 <= bv1 + tol and bv0 <= av1 + tol


def vinculos_automaticos(laminas) -> dict:
    """{id: ((vínculo da extremidade 0, da extremidade 1), b)}: extremidade apoiada quando outra lâmina encosta
    nela (o encontro fica a até uma espessura da outra lâmina do fim do eixo); b estendido até a face externa das
    lâminas que a apoiam (cabeçalho)."""
    out = {}
    for lam in laminas:
        du, dv, L = _eixo(lam)
        v0, v1, t_min, t_max = LIVRE, LIVRE, 0.0, L
        for outra in laminas:
            if outra is lam or not _encostam(lam, outra):
                continue
            ts = [(u - lam.u0) * du + (v - lam.v0) * dv for u, v in _cantos(outra)]
            lo, hi = min(ts), max(ts)
            # o encontro vale para a extremidade mais perto do centro dele; no meio do eixo (T) não apoia
            if (lo + hi) / 2.0 <= L / 2.0 and lo <= outra.espessura + 1e-9:
                v0, t_min = APOIADA, min(t_min, lo)
            elif (lo + hi) / 2.0 > L / 2.0 and hi >= L - outra.espessura - 1e-9:
                v1, t_max = APOIADA, max(t_max, hi)
        out[lam.id] = ((v0, v1), t_max - t_min)
    return out


def dispensa_efeitos_localizados(laminas, comprimento: float, *, fixado_nas_lajes: bool = False,
                                 engastado_topo_base: bool = False, vinculos: dict | None = None
                                 ) -> DispensaLocalizados:
    """15.9.2 para as `laminas` (`laminas.LaminaPilar`) do lance de altura `comprimento` (m, ℓ). `vinculos`:
    {id: (v0, v1)} do usuário, no lugar dos automáticos. `engastado_topo_base`: topo e base engastados (λi × 0,85
    com β ≤ 1); padrão não (sem o redutor: CONSERVADOR). `fixado_nas_lajes` (condição a): padrão não (sem dispensa:
    CONSERVADOR); o modelo informa pelo diafragma dos pavimentos (U.11a2)."""
    auto = vinculos_automaticos(laminas)
    out = []
    for lam in laminas:
        vs, b = auto[lam.id]
        vs = tuple((vinculos or {}).get(lam.id, vs))
        le, caso = comprimento_equivalente(comprimento, b, vs)
        lam_i = 3.46 * le / lam.espessura
        reduz = engastado_topo_base and comprimento / b <= 1.0
        out.append(LaminaVerificada(lam.id, b, lam.espessura, vs, caso, le, lam_i * (0.85 if reduz else 1.0), reduz))
    return DispensaLocalizados(eh_pilar_parede(laminas), fixado_nas_lajes, tuple(out))


# --- U.11b1: faixas da 15.9.3 -----------------------------------------------------------------------------------------
LARGURA_MAXIMA_FAIXA = 1.00     # m, 15.9.3: ai = 3h ≤ 100 cm


@dataclass(frozen=True)
class FaixaPilarParede:
    """Faixa vertical da lâmina (15.9.3): trecho [t0, t1] do eixo da lâmina (m, a partir de (u0, v0)), largura ai,
    espessura h, centro (u, v), força normal Ni (kN, compressão positiva) e momento Myid (kN·m) em torno da menor
    dimensão da faixa, positivo comprimindo o lado do eixo 2 da lâmina (o eixo 1 girado de +90°)."""
    lamina: str
    indice: int
    t0: float
    t1: float
    espessura: float
    centro: tuple[float, float]
    n: float
    m: float

    @property
    def largura(self) -> float:
        return self.t1 - self.t0


def divisao_em_faixas(lamina) -> list[tuple[float, float]]:
    """[(t0, t1)] da lâmina em faixas iguais de largura ai ≤ mín(3h; 100 cm) (15.9.3), o menor número delas."""
    L = lamina.comprimento
    alvo = min(3.0 * lamina.espessura, LARGURA_MAXIMA_FAIXA)
    n = max(1, math.ceil(L / alvo - 1e-9))
    return [(L * i / n, L * (i + 1) / n) for i in range(n)]


def esforcos_das_faixas(laminas, n: float, mx: float, my: float) -> list[FaixaPilarParede]:
    """Ni e Myid de cada faixa (15.9.3, Figura 15.5) pela distribuição linear das tensões normais na seção inteira
    (Navier, as lâminas sem sobreposição e a origem no centroide), com N, Mx e My no núcleo (`contrato`: compressão
    positiva, Mx = ∫σ·v dA, My = ∫σ·u dA): Ni = ∫σ dA na faixa e Myid = ∫σ·n dA, n a coordenada na espessura.
    Numa lâmina isolada dá a Figura 15.5: Ni pela n_d(x) de Nd e M1xd, e Myid = m1yd·ai. Na seção composta (L, U)
    a mesma integral reparte também o momento fora do plano de cada lâmina (HIPÓTESE, D-307)."""
    area = suu = svv = suv = su = sv = 0.0
    for lam in laminas:
        du, dv, L = _eixo(lam)
        nu, nv = -dv, du
        a = L * lam.espessura
        uc, vc = lam.centro
        i_s, i_n = lam.espessura * L ** 3 / 12.0, L * lam.espessura ** 3 / 12.0
        area += a
        su += a * uc
        sv += a * vc
        suu += a * uc * uc + i_s * du * du + i_n * nu * nu
        svv += a * vc * vc + i_s * dv * dv + i_n * nv * nv
        suv += a * uc * vc + i_s * du * dv + i_n * nu * nv
    uc0, vc0 = su / area, sv / area                       # ~0 (origem no centroide); tirado por segurança
    suu -= area * uc0 * uc0
    svv -= area * vc0 * vc0
    suv -= area * uc0 * vc0
    det = suu * svv - suv * suv
    # σ = N/A + a·(u − uc0) + b·(v − vc0), com ∫σ·u = My e ∫σ·v = Mx
    ka = (my * svv - mx * suv) / det
    kb = (mx * suu - my * suv) / det
    out = []
    for lam in laminas:
        du, dv, _L = _eixo(lam)
        nu, nv = -dv, du
        for i, (t0, t1) in enumerate(divisao_em_faixas(lam)):
            tm = (t0 + t1) / 2.0
            cu, cv = lam.u0 + du * tm, lam.v0 + dv * tm
            ai = t1 - t0
            sig = n / area + ka * (cu - uc0) + kb * (cv - vc0)
            m = (ka * nu + kb * nv) * ai * lam.espessura ** 3 / 12.0
            out.append(FaixaPilarParede(lam.id, i + 1, t0, t1, lam.espessura, (cu, cv), sig * ai * lam.espessura, m))
    return out


def esforcos_das_faixas_por_lamina(laminas, esforcos: dict, fator: float = 1.0) -> list[FaixaPilarParede]:
    """U.11d2: Ni e Myid das faixas de cada lâmina com os esforços dela no pórtico discretizado (`esforcos`: {id da
    lâmina: `contrato.EsforcoLamina`}, × `fator`, o γn), no lugar da repartição da seção inteira do
    `esforcos_das_faixas` (D-307). É a Figura 15.5 em cada lâmina: n_d(s) = N/L + 12·M_plano·s/L³, s do centro para
    (u1, v1), e Myid = m1yd·ai com m1yd = −M_fora/L (M_fora > 0 comprime a face −2, o Myid > 0 a do eixo 2)."""
    out = []
    for lam in laminas:
        e, L = esforcos[lam.id], lam.comprimento
        du, dv, _L = _eixo(lam)
        for i, (t0, t1) in enumerate(divisao_em_faixas(lam)):
            ai, tm = t1 - t0, (t0 + t1) / 2.0
            n = (e.N / L + 12.0 * e.M_plano * (tm - L / 2.0) / L ** 3) * ai
            out.append(FaixaPilarParede(lam.id, i + 1, t0, t1, lam.espessura, (lam.u0 + du * tm, lam.v0 + dv * tm),
                                        fator * n, -fator * e.M_fora / L * ai))
    return out


# --- U.11b2a: 2ª ordem localizada de cada faixa (15.9.3) -----------------------------------------------------------
FOLGA_DA_RETA = 0.01            # U.11d5: desvio do momento no nó interno até o qual ele está na reta base-topo, sobre o maior da faixa
ALFA_B_MAXIMO_FAIXA = 0.6       # 15.9.3: αb não precisa passar de 0,6 quando Myid < M1d,mín


@dataclass(frozen=True)
class SegundaOrdemFaixa:
    """Pilar isolado equivalente à faixa (15.9.3): seção ai × h, flexão em torno da menor dimensão."""
    lamina: str
    indice: int
    largura: float
    espessura: float
    le: float
    lam: float
    ni: float                # kN, o maior Ni de compressão entre topo e base
    m1d_a: float             # kN·m, o maior |Myid| dos extremos, já com o mínimo
    m1d_min: float
    alfa_b: float
    dispensada: bool         # lâmina dispensada pela 15.9.2 ou faixa com λ < λ1 (15.8.2)
    md_tot: float            # kN·m; com `nm1r`, o momento de 1ª ordem que cada arranjo amplifica
    nm1r: bool = False       # D-3512: λ entre 90 e 140, amplificado com a rigidez secante da seção armada da faixa
    # U.11d3 (D-4532), faixa do pórtico com as lajes: o momento no plano da faixa que age junto (kN·m, > 0 comprime a ponta
    # +1), (u, v, du, dv, w, t) dela nos eixos locais do pilar com a origem no centroide, e se `md_tot` já tem o sinal (> 0
    # comprime a face +2), como nas seções do topo e da base
    m_plano: float = 0.0
    lugar: tuple | None = None
    com_sinal: bool = False


def faixas_tracionadas(*estacoes) -> list[SegundaOrdemFaixa]:
    """U.11d2: as faixas tracionadas em cada estação, com o Ni (negativo) e o Myid dela, sem 2ª ordem nem mínimo. Com os
    esforços de cada lâmina a tração pode não aparecer na verificação da seção inteira."""
    return [SegundaOrdemFaixa(f.lamina, f.indice, f.largura, f.espessura, 0.0, 0.0, f.n, abs(f.m), 0.0, 1.0, True, abs(f.m))
            for faixas in estacoes for f in faixas if f.n < 0.0]


FOLGA_DA_ESPESSURA = 0.002    # m: duas vezes a folga com que o polígono importado é reconhecido como retângulo, L, U ou T (D-2061)


def faixa_ao_longo_da_parede(e, espessuras):
    """O `contrato.EsforcoLamina` `e` com a faixa ao longo da parede. No trecho de aba mais curto que a espessura da parede, a
    direção 1 (o lado maior, `torcao_laminar.faixa_do_retangulo`) é a da espessura: gira +90° (1' = 2 e 2' = −1), e com ela
    M_plano' = −M_fora e M_fora' = M_plano. Sem isso, λ, M1d,mín e γn sairiam do comprimento do trecho. Só gira quando o lado
    menor não é a espessura de nenhuma parede (`espessuras`) e o maior é."""
    x, y, dx, dy, w, t = e.faixa

    def e_parede(lado):
        return any(abs(lado - h) <= FOLGA_DA_ESPESSURA for h in espessuras)
    if e_parede(t) or not e_parede(w):
        return e
    return replace(e, faixa=(x, y, -dy, dx, t, w), M_plano=-e.M_fora, M_fora=e.M_plano, V_plano=e.V_fora, V_fora=-e.V_plano)


def esforcos_da_barra_unica(e, faixas, altura: float) -> tuple:
    """U.11d4 (D-4635): os `contrato.EsforcoLamina` do `contrato.EsforcoPilar` `e` nas `faixas` do lance (`torcao_laminar.Faixa`
    nos eixos globais, origem no centroide delas): N, Mx e My pela seção plana das faixas (Navier) e T pelo modelo isolado de
    que sai o J do lance (`torcao_laminar.esforcos_por_torsor`), como o TQS Pilar. O momento do torsor é o da ponta ou o maior
    da metade do lance, o que somar mais."""
    from estructo.pilares.contrato import EsforcoLamina
    from estructo.pilares.torcao_laminar import esforcos_por_torsor
    area = ixx = iyy = ixy = 0.0                                       # ∫x², ∫y² e ∫xy da área das faixas
    for f in faixas:
        a, i1, i2 = f.w * f.t, f.t * f.w ** 3 / 12.0, f.w * f.t ** 3 / 12.0
        area += a
        ixx += a * f.x ** 2 + i1 * f.dx ** 2 + i2 * f.dy ** 2
        iyy += a * f.y ** 2 + i1 * f.dy ** 2 + i2 * f.dx ** 2
        ixy += a * f.x * f.y + (i1 - i2) * f.dx * f.dy
    det = ixx * iyy - ixy ** 2                                         # σ = N/A + gx·x + gy·y, com ∫σx = My e ∫σy = −Mx
    gx, gy = (e.My * iyy + e.Mx * ixy) / det, (-e.Mx * ixx - e.My * ixy) / det
    t = -e.T if e.estacao == "topo" else e.T
    saida = []
    for k, (f, (n_t, mp, mf, mp_maior, mf_maior)) in enumerate(zip(faixas, esforcos_por_torsor(tuple(faixas), altura), strict=True)):
        a = f.w * f.t
        plano = (gx * f.dx + gy * f.dy) * f.t * f.w ** 3 / 12.0
        fora = (gx * f.dy - gy * f.dx) * f.w * f.t ** 3 / 12.0         # M_fora > 0 comprime a face −2
        saida.append(EsforcoLamina(
            e.pilar, e.lance, f"F{k + 1}", e.estacao, e.cota, e.combinacao, e.estado_limite, e.origem,
            N=a * (e.N / area + gx * f.x + gy * f.y) + t * n_t, M_plano=max(plano + t * mp, plano + t * mp_maior, key=abs),
            M_fora=max(fora + t * mf, fora + t * mf_maior, key=abs), n_qp=None if e.n_qp is None else e.n_qp * a / area,
            faixa=(f.x, f.y, f.dx, f.dy, f.w, f.t)))
    return tuple(saida)


def demandas_da_faixa_do_portico(lamina: str, topo, base, lugar, verificacao, fcd: float, comprimento: float, fator: float,
                                 n_qp: float | None = None, nos=(), **kw) -> list[SegundaOrdemFaixa]:
    """U.11d3 (D-4532): o que uma faixa do pórtico com as lajes (Modelo VI, D-2930) tem de resistir numa combinação, com os
    `contrato.EsforcoLamina` dela no `topo` e na `base` × `fator` (γn); `lugar` como no `SegundaOrdemFaixa`:
    - nas duas pontas, N com os dois momentos simultâneos (flexão oblíqua na seção w × t), na compressão e na tração;
    - no meio do lance, com compressão, o Md,tot da 15.9.3 na espessura (`segunda_ordem_das_faixas`, com o M1d,mín) nos dois
      sentidos, junto com o momento no plano αb·MA (15.8.2; HIPÓTESE: o diagrama de topo a base é linear). Sem 2ª ordem, só o
      M1d,A, sem o momento no plano (as pontas já têm os dois).
    `nos` (U.11d5, D-4640): os esforços dela logo abaixo e logo acima de cada nó interno, [(fração da altura do lance, `EsforcoLamina`)].
    São seções verificadas como as pontas e entram na 2ª ordem do lance (`segunda_ordem_das_faixas`); o momento no plano que a
    acompanha é o maior entre o αb·MA das pontas do lance e os dos nós, que já estão no vão, um de cada sinal."""
    w, t = lugar[4:6]
    out, faixas = [], []
    for e in (topo, base, *(x for _s, x in nos)):
        n, m = fator * e.N, -fator * e.M_fora
        faixas.append([FaixaPilarParede(lamina, 1, 0.0, w, t, lugar[:2], n, m)])
        out.append(SegundaOrdemFaixa(lamina, 1, w, t, 0.0, 0.0, n, m, 0.0, 1.0, True, m, m_plano=fator * e.M_plano,
                                     lugar=lugar, com_sinal=True))
    maior, menor = sorted((fator * topo.M_plano, fator * base.M_plano), key=abs, reverse=True)
    no_meio = maior * max(0.6 + 0.4 * menor / maior, 0.4) if maior else 0.0
    no_plano = [no_meio, *(fator * x.M_plano for _s, x in nos)]
    no_plano = [max(no_plano), min(no_plano)] if min(no_plano) < 0.0 < max(no_plano) else [max(no_plano, key=abs)]
    internas = [(s, fs) for (s, _x), fs in zip(nos, faixas[2:], strict=True)]
    for f in segunda_ordem_das_faixas(*faixas[:2], verificacao, fcd, comprimento, n_qp=n_qp, internas=internas, **kw):
        out += [replace(f, lugar=lugar, m_plano=m) for m in ([0.0] if f.dispensada else no_plano)]
    return out


def segunda_ordem_das_faixas(topo, base, verificacao, fcd: float, comprimento: float, *, le_da_lamina: bool = False,
                             m1d_min_coef=None, cargas_transversais: bool = False, caso_d: str | None = None,
                             altera_mb_tqs: bool = False, nm1r: bool = False, fluencia_phi: float = 0.0,
                             fck: float = 0.0, n_qp: float | dict | None = None, internas=()) -> list[SegundaOrdemFaixa]:
    """Md,tot de cada faixa como pilar isolado (15.9.3), pelo κ aproximado na forma direta (15.8.3.3.3), o mesmo do
    exemplo 25 do Kimura. `topo` e `base`: as faixas de `esforcos_das_faixas` nas duas seções do lance (mesma divisão);
    o Myid entra no αb com o sinal do diagrama (mesmo sinal = mesma face tracionada, como os momentos de seção do
    núcleo). `verificacao`: o `DispensaLocalizados` do lance (ℓe e λi de cada lâmina, Figura 15.4). `fcd` em kPa.
    - Pilar dispensado pela 15.9.2 (todas as lâminas com λi < 35 e fixado nas lajes) ou que não é pilar-parede: Md,tot =
      M1d,A em todas.
    - Myid abaixo de M1d,mín (11.3.3.4.3): M1d,A = M1d,mín e αb ≤ 0,6 (15.9.3).
    - ℓe da faixa: a norma não diz qual (D-308). Padrão CONSERVADOR: ℓe = ℓ (`comprimento`, a faixa como pilar
      isolado sem as lâminas vizinhas); `le_da_lamina` usa o ℓe da Figura 15.4 da lâmina. O redutor 0,85 da 15.9.2
      é só da verificação da dispensa e não entra aqui. λ = ℓe·√12/h; dispensa pela 15.8.2 (λ < λ1).
    - λ ≥ 90 na faixa com 2ª ordem: fora do κ aproximado, `ForaDoDominio`; com `nm1r` (D-3512, critério
      `pilares_esbeltos_nm1r`) e λ ≤ 140, a faixa leva o αb·M1d,A com a fluência da 15.8.4 (`fluencia_phi`, `fck` em
      MPa; N quase permanente do pilar `n_qp`, na proporção da área da faixa, ou {lâmina: N dela}, na da área da lâmina) e cada arranjo o amplifica pelo N-M-1/r (`md_tot_da_faixa`), como o TQS.
    - Faixa tracionada nos dois extremos: fica fora (o efeito de 2ª ordem é de compressão).
    - `cargas_transversais`, `caso_d` e `altera_mb_tqs` vão para o αb como no lance (`esbeltez.analisar_direcao`).
    - `internas` (U.11d5, D-4640): [(fração da altura do lance, as mesmas faixas)] das seções logo abaixo e logo acima dos nós internos.
      O lance é um só (ℓe = `comprimento`) e Ni é o maior de todas. Na faixa em que alguma sai da reta entre base e topo
      (`FOLGA_DA_RETA`), o nó age como carga no vão: αb = 1 (15.8.2 b) e M1d,A é o maior |Myid| de todas; senão, vale o αb das pontas."""
    from estructo.pilares.esbeltez import (
        CASO_D_MAIOR_EXTREMO,
        M1D_MIN_COEF,
        analisar_direcao,
    )
    from estructo.pilares.fluencia import momento_com_fluencia
    from estructo.pilares.pilar_padrao import LAMBDA_MAX_ACOPLADO, ForaDoDominio, kappa_aproximado_direto

    coef = M1D_MIN_COEF if m1d_min_coef is None else m1d_min_coef
    por_lamina = {lam.id: lam for lam in verificacao.laminas} if verificacao is not None else {}
    def quase_permanente(f):
        do_trecho = n_qp.get(f.lamina) if isinstance(n_qp, dict) else n_qp
        if do_trecho is None:
            return None
        area = sum(x.largura * x.espessura for x in topo if not isinstance(n_qp, dict) or x.lamina == f.lamina)
        return do_trecho * f.largura * f.espessura / area
    out = []
    for ft, fb, *nos in zip(topo, base, *(fs for _s, fs in internas), strict=True):
        if any((x.lamina, x.indice) != (ft.lamina, ft.indice) for x in (fb, *nos)):
            raise ValueError("topo e base com divisões em faixas diferentes")
        ni = max(x.n for x in (ft, fb, *nos))
        if ni <= 0.0:
            continue
        m_topo, m_base, no_vao = ft.m, fb.m, cargas_transversais
        if nos and any(abs(x.m - (fb.m + (ft.m - fb.m) * s)) > FOLGA_DA_RETA * max(abs(y.m) for y in (ft, fb, *nos))
                       for (s, _fs), x in zip(internas, nos, strict=True)):
            no_vao, m_topo = True, max((x.m for x in (ft, fb, *nos)), key=abs)
            m_base = m_topo
        a, h = ft.largura, ft.espessura
        le = por_lamina[ft.lamina].le if le_da_lamina else comprimento    # D-308; sem o 0,85 da 15.9.2 (só da dispensa)
        d = analisar_direcao(nd=ni, m_topo=m_topo, m_base=m_base, h=h, inercia=a * h ** 3 / 12.0, area=a * h, le=le,
                             fcd=fcd, m1d_min_coef=coef, cargas_transversais=no_vao,
                             caso_d=caso_d or CASO_D_MAIOR_EXTREMO, altera_mb_tqs=altera_mb_tqs)
        ab = d.alfa_b
        if max(abs(m_topo), abs(m_base)) < d.m1d_min:
            ab = min(ab, ALFA_B_MAXIMO_FAIXA)
        # λ1 com o αb sem o teto de 0,6 (λ1 menor, mais faixas com 2ª ordem: CONSERVADOR)
        # 15.9.2: a dispensa vale para o pilar inteiro (a condição em todas as lâminas), nunca lâmina a lâmina: com o
        # ℓe = ℓ da faixa, uma lâmina curta dispensada não tira da 2ª ordem as faixas dela (CONSERVADOR)
        # U.11d2: a seção sem lâmina acima de 5:1 não é pilar-parede (14.4.2.4) e não tem o efeito localizado da 15.9
        # U.11d3: sem `verificacao` (seção sem lâminas do Estructo), a 2ª ordem fica (CONSERVADOR)
        sem_2a = (verificacao is not None and (verificacao.dispensa or not verificacao.pilar_parede)) or d.lam < d.lambda_1
        pelo_nm1r = nm1r and not sem_2a and LIMITE_PROCESSO <= d.lam <= LAMBDA_MAX_ACOPLADO + 1e-9
        if not sem_2a and d.lam >= LIMITE_PROCESSO and not pelo_nm1r:
            raise ForaDoDominio(f"faixa {ft.lamina}-{ft.indice}: λ = {d.lam:.1f} ≥ 90, fora do processo aproximado "
                                "da 15.9.3")
        if sem_2a:
            md = d.m1d_a
        elif pelo_nm1r:
            md = momento_com_fluencia(m1=ab * d.m1d_a, nd=ni, n_qp=quase_permanente(ft), phi=fluencia_phi, fck=fck, ic=a * h ** 3 / 12.0, le=le)
        else:
            md = kappa_aproximado_direto(nd=ni, h=h, ac=a * h, fcd=fcd, le=le, lam=d.lam, m1d_a=d.m1d_a,
                                         alfa_b=ab).md_tot
        out.append(SegundaOrdemFaixa(ft.lamina, ft.indice, a, h, le, d.lam, ni, d.m1d_a, d.m1d_min, ab, sem_2a, md,
                                     pelo_nm1r))
    return out


# --- U.11b2b1: barras do arranjo em cada faixa e verificação da faixa (15.9.3) ---------------------------------------
@dataclass(frozen=True)
class DemandaFaixa:
    """O que a faixa tem de resistir numa combinação: Ni e Md,tot em torno da menor dimensão (15.9.3)."""
    combinacao: str
    faixa: SegundaOrdemFaixa


def barras_da_faixa(lamina, t0: float, t1: float, barras, tol: float = 1e-6):
    """Barras (`secao.geometria.Barra`, nos eixos da lâmina: u, v com a origem no centroide) dentro da faixa [t0, t1]
    da `lamina`, nos eixos da faixa: x ao longo da largura (do centro dela) e y na espessura (eixo 2 da lâmina, o eixo
    1 girado de +90°). Barra na divisa de duas faixas entra nas duas com metade da área (bitola φ/√2): HIPÓTESE, a
    barra serve às duas faixas sem ser contada duas vezes (D-307)."""
    from estructo.concreto.secao.geometria import Barra
    du, dv, L = _eixo(lamina)
    tm, out = (t0 + t1) / 2.0, []
    for b in barras:
        s = (b.x - lamina.u0) * du + (b.y - lamina.v0) * dv
        n = -(b.x - lamina.u0) * dv + (b.y - lamina.v0) * du
        if abs(n) > lamina.espessura / 2.0 + tol or s < t0 - tol or s > t1 + tol:
            continue
        divisa = (abs(s - t0) <= tol and t0 > tol) or (abs(s - t1) <= tol and t1 < L - tol)
        phi = b.bitola_mm / math.sqrt(2.0) if divisa else b.bitola_mm
        out.append(Barra(s - tm, n, phi, b.aco))
    return out


def barras_das_faixas_do_portico(lugares, barras, tol: float = 1e-4) -> dict:
    """U.11d3: {lugar: barras da faixa, nos eixos dela (x na largura, y na espessura, origem no centro)}. A barra na divisa de
    duas faixas não entra em nenhuma (D-4533), como o TQS."""
    from estructo.concreto.secao.geometria import Barra
    out: dict = {k: [] for k in lugares}
    for b in barras:
        dentro = []
        for k in out:
            u, v, du, dv, w, t = k
            s, n = (b.x - u) * du + (b.y - v) * dv, -(b.x - u) * dv + (b.y - v) * du
            if abs(s) <= w / 2.0 + tol and abs(n) <= t / 2.0 + tol:
                dentro.append((k, s, n))
        if len(dentro) == 1:
            k, s, n = dentro[0]
            out[k].append(Barra(s, n, b.bitola_mm, b.aco))
    return out


def _barras_divididas_entre_laminas(laminas, barras, tol: float = 1e-6):
    """Barra que cai em mais de uma lâmina (na face de encontro delas) entra em cada uma com a área dividida pelo
    número delas (bitola φ/√k), para não ser contada duas vezes (HIPÓTESE, D-307)."""
    from estructo.concreto.secao.geometria import Barra
    out = []
    for b in barras:
        k = 0
        for lam in laminas:
            du, dv, L = _eixo(lam)
            s = (b.x - lam.u0) * du + (b.y - lam.v0) * dv
            n = -(b.x - lam.u0) * dv + (b.y - lam.v0) * du
            if abs(n) <= lam.espessura / 2.0 + tol and -tol <= s <= L + tol:
                k += 1
        out.append(b if k <= 1 else Barra(b.x, b.y, b.bitola_mm / math.sqrt(k), b.aco))
    return out


def verificar_faixas(laminas, barras, demandas, concreto) -> str | None:
    """15.9.3: cada faixa, como pilar isolado de seção ai × h com as barras do arranjo que caem nela
    (`barras_da_faixa`), resiste a Ni com Md,tot nos dois sentidos da menor dimensão (o sinal do Md,tot do processo
    aproximado não é conhecido). Devolve o motivo da primeira faixa que não passa, ou None."""
    return primeira_falha_das_faixas(laminas, barras, demandas, concreto)[0]


def _secoes_das_faixas(laminas, barras, concreto, lugares=()):
    """{(lâmina, índice da faixa): seção da faixa}, montada sob demanda, com as barras divididas entre as lâminas."""
    from estructo.concreto.secao.geometria import SecaoConcreto
    por_id = {lam.id: lam for lam in laminas}
    do_portico = barras_das_faixas_do_portico(lugares, barras) if lugares else {}
    barras = _barras_divididas_entre_laminas(laminas, barras)
    cache = {}

    def secao(f):
        chave = f.lugar or (f.lamina, f.indice)
        if chave not in cache and f.lugar:
            cache[chave] = SecaoConcreto.retangular(concreto, f.lugar[4], f.lugar[5], do_portico[f.lugar])
        elif chave not in cache:
            lam = por_id[f.lamina]
            t0, t1 = divisao_em_faixas(lam)[f.indice - 1]
            cache[chave] = SecaoConcreto.retangular(concreto, t1 - t0, lam.espessura, barras_da_faixa(lam, t0, t1, barras))
        return cache[chave]
    return secao


def md_tot_da_faixa(sec, f) -> float | None:
    """Md,tot da faixa `f` com a seção armada `sec`: o do processo aproximado ou, com λ entre 90 e 140 (D-3512), o do
    pilar-padrão N-M-1/r com a rigidez secante dela (`pilar_padrao.secante_nm1r`), nunca abaixo do M1d,A. None: sem
    equilíbrio (a faixa não resiste a Ni ou perde a estabilidade)."""
    if not f.nm1r:
        return f.md_tot
    from estructo.pilares.pilar_padrao import ForaDoDominio, secante_nm1r
    try:
        # Mx (flexão na espessura) nos dois sentidos, com a menor rigidez: o sinal do momento na faixa não é conhecido
        return max(f.m1d_a, *(secante_nm1r(sec, nd=f.ni, beta=b, le=f.le, lam=f.lam, m1=f.md_tot).md_tot
                              for b in (math.pi / 2.0, -math.pi / 2.0)))
    except ForaDoDominio:
        return None


def _lugares(demandas) -> tuple:
    """As faixas do pórtico com as lajes (U.11d3) das `demandas`, sem repetir."""
    return tuple(dict.fromkeys(d.faixa.lugar for d in demandas if d.faixa.lugar))


def _resiste(sec, f) -> bool:
    from estructo.concreto.secao.elu import dentro_da_superficie
    md = md_tot_da_faixa(sec, f)
    return md is not None and all(dentro_da_superficie(sec, f.ni, m, f.m_plano) for m in ((md,) if f.com_sinal else (md, -md)))


def _motivo(f, sec, combinacao) -> str:
    md = md_tot_da_faixa(sec, f)
    if md is None:
        return (f"pilar-parede: faixa {f.lamina}-{f.indice} ({f.largura * 100:.0f} × {f.espessura * 100:.0f} cm, "
                f"{len(sec.barras)} barras, λ = {f.lam:.0f}) sem equilíbrio no N-M-1/r com Ni = {f.ni:.1f} kN "
                f"({combinacao}; 15.9.3)")
    return (f"pilar-parede: faixa {f.lamina}-{f.indice} ({f.largura * 100:.0f} × {f.espessura * 100:.0f} cm, "
            f"{len(sec.barras)} barras) não resiste a Ni = {f.ni:.1f} kN com Md,tot = {abs(md):.2f} kN·m "
            + (f"e {abs(f.m_plano):.2f} kN·m no plano " if f.lugar else "") + f"({combinacao}; 15.9.3)")


_FALHAS: dict = {}             # VI.10d7: {impressão dos argumentos: (motivo, índice)} das últimas verificações
_FALHAS_MAX = 4096


def primeira_falha_das_faixas(laminas, barras, demandas, concreto) -> tuple[str | None, int | None]:
    """(motivo, índice em `demandas`) da primeira demanda que a faixa não resiste (`verificar_faixas`), ou (None, None).
    VI.10d7: guardado pela impressão exata (pickle) dos argumentos; a uniformização entre lances refaz o lance e volta
    ao mesmo arranjo com as mesmas demandas (mesma função, mesmos argumentos: mesmo resultado)."""
    import hashlib
    import pickle
    try:
        chave = hashlib.sha256(pickle.dumps((laminas, barras, demandas, concreto), protocol=5)).digest()
    except Exception:          # noqa: BLE001 — argumento sem pickle: sem guardar
        return _primeira_falha_das_faixas(laminas, barras, demandas, concreto)
    r = _FALHAS.get(chave)
    if r is None:
        r = _primeira_falha_das_faixas(laminas, barras, demandas, concreto)
        while len(_FALHAS) >= _FALHAS_MAX:
            _FALHAS.pop(next(iter(_FALHAS)))
        _FALHAS[chave] = r
    return r


def _primeira_falha_das_faixas(laminas, barras, demandas, concreto) -> tuple[str | None, int | None]:
    secao = _secoes_das_faixas(laminas, barras, concreto, _lugares(demandas))
    for i, d in enumerate(demandas):
        sec = secao(d.faixa)
        if not _resiste(sec, d.faixa):
            return _motivo(d.faixa, sec, d.combinacao), i
    return None, None


def motivo_da_demanda(laminas, barras, demandas, concreto, indice: int) -> str | None:
    """VI.10d7: só a demanda `indice` (a que recusou o arranjo anterior): o motivo, no texto de `verificar_faixas`, se a
    faixa dela não a resiste; senão None. É a mesma conta que `verificar_faixas` faz nessa demanda, então um motivo
    aqui garante que `verificar_faixas` também recusa o arranjo (talvez por uma demanda anterior na lista)."""
    d = demandas[indice]
    sec = _secoes_das_faixas(laminas, barras, concreto, _lugares(demandas))(d.faixa)
    return None if _resiste(sec, d.faixa) else _motivo(d.faixa, sec, d.combinacao)
