"""S.7c: cargas do aterro no muro integrado em cascas (D-193, D-270). Sem Qt.

Casos (decisão do Eng. Rodrigo de 13/11/2026, D-270: o empuxo é caso permanente próprio e a sobrecarga no aterro,
caso variável próprio, como o vento):
- `EMPUXO` (permanente): empuxo do solo e pressão da água na face do aterro do fuste;
- `PESO_ATERRO` (permanente): peso do aterro sobre o talão (a base além da face do aterro no pé do fuste);
- `SOBRECARGA` (variável): K·q na face do fuste e q sobre o talão.

Seção e alturas (convenções de `modelo/muros.py`, as do MuroCalc): y a partir do fundo da base; o aterro vai do topo
da base (y = h) até y_s = h + altura do aterro da última etapa (`muros.etapas_efetivas`, a obra pronta; as outras
etapas são do S.7g). O NA é a cota absoluta da etapa; acima de y_s vale y_s (aterro saturado até a superfície) e
abaixo de h não há água no fuste, a regra de `murocalc/esforcos._na_fuste`.

Tensões (Das, *Principles of Foundation Engineering*, 7.ª ed., cap. 7), profundidade z = y_s − y:
- σ'v = γ·z acima do NA; abaixo, γ·(y_s − y_w) + (γsat − γw)·(y_w − y);
- u = γw·(y_w − y) abaixo do NA, γw = 10 kN/m³ (o `GAMMA_W` do MuroCalc);
- pressão horizontal no fuste: K·σ'v + u (EMPUXO) e K·q (SOBRECARGA), só de y = h a y = y_s.

Coeficiente K (como `murocalc/esforcos.cargas_fuste`):
- Rankine na face, componente horizontal igual à pressão (ω = 0): Ka = tg²(45° − φ'/2) (Das, cap. 7);
- método Coulomb: também o candidato de Coulomb na face real do aterro, θ = atan((t_base − t_topo)/(H − h)) com a
  vertical, componente horizontal Ka·cos(θ + δ) (Das, cap. 7, `murocalc.empuxo.ka_coulomb`); governa o de maior
  momento na base, que com os dois diagramas proporcionais é o de maior K (empate: Rankine, como no MuroCalc);
- topo travado pela laje (nós do topo escravos de um diafragma, S.7b4, e a última etapa `travado_pela_laje`) e o
  critério `muros_empuxo_repouso_travado` = 1 (padrão): repouso, K0 = 1 − sen φ' (Jaky, 1944), nunca abaixo do Ka de
  Rankine (item 8.50 do MuroCalc, hipótese D-174 dele); travamento parcial (parte do topo sob a laje) vale para o muro
  todo (hipótese conservadora: K0 ≥ Ka).

Hipóteses conservadoras (marcadas nos avisos): a coesão c' é desprezada (o MuroCalc só a usa por critério, item 8.74);
a componente vertical do empuxo de Coulomb (E·sen(θ + δ)), que alivia, é desprezada;
o peso do aterro sobre o talão é o total (γ acima do NA, γsat abaixo) e a subpressão sob a base fica para a
estabilidade do S.7f; a cunha de solo sobre a face inclinada do fuste trapezoidal e o solo sobre a ponta não entram.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

GAMA_AGUA = 10.0                 # kN/m³: o `GAMMA_W` do MuroCalc
EMPUXO = "Empuxo"
PESO_ATERRO = "Peso do aterro"
SOBRECARGA = "Sobrecarga no aterro"
CASOS = (EMPUXO, PESO_ATERRO, SOBRECARGA)
TOL = 1e-9


def ka_rankine(phi: float) -> float:
    """Ka de Rankine, terrapleno horizontal (Das, cap. 7): tg²(45° − φ'/2), φ' em rad."""
    return math.tan(math.pi / 4.0 - phi / 2.0) ** 2


def ka_coulomb(phi: float, delta: float, theta: float) -> float:
    """Ka de Coulomb com terrapleno horizontal (β = 0), ângulos em rad, θ da face com a vertical (Das, cap. 7):
    cos²(φ' − θ) / {cos²θ·cos(δ + θ)·[1 + √(sen(δ + φ')·sen φ' / (cos(δ + θ)·cos θ))]²}."""
    cdt = math.cos(delta + theta)
    raiz = math.sqrt(max(math.sin(delta + phi) * math.sin(phi), 0.0) / (cdt * math.cos(theta)))
    return math.cos(phi - theta) ** 2 / (math.cos(theta) ** 2 * cdt * (1.0 + raiz) ** 2)


def k0_jaky(phi: float) -> float:
    """Repouso, Jaky (1944): K0 = 1 − sen φ'."""
    return 1.0 - math.sin(phi)


def coeficiente(muro, empuxo, travado: bool, repouso_travado: bool) -> tuple[float, str]:
    """(K horizontal, origem) do muro com o `Empuxo` efetivo (ver o docstring do módulo)."""
    ka = ka_rankine(float(empuxo.phi))
    if travado and repouso_travado:
        return max(k0_jaky(float(empuxo.phi)), ka), "repouso"
    if empuxo.metodo == "Coulomb":
        hf = float(muro.altura) - float(muro.altura_base)
        theta = math.atan2(float(muro.espessura_base) - float(muro.espessura_topo), hf)
        kc = ka_coulomb(float(empuxo.phi), float(empuxo.delta), theta) * math.cos(theta + float(empuxo.delta))
        if kc > ka:
            return kc, "Coulomb"
    return ka, "Rankine"


@dataclass(frozen=True)
class Aterro:
    """O aterro de um muro na seção: alturas a partir do fundo da base (m), pesos (kN/m³), K e q (kPa)."""
    h: float                        # topo da base
    y_s: float                      # superfície do aterro
    y_w: float | None               # NA de cálculo (h < y_w ≤ y_s) ou None
    gama: float
    gama_sat: float
    k: float
    q: float

    def sigma_v(self, y: float) -> float:
        """σ'v efetiva sem a sobrecarga (kPa)."""
        y = min(max(y, self.h), self.y_s)
        if self.y_w is None or y >= self.y_w:
            return self.gama * (self.y_s - y)
        return self.gama * (self.y_s - self.y_w) + (self.gama_sat - GAMA_AGUA) * (self.y_w - y)

    def u(self, y: float) -> float:
        y = min(max(y, self.h), self.y_s)
        return GAMA_AGUA * (self.y_w - y) if self.y_w is not None and y < self.y_w else 0.0

    def pressao(self, y: float) -> float:
        """EMPUXO no fuste (kPa)."""
        return self.k * self.sigma_v(y) + self.u(y)

    def no_aterro(self, y0: float, y1: float) -> bool:
        """A faixa (y0, y1) do fuste está em contato com o aterro (a malha corta em h e em y_s)."""
        return y1 > self.h + TOL and y0 < self.y_s - TOL

    def peso_sobre_talao(self) -> float:
        """Peso do aterro por área do talão (kPa): γ acima do NA e γsat abaixo."""
        yw = self.h if self.y_w is None else self.y_w
        return self.gama * (self.y_s - yw) + self.gama_sat * (yw - self.h)


def _alturas(muro, etapa, z_fundo: float) -> tuple[float, float, float | None]:
    """(h, y_s, y_w) da etapa: a cota absoluta do NA vira altura acima do fundo da base (`z_fundo`)."""
    h = float(muro.altura_base)
    y_s = h + max(0.0, float(etapa.altura_aterro or 0.0))
    y_w = None
    if etapa.nivel_agua is not None:
        y_w = min(float(etapa.nivel_agua) - z_fundo, y_s)
        if y_w <= h + TOL:
            y_w = None
    return h, y_s, y_w


def aterro(muro, empuxo, etapa, z_fundo: float, k: float) -> Aterro:
    """O `Aterro` do muro na etapa."""
    h, y_s, y_w = _alturas(muro, etapa, z_fundo)
    gsat = float(empuxo.gama_sat if empuxo.gama_sat is not None else empuxo.gama)
    return Aterro(h, y_s, y_w, float(empuxo.gama), gsat, k, max(0.0, float(etapa.sobrecarga or 0.0)))


def cortes(muro, etapa, z_fundo: float) -> tuple[float, ...]:
    """As alturas (do fundo da base) em que a malha do fuste precisa de fileira: superfície do aterro e NA."""
    _h, y_s, y_w = _alturas(muro, etapa, z_fundo)
    return tuple(y for y in (y_s, y_w) if y is not None)


__all__ = ["Aterro", "aterro", "coeficiente", "cortes", "ka_rankine", "ka_coulomb", "k0_jaky", "CASOS", "EMPUXO",
           "PESO_ATERRO", "SOBRECARGA", "GAMA_AGUA"]
