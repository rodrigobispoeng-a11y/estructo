"""MET.25f: o cisalhamento do painel de alma do pilar entre as mesas das vigas engastadas nele (NBR 8800:2024, 5.7.7; D-3417), com a
chapa de reforço e o enrijecedor diagonal que ele tem (5.7.7.2 e 5.7.7.3; D-3419). MET.25h: a força de cada mesa das vigas no pilar sem enrijecedor na
altura dela (5.7.2 a 5.7.6; D-3923). MET.25i: com a mesa da mísula (D-3925) e a chapa de topo do pilar (D-3924). Sem Qt.

O painel recebe a força das mesas das vigas e o cortante do pilar. Corta-se o pilar entre duas mesas seguidas: o cortante ali é o do trecho de cima
mais a força das mesas acima do corte ou, por baixo, o do trecho de baixo mais a das mesas abaixo dele. Vale o maior dos dois."""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, replace
from itertools import pairwise

import numpy as np

from estructo.aco import cordoes as cd
from estructo.aco import forcas_localizadas as fl
from estructo.aco import ligacoes as lig
from estructo.aplicacoes import chapa_de_reforco as cr
from estructo.aplicacoes import diagonal_do_painel as dp
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import misula_no_pilar as mp
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf

SO_EM_I = "a 5.7.7 vale para pilar I ou H"
CHAPA, UM_LADO, CURTA, SOLTA, VAZADA, LONGE = cr.CHAPA, cr.UM_LADO, cr.CURTA, cr.SOLTA, cr.VAZADA, cr.LONGE
DIAGONAL = "enrijecedor diagonal"
INCOMPLETO = "não vai de uma mesa da viga à outra em toda a altura da alma"
SEM_SOLDA = "a solda dele no pilar não encosta"
SEM_MEDIDAS = "não tem a largura e a espessura mínimas da 5.7.9.5"
SO_INSTABILIDADE = "a norma só a aceita contra a instabilidade da alma (5.7.6.4), e aqui a força passa de outro limite"
OUTRA_CHAPA = "há uma chapa de través na altura da mesa da viga que não é enrijecedor entre as mesas do pilar nem a chapa de topo dele"
OUTRO_USO = "o enrijecedor ou a chapa de topo na altura da mesa da viga recebe também outra peça, e a força da mesa não entra na conta da solda dele"
VIGA_SOLTA = "há enrijecedor na altura da mesa da viga, mas a viga não está presa ao pilar no modelo ou chega a mais de 20° da perpendicular, e a força dele não se conhece"
MISULA = "há junto desta mesa chapa de canto, nervura ou mísula sem mesa ou sem solda no pilar, e a força da viga chega a ele também por ela"
CONTENCAO = "a força passa da flambagem lateral da alma (5.7.5) com o pilar destravado só nas pontas: contenha a mesa oposta no nó ou ponha enrijecedores dos dois lados"
FORA_DO_PORTICO = "a viga ou o pilar não está no pórtico"
FORA_DA_ALMA = "a viga não está centrada na alma do pilar"
NO_MESMO_NO = 0.60               # m, do nó da viga ao nó do pilar no pórtico
NO_PILAR = sm.POR_CIMA
RETA = 0.70                      # cosseno: até 45° da mesa do pilar a barra leva momento a ele pelas mesas; daí em diante é diagonal


@dataclass(frozen=True)
class ForcaNaMesa:
    """A força das mesas das vigas no pilar, na altura de uma delas, onde não há enrijecedor."""
    vigas: tuple[str, ...]                           # ids
    nivel: float                                     # m
    situacao: str
    motivo: str = ""
    conferencia: lig.Conferencia | None = None
    caso: str = ""
    reforco: fl.Reforco | None = None                # a chapa, só quando a alma sozinha não resiste
    da_misula: bool = False                          # a mesa é a da mísula

    @property
    def pendente(self) -> bool:
        return self.situacao in (sm.NAO_ATENDE, sm.SEM_CONTA)

    @property
    def aproveitamento(self) -> float | None:
        return self.conferencia.aproveitamento if self.conferencia else None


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
    reforcos: tuple[fl.Reforco, ...] = ()            # só quando a alma sozinha não resiste
    mesas: tuple[ForcaNaMesa, ...] = ()              # de baixo para cima

    @property
    def geral(self) -> str:
        """A pior situação do nó: a do cisalhamento, que é a `situacao`, e as das forças das mesas."""
        return min((self.situacao, *(m.situacao for m in self.mesas)), key=sm.SITUACOES.index)

    @property
    def pendente(self) -> bool:
        return self.geral in (sm.NAO_ATENDE, sm.SEM_CONTA)

    @property
    def aproveitamento(self) -> float | None:
        return max((c.aproveitamento for c in self.conferencias), default=None)


def _gravidade(x: Painel | ForcaNaMesa) -> tuple:
    return sm.SITUACOES.index(x.situacao), -(x.aproveitamento or 0.0)


def _juntas(paineis) -> tuple[ForcaNaMesa, ...]:
    """As forças dos dois trechos do pilar emendado no nó: em cada altura, a pior."""
    saida: list[ForcaNaMesa] = []
    for m in sorted((m for x in paineis for m in x.mesas), key=_gravidade):
        if not any(abs(m.nivel - q.nivel) <= sm.JUNTO_DA_MESA for q in saida):
            saida.append(m)
    return tuple(sorted(saida, key=lambda m: m.nivel))


class _Paineis:
    def __init__(self, v: sm.Verificador) -> None:
        self.v, self.e, self.esforcos = v, v.e, v.esforcos
        self.linha, self.mesmos = v.linhas
        self.pontas = [(i, k, f) for i, ps_ in v.prismas.items() if i not in self.linha for k, p in enumerate(ps_) if p.nome for f in (0, 1)]
        self.onde = np.array([p.origem + (p.s0 if f == 0 else p.s1) * p.R[:, 0] for i, k, f in self.pontas for p in (v.prismas[i][k],)]).reshape(-1, 3)
        self.alcance = np.array([0.15 + pf.perfil(v.prismas[i][k].nome).h / 1000 for i, k, _f in self.pontas])
        self.dimensionadas = self._da_calculadora()
        self.diagonais: dict[str, tuple[str, str]] = {}       # chapa: (situação, motivo) das soldas dela (MET.38f3)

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
                        saida[linha] = [y for y in saida[linha] if y not in iguais] + [replace(min((x, *iguais), key=_gravidade), vigas=tuple(dict.fromkeys(i for y in (*iguais, x) for i in y.vigas)),
                                                                                                                  mesas=_juntas((x, *iguais)))]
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
    def _da_viga(self, m, casos=()):
        """(combinações, F, M, ponto) da ação da viga na face do pilar; None se ela não está no pórtico, e vazio se é rotulada."""
        p = m.prisma
        X = p.R[:, 0] * (1 if m.no[2] == 0 else -1)
        Y, Z = p.R[:, 1], np.cross(X, p.R[:, 1])
        # o ponto fica na reta que o pórtico usa, a do eixo lançado
        o = p.origem + float((m.centro - p.origem) @ p.R[:, 0]) * p.R[:, 0]
        lido = self.esforcos._na_ponta(lp.Ponta(m.no[0], tuple(o), tuple(X), tuple(Y), tuple(Z)), casos=casos)  # noqa: SLF001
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

    def _do_pilar(self, pilar, barras, s: float, sentido: int, casos=()):
        """(combinações, F, M, ponto) da ação do trecho do pilar para cima (1) ou para baixo (−1) de `s`; None se ele acaba ali."""
        eixo, ali = pilar.R[:, 0], s + 0.005 * sentido
        for i, a, b in barras:
            u, w = sorted((float(pilar.local(a)[0]), float(pilar.local(b)[0])))
            if u <= ali <= w:
                X, Y = sentido * eixo, pilar.R[:, 1]
                o = a + (s - float(pilar.local(a)[0])) * eixo
                lido = self.esforcos._na_ponta(lp.Ponta(i, tuple(o), tuple(X), tuple(Y), tuple(np.cross(X, Y))), casos=casos)  # noqa: SLF001
                if lido is None:
                    return None
                eixos = np.array([X, Y, np.cross(X, Y)])
                return lido[0], lido[1][:, :3] @ eixos, lido[1][:, 3:] @ eixos, o
        return None

    # -- o painel
    def _um(self, pilar, mesas) -> Painel | None:
        """None se nenhuma viga leva momento ao pilar, ou se a calculadora já dimensionou o nó inteiro."""
        com_misula, mesas = mesas, self.v.mesas(pilar, list(dict.fromkeys(m.no for m in mesas)), RETA, com_misula=False)       # o painel não conta com ela (D-3417)
        uma = {m.no: m for m in mesas}
        lidas = {no: self._da_viga(m) for no, m in uma.items()}
        rigidas = [no for no, x in lidas.items() if x is None or x]
        if not rigidas:
            return None
        if self._na_calculadora(pilar, rigidas):
            self._anotar(pilar, [m.s for m in mesas], sm.SEM_ESFORCO, dp.NA_CALCULADORA)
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
        casos = self.esforcos.posicoes([*((no[0], uma[no].centro) for no in rigidas),
                                        *((i, pilar.origem + s * pilar.R[:, 0]) for i in {i for i, _a, _b in barras} for s in (cima, baixo))])
        if casos:                                    # o nó se equilibra com a carga concentrada na mesma posição em todas as peças
            lidas |= {no: self._da_viga(uma[no], casos) for no in rigidas}
        trechos = [self._do_pilar(pilar, barras, cima, 1, casos), self._do_pilar(pilar, barras, baixo, -1, casos)]
        nomes, valores = self.v.alinhar([*(lidas[no] for no in rigidas), *(x for x in trechos if x is not None)])
        z, eixo, nada = pilar.R[:, 2], pilar.R[:, 0], np.zeros(len(nomes))
        das_vigas = dict(zip(rigidas, valores))
        resto = iter(valores[len(rigidas):])
        pontas = [next(resto)[0] if x is not None else None for x in trechos]
        corte = [F @ z if F is not None else nada for F in pontas]
        normal = np.max([nada, *(-s * (F @ eixo) for s, F in zip((1, -1), pontas) if F is not None)], axis=0)

        def da_mesa(m) -> np.ndarray:
            """No sentido da altura da seção do pilar."""
            F, M, o = das_vigas[m.no]
            X = m.prisma.R[:, 0]
            # com chapa entre a viga e o pilar, o momento é o da face dele, e não o da ponta da viga
            _s, _y, ate = pilar.local(m.centro)
            na_face = m.centro + (m.lado * max(m.lado * v for v in sm.alturas(pilar, _s)) - ate) / float(X @ z) * X
            return m.parte_n * (F @ z) + m.do_momento(F, M, o, na_face) * float(X @ z)
        forca = [(m.s, da_mesa(m)) for m in dela]
        ss = sorted(s for s, _f in forca)
        # as mesas quase na mesma altura, de duas vigas opostas, contam juntas; na viga baixinha, as duas mesas dela é que estão perto
        vaos = [(a, b) for a, b in pairwise(ss) if b - a > sm.JUNTO_DA_MESA] or [(ss[0], ss[-1])]
        solicitante = np.max([np.maximum(np.abs(corte[0] + sum((f for s, f in forca if s > c), nada)), np.abs(corte[1] + sum((f for s, f in forca if s <= c), nada)))
                              for c in ((a + b) / 2 for a, b in vaos)], axis=0)
        aco = self.v.aco(pilar)
        # na altura variável a alma é mais curta numa ponta do painel e mais esbelta na outra: vale a pior das duas
        secoes = sorted((self.v.secao(pilar, min(max(s, pilar.s0), pilar.s1)) for s in ((ss[0], ss[-1]) if pilar.secao1 else ss[:1])), key=lambda x: x.h)
        a = max(self._enrijecedores(pilar, x, ss, aco) for x in secoes)

        def pior(reforcos=()):
            feitas = [(fl.cisalhamento_do_painel(x, aco, float(q), float(n), a, reforcos), k) for k, (q, n) in enumerate(zip(solicitante, normal)) for x in secoes]
            conta, k = max(feitas, key=lambda x: x[0].aproveitamento)
            return conta, nomes[k]
        c, caso = pior()
        das_mesas, nas_chapas = self._forcas_nas_mesas(pilar, [(m, da_mesa(m)) for m in com_misula if m.no in rigidas], nomes)
        reforcos = () if c.ok else self._reforcos(pilar, secoes[0], ss, dela, nas_chapas)
        if any(x.vrd for x in reforcos):
            c, caso = pior(reforcos)
        dela_ = next((x for x in reforcos if x.nome == DIAGONAL), None)
        if dela_ is not None and not dela_.vrd:
            self._anotar(pilar, ss, sm.SEM_ESFORCO if c.ok else sm.SEM_CONTA, dp.SEM_ELA if c.ok else dp.RECUSADA.format(dela_.motivo))
        else:
            self._anotar(pilar, ss, sm.SEM_ESFORCO, dp.SEM_ELA if dela_ is None else dp.NO_QUADRO)
        return Painel(*quem, sm.ATENDE if c.ok else sm.NAO_ATENDE, "", (c,), caso, reforcos, das_mesas)

    # -- a força de cada mesa (D-3923)
    def _forcas_nas_mesas(self, pilar, dela, nomes) -> tuple[tuple[ForcaNaMesa, ...], bool]:
        """A força das mesas em cada altura do pilar em que não há enrijecedor, e se alguma delas conta com a chapa de reforço. `dela`: cada mesa com a
        força dela, no sentido da altura da seção do pilar."""
        saida, com_chapa, niveis = [], False, []
        for m, f in sorted(dela, key=lambda x: x[0].s):
            if not niveis or m.s - niveis[-1][0][0].s > sm.JUNTO_DA_MESA:
                niveis.append([])
            niveis[-1].append((m, f))
        for nivel in niveis:
            mesas = [m for m, _f in nivel]
            s = sum(m.s for m in mesas) / len(mesas)
            if not self._no_trecho(pilar, s) and any(self._no_trecho(q, float(q.local(pilar.origem + s * pilar.R[:, 0])[0]))
                                                     for i in self.mesmos[self.linha[pilar.id]] for q in self.v.prismas.get(i, ())):
                continue                             # fica com o trecho emendado de cima ou de baixo; a mesa que passa do topo do pilar conta na ponta dele
            T = {lado: sum((lado * f for m, f in nivel if m.lado == lado), np.zeros(len(nomes))) for lado in (1, -1)}
            if max(np.abs(t).max() for t in T.values()) < sm.MIUDO:
                continue
            feita, usa = self._na_altura(pilar, mesas, s, T, nomes)
            com_chapa |= usa
            if feita is not None:
                saida.append(replace(feita, vigas=tuple(dict.fromkeys(m.no[0] for m in mesas)), nivel=float((pilar.origem + s * pilar.R[:, 0])[2]),
                                     da_misula=any(m.da_misula for m in mesas)))
        return tuple(saida), com_chapa

    @staticmethod
    def _no_trecho(pilar, s: float) -> bool:
        return pilar.s0 - NO_PILAR <= s <= pilar.s1 + NO_PILAR

    def _na_altura(self, pilar, mesas, s: float, T, nomes) -> tuple[ForcaNaMesa | None, bool]:
        """A força numa altura (None se a solda do enrijecedor dali já a verifica) e se a chapa de reforço conta nela."""
        limites, _motivo = self.v.resistencias(pilar, mesas, T, so_a_alma=True)
        # o par que passa da alma sozinha usa a chapa, tenha enrijecedor ou não
        reforco = cr.na_instabilidade(self.v, pilar, s, min(m.tf for m in mesas), {m.no for m in mesas})
        soma = reforco.vrd if reforco else 0.0
        pares = [(abs(float(t)), next((x.rd for x in r.todos if x.item == "5.7.6"), math.inf)) for lado in T for t, r in zip(T[lado], limites[lado]) if r is not None]
        falta = any(f > rd - soma for f, rd in pares)
        usa = falta and soma > 0

        def sem_conta(por_que: str) -> tuple[ForcaNaMesa, bool]:
            return ForcaNaMesa((), 0.0, sm.SEM_CONTA, por_que), usa
        dali = [(c, onde) for c, (onde, _y, _z), n in cr.soldadas(self.v, pilar) if n[0] > 0.95 and any(self.v.na_altura(pilar, c, m) for m in mesas)]
        if levam := [c for c, _onde in dali if sm.entre_as_mesas(pilar, c)] or [c for c, _onde in dali if self.v.tampa(pilar, c)]:
            if not all({m.no for m in mesas} <= {m.no for m in self.v.mesas_no(pilar, c)} for c in levam):
                return sem_conta(VIGA_SOLTA)
            if not all([self.v.verifica_a_mesa(pilar, c) for c in levam]):
                return sem_conta(OUTRO_USO)
            return sem_conta(MISULA) if any(mp.sem_conta(self.v, pilar, m) for m in mesas) else (None, usa)
        if any(self._de_traves(pilar, c, onde) for c, onde in dali):
            return sem_conta(OUTRA_CHAPA)
        if all(r is None for lado in T for r in limites[lado]):
            return sem_conta(FORA_DA_ALMA)
        if any(mp.sem_conta(self.v, pilar, m) for m in mesas):
            return sem_conta(MISULA)
        # a ligação dimensionada em «Ligações do projeto» já tem o pilar; se falta nela a viga oposta, ela não está em `dimensionadas`
        prontos = {lado for lado in T if all((m.no[0], pilar.id) in self.dimensionadas for m in mesas if m.lado == lado)}
        if prontos == set(T):
            return None, usa
        feitas, lateral = [], False
        for lado, forca in T.items():
            for k, (t, r) in enumerate(zip(forca, limites[lado])):
                if r is None or lado in prontos:
                    continue
                q, f = r.sem("5.7.5"), abs(float(t))
                feitas.append((f / q.rd, k, lig.Conferencia(q.nome[:1].upper() + q.nome[1:], q.item, f, q.rd, "kN", passos=reforco.passos if reforco and q.item == "5.7.6" else ())))
                lateral |= "5.7.5" in r.superados(f)
        _u, k, c = max(feitas, key=lambda x: x[0])
        if reforco is not None:
            # outro limite, que não o da alma comprimida pelas duas mesas: a norma não aceita a chapa contra ele
            reforco = reforco if falta else fl.Reforco(CHAPA, motivo=SO_INSTABILIDADE) if not c.ok else None
        if c.ok and lateral:
            return ForcaNaMesa((), 0.0, sm.SEM_CONTA, CONTENCAO, None, nomes[k], reforco), usa
        return ForcaNaMesa((), 0.0, sm.ATENDE if c.ok else sm.NAO_ATENDE, "", c, nomes[k], reforco), usa

    @staticmethod
    def _de_traves(pilar, c, s: float) -> bool:
        """Se a chapa cobre a alma do pilar, e não só a face de fora de uma mesa, como a de ligação."""
        (v0, v1), z = sm.alturas(pilar, s), pilar.local(c.faces[0])[:, 2]
        return z.min() < (v0 + v1) / 2 < z.max()

    def _enrijecedores(self, pilar, secao, ss: list[float], aco) -> float:
        """m, a distância entre os enrijecedores que fecham o painel, ou infinito."""
        em_cima: dict[float, set] = {ss[0]: set(), ss[-1]: set()}
        a = ss[-1] - ss[0]
        for c, (s, y, _z), n in cr.soldadas(self.v, pilar):
            altura = float(np.ptp(pilar.local(c.faces[0])[:, 2]))
            if n[0] > 0.95:
                tampa = self.v.tampa(pilar, c)
                if tampa:                            # só o que está entre as mesas do pilar
                    z, (v0, v1) = pilar.local(c.faces[0])[:, 2], sm.alturas(pilar, s)
                    altura = min(float(z.max()), v1 - secao.tf) - max(float(z.min()), v0 + secao.tf)
                for alvo, lados in em_cima.items():
                    if abs(s - alvo) <= sm.JUNTO_DA_MESA and altura >= 0.95 * (secao.h - 2 * secao.tf) and \
                            fl.enrijecedor_do_painel(max(self.v.largura_do_enrijecedor(pilar, c), 1e-6), c.s1 - c.s0, secao, aco, a):
                        lados |= {True, False} if tampa else {bool(y > 0)}
        return a if all(len(lados) == 2 for lados in em_cima.values()) else fl.SEM_ENRIJECEDOR

    # -- o reforço do painel (D-3419)
    def _reforcos(self, pilar, secao, ss: list[float], dela, nas_chapas: bool) -> tuple[fl.Reforco, ...]:
        """Um por tipo de reforço que o painel tem. `nas_chapas`: as de reforço também levam a força das mesas."""
        achados: dict[str, list[tuple[bool, fl.Reforco]]] = {CHAPA: [], DIAGONAL: []}
        for c, y, p, nome in self._no_painel(pilar, secao.h, ss):
            try:
                vrd, passos = cr.no_cortante(cr.medir(self.v, pilar, c, [ss[0], ss[-1]]), nas_chapas) if nome == CHAPA else self._diagonal(pilar, c, p, secao, ss, dela)
                achados[nome].append((bool(y > 0), fl.Reforco(nome, vrd, passos=passos)))
            except cd.SemConta as motivo:
                achados[nome].append((bool(y > 0), fl.Reforco(nome, motivo=str(motivo))))
        return tuple(r for nome, x in achados.items() if (r := cr.dos_dois_lados(nome, x)) is not None)

    def _no_painel(self, pilar, h: float, ss: list[float]):
        """(chapa, de que lado da alma, os cantos nos eixos do pilar, o tipo) das que reforçam a alma entre as alturas `ss`."""
        for c, (_s, y, _z), n in cr.soldadas(self.v, pilar):
            p = pilar.local(np.concatenate(c.faces[:2]))
            if p[:, 0].max() <= ss[0] or p[:, 0].min() >= ss[-1] or np.ptp(p[:, 2]) < 0.5 * h or not sm.entre_as_mesas(pilar, c):
                continue
            if nome := CHAPA if n[1] > 0.95 else DIAGONAL if n[1] < 0.05 and 0.20 < n[0] <= 0.95 else "":
                yield c, y, p, nome

    def _anotar(self, pilar, ss, situacao: str, motivo: str) -> None:
        """O que as soldas das diagonais deste painel, presas só no pilar, dizem; no pilar emendado no nó, vale o pior dos trechos."""
        for c, _y, _p, nome in self._no_painel(pilar, pf.perfil(pilar.nome).h / 1000, sorted(ss)):
            if nome == DIAGONAL and self.v._so_no_pilar(pilar, c) and self.diagonais.get(c.id, (sm.SEM_ESFORCO,))[0] != sm.SEM_CONTA:  # noqa: SLF001
                self.diagonais[c.id] = situacao, motivo

    def _diagonal(self, pilar, c, p, secao, ss, dela):
        """5.7.7.3: a chapa de través, de uma mesa da viga à outra."""
        if abs(p[:, 0].min() - ss[0]) > sm.JUNTO_DA_MESA or abs(p[:, 0].max() - ss[-1]) > sm.JUNTO_DA_MESA or np.ptp(p[:, 2]) < 0.95 * (secao.h - 2 * secao.tf):
            raise cd.SemConta(INCOMPLETO)
        b, t = sm.largura_da_chapa(pilar, c), c.s1 - c.s0
        if not all(x.ok for x in fl.medidas_do_enrijecedor(b, t, secao, max(m.b for m in dela), max(m.tf for m in dela))):
            raise cd.SemConta(SEM_MEDIDAS)
        nas_pontas = dp.pontas(self.v, pilar, c)      # em bisel, a penetração total está só nelas; a força entra por uma e sai pela outra
        solda = 2 * min(nas_pontas) + sum((0.0 if any(nas_pontas) else math.inf) if perna is None else min(cd.resistencia_do_metal_da_solda(g, perna, eletrodo) for g in grupos)
                    for grupos, perna, eletrodo in self.v.cordoes_no(pilar, c))
        if not solda:
            raise cd.SemConta(SEM_SOLDA)
        normal = c.R[:, 0] @ pilar.R                  # a componente dela ao longo do pilar é o cosseno do ângulo da chapa com a altura dele
        ao_longo = np.array([-normal[2], 0.0, normal[0]])
        comprimento = float(np.ptp(p @ ao_longo))
        b = min(b, self.v.largura_livre(c, pilar.R @ ao_longo))
        return fl.enrijecedor_diagonal(b, t, comprimento, abs(float(normal[0])), secao.tw, self.v.aco(c), solda)


def verificar(v: sm.Verificador, checar=None) -> list[Painel]:
    """Um painel por nó de pilar que recebe viga engastada na mesa. `v`: o das soldas, com os esforços do pórtico."""
    return _feitos(v, checar)[0]


def _feitos(v: sm.Verificador, checar=None) -> tuple[list[Painel], dict[str, tuple[str, str]]]:
    if v.paineis is None:
        x = _Paineis(v)
        v.paineis = x.todos(checar), x.diagonais
    return v.paineis


def das_diagonais(v: sm.Verificador) -> dict[str, tuple[str, str]]:
    """{chapa: (situação, motivo)} das diagonais da alma nos nós, para a solda delas."""
    try:
        return _feitos(v)[1]
    except (ArithmeticError, LookupError, ValueError, TypeError):      # sem o quadro, a solda fica «Não verificada»
        return {}


def nomes(edificio, x: Painel) -> tuple[str, str]:
    """(pilar, vigas)."""
    de = {i: o.nome for i, (_t, o) in ps.pecas(edificio).items()}
    return de.get(x.pilar, ""), " e ".join(dict.fromkeys(de.get(i, "") for i in x.vigas))


def resumo(lista: list[Painel]) -> str:
    """«4 nós atendem, 1 não atende»."""
    n = {s: sum(x.geral == s for x in lista) for s in (sm.ATENDE, sm.NAO_ATENDE, sm.SEM_CONTA)}
    texto = {sm.ATENDE: ("nó atende", "nós atendem"), sm.NAO_ATENDE: ("não atende", "não atendem"), sm.SEM_CONTA: ("não verificado", "não verificados")}
    return ", ".join(f"{n[s]} {texto[s][n[s] != 1]}" for s in n if n[s])
