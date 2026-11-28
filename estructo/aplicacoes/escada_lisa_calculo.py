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
   (aceitabilidade visual, Tabela 13.3) sobre o vão em projeção.

Unidades: m, kN, kN/m², MPa; As em cm²/m.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.lajes import dimensionamento as dm

GAMA_F = 1.4                 # NBR 8681 (NBR 6118:2023, 11.7.1)
GAMA_CONCRETO = 25.0         # kN/m³, NBR 6120:2019 (concreto armado)
LADOS_PATAMAR = ("topo", "pé")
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

    @property
    def cortante_ok(self) -> bool:
        return self.vd <= self.vrd1 + 1e-9

    @property
    def flecha_ok(self) -> bool:
        return self.flecha is None or self.flecha.ok

    @property
    def ok(self) -> bool:
        return (self.principal.ok and self.distribuicao.ok and self.cortante_ok and self.flecha_ok
                and not self.principal.avisos)


def _flecha(d: DadosEscadaLisa, tr_qp, pr: dm.Camada):
    from estructo.vigas import els
    from estructo.vigas import flexao as fx
    L = d.vao_total
    mqp, _x = momento_maximo(tr_qp, L)
    sec = fx.Secao(100.0, 100.0 * d.h, 100.0, 0.0)
    arm = els.Armadura(pr.as_efetiva, 100.0 * pr.d, 0.0, 0.0, pr.bitola, 100.0 * (d.h - pr.d))
    return els.flecha(sec, True, arm, 100.0 * mqp, fx.concreto(d.fck), els.modulo(d.fck, "granito"), ES,
                      "biapoiado", 100.0 * L, d.t0, d.limite_flecha, beta=beta_da_deformada(tr_qp, L))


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
    vd = GAMA_F * max(reacoes(tr, L))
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
            raise ValueError(f"Md = {_br(md)} kN·m/m não cabe no lance de h = {d.h * 100:g} cm com armadura simples "
                             f"({erro}); aumentar h") from erro
        if pr.bitola == phi:
            break
        phi = pr.bitola
    as_dist = max(0.2 * pr.as_efetiva, 0.9, 0.5 * rho * ac)
    di = dm._camada(dm.SECUNDARIA, "transversal", dm.INFERIOR, 0.0, d.h, dd - phi / 2000, as_dist,
                    "Tabela 19.1: ≥ 20 % da principal, ≥ 0,9 cm²/m e ρs ≥ 0,5·ρmín", 0.33, phi_max, par)
    from estructo.lajes.trelicada import vrd1
    v1 = vrd1(1.0, dd, pr.as_efetiva, d.fck)
    q_qp = d.psi2 * d.acidental                                        # item 7
    tr_qp = trechos(d, g1 + q_qp, g2 + q_qp if d.patamar > 0 else 0.0)
    r = ResultadoEscadaLisa(d, alfa, hm, pp, p, p_pat, md, x_md, vd, pr, di, v1, max(reacoes(tr, L)),
                            _flecha(d, tr_qp, pr))
    r.avisos += [f"{c.papel}: {a}" for c in (pr, di) for a in c.avisos]
    if not r.cortante_ok:
        r.avisos.append(f"Vd = {_br(vd)} kN/m > VRd1 = {_br(v1)} kN/m (19.4.1): aumentar h")
    if not r.flecha_ok:
        f = r.flecha
        r.avisos.append(f"flecha total {_br(f.at)} cm > ℓ/{d.limite_flecha} = {_br(f.lim)} cm (17.3.2.1, Tabela 13.3): "
                        "aumentar h ou prever contraflecha")
    return r
