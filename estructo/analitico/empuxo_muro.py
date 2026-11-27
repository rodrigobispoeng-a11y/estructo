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

S.7h (D-364): as cargas do pórtico passam a vir do motor do MuroCalc (`Perfil`, `perfil`), o mesmo do cálculo isolado
do P.6c8: `motor.esforcos.cargas_fuste` no trecho de `fundacoes.muros.estabilidade.trecho_do_muro`, com o terrapleno
inclinado β, as camadas (`Muro.camadas`), o NA de cálculo pela drenagem (`Muro.drenagem_eficaz`; sem ela o aterro
satura até a superfície, D-279), o Coulomb na face e o repouso com o topo travado (K0·(1 + sen β), Jaky). A coesão
continua desprezada (o critério do app `coesao_ativo_muro` fica desligado no trecho). O peso sobre o talão sobe com tg β a partir da face e soma as camadas. As funções
`coeficiente` e `aterro` ficam para a leitura do K e para os testes do S.7c.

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
    """As alturas (do fundo da base) em que a malha do fuste precisa de fileira: superfície do aterro, NA (só com
    drenagem eficaz; sem ela o aterro satura até a superfície, D-279) e as interfaces das camadas (S.7h; as camadas
    sobem do topo da base, a de baixo primeiro, e a etapa só corta o que ainda não foi lançado no topo)."""
    h, y_s, y_w = _alturas(muro, etapa, z_fundo)
    if not getattr(muro, "drenagem_eficaz", True):
        y_w = None
    ys = [y_s] + ([y_w] if y_w is not None else [])
    y = h
    for c in reversed(getattr(muro, "camadas", None) or ()):
        y += float(c.espessura)
        if h + TOL < y < y_s - TOL:
            ys.append(y)
    return tuple(ys)


# --- S.7h: o aterro pelo motor do MuroCalc (o mesmo do P.6c8 da frente do editor) ---------------------------------
@dataclass(frozen=True)
class Perfil:
    """O aterro de um muro numa etapa pelo motor do MuroCalc (`fundacoes.muros.motor`): diagramas de pressão
    horizontal na face do fuste [(y, p)] (y do fundo da base, kPa; pontos duplos nas interfaces das camadas), o peso
    sobre o talão por coluna e a sobrecarga. `empuxo` = solo efetivo sem a sobrecarga; `agua`; `com_sobrecarga` = o solo
    com a q (a parcela da q é a diferença). `trecho` é o trecho do app (a estabilidade, S.7f, usa o plano pelo fim do talão dele)."""
    h: float
    y_s: float
    y_w: float | None                    # NA de cálculo (do fundo da base), com a regra da drenagem (D-279)
    metodo: str | None                   # o candidato que governou no fuste ("Rankine", "Coulomb") ou "repouso"
    empuxo: tuple[tuple[float, float], ...]
    agua: tuple[tuple[float, float], ...]
    com_sobrecarga: tuple[tuple[float, float], ...]
    q: float
    trecho: dict

    def pressao(self, y: float, lado: int = 1) -> float:
        """EMPUXO no fuste (kPa) na cota y; `lado` +1 = logo acima (a casca de cima numa interface), −1 = logo abaixo."""
        return _valor(self.empuxo, y, lado) + _valor(self.agua, y, lado)

    def pressao_q(self, y: float, lado: int = 1) -> float:
        return _valor(self.com_sobrecarga, y, lado) - _valor(self.empuxo, y, lado)

    def no_aterro(self, y0: float, y1: float) -> bool:
        return y1 > self.h + TOL and y0 < self.y_s - TOL

    def peso_sobre_talao(self, x: float) -> float:
        """Peso do aterro (kPa) na coluna de abscissa x (da face livre da ponta) sobre o talão: do topo da base à
        superfície, que sobe com tg β a partir da face do fuste na cota y_s (`motor.empuxo.plano_empuxo`); γ acima do
        NA e γsat abaixo, camada a camada (a parte acima de y_s é da 1ª camada, como no motor). Sem o NA de cálculo
        acima de y_s, a cunha acima de y_s fica seca; com o aterro saturado (NA = y_s) ela satura também (o motor leva
        o NA à superfície, `empuxo_secao`)."""
        so, sec = self.trecho["soil"], self.trecho["section"]
        from estructo.fundacoes.muros.motor import empuxo as me_
        x_s = me_._x_face(sec, self.y_s)
        topo = self.y_s + max(0.0, x - x_s) * math.tan(math.radians(so.get("beta") or 0.0))
        camadas = [(float(k["thickness"]), float(k["gamma"]), float(k["gamma_sat"])) for k in so.get("layers") or ()]
        if not camadas:
            camadas = [(self.y_s, float(so["gamma"]), float(so["gamma_sat"] or so["gamma"]))]
        yw = topo if (self.y_w is not None and self.y_w >= self.y_s - TOL) else \
            (self.y_w if self.y_w is not None else -math.inf)
        w, hi = 0.0, topo
        for i, (e, g, gs) in enumerate(camadas):
            lo = self.h if i == len(camadas) - 1 else max(self.h, hi - e if i else self.y_s - e)
            if hi > lo:
                molhado = max(0.0, min(hi, yw) - lo)
                w += g * (hi - lo - molhado) + gs * molhado
            hi = lo
        return w


def _valor(pontos, y: float, lado: int) -> float:
    """Valor do diagrama linear por trechos [(y, p)] em y, do lado `lado` (+1 acima, −1 abaixo) nas descontinuidades;
    0 fora dele."""
    yy = y + lado * 1e-7
    for (y1, p1), (y2, p2) in zip(pontos, pontos[1:]):
        lo, hi = min(y1, y2), max(y1, y2)
        if hi - lo > TOL and lo <= yy <= hi:
            return p1 + (p2 - p1) * (yy - y1) / (y2 - y1)
    return 0.0


def trecho_motor(projeto, edificio, muro, etapa, travado: bool = False, repouso: bool = True,
                 z_fundo: float | None = None) -> dict:
    """O trecho do app do `muro` na `etapa` (`fundacoes.muros.estabilidade.trecho_do_muro`, com a drenagem do muro,
    D-279). Sem σadm ou φ' da base (só a estabilidade precisa deles) entram valores neutros, que não mexem no empuxo.
    `travado`: topo travado pela laje (item 8.50 do app): repouso com o critério `muros_empuxo_repouso_travado`, senão
    o ativo. `z_fundo`: a cota do fundo da base na ocorrência (pavimento repetido); o NA da etapa é medido dela, como no
    `trecho_do_muro`, que só conhece a 1ª. A coesão c' fica fora do empuxo (hipótese conservadora do S.7c, mantida:
    `coesao_ativo_muro` desligado no trecho)."""
    from dataclasses import replace
    from estructo.fundacoes.muros.estabilidade import trecho_do_muro
    m = muro
    if muro.tensao_admissivel is None or muro.atrito_base is None:
        m = replace(muro, tensao_admissivel=muro.tensao_admissivel or 1.0e3,
                    atrito_base=muro.atrito_base if muro.atrito_base is not None else math.radians(30.0))
    s = trecho_do_muro(edificio, m, etapa, projeto)
    s["section"]["travamento"].update(enabled=bool(travado), y=None, empuxo="repouso" if repouso else "ativo")
    s["criteria"]["coesao_ativo_muro"] = False
    if z_fundo is not None:
        h_solo = float(s["soil"]["h_soil"])
        na = None
        if etapa.nivel_agua is not None and float(etapa.nivel_agua) > z_fundo:
            na = min(float(etapa.nivel_agua) - z_fundo, h_solo)
        s["soil"]["water_level"] = na
    return s


def perfil(projeto, edificio, muro, etapa, z_fundo: float, travado: bool = False, repouso: bool = True) -> Perfil:
    """O `Perfil` do muro na etapa (S.7h): pressões no fuste por `motor.esforcos.cargas_fuste` (β, camadas, NA de
    cálculo pela drenagem, Coulomb na face, repouso com o topo travado; c' desprezada)."""
    from estructo.fundacoes.muros.motor import esforcos as mes
    s = trecho_motor(projeto, edificio, muro, etapa, travado, repouso, z_fundo)
    cf = mes.cargas_fuste(s)
    dg = cf["diagramas"]
    h = float(muro.altura_base)
    y_s = float(s["soil"]["h_soil"])
    na = cf["nivel_agua"]
    y_w = None if na is None else h + float(na)
    if y_w is None:                      # NA de cálculo abaixo do topo da base: só a subpressão (S.7f) o vê
        from estructo.fundacoes.muros.motor import empuxo as me_
        n, _motivo = me_.na_de_calculo(s)
        y_w = None if n is None or n <= TOL else float(n)
    met = "repouso" if travado and repouso and cf.get("travamento") else cf["metodo"]
    return Perfil(h, y_s, y_w, met, tuple(dg["sem_sobrecarga"]), tuple(dg["agua"]), tuple(dg["com_sobrecarga"]),
                  max(0.0, float(etapa.sobrecarga or 0.0)), s)


__all__ = ["Aterro", "Perfil", "aterro", "perfil", "trecho_motor", "coeficiente", "cortes", "ka_rankine", "ka_coulomb", "k0_jaky", "CASOS", "EMPUXO",
           "PESO_ATERRO", "SOBRECARGA", "GAMA_AGUA"]
