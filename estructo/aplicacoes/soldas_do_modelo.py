"""MET.25b: a verificação das soldas lançadas no modelo, com os esforços do pórtico (D-3410 a D-3418, D-3920, D-3924, D-3925, D-3928, D-3929, D-4000 e D-4002 a D-4009, D-4390 a D-4393).
Sem Qt.

A força que passa por uma solda sai do equilíbrio do nó: tira-se a solda, e o que fica preso de um dos lados só pelos outros parafusos e soldas
recebe do pórtico as pontas das barras que terminam ali. A soma delas, levada ao centro dos cordões, é o esforço da solda. Quando há outro caminho
(o enrijecedor soldado no pilar e na placa), a estática não diz quanto vai por cada um: a ponta da barra leva a força inteira, e a chapa entre as
duas fica sem esforço, com a resistência do cordão à vista. As chapas dos dois lados da alma, da chapa de topo à barra, são um caminho só: os cordões
delas se verificam juntos, com a força inteira (D-4048)."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, replace
from functools import cached_property
from itertools import pairwise

import numpy as np

from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb
from estructo.aco import cordoes as cd
from estructo.aco import forcas_localizadas as fl
from estructo.aco import ligacoes as lig
from estructo.aco import ponta_inclinada as pi
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import de_perfil
from estructo.aplicacoes import diagonal_do_painel as dp
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ponta_rasgada as pr
from estructo.geometria import boca_de_lobo as bl
from estructo.geometria import chapa_na_curva as cc
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.ligacoes_modelo import dos_perfis, soldas_do_rasgo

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
NO_REFORCO = "a força do enrijecedor se confere na solda dele no pilar"
NA_ALMA = "a força da chapa de reforço se confere na alma do pilar, no quadro dos nós"
SEM_CORDAO = "falta o cordão que receberia a força da mesa da viga: o enrijecedor não encosta na mesa ou na alma do pilar"
UM_LADO_SO = "a norma pede o enrijecedor dos dois lados da alma do pilar (NBR 8800, 5.7), e falta o de um deles"
COM_ENRIJECEDOR = "os enrijecedores entre as mesas do pilar, na mesma altura, levam a força da mesa da viga"
SO_FECHA = "a chapa de topo só fecha o pilar: a mesa da viga chega a mais de 50 mm dela, e nada mais se prende nela"
SEM_FORCA = "a barra chega sem força a esta ponta"
FORA_DO_PORTICO = "a barra não está no pórtico"
OUTRO_PILAR = "a mesa da viga chega à altura da chapa de topo, e a norma só dá a conta do enrijecedor no pilar I, H ou U"
DISPENSADO = "a mesa e a alma do pilar resistem sozinhas à força da mesa da viga"
DAS_DUAS = "a força da barra passa pelas chapas dos dois lados da alma, e os cordões delas foram verificados juntos"
COBERTA = "outra chapa cobre o canto onde estaria o cordão"
JUNTO_DA_MESA = 0.050            # m: o enrijecedor até aqui da mesa da viga recebe a força dela
CENTRADA = 0.010                 # m: até aqui do meio da alma, a força da mesa conta como centrada nela
PERTO_DA_PONTA = 0.30            # m: ou a altura do perfil; o que se prende até aí é da ponta da barra
POR_CIMA = 0.005                 # m: a viga que entra menos que isto na altura do pilar passa por cima ou por baixo dele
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


def _no_plano(p, chega):
    """O tubo redondo `p` pelo plano em que a viga `chega`, de duas mesas, o tangencia; as outras peças, como são."""
    if not (p.nome and chega.nome) or pf.perfil(p.nome).forma != "TC" or pf.perfil(chega.nome).forma not in ("I", "U", "TR", "Ue") or abs(chega.R[:, 0] @ p.R[:, 0]) > 0.71:
        return p
    ponta = min((chega.origem + s * chega.R[:, 0] for s in (chega.s0, chega.s1)), key=lambda q: float(np.linalg.norm(p.local(q)[1:])))
    if float(np.linalg.norm(p.local(ponta)[1:])) > pf.perfil(p.nome).h / 1000:      # passa longe dela, ou é o tubo que chega à viga
        return p
    # a que passa por cima da ponta do tubo, ou por baixo, se solda no topo dele, que é redondo mesmo; a que o entalha, `_contato` separa
    s = float(np.mean([p.local(ponta + chega.R @ np.array([0.0, *c]))[0] for c in (np.min(chega.secao, axis=0), np.max(chega.secao, axis=0))]))
    return (pa.tangente(p, chega.R[:, 0]) if p.s0 < s < p.s1 else None) or p


def na_curva(ligados, linhas, a, b) -> list[tuple]:
    """Os cordões da viga recortada na curva do tubo redondo, medidos no plano que o tangencia (`_no_plano`), levados à curva para o desenho; os outros, como são.
    `ligados`: `ligacoes_modelo.dos_perfis`."""
    for tubo, viga in ((a, b), (b, a)):
        if tubo.nome and not viga.nome and (da_chapa := cc.na_curva(viga, tubo, linhas)) is not None:
            return da_chapa
        if not (tubo.nome and viga.nome and pf.perfil(tubo.nome).forma == "TC") or (ligada := ligados.get(viga.id)) is None:
            continue
        boca = next((x for _a, *x in ligada.bocas if float(np.linalg.norm(tubo.local(x[0])[1:])) < 1e-3), None)
        if boca is None:
            continue
        fora = viga.R[:, 0] * (1.0 if float((np.array(boca[0]) - viga.origem - (viga.s0 + viga.s1) / 2 * viga.R[:, 0]) @ viga.R[:, 0]) > 0 else -1.0)
        saida = []
        for p, q in linhas:
            n = bl.PASSO if abs(float((np.subtract(q, p)) @ viga.R[:, 1])) > 0.01 else 1
            pontos = np.linspace(p, q, n + 1)
            try:
                pontos = pontos + np.outer(bl.ate_o_cilindro(pontos, fora, boca), fora)
            except bl.ForaDoTubo:
                pass
            saida += [(tuple(x), tuple(y)) for x, y in pairwise(pontos.tolist())]
        return saida
    return list(linhas)


@dataclass(frozen=True)
class _Mesa:
    """A mesa de uma viga, ou da mísula dela, que chega à mesa do pilar. A força dela é `parte_n`·N + `parte_m`·M, com M no `centro` (D-3925)."""
    no: tuple                        # a ponta da viga
    prisma: object
    lado: int                        # do pilar: 1 ou −1
    qual: int                        # 1 a de cima, −1 a de baixo, nos eixos da viga
    s: float                         # m, a altura dela no pilar
    centro: np.ndarray               # o meio da seção da viga ali ou, com mísula, o da seção com ela
    parte_n: float
    parte_m: float                   # 1/m: ±1 sobre a distância entre as duas mesas de fora
    tf: float                        # m
    b: float                         # m, a largura
    centrada: bool                   # na alma do pilar
    soldada: bool                    # a viga direto no pilar, sem chapa no meio
    da_misula: bool = False

    def do_momento(self, F: np.ndarray, M: np.ndarray, o: np.ndarray, onde: np.ndarray | None = None) -> np.ndarray:
        """kN ao longo da viga, no sentido do eixo dela, da parcela do momento. `F` e `M`: a ação da viga no ponto `o`; `onde`: a seção em que ele conta, sem ela a do
        `centro`."""
        X, Y = self.prisma.R[:, 0], self.prisma.R[:, 1]
        direto = float(np.cross(X, Y) @ self.prisma.R[:, 2])
        return self.parte_m * direto * ((M + np.cross(o - (self.centro if onde is None else onde), F)) @ Y)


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
    s, y, z = pilar.local((chapa.faces[0] + chapa.faces[1]) / 2).T        # no plano do meio: a quina da diagonal grossa, cortada no esquadro, passa da mesa
    v0, v1 = np.array([alturas(pilar, float(x)) for x in s]).T            # na altura variável, cada canto com a mesa dali (D-3921)
    tf = pf.perfil(pilar.nome).tf / 2000             # meia espessura: a borda no esquadro entra um pouco na mesa inclinada
    if (z < v0 + tf).any() or (z > v1 - tf).any() or np.ptp(np.sign(y)[np.abs(y) > 0.001]) > 0:
        return 0
    return 1 if y.mean() > 0 else -1


def largura_da_chapa(pilar, chapa) -> float:
    """m, na direção das mesas do pilar: a largura do enrijecedor."""
    return float(np.ptp(pilar.local(chapa.faces[0])[:, 1]))


def nivel_da_chapa(pilar, chapa, z: float) -> float:
    """m, onde o meio da chapa de través corta o pilar, na altura `z` da seção dele: na chapa inclinada muda de uma mesa à outra."""
    n, (s, _y, zc) = chapa.R[:, 0] @ pilar.R, meio_da_chapa(pilar, chapa)
    return float(s - n[2] * (z - zc) / n[0])


SO_UMA_QUINA = "a chapa inclinada só toca a outra peça por uma quina, e a força dela nesse lugar ainda não se confere"


class Verificador:
    """`esforcos`: os do pórtico (`ligacoes_do_portico.Esforcos`), ou None para só medir os cordões."""

    def __init__(self, projeto, edificio, esforcos: lp.Esforcos | None = None) -> None:
        self.projeto, self.e, self.esforcos = projeto, edificio, esforcos
        self.todas = ps.pecas(edificio)
        self.prismas: dict[str, list] = defaultdict(list)
        self._acos: dict[str, object] = {}
        self._pontas: dict[tuple, tuple] = {}
        self._casos: tuple[str, ...] = ()            # as posições da carga concentrada em que se lê, e o que se leu: `nas_mesmas_posicoes`
        self._lidas: list[tuple] | None = None
        self._feitas: dict[tuple[str, str], SoldaVerificada] = {}
        self._tampas: dict[tuple, bool] = {}
        self._com_a_mesa: set[str] = set()           # os enrijecedores cuja solda traz a força da mesa da viga
        self.paineis: tuple | None = None            # o que `alma_do_pilar` já fez com estes esforços
        with pa.lendo(edificio):
            for p in cd.inteiros(pa.prismas(edificio)):
                self.prismas[p.id].append(p)
            self._ligar()

    @cached_property
    def ligados(self) -> dict:
        """O que as ligações cortam de cada perfil."""
        return dos_perfis(self.e)

    @cached_property
    def linhas(self) -> tuple[dict, dict]:
        """({barra: o pilar inteiro}, {pilar inteiro: as barras dele}): o pilar emendado de prumo é um só (D-3180)."""
        linhas, mesmos = bm.linhas_de_pilar(self.e), defaultdict(set)
        for i in (*(p.id for p in self.e.pilares), *linhas):
            mesmos[linhas.get(i, i)].add(i)
        return {i: q for q, ids in mesmos.items() for i in ids}, mesmos

    @cached_property
    def do_rasgo(self) -> set[str]:
        return soldas_do_rasgo(self.e)

    @cached_property
    def presas(self) -> dict[str, set]:
        """As peças soldadas em cada uma."""
        saida = defaultdict(set)
        for s in self.e.soldas_metalicas:
            for a in s.ids:
                saida[a] |= set(s.ids) - {a}
        return saida

    @cached_property
    def pares(self) -> dict[str, set]:
        """As peças soldadas uma na outra, encostem ou não: a principal com cada secundária, e não as secundárias entre si."""
        saida = defaultdict(set)
        for s in self.e.soldas_metalicas:
            for i in s.secundarias:
                saida[s.principal].add(i)
                saida[i].add(s.principal)
        return saida

    @cached_property
    def juntas(self) -> dict[str, set]:
        """As peças que a solda prende de fato em cada uma: as outras da mesma solda, que não a tocam, não entram."""
        saida = defaultdict(set)
        for no, i in self.soldadas:
            saida[no[0]].add(i)
        return saida

    @cached_property
    def contatos(self) -> dict[str, list]:
        """{peça: [(prisma, prisma, regiões)]}: onde ela se solda."""
        saida = defaultdict(list)
        for _u, a, b, rs, _feito in (x for achados in self.das_soldas.values() for x in achados):
            for i in {a.id, b.id}:
                saida[i].append((a, b, rs))
        return saida

    @cached_property
    def nas_faces(self) -> dict[str, list]:
        """{peça: [(a outra, os pontos em que ela se solda, a normal) ou (a chapa, [o lugar do parafuso], None)]}: o que se prende em cada uma."""
        saida = defaultdict(list)
        for _u, a, b, rs, _feito in (x for achados in self.das_soldas.values() for x in achados):
            for x, y in ((a, b), (b, a)):
                saida[x.id] += [(y.id, np.array([r.ponto(q) for q in r.poligono.exterior.coords]), r.normal) for r in rs]
        for chapa, furos in self.parafusos_da.items():
            for ids, lugar, _d in furos:
                for i in set(ids) - {chapa}:
                    saida[i].append((chapa, np.array([lugar], float), None))
        return saida

    def extremos(self, pilar) -> tuple[float, float]:
        """As abscissas do pé e do topo do pilar inteiro, com as emendas."""
        linha, mesmos = self.linhas
        dele = [float(pilar.local(q.origem + s * q.R[:, 0])[0]) for i in mesmos.get(linha.get(pilar.id), {pilar.id}) for q in self.prismas.get(i, ()) for s in (q.s0, q.s1)]
        return min(dele), max(dele)

    def ate_a_ponta(self, pilar, s: float, secao, ln: float) -> float:
        """m, da força em `s` à ponta do pilar. A emenda não é ponta, salvo se cai onde a força se espalha na alma (D-3923)."""
        pe, topo = self.extremos(pilar)
        no_trecho = min(s - pilar.s0, pilar.s1 - s)
        return no_trecho if no_trecho < 2.5 * (secao.tf + secao.raio) + ln / 2 else min(s - pe, topo - s)

    def tampa(self, pilar, chapa) -> bool:
        """Se a chapa é a de topo do pilar: soldada na ponta de cima dele, de través, por cima da alma e das mesas (D-3924)."""
        if chapa.nome or not pilar.nome or pilar.id not in self.juntas[chapa.id] or abs(chapa.R[:, 0] @ pilar.R[:, 0]) < 0.95:
            return False
        if (chapa.id, pilar.id, pilar.s0) not in self._tampas:
            em_cima = float(pilar.R[2, 0]) > 0
            ponta, fim = (pilar.s1, self.extremos(pilar)[1]) if em_cima else (pilar.s0, self.extremos(pilar)[0])
            passa = float(meio_da_chapa(pilar, chapa)[0]) - ponta
            self._tampas[chapa.id, pilar.id, pilar.s0] = abs(ponta - fim) < pa.CONTATO and (passa > 0) is em_cima and abs(pilar.R[2, 0]) > 0.5 and \
                any(r.na_ponta[0] for r in cd.regioes(pilar, chapa))
        return self._tampas[chapa.id, pilar.id, pilar.s0]

    def so_fecha(self, pilar, chapa) -> bool:
        """Se a chapa de topo não segura nada além do pilar, e as vigas dele chegam à mesa: a força do nó não passa por ela."""
        if not self.tampa(pilar, chapa) or self.juntas[chapa.id] - {pilar.id} or \
                len(self.de[chapa.id, next(k for k, q in enumerate(self.prismas[chapa.id]) if q is chapa)]) > 1:
            return False
        fora = float(np.sign(pilar.R[2, 0])) * (chapa.s1 - chapa.s0) / 2
        n = chapa.R[:, 0] * np.sign(chapa.R[:, 0] @ pilar.R[:, 0])
        de_fora = pilar.origem + pilar.R @ meio_da_chapa(pilar, chapa) + fora * n
        apoiada = any(abs(float((r.o - de_fora) @ n)) < pa.CONTATO for i, ps_ in self.prismas.items() if i not in (pilar.id, chapa.id) for q in ps_ for r in cd.regioes(chapa, q))
        return not apoiada and bool(self.chegam(pilar))

    def reforcos_de(self, pilar, chapa) -> list:
        """As chapas de reforço da alma do pilar em que a chapa de través está soldada (D-3926)."""
        if not pilar.nome or chapa.nome:
            return []
        return [q for i in sorted(self.juntas[chapa.id] & self.juntas[pilar.id]) for q in self.prismas.get(i, ()) if self._de_reforco(pilar, q)]

    @staticmethod
    def _de_reforco(pilar, q) -> bool:
        return bool(not q.nome and pilar.nome and abs(q.R[:, 0] @ pilar.R[:, 1]) > 0.95 and entre_as_mesas(pilar, q))

    def _so_no_pilar(self, pilar, chapa) -> bool:
        """Se a chapa e as que se prendem nela, por solda ou parafuso, não seguram nada além do pilar: a força de outra peça passaria por elas."""
        fila, vistas = [chapa.id], {chapa.id}
        while fila:
            i = fila.pop()
            for k in range(len(self.prismas[i])):
                for u in self.de.get((i, k), ()):
                    for no in (u.a, u.b):
                        if no[0] == pilar.id or no[0] in vistas:
                            continue
                        if len(no) != 2:                     # outra barra ou o concreto
                            return False
                        vistas.add(no[0])
                        fila.append(no[0])
        return True

    def _chapa_na_compressao(self, pilar, q) -> bool:
        """Se a chapa de reforço `q` também leva o par de forças que empurra as mesas em alguma altura dela (5.7.6.4): o cordão se divide (D-3922)."""
        from estructo.aplicacoes import chapa_de_reforco as cr
        ao_longo = pilar.local(np.concatenate(q.faces[:2]))[:, 0]
        todas = [m for m in self.chegam(pilar) if ao_longo.min() < m.s < ao_longo.max()]
        for m in todas:
            grupo = [x for x in todas if abs(x.s - m.s) <= JUNTO_DA_MESA]
            if len({x.lado for x in grupo}) < 2:
                continue
            if (lidas := self._alinhadas([x.no for x in grupo])) is None:
                return True
            T = self._nas_faces(pilar, grupo, lidas)[1]
            juntas = (T[1] < 0) & (T[-1] < 0)
            if not juntas.any() or (reforco := cr.na_instabilidade(self, pilar, m.s, min(x.tf for x in grupo), {x.no for x in grupo})) is None:
                continue
            limites, _motivo = self.resistencias(pilar, grupo, T)
            for lado, forca in T.items():
                for t, r, par in zip(forca, limites[lado], juntas):
                    if par and (r is None or any(x.item == "5.7.6" and abs(float(t)) > x.rd - reforco.vrd for x in r.todos)):
                        return True
        return False

    @staticmethod
    def _nas_faces(pilar, mesas, lidas) -> tuple[dict, dict]:
        """A força das mesas em cada face do pilar, por combinação: o vetor e o que ele puxa (+) ou empurra (−)."""
        nomes, valores = lidas
        inteiras = {1: np.zeros((len(nomes), 3)), -1: np.zeros((len(nomes), 3))}
        for m, (F, M, o) in zip(mesas, valores):
            inteiras[m.lado] += np.outer(m.parte_n * (F @ m.prisma.R[:, 0]) + m.do_momento(F, M, o), m.prisma.R[:, 0])
        return inteiras, {lado: lado * (F @ pilar.R[:, 2]) for lado, F in inteiras.items()}

    def _nas_chapas_de_reforco(self, pilar, chapa, mesas: list[_Mesa], F: np.ndarray) -> list[tuple]:
        """[(conferências, combinação)] da força `F` que o enrijecedor entrega à alma, quando ele nasce na chapa de reforço: a solda entre os dois e a própria
        chapa, que a leva às mesas (D-3926)."""
        from estructo.aplicacoes import chapa_de_reforco as cr
        saida = []
        nos = {m.no for m in mesas}
        ss = [m.s for m in self.chegam(pilar) if m.no in nos]
        for q in self.reforcos_de(pilar, chapa):
            acos = (self.aco(q), self.aco(chapa))
            for grupos, perna, eletrodo in self.cordoes_no(q, chapa):
                for g in grupos:
                    lista, k = cd.verificar(g, ps.TOTAL if perna is None else ps.FILETE, perna or 0.0, eletrodo, acos, F, 0.0 * F)
                    if lista:
                        saida.append((lista, k))
            try:
                vrd, passos = cr.no_cortante(cr.medir(self, pilar, q, [min(ss), max(ss)]), self._chapa_na_compressao(pilar, q))
            except cd.SemConta as motivo:
                raise cd.SemConta(f"a chapa de reforço em que o enrijecedor nasce {motivo}") from None
            modulo = np.linalg.norm(F, axis=1)
            k = int(modulo.argmax())
            saida.append(([lig.Conferencia("Chapa de reforço com a força do enrijecedor", "5.7.7.2", float(modulo[k]), vrd, "kN", passos=passos)], k))
        return saida

    def largura_do_enrijecedor(self, pilar, chapa) -> float:
        """m, da alma para fora, de cada lado; na chapa de topo, a do lado mais estreito, sem passar da mesa do pilar."""
        if not self.tampa(pilar, chapa):
            return largura_da_chapa(pilar, chapa)
        y, p = pilar.local(chapa.faces[0])[:, 1], pf.perfil(pilar.nome)
        return max(min(float(y.max()), float(-y.min()), p.b / 2000) - p.tw / 2000, 0.0)

    def _meias(self, pilar, chapa) -> list:
        """As duas partes da chapa de topo em cima do pilar, uma de cada lado da alma, no plano dela e já sem os furos."""
        from shapely.geometry import Polygon
        p, cheia, saida = pf.perfil(pilar.nome), self.cheia(chapa), []
        faces = alturas(pilar, float(meio_da_chapa(pilar, chapa)[0]))
        for k in (1, -1):
            cantos = [(k * y, z) for y, z in ((p.tw / 2000, faces[0]), (p.b / 2000, faces[0]), (p.b / 2000, faces[1]), (p.tw / 2000, faces[1]))]
            saida.append(cheia.intersection(Polygon([chapa.local(pilar.origem + pilar.R @ np.array([nivel_da_chapa(pilar, chapa, z), y, z]))[1:] for y, z in cantos])))
        return saida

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
                        no_rasgo = pr.regioes(self.ligados, a, b)
                        achado = (no_rasgo, a, b) if no_rasgo else dp.contato(self.e, s, a, b)
                        if achado is None:
                            continue
                        rs, a_, b_ = achado
                        try:
                            feito = self._descobertos(self._cordoes(a_, b_, s, rs), self._cobrem.get(frozenset((s.principal, i)), ()))
                            centro = feito[0].centro
                        except cd.SemConta as erro:
                            feito, centro = str(erro), rs[0].ponto(rs[0].poligono.centroid.coords[0])
                        onde = pr.na_ponta(a, b, no_rasgo) if no_rasgo else None          # o rasgo comprido ainda é a ponta do tubo
                        u = _Uniao(*(self._no(*x, centro if onde is None else onde) for x in ((s.principal, k), (i, q))), centro)
                        self.unioes.append(u)
                        achados.append((u, a, b, rs, feito))
                        self._da_uniao[id(u)] = s, i, feito
        self.parafusos_da: dict[str, list] = defaultdict(list)    # chapa → [(as peças do parafuso, o lugar, o diâmetro, m)]
        self.do_parafuso: dict[tuple, object] = {}                # lugar → o grupo dele
        for g in (g for g in self.e.parafusos_metalicos if not g.so_furo):
            d = fb.PARAFUSOS[g.diametro][0] / 1000
            for x, lugar in zip(pa.pegas(self.e, g), g.lugares):
                nos = []
                self.do_parafuso[tuple(lugar)] = g
                for i in x.ids:
                    ponto = np.array(x.cabeca) + np.array(g.direcao) * next((t0 + t1) / 2 for j, t0, t1 in x.trechos if j == i)
                    ks = [k for k, p in enumerate(self.prismas.get(i, ())) if p.trechos(ponto, g.direcao)]
                    nos += [self._no(i, k, ponto) for k in ks[:1]]
                if g.chumbador:
                    nos.append((CONCRETO,))
                for i in x.ids if not g.chumbador else ():
                    if any(not p.nome for p in self.prismas.get(i, ())):
                        self.parafusos_da[i].append((x.ids, lugar, d))
                self.unioes += [_Uniao(a, b, np.array(lugar, float)) for a, b in pairwise(nos)]
        # por ponta de barra: a viga contínua tem o mesmo id dos dois lados do pilar
        self.soldadas = {(x, y[0]) for achados in self.das_soldas.values() for u, *_ in achados for x, y in ((u.a, u.b), (u.b, u.a))}
        self.de = defaultdict(list)
        for u in self.unioes:
            self.de[u.a].append(u)
            self.de[u.b].append(u)

    @staticmethod
    def _contato(a, b):
        """(regiões, prisma, prisma); a barra lançada até o eixo da outra peça é medida na face dela. None se não se encostam. A viga no tubo redondo, no plano que o tangencia (D-4008)."""
        qa, qb = _no_plano(a, b), _no_plano(b, a)
        if qa is not a or qb is not b:
            tubo = qa if qa is not a else qb
            achado = Verificador._encosto(qa, qb)
            if achado and all(abs(float(r.normal @ tubo.R[:, 0])) < 0.3 for r in achado[0]):
                return achado
        # a chapa recortada na curva (D-4390) e a em pé, que ora dá numa faceta do tubo do desenho, ora na quina entre duas (D-4391)
        if (par := cc.no_plano(a, b) or cc.no_plano(a, b, False)) and (achado := Verificador._encosto(*par)):
            return achado
        return Verificador._encosto(a, b)            # sobre a ponta do tubo, a solda dá a volta nele, redondo

    @staticmethod
    def _encosto(a, b):
        achado = next(((rs, x, y) for x, y in ((cd.aparado(a, b), b), (a, cd.aparado(b, a)), (a, b)) if x is not None and y is not None and (rs := cd.regioes(x, y))), None)
        quinas = pi.regioes(a, b)
        return (quinas, a, b) if pi.no_lugar_de(achado[0] if achado else [], quinas) else achado

    def _cordoes(self, a, b, s: ps.SoldaMetalica, rs) -> list[cd.Grupo]:
        if s.tipo == ps.PARCIAL:
            raise cd.SemConta("penetração parcial sem a garganta efetiva")
        if rs[0].rasgada:
            return pr.grupos(a, b, s, rs)
        if rs[0].quina is not None:
            vizinhos = [p for i in sorted((self.presas[a.id] | self.presas[b.id]) - {a.id, b.id}) for p in self.prismas.get(i, ())]
            return pi.grupos(rs, s.tipo, s.lados, s.perna or cs.perna_minima(self.e, a.id, [b.id]), vizinhos, s.id in self.do_rasgo)
        return self.do_contato(a, b, s, rs)

    @staticmethod
    def do_contato(a, b, s: ps.SoldaMetalica, rs=None) -> list[cd.Grupo]:
        """Os cordões das faces que se encostam."""
        if s.tipo == ps.PARCIAL:
            raise cd.SemConta("penetração parcial sem a garganta efetiva")
        feito = cd.grupos(a, b, ps.DOIS_LADOS if s.tipo == ps.TOTAL else s.lados, rs)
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
    def ler(self, p: lp.Ponta, casos: tuple[str, ...] = ()):
        """`lp.Esforcos._na_ponta`, nas posições de `nas_mesmas_posicoes`, se for dentro dela."""
        self._anotar(p.peca, p.o)
        return self.esforcos._na_ponta(p, casos=self._casos or casos)  # noqa: SLF001

    def _anotar(self, peca: str, o) -> None:
        if self._lidas is not None:
            self._lidas.append((peca, tuple(o)))

    def nas_mesmas_posicoes(self, conta):
        """O resultado de `conta()`, que junta os esforços de várias peças de um nó: com a carga concentrada do piso, todas se leem com ela nos mesmos lugares (D-4123)."""
        self._lidas, self._casos = [], ()
        try:
            feito = conta()
            if self._lidas and (casos := self.esforcos.posicoes(self._lidas)):
                self._casos = casos
                feito = conta()
            return feito
        finally:
            self._lidas, self._casos = None, ()

    def _da_ponta(self, no: tuple, casos: tuple[str, ...] = ()):
        """(combinações, F, M, ponto) da ação do resto da barra na ponta dela, nos eixos do edifício; None se o pórtico não a tem. `casos`: as posições da carga
        concentrada (`lp.Esforcos.posicoes`)."""
        casos = self._casos or casos
        chave = (no, casos) if casos else no
        presos = np.mean([u.ponto for u in self.de[no]], axis=0)
        self._anotar(no[0], presos)                  # também a que já está lida
        if chave not in self._pontas:
            p = self.prismas[no[0]][no[1]]
            X = p.R[:, 0] * (1 if no[2] == 0 else -1)
            s = min(max(float(p.local(presos)[0]), p.s0), p.s1)
            o = p.origem + s * p.R[:, 0]
            Y, Z = p.R[:, 1], np.cross(X, p.R[:, 1])
            lido = self.ler(lp.Ponta(no[0], tuple(o), tuple(X), tuple(Y), tuple(Z)), casos)
            if lido is None:
                self._pontas[chave] = None
            else:
                nomes, v, rotulada = lido
                eixos = np.array([X, Y, Z])
                # a ponta rotulada gira onde ela se prende: no meio dos parafusos ou da solda da própria barra
                self._pontas[chave] = nomes, v[:, :3] @ eixos, 0.0 * v[:, 3:] if rotulada else v[:, 3:] @ eixos, presos if rotulada else o
        return self._pontas[chave]

    def _somar(self, pontas: list[tuple], centro: np.ndarray):
        """(combinações, F, M) das pontas juntas, com M no centro dado; None se falta uma no pórtico."""
        lidas = self._alinhadas(pontas)
        if lidas is None:
            return None
        nomes, valores = lidas
        return nomes, sum(F for F, _M, _o in valores), sum(M + np.cross(o - centro, F) for F, M, o in valores)

    def _alinhadas(self, pontas: list[tuple]):
        """(combinações, [(F, M, ponto)]) das pontas, todas nas mesmas combinações; None se falta uma no pórtico."""
        casos = self.esforcos.posicoes([(no[0], np.mean([u.ponto for u in self.de[no]], axis=0)) for no in pontas]) if len(pontas) > 1 else ()
        lidas = [self._da_ponta(no, casos) for no in pontas]
        return None if any(x is None for x in lidas) else self.alinhar(lidas)

    @staticmethod
    def alinhar(lidas: list[tuple]):
        """(combinações, [(F, M, ponto)]) do que se leu em cada ponta, (combinações, F, M, ponto), nas mesmas combinações."""
        # a mesma combinação pode aparecer duas vezes numa peça, e a da sucção local, a da escada, a do guarda-corpo e os sentidos da torção só em algumas: as outras pontas entram com a de base
        tabelas = []
        for nomes, F, M, o in lidas:
            conta: dict[str, int] = {}
            tabela = {}
            for k, n in enumerate(nomes):
                conta[n] = conta.get(n, -1) + 1
                tabela[n, conta[n]] = k
            tabelas.append((tabela, F, M, o))
        pares = lp._emparelhadas([t for t, *_ in tabelas])  # noqa: SLF001
        return [n for n, _k in pares], [(F[k], M[k], o) for k, (_t, F, M, o) in zip(([ks[i] for _n, ks in pares] for i in range(len(tabelas))), tabelas)]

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
    @staticmethod
    def na_altura(pilar, chapa, m: _Mesa) -> bool:
        """Se a chapa de través está na altura da mesa da viga, na face do pilar em que ela chega."""
        faces = alturas(pilar, m.s)
        return abs(nivel_da_chapa(pilar, chapa, faces[1] if m.lado > 0 else faces[0]) - m.s) <= JUNTO_DA_MESA

    def mesas_no(self, pilar, chapa) -> list[_Mesa]:
        """As mesas das vigas presas ao nó que chegam à mesa do pilar na altura da chapa. A viga apoiada em cima do pilar não chega à mesa dele."""
        return [m for m in self.chegam(pilar) if self.na_altura(pilar, chapa, m)]

    def chegam(self, pilar) -> list[_Mesa]:
        """Todas as mesas das vigas presas ao nó que cruzam a altura do pilar."""
        todas = self.mesas(pilar, (no for no in self.de if len(no) == 3 and no[2] != MEIO))
        dentro = {m.no for m in todas if m.s < pilar.s1 - POR_CIMA} & {m.no for m in todas if m.s > pilar.s0 + POR_CIMA}
        return [m for m in todas if m.no in dentro]

    def mesas(self, pilar, nos, reta: float = 0.94, com_misula: bool = True) -> list[_Mesa]:
        """As duas mesas de cada viga que chega à mesa do pilar, entre as pontas `nos` (peça, prisma, 0 ou 1), e as das mísulas dela (D-3925). `reta`: cosseno do maior
        ângulo com a perpendicular a ela."""
        from estructo.aplicacoes import misula_no_pilar as mp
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
            duas = [_Mesa(no, p, lado, qual, ali + v * por_v, p.origem + na_face * p.R[:, 0] + (v0 + v1) / 2 * p.R[:, 2], 0.5, qual / (v1 - v0 - dela.tf / 1000),
                          dela.tf / 1000, dela.b / 1000, abs(y) <= CENTRADA, (no, pilar.id) in self.soldadas)
                    for qual, v in ((1, v1 - dela.tf / 2000), (-1, v0 + dela.tf / 2000))]
            saida += mp.com_misulas(self, pilar, duas) if com_misula else duas
        return saida

    @staticmethod
    def secao(pilar, s: float):
        """A seção do pilar na abscissa `s`: na altura variável, com a altura que tem ali."""
        p = pf.perfil(pilar.nome)
        if not pilar.secao1:
            return de_perfil(p)
        v0, v1 = alturas(pilar, s)
        return de_perfil(replace(p, h=1000 * (v1 - v0), alturas=()))

    def resistencias(self, pilar, mesas: list[_Mesa], T: dict[int, np.ndarray], so_a_alma: bool = False) -> tuple[dict[int, list], str]:
        """{lado: por combinação, o `Limite` da mesa e da alma do pilar sem enrijecedor, ou None se nada se desconta} e por que não se desconta.
        `T`: a força das mesas em cada lado, positiva quando puxa o pilar. `so_a_alma`: sem a viga soldada direto na mesa, a tração tem o limite da alma."""
        from estructo.aplicacoes import chapa_de_reforco as cr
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
            secao, ln, destravado = self.secao(pilar, s), min(m.tf for m in daqui), inteiro
            ponta = self.ate_a_ponta(pilar, s, secao, ln)
            puxa = fl.na_tracao(secao, aco, ln, ponta) if all(m.soldada for m in daqui) else fl.escoamento_da_alma(secao, aco, ln, ponta) if so_a_alma else None
            reforco = cr.na_instabilidade(self, pilar, s, ln, {m.no for m in mesas}) if ((T[1] < 0) & (T[-1] < 0)).any() else None         # D-3922
            empurra = {par: fl.na_compressao(secao, aco, ln, ponta, destravado, par, reforco.vrd if reforco else 0.0) for par in (False, True)}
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
        aqui, tampa = meio(chapa), self.tampa(pilar, chapa)
        mesas = self.mesas_no(pilar, chapa)
        lidas = self._alinhadas([m.no for m in mesas]) if mesas else None
        if lidas is None:
            return None
        nomes = lidas[0]
        inteiras, T = self._nas_faces(pilar, mesas, lidas)
        limites, motivo = self.resistencias(pilar, mesas, T)
        forcas = {lado: F * np.array([1.0 if r is None else max(1.0 - r.rd / max(abs(t), 1e-9), 0.0) for r, t in zip(limites[lado], T[lado])])[:, None]
                  for lado, F in inteiras.items()}
        # os dois lados da alma dividem a força
        presas = {i for x in self.e.soldas_metalicas if pilar.id in x.ids for i in x.ids}            # cada lado pode estar numa solda
        de_traves = [q for x in sorted(presas) for q in self.prismas.get(x, ()) if not q.nome and abs(q.R[:, 0] @ pilar.R[:, 0]) > 0.95]
        largura = self.largura_do_enrijecedor(pilar, chapa)
        if tampa:
            if all(any(entre_as_mesas(pilar, q) and self.na_altura(pilar, q, m) for q in de_traves) for m in mesas):
                return COM_ENRIJECEDOR
            lados, parte = 2 if largura > 0 else 1, 1.0                                             # uma chapa só, com os cordões dos dois lados da alma
        else:
            lados = len({entre_as_mesas(pilar, q) for q in de_traves if abs(meio(q)[0] - aqui[0]) < 0.02} - {0})
            parte = 1.0 / max(lados, 1)
        acos = (self.aco(pilar), self.aco(chapa)) if s.principal == pilar.id else (self.aco(chapa), self.aco(pilar))
        faces, tf = alturas(pilar, aqui[0]), pf.perfil(pilar.nome).tf / 1000
        contato, na_tampa = {1: largura, -1: largura}, {1: [], -1: []}
        melhor = None
        no_reforco = not tampa and bool(self.reforcos_de(pilar, chapa))
        for g in grupos:
            por: dict[int, list] = {1: [], -1: [], 0: []}
            for c in g.cordoes:
                z = float(pilar.local((c.a + c.b) / 2)[2])
                por[1 if z >= faces[1] - tf - 0.005 else -1 if z <= faces[0] + tf + 0.005 else 0].append(c)
            for x in contato:
                if por[x]:                           # sem os recortes: onde há cordão
                    ys = [float(pilar.local(q)[1]) for c in por[x] for q in (c.a, c.b)]
                    contato[x] = min(contato[x], max(ys) - min(ys))
                    na_tampa[x] += ys
            for quais, F in (((1,), forcas[1]), ((-1,), forcas[-1]), ((1, -1), forcas[1] + forcas[-1])):
                cordoes = por[quais[0] if len(quais) == 1 else 0]
                if np.abs(F).max() < MIUDO:
                    continue
                if not cordoes and not (no_reforco and len(quais) == 2):
                    raise cd.SemConta(SEM_CORDAO)
                feitas = self._nas_chapas_de_reforco(pilar, chapa, mesas, parte * F) if no_reforco and len(quais) == 2 else \
                    [cd.verificar(cd.Grupo(cordoes, g.da_chapa), s.tipo, perna, s.eletrodo, acos, parte * F, 0.0 * F)]
                for lista, k in feitas:
                    if lista and (melhor is None or lista[0].aproveitamento > melhor[0][0].aproveitamento):
                        melhor = lista, k, max(quais, key=lambda lado: float(np.linalg.norm(forcas[lado][k])))  # noqa: B023
        if tampa:                                    # o lado da alma em que ela encosta menos na mesa; zero, se falta ali
            contato = {x: max(min(contato[x], min(max(ys), -min(ys)) - pf.perfil(pilar.nome).tw / 2000), 0.0) if ys else contato[x] for x, ys in na_tampa.items()}
        if melhor is None or melhor[0][0].sd < MIUDO:
            return DISPENSADO if max(np.abs(F).max() for F in inteiras.values()) >= MIUDO else None
        lista, k, lado = melhor
        limite = limites[lado][k]
        dela = [m for m in mesas if m.lado == lado]
        if not (feitas := self._do_proprio_enrijecedor(pilar, chapa, T, limites, contato, lados)):
            return DISPENSADO
        dele, governa = feitas
        caso = nomes[governa if dele[0].aproveitamento > lista[0].aproveitamento else k]
        medidas = fl.medidas_do_enrijecedor(largura, chapa.s1 - chapa.s0, self.secao(pilar, aqui[0]), max(m.b for m in dela),
                                            max(m.tf for m in dela))                         # 5.7.9.5 (D-3416)
        if limite is not None:
            passos = lig.Passo("Força da mesa", abs(float(T[lado][k])), "kN"), lig.Passo("Pilar sem enrijecedor", limite.rd, "kN")
            lista = [replace(c, passos=(*passos, *c.passos)) for c in lista]
        todas = sorted((*lista, *(c for c in dele if not c.disposicao)), key=lambda c: -c.aproveitamento)
        todas += [*medidas, *(c for c in dele if c.disposicao)]
        return todas, caso, f"{DA_MESA}: {motivo}" if limite is None else f"{DESCONTADA} ({limite.nome}, {limite.item})"

    def _da_misula(self, s, u: _Uniao, a, b, grupos: list[cd.Grupo], perna: float):
        """(conferências, caso, aviso) da solda de uma ponta da mesa da mísula (D-3929) ou da alma dela (D-4000), ou (situação, motivo); None se não é
        uma delas."""
        from estructo.aplicacoes import alma_da_misula as am
        from estructo.aplicacoes import misula_na_alma as na
        from estructo.aplicacoes import solda_da_misula as dm
        lida = dm.forca(self, a, b, u.ponto)
        if lida is None and (da_alma := am.forca(self, a, b)) is not None:
            if isinstance(da_alma, str):
                return SEM_CONTA, da_alma
            # atrás do cordão a alma segue até a mesa; na ponta em bico dela a medida daria quase zero, e quem limita é a parede da alma
            so_a_outra = (lambda f: (0.0, f[1])) if da_alma.alma is a else (lambda f: (f[0], 0.0))
            grupos = [cd.Grupo([*(replace(c, fundos=so_a_outra(c.fundos)) for c in g.cordoes), *da_alma.junto], g.da_chapa, g.aviso) for g in grupos]
            nomes, F, aviso = da_alma.nomes, da_alma.F, da_alma.aviso
            Ms = [da_alma.em(g.centro) for g in grupos]
            valores = da_alma.passos
        elif lida is None:
            return None
        elif isinstance(lida, str):
            return SEM_CONTA, lida
        else:
            nomes, F, no_eixo, cosseno = lida
            aviso, Ms = dm.DA_MISULA, [0.0 * F for _g in grupos]
            valores = dm.passos(no_eixo, cosseno)
        if np.abs(F).max() < MIUDO:
            return SEM_ESFORCO, SEM_FORCA
        try:
            feitas = [cd.com_as_combinacoes(g, s.tipo, perna, s.eletrodo, (self.aco(a), self.aco(b)), F, M) for g, M in zip(grupos, Ms)]
        except cd.SemConta as erro:
            return SEM_CONTA, str(erro)
        lista = max(feitas, key=lambda x: x[0][0].aproveitamento)
        # cada conferência com as forças da combinação que a governa
        prontas = [(replace(c, passos=(*(lig.Passo(nome, abs(float(x[k])), "kN") for nome, x in valores), *c.passos)), nomes[k]) for c, k in lista]
        try:                                         # na alma do pilar, ela mesma se dobra com a força das mesas (D-4002)
            if no_pilar := self.nas_mesmas_posicoes(lambda: na.conferir(self, a, b, u.ponto)):
                # a mesa não passa a força por igual à alma flexível: o esforço por metro sobe na largura que conta
                prontas = [(replace(c, sd=c.sd / no_pilar[2]) if c.unidade == "kN/m" else c, caso) for c, caso in prontas]
                prontas, aviso = sorted([*prontas, *no_pilar[0]], key=lambda x: -x[0].aproveitamento), "; ".join(x for x in (aviso, no_pilar[1]) if x)
        except cd.SemConta as erro:
            return SEM_CONTA, str(erro)
        return [c for c, _caso in prontas], prontas[0][1], aviso

    def _do_proprio_enrijecedor(self, pilar, chapa, T, limites, contato, lados: int) -> tuple[list[lig.Conferencia], int] | None:
        """A resistência e a altura da chapa do enrijecedor (NBR 8800, 5.7.9.1 a 5.7.9.4; D-3920), a força primeiro, e a combinação que a governa; None se
        o que passa do pilar é desprezível em cada mesa."""
        t, aco, aco_pilar = chapa.s1 - chapa.s0, self.aco(chapa), self.aco(pilar)
        s = float(meio_da_chapa(pilar, chapa)[0])
        secao, ponta = self.secao(pilar, s), min(s - pilar.s0, pilar.s1 - s)
        z = pilar.local(chapa.faces[0])[:, 2]
        altura, partes = float(np.ptp(z)), None
        if self.tampa(pilar, chapa):                 # só o que está entre as mesas, e a mais fraca das duas metades
            (v0, v1), partes = alturas(pilar, s), self._meias(pilar, chapa)
            altura = max(min(float(z.max()), v1 - secao.tf) - max(float(z.min()), v0 + secao.tf), 0.0)
        # a força tracionada sai para a alma pelo caminho: vale a seção até o meio da chapa, do lado da mesa que puxa
        para_fora = pilar.R[:, 2]
        puxada = {lado: self.largura_livre(chapa, lado * para_fora, 0.50, 0.85, partes) for lado in T}
        comprimida = self.largura_livre(chapa, para_fora, partes=partes)
        forcas, alturas_ = [], []
        for lado, forca in T.items():
            for k, (f, r) in enumerate(zip(forca, limites[lado])):
                sobra = abs(float(f)) - (r.rd if r is not None else 0.0)
                if sobra < MIUDO:
                    continue
                passou = None if r is None else r.superados(abs(float(f)))
                if lados < 2 and secao.forma == "I" and (passou is None or set(passou) - {"5.7.4", "5.7.6"}):
                    raise cd.SemConta(UM_LADO_SO)
                if contato[lado] <= 0:
                    raise cd.SemConta(UM_LADO_SO)
                if f > 0:
                    c = fl.tracao_do_enrijecedor(puxada[lado], min(contato[lado], puxada[lado]), t, aco, sobra / max(lados, 1))
                else:
                    b = min(comprimida, contato[lado]) if partes else comprimida
                    c = fl.compressao_do_enrijecedor(b, t, max(lados, 1), secao, min(aco, aco_pilar, key=lambda a: a.fy), abs(float(f)), ponta < secao.h)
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
        """O polígono da chapa no plano dela, sem os furos (os lançados e os dos parafusos) nem as aberturas."""
        from shapely.geometry import Point, Polygon
        from shapely.ops import unary_union
        dela = pa.com_os_oblongos(self.e, next(c for c in self.e.chapas_metalicas if c.id == chapa.id))
        return Polygon(dela.contorno).buffer(0).difference(unary_union([*(Point(x, y).buffer(d / 2000) for x, y, d in pa.furos_da_chapa(self.e, dela)),
                                                                        *map(Polygon, pa.contornos_dos_oblongos(dela))]))

    def largura_livre(self, chapa, ao_longo: np.ndarray, de: float = 0.15, ate: float = 0.85, partes: list | None = None) -> float:
        """m, a menor seção de material da chapa atravessada à direção `ao_longo` (do edifício), entre duas frações do comprimento dela: os recortes dos
        cantos ficam nas pontas e se veem no cordão. `partes`: a menor delas, em vez da chapa inteira."""
        from shapely.geometry import LineString
        eixo = chapa.R[:, 1:].T @ ao_longo
        eixo = eixo / np.linalg.norm(eixo)
        outro, menor = np.array([-eixo[1], eixo[0]]), []
        for poligono in partes or [self.cheia(chapa)]:
            if poligono.is_empty:
                return 0.0
            cantos = [p for g in getattr(poligono, "geoms", [poligono]) if g.geom_type == "Polygon" for p in g.exterior.coords] if partes else chapa.secao
            t = np.array(cantos) @ eixo
            menor += [poligono.intersection(LineString([x * eixo - 10 * outro, x * eixo + 10 * outro])).length for x in t.min() + np.ptp(t) * np.linspace(de, ate, 71)]
        return min(menor)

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
        if (s.id, i) not in self._feitas:
            self._feitas[s.id, i] = self._uma(s, i)
        return self._feitas[s.id, i]

    def verifica_a_mesa(self, pilar, chapa) -> bool:
        """Se a solda do enrijecedor no pilar leva a força da mesa da viga na conta, ou diz por que não a fez."""
        for s in self.e.soldas_metalicas:
            for i in s.secundarias:
                if {s.principal, i} == {pilar.id, chapa.id}:
                    self.uma(s, i)
        return chapa.id in self._com_a_mesa

    def _so_a_quina(self, a: str, b: str) -> bool:
        """Se as peças se tocam pela quina de uma chapa inclinada, num lugar que `_contato` não conta, como a parede do tubo."""
        return any(pi.regioes(p, q) for p in self.prismas.get(a, ()) for q in self.prismas.get(b, ()))

    def _uma(self, s: ps.SoldaMetalica, i: str) -> SoldaVerificada:
        quem = (s.principal, i)
        achados = self.das_soldas.get((s.id, i), [])
        if not achados:
            return SoldaVerificada(s.id, quem, SEM_CONTA, SO_UMA_QUINA if self._so_a_quina(s.principal, i) else "as duas peças não se encostam")
        from estructo.aplicacoes import mesas_no_tubo as mt
        achados = [(u, a, b, rs, mt.sem_o_da_folga(self, a, b, feito)) for u, a, b, rs, feito in achados]
        feitas = [self._no_contato(s, quem, *x) for x in achados]
        pior_ = min(feitas, key=lambda v: (SITUACOES.index(v.situacao), -(v.aproveitamento or 0.0)))
        return replace(pior_, linhas=tuple(x for _u, a, b, rs, feito in achados for x in na_curva(self.ligados, self._linhas(rs, feito, s.lados), a, b)))

    @staticmethod
    def _linhas(rs, feito, lados: str) -> list[tuple]:
        """Os cordões do contato; sem eles (penetração parcial, borda sem canto), o contorno do encosto ou a linha em que a borda inclinada toca."""
        if not isinstance(feito, str):
            pontos = [(c.a, c.b) for c in feito[0].cordoes]
        elif rs[0].quina is not None:
            pontos = pi.linhas(rs, lados)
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
        if (da_diagonal := dp.da_solda(self, a, b)) is not None:
            return sem(*da_diagonal)
        if (da_misula := self._da_misula(s, u, a, b, feito, perna)) is not None:
            return sem(*da_misula) if len(da_misula) == 2 else pronta(*da_misula)
        from estructo.aplicacoes import mesas_no_tubo as mt
        if (da_chapa := mt.da_solda(self, s, a, b, feito, perna)) is not None:
            return sem(*da_chapa) if len(da_chapa) == 2 else pronta(*da_chapa)
        pontas, texto = self._quem_passa(u, a, b, rs)
        com_as_outras, perna_do_corte = feito, perna
        duas = None
        if texto in (OUTRO_CAMINHO, FORCA_INTEIRA):
            try:
                duas = self._pelas_duas(u) if filete else None
            except cd.SemConta as erro:
                return sem(SEM_CONTA, str(erro))
            if duas is not None:
                pontas, texto = [duas[0]], DAS_DUAS
                com_as_outras = [cd.Grupo([*g.cordoes, *(c for cordoes, _p in duas[1] for c in cordoes)], g.da_chapa) for g in feito]
                perna_do_corte = min(perna, *(p for _c, p in duas[1]))
        pilar, chapa = (a, b) if a.nome else (b, a)                            # a peça principal da solda pode ser qualquer das duas
        if not pontas and texto == OUTRO_CAMINHO:                              # a chapa de topo soldada na alma leva a viga, com ou sem outra peça a uni-las (D-4005)
            from estructo.aplicacoes import misula_na_alma as na
            try:
                if (achada := na.viga_da_chapa_soldada(self, pilar, chapa)) is not None:
                    pontas, texto = [achada[0]], FORCA_INTEIRA
            except cd.SemConta as erro:
                return sem(SEM_CONTA, str(erro))
        # as chapas do nó presas só umas nas outras e no pilar não são outro caminho da força da viga (D-3926)
        if not pontas and self._de_reforco(pilar, chapa):
            texto = NA_ALMA if self._so_no_pilar(pilar, chapa) else texto
        elif not pontas and texto == OUTRO_CAMINHO:
            if chapa.nome == "" and self.reforcos_de(pilar, chapa):
                texto = NADA_PRESO if self._so_no_pilar(pilar, chapa) else texto
            elif any(self._de_reforco(p, r) and self._so_no_pilar(p, r) for r in (a, b) for i in self.juntas[r.id] for p in self.prismas.get(i, ())):
                texto = NO_REFORCO
        fecha = bool(pontas) and duas is None and self.so_fecha(pilar, chapa)
        if not pontas or fecha:
            try:
                da_mesa = self._do_enrijecedor(s, pilar, chapa, feito, perna) if fecha or texto == NADA_PRESO else None
                if da_mesa is not None:
                    self._com_a_mesa.add(chapa.id)
            except cd.SemConta as erro:
                self._com_a_mesa.add(chapa.id)
                return sem(SEM_CONTA, str(erro))
            if da_mesa is None and fecha and (perto := self.mesas_no(pilar, chapa)):
                if pf.perfil(pilar.nome).forma not in ("I", "U"):
                    return sem(SEM_CONTA, OUTRO_PILAR)
                return sem(SEM_CONTA, FORA_DO_PORTICO) if any(self._da_ponta(m.no) is None for m in perto) else sem(SEM_ESFORCO, SEM_FORCA)
            if da_mesa is None and (rs[0].quina is not None or dp.a_diagonal(self, a, b) is not None):         # a chapa inclinada quase sempre leva força, e aqui não se sabe quanta (D-3929)
                return sem(SEM_CONTA, texto)
            if da_mesa is None or isinstance(da_mesa, str):
                from estructo.aplicacoes import chapa_em_pe_no_tubo as ce
                from estructo.aplicacoes import misula_na_alma as na
                if da_mesa is None and texto in (OUTRO_CAMINHO, NADA_PRESO) and ce.leva_barra(self, a, b, rs):       # a parede leva força, e não se sabe quanta (D-4392)
                    return sem(SEM_CONTA, texto if texto == OUTRO_CAMINHO else ce.SEM_CAMINHO)
                if da_mesa is None and texto == NADA_PRESO:
                    texto = na.serve_a_alma(self, pilar, chapa) or texto
                return sem(SEM_ESFORCO, da_mesa or (SO_FECHA if fecha else texto))
            return pronta(*da_mesa)
        from estructo.aplicacoes import misula_na_alma as na
        acos, melhor, da_alma = (self.aco(a), self.aco(b)), None, []
        na_alma, recuo = None, np.zeros(3)
        try:                                         # na alma do pilar, ela se dobra e só parte da mesa conta (D-4003)
            if not rs[0].rasgada and (na_alma := self.nas_mesmas_posicoes(lambda: na.da_viga(self, u, a, b, rs))) is not None:
                da_alma = [*na_alma.da_alma, *na.das_mesas(self, na_alma, feito, s.tipo, perna, s.eletrodo, acos)]
                com_as_outras, texto = [na.grupo_que_conta(na_alma, g) for g in com_as_outras], "; ".join(x for x in (texto, na_alma.aviso) if x)
            from estructo.aplicacoes import chapa_em_pe_no_tubo as ce
            if (na_parede := self.nas_mesmas_posicoes(lambda: ce.conferir(self, s, a, b, rs, pontas, feito, perna))) is not None:
                da_alma += na_parede[0]
                texto = "; ".join(x for x in (texto, na_parede[1]) if x)
            if rs[0].rasgada and pr.na_ponta(a, b, rs) is not None:
                do_tubo, recuo = self.nas_mesmas_posicoes(lambda: pr.conferir(self, a, b, rs, pontas))
                da_alma += do_tubo
        except cd.SemConta as erro:
            return sem(SEM_CONTA, str(erro))
        for g in com_as_outras:
            soma = self._somar(pontas, g.centro - recuo)
            if soma is None:
                return sem(SEM_CONTA, FORA_DO_PORTICO)
            nomes, F, M = soma
            try:
                lista, k = cd.verificar(g, s.tipo, perna_do_corte, s.eletrodo, acos, F, M)
            except cd.SemConta as erro:
                return sem(SEM_CONTA, str(erro))
            if lista and (melhor is None or lista[0].aproveitamento > melhor[0][0].aproveitamento):
                melhor = lista, nomes[k]
        da_alma = [x for x in da_alma if x[0].sd >= MIUDO]
        if da_alma:
            piores = {c.titulo: (c, melhor[1]) for c in melhor[0]} if melhor else {}
            for c, caso in da_alma:
                if c.titulo not in piores or c.aproveitamento > piores[c.titulo][0].aproveitamento:
                    piores[c.titulo] = c, caso
            prontas = sorted(piores.values(), key=lambda x: (x[0].disposicao, -x[0].aproveitamento))
            return pronta([c for c, _caso in prontas], prontas[0][1], texto)
        if melhor is None:                           # penetração total de ponta a ponta: nada além da própria barra
            total = "penetração total: vale o metal-base, verificado com a barra"
            return sem(ATENDE, f"{total}; {na_alma.aviso}" if na_alma is not None and na_alma.aviso else total)
        lista, caso = melhor
        if lista[0].sd < MIUDO:
            return sem(SEM_ESFORCO, SEM_FORCA)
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
