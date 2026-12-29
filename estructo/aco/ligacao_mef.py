"""MET.12: a ligação metálica como modelo de elementos finitos. Sem Qt; numpy.

A ligação é um conjunto de peças planas (mesas e almas dos perfis, chapas), parafusos, cordões de solda e pares de chapas em contato, com
as pontas das barras presas ou carregadas. `calcular` gera a malha, resolve cada caso de carga com o aço elastoplástico e devolve as
conferências da NBR 8800:2024 e os campos para o desenho. Geometria em m, no sistema global; forças em kN; tensões em MPa.

Rigidezes dos ligadores e comparação com o programa de referência: D-3052 e D-3053; base sobre concreto, D-3056; rigidez da ligação, D-3230;
flambagem das chapas, D-3231; tubo rasgado, D-3520.
"""
from __future__ import annotations

import math
import os
import threading
from concurrent.futures import CancelledError, ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from functools import partial
from itertools import pairwise

import numpy as np

from estructo.aco import ancoragem as anc
from estructo.aco import base_pilar as bp
from estructo.aco import chapa_de_no as cn
from estructo.aco import ligacoes as lig
from estructo.aco import parede_do_tubo as pt
from estructo.aco import rasgamento
from estructo.aco import rigidez_ligacao as rl
from estructo.aco.materiais import GAMA_A1
from estructo.aco.parede_fina import propriedades_linha_media
from estructo.mef import ligadores as lg
from estructo.mef import malha as mm
from estructo.mef import modelo as mo
from estructo.mef import nao_linear as nl
from estructo.mef import plasticidade as pl
from estructo.processos_trabalho import um_fio_de_algebra

Z = np.array([0.0, 0.0, 1.0])
PERFIL, CHAPA = "Perfil", "Chapa"
FILETE_DE, FILETE_ATE = 60.0, 120.0                         # graus, do diedro em que o filete vale pela garganta teórica (AWS D1.1)
LADOS_FURO = 8                                              # o furo entra na malha como polígono
PASSO_SOLDA = 0.010                                         # m, entre os ligadores do cordão
RIGIDEZ_SOLDA = 0.7                                         # do cordão, por metro, ÷ E; hipótese (D-3052)
DEFORMACAO = "Deformação da chapa"
FLAMBAGEM = "Flambagem da chapa, fator crítico"
FROUXA = 1e-9                                               # parcela da rigidez da união de uma peça de `Ligacao.sem_carga` com o apoio
SONDAS = (0.2, 0.5, 0.75)                                   # parcelas da carga em que se lê o giro da ligação
JUNTAS = 4                                                  # análises ao mesmo tempo, com um processador livre para a tela
FORCA_MINIMA = 45.0                                          # kN, NBR 8800, 6.1.5.2
NO_PLANO = 1e-6                                              # m, do ponto ao plano do extremo
FATOR_MINIMO, FATOR_FOLGADO = 3.0, 15.0                     # D-3231: abaixo do primeiro reprova, e entre os dois avisa


class LigacaoInvalida(ValueError):
    """O que está errado na ligação, numa frase para o usuário."""


@dataclass(frozen=True)
class Aco:
    nome: str
    fy: float
    fu: float


@dataclass
class Peca:
    """Uma chapa plana ou a mesa ou alma de um perfil: polígonos do plano médio (que se tocam nas bordas) e espessura."""
    nome: str
    poligonos: list[np.ndarray]                             # cada um (n, 3)
    t: float
    aco: Aco
    grupo: str = CHAPA
    barra: str = ""
    aberturas: list[np.ndarray] = field(default_factory=list)       # contornos dentro da peça, além dos furos dos parafusos
    recortada: bool = False                                 # com cortes livres (MET.13d): numa barra, ela sai no detalhe

    def __post_init__(self) -> None:
        self.poligonos = [np.asarray(p, float) for p in self.poligonos]

    @property
    def normal(self) -> np.ndarray:
        return mm.eixos_da_area(self.poligonos[0], self.nome)[2]

    def projetar(self, x: np.ndarray, eixo: np.ndarray | None = None) -> np.ndarray:
        """`x` levado ao plano médio, na direção `eixo` (ou na normal)."""
        n = self.normal
        e = n if eixo is None else eixo
        den = float(n @ e)
        if abs(den) < 1e-6:
            raise LigacaoInvalida(f"o parafuso é paralelo à peça «{self.nome}»")
        return x + e * float(n @ (self.poligonos[0][0] - x)) / den


@dataclass
class Parafuso:
    nome: str
    centro: np.ndarray
    eixo: np.ndarray                                        # da cabeça para a porca
    pecas: tuple[str, ...]                                  # na ordem do eixo
    d: float                                                # mm
    classe: str = "8.8"
    folga: float = 2.0                                      # mm, do furo
    rosca_no_plano: bool = True
    atrito: float = 0.0                                     # μ da ligação por atrito, com protensão; 0 = por contato


@dataclass
class Solda:
    """Filete entre a borda da peça `de`, no trecho a–b do plano médio dela, e a face da peça `na`. `lado` é o vetor que diz de que lado
    da peça `de` está o cordão. Com `de` deitada em `na`, como a aba da cantoneira, `lado` aponta para fora dela, no plano das duas."""
    nome: str
    de: str
    na: str
    a: np.ndarray
    b: np.ndarray
    lado: np.ndarray
    garganta: float                                         # mm
    fw: float = 485.0                                       # MPa
    media: float | None = None                              # m, comprimento de média deste cordão; nada = o da ligação
    perna: float = 0.0                                      # mm; nada = a do filete de 90° com essa garganta
    binario: bool = False                                   # com cordões dos dois lados, cada um leva a sua força do momento da chapa (D-3357)

    def __post_init__(self) -> None:
        self.perna = self.perna or self.garganta * math.sqrt(2)


@dataclass
class Encosto:
    """A ponta da peça `de` assentada na da peça `na`, na linha a–b do meio da área comum às duas, de espessura `t`: só passa compressão, na direção `eixo`, que
    vai de `na` a `de` (D-4270)."""
    nome: str
    de: str
    na: str
    a: np.ndarray
    b: np.ndarray
    t: float                                                # m
    eixo: np.ndarray

    @property
    def area(self) -> float:
        """mm²"""
        return 1e6 * self.t * float(np.linalg.norm(self.b - self.a))


@dataclass
class Calco:
    """A chapa solta que ocupa o vão entre as duas peças de `entre`. Não entra na malha: o contato passa por ela, e os parafusos que a atravessam perdem
    resistência (NBR 8800:2024, 6.5.7.2, D-4271)."""
    peca: Peca
    entre: tuple[str, str]


@dataclass
class Extremo:
    """A seção onde a barra foi cortada. `eixos`: linhas x (para fora do nó), y e z da barra. Presa, ou com os esforços aplicados no ponto
    `aplicacao`: N, Vy, Vz, Mx, My, Mz (kN e kN·m; N positivo é tração, My positivo traciona o lado +z)."""
    barra: str
    origem: np.ndarray
    eixos: np.ndarray
    preso: bool = False
    aplicacao: np.ndarray | None = None
    esforcos: dict[str, tuple[float, ...]] = field(default_factory=dict)
    guia: tuple[bool, ...] = ()                             # UX a RZ travados no corte de uma barra carregada
    vao: float | None = None                                # m, da barra; nada = o da ligação
    segue: bool = False                                     # a barra de seção aberta continua além do corte e segura o empenamento dele (D-4374)
    emenda: tuple[float, float] | None = None               # m, da emenda a este corte e ao da outra barra, que está presa; nada = a barra acaba na ligação (D-4375)


@dataclass
class TuboRasgado:
    """A ponta de um tubo rasgado e soldado na chapa, para o que a malha não confere: a ruptura na seção rasgada, na parede junto da solda e na chapa."""
    barra: str
    parede: str                                             # a peça do tubo que a chapa corta
    na: str                                                 # a chapa
    chapa: cn.Chapa
    ponta: cn.Ponta
    rasgo: float                                            # mm, da ponta do tubo ao fundo do rasgo
    redondo: bool = False
    fora: float = 0.0                                       # mm, o lado perpendicular à chapa, ou o diâmetro


@dataclass
class ApoioEmTubo:
    """A parede do tubo que recebe a chapa de nó, para o que a norma dá e a malha não representa (D-3522). `normal` sai do tubo e `ao_longo` segue o eixo dele."""
    barra: str
    face: str                                               # a peça do tubo em que a chapa se solda
    parede: pt.Parede
    centro: np.ndarray                                      # m, do trecho soldado, na face
    normal: np.ndarray
    ao_longo: np.ndarray

    def forcas(self, g: Ligacao, caso: str) -> tuple[float, float, float]:
        """(perpendicular à parede, ao longo do tubo, momento no plano da chapa), em kN e kN·m, da soma das barras carregadas."""
        f, m = np.zeros(3), np.zeros(3)
        for x in g.extremos:
            if not x.preso:
                q = np.asarray(x.esforcos[caso][:3], float) @ np.asarray(x.eixos, float)
                f, m = f + q, m + np.cross(np.asarray(x.aplicacao, float) - self.centro, q)
        return float(f @ self.normal), float(f @ self.ao_longo), float(m @ np.cross(self.ao_longo, self.normal))


@dataclass
class BarraPresa:
    """O que o desenho mostra de uma barra que entra na análise só pela força. `faixa`: a peça da análise em que ela entra; `alem`: a chapa de verdade além do corte, em
    contornos. A ponta da barra: a seção (`u`, `v`) do perfil levada de `origem`, em m, ao longo de `d`; `presa`: m, o que fica na chapa. Sem perfil, só a chapa."""
    faixa: str
    alem: list[np.ndarray]
    perfil: str = ""
    origem: np.ndarray | None = None
    d: np.ndarray | None = None
    u: np.ndarray | None = None
    v: np.ndarray | None = None
    presa: float = 0.0


@dataclass
class Ligacao:
    pecas: list[Peca] = field(default_factory=list)
    parafusos: list[Parafuso] = field(default_factory=list)
    soldas: list[Solda] = field(default_factory=list)
    contatos: list[tuple[str, str]] = field(default_factory=list)
    encostos: list[Encosto] = field(default_factory=list)
    calcos: list[Calco] = field(default_factory=list)
    encontro: tuple[str, str] | None = None                 # joelho e cumeeira: a barra que chega e a peça em que ela se solda
    extremos: list[Extremo] = field(default_factory=list)
    tirantes: list = field(default_factory=list)            # `ligacao_contravento.Tirante`: as barras redondas, com o que as chapas não conferem
    contraventos: tuple[str, ...] = ()                      # as diagonais presas no canto, com a chapa de nó delas
    deitada: bool = False                                   # a chapa de nó é horizontal: o detalhe é a planta dela
    base: bp.Base | None = None                             # a placa de base e o bloco de concreto, que é o apoio
    casos: list[str] = field(default_factory=lambda: ["ELU 1"])
    elemento: float = 0.035                                 # m
    limite: float = nl.LIMITE_PLASTICO
    media_solda: float = 0.050                              # m, comprimento de média da força na solda
    e: float = 200000.0                                     # MPa
    vao: float = 5.0                                        # m, da barra carregada, para a classe da rigidez
    sem_carga: tuple[str, ...] = ()                         # peças presas ao apoio que não contam na resistência: as uniões delas com ele ficam frouxas (D-3358)
    mede_rigidez: bool = True                               # a viga que só passa por cima do apoio não tem rigidez de ligação
    raios: dict = field(default_factory=dict)               # barra → `concordancia.Curva` da seção, só para o desenho
    flambagem: int = 5                                      # quantos modos; 0 = não calcular
    tubos: list[TuboRasgado] = field(default_factory=list)
    apoio: ApoioEmTubo | None = None                        # o banzo ou pilar em tubo
    cortado: str = ""                                       # o apoio que acaba acima do trecho da análise: a ponta dele é solta, e no desenho é uma ruptura
    da_norma: list = field(default_factory=list)            # o que a malha não confere, com `verificar`, `disposicoes` e as `paredes` de tubo que recebem solda (MET.14l2)
    inteiras: dict[str, Peca] = field(default_factory=dict)              # a chapa que entra na análise cortada → como ela se fabrica
    sem_filete: set[str] = field(default_factory=set)                    # as chapas de nó em ângulo fechado demais com a travessa que cruzam (D-4501)
    presas: dict[str, BarraPresa] = field(default_factory=dict)          # barra → o que o desenho mostra dela nessas chapas
    em_faces: dict[str, float] = field(default_factory=dict)        # m, o diâmetro das vigas em tubo redondo, soldadas de topo
    eletrodos: dict[float, str] = field(default_factory=dict)            # fw → o do escritório, só para a nota do desenho

    @property
    def redondos(self) -> set[str]:
        """As barras em tubo redondo, que na malha são faces planas e no desenho, um corpo só."""
        return {q.barra for q in self.tubos if q.redondo} | ({self.apoio.barra} if self.apoio and self.apoio.parede.redondo else set()) | set(self.em_faces)

    def peca(self, nome: str) -> Peca:
        for p in self.pecas:
            if p.nome == nome:
                return p
        raise LigacaoInvalida(f"não há a peça «{nome}»")

    def calco(self, a: str, b: str) -> Calco | None:
        return next((c for c in self.calcos if set(c.entre) == {a, b}), None)

    def calcos_de(self, b: Parafuso) -> list[Calco]:
        """Os que o parafuso atravessa, um por par de peças vizinhas."""
        return [c for x in pairwise(b.pecas) if (c := self.calco(*x))]


def com_os_calcos(g: Ligacao) -> Ligacao:
    """A mesma ligação com os calços entre as peças e nos parafusos, e com as pontas encostadas sem a fresta da malha, para o desenho e a lista de materiais."""
    if g.encostos:
        def sem_fresta(p: Peca) -> Peca:
            poligonos = [np.array(c, float) for c in p.poligonos]
            for c in poligonos:
                longe = (c - g.encostos[0].a) @ g.encostos[0].eixo
                junto = abs(longe) < 1e-3
                c[junto] -= longe[junto, None] * g.encostos[0].eixo
            return replace(p, poligonos=poligonos)
        g = replace(g, pecas=[sem_fresta(p) for p in g.pecas], calcos=[replace(c, peca=sem_fresta(c.peca)) for c in g.calcos], encostos=[])
    if not g.calcos:
        return g

    def com(pecas: tuple[str, ...]) -> tuple[str, ...]:
        r = [pecas[0]]
        for x, y in pairwise(pecas):
            c = g.calco(x, y)
            r += [c.peca.nome, y] if c else [y]
        return tuple(r)
    return replace(g, pecas=[*g.pecas, *(c.peca for c in g.calcos)], parafusos=[replace(b, pecas=com(b.pecas)) for b in g.parafusos], calcos=[],
                   contatos=[x for par in g.contatos for x in pairwise(com(par))])


@dataclass
class EsforcoParafuso:
    tracao: float
    corte: float                                            # o maior entre os planos
    contato: dict[str, tuple[float, float]]                 # peça → (força no furo, distância livre lf em mm)
    no_furo: dict[str, np.ndarray] = field(default_factory=dict)       # a mesma força, sobre a peça, nos eixos globais


@dataclass
class EsforcoSolda:
    forca: float                                            # kN, no comprimento `trecho` mais carregado
    trecho: float                                           # mm
    teta: float                                             # graus com o eixo do cordão


@dataclass
class ModoFlambagem:
    fator: float                                            # × a carga do caso
    peca: str                                               # a que mais sai do plano
    forma: np.ndarray                                       # (nós, 6), maior deslocamento 1


@dataclass
class EtapaDaCarga:
    """O estado da ligação com uma parcela da carga, para acompanhar o comportamento dela."""
    fator: float
    u: np.ndarray                                           # (nós, 6)
    von_mises: np.ndarray                                   # como em `ResultadoCaso`
    deformacao: np.ndarray
    tracoes: dict[str, float]                               # kN, parafusos e chumbadores
    pressao: np.ndarray | None = None                       # (nós,) MPa, no concreto
    reacoes: np.ndarray | None = None                       # (nós, 6), kN e kN·m


@dataclass
class ResultadoCaso:
    caso: str
    fator: float
    parada: str
    u: np.ndarray
    von_mises: np.ndarray                                   # (elementos,) MPa, a maior das duas faces
    deformacao: np.ndarray                                  # (elementos,) equivalente total: plástica + σ/E
    parafusos: dict[str, EsforcoParafuso]
    soldas: dict[str, EsforcoSolda]
    reacoes: np.ndarray
    contato: float                                          # kN, soma da compressão entre chapas
    encostos: dict[str, float] = field(default_factory=dict)       # kN, a compressão que passa de ponta a ponta
    areas_de_contato: dict[str, float] = field(default_factory=dict)       # mm², a parte de cada encosto centrada na força (D-4270)
    base: bp.EsforcoBase | None = None
    rigidez: list[rl.Rigidez] = field(default_factory=list)
    flambagem: list[ModoFlambagem] = field(default_factory=list)
    etapas: list[EtapaDaCarga] = field(default_factory=list)        # da menor carga à que a análise leva

    def na_carga(self, fator: float) -> EtapaDaCarga:
        """O estado com `fator` vezes a carga do caso, em linha reta entre as etapas analisadas e a ligação sem carga."""
        fator = min(max(fator, 0.0), self.fator)
        j = next(k for k, e in enumerate(self.etapas) if e.fator >= fator)
        b = self.etapas[j]
        a = self.etapas[j - 1] if j else None
        p = (fator - (a.fator if a else 0.0)) / (b.fator - (a.fator if a else 0.0))
        meio = lambda x, y: p * y if x is None else (1 - p) * x + p * y  # noqa: E731
        v = lambda nome: meio(getattr(a, nome, None), getattr(b, nome))  # noqa: E731
        return EtapaDaCarga(fator, v("u"), v("von_mises"), v("deformacao"), {k: meio(a and a.tracoes[k], t) for k, t in b.tracoes.items()},
                            None if b.pressao is None else v("pressao"), v("reacoes"))


@dataclass
class Verificacao:
    grupo: str                                              # Perfis, Chapas, Parafusos, Soldas, Chumbadores, Concreto, Placa de cisalhamento
    elemento: str
    caso: str
    conferencia: lig.Conferencia


@dataclass
class Resultado:
    ligacao: Ligacao
    nos: np.ndarray
    quads: np.ndarray
    peca_do_elemento: np.ndarray                            # índice em `ligacao.pecas`
    casos: list[ResultadoCaso]
    verificacoes: list[Verificacao]

    @property
    def aproveitamento(self) -> float:
        return max((v.conferencia.aproveitamento for v in self.maximos().values()), default=0.0)

    @property
    def ok(self) -> bool:
        return all(v.conferencia.ok for v in self.verificacoes) and all(c.fator >= 1.0 for c in self.casos)

    def maximos(self) -> dict[str, Verificacao]:
        """A verificação que governa em cada grupo; distâncias e outros mínimos só contam quando não passam."""
        r: dict[str, Verificacao] = {}
        for v in self.verificacoes:
            if v.conferencia.disposicao and v.conferencia.ok:
                continue
            if v.grupo not in r or v.conferencia.aproveitamento > r[v.grupo].conferencia.aproveitamento:
                r[v.grupo] = v
        return r


# ------------------------------------------------------------------------------------------------ soldas em ângulo
@dataclass
class Canto:
    """O encontro da borda soldada com a face, do lado do cordão: `fora` sai da face, `sai` corre na peça soldada, para longe da borda, e `ao_lado` corre na
    face, para fora da peça. `diedro`, em graus, é o ângulo entre os dois últimos."""
    fora: np.ndarray
    sai: np.ndarray
    ao_lado: np.ndarray
    diedro: float


def canto(g: Ligacao, s: Solda) -> Canto:
    de, na = g.peca(s.de), g.peca(s.na)
    a, b = np.asarray(s.a, float), np.asarray(s.b, float)
    t = (b - a) / np.linalg.norm(b - a)
    if de_borda(g, s):                                      # a peça deitada na outra: o filete fica no canto reto da borda dela com a face
        fora = na.normal * (1.0 if na.normal @ (a - na.poligonos[0][0]) > 0 else -1.0)
        return Canto(fora, fora, np.asarray(s.lado, float) / np.linalg.norm(s.lado), 90.0)
    dentro = np.mean([v.mean(axis=0) for v in de.poligonos], axis=0) - (a + b) / 2
    sai = np.cross(de.normal, t)
    sai = sai / np.linalg.norm(sai) * (1.0 if sai @ dentro > 0 else -1.0)
    acima = float(na.normal @ (a - na.poligonos[0][0]))
    if abs(acima) > 1e-6 and any(q.barra == de.barra for q in g.tubos) and acima * float(na.normal @ sai) < 0:
        sai = -sai                                          # a parede do tubo rasgado passa dos dois lados da chapa: vale o da face em que o cordão está
    fora = na.normal * (1.0 if na.normal @ sai > 0 else -1.0)
    ao_lado = s.lado - (s.lado @ fora) * fora - (s.lado @ t) * t
    ao_lado = ao_lado / np.linalg.norm(ao_lado)
    return Canto(fora, sai, ao_lado, math.degrees(math.acos(max(-1.0, min(1.0, float(sai @ ao_lado))))))


def acertar_gargantas(g: Ligacao) -> None:
    """A garganta do filete vai da raiz à face dele: perna · cos(ψ/2) no diedro ψ. No lado obtuso, até 120°, ela é menor que a de 90°; no agudo fica a de 90°,
    a favor da segurança. Fora de 60° a 120° a garganta pedida é a efetiva da penetração parcial (D-3350). A parede do tubo redondo encontra a chapa no esquadro:
    a inclinação é só das faces planas da malha."""
    for s in g.soldas:
        if g.peca(s.de).barra in g.redondos:
            continue
        psi = canto(g, s).diedro
        if 90.5 < psi <= FILETE_ATE + 0.5:
            s.garganta = s.perna * math.cos(math.radians(psi / 2))


def biseis(g: Ligacao) -> dict[str, list[tuple[np.ndarray, np.ndarray, np.ndarray]]]:
    """Por peça, as bordas que chegam inclinadas a uma face: (ponto, direção da borda, quanto a face do lado da normal da peça anda no plano dela para acabar rente à
    outra). A face oposta anda o mesmo no outro sentido."""
    r: dict[str, list[tuple[np.ndarray, np.ndarray, np.ndarray]]] = {}
    feitas = set()
    for s in g.soldas:
        if de_borda(g, s):
            continue
        c, de = canto(g, s), g.peca(s.de)
        a, t = np.asarray(s.a, float), np.asarray(s.b, float) - np.asarray(s.a, float)
        anda = -de.t / 2 * float(de.normal @ c.fora) / float(c.sai @ c.fora)
        if (s.de, s.na) in feitas or de.barra in g.redondos or abs(anda) < 1e-6:
            continue
        feitas.add((s.de, s.na))
        r.setdefault(s.de, []).append((a, t / np.linalg.norm(t), anda * c.sai))
    return r


def no_bisel(pontos: np.ndarray, bordas: list[tuple[np.ndarray, np.ndarray, np.ndarray]]) -> np.ndarray:
    """(n, 3): quanto cada ponto do plano médio anda na face do lado da normal."""
    r = np.zeros((len(pontos), 3))
    for a, t, anda in bordas:
        r[np.linalg.norm(np.cross(pontos - a, t), axis=1) < 1e-5] = anda
    return r


# ------------------------------------------------------------------------------------------------ malha
def _redondo(p) -> tuple[float, float, float]:
    return tuple(round(float(c), 8) for c in p)


def furos(g: Ligacao, p: Peca) -> list[tuple[np.ndarray, float, str]]:
    """(centro no plano médio, diâmetro em m, parafuso) dos furos da peça."""
    return [(p.projetar(np.asarray(b.centro, float), np.asarray(b.eixo, float)), (b.d + b.folga) / 1000, b.nome)
            for b in _atravessam(g) if p.nome in b.pecas]


def _atravessam(g: Ligacao) -> list:
    return [*g.parafusos, *(g.base.chumbadores if g.base else ())]


def _modelo(g: Ligacao) -> tuple[mo.Modelo, dict[str, list[int]]]:
    m = mo.Modelo(tipo=mo.ESPACIAL, materiais=[], secoes=[], espessuras=[], casos=[mo.Caso("Q")], malha=mo.Malha(g.elemento))
    areas: dict[str, list[int]] = {}
    for a in {p.aco.nome: p.aco for p in g.pecas}.values():
        m.materiais.append(mo.Material(a.nome, e=g.e, nu=0.3, gama=77.0))
    for p in g.pecas:
        if p.nome in areas:
            raise LigacaoInvalida(f"há duas peças com o nome «{p.nome}»")
        m.espessuras.append(mo.Espessura(p.nome, p.aco.nome, p.t))
        areas[p.nome] = []
        for pol in p.poligonos:
            m.nova_area([_redondo(x) for x in pol], p.nome)
            areas[p.nome].append(m.areas[-1].id)
    for p in g.pecas:
        e1, e2 = mm.eixos_da_area(p.poligonos[0], p.nome)[:2]
        for c, d, nome in furos(g, p):
            if _livre_ate_a_borda(p, c) < d / 2 + 0.002:
                raise LigacaoInvalida(f"o furo do parafuso {nome} encosta na borda da peça «{p.nome}» ou fica fora dela")
            ang = 2 * np.pi * (np.arange(LADOS_FURO) + 0.5) / LADOS_FURO
            m.nova_area([_redondo(c + d / 2 * (math.cos(a) * e1 + math.sin(a) * e2)) for a in ang], p.nome)
            m.areas[-1].abertura = True
        for a in p.aberturas:
            m.nova_area([_redondo(x) for x in a], p.nome)
            m.areas[-1].abertura = True
    for x in g.extremos:
        if x.preso or x.guia:
            for a, b in _cortes(g, x):
                m.vinculos_linha.append(mo.VinculoLinha(m.ponto_em(_redondo(a)), m.ponto_em(_redondo(b)), mo.ENGASTE if x.preso else x.guia))
    return m, areas


def _cortes(g: Ligacao, x: Extremo, espessura: bool = False) -> list[tuple]:
    """Os lados das peças da barra que estão no plano do extremo e, com `espessura`, a de cada um."""
    s = []
    for p in g.pecas:
        if p.barra != x.barra:
            continue
        for pol in p.poligonos:
            d = np.abs((pol - x.origem) @ x.eixos[0]) < NO_PLANO
            s += [(pol[k], pol[(k + 1) % len(pol)], *((p.t,) if espessura else ())) for k in range(len(pol)) if d[k] and d[(k + 1) % len(pol)]]
    if not s:
        raise LigacaoInvalida(f"nenhuma peça da barra «{x.barra}» chega ao extremo dela")
    return s


def _regiao(p: Peca):
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    e = mm.eixos_da_area(p.poligonos[0], p.nome)
    o = p.poligonos[0][0]
    r = unary_union([Polygon((pol - o) @ e[:2].T).buffer(1e-7) for pol in p.poligonos])
    return r.difference(unary_union([Polygon((a - o) @ e[:2].T) for a in p.aberturas])) if p.aberturas else r, e, o


def _livre_ate_a_borda(p: Peca, c: np.ndarray) -> float:
    """Distância do ponto à borda da peça; zero fora dela."""
    from shapely.geometry import Point
    r, e, o = _regiao(p)
    q = Point(*((c - o) @ e[:2].T))
    return r.boundary.distance(q) if r.contains(q) else 0.0


def _ate_a_borda(g: Ligacao, p: Peca, c: np.ndarray) -> float:
    """Distância do centro do furo à borda real. A peça vai até o plano médio da que dobra com ela na mesma barra, como as abas da cantoneira: ali a borda é a
    face de fora do perfil, meia espessura além."""
    from shapely.geometry import LineString, Point
    r, e, o = _regiao(p)
    q = Point(*((c - o) @ e[:2].T))
    lados = [(a, b) for anel in (r.exterior, *r.interiors) for a, b in pairwise(np.asarray(anel.coords))]
    vizinhas = [x for x in g.pecas if x is not p and p.barra and x.barra == p.barra]
    return min(LineString([a, b]).distance(q) + max((x.t / 2 for x in vizinhas if _na_peca(x, o + (a + b) / 2 @ e[:2])), default=0.0) for a, b in lados)


def _na_peca(p: Peca, c: np.ndarray) -> bool:
    from shapely.geometry import Point
    r, e, o = _regiao(p)
    return abs(float((c - o) @ e[2])) < 1e-5 and r.distance(Point(*((c - o) @ e[:2].T))) < 1e-5


# ------------------------------------------------------------------------------------------------ ligadores
@dataclass
class _Mapa:
    parafusos: dict[str, tuple[int, list[int]]] = field(default_factory=dict)      # nome → (haste, cortes entre peças vizinhas)
    soldas: dict[str, list[tuple[list[int], float, float]]] = field(default_factory=dict)      # molas, comprimento e parcela do cordão
    contatos: list[int] = field(default_factory=list)
    encostos: dict[str, list[int]] = field(default_factory=dict)
    concreto: list[tuple[int, int, float]] = field(default_factory=list)            # mola, nó e área de influência (m²)
    chumbadores: dict[str, tuple[int, int | None]] = field(default_factory=dict)      # tração e, com arruelas soldadas, corte
    chave: list[int] = field(default_factory=list)


def _base(n: np.ndarray, t: np.ndarray | None = None) -> np.ndarray:
    n = n / np.linalg.norm(n)
    if t is None:
        t = np.eye(3)[int(np.argmin(np.abs(n)))]
    t = t - n * (n @ t)
    t = t / np.linalg.norm(t)
    return np.array([n, t, np.cross(n, t)])


def _ligar(g: Ligacao, malha: mm.MalhaGerada, areas: dict[str, list[int]]) -> tuple[lg.Ligadores, _Mapa]:
    L, mapa, E = lg.Ligadores(), _Mapa(), g.e * 1000
    chapas = {k: lg.Chapa(malha, v) for k, v in areas.items()}
    for na, nb in g.contatos:
        if {na, nb} & set(g.sem_carga):
            continue
        a, b, calco = g.peca(na), g.peca(nb), g.calco(na, nb)
        n, vao = a.normal, calco.peca.t if calco else 0.0
        dist = float(n @ (b.poligonos[0][0] - a.poligonos[0][0]))
        if abs(abs(n @ b.normal) - 1) > 1e-6 or abs(abs(dist) - (a.t + b.t) / 2 - vao) > 5.01e-4:
            raise LigacaoInvalida(f"as peças «{na}» e «{nb}» não estão encostadas uma na outra")
        n = n if dist > 0 else -n
        nos, inf = chapas[nb].areas_de_influencia()
        for k, s in zip(nos, inf):
            pa = lg.ponto(chapas[na], malha.nos[k], n * a.t / 2)
            if pa is not None:
                pb = lg.Ponto(np.full((1, 4), k), np.array([[1.0, 0, 0, 0]]), -n * b.t / 2)
                mapa.contatos.append(L.novo(pa, pb, _base(n), lg.Lei(0.0, E * s / ((a.t + b.t) / 2), 0.0)))
    for q in g.encostos:
        mapa.encostos[q.nome] = _encosto(g, chapas, L, q)
    for b in g.parafusos:
        mapa.parafusos[b.nome] = _parafuso(g, chapas, L, b)
    for borda in _bordas(g):
        mapa.soldas.update(_borda_soldada(g, chapas, L, borda))
    for x in g.extremos:
        if x.segue:
            c = continuacao(g, malha, areas, x)
            L.mola_de_modo(c.nos, c.modo, c.mola * c.a * c.gj)
    if g.base:
        _apoiar_no_concreto(g, chapas[g.base.placa], malha, L, mapa)
    return L.fechar(), mapa


def _encosto(g: Ligacao, chapas, L: lg.Ligadores, q: Encosto) -> list[int]:
    """Ligadores só de compressão ao longo da linha, com o braço do plano médio de cada peça até ela."""
    n = max(2, round(float(np.linalg.norm(q.b - q.a)) / PASSO_SOLDA))
    dl, eixos, r = float(np.linalg.norm(q.b - q.a)) / n, _base(np.asarray(q.eixo, float)), []

    def ponto(nome: str, x: np.ndarray, sentido: int) -> lg.Ponto:
        p = g.peca(nome)
        beira = max(float((c - x) @ eixos[0]) * -sentido for pol in p.poligonos for c in pol)          # da linha à ponta da peça, que não chega até ela
        plano = p.projetar(x + sentido * (abs(beira) + 1e-4) * eixos[0])
        k = lg.ponto(chapas[nome], plano[None], x - plano)
        if k is None:
            raise LigacaoInvalida(f"a peça «{nome}» não chega ao {q.nome[:1].lower()}{q.nome[1:]}")
        return k
    for i in range(n):
        x = q.a + (i + 0.5) / n * (q.b - q.a)
        r.append(L.novo(ponto(q.na, x, -1), ponto(q.de, x, 1), eixos, lg.Lei(0.0, g.e * 1000 * dl, 0.0)))
    return r


def area_centrada(q: Encosto, forcas: np.ndarray) -> float:
    """mm² do encosto que têm o centro na resultante das `forcas`, dadas em trechos iguais de `a` a `b`. Com a compressão num canto, só essa parte resiste: a tensão
    se distribui por igual nela e o equilíbrio se mantém (D-4270)."""
    total = float(forcas.sum())
    if total <= 0:
        return q.area
    onde = float(forcas @ (np.arange(len(forcas)) + 0.5)) / len(forcas) / total        # de 0, em `a`, a 1, em `b`
    return q.area * 2 * min(onde, 1 - onde)


def _apoiar_no_concreto(g: Ligacao, chapa: lg.Chapa, malha: mm.MalhaGerada, L: lg.Ligadores, mapa: _Mapa) -> None:
    """O bloco como apoio elástico só à compressão, os chumbadores como tirantes e o cortante no elemento escolhido (D-3056)."""
    b, E, t = g.base, g.e * 1000, g.base.t / 1000
    solo = lambda nos: lg.Ponto(nos, np.zeros(nos.shape), np.zeros(3))  # noqa: E731
    eixo = _base(Z)
    kc = b.rigidez_do_concreto(g.peca(b.placa).aco.fy)
    nos, inf = chapa.areas_de_influencia()
    for k, s in zip(nos, inf):
        n4 = np.full((1, 4), k)
        placa = lg.Ponto(n4, np.array([[1.0, 0, 0, 0]]), -t / 2 * Z)
        corte = 0.01 * kc * s if b.cortante == bp.ATRITO else 0.0                        # mole, para não prender a placa no plano dela
        mapa.concreto.append((L.novo(solo(n4), placa, eixo, lg.Lei(0.0, kc * s, corte)), int(k), float(s)))
    ang = 2 * np.pi * (np.arange(8) + 0.39) / 8
    for c in b.chumbadores:
        d, (lado, ta), (ft_rd, fv_rd, fub) = c.d / 1000, c.arruela, c.resistencia
        # entre a borda do furo e a da arruela especial; nos chumbadores da EN 1992-4, a da porca, como nos parafusos (D-3058)
        raio = 0.5 * (c.furo / 2000 + max(0.75 * d, c.furo / 2000)) if c.ancoragem else (c.furo + lado) / 4000
        p = lg.ponto(chapa, c.centro + raio * (np.cos(ang)[:, None] * eixo[1] + np.sin(ang)[:, None] * eixo[2]), t / 2 * Z)
        # alongam-se 8·d no concreto (EN 1993-1-8, 6.2.6.12), nos chumbadores da EN 1992-4 com a barra cheia; e, com a área da
        # rosca, a argamassa, a placa, a arruela e meia porca
        dentro = c.ancoragem.alongado / 1000 if c.ancoragem else 8 * d / 0.75
        if c.ancoragem and c.ancoragem.tipo == anc.QUIMICO:
            dentro /= 0.75                                                                  # a haste do químico é roscada em todo o comprimento
        fora = 0.4 * d + (b.argamassa + b.t + ta) / 1000
        puxa = L.novo(solo(p.nos), p, eixo, lg.Lei(E * 1e-6 * lig.area_bruta(c.d) / (dentro + fora / 0.75), 0.0, 0.0, fy_abre=ft_rd))
        # o cortante entra no plano médio: a flexão do chumbador até a arruela já está na resistência (6.7.2.5)
        corta = L.novo(solo(p.nos), replace(p, e=np.zeros(3)), eixo, lg.Lei(0.0, 0.0, 8 * d * d * fub * 1000 / 0.016,
                                                                           fy_corte=fv_rd)) if b.cortante == bp.ARRUELAS else None
        mapa.chumbadores[c.nome] = puxa, corta
    if b.cortante == bp.CHAVE:
        fundo = -(t / 2 + (b.chave.altura + b.argamassa) / 2000)                          # no meio do concreto que a placa comprime
        for y0 in (-1, 1, *((-1j, 1j) if b.chave.cruz else ())):                          # a outra placa da cruz corre em X
            y = b.chave.largura / 2000 * (np.arange(4) + 0.5) / 4
            p = lg.ponto(chapa, np.column_stack([np.imag(y0) * y, np.real(y0) * y, 0 * y]), fundo * Z)
            mapa.chave.append(L.novo(solo(p.nos), p, eixo, lg.Lei(0.0, 0.0, 10 * kc * b.lx * b.ly / 1e6)))
    L.solo = [int(k) for k in nos]


def _parafuso(g: Ligacao, chapas, L: lg.Ligadores, b: Parafuso) -> tuple[int, list[int]]:
    """A haste une a média das chapas de fora no círculo do meio do apoio da cabeça; o corte, cada par de chapas vizinhas."""
    E, c, d = g.e * 1000, lig.classe(b.classe), b.d / 1000
    eixo = _base(np.asarray(b.eixo, float))
    n = eixo[0]
    ang = 2 * np.pi * (np.arange(8) + 0.39) / 8
    raio = 0.5 * ((b.d + b.folga) / 2000 + 0.75 * d)                                    # entre a borda do furo e a da cabeça (1,5·d)
    circulo = raio * (np.cos(ang)[:, None] * eixo[1] + np.sin(ang)[:, None] * eixo[2])
    pecas = [g.peca(k) for k in b.pecas]
    centros = [p.projetar(np.asarray(b.centro, float), n) for p in pecas]
    cabeca, porca = pontas_do_parafuso(g, b)
    k_uniao = FROUXA if set(b.pecas) & set(g.sem_carga) else 1.0
    vaos = [q.peca.t if (q := g.calco(*x)) else 0.0 for x in pairwise(b.pecas)]           # com calço, o corte age no meio dele
    perde = lig.reducao_do_calco(1000 * sum(vaos))

    def ponto(k: int, lado: float) -> lg.Ponto:
        vao = vaos[k if lado > 0 else k - 1] if 0 <= (k if lado > 0 else k - 1) < len(vaos) else 0.0
        q = lg.ponto(chapas[b.pecas[k]], centros[k] + circulo, n * lado * (pecas[k].t + vao) / 2)
        if q is None:
            raise LigacaoInvalida(f"o parafuso {b.nome} cai fora da peça «{b.pecas[k]}»")
        return q
    # comprimento: pacote, duas arruelas e metade da cabeça e da porca (EN 1993-1-8, Tabela 6.11)
    haste = float(np.linalg.norm(porca - cabeca)) + 2 * 0.19 * d + 0.72 * d
    resist_t, resist_v = lig.tracao(0, b.d, c).rd, lig.corte(0, b.d, c, 1, b.rosca_no_plano).rd
    h = L.novo(ponto(0, 1), ponto(len(pecas) - 1, -1), eixo, lg.Lei(k_uniao * E * 0.75e-6 * lig.area_bruta(b.d) / haste, 0.0, 0.0, fy_abre=resist_t))
    cortes = []
    resist_v *= lig.fator_da_pega(pega_livre(g, b), b.d)
    for k in range(len(pecas) - 1):
        flex = 1 / (8 * d * d * c.fub * 1000 / 0.016)                                   # a tabela dá filas de dois parafusos: metade; kb no máximo
        for p in (pecas[k], pecas[k + 1]):
            flex += 1 / (12 * d * 1.25 * min(1.5 * p.t / 0.016, 2.5) * p.aco.fu * 1000)
        cortes.append(L.novo(ponto(k, 1), ponto(k + 1, -1), eixo, lg.Lei(0.0, 0.0, k_uniao / flex, fy_corte=perde * resist_v)))
    return h, cortes


def pega_livre(g: Ligacao, b: Parafuso) -> float:
    """mm da face da cabeça à da porca, com a folga que houver entre as peças; 0 no protendido, em que a pega não conta (6.3.7)."""
    if b.atrito > 0:
        return 0.0
    n = np.asarray(b.eixo, float) / np.linalg.norm(b.eixo)
    a, z = g.peca(b.pecas[0]), g.peca(b.pecas[-1])
    return 1000 * (float(n @ (z.projetar(np.asarray(b.centro, float), n) - a.projetar(np.asarray(b.centro, float), n))) + (a.t + z.t) / 2)


def pontas_do_parafuso(g: Ligacao, b: Parafuso) -> tuple[np.ndarray, np.ndarray]:
    """Os pontos das faces de fora onde assentam a cabeça e a porca; `LigacaoInvalida` se o parafuso não pode ser posto ali."""
    c = lig.classe(b.classe)
    if b.atrito > 0:
        try:
            lig.protensao(b.d, c)
        except ValueError as erro:
            raise LigacaoInvalida(str(erro)) from erro
    if len(b.pecas) < 2:
        raise LigacaoInvalida(f"o parafuso {b.nome} atravessa menos de duas peças")
    if b.d > c.d_max + 0.05:
        raise LigacaoInvalida(f"a classe {c.nome} vai até {c.d_max:.1f} mm de diâmetro; o parafuso {b.nome} tem {b.d:.1f} mm".replace(".", ","))
    n = np.asarray(b.eixo, float) / np.linalg.norm(b.eixo)
    pecas = [g.peca(k) for k in b.pecas]
    centros = [p.projetar(np.asarray(b.centro, float), n) for p in pecas]
    pos = [float(n @ x) for x in centros]
    if sorted(pos) != pos:
        raise LigacaoInvalida(f"as peças do parafuso {b.nome} não estão na ordem em que ele as atravessa")
    cabeca, porca = centros[0] - n * pecas[0].t / 2, centros[-1] + n * pecas[-1].t / 2
    _caber(g, b, cabeca, -n)
    _caber(g, b, porca, n)
    return cabeca, porca


def _sem_choque(g: Ligacao) -> None:
    """Recusa parafusos perpendiculares cuja cabeça ou porca ocupa o mesmo lugar: três intervalos, nos dois eixos e na direção comum."""
    lista = []
    for c in g.base.chumbadores if g.base else ():
        for p in g.pecas:                                                                 # a arruela especial tem de assentar na placa
            if p.nome not in c.pecas and _regiao_perto(p, c.centro, c.arruela[0] / 2000, (g.base.t + c.arruela[1] + 1.5 * c.d) / 1000):
                raise LigacaoInvalida(f"a arruela do chumbador {c.nome} bate na peça «{p.nome}»: afaste-o dela")
    for b in g.parafusos:
        n, d = np.asarray(b.eixo, float) / np.linalg.norm(b.eixo), b.d / 1000
        cabeca, porca = pontas_do_parafuso(g, b)
        lista.append((b.nome, n, cabeca, float(n @ cabeca) - 0.8 * d, float(n @ porca) + 0.8 * d, 0.866 * d))
    for k, (nome, n, c, ini, fim, r) in enumerate(lista):
        for outro, n2, c2, ini2, fim2, r2 in lista[:k]:
            if abs(n @ n2) < 0.01 and ini < n @ c2 + r2 and fim > n @ c2 - r2 and ini2 < n2 @ c + r and fim2 > n2 @ c - r and \
                    abs(np.cross(n, n2) @ (c - c2)) < r + r2:
                raise LigacaoInvalida(f"os parafusos {outro} e {nome} batem um no outro: afaste as colunas")


def _regiao_perto(p: Peca, c: np.ndarray, raio: float, ate: float) -> bool:
    """A peça em pé sobre a placa de base passa a menos de `raio` do eixo vertical por `c`, abaixo do nível `ate`?"""
    from shapely.geometry import LineString, Point
    pes = [LineString([x[:2] for x in (a, b)]) for pol in map(partial(_abaixo, z=ate), p.poligonos) for a, b in zip(pol, np.roll(pol, -1, axis=0))
           if np.linalg.norm((a - b)[:2]) > 1e-9]
    return any(x.distance(Point(c[0], c[1])) < raio + p.t / 2 for x in pes)


def _abaixo(pol: np.ndarray, z: float) -> np.ndarray:
    """O polígono cortado no nível `z`: a parte de baixo."""
    saida = []
    for a, b in zip(pol, np.roll(pol, -1, axis=0)):
        if a[2] <= z:
            saida.append(a)
        if (a[2] - z) * (b[2] - z) < 0:
            saida.append(a + (b - a) * (z - a[2]) / (b[2] - a[2]))
    return np.array(saida).reshape(-1, 3)


def _caber(g: Ligacao, b: Parafuso, face: np.ndarray, fora: np.ndarray) -> None:
    """Recusa a cabeça ou a porca (hexágono de 1,5·d entre faces, 0,8·d de altura) que bate noutra peça."""
    from shapely.geometry import LineString
    d = b.d / 1000
    for p in g.pecas:
        n = p.normal
        if p.nome in b.pecas or abs(n @ fora) > 0.999:
            continue
        r, e, o = _regiao(p)
        pontos = [face + fora * d * k for k in (0.05, 0.8)]
        if min(abs(float(n @ (q - o))) for q in pontos) < p.t / 2 + 0.866 * d and \
                r.distance(LineString([(q - o) @ e[:2].T for q in pontos])) < 0.866 * d:
            raise LigacaoInvalida(f"a cabeça ou a porca do parafuso {b.nome} bate na peça «{p.nome}»")


def _bordas(g: Ligacao) -> list[list[Solda]]:
    """As soldas agrupadas pela borda em que estão: mesma peça, contra a mesma face e na mesma reta."""
    grupos: list[list[Solda]] = []
    for s in g.soldas:
        a, b = np.asarray(s.a, float), np.asarray(s.b, float)
        comp = float(np.linalg.norm(b - a))
        if comp < 1e-3 or s.garganta <= 0:
            raise LigacaoInvalida(f"a solda «{s.nome}» não tem comprimento ou garganta")
        t = (b - a) / comp
        for q in grupos:
            if (q[0].de, q[0].na) == (s.de, s.na) and max(np.linalg.norm(np.cross(t, np.asarray(x, float) - a)) for x in (q[0].a, q[0].b)) < 1e-6:
                q.append(s)
                break
        else:
            grupos.append([s])
    return grupos


def de_borda(g: Ligacao, s: Solda) -> bool:
    """O cordão corre na borda de uma peça deitada na outra?"""
    return abs(float(g.peca(s.de).normal @ g.peca(s.na).normal)) > 0.999


def _borda_soldada(g: Ligacao, chapas, L: lg.Ligadores, lista: list[Solda]) -> dict[str, list[tuple[list[int], float, float]]]:
    """Um tirante por estação une a borda à face, com a rotação em torno do cordão (duas molas, a ± meia espessura mais meia garganta). A
    força dele divide-se entre os cordões presentes ali, na proporção das gargantas, como no programa de referência. O binário entre as
    duas molas (o momento da chapa em torno do cordão) fica fora da conferência, contra a segurança (D-3053), a não ser nos cordões
    com `binario`, em que cada um leva a mola do lado dele. Devolve, por cordão, (molas, comprimento, parcela) de cada estação, em ordem.
    No filete de borda, com `de` deitada em `na`, há uma mola só: a peça gira no cordão, e o contato entre as duas é que a apoia (D-3422).
    Sem contato entre elas, a mola fica na raiz do cordão, no canto das duas faces (D-3352)."""
    s0 = lista[0]
    de, na, a = g.peca(s0.de), g.peca(s0.na), np.asarray(s0.a, float)
    t1 = np.asarray(s0.b, float) - a
    t1 = t1 / np.linalg.norm(t1)
    no_canto = canto(g, s0)
    seno = math.sin(math.radians(no_canto.diedro))          # na face, a peça inclinada ocupa mais que a espessura
    trechos = [sorted(float(t1 @ (np.asarray(x, float) - a)) for x in (s.a, s.b)) for s in lista]
    fora = np.asarray(s0.lado, float)
    fora = fora / np.linalg.norm(fora)
    deitada = de_borda(g, s0)
    na_raiz = deitada and not any({s0.de, s0.na} == set(c) for c in g.contatos)
    saida: dict[str, list[tuple[list[int], float, float]]] = {s.nome: [] for s in lista}
    rigidez = (FROUXA if {s0.de, s0.na} & set(g.sem_carga) else 1.0) * RIGIDEZ_SOLDA * g.e * 1000
    cortes = sorted({round(c, 7) for t in trechos for c in t})
    for c0, c1 in zip(cortes, cortes[1:]):
        aqui = [s for s, t in zip(lista, trechos) if t[0] < (c0 + c1) / 2 < t[1]]
        if not aqui or c1 - c0 < 1e-6:
            continue
        garganta = sum(s.garganta for s in aqui)
        k = max(1, round((c1 - c0) / PASSO_SOLDA))
        dl, braco = (c1 - c0) / k, de.t / 2 / seno + max(s.garganta for s in aqui) / 2000
        for j in range(k):
            x = a + t1 * (c0 + dl * (j + 0.5))
            n = x - na.projetar(x)
            n = n / np.linalg.norm(n) if np.linalg.norm(n) > 1e-6 else na.normal
            pontos = []
            for e in (fora * braco, -fora * braco) if not deitada else (0.0 * fora,) if na_raiz else (fora * max(s.garganta for s in aqui) / 2000,):
                pa, pb = lg.ponto(chapas[s0.na], x + e, n * na.t / 2), lg.ponto(chapas[s0.de], x, e - n * de.t / 2 if deitada else e)
                if pa is not None and pb is not None:
                    pontos.append((pa, pb))
                elif sai := next((s.nome for s in aqui if np.asarray(s.lado, float) @ e >= 0), ""):     # o cordão tem de caber; o outro lado, não
                    raise LigacaoInvalida(f"a solda «{sai}» sai da peça «{s0.na if pa is None else s0.de}»")
            r = rigidez * dl * len(aqui) / len(pontos)
            molas = [L.novo(pa, pb, _base(n, t1), lg.Lei(r, r, r)) for pa, pb in pontos]
            for s in aqui:
                if s.binario and len(aqui) == len(molas) == 2:
                    saida[s.nome].append((molas[:1] if np.asarray(s.lado, float) @ fora > 0 else molas[1:], dl, 1.0))
                else:
                    saida[s.nome].append((molas, dl, s.garganta / garganta))
    return saida


# ------------------------------------------------------------------------------------------------ cargas
def no_corte(x: Extremo, esforcos) -> np.ndarray:
    """(6,) nos eixos da barra: os esforços dados em `aplicacao`, levados ao corte."""
    F, M = np.asarray(esforcos[:3], float), np.asarray(esforcos[3:], float)
    apl = x.origem if x.aplicacao is None else np.asarray(x.aplicacao, float)
    return np.concatenate([F, M + np.cross(np.asarray(x.eixos, float) @ (apl - x.origem), F)])


def reacao(g: Ligacao, nos: np.ndarray, quads: np.ndarray, peca: np.ndarray, x: Extremo, reacoes: np.ndarray) -> np.ndarray:
    """(6,) nos eixos da barra presa: o que o resto dela aplica na ligação, no centro do corte, com os sinais dos esforços."""
    dela = np.unique(quads[np.isin(peca, [i for i, p in enumerate(g.pecas) if p.barra == x.barra])])
    eixos = np.asarray(x.eixos, float)
    no = dela[np.abs((nos[dela] - x.origem) @ eixos[0]) < 1e-6]
    F, M = reacoes[no, :3], reacoes[no, 3:]
    return np.concatenate([eixos @ F.sum(axis=0), eixos @ (M + np.cross(nos[no] - x.origem, F)).sum(axis=0)])


def _nos_do_corte(malha: mm.MalhaGerada, x: Extremo) -> np.ndarray:
    return np.abs((malha.nos - x.origem) @ np.asarray(x.eixos, float)[0]) < NO_PLANO


@dataclass
class Continuacao:
    """D-4374: o resto da barra de seção aberta, além do corte, como barra comprida de Vlasov com torção constante T. Nela φ′ = T/(G·J) + C·e^(−x/a), com
    a² = E·Cw/(G·J), e o bimomento no corte é B = E·Cw·C/a = a·G·J·φ′ − a·T: uma mola no empenamento, a·G·J, e a carga −a·T (AISC Design Guide 9, seção 2 e
    apêndice C). Assim o empenamento que chega à ligação não depende de onde a barra foi cortada. Na emenda, `mola` e `carga` corrigem as duas parcelas."""
    nos: np.ndarray
    modo: np.ndarray                                        # (n, 3): ∫ω·N dA ÷ Cw em cada nó, no eixo da barra; Σ modo·u = −φ′
    a: float                                                # m
    gj: float                                               # kN·m²
    centro: tuple[float, float]                             # m, o centro de torção, do ponto `origem` do extremo, nos eixos y e z dele
    mola: float = 1.0
    carga: float = 1.0

    def forcas(self, x: Extremo, esforcos) -> np.ndarray:
        """(n, 3) kN, do bimomento −a·T, vezes `carga`."""
        (_, vy, vz), (mx, _, _) = np.split(no_corte(x, esforcos), 2)
        y, z = self.centro
        return -self.carga * self.a * (mx - y * vz + z * vy) * self.modo


def na_emenda(daqui: float, de_la: float) -> tuple[float, float]:
    """D-4375: o que multiplica a mola a·G·J e a carga a·T no corte para a emenda receber o que recebe quando a torção entra na viga em cima dela, o maior
    bimomento: duas barras compridas, com T de um lado e −T do outro, em que φ′ = ±(T/(G·J) − B/(a·G·J)). `daqui` e `de_la`: de cada corte à emenda, ÷ a.
    Na análise o outro lado leva T e tem o empenamento preso no corte: na emenda, φ′ = (1 − 1/cosh)·T/(G·J) + tanh·B/(a·G·J). O lado carregado compensa a
    diferença, e a abertura entre as duas pontas fica igual à do caso real, para qualquer rigidez da emenda. Vale com os dois cortes a distâncias parecidas, como as
    emendas daqui se montam: com e^(2·daqui) > e^(2·de_la) + 2 a mola teria de ser negativa, fica em zero e o bimomento sai menor."""
    q, r, u = 2 - math.tanh(de_la), 3 - 1 / math.cosh(de_la), math.exp(daqui)
    m, d = (q - 1) / (q + 1) * u * u, (r - 1) / (q + 1) * u
    return max(0.0, 1 - m) / (1 + m), (1 - m + 2 * d) / (1 + m)


def continuacao(g: Ligacao, malha: mm.MalhaGerada, areas: dict[str, list[int]], x: Extremo) -> Continuacao:
    r = np.asarray(x.eixos, float)
    cantos: list[np.ndarray] = []

    def canto_em(p: np.ndarray) -> int:
        q = (p - x.origem) @ r[1:].T
        for i, c in enumerate(cantos):
            if np.linalg.norm(c - q) < 1e-6:
                return i
        cantos.append(q)
        return len(cantos) - 1
    paredes = [(canto_em(a), canto_em(b), t) for a, b, t in _cortes(g, x, espessura=True)]
    s = propriedades_linha_media([tuple(c) for c in cantos], paredes)
    no = _nos_do_corte(malha, x)
    modo = np.zeros(len(malha.nos))
    yz = (malha.nos - x.origem) @ r[1:].T
    for i, j, t in paredes:
        # os nós da parede, em ordem; a área setorial varia em linha reta nela
        d = cantos[j] - cantos[i]
        k = yz - cantos[i]
        s_, fora = k @ d / (d @ d), np.abs(k[:, 0] * d[1] - k[:, 1] * d[0]) / np.linalg.norm(d)
        nela = np.flatnonzero(no & (fora < NO_PLANO) & (s_ > -1e-6) & (s_ < 1 + 1e-6))
        nela = nela[np.argsort(s_[nela])]
        w, c = s.omega[i] + (s.omega[j] - s.omega[i]) * s_[nela], np.diff(s_[nela]) * np.linalg.norm(d) * t / 6
        np.add.at(modo, nela[:-1], c * (2 * w[:-1] + w[1:]))
        np.add.at(modo, nela[1:], c * (w[:-1] + 2 * w[1:]))
    nos = np.flatnonzero(modo)
    gj = 1000 * g.e / 2.6 * s.j
    a = math.sqrt(1000 * g.e * s.cw / gj)
    return Continuacao(nos, modo[nos, None] / s.cw * r[0], a, gj, (s.xc, s.yc), *(na_emenda(*(v / a for v in x.emenda)) if x.emenda else ()))


def _cargas(g: Ligacao, malha: mm.MalhaGerada, areas: dict[str, list[int]], x: Extremo, esforcos) -> np.ndarray:
    """Forças nos nós do corte da barra (6·nós,) equivalentes aos esforços: N, My e Mz como tensões lineares na seção; Vy, Vz e Mx pelas
    paredes, na direção de cada uma (as mesas levam Vy e a alma, Vz)."""
    f = np.zeros((len(malha.nos), 3))
    r = np.asarray(x.eixos, float)
    F, M = np.split(no_corte(x, esforcos), 2)
    no = _nos_do_corte(malha, x)
    ar, esp = [], []
    for p in g.pecas:
        if p.barra == x.barra:
            q = malha.quads[np.isin(malha.area, areas[p.nome])]
            for i in range(4):
                par = np.column_stack([q[:, i], q[:, (i + 1) % 4]])
                par = par[no[par].all(axis=1)]
                ar.append(par)
                esp.append(np.full(len(par), p.t))
    ar, esp = np.concatenate(ar), np.concatenate(esp)
    if not len(ar):
        raise LigacaoInvalida(f"nenhuma peça da barra «{x.barra}» chega ao extremo dela")
    nos = np.repeat(ar, 2, axis=0).reshape(-1, 2)                                            # dois pontos de Gauss por aresta
    s = np.tile([0.5 - 0.5 / math.sqrt(3), 0.5 + 0.5 / math.sqrt(3)], len(ar))
    dr = (malha.nos[ar[:, 1]] - malha.nos[ar[:, 0]]) @ r.T
    comp = np.linalg.norm(dr, axis=1)
    w, tg = np.repeat(comp * esp / 2, 2), np.repeat(dr / comp[:, None], 2, axis=0)
    y = ((malha.nos[nos[:, 0]] * (1 - s)[:, None] + malha.nos[nos[:, 1]] * s[:, None]) - x.origem) @ r.T
    b = np.column_stack([np.ones(len(y)), y[:, 2], -y[:, 1]])                               # σ·(1, z, −y) → N, My, Mz
    sig = b @ np.linalg.lstsq((b * w[:, None]).T @ b, np.array([F[0], M[1], M[2]]), rcond=None)[0]
    c = np.column_stack([tg[:, 1], tg[:, 2], y[:, 1] * tg[:, 2] - y[:, 2] * tg[:, 1]])       # τ ao longo da parede → Vy, Vz, Mx
    c /= (1.0, 1.0, np.abs(y).max())
    k = 3 if np.linalg.matrix_rank(c, 1e-6 * np.linalg.norm(c, 2)) == 3 else 2                  # a cantoneira: ver a torção adiante
    tau = c[:, :k] @ np.linalg.lstsq((c * w[:, None]).T[:k] @ c[:, :k], np.array([F[1], F[2], M[0] / np.abs(y).max()])[:k], rcond=None)[0]
    local = np.column_stack([sig * w, tau * w * tg[:, 1], tau * w * tg[:, 2]])
    falta = np.concatenate([F - local.sum(axis=0), M - np.cross(y, local).sum(axis=0)])
    # as paredes que se cruzam num ponto só, como as da cantoneira, não levam torção em volta dele: ela entra torcendo cada chapa
    torcao = falta[3] if k == 2 else 0.0
    falta[3] -= torcao
    if np.abs(falta).max() > 1e-6 * max(1.0, np.abs(F).max(), np.abs(M).max()):
        raise LigacaoInvalida(f"a seção da barra «{x.barra}» no extremo não resiste a algum dos esforços dados")
    fg = local @ r
    for j in range(2):
        np.add.at(f, nos[:, j], fg * (s if j else 1 - s)[:, None])
    m = np.zeros_like(f)
    if abs(torcao) > 1e-6 * max(1.0, np.abs(F).max(), np.abs(M).max()):
        parte = w * np.repeat(esp, 2) ** 2                                                  # J de cada chapa: L·t³/3
        for j in range(2):
            np.add.at(m, nos[:, j], (torcao * parte / parte.sum() * (s if j else 1 - s))[:, None] * r[0])
    if x.segue:
        c = continuacao(g, malha, areas, x)
        f[c.nos] += c.forcas(x, esforcos)
    return np.concatenate([f, m], axis=1).ravel()


# ------------------------------------------------------------------------------------------------ cálculo
def malhar(g: Ligacao) -> tuple[mo.Modelo, dict[str, list[int]], mm.MalhaGerada, np.ndarray]:
    """O modelo, as áreas de cada peça, a malha e o índice da peça de cada elemento; também confere os parafusos, para a prévia da tela."""
    if not g.pecas:
        raise LigacaoInvalida("a ligação não tem peças")
    _sem_choque(g)
    try:
        m, areas = _modelo(g)
        malha = mm.gerar(m)
    except mo.ModeloInvalido as erro:
        raise LigacaoInvalida(str(erro)) from erro
    peca = np.zeros(len(malha.quads), int)
    for i, p in enumerate(g.pecas):
        peca[np.isin(malha.area, areas[p.nome])] = i
    return m, areas, malha, peca


class _Juntas(ThreadPoolExecutor):
    """MT.1: as análises de uma ligação, uma por caso e a da rigidez, não dependem umas das outras e correm juntas. O acompanhamento segue a
    ordem dos casos: mostra o primeiro que falta, e o que acabou antes da vez dele sai inteiro quando ela chega. Quando uma falha ou o
    acompanhamento cancela, as outras param no passo seguinte da carga."""

    def __init__(self, casos: list[str], avanco) -> None:
        super().__init__(max(1, min(2 * len(casos), JUNTAS, (os.cpu_count() or 2) - 1)))
        self.avanco, self.partes, self.faltam, self.trava, self.fim = avanco, dict.fromkeys(casos, 0.0), list(casos), threading.Lock(), False

    def aviso(self, caso: str):
        def avisar(parte: float) -> None:
            with self.trava:
                if self.fim:
                    raise CancelledError
                self.partes[caso] = max(parte, self.partes[caso])
                while self.faltam:
                    c = self.faltam[0]
                    if self.avanco:
                        self.avanco(c, self.partes[c])
                    if self.partes[c] < 1.0:
                        break
                    del self.faltam[0]
        avisar.outra = lambda _parte: avisar(0.0)
        return avisar

    def __exit__(self, tipo, *resto):
        self.fim = tipo is not None
        self.shutdown(cancel_futures=self.fim)
        return False


def calcular(g: Ligacao, avanco=None, rigidez: bool = True) -> Resultado:
    """Todos os casos. `avanco(caso, parte)` acompanha a carga. Sem `rigidez`, fica de fora a análise à parte dela, que nenhuma conferência usa."""
    if g.base is None and not any(x.preso for x in g.extremos):
        raise LigacaoInvalida("nenhuma ponta de barra está presa: marque a barra portante")
    m, areas, malha, peca = malhar(g)
    try:
        acos = {p.aco.nome: pl.AcoPlastico(p.aco.fy / GAMA_A1, g.e / 1000) for p in g.pecas}
        L0, mapa = _ligar(g, malha, areas)

        def levar(esforcos: list[tuple[Extremo, np.ndarray]], **k) -> tuple:
            f = sum((_cargas(g, malha, areas, x, e) for x, e in esforcos), np.zeros(6 * len(malha.nos)))
            L = L0.sem_carga()
            return nl.calcular(m, "Q", acos, g.limite, malha=malha, ligadores=L, forcas=f, precisao=0.01, **k), L

        def analisar(caso: str, aviso) -> tuple:
            carga = [(x, np.asarray(x.esforcos[caso], float)) for x in g.extremos if not x.preso and any(x.esforcos.get(caso, ()))]
            if not carga:
                raise LigacaoInvalida(f"o caso «{caso}» não tem esforços")
            # a rigidez é ao momento: com cortante no caso, mede-se numa análise à parte, sem ele (D-3230)
            com_momento, com_cortante = (any(e[i:j].any() for _, e in carga) for i, j in ((4, 6), (1, 3)))
            puro = [(x, e * [1, 0, 0, 1, 1, 1]) for x, e in carga if x.barra not in g.contraventos]          # o giro que a diagonal causa não é o do momento
            le_giro = com_momento and rigidez and g.mede_rigidez
            a_parte = le_giro and (com_cortante or len(puro) < len(carga))
            sem_cortante = juntas.submit(levar, puro, sondas=SONDAS, avanco=aviso.outra) if a_parte else None
            r, L = levar(carga, modos=g.flambagem, sondas=SONDAS,
                         flambar=np.flatnonzero(np.any([_nos_do_corte(malha, x) for x in g.extremos], axis=0)), avanco=aviso)
            aviso(1.0)                                               # também a que para antes da carga toda
            return r, L, puro, sem_cortante, le_giro

        casos = []
        with um_fio_de_algebra(), _Juntas(g.casos, avanco) as juntas:
            feitos = [juntas.submit(analisar, c, juntas.aviso(c)) for c in g.casos]
            for caso, feito in zip(g.casos, feitos):
                r, L, puro, sem_cortante, le_giro = feito.result()
                trajeto = sem_cortante.result()[0].trajeto if sem_cortante is not None else r.trajeto if le_giro else []
                vm, eps = _nos_elementos(g, r)
                casos.append(ResultadoCaso(caso, r.fator, r.parada, r.u, vm, eps, _forcas_parafusos(g, L.forca, mapa), _forcas_soldas(g, L.forca, mapa),
                                           r.reacoes, float(-L.forca[mapa.contatos, 0].sum()) if mapa.contatos else 0.0,
                                           {k: float(-L.forca[v, 0].sum()) for k, v in mapa.encostos.items()},
                                           {q.nome: area_centrada(q, -L.forca[mapa.encostos[q.nome], 0]) for q in g.encostos},
                                           _forcas_da_base(g, malha, L.forca, mapa) if g.base else None,
                                           _rigidezes(g, malha, puro, trajeto),
                                           [ModoFlambagem(a, _peca_que_flamba(g, malha, peca, v), v) for a, v in r.flambagem],
                                           [_etapa_da_carga(g, malha, mapa, e) for e in r.trajeto]))
    except mo.ModeloInvalido as erro:
        raise LigacaoInvalida(str(erro)) from erro
    return Resultado(g, malha.nos, malha.quads, peca, casos, _verificar(g, peca, casos))


def _nos_elementos(g: Ligacao, r: nl.Resultado | nl.Etapa) -> tuple[np.ndarray, np.ndarray]:
    """(MPa, deformação total) de cada elemento, a maior das duas faces."""
    return r.von_mises.max(axis=(1, 2)) / 1000, (r.deformacao_plastica + r.von_mises / 1000 / g.e).max(axis=(1, 2))


def _etapa_da_carga(g: Ligacao, malha: mm.MalhaGerada, mapa: _Mapa, e: nl.Etapa) -> EtapaDaCarga:
    base = _forcas_da_base(g, malha, e.ligadores, mapa) if g.base else None
    return EtapaDaCarga(e.fator, e.u, *_nos_elementos(g, e), {k: b.tracao for k, b in _forcas_parafusos(g, e.ligadores, mapa).items()} |
                        ({k: t for k, (t, _) in base.chumbadores.items()} if base else {}), base.pressao if base else None, e.reacoes)


def _rigidezes(g: Ligacao, malha: mm.MalhaGerada, carga: list[tuple[Extremo, np.ndarray]], trajeto: list[nl.Etapa]) -> list[rl.Rigidez]:
    """Uma por barra carregada e por plano em que ela tem momento. `carga` não tem cortante."""
    r = []
    secao = lambda x: rl.secao_do_corte(_cortes(g, x, True), x.origem, np.asarray(x.eixos, float))  # noqa: E731
    for x, dados in carga:
        if not trajeto or not dados[4:].any():
            continue
        s, eixos = secao(x), np.asarray(x.eixos, float)
        no = x.origem if x.aplicacao is None else np.asarray(x.aplicacao, float)
        portantes = []
        for q in (y for y in g.extremos if y.preso):
            if not portantes:
                no = q.origem + q.eixos[0] * (q.eixos[0] @ (no - q.origem))                 # o nó fica no eixo da barra que o segura
            portantes.append((secao(q), np.asarray(q.eixos, float), q.origem))
        barras = rl.giro_das_barras(s, eixos, no, x.origem, no_corte(x, dados), portantes, g.e * 1000,
                                    [(np.asarray(y.eixos, float), y.origem, no_corte(y, d)) for y, d in carga if y is not x])
        corte = np.flatnonzero(_nos_do_corte(malha, x))
        giros = [(e.fator, rl.giro_do_corte(malha.nos[corte], e.u[corte], x.origem, eixos) - e.fator * barras) for e in trajeto]
        fy = min(p.aco.fy for p in g.pecas if p.barra == x.barra) * 1000
        for k, plano, inercia, w in ((1, rl.XZ, s.iy, s.wy), (2, rl.XY, s.iz, s.wz)):
            m = dados[3 + k]
            if abs(m) < rl.MOMENTO_MINIMO * w * fy:
                continue
            curva = [(abs(m) * p, float(gi[k]) * math.copysign(1, m)) for p, gi in giros]
            sj = [q / fi if fi > 1e-12 else math.inf for q, fi in curva]
            vao = x.vao or g.vao
            ei = g.e * 1000 * inercia / vao
            rigida = (rl.LIMITE_RIGIDA_BASE if g.base else rl.LIMITE_RIGIDA) * ei
            medida = not s.desviada and all(fi > -rl.GIRO_CONTRARIO * q / rigida for q, fi in curva)
            r.append(rl.Rigidez(x.barra, plano, vao, *curva[-1], sj[-1], sj[0], rigida,
                                rl.LIMITE_ROTULADA * ei, [(0.0, 0.0), *((fi, q) for q, fi in curva)], medida))
    return r


def _conferencia_da_flambagem(fator: float) -> lig.Conferencia:
    return lig.Conferencia(FLAMBAGEM, "EN 1993-1-5, 10", fator, FATOR_MINIMO, "", False)


def _peca_que_flamba(g: Ligacao, malha: mm.MalhaGerada, peca: np.ndarray, forma: np.ndarray) -> str:
    fora = [float(np.abs(forma[np.unique(malha.quads[peca == i]), :3] @ p.normal).max()) for i, p in enumerate(g.pecas)]
    return g.pecas[int(np.argmax(fora))].nome


def _forcas_parafusos(g: Ligacao, f: np.ndarray, mapa: _Mapa) -> dict[str, EsforcoParafuso]:
    r = {}
    for b in g.parafusos:
        haste, cortes = mapa.parafusos[b.nome]
        eixo = _base(np.asarray(b.eixo, float))
        v = f[cortes, 1:] @ eixo[1:]                                                     # de cada plano, no sistema global: B puxa A com +v
        furo, vetor = {}, {}
        for k, nome in enumerate(b.pecas):
            na_peca = (v[k] if k < len(v) else 0) - (v[k - 1] if k else 0)
            q = float(np.linalg.norm(na_peca))
            vetor[nome] = na_peca
            furo[nome] = q, _lf(g, g.peca(nome), b, na_peca / q) if q > 1e-9 else math.inf
        r[b.nome] = EsforcoParafuso(max(0.0, float(f[haste, 0])), float(np.linalg.norm(v, axis=1).max()), furo, vetor)
    return r


def _forcas_da_base(g: Ligacao, malha: mm.MalhaGerada, f: np.ndarray, mapa: _Mapa) -> bp.EsforcoBase:
    quais, nos, area = (np.array(x) for x in zip(*mapa.concreto))
    n = np.maximum(-f[quais, 0], 0.0)
    p = n / np.maximum(area, 1e-12)
    campo = np.zeros(len(malha.nos))
    campo[nos] = p / 1000
    total = float(n.sum())
    xy = malha.nos[nos, :2]
    centro = n @ xy / total if total > 1e-9 else np.zeros(2)
    na_chave = np.zeros(2)
    if g.base.cortante == bp.CHAVE:
        na_chave = f[mapa.chave, 1:].sum(axis=0) @ _base(Z)[1:, :2]
        v = float(np.linalg.norm(na_chave))
    else:                                                                                 # a torção gasta atrito no raio médio da pressão
        polo, raio = centro, float(n @ np.linalg.norm(xy - centro, axis=1)) / max(total, 1e-9)
        if total < bp.FORCA_NULA or raio < 0.03:                                          # sem contato, ou num ponto só: vale a placa toda
            polo = area @ xy / area.sum()
            raio = float(area @ np.linalg.norm(xy - polo, axis=1) / area.sum())
        r, q = xy - polo, f[quais, 1:] @ _base(Z)[1:, :2]
        torcao = abs(float((r[:, 0] * q[:, 1] - r[:, 1] * q[:, 0]).sum()))
        v = float(np.linalg.norm(q.sum(axis=0))) + torcao / raio
    return bp.EsforcoBase(total, (float(centro[0]), float(centro[1])), float(n @ p) / total / 1000 if total > 1e-9 else 0.0, float(p.max()) / 1000, campo,
                          {k: (max(0.0, float(f[i, 0])), 0.0 if j is None else float(np.linalg.norm(f[j, 1:]))) for k, (i, j) in mapa.chumbadores.items()},
                          v, {k: tuple(f[j, 1:] @ _base(Z)[1:, :2]) for k, (_, j) in mapa.chumbadores.items() if j is not None},
                          tuple(abs(float(x)) for x in na_chave))


def _lf(g: Ligacao, p: Peca, b: Parafuso, direcao: np.ndarray) -> float:
    """mm: da borda do furo à borda mais próxima da peça, em qualquer direção (como a referência, D-3237), ou ao furo vizinho na direção em que a haste
    empurra a chapa, o que for menor."""
    _, e, _ = _regiao(p)
    lista = furos(g, p)
    c0, d0 = next((c, d) for c, d, n in lista if n == b.nome)
    v = direcao @ e[:2].T
    v = v / max(np.linalg.norm(v), 1e-12)
    dist = _ate_a_borda(g, p, c0)
    for c, d, n in lista:
        if n != b.nome:
            w = (c - c0) @ e[:2].T
            s, t = float(w @ v), abs(float(w[0] * v[1] - w[1] * v[0]))
            if s > 0 and t < d / 2:
                dist = min(dist, s - math.sqrt(d * d / 4 - t * t))
    return 1000 * (dist - d0 / 2)


def na_parede_do_tubo(g: Ligacao, s: Solda) -> bool:
    """O cordão da chapa de nó no banzo ou pilar em tubo (D-3522)."""
    return g.apoio is not None and s.na == g.apoio.face or any(s.na in q.paredes for q in g.da_norma)


def _forcas_soldas(g: Ligacao, f: np.ndarray, mapa: _Mapa) -> dict[str, EsforcoSolda]:
    """A resultante no trecho mais carregado de cada cordão, com o comprimento de média dele."""
    r = {}
    for s in g.soldas:
        est = mapa.soldas[s.nome]
        pos = np.concatenate([[0.0], np.cumsum([dl for _, dl, _ in est])])
        ac = np.concatenate([np.zeros((1, 3)), np.cumsum([f[molas].sum(axis=0) * k for molas, _, k in est], axis=0)])
        w = min(s.media or g.media_solda, pos[-1])
        ini = np.unique(np.clip(np.concatenate([pos, pos - w]), 0.0, pos[-1] - w))
        soma = np.column_stack([np.interp(ini + w, pos, c) - np.interp(ini, pos, c) for c in ac.T])
        # o ângulo muda a resistência: governa o trecho de maior aproveitamento
        mod = np.linalg.norm(soma, axis=1)
        seno = np.sqrt(np.maximum(0.0, 1 - (soma[:, 1] / np.maximum(mod, 1e-12)) ** 2))
        j = int(np.argmax(mod if na_parede_do_tubo(g, s) else mod / (1 + 0.5 * seno ** 1.5)))
        r[s.nome] = EsforcoSolda(float(mod[j]), 1000 * w, math.degrees(math.asin(min(1.0, seno[j]))))
    return r


# ------------------------------------------------------------------------------------------------ conferências
def _verificar(g: Ligacao, peca: np.ndarray, casos: list[ResultadoCaso]) -> list[Verificacao]:
    r: list[Verificacao] = []
    for c in casos:
        if c.fator < 1.0:
            r.append(Verificacao("Perfis", "Ligação", c.caso, lig.Conferencia("Parte da carga que a ligação leva: " + c.parada, "", 100.0,
                                                                              100 * c.fator, "%")))
        for i, p in enumerate(g.pecas):
            eps = float(c.deformacao[peca == i].max(initial=0.0))
            vm = float(c.von_mises[peca == i].max(initial=0.0))
            r.append(Verificacao("Perfis" if p.grupo == PERFIL else "Chapas", p.nome, c.caso, lig.Conferencia(
                DEFORMACAO, "", 100 * eps, 100 * g.limite, "%", passos=(
                    lig.Passo("σvM", vm, "MPa"), lig.Passo("fyd", p.aco.fy / GAMA_A1, "MPa"), lig.Passo("t", 1000 * p.t, "mm")))))
        if c.flambagem:
            modo = c.flambagem[0]
            r.append(Verificacao("Perfis" if g.peca(modo.peca).grupo == PERFIL else "Chapas", modo.peca, c.caso, _conferencia_da_flambagem(modo.fator)))
        for b in g.parafusos:
            f, k, ts, pega = c.parafusos[b.nome], lig.classe(b.classe), 1000 * sum(x.peca.t for x in g.calcos_de(b)), pega_livre(g, b)
            confs = [lig.tracao(f.tracao, b.d, k), lig.corte(f.corte, b.d, k, 1, b.rosca_no_plano, pega, ts),
                     lig.combinados(f.tracao, f.corte, b.d, k, b.rosca_no_plano, pega, ts)]
            furo = [lig.contato(q, min(lf, 1e4), b.d, 1000 * g.peca(n).t, g.peca(n).aco.fu, ts) for n, (q, lf) in f.contato.items()]
            confs.append(max(furo, key=lambda x: x.aproveitamento))
            if b.atrito > 0:
                confs.append(lig.deslizamento(f.corte, f.tracao, b.d, k, b.atrito))
            r += [Verificacao("Parafusos", b.nome, c.caso, x) for x in confs]
        for nome, x in rasgamento.verificar(g, {b: f.no_furo for b, f in c.parafusos.items()}):
            r.append(Verificacao("Perfis" if g.peca(nome).grupo == PERFIL else "Chapas", nome, c.caso, x))
        for q in g.encostos:
            r.append(Verificacao("Perfis", q.de, c.caso, lig.contato_usinado(c.encostos[q.nome], c.areas_de_contato[q.nome], min(g.peca(q.de).aco.fy, g.peca(q.na).aco.fy))))
        for s in g.soldas:
            f = c.soldas[s.nome]
            r.append(Verificacao("Soldas", s.nome, c.caso, lig.filete(f.forca, f.trecho, s.garganta, f.teta, s.fw, na_parede_do_tubo(g, s))))
        r += [Verificacao(grupo, nome, c.caso, x) for tirante in g.tirantes for grupo, nome, x in tirante.verificar(c.caso)]
        r += _verificar_tubos(g, c.caso)
        r += [Verificacao(grupo, nome, c.caso, x) for q in g.da_norma for grupo, nome, x in q.verificar(g, c)]
        if g.apoio:
            r += [Verificacao("Perfis", g.apoio.face, c.caso, x) for x in pt.verificar(g.apoio.parede, *g.apoio.forcas(g, c.caso))]
        if g.base:
            r += [Verificacao(grupo, nome, c.caso, x) for grupo, nome, x in bp.verificar(g.base, c.base)]
    return r + _disposicao(g)


PAREDE_DO_TUBO, SECAO_RASGADA, RASGAMENTO = "Parede do tubo junto da solda", "Seção rasgada do tubo", "Rasgamento da chapa junto do tubo"


def _verificar_tubos(g: Ligacao, caso: str) -> list[Verificacao]:
    """As resistências pela norma da ponta rasgada (D-3520). A tração e a flambagem da chapa e a solda saem da malha."""
    r = []
    for q in g.tubos:
        n = next(x for x in g.extremos if x.barra == q.barra).esforcos[caso][0]
        onde = {PAREDE_DO_TUBO: ("Perfis", q.parede), SECAO_RASGADA: ("Perfis", q.parede), RASGAMENTO: ("Chapas", q.na)}
        r += [Verificacao(*onde[x.titulo], caso, x) for x in cn.da_barra(q.chapa, q.ponta, max(n, 0.0), max(-n, 0.0)) if x.titulo in onde and x.sd > 0]
    return r


def abaixo_do_minimo(g: Ligacao) -> list[tuple[str, float]]:
    """As barras cuja maior força de cálculo, entre os casos, fica abaixo da mínima do 6.1.5.2 da NBR 8800: (nome, força em kN). Conta como força a resultante de
    N e V ou, se maior, a do binário dos momentos nas mesas (D-3233). Na barra que passa pelo apoio vale a ponta mais carregada."""
    r: dict[str, float] = {}
    for x in g.extremos:
        if x.preso or not x.esforcos or any(q.barra == x.barra for q in g.tirantes):       # o 6.1.5.2 dispensa as barras redondas
            continue
        pontos = np.concatenate([q for p in g.pecas if p.barra == x.barra for q in p.poligonos])
        hy, hz = (float(np.ptp(pontos @ x.eixos[k])) or math.inf for k in (1, 2))
        f = max(max(math.hypot(*e[:3]), abs(e[4]) / hz + abs(e[5]) / hy) for e in x.esforcos.values())
        r[x.barra] = max(f, r.get(x.barra, 0.0))
    return [(barra, f) for barra, f in r.items() if f < FORCA_MINIMA - 1e-9]


def _disposicao(g: Ligacao) -> list[Verificacao]:
    """Espaçamentos, bordas e pernas: não dependem do caso."""
    r = []
    for b in g.parafusos:
        s, e, t = math.inf, math.inf, min(1000 * g.peca(n).t for n in b.pecas)
        for n in b.pecas:
            p = g.peca(n)
            lista = furos(g, p)
            c0 = next(c for c, _, nome in lista if nome == b.nome)
            s = min([s] + [1000 * float(np.linalg.norm(c - c0)) for c, _, nome in lista if nome != b.nome])
            e = min(e, 1000 * _ate_a_borda(g, p, c0))
        confs = [lig.distancia_a_borda(e, b.d), lig.distancia_maxima_a_borda(e, t)]
        if s < math.inf:
            confs += [lig.espacamento_minimo(s, b.d), lig.espacamento_maximo(s, t)]
        r += [Verificacao("Parafusos", b.nome, "", x) for x in confs]
    for s in g.soldas:
        r.append(Verificacao("Soldas", s.nome, "", lig.conferir_perna(s.perna, 1000 * min(g.peca(s.de).t, g.peca(s.na).t))))
        if de_borda(g, s):
            r.append(Verificacao("Soldas", s.nome, "", lig.perna_maxima(s.perna, 1000 * g.peca(s.de).t)))
    if g.apoio:
        r += [Verificacao("Perfis", g.apoio.face, "", x) for x in pt.disposicoes(g.apoio.parede)]
    r += [Verificacao("Perfis", q.parede, "", pt.do_rasgado(q.fora, q.ponta.tubo.parede)) for q in g.tubos]
    r += [v for q in g.da_norma for v in q.disposicoes(g)]
    if g.base:
        r += [Verificacao("Concreto" if nome == "Bloco" else "Chumbadores", nome, "", c) for nome, c in bp.disposicoes(g.base)]
    return r
