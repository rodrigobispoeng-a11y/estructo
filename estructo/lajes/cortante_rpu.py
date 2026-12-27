"""LP.7b: força cortante ao longo da RPU da laje protendida (NBR 6118:2023, 19.4.1 e 11.7.1). Sem Qt.

A laje protendida sem armadura transversal atende à cortante quando VSd ≤ VRd1 (19.4.1), com
VRd1 = [τRd·k·(1,2 + 40ρ1) + 0,15·σcp]·bw·d, τRd = 0,25·fctd, fctd = fctk,inf/γc. Aqui por metro de largura da RPU
(bw = 1 m), estação a estação da elevação (`lajes.elevacao_rpu.ElevacaoRpu`). Hipóteses na D-1237 (conservadoras):

1. Cortante externa da faixa: a derivada do momento total da RPU ao longo do eixo, V = dM/ds (equilíbrio da faixa,
   Timoshenko; a grelha não tem volvente, D-1152), por combinação de ELU, dividida pela largura (a média, como o
   momento negativo médio). Diferença central entre as estações vizinhas; na ponta da RPU, a da estação vizinha (o
   corte na ponta da faixa pega só parte da região, efeito da extração).
2. Componente vertical da protensão: o momento da protensão na seção é Mp = P·e (e acima do CG positivo), então
   Vp = dMp/ds = P·sen θ (θ = inclinação do cabo, z para cima; CG constante no trecho). VSd = |Vd + γp·Vp|, com
   γp = 0,9 quando a protensão alivia e 1,2 quando agrava (11.7.1).
3. σcp = 0,9·P∞/A (γp favorável) da seção da estação; k = 1 e ρ1 = 0 (não se conta a passiva nem a ativa não aderente
   chegando ao apoio, como a calculadora W.10, D-895); d = h − a maior distância da face ao centro da passiva
   (critérios lajes_prot_c_passiva_sup/_inf); τRd com fck ≤ 60 MPa.
4. Não se verifica sobre os apoios nem perto deles: sobre o pilar e até 2d da face vale a punção (19.5, LP.7a); na
   viga, até d da face (a cortante perto do apoio fica para a viga).
5. Sobre a laje em balanço com menos de 19 cm, VSd leva o γn da estação (`ev.gama_n`, 13.2.4.1, D-4173): em Vd sempre e em Vp só quando o
   cabo agrava; o alívio não cresce com ele.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.normas import materiais_6118 as mt

GAMA_C = 1.4
GAMA_P_FAVORAVEL = 0.9
GAMA_P_DESFAVORAVEL = 1.2


@dataclass
class EstacaoCortante:
    s: float                # m
    vd: float               # kN/m, cortante externa de cálculo (com sinal, a da combinação que governa)
    vp: float               # kN/m, P∞·sen θ por metro (com sinal)
    vsd: float              # kN/m, |vd + γp·vp|
    vrd1: float             # kN/m
    sigma_cp: float         # MPa
    d: float                # m
    combinacao: str
    gama_n: float = 1.0     # D-4173: já em vd (e em vp·γp quando o cabo agrava)

    @property
    def ok(self) -> bool:
        return self.vsd <= self.vrd1 + 1e-9


@dataclass
class CortanteRpu:
    estacoes: list[EstacaoCortante] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return all(e.ok for e in self.estacoes)

    def governante(self) -> EstacaoCortante | None:
        return max(self.estacoes, key=lambda e: e.vsd / e.vrd1 if e.vrd1 > 0 else math.inf, default=None)


def fctd(fck: float) -> float:
    """MPa: fctk,inf/γc = 0,7·fct,m/1,4 (8.2.5 e 12.3.3), com fck limitado a 60 MPa no τRd (19.4.1)."""
    return 0.7 * mt.resistencia_tracao_media(min(fck, 60.0), mt.NORMA_PADRAO) / GAMA_C


def vrd1(d: float, fck: float, sigma_cp: float, rho1: float = 0.0, k: float = 1.0) -> float:
    """kN/m (bw = 1 m, d em m, σcp em MPa): [τRd·k·(1,2 + 40ρ1) + 0,15σcp]·bw·d (19.4.1)."""
    trd = 0.25 * fctd(fck)
    return (trd * k * (1.2 + 40.0 * min(rho1, 0.02)) + 0.15 * sigma_cp) * 1000.0 * d


def derivada(s: list[float], v: list[float]) -> list[float]:
    """dv/ds por diferença central. Nas pontas, a da estação vizinha: o corte na ponta da faixa pega só parte da
    região e o momento ali cai (efeito da extração, não da laje)."""
    n = len(s)
    if n < 3:
        return [(v[-1] - v[0]) / (s[-1] - s[0]) if n == 2 and s[-1] - s[0] > 1e-12 else 0.0] * n
    saida = []
    for i in range(1, n - 1):
        ds = s[i + 1] - s[i - 1]
        saida.append((v[i + 1] - v[i - 1]) / ds if ds > 1e-12 else 0.0)
    return [saida[0]] + saida + [saida[-1]]


def inclinacao_do_cabo(ev, s: float, delta: float = 0.05) -> float:
    """sen θ do cabo (z para cima ao longo de s) na abscissa s (m), diferença central em ±delta."""
    a, b = max(s - delta, 0.0), min(s + delta, ev.comprimento)
    if b - a <= 1e-9:
        return 0.0
    dz = (ev.cabo.z(b * 100.0) - ev.cabo.z(a * 100.0)) / 100.0
    return dz / math.hypot(b - a, dz)


def _fora_dos_apoios(ev, s: float, d: float) -> bool:
    for s0, s1, _nome, tipo in getattr(ev, "apoios", []) or []:
        folga = 2.0 * d if tipo == "Pilar" else d
        if s0 - folga - 1e-9 <= s <= s1 + folga + 1e-9:
            return False
    return True


def verificar(ev, env, combinacoes_elu, fck: float, c_sup_cm: float = 3.5, c_inf_cm: float = 3.5,
              com_protensao: bool = True) -> CortanteRpu:
    """A cortante da RPU nas estações fora dos apoios (hipóteses no cabeçalho). `env` = a envoltória da elevação
    (`esforcos_rpu.EnvoltoriaRpu`, momentos totais por combinação, as mesmas estações de `ev`); `combinacoes_elu` =
    os nomes das combinações de ELU.

    `com_protensao` = False (padrão do edifício desde a D-2240, como o TQS, cuja verificação de VRd1 das lajes não tem
    o 0,15·σcp, D-1237): σcp = 0 e a componente do cabo só entra quando agrava a cortante (γp = 1,2), nunca como
    alívio. HIPÓTESE CONSERVADORA: o TQS não verifica a cortante da faixa da RPU; desprezar só o alívio fica do lado
    da segurança."""
    res = CortanteRpu()
    idx = [k for k, c in enumerate(env.combinacoes) if c in set(combinacoes_elu)]
    if not idx:
        res.avisos.append("cortante (19.4.1): sem combinação de ELU na envoltória da RPU")
        return res
    s = list(env.s)
    largura = float(env.largura)
    vs = {k: [v / largura for v in derivada(s, [t[k] for t in env.total])] for k in idx}
    p = ev.p_por_metro
    for i, si in enumerate(s):
        sc = ev.secao_em(si)
        d = sc.altura - max(c_sup_cm, c_inf_cm) / 100.0
        if d <= 0 or not _fora_dos_apoios(ev, si, d):
            continue
        vp = p * inclinacao_do_cabo(ev, si)
        melhor = None
        gn = ev.gama_n[i] if getattr(ev, "gama_n", None) else 1.0
        for k in idx:
            vd = gn * vs[k][i]
            gama = GAMA_P_FAVORAVEL if vd * vp < 0 else gn * GAMA_P_DESFAVORAVEL
            if not com_protensao and vd * vp < 0:
                gama = 0.0                                   # D-2240: o alívio do cabo não entra
            vsd = abs(vd + gama * vp)
            if melhor is None or vsd > melhor[0]:
                melhor = (vsd, vd, env.combinacoes[k])
        sigma = GAMA_P_FAVORAVEL * ev.tensao_media(si) if com_protensao else 0.0
        res.estacoes.append(EstacaoCortante(si, melhor[1], vp, melhor[0], vrd1(d, fck, sigma), sigma, d, melhor[2], gn))
    falhas = [e for e in res.estacoes if not e.ok]
    if falhas:
        g = max(falhas, key=lambda e: e.vsd / e.vrd1)
        def br(v: float) -> str:
            return f"{v:.2f}".replace(".", ",")
        res.avisos.append(f"cortante (19.4.1): VSd = {br(g.vsd)} kN/m > VRd1 = {br(g.vrd1)} kN/m em s = {br(g.s)} m "
                          f"({g.combinacao}); a laje precisa de armadura transversal ou de mais altura")
    return res
