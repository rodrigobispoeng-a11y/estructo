"""Verificação dos perfis de aço do edifício com os esforços do pórtico (MET.21, D-3075). Sem Qt.

Pilares por lance, vigas por vão e barras inteiras, pela NBR 8800:2024 (`barras`) e, nos dobrados, pela NBR 14762:2010 (`dobrados`).
Os esforços são os do pórtico elástico, com as combinações da NBR 8800 (Tabela 1) e os horizontais amplificados pelo γz no lugar do B2.
A flecha é a do vão em relação à reta entre os apoios, na combinação rara. Momento Mx no plano da alma, My no das mesas.
"""
from __future__ import annotations

import itertools
import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from functools import cached_property, lru_cache

import numpy as np

from estructo import criterios as cr
from estructo import resultados_grupos as rgp
from estructo.aco import altura_variavel as av
from estructo.aco import barras as ba
from estructo.aco import dobrados as do
from estructo.aco import monossimetricas as mono
from estructo.aco import pilar_trelicado as pt
from estructo.aco import torcao_barras as tb
from estructo.aco import torcao_do_portico as tp
from estructo.aco import torcao_ignorada
from estructo.aco.apoio_marinheiro import NO_CORRIMAO, OS_DOIS, SEM_MOMENTO, SOMA, SOMAS, NoPortico, somar
from estructo.aco.barra_carregada import K_FLAMBAGEM, BALANCO, Verificacao
from estructo.aco.guarda_corpo_no_portico import DoCorrimao
from estructo.aco.materiais import E, GAMA_A1, Aco
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import SecaoAco, na_altura, secao
from estructo.analitico import combinacoes as cm
from estructo.analitico.aco import MEIA_AREA
from estructo.analitico import desaprumo as dp
from estructo.analitico import vento, vento_cobertura, vento_paredes
from estructo.analitico.solver.snapshot import modulos_do_material
from estructo.criterios.catalogo.metalicas import NAS_PECAS
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.conjuntos_metalicos import banzos_de_pilar, fazem_de_pilar, pilares_trelicados
from estructo.modelo.elementos import trechos_do_pilar
from estructo.modelo.macros_escada import passo_dos_degraus
from estructo.unidades import formatar_grandeza

MOTIVOS = {"lance_pilar": "Pilar", "trecho_viga": "Viga", "barra_metalica": "Barra"}
SEM_TRAVAR = bm.PASSAM
COBERTURA = ("Terça", "Viga de cobertura", "Banzo", "Banzo inferior", "Diagonal", "Montante", *bm.FECHAMENTO)
NAS_TELHAS = ("Terça", bm.LONGARINA)         # levam a sucção local e contam com as linhas de corrente
RETA = 0.9995                                # cosseno: até cerca de 2° as barras seguem na mesma reta (D-3181)
RIGIDA = 10.0                                # I/L³ da viga que apoia sobre o da apoiada: ela fica com 10/11 da carga do meio do vão (D-3508)
FISSURADA = 0.4                              # NBR 6118:2023, 15.7.3: a inércia da viga de concreto que recebe a emenda
EMENDADA = "a barra está emendada em linha sem pilar na emenda: lance uma barra só"      # D-3730
BANZOS, ALMA = ("Banzo", "Banzo inferior"), ("Montante", "Diagonal")
LOCAL = " com sucção local"                    # no nome da combinação, só nas peças das telhas
PILAR_TRELICADO = "Pilar treliçado"
CURTO = 0.01                                 # m: a resistência do banzo sem flambagem da barra
SEGURA = 0.3                                 # cosseno: a barra da alma a menos disto do eixo da seção não segura a flambagem nele
GAMA_CONCRETO_NO_LOCAL = 1.35                # Tabela 1: peso próprio moldado no local, quando há laje no caso PP
MEDIA, GRANDE = 1.10, 1.40                   # 4.9.4: limites de Δ2/Δ1 da média e da grande deslocabilidade
REDUCAO_RIGIDEZ = 0.8                        # 4.9.7.1.2, na média deslocabilidade
NA_BORDA = 0.35                              # m: a peça a até isto da reta entre as pontas do X é a borda do painel
AXIAL_DE_VIGA = 0.05                         # abaixo disto a viga não é barra comprimida nem tracionada: sem limite de esbeltez
CRITERIO_DO_ACO = {pf.W_HP: "metalicas_perfil_w", pf.U_LAMINADO: "metalicas_perfil_u_l", pf.CANTONEIRA: "metalicas_perfil_u_l",
                   pf.TUBO_RETANGULAR: "metalicas_perfil_tubo", pf.TUBO_CIRCULAR: "metalicas_perfil_tubo",
                   pf.U_DOBRADO: "metalicas_perfil_dobrado", pf.UE_DOBRADO: "metalicas_perfil_dobrado",
                   pf.CAIXAO_U: "metalicas_perfil_dobrado", pf.CAIXAO_UE: "metalicas_perfil_dobrado",
                   **{f: "metalicas_perfil_u_l" for f in pf.DUPLA_CANTONEIRA.values()},
                   **{f: "metalicas_perfil_soldado" for f in (*pf.SOLDADO.values(), pf.VARIAVEL)}}
MX, MY, VY, VX = "Flexão no plano da alma (Mx)", "Flexão no plano das mesas (My)", "Cortante na alma", "Cortante nas mesas"
TORCAO = "Torção com flexão"


@dataclass(frozen=True)
class PerfilVerificado:
    elemento_id: str
    nome: str                               # "V1 vão 2", "P3 0,00 a 4,00", "B7"
    tipo: str                               # Pilar, Viga ou a função da barra
    perfil: str
    aco: str
    comprimento: float                      # m
    flambagem: tuple[float, float]          # KL em x e em y (m)
    destravado: float                       # Lb (m)
    barras: tuple[str, ...]                 # ids no pórtico
    local: str = ""                         # pavimento da viga
    verificacoes: tuple[Verificacao, ...] = ()      # da mais à menos solicitada; a esbeltez que atende fica por último
    motivo: str = ""                        # por que não foi verificada
    avisos: tuple[str, ...] = ()
    lances: tuple[tuple[str, int], ...] = ()        # do pilar: (planta, ocorrência) de cada lance por onde a peça passa

    banzos: tuple[str, ...] = ()            # do pilar treliçado inteiro: os ids dos banzos, que respondem por ele na tela

    @property
    def verificado(self) -> bool:
        return not self.motivo

    def e_de(self, elemento_id: str) -> bool:
        return elemento_id == self.elemento_id or elemento_id in self.banzos

    @property
    def aproveitamento(self) -> float | None:
        return self.verificacoes[0].aproveitamento if self.verificacoes else None

    @property
    def ok(self) -> bool:
        return self.verificado and all(v.ok for v in self.verificacoes)

    @property
    def situacao(self) -> str:
        return rgp.ATENDE if self.ok else rgp.NAO_ATENDE if self.verificado else rgp.SEM_DIMENSIONAMENTO


@dataclass
class ResultadoMetalicas:
    perfis: list[PerfilVerificado] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    soldas: list = field(default_factory=list)       # MET.25c: `aplicacoes.soldas_do_modelo.SoldaVerificada`, das lançadas no modelo
    paineis: list = field(default_factory=list)      # MET.25f: `aplicacoes.alma_do_pilar.Painel`, da alma do pilar entre as mesas das vigas

    @property
    def pendente(self) -> bool:
        """Há perfil, solda ou alma de pilar que não atende ou ficou sem verificação."""
        return bool(self.reprovados or self.sem_verificacao) or any(s.pendente for s in (*self.soldas, *self.paineis))

    @property
    def reprovados(self) -> list[PerfilVerificado]:
        return [p for p in self.perfis if p.verificado and not p.ok]

    @property
    def sem_verificacao(self) -> list[PerfilVerificado]:
        return [p for p in self.perfis if not p.verificado]

    def por_elemento(self) -> dict[str, float]:
        """O maior aproveitamento de cada elemento verificado."""
        saida: dict[str, float] = {}
        for p in self.perfis:
            if p.aproveitamento is not None:
                saida[p.elemento_id] = max(saida.get(p.elemento_id, 0.0), p.aproveitamento)
        return saida


# --- peças ----------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class _Vao:
    """O vão da linha entre dois apoios certos, ou o balanço além do último, quando `fim` é None. `trecho`: o que fica na peça (m); `desde`: a
    abscissa do apoio `inicio` nela, que pode cair fora; `L`: o vão, ou o comprimento do balanço."""
    inicio: object
    fim: object
    L: float
    desde: float
    trecho: tuple[float, float]


@dataclass(frozen=True)
class _PontaDaLinha:
    """O que a linha emendada passa de um lado da peça. `estacoes` e `alem` (m além da peça): os apoios de prumo que ela atravessa e, por último,
    a ponta. A linha que `passa` segue contínua por cima do apoio em que se mediu; a `sem_apoio` acaba em outra peça, que pode ser só carga; a
    `sem_pilar` não acaba num pilar nem num nó preso, como a da barra inteira."""
    estacoes: tuple
    alem: tuple[float, ...]
    solta: bool
    passa: bool
    sem_apoio: bool
    sem_pilar: bool


@dataclass
class _Peca:
    elemento: object
    tipo: str
    perfil: str
    barras: list                            # BarraAnalitica em ordem
    x: list[float]                          # abscissas dos nós (m), a partir de 0
    rotulo: str = ""
    lx: float = 0.0
    ly: float = 0.0
    trechos: list[tuple[float, float]] = field(default_factory=list)
    livre: str = ""                         # pontas sem apoio: "i", "j", "ij" ou ""
    apoios: tuple[float, ...] = ()          # D-3731: abscissas (m) dos pilares por onde a barra passa
    sem_pilar: str = ""                     # D-3731: as pontas "i" e "j" que não descansam num pilar nem num nó preso
    vaos: tuple[_Vao, ...] = ()             # D-3731: os da linha inteira que passam pela peça
    lances: tuple[tuple[str, int], ...] = ()
    lb: dict[int, float] = field(default_factory=dict)       # D-3509: trecho → Lb (m) de onde Cb = 1: a ponta livre e o que passa da peça
    motivo: str = ""                        # por que não dá para verificar
    duvida: bool = False                    # D-3508: chega à emenda uma peça que pode apoiá-la: a flecha também se mede na peça só
    linha: tuple = ()                       # D-3181: na emendada, a `_PontaDaLinha` de cada lado

    @property
    def L(self) -> float:
        return self.x[-1]

    @property
    def destravado(self) -> float:
        """O maior Lb."""
        return max(self.lb.get(k, b - a) for k, (a, b) in enumerate(self.trechos))


class _Pecas:
    """Junta as barras de aço do snapshot em pilares por lance, vigas por vão e barras."""

    def __init__(self, edificio, snap, eixos, nas_pecas: bool):
        self.ed, self.snap, self.eixos, self.nas_pecas = edificio, snap, eixos, nas_pecas
        self.xyz = {n.id: (n.x, n.y, n.z) for n in snap.nos}
        self.perfil = {s.id: perfil_da_secao(s) for s in snap.secoes}
        self.secoes = {s.id: s for s in snap.secoes}
        self.modulos = {m.id: modulos_do_material(m)[0] for m in snap.materiais}
        self.elementos = {e.id: e for e in (*edificio.pilares, *edificio.barras_metalicas,
                                            *(v for p in edificio.pavimentos for v in p.vigas))}
        self.grupo = {n: n for n in self.xyz}                    # nós ligados por elo rígido são um só
        for b in snap.barras:
            if b.tipo == "elo_rigido":
                self.grupo[self.raiz(b.no_i)] = self.raiz(b.no_j)
        self.chegam = defaultdict(list)
        for b in snap.barras:
            if b.tipo != "elo_rigido" and b.origem:
                for n in (b.no_i, b.no_j):
                    self.chegam[self.raiz(n)].append(b)
        self.apoiados = {self.raiz(v.no) for v in snap.vinculos}
        self.banzos_de_pilar, self.de_pilar = banzos_de_pilar(edificio), fazem_de_pilar(edificio)
        self.linhas = bm.linhas_de_pilar(edificio)                # D-3180
        self.dos_degraus = passo_dos_degraus(edificio)            # D-3631
        self.emendadas: list[str] = []
        self._apoiam: dict = {}

    def raiz(self, n: str) -> str:
        while self.grupo[n] != n:
            self.grupo[n] = self.grupo[self.grupo[n]]
            n = self.grupo[n]
        return n

    def outras(self, no: str, *ids: str) -> list:
        return [b for b in self.chegam[self.raiz(no)] if b.origem[0].elemento_id not in ids]

    def direcao(self, b):
        return self.eixos[b.id][0]

    def funcao(self, b) -> str:
        return getattr(self.elementos.get(b.origem[0].elemento_id), "funcao", "") if b.origem[0].motivo == "barra_metalica" else ""

    def trava(self, no: str, ids, eixo) -> bool:
        """Se chega ao nó uma peça que segura o deslocamento na direção `eixo`."""
        return any(abs(float(np.dot(self.direcao(b), eixo))) > 0.5 and (self.funcao(b) not in bm.SECUNDARIAS or self.nas_pecas)
                   for b in self.outras(no, *ids))

    def _na_outra_ponta(self, b, no: str) -> str:
        """A raiz do nó da outra ponta da barra `b`, que chega a `no`."""
        i, j = self.raiz(b.no_i), self.raiz(b.no_j)
        return j if i == self.raiz(no) else i

    def corrente_segura(self, no: str, eixo) -> bool:
        """D-3147: se a linha de corrente que passa pelo nó da terça ou da longarina (de direção `eixo`) chega a uma corrente inclinada, que a
        leva ao apoio, ou a uma peça que não é terça nem longarina. Linha que só liga umas às outras não segura nenhuma."""
        vistos, fila = set(), [self.raiz(no)]
        while fila:
            n = fila.pop()
            if n in vistos:
                continue
            vistos.add(n)
            correntes = [b for b in self.chegam[n] if self.funcao(b) == bm.CORRENTE]
            if any(abs(float(np.dot(self.direcao(b), eixo))) > SEGURA for b in correntes):
                return True
            if len(vistos) > 1 and any(self.funcao(b) not in (*NAS_TELHAS, bm.CORRENTE, bm.MAO) for b in self.chegam[n]):
                return True
            fila += [self._na_outra_ponta(b, n) for b in correntes]
        return False

    def mao_segura(self, o, no: str) -> bool:
        """D-3149: se a mão-francesa `o`, que chega a `no`, vem de uma terça cuja linha chega a um nó do contraventamento da cobertura."""
        longe = self._na_outra_ponta(o, no)
        return any(self.funcao(b) == "Terça" and self._contraventada(longe, self.direcao(b)) for b in self.chegam[longe])

    def todas(self) -> list[_Peca]:
        por_elemento = defaultdict(list)
        for b in self.snap.barras:
            if b.tipo != "elo_rigido" and b.origem and b.origem[0].motivo in MOTIVOS and self.perfil.get(b.secao_id):
                por_elemento[(b.origem[0].elemento_id, b.origem[0].ocorrencia)].append(b)
        saida = []
        for (ident, _oc), bs in por_elemento.items():
            e, motivo = self.elementos.get(ident), bs[0].origem[0].motivo
            if e is None:
                continue
            eixo = self.direcao(bs[0])
            bs.sort(key=lambda b: float(np.dot(self.xyz[b.no_i], eixo)) + float(np.dot(self.xyz[b.no_j], eixo)))
            if motivo == "lance_pilar" or ident in self.linhas:
                continue
            corta = self._apoio_da_viga if motivo == "trecho_viga" else self._apoio_da_terca if e.funcao in NAS_TELHAS else lambda *_: False
            partes = self._partir(bs, lambda no: corta(no, ident))
            primeira = len(saida)
            for k, parte in enumerate(partes, 1):
                p = self._peca(e, "Viga" if motivo == "trecho_viga" else e.funcao, parte)
                p.rotulo = e.nome + (f" vão {k}" if len(partes) > 1 else "")
                self._comprimentos(p, ident)
                saida.append(p)
            if saida[-1].tipo not in (*SEM_TRAVAR, *ALMA, *BANZOS, bm.CORRENTE, bm.MAO) and abs(eixo[2]) < 0.87:
                self._medir_linha(saida[primeira:])
        pilares = defaultdict(list)                              # o pilar inteiro, com todos os pavimentos
        for (ident, _oc), bs in por_elemento.items():
            if bs[0].origem[0].motivo == "lance_pilar" and ident in self.elementos:
                pilares[ident] += bs
            elif ident in self.linhas:
                pilares[self.linhas[ident]] += bs
        for bs in pilares.values():
            saida += self._do_pilar(bs)
        return saida

    def _apoio_da_viga(self, no: str, ident: str) -> bool:
        return self.raiz(no) in self.apoiados or any(
            b.origem[0].motivo == "lance_pilar" or b.origem[0].elemento_id in self.de_pilar for b in self.outras(no, ident))

    def _apoio_da_terca(self, no: str, ident: str, atravessada=None) -> bool:
        """`atravessada`: a direção da terça, para só contar a peça que passa atravessada a ela."""
        return bool(self._sob_a_terca(no, ident, atravessada))

    def _sob_a_terca(self, no: str, ident: str, atravessada=None) -> list:
        return [b for b in self.outras(no, ident) if (b.origem[0].motivo != "barra_metalica" or self.funcao(b) in ("Viga de cobertura", "Banzo", "Montante", "Barra", bm.MONTANTE, bm.PILAR))
                   and (atravessada is None or abs(float(np.dot(self.direcao(b), atravessada))) < 0.87)]

    def _partir(self, bs, corta) -> list[list]:
        partes = [[bs[0]]]
        for a, b in zip(bs, bs[1:]):
            if corta(b.no_i) or corta(a.no_j) or self.perfil[a.secao_id] != self.perfil[b.secao_id]:
                partes.append([])
            partes[-1].append(b)
        return partes

    def _peca(self, e, tipo, bs) -> _Peca:
        x = [0.0]
        for b in bs:
            x.append(x[-1] + cm._comprimento(self.snap, b))  # noqa: SLF001
        return _Peca(e, tipo, self.perfil[bs[0].secao_id], list(bs), x)

    def _contraventada(self, no: str, eixo) -> bool:
        """Se a linha reta de peças que passa pelo nó na direção `eixo` chega a uma diagonal que a segura ao longo dela."""
        vistos, fila = set(), [self.raiz(no)]
        while fila:
            n = fila.pop()
            if n in vistos:
                continue
            vistos.add(n)
            for b in self.chegam[n]:
                cosseno = abs(float(np.dot(self.direcao(b), eixo)))
                if self.funcao(b) in SEM_TRAVAR and cosseno > SEGURA:
                    return True
                if self.funcao(b) not in bm.NAO_CRUZAM and cosseno > 0.98:
                    fila += [self.raiz(b.no_i), self.raiz(b.no_j)]
        return False

    def segura_pilar(self, no: str, dele: set[str], eixo) -> bool:
        """Se ao nó de um pilar treliçado chega, de fora das barras `dele`, uma viga, um contraventamento ou uma barra contraventada na direção
        `eixo`: é o que segura o pilar de um perfil só, com as barras soltas dependendo de contraventamento."""
        for b in self.chegam[self.raiz(no)]:
            if b.origem[0].elemento_id in dele:
                continue
            cosseno, solta = abs(float(np.dot(self.direcao(b), eixo))), b.origem[0].motivo == "barra_metalica"
            if self.funcao(b) in SEM_TRAVAR and cosseno > SEGURA or cosseno > 0.5 and (
                    not solta or self.nas_pecas or self.funcao(b) in (*BANZOS, "Viga de cobertura") or self._contraventada(no, self.direcao(b))):
                return True
        return False

    def _segura_o_banzo(self, no: str, ident: str, eixo) -> bool:
        """Se ao nó chega uma peça que segura o banzo `ident` na direção `eixo` (D-3141)."""
        # a mão-francesa só segura de lado (D-3149): no plano da treliça ela leva à terça, que é flexível
        return any(self.funcao(o) not in SEM_TRAVAR and (self.funcao(o) != bm.MAO or abs(eixo[2]) < 0.5) and abs(float(np.dot(self.direcao(o), eixo))) > SEGURA
                   and (self.funcao(o) in ALMA or self.nas_pecas or self._contraventada(no, self.direcao(o)) or self.funcao(o) == bm.MAO and self.mao_segura(o, no))
                   for o in self.outras(no, ident)) or ident in self.banzos_de_pilar and self.segura_pilar(no, {ident}, eixo)

    def _alem_do_banzo(self, p: _Peca, b, no: str, eixo) -> tuple[float, bool]:
        """D-3737: (quanto o banzo segue solto na direção `eixo` depois da ponta `no` da peça, nas barras que o continuam, retas ou em quina, até o
        primeiro nó preso; se acaba numa ponta livre). A ponta que nenhum banzo continua, ou que está em pilar ou vínculo, conta como presa."""
        alem, vistas = 0.0, {x.id for x in p.barras}
        while True:
            raiz = self.raiz(no)
            if raiz in self.apoiados or raiz in self.em_pe or self._segura_o_banzo(no, b.origem[0].elemento_id, eixo):
                return alem, False
            def saindo(x, de=raiz):
                return np.asarray(self.direcao(x)) * (1.0 if self.raiz(x.no_i) == de else -1.0)
            fora = -saindo(b)
            seguem = [(float(np.dot(saindo(o), fora)), o) for o in self.chegam[raiz] if o.id not in vistas and self.funcao(o) in BANZOS]
            de_lado = np.cross(self.direcao(b), (0.0, 0.0, 1.0))                     # em planta: vale também com a alma deitada
            # na quina de mais de 90° só segue o banzo de mesma função: no encontro do superior com o inferior, a treliça acaba
            seguem = [(c, o) for c, o in seguem if (c > 0.0 or c > -0.9 and self.funcao(o) == self.funcao(b))
                      and abs(float(np.dot(self.direcao(o), de_lado))) < SEGURA * float(np.linalg.norm(de_lado)) + 1e-9]
            if not seguem:
                return alem, not any(o.id != b.id for o in self.chegam[raiz])
            b = max(seguem, key=lambda x: x[0])[1]
            vistas.add(b.id)
            alem += cm._comprimento(self.snap, b)  # noqa: SLF001
            eixo = max(self.eixos[b.id][1:], key=lambda e, de=eixo: abs(float(np.dot(e, de))))        # o banzo em quina tem os eixos dele
            no = self._na_outra_ponta(b, no)

    def _do_banzo(self, p: _Peca, ident: str) -> None:
        """D-3141: o banzo contínuo flamba entre os nós da alma no plano da treliça e, fora dele, entre as linhas de terças ou escoras que chegam
        a um nó de contraventamento; com o critério de travamento nas peças, entre todas as que chegam a ele. O banzo partido nos nós, como o do
        telhado em arco, conta o comprimento como se fosse uma barra só (D-3737)."""
        _x, largura, altura = self.eixos[p.barras[0].id]
        nos = [p.barras[0].no_i, *(b.no_i for b in p.barras[1:]), p.barras[-1].no_j]
        for nome, eixo in (("x", altura), ("y", largura)):
            presos = [0.0, *(p.x[k] for k in range(1, len(nos) - 1) if self._segura_o_banzo(nos[k], ident, eixo)), p.L]
            trechos = list(zip(presos, presos[1:]))
            soltos = [b - a for a, b in trechos]
            livres, passam = set(), set()
            for q, no, barra in ((0, nos[0], p.barras[0]), (len(trechos) - 1, nos[-1], p.barras[-1])):
                alem, livre = self._alem_do_banzo(p, barra, no, eixo)
                soltos[q] += alem
                livres |= {q} if livre else set()
                passam |= {q} if livre or alem else set()
            comprimento = max(v * (K_FLAMBAGEM[BALANCO] if q in livres else 1.0) for q, v in enumerate(soltos))
            if nome == "x":
                p.lx = comprimento
            else:
                p.ly, p.trechos, p.lb = comprimento, trechos, {q: soltos[q] for q in passam}

    @cached_property
    def em_pe(self) -> set[str]:
        """D-3731: os nós presos na vertical e os dos pilares que sobem deles; o pilar que nasce numa viga, pendurado ou plantado, fica de fora."""
        fila = [self.raiz(v.no) for v in self.snap.vinculos if v.restricoes[2] or v.mola_regra is not None or any(g == "UZ" for g, _ in v.molas)]
        achados: set[str] = set()
        while fila:
            no = fila.pop()
            if no in achados:
                continue
            achados.add(no)
            fila += [q for b in self.chegam[no] if b.origem[0].motivo == "lance_pilar" or b.origem[0].elemento_id in self.de_pilar
                     for q in [self._na_outra_ponta(b, no)] if self.xyz[q][2] > self.xyz[no][2]]
        return achados

    def _gira(self, b, no: str) -> bool:
        """Se a ponta de `b` no nó é articulada, pela rótula da barra ou pela articulação do trecho da viga."""
        solta, fator = (b.liberacoes_i, b.articulacao_i) if self.raiz(b.no_i) == self.raiz(no) else (b.liberacoes_j, b.articulacao_j)
        return any(solta[4:]) or bool(fator) and fator[0] <= 0.0

    def _sustenta(self, no: str, ident: str, nas_telhas: bool | None = None, segue: str = "") -> bool:
        """D-3731: se o nó da barra `ident` está em pé. A terça e a longarina, em qualquer peça de onde se chega a um pilar sem passar por outra
        terça; a testeira que só liga as pontas delas é carga. A viga do pavimento, no pilar, na escora que leva a ele ou na viga que vai em linha
        de um pilar a outro."""
        fracas, no = (bm.CORRENTE, bm.MAO, *SEM_TRAVAR), self.raiz(no)
        if no in self.em_pe:
            return True
        chegam = [b for b in self.outras(no, ident) if self.funcao(b) not in fracas and b.origem[0].elemento_id != segue]
        if getattr(self.elementos.get(ident), "funcao", "") in NAS_TELHAS if nas_telhas is None else nas_telhas:
            vistos, fila = {no}, [self._na_outra_ponta(b, no) for b in chegam if self.funcao(b) not in NAS_TELHAS]
            while fila:
                n = fila.pop()
                if n in self.em_pe:
                    return True
                if n not in vistos:
                    vistos.add(n)
                    fila += [self._na_outra_ponta(b, n) for b in self.chegam[n] if self.funcao(b) not in (*fracas, *NAS_TELHAS)]
            return False

        def leva(b, n):
            fora, eixo = {b.id}, self.direcao(b)
            while (n := self._na_outra_ponta(b, n)) not in self.em_pe:
                b = next((o for o in self.chegam[n] if o.id not in fora and abs(float(np.dot(self.direcao(o), eixo))) > 0.9995), None)
                if b is None:
                    return False
                fora.add(b.id)
            return True
        levam = [b for b in chegam if leva(b, no)]
        return any(self.funcao(b) == "Viga de cobertura" or abs(self.direcao(b)[2]) > 0.5 for b in levam) or any(
            abs(float(np.dot(self.direcao(a), self.direcao(b)))) > 0.9995 for k, a in enumerate(levam) for b in levam[:k])

    def _linha_toda(self, barras) -> list:
        """As barras da linha emendada de que `barras` fazem parte, em ordem. A rótula na emenda termina a linha."""
        linha, vistas = list(barras), {b.id for b in barras}
        for frente in (True, False):
            b = linha[-1 if frente else 0]
            no = b.no_j if frente else b.no_i
            while (seguinte := self._seguinte(no, b, vistas)) is not None and not (self._gira(b, no) or self._gira(seguinte, no)):
                b = seguinte
                vistas.add(b.id)
                linha.insert(len(linha) if frente else 0, b)
                no = self._na_outra_ponta(b, no)
        return linha

    def _apoia_a_linha(self, no: str, b, segue, nas_telhas: bool, rigida: float) -> bool:
        """Se o nó é apoio da linha das barras `b` e `segue`. A que tem terça, longarina ou viga do pavimento segue `_sustenta`; a das outras, o
        pilar, a escora até um nó firme ou a viga de um nó firme a outro com `rigida` vezes a rigidez dela ou mais (D-3508)."""
        donos = [x.origem[0] for x in (b, segue or b)]
        if nas_telhas or any(d.motivo == "trecho_viga" for d in donos):
            return self._sustenta(no, donos[0].elemento_id, nas_telhas, donos[1].elemento_id)      # nenhuma das duas apoia a outra
        if self.raiz(no) in self.em_pe:
            return True
        fora = {b.id} | ({segue.id} if segue else set())
        passam = [o for o in self.chegam[self.raiz(no)] if o.id not in fora and self.funcao(o) not in (*SEM_TRAVAR, *bm.SECUNDARIAS, "Terça")
                  and not self._gira(o, no) and self._leva_a_firme(o, no)]
        if any(abs(self.direcao(o)[2]) > 0.5 for o in passam):
            return True
        return any(abs(float(np.dot(self.direcao(o), self.direcao(q)))) > RETA for k, o in enumerate(passam) for q in passam[:k]
                   if not rigida or self._rigidez(o, q, no) >= rigida * self._rigidez(b, segue, no, ate_a_outra=True))

    def _apoia_guardado(self, no: str, b, segue, nas_telhas: bool, rigida: float) -> bool:
        """`_apoia_a_linha`, uma vez por nó: cada barra de uma linha emendada faz as mesmas perguntas."""
        chave = no, frozenset((b.id, segue.id if segue else "")), nas_telhas, rigida
        if chave not in self._apoiam:
            self._apoiam[chave] = self._apoia_a_linha(no, b, segue, nas_telhas, rigida)
        return self._apoiam[chave]

    def _e_balanco(self, linha, nos, apoio: int, ponta: int) -> bool:
        """Se a linha é um balanço do último apoio à ponta: ela segue por cima dele sem rótula ou, se começa nele, não chega a outro nó seguro."""
        no = nos[apoio]
        if 0 < apoio < len(linha):
            return not (self._gira(linha[apoio - 1], no) or self._gira(linha[apoio], no))
        return not self._gira(linha[0 if ponta else -1], no) and self.seguros.isdisjoint(nos[apoio + 1:] if ponta else nos[:apoio])

    def _trelicas(self, barras) -> list[set[str]]:
        """Os nós de cada treliça. Um nó em pé termina a treliça: o console e a tesoura que chegam ao mesmo pilar são duas."""
        por_no, vistas, trelicas = defaultdict(list), set(), []
        for b in barras:
            for no in (b.no_i, b.no_j):
                por_no[self.raiz(no)].append(b)
        for b in barras:
            if b.id in vistas:
                continue
            nos, fila = set(), [b]
            while fila:
                b = fila.pop()
                if b.id not in vistas:
                    vistas.add(b.id)
                    for no in (self.raiz(b.no_i), self.raiz(b.no_j)):
                        nos.add(no)
                        fila += [] if no in self.em_pe else por_no[no]
            trelicas.append(nos)
        return trelicas

    @cached_property
    def seguros(self) -> set[str]:
        """D-3731: os nós em pé, os que ficam entre dois deles numa reta (vista de cima, para valer a viga em arco e a de duas águas), os das treliças
        com nós seguros em mais de um lugar da planta e a outra ponta dos pendurais e pontaletes. Ficam de fora a testeira que só liga as pontas de balanços, a treliça em
        balanço e a escora: ela pode empurrar uma viga que cede de lado, e a descida da ponta é que diz se ela segura."""
        fracas = (bm.CORRENTE, bm.MAO, *SEM_TRAVAR)
        barras = {b.id: b for bs in self.chegam.values() for b in bs if self.funcao(b) not in fracas}
        ligam, retas, vistas = [], [], set()                     # o que leva o apoio de uma ponta à outra, e as retas em ordem

        def de_cima(b, no):
            v = np.array(self.direcao(b)[:2]) * (1.0 if self.raiz(b.no_i) == no else -1.0)
            return v / max(float(np.linalg.norm(v)), 1e-9)

        def reto(b, no, o) -> float:
            """Cosseno entre as duas barras no nó, no espaço: -1 quando uma segue a outra."""
            return float(np.dot(self.direcao(b), self.direcao(o))) * (1.0 if (self.raiz(b.no_i) == no) == (self.raiz(o.no_i) == no) else -1.0)

        def segue(b, no):
            """A barra mais em linha com esta no nó."""
            seguem = [o for o in self.chegam[no] if o.id in barras and o.id != b.id and self.funcao(o) not in (*ALMA, *BANZOS)
                      and (float(np.dot(de_cima(o, no), de_cima(b, no))) < -RETA or reto(b, no, o) < -RETA)]
            return min(seguem, key=lambda o: (round(reto(b, no, o), 6), o.id), default=None)
        for b in barras.values():
            if abs(self.direcao(b)[2]) > RETA:
                ligam.append((self.raiz(b.no_i), self.raiz(b.no_j)))
            if self.funcao(b) in (*ALMA, *BANZOS) or abs(self.direcao(b)[2]) > RETA:
                vistas.add(b.id)
        trelicas = self._trelicas([b for b in barras.values() if self.funcao(b) in (*ALMA, *BANZOS)])
        for b in barras.values():
            if b.id in vistas:
                continue
            vistas.add(b.id)
            nos = [self.raiz(b.no_i), self.raiz(b.no_j)]
            for frente in (True, False):
                atual, no = b, nos[-1 if frente else 0]
                while atual is not None:
                    proxima = segue(atual, no)                   # só emenda se cada uma for a melhor da outra: a escora não toma a viga
                    atual = proxima if proxima is not None and proxima.id not in vistas and segue(proxima, no) is atual else None
                    if atual is not None:
                        vistas.add(atual.id)
                        no = self._na_outra_ponta(atual, no)
                        nos.insert(len(nos) if frente else 0, no)
            retas.append(nos)
        seguros, antes = set(self.em_pe), -1
        while len(seguros) > antes:
            antes = len(seguros)
            for i, j in ligam:
                if i in seguros or j in seguros:
                    seguros |= {i, j}
            for nos in trelicas:
                onde = [self.xyz[no][:2] for no in nos if no in seguros]
                if onde and math.dist(np.min(onde, axis=0), np.max(onde, axis=0)) > 0.1:
                    seguros |= nos
            for nos in retas:
                k = [q for q, no in enumerate(nos) if no in seguros]
                if k:
                    seguros.update(nos[k[0]:k[-1] + 1])
        return seguros

    def _medir_linha(self, pecas: list[_Peca]) -> None:
        """D-3731: na barra inteira ou emendada (D-3508), o vão entre dois apoios certos se mede entre eles, mesmo com peças soltas no caminho, e a
        ponta que passa do último, como balanço, mesmo com outra peça nela. Articulada nesse apoio, a ponta não é balanço: a outra peça é que a segura."""
        linha = self._linha_toda([b for p in pecas for b in p.barras])
        nas_telhas = any(self.funcao(b) in NAS_TELHAS for b in linha)
        ligam = {self.raiz(no) for b in linha[1:2] for no in (b.no_i, b.no_j)}
        nos = [self.raiz(linha[0].no_j if self.raiz(linha[0].no_i) in ligam else linha[0].no_i)]
        onde, comprimentos = [0.0], {}
        for b in linha:
            nos.append(self._na_outra_ponta(b, nos[-1]))
            comprimentos[b.id] = cm._comprimento(self.snap, b)  # noqa: SLF001
            onde.append(onde[-1] + comprimentos[b.id])
        ultimo, vaos = len(linha), []
        for rigida in (RIGIDA, 0.0):                             # na dúvida de qual viga apoia qual, das duas maneiras: vale a pior
            apoios = [k for k, no in enumerate(nos)
                      if self._apoia_guardado(no, linha[max(k - 1, 0)], linha[k] if 0 < k < ultimo else None, nas_telhas, rigida)]
            vaos += [(a, b, a, b) for a, b in zip(apoios, apoios[1:])]
            certos = [k for k in apoios if nos[k] in self.seguros]      # a escora ou a terça paralela pode ceder: mede-se também do último nó seguro
            pontas = [(q[k], ponta) for q in (apoios, certos) if q for k, ponta in ((0, 0), (-1, ultimo))]
            for apoio, ponta in pontas:                          # sem apoio nenhum, segue a medida de cada trecho
                if apoio != ponta and self._e_balanco(linha, nos, apoio, ponta):
                    vaos.append((apoio, None, min(apoio, ponta), max(apoio, ponta)))
        vaos = list(dict.fromkeys(vaos))
        posicao = {b.id: k for k, b in enumerate(linha)}
        for p in pecas:
            k = posicao[p.barras[0].id]
            for inicio, fim, a, b in vaos:
                dentro = [q for q in range(len(p.barras)) if a <= k + q < b]
                if dentro:
                    p.vaos += (_Vao(self._estacao_no(linha[min(inicio, ultimo - 1)], nos[inicio]),
                                    None if fim is None else self._estacao_no(linha[fim - 1], nos[fim]), onde[b] - onde[a],
                                    onde[inicio] - onde[k], (p.x[dentro[0]], p.x[dentro[-1] + 1])),)

    def _comprimentos(self, p: _Peca, ident: str) -> None:
        if ident not in self.banzos_de_pilar:
            p.apoios = tuple(x for x, b in zip(p.x[1:-1], p.barras[1:]) if self.raiz(b.no_i) in self.em_pe)
            p.sem_pilar = "".join(q for q, no in (("i", p.barras[0].no_i), ("j", p.barras[-1].no_j)) if self.raiz(no) not in self.em_pe)
        if p.tipo in BANZOS:
            self._marcar_emenda(p)
            self._do_banzo(p, ident)
            return
        cortes = [0.0, p.L]
        if self.nas_pecas:
            for k, b in enumerate(p.barras[1:], 1):
                if any(self.funcao(o) not in SEM_TRAVAR and abs(float(np.dot(self.direcao(o), self.direcao(b)))) < 0.87
                       for o in self.outras(b.no_i, ident)):
                    cortes.append(p.x[k])
        elif p.tipo in (*NAS_TELHAS, "Viga de cobertura"):
            for k, b in enumerate(p.barras[1:], 1):
                if (self.corrente_segura(b.no_i, self.direcao(b)) if p.tipo in NAS_TELHAS else
                        any(self.funcao(o) == bm.MAO and self.mao_segura(o, b.no_i) for o in self.outras(b.no_i, ident))):
                    cortes.append(p.x[k])
        if ident in self.dos_degraus:                                                       # AS.5 (D-3631)
            n = max(1, math.floor(p.L / self.dos_degraus[ident] + 1e-6))
            cortes += [k * p.L / n for k in range(1, n)]
        cortes = sorted(set(cortes))
        p.trechos = list(zip(cortes, cortes[1:]))
        for ponta, no in (("i", p.barras[0].no_i), ("j", p.barras[-1].no_j)):
            segue = [b for b in self.chegam[self.raiz(no)] if b.id not in {x.id for x in p.barras}]
            if not segue and self.raiz(no) not in self.apoiados:
                p.livre += ponta
                a, b = p.trechos[0 if ponta == "i" else -1]
                p.lb[0 if ponta == "i" else len(p.trechos) - 1] = b - a           # 5.4.2.3-b
        k = K_FLAMBAGEM[BALANCO] if p.livre else 1.0
        p.lx, p.ly = k * p.L, k * max(b - a for a, b in p.trechos)
        self._emendada(p)

    @cached_property
    def firmes(self) -> set[str]:
        """Os nós presos nas três translações e os dos pilares que descem a um vínculo; o pilar que nasce numa viga fica de fora."""
        def presos(v):
            return {k for k, r in enumerate(v.restricoes[:3]) if r} | {("UX", "UY", "UZ").index(g) for g, _ in v.molas if g in ("UX", "UY", "UZ")}
        firmes = {self.raiz(v.no) for v in self.snap.vinculos if len(presos(v)) == 3}
        fila, vistos = [self.raiz(v.no) for v in self.snap.vinculos if 2 in presos(v)], set()
        while fila:
            no = fila.pop()
            if no in vistos:
                continue
            vistos.add(no)
            pilares = [b for b in self.chegam[no] if b.origem[0].motivo == "lance_pilar" or b.origem[0].elemento_id in self.de_pilar]
            firmes |= {no} if pilares else set()
            fila += [self._na_outra_ponta(b, no) for b in pilares]
        return firmes

    def _firme(self, no: str) -> bool:
        return self.raiz(no) in self.firmes

    def _seguinte(self, no: str, b, fora):
        """A barra que continua `b` na mesma reta por `no`, entre as que não estão em `fora`; a do mesmo elemento vem antes. A corrente,
        a mão-francesa, o tirante e o contraventamento não continuam uma peça rígida."""
        fracas = (*SEM_TRAVAR, bm.CORRENTE, bm.MAO)
        def saindo(x):
            return np.asarray(self.direcao(x)) * (1.0 if self.raiz(x.no_i) == self.raiz(no) else -1.0)
        seguem = [o for o in self.chegam[self.raiz(no)] if o.id != b.id and o.id not in fora and float(np.dot(saindo(o), saindo(b))) <= -RETA
                  and (self.funcao(o) not in fracas or self.funcao(b) in fracas)]
        return min(seguem, key=lambda o: o.origem[0].elemento_id != b.origem[0].elemento_id, default=None)

    def _fim_da_reta(self, b, no: str) -> tuple[str, set[str]]:
        """Para longe de `no`, o primeiro nó firme da reta de `b` ou a ponta dela, e as barras percorridas."""
        vistas = {b.id}
        while not self._firme(no := self._na_outra_ponta(b, no)):
            if (b := self._seguinte(no, b, vistas)) is None:
                break
            vistas.add(b.id)
        return no, vistas

    def _leva_a_firme(self, b, no: str) -> bool:
        return self._firme(self._fim_da_reta(b, no)[0])

    def _ligada(self, b, no: str) -> bool:
        """Se a reta de `b`, para longe de `no`, chega a um nó firme ou a outra peça; a que termina solta não apoia nada."""
        fim, vistas = self._fim_da_reta(b, no)
        return self._firme(fim) or any(o.id not in vistas and self.funcao(o) not in (bm.CORRENTE, bm.MAO) for o in self.chegam[fim])

    def _desce_a_firme(self, b, no: str) -> bool:
        """Se de `b`, para longe de `no`, se chega a um nó firme sem passar por terças, longarinas, correntes ou contraventamentos: a barra que só
        liga umas terças às outras, reta ou em quina, não apoia nenhuma."""
        vistos, fila = {self.raiz(no)}, [self._na_outra_ponta(b, no)]
        while fila:
            n = fila.pop()
            if self._firme(n):
                return True
            if n not in vistos:
                vistos.add(n)
                fila += [self._na_outra_ponta(o, n) for o in self.chegam[n] if self.funcao(o) not in (*NAS_TELHAS, *SEM_TRAVAR, bm.CORRENTE, bm.MAO)]
        return False

    def _gira(self, b, no: str) -> bool:
        """Se a ponta de `b` no nó é articulada, pela rótula da barra ou pela articulação do trecho da viga."""
        solta, fator = (b.liberacoes_i, b.articulacao_i) if self.raiz(b.no_i) == self.raiz(no) else (b.liberacoes_j, b.articulacao_j)
        return any(solta[4:]) or bool(fator) and fator[0] <= 0.0

    def _da_trelica(self, o, no: str, b) -> bool:
        """Se `o` é da treliça da peça emendada `b`, no plano de prumo dela: a que chega de través é carga. O montante de prumo cabe em qualquer
        plano, e quem diz de qual treliça ele é são as barras da outra ponta. Na peça de prumo, valem todas."""
        de_lado = np.cross(self.direcao(b), (0.0, 0.0, 1.0))

        def no_plano(x):
            return self.funcao(x) in (*ALMA, *BANZOS) and abs(float(np.dot(self.direcao(x), de_lado))) < 0.1
        if not no_plano(o) or not self._ligada(o, no):
            return False
        if abs(self.direcao(o)[2]) < 0.99 or float(np.linalg.norm(de_lado)) < 0.1:
            return True
        fim, vistas = self._fim_da_reta(o, no)
        la = [x for x in self.chegam[fim] if x.id not in vistas and no_plano(x)]
        banzos = [self.direcao(x) for x in la if self.funcao(x) in BANZOS]
        return any(self.funcao(x) in ALMA and abs(self.direcao(x)[2]) < 0.99 for x in la) or any(
            abs(float(np.dot(u, v))) < RETA for k, u in enumerate(banzos) for v in banzos[:k])       # a diagonal ou a quina dos banzos

    def _seguram(self, no: str, b, fora) -> np.ndarray:
        """D-3730: as peças que chegam ao nó, fora as de `fora`, e o seguram ao longo delas, por irem em linha até um nó firme ou a um
        contraventamento: uma linha por peça, com a direção dela nos eixos da largura e da altura da seção de `b`."""
        eixos, saida = self.eixos[b.id][1:], []
        for o in self.chegam[self.raiz(no)]:
            funcao, v = self.funcao(o), np.array([float(np.dot(self.direcao(o), eixo)) for eixo in eixos])
            if o.id in fora or funcao == bm.CORRENTE:
                continue
            if funcao == bm.MAO:                                 # só segura de lado (D-3149)
                v = np.where([abs(eixo[2]) < 0.5 for eixo in eixos], v, 0.0)
                segura = self.mao_segura(o, no)
            elif funcao in ALMA:
                segura = self._ligada(o, no)
            else:
                segura = self._leva_a_firme(o, no) or self._contraventada(no, self.direcao(o)) or self.nas_pecas and funcao not in SEM_TRAVAR and self._ligada(o, no)
            if segura:
                saida.append(v)
        return np.array(saida).reshape(-1, 2)

    def _presa_de_lado(self, no: str, b, fora) -> bool:
        """Se algo segura o banzo `b` fora do plano da treliça, como nos nós do banzo inteiro (D-3141)."""
        return bool((np.abs(self._seguram(no, b, fora)[:, 0]) > SEGURA).any())

    def _presa_nas_duas(self, no: str, b, fora) -> bool:
        """Se o nó está preso em todo o plano da seção: uma peça só, mesmo inclinada nos dois eixos, deixa livre a direção perpendicular a ela."""
        v = self._seguram(no, b, fora)
        return len(v) > 1 and float(np.linalg.eigvalsh(v.T @ v)[0]) > 0.25                  # cosseno 0,5, ao quadrado, na direção mais fraca

    def _emenda_apoiada(self, p: _Peca, no: str, b, segue) -> bool:
        """D-3730: se há apoio certo na emenda: pilar; treliça, se algo a segura também de lado; a peça sob a terça; um poste ou escora até um nó
        firme, se o nó está preso nas duas direções; ou a viga que passa ali, quando as duas barras são articuladas nela ou quando ela vai de um nó
        firme a outro e é bem mais rígida, ou a linha emendada termina solta dos dois lados. A coluna precisa estar presa nas duas direções."""
        if self._firme(no):
            return True
        if p.tipo in NAS_TELHAS and any(self._desce_a_firme(o, no) for o in self._sob_a_terca(no, "", atravessada=self.direcao(b))):
            return True
        passam = [o for o in self.chegam[self.raiz(no)] if o.id not in (b.id, segue.id) and self.funcao(o) not in (*SEM_TRAVAR, *bm.SECUNDARIAS, "Terça")]
        if p.tipo in (*ALMA, *BANZOS) and any(self._da_trelica(o, no, b) for o in passam):
            return p.tipo in ALMA or self._presa_de_lado(no, b, (b.id, segue.id))
        preso = self._presa_nas_duas(no, b, (b.id, segue.id))
        if abs(self.direcao(b)[2]) > 0.87:
            return preso
        if preso and any(abs(self.direcao(o)[2]) > 0.5 and self._leva_a_firme(o, no) for o in passam):
            return True
        if self._gira(b, no):                                    # sem momento no nó, a peça descarrega na que não gira ali
            recebem = [o for o in passam if not self._gira(o, no) and self._ligada(o, no)]
            return any(self._gira(segue, no) or self.funcao(o) in (*BANZOS, *ALMA, "Viga de cobertura") or self._leva_a_firme(o, no) for o in recebem)
        chega = self._ligada(b, no) or self._ligada(segue, no)       # solta dos dois lados, a linha só tem a viga em que se apoiar
        for o in passam:
            q = self._seguinte(no, o, (b.id, segue.id))
            if q is not None and not self._gira(o, no) and not self._gira(q, no) and self._leva_a_firme(o, no) and self._leva_a_firme(q, no) and (
                    not chega or self._rigidez(o, q, no) >= RIGIDA * self._rigidez(b, segue, no, ate_a_outra=True)):
                return True
        return False

    def _rigidez(self, a, b, no: str, ate_a_outra: bool = False) -> float:
        """D-3508: E·I/L³ da linha das barras `a` e `b`, que passa por `no`, com a menor inércia vertical dela, e a do concreto fissurada.
        `ate_a_outra`: L só até o nó seguinte em que chega outra peça, de cada lado; é o vão menor, que dá a maior rigidez."""
        comprimento, inercias = 0.0, []
        for x in (a, b):
            onde, vistas = no, set()
            while x is not None:
                vistas.add(x.id)
                sec, modulo = self.secoes[x.secao_id], self.modulos[x.material_id]
                em_pe = abs(float(self.eixos[x.id][2][2])) > 0.7
                fissurada = 1.0 if self.perfil[x.secao_id] or ate_a_outra else FISSURADA
                inercias.append(modulo * fissurada * (sec.iy if em_pe or ate_a_outra else sec.iz))
                comprimento += cm._comprimento(self.snap, x)  # noqa: SLF001
                onde = self._na_outra_ponta(x, onde)
                seguinte = None if self._firme(onde) else self._seguinte(onde, x, vistas)
                x = None if seguinte is None or ate_a_outra and len(self.chegam[onde]) > 2 else seguinte
        return (max if ate_a_outra else min)(inercias) / comprimento ** 3

    def _marcar_emenda(self, p: _Peca) -> None:
        """D-3730: o banzo que continua noutra barra na mesma reta, fora de um nó da treliça, fica sem verificação."""
        ids = {x.id for x in p.barras}
        for no, b in ((p.barras[0].no_i, p.barras[0]), (p.barras[-1].no_j, p.barras[-1])):
            segue = self._seguinte(no, b, ids)
            if segue is not None and segue.origem[0].elemento_id != p.elemento.id \
                    and not self._emenda_apoiada(p, no, b, segue):
                p.motivo = EMENDADA

    def _segura_a_emenda(self, p: _Peca, no: str, b, chegam) -> bool:
        """Se a emenda, sem apoio, fica travada de lado: o mesmo que conta no meio de uma peça."""
        if p.tipo in NAS_TELHAS and self.corrente_segura(no, self.direcao(b)):
            return True
        return any(self.funcao(o) == bm.MAO and self.mao_segura(o, no) or self.nas_pecas and self.funcao(o) not in SEM_TRAVAR
                   and abs(float(np.dot(self.direcao(o), self.direcao(b)))) < 0.87 for o in chegam)

    def _estacao_no(self, b, no: str):
        return cm.Estacao(b.id, 0.0 if self.raiz(no) == self.raiz(b.no_i) else cm._comprimento(self.snap, b), "esq")  # noqa: SLF001

    def _ponta_da_linha(self, p: _Peca, b, no: str, solta: bool, medidos) -> _PontaDaLinha:
        """`b`: a última barra da linha, que acaba em `no`. A que segue pelo nó sem rótula, na mesma barra lançada, passa por cima dele."""
        dono, fim = b.origem[0].elemento_id, self.raiz(no)
        segue = [o for o in self.chegam[fim] if o.id != b.id and o.origem[0].elemento_id == dono]
        no_pilar = p.elemento.id in self.banzos_de_pilar or fim in self.em_pe
        apoiada = no_pilar or p.tipo in (*NAS_TELHAS, "Viga") and self._sustenta(no, dono)
        passa = apoiada and bool(segue) and not any(self._gira(o, no) for o in (b, *segue))
        estacoes, alem = zip(*medidos)
        return _PontaDaLinha(estacoes, alem, solta, passa, not apoiada and not segue, not no_pilar and not segue)

    def _emendada(self, p: _Peca) -> None:
        """D-3181: a barra que segue na mesma reta por um nó que nada apoia flamba com as que a continuam. O que chega à emenda sem a apoiar só
        segura de lado, e só como seguraria o meio de uma peça (D-3147, D-3149, D-3508)."""
        linha = {"x": p.L, "y": p.L}
        livre, outras = bool(p.livre), {x.id for x in p.barras}
        pontas = []
        for q, no, b in ((0, p.barras[0].no_i, p.barras[0]), (len(p.trechos) - 1, p.barras[-1].no_j, p.barras[-1])):
            solta_de_lado, solta, alem, apoios = True, False, {"x": 0.0, "y": 0.0}, []
            while not self._firme(no):
                chegam = [o for o in self.chegam[self.raiz(no)] if o.id not in outras]
                if all(self.funcao(o) in (bm.CORRENTE, bm.MAO) for o in chegam):
                    solta = self.raiz(no) not in self.apoiados
                    livre |= solta
                    break
                seguinte = self._seguinte(no, b, outras)
                if p.tipo in SEM_TRAVAR and sum(self.funcao(o) not in (bm.CORRENTE, bm.MAO) for o in chegam) > 1:
                    break                                        # no X partido no cruzamento, uma diagonal segura a outra
                if seguinte is None or seguinte.origem[0].elemento_id == p.elemento.id or self._emenda_apoiada(p, no, b, seguinte):
                    break
                p.duvida |= any(o is not seguinte and self.funcao(o) not in (bm.CORRENTE, bm.MAO) for o in chegam)
                if self._segura_a_emenda(p, no, b, [o for o in chegam if o is not seguinte]):
                    solta_de_lado = False
                if self.raiz(no) in self.em_pe:
                    apoios.append((self._estacao_no(b, no), alem["x"]))
                b = seguinte
                outras.add(b.id)
                trecho = cm._comprimento(self.snap, b)  # noqa: SLF001
                alem["x"] += trecho
                alem["y"] += trecho if solta_de_lado else 0.0
                no = b.no_j if self.raiz(b.no_i) == self.raiz(no) else b.no_i
            for eixo in linha:
                linha[eixo] += alem[eixo]
            if alem["y"]:                                        # D-3508: na flexão, o trecho destravado passa pela emenda
                p.lb[q] = p.lb.get(q, p.trechos[q][1] - p.trechos[q][0]) + alem["y"]
            pontas.append(self._ponta_da_linha(p, b, no, solta, [*apoios, (self._estacao_no(b, no), alem["x"])]))
        if len(outras) > len(p.barras):
            k = K_FLAMBAGEM[BALANCO] if livre else 1.0
            p.lx = max(p.lx, k * linha["x"])
            if linha["y"] > p.L:
                p.ly = max(p.ly, k * linha["y"])
            p.linha = tuple(pontas)
            self.emendadas.append(p.elemento.nome)

    def _do_pilar(self, bs) -> list[_Peca]:
        """O pilar do pavimento ou as barras com a função Pilar que seguem na mesma reta (D-3180)."""
        def dono(b):
            return b.origem[0].elemento_id
        ids, sobe = {dono(b) for b in bs}, self.direcao(bs[0])
        sobe = np.array((0.0, 0.0, 1.0)) if bs[0].origem[0].motivo == "lance_pilar" else sobe if sobe[2] >= 0 else -np.asarray(sobe)

        def altura_do(n):
            return float(np.dot(self.xyz[n], sobe))
        bs = sorted(bs, key=lambda b: altura_do(b.no_i) + altura_do(b.no_j))
        nos = [min((b.no_i, b.no_j), key=altura_do) for b in bs]
        nos.append(max((bs[-1].no_i, bs[-1].no_j), key=altura_do))
        comp = [cm._comprimento(self.snap, b) for b in bs]  # noqa: SLF001
        x = [0.0, *np.cumsum(comp).tolist()]
        _e, largura, altura = self.eixos[bs[0].id]
        # flambagem em x (no plano da alma): segura quem chega na direção da altura; em y, na da largura
        lances, destravados = {}, []
        for nome, eixo in (("x", altura), ("y", largura)):
            presos = [0, *(k for k in range(1, len(nos)) if self.trava(nos[k], ids, eixo))]
            lances[nome] = []
            for k in range(len(bs)):
                a = max(p for p in presos if p <= k)
                b = min((p for p in presos if p > k), default=None)
                lances[nome].append(x[b] - x[a] if b is not None else K_FLAMBAGEM[BALANCO] * (x[-1] - x[a]))
                if nome == "y":                                  # D-3509: quem não segura de lado não encurta o Lb
                    destravados.append((x[-1 if b is None else b] - x[a], b is None))
        partes, atual = [], [0]
        for k in range(1, len(bs)):
            if self.perfil[bs[k].secao_id] != self.perfil[bs[k - 1].secao_id] or dono(bs[k]) != dono(bs[k - 1]) or any(
                    self.funcao(o) not in bm.NAO_CRUZAM for o in self.outras(nos[k], *ids)):
                partes.append(atual)
                atual = []
            atual.append(k)
        partes.append(atual)
        saida, trechos = [], {}
        for ks in partes:
            e = self.elementos[dono(bs[ks[0]])]
            desce = bs[ks[0]].no_i != nos[ks[0]] and bs[ks[0]].origem[0].motivo != "lance_pilar"       # lançada de cima para baixo
            p = self._peca(e, "Pilar", [bs[k] for k in (reversed(ks) if desce else ks)])
            z0, z1 = self.xyz[nos[ks[0]]][2], self.xyz[nos[ks[-1] + 1]][2]
            p.rotulo = e.nome + (f" de {z0:.2f} a {z1:.2f}".replace(".", ",") if sum(dono(bs[q[0]]) == e.id for q in partes) > 1 else "")
            p.lx, p.ly = (max(lances[n][k] for k in ks) for n in ("x", "y"))
            p.trechos = [(0.0, p.L)]
            lb = max(destravados[k][0] for k in ks)
            if lb > p.L + 1e-6 or any(destravados[k][1] for k in ks):
                p.lb = {0: max(lb, p.L)}
            if hasattr(e, "lances"):
                trechos = trechos or trechos_do_pilar(self.ed, e)
                p.lances = tuple((t.topo.pavimento_id, t.topo.indice) for t in trechos if t.topo.cota > z0 + 1e-6 and t.base.cota < z1 - 1e-6)
            saida.append(p)
        return saida


def perfil_da_secao(s) -> str:
    """O perfil do catálogo de uma `SecaoAnalitica` de aço; vazio nas de concreto."""
    return s.fonte.removeprefix("catalogo_") if s.fonte.startswith("catalogo_") else ""


# --- combinações ----------------------------------------------------------------------------------------------------
def combinacoes(projeto, edificio, snap, resultados) -> tuple[list, list, list[str]]:
    """(últimas já com a 2ª ordem global, raras de serviço, avisos)."""
    def v(chave):
        return cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor
    base, psi = cm.coeficientes_do_projeto(projeto, edificio)
    gg, gq, gv = v("metalicas_gama_permanente"), v("metalicas_gama_variavel"), v("metalicas_gama_vento")
    gpp = v("metalicas_gama_peso_proprio")
    if any(p.lajes for p in edificio.pavimentos):
        gpp = max(gpp, GAMA_CONCRETO_NO_LOCAL)
    coef = replace(base, gama_g=gg, gama_g_favoravel=1.0, gama_q=gq)
    combs, avisos = cm.combinacoes(snap.casos, coef, psi, pares_que_somam=cm.pares_do_projeto(projeto, edificio))
    ultimas, raras = [], []
    vistas = set()
    for c in combs:
        if c.finalidade == cb.CARACTERISTICA:
            raras.append(c)
        if c.finalidade != cb.ELU:
            continue
        parcelas = tuple((n, gpp if n == "PP" and abs(f - gg) < 1e-9 else f * gv / gq if n.startswith("Vento") else f) for n, f in c.parcelas)
        if parcelas not in vistas:
            vistas.add(parcelas)
            ultimas.append(replace(c, parcelas=parcelas, regra="NBR 8800:2024, 4.8.7.2"))
    ultimas, mais = _segunda_ordem(snap, resultados, ultimas)
    return ultimas, raras, [*avisos, *mais]


def fator_b2(gama: float) -> float | None:
    """Amplificação dos horizontais pelo γz. Na média deslocabilidade a rigidez cai a 80 % (4.9.7.1.2) e Δ2/Δ1 = 1/(1 − ρ) vira
    1/(1 − ρ/0,8), com ρ = 1 − 1/γz. None na grande deslocabilidade."""
    if gama <= MEDIA:
        return max(gama, 1.0)
    if gama > GRANDE:
        return None
    return 1.0 / (1.0 - (1.0 - 1.0 / gama) / REDUCAO_RIGIDEZ)


def _segunda_ordem(snap, resultados, combs) -> tuple[list, list[str]]:
    hor = dp.horizontais(snap, [c.id for c in snap.casos])
    if not hor:
        return combs, ["Sem vento nem desaprumo no pórtico: a verificação não tem as forças horizontais mínimas (NBR 8800:2024, 4.9.7)."]
    saida, maior, fora = [], 1.0, 0
    with cm.deslocamentos_guardados():
        for c in combs:
            if not any(n in hor for n, _f in c.parcelas):
                saida.append(c)
                continue
            g = dp.gama_z(snap, resultados, c)
            sem_tombamento = g.valor is None and any(a.startswith(("S6-GAMA-Z-SEM-HORIZONTAL", "S6-GAMA-Z-M1")) for a in g.avisos)
            gama = 1.0 if sem_tombamento else g.valor if g.valor is not None else math.inf
            k = fator_b2(gama)
            if k is None:
                fora += 1
                k = max(1.0, gama) if math.isfinite(gama) else 1.0
            maior = max(maior, gama)
            saida.append(replace(c, parcelas=tuple((n, f * k if n in hor else f) for n, f in c.parcelas)))
    avisos = []
    if fora:
        avisos.append(f"Grande deslocabilidade em {fora} combinações (γz {maior:.2f}): a amplificação dos horizontais não vale "
                      "(NBR 8800:2024, 4.9.7). Enrijeça a estrutura antes de usar estes resultados.".replace(f"{maior:.2f}", _n(maior)))
    elif maior > MEDIA:
        avisos.append(f"Média deslocabilidade: γz até {_n(maior)}; horizontais amplificados com a rigidez a 80 %.")
    return saida, avisos


def _n(v: float) -> str:
    return "acima do limite" if math.isinf(v) else f"{v:.2f}".replace(".", ",")


# --- verificação ----------------------------------------------------------------------------------------------------
class _Pior(dict):
    def por(self, nome, sd, rd, unidade, combo, modo="", x=None, item="", passos=(), razao=None) -> None:
        razao = (sd / rd if rd else math.inf) if razao is None else razao
        if nome not in self or razao > self[nome].aproveitamento:
            self[nome] = Verificacao(nome, float(sd), float(rd), unidade, float(razao), combo, modo, x, item, tuple(passos))


@lru_cache(maxsize=20000)
def _rd_mx(s: SecaoAco, aco: Aco, dobrado: bool, lb: float, cb_: float, em_cima: bool = True) -> ba.Resistencia:
    """`em_cima`: o lado comprimido, que só muda a dupla cantoneira."""
    return do.flexao_x(s, aco, lb, cb_) if dobrado else ba.flexao_x(s, aco, lb, cb_, comprime_em_cima=em_cima)


@lru_cache(maxsize=4096)
def _m0_dobrado(s: SecaoAco, aco: Aco) -> float:
    """kN·m: o momento de início de escoamento da seção efetiva (NBR 14762, 9.8.2.1), que a 9.8.4 junta com o cortante; o menor dos dois lados."""
    return min(dict(do.flexao_x(s, aco, 0.0, sinal=k).modos)[do.ESCOAMENTO] for k in (1.0, -1.0))


@lru_cache(maxsize=4096)
def _rd_fixas(s: SecaoAco, aco: Aco, dobrado: bool, lx: float, ly: float, lb: float, L: float = 0.0) -> dict:
    """As resistências que não dependem da combinação, cada uma ou o motivo de não haver. `L`: o comprimento, que na dupla cantoneira se
    divide pelas ligações intermediárias."""
    m = do if dobrado else ba

    def tentar(f):
        try:
            return f()
        except ba.NaoPrevisto as erro:
            return str(erro)
    def comprimida():
        if s.forma == "L" and not dobrado:
            return ba.compressao_por_uma_aba(s, aco, max(lx, ly))
        if s.forma == "2L":
            quantas = mono.ligacoes_minimas(s, L, lx, ly, True)
            return mono.compressao_composta(s, aco, lx, ly, L / (quantas + 1), quantidade=quantas)
        return m.compressao(s, aco, lx, ly)

    def fraca():
        if s.forma == "2L":
            return mono.flexao_y_2l(s, aco, lb)
        return do.flexao_y(s, aco, lb) if dobrado else ba.flexao_y(s, aco)
    return {"C": tentar(comprimida), "T": tentar(lambda: m.tracao(s, aco)),
            "MY": tentar(fraca), "VY": tentar(lambda: m.cortante_y(s, aco)),
            "VX": tentar(lambda: m.cortante_x(s, aco))}


def _exigir(r):
    if isinstance(r, str):
        raise ba.NaoPrevisto(r)
    return r


def _cb(x, m, a, b) -> float:
    dentro = (x >= a - 1e-9) & (x <= b + 1e-9)
    ma, mb, mc = (float(np.interp(a + k * (b - a) / 4, x, m)) for k in (1, 2, 3))
    # arredonda para baixo, a favor da segurança, para reaproveitar a conta
    return math.floor(ba.fator_cb(float(np.abs(m[dentro]).max()), ma, mb, mc) * 20 + 1e-9) / 20


def _ligacoes_do_composto(s: SecaoAco, p: _Peca, comprimida: bool, tracionada: bool) -> list[str]:
    """O que a conta do perfil composto supõe entre os dois perfis (D-3501)."""
    if s.forma == "2L" and (comprimida or tracionada):
        n = mono.ligacoes_minimas(s, p.L, p.lx, p.ly, comprimida)
        return [f"Conta com {n} chapa{'s' if n > 1 else ''} entre as cantoneiras ao longo da barra, soldada{'s' if n > 1 else ''} ou com parafusos "
                "protendidos."] if n else []
    if s.forma in do.CAIXAS:
        maior = do.espacamento_da_solda(s, p.L, p.lx, p.ly, comprimida, tracionada)
        return [f"Conta com solda intermitente entre os dois perfis, com até {math.floor(maior * 100 + 1e-6)} cm entre os cordões."]
    return []


def _fracoes(p: _Peca) -> tuple[float, float]:
    """As das pontas da peça no perfil de altura variável."""
    if not pf.perfil(p.perfil).alturas:
        return 0.0, 1.0
    return tuple(bm.fracao(p.elemento, b.origem[0].intervalo[k]) for k, b in ((0, p.barras[0]), (1, p.barras[-1])))


def _verificar_peca(p: _Peca, aco: Aco, nomes: list[str], x: np.ndarray, esf: np.ndarray, direta=None, do_portico=None) -> tuple[_Pior, list[str]]:
    """`esf`: combinação × estação × (N, Vy, Vz, T, My, Mz) locais; o y local é o x da seção e a tração é positiva. `direta`: (bimomento, T livre, T do
    empenamento) por estação, da torção do guarda-corpo apoiado na peça (D-3724). `do_portico`: o mesmo por combinação × estação, das primeiras, as sem a escada nem o
    guarda-corpo (D-4240)."""
    if pf.perfil(p.perfil).alturas:                                               # AS.4b: Anexo G
        pior, (de, ate) = _Pior(), _fracoes(p)
        av.verificar(pior, p.perfil, aco, nomes, x, esf, fracao=lambda v: de + (ate - de) * v / p.L, comprimento=p.L, lx=round(p.lx, 4),
                     ly=round(p.ly, 4), trechos=p.trechos, viga=p.tipo == "Viga", axial_de_viga=AXIAL_DE_VIGA, destravados=p.lb, do_portico=do_portico)
        return pior, []
    s, dobrado = secao(p.perfil), pf.perfil(p.perfil).familia in pf.DOBRADOS
    n, vx, vy, mx, my = -esf[..., 0], esf[..., 1], esf[..., 2], esf[..., 4], esf[..., 5]
    pior, avisos = _Pior(), []
    lb = p.destravado
    r = _rd_fixas(s, aco, dobrado, round(p.lx, 4), round(p.ly, 4), round(lb, 4), round(p.L, 4))
    tol = 1e-3                                                                    # kN e kN·m
    if s.forma == "L":
        b = p.elemento
        if not (getattr(b, "articulada_inicio", False) and getattr(b, "articulada_fim", False)) or \
                getattr(b, "carga_permanente", 0.0) or getattr(b, "carga_variavel", 0.0):
            raise ba.NaoPrevisto("flexão de cantoneira: só verifica rotulada nas duas pontas e sem carga no vão")
        mx, my, vx, vy = (np.zeros_like(n) for _ in range(4))
        avisos.append("A flexão do peso próprio da cantoneira não está na conta.")
        esb = max(p.lx, p.ly) / s.rmin
        if n.max() > tol and esb > 200.0:                                         # não chega à resistência (5.3.7)
            pior.por("Esbeltez", esb, 200.0, "", "—", "Esbelta demais para trabalhar à compressão", None, "5.3.7")
            return pior, avisos
    tem_mx, tem_my = np.abs(mx).max() > tol, np.abs(my).max() > tol
    r_my = _exigir(r["MY"]) if tem_my else None
    r_c = _exigir(r["C"]) if n.max() > tol else None
    r_t = _exigir(r["T"]) if n.min() < -tol else None
    nex, ney = (math.pi ** 2 * E * i / comp ** 2 * 1e3 for i, comp in ((s.ix, p.lx), (s.iy, p.ly)))
    for nome, v, chave, item in ((VY, vy, "VY", "5.4.3"), (VX, vx, "VX", "5.4.3")):
        if np.abs(v).max() > tol:
            rd = _exigir(r[chave])
            c, k = np.unravel_index(np.abs(v).argmax(), v.shape)
            pior.por(nome, abs(v[c, k]), rd.rd, "kN", nomes[c], rd.modo, float(x[k]), "9.8.3" if dobrado else item, rd.passos)
    torce = float(np.abs(esf[..., 3]).max()) if s.forma in do.CAIXAS else 0.0
    if torce and torce > tp.DESPREZIVEL * mono.torcao(replace(s, forma="TR"), aco, p.L).rd:      # entre cordões espaçados os dois perfis torcem como abertos
        fluxo = torce / (2 * (s.h - s.tw) * (s.b - s.tw)) / 100                                  # Bredt
        avisos.append(f"Conta com solda contínua entre os dois perfis, por causa da torção: {fluxo:.2f} kN/cm em cada linha.".replace(".", ",", 1))
    else:
        avisos += _ligacoes_do_composto(s, p, r_c is not None, r_t is not None)
    axial = np.zeros_like(n)
    for parte, rd, nome, item in ((n, r_c, "Compressão", "9.7" if dobrado else "5.3"), (-n, r_t, "Tração", "9.6" if dobrado else "5.2")):
        if rd is not None:
            axial = np.maximum(axial, np.maximum(parte, 0.0) / rd.rd)
            c, k = np.unravel_index(parte.argmax(), parte.shape)
            pior.por(nome, parte[c, k], rd.rd, "kN", nomes[c], rd.modo, float(x[k]), item, rd.passos)
    if p.tipo == "Viga" and axial.max() < AXIAL_DE_VIGA:
        pass
    elif r_c is not None:
        esb = max(p.lx, p.ly) / s.rmin if s.forma == "L" else max(p.lx / s.rx, p.ly / s.ry)
        pior.por("Esbeltez", esb, 200.0, "", "—", "", None, "9.7.4" if dobrado else "5.3.7")
    elif r_t is not None:
        pior.por("Esbeltez", max(p.L / s.rmin, 0.0), 300.0, "", "—", "", None, "9.6" if dobrado else "5.2.8")
    caixao = s.forma in do.CAIXAS
    de_t = replace(s, forma="TR") if caixao else s                                # o caixão torce como o tubo retangular (D-4240)
    com_torcao = [c for c, nome in enumerate(nomes) if (caixao and not nome.endswith(SOMAS) or not caixao and (nome.endswith(SOMAS) or s.forma in tb.TUBOS))
                  and (direta is not None or np.abs(esf[c, :, 3]).max() > tol)] if tb.tem_conta(de_t) else []
    if do_portico is not None and s.forma in tp.SO_LIVRE:                         # só o cisalhamento
        zeros = np.zeros_like(n)
        corte = sum(np.abs(v) / _exigir(r[chave]).rd if np.abs(v).max() > tol else zeros for v, chave in ((vy, "VY"), (vx, "VX")))
        tp.verificar(pior, TORCAO, tp.Tensoes.so_livre(s), aco, aco.fy / GAMA_A1, do_portico, nomes, x, esf[..., 3], zeros, zeros, corte)
        do_portico = None
    if not (tem_mx or tem_my or com_torcao or do_portico is not None):
        return pior, avisos
    nc = np.maximum(n, 0.0).max(axis=1)                                           # C.2.2, com a carga no vão (Cm = 1)
    if (nc >= min(nex, ney)).any():
        c = int(nc.argmax())
        pior.por("Axial com flexão", nc[c], min(nex, ney), "kN", nomes[c], "Flambagem elástica da barra", None, "C.2.2", razao=math.inf)
        return pior, avisos
    b1x, b1y = (1.0 / (1.0 - nc / ne) for ne in (nex, ney))
    mxa, mya = np.abs(mx) * b1x[:, None], np.abs(my) * b1y[:, None]
    razao_y = mya / r_my.rd if tem_my else np.zeros_like(n)
    if tem_my:
        c, k = np.unravel_index(mya.argmax(), mya.shape)
        pior.por(MY, mya[c, k], r_my.rd, "kN·m", nomes[c], r_my.modo, float(x[k]), "9.8" if dobrado else "5.4.2 e Anexo D", r_my.passos)
    razao_x = np.zeros_like(n)
    if tem_mx:
        for q, (a, b) in enumerate(p.trechos):
            dentro = (x >= a - 1e-9) & (x <= b + 1e-9)
            for c, em_cima in itertools.product(range(len(nomes)), (True, False) if s.forma == "2L" else (True,)):
                aqui = dentro & ((mx[c] < 0) == em_cima) if s.forma == "2L" else dentro          # My positivo traciona em cima
                pico = float(mxa[c, aqui].max(initial=0.0))           # vazio no trecho menor que o passo das estações (AS.5)
                if pico <= tol:
                    continue
                sem_cb = q in p.lb or nomes[c].endswith(SOMAS)                    # a envoltória da escada não é um diagrama: Cb = 1 (D-3810)
                rd = _rd_mx(s, aco, dobrado, round(p.lb.get(q, b - a), 4), 1.0 if sem_cb else _cb(x, mx[c], a, b), em_cima)
                razao_x[c, aqui] = np.maximum(razao_x[c, aqui], mxa[c, aqui] / rd.rd)
                if MX not in pior or pico / rd.rd > pior[MX].aproveitamento:
                    k = int(np.where(aqui, mxa[c], -1.0).argmax())
                    pior.por(MX, pico, rd.rd, "kN·m", nomes[c], rd.modo, float(x[k]), "9.8" if dobrado else "5.4.2 e Anexo D", rd.passos)
    if dobrado and tem_mx:                                                        # 9.8.4, sem enrijecedor transversal
        rd = _exigir(r["VY"])
        m0 = _m0_dobrado(s, aco)
        soma = (mxa / m0) ** 2 + (np.abs(vy) / rd.rd) ** 2
        c, k = np.unravel_index(soma.argmax(), soma.shape)
        pior.por("Momento com cortante", soma[c, k], 1.0, "", nomes[c], "", float(x[k]), "9.8.4",
                 (ba.Passo("M0,rd", m0, "kN·m", "9.8.2.1"), ba.Passo("Msd/M0,rd", float(mxa[c, k]) / m0), ba.Passo("Vsd/Vrd", float(abs(vy[c, k])) / rd.rd)))
    momentos = razao_x + razao_y
    # 14762 (9.9.1) é a soma direta; 8800, 5.5.1.2
    total = axial + momentos if dobrado else np.where(axial >= 0.2, axial + 8 / 9 * momentos, axial / 2 + momentos)
    if (axial.max() > 1e-6) or (tem_mx and tem_my):
        c, k = np.unravel_index(total.argmax(), total.shape)
        pior.por("Axial com flexão" if axial.max() > 1e-6 else "Flexão nos dois planos", total[c, k], 1.0, "", nomes[c], "", float(x[k]),
                 "9.9" if dobrado else "5.5.1.2",
                 (ba.Passo("Nsd/Nrd", float(axial[c, k])), ba.Passo("Mx,sd/Mx,rd", float(razao_x[c, k])),
                  ba.Passo("My,sd/My,rd", float(razao_y[c, k])), ba.Passo("B1x", float(b1x[c]), "", "C.2.2"),
                  ba.Passo("B1y", float(b1y[c]), "", "C.2.2")))
    if do_portico is not None:                                                    # D-4240
        corte = sum(np.abs(v) / _exigir(r[chave]).rd for v, chave in ((vy, "VY"), (vx, "VX")))
        sigma = min(aco.fy / GAMA_A1, _exigir(r["MY"]).rd / s.wy / 1e3)
        tp.verificar(pior, TORCAO, tp.Tensoes.de([s]), aco, sigma, do_portico, nomes, x, esf[..., 3], total,
                     axial + tb.flexoes(s, aco, razao_x, mxa, razao_y, mya), corte)
    if com_torcao:                                                                # AS.10f (D-3813)
        t = esf[com_torcao][..., 3]
        por_t, passos = (q := tb.razoes(de_t, aco, p.L, _exigir(r["MY"]).rd))[:2], q[2]
        corte = sum(np.abs(v[com_torcao]) / _exigir(r[chave]).rd for v, chave in ((vy, "VY"), (vx, "VX")))
        momentos = tb.flexoes(de_t, aco, razao_x, mxa, razao_y, mya)[com_torcao]
        dela, dos_passos = (0.0, 0.0), lambda k: ()
        if direta is not None:
            da_secao, (bim, livre, empenada) = tb.na_aberta(s), direta
            dela = da_secao.por_bimomento * bim * por_t[0] / da_secao.normal, (da_secao.livre * livre + da_secao.empenada * empenada) * por_t[1] / da_secao.corte
            dos_passos = lambda k: (ba.Passo("bimomento do guarda-corpo", float(bim[k]), "kN·m²", "D-3724"), ba.Passo("T de Saint-Venant dele", float(livre[k]), "kN·m"),  # noqa: E731
                                    ba.Passo("T do empenamento dele", float(empenada[k]), "kN·m"))
        soma = tb.com_flexao(de_t, t, por_t, axial[com_torcao], momentos, corte, dela)
        c, k = np.unravel_index(soma.argmax(), soma.shape)
        if soma[c, k] > 0.0:
            pior.por(TORCAO, soma[c, k], 1.0, "", nomes[com_torcao[c]], "", float(x[k]), "5.5.2.2" if de_t.forma in tb.TUBOS else "5.5.2.3", (
                ba.Passo("TSd" if direta is None else "TSd das outras peças", float(abs(t[c, k])), "kN·m"), *dos_passos(k), *passos, ba.Passo("Nsd/Nrd", float(axial[com_torcao][c, k])), ba.Passo("ΣMsd/Mrd", float(momentos[c, k])),
                ba.Passo("ΣVsd/Vrd", float(corte[c, k]))))
    return pior, avisos


def _descidas(p: _Peca, snap, resultados, raras, ests, para=(0.0, 0.0, -1.0)) -> dict | None:
    """Caso → deslocamento (m) em cada estação na direção `para`, de partida a descida; None na barra quase nessa direção, em que não é
    flecha."""
    casos = {n for c in raras for n, _f in c.parcelas}
    if not casos:
        return None
    eixo = resultados[next(iter(casos))].eixos[p.barras[0].id][0]
    if abs(float(np.dot(eixo, para))) > 0.985:
        return None
    w = {}
    for caso in casos:
        r = resultados[caso]
        desl = [(cm.deslocamento_na_estacao(snap, r, e, com_momento=True), r.eixos[e.barra]) for e in ests]
        w[caso] = np.array([sum(d[k] * float(np.dot(ex[k], para)) for k in range(3)) for d, ex in desl])
    return w


def _flecha(p: _Peca, w: dict, raras, x, limite: float, pior: _Pior, fator: float = 1.0, nome: str = "Flecha") -> None:
    """`fator`: inércia do perfil do pórtico sobre a do perfil verificado."""
    def medidas(total, lados=(), extras=()):
        """(estações, de onde se mede, vão) de cada vão entre os pilares por onde a barra passa (D-3731). Na emendada, os `lados` são o que a
        linha passa da peça (D-3181), e os `extras`, as descidas nas estações deles."""
        if lados:
            onde_i, onde_j = [-d for d in lados[0].alem], [p.L + d for d in lados[1].alem]
            livre, sem, na_passagem = ("".join(q for q, lado in zip("ij", lados) if getattr(lado, campo)) for campo in ("solta", "sem_pilar", "sem_apoio"))
        else:
            onde_i, onde_j, livre, sem, na_passagem, extras = [0.0], [p.L], p.livre, p.sem_pilar, "", (total[0], total[-1])
        n, (inicio, fim) = len(onde_i), (onde_i[-1], onde_j[-1])
        xs, ws = [*onde_i[::-1], *x, *onde_j], [*extras[:n][::-1], *total, *extras[n:]]
        apoios = [*onde_i[:-1][::-1], *p.apoios, *onde_j[:-1]]
        cortes = [inicio, *apoios, fim]
        # a medida de ponta a ponta fica junto: se um dos apoios ceder, ela pega o vão inteiro
        for a, b in [*zip(cortes, cortes[1:]), *([(inicio, fim)] if apoios else [])]:
            onde = np.flatnonzero((x > a - 1e-6) & (x < b + 1e-6))
            if not len(onde) or b - a < 1e-6:
                continue
            de_a, de_b = np.interp((a, b), xs, ws)
            i, j = a == inicio, b == fim
            # a ponta livre, em relação ao apoio; a que não está em pilar e recebe outra peça, das duas maneiras: a peça pode ser carga ou apoio
            if j and "j" in livre or i and "i" in livre:
                yield onde, de_a if j and "j" in livre else de_b, 2.0 * (b - a)   # Tabela B.1, nota a: o dobro no balanço
            else:
                yield onde, de_a + (de_b - de_a) * (x[onde] - a) / (b - a), b - a
            if apoios and i and j:
                continue
            if "i" in (na_passagem if j and lados and lados[1].passa else sem if not j else "") and i:
                yield onde, de_b, 2.0 * (b - a)
            if "j" in (na_passagem if i and lados and lados[0].passa else sem if not i else "") and j:
                yield onde, de_a, 2.0 * (b - a)

    for c in raras:
        total = sum(f * w[n] for n, f in c.parcelas)
        total, extras = total[:len(x)], total[len(x):]                            # depois das estações, as dos vãos e as da linha
        casos = []
        extras, da_linha = np.split(extras, [sum(1 + (v.fim is not None) for v in p.vaos)])
        extras = iter(extras)
        for v in p.vaos:
            dentro = np.flatnonzero((x > v.trecho[0] - 1e-6) & (x < v.trecho[1] + 1e-6))
            de_a = next(extras)
            if v.fim is None:
                casos.append((dentro, de_a, 2.0 * v.L))                           # Tabela B.1, nota a: o dobro no balanço
            else:
                casos.append((dentro, de_a + (next(extras) - de_a) * (x[dentro] - v.desde) / v.L, v.L))
        if p.linha:
            casos += medidas(total, p.linha, da_linha)
        if p.duvida or not p.linha:                                               # se a emenda estiver apoiada, vale o vão da peça
            casos += medidas(total)
        for onde, reta, L in casos:
            rel = np.abs(total[onde] - reta) * fator
            k = int(rel.argmax())
            if rel[k] > 1e-7:
                pior.por(nome, rel[k] * 1e3, L / limite * 1e3, "mm", c.nome, f"vão/{L / rel[k]:.0f}, limite vão/{limite:.0f}", float(x[onde[k]]),
                         "Tabela B.1")


class Verificador:
    """As peças de aço do pórtico com os esforços das combinações prontos. `peca(k)` verifica a peça com o perfil dela; `peca(k, nome)`, com
    outro perfil e os mesmos esforços, para a escolha do mais leve (MET.21b)."""

    def __init__(self, projeto, edificio, portico, checar=None):
        """`portico`: (snapshot, resultados dos casos, ...) de `portico_resolvido`. `checar`: chamada entre as peças, para cancelar."""
        self.edificio = edificio
        self.snap, self.resultados = snap, resultados = portico[0], portico[1]
        self.checar = checar or (lambda: None)
        self._v = lambda chave: cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor
        um = next(iter(resultados.values()))
        self._juncoes = _Pecas(edificio, snap, um.eixos, self._v("metalicas_travamento_lateral") == NAS_PECAS)
        self.pecas = self._juncoes.todas()
        self.avisos: list[str] = []
        self._w: dict[int, list] = {}
        self._da_escada: dict[int, tuple] = {}                   # peça → (mínimo, máximo) do que a escada marinheiro soma, por estação (AS.10c)
        self._soma_de: dict[int, str] = {}                       # peça → o que se somou a ela, no nome da combinação
        self.marinheiros = NoPortico(edificio, snap, self._gamas_das_escadas())
        self.corrimao = DoCorrimao(edificio, snap, self._v("metalicas_gama_variavel"), self._juncoes, self.pecas)
        if not self.pecas:
            return
        self.ultimas, self.raras, self.avisos = combinacoes(projeto, edificio, snap, resultados)
        self.avisos += (vento_cobertura.avisos_do_edificio(edificio) if vento.ligado(projeto, edificio) else
                        vento_paredes.sem_vento(edificio, motivo="o vento está desligado no pórtico"))
        if vento.ligado(projeto, edificio) and vento_paredes.ligado(edificio):
            self.avisos += vento_paredes.Paredes(edificio, snap).avisos
        if self._juncoes.emendadas:
            nomes = sorted(set(self._juncoes.emendadas))
            self.avisos.append(f"Barras emendadas em linha, sem apoio certo no nó da emenda: {', '.join(nomes[:8])}{'…' if len(nomes) > 8 else ''}. "
                               "A flambagem, a flexão e a flecha contam a linha até o apoio seguinte (D-3181 e D-3508); uma barra só dá resultado menos conservador.")
        casos = list(resultados)
        self._fatores = np.array([[sum(f for n, f in c.parcelas if n == caso) for caso in casos] for c in self.ultimas])
        grupos = [(b.id, self.corrimao.estacoes(b.id, self.marinheiros.estacoes(b.id, cm.estacoes(snap, b.id, 8)))) for p in self.pecas for b in p.barras]
        preparo: dict = {}
        blocos = np.stack([np.asarray(cm.esforcos_em_bloco(snap, resultados[c], grupos, preparo)) for c in casos])     # caso × estação × 6
        self._nomes = [c.nome for c in self.ultimas]
        self._locais = {x.id: q.nome for q in edificio.pavimentos for x in q.vigas}
        local, de_qual = vento_cobertura.com_succao_local(edificio, snap) if vento.ligado(projeto, edificio) else (None, {})
        self._local = (local, cm.resolver_casos(local)) if local is not None else (None, {})
        em_local = np.stack([np.asarray(cm.esforcos_em_bloco(local, self._local[1][c.id], grupos)) for c in local.casos]) if local is not None else None
        self._estacoes, i, g = [], 0, 0
        self._acrescimo: dict[int, np.ndarray] = {}              # terça → caso da sucção local × estação × 6
        for p in self.pecas:
            meus = grupos[g:g + len(p.barras)]
            ests = [e for _b, es in meus for e in es]
            x = np.array([p.x[k] + e.x for k, (_b, es) in enumerate(meus) for e in es])
            self._estacoes.append((ests, x, blocos[:, i:i + len(ests)]))
            if p.tipo in NAS_TELHAS and em_local is not None and np.abs(em_local[:, i:i + len(ests)]).max() > 1e-6:
                self._acrescimo[len(self._estacoes) - 1] = em_local[:, i:i + len(ests)]
            g += len(p.barras)
            i += len(ests)
        self._do_conjunto: dict[int, list] = {}                  # peça → (estações, posição no esforço, acréscimo por combinação)
        self._com_succao(de_qual)
        self._so_tracao(edificio)
        self._trelicados(edificio)
        self.nos_trelicados = {self.pecas[k].elemento.id for _c, _q, _m, ks, _a in self.conjuntos for k in ks if k is not None}
        self._com_marinheiros(grupos)
        self.torcao = tp.DoPortico(self._juncoes, self.pecas, lambda k: self._estacoes[k][1], self._torcoes, _fracoes)

    def _torcoes(self, k: int) -> np.ndarray:
        """kN·m, combinação × estação: a torção de todas as combinações do pórtico, com as da sucção local mesmo na peça sem ela, para a barra inteira ter as mesmas."""
        t = self._fatores @ self._estacoes[k][2][..., 3]
        locais = t[self._repetidas] + (self._fatores_locais @ self._acrescimo[k][..., 3] if k in self._acrescimo else 0.0)
        return np.concatenate([t, locais])

    def _torcao(self, k: int, p: _Peca):
        """(bimomento, T de Saint-Venant, T do empenamento), combinação × estação, das combinações sem a escada nem o guarda-corpo (D-4240)."""
        s = na_altura(p.perfil, 0.0) if pf.perfil(p.perfil).alturas else secao(p.perfil)
        if s.forma in tp.SO_LIVRE:
            t = np.abs(self._do_portico(k)[..., 3])
            return (0.0 * t, t, 0.0 * t) if t.max() > tp.RUIDO else None
        if s.forma not in tb.ABERTAS or not tb.tem_conta(s) or (q := self.torcao.esforcos(k, p)) is None:
            return None
        q = [e if k in self._acrescimo else e[:len(self._nomes)] for e in q]
        return tuple(np.concatenate([e, e]) if k in self._do_conjunto else e for e in q)

    def _com_marinheiros(self, grupos) -> None:
        """D-3810 e D-3724: as peças do pórtico que a escada marinheiro ou o guarda-corpo solicita repetem cada combinação com a força deles."""
        da_escada = self._da_escada
        for quem, nome in ((self.marinheiros, SOMA), (self.corrimao, NO_CORRIMAO)):
            for k, (menos, mais) in quem.envoltorias(self.pecas, grupos, self._juncoes.linhas, set(self._juncoes.emendadas)).items() if quem else ():
                antes = da_escada.get(k)
                da_escada[k] = (menos, mais) if antes is None else (antes[0] + menos, antes[1] + mais)
                self._soma_de[k] = nome if antes is None else OS_DOIS
        for k, p in enumerate(self.pecas):
            self.corrimao.direta(k, p, self._estacoes[k][1])     # já com o que chega às pontas, que `escadas` avisa
        if not da_escada:
            return
        frouxas = {k: float(-da_escada[k][0][:, 0].min()) for k in da_escada if k in self._x}
        zeros = lambda k: (np.zeros_like(self._estacoes[k][2][0]),) * 2  # noqa: E731
        for n, bordas in self._borda.items():                    # e comprime a borda do painel, como em `_do_portico`
            for dentro, diagonal, razao in bordas:
                s = max(frouxas.get(diagonal, 0.0), frouxas.get(self._x[diagonal], 0.0))
                if s > 0.0:
                    menos, mais = da_escada.get(n, zeros(n))
                    da_escada[n] = menos - np.outer(s * razao * dentro, (1.0, 0.0, 0.0, 0.0, 0.0, 0.0)), mais
        for a, b in {tuple(sorted((k, self._x[k]))) for k in frouxas}:           # no X só à tração, o que comprime uma diagonal puxa a outra
            for k, outra in ((a, b), (b, a)):
                menos, mais = (x.copy() for x in da_escada.get(k, zeros(k)))
                menos[:, 0], mais[:, 0] = 0.0, mais[:, 0] + frouxas.get(outra, 0.0)
                da_escada[k] = menos, mais

    def _gamas_das_escadas(self) -> dict:
        from estructo.aco import escadas
        return {k: self._v(f"metalicas_{k}") for k in escadas.CRITERIOS}

    def _com_succao(self, de_qual: dict[str, str]) -> None:
        """D-3110: cada combinação com vento se repete nas terças com o acréscimo da sucção local da mesma direção, com o fator do vento."""
        ordem = {c.id: k for k, c in enumerate(self._local[0].casos)} if self._local[0] is not None else {}

        def do_vento(c):
            return next(((n, f) for n, f in c.parcelas if n in de_qual and f > 0.0), None)
        com = [(k, c, *do_vento(c)) for k, c in enumerate(self.ultimas) if do_vento(c)]
        self._repetidas = np.array([k for k, *_ in com], dtype=int)
        self._nomes_locais = [f"{c.nome}{LOCAL}" for _k, c, _n, _f in com]
        self._fatores_locais = np.zeros((len(com), len(ordem)))
        for i, (_k, _c, n, f) in enumerate(com):
            self._fatores_locais[i, ordem[de_qual[n]]] = f
        self._raras_locais = [replace(c, nome=f"{c.nome}{LOCAL}", parcelas=(*c.parcelas, (de_qual[v[0]], v[1])))
                              for c in self.raras if (v := do_vento(c))]

    def _nomes_da(self, k: int) -> list[str]:
        nomes = self._nomes + self._nomes_locais if k in self._acrescimo else self._nomes
        nomes = nomes * 2 if k in self._do_conjunto else nomes
        soma = self._soma_de.get(k, SOMA if self.marinheiros else NO_CORRIMAO)
        return nomes + [n + soma for n in nomes] * 2 if k in self._da_escada else nomes

    def _raras_da(self, k: int) -> list:
        return self.raras + self._raras_locais if k in self._acrescimo else self.raras

    def _so_tracao(self, edificio) -> None:
        """D-3077: no X só à tração, a força da diagonal comprimida passa à outra e às peças da borda do painel. É um estado que se equilibra
        sozinho: +s nas duas diagonais, −s·cos nas travessas e −s·sen nos montantes, com s a compressão que some."""
        self._x: dict[int, int] = {}                             # peça → a outra diagonal
        self._borda: dict[int, list] = defaultdict(list)         # peça → (estações na borda, uma diagonal, razão dos comprimentos)
        pares = bm.pares_em_x(edificio)
        onde = {p.elemento.id: k for k, p in enumerate(self.pecas) if p.elemento.id in pares}
        frouxas = {k for k in onde.values() if all(b.modificadores == MEIA_AREA for b in self.pecas[k].barras)}
        self._x = {onde[a]: onde[b] for a, b in pares.items() if {onde.get(a), onde.get(b)} <= frouxas}
        sozinhas = [p.rotulo for k, p in enumerate(self.pecas) if getattr(p.elemento, "so_tracao", False) and k not in self._x]
        if sozinhas:
            self.avisos.append(f"Só à tração sem par em X (Contraventamento ou Tirante, mesmo perfil, cruzando no meio, sem outra peça ligada "
                               f"entre as pontas), verificadas também à compressão: "
                               f"{', '.join(sozinhas[:12])}{f' e mais {len(sozinhas) - 12}' if len(sozinhas) > 12 else ''}.")
        if not self._x:
            return
        self.avisos.append("Diagonais só à tração: nas bases dos painéis em X, as reações horizontais são as do pórtico elástico e dividem entre os "
                           "dois apoios a força que a diagonal tracionada leva a um só. Confira fundação e placa de base com a força inteira.")
        xyz = {n.id: np.array((n.x, n.y, n.z)) for n in self.snap.nos}
        apoios = [xyz[v.no] for v in self.snap.vinculos]
        incompletos = []
        for k, outra in self._x.items():
            if outra < k:
                continue
            a, b = self.pecas[k].elemento, self.pecas[outra].elemento
            lados = [(np.array(u), np.array(v)) for u in (a.inicio, a.fim) for v in (b.inicio, b.fim)]
            if not all(self._na_borda(xyz, apoios, u, v, k, a.comprimento) for u, v in lados):
                incompletos.append(f"{a.nome} e {b.nome}")
        if incompletos:
            self.avisos.append(f"Painel em X sem perfil de aço em toda a borda (peça que falta, de concreto ou a mais de {100 * NA_BORDA:.0f} cm das "
                               f"pontas): a compressão que as diagonais só à tração passam à borda não foi somada ali. {', '.join(incompletos[:12])}"
                               f"{f' e mais {len(incompletos) - 12}' if len(incompletos) > 12 else ''}.")

    def _na_borda(self, xyz, apoios, u, v, k: int, diagonal: float) -> bool:
        """Marca as barras de pilar, viga e outras peças que estão na borda de `u` a `v` do painel da diagonal `k`. Falso se elas não cobrem a
        borda; entre dois apoios não precisa de peça."""
        lado, coberto = float(np.linalg.norm(v - u)), 0.0
        if lado < 0.05 or all(any(np.linalg.norm(p - q) <= NA_BORDA for q in apoios) for p in (u, v)):
            return True
        eixo = (v - u) / lado
        for n, p in enumerate(self.pecas):
            if n in self._x:
                continue
            na_borda = set()
            for b in p.barras:
                s = [(float(np.dot(xyz[no] - u, eixo)), float(np.linalg.norm(xyz[no] - u - np.dot(xyz[no] - u, eixo) * eixo)))
                     for no in (b.no_i, b.no_j)]
                if all(-NA_BORDA <= t <= lado + NA_BORDA and d <= NA_BORDA for t, d in s) and abs(s[1][0] - s[0][0]) > NA_BORDA / 2:
                    na_borda.add(b.id)
                    coberto += abs(s[1][0] - s[0][0])
            if na_borda:
                self._borda[n].append((np.array([e.barra in na_borda for e in self._estacoes[n][0]]), k, lado / diagonal))
        return coberto >= lado - 2 * NA_BORDA

    def _trelicados(self, edificio) -> None:
        """D-3144: o pilar treliçado inteiro entre os travamentos (`pilar_trelicado`). O que a 2ª ordem dele acrescenta ao pórtico entra nas
        barras: axial nos banzos, cortante nas diagonais, e cortante com flexão nos banzos e nas travessas quando não há diagonal."""
        self.conjuntos: list[tuple] = []                         # (Conjunto ou None, PilarTrelicado, motivo, peças dos banzos, acréscimos)
        pilares, desfeitos = pilares_trelicados(edificio)
        if desfeitos:
            self.avisos.append(f"Pilar treliçado com banzo apagado ou mudado de lugar à mão ({', '.join(desfeitos)}): a flambagem do pilar inteiro "
                               "não foi verificada.")
        onde = {p.elemento.id: k for k, p in enumerate(self.pecas)}
        for q in pilares:
            ks = [onde.get(b.id) for b in q.banzos]
            if None in ks:
                self.conjuntos.append((None, q, "falta banzo no pórtico", [], []))
                continue
            if any(pf.perfil(b.perfil).alturas for b in q.banzos):
                self.conjuntos.append((None, q, "banzo de altura variável: fora do cálculo do pilar treliçado", ks, []))
                continue
            presos, livre = self._travamentos(q, ks)
            try:
                c = pt.Conjunto(q, lambda b: secao(b.perfil), presos, livre, K_FLAMBAGEM[BALANCO])
            except ba.NaoPrevisto as erro:
                self.conjuntos.append((None, q, str(erro), ks, []))
                continue
            centros = (np.arange(round(q.comprimento / q.painel)) + 0.5) * q.painel
            normais = np.stack([[np.interp(centros, self._estacoes[k][1], -linha) for linha in self._esforcos(k)[..., 0]] for k in ks])
            da_alma = np.zeros(normais.shape[1:])
            for b, _eixo, papel in q.alma:
                if papel == "Diagonal" and b.id in onde:
                    reta = np.subtract(b.fim, b.inicio)
                    n = int(np.dot(np.add(b.inicio, reta / 2) - q.pe, q.t) / q.painel)
                    da_alma[:, n] -= self._esforcos(onde[b.id])[..., 0].mean(axis=1) * abs(float(np.dot(reta, q.t))) / b.comprimento
            achados = c.acrescimos(normais, centros, da_alma)
            self.conjuntos.append((c, q, "", ks, achados))
            self._somar_ao_conjunto(c, q, ks, onde, achados)

    def _travamentos(self, q, ks) -> tuple[list[list[float]], list[bool]]:
        """Por eixo do pilar treliçado: as abscissas seguras de fora, com a base, e se o topo está livre."""
        presos, livre = [], []
        for w in q.eixos:
            seguros = {0.0}
            for k in ks:
                p = self.pecas[k]
                for x, no in zip(p.x[1:], (b.no_j for b in p.barras)):
                    if self._juncoes.segura_pilar(no, q.ids, w):
                        seguros.add(q.comprimento if q.comprimento - x < pt.JUNTO else x)
            juntos: list[float] = []
            for x in sorted(seguros):
                if not juntos or x - juntos[-1] > pt.JUNTO:
                    juntos.append(x)
            presos.append(juntos)
            livre.append(juntos[-1] < q.comprimento)
        return presos, livre

    def _somar_ao_conjunto(self, c, q, ks, onde, achados) -> None:
        nb, nc = len(ks), len(self._nomes)

        def somar(k, dentro, posicao, valor):
            if dentro.any() and np.abs(valor).max() > 1e-9:
                self._do_conjunto.setdefault(k, []).append((dentro, posicao, valor))
        for i, k in enumerate(ks):
            x = self._estacoes[k][1]
            soma, curvas = np.zeros((nc, len(x))), np.zeros((nc, len(x)))
            for t, _n, _m1, curva, mais, _fora in achados:
                dentro = (x >= t.x0 - 1e-6) & (x <= t.x1 + 1e-6)
                braco = q.h[t.eixo] * c.lados
                soma = np.maximum(soma, np.where(dentro, (mais / braco)[:, None], 0.0)) if len(q.h) == 1 else \
                    soma + np.where(dentro, (mais / braco)[:, None], 0.0)
                curvas = np.maximum(curvas, np.where(dentro, (curva / braco)[:, None], 0.0))          # a curvatura inicial é num plano por vez
                if q.so_travessas:
                    v = t.cortante(curva + mais) / nb
                    _i, iv, im = pt.no_plano(q.banzos[i], q.eixos[t.eixo], secao(q.banzos[i].perfil))
                    somar(k, dentro, iv, v)
                    somar(k, dentro, im, v * q.painel / 2)
            somar(k, np.ones(len(x), dtype=bool), 0, soma + curvas)
        for b, eixo, papel in q.alma:
            k = onde.get(b.id)
            if k is None or papel == "Montante" and not q.so_travessas:
                continue
            z = float(np.dot(np.subtract([(u + v) / 2 for u, v in zip(b.inicio, b.fim)], q.pe), q.t))
            for t, _n, _m1, curva, mais, _fora in achados:
                if t.eixo != eixo or not t.x0 - 1e-6 <= z <= t.x1 + 1e-6:
                    continue
                v, h0, tudo = t.cortante(curva + mais) / c.lados, q.h[eixo], np.ones(len(self._estacoes[k][1]), dtype=bool)
                if papel == "Diagonal":
                    somar(k, tudo, 0, v * b.comprimento / h0)
                    continue
                _i, iv, im = pt.no_plano(b, q.t, secao(b.perfil))
                somar(k, tudo, iv, v * q.painel / h0)
                somar(k, tudo, im, v * q.painel / 2)

    def _pilar_inteiro(self, c, q, motivo: str, ks, achados) -> PerfilVerificado:
        """O pilar treliçado como uma peça: a compressão com a força crítica do conjunto e o banzo mais comprimido com a 2ª ordem."""
        b = q.banzos[0]
        perfis = Counter(x.perfil for x in q.banzos)
        dados = dict(elemento_id=b.id, nome=q.nome, tipo=PILAR_TRELICADO, perfil=" + ".join(f"{n} × {p}" for p, n in perfis.items()),
                     comprimento=q.comprimento, aco=buscar_aco(self._v(CRITERIO_DO_ACO[pf.perfil(b.perfil).familia])).nome,
                     flambagem=(0.0, 0.0), destravado=0.0, barras=(), banzos=tuple(x.id for x in q.banzos))
        if motivo:
            return PerfilVerificado(**dados, motivo=motivo)
        maiores = [max(t.kl for t in c.trechos if t.eixo == e) for e in range(len(q.h))]
        dados["flambagem"] = (maiores[0], maiores[1] if len(maiores) > 1 else self.pecas[ks[0]].ly)
        pior, area, rd0, rd1 = _Pior(), 0.0, 0.0, math.inf
        try:
            for k in ks:
                p, aco, _f = self._com(k, "")
                s, dobrado = secao(p.perfil), pf.perfil(p.perfil).familia in pf.DOBRADOS
                curto = mono.compressao_sem_flambagem(s, aco) if s.forma == "2L" else _exigir(_rd_fixas(s, aco, dobrado, CURTO, CURTO, CURTO)["C"])
                area, rd0 = area + s.area * aco.fy * 1e3, rd0 + curto.rd
                r1 = _exigir(_rd_fixas(s, aco, dobrado, round(p.lx, 4), round(p.ly, 4), round(p.destravado, 4), round(p.L, 4))["C"])
                rd1 = min(rd1, r1.rd)
        except ba.NaoPrevisto as erro:
            return PerfilVerificado(**dados, motivo=str(erro))
        for t, n, m1, curva, mais, fora in achados:
            if n.max() <= 1e-3:
                continue
            plano = "" if len(q.h) == 1 else f" ({'largura' if t.eixo == 0 else 'profundidade'})"
            lam0 = math.sqrt(area / t.ncr)
            chi, i = ba.fator_chi(lam0), int(n.argmax())
            passos = (ba.Passo("KL", t.kl, "m"), ba.Passo("Ne sem a alma", t.ne, "kN", "EN 1993-1-1, 6.4.2"),
                      ba.Passo("Sv", t.sv, "kN", "EN 1993-1-1, 6.4"), ba.Passo("Ne", t.ncr, "kN", "5.3.6.4"), ba.Passo("λ0", lam0, "", "5.3.3.2"),
                      ba.Passo("χ", chi, "", "5.3.3.1"), ba.Passo("Rd dos banzos sem flambagem", rd0, "kN"))
            pior.por("Compressão do conjunto", n[i], chi * rd0, "kN", self._nomes[i], f"Flambagem no plano do treliçado{plano}", None, "5.3.6.4", passos,
                     math.inf if fora.any() else None)
            pior.por("Esbeltez", math.pi * math.sqrt(E * 1e3 * sum(secao(x.perfil).area for x in q.banzos) / t.ncr), 200.0, "", "—", "", None, "5.3.7")
            banzo = n / len(ks) + (m1 + curva + mais) / (q.h[t.eixo] * c.lados)
            i = int(banzo.argmax())
            passos = (ba.Passo("N", float(n[i]), "kN"), ba.Passo("M do pórtico", float(m1[i]), "kN·m"),
                      ba.Passo("M da curvatura inicial", float(curva[i]), "kN·m", "EN 1993-1-1, 6.4.1"),
                      ba.Passo("M da 2ª ordem do pilar", float(mais[i]), "kN·m", "EN 1993-1-1, 6.4.1"))
            pior.por("Banzo mais comprimido", banzo[i], rd1, "kN", self._nomes[i], "Com a curvatura inicial e a 2ª ordem do pilar", None, "5.3",
                     passos, math.inf if fora.any() else None)
        return PerfilVerificado(**dados, verificacoes=tuple(sorted(pior.values(), key=lambda v: (v.nome == "Esbeltez" and v.ok, -v.aproveitamento))))

    def _com(self, k: int, perfil: str) -> tuple[_Peca, Aco, float]:
        """(peça com o perfil pedido, aço dele, fator da descida pela inércia)."""
        p, fator = self.pecas[k], 1.0
        if perfil and perfil != p.perfil:
            antes, depois = secao(p.perfil), secao(perfil)
            fator = antes.ix / depois.ix if not getattr(p.elemento, "angulo", 0.0) or p.tipo == "Viga" else \
                max(antes.ix / depois.ix, antes.iy / depois.iy)
            p = replace(p, perfil=perfil)
        return p, buscar_aco(self._v(CRITERIO_DO_ACO[pf.perfil(p.perfil).familia])), fator

    def _por_flecha(self, k: int, p: _Peca, fator: float, pior: _Pior) -> None:
        if p.tipo in ("Pilar", *SEM_TRAVAR, *ALMA, bm.CORRENTE, bm.MAO) or not self.raras or secao(p.perfil).forma == "L":
            return
        ests, x, _bloco = self._estacoes[k]
        ests = [*ests, *(e for v in p.vaos for e in (v.inicio, v.fim) if e)]
        if k not in self._w:
            self._w[k] = [(nome, w) for nome, para in self._direcoes(p) if (w := self._deslocamentos(k, p, ests, para)) is not None]
        limite = self._v("metalicas_flecha_cobertura" if p.tipo in COBERTURA else "metalicas_flecha_viga")
        for nome, w in self._w[k]:
            _flecha(p, w, self._raras_da(k), x, limite, pior, fator, nome)

    def _direcoes(self, p: _Peca):
        """As flechas da peça: a descida e, no fechamento, a do vento, na direção da altura da seção (Tabela B.1)."""
        yield "Flecha", (0.0, 0.0, -1.0)
        if p.tipo in bm.FECHAMENTO:
            yield "Flecha do vento", self._juncoes.eixos[p.barras[0].id][2]

    def _deslocamentos(self, k: int, p: _Peca, ests, para) -> dict | None:
        """Nas estações da peça e, na emendada, nas de cada lado da linha."""
        ests = [*ests, *(e for lado in p.linha for e in lado.estacoes)]
        w = _descidas(p, self.snap, self.resultados, self.raras, ests, para)
        if w is not None and k in self._acrescimo:
            w.update(_descidas(p, *self._local, [replace(self.raras[0], parcelas=tuple((n, 1.0) for n in self._local[1]))], ests, para))
        return w

    def _esforcos(self, k: int) -> np.ndarray:
        """Combinação × estação × (N, Vy, Vz, T, My, Mz), na ordem de `_nomes_da`."""
        esf = self._do_portico(k)
        return np.concatenate([esf, somar(esf, *self._da_escada[k])]) if k in self._da_escada else esf

    def _do_portico(self, k: int) -> np.ndarray:
        """Com as diagonais em X só à tração, sem quem sobe nas escadas marinheiro."""
        esf = self._lineares(k)
        if k in self._x:
            some = self._compressao_que_some(k)
            frouxa = (some > 0.0) & (esf[..., 0].mean(axis=1) <= -some + 1e-9)
            esf[..., 0] = np.where(frouxa[:, None], 0.0, np.maximum(esf[..., 0] + some[:, None], 0.0))
        for dentro, diagonal, razao in self._borda.get(k, ()):
            some = self._compressao_que_some(diagonal)
            some = np.concatenate([some, some[self._repetidas]]) if k in self._acrescimo else some
            esf[..., 0] -= np.outer(some * razao, dentro)
        if k not in self._do_conjunto:
            return esf
        menos, mais = esf.copy(), esf.copy()                     # a curvatura do pilar treliçado pode ser para os dois lados
        for dentro, posicao, valor in self._do_conjunto[k]:
            valor = np.where(dentro, valor[:, None] if valor.ndim == 1 else valor, 0.0)
            if posicao == 0:
                menos[..., 0] -= valor
                mais[..., 0] += valor
            else:
                for x in (menos, mais):
                    x[..., posicao] += np.where(x[..., posicao] < 0, -valor, valor)
        return np.concatenate([menos, mais])

    def _lineares(self, k: int) -> np.ndarray:
        """As combinações da peça, na ordem de `_nomes_da`."""
        esf = np.tensordot(self._fatores, self._estacoes[k][2], axes=(1, 0))
        if k not in self._acrescimo:
            return esf
        return np.concatenate([esf, esf[self._repetidas] + np.tensordot(self._fatores_locais, self._acrescimo[k], axes=(1, 0))])

    def _compressao_que_some(self, k: int) -> np.ndarray:
        """Por combinação, a compressão média da diagonal mais comprimida do X de `k`."""
        n = np.minimum(*(self._lineares(i)[..., 0].mean(axis=1) for i in (k, self._x[k])))
        return np.maximum(-n, 0.0)

    def nao_passa(self, k: int, perfil: str, limite: float) -> bool:
        """MET.21b: descarte rápido, sem a flambagem da seção: a flecha ou, no perfil dobrado, o momento com o escoamento da seção bruta,
        que é o teto da resistência. Falso não quer dizer que passa."""
        p, aco, fator = self._com(k, perfil)
        pior = _Pior()
        self._por_flecha(k, p, fator, pior)
        if any(q.aproveitamento > limite + 1e-6 for q in pior.values()):
            return True
        if pf.perfil(perfil).familia not in pf.DOBRADOS:
            return False
        s, esf = secao(perfil), np.abs(self._esforcos(k)).max(axis=(0, 1))
        teto = aco.fy / do.GAMA * 1e3
        return max(esf[4] / (s.wx * teto), esf[5] / (s.wy * teto)) > limite + 1e-6

    def peca(self, k: int, perfil: str = "") -> PerfilVerificado:
        """A peça com o perfil dela ou com outro, sob os mesmos esforços; a flecha acompanha a inércia."""
        self.checar()
        p, aco, fator = self._com(k, perfil)
        dados = dict(elemento_id=p.elemento.id, nome=p.rotulo, local=self._locais.get(p.elemento.id, ""), tipo=p.tipo, perfil=p.perfil,
                     aco=aco.nome, comprimento=p.L, flambagem=(p.lx, p.ly), destravado=p.destravado,
                     barras=tuple(b.id for b in p.barras), lances=p.lances)
        if p.motivo:
            return PerfilVerificado(**dados, motivo=p.motivo)
        try:
            pior, notas = _verificar_peca(p, aco, self._nomes_da(k), self._estacoes[k][1], self._esforcos(k), self.corrimao.direta(k, p, self._estacoes[k][1]), self._torcao(k, p))
            notas = [*notas, *self._da_torcao(k, p, pior)]
            self._por_flecha(k, p, fator, pior)
        except ba.NaoPrevisto as erro:
            return PerfilVerificado(**dados, motivo=str(erro))
        if texto := torcao_ignorada.aviso(p.perfil, aco, self._nomes_da(k), self._esforcos(k), pior.values()):      # D-4140
            notas = [*notas, texto]
        return PerfilVerificado(**dados, verificacoes=tuple(sorted(pior.values(), key=lambda q: (q.nome == "Esbeltez" and q.ok, -q.aproveitamento))),
                                avisos=tuple(notas))

    def _da_torcao(self, k: int, p: _Peca, pior: _Pior) -> list[str]:
        """O que a verificação da torção supõe na peça (D-4240)."""
        if TORCAO not in pior:
            return []
        notas = []
        if pf.perfil(p.perfil).forma in tb.ABERTAS and (motivo := self.torcao.limite(k)):
            notas.append(f"Torção verificada pelo limite que vale com qualquer ligação nas pontas, porque {motivo}.")
        t, x = np.abs(self._torcoes(k)).max(axis=0), self._estacoes[k][1]
        presa = [float(t[np.abs(x - onde).argmin()]) for onde, b, no in ((0.0, p.barras[0], p.barras[0].no_i), (p.L, p.barras[-1], p.barras[-1].no_j))
                 if self._juncoes._gira(b, no)]  # noqa: SLF001
        if max(presa, default=0.0) > SEM_MOMENTO:
            notas.append(f"A ligação da ponta rotulada precisa segurar o giro da peça: {formatar_grandeza(max(presa), 'momento', 3, com_unidade=True)} de torção.")
        return notas

    def da_peca(self, elemento_id: str) -> list[int]:
        return [k for k, p in enumerate(self.pecas) if p.elemento.id == elemento_id]

    def tensao(self, elemento_id: str) -> float:
        """A maior tensão normal do elemento sobre fy, em qualquer seção, com o bimomento da torção (D-4240, D-3813 e D-3724); 1 sem ele no pórtico."""
        maior = []
        for k in self.da_peca(elemento_id):
            p, aco, _f = self._com(k, "")
            s, esf = secao(p.perfil), np.abs(self._esforcos(k))
            if pf.perfil(p.perfil).alturas:
                (de, ate), x = _fracoes(p), self._estacoes[k][1]
                ss = [na_altura(p.perfil, de + (ate - de) * float(v) / p.L) for v in x]
                area, wx, wy = (np.array([getattr(q, nome) for q in ss]) for nome in ("area", "wx", "wy"))
            else:
                ss, area, wx, wy = [s], s.area, s.wx, s.wy
            soma = esf[..., 0] / area + esf[..., 4] / wx + esf[..., 5] / wy
            if s.forma in tb.ABERTAS and tb.tem_conta(s):
                da_escada = np.array([n.endswith(SOMAS) for n in self._nomes_da(k)])
                soma = soma + np.where(da_escada[:, None], 1e3 * tb.na_aberta(s).normal * esf[..., 3], 0.0)
                if (direta := self.corrimao.direta(k, p, self._estacoes[k][1])) is not None:
                    soma = soma + np.where(da_escada[:, None], 1e3 * tb.na_aberta(s).por_bimomento * direta[0], 0.0)
                if (do_portico := self._torcao(k, p)) is not None:
                    soma[:len(do_portico[0])] += 1e3 * tp.Tensoes.de(ss).bimomento * do_portico[0]
            maior.append(float(soma.max()) / (1e3 * aco.fy))
        return max(maior, default=1.0)

    def no_apoio(self, elemento_id: str, fim: bool) -> tuple[list[str], np.ndarray] | None:
        """(combinações, combinação × (x, y, z) globais, kN) da força da barra sobre o que a segura numa ponta (AS.5c)."""
        ks = self.da_peca(elemento_id)
        if not ks:
            return None
        k = ks[-1 if fim else 0]
        barra = self.pecas[k].barras[-1 if fim else 0]
        f = self._esforcos(k)[:, -1 if fim else 0, :3] @ np.array(self._juncoes.eixos[barra.id], float)
        return self._nomes_da(k), -f if fim else f

    def sem_flambar(self, k: int) -> tuple[Aco, float]:
        """(aço, kN) da peça à compressão sem flambagem global, só com a local."""
        p, aco, _f = self._com(k, "")
        curto = 0.001
        return aco, _exigir(_rd_fixas(secao(p.perfil), aco, pf.perfil(p.perfil).familia in (pf.U_DOBRADO, pf.UE_DOBRADO), curto, curto, curto)["C"]).rd

    def destravada_ate(self, ks: list[int], comprimento: float, passo: float) -> float:
        """m: o maior comprimento destravado, uma fração inteira de `comprimento`, com que todas as peças `ks` ainda resistem, com Cb = 1 e sem
        olhar a esbeltez (4.12.2.3 e 4.12.3.4). Nenhuma serve: o `passo`."""
        def resistem(lb: float) -> bool:
            for k in ks:
                p, aco, _f = self._com(k, "")
                p = replace(p, ly=lb, trechos=[(0.0, p.L)], lb={0: lb})
                if any(not v.ok for v in _verificar_peca(p, aco, self._nomes_da(k), self._estacoes[k][1], self._esforcos(k), do_portico=self._torcao(k, p))[0].values() if v.nome != "Esbeltez"):
                    return False
            return True
        return next((comprimento / n for n in range(1, math.ceil(comprimento / passo)) if resistem(comprimento / n)), passo)

    def resultado(self) -> ResultadoMetalicas:
        from estructo.aco import escadas                                                    # AS.5: fora do pórtico
        locais = escadas.verificar(self.edificio, lambda nome: buscar_aco(self._v(CRITERIO_DO_ACO[pf.perfil(nome).familia])),
                                   self._gamas_das_escadas(), self.avisos, self)
        pecas = [self.peca(k) for k in range(len(self.pecas))]
        return ResultadoMetalicas(pecas + [self._pilar_inteiro(*c) for c in (self.conjuntos if self.pecas else ())] + locais,
                                  self.avisos + torcao_ignorada.geral(pecas))


def verificar(projeto, edificio, portico, checar=None) -> ResultadoMetalicas:
    return Verificador(projeto, edificio, portico, checar).resultado()
