"""MET.22f: os perfis cortados, as chapas, os parafusos e os chumbadores das pranchas no 3D da tela, com o nome do detalhe típico de cada nó.

As peças são as de `metalica_cena.montar`, as mesmas das perspectivas. Cada uma leva o id do elemento a que pertence: escolher, ocultar ou
isolar a viga vale para as chapas e os parafusos dela. O que o modelo já guarda como peça (chapas, parafusos e conjuntos lançados ou das
macros de ligação) já está no 3D e não se repete aqui; as ligações e as chapas de nó típicas, que não estão no modelo, saem aqui. O bloco nominal das bases fica de fora: a fundação é a do modelo."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from functools import lru_cache
from hashlib import blake2b
from weakref import WeakValueDictionary

import numpy as np

from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_vistas as mv
from estructo.geometria import vista_de_solidos as vs
from estructo.geometria.guardados import Guardados
from estructo.geometria.pecas_de_aco import TIPO_CHAPA, TIPO_PARAFUSOS, da_chapa
from estructo.geometria.solidos import COR_ACO, SolidoMalha
from estructo.geometria.solidos_metalicos import das_vigas
from estructo.geometria.triangulacao import triangular_tela
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo.layers_modelo import POR_CHAVE

COR_DO_GROUT = (0.74, 0.74, 0.72)
FOLGA = 0.05                              # m: a peça responde pelo sólido do modelo que tem o meio dentro dela, com esta folga
MESMO_CHUMBADOR = 20.0                    # mm
MESMA_PECA, JUNTO_DA_CABECA = 1.0, 300.0  # mm: do meio de uma chapa ou do eixo de um parafuso ao do lançado, e dali à cabeça dele
PONTA_CORTADA = 0.5                       # m: o mais que as ligações típicas tiram da ponta de um perfil
TIPICA = "tipica:"                        # o começo do id do que não está no modelo
DE_PERFIL = ("Pilar", "Viga", "Barra metálica")          # o tipo dos sólidos do modelo
LINHAS_DO_TUBO, LADOS_DA_HASTE = 4, 8


def _rgb(layer: str) -> tuple[float, float, float]:
    cor = POR_CHAVE[layer].cor
    return tuple(int(cor[i:i + 2], 16) / 255.0 for i in (1, 3, 5))


@dataclass(frozen=True)
class PecaExata(SolidoMalha):
    cor_propria: tuple | None = field(default=None, kw_only=True)       # das chapas e dos parafusos, na frente da cor do layer do elemento
    trecho: str = field(default="", kw_only=True)                      # AS.8c: na viga de vários vãos e no pilar de vários lances, o id do sólido do modelo que faz as vezes deste


@dataclass(frozen=True)
class Rotulo:
    texto: str
    ponto: tuple[float, float, float]                    # m
    elementos: tuple[str, ...]                           # some quando todos estão ocultos


@dataclass(frozen=True)
class Detalhe3D:
    solidos: tuple[PecaExata, ...] = ()
    trocados: frozenset[str] = frozenset()               # os elementos que aparecem pelas peças, no lugar do sólido do modelo
    rotulos: tuple[Rotulo, ...] = ()


_ANEIS = Guardados(1 << 10)                                 # MT.2h
_SOLIDOS: WeakValueDictionary = WeakValueDictionary()       # MT.2h


class _Malha:
    """Os corpos de um grupo num sólido só, em m."""

    def __init__(self) -> None:
        self.v, self.t, self.a, self.n = [], [], [], 0

    def _soma(self, pontos: np.ndarray) -> int:
        inicio = self.n
        self.v.append(pontos)
        self.n += len(pontos)
        return inicio

    def corpo(self, c: vs.Corpo, triangulos: list) -> None:
        for (pontos, ts) in zip(_aneis(c), triangulos):
            self.t.append(ts + self._soma(pontos))
        self.linhas(c.arestas)
        if c.lisas is not None and len(c.lisas[0]):                 # o tubo redondo: quatro linhas ao longo dele
            ao_longo = c.lisas[0]
            self.linhas(ao_longo[::max(1, len(ao_longo) // LINHAS_DO_TUBO)])

    def copia(self, molde, R: np.ndarray, T: np.ndarray) -> None:
        pontos, triangulos, arestas = molde
        i = self._soma(pontos @ R.T + T)
        self.t.append(triangulos + i)
        self.a.append(arestas + i)

    def linhas(self, segmentos) -> None:
        p = np.asarray(segmentos, float).reshape(-1, 3)
        if len(p):
            i = self._soma(p)
            self.a.append(np.arange(i, i + len(p)).reshape(-1, 2))

    def solido(self, ident: str, elemento: str, tipo: str, pavimento: str, ocorrencia: int, cor, propria, trecho: str = "") -> PecaExata | None:
        if not self.t:
            return None
        v, ts = np.round(np.vstack(self.v) / 1000.0, 6), np.vstack(self.t)
        ar = np.vstack(self.a) if self.a else np.zeros((0, 2), int)
        # MT.2h: o que o comando não mudou é o mesmo sólido de antes, enquanto alguma vista o mostra
        chave = (ident, elemento, tipo, pavimento, ocorrencia, cor, propria, trecho, *(blake2b(np.ascontiguousarray(x), digest_size=16).digest() for x in (v, ts, ar)))
        pronto = _SOLIDOS.get(chave)
        if pronto is None:
            pronto = _SOLIDOS[chave] = self._fazer(chave[:8], v, ts, ar)
        return pronto

    @staticmethod
    def _fazer(de, v: np.ndarray, ts: np.ndarray, ar: np.ndarray) -> PecaExata:
        ident, elemento, tipo, pavimento, ocorrencia, cor, propria, trecho = de
        (x0, y0, z0), (x1, y1, z1) = v.min(0).tolist(), v.max(0).tolist()
        return PecaExata(ident, elemento, tipo, pavimento, ocorrencia, ((x0, y0), (x1, y0), (x1, y1), (x0, y1)), (), z0, z1,
                         vertices=tuple(map(tuple, v.tolist())), triangulos=tuple(map(tuple, ts.tolist())),
                         arestas=tuple(map(tuple, ar.tolist())), cor=cor, cor_propria=propria, trecho=trecho)


def _aneis(c: vs.Corpo) -> list[np.ndarray]:
    return [np.vstack([f, *c.vazios[k]]) if k in c.vazios else f for k, f in enumerate(c.faces)]


def _triangulos(c: vs.Corpo) -> list[np.ndarray]:
    """Os de cada face, com índices em `_aneis`."""
    saida = [np.zeros((0, 3), int)] * len(c.faces)
    por_lados = defaultdict(list)
    for k, f in enumerate(c.faces):
        if len(f) > 2 and k not in c.vazios:
            por_lados[len(f)].append(k)
        elif len(f) > 2:
            saida[k] = _no_plano(f, c.vazios[k])
    for n, ks in por_lados.items():
        for k, convexa in zip(ks, _convexas(np.stack([c.faces[k] for k in ks]))):
            saida[k] = _leque(n) if convexa else _no_plano(c.faces[k], ())
    return saida


@lru_cache(maxsize=256)
def _leque(n: int) -> np.ndarray:
    return np.array([(0, i, i + 1) for i in range(1, n - 1)])


def _convexas(faces: np.ndarray) -> np.ndarray:
    """De cada uma das m faces de n lados (m, n, 3): os giros de um lado para o outro são todos no sentido da normal."""
    lados = np.roll(faces, -1, 1) - faces
    giros = vs.cruz(lados, np.roll(lados, -1, 1))
    normais = vs.cruz(faces - faces[:, :1], np.roll(faces, -1, 1) - faces[:, :1]).sum(1)
    return (np.einsum("mnk,mk->mn", giros, normais) >= -1e-6 * np.linalg.norm(normais, axis=1)[:, None]).all(1)


def _tubo(lados: int, aneis, linhas=()) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """O molde (pontos, triângulos, arestas) do prisma de raio 1 entre z = 0 e z = 1, com as tampas de `aneis` e as arestas do contorno delas;
    `linhas`: os cantos com aresta ao longo do prisma."""
    a = 2 * np.pi * np.arange(lados) / lados
    pontos = np.array([(np.cos(x), np.sin(x), z) for z in (0.0, 1.0) for x in a])
    k = np.arange(lados)
    seguinte = (k + 1) % lados
    ts = [np.column_stack([k, seguinte, seguinte + lados]), np.column_stack([k, seguinte + lados, k + lados])]
    ts += [_leque(lados) + z * lados if z else _leque(lados)[:, ::-1] for z in aneis]
    arestas = [np.column_stack([k, seguinte]) + z * lados for z in aneis] + [np.array([(q, q + lados) for q in linhas], int).reshape(-1, 2)]
    return pontos, np.vstack(ts), np.vstack(arestas)


def _juntos(*partes) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Um molde só, de [(molde, raio, z0, z1)]."""
    v, t, a, n = [], [], [], 0
    for (pontos, ts, arestas), raio, z0, z1 in partes:
        v.append(pontos * (raio, raio, z1 - z0) + (0.0, 0.0, z0))
        t.append(ts + n)
        a.append(arestas + n)
        n += len(pontos)
    return np.vstack(v), np.vstack(t), np.vstack(a)


def _parafuso(d: float, comprimento: float, pega: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Cabeça e porca sextavadas e a haste, de que só a ponta aparece, com as medidas de `metalica_cena.corpos_do_parafuso`."""
    sextavado, haste = _tubo(6, (0, 1), range(6)), _tubo(LADOS_DA_HASTE, (1,))
    r = mc.SEXTAVADO * d / np.sqrt(3)
    return _juntos((sextavado, r, -mc.CABECA * d, 0.0), (haste, d / 2, 0.0, comprimento), (sextavado, r, pega, pega + mc.PORCA * d))


def _medidas(c: vs.Corpo) -> tuple:
    """As faces de dois corpos iguais, movidos ou girados, dão a mesma tupla."""
    p = np.vstack(c.faces)
    lados = np.linalg.norm(p[1:] - p[:-1], axis=1)
    return (tuple(map(len, c.faces)), tuple(c.vazios), *np.round(lados, 0).astype(int).tolist())


def _no_plano(f: np.ndarray, vazios) -> np.ndarray:
    n = vs.normal(f)
    x = vs.cruz(n, np.eye(3)[int(np.argmin(np.abs(n)))])
    x /= np.linalg.norm(x)
    eixos = np.column_stack([x, vs.cruz(n, x)])
    aneis, indices, inicio = [], [], 0
    for anel in (f, *vazios):
        p, i = (anel - f[0]) @ eixos, np.arange(inicio, inicio + len(anel))
        area = float(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]))
        if area < 0:
            p, i = p[::-1], i[::-1]
        aneis.append(list(map(tuple, p.tolist())))
        indices.append(i)
        inicio += len(anel)
    pontos, ts = triangular_tela(aneis[0], aneis[1:])
    de = np.concatenate(indices)
    if len(pontos) > len(de):                                  # pontos repetidos da região partida em trapézios
        base = np.array(pontos[:len(de)])
        de = np.concatenate([de, [de[int(np.argmin(np.linalg.norm(base - q, axis=1)))] for q in np.array(pontos[len(de):])]])
    return de[np.array(ts, int).reshape(-1, 3)]


class _DoModelo:
    """O que o modelo já guarda como peça, e o que só a fabricação e as pranchas têm: as ligações e as chapas de nó típicas (MET.22b e 28d)."""

    def __init__(self, edificio) -> None:
        self.apoio = {i: x.pecas[0] for x in edificio.ligacoes_metalicas if x.id.startswith(TIPICA) for i in x.criadas.values()}
        self.meios = {False: [], True: [], "cantoneira": []}                       # lançadas, cantoneiras de ligação típicas e cantoneiras lançadas
        for c in edificio.chapas_metalicas:
            meio, tipica = self._meio(np.vstack(da_chapa(c).faces) * 1000), c.id.startswith(TIPICA)
            if c.perfil or not tipica:
                self.meios[tipica].append(meio)
            if c.perfil and not tipica:
                self.meios["cantoneira"].append(meio)
        self.meios = {k: np.array(v, float).reshape(-1, 3) for k, v in self.meios.items()}
        lancados = [(p, g.direcao) for g in edificio.parafusos_metalicos if not g.chumbador and not g.so_furo and not g.id.startswith(TIPICA) for p in g.lugares]
        self.pontos, self.direcoes = (np.array([x[k] for x in lancados], float).reshape(-1, 3) for k in (0, 1))
        self.pontos *= 1000

    @staticmethod
    def _meio(pontos) -> np.ndarray:
        return (pontos.min(0) + pontos.max(0)) / 2

    def _ha(self, c, quais) -> bool:
        return bool((np.abs(self.meios[quais] - (c.caixa[0] + c.caixa[1]) / 2).max(1, initial=0.0) < MESMA_PECA).any())

    def chapa(self, c) -> bool:
        """A chapa ou a cantoneira de ligação lançada, que o 3D já desenha."""
        return self._ha(c, False if c.tipo == pd.CHAPA else "cantoneira")

    def tipica(self, c) -> bool:
        """A cantoneira de ligação típica."""
        return self._ha(c, True)

    def parafuso(self, b) -> bool:
        v = self.pontos - b.p
        return bool(((np.linalg.norm(np.cross(v, b.d), axis=1) < MESMA_PECA) & (np.abs(v @ b.d) < JUNTO_DA_CABECA)
                     & (np.abs(self.direcoes @ b.d) > 0.999)).any())


def montar(obra, prismas) -> Detalhe3D:
    """`obra`: a `metalica_desenho.Obra`; `prismas`: {elemento: [sólidos dele no 3D]}, de onde vêm o pavimento e a ocorrência."""
    cena, f, prismas = obra.cena, obra.o.f, {i: ps for i, ps in prismas.items() if ps}          # sem os de perfil que saiu do catálogo
    vigas = das_vigas(obra.o.edificio)
    prismas.update((i, ps) for i, ps in vigas.items() if ps and i in prismas)
    do_modelo = f.do_modelo
    formas = {id(p) for p in do_modelo.pecas} if do_modelo is not None else set()
    lancado = _DoModelo(obra.o.edificio)
    vaos = {i: vs for i, vs in vigas.items() if len(vs) > 1} | {i: ps for i, ps in prismas.items() if len(ps) > 1 and ps[0].tipo == "Pilar"}
    pecas = [q for q in cena.pecas if q.elemento_id in prismas or lancado.apoio.get(q.elemento_id) in prismas or any(i in prismas for i in q.elementos)]
    parafusos = [b for b in cena.parafusos if not (b.do_modelo and lancado.parafuso(b))]
    mistas = set()                                            # id() das peças em que há alguma coisa lançada: o perfil delas o modelo já corta
    for q in pecas:
        if q.forma in formas and (any(c.tipo == pd.CHAPA and lancado.chapa(c) for c in q.corpos)
                                  or any(c.tipo == pd.PERFIL and not lancado.tipica(c) for c in q.corpos[1:])):
            mistas.add(id(q))
    aco, chapas, miudos = defaultdict(_Malha), defaultdict(_Malha), defaultdict(_Malha)
    por_forma: dict[tuple, list] = {}
    aneis_da_forma: dict[tuple, list] = {}
    onde, cobertos, de_ponta_a_ponta = {}, defaultdict(set), {}

    def aneis(q: mc.Peca) -> dict[int, np.ndarray]:
        """{corpo: contornos dos furos}, contados uma vez por forma nos eixos da peça."""
        chave = (q.forma, len(q.corpos))
        if q.forma is None or chave not in aneis_da_forma:
            ordem = {id(c): k for k, c in enumerate(q.corpos)}

            def contar() -> list:
                return [(ordem[id(c)], (x - q.T) @ q.R) for c, x in mc.aneis_dos_furos(q)]
            moldes = mc.moldes([q])                              # MT.2h: os furos de uma peça com molde vêm da mesma `forma`
            aneis_da_forma[chave] = contar() if moldes is None else _ANEIS((q.R.tobytes(), q.T.tobytes(), *map(id, moldes)), contar, moldes)
        return {k: x @ q.R.T + q.T for k, x in aneis_da_forma[chave]}

    def triangulos(q: mc.Peca) -> list:
        chave = (q.forma, len(q.corpos))
        if q.forma is None:
            return [c.da_geometria("_triangulos", _triangulos) for c in q.corpos]
        if chave not in por_forma:
            por_forma[chave] = [c.da_geometria("_triangulos", _triangulos) for c in q.corpos]
        return por_forma[chave]

    # ficam com o perfil do modelo: o pilar de vários pavimentos, para cada lance aparecer com o pavimento dele, e o elemento com algum trecho
    # num conjunto do modelo, que já está cortado
    inteiros = {i for i, ps in prismas.items() if ps[0].tipo == "Pilar" and len({p.pavimento_id for p in ps}) > 1}
    for q in pecas:
        ts = triangulos(q)
        # na tesoura, cada barra tem o corpo dela, e as chapas de nó típicas são do banzo
        donos = q.donos if q.elementos else [q.elemento_id if q.elemento_id in prismas else lancado.apoio.get(q.elemento_id)] * len(q.corpos)
        furos = aneis(q)
        # AS.2m: na peça de vários perfis lida do IFC, cada perfil é o da barra que está nele
        dela = {i: prismas[i] for i in (q.elemento_id, *q.outros) if i in prismas} if q.outros and sum(c.tipo == pd.PERFIL for c in q.corpos) > 1 else {}
        for k, (c, t, dono) in enumerate(zip(q.corpos, ts, donos)):
            if (k or c.tipo == pd.CHAPA) and lancado.chapa(c):
                continue
            if c.tipo == pd.PERFIL and k and id(q) in mistas and not lancado.tipica(c):
                dono = _dono_do_perfil(prismas, c)                                   # a viga soldada de fábrica na peça principal do conjunto
            if dela and c.tipo == pd.PERFIL:
                dono = _a_mais_perto(dela, c)
            if dono not in prismas:
                continue
            lugar = _lugar(prismas[dono], (c.caixa[0] + c.caixa[1]) / 2000.0, vaos.get(dono, ()))
            onde.setdefault(id(q), (dono, *lugar))
            perfil = c.tipo == pd.PERFIL and not (k and lancado.tipica(c))          # a cantoneira de ligação vai com as chapas
            if perfil:
                cobertos[dono].update(p.id for p in prismas[dono] if _passa(p, c.caixa))
                for i in (i for i in q.outros if i in prismas):          # a peça curva é o corpo de todas as barras dela; a soldada cobre todas
                    cobertos[i].update(p.id for p in prismas[i])
                lo, hi = de_ponta_a_ponta.get(dono, c.caixa)
                de_ponta_a_ponta[dono] = np.minimum(lo, c.caixa[0]), np.maximum(hi, c.caixa[1])
                if dono in inteiros:
                    continue
            malha = (aco if perfil else chapas)[(dono, *lugar)]
            malha.corpo(c, t)
            if k in furos:
                malha.linhas(furos[k])
    moldes: dict[tuple, tuple] = {}
    pegas: dict[tuple, float] = {}
    for b in parafusos:
        dono = next((onde[id(p)] for p in b.pecas if p.elemento != pd.PILAR and id(p) in onde), None) or \
            next((onde[id(p)] for p in b.pecas if id(p) in onde), None)
        if dono is not None:
            mesmo = (*sorted(map(id, b.pecas)), b.nome, b.comprimento, *np.round(b.d, 2).tolist(), round(float(b.p @ b.d)))
            if mesmo not in pegas:                             # da mesma face, prendendo as mesmas peças
                pegas[mesmo] = round(mv.pega(b), 1)
            chave = (b.ø, b.mm, pegas[mesmo])
            if chave not in moldes:
                moldes[chave] = _parafuso(*chave)
            miudos[dono].copia(moldes[chave], mc.eixos(b.d, b.lado), b.p)
    grouts = defaultdict(_Malha)
    pilares = [q for q in cena.pecas if q.elemento == pd.PILAR and q.elemento_id in prismas]
    pes = np.array([q.ponto(q.s0) for q in pilares]).reshape(-1, 3)

    def do_pilar(ponto) -> tuple:
        k = int(np.argmin(((pes[:, :2] - ponto[:2]) ** 2).sum(1)))
        dono = pilares[k].elemento_id
        return onde.get(id(pilares[k])) or (dono, *_lugar(prismas[dono], pes[k] / 1000.0, vaos.get(dono, ())))       # o de um conjunto do modelo não está em `onde`
    lancados = np.array([p[:2] for g in obra.o.edificio.parafusos_metalicos if g.chumbador for p in g.lugares], float).reshape(-1, 2) * 1000

    def ja_no_modelo(baixo, alto) -> bool:
        return bool(((lancados > np.asarray(baixo)[:2] - MESMO_CHUMBADOR) & (lancados < np.asarray(alto)[:2] + MESMO_CHUMBADOR)).all(1).any())
    if pilares:
        reto = _tubo(LADOS_DA_HASTE, (0, 1))
        for x in cena.chumbadores:
            if ja_no_modelo(x.eixo[0], x.eixo[0]):
                continue
            malha = miudos[do_pilar(x.eixo[0])]
            trechos = [(a, b - a, float(np.linalg.norm(b - a))) for a, b in zip(x.eixo, x.eixo[1:])]
            for k, (a, v, n) in enumerate(trechos):
                if n > 0.1:
                    pontas = _tubo(LADOS_DA_HASTE, (0,) if k == 0 else (1,)) if 0 in (k, len(trechos) - 1 - k) else None
                    pontos, ts, arestas = pontas if pontas and len(trechos) > 1 else reto
                    malha.copia((pontos * (x.d / 2, x.d / 2, n), ts, arestas if pontas or len(trechos) == 1 else arestas[:0]), mc.eixos(v / n), a)
        iguais: dict[tuple, list] = {}
        for destino, corpos in ((miudos, cena.porcas), (chapas, cena.arruelas), (grouts, cena.grouts)):
            for c in corpos:
                if ja_no_modelo(*c.caixa):
                    continue
                chave = _medidas(c)
                if chave not in iguais:
                    iguais[chave] = _triangulos(c)
                destino[do_pilar((c.caixa[0] + c.caixa[1]) / 2)].corpo(c, iguais[chave])
    chapa, parafuso = _rgb("chapas"), _rgb("parafusos")
    solidos = []
    for grupo, nome, tipo, cor, propria in ((aco, "perfil", None, COR_ACO, None), (chapas, "chapas", TIPO_CHAPA, chapa, chapa),
                                            (miudos, "parafusos", TIPO_PARAFUSOS, parafuso, parafuso),
                                            (grouts, "grout", TIPO_CHAPA, COR_DO_GROUT, COR_DO_GROUT)):
        for (dono, pavimento, ocorrencia, trecho), malha in grupo.items():
            s = malha.solido(f"{trecho or f'{dono}:{pavimento}:{ocorrencia}'}:{nome}", dono, tipo or prismas[dono][0].tipo, pavimento, ocorrencia, cor, propria, trecho)
            if s is not None:
                solidos.append(s)
    trocados = frozenset(i for i, achados in cobertos.items() if i not in inteiros and (
        achados == {p.id for p in prismas[i]} or len(prismas[i]) == 1 and _passa(prismas[i][0], de_ponta_a_ponta[i])))       # o tubo partido na chapa do X
    # sem todas as ocorrências, o elemento fica como o modelo o desenha
    solidos = [s for s in solidos if not s.id.endswith(":perfil") or s.elemento_id in trocados]
    # o nome do nó acompanha as vigas que chegam nele; o da base, os pilares dela
    rotulos = tuple(Rotulo(x.detalhe, tuple(np.round(x.ponto / 1000.0, 4).tolist()), ids) for x in obra.lugares
                    if (ids := tuple(dict.fromkeys(i for i in x.elementos[0 if x.no is None else 1:] if i in prismas))))
    return Detalhe3D(tuple(solidos), trocados, rotulos)


def _passa(p, caixa) -> bool:
    meio = (np.array(p.caixa[:3]) + p.caixa[3:]) / 2
    return bool((caixa[0] / 1000.0 - FOLGA <= meio).all() and (meio <= caixa[1] / 1000.0 + FOLGA).all())


def _dono_do_perfil(prismas, c) -> str | None:
    """O elemento de que é um perfil do conjunto que não é a peça principal: o do sólido do modelo com a caixa mais parecida."""
    caixa = np.concatenate(c.caixa) / 1000.0
    perto = [(float(np.abs(np.array(p.caixa) - caixa).max()), i) for i, ps in prismas.items() for p in ps if p.tipo in DE_PERFIL and _passa(p, c.caixa)]
    longe, dono = min(perto, default=(1.0, None))
    return dono if longe < PONTA_CORTADA else None


def _a_mais_perto(prismas, c) -> str:
    """O elemento com a caixa mais parecida com a do corpo."""
    caixa = np.concatenate(c.caixa) / 1000.0
    return min((float(np.abs(np.array(p.caixa) - caixa).max()), i) for i, ps in prismas.items() for p in ps)[1]


def _lugar(ps, centro, vaos=()) -> tuple[str, int, str]:
    """(pavimento, ocorrência, vão) do sólido do modelo mais perto do ponto. `vaos`: os sólidos da viga, de apoio a apoio, ou os lances do pilar, se há mais de um."""
    if len(ps) == 1 and not vaos:
        return ps[0].pavimento_id, ps[0].ocorrencia, ""

    def longe(p) -> float:
        c = np.array(p.caixa)
        return float(np.linalg.norm(np.maximum(np.maximum(c[:3] - centro, centro - c[3:]), 0)))
    p = min(vaos or ps, key=longe)
    return p.pavimento_id, p.ocorrencia, p.id if vaos else ""
