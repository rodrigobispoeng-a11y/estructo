"""P.12c-escada: motor da escada lisa (lance reto armado como laje em uma direção). Sem Qt.

A escada lisa do modelo tem o arranjo por regra (P.6g1, D-352), sem esforços. Este motor faz o cálculo que a
calculadora isolada (Ferramentas › Calculadora › Escada) mostra e que o detalhamento poderá usar depois. Hipóteses
(D-891, a validar; as conservadoras marcadas):

1. esquema: laje biapoiada nas duas pontas do lance, vão ℓ em projeção horizontal entre os eixos dos apoios, sem
   patamar e sem continuidade (Pinheiro, Fundamentos do Concreto e Projeto de Edifícios, EESC-USP, 2010, cap. 17
   «Escadas», escada armada longitudinalmente; Carvalho e Pinheiro, Cálculo e Detalhamento de Estruturas Usuais de
   Concreto Armado, vol. 2, cap. de escadas);
2. cargas em projeção horizontal (kN/m²): peso próprio 25·hm, com hm = h/cos α + e/2 (espessura média com os degraus,
   `modelo.escadas.espessura_media`; mesma fonte), revestimento g2 e acidental q (NBR 6120:2019; o padrão 3,0 kN/m² é o
   de escadas com acesso público, CONSERVADOR para as de uso privativo, como no D-575);
3. ELU combinação normal, γg = γq = 1,4 (NBR 8681; NBR 6118:2023, 11.7.1): Md = pd·ℓ²/8; Vd = pd·ℓ/2 sem a redução por
   cos α (CONSERVADORA); a força normal da rampa fica fora (pequena, a favor da segurança na flexão simples);
4. flexão numa faixa de 1 m com a espessura h medida na perpendicular à rampa: d = h − c − φ/2, As pela flexão simples
   do motor das lajes (`lajes.dimensionamento.as_flexao`, NBR 6118 17.2), As,mín = ρmín·h (Tabela 19.1 e 17.3),
   s ≤ mín(2h; 20 cm) e φ ≤ h/8 (20.1); distribuição transversal ≥ 20 % da principal, ≥ 0,9 cm²/m e ≥ 0,5·ρmín·h,
   s ≤ 33 cm (Tabela 19.1 e 20.1), como a laje armada em uma direção;
5. cortante sem estribos: Vd ≤ VRd1 = τRd·k·(1,2 + 40ρ1)·bw·d (19.4.1), ρ1 com a principal adotada (toda ela chega ao
   apoio);
6. patamar (P.12c-escada2): trecho horizontal de comprimento ℓp no pé ou no topo, com a mesma espessura h e carga
   25·h + g2 + q; o vão é ℓ + ℓp, biapoiado nos eixos dos apoios extremos; Mmáx onde V = 0 (cargas uniformes por
   trecho) e Vd pela maior reação. A barra que dobra na quebra lance–patamar fica no detalhamento (P.6g);
7. flecha (P.12c-escada2), NBR 6118:2023 17.3.2.1 com o motor de ELS das vigas (`vigas.els.flecha`): combinação quase
   permanente g + ψ2·q (Tabela 11.2; ψ2 = 0,3 residencial), seção de 1 m × h, (EI)eq de Branson com Mr = 1,5·fctm·Ic/yt,
   αe = Es/Ecs (D-291), agregado granito, fluência com ξ(t0) de t0 = 1 mês (αf = 2 − ξ(t0), sem As′); a viga
   equivalente é horizontal, de vão ℓ + ℓp em projeção, com β da deformada das cargas por trecho; limite ℓ/250
   (aceitabilidade visual, Tabela 13.3) sobre o vão em projeção;
8. negativo das pontas (P.12c-escada3), por ponta (pé e topo), pelo vínculo escolhido:
   - «apoiado» (padrão; borda sem continuidade): Md = 0 e a armadura negativa de borda mínima, ρs ≥ 0,67·ρmín
     (Tabela 19.1), estendida ao menos 0,15·ℓ da face do apoio (19.3.3.2), com ℓ = vão total em projeção (a largura
     do lance não é vão: as bordas laterais são livres);
   - «engastado» (lance contínuo com laje ou viga rígida): momento de engaste pelo método das forças, rotação nula
     na ponta (∫M·m·ds/EI = 0), com ds = dx/cos α no lance e dx no patamar (mesma h e mesmo E); ρs ≥ ρmín
     (Tabela 19.1, armaduras negativas); extensão ao longo da barra, da face do apoio, ≥ máx(x0/cos α + aℓ + 10φ;
     ℓb,nec), com x0 o ponto de momento nulo em projeção medido do EIXO (a face fica mais perto dele: CONSERVADOR;
     1/cos α também no patamar: CONSERVADOR), aℓ = 1,5·d (laje sem armadura transversal, 19.4.1 remetendo a
     18.3.2.3.1), 10φ além do ponto de tensão nula e ℓb,nec do início da ancoragem na ponta (9.4.2.5, boa aderência,
     α = 1); na apoiada, 0,15 do vão desenvolvido (lance inclinado + patamar), CONSERVADOR;
   - o positivo e a flecha ficam os do biapoiado (o engaste pode não se formar: torção da viga, fissuração), e a
     cortante é a maior das duas leituras (CONSERVADOR: envoltória biapoiado × engastado); VRd1 é o menor entre o do
     positivo e o de cada negativo engastado (a armadura tracionada junto ao engaste é a de cima, 19.4.1);
   - com as duas pontas engastadas em cotas diferentes, o empuxo horizontal (efeito de pórtico) fica fora: uma ponta
     é admitida livre na horizontal (viga em projeção).

Unidades: m, kN, kN/m², MPa; As em cm²/m.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field

from estructo.lajes import dimensionamento as dm

GAMA_F = 1.4                 # NBR 8681 (NBR 6118:2023, 11.7.1)
GAMA_CONCRETO = 25.0         # kN/m³, NBR 6120:2019 (concreto armado)
LADOS_PATAMAR = ("topo", "pé")
VINCULOS = ("apoiado", "engastado")             # item 8
PONTAS = ("pé", "topo")
ES = 210000.0                # MPa (8.3.5)


@dataclass
class DadosEscadaLisa:
    nome: str = "E1"
    vao: float = 3.0             # m, ℓ do lance em projeção horizontal (sem patamar: entre os eixos dos apoios)
    largura: float = 1.20        # m
    h: float = 0.12              # m, na perpendicular à rampa
    espelho: float = 0.175       # m
    piso: float = 0.28           # m
    revestimento: float = 1.0    # kN/m², em projeção
    acidental: float = 3.0       # kN/m², em projeção (NBR 6120:2019; D-891 item 2)
    fck: float = 30.0            # MPa
    cobrimento: float = 0.025    # m (CAA II das lajes, NBR 6118 Tabela 7.2)
    fyk: float = 500.0
    patamar: float = 0.0         # m, ℓp em projeção (0 = sem patamar; item 6)
    lado_patamar: str = "topo"   # "topo" ou "pé"
    psi2: float = 0.3            # Tabela 11.2 (residencial); item 7
    t0: float = 1.0              # meses, idade da carga de longa duração (item 7)
    limite_flecha: int = 250     # denominador de ℓ (Tabela 13.3)
    vinculo_pe: str = "apoiado"  # item 8: "apoiado" ou "engastado"
    vinculo_topo: str = "apoiado"

    def validar(self) -> None:
        for nome in ("vao", "largura", "h", "espelho", "piso", "fck", "cobrimento", "t0"):
            if not getattr(self, nome) > 0:
                raise ValueError(f"{nome} deve ser positivo")
        if self.revestimento < 0 or self.acidental < 0 or self.patamar < 0:
            raise ValueError("as cargas e o patamar não podem ser negativos")
        if self.cobrimento >= self.h / 2:
            raise ValueError("o cobrimento precisa ser menor que h/2")
        if self.lado_patamar not in LADOS_PATAMAR:
            raise ValueError(f"lado do patamar {self.lado_patamar!r} desconhecido (topo, pé)")
        if not 0 <= self.psi2 <= 1:
            raise ValueError("ψ2 vai de 0 a 1")
        for v in (self.vinculo_pe, self.vinculo_topo):
            if v not in VINCULOS:
                raise ValueError(f"vínculo da ponta {v!r} desconhecido (apoiado, engastado)")

    @property
    def vao_total(self) -> float:
        return self.vao + self.patamar


def _br(v: float) -> str:
    return f"{v:.2f}".replace(".", ",")


def trechos(d: DadosEscadaLisa, lance: float, patamar: float) -> list[tuple[float, float, float]]:
    """(x0, x1, p) do pé (x = 0) ao topo, cargas por m² em projeção."""
    if d.patamar <= 0:
        return [(0.0, d.vao, lance)]
    if d.lado_patamar == "pé":
        return [(0.0, d.patamar, patamar), (d.patamar, d.vao_total, lance)]
    return [(0.0, d.vao, lance), (d.vao, d.vao_total, patamar)]


def reacoes(tr, L: float) -> tuple[float, float]:
    """(RA no pé, RB no topo) da viga biapoiada com cargas uniformes por trecho (equilíbrio de momentos)."""
    total = sum(p * (b - a) for a, b, p in tr)
    rb = sum(p * (b - a) * (a + b) / 2 for a, b, p in tr) / L
    return total - rb, rb


def momento(tr, L: float, x: float) -> float:
    ra, _ = reacoes(tr, L)
    return ra * x - sum(p * (min(b, x) - a) * (x - (a + min(b, x)) / 2) for a, b, p in tr if x > a)


def momento_maximo(tr, L: float) -> tuple[float, float]:
    """(Mmáx, x): onde a cortante zera (trecho em que RA − Σ p·Δx muda de sinal)."""
    ra, _ = reacoes(tr, L)
    v = ra
    for a, b, p in tr:
        if p > 0 and v - p * (b - a) <= 0:
            x = a + v / p
            return momento(tr, L, x), x
        v -= p * (b - a)
    return 0.0, 0.0


def beta_da_deformada(tr, L: float, n: int = 4001) -> float:
    """β tal que a = β·Mmáx·ℓ²/EI (EI = 1): curvatura M(x), integrada duas vezes com y(0) = y(ℓ) = 0 (trapézios)."""
    h = L / (n - 1)
    m = [momento(tr, L, i * h) for i in range(n)]
    teta = [0.0]
    for i in range(1, n):
        teta.append(teta[-1] + (m[i - 1] + m[i]) / 2 * h)          # θ(x) − θ(0) = ∫ M
    y = [0.0]
    for i in range(1, n):
        y.append(y[-1] + (teta[i - 1] + teta[i]) / 2 * h)           # ∫ θ sem θ(0)
    corr = y[-1] / L                                                  # θ(0) = −y(ℓ)/ℓ
    flecha = max(yi - corr * i * h for i, yi in enumerate(y))
    flecha = max(flecha, -min(yi - corr * i * h for i, yi in enumerate(y)))
    return flecha / (momento_maximo(tr, L)[0] * L ** 2)


def momentos_de_engaste(tr, L: float, engaste_pe: bool, engaste_topo: bool, pesos=None) -> tuple[float, float]:
    """(XA no pé, XB no topo), kN·m/m de tração em cima (≥ 0 para carga para baixo), da viga de vão L em projeção com
    as cargas por trecho `tr` e as pontas engastadas pedidas; ponta apoiada dá 0. Método das forças (item 8):
    M(x) = M0(x) − XA·(1 − x/L) − XB·x/L, com ∫M·mA·w = ∫M·mB·w = 0 nas pontas engastadas, mA = 1 − x/L, mB = x/L
    e w = flexibilidade relativa por trecho (`pesos` = [(x0, x1, w)], 1/cos α no lance; None = EI constante)."""
    if not (engaste_pe or engaste_topo):
        return 0.0, 0.0
    pesos = pesos or [(0.0, L, 1.0)]

    def w(x):
        return next((p for a, b, p in pesos if a - 1e-12 <= x <= b + 1e-12), pesos[-1][2])
    cortes = [c for a, b, _ in tr for c in (a, b)] + [c for a, b, _ in pesos for c in (a, b)]
    # os pesos são constantes por pedaço: o ponto de Simpson no corte exato pega o peso de um dos lados, por isso
    # integra-se pedaço a pedaço com o peso do meio
    xs = sorted({0.0, L, *(c for c in cortes if 0.0 < c < L)})

    def integral(f):
        tot = 0.0
        for a, b in itertools.pairwise(xs):
            wm = w((a + b) / 2)
            tot += wm * (b - a) / 6 * (f(a) + 4 * f((a + b) / 2) + f(b))
        return tot
    ma, mb = (lambda x: 1 - x / L), (lambda x: x / L)
    m0 = lambda x: momento(tr, L, x)
    f_aa, f_ab, f_bb = integral(lambda x: ma(x) ** 2), integral(lambda x: ma(x) * mb(x)), integral(lambda x: mb(x) ** 2)
    g_a, g_b = integral(lambda x: m0(x) * ma(x)), integral(lambda x: m0(x) * mb(x))
    if engaste_pe and engaste_topo:
        det = f_aa * f_bb - f_ab ** 2
        return (g_a * f_bb - g_b * f_ab) / det, (g_b * f_aa - g_a * f_ab) / det
    if engaste_pe:
        return g_a / f_aa, 0.0
    return 0.0, g_b / f_bb


def _momento_nulo(f, L: float, do_pe: bool, n: int = 2000) -> float:
    """Distância do eixo da ponta ao primeiro ponto em que o momento com o engaste `f(x)` deixa de tracionar em cima
    (bissecção no 1º intervalo da varredura com troca de sinal); L se não trocar."""
    g = (lambda t: f(t)) if do_pe else (lambda t: f(L - t))
    passo = L / n
    t0 = 0.0
    for i in range(1, n + 1):
        t1 = i * passo
        if g(t1) >= 0.0:
            a, b = t0, t1
            for _ in range(60):
                c = (a + b) / 2
                a, b = (c, b) if g(c) < 0 else (a, c)
            return (a + b) / 2
        t0 = t1
    return L


@dataclass
class NegativoPonta:
    """Negativo de uma ponta do lance (item 8)."""
    ponta: str                   # "pé" ou "topo"
    vinculo: str
    momento: float               # kN·m/m, característico, de engaste (0 apoiado)
    camada: dm.Camada
    extensao: float              # m, da face do apoio
    momento_nulo: float = 0.0    # m, x0 do eixo do apoio (engastado)
    ancoragem: float = 0.0       # m, ℓb,nec (engastado)
    regra_extensao: str = ""


class NaoCabe(ValueError):
    """O Md (do vão ou de um negativo) não cabe no lance com armadura simples: a escada é impossível de dimensionar
    como está (ID.2, D-1291), não um dado inválido."""


@dataclass
class ResultadoEscadaLisa:
    dados: DadosEscadaLisa
    alfa: float                  # rad
    hm: float                    # m, espessura média em projeção
    peso_proprio: float          # kN/m², do lance
    carga: float                 # kN/m², característica total do lance
    carga_patamar: float         # kN/m² (0 sem patamar)
    md: float                    # kN·m/m
    x_md: float                  # m, do pé
    vd: float                    # kN/m
    principal: dm.Camada
    distribuicao: dm.Camada
    vrd1: float                  # kN/m
    reacao: float                # kN/m de largura, característica, a maior das duas
    flecha: object = None        # `vigas.els.Flecha` (cm, kN·cm)
    avisos: list = field(default_factory=list)
    negativos: dict = field(default_factory=dict)      # ponta → NegativoPonta (item 8)

    @property
    def cortante_ok(self) -> bool:
        return self.vd <= self.vrd1 + 1e-9

    @property
    def flecha_ok(self) -> bool:
        return self.flecha is None or self.flecha.ok

    @property
    def ok(self) -> bool:
        return (self.principal.ok and self.distribuicao.ok and self.cortante_ok and self.flecha_ok
                and not self.principal.avisos and all(n.camada.ok and not n.camada.avisos
                                                      for n in self.negativos.values()))


def _flecha(d: DadosEscadaLisa, tr_qp, pr: dm.Camada):
    from estructo.vigas import els
    from estructo.vigas import flexao as fx
    L = d.vao_total
    mqp, _x = momento_maximo(tr_qp, L)
    sec = fx.Secao(100.0, 100.0 * d.h, 100.0, 0.0)
    arm = els.Armadura(pr.as_efetiva, 100.0 * pr.d, 0.0, 0.0, pr.bitola, 100.0 * (d.h - pr.d))
    # Es em kN/cm² (o motor das vigas trabalha em kN e cm; com 210 000 o αe saía 10 vezes maior, P.12c-escada4)
    return els.flecha(sec, True, arm, 100.0 * mqp, fx.concreto(d.fck), els.modulo(d.fck, "granito"), ES / 10.0,
                      "biapoiado", 100.0 * L, d.t0, d.limite_flecha, beta=beta_da_deformada(tr_qp, L))


def _lance(d: DadosEscadaLisa) -> tuple[float, float]:
    """(x0, x1) do lance inclinado no vão em projeção."""
    if d.patamar > 0 and d.lado_patamar == "pé":
        return d.patamar, d.vao_total
    return 0.0, d.vao


def _negativos(d: DadosEscadaLisa, tr, L: float, xa: float, xb: float, par, rho: float, ac: float,
               phi_max: float, um_cos: float) -> dict:
    from estructo.concreto.ancoragem import lb_nec
    s_max = min(2 * d.h, 0.20)                                         # 20.1
    saida = {}
    for ponta, vinc, x in (("pé", d.vinculo_pe, xa), ("topo", d.vinculo_topo, xb)):
        engastado = vinc == "engastado"
        phi = min(par.bitolas)
        for _ in range(3):
            dd = d.h - d.cobrimento - phi / 2000
            if engastado:
                papel, as_min, regra = dm.NEGATIVA_CONTINUIDADE, rho * ac, "Tabela 19.1: armadura negativa, ρs ≥ ρmín"
            else:
                papel, as_min, regra = (dm.NEGATIVA_BORDA, 0.67 * rho * ac,
                                        "Tabela 19.1: borda sem continuidade, ρs ≥ 0,67·ρmín")
            try:
                cam = dm._camada(papel, "longitudinal", dm.SUPERIOR, GAMA_F * x, d.h, dd, as_min, regra, s_max,
                                 phi_max, par, lado=ponta)
            except ValueError as erro:
                raise NaoCabe(f"negativo do {ponta}: Md = {_br(GAMA_F * x)} kN·m/m não cabe no lance de "
                                 f"h = {d.h * 100:g} cm com armadura simples ({erro}); aumentar h") from erro
            if cam.bitola == phi:
                break
            phi = cam.bitola
        if not engastado:
            # ℓ desenvolvido (lance inclinado + patamar), CONSERVADOR sobre o vão em projeção
            saida[ponta] = NegativoPonta(ponta, vinc, 0.0, cam, 0.15 * (d.vao * um_cos + d.patamar),
                                         regra_extensao="0,15·ℓ da face do apoio (19.3.3.2), ℓ desenvolvido")
            continue

        def m_total(t):
            return momento(tr, L, t) - xa * (1 - t / L) - xb * t / L
        x0 = _momento_nulo(m_total, L, ponta == "pé")
        razao = cam.as_calc / cam.as_efetiva if cam.as_efetiva > 0 else 1.0
        lbn = lb_nec(d.fck, cam.bitola, min(razao, 1.0), 1.0, "CA-60" if d.fyk >= 600 else "CA-50") / 1000.0
        # x0 em projeção vira comprimento ao longo da barra por 1/cos α (CONSERVADOR se a ponta for de patamar);
        # aℓ = 1,5·d na laje sem armadura transversal (19.4.1, último parágrafo, remetendo a 18.3.2.3.1)
        ext = max(x0 * um_cos + 1.5 * cam.d + 10 * cam.bitola / 1000.0, lbn)
        saida[ponta] = NegativoPonta(ponta, vinc, x, cam, ext, x0, lbn,
                                     "máx(x0/cos α + 1,5·d + 10φ; ℓb,nec) ao longo da barra, da face do apoio "
                                     "(19.4.1, 18.3.2.3.1, 9.4.2.5)")
    return saida


def calcular(d: DadosEscadaLisa) -> ResultadoEscadaLisa:
    """ValueError com o motivo (dado inválido ou Md que não cabe com armadura simples)."""
    d.validar()
    alfa = math.atan2(d.espelho, d.piso)
    hm = d.h / math.cos(alfa) + d.espelho / 2                         # D-891 item 2
    pp = GAMA_CONCRETO * hm
    pp_pat = GAMA_CONCRETO * d.h                                       # item 6
    g1, g2 = pp + d.revestimento, pp_pat + d.revestimento
    p, p_pat = g1 + d.acidental, (g2 + d.acidental if d.patamar > 0 else 0.0)
    L = d.vao_total
    tr = trechos(d, p, p_pat)
    mk, x_md = momento_maximo(tr, L)
    md = GAMA_F * mk                                                   # item 3 (sem patamar: p·ℓ²/8)
    pesos = [(a, b, 1.0 / math.cos(alfa) if (a, b) == _lance(d) else 1.0) for a, b, _ in tr]   # ds = dx/cos α no lance
    eng_pe, eng_topo = d.vinculo_pe == "engastado", d.vinculo_topo == "engastado"
    xa, xb = momentos_de_engaste(tr, L, eng_pe, eng_topo, pesos)
    ra0, rb0 = reacoes(tr, L)
    # item 8: cortante pela envoltória biapoiado × engastado (V = V0 + (XA − XB)/L)
    vd = GAMA_F * max(ra0, rb0, ra0 + (xa - xb) / L, rb0 - (xa - xb) / L)
    par = dm.ParametrosLaje(fck=d.fck, cobrimento=d.cobrimento, fyk=d.fyk)
    ac = d.h * 1e4                                                     # cm² por metro
    rho = dm.rho_min_tabela(d.fck)
    phi_max = d.h * 1000 / 8                                           # mm (20.1)
    phi = min(par.bitolas)
    for _ in range(3):                                                 # d com a bitola adotada (item 4)
        dd = d.h - d.cobrimento - phi / 2000
        try:
            pr = dm._camada(dm.PRINCIPAL, "longitudinal", dm.INFERIOR, md, d.h, dd, rho * ac,
                            "Tabela 19.1: ρs ≥ ρmín", min(2 * d.h, 0.20), phi_max, par)
        except ValueError as erro:          # o motor de flexão recusa a seção (armadura dupla, x/d além do limite)
            raise NaoCabe(f"Md = {_br(md)} kN·m/m não cabe no lance de h = {d.h * 100:g} cm com armadura simples "
                             f"({erro}); aumentar h") from erro
        if pr.bitola == phi:
            break
        phi = pr.bitola
    as_dist = max(0.2 * pr.as_efetiva, 0.9, 0.5 * rho * ac)
    di = dm._camada(dm.SECUNDARIA, "transversal", dm.INFERIOR, 0.0, d.h, dd - phi / 2000, as_dist,
                    "Tabela 19.1: ≥ 20 % da principal, ≥ 0,9 cm²/m e ρs ≥ 0,5·ρmín", 0.33, phi_max, par)
    from estructo.lajes.trelicada import vrd1
    negativos = _negativos(d, tr, L, xa, xb, par, rho, ac, phi_max, 1.0 / math.cos(alfa))
    # item 8: na ponta engastada a armadura tracionada junto ao apoio é o negativo (As1 de 19.4.1); vale o menor VRd1
    v1 = min([vrd1(1.0, dd, pr.as_efetiva, d.fck)]
             + [vrd1(1.0, n.camada.d, n.camada.as_efetiva, d.fck) for n in negativos.values() if n.vinculo == "engastado"])
    q_qp = d.psi2 * d.acidental                                        # item 7
    tr_qp = trechos(d, g1 + q_qp, g2 + q_qp if d.patamar > 0 else 0.0)
    r = ResultadoEscadaLisa(d, alfa, hm, pp, p, p_pat, md, x_md, vd, pr, di, v1, max(reacoes(tr, L)),
                            _flecha(d, tr_qp, pr))
    r.negativos = negativos
    r.avisos += [f"{c.papel}: {a}" for c in (pr, di) for a in c.avisos]
    r.avisos += [f"negativo do {n.ponta}: {a}" for n in r.negativos.values() for a in n.camada.avisos]
    if not r.cortante_ok:
        r.avisos.append(f"Vd = {_br(vd)} kN/m > VRd1 = {_br(v1)} kN/m (19.4.1): aumentar h")
    if not r.flecha_ok:
        f = r.flecha
        r.avisos.append(f"flecha total {_br(f.at)} cm > ℓ/{d.limite_flecha} = {_br(f.lim)} cm (17.3.2.1, Tabela 13.3): "
                        "aumentar h ou prever contraflecha")
    return r
