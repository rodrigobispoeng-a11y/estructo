"""Sólidos do modelo físico por extrusão (I.1, ADR-0006). Sem Qt e sem kernel geométrico.

Cada elemento vira um ou mais prismas retos: um polígono em planta (com furos) extrudado entre duas cotas.
Geometria **simplificada** (ADR-0006): sem recorte nos encontros (viga e pilar, laje e viga se sobrepõem);
volumes e áreas daqui não são quantitativo oficial até o kernel do G03.

Regras de posição (as mesmas do modelo analítico aprovado, docs/analise/MODELO-ANALITICO.md, e de
`elementos.extensao_vertical`):
- Pilar: um prisma por lance e por ocorrência da planta, da cota da ocorrência até cota + altura. A base do
  primeiro lance desce `rebaixo_base` (ou `altura_fundacao`, quando preenchida); o topo do último sobe ou desce
  `desnivel_topo` (positivo para baixo). Seção retangular b × h (b no x local), girada de `angulo` em torno do
  ponto de inserção. Canto 1 a 4: hipótese DUVIDAS D-25 (anti-horário a partir do canto de x e y locais mínimos).
- Viga: um prisma por trecho da polilinha e por ocorrência; topo em cota − dfs, fundo em topo − h; largura b
  centrada no eixo ("Eixo") ou com a linha na face ("Face superior" = face à esquerda do sentido do eixo,
  "Face inferior" = à direita; hipótese D-25), mais `excentricidade` para a esquerda.
- Laje: contorno com os furos e as aberturas hospedadas; topo em cota − rebaixo, fundo em topo − espessura.

Fórmulas: área e centroide de polígono com furos pela soma algébrica das partes (teorema de Green, O'Rourke,
Computational Geometry in C, 2ª ed., seção 1.3); volume e centroide de prisma reto = área × altura e
(centroide da base, z médio).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence

from estructo.geometria import poligonos as pg

Ponto = tuple[float, float]

INSERCOES = ("Centro", "Canto 1", "Canto 2", "Canto 3", "Canto 4")
# Posição do ponto de inserção no retângulo, em frações de (b, h) a partir do centro (hipótese D-25)
_CANTOS = {"Centro": (0.0, 0.0), "Canto 1": (-0.5, -0.5), "Canto 2": (0.5, -0.5), "Canto 3": (0.5, 0.5),
           "Canto 4": (-0.5, 0.5)}


@dataclass(frozen=True)
class Prisma:
    """Prisma reto: base em planta (anti-horária), furos, cotas de fundo e topo (m)."""
    id: str                       # estável: <elemento>:<planta>:<ocorrência>[:<trecho>]
    elemento_id: str
    tipo: str                     # "Pilar", "Viga", "Laje"
    pavimento_id: str
    ocorrencia: int
    contorno: tuple[Ponto, ...]
    furos: tuple[tuple[Ponto, ...], ...] = ()
    z0: float = 0.0
    z1: float = 0.0
    simplificado: bool = True     # sem recorte nos encontros (ADR-0006)

    @property
    def altura(self) -> float:
        return self.z1 - self.z0

    @property
    def area_base(self) -> float:
        """Contorno menos os furos. Supõe furos dentro do contorno e sem sobreposição entre si, o que a
        validação da laje e das aberturas garante (elementos.validar_laje, H.1)."""
        return pg.area(self.contorno) - sum(pg.area(f) for f in self.furos)

    @property
    def volume(self) -> float:
        return self.area_base * self.altura

    @property
    def centroide(self) -> tuple[float, float, float]:
        partes = [(pg.area(self.contorno), pg.centroide(self.contorno))]
        partes += [(-pg.area(f), pg.centroide(f)) for f in self.furos if pg.area(f) > pg.TOL_AREA]
        a = sum(p[0] for p in partes)
        if a <= pg.TOL_AREA:
            raise ValueError(f"{self.id}: base sem área")
        cx = sum(p[0] * p[1][0] for p in partes) / a
        cy = sum(p[0] * p[1][1] for p in partes) / a
        return cx, cy, (self.z0 + self.z1) / 2

    @property
    def caixa(self) -> tuple[float, float, float, float, float, float]:
        xs = [p[0] for p in self.contorno]
        ys = [p[1] for p in self.contorno]
        return min(xs), min(ys), self.z0, max(xs), max(ys), self.z1


def _anti_horario(poligono: Sequence[Ponto]) -> tuple[Ponto, ...]:
    pts = tuple((float(x), float(y)) for x, y in poligono)
    return pts if pg.area_assinada(pts) >= 0 else pts[::-1]


def retangulo_pilar(x: float, y: float, b: float, h: float, angulo: float = 0.0,
                    insercao: str = "Centro") -> tuple[Ponto, ...]:
    """Cantos da seção do pilar em planta, anti-horários a partir do canto 1 (x e y locais mínimos)."""
    if insercao not in _CANTOS:
        raise ValueError(f"inserção desconhecida: {insercao}")
    fx, fy = _CANTOS[insercao]
    cxl, cyl = -fx * b, -fy * h                      # centro em relação ao ponto de inserção (local)
    c, s = math.cos(angulo), math.sin(angulo)
    locais = ((cxl - b / 2, cyl - h / 2), (cxl + b / 2, cyl - h / 2), (cxl + b / 2, cyl + h / 2),
              (cxl - b / 2, cyl + h / 2))
    return tuple((x + u * c - v * s, y + u * s + v * c) for u, v in locais)


def contorno_do_pilar(pilar, lance) -> tuple[Ponto, ...]:
    """Seção do pilar em planta no lance: o polígono do lance (pilar poligonal, vértices relativos a x; y) ou o
    retângulo b × h pelo ângulo e pela inserção."""
    if lance.poligono:
        return tuple((pilar.x + u, pilar.y + v) for u, v in lance.poligono)
    return retangulo_pilar(pilar.x, pilar.y, lance.b, lance.h, pilar.angulo, pilar.insercao)


def faixa_viga(a: Ponto, b: Ponto, largura: float, alinhamento: str = "Eixo",
               excentricidade: float = 0.0) -> tuple[Ponto, ...]:
    """Retângulo do trecho a→b em planta. Deslocamento lateral positivo = para a esquerda do sentido a→b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    comp = math.hypot(dx, dy)
    if comp <= pg.TOL:
        raise ValueError("trecho de viga sem comprimento")
    nx, ny = -dy / comp, dx / comp                   # normal à esquerda
    if alinhamento == "Eixo":
        esq, dir_ = largura / 2, -largura / 2
    elif alinhamento == "Face superior":            # a linha é a face da esquerda; a viga fica à direita
        esq, dir_ = 0.0, -largura
    elif alinhamento == "Face inferior":            # a linha é a face da direita; a viga fica à esquerda
        esq, dir_ = largura, 0.0
    else:
        raise ValueError(f"alinhamento desconhecido: {alinhamento}")
    esq += excentricidade
    dir_ += excentricidade
    pts = ((a[0] + nx * dir_, a[1] + ny * dir_), (b[0] + nx * dir_, b[1] + ny * dir_),
           (b[0] + nx * esq, b[1] + ny * esq), (a[0] + nx * esq, a[1] + ny * esq))
    return _anti_horario(pts)


def _instancias(edificio, pavimento_id: str):
    return edificio.instancias_de(pavimento_id)


def solidos_do_pilar(edificio, pilar) -> list[Prisma]:
    from estructo.modelo import pavimento_tipo as pt
    from estructo.modelo.elementos import plantas_do_pilar
    plantas = plantas_do_pilar(edificio, pilar)
    if not plantas:
        return []
    saida: list[Prisma] = []
    ultimo_id = plantas[-1].id
    for pav in plantas:
        insts = _instancias(edificio, pav.id)
        for inst in insts:
            p = pt.resolver(pilar, pav.id, inst.indice)
            lance = p.lance(pav.id)
            if lance is None:
                continue
            z0, z1 = inst.cota, inst.cota + inst.altura
            if pav is plantas[0] and inst.indice == 1:
                z0 -= p.altura_fundacao if p.altura_fundacao else p.rebaixo_base
            if pav.id == ultimo_id and inst.indice == len(insts):
                z1 -= p.desnivel_topo
            if z1 - z0 <= pg.TOL:
                continue
            base = contorno_do_pilar(p, lance)
            saida.append(Prisma(f"{pilar.id}:{pav.id}:{inst.indice}", pilar.id, "Pilar", pav.id, inst.indice,
                                _anti_horario(base), (), z0, z1))
    return saida


def solidos_da_viga(edificio, viga, pavimento_id: str) -> list[Prisma]:
    from estructo.modelo import pavimento_tipo as pt
    saida: list[Prisma] = []
    for inst in _instancias(edificio, pavimento_id):
        v = pt.resolver(viga, pavimento_id, inst.indice)
        topo = inst.cota - v.dfs
        for k, (a, b) in enumerate(zip(v.pontos, v.pontos[1:]), start=1):
            if math.hypot(b[0] - a[0], b[1] - a[1]) <= pg.TOL:
                continue
            base = faixa_viga(tuple(a), tuple(b), v.b, v.alinhamento, v.excentricidade)
            saida.append(Prisma(f"{viga.id}:{pavimento_id}:{inst.indice}:{k}", viga.id, "Viga", pavimento_id,
                                inst.indice, base, (), topo - v.h, topo))
    return saida


def solidos_da_laje(edificio, laje, pavimento_id: str, aberturas: Sequence = ()) -> list[Prisma]:
    from estructo.modelo import pavimento_tipo as pt
    saida: list[Prisma] = []
    for inst in _instancias(edificio, pavimento_id):
        lj = pt.resolver(laje, pavimento_id, inst.indice)
        if len(lj.contorno) < 3:
            continue
        furos = [tuple(f) for f in lj.furos]
        furos += [tuple(pt.resolver(a, pavimento_id, inst.indice).contorno) for a in aberturas
                  if a.laje_id == laje.id]
        topo = inst.cota - lj.rebaixo
        saida.append(Prisma(f"{laje.id}:{pavimento_id}:{inst.indice}", laje.id, "Laje", pavimento_id, inst.indice,
                            _anti_horario(lj.contorno), tuple(_anti_horario(f) for f in furos if len(f) >= 3),
                            topo - lj.espessura, topo))
    return saida


def solidos_do_elemento(edificio, ident: str) -> list[Prisma]:
    """Prismas de um elemento pelo ID (abertura: os da laje que a hospeda)."""
    for pilar in edificio.pilares:
        if pilar.id == ident:
            return solidos_do_pilar(edificio, pilar)
    for pav in edificio.pavimentos:
        for v in pav.vigas:
            if v.id == ident:
                return solidos_da_viga(edificio, v, pav.id)
        for lj in pav.lajes:
            if lj.id == ident:
                return solidos_da_laje(edificio, lj, pav.id, pav.aberturas)
    return []


def solidos_do_edificio(edificio) -> dict[str, list[Prisma]]:
    """Elemento → prismas, para o edifício inteiro."""
    saida: dict[str, list[Prisma]] = {}
    for pilar in edificio.pilares:
        saida[pilar.id] = solidos_do_pilar(edificio, pilar)
    for pav in edificio.pavimentos:
        for v in pav.vigas:
            saida[v.id] = solidos_da_viga(edificio, v, pav.id)
        for lj in pav.lajes:
            saida[lj.id] = solidos_da_laje(edificio, lj, pav.id, pav.aberturas)
    return saida
