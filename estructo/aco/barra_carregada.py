"""Barra de aço de um vão com cargas (MET.5): esforços, flecha e verificação pela NBR 8800:2024. Núcleo da calculadora
«Perfil metálico»; sem Qt.

Eixos da seção: y no plano da alma (cargas de cima para baixo positivas), x no plano das mesas. A carga gravitacional
decompõe-se pela inclinação da seção (terça em telhado); o vento é perpendicular à mesa de cima. Força axial positiva
comprime. Unidades: m, kN, MPa; momento positivo traciona a mesa de baixo.

Os esforços são os da viga elástica de Euler-Bernoulli, por elementos cúbicos (exatos nos nós, com carga distribuída e
concentrada). Como a barra é prismática, eles não dependem do perfil: resolve-se uma vez e testa-se cada perfil.
"""
from __future__ import annotations

import itertools
import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from functools import lru_cache

import numpy as np

from estructo.aco import barras as ba
from estructo.aco import monossimetricas as mono
from estructo.aco.materiais import Aco, E
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import SecaoAco, secao, secao_2l
from estructo.modelo import perfis_metalicos as pf

BIAPOIADA, ENGASTE_APOIO, BIENGASTADA, BALANCO = "Biapoiada", "Engastada e apoiada", "Biengastada", "Balanço"
ESQUEMAS = (BIAPOIADA, ENGASTE_APOIO, BIENGASTADA, BALANCO)
K_FLAMBAGEM = {BIAPOIADA: 1.0, ENGASTE_APOIO: 0.80, BIENGASTADA: 0.65, BALANCO: 2.10}       # valores de projeto (NBR 8800:2008, E.1)
DUPLA_CANTONEIRA = "Dupla cantoneira em T"
FAMILIAS = (pf.W_HP, *pf.SOLDADO.values(), pf.U_LAMINADO, DUPLA_CANTONEIRA, pf.TUBO_RETANGULAR, pf.TUBO_CIRCULAR)
# Tabela B.1: uso e denominador do vão (no balanço vale o dobro do comprimento)
USOS = (("Viga de piso", 350.0), ("Viga ou terça de cobertura", 250.0), ("Travessa ou pilar de fechamento", 250.0),
        ("Viga que suporta pilar", 500.0))
QUASE_PERMANENTE, FREQUENTE, RARA = "Quase permanente", "Frequente", "Rara"
SERVICO = (RARA, FREQUENTE, QUASE_PERMANENTE)
PSI = (("Cobertura, depósito, garagem", (0.8, 0.7, 0.6)), ("Comercial, escritório, industrial", (0.7, 0.6, 0.4)),
       ("Residencial", (0.5, 0.4, 0.3)))                                          # Tabela 2
PSI_VENTO = (0.6, 0.3, 0.0)
ESBELTEZ_COMPRESSAO, ESBELTEZ_TRACAO = 200.0, 300.0                               # 5.3.7 e 5.2.8
ESBELTEZ_COMPONENTE = 300.0                 # 5.2.8.2: um dos perfis entre duas ligações, na tração
LIGACOES_MAXIMAS = 60
DIVISOES = 48
TOL = 1e-9


@dataclass(frozen=True)
class Carga:
    """Uma ação característica: distribuída, distribuída no plano das mesas (kN/m), concentrada e axial (kN)."""
    q: float = 0.0
    qx: float = 0.0
    p: float = 0.0
    n: float = 0.0

    @property
    def nula(self) -> bool:
        return not (self.q or self.qx or self.p or self.n)


@dataclass(frozen=True)
class DadosBarra:
    nome: str = "B1"
    perfil: str = "W 360 × 39,0"
    aco: str = "ASTM A572 Gr. 50"
    esquema: str = BIAPOIADA
    vao: float = 6.0
    inclinacao: float = 0.0                 # graus entre a alma e a vertical
    travamentos: int = 1                    # contenções laterais intermediárias, igualmente espaçadas
    mesa_contida: bool = False              # laje ou telha segura a mesa de cima ao longo do vão
    posicao_p: float = 3.0                  # da carga concentrada, a partir do apoio esquerdo (m)
    permanente: Carga = Carga(q=8.0)
    variavel: Carga = Carga(q=10.0)
    vento: Carga = Carga()
    peso_proprio: bool = True
    gama_pp: float = 1.25                   # Tabela 1, combinações normais
    gama_g: float = 1.50
    gama_q: float = 1.50
    gama_v: float = 1.40
    psi: tuple[float, float, float] = PSI[0][1]
    psi_vento: tuple[float, float, float] = PSI_VENTO
    servico: str = RARA
    limite_flecha: float = 350.0            # vão/limite
    contraflecha: float = 0.0               # m
    area_liquida: float = 1.0               # Ae/Ag nas ligações, para a tração
    kx: float | None = None                 # None: pelo esquema
    ky: float | None = None                 # None: 1,0 entre travamentos; sem travamento, pelo esquema
    afastamento: float = 0.008              # entre as duas cantoneiras: a espessura da chapa de ligação (m)
    ligacoes: int | None = None             # ligações intermediárias da dupla cantoneira; None: o menor número que atende
    aperto_normal: bool = False             # ligações intermediárias com parafusos sem protensão

    def validar(self) -> None:
        if self.vao <= 0:
            raise ValueError("o vão tem de ser maior que zero")
        if self.esquema not in ESQUEMAS:
            raise ValueError(f"apoios desconhecidos: {self.esquema}")
        if self.travamentos < 0:
            raise ValueError("o número de travamentos não pode ser negativo")
        if not 0 <= self.posicao_p <= self.vao and any(c.p for c in (self.permanente, self.variavel, self.vento)):
            raise ValueError("a carga concentrada está fora do vão")
        if not 0 < self.area_liquida <= 1:
            raise ValueError("a relação entre a área líquida efetiva e a bruta fica entre 0 e 1")
        if self.afastamento < 0:
            raise ValueError("o afastamento entre as cantoneiras não pode ser negativo")
        if self.ligacoes is not None and self.ligacoes < 0:
            raise ValueError("o número de ligações intermediárias não pode ser negativo")

    @property
    def lb(self) -> float:
        return self.vao / (self.travamentos + 1)

    @property
    def comprimentos_de_flambagem(self) -> tuple[float, float]:
        """KL nos planos da alma (eixo x) e das mesas (eixo y)."""
        k = K_FLAMBAGEM[self.esquema]
        ky = self.ky if self.ky is not None else (k if not self.travamentos else k if self.esquema == BALANCO else 1.0)
        return (self.kx if self.kx is not None else k) * self.vao, ky * self.lb


# --- esforços -----------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Diagrama:
    """Resposta a uma carga unitária com EI = 1: pontos aos pares por elemento (o esforço salta nas concentradas)."""
    x: np.ndarray
    m: np.ndarray
    v: np.ndarray
    w: np.ndarray                           # deslocamento·EI, para baixo positivo


def _malha(vao: float, pontos: Iterable[float]) -> np.ndarray:
    marcas = sorted({round(p, 9) for p in (0.0, vao, *pontos) if -TOL <= p <= vao + TOL})
    passo = vao / DIVISOES
    nos = [np.linspace(a, b, max(1, math.ceil((b - a) / passo - 1e-6)) + 1)[:-1] for a, b in itertools.pairwise(marcas)]
    return np.concatenate([*nos, [vao]])


def resolver(vao: float, esquema: str, contidos: tuple[float, ...], posicao_p: float, malha: np.ndarray, q: float, p: float) -> Diagrama:
    """Viga elástica com `q` em todo o vão e `p` em `posicao_p`; `contidos` são apoios simples intermediários."""
    n = len(malha)
    k, f = np.zeros((2 * n, 2 * n)), np.zeros(2 * n)
    elementos = []
    for i in range(n - 1):
        h = malha[i + 1] - malha[i]
        ke = np.array([[12, 6 * h, -12, 6 * h], [6 * h, 4 * h * h, -6 * h, 2 * h * h],
                       [-12, -6 * h, 12, -6 * h], [6 * h, 2 * h * h, -6 * h, 4 * h * h]]) / h ** 3
        fe = q * h * np.array([1 / 2, h / 12, 1 / 2, -h / 12])
        g = slice(2 * i, 2 * i + 4)
        k[g, g] += ke
        f[g] += fe
        elementos.append((g, ke, fe))
    f[2 * int(np.argmin(np.abs(malha - posicao_p)))] += p
    presos = {0} | ({1} if esquema != BIAPOIADA else set())
    if esquema != BALANCO:
        presos.add(2 * n - 2)
    if esquema == BIENGASTADA:
        presos.add(2 * n - 1)
    presos |= {2 * int(np.argmin(np.abs(malha - c))) for c in contidos}
    livres = [i for i in range(2 * n) if i not in presos]
    u = np.zeros(2 * n)
    u[livres] = np.linalg.solve(k[np.ix_(livres, livres)], f[livres])
    x, m, v, w = [], [], [], []
    for i, (g, ke, fe) in enumerate(elementos):
        r = ke @ u[g] - fe
        x += [malha[i], malha[i + 1]]
        v += [-r[0], r[2]]
        m += [r[1], -r[3]]
        w += [u[2 * i], u[2 * i + 2]]
    return Diagrama(*(np.array(a) for a in (x, m, v, w)))


@dataclass(frozen=True)
class _Base:
    """Respostas unitárias da geometria: q e P no plano da alma (y) e no das mesas (x)."""
    x: np.ndarray
    qy: Diagrama
    py: Diagrama
    qx: Diagrama
    px: Diagrama


@lru_cache(maxsize=16)
def _base(vao: float, esquema: str, travamentos: int, posicao_p: float) -> _Base:
    lb = vao / (travamentos + 1)
    contidos = tuple(lb * i for i in range(1, travamentos + 1))
    quartos = [lb * (i + k / 4) for i in range(travamentos + 1) for k in range(4)]
    malha = _malha(vao, (*quartos, posicao_p))
    d = [resolver(vao, esquema, c, posicao_p, malha, q, p) for c in ((), contidos) for q, p in ((1.0, 0.0), (0.0, 1.0))]
    return _Base(d[0].x, *d)


@dataclass(frozen=True)
class Esforcos:
    """Diagramas de uma ação ou de uma combinação. `wy`, `wx`: flecha·EI."""
    x: np.ndarray
    mx: np.ndarray
    vy: np.ndarray
    wy: np.ndarray
    my: np.ndarray
    vx: np.ndarray
    wx: np.ndarray
    n: float

    def __add__(self, o: Esforcos) -> Esforcos:
        return Esforcos(self.x, self.mx + o.mx, self.vy + o.vy, self.wy + o.wy, self.my + o.my, self.vx + o.vx,
                        self.wx + o.wx, self.n + o.n)

    def __mul__(self, k: float) -> Esforcos:
        return Esforcos(self.x, *(k * a for a in (self.mx, self.vy, self.wy, self.my, self.vx, self.wx)), k * self.n)


def _esforcos(b: _Base, c: Carga, inclinacao: float) -> Esforcos:
    s, k = math.sin(math.radians(inclinacao)), math.cos(math.radians(inclinacao))
    qy, py, qx, px = c.q * k, c.p * k, c.q * s + c.qx, c.p * s
    return Esforcos(b.x, *(qy * a + py * o for a, o in ((b.qy.m, b.py.m), (b.qy.v, b.py.v), (b.qy.w, b.py.w))),
                    *(qx * a + px * o for a, o in ((b.qx.m, b.px.m), (b.qx.v, b.px.v), (b.qx.w, b.px.w))), c.n)


PP, G, Q, V = "PP", "G", "Q", "V"


def combinacoes_ultimas(d: DadosBarra) -> list[dict[str, float]]:
    """Combinações normais (4.8.7.2), com a permanente desfavorável e a favorável."""
    saida: list[dict[str, float]] = []
    variaveis: list[dict[str, float]] = [{}]
    if not d.variavel.nula:
        variaveis.append({Q: d.gama_q})
    if not d.vento.nula:
        variaveis.append({V: d.gama_v})
    if len(variaveis) == 3:
        variaveis += [{Q: d.gama_q, V: d.psi_vento[0] * d.gama_v}, {V: d.gama_v, Q: d.psi[0] * d.gama_q}]
    for gpp, gg in ((d.gama_pp, d.gama_g), (1.0, 1.0)):
        permanente = ({PP: gpp} if d.peso_proprio else {}) | ({} if d.permanente.nula else {G: gg})
        saida += [c for v in variaveis if (c := permanente | v) and c not in saida]
    return saida


def combinacoes_de_servico(d: DadosBarra) -> list[dict[str, float]]:
    """4.8.7.3 no tipo escolhido, sempre com a permanente sozinha."""
    permanente = ({PP: 1.0} if d.peso_proprio else {}) | ({} if d.permanente.nula else {G: 1.0})
    principal, demais = {RARA: (None, 1), FREQUENTE: (1, 2), QUASE_PERMANENTE: (2, 2)}[d.servico]
    psi = {Q: d.psi, V: d.psi_vento}
    ativas = [a for a, c in ((Q, d.variavel), (V, d.vento)) if not c.nula]
    saida = [permanente] if permanente else []
    for a in ativas:
        base = permanente | {a: 1.0 if principal is None else psi[a][principal]}
        saida += [base, base | {o: psi[o][demais] for o in ativas if o != a}]
    return [c for i, c in enumerate(saida) if c not in saida[:i]]


def texto_da_combinacao(c: dict[str, float]) -> str:
    def n(v: float) -> str:
        return f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",")
    return " + ".join(a if abs(v - 1) < TOL else f"{n(v)}·{a}" for a, v in c.items() if v)


# --- verificação --------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Verificacao:
    nome: str
    solicitante: float
    resistente: float
    unidade: str                            # "kN", "kN·m", "mm" ou ""
    aproveitamento: float
    combinacao: str
    modo: str = ""                          # estado-limite que governa
    x: float | None = None                  # onde ocorre (m)
    item: str = ""
    passos: tuple[ba.Passo, ...] = field(default=(), repr=False)

    @property
    def ok(self) -> bool:
        return self.aproveitamento <= 1.0 + 1e-6


@dataclass(frozen=True)
class ResultadoBarra:
    dados: DadosBarra
    secao: SecaoAco
    aco: Aco
    verificacoes: tuple[Verificacao, ...]   # da mais à menos solicitada
    ultimas: tuple[tuple[str, Esforcos], ...] = field(repr=False)
    servico: tuple[tuple[str, Esforcos], ...] = field(repr=False)
    reacoes: tuple[tuple[str, tuple[float, float, float, float]], ...]       # ação, (RE, RD em kN; ME, MD em kN·m)
    avisos: tuple[str, ...]
    ligacoes: int | None = None             # intermediárias, na dupla cantoneira com força axial

    @property
    def ok(self) -> bool:
        return all(v.ok for v in self.verificacoes)

    @property
    def critica(self) -> Verificacao:
        return self.verificacoes[0]

    @property
    def peso(self) -> float:
        """Massa da barra (kg)."""
        return massa(self.secao) * self.dados.vao


def massa(s: SecaoAco) -> float:
    """kg/m publicada no catálogo; na dupla cantoneira, sem as chapas intermediárias."""
    return perfil(s.nome).massa


# --- catálogo da calculadora ----------------------------------------------------------------------------------------
@lru_cache(maxsize=1)
def catalogo() -> dict[str, pf.Perfil]:
    """O catálogo mais as duplas cantoneiras, com as medidas e a massa do conjunto (sem o afastamento)."""
    duplas = [replace(p, nome=f"2{p.nome}", familia=DUPLA_CANTONEIRA, forma="2L", b=2 * p.b, massa=2 * p.massa, area=2 * p.area)
              for p in pf.catalogo().values() if p.familia == pf.CANTONEIRA]
    return pf.catalogo() | {p.nome: p for p in duplas}


def perfil(nome: str) -> pf.Perfil:
    p = catalogo().get(nome)
    return p if p is not None else pf.perfil(nome)


@lru_cache(maxsize=512)
def secao_da_barra(nome: str, afastamento: float = 0.0) -> SecaoAco:
    p = perfil(nome)
    if p.forma != "2L":
        return secao(nome)
    return replace(secao_2l(p.h / 1000, p.b / 2000, p.tf / 1000, afastamento, p.area / 2e4), nome=nome)


def ligacoes_intermediarias(d: DadosBarra, s: SecaoAco, comprimida: bool) -> int:
    """O número pedido ou o menor que atende: na compressão, duas e ℓ/rmín até 3/4 da esbeltez da barra (5.3.6.1); na
    tração, ℓ/rmín até 300 (5.2.8.2)."""
    if d.ligacoes is not None:
        return d.ligacoes
    klx, kly = d.comprimentos_de_flambagem
    limite = min(0.75 * max(klx / s.rx, kly / s.ry), ESBELTEZ_COMPONENTE) if comprimida else ESBELTEZ_COMPONENTE
    return min(max(math.ceil(d.vao / (limite * s.rmin_componente) - 1 - 1e-9), 2 if comprimida else 0), LIGACOES_MAXIMAS)


GRAVIDADE = 9.80665e-3                      # kN/kg


@dataclass(frozen=True)
class _Montagem:
    """O que não depende do perfil, com o peso próprio à parte (por kN/m)."""
    base: _Base
    acoes: dict[str, Esforcos]
    ultimas: list[dict[str, float]]
    servico: list[dict[str, float]]


def _montar(d: DadosBarra) -> _Montagem:
    d.validar()
    b = _base(d.vao, d.esquema, d.travamentos, min(d.posicao_p, d.vao))
    # o vento é perpendicular à mesa: não se decompõe
    acoes = {PP: _esforcos(b, Carga(q=1.0), d.inclinacao), G: _esforcos(b, d.permanente, d.inclinacao),
             Q: _esforcos(b, d.variavel, d.inclinacao), V: _esforcos(b, d.vento, 0.0)}
    m = _Montagem(b, acoes, combinacoes_ultimas(d), combinacoes_de_servico(d))
    if not m.ultimas:
        raise ValueError("informe pelo menos uma carga")
    return m


def _somar(m: _Montagem, c: dict[str, float], pp: float) -> Esforcos:
    partes = [m.acoes[a] * (v * (pp if a == PP else 1.0)) for a, v in c.items()]
    total = partes[0]
    for p in partes[1:]:
        total = total + p
    return total


def _no_trecho(e: Esforcos, a: float, b: float) -> np.ndarray:
    """Pontos do trecho; no travamento cada lado fica com o seu elemento."""
    meio = (e.x[0::2] + e.x[1::2]) / 2
    return np.repeat((meio > a) & (meio < b), 2)


def _cb(d: DadosBarra, e: Esforcos, a: float, b: float) -> float:
    if d.esquema == BALANCO:                                                      # 5.4.2.3-b
        return 1.0
    dentro = _no_trecho(e, a, b)
    x, m = e.x[dentro], e.mx[dentro]
    ma, mb, mc = (float(np.interp(a + k * (b - a) / 4, x, m)) for k in (1, 2, 3))
    return ba.fator_cb(float(np.abs(m).max()), ma, mb, mc)


class _Pior:
    """Guarda a verificação de maior aproveitamento de cada nome, na ordem em que aparecem."""

    def __init__(self) -> None:
        self.itens: dict[str, Verificacao] = {}

    def __call__(self, v: Verificacao) -> None:
        atual = self.itens.get(v.nome)
        if atual is None or v.aproveitamento > atual.aproveitamento:
            self.itens[v.nome] = v


def _forca(pior: _Pior, nome: str, e: Esforcos, valores: np.ndarray, r: ba.Resistencia, unidade: str, combo: str, item: str) -> None:
    i = int(np.abs(valores).argmax())
    sd = abs(float(valores[i]))
    if sd > 1e-6:
        pior(Verificacao(nome, sd, r.rd, unidade, sd / r.rd, combo, r.modo, float(e.x[i]), item, r.passos))


MX, MY, VY, VX = "Flexão no plano da alma (Mx)", "Flexão no plano das mesas (My)", "Cortante na alma", "Cortante nas mesas"


def _verificar(d: DadosBarra, s: SecaoAco, aco: Aco, m: _Montagem) -> ResultadoBarra:
    pp = massa(s) * GRAVIDADE
    klx, kly = d.comprimentos_de_flambagem
    pior = _Pior()
    trechos = [(d.lb * i, d.lb * (i + 1)) for i in range(d.travamentos + 1)]
    ultimas = [(texto_da_combinacao(c), _somar(m, c, pp)) for c in m.ultimas]
    comprime, traciona = any(e.n > 1e-6 for _, e in ultimas), any(e.n < -1e-6 for _, e in ultimas)
    ligacoes = ligacoes_intermediarias(d, s, comprime) if s.forma == "2L" and (comprime or traciona) else None
    if not comprime:
        n_c = None
    elif s.forma == "2L":
        n_c = mono.compressao_composta(s, aco, klx, kly, d.vao / (ligacoes + 1), None, d.aperto_normal, ligacoes)
    else:
        n_c = ba.compressao(s, aco, klx, kly)
    n_t = ba.tracao(s, aco, d.area_liquida * s.area) if traciona else None
    tem_my = any(np.abs(e.my).max() > 1e-6 for _, e in ultimas)
    r_my = ba.flexao_y(s, aco) if tem_my else None
    r_vy, r_vx = ba.cortante_y(s, aco), ba.cortante_x(s, aco) if tem_my else None
    k1 = K_FLAMBAGEM[BALANCO] if d.esquema == BALANCO else 1.0                     # C.2.2: comprimento real; no balanço, KL
    nex, ney = (math.pi ** 2 * E * i / (k1 * comp) ** 2 * 1e3 for i, comp in ((s.ix, d.vao), (s.iy, d.lb)))
    contida = ba.flexao_x(s, aco, 0.0) if d.mesa_contida else None
    um_eixo = s.forma == "2L"                                                     # a resistência muda com o sinal do momento
    for combo, e in ultimas:
        n = e.n
        n_rd = 1.0
        b1x = b1y = 1.0
        if n > 1e-6:
            n_rd = n_c.rd
            pior(Verificacao("Compressão", n, n_rd, "kN", n / n_rd, combo, n_c.modo, None, "5.3", n_c.passos))
            if n >= min(nex, ney):
                pior(Verificacao("Axial com flexão", n, min(nex, ney), "kN", math.inf, combo, "Flambagem elástica da barra", None, "C.2.2"))
                continue
            b1x, b1y = ba.amplificacao_b1(n, nex), ba.amplificacao_b1(n, ney)
        elif n < -1e-6:
            n_rd = n_t.rd
            pior(Verificacao("Tração", -n, n_rd, "kN", -n / n_rd, combo, n_t.modo, None, "5.2", n_t.passos))
        _forca(pior, VY, e, e.vy, r_vy, "kN", combo, "5.4.3")
        if tem_my:
            _forca(pior, MY, e, b1y * e.my, r_my, "kN·m", combo, "5.4.2 e Anexo D")
            _forca(pior, VX, e, e.vx, r_vx, "kN", combo, "5.4.3")
        for a, b in trechos:
            dentro = _no_trecho(e, a, b)
            mx = np.where(dentro, b1x * e.mx, 0.0)
            if np.abs(mx).max() <= 1e-6 and not tem_my:
                continue
            cb = _cb(d, e, a, b)
            if contida is None and not um_eixo:
                lados = ((mx, ba.flexao_x(s, aco, b - a, cb)),)
            else:
                lados = ((np.maximum(mx, 0), contida or ba.flexao_x(s, aco, b - a, cb)),
                         (np.minimum(mx, 0), ba.flexao_x(s, aco, b - a, cb, comprime_em_cima=False)))
            for valores, r in lados:
                _forca(pior, MX, e, valores, r, "kN·m", combo, "5.4.2 e Anexo D")
                if abs(n) <= 1e-6 and not tem_my:
                    continue
                razao = np.abs(valores) / r.rd + (np.abs(b1y * e.my) / r_my.rd if tem_my else 0.0) * dentro
                i = int(razao.argmax())
                total = ba.interacao(n, n_rd, float(razao[i]), 1.0)
                pior(Verificacao("Axial com flexão" if abs(n) > 1e-6 else "Flexão nos dois planos", total, 1.0, "", total, combo,
                                 "", float(e.x[i]), "5.5.1.2",
                                 (ba.Passo("Nsd/Nrd", abs(n) / n_rd, "", "5.5.1.2"), ba.Passo("Mx,sd/Mx,rd", abs(float(valores[i])) / r.rd),
                                  ba.Passo("My,sd/My,rd", abs(b1y * float(e.my[i])) / r_my.rd if tem_my else 0.0),
                                  ba.Passo("B1x", b1x, "", "C.2.2"), ba.Passo("B1y", b1y, "", "C.2.2"))))
    if comprime or traciona:
        limite = ESBELTEZ_COMPRESSAO if comprime else ESBELTEZ_TRACAO
        lx, ly = (klx / s.rx, kly / s.ry) if comprime else (d.vao / s.rx, d.lb / s.ry)
        pior(Verificacao("Esbeltez", max(lx, ly), limite, "", max(lx, ly) / limite, "—", f"eixo {'x' if lx >= ly else 'y'}", None,
                         "5.3.7" if comprime else "5.2.8", (ba.Passo("λx", lx), ba.Passo("λy", ly))))
    if ligacoes is not None and traciona:
        entre = d.vao / (ligacoes + 1)
        lam = entre / s.rmin_componente
        pior(Verificacao("Esbeltez entre ligações", lam, ESBELTEZ_COMPONENTE, "", lam / ESBELTEZ_COMPONENTE, "—", "uma cantoneira", None, "5.2.8.2",
                         (ba.Passo("ℓ", entre, "m"), ba.Passo("rmín", s.rmin_componente * 100, "cm"))))
    servico = [(texto_da_combinacao(c), _somar(m, c, pp)) for c in m.servico]
    permanentes = _somar(m, {a: v for a, v in m.servico[0].items() if a in (PP, G)}, pp) if any(a in (PP, G) for a in m.servico[0]) \
        else servico[0][1] * 0.0
    _flechas(pior, d, s, servico, permanentes)
    reacoes = tuple((nome, _reacoes(m.acoes[a] * (pp if a == PP else 1.0), d.esquema)) for a, nome, tem in (
        (PP, "Peso próprio", d.peso_proprio), (G, "Permanente", not d.permanente.nula), (Q, "Variável", not d.variavel.nula),
        (V, "Vento", not d.vento.nula)) if tem)
    return ResultadoBarra(d, s, aco, tuple(sorted(pior.itens.values(), key=lambda v: -v.aproveitamento)), tuple(ultimas), tuple(servico), reacoes,
                          tuple(_avisos(d, s, tem_my, ligacoes)), ligacoes)


def _flechas(pior: _Pior, d: DadosBarra, s: SecaoAco, servico: list[tuple[str, Esforcos]], permanentes: Esforcos) -> None:
    dobro = 2.0 if d.esquema == BALANCO else 1.0                                  # Tabela B.1, nota a
    for combo, e in servico:
        for nome, w, w0, inercia, vao in (("Flecha", e.wy, permanentes.wy, s.ix, d.vao * dobro),
                                          ("Flecha lateral", e.wx, permanentes.wx, s.iy, d.lb * (dobro if not d.travamentos else 1.0))):
            i = int(np.abs(w).argmax())
            flecha = float(w[i]) / (E * inercia * 1e3)
            if nome == "Flecha" and flecha > 0 and d.contraflecha:                 # B.3.2: até a flecha da permanente
                flecha -= min(d.contraflecha, max(float(w0[i]) / (E * inercia * 1e3), 0.0))
            if abs(flecha) > 1e-7:
                limite = vao / d.limite_flecha
                pior(Verificacao(nome, abs(flecha) * 1e3, limite * 1e3, "mm", abs(flecha) / limite, combo,
                                 f"vão/{vao / abs(flecha):.0f}, limite vão/{d.limite_flecha:.0f}", float(e.x[i]), "Tabela B.1"))


def _reacoes(e: Esforcos, esquema: str) -> tuple[float, float, float, float]:
    if esquema == BALANCO:                                                        # a carga na ponta livre não é reação
        return float(e.vy[0]), 0.0, float(e.mx[0]), 0.0
    return float(e.vy[0]), -float(e.vy[-1]), float(e.mx[0]), float(e.mx[-1])


def _avisos(d: DadosBarra, s: SecaoAco, tem_my: bool, ligacoes: int | None = None) -> list[str]:
    a = []
    if ligacoes is not None:
        cada = f"{d.vao / (ligacoes + 1):.2f}".replace(".", ",")
        onde = f"com {ligacoes} ligaç{'ão intermediária' if ligacoes == 1 else 'ões intermediárias'}, a cada {cada} m" if ligacoes else \
            "sem ligações intermediárias"
        a.append(f"Dupla cantoneira {onde}. Nas pontas, as duas são ligadas com solda ou parafusos protendidos (5.3.6.2). A força axial "
                 "foi considerada no centroide do conjunto.")
    if s.forma == "U":
        a.append("Perfil U: a carga foi considerada no centro de cisalhamento. Se ela passa pela alma ou pela mesa, a torção não está incluída.")
    if not d.mesa_contida and s.forma in ("I", "U"):
        a.append("Flambagem lateral com a carga na meia altura da seção. Carga solta sobre a mesa de cima, sem travar a barra, é mais "
                 "desfavorável (5.4.2.3).")
    if d.travamentos and tem_my:
        a.append("Os travamentos laterais também servem de apoio à flexão no plano das mesas.")
    if d.permanente.p or d.variavel.p or d.vento.p:
        a.append("A alma sob a carga concentrada e nos apoios (5.7) não está verificada.")
    if s.soldado:
        a.append("A solda entre a mesa e a alma não está verificada.")
    return a


def calcular(d: DadosBarra) -> ResultadoBarra:
    return _verificar(d, secao_da_barra(d.perfil, d.afastamento), buscar_aco(d.aco), _montar(d))


def perfis_da_familia(familia: str) -> list[pf.Perfil]:
    return [p for p in catalogo().values() if p.familia == familia]


def mais_leve(d: DadosBarra, familias: Iterable[str], altura_maxima: float | None = None, aproveitamento: float = 1.0,
              cancelar: Callable[[], bool] | None = None) -> ResultadoBarra | None:
    """O primeiro perfil que atende, do mais leve ao mais pesado das famílias; None se nenhum atende."""
    m, aco, familias = _montar(d), buscar_aco(d.aco), set(familias)
    for p in sorted((p for p in catalogo().values() if p.familia in familias), key=lambda p: (p.massa, p.h)):
        if cancelar is not None and cancelar():
            return None
        if altura_maxima is not None and p.h / 1000 > altura_maxima + TOL:
            continue
        try:
            r = _verificar(replace(d, perfil=p.nome), secao_da_barra(p.nome, d.afastamento), aco, m)
        except ba.NaoPrevisto:
            continue
        if r.critica.aproveitamento <= aproveitamento + 1e-6:
            return r
    return None
