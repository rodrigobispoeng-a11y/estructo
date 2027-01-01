"""As peças já detalhadas do edifício (`modelo.pecas_detalhadas`) como a fábrica as recebe: comprimento, peso, chapas uma a uma (MET.22d).

Têm a mesma cara das que `aco.fabricacao` monta pelos critérios, para as listas e as pranchas não distinguirem a origem. Tudo em mm e kg.
O peso é o do material: massa do catálogo vezes o comprimento no perfil, área com os furos descontados na chapa. Sem Qt.
"""
from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import InitVar, dataclass, field, fields, replace
from fractions import Fraction
from functools import cached_property
from itertools import pairwise

import numpy as np

from estructo.geometria import vista_de_solidos as vs
from estructo.modelo import cabos
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo import perfis_metalicos as pf

DENSIDADE = 7850e-9              # kg/mm³
IGUAIS = 1.0                     # mm: a mesma peça ou chapa em dois modelos do arquivo
NOS_FUROS = 1.5                  # mm: o mesmo furo em dois modelos (a face de dentro da mesa vem até 1,2 mm fora do eixo)
OUTRO_FURO = 2.5                 # mm: menos que isso no ø é o mesmo furo (os comerciais vão de 3 em 3; o arquivo soma cortes quase iguais)
NA_BASE = 60.0                   # mm: em volta da placa do pilar, o que é da base dele
NA_CABECA = 5.0                  # mm: folga entre a face de apoio da cabeça e o furo
DE_FRENTE = 0.995                # cosseno: o furo é perpendicular à chapa


def _normal(p: np.ndarray) -> np.ndarray:
    """O vetor área do contorno plano."""
    q = p - p[0]
    return vs.cruz(q, np.concatenate([q[1:], q[:1]])).sum(0) / 2


def eixo_do_perfil(faces) -> np.ndarray:
    """Unitário: a direção em que as arestas somam mais comprimento."""
    d = np.vstack([np.roll(f, -1, 0) - f for f in faces]) if len(faces) else np.zeros((0, 3))
    n = np.linalg.norm(d, axis=1)
    d, n = d[n >= 1.0], n[n >= 1.0]
    if not len(d):
        return np.array([1.0, 0.0, 0.0])
    d = d / n[:, None]
    somas = []
    while len(d):                                    # cada grupo é o da primeira aresta que sobrou
        junto = np.abs(d @ d[0]) > 0.9998
        junto[0] = True
        somas.append((float(n[junto].sum()), d[0]))
        d, n = d[~junto], n[~junto]
    return max(somas, key=lambda g: g[0])[1]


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
    vazios: tuple = ()                       # os contornos dos vazios que não são furos redondos
    # os campos com `repr=False` são de depois das primeiras obras numeradas: ficam fora do texto que entra na chave dos conjuntos, e só entram nela quando dizem algo (`a_mais`)
    grade: str = field(default="", repr=False)                          # AS.5: a grade de piso e o comprimento das barras portantes dela
    cheio: float = field(default=1.0, repr=False)                       # quanto da caixa é aço
    xadrez: bool = field(default=False, repr=False)                     # AS.6: piso com relevo
    calandrada: float = field(default=0.0, repr=False)                  # AS.6e: mm, o raio de fora da tira curvada em arco, cuja seção está em `dobra`
    barra: str = field(default="", repr=False)                          # AS.10: a barra chata, no lugar da chapa cortada
    esticador: str = field(default="", repr=False)                      # MET.39b: o diâmetro do esticador, que se compra pronto
    # as linhas de dobra na chapa aberta: (x1, y1, x2, y2, ângulo em graus, raio interno); ângulo positivo dobra para quem olha a face
    linhas_de_dobra: tuple = field(default=(), compare=False)
    # MET.25m: os lados em bisel, (x1, y1, x2, y2, graus); positivo: é a face de quem olha que vai até a borda.
    biseis: tuple = field(default=(), repr=False)
    # AS.7, da chapa do modelo: as mesmas linhas, os chanfros de solda e os furos oblongos (os contornos deles estão em `vazios`)
    dobras: tuple = field(default=(), repr=False)
    bordas: tuple = field(default=(), repr=False)                       # ((lado do contorno, ângulo °, nariz mm, face), ...)
    oblongos: tuple = field(default=(), repr=False)                     # ((x, y, largura, comprimento, ângulo °), ...)
    escareados: tuple = field(default=(), repr=False)                   # AS.7b: ((x, y, ø da boca, ângulo do cone °, face), ...); o furo está em `furos`
    aberturas: tuple = field(default=(), repr=False)                    # MET.42b: os contornos das aberturas, também em `vazios`
    # com dobras em mais de uma direção, no lugar de `dobra`: ((x1, y1, x2, y2) do corte na chapa aberta, seção), ...
    secoes: tuple = field(default=(), compare=False, repr=False)

    @property
    def a_mais(self) -> str:
        """Os campos novos que não estão no valor de sempre; vazio na chapa simples."""
        ditos = [(f.name, v) for f in fields(self) if not f.repr and (v := getattr(self, f.name)) != f.default]
        return repr(ditos) if ditos else ""

    @property
    def rotulo(self) -> str:
        """Antes das medidas nas listas; vazio na chapa."""
        if self.madeira:
            return "Prancha "
        return "Xadrez " if self.xadrez else "Calandrada " if self.calandrada else f"Grade {self.grade.partition(',')[0]}, " if self.grade else ""

    @property
    def comprada(self) -> bool:
        """Não sai do corte de chapa."""
        return bool(self.grade or self.barra or self.madeira or self.esticador)

    @property
    def madeira(self) -> str:
        """AS.11c: a classe da prancha de madeira; vazio no aço."""
        from estructo.modelo.pecas_soldadas import classe_da_madeira
        return classe_da_madeira(self.aco)

    def texto(self, da_chapa: str = "") -> str:
        """O que a peça é, nas listas; `da_chapa` vai antes das medidas da chapa comum."""
        from estructo.modelo.pecas_soldadas import texto_da_barra_chata
        from estructo.unidades import formatar_numero as fn
        if self.esticador:
            from estructo.modelo import esticadores
            return esticadores.texto(self.esticador)
        if self.barra:
            return texto_da_barra_chata(self.barra, self.area, self.t)
        return (self.rotulo or da_chapa) + " × ".join([*(fn(x, 1 if abs(x - round(x)) > 0.05 else 0) for x in (self.largura, self.altura)), self.espessura_escrita])

    @property
    def espessura_escrita(self) -> str:
        """Em mm; na dobrada, sem arredondar (AS.9u4)."""
        from estructo.unidades import formatar_numero as fn
        return fn(self.t, 0 if abs(self.t - round(self.t)) <= 0.05 else 2 if self.dobras else 1)

    @property
    def area(self) -> float:
        fora, *dentro = (abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(c, (*c[1:], c[0])))) / 2 for c in (self.contorno, *self.vazios))
        return fora - sum(dentro) - sum(math.pi * d * d / 4 for _x, _y, d in self.furos)

    @property
    def peso(self) -> float:
        tirado = sum(math.dist(b[:2], b[2:4]) * self.t * math.tan(math.radians(abs(b[4]))) / 2 for b in self.biseis)       # mm², na média da espessura
        return ((self.area - tirado) * self.t - self._das_bocas) * self.cheio * DENSIDADE

    @property
    def _das_bocas(self) -> float:
        """mm³ que os cones tiram além dos furos."""
        total = 0.0
        for x, y, boca, angulo, _face in self.escareados:
            d = next((d for a, b, d in self.furos if (a, b) == (x, y)), boca)
            k = math.tan(math.radians(angulo / 2.0))
            fundo = min((boca - d) / 2.0 / k, self.t)
            a, b = boca / 2.0, boca / 2.0 - fundo * k
            total += math.pi * fundo * ((a * a + a * b + b * b) / 3.0 - d * d / 4.0)
        return total

    @property
    def pintura(self) -> float:
        return 0.0 if self.madeira or self.esticador.startswith(cabos.PREFIXOS) else 2 * self.area * 1e-6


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
                      tuple((round(float(a), 1), round(float(b), 1)) for a, b in q), tuple(sorted(furos)),
                      vazios=tuple(sorted(tuple((round(float(a), 1), round(float(b), 1)) for a, b in np.asarray(v, float) @ np.column_stack([x, y]) @ R.T - canto)
                                          for i, v in parte.vazios if i == k)))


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


EM_ESQUADRO = 0.9                          # seno do ângulo do canto
FACETA = math.radians(50.0)                # o arco de uma dobra desenhado em lados gira menos que isto em cada um

VIVAS_JUNTAS = 3.0                         # espessuras: entre uma dobra viva e a vizinha


def _ponta_da_tira(q: np.ndarray, t: float) -> tuple[np.ndarray, float]:
    """O meio e a largura de uma das pontas da seção da chapa dobrada: a aresta com a espessura entre dois cantos salientes em esquadro. As facetas do
    arco da dobra giram pouco e ficam de fora."""
    antes, depois = q - np.roll(q, 1, 0), np.roll(q, -1, 0) - q
    giro = (antes[:, 0] * depois[:, 1] - antes[:, 1] * depois[:, 0]) / (np.linalg.norm(antes, axis=1) * np.linalg.norm(depois, axis=1))
    sinal = np.sign((q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]).sum())
    saliente = giro * sinal > EM_ESQUADRO
    fora = np.abs(np.linalg.norm(depois, axis=1) - t) + 1e6 * ~(saliente & np.roll(saliente, -1))
    k = int(np.argmin(fora))
    return q[k] + depois[k] / 2, float(np.linalg.norm(depois[k]))


def _no_desenvolvimento(secao, ponta, t: float, p: np.ndarray, v: np.ndarray) -> float | None:
    """A distância do furo (ponto e direção na seção) à ponta, com a chapa aberta: a área da seção até o corte pelo eixo dele, pela espessura."""
    from shapely.geometry import LineString, Point
    v = v / np.linalg.norm(v)
    corte = LineString([p - 1.4 * t * v, p + 1.4 * t * v]).buffer(0.005, cap_style="flat")
    lados = getattr(secao.difference(corte), "geoms", ())
    return float(min(lados, key=lambda g: g.distance(Point(ponta))).area) / t if len(lados) == 2 else None


def _lados_da_tira(q: np.ndarray, ponta: np.ndarray, t: float) -> tuple[np.ndarray, np.ndarray] | None:
    """Os dois lados compridos da seção da chapa dobrada, de `ponta` à outra ponta: o da esquerda de quem anda e o da direita."""
    p = q if (q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]).sum() > 0 else q[::-1]
    antes, depois = p - np.roll(p, 1, 0), np.roll(p, -1, 0) - p
    comp = np.linalg.norm(depois, axis=1)
    giro = (antes[:, 0] * depois[:, 1] - antes[:, 1] * depois[:, 0]) / (np.linalg.norm(antes, axis=1) * comp)
    canto = (giro > EM_ESQUADRO) & (np.roll(giro, -1) > EM_ESQUADRO) & (np.abs(comp - t) < 0.05 * t + 0.1)
    pontas = np.nonzero(canto)[0]
    if len(pontas) != 2:
        return None
    i, j = sorted(pontas, key=lambda k: float(np.linalg.norm(p[k] + depois[k] / 2 - ponta)))
    n = len(p)
    direita = p[[(i + 1 + k) % n for k in range((j - i - 1) % n + 1)]]
    esquerda = p[[(j + 1 + k) % n for k in range((i - j - 1) % n + 1)]][::-1]
    return esquerda, direita


def _giros_do_lado(p: np.ndarray) -> list[tuple[float, float, np.ndarray, int]]:
    """[(ângulo, raio, meio do arco, facetas)] das dobras de um lado da seção: os vértices ligados por facetas do mesmo arco são uma dobra só."""
    d = np.diff(p, axis=0)
    comp, ang = np.linalg.norm(d, axis=1), np.arctan2(d[:, 1], d[:, 0])
    giro = (np.diff(ang) + math.pi) % (2 * math.pi) - math.pi                    # no vértice k + 1

    def facetas(k: int) -> int:
        """Quantas facetas tem o arco que começa no vértice k + 1: em cada uma se gira o mesmo, e metade ao entrar nele e ao sair."""
        passo = giro[k + 1] if k + 1 < len(giro) else 0.0
        if not 0.001 < abs(passo) < FACETA:
            return 0

        def igual(x: float, y: float) -> bool:
            return abs(x - y) < 0.1 * abs(y) + 0.002
        m = k + 1
        while m < len(giro) and abs(comp[m] - comp[k + 1]) < 0.1 * comp[k + 1] + 0.05 and igual(giro[m], passo):
            m += 1
        inteiro = m < len(giro) and abs(comp[m] - comp[k + 1]) < 0.1 * comp[k + 1] + 0.05 and igual(giro[m], passo / 2)
        return m - k if inteiro and igual(giro[k], passo / 2) else 0

    grupos, k = [], 0
    while k < len(giro):
        n = facetas(k)
        if abs(giro[k]) > 0.002:
            grupos.append(range(k, k + n + 1))
        k += n + 1
    saida = []
    for g in grupos:
        total, cordas = float(giro[g[0]:g[-1] + 1].sum()), comp[g[0] + 1:g[-1] + 1]
        a, b = p[g[0] + 1], p[g[-1] + 1]
        raio = float(cordas.mean()) / 2 / math.sin(abs(total) / len(cordas) / 2) if len(cordas) else 0.0
        meio = (a + b) / 2
        if raio:                                                                  # do meio da corda ao arco, para fora da curva
            u = (b - a) / np.linalg.norm(b - a)
            meio = meio + np.array([u[1], -u[0]]) * math.copysign(raio * (1 - math.cos(total / 2)), total)
        saida.append((total, raio, meio, len(cordas)))
    return saida


def _dobras_da_tira(secao, q: np.ndarray, ponta: np.ndarray, t: float) -> list[tuple[float, float, float, float]] | None:
    """[(distância do meio da dobra à ponta na chapa aberta, ângulo em graus, raio interno, o que falta ao arco em facetas para o redondo, na linha
    média)]; positivo vira à esquerda de quem anda da ponta."""
    lados = _lados_da_tira(q, ponta, t)
    if lados is None:
        return None
    esquerda, direita = map(_giros_do_lado, lados)
    if len(esquerda) != len(direita) or any(abs(a[0] - b[0]) > 0.02 for a, b in zip(esquerda, direita)):
        return None
    saida = []
    for (giro, re, me, n), (_g, rd, md, _n) in zip(esquerda, direita):
        s = _no_desenvolvimento(secao, ponta, t, (me + md) / 2, me - md)
        if s is None:
            return None
        raio, angulo = re if giro > 0 else rd, abs(giro)
        saida.append((s, math.degrees(giro), raio, (raio + t / 2) * (angulo - n * math.sin(angulo / n)) if raio else 0.0))
    # duas dobras vivas quase juntas não se fazem na dobradeira: são os lados de um arco que não se reconheceu
    if any((not a[2] or not b[2]) and abs(b[0] - a[0]) < VIVAS_JUNTAS * t for a, b in pairwise(saida)):
        return None
    return saida


def _dobrada(parte, faces, n) -> ChapaExata | None:
    """A chapa dobrada: a seção é a das pontas, e o desenvolvimento, a área dela pela espessura desenhada: a chapa de 5 pode estar no arquivo
    com 4,75, e as faces da ponta podem se sobrepor nos arcos."""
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
    q = np.array(secao.simplify(0.1).exterior.coords)[:-1]
    ponta, desenhada = _ponta_da_tira(q, t)
    if abs(desenhada - t) > 0.1 * t:                                              # a ponta não está em esquadro
        desenhada = t
    comprimento, desenvolvido = float(np.ptp(pontos @ e)), unary_union(pontas).area / desenhada
    inicio, furos = float((pontos @ e).min()), []
    for f in parte.furos:
        if abs(float(np.dot(f[3:6], e))) > 0.1:
            continue
        s = _no_desenvolvimento(secao, ponta, desenhada, np.array([np.dot(f[:3], x), np.dot(f[:3], y)]), np.array([np.dot(f[3:6], x), np.dot(f[3:6], y)]))
        if s is None:
            return None
        furos.append((round(float(np.dot(f[:3], e)) - inicio, 1), s, f[6]))
    # a mesma seção com os cantos vivos e as facetas dos arcos
    viva = unary_union([p.buffer(0.05, join_style="mitre") for p in pontas]).buffer(-0.05, join_style="mitre").simplify(0.002)
    dobras = _dobras_da_tira(secao, np.array(viva.exterior.coords)[:-1], ponta, desenhada) or () if viva.geom_type == "Polygon" else ()
    dobras = sorted(dobras)

    def no_redondo(s: float) -> float:
        """A mesma distância à ponta com os arcos redondos, e não em facetas."""
        return s + sum(falta * (0.5 if abs(d - s) < 0.01 else d < s) for d, _g, _r, falta in dobras)
    furos, desenvolvido = [(c, round(no_redondo(s), 1), d) for c, s, d in furos], no_redondo(desenvolvido)
    dobras = [(no_redondo(s), g, r) for s, g, r, _f in dobras]
    q -= q.min(0)
    a, b = (round(v, 1) for v in sorted((comprimento, desenvolvido), reverse=True))
    # (e, tira, à esquerda) é um sistema direto: com a tira no x e o eixo da dobra no y, a face que se olha é a outra
    linhas = tuple((0.0, s, a, s, g, r) for s, g, r in dobras)
    if comprimento < desenvolvido:
        furos = [(s, c, d) for c, s, d in furos]
        linhas = tuple((s, 0.0, s, b, -g, r) for s, g, r in dobras)
    return ChapaExata(parte.marca, a, b, t, parte.aco, ((0.0, 0.0), (a, 0.0), (a, b), (0.0, b)), tuple(sorted(furos)),
                      dobra=tuple((round(float(p), 1), round(float(r), 1)) for p, r in q),
                      linhas_de_dobra=tuple(tuple(round(float(v), 2) + 0.0 for v in x) for x in linhas))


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


def linha_do_eixo(faces) -> np.ndarray | None:
    """Os vértices da linha do eixo, de uma ponta à outra; None se o sólido não é uma barra de seção constante."""
    q = np.vstack(faces)
    unicos, qual = np.unique(np.round(q, 2), axis=0, return_inverse=True)
    qual = qual.ravel()
    # os anéis: na tampa, os vértices da ponta; cada face do lado liga o vértice de um anel ao do seguinte
    tampas, lados, k = [], defaultdict(list), 0
    for f in faces:
        v = qual[k:k + len(f)]
        k += len(f)
        if len(f) > 4:
            tampas.append(set(v.tolist()))
        for a, b in zip(v, np.roll(v, -1)):
            lados[int(a)].append(int(b))
            lados[int(b)].append(int(a))
    if len(tampas) != 2:
        return None
    vistos, anel, meios = set(tampas[0]), set(tampas[0]), []
    while anel:
        meios.append(unicos[list(anel)].mean(0))
        anel = {b for a in anel for b in lados[a]} - vistos
        vistos |= anel
    meios = np.array(meios)
    if len(vistos) != len(unicos) or len(meios) < 2:
        return None
    passo = np.diff(meios, axis=0)
    d = passo / np.linalg.norm(passo, axis=1)[:, None]
    fica = [0, *(i for i in range(1, len(meios) - 1) if float(d[i - 1] @ d[i]) < math.cos(math.radians(1.0))), len(meios) - 1]
    return meios[fica]


def dobras_da_barra(parte: pd.ParteDetalhada) -> np.ndarray | None:
    """AS.2w: a linha do eixo da barra redonda com dobra; None nas outras peças."""
    linha = linha_do_eixo([np.asarray(q, float) for q in parte.faces]) if parte.nome.startswith("Ø") else None
    return linha if linha is not None and len(linha) > 2 else None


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
    area -= sum(abs(float(_normal(np.asarray(a, float)) @ e)) for i, a in parte.vazios if i == k)
    if (dobras := dobras_da_barra(parte)) is not None:       # AS.2w: o comprimento de corte, e não o de ponta a ponta
        passos = np.diff(dobras, axis=0)
        comprimento = float(np.linalg.norm(passos, axis=1).sum())
        area = max(float(np.linalg.norm(_normal(f))) for f in faces if len(f) > 4)
    q = faces[k] - np.outer(faces[k] @ e, e)
    return PerfilExato(parte.nome, parte.marca, parte.aco, comprimento, area * DENSIDADE * 1000.0,
                       float(np.linalg.norm(np.roll(q, -1, 0) - q, axis=1).sum()) / 1000.0)


@dataclass
class Geometria:
    """O que é igual em todas as peças da mesma marca."""
    peca: pd.PecaDetalhada
    chapas: list = field(default_factory=list)            # [(ParteDetalhada, ChapaExata)]
    perfis: list = field(default_factory=list)            # [(ParteDetalhada, PerfilExato)]
    curva: object = None                                  # AS.4c: `peca_curva.CurvaDaPeca` do perfil principal
    curvas: dict = field(default_factory=dict)            # AS.4f: id() da parte → (a curva, M, t) de cada perfil calandrado: M · p + t passa da peça aos eixos dela
    gabaritos: dict = field(default_factory=dict)         # MET.34d: id() da parte → os `gabarito_tubo.Gabarito` das pontas do tubo
    na_curva: list = field(default_factory=list)          # MET.25s: `fabricacao.Conjunto.recortes_na_curva` das peças, nos eixos desta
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
    def nome(self) -> str:
        """O que a peça é nas listas (AS.2o)."""
        from estructo.aco.tipo_da_peca import nome
        return nome(self.peca)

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
    onde: str = ""                                   # AS.8: o elemento e o trecho da peça principal, como no `fabricacao.Conjunto`

    @property
    def elemento_id(self) -> str:
        return self.lugar.elemento_id

    @property
    def elementos(self) -> tuple[str, ...]:
        """Os de todas as barras da peça: a curva tem uma por trecho e a de vários perfis soldados, uma por perfil."""
        return self.lugar.elementos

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
    def _da_chapa(self) -> bool:
        """A principal é uma chapa: os perfis soldados nela (a cantoneira do piso, AS.6b) não dão nome à peça."""
        return not self.geometria.perfis or self.geometria.peca.partes[0].tipo == pd.CHAPA

    @property
    def perfil(self) -> str:
        return f"Ch {self.geometria.peca.partes[0].nome.removeprefix('Ch ')}" if self._da_chapa else self.geometria.perfis[0][1].nome

    @property
    def aco(self) -> str:
        return self.geometria.peca.partes[0].aco if self._da_chapa else self.geometria.perfis[0][1].aco

    @property
    def acabado(self) -> tuple[float, float]:
        return self.geometria.acabado

    @property
    def comprimento(self) -> float:
        return self.s1 - self.s0 if self._da_chapa else self.geometria.perfis[0][1].comprimento

    @property
    def curva(self):
        return self.geometria.curva

    @property
    def peso(self) -> float:
        return self.geometria.peso


def _perto(a, b) -> bool:
    """Cada ponto de um tem um do outro a menos de IGUAIS."""
    if not len(a) or not len(b):
        return len(a) == len(b)
    from scipy.spatial import cKDTree
    a, b = np.asarray(a, float), np.asarray(b, float)
    return bool(cKDTree(a).query(b)[0].max() < IGUAIS and cKDTree(b).query(a)[0].max() < IGUAIS)


def _mesmas_faces(a: list, b: list) -> bool:
    """O contorno das faces de um passa a menos de IGUAIS do outro; o vértice a mais no meio de uma aresta não conta."""
    from scipy.spatial import cKDTree

    def cobre(a, b):
        pa, pb = np.concatenate(a), np.concatenate(b)
        soltos = pa[cKDTree(pb).query(pa)[0] >= IGUAIS]
        if not len(soltos):
            return True
        v = np.concatenate([np.roll(f, -1, axis=0) - f for f in b])
        t = np.clip(((soltos[:, None] - pb[None]) * v[None]).sum(2) / np.maximum((v * v).sum(1), 1e-9)[None], 0.0, 1.0)
        return bool((np.linalg.norm(soltos[:, None] - pb[None] - t[..., None] * v[None], axis=2).min(1) < IGUAIS).all())
    return cobre(a, b) and cobre(b, a)


def _mesmas_partes(a: list, b: list) -> bool:
    """Cada corpo de uma peça (as faces dele) tem o seu na outra, no mesmo lugar: a chapa que corre ao longo da mesa é outra peça."""
    livres = [(q, np.concatenate(q)) for q in b]
    if len(a) != len(b):
        return False
    for p in a:
        lo, hi = (f(np.concatenate(p), axis=0) for f in (np.min, np.max))
        k = next((k for k, (q, pts) in enumerate(livres) if max(np.abs(pts.min(0) - lo).max(), np.abs(pts.max(0) - hi).max()) < IGUAIS
                  and _mesmas_faces(p, q)), None)
        if k is None:
            return False
        livres.pop(k)
    return True


def nos_mesmos_eixos(a: np.ndarray, b: np.ndarray) -> bool:
    """Cada furo (ponto, direção, ø) de um está no eixo de um do outro; o mesmo furo pode vir uma vez por face."""
    if not len(a) or not len(b):
        return len(a) == len(b)

    def todos(a, b):
        w = a[:, None, :3] - b[None, :, :3]
        ao = (w * b[None, :, 3:6]).sum(2)
        fora = np.linalg.norm(w - ao[..., None] * b[None, :, 3:6], axis=2)
        return ((fora < NOS_FUROS) & (np.abs(ao) < 80.0) & (np.abs(a[:, 3:6] @ b[:, 3:6].T) > 0.99) & (np.abs(a[:, None, 6] - b[None, :, 6]) < OUTRO_FURO)).any(1).all()
    return bool(todos(a, b) and todos(b, a))


class _Unicas:
    """A chapa igual a outra já vista da mesma marca (décimos de diferença entre os modelos das peças) é a mesma."""

    def __init__(self) -> None:
        self.vistas: dict[str, list] = {}

    def __call__(self, x: ChapaExata) -> ChapaExata:
        for y in self.vistas.setdefault(x.marca, []):
            if _mesma_chapa(x, y):
                return y
        self.vistas[x.marca].append(x)
        return x

    def geometria(self, p: pd.PecaDetalhada) -> Geometria:
        g = Geometria(p)
        g.chapas = [(x, self(c)) for x, c in g.chapas]
        return g


def _letra(k: int) -> str:
    """1 = A, 26 = Z, 27 = AA."""
    return (_letra((k - 1) // 26) if k > 26 else "") + chr(65 + (k - 1) % 26)


MESMO_LUGAR = 100.0              # mm: a peça que mudou de uma revisão do arquivo para outra continua a esta distância


def _meios(p: pd.PecaDetalhada, partes) -> list[np.ndarray]:
    """O centro da caixa destas partes em cada lugar da peça."""
    pontos = np.array([q for x in partes for f in x.faces for q in f], float).reshape(-1, 3)
    if not len(pontos):
        return []
    c = (pontos.min(0) + pontos.max(0)) / 2
    return [np.column_stack([x.es, x.eu, x.ev]) @ c + np.array(x.origem, float) for x in p.lugares]


def _herdar(novas: list[tuple], velhas: list[tuple], iguais) -> dict[int, str]:
    """{posição em `novas`: a marca que ela já tinha}. Cada item é (forma, [centros], marca). Primeiro a de mesma forma no mesmo lugar, depois a de
    mesma forma em outro e, das marcas que sobram, a da peça que estava ali (D-3490: a peça revista fica com a marca)."""
    from scipy.spatial import cKDTree
    juntas = []                                          # [(−quantos lugares em comum, nova, velha)]
    com_lugar = [i for i, v in enumerate(velhas) if v[1]]
    if com_lugar:
        dono = [i for i in com_lugar for _ in velhas[i][1]]
        arvore = cKDTree(np.array([c for i in com_lugar for c in velhas[i][1]]))
        for k, (_forma, onde, _m) in enumerate(novas):
            perto = Counter(i for c in onde for i in {dono[q] for q in arvore.query_ball_point(c, MESMO_LUGAR)})
            juntas += [(-n, k, i) for i, n in perto.items()]
    juntas.sort()
    saida: dict[int, str] = {}
    dadas: set[str] = set()

    def dar(k: int, i: int, servem) -> None:
        if k not in saida and velhas[i][2] not in dadas and servem(velhas[i][0], novas[k][0]):
            saida[k] = velhas[i][2]
            dadas.add(velhas[i][2])
    for _n, k, i in juntas:
        dar(k, i, iguais)
    for k in range(len(novas)):
        for i in range(len(velhas)):
            dar(k, i, iguais)
    for _n, k, i in juntas:
        dar(k, i, lambda _a, _b: True)
    return saida


class _DeAntes:
    """As marcas da revisão anterior do arquivo, para a leitura nova (AS.2d, D-3970)."""

    def __init__(self, antes: pd.DetalhamentoMetalico | None, do_arquivo: set[str]) -> None:
        self.pecas = [p for p in antes.pecas if p.marca and p.partes] if antes is not None else []
        self.do_arquivo = do_arquivo                     # as que o arquivo novo traz escritas não se dão a peça sem marca
        self.usadas = {p.marca for p in self.pecas} | {x.marca for p in self.pecas for x in p.partes if x.marca} | set(antes.aposentadas if antes is not None else ())

    def _das_partes(self, tipo: str, forma, chave) -> list[tuple]:
        por: dict = {}
        for p in self.pecas:
            for x in p.partes:
                if x.tipo == tipo and x.faces and x.marca and x.marca not in self.do_arquivo:
                    f = forma(x)
                    por.setdefault((x.marca, chave(f)), (f, [], x.marca))[1].extend(_meios(p, [x]))
        return list(por.values())

    def partes(self, d: pd.DetalhamentoMetalico, unicas: _Unicas) -> tuple[dict, dict]:
        """({id da chapa única: marca}, {chave do perfil: marca}) das partes sem marca no arquivo novo."""
        if not self.pecas:
            return {}, {}
        chapas, perfis = {}, {}
        for p in d.pecas:
            for x in p.partes:
                if x.marca or not x.faces or x.tipo not in (pd.CHAPA, pd.PERFIL):
                    continue
                f = unicas(chapa(x)) if x.tipo == pd.CHAPA else perfil(x)
                (chapas if x.tipo == pd.CHAPA else perfis).setdefault(id(f) if x.tipo == pd.CHAPA else _do_perfil(f), (f, [], ""))[1].extend(_meios(p, [x]))
        saida = []
        for novas, tipo, forma, chave, iguais in ((chapas, pd.CHAPA, chapa, lambda c: (c.aco, round(c.largura), round(c.altura), c.t, len(c.furos)), _mesma_chapa),
                                                  (perfis, pd.PERFIL, perfil, _do_perfil, lambda a, b: _do_perfil(a) == _do_perfil(b))):
            achadas = _herdar(list(novas.values()), self._das_partes(tipo, forma, chave), iguais) if novas else {}
            saida.append({k: achadas[i] for i, k in enumerate(novas) if i in achadas})
        return saida[0], saida[1]

    def conjuntos(self, novos: list[tuple], quais) -> dict[int, str]:
        """{posição em `novos` (geometria, centros, ""): marca} contra as peças de perfil de antes com `quais(marca)`."""
        unicas = _Unicas()
        velhas = [(unicas.geometria(_sem_marcas(p)), _meios(p, p.partes), p.marca) for p in self.pecas if p.partes[0].tipo == pd.PERFIL and quais(p.marca)]
        return _herdar([(unicas.geometria(_sem_marcas(g.peca)), onde, m) for g, onde, m in novos], velhas, _a_mesma) if velhas else {}


def _do_perfil(q) -> tuple:
    return q.nome, q.aco, round(q.comprimento)


def _sem_marcas(p: pd.PecaDetalhada) -> pd.PecaDetalhada:
    """A peça sem as marcas das partes, que podem mudar de uma revisão para a outra sem ela mudar."""
    return replace(p, partes=[replace(x, marca="") for x in p.partes])


def separar_marcas(d: pd.DetalhamentoMetalico, antes: pd.DetalhamentoMetalico | None = None, reservadas=()) -> tuple[int, list[str]]:
    """Dá marca ao que o arquivo trouxe sem ela e distingue as peças diferentes de mesma marca («VG1», «VG1-A»). Devolve (quantas peças
    ganharam marca, marcas repetidas). Com `antes`, a peça que já tinha marca do programa fica com ela. `reservadas`: as de «Numerar peças», que são de
    outras peças do edifício."""
    from estructo.aco.tipo_da_peca import nome
    do_arquivo = {p.marca for p in d.pecas} | {x.marca for p in d.pecas for x in p.partes}
    velhas = _DeAntes(antes, do_arquivo)
    usadas = do_arquivo | velhas.usadas | set(reservadas)
    sem = 0

    def nova(prefixo: str) -> str:
        n = 1
        while f"{prefixo}{n}" in usadas:
            n += 1
        usadas.add(f"{prefixo}{n}")
        return f"{prefixo}{n}"
    sem_marca, perfis = _Unicas(), {}
    dadas: dict[int, str] = {}
    das_chapas, dos_perfis = velhas.partes(d, sem_marca)
    orfas = [p for p in d.pecas if not p.marca and p.partes and p.partes[0].tipo == pd.PERFIL] if velhas.pecas else []
    unicas = _Unicas()
    das_pecas = {}
    # o pilar não herda a marca de uma viga; a avulsa que não tem a dela, sim: o I deitado já foi lido como viga (AS.2i)
    for elemento, era in [*((x, x) for x in dict.fromkeys(p.elemento for p in orfas)), (pd.AVULSA, pd.VIGA)]:
        destas = [p for p in orfas if p.elemento == elemento and id(p) not in das_pecas]
        delas = {p.marca for p in velhas.pecas if p.elemento == era} - do_arquivo - set(das_pecas.values())
        if not destas or not delas:
            continue
        das_pecas |= {id(destas[k]): m for k, m in velhas.conjuntos([(Geometria(p), _meios(p, p.partes), "") for p in destas], delas.__contains__).items()}
    for p in d.pecas:
        for x in p.partes:
            if x.marca or not x.faces or x.tipo not in (pd.CHAPA, pd.PERFIL):
                continue
            if x.tipo == pd.CHAPA:
                c = sem_marca(chapa(x))
                x.marca = dadas[id(c)] = dadas.get(id(c)) or das_chapas.get(id(c)) or nova("CH")
            else:
                chave = _do_perfil(perfil(x))
                x.marca = perfis[chave] = perfis.get(chave) or dos_perfis.get(chave) or nova("PF")
        if not p.marca and p.partes and p.partes[0].tipo in (pd.PERFIL, pd.CHAPA):
            p.marca = (das_pecas.get(id(p)) or nova({pd.PILAR: "PL", pd.VIGA: "VG", pd.ESCADA: "ES"}.get(nome(p), "PC"))) \
                if p.partes[0].tipo == pd.PERFIL else p.partes[0].marca
            sem += len(p.lugares)
    grupos: dict[str, list] = {}                                 # {marca do arquivo: [(geometria, [peças])]}
    for p in d.pecas:
        if not p.partes or p.partes[0].tipo != pd.PERFIL:
            continue
        g = unicas.geometria(p)
        igual = next((x for x in grupos.setdefault(p.marca, []) if _a_mesma(x[0], g)), None)
        if igual is not None:
            igual[1].append(p)
        else:
            grupos[p.marca].append((g, [p]))
    repetidas = []
    for original, formas in grupos.items():
        com_letra = re.compile(re.escape(original) + r"(-[A-Z]+)?").fullmatch
        minhas = {}
        if velhas.pecas and (len(formas) > 1 or any(com_letra(p.marca) and p.marca != original for p in velhas.pecas)):
            minhas = velhas.conjuntos([(g, [m for p in ps for m in _meios(p, p.partes)], "") for g, ps in formas],
                                      lambda m, com_letra=com_letra: bool(com_letra(m)) and (m == original or m not in do_arquivo))
        for k, (_g, ps) in enumerate(formas):
            marca = minhas.get(k)
            if marca is None and original not in minhas.values() and k == next(i for i in range(len(formas)) if i not in minhas):
                marca = original
            if marca is None:
                letra = max(k, 1)
                while f"{original}-{_letra(letra)}" in usadas:
                    letra += 1
                marca = f"{original}-{_letra(letra)}"
                repetidas.append(original)
            usadas.add(marca)
            for p in ps:
                p.marca = marca
    agora = {p.marca for p in d.pecas} | {x.marca for p in d.pecas for x in p.partes}
    d.aposentadas = sorted(velhas.usadas - agora)
    return sem, list(dict.fromkeys(repetidas))


def _mesma_dobra(a, b) -> bool:
    """A mesma seção da chapa dobrada, em qualquer posição do papel; as duas planas também são iguais."""
    if not len(a) or not len(b):
        return len(a) == len(b)
    a, b = (np.asarray(p, float) - (np.min(p, axis=0) + np.max(p, axis=0)) / 2 for p in (a, b))
    return any(_perto(a, (b[:, ::-1] if troca else b) * (sx, sy)) for troca in (False, True) for sx in (1, -1) for sy in (1, -1))


def _linhas_viradas(c: ChapaExata, k: int = 0) -> list[tuple]:
    """[(meio da linha, direção, ângulo, raio)] das dobras com a chapa na posição `k` de `_mesma_chapa`: vista do verso, a dobra muda de lado."""
    saida = []
    for x1, y1, x2, y2, angulo, raio in c.linhas_de_dobra:
        x, y, u, v = (x1 + x2) / 2, (y1 + y2) / 2, abs(x2 - x1), abs(y2 - y1)
        x, y = (c.largura - x if k & 1 else x), (c.altura - y if k & 2 else y)
        saida.append((*((y, x, v, u) if k & 4 else (x, y, u, v)), -angulo if k.bit_count() % 2 else angulo, raio))
    return saida


def _mesma_chapa(a: ChapaExata, b: ChapaExata) -> bool:
    """As mesmas medidas, contorno e furos, com a chapa virada para qualquer lado."""
    if a.aco != b.aco or a.xadrez != b.xadrez or len(a.furos) != len(b.furos) or len(a.vazios) != len(b.vazios) or max(abs(a.largura - b.largura), abs(a.altura - b.altura), abs(a.t - b.t)) >= IGUAIS:
        return False
    quadrada = abs(b.largura - b.altura) < IGUAIS

    def girada(c, k):
        x, y = np.array(c, float).reshape(-1, 2).T
        w, h = b.largura, b.altura
        x, y = (w - x if k & 1 else x), (h - y if k & 2 else y)
        return np.column_stack([y, x] if k & 4 else [x, y])
    for k in range(8 if quadrada else 4):
        furos = np.column_stack([girada([f[:2] for f in b.furos], k), [f[2] for f in b.furos]]) if b.furos else ()
        if _perto(a.contorno, girada(b.contorno, k)) and _perto(a.furos, furos) and \
                (not a.vazios or _perto([p for v in a.vazios for p in v], girada([p for v in b.vazios for p in v], k))) and \
                _perto(_linhas_viradas(a), _linhas_viradas(b, k)):
            return _mesma_dobra(a.dobra, b.dobra)
    return False


def _a_mesma(a: Geometria, b: Geometria) -> bool:
    """Os mesmos perfis, com menos de 1 mm de diferença no comprimento, e as mesmas chapas e furos nos mesmos lugares; a peça pode estar
    lida da outra ponta ou girada meia volta (a espelhada é outra peça). O comprimento de corte da barra dobrada soma os trechos: 2 mm (AS.2w)."""
    if len(a.perfis) != len(b.perfis) or len(a.chapas) != len(b.chapas) or \
            any(x.nome != y.nome or x.aco != y.aco or abs(x.comprimento - y.comprimento) >= IGUAIS * (2 if x.nome.startswith("Ø") and dobras_da_barra(p) is not None else 1) for (p, x), (_b, y) in zip(a.perfis, b.perfis)) or \
            Counter(id(c) for _x, c in a.chapas) != Counter(id(c) for _x, c in b.chapas):
        return False

    def nuvens(g):
        return [[np.asarray(f, float) for f in p.faces] for p in g.peca.partes if p.faces], np.array([f[:7] for p in g.peca.partes for f in p.furos], float).reshape(-1, 7)
    (fa, ha), (fb, hb) = nuvens(a), nuvens(b)
    todos_a, todos_b = (np.concatenate([f for p in partes for f in p]) for partes in (fa, fb))
    meio = (todos_a.min(0) + todos_a.max(0)) / 2
    for giro in ((1, 1, 1), (-1, -1, 1), (1, -1, -1), (-1, 1, -1)):
        q = todos_b * giro
        d = meio - (q.min(0) + q.max(0)) / 2
        if _mesmas_partes(fa, [[f * giro + d for f in p] for p in fb]) and nos_mesmos_eixos(ha, np.hstack([hb[:, :3] * giro + d, hb[:, 3:6] * giro, hb[:, 6:]])):
            return True
    return False


# --- o que o elemento vencido leva embora ------------------------------------------------------------------------------
def em_mm(comprimento: str) -> float:
    """O comprimento do parafuso («2 1/4"» ou «60 mm») em mm."""
    if comprimento.rstrip().endswith("mm"):
        return float(comprimento.replace("mm", "").replace(",", "."))
    return 25.4 * float(sum(Fraction(p) for p in comprimento.replace('"', "").split()))


def validas(edificio, d: pd.DetalhamentoMetalico) -> tuple[set[str], set[int], list]:
    """O que do detalhamento ainda vale: (ids dos elementos vencidos, id() dos lugares que saem com eles, [(parafuso, lugares que ficam)]).
    Com o elemento vencido saem os parafusos que passam nos furos dele e, no pilar, os chumbadores, as arruelas e o bloco que era só dele."""
    fora = pd.vencidos(edificio, d)
    sai: set[int] = set()
    if not fora:
        return fora, sai, [(b, b.lugares) for b in d.parafusos]
    furos, pes, firmes = [], [], []
    for p in d.pecas:
        for x in p.lugares:
            if not fora.isdisjoint(x.elementos):
                sai.add(id(x))
                R, T = np.column_stack([x.es, x.eu, x.ev]), np.array(x.origem, float)
                furos += [R @ np.array(f[:3], float) + T for q in p.partes for f in q.furos]
            if p.elemento == pd.PILAR:
                chapas = [np.vstack(q.faces) for q in p.partes if q.faces]
                R, T = np.column_stack([x.es, x.eu, x.ev]), np.array(x.origem, float)
                pts = np.vstack(chapas) @ R.T + T
                baixo = pts[pts[:, 2] < pts[:, 2].min() + 60.0]
                (pes if not fora.isdisjoint(x.elementos) else firmes).append((baixo.min(0), baixo.max(0)))
    for p in d.pecas:
        if p.elemento != pd.AVULSA or not p.partes or p.partes[0].tipo == pd.PERFIL:
            continue
        nuvem = np.array([q for x in p.partes for f in (*x.faces, x.eixo) for q in f], float).reshape(-1, 3)
        if not len(nuvem):
            continue
        for x in p.lugares:
            pts = nuvem @ np.column_stack([x.es, x.eu, x.ev]).T + np.array(x.origem, float)
            lo, hi = pts.min(0), pts.max(0)
            meio = (lo + hi) / 2

            def junto(pe, lo=lo, hi=hi, meio=meio):
                a, b = pe
                dentro = (meio[:2] > a[:2] - NA_BASE).all() and (meio[:2] < b[:2] + NA_BASE).all()
                return dentro and lo[2] - NA_BASE < b[2] and hi[2] + NA_BASE > a[2]
            if any(junto(q) for q in pes) and not any(junto(q) for q in firmes):
                sai.add(id(x))
    if furos:
        from scipy.spatial import cKDTree
        arvore = cKDTree(np.array(furos))

    def passa(x, comprimento: float) -> bool:
        """O parafuso, da cabeça à ponta, cruza um furo de peça vencida; o furo da viga do outro lado do pilar está na mesma reta, mas fora dele."""
        p, v = np.array(x[:3], float), np.array(x[3:6], float)
        for k in arvore.query_ball_point(p, comprimento + NA_CABECA + 5.0):
            w = furos[k] - p
            ao = float(w @ v)
            if -NA_CABECA < ao < comprimento + 1.0 and np.linalg.norm(w - ao * v) < 3.0:
                return True
        return False
    return fora, sai, [(b, [x for x in b.lugares if not (furos and passa(x, em_mm(b.comprimento)))]) for b in d.parafusos]


def _soldas_lidas(p: pd.PecaDetalhada, g: Geometria) -> tuple:
    """AS.2w: as soldas que o arquivo traz, uma por peça soldada e perna: três cordões ou mais são o contorno."""
    from estructo.aco.conjuntos_soldados import SoldaNoDetalhe
    from estructo.modelo import pecas_soldadas as ps
    formas = {id(x): f for x, f in g.chapas} | {id(x): f.nome for x, f in g.perfis}
    por: dict[tuple, list] = {}
    for i, _j, perna, lados, quantos, comprimento, filete in p.soldas:
        if (forma := formas.get(id(p.partes[i]))) is not None:
            por.setdefault((i, forma, perna, filete), []).append((lados, quantos, comprimento))
    saida = {}
    for (_i, forma, perna, filete), cordoes in por.items():
        n = sum(lados * quantos for lados, quantos, _c in cordoes)
        lados = ps.DOIS_LADOS if n == 2 or all(x[0] == 2 for x in cordoes) else ps.UM_LADO if n == 1 else ps.CONTORNO
        saida.setdefault((forma, perna, filete), SoldaNoDetalhe(forma, perna, ps.FILETE if filete else ps.TOTAL, lados))
    return tuple(sorted(saida.values(), key=lambda s: -s.perna))


def exatas(edificio):
    """(ids dos elementos já detalhados, [(marca, elemento, geometria, [peças])], chapas avulsas {ChapaExata: n}, parafusos)."""
    nomes = {x.id: x.nome for x in (*edificio.pilares, *(v for p in edificio.pavimentos for v in p.vigas))}
    cobertos: set[str] = set()
    grupos, avulsas, parafusos = [], Counter(), Counter()
    unica = _Unicas()
    for d in edificio.detalhamentos_metalicos:
        _fora, sai, dos_nos = validas(edificio, d)
        for p in d.pecas:
            lugares = [x for x in p.lugares if id(x) not in sai]
            if not lugares or not p.partes:
                continue
            if p.partes[0].tipo != pd.PERFIL and not (p.soldas and p.partes[0].tipo == pd.CHAPA):           # as chapas que o arquivo diz soldadas saem num conjunto
                for x in p.partes:
                    if x.tipo == pd.CHAPA and x.faces:
                        avulsas[unica(chapa(x))] += len(lugares)
                    elif x.tipo == pd.CHUMBADOR and x.eixo:
                        eixo = np.asarray(x.eixo, float)
                        comprimento = float(np.linalg.norm(np.diff(eixo, axis=0), axis=1).sum())
                        nome = x.nome.removeprefix("BARRA ROSCADA ")
                        parafusos[(nome, f"{comprimento:.0f} mm", x.aco or "ASTM A36")] += len(lugares)
                continue
            cobertos |= {i for x in lugares for i in x.elementos}
            g = unica.geometria(p)
            soldas = _soldas_lidas(p, g) if p.soldas else ()
            igual = next((y for y in grupos if y[0] == p.marca and _a_mesma(y[2], g)), None)
            if igual is not None:                            # a mesma marca com décimos de diferença: uma peça só
                igual[3].extend(Exata(igual[2], x, nomes.get(x.elemento_id, p.marca), p.elemento, p.elemento, soldas=igual[3][0].soldas) for x in lugares)
                continue
            grupos.append((p.marca, p.elemento, g, [Exata(g, x, nomes.get(x.elemento_id, p.marca), p.elemento, p.elemento, soldas=soldas) for x in lugares]))
        for b, lugares in dos_nos:
            if lugares:
                parafusos[(b.diametro, b.comprimento, b.classe)] += len(lugares)
    return cobertos, grupos, avulsas, parafusos
