"""FR.7b (06/12/2026, procedimento França 9552, D-1066, D-1242): conferência da punção pelo ACI 318-19, paralela à NBR.

Só confere: a NBR 6118 continua governando o cálculo, a armadura e o detalhe. A conferência é opcional (critério
`puncao_conferencia_aci`, desligado por padrão, D-1066) e vira aviso quando o ACI pede mais que a NBR. Sem Qt.

Fórmulas (ACI 318-19, unidades SI: MPa e mm):
- perímetro crítico b0 a d/2 das faces do pilar (22.6.4.1); na borda e no canto só os lados com laje;
- vu = Vu/(b0·d), só com a força (sem a parcela γv·Mu da transferência de momento, 8.4.4.2), como a planilha 9552;
- vc = λs·λ·√f′c·mín(0,33; 0,17·(1 + 2/β); 0,083·(2 + αs·d/b0)) (Tabela 22.6.5.2), λ = 1 (concreto normal),
  β = lado maior/lado menor do pilar, αs = 40/30/20 para pilar interno/de borda/de canto (22.6.5.3);
- λs = √(2/(1 + 0,004·d)) ≤ 1 (22.5.5.1.3), d em mm;
- √f′c ≤ 8,3 MPa (22.5.3.1);
- φ = 0,75 (21.2.1); verificação φ·vc ≥ vu;
- com armadura de punção, limite superior vu ≤ φ·0,50·√f′c para estribos e φ·0,66·√f′c para studs (22.6.6.3).

Hipóteses (D-1242, a favor da segurança onde há escolha): Vu = maior FSd das combinações de ELU da NBR (γf da NBR
8681 no lugar das combinações do ACI); f′c = fck; d = média das alturas úteis da NBR. Pilar em L, U, T e pilar com
abertura junto dele ficam «não verificável» (o b0 do ACI com furo, 22.6.4.3, não está implementado).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.puncao.calcpunc import parametros as pm

ALFA_S = {pm.INTERNO: 40.0, pm.BORDA: 30.0, pm.CANTO: 20.0}      # 22.6.5.3
RAIZ_FC_MAX = 8.3                                                # MPa, 22.5.3.1
FATOR_MAX = {pm.ESTRIBO: 0.50, pm.STUD: 0.66}                    # 22.6.6.3

OK, PEDE_ARMADURA, EXCEDE, NAO_VERIFICAVEL = "ok", "pede armadura", "excede", "não verificável"


@dataclass
class ConferenciaACI:
    situacao: str
    motivo: str = ""
    b0: float = 0.0                       # mm
    d: float = 0.0                        # mm
    vu: float = 0.0                       # MPa
    beta: float = 1.0
    alfa_s: float = 0.0
    lambda_s: float = 1.0
    raiz_fc: float = 0.0                  # MPa
    vc_parcelas: tuple[float, float, float] = (0.0, 0.0, 0.0)    # MPa, as três expressões da Tabela 22.6.5.2
    vc: float = 0.0                       # MPa
    phi: float = 0.75
    v_max: float = 0.0                    # MPa, φ·k·√f′c, limite da seção com armadura de punção
    notas: list[str] = field(default_factory=list)

    @property
    def phi_vc(self) -> float:
        return self.phi * self.vc


def b0_retangular(cx: float, cy: float, d: float, livres: frozenset[str]) -> float:
    """b0 (mm) a d/2 das faces do pilar retangular cx × cy (mm), só nos lados com laje (22.6.4.1). Face com borda livre:
    o pilar é faceado com a borda, o perímetro vai até ela (sem o lado paralelo a ela)."""
    meio = d / 2.0
    lados = 0.0
    # cada lado do perímetro crítico: paralelo à face, comprimento da face + d/2 em cada ponta que não toca a borda
    for face, comp, pontas in ((pm.ESQUERDA, cy, (pm.INFERIOR, pm.SUPERIOR)),
                               (pm.DIREITA, cy, (pm.INFERIOR, pm.SUPERIOR)),
                               (pm.INFERIOR, cx, (pm.ESQUERDA, pm.DIREITA)),
                               (pm.SUPERIOR, cx, (pm.ESQUERDA, pm.DIREITA))):
        if face in livres:
            continue
        lados += comp + sum(meio for p in pontas if p not in livres)
    return lados


def conferir(resultado, phi: float = 0.75) -> ConferenciaACI:
    """Conferência ACI 318-19 do pilar calculado pelo motor do CalcPunc (`calcpunc.calculo.Resultado`)."""
    e = resultado.entrada
    p, laje = e.pilar, e.laje
    if p.com_reentrancia:
        return ConferenciaACI(NAO_VERIFICAVEL, f"pilar {p.secao_l.rotulo if p.em_poligono else 'em L'}: b0 do ACI "
                                               "não implementado (D-1242)", phi=phi)
    if e.furos:
        return ConferenciaACI(NAO_VERIFICAVEL, "abertura junto do pilar: b0 do ACI com furo (22.6.4.3) não "
                                               "implementado (D-1242)", phi=phi)
    d = resultado.d * 10.0                                   # mm
    tipo = p.tipo
    if p.circular and p.livres:
        return ConferenciaACI(NAO_VERIFICAVEL, "pilar circular perto do bordo: b0 do ACI não implementado (D-2738)", phi=phi)
    if p.circular:
        b0 = math.pi * (p.diametro * 10.0 + d)               # 22.6.4.1, interno (o motor só aceita circular interno)
        beta = 1.0
    else:
        cx, cy = p.b * 10.0, p.h * 10.0
        b0 = b0_retangular(cx, cy, d, p.livres)
        beta = max(cx, cy) / min(cx, cy)
    vu_kn = max((x.f for x in resultado.esforcos), default=0.0)
    vu = vu_kn * 1000.0 / (b0 * d)                           # MPa
    raiz = min(math.sqrt(laje.fck), RAIZ_FC_MAX)
    lam_s = min(1.0, math.sqrt(2.0 / (1.0 + 0.004 * d)))
    alfa_s = ALFA_S[tipo]
    parc = (0.33 * lam_s * raiz, 0.17 * (1.0 + 2.0 / beta) * lam_s * raiz,
            0.083 * (2.0 + alfa_s * d / b0) * lam_s * raiz)
    vc = min(parc)
    notas = [("só a força, sem a parcela γv·Mu do momento (como a planilha 9552); Vu = maior FSd da NBR; "
              "f′c = fck (D-1242)")]
    if math.sqrt(laje.fck) > RAIZ_FC_MAX:
        notas.append("√f′c limitado a 8,3 MPa (ACI 318-19, 22.5.3.1)")
    armado = resultado.precisa_armadura and not resultado.nao_armado
    v_max = phi * FATOR_MAX.get(e.armadura.tipo, 0.50) * raiz       # 22.6.6.3, a seção com armadura de punção
    if vu <= phi * vc + 1e-9:
        sit = OK
    elif vu > v_max + 1e-9:
        sit = EXCEDE
    else:
        sit = OK if armado else PEDE_ARMADURA                # armado: a NBR já arma e o ACI aceita a seção
    return ConferenciaACI(sit, "", b0, d, vu, beta, alfa_s, lam_s, raiz, parc, vc, phi, v_max, notas)


def aviso(conf: ConferenciaACI, nome: str = "") -> str | None:
    """Texto do aviso quando o ACI pede mais que a NBR (None quando confere)."""
    pre = f"{nome}: " if nome else ""
    if conf.situacao == PEDE_ARMADURA:
        return (f"{pre}conferência ACI 318-19 (França 9552, D-1242): vu = {_br(conf.vu)} MPa > φ·vc = "
                f"{_br(conf.phi_vc)} MPa, o ACI pediria armadura de punção que a NBR dispensa; confira")
    if conf.situacao == EXCEDE:
        lim = conf.v_max
        return (f"{pre}conferência ACI 318-19 (França 9552, D-1242): vu = {_br(conf.vu)} MPa acima do limite "
                f"{_br(lim)} MPa (22.6.6.3); reveja espessura, pilar ou capitel")
    return None


def _br(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")
