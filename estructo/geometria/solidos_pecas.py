"""As vigas pré-moldadas como a vista 3D as mostra (PRE.4c, D-2789): a peça com o comprimento, a seção e o dente reais, e o
concreto moldado no local por cima (capa e mesa). Sem Qt.

Só a vista (3D, perspectivas, IFC e viewer) usa estes sólidos: quantitativos e cortes continuam nos prismas b × h de
`geometria.solidos`; o peso próprio sai da mesma seção, por `modelo.peso_pecas` (PRE.6d). A peça é uma malha fechada, a seção
varrida ao longo do eixo; a capa são prismas do tipo
«Capa». `recortar` faz os encontros delas, à parte dos de `encontros`: a laje perde, em cada faixa de cotas, a planta da peça
e a da capa; a capa para nos pilares, nas vigas moldadas no local e nas peças vizinhas.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from functools import lru_cache

from estructo.geometria import poligonos as pg
from estructo.geometria.solidos import Prisma, SolidoMalha, _anti_horario

CAPA = "Capa"
TOL = 1e-6                          # m, também a grade dos pontos da seção
QUINA_EIXO = math.radians(10.0)     # giro mínimo do eixo para haver aresta (viga em curva não tem)
LASCA = 1e-4                        # m, meia largura do que sobra de um recorte e não é concreto
ALCANCE = 0.50                      # m em volta do eixo: o que muda ali pode mudar a ponta da peça
COSSENO_MITRA = -0.8                # dobra mais fechada que isso: sem esquadria
# os critérios do projeto aberto (a janela principal atualiza, como o estilo do 3D): a cena só conhece o edifício. Num
# processo à parte, sem eles, a folga é a de fábrica
criterios_do_projeto: tuple = ()


@dataclass(frozen=True)
class PecaNaVista(SolidoMalha):
    """A viga pré-moldada. `faixas`: (planta, z0, z1) do que ela ocupa, de face a face dos apoios, para o recorte das
    lajes; a laje apoiada na aba do T invertido encosta na alma, não na borda da aba."""
    cor: tuple | None = None        # a do estilo, como as outras vigas
    faixas: tuple = field(default=(), kw_only=True)


@dataclass(frozen=True)
class CapaNaVista(Prisma):
    """Um trecho do concreto moldado no local sobre a peça."""


# --- edifício -------------------------------------------------------------------------------------------------------
def solidos_do_edificio(edificio) -> dict[str, list[Prisma]]:
    """Os de `solidos.solidos_do_edificio`, com as vigas pré-moldadas reais no edifício pré-moldado."""
    from estructo.geometria import solidos as so
    from estructo.geometria.solidos_fechamento import de_fechamentos
    saida = so.solidos_do_edificio(edificio)
    if edificio.conjuntos_metalicos:
        saida.update(de_fechamentos(edificio))               # AS.9a: telhas e painéis
    for ident, pecas in das_vigas(edificio).items():
        saida[ident] = com_as_pecas(saida.get(ident, []), pecas)
    return saida


def com_as_pecas(simples: list[Prisma], pecas: list[Prisma]) -> list[Prisma]:
    """Os prismas simples da viga com as peças no lugar deles nas repetições em que ela é pré-moldada; nas outras
    (exceção «Moldada no local», viga sem apoio) valem os simples."""
    trocadas = {(p.pavimento_id, p.ocorrencia) for p in pecas}
    return sorted([p for p in simples if (p.pavimento_id, p.ocorrencia) not in trocadas] + pecas,
                  key=lambda p: p.ocorrencia) if pecas else simples


def _em_alguma_repeticao(viga) -> bool:
    """Pré-moldada na planta ou só na exceção de uma repetição."""
    return not viga.moldada_no_local or any(x.get("moldada_no_local") is False for x in (viga.excecoes or {}).values())


def das_vigas(edificio, somente=None) -> dict[str, list[Prisma]]:
    """Viga pré-moldada (ou de aço) → a peça de cada vão e a capa, em cada repetição. A viga sem apoio ou sem seção (que a
    consistência acusa) fica de fora: vale o prisma simples dela."""
    from estructo.modelo import pecas_pre_moldadas as pc
    from estructo.modelo.pre_moldado import e_pre_moldado
    from estructo.geometria import solidos_metalicos
    saida: dict[str, list[Prisma]] = solidos_metalicos.das_vigas(edificio, somente)            # MET.20b
    if not e_pre_moldado(edificio):
        return saida
    folga = pc._criterio("pre_moldados_folga_viga", edificio, criterios_do_projeto)
    for pav in edificio.pavimentos:                          # `somente` lê a planta uma vez para todas as pedidas
        if not any(_em_alguma_repeticao(v) and v.id not in saida and (somente is None or v.id in somente) for v in pav.vigas):
            continue
        cotas = {i.indice: i.cota for i in edificio.instancias_de(pav.id)}
        lidas: dict[int, tuple] = {}                         # as repetições sem exceção leem a mesma planta
        for vista, planta, terminam, indices in pc.leituras(edificio, pav):
            if id(vista) not in lidas:
                lidas[id(vista)] = (vista, pc.entradas_da_planta(vista, planta, terminam, somente))
            recebem = pc.que_recebem(vista, planta, terminam)
            for viga, entrada, _recebem, auxiliar in lidas[id(vista)][1]:
                if viga.perfil:
                    continue
                entrada = pc.com_as_vigas_de_apoio(viga, entrada, recebem, auxiliar)
                vaos = pc.vaos_da_viga(viga, entrada, recebem, folga, auxiliar)
                lista = [p for n, vao in enumerate(vaos, 1) if (p := _peca(viga, entrada, pav.id, n, vao)) is not None]
                if lista:
                    lista += _capa(viga, entrada, pav.id, vaos)
                    for k in indices:                        # a mesma geometria em cada repetição, na cota dela
                        saida.setdefault(viga.id, []).extend(_na_repeticao(p, k, cotas[k] - auxiliar) for p in lista)
    return saida


def na_planta(vista, planta, terminam, folga: float) -> dict[tuple[str, int], tuple[tuple, tuple]]:
    """{(viga, número da peça ao longo dela): (borda direita, borda esquerda)} das peças em planta, cada borda da ponta inicial à final, de uma
    das leituras da planta (`pecas_pre_moldadas.leituras`)."""
    from estructo.modelo import pecas_pre_moldadas as pc
    saida, recebem = {}, pc.que_recebem(vista, planta, terminam)
    for viga, entrada, _recebem, auxiliar in pc.entradas_da_planta(vista, planta, terminam):
        entrada = pc.com_as_vigas_de_apoio(viga, entrada, recebem, auxiliar)
        eixo = _Eixo(viga, entrada)
        for n, (_p, _q, x0, x1, dentes, _fora) in enumerate(pc.vaos_da_viga(viga, entrada, recebem, folga, auxiliar), 1):
            trechos = pc.trechos_no_eixo(viga, entrada, x0, x1, dentes)
            if trechos:
                ss = [x0, *eixo.vertices(x0, x1), x1]
                u0, u1 = min(t.u0 for t in trechos), max(t.u1 for t in trechos)
                saida[viga.id, n] = tuple(eixo.planta(s, u0) for s in ss), tuple(eixo.planta(s, u1) for s in ss)
    return saida


def vigas_perto(edificio, prismas) -> set[str]:
    """As vigas pré-moldadas e as de aço cujo eixo passa junto destes pilares e vigas: a ponta da peça depende da face deles."""
    from estructo.modelo.pre_moldado import e_pre_moldado
    from estructo.geometria import solidos_metalicos
    caixas = [p.caixa for p in prismas if p.tipo in ("Pilar", "Viga")] if e_pre_moldado(edificio) else []
    saida = solidos_metalicos.perto(edificio, prismas)
    for v in (v for pav in edificio.pavimentos for v in pav.vigas if caixas and v.pontos and _em_alguma_repeticao(v)):
        xs, ys = zip(*v.pontos)
        x0, y0, x1, y1 = min(xs) - ALCANCE, min(ys) - ALCANCE, max(xs) + ALCANCE, max(ys) + ALCANCE
        if any(c[0] < x1 and x0 < c[3] and c[1] < y1 and y0 < c[4] for c in caixas):
            saida.add(v.id)
    return saida


def _na_repeticao(p: Prisma, k: int, cota: float) -> Prisma:
    """`p`, montado no nível zero, na repetição `k` do pavimento."""
    viga, pavimento, _zero, parte = p.id.rsplit(":", 3)
    novo = {"id": f"{viga}:{pavimento}:{k}:{parte}", "ocorrencia": k, "z0": p.z0 + cota, "z1": p.z1 + cota}
    if isinstance(p, SolidoMalha):
        novo["vertices"] = tuple((x, y, z + cota) for x, y, z in p.vertices)
    if isinstance(p, PecaNaVista):
        novo["faixas"] = tuple((planta, z0 + cota, z1 + cota) for planta, z0, z1 in p.faixas)
    return replace(p, **novo)


# --- a peça ---------------------------------------------------------------------------------------------------------
class _Eixo:
    """A posição no espaço de (s, u, v): s ao longo do eixo lançado (na rampa, em verdadeira grandeza), u à esquerda e v
    para cima. Nos vértices do eixo a seção fica na esquadria."""

    def __init__(self, viga, entrada) -> None:
        from estructo.modelo.pecas_pre_moldadas import _topo
        self.pontos = [p for k, p in enumerate(entrada.eixo) if not k or math.dist(p, entrada.eixo[k - 1]) > pg.TOL]
        self.k = 1.0 / math.cos(entrada.inclinacao) if entrada.inclinacao else 1.0
        self.s = [0.0]
        for a, b in zip(self.pontos, self.pontos[1:]):
            self.s.append(self.s[-1] + math.dist(a, b) * self.k)
        self.normais = [(-(b[1] - a[1]) / math.dist(a, b), (b[0] - a[0]) / math.dist(a, b))
                        for a, b in zip(self.pontos, self.pontos[1:])]
        self.topo = (lambda s: -_topo(viga, entrada, s)) if entrada.inclinacao else (lambda _s: 0.0)

    def vertices(self, s0: float, s1: float) -> list[float]:
        return [s for s in self.s[1:-1] if s0 + TOL < s < s1 - TOL]

    def dobra(self, s: float) -> bool:
        """Há mudança de direção que apareça em `s`."""
        i = self._vertice(s)
        if i is None:
            return False
        (ax, ay), (bx, by) = self.normais[i - 1], self.normais[i]
        return abs(math.atan2(ax * by - ay * bx, ax * bx + ay * by)) > QUINA_EIXO

    def _vertice(self, s: float) -> int | None:
        return next((i for i in range(1, len(self.s) - 1) if abs(self.s[i] - s) <= TOL), None)

    def planta(self, s: float, u: float) -> tuple[float, float]:
        i = self._vertice(s)
        if i is not None:
            (x, y), (ax, ay), (bx, by) = self.pontos[i], self.normais[i - 1], self.normais[i]
            c = ax * bx + ay * by
            if c > COSSENO_MITRA:
                return x + u * (ax + bx) / (1.0 + c), y + u * (ay + by) / (1.0 + c)
        j = max(sum(1 for x in self.s[1:-1] if x < s - TOL), 0)
        (x, y), (nx, ny) = self.pontos[j], self.normais[j]
        d = (s - self.s[j]) / self.k
        return x + ny * d + nx * u, y - nx * d + ny * u

    def ponto(self, s: float, u: float, v: float) -> tuple[float, float, float]:
        return (*self.planta(s, u), self.topo(s) + v * self.k)

    def tira(self, s0: float, s1: float, u0: float, u1: float) -> tuple:
        """A planta de uma faixa de largura constante."""
        ss = [s0, *self.vertices(s0, s1), s1]
        return _anti_horario([self.planta(s, u0) for s in ss] + [self.planta(s, u1) for s in reversed(ss)])


def _peca(viga, entrada, pavimento_id: str, n: int, vao) -> PecaNaVista | None:
    """No nível zero da planta, repetição 0 (`_na_repeticao` leva à cota)."""
    from estructo.modelo.pecas_pre_moldadas import trechos_no_eixo
    p, q, x0, x1, dentes, _fora = vao
    trechos = trechos_no_eixo(viga, entrada, x0, x1, dentes)
    if not trechos:
        return None
    eixo = _Eixo(viga, entrada)
    secoes = [(x0 + t.s0, x0 + t.s1, _na_grade(t.poligono)) for t in trechos]
    vertices, triangulos, arestas = _malha(eixo, secoes)
    zs = [v[2] for v in vertices]
    u0, u1 = min(u for *_s, c in secoes for u, _v in c), max(u for *_s, c in secoes for u, _v in c)
    faixas = []
    for k, (s0, s1, contorno) in enumerate(secoes):
        # na folga da ponta a laje também não entra: vai até a face do apoio, como na viga moldada no local
        s0, s1 = p.s if k == 0 else s0, q.s if k == len(secoes) - 1 else s1
        faixas += [(eixo.tira(s0, s1, a, b), *_cotas(eixo, s0, s1, v0, v1)) for a, b, v0, v1 in _larguras(contorno)]
    return PecaNaVista(f"{viga.id}:{pavimento_id}:0:{n}", viga.id, "Viga", pavimento_id, 0,
                       eixo.tira(x0, x1, u0, u1), (), min(zs), max(zs), vertices=vertices, triangulos=triangulos,
                       arestas=arestas, volume_exato=_volume((vertices, triangulos)), nome=str(getattr(viga, "nome", "") or ""),
                       faixas=tuple(faixas))


def _volume(malha) -> float:
    """m³, medido do centro da malha: em coordenadas de satélite a conta direta perde casas."""
    from estructo.modelo.muros import volume_da_malha
    vertices, triangulos = malha[:2]
    centro = tuple(sum(v[i] for v in vertices) / len(vertices) for i in range(3))
    return volume_da_malha([tuple(v[i] - centro[i] for i in range(3)) for v in vertices], triangulos)


def _cotas(eixo: _Eixo, s0: float, s1: float, v0: float, v1: float) -> tuple[float, float]:
    return (min(eixo.topo(s0), eixo.topo(s1)) + v0 * eixo.k, max(eixo.topo(s0), eixo.topo(s1)) + v1 * eixo.k)


def _na_grade(contorno) -> list[tuple[float, float]]:
    """A seção em µm: pontos iguais de trechos vizinhos ficam iguais mesmo. Anti-horária."""
    pts = [(round(u, 6), round(v, 6)) for u, v in contorno]
    return pts if pg.area_assinada(pts) > 0 else pts[::-1]


def _larguras(contorno) -> list[tuple[float, float, float, float]]:
    """(u0, u1, v0, v1): a largura que a seção ocupa entre cada dois níveis dos vértices dela."""
    niveis = sorted({v for _u, v in contorno})
    saida = []
    for v0, v1 in zip(niveis, niveis[1:]):
        us = [a[0] + (b[0] - a[0]) * (v - a[1]) / (b[1] - a[1]) for a, b in zip(contorno, [*contorno[1:], contorno[0]])
              for v in (v0, v1) if min(a[1], b[1]) <= v0 and max(a[1], b[1]) >= v1]
        if us:
            saida.append((min(us), max(us), v0, v1))
    return saida


def _malha(eixo: _Eixo, secoes, linhas=None, tampas=None) -> tuple[tuple, tuple, tuple]:
    """`secoes`: [(s0, s1, seção)] ou, quando ela muda de s0 a s1 com os mesmos vértices, [(s0, s1, seção em s0, seção em s1)]. Devolve (vértices, triângulos para fora, arestas) da seção varrida. No encontro de dois trechos só fica a parte da face
    que um tem a mais que o outro, com os mesmos pontos dos dois lados: a malha é fechada e o corte passa por ela. `linhas`: no perfil de aço, os vértices que,
    além das quinas, têm aresta ao longo da peça (MET.33); sem elas, todos têm. `tampas`: quem triangula as faces das pontas."""
    from estructo.geometria.malha3d import _quinas
    from estructo.geometria.triangulacao import triangular
    indice: dict[tuple, int] = {}
    vertices: list[tuple] = []
    triangulos: list[tuple] = []
    arestas: dict[tuple, None] = {}

    def no(s: float, p) -> int:
        chave = (round(s, 6), p)
        if chave not in indice:
            indice[chave] = len(vertices)
            vertices.append(tuple(map(float, eixo.ponto(s, *p))))
        return indice[chave]

    def aresta(a: int, b: int) -> None:
        arestas.setdefault((min(a, b), max(a, b)))

    encontros = [_encontro(None, secoes[0][2])] + [_encontro(a[-1], b[2]) for a, b in zip(secoes, secoes[1:])]
    encontros.append(_encontro(secoes[-1][-1], None))
    planos = [secoes[0][0], *(x[1] for x in secoes)]
    for s, (pontos, faces) in zip(planos, encontros):
        bordas: dict[tuple, int] = {}
        for contorno, furos, sentido in faces:            # sentido +1: a face olha para o fim da peça
            planta, tris = (tampas or triangular)(contorno, furos)
            for a, b, c in tris:
                a, b, c = (no(s, tuple(planta[i])) for i in (a, b, c))
                # (s, u, v) é direto: o anti-horário em (u, v) olha para o fim
                triangulos.append((a, b, c) if sentido > 0 else (a, c, b))
            for anel in (contorno, *furos):
                for a, b in zip(anel, [*anel[1:], anel[0]]):
                    chave = (min(a, b), max(a, b), sentido)
                    bordas[chave] = bordas.get(chave, 0) + 1
        for (a, b, _sentido), vezes in bordas.items():
            if vezes == 1:
                aresta(no(s, a), no(s, b))
    for k, (s0, s1, contorno, *no_fim) in enumerate(secoes):
        estacoes = [s0, *eixo.vertices(s0, s1), s1]
        fim = no_fim[0] if no_fim else contorno
        for a, b, a1, b1, quina in zip(contorno, [*contorno[1:], contorno[0]], fim, [*fim[1:], fim[0]], [True] * len(contorno) if linhas is None else _quinas(contorno)):
            for j, (x, y) in enumerate(zip(estacoes, estacoes[1:])):
                antes = _no_lado(a, b, encontros[k][0] if j == 0 else ())
                depois = _no_lado(a1, b1, encontros[k + 1][0] if j == len(estacoes) - 2 else ())
                baixo, cima = [no(x, p) for p in antes], [no(y, p) for p in depois]
                i = m = 0
                volta = a[0] > b[0]          # a mesma diagonal em cima e embaixo: na esquadria da rampa a face empena
                while i < len(baixo) - 1 or m < len(cima) - 1:
                    if m == len(cima) - 1 or (i < len(baixo) - 1 and i * (len(cima) - 1) + volta <= m * (len(baixo) - 1)):
                        triangulos.append((baixo[i], baixo[i + 1], cima[m]))
                        i += 1
                    else:
                        triangulos.append((baixo[i], cima[m + 1], cima[m]))
                        m += 1
                if quina or a in linhas:
                    aresta(baixo[0], cima[0])
                if j and eixo.dobra(x):
                    aresta(baixo[0], baixo[-1])
    return tuple(vertices), tuple(triangulos), tuple(arestas)


def _encontro(antes, depois) -> tuple[list, list]:
    """(pontos do plano, faces (contorno, furos, sentido)) entre dois trechos; None: a peça começa ou acaba ali."""
    if antes is None or depois is None:
        so = antes or depois
        return list(so), [(so, [], 1 if depois is None else -1)]
    if antes == depois:
        return list(antes), []
    import shapely
    from shapely.geometry import LineString, Polygon
    a, b = Polygon(antes), Polygon(depois)
    linhas = shapely.union(LineString([*antes, antes[0]]), LineString([*depois, depois[0]]), grid_size=TOL)
    pontos, faces = set(antes) | set(depois), []
    for celula in shapely.get_parts(shapely.polygonize(shapely.get_parts(linhas))):
        dentro = celula.representative_point()
        em_a, em_b = a.contains(dentro), b.contains(dentro)
        if em_a == em_b:
            continue
        aneis = [_na_grade(list(anel.coords)[:-1]) for anel in (celula.exterior, *celula.interiors)]
        pontos.update(p for anel in aneis for p in anel)
        faces.append((aneis[0], aneis[1:], 1 if em_a else -1))
    return list(pontos), faces


def _no_lado(a, b, pontos) -> list:
    """O lado a → b com os pontos que caem nele, na ordem."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    comp = math.hypot(dx, dy)
    meio = []
    for p in pontos:
        t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / comp
        if TOL < t < comp - TOL and abs((p[0] - a[0]) * dy - (p[1] - a[1]) * dx) / comp <= 2 * TOL:
            meio.append((t, p))
    return [a, *(p for _t, p in sorted(meio)), b]


# --- a capa ---------------------------------------------------------------------------------------------------------
def _capa(viga, entrada, pavimento_id: str, vaos) -> list[Prisma]:
    """O concreto moldado no local, na viga inteira: passa sobre os apoios do meio e para no pilar pelo recorte. Na rampa,
    malhas de vão em vão, de face a face dos apoios."""
    from estructo.geometria.secao_composta import faixas_da_capa
    from estructo.geometria.secoes_pecas import altura_da_capa
    from estructo.modelo.pecas_pre_moldadas import trechos_no_eixo
    if altura_da_capa(viga) <= TOL:
        return []
    eixo = _Eixo(viga, entrada)
    s0, s1 = -entrada.pontas[0], entrada.comprimento + entrada.pontas[1]
    tramos = [(p.s, q.s) for p, q, *_ in vaos] if entrada.inclinacao else [(s0, s1)]
    partes: list[tuple] = []                                 # (s0, s1, u0, u1, v0, v1), as iguais seguidas juntas
    for de, ate in tramos:
        for t in trechos_no_eixo(viga, entrada, de, ate):
            partes += [(de + t.s0, de + t.s1, *f) for f in faixas_da_capa(viga, t.poligono)]
    saida: list[Prisma] = []
    for n, (a, b, u0, u1, v0, v1) in enumerate(_seguidas(partes), 1):
        ident = f"{viga.id}:{pavimento_id}:0:capa{n}"
        z0, z1 = _cotas(eixo, a, b, v0, v1)
        base = (ident, viga.id, CAPA, pavimento_id, 0, eixo.tira(a, b, u0, u1), (), z0, z1)
        nome = str(getattr(viga, "nome", "") or "")
        if entrada.inclinacao:
            malha = _malha(eixo, [(a, b, _na_grade([(u0, v0), (u1, v0), (u1, v1), (u0, v1)]))])
            saida.append(SolidoMalha(*base, vertices=malha[0], triangulos=malha[1], arestas=malha[2], cor=None,
                                     volume_exato=_volume(malha), nome=nome))
        else:
            saida.append(CapaNaVista(*base, nome=nome))
    return saida


def _seguidas(partes: list[tuple]) -> list[tuple]:
    saida: list[tuple] = []
    for p in partes:
        k = next((k for k, q in enumerate(saida) if abs(q[1] - p[0]) <= TOL
                  and max(abs(x - y) for x, y in zip(q[2:], p[2:])) <= TOL), None)
        if k is None:
            saida.append(p)
        else:
            saida[k] = (saida[k][0], p[1], *p[2:])
    return saida


# --- encontros ------------------------------------------------------------------------------------------------------
def tem_pecas(prismas) -> bool:
    return not {PecaNaVista, CapaNaVista}.isdisjoint(map(type, prismas))


def ocupado(prismas) -> list[Prisma]:
    """O que as peças destes prismas tiram dos outros: vai até a face do apoio, além da ponta delas. Para achar os vizinhos
    a refazer."""
    return [Prisma(p.id, p.elemento_id, p.tipo, p.pavimento_id, p.ocorrencia, planta, (), z0, z1)
            for p in prismas if isinstance(p, PecaNaVista) for planta, z0, z1 in p.faixas]


def e_da_peca(p) -> bool:
    return isinstance(p, (PecaNaVista, CapaNaVista)) or p.tipo == CAPA


def recortar(saida: dict[str, list[Prisma]], prismas, somente=None) -> None:
    """Põe em `saida` (os outros sólidos, já recortados entre si) as peças e as capas, e tira das lajes e das
    vigas moldadas no local o que elas ocupam: a peça já está lá quando o concreto delas é lançado."""
    from estructo.geometria import encontros as enc
    pecas = [p for p in prismas if isinstance(p, PecaNaVista)]
    capas = sorted((p for p in prismas if isinstance(p, CapaNaVista)), key=enc._ordem)
    das_pecas = [(p.elemento_id, *f) for p in pecas for f in p.faixas]
    das_capas = [(p.elemento_id, p.contorno, p.z0, p.z1) for p in capas]
    param = [(p.elemento_id, p.contorno, p.z0, p.z1) for p in prismas if p.tipo in ("Pilar", "Viga") and not e_da_peca(p)]
    param = _Cortadores([*param, *das_pecas, *das_capas])     # as capas no fim: cada uma para nas anteriores
    das_lajes, das_moldadas = _Cortadores(das_pecas + das_capas), _Cortadores(das_pecas)
    cortam = {"Laje": das_lajes, "Enchimento": das_lajes, "Cubeta": das_lajes, "Viga": das_moldadas}
    antes_das_capas = len(param.lista) - len(das_capas)
    for p in prismas:
        if isinstance(p, PecaNaVista) and (somente is None or p.elemento_id in somente):
            saida.setdefault(p.elemento_id, []).append(p)
    for k, p in enumerate(capas):
        if somente is None or p.elemento_id in somente:
            corta = [c for c in param.perto(p, antes_das_capas + k) if c[0] != p.elemento_id]
            saida.setdefault(p.elemento_id, []).extend(_por_faixas(p, corta))
    for p in prismas:                                        # a capa da rampa não é recortada
        if p.tipo == CAPA and isinstance(p, SolidoMalha) and (somente is None or p.elemento_id in somente):
            saida.setdefault(p.elemento_id, []).append(p)
    mudaram: dict[str, list[Prisma]] = {}
    for ident, lista in saida.items():
        nova = [q for p in lista for q in (_por_faixas(p, cortam[p.tipo].perto(p))
                                           if p.tipo in cortam and not e_da_peca(p) else [p])]
        if len(nova) != len(lista) or any(a is not b for a, b in zip(nova, lista)) or any(p.tipo == CAPA for p in nova):
            mudaram[ident] = saida[ident] = nova
    enc.marcar_emendas(mudaram, None)                        # sem linha entre as faixas de uma mesma laje


class _Cortadores:
    """Os cortadores (elemento, planta, z0, z1) com as caixas num vetor só: a obra grande tem milhares deles."""

    def __init__(self, lista: list[tuple]) -> None:
        import numpy as np
        from estructo.geometria.encontros import _caixa_contorno
        self.lista = lista
        self.caixas = np.array([(*_caixa_contorno(c[1]), c[2], c[3]) for c in lista], dtype=float).reshape(-1, 6).T

    def perto(self, p: Prisma, ate: int | None = None) -> list[tuple]:
        """Os que tocam a caixa de `p`, na ordem; `ate`: só os primeiros."""
        from estructo.geometria.encontros import _caixa_guardada
        x0, y0, x1, y1, z0, z1 = self.caixas[:, :ate]
        a = _caixa_guardada(p)
        toca = ((x0 < a[2]) & (a[0] < x1) & (y0 < a[3]) & (a[1] < y1) & (z0 < p.z1 - TOL) & (z1 > p.z0 + TOL))
        return [self.lista[i] for i in toca.nonzero()[0]]


def _por_faixas(p: Prisma, perto: list[tuple]) -> list[Prisma]:
    """`p` menos os cortadores que o tocam, cada um só nas cotas dele."""
    from estructo.geometria import encontros as enc
    if not perto or getattr(p, "vertices", ()):
        return [p]
    niveis = [p.z0]
    for z in sorted(z for c in perto for z in c[2:] if p.z0 + TOL < z < p.z1 - TOL):
        if z - niveis[-1] > TOL:
            niveis.append(z)
    niveis.append(p.z1)
    faixas: list[tuple] = []                                 # (z0, z1, plantas que cortam)
    for z0, z1 in zip(niveis, niveis[1:]):
        corta = frozenset(c[1] for c in perto if c[2] < z1 - TOL and c[3] > z0 + TOL)
        if faixas and faixas[-1][2] == corta:
            faixas[-1] = (faixas[-1][0], z1, corta)
        else:
            faixas.append((z0, z1, corta))
    todas = {c for *_z, corta in faixas for c in corta}
    # o miolo, longe da peça, fica inteiro na altura; só o que está junto dela é dividido em faixas
    partes = [(q, p.z0, p.z1) for q in enc.recortar(p, [replace(p, contorno=c, furos=()) for c in sorted(todas)])]
    for z0, z1, corta in faixas:
        partes += [(replace(p, contorno=c, furos=furos), z0, z1)
                   for c, furos in _junto(p.contorno, p.furos, frozenset(todas), corta)]
    return [replace(q, id=p.id if k == 1 else f"{p.id}~f{k}", z0=z0, z1=z1, emendas=frozenset())
            for k, (q, z0, z1) in enumerate(partes, 1)]


@lru_cache(maxsize=4096)
def _junto(contorno, furos, todas: frozenset, corta: frozenset) -> tuple:
    """(contorno, furos) do que a planta tem dentro de `todas` e fora de `corta`. Guardado: as repetições do pavimento
    têm a mesma planta."""
    if corta == todas:
        return ()
    from shapely import get_dimensions, get_parts, make_valid, union_all
    from shapely.geometry import Polygon

    def areas(geometria):
        # a borda que só encosta, ou o contorno que volta sobre si, vem como linha junto dos polígonos, e as operações
        # seguintes não aceitam as duas coisas juntas
        return union_all([q for q in get_parts(geometria) if get_dimensions(q) == 2])

    def uniao(plantas):
        return union_all([areas(make_valid(Polygon(c))) for c in sorted(plantas)])
    resto = areas(areas(make_valid(Polygon(contorno, furos))).intersection(uniao(todas), grid_size=TOL))
    if corta:
        resto = resto.difference(uniao(corta), grid_size=TOL)
    return tuple((_anti_horario(list(q.exterior.coords)[:-1]), tuple(tuple(a.coords)[:-1] for a in q.interiors))
                 for q in get_parts(resto) if q.geom_type == "Polygon" and q.buffer(-LASCA).area > 0.0)
