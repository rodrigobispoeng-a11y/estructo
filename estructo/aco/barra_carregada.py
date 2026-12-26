"""Barra de aço de um vão com cargas (MET.5): esforços, flecha e verificação pela NBR 8800:2024 e, nos perfis formados a
frio, pela NBR 14762:2010 (MET.9), com a terça sob telha e as linhas de corrente. Núcleo da calculadora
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
from estructo.aco import dobrados as do
from estructo.aco import monossimetricas as mono
from estructo.aco import perfis_dobrados as pd
from estructo.aco.materiais import GAMA_A1, GAMA_A2, MASSA_ESPECIFICA, Aco, E
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import SecaoAco, secao, secao_2l
from estructo.modelo import perfis_metalicos as pf

BIAPOIADA, ENGASTE_APOIO, BIENGASTADA, BALANCO = "Biapoiada", "Engastada e apoiada", "Biengastada", "Balanço"
CONTINUA = "Contínua com transpasse"        # terça de vários vãos: `aco.terca_continua`
ESQUEMAS = (BIAPOIADA, ENGASTE_APOIO, BIENGASTADA, BALANCO, CONTINUA)
K_FLAMBAGEM = {BIAPOIADA: 1.0, ENGASTE_APOIO: 0.80, BIENGASTADA: 0.65, BALANCO: 2.10}       # valores de projeto (NBR 8800:2008, E.1)
DUPLA_CANTONEIRA = "Dupla cantoneira em T"
CAIXAO_U, CAIXAO_UE = "Caixão de dois U dobrados", "Caixão de dois Ue dobrados"
FAMILIAS = (pf.W_HP, *pf.SOLDADO.values(), pf.U_LAMINADO, DUPLA_CANTONEIRA, pf.TUBO_RETANGULAR, pf.TUBO_CIRCULAR, pf.U_DOBRADO,
            pf.UE_DOBRADO, CAIXAO_U, CAIXAO_UE)
SOB_MEDIDA = "Dobrado sob medida"           # qualquer U, Ue, Z, Ze, cartola, cantoneira ou caixão, pela designação
ACO_DA_CORRENTE = "ASTM A36"
ACO_DO_TUBO = "NBR 8261 C circular"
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
    succao_na_telha: bool = False           # dobrados: sucção pelo Anexo F, com a telha parafusada na mesa de cima
    apoio: float = 0.0                      # comprimento da mesa apoiada (m); zero: presa pela alma, sem esmagamento
    apoio_p: float = 0.0                    # comprimento em que P assenta na mesa (m); zero: ligada na alma
    corrente_tercas: int = 0                # terças que a linha de corrente mais carregada segura; zero: não verifica
    corrente_diametro: float = 0.0125       # m
    espacamento_tercas: float = 0.0         # na água (m), para a corrente inclinada da cumeeira; zero: não verifica
    escora: str = ""                        # cantoneira ou tubo circular do catálogo entre as duas últimas terças; vazio: não verifica
    ky: float | None = None                 # None: 1,0 entre travamentos; sem travamento, pelo esquema
    afastamento: float = 0.008              # entre as duas cantoneiras: a espessura da chapa de ligação (m)
    ligacoes: int | None = None             # ligações intermediárias da dupla cantoneira; None: o menor número que atende
    aperto_normal: bool = False             # ligações intermediárias com parafusos sem protensão
    solda_continua: bool = False            # do caixão de dois perfis dobrados; False: cordões intermitentes
    espacamento_solda: float = 0.0          # entre os cordões intermitentes (m); zero: o maior que atende
    por_uma_aba: bool = False               # cantoneira dobrada comprimida ligada nas pontas só pela aba vertical
    # terça contínua: `vao` é o dos vãos internos; com dois vãos não há extremo diferente
    numero_vaos: int = 3
    vao_extremo: float | None = None        # None: igual aos internos
    espessura_extremo: float | None = None  # do perfil dos vãos extremos (m), com as outras medidas iguais; None: a mesma
    transpasses: tuple[float, float, float] = (0.0, 0.0, 0.0)  # 1º apoio interno para o vão extremo e para o interno; demais, de cada lado (m)
    rigidez_transpasse: float = 1.0         # fração da soma das inércias dos dois perfis
    alternar: bool = True                   # carga variável também em vãos alternados
    inflexao_trava: bool = False            # o ponto de inflexão conta como travamento da mesa de baixo
    parafuso_diametro: float = 0.0          # dos parafusos na alma, nas pontas do transpasse e nos suportes (m); zero: não verifica
    parafuso_classe: str = "ASTM A307"
    parafusos_ponta: int = 2                # em cada ponta do transpasse, numa linha vertical
    parafusos_suporte: int = 2              # em cada apoio, numa linha vertical
    parafuso_entre: float = 0.0             # entre centros, na vertical (m); zero: 80 mm ou o que couber na alma
    parafuso_borda: float = 0.04            # do centro à ponta do perfil (m)
    carga_cumeeira: float = 1.0             # fração das cargas das outras terças que cai na da cumeeira

    def validar(self) -> None:
        if self.vao <= 0:
            raise ValueError("o vão tem de ser maior que zero")
        if self.esquema not in ESQUEMAS:
            raise ValueError(f"apoios desconhecidos: {self.esquema}")
        if self.travamentos < 0:
            raise ValueError("o número de travamentos não pode ser negativo")
        if not 0 <= self.posicao_p <= self.vao and any(c.p for c in (self.permanente, self.variavel, self.vento)):
            raise ValueError("a carga concentrada está fora do vão")
        if self.corrente_tercas and self.corrente_diametro <= 0:
            raise ValueError("informe o diâmetro da linha de corrente")
        if self.espacamento_tercas < 0:
            raise ValueError("o espaçamento das terças não pode ser negativo")
        if not 0 < self.carga_cumeeira <= 1:
            raise ValueError("a carga da terça da cumeeira fica entre 0 e 100 % da carga das outras")
        if self.escora and perfil(self.escora).forma not in ("L", "TC"):
            raise ValueError("a escora é de cantoneira ou de tubo circular")
        if not 0 < self.area_liquida <= 1:
            raise ValueError("a relação entre a área líquida efetiva e a bruta fica entre 0 e 1")
        if self.afastamento < 0:
            raise ValueError("o afastamento entre as cantoneiras não pode ser negativo")
        if self.espacamento_solda < 0:
            raise ValueError("o espaçamento da solda não pode ser negativo")
        if self.ligacoes is not None and self.ligacoes < 0:
            raise ValueError("o número de ligações intermediárias não pode ser negativo")
        if self.esquema == CONTINUA:
            if self.numero_vaos < 2:
                raise ValueError("a terça contínua tem pelo menos dois vãos")
            if self.vao_extremo is not None and self.vao_extremo <= 0:
                raise ValueError("o vão extremo tem de ser maior que zero")
            if self.espessura_extremo is not None and self.espessura_extremo <= 0:
                raise ValueError("a espessura nos vãos extremos tem de ser maior que zero")
            if min(self.transpasses) < 0:
                raise ValueError("o transpasse não pode ser negativo")
            if self.parafuso_diametro and min(self.parafusos_ponta, self.parafusos_suporte) < 1:
                raise ValueError("falta o número de parafusos no transpasse ou no suporte")
            if not 0.25 <= self.rigidez_transpasse <= 1:
                raise ValueError("a rigidez no transpasse fica entre 25 % e 100 % da soma dos dois perfis")

    @property
    def comprimento(self) -> float:
        """De ponta a ponta: o vão ou, na contínua, a soma deles."""
        if self.esquema != CONTINUA:
            return self.vao
        return 2 * ((self.vao_extremo or self.vao) if self.numero_vaos > 2 else self.vao) + (self.numero_vaos - 2) * self.vao

    @property
    def lb(self) -> float:
        return self.vao / (self.travamentos + 1)

    @property
    def comprimentos_de_flambagem(self) -> tuple[float, float]:
        """KL nos planos da alma (eixo x) e das mesas (eixo y); na contínua, os de um vão interno, rotulado nos apoios."""
        k = K_FLAMBAGEM.get(self.esquema, 1.0)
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
    reacoes: tuple[tuple[str, tuple[float, ...]], ...]       # ação, (RE, RD em kN; ME, MD em kN·m) ou, na contínua, a de cada apoio
    avisos: tuple[str, ...]
    ligacoes: int | None = None             # intermediárias, na dupla cantoneira com força axial
    peso_da_linha: float | None = None      # kg, na contínua, com os transpasses

    @property
    def ok(self) -> bool:
        return all(v.ok for v in self.verificacoes)

    @property
    def critica(self) -> Verificacao:
        return self.verificacoes[0]

    @property
    def peso(self) -> float:
        """Massa da barra (kg)."""
        if self.peso_da_linha is not None:
            return self.peso_da_linha
        return massa(self.secao) * self.dados.vao


def massa(s: SecaoAco) -> float:
    """kg/m publicada no catálogo; na dupla cantoneira, sem as chapas intermediárias; no dobrado sob medida, a da área."""
    return s.area * MASSA_ESPECIFICA if isinstance(s, do.SecaoDobrada) else perfil(s.nome).massa


# --- catálogo da calculadora ----------------------------------------------------------------------------------------
@lru_cache(maxsize=1)
def catalogo() -> dict[str, pf.Perfil]:
    """O catálogo mais as duplas cantoneiras e os caixões, com as medidas e a massa do conjunto (sem o afastamento)."""
    duplas = [replace(p, nome=f"2{p.nome}", familia=DUPLA_CANTONEIRA, forma="2L", b=2 * p.b, massa=2 * p.massa, area=2 * p.area)
              for p in pf.catalogo().values() if p.familia == pf.CANTONEIRA]
    caixoes = [replace(p, nome=f"2{p.nome}", familia=familia, forma=f"2{p.forma}", b=2 * p.b, massa=2 * p.massa, area=0.0)
               for p in pf.catalogo().values() for familia in [{pf.U_DOBRADO: CAIXAO_U, pf.UE_DOBRADO: CAIXAO_UE}.get(p.familia)] if familia]
    return pf.catalogo() | {p.nome: p for p in (*duplas, *caixoes)}


def perfil(nome: str) -> pf.Perfil:
    p = catalogo().get(nome)
    return p if p is not None else pf.perfil(nome)


@lru_cache(maxsize=512)
def secao_da_barra(nome: str, afastamento: float = 0.0, solda_continua: bool = False) -> SecaoAco:
    """Do catálogo da calculadora ou, fora dele, dobrada pela designação."""
    p = catalogo().get(nome)
    if p is None or p.forma in do.CAIXAS:
        return do.pela_designacao(nome, solda_continua)
    if p.forma != "2L":
        return secao(nome)
    return replace(secao_2l(p.h / 1000, p.b / 2000, p.tf / 1000, afastamento, p.area / 2e4), nome=nome)


def espacamento_da_solda(d: DadosBarra, s: SecaoAco, comprimida: bool, tracionada: bool) -> float:
    """Maior distância (m) entre os cordões do caixão: um sexto do vão (9.8.6); na compressão, cada perfil com até metade da esbeltez do
    conjunto (9.7.5); na tração, até 300 (9.6.3)."""
    klx, kly = d.comprimentos_de_flambagem
    limites = [d.vao / 6]
    if comprimida:
        limites.append(0.5 * max(klx / s.rx, kly / s.ry) * s.rmin_componente)
    if tracionada:
        limites.append(ESBELTEZ_COMPONENTE * s.rmin_componente)
    return min(limites)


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


# item da NBR 8800:2024 → item da NBR 14762:2010
_ITEM_DOBRADO = {"5.3": "9.7", "5.2": "9.6", "5.4.3": "9.8.3", "5.4.2 e Anexo D": "9.8.2", "5.5.1.2": "9.9", "5.3.7": "9.7.4", "5.2.8": "9.6.3",
                 "C.2.2": "8800, C.2.2", "Tabela B.1": "8800, Tabela B.1"}


def _sob_telha(d: DadosBarra, s: SecaoAco, aco: Aco) -> tuple[ba.Resistencia | None, str]:
    """Resistência à sucção pelo Anexo F da NBR 14762, ou o motivo de não valer."""
    if not d.succao_na_telha:
        return None, ""
    if d.esquema != BIAPOIADA:                                                    # F.4
        return None, "o Anexo F só foi aplicado na terça biapoiada"
    try:
        return do.flexao_sob_telha(s, aco, d.vao), ""
    except ba.NaoPrevisto as motivo:
        return None, str(motivo)


def _so_dos_dobrados(pior: _Pior, d: DadosBarra, s: SecaoAco, aco: Aco, e: Esforcos, combo: str, r_vy: ba.Resistencia,
                     b1x: float, p: float) -> None:
    """Momento com cortante na mesma seção (9.8.4) e esmagamento da alma (Anexo D)."""
    m0 = {k: dict(do.flexao_x(s, aco, 0.0, sinal=k).modos)["Início de escoamento da seção efetiva"] for k in (1.0, -1.0)}
    a, b = b1x * np.abs(e.mx) / np.where(e.mx >= 0, m0[1.0], m0[-1.0]), np.abs(e.vy) / r_vy.rd
    i = int((a ** 2 + b ** 2).argmax())
    total = do.momento_e_cortante(a[i], 1.0, b[i], 1.0)
    if min(a[i], b[i]) > 1e-3:
        pior(Verificacao("Flexão com cortante", total, 1.0, "", total, combo, "", float(e.x[i]), "9.8.4",
                         (ba.Passo("Msd/M0,rd", float(a[i])), ba.Passo("Vsd/Vrd", float(b[i])))))
    apoios = [(0.0, float(e.vy[0]))] + ([] if d.esquema == BALANCO else [(d.vao, -float(e.vy[-1]))])
    perto = {x: p > 1e-6 and abs(d.posicao_p - x) <= 1.5 * s.h for x, _ in apoios}            # força oposta à reação: duas mesas
    forcas = [("Alma no apoio", d.apoio, f + (p if abs(d.posicao_p - x) < 1e-6 else 0.0), x, False, perto[x]) for x, f in apoios]
    longe_da_ponta = min(d.posicao_p, d.vao - d.posicao_p) > 1.5 * s.h
    forcas.append(("Alma sob a carga concentrada", d.apoio_p, p, d.posicao_p, longe_da_ponta, any(perto.values())))
    for nome, comprimento, f, x, interna, duas in forcas:
        if f > 1e-6 and comprimento:                                              # só a força que comprime a alma
            casos = [do.forca_concentrada(s, aco, comprimento, interna, k) for k in {False, duas}]
            r = min(casos, key=lambda c: c.rd)
            pior(Verificacao(nome, f, r.rd, "kN", f / r.rd, combo, r.modo, x, "Anexo D", r.passos))


def _concentrada(d: DadosBarra, c: dict[str, float]) -> tuple[float, float]:
    """P da combinação no plano da alma e no das mesas (kN)."""
    gravidade, vento = d.permanente.p * c.get(G, 0.0) + d.variavel.p * c.get(Q, 0.0), d.vento.p * c.get(V, 0.0)
    k = math.radians(d.inclinacao)
    return gravidade * math.cos(k) + vento, gravidade * math.sin(k)


def forca_na_corrente(d: DadosBarra, e: Esforcos, p: float = 0.0) -> float:
    """Reação lateral (kN) de uma terça na linha de corrente mais carregada. `p`: concentrada lateral, que não passa pelo cortante
    quando cai sobre o travamento."""
    maior = 0.0
    for i in range(1, d.travamentos + 1):
        k = np.flatnonzero(np.abs(e.x - d.lb * i) < 1e-6)
        maior = max(maior, abs(float(e.vx[k[-1]] - e.vx[k[0]]) + (p if abs(d.posicao_p - d.lb * i) < 1e-6 else 0.0)))
    return maior


def _painel_da_cumeeira(d: DadosBarra) -> tuple[float, float]:
    """(entre terças, da linha de corrente ao pórtico), em m, na água do telhado; na contínua, o maior trecho."""
    vao = max(d.vao, d.vao_extremo or 0.0) if d.esquema == CONTINUA and d.numero_vaos > 2 else d.vao
    return d.espacamento_tercas, vao / (d.travamentos + 1)


def forcas_na_cumeeira(d: DadosBarra, por_terca: float) -> tuple[float, float]:
    """(tração na corrente inclinada, compressão na escora), em kN. As diagonais saem da penúltima terça, na linha de corrente, e sobem até a da
    cumeeira junto do pórtico: duas por nó com uma linha no vão, uma com duas. O nó recebe as terças de baixo, a dele e a da cumeeira,
    que desce pela escora."""
    altura, base = _painel_da_cumeeira(d)
    no = por_terca * (d.corrente_tercas + 2)
    return no / (2 if d.travamentos == 1 else 1) * math.hypot(altura, base) / altura, por_terca


def verificar_corrente(pior: _Pior, d: DadosBarra, por_terca: float, combo: str) -> None:
    """Linha de corrente, corrente inclinada e escora da cumeeira. As barras redondas são rosqueadas e tracionadas (NBR 8800, 5.2.7); a reta
    soma as reações das terças abaixo dela."""
    if not d.corrente_tercas or por_terca <= 1e-6:
        return
    aco, area = buscar_aco(ACO_DA_CORRENTE), math.pi * d.corrente_diametro ** 2 / 4
    modos = (("Escoamento da barra", area * aco.fy / GAMA_A1 * 1e3), ("Ruptura da rosca", 0.75 * area * aco.fu / GAMA_A2 * 1e3))
    modo, rd = min(modos, key=lambda m: m[1])

    def barra(nome: str, f: float, *passos: ba.Passo) -> None:
        pior(Verificacao(nome, f, rd, "kN", f / rd, combo, modo, None, "8800, 5.2.7",
                         (ba.Passo("Força por terça", por_terca, "kN"), *passos, ba.Passo("Ag", area * 1e4, "cm²"))))
    barra("Linha de corrente", por_terca * d.corrente_tercas, ba.Passo("Terças", d.corrente_tercas))
    if not d.espacamento_tercas or d.travamentos > 2 or d.esquema == BALANCO:
        return
    altura, base = _painel_da_cumeeira(d)
    inclinada, na_escora = forcas_na_cumeeira(d, por_terca)
    passos = [ba.Passo("Terças no nó", d.corrente_tercas + 2), ba.Passo("Diagonais no nó", 2 if d.travamentos == 1 else 1),
              ba.Passo("Ângulo com a terça", math.degrees(math.atan2(altura, base)), "°"),
              ba.Passo("Componente ao longo da terça", inclinada * base / math.hypot(altura, base), "kN")]
    barra("Corrente inclinada", inclinada, *passos)
    if not d.escora:
        return
    s = secao(d.escora)
    aba = s.forma == "L"                                                          # cantoneira ligada por uma aba, com a excentricidade
    aco_escora = buscar_aco(ACO_DA_CORRENTE if aba else ACO_DO_TUBO)
    try:
        r = ba.compressao_por_uma_aba(s, aco_escora, altura) if aba else ba.compressao(s, aco_escora, altura, altura)
        pior(Verificacao("Escora da cumeeira", na_escora, r.rd, "kN", na_escora / r.rd, combo, r.modo, None, "8800, 5.3", r.passos))
    except ba.NaoPrevisto as motivo:                                              # esbelta demais: reprova a escora, não a conta toda
        pior(Verificacao("Escora da cumeeira", na_escora, 0.0, "kN", math.inf, combo, str(motivo), None, "8800, 5.3"))
    lam = altura / s.rmin
    pior(Verificacao("Esbeltez da escora", lam, ESBELTEZ_COMPRESSAO, "", lam / ESBELTEZ_COMPRESSAO, "—", d.escora, None, "8800, 5.3.7",
                     (ba.Passo("ℓ", altura, "m"), ba.Passo("rmín", s.rmin * 100, "cm"))))


def componente_na_terca(d: DadosBarra, por_terca: float) -> float:
    """Força (kN) que a corrente inclinada deixa ao longo das terças: comprime a da cumeeira, de um pórtico ao outro, e, com duas linhas no
    vão, traciona a penúltima entre elas."""
    if not (d.corrente_tercas and d.espacamento_tercas and 1 <= d.travamentos <= 2) or d.esquema == BALANCO:
        return 0.0
    altura, base = _painel_da_cumeeira(d)
    return forcas_na_cumeeira(d, por_terca)[0] * base / math.hypot(altura, base)


def verificar_tercas_do_topo(pior: _Pior, d: DadosBarra, por_terca: dict[str, float],
                             calcular_com: Callable[[DadosBarra, dict[str, float]], ResultadoBarra]) -> None:
    """A terça da cumeeira e, com duas linhas de corrente, a penúltima, com a força da corrente inclinada de cada combinação somada à axial. A da
    cumeeira leva só a fração `carga_cumeeira` das cargas; o peso próprio, inteiro."""
    forcas = {c: componente_na_terca(d, f) for c, f in por_terca.items()}
    if max(forcas.values(), default=0.0) <= 1e-6:
        return
    casos = [(CUMEEIRA, "Esbeltez da terça da cumeeira", d.carga_cumeeira, 1.0)]
    if d.travamentos == 2:
        casos.append(("Penúltima terça", "", 1.0, -1.0))
    for nome, esbeltez, fracao, sinal in casos:
        def parte(c: Carga, k: float = fracao) -> Carga:
            return replace(c, q=k * c.q, qx=k * c.qx, p=k * c.p)
        outra = replace(d, permanente=parte(d.permanente), variavel=parte(d.variavel), vento=parte(d.vento), corrente_tercas=0)
        r = calcular_com(outra, {c: sinal * f for c, f in forcas.items()})
        com_axial = [v for v in r.verificacoes if v.nome in (AXIAL, "Compressão", "Tração")]
        if com_axial:
            v = max(com_axial, key=lambda v: v.aproveitamento)
            pior(replace(v, nome=nome, passos=(ba.Passo("Força da corrente inclinada na terça", forcas.get(v.combinacao, 0.0), "kN"),
                                               ba.Passo("Carga em relação às outras terças", 100 * fracao, "%"), *v.passos)))
        for v in r.verificacoes:
            if v.nome == "Esbeltez" and esbeltez and ("Esbeltez" not in pior.itens or v.aproveitamento > pior.itens["Esbeltez"].aproveitamento):
                pior(replace(v, nome=esbeltez))
            elif v.nome in TAMBEM_NO_TOPO:                                        # a mesma linha, com a força a mais
                pior(replace(v, modo=f"{v.modo} ({nome.lower()})".strip()))


AXIAL, CUMEEIRA, ALMA_TRANSPASSE = "Axial com flexão", "Terça da cumeeira", "Alma no transpasse (M e V)"
TAMBEM_NO_TOPO = ("Flexão com cortante", ALMA_TRANSPASSE, "Parafusos do transpasse", "Furos do transpasse", "Parafusos do suporte", "Furos do suporte")
# o que não muda com o perfil da terça: fica fora da busca do mais leve
FORA_DA_BUSCA = {"Linha de corrente", "Corrente inclinada", "Escora da cumeeira", "Esbeltez da escora", "Parafusos do transpasse",
                 "Parafusos do suporte"}
MX, MY, VY, VX = "Flexão no plano da alma (Mx)", "Flexão no plano das mesas (My)", "Cortante na alma", "Cortante nas mesas"


def com_axiais(ultimas: list[tuple[str, Esforcos]], axiais: dict[str, float] | None) -> list[tuple[str, Esforcos]]:
    """As combinações com mais uma força axial (kN) em cada uma."""
    return [(c, replace(e, n=e.n + axiais.get(c, 0.0))) for c, e in ultimas] if axiais else ultimas


def _verificar(d: DadosBarra, s: SecaoAco, aco: Aco, m: _Montagem, axiais: dict[str, float] | None = None) -> ResultadoBarra:
    pp = massa(s) * GRAVIDADE
    klx, kly = d.comprimentos_de_flambagem
    pior = _Pior()
    dobrada = do.e_dobrada(s)
    norma = do if dobrada else ba
    trechos = [(d.lb * i, d.lb * (i + 1)) for i in range(d.travamentos + 1)]
    ultimas = com_axiais([(texto_da_combinacao(c), _somar(m, c, pp)) for c in m.ultimas], axiais)
    por_terca: dict[str, float] = {}
    comprime, traciona = any(e.n > 1e-6 for _, e in ultimas), any(e.n < -1e-6 for _, e in ultimas)
    ligacoes = ligacoes_intermediarias(d, s, comprime) if s.forma == "2L" and (comprime or traciona) else None
    if not comprime:
        n_c = None
    elif s.forma == "2L":
        n_c = mono.compressao_composta(s, aco, klx, kly, d.vao / (ligacoes + 1), None, d.aperto_normal, ligacoes)
    else:
        n_c = do.compressao(s, aco, klx, kly, por_uma_aba=d.por_uma_aba) if dobrada else ba.compressao(s, aco, klx, kly)
    n_t = norma.tracao(s, aco, d.area_liquida * s.area) if traciona else None
    tem_my = any(np.abs(e.my).max() > 1e-6 for _, e in ultimas)
    r_my = (do.flexao_y(s, aco, d.lb) if dobrada else ba.flexao_y(s, aco)) if tem_my else None
    r_vy, r_vx = norma.cortante_y(s, aco), norma.cortante_x(s, aco) if tem_my else None
    k1 = K_FLAMBAGEM[BALANCO] if d.esquema == BALANCO else 1.0                     # C.2.2: comprimento real; no balanço, KL
    cantoneira = dobrada and s.forma == pd.L                                      # flamba nos eixos principais, com o maior comprimento
    nex, ney = (math.pi ** 2 * E * i / (k1 * comp) ** 2 * 1e3
                for i, comp in (((s.i2, d.vao),) * 2 if cantoneira else ((s.ix, d.vao), (min(s.iy, s.i2), d.lb))))
    def flexao(lb: float, cb: float = 1.0, sinal: float = 1.0) -> ba.Resistencia:
        return do.flexao_x(s, aco, lb, cb, sinal) if dobrada else ba.flexao_x(s, aco, lb, cb, comprime_em_cima=sinal > 0)
    sob_telha, sem_anexo_f = _sob_telha(d, s, aco) if dobrada else (None, "")
    contida = flexao(0.0) if d.mesa_contida else None
    um_eixo = s.forma == "2L"                                                     # a resistência muda com o sinal do momento
    for (combo, e), coeficientes in zip(ultimas, m.ultimas, strict=True):
        py, px = _concentrada(d, coeficientes)
        n = e.n
        por_terca[combo] = forca_na_corrente(d, e, px)
        verificar_corrente(pior, d, por_terca[combo], combo)
        n_rd = 1.0
        b1x = b1y = 1.0
        if n > 1e-6:
            n_rd = n_c.rd
            pior(Verificacao("Compressão", n, n_rd, "kN", n / n_rd, combo, n_c.modo, None, "5.3", n_c.passos))
            if n >= min(nex, ney):
                pior(Verificacao(AXIAL, n, min(nex, ney), "kN", math.inf, combo, "Flambagem elástica da barra", None, "C.2.2"))
                continue
            b1x, b1y = ba.amplificacao_b1(n, nex), ba.amplificacao_b1(n, ney)
        elif n < -1e-6:
            n_rd = n_t.rd
            pior(Verificacao("Tração", -n, n_rd, "kN", -n / n_rd, combo, n_t.modo, None, "5.2", n_t.passos))
        _forca(pior, VY, e, e.vy, r_vy, "kN", combo, "5.4.3")
        if dobrada:
            _so_dos_dobrados(pior, d, s, aco, e, combo, r_vy, b1x, py)
        if tem_my:
            _forca(pior, MY, e, b1y * e.my, r_my, "kN·m", combo, "5.4.2 e Anexo D")
            _forca(pior, VX, e, e.vx, r_vx, "kN", combo, "5.4.3")
        for a, b in trechos:
            dentro = _no_trecho(e, a, b)
            mx = np.where(dentro, b1x * e.mx, 0.0)
            if np.abs(mx).max() <= 1e-6 and not tem_my:
                continue
            cb = _cb(d, e, a, b)
            if contida is None and not um_eixo and not dobrada:
                lados = ((mx, flexao(b - a, cb)),)
            else:                                                                 # o lado comprimido muda a resistência
                puxada = flexao(b - a, cb, -1.0)
                if sob_telha is not None and sob_telha.rd > puxada.rd:
                    puxada = sob_telha
                lados = ((np.maximum(mx, 0), contida or flexao(b - a, cb)), (np.minimum(mx, 0), puxada))
            for valores, r in lados:
                _forca(pior, MX, e, valores, r, "kN·m", combo, "5.4.2 e Anexo D")
                if abs(n) <= 1e-6 and not tem_my:
                    continue
                razao = np.abs(valores) / r.rd + (np.abs(b1y * e.my) / r_my.rd if tem_my else 0.0) * dentro
                i = int(razao.argmax())
                total = norma.interacao(n, n_rd, float(razao[i]), 1.0)
                pior(Verificacao(AXIAL if abs(n) > 1e-6 else "Flexão nos dois planos", total, 1.0, "", total, combo,
                                 "", float(e.x[i]), "5.5.1.2",
                                 (ba.Passo("Nsd/Nrd", abs(n) / n_rd, "", "5.5.1.2"), ba.Passo("Mx,sd/Mx,rd", abs(float(valores[i])) / r.rd),
                                  ba.Passo("My,sd/My,rd", abs(b1y * float(e.my[i])) / r_my.rd if tem_my else 0.0),
                                  ba.Passo("B1x", b1x, "", "C.2.2"), ba.Passo("B1y", b1y, "", "C.2.2"))))
    if comprime or traciona:
        limite = ESBELTEZ_COMPRESSAO if comprime else ESBELTEZ_TRACAO
        cx, cy = (klx, kly) if comprime else (d.vao, d.lb)
        eixos = {"eixo x": cx / s.rx, "eixo y": cy / s.ry, "eixo de menor inércia": (max if cantoneira else min)(cx, cy) / s.rmin}      # o último, no Z
        eixo = max(eixos, key=lambda k: eixos[k] + 1e-9 * (k != "eixo de menor inércia"))
        pior(Verificacao("Esbeltez", eixos[eixo], limite, "", eixos[eixo] / limite, "—", eixo, None, "5.3.7" if comprime else "5.2.8",
                         tuple(ba.Passo(nome, v) for nome, v in zip(("λx", "λy", "λmín"), eixos.values(), strict=True))))
    verificar_tercas_do_topo(pior, d, por_terca, lambda outra, n: _verificar(outra, s, aco, _montar(outra), n))
    if dobrada and s.forma in do.CAIXAS and d.espacamento_solda and not d.solda_continua:
        maximo = espacamento_da_solda(d, s, comprime, traciona)
        pior(Verificacao("Espaçamento da solda", d.espacamento_solda * 1e3, maximo * 1e3, "mm", d.espacamento_solda / maximo, "—", "", None,
                         "9.7.5 e 9.8.6", (ba.Passo("rmín de um perfil", s.rmin_componente * 100, "cm"),
                                           ba.Passo("Esbeltez de um perfil entre cordões", d.espacamento_solda / s.rmin_componente))))
    if ligacoes is not None and traciona:
        entre = d.vao / (ligacoes + 1)
        lam = entre / s.rmin_componente
        pior(Verificacao("Esbeltez entre ligações", lam, ESBELTEZ_COMPONENTE, "", lam / ESBELTEZ_COMPONENTE, "—", "uma cantoneira", None, "5.2.8.2",
                         (ba.Passo("ℓ", entre, "m"), ba.Passo("rmín", s.rmin_componente * 100, "cm"))))
    servico = [(texto_da_combinacao(c), _somar(m, c, pp)) for c in m.servico]
    permanentes = _somar(m, {a: v for a, v in m.servico[0].items() if a in (PP, G)}, pp) if any(a in (PP, G) for a in m.servico[0]) \
        else servico[0][1] * 0.0
    _flechas(pior, d, s, servico, permanentes)
    reacoes = tuple((nome, _reacoes(m.acoes[a] * (pp if a == PP else 1.0), d, _concentrada(d, {a: 1.0})[0])) for a, nome, tem in (
        (PP, "Peso próprio", d.peso_proprio), (G, "Permanente", not d.permanente.nula), (Q, "Variável", not d.variavel.nula),
        (V, "Vento", not d.vento.nula)) if tem)
    itens = pior.itens.values()
    if dobrada:
        itens = [replace(v, item=_ITEM_DOBRADO.get(v.item, v.item)) for v in itens]
    avisos = _avisos(d, s, tem_my, ligacoes, CUMEEIRA in pior.itens)
    if dobrada:
        avisos = [*_avisos_do_caixao(d, s, comprime, traciona), *_avisos_da_cantoneira(d, s, comprime, traciona), *avisos]
    if sem_anexo_f:
        avisos.insert(0, f"Sucção sem o Anexo F: {sem_anexo_f}. Vale a flambagem lateral entre travamentos.")
    elif sob_telha is not None:
        avisos.insert(0, "Anexo F: confira a telha, os parafusos e o travamento das duas mesas nos apoios (F.1, f e h a l).")
    return ResultadoBarra(d, s, aco, tuple(sorted(itens, key=lambda v: -v.aproveitamento)), tuple(ultimas), tuple(servico), reacoes,
                          tuple(avisos), ligacoes)


def flecha_livre_da_cantoneira(d: DadosBarra, s: SecaoAco, e: Esforcos) -> tuple[float, float, dict[str, np.ndarray]]:
    """Seção livre: com D = Ix·Iy − Ixy², cada plano flete com D/Iy ou D/Ix e ainda anda com a carga do outro, Ixy/D. As parcelas cruzadas
    (m) somam em módulo, porque o lado para onde a aba está virada não é dado. Entre travamentos, a lateral é a da curvatura máxima."""
    maior = float(np.abs(e.mx).max() + np.abs(e.my).max())
    ix = min(do.inercia_efetiva(s, maior, k) for k in (1.0, -1.0))
    determinante = s.ix * s.iy - s.ixy ** 2
    reducao = ix * s.iy / determinante
    cruzada = abs(s.ixy) / (reducao * determinante * E * 1e3)
    if d.mesa_contida:
        lateral = 0.0 * e.x
    elif d.travamentos:
        no_trecho = e.x / d.lb % 1.0
        lateral = float(np.abs(e.mx).max()) * d.lb ** 2 / 2 * no_trecho * (1.0 - no_trecho)
    else:
        lateral = np.abs(e.wy)
    return ix, reducao * do.inercia_lateral(s), {"Flecha": np.abs(e.wx) * cruzada, "Flecha lateral": lateral * cruzada}


def _flechas(pior: _Pior, d: DadosBarra, s: SecaoAco, servico: list[tuple[str, Esforcos]], permanentes: Esforcos) -> None:
    dobro = 2.0 if d.esquema == BALANCO else 1.0                                  # Tabela B.1, nota a
    for combo, e in servico:
        ix, iy, cruzadas = s.ix, s.iy, {}
        if do.e_dobrada(s) and s.forma == pd.L:
            ix, iy, cruzadas = flecha_livre_da_cantoneira(d, s, e)
        elif do.e_dobrada(s):                                                     # 9.8.5, no momento de serviço
            ix = min(do.inercia_efetiva(s, float(np.maximum(k * e.mx, 0).max()), k) for k in (1.0, -1.0))
        for nome, w, w0, inercia, vao in (("Flecha", e.wy, permanentes.wy, ix, d.vao * dobro),
                                          ("Flecha lateral", e.wx, permanentes.wx, iy, d.lb * (dobro if not d.travamentos else 1.0))):
            i = int(np.abs(w).argmax())
            flecha = float(w[i]) / (E * inercia * 1e3)
            if nome == "Flecha" and flecha > 0 and d.contraflecha:                 # B.3.2: até a flecha da permanente
                flecha -= min(d.contraflecha, max(float(w0[i]) / (E * inercia * 1e3), 0.0))
            flecha = abs(flecha) + (float(cruzadas[nome].max()) if cruzadas else 0.0)
            if flecha > 1e-7:
                limite = vao / d.limite_flecha
                pior(Verificacao(nome, flecha * 1e3, limite * 1e3, "mm", flecha / limite, combo,
                                 f"vão/{vao / flecha:.0f}, limite vão/{d.limite_flecha:.0f}", float(e.x[i]), "Tabela B.1"))


def _reacoes(e: Esforcos, d: DadosBarra, p: float) -> tuple[float, float, float, float]:
    """`p` sobre o apoio não passa pelo cortante: soma-se à reação."""
    esquerda = float(e.vy[0]) + (p if d.posicao_p < 1e-6 else 0.0)
    if d.esquema == BALANCO:                                                      # a carga na ponta livre não é reação
        return esquerda, 0.0, float(e.mx[0]), 0.0
    return esquerda, -float(e.vy[-1]) + (p if d.posicao_p > d.vao - 1e-6 else 0.0), float(e.mx[0]), float(e.mx[-1])


def _avisos_da_cumeeira(d: DadosBarra, verificada: bool) -> list[str]:
    if d.esquema == BALANCO:
        return ["No balanço, a corrente inclinada e a escora da cumeeira não estão verificadas."]
    if d.travamentos > 2:
        return ["Com três ou mais linhas de corrente no vão, a corrente inclinada e a escora da cumeeira não estão verificadas."]
    if not d.espacamento_tercas:
        return ["A corrente inclinada e a escora da cumeeira não estão verificadas: falta o espaçamento das terças."]
    if not verificada:
        return ["Sem linha de corrente no vão ou sem força nela: a corrente inclinada e a terça da cumeeira não entram na conta."]
    a = [] if d.escora else ["A escora da cumeeira não está verificada: falta o perfil dela."]
    a.append("O topo das correntes inclinadas comprime a terça da cumeeira, de um pórtico ao outro. Ela está verificada com o mesmo perfil e "
             f"{100 * d.carga_cumeeira:.0f} % da carga das outras.")
    return a


def _avisos_do_caixao(d: DadosBarra, s: SecaoAco, comprime: bool, traciona: bool) -> list[str]:
    if s.forma not in do.CAIXAS:
        return []
    if d.solda_continua:
        return ["Caixão com solda contínua nas duas juntas, em toda a barra. A solda não está verificada."]
    maximo = math.floor(espacamento_da_solda(d, s, comprime, traciona) * 200 + 1e-6) * 5
    return [f"Caixão com solda intermitente nas duas juntas: cordões a cada {maximo} mm no máximo, e contínuos junto dos apoios e das cargas "
            "concentradas. O cordão não está verificado."]


def _avisos_da_cantoneira(d: DadosBarra, s: SecaoAco, comprime: bool, traciona: bool) -> list[str]:
    if s.forma != pd.L:
        return []
    a = ["Cantoneira: a carga foi considerada no encontro das abas, sem torção, e a seção flete livre nos eixos principais. Por isso ela "
         "também se desloca de lado, mesmo só com carga vertical."]
    if comprime and not d.por_uma_aba:
        a.append("A força axial foi considerada no centroide. Ligada só por uma aba, a cantoneira resiste bem menos: marque a opção no perfil.")
    if traciona:
        a.append("Na tração, a ligação só por uma aba não está na conta: reduza a área líquida pelo Ct e some a excentricidade.")
    return a


def _avisos(d: DadosBarra, s: SecaoAco, tem_my: bool, ligacoes: int | None = None, cumeeira: bool = False) -> list[str]:
    a = []
    if ligacoes is not None:
        cada = f"{d.vao / (ligacoes + 1):.2f}".replace(".", ",")
        onde = f"com {ligacoes} ligaç{'ão intermediária' if ligacoes == 1 else 'ões intermediárias'}, a cada {cada} m" if ligacoes else \
            "sem ligações intermediárias"
        a.append(f"Dupla cantoneira {onde}. Nas pontas, as duas são ligadas com solda ou parafusos protendidos (5.3.6.2). A força axial "
                 "foi considerada no centroide do conjunto.")
    if s.forma in ("U", "Ue"):
        a.append(f"Perfil {s.forma}: a carga foi considerada no centro de cisalhamento. Se ela passa pela alma ou pela mesa, a torção não está incluída.")
    if not d.mesa_contida and s.forma in ("I", "U", "Ue", "Z", "Ze", "Cartola"):
        a.append("Flambagem lateral com a carga na meia altura da seção. Carga solta sobre a mesa de cima, sem travar a barra, é mais "
                 "desfavorável (5.4.2.3).")
    if d.travamentos and tem_my:
        a.append("Os travamentos laterais também servem de apoio à flexão no plano das mesas.")
    dobrada = do.e_dobrada(s)
    if dobrada and not d.apoio and s.forma != pd.L:
        a.append("Alma sem esmagamento: a barra está presa pela alma nos apoios. Mesa apoiada pede o comprimento do apoio.")
    if dobrada and not d.apoio_p and (d.permanente.p or d.variavel.p or d.vento.p):
        a.append("Alma sem esmagamento sob P: a carga está ligada na alma. Carga sobre a mesa pede o comprimento em que ela assenta.")
    if d.corrente_tercas:
        a += _avisos_da_cumeeira(d, cumeeira)
    if not dobrada and (d.permanente.p or d.variavel.p or d.vento.p):
        a.append("A alma sob a carga concentrada e nos apoios (5.7) não está verificada.")
    if s.soldado:
        a.append("A solda entre a mesa e a alma não está verificada.")
    return a


def _verificador(d: DadosBarra) -> Callable[[DadosBarra, SecaoAco, Aco], ResultadoBarra]:
    """A conta do esquema; a barra de um vão reaproveita os esforços de um perfil para o outro."""
    if d.esquema == CONTINUA:
        from estructo.aco import terca_continua
        return terca_continua.calcular
    m = _montar(d)
    return lambda dados, s, aco: _verificar(dados, s, aco, m)


def calcular(d: DadosBarra) -> ResultadoBarra:
    return _verificador(d)(d, secao_da_barra(d.perfil, d.afastamento, d.solda_continua), buscar_aco(d.aco))


def perfis_da_familia(familia: str) -> list[pf.Perfil]:
    return [p for p in catalogo().values() if p.familia == familia]


def mais_leve(d: DadosBarra, familias: Iterable[str], altura_maxima: float | None = None, aproveitamento: float = 1.0,
              cancelar: Callable[[], bool] | None = None) -> ResultadoBarra | None:
    """O primeiro perfil que atende, do mais leve ao mais pesado das famílias; None se nenhum atende. As linhas de corrente, a escora e o corte
    dos parafusos não dependem dele: não contam na busca, e o resultado pode reprovar por eles."""
    def passa(r: ResultadoBarra) -> bool:
        return all(v.aproveitamento <= aproveitamento + 1e-6 for v in r.verificacoes if v.nome not in FORA_DA_BUSCA)
    verificar, aco, familias = _verificador(d), buscar_aco(d.aco), set(familias)
    for p in sorted((p for p in catalogo().values() if p.familia in familias), key=lambda p: (p.massa, p.h)):
        if cancelar is not None and cancelar():
            return None
        if altura_maxima is not None and p.h / 1000 > altura_maxima + TOL:
            continue
        dados, s = replace(d, perfil=p.nome), secao_da_barra(p.nome, d.afastamento, d.solda_continua)
        try:
            if do.e_dobrada(s):
                with do.limite_superior():                                        # poupa as faixas finitas de quem já não passa
                    if not passa(verificar(dados, s, aco)):
                        continue
            r = verificar(dados, s, aco)
        except ba.NaoPrevisto:
            continue
        if passa(r):
            return r
    return None
