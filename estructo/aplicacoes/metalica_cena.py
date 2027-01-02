"""A estrutura metálica montada: cada peça, parafuso, chumbador e bloco no lugar, para as vistas das pranchas (MET.22d). Sem Qt.

Junta duas origens com o mesmo resultado: as peças já detalhadas do edifício (`modelo.pecas_detalhadas`), enquanto o elemento é o mesmo, e as
que `aco.fabricacao` detalha pelos critérios. Tudo em mm, nos eixos do edifício.
"""
from __future__ import annotations

import math
import pickle
from collections import defaultdict
from dataclasses import dataclass, field, replace
from functools import lru_cache
from itertools import product

import numpy as np

from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb
from estructo.aco import pecas_exatas as px
from estructo.geometria import pecas_de_aco as pa
from estructo.geometria import vista_de_solidos as vs
from estructo.geometria.guardados import Guardados
from estructo.geometria import chapa_dobrada as cd
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import cabos
from estructo.modelo import perfis_metalicos as pf

polegadas = fb.polegadas
NO_FURO = 3.0                    # mm: o parafuso é do furo quando passa a até isto do eixo dele
FORA_DA_BASE, COBRE_O_CHUMBADOR = 150.0, 100.0        # mm: do bloco nominal, em volta da chapa e embaixo do gancho
PERTO_DA_PONTA = 450.0           # mm: a viga chega ao nó pela ponta
PARAFUSO = "Parafuso"
MESMO_NO, MESMO_NO_NA_VIGA = 700.0, 150.0             # mm, ao longo do pilar e da viga que apoia


@dataclass(eq=False)
class Peca:
    marca: str
    elemento: str                             # pilar, viga, escada, barra ou avulsa
    perfil: str
    R: np.ndarray                             # colunas: direções de s, u e v
    T: np.ndarray
    corpos: list = field(default_factory=list)
    s0: float = 0.0
    s1: float = 0.0
    furos: list = field(default_factory=list)            # [(ponto, direção)] no edifício
    elemento_id: str = ""
    furados: list = field(default_factory=list)          # [(corpo, ponto, direção, ø, distâncias das faces furadas, se houver)]
    forma: object = None                      # as peças com a mesma forma têm os mesmos corpos nos eixos próprios
    elementos: tuple = ()                     # os ids das barras da tesoura ou do pilar treliçado
    outros: tuple = ()                        # da peça curva do IFC, as barras dos outros trechos dela
    terminais: list = field(default_factory=list)        # MET.39c: do cabo de aço, os corpos da chapa de olhal e das peças compradas, que saem soltas da fábrica
    donos: tuple = ()                         # e o da barra de cada corpo de perfil: a cortada pode ter mais de um
    nome: str = ""                            # AS.2y: o que o arquivo diz que a peça é («Terça»); só a lida de um modelo de fabricação o tem
    soldas: list = field(default_factory=list)           # AS.2y: [(corpo soldado, o que o segura, perna, lados, quantos, comprimento, filete)]

    def __post_init__(self) -> None:
        self.caixa = (np.min([c.caixa[0] for c in self.corpos], 0), np.max([c.caixa[1] for c in self.corpos], 0)) if self.corpos else \
            (self.T.copy(), self.T.copy())

    def ponto(self, s: float, u: float = 0.0, v: float = 0.0) -> np.ndarray:
        return self.T + self.R @ np.array([s, u, v])

    def local(self, p) -> np.ndarray:
        return self.R.T @ (np.asarray(p, float) - self.T)

    @property
    def pontas(self) -> tuple[np.ndarray, np.ndarray]:
        return self.ponto(self.s0), self.ponto(self.s1)

    @property
    def topo(self) -> float:
        """Do perfil principal, sem as chapas e cantoneiras em cima dele."""
        return float(self.corpos[0].caixa[1][2])

    @property
    def fundo(self) -> float:
        return float(self.corpos[0].caixa[0][2])


@lru_cache(maxsize=1 << 12)
def _mm(comprimento: str) -> float:
    return float(comprimento[:-3]) if comprimento.endswith(" mm") else polegadas(comprimento)       # o chumbador vem em mm


@dataclass(eq=False)
class Parafuso:
    p: np.ndarray                             # a face de baixo da cabeça
    d: np.ndarray                             # para a ponta
    nome: str
    comprimento: str
    classe: str
    pecas: list = field(default_factory=list)
    lado: np.ndarray | None = None            # o x de `forma`
    forma: object = None                      # o corpo do arquivo; sem ele, `corpos_do_parafuso` monta um
    do_modelo: bool = False                   # lançado no projeto: o 3D da tela já o tem
    cone: tuple = ()                          # AS.7b: (ø na face da chapa, altura), da cabeça escareada
    era: str = ""                             # AS.2y: o comprimento do arquivo, no corrigido

    @property
    def ø(self) -> float:
        return diametro(self.nome)

    @property
    def mm(self) -> float:
        return _mm(self.comprimento)

    @property
    def meio(self) -> np.ndarray:
        return self.p + self.d * (self.mm - 1.1 * self.ø) / 2


@dataclass(eq=False)
class SoldaDaBarra(Parafuso):
    """MET.22b2: a ponta do tubo rasgado e soldado na chapa de nó. Faz as vezes do parafuso no nó; `p`: no eixo do tubo, onde a chapa entra e
    onde ela acaba; `d`: a normal da chapa."""
    espessura: float = 0.0                    # mm, da chapa
    cobre: float = 0.0                        # mm, de cada cordão
    perna: float = 0.0
    chapa: object = None                      # o corpo dela
    de_obra: bool = True

    @property
    def ø(self) -> float:
        return 0.0

    @property
    def mm(self) -> float:
        return self.espessura

    @property
    def meio(self) -> np.ndarray:
        return self.p


@dataclass(frozen=True)
class DaBase:
    """O que a placa de base do modelo tem e o desenho das linhas não mostra."""
    chumbador: str                            # o tipo
    classe: str
    aco: str                                  # da placa
    perna: float = 0.0                        # mm; 0: a mínima
    de_obra: bool = False
    contorno: bool = True
    solda: str = ps.FILETE                    # o tipo


@dataclass(eq=False)
class Chumbador:
    eixo: np.ndarray                          # (n, 3), da ponta de cima ao fim do gancho
    d: float
    nome: str
    marca: str = ""


@dataclass
class Cena:
    pecas: list = field(default_factory=list)
    parafusos: list = field(default_factory=list)
    soldas: list = field(default_factory=list)               # MET.22b2: as pontas dos tubos soldadas na chapa de nó, `SoldaDaBarra`
    chumbadores: list = field(default_factory=list)
    ancoras: list = field(default_factory=list)              # a porca e a placa no fundo do chumbador reto
    bases_do_modelo: dict = field(default_factory=dict)      # id do pilar → DaBase, das placas de base do modelo
    porcas: list = field(default_factory=list)           # corpos
    arruelas: list = field(default_factory=list)
    blocos: list = field(default_factory=list)
    lajes: list = field(default_factory=list)
    grouts: list = field(default_factory=list)
    prefixo: str = ""
    contraflechas: dict = field(default_factory=dict)    # {marca: mm}, só das que têm (AS.9l)
    chapas_de_no: set = field(default_factory=set)       # as marcas das chapas típicas dos contraventamentos (MET.22b)
    funcoes: dict = field(default_factory=dict)          # {id da barra do modelo: a função dela}
    do_piso: set = field(default_factory=set)            # AS.6: os ids das peças dos pisos metálicos, que não são nó de contraventamento
    requadros: set = field(default_factory=set)          # AS.6c: os das barras do requadro das aberturas do piso
    nomes: dict = field(default_factory=dict)            # {id do primeiro parafuso do nó: "DET. 01"}, de `metalica_nos`
    travejamentos: dict = field(default_factory=dict)    # MET.14l2h: {id da chapa solta: (id do travejamento, qual delas ao longo da barra)}
    lidas: list = field(default_factory=list)            # AS.2y: os nós do modelo de fabricação, `metalica_ligacoes_lidas.Ligacao`
    do_vao: dict = field(default_factory=dict)           # {id: função} das terças e dos barrotes, com vão na cobertura (AS.9u4)

    @property
    def pilares(self) -> list:
        return [p for p in self.pecas if p.elemento == pd.PILAR]

    @property
    def vigas(self) -> list:
        return [p for p in self.pecas if p.elemento == pd.VIGA]

    def nome(self, marca: str) -> str:
        """Com o asterisco no lugar do que as marcas têm em comum."""
        return ("*" if self.prefixo else "") + marca

    def na_planta(self, marca: str) -> str:
        """O nome com a contraflecha, como «VG1 CF 25»."""
        c = self.contraflechas.get(marca)
        return self.nome(marca) + (f" CF {c:g}".replace(".", ",") if c else "")


def diametro(nome: str) -> float:
    return fb.PARAFUSOS[nome][0] if nome in fb.PARAFUSOS else polegadas(nome) if '"' in nome else float(nome.replace(",", "."))


def em_polegadas(texto: str) -> str:
    """«1.1/4"», como se escreve nas chamadas."""
    return texto if texto.endswith(" mm") else texto.replace(" ", ".")


# --- as peças já detalhadas ---------------------------------------------------------------------------------------------
def corpo_detalhado(x: pd.ParteDetalhada) -> vs.Corpo:
    vazios: dict[int, list] = {}
    for k, anel in x.vazios:
        vazios.setdefault(k, []).append(np.asarray(anel, float))
    return vs.corpo(x.faces, x.tipo, None, x, vazios)


def _das_detalhadas(cena: Cena, d: pd.DetalhamentoMetalico, sai: set, dos_nos: list) -> set:
    """Acrescenta o detalhamento à cena. Devolve os ids dos elementos que ele cobre."""
    cobre = set()
    cena.prefixo = cena.prefixo or d.prefixo
    for peca in d.pecas:
        base = [corpo_detalhado(x) if x.faces else None for x in peca.partes]
        perfis = [np.vstack(x.faces) for x in peca.partes if x.tipo == pd.PERFIL and x.faces and x.nome == peca.partes[0].nome]
        s = np.concatenate(perfis)[:, 0] if perfis else np.zeros(1)
        for lugar in peca.lugares:
            if id(lugar) in sai:
                continue
            R, T = np.column_stack([lugar.es, lugar.eu, lugar.ev]), np.array(lugar.origem, float)
            do_no = bool(peca.nome) and peca.partes[0].tipo == pd.CHAPA               # AS.2y: a chapa que o arquivo traz solta ou soldada noutra, parafusada no nó
            if peca.elemento != pd.AVULSA or peca.partes[0].tipo == pd.PERFIL or do_no:
                cobre.update(lugar.elementos)
                q = Peca(peca.marca, ps.CHAPA if do_no else peca.elemento, peca.partes[0].nome, R, T, [b.movido(R, T) for b in base if b is not None],
                         float(s.min()), float(s.max()), [(R @ np.array(f[:3]) + T, R @ np.array(f[3:6])) for x in peca.partes for f in x.furos],
                         lugar.elemento_id, forma=id(peca), outros=lugar.outros, nome=peca.nome)
                for c in q.corpos:
                    c.dono = q
                q.furados = [(c, R @ np.array(f[:3]) + T, R @ np.array(f[3:6]), f[6], f[7:]) for c, x in zip(q.corpos, (x for x in peca.partes if x.faces))
                             for f in x.furos]
                if peca.soldas:
                    corpo = dict(zip((k for k, x in enumerate(peca.partes) if x.faces), q.corpos))
                    q.soldas = [(corpo[i], corpo[j], *resto) for i, j, *resto in peca.soldas if i in corpo and j in corpo]
                cena.pecas.append(q)
                continue
            for x, b in zip(peca.partes, base):
                if x.tipo == pd.CHUMBADOR and x.eixo:
                    eixo = np.array(x.eixo, float) @ R.T + T
                    cena.chumbadores.append(Chumbador(eixo if eixo[0][2] > eixo[-1][2] else eixo[::-1], x.espessura, x.nome, peca.marca))
                elif b is not None:
                    alto = b.caixa[1][2] - b.caixa[0][2]
                    destino = {pd.PORCA: cena.porcas, pd.CHAPA: cena.arruelas, pd.GROUT: cena.grouts}.get(x.tipo)
                    if destino is None:
                        destino = cena.lajes if alto < 0.05 * max(b.caixa[1][:2] - b.caixa[0][:2]) else cena.blocos
                    destino.append(b.movido(R, T))
    for g, lugares in dos_nos:
        forma = vs.corpo(g.faces, PARAFUSO) if g.faces else None
        for x in lugares:
            cena.parafusos.append(Parafuso(np.array(x[:3], float), np.array(x[3:6], float), g.diametro, g.comprimento, g.classe,
                                           lado=np.array(x[6:9], float) if len(x) > 6 else None, forma=forma, cone=tuple(g.escareado), era=g.era))
    return cobre


# --- as detalhadas pelos critérios --------------------------------------------------------------------------------------
def corpo_do_perfil(c: fb.Conjunto) -> vs.Corpo:
    """O perfil com os recortes das mesas: um prisma por trecho e as arestas de `metalica_folha._arestas`."""
    from estructo.aplicacoes.metalica_folha import _arestas
    faces, aneis = cs.corpo_do_perfil(c)
    vazios: dict[int, list] = {}
    for k, a in aneis:
        vazios.setdefault(k, []).append(a)
    if pf.perfil(c.perfil).forma in ("TC", "R") and not c.recortes:                    # os lados do tubo dependem de onde se olha (`Corpo.visto_de`)
        return vs.corpo(faces, pd.PERFIL, vazios=vazios)
    ar = np.array([(e[0], e[1]) for e in _arestas(c)], float).reshape(-1, 2, 3)
    return vs.Corpo(faces, ar, pd.PERFIL, vazios=vazios)


def _blocos_que_faltam(cena: Cena, r: fb.Regras) -> None:
    """O pilar detalhado num arquivo sem as fundações: um bloco nominal sob a placa dele, como na base pelos critérios."""
    for q in cena.pilares:
        pe = q.ponto(q.s0)
        if any((b.caixa[0][:2] - 1 < pe[:2]).all() and (pe[:2] < b.caixa[1][:2] + 1).all() and abs(b.caixa[1][2] - pe[2]) < 400 for b in cena.blocos):
            continue
        chapas = [c for c in q.corpos if c.tipo == pd.CHAPA and c.caixa[0][2] < pe[2] + 5 and c.caixa[1][2] - c.caixa[0][2] < 80]
        if not chapas or abs(q.R[2, 0]) < 0.95:
            continue
        c = min(chapas, key=lambda c: c.caixa[0][2])
        lo, hi = c.caixa
        grout = min((float(g.caixa[0][2]) for g in cena.grouts if (g.caixa[0][:2] < pe[:2]).all() and (pe[:2] < g.caixa[1][:2]).all()
                     and abs(g.caixa[1][2] - lo[2]) < 1.0), default=float(lo[2]))
        fundos = [float(b.eixo[:, 2].min()) for b in cena.chumbadores if (np.abs((b.eixo[0] - pe) @ q.R[:, 1:]) < np.abs((np.vstack(c.faces) - pe) @ q.R[:, 1:]).max(0)).all()
                  and abs(b.eixo[0][2] - lo[2]) < 600]
        a, h = FORA_DA_BASE, (grout - min(fundos) if fundos else r.embutimento) + COBRE_O_CHUMBADOR
        meia = np.abs((np.vstack(c.faces) - pe) @ q.R[:, 1:]).max(0) + a
        topo = grout
        eixos = np.column_stack([q.R[:, 1], q.R[:, 2], np.cross(q.R[:, 1], q.R[:, 2])])
        if eixos[2, 2] < 0:
            eixos = np.column_stack([q.R[:, 1], -q.R[:, 2], -eixos[:, 2]])
        cena.blocos.append(vs.prisma([(-meia[0], -meia[1]), (meia[0], -meia[1]), (meia[0], meia[1]), (-meia[0], meia[1])], -h, 0.0, eixos,
                                     np.array([pe[0], pe[1], topo]), tipo=pd.CONCRETO, dados="nominal"))


def corpo_da_parte(q: fb.Parte) -> vs.Corpo:
    return vs.corpo(cs.faces_da_parte(q), pd.CHAPA, None, q)


_CORPOS = Guardados(1 << 12)                    # MT.2h


def _corpos_no_lugar(c: fb.Conjunto) -> list[vs.Corpo]:
    """MT.2h: o perfil e as chapas da peça, no edifício. Só a peça que mudou de um comando para o outro se faz de novo."""
    def fazer() -> list:
        o, es, eu, ev = c.origem
        R, T = np.column_stack([es, eu, ev]).astype(float), np.array(o, float)
        return [x.movido(R, T) for x in (corpo_do_perfil(c), *map(corpo_da_parte, c.partes))]
    # pelo `pickle`, e não pelo `repr`: o do furo oblongo e o do numpy arredondam
    prontos = _CORPOS(pickle.dumps((pf.perfil(c.perfil), c), pickle.HIGHEST_PROTOCOL), fazer)
    return [x.copia(dados=y) for x, y in zip(prontos, (c, *c.partes))]


def _dos_criterios(cena: Cena, edificio, f: fb.Fabricacao, r: fb.Regras, cobre: set) -> list:
    """Devolve os furos, à espera dos parafusos: a outra peça da ligação pode ser um conjunto do modelo."""
    furos: list[tuple] = []                                  # (ponto, direção, espessura, peça, da base)
    elementos = {fb.PILAR: pd.PILAR, fb.VIGA: pd.VIGA}
    for m in (*f.pilares, *f.vigas, *f.barras):
        for c in m.pecas:
            if c.elemento_id in cobre or isinstance(c, px.Exata) or c.funcao == fb.CANTONEIRA:
                continue
            o, es, eu, ev = c.origem
            R, T = np.column_stack([es, eu, ev]).astype(float), np.array(o, float)
            p = pf.perfil(c.perfil)
            q = Peca(m.marca, elementos.get(c.elemento, c.elemento), c.perfil, R, T, _corpos_no_lugar(c), *c.acabado,
                     elemento_id=c.elemento_id, forma=(m.marca, c.s0, c.s1, c.partes, c.furos))
            for x in q.corpos:
                x.dono = q
            q.furados = [(k, q.ponto(x.s, x.u, x.v), q.R[:, "suv".index(x.eixo)], x.d)
                         for k, fs in zip(q.corpos, (c.furos, *(parte.furos for parte in c.partes))) for x in fs]
            for x in c.furos:
                furos.append((q, x, p.tw if x.eixo == "u" else pf.mesa_do_lado(p, x.v)[1], False))
            for parte in c.partes:
                n = parte.normal
                for x in parte.furos:
                    furos.append((q, x, parte.caixa[2 * n + 1] - parte.caixa[2 * n], parte.prefixo == fb.BASE))
            cena.pecas.append(q)
            _base_dos_criterios(cena, c, q, r)
    cena.contraflechas = {m.marca: c for m in f.marcas if (c := getattr(m.peca, "contraflecha", 0.0))}
    cena.pecas += [_da_trelica(m.marca, x) for m in f.trelicas for x in m.pecas]
    return furos


def _da_trelica(marca: str, x: fb.Trelica) -> Peca:
    """A tesoura ou o pilar treliçado montado, com s ao longo dele em planta."""
    pontos = [np.array(p, float) * 1000 for _k, b in x.barras for p in (b.inicio, b.fim)]
    a, b = max(((p, q) for p in pontos for q in pontos), key=lambda c: float(np.linalg.norm((c[1] - c[0])[:2])))
    d = (b - a) * (1, 1, 0)
    n = float(np.linalg.norm(d))
    es = d / n if n > 1.0 else np.array([1.0, 0.0, 0.0])
    eu = np.cross((0.0, 0.0, 1.0), es)
    corpos, donos = [], []
    for _k, b in x.barras:
        for c in x.cortadas.get(b.id, ()):
            o, s, u, v = c.origem
            corpos.append(replace(corpo_do_perfil(c), dados=c).movido(np.column_stack([s, u, v]).astype(float), np.array(o, float)))
            donos.append(b.id)
    chapas = [vs.corpo(c.faces, pd.CHAPA, None, c) for c in x.chapas]
    corpos += chapas
    donos += [x.barras[0][1].id] * len(chapas)
    T = np.array([a[0], a[1], min(p[2] for p in pontos)])
    q = Peca(marca, fb.TRELICA, x.tipo, np.column_stack([es, eu, (0.0, 0.0, 1.0)]), T, corpos, 0.0, n, elementos=tuple(b.id for _k, b in x.barras), donos=tuple(donos))
    for c in corpos:
        c.dono = q
    q.furados = [(c, p, d, ø) for c, chapa in zip(chapas, x.chapas) for p, d, ø, *_r in chapa.furos]          # os do contraventamento (MET.22b)
    q.furos = [(p, d) for _c, p, d, _ø in q.furados]
    return q


def _base_dos_criterios(cena: Cena, c: fb.Conjunto, q: Peca, r: fb.Regras) -> None:
    base = next((p for p in c.partes if p.prefixo == fb.BASE), None)
    if base is None:
        return
    s0, tb, u0, u1, v0, v1 = base.caixa
    d = fb.PARAFUSOS[r.chumbador][0]
    lado = r.lado_da_arruela
    eixos = np.column_stack([q.R[:, 1], q.R[:, 2], q.R[:, 0]])          # (u, v, s)
    cena.arruelas += [vs.prisma([(x.u - lado / 2, x.v - lado / 2), (x.u + lado / 2, x.v - lado / 2), (x.u + lado / 2, x.v + lado / 2),
                                 (x.u - lado / 2, x.v + lado / 2)], tb, tb + 9.5, eixos, q.T, tipo=pd.CHAPA) for x in base.furos]
    for x in base.furos:
        hexa = [(x.u + 0.92 * d * math.cos(k * math.pi / 3), x.v + 0.92 * d * math.sin(k * math.pi / 3)) for k in range(6)]
        for z in (tb + 9.5, tb + 9.5 + 0.98 * d, s0 - 0.98 * d):
            cena.porcas.append(vs.prisma(hexa, z, z + 0.95 * d, eixos, q.T, tipo=pd.PORCA))
        topo, fundo, raio = s0 - r.grout + r.rosca_do_chumbador, s0 - r.grout - r.embutimento, 2 * d
        # o gancho para dentro da base, na direção do centro dela, sem passar do meio
        n = math.hypot(x.u, x.v) or 1.0
        du, dv = (-x.u / n, -x.v / n) if x.u or x.v else (1.0, 0.0)
        pts = [(topo, x.u, x.v)] + [(fundo + d / 2 + raio - raio * math.sin(a), x.u + du * raio * (1 - math.cos(a)), x.v + dv * raio * (1 - math.cos(a)))
                                    for a in (math.pi * k / 10 for k in range(11))]
        pts.append((pts[-1][0] + 2 * d, *pts[-1][1:]))
        cena.chumbadores.append(Chumbador(np.array([q.ponto(*p) for p in pts]), d, r.chumbador))
    g = r.grout
    # a fundação de verdade é da prancha dela; aqui, um bloco nominal que envolve os chumbadores
    a, h = FORA_DA_BASE, r.embutimento + COBRE_O_CHUMBADOR
    cena.blocos.append(vs.prisma([(u0 - a, v0 - a), (u1 + a, v0 - a), (u1 + a, v1 + a), (u0 - a, v1 + a)], s0 - g - h, s0 - g, eixos, q.T,
                                 tipo=pd.CONCRETO, dados="nominal"))
    if g > 0:
        baixo = [(u0 - g, v0 - g), (u1 + g, v0 - g), (u1 + g, v1 + g), (u0 - g, v1 + g)]
        alto = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        a = np.array([(u, v, s0 - g) for u, v in baixo]) @ eixos.T + q.T
        b = np.array([(u, v, s0) for u, v in alto]) @ eixos.T + q.T
        cena.grouts.append(vs.corpo([a, b, *(np.array([a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]]) for i in range(4))], pd.GROUT))


def _chumbadores_do_modelo(cena: Cena, edificio) -> None:
    """Os das bases lançadas ou importadas: a barra, as porcas, a arruela, o que ancora embaixo e o grout, com as medidas do 3D (`geometria.pecas_de_aco`)."""
    chapas = {c.id: c for c in edificio.chapas_metalicas}
    pilares, com_grout = {p.id for p in edificio.pilares}, set()
    for g in (g for g in edificio.parafusos_metalicos if g.chumbador):
        d = fb.PARAFUSOS[g.diametro][0]
        w = -np.array(g.direcao, float)                      # para fora do concreto
        R = eixos(w)
        centro = 1000 * np.mean(np.array(g.lugares, float), axis=0)
        hexa = [(0.92 * d * math.cos(k * math.pi / 3), 0.92 * d * math.sin(k * math.pi / 3)) for k in range(6)]
        roda = [(1.3 * d * math.cos(k * math.pi / 8), 1.3 * d * math.sin(k * math.pi / 8)) for k in range(16)]
        for p, lugar in zip(pa.pegas(edificio, g), g.lugares):
            o, t = 1000 * np.array(p.cabeca if p.trechos else lugar, float), 1000 * p.espessura
            face = -(t + g.graute)                           # a do concreto, a partir do topo da chapa
            topo, fundo = face + pa.rosca_do_chumbador(g, t), face - g.embutimento
            cena.arruelas.append(vs.prisma(roda, 0.0, 9.5, R, o, tipo=pd.CHAPA))
            cena.porcas += [vs.prisma(hexa, z, z + alto, R, o, tipo=pd.PORCA) for z, alto in ((9.5, 0.98 * d), (9.5 + 0.98 * d, 0.62 * d))]
            pontos = [o + topo * w, o + fundo * w]
            if g.tipo == ps.GANCHO:
                raio, r = pa.raio_do_gancho(g), centro - o
                r = r - (r @ w) * w
                r = r / np.linalg.norm(r) if np.linalg.norm(r) > 1e-3 else R[:, 0]
                pontos[1:] = [o + (fundo + d / 2 + raio * (1 - math.sin(a))) * w + raio * (1 - math.cos(a)) * r for a in (math.pi * k / 10 for k in range(11))]
                pontos.append(pontos[-1] + 2 * d * w)
            elif g.tipo == ps.COM_PLACA:
                lado = 2 * d
                cena.ancoras += [vs.prisma([(-lado, -lado), (lado, -lado), (lado, lado), (-lado, lado)], fundo + d, fundo + d + 9.5, R, o, tipo=pd.CHAPA),
                                 vs.prisma(hexa, fundo + 0.1 * d, fundo + d, R, o, tipo=pd.PORCA)]
            cena.chumbadores.append(Chumbador(np.array(pontos), d, g.diametro))
            for i in (i for i in p.ids if i in chapas):
                c = chapas[i]
                for x in edificio.soldas_metalicas:
                    if i in x.ids:
                        cena.bases_do_modelo.update({k: DaBase(g.tipo, g.classe, c.aco, x.perna, x.uniao == ps.OBRA, x.lados == ps.CONTORNO, x.tipo)
                                                     for k in x.ids if k in pilares})
                if g.graute > 0 and c.id not in com_grout and w[2] > 0.95:
                    com_grout.add(c.id)
                    borda = np.array([c.ponto(x, y, c.faixa[0]) for x, y in c.contorno]) * 1000
                    _grout(cena, borda, float(o[2] + face), g.graute)


def _grout(cena: Cena, borda, concreto: float, alto: float) -> None:
    """Embaixo da placa de base, aberto a 45° até o concreto."""
    from shapely.geometry import Polygon
    alto_ = [(x, y) for x, y, _z in borda]
    baixo = list(Polygon(alto_).buffer(alto, join_style="mitre").exterior.coords)[:-1]
    baixo = [min(baixo, key=lambda b, a=a: math.dist(a, b)) for a in alto_]          # cada canto com o dele
    n = len(alto_)
    a, b = np.array([(x, y, concreto) for x, y in baixo]), np.array([(x, y, concreto + alto) for x, y in alto_])
    cena.grouts.append(vs.corpo([a, b, *(np.array([a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]]) for i in range(n))], pd.GROUT))


ENCOSTADAS, CHAPA_GROSSA = 3.0, 110.0          # mm: a folga entre as que o parafuso aperta e a mais grossa delas


def moldes(pecas) -> tuple | None:
    """MT.2h: os moldes dos corpos das peças, que são os mesmos de um comando para o outro. None: algum corpo se fez de novo, sem molde, e o que se
    conta com ele não se guarda."""
    vivos = tuple(c.molde for q in pecas for c in q.corpos)
    return None if None in vivos else vivos


_APERTOS = Guardados(1 << 14)                   # MT.2h


def aperto(p, d, pecas) -> tuple[float, float] | None:
    """Onde começa e acaba, ao longo de d a partir de p, o que o parafuso aperta: as chapas, almas e mesas encostadas que o eixo atravessa."""
    vivos = moldes(pecas)
    if vivos is None:
        return _aperto(p, d, pecas)
    return _APERTOS((p.tobytes(), d.tobytes(), *map(id, vivos)), lambda: _aperto(p, d, pecas), vivos)


def _aperto(p, d, pecas) -> tuple[float, float] | None:
    R, trechos = eixos(np.asarray(d, float)), []
    for c in (c for q in pecas for c in q.corpos):
        m = (c.caixa[0] + c.caixa[1]) / 2 - p
        meia = (c.caixa[1] - c.caixa[0]) / 2
        if (np.abs(m - (m @ d) * d) > meia + abs(float(meia @ np.abs(d))) + 1.0).any():
            continue
        juntas = _juntas(c)
        altura = (juntas.pontos - p) @ d
        planas = np.maximum.reduceat(altura, juntas.inicio) - np.minimum.reduceat(altura, juntas.inicio) < 0.5
        hs = sorted({round(h, 2) for h in altura[juntas.inicio[planas & juntas.com(p, R)]].tolist()})
        trechos += [(x, y) for x, y in zip(hs, hs[1:]) if y - x < CHAPA_GROSSA and _no_corpo(c, p + d * (x + y) / 2)]
    trechos = [t for t in trechos if t[0] < 60.0 and t[1] > -60.0]
    if not trechos:
        return None
    a, b = min(trechos, key=lambda t: max(t[0], -t[1], 0.0))
    while (outros := [t for t in trechos if t[0] < b + ENCOSTADAS and t[1] > a - ENCOSTADAS and (t[0] < a - 0.01 or t[1] > b + 0.01)]):
        a, b = min(a, *(t[0] for t in outros)), max(b, *(t[1] for t in outros))
    return a, b


class _Juntas:
    """As faces de um corpo numa conta só: o mesmo de `_na_face` e `vs.normal` em cada uma."""

    def __init__(self, faces) -> None:
        self.pontos, quantos = np.vstack(faces), np.array([len(f) for f in faces])
        self.inicio = np.cumsum(quantos) - quantos
        self.face = np.repeat(np.arange(len(faces)), quantos)
        self.seguinte = np.arange(len(self.pontos)) + 1
        self.seguinte[self.inicio + quantos - 1] = self.inicio
        self.normais = np.array([vs.normal(f) for f in faces])
        self.origens = self.pontos[self.inicio]

    def com(self, p, R) -> np.ndarray:
        """Em quais delas cai p (um ponto, ou um por face), visto ao longo de z de R."""
        w = self.pontos - (p if np.ndim(p) == 1 else p[self.face])
        x, y = w @ R[:, 0], w @ R[:, 1]
        c = np.flatnonzero((y > 0) != (y[self.seguinte] > 0))
        s = self.seguinte[c]
        cortes = c[x[c] - y[c] * (x[s] - x[c]) / (y[s] - y[c]) > 0]
        return np.bincount(self.face[cortes], minlength=len(self.inicio)) % 2 == 1


def alturas(c: vs.Corpo, p, d) -> tuple[np.ndarray, np.ndarray]:
    """De cada face, onde ela começa e acaba ao longo de d a partir de p."""
    juntas = _juntas(c)
    h = (juntas.pontos - p) @ d
    return np.minimum.reduceat(h, juntas.inicio), np.maximum.reduceat(h, juntas.inicio)


def _juntas(c: vs.Corpo) -> _Juntas:
    return c.da_geometria("_juntas", lambda c: _Juntas(c.faces))


INCLINADO = np.array([0.36, 0.48, 0.8])


def _no_corpo(c: vs.Corpo, p) -> bool:
    """Dentro do sólido: um raio inclinado corta as faces um número ímpar de vezes."""
    juntas = _juntas(c)
    ao_longo = juntas.normais @ INCLINADO
    corta = np.abs(ao_longo) >= 1e-9
    t = np.einsum("fk,fk->f", juntas.origens - p, juntas.normais) / np.where(corta, ao_longo, 1.0)
    return int(np.count_nonzero(corta & (t > 0) & juntas.com(p + t[:, None] * INCLINADO, _no_inclinado()))) % 2 == 1


@lru_cache(maxsize=1)
def _no_inclinado() -> np.ndarray:
    return eixos(INCLINADO)


EM_VOLTA_DA_CASA = tuple(product((-1, 0, 1), repeat=3))


def _parafusos_dos_furos(cena: Cena, furos, r: fb.Regras, exatas=()) -> None:
    """Um parafuso por linha de furos alinhados, com a cabeça na face de fora e o comprimento da pega. `exatas`: as peças que já têm os furos no lugar e
    podem receber uma ligação típica na outra ponta; os furos delas com parafuso do modelo ficam de fora."""
    P, D, mm = (np.array(v, float).reshape(len(cena.parafusos), *k) for v, k in (([b.p for b in cena.parafusos], (3,)), ([b.d for b in cena.parafusos], (3,)),
                                                                                 ([b.mm for b in cena.parafusos], ())))

    def ja_tem(p) -> bool:
        if not len(P):
            return False
        w = p - P
        ao = (w * D).sum(1)
        return bool(((np.linalg.norm(w - ao[:, None] * D, axis=1) < NO_FURO) & (-10.0 < ao) & (ao < mm)).any())
    itens = [(p, d, 0.0, q) for q in exatas for p, d in q.furos if not ja_tem(p)]
    for q, x, t, base in furos:
        if base:
            continue
        d = q.R[:, "suv".index(x.eixo)]
        p = q.ponto(x.s, x.u, x.v)
        q.furos.append((p, d))
        if not ja_tem(p):                                    # o parafuso do cruzamento do X prende duas barras dos critérios
            itens.append((p, d, t, q))
    grade = defaultdict(list)
    casas = np.round(np.array([x[0] for x in itens], float).reshape(-1, 3) / 150.0).astype(int).tolist()
    for k, casa in enumerate(casas):
        grade[tuple(casa)].append(k)
    vistos = set()
    for k, (p, d, t, q) in enumerate(itens):
        if k in vistos:
            continue
        juntos = []
        x0, y0, z0 = casas[k]
        for x, y, z in EM_VOLTA_DA_CASA:
            for j in grade.get((x0 + x, y0 + y, z0 + z), ()):
                w = itens[j][0] - p
                ao = float(w @ d)
                if j not in vistos and abs(abs(float(itens[j][1] @ d)) - 1) < 1e-3 and abs(ao) < 120 and np.linalg.norm(w - ao * d) < NO_FURO:
                    juntos.append((ao, itens[j][2], itens[j][3], j))
        if len({id(x[2]) for x in juntos}) < 2:
            vistos.add(k)
            continue
        vistos |= {x[3] for x in juntos}
        a, b = aperto(p, d, [x[2] for x in juntos]) or (min(x[0] - x[1] / 2 for x in juntos), max(x[0] + x[1] / 2 for x in juntos))
        cena.parafusos.append(Parafuso(p + a * d, d.copy(), r.parafuso, fb.comprimento_do_parafuso(r.parafuso, b - a), r.classe))


def _cantoneiras_soltas(cena: Cena, edificio, f: fb.Fabricacao) -> None:
    """MET.28d: a cantoneira parafusada dos dois lados tem marca própria e, na cena, vai com a viga que ela prende: o nó, as vistas e as plantas a
    veem como as chapas soldadas nela."""
    da_viga = {i: x.pecas[0] for x in edificio.ligacoes_metalicas if x.pecas for i in x.criadas.values()}
    for m in f.barras:
        for c in m.pecas:
            if isinstance(c, px.Exata) or c.funcao != fb.CANTONEIRA:
                continue
            o, *eixos = c.origem
            R, T = np.column_stack(eixos).astype(float), np.array(o, float)
            corpo = corpo_do_perfil(c).movido(R, T)
            meio = (corpo.caixa[0] + corpo.caixa[1]) / 2
            donas = [q for q in cena.pecas if q.elemento_id == da_viga.get(c.elemento_id)]
            if not donas:
                continue
            q = min(donas, key=lambda q: float(np.linalg.norm(q.ponto(min(max(q.local(meio)[0], q.s0), q.s1)) - meio)))      # o trecho em que ela encosta
            corpo.dono, corpo.dados = q, c
            q.corpos.append(corpo)
            furos = [(T + R @ np.array([x.s, x.u, x.v]), R[:, "suv".index(x.eixo)], x.d) for x in c.furos]
            q.furos += [(p, d) for p, d, _n in furos]
            q.furados += [(corpo, p, d, n) for p, d, n in furos]
            q.forma = (q.forma, m.marca, tuple(np.round(q.local(meio)).tolist()))
            q.__post_init__()


# --- a cena e os nós ----------------------------------------------------------------------------------------------------
def montar(edificio, f: fb.Fabricacao | None = None, r: fb.Regras | None = None) -> Cena:
    from estructo.modelo.barras_metalicas import REQUADRO
    from estructo.modelo.conjuntos_metalicos import PISO
    cena, cobre = Cena(do_piso={i for c in edificio.conjuntos_metalicos if c.tipo == PISO for i in c.criadas.values()},
                       requadros={b.id for b in edificio.barras_metalicas if b.funcao == REQUADRO},
                       funcoes={b.id: b.funcao for b in edificio.barras_metalicas}), set()
    for d in edificio.detalhamentos_metalicos:
        _fora, sai, dos_nos = px.validas(edificio, d)
        cobre |= _das_detalhadas(cena, d, sai | set(f.trocados) if f is not None else sai, dos_nos)
    if f is not None:
        furos, n = _dos_criterios(cena, edificio, f, r, cobre), len(cena.pecas)
        cena.chapas_de_no = set(f.chapas_de_no)
        if f.do_modelo is not None:                          # MET.25: os conjuntos soldados, as chapas e os parafusos lançados
            ja = len(cena.parafusos)
            _das_detalhadas(cena, f.do_modelo, set(), [(b, b.lugares) for b in f.do_modelo.parafusos if "mm" not in b.comprimento])
            for b in cena.parafusos[ja:]:
                b.do_modelo = True
            _chumbadores_do_modelo(cena, edificio)
            for c in f.absorvidos:                           # MET.28c: o pilar soldado a uma chapa do modelo ainda tem a base dos critérios
                o, *eixos = c.origem
                _base_dos_criterios(cena, c, Peca("", c.elemento, c.perfil, np.column_stack(eixos).astype(float), np.array(o, float), [], *c.acabado), r)
            _cantoneiras_soltas(cena, edificio, f)
        _parafusos_dos_furos(cena, furos, r, cena.pecas[n:])
    if r is not None:
        _blocos_que_faltam(cena, r)
    if any(b.funcao == bm.BARROTE for b in edificio.barras_metalicas):
        cena.do_vao = {b.id: b.funcao for b in edificio.barras_metalicas if b.funcao in (bm.BARROTE, "Terça")}
    cena.travejamentos = lm.lugares_do_travejamento(edificio)
    _ligar(cena)
    _soldar_tubos(cena, edificio)
    return cena


def _soldar_tubos(cena: Cena, edificio) -> None:
    """Os contraventamentos em tubo que entram numa chapa soldada num pilar, numa viga ou num banzo. A solda lançada pelo projetista vale no
    lugar da típica: a perna, se ele a escolheu, e se é de obra."""
    tubos = [p for p in cena.pecas if p.elemento == fb.BARRA and p.perfil in pf.catalogo() and pf.perfil(p.perfil).forma in ("TR", "TC")]
    if not tubos:
        return
    das_chapas = {c.id: c for c in edificio.chapas_metalicas}
    lancadas = {}                             # id do tubo → [(solda, ponto da chapa dela, mm)]
    for s in edificio.soldas_metalicas:
        for i, j in ((s.principal, k) for k in s.secundarias):
            for chapa, tubo in ((i, j), (j, i)):
                if chapa in das_chapas:
                    lancadas.setdefault(tubo, []).append((s, 1000 * np.array(das_chapas[chapa].origem, float)))
    chapas = [(p, c) for p in cena.pecas if p.elemento in (pd.PILAR, pd.VIGA, fb.TRELICA, fb.BARRA) for c in p.corpos if c.tipo == pd.CHAPA]
    for v in tubos:
        for ponta, para in ((v.ponto(v.s0), v.R[:, 0]), (v.ponto(v.s1), -v.R[:, 0])):
            for apoio, c in chapas:
                if apoio is v or (ponta < c.caixa[0] - 60.0).any() or (ponta > c.caixa[1] + 60.0).any():
                    continue
                f = max(c.faces, key=lambda f: float(np.linalg.norm(sum(np.cross(f[k] - f[0], f[k + 1] - f[0]) for k in range(1, len(f) - 1)))))
                n = vs.normal(f)
                fundo = [float(x @ n) for fa in c.faces for x in fa]
                if abs(float(n @ para)) > 0.02 or not min(fundo) - 1.0 < float(ponta @ n) < max(fundo) + 1.0:
                    continue
                cobre = _dentro_da_chapa(f, n, ponta, para)
                if getattr(c.dados, "marca", "") in cena.chapas_de_no:               # a típica tem os cantos arredondados para fora: a solda é a da conta
                    cobre = 5.0 * math.floor(cobre / 5.0 + 0.02)
                if cobre > 20.0:
                    t = max(fundo) - min(fundo)
                    # a da ponta de cá: a chapa mais perto dela do que da outra ponta
                    s = next((s for s, q in lancadas.get(v.elemento_id, ()) if np.linalg.norm(q - ponta) < (v.s1 - v.s0) / 2), None)
                    perna = s is not None and s.perna or fb.lg.perna_minima(min(t, pf.perfil(v.perfil).tw))
                    de_obra = s is None or s.uniao == ps.OBRA
                    cena.soldas += [SoldaDaBarra(ponta + s * para, n.copy(), "", "", "", [apoio, v], espessura=t, cobre=cobre, perna=perna, chapa=c, de_obra=de_obra)
                                   for s in (0.0, cobre)]


@dataclass(frozen=True)
class Rasgo:
    """O corte na parede do tubo por onde entra a chapa: de `s0` a `s1` mm no eixo da peça, com `largura` (a chapa e a folga de `chapa_de_no.RASGO`).
    `outro`: o começo dele na parede oposta, que a chapa inclinada desloca."""
    s0: float
    s1: float
    largura: float
    passante: bool = False
    outro: float = 0.0


def rasgos_da_peca(peca) -> list[Rasgo]:
    """MET.22b9: os rasgos do tubo, nas pontas e, no que passa inteiro no meio do X, o da chapa que o atravessa: os mesmos do 3D e do CNC."""
    if isinstance(peca, fb.Conjunto):
        rasgos, s0, s1 = peca.rasgos, peca.s0, peca.s1
    else:
        partes = [p for p, _x in peca.geometria.perfis if p.rasgos]
        if not partes:
            return []
        rasgos, ss = partes[0].rasgos, [q[0] for f in partes[0].faces for q in f]
        s0, s1 = min(ss), max(ss)
    paredes: dict[tuple, list] = {}                                  # a chapa: a normal dela, a largura e o comprimento
    for a, b, n, largura in rasgos:
        de, ate = sorted((a[0], b[0]))
        na_ponta = de < s0 + 1.0 or ate > s1 - 1.0
        paredes.setdefault((na_ponta, round(de) if na_ponta else 0, tuple(abs(round(x, 2)) for x in n), largura), []).append((round(de, 1), round(ate, 1)))
    saida = []
    for (na_ponta, _s, _n, largura), xs in paredes.items():
        xs.sort()
        for (de, ate), (outro, _fim) in zip(xs[::2], xs[1::2]):
            saida.append(Rasgo(de, ate, largura) if na_ponta else Rasgo(de, ate, largura, True, outro))
    return sorted(saida, key=lambda r: r.s0)


def _dentro_da_chapa(face, n, p, d) -> float:
    """mm da reta que sai de `p` no sentido `d` até deixar a face."""
    from shapely.geometry import LineString, Polygon
    e = np.cross(n, d)
    corte = Polygon([((q - p) @ d, (q - p) @ e) for q in face]).intersection(LineString([(0.0, 0.0), (5000.0, 0.0)]))
    return 0.0 if corte.is_empty else float(corte.bounds[2])


def _ligar(cena: Cena) -> None:
    """Quais peças cada parafuso prende: as que têm um furo no eixo dele."""
    from scipy.spatial import cKDTree
    furos = [(p, d, q) for q in cena.pecas for p, d in q.furos]
    if not furos or not cena.parafusos:
        return
    arvore = cKDTree(np.array([x[0] for x in furos]))
    for b in cena.parafusos:
        vistos = []
        for k in arvore.query_ball_point(b.p + b.d * b.mm / 2, b.mm / 2 + 25):
            p, d, q = furos[k]
            w = p - b.p
            ao = float(w @ b.d)
            if abs(float(d @ b.d)) > 0.99 and np.linalg.norm(w - ao * b.d) < NO_FURO and not any(q is x for x in vistos):
                vistos.append(q)
        b.pecas = vistos
    _ligar_cabos(cena)


JUNTO_DO_CABO = 80.0             # mm, do eixo dele: a meia largura da maior peça do terminal
RENTE = 1.0                      # mm


def _ligar_cabos(cena: Cena) -> None:
    """MET.39c: o parafuso da chapa de olhal prende o cabo, que não tem conjunto soldado: as peças do terminal ficam no eixo dele, soltas. As de cada
    ponta começam antes do pino da chapa de olhal; as do cabo do vão vizinho, na mesma linha, só depois dela."""
    os_cabos = [p for p in cena.pecas if flexivel(p) and pf.do_cabo(p.perfil)]
    soltas = [(q, np.vstack([f for c in q.corpos for f in c.faces])) for q in cena.pecas if q.elemento == ps.CHAPA and q.corpos] if os_cabos else []
    do_cabo = {}
    for v in os_cabos:
        for ponta, para in ((v.ponto(v.s0), -v.R[:, 0]), (v.ponto(v.s1), v.R[:, 0])):          # `para`: do cabo ao nó
            nesta = []                                       # (onde começa, a peça)
            for q, pontos in soltas:
                s = (pontos - ponta) @ para
                if s.max() > RENTE and float(np.linalg.norm(pontos - ponta - np.outer(s, para), axis=1).max()) < JUNTO_DO_CABO:
                    nesta.append((float(s.min()), q))
            nesta.sort(key=lambda x: x[0])
            aco = next((x for _s, q in nesta if (x := getattr(q.corpos[0].dados, "aco", "")) in (cabos.FORJADO, cabos.DA_MANILHA)), "")
            pino = cabos.na_ponta(pf.do_cabo(v.perfil), aco == cabos.FORJADO).fim if aco else 0.0
            for s, q in nesta:
                if s < pino:
                    do_cabo[id(q)] = v
                    v.terminais += q.corpos
    for b in cena.parafusos if do_cabo else ():
        b.pecas = [do_cabo.get(id(q), q) for q in b.pecas]


FORA_DO_EIXO = 1000.0                     # mm: mais que a meia altura de qualquer perfil com a chapa de topo
NO_PILAR, NA_VIGA, NO_POSTE, EMENDA, DE_BARRA, CRUZAMENTO, DE_TERCA, TRAVEJAMENTO = "pilar", "viga", "poste", "emenda", "barra", "cruzamento", "terça", "travejamento"
# os nós dos contraventamentos, na chapa de nó e no calço do meio do X, os suportes de terça e de longarina e o travejamento dos perfis duplos
DAS_BARRAS = (DE_BARRA, CRUZAMENTO, DE_TERCA, TRAVEJAMENTO)
TERCAS = ("Terça", "Longarina")
ENCOSTADA = 2.0                              # mm entre a nervura e a chapa do suporte
ALEM_DO_TRANSPASSE = 2000.0                  # mm do suporte à ponta do transpasse mais comprido


@dataclass(eq=False)
class No:
    tipo: str
    apoio: Peca
    vigas: list                               # as que chegam
    parafusos: list
    ponto: np.ndarray                         # no eixo do apoio, no nível dos parafusos
    na_alma: list = field(default_factory=list)              # MET.28d: os que prendem na viga a cantoneira solta deste nó
    de_outros: frozenset = frozenset()        # as marcas das chapas de nó dos contraventamentos, que têm o detalhe delas
    funcao: str = ""                          # MET.22h: «Terça» ou «Longarina», a que o suporte prende
    requadro: bool = False                    # AS.6c: as barras que chegam são do requadro de um piso, e não contraventamentos
    soltas: list = field(default_factory=list)           # AS.9u4: as chapas soltas, que os parafusos prendem nas duas peças
    funcoes: dict = field(default_factory=dict)          # {id: função}, no contorno do vão da cobertura
    repetido: bool = False                    # MET.14l2h: outro travejamento igual da mesma barra já leva a etiqueta

    @property
    def do_apoio(self) -> list[vs.Corpo]:
        """Os corpos do apoio que são deste nó: na tesoura, o banzo e a chapa; no nó das vigas, sem as chapas dos contraventamentos."""
        if self.tipo == TRAVEJAMENTO:
            return [c for c in self.apoio.corpos if c.tipo == pd.PERFIL]
        if self.tipo == DE_TERCA:                            # no pilar de canto, sem o suporte da outra parede
            return [self.perfil_do_apoio, *self.chapas, *self.nervuras]
        if self.tipo in DAS_BARRAS:
            return [self.perfil_do_apoio, *self.chapas] if self.apoio.elemento == fb.TRELICA else self.apoio.corpos
        return [c for c in self.apoio.corpos if c.tipo != pd.CHAPA or getattr(c.dados, "marca", "") not in self.de_outros]

    @property
    def todos(self) -> list:
        return [*self.parafusos, *self.na_alma]

    @property
    def chave(self) -> int:
        """O mesmo nó, também quando `nos` é chamado de novo para a mesma cena."""
        return id(self.parafusos[0])

    @property
    def no_apoio(self) -> np.ndarray:
        """Os eixos do contorno do vão, em colunas: ao longo do apoio, para o lado e na altura dele. A cobertura é inclinada, e a ligação acompanha."""
        s, h = self.apoio.R[:, 0], self.apoio.R[:, 2] * (1.0 if self.apoio.R[2, 2] > 0 else -1.0)
        return np.column_stack([s, np.cross(h, s), h])

    @property
    def lugar(self) -> np.ndarray:
        """Onde o nome dele vai: o do contraventamento, na chapa, longe do nó da viga."""
        return np.mean([b.meio for b in self.parafusos], 0) if self.tipo in DAS_BARRAS else self.ponto

    @property
    def perfil_do_apoio(self) -> vs.Corpo:
        """O corpo do perfil que recebe as peças: na tesoura, o banzo em que a chapa está."""
        perfis = _banzos(self.apoio, self.parafusos[0].d) if self.apoio.elemento == fb.TRELICA else [c for c in self.apoio.corpos if c.tipo == pd.PERFIL]
        return min(perfis or self.apoio.corpos, key=lambda c: float(np.linalg.norm(np.maximum(np.maximum(c.caixa[0] - self.ponto, self.ponto - c.caixa[1]), 0.0))))

    @property
    def chapas(self) -> list[vs.Corpo]:
        """As chapas do apoio furadas por estes parafusos ou soldadas nos tubos; no travejamento, as soltas."""
        if self.tipo == TRAVEJAMENTO:
            return [c for p in self.soltas for c in p.corpos]
        if soldadas := {id(b.chapa): b.chapa for b in self.parafusos if isinstance(b, SoldaDaBarra)}:
            return list(soldadas.values())
        return list({id(c): c for c, p, _d, *_r in self.apoio.furados if c.tipo == pd.CHAPA
                     and any(float(np.linalg.norm(vs.cruz(p - b.p, b.d))) < NO_FURO and abs(float((p - b.meio) @ b.d)) < b.mm for b in self.parafusos)}.values())

    @property
    def nervuras(self) -> list[vs.Corpo]:
        """MET.22h: as chapas do apoio encostadas na do suporte."""
        chapas = self.chapas
        return [c for c in self.apoio.corpos if c.tipo == pd.CHAPA and not any(c is q for q in chapas)
                and any((c.caixa[0] < q.caixa[1] + ENCOSTADA).all() and (c.caixa[1] > q.caixa[0] - ENCOSTADA).all() for q in chapas)]

    @property
    def em_tubo(self) -> bool:
        """MET.22b7: o meio do X de tubos, com a chapa que atravessa o que passa inteiro."""
        return self.tipo == CRUZAMENTO and self.apoio.elemento == fb.BARRA

    @property
    def tubo_rasgado(self) -> bool:
        """A chapa passa pelo tubo; no joelho e na chapa de topo de duas barras em I não há rasgo."""
        return self.em_tubo and pf.perfil(getattr(self.perfil_do_apoio.dados, "perfil", "") or self.apoio.perfil).forma in ("TR", "TC")

    @property
    def eixo_do_apoio(self) -> np.ndarray:
        return np.array(self.perfil_do_apoio.dados.origem[1], float) if self.apoio.elemento == fb.TRELICA else self.apoio.R[:, 0]

    @property
    def apoio_id(self) -> str:
        return self.apoio.elemento_id or getattr(self.perfil_do_apoio.dados, "elemento_id", "")

    def dos(self, viga: Peca) -> list:
        return [b for b in self.parafusos if any(x is viga for x in b.pecas)]

    def da_alma(self, viga: Peca) -> list:
        return [b for b in self.na_alma if any(x is viga for x in b.pecas)]


def _banzos(p: Peca, normal) -> list:
    """Os banzos no plano da chapa; na cumeeira, só o da água dela."""
    banzos = [c for c in p.corpos if getattr(c.dados, "funcao", "").startswith("Banzo")]
    return [c for c in banzos if abs(float(np.array(c.dados.origem[1], float) @ normal)) < 0.02] or banzos


def flexivel(p: Peca) -> bool:
    """MET.39b: a barra redonda, que leva a chapa de ponta no conjunto dela."""
    return p.elemento == fb.BARRA and p.perfil in pf.catalogo() and pf.flexivel(p.perfil)


def terminal_no_no(v: Peca, ponto) -> list[vs.Corpo]:
    """As chapas de ponta da barra redonda, ou o terminal do cabo, do lado do nó em `ponto`."""
    corpos = [*(c for c in v.corpos if c.tipo == pd.CHAPA), *v.terminais]
    outra = max(v.pontas, key=lambda p: float(np.linalg.norm(p - ponto)))
    return [c for c in corpos if np.linalg.norm((c.caixa[0] + c.caixa[1]) / 2 - ponto) < np.linalg.norm((c.caixa[0] + c.caixa[1]) / 2 - outra)]


def _nos_de_barra(cena: Cena, menos: set[int]) -> list[No]:
    """MET.22b: as barras parafusadas na chapa de nó soldada num pilar, numa viga ou num banzo. `menos`: as chapas que já têm nó."""
    def terca(v: Peca) -> str:
        funcao = cena.funcoes.get(v.elemento_id, "")
        return funcao if funcao in TERCAS else ""
    furos_da_chapa: dict[int, np.ndarray] = {}

    def na_chapa(p: Peca, b) -> bool:
        """Algum furo das chapas de `p` está no eixo do parafuso."""
        furos = furos_da_chapa.get(id(p))
        if furos is None:
            furos = furos_da_chapa[id(p)] = np.array([q for c, q, *_r in p.furados if c.tipo == pd.CHAPA], float).reshape(-1, 3)
        return bool((np.linalg.norm(vs.cruz(furos - b.p, b.d), axis=1) < NO_FURO).any()) if len(furos) else False
    soltos: dict[int, list] = defaultdict(list)
    for b in (*cena.parafusos, *cena.soldas):
        barras = [p for p in b.pecas if p.elemento == fb.BARRA]
        # quem recebe é a peça que tem a chapa
        apoio = b.pecas[0] if isinstance(b, SoldaDaBarra) else next((p for p in b.pecas if not flexivel(p) and na_chapa(p, b)), None)
        if apoio is not None and not terca(apoio) and any(map(terca, barras)):          # a viga de cobertura também é barra, e é quem recebe
            barras = [p for p in barras if terca(p)]
        for v in barras:
            if apoio is not None and apoio.elemento == fb.BARRA and abs(float(b.d @ apoio.R[:, 0])) > 0.3 and apoio.elemento_id not in cena.requadros and not terca(v):
                continue                                     # a chapa de topo da viga lançada como barra, não uma chapa de nó nem um suporte de terça (MET.25s)
            if apoio is not None and v is not apoio and id(apoio) not in menos and apoio.elemento_id not in cena.do_piso:
                soltos[id(apoio)].append((b, apoio, v))
    saida = []
    for itens in soltos.values():
        apoio, por_barra = itens[0][1], []
        for v in {id(v): v for _b, _a, v in itens}.values():
            for g in _por_lugar([i for i in itens if i[2] is v], v):                # a barra que chega ao mesmo pilar pelas duas pontas
                bs = [i[0] for i in g]
                meio = np.mean([b.meio for b in bs], 0)
                por_barra.append((no_eixo_do_apoio(apoio, v, meio, bs[0].d), v, bs, terca(v)))
        juntos: list[list] = []
        for x in por_barra:
            ate = MESMO_NO if apoio.elemento == pd.PILAR and not x[3] else MESMO_NO_NA_VIGA         # no pilar, as que chegam por cima e por baixo da viga; no de canto, uma longarina de cada parede
            perto = next((j for j in juntos if j[0][3] == x[3] and (not x[3] or abs(float(j[0][1].R[:, 0] @ x[1].R[:, 0])) > 0.99) and np.linalg.norm(j[0][0] - x[0]) < ate and abs(float(j[0][2][0].d @ x[2][0].d)) > 0.99), None)
            juntos.append([x]) if perto is None else perto.append(x)
        for j in juntos:
            if j[0][3]:
                saida.append(_do_suporte(cena, apoio, j))
                continue
            requadro = all(x[1].elemento_id in cena.requadros for x in j)
            tipo = DE_BARRA if requadro else CRUZAMENTO if apoio.elemento == fb.BARRA or len(j) > 1 and apoio.corpos and all(c.tipo == pd.CHAPA for c in apoio.corpos) else DE_BARRA
            saida.append(No(tipo, apoio, [x[1] for x in j], list({id(b): b for x in j for b in x[2]}.values()), np.mean([x[0] for x in j], 0), requadro=requadro))
    return saida


def _do_suporte(cena: Cena, apoio: Peca, juntas) -> No:
    """MET.22h: a terça ou a longarina na chapa do suporte, com os parafusos das pontas do transpasse, que não passam na chapa."""
    vigas = [x[1] for x in juntas]
    ponto = np.mean([x[0] for x in juntas], 0)
    do_transpasse = [b for b in cena.parafusos if len(vigas) > 1 and len(b.pecas) > 1 and all(any(p is v for v in vigas) for p in b.pecas)
                     and np.linalg.norm(b.meio - ponto) < ALEM_DO_TRANSPASSE]
    return No(DE_TERCA, apoio, vigas, list({id(b): b for x in juntas for b in x[2]}.values()), ponto, do_transpasse, funcao=juntas[0][3])


def no_eixo_do_apoio(apoio: Peca, v: Peca, meio, normal) -> np.ndarray:
    """O ponto do eixo do perfil que recebe a chapa mais perto do eixo da barra."""
    d = v.R[:, 0]
    if apoio.elemento == fb.TRELICA:                         # o banzo que a reta da barra encontra mais perto da chapa
        eixos = [(np.array(c.dados.origem[1], float), np.array(c.dados.origem[0], float), c) for c in _banzos(apoio, normal)]
    else:
        eixos = [(apoio.R[:, 0], apoio.T, c) for c in apoio.corpos if c.tipo == pd.PERFIL][:1]
    melhor = (math.inf, meio)
    for a, o, c in eixos:
        k = float(a @ d)
        w = v.T - o
        t = (float(w @ a) - k * float(w @ d)) / max(1.0 - k * k, 1e-9)           # no eixo do perfil, o mais perto da reta da barra
        p = o + t * a
        fora = float(np.linalg.norm(np.maximum(np.maximum(c.caixa[0] - p, p - c.caixa[1]), 0.0)))
        melhor = min(melhor, (round(float(np.linalg.norm(p - meio)) + 3 * fora, 1), p), key=lambda x: x[0])
    return melhor[1]


def nos(cena: Cena) -> list[No]:
    """Os encontros parafusados: vigas em pilar, em viga, poste sob a viga que passa, emendas e contraventamentos."""
    pares: dict[tuple, list] = defaultdict(list)
    for b in cena.parafusos:
        ps = [p for p in b.pecas if p.elemento in (pd.PILAR, pd.VIGA)]
        if len(ps) < 2:
            continue
        ps.sort(key=lambda p: _de_apoio(p, b.meio))
        for outra in ps[1:]:
            pares[(id(ps[0]), id(outra))].append((b, ps[0], outra))
    por_apoio: dict[int, list] = defaultdict(list)
    for a, b in list(pares):                                # o par tem um apoio só, o da maioria dos parafusos
        itens = pares[(a, b)]
        volta = pares.get((b, a), [])
        if len(volta) > len(itens) or not itens:
            continue
        itens = itens + [(x, p, q) for x, q, p in volta]
        pares[(a, b)], pares[(b, a)] = [], []
        por_apoio[a].append(itens)
    saida = []
    for grupos in por_apoio.values():
        apoio = grupos[0][0][1]
        soltos = []
        for itens in grupos:                                 # a mesma peça pode chegar em dois lugares
            for g in _por_lugar(itens, apoio):
                soltos.append((float(np.mean([apoio.local(i[0].meio)[0] for i in g])), g))
        soltos.sort(key=lambda x: x[0])
        juntos: list[list] = []
        for s, g in soltos:
            if apoio.elemento == pd.VIGA and abs(float(apoio.R[:, 0] @ g[0][2].R[:, 0])) > 0.6:
                juntos.insert(0, [(s, g)])                   # a emenda de topo é um nó só dela
            elif juntos and s - juntos[-1][0][0] < (MESMO_NO if apoio.elemento == pd.PILAR else MESMO_NO_NA_VIGA):
                juntos[-1].append((s, g))
            else:
                juntos.append([(s, g)])
        for j in juntos:
            vigas, parafusos = [], []
            for _s, g in j:
                for b, _a, v in g:
                    if not any(v is x for x in vigas):
                        vigas.append(v)
                    if not any(b is x for x in parafusos):
                        parafusos.append(b)
            s = float(np.mean([apoio.local(b.meio)[0] for b in parafusos]))
            ponto = apoio.ponto(s)
            if apoio.elemento == pd.PILAR:
                passa = all(da_ponta(v, ponto) > PERTO_DA_PONTA for v in vigas)
                tipo = NO_POSTE if passa else NO_PILAR
            else:
                tipo = EMENDA if len(vigas) == 1 and max(da_ponta(apoio, ponto), da_ponta(vigas[0], ponto)) < PERTO_DA_PONTA and \
                    abs(float(parafusos[0].d @ vigas[0].R[:, 0])) > 0.6 else NA_VIGA
            saida.append(No(tipo, apoio, vigas, parafusos, ponto, _na_alma(cena, vigas, parafusos), frozenset(cena.chapas_de_no)))
    do_vao = _do_vao(cena)
    travados = _dos_travejamentos(cena)
    return saida + _nos_de_barra(cena, {id(c) for n in (*do_vao, *travados) for c in n.soltas}) + do_vao + travados


def _dos_travejamentos(cena: Cena) -> list[No]:
    """MET.14l2h: as chapas ou cantoneiras parafusadas de cada lugar do travejamento. Um nó por lugar, com o perfil duplo ou com os dois perfis."""
    lugares: dict[tuple, dict] = defaultdict(dict)
    for b in cena.parafusos if cena.travejamentos else ():
        for c in b.pecas:
            if c.elemento_id in cena.travejamentos:
                lugares[cena.travejamentos[c.elemento_id]][id(b)] = b
    quantos: dict[str, list] = defaultdict(list)
    for liga, k in lugares:
        quantos[liga].append(k)
    saida = []
    for (liga, k), bs in sorted(lugares.items()):
        todas = list({id(p): p for b in bs.values() for p in b.pecas}.values())
        soltas = [p for p in todas if p.elemento_id in cena.travejamentos]
        barras = sorted((p for p in todas if not any(p is c for c in soltas)), key=lambda p: (tuple(np.round(p.T, 0)), p.marca))
        if not barras:
            continue
        meio = np.mean([b.meio for b in bs.values()], 0)
        ponto = np.mean([p.ponto(float(p.local(meio)[0])) for p in barras], 0)
        do_meio = sorted(quantos[liga])[len(quantos[liga]) // 2]
        saida.append(No(TRAVEJAMENTO, barras[0], barras[1:] or barras[:1], list(bs.values()), ponto, soltas=soltas, repetido=k != do_meio))
    return saida


def _do_vao(cena: Cena) -> list[No]:
    """AS.9u4: a ponta da peça do contorno do vão na alma da que a apoia, pela cantoneira solta que os parafusos prendem nas duas."""
    if not cena.do_vao:
        return []
    por_chapa: dict[int, tuple] = {}
    for b in cena.parafusos:
        barras = [p for p in b.pecas if p.elemento_id in cena.do_vao]
        for c in b.pecas if len(barras) == 1 else ():
            if c.elemento == ps.CHAPA:
                por_chapa.setdefault(id(c), (c, []))[1].append((barras[0], b))
    saida = []
    for c, pares in por_chapa.values():
        juntas = sorted({id(p): p for p, _b in pares}.values(), key=lambda p: _de_apoio(p, next(b.meio for q, b in pares if q is p)))
        if len(juntas) != 2 or all(cena.do_vao[p.elemento_id] != bm.BARROTE for p in juntas):
            continue
        apoio, peca = juntas
        ponto = apoio.ponto(float(apoio.local(sum(peca.pontas) / 2)[0]))              # onde o eixo da que chega cruza o do apoio
        saida.append(No(NA_VIGA, apoio, [peca], [b for _p, b in pares], ponto, soltas=[c], funcoes={p.elemento_id: cena.do_vao[p.elemento_id] for p in juntas}))
    return saida


def _na_alma(cena: Cena, vigas, parafusos) -> list:
    """Os parafusos da outra aba das cantoneiras soltas que os do nó prendem no apoio: na cena elas são da viga, e eles só atravessam peças dela."""
    def passa(b, c) -> bool:
        return bool((c.caixa[0] <= np.maximum(b.p, b.p + b.d * b.mm) + 1.0).all() and (np.minimum(b.p, b.p + b.d * b.mm) - 1.0 <= c.caixa[1]).all())
    soltas = [c for v in vigas for c in v.corpos if getattr(c.dados, "funcao", "") == fb.CANTONEIRA and any(passa(b, c) for b in parafusos)]
    return [b for b in cena.parafusos if soltas and len(b.pecas) == 1 and any(b.pecas[0] is v for v in vigas) and any(passa(b, c) for c in soltas)]


def _no_braco(p: Peca, ponto) -> bool:
    """Longe do eixo do pilar: é a ponta de uma viga soldada nele, num conjunto."""
    return p.elemento == pd.PILAR and float(np.linalg.norm(p.local(ponto)[1:])) > FORA_DO_EIXO


def da_ponta(p: Peca, ponto) -> float:
    if _no_braco(p, ponto):
        return 0.0
    s = p.local(ponto)[0]
    return float(min(abs(s - p.s0), abs(s - p.s1)))


def _de_apoio(p: Peca, ponto) -> tuple:
    """Na frente, quem apoia: o pilar, depois a viga que passa pelo encontro. O pilar com uma viga soldada chega ao outro pilar pela ponta dela: vale o de eixo mais perto."""
    pilar = p.elemento == pd.PILAR
    return not pilar, pilar and round(float(np.linalg.norm(p.local(ponto)[1:])) / 100), da_ponta(p, ponto) < 150, -da_ponta(p, ponto)


def _por_lugar(itens, apoio: Peca) -> list:
    itens = sorted(itens, key=lambda i: apoio.local(i[0].meio)[0])
    saida = [[itens[0]]]
    for a, b in zip(itens, itens[1:]):
        if apoio.local(b[0].meio)[0] - apoio.local(a[0].meio)[0] > MESMO_NO:
            saida.append([])
        saida[-1].append(b)
    return saida


# --- os corpos miúdos, para as perspectivas -----------------------------------------------------------------------------
LADOS_DO_FURO = 12
CABECA, PORCA, SEXTAVADO = 0.625, 0.98, 1.625          # alturas e largura entre faces sobre o ø: parafuso sextavado pesado (ASME B18.2.6)


def eixos(d: np.ndarray, lado=None) -> np.ndarray:
    if lado is None:
        lado = vs.cruz(d, np.array((0.0, 0.0, 1.0) if abs(d[2]) < 0.9 else (1.0, 0.0, 0.0)))
        lado /= np.linalg.norm(lado)
    return np.column_stack([lado, vs.cruz(d, lado), d])


def _roda(n: int, raio: float) -> list:
    return [(raio * math.cos(2 * math.pi * k / n), raio * math.sin(2 * math.pi * k / n)) for k in range(n)]


LADOS_DO_CONE = 24


def corpos_do_parafuso(b: Parafuso, pega: float) -> list:
    """O corpo que o arquivo deu ou a cabeça, a haste e a porca pela norma do parafuso; `pega` (mm): da cabeça à porca."""
    R = eixos(b.d, b.lado)
    if b.forma is not None:
        return [b.forma.movido(R, b.p, b)]
    sextavado = _roda(6, SEXTAVADO * b.ø / math.sqrt(3))
    if b.cone:
        boca, alto = b.cone
        a, c = (np.array([(x, y, z) for x, y in _roda(LADOS_DO_CONE, r)]) for r, z in ((boca / 2, 0.0), (b.ø / 2, alto)))
        lados = [np.array([p, q, s, r]) for p, q, r, s in zip(a, np.roll(a, -1, 0), c, np.roll(c, -1, 0))]
        cone = vs.corpo([a[::-1], c, *(f[::-1] if vs.normal(f) @ np.array([*f[0][:2], 0.0]) < 0 else f for f in lados)], PARAFUSO).movido(R, b.p, b)
        return [cone, *(vs.prisma(q, z0, z1, R, b.p, tipo=PARAFUSO, dono=b) for q, z0, z1 in (
            (_roda(10, b.ø / 2), alto, b.mm), (sextavado, pega, pega + PORCA * b.ø)))]
    return [vs.prisma(c, z0, z1, R, b.p, tipo=PARAFUSO, dono=b) for c, z0, z1 in (
        (sextavado, -CABECA * b.ø, 0.0), (_roda(10, b.ø / 2), 0.0, b.mm), (sextavado, pega, pega + PORCA * b.ø))]


def corpos_do_chumbador(c: Chumbador) -> list:
    """Um prisma de dez lados por trecho reto."""
    saida = []
    for a, b in zip(c.eixo, c.eixo[1:]):
        n = float(np.linalg.norm(b - a))
        if n > 0.1:
            saida.append(vs.prisma(_roda(10, c.d / 2), 0.0, n, eixos((b - a) / n), a, tipo=pd.CHUMBADOR, dono=c))
    return saida


def aneis_dos_furos(p: Peca) -> list:
    """[(corpo, (n, 2, 3))]: o contorno dos furos, nas faces do corpo que cada um atravessa."""
    saida = []
    ao_longo = getattr(p, "R", np.eye(3))[:, 0]
    roda = np.array(_roda(LADOS_DO_FURO, 0.5))
    por_corpo: dict[int, list] = defaultdict(list)
    for c, *furo in p.furados:
        por_corpo[id(c)].append((c, *furo))
    for furos in por_corpo.values():
        c = furos[0][0]
        planos = [(vs.normal(f), f) for f in c.faces]
        normais = np.array([n for n, _f in planos]).reshape(-1, 3)
        segs = []
        for _c, ponto, d, ø, *onde in furos:
            onde = onde[0] if onde else ()
            R = eixos(d)
            for k in np.flatnonzero(np.abs(normais @ d) > 0.989):               # MT.2h: a folga é a do arredondamento; a conta de cada face decide
                n, f = planos[k]
                h = float((f[0] - ponto) @ d)
                if abs(float(n @ d)) > 0.99 and (any(abs(h - x) < 0.5 for x in onde) if onde else abs(h) < 80.0) and _na_face(f, ponto, R):
                    anel = ponto + h * d + (ø * roda @ R[:, :2].T if not isinstance(ø, ps.FuroAlongado) else _anel_do_oblongo(ø, d, ao_longo))
                    segs.append(np.stack([anel, np.roll(anel, -1, 0)], 1))
        if segs:
            saida.append((c, np.concatenate(segs)))
    return saida


def _anel_do_oblongo(ø, d: np.ndarray, ao_longo: np.ndarray) -> np.ndarray:
    """AS.7c: o contorno em volta do centro, no plano perpendicular a `d`; `ao_longo`: o eixo da peça."""
    a = ao_longo - float(ao_longo @ d) * d
    a = a / np.linalg.norm(a)
    a, b = (np.cross(d, a), a) if ø.atravessado else (a, np.cross(d, a))
    return np.array(cd.oblongo(0.0, 0.0, float(ø), ø.comprimento, 0.0)) * 1000.0 @ np.stack([a, b])


def _na_face(f: np.ndarray, p: np.ndarray, R: np.ndarray) -> bool:
    x, y = (f - p) @ R[:, 0], (f - p) @ R[:, 1]
    x1, y1 = np.roll(x, -1), np.roll(y, -1)
    c = (y > 0) != (y1 > 0)
    return bool(np.count_nonzero(x[c] - y[c] * (x1[c] - x[c]) / (y1[c] - y[c]) > 0) % 2)
