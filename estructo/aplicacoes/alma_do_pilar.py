"""MET.25f: o cisalhamento do painel de alma do pilar entre as mesas das vigas engastadas nele (NBR 8800:2024, 5.7.7; D-3417). Sem Qt.

O painel recebe a força das mesas das vigas e o cortante do pilar. Corta-se o pilar entre duas mesas seguidas: o cortante ali é o do trecho de cima
mais a força das mesas acima do corte ou, por baixo, o do trecho de baixo mais a das mesas abaixo dele. Vale o maior dos dois."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, replace
from itertools import pairwise

import numpy as np

from estructo.aco import forcas_localizadas as fl
from estructo.aco import ligacoes as lig
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf

SO_EM_I = "a 5.7.7 vale para pilar I ou H"
REFORCADA = "a alma sozinha não resiste, e a chapa de reforço ou o enrijecedor diagonal que ela tem não entra na conta"
FORA_DO_PORTICO = "a viga ou o pilar não está no pórtico"
NO_MESMO_NO = 0.60               # m, do nó da viga ao nó do pilar no pórtico
NO_PILAR = 0.005                 # m: a viga que entra menos que isto na altura do pilar passa por cima ou por baixo dele
RETA = 0.70                      # cosseno: até 45° da mesa do pilar a barra leva momento a ele pelas mesas; daí em diante é diagonal


@dataclass(frozen=True)
class Painel:
    """A alma de um pilar entre as mesas das vigas que chegam a um nó."""
    pilar: str                                       # id
    vigas: tuple[str, ...]                           # ids
    nivel: float                                     # m, o meio do painel
    situacao: str
    motivo: str = ""
    conferencias: tuple[lig.Conferencia, ...] = ()
    caso: str = ""

    @property
    def pendente(self) -> bool:
        return self.situacao in (sm.NAO_ATENDE, sm.SEM_CONTA)

    @property
    def aproveitamento(self) -> float | None:
        return max((c.aproveitamento for c in self.conferencias), default=None)


def _gravidade(x: Painel) -> tuple:
    return sm.SITUACOES.index(x.situacao), -(x.aproveitamento or 0.0)


class _Paineis:
    def __init__(self, v: sm.Verificador) -> None:
        self.v, self.e, self.esforcos = v, v.e, v.esforcos
        linhas = bm.linhas_de_pilar(self.e)                                    # a barra de prumo emendada é um pilar só (D-3180)
        self.mesmos = defaultdict(set)
        for i in (*(p.id for p in self.e.pilares), *linhas):
            self.mesmos[linhas.get(i, i)].add(i)
        self.linha = {i: q for q, ids in self.mesmos.items() for i in ids}
        self.pontas = [(i, k, f) for i, ps_ in v.prismas.items() if i not in self.linha for k, p in enumerate(ps_) if p.nome for f in (0, 1)]
        self.onde = np.array([p.origem + (p.s0 if f == 0 else p.s1) * p.R[:, 0] for i, k, f in self.pontas for p in (v.prismas[i][k],)]).reshape(-1, 3)
        self.alcance = np.array([0.15 + pf.perfil(v.prismas[i][k].nome).h / 1000 for i, k, _f in self.pontas])
        self.dimensionadas = self._da_calculadora()
        self.soldadas = defaultdict(set)
        for s in self.e.soldas_metalicas:
            for a in s.ids:
                self.soldadas[a] |= set(s.ids) - {a}

    def _da_calculadora(self) -> dict[tuple, tuple]:
        """{(viga, pilar): (ligação, se ela tem as vigas dos dois lados)} das que atendem, com os esforços deste pórtico e com todo o painel na conta."""
        feitas = [x for x in self.e.ligacoes_projeto if x.no in (*lgp.NO_APOIO, lgp.JOELHO) and x.origem == lgp.DO_PORTICO and x.modelo and x.resultado.get("ok")
                  and x.resultado.get("assinatura") == lgp.assinatura(x.entrada)]
        if not feitas:
            return {}
        from estructo.aplicacoes import ligacoes_do_projeto as lj
        from estructo.execucao_global import chave_do_portico
        modelo = chave_do_portico(self.v.projeto, self.e)
        leitura = lj.Leitura(self.v.projeto, self.e, lp.lugares(self.e))
        return {tuple(q.pecas): (x.id, "outra" in x.entrada) for x in feitas if x.modelo == modelo and not lj.falta_o_outro_lado(leitura, x) for q in x.lugares}

    def _na_calculadora(self, pilar, rigidas) -> bool:
        """Se uma ligação só, já dimensionada, tem todas as vigas do nó: cada uma na sua, nenhuma delas vê o painel inteiro."""
        x = {self.dimensionadas.get((no[0], pilar.id)) for no in rigidas}
        return len(x) == 1 and None not in x and (len(rigidas) == 1 or next(iter(x))[1])

    def todos(self, checar=None) -> list[Painel]:
        saida: dict[str, list[Painel]] = defaultdict(list)                     # do pilar inteiro: no nó da emenda, a viga pega os dois trechos dele
        for i, linha in self.linha.items():
            if checar is not None:
                checar()
            for pilar in self.v.prismas.get(i, ()):
                for grupo in self._grupos(pilar):
                    if (x := self._sem_cair(pilar, grupo)) is not None:
                        iguais = [y for y in saida[linha] if set(y.vigas) & set(x.vigas)]
                        saida[linha] = [y for y in saida[linha] if y not in iguais] + [replace(min((x, *iguais), key=_gravidade), vigas=tuple(dict.fromkeys(i for y in (*iguais, x) for i in y.vigas)))]
        return [x for lista in saida.values() for x in lista]

    def _sem_cair(self, pilar, mesas) -> Painel | None:
        """O painel; o nó que não se consegue calcular fica «Não verificado» e não leva os outros junto."""
        try:
            return self._um(pilar, mesas)
        except (ArithmeticError, LookupError, ValueError, TypeError) as erro:
            meio = pilar.origem + (min(m.s for m in mesas) + max(m.s for m in mesas)) / 2 * pilar.R[:, 0]
            return Painel(pilar.id, tuple(dict.fromkeys(m.no[0] for m in mesas)), float(meio[2]), sm.SEM_CONTA, f"a conta deste nó falhou: {erro}")

    def _grupos(self, pilar) -> list[list]:
        """As mesas das vigas que chegam às mesas do pilar, juntas as das vigas que dividem o mesmo trecho dele."""
        lo, hi = pilar.caixa
        folga = self.alcance[:, None]
        perto = np.flatnonzero(np.all((self.onde >= lo - folga) & (self.onde <= hi + folga), axis=1))
        de_cada = defaultdict(list)
        for m in self.v.mesas(pilar, [self.pontas[k] for k in perto], RETA):
            de_cada[m.no].append(m)
        vigas = [sorted(x, key=lambda m: m.s) for x in de_cada.values()
                 if min(m.s for m in x) < pilar.s1 - NO_PILAR and max(m.s for m in x) > pilar.s0 + NO_PILAR]
        grupos: list[list] = []
        alto = 0.0
        for x in sorted(vigas, key=lambda x: x[0].s):
            if grupos and x[0].s < alto:
                grupos[-1] += x
                alto = max(alto, x[-1].s)
            else:
                grupos.append(list(x))
                alto = x[-1].s
        return grupos

    # -- os esforços
    def _da_viga(self, m):
        """(combinações, F, M, ponto) da ação da viga na face do pilar; None se ela não está no pórtico, e vazio se é rotulada."""
        p = m.prisma
        X = p.R[:, 0] * (1 if m.no[2] == 0 else -1)
        Y, Z = p.R[:, 1], np.cross(X, p.R[:, 1])
        # o ponto fica na reta que o pórtico usa, a do eixo lançado
        o = p.origem + float((m.centro - p.origem) @ p.R[:, 0]) * p.R[:, 0]
        lido = self.esforcos._na_ponta(lp.Ponta(m.no[0], tuple(o), tuple(X), tuple(Y), tuple(Z)))  # noqa: SLF001
        if lido is None:
            return None
        nomes, v, rotulada = lido
        eixos = np.array([X, Y, Z])
        return () if rotulada else (nomes, v[:, :3] @ eixos, v[:, 3:] @ eixos, o)

    def _barras(self, ids) -> list[tuple]:
        """[(peça, nó, nó)] das barras do pórtico, m."""
        x = self.esforcos
        return [(i, x.xyz[b.no_i], x.xyz[b.no_j]) for i in ids for k in x.da_peca.get(i, ()) for b in x.v.pecas[k].barras]

    def _niveis(self, pilar, barras, mesas) -> tuple[float, float]:
        """As abscissas do pilar logo acima e logo abaixo do nó: fora das mesas e dos nós do pórtico em que as vigas chegam."""
        dele = [float(pilar.local(q)[0]) for _i, a, b in barras for q in (a, b)]
        todos = [m.s for m in mesas]
        for m in {m.no: m for m in mesas}.values():
            pontas = [q for _i, a, b in self._barras([m.no[0]]) for q in (a, b)]
            if not pontas or not dele:
                continue
            s = float(pilar.local(min(pontas, key=lambda q: float(np.linalg.norm(q - m.centro))))[0])
            no = min(dele, key=lambda t: abs(t - s))
            todos += [no] if abs(no - s) <= NO_MESMO_NO else []
        return max(todos), min(todos)

    def _do_pilar(self, pilar, barras, s: float, sentido: int):
        """(combinações, F, M, ponto) da ação do trecho do pilar para cima (1) ou para baixo (−1) de `s`; None se ele acaba ali."""
        eixo, ali = pilar.R[:, 0], s + 0.005 * sentido
        for i, a, b in barras:
            u, w = sorted((float(pilar.local(a)[0]), float(pilar.local(b)[0])))
            if u <= ali <= w:
                X, Y = sentido * eixo, pilar.R[:, 1]
                o = a + (s - float(pilar.local(a)[0])) * eixo
                lido = self.esforcos._na_ponta(lp.Ponta(i, tuple(o), tuple(X), tuple(Y), tuple(np.cross(X, Y))))  # noqa: SLF001
                if lido is None:
                    return None
                eixos = np.array([X, Y, np.cross(X, Y)])
                return lido[0], lido[1][:, :3] @ eixos, lido[1][:, 3:] @ eixos, o
        return None

    # -- o painel
    def _um(self, pilar, mesas) -> Painel | None:
        """None se nenhuma viga leva momento ao pilar, ou se a calculadora já dimensionou o nó inteiro."""
        uma = {m.no: m for m in mesas}
        lidas = {no: self._da_viga(m) for no, m in uma.items()}
        rigidas = [no for no, x in lidas.items() if x is None or x]
        if not rigidas or self._na_calculadora(pilar, rigidas):
            return None
        meio = pilar.origem + (min(m.s for m in mesas) + max(m.s for m in mesas)) / 2 * pilar.R[:, 0]
        quem = pilar.id, tuple(dict.fromkeys(no[0] for no in rigidas)), float(meio[2])
        if pf.perfil(pilar.nome).forma != "I":
            return Painel(*quem, sm.SEM_CONTA, SO_EM_I)
        barras = self._barras(self.mesmos[self.linha[pilar.id]])
        if not barras or any(lidas[no] is None for no in rigidas):
            return Painel(*quem, sm.SEM_CONTA, FORA_DO_PORTICO)
        dela = [m for m in mesas if m.no in rigidas]
        cima, baixo = self._niveis(pilar, barras, mesas)
        trechos = [x for x in (self._do_pilar(pilar, barras, cima, 1), self._do_pilar(pilar, barras, baixo, -1))]
        nomes, valores = self.v.alinhar([*(lidas[no] for no in rigidas), *(x for x in trechos if x is not None)])
        z, eixo, nada = pilar.R[:, 2], pilar.R[:, 0], np.zeros(len(nomes))
        das_vigas = dict(zip(rigidas, valores))
        resto = iter(valores[len(rigidas):])
        pontas = [next(resto)[0] if x is not None else None for x in trechos]
        corte = [F @ z if F is not None else nada for F in pontas]
        normal = np.max([nada, *(-s * (F @ eixo) for s, F in zip((1, -1), pontas) if F is not None)], axis=0)
        forca = []
        for m in dela:
            F, M, o = das_vigas[m.no]
            X, Y = m.prisma.R[:, 0], m.prisma.R[:, 1]
            braco = m.braco * float(np.cross(X, Y) @ m.prisma.R[:, 2])
            # com chapa entre a viga e o pilar, o momento é o da face dele, e não o da ponta da viga
            _s, _y, ate = pilar.local(m.centro)
            na_face = m.centro + (m.lado * max(m.lado * v for v in sm.alturas(pilar, _s)) - ate) / float(X @ z) * X
            forca.append((m.s, (F @ z) / 2 + m.qual * ((M + np.cross(o - na_face, F)) @ Y) / braco * float(X @ z)))
        ss = sorted(s for s, _f in forca)
        # as mesas quase na mesma altura, de duas vigas opostas, contam juntas; na viga baixinha, as duas mesas dela é que estão perto
        vaos = [(a, b) for a, b in pairwise(ss) if b - a > sm.JUNTO_DA_MESA] or [(ss[0], ss[-1])]
        solicitante = np.max([np.maximum(np.abs(corte[0] + sum((f for s, f in forca if s > c), nada)), np.abs(corte[1] + sum((f for s, f in forca if s <= c), nada)))
                              for c in ((a + b) / 2 for a, b in vaos)], axis=0)
        aco = self.v.aco(pilar)
        secao = min((self.v.secao(pilar, min(max(s, pilar.s0), pilar.s1)) for s in (ss[0], ss[-1])), key=lambda x: x.h)
        chapas = self._chapas(pilar, secao, ss, aco)
        feitas = [fl.cisalhamento_do_painel(secao, aco, float(q), float(n), chapas[0]) for q, n in zip(solicitante, normal)]
        k = max(range(len(feitas)), key=lambda k: feitas[k].aproveitamento)
        if feitas[k].ok:
            return Painel(*quem, sm.ATENDE, "", (feitas[k],), nomes[k])
        if chapas[1]:
            return Painel(*quem, sm.SEM_CONTA, REFORCADA, (), nomes[k])
        return Painel(*quem, sm.NAO_ATENDE, "", (feitas[k],), nomes[k])

    def _chapas(self, pilar, secao, ss: list[float], aco) -> tuple[float, bool]:
        """(a distância entre os enrijecedores que fecham o painel, ou infinito; se há chapa de reforço na alma ou enrijecedor diagonal)."""
        em_cima: dict[float, set] = {ss[0]: set(), ss[-1]: set()}
        reforco, a = False, ss[-1] - ss[0]
        for i in self.soldadas[pilar.id]:
            for c in self.v.prismas.get(i, ()):
                if c.nome:
                    continue
                s, y, _z = sm.meio_da_chapa(pilar, c)
                n = np.abs(c.R[:, 0] @ pilar.R)      # a normal da chapa nos eixos do pilar: ao longo, nas mesas, na alma
                altura = float(np.ptp(pilar.local(c.faces[0])[:, 2]))
                if n[0] > 0.95:
                    for alvo, lados in em_cima.items():
                        if abs(s - alvo) <= sm.JUNTO_DA_MESA and altura >= 0.95 * (secao.h - 2 * secao.tf) and \
                                fl.enrijecedor_do_painel(sm.largura_da_chapa(pilar, c), c.s1 - c.s0, secao, aco, a):
                            lados.add(bool(y > 0))
                elif ss[0] < s < ss[-1] and altura >= 0.5 * secao.h and abs(y) < secao.b / 2 and (n[1] > 0.95 or n[1] < 0.05 and n[0] > 0.20):
                    reforco = True
        fechado = all(len(lados) == 2 for lados in em_cima.values())
        return (a if fechado else fl.SEM_ENRIJECEDOR), reforco


def verificar(v: sm.Verificador, checar=None) -> list[Painel]:
    """Um painel por nó de pilar que recebe viga engastada na mesa. `v`: o das soldas, com os esforços do pórtico."""
    return _Paineis(v).todos(checar)


def nomes(edificio, x: Painel) -> tuple[str, str]:
    """(pilar, vigas)."""
    de = {i: o.nome for i, (_t, o) in ps.pecas(edificio).items()}
    return de.get(x.pilar, ""), " e ".join(dict.fromkeys(de.get(i, "") for i in x.vigas))


def resumo(lista: list[Painel]) -> str:
    """«4 nós atendem, 1 não atende»."""
    n = {s: sum(x.situacao == s for x in lista) for s in (sm.ATENDE, sm.NAO_ATENDE, sm.SEM_CONTA)}
    texto = {sm.ATENDE: ("nó atende", "nós atendem"), sm.NAO_ATENDE: ("não atende", "não atendem"), sm.SEM_CONTA: ("não verificado", "não verificados")}
    return ", ".join(f"{n[s]} {texto[s][n[s] != 1]}" for s in n if n[s])
