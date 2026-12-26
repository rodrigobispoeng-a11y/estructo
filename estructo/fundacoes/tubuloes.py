"""SE.6a: tubulão de fuste e base circulares: geometria, contato da base com o solo e armadura do fuste. Sem Qt; m, kN, kPa.

- Base (NBR 6122:2022, 8.2.3.6.1): tronco de cone sobre um rodapé de pelo menos 0,20 m, com β ≥ 60° e altura até 1,80 m. O fuste não ajuda:
  sem atrito lateral, toda a carga vai à base.
- Contato: base rígida sobre o solo que só comprime. Com e ≤ D/8 a base fica toda comprimida e q = N/A ± M/W; acima disso a pressão é
  linear no segmento comprimido, e a linha neutra sai do equilíbrio. Área comprimida mínima e pressão de borda como nas sapatas (7.6.2 e 6.3.2).
- Fuste (8.6.3 e Tabela 4, tubulão não encamisado): C25 com γc = 2,2, ou C40 com γc = 3,6; armadura mínima de 0,4 % da seção em pelo menos
  3,0 m; sem armadura no resto enquanto a tensão não passa de 5,0 MPa. O dimensionamento é o do motor das estacas (`fundacalc.armadura`).
- Escavação manual (NR-18, 18.7.2.16 e 18.7.2.17): diâmetro mínimo de 0,90 m e profundidade até 15 m. Ela pede também o
  encamisamento; a linha usada da Tabela 4 é a do não encamisado (D-2840).

Os itens da NBR 6122 foram lidos no texto da consulta nacional da revisão: conferir na edição de 2022 (D-2840).
"""
from __future__ import annotations

import math
from copy import deepcopy
from dataclasses import dataclass

from estructo.fundacoes.estacas.fundacalc import calculo as calc
from estructo.fundacoes.estacas.fundacalc import parametros as pm
from estructo.fundacoes.sapatas.contato import AREA_MINIMA, FATOR_VENTO

TIPO = "tubulao"                         # em `Parametros.tipos`, só no conjunto de `parametros_do_fuste`
RODAPE_MIN = 0.20                        # m
BETA_MIN = 60.0                          # graus
ALTURA_BASE_MAX = 1.80                   # m, a céu aberto
FUSTE_MIN_MANUAL = 0.90                  # m
PROFUNDIDADE_MAX_MANUAL = 15.0           # m
RECALQUE_LIMITE = 0.025                  # m, o do programa de referência para tubulões
GAMA_CONCRETO = 25.0                     # kN/m³
TOL = 1e-9


@dataclass(frozen=True)
class Tubulao:
    fuste: float                         # m, diâmetro
    base: float                          # m, diâmetro
    comprimento: float                   # m, da cabeça ao fundo da base
    altura_base: float                   # m, do início do alargamento ao fundo, com o rodapé
    rodape: float = RODAPE_MIN           # m

    def __post_init__(self):
        if not all(math.isfinite(v) for v in (self.fuste, self.base, self.comprimento, self.altura_base, self.rodape)):
            raise ValueError("As medidas do tubulão devem ser números.")
        if not 0.0 < self.fuste <= self.base + TOL:
            raise ValueError("A base do tubulão não pode ser menor que o fuste.")
        if not 0.0 <= self.rodape <= self.altura_base + TOL:
            raise ValueError("O rodapé não cabe na altura da base.")
        if self.alargado and self.altura_base <= 0.0:
            raise ValueError("Informe a altura da base alargada.")
        if self.comprimento <= self.altura_base:
            raise ValueError("O comprimento do tubulão deve passar da altura da base.")

    @property
    def alargado(self) -> bool:
        return self.base > self.fuste + TOL

    @property
    def beta(self) -> float:
        """Graus, da geratriz do tronco de cone com a horizontal; 90 sem alargamento."""
        return math.degrees(math.atan2(self.altura_base - self.rodape, (self.base - self.fuste) / 2.0)) if self.alargado else 90.0

    @property
    def area(self) -> float:
        return math.pi * self.base ** 2 / 4.0

    @property
    def modulo(self) -> float:
        """m³, W da base."""
        return math.pi * self.base ** 3 / 32.0

    @property
    def volume_base(self) -> float:
        tronco = math.pi / 12.0 * (self.altura_base - self.rodape) * (self.base ** 2 + self.base * self.fuste + self.fuste ** 2)
        return self.area * self.rodape + tronco

    @property
    def volume(self) -> float:
        return math.pi * self.fuste ** 2 / 4.0 * (self.comprimento - self.altura_base) + self.volume_base

    @property
    def peso(self) -> float:
        return GAMA_CONCRETO * self.volume


@dataclass(frozen=True)
class Falta:
    texto: str
    referencia: str


def altura_da_base(fuste: float, base: float, rodape: float = RODAPE_MIN, passo: float = 0.05) -> float:
    """A menor altura (m), múltipla de `passo`, com β ≥ 60°."""
    if base <= fuste + TOL:
        return rodape
    return math.ceil((rodape + math.tan(math.radians(BETA_MIN)) * (base - fuste) / 2.0) / passo - 1e-6) * passo


def conferir(t: Tubulao, manual: bool = True, cabeca: float = 0.0) -> list[Falta]:
    """O que a geometria não atende. `manual`: escavação com pessoas dentro; `cabeca` (m): profundidade da cabeça abaixo do terreno."""
    from estructo.unidades import formatar_numero as n
    faltas, norma = [], "NBR 6122:2022, 8.2.3.6.1"
    if t.alargado:
        if t.rodape < RODAPE_MIN - TOL:
            faltas.append(Falta(f"rodapé de {n(t.rodape, 2)} m, menor que {n(RODAPE_MIN, 2)} m", norma))
        if t.beta < BETA_MIN - 1e-6:
            faltas.append(Falta(f"base com β = {n(t.beta, 1)}°, menor que 60°", norma))
        if t.altura_base > ALTURA_BASE_MAX + TOL:
            faltas.append(Falta(f"base com {n(t.altura_base, 2)} m de altura, mais que {n(ALTURA_BASE_MAX, 2)} m", norma))
    if manual and t.fuste < FUSTE_MIN_MANUAL - TOL:
        faltas.append(Falta(f"fuste de {n(t.fuste, 2)} m, menor que {n(FUSTE_MIN_MANUAL, 2)} m na escavação manual", "NR-18, 18.7.2.17"))
    if manual and cabeca + t.comprimento > PROFUNDIDADE_MAX_MANUAL + TOL:
        faltas.append(Falta(f"{n(cabeca + t.comprimento, 2)} m de profundidade, mais que {n(PROFUNDIDADE_MAX_MANUAL, 0)} m na escavação manual",
                            "NR-18, 18.7.2.16"))
    return faltas


# ------------------------------------------------------------------------------------------------ base no solo
@dataclass(frozen=True)
class Contato:
    qmax: float                          # kPa, na borda mais comprimida
    qmin: float                          # kPa, na oposta; zero quando a base levanta
    fracao: float                        # área comprimida ÷ área da base
    neutra: float                        # m, do centro à linha neutra, no sentido oposto ao da excentricidade; ≥ D/2: toda comprimida
    e: float                             # m, excentricidade

    def pressao(self, s: float, base: float) -> float:
        """kPa à distância `s` (m) do centro, medida no sentido da excentricidade."""
        if self.neutra >= base / 2.0:
            return (self.qmax + self.qmin) / 2.0 + (self.qmax - self.qmin) * s / base
        return max(0.0, self.qmax * (s + self.neutra) / (base / 2.0 + self.neutra))


def contato(base: float, n: float, m: float) -> Contato:
    """A base circular de diâmetro `base` (m) com N (kN, compressão positiva, com o peso) e M (kN·m, a resultante). ValueError com tração ou com
    a resultante fora da base."""
    if n <= 0.0:
        raise ValueError("A base do tubulão não resiste a tração.")
    r, e, area = base / 2.0, abs(m) / n, math.pi * base ** 2 / 4.0
    if e >= r - 1e-9:
        raise ValueError("A resultante cai fora da base do tubulão.")
    if e <= base / 8.0:
        media, var = n / area, abs(m) / (math.pi * base ** 3 / 32.0)
        return Contato(media + var, media - var, 1.0, math.inf, e)

    def integrais(a: float) -> tuple[float, float, float]:
        """(área, ∫x, ∫x²) do segmento x ≥ r·cos(a)."""
        return (r ** 2 * (a - math.sin(a) * math.cos(a)), 2.0 / 3.0 * r ** 3 * math.sin(a) ** 3,
                r ** 4 * (a / 4.0 - math.sin(4.0 * a) / 16.0))
    lo, hi = 1e-3, math.pi               # com o segmento inteiro e = D/8; quanto menor, maior a excentricidade
    for _ in range(80):
        a = (lo + hi) / 2.0
        c, (s0, s1, s2) = r * math.cos(a), integrais(a)
        if (s2 - c * s1) / (s1 - c * s0) > e:
            lo = a
        else:
            hi = a
    c, (s0, s1, _s2) = r * math.cos(a), integrais(a)
    return Contato(n / (s1 - c * s0) * (r - c), 0.0, s0 / area, -c, e)


@dataclass(frozen=True)
class VerificacaoBase:
    contato: Contato | None              # None: tração ou resultante fora da base
    tensao: float                        # kPa, admissível com o fator do vento
    area_minima: float                   # fração

    @property
    def aproveitamento(self) -> float:
        return self.contato.qmax / self.tensao if self.contato else math.inf

    @property
    def atende(self) -> bool:
        return self.aproveitamento <= 1.0 + 1e-9 and self.contato.fracao >= self.area_minima - 1e-9


def verificar_base(t: Tubulao, n: float, m: float, tensao: float, *, vento: bool = False) -> VerificacaoBase:
    """N e M característicos no fundo, N já com o peso do tubulão; `tensao` (kPa): a admissível. `vento`: ação variável principal."""
    if tensao <= 0.0:
        raise ValueError("A tensão admissível deve ser maior que zero.")
    try:
        c = contato(t.base, n, m)
    except ValueError:
        c = None
    return VerificacaoBase(c, tensao * (FATOR_VENTO if vento else 1.0), AREA_MINIMA["característica"])


def base_necessaria(fuste: float, comprimento: float, n: float, m: float, tensao: float, *, rodape: float = RODAPE_MIN, passo: float = 0.05,
                    vento: bool = False) -> Tubulao | None:
    """O tubulão com a menor base, de `passo` em `passo` (m) a partir do fuste, que atende com o próprio peso. `n` na cabeça, sem o peso. None: nem
    com a maior altura de base permitida."""
    base, k = fuste, math.floor(fuste / passo + 1e-6)
    while True:
        altura = altura_da_base(fuste, base, rodape)
        if altura > ALTURA_BASE_MAX + TOL or altura >= comprimento:
            return None
        t = Tubulao(fuste, base, comprimento, altura, rodape)
        if verificar_base(t, n + t.peso, m, tensao, vento=vento).atende:
            return t
        k += 1
        base = k * passo


# ------------------------------------------------------------------------------------------------ fuste
@dataclass(frozen=True)
class FusteParaArmar:
    """O que o motor da armadura (`fundacalc.armadura`) lê de uma estaca calculada."""
    estaca: calc.Estaca
    geometria: calc.Geometria
    estrutural: calc.ResultadoEstrutural
    tracao: calc.ResultadoTracao
    padm_final: float                    # kN
    tubulao: Tubulao | None = None       # o detalhe da armadura desenha a base e tira o arranque


def parametros_do_fuste() -> pm.Parametros:
    """Os critérios do escritório com a linha do tubulão não encamisado da Tabela 4 da NBR 6122."""
    par = pm.Parametros()
    par.tipos[TIPO] = {**deepcopy(par.tipos[pm.ESC_SECO]), "fck": 25.0, "fck_min": 25.0, "gama_c": 2.2, "fck_caa34": 40.0, "gama_c_caa34": 3.6,
                       "sigma_lim": 5.0, "taxa_arm_min": 0.4, "comp_arm_min": 3.0, "arm_integral": False}
    return par


def fuste_para_armar(t: Tubulao, par: pm.Parametros, n_max: float, *, cabeca: float = 0.0, fck: float | None = None) -> FusteParaArmar:
    """`n_max` (kN): a maior compressão característica do fuste, com o peso dele; acima de 5,0 MPa a armadura vai até o fundo."""
    if fck is not None and fck < par.tipos[TIPO]["fck_min"] - TOL:
        raise ValueError("O concreto do tubulão deve ser pelo menos C25 (NBR 6122:2022, Tabela 4).")
    estaca = calc.Estaca(TIPO, 100.0 * t.fuste, cabeca + t.comprimento, cabeca, fck=fck)
    geo = calc.geometria(estaca)
    e = calc.estrutural(estaca, geo, par, [])
    e.sigma = max(n_max, 0.0) / geo.ac / 1000.0
    e.precisa_armar = e.sigma > e.sigma_lim + TOL
    sem_tracao = calc.ResultadoTracao(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, "")      # o tubulão não conta com atrito
    return FusteParaArmar(estaca, geo, e, sem_tracao, e.padm, t)


__all__ = [
    "ALTURA_BASE_MAX",
    "RECALQUE_LIMITE",
    "Contato",
    "Falta",
    "FusteParaArmar",
    "Tubulao",
    "VerificacaoBase",
    "altura_da_base",
    "base_necessaria",
    "conferir",
    "contato",
    "fuste_para_armar",
    "parametros_do_fuste",
    "verificar_base",
]
