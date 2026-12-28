"""AS.6h (D-3669): o que ocupa a face de baixo da mesa em que o piso metálico e o guarda-corpo dele se parafusam. Sem Qt.

A barra do requadro ou a viga do pavimento que chega à viga de apoio traz a alma, a chapa e os parafusos da ligação dela para junto da mesa. O parafuso
que atravessa essa mesa precisa de lugar para a porca e para a chave (D-3749).
"""
from __future__ import annotations

import copy
import math
import re

import numpy as np

PORCA = 0.92                     # diâmetros do parafuso, do eixo ao canto da porca ou da cabeça
CABECA = 0.63                    # idem, a altura da cabeça
ALCANCE = 0.060                  # m embaixo da mesa: a ponta do parafuso e a chave
NA_MESA = 0.012                  # m, da face de cima ao fim do recorte que tira a mesa de cima
MEIA_ALTURA = 0.60               # m, do eixo do perfil à face de cima dele, no máximo
DO_OUTRO_LADO = 0.03             # m do eixo: o parafuso que atravessa a alma da própria viga aparece dos dois lados dela
DESCE = 0.12                     # m, da face de cima da viga à fila de parafusos de uma ligação que ainda conta
JUNTO = 0.05                     # m além da mesa em que a ponta da barra ainda chega à viga
DEITADA = 0.17                   # seno: a barra que corre quase paralela à viga não chega nela


class Embaixo:
    """As vigas, as chapas e os parafusos junto do plano `z` da face de cima das vigas. `area`: (x0, y0, x1, y1) do piso em planta. `ligacoes`: de
    onde vêm os cortes e os recortes das pontas dos perfis."""

    def __init__(self, vigas, chapas, grupos, z: float, area, ligacoes=()) -> None:
        self.vigas, self.z, self._feitas = [v for v in vigas if -0.003 <= z - v.topo < ALCANCE], z, {}
        lo, hi = np.array(area[:2]) - 0.5, np.array(area[2:]) + 0.5
        dentro = lambda p: lo[0] <= p[0] <= hi[0] and lo[1] <= p[1] <= hi[1]
        self.chapas = []                                     # os cantos no espaço
        for c in chapas:
            if dentro(c.origem) and abs(c.origem[2] - z) < 1.5:
                meia = np.asarray(c.normal, float) * c.espessura / 2000.0
                q = np.array([c.ponto(*p) for p in c.contorno], float)
                q = np.vstack([q - meia, q + meia])
                if q[:, 2].max() > z - ALCANCE and q[:, 2].min() < z - 0.002:
                    self.chapas.append(q)
        self.parafusos = [(np.array(p, float), np.array(g.direcao, float), g.diametro) for g in grupos if abs(g.direcao[2]) < 0.5 and not g.chumbador
                          for p in g.lugares if dentro(p) and 0.0 < z - p[2] < DESCE]
        # de A a B a viga não tem a mesa de cima
        self.sem_mesa = [(np.array(a[:2], float), np.array(b[:2], float)) for x in ligacoes
                         for a, b in (*((a, b) for _i, a, b, _n in x.cortes if 0.0 < z - a[2] < MEIA_ALTURA),
                                      *((a, b) for _i, a, b, _v0, v1, *_raio in x.recortes if a[2] < z and abs(a[2] + v1 - z) < NA_MESA)) if dentro(a)]

    def faixas(self, a, d, n, meia: float, fora: float, diametro: str) -> list[tuple[float, float]]:
        """[(de, até)] em metros a partir de `a`, ao longo da viga de eixo (a, d) e meia mesa `meia`, em que o parafuso a `fora` m do eixo, para o lado de
        `n`, não entra."""
        chave = (*np.round((*a[:2], *d[:2], *n[:2], meia, fora), 5), diametro)
        if chave not in self._feitas:
            self._feitas[chave] = self._achar(np.array(a[:2], float), np.array(d[:2], float), np.array(n[:2], float), meia, fora, diametro)
        return self._feitas[chave]

    def _achar(self, a, d, n, meia: float, fora: float, diametro: str) -> list[tuple[float, float]]:
        from shapely.geometry import MultiPoint, box

        from estructo.aco.conferencia_modelo import raio_da_chave
        from estructo.aco.fabricacao import PARAFUSOS
        from estructo.aco.ligacoes import borda_minima
        db = PARAFUSOS[diametro][0]
        gira, porca = raio_da_chave(db) / 1000.0, PORCA * db / 1000.0
        faces, saida = [], []                                # o que cada peça ocupa ao longo da viga; e já com a folga
        for v in self.vigas:
            (s0, y0), (s1, y1) = (((p - a) @ d, (p - a) @ n) for p in (np.array(v.a, float), np.array(v.b, float)))
            if y0 > y1:
                (s0, y0), (s1, y1) = (s1, y1), (s0, y0)
            L = math.hypot(s1 - s0, y1 - y0)
            if not -JUNTO <= y0 <= meia + JUNTO or L < 1e-6 or y1 - y0 < max(DEITADA * L, meia):
                continue
            seno = (y1 - y0) / L
            m = _meia_embaixo(v, self.z)
            s = s0 + (s1 - s0) * (fora - y0) / (y1 - y0)
            faces.append((s - m / seno, s + m / seno))
            saida.append((s - (m + gira) / seno, s + (m + gira) / seno))
        for q in self.chapas:
            xy = q[:, :2] - a
            y = xy @ n
            if y.max() < fora - gira or y.min() > fora + gira:
                continue
            corte = MultiPoint(np.column_stack([xy @ d, y])).convex_hull.intersection(box(-1e4, fora - gira, 1e4, fora + gira))
            if not corte.is_empty:
                faces.append((corte.bounds[0], corte.bounds[2]))
                saida.append((corte.bounds[0] - gira, corte.bounds[2] + gira))
        blocos: list[list[float]] = []                       # a alma com a chapa encostada nela
        for m0, m1 in sorted(faces):
            if blocos and m0 <= blocos[-1][1] + 1e-3:
                blocos[-1][1] = max(blocos[-1][1], m1)
            else:
                blocos.append([m0, m1])
        for p, rumo, qual in self.parafusos:
            s, y, sentido = float((p[:2] - a) @ d), float((p[:2] - a) @ n), float(rumo[:2] @ d)
            dp, _furo, fim = PARAFUSOS[qual]
            da_alma = abs(sentido) < 0.5
            if not (-DO_OUTRO_LADO if da_alma else -0.005) <= y <= meia + 0.15:
                continue
            if da_alma:                                      # atravessa a alma da própria viga, como o da cantoneira
                if y < fora + porca:
                    r = PORCA * dp / 1000.0 + porca
                    saida.append((s - r, s + r))
                continue
            cabeca = CABECA * dp / 1000.0                    # a cabeça de um lado, a arruela e a porca do outro
            antes, depois = (cabeca, fim / 1000.0) if sentido > 0 else (fim / 1000.0, cabeca)
            m0, m1 = next(((x, z) for x, z in blocos if x - 2e-3 <= s <= z + 2e-3), (s, s))
            saida.append((m0 - antes - porca, m1 + depois + porca))
        borda = borda_minima(db) / 1000.0
        for p, q in self.sem_mesa:                           # a ponta da própria viga, cortada ou com a mesa recortada
            (s0, y0), (s1, y1) = (((x - a) @ d, (x - a) @ n) for x in (p, q))
            if max(abs(y0), abs(y1)) <= meia and abs(y1 - y0) <= 0.1 * abs(s1 - s0):
                saida.append((min(s0, s1) - borda, max(s0, s1) + borda))
        saida.sort()
        juntas: list[list[float]] = []
        for m0, m1 in saida:
            if juntas and m0 <= juntas[-1][1]:
                juntas[-1][1] = max(juntas[-1][1], m1)
            else:
                juntas.append([m0, m1])
        return [(float(x), float(y)) for x, y in juntas]


def _meia_embaixo(v, z: float) -> float:
    """m do eixo da viga ao que ela ocupa embaixo da mesa em `z`: meia alma no I que encosta nela por cima, a meia largura nos outros."""
    from estructo.modelo.perfis_metalicos import perfil
    p = perfil(v.perfil) if v.perfil else None
    return p.tw / 2000.0 if p is not None and p.forma == "I" and z - v.topo < 0.005 else v.meia


def do_piso(s, edificio, sem=(), mais=None) -> Embaixo:
    """O que há embaixo do piso resolvido `s`. `sem`: os ids que não contam, os da macro que se refaz; `mais`: o `Feito` dela."""
    from estructo.modelo import requadro_piso
    pontos = np.array([s.ponto(x, y)[:2] for x in (0.0, s.S) for y in (0.0, s.T)])
    chapas = [c for c in edificio.chapas_metalicas if c.id not in sem]
    grupos = [g for g in edificio.parafusos_metalicos if g.id not in sem]
    if mais is not None:
        chapas, grupos = [*chapas, *mais.chapas.values()], [*grupos, *mais.parafusos.values()]
    vigas = [*s.todas, *(requadro_piso.viga(s, b) for b in s.requadro)]
    return Embaixo(vigas, chapas, grupos, float(s.O[2]), (*pontos.min(axis=0), *pontos.max(axis=0)),
                   edificio.ligacoes_metalicas)


def sem_as(de: float, ate: float, faixas) -> list[tuple[float, float]]:
    """O que sobra de `de` a `ate` fora das `faixas`, que vêm em ordem e sem se cobrir."""
    saida = []
    for m0, m1 in faixas:
        if m1 <= de:
            continue
        if m0 >= ate:
            break
        if m0 >= de:
            saida.append((de, m0))
        de = m1
    if de <= ate:
        saida.append((de, ate))
    return saida


# --- a ligação e a viga lançadas depois ----------------------------------------------------------------------------------------------------
PERTO_DO_PARAFUSO = 0.08         # m em planta
E_NERVURA = re.compile(r"PL\d+\.\d+N\d+")


def _das_ligacoes(novas, agora):
    """Se a macro tem um parafuso, através da mesa, junto do que estas ligações põem ou cortam; None quando elas não põem nada."""
    dela = {i for x in novas for i in x.criadas.values()}
    pontos = [np.array(c.ponto(*p)) for c in agora.chapas_metalicas if c.id in dela for p in c.contorno]
    pontos += [np.array(p) for g in agora.parafusos_metalicos if g.id in dela for p in g.lugares]
    pontos += [np.array(p) for x in novas for _i, a, b, *_v in (*x.cortes, *x.recortes) for p in (a, b)]
    if not pontos:
        return None
    from scipy.spatial import cKDTree
    pontos = np.array(pontos)
    arvore = cKDTree(pontos[:, :2])

    def perto(_c, meus, _nervuras) -> bool:
        return bool(meus) and any(-0.02 < p[2] - pontos[k][2] < DESCE + 0.10 for (p, _d), ks in zip(meus, arvore.query_ball_point([q[:2] for q, _d in meus], PERTO_DO_PARAFUSO)) for k in ks)
    return perto


def _das_vigas(edificio, agora, ids):
    """Se uma das vigas ou barras `ids`, criadas ou mudadas, passa a ocupar o lugar de uma nervura do piso ou a ficar embaixo de um parafuso dele, ou se a apagada ou
    tirada do lugar, ou a que ficou de mesa mais estreita, era onde uma nervura parava ou um parafuso se prendia (D-4432); None quando nenhuma está em nível."""
    from shapely.geometry import LineString, Point

    from estructo.aco.conferencia_modelo import raio_da_chave
    from estructo.aco.fabricacao import PARAFUSOS
    from estructo.modelo.macros_piso import DA_MESA, NIVEL, vigas
    antes = {(v.id, v.ocorrencia, v.a, v.b): v for v in vigas(_so_estas(edificio, ids))}
    depois = {(v.id, v.ocorrencia, v.a, v.b): v for v in vigas(_so_estas(agora, ids))}
    novas = [v for k, v in depois.items() if antes.get(k) != v]
    idas = [(LineString([v.a, v.b]), v) for k, v in antes.items() if k not in depois or abs(depois[k].topo - v.topo) > NIVEL or depois[k].meia < v.meia - 1e-4]
    if not (novas or idas):
        return None
    ja = [(LineString([v.a, v.b]), v.topo) for v in antes.values()]
    eixos = [(LineString([v.a, v.b]), v) for v in novas]
    em_planta = [(e.buffer(v.meia + DA_MESA / 2, cap_style=2), v) for e, v in eixos]

    def esbarra(c, meus, nervuras) -> bool:
        proprias = set(c.barras.values())
        if any(v.id not in proprias and (any(abs(z1 - v.topo) < 2 * NIVEL and e.distance(Point(q)) < v.meia + DA_MESA + 0.005 for linha, _z0, z1 in nervuras for q in linha.coords)
                                         or any(-0.003 < p[2] - v.topo < ALCANCE and e.distance(Point(p[:2])) < v.meia for p, _d in meus)) for e, v in idas):
            return True
        for linha, z0, z1 in nervuras:
            if any(v.id not in proprias and z0 - 0.005 < v.topo <= z1 + NIVEL and q.intersects(linha) for q, v in em_planta):
                return True
        # o apoio que só muda de perfil já estava embaixo dos parafusos dele
        return any(v.id not in proprias and -0.003 < p[2] - v.topo < ALCANCE + 0.10 and e.distance(Point(p[:2])) < _meia_embaixo(v, v.topo) + raio_da_chave(PARAFUSOS[d][0]) / 1000
                   and not any(abs(t - v.topo) < ALCANCE and x.distance(Point(p[:2])) < v.meia for x, t in ja) for p, d in meus for e, v in eixos)
    return esbarra


def _so_estas(edificio, ids):
    """O edifício só com estas vigas e barras."""
    novo = copy.copy(edificio)
    novo.barras_metalicas = [b for b in edificio.barras_metalicas if b.id in ids]
    novo.pavimentos = []
    for pav in edificio.pavimentos:
        p = copy.copy(pav)
        p.vigas = [v for v in pav.vigas if v.id in ids]
        novo.pavimentos.append(p)
    return novo


def acompanhar_ligacoes(edificio, dif):
    """A diferença com o piso e o guarda-corpo refeitos quando a ligação que ela cria ou muda põe uma chapa ou um parafuso junto dos deles, ou a viga que ela
    cria ou muda encontra uma nervura ou um parafuso do piso."""
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import comandos as cm
    from estructo.modelo import conjuntos_metalicos as cj
    mudam = [(e, x) for e in (*dif.criados, *dif.alterados) if (x := e.depois or e.objeto) is not None]
    novas = [x for e, x in mudam if e.tipo == "LigacaoMetalica"]
    perfis = {x.id for e, x in (*mudam, *((e, e.antes or e.objeto) for e in dif.apagados)) if e.tipo == "Viga" or e.tipo == "BarraMetalica" and x.funcao not in bm.FORA_DO_PORTICO}
    if not (novas or perfis) or not any(c.tipo == cj.PISO for c in edificio.conjuntos_metalicos):
        return dif
    from estructo.modelo.guarda_corpo_no_piso import acompanhar, como_fica
    agora = como_fica(edificio, dif)
    testes = [t for t in (_das_ligacoes(novas, agora) if novas else None, _das_vigas(edificio, agora, perfis) if perfis else None) if t]
    if not testes:
        return dif
    from estructo.modelo.edicoes_no_piso import Recado, com_os_avisos
    recado = Recado(edificio, levadas={e.id for e in dif.alterados if e.tipo == "BarraMetalica" and e.antes.inicio[2] != e.depois.inicio[2]})
    do_comando, refeitos = {e.id for e in (*dif.criados, *dif.alterados, *dif.apagados) if e.tipo == "ConjuntoMetalico"}, set()
    podem = [x for x in agora.conjuntos_metalicos if x.id not in do_comando and (x.tipo == cj.PISO or x.tipo == cj.GUARDA_CORPO and cj.no_piso(x, agora.conjuntos_metalicos))]
    grupos, chapas = {g.id: g for g in agora.parafusos_metalicos}, {q.id: q for q in agora.chapas_metalicas}
    barras = {b.id: b for b in agora.barras_metalicas if b.funcao == bm.NERVURA}

    def pede(c) -> bool:
        meus = [(p, grupos[i].diametro) for i in c.criadas.values() if i in grupos and abs(grupos[i].direcao[2]) > 0.5 for p in grupos[i].lugares]
        return any(t(c, meus, nervuras) for nervuras in (_nervuras(c, chapas, barras),) for t in testes)
    # o guarda-corpo primeiro: o piso se recorta nos montantes dele
    for c in sorted(podem, key=lambda x: x.tipo == cj.PISO):
        if c.id in refeitos or pede(c):
            from estructo.modelo.ligacoes_modelo import _somar
            try:
                mais = cj.lancar_so(como_fica(edificio, dif), c, como_estao=True, recado=recado)
            except cm.ComandoRecusado as erro:               # o que não se refaz mais fica como está; o «Conferir modelo» aponta
                recado.dizer(f"{c.nome} ficou como estava: {str(erro).rstrip('.')}.")
                continue
            refeitos |= {c.id, *(c.base if c.tipo == cj.GUARDA_CORPO else ())}
            dif = cm.Diferenca(dif.descricao, dif.edificio_id, *_somar(edificio, dif, mais.criados, mais.alterados, mais.apagados))
    if refeitos:
        dif = acompanhar(edificio, dif, tolera=True, como_estao=True, recado=recado)
    return com_os_avisos(edificio, dif, recado)


def _nervuras(c, chapas: dict, barras: dict) -> list[tuple]:
    """[(linha em planta, cota de baixo, cota de cima)] das nervuras da macro."""
    from shapely.geometry import LineString

    from estructo.modelo.perfis_metalicos import perfil
    saida = []
    for k, i in c.criadas.items():
        if i in chapas and E_NERVURA.fullmatch(k):
            p = np.array([chapas[i].ponto(*q) for q in chapas[i].contorno])
            de, ate = p[np.argmin(p @ chapas[i].u)], p[np.argmax(p @ chapas[i].u)]
            saida.append((LineString([de[:2], ate[:2]]), p[:, 2].min(), p[:, 2].max()))
    for i in c.barras.values():
        if i in barras:
            b = barras[i]
            meia = perfil(b.perfil).h / 2000
            saida.append((LineString([b.inicio[:2], b.fim[:2]]), b.inicio[2] - meia, b.inicio[2] + meia))
    return saida
