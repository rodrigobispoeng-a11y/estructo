"""PG.60 (24/12/2026): os casos de carga do mesmo modelo com a estrutura montada uma vez. Sem Qt.

`snapshot.resolver_snapshot` monta o problema inteiro a cada caso: eixos, propriedades, elementos e rigidez de todas as
barras, a matriz global e a redução dos apoios. No pórtico da OBRA-7 (186 mil elementos, 645 mil graus de liberdade)
isso era quase todo o tempo de cada caso, e só as cargas mudam entre os casos do mesmo conjunto de rigidez.
`ResolvedorDeCasos` guarda o que não muda, em matrizes, e por caso faz só o vetor das cargas, a substituição no fator já
pronto e os esforços. Os resultados são os mesmos do `resolver_snapshot`, bit a bit: as contas são as mesmas, na mesma
ordem, com o `np.matmul` das pilhas no lugar do `@` de cada elemento (a mesma rotina do BLAS; RR.32) e os produtos por
componente das cargas uniformes escritos por coluna. O que foge do comum (casca, momento imposto, superelemento,
deformação imposta no caso, carga que a tabela de capacidades recusa) vai ao `resolver_snapshot`."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np

from estructo.analitico.solver import nucleo as nu
from estructo.analitico.solver import snapshot as ss
from estructo.analitico.solver import tabela

LOTE = 30000                      # elementos por pilha dos produtos (memória dos temporários)
MINIMO_DE_BARRAS = 2000           # modelo menor: o caminho de sempre já é rápido


class ResolvedorDeCasos:
    """`resolvedor(snap, caso)` = `snapshot.resolver_snapshot(snap, caso, **kw)`. Guarda a estrutura do último par
    (snapshot, conjunto de rigidez): quem chama passa os casos do mesmo conjunto em sequência."""

    def __init__(self, *, minimo: int = MINIMO_DE_BARRAS, **kw) -> None:
        self._kw, self._minimo = kw, minimo
        self._snap = None
        self._cargas = None
        self._estrutura = None
        self._rigidez = None                             # (conjunto, articulado) da estrutura guardada

    def _fora_do_comum(self, snap, caso: str) -> bool:
        return (len(snap.barras) < self._minimo or bool(set(self._kw) - {"agregado", "metodo"}) or bool(snap.cascas)
                or any(b.momento_imposto_i or b.momento_imposto_j for b in snap.barras)
                or any(c.caso == caso for c in snap.deformacoes_impostas))   # TR.1: as forças dela dependem da rigidez da barra

    def __call__(self, snap, caso: str):
        if self._fora_do_comum(snap, caso):
            return ss.resolver_snapshot(snap, caso, **self._kw)
        if self._snap is not snap:
            self._estrutura = None
            self._snap, self._cargas = snap, _por_caso(snap)
        # PRE.6a: o peso próprio com as pontas da viga pré-moldada articuladas tem outra matriz no mesmo conjunto
        rigidez = next(((c.conjunto_id, c.articulado) for c in snap.casos if c.id == caso), None)
        if self._estrutura is None or self._rigidez != rigidez:
            if self._estrutura is not None:              # a anterior sai antes da nova
                self._estrutura.sair()
            self._estrutura, self._rigidez = None, rigidez
            self._estrutura = _Estrutura(snap, caso, **self._kw)
        cargas = self._estrutura.cargas(caso, self._cargas.get(caso) or _vazio())
        if cargas is None:
            return ss.resolver_snapshot(snap, caso, **self._kw)
        try:
            return self._estrutura.resolver(caso, cargas)
        except nu.Mecanismo as erro:
            raise ss.MecanismoLocalizado(snap, erro) from erro


def preparar(snap, casos, *, minimo: int = MINIMO_DE_BARRAS, **kw):
    """PG.67 (24/12/2026, memória do pórtico da OBRA-7): os `casos` de `snap`, todos do mesmo conjunto de rigidez, prontos
    para `resolver_preparados` sem o snapshot (a rigidez ainda por fazer), num objeto que vai por pickle a outro processo.
    None quando algum pede o caminho inteiro (`ResolvedorDeCasos`)."""
    comum = ResolvedorDeCasos(minimo=minimo, **kw)
    if not casos or any(comum._fora_do_comum(snap, c) for c in casos):
        return None
    estrutura, por_caso = _Estrutura(snap, casos[0], **kw), _por_caso(snap)
    cargas = {c: estrutura.cargas(c, por_caso.get(c) or _vazio()) for c in casos}
    if None in cargas.values():
        return None
    estrutura.soltar_modelo()
    return estrutura, cargas


def separar(snap, casos, *, minimo: int = MINIMO_DE_BARRAS) -> tuple[list, list]:
    """(os que `preparar` aceita, os que pedem o caminho inteiro) de `casos`, sem olhar as cargas recusadas."""
    comum = ResolvedorDeCasos(minimo=minimo)
    fora = [c for c in casos if comum._fora_do_comum(snap, c)]
    return [c for c in casos if c not in fora], fora


def resolver_preparados(preparado, eixos: dict | None = None) -> dict:
    """{caso: resultado} de `preparar`, os mesmos do `ResolvedorDeCasos`; consome o `preparado`. `eixos`: os de outro grupo do
    mesmo pórtico, para os resultados dividirem um dicionário só quando são iguais. O `Mecanismo` sobe sem os nós
    (`snapshot.MecanismoLocalizado` precisa do snapshot)."""
    estrutura, cargas = preparado
    if eixos is not None and eixos == estrutura.eixos:
        estrutura.eixos = eixos
    try:
        return {c: estrutura.resolver(c, cargas.pop(c)) for c in list(cargas)}
    finally:
        estrutura.sair()


def _vazio():
    return SimpleNamespace(cargas=[], cargas_concentradas=[], cargas_nodais=[], engastamentos=[])


def _por_caso(snap) -> dict:
    """{caso: as cargas dele}, na ordem do snapshot, com os nomes dos campos (o que `_cargas_uniformes` e `_nodais` leem)."""
    casos: dict = {}
    for campo in ("cargas", "cargas_concentradas", "cargas_nodais", "engastamentos"):
        for c in getattr(snap, campo):
            g = casos.get(c.caso)
            if g is None:
                g = casos[c.caso] = _vazio()
            getattr(g, campo).append(c)
    return casos


class _Estrutura:
    def __init__(self, snap, caso: str, *, agregado: str = ss.m6118.AGREGADO_PADRAO, metodo: str = "auto") -> None:
        m = ss._montar(snap, caso, agregado)                    # `Bloqueado` sobe daqui, como no `resolver_snapshot`
        p = m.problema
        self.snap, self.hash, self.metodo, self.conjunto = snap, snap.hash, metodo, m.conjunto
        self.mods, self.eixos, self.avisos = m.mods, m.eixos, m.avisos
        self.indice = {n.id: k for k, n in enumerate(m.nos)}
        self.nos = [n.id for n in m.nos]
        vinculados = {v.no for v in snap.vinculos}
        self.apoios = [k for k, n in enumerate(self.nos) if n in vinculados]
        self.barras = [b.id for b in m.barras]
        self.do_elemento = {bid: a for bid, (a, _b) in m.partes.items()}      # um elemento por barra (`_com_fixidez`)
        self.linhas = np.array([self.do_elemento[b] for b in self.barras], dtype=np.intp)
        giros = [(i, m.girados[b]) for i, b in enumerate(self.barras) if m.girados.get(b) is not None]
        self.girados = np.array([i for i, _g in giros], dtype=np.intp)
        self.giro = np.array([g for _i, g in giros], dtype=float).reshape(-1, 2)
        self.com_elemento = set(self.barras)
        self.offsets = {o.id: o for o in snap.offsets}
        self.barra_de = {b.id: b for b in m.barras}
        self._comprimentos: dict = {}

        self._problema, self.n, self.n_elementos = p, len(p.nos), len(p.elementos)

    def soltar_modelo(self) -> None:
        """PG.67: as cargas de todos os casos já saíram do snapshot; daqui em diante só a `resolver`."""
        self.snap = self.offsets = self.barra_de = self.com_elemento = self.do_elemento = self._comprimentos = None

    def sair(self) -> None:
        """PG.67: o fator grande deste conjunto não fica na memória enquanto o conjunto seguinte se monta (a SuperLU reserva
        3,4 GB no pórtico da OBRA-7)."""
        if 6 * self.n >= nu.FATOR_GRANDE:
            nu.esquecer_fatores()

    def _montar(self) -> None:
        """A rigidez, na primeira solução: até lá as cargas dos casos se preparam sem ela na memória."""
        p = self._problema
        rg = nu.PilhasDeRigidez(p.elementos, p.nos)
        self.mola, self.acop, self.preso, self.inativo, self.T, self.ind, self.Kr, self.livre = nu.montar_e_reduzir(p, rg)
        self.kl = self.Kr[self.livre][:, self.livre].tocsr() if self.livre.any() else None
        self.t, self.k, self.r, self.gl, self.L = rg.t, rg.k, rg.rot, rg.gl, rg.L
        self.liberados = rg.especiais                           # elemento → a rigidez dele (GL condensados)
        self.L1 = np.array(self.L, dtype=float)
        self.L2 = np.array([L ** 2 for L in self.L], dtype=float)   # a potência do Python, como em `_engastamento`
        self._problema = None                                   # só no fim: se algo falha, a próxima chamada acusa de novo

    # -- cargas ----------------------------------------------------------------------------------------------------
    def _comprimento(self, bid: str) -> float:
        L = self._comprimentos.get(bid)
        if L is None:
            L = self._comprimentos[bid] = ss._comprimento(self.snap, self.barra_de[bid], self.offsets)
        return L

    def _recusada(self, g) -> bool:
        """As recusas de `capacidades` que dependem das cargas do caso (as da estrutura já passaram)."""
        dentro = self.com_elemento
        for c in g.cargas:
            if c.barra_id not in dentro:
                return True
            if c.trecho is not None and not 0.0 <= c.trecho[0] < c.trecho[1] <= self._comprimento(c.barra_id) + 1e-9:
                return True
        return (any(c.barra_id not in dentro or not 0.0 <= c.posicao <= self._comprimento(c.barra_id) + 1e-9
                    for c in g.cargas_concentradas)
                or any(c.barra_id not in dentro for c in g.engastamentos)
                or any(c.no not in self.indice for c in g.cargas_nodais))

    def cargas(self, caso: str, g):
        """As cargas do caso (`g`) por elemento e por nó, sem o snapshot: (uniformes, as barras com carga parcial, concentrada
        ou curvatura livre, nodais); None quando ele pede o caminho inteiro (que acusa a recusa)."""
        if self._recusada(g):
            return None
        q, parciais, pontuais, engastes, engastes_j = ss.cargas_das_barras(g, caso)
        qs = np.zeros((self.n_elementos, 3))
        for bid, v in q.items():
            qs[self.do_elemento[bid]] = v
        zero = (0.0, 0.0, 0.0)
        outras = [(self.do_elemento[bid], tuple(q.get(bid, zero)),
                   *ss.cargas_da_barra(bid, parciais, pontuais, engastes, engastes_j))
                  for bid in {*parciais, *pontuais, *engastes}]
        return qs, outras, ss._nodais(g, caso, self.indice)

    def _cargas_locais(self, qs: np.ndarray, outras: list) -> np.ndarray:
        """`nucleo._cargas_locais` de todos os elementos (uma linha cada) com as `cargas` do caso."""
        ql = np.matmul(self.r, qs[:, :, None])[:, :, 0]
        qx, qy, qz, L, L2 = ql[:, 0], ql[:, 1], ql[:, 2], self.L1, self.L2
        f = np.zeros((len(L), 12))                     # `nucleo._engastamento`, por coluna, nas mesmas contas
        f[:, 0] = f[:, 6] = qx * L / 2
        f[:, 1] = f[:, 7] = qy * L / 2
        f[:, 2] = f[:, 8] = qz * L / 2
        f[:, 4], f[:, 5] = -qz * L2 / 12, qy * L2 / 12
        f[:, 10], f[:, 11] = qz * L2 / 12, -qy * L2 / 12
        for i, q, pont, engaste, engaste_j in outras:  # carga parcial, concentrada ou curvatura livre: uma a uma
            f[i] = nu._cargas_locais(SimpleNamespace(q=q, pontuais=pont, engaste=engaste, engaste_j=engaste_j,
                                                     imposta=None), self.L[i], self.r[i])
        return f

    # -- solução ---------------------------------------------------------------------------------------------------
    def resolver(self, caso: str, cargas: tuple):
        """O `ResultadoSnapshot` do caso com as `cargas` dele."""
        if self._problema is not None:
            self._montar()
        qs, outras, nodais = cargas
        f = self._cargas_locais(qs, outras)
        condensados = {i: nu._Dados(None, None, rg, f[i]) for i, rg in self.liberados.items()}
        fg = np.empty_like(f)
        for a in range(0, len(f), LOTE):
            fg[a:a + LOTE] = np.matmul(self.t[a:a + LOTE].transpose(0, 2, 1), f[a:a + LOTE, :, None])[:, :, 0]
        for i, d in condensados.items():
            fg[i] = d.globais()[1]
        F = np.zeros(6 * self.n)
        np.add.at(F, self.gl.ravel(), fg.ravel())
        del fg
        for no, v in nodais.items():
            F[6 * no:6 * no + 6] += v
        nu._conferir_cargas(self.inativo, F)
        u, reacoes, usado = nu.solucao(self.kl, self.Kr, self.T.T @ F, self.T, self.ind, self.livre, self.preso,
                                       self.inativo, self.mola, self.acop, self.metodo, False)
        es, ul = np.empty_like(f), np.empty_like(f)
        for a in range(0, len(f), LOTE):
            b = a + LOTE
            ul[a:b] = np.matmul(self.t[a:b], u[self.gl[a:b]][:, :, None])[:, :, 0]
            es[a:b] = np.matmul(self.k[a:b], ul[a:b, :, None])[:, :, 0] - f[a:b]
        for i, d in condensados.items():
            ul[i] = d.locais(u[d.gl])
            es[i] = d.k @ ul[i] - d.f
        u, reacoes = u.reshape(-1, 6), reacoes.reshape(-1, 6)
        nn = len(self.nos)                                      # os nós das ligações P1 vêm depois e não se leem
        return ss.ResultadoSnapshot(
            self.hash, caso, self.conjunto, usado, self.mods, tabela.de_matriz(self.nos, u[:nn]),
            tabela.de_matriz([self.nos[k] for k in self.apoios], reacoes[self.apoios]),
            tabela.de_matriz(self.barras, self._aos_locais(es)), self.eixos, tuple(self.avisos),
            tabela.de_matriz(self.barras, self._aos_locais(ul)))

    def _aos_locais(self, v: np.ndarray) -> np.ndarray:
        """`snapshot._aos_locais` das barras, por coluna."""
        v = v[self.linhas]
        if len(self.girados):
            c, s = self.giro[:, 0], self.giro[:, 1]
            de = v[self.girados]
            para = de.copy()
            for k in range(0, 12, 3):
                a, b = de[:, k + 1], de[:, k + 2]
                para[:, k + 1], para[:, k + 2] = c * a - s * b, s * a + c * b
            v[self.girados] = para
        return v
