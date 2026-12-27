"""A estrutura inteira em 3D para lançar por nós e barras (MET.20g). Sem Qt: a câmera, as capturas do cursor e a coordenada digitada."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from itertools import pairwise

import numpy as np

from estructo.aplicacoes import vista_de_trabalho as av
from estructo.geometria.pecas_de_aco import lendo
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import nos_metalicos as nm
from estructo.modelo.perfis_metalicos import linhas_do_lance

Ponto2 = tuple[float, float]
Ponto3 = tuple[float, float, float]
EIXOS = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
HORIZONTAL, FRENTE, LADO = "Horizontal (XY)", "De pé em X (XZ)", "De pé em Y (YZ)"
PLANOS = {HORIZONTAL: 2, FRENTE: 1, LADO: 0}         # nome → eixo perpendicular
PASSOS = (0.01, 0.05, 0.10, 0.25, 0.50, 1.0, 5.0, 10.0)
PASSO_PX = 7.0                                       # o arredondamento do cursor anda pelo menos isto na tela


def _somar(p, d, k: float = 1.0) -> Ponto3:
    return tuple(a + k * b for a, b in zip(p, d))


def _escalar(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


@dataclass
class Camera:
    """Projeção paralela. `giro` em volta da vertical e `altura` acima do horizonte, em rad; `escala` em pixels por metro."""
    giro: float = math.radians(60.0)
    altura: float = math.radians(22.0)
    escala: float = 40.0
    alvo: Ponto3 = (0.0, 0.0, 0.0)
    largura: float = 800.0
    alto: float = 600.0

    def base(self) -> tuple[Ponto3, Ponto3, Ponto3]:
        """(direita da tela, para cima da tela, para longe de quem olha)."""
        cg, sg, ca, sa = math.cos(self.giro), math.sin(self.giro), math.cos(self.altura), math.sin(self.altura)
        return (sg, -cg, 0.0), (cg * sa, sg * sa, ca), (cg * ca, sg * ca, -sa)

    def na_tela(self, p) -> Ponto2:
        d, (direita, cima, _longe) = _somar(p, self.alvo, -1.0), self.base()
        return self.largura / 2 + self.escala * _escalar(d, direita), self.alto / 2 - self.escala * _escalar(d, cima)

    def fundo(self, p) -> float:
        return _escalar(_somar(p, self.alvo, -1.0), self.base()[2])

    def raio(self, q: Ponto2) -> tuple[Ponto3, Ponto3]:
        """A linha de visada do ponto da tela: (um ponto dela, a direção)."""
        direita, cima, longe = self.base()
        x, y = (q[0] - self.largura / 2) / self.escala, (self.alto / 2 - q[1]) / self.escala
        return _somar(_somar(self.alvo, direita, x), cima, y), longe

    def no_plano(self, q: Ponto2, eixo: int, valor: float) -> Ponto3 | None:
        """Onde a visada fura o plano em que a coordenada `eixo` vale `valor`; None de lado para ele."""
        p, d = self.raio(q)
        if abs(d[eixo]) < 0.03:
            return None
        k = (valor - p[eixo]) / d[eixo]
        return tuple(valor if i == eixo else c for i, c in enumerate(_somar(p, d, k)))

    def na_reta(self, q: Ponto2, a, eixo) -> float | None:
        """A distância, de `a` ao longo de `eixo`, do ponto da reta que na tela fica mais perto de `q`; None com a reta de topo."""
        direita, cima, _longe = self.base()
        ux, uy = self.escala * _escalar(eixo, direita), -self.escala * _escalar(eixo, cima)
        n2 = ux * ux + uy * uy
        if n2 < (0.08 * self.escala) ** 2:
            return None
        x, y = self.na_tela(a)
        return ((q[0] - x) * ux + (q[1] - y) * uy) / n2

    def girar(self, dx: float, dy: float) -> None:
        self.giro -= dx * 0.008
        self.altura = min(math.radians(90.0), max(math.radians(-60.0), self.altura + dy * 0.008))

    def arrastar(self, dx: float, dy: float) -> None:
        direita, cima, _longe = self.base()
        self.alvo = _somar(_somar(self.alvo, direita, -dx / self.escala), cima, dy / self.escala)

    def aproximar(self, q: Ponto2, fator: float) -> None:
        antes = self.raio(q)[0]
        self.escala = min(4000.0, max(0.2, self.escala * fator))
        self.alvo = _somar(self.alvo, _somar(antes, self.raio(q)[0], -1.0))

    def enquadrar(self, pontos, margem: Ponto2 = (130.0, 65.0)) -> None:
        pontos = list(pontos) or [(0.0, 0.0, 0.0), (10.0, 10.0, 0.0)]
        direita, cima, longe = self.base()
        us, vs, ws = ([_escalar(p, e) for p in pontos] for e in (direita, cima, longe))
        meio = [(min(c) + max(c)) / 2 for c in (us, vs, ws)]
        self.alvo = tuple(sum(m * e[i] for m, e in zip(meio, (direita, cima, longe))) for i in range(3))
        self.escala = min(400.0, max(0.5, min((self.largura - 2 * margem[0]) / max(max(us) - min(us), 1.0),
                                              (self.alto - 2 * margem[1]) / max(max(vs) - min(vs), 1.0))))

    @property
    def passo(self) -> float:
        """O arredondamento do ponto livre: a menor medida redonda que ainda se distingue na tela."""
        return next((p for p in PASSOS if p * self.escala >= PASSO_PX), PASSOS[-1])


@dataclass(frozen=True)
class Item:
    """A peça na forma que a janela lê das vistas planas."""
    peca: av.Peca
    arestas: tuple = ()              # do perfil, no espaço


@dataclass(frozen=True)
class Nivel:
    nome: str
    cota: float


@dataclass
class Estrutura:
    pecas: list[Item] = field(default_factory=list)
    nos: list[nm.NoVisto] = field(default_factory=list)
    niveis: list[Nivel] = field(default_factory=list)
    eixos: list[tuple[str, Ponto2, Ponto2]] = field(default_factory=list)
    base: float = 0.0
    apoiam: frozenset[int] = frozenset()        # posição em `nos` dos que o cálculo apoia sozinho
    detalhes: list[Item] = field(default_factory=list)      # MET.26: chapas e parafusos, que se escolhem mas não dão captura
    solidos: dict[str, list] = field(default_factory=dict)      # os que deram as linhas, por elemento: a pintura por lote os aproveita (AS.8c)

    @property
    def pontos(self) -> list[Ponto3]:
        ps = [n.ponto for n in self.nos]
        if not self.nos:
            ps = [(*p, n.cota) for _nome, a, b in self.eixos for p in (a, b) for n in self.niveis]
        return ps or [(x, y, n.cota) for n in self.niveis or [Nivel("", 0.0)] for x, y in ((0.0, 0.0), (12.0, 10.0))]


def estrutura(edificio, com_perfis: bool = True, mostra=None) -> Estrutura:
    """`mostra`: Peca → False na que está em layer oculto (IU.LM1): ela sai com os nós que são só dela."""
    pecas, guardados = av.pecas(edificio), av.vigas_prontas(edificio) if com_perfis else {}
    nos, niveis = nm.nos(edificio, pecas), {}
    for i in edificio.instancias():
        niveis.setdefault(round(i.cota, 4), Nivel(i.nome, i.cota))
    base = min((n.cota for n in niveis.values()), default=0.0)
    chegam = {x.id: x for x in edificio.barras_metalicas}
    apoiam = frozenset(k for k, n in enumerate(nos) if abs(n.ponto[2] - base) <= nm.MESMO_NO and any(
        i not in chegam or chegam[i].funcao not in bm.PASSAM for i in n.pecas) and (n.guardado is None or n.guardado.presos is None))
    if mostra is not None:
        vistas = [p for p in pecas if mostra(p)]
        ids = {p.id for p in vistas}
        ficam = [k for k, n in enumerate(nos) if not n.pecas or ids.intersection(n.pecas)]
        pecas, nos, apoiam = vistas, [nos[k] for k in ficam], frozenset(i for i, k in enumerate(ficam) if k in apoiam)
    eixos = [(x.nome, *x.pontos) for x in edificio.eixos if len(x.pontos) == 2 and math.dist(*x.pontos) > 1e-6]
    with lendo(edificio):
        detalhes = [Item(p, _arestas(edificio, p, guardados)) for p in av.detalhes(edificio) if com_perfis and (mostra is None or mostra(p))]
    return Estrutura([Item(p, _arestas(edificio, p, guardados) if com_perfis else ()) for p in pecas], nos,
                     sorted(niveis.values(), key=lambda n: n.cota), eixos, base, apoiam, detalhes, guardados)


def _arestas(edificio, peca, guardados) -> tuple:
    """As linhas do corpo da peça no espaço."""
    saida = []
    for s in av.solidos_da_peca(edificio, peca, guardados):
        if getattr(s, "vertices", ()):
            saida += [(tuple(s.vertices[i]), tuple(s.vertices[j])) for i, j in s.arestas]
        else:
            n = len(s.contorno)
            de_pe = linhas_do_lance(getattr(s, "perfil", ""), n)
            for i, (x, y) in enumerate(s.contorno):
                u, v = s.contorno[(i + 1) % n]
                saida += [((x, y, s.z0), (u, v, s.z0)), ((x, y, s.z1), (u, v, s.z1)), *([((x, y, s.z0), (x, y, s.z1))] if i in de_pe else [])]
    return tuple(saida)


def _ate_a_caixa(ponto, lo, hi) -> float:
    return float(np.linalg.norm(np.maximum(np.maximum(lo - ponto, ponto - hi), 0.0)))


def repartir(peca, corpo, partes) -> list[tuple]:
    """AS.8c: [(marca, linhas do corpo ou None, eixo)] da peça reta dividida nas `partes` ((caixa, marca) dos vãos). O eixo muda de uma para a outra no
    meio do apoio."""
    a, b = np.array(peca.a, float), np.array(peca.b, float)
    d, vaos = b - a, []
    for caixa, marca in partes:
        lo, hi = np.array(caixa[:3]), np.array(caixa[3:])
        t, meia = float(((lo + hi) / 2 - a) @ d / (d @ d)), float((hi - lo) @ np.abs(d) / (d @ d)) / 2
        s, r = max(0.0, t - meia), min(1.0, t + meia)
        if r - s > 0.01 and _ate_a_caixa(a + (s + r) / 2 * d, lo, hi) <= hi[2] - lo[2] + 0.30:      # os de outro trecho ou de outra repetição ficam fora
            vaos.append((t, meia, lo, hi, marca))
    if not vaos:                                             # o pedaço todo dentro do apoio: o do vão mais perto
        marca = min(partes, key=lambda x: _ate_a_caixa((a + b) / 2, np.array(x[0][:3]), np.array(x[0][3:])))[1]
        return [(marca, corpo, np.array([(*a, *b)]))]
    vaos.sort(key=lambda v: v[0])
    limites = [0.0, *(min(1.0, max(0.0, (t + m + u - n) / 2)) for (t, m, *_r), (u, n, *_s) in pairwise(vaos)), 1.0]
    donas = None
    if corpo is not None:
        meios = (corpo[:, :3] + corpo[:, 3:]) / 2
        donas = np.argmin([np.linalg.norm(np.maximum(np.maximum(lo - meios, meios - hi), 0.0), axis=1) for _t, _m, lo, hi, _x in vaos], axis=0)
    return [(marca, corpo[donas == k] if corpo is not None else None, np.array([(*(a + s * d), *(a + r * d))]))
            for k, ((*_v, marca), s, r) in enumerate(zip(vaos, limites, limites[1:]))]


# --- o cursor -------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Apontado:
    ponto: Ponto3
    tipo: str = ""                   # "Nó", "Meio", "Divisão", "Cruzamento", "Sobre", "Eixo X/Y/Z" ou "" no ponto livre
    nome: str = ""
    eixo: int | None = None          # do traço preso a um eixo do edifício


def _arredondar(v: float, passo: float) -> float:
    return round(round(v / passo) * passo, 6) + 0.0


def apontar(e: Estrutura, camera: Camera, q: Ponto2, anterior: Ponto3 | None = None, *, plano: str = HORIZONTAL, cota: float = 0.0,
            divisoes: int = 2, preso: bool = False, raio: float = 12.0, fixo: Ponto3 | None = None) -> Apontado | None:
    """O ponto do espaço sob o cursor: um nó; o meio ou a divisão de uma barra; onde duas barras se cruzam; o pé da perpendicular; o cruzamento de dois
    eixos; a direção X, Y ou Z a partir do ponto anterior; um ponto sobre a barra; ou o plano livre, com a medida arredondada. `preso` (Shift) só anda
    em X, Y ou Z. `fixo`: a outra ponta da peça cuja ponta, em `anterior`, se move (IU.TM3); dá também a direção da peça."""
    def perto(pontos, r):
        """O mais perto do cursor; entre os que caem juntos na tela, o da frente."""
        achados = [(round(math.dist(camera.na_tela(p), q) / 3.0), camera.fundo(p), k) for k, p in enumerate(pontos)
                   if math.dist(camera.na_tela(p), q) <= r]
        return min(achados)[2] if achados else None
    if not preso:
        k = perto([n.ponto for n in e.nos], raio)
        if k is not None:
            return Apontado(e.nos[k].ponto, "Nó", e.nos[k].nome)
        marcas = [("Meio" if 2 * i == divisoes else "Divisão", tuple(round(c, 6) for c in x.peca.em(i / divisoes)),
                   x.peca.nome) for x in e.pecas for i in range(1, max(1, divisoes))]
        z = anterior[2] if anterior is not None and plano == HORIZONTAL else cota
        marcas += [("Cruzamento", (*p, z), nome) for p, nome in _cruzamentos(e)]
        marcas += [("Interseção", p, nome) for p, nome in _intersecoes(e, camera, q, raio)]
        sai = fixo if fixo is not None else anterior
        marcas += [("Perpendicular", tuple(round(c, 6) + 0.0 for c in pe), x.peca.nome) for x in e.pecas if sai is not None
                   if (pe := av.pe_da_perpendicular(sai, x.peca.a, x.peca.b)) is not None]
        k = perto([m[1] for m in marcas], raio)
        if k is not None:
            return Apontado(marcas[k][1], marcas[k][0], marcas[k][2])
    if anterior is not None:
        opcoes = []
        for i, eixo in enumerate(EIXOS):
            t = camera.na_reta(q, anterior, eixo)
            if t is None:
                continue
            d = math.dist(camera.na_tela(_somar(anterior, eixo, t)), q)
            if preso or d <= 0.8 * raio:
                opcoes.append((d, i, t))
        if fixo is not None:
            u = tuple((y - x) / math.dist(fixo, anterior) for x, y in zip(fixo, anterior))
            t = camera.na_reta(q, fixo, u)
            p = av.na_direcao(_somar(fixo, u, t), fixo, anterior) if t is not None else None
            d = math.dist(camera.na_tela(p), q) if p is not None else math.inf
            if d <= 0.8 * raio and d <= min(opcoes, default=(math.inf,))[0] + 1.0:
                return Apontado(p, "Direção da peça")
        if opcoes:
            _d, i, t = min(opcoes)
            alvo, nome = _alinhado(e, camera, anterior, i, t, raio)
            if alvo is None:
                alvo = _arredondar(t, camera.passo)
            return Apontado(tuple(round(c, 6) + 0.0 for c in _somar(anterior, EIXOS[i], alvo)), f"Eixo {'XYZ'[i]}", nome, i)
    sobre = None
    for x in e.pecas if not preso else ():
        d, t = _na_linha(camera, x.peca, q)
        if d <= 0.5 * raio and (sobre is None or d < sobre[0]):
            sobre = d, t, x.peca
    if sobre is not None:
        _d, t, peca = sobre
        comprimento = peca.comprimento
        t = min(1.0, _arredondar(t * comprimento, camera.passo) / comprimento)
        return Apontado(tuple(round(c, 6) for c in peca.em(t)), "Sobre", peca.nome)
    normal = PLANOS[plano]
    p = camera.no_plano(q, normal, anterior[normal] if anterior is not None else cota if normal == 2 else 0.0)
    return Apontado(tuple(c if i == normal else _arredondar(c, camera.passo) for i, c in enumerate(p))) if p is not None else None


def _na_linha(camera: Camera, peca: av.Peca, q: Ponto2) -> tuple[float, float]:
    """(pixels, fração da linha) do ponto da peça mais perto do cursor."""
    pontos = [camera.na_tela(p) for p in peca.linha]
    n = len(pontos) - 1
    achados = ((*av._distancia_ao_segmento(q, a, b), k) for k, (a, b) in enumerate(zip(pontos, pontos[1:])))  # noqa: SLF001
    d, t, k = min(achados, key=lambda x: x[0])
    return d, (k + t) / n


def _alinhado(e, camera, anterior, i: int, t: float, raio: float):
    """No traço preso ao eixo `i`, a medida que alinha com um nó ou um nível: (medida, nome)."""
    por_metro = abs(math.dist(camera.na_tela(anterior), camera.na_tela(_somar(anterior, EIXOS[i]))))
    melhor = None
    candidatos = [(n.ponto[i], n.nome) for n in e.nos] + ([(n.cota, n.nome) for n in e.niveis] if i == 2 else [])
    for valor, nome in candidatos:
        medida = valor - anterior[i]
        folga = abs(medida - t) * por_metro
        if abs(medida) > bm.COMPRIMENTO_MINIMO and folga <= 0.7 * raio and (melhor is None or folga < melhor[0] - 1e-6):
            melhor = folga, medida, nome
    return (melhor[1], melhor[2]) if melhor is not None else (None, "")


def _intersecoes(e, camera, q: Ponto2, raio: float) -> list[tuple[Ponto3, str]]:
    """Onde se cruzam, no espaço, as barras que passam sob o cursor."""
    perto = [x.peca for x in e.pecas
             if av._distancia_ao_segmento(q, camera.na_tela(x.peca.a), camera.na_tela(x.peca.b))[0] <= raio]  # noqa: SLF001
    saida = []
    for i, p in enumerate(perto):
        for r in perto[i + 1:]:
            u, v, w = ([b - a for a, b in zip(*par)] for par in ((p.a, p.b), (r.a, r.b), (r.a, p.a)))
            a, b, c, d, f = _escalar(u, u), _escalar(u, v), _escalar(v, v), _escalar(u, w), _escalar(v, w)
            det = a * c - b * b
            if det <= 1e-9 * a * c:
                continue
            s, t = (b * f - c * d) / det, (a * f - b * d) / det
            if -1e-6 <= s <= 1 + 1e-6 and -1e-6 <= t <= 1 + 1e-6:
                ponto = av._entre(p.a, p.b, s)  # noqa: SLF001
                if math.dist(ponto, av._entre(r.a, r.b, t)) <= 2e-3:  # noqa: SLF001
                    saida.append((tuple(round(x, 6) + 0.0 for x in ponto), f"{p.nome} × {r.nome}"))
    return saida


def _cruzamentos(e) -> list[tuple[Ponto2, str]]:
    saida = []
    for i, (n1, a, b) in enumerate(e.eixos):
        for n2, c, d in e.eixos[i + 1:]:
            p = av._cruzam(a, b, c, d)  # noqa: SLF001
            if p is not None:
                saida.append((tuple(round(v, 6) for v in p), f"{n1} × {n2}"))
    return saida


def peca_na_tela(e: Estrutura, camera: Camera, q: Ponto2, raio: float = 7.0, detalhes: bool = True, linhas: dict | None = None) -> av.Peca | None:
    """A peça sob o cursor; entre as que se cobrem, a da frente. `detalhes`: também as chapas e os parafusos (de longe não se desenham)."""
    perto = [(d, camera.fundo(x.arestas[0][0]), k) for k, x in enumerate(e.detalhes if detalhes else ()) if x.arestas
                and (d := min(av._distancia_ao_segmento(q, camera.na_tela(a), camera.na_tela(b))[0] for a, b in x.arestas)) <= raio / 2]  # noqa: SLF001
    if perto:                                            # MET.26: a chapa e o parafuso, pequenos, ganham da barra
        return e.detalhes[min(perto)[2]].peca
    achados = []
    for k, x in enumerate(e.pecas):
        d, t = _na_linha(camera, x.peca, q)
        if d <= raio:
            achados.append((round(d / 3.0), camera.fundo(x.peca.em(t)), k))
    if achados:
        return e.pecas[min(achados)[2]].peca
    if not detalhes:
        return None
    dentro = _sob_o_cursor(e.detalhes, camera, q, linhas) or _sob_o_cursor(e.pecas, camera, q, linhas)      # MET.36: no meio da chapa ou do corpo do perfil
    return dentro.peca if dentro is not None else None


def _sob_o_cursor(itens, camera: Camera, q: Ponto2, linhas: dict | None) -> Item | None:
    """O item da frente cujo corpo cobre o ponto da tela. O grupo de parafusos não: entre um e outro há chapa. `linhas`: id do item → as arestas
    dele em matriz (n × 6), que o quadro já tem."""
    import numpy as np
    from shapely.geometry import MultiPoint, Point
    itens = [x for x in itens if x.arestas and x.peca.tipo != av.PARAFUSOS]
    if not itens:
        return None
    corpos = [linhas[id(x)] if linhas and id(x) in linhas else np.asarray(x.arestas, dtype=float).reshape(-1, 6) for x in itens]
    direita, cima, _longe = camera.base()
    tudo = (np.concatenate(corpos).reshape(-1, 3) - np.asarray(camera.alvo)) @ np.array([direita, [-c for c in cima]]).T * camera.escala
    tudo -= np.asarray(q) - (camera.largura / 2, camera.alto / 2)                        # o cursor fica na origem
    inicio = np.cumsum([0, *(2 * len(c) for c in corpos)])
    perto = np.flatnonzero((np.minimum.reduceat(tudo, inicio[:-1]) <= 0).all(axis=1) & (np.maximum.reduceat(tudo, inicio[:-1]) >= 0).all(axis=1))
    achados = [(camera.fundo(itens[k].arestas[0][0]), k) for k in perto.tolist()
               if MultiPoint(tudo[inicio[k]:inicio[k + 1]]).convex_hull.covers(Point(0.0, 0.0))]
    return itens[min(achados)[1]] if achados else None


def na_janela(e: Estrutura, camera: Camera, p: Ponto2, q: Ponto2, detalhes: bool = True) -> tuple[list[str], list[Ponto3]]:
    """(peças, nós) dentro da janela; da direita para a esquerda, também as peças que ela corta, como no CAD."""
    from shapely.geometry import LineString, box
    caixa, corta = box(min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1])), q[0] < p[0]
    ids, fora = {}, set()
    for x in e.pecas:
        linha = LineString([camera.na_tela(p) for p in x.peca.linha])
        if linha.intersects(caixa) if corta else linha.within(caixa):
            ids[x.peca.id] = None
        else:
            fora.add(x.peca.id)
    for x in e.detalhes if detalhes else ():                                 # MET.26
        linhas = [LineString([camera.na_tela(a), camera.na_tela(b)]) for a, b in x.arestas]
        if linhas and (any if corta else all)(y.intersects(caixa) if corta else y.within(caixa) for y in linhas):
            ids[x.peca.id] = None
    return [i for i in ids if corta or i not in fora], \
        [n.ponto for n in e.nos if all(min(a, b) <= c <= max(a, b) for a, b, c in zip(p, q, camera.na_tela(n.ponto)))]


# --- coordenada digitada e lançamento -------------------------------------------------------------------------------
def ponto_digitado(texto: str, anterior: Ponto3 | None = None, cursor: Ponto3 | None = None, cota: float = 0.0) -> Ponto3:
    """Em metros: «x;y;z», «x;y» (na cota do ponto anterior ou do nível), «@dx;dy;dz» e só o comprimento, na direção do cursor. ValueError com o
    motivo."""
    t = texto.strip().replace(" ", "")
    relativo, t = t.startswith("@"), t.lstrip("@")
    if not t:
        raise ValueError("digite a coordenada")
    valores = [av._numero(x) for x in t.split(";")]  # noqa: SLF001
    if (relativo or len(valores) == 1) and anterior is None:
        raise ValueError("a medida relativa precisa do primeiro ponto")
    if len(valores) == 1:
        if cursor is None or math.dist(cursor, anterior) < 1e-9:
            raise ValueError("aponte a direção com o cursor")
        return tuple(a + valores[0] * (c - a) / math.dist(cursor, anterior) for a, c in zip(anterior, cursor))
    if len(valores) == 2:
        valores.append(0.0 if relativo else anterior[2] if anterior is not None else cota)
    if len(valores) != 3:
        raise ValueError("coordenada inválida")
    return tuple(a + v for a, v in zip(anterior, valores)) if relativo else tuple(valores)


def funcao_do_traco(edificio, a, b, funcao: str) -> str:
    """A barra comum de prumo que sai do nível mais baixo ou do topo de outro pilar é um pilar: recebe o vento e segura as vigas (D-3180)."""
    if funcao != bm.FUNCOES[0] or math.dist(a[:2], b[:2]) > av.TOL_PRUMO:
        return funcao
    pe = min(a, b, key=lambda p: p[2])
    base = min((i.cota for i in edificio.instancias()), default=0.0)
    if abs(pe[2] - base) <= nm.MESMO_NO:
        return bm.PILAR
    topos = [max(x.inicio, x.fim, key=lambda p: p[2]) for x in edificio.barras_metalicas if x.funcao == bm.PILAR]
    topos += [max(x.a, x.b, key=lambda p: p[2]) for x in av.pecas(edificio) if x.tipo == "Pilar"]
    return bm.PILAR if any(math.dist(pe, t) <= nm.MESMO_NO for t in topos) else funcao
