"""As somas do γz (`desaprumo.gama_z`) em vetores, para o pórtico grande (PG.60, 24/12/2026).

A 2ª ordem global da OBRA-7 percorria em Python, a cada combinação e a cada caso do FAVt, as 770 mil cargas do pórtico
e os 3 pontos de Gauss de cada uma. Aqui as cargas viram matrizes uma vez, cada ponto (barra, x) tem os deslocamentos
de cada caso feitos uma vez, e cada combinação só soma.

Mesma conta, na mesma ordem: resultado igual bit a bit (`tests/test_gama_z_em_vetores_pg60.py`). As somas ao longo das
cargas são sequenciais (`np.add.accumulate`, não o `np.sum`, que soma aos pares); a soma dos três termos da rotação aos
eixos globais é a do `sum()` do Python, que só compensa o `float` exato (`_soma`); as potências de x/L, pelo `**` do Python."""
from __future__ import annotations

import functools
import gc
import math

import numpy as np

from estructo.analitico import combinacoes as cm

MINIMO = 20000            # cargas nas barras a partir das quais compensa montar as matrizes
GAUSS = ((-math.sqrt(3 / 5), 5 / 9), (0.0, 8 / 9), (math.sqrt(3 / 5), 5 / 9))


def _sem_coletor(f):
    """PG.71: o coletor de ciclos parado durante `f`. As listas por barra criam milhões de tuplas, e cada passada completa
    dele percorria o pórtico inteiro (um quarto do tempo na OBRA-7). Nada aqui forma ciclo."""
    @functools.wraps(f)
    def g(*a):
        ligado = gc.isenabled()
        gc.disable()
        try:
            return f(*a)
        finally:
            if ligado:
                gc.enable()
    return g


def _em_fila(parcelas) -> float:
    """0,0 + p0 + p1 + …, na ordem (o «+=» de um laço)."""
    return float(np.add.accumulate(np.concatenate(([0.0], parcelas)))[-1])


def _somar_em(total: float, parcelas) -> float:
    return float(np.add.accumulate(np.concatenate(([total], parcelas)))[-1])


def _tipo(resultados, cu):
    """O tipo dos números dos deslocamentos dos casos: `float`, `numpy.float64` ou None (misturado, outro tipo)."""
    tipos = {type(next(iter(m.values()))[0]) for caso, _f in cu.parcelas
             for m in (resultados[caso].locais, resultados[caso].deslocamentos) if m}
    return tipos.pop() if len(tipos) == 1 and tipos <= {float, np.float64} else None


def _soma(termos, tipo):
    """O `sum(termos)` do Python: compensado com `float`, soma simples (0 + a + b + …) com `numpy.float64`."""
    if tipo is float:
        return cm._soma_python(termos)
    s = 0.0 + termos[0]
    for t in termos[1:]:
        s = s + t
    return s


class _Pontos:
    """Os pontos de Gauss e as parcelas do ΔM de um conjunto de casos (os cortes dos trechos dependem dos casos que a
    combinação tem): por parcela, a carga dela, a meia largura e a posição dos 3 pontos na fila de todos."""

    def __init__(self, carga, meia, ponto, barras_com_ponto):
        self.carga, self.meia, self.ponto, self.barras = carga, meia, ponto, barras_com_ponto


class CargasDoGamaZ:
    """As cargas, os pontos e os deslocamentos por caso de um snapshot. Vale enquanto quem chama o segurar
    (`combinacoes.guardado_no_bloco`): nada fica no snapshot."""

    def __init__(self, snap):
        from estructo.analitico import desaprumo as dp
        self.snap = snap
        self.serve = True
        barras, pontas = dp._geometria_gz(snap)
        offs = snap.__dict__["_offsets_gz"]
        self.nomes = list(barras)
        posicao = {b: i for i, b in enumerate(self.nomes)}
        self.casos = {}
        vistos = [x for x in snap.cargas if x.barra_id in posicao]
        conc = [x for x in snap.cargas_concentradas if x.barra_id in posicao]
        valores = [x.q for x in vistos] + [x.forca for x in conc]
        if not cm._so_floats(v for q in valores for v in q):
            self.serve = False                      # o laço em Python decide (Decimal, numpy…)
            return
        n, m = len(vistos), len(conc)
        self.n = n
        self.caso = np.array([self.casos.setdefault(x.caso, len(self.casos)) for x in (*vistos, *conc)], dtype=np.int64)
        self.barra = np.array([posicao[x.barra_id] for x in (*vistos, *conc)], dtype=np.int64)
        self.q = np.array(valores, dtype=np.float64).reshape(-1, 3)
        # PG.71: o momento das concentradas, para os deslocamentos do caso em matrizes; None = barra a barra
        mom = [x.momento for x in conc]
        self.momento = (np.array(mom, dtype=np.float64).reshape(-1, 3) if cm._so_floats(v for m in mom for v in m)
                        else None)
        # geometria das barras carregadas: as pontas de `desaprumo._pontas`
        self.pi, self.pj, self.L = {}, {}, None
        L = np.zeros(len(self.nomes))
        zi, zj = np.zeros(len(self.nomes)), np.zeros(len(self.nomes))
        for i in np.unique(self.barra).tolist():
            bid = self.nomes[i]
            r = pontas.get(bid)
            if r is None:
                r = pontas[bid] = dp._pontas(snap, barras[bid], offs)
            (a, _n, _o), (b, _m, _p) = r
            L[i] = math.dist(a, b)
            zi[i], zj[i] = a[2], b[2]
        self.pontas, self.comprimento = pontas, L
        self.L, self.zi, self.zj = L[self.barra], zi[self.barra], zj[self.barra]
        if not (self.L > 0.0).all():
            self.serve = False
            return
        com = np.zeros(n + m, dtype=bool)           # tem trecho (ou é concentrada)
        a, b = np.zeros(n + m), self.L.copy()
        for k, x in enumerate(vistos):
            if x.trecho:
                com[k] = True
                a[k], b[k] = x.trecho
        for k, x in enumerate(conc, n):
            com[k] = True
            a[k] = b[k] = x.posicao
        self.a, self.b, self.com_trecho = a, b, com
        self.comp = np.where(com, b - a, self.L)
        self.comp[n:] = 1.0
        self.z0 = min(snap.no(v.no).z for v in snap.vinculos) if snap.vinculos else min(k.z for k in snap.nos)
        self.empuxos = dp.empuxos(snap, [*self.casos, *(x.caso for x in snap.cargas_nodais)])
        self.pontos: dict = {}                      # {casos: _Pontos}
        self.fila = []                              # [(barras, x)] dos pontos novos de cada conjunto de casos
        self.fila_do_ponto = (np.zeros(0, dtype=np.int64), np.zeros(0))
        self.desl: dict = {}                        # {(id do resultado, fila): (resultado, recusadas, uvw)}
        self.eixos: dict = {}                       # {fila: (dicionário dos eixos, n × 3 × 3)}
        self.eixos_barras: dict = {}                # {fila: (dicionário dos eixos, barras × 3 × 3)}
        self.dados_fila: dict = {}                  # {fila: `_barras_da_fila`}
        self.linhas: dict = {}                      # {fila: (índice das tabelas, linha de cada barra aceita)}
        self.ordem_por_caso = None                  # (cargas em ordem de caso, casos delas)

    # --- pontos de um conjunto de casos -----------------------------------------------------------------------

    def _cortes(self, dentro):
        """(barra, posição) dos cortes das cargas de `dentro`, em ordem e sem repetição."""
        k = np.flatnonzero(dentro & self.com_trecho)
        bs = np.concatenate([self.barra[k], self.barra[k]])
        ts = np.concatenate([self.a[k], self.b[k]])
        ordem = np.lexsort((ts, bs))
        bs, ts = bs[ordem], ts[ordem]
        novo = np.ones(len(bs), dtype=bool)
        novo[1:] = (bs[1:] != bs[:-1]) | (ts[1:] != ts[:-1])
        return bs[novo], ts[novo]

    def _segmentos(self, dentro):
        """(carga, x0, x1) dos trechos entre cortes das cargas distribuídas com parcela vertical, na ordem da soma."""
        k = np.flatnonzero(dentro[:self.n] & (self.q[:self.n, 2] != 0.0))
        lo, hi = np.minimum(self.a[k], self.b[k]), np.maximum(self.a[k], self.b[k])
        cb, ct = self._cortes(dentro)
        ini = np.searchsorted(cb, self.barra[k], side="left")
        fim = np.searchsorted(cb, self.barra[k], side="right")
        quantos = fim - ini
        dono = np.repeat(np.arange(len(k)), quantos)
        cada = np.arange(int(quantos.sum())) - np.repeat(np.cumsum(quantos) - quantos, quantos) + ini[dono]
        t = ct[cada]
        meio = (self.a[k][dono] < t) & (t < self.b[k][dono])
        dono, t = dono[meio], t[meio]
        n_int = np.bincount(dono, minlength=len(k))
        base = np.cumsum(n_int + 2) - (n_int + 2)             # começo dos pontos de cada carga
        x = np.empty(int((n_int + 2).sum()))
        x[base], x[base + n_int + 1] = lo, hi
        x[base[dono] + 1 + np.arange(len(dono)) - (np.cumsum(n_int) - n_int)[dono]] = t
        inicio = np.ones(len(x), dtype=bool)
        inicio[base + n_int + 1] = False
        i = np.flatnonzero(inicio)
        x0, x1 = x[i], x[i + 1]
        vale = x0 != x1                                       # carga de trecho nulo: um ponto só, sem trecho
        return k[np.repeat(np.arange(len(k)), n_int + 1)][vale], x0[vale], x1[vale]

    def pontos_de(self, casos) -> _Pontos:
        chave = tuple(sorted(self.casos[c] for c in casos if c in self.casos))
        p = self.pontos.get(chave)
        if p is not None:
            return p
        dentro = np.isin(self.caso, chave)
        carga, x0, x1 = self._segmentos(dentro)
        meio, meia = (x0 + x1) / 2, (x1 - x0) / 2
        conc = np.flatnonzero(dentro[self.n:] & (self.q[self.n:, 2] != 0.0)) + self.n
        xs = np.concatenate([*(meio + g * meia for g, _w in GAUSS), self.a[conc]])
        bs = np.concatenate([np.tile(self.barra[carga], 3), self.barra[conc]])
        onde = self._na_fila(bs, xs)
        k = len(carga)
        p = _Pontos((carga, conc), meia, (onde[:k], onde[k:2 * k], onde[2 * k:3 * k], onde[3 * k:]), np.unique(bs))
        self.pontos[chave] = p
        return p

    def _na_fila(self, bs, xs):
        """A posição de cada (barra, x) na fila de todos os pontos; os que faltam entram no fim, uma vez cada."""
        fb, fx = self.fila_do_ponto
        tb, tx = np.concatenate([fb, bs]), np.concatenate([fx, xs])
        ordem = np.lexsort((tx, tb))                          # estável: o que já está na fila vem primeiro
        sb, sx = tb[ordem], tx[ordem]
        novo = np.ones(len(sb), dtype=bool)
        novo[1:] = (sb[1:] != sb[:-1]) | (sx[1:] != sx[:-1])
        grupo = np.cumsum(novo) - 1
        primeiro = ordem[novo]
        lugar = np.where(primeiro < len(fb), primeiro, -1)
        faltam = np.flatnonzero(lugar < 0)
        lugar[faltam] = len(fb) + np.arange(len(faltam))
        if len(faltam):
            nb, nx = tb[primeiro[faltam]], tx[primeiro[faltam]]      # por barra, em ordem de x
            self.fila.append(self._estacoes(nb, nx))
            self.fila_do_ponto = (np.concatenate([fb, nb]), np.concatenate([fx, nx]))
        saida = np.empty(len(tb), dtype=np.int64)
        saida[ordem] = lugar[grupo]
        return saida[len(fb):]

    def _estacoes(self, bs, xs):
        """(barras dos grupos, começo de cada uma, `grupos` de `_preparos_em_bloco`, x, x/L, (x/L)², (x/L)³)."""
        inicio = np.flatnonzero(np.concatenate(([True], bs[1:] != bs[:-1])))
        quantos = np.diff(np.append(inicio, len(bs)))
        quais = bs[inicio]
        grupos = tuple((self.nomes[b], range(n)) for b, n in zip(quais.tolist(), quantos.tolist()))
        xi = xs / self.comprimento[bs]
        lista = xi.tolist()
        return (quais, quantos, grupos, xs, xi, np.array([v ** 2 for v in lista]), np.array([v ** 3 for v in lista]))

    # --- deslocamentos ----------------------------------------------------------------------------------------

    def _do_caso(self, r, f: int):
        """(barras recusadas, matriz n × 3 dos deslocamentos locais) do caso nos pontos da fila `f`; os das barras
        recusadas ficam em zero."""
        g = self.desl.get((id(r), f))
        if g is not None and g[0] is r:
            return g[1], g[2]
        snap = self.snap
        quais, quantos, grupos, xs, xi, p2, p3 = self.fila[f]
        cm._confere(snap, r)
        g = self._do_caso_em_matriz(r, f)                     # PG.71
        if g is not None:
            recusa, uvw = g
            if not self._recusas_conferem(r, quais[recusa]):
                return None
            self.desl[(id(r), f)] = (r, quais[recusa], uvw)
            return quais[recusa], uvw
        aceitos = cm._preparos_em_bloco(snap, r, grupos)
        if aceitos is None:
            return None
        aceitas = {a[0] for a in aceitos}
        recusa = np.array([g[0] not in aceitas for g in grupos], dtype=bool)
        if not self._recusas_conferem(r, quais[recusa]):
            return None
        uvw = np.zeros((len(xs), 3))
        if aceitos:
            m = np.repeat(~recusa, quantos)
            uvw[m] = cm._deslocamentos_dos_preparos(aceitos, xs[m], xi[m], p2[m], p3[m])
        self.desl[(id(r), f)] = (r, quais[recusa], uvw)
        return quais[recusa], uvw

    def _recusas_conferem(self, r, barras) -> bool:
        """As barras sem deslocamento são as que `_preparo_deslocamento` recusa; se alguma não é, o laço em Python decide."""
        for b in barras.tolist():
            try:
                cm._preparo_deslocamento(self.snap, r, cm._barra(self.snap, self.nomes[b]))
            except ValueError:
                continue
            return False
        return True

    # PG.71 (24/12/2026): `cm._preparos_em_bloco` montava uma tupla por barra, por caso e por fila (OBRA-7: 180 mil barras,
    # ~4 s cada, 21 vezes nos três pórticos). Aqui o que só depende da barra é feito uma vez por fila, e o de cada caso sai
    # das matrizes dos resultados e das cargas: as mesmas operações, na mesma ordem.

    def _barras_da_fila(self, f: int):
        """Das barras da fila que `cm._preparo_da_barra` aceita: (posição na fila, L, 6·L³, Iz, Iy, material de cada uma,
        materiais, modificadores de cada uma), ou None se algum número foge do float do Python."""
        if f not in self.dados_fila:
            quais, _q, grupos, *_ = self.fila[f]
            prontas = cm._barras_preparadas(self.snap, grupos)
            posicao = {g[0]: i for i, g in enumerate(grupos)}
            materiais: dict = {}
            numeros = [(L, den, secao.iz, secao.iy) for _i, _e, _b, secao, L, den, _m in prontas]
            serve = len(posicao) == len(grupos) and cm._so_floats(v for n in numeros for v in n)
            self.dados_fila[f] = (
                np.array([posicao[p[0]] for p in prontas], dtype=np.int64),
                np.array(numeros, dtype=np.float64).reshape(-1, 4),
                np.array([materiais.setdefault(p[2].material_id, len(materiais)) for p in prontas], dtype=np.int64),
                list(materiais), [p[6] for p in prontas], {}) if serve else None
        return self.dados_fila[f]

    def _linhas_das_barras(self, f: int, indice, pos):
        g = self.linhas.get(f)
        if g is None or g[0] is not indice:
            nomes, quais = self.nomes, self.fila[f][0][pos].tolist()
            g = self.linhas[f] = (indice, np.array([indice[nomes[b]] for b in quais], dtype=np.int64))
        return g[1]

    def _cargas_do_caso(self, caso):
        """As cargas do caso, na ordem do snapshot."""
        k = self.casos.get(caso)
        if k is None:
            return np.zeros(0, dtype=np.int64)
        if self.ordem_por_caso is None:
            ordem = np.argsort(self.caso, kind="stable")
            self.ordem_por_caso = (ordem, self.caso[ordem])
        ordem, casos = self.ordem_por_caso
        return ordem[np.searchsorted(casos, k, side="left"):np.searchsorted(casos, k, side="right")]

    def _do_caso_em_matriz(self, r, f: int):
        """(barras recusadas (máscara), matriz n × 3 dos deslocamentos locais) do caso na fila `f`, ou None: os resultados
        não estão em matriz ou algum número foge do float do Python."""
        from estructo.analitico.solver.tabela import Tabela
        dados = self._barras_da_fila(f)
        if type(r.locais) is not Tabela or r.locais._m.shape[1] < 12 or self.momento is None or dados is None:
            return None
        E = self._eixos_das_barras(f, r.eixos)
        if E is None:
            return None
        quais, quantos, _g, xs, xi, p2, p3 = self.fila[f]
        pos, numeros, mat, materiais, mods, fatores = dados
        if r.conjunto not in fatores:
            fi = [m[r.conjunto][1:3] for m in mods]
            fatores[r.conjunto] = np.array(fi, dtype=np.float64).reshape(-1, 2) if cm._so_floats(
                v for x in fi for v in x) else None
        fi = fatores[r.conjunto]
        es = [r.modulos[m][0] for m in materiais]
        if fi is None or not cm._so_floats(es):
            return None
        L, den, iz, iy = numeros.T
        e = np.array(es, dtype=np.float64)[mat]
        eiz, eiy = e * iz * fi[:, 1], e * iy * fi[:, 0]
        vale = (eiz != 0) & (eiy != 0)
        # as cargas do caso nas barras da fila, no sistema local, barra a barra e na ordem do snapshot
        lugar = np.full(len(self.nomes), -1, dtype=np.int64)
        lugar[quais[pos]] = np.arange(len(pos))
        k = self._cargas_do_caso(r.caso)
        k = k[lugar[self.barra[k]] >= 0]
        k = k[np.argsort(lugar[self.barra[k]], kind="stable")]
        dono = lugar[self.barra[k]]
        E = E[pos]
        conc = k >= self.n
        kc, dc = k[conc], dono[conc]
        momento = cm._locais_em_bloco(self.momento[kc - self.n], E[dc])
        vale[dc[(np.abs(momento) > 0.0).any(axis=1)]] = False          # momento concentrado: recusada
        novo = np.cumsum(vale) - 1

        def das_que_valem(quais_k, donos):
            fica = vale[donos]
            quais_k, donos = quais_k[fica], donos[fica]
            de = novo[donos]
            return quais_k, donos, de, np.arange(len(de)) - np.searchsorted(de, de, side="left")
        ku, du, bu, ju = das_que_valem(k[~conc], dono[~conc])
        kc, dc, bc, jc = das_que_valem(kc, dc)
        fim = np.where(self.com_trecho[ku], self.b[ku], L[du])
        fim = np.where(L[du] < fim, L[du], fim)
        p = np.where(L[dc] < self.a[kc], L[dc], self.a[kc])
        recusa = np.ones(len(quais), dtype=bool)
        recusa[pos[vale]] = False
        uvw = np.zeros((len(xs), 3))
        if vale.any():
            m = np.repeat(~recusa, quantos)
            D = r.locais._m[self._linhas_das_barras(f, r.locais._i, pos)[vale], :12]
            uvw[m] = cm._deslocamentos_em_matriz(
                quantos[pos[vale]], L[vale], den[vale], D, eiz[vale], eiy[vale],
                (bu, ju, self.a[ku], fim, cm._locais_em_bloco(self.q[ku], E[du])),
                (bc, jc, p, cm._locais_em_bloco(self.q[kc], E[dc])), xs[m], xi[m], p2[m], p3[m])
        return recusa, uvw

    def _eixos_das_barras(self, f: int, eixos):
        g = self.eixos_barras.get(f)
        if g is None or g[0] is not eixos:
            linhas = [eixos[self.nomes[b]] for b in self.fila[f][0].tolist()]
            if not cm._so_floats(v for e in linhas for l in e for v in l):
                return None
            g = self.eixos_barras[f] = (eixos, np.array(linhas, dtype=np.float64).reshape(-1, 3, 3))
        return g[1]

    def _eixos(self, f: int, eixos):
        g = self.eixos.get(f)
        if g is None or g[0] is not eixos:
            E = self._eixos_das_barras(f, eixos)
            if E is None:
                return None
            g = self.eixos[f] = (eixos, np.repeat(E, self.fila[f][1], axis=0))
        return g[1]

    def horizontal(self, resultados, cu, d, barras_usadas, desl_no, tipo):
        """(deslocamento na direção `d` em todos os pontos da fila, nº de barras lineares entre as `barras_usadas`)."""
        from estructo.analitico import desaprumo as dp
        eixos = next(iter(resultados.values())).eixos
        partes, recusadas = [], []
        for f, (quais, quantos, _g, xs, *_r) in enumerate(self.fila):
            t = np.zeros((len(xs), 3))
            for caso, fator in cu.parcelas:
                r = self._do_caso(resultados[caso], f)
                if r is None:
                    return None
                recusadas.append(r[0])
                t = t + fator * r[1]
            E = self._eixos(f, eixos)
            if E is None:
                return None
            g0 = _soma([t[:, k] * E[:, k, 0] for k in range(3)], tipo)
            g1 = _soma([t[:, k] * E[:, k, 1] for k in range(3)], tipo)
            partes.append(g0 * d[0] + g1 * d[1])
        if not partes:
            return np.zeros(0), 0
        u = np.concatenate(partes)
        lineares = np.intersect1d(np.concatenate(recusadas), barras_usadas) if recusadas else np.zeros(0, dtype=np.int64)
        if len(lineares):
            fb, fx = self.fila_do_ponto
            k = np.flatnonzero(np.isin(fb, lineares))
            pontas = np.zeros((len(self.nomes) if len(k) else 0, 4))
            for b in lineares.tolist():
                (_a, ni, oi), (_b, nj, oj) = self.pontas[self.nomes[b]]
                ui, uj = dp._deslocamento(desl_no(ni), oi), dp._deslocamento(desl_no(nj), oj)
                pontas[b] = ui[0], uj[0], ui[1], uj[1]
            i0, j0, i1, j1 = pontas[fb[k]].T
            x, L = fx[k], self.comprimento[fb[k]]
            u[k] = 0 + (i0 + (j0 - i0) * x / L) * d[0] + (i1 + (j1 - i1) * x / L) * d[1]
        return u, len(lineares)


@_sem_coletor
def somas(snap, resultados, c, cu):
    """(resultante horizontal, direção, M1, ΔM, nº de barras lineares, avisos da superposição) da combinação `c` com os
    deslocamentos de `cu`: o laço de `desaprumo.gama_z` em vetores. None: alguma grandeza foge do float do Python ou a
    geometria é degenerada, e o laço decide (inclusive as exceções dele)."""
    from estructo.analitico import desaprumo as dp
    g = cm.guardado_no_bloco(snap, CargasDoGamaZ)
    tipo = _tipo(resultados, cu)
    if not g.serve or tipo is None:
        return None
    desl_no, avisos = cm.deslocamentos_nodais(resultados, cu)
    fatores = dict(c.parcelas)
    sem = {k for k in fatores if k in g.empuxos}

    def v_de(caso, v):
        return (0.0, 0.0, v[2]) if caso in sem else v
    nodais = dp._nodais_gz(snap, fatores, v_de)
    hx = sum(f * v[0] for f, _n, v in nodais)
    hy = sum(f * v[1] for f, _n, v in nodais)
    por_caso = np.zeros(len(g.casos))
    usado, horizontal = np.zeros(len(g.casos), dtype=bool), np.zeros(len(g.casos), dtype=bool)
    for caso, f in fatores.items():
        k = g.casos.get(caso)
        if k is not None:
            por_caso[k], usado[k], horizontal[k] = f, True, caso not in sem
    quais = np.flatnonzero(usado[g.caso])
    f = por_caso[g.caso[quais]]
    qh = np.where(horizontal[g.caso[quais]][:, None], g.q[quais, :2], 0.0)
    comp = g.comp[quais]
    hx = _somar_em(hx, f * qh[:, 0] * comp)
    hy = _somar_em(hy, f * qh[:, 1] * comp)
    h = math.hypot(hx, hy)
    if h < 1e-12:
        return h, (0.0, 0.0), 0.0, 0.0, 0, avisos
    d = (hx / h, hy / h)
    horiz = qh[:, 0] * d[0] + qh[:, 1] * d[1]
    a, b, L, zi, zj = g.a[quais], g.b[quais], g.L[quais], g.zi[quais], g.zj[quais]
    m1 = _em_fila(np.where(quais >= g.n, f * horiz * (zi + (zj - zi) * a / L - g.z0),
                           f * horiz * (b - a) * ((zi + (zj - zi) * (a + b) / (2 * L)) - g.z0)))
    p = g.pontos_de(fatores)
    r = g.horizontal(resultados, cu, d, p.barras, desl_no, tipo)
    if r is None:
        return None
    u, lineares = r
    carga, conc = p.carga
    p0, p1, p2, pc = p.ponto
    w0, w1, w2 = (w for _g, w in GAUSS)
    dm = _em_fila(por_caso[g.caso[carga]] * -g.q[carga, 2] * p.meia * (0 + w0 * u[p0] + w1 * u[p1] + w2 * u[p2]))
    dm = _somar_em(dm, por_caso[g.caso[conc]] * -g.q[conc, 2] * u[pc])
    if len(carga) or len(conc):
        dm = tipo(dm)                       # o mesmo tipo do laço: `sum()` de quem usa o γz depende dele
    for f, no, v in nodais:                 # como em `desaprumo.gama_z`
        m1 += f * (v[0] * d[0] + v[1] * d[1]) * (snap.no(no).z - g.z0)
        if v[2]:
            un = desl_no(no)
            dm += f * -v[2] * (un[0] * d[0] + un[1] * d[1])
    return h, d, m1, dm, lineares, avisos
