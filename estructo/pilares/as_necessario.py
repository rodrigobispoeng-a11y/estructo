"""Aço longitudinal NECESSÁRIO contínuo do lance do pilar (VI.11b, D-2233).

O dimensionamento dos pilares é por verificação de arranjos discretos (`arranjos.menor_arranjo`): o As do arranjo
escolhido é sempre ≥ o necessário (barras inteiras, mínimo de barras por face). O TQS informa, ao lado do arranjo, o
«As nec.» contínuo (ASFOCS), que na obra-padrão é quase sempre o As,mín. Para comparar o mesmo número (D-1885,
hipótese «o par justo é o As necessário contínuo do Estructo»), aqui sai o necessário do arranjo escolhido:

    As,nec = máx(As,mín; As,calc)

- As,mín: NBR 6118:2023, 17.3.5.3.1: máx(0,15·Nd/fyd; 0,4 %·Ac), o mesmo do detalhamento do arranjo (item
  «17.3.5.3.1» da `Escolha.detalhamento`, com o maior Nd do lance).
- As,calc: o menor As com as barras do arranjo escolhido nas mesmas posições e a área de todas multiplicada por um
  fator único f (bitola × √f) que ainda passa em todas as seções verificadas do lance (aproveitamento ≤ 1, N
  constante, D-224), achado por bisseção. A distribuição relativa das barras é a do arranjo (o TQS também calcula o
  necessário na distribuição de cada alternativa).

Limites (registrados na D-2233): as seções (Nd, Md,tot) são as do arranjo escolhido; no N-M-1/r e no método geral do
lance esbelto (λ > 90) a 2ª ordem depende da armadura, e com menos aço ela cresce: aí o As,calc sai um pouco abaixo
do real (só informa a comparação, não dimensiona). A Asl de torção (17.7.1.2) não é descontada aqui.
Unidades: m², kN, kN·m.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

BITOLA_MIN_MM = 3.0        # a `Barra` aceita bitolas a partir de 3 mm (verificação de unidade)
TOL_RELATIVA = 1e-3        # bisseção até 0,1 % do As do arranjo


@dataclass(frozen=True)
class AsNecessario:
    as_min: float            # m², 17.3.5.3.1
    as_calc: float           # m², contínuo pelas seções do lance (≤ as_min quando o mínimo governa: limite superior)
    as_arranjo: float        # m², do arranjo escolhido

    @property
    def as_nec(self) -> float:
        return max(self.as_min, self.as_calc)

    @property
    def governa_minimo(self) -> bool:
        return self.as_min >= self.as_calc


def _as_min(escolha, secoes) -> float:
    v = next((v for v in getattr(escolha, "detalhamento", ()) if v.item == "17.3.5.3.1"), None)
    if v is not None:
        return float(v.limite)
    sec = escolha.secao
    fyd = min(b.aco.fyd for b in sec.barras)
    nd = max((s.n for s in secoes), default=0.0)
    return max(0.15 * max(nd, 0.0) / fyd, 0.004 * sec.area)     # 17.3.5.3.1


def secao_escalada(secao, fator: float):
    """A seção com a área de cada barra multiplicada por `fator` (bitola × √fator), nas mesmas posições."""
    r = math.sqrt(fator)
    return replace(secao, barras=[replace(b, bitola_mm=b.bitola_mm * r) for b in secao.barras])


def _passa(secao, secoes) -> bool:
    from estructo.pilares.arranjos import _primeira_falha_de_secao
    return _primeira_falha_de_secao(secao, secoes) is None


def as_necessario(escolha, tol: float = TOL_RELATIVA) -> AsNecessario:
    """`AsNecessario` do arranjo da `escolha` (`arranjos.Escolha`) com as seções verificadas dela."""
    sec = escolha.secao
    secoes = [v.secao for v in escolha.resultado.verificadas]
    a_arr = float(sec.area_aco)
    as_min = _as_min(escolha, secoes)
    phi_min = min(b.bitola_mm for b in sec.barras)
    f_piso = (BITOLA_MIN_MM / phi_min) ** 2
    if not secoes or a_arr <= 0.0:
        return AsNecessario(as_min, 0.0, a_arr)
    # o caso comum: o As,mín já passa em todas as seções → o mínimo governa (uma só verificação)
    f_min = max(as_min / a_arr, f_piso)
    if f_min >= 1.0:             # o arranjo escolhido (que passa) já está no mínimo
        return AsNecessario(as_min, min(as_min, a_arr), a_arr)
    if _passa(secao_escalada(sec, f_min), secoes):
        return AsNecessario(as_min, max(as_min, f_piso * a_arr), a_arr)
    lo, hi = f_min, 1.0          # lo não passa; hi (o arranjo escolhido) passa
    while hi - lo > tol:
        f = 0.5 * (lo + hi)
        if _passa(secao_escalada(sec, f), secoes):
            hi = f
        else:
            lo = f
    return AsNecessario(as_min, hi * a_arr, a_arr)
