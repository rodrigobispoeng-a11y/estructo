"""PS.1: análise da piscina em cascas sobre apoio elástico (ADR-0012). Sem Qt.

A piscina é o conjunto de paredes e lajes lançado no modelador (pedido do Eng. Rodrigo, 28/11/2026 14h11 Cuiabá).
Aqui entra só a geometria de cálculo, já traduzida para superfícies médias (`ParedeCalc`, `LajeCalc`); o tradutor do
modelo fica em `piscinas.modelo`.

Modelo:
- Elemento `casca_q4` do solver próprio (MITC4 + membrana, `analitico.solver.casca`, ADR-0012): paredes na superfície
  média vertical, lajes na superfície média horizontal (z_topo − h/2). As paredes nascem na superfície média da laje
  de apoio e os nós são comuns (encontro monolítico das superfícies médias, como o muro do S.7b2).
- Malha estruturada: as retas da malha passam por todos os vértices das lajes e pelas linhas médias das paredes, e os
  intervalos são divididos em partes de até `malha` m. Paredes e contornos ORTOGONAIS (paralelos aos eixos), D-810;
  parede inclinada é recusada com mensagem.
- Base sobre apoio elástico de Winkler distribuído («grelha sobre laje elástica», pedido de 28/11/2026 14h12):
  `Casca.kv` (normal) e `Casca.kh` (no plano) com a matriz consistente (Bathe, 2014, 4.2.1). kh = kv por padrão
  (hipótese do muro, D-195). A mola é bilateral; os pontos com tração no solo saem em
  `ResultadoPiscina.tracoes_no_solo` para a tela e a Central (D-816).

Casos de carga unitários (kN, m, kPa), resolvidos uma vez e combinados linearmente:
- PP: peso próprio do concreto, γc·h por área (NBR 6120:2019, tab. 1, concreto armado 25 kN/m³).
- AGUA: água interna até `nivel_agua` (cota). Pressão γw·(zw − z) nas paredes, γw·(zw − z_topo) no fundo. NBR 6118,
  11.4.1.3: nível máximo compatível com o extravasor, γf = 1,2. Com borda infinita, cada bacia tem o seu nível
  (`niveis_agua`, D-832): o tanque até o topo da borda, a calha até o extravasor dela.
- SOLO: empuxo em repouso do aterro seco, K0·γ·(zt − z) com K0 = 1 − sen φ' (Jaky, 1944; Das, *Fundamentos de
  Engenharia Geotécnica*, 7.ª ed., 2011, seção 12.2). A parede da piscina não se desloca o bastante para mobilizar o
  ativo; o repouso é o conservador (D-811). Nas abas do fundo fora das paredes, o peso do solo γ·(zt − z_topo).
- SOLO_NA: o mesmo com o nível d'água externo: σ'v com γsub = γsat − γw abaixo do NA.
- AGUA_EXT: a água do lençol: u = γw·(zNA − z) nas paredes (lado do solo), sobre as abas e a subpressão no fundo
  (empuxo de baixo para cima γw·(zNA − z_fundo)).
- Q: sobrecarga q no terreno: K0·q nas paredes e q sobre as abas.
- Aterro sob laje elevada (prainha, banco): lado da parede abaixo da superfície média da laje vizinha recebe empuxo em
  repouso com o topo do aterro nessa cota, sem sobrecarga (D-815, hipótese a conferir).
- As pressões nas paredes vão até a superfície média da laje (a parede do modelo começa ali): estende a água e o solo
  h/2 abaixo da face real, a favor da segurança (D-814).

Combinações (ELU, NBR 8681 e NBR 6118, 11.7/11.8; os γ são critérios `piscinas_*`, D-812):
- vazia com solo seco; vazia com NA (e com o PP favorável, γg = 1,0, por causa da subpressão);
- cheia sem reaterro (teste de estanqueidade antes do aterro, pedido de 28/11/2026 14h12: «e com ela cheia»);
- cheia com solo.
ELS: as mesmas com γ = 1 (rara/característica, para as tensões no solo) e com ψ1 na sobrecarga (frequente, para a
abertura de fissuras).

Reservatórios (RS.1, pedido do Eng. Rodrigo, 23/12/2026: enterrados, semienterrados, apoiados e suspensos):
- TAMPA: laje na superfície média dela, monolítica com as paredes (modelo contínuo); as aberturas de inspeção e as
  mísulas não entram na rigidez (D-2680). A parede que termina no topo da tampa vai até a superfície média dela; a que
  passa (borda saliente) continua acima.
- CÉLULAS: cada célula tem o seu caso de água (AGUA_1, AGUA_2, ...); AGUA é a soma delas. As combinações cruzam as
  células cheias e vazias com o solo em volta (`_combinacoes_do_reservatorio`, D-2681).
- SC: a sobrecarga de utilização da tampa e a do fundo. SOLO, SOLO_NA e AGUA_EXT carregam também a tampa quando o
  terreno passa por cima dela; Q entra na tampa só no que passar da sobrecarga dela (D-2682).
- Suspenso: apoios só verticais (com o mínimo isostático na horizontal), sem travar a tração do fundo (D-2683).

Convenções dos resultados (`ResultadoElemento`): direção «a» = ao longo da parede (horizontal) ou x global na laje;
«b» = vertical na parede ou y global na laje. m > 0 traciona a face «+» (na parede, a do lado esquerdo de p0→p1; na
laje, a de cima); mab é o momento volvente; na, nb, nab por metro (tração > 0); qa e qb, cortante transversal.
Tensão no solo σ > 0 = compressão (σ = −kv·w).
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field

import numpy as np

from estructo.analitico.solver import casca as cs
from estructo.analitico.solver import nucleo as nu
from estructo.normas import materiais_6118 as mat

Ponto = tuple[float, float]

GAMA_AGUA = 10.0          # kN/m³ (NBR 6120:2019, tab. 1; o mesmo γw do reservatório, D-470)
GAMA_CONCRETO = 25.0      # kN/m³, concreto armado (NBR 6120:2019, tab. 1)
NU_CONCRETO = 0.2         # NBR 6118, 8.2.9
TOL = 1e-6
AFASTAMENTO_LADO = 0.01   # m além da face, para saber o que há de cada lado da parede

CASOS = ("PP", "AGUA", "SOLO", "SOLO_NA", "AGUA_EXT", "Q")
GRANDEZAS = ("ma", "mb", "mab", "na", "nb", "nab", "qa", "qb")


class PiscinaInvalida(ValueError):
    """Geometria que o modelo de cascas não aceita (mensagem para a Central de avisos)."""


# ------------------------------------------------------------------------------------------------- entrada


@dataclass(frozen=True)
class ParedeCalc:
    nome: str
    p0: Ponto                 # linha média em planta (m)
    p1: Ponto
    z_base: float             # cota da superfície média da laje em que a parede nasce (m)
    z_topo: float             # cota do topo da parede (m)
    espessura: float          # m


@dataclass(frozen=True)
class LajeCalc:
    nome: str
    contorno: tuple[Ponto, ...]   # polígono em planta, ortogonal (m)
    z_topo: float                 # cota da face superior (m)
    espessura: float              # m
    apoiada_no_solo: bool = True

    @property
    def z_media(self) -> float:
        return self.z_topo - self.espessura / 2.0

    @property
    def z_fundo(self) -> float:
        return self.z_topo - self.espessura


@dataclass(frozen=True)
class SoloCalc:
    """Solo em volta da piscina. Padrões: os do muro (`modelo.empuxo`, MuroCalc): γ = 18,63 kN/m³ (1,90 tf/m³),
    γsat = 20 kN/m³ (D-271), φ' = 30°, q = 10 kPa."""
    cota_terreno: float                  # m: topo do aterro em volta
    kv: float                            # kN/m³: coeficiente de reação vertical do solo sob o fundo
    gama: float = 18.63
    gama_sat: float = 20.0
    phi: float = math.radians(30.0)
    sobrecarga: float = 10.0             # kPa
    nivel_agua: float | None = None      # m, cota do lençol; None = sem água
    kh: float | None = None              # kN/m³; None = kv (D-195)

    @property
    def k0(self) -> float:
        """Coeficiente de empuxo em repouso de Jaky (1944): K0 = 1 − sen φ' (Das, 2011, seção 12.2)."""
        return 1.0 - math.sin(self.phi)


@dataclass(frozen=True)
class FatoresPiscina:
    """γf e ψ das combinações (critérios `piscinas_*`, D-812)."""
    gama_g: float = 1.4          # NBR 8681, tab. 1 (peso próprio, desfavorável)
    gama_g_fav: float = 1.0      # NBR 8681, tab. 1 (favorável)
    gama_agua: float = 1.2       # NBR 6118, 11.4.1.3 (água do reservatório no nível do extravasor)
    gama_empuxo: float = 1.4     # NBR 8681, tab. 1 (empuxo de terra, desfavorável)
    gama_na: float = 1.4         # lençol externo: hipótese conservadora (D-812)
    gama_q: float = 1.4          # NBR 8681, tab. 4
    psi1_q: float = 0.4          # NBR 8681, tab. 6 (frequente)


@dataclass(frozen=True)
class ApoioCalc:
    """Apoio da piscina elevada (pedido do Eng. Rodrigo, 28/11/2026 17h19: «Cascas sobre as vigas e pilares»; D-834):
    a viga pelo trecho do eixo sob o fundo (dois pontos) ou o pilar pelo centro (um ponto), em planta (m)."""
    nome: str
    tipo: str                             # "viga", "pilar" ou "canto" (encontro de paredes, D-2683)
    pontos: tuple[Ponto, ...]
    largura: float = 0.0                  # m: b da viga (só para o desenho; o apoio é o eixo)
    altura: float = 0.0                   # m: h da viga


@dataclass(frozen=True)
class TampaCalc:
    """Tampa do reservatório (RS.1): laje fora do fundo, acima da água, ligada ao topo das paredes."""
    nome: str
    contorno: tuple[Ponto, ...]           # face externa das paredes do contorno (m)
    z_topo: float                         # cota da face superior (m)
    espessura: float                      # m
    sobrecarga: float = 5.0               # kPa: utilização
    aberturas: tuple = ()                 # (x, y, lx, ly) do centro e dos lados (m): só no detalhamento (D-2680)

    @property
    def z_media(self) -> float:
        return self.z_topo - self.espessura / 2.0

    @property
    def z_fundo(self) -> float:
        return self.z_topo - self.espessura


@dataclass(frozen=True)
class EntradaPiscina:
    paredes: tuple[ParedeCalc, ...]
    lajes: tuple[LajeCalc, ...]
    contorno_interno: tuple   # região da água em planta (face interna das paredes): um polígono ou vários
    nivel_agua: float                     # m, cota do nível d'água interno (extravasor)
    solo: SoloCalc
    fck: float = 30.0                     # MPa
    malha: float = 0.25                   # m
    gama_concreto: float = GAMA_CONCRETO
    fatores: FatoresPiscina = field(default_factory=FatoresPiscina)
    # PS.3: cargas permanentes por área sobre as lajes (enchimentos de alvenaria, escadas), (polígono, kPa); entram
    # no caso PP (γg)
    cargas_area: tuple = ()
    # nível d'água de cada região de `regioes_agua` (borda infinita, D-832); vazio = todas em `nivel_agua`
    niveis_agua: tuple = ()
    # piscina elevada (D-834): o fundo apoiado nas vigas e pilares do pavimento, sem solo (sem empuxo, molas ou
    # flutuação); vazio = piscina enterrada, sobre o solo
    apoios: tuple = ()
    # RS.1: reservatório (tampa, células que enchem e esvaziam separadas, sobrecargas de utilização)
    reservatorio: bool = False
    tampas: tuple[TampaCalc, ...] = ()
    celulas: tuple[tuple[int, ...], ...] = ()    # índices de `regioes_agua` de cada célula; vazio = uma célula só
    sobrecarga_fundo: float = 0.0                # kPa
    misula: float = 0.0                          # m: cateto das mísulas; só no detalhamento (D-2680)
    # RS.5: rigidez à torção das placas (fração da elástica); < 1 = modelo de grelha, sem torção nem Poisson (D-2689)
    fator_torcao: float = 1.0

    @property
    def n_celulas(self) -> int:
        return max(1, len(self.celulas))

    def celula_da_regiao(self, i: int) -> int:
        return next((c for c, regs in enumerate(self.celulas) if i in regs), 0)

    def celula_perto(self, p: Ponto) -> int:
        """A célula que contém `p`; sob uma parede, a da região mais próxima (o trecho em frente à divisória)."""
        if len(self.celulas) < 2:
            return 0
        regs = self.regioes_agua
        i = next((k for k, r in enumerate(regs) if dentro(p, r)), None)
        if i is None:
            i = min(range(len(regs)), key=lambda k: _distancia_poligono(p, regs[k]))
        return self.celula_da_regiao(i)

    @property
    def elevada(self) -> bool:
        return bool(self.apoios)

    @property
    def regioes_agua(self) -> tuple:
        c = self.contorno_interno
        if c and isinstance(c[0][0], (int, float)):
            return (tuple(c),)
        return tuple(tuple(p) for p in c)

    def nivel_da_regiao(self, i: int) -> float:
        return float(self.niveis_agua[i]) if self.niveis_agua else self.nivel_agua

    def nivel_em(self, p: Ponto) -> float | None:
        """Cota do nível d'água da região que contém `p` (D-832); None fora da água."""
        for i, r in enumerate(self.regioes_agua):
            if dentro(p, r):
                return self.nivel_da_regiao(i)
        return None

    @property
    def e_concreto(self) -> float:
        """Ecs (kN/m²), NBR 6118, 8.2.8 (αE = 1, granito)."""
        return mat.ecs(self.fck) * 1000.0


# ------------------------------------------------------------------------------------------------- geometria


def dentro(p: Ponto, poligono) -> bool:
    """Ponto no polígono (regra do número de cruzamentos)."""
    x, y = p
    n = len(poligono)
    c = False
    for i in range(n):
        x1, y1 = poligono[i]
        x2, y2 = poligono[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            xc = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if xc > x:
                c = not c
    return c


def _distancia_poligono(p: Ponto, poligono) -> float:
    menor = math.inf
    for (x1, y1), (x2, y2) in zip(poligono, (*poligono[1:], poligono[0])):
        dx, dy = x2 - x1, y2 - y1
        t = min(1.0, max(0.0, ((p[0] - x1) * dx + (p[1] - y1) * dy) / max(dx * dx + dy * dy, 1e-18)))
        menor = min(menor, math.hypot(p[0] - x1 - t * dx, p[1] - y1 - t * dy))
    return menor


def area_poligono(poligono) -> float:
    s = 0.0
    for i in range(len(poligono)):
        x1, y1 = poligono[i]
        x2, y2 = poligono[(i + 1) % len(poligono)]
        s += x1 * y2 - x2 * y1
    return abs(s) / 2.0


def _dividir(valores, tamanho: float) -> list[float]:
    v = sorted({round(float(a), 6) for a in valores})
    out = [v[0]]
    for a, b in itertools.pairwise(v):
        n = max(1, math.ceil((b - a) / tamanho - 1e-9))
        out.extend(a + (b - a) * k / n for k in range(1, n + 1))
    return out


def _ortogonal(p0: Ponto, p1: Ponto) -> str:
    if abs(p0[1] - p1[1]) <= TOL and abs(p0[0] - p1[0]) > TOL:
        return "x"
    if abs(p0[0] - p1[0]) <= TOL and abs(p0[1] - p1[1]) > TOL:
        return "y"
    return ""


def _area_comum(p1, p2) -> float:
    import pyclipper
    esc = 1e4
    pc = pyclipper.Pyclipper()
    pc.AddPath([(round(x * esc), round(y * esc)) for x, y in p1], pyclipper.PT_SUBJECT, True)
    pc.AddPath([(round(x * esc), round(y * esc)) for x, y in p2], pyclipper.PT_CLIP, True)
    r = pc.Execute(pyclipper.CT_INTERSECTION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
    return sum(abs(pyclipper.Area(q)) for q in r) / esc ** 2


def conferir(e: EntradaPiscina) -> None:
    """Recusa o que o modelo não trata (mensagens para a Central de avisos)."""
    if not e.lajes:
        raise PiscinaInvalida("piscina sem laje de fundo")
    if e.elevada:
        for a in e.apoios:
            if a.tipo == "viga" and (len(a.pontos) != 2 or not _ortogonal(*a.pontos)):
                raise PiscinaInvalida(f"viga {a.nome}: só trechos retos paralelos aos eixos sob a piscina (D-834)")
        if not any(a.tipo == "viga" for a in e.apoios) and len(e.apoios) < 3:
            raise PiscinaInvalida("piscina elevada com menos de três apoios: o modelo fica sem apoio")
    elif not any(laje.apoiada_no_solo for laje in e.lajes):
        raise PiscinaInvalida("piscina sem laje apoiada no solo: o modelo fica sem apoio")
    for p in e.paredes:
        if not _ortogonal(p.p0, p.p1):
            raise PiscinaInvalida(f"parede {p.nome}: só paredes paralelas aos eixos (D-810)")
        if p.z_topo <= p.z_base + TOL or p.espessura <= 0:
            raise PiscinaInvalida(f"parede {p.nome}: altura ou espessura inválida")
    for laje in e.lajes:
        if len(laje.contorno) < 3 or laje.espessura <= 0:
            raise PiscinaInvalida(f"laje {laje.nome}: contorno ou espessura inválida")
        for a, b in zip(laje.contorno, laje.contorno[1:] + laje.contorno[:1]):
            if not _ortogonal(a, b):
                raise PiscinaInvalida(f"laje {laje.nome}: só contornos ortogonais (D-810)")
    for i, a in enumerate(e.lajes):                     # lajes sobrepostas em planta (revisão PS.1, A8)
        for b in e.lajes[i + 1:]:
            if _area_comum(a.contorno, b.contorno) > 1e-6:
                raise PiscinaInvalida(f"lajes {a.nome} e {b.nome} sobrepostas em planta")
    for t in e.tampas:
        if t.espessura <= 0 or len(t.contorno) < 3:
            raise PiscinaInvalida(f"tampa {t.nome}: contorno ou espessura inválida")
        if any(not _ortogonal(a, b) for a, b in zip(t.contorno, (*t.contorno[1:], t.contorno[0]))):
            raise PiscinaInvalida(f"tampa {t.nome}: só contornos ortogonais (D-810)")
        if t.z_fundo <= max(laje.z_topo for laje in e.lajes) + TOL:
            raise PiscinaInvalida(f"tampa {t.nome} abaixo da laje de fundo: rever a altura do reservatório")
        if e.nivel_agua > t.z_fundo + TOL:
            raise PiscinaInvalida(f"tampa {t.nome} abaixo do nível d'água: rever a folga")
    if not e.elevada and e.solo.kv <= 0:
        raise PiscinaInvalida("coeficiente de reação do solo (kv) deve ser positivo")
    if e.malha <= 0:
        raise PiscinaInvalida("tamanho da malha deve ser positivo")


@dataclass
class Superficie:
    nome: str
    tipo: str                         # "parede", "laje" (fundo) ou "tampa"
    direcao_a: tuple[float, float, float]
    direcao_b: tuple[float, float, float]
    normal: tuple[float, float, float]   # face «+»
    face_mais: str                    # "interna", "externa", "superior"
    espessura: float
    elementos: list[int] = field(default_factory=list)


@dataclass
class Malha:
    nos: list[tuple[float, float, float]]
    cascas: list[tuple[int, int, int, int]]
    superficie: list[int]             # índice da superfície de cada casca
    superficies: list[Superficie]
    lado: list[tuple[str, str]]       # parede: o que há em cada lado (−n, +n); laje: ("", tipo da laje)
    laje_lado: list[tuple[int, int]]  # parede: laje do lado −n e +n (−1 = nenhuma)
    nos_base: list[int]               # nós das lajes apoiadas no solo
    # nível d'água de cada lado (parede: −n, +n; laje: (None, nível)); None = sem água daquele lado (D-832)
    nivel_lado: list[tuple] = field(default_factory=list)
    # piscina elevada (D-834): (nó, nomes dos apoios) de cada nó do fundo sobre uma viga ou um pilar; o nó no cruzamento
    # de duas vigas divide a reação entre elas
    nos_apoio: list[tuple[int, tuple[str, ...]]] = field(default_factory=list)
    # célula d'água de cada lado (como `nivel_lado`), para os casos AGUA_1, AGUA_2... do reservatório
    celula_lado: list[tuple] = field(default_factory=list)


def _laje_em(e: EntradaPiscina, p: Ponto) -> int:
    for i, laje in enumerate(e.lajes):
        if dentro(p, laje.contorno):
            return i
    return -1


def sob_parede(e: EntradaPiscina, p: Ponto) -> bool:
    """O ponto está na projeção de alguma parede (entre as faces e as pontas da linha média ± t/2)."""
    for w in e.paredes:
        meia = w.espessura / 2 + TOL
        xa, xb = sorted((w.p0[0], w.p1[0]))
        ya, yb = sorted((w.p0[1], w.p1[1]))
        if xa - meia <= p[0] <= xb + meia and ya - meia <= p[1] <= yb + meia:
            return True
    return False


def _lado(e: EntradaPiscina, p: Ponto) -> tuple[str, int]:
    """("piscina", laje) dentro da região da água; ("parede", laje) sob uma parede; ("exterior", laje ou −1) fora."""
    if any(dentro(p, r) for r in e.regioes_agua):
        return "piscina", _laje_em(e, p)
    if sob_parede(e, p):
        return "parede", _laje_em(e, p)
    return "exterior", _laje_em(e, p)


def topo_de_calculo(e: EntradaPiscina, p: ParedeCalc) -> float:
    """A parede que termina na espessura da tampa vai até a superfície média dela; a que passa da tampa (borda
    saliente) ou fica abaixo (defletor) mantém o topo."""
    for t in e.tampas:
        if t.z_fundo - TOL <= p.z_topo <= t.z_topo + TOL:
            return t.z_media
    return p.z_topo


def montar_malha(e: EntradaPiscina) -> Malha:
    conferir(e)
    xs, ys, zs = [], [], []
    for laje in e.lajes:
        xs += [a for a, _ in laje.contorno]
        ys += [b for _, b in laje.contorno]
        zs.append(laje.z_media)
    for r in e.regioes_agua:                            # a água vai até a face interna das paredes
        xs += [a for a, _ in r]
        ys += [b for _, b in r]
    for pol, _q in e.cargas_area:                       # o contorno das cargas por área também é reta da malha
        xs += [a for a, _ in pol]
        ys += [b for _, b in pol]
    for a in e.apoios:                                  # o eixo da viga e o centro do pilar também (D-834)
        xs += [p[0] for p in a.pontos]
        ys += [p[1] for p in a.pontos]
    for p in e.paredes:                                 # linha média e faces (a aba começa na face externa)
        meia = p.espessura / 2
        xs += [p.p0[0], p.p1[0]] + [c + s * meia for c in (p.p0[0], p.p1[0]) for s in (-1, 1)]
        ys += [p.p0[1], p.p1[1]] + [c + s * meia for c in (p.p0[1], p.p1[1]) for s in (-1, 1)]
        zs += [p.z_base, topo_de_calculo(e, p)]
    for t in e.tampas:
        xs += [a for a, _ in t.contorno]
        ys += [b for _, b in t.contorno]
        zs.append(t.z_media)
    gx, gy, gz = _dividir(xs, e.malha), _dividir(ys, e.malha), _dividir(zs, e.malha)
    nos: list[tuple[float, float, float]] = []
    indice: dict[tuple[float, float, float], int] = {}

    def no(x, y, z) -> int:
        k = (round(x, 6), round(y, 6), round(z, 6))
        if k not in indice:
            indice[k] = len(nos)
            nos.append((float(x), float(y), float(z)))
        return indice[k]

    m = Malha(nos, [], [], [], [], [], [])
    base: set[int] = set()
    for i, laje in enumerate(e.lajes):
        m.superficies.append(Superficie(laje.nome, "laje", (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0),
                                        "superior", laje.espessura))
    for i in range(len(gx) - 1):
        for j in range(len(gy) - 1):
            c = ((gx[i] + gx[i + 1]) / 2, (gy[j] + gy[j + 1]) / 2)
            k = _laje_em(e, c)
            if k < 0:
                continue
            z = e.lajes[k].z_media
            q = (no(gx[i], gy[j], z), no(gx[i + 1], gy[j], z), no(gx[i + 1], gy[j + 1], z), no(gx[i], gy[j + 1], z))
            m.superficies[k].elementos.append(len(m.cascas))
            m.cascas.append(q)
            m.superficie.append(k)
            m.lado.append(("", _lado(e, c)[0]))
            m.laje_lado.append((-1, -1))
            m.nivel_lado.append((None, e.nivel_em(c)))
            m.celula_lado.append((None, e.celula_perto(c)))
            if e.lajes[k].apoiada_no_solo and not e.elevada:     # a elevada não tem solo embaixo (D-834)
                base.update(q)
    for p in e.paredes:
        eixo = _ortogonal(p.p0, p.p1)
        a0, a1 = (p.p0, p.p1) if (p.p0[0] + p.p0[1]) <= (p.p1[0] + p.p1[1]) else (p.p1, p.p0)
        d = np.array([a1[0] - a0[0], a1[1] - a0[1], 0.0])
        d /= np.linalg.norm(d)
        n = np.array([-d[1], d[0], 0.0])           # esquerda de a0→a1
        off = p.espessura / 2 + AFASTAMENTO_LADO
        lados, nivel_meio = [], []
        for sg in (-1.0, 1.0):
            # o que há deste lado, no meio da parede; se ali chega uma parede transversal (a divisória no meio, por
            # exemplo), no primeiro dos outros pontos que não caia sob uma parede (RS.1)
            for f in (0.5, 0.25, 0.75, 0.4, 0.6, 0.1, 0.9):
                q = (a0[0] + f * (a1[0] - a0[0]) + sg * n[0] * off, a0[1] + f * (a1[1] - a0[1]) + sg * n[1] * off)
                if _lado(e, q)[0] != "parede":
                    break
            else:
                q = ((a0[0] + a1[0]) / 2 + sg * n[0] * off, (a0[1] + a1[1]) / 2 + sg * n[1] * off)
            lados.append(_lado(e, q))
            nivel_meio.append(e.nivel_em(q))
        nivel_meio = [e.nivel_agua if v is None else v for v in nivel_meio]
        if lados[1][0] == "piscina" and lados[0][0] != "piscina":
            face = "interna"
        elif lados[0][0] == "piscina" and lados[1][0] != "piscina":
            face = "externa"
        else:
            face = "+n"
        sup = Superficie(p.nome, "parede", tuple(d), (0.0, 0.0, 1.0), tuple(n), face, p.espessura)
        m.superficies.append(sup)
        k_sup = len(m.superficies) - 1
        ao = gx if eixo == "x" else gy
        fixo = a0[1] if eixo == "x" else a0[0]
        s0, s1 = (a0[0], a1[0]) if eixo == "x" else (a0[1], a1[1])
        tre = [s for s in ao if s0 - TOL <= s <= s1 + TOL]
        topo = topo_de_calculo(e, p)
        alt = [z for z in gz if p.z_base - TOL <= z <= topo + TOL]

        def ponto(s, z, fixo=fixo, eixo=eixo):
            return no(s, fixo, z) if eixo == "x" else no(fixo, s, z)

        for i in range(len(tre) - 1):
            for j in range(len(alt) - 1):
                # ordem a0→a1 em baixo e depois em cima: e1 = d, e2 = +z, e3 = d × z = −n
                q = (ponto(tre[i], alt[j]), ponto(tre[i + 1], alt[j]), ponto(tre[i + 1], alt[j + 1]),
                     ponto(tre[i], alt[j + 1]))
                sup.elementos.append(len(m.cascas))
                m.cascas.append(q)
                m.superficie.append(k_sup)
                m.lado.append((lados[0][0], lados[1][0]))
                m.laje_lado.append((lados[0][1], lados[1][1]))
                sc = (tre[i] + tre[i + 1]) / 2                # o nível de cada lado no centro da casca; o do meio
                c = (sc, fixo) if eixo == "x" else (fixo, sc)  # da parede onde essa amostra cai fora da água
                niv, cel = [], []
                for j, sg in ((0, -1.0), (1, 1.0)):
                    q = (c[0] + sg * n[0] * off, c[1] + sg * n[1] * off)
                    v = e.nivel_em(q)
                    niv.append(None if lados[j][0] != "piscina" else (nivel_meio[j] if v is None else v))
                    cel.append(None if lados[j][0] != "piscina" else e.celula_perto(q))
                m.nivel_lado.append(tuple(niv))
                m.celula_lado.append(tuple(cel))
    for t in e.tampas:                                   # depois das paredes: os índices das outras não mudam
        sup = Superficie(t.nome, "tampa", (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), "superior", t.espessura)
        m.superficies.append(sup)
        for i in range(len(gx) - 1):
            for j in range(len(gy) - 1):
                if not dentro(((gx[i] + gx[i + 1]) / 2, (gy[j] + gy[j + 1]) / 2), t.contorno):
                    continue
                sup.elementos.append(len(m.cascas))
                m.cascas.append((no(gx[i], gy[j], t.z_media), no(gx[i + 1], gy[j], t.z_media),
                                 no(gx[i + 1], gy[j + 1], t.z_media), no(gx[i], gy[j + 1], t.z_media)))
                m.superficie.append(len(m.superficies) - 1)
                m.lado.append(("", "tampa"))
                m.laje_lado.append((-1, -1))
                m.nivel_lado.append((None, None))
                m.celula_lado.append((None, None))
    m.nos_base = sorted(base)
    if e.elevada:
        nos_laje = sorted({i for k, q in enumerate(m.cascas) if m.superficies[m.superficie[k]].tipo == "laje"
                           for i in q})
        for i in nos_laje:
            x, y, _z = m.nos[i]
            nomes = tuple(a.nome for a in e.apoios if _sobre_apoio(a, (x, y)))
            if nomes:
                m.nos_apoio.append((i, nomes))
        if not m.nos_apoio:
            raise PiscinaInvalida("piscina elevada sem viga ou pilar sob o fundo (D-834)")
    return m


def _sobre_apoio(a: ApoioCalc, p: Ponto) -> bool:
    """O nó está no eixo da viga (entre as pontas) ou no centro do pilar."""
    if a.tipo != "viga":
        return math.dist(a.pontos[0], p) < 1e-4
    (xa, ya), (xb, yb) = a.pontos
    if abs(xa - xb) < TOL:
        return abs(p[0] - xa) < 1e-4 and min(ya, yb) - 1e-4 <= p[1] <= max(ya, yb) + 1e-4
    return abs(p[1] - ya) < 1e-4 and min(xa, xb) - 1e-4 <= p[0] <= max(xa, xb) + 1e-4


# ------------------------------------------------------------------------------------------------- ações


def _u(solo: SoloCalc, z: float) -> float:
    if solo.nivel_agua is None:
        return 0.0
    return GAMA_AGUA * max(0.0, solo.nivel_agua - z)


def tensao_efetiva(solo: SoloCalc, z_topo: float, z: float, com_na: bool) -> float:
    """σ'v (kPa) do solo sem a sobrecarga, de z_topo até z: γ acima do NA e γsub = γsat − γw abaixo dele (Das, 2011,
    seção 9.2)."""
    if z >= z_topo:
        return 0.0
    if not com_na or solo.nivel_agua is None or solo.nivel_agua <= z:
        return solo.gama * (z_topo - z)
    zna = min(solo.nivel_agua, z_topo)
    return solo.gama * (z_topo - zna) + (solo.gama_sat - GAMA_AGUA) * (zna - z)


def pressao_lado(e: EntradaPiscina, caso: str, lado: str, laje: int, z: float, cheia_acima: bool,
                 zw: float | None = None) -> float:
    """Pressão (kPa, empurrando a parede para o outro lado) de um lado da parede na cota z.
    `cheia_acima`: o elemento está acima da superfície média da laje daquele lado. `zw`: o nível d'água daquele lado
    (a bacia dele, D-832); None = `e.nivel_agua`."""
    s = e.solo
    if lado == "piscina":
        if laje < 0:
            return 0.0
        if cheia_acima:
            zw = e.nivel_agua if zw is None else zw
            return GAMA_AGUA * max(0.0, zw - z) if caso == "AGUA" else 0.0
        zt = e.lajes[laje].z_media                          # aterro sob laje elevada (D-815)
    elif lado == "exterior":
        zt = s.cota_terreno
    else:
        return 0.0
    if z >= zt:
        return 0.0
    if caso == "SOLO":
        return s.k0 * tensao_efetiva(s, zt, z, False)
    if caso == "SOLO_NA":
        return s.k0 * tensao_efetiva(s, zt, z, True)
    if caso == "AGUA_EXT":
        return _u(s, z)
    if caso == "Q" and lado == "exterior":
        return s.k0 * s.sobrecarga
    return 0.0


def _pressao_na_tampa(e: EntradaPiscina, t: TampaCalc, caso: str) -> float:
    """kPa, > 0 para cima. O terreno acima da tampa pesa sobre ela; a sobrecarga do terreno só no que passar da
    sobrecarga de utilização da tampa, para não somar as duas (D-2682)."""
    s = e.solo
    if caso == "SC":
        return -t.sobrecarga
    if caso == "Q":
        return -max(0.0, s.sobrecarga - t.sobrecarga) if not e.elevada and s.cota_terreno >= t.z_topo - TOL else 0.0
    coberta = not e.elevada and s.cota_terreno > t.z_topo + TOL
    if not coberta:
        return 0.0
    if caso in ("SOLO", "SOLO_NA"):
        return -tensao_efetiva(s, s.cota_terreno, t.z_topo, caso == "SOLO_NA")
    if caso == "AGUA_EXT":
        return -_u(s, t.z_topo)
    return 0.0


def _cascas_do_caso(e: EntradaPiscina, m: Malha, caso: str) -> list[cs.Casca]:
    E = e.e_concreto
    nu_c = NU_CONCRETO if e.fator_torcao >= 1.0 else 0.0     # grelha: sem o efeito de Poisson (D-2689)
    s = e.solo
    celula = None                                            # AGUA_k: só a água da célula k (RS.1)
    if caso.startswith("AGUA_") and caso != "AGUA_EXT":
        celula, caso = int(caso[5:]) - 1, "AGUA"
    kh = s.kv if s.kh is None else s.kh
    out = []
    for k, q in enumerate(m.cascas):
        sup = m.superficies[m.superficie[k]]
        t = sup.espessura
        kv_el = kh_el = 0.0
        pres = [0.0] * 4
        carga = (0.0, 0.0, -e.gama_concreto * t) if caso == "PP" else (0.0, 0.0, 0.0)
        if sup.tipo == "laje":
            laje = e.lajes[m.superficie[k]]
            if laje.apoiada_no_solo and not e.elevada:
                kv_el, kh_el = s.kv, kh
            regiao = m.lado[k][1]
            p = 0.0                                          # +Z: para cima
            if regiao == "piscina" and caso == "SC":
                p -= e.sobrecarga_fundo
            if regiao == "piscina" and caso == "AGUA" and celula in (None, m.celula_lado[k][1]):
                zw = m.nivel_lado[k][1] if k < len(m.nivel_lado) and m.nivel_lado[k][1] is not None else e.nivel_agua
                p -= GAMA_AGUA * max(0.0, zw - laje.z_topo)
            if regiao == "exterior":                         # aba sob o aterro
                if caso == "SOLO":
                    p -= tensao_efetiva(s, s.cota_terreno, laje.z_topo, False)
                elif caso == "SOLO_NA":
                    p -= tensao_efetiva(s, s.cota_terreno, laje.z_topo, True)
                elif caso == "Q":
                    p -= s.sobrecarga if laje.z_topo < s.cota_terreno else 0.0
                elif caso == "AGUA_EXT":
                    p -= _u(s, laje.z_topo)
            if caso == "AGUA_EXT":
                p += _u(s, laje.z_fundo)                     # subpressão
            if caso == "PP" and e.cargas_area:
                centro = tuple(np.mean([m.nos[i][:2] for i in q], axis=0))
                p -= sum(qa for pol, qa in e.cargas_area if dentro(centro, pol))
            pres = [p] * 4
        elif sup.tipo == "tampa":
            pres = [_pressao_na_tampa(e, e.tampas[m.superficie[k] - len(e.lajes) - len(e.paredes)], caso)] * 4
        else:
            lm, lp = m.lado[k]
            jm, jp = m.laje_lado[k]
            zwm, zwp = m.nivel_lado[k] if k < len(m.nivel_lado) else (None, None)
            zc = sum(m.nos[i][2] for i in q) / 4
            for i, no_ in enumerate(q):
                z = m.nos[no_][2]
                acima_m = jm >= 0 and zc > e.lajes[jm].z_media
                acima_p = jp >= 0 and zc > e.lajes[jp].z_media
                p_mais = (pressao_lado(e, caso, lm, jm, z, acima_m, zwm)
                          - pressao_lado(e, caso, lp, jp, z, acima_p, zwp)) if celula is None else (
                    (pressao_lado(e, caso, lm, jm, z, acima_m, zwm) if m.celula_lado[k][0] == celula else 0.0)
                    - (pressao_lado(e, caso, lp, jp, z, acima_p, zwp) if m.celula_lado[k][1] == celula else 0.0))
                pres[i] = p_mais                             # na direção +n; e3 = −n (ordem dos nós)
            pres = [-p for p in pres]
        out.append(cs.Casca(q, E, nu_c, t, pressao=tuple(pres), carga=carga, kh=kh_el, kv=kv_el,
                            f_torcao=e.fator_torcao))
    return out


# ------------------------------------------------------------------------------------------------- solução


@dataclass
class ResultadoCaso:
    elementos: np.ndarray        # n_cascas × 8 (GRANDEZAS), eixos de projeto
    w: np.ndarray                # deslocamento vertical dos nós (m)
    solo: np.ndarray             # n_cascas: tensão no solo no centro (kPa, compressão > 0)
    resultante: tuple[float, float, float]   # soma das cargas aplicadas (kN), conferência de equilíbrio
    # piscina elevada (D-834): reação (Rx, Ry, Rz, kN, Rz > 0 para cima) em cada nó de `Malha.nos_apoio`
    reacoes: np.ndarray = field(default_factory=lambda: np.zeros((0, 3)))


@dataclass
class Combinacao:
    nome: str
    tipo: str                    # "ELU", "ELS-CAR", "ELS-FREQ"
    fatores: dict[str, float]


@dataclass
class ResultadoPiscina:
    entrada: EntradaPiscina
    malha: Malha
    casos: dict[str, ResultadoCaso]
    combinacoes: list[Combinacao]

    def combinar(self, comb: Combinacao) -> ResultadoCaso:
        el = sum(f * self.casos[c].elementos for c, f in comb.fatores.items())
        w = sum(f * self.casos[c].w for c, f in comb.fatores.items())
        so = sum(f * self.casos[c].solo for c, f in comb.fatores.items())
        r = tuple(sum(f * self.casos[c].resultante[i] for c, f in comb.fatores.items()) for i in range(3))
        re = sum(f * self.casos[c].reacoes for c, f in comb.fatores.items())
        return ResultadoCaso(el, w, so, r, re)

    def reacoes_por_apoio(self, comb: Combinacao) -> dict[str, float]:
        """Piscina elevada (D-834): a reação vertical de cada viga ou pilar (kN, > 0 = a piscina empurra o apoio para
        baixo). O nó no cruzamento de duas vigas divide a reação em partes iguais."""
        re = self.combinar(comb).reacoes
        out = {a.nome: 0.0 for a in self.entrada.apoios}
        for (_no, nomes), r in zip(self.malha.nos_apoio, re):
            for nome in nomes:
                out[nome] += float(r[2]) / len(nomes)
        return out

    def tensoes_no_solo(self, comb: Combinacao) -> dict[int, float]:
        """σ (kPa, compressão > 0) nos nós das lajes apoiadas: σ = −kv·w."""
        w = self.combinar(comb).w
        return {k: -self.entrada.solo.kv * float(w[k]) for k in self.malha.nos_base}

    def tracoes_no_solo(self, tipo: str = "ELS-CAR") -> list[tuple[str, int, float]]:
        """(combinação, nó, σ) com tração no solo (σ < 0) nas combinações do tipo: a mola é bilateral (D-816) e a
        tela e a Central apontam esses pontos."""
        out = []
        for c in self.combinacoes:
            if c.tipo != tipo:
                continue
            out += [(c.nome, k, s) for k, s in self.tensoes_no_solo(c).items() if s < -1e-9]
        return out

    def envoltoria(self, tipo: str = "ELU") -> dict[str, np.ndarray]:
        """Máximo e mínimo de cada grandeza por elemento, nas combinações do tipo."""
        arr = [self.combinar(c).elementos for c in self.combinacoes if c.tipo == tipo]
        pilha = np.stack(arr)
        return {"max": pilha.max(axis=0), "min": pilha.min(axis=0)}


def nome_das_cheias(cheias: tuple[int, ...], n: int) -> str:
    """O nome do estado das células: «Cheia», «Vazia», «Célula 1 cheia», «Células 1 e 3 cheias»."""
    if not cheias:
        return "Vazia"
    if len(cheias) == n:
        return "Cheia"
    nomes = [str(c + 1) for c in cheias]
    return f"Célula {nomes[0]} cheia" if len(nomes) == 1 else f"Células {', '.join(nomes[:-1])} e {nomes[-1]} cheias"


def _estados_das_celulas(n: int) -> list[tuple[int, ...]]:
    """Todos os subconjuntos de células cheias até 4 células; acima disso, nenhuma, todas, uma só, todas menos uma e as
    alternadas (os estados de maior momento nas divisórias), para o número de combinações não explodir."""
    todas = tuple(range(n))
    if n <= 4:
        return [c for k in range(n, -1, -1) for c in itertools.combinations(todas, k)]
    est = [todas, (), *((k,) for k in todas), *(tuple(j for j in todas if j != k) for k in todas), todas[::2], todas[1::2]]
    return list(dict.fromkeys(est))


def _combinacoes_do_reservatorio(e: EntradaPiscina) -> list[Combinacao]:
    """D-2681: cada estado das células (cheia ou vazia) com o solo em volta. Suspenso: sem solo. Os demais: sem reaterro
    (ensaio de estanqueidade), com solo, com solo e sobrecarga e, havendo lençol, com solo, lençol e sobrecarga; a vazia
    com lençol entra também com o peso próprio favorável e sem a sobrecarga de utilização (subpressão)."""
    f = e.fatores
    sc = {"SC": (f.gama_q, 1, f.psi1_q)}
    q = {"Q": (f.gama_q, 1, f.psi1_q)}
    solo = {"SOLO": (f.gama_empuxo, 1, 1)}
    pp = {"PP": (f.gama_g, 1, 1)}
    if e.elevada:
        meios = [("", {})]
    else:
        meios = [(" sem reaterro", {}), (" com solo", solo), (" com solo e sobrecarga", {**solo, **q})]
        if e.solo.nivel_agua is not None:
            na = {"SOLO_NA": (f.gama_empuxo, 1, 1), "AGUA_EXT": (f.gama_na, 1, 1)}
            meios.append((" com solo, lençol e sobrecarga", {**na, **q}))
    n = e.n_celulas
    base = []
    for cheias in _estados_das_celulas(n):
        agua = {("AGUA" if n == 1 else f"AGUA_{c + 1}"): (f.gama_agua, 1, 1) for c in cheias}
        if len(cheias) == n:
            agua = {"AGUA": (f.gama_agua, 1, 1)}
        for sufixo, meio in meios:
            base.append((nome_das_cheias(cheias, n) + sufixo, {**pp, **sc, **agua, **meio}))
    out = [Combinacao(nome, "ELU", {c: v[0] for c, v in fat.items()}) for nome, fat in base]
    if not e.elevada and e.solo.nivel_agua is not None:
        out.append(Combinacao("Vazia com lençol, PP favorável", "ELU",
                              {"PP": f.gama_g_fav, "SOLO_NA": f.gama_empuxo, "AGUA_EXT": f.gama_na}))
    for nome, fat in base:
        out.append(Combinacao(nome, "ELS-CAR", {c: v[1] for c, v in fat.items()}))
        out.append(Combinacao(nome, "ELS-FREQ", {c: v[2] for c, v in fat.items()}))
    return out


def combinacoes(e: EntradaPiscina) -> list[Combinacao]:
    if e.reservatorio:
        return _combinacoes_do_reservatorio(e)
    f = e.fatores
    com_na = e.solo.nivel_agua is not None and not e.elevada
    if e.elevada:                                       # sem solo (D-834): vazia e cheia
        base = [("Vazia", {"PP": (f.gama_g, 1, 1)}),
                ("Cheia", {"PP": (f.gama_g, 1, 1), "AGUA": (f.gama_agua, 1, 1)})]
        out = [Combinacao(nome, "ELU", {c: v[0] for c, v in fat.items()}) for nome, fat in base]
        for nome, fat in base:
            out.append(Combinacao(nome, "ELS-CAR", {c: v[1] for c, v in fat.items()}))
            out.append(Combinacao(nome, "ELS-FREQ", {c: v[2] for c, v in fat.items()}))
        return out
    base = [
        ("Vazia, solo seco", {"PP": (f.gama_g, 1, 1), "SOLO": (f.gama_empuxo, 1, 1), "Q": (f.gama_q, 1, f.psi1_q)}),
        ("Cheia sem reaterro", {"PP": (f.gama_g, 1, 1), "AGUA": (f.gama_agua, 1, 1)}),
        ("Cheia com solo", {"PP": (f.gama_g, 1, 1), "AGUA": (f.gama_agua, 1, 1), "SOLO": (f.gama_empuxo, 1, 1),
                            "Q": (f.gama_q, 1, f.psi1_q)}),
    ]
    if com_na:
        na = {"SOLO_NA": (f.gama_empuxo, 1, 1), "AGUA_EXT": (f.gama_na, 1, 1), "Q": (f.gama_q, 1, f.psi1_q)}
        base.insert(1, ("Vazia com NA", {"PP": (f.gama_g, 1, 1), **na}))
        base.insert(2, ("Vazia com NA, PP favorável", {"PP": (f.gama_g_fav, 1, 1), **na}))
    out = []
    for nome, fat in base:
        out.append(Combinacao(nome, "ELU", {c: v[0] for c, v in fat.items()}))
    for nome, fat in base:
        if "favorável" in nome:
            continue
        out.append(Combinacao(nome, "ELS-CAR", {c: v[1] for c, v in fat.items()}))
        out.append(Combinacao(nome, "ELS-FREQ", {c: v[2] for c, v in fat.items()}))
    return out


def _projetar(r: dict, sup: Superficie) -> list[float]:
    eix = np.array(r["eixos"]).reshape(3, 3)
    sinal = 1.0 if float(eix[2] @ np.array(sup.normal)) > 0 else -1.0    # m > 0 traciona a face +e3
    a, b = np.array(sup.direcao_a), np.array(sup.direcao_b)
    la, lb = eix[:2] @ a, eix[:2] @ b
    M = np.array([[r["mx"], r["mxy"]], [r["mxy"], r["my"]]])
    N = np.array([[r["nx"], r["nxy"]], [r["nxy"], r["ny"]]])
    Q = np.array([r["qx"], r["qy"]])
    return [sinal * la @ M @ la, sinal * lb @ M @ lb, sinal * la @ M @ lb,
            la @ N @ la, lb @ N @ lb, la @ N @ lb, Q @ la, Q @ lb]


def _resultante(cascas: list[cs.Casca], nos) -> tuple[float, float, float]:
    tot = np.zeros(3)
    for c in cascas:
        x = np.array([nos[i] for i in c.nos])
        r = cs.eixos(x)
        area = 0.5 * np.linalg.norm(np.cross(x[2] - x[0], x[3] - x[1]))
        tot += (np.mean(c.pressao) * r[2] + np.array(c.carga)) * area
    return tuple(float(v) for v in tot)


def _resultado(m: Malha, cascas, locais, u: np.ndarray, k_apoio=0.0) -> ResultadoCaso:
    res = [c.esforcos(c.t @ u[c.gl]) for c in locais]
    el = np.array([_projetar(r, m.superficies[m.superficie[k]]) for k, r in enumerate(res)])
    w = u[2::6].copy()
    solo = np.array([r["solo_z"] for r in res])
    k_dir = np.broadcast_to(np.asarray(k_apoio, dtype=float), (len(m.nos_apoio), 3))
    reacoes = np.array([[-k_dir[n, j] * u[6 * i + j] for j in range(3)]
                        for n, (i, _n) in enumerate(m.nos_apoio)]).reshape(-1, 3)
    return ResultadoCaso(el, w, solo, _resultante(cascas, m.nos), reacoes)


K_APOIO_RELATIVA = 1e6   # mola do apoio da piscina elevada: 10⁶ × o maior termo da diagonal (apoio rígido, D-834)


def _direcoes_dos_apoios(e: EntradaPiscina, m: Malha) -> np.ndarray:
    """1 nas direções travadas de cada nó de apoio. Piscina elevada: as três (D-834). Reservatório suspenso: só a
    vertical, e na horizontal o mínimo isostático (ux e uy do primeiro nó e a translação que impede o giro no nó mais
    afastado), para o apoio não tirar a tração do fundo e das paredes (D-2683)."""
    d = np.ones((len(m.nos_apoio), 3))
    if not e.reservatorio:
        return d
    d[:, :2] = 0.0
    p = np.array([m.nos[i][:2] for i, _n in m.nos_apoio])
    d[0, :2] = 1.0
    afast = p - p[0]
    k = int(np.argmax(np.hypot(afast[:, 0], afast[:, 1])))
    d[k, 1 if abs(afast[k, 0]) >= abs(afast[k, 1]) else 0] = 1.0
    return d


def resolver_casos(e: EntradaPiscina, m: Malha, casos) -> dict[str, ResultadoCaso]:
    """Todos os casos com uma montagem e uma fatoração só: a rigidez (cascas e Winkler) é a mesma em todos e só o
    vetor de cargas muda (`casca._Local.forcas`). Sem apoios rígidos: o solo elástico tira o movimento de corpo
    rígido; GL sem rigidez (θz fora de encontro) recebe a mola mínima do drilling e a solução é conferida pelo
    resíduo, como no `nucleo` (ADR-0009, seção C)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.linalg import splu

    por_caso = {c: _cascas_do_caso(e, m, c) for c in casos}
    locais = [cs._Local(c, m.nos) for c in por_caso[casos[0]]]
    n = 6 * len(m.nos)
    lin, col, val = [], [], []
    for c in locais:
        kg = c.t.T @ c.k @ c.t
        lin.append(np.repeat(c.gl, 24))
        col.append(np.tile(c.gl, 24))
        val.append(kg.ravel())
    K = coo_matrix((np.concatenate(val), (np.concatenate(lin), np.concatenate(col))), shape=(n, n)).tocsc()
    diag = K.diagonal()
    k_apoio = 0.0
    if m.nos_apoio:
        # piscina elevada (D-834): o fundo apoiado (articulado) nos eixos das vigas e nos pilares, ux = uy = uz = 0
        # por penalidade (Bathe, 2014, 3.4); a reação é −k·u no apoio
        from scipy.sparse import diags
        k_apoio = K_APOIO_RELATIVA * float(diag.max()) * _direcoes_dos_apoios(e, m)
        extra = np.zeros(n)
        for (i, _nomes), k3 in zip(m.nos_apoio, k_apoio):
            extra[6 * i:6 * i + 3] = k3
        K = (K + diags(extra)).tocsc()
        diag = K.diagonal()
    if np.any(diag <= 0.0):
        raise PiscinaInvalida("modelo sem rigidez em algum grau de liberdade (parede solta?)")
    fator = splu(K, permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=0.0, options={"SymmetricMode": True})
    out = {}
    for caso, cascas in por_caso.items():
        F = np.zeros(n)
        for c, cc in zip(locais, cascas):
            np.add.at(F, c.gl, c.t.T @ c.forcas(cc.pressao, cc.carga))
        u = fator.solve(F)
        if np.linalg.norm(K @ u - F) > 1e-6 * max(1.0, np.linalg.norm(F)):
            raise PiscinaInvalida("solução sem equilíbrio (mecanismo no modelo da piscina)")
        out[caso] = _resultado(m, cascas, locais, u, k_apoio)
    return out


def resolver_caso(e: EntradaPiscina, m: Malha, caso: str) -> ResultadoCaso:
    """Um caso pelo `nucleo.resolver` (conferência do caminho rápido de `resolver_casos`)."""
    cascas = _cascas_do_caso(e, m, caso)
    res = nu.resolver(nu.Problema(m.nos, [], cascas=cascas))
    el = np.array([_projetar(r, m.superficies[m.superficie[k]]) for k, r in enumerate(res.cascas)])
    w = np.array([d[2] for d in res.deslocamentos])
    solo = np.array([r["solo_z"] for r in res.cascas])
    return ResultadoCaso(el, w, solo, _resultante(cascas, m.nos))


def analisar(e: EntradaPiscina) -> ResultadoPiscina:
    m = montar_malha(e)
    if e.elevada:                                       # sem solo em volta nem embaixo (D-834)
        casos = ["PP", "AGUA"]
    else:
        casos = [c for c in CASOS if e.solo.nivel_agua is not None or c not in ("SOLO_NA", "AGUA_EXT")]
    if e.reservatorio:
        casos.append("SC")
        if e.n_celulas > 1:
            casos += [f"AGUA_{k + 1}" for k in range(e.n_celulas)]
    return ResultadoPiscina(e, m, resolver_casos(e, m, casos), combinacoes(e))


# ------------------------------------------------------------------------------------------------- flutuação


@dataclass
class Flutuacao:
    peso_estrutura: float      # kN
    peso_solo_abas: float      # kN (efetivo, abaixo do NA com γsub)
    subpressao: float          # kN (resultante para cima da água do lençol)
    fs: float                  # (peso) / subpressão; inf sem NA
    fs_minimo: float
    atende: bool


def _topo_da_laje_no_pe(e: EntradaPiscina, p: ParedeCalc) -> float:
    """Face superior da laje em que a parede nasce (a mais espessa dos dois lados, na cota da base da parede)."""
    meio = ((p.p0[0] + p.p1[0]) / 2, (p.p0[1] + p.p1[1]) / 2)
    d = np.array([p.p1[0] - p.p0[0], p.p1[1] - p.p0[1]])
    d /= np.linalg.norm(d)
    off = p.espessura / 2 + AFASTAMENTO_LADO
    topo = p.z_base
    for sinal in (-1, 1):
        k = _laje_em(e, (meio[0] - sinal * d[1] * off, meio[1] + sinal * d[0] * off))
        if k >= 0 and abs(e.lajes[k].z_media - p.z_base) <= TOL:
            topo = max(topo, e.lajes[k].z_topo)
    return topo


def flutuacao(e: EntradaPiscina, m: Malha | None = None, fs_minimo: float = 1.2) -> Flutuacao:
    """Piscina vazia com o NA máximo (D-813): FS = (peso do concreto + solo sobre as abas)/subpressão ≥ fs_minimo.
    Atrito lateral do solo nas paredes desprezado (a favor da segurança)."""
    m = m or montar_malha(e)
    s = e.solo
    peso = solo = sub = 0.0
    for k, q in enumerate(m.cascas):
        x = np.array([m.nos[i] for i in q])
        area = 0.5 * np.linalg.norm(np.cross(x[2] - x[0], x[3] - x[1]))
        sup = m.superficies[m.superficie[k]]
        if sup.tipo == "parede":                       # só acima da face superior da laje de apoio (sem sobrepor)
            z0, z1 = min(v[2] for v in x), max(v[2] for v in x)
            topo = _topo_da_laje_no_pe(e, e.paredes[m.superficie[k] - len(e.lajes)])
            area *= max(0.0, z1 - max(z0, topo)) / (z1 - z0)
        if sup.tipo == "tampa":                        # só entre as faces das paredes (o resto já é da parede)
            t = e.tampas[m.superficie[k] - len(e.lajes) - len(e.paredes)]
            centro = tuple(x[:, :2].mean(axis=0))
            if s.cota_terreno > t.z_topo + TOL:
                solo += tensao_efetiva(s, s.cota_terreno, t.z_topo, True) * area
                sub -= _u(s, t.z_topo) * area
            if sob_parede(e, centro) or any(abs(centro[0] - ax) < lx / 2 and abs(centro[1] - ay) < ly / 2
                                            for ax, ay, lx, ly in t.aberturas):
                continue
        peso += e.gama_concreto * sup.espessura * area
        if sup.tipo == "laje":
            laje = e.lajes[m.superficie[k]]
            centro = tuple(x[:, :2].mean(axis=0))
            peso += sum(qa for pol, qa in e.cargas_area if dentro(centro, pol)) * area   # enchimentos e escadas
            if m.lado[k][1] == "exterior":
                solo += tensao_efetiva(s, s.cota_terreno, laje.z_topo, True) * area
                sub -= _u(s, laje.z_topo) * area
            sub += _u(s, laje.z_fundo) * area
    fs = math.inf if sub <= TOL else (peso + solo) / sub
    return Flutuacao(peso, solo, sub, fs, fs_minimo, fs >= fs_minimo)
