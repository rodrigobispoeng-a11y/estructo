"""MET.25b: a verificação das soldas lançadas no modelo, com os esforços do pórtico (D-3410 a D-3418 e D-3920). Sem Qt.

A força que passa por uma solda sai do equilíbrio do nó: tira-se a solda, e o que fica preso de um dos lados só pelos outros parafusos e soldas
recebe do pórtico as pontas das barras que terminam ali. A soma delas, levada ao centro dos cordões, é o esforço da solda. Quando há outro caminho
(o enrijecedor soldado no pilar e na placa), a estática não diz quanto vai por cada um: a ponta da barra leva a força inteira, e a chapa entre as
duas fica sem esforço, com a resistência do cordão à vista. As chapas dos dois lados da alma, da chapa de topo à barra, são um caminho só: os cordões
delas se verificam juntos, com a força inteira (D-4048)."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, replace
from itertools import pairwise

import numpy as np

from estructo.aco import conjuntos_soldados as cs
from estructo.aco import cordoes as cd
from estructo.aco import forcas_localizadas as fl
from estructo.aco import ligacoes as lig
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import de_perfil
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
DA_MESA = "leva a força da mesa da viga, inteira"
SO_EM_I = "o desconto do que o pilar resiste sozinho vale para pilar I ou H"
FORA_DA_ALMA = "a viga não está centrada na alma do pilar, e o que ele resiste sozinho não se desconta"
SEM_SOLDA_DIRETA = "a mesa tracionada não está soldada no pilar, e o que ele resiste sozinho não se desconta"
DESCONTADA = "leva o que a força da mesa da viga passa da resistência do pilar sem enrijecedor"
SEM_CORDAO = "falta o cordão que receberia a força da mesa da viga: o enrijecedor não encosta na mesa ou na alma do pilar"
UM_LADO_SO = "a norma pede o enrijecedor dos dois lados da alma do pilar (NBR 8800, 5.7), e falta o de um deles"
DISPENSADO = "a mesa e a alma do pilar resistem sozinhas à força da mesa da viga"
DAS_DUAS = "a força da barra passa pelas chapas dos dois lados da alma, e os cordões delas foram verificados juntos"
COBERTA = "outra chapa cobre o canto onde estaria o cordão"
JUNTO_DA_MESA = 0.050            # m: o enrijecedor até aqui da mesa da viga recebe a força dela
CENTRADA = 0.010                 # m: até aqui do meio da alma, a força da mesa conta como centrada nela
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
    linhas: tuple = ()                               # MET.25e: ((x, y, z), (x, y, z)) de cada trecho, m, para o 3D

    @property
    def pendente(self) -> bool:
        return self.situacao in (NAO_ATENDE, SEM_CONTA)

    @property
    def aproveitamento(self) -> float | None:
        return max((c.aproveitamento for c in self.conferencias if not c.disposicao), default=None)


@dataclass
class _Uniao:
    """O que prende uma peça na outra: uma solda ou um parafuso, no ponto dado."""
    a: tuple
    b: tuple
    ponto: np.ndarray


@dataclass(frozen=True)
class _Mesa:
    """A mesa de uma viga que chega à mesa do pilar."""
    no: tuple                        # a ponta da viga
    prisma: object
    lado: int                        # do pilar: 1 ou −1
    qual: int                        # 1 a de cima, −1 a de baixo, nos eixos da viga
    s: float                         # m, a altura dela no pilar
    centro: np.ndarray               # o meio da seção da viga ali
    braco: float                     # m, entre os eixos das duas mesas
    tf: float                        # m
    b: float                         # m, a largura
    centrada: bool                   # na alma do pilar
    soldada: bool                    # a viga direto no pilar, sem chapa no meio


def alturas(p, s: float) -> tuple[float, float]:
    """m, os limites da seção do prisma na altura dela, na abscissa `s`."""
    v = np.array([c[1] for c in p.secao])
    if p.secao1:
        x = min(max((s - p.s0) / (p.s1 - p.s0), 0.0), 1.0)
        v = v * (1 - x) + np.array([c[1] for c in p.secao1]) * x
    return float(v.min()), float(v.max())


def meio_da_chapa(pilar, chapa) -> np.ndarray:
    """O meio da chapa, nos eixos do pilar."""
    u, v = np.mean(chapa.secao, axis=0)
    return pilar.local(chapa.origem + chapa.R @ np.array([(chapa.s0 + chapa.s1) / 2, u, v]))


def entre_as_mesas(pilar, chapa) -> int:
    """De que lado da alma a chapa está (1 ou −1); 0 se ela não está entre as mesas do pilar ou se atravessa a alma."""
    _s, y, z = pilar.local((chapa.faces[0] + chapa.faces[1]) / 2).T       # no plano do meio: a quina da diagonal grossa, cortada no esquadro, passa da mesa
    (v0, v1), perfil = alturas(pilar, float(meio_da_chapa(pilar, chapa)[0])), pf.perfil(pilar.nome)
    tf = perfil.tf / 2000                            # meia espessura: a borda no esquadro entra um pouco na mesa inclinada
    if z.min() < v0 + tf or z.max() > v1 - tf or np.ptp(np.sign(y)[np.abs(y) > 0.001]) > 0:
        return 0
    return 1 if y.mean() > 0 else -1


def largura_da_chapa(pilar, chapa) -> float:
    """m, na direção das mesas do pilar: a largura do enrijecedor."""
    return float(np.ptp(pilar.local(chapa.faces[0])[:, 1]))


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
        # as duas cantoneiras são a mesma barra: a força do pórtico é das duas juntas
        k = next(j for j, x in enumerate(self.prismas[ident]) if abs(x.s0 - p.s0) + abs(x.s1 - p.s1) < 1e-6 and np.allclose(x.origem, p.origem))
        s, L = float(p.local(ponto)[0]) - p.s0, p.s1 - p.s0
        zona = min(max(PERTO_DA_PONTA, pf.perfil(p.nome).h / 1000.0), L / 3)
        return ident, k, 0 if s <= zona else 1 if s >= L - zona else MEIO

    def _ligar(self) -> None:
        self.unioes: list[_Uniao] = []
        self._cobrem = self._chapas_por_cima()
        self._da_uniao: dict[int, tuple] = {}                     # id da união de solda → (solda, secundária, grupos ou o motivo)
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
                            feito = self._descobertos(self._cordoes(a_, b_, s), self._cobrem.get(frozenset((s.principal, i)), ()))
                            centro = feito[0].centro
                        except cd.SemConta as erro:
                            feito, centro = str(erro), rs[0].ponto(rs[0].poligono.centroid.coords[0])
                        u = _Uniao(self._no(s.principal, k, centro), self._no(i, q, centro), centro)
                        self.unioes.append(u)
                        achados.append((u, a, b, rs, feito))
                        self._da_uniao[id(u)] = s, i, feito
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
        # por ponta de barra: a viga contínua tem o mesmo id dos dois lados do pilar
        self.soldadas = {(x, y[0]) for achados in self.das_soldas.values() for u, *_ in achados for x, y in ((u.a, u.b), (u.b, u.a))}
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

    def _chapas_por_cima(self) -> dict[frozenset, list]:
        """{par de peças soldadas: as chapas soldadas nas duas}: uma delas pode estar onde passaria o cordão do par."""
        com = defaultdict(set)
        for s in self.e.soldas_metalicas:
            for i in s.secundarias:
                com[s.principal].add(i)
                com[i].add(s.principal)
        return {frozenset((s.principal, i)): chapas for s in self.e.soldas_metalicas for i in s.secundarias
                if (chapas := [p for x in sorted(com[s.principal] & com[i]) for p in self.prismas.get(x, ()) if not p.nome])}

    @staticmethod
    def _descobertos(feito: list[cd.Grupo], chapas) -> list[cd.Grupo]:
        """Os grupos sem os cordões que outra chapa cobre na metade ou mais do comprimento: ali não há canto para a solda (D-4048)."""
        if not chapas:
            return feito
        from shapely.geometry import Point, Polygon
        contornos = [Polygon(p.secao) for p in chapas]

        def coberto(c: cd.Cordao) -> bool:
            de_lado = np.cross(c.normal, (c.b - c.a) / c.comprimento)
            perto = [0.001 * (i * de_lado + j * c.normal) for i in (1, -1) for j in (1, -1)]

            def ali(q) -> bool:
                return any(p.s0 < s < p.s1 and k.contains(Point(y, z)) for p, k in zip(chapas, contornos) for s, y, z in (p.local(q + d) for d in perto))
            return sum(ali(c.a + x * (c.b - c.a)) for x in np.linspace(0.05, 0.95, 10)) >= 5
        saida = [g if len(ficam) == len(g.cordoes) else cd.Grupo(ficam, g.da_chapa, g.aviso) for g in feito
                 if (ficam := [c for c in g.cordoes if not coberto(c)])]
        if not saida:
            raise cd.SemConta(COBERTA)
        return saida

    def _pelas_duas(self, u: _Uniao) -> tuple[tuple, list[tuple]] | None:
        """(ponta da barra, [(cordões, perna)] das outras soldas do mesmo corte), se a solda é a das chapas dos dois lados da alma: elas ligam a ponta da
        barra a uma chapa, e os cordões na chapa, com os da própria barra que sobram, ou os na barra levam juntos a força."""
        for barra in (no for x in (u.a, u.b) for no in (x, *(n for w in self.de[x] for n in (w.a, w.b))) if len(no) == 3 and no[2] != MEIO):
            p = self.prismas[barra[0]][barra[1]]
            por_topo, meia_alma = defaultdict(set), pf.perfil(p.nome).tw / 2000

            def meio(q, p=p) -> np.ndarray:
                return p.local((q.faces[0] + q.faces[1]).mean(axis=0) / 2)

            def na_alma(q, p=p, meio=meio, meia_alma=meia_alma) -> bool:
                """A chapa está deitada na alma? A nervura na mesa não está."""
                s, y, z = meio(q)
                v0, v1 = alturas(p, s)
                return abs(q.R[:, 0] @ p.R[:, 1]) > 0.99 and abs(abs(y) - (q.s1 - q.s0) / 2 - meia_alma) <= pa.CONTATO and v0 < z < v1
            for no in {n for w in self.de[barra] for n in (w.a, w.b)}:
                if len(no) != 2 or not na_alma(self.prismas[no[0]][no[1]]):
                    continue
                outros = {n for w in self.de[no] for n in (w.a, w.b)} - {no, barra}
                if len(outros) == 1 and len(outro := next(iter(outros))) == 2:
                    por_topo[outro].add(no)
            for topo, chapas in por_topo.items():
                lados = {meio(self.prismas[c[0]][c[1]])[1] > 0 for c in chapas}
                cortes = [[w for w in self.de[topo] if {w.a, w.b} - {topo} <= {barra, *chapas}], [w for c in chapas for w in self.de[c] if barra in (w.a, w.b)]]
                corte = next((x for x in cortes if any(w is u for w in x)), None)
                if len(lados) < 2 or corte is None or any(id(w) not in self._da_uniao for w in corte):
                    continue
                outras = [self._da_uniao[id(w)] for w in corte if w is not u]
                if any(isinstance(feito, str) for *_, feito in outras):
                    raise cd.SemConta(next(feito for *_, feito in outras if isinstance(feito, str)))
                return barra, [(feito[0].cordoes, s.perna or cs.perna_minima(self.e, s.principal, [i])) for s, i, feito in outras]
        return None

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
        lidas = self._alinhadas(pontas)
        if lidas is None:
            return None
        nomes, valores = lidas
        return nomes, sum(F for F, _M, _o in valores), sum(M + np.cross(o - centro, F) for F, M, o in valores)

    def _alinhadas(self, pontas: list[tuple]):
        """(combinações, [(F, M, ponto)]) das pontas, todas nas mesmas combinações; None se falta uma no pórtico."""
        lidas = [self._da_ponta(no) for no in pontas]
        return None if any(x is None for x in lidas) else self.alinhar(lidas)

    @staticmethod
    def alinhar(lidas: list[tuple]):
        """(combinações, [(F, M, ponto)]) do que se leu em cada ponta, (combinações, F, M, ponto), nas mesmas combinações."""
        # a mesma combinação pode aparecer duas vezes numa peça, e a da sucção local só nas terças: as outras pontas entram com a de base
        tabelas = []
        for nomes, F, M, o in lidas:
            conta: dict[str, int] = {}
            tabela = {}
            for k, n in enumerate(nomes):
                conta[n] = conta.get(n, -1) + 1
                tabela[(n, conta[n])] = k
            tabelas.append((tabela, F, M, o))
        chaves = list(dict.fromkeys(c for t, *_ in tabelas for c in t))

        def linha(t, chave) -> int:
            nome, vez = chave
            base = nome.removesuffix(" com sucção local")
            return next(t[c] for c in ((nome, vez), (nome, 0), (base, vez), (base, 0)) if c in t)
        ks = [[linha(t, c) for c in chaves] for t, *_ in tabelas]
        return [n for n, _v in chaves], [(F[k], M[k], o) for k, (_t, F, M, o) in zip(ks, tabelas)]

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

    # -- o enrijecedor na mesa da viga (D-3413 a D-3415)
    def _mesas_no(self, pilar, s: float) -> list[_Mesa]:
        """As mesas das vigas presas ao nó que chegam à mesa do pilar na altura `s` dele."""
        return [m for m in self.mesas(pilar, (no for no in self.de if len(no) == 3 and no[2] != MEIO)) if abs(m.s - s) <= JUNTO_DA_MESA]

    def mesas(self, pilar, nos, reta: float = 0.94) -> list[_Mesa]:
        """As duas mesas de cada viga que chega à mesa do pilar, entre as pontas `nos` (peça, prisma, 0 ou 1). `reta`: cosseno do maior ângulo com a perpendicular a ela."""
        eixo, para_fora = pilar.R[:, 0], pilar.R[:, 2]
        perfil, saida = pf.perfil(pilar.nome), []
        for no in nos:
            if no[0] == pilar.id:
                continue
            p = self.prismas[no[0]][no[1]]
            dela = pf.perfil(p.nome)
            sai = p.R[:, 0] * (1 if no[2] == 0 else -1)
            _s, y, z = pilar.local(p.origem + (p.s0 if no[2] == 0 else p.s1) * p.R[:, 0])
            lado = 1 if sai @ para_fora > 0 else -1
            face, atras = max(lado * v for v in alturas(pilar, _s)), min(lado * v for v in alturas(pilar, _s))      # lançada até a face de fora, também chega
            if abs(sai @ para_fora) < reta or abs(p.R[:, 1] @ eixo) > 0.3 or dela.forma not in ("I", "U") or abs(y) > perfil.b / 2000 or \
                    not atras - 0.02 <= z * lado <= face + 0.15:
                continue
            # a seção da viga na face do pilar, ou na ponta dela, se há chapa no meio
            na_face = (p.s0 if no[2] == 0 else p.s1) + (lado * face - z) / float(p.R[:, 0] @ para_fora)
            na_face = min(max(na_face, p.s0), p.s1)
            v0, v1 = alturas(p, na_face)
            ali = float(pilar.local(p.origem + na_face * p.R[:, 0])[0])
            # a mesa da viga inclinada encontra a do pilar mais longe do eixo: v/cos
            por_v = float(p.R[:, 2] @ eixo) - float(p.R[:, 2] @ para_fora) * float(p.R[:, 0] @ eixo) / float(p.R[:, 0] @ para_fora)
            for qual, v in ((1, v1 - dela.tf / 2000), (-1, v0 + dela.tf / 2000)):
                aqui = ali + v * por_v
                saida.append(_Mesa(no, p, lado, qual, aqui, p.origem + na_face * p.R[:, 0] + (v0 + v1) / 2 * p.R[:, 2], v1 - v0 - dela.tf / 1000,
                                   dela.tf / 1000, dela.b / 1000, abs(y) <= CENTRADA, (no, pilar.id) in self.soldadas))
        return saida

    @staticmethod
    def secao(pilar, s: float):
        """A seção do pilar na abscissa `s`: na altura variável, com a altura que tem ali."""
        p = pf.perfil(pilar.nome)
        if not pilar.secao1:
            return de_perfil(p)
        v0, v1 = alturas(pilar, s)
        return de_perfil(replace(p, h=1000 * (v1 - v0), alturas=()))

    def _resistencias(self, pilar, mesas: list[_Mesa], T: dict[int, np.ndarray]) -> tuple[dict[int, list], str]:
        """{lado: por combinação, o `Limite` da mesa e da alma do pilar sem enrijecedor, ou None se nada se desconta} e por que não se desconta.
        `T`: a força das mesas em cada lado, positiva quando puxa o pilar."""
        sem = {lado: [None] * len(v) for lado, v in T.items()}
        if pf.perfil(pilar.nome).forma != "I":
            return sem, SO_EM_I
        if not all(m.centrada for m in mesas):
            return sem, FORA_DA_ALMA
        aco, motivo, saida = self.aco(pilar), "", dict(sem)
        # do pé ao topo, também se o perfil muda no caminho
        pontas = [float(pilar.local(p.origem + s * p.R[:, 0])[0]) for p in self.prismas[pilar.id] for s in (p.s0, p.s1)]
        inteiro = max(pontas) - min(pontas)
        for lado, forca in T.items():
            if not (daqui := [m for m in mesas if m.lado == lado]):
                continue
            s = min((m.s for m in daqui), key=lambda s: min(s - pilar.s0, pilar.s1 - s))
            secao = self.secao(pilar, s)
            ln, ponta, destravado = min(m.tf for m in daqui), min(s - pilar.s0, pilar.s1 - s), inteiro
            puxa = fl.na_tracao(secao, aco, ln, ponta) if all(m.soldada for m in daqui) else None
            empurra = {par: fl.na_compressao(secao, aco, ln, ponta, destravado, par) for par in (False, True)}
            saida[lado] = [puxa if t > 0 else empurra[bool(outro < 0)] for t, outro in zip(forca, T[-lado])]
            if puxa is None and (forca > 0).any():
                motivo = SEM_SOLDA_DIRETA
        return saida, motivo

    def _do_enrijecedor(self, s, pilar, chapa, grupos: list[cd.Grupo], perna: float):
        """(conferências, caso, aviso) do enrijecedor soldado entre as mesas do pilar, na altura da mesa da viga: o cordão da mesa recebe o que a
        força dela passa da resistência do pilar (NBR 8800, 5.7.9) e os da alma o levam a ela (AISC Design Guide 13, 4.3). Só o motivo, se o
        pilar resiste sozinho; None se não é esse o caso ou se o pórtico não tem a viga."""
        if not pilar.nome or chapa.nome or abs(chapa.R[:, 0] @ pilar.R[:, 0]) < 0.95 or pf.perfil(pilar.nome).forma not in ("I", "U"):
            return None

        def meio(p) -> np.ndarray:
            return meio_da_chapa(pilar, p)
        aqui = meio(chapa)
        mesas = self._mesas_no(pilar, aqui[0])
        lidas = self._alinhadas([m.no for m in mesas]) if mesas else None
        if lidas is None:
            return None
        nomes, valores = lidas
        inteiras = {1: np.zeros((len(nomes), 3)), -1: np.zeros((len(nomes), 3))}
        for m, (F, M, o) in zip(mesas, valores):
            X, Y = m.prisma.R[:, 0], m.prisma.R[:, 1]
            braco = m.braco * float(np.cross(X, Y) @ m.prisma.R[:, 2])
            inteiras[m.lado] += np.outer((F @ X) / 2 + m.qual * ((M + np.cross(o - m.centro, F)) @ Y) / braco, X)
        T = {lado: lado * (F @ pilar.R[:, 2]) for lado, F in inteiras.items()}
        limites, motivo = self._resistencias(pilar, mesas, T)
        forcas = {lado: F * np.array([1.0 if r is None else max(1.0 - r.rd / max(abs(t), 1e-9), 0.0) for r, t in zip(limites[lado], T[lado])])[:, None]
                  for lado, F in inteiras.items()}
        # os dois lados da alma dividem a força
        presas = {i for x in self.e.soldas_metalicas if pilar.id in x.ids for i in x.ids}            # cada lado pode estar numa solda
        pares = {entre_as_mesas(pilar, q) for x in sorted(presas) for q in self.prismas.get(x, ())
                 if not q.nome and abs(q.R[:, 0] @ pilar.R[:, 0]) > 0.95 and abs(meio(q)[0] - aqui[0]) < 0.02} - {0}
        parte = 1.0 / max(len(pares), 1)
        faces, tf = alturas(pilar, aqui[0]), pf.perfil(pilar.nome).tf / 1000
        contato = {1: largura_da_chapa(pilar, chapa), -1: largura_da_chapa(pilar, chapa)}
        melhor = None
        for g in grupos:
            por: dict[int, list] = {1: [], -1: [], 0: []}
            for c in g.cordoes:
                z = float(pilar.local((c.a + c.b) / 2)[2])
                por[1 if z >= faces[1] - tf - 0.005 else -1 if z <= faces[0] + tf + 0.005 else 0].append(c)
            for x in contato:
                if por[x]:                           # sem os recortes: onde há cordão
                    contato[x] = min(contato[x], float(np.ptp([pilar.local(q)[1] for c in por[x] for q in (c.a, c.b)])))
            for quais, F in (((1,), forcas[1]), ((-1,), forcas[-1]), ((1, -1), forcas[1] + forcas[-1])):
                cordoes = por[quais[0] if len(quais) == 1 else 0]
                if np.abs(F).max() < MIUDO:
                    continue
                if not cordoes:
                    raise cd.SemConta(SEM_CORDAO)
                lista, k = cd.verificar(cd.Grupo(cordoes, g.da_chapa), s.tipo, perna, s.eletrodo, (self.aco(pilar), self.aco(chapa)), parte * F, 0.0 * F)
                if lista and (melhor is None or lista[0].aproveitamento > melhor[0][0].aproveitamento):
                    melhor = lista, k, max(quais, key=lambda lado: float(np.linalg.norm(forcas[lado][k])))
        if melhor is None or melhor[0][0].sd < MIUDO:
            return DISPENSADO if max(np.abs(F).max() for F in inteiras.values()) >= MIUDO else None
        lista, k, lado = melhor
        limite = limites[lado][k]
        dela = [m for m in mesas if m.lado == lado]
        if not (feitas := self._do_proprio_enrijecedor(pilar, chapa, T, limites, contato, len(pares))):
            return DISPENSADO
        dele, governa = feitas
        caso = nomes[governa if dele[0].aproveitamento > lista[0].aproveitamento else k]
        medidas = fl.medidas_do_enrijecedor(largura_da_chapa(pilar, chapa), chapa.s1 - chapa.s0, self.secao(pilar, aqui[0]), max(m.b for m in dela),
                                            max(m.tf for m in dela))                         # 5.7.9.5 (D-3416)
        if limite is not None:
            passos = lig.Passo("Força da mesa", abs(float(T[lado][k])), "kN"), lig.Passo("Pilar sem enrijecedor", limite.rd, "kN")
            lista = [replace(c, passos=(*passos, *c.passos)) for c in lista]
        todas = sorted((*lista, *(c for c in dele if not c.disposicao)), key=lambda c: -c.aproveitamento)
        todas += [*medidas, *(c for c in dele if c.disposicao)]
        return todas, caso, f"{DA_MESA}: {motivo}" if limite is None else f"{DESCONTADA} ({limite.nome}, {limite.item})"

    def _do_proprio_enrijecedor(self, pilar, chapa, T, limites, contato, lados: int) -> tuple[list[lig.Conferencia], int] | None:
        """A resistência e a altura da chapa do enrijecedor (NBR 8800, 5.7.9.1 a 5.7.9.4; D-3920), a força primeiro, e a combinação que a governa; None se
        o que passa do pilar é desprezível em cada mesa."""
        t, aco, aco_pilar = chapa.s1 - chapa.s0, self.aco(chapa), self.aco(pilar)
        s = float(meio_da_chapa(pilar, chapa)[0])
        secao, ponta = self.secao(pilar, s), min(s - pilar.s0, pilar.s1 - s)
        altura = float(np.ptp(pilar.local(chapa.faces[0])[:, 2]))
        # a força tracionada sai para a alma pelo caminho: vale a seção até o meio da chapa, do lado da mesa que puxa
        para_fora = pilar.R[:, 2]
        puxada = {lado: self.largura_livre(chapa, lado * para_fora, 0.50, 0.85) for lado in T}
        comprimida = self.largura_livre(chapa, para_fora)
        forcas, alturas_ = [], []
        for lado, forca in T.items():
            for k, (f, r) in enumerate(zip(forca, limites[lado])):
                sobra = abs(float(f)) - (r.rd if r is not None else 0.0)
                if sobra < MIUDO:
                    continue
                passou = None if r is None else r.superados(abs(float(f)))
                if lados < 2 and secao.forma == "I" and (passou is None or set(passou) - {"5.7.4", "5.7.6"}):
                    raise cd.SemConta(UM_LADO_SO)
                if f > 0:
                    c = fl.tracao_do_enrijecedor(puxada[lado], min(contato[lado], puxada[lado]), t, aco, sobra / max(lados, 1))
                else:
                    c = fl.compressao_do_enrijecedor(comprimida, t, max(lados, 1), secao, min(aco, aco_pilar, key=lambda a: a.fy), abs(float(f)), ponta < secao.h)
                forcas.append((c, k))
                alturas_.append(fl.altura_do_enrijecedor(altura, secao, bool(f < 0), passou))
        if not forcas:
            return None
        pior_, k = max(forcas, key=lambda x: x[0].aproveitamento)
        # a tração e a compressão, cada uma na pior combinação dela
        outras = [max((c for c, _k in forcas if c.titulo == x), key=lambda c: c.aproveitamento) for x in dict.fromkeys(c.titulo for c, _k in forcas) if x != pior_.titulo]
        return [pior_, *outras, max(alturas_, key=lambda c: c.rd)], k

    def aco(self, prisma):
        nome = next(c.aco for c in self.e.chapas_metalicas if c.id == prisma.id) if not prisma.nome else \
            lp.aco_do_perfil(self.projeto, self.e, prisma.nome)
        if nome not in self._acos:
            self._acos[nome] = buscar_aco(nome)
        return self._acos[nome]

    def cordoes_no(self, pilar, chapa) -> list[tuple]:
        """[(grupos, perna ou None na penetração total, eletrodo)] das soldas entre a chapa e o pilar; `cd.SemConta` se uma delas não se mede."""
        saida = []
        for s in self.e.soldas_metalicas:
            for de, para in ((pilar.id, chapa.id), (chapa.id, pilar.id)):
                if s.principal != de or para not in s.secundarias:
                    continue
                for _u, a, b, _rs, feito in self.das_soldas[(s.id, para)]:
                    if a is not pilar and b is not pilar:
                        continue
                    if isinstance(feito, str):
                        raise cd.SemConta(feito)
                    saida.append((feito, None if s.tipo == ps.TOTAL else s.perna or cs.perna_minima(self.e, s.principal, [para]), s.eletrodo))
        return saida

    def cheia(self, chapa):
        """O polígono da chapa no plano dela, sem os furos (os lançados e os dos parafusos)."""
        from shapely.geometry import Point, Polygon
        from shapely.ops import unary_union
        dela = next(c for c in self.e.chapas_metalicas if c.id == chapa.id)
        return Polygon(dela.contorno).buffer(0).difference(unary_union([Point(x, y).buffer(d / 2000) for x, y, d in pa.furos_da_chapa(self.e, dela)]))

    def largura_livre(self, chapa, ao_longo: np.ndarray, de: float = 0.15, ate: float = 0.85) -> float:
        """m, a menor seção de material da chapa atravessada à direção `ao_longo` (do edifício), entre duas frações do comprimento dela: os recortes dos
        cantos ficam nas pontas e se veem no cordão."""
        from shapely.geometry import LineString
        eixo = chapa.R[:, 1:].T @ ao_longo
        eixo = eixo / np.linalg.norm(eixo)
        outro, poligono = np.array([-eixo[1], eixo[0]]), self.cheia(chapa)
        t = np.array(chapa.secao) @ eixo
        return min(poligono.intersection(LineString([x * eixo - 10 * outro, x * eixo + 10 * outro])).length for x in t.min() + np.ptp(t) * np.linspace(de, ate, 71))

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
        pior_ = min(feitas, key=lambda v: (SITUACOES.index(v.situacao), -(v.aproveitamento or 0.0)))
        return replace(pior_, linhas=tuple(x for _u, _a, _b, rs, feito in achados for x in self._linhas(rs, feito)))

    @staticmethod
    def _linhas(rs, feito) -> list[tuple]:
        """Os cordões do contato; sem eles (penetração parcial, borda sem canto), o contorno do encosto."""
        if not isinstance(feito, str):
            pontos = [(c.a, c.b) for c in feito[0].cordoes]
        else:
            pontos = [(r.ponto(a), r.ponto(b)) for r in rs for a, b in pairwise(r.poligono.exterior.coords)]
        return [(tuple(a.tolist()), tuple(b.tolist())) for a, b in pontos]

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

        def pronta(lista, caso: str, texto: str) -> SoldaVerificada:
            ok = all(c.ok for c in (*lista, *minima))
            return SoldaVerificada(s.id, quem, ATENDE if ok else NAO_ATENDE, "", (*lista, *minima), caso, avisos=(*avisos, *([texto] if texto else [])), **medidas)
        if self.esforcos is None:
            return sem(SEM_CONTA, SEM_PORTICO)
        pontas, texto = self._quem_passa(u, a, b, rs)
        com_as_outras, perna_do_corte = feito, perna
        if texto in (OUTRO_CAMINHO, FORCA_INTEIRA):
            try:
                duas = self._pelas_duas(u) if filete else None
            except cd.SemConta as erro:
                return sem(SEM_CONTA, str(erro))
            if duas is not None:
                pontas, texto = [duas[0]], DAS_DUAS
                com_as_outras = [cd.Grupo([*g.cordoes, *(c for cordoes, _p in duas[1] for c in cordoes)], g.da_chapa) for g in feito]
                perna_do_corte = min(perna, *(p for _c, p in duas[1]))
        if not pontas:
            try:
                da_mesa = self._do_enrijecedor(s, a, b, feito, perna) if texto == NADA_PRESO else None
            except cd.SemConta as erro:
                return sem(SEM_CONTA, str(erro))
            if da_mesa is None or isinstance(da_mesa, str):
                return sem(SEM_ESFORCO, da_mesa or texto)
            return pronta(*da_mesa)
        melhor = None
        for g in com_as_outras:
            soma = self._somar(pontas, g.centro)
            if soma is None:
                return sem(SEM_CONTA, "a barra não está no pórtico")
            nomes, F, M = soma
            try:
                lista, k = cd.verificar(g, s.tipo, perna_do_corte, s.eletrodo, (self.aco(a), self.aco(b)), F, M)
            except cd.SemConta as erro:
                return sem(SEM_CONTA, str(erro))
            if lista and (melhor is None or lista[0].aproveitamento > melhor[0][0].aproveitamento):
                melhor = lista, nomes[k]
        if melhor is None:                           # penetração total de ponta a ponta: nada além da própria barra
            return sem(ATENDE, "penetração total: vale o metal-base, verificado com a barra")
        lista, caso = melhor
        if lista[0].sd < MIUDO:
            return sem(SEM_ESFORCO, "a barra chega sem força a esta ponta")
        return pronta(lista, caso, texto)


def verificar(projeto, edificio, portico=None, checar=None) -> list[SoldaVerificada]:
    """Todas as soldas do edifício. `portico`: o resolvido (`execucao_global.portico_para_consulta`), ou None."""
    if not edificio.soldas_metalicas:
        return []
    return Verificador(projeto, edificio, lp.Esforcos(projeto, edificio, portico, checar) if portico is not None else None).todas_as_soldas(checar)


def com_os_perfis(projeto, edificio, portico, checar=None):
    """MET.25c: a verificação dos perfis do processamento global com a das soldas lançadas e a da alma dos pilares nos nós (MET.25f), numa leitura só do pórtico."""
    from estructo.aplicacoes import alma_do_pilar as ap
    esforcos = lp.Esforcos(projeto, edificio, portico, checar)
    r = esforcos.v.resultado()
    try:                                             # os perfis já verificados não se perdem por uma solda
        v = Verificador(projeto, edificio, esforcos)
        r.soldas = v.todas_as_soldas(checar)
    except (ArithmeticError, LookupError, ValueError, TypeError) as erro:
        r.avisos.append(f"As soldas do modelo e a alma dos pilares não foram verificadas: {erro}")
        return r
    try:
        r.paineis = ap.verificar(v, checar)
    except (ArithmeticError, LookupError, ValueError, TypeError) as erro:
        r.avisos.append(f"A alma dos pilares nos nós não foi verificada: {erro}")
    return r


def resumo(lista: list[SoldaVerificada]) -> str:
    """«12 soldas atendem, 1 não atende, 3 sem esforço»."""
    n = {s: sum(v.situacao == s for v in lista) for s in SITUACOES}
    texto = {ATENDE: ("atende", "atendem"), NAO_ATENDE: ("não atende", "não atendem"), SEM_CONTA: ("não verificada", "não verificadas"),
             SEM_ESFORCO: ("sem esforço", "sem esforço")}
    return ", ".join(f"{n[s]} {texto[s][n[s] != 1]}" for s in (ATENDE, NAO_ATENDE, SEM_CONTA, SEM_ESFORCO) if n[s]) or "Nenhuma solda"


def pior(lista: list[SoldaVerificada]) -> SoldaVerificada | None:
    return min(lista, key=lambda v: (SITUACOES.index(v.situacao), -(v.aproveitamento or 0.0)), default=None)
