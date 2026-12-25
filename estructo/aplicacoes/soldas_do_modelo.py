"""MET.25b: a verificação das soldas lançadas no modelo, com os esforços do pórtico (D-3410 a D-3412). Sem Qt.

A força que passa por uma solda sai do equilíbrio do nó: tira-se a solda, e o que fica preso de um dos lados só pelos outros parafusos e soldas
recebe do pórtico as pontas das barras que terminam ali. A soma delas, levada ao centro dos cordões, é o esforço da solda. Quando há outro caminho
(o enrijecedor soldado no pilar e na placa), a estática não diz quanto vai por cada um: a ponta da barra leva a força inteira, e a chapa entre as
duas fica sem esforço, com a resistência do cordão à vista."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from itertools import pairwise

import numpy as np

from estructo.aco import conjuntos_soldados as cs
from estructo.aco import cordoes as cd
from estructo.aco import ligacoes as lig
from estructo.aco.materiais import aco as buscar_aco
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf

ATENDE, NAO_ATENDE, SEM_CONTA, SEM_ESFORCO = "Atende", "Não atende", "Não verificada", "Sem esforço"
SITUACOES = (NAO_ATENDE, SEM_CONTA, SEM_ESFORCO, ATENDE)          # da que pede atenção para a que não pede
SEM_PORTICO = "processe o edifício: faltam os esforços do pórtico"
OUTRO_CAMINHO = "a força se divide com outra solda ou parafuso, e a estática não diz quanto vai por cada um"
NADA_PRESO = "enrijecedor ou chapa sem barra presa: a força dela não sai do equilíbrio do nó"
FORCA_INTEIRA = "há outro caminho para a força; esta solda foi verificada com ela inteira"
PERTO_DA_PONTA = 0.30            # m: ou a altura do perfil; o que se prende até aí é da ponta da barra
CONCRETO, MEIO = "concreto", "meio"
MIUDO = 0.05                     # kN/m: abaixo disto não há força


@dataclass(frozen=True)
class SoldaVerificada:
    """Uma solda entre duas peças."""
    solda_id: str
    pecas: tuple[str, str]                           # ids
    situacao: str
    motivo: str = ""
    conferencias: tuple[lig.Conferencia, ...] = ()   # da mais à menos solicitada; a perna mínima no fim
    caso: str = ""
    comprimento: float = 0.0                         # mm de cordão
    perna: float = 0.0                               # mm
    resistencia: float = 0.0                         # kN do metal da solda, com a força no centro dela
    avisos: tuple[str, ...] = ()

    @property
    def aproveitamento(self) -> float | None:
        return max((c.aproveitamento for c in self.conferencias if not c.disposicao), default=None)


@dataclass
class _Uniao:
    """O que prende uma peça na outra: uma solda ou um parafuso, no ponto dado."""
    a: tuple
    b: tuple
    ponto: np.ndarray


class Verificador:
    """`esforcos`: os do pórtico (`ligacoes_do_portico.Esforcos`), ou None para só medir os cordões."""

    def __init__(self, projeto, edificio, esforcos: lp.Esforcos | None = None) -> None:
        self.projeto, self.e, self.esforcos = projeto, edificio, esforcos
        self.todas = ps.pecas(edificio)
        self.prismas: dict[str, list] = defaultdict(list)
        self._acos: dict[str, object] = {}
        self._pontas: dict[tuple, tuple] = {}
        with pa.lendo(edificio):
            for p in cd.inteiros(pa.prismas(edificio)):
                self.prismas[p.id].append(p)
            self._ligar()

    # -- o grafo do nó
    def _no(self, ident: str, k: int, ponto) -> tuple:
        """A chapa inteira, a ponta da barra perto do ponto ou o meio dela."""
        p = self.prismas[ident][k]
        if not p.nome:
            return ident, k
        s, L = float(p.local(ponto)[0]) - p.s0, p.s1 - p.s0
        zona = min(max(PERTO_DA_PONTA, pf.perfil(p.nome).h / 1000.0), L / 3)
        return ident, k, 0 if s <= zona else 1 if s >= L - zona else MEIO

    def _ligar(self) -> None:
        self.unioes: list[_Uniao] = []
        self.das_soldas: dict[tuple[str, str], list] = {}         # (solda, secundária) → [(união, prisma, prisma, grupos ou o motivo)]
        for s in self.e.soldas_metalicas:
            for i in s.secundarias:
                self.das_soldas[(s.id, i)] = achados = []
                for k, a in enumerate(self.prismas.get(s.principal, ())):
                    for q, b in enumerate(self.prismas.get(i, ())):
                        achado = self._contato(a, b)
                        if achado is None:
                            continue
                        rs, a_, b_ = achado
                        try:
                            feito = self._cordoes(a_, b_, s)
                            centro = feito[0].centro
                        except cd.SemConta as erro:
                            feito, centro = str(erro), rs[0].ponto(rs[0].poligono.centroid.coords[0])
                        u = _Uniao(self._no(s.principal, k, centro), self._no(i, q, centro), centro)
                        self.unioes.append(u)
                        achados.append((u, a, b, rs, feito))
        for g in self.e.parafusos_metalicos:
            for x, lugar in zip(pa.pegas(self.e, g), g.lugares):
                nos = []
                for i in x.ids:
                    ponto = np.array(x.cabeca) + np.array(g.direcao) * next((t0 + t1) / 2 for j, t0, t1 in x.trechos if j == i)
                    ks = [k for k, p in enumerate(self.prismas.get(i, ())) if p.trechos(ponto, g.direcao)]
                    nos += [self._no(i, k, ponto) for k in ks[:1]]
                if g.chumbador:
                    nos.append((CONCRETO,))
                self.unioes += [_Uniao(a, b, np.array(lugar, float)) for a, b in pairwise(nos)]
        self.de = defaultdict(list)
        for u in self.unioes:
            self.de[u.a].append(u)
            self.de[u.b].append(u)

    @staticmethod
    def _contato(a, b):
        """(regiões, prisma, prisma); a barra lançada até o eixo da outra peça é medida na face dela. None se não se encostam."""
        for x, y in ((cd.aparado(a, b), b), (a, cd.aparado(b, a)), (a, b)):
            if x is not None and y is not None and (rs := cd.regioes(x, y)):
                return rs, x, y
        return None

    @staticmethod
    def _cordoes(a, b, s: ps.SoldaMetalica) -> list[cd.Grupo]:
        if s.tipo == ps.PARCIAL:
            raise cd.SemConta("penetração parcial sem a garganta efetiva")
        feito = cd.grupos(a, b, ps.DOIS_LADOS if s.tipo == ps.TOTAL else s.lados)
        if s.tipo == ps.TOTAL and any(c.sobreposta for g in feito for c in g.cordoes):
            raise cd.SemConta("penetração total em peças sobrepostas")
        return feito

    def _lado(self, de: tuple, sem: _Uniao) -> set:
        """Tudo o que continua preso a `de` quando a união sai."""
        visto, fila = {de}, [de]
        while fila:
            for u in self.de[fila.pop()]:
                for x in () if u is sem else (u.a, u.b):
                    if x not in visto and x != (CONCRETO,):
                        visto.add(x)
                        fila.append(x)
                    visto.add(x)
        return visto

    # -- a força
    def _da_ponta(self, no: tuple):
        """(combinações, F, M, ponto) da ação do resto da barra na ponta dela, nos eixos do edifício; None se o pórtico não a tem."""
        if no not in self._pontas:
            p = self.prismas[no[0]][no[1]]
            presos = np.mean([u.ponto for u in self.de[no]], axis=0)
            X = p.R[:, 0] * (1 if no[2] == 0 else -1)
            s = min(max(float(p.local(presos)[0]), p.s0), p.s1)
            o = p.origem + s * p.R[:, 0]
            Y, Z = p.R[:, 1], np.cross(X, p.R[:, 1])
            lido = self.esforcos._na_ponta(lp.Ponta(no[0], tuple(o), tuple(X), tuple(Y), tuple(Z)))
            if lido is None:
                self._pontas[no] = None
            else:
                nomes, v, rotulada = lido
                eixos = np.array([X, Y, Z])
                # a ponta rotulada gira onde ela se prende: no meio dos parafusos ou da solda da própria barra
                self._pontas[no] = nomes, v[:, :3] @ eixos, 0.0 * v[:, 3:] if rotulada else v[:, 3:] @ eixos, presos if rotulada else o
        return self._pontas[no]

    def _somar(self, pontas: list[tuple], centro: np.ndarray):
        """(combinações, F, M) das pontas juntas, com M no centro dado; None se falta uma no pórtico."""
        lidas = [self._da_ponta(no) for no in pontas]
        if any(x is None for x in lidas):
            return None
        # a mesma combinação pode aparecer duas vezes numa peça, e a da sucção local só nas terças: as outras pontas entram com a de base
        tabelas = []
        for nomes, F, M, o in lidas:
            conta: dict[str, int] = {}
            tabela = {}
            for k, n in enumerate(nomes):
                conta[n] = conta.get(n, -1) + 1
                tabela[(n, conta[n])] = k
            tabelas.append((tabela, F, M + np.cross(o - centro, F)))
        chaves = list(dict.fromkeys(c for t, _F, _M in tabelas for c in t))

        def linha(t, chave) -> int:
            nome, vez = chave
            base = nome.removesuffix(" com sucção local")
            return next(t[c] for c in ((nome, vez), (nome, 0), (base, vez), (base, 0)) if c in t)
        F = sum(F[[linha(t, c) for c in chaves]] for t, F, _M in tabelas)
        M = sum(M[[linha(t, c) for c in chaves]] for t, _F, M in tabelas)
        return [n for n, _v in chaves], F, M

    def _recuo(self, lado: set) -> float:
        """m, quanto as barras deste lado passam da união delas: a que passa menos é a que termina no nó."""
        pior = 0.0
        for no in lado:
            if len(no) == 3:
                p = self.prismas[no[0]][no[1]]
                s = [float(p.local(u.ponto)[0]) for u in self.de[no]]
                pior = max(pior, min(s) - p.s0 if no[2] == 0 else p.s1 - max(s))
        return pior

    def _quem_passa(self, u: _Uniao, a, b, rs) -> tuple[list[tuple], str]:
        """As pontas de barra cuja força passa toda pela solda, ou nenhuma e o motivo; com pontas, o texto é um aviso."""
        def de_topo(no, p, k) -> bool:
            return len(no) == 3 and no[2] != MEIO and any(r.na_ponta[k] for r in rs) and any(abs(float(r.normal @ p.R[:, 0])) > 0.7 for r in rs)
        topo = [no for k, (no, p) in enumerate(((u.a, a), (u.b, b))) if de_topo(no, p, k)]
        lados = [self._lado(u.a, u), self._lado(u.b, u)]
        if u.b in lados[0]:
            return (topo[:1], FORCA_INTEIRA) if topo else ([], OUTRO_CAMINHO)
        if any(all(len(no) == 2 for no in lado) for lado in lados):              # de um lado só há chapas soltas
            return (topo[:1], "") if topo else ([], NADA_PRESO)
        servem = [lado for lado in lados if (CONCRETO,) not in lado and not any(no[-1] == MEIO for no in lado)]
        if not servem:
            return (topo[:1], FORCA_INTEIRA) if topo else ([], OUTRO_CAMINHO)
        lado = min(servem, key=lambda x: (round(self._recuo(x), 3), len(x)))
        return sorted(no for no in lado if len(no) == 3), ""

    def aco(self, prisma):
        nome = next(c.aco for c in self.e.chapas_metalicas if c.id == prisma.id) if not prisma.nome else \
            lp.aco_do_perfil(self.projeto, self.e, prisma.nome)
        if nome not in self._acos:
            self._acos[nome] = buscar_aco(nome)
        return self._acos[nome]

    # -- as soldas
    def todas_as_soldas(self, checar=None) -> list[SoldaVerificada]:
        saida = []
        for s in self.e.soldas_metalicas:
            for i in s.secundarias:
                if checar is not None:
                    checar()
                saida.append(self.uma(s, i))
        return saida

    def uma(self, s: ps.SoldaMetalica, i: str) -> SoldaVerificada:
        quem = (s.principal, i)
        achados = self.das_soldas.get((s.id, i), [])
        if not achados:
            return SoldaVerificada(s.id, quem, SEM_CONTA, "as duas peças não se encostam")
        feitas = [self._no_contato(s, quem, *x) for x in achados]
        return min(feitas, key=lambda v: (SITUACOES.index(v.situacao), -(v.aproveitamento or 0.0)))

    def _no_contato(self, s, quem, u, a, b, rs, feito) -> SoldaVerificada:
        if isinstance(feito, str):
            return SoldaVerificada(s.id, quem, SEM_CONTA, feito)
        filete = s.tipo == ps.FILETE
        perna = (s.perna or cs.perna_minima(self.e, s.principal, [quem[1]])) if filete else 0.0
        medidas = {"comprimento": 1000 * min(g.comprimento for g in feito), "perna": perna}
        if filete:
            medidas["resistencia"] = min(cd.resistencia_do_metal_da_solda(g, perna, s.eletrodo) for g in feito)
        minima = (lig.Conferencia("Perna mínima do filete", "6.2.6.2.1", perna, cs.perna_minima(self.e, s.principal, [quem[1]]), "mm", False),) \
            if filete else ()
        curta = any(not c.ok for c in minima)
        avisos = tuple(dict.fromkeys(g.aviso for g in feito if g.aviso))

        def sem(situacao: str, motivo: str) -> SoldaVerificada:
            return SoldaVerificada(s.id, quem, NAO_ATENDE if curta else situacao, motivo, minima, avisos=avisos, **medidas)
        if self.esforcos is None:
            return sem(SEM_CONTA, SEM_PORTICO)
        pontas, texto = self._quem_passa(u, a, b, rs)
        if not pontas:
            return sem(SEM_ESFORCO, texto)
        melhor = None
        for g in feito:
            soma = self._somar(pontas, g.centro)
            if soma is None:
                return sem(SEM_CONTA, "a barra não está no pórtico")
            nomes, F, M = soma
            try:
                lista, k = cd.verificar(g, s.tipo, perna, s.eletrodo, (self.aco(a), self.aco(b)), F, M)
            except cd.SemConta as erro:
                return sem(SEM_CONTA, str(erro))
            if lista and (melhor is None or lista[0].aproveitamento > melhor[0][0].aproveitamento):
                melhor = lista, nomes[k]
        if melhor is None:                           # penetração total de ponta a ponta: nada além da própria barra
            return sem(ATENDE, "penetração total: vale o metal-base, verificado com a barra")
        lista, caso = melhor
        if lista[0].sd < MIUDO:
            return sem(SEM_ESFORCO, "a barra chega sem força a esta ponta")
        ok = all(c.ok for c in (*lista, *minima))
        return SoldaVerificada(s.id, quem, ATENDE if ok else NAO_ATENDE, "", (*lista, *minima), caso, avisos=(*avisos, *([texto] if texto else [])), **medidas)


def verificar(projeto, edificio, portico=None, checar=None) -> list[SoldaVerificada]:
    """Todas as soldas do edifício. `portico`: o resolvido (`execucao_global.portico_para_consulta`), ou None."""
    if not edificio.soldas_metalicas:
        return []
    return Verificador(projeto, edificio, lp.Esforcos(projeto, edificio, portico, checar) if portico is not None else None).todas_as_soldas(checar)


def resumo(lista: list[SoldaVerificada]) -> str:
    """«12 soldas atendem, 1 não atende, 3 sem esforço»."""
    n = {s: sum(v.situacao == s for v in lista) for s in SITUACOES}
    texto = {ATENDE: ("atende", "atendem"), NAO_ATENDE: ("não atende", "não atendem"), SEM_CONTA: ("não verificada", "não verificadas"),
             SEM_ESFORCO: ("sem esforço", "sem esforço")}
    return ", ".join(f"{n[s]} {texto[s][n[s] != 1]}" for s in (ATENDE, NAO_ATENDE, SEM_CONTA, SEM_ESFORCO) if n[s]) or "Nenhuma solda"


def pior(lista: list[SoldaVerificada]) -> SoldaVerificada | None:
    return min(lista, key=lambda v: (SITUACOES.index(v.situacao), -(v.aproveitamento or 0.0)), default=None)
