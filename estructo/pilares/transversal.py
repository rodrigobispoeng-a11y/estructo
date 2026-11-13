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

from dataclasses import dataclass

from estructo.concreto.ancoragem import fctm

FYWD_MAX = 435_000.0          # kPa (17.4.2.2)


@dataclass(frozen=True)
class EstriboMinimo:
    phi_t_min: float          # mm
    s_max: float              # mm
    porque: str


def estribo_18_4_3(phi_long_mm: float, menor_dimensao: float, *, aco: str = "CA-50",
                   phi_t_mm: float | None = None, fyk: float = 500.0, mesmo_aco: bool = True) -> EstriboMinimo:
    """Diâmetro mínimo e espaçamento máximo dos estribos do pilar (18.4.3). `phi_t_mm` dado e menor que φℓ/4 aplica
    a alternativa s ≤ 90 000·(φt²/φℓ)/fyk (mesmo aço nas duas armaduras)."""
    fator = {"CA-50": 12.0, "CA-25": 24.0}.get(aco)
    if fator is None:
        raise ValueError(f"aço sem limite na 18.4.3: {aco}")
    phi_min = max(5.0, phi_long_mm / 4.0)
    s = min(200.0, menor_dimensao * 1000.0, fator * phi_long_mm)
    txt = (f"φt ≥ máx(5; φℓ/4) = {phi_min:g} mm; s ≤ mín(200; {menor_dimensao * 1000:.0f}; "
           f"{fator:g}φℓ = {fator * phi_long_mm:g}) = {s:g} mm")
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

    @property
    def ok_biela(self) -> bool:
        return abs(self.vsd) <= self.vrd2 + 1e-9

    @property
    def asw_s(self) -> float:
        """Asw/s a adotar: o calculado, com o mínimo da 17.4.1.1.1 quando não há dispensa."""
        return self.asw_s_calc if self.dispensa_minimo else max(self.asw_s_calc, self.asw_s_min)


def cortante_modelo_i(*, vsd: float, n_sd: float, m_sd: float, bw: float, h: float, d: float, fck: float,
                      gama_c: float = 1.4, fywk: float = 500.0, gama_s: float = 1.15, gama_f_max: float = 1.5,
                      n_gama_1: float | None = None) -> Cortante:
    """Cortante numa direção do pilar (modelo I, estribos a 90°). `n_sd` > 0 compressão, `m_sd` o momento de cálculo
    no plano da cortante (o MSd,máx da seção), `h` a altura da seção nesse plano, `d` a altura útil. `n_gama_1`: o N
    concomitante com γf = 1,0 para o M0 (sem ele, Nd/`gama_f_max`, D-238)."""
    fcd = fck * 1000.0 / gama_c
    vrd2 = 0.27 * (1.0 - fck / 250.0) * fcd * bw * d
    f_ctm = fctm(fck) * 1000.0                       # kPa
    fctd = 0.7 * f_ctm / gama_c
    vc0 = 0.6 * fctd * bw * d
    ac, w = bw * h, bw * h * h / 6.0
    s_menor = n_sd / ac - abs(m_sd) / w              # compressão positiva, estádio I (dispensa)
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
        m0 = max(n0, 0.0) * w / ac
        vc = 2.0 * vc0 if m_sd == 0.0 else min(vc0 * (1.0 + m0 / abs(m_sd)), 2.0 * vc0)
        origem = "N com γf = 1,0" if n_gama_1 is not None else f"Nd/{gama_f_max:g} (hipótese D-238)"
        caso = f"flexo-compressão: M0 = N·W/Ac = {m0:.2f} kN·m ({origem}), Vc = Vc0·(1 + M0/MSd) ≤ 2·Vc0"
    fywd = min(fywk * 1000.0 / gama_s, FYWD_MAX)
    calc = max(0.0, (abs(vsd) - vc) / (0.9 * d * fywd))
    minimo = 0.2 * f_ctm / (fywk * 1000.0) * bw
    dispensa = n_sd > 0.0 and s_menor >= -0.7 * f_ctm and abs(vsd) <= vc
    if abs(vsd) <= 0.67 * vrd2:
        s_max = min(0.6 * d * 1000.0, 300.0)
    else:
        s_max = min(0.3 * d * 1000.0, 200.0)
    st_max = min(d * 1000.0, 800.0) if abs(vsd) <= 0.20 * vrd2 else min(0.6 * d * 1000.0, 350.0)
    disp = (", dispensado pela 17.4.1.1.2 c (estádio I, fctk,inf; hipótese conservadora D-238)" if dispensa else "")
    txt = (f"VRd2 = {vrd2:.1f} kN; Vc0 = {vc0:.1f} kN; {caso}; Asw/s = {calc * 1e4:.2f} cm²/m"
           f" (mín. {minimo * 1e4:.2f}{disp})")
    return Cortante(vsd, vrd2, vc0, vc, calc, minimo, dispensa, s_max, st_max, txt)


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

