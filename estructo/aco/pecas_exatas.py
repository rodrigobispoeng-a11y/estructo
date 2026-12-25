"""As peças já detalhadas do edifício (`modelo.pecas_detalhadas`) como a fábrica as recebe: comprimento, peso, chapas uma a uma (MET.22d).

Têm a mesma cara das que `aco.fabricacao` monta pelos critérios, para as listas e as pranchas não distinguirem a origem. Tudo em mm e kg.
O peso é o do material: massa do catálogo vezes o comprimento no perfil, área com os furos descontados na chapa. Sem Qt.
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import InitVar, dataclass, field
from functools import cached_property

import numpy as np

from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo import perfis_metalicos as pf

DENSIDADE = 7850e-9              # kg/mm³
DE_FRENTE = 0.995                # cosseno: o furo é perpendicular à chapa


def _normal(p: np.ndarray) -> np.ndarray:
    """O vetor área do contorno plano."""
    q = p - p[0]
    return np.cross(q, np.roll(q, -1, 0)).sum(0) / 2


def eixo_do_perfil(faces) -> np.ndarray:
    """Unitário: a direção em que as arestas somam mais comprimento."""
    soma: list[list] = []
    for f in faces:
        d = np.roll(f, -1, 0) - f
        for v, n in zip(d, np.linalg.norm(d, axis=1)):
            if n < 1.0:
                continue
            u = v / n
            g = next((g for g in soma if abs(float(g[0] @ u)) > 0.9998), None)
            if g is None:
                soma.append([u, n])
            else:
                g[1] += n
    return max(soma, key=lambda g: g[1])[0] if soma else np.array([1.0, 0.0, 0.0])


@dataclass(frozen=True)
class ChapaExata:
    """A chapa como sai do corte, de qualquer contorno; a dobrada com o desenvolvimento e a seção (`dobra`)."""
    marca: str
    largura: float
    altura: float
    t: float
    aco: str
    contorno: tuple
    furos: tuple = ()
    dobra: tuple = ()
    prefixo: str = "CH"
    chanfros: tuple = ()

    @property
    def area(self) -> float:
        c = self.contorno
        return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(c, (*c[1:], c[0])))) / 2 - sum(math.pi * d * d / 4 for _x, _y, d in self.furos)

    @property
    def peso(self) -> float:
        return self.area * self.t * DENSIDADE

    @property
    def pintura(self) -> float:
        return 2 * self.area * 1e-6


def chapa(parte: pd.ParteDetalhada) -> ChapaExata:
    """O contorno da face maior deitado pelo lado mais comprido, com os furos perpendiculares a ela."""
    faces = [np.asarray(f, float) for f in parte.faces]
    vetores = [_normal(f) for f in faces]
    areas = [float(np.linalg.norm(v)) for v in vetores]
    k = int(np.argmax(areas))
    n = vetores[k] / areas[k]
    dobrada = _dobrada(parte, faces, n)
    if dobrada is not None:
        return dobrada
    e = min((np.eye(3)[j] for j in range(3)), key=lambda v: abs(float(v @ n)))
    x = np.cross(e, n)
    x /= np.linalg.norm(x)
    y = np.cross(n, x)
    q = _silhueta(faces, vetores, n, x, y)
    ex = _deitada(q)
    R = np.array([ex, (-ex[1], ex[0])])
    q = q @ R.T
    canto = q.min(0)
    q = q - canto
    furos = []
    for f in parte.furos:
        if abs(float(np.dot(f[3:6], n))) > DE_FRENTE:
            c = R @ np.array([np.dot(f[:3], x), np.dot(f[:3], y)]) - canto
            furos.append((round(float(c[0]), 1), round(float(c[1]), 1), f[6]))
    larg, alt = q.max(0)
    return ChapaExata(parte.marca, round(float(larg), 1), round(float(alt), 1), _espessura(parte, faces, n), parte.aco,
                      tuple((round(float(a), 1), round(float(b), 1)) for a, b in q), tuple(sorted(furos)))


def _silhueta(faces, vetores, n, x, y) -> np.ndarray:
    """O contorno da chapa vista de frente, com o chanfro da solda dentro."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    ps = [Polygon(np.column_stack([f @ x, f @ y])).buffer(0.05, join_style="mitre") for f, v in zip(faces, vetores)
          if abs(float(v @ n)) > 0.05 * float(np.linalg.norm(v)) > 0]
    q = unary_union(ps).buffer(-0.05, join_style="mitre").simplify(0.1)
    q = max(q.geoms, key=lambda g: g.area) if hasattr(q, "geoms") else q
    return np.array(q.exterior.coords)[:-1]


def _espessura(parte, faces, n) -> float:
    return float(parte.espessura or round(float(np.ptp(np.concatenate(faces) @ n)), 1))


def _deitada(q: np.ndarray) -> np.ndarray:
    """A direção, das arestas do contorno, em que a caixa fica menor; o lado maior dela na horizontal."""
    d = np.roll(q, -1, 0) - q
    n = np.linalg.norm(d, axis=1)
    melhor = None
    for u, comp in zip(d[n > 1.0], n[n > 1.0]):
        u = u / comp
        a, b = np.ptp(q @ u), np.ptp(q @ np.array([-u[1], u[0]]))
        chave = (round(a * b / 100.0), -round(comp))
        if melhor is None or chave < melhor[0]:
            melhor = (chave, u if a >= b - 0.5 else np.array([-u[1], u[0]]))
    return melhor[1]


def _dobrada(parte, faces, n) -> ChapaExata | None:
    """A chapa dobrada: a seção é a das pontas, e o desenvolvimento, a área dela pela espessura."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    t, pontos = parte.espessura, np.concatenate(faces)
    if not t or float(np.ptp(pontos @ n)) < 1.5 * t:
        return None
    e = eixo_do_perfil(faces)
    x = np.cross(e, n)
    x /= np.linalg.norm(x)
    y = np.cross(e, x)
    fim = float((pontos @ e).max())
    pontas = [Polygon(np.column_stack([f @ x, f @ y])) for f in faces if float((f @ e).min()) > fim - 0.5 and len(f) > 2]
    secao = unary_union([p.buffer(0.05) for p in pontas]).buffer(-0.05)
    if secao.is_empty or secao.geom_type != "Polygon":
        return None
    comprimento, desenvolvido = float(np.ptp(pontos @ e)), sum(p.area for p in pontas) / t
    q = np.array(secao.simplify(0.1).exterior.coords)[:-1]
    q -= q.min(0)
    a, b = (round(v, 1) for v in sorted((comprimento, desenvolvido), reverse=True))
    return ChapaExata(parte.marca, a, b, t, parte.aco, ((0.0, 0.0), (a, 0.0), (a, b), (0.0, b)),
                      dobra=tuple((round(float(p), 1), round(float(r), 1)) for p, r in q))


@dataclass(frozen=True)
class PerfilExato:
    nome: str
    marca: str
    aco: str
    comprimento: float
    massa: float                 # kg/m
    perimetro: float             # m

    @property
    def peso(self) -> float:
        return self.massa * self.comprimento / 1000.0


def perfil(parte: pd.ParteDetalhada) -> PerfilExato:
    faces = [np.asarray(f, float) for f in parte.faces]
    e = eixo_do_perfil(faces)
    comprimento = float(np.ptp(np.concatenate(faces) @ e))
    if parte.nome in pf.catalogo():
        from estructo.aco.fabricacao import perimetro
        return PerfilExato(parte.nome, parte.marca, parte.aco, comprimento, pf.perfil(parte.nome).massa, perimetro(parte.nome))
    # fora do catálogo: a seção é a da ponta, levada ao plano perpendicular ao eixo
    vetores = [_normal(f) for f in faces]
    k = max(range(len(faces)), key=lambda i: abs(float(vetores[i] @ e)))
    area = abs(float(vetores[k] @ e))
    q = faces[k] - np.outer(faces[k] @ e, e)
    return PerfilExato(parte.nome, parte.marca, parte.aco, comprimento, area * DENSIDADE * 1000.0,
                       float(np.linalg.norm(np.roll(q, -1, 0) - q, axis=1).sum()) / 1000.0)


@dataclass
class Geometria:
    """O que é igual em todas as peças da mesma marca."""
    peca: pd.PecaDetalhada
    chapas: list = field(default_factory=list)            # [(ParteDetalhada, ChapaExata)]
    perfis: list = field(default_factory=list)            # [(ParteDetalhada, PerfilExato)]
    medir: InitVar[bool] = True                           # falso: quem monta já tem as chapas e os perfis (MET.25)

    def __post_init__(self, medir: bool) -> None:
        if not medir:
            return
        self.chapas = [(p, chapa(p)) for p in self.peca.partes if p.tipo == pd.CHAPA and p.faces]
        self.perfis = [(p, perfil(p)) for p in self.peca.partes if p.tipo == pd.PERFIL and p.faces]

    @cached_property
    def acabado(self) -> tuple[float, float]:
        s = np.concatenate([np.asarray(f, float)[:, 0] for p in self.peca.partes for f in p.faces])
        return float(s.min()), float(s.max())

    @cached_property
    def do_perfil(self) -> tuple[float, float]:
        s = np.concatenate([np.asarray(f, float)[:, 0] for f in self.peca.partes[0].faces])
        return float(s.min()), float(s.max())

    @cached_property
    def peso(self) -> float:
        return sum(x.peso for _p, x in (*self.chapas, *self.perfis))


@dataclass(frozen=True)
class Exata:
    """Uma das peças, no lugar dela."""
    geometria: Geometria
    lugar: pd.LugarDaPeca
    nome: str
    elemento: str
    funcao: str = ""
    eixo_a_eixo: bool = False
    soldas: tuple = ()                               # MET.25: [conjuntos_soldados.SoldaNoDetalhe] do conjunto soldado no modelo

    @property
    def elemento_id(self) -> str:
        return self.lugar.elemento_id

    @property
    def origem(self) -> tuple:
        """Ponto (mm) e direções de s, u e v no edifício, como no `fabricacao.Conjunto`."""
        return self.lugar.origem, self.lugar.es, self.lugar.eu, self.lugar.ev

    def ponto(self, s: float, u: float, v: float) -> tuple[float, float, float]:
        o, es, eu, ev = self.origem
        return tuple(o[k] + s * es[k] + u * eu[k] + v * ev[k] for k in range(3))

    @property
    def s0(self) -> float:
        return self.geometria.do_perfil[0]

    @property
    def s1(self) -> float:
        return self.geometria.do_perfil[1]

    @property
    def perfil(self) -> str:
        return self.geometria.perfis[0][1].nome if self.geometria.perfis else f"Ch {self.geometria.peca.partes[0].nome}"

    @property
    def aco(self) -> str:
        return self.geometria.perfis[0][1].aco if self.geometria.perfis else self.geometria.peca.partes[0].aco

    @property
    def acabado(self) -> tuple[float, float]:
        return self.geometria.acabado

    @property
    def comprimento(self) -> float:
        return self.geometria.perfis[0][1].comprimento if self.geometria.perfis else self.s1 - self.s0

    @property
    def peso(self) -> float:
        return self.geometria.peso


def _a_mesma(a: Geometria, b: Geometria) -> bool:
    """Os mesmos perfis, com menos de 1 mm de diferença no comprimento, e as mesmas chapas."""
    return (len(a.perfis) == len(b.perfis)
            and all(x.nome == y.nome and x.aco == y.aco and abs(x.comprimento - y.comprimento) < 1.0 for (_a, x), (_b, y) in zip(a.perfis, b.perfis))
            and Counter(id(c) for _x, c in a.chapas) == Counter(id(c) for _x, c in b.chapas))


def exatas(edificio):
    """(ids dos elementos já detalhados, [(marca, elemento, geometria, [peças])], chapas avulsas {ChapaExata: n}, parafusos)."""
    nomes = {x.id: x.nome for x in (*edificio.pilares, *(v for p in edificio.pavimentos for v in p.vigas))}
    cobertos: set[str] = set()
    grupos, avulsas, parafusos = [], Counter(), Counter()
    vistas: dict[str, list] = {}

    def unica(x: ChapaExata) -> ChapaExata:
        """A mesma marca com décimos de diferença entre os modelos das peças é uma chapa só."""
        for y in vistas.setdefault(x.marca, []):
            if max(abs(x.largura - y.largura), abs(x.altura - y.altura), abs(x.t - y.t)) < 1.0 and len(x.furos) == len(y.furos) and x.aco == y.aco:
                return y
        vistas[x.marca].append(x)
        return x
    for d in edificio.detalhamentos_metalicos:
        fora = pd.vencidos(edificio, d)
        for p in d.pecas:
            lugares = [x for x in p.lugares if x.elemento_id not in fora]
            if not lugares or not p.partes:
                continue
            if p.partes[0].tipo != pd.PERFIL:
                for x in p.partes:
                    if x.tipo == pd.CHAPA and x.faces:
                        avulsas[unica(chapa(x))] += len(lugares)
                    elif x.tipo == pd.CHUMBADOR and x.eixo:
                        eixo = np.asarray(x.eixo, float)
                        comprimento = float(np.linalg.norm(np.diff(eixo, axis=0), axis=1).sum())
                        nome = x.nome.removeprefix("BARRA ROSCADA ")
                        parafusos[(nome, f"{comprimento:.0f} mm", x.aco or "ASTM A36")] += len(lugares)
                continue
            cobertos |= {x.elemento_id for x in lugares if x.elemento_id}
            g = Geometria(p)
            g.chapas = [(x, unica(c)) for x, c in g.chapas]
            igual = next((y for y in grupos if y[0] == p.marca and _a_mesma(y[2], g)), None)
            if igual is not None:                            # a mesma marca com décimos de diferença: uma peça só
                igual[3].extend(Exata(igual[2], x, nomes.get(x.elemento_id, p.marca), p.elemento, p.elemento) for x in lugares)
                continue
            grupos.append((p.marca, p.elemento, g, [Exata(g, x, nomes.get(x.elemento_id, p.marca), p.elemento, p.elemento) for x in lugares]))
        for b in d.parafusos:
            parafusos[(b.diametro, b.comprimento, b.classe)] += len(b.lugares)
    return cobertos, grupos, avulsas, parafusos
