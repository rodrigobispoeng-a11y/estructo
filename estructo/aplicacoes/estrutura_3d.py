"""A estrutura inteira em 3D para lançar por nós e barras (MET.20g). Sem Qt: a câmera, as capturas do cursor e a coordenada digitada."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import cached_property
from itertools import pairwise

import numpy as np

from estructo.aplicacoes import vista_de_trabalho as av
from estructo.geometria.guardados import Guardados
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import nos_metalicos as nm
from estructo.modelo.consistencia_planta import memorizado
from estructo.modelo.perfis_metalicos import linhas_do_lance

Ponto2 = tuple[float, float]
Ponto3 = tuple[float, float, float]
EIXOS = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
HORIZONTAL, FRENTE, LADO = "Horizontal (XY)", "De pé em X (XZ)", "De pé em Y (YZ)"
PLANOS = {HORIZONTAL: 2, FRENTE: 1, LADO: 0}         # nome → eixo perpendicular
PASSOS = (0.01, 0.05, 0.10, 0.25, 0.50, 1.0, 5.0, 10.0)
_ARESTAS, _LINHAS = Guardados(1 << 14), Guardados(1 << 14)                        # MT.1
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

    def em_bloco(self, pontos: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """`na_tela` (n × 2) e `fundo` (n) de muitos pontos (n × 3) de uma vez (MT.1)."""
        d = np.asarray(pontos, float).reshape(-1, 3) - np.asarray(self.alvo, float)
        direita, cima, longe = (d[:, 0] * e[0] + d[:, 1] * e[1] + d[:, 2] * e[2] for e in self.base())
        return np.column_stack([self.largura / 2 + self.escala * direita, self.alto / 2 - self.escala * cima]), longe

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
    caixa: tuple | None = None       # (mínimos, máximos) das arestas, em seis números

    @property
    def linhas(self) -> np.ndarray | None:
        """As arestas em n × 6; None sem corpo."""
        return _LINHAS(id(self.arestas), lambda: np.array(self.arestas, float).reshape(-1, 6), (self.arestas,)) if self.arestas else None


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

    # MT.1: o que o cursor consulta a cada movimento, uma vez por estrutura
    @cached_property
    def dos_nos(self) -> np.ndarray:
        return np.array([n.ponto for n in self.nos], float).reshape(-1, 3)

    @cached_property
    def das_pecas(self) -> np.ndarray:
        """As pontas de cada peça (n × 6)."""
        return np.array([(*x.peca.a, *x.peca.b) for x in self.pecas], float).reshape(-1, 6)

    @cached_property
    def dos_trechos(self) -> tuple[np.ndarray, np.ndarray]:
        """Os trechos retos das linhas (m × 6), vários na barra curva, e onde começam os de cada peça."""
        linhas = [x.peca.linha for x in self.pecas]
        return np.array([(*a, *b) for q in linhas for a, b in pairwise(q)], float).reshape(-1, 6), np.cumsum([0, *(len(q) - 1 for q in linhas)])[:-1]

    @cached_property
    def das_caixas(self) -> np.ndarray:
        """A caixa (mínimos, máximos) de cada peça e, depois, de cada detalhe (n × 6): o eixo e o corpo."""
        eixos = np.array([(*map(min, *x.peca.linha), *map(max, *x.peca.linha)) for x in (*self.pecas, *self.detalhes)], float).reshape(-1, 6)
        corpos = np.array([x.caixa or (np.inf,) * 3 + (-np.inf,) * 3 for x in (*self.pecas, *self.detalhes)], float).reshape(-1, 6)
        a, b = eixos[:, :3], eixos[:, 3:]
        return np.column_stack([np.minimum(np.minimum(a, b), corpos[:, :3]), np.maximum(np.maximum(a, b), corpos[:, 3:])])

    @cached_property
    def dos_detalhes(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """As linhas (m × 6) dos detalhes com corpo, a posição de cada um em `detalhes` e onde começam as linhas dele."""
        com = [k for k, x in enumerate(self.detalhes) if x.arestas]
        linhas = [self.detalhes[k].linhas for k in com]
        return np.concatenate(linhas) if linhas else np.zeros((0, 6)), np.array(com, int), np.cumsum([0, *map(len, linhas)])[:-1]

    @cached_property
    def _divididas(self) -> dict:
        return {}

    def divisoes(self, n: int) -> list[tuple[str, Ponto3, str]]:
        """(tipo, ponto, peça) das divisões das barras em `n` partes."""
        if n not in self._divididas:
            self._divididas[n] = [("Meio" if 2 * i == n else "Divisão", tuple(round(c, 6) for c in x.peca.em(i / n)),
                                   x.peca.nome) for x in self.pecas for i in range(1, max(1, n))]
        return self._divididas[n]

    def perpendiculares(self, ponto: Ponto3) -> list[tuple[str, Ponto3, str]]:
        """(tipo, ponto, peça) do pé da perpendicular de `ponto` a cada barra; ele fica parado enquanto o cursor anda."""
        if self._do_ponto[0] != ponto:
            self._do_ponto[:] = ponto, [("Perpendicular", tuple(round(c, 6) + 0.0 for c in pe), x.peca.nome) for x in self.pecas
                                        if (pe := av.pe_da_perpendicular(ponto, x.peca.a, x.peca.b)) is not None]
        return self._do_ponto[1]

    @cached_property
    def _do_ponto(self) -> list:
        return [None, []]

    @cached_property
    def cruzamentos(self) -> list[tuple[Ponto2, str]]:
        return _cruzamentos(self)

    @property
    def pontos(self) -> list[Ponto3]:
        ps = [n.ponto for n in self.nos]
        if not self.nos:
            ps = [(*p, n.cota) for _nome, a, b in self.eixos for p in (a, b) for n in self.niveis]
        return ps or [(x, y, n.cota) for n in self.niveis or [Nivel("", 0.0)] for x, y in ((0.0, 0.0), (12.0, 10.0))]


def estrutura(edificio, com_perfis: bool = True, mostra=None, solidos=None) -> Estrutura:
    """`mostra`: Peca → False na que está em layer oculto (IU.LM1): ela sai com os nós que são só dela. `solidos`: os `prontos` já lidos."""
    with memorizado({}):                   # MT.1: os lances de cada pilar uma vez só
        return so_o_que_aparece(_estrutura(edificio, com_perfis, solidos), mostra)


def so_o_que_aparece(e: Estrutura, mostra) -> Estrutura:
    """A estrutura inteira já lida, com o que está nos layers ligados."""
    if mostra is None:
        return e
    pecas = [x for x in e.pecas if mostra(x.peca)]
    ids = {x.peca.id for x in pecas}
    ficam = [k for k, n in enumerate(e.nos) if not n.pecas or ids.intersection(n.pecas)]
    return Estrutura(pecas, [e.nos[k] for k in ficam], e.niveis, e.eixos, e.base, frozenset(i for i, k in enumerate(ficam) if k in e.apoiam),
                     [x for x in e.detalhes if mostra(x.peca)], e.solidos)


def _estrutura(edificio, com_perfis: bool, solidos=None) -> Estrutura:
    if solidos is None:
        solidos = av.prontos(edificio) if com_perfis else {}
    pecas, guardados = av.pecas(edificio), solidos
    nos, niveis = nm.nos(edificio, pecas), {}
    for i in edificio.instancias():
        niveis.setdefault(round(i.cota, 4), Nivel(i.nome, i.cota))
    base = min((n.cota for n in niveis.values()), default=0.0)
    chegam = {x.id: x for x in edificio.barras_metalicas}
    apoiam = frozenset(k for k, n in enumerate(nos) if abs(n.ponto[2] - base) <= nm.MESMO_NO and any(
        i not in chegam or chegam[i].funcao not in bm.PASSAM for i in n.pecas) and (n.guardado is None or n.guardado.presos is None))
    eixos = [(x.nome, *x.pontos) for x in edificio.eixos if len(x.pontos) == 2 and math.dist(*x.pontos) > 1e-6]
    detalhes = [Item(p, *_arestas(edificio, p, guardados)) for p in av.detalhes(edificio) if com_perfis]
    return Estrutura([Item(p, *(_arestas(edificio, p, guardados) if com_perfis else ())) for p in pecas], nos,
                     sorted(niveis.values(), key=lambda n: n.cota), eixos, base, apoiam, detalhes, guardados)


def _arestas(edificio, peca, guardados) -> tuple:
    """As linhas do corpo da peça no espaço e a caixa delas."""
    solidos = av.solidos_da_peca(edificio, peca, guardados)
    return _ARESTAS(tuple(map(id, solidos)), lambda: _dos_solidos(solidos), tuple(solidos))


def _dos_solidos(solidos) -> tuple:
    saida = []
    for s in solidos:
        if getattr(s, "vertices", ()):
            saida += [(tuple(s.vertices[i]), tuple(s.vertices[j])) for i, j in s.arestas]
        else:
            n = len(s.contorno)
            de_pe = linhas_do_lance(getattr(s, "perfil", ""), n)
            for i, (x, y) in enumerate(s.contorno):
                u, v = s.contorno[(i + 1) % n]
                saida += [((x, y, s.z0), (u, v, s.z0)), ((x, y, s.z1), (u, v, s.z1)), *([((x, y, s.z0), (x, y, s.z1))] if i in de_pe else [])]
    if not saida:
        return (), None
    pontos = np.array(saida, float).reshape(-1, 3)
    return tuple(saida), (*pontos.min(0).tolist(), *pontos.max(0).tolist())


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


def mais_perto(camera: Camera, pontos: np.ndarray, q: Ponto2, raio: float) -> int | None:
    """A posição do ponto mais perto do cursor; entre os que caem juntos na tela, o da frente."""
    if not len(pontos):
        return None
    na_tela, fundo = camera.em_bloco(pontos)
    ds = np.hypot(na_tela[:, 0] - q[0], na_tela[:, 1] - q[1])
    achados = [(round(ds[k] / 3.0), fundo[k], k) for k in np.flatnonzero(ds <= raio).tolist()]
    return min(achados)[2] if achados else None


def _ate_as_linhas(camera: Camera, linhas: np.ndarray, q: Ponto2) -> tuple[np.ndarray, np.ndarray]:
    """(distância em pixels, fração da linha) do cursor a cada linha (n × 6), como `_distancia_ao_segmento`."""
    a, b = camera.em_bloco(linhas[:, :3])[0], camera.em_bloco(linhas[:, 3:])[0]
    d = b - a
    d2 = (d * d).sum(axis=1)
    t = np.clip(((np.array(q) - a) * d).sum(axis=1) / np.where(d2 > 0.0, d2, 1.0), 0.0, 1.0)
    return np.hypot(*(np.array(q) - a - t[:, None] * d).T), t


def _arredondar(v: float, passo: float) -> float:
    return round(round(v / passo) * passo, 6) + 0.0


def apontar(e: Estrutura, camera: Camera, q: Ponto2, anterior: Ponto3 | None = None, *, plano: str = HORIZONTAL, cota: float = 0.0,
            divisoes: int = 2, preso: bool = False, raio: float = 12.0, fixo: Ponto3 | None = None) -> Apontado | None:
    """O ponto do espaço sob o cursor: um nó; o meio ou a divisão de uma barra; onde duas barras se cruzam; o pé da perpendicular; o cruzamento de dois
    eixos; a direção X, Y ou Z a partir do ponto anterior; um ponto sobre a barra; ou o plano livre, com a medida arredondada. `preso` (Shift) só anda
    em X, Y ou Z. `fixo`: a outra ponta da peça cuja ponta, em `anterior`, se move (IU.TM3); dá também a direção da peça."""
    def perto(pontos, r):
        """O mais perto do cursor; entre os que caem juntos na tela, o da frente."""
        return mais_perto(camera, np.asarray(pontos, float), q, r)
    if not preso:
        k = perto(e.dos_nos, raio)
        if k is not None:
            return Apontado(e.nos[k].ponto, "Nó", e.nos[k].nome)
        z = anterior[2] if anterior is not None and plano == HORIZONTAL else cota
        sai = fixo if fixo is not None else anterior
        marcas = [*e.divisoes(divisoes), *(("Cruzamento", (*p, z), nome) for p, nome in e.cruzamentos),
                  *(("Interseção", p, nome) for p, nome in _intersecoes(e, camera, q, raio)), *(e.perpendiculares(tuple(sai)) if sai is not None else ())]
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
    if not preso and e.pecas:
        ds, ts = _ate_as_pecas(e, camera, q)
        k = int(np.argmin(ds))
    if not preso and e.pecas and ds[k] <= 0.5 * raio:
        t, peca = float(ts[k]), e.pecas[k].peca
        comprimento = peca.comprimento
        t = min(1.0, _arredondar(t * comprimento, camera.passo) / comprimento)
        return Apontado(tuple(round(c, 6) for c in peca.em(t)), "Sobre", peca.nome)
    normal = PLANOS[plano]
    p = camera.no_plano(q, normal, anterior[normal] if anterior is not None else cota if normal == 2 else 0.0)
    return Apontado(tuple(c if i == normal else _arredondar(c, camera.passo) for i, c in enumerate(p))) if p is not None else None


def _ate_as_pecas(e: Estrutura, camera: Camera, q: Ponto2) -> tuple[np.ndarray, np.ndarray]:
    """(pixels, fração da linha) do ponto de cada peça mais perto do cursor."""
    linhas, comeco = e.dos_trechos
    ds, ts = _ate_as_linhas(camera, linhas, q)
    if len(linhas) == len(e.pecas):
        return ds, ts
    n = np.diff(np.append(comeco, len(linhas)))
    menor, dono = np.minimum.reduceat(ds, comeco), np.repeat(np.arange(len(e.pecas)), n)
    ks = np.flatnonzero(ds == menor[dono])
    k = ks[np.unique(dono[ks], return_index=True)[1]]
    return menor, (k - comeco + ts[k]) / n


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
    perto = [e.pecas[k].peca for k in np.flatnonzero(_ate_as_linhas(camera, e.das_pecas, q)[0] <= raio).tolist()] if e.pecas else []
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


def peca_na_tela(e: Estrutura, camera: Camera, q: Ponto2, raio: float = 7.0, detalhes: bool = True) -> av.Peca | None:
    """A peça sob o cursor; entre as que se cobrem, a da frente. `detalhes`: também as chapas e os parafusos (de longe não se desenham)."""
    linhas, donos, comeco = e.dos_detalhes if detalhes else (None, (), None)
    if len(donos):                                       # MET.26: a chapa e o parafuso, pequenos, ganham da barra
        ds = np.minimum.reduceat(_ate_as_linhas(camera, linhas, q)[0], comeco)
        perto = [(ds[i], camera.fundo(linhas[comeco[i], :3].tolist()), int(donos[i])) for i in np.flatnonzero(ds <= raio / 2).tolist()]
        if perto:
            return e.detalhes[min(perto)[2]].peca
    if not e.pecas:
        return None
    ds, ts = _ate_as_pecas(e, camera, q)
    achados = []
    for k in np.flatnonzero(ds <= raio).tolist():
        achados.append((round(ds[k] / 3.0), camera.fundo(e.pecas[k].peca.em(float(ts[k]))), k))
    if achados:
        return e.pecas[min(achados)[2]].peca
    if not detalhes:
        return None
    dentro = _sob_o_cursor(e.detalhes, camera, q) or _sob_o_cursor(e.pecas, camera, q)      # MET.36: no meio da chapa ou do corpo do perfil
    return dentro.peca if dentro is not None else None


def _sob_o_cursor(itens, camera: Camera, q: Ponto2) -> Item | None:
    """O item da frente cujo corpo cobre o ponto da tela. O grupo de parafusos não: entre um e outro há chapa."""
    from shapely.geometry import MultiPoint, Point
    com = [k for k, x in enumerate(itens) if x.arestas and x.peca.tipo != av.PARAFUSOS]
    if not com:
        return None
    caixas = np.array([itens[k].caixa for k in com], float)
    meio, meia = camera.em_bloco((caixas[:, :3] + caixas[:, 3:]) / 2)[0], (caixas[:, 3:] - caixas[:, :3]) / 2
    alcance = camera.escala * np.column_stack([meia @ np.abs(e) for e in camera.base()[:2]]) + 0.01
    achados = []
    for i in np.flatnonzero((np.abs(meio - np.asarray(q)) <= alcance).all(axis=1)).tolist():       # a conta exata só com aqueles cuja caixa cobre o ponto
        x = itens[com[i]]
        if MultiPoint(camera.em_bloco(x.linhas.reshape(-1, 3))[0] - np.asarray(q)).convex_hull.covers(Point(0.0, 0.0)):
            achados.append((camera.fundo(x.arestas[0][0]), com[i]))
    return itens[min(achados)[1]] if achados else None


def _na_caixa(camera: Camera, linhas: np.ndarray, caixa, corta: bool) -> np.ndarray:
    """De cada linha (n × 6), se está dentro da caixa da tela; com `corta`, se passa por ela."""
    a, b = camera.em_bloco(linhas[:, :3])[0], camera.em_bloco(linhas[:, 3:])[0]
    lo, hi = np.array(caixa[:2]), np.array(caixa[2:])
    if not corta:
        return ((np.minimum(a, b) >= lo) & (np.maximum(a, b) <= hi)).all(axis=1)
    d = b - a
    parada = np.abs(d) < 1e-12
    div = np.where(parada, 1.0, d)
    t0, t1 = (lo - a) / div, (hi - a) / div
    entra, sai = np.minimum(t0, t1), np.maximum(t0, t1)
    fora = parada & ((a < lo) | (a > hi))
    entra, sai = np.where(parada, 0.0, entra), np.where(parada, 1.0, sai)
    return ~fora.any(axis=1) & (np.maximum(entra.max(axis=1), 0.0) <= np.minimum(sai.min(axis=1), 1.0))


def na_janela(e: Estrutura, camera: Camera, p: Ponto2, q: Ponto2, detalhes: bool = True) -> tuple[list[str], list[Ponto3]]:
    """(peças, nós) dentro da janela; da direita para a esquerda, também as peças que ela corta, como no CAD."""
    caixa, corta = (min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1])), q[0] < p[0]
    ids, fora = {}, set()
    linhas, comeco = e.dos_trechos
    dentro = _na_caixa(camera, linhas, caixa, corta)
    if len(linhas) > len(e.pecas):
        dentro = (np.logical_or if corta else np.logical_and).reduceat(dentro, comeco)
    for x, sim in zip(e.pecas, dentro.tolist()):
        if sim:
            ids[x.peca.id] = None
        else:
            fora.add(x.peca.id)
    linhas, donos, comeco = e.dos_detalhes if detalhes else (None, (), None)
    if len(donos):                                       # MET.26
        juntar = np.logical_or if corta else np.logical_and
        dentro = juntar.reduceat(_na_caixa(camera, linhas, caixa, corta), comeco)
        ids.update((e.detalhes[k].peca.id, None) for k in donos[dentro].tolist())
    na_tela = camera.em_bloco(e.dos_nos)[0]
    dentro = ((na_tela >= caixa[:2]) & (na_tela <= caixa[2:])).all(axis=1)
    return [i for i in ids if corta or i not in fora], [e.nos[k].ponto for k in np.flatnonzero(dentro).tolist()]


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
