"""Conjuntos da estrutura metálica como a fábrica os recebe (MET.22d): a peça vista de cima, de lado e de baixo, com os trechos lisos
interrompidos, os cortes hachurados, as cotas encadeadas e acumuladas e a marca de cada chapa. Sem Qt.

A mesma prancha serve às peças já detalhadas e às que os critérios montam: as duas chegam aqui como corpos nos eixos da peça (s ao longo
dela, u na largura, v na altura), em mm.
"""
from __future__ import annotations

import copy
import math
from collections import Counter
from dataclasses import dataclass, field
from itertools import pairwise
from types import SimpleNamespace
from typing import NamedTuple

import numpy as np

from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb
from estructo.aco import pecas_exatas as px
from estructo.aplicacoes import metalica_apoios as ma
from estructo.aplicacoes import metalica_barra_dobrada as mbd
from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_esticador as met
from estructo.aplicacoes import metalica_perfis_dos_conjuntos as mpc
from estructo.aplicacoes import metalica_pilar as mpl
from estructo.aplicacoes import metalica_trelica_lida as mtd
from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes.metalica_folha import (
    CHAPAS,
    CONJUNTOS,
    N_CHAPA,
    N_CORTE,
    N_EIXO,
    N_FURO,
    N_OCULTA,
    N_PERFIL,
    N_QUADRO,
    N_SOLDA,
    N_SUBTITULO,
    SUBTITULO_MM,
    TRACO_PONTO,
    _documento,
    _espalhar,
    _Folha,
    _largura,
    _mm,
    _tracejar,
    _unicos,
    letra,
)
from estructo.aplicacoes.sapata_desenho import N_COTA
from estructo.desenho import documento as dd
from estructo.desenho.cotas_metalica import ACUMULADAS, COTA
from estructo.desenho import folha as fl
from estructo.desenho import furos_metalica as sf
from estructo.geometria import chapa_dobrada as cd
from estructo.geometria import vista_de_solidos as vs
from estructo.geometria.canto_do_recorte import arco
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.elementos import DesenhoPlanta

ESCALAS = (5, 10, 15, 20, 25, 30, 40, 50, 75, 100)
VISTA_MM = 860.0                 # o comprimento da vista no papel, no máximo
CHAPA_MM = 240.0
ALTA_MM = 640.0                  # a do pilar, em pé
CURTA_MM = 100.0                 # a vista com trechos interrompidos não fica menor do que isto
LIVRE_NA_A1 = ((600.0, 560.0), (790.0, 350.0))       # ao lado e acima do carimbo
CORTES_AO_LADO_MM = 620.0        # a vista até isto leva os cortes à direita; mais comprida, embaixo
MARGEM_MM = 14.0                 # o que fica de peça lisa de cada lado do que se detalha
VAO_MM = 3.0                     # do trecho interrompido
INTEIRA = -1.0                   # MET.30e: a peça toda, sem interrupção
LISA_MIN_MM = 10.0               # MET.30e: da peça lisa de cada lado, por menor que seja o comprimento escolhido
ENTRE_DEGRAUS = 80.0            # mm: referências mais perto do que isto, na escada, são uma
MESMO_GRUPO = 300.0              # mm: chapas e furos do mesmo corte
ES, EU, EV = np.eye(3)
FILA_MM = 7.0                    # entre as filas de cotas
APOIO_MM = 11.0                  # da ponta da viga ao eixo do apoio, no papel
FOLGA_MARCAS_MM = 9.0            # da peça à primeira fila, para as marcas


# --- a peça -----------------------------------------------------------------------------------------------------------
@dataclass
class Desenho:
    corpos: list                              # [vs.Corpo]; o primeiro é o perfil principal
    nomes: list                               # a marca de cada um («» se não tem)
    furos: list                               # [(ponto, direção, ø, corpo)]
    acabado: tuple[float, float]
    do_perfil: tuple[float, float]
    vertical: bool
    simples: bool = False                     # só o perfil, de eixo a eixo
    uma_ponta: bool = False                   # MET.34b: simples, com uma das pontas já cortada pela ligação
    escada: bool = False                      # muitas partes: sem as linhas encobertas nem os cortes
    interrupcao: tuple[float, float] | None = None       # MET.30e: (largura do vão, mm de papel; quanto da peça aparece, mm dela; 0: automático; INTEIRA)
    zero: float | None = None                 # MET.30b: de onde se contam as acumuladas do pedaço de uma peça; None: do começo do perfil
    paredes: list = field(default_factory=list)          # mm da parede de cada corpo que é tubo, 0 nos outros
    curva: object = None                      # AS.4c: `peca_curva.CurvaDaPeca`
    faces: list = field(default_factory=list)            # as faces de cada corpo já com a normal, para os furos encobertos

    def __post_init__(self) -> None:
        self.paredes = self.paredes or [0.0] * len(self.corpos)
        self.faces = [(c, f, n) for c in self.corpos for f in c.faces for n in [vs.normal(f)]]

    @property
    def perfis(self) -> list:
        """Os da peça principal; na chapa com cantoneiras soldadas (AS.6b), só a chapa: elas são o que se solda nela."""
        return self.corpos[:1] if self.na_chapa else [c for c in self.corpos if c.tipo == pd.PERFIL]

    @property
    def na_chapa(self) -> bool:
        return self.corpos[0].tipo == pd.CHAPA

    def principal(self, c) -> bool:
        return c is self.corpos[0] if self.na_chapa else c.tipo == pd.PERFIL

    @property
    def quebrada(self) -> bool:
        """A viga de mais de um perfil, em ângulo."""
        return not self.escada and len(self.perfis) > 1


def da_peca(o, peca) -> Desenho:
    if isinstance(peca, px.Exata):
        g = peca.geometria
        partes = [p for p in g.peca.partes if p.faces and p.tipo in (pd.PERFIL, pd.CHAPA)]
        marca = {id(p): o.f.chapas[c] for p, c in g.chapas} | {id(p): p.marca for p, _c in g.perfis}
        furos = [(np.array(f[:3], float), np.array(f[3:6], float), f[6], k) for k, p in enumerate(partes) for f in p.furos]
        avulsa = peca.elemento not in (pd.PILAR, pd.VIGA)
        varios = partes[0].tipo == pd.PERFIL and sum(p.tipo == pd.PERFIL for p in partes) > 1
        if partes[0].tipo == pd.CHAPA:                       # o perfil soldado na chapa não tem marca: diz qual é e o comprimento
            marca |= {id(p): p.marca or f"{x.nome} C={_mm(x.comprimento)}" for p, x in g.perfis}
        return Desenho([mc.corpo_detalhado(p) for p in partes], [marca[id(p)] for p in partes], furos, g.acabado,
                       g.acabado if varios else g.do_perfil, peca.elemento == pd.PILAR, escada=avulsa and varios and g.curva is None, curva=g.curva,
                       paredes=[_parede(p.nome) if p.tipo == pd.PERFIL else 0.0 for p in partes])
    eixo = {"s": ES, "u": EU, "v": EV}
    p = pf.perfil(peca.perfil)
    furos = [(np.array([x.s, x.u, x.v if peca.variacao else _na_mesa(p, x)]), np.array(peca.direcao_do_furo(x)), x.d, 0) for x in peca.furos] + \
            [(np.array([x.s, x.u, x.v]), eixo[x.eixo], x.d, k) for k, q in enumerate(peca.partes, 1) for x in q.furos]
    return Desenho([mc.corpo_do_perfil(peca), *(mc.corpo_da_parte(q) for q in peca.partes)], ["", *(o.f.marca_da_chapa(q) for q in peca.partes)],
                   furos, peca.acabado, (peca.s0, peca.s1), peca.elemento == fb.PILAR, peca.eixo_a_eixo, getattr(peca, "uma_ponta", False), curva=peca.curva, paredes=[_parede(peca.perfil), *(0.0 for _q in peca.partes)])


def _parede(nome: str) -> float:
    p = pf.perfil(nome) if nome in pf.catalogo() else None
    return p.tw if p and p.forma in ("TC", "TR") else 0.0


def secao_cortada(faces, parede: float) -> list[tuple[list, list]]:
    """[(contorno, vazios)] do que o plano corta de um perfil. O tubo maciço no modelo ganha o vazio dele; o que já vem oco traz o contorno de dentro à parte."""
    from shapely.geometry import Polygon
    saida = []
    for q in sorted((Polygon(x) for x in faces), key=lambda q: -q.area):
        if dono := next((x for x in saida if Polygon(x[0]).contains(q.representative_point())), None):
            dono[1].append(list(q.exterior.coords)[:-1])
        else:
            saida.append((list(q.exterior.coords)[:-1], []))
    for contorno, vazios in saida:
        dentro = Polygon(contorno).buffer(-parede, join_style="mitre") if parede and not vazios else None
        if dentro is not None and dentro.geom_type == "Polygon" and not dentro.is_empty:
            vazios.append(list(dentro.exterior.coords)[:-1])
    return saida


def _na_mesa(p, x) -> float:
    return math.copysign(p.h / 2 - pf.mesa_do_lado(p, x.v)[1] / 2, x.v) if x.eixo == "v" else x.v


# --- os trechos lisos ---------------------------------------------------------------------------------------------------
@dataclass
class Trechos:
    """O que se tira da peça para ela caber: `lugar` leva o mm dela ao mm desenhado."""
    a: float
    b: float
    cortes: list = field(default_factory=list)           # [(de, até)]
    vao: float = 0.0

    def lugar(self, s: float) -> float:
        fora = 0.0
        for a, b in self.cortes:
            if s >= b:
                fora += b - a - self.vao
            elif s > a:
                fora += (s - a) * (1 - self.vao / (b - a))
        return s - fora

    @property
    def comprimento(self) -> float:
        return self.lugar(self.b) - self.lugar(self.a)

    def curta(self, escala: int) -> bool:
        """Interrompida, com pouca peça no papel. O vão mais largo que o normal não conta como peça."""
        return bool(self.cortes) and (self.comprimento - len(self.cortes) * max(self.vao - VAO_MM * escala, 0.0)) / escala < CURTA_MM

    @property
    def aparece(self) -> float:
        """Quanto da peça se vê (mm dela)."""
        return self.b - self.a - sum(b - a for a, b in self.cortes)

    @property
    def fica(self) -> list[tuple[float, float]]:
        lim = [self.a, *(x for c in self.cortes for x in c), self.b]
        return list(zip(lim[::2], lim[1::2]))


def _ocupa(d: Desenho) -> list[tuple[float, float]]:
    """Onde a peça não segue igual, ao longo dela."""
    ocupa = [(d.acabado[0], d.do_perfil[0]), (d.do_perfil[1], d.acabado[1]), *((p[0], p[0]) for p, *_x in d.furos)]
    for c in d.corpos:
        q = c.arestas
        if not d.principal(c) or d.na_chapa:
            ocupa.append((float(c.caixa[0][0]), float(c.caixa[1][0])))
            continue
        v = q[:, 1] - q[:, 0]
        ao_longo = np.linalg.norm(v[:, 1:], axis=1) < 1.0
        ocupa += [(float(min(x[0][0], x[1][0])), float(max(x[0][0], x[1][0]))) for x in q[~ao_longo]]
        ocupa += [(float(s), float(s)) for x in q[ao_longo] for s in (x[0][0], x[1][0])]
    return sorted(ocupa)


def _lisa_escolhida(d: Desenho, escala: int) -> float:
    """MET.30e: a peça lisa de cada lado das interrupções (mm dela) para aparecer o comprimento escolhido, igual em todas. Entre a menor e
    esse comprimento, o maior que não passa dele: a interrupção que tiraria menos que o próprio vão não se desenha."""
    vao, ocupa = d.interrupcao[0] * escala, _ocupa(d)
    de, ate = LISA_MIN_MM * escala, max(d.acabado[1] - d.acabado[0], LISA_MIN_MM * escala)
    for _ in range(40):
        m = (de + ate) / 2
        de, ate = (m, ate) if _interrompida(d, ocupa, m, vao, vao).aparece <= d.interrupcao[1] + 1e-6 else (de, m)
    return de


def trechos(d: Desenho, escala: int, margem_mm: float = MARGEM_MM, inteira: Desenho | None = None) -> Trechos:
    """Interrompe só onde a peça segue igual: sem chapa, furo, recorte ou perfil em ângulo. `inteira`: a peça de que `d` é um pedaço."""
    vao_mm, mostrada = d.interrupcao or (VAO_MM, 0.0)
    vao = vao_mm * escala
    if mostrada == INTEIRA:
        return Trechos(*d.acabado, [], vao)
    if mostrada:
        toda = inteira or d
        lisa = _lisa_escolhida(toda, escala)
        cortes = _interrompida(toda, _ocupa(toda), lisa, vao, vao).cortes
        (a, b), folga = d.acabado, LISA_MIN_MM * escala      # o pedaço se interrompe onde a peça, sem perder as pontas dele
        dentro = [(max(x, a + folga), min(y, b - folga)) for x, y in cortes]
        return Trechos(a, b, [(x, y) for x, y in dentro if y - x >= vao], vao)
    margem = margem_mm * escala
    return _interrompida(d, _ocupa(d), margem, vao, 2 * margem + vao)


def _interrompida(d: Desenho, ocupa, margem: float, vao: float, menor: float) -> Trechos:
    """`margem`: a peça lisa de cada lado; `menor`: o que se tira, no mínimo, para valer a interrupção."""
    juntos: list[list] = []
    for a, b in ((a - margem, b + margem) for a, b in ocupa):
        if juntos and a - juntos[-1][1] < menor:
            juntos[-1][1] = max(juntos[-1][1], b)
        else:
            juntos.append([a, b])
    return Trechos(*d.acabado, [(x[1], y[0]) for x, y in pairwise(juntos)], vao)


def projecao(nome: str, direita, cima, o, caixa, faixas=(), eixo: str = "", passos=(), **dados) -> dict:
    """MET.30b: como uma vista leva a peça (s, u, v em mm) ao desenho (m). `passos`: na direção `eixo`, [coordenada do desenho, mm]; na outra
    direção, `o` é o lugar do zero. `faixas`: de que a que objeto gerado ela vai."""
    return {"nome": nome, "direita": [round(float(x), 6) + 0.0 for x in direita], "cima": [round(float(x), 6) + 0.0 for x in cima],
            "o": [round(float(x), 6) for x in o], "k": 1.0, "caixa": [round(float(x), 5) for x in caixa], "eixo": eixo, "passos": [list(x) for x in passos],
            "faixas": [list(x) for x in faixas], **dados}


def ancoras(d: Desenho) -> dict:
    """MET.30b: onde estão as partes e os furos da peça de que o desenho saiu, para o que se escreveu à mão seguir a peça quando ela muda."""
    def r(v) -> float:
        return round(float(v), 1) + 0.0
    return {"corpos": [[n, c.tipo, *(r(x) for q in c.caixa for x in q)] for c, n in zip(d.corpos, d.nomes)],
            "furos": [[k, *(r(x) for x in p), r(ø)] for p, _d, ø, k in d.furos]}


def ancoras_da_chapa(c, marca: str) -> dict:
    def r(*v) -> list[float]:
        return [round(float(x), 1) + 0.0 for x in v]
    return {"corpos": [[marca, pd.CHAPA, *r(0.0, 0.0, 0.0, c.largura, c.altura, c.t)]], "furos": [[0, *r(x, y, 0.0, ø)] for x, y, ø in c.furos],
            "cantos": [r(x, y, 0.0) for x, y in c.contorno]}


# --- uma vista ----------------------------------------------------------------------------------------------------------
class Vista:
    """A peça projetada, com s na horizontal (deitada) ou para cima (em pé); a origem fica em (x0, y0) da folha."""

    def __init__(self, f: _Folha, d: Desenho, tr: Trechos, outro: np.ndarray, x0: float, y0: float, por_tras: bool = False) -> None:
        self.f, self.d, self.tr, self.outro = f, d, tr, outro
        self.alongados: dict = {}                            # AS.7c: furo oblongo de frente → os centros, no papel
        self.em_pe = d.vertical
        self.sentido = -1.0 if por_tras and not self.em_pe else 1.0          # a deitada vista por trás tem o começo à direita
        self.direita, self.cima = (outro, ES) if self.em_pe else (self.sentido * ES, outro)
        self.para = np.cross(self.direita, self.cima)
        self.x0, self.y0 = x0, y0
        self.oc = mv.Ocupado()
        self.com_ocultas = not d.escada
        self.apoios: list = []                               # MET.37: [(lugar na folha, s na peça)] dos eixos dos apoios, fora de escala

    def p(self, s: float, w: float) -> tuple[float, float]:
        z = self.tr.lugar(s) - self.tr.lugar(self.tr.a) if self.sentido > 0 else self.tr.lugar(self.tr.b) - self.tr.lugar(s)
        a, b = (w, z) if self.em_pe else (z, w)
        return self.x0 + a / 1000.0, self.y0 + b / 1000.0

    def largura(self, corpos=None) -> tuple[float, float]:
        q = np.concatenate([np.array(c.caixa) @ self.outro for c in corpos or self.d.corpos])
        return float(q.min()), float(q.max())

    def desenhar(self) -> None:
        f, tr = self.f, self.tr
        ls = vs.vista(self.d.corpos, self.direita, self.cima, (), max(0.5, mv.QUADRO_MM * f.escala), ocultas=(lambda c: True) if self.com_ocultas else None)
        ls = mv.sem_coladas(ls, mv.JUNTO_MM * f.escala)
        k = 1 if self.em_pe else 0
        if self.sentido < 0:                                 # de volta a s, como nas outras vistas
            ls = [vs.Linha((-x.a[0], x.a[1]), (-x.b[0], x.b[1]), x.oculta, x.cortada, x.corpo) for x in ls]
        for x in ls:
            a, b = (x.a, x.b) if x.a[k] <= x.b[k] else (x.b, x.a)
            for s0, s1 in tr.fica:
                lo, hi = max(a[k], s0), min(b[k], s1)
                if hi < lo or hi - lo < 1e-6 < b[k] - a[k]:
                    continue
                n = b[k] - a[k]
                w = [a[1 - k] + (b[1 - k] - a[1 - k]) * ((s - a[k]) / n if n > 1e-6 else t) for t, s in ((0.0, lo), (1.0, hi))]
                p, q = self.p(lo, w[0]), self.p(hi, w[1])
                if math.dist(p, q) < 0.05 * f.mm:
                    continue
                if x.oculta:
                    _tracejar(f, N_OCULTA, p, q, mv.TRACO_CURTO)
                else:
                    f.prim(mv.NIVEL_DO_TIPO.get(x.corpo.tipo, N_PERFIL), "Linha", [p, q])
                self.oc.reta(p, q)
        w0, w1 = self.largura(self.d.perfis)
        for a, b in tr.cortes:
            for s in (a, b):
                self._interrupcao(s, w0, w1)
        self._furos()

    def do_editor(self) -> dict:
        """MET.30: como a vista leva o desenho à peça, para as cotas escritas no editor: o lugar de cada ponta dos trechos que ficaram."""
        s0, s1 = float(self.tr.a), float(self.tr.b)
        w0, w1 = self.largura()
        (xa, ya), (xb, yb) = self.p(s0, w0), self.p(s1, w1)
        k = 1 if self.em_pe else 0
        passos = [[round(float(self.p(s, 0.0)[k]), 6), round(float(s), 2)] for s in (x for t in self.tr.fica for x in t)]
        passos = sorted([*passos, *([round(float(x), 6), round(float(s), 2)] for x, s in self.apoios)]) if self.apoios else passos
        return {"caixa": [round(float(v), 5) for v in (min(xa, xb), min(ya, yb), max(xa, xb), max(ya, yb))], "eixo": "y" if self.em_pe else "x", "k": 1.0,
                "passos": passos if self.tr.cortes or self.apoios else []}

    def projecao(self, nome: str, faixas) -> dict:
        """MET.30b: a vista inteira, para levar qualquer ponto do desenho à peça e de volta (`metalica_projecao`)."""
        v = self.do_editor()
        k = 1 if self.em_pe else 0
        passos = sorted([round(float(self.p(s, 0.0)[k]), 6), round(self.sentido * float(s), 2)] for s in (x for t in self.tr.fica for x in t))
        passos = sorted([*passos, *([round(float(x), 6), round(float(s), 2)] for x, s in self.apoios)])
        return projecao(nome, self.direita, self.cima, (self.x0, self.y0), v["caixa"], faixas, eixo=v["eixo"], passos=passos)

    def pecas(self, soldas: dict) -> list[dict]:
        """MET.30: a marca e o lugar de cada corpo na vista, para marcar as peças no editor; `soldas`: {marca: especificação}."""
        saida, vistos = [], set()
        for c, nome in zip(self.d.corpos, self.d.nomes):
            w0, w1 = self.largura([c])
            (xa, ya), (xb, yb) = self.p(float(c.caixa[0][0]), w0), self.p(float(c.caixa[1][0]), w1)
            caixa = [round(float(v), 4) for v in (min(xa, xb), min(ya, yb), max(xa, xb), max(ya, yb))]
            if nome and (nome, *caixa) not in vistos:
                vistos.add((nome, *caixa))
                saida.append({"marca": nome, "tipo": "Chapa" if c.tipo == pd.CHAPA else "Perfil", "caixa": caixa,
                              **({"solda": s} if (s := soldas.get(nome) or soldas.get(nome.partition(" C=")[0])) else {})})
        return saida

    def _interrupcao(self, s: float, w0: float, w1: float) -> None:
        """A linha fina com o raio no meio, um pouco para fora da peça."""
        f, e = self.f, self.f.escala
        m, fora, z = (w0 + w1) / 2, 1.5 * e, 1.2 * e
        pts = [self.p(s, w0 - fora), self.p(s, m - z)]
        x, y = self.p(s, m)
        t = 0.9 * f.mm
        pts += [(x + t, y - 0.4 * z / 1000) if not self.em_pe else (x - 0.4 * z / 1000, y + t),
                (x - t, y + 0.4 * z / 1000) if not self.em_pe else (x + 0.4 * z / 1000, y - t), self.p(s, m + z), self.p(s, w1 + fora)]
        f.prim(N_OCULTA, "Polilinha", pts)
        self.oc.reta(pts[0], pts[-1])

    def _furos(self) -> None:
        """De frente, o círculo com o símbolo do diâmetro; de lado, as duas geratrizes e o eixo que atravessa a chapa."""
        feitos, self.alongados = set(), {}
        for p, dire, ø, k in self.d.furos:
            s, w = float(p[0]), float(p @ self.outro)
            frente = abs(float(dire @ self.para)) > 0.9
            chave = (round(s), round(w), frente, round(ø))
            if chave in feitos:
                continue
            if frente:
                feitos.add(chave)
                encoberto = self._encoberto(p, k)
                if encoberto and self.d.escada:
                    continue
                x, y = self.p(s, w)
                eixo = np.array(self.p(s + 1.0, w)) - (x, y)
                furo(self.f, (x, y), ø, encoberto, eixo=eixo)
                r = getattr(ø, "comprimento", ø) / 2000.0
                if isinstance(ø, ps.FuroAlongado) and not encoberto:
                    self.alongados.setdefault(ø, []).append((x, y))
                self.oc.caixa(x - r, y - r, x + r, y + r)
                continue
            t0, t1 = _espessura_no_furo(self.d.corpos[k], p, dire)
            e = np.array([dire @ self.direita, dire @ self.cima])
            if np.linalg.norm(e) < 0.9:
                continue
            c = np.array(self.p(s, w))
            a, b = c + e * t0 / 1000.0, c + e * t1 / 1000.0
            g = tuple(np.round((a + b) / 2, 4))
            if g in feitos:
                continue
            feitos.add(g)
            n = np.array([-e[1], e[0]]) * _no_corte(ø, dire, n_do_papel(e, self.direita, self.cima)) / 2000.0
            for m in (n, -n):
                self.f.prim(N_FURO, "Linha", [tuple(a + m), tuple(b + m)])
            fora = e * max(1.2 * self.f.mm, 0.4 * ø / 1000.0)
            self.f.prim(N_FURO, "Linha", [tuple(a - fora), tuple(b + fora)])

    def chamar_oblongos(self) -> None:
        """AS.7c: as medidas do furo oblongo do perfil, depois de as cotas tomarem o lugar delas."""
        for ø, onde in self.alongados.items():
            alvo = max(onde, key=lambda q: (q[0] + q[1], q[0]))
            mv.chamada_livre(self.f, self.oc, [f"{len(onde)} obl. {_mm(float(ø))} × {_mm(ø.comprimento)}"], alvo, raio=ø / 2000.0, nivel=N_FURO)

    def _encoberto(self, p: np.ndarray, k: int) -> bool:
        """Há uma face de outro corpo (ou a mesa de cá do próprio perfil) na frente do furo."""
        z = float(p @ self.para)
        q = np.array([p @ self.direita, p @ self.cima])
        for c, f, n in self.d.faces:
            if float(n @ self.para) ** 2 < 0.25 or float((f @ self.para).max()) < z + (45.0 if c is self.d.corpos[k] else 1.0):
                continue
            if _dentro(np.column_stack([f @ self.direita, f @ self.cima]), q):
                return True
        return False


def _dentro(poli: np.ndarray, q: np.ndarray) -> bool:
    x, y = poli[:, 0], poli[:, 1]
    x1, y1 = np.roll(x, -1), np.roll(y, -1)
    m = (y > q[1]) != (y1 > q[1])
    return bool(m.any()) and int((q[0] < x[m] + (q[1] - y[m]) * (x1[m] - x[m]) / (y1[m] - y[m])).sum()) % 2 == 1


def n_do_papel(e, direita, cima) -> np.ndarray:
    """No espaço da peça, a direção do papel perpendicular a `e`."""
    return -e[1] * np.asarray(direita, float) + e[0] * np.asarray(cima, float)


def _no_corte(ø, dire, n) -> float:
    """mm, a abertura do furo na direção `n`; `dire`: a do furo."""
    if not isinstance(ø, ps.FuroAlongado):
        return ø
    ao_longo = np.array(ES, float)
    maior = np.cross(dire, ao_longo) if ø.atravessado else ao_longo
    return ø.comprimento if abs(float(maior @ n)) > 0.7 else float(ø)


def _espessura_no_furo(c: vs.Corpo, p: np.ndarray, d: np.ndarray) -> tuple[float, float]:
    """De onde a onde, a partir de p e na direção d, o furo atravessa a chapa."""
    e = np.eye(3)[int(np.argmin(np.abs(d)))]
    x = np.cross(d, e)
    x /= np.linalg.norm(x)
    y = np.cross(d, x)
    ts = []
    for f in c.faces:
        n = vs.normal(f)
        if abs(float(n @ d)) > 0.9 and _dentro(np.column_stack([f @ x, f @ y]), np.array([p @ x, p @ y])):
            ts.append(float((f[0] - p) @ n) / float(d @ n))
    ts.sort()
    pares = [(a, b) for a, b in pairwise(ts) if b - a > 1.0]
    return min(pares, key=lambda t: abs(t[0] + t[1])) if pares else (-5.0, 5.0)


def furo(f: _Folha, c, d: float, encoberto: bool = False, rotulo: bool = True, eixo=(1.0, 0.0)) -> None:
    """`eixo`: o da peça no papel, para o furo oblongo (AS.7c)."""
    x, y = c
    if isinstance(d, ps.FuroAlongado):
        g = math.degrees(math.atan2(eixo[1], eixo[0])) + (90.0 if d.atravessado else 0.0)
        volta = cd.oblongo(x, y, float(d), d.comprimento, g)
        for a, b in zip(volta, [*volta[1:], volta[0]]):
            f.prim(N_OCULTA if encoberto else N_FURO, "Linha", [tuple(a), tuple(b)])
        for t, meio in ((math.radians(g), d.comprimento / 2000.0), (math.radians(g + 90.0), d / 2000.0)) if not encoberto else ():
            u = np.array([math.cos(t), math.sin(t)]) * (meio + 0.8 * f.mm)
            f.prim(N_FURO, "Linha", [tuple(np.array(c) - u), tuple(np.array(c) + u)])
        return
    r = d / 2000.0
    if encoberto:
        f.prim(N_OCULTA, "Círculo", [(x, y)], raio=r)
        return
    f.prim(N_FURO, "Círculo", [(x, y)], raio=r)
    _simbolo(f, c, r, d)
    if rotulo and sf.simbolo(d) is sf.SO_CRUZ:                          # fora do quadro, o diâmetro ao lado diz qual é
        f.texto(N_FURO, f"ø{_mm(d)}", (x + 1.8 * max(r, 0.5 * f.mm), y + 1.2 * f.mm), alinhar="esquerda")


def _simbolo(f: _Folha, c, r: float, d: float) -> None:
    """O miolo do furo, pelo quadro do escritório (`desenho.furos_metalica`); a cruz não fica menor que 1,6 mm no papel."""
    s = sf.simbolo(d)
    linhas, _nada = sf.tracos(s, c, max(r, 0.5 * f.mm))
    for q in linhas:
        f.prim(N_FURO, "Linha", list(q))
    cheio = sf.tracos(s, c, r)[1]
    if cheio:
        f.objetos.append(dd.ObjetoDesenho(nivel=N_FURO, anotacao=DesenhoPlanta(tipo="Hachura", pontos=cheio, padrao_hachura="Sólida", borda_hachura="Sem borda")))


# --- cotas e marcas da vista ----------------------------------------------------------------------------------------------
def _folgadas(qs: list[float], minimo: float) -> list[float]:
    """As posições sem as que ficam a menos de `minimo` da anterior; a primeira e a última ficam."""
    saida = [qs[0]]
    for q in qs[1:-1]:
        if q - saida[-1] >= minimo and qs[-1] - q >= minimo:
            saida.append(q)
    return [*saida, qs[-1]]


ACABADO = "COMPRIMENTO ACABADO DA PEÇA"


def _fila(v: Vista, valores, onde: float, pe: float, texto: str = "", acumuladas: bool = False, sentido: float = -1.0) -> None:
    """Uma corrente ao longo da peça em `onde` (m da folha, na outra direção), com as linhas de chamada saindo de `pe`."""
    f, k = v.f, 1 if v.em_pe else 0
    ss = _unicos(valores)
    pos = dict(sorted((v.p(s, 0.0)[k], s) for s in ss))
    if len(pos) < 2:
        return
    desde = len(f.objetos)
    apertadas = acumuladas and any(q2 - q0 < 7.0 * f.mm for q0, q2 in zip(sorted(pos), sorted(pos)[2:]))
    if apertadas:                                            # duas cotas curtas seguidas: só as acumuladas dizem onde é
        mv.corrente(f, _folgadas(sorted(pos), 3.5 * f.mm), onde, em_pe=v.em_pe, pes={}, oc=v.oc, medidas=pos)
        for q in pos:
            na_peca, fim = ((pe, q), (onde, q)) if v.em_pe else ((q, pe), (q, onde))
            f.chamada_da_cota(na_peca, fim)
        f.juntar(COTA, desde)
    else:
        mv.corrente(f, list(pos), onde, em_pe=v.em_pe, pes={q: pe for q in pos}, oc=v.oc, medidas=pos)
    if texto:
        a, b = min(pos), max(pos)
        if texto == ACABADO and b - a < _largura(texto, sd.TEXTO_MM) * f.mm:          # na peça curta, a frase passaria por cima das linhas de chamada
            texto = "ACABADO"
        m, w = (a + b) / 2, onde + (1.6 if v.em_pe else -1.6) * f.mm
        f.texto(N_COTA, texto, (w, m) if v.em_pe else (m, w), angulo=math.pi / 2 if v.em_pe else 0.0)
    if acumuladas:
        desde = len(f.objetos)
        lugares = _espalhar(list(pos), 2.9 * f.mm)
        for (q, s), lugar in zip(pos.items(), lugares):
            t = f"{s - (v.d.do_perfil[0] if v.d.zero is None else v.d.zero):.0f}"
            w = _largura(t, sd.TEXTO_MM) * f.mm / 2
            c = onde + sentido * (2.2 * f.mm + w)
            f.texto(N_COTA, t, (c, lugar) if v.em_pe else (lugar, c), angulo=0.0 if v.em_pe else math.pi / 2)
            if abs(lugar - q) > 0.4 * f.mm:
                fim = onde + sentido * 1.7 * f.mm
                f.prim(N_COTA, "Linha", [(onde, q), (fim, lugar)] if v.em_pe else [(q, onde), (lugar, fim)])
        f.juntar(ACUMULADAS, desde)


def _referencias(v: Vista, dos_furos: bool) -> list[float]:
    """Onde começa cada chapa que não está na ponta (e os furos do perfil de frente)."""
    d, tr = v.d, set()
    a, b = d.do_perfil
    for c in d.corpos[1:]:
        s = float(c.caixa[0][0])
        if a + 1 < s < b - 1:
            tr.add(round(s, 1))
    if dos_furos:
        tr |= {round(float(p[0]), 1) for p, dire, _ø, k in d.furos if abs(float(dire @ v.para)) > 0.9 and d.principal(d.corpos[k])}
    if d.escada:                                             # os degraus: sem as cantoneiras e as chapas coladas neles
        return [a, *(s for s in _unicos(sorted(tr), ENTRE_DEGRAUS) if a + ENTRE_DEGRAUS < s < b - ENTRE_DEGRAUS), b]
    return [a, *sorted(tr), b]


def _marcas(v: Vista, lados: bool) -> None:
    """A marca de cada chapa com a seta; as iguais no mesmo lugar juntas. `lados`: diz se está na frente ou atrás da alma (L.A. e L.P.)."""
    f, d = v.f, v.d
    grupos: dict[tuple, list] = {}
    c0 = d.corpos[0].caixa
    solta = d.quebrada or d.escada and float(c0[1][0] - c0[0][0]) < 0.75 * (d.acabado[1] - d.acabado[0])       # AS.2y: o banzo em trechos da tesoura lida
    for c, nome in zip(d.corpos, d.nomes):
        if nome and (c is not d.corpos[0] or solta):
            m = (c.caixa[0] + c.caixa[1]) / 2
            grupos.setdefault((nome, round(m[0] / 5), round(float(m @ v.outro) / 5)), []).append(c)
    if d.nomes[0] and not solta:
        fica = max(v.tr.fica, key=lambda t: t[1] - t[0])
        w = v.largura([d.corpos[0]])[1]
        mv.chamada_livre(f, v.oc, [d.nomes[0]], v.p(fica[0] + 0.72 * (fica[1] - fica[0]), w), preferir=(1.0, 1.0))
    ditas = set()
    for (nome, _s, _w), cs in sorted(grupos.items(), key=lambda i: (i[0][1], i[0][2])):
        if d.escada and nome in ditas or d.na_chapa and lados:   # na chapa, a vista de cima já marca o que se solda nela
            continue
        ditas.add(nome)
        c = cs[0]
        lo, hi = c.caixa
        w0, w1 = sorted((float(lo @ v.outro), float(hi @ v.outro)))
        lado = ""
        if lados and len(d.perfis) == 1 and all(abs(z) > 3 for z in ((x.caixa[0] + x.caixa[1]) @ v.para / 2 for x in cs)):
            zs = {float((x.caixa[0] + x.caixa[1]) @ v.para) > 0 for x in cs}
            lado = " (L.A. E L.P.)" if len(zs) == 2 else " (L.A.)" if zs == {True} else " (L.P.)"
        texto = (f"{len(cs)}x " if len(cs) > 1 and not d.escada else "") + nome + lado
        alvo = v.p(_fora_dos_furos(v, c, float(lo[0]), float(hi[0]), w0 + 0.75 * (w1 - w0)), w0 + 0.75 * (w1 - w0))
        if c.tipo == pd.PERFIL and not d.na_chapa:           # em ângulo, o meio da caixa cai fora dele
            x, y = max(c.arestas, key=lambda q: abs(float((q[1] - q[0])[0])) + 0.01 * float((q[0] + q[1]) @ v.outro))
            alvo = v.p(*(0.4 * np.array([x[0], x @ v.outro]) + 0.6 * np.array([y[0], y @ v.outro])))
        mv.chamada_livre(f, v.oc, [texto], alvo)


def _da_quina(peca, a: float, b: float, em_cima: bool) -> float:
    """mm do recorte, da quina mais comprida da mesa que ele tira ao fim dele. Na ponta inclinada a mesa pode acabar antes da ponta da peça (MET.42)."""
    k = 0 if (a + b) / 2 < (peca.s0 + peca.s1) / 2 else 1
    if not any(getattr(peca, "pontas", ())) or not peca.pontas[k] or peca.variacao:
        return b - a
    p, n = pf.perfil(peca.perfil), peca.pontas[k]
    secao = [(1000 * u, 1000 * w) for u, w in pf.contorno(p)]
    eixo = peca.eixos_dos_cortes(secao)[k]
    ss = [eixo - (n[1] * u + n[2] * w) / n[0] for u, w in secao if (w > 0) == em_cima and abs(w) > p.h / 2 - p.tf - 0.1]
    return b - max(a, min(ss)) if k == 0 else min(b, max(ss)) - a


def _fora_dos_furos(v: Vista, c, s0: float, s1: float, w: float) -> float:
    """MET.37: onde a seta da marca toca a chapa, o mais perto do meio sem cair num furo dela."""
    furos = [(float(p[0]), float(p @ v.outro), ø) for p, _dire, ø, k in v.d.furos if v.d.corpos[k] is c]
    for t in (0.5, 0.35, 0.65, 0.25, 0.75):
        s = s0 + t * (s1 - s0)
        if all(math.hypot(s - a, w - b) > ø for a, b, ø in furos):
            return s
    return (s0 + s1) / 2


def _dos_recortes(v: Vista, peca) -> None:
    """MET.29g: as medidas de cada recorte da viga, uma vez as iguais: da ponta do perfil para dentro, a altura e o raio do canto."""
    ditos = set()
    meio = (peca.s0 + peca.s1) / 2
    for a, b, v0, v1, raio in sorted(getattr(peca, "recortes", ()), key=lambda r: (r[0], -r[2])):
        texto = f"{_mm(_da_quina(peca, a, b, v0 + v1 > 0))}x{_mm(v1 - v0)}" + (f" R{_mm(raio)}" if raio else "")
        if texto not in ditos:
            ditos.add(texto)
            dentro, para = (b, 1.0) if (a + b) / 2 < meio else (a, -1.0)
            nivel, sobe = (v0, 1.0) if v1 > 0 else (v1, -1.0)
            canto = arco(dentro, nivel, para, sobe, raio)
            mv.chamada_livre(v.f, v.oc, ["RECORTE", texto], v.p(*canto[len(canto) // 2]), preferir=(-para, sobe))


def _nas_faces(v: Vista) -> list[tuple]:
    """MET.42d: [(contorno, `_janela` dele)] das aberturas na alma do perfil que se veem de frente, em (s, altura)."""
    saida, vistas = [], set()
    furos = {(round(float(p[0])), round(float(p @ v.outro))) for p, *_x in v.d.furos}
    for c in v.d.perfis:
        for k, aneis in c.vazios.items():
            if abs(float(vs.normal(c.faces[k]) @ v.para)) < 0.9:
                continue
            for anel in aneis:
                q = [(float(p[0]), float(p @ v.outro)) for p in anel]
                lados = tuple(round(f(p[i] for p in q)) for i in (0, 1) for f in (min, max))
                meio = (round(sum(p[0] for p in q) / len(q)), round(sum(p[1] for p in q) / len(q)))
                if lados not in vistas and meio not in furos:
                    vistas.add(lados)
                    saida.append((q, _janela(q)))
    return sorted(saida, key=lambda x: min(x[0]))


def _das_aberturas(v: Vista) -> None:
    """A forma, as medidas e a altura de cada abertura, uma vez as iguais; o lugar ao longo da peça está nas cotas."""
    iguais: dict[tuple, list] = {}
    w0, w1 = v.largura(v.d.perfis[:1])
    for q, (textos, _cx, _cy) in _nas_faces(v):
        meio = (min(p[1] for p in q) + max(p[1] for p in q)) / 2
        onde = "NO MEIO DA ALTURA" if abs(meio - (w0 + w1) / 2) < 0.5 else f"EIXO A {_mm(round(w1 - meio, 1))} DO TOPO"
        iguais.setdefault((*textos, onde), []).append(q)
    for (titulo, *resto), qs in iguais.items():
        q = qs[-1]
        mv.chamada_livre(v.f, v.oc, [(f"{len(qs)} × " if len(qs) > 1 else "") + titulo, *resto], v.p(*max(q, key=lambda p: p[0] - p[1])), preferir=(1.0, -1.0))


def _na_curva(peca) -> list[tuple]:
    return peca.geometria.na_curva if isinstance(peca, px.Exata) else peca.recortes_na_curva()


def _da_boca(v: Vista, peca) -> None:
    """MET.25s: na mesa da viga recortada na curva do tubo redondo, o raio e o fundo do recorte, uma vez os iguais."""
    ditos = set()
    for q, fora, raio, fundo in _na_curva(peca):
        texto = f"R{_mm(raio)}, {_mm(round(fundo))} DE FUNDO"
        if texto not in ditos and abs(fora[0]) > 0.99:
            ditos.add(texto)
            mv.chamada_livre(v.f, v.oc, ["RECORTE NA CURVA DO TUBO", texto], v.p(float(q[0]), float(np.array(q) @ v.outro)),
                             preferir=(0.0, fora[0]) if v.em_pe else (fora[0], 0.0))


def _dos_perfis(v: Vista) -> None:
    """Na viga em ângulo vista de cima, o comprimento de cada perfil ao longo dele."""
    for c in v.d.perfis:
        a = max(c.arestas, key=lambda q: abs(float((q[1] - q[0])[0])) + 1e-3 * float((q[0] + q[1]) @ v.outro))
        a = a if a[0][0] < a[1][0] else a[::-1]
        e = (a[1] - a[0]) / np.linalg.norm(a[1] - a[0])
        ss = np.concatenate(c.faces) @ e
        meio = (np.concatenate(c.faces) @ v.outro)
        p0, p1 = a[0] + e * (ss.min() - float(a[0] @ e)), a[0] + e * (ss.max() - float(a[0] @ e))
        q0, q1 = (np.array(v.p(float(q[0]), float(q @ v.outro))) for q in (p0, p1))
        d = (q1 - q0) / np.linalg.norm(q1 - q0)
        n = np.array([-d[1], d[0]])
        if float(np.mean(meio)) > float(p0 @ v.outro):
            n = -n
        v.f.cota(tuple(q0), tuple(q1), tuple(n), 5.0 * v.f.mm, 0.0, texto=_mm(float(np.ptp(ss))))


def _das_alturas(v: Vista, peca) -> None:
    """AS.4b: no perfil de altura variável, a altura de cada ponta."""
    for s, lado in ((peca.s0, -1.0), (peca.s1, 1.0)):
        h, c = peca.em(s)
        v.f.cota(v.p(s, c - h / 2), v.p(s, c + h / 2), (0.0, lado) if v.em_pe else (lado, 0.0), 6.0 * v.f.mm, 0.0, texto=_mm(h))


def _ve_a_curva(d: Desenho, outro) -> bool:
    """AS.4c: a vista mostra o arco de frente."""
    return d.curva is not None and abs(float(np.array([0.0, *d.curva.n]) @ outro)) > 0.7


def _da_curva(v: Vista, peca) -> None:
    """AS.4c: o eixo do perfil calandrado, a corda dele e a flecha."""
    f, c = v.f, v.d.curva
    pts = [v.p(float(q[0]), float(q @ v.outro)) for q in c.linha()]
    a, b, topo = pts[0], pts[-1], pts[len(pts) // 2]
    f.prim(N_EIXO, "Polilinha", pts)
    _tracejar(f, N_EIXO, a, b, TRACO_PONTO)
    meio = tuple(np.add(a, b) / 2)
    f.cota(meio, topo, (0.0, 1.0) if v.em_pe else (1.0, 0.0), 0.0, 0.0, texto=_mm(c.flecha))
    v.oc.reta(a, b)
    v.oc.reta(meio, topo)
    secao = [(1000 * u, 1000 * w) for u, w in pf.contorno(pf.perfil(peca.perfil))]
    seccoes = [[v.p(float(q[0]), float(q @ v.outro)) for q in c.seccao(secao, k / c.pedacos)] for k in range(c.pedacos + 1)]
    for x in (np.array(q + z) for q, z in zip(seccoes, seccoes[1:])):                         # o texto do raio sai de cima do perfil
        v.oc.caixa(*x.min(axis=0), *x.max(axis=0))
    k = len(seccoes) // 4
    mv.chamada_livre(f, v.oc, [f"R {_mm(c.raio)} NO EIXO"], pts[k], distancias=(5.0, 8.0, 12.0, 16.0, 20.0, 25.0), preferir=(-1.0, 1.0))


def nota_da_curva(peca) -> str:
    """O que a calandra precisa: os raios, a flecha e o comprimento da barra reta."""
    c = peca.curva
    w = c.no_raio([(1000 * u, 1000 * v) for u, v in pf.contorno(pf.perfil(peca.perfil))])
    return (f"Perfil curvo: raio de {_mm(c.raio)} no eixo do perfil, {_mm(c.raio + float(w.min()))} por dentro e {_mm(c.raio + float(w.max()))} por fora; "
            f"desenvolvimento de {_mm(c.desenvolvimento)}.")


def _marca_do_corte(v: Vista, s: float, sentido: float, nome: str, w0: float, w1: float) -> None:
    """O traço, a seta para onde se olha e a letra, dos dois lados da peça (m da folha)."""
    f, k = v.f, 1 if v.em_pe else 0
    q = v.p(s, 0.0)[k]
    for w, fora in ((w0, -1.0), (w1, 1.0)):
        def p(a, b, w=w):
            return (w + b, q + a) if v.em_pe else (q + a, w + b)
        a, h = 4.5 * f.mm * sentido, fora * 3.0 * f.mm
        f.prim(N_CORTE, "Linha", [p(0, 0), p(0, h)])
        mv.seta_cheia(f, N_CORTE, p(0, h), p(a, h), 1.8)
        v.oc.reta(p(0, 0), p(0, h))
        (xa, ya), (xb, yb) = p(0, h - fora * f.mm), p(a, h + fora * 4.0 * f.mm)
        v.oc.caixa(min(xa, xb), min(ya, yb), max(xa, xb), max(ya, yb))
        f.texto(N_CORTE, nome, p(a / 2, h + fora * 2.2 * f.mm), altura_mm=sd.LETRA_CORTE_MM)


# --- cortes -------------------------------------------------------------------------------------------------------------
@dataclass
class Corte:
    nome: str
    plano: float
    sentido: float                            # +1: olha para a outra ponta; −1: para o começo da peça
    fundo: float
    corpos: list
    furos: list
    projecao: dict | None = None              # MET.30b: posta ao desenhar
    # MET.30b, a vista criada no editor: [ponto, direita, cima, até onde ela vê (mm; 0: tudo)], o título e se o encoberto sai
    eixos: tuple | None = None
    titulo: str = ""
    ocultas: bool = True


def cortes(d: Desenho) -> list[Corte]:
    """Um por grupo de chapas e furos diferente, olhado do lado de dentro da peça; sem nenhum, um no meio."""
    a, b = d.do_perfil
    itens = sorted([(float(c.caixa[0][0] + c.caixa[1][0]) / 2, c, None) for c in d.corpos if not d.principal(c)] +
                   [(float(q[0][0]), None, q) for q in d.furos if d.principal(d.corpos[q[3]])], key=lambda i: i[0])
    grupos: list[list] = []
    for i in itens:
        if grupos and i[0] - grupos[-1][-1][0] <= MESMO_GRUPO:
            grupos[-1].append(i)
        else:
            grupos.append([i])
    if not grupos:
        s = a + 0.62 * (b - a)
        vazios = sorted((float(q[:, 0].min()), float(q[:, 0].max())) for c in d.perfis for aneis in c.vazios.values() for q in map(np.asarray, aneis))
        for s0, s1 in vazios if d.curva is None else ():     # o corte mostra a alma inteira
            if s0 - 25.0 < s < s1 + 25.0 and np.ptp((s0, s1)) > 1.0:
                s = s1 + 50.0
        return [Corte("A", s, -1.0, s - 50.0, [], [])]
    saida, vistos = [], set()
    marca = {id(c): n for c, n in zip(d.corpos, d.nomes)}
    for g in grupos:
        cs, fs = [i[1] for i in g if i[1] is not None], [i[2] for i in g if i[2] is not None]
        lo = min([float(c.caixa[0][0]) for c in cs] + [float(q[0][0]) - q[2] for q in fs])
        hi = max([float(c.caixa[1][0]) for c in cs] + [float(q[0][0]) + q[2] for q in fs])
        do_fim = (lo + hi) / 2 > (a + b) / 2 and hi > b - 100

        def chave(espelho: float, cs=cs, fs=fs) -> tuple:
            return (tuple(sorted({(marca[id(c)], *(round(x / 3) for x in sorted((espelho * float(c.caixa[0][1]), espelho * float(c.caixa[1][1])))),
                                   round(float(c.caixa[0][2]) / 3), round(float(c.caixa[1][2]) / 3)) for c in cs})),
                    tuple(sorted({(round(espelho * float(q[0][1]) / 3), round(float(q[0][2]) / 3), tuple(np.round(np.abs(q[1])).astype(int).tolist())) for q in fs})))
        if {chave(1.0), chave(-1.0) if do_fim else chave(1.0)} & vistos:
            continue
        vistos.add(chave(1.0))
        folga = 25.0
        plano, fundo = (lo - folga, hi + 5.0) if do_fim else (hi + folga, lo - 5.0)
        saida.append(Corte(letra(len(saida)), plano, 1.0 if do_fim else -1.0, fundo, cs, fs))
    return saida


def _corte(o, f: _Folha, d: Desenho, c: Corte, x: float, y: float, pernas: dict | None = None, elevacao: float | None = None) -> tuple[float, float]:
    """Com o canto de cima à esquerda dado; devolve (borda direita, fundo). `pernas`: {marca da chapa: especificação do filete} das que
    ainda não têm o símbolo de solda no desenho; a que ganha o dela aqui sai do dicionário. `elevacao`: o y (m da folha) do eixo da viga na elevação; o corte fica na altura dela, e não em `y`."""
    if c.eixos is None:
        para = -c.sentido * ES
        direita, cima = (EU, EV) if c.sentido < 0 else (-EU, EV)
        planos = [(ES * c.plano, -para), (ES * c.fundo, para)]
    else:
        ponto, direita, cima, ve = c.eixos
        para = np.cross(direita, cima)
        planos = [(ponto, -para), *([(ponto - para * ve, para)] if ve else [])]
    desde, titulo = len(f.objetos), c.titulo or f"CORTE {c.nome}-{c.nome}"
    meus = [k for k in d.corpos if d.principal(k) or any(k is q for q in c.corpos)]
    ls = vs.vista(meus, direita, cima, planos, max(0.4, mv.QUADRO_MM * f.escala),
                  ocultas=(lambda k: not d.principal(k) or c.eixos is not None) if c.ocultas else None,
                  tampa=not any(d.paredes))                  # por dentro do tubo se vê a chapa que o atravessa
    ls = mv.sem_coladas(ls, mv.JUNTO_MM * f.escala)
    if not ls:
        return x, y
    us, ws = zip(*(q for z in ls for q in (z.a, z.b)))
    caixa = min(us), min(ws), max(us), max(ws)
    mm = f.mm
    frente = [k for k in c.corpos if float(np.ptp(_projetado(k, para))) < 45 and any(q[3] == j and abs(q[1] @ para) > 0.9 for j, w in enumerate(d.corpos)
                                                                                    if w is k for q in d.furos)]
    filas = 2 if frente or c.furos else 1
    if elevacao is not None:
        y = elevacao + caixa[3] / 1000 + (filas * FILA_MM + 13.0) * mm
    f.texto(N_SUBTITULO, titulo, (x, y), altura_mm=SUBTITULO_MM, alinhar="esquerda")
    x0 = x + (filas * FILA_MM + 5.0) * mm - caixa[0] / 1000
    y0 = y - 10.0 * mm - (filas * FILA_MM + 3.0) * mm - caixa[3] / 1000
    f.em(x0, y0)
    oc = mv.Ocupado()
    mv.desenhar(f, ls)
    for z in ls:
        oc.reta(f.p(z.a), f.p(z.b))
    cortados = []                                            # o que o plano corta dos perfis
    for k, parede in ((k, p) for k, p in zip(d.corpos, d.paredes) if (k.tipo == pd.PERFIL if c.eixos is None else any(k is q for q in meus))):
        _resto, segs = vs._fatia(k, planos[0][0], -para, False)
        cortes_do_corpo = () if not len(segs) else vs.secoes_cortadas(segs, -para) if c.eixos is None else ((q, ()) for q in vs._tampas(segs, -para))
        secoes = [[[(float(q @ direita), float(q @ cima)) for q in anel] for anel in (face, *vazios)] for face, vazios in cortes_do_corpo]
        if c.eixos is not None:
            secoes = [[face] for face in sem_furos(d, k, [face for face, in secoes], planos[0][0], direita, cima)]
        elif parede and not any(vazios for _face, *vazios in secoes):             # o tubo maciço no arquivo lido
            secoes = [[face, *vazios] for face, vazios in secao_cortada([face for face, in secoes], parede)]
        for face, *vazios in secoes:
            hachurar(f, k, face, vazios)
        if d.principal(k):
            cortados += [face for face, *_v in secoes]
    hs, vs_ = [], []
    feitos = set()
    for p, dire, ø, j in d.furos:
        dono = d.corpos[j]
        if not (any(dono is k for k in c.corpos) or d.principal(dono) and all(float((p - o_) @ n_) > 0 for o_, n_ in planos)):
            continue
        q = (float(p @ direita), float(p @ cima))
        if abs(dire @ para) > 0.9:
            if (r := (round(q[0]), round(q[1]))) not in feitos:
                feitos.add(r)
                furo(f, f.p(q), ø, eixo=(float(direita[0]), float(cima[0])) if max(abs(direita[0]), abs(cima[0])) > 0.5 else (1.0, 0.0))
                oc.caixa(*f.p((q[0] - ø / 2, q[1] - ø / 2)), *f.p((q[0] + ø / 2, q[1] + ø / 2)))
                if any(dono is k for k in frente):
                    hs.append(q[0])
                    vs_.append(q[1])
            continue
        t0, t1 = _espessura_no_furo(dono, p, dire)
        e = np.array([dire @ direita, dire @ cima])
        if np.linalg.norm(e) < 0.9:
            continue
        a, b = (np.array(q) + e * t for t in (min(t0, t1) - 0.9 * ø, max(t0, t1) + 0.9 * ø))
        f.reta(N_FURO, tuple(a), tuple(b))
        if d.principal(dono):
            (hs if abs(e[1]) > 0.9 else vs_).append(q[0] if abs(e[1]) > 0.9 else q[1])
    # as cotas: a chapa da frente e os furos; atrás, o total
    perfil = np.array([q for face in cortados for q in face] or [caixa[:2], caixa[2:]])
    ref = np.array([q for k in frente for q in _projetado(k, direita, cima)]) if frente else perfil
    (u0, w0), (u1, w1) = ref.min(0), ref.max(0)
    X = lambda u: f.p((u, 0))[0]
    Y = lambda w: f.p((0, w))[1]
    alto, esq = Y(caixa[3]), X(caixa[0])
    if d.na_chapa and c.eixos is None:                                        # o que se solda na chapa: onde começa a face de cada peça
        hs += [min(float(q @ direita) for q in k.caixa) for k in c.corpos]

    def gabarito(centro: float, borda0: float, borda1: float, k: int):
        """Na aba estreita, sem frente para cotar, só a distância do canto da cantoneira ao furo, com o número por fora: (canto, furo) ou nada."""
        if frente or d.na_chapa or min(centro - borda0, borda1 - centro) / 1000 > 7.5 * mm:
            return None
        return (borda0 if perfil[:, k].mean() < (borda0 + borda1) / 2 else borda1), centro
    n = 0
    if hs and len(_unicos([u0, u1, *hs])) == 3 and (g := gabarito(hs[0], u0, u1, 0)):
        n += 1
        _por_fora(f, *(X(u) for u in g), alto + n * FILA_MM * mm, abs(g[1] - g[0]), False, Y(w1))
    elif hs:
        n += 1
        mv.corrente(f, [X(u) for u in _unicos([u0, u1, *hs])], alto + n * FILA_MM * mm, pes={X(u): Y(w1) for u in _unicos([u0, u1, *hs])}, oc=oc)
    extremos = _unicos([caixa[0], *(perfil[:, 0].min(), perfil[:, 0].max()), caixa[2]])
    mv.corrente(f, [X(u) for u in extremos], alto + (n + 1) * FILA_MM * mm, pes={X(u): alto for u in extremos}, oc=oc)
    n = 0
    if vs_ and len(_unicos([w0, w1, *vs_])) == 3 and (g := gabarito(vs_[0], w0, w1, 1)):
        n += 1
        _por_fora(f, *(Y(w) for w in g), esq - n * FILA_MM * mm, abs(g[1] - g[0]), True, X(u0))
    elif vs_:
        n += 1
        mv.corrente(f, [Y(w) for w in _unicos([w0, w1, *vs_])], esq - n * FILA_MM * mm, em_pe=True, pes={Y(w): X(u0) for w in _unicos([w0, w1, *vs_])}, oc=oc)
    extremos = _unicos([caixa[1], *(perfil[:, 1].min(), perfil[:, 1].max()), caixa[3]])
    mv.corrente(f, [Y(w) for w in extremos], esq - (n + 1) * FILA_MM * mm, em_pe=True, pes={Y(w): esq for w in extremos}, oc=oc)
    # as marcas das chapas do grupo
    ditas: dict[str, list] = {}
    for k, nome in zip(d.corpos, d.nomes):
        if nome and any(k is q for q in c.corpos):
            ditas.setdefault(nome, []).append(k)
    antes, postas = len(f.objetos), []
    topo = next((n for n, ks in ditas.items() if n in (pernas or {}) and any(k is q for k in ks for q in frente) and pernas[n]["contorno"]), None)
    if topo and cortados and not d.vertical:                                    # MET.37: na quina de baixo do perfil, para fora da chapa, como no projeto de exemplo
        quina = max((q for face in cortados for q in face), key=lambda q: (round(q[0] - q[1], 1), q[0]))
        baixo = (Y(caixa[1]) - f.p(quina)[1]) / f.t
        (x_, y_), t = f.p(quina), f.t
        postas.append(_por_solda(f, oc, d, topo, pernas.pop(topo), (x_, y_), (x_ + 3.0 * t, y_ - (2.5 - baixo) * t)))
    for nome, ks in ditas.items():
        m = _projetado(ks[0], direita, cima)
        alvo = (m[:, 0].max() - 0.12 * np.ptp(m[:, 0]), m[:, 1].max() - 0.12 * np.ptp(m[:, 1]))
        mv.chamada_livre(f, oc, [f"{len(ks)}x {nome}" if len(ks) > 1 else nome], f.p(alvo))
    diagonais = [n for n in ditas if n in (pernas or {}) and cortados and "NAS PONTAS" in pernas[n]["cauda"]]
    for nome, ks in ditas.items():                           # a solda de cada chapa uma vez no desenho, onde ela encosta no perfil
        if nome in (pernas or {}) and nome not in diagonais and cortados and (q := _ponto_do_encosto(_projetado(ks[0], direita, cima), cortados)) is not None:
            postas.append(_por_solda(f, oc, d, nome, pernas.pop(nome), f.p(q)))
    # as diagonais da alma: um símbolo só para as iguais, na da direita, com a seta na ponta em que ela chega à mesa, e não na alma (MET.38f3)
    diagonais.sort(key=lambda n: -_projetado(ditas[n][0], direita, cima)[:, 0].mean())
    for nome in diagonais:
        if nome not in pernas:
            continue
        espec = pernas.pop(nome)
        iguais = [n for n in diagonais if pernas.get(n) == espec]
        m = _projetado(ditas[nome][0], direita, cima)
        fora = max(m[:, 1], key=lambda y: abs(y - np.mean([p[1] for face in cortados for p in face])))
        alvo = f.p((m[:, 0].mean(), fora))
        postas.append(_por_solda(f, oc, d, nome, {**espec, "cauda": f"TÍP.\n{espec['cauda']}"} if iguais else espec, alvo))
        for n in iguais:
            pernas.pop(n)
            f.soldas_dos_cortes[n] = f.soldas_dos_cortes[nome]
    xs = [q[0] for w in f.objetos[antes:] for q in _pontos(w)] + [X(caixa[2]), x + _largura(titulo, SUBTITULO_MM) * mm, *(q[2] for q in postas)]
    ys = [q[1] for w in f.objetos[antes:] for q in _pontos(w)] + [Y(caixa[1]), *(q[1] for q in postas)]
    direita_, fundo = max(xs) + 8.0 * mm, min(ys)
    c.projecao = projecao(f"corte {c.nome}", direita, cima, (x0, y0), (X(caixa[0]), Y(caixa[1]), X(caixa[2]), Y(caixa[3])), [[desde, len(f.objetos)]],
                          **({} if c.eixos else {"plano": round(float(c.plano), 1), "sentido": c.sentido,
                                               "corpos": [k for k, q in enumerate(d.corpos) if d.principal(q) or any(q is z for z in c.corpos)]}))
    f.em(0.0, 0.0)
    return direita_, fundo


def _por_fora(f: _Folha, canto: float, furo_: float, onde: float, medida: float, em_pe: bool, pe: float) -> None:
    """A cota de um trecho curto, com o número além do canto, sobre a linha estendida."""
    q = (lambda s, o: (o, s)) if em_pe else (lambda s, o: (s, o))
    mm, para, texto, desde = f.mm, math.copysign(1.0, canto - furo_), _mm(math.floor(10 * medida + 0.5 + 1e-6) / 10), len(f.objetos)
    w = _largura(texto, sd.TEXTO_MM) * mm
    f.prim(N_COTA, "Linha", [q(furo_ - para * mm, onde), q(canto + para * (w + 1.6 * mm), onde)])
    for v in (canto, furo_):
        x, y = q(v, onde)
        f.prim(N_COTA, "Linha", [(x - 0.8 * mm, y - 0.8 * mm), (x + 0.8 * mm, y + 0.8 * mm)])
        f.chamada_da_cota(q(v, pe), q(v, onde + math.copysign(1.2 * mm, onde - pe)))
    f.texto(N_COTA, texto, q(canto + para * (w / 2 + 1.2 * mm), onde + (-1.5 if em_pe else 1.5) * mm), angulo=math.pi / 2 if em_pe else 0.0)
    f.juntar(COTA, desde)


def _ponto_do_encosto(caixa: np.ndarray, faces) -> tuple[float, float] | None:
    """Um ponto do trecho maior em que a chapa, projetada, encosta no perfil cortado; None: ela não chega nele neste corte."""
    from shapely.geometry import Polygon, box
    from shapely.ops import unary_union
    (u0, w0), (u1, w1) = caixa
    perfil = unary_union([Polygon(x).buffer(0) for x in faces])
    comum = box(u0 - 1.5, w0 - 1.5, u1 + 1.5, w1 + 1.5).intersection(perfil.boundary)
    linhas = [g for g in getattr(comum, "geoms", [comum]) if g.length > 0.0]
    if not linhas:
        return None
    maior = max(linhas, key=lambda g: g.length)              # a nervura vista de frente encosta em toda a volta: fora do meio, onde ficam as outras chapas
    q = maior.interpolate(0.5 if maior.length < 60.0 else 0.2, normalized=True)
    return float(q.x), float(q.y)


def _projetado(c: vs.Corpo, *eixos) -> np.ndarray:
    """O menor e o maior do corpo em cada eixo."""
    q = np.vstack(c.faces) @ np.column_stack(eixos)
    return np.array([q.min(0), q.max(0)])


def sem_furos(d: Desenho, c: vs.Corpo, faces, ponto, direita, cima) -> list:
    """MET.30b: o que o plano corta do corpo, em (direita, cima), sem o vazio dos furos por onde ele passa."""
    from shapely.geometry import LineString, Polygon
    from shapely.ops import unary_union
    para = np.cross(direita, cima)
    vaos = []
    for p, dire, ø, k in d.furos:
        fora = float((p - ponto) @ para)
        if d.corpos[k] is not c or abs(fora) >= ø / 2 - 0.05 or abs(float(dire @ para)) > 0.1:
            continue
        q, e = np.array([p @ direita, p @ cima]), np.array([dire @ direita, dire @ cima])
        t0, t1 = _espessura_no_furo(c, p, dire)
        vaos.append(LineString([q + e * (min(t0, t1) - 1.0), q + e * (max(t0, t1) + 1.0)]).buffer(math.sqrt(ø * ø / 4 - fora * fora), cap_style="flat"))
    if not vaos:
        return list(faces)
    vao, saida = unary_union(vaos), []
    for face in faces:
        z = Polygon(face).buffer(0).difference(vao)
        saida += [list(g.exterior.coords)[:-1] for g in getattr(z, "geoms", [z]) if g.geom_type == "Polygon" and g.area > 0.5]
    return saida


def hachurar(f: _Folha, c: vs.Corpo, face, vazios=()) -> None:
    """O material cortado: a chapa com a hachura mais fechada e no outro sentido, para se separar do perfil em que encosta."""
    perfil = c.tipo == pd.PERFIL
    mv.hachura(f, face, "Diagonal" if perfil else "Diagonal invertida", 0.35 if perfil else 0.25, vazios, nivel=N_PERFIL if perfil else N_CHAPA)


def _pontos(w) -> list:
    a = getattr(w, "anotacao", None)
    return list(getattr(a, "pontos", ()) or ()) if a is not None else list(getattr(w, "pontos", ()) or ())


# --- o conjunto ---------------------------------------------------------------------------------------------------------
def _escala_do(d: Desenho, preferida: int, exata: bool = False) -> tuple[int, Trechos]:
    papel = ALTA_MM if d.vertical else VISTA_MM
    for e in (preferida,) if exata else (x for x in ESCALAS if x >= preferida):
        tr = trechos(d, e)
        if exata or tr.comprimento / e <= papel:
            for m in (24.0, 34.0, 48.0):                    # a peça lisa não some: sobra lugar para o texto das cotas
                if tr.curta(e):
                    tr = trechos(d, e, m)
            return e, tr
    return ESCALAS[-1], trechos(d, ESCALAS[-1])


def _mostra(d: Desenho, para: np.ndarray) -> bool:
    """A mesa desse lado tem furo ou chapa que a outra não mostra."""
    def deste(k):
        return {(round(float(p[0]) / 3), round(float(p[1]) / 3), round(ø)) for p, dire, ø, j in d.furos
                if abs(float(dire @ para)) > 0.9 and float(p @ para) * k > 0}

    def chapas(k):
        return {(round(float(c.caixa[0][0]) / 3), n) for c, n in zip(d.corpos[1:], d.nomes[1:]) if c.tipo == pd.CHAPA and float((c.caixa[0] + c.caixa[1]) @ para) * k > 40
                and d.do_perfil[0] + 1 < float(c.caixa[0][0]) < d.do_perfil[1] - 1}
    return bool(deste(1) - deste(-1) or not d.na_chapa and chapas(1) - chapas(-1))    # a chapa com nervuras já as mostra tracejadas


def nome_do_perfil(marca: str) -> str:
    """MET.30: o nome do desenho da peça simples."""
    return f"Perfil {marca}"


def _dos_conjuntos(marca: fb.Marca) -> str:
    """AS.2w: «DO CONJUNTO VG1» ou «DOS CONJUNTOS VG1 (4×) E VG2 (2×)»."""
    todos = getattr(marca, "conjuntos", None) or [marca]
    if len(todos) == 1:
        return f"DO CONJUNTO {todos[0].marca}"
    nomes = [f"{m.marca} ({m.quantidade}×)" for m in todos]
    return f"DOS CONJUNTOS {', '.join(nomes[:-1])} E {nomes[-1]}"


def so_o_perfil(d: Desenho) -> Desenho:
    """MET.30: o desenho da peça simples, o perfil do conjunto com os furos e os cortes dele, sem o que se solda nele."""
    return Desenho(d.corpos[:1], [""], [q for q in d.furos if q[3] == 0], d.do_perfil, d.do_perfil, d.vertical, d.simples, d.uma_ponta, curva=d.curva, paredes=d.paredes[:1])


def peso_do_perfil(peca) -> float:
    return peca.geometria.perfis[0][1].peso if isinstance(peca, px.Exata) else peca.peso_do_perfil


TRECHOS = "trechos"                # em `aplicacao` do desenho só do perfil: as peças dele (o elemento e o trecho), para achá-lo quando o número provisório muda


def trechos_do_perfil(marca: fb.Marca) -> list[str]:
    return sorted({x for p in marca.pecas if (x := getattr(p, "onde", ""))})


def com_o_nome_do_perfil(doc) -> bool:
    """O desenho só do perfil que tem o nome da marca guardada nele; a cópia de «Salvar como» tem outro."""
    a = doc.aplicacao or {}
    return bool(a.get("peca_simples")) and doc.nome == nome_do_perfil(a["marca"])


def marca_ate_detalhar(doc, novo) -> None:
    """AS.2w: o desenho refeito sozinho guarda a marca do nome dele; o nome e a marca mudam juntos ao gerar o detalhamento."""
    if com_o_nome_do_perfil(doc):
        novo.aplicacao["marca"] = doc.aplicacao["marca"]


def ids_do_modelo(o, marca: fb.Marca) -> list[str]:
    """O que a marca cobre no modelo: as peças e, no conjunto soldado, as chapas e os perfis unidos a elas."""
    return list(dict.fromkeys([*marca.elementos, *(i for ids in o.f.conjuntos.get(marca.marca, ()) for i in ids)]))


def conjunto(o, marca: fb.Marca, ordem: int, cabecalho, preferidas: dict, livre=None, simples: bool = False):
    """A folha da peça; `simples` (MET.30), só do perfil dela: `marca` é a `fabricacao.MarcaDoPerfil` ou, na peça sem nada soldado, a dela mesma. `cabecalho(f, marca, descrição, segunda linha, x, y)`; `preferidas`: a
    escala dos pilares e a das vigas. O desenho que não cabe em nenhum dos espaços `livre` (mm; None: ao lado e acima do carimbo de uma
    A1) vai para a escala seguinte, a não ser que o projetista tenha escolhido a dele."""
    d = so_o_perfil(da_peca(o, marca.peca)) if simples else da_peca(o, marca.peca)
    nome = nome_do_perfil(marca.marca) if simples else marca.marca
    if not simples and (dobras := mbd.dobrada(d)) is not None:
        return mbd.documento(o, marca, dobras, ordem, cabecalho, elementos=ids_do_modelo(o, marca))
    if not simples and (trelica := mtd.lida(o, marca.peca)) is not None:          # AS.2y: na posição da obra, como a tesoura
        return mtd.documento(o, marca, trelica, ordem, cabecalho, _soldas(o, marca.peca), elementos=ids_do_modelo(o, marca))
    d.interrupcao = o.interrupcoes.get(nome)
    if escolhida := o.escala(nome, 0):
        return _na_escala(o, marca, d, ordem, cabecalho, escolhida, simples, True, not o.localizacao_na_folha)[0]
    preferida = 20 if d.escada else 10 if d.simples else preferidas["pilar" if d.vertical else "viga"]
    # MET.37: na folha pequena, o pilar sai sem o esquema de localização, que também está na locação dos pilares, antes de pedir um formato maior.
    # AS.2y: com um esquema por folha, nenhum pilar leva o seu
    for onde_fica in (False,) if o.localizacao_na_folha else (True, False) if d.vertical and livre else (True,):
        esc = preferida
        while True:
            doc, w, h, esc = _na_escala(o, marca, d, ordem, cabecalho, esc, simples, localizar=onde_fica)
            if any(w <= a and h <= b for a, b in livre or LIVRE_NA_A1):
                return doc
            maiores = [x for x in ESCALAS if x > esc]
            if not maiores:
                break
            esc = maiores[0]
    return doc


def tem_pontas(d: Desenho) -> bool:
    """O comprimento acabado passa do perfil: a chapa de topo, a placa de base."""
    return abs(d.acabado[1] - d.acabado[0] - (d.do_perfil[1] - d.do_perfil[0])) > 0.5


def o_que_cotar(v: Vista, alma: bool) -> tuple[list, list]:
    """(onde começa cada chapa, os furos do perfil que se veem), cada lista entre as pontas do perfil."""
    d = v.d
    a, b = d.do_perfil
    furos = [q for q in d.furos if abs(float(q[1] @ v.para)) > 0.9 and d.principal(d.corpos[q[3]]) and not v._encoberto(q[0], q[3])]
    ss = [float(q[0][0]) for q in furos]
    if janelas := _nas_faces(v) if alma else ():             # MET.42d
        ss = sorted([*ss, *(s for _v, (_t, cx, _cy) in janelas for s in cx)])
    return _referencias(v, False) if alma or not furos else [a, b], [a, *ss, b] if ss else []


def _dos_furos_de_atravessado(v: Vista) -> None:
    """AS.7d: no perfil sem corte desenhado, quantos furos de cada diâmetro e onde eles ficam na altura da vista, na ponta de início."""
    f, d, mm = v.f, v.d, v.f.mm
    furos = [q for q in d.furos if abs(float(q[1] @ v.para)) > 0.9 and d.corpos[q[3]].tipo == pd.PERFIL and not v._encoberto(q[0], q[3])]
    k, s0 = 0 if v.em_pe else 1, d.do_perfil[0]
    pos = dict(sorted((v.p(s0, w)[k], w) for w in _unicos([*v.largura(), *(float(q[0] @ v.outro) for q in furos)])))
    ponta = v.p(s0, 0.0)[1 - k]
    lado = math.copysign(1.0, ponta - v.p(d.do_perfil[1], 0.0)[1 - k])
    mv.corrente(f, list(pos), ponta + lado * FILA_MM * mm, em_pe=not v.em_pe, pes={q: ponta for q in pos}, oc=v.oc, medidas=pos)
    por_diametro: dict[float, set] = {}
    for q in furos:
        if not isinstance(q[2], ps.FuroAlongado):
            por_diametro.setdefault(float(q[2]), set()).add(tuple(round(c, 5) for c in v.p(float(q[0][0]), float(q[0] @ v.outro))))
    for ø, onde in sorted(por_diametro.items()):
        mv.chamada_livre(f, v.oc, [f"{len(onde)}ø{_mm(ø)}"], max(onde, key=lambda c: (c[0] + c[1], c[0])), raio=ø / 2000.0, nivel=N_FURO)


def cotar(v: Vista, refs, dos_furos, pe0: float, pe1: float, ao_lado: float = 0.0, inteira: bool = True) -> None:
    """As totais do lado de `pe0` e, do de `pe1`, as dos furos, as das chapas e as acumuladas. `inteira`: não é só um pedaço da peça."""
    f, d, mm = v.f, v.d, v.f.mm
    s = -1.0 if d.vertical else 1.0                           # para que lado ficam as cotas totais
    k = FOLGA_MARCAS_MM * mm
    texto = "" if not inteira else "DA PONTA CORTADA AO EIXO" if d.uma_ponta else "DE EIXO A EIXO" if d.simples else ACABADO
    if d.curva is not None:                                    # AS.4c
        meia = d.curva.corda / 2
        _fila(v, [d.curva.centro[0] - meia, d.curva.centro[0] + meia], pe0 + s * k, pe0, "CORDA DO EIXO" + (", DE EIXO A EIXO" if d.simples else ""))
    elif tem_pontas(d):
        _fila(v, d.acabado, pe0 + s * (k + FILA_MM * mm), pe0, texto)
        _fila(v, d.do_perfil, pe0 + s * k, pe0)
    else:
        _fila(v, d.do_perfil, pe0 + s * (k + (2.0 * mm if texto else 0.0)), pe0, texto)       # o texto fica acima da letra do corte
    n, quantas = 0, (len(dos_furos) > 2) + (len(refs) > 2)
    for fila in (dos_furos, refs):
        if len(fila) > 2:
            _fila(v, fila, pe1 - s * (k + ao_lado + n * FILA_MM * mm), pe1, acumuladas=quantas == 1, sentido=-s)
            n += 1
    if d.simples and d.curva is None and len(dos_furos) > 2:
        _dos_furos_de_atravessado(v)
    if n > 1:
        _fila(v, _unicos([*dos_furos, *refs]), pe1 - s * (k + ao_lado + n * FILA_MM * mm), pe1 - s * (k + ao_lado + (n - 0.4) * FILA_MM * mm), acumuladas=True, sentido=-s)


def aos_eixos(v: Vista, folga: tuple[float, float], pe: float, texto: str = "DE EIXO A EIXO DOS APOIOS") -> None:
    """MET.37: na linha do comprimento acabado, o que vai de cada ponta da viga ao eixo do apoio; na de cima, de eixo a eixo. `pe`: o alto da
    peça (m da folha). Fora da peça a distância não está em escala."""
    f, d, mm = v.f, v.d, v.f.mm
    a, b = d.acabado
    xa, xb = v.p(a, 0.0)[0], v.p(b, 0.0)[0]
    linha = pe + (FOLGA_MARCAS_MM + (FILA_MM if tem_pontas(d) else 2.0)) * mm
    alto = linha + FILA_MM * mm
    e0, e1 = (xa - APOIO_MM * mm if folga[0] > 0.5 else xa), (xb + APOIO_MM * mm if folga[1] > 0.5 else xb)
    for e, x, g, s in ((e0, xa, folga[0], a - folga[0]), (e1, xb, folga[1], b + folga[1])):
        if g > 0.5:
            v.apoios.append((e, s))
            p, q = sorted((e, x))
            mv.corrente(f, [p, q], linha, medidas={p: 0.0, q: g}, oc=v.oc)
        _tracejar(f, N_EIXO, (e, pe - 6.0 * mm), (e, alto + 1.2 * mm), TRACO_PONTO)
    desde = len(f.objetos)                                   # cada corrente é um grupo: o editor lê uma de cada vez
    mv.corrente(f, [e0, e1], alto, medidas={e0: 0.0, e1: b - a + sum(folga)}, oc=v.oc)
    f.texto(N_COTA, texto, ((e0 + e1) / 2, alto - 1.6 * mm))
    f.juntar(COTA, desde)


def _inclinacao(f: _Folha, catetos: tuple[float, float], x: float, y: float) -> None:
    """MET.37: o triângulo da inclinação da barra, semelhante ao de verdade, com os catetos e a distância de PT a PT; o canto esquerdo em `x`."""
    mm = f.mm
    a, b = catetos
    k = min(22.0 / a, 16.0 / b) * mm
    w, h = max(k * a, 9.0 * mm), max(k * b, 4.0 * mm)
    p0, p1, p2 = (x, y - h / 2), (x + w, y - h / 2), (x + w, y + h / 2)
    f.prim(N_COTA, "Polilinha", [p0, p1, p2], fechada=True)
    f.texto(N_COTA, f"{a:.0f}", (x + w / 2, y - h / 2 - 1.9 * mm))
    f.texto(N_COTA, f"{b:.0f}", (x + w + 1.2 * mm, y), alinhar="esquerda")
    ang, n = math.atan2(h, w), math.hypot(w, h)
    f.texto(N_COTA, f"{math.hypot(a, b):.0f}", (x + w / 2 - h / n * 1.9 * mm, y + w / n * 1.9 * mm), angulo=ang)


INCLINADA = math.radians(0.5), math.radians(60.0)          # o conjunto lido que se desenha inclinado, como fica na obra


def giro_da_obra(d: Desenho, peca) -> float:
    """AS.2y: quanto a vista da alma do conjunto de vários perfis (o meio banzo) gira no papel para ele ficar na posição em que está na obra; 0: nada a girar."""
    lugar = getattr(peca, "lugar", None)
    if not d.escada or lugar is None:
        return 0.0
    es, _eu, ev = lugar.R.T
    a = math.atan2(float(es[2]), float(ev[2]))
    return a if math.hypot(es[2], ev[2]) > 0.9 and (INCLINADA[0] < abs(a) < INCLINADA[1] or abs(a) > math.pi - INCLINADA[1]) else 0.0


def _na_posicao(f: _Folha, v: Vista, feitas, a: float, topo: float):
    """Gira o que a vista `v` desenhou (`feitas`: as faixas de objetos dela) de `a` e a leva para baixo de `topo` (m). Os textos acompanham as cotas.
    Devolve para onde foi cada ponto da folha."""
    from estructo.desenho import comandos_documento as cdoc
    from estructo.modelo.comandos import _girar_objeto
    objetos = [x for i, j in feitas for x in f.objetos[i:j]]
    centro = v.p(sum(v.d.acabado) / 2, 0.0)
    gira = cdoc._rotacao(centro, a)

    for x in objetos:
        cdoc._transformar(x, lambda p: cdoc._no_ponto(p, gira), lambda q: _girar_objeto(q, centro, a), gira)
    caixas = [c for x in objetos if (c := dd.caixa_objeto(x)) is not None]
    desce = topo - max(c[3] for c in caixas)
    anda = lambda q: (q[0], q[1] + desce)                                                                                 # noqa: E731

    def mover(q) -> None:
        q.pontos = [anda(p) for p in q.pontos]
    for x in objetos:
        cdoc._transformar(x, lambda p: cdoc._no_ponto(p, anda), mover, anda)
    for x in objetos:                                        # o conjunto lido da direita para a esquerda: os textos se leem do mesmo jeito
        if (t := x.anotacao) is not None and t.tipo == "Texto" and math.cos(t.angulo) < -1e-9:
            w, h, c, s = _largura(t.texto, t.altura_texto) * f.mm, t.altura_texto * f.mm, math.cos(t.angulo), math.sin(t.angulo)
            px_, py_ = t.pontos[0]
            t.pontos, t.angulo = [(px_ + c * w - s * h, py_ + s * w + c * h)], (t.angulo + math.pi) % (2 * math.pi)
    return lambda q: anda(gira(q))


def _triangulo(f: _Folha, objetos, a, b, meia: float) -> None:
    """A inclinação do perfil de eixo a–b, fora do que `objetos` já ocupam."""
    from estructo.aplicacoes import metalica_trelica as mt
    oc = mv.Ocupado()
    for x in objetos:
        if x.primitiva is not None and x.primitiva.tipo in ("Linha", "Polilinha"):
            for p, q in pairwise(x.primitiva.pontos):
                oc.reta(p, q)
        elif x.anotacao is not None and x.anotacao.tipo == "Texto" and (c := dd.caixa_objeto(x)) is not None:
            oc.caixa(c[0] - f.mm, c[1] - f.mm, c[2] + _largura(x.anotacao.texto, x.anotacao.altura_texto) * f.mm, c[3] + 3.0 * f.mm)
    mt.inclinacao(f, oc, a, b, meia, True)


def _na_escala(o, marca: fb.Marca, d: Desenho, ordem: int, cabecalho, preferida: int, simples: bool = False, exata: bool = False, localizar: bool = True):
    """(documento, largura, altura em mm do papel, escala usada)."""
    peca = marca.peca
    esc, tr = _escala_do(d, preferida, exata)
    f = _Folha(esc)
    f.com_meio = not d.vertical                              # 62,5 + 105 + 62,5: na viga, a soma dos trechos tem de fechar com o total
    mm = f.mm
    f.em(0.0, 0.0)
    lista = cortes(d) if not d.simples and not d.escada else []
    # deitada: de cima, de lado e de baixo; em pé: a mesa, a alma e a outra mesa
    if d.vertical:
        olhares = [(-EU, "mesa"), (EV, "alma"), *([(EU, "mesa")] if _mostra(d, -EV) else [])]
    else:
        cantoneira = len(d.corpos) == 1 and peca.perfil.startswith("L ")                   # as duas vistas já mostram as duas abas
        olhares = [(EU, "mesa"), (EV, "alma"), *([(-EU, "mesa")] if not cantoneira and _mostra(d, -EV) else [])]
    if d.simples and d.curva is not None:
        olhares = [x for x in olhares[:2] if _ve_a_curva(d, x[0])][:1] or olhares[1:2]
    elif d.simples or d.escada:
        olhares = [x for x in olhares[:2] if d.escada or x[1] == "alma" or _na_curva(peca)
                   or any(abs(float(q[1] @ x[0])) < 0.1 and d.corpos[q[3]].tipo == pd.PERFIL for q in d.furos)]          # AS.7d: os furos das mesas
    onde, vistas, faixas = 0.0, [], []
    folga = None if d.vertical or d.simples or d.escada or simples else ma.folgas_da_marca(o.f, marca)
    pts = None if folga or d.vertical or d.simples or d.escada or simples else ma.pts_da_marca(o.f, marca)
    folga = pts[0] if pts else folga
    for outro, qual in olhares:
        v = Vista(f, d, tr, outro, 0.0, 0.0)
        w0, w1 = v.largura()
        total = tem_pontas(d)
        refs, dos_furos = o_que_cotar(v, qual == "alma")
        refs = mpc.com_as_pontas(v, refs) if marca.pontas else refs
        filas = (len(refs) > 2) + bool(dos_furos)
        de_cima, de_baixo = ((2 if total else 1) + 0.4 + (folga is not None and not vistas)) * FILA_MM, (filas + 1) * FILA_MM + (9.0 if filas else 0.0)
        folga_marcas = FOLGA_MARCAS_MM
        if d.vertical:
            v.x0 = onde + (de_cima + folga_marcas) * mm - w0 / 1000
            pe0, pe1 = v.x0 + w0 / 1000, v.x0 + w1 / 1000
            onde = pe1 + (de_baixo + folga_marcas + 9.0) * mm
        else:
            v.y0 = onde - (de_cima + folga_marcas) * mm - w1 / 1000
            pe0, pe1 = v.y0 + w1 / 1000, v.y0 + w0 / 1000
            onde = pe1 - (de_baixo + folga_marcas + 6.0) * mm
        ao_lado = 20.0 * mm if d.vertical and qual == "alma" and len(d.corpos) > 1 else 0.0    # as marcas com o lado da alma antes das cotas
        onde += ao_lado
        desde = len(f.objetos)
        v.desenhar()
        if d.quebrada and qual == "mesa":
            _dos_perfis(v)
        if qual == "alma" and getattr(peca, "variacao", ()):
            _das_alturas(v, peca)
        if _ve_a_curva(d, outro) and not any(feita for feita, _q in vistas if _ve_a_curva(d, feita.outro)):
            _da_curva(v, peca)
        cotar(v, refs, dos_furos, pe0, pe1, ao_lado)
        if marca.pontas:
            mpc.cotar_bicos(v)
        if folga and not vistas:
            aos_eixos(v, folga, pe0, *(("DE PT A PT",) if pts else ()))
        s = -1.0 if d.vertical else 1.0
        if qual == "alma":
            for c in lista:
                _marca_do_corte(v, c.plano, c.sentido, c.nome, *sorted((pe0 + s * 1.5 * mm, pe1 - s * 1.5 * mm)))
        vistas.append((v, qual))
        faixas.append([[desde, len(f.objetos)]])
    montagem = d.vertical and not (d.simples or d.escada or simples)
    if montagem:                                             # MET.37: a letra de cada face sobre a vista e, à esquerda, as elevações do pé e do topo
        fora, alto = f.caixa()[0] - 3.0 * mm, max(v.p(d.acabado[1], 0.0)[1] for v, _q in vistas) + 11.0 * mm
        for (v, _q), feitas in zip(vistas, faixas):          # MET.30f: a letra e as elevações andam com a vista delas no editor
            desde = len(f.objetos)
            meio = v.x0 + sum(v.largura(d.perfis)) / 2000
            f.texto(N_QUADRO, "FACE", (meio - 3.2 * mm, alto), alinhar="direita")
            mpl.letra(f, (meio, alto), mpl.face_de(-v.para))
            feitas.append([desde, len(f.objetos)])
        desde = len(f.objetos)
        for (s, z), nome in zip(mpl.niveis(marca) or (), ("PÉ", "TOPO")):
            mv.nivel_el(f, (fora, vistas[0][0].p(s, 0.0)[1]), z, nome, -1.0)
        faixas[0].append([desde, len(f.objetos)])
    for (v, qual), feitas in zip(vistas, faixas):
        desde = len(f.objetos)
        _marcas(v, qual == "alma")
        v.chamar_oblongos()
        if qual == "alma":
            _dos_recortes(v, peca)
            _das_aberturas(v)
        elif v is vistas[0][0]:
            _da_boca(v, peca)
            if d.escada and o.cena is not None and o.cena.lidas:
                mpc.inclinacoes(v)
        feitas.append([desde, len(f.objetos)])
    x0, y0, x1, y1 = f.caixa()
    caixas = []
    simbolos = {} if simples else _soldas_do_editor(o, peca)
    pernas = {k: v for k, v in simbolos.items() if k in _filetes(o, peca)}
    # os cortes: à direita da elevação da viga e na altura dela; ao lado do pilar, de cima para baixo como nele; na viga comprida, embaixo
    if d.vertical or (x1 - x0) / mm < CORTES_AO_LADO_MM:
        x, y, borda = x1 + 12.0 * mm, y1, x1
        na_altura = [] if d.vertical else [c for c in lista if c.eixos is None]
        eixo = next((v.y0 for v, qual in vistas if qual == "alma"), None)
        for c in na_altura:
            dir_, fundo = _corte(o, f, d, c, x, y, pernas, eixo)
            caixas.append((x, fundo, dir_, y1))
            x = dir_ + 8.0 * mm
        soltos = [c for c in lista if not any(c is k for k in na_altura)]
        soltos = sorted(soltos, key=lambda c: -c.plano) if d.vertical and all(c.eixos is None for c in soltos) else soltos
        for c in soltos:
            dir_, fundo = _corte(o, f, d, c, x, y, pernas)
            caixas.append((x, fundo, dir_, y))
            borda = max(borda, dir_)
            y = fundo - 12.0 * mm
            if y < y0 + 40.0 * mm and c is not soltos[-1]:
                x, y = borda + 6.0 * mm, y1
    else:
        x, y, fundo = x0, y0 - 9.0 * mm, y0
        for c in lista:
            dir_, baixo = _corte(o, f, d, c, x, y, pernas)
            caixas.append((x, baixo, dir_, y))
            fundo = min(fundo, baixo)
            x = dir_ + 4.0 * mm
            if x - x0 > (VISTA_MM - 60.0) * mm:
                x, y = x0, fundo - 12.0 * mm
    dos_cortes = set(f.soldas_dos_cortes)                 # os cortes já levam o símbolo destas
    com_simbolo = dos_cortes | simbolos_de_solda(f, vistas, {k: v for k, v in simbolos.items() if k not in dos_cortes}, faixas)
    giro = 0.0 if simples else giro_da_obra(d, peca)
    for (v, qual), feitas in zip(vistas, faixas):
        if giro and qual == "alma":
            outras = [c for (_v, q), fs in zip(vistas, faixas) if q != "alma" for i, j in fs for x in f.objetos[i:j] if (c := dd.caixa_objeto(x)) is not None]
            na_obra = _na_posicao(f, v, feitas, giro, min((c[1] for c in outras), default=f.caixa()[3]) - 6.0 * mm)
            _triangulo(f, [x for i, j in feitas for x in f.objetos[i:j]], *(na_obra(v.p(s, sum(v.largura(d.perfis[:1])) / 2)) for s in d.acabado), float(np.ptp(v.largura(d.perfis[:1]))) / 2000)
    if pts and pts[1]:
        _inclinacao(f, pts[1], x1 + 14.0 * mm, sum(vistas[0][0].p(0.0, w)[1] for w in vistas[0][0].largura()) / 2)
    if montagem and localizar and any(hasattr(q, "origem") for m in o.f.pilares for q in m.pecas):
        baixo = min(c[1] for c in caixas) - 10.0 * mm if caixas else y1
        if baixo - mpl.altura(o) * mm >= y0 - 1.0 * mm:      # embaixo dos cortes, se couber sem passar do pé do pilar; se não, ao lado deles
            mpl.esquema(mpl.dados(o), f, (marca.marca,), x1 + 12.0 * mm, baixo)
        else:
            mpl.esquema(mpl.dados(o), f, (marca.marca,), max(c[2] for c in caixas) + 6.0 * mm, y1)
    x0, y0, _x1, y1 = f.caixa()
    aco, peso = peca.aco, peso_do_perfil(peca) if simples else peca.peso
    if d.na_chapa and (outros := {x.aco for _p, x in peca.geometria.perfis} - {aco}):
        aco = f"{aco} na chapa e {', '.join(sorted(outros))} nos perfis"
    do_perfil = f"Perfil {marca.perfil} / " if marca.perfil and not simples else ""
    segunda = f"{do_perfil}Aço {aco} / Esc.: 1:{esc} / {_kg(peso)} kg/{'conj' if len(d.corpos) > 1 else 'pç'}"
    cabecalho(f, marca, peca.perfil, segunda, x0, y1 + 13.0 * mm)
    y0 = f.caixa()[1]
    notas = [f"PEÇAS: {posicoes(marca)}"] if any(x.nome != marca.marca for x in marca.pecas) else []
    if getattr(peca, "contraflecha", 0.0):                                    # AS.9l; NBR 8800:2024, 10.2.1
        notas.append(f"CONTRAFLECHA DE {_mm(peca.contraflecha)} mm NO MEIO DO VÃO, PARA CIMA.")
    if d.simples:
        notas.append("Uma ponta cortada pela ligação; a outra no eixo, a definir com a ligação dela." if d.uma_ponta else
                     "Comprimento de eixo a eixo; pontas e chapas de nó a definir com a ligação.")
    if rosca := met.nota_da_rosca(o, marca):
        notas.append(rosca)
    if corte := met.nota_do_cabo(peca.perfil, peca.comprimento):
        notas.append(corte)
    notas += _rasgos(mc.rasgos_da_peca(marca.peca), sum(d.do_perfil) / 2)
    if tres := sorted(com_simbolo & {o.f.chapas.get(s.peca) or str(s.peca) for s in _lista_de_soldas(peca) if s.lados == ps.TRES_LADOS}):
        notas.append(f"SOLDA EM TRÊS LADOS DE CADA PERFIL, SEM O DO VÃO ENTRE ELES: {', '.join(tres)}")
    if d.curva is not None:
        notas.append(nota_da_curva(peca))
    notas += marca.notas
    if simples:
        notas.append(f"PEÇA SIMPLES: SÓ O PERFIL {_dos_conjuntos(marca)}, SEM AS CHAPAS SOLDADAS.")
    elif (soldas := _soldas(o, peca, com_simbolo)):
        notas += soldas
    k = 0
    for nota in notas:
        for linha in sd.quebrar(nota, 110):
            f.texto(N_QUADRO, linha, (x0, y0 - (4.0 + 3.6 * k) * mm), alinhar="esquerda")
            k += 1
    x0, y0, x1, y1 = f.caixa()
    retas = [x for x in vistas if not (giro and x[1] == "alma")]                       # a que girou não se edita por vista
    if tr.cortes or folga:                                   # sem trecho interrompido, o desenho já mede a peça
        f.vistas += [v.do_editor() for v, _qual in retas]
        f.vistas += [{"caixa": [round(float(v), 5) for v in c], "eixo": "", "k": 1.0, "passos": []} for c in caixas]
    doc = _documento(f, nome_do_perfil(marca.marca) if simples else marca.marca, CONJUNTOS, (1500 if simples else 1000) + ordem, marca=marca.marca,
                     elemento_id=peca.elemento_id, elementos=ids_do_modelo(o, marca) if not simples else marca.elementos,
                     pecas=[x.nome for x in marca.pecas], quantidade=marca.quantidade, peso=round(peso, 3), **({"peca_simples": True, TRECHOS: trechos_do_perfil(marca)} if simples else {}),
                     **({"pecas_no_desenho": p} if (p := [x for v, _qual in retas for x in v.pecas(simbolos)]) else {}), escala_gerada=esc, ancoras=ancoras(d),
                     **({"soldas_dos_cortes": f.soldas_dos_cortes} if f.soldas_dos_cortes else {}),
                     **({"interrupcao": list(d.interrupcao)} if d.interrupcao else {}),
                     **({mpl.LOCALIZACAO: mpl.dados(o)} if montagem and o.localizacao_na_folha else {}),
                     dados_das_pecas=dados_das_pecas(o, d, peca),
                     projecoes=[*(v.projecao(qual if qual == "alma" else f"mesa {k}", fs) for k, ((v, qual), fs) in enumerate(zip(vistas, faixas)) if (v, qual) in retas),
                                *(c.projecao for c in lista if c.projecao is not None)])
    return doc, (x1 - x0) / mm, (y1 - y0) / mm, esc


def _medidas(c) -> dict:
    """Da chapa, o que as tags leem."""
    maior, menor = max(c.largura, c.altura), min(c.largura, c.altura)
    return {"espessura": _mm(c.t), "dimensao": f"{_mm(menor)} × {_mm(maior)} × {_mm(c.t)}", "comprimento": _mm(maior), "aco": c.aco}


def _do_perfil(nome: str, aco: str, comprimento: float) -> dict:
    p = pf.catalogo().get(nome)
    paredes = [] if p is None else [_mm(p.tw)] if abs(p.tw - p.tf) < 0.005 or not p.tf else [f"alma {_mm(p.tw)}", f"mesa {_mm(p.tf)}"]
    return {"espessura": " / ".join(paredes), "dimensao": nome, "comprimento": _mm(comprimento), "aco": aco}


def dados_das_pecas(o, d: Desenho, peca) -> dict:
    """MET.30c: {marca: espessura, dimensão, comprimento e aço} do que está no desenho, para as tags; «»: o perfil da peça."""
    das_chapas = {marca: c for c, marca in o.f.chapas.items()}
    saida = {n: _medidas(das_chapas[n]) for n in dict.fromkeys(d.nomes) if n in das_chapas}
    if not isinstance(peca, px.Exata):
        return {**saida, "": _do_perfil(peca.perfil, peca.aco, peca.comprimento)}
    perfis = {id(p): _do_perfil(c.nome, c.aco, c.comprimento) for p, c in peca.geometria.perfis}
    for k, (corpo, nome) in enumerate(zip(d.corpos, d.nomes)):
        if (dados := perfis.get(id(corpo.dados))) is not None:
            saida[nome or (f"#{k}" if k else "")] = dados
    return saida


def _lista_de_soldas(c) -> list:
    """A perna mínima das chapas que os critérios montam ou, no conjunto soldado no modelo (MET.25), a solda de cada peça."""
    return c.soldas if isinstance(c, px.Exata) else [cs.SoldaNoDetalhe(forma, perna) for forma, perna in fb.pernas_dos_criterios(c)]


def _filetes(o, c) -> set[str]:
    """As marcas das chapas soldadas com filete de perna conhecida."""
    return {o.f.chapas.get(s.peca) or str(s.peca) for s in _lista_de_soldas(c) if s.tipo == ps.FILETE and s.perna}


def _tipica(d: Desenho, nome: str, espec: dict) -> dict:
    """A especificação com «TÍP.» na cauda quando a marca se repete na peça. O perfil soldado na chapa traz o comprimento na marca."""
    espec = copy.deepcopy(espec)
    if sum(x == nome or x.partition(" C=")[0] == nome for x in d.nomes) > 1:
        espec["cauda"] = "\n".join(x for x in ("TÍP.", espec["cauda"]) if x)
    return espec


def _por_solda(f: _Folha, oc, d: Desenho, nome: str, espec: dict, alvo, joelho=None) -> tuple:
    """MET.37: o símbolo editável da solda no corte, em `joelho` ou no lugar mais livre em volta de `alvo`; devolve a caixa dele."""
    from estructo.aplicacoes import metalica_editor as me
    folha = SimpleNamespace(escala=f.escala, objetos=f.objetos)
    a = DesenhoPlanta(tipo="Solda", id=dd._novo_id(), pontos=[alvo, alvo], conteudo=_tipica(d, nome, espec), altura_texto=sd.TEXTO_MM)
    a.pontos = [alvo, joelho or me.melhor_lugar(folha, a, oc)[1]]
    me.reservar(folha, a, oc)
    f.objetos.append(simbolo := dd.ObjetoDesenho(nivel=N_SOLDA, anotacao=a))
    f.soldas_dos_cortes[nome] = simbolo.id
    return me.caixa_da_marca(a, f.mm)


def _soldas_do_editor(o, c) -> dict:
    """MET.30: {marca da peça: especificação do símbolo de solda}, pela AWS A2.4 (`desenho.simbolos_metalica`)."""
    from estructo.desenho import simbolos_metalica as sm
    saida, soldas = {}, _lista_de_soldas(c)
    marca = lambda s: o.f.chapas.get(s.peca) or str(s.peca)  # noqa: E731
    na_alma = {marca(s): s for s in soldas if s.tipo == ps.FILETE and s.perna}
    com_as_duas = {marca(s) for s in soldas if s.tipo == ps.TOTAL} & set(na_alma)        # a diagonal do painel (MET.38f3)
    for s in soldas:
        filete, nome = s.tipo == ps.FILETE, marca(s)
        if filete and nome in com_as_duas:
            continue
        q = sm.lado("Filete", tamanho=_mm(s.perna) if s.perna else "", **({"comprimento": _mm(s.trecho), "passo": _mm(s.passo)} if s.passo else {})) if filete else sm.lado("Meio V (bisel)")
        cauda = "\n".join(x for x in ("" if filete else s.tipo.upper(), "" if s.eletrodo == ps.ELETRODOS[0] else s.eletrodo) if x)   # E70XX: nota geral
        if nome in com_as_duas:
            filetes = na_alma[nome]
            nas_pontas, na_alma_ = (" NAS PONTAS", " NA ALMA") if getattr(s.peca, "biseis", ()) else ("", "")
            cauda = f"{cauda}{nas_pontas}\nFILETE {_mm(filetes.perna)}{na_alma_}{', 2 LADOS' if filetes.lados == ps.DOIS_LADOS else ''}"
        saida[nome] = sm.solda(q, dict(q) if s.lados in (ps.DOIS_LADOS, ps.AO_LONGO) else None, contorno=s.lados == ps.CONTORNO, cauda=cauda)
    return saida


def _encosto(caixa, dela, folga: float) -> tuple | None:
    """Onde a caixa da peça encontra a do perfil na vista (o canto do cordão está nele); None se não se tocam."""
    x0, y0, x1, y1 = max(caixa[0], dela[0]), max(caixa[1], dela[1]), min(caixa[2], dela[2]), min(caixa[3], dela[3])
    if x1 - x0 < -folga or y1 - y0 < -folga:
        return None
    return min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)


def simbolos_de_solda(f: _Folha, vistas, especificacoes: dict, faixas=()) -> set[str]:
    """MET.25b: um símbolo de solda (AWS A2.4) por marca, na vista e no canto do encosto em que há mais espaço; devolve as marcas que o têm. A
    marca que se repete na peça leva «TÍP.» na cauda. `faixas` (uma lista por vista): o símbolo entra na da vista em que aponta, e anda com ela."""
    from estructo.aplicacoes import metalica_editor as me
    if not especificacoes:
        return set()
    folha = SimpleNamespace(escala=f.escala, objetos=f.objetos)

    def da_solda(nome: str) -> str:
        return nome if nome in especificacoes else nome.partition(" C=")[0]              # o perfil soldado na chapa traz o comprimento na marca
    ocupado, lugares = me._ocupado(folha), {}
    for k, (v, qual) in enumerate(vistas):
        w0, w1 = v.largura([v.d.corpos[0]])
        (xa, ya), (xb, yb) = v.p(float(v.d.corpos[0].caixa[0][0]), w0), v.p(float(v.d.corpos[0].caixa[1][0]), w1)
        perfil = min(xa, xb), min(ya, yb), max(xa, xb), max(ya, yb)
        for q in v.pecas(especificacoes):
            if "solda" in q and (onde := _encosto(q["caixa"], perfil, 4.0 / 1000)) is not None:
                lugares.setdefault(da_solda(q["marca"]), []).append((0.0 if qual == "alma" else 0.8, onde, k))
    feitas = set()
    for nome, onde in lugares.items():
        espec = _tipica(vistas[0][0].d, nome, especificacoes[nome])
        melhor = None
        for pena, (x0, y0, x1, y1), k in onde:
            for ponta in dict.fromkeys(((x1, y0), (x0, y0), (x1, y1), (x0, y1))):
                d = DesenhoPlanta(tipo="Solda", id=dd._novo_id(), pontos=[ponta, ponta], conteudo=espec, altura_texto=2.0)
                valor, joelho = me.melhor_lugar(folha, d, ocupado, 3.0)
                if melhor is None or valor + pena < melhor[0] - 1e-9:
                    melhor = valor + pena, d, joelho, k
        _v, d, joelho, k = melhor
        d.pontos = [d.pontos[0], joelho]
        me.reservar(folha, d, ocupado)
        f.objetos.append(dd.ObjetoDesenho(nivel=N_SOLDA, anotacao=d))
        if faixas:
            faixas[k].append([len(f.objetos) - 1, len(f.objetos)])
        feitas.add(nome)
    return feitas


def _rasgos(rs, meio: float) -> list[str]:
    """As notas dos rasgos do tubo, que as vistas não mostram. `meio`: mm, do meio do perfil."""
    notas, das_pontas = [], [r for r in rs if not r.passante]
    medidas = [f"{_mm(r.largura)} × {_mm(round(r.s1 - r.s0))} mm" for r in das_pontas]
    if len(medidas) == 2 and medidas[0] == medidas[1]:
        notas.append(f"RASGO NAS DUAS PONTAS, DE LADO A LADO DO TUBO, NO PLANO DA CHAPA DE NÓ: {medidas[0]}")
    else:
        notas += [f"RASGO NA PONTA {'ESQUERDA' if r.s0 < meio else 'DIREITA'}, DE LADO A LADO DO TUBO, NO PLANO DA CHAPA DE NÓ: {m}" for r, m in zip(das_pontas, medidas)]
    for r in (r for r in rs if r.passante):
        comp = r.s1 - r.s0
        notas.append(f"RASGO PASSANTE PARA A CHAPA DO CRUZAMENTO: {_mm(r.largura)} × {_mm(round(comp))} mm")
        de = [f"DE {_mm(round(x))} A {_mm(round(x + comp))} mm" for x in (r.s0, r.outro)]
        notas.append(f"POSIÇÃO DELE: {de[0]} NUM LADO DO TUBO E {de[1]} NO OUTRO" if abs(r.outro - r.s0) > 0.5 else f"POSIÇÃO DELE: {de[0]}, NOS DOIS LADOS DO TUBO")
    return notas


def _soldas(o, c, fora=frozenset()) -> list[str]:
    """As notas das soldas sem símbolo no desenho (`fora`: as marcas que o têm). As lidas de um projeto de fabricação trazem a solda dele."""
    soldas = _lista_de_soldas(c)
    por: dict[tuple, dict[str, float]] = {}
    for s in soldas:
        if (nome := o.f.chapas.get(s.peca) or str(s.peca)) not in fora:
            por.setdefault((s.tipo, s.lados, s.eletrodo, (s.trecho, s.passo)), {})[nome] = s.perna
    notas = []
    for (tipo, lados, eletrodo, (trecho, passo)), pecas in por.items():
        onde = {ps.CONTORNO: " EM TODO O CONTORNO", ps.DOIS_LADOS: " NOS DOIS LADOS", ps.UM_LADO: " EM UM LADO", ps.AO_LONGO: " NOS DOIS LADOS, AO LONGO DO PERFIL",
                ps.TRES_LADOS: " EM TRÊS LADOS"}[lados]
        aco = f", {eletrodo}" if eletrodo != ps.ELETRODOS[0] else ""           # o E70XX é o da nota geral
        quanto = f", {_mm(trecho)} mm A CADA {_mm(passo)} mm" if passo else ""
        notas.append(f"SOLDA DE {tipo.upper()}{onde}{quanto}{aco}: " + "; ".join(f"{m} {_mm(v)} mm" if v else m for m, v in sorted(pecas.items())))
    return notas


# --- chapas -------------------------------------------------------------------------------------------------------------
def nome_da_chapa(marca: str) -> str:
    return f"Chapa {marca}"


def chapa(o, c, marca: str, ordem: int, cabecalho, livre=None):
    """A chapa na maior escala em que ela cabe em `CHAPA_MM` e num dos espaços `livre` (mm)."""
    if c.esticador:                                          # MET.39b: compra-se pronto
        return met.esticador(o, c, marca, ordem, nome_da_chapa(marca), cabecalho)
    if escolhida := o.escala(nome_da_chapa(marca), 0):
        return _chapa_na_escala(o, c, marca, ordem, cabecalho, escolhida)
    esc = next(e for e in ESCALAS if max(c.largura, c.altura) / e <= CHAPA_MM or e == ESCALAS[-1])
    while True:
        doc = _chapa_na_escala(o, c, marca, ordem, cabecalho, esc)
        maiores = [x for x in ESCALAS if x > esc]
        if not livre or not maiores:
            return doc
        x0, y0, x1, y1 = fl.caixa_ocupada(doc)
        if any((x1 - x0) * 1000 / esc <= a and (y1 - y0) * 1000 / esc <= b for a, b in livre):
            return doc
        esc = maiores[0]


def _arcos(contorno) -> tuple[list[tuple], list[tuple]]:
    """([(ponto do meio, raio)] dos arcos desenhados em lados, vértices que se cotam). O arco é a sequência de cantos que giram pouco e por igual; dele só
    se cotam as pontas e o raio (AS.6e)."""
    n = len(contorno)

    def giro(k: int) -> float:
        (a, b), (c, d), (e, g) = contorno[k - 1], contorno[k % n], contorno[(k + 1) % n]
        return math.atan2((c - a) * (g - d) - (d - b) * (e - c), (c - a) * (e - c) + (d - b) * (g - d))
    giros = [giro(k) for k in range(n)]
    curvo = [0.0 < abs(g) < math.radians(20.0) for g in giros]
    lado = [math.dist(contorno[k], contorno[(k + 1) % n]) for k in range(n)]
    # as medidas vêm em décimos de milímetro, que no lado curto pesam no ângulo
    igual = [curvo[k] and curvo[(k + 1) % n] and abs(giros[k] - giros[(k + 1) % n]) < max(math.radians(0.5), 0.3 / max(lado[k], 1.0)) for k in range(n)]
    if n >= 12 and all(igual):                                               # a chapa redonda
        xs, ys = zip(*contorno)
        return [(tuple(map(float, contorno[0])), (max(xs) - min(xs) + max(ys) - min(ys)) / 4)], []
    comeco = next((k for k in range(n) if not igual[k - 1]), 0)              # não parte um arco no fim da lista
    arcos, fora, k = [], set(), comeco
    while k < comeco + n:
        j = k
        while j < comeco + n and igual[j % n]:
            j += 1
        if j - k >= 3:
            q = np.array([contorno[i % n] for i in range(k, j + 1)], float)
            meio = q[len(q) // 2]
            r = q - meio                                                     # a circunferência que melhor passa por todos, por causa dos décimos
            u, v, w = np.linalg.lstsq(np.c_[2 * r, np.ones(len(r))], (r * r).sum(axis=1), rcond=None)[0]
            arcos.append((tuple(map(float, meio)), math.sqrt(w + u * u + v * v)))
            fora |= {i % n for i in range(k, j + 1)}
        k = j + 1
    return arcos, [p for i, p in enumerate(contorno) if i not in fora]


def _do_raio(contorno, meio, raio: float) -> str:
    """O raio do arco. O que entra na chapa e é o de um tubo redondo do catálogo sai com o dele: os décimos de milímetro dos cantos dão meio milímetro para mais ou para menos (MET.25u)."""
    from shapely.geometry import Point, Polygon
    if Polygon(contorno).convex_hull.exterior.distance(Point(meio)) > 1.0:
        do_tubo = min((p.h / 2 for p in pf.catalogo().values() if p.forma == "TC"), key=lambda r: abs(r - raio), default=0.0)
        if abs(do_tubo - raio) <= RAIO_DO_TUBO:
            return f"R{_mm(round(do_tubo, 1))}"
    return f"R{raio:.0f}"


RAIO_DO_TUBO = 0.5                             # mm
CURVA_MM = 60.0                                # mm de papel do arco da chapa calandrada


def _biseis(c) -> list[tuple]:
    """[(ponta, ponta, mm que o bisel tira, o texto, se ele está na face que se vê)]: a linha em que o bisel acaba (MET.25m)."""
    saida, n = [], len(c.contorno)
    for x1, y1, x2, y2, graus in getattr(c, "biseis", ()):
        tira = c.t * math.tan(math.radians(abs(graus)))
        k = min(range(n), key=lambda k: math.dist(sorted((c.contorno[k], c.contorno[(k + 1) % n]))[0], (x1, y1)) + math.dist(sorted((c.contorno[k], c.contorno[(k + 1) % n]))[1], (x2, y2)))
        dentro = ps.deslocado(c.contorno, {k: -tira})
        saida.append((dentro[k], dentro[(k + 1) % n], tira, f"Bisel {_mm(round(tira, 1))} × {_mm(c.t)} ({_mm(abs(graus))}°){'' if graus < 0 else ', face oposta'}", graus < 0))
    return saida


def _chapa_na_escala(o, c, marca: str, ordem: int, cabecalho, escala: int):
    """O contorno com as cotas dos furos em cima e à esquerda e as dos cantos à direita e embaixo; a dobrada, com a seção."""
    f = _Folha(escala)
    f.com_meio = True
    mm, n = f.mm, o.f.quantas[c]
    f.em(0.0, 0.0)
    f.anel(N_CHAPA, c.contorno)
    aberturas, oc = getattr(c, "aberturas", ()), mv.Ocupado()
    for v in getattr(c, "vazios", ()):
        f.anel(N_CHAPA if v in aberturas else N_FURO, v)
    for a, b in ((p, q) for v in aberturas for p, q in zip(v, (*v[1:], v[0]))):
        oc.reta(f.p(a), f.p(b))
    for a, b in zip(c.contorno, [*c.contorno[1:], c.contorno[0]]):
        oc.reta(f.p(a), f.p(b))
    for x, y, d in c.furos:
        furo(f, f.p((x, y)), d, rotulo=False)                # a chamada de cada diâmetro vem embaixo
        oc.caixa(*f.p((x - d / 2, y - d / 2)), *f.p((x + d / 2, y + d / 2)))
    L, H = c.largura, c.altura
    alto, larg = f.p((0, H))[1], f.p((L, 0))[0]

    def fila(valores, onde, pe, em_pe, acumular):
        # de meio em meio milímetro, para os trechos somarem a medida toda
        pos = {f.p((v, v))[1 if em_pe else 0]: round(2 * v) / 2 for v in _unicos(valores)}
        mv.corrente(f, list(pos), onde, em_pe=em_pe, pes={q: pe for q in pos}, oc=oc, medidas=pos, alem=not acumular)
        if not acumular:
            return
        s, desde = -1.0 if em_pe else 1.0, len(f.objetos)
        for (q, v), lugar in zip(pos.items(), _espalhar(list(pos), 2.9 * mm)):
            t = _mm(v)
            z = onde + s * (3.4 * mm + _largura(t, sd.TEXTO_MM) * mm / 2)
            f.texto(N_COTA, t, (z, lugar) if em_pe else (lugar, z), angulo=0.0 if em_pe else math.pi / 2)
            meia, x, y = _largura(t, sd.TEXTO_MM) * mm / 2, *((z, lugar) if em_pe else (lugar, z))
            dx, dy = (meia, 1.3 * mm) if em_pe else (1.3 * mm, meia)
            oc.caixa(x - dx, y - dy, x + dx, y + dy)         # nenhuma chamada em cima do número
        f.juntar(ACUMULADAS, desde)
    rodas = _furos_em_roda(c.furos)
    da_roda = {q for r in rodas for q in r.furos}
    centros = [f_[:2] for f_ in (*(q for q in c.furos if q not in da_roda), *getattr(c, "oblongos", ()))]
    redonda = _redonda(c.contorno)                          # o disco: o diâmetro diz tudo, sem cota nos lados do polígono
    centros += [r.centro for r in rodas if redonda is None or math.dist(r.centro, redonda[0]) > 0.5]
    xs, ys = [x for x, _y in centros], [y for _x, y in centros]
    janelas = [_janela(v) for v in aberturas]               # MET.42b: a redonda e a girada pelo centro; as outras, de lado a lado
    xs, ys = xs + [x for _t, cx, _cy in janelas for x in cx], ys + [y for _t, _cx, cy in janelas for y in cy]
    for x1, y1, x2, y2, *_r in getattr(c, "dobras", ()):                    # AS.7: a linha de dobra em cota
        xs += [x1] if abs(x1 - x2) < 0.05 else []
        ys += [y1] if abs(y1 - y2) < 0.05 else []
    if redonda is None or xs:
        fila([0.0, L, *xs], alto + FILA_MM * mm, alto, False, bool(xs))
    numeros = (_largura(f"{L:.0f}", sd.TEXTO_MM) + 3.4) * mm if xs else 0.0
    # o canto redondo volta ao vértice (MET.42b); o arco que não se fecha num canto se cota pelas pontas e o raio (AS.6e)
    cantos, nos_cantos = _sem_arcos(c.contorno) if redonda is None else ([], [])
    arcos, cantos = _arcos(cantos) if cantos else ([], [])
    if redonda is None or ys:
        fila([0.0, H, *ys], -FILA_MM * mm, 0.0, True, bool(ys))
    cantos_x, cantos_y = _unicos([0.0, L, *(x for x, _y in cantos)]), _unicos([0.0, H, *(y for _x, y in cantos)])
    for r in sorted({r for r, _p in nos_cantos}):
        lugares = [p for x, p in nos_cantos if x == r]
        mv.chamada_livre(f, oc, [f"{len(lugares)} × R{_mm(r)}" if len(lugares) > 1 else f"R{_mm(r)}"], f.p(lugares[0]), raio=0.0, nivel=N_CHAPA)
    if len(cantos_x) > 2 and redonda is None:
        fila(cantos_x, -FILA_MM * mm, 0.0, False, False)
    if len(cantos_y) > 2 and redonda is None:
        fila(cantos_y, larg + FILA_MM * mm, larg, True, False)
    for d, quantos in sorted(Counter(d for *_p, d in c.furos).items()):
        x, y, _d = max((q for q in c.furos if q[2] == d), key=lambda q: (q[0] + q[1], q[0]))
        mv.chamada_livre(f, oc, [f"{quantos}ø{_mm(d)}"], f.p((x, y)), raio=d / 2000.0, nivel=N_FURO)
    for v, (textos, _cx, _cy) in zip(aberturas, janelas):
        mv.chamada_livre(f, oc, textos, f.p(max(v, key=lambda p: p[0] + p[1])), raio=0.0, nivel=N_CHAPA)
    for meio, raio in arcos:
        mv.chamada_livre(f, oc, [_do_raio(c.contorno, meio, raio)], f.p(meio))
    for r in rodas:
        _roda(f, oc, r, sozinha=redonda is not None and len(centros) == 0)
    if redonda is not None:
        (x, y), raio = redonda
        mv.chamada_livre(f, oc, [f"DISCO ø{_mm(2 * raio)}"], f.p((x, y)), raio=raio / 1000.0)
    for a, b, tira, texto, na_frente in _biseis(c):
        f.reta(N_CHAPA, a, b, cheia=na_frente)
        meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        cabe = 2 * _largura(texto, sd.TEXTO_MM) * mm < larg    # na chapa grande, para dentro, longe das cotas; na pequena, onde houver lugar
        lado = (math.copysign(4.0, L / 2 - meio[0]), math.copysign(4.0, H / 2 - meio[1])) if cabe else (1.0, -1.0)
        mv.chamada_livre(f, oc, [texto], f.p(meio), raio=0.0, nivel=N_CHAPA, preferir=lado)
    if isinstance(c, px.ChapaExata) and (c.dobras or c.bordas or c.oblongos or c.escareados):
        _trabalho_da_chapa(f, oc, c)
    x0, y0, _x1, y1 = f.caixa()
    dobra, da_dobra = getattr(c, "dobra", ()), len(f.objetos)
    curva = getattr(c, "calandrada", 0.0)
    # o arco da calandrada pode ser grande para a escala da dobra
    na = next((e for e in (5, 10, 20, 25, 50) if max(map(max, dobra)) / e <= CURVA_MM), 50) if curva and dobra else 5
    secoes = [(f"CURVA DA CHAPA (1:{na})" if curva else "SEÇÃO DA DOBRA (1:5)", dobra)] if dobra else [(f"SEÇÃO {x}-{x} (1:5)", s) for x, (_l, s) in zip(LETRAS, getattr(c, "secoes", ()))]
    for titulo, secao in secoes:                             # uma embaixo da outra
        ks = f.escala / na if curva else 5.0 / f.escala if f.escala < 5 else f.escala / 5.0
        q = np.array(secao)
        f.texto(N_SUBTITULO, titulo, (0.0, y0 - 6.0 * mm), altura_mm=SUBTITULO_MM, alinhar="esquerda")
        f.em(FILA_MM * 1.6 * mm, y0 - (12.0 + FILA_MM) * mm - ks * q[:, 1].max() / 1000.0, ks)
        f.anel(N_CHAPA, secao)
        (a, b), (p0, p1) = f.p((0, 0)), f.p(tuple(q.max(0)))
        y0 = b
        mv.corrente(f, [a, p0], p1 + FILA_MM * mm, pes={a: p1, p0: p1}, medidas={a: 0.0, p0: float(q[:, 0].max())})
        mv.corrente(f, [b, p1], a - FILA_MM * mm, em_pe=True, pes={b: a, p1: a}, medidas={b: 0.0, p1: float(q[:, 1].max())})
        f.em(0.0, 0.0)
    depois = len(f.objetos)
    curvada = f" (desenvolvida, raio externo {_mm(curva)})" if curva else " (desenvolvida)" if dobra or getattr(c, "dobras", ()) else ""
    descricao = f"Ch ø{_mm(2 * redonda[1])} × {_mm(c.t)}" if redonda is not None else f"Ch {_mm(L)} × {_mm(H)} × {c.espessura_escrita}{curvada}"
    cabecalho(f, fb.Marca(marca, c, [None] * n), descricao, f"Aço {c.aco} / Esc.: 1:{f.escala} / {_kg(c.peso)} kg/pç", x0, max(y1, alto + (FILA_MM + 3.6) * mm + numeros) + 9.0 * mm)
    inteira = [[0, da_dobra], [depois, len(f.objetos)]]
    return _documento(f, nome_da_chapa(marca), CHAPAS, 2000 + ordem, marca=marca, quantidade=n, peso=round(c.peso, 3),
                      projecoes=[projecao("chapa", ES, EU, (0.0, 0.0), (0.0, 0.0, L / 1000, H / 1000), inteira)],
                      escala_gerada=f.escala, ancoras=ancoras_da_chapa(c, marca), dados_das_pecas={"": _medidas(c)},
                      **({"elementos": ids} if (ids := [i for i, q in o.f.formas_do_modelo.items() if q == c]) else {}))


class _RodaDeFuros(NamedTuple):
    centro: tuple[float, float]
    diametro: float
    inicio: float                                           # °, do primeiro a partir da horizontal
    furos: tuple


def _furos_em_roda(furos) -> list[_RodaDeFuros]:
    """AS.7b: os furos iguais, cinco ou mais, espalhados por igual num círculo. Um só grupo por diâmetro de furo."""
    saida = []
    for d in sorted({q[2] for q in furos}):
        meus = [q for q in furos if q[2] == d]
        centro = tuple(sum(q[k] for q in meus) / len(meus) for k in (0, 1))
        raios = [math.dist(q[:2], centro) for q in meus]
        angulos = sorted(math.degrees(math.atan2(q[1] - centro[1], q[0] - centro[0])) % 360.0 for q in meus)
        passo = 360.0 / len(meus)
        folga = math.degrees(0.15 / max(raios[0], 0.15))     # a ficha guarda décimos de mm
        if len(meus) >= 5 and raios[0] > d and max(raios) - min(raios) <= 0.2 and \
                all(abs((b - a) % 360.0 - passo) <= 2 * folga for a, b in zip(angulos, [*angulos[1:], angulos[0]])):
            inicio = sum(a - k * passo for k, a in enumerate(angulos)) / len(angulos)
            saida.append(_RodaDeFuros(centro, round(2 * sum(raios) / len(raios), 1), round(inicio, 1) % passo, tuple(meus)))
    return saida


def _redonda(contorno) -> tuple[tuple[float, float], float] | None:
    """(centro, raio) da chapa em disco, com o contorno em lados curtos e iguais; None nas outras."""
    n = len(contorno)
    if n < 16:
        return None
    centro = tuple(sum(p[k] for p in contorno) / n for k in (0, 1))
    raios = [math.dist(p, centro) for p in contorno]
    lados = [math.dist(a, b) for a, b in zip(contorno, [*contorno[1:], contorno[0]])]
    return (centro, sum(raios) / n) if max(raios) - min(raios) <= 0.3 and max(lados) - min(lados) <= 0.5 else None


def _janela(v) -> tuple[list[str], list[float], list[float]]:
    """MET.42b: (a chamada, os x e os y que se cotam) de uma abertura da chapa."""
    roda = _redonda(v)
    if roda:
        return [f"ABERTURA ø{_mm(2 * roda[1])}"], [roda[0][0]], [roda[0][1]]
    cantos, arcos = _sem_arcos(v)
    if rasgo := _rasgo(v):                                   # as pontas são meias-voltas: não há vértice a que voltar
        cantos, arcos = rasgo
    raios = sorted({r for r, _p in arcos})
    embaixo = [" e ".join(f"R{_mm(r)}" for r in raios)] if raios else []
    xs, ys = ([f(p[k] for p in v) for f in (min, max)] for k in (0, 1))
    if len(cantos) == 4:
        d = [np.array(cantos[(k + 1) % 4]) - np.array(cantos[k]) for k in range(4)]
        a, b = (float(np.linalg.norm(d[k])) for k in (0, 1))
        giro = math.degrees(math.atan2(d[0][1], d[0][0])) % 180.0
        if abs(float(d[0] @ d[1])) < 0.005 * a * b and np.linalg.norm(d[0] + d[2]) < 0.5 and 0.3 < giro % 90.0 < 89.7:
            a, b, giro = (a, b, giro) if a >= b else (b, a, (giro + 90.0) % 180.0)
            meio = [sum(p[k] for p in cantos) / 4 for k in (0, 1)]
            return [f"ABERTURA {_mm(round(a))} × {_mm(round(b))}, a {_mm(round(giro, 1))}°", *embaixo], [meio[0]], [meio[1]]
    return [f"ABERTURA {' × '.join(_mm(round(q[1] - q[0], 1)) for q in (xs, ys))}", *embaixo], xs, ys


def _rasgo(v):
    """Como `_sem_arcos`, para o rasgo de pontas redondas: os cantos do retângulo em volta e o raio, a meia largura. Nada, se não for um."""
    from shapely.geometry import Polygon
    g = Polygon(v)
    cantos = list(g.minimum_rotated_rectangle.exterior.coords)[:4]
    a, b = sorted(math.dist(cantos[k], cantos[k + 1]) for k in (0, 1))
    if len(v) < 16 or abs(g.area - (a * b - (1 - math.pi / 4) * a * a)) > 0.01 * a * a or b - a < 0.5:
        return None
    return cantos, [(round(a) / 2 if abs(a - round(a)) < 0.3 else round(a / 2, 1), cantos[0])]


def _sem_arcos(contorno) -> tuple[list, list]:
    """MET.42b: (o contorno com cada canto redondo de volta ao vértice dos dois lados, [(raio, meio do arco)]). O arco vem em cordas iguais, de até 12° cada uma; a
    cota vai ao vértice, e o raio, à chamada. O arco que não se fecha num canto fica como está."""
    n = len(contorno)
    lados = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(contorno, (*contorno[1:], contorno[0]))]
    L = [math.hypot(*d) for d in lados]
    giro = [math.degrees(math.atan2(lados[k - 1][0] * lados[k][1] - lados[k - 1][1] * lados[k][0], lados[k - 1][0] * lados[k][0] + lados[k - 1][1] * lados[k][1])) for k in range(n)]
    # o lado k é corda quando continua, com o mesmo comprimento e a mesma virada, num vizinho
    def segue(k: int) -> bool:
        a, b = k % n, (k + 1) % n
        return abs(L[a] - L[b]) < 0.25 and 0.5 < abs(giro[b]) < 12.5
    corda = [segue(k) or segue(k - 1) for k in range(n)]
    if all(corda) or not any(corda):
        return list(contorno), []
    k0 = next(k for k in range(n) if not corda[k])
    saida, arcos, k = [], [], k0 + 1
    while k <= k0 + n:                                       # do vértice em que acaba um lado reto ao vértice em que começa o outro
        if not corda[k % n]:
            saida.append(tuple(contorno[k % n]))
            k += 1
            continue
        fim = k
        while corda[fim % n]:
            fim += 1
        a, b, u, v = contorno[k % n], contorno[fim % n], lados[(k - 1) % n], lados[fim % n]
        det = u[0] * v[1] - u[1] * v[0]
        t = ((b[0] - a[0]) * v[1] - (b[1] - a[1]) * v[0]) / det if abs(det) > 1e-6 * math.hypot(*u) * math.hypot(*v) else -1.0
        q = (a[0] + t * u[0], a[1] + t * u[1])
        # no canto, o lado reto vira meia corda ao entrar no arco; se vira uma inteira, ele também é corda, de comprimento um pouco diferente (AS.6e)
        segue_o_arco = L[k % n] > 10.0 and max(abs(giro[k % n]), abs(giro[fim % n])) > 0.75 * abs(giro[(k + 1) % n])
        if fim - k < 3 or segue_o_arco or t <= 0 or abs(math.dist(q, a) - math.dist(q, b)) > 0.5:
            saida += [tuple(contorno[j % n]) for j in range(k, fim + 1)]
        else:
            saida.append(q)
            r = math.dist(q, a) / math.tan(abs(math.atan2(det, u[0] * v[0] + u[1] * v[1])) / 2)          # pela tangente: as cordas vêm em décimos de mm
            meio_mm = round(2 * r) / 2
            arcos.append((meio_mm if abs(r - meio_mm) < 0.15 else round(r, 1), contorno[(k + fim) // 2 % n]))
        k = fim + 1
    return saida, arcos


def _roda(f, oc, r: _RodaDeFuros, sozinha: bool) -> None:
    """O círculo que passa nos furos, com o diâmetro e o ângulo do primeiro. No disco sem mais nada, o ângulo não faz diferença."""
    n, (x, y), raio = len(r.furos), r.centro, r.diametro / 2
    volta = [f.p((x + raio * math.cos(math.radians(a)), y + raio * math.sin(math.radians(a)))) for a in range(0, 361, 6)]
    for a, b in zip(volta[::2], volta[1::2]):
        f.prim(N_EIXO, "Linha", [a, b])
    for dx, dy in ((2.0, 0.0), (0.0, 2.0)):
        (px_, py), mm = f.p(r.centro), f.mm
        f.prim(N_EIXO, "Linha", [(px_ - dx * mm, py - dy * mm), (px_ + dx * mm, py + dy * mm)])
    textos = [f"{n} furos no círculo ø{_mm(r.diametro)}", f"a cada {_mm(360.0 / n)}°" + ("" if sozinha else f", o 1º a {_mm(r.inicio)}°")]
    mv.chamada_livre(f, oc, textos, f.p(r.centro), raio=raio / 1000.0)


LETRAS = "ABCDEFGHJKLMNPQRSTUVWXYZ"


def _marcar_secoes(f, oc, c) -> None:
    """AS.7b: onde passa cada corte da chapa com dobras em mais de uma direção: o traço e a letra em cada ponta, por fora do contorno."""
    mm = f.mm
    for nome, ((x1, y1, x2, y2), _secao) in zip(LETRAS, c.secoes):
        p, q = (np.array(f.p(z)) for z in ((x1, y1), (x2, y2)))
        e = (q - p) / np.linalg.norm(q - p)
        lado = np.array([-e[1], e[0]]) if abs(e[0]) > abs(e[1]) else np.array([e[1], -e[0]])
        for ponta, para in ((p, -e), (q, e)):                # entre o contorno e a fila de cotas
            a, b = ponta + 0.8 * mm * para, ponta + 4.2 * mm * para
            f.prim(N_SUBTITULO, "Linha", [tuple(a), tuple(b)])
            t = (a + b) / 2 + 2.0 * mm * lado
            f.texto(N_SUBTITULO, nome, tuple(t), altura_mm=SUBTITULO_MM)
            oc.caixa(*(np.minimum(a, t) - 1.5 * mm), *(np.maximum(a, t) + 1.5 * mm))


def _trabalho_da_chapa(f, oc, c) -> None:
    """AS.7: as linhas de dobra com o ângulo, o lado e o raio; os chanfros de solda; os furos oblongos e os escareados."""
    _marcar_secoes(f, oc, c)
    por_boca: dict[tuple, list] = {}
    for x, y, *r in c.escareados:
        f.prim(N_FURO, "Círculo", [f.p((x, y))], raio=r[0] / 2000.0)
        por_boca.setdefault(tuple(r), []).append((x, y))
    for (boca, angulo, face), quais in por_boca.items():
        x, y = min(quais, key=lambda q: (q[0] + q[1], q[0]))
        mv.chamada_livre(f, oc, [f"{len(quais)} esc. ø{_mm(boca)} × {_mm(angulo)}°" + (" POR TRÁS" if face == ps.CHANFRO_ATRAS else "")],
                         f.p((x, y)), raio=boca / 2000.0, nivel=N_FURO)
    for x1, y1, x2, y2, *_r in c.dobras:                     # nenhuma chamada em cima de uma linha de dobra
        oc.reta(f.p((x1, y1)), f.p((x2, y2)))
    for x1, y1, x2, y2, angulo, raio in c.dobras:
        a, b = f.p((x1, y1)), f.p((x2, y2))
        _tracejar(f, N_EIXO, a, b, (6.0, 1.2, 1.2, 1.2))
        lado = "PARA CIMA" if angulo > 0 else "PARA BAIXO"
        mv.chamada_livre(f, oc, [f"DOBRAR {_mm(abs(angulo))}° {lado}", f"R{_mm(raio)}"], tuple(p + 0.2 * (q - p) for p, q in zip(a, b)))
    for largura, comprimento in sorted({(d, comp) for _x, _y, d, comp, _g in c.oblongos}):
        iguais = [o for o in c.oblongos if o[2:4] == (largura, comprimento)]
        x, y, *_r = max(iguais, key=lambda o: (o[0] + o[1], o[0]))
        mv.chamada_livre(f, oc, [f"{len(iguais)} obl. {_mm(largura)} × {_mm(comprimento)}"], f.p((x, y)), raio=largura / 2000.0, nivel=N_FURO)
    por: dict[tuple, list[int]] = {}
    for k, *r in c.bordas:
        por.setdefault(tuple(r), []).append(k)
    for (angulo, nariz, face), ks in por.items():
        onde = {ps.CHANFRO_NA_FRENTE: "", ps.CHANFRO_ATRAS: " POR TRÁS"}.get(face, " DOS DOIS LADOS")
        for k in ks:
            p, q = c.contorno[k], c.contorno[(k + 1) % len(c.contorno)]
            mv.chamada_livre(f, oc, [f"CHANFRO {_mm(angulo)}°{onde}", f"nariz {_mm(nariz)}"], f.p(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)))


def simbologia(furos=()):
    """O quadro com o símbolo de cada furo e o parafuso dele: os do quadro do escritório e os outros diâmetros da obra (`furos`, mm)."""
    f = _Folha(1)
    mm = f.mm
    parafusos = {d: nome for nome, (_p, d, _r) in fb.PARAFUSOS.items()}
    itens = sf.quadro([(d, parafusos[d]) for d in sorted(set(furos)) if d in parafusos])
    w, h, por_linha = 42.0 * mm, 8.0 * mm, 5
    f.texto(N_SUBTITULO, "SIMBOLOGIA DOS FUROS", (0.0, 4.0 * mm), altura_mm=SUBTITULO_MM, alinhar="esquerda")
    for k, (_s, d, nome) in enumerate(itens):
        x, y = (k % por_linha) * w, -(k // por_linha) * h
        f.prim(N_QUADRO, "Polilinha", [(x, y), (x + w, y), (x + w, y - h), (x, y - h)], fechada=True)
        r = 1.5 * mm
        c = (x + 5.0 * mm, y - h / 2)
        f.prim(N_FURO, "Círculo", [c], raio=r)
        _simbolo(f, c, r, d)
        f.texto(N_QUADRO, f"ø{_mm(d)} | Par. {nome}", (x + 9.0 * mm, y - h / 2), alinhar="esquerda")
    return _documento(f, "Simbologia dos furos", CHAPAS, 1998)


def _kg(v: float) -> str:
    return f"{v:.2f}".replace(".", ",")


def posicoes(marca: fb.Marca) -> str:
    nomes = Counter(x.nome for x in marca.pecas)
    lista = [f"{k} ({n}X)" if n > 1 else k for k, n in nomes.items()]
    return ", ".join(lista[:12]) + (f" e mais {len(lista) - 12}" if len(lista) > 12 else "")
