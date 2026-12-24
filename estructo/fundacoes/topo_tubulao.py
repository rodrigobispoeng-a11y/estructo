"""SE.6d: o topo do tubulão, onde o pilar nasce direto no fuste, sem bloco de coroamento: pressão de contato e fretagem. Sem Qt; m, kN, kPa.

- Contato (NBR 6118, 21.2.1): σ máxima da flexão composta elástica da seção do pilar ≤ fcd·√(Ac1/Ac0) ≤ 3,3·fcd, como no bloco sobre estacas
  (D-241), com Ac1 a seção ampliada em torno do próprio centroide até tocar o círculo do fuste. O fcd é o do fuste, com o γc da Tabela 4 da NBR 6122.
- Fretagem: a carga se espalha da seção do pilar para a do fuste numa altura igual ao diâmetro dele e traciona o concreto na horizontal,
  T = 0,25·Nd·(1 − a/D), a expressão de Mörsch do bloco sobre uma estaca (D-250), com a a menor largura da seção. Cada estribo circular dá dois
  ramos: 2·n·Aφ ≥ T/fyd nessa altura. Falta aço nos estribos da gaiola: eles se aproximam no topo e, se preciso, engrossam na gaiola toda.

Hipóteses na D-2846.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import lru_cache
from itertools import combinations

from estructo.fundacoes.blocos.bielas import _sigma_linear
from estructo.fundacoes.blocos.uma_estaca import FATOR_FENDILHAMENTO
from estructo.geometria import poligonos as pg

FATOR_MAX = 3.3                                             # 21.2.1
BITOLAS_ESTRIBO = (5.0, 6.3, 8.0, 10.0, 12.5)               # mm
ESPACAMENTOS = (15.0, 12.5, 10.0, 7.5)                      # cm
ESPACAMENTO_BOM = 10.0                                      # cm: abaixo dele o concreto passa mal; só quando nenhuma bitola resolve
FYD_MAX = 435.0                                             # MPa, fywd dos estribos
TOL = 1e-9


@dataclass(frozen=True)
class CargaDoPilar:
    """Um pilar numa combinação de ELU. `secao`: os vértices (m) a partir do eixo do fuste; momentos no centroide dela, na convenção do bloco."""
    pilar: str
    secao: tuple[tuple[float, float], ...]
    n: float                              # kN, compressão positiva
    mx: float = 0.0                       # kN·m
    my: float = 0.0


@dataclass(frozen=True)
class Contato:
    pilar: str
    combinacao: str
    n: float                              # kN
    sigma: float                          # kPa, a máxima
    fator: float                          # √(Ac1/Ac0)
    limite: float                         # kPa
    tracionado: bool                      # parte da seção do pilar traciona; em `Topo`, em alguma combinação

    @property
    def aproveitamento(self) -> float:
        return self.sigma / self.limite

    @property
    def atende(self) -> bool:
        return self.aproveitamento <= 1.0 + TOL


@dataclass(frozen=True)
class Topo:
    contatos: tuple[Contato, ...]         # o pior de cada pilar
    tracao: float                         # kN, T da fretagem
    combinacao: str                       # a de T

    @property
    def atende(self) -> bool:
        return all(c.atende for c in self.contatos)


def fator_do_contato(secao, fuste: float) -> float:
    """√(Ac1/Ac0) da `secao` ampliada até o círculo de diâmetro `fuste`; 1 quando ela sai do fuste."""
    r2, (cx, cy), k = fuste ** 2 / 4.0, pg.centroide(secao), math.inf
    if any(x * x + y * y > r2 + TOL for x, y in secao):
        return 1.0
    for x, y in secao:
        u, v = x - cx, y - cy
        a, b, c = u * u + v * v, cx * u + cy * v, cx * cx + cy * cy - r2
        if a > TOL:
            k = min(k, (-b + math.sqrt(b * b - a * c)) / a)
    return min(max(k, 1.0), FATOR_MAX)


@lru_cache(maxsize=256)
def fatores_do_contato(secoes: tuple, fuste: float) -> tuple[float, ...]:
    """O de cada seção, com todas ampliadas ao mesmo tempo: as áreas Ac1 de dois pilares não se sobrepõem."""
    fatores = [fator_do_contato(s, fuste) for s in secoes]

    def juntas(a, b, k) -> bool:
        return pg.area_comum(_ampliada(a, k), _ampliada(b, k)) > 1e-9
    for i, a in enumerate(secoes):
        for j in range(i):
            b, menor, maior = secoes[j], 1.0, max(fatores[i], fatores[j])
            if not juntas(a, b, maior):
                continue
            if juntas(a, b, menor):
                maior = menor
            for _ in range(30 if maior > menor else 0):
                meio = (menor + maior) / 2.0
                menor, maior = (menor, meio) if juntas(a, b, meio) else (meio, maior)
            fatores[i], fatores[j] = min(fatores[i], menor), min(fatores[j], menor)
    return tuple(fatores)


def _ampliada(secao, k: float) -> list:
    cx, cy = pg.centroide(secao)
    return [(cx + k * (x - cx), cy + k * (y - cy)) for x, y in secao]


@lru_cache(maxsize=256)
def menor_largura(secao: tuple) -> float:
    """m, a menor distância entre duas retas paralelas que contêm a seção: uma delas passa por dois vértices."""
    menor = math.inf
    for (x0, y0), (x1, y1) in combinations(secao, 2):
        lado = math.hypot(x1 - x0, y1 - y0)
        if lado > TOL:
            d = [((x - x0) * (y1 - y0) - (y - y0) * (x1 - x0)) / lado for x, y in secao]
            menor = min(menor, max(d) - min(d))
    return menor


def contato(carga: CargaDoPilar, fuste: float, fcd: float, combinacao: str = "", fator: float | None = None) -> Contato:
    """`fcd` (kPa) do fuste. `fator`: √(Ac1/Ac0); None, o do pilar sozinho no fuste."""
    cx, cy = pg.centroide(carga.secao)
    local = [(x - cx, y - cy) for x, y in carga.secao]
    c0, c1, c2, *_ = _sigma_linear(local, carga.n, carga.mx, carga.my)
    sigmas = [c0 + c1 * x + c2 * y for x, y in local]
    k = fator_do_contato(carga.secao, fuste) if fator is None else fator
    return Contato(carga.pilar, combinacao, float(carga.n), float(max(max(sigmas), 0.0)), k, k * fcd, bool(min(sigmas) < -1e-6))


def tracao_da_fretagem(cargas, fuste: float) -> float:
    """kN: com mais de um pilar, a soma das parcelas, como se cada carga se espalhasse sozinha pelo fuste inteiro."""
    return float(sum(FATOR_FENDILHAMENTO * max(c.n, 0.0) * max(1.0 - menor_largura(c.secao) / fuste, 0.0) for c in cargas))


def verificar(combinacoes: dict[str, list[CargaDoPilar]], fuste: float, fcd: float) -> Topo:
    """`combinacoes`: {nome: os pilares nela}, de ELU. ValueError sem carga."""
    piores: dict[str, Contato] = {}
    tracionados = set()
    for nome, cargas in combinacoes.items():
        for carga, k in zip(cargas, fatores_do_contato(tuple(c.secao for c in cargas), fuste)):
            c = contato(carga, fuste, fcd, nome, k)
            if c.tracionado:
                tracionados.add(c.pilar)
            if carga.pilar not in piores or c.sigma > piores[carga.pilar].sigma:
                piores[carga.pilar] = c
    if not piores:
        raise ValueError("sem a carga do pilar no topo do fuste")
    tracao, nome = max((tracao_da_fretagem(cargas, fuste), nome) for nome, cargas in combinacoes.items())
    return Topo(tuple(replace(c, tracionado=c.pilar in tracionados) for c in piores.values()), tracao, nome)


# ------------------------------------------------------------------------------------------------ estribos do topo
def _area(phi_mm: float) -> float:
    return math.pi * phi_mm ** 2 / 400.0                    # cm²


def primeiro_estribo(a) -> float:
    """cm do topo do fuste ao eixo do 1º estribo: o cobrimento e um diâmetro dele, como no detalhe (`dxf_armadura.detalhe`)."""
    return a.cobrimento_cm + a.phi_t_mm / 10.0


def no_topo(a, fuste: float) -> int:
    """Quantos estribos da gaiola ficam na altura D abaixo do topo do fuste e dentro da gaiola, que para no cobrimento do fundo."""
    primeiro, s = primeiro_estribo(a), a.s_topo_cm if a.n_topo else a.s_cm
    na_altura = math.floor((min(100.0 * fuste, 100.0 * (a.comprimento_m or math.inf) - a.cobrimento_cm) - primeiro) / s + 1e-6) + 1
    return min(na_altura, a.n_topo) if a.n_topo else na_altura


def as_da_fretagem(a, fuste: float) -> float:
    """cm² dos estribos da altura D, com dois ramos cada."""
    return 2.0 * no_topo(a, fuste) * _area(a.phi_t_mm)


def as_necessaria(tracao: float, fyk: float = 500.0) -> float:
    """cm²."""
    return tracao / (min(fyk / 1.15, FYD_MAX) / 10.0)


def estribos(a, fuste: float, tracao: float, serve: Callable[[object], bool], bitolas=None):
    """A `Armadura` com os estribos que levam `tracao`: a própria `a`, se bastam os dela; senão a de menos aço entre as que `serve` aceita, com
    estribos mais próximos na altura D e, se preciso, de bitola maior na gaiola toda. None: nenhuma. `bitolas`: as disponíveis (mm)."""
    pede = as_necessaria(tracao)
    if as_da_fretagem(a, fuste) >= pede - 1e-6:
        return a
    opcoes = []
    for phi in BITOLAS_ESTRIBO:
        if phi < a.phi_t_mm - TOL or (phi > a.phi_t_mm + TOL and bitolas is not None and phi not in bitolas):
            continue
        for s in (a.s_cm, *(s for s in ESPACAMENTOS if s < a.s_cm - TOL)):
            nova = replace(a, phi_t_mm=phi)
            if s < a.s_cm:
                nova = replace(nova, s_topo_cm=s, n_topo=no_topo(replace(nova, s_cm=s), fuste))
            if as_da_fretagem(nova, fuste) >= pede - 1e-6:
                resto = 100.0 * (a.comprimento_m or 0.0) - (primeiro_estribo(nova) + (nova.n_topo - 1) * s if nova.n_topo else 0.0)
                total = nova.n_topo + max(resto, 0.0) / a.s_cm
                opcoes.append((s < ESPACAMENTO_BOM - TOL, total * _area(phi), phi, nova))
                break                                       # mais perto, só mais aço
    for *_ordem, nova in sorted(opcoes, key=lambda o: o[:3]):
        if serve(nova):
            return nova
    return None


__all__ = ["CargaDoPilar", "Contato", "Topo", "as_da_fretagem", "as_necessaria", "contato", "estribos", "fator_do_contato", "menor_largura", "no_topo",
           "primeiro_estribo", "tracao_da_fretagem", "verificar"]
