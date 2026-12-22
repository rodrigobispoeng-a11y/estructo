"""Armadura transversal do pilar: estribos (18.4.3), grampos (18.2.4) e força cortante pelo modelo I (17.4.2.2) (U.10c1).

NBR 6118:2023 com a Emenda 1:2026. Sem Qt. Unidades: kN, m, kPa nas tensões de cálculo; mm nas bitolas e nos
espaçamentos; MPa em fck e fyk (como na norma).

Estribos (18.4.3): φt ≥ máx(5 mm, φℓ/4); s ≤ mín(200 mm, menor dimensão da seção, 12φℓ no CA-50 ou 24φℓ no CA-25).
Com φt < φℓ/4 (mesmo aço), s ≤ 90 000·(φt²/φℓ)·(1/fyk). Com cortante, vale também o limite da 18.3.3.2 (o menor).

Força cortante, modelo I, por direção, com bw a largura e d a altura útil no plano da cortante:
  VRd2 = 0,27·αv2·fcd·bw·d, αv2 = 1 − fck/250;
  Vc0 = 0,6·fctd·bw·d, fctd = 0,7·fct,m/γc (8.2.5);
  Vc = 0 com a seção toda tracionada no ELU (linha neutra fora); Vc0 na flexão simples e na flexo-tração com a linha
  neutra cortando a seção; Vc = Vc0·(1 + M0/MSd,máx) ≤ 2·Vc0 na flexo-compressão, M0 = N·W1/Ac (sem protensão);
  Asw/s = (VSd − Vc)/(0,9·d·fywd), fywd ≤ 435 MPa; mínimo da 17.4.1.1.1: 0,2·fct,m/fywk·bw (estribo a 90°).
HIPÓTESES (D-238; o texto `porque` as marca para o memorial):
  - flexo-tração: seção toda tracionada no ELU quando a excentricidade |M/N| não passa da distância do centroide à
    armadura (d − h/2), o caso de pequena excentricidade com as duas armaduras tracionadas; aí Vc = 0;
  - o N de M0 deve ser o das ações com γf = 1,0 (`n_gama_1`); sem ele, usa-se Nd/γf,máx (padrão 1,5, o maior γ das
    combinações normais da NBR 8681). Só é a favor da segurança quando todas as parcelas de N comprimem;
  - com M = 0 na flexo-compressão, Vc = 2·Vc0 (o limite da expressão);
  - dispensa (17.4.1.1.2 c): só com compressão (N > 0, pilar predominantemente comprimido), tensão na seção bruta
    (estádio I) e "não ultrapassar fctk" lido como fctk,inf = 0,7·fct,m (CONSERVADORA).
Grampos (18.2.4): o estribo protege as barras de canto e as que estão a até 20φt do canto (distância entre eixos ao
longo da face, a partir do eixo da barra de canto), se nesse trecho houver no máximo duas barras além da de canto;
as outras precisam de grampo. Com mais de duas no trecho, todas as do trecho ficam sem a proteção daquele canto
(LEITURA CONSERVADORA do texto, D-238). Supõe barra em cada canto (exigida pela 18.4.2.2).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.concreto.ancoragem import fctm

FYWD_MAX = 435_000.0          # kPa (17.4.2.2)


@dataclass(frozen=True)
class EstriboMinimo:
    phi_t_min: float          # mm
    s_max: float              # mm
    porque: str


def aco_do_estribo(phi_t_mm: float) -> str:
    """Aço do estribo pela bitola: CA-60 no φ5 (a NBR 7480 só tem φ5 em CA-60), CA-50 nas outras; a mesma HIPÓTESE do
    U.13b (`armacao_modelo.aco_do_estribo`)."""
    return "CA-60" if abs(phi_t_mm - 5.0) < 1e-9 else "CA-50"


def estribo_18_4_3(phi_long_mm: float, menor_dimensao: float, *, aco: str = "CA-50",
                   phi_t_mm: float | None = None, fyk: float = 500.0, mesmo_aco: bool | None = None,
                   phi_long_min_mm: float | None = None) -> EstriboMinimo:
    """Diâmetro mínimo e espaçamento máximo dos estribos do pilar (18.4.3). `phi_t_mm` dado e menor que φℓ/4 aplica
    a alternativa s ≤ 90 000·(φt²/φℓ)/fyk (mesmo aço nas duas armaduras).
    Bitolas mistas (U.10b2b): `phi_long_mm` é a maior (φt ≥ φℓ/4 e a alternativa) e `phi_long_min_mm` a menor, usada
    no s ≤ 12φℓ, que protege a barra mais fina contra a flambagem (CONSERVADOR); None = a mesma."""
    fator = {"CA-50": 12.0, "CA-25": 24.0}.get(aco)
    if fator is None:
        raise ValueError(f"aço sem limite na 18.4.3: {aco}")
    if mesmo_aco is None:
        # A9 do CT-D4 (06/12/2026): a alternativa φt < φℓ/4 só vale com o mesmo tipo de aço no estribo e na barra
        # longitudinal (18.4.3); o φ5 é CA-60 (`aco_do_estribo`) e não serve para a CA-50
        mesmo_aco = phi_t_mm is None or aco_do_estribo(phi_t_mm) == aco
    phi_fino = phi_long_mm if phi_long_min_mm is None else min(phi_long_min_mm, phi_long_mm)
    phi_min = max(5.0, phi_long_mm / 4.0)
    s = min(200.0, menor_dimensao * 1000.0, fator * phi_fino)
    mx, mn = ("φℓ,máx", "φℓ,mín") if phi_fino < phi_long_mm else ("φℓ", "φℓ")
    txt = (f"φt ≥ máx(5; {mx}/4) = {phi_min:g} mm; s ≤ mín(200; {menor_dimensao * 1000:.0f}; "
           f"{fator:g}{mn} = {fator * phi_fino:g}) = {s:g} mm")
    if phi_t_mm is not None and phi_t_mm < phi_min:
        if phi_t_mm < 5.0:
            raise ValueError("φt < 5 mm não é permitido (18.4.3)")
        if not mesmo_aco:
            raise ValueError("φt < φℓ/4 só com o mesmo tipo de aço nas duas armaduras (18.4.3)")
        s_red = 90_000.0 * phi_t_mm ** 2 / phi_long_mm / fyk
        s = min(s, s_red)
        txt += f"; φt = {phi_t_mm:g} < φℓ/4: s ≤ 90 000·φt²/(φℓ·fyk) = {s_red:.0f} mm"
        phi_min = phi_t_mm
    return EstriboMinimo(phi_min, s, txt)


@dataclass(frozen=True)
class Cortante:
    vsd: float
    vrd2: float
    vc0: float
    vc: float
    asw_s_calc: float         # m²/m (VSd − Vc)/(0,9·d·fywd), ≥ 0
    asw_s_min: float          # m²/m (17.4.1.1.1)
    dispensa_minimo: bool     # 17.4.1.1.2 c): só o mínimo da Seção 18
    s_max: float              # mm (18.3.3.2)
    st_max: float             # mm, espaçamento transversal entre ramos (18.3.3.2)
    porque: str
    # PL.9: os dados da conta, para o relatório de cisalhamento; fora da comparação e do repr
    bw: float | None = field(default=None, compare=False, repr=False)      # m
    d: float | None = field(default=None, compare=False, repr=False)       # m
    n_sd: float | None = field(default=None, compare=False, repr=False)    # kN
    m_sd: float | None = field(default=None, compare=False, repr=False)    # kN·m, no plano da cortante
    m0: float | None = field(default=None, compare=False, repr=False)      # kN·m; None fora da flexo-compressão

    @property
    def ok_biela(self) -> bool:
        return abs(self.vsd) <= self.vrd2 + 1e-9

    @property
    def asw_s(self) -> float:
        """Asw/s a adotar: o calculado, com o mínimo da 17.4.1.1.1 quando não há dispensa."""
        return self.asw_s_calc if self.dispensa_minimo else max(self.asw_s_calc, self.asw_s_min)


def cortante_modelo_i(*, vsd: float, n_sd: float, m_sd: float, bw: float, h: float, d: float, fck: float,
                      gama_c: float = 1.4, fywk: float = 500.0, gama_s: float = 1.15, gama_f_max: float = 1.5,
                      n_gama_1: float | None = None, w_ac: float | None = None,
                      dispensa_pela_cortante: bool = False) -> Cortante:
    """Cortante numa direção do pilar (modelo I, estribos a 90°). `n_sd` > 0 compressão, `m_sd` o momento de cálculo
    no plano da cortante (o MSd,máx da seção), `h` a altura da seção nesse plano, `d` a altura útil. `n_gama_1`: o N
    concomitante com γf = 1,0 para o M0 (sem ele, Nd/`gama_f_max`, D-238). `w_ac`: W/Ac da seção real na borda
    tracionada (m) para o M0 (17.4.2.2); sem ele, h/6 do retângulo bw × h."""
    fcd = fck * 1000.0 / gama_c
    vrd2 = 0.27 * (1.0 - fck / 250.0) * fcd * bw * d
    f_ctm = fctm(fck) * 1000.0                       # kPa
    fctd = 0.7 * f_ctm / gama_c
    vc0 = 0.6 * fctd * bw * d
    ac, w = bw * h, bw * h * h / 6.0
    s_menor = n_sd / ac - abs(m_sd) / w              # compressão positiva, estádio I (dispensa)
    m0 = None
    e_s = d - h / 2.0                                # do centroide à armadura mais afastada
    if n_sd < 0.0:
        if abs(m_sd) <= abs(n_sd) * e_s:
            vc, caso = 0.0, f"flexo-tração com |M/N| ≤ {e_s:.3f} m: seção toda tracionada no ELU, Vc = 0 (hipótese D-238)"
        else:
            vc, caso = vc0, "flexo-tração com a linha neutra na seção: Vc = Vc0"
    elif n_sd == 0.0:
        vc, caso = vc0, "flexão simples: Vc = Vc0"
    else:
        n0 = n_gama_1 if n_gama_1 is not None else n_sd / gama_f_max
        m0 = max(n0, 0.0) * (w / ac if w_ac is None else w_ac)
        vc = 2.0 * vc0 if m_sd == 0.0 else min(vc0 * (1.0 + m0 / abs(m_sd)), 2.0 * vc0)
        origem = "N com γf = 1,0" if n_gama_1 is not None else f"Nd/{gama_f_max:g} (hipótese D-238)"
        caso = f"flexo-compressão: M0 = N·W/Ac = {m0:.2f} kN·m ({origem}), Vc = Vc0·(1 + M0/MSd) ≤ 2·Vc0"
    fywd = min(fywk * 1000.0 / gama_s, FYWD_MAX)
    calc = max(0.0, (abs(vsd) - vc) / (0.9 * d * fywd))
    minimo = 0.2 * f_ctm / (fywk * 1000.0) * bw
    dispensa = n_sd > 0.0 and s_menor >= -0.7 * f_ctm and abs(vsd) <= vc
    if dispensa_pela_cortante:      # IP.2f (D-1374): como o TQS, só N de compressão e VSd ≤ Vc (17.4.1.1.2 c)
        dispensa = n_sd > 0.0 and abs(vsd) <= vc
    if abs(vsd) <= 0.67 * vrd2:
        s_max = min(0.6 * d * 1000.0, 300.0)
    else:
        s_max = min(0.3 * d * 1000.0, 200.0)
    st_max = min(d * 1000.0, 800.0) if abs(vsd) <= 0.20 * vrd2 else min(0.6 * d * 1000.0, 350.0)
    disp = (", dispensado pela 17.4.1.1.2 c (estádio I, fctk,inf; hipótese conservadora D-238)" if dispensa else "")
    txt = (f"VRd2 = {vrd2:.1f} kN; Vc0 = {vc0:.1f} kN; {caso}; Asw/s = {calc * 1e4:.2f} cm²/m"
           f" (mín. {minimo * 1e4:.2f}{disp})")
    return Cortante(vsd, vrd2, vc0, vc, calc, minimo, dispensa, s_max, st_max, txt,
                    bw, d, n_sd, m_sd, m0)


def barras_sem_protecao(barras, *, phi_t_mm: float, tol: float = 1e-6) -> list[int]:
    """Índices das barras (estribo retangular, barra em cada canto) que precisam de grampo pela 18.2.4."""
    lim = 20.0 * phi_t_mm / 1000.0
    xs = [bb.x for bb in barras]
    ys = [bb.y for bb in barras]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    precisa = set()
    # faces: (coordenada fixa, eixo ao longo, início, fim)
    for fixo, ao_longo, ini, fim in ((("y", y0), "x", x0, x1), (("y", y1), "x", x0, x1),
                                     (("x", x0), "y", y0, y1), (("x", x1), "y", y0, y1)):
        eixo_f, valor = fixo
        na_face = [i for i, bb in enumerate(barras) if abs(getattr(bb, eixo_f) - valor) <= tol]
        meio = [i for i in na_face if ini + tol < getattr(barras[i], ao_longo) < fim - tol]
        for i in meio:
            p = getattr(barras[i], ao_longo)
            protegida = False
            for canto in (ini, fim):
                if abs(p - canto) <= lim + tol:
                    no_trecho = [j for j in meio if abs(getattr(barras[j], ao_longo) - canto) <= lim + tol]
                    if len(no_trecho) <= 2:
                        protegida = True
            if not protegida:
                precisa.add(i)
    return sorted(precisa)


def dimensoes_retangulo(secao) -> tuple[float, float]:
    ext = secao.extremos()
    return float(ext[:, 0].max() - ext[:, 0].min()), float(ext[:, 1].max() - ext[:, 1].min())


def altura_util(h: float, cobrimento: float, phi_t_mm: float, phi_l_mm: float) -> float:
    """d = h − (c + φt + φℓ/2), com a barra de canto (aproximação usual para o pilar)."""
    return h - (cobrimento + (phi_t_mm + phi_l_mm / 2.0) / 1000.0)



# ------------------------------------------------------------------ U.10c2: torção (17.5) e estribo do lance

THETA_MODELO_I = 45.0          # graus: com o modelo I da cortante, a torção também usa θ = 45° (17.7.2.1)


@dataclass(frozen=True)
class Torcao:
    """Torção uniforme no retângulo b × h pela seção vazada equivalente (17.5.1.4.1), θ = 45° (17.7.2.1)."""
    tsd: float                # kN·m, em módulo
    he: float                 # m
    ae: float                 # m²
    ue: float                 # m
    pelos_cantos: bool        # A/u < 2·c1: he = A/u e Ae pelos eixos das barras de canto (17.5.1.4.1, Emenda 1)
    trd2: float               # kN·m (17.5.1.5)
    a90_s: float              # m²/m num ramo periférico (17.5.1.6 a)
    asl_ue: float             # m²/m de ue (17.5.1.6 b)
    asl_ue_min: float         # m²/m de ue: 0,2·fct,m/fywk·he (17.5.1.2)
    porque: str
    lados: tuple = (0.0, 0.0)  # m, lados do contorno de Ae em x e em y (2·(lx + ly) = ue)

    @property
    def asl_total(self) -> float:
        """Asl adotada no perímetro ue (m²), com a mínima."""
        return max(self.asl_ue, self.asl_ue_min) * self.ue


def torcao_modelo_i(*, tsd: float, b: float, h: float, c1: float, fck: float, gama_c: float = 1.4,
                    fywk: float = 500.0, gama_s: float = 1.15) -> Torcao:
    """Torção de cálculo `tsd` (kN·m) no retângulo b × h (m); `c1` do eixo da barra de canto à face (m).
    Seção vazada equivalente pelo motor das vigas (`vigas.torcao.parede`, mesma 17.5.1.4.1, em cm)."""
    from estructo.vigas.torcao import parede

    p = parede(min(b, h) * 100.0, max(b, h) * 100.0, c1 * 100.0)
    he, ae, ue = p.he / 100.0, p.ae / 1e4, p.ue / 100.0
    t = abs(tsd)
    fcd = fck * 1000.0 / gama_c
    fywd = min(fywk * 1000.0 / gama_s, FYWD_MAX)                     # 17.5.1.6: fywd ≤ 435 MPa
    trd2 = 0.5 * (1.0 - fck / 250.0) * fcd * ae * he                 # 17.5.1.5 com sen 2θ = 1
    a90 = t / (2.0 * ae * fywd)                                      # TRd3 = (A90/s)·fywd·2·Ae·cotg θ
    asl = t / (2.0 * ae * fywd)                                      # TRd4 = (Asl/ue)·2·Ae·fywd·tg θ
    rho = 0.2 * fctm(fck) / min(fywk, 500.0)                         # 17.5.1.2, fywk ≤ 500 MPa
    canto = ", Ae pelos eixos das barras de canto (A/u < 2·c1)" if p.pelos_cantos else ""
    if p.he_limitado:                                                # D-1228: he = A/u ≤ bw − 2·c1
        canto = ", he limitado a bw − 2·c1 e Ae pelos eixos das barras de canto (D-1228)"
    txt = (f"TSd = {t:.2f} kN·m; he = {he * 100:.2f} cm, Ae = {ae * 1e4:.1f} cm², ue = {ue * 100:.1f} cm{canto}; "
           f"TRd2 = {trd2:.2f} kN·m; A90/s = {a90 * 1e4:.2f} cm²/m por ramo; Asl/ue = {asl * 1e4:.2f} cm²/m")
    lados = (p.lado_b / 100.0, p.lado_h / 100.0) if b <= h else (p.lado_h / 100.0, p.lado_b / 100.0)
    he_min = p.a_u / 100.0 if p.he_limitado else he                  # D-1228: mínima com A/u (conservador)
    return Torcao(t, he, ae, ue, p.pelos_cantos, trd2, a90, asl, rho * he_min, txt, lados)


@dataclass(frozen=True)
class SolicitacaoTransversal:
    """Esforços de uma combinação para a armadura transversal do lance: VSd e TSd são os maiores módulos das estações,
    N o menor (o de menor Vc, a favor da segurança) e os momentos os MSd,máx das seções verificadas (17.4.2.2)."""
    combinacao: str
    n: float
    vx: float
    vy: float
    t: float
    mx_max: float
    my_max: float
    n_gama_1: float | None = None


def solicitacoes_transversais(verificadas, esforcos) -> list[SolicitacaoTransversal]:
    """Uma `SolicitacaoTransversal` por combinação, das seções verificadas do lance (`arranjos.Escolha.resultado.
    verificadas`, com a 2ª ordem local e o M1d,mín) e dos `EsforcoPilar` do lance."""
    combs = []
    for e in esforcos:
        if e.combinacao not in combs:
            combs.append(e.combinacao)
    out = []
    for c in combs:
        es = [e for e in esforcos if e.combinacao == c]
        vs = [v.secao for v in verificadas if v.secao.combinacao == c]
        if not vs:
            raise ValueError(f"combinação {c} sem seção verificada no lance")
        out.append(SolicitacaoTransversal(
            c, min(e.N for e in es), max(abs(e.Vx) for e in es), max(abs(e.Vy) for e in es),
            max(abs(e.T) for e in es), max(abs(s.mx) for s in vs), max(abs(s.my) for s in vs)))
    return out


@dataclass(frozen=True)
class TransversalCombinacao:
    combinacao: str
    cortante_x: Cortante      # Vx: bw = h, altura b
    cortante_y: Cortante      # Vy: bw = b, altura h
    torcao: Torcao | None
    interacao_x: float        # VSd/VRd2 + TSd/TRd2 (17.7.2.2)
    interacao_y: float
    por_ramo_x: float         # m²/m exigidos num ramo paralelo a x (cortante + torção, com os mínimos)
    por_ramo_y: float
    s_max_x: float            # mm, 18.3.3.2 com a interação VSd/VRd2 + TSd/TRd2 no lugar de VSd/VRd2 (D-239)
    s_max_y: float
    torcoes: tuple = ()       # seção composta (17.5.1.4.2): Torcao de cada retângulo; vazio = só `torcao`

    @property
    def asl_torcao(self) -> float:
        """Asl total de torção (m²): a soma dos retângulos da seção composta, ou a do retângulo único."""
        if self.torcoes:
            return sum(t.asl_total for t in self.torcoes)
        return self.torcao.asl_total if self.torcao else 0.0

    @property
    def ok(self) -> bool:
        return self.interacao_x <= 1.0 + 1e-9 and self.interacao_y <= 1.0 + 1e-9


@dataclass(frozen=True)
class EstriboLance:
    phi_t: float | None       # mm; None se nenhuma bitola passa
    s: float | None           # mm
    governa: str              # o que fixou o espaçamento
    combinacoes: tuple        # TransversalCombinacao com o φt adotado
    minimo: EstriboMinimo | None
    recusadas: tuple          # (φt, motivo)
    asl_torcao: float         # m², a maior Asl total de torção das combinações (17.7.1.2: somar à de flexão)
    porque: str

    @property
    def ok(self) -> bool:
        return self.phi_t is not None and all(c.ok for c in self.combinacoes)

    def texto(self) -> str:
        if self.phi_t is None:
            return "sem estribo possível"
        return f"φ{self.phi_t:g} c/{self.s / 10:g}".replace(".", ",")


# IP.2f (D-1374): com a dispensa como o TQS, TSd abaixo desta fração de TRd2 não entra (resíduo da torção de
# compatibilidade com a rigidez à torção dos pilares dividida, 14.6.6.2 e 17.5.1.2; mesmo limite das vigas, D-1229)
TORCAO_RESIDUAL_TRD2 = 0.05


def _transversal(sol: SolicitacaoTransversal, *, b, h, phi_t, phi_l, cobrimento, fck, gama_c, fywk, gama_s,
                 gama_f_max, ramos, dispensa_pela_cortante=False) -> TransversalCombinacao:
    kw = {"fck": fck, "gama_c": gama_c, "fywk": fywk, "gama_s": gama_s, "gama_f_max": gama_f_max,
          "n_gama_1": sol.n_gama_1, "dispensa_pela_cortante": dispensa_pela_cortante}
    dx, dy = altura_util(b, cobrimento, phi_t, phi_l), altura_util(h, cobrimento, phi_t, phi_l)
    cx = cortante_modelo_i(vsd=sol.vx, n_sd=sol.n, m_sd=sol.my_max, bw=h, h=b, d=dx, **kw)
    cy = cortante_modelo_i(vsd=sol.vy, n_sd=sol.n, m_sd=sol.mx_max, bw=b, h=h, d=dy, **kw)
    tor = None
    if sol.t > 0.0:
        c1 = cobrimento + (phi_t + phi_l / 2.0) / 1000.0
        tor = torcao_modelo_i(tsd=sol.t, b=b, h=h, c1=c1, fck=fck, gama_c=gama_c, fywk=fywk, gama_s=gama_s)
        if dispensa_pela_cortante and tor.tsd < TORCAO_RESIDUAL_TRD2 * tor.trd2:
            tor = None              # IP.2f (D-1374): resíduo de torção desprezado, como nas vigas (D-1229) e no TQS
    t_rel = tor.tsd / tor.trd2 if tor else 0.0

    def por_ramo(c: Cortante) -> float:
        # 17.7.2.3: soma da cortante (em `ramos` ramos) com a torção (só no ramo periférico); mínimo da 17.4.1.1.1
        # sem a dispensa, e o da 17.5.1.2 com torção (mesma expressão, com o bw da direção: hipótese D-239)
        exigido = c.asw_s_calc / ramos + (tor.a90_s if tor else 0.0)
        minimo = c.asw_s_min / ramos if (tor is not None or not c.dispensa_minimo) else 0.0
        return max(exigido, minimo)

    def s_max(interacao: float, d: float) -> float:
        # 18.3.3.2 com a interação das bielas (17.7.2.2) no lugar de VSd/VRd2: igual sem torção, menor com ela
        return min(0.6 * d * 1000.0, 300.0) if interacao <= 0.67 else min(0.3 * d * 1000.0, 200.0)

    ix, iy = abs(sol.vx) / cx.vrd2 + t_rel, abs(sol.vy) / cy.vrd2 + t_rel
    return TransversalCombinacao(sol.combinacao, cx, cy, tor, ix, iy, por_ramo(cx), por_ramo(cy), s_max(ix, dx),
                                 s_max(iy, dy))


# D-2062 (Eng. Rodrigo, cartão de 11/12/2026, «Tabela do TQS como padrão»): estribo mínimo do pilar pela maior bitola
# longitudinal, a tabela do critério do TQS Pilar do escritório (OBRA-7, PRJ-0001.INS L13/L14, conferida no LISPIL):
# φℓ 10 → φ5; 12,5, 16 e 20 → φ6,3; 25 → φ8. Acima de 25 mm (fora da tabela do TQS), φ10. A 18.4.3 (φt ≥ φℓ/4)
# continua valendo por cima (`estribo_18_4_3`).
TABELA_ESTRIBO_ESCRITORIO = ((10.0, 5.0), (20.0, 6.3), (25.0, 8.0), (1e9, 10.0))


def estribo_minimo_da_tabela(phi_l_mm: float) -> float:
    """φt mínimo (mm) da tabela do escritório para a maior bitola longitudinal φℓ (mm)."""
    return next(t for lim, t in TABELA_ESTRIBO_ESCRITORIO if phi_l_mm <= lim + 1e-9)


def estribo_do_lance(solicitacoes, *, b: float, h: float, phi_l: float, cobrimento: float, fck: float,
                     bitolas_t=(5.0, 6.3, 8.0, 10.0), passo: float = 10.0, gama_c: float = 1.4, fywk: float = 500.0,
                     gama_s: float = 1.15, gama_f_max: float = 1.5, ramos: int = 2, aco: str = "CA-50",
                     phi_l_min: float | None = None, menor_dimensao: float | None = None,
                     transversal=None, dispensa_pela_cortante: bool = False,
                     tabela_bitola: bool = False) -> EstriboLance:
    """Estribo único do lance (U.10c2) para as cortantes e torções de todas as combinações: para cada φt das
    `bitolas_t`, s = o menor entre o exigido pela área (cortante + torção, 17.7.2.3), o da 18.4.3 e o da 18.3.3.2 de
    cada combinação, arredondado para baixo em múltiplos de `passo` (mm). Fica a bitola de menor consumo (área de um
    ramo por metro; empate: a menor). Só os `ramos` do estribo periférico contam (grampos não, a favor da segurança).
    φt ≤ menor dimensão/10 (18.3.3.2). Bitolas mistas: `phi_l` é a maior (d, c1 e φt ≥ φℓ/4) e `phi_l_min` a menor
    (s ≤ 12φℓ da 18.4.3). L, U e vazada (U.10b2f): `menor_dimensao` = menor espessura (D-301) e `transversal(sol,
    phi_t)` dá a `TransversalCombinacao` da seção (`transversal_poligonal`). `tabela_bitola` (D-2062): φt nunca
    abaixo do da tabela do escritório pela maior φℓ (`estribo_minimo_da_tabela`)."""
    if not solicitacoes:
        raise ValueError("sem combinação para a armadura transversal")
    if ramos < 2 or passo <= 0:
        raise ValueError("ramos ≥ 2 e passo > 0")
    from estructo.vigas.flexao import ErroEntrada

    kw = {"b": b, "h": h, "phi_l": phi_l, "cobrimento": cobrimento, "fck": fck, "gama_c": gama_c, "fywk": fywk,
          "gama_s": gama_s, "gama_f_max": gama_f_max, "ramos": ramos, "dispensa_pela_cortante": dispensa_pela_cortante}
    menor = min(b, h) if menor_dimensao is None else menor_dimensao
    fazer = transversal or (lambda s, phi_t: _transversal(s, phi_t=phi_t, **kw))
    melhor, recusadas = None, []
    phi_tab = estribo_minimo_da_tabela(phi_l) if tabela_bitola else 0.0
    for phi_t in sorted(bitolas_t):
        if phi_t < phi_tab - 1e-9:
            recusadas.append((phi_t, f"φt < φ{phi_tab:g} da tabela do escritório para φℓ = {phi_l:g} mm (D-2062)"))
            continue
        if phi_t > menor * 1000.0 / 10.0:
            recusadas.append((phi_t, f"φt > bw/10 = {menor * 100:g} mm (18.3.3.2)"))
            continue
        try:
            minimo = estribo_18_4_3(phi_l, menor, aco=aco, phi_t_mm=phi_t, phi_long_min_mm=phi_l_min)
        except ValueError as exc:
            recusadas.append((phi_t, str(exc)))
            continue
        try:
            combs = [fazer(s, phi_t) for s in solicitacoes]
        except ErroEntrada as exc:                                    # seção vazada impossível (17.5.1.4.1)
            recusadas.append((phi_t, str(exc)))
            continue
        a1 = math.pi * (phi_t / 1000.0) ** 2 / 4.0
        limites = [(minimo.s_max, "18.4.3")]
        for c in combs:
            # 18.3.3.2 só na direção em que o estribo é exigido pela cortante ou pela torção; com a dispensa da
            # 17.4.1.1.2 c) vale só o mínimo da Seção 18 (18.4.3)
            for direcao, req, s_dir in (("x", c.por_ramo_x, c.s_max_x), ("y", c.por_ramo_y, c.s_max_y)):
                if req > 0.0:
                    limites += [(a1 / req * 1000.0, f"área em {direcao} ({c.combinacao})"),
                                (s_dir, f"18.3.3.2 em {direcao} ({c.combinacao})")]
        s_lim, governa = min(limites, key=lambda par: par[0])
        s = math.floor(s_lim / passo + 1e-9) * passo
        if s <= 0.0:
            recusadas.append((phi_t, f"espaçamento abaixo de {passo:g} mm ({governa})"))
            continue
        consumo = a1 / s
        if melhor is None or consumo < melhor[0] - 1e-15:
            melhor = (consumo, phi_t, s, governa, tuple(combs), minimo)
    if melhor is None:
        return EstriboLance(None, None, "", (), None, tuple(recusadas), 0.0, "nenhuma bitola de estribo passa")
    _, phi_t, s, governa, combs, minimo = melhor
    asl = max((c.asl_torcao for c in combs), default=0.0)
    txt = (f"φ{phi_t:g} c/{s:g} mm, governa {governa}; {minimo.porque}; HIPÓTESES CONSERVADORAS (D-239): mínimo da "
           "17.5.1.2 nas duas direções com o bw de cada uma, só os ramos do estribo periférico (sem grampos), N "
           "mínimo e VSd, TSd e MSd máximos das estações da combinação, 18.3.3.2 com a interação das bielas")
    falhas = [c.combinacao for c in combs if not c.ok]
    if falhas:
        txt += f"; bielas: VSd/VRd2 + TSd/TRd2 > 1 em {', '.join(falhas)} (17.7.2.2)"
    if asl > 0.0:
        txt += (f"; Asl de torção = {asl * 1e4:.2f} cm² no perímetro ue, a somar à armadura de flexão na zona "
                "tracionada (17.7.1.2)")
    return EstriboLance(phi_t, s, governa, combs, minimo, tuple(recusadas), asl, txt)
