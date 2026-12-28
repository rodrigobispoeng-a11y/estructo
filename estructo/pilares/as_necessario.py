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
SECOES_NA_BUSCA = 12       # as mais solicitadas do arranjo escolhido, na bisseção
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
    f_min = max(as_min / a_arr, f_piso)
    if f_min >= 1.0:             # o arranjo escolhido (que passa) já está no mínimo
        return AsNecessario(as_min, min(as_min, a_arr), a_arr)
    # P.15d3b (desempenho): a busca só com as seções mais solicitadas e, no fim, todas de uma vez. O resultado é o mesmo da
    # busca com todas: menos aço que o das mais solicitadas também não passa em todas, e o achado é verificado em todas
    por_uso = [v.secao for v in sorted(escolha.resultado.verificadas, key=lambda v: -getattr(v, "aproveitamento", 0.0))]
    n = SECOES_NA_BUSCA
    while True:
        f = _menor_fator(sec, por_uso[:n], f_min, tol)
        if n >= len(por_uso) or f == 1.0 or _passa(secao_escalada(sec, f), por_uso[n:]):
            break
        n *= 4
    if f == f_min:               # o caso comum: o As,mín passa em todas as seções e governa
        return AsNecessario(as_min, max(as_min, f_piso * a_arr), a_arr)
    return AsNecessario(as_min, f * a_arr, a_arr)


def _menor_fator(sec, secoes, f_min: float, tol: float) -> float:
    """O menor fator de área com que a seção passa em todas as `secoes`, por bisseção de `f_min` a 1 (que passa)."""
    if _passa(secao_escalada(sec, f_min), secoes):
        return f_min
    lo, hi = f_min, 1.0          # lo não passa; hi (o arranjo escolhido) passa
    while hi - lo > tol:
        f = 0.5 * (lo + hi)
        if _passa(secao_escalada(sec, f), secoes):
            hi = f
        else:
            lo = f
    return hi


BITOLA_MAX_MM = 50.0       # a `Barra` aceita bitolas até 50 mm: o fator da bisseção para em (50/φ)²


def _retangulo(secao) -> tuple[float, float] | None:
    """(b, h) em m da seção retangular centrada na origem com os lados nos eixos, ou None (outra forma)."""
    if len(secao.contornos) != 1 or secao.furos:
        return None
    c = secao.contornos[0]
    if len(c) != 4:
        return None
    xs, ys = sorted({round(float(x), 9) for x in c[:, 0]}), sorted({round(float(y), 9) for y in c[:, 1]})
    if len(xs) != 2 or len(ys) != 2 or abs(xs[0] + xs[1]) > 1e-6 or abs(ys[0] + ys[1]) > 1e-6:
        return None
    return xs[1] - xs[0], ys[1] - ys[0]


def secao_no_arranjo(secao, nx: int, ny: int, bitola_mm: float, acrescimo_estribo_mm: float = 0.0):
    """D-2453: a seção retangular do lance com outro arranjo (`arranjos.ArranjoRetangular(nx, ny, bitola)`), com o
    mesmo recuo do eixo das barras de canto à face (cobrimento + estribo, tirado das barras do arranjo escolhido) mais
    `acrescimo_estribo_mm` (o estribo do outro arranjo menos o do escolhido) e o mesmo aço; None se a seção não é retangular ou não tem barras."""
    from estructo.pilares.arranjos import ArranjoRetangular
    dims = _retangulo(secao)
    if dims is None or not secao.barras:
        return None
    b, h = dims
    canto = max(secao.barras, key=lambda br: abs(br.x) + abs(br.y))
    recuo = min(b / 2.0 - abs(canto.x), h / 2.0 - abs(canto.y)) - canto.bitola_mm / 2000.0   # c + φt (m)
    recuo += acrescimo_estribo_mm / 1000.0
    if recuo <= 0.0:
        return None
    try:
        barras = ArranjoRetangular(nx, ny, bitola_mm).barras(b, h, cobrimento=recuo, estribo_mm=0.0, aco=canto.aco)
    except ValueError:
        return None
    return replace(secao, barras=barras)


def as_necessario_no_arranjo(escolha, nx: int, ny: int, bitola_mm: float, tol: float = TOL_RELATIVA,
                             acrescimo_estribo_mm: float = 0.0) -> AsNecessario | None:
    """D-2453: `AsNecessario` com as seções verificadas da `escolha` (as mesmas Nd, Md,tot do lance), mas na
    distribuição de outro arranjo retangular (`nx` barras em cada face paralela a x, `ny` em cada face paralela a y,
    cantos incluídos): o «As nec.» do TQS é o do arranjo que ELE escolheu, e a distribuição das barras muda o
    necessário (mais barras nas faces perpendiculares à flexão pedem menos aço). Mesma conta do `as_necessario` (todas
    as barras × f, bisseção); o arranjo novo pode não passar com f = 1, e a busca sobe f até passar. None se a seção
    não é retangular ou nem com a bitola escalada a 50 mm passa."""
    sec = secao_no_arranjo(escolha.secao, nx, ny, bitola_mm, acrescimo_estribo_mm)
    if sec is None:
        return None
    secoes = [v.secao for v in escolha.resultado.verificadas]
    a_arr = float(sec.area_aco)
    as_min = _as_min(escolha, secoes)
    if not secoes or a_arr <= 0.0:
        return AsNecessario(as_min, 0.0, a_arr)
    f_piso = (BITOLA_MIN_MM / bitola_mm) ** 2
    lo = max(as_min / a_arr, f_piso)
    if _passa(secao_escalada(sec, lo), secoes):
        return AsNecessario(as_min, max(as_min, f_piso * a_arr), a_arr)
    f_max = (BITOLA_MAX_MM / bitola_mm) ** 2
    hi = min(max(1.0, 2.0 * lo), f_max)
    while not _passa(secao_escalada(sec, hi), secoes):
        if hi >= f_max:
            return None
        lo, hi = hi, min(2.0 * hi, f_max)
    while hi - lo > tol * max(1.0, lo):
        f = 0.5 * (lo + hi)
        if _passa(secao_escalada(sec, f), secoes):
            hi = f
        else:
            lo = f
    return AsNecessario(as_min, hi * a_arr, a_arr)
