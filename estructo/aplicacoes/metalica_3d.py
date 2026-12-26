"""MET.22f: os perfis cortados, as chapas, os parafusos e os chumbadores das pranchas no 3D da tela, com o nome do detalhe típico de cada nó.

As peças são as de `metalica_cena.montar`, as mesmas das perspectivas. Cada uma leva o id do elemento a que pertence: escolher, ocultar ou
isolar a viga vale para as chapas e os parafusos dela. O que o modelo já guarda como peça (chapas, parafusos e conjuntos lançados ou das
macros de ligação) já está no 3D e não se repete aqui. O bloco nominal das bases fica de fora: a fundação é a do modelo."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np

from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_vistas as mv
from estructo.geometria import vista_de_solidos as vs
from estructo.geometria.pecas_de_aco import TIPO_CHAPA, TIPO_PARAFUSOS
from estructo.geometria.solidos import COR_ACO, SolidoMalha
from estructo.geometria.triangulacao import triangular_tela
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo.layers_modelo import POR_CHAVE

COR_DO_GROUT = (0.74, 0.74, 0.72)
FOLGA = 0.05                              # m: a peça responde pelo sólido do modelo que tem o meio dentro dela, com esta folga
MESMO_CHUMBADOR = 20.0                    # mm
LINHAS_DO_TUBO, LADOS_DA_HASTE = 4, 8


def _rgb(layer: str) -> tuple[float, float, float]:
    cor = POR_CHAVE[layer].cor
    return tuple(int(cor[i:i + 2], 16) / 255.0 for i in (1, 3, 5))


@dataclass(frozen=True)
class PecaExata(SolidoMalha):
    cor_propria: tuple | None = field(default=None, kw_only=True)       # das chapas e dos parafusos, na frente da cor do layer do elemento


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

    def solido(self, ident: str, elemento: str, tipo: str, pavimento: str, ocorrencia: int, cor, propria) -> PecaExata | None:
        if not self.t:
            return None
        v = np.round(np.vstack(self.v) / 1000.0, 6)
        (x0, y0, z0), (x1, y1, z1) = v.min(0).tolist(), v.max(0).tolist()
        return PecaExata(ident, elemento, tipo, pavimento, ocorrencia, ((x0, y0), (x1, y0), (x1, y1), (x0, y1)), (), z0, z1,
                         vertices=tuple(map(tuple, v.tolist())), triangulos=tuple(map(tuple, np.vstack(self.t).tolist())),
                         arestas=tuple(map(tuple, np.vstack(self.a).tolist())) if self.a else (), cor=cor, cor_propria=propria)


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


def montar(obra, prismas) -> Detalhe3D:
    """`obra`: a `metalica_desenho.Obra`; `prismas`: {elemento: [sólidos dele no 3D]}, de onde vêm o pavimento e a ocorrência."""
    cena, f = obra.cena, obra.o.f
    do_modelo = f.do_modelo
    formas = {id(p) for p in do_modelo.pecas} if do_modelo is not None else set()
    pecas = [q for q in cena.pecas if q.forma not in formas and (q.elemento_id in prismas or any(i in prismas for i in q.elementos))]
    parafusos = [b for b in cena.parafusos if not b.do_modelo]
    aco, chapas, miudos = defaultdict(_Malha), defaultdict(_Malha), defaultdict(_Malha)
    por_forma: dict[tuple, list] = {}
    aneis_da_forma: dict[tuple, list] = {}
    onde, cobertos = {}, defaultdict(set)

    def aneis(q: mc.Peca) -> dict[int, np.ndarray]:
        """{corpo: contornos dos furos}, contados uma vez por forma nos eixos da peça."""
        chave = (q.forma, len(q.corpos))
        if q.forma is None or chave not in aneis_da_forma:
            ordem = {id(c): k for k, c in enumerate(q.corpos)}
            aneis_da_forma[chave] = [(ordem[id(c)], (x - q.T) @ q.R) for c, x in mc.aneis_dos_furos(q)]
        return {k: x @ q.R.T + q.T for k, x in aneis_da_forma[chave]}

    def triangulos(q: mc.Peca) -> list:
        chave = (q.forma, len(q.corpos))
        if q.forma is None:
            return [_triangulos(c) for c in q.corpos]
        if chave not in por_forma:
            por_forma[chave] = [_triangulos(c) for c in q.corpos]
        return por_forma[chave]

    # ficam com o perfil do modelo: o pilar de vários pavimentos, para cada lance aparecer com o pavimento dele, e o elemento com algum trecho
    # num conjunto do modelo, que já está cortado
    inteiros = {i for i, ps in prismas.items() if ps[0].tipo == "Pilar" and len({p.pavimento_id for p in ps}) > 1}
    inteiros |= {i for q in cena.pecas if q.forma in formas for i in (q.elemento_id, *q.elementos)}
    for q in pecas:
        ts = triangulos(q)
        # da tesoura, só os corpos das barras: as chapas de nó dela são lançadas no modelo
        donos = q.donos if q.elementos else [q.elemento_id] * len(q.corpos)
        furos = aneis(q)
        for k, (c, t, dono) in enumerate(zip(q.corpos, ts, donos)):
            if dono not in prismas:
                continue
            lugar = _lugar(prismas[dono], (c.caixa[0] + c.caixa[1]) / 2000.0)
            onde.setdefault(id(q), (dono, *lugar))
            perfil = c.tipo == pd.PERFIL
            if perfil:
                cobertos[dono].update(p.id for p in prismas[dono] if _passa(p, c.caixa))
                for i in q.outros:                             # a peça curva é o corpo de todas as barras dela
                    cobertos[i].update(p.id for p in prismas.get(i, ()))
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
        return onde.get(id(pilares[k])) or (dono, *_lugar(prismas[dono], pes[k] / 1000.0))       # o de um conjunto do modelo não está em `onde`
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
        for (dono, pavimento, ocorrencia), malha in grupo.items():
            s = malha.solido(f"{dono}:{pavimento}:{ocorrencia}:{nome}", dono, tipo or prismas[dono][0].tipo, pavimento, ocorrencia, cor, propria)
            if s is not None:
                solidos.append(s)
    trocados = frozenset(i for i, achados in cobertos.items() if i not in inteiros and achados == {p.id for p in prismas[i]})
    # sem todas as ocorrências, o elemento fica como o modelo o desenha
    solidos = [s for s in solidos if not s.id.endswith(":perfil") or s.elemento_id in trocados]
    # o nome do nó acompanha as vigas que chegam nele; o da base, os pilares dela
    rotulos = tuple(Rotulo(x.detalhe, tuple(np.round(x.ponto / 1000.0, 4).tolist()), ids) for x in obra.lugares
                    if (ids := tuple(i for i in x.elementos[0 if x.no is None else 1:] if i in prismas)))
    return Detalhe3D(tuple(solidos), trocados, rotulos)


def _passa(p, caixa) -> bool:
    meio = (np.array(p.caixa[:3]) + p.caixa[3:]) / 2
    return bool((caixa[0] / 1000.0 - FOLGA <= meio).all() and (meio <= caixa[1] / 1000.0 + FOLGA).all())


def _lugar(ps, centro) -> tuple[str, int]:
    """(pavimento, ocorrência) do sólido do modelo mais perto do ponto."""
    if len(ps) == 1:
        return ps[0].pavimento_id, ps[0].ocorrencia

    def longe(p) -> float:
        c = np.array(p.caixa)
        return float(np.linalg.norm(np.maximum(np.maximum(c[:3] - centro, centro - c[3:]), 0)))
    p = min(ps, key=longe)
    return p.pavimento_id, p.ocorrencia
