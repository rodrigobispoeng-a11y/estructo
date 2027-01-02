"""O que aparece numa vista de trabalho e o que o lançamento cria nela (MET.20c). Sem Qt.

A linha de cada barra é a do cálculo: eixo do pilar, topo da viga na altura do piso e eixo da barra solta. O corpo (a
seção em verdadeira grandeza) vem dos sólidos do 3D projetados no plano.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import cached_property
from itertools import pairwise

import numpy as np

from estructo.geometria import poligonos as pg
from estructo.geometria.guardados import Guardados
from estructo.modelo import barras_de_aco as ba
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo.consistencia_planta import memorizado
from estructo.modelo.perfis_metalicos import flexivel, linhas_do_lance
from estructo.modelo.vistas_trabalho import VistaTrabalho, escalar, vetorial

Ponto2 = tuple[float, float]
Ponto3 = tuple[float, float, float]
PROFUNDIDADE = 0.30              # m para cada lado do plano: o que está dentro conta como sendo da vista
TOL_NO_PLANO = 0.02              # m: a captura leva ao ponto real quando ele está a até isto do plano
TOL_COTA = 0.02                  # m: o traço nesta distância da cota do pavimento é do pavimento
TOL_PRUMO = 0.01                 # m
AUTOMATICO, SO_BARRA = "Automático", "Barra"
MODOS = (AUTOMATICO, SO_BARRA)
CHAPA, PARAFUSOS = "Chapa", "Parafusos"                 # MET.25: peças de detalhe, sem linha de cálculo
DETALHES = (CHAPA, PARAFUSOS)
_LINHAS, _CORPOS, _AFASTADO = Guardados(1 << 14), Guardados(1 << 15), Guardados(1 << 15)          # MT.1: por sólido e por vista


@dataclass(frozen=True)
class Peca:
    """Um trecho: lance de pilar, trecho de viga ou barra, reta ou curva."""
    id: str
    tipo: str                    # "Pilar", "Viga", "Barra", "Chapa" ou "Parafusos"
    nome: str
    perfil: str
    a: Ponto3
    b: Ponto3
    pavimento_id: str = ""
    ocorrencia: int = 0          # do pavimento-tipo, na viga
    arco: tuple[Ponto3, ...] = ()        # AS.4c: os vértices da linha da barra curva, de `a` a `b`
    curva: object = None                 # o `modelo.arcos.Arco` dela

    @property
    def linha(self) -> tuple[Ponto3, ...]:
        return self.arco or (self.a, self.b)

    @property
    def barra_de_aco(self) -> bool:
        """IU.EX3: o lance, o trecho ou a barra em perfil; o de concreto e o detalhe, não."""
        return self.tipo == "Barra" or bool(self.perfil) and self.tipo not in DETALHES

    @cached_property
    def comprimento(self) -> float:
        return math.dist(self.a, self.b) if self.curva is None else self.curva.comprimento

    def em(self, t: float) -> Ponto3:
        """O ponto na fração `t` da linha."""
        return _entre(self.a, self.b, t) if self.curva is None else self.curva.em(t * self.comprimento)

    def nela(self, p: Ponto3) -> Ponto3:
        """O ponto da linha no lugar de `p`, que está num dos trechos retos do desenho."""
        return p if self.curva is None else self.curva.em(self.curva.abscissa(p))


@dataclass(frozen=True)
class NaVista:
    peca: Peca
    situacao: str                # "no plano", "cruza" ou "fora"
    a: Ponto2
    b: Ponto2                    # na que cruza, igual a `a`: o ponto em que ela fura o plano
    contorno: tuple[Ponto2, ...] = ()
    arestas: tuple[tuple[Ponto2, Ponto2], ...] = ()
    arco: tuple[Ponto2, ...] = ()        # AS.4c: a linha da barra curva, no plano ou projetada

    @property
    def linha(self) -> tuple[Ponto2, ...]:
        return self.arco or (self.a, self.b)


@dataclass(frozen=True)
class Referencia:
    """Reta a·x + b·y = c do plano: o nível de um pavimento ou um eixo de locação."""
    nome: str
    tipo: str                    # "Nível" ou "Eixo"
    a: float
    b: float
    c: float


@dataclass(frozen=True)
class Captura:
    tipo: str                    # "Extremo", "Meio", "Divisão", "Cruzamento", "Fura o plano", "Interseção", "Perpendicular", "Direção da peça",
                                 # "Canto", "Face" ou "Sobre"
    ponto: Ponto2
    espaco: Ponto3
    nome: str = ""


@dataclass
class Conteudo:
    vista: VistaTrabalho
    pecas: list[NaVista] = field(default_factory=list)
    referencias: list[Referencia] = field(default_factory=list)
    capturas: list[Captura] = field(default_factory=list)

    @cached_property
    def cantos(self) -> list[Captura]:
        """MET.25: os cantos das peças no plano, para a chapa e os parafusos; só a barra não captura neles."""
        por_ponto = {(round(q[0], 4), round(q[1], 4)): p.peca.nome for p in self.pecas if p.situacao != "fora" for a in p.arestas for q in a}
        return [Captura("Canto", q, self.vista.no_espaco(*q), nome) for q, nome in por_ponto.items()]

    @property
    def caixa(self) -> tuple[float, float, float, float]:
        ps = [q for p in self.pecas if p.situacao != "fora" for q in (*p.contorno, p.a, p.b)] \
            or [q for p in self.pecas for q in p.linha] or [(0.0, 0.0), (10.0, 6.0)]
        xs, ys = zip(*ps)
        return min(xs), min(ys), max(xs), max(ys)


# --- as peças do edifício -------------------------------------------------------------------------------------------
def pecas(edificio) -> list[Peca]:
    from estructo.geometria.solidos import _desnivel_auxiliar, eixo_no_centroide, solidos_do_pilar
    from estructo.modelo import pavimento_tipo as pt
    from estructo.modelo import pilar_inclinado as pi
    saida = []
    for pilar in edificio.pilares:
        for s in solidos_do_pilar(edificio, pilar):
            if s.z1 - s.z0 <= pg.TOL or pi.eh_inclinado(pilar):
                continue
            lance = pilar.lance(s.pavimento_id)
            x, y = (round(c, 6) + 0.0 for c in pg.centroide(s.contorno))
            saida.append(Peca(pilar.id, "Pilar", pilar.nome, lance.perfil if lance else "", (x, y, s.z0), (x, y, s.z1), s.pavimento_id))
    for pav in edificio.pavimentos:
        for inst in edificio.instancias_de(pav.id):
            for viga in pav.vigas:
                v = pt.ler(viga, pav.id, inst.indice)
                if len(v.pontos) < 2:
                    continue
                nivel = inst.cota - _desnivel_auxiliar(edificio, pav.id, v)
                pts = eixo_no_centroide(v.pontos, v.b, v.alinhamento, v.excentricidade)
                total = sum(math.dist(p, q) for p, q in zip(pts, pts[1:])) or 1.0
                fim, s, zs = v.dfs if v.dfs_fim is None else v.dfs_fim, 0.0, []
                for k, p in enumerate(pts):
                    s += math.dist(p, pts[k - 1]) if k else 0.0
                    zs.append(nivel - v.dfs - (fim - v.dfs) * s / total)
                saida += [Peca(v.id, "Viga", v.nome, v.perfil, (*p, z), (*q, w), pav.id, inst.indice)
                          for p, q, z, w in zip(pts, pts[1:], zs, zs[1:]) if math.dist(p, q) > pg.TOL]
    saida += [Peca(b.id, "Barra", b.nome, bm.rotulo_do_perfil(b), b.inicio, b.fim, arco=bm.linha(b) if b.flecha else (), curva=bm.arco(b)) for b in edificio.barras_metalicas]
    return saida


def detalhes(edificio) -> list[Peca]:
    """MET.25: as chapas e os grupos de parafusos. As pontas são as da caixa, só para saber onde a peça está."""
    saida = []
    for c in edificio.chapas_metalicas:
        xs, ys = zip(*c.contorno)
        saida.append(Peca(c.id, CHAPA, c.nome, "", c.ponto(min(xs), min(ys)), c.ponto(max(xs), max(ys))))
    for g in edificio.parafusos_metalicos:
        a, b = ([f(p[k] for p in g.lugares) for k in range(3)] for f in (min, max))
        saida.append(Peca(g.id, PARAFUSOS, g.nome, "", tuple(a), tuple(b)))
    return saida


# --- a vista --------------------------------------------------------------------------------------------------------
def conteudo(edificio, vista: VistaTrabalho, divisoes: int = 2, profundidade: float = PROFUNDIDADE, mostra=None, solidos=None) -> Conteudo:
    """`mostra`: Peca → False na que está em layer oculto (IU.LM1) ou oculta com o conjunto dela (MET.26). `solidos`: os `prontos` já lidos."""
    with memorizado({}):                   # MT.1: os lances de cada pilar uma vez só
        return _conteudo(edificio, vista, divisoes, profundidade, mostra, prontos(edificio) if solidos is None else solidos)


def _conteudo(edificio, vista: VistaTrabalho, divisoes: int, profundidade: float, mostra, solidos: dict) -> Conteudo:
    c = Conteudo(vista, referencias=referencias(edificio, vista))
    plano = repr((vista.origem, vista.u, vista.v))
    vistas, corpos = [], []                                  # os argumentos de cada `NaVista` e os sólidos do que tem corpo na vista
    todas = pecas(edificio) if mostra is None else list(filter(mostra, pecas(edificio)))
    pontas = np.array([(p.a, p.b) for p in todas], float).reshape(-1, 3)
    pontas = np.column_stack([_na_direcao(pontas, vista, e) for e in (vista.u, vista.v, vista.normal)]).tolist()
    afastadas = {b.id: b for b in edificio.barras_metalicas if b.desloc_lateral or b.desloc_altura}
    for p, (xa, ya, da), (xb, yb, db) in zip(todas, pontas[::2], pontas[1::2]):
        if p.arco:
            vistas.append((p, "curva", _da_curva(edificio, p, vista, solidos, profundidade, plano), None))
            corpos.append([])
            continue
        if abs(da) <= profundidade and abs(db) <= profundidade or p.id in afastadas and _perfil_no_plano(afastadas[p.id], da, db, vista, profundidade):
            situacao, a, b = "no plano", (xa, ya), (xb, yb)
            if math.dist(a, b) <= TOL_NO_PLANO:                  # curta e perpendicular ao plano
                situacao = "cruza"
        elif min(da, db) <= profundidade and max(da, db) >= -profundidade and abs(da - db) > 1e-9:
            t = min(1.0, max(0.0, da / (da - db)))
            situacao = "cruza"
            a = b = (xa + t * (xb - xa), ya + t * (yb - ya))
        else:
            situacao, a, b = "fora", (xa, ya), (xb, yb)
        reto = situacao == "cruza" and math.dist((xa, ya), (xb, yb)) <= 1e-6 * math.dist(p.a, p.b) + 1e-6
        vistas.append((p, situacao, a, b))
        corpos.append(solidos_da_peca(edificio, p, solidos) if situacao == "no plano" or reto else [])
    das_chapas = [p for p in detalhes(edificio) if mostra is None or mostra(p)]
    for p, (perto, longe) in zip(das_chapas, _afastamentos([solidos[p.id] for p in das_chapas], vista, plano)):
        dentro = perto <= profundidade and longe >= -profundidade
        vistas.append((p, "no plano" if dentro else "fora", None, None))
        corpos.append(solidos[p.id] if dentro else [])
    chapas = {x.id: x for x in edificio.chapas_metalicas}
    for (p, situacao, a, b), meus, (contorno, arestas) in zip(vistas, corpos, _corpos(corpos, vista, plano)):
        if situacao == "curva":
            c.pecas += a
            continue
        if meus and p.tipo == CHAPA and p.id in chapas:
            contorno = _de_frente(chapas[p.id], meus, vista, plano) or contorno
        if a is None and situacao == "fora":
            a, b = vista.no_plano(p.a)[:2], vista.no_plano(p.b)[:2]
        elif a is None:
            xs, ys = zip(*contorno) if contorno else ((0.0,), (0.0,))
            meio = (min(ys) + max(ys)) / 2
            a, b = (min(xs), meio), (max(xs), meio)
        c.pecas.append(NaVista(p, situacao, a, b, contorno, arestas))
    c.capturas = _capturas(c, divisoes)
    return c


def _perfil_no_plano(b, da: float, db: float, vista: VistaTrabalho, profundidade: float) -> bool:
    """AS.9z2: a longarina encostada no pilar tem a linha no eixo dele; na vista ela está onde o perfil está."""
    if abs(da - db) > TOL_NO_PLANO:
        return False
    return abs(da + escalar(bm.deslocamento(b), vista.normal)) - max(bm.meias_medidas(b.perfil, 0)) <= profundidade


def _da_curva(edificio, p: Peca, vista: VistaTrabalho, solidos: dict, profundidade: float, plano: str) -> list[NaVista]:
    """AS.4c: a barra curva inteira na vista ou um ponto em cada lugar em que ela fura o plano."""
    qs = [vista.no_plano(q) for q in p.linha]
    ds, linha = [q[2] for q in qs], tuple(q[:2] for q in qs)
    if max(map(abs, ds)) <= profundidade:
        return [NaVista(p, "no plano", linha[0], linha[-1], *_corpo_da_curva(solidos_da_peca(edificio, p, solidos), vista, plano), arco=linha)]
    fura = [_entre(a, b, d / (d - e)) for a, b, d, e in zip(linha, linha[1:], ds, ds[1:]) if d * e < 0.0 or e == 0.0]
    return [NaVista(p, "cruza", x, x) for x in fura] or [NaVista(p, "fora", linha[0], linha[-1], arco=linha)]


def referencias(edificio, vista: VistaTrabalho) -> list[Referencia]:
    """Os níveis e os eixos de locação que cortam o plano."""
    saida = []
    for inst in edificio.instancias():
        saida += _reta(vista, inst.nome, "Nível", (0.0, 0.0, inst.cota), (0.0, 0.0, 1.0))
    for eixo in edificio.eixos:
        if len(eixo.pontos) == 2 and math.dist(*eixo.pontos) > 1e-6:
            (x0, y0), (x1, y1) = eixo.pontos
            n = math.dist(*eixo.pontos)
            saida += _reta(vista, eixo.nome, "Eixo", (x0, y0, 0.0), ((y0 - y1) / n, (x1 - x0) / n, 0.0))
    return saida


def _reta(vista, nome: str, tipo: str, ponto, normal) -> list[Referencia]:
    a, b = escalar(normal, vista.u), escalar(normal, vista.v)
    n = math.hypot(a, b)
    if n < 1e-6:
        return []                                                # paralelo à vista
    return [Referencia(nome, tipo, a / n, b / n, escalar(normal, [p - o for p, o in zip(ponto, vista.origem)]) / n)]


def _linhas_de(s) -> tuple[np.ndarray, np.ndarray]:
    """(vértices n × 3, arestas m × 2) do sólido; do prisma, os dois contornos e as quinas."""
    if getattr(s, "vertices", ()):
        return np.array(s.vertices, float).reshape(-1, 3), np.array(s.arestas, int).reshape(-1, 2)
    n = len(s.contorno)
    i = np.arange(n)
    j = (i + 1) % n
    quinas = np.array(sorted(linhas_do_lance(getattr(s, "perfil", ""), n)), int)
    pares = np.concatenate([np.column_stack(x) for x in ((i, j), (i + n, j + n), (quinas, quinas + n))])
    return np.array([(x, y, z) for z in (s.z0, s.z1) for x, y in s.contorno], float).reshape(-1, 3), pares


def _linhas(s) -> tuple[np.ndarray, np.ndarray]:
    return _LINHAS(id(s), lambda: _linhas_de(s), (s,))


def _na_direcao(pontos: np.ndarray, vista: VistaTrabalho, e) -> np.ndarray:
    d = pontos - np.array(vista.origem, float)
    return d[:, 0] * e[0] + d[:, 1] * e[1] + d[:, 2] * e[2]


def _dos_que_faltam(memo: Guardados, grupos, plano: str, fazer) -> list:
    """O guardado de cada grupo de sólidos nesta vista; `fazer(grupos)` calcula juntos os que faltam."""
    chaves = [(plano, *map(id, solidos)) for solidos in grupos]
    faltam = {chave: solidos for chave, solidos in zip(chaves, grupos) if solidos and chave not in memo}
    novos = dict(zip(faltam, fazer(list(faltam.values())))) if faltam else {}
    return [memo(chave, lambda c=chave, x=solidos: novos[c] if c in novos else fazer([x])[0], tuple(solidos)) if solidos else None
            for chave, solidos in zip(chaves, grupos)]


def _afastamentos(grupos, vista: VistaTrabalho, plano: str) -> list[tuple[float, float]]:
    """De cada grupo de sólidos, a menor e a maior distância ao plano da vista."""
    def fazer(faltam):
        pontos = [np.concatenate([_linhas(s)[0] for s in solidos]) for solidos in faltam]
        ds, comeco = _na_direcao(np.concatenate(pontos), vista, vista.normal), np.cumsum([0, *map(len, pontos[:-1])])
        return list(zip(np.minimum.reduceat(ds, comeco).tolist(), np.maximum.reduceat(ds, comeco).tolist()))
    return [x or (math.inf, -math.inf) for x in _dos_que_faltam(_AFASTADO, grupos, plano, fazer)]


def _corpos(grupos, vista: VistaTrabalho, plano: str) -> list[tuple[tuple, tuple]]:
    """Contorno e arestas de cada grupo de sólidos, projetados na vista."""
    return [x or ((), ()) for x in _dos_que_faltam(_CORPOS, grupos, plano, lambda faltam: _projetar(faltam, vista))]


def _projetar(grupos, vista: VistaTrabalho) -> list[tuple[tuple, tuple]]:
    import shapely
    pontos, pares, do_ponto, do_par, base = [], [], [], [], 0
    for k, solidos in enumerate(grupos):
        for s in solidos:
            vs, ij = _linhas(s)
            pontos.append(vs)
            pares.append(ij + base)
            do_ponto.append(np.full(len(vs), k))
            do_par.append(np.full(len(ij), k))
            base += len(vs)
    pontos, pares, do_ponto, do_par = map(np.concatenate, (pontos, pares, do_ponto, do_par))
    xy = np.column_stack([_na_direcao(pontos, vista, e) for e in (vista.u, vista.v)])
    a, b = xy[pares[:, 0]], xy[pares[:, 1]]
    ficam = np.hypot(*(a - b).T) > 1e-6
    a, b, do_par = np.round(a[ficam], 5), np.round(b[ficam], 5), do_par[ficam]
    troca = (b[:, 0] < a[:, 0]) | (b[:, 0] == a[:, 0]) & (b[:, 1] < a[:, 1])
    a[troca], b[troca] = b[troca], a[troca]
    linhas = np.column_stack([do_par, a, b])
    linhas = linhas[np.lexsort(linhas.T[::-1])]              # por grupo e, nele, na ordem das pontas
    linhas = linhas[np.concatenate([[True], (linhas[1:] != linhas[:-1]).any(axis=1)])] if len(linhas) else linhas
    corte = np.searchsorted(linhas[:, 0], np.arange(len(grupos) + 1)).tolist()
    arestas = [((x0, y0), (x1, y1)) for x0, y0, x1, y1 in linhas[:, 1:].tolist()]
    cascos = shapely.convex_hull(shapely.multipoints(xy, indices=do_ponto))
    return [(tuple(casco.exterior.coords)[:-1] if casco.geom_type == "Polygon" else (), tuple(arestas[i:j]))
            for casco, i, j in zip(cascos.tolist(), corte, corte[1:])]


def _corpo_da_curva(solidos, vista: VistaTrabalho, plano: str) -> tuple[tuple, tuple]:
    """O contorno da barra curva é a sombra dela, e não o casco: o vão embaixo do arco fica de fora."""
    if not solidos:
        return (), ()

    def contorno() -> tuple:
        sombra = _sombra(vista, solidos)
        return tuple(sombra.exterior.coords)[:-1] if sombra.geom_type == "Polygon" else ()
    return _CORPOS(("sombra", plano, *map(id, solidos)), contorno, tuple(solidos)), _corpos([solidos], vista, plano)[0][1]


def _de_frente(chapa, solidos, vista: VistaTrabalho, plano: str) -> tuple | None:
    """O contorno da chapa vista de frente, com os recortes dela; None nas outras posições."""
    def contorno():
        if abs(abs(escalar(vetorial(chapa.u, chapa.v), vista.normal)) - 1.0) >= 1e-6:
            return None
        return tuple(vista.no_plano(chapa.ponto(*p))[:2] for p in chapa.contorno)
    return _CORPOS(("frente", plano, *map(id, solidos)), contorno, tuple(solidos))


def _sombra(vista: VistaTrabalho, solidos):
    """A da peça curva no plano da vista, pela união das faces da malha."""
    import numpy as np
    import shapely
    faces = []
    for s in solidos:
        q = np.array([vista.no_plano(v)[:2] for v in s.vertices])[np.array(s.triangulos)]
        u, w = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]
        faces.append(q[np.abs(u[:, 0] * w[:, 1] - u[:, 1] * w[:, 0]) > 1e-9])
    aneis = np.concatenate(faces)
    return shapely.union_all(shapely.polygons(aneis), grid_size=1e-6)


def solidos_da_peca(edificio, peca: Peca, guardados: dict) -> list:
    """Do pilar, só os do lance; da viga, os do trecho. `guardados` evita refazer os do mesmo elemento."""
    if peca.id not in guardados:
        guardados[peca.id] = _solidos(edificio, peca)
    meio, saida = [(a + b) / 2 for a, b in zip(peca.a, peca.b)], []
    for s in guardados[peca.id]:
        x0, y0, z0, x1, y1, z1 = s.caixa
        if peca.tipo == "Pilar" and not z0 - 1e-6 <= meio[2] <= z1 + 1e-6:
            continue
        if peca.tipo == "Viga" and not (min(peca.a[2], peca.b[2]) - 2.0 <= z1 <= max(peca.a[2], peca.b[2]) + 0.5
                                        and _perto_do_trecho(((x0 + x1) / 2, (y0 + y1) / 2), peca)):
            continue
        saida.append(s)
    return saida


def vigas_prontas(edificio) -> dict[str, list]:
    """Os sólidos de todas as vigas de aço numa leitura só, para começar o `guardados` de `solidos_da_peca`."""
    from estructo.geometria.solidos_metalicos import das_vigas
    return {i: s for i, s in das_vigas(edificio).items() if s}


def prontos(edificio) -> dict[str, list]:
    """MT.1: os sólidos dos pilares, das vigas de aço, das barras, das chapas e dos parafusos numa leitura só. Peça por peça, cada uma procura a si
    mesma no edifício e relê as ligações."""
    from estructo.geometria import pecas_de_aco as pa
    from estructo.geometria.solidos import solidos_do_pilar
    from estructo.geometria.solidos_metalicos import da_barra, do_pilar
    from estructo.modelo.ligacoes_modelo import dos_perfis
    with pa.lendo(edificio):
        saida, ligadas = vigas_prontas(edificio), dos_perfis(edificio)
        saida.update((p.id, do_pilar(edificio, p, solidos_do_pilar(edificio, p), ligadas)) for p in edificio.pilares)
        saida.update((b.id, da_barra(edificio, b, ligadas)) for b in edificio.barras_metalicas)
        saida.update((c.id, pa.solidos_da_chapa(edificio, c)) for c in edificio.chapas_metalicas)
        saida.update((g.id, pa.solidos_dos_parafusos(edificio, g)) for g in edificio.parafusos_metalicos)
    return saida


def _solidos(edificio, peca: Peca) -> list:
    from estructo.geometria.solidos import solidos_do_elemento
    if peca.tipo == "Viga" and peca.perfil:
        from estructo.geometria.solidos_metalicos import das_vigas
        prontos = das_vigas(edificio, {peca.id}).get(peca.id)
        if prontos:
            return prontos
    return solidos_do_elemento(edificio, peca.id)


def _perto_do_trecho(ponto, peca: Peca) -> bool:
    return _distancia_ao_segmento(ponto, peca.a[:2], peca.b[:2])[0] < 1.0


def _distancia_ao_segmento(p, a, b) -> tuple[float, float]:
    """(distância, fração do segmento) do ponto mais próximo."""
    d2 = sum((y - x) ** 2 for x, y in zip(a, b))
    t = 0.0 if d2 <= 0 else min(1.0, max(0.0, sum((q - x) * (y - x) for q, x, y in zip(p, a, b)) / d2))
    return math.dist(p, [x + t * (y - x) for x, y in zip(a, b)]), t


def _distancia_a_linha(p, linha) -> float:
    return min(_distancia_ao_segmento(p, a, b)[0] for a, b in pairwise(linha))


# --- capturas -------------------------------------------------------------------------------------------------------
def _capturas(c: Conteudo, divisoes: int) -> list[Captura]:
    saida, vistos = [], set()

    def por(tipo: str, ponto, espaco=None, nome: str = "") -> None:
        chave = (round(ponto[0], 3), round(ponto[1], 3))
        if chave in vistos:
            return
        vistos.add(chave)
        real = espaco is not None and abs(c.vista.no_plano(espaco)[2]) <= TOL_NO_PLANO
        saida.append(Captura(tipo, tuple(ponto), tuple(espaco) if real else c.vista.no_espaco(*ponto), nome))
    no_plano = [p for p in c.pecas if p.situacao == "no plano" and p.peca.tipo not in DETALHES]
    for p in no_plano:
        por("Extremo", p.a, p.peca.a, p.peca.nome)
        por("Extremo", p.b, p.peca.b, p.peca.nome)
    for p in c.pecas:
        if p.situacao == "cruza":
            por("Fura o plano", p.a, None, p.peca.nome)
    retas = c.referencias
    for i, r in enumerate(retas):
        for s in retas[i + 1:]:
            det = r.a * s.b - s.a * r.b
            if abs(det) > 1e-6:
                por("Cruzamento", ((r.c * s.b - s.c * r.b) / det, (r.a * s.c - s.a * r.c) / det), None, f"{r.nome} × {s.nome}")
    pontas = np.array([(*p.a, *p.b) for p in no_plano], float).reshape(-1, 4)
    curvas = np.array([bool(p.arco) for p in no_plano], bool)
    for i, p in enumerate(no_plano):
        for q in (no_plano[k] for k in _que_cruzam(pontas, i, curvas)):
            for a, b in pairwise(p.linha):
                for d, e in pairwise(q.linha):
                    if (x := _cruzam(a, b, d, e)) is not None:
                        por("Interseção", x, None, f"{p.peca.nome} × {q.peca.nome}")
        for r in retas:
            for a, b, ea, eb in _trechos(p):
                fa, fb = (r.a * x + r.b * y - r.c for x, y in (a, b))
                if fa * fb < 0.0:
                    t = fa / (fa - fb)
                    por("Interseção", _entre(a, b, t), _entre(ea, eb, t), f"{p.peca.nome} × {r.nome}")
    for p in no_plano:
        for k in range(1, max(1, divisoes)):
            espaco = p.peca.em(k / divisoes)
            por("Meio" if 2 * k == divisoes else "Divisão", c.vista.no_plano(espaco)[:2], espaco, p.peca.nome)
    return saida


def _trechos(p: NaVista):
    """(a, b, a no espaço, b no espaço) de cada trecho reto da linha da peça."""
    return [(*q, *e) for q, e in zip(pairwise(p.linha), pairwise(p.peca.linha))]


def _entre(a, b, t: float) -> tuple:
    return tuple(x + t * (y - x) for x, y in zip(a, b))


def _que_cruzam(pontas: np.ndarray, i: int, curvas: np.ndarray) -> list[int]:
    """MT.1: as linhas (n × 4) depois de `i` que podem cruzá-la; a conta exata é de `_cruzam`. A curva não é a reta entre as pontas dela, e vai sempre."""
    if curvas[i]:
        return list(range(i + 1, len(pontas)))
    ax, ay, bx, by = pontas[i]
    outras = pontas[i + 1:]
    ux, uy, vx, vy = bx - ax, by - ay, outras[:, 2] - outras[:, 0], outras[:, 3] - outras[:, 1]
    wx, wy, det = outras[:, 0] - ax, outras[:, 1] - ay, ux * vy - uy * vx
    folga = 1e-6 * np.abs(det) + 1e-15
    t, s = (wx * vy - wy * vx) * np.sign(det), (wx * uy - wy * ux) * np.sign(det)
    fim = np.abs(det) + folga
    return (np.flatnonzero(curvas[i + 1:] | (det != 0.0) & (t >= -folga) & (t <= fim) & (s >= -folga) & (s <= fim)) + i + 1).tolist()


def _cruzam(a, b, c, d):
    ux, uy, vx, vy = b[0] - a[0], b[1] - a[1], d[0] - c[0], d[1] - c[1]
    det = ux * vy - uy * vx
    if abs(det) <= 1e-9 * (math.hypot(ux, uy) * math.hypot(vx, vy) + 1e-12):
        return None
    t = ((c[0] - a[0]) * vy - (c[1] - a[1]) * vx) / det
    s = ((c[0] - a[0]) * uy - (c[1] - a[1]) * ux) / det
    return _entre(a, b, t) if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= s <= 1 + 1e-9 else None


def pe_da_perpendicular(p, a, b):
    """O ponto do trecho `a`–`b` em que a reta que sai de `p` chega a 90°; None fora do trecho, nas pontas dele ou com `p` já em cima dele."""
    d2 = sum((y - x) ** 2 for x, y in zip(a, b))
    t = sum((q - x) * (y - x) for q, x, y in zip(p, a, b)) / d2 if d2 > 0 else 0.0
    pe = _entre(a, b, t)
    return pe if 1e-6 < t < 1 - 1e-6 and math.dist(p, pe) > 1e-3 else None


def na_direcao(ponto, fixo, origem):
    """O ponto mais perto de `ponto` na reta da peça, de `fixo` para `origem`, com o comprimento em centímetros inteiros; None para trás de `fixo`."""
    comprimento = math.dist(fixo, origem)
    if comprimento < 1e-9:
        return None
    u = [(y - x) / comprimento for x, y in zip(fixo, origem)]
    t = round(sum((q - x) * v for q, x, v in zip(ponto, fixo, u)), 2)
    return tuple(round(x + t * v, 6) + 0.0 for x, v in zip(fixo, u)) if t > 0 else None


def capturar(c: Conteudo, ponto: Ponto2, raio: float, fixo: Ponto2 | None = None, origem: Ponto2 | None = None,
             no_corpo: bool = False) -> Captura | None:
    """O ponto notável mais perto do cursor; sem nenhum no raio, o ponto mais perto de uma barra ou referência. `fixo`: de onde o traço sai, que dá o
    pé da perpendicular nas barras. `origem`: a ponta que se move, que com `fixo` dá a direção da peça (IU.TM3).
    `no_corpo` (chapa e parafusos): também os cantos e as faces das peças."""
    perto = min((*c.capturas, *c.cantos) if no_corpo else c.capturas, key=lambda k: math.dist(k.ponto, ponto), default=None)
    if perto is not None and math.dist(perto.ponto, ponto) <= raio:
        return perto
    if fixo is not None:
        pes = [(math.dist(q, ponto), k, q) for k, p in enumerate(c.pecas)
               if p.situacao == "no plano" and p.peca.tipo not in DETALHES and (q := pe_da_perpendicular(fixo, p.a, p.b))]
        if pes and min(pes)[0] <= raio:
            _d, k, q = min(pes)
            return Captura("Perpendicular", q, c.vista.no_espaco(*q), c.pecas[k].peca.nome)
        if origem is not None and (q := na_direcao(ponto, fixo, origem)) is not None and math.dist(q, ponto) <= raio * 0.6:
            return Captura("Direção da peça", q, c.vista.no_espaco(*q))
    if no_corpo:
        faces = [(_distancia_ao_segmento(ponto, a, b), a, b, p.peca.nome) for p in c.pecas if p.situacao != "fora" for a, b in p.arestas]
        if faces and (melhor := min(faces, key=lambda f: f[0][0]))[0][0] <= raio * 0.6:
            q = _entre(*melhor[1:3], melhor[0][1])
            return Captura("Face", q, c.vista.no_espaco(*q), melhor[3])
    melhor = None
    for p in c.pecas:
        for a, b, ea, eb in _trechos(p) if p.situacao == "no plano" and p.peca.tipo not in DETALHES else ():
            d, t = _distancia_ao_segmento(ponto, a, b)
            if d <= raio * 0.6 and (melhor is None or d < melhor[0]):
                espaco = p.peca.nela(_entre(ea, eb, t))
                melhor = (d, c.vista.no_plano(espaco)[:2] if p.arco else _entre(a, b, t), espaco, p.peca.nome)
    for r in c.referencias if melhor is None else ():
        d = r.a * ponto[0] + r.b * ponto[1] - r.c
        if abs(d) <= raio * 0.6 and (melhor is None or abs(d) < melhor[0]):
            melhor = (abs(d), (ponto[0] - d * r.a, ponto[1] - d * r.b), None, r.nome)
    if melhor is None:
        return None
    _d, q, espaco, nome = melhor
    if espaco is None or abs(c.vista.no_plano(espaco)[2]) > TOL_NO_PLANO:
        espaco = c.vista.no_espaco(*q)
    return Captura("Sobre", tuple(q), tuple(espaco), nome)


def peca_no_ponto(c: Conteudo, ponto: Ponto2, raio: float) -> Peca | None:
    # a chapa e o parafuso ficam por cima do perfil: ganham dele no clique
    dentro = [(0.0 if p.contorno and pg.ponto_no_poligono(ponto, p.contorno) != pg.FORA
               else _distancia_a_linha(ponto, p.linha), -DETALHES.index(p.peca.tipo) - 1.0 if p.peca.tipo in DETALHES
               else _distancia_a_linha(ponto, p.linha), k)
              for k, p in enumerate(c.pecas) if p.situacao != "fora"]
    melhor = min(dentro, default=None)
    return c.pecas[melhor[2]].peca if melhor is not None and melhor[0] <= raio else None


# --- coordenada digitada --------------------------------------------------------------------------------------------
def ponto_digitado(texto: str, vista: VistaTrabalho, anterior: Ponto2 | None = None, cursor: Ponto2 | None = None) -> Ponto2:
    """O ponto da vista escrito pelo usuário, em metros: «x;y» na vista, «x;y;z» do edifício, «@dx;dy» a partir do último
    ponto, «L<ângulo» em graus a partir do último ponto e «L» na direção do cursor. ValueError com o motivo."""
    t = texto.strip().replace(" ", "")
    relativo = t.startswith("@")
    t = t.lstrip("@")
    if not t:
        raise ValueError("digite a coordenada")
    if (relativo or "<" in t or ";" not in t) and anterior is None:
        raise ValueError("a medida relativa precisa do primeiro ponto")
    if "<" in t:
        comprimento, graus = (_numero(x) for x in t.split("<", 1))
        ang = math.radians(graus)
        return anterior[0] + comprimento * math.cos(ang), anterior[1] + comprimento * math.sin(ang)
    valores = [_numero(x) for x in t.split(";")]
    if len(valores) == 1:
        if cursor is None or math.dist(cursor, anterior) < 1e-9:
            raise ValueError("aponte a direção com o cursor")
        k = valores[0] / math.dist(cursor, anterior)
        return anterior[0] + k * (cursor[0] - anterior[0]), anterior[1] + k * (cursor[1] - anterior[1])
    if len(valores) == 2:
        return (anterior[0] + valores[0], anterior[1] + valores[1]) if relativo else (valores[0], valores[1])
    if len(valores) == 3 and not relativo:
        x, y, d = vista.no_plano(valores)
        if abs(d) > TOL_NO_PLANO:
            raise ValueError(f"o ponto está a {abs(d):.2f} m do plano da vista".replace(".", ","))
        return x, y
    raise ValueError("coordenada inválida")


def _numero(t: str) -> float:
    try:
        v = float(t.replace(",", "."))
    except ValueError:
        raise ValueError(f"número inválido: {t or 'vazio'}") from None
    if not math.isfinite(v):
        raise ValueError(f"número inválido: {t}")
    return v


# --- lançamento -----------------------------------------------------------------------------------------------------
def tipo_do_traco(edificio, a, b, modo: str = AUTOMATICO, perfil: str = "") -> str:
    """O que o traço de `a` a `b` cria: "Pilar" quando é de prumo entre dois pavimentos, "Viga" quando corre na cota de um
    pavimento e "Barra" no resto e no perfil que só existe em barra (a dupla cantoneira e os dois U)."""
    if modo != AUTOMATICO or ba.familia_de(perfil) in ba.SO_DE_BARRA:
        return "Barra"
    if math.dist(a[:2], b[:2]) <= TOL_PRUMO:
        plantas = _pavimentos_do_pilar(edificio, a[2], b[2])
        return "Pilar" if plantas is not None else "Barra"
    if abs(a[2] - b[2]) <= TOL_PRUMO and _na_cota(edificio, a[2]) is not None:
        return "Viga"
    return "Barra"


def _na_cota(edificio, z: float):
    return next((i for i in edificio.instancias() if abs(i.cota - z) <= TOL_COTA), None)


def _pavimentos_do_pilar(edificio, z0: float, z1: float) -> tuple[str, str] | None:
    """(nasce, morre). O pilar passa em todas as repetições de um pavimento: só vale o trecho que começa na primeira e
    termina na última."""
    baixo, alto = _na_cota(edificio, min(z0, z1)), _na_cota(edificio, max(z0, z1))
    if baixo is None or alto is None or baixo.cota >= alto.cota:
        return None
    ultima = max(i.indice for i in edificio.instancias_de(alto.pavimento_id))
    primeira_de_cima = max(i.indice for i in edificio.instancias_de(baixo.pavimento_id))
    if alto.indice != ultima or baixo.pavimento_id != alto.pavimento_id and baixo.indice != primeira_de_cima:
        return None
    return (baixo.pavimento_id, alto.pavimento_id) if baixo.pavimento_id != alto.pavimento_id else None


def lancar(edificio, a, b, perfil: str, modo: str = AUTOMATICO, *, funcao: str = bm.FUNCOES[0], angulo: float = 0.0,
           articulada: bool = False, so_tracao: bool = False, padroes=()) -> cm.Diferenca:
    """A diferença que lança o perfil de `a` a `b` (x, y e cota). `angulo` em rad."""
    from estructo.modelo.pre_moldado import e_misto
    from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
    a, b = (tuple(round(float(c), 6) for c in p) for p in (a, b))
    if math.dist(a, b) < bm.COMPRIMENTO_MINIMO:
        raise cm.ComandoRecusado("os dois pontos são quase o mesmo")
    tipo = tipo_do_traco(edificio, a, b, modo, perfil)
    padroes = list(padroes)
    if tipo == "Pilar":
        nasce, morre = _pavimentos_do_pilar(edificio, a[2], b[2])
        ja = _pilar_ali(edificio, a, b)
        if ja is not None:
            raise cm.ComandoRecusado(f"o pilar {ja.nome} já está nesse trecho")
        pilar = el.Pilar(nome=proximo_titulo(padrao_do_tipo(padroes, "Pilar"), [p.nome for p in edificio.pilares]), x=a[0], y=a[1],
                         angulo=angulo, nasce_pavimento_id=nasce, morre_pavimento_id=morre, lances=[el.LancePilar("", perfil=perfil)],
                         moldada_no_local=e_misto(edificio))
        el.sincronizar_perfil(pilar.lances[0])
        return cm.criar(edificio, pilar)
    if tipo == "Viga":
        inst = _na_cota(edificio, a[2])
        pav = next(p for p in edificio.pavimentos if p.id == inst.pavimento_id)
        viga = el.Viga(nome=proximo_titulo(padrao_do_tipo(padroes, "Viga"), [v.nome for v in pav.vigas]), pontos=[a[:2], b[:2]],
                       perfil=perfil, moldada_no_local=e_misto(edificio))
        el.sincronizar_perfil(viga)
        return cm.criar(edificio, viga, pav.id)
    for x in edificio.barras_metalicas:
        if min(math.dist(a, x.inicio) + math.dist(b, x.fim), math.dist(a, x.fim) + math.dist(b, x.inicio)) < 0.01:
            raise cm.ComandoRecusado(f"a barra {x.nome} já está nesse lugar")
    if flexivel(perfil) and funcao not in bm.FLEXIVEIS:
        funcao = bm.PASSAM[0]
    extremos = {"articulada_inicio": articulada, "articulada_fim": articulada, "so_tracao": so_tracao, **bm.do_tirante(perfil)}
    return cm.criar(edificio, bm.BarraMetalica(bm.proximo_nome(edificio), inicio=a, fim=b, perfil=perfil, funcao=funcao, angulo=angulo, **extremos))


def _pilar_ali(edificio, a, b):
    z0, z1 = sorted((a[2], b[2]))
    return next((p for p in edificio.pilares for q in pecas_do_pilar(edificio, p)
                 if math.dist(q.a[:2], a[:2]) < 0.05 and min(q.b[2], z1) - max(q.a[2], z0) > 0.05), None)


def pecas_do_pilar(edificio, pilar) -> list[Peca]:
    return [p for p in pecas(edificio) if p.id == pilar.id]
