"""Sólidos do modelo físico por extrusão (I.1, ADR-0006). Sem Qt e sem kernel geométrico.

Cada elemento vira um ou mais prismas retos: um polígono em planta (com furos) extrudado entre duas cotas.
Geometria **simplificada** (ADR-0006): sem recorte nos encontros (viga e pilar, laje e viga se sobrepõem);
volumes e áreas daqui não são quantitativo oficial até o kernel do G03.

Regras de posição (as mesmas do modelo analítico aprovado, docs/analise/MODELO-ANALITICO.md, e de
`elementos.extensao_vertical`):
- Pilar: um prisma por lance físico, do nível de baixo ao de cima, guardado na planta de cima (D-590). A base do
  primeiro lance desce `rebaixo_base` (ou `altura_fundacao`, quando preenchida); o topo do último sobe ou desce
  `desnivel_topo` (positivo para baixo). Seção retangular b × h (b no x local), girada de `angulo` em torno do
  ponto de inserção. Canto 1 a 4: hipótese DUVIDAS D-25 (anti-horário a partir do canto de x e y locais mínimos).
- Viga: um prisma por trecho da polilinha e por ocorrência; topo em cota − desnível do nível auxiliar − dfs, fundo em topo − h; largura b
  centrada no eixo ("Eixo") ou com a linha na face ("Face superior" = face à esquerda do sentido do eixo,
  "Face inferior" = à direita; hipótese D-25), mais `excentricidade` para a esquerda.
- Laje: contorno com os furos e as aberturas hospedadas; topo em cota − desnível do nível auxiliar − rebaixo, fundo em topo − espessura.

Fórmulas: área e centroide de polígono com furos pela soma algébrica das partes (teorema de Green, O'Rourke,
Computational Geometry in C, 2ª ed., seção 1.3); volume e centroide de prisma reto = área × altura e
(centroide da base, z médio).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from functools import cached_property
from typing import Sequence

from estructo.geometria import poligonos as pg

Ponto = tuple[float, float]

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
    # P.14b: topo sempre coberto por outro sólido (nervuras e vazios sob a capa): a vista não desenha o anel de cima,
    # que atravessaria a capa fina em vista rasante (as faces vão para trás pelo deslocamento do renderer)
    topo_coberto: bool = field(default=False, kw_only=True)
    # 27/11/2026 (sem linhas fantasmas): lados dos anéis onde a face continua plana num prisma do mesmo elemento logo
    # acima ou abaixo (emenda de lances); a vista não desenha a aresta. Itens (anel, lado, "z0" | "z1"), anéis na ordem
    # da malha (contorno anti-horário e furos horários). Preenchido por `encontros.marcar_emendas`.
    emendas: frozenset = field(default=frozenset(), kw_only=True)
    # VI.10b5 (achado C9, D-1226): nome do elemento (vigas), para o desempate dos cruzamentos não depender do UUID
    nome: str = field(default="", kw_only=True)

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


COR_ACO = (0.47, 0.56, 0.66)              # MET.20b: vigas e pilares em perfil


@dataclass(frozen=True)
class PilarDeAco(Prisma):
    """MET.20b: o lance em perfil de aço, com cor própria no 3D."""
    cor: tuple = field(default=COR_ACO, kw_only=True)
    perfil: str = field(default="", kw_only=True)


@dataclass(frozen=True)
class SolidoMalha(Prisma):
    """Sólido dado pela malha fechada (objetos de volumetria, N.2): `contorno` é a silhueta em planta (caixa e
    enquadrar), z0 e z1 as cotas extremas; a vista 3D desenha `vertices`, `triangulos` e `arestas`. Volume exato
    guardado (o da primitiva, não o da malha)."""
    vertices: tuple = ()
    triangulos: tuple = ()
    arestas: tuple = ()
    cor: tuple = (0.72, 0.72, 0.72)       # r, g, b de 0 a 1 (material de aparência)
    opacidade: float = 1.0
    volume_exato: float = 0.0
    perfil: str = ""                      # da barra metálica: o do trecho (MET.9k)

    @cached_property
    def caixa(self) -> tuple[float, float, float, float, float, float]:
        """Pelos vértices: o sólido composto pode ter partes soltas, e `contorno` é só a silhueta da maior (N.5)."""
        if not self.vertices:
            return Prisma.caixa.fget(self)
        xs, ys = [v[0] for v in self.vertices], [v[1] for v in self.vertices]
        return min(xs), min(ys), self.z0, max(xs), max(ys), self.z1

    @property
    def volume(self) -> float:
        return self.volume_exato

    @property
    def centroide(self) -> tuple[float, float, float]:
        x0, y0, z0, x1, y1, z1 = self.caixa
        return (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2


COR_MADEIRA = (0.62, 0.42, 0.24)


@dataclass(frozen=True)
class Prancha(SolidoMalha):
    """AS.11c: o degrau de madeira da escada metálica ou, AS.11g, o concreto da bandeja, com a cor dele na frente da do layer."""
    material: str = field(default="", kw_only=True)
    cor_propria: tuple = field(default=COR_MADEIRA, kw_only=True)


COR_ENCHIMENTO, ENCHIMENTO = (0.72, 0.72, 0.70), "Concreto"


def e_de_aco(solido) -> bool:
    """Sólido da estrutura metálica: perfil (pilar, viga, barra ou peça do IFC, todos com a `COR_ACO`), chapa, parafusos ou
    solda, menos a prancha de madeira. O graute da base está entre as chapas do detalhe exato, mas não é aço."""
    return getattr(solido, "cor", None) == COR_ACO or (
        solido.tipo in ("Chapa metálica", "Parafusos", "Solda") and not solido.id.endswith(":grout") and not isinstance(solido, Prancha))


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


LADOS_CIRCULO = 48        # K.2e1 (D-81): lados do polígono que desenha o pilar circular


def circulo_pilar(cx: float, cy: float, diametro: float, angulo: float = 0.0) -> tuple[Ponto, ...]:
    """Polígono regular de LADOS_CIRCULO lados com a mesma área do círculo (D-81): raio r·√(π / (n/2·sen(2π/n))), um
    pouco maior que d/2; anti-horário, o primeiro vértice no x local."""
    n = LADOS_CIRCULO
    raio = diametro / 2 * math.sqrt(math.pi / (n / 2 * math.sin(2 * math.pi / n)))
    return tuple((cx + raio * math.cos(angulo + 2 * math.pi * k / n), cy + raio * math.sin(angulo + 2 * math.pi * k / n))
                 for k in range(n))


def circulo_de_16_lados(poli) -> list[Ponto]:
    """D-3912: o pilar circular como o TQS o desenha, um polígono de 16 lados inscrito no círculo, com um vértice em cada eixo da
    planta. `poli`: o contorno do pilar no Estructo, que tem a área e o centro do círculo."""
    (cx, cy), raio = pg.centroide(poli), math.sqrt(abs(pg.area(poli)) / math.pi)
    return [(cx + raio * math.cos(k * math.pi / 8), cy + raio * math.sin(k * math.pi / 8)) for k in range(16)]


def poligono_abas(forma: str, abas, canto: str = "Canto 1") -> tuple[tuple[Ponto, ...], float, float]:
    """K.2e3 (D-83): contorno do pilar Em L ou Em U nos eixos locais, com a origem no canto 1 da caixa envolvente
    (x e y locais mínimos), e a caixa B × H. L: as abas se encontram no canto dado (os outros cantos espelham o do
    canto 1). U: a alma embaixo (y local mínimo), as abas subindo nas pontas."""
    if forma == "Em L":
        (lx, ex), (ly, ey) = abas[0], abas[1]
        pts = [(0.0, 0.0), (lx, 0.0), (lx, ex), (ey, ex), (ey, ly), (0.0, ly)]
        espelho_x, espelho_y = canto in ("Canto 2", "Canto 3"), canto in ("Canto 3", "Canto 4")
        pts = [(lx - u if espelho_x else u, ly - v if espelho_y else v) for u, v in pts]
        return _anti_horario(pts), lx, ly
    if forma == "Em T":
        # pilar em T (20/11/2026): mesa lx × em em cima (y local máximo), alma de espessura ea centrada, altura total ly
        (lx, em), (ly, ea) = abas[0], abas[1]
        xa = (lx - ea) / 2.0
        pts = [(xa, 0.0), (xa + ea, 0.0), (xa + ea, ly - em), (lx, ly - em), (lx, ly), (0.0, ly), (0.0, ly - em),
               (xa, ly - em)]
        return _anti_horario(pts), lx, ly
    (lx, ea), (l1, e1), (l2, e2) = abas[0], abas[1], abas[2]
    pts = [(0.0, 0.0), (lx, 0.0), (lx, l2), (lx - e2, l2), (lx - e2, ea), (e1, ea), (e1, l1), (0.0, l1)]
    return _anti_horario(pts), lx, max(l1, l2)


def contorno_do_pilar(pilar, lance, topo: bool = False) -> tuple[Ponto, ...]:
    """Seção do pilar em planta no lance: o polígono do lance (pilar poligonal, vértices relativos a x; y), o círculo
    de diâmetro b (pilar circular, K.2e1; o centro é o do quadrado b × b pela inserção) ou o retângulo b × h pelo
    ângulo e pela inserção. Pilar inclinado (D-576): o corte horizontal no nível da planta do lance (ou no do topo do
    lance, com `topo`), a seção transversal esticada por 1/cos α na direção da inclinação e levada pelo deslocamento
    do ponto de inserção naquele nível (`modelo.pilar_inclinado`)."""
    base = _contorno_vertical(pilar, lance)
    est = getattr(pilar, "estiramento", None)
    if not est or not getattr(pilar, "inclinado", False):
        return base
    from estructo.modelo.pilar_inclinado import esticar
    dx, dy = (lance.dx_topo, lance.dy_topo) if topo else (lance.dx, lance.dy)
    return tuple((x + dx, y + dy) for x, y in esticar(base, (pilar.x, pilar.y), est))


def caixa_do_pilar(pilar, lance, topo: bool = False) -> tuple[Ponto, ...]:
    """O contorno que a análise usa: no lance em perfil de aço, a caixa b × h dele (MET.20b2); nos outros, o próprio contorno."""
    return contorno_do_pilar(pilar, replace(lance, perfil="") if getattr(lance, "perfil", "") else lance, topo)


def _da_secao(pilar, lance, pontos) -> tuple[Ponto, ...]:
    """Pontos da seção, dados a partir do centro da caixa b × h, na planta."""
    fx, fy = _CANTOS[pilar.insercao]
    c, s = math.cos(pilar.angulo), math.sin(pilar.angulo)
    return tuple((pilar.x + (u - fx * lance.b) * c - (v - fy * lance.h) * s,
                  pilar.y + (u - fx * lance.b) * s + (v - fy * lance.h) * c) for u, v in pontos)


def _vazio_do_tubo(pilar, lance) -> tuple:
    from estructo.modelo.perfis_metalicos import catalogo, vazio
    p = catalogo().get(lance.perfil)
    furo = vazio(p) if p is not None else []
    return (_da_secao(pilar, lance, furo),) if furo else ()


def _contorno_vertical(pilar, lance) -> tuple[Ponto, ...]:
    if getattr(lance, "perfil", ""):                  # MET.20b: o perfil de aço, com a altura no y local
        from estructo.modelo.perfis_metalicos import catalogo, contorno
        p = catalogo().get(lance.perfil)
        if p is not None:
            return _da_secao(pilar, lance, contorno(p))
    if lance.poligono:
        return tuple((pilar.x + u, pilar.y + v) for u, v in lance.poligono)
    if getattr(lance, "abas", None) and getattr(pilar, "forma", "") in ("Em L", "Em U", "Em T"):
        locais, bx, hy = poligono_abas(pilar.forma, lance.abas, getattr(pilar, "canto_abas", "Canto 1"))
        fx, fy = _CANTOS[pilar.insercao]
        x0, y0 = -fx * bx - bx / 2, -fy * hy - hy / 2           # canto 1 da caixa em relação ao ponto de inserção
        c, s = math.cos(pilar.angulo), math.sin(pilar.angulo)
        return tuple((pilar.x + (x0 + u) * c - (y0 + v) * s, pilar.y + (x0 + u) * s + (y0 + v) * c)
                     for u, v in locais)
    if getattr(pilar, "forma", "") == "Circular":
        quadrado = retangulo_pilar(pilar.x, pilar.y, lance.b, lance.b, pilar.angulo, pilar.insercao)
        cx, cy = sum(q[0] for q in quadrado) / 4, sum(q[1] for q in quadrado) / 4
        return circulo_pilar(cx, cy, lance.b, pilar.angulo)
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


MITRA_MAXIMA = 4.0      # × largura: além disso (ângulo muito fechado) o vértice fica sem esquadria


def _cruzamento(p, d, q, e):
    """Interseção das retas p + t·d e q + s·e; paralelas: None."""
    det = d[0] * e[1] - d[1] * e[0]
    if abs(det) < 1e-12:
        return None
    t = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / det
    return (p[0] + t * d[0], p[1] + t * d[1])


def deslocamento_do_centroide(largura: float, alinhamento: str = "Eixo", excentricidade: float = 0.0) -> float:
    """Distância (m), na normal à esquerda do eixo lançado, do eixo lançado ao centro da seção retangular: o centroide
    fica no meio das duas faces (pedido de 11/11/2026 01h45: eixo da viga sempre no centroide)."""
    if alinhamento == "Eixo":
        return excentricidade
    if alinhamento == "Face superior":
        return -largura / 2 + excentricidade
    if alinhamento == "Face inferior":
        return largura / 2 + excentricidade
    raise ValueError(f"alinhamento desconhecido: {alinhamento}")


def eixo_no_centroide(pontos, largura: float, alinhamento: str = "Eixo",
                      excentricidade: float = 0.0) -> tuple[Ponto, ...]:
    """Polilinha do centroide da viga: a linha lançada deslocada de `deslocamento_do_centroide` na normal à esquerda de
    cada trecho; nos vértices internos, a interseção das duas retas deslocadas (a mesma esquadria das faces)."""
    return deslocar_polilinha(pontos, deslocamento_do_centroide(largura, alinhamento, excentricidade))


def deslocar_polilinha(pontos, s: float) -> tuple[Ponto, ...]:
    """A polilinha deslocada de `s` na normal à esquerda de cada trecho (negativo: à direita); nos vértices internos, a
    interseção das duas retas deslocadas. Com −s, desfaz o `eixo_no_centroide` (PB.4: eixo do TQS → linha lançada)."""
    pts = [tuple(map(float, p)) for p in pontos]
    pts = [p for k, p in enumerate(pts) if k == 0 or math.dist(p, pts[k - 1]) > pg.TOL]
    if len(pts) < 2:
        return tuple(pts)
    if abs(s) < pg.TOL:
        return tuple(pts)
    dirs = []
    for a, b in zip(pts, pts[1:]):
        c = math.dist(a, b)
        dirs.append(((b[0] - a[0]) / c, (b[1] - a[1]) / c))
    normais = [(-d[1], d[0]) for d in dirs]
    saida = [(pts[0][0] + normais[0][0] * s, pts[0][1] + normais[0][1] * s)]
    for k in range(1, len(pts) - 1):
        p = pts[k]
        a = (p[0] + normais[k - 1][0] * s, p[1] + normais[k - 1][1] * s)
        b = (p[0] + normais[k][0] * s, p[1] + normais[k][1] * s)
        x = _cruzamento(a, dirs[k - 1], b, dirs[k])
        saida.append(x if x is not None else a)
    saida.append((pts[-1][0] + normais[-1][0] * s, pts[-1][1] + normais[-1][1] * s))
    return tuple(saida)


def faixas_da_polilinha(pontos, largura: float, alinhamento: str = "Eixo",
                        excentricidade: float = 0.0) -> tuple[tuple[Ponto, ...], ...]:
    """Faixas dos trechos de uma viga poligonal com os vértices em esquadria (pedido de 10/11/2026 00h16): em cada
    vértice interno, as faces do mesmo lado dos dois trechos se encontram na interseção das retas paralelas ao eixo,
    sem sobra nem entalhe; a área total é a do comprimento do eixo × largura. Trechos sem comprimento saem; ângulo
    fechado demais (esquadria maior que `MITRA_MAXIMA` × largura) ou trecho curto demais: o retângulo simples."""
    pts = [tuple(p) for p in pontos]
    trechos = [(a, b) for a, b in zip(pts, pts[1:]) if math.hypot(b[0] - a[0], b[1] - a[1]) > pg.TOL]
    retangulos = [faixa_viga(a, b, largura, alinhamento, excentricidade) for a, b in trechos]
    if len(trechos) < 2:
        return tuple(retangulos)
    if alinhamento == "Eixo":
        lados = (-largura / 2 + excentricidade, largura / 2 + excentricidade)
    elif alinhamento == "Face superior":
        lados = (-largura + excentricidade, excentricidade)
    else:
        lados = (excentricidade, largura + excentricidade)
    dirs = []
    for a, b in trechos:
        c = math.hypot(b[0] - a[0], b[1] - a[1])
        dirs.append(((b[0] - a[0]) / c, (b[1] - a[1]) / c))
    normais = [(-d[1], d[0]) for d in dirs]

    def desloc(p, n, s):
        return (p[0] + n[0] * s, p[1] + n[1] * s)

    # canto[k][lado]: ponto da face no vértice entre o trecho k e o k + 1
    cantos = []
    for k in range(len(trechos) - 1):
        b = trechos[k][1]
        par = []
        for s in lados:
            x = _cruzamento(desloc(b, normais[k], s), dirs[k], desloc(b, normais[k + 1], s), dirs[k + 1])
            if x is None or math.dist(x, b) > MITRA_MAXIMA * max(largura, pg.TOL) + abs(excentricidade):
                x = None
            par.append(x)
        cantos.append(par if None not in par else None)
    saida = []
    for k, (a, b) in enumerate(trechos):
        ini = cantos[k - 1] if k > 0 else None
        fim = cantos[k] if k < len(cantos) else None
        dir_ini = ini[0] if ini else desloc(a, normais[k], lados[0])
        esq_ini = ini[1] if ini else desloc(a, normais[k], lados[1])
        dir_fim = fim[0] if fim else desloc(b, normais[k], lados[0])
        esq_fim = fim[1] if fim else desloc(b, normais[k], lados[1])
        quad = (dir_ini, dir_fim, esq_fim, esq_ini)
        # trecho curto demais para a esquadria (as faces se cruzam): o retângulo simples
        saida.append(retangulos[k] if pg.problemas_poligono(list(quad)) else _anti_horario(quad))
    return tuple(saida)


def _instancias(edificio, pavimento_id: str):
    return edificio.instancias_de(pavimento_id)


def solidos_do_pilar(edificio, pilar) -> list[Prisma]:
    """Um prisma por lance físico, do nível de baixo ao de cima; o prisma é da planta de cima (a dona do lance, D-590). Como `trechos_do_pilar`,
    guarda dentro de `consistencia_planta.memorizado`."""
    from estructo.modelo import consistencia_planta as cp
    memo = cp.memo_atual()
    if memo is None:
        return _solidos_do_pilar(edificio, pilar)
    chave = "solidos_do_pilar", id(edificio), id(pilar), pilar.nasce_pavimento_id, pilar.morre_pavimento_id
    if chave not in memo:
        memo[chave] = _solidos_do_pilar(edificio, pilar), edificio, pilar          # os dois seguros: o id não passa a outro objeto
    return list(memo[chave][0])


def _solidos_do_pilar(edificio, pilar) -> list[Prisma]:
    from estructo.modelo import pavimento_tipo as pt
    from estructo.modelo import pilar_inclinado as pi
    from estructo.modelo.elementos import trechos_do_pilar
    trechos = trechos_do_pilar(edificio, pilar)
    saida: list[Prisma] = []
    for k, t in enumerate(trechos):
        pav_id, indice = t.topo.pavimento_id, t.topo.indice
        p = pt.ler(pilar, pav_id, indice)
        lance = p.lance(pav_id)
        if lance is None:
            continue
        z0, z1 = t.z0, t.z1
        if k == 0:
            z0 -= p.altura_fundacao if p.altura_fundacao else p.rebaixo_base
        if k == len(trechos) - 1:
            z1 -= p.desnivel_topo
        if z1 - z0 <= pg.TOL:
            continue
        if pi.eh_inclinado(p):                       # D-576: prisma oblíquo entre os cortes de z0 e z1
            saida.append(_prisma_inclinado(edificio, p, lance, pav_id, indice, z0, z1))
            continue
        base = contorno_do_pilar(p, lance)
        if lance.perfil:
            saida.append(PilarDeAco(f"{pilar.id}:{pav_id}:{indice}", pilar.id, "Pilar", pav_id, indice, _anti_horario(base),
                                    _vazio_do_tubo(p, lance), z0, z1, perfil=lance.perfil))
            continue
        saida.append(Prisma(f"{pilar.id}:{pav_id}:{indice}", pilar.id, "Pilar", pav_id, indice,
                            _anti_horario(base), (), z0, z1))
    return saida


def _casco_convexo(pontos) -> list[Ponto]:
    """Casco convexo (cadeia monótona de Andrew), a silhueta em planta do trecho inclinado."""
    pts = sorted(set((round(x, 9), round(y, 9)) for x, y in pontos))
    if len(pts) < 3:
        return pts

    def giro(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    baixo, cima = [], []
    for p in pts:
        while len(baixo) >= 2 and giro(baixo[-2], baixo[-1], p) <= 0:
            baixo.pop()
        baixo.append(p)
    for p in reversed(pts):
        while len(cima) >= 2 and giro(cima[-2], cima[-1], p) <= 0:
            cima.pop()
        cima.append(p)
    return baixo[:-1] + cima[:-1]


def _prisma_inclinado(edificio, pilar, lance, pav_id: str, indice: int, z0: float, z1: float) -> SolidoMalha:
    """D-576: o trecho do pilar inclinado entre z0 e z1 como malha fechada; os cortes horizontais são a mesma seção
    esticada, só transladada pela reta do eixo, então o volume é a área do corte horizontal × (z1 − z0) (prisma
    oblíquo, princípio de Cavalieri) e é igual a A_transversal × L do trecho."""
    from estructo.modelo import pilar_inclinado as pi
    corte = _anti_horario(pi.esticar(_contorno_vertical(pilar, lance), (pilar.x, pilar.y), pilar.estiramento))
    d0, d1 = pi.deslocamento_em(edificio, pilar, z0), pi.deslocamento_em(edificio, pilar, z1)
    baixo = [(x + d0[0], y + d0[1]) for x, y in corte]
    cima = [(x + d1[0], y + d1[1]) for x, y in corte]
    n = len(corte)
    vertices = tuple((x, y, z0) for x, y in baixo) + tuple((x, y, z1) for x, y in cima)
    tris = []
    for k in range(1, n - 1):                      # tampas em leque (seção convexa: retangular ou circular, D-576)
        tris += [(0, k + 1, k), (n, n + k, n + k + 1)]
    for a in range(n):
        b = (a + 1) % n
        tris += [(a, b, n + b), (a, n + b, n + a)]
    arestas = tuple((a, (a + 1) % n) for a in range(n)) + tuple((n + a, n + (a + 1) % n) for a in range(n))
    if n <= 8:                                     # retângulo: as quinas; o círculo fica só com os contornos
        arestas += tuple((a, n + a) for a in range(n))
    silhueta = _anti_horario(_casco_convexo(baixo + cima))
    return SolidoMalha(f"{pilar.id}:{pav_id}:{indice}", pilar.id, "Pilar", pav_id, indice, silhueta, (), z0, z1,
                       vertices=vertices, triangulos=tuple(tris), arestas=arestas,
                       volume_exato=abs(pg.area_assinada(corte)) * (z1 - z0), **({"cor": COR_ACO} if lance.perfil else {}))


@dataclass(frozen=True)
class RampaNaVista(SolidoMalha):
    """VI.10e4: a laje de rampa (D-2910) inclinada: topo no `plano` z = a·x + b·y + c e fundo `vertical` m abaixo dele."""
    cor: tuple | None = None        # a do estilo, como as outras lajes
    plano: tuple = field(default=(0.0, 0.0, 0.0), kw_only=True)
    vertical: float = field(default=0.0, kw_only=True)

    def cotas_em(self, x: float, y: float) -> tuple[float, float]:
        """(fundo, topo) no ponto da planta."""
        a, b, c = self.plano
        topo = a * x + b * y + c
        return topo - self.vertical, topo


def tem_rampa(laje) -> bool:
    """A laje é rampa na planta ou na exceção de alguma repetição."""
    return bool(laje.rampa) or any("rampa" in x for x in (laje.excecoes or {}).values())


def na_inclinacao(edificio, laje, p: Prisma) -> Prisma:
    """O prisma da laje, ou a malha inclinada dele quando ela é rampa na ocorrência. A espessura do modelo é a
    perpendicular à rampa: na vertical, h / cos α (como a laje do lance, D-115)."""
    from estructo.analitico import rampas
    from estructo.geometria.triangulacao import triangular
    from estructo.modelo import pavimento_tipo as pt
    r = pt.ler(laje, p.pavimento_id, p.ocorrencia)
    pav = next(x for x in edificio.pavimentos if x.id == p.pavimento_id)
    extremos = rampas.extremos_no_desenho(pav, r, p.ocorrencia)
    if not extremos:
        return p
    d0, dx, dy = (rampas._no_plano(extremos, *q) for q in ((0.0, 0.0), (1.0, 0.0), (0.0, 1.0)))
    a, b, c = d0 - dx, d0 - dy, p.z1 - d0
    vertical = (p.z1 - p.z0) * math.sqrt(1.0 + a * a + b * b)
    pts, tampa = triangular(p.contorno, p.furos)
    n = len(pts)
    topo = [(float(x), float(y), a * x + b * y + c) for x, y in pts]
    vertices = [(x, y, z - vertical) for x, y, z in topo] + topo
    triangulos = [(i, k, j) for i, j, k in tampa] + [(n + i, n + j, n + k) for i, j, k in tampa]
    lados: dict[tuple, int] = {}
    for i, j, k in tampa:
        for m in ((i, j), (j, k), (k, i)):
            lados[m] = lados.get(m, 0) + 1
    arestas = []
    for i, j in lados:                              # o lado de um triângulo só é borda: contorno ou furo
        if (j, i) not in lados:
            triangulos += [(i, j, n + j), (i, n + j, n + i)]
            arestas += [(i, j), (n + i, n + j), (i, n + i)]
    zs = [v[2] for v in vertices]
    return RampaNaVista(p.id, p.elemento_id, p.tipo, p.pavimento_id, p.ocorrencia, p.contorno, p.furos, min(zs), max(zs),
                        vertices=tuple(vertices), triangulos=tuple(triangulos), arestas=tuple(arestas),
                        volume_exato=p.area_base * vertical, plano=(a, b, c), vertical=vertical)


def _desnivel_auxiliar(edificio, pavimento_id: str, obj) -> float:
    """K.9a (D-112): desnível (m, positivo para baixo) do nível auxiliar do elemento; 0 no nível da planta."""
    from estructo.modelo import desnivel_do_nivel
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    return desnivel_do_nivel(pav, getattr(obj, "nivel_auxiliar", 0)) if pav is not None else 0.0


def solidos_da_viga(edificio, viga, pavimento_id: str) -> list[Prisma]:
    from estructo.modelo import pavimento_tipo as pt
    saida: list[Prisma] = []
    for inst in _instancias(edificio, pavimento_id):
        v = pt.ler(viga, pavimento_id, inst.indice)
        aux = _desnivel_auxiliar(edificio, pavimento_id, v)
        topo = inst.cota - aux - v.dfs     # K.9a: nível auxiliar
        from estructo.modelo.elementos import excentricidade_do_trecho
        # D-411 e D-798: o trecho com entrada em `secoes_trecho` sai com a largura, a altura e o desnível do topo dele
        proprios = {t["trecho"]: t for t in (getattr(v, "secoes_trecho", None) or [])
                    if isinstance(t, dict) and "trecho" in t}
        pts = [tuple(p) for p in v.pontos]
        indices = [i for i, (a, b) in enumerate(zip(pts, pts[1:])) if math.hypot(b[0] - a[0], b[1] - a[1]) > pg.TOL]
        for k, base in enumerate(faixas_da_polilinha(v.pontos, v.b, v.alinhamento, v.excentricidade), start=1):
            z1, h = topo, v.h
            t = proprios.get(indices[k - 1]) if k - 1 < len(indices) else None
            if t is not None:
                i = indices[k - 1]
                bt, h = float(t["b"]), float(t["h"])
                z1 = inst.cota - aux - float(t.get("dfs", v.dfs))
                exc = excentricidade_do_trecho(v, i)                    # T.10f: «EXC» do trecho no TQS
                if abs(bt - float(v.b)) > 1e-9 or abs(exc - float(v.excentricidade or 0.0)) > 1e-9:
                    base = faixa_viga(pts[i], pts[i + 1], bt, v.alinhamento, exc)
            saida.append(Prisma(f"{viga.id}:{pavimento_id}:{inst.indice}:{k}", viga.id, "Viga", pavimento_id,
                                inst.indice, base, (), z1 - h, z1, nome=str(getattr(viga, "nome", "") or "")))
    return saida


def solidos_da_laje(edificio, laje, pavimento_id: str, aberturas: Sequence = ()) -> list[Prisma]:
    from estructo.modelo import pavimento_tipo as pt
    saida: list[Prisma] = []
    for inst in _instancias(edificio, pavimento_id):
        lj = pt.ler(laje, pavimento_id, inst.indice)
        if len(lj.contorno) < 3:
            continue
        furos = [tuple(f) for f in lj.furos]
        furos += [tuple(pt.ler(a, pavimento_id, inst.indice).contorno) for a in aberturas
                  if a.laje_id == laje.id]
        topo = inst.cota - _desnivel_auxiliar(edificio, pavimento_id, lj) - lj.rebaixo   # K.9a: nível auxiliar
        saida.append(Prisma(f"{laje.id}:{pavimento_id}:{inst.indice}", laje.id, "Laje", pavimento_id, inst.indice,
                            _anti_horario(lj.contorno), tuple(_anti_horario(f) for f in furos if len(f) >= 3),
                            topo - lj.espessura, topo))
    return saida


def _faixa_longitudinal(contorno, f0: float, f1: float):
    """Parte do degrau entre as frações f0 e f1 do piso (0 no começo, 1 no fim), na largura toda."""
    a0, b0, b1, a1 = contorno
    def em(p, q, f):
        return (p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f)
    return [em(a0, b0, f0), em(a0, b0, f1), em(a1, b1, f1), em(a1, b1, f0)]


def _malha_de_perfil(r, ident: str, elemento: str, pavimento_id: str, indice: int, perfil, t0: float,
                     t1: float) -> "SolidoMalha":
    """K.9b7/K.10l: o perfil (s, z) no plano da subida (s ao longo da linha, do pé) extrudado na faixa transversal
    [t0, t1] (m, à esquerda da subida); pontas verticais. Volume = área do perfil × (t1 − t0)."""
    from estructo.geometria.triangulacao import triangular
    from estructo.modelo import escadas as esc
    from estructo.modelo.muros import volume_da_malha
    perfil = [(float(a), float(b)) for a, b in perfil]
    if pg.area_assinada(perfil) < 0:                # a triangulação pede o perfil anti-horário
        perfil = perfil[::-1]
    (x0, y0), _ = r.pontos
    ux, uy = esc.direcao(r)
    nx, ny = -uy, ux                                # à esquerda da subida
    np_ = len(perfil)
    vert = [(x0 + ux * sv + nx * t, y0 + uy * sv + ny * t, z) for t in (t0, t1) for sv, z in perfil]
    tris = []
    for i in range(np_):                            # faces de um lado ao outro, uma por aresta do perfil
        j = (i + 1) % np_
        tris += [(i, j, np_ + j), (i, np_ + j, np_ + i)]
    pts, tampa = triangular(perfil)
    de_pts = [min(range(np_), key=lambda i, q=q: math.dist(perfil[i], q)) for q in pts]
    for a, b, c in tampa:                           # as duas laterais
        a, b, c = de_pts[a], de_pts[b], de_pts[c]
        tris += [(a, c, b), (np_ + a, np_ + b, np_ + c)]
    if volume_da_malha(vert, tris) < 0:
        tris = [t[::-1] for t in tris]
    ares = [(i, (i + 1) % np_) for i in range(np_)] + [(np_ + i, np_ + (i + 1) % np_) for i in range(np_)]
    ares += [(i, np_ + i) for i in range(np_)]
    s0, s1 = min(q[0] for q in perfil), max(q[0] for q in perfil)
    planta = _anti_horario([(x0 + ux * s0 + nx * t0, y0 + uy * s0 + ny * t0), (x0 + ux * s1 + nx * t0, y0 + uy * s1 + ny * t0),
                            (x0 + ux * s1 + nx * t1, y0 + uy * s1 + ny * t1), (x0 + ux * s0 + nx * t1, y0 + uy * s0 + ny * t1)])
    zs = [v[2] for v in vert]
    return SolidoMalha(ident, elemento, "Escada", pavimento_id, indice, planta, (), min(zs), max(zs), True,
                       tuple(vert), tuple(tris), tuple(ares), (0.72, 0.72, 0.72), 1.0, volume_da_malha(vert, tris))


def _malha_da_escada_lisa(r, ident: str, elemento: str, pavimento_id: str, indice: int, pe: float) -> "SolidoMalha":
    """K.9b7: a escada lisa como um poliedro só, o perfil `modelo.escadas.perfil_da_lisa` (os degraus em cima, o fundo
    liso a h na perpendicular da linha dos degraus; K.10l: poligonal com o piso de ajuste) extrudado na largura. Sem
    ajuste, área do perfil = L·(h/cos α + e/2), a da D-115."""
    from estructo.modelo import escadas as esc
    w = float(r.largura) / 2
    return _malha_de_perfil(r, ident, elemento, pavimento_id, indice, esc.perfil_da_lisa(r, pe), -w, w)


def _malha_da_viga_inclinada(r, ident: str, elemento: str, pavimento_id: str, indice: int, topo0: float,
                             faixa: tuple[float, float]) -> "SolidoMalha":
    """K.9b8: viga inclinada da escada (espinha de peixe e balanço): o perfil `modelo.escadas.perfil_da_viga` (topo na
    linha dos degraus a partir de topo0, fundo a h_v na perpendicular; K.10l: poligonal com o piso de ajuste)
    extrudado na faixa [t0, t1]. Sem ajuste é o paralelepípedo oblíquo de volume b·h_v·L/cos α
    (`modelo.escadas.volume_da_viga`)."""
    from estructo.modelo import escadas as esc
    return _malha_de_perfil(r, ident, elemento, pavimento_id, indice, esc.perfil_da_viga(r, topo0), *faixa)


def _solidos_da_escada_que_gira(r, base: str, elemento: str, pavimento_id: str, indice: int, cota: float) -> list[Prisma]:
    """K.9d4 (D-2800): em L e em U, os dois lances em perfil (`escadas_giro.perfil_do_lance`) e o patamar; helicoidal, uma
    malha só. Escada inválida não tem sólido (a validação acusa)."""
    from types import SimpleNamespace

    from estructo.modelo import escadas_giro as eg
    from estructo.modelo.muros import volume_da_malha
    try:
        pe, g, w = cota - float(r.desnivel_inicio), eg.para_planta(r), float(r.largura) / 2
        if r.tipo == "Helicoidal":
            vert, tris, ares = eg.malha_helicoidal(r, pe)
            if volume_da_malha(vert, tris) < 0:
                tris = [t[::-1] for t in tris]
            zs = [v[2] for v in vert]
            return [SolidoMalha(base, elemento, "Escada", pavimento_id, indice, _anti_horario(eg.contorno(r)), (), min(zs),
                                max(zs), True, tuple(vert), tuple(tris), tuple(ares), (0.72, 0.72, 0.72), 1.0,
                                eg.volume(r))]        # o exato; o recorte com a viga ainda mede a malha (D-2800)
        saida: list[Prisma] = []
        for k, ((x, y), (ux, uy), _n, _k0) in enumerate(eg.lances(r)):
            reta = SimpleNamespace(pontos=[g(x, y), g(x + ux, y + uy)])
            perfil = [(s, pe + z) for s, z in eg.perfil_do_lance(r, k)]
            saida.append(_malha_de_perfil(reta, f"{base}:lance{k + 1}", elemento, pavimento_id, indice, perfil, -w, w))
        topo = pe + eg.numero_de_degraus(r)[0] * float(r.espelho)
        saida.append(Prisma(f"{base}:patamar", elemento, "Escada", pavimento_id, indice,
                            _anti_horario([g(*q) for q in eg.patamar(r)]), (), topo - float(r.espessura), topo))
        return saida
    except (TypeError, ValueError, ZeroDivisionError, IndexError):
        return []


def solidos_da_escada(edificio, escada, pavimento_id: str) -> list[Prisma]:
    """K.9b1/K.9b5: sólidos da vista (o somatório usa `modelo.escadas.volume`). Topo do degrau k de concreto em
    t_k = pé + (k + 1)·espelho (K.9b4: deslocado de c_pé − c_d). Por tipo (D-116):
    - lisa (K.9b7, 13/11/2026): uma malha só, o perfil dos degraus em cima e o fundo liso embaixo, a reta
      z = pé + s·e/p − h/cos α (s ao longo da subida, de 0 a L), paralela à linha dos cantos internos dos degraus e a
      h dela na perpendicular; extrudada na largura. Antes eram prismas retos por degrau, com o fundo em serra;
    - plissada: o piso (placa de h sob t_k) e o espelho (faixa de h no começo do degrau, de pé + k·e − h a t_k);
    - espinha de peixe e balanço: o degrau maciço (com espelho, de t_k − e a t_k) ou a placa (sem espelho, padrão, h
      sob t_k), K.10g, e a viga inclinada de fundo reto (K.9b8), altura vertical h_v/cos α (h_v = `altura_da_viga`),
      na faixa da viga. Topo da viga: espinha maciça z = pé + s·e/p; espinha sem espelho z = pé − h + s·e/p (as
      placas assentam pela aresta de trás, e o vão triangular sob cada uma é o triângulo de ligação, K.10k); balanço
      z = pé + e + d + s·e/p (d = `posicao_degraus`)."""
    from estructo.modelo import escadas as esc
    from estructo.modelo import pavimento_tipo as pt
    saida: list[Prisma] = []
    for inst in _instancias(edificio, pavimento_id):
        r = pt.ler(escada, pavimento_id, inst.indice)
        if esc.muda_de_direcao(r):
            saida += _solidos_da_escada_que_gira(r, f"{escada.id}:{pavimento_id}:{inst.indice}", escada.id, pavimento_id,
                                                 inst.indice, inst.cota)
            continue
        try:
            # K.9b4: os degraus de concreto ficam deslocados das camadas (c_pé − c_d)
            pe = inst.cota - float(r.desnivel_inicio) + esc.deslocamento_do_concreto(r)
            e, h = float(r.espelho), float(r.espessura)
            tipo = esc.tipo(r)
            faixa = esc.faixa_da_viga(r)
            placa = esc.espessura_do_degrau(r)                                       # K.10g: com ou sem espelho
            pisos = esc.pisos(r)                                                     # K.10l: com o de ajuste
            degraus = esc.degraus(r)
        except (TypeError, ValueError, ZeroDivisionError, IndexError):
            continue
        base = f"{escada.id}:{pavimento_id}:{inst.indice}"

        def prisma(sufixo, contorno, z0, z1):
            saida.append(Prisma(f"{base}:{sufixo}", escada.id, "Escada", pavimento_id, inst.indice,
                                _anti_horario(contorno), (), z0, z1))
        if tipo == "Lisa":
            if degraus:
                saida.append(_malha_da_escada_lisa(r, base, escada.id, pavimento_id, inst.indice, pe))
            continue
        for contorno, k in degraus:
            topo = pe + (k + 1) * e
            if tipo == "Plissada":
                # K.10n: o patamar com a espessura dele
                t = float(getattr(r, "patamar_espessura", h) or h) if k == esc.indice_do_patamar(r) else h
                prisma(k, contorno, topo - t, topo)
                prisma(f"{k}e", _faixa_longitudinal(contorno, 0.0, min(h / pisos[k], 1.0)), pe + k * e - h, topo)
            elif k == esc.indice_do_patamar(r):
                prisma(k, contorno, topo - esc.espessura_do_patamar(r), topo)   # K.10n2: a laje do patamar, t_p
            else:
                prisma(k, contorno, topo - placa, topo)              # K.10g: maciço (com espelho) ou placa h
        if tipo in ("Espinha de peixe", "Balanço") and degraus and faixa:
            # K.9b8 (13/11/2026): a viga é inclinada, com o fundo reto (antes, um trecho em degrau por degrau). Topo na
            # reta que passa pelo fundo de cada degrau (espinha) ou de cada placa (balanço) no começo dele.
            # K.10g: espinha com degrau maciço, a viga passa pelo fundo dele no começo (pé); sem espelho, a placa assenta
            # pela aresta de trás (topo da viga em s = (k+1)·p no fundo da placa k: pé − h). Balanço: o topo da viga
            # passa d acima do topo de cada degrau no começo dele (pé + e + d).
            topo0 = esc.topo_da_viga_no_pe(r, pe)
            saida.append(_malha_da_viga_inclinada(r, f"{base}:viga", escada.id, pavimento_id, inst.indice, topo0,
                                                  faixa))
            if esc.tem_triangulos_de_ligacao(r):
                # K.10k (13/11/2026 14h30): o vão triangular entre o fundo de cada placa e o topo da viga vira concreto
                # K.10k: seção (s0, fundo), (s1, fundo), (s1, fundo − d(s1)), (s0, fundo − e − d(s0)): o triângulo de
                # catetos p e e, ou, com o desnível manual da viga (K.10m, d ≥ 0), o trapézio até o topo dela;
                # extrudada na faixa da viga. K.10l: cada degrau com o seu piso
                s_k = esc.inicios_dos_pisos(r)
                pat = esc.indice_do_patamar(r)
                for _contorno, k in degraus:
                    s0, s1, fundo = s_k[k], s_k[k + 1], pe + (k + 1) * e - placa
                    d0, d1 = esc.desnivel_da_viga(r, s0), esc.desnivel_da_viga(r, s1)
                    if k == pat:
                        # K.10n2: a viga encosta no fundo do patamar; só o trapézio do desnível manual, se houver
                        if max(d0, d1) <= 1e-9:
                            continue
                        fundo = pe + (k + 1) * e - esc.espessura_do_patamar(r)
                        secao = [(s0, fundo), (s1, fundo)] + ([(s1, fundo - d1)] if d1 > 1e-9 else []) + (
                            [(s0, fundo - d0)] if d0 > 1e-9 else [])
                    else:
                        secao = [(s0, fundo), (s1, fundo)] + ([(s1, fundo - d1)] if d1 > 1e-9 else []) + [
                            (s0, fundo - e - d0)]
                    saida.append(_malha_de_perfil(r, f"{base}:tri{k}", escada.id, pavimento_id, inst.indice, secao,
                                                  *faixa))
    return saida


def solidos_da_sapata(edificio, sapata, pavimento_id: str) -> list[Prisma]:
    """P.6i3a: a sapata como malha fechada (`modelo.sapatas.malha_da_sapata`: reta ou chanfrada até a plataforma), do
    topo na cota da planta − desnível até o fundo (h1 abaixo), em cada ocorrência da planta."""
    from estructo.modelo import pavimento_tipo as pt
    from estructo.modelo import sapatas as sp
    from estructo.modelo.muros import volume_da_malha
    saida: list[Prisma] = []
    for inst in _instancias(edificio, pavimento_id):
        r = pt.ler(sapata, pavimento_id, inst.indice)
        calices = _calices(edificio, pavimento_id, r)
        try:
            topo = sp.cota_do_topo(r, inst.cota)
            vert, tris, ares = sp.malha_da_sapata(edificio, pavimento_id, r, topo, calices)
            contorno = _anti_horario(sp.contorno_na_planta(r))
            volume = volume_da_malha(vert, tris) if calices else sp.volume_da_sapata(edificio, pavimento_id, r)
        except (TypeError, ValueError, ZeroDivisionError, IndexError):
            continue
        zs = [v[2] for v in vert]
        saida += _com_calices(SolidoMalha(f"{sapata.id}:{pavimento_id}:{inst.indice}", sapata.id, "Sapata", pavimento_id,
                                          inst.indice, contorno, (), min(zs), max(zs), True, tuple(vert), tuple(tris),
                                          tuple(ares), (0.72, 0.72, 0.72), 1.0, volume), calices)
    return saida


def _calices(edificio, pavimento_id: str, fundacao) -> tuple:
    """PRE.14b: os cálices do bloco ou da sapata, com os critérios do projeto aberto."""
    from estructo.geometria import solidos_pecas
    from estructo.modelo import calices
    return calices.da_fundacao(edificio, pavimento_id, fundacao, solidos_pecas.criterios_do_projeto)


def _com_calices(base: Prisma, calices) -> list[Prisma]:
    if not calices:
        return [base]
    from estructo.geometria.solidos_calice import com_calices
    return com_calices(base, calices)


def solidos_do_tubulao(edificio, tubulao, pavimento_id: str) -> list[Prisma]:
    """SE.6b1: o tubulão como sólido de revolução fechado (`modelo.tubuloes.malha`), volume exato."""
    from estructo.modelo import pavimento_tipo as pt
    from estructo.modelo import tubuloes as mt
    saida: list[Prisma] = []
    for inst in _instancias(edificio, pavimento_id):
        r = pt.ler(tubulao, pavimento_id, inst.indice)
        try:
            topo = mt.cota_do_topo(r, inst.cota)
            t = mt.geometria(r)
            vert, tris, ares = mt.malha(r, topo)
            contorno = _anti_horario(mt.circulo(r, t.base))
        except (TypeError, ValueError, ZeroDivisionError, IndexError):
            continue
        saida.append(SolidoMalha(f"{tubulao.id}:{pavimento_id}:{inst.indice}", tubulao.id, "Tubulão", pavimento_id, inst.indice, contorno, (),
                                 topo - t.comprimento, topo, True, tuple(vert), tuple(tris), tuple(ares), (0.72, 0.72, 0.72), 1.0, t.volume))
    return saida


def solidos_da_viga_alavanca(edificio, va, pavimento_id: str) -> list[Prisma]:
    """P.6i3a: a viga alavanca como prisma b × h no eixo do pilar da divisa ao equilíbrio
    (`sapatas.eixo_da_viga_alavanca`), topo na cota da planta − desnível."""
    from estructo.modelo import pavimento_tipo as pt
    from estructo.modelo import sapatas as sp
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    saida: list[Prisma] = []
    if pav is None:
        return saida
    for inst in _instancias(edificio, pavimento_id):
        r = pt.ler(va, pavimento_id, inst.indice)
        try:
            eixo = sp.eixo_da_viga_alavanca(edificio, pav, r)
            if eixo is None:
                continue
            (ax, ay), (bx, by) = eixo
            comp = math.hypot(bx - ax, by - ay)
            nx, ny = -(by - ay) / comp * float(r.b) / 2, (bx - ax) / comp * float(r.b) / 2
            topo = inst.cota - float(r.desnivel_topo)
            contorno = _anti_horario(((ax + nx, ay + ny), (ax - nx, ay - ny), (bx - nx, by - ny), (bx + nx, by + ny)))
        except (TypeError, ValueError, ZeroDivisionError):
            continue
        saida.append(Prisma(f"{va.id}:{pavimento_id}:{inst.indice}", va.id, "VigaAlavanca", pavimento_id,
                            inst.indice, contorno, (), topo - float(r.h), topo))
    return saida


def solidos_do_consolo(edificio, consolo, pavimento_id: str) -> list[Prisma]:
    """P.12e1c: o consolo como malha do perfil trapezoidal, encostado na face do pilar ou da viga, em cada ocorrência."""
    from estructo.modelo import consolos as cs
    from estructo.modelo import pavimento_tipo as pt
    from estructo.modelo.muros import volume_da_malha
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    familia = next((f for f in edificio.familias_consolo if f.id == consolo.familia_id), None)
    saida: list[Prisma] = []
    try:
        onde = cs.lugar(edificio, pav, consolo) if pav is not None and familia is not None else None
        if onde is None or familia.volume <= 0.0:
            return saida
        dono = next(x for x in (*edificio.pilares, *pav.vigas) if x.id == consolo.hospedeiro_id)
        base = onde
        for inst in _instancias(edificio, pavimento_id):
            onde = base
            if pt.chave(pavimento_id, inst.indice) in (dono.excecoes or {}):       # a repetição em que o dono é outro
                vista = pt._edificio_da_ocorrencia(edificio, pavimento_id, inst.indice)
                onde = cs.lugar(vista, next(p for p in vista.pavimentos if p.id == pavimento_id), consolo)
                if onde is None:
                    continue
            topo = inst.cota - float(consolo.rebaixo)
            vert, tris, ares = cs.malha(familia, onde, topo)
            if volume_da_malha(vert, tris) < 0:
                tris = tuple(t[::-1] for t in tris)
            saida.append(SolidoMalha(f"{consolo.id}:{pavimento_id}:{inst.indice}", consolo.id, "Consolo", pavimento_id,
                                     inst.indice, _anti_horario(onde.contorno(familia)), (), topo - familia.altura, topo,
                                     True, vert, tris, ares, (0.72, 0.72, 0.72), 1.0, familia.volume))
    except (TypeError, ValueError, ZeroDivisionError):
        return []
    return saida


COMPRIMENTO_ESTACA_VISTA = 1.0     # m: estaca sem comprimento informado aparece com este toco, só na vista


def solidos_do_bloco(edificio, bloco, pavimento_id: str) -> list[Prisma]:
    """Q.2b: o bloco (prisma do contorno, do topo na cota da planta − desnível até o fundo, altura h) e as estacas
    verticais (cilindro de mesma área, D-81, da cabeça no fundo + embutimento para baixo, pelo comprimento ou por um
    toco de 1 m só para a vista). Estaca inclinada ainda não é desenhada (prisma reto só vertical)."""
    from estructo.modelo import blocos as bl
    from estructo.modelo import pavimento_tipo as pt
    saida: list[Prisma] = []
    for inst in _instancias(edificio, pavimento_id):
        r = pt.ler(bloco, pavimento_id, inst.indice)
        try:
            topo = bl.cota_do_topo(r, inst.cota)
            fundo = topo - float(r.altura)
            contorno = _anti_horario(bl.contorno_na_planta(r))
        except (TypeError, ValueError, ZeroDivisionError, IndexError):
            continue
        base = f"{bloco.id}:{pavimento_id}:{inst.indice}"
        calices = _calices(edificio, pavimento_id, r)
        saida += _com_calices(Prisma(base, bloco.id, "Bloco", pavimento_id, inst.indice, contorno, (), fundo, topo), calices)
        for estaca, (x, y) in bl.estacas_na_planta(r):
            try:
                if float(estaca.inclinacao) != 0.0 or not float(estaca.diametro) > 0:
                    continue
                # `encontros` apara a estaca na face do bloco, mas não a da fundação em malha
                cabeca = fundo + (0.0 if calices else float(r.embutimento))
                comp = float(estaca.comprimento) if estaca.comprimento else COMPRIMENTO_ESTACA_VISTA
            except (TypeError, ValueError):
                continue
            saida.append(Prisma(f"{base}:{estaca.id}", bloco.id, "Estaca", pavimento_id, inst.indice,
                                circulo_pilar(x, y, float(estaca.diametro)), (), cabeca - comp, cabeca))
    return saida


def solidos_do_muro(edificio, muro, pavimento_id: str) -> list[Prisma]:
    """P.6c1: a varredura da seção do muro (base, fuste e dente num contorno só) pela linha de referência, uma malha por
    ocorrência (`modelo.muros.malha`); volume exato do poliedro. Cor cinza do concreto, como os outros."""
    from estructo.modelo import muros as mu
    from estructo.modelo import pavimento_tipo as pt
    saida: list[Prisma] = []
    for inst in _instancias(edificio, pavimento_id):
        r = pt.ler(muro, pavimento_id, inst.indice)
        try:
            pecas = mu.malha(r, inst.cota)
            planta = _anti_horario(mu.contorno_da_base(r))
        except (TypeError, ValueError, ZeroDivisionError, IndexError):
            continue
        for nome, vert, tris, ares in pecas:
            zs = [v[2] for v in vert]
            saida.append(SolidoMalha(f"{muro.id}:{pavimento_id}:{inst.indice}:{nome}", muro.id, "Muro", pavimento_id,
                                     inst.indice, planta, (), min(zs), max(zs), True, tuple(vert), tuple(tris),
                                     tuple(ares), (0.72, 0.72, 0.72), 1.0, mu.volume_da_malha(vert, tris)))
    return saida


def solidos_da_cortina(edificio, cortina, pavimento_id: str) -> list[Prisma]:
    """3D da cortina de estacas (pedido do Eng. Rodrigo, 22/11/2026 12h19; D-458): a viga de coroamento (prisma da faixa
    b centrada no eixo, `cortinas.contorno_da_viga`, do topo na cota da planta − dfs até topo − h) e as estacas
    (`cortinas.estacas_em_planta`, cilindro de mesma área como as do bloco, D-81) da face de baixo da viga até o fundo
    da escavação (topo − H) mais um toco de `COMPRIMENTO_ESTACA_VISTA`: a ficha só sai do dimensionamento (P.6h2), e até
    lá o comprimento abaixo da escavação é só de vista (hipótese D-458). Na secante as primárias têm o Ø delas.
    CA3D (Eng. Rodrigo, 11/12/2026, «Concreto completo, sem solo»): a estaca vai até o pé calculado quando a cortina
    está detalhada (o toco só sem cálculo) e a atirantada leva as longarinas, os tirantes (barra, perfuração e bainha
    no livre, bulbo) e as cabeças (`geometria.cortina_3d`)."""
    from estructo.geometria import cortina_3d as c3
    from estructo.modelo import cortinas as ct
    from estructo.modelo import pavimento_tipo as pt
    saida: list[Prisma] = []
    for inst in _instancias(edificio, pavimento_id):
        r = pt.ler(cortina, pavimento_id, inst.indice)
        try:
            topo = ct.cota_do_topo(r, inst.cota)
            fundo_viga = topo - float(r.altura_viga)
            ponta = topo - float(r.altura_escavacao) - COMPRIMENTO_ESTACA_VISTA
            contorno = _anti_horario(ct.contorno_da_viga(r))
            estacas = ct.estacas_em_planta(r)
            pontas = c3.pontas_das_estacas(edificio, r, topo, ponta)
        except (TypeError, ValueError, ZeroDivisionError, IndexError):
            continue
        if not min(pontas, default=ponta) < fundo_viga:
            continue
        base = f"{cortina.id}:{pavimento_id}:{inst.indice}"
        saida.append(Prisma(f"{base}:viga", cortina.id, "Cortina", pavimento_id, inst.indice, contorno, (),
                            fundo_viga, topo))
        for k, e in enumerate(estacas):
            saida.append(Prisma(f"{base}:estaca{k + 1}", cortina.id, "Estaca", pavimento_id, inst.indice,
                                circulo_pilar(e["x"], e["y"], float(e["diametro"])), (),
                                pontas[k] if k < len(pontas) else ponta, fundo_viga))
        try:
            saida += c3.solidos_atirantados(cortina, r, pavimento_id, inst.indice, topo)
        except (TypeError, ValueError, ZeroDivisionError, IndexError, KeyError):
            pass                                 # linha de tirantes inválida: a validação do modelo já avisa
    return saida


def solidos_da_parede(edificio, parede, pavimento_id: str) -> list[Prisma]:
    """PS.3b: parede de concreto (piscina): um prisma por ocorrência e por polígono da projeção; na piscina com fundo,
    um prisma por parte da parede, do fundo da laje embaixo dela ao topo (`piscinas.trechos_no_fundo`). Fora dela,
    pela projeção (`piscinas.planta_da_parede`, com o vazio do anel como furo), do fundo (topo − altura) ao topo
    (cota da planta − dfs)."""
    from estructo.modelo import piscinas as ps
    saida: list[Prisma] = []
    try:
        if ps.validar_parede(parede, "parede"):
            return saida
        contornos, furos = ps.planta_da_parede(parede)
    except (TypeError, ValueError, ZeroDivisionError, IndexError):
        return saida
    pav = next((q for q in edificio.pavimentos if q.id == pavimento_id), None)
    for inst in _instancias(edificio, pavimento_id):
        z0, z1 = ps.cotas_da_parede(parede, inst.cota)
        # na piscina, a parede acompanha a laje de fundo embaixo dela (28/11/2026 16h40): um prisma por parte
        trechos = None if pav is None else ps.trechos_no_fundo(parede, pav, inst.cota)
        if trechos and all(lj is not None for *_x, lj in trechos):
            fundos = {round(fu, 9) for *_x, fu, _lj in trechos}
            if len(fundos) == 1:                       # um fundo só: a projeção inteira (canto sem sobreposição)
                z0 = fundos.pop()
            else:
                for k, (_i, a, b, fundo, _lj) in enumerate(trechos):
                    saida.append(Prisma(f"{parede.id}:{pavimento_id}:{inst.indice}:{k + 1}", parede.id, "Parede",
                                        pavimento_id, inst.indice,
                                        _anti_horario(tuple(ps.retangulo_do_trecho(a, b, float(parede.espessura)))),
                                        (), fundo, z1))
                continue
        for k, c in enumerate(contornos):
            dentro = tuple(f for f in furos if pg.ponto_no_poligono(f[0], c) == pg.DENTRO) if furos else ()
            saida.append(Prisma(f"{parede.id}:{pavimento_id}:{inst.indice}:{k + 1}", parede.id, "Parede",
                                pavimento_id, inst.indice, _anti_horario(c), dentro, z0, z1))
    return saida


def solidos_da_tampa(edificio, piscina, pavimento_id: str) -> list[Prisma]:
    """RS.4: a laje de tampa do reservatório, com as aberturas de inspeção como furos, entre as faces das paredes que
    chegam a ela (o encontro é da parede, sem volume repetido): um prisma por célula. É do próprio reservatório (não há
    laje no pavimento para ela): o sólido leva o ID dele, e escolher a tampa no 3D escolhe o reservatório."""
    from estructo.modelo import piscinas as ps
    if not ps.eh_reservatorio(piscina) or float(piscina.tampa_espessura) <= 0:
        return []
    from estructo.piscinas import analise as an
    from estructo.piscinas.modelo import entrada_da_piscina
    pav = next((q for q in edificio.pavimentos if q.id == pavimento_id), None)
    try:
        entrada = entrada_da_piscina(edificio, pav, piscina)
    except (an.PiscinaInvalida, AttributeError, TypeError, ValueError, ZeroDivisionError, IndexError, KeyError):
        return []                                # dados incompletos: a conferência do reservatório já avisa
    saida: list[Prisma] = []
    for inst in _instancias(edificio, pavimento_id):
        dz = inst.cota - float(pav.cota)
        for t in entrada.tampas:
            furos = [((x - lx / 2, y - ly / 2), (x + lx / 2, y - ly / 2), (x + lx / 2, y + ly / 2),
                      (x - lx / 2, y + ly / 2)) for x, y, lx, ly in t.aberturas]
            paredes = [ps.retangulo_do_trecho(p.p0, p.p1, p.espessura) for p in entrada.paredes
                       if p.z_topo > t.z_fundo + 1e-6]
            for contorno, vazios in _uniao_menos(t.contorno, (), [*paredes, *furos]):
                saida.append(Prisma(f"{piscina.id}:{pavimento_id}:{inst.indice}:tampa{len(saida) + 1}", piscina.id,
                                    "Laje", pavimento_id, inst.indice, _anti_horario(contorno),
                                    tuple(_anti_horario(f) for f in vazios), t.z_fundo + dz, t.z_topo + dz,
                                    nome=f"{piscina.nome} tampa"))
    return saida


def _pilar_na_vista(edificio, pilar) -> list[Prisma]:
    """MET.28: o pilar de aço sem o que a placa de base e a emenda cortam; o cálculo segue com os lances inteiros."""
    prismas = solidos_do_pilar(edificio, pilar)
    if not getattr(edificio, "ligacoes_metalicas", None):
        return prismas
    from estructo.geometria.solidos_metalicos import do_pilar
    return do_pilar(edificio, pilar, prismas)


def solidos_do_elemento(edificio, ident: str) -> list[Prisma]:
    """Prismas de um elemento pelo ID (abertura: os da laje que a hospeda)."""
    for pilar in edificio.pilares:
        if pilar.id == ident:
            return _pilar_na_vista(edificio, pilar)
    for barra in edificio.barras_metalicas:                 # MET.20c
        if barra.id == ident:
            from estructo.geometria.solidos_metalicos import da_barra
            return da_barra(edificio, barra)
    for chapa in edificio.chapas_metalicas:                 # MET.25
        if chapa.id == ident:
            from estructo.geometria.pecas_de_aco import solidos_da_chapa
            from estructo.geometria.pecas_de_aco import concreto_da_bandeja
            return [*solidos_da_chapa(edificio, chapa), *concreto_da_bandeja(edificio, chapa)]
    for grupo in edificio.parafusos_metalicos:
        if grupo.id == ident:
            from estructo.geometria.pecas_de_aco import solidos_dos_parafusos
            return solidos_dos_parafusos(edificio, grupo)
    for pav in edificio.pavimentos:
        for v in pav.vigas:
            if v.id == ident:
                return solidos_da_viga(edificio, v, pav.id)
        for lj in pav.lajes:
            if lj.id == ident:
                return solidos_da_laje_na_vista(edificio, lj, pav.id, pav.aberturas)          # P.14b
        for e in getattr(pav, "escadas", ()):
            if e.id == ident:
                return solidos_da_escada(edificio, e, pav.id)
        for b in getattr(pav, "blocos", ()):
            if b.id == ident:
                return solidos_do_bloco(edificio, b, pav.id)
        for m in getattr(pav, "muros", ()):
            if m.id == ident:
                return solidos_do_muro(edificio, m, pav.id)
        for sap in getattr(pav, "sapatas", ()):            # P.6i3a
            if sap.id == ident:
                return solidos_da_sapata(edificio, sap, pav.id)
        for tub in getattr(pav, "tubuloes", ()):           # SE.6b1
            if tub.id == ident:
                return solidos_do_tubulao(edificio, tub, pav.id)
        for va in getattr(pav, "vigas_alavanca", ()):
            if va.id == ident:
                return solidos_da_viga_alavanca(edificio, va, pav.id)
        for c in getattr(pav, "cortinas", ()):              # D-458
            if c.id == ident:
                return solidos_da_cortina(edificio, c, pav.id)
        for c in getattr(pav, "consolos", ()):              # P.12e1c
            if c.id == ident:
                return solidos_do_consolo(edificio, c, pav.id)
        for par in getattr(pav, "paredes", ()):             # PS.3b
            if par.id == ident:
                return solidos_da_parede(edificio, par, pav.id)
        for pis in getattr(pav, "piscinas", ()):            # RS.4
            if pis.id == ident:
                return solidos_da_tampa(edificio, pis, pav.id)
    return []


# --- P.14b: enchimentos e cubetas na vista 3D ------------------------------------------------------------------------
def _uniao_menos(contorno, furos, cortadores) -> list[tuple[tuple, tuple]]:
    """`contorno` (com `furos`) menos a união dos `cortadores`, em planta (Clipper, como `encontros.recortar`)."""
    import pyclipper
    from estructo.geometria import encontros as enc
    pc = pyclipper.Pyclipper()
    pc.AddPath(enc._int(contorno), pyclipper.PT_SUBJECT, True)
    for f in furos:
        pc.AddPath(enc._int(f), pyclipper.PT_SUBJECT, True)
    for c in cortadores:
        pc.AddPath(enc._int(c), pyclipper.PT_CLIP, True)
    arvore = pc.Execute2(pyclipper.CT_DIFFERENCE, pyclipper.PFT_EVENODD, pyclipper.PFT_NONZERO)
    pedacos = [(c, f) for c, f in enc._pedacos(arvore) if pg.area(c) - sum(pg.area(x) for x in f) > enc.AREA_MINIMA]
    pedacos.sort(key=lambda cf: min(cf[0]))
    return pedacos


def tipo_do_enchimento(laje) -> str:
    """"Enchimento" quando o vazio fica cheio de material (EPS, cerâmica: peso do enchimento > 0, ou a treliçada, que
    sempre leva o bloco) e "Cubeta" quando é a fôrma recuperável (vazio sem material): a vista desenha a cubeta
    transparente, para as nervuras aparecerem por baixo."""
    n = laje.nervura
    if n is not None and (n.peso_enchimento > 0 or laje.tipo == "Treliçada"):
        return "Enchimento"
    return "Cubeta"


def solidos_dos_enchimentos(edificio, laje, pavimento_id: str) -> list[Prisma]:
    """P.14b: um prisma por vazio da laje e por ocorrência, só para a vista. Planta: a pegada do vazio (a maior das
    faces, `enchimentos.contorno_da_cubeta`; o tronco de pirâmide da cubeta fica como prisma reto, simplificado como
    os outros sólidos, ADR-0006). Cotas: do fundo da laje (topo − espessura) ao fundo da capa (topo − capa). O ID do
    elemento é o da cubeta (`<laje>#cubeta:<k>`): a seleção no 3D é a mesma da planta."""
    from estructo.modelo import enchimentos as en
    from estructo.modelo import pavimento_tipo as pt
    saida: list[Prisma] = []
    for inst in _instancias(edificio, pavimento_id):
        lj = pt.ler(laje, pavimento_id, inst.indice)
        if len(lj.contorno) < 3 or lj.nervura is None:
            continue
        topo = inst.cota - _desnivel_auxiliar(edificio, pavimento_id, lj) - lj.rebaixo
        z0, z1 = topo - lj.espessura, topo - lj.nervura.capa
        if z1 - z0 <= 1e-6:
            continue
        tipo = tipo_do_enchimento(lj)
        for ident, contorno in en.pegadas_da_laje(lj):
            saida.append(Prisma(f"{ident}:{pavimento_id}:{inst.indice}", ident, tipo, pavimento_id, inst.indice,
                                _anti_horario(contorno), (), z0, z1, topo_coberto=True))
    return saida


def _estacas_do_radier(laje, prismas) -> list[Prisma]:
    """SE.5b: as estacas do radier, como as do bloco, uma vez em cada ocorrência da laje (`prismas`)."""
    from estructo.modelo import pavimento_tipo as pt
    return [Prisma(f"{p.id}:{e.id}", laje.id, "Estaca", p.pavimento_id, p.ocorrencia, circulo_pilar(e.x, e.y, e.diametro), (),
                   p.z0 + e.embutimento - (e.comprimento or COMPRIMENTO_ESTACA_VISTA), p.z0 + e.embutimento)
            for p in prismas for e in pt.ler(laje, p.pavimento_id, p.ocorrencia).estacas]


def solidos_da_laje_na_vista(edificio, laje, pavimento_id: str, aberturas: Sequence = ()) -> list[Prisma]:
    """P.14b: a laje como a vista 3D a desenha. Maciça (ou nervurada sem vazios): igual a `solidos_da_laje`. Com
    vazios: a capa (topo − capa ao topo, o contorno inteiro) e as nervuras (do fundo ao fundo da capa, o contorno menos
    as pegadas dos vazios), mais os prismas dos vazios (`solidos_dos_enchimentos`). O peso próprio continua pelo
    `solidos_da_laje` menos o volume dos vazios (`cargas.somatorios`); isto é só desenho. VI.10e4: a rampa sai inclinada."""
    base = solidos_da_laje(edificio, laje, pavimento_id, aberturas)
    if tem_rampa(laje):
        base = [na_inclinacao(edificio, laje, p) for p in base]
    if laje.nervura is not None and laje.nervura.paineis:            # PRE.8: painéis alveolares
        from estructo.geometria import solidos_alveolares
        return solidos_alveolares.solidos(laje, base)
    estacas = _estacas_do_radier(laje, base)
    vazios = solidos_dos_enchimentos(edificio, laje, pavimento_id)
    if not vazios:
        return base + estacas
    saida: list[Prisma] = []
    for p in base:
        dela = [v.contorno for v in vazios if v.ocorrencia == p.ocorrencia]
        capa = next(v.z1 for v in vazios if v.ocorrencia == p.ocorrencia) if dela else None
        if capa is None or not (p.z0 < capa < p.z1):
            saida.append(p)
            continue
        saida.append(replace(p, z0=capa))
        for k, (contorno, furos) in enumerate(_uniao_menos(p.contorno, p.furos, dela), start=1):
            saida.append(replace(p, id=f"{p.id}:nervuras:{k}", contorno=_anti_horario(contorno),
                                 furos=tuple(_anti_horario(f) for f in furos), z1=capa, topo_coberto=True))
    return saida + vazios + estacas


def solidos_do_edificio(edificio) -> dict[str, list[Prisma]]:
    """Elemento → prismas, para o edifício inteiro."""
    from estructo.prioridade import ceder                  # M11: noutra linha, cede a vez à tela entre pavimentos
    saida: dict[str, list[Prisma]] = {}
    for pilar in edificio.pilares:
        saida[pilar.id] = _pilar_na_vista(edificio, pilar)
    if edificio.barras_metalicas:                           # MET.20c
        from estructo.geometria.solidos_metalicos import da_barra
        from estructo.modelo.ligacoes_modelo import dos_perfis
        ligadas = dos_perfis(edificio)
        saida.update((b.id, da_barra(edificio, b, ligadas)) for b in edificio.barras_metalicas)
    if edificio.chapas_metalicas or edificio.parafusos_metalicos:            # MET.25
        from estructo.geometria import pecas_de_aco as pa
        with pa.lendo(edificio):
            saida.update((c.id, [*pa.solidos_da_chapa(edificio, c), *pa.concreto_da_bandeja(edificio, c)]) for c in edificio.chapas_metalicas)
            saida.update((g.id, pa.solidos_dos_parafusos(edificio, g)) for g in edificio.parafusos_metalicos)
    for pav in edificio.pavimentos:
        ceder()
        for v in pav.vigas:
            saida[v.id] = solidos_da_viga(edificio, v, pav.id)
        for lj in pav.lajes:
            ceder()
            saida[lj.id] = solidos_da_laje_na_vista(edificio, lj, pav.id, pav.aberturas)   # P.14b
        for e in getattr(pav, "escadas", ()):            # K.9b1
            saida[e.id] = solidos_da_escada(edificio, e, pav.id)
        for b in getattr(pav, "blocos", ()):             # Q.2b
            saida[b.id] = solidos_do_bloco(edificio, b, pav.id)
        for m in getattr(pav, "muros", ()):              # P.6c1
            saida[m.id] = solidos_do_muro(edificio, m, pav.id)
        for sap in getattr(pav, "sapatas", ()):          # P.6i3a
            saida[sap.id] = solidos_da_sapata(edificio, sap, pav.id)
        for tub in getattr(pav, "tubuloes", ()):         # SE.6b1
            saida[tub.id] = solidos_do_tubulao(edificio, tub, pav.id)
        for va in getattr(pav, "vigas_alavanca", ()):
            saida[va.id] = solidos_da_viga_alavanca(edificio, va, pav.id)
        for c in getattr(pav, "cortinas", ()):           # D-458
            saida[c.id] = solidos_da_cortina(edificio, c, pav.id)
        for c in getattr(pav, "consolos", ()):           # P.12e1c
            saida[c.id] = solidos_do_consolo(edificio, c, pav.id)
        for par in getattr(pav, "paredes", ()):          # PS.3b
            saida[par.id] = solidos_da_parede(edificio, par, pav.id)
        for pis in getattr(pav, "piscinas", ()):         # RS.4: a tampa do reservatório
            if tampa := solidos_da_tampa(edificio, pis, pav.id):
                saida[pis.id] = tampa
    return saida
