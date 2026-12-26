"""Os conjuntos soldados e as chapas do modelo (`modelo.pecas_soldadas`) na fabricação: marca, peso, chapas e furos (MET.25). Sem Qt.

Recebe a montagem de `aco.fabricacao` com as peças pelos critérios e as já detalhadas, junta as que as soldas de fábrica unem e devolve cada
conjunto como uma peça já detalhada (`aco.pecas_exatas.Exata`), que as listas e as pranchas já sabem ler. Tudo em mm.
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.aco import pecas_exatas as px
from estructo.geometria import chapa_dobrada as cd
from estructo.geometria import pecas_de_aco as pa
from estructo.geometria import vista_de_solidos as vs
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf

PREFIXO_DA_CHAPA, PREFIXO_DO_CONJUNTO = "CH", "CJ"          # a chapa do modelo; o conjunto sem perfil
MEIO_DO_ARREDONDAMENTO = 0.137   # mm: tira do limite do arredondamento as medidas terminadas em meio milímetro
MESMO_ENCONTRO = 50.0            # mm a mais que o par mais perto: os dois trechos da viga que passa pelo pilar
MEIA_ALMA = 25.0                 # mm, do eixo da peça


# --- faces das peças pelos critérios ------------------------------------------------------------------------------------
def faces_do_perfil(c) -> list[np.ndarray]:
    """As faces do perfil de um `fabricacao.Conjunto`, nos eixos dele, com os recortes das mesas: um prisma por trecho."""
    p = pf.perfil(c.perfil)
    secao = [(u * 1000, v * 1000) for u, v in pf.contorno(p)]
    ss = sorted({c.s0, c.s1, *(x for r in c.recortes for x in r[:2] if c.s0 < x < c.s1)})
    faces = []
    for a, b in zip(ss, ss[1:]):
        baixo, alto = -p.h / 2, p.h / 2
        for r0, r1, v0, v1 in c.recortes:
            if r0 <= a + 0.1 and r1 >= b - 0.1:
                baixo, alto = (max(baixo, v1), alto) if v0 <= -p.h / 2 + 0.1 else (baixo, min(alto, v0))
        contorno = _entre(secao, baixo, alto)
        novas = [np.array([(z, x, y) for x, y, z in f]) for f in vs.prisma(contorno, a, b).faces]
        for k, (s, meio) in enumerate(((c.s0, a), (c.s1, b)) if any(c.pontas) else ()):
            if c.pontas[k] and s == meio:                    # MET.28: até o plano do corte
                for f in novas:
                    na_ponta = np.abs(f[:, 0] - s) < 1e-6
                    f[na_ponta, 0] = [c.s_na_ponta(k, u, v) for _s, u, v in f[na_ponta]]
        faces += novas
    return faces


def _entre(secao, baixo: float, alto: float) -> list:
    if baixo <= min(v for _u, v in secao) + 0.01 and alto >= max(v for _u, v in secao) - 0.01:
        return secao
    from shapely.geometry import Polygon, box
    q = Polygon(secao).intersection(box(-1e4, baixo, 1e4, alto))
    q = max(q.geoms, key=lambda g: g.area) if hasattr(q, "geoms") else q
    return list(q.exterior.coords)[:-1]


def faces_da_parte(q) -> list[np.ndarray]:
    """As faces de uma chapa dos critérios (`fabricacao.Parte`), nos eixos da peça."""
    k, c = q.normal, q.chapa
    a, b = q.caixa[2 * k], q.caixa[2 * k + 1]
    (x0, x1), (y0, y1) = [q.caixa[2 * j:2 * j + 2] for j in range(3) if j != k]
    contorno = [(x0 + x, y0 + y) for x, y in c.contorno] if c.chanfros else [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    ordem = [j for j in range(3) if j != k] + [k]
    faces = []
    for f in vs.prisma(contorno, a, b).faces:
        g = np.zeros_like(f)
        for col, j in enumerate(ordem):
            g[:, j] = f[:, col]
        faces.append(g)
    return faces


# --- a chapa do modelo --------------------------------------------------------------------------------------------------
def chapa_exata(edificio, c: ps.ChapaMetalica) -> px.ChapaExata:
    """A chapa como sai do corte. Duas chapas iguais, viradas, giradas ou espelhadas pela outra face, dão a mesma."""
    pontos = [(1000 * x, 1000 * y) for x, y in c.contorno]
    if ps._area(pontos) < 0:
        pontos.reverse()
    furos = [(1000 * x, 1000 * y, d) for x, y, d in pa.furos_da_chapa(edificio, c)]
    trabalho = _trabalho(c, len(pontos), ps._area(c.contorno) < 0)
    melhor = None
    for espelho in (1.0, -1.0):
        ps_, fs = [(espelho * x, y) for x, y in pontos], [(espelho * x, y, d) for x, y, d in furos]
        ps_ = ps_ if espelho > 0 else ps_[::-1]
        for p, q in zip(ps_, (*ps_[1:], ps_[0])):
            n = math.dist(p, q)
            if n < 1.0:
                continue
            cx, sx = (q[0] - p[0]) / n, (q[1] - p[1]) / n

            def girar(x, y, cx=cx, sx=sx):
                return cx * x + sx * y, cx * y - sx * x
            ks = [girar(*z) for z in ps_]
            x0, y0 = min(z[0] for z in ks), min(z[1] for z in ks)
            a, b = max(z[0] for z in ks) - x0, max(z[1] for z in ks) - y0
            contorno = [_dec(x - x0, y - y0) for x, y in ks]
            k = contorno.index(min(contorno))
            os_furos = tuple(sorted((*_dec(gx - x0, gy - y0), d) for x, y, d in fs for gx, gy in [girar(x, y)]))
            feito = _trabalho_girado(trabalho, espelho, k, len(contorno), lambda x, y, f=girar: _dec(*(u - w for u, w in zip(f(x, y), (x0, y0)))),
                                     math.degrees(math.atan2(sx, cx))) if trabalho else ()
            # na trabalhada, de preferência a face para a qual ela dobra e em que o chanfro aparece
            de_tras = sum(d[4] < 0 for d in feito[0]) + sum(b[3] == ps.CHANFRO_ATRAS for b in feito[1]) if feito else 0
            chave = (round(a * b / 100.0), a < b - 0.05, de_tras, tuple(contorno[k:] + contorno[:k]), os_furos, *feito)
            if melhor is None or chave < melhor[0]:
                melhor = (chave, a, b, espelho, girar)
    (_area, _deitada, _de_tras, contorno, os_furos, *resto), a, b, espelho, girar = melhor
    exata = px.ChapaExata("", round(a, 1), round(b, 1), float(c.espessura), c.aco, contorno, os_furos, prefixo=PREFIXO_DA_CHAPA)
    if not resto:
        return exata
    dobras, bordas, oblongos = resto
    vazios = tuple(tuple((round(1000 * x, 2), round(1000 * y, 2)) for x, y in cd.oblongo(o[0] / 1000, o[1] / 1000, *o[2:])) for o in oblongos)
    return replace(exata, dobras=dobras, linhas_de_dobra=dobras, bordas=bordas, oblongos=oblongos, vazios=vazios, dobra=_secao_da_dobra(c, pontos, trabalho[0], espelho, girar))


def _trabalho(c: ps.ChapaMetalica, n: int, virado: bool) -> tuple:
    """AS.7: (dobras, chanfros, oblongos) em mm, com os lados na ordem do contorno já no sentido anti-horário; vazio na chapa simples."""
    if not (c.dobras or c.bordas or c.oblongos):
        return ()
    faixas = cd.aberta(c).faixas if c.dobras else []
    return ([(*(1000 * float(x) for p in f.corda for x in p), float(d[4]), float(d[5])) for f, d in zip(faixas, c.dobras)],
            [((n - 2 - int(k)) % n if virado else int(k), *r) for k, *r in c.bordas],
            [(1000 * x, 1000 * y, *r) for x, y, *r in c.oblongos])


def _trabalho_girado(trabalho, espelho: float, k: int, n: int, levar, giro: float) -> tuple:
    """O mesmo na posição escolhida para a chapa. Vista pela outra face, a dobra muda de sentido e o chanfro, de lado. `k`: o vértice que passou
    a ser o primeiro."""
    dobras, bordas, oblongos = trabalho
    virada = espelho < 0

    def no_novo_sentido(i: int) -> int:
        return (n - 2 - i) % n if virada else i
    outra = {ps.CHANFRO_NA_FRENTE: ps.CHANFRO_ATRAS, ps.CHANFRO_ATRAS: ps.CHANFRO_NA_FRENTE}
    return (tuple(sorted((*(x for p in sorted((levar(espelho * x1, y1), levar(espelho * x2, y2))) for x in p), espelho * g, r) for x1, y1, x2, y2, g, r in dobras)),
            tuple(sorted(((no_novo_sentido(i) - k) % n, g, nariz, outra.get(f, f) if virada else f) for i, g, nariz, f in bordas)),
            tuple(sorted((*levar(espelho * x, y), d, comp, round((espelho * g - giro) % 180.0, 1) % 180.0) for x, y, d, comp, g in oblongos)))


def _secao_da_dobra(c, pontos, dobras, espelho: float, girar) -> tuple:
    """mm, com a parte maior deitada, a face que se olha para cima e o canto da caixa na origem; vazia quando as dobras não são paralelas. Sai das
    medidas exatas, na posição escolhida para a chapa."""
    if not dobras:
        return ()

    def levar(x, y) -> tuple:
        return tuple(v / 1000 for v in girar(espelho * x, y))
    t, contorno = c.espessura / 1000, [levar(*p) for p in pontos]
    linhas = sorted(((*(sorted((levar(*d[:2]), levar(*d[2:4])), key=lambda p: _dec(*(1000 * v for v in p)))), espelho * d[4], d[5]) for d in dobras),
                    key=lambda d: _dec(*(1000 * v for v in (*d[0], *d[1]))))
    a = cd.ChapaAberta(contorno, [(*p, *q, *r) for p, q, *r in linhas], -t / 2, t / 2)
    maior = max(a.planas, key=lambda g: (round(1e6 * g.area), _dec(*(1000 * v for v in g.bounds)))).representative_point()
    # a região parada é a da direita das linhas
    linhas = [(*q, *p, *r) if f.distancia(np.array(maior.coords[0])) > 0 else (*p, *q, *r)
              for (p, q, *r), f in zip(linhas, a.faixas)]
    q = cd.ChapaAberta(contorno, linhas, -t / 2, t / 2).secao()
    if q is None:
        return ()
    x0, y0 = (min(p[j] for p in q) for j in (0, 1))
    return tuple(_dec(1000 * (x - x0), 1000 * (y - y0)) for x, y in q)


def _dec(*v) -> tuple:
    return tuple(round(x + 0.001, 1) + 0.0 for x in v)               # a medida terminada em 0,05 arredonda igual na chapa girada


# --- as partes, no edifício ---------------------------------------------------------------------------------------------
@dataclass
class _Parte:
    """Um corpo do conjunto, nos eixos do edifício."""
    tipo: str
    nome: str
    aco: str
    faces: list
    furos: list = field(default_factory=list)        # [(ponto, direção, ø)]
    chapa: object = None                             # a `ChapaExata`, ou a `fabricacao.Chapa` dos critérios
    espessura: float = 0.0
    dono: str = ""                                   # id da peça do modelo
    vazios: list = field(default_factory=list)       # [(índice da face, contorno)], da peça lida


def _da_chapa(edificio, c: ps.ChapaMetalica) -> _Parte:
    exata, n = chapa_exata(edificio, c), np.array(c.normal, float)
    meio = sum(c.faixa) / 2
    furos = [(1000 * np.array(c.ponto(x, y, meio)), np.array(c.normal_em(x, y)) if c.dobras else n, d) for x, y, d in pa.furos_da_chapa(edificio, c)]
    if c.dobras or c.bordas or c.oblongos:                   # AS.7
        faces = cd.corpo(c, pa.contornos_dos_oblongos(c)).faces
        return _Parte(pd.CHAPA, c.descricao, c.aco, [1000 * f for f, _v in faces], furos, exata, c.espessura, c.id,
                      [(k, 1000 * v) for k, (_f, vazios) in enumerate(faces) for v in vazios])
    return _Parte(pd.CHAPA, c.descricao, c.aco, [1000 * f for f in pa.da_chapa(c).faces], furos, exata, c.espessura, c.id)


def _do_conjunto(c) -> list[_Parte]:
    """O perfil e as chapas de uma peça pelos critérios."""
    o, es, eu, ev = c.origem
    R, T = np.column_stack([es, eu, ev]).astype(float), np.array(o, float)

    def furo(f):
        return R @ np.array([f.s, f.u, f.v]) + T, R[:, "suv".index(f.eixo)], f.d
    saida = [_Parte(pd.PERFIL, c.perfil, c.aco, [f @ R.T + T for f in faces_do_perfil(c)], [furo(f) for f in c.furos], dono=c.elemento_id)]
    for q in c.partes:
        chapa = q.chapa
        saida.append(_Parte(pd.CHAPA, "", q.aco, [f @ R.T + T for f in faces_da_parte(q)], [furo(f) for f in q.furos], chapa.forma, chapa.t, c.elemento_id))
    return saida


def _da_exata(x: px.Exata) -> list[_Parte]:
    o, es, eu, ev = x.origem
    R, T = np.column_stack([es, eu, ev]).astype(float), np.array(o, float)
    chapas = {id(p): c for p, c in x.geometria.chapas}
    return [_Parte(p.tipo, p.nome, p.aco, [np.asarray(f, float) @ R.T + T for f in p.faces],
                   [(R @ np.array(f[:3]) + T, R @ np.array(f[3:6]), *f[6:]) for f in p.furos], chapas.get(id(p)), p.espessura, x.elemento_id,
                   [(k, np.asarray(v, float) @ R.T + T) for k, v in p.vazios])
            for p in x.geometria.peca.partes if p.faces]


@dataclass(frozen=True)
class SoldaNoDetalhe:
    """A solda de uma das peças do conjunto, para a nota do desenho."""
    peca: object                                     # a forma da chapa ou o nome do perfil
    perna: float = 0.0                               # mm, só do filete
    tipo: str = ps.FILETE
    lados: str = ps.CONTORNO
    eletrodo: str = ps.ELETRODOS[0]


# --- a montagem ---------------------------------------------------------------------------------------------------------
@dataclass
class Soldado:
    """Um conjunto do modelo na fabricação."""
    elemento: str                                    # pilar, viga, barra ou chapa: o da peça principal
    elemento_id: str
    nome: str
    funcao: str
    partes: list                                     # [_Parte]; a principal na frente
    origem: np.ndarray                               # no começo da principal
    R: np.ndarray
    ids: tuple[str, ...] = ()                        # todas as peças do modelo que ele leva
    composta: bool = False
    eixo_a_eixo: bool = False
    soldas: tuple[SoldaNoDetalhe, ...] = ()

    def __post_init__(self) -> None:
        """Escolhe, das posições em que a peça se vira sem mudar de mão, a que dá a menor chave: peças iguais ficam nos mesmos eixos."""
        giros = {pd.PILAR: ((1, 1, 1), (1, -1, -1)), pd.VIGA: ((1, 1, 1), (-1, -1, 1))}.get(
            self.elemento, ((1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1)))
        self.chave, self.origem, self.R = min((self._em(g) for g in giros), key=lambda x: x[0])

    def _em(self, giro) -> tuple:
        R = self.R * np.array(giro, float)
        # a origem na ponta em que a principal começa, para o giro não deslocar as cotas
        s = np.concatenate([(f - self.origem) @ R[:, 0] for f in self.partes[0].faces])
        o = self.origem + float(s.min()) * R[:, 0]

        def r(p) -> tuple:
            return tuple(np.round((p - o) @ R + MEIO_DO_ARREDONDAMENTO).astype(int).tolist())

        def furo(p, d, n) -> tuple:
            """No sentido do furo conta só a parede (de um lado, no meio ou do outro): a mesma alma se fura por qualquer das faces."""
            q, k = np.array(r(p)), int(np.argmax(np.abs(d @ R)))
            q[k] = 0 if abs(q[k]) <= MEIA_ALMA else math.copysign(1, q[k])
            return *q.tolist(), k, n
        chave = []
        for x in self.partes:
            vertices = tuple(sorted({r(v) for f in x.faces for v in f}))
            furos = tuple(sorted(furo(*y[:3]) for y in x.furos))
            chave.append((x.tipo, x.nome if x.tipo == pd.PERFIL else "", x.aco, vertices, furos))
        soldas = tuple(sorted((repr(s.peca), s.perna, s.tipo, s.lados, s.eletrodo) for s in self.soldas))      # solda diferente, marca diferente
        return (self.elemento, self.funcao, chave[0], tuple(sorted(chave[1:])), soldas), o, R

    def lugar(self) -> pd.LugarDaPeca:
        return pd.LugarDaPeca(tuple(self.origem.tolist()), tuple(self.R[:, 0].tolist()), tuple(self.R[:, 1].tolist()), self.elemento_id)

    def geometria(self) -> px.Geometria:
        """Nos eixos da peça. As chapas são as que a fabricação já conta, sem as medir de novo pelas faces."""
        partes, chapas = [], []
        for x in self.partes:
            q = pd.ParteDetalhada(x.tipo, x.nome, "", x.aco, [[tuple(p) for p in ((f - self.origem) @ self.R).tolist()] for f in x.faces],
                                  [(*((p - self.origem) @ self.R).tolist(), *(d @ self.R).tolist(), *n) for p, d, *n in x.furos], [], x.espessura,
                                  vazios=[(k, [tuple(p) for p in ((v - self.origem) @ self.R).tolist()]) for k, v in x.vazios])
            partes.append(q)
            if x.chapa is not None:
                chapas.append((q, x.chapa))
        g = px.Geometria(pd.PecaDetalhada("", self.elemento, partes, []), medir=False)
        g.chapas = chapas
        g.perfis = [(q, px.perfil(q)) for q in partes if q.tipo == pd.PERFIL]
        return g


class Montagem:
    """O que as chapas, os parafusos e as soldas do modelo mudam na fabricação."""

    def __init__(self, montador) -> None:
        self.m, self.e = montador, montador.e
        self.ativa = bool(self.e.chapas_metalicas or self.e.parafusos_metalicos or self.e.soldas_metalicas)
        self.conjuntos = ps.conjuntos(self.e) if self.ativa else []
        self.unidas = {frozenset((s.principal, i)) for s in self.e.soldas_metalicas if s.uniao != ps.OBRA for i in s.secundarias}
        self.soldados: list[Soldado] = []
        self.absorvidos: list = []                   # as peças pelos critérios que viraram parte de um conjunto
        self.soltas: Counter = Counter()             # ChapaExata → quantidade, das chapas sem solda de fábrica
        self.lugares_soltos: list[_Parte] = []
        self.parafusos: list[pd.ParafusoDetalhado] = []
        self.formas: dict = {}                       # id da chapa do modelo → a forma dela
        self.substituidos: set[int] = set()          # id() dos lugares de um detalhamento lido que passaram a um conjunto daqui

    def juntas(self, a: str, b: str) -> bool:
        """Uma solda de fábrica une as duas."""
        return frozenset((a, b)) in self.unidas

    # -- parafusos
    def furar(self) -> None:
        """Conta os parafusos e abre os furos-padrão nos perfis que eles atravessam; nas chapas, `chapa_exata` já os vê."""
        from estructo.aco import fabricacao as fb
        f, soltos, inclinados = self.m.f, [], []
        self.furos: dict[str, list] = {}             # peça → [(ponto, direção, ø)] em mm
        for g in self.e.parafusos_metalicos:
            por_comprimento: dict[str, list] = {}
            for p in pa.pegas(self.e, g):
                if not p.trechos:
                    soltos.append(g.nome)
                nome = pa.comprimento(g, p.espessura)
                por_comprimento.setdefault(nome, []).append(tuple(1000 * float(x) for x in p.cabeca) + tuple(map(float, g.direcao)))
                for i, a, b in p.trechos:
                    meio = 1000 * (np.array(p.cabeca) + np.array(g.direcao) * (a + b) / 2)
                    self.furos.setdefault(i, []).append((meio, np.array(g.direcao, float), fb.PARAFUSOS[g.diametro][1]))
            for nome, lugares in por_comprimento.items():
                f.parafusos[(g.diametro, nome, g.classe)] += len(lugares)
                self.parafusos.append(pd.ParafusoDetalhado(g.diametro, nome, g.classe, lugares))
        for k, c in enumerate(self.m.prontos):
            meus = [x for x in self.furos.get(c.elemento_id, ()) if self._no_trecho(c, x[0])]
            novos = [y for x in meus if (y := _furo_local(c, x)) is not None]
            inclinados += [c.nome] if len(novos) < len(meus) else []
            if novos:
                self.m.prontos[k] = replace(c, furos=(*c.furos, *novos))
        da_trelica = {b.id: t.nome for t in self.m.trelicas for _k, b in t.barras}
        na_trelica = [da_trelica[i] for i in self.furos if i in da_trelica]
        if na_trelica:
            f.avisos.append("parafusos em barras de treliça, contados e sem o furo no desenho: " + ", ".join(dict.fromkeys(na_trelica)) + ".")
        na_borda = [c.nome for c in self.e.chapas_metalicas if pa.furos_na_borda(self.e, c)]
        if na_borda:
            f.avisos.append("chapas com furo cortando a borda ou outro furo: " + ", ".join(na_borda) + ".")
        inclinados += [c.nome for c in self.e.chapas_metalicas if len(self.furos.get(c.id, ())) > len(pa.furos_dos_parafusos(self.e, c))]
        if soltos:
            f.avisos.append("parafusos que não atravessam peça nenhuma: " + ", ".join(dict.fromkeys(soltos)) + ".")
        if inclinados:
            f.avisos.append("peças com parafuso fora do esquadro, sem o furo no desenho: " + ", ".join(dict.fromkeys(inclinados)) + ".")

    @staticmethod
    def _no_trecho(c, ponto) -> bool:
        s = float((ponto - np.array(c.origem[0], float)) @ np.array(c.origem[1], float))
        return c.s0 - 1.0 <= s <= c.s1 + 1.0

    # -- os conjuntos
    def montar(self) -> None:
        chapas = {c.id: c for c in self.e.chapas_metalicas}
        partes = {i: _da_chapa(self.e, c) for i, c in chapas.items()}
        self.formas = {i: p.chapa for i, p in partes.items()}
        da_trelica = {b.id: t for t in self.m.trelicas for _k, b in t.barras}
        usadas: set[str] = set()
        for c in self.conjuntos:
            trelica = next((da_trelica[i] for i in c.ids if i in da_trelica), None)
            if trelica is not None:
                usadas |= self._na_trelica(trelica, c, partes, da_trelica)
            else:
                usadas |= self._montar(c, chapas, partes)
        for i, p in partes.items():
            if i not in usadas:
                self.soltas[p.chapa] += 1
                self.lugares_soltos.append(p)
        self._conferir()

    def _na_trelica(self, t, c: ps.ConjuntoSoldado, partes, da_trelica) -> set[str]:
        """As chapas de nó da tesoura e do pilar treliçado entram no peso e nas listas do conjunto dela."""
        minhas = [i for i in c.ids if i in partes]
        t.chapas += [partes[i] for i in minhas]
        fora = [i for i in c.ids if i not in partes and da_trelica.get(i) is not t]
        if fora:
            todas = ps.pecas(self.e)
            self.m.f.avisos.append(f"{t.nome}: peças soldadas na treliça que saem com marca própria: " + ", ".join(todas[i][1].nome for i in fora) + ".")
        return set(minhas)

    def _candidatas(self, ident: str, chapas) -> list:
        """As peças de fabricação de um elemento: os trechos do pilar, as barras da viga entre apoios, a já detalhada."""
        prontas = [x for x in self.m.prontos if x.elemento_id == ident]
        if prontas or ident in chapas:
            return prontas or [chapas[ident]]
        return [x for g in self.m.grupos for x in g[3] if x.elemento_id == ident]

    def _montar(self, c: ps.ConjuntoSoldado, chapas, partes) -> set[str]:
        """Uma solda do modelo pode dar mais de um conjunto (a viga soldada nas duas pontas, com emenda no meio) ou juntar dois trechos da mesma
        viga (soldada no pilar em que ela passa): quem se junta são as peças de fabricação que chegam ao mesmo lugar."""
        nos = [(i, x) for i in c.ids for x in self._candidatas(i, chapas)]
        if not any(i == c.principal for i, _x in nos):           # sem detalhe de fabricação: o aviso dela já diz por quê
            return set()
        grupo = list(range(len(nos)))
        for a, b in self._encontros(nos, chapas):
            novo, velho = sorted((grupo[a], grupo[b]))
            grupo = [novo if g == velho else g for g in grupo]
        de_fabrica = [s for s in self.e.soldas_metalicas if s.uniao != ps.OBRA]
        cabecas = {s.principal for s in de_fabrica} - {i for s in de_fabrica for i in s.secundarias}
        usadas: set[str] = set()
        for g in dict.fromkeys(grupo):
            todas = [n for k, n in enumerate(nos) if grupo[k] == g]
            if len(todas) < 2:
                continue
            # sem a principal do conjunto neste pedaço, manda a principal de uma das soldas dele, de preferência um perfil
            todas.sort(key=lambda n: (n[0] != c.principal, n[0] not in cabecas, n[0] in chapas))
            i, x = todas[0]
            corpos = [p for j, q in todas for p in self._partes(j, q, partes)]
            soldas = self._soldas(todas, partes)
            for _j, q in todas:
                self._tirar(q)
            usadas |= {j for j, _q in todas if j in chapas}
            o, R = _quadro(x)
            self.soldados.append(Soldado(getattr(x, "elemento", ps.CHAPA), i, x.nome, getattr(x, "funcao", ""), corpos, o, R,
                                         tuple(dict.fromkeys(j for j, _q in todas)), c.composta, getattr(x, "eixo_a_eixo", False), soldas))
        return usadas

    def _encontros(self, nos, chapas) -> list[tuple[int, int]]:
        """Os pares de peças de fabricação que as soldas unem. A chapa vai só na peça mais perto dela; o perfil, em cada trecho que chega ali."""
        saida = []
        for s in self.e.soldas_metalicas:
            for i in s.secundarias if s.uniao != ps.OBRA else ():
                a, b = ([k for k, (j, _x) in enumerate(nos) if j == quem] for quem in (s.principal, i))
                pares = sorted((_entre_eixos(_eixo(nos[p][1]), _eixo(nos[q][1])), p, q) for p in a for q in b)
                if not pares:
                    continue
                perto = pares[:1] if s.principal in chapas or i in chapas else [x for x in pares if x[0] <= pares[0][0] + MESMO_ENCONTRO]
                saida += [(p, q) for _d, p, q in perto]
        return saida

    def _soldas(self, todas, partes) -> tuple[SoldaNoDetalhe, ...]:
        """As do modelo entre as peças deste conjunto e as das chapas que os critérios já tinham posto nelas."""
        from estructo.aco import fabricacao as fb
        aqui = dict(todas)
        saida = [SoldaNoDetalhe(forma, perna) for x in aqui.values() if isinstance(x, fb.Conjunto) for forma, perna in fb.pernas_dos_criterios(x)]
        for s in self.e.soldas_metalicas:
            for i in s.secundarias if s.uniao != ps.OBRA and s.principal in aqui else ():
                if i in aqui:
                    perna = (s.perna or perna_minima(self.e, s.principal, [i])) if s.tipo == ps.FILETE else 0.0
                    saida.append(SoldaNoDetalhe(partes[i].chapa if i in partes else aqui[i].perfil, perna, s.tipo, s.lados, s.eletrodo))
        return tuple(saida)

    def _partes(self, ident: str, x, partes) -> list[_Parte]:
        if ident in partes:
            return [partes[ident]]
        if isinstance(x, px.Exata):
            saida = _da_exata(x)
            for p, d, n in self.furos.get(ident, ()):          # os parafusos do modelo de fabricação já têm os furos deles
                if not any(np.linalg.norm(np.cross(p - q, d)) < 2.0 for y in saida for q, _e, *_n in y.furos):
                    saida[0].furos.append((p, d, n))
            return saida
        return _do_conjunto(x)

    def _tirar(self, x) -> None:
        """Sai da lista das peças com marca própria."""
        if isinstance(x, px.Exata):
            self.substituidos.add(id(x.lugar))
            for g in self.m.grupos:
                g[3][:] = [y for y in g[3] if y.lugar is not x.lugar]
            self.m.grupos[:] = [g for g in self.m.grupos if g[3]]
        elif not isinstance(x, ps.ChapaMetalica):
            self.m.prontos[:] = [y for y in self.m.prontos if y is not x]
            self.absorvidos.append(x)

    def _conferir(self) -> None:
        for a, b in sem_contato(self.e):
            self.m.f.avisos.append(f"{a} e {b} estão soldadas, mas não se encostam; confira a posição.")
        if any(s.uniao != ps.OBRA for s in self.e.soldas_metalicas):
            self.m.f.avisos.append("soldas dos conjuntos sem verificação da resistência: confira na calculadora «Ligação metálica» antes de fabricar.")

    # -- as marcas
    def marcar(self, usadas: set[str]) -> list[tuple[str, px.Geometria, list[Soldado], list[px.Exata]]]:
        """[(marca, geometria, conjuntos iguais, peças)], com números que nenhuma outra peça usa."""
        from estructo.aco.fabricacao import BARRA, PREFIXO_DA_FUNCAO
        grupos: dict[tuple, list[Soldado]] = {}
        for x in self.soldados:
            grupos.setdefault(x.chave, []).append(x)
        numeros: Counter = Counter()
        saida = []
        for xs in grupos.values():
            x = xs[0]
            p = {pd.PILAR: "PL", pd.VIGA: "VG", BARRA: PREFIXO_DA_FUNCAO.get(x.funcao, "BR")}.get(x.elemento, PREFIXO_DO_CONJUNTO)
            numeros[p] += 1
            while f"{p}{numeros[p]}" in usadas:
                numeros[p] += 1
            g = x.geometria()
            g.peca.marca, g.peca.lugares = f"{p}{numeros[p]}", [y.lugar() for y in xs]
            saida.append((g.peca.marca, g, xs, [px.Exata(g, lugar, y.nome, y.elemento, y.funcao or y.elemento, y.eixo_a_eixo, y.soldas)
                                                for y, lugar in zip(xs, g.peca.lugares)]))
        return saida

    def detalhamento(self, conjuntos, marcas: dict) -> pd.DetalhamentoMetalico:
        """O mesmo, como peças já detalhadas, para a cena das vistas e o 3D das pranchas."""
        soltas: dict = {}
        for p in self.lugares_soltos:
            q = pd.ParteDetalhada(pd.CHAPA, p.nome, marcas[p.chapa], p.aco, [[tuple(v) for v in f.tolist()] for f in p.faces],
                                  [(*a.tolist(), *d.tolist(), n) for a, d, n in p.furos], [], p.espessura,
                                  vazios=[(k, [tuple(x) for x in v.tolist()]) for k, v in p.vazios])
            soltas[p.dono] = pd.PecaDetalhada(q.marca, ps.CHAPA, [q], [pd.LugarDaPeca(elemento_id=p.dono)])
        return pd.DetalhamentoMetalico("Peças do modelo", "", [*(g.peca for _m, g, _s, _p in conjuntos), *soltas.values()], self.parafusos)


def _furo_local(c, furo):
    """O furo de um parafuso nos eixos da peça; None se ele não é paralelo a nenhum deles."""
    from estructo.aco.fabricacao import Furo
    ponto, d, n = furo
    o, *eixos = (np.array(x, float) for x in c.origem)
    cos = [abs(float(d @ e)) for e in eixos]
    k = int(np.argmax(cos))
    return Furo("suv"[k], *(float((ponto - o) @ e) for e in eixos), n) if cos[k] > pa.DIRETO else None


def _quadro(x) -> tuple[np.ndarray, np.ndarray]:
    if isinstance(x, ps.ChapaMetalica):
        return 1000 * np.array(x.ponto(0.0, 0.0, sum(x.faixa) / 2)), np.column_stack([x.u, x.v, x.normal]).astype(float)
    o, es, eu, ev = x.origem
    return np.array(o, float), np.column_stack([es, eu, ev]).astype(float)


def _eixo(x) -> tuple[np.ndarray, np.ndarray]:
    """As pontas da peça, em mm; da chapa, o centro da caixa duas vezes."""
    if isinstance(x, ps.ChapaMetalica):
        xs, ys = zip(*x.contorno)
        c = 1000 * np.array(x.ponto((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2))
        return c, c
    o, es = np.array(x.origem[0], float), np.array(x.origem[1], float)
    return o + x.s0 * es, o + x.s1 * es


def _entre_eixos(a, b) -> float:
    """A distância entre os dois segmentos, medida nas pontas e no meio de um contra o outro."""
    def ate(p, s) -> float:
        d = s[1] - s[0]
        t = min(1.0, max(0.0, float((p - s[0]) @ d) / max(float(d @ d), 1e-9)))
        return float(np.linalg.norm(p - s[0] - t * d))
    return min(*(ate(p, b) for p in (a[0], (a[0] + a[1]) / 2, a[1])), *(ate(p, a) for p in b))


# --- conferências que a tela também usa ---------------------------------------------------------------------------------
def sem_contato(edificio, soldas=None) -> list[tuple[str, str]]:
    """[(nome, nome)] das peças soldadas que não se encostam (D-3202)."""
    soldas = edificio.soldas_metalicas if soldas is None else soldas
    ids = {i for s in soldas for i in s.ids}
    if not ids:
        return []
    todas = ps.pecas(edificio)
    por: dict[str, list] = {}
    for x in pa.prismas(edificio, ids):
        por.setdefault(x.id, []).append(x)
    saida = []
    for s in soldas:
        for i in s.secundarias:
            if s.principal in por and i in por and pa.folga(por[s.principal], por[i]) > pa.CONTATO:
                saida.append((todas[s.principal][1].nome, todas[i][1].nome))
    return saida


def espessuras(tipo: str, obj) -> list[float]:
    """mm, das paredes em que se pode soldar."""
    if tipo == ps.CHAPA:
        return [obj.espessura]
    return [t for n in ps.perfis_da_peca(tipo, obj) if n in pf.catalogo() for t in (pf.perfil(n).tw, pf.perfil(n).tf)]


def perna_minima(edificio, principal: str, secundarias) -> float:
    """mm, a da NBR 8800:2024, 6.2.6.2.1 (Tabela 10), pela menor espessura das peças unidas. No perfil, que tem alma e mesa, conta a parede
    mais grossa, o que nunca dá perna menor que a exigida."""
    from estructo.aco import ligacoes as lg
    todas = ps.pecas(edificio)
    ts = {i: espessuras(*todas[i]) for i in (principal, *secundarias) if i in todas}
    if not ts.get(principal):
        return lg.perna_minima(0.0)
    return max((lg.perna_minima(min(max(ts[principal]), max(ts[i]))) for i in secundarias if ts.get(i)), default=lg.perna_minima(0.0))
