"""Q.2a: contrato de cálculo do bloco sobre estacas (proposta, seção 9). Sem Qt; kN, m, MPa, graus.

Sistema de coordenadas do bloco (local, direto): x e y em planta, z para cima; a origem é escolhida pelo usuário
(normalmente o eixo do pilar ou o centro do bloco). O plano z = 0 é o FUNDO do bloco e o topo fica em z = h.

Estacas: cabeça em (x, y, z_cabeca), com z_cabeca = embutimento (a cabeça entra no bloco). O eixo desce da cabeça
para o solo: d = (sen α·cos β, sen α·sen β, −cos α), α = inclinação em relação à vertical, β = azimute em planta a
partir de +x (anti-horário).

Esforços de um pilar (`Esforcos`): ações que o pilar aplica no bloco, no topo do bloco, no ponto de referência do
pilar (x, y do `PilarNoBloco`), nos eixos globais do bloco:
- N > 0 é compressão (força para baixo, −z); Vx e Vy são forças em +x e +y;
- Mx, My e T (= Mz) são as componentes do vetor momento pela regra da mão direita em torno de +x, +y e +z.
Com essa convenção, My > 0 comprime o lado +x do bloco e Mx > 0 comprime o lado −y. A tradução dos arquivos do TQS
fica no leitor (Q.4), como a `Convencao` do FundaCalc.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

GAMA_CONCRETO_ARMADO = 25.0   # kN/m³, NBR 6120:2019, tabela 1 (concreto armado)


@dataclass(frozen=True)
class Estaca:
    id: str
    x: float                                  # m, cabeça
    y: float
    diametro: float                           # m (seção circular; seção poligonal entra no Q.5d2)
    inclinacao: float = 0.0                   # graus em relação à vertical (α)
    azimute: float = 0.0                      # graus em planta a partir de +x (β), só com α ≠ 0
    comprimento: float | None = None          # m, para a rigidez axial (D-207)
    modulo: float | None = None               # kN/m² do fuste, para a rigidez axial (D-207)
    rigidez_axial: float | None = None        # kN/m, se informada vence EA/L
    rigidez_transversal: float = 0.0          # kN/m, mola horizontal na cabeça (0 = não resiste, Schiel clássico)
    # Q.3b2: cabeça engastada no bloco. Rigidez da cabeça em cada direção t normal ao eixo, com a rotação em torno de
    # s = t × d (giro que desloca para −t o eixo abaixo da cabeça):
    # [H; M] = [kt, k_acop; k_acop, k_rot]·[δt; φs]. Zero = cabeça rotulada.
    rigidez_rotacao: float = 0.0              # kN·m/rad
    rigidez_acoplada: float = 0.0             # kN/rad (= kN·m/m); estaca em meio elástico: negativa (`cabeca_winkler`)
    adm_compressao: float | None = None       # kN, carga admissível (NBR 6122)
    adm_tracao: float | None = None           # kN; None = a estaca não tem admissível à tração informada

    @property
    def area(self) -> float:
        return math.pi * self.diametro ** 2 / 4.0

    def eixo(self) -> tuple[float, float, float]:
        """Vetor unitário da cabeça para o solo (ver o cabeçalho)."""
        a, b = math.radians(self.inclinacao), math.radians(self.azimute)
        return (math.sin(a) * math.cos(b), math.sin(a) * math.sin(b), -math.cos(a))

    def k_axial(self) -> float | None:
        """Rigidez axial: a informada, ou E·A/L (D-207, hipótese: fuste com a ponta presa). None = não informada."""
        if self.rigidez_axial is not None:
            return self.rigidez_axial
        if self.modulo is not None and self.comprimento:
            return self.modulo * self.area / self.comprimento
        return None


def cabeca_winkler(EI: float, kh: float) -> tuple[float, float, float]:
    """Rigidez da cabeça (kt, k_acop, k_rot) de estaca longa em meio de Winkler (viga semi-infinita sobre base elástica;
    Hetényi, *Beams on Elastic Foundation*, 1946; Velloso & Lopes, v. 2). β = (kh/(4·EI))^¼, kh em kN/m² (módulo de
    reação × largura). Flexibilidade da extremidade na convenção do contrato (δt, φs):
    [[2β/kh, 2β²/kh], [2β²/kh, 4β³/kh]]; a inversa dá kt = kh/β, k_acop = −kh/(2β²), k_rot = kh/(2β³).
    Com a cabeça impedida de girar, δ = H/kt = β·H/kh (metade do deslocamento da cabeça livre, 2β·H/kh)."""
    if EI <= 0 or kh <= 0:
        raise ValueError("EI e kh devem ser positivos")
    b = (kh / (4.0 * EI)) ** 0.25
    return kh / b, -kh / (2.0 * b * b), kh / (2.0 * b ** 3)


@dataclass(frozen=True)
class PilarNoBloco:
    id: str
    x: float                                  # m, ponto de referência (onde os esforços chegam)
    y: float
    poligono: tuple[tuple[float, float], ...]  # m, contorno da seção em relação a (x, y), antes da rotação
    rotacao: float = 0.0                       # graus, anti-horário

    def contorno(self) -> list[tuple[float, float]]:
        """Contorno da seção em coordenadas do bloco."""
        c, s = math.cos(math.radians(self.rotacao)), math.sin(math.radians(self.rotacao))
        return [(self.x + c * u - s * v, self.y + s * u + c * v) for u, v in self.poligono]


def retangulo(bx: float, by: float) -> tuple[tuple[float, float], ...]:
    """Seção retangular bx × by centrada na origem."""
    return ((-bx / 2, -by / 2), (bx / 2, -by / 2), (bx / 2, by / 2), (-bx / 2, by / 2))


@dataclass(frozen=True)
class Esforcos:
    """Ações do pilar no topo do bloco (convenção no cabeçalho). kN e kN·m."""
    N: float = 0.0
    Vx: float = 0.0
    Vy: float = 0.0
    Mx: float = 0.0
    My: float = 0.0
    T: float = 0.0

    def __add__(self, o: "Esforcos") -> "Esforcos":
        return Esforcos(*(a + b for a, b in zip(self.valores(), o.valores())))

    def __mul__(self, f: float) -> "Esforcos":
        return Esforcos(*(f * a for a in self.valores()))

    __rmul__ = __mul__

    def valores(self) -> tuple[float, ...]:
        return (self.N, self.Vx, self.Vy, self.Mx, self.My, self.T)


@dataclass(frozen=True)
class Bloco:
    id: str
    contorno: tuple[tuple[float, float], ...]  # m, polígono em planta (anti-horário ou horário)
    altura: float                               # m
    estacas: tuple[Estaca, ...]
    pilares: tuple[PilarNoBloco, ...]
    embutimento: float = 0.0                    # m, cabeça das estacas acima do fundo do bloco
    fck: float = 25.0                           # MPa
    fyk: float = 500.0                          # MPa
    cobrimento: float = 0.05                    # m (NBR 6118, 7.4; o valor vem dos critérios do edifício)
    gama: float = GAMA_CONCRETO_ARMADO          # kN/m³

    def __post_init__(self):
        if self.altura <= 0:
            raise ValueError(f"{self.id}: altura do bloco deve ser positiva")
        if not self.estacas:
            raise ValueError(f"{self.id}: bloco sem estacas")
        ids = [e.id for e in self.estacas]
        if len(set(ids)) != len(ids):
            raise ValueError(f"{self.id}: estacas com o mesmo id")
        if not 0.0 <= self.embutimento < self.altura:
            raise ValueError(f"{self.id}: embutimento fora de [0, h)")

    @property
    def z_cabeca(self) -> float:
        return self.embutimento


def area_centroide(poligono) -> tuple[float, float, float]:
    """Área (positiva) e centroide de um polígono simples (fórmula do laçador, Gauss)."""
    a = cx = cy = 0.0
    n = len(poligono)
    for k in range(n):
        x0, y0 = poligono[k]
        x1, y1 = poligono[(k + 1) % n]
        cr = x0 * y1 - x1 * y0
        a += cr
        cx += (x0 + x1) * cr
        cy += (y0 + y1) * cr
    if abs(a) < 1e-15:
        raise ValueError("polígono degenerado (área nula)")
    a *= 0.5
    return abs(a), cx / (6 * a), cy / (6 * a)


def peso_proprio(bloco: Bloco) -> tuple[float, float, float]:
    """(W, x, y): peso do bloco prismático (γ·A·h) e o ponto em planta onde ele age (centroide do contorno)."""
    a, cx, cy = area_centroide(bloco.contorno)
    return bloco.gama * a * bloco.altura, cx, cy


@dataclass(frozen=True)
class Carregamento:
    """Um estado de carga do bloco: esforços por pilar e, opcionalmente, o peso próprio (D-206)."""
    nome: str
    esforcos: dict = field(default_factory=dict)   # id do pilar -> Esforcos
    com_peso_proprio: bool = True
    fator_peso_proprio: float = 1.0                 # γ do peso próprio nesta combinação
