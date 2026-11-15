"""U.13a: armação do pilar ao longo dos lances (longitudinais com traspasse, arranque e estribos), no modelo das pranchas
de pilares do escritório (enviada pelo Eng. Rodrigo em 15/11/2026; guardada só na pasta privada do projeto). Sem Qt.

Regras (cada uma com a origem):
- longitudinais de um lance que tem lance em cima: C = altura do lance (piso a piso) + traspasse no lance de cima,
  com a bitola da barra que sobe. Traspasse de barra comprimida (9.5.2.3): ℓ0c = ℓb,nec (9.4.2.5, As,calc/As,ef = 1 e
  α = 1: CONSERVADOR, sem a redução pela armadura de sobra) ≥ ℓ0c,mín = máx(0,6·ℓb; 15φ; 200 mm). O comprimento
  adotado é o maior entre esse e n·φ do critério do escritório (padrão n = 40, o da prancha-modelo: barras φ10 com
  40 cm de traspasse), arredondado para cima de 5 em 5 cm (D-309);
- longitudinais do último lance: C = altura do lance + prolongamento acima do último nível (dado; a prancha-modelo
  mostra o último lance com a armadura passando do nível do topo) (D-309);
- arranque (quando a fundação informa o embutimento): C = embutimento na fundação + traspasse no primeiro lance, com a
  bitola do primeiro lance (a ancoragem dentro da fundação é verificada pela frente de blocos e sapatas, D-204);
- estribos de cada lance: n = ⌈(altura + prolongamento, no último)/s⌉ (a prancha-modelo: 315/12 → 27); medidas
  externas b − 2c e h − 2c; comprimento pelo ferro inteligente da Fase P (`tipos_ferro.estribo_retangular`, ganchos de
  135° da 9.4.6.1, D-145).
- numeração: N1 o arranque, depois os estribos (um N por medida e bitola), depois as longitudinais de baixo para cima;
  posições iguais (mesmo tipo, bitola, comprimento e medidas) ficam com o mesmo N e somam as quantidades.

Por enquanto só a seção retangular com a mesma seção em todos os lances; mudança de seção (engarrafamento ou
ancoragem de cima para baixo), L, U, circular, grampos e estribos suplementares são os próximos sub-itens do U.13.
Unidades: m nas cotas e medidas de entrada, cm inteiros nos comprimentos de corte, mm nas bitolas.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from itertools import pairwise

from estructo.concreto import ancoragem as anc

TRASPASSE_N_PHI = 40          # critério do escritório (prancha-modelo de 15/11/2026; D-309)
ARREDONDAMENTO_CM = 5


class ArmacaoNaoCoberta(ValueError):
    """Caso de armação que o U.13a ainda não cobre (mudança de seção, outras formas)."""


@dataclass(frozen=True)
class LanceArmacao:
    """Um lance do pilar, de baixo para cima: nível do topo, cotas (m), seção b × h (m), barras e estribo."""
    nivel: str
    cota_base: float
    cota_topo: float
    b: float
    h: float
    n_barras: int
    bitola_mm: float
    estribo_mm: float
    s_estribo: float          # m

    @property
    def altura(self) -> float:
        return self.cota_topo - self.cota_base


@dataclass
class PosicaoPilar:
    numero: int
    tipo: str                 # "arranque", "longitudinal" ou "estribo"
    bitola_mm: float
    comprimento_cm: int
    quantidade: int
    lances: list = field(default_factory=list)   # níveis do topo dos lances em que aparece
    medidas_cm: tuple = ()    # estribo: (largura, altura) externas
    espacamento_cm: float | None = None


@dataclass(frozen=True)
class ArmacaoPilar:
    posicoes: tuple
    traspasses_cm: dict       # bitola (mm) → traspasse adotado (cm)

    def da_posicao(self, numero: int) -> PosicaoPilar:
        return next(p for p in self.posicoes if p.numero == numero)


def _para_cima(v_cm: float, passo: int = ARREDONDAMENTO_CM) -> int:
    return int(math.ceil(v_cm / passo - 1e-9) * passo)


def traspasse_compressao_cm(fck: float, bitola_mm: float, aco: str = "CA-50", *, n_phi: int = TRASPASSE_N_PHI,
                            gama_c: float = anc.GAMA_C, gama_s: float = anc.GAMA_S) -> int:
    """cm: máx(ℓ0c da 9.5.2.3 com ℓb,nec da 9.4.2.5 (As,calc/As,ef = 1, α = 1); n·φ), de 5 em 5 cm para cima. Boa
    aderência: barra vertical (9.3.1, a)."""
    lb = anc.lb(fck, bitola_mm, aco, True, gama_c, gama_s)
    lb_nec = anc.lb_nec(fck, bitola_mm, 1.0, 1.0, aco, True, gama_c, gama_s)
    l0c = max(lb_nec, 0.6 * lb, 15.0 * bitola_mm, 200.0)
    return _para_cima(max(l0c, n_phi * bitola_mm) / 10.0)


def _comprimento_estribo_cm(largura: float, altura: float, bitola_mm: float, aco_ferro: str) -> int:
    from estructo.desenho import barra as br
    from estructo.desenho import tipos_ferro as tf
    return math.ceil(br.comprimento(tf.estribo_retangular(largura, altura, bitola_mm, aco_ferro)) * 100.0 - 1e-6)


def armar_pilar(lances, *, fck: float, cobrimento: float, aco: str = "CA-50", aco_estribo: str = "CA-60",
                prolongamento_topo: float = 0.0, embutimento_arranque: float | None = None,
                n_phi: int = TRASPASSE_N_PHI) -> ArmacaoPilar:
    """Posições do pilar a partir dos `lances` (de baixo para cima, `LanceArmacao`), com o traspasse de cada bitola
    (`traspasse_compressao_cm`). `prolongamento_topo` (m): armadura e estribos passam do nível do último lance.
    `embutimento_arranque` (m): o arranque entra na fundação; None = sem arranque."""
    lances = list(lances)
    if not lances:
        raise ValueError("pilar sem lances")
    for a, b in pairwise(lances):
        if abs(a.cota_topo - b.cota_base) > 1e-6:
            raise ValueError(f"lances {a.nivel} e {b.nivel} não se encontram")
        if abs(a.b - b.b) > 1e-6 or abs(a.h - b.h) > 1e-6:
            raise ArmacaoNaoCoberta(f"mudança de seção entre {a.nivel} e {b.nivel} (próximo sub-item do U.13)")
    aco_ferro = {"CA-50": "50A", "CA-60": "60A"}
    trasp = {}

    def t(phi):
        if phi not in trasp:
            trasp[phi] = traspasse_compressao_cm(fck, phi, aco, n_phi=n_phi)
        return trasp[phi]

    brutas = []               # (tipo, bitola, C, quantidade, nível, medidas, espaçamento)
    if embutimento_arranque is not None:
        p0 = lances[0]
        c = _para_cima(embutimento_arranque * 100.0, 1) + t(p0.bitola_mm)
        brutas.append(("arranque", p0.bitola_mm, c, p0.n_barras, p0.nivel, (), None))
    for i, la in enumerate(lances):
        ultimo = i == len(lances) - 1
        altura_cm = la.altura * 100.0 + (prolongamento_topo * 100.0 if ultimo else 0.0)
        larg, alt = la.b - 2.0 * cobrimento, la.h - 2.0 * cobrimento
        ce = _comprimento_estribo_cm(larg, alt, la.estribo_mm, aco_ferro[aco_estribo])
        n_est = math.ceil(altura_cm / (la.s_estribo * 100.0) - 1e-9)
        brutas.append(("estribo", la.estribo_mm, ce, n_est, la.nivel, (round(larg * 100.0, 1), round(alt * 100.0, 1)),
                       round(la.s_estribo * 100.0, 1)))
    for i, la in enumerate(lances):
        ultimo = i == len(lances) - 1
        altura_cm = la.altura * 100.0 + (prolongamento_topo * 100.0 if ultimo else 0.0)
        c = round(altura_cm) if ultimo else round(altura_cm) + t(la.bitola_mm)
        brutas.append(("longitudinal", la.bitola_mm, c, la.n_barras, la.nivel, (), None))
    posicoes: list[PosicaoPilar] = []
    for tipo, phi, c, q, nivel, med, s in brutas:
        igual = next((p for p in posicoes if (p.tipo, p.bitola_mm, p.comprimento_cm, p.medidas_cm, p.espacamento_cm)
                      == (tipo, phi, c, med, s)), None)
        if igual is not None:
            igual.quantidade += q
            igual.lances.append(nivel)
            continue
        posicoes.append(PosicaoPilar(len(posicoes) + 1, tipo, phi, c, q, [nivel], med, s))
    return ArmacaoPilar(tuple(posicoes), dict(trasp))
