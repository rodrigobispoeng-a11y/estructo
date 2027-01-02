"""Verificação dos perfis de aço do edifício com os esforços do pórtico (MET.21, D-3075). Sem Qt.

Pilares por lance, vigas por vão e barras inteiras, pela NBR 8800:2024 (`barras`) e, nos dobrados, pela NBR 14762:2010 (`dobrados`).
Os esforços são os do pórtico elástico, com as combinações da NBR 8800 (Tabela 1) e os horizontais amplificados pelo γz no lugar do B2.
A flecha é a do vão em relação à reta entre os apoios, na combinação rara. Momento Mx no plano da alma, My no das mesas.
"""
from __future__ import annotations

import itertools
import math
from contextlib import contextmanager
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from functools import cached_property, lru_cache

import numpy as np

from estructo import criterios as cr
from estructo import resultados_grupos as rgp
from estructo.aco import abertura_alma as aa
from estructo.aco import altura_variavel as av
from estructo.aco import barras as ba
from estructo.aco import barras_viga_mista as bv
from estructo.aco import cabo
from estructo.aco import dobrados as do
from estructo.aco import ligacao_contravento as cv
from estructo.aco import monossimetricas as mono
from estructo.aco import parafusos_transpasse as ptr
from estructo.aco import perfil_curvo as pc
from estructo.aco import pilar_trelicado as pt
from estructo.aco import fixadores_telha as ft
from estructo.aco import flexao_telha as fx
from estructo.aco import telha_no_giro as tg
from estructo.aco import terca_do_edificio as te
from estructo.aco import tirantes_flexiveis as tf
from estructo.aco import torcao_barras as tb
from estructo.aco import torcao_das_outras_pecas as tp
from estructo.aco import torcao_ignorada
from estructo.aco import travamento as tv
from estructo.aco import travejamento_na_barra as tj
from estructo.aco import torcao_com_quebra as tq
from estructo.aco import torcao_da_calha as tdc
from estructo.aco import viga_mista as vmi
from estructo.aco import viga_mista_continua as vmc
from estructo.aco.torcao_do_portico import DoPortico
from estructo.aco.apoio_marinheiro import MOVIMENTO, NO_CORRIMAO, OS_DOIS, SEM_MOMENTO, SOMA, SOMAS, NoPortico, somar
from estructo.aco.forca_na_borda import DA_BORDA, NA_COBERTURA, NO_ALTO, NO_PISO, SE_MOVE, NaBorda
from estructo.aco.barra_carregada import K_FLAMBAGEM, BALANCO, Verificacao
from estructo.aco.guarda_corpo_no_portico import DoCorrimao
from estructo.aco.materiais import E, GAMA_A1, Aco
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.materiais import aliviado, sem_alivio
from estructo.aco.secoes import SecaoAco, na_altura, secao
from estructo.analitico import carga_concentrada_piso as ccp
from estructo.analitico import cargas_nas_barras
from estructo.analitico import combinacoes as cm
from estructo.analitico.aco import MEIA_AREA, peso_por_metro
from estructo.analitico.solver.casos import ResolvedorDeCasos
from estructo.analitico import desaprumo as dp
from estructo.analitico import vento, vento_cobertura, vento_paredes
from estructo.analitico.solver.snapshot import modulos_do_material
from estructo.cargas.somatorios import peso_especifico
from estructo.criterios.catalogo.metalicas import NAS_PECAS, SEM_PARAFUSO, SEM_TELHA, SIM, TELHA_COM_ANEXO_F, TUBO_ALIVIADO
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import aberturas_cobertura, aberturas_piso
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fc
from estructo.modelo import flambagem as fl
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo import vigas_mistas as mistas
from estructo.modelo.aberturas_metalicas import atravessadas
from estructo.modelo.conjuntos_metalicos import banzos_de_pilar, fazem_de_pilar, pilares_trelicados
from estructo.modelo.elementos import trechos_do_pilar
from estructo.modelo.macros_escada import passo_dos_degraus
from estructo.unidades import formatar_grandeza

MOTIVOS = {"lance_pilar": "Pilar", "trecho_viga": "Viga", "barra_metalica": "Barra"}
SEM_TRAVAR = bm.PASSAM
COBERTURA = ("Terça", "Viga de cobertura", "Banzo", "Banzo inferior", "Diagonal", "Montante", bm.BARROTE, *bm.FECHAMENTO)
NAS_TELHAS = ("Terça", bm.LONGARINA)         # levam a sucção local e contam com as linhas de corrente
RETA = 0.9995                                # cosseno: até cerca de 2° as barras seguem na mesma reta (D-3181)
RIGIDA = 10.0                                # I/L³ da viga que apoia sobre o da apoiada: ela fica com 10/11 da carga do meio do vão (D-3508)
FISSURADA = 0.4                              # NBR 6118:2023, 15.7.3: a inércia da viga de concreto que recebe a emenda
EMENDADA = "a barra está emendada em linha sem pilar na emenda: lance uma barra só"      # D-3730
BANZOS, ALMA = ("Banzo", "Banzo inferior"), ("Montante", "Diagonal")
LOCAL = " com sucção local"                    # no nome da combinação, só nas peças das telhas
PILAR_TRELICADO = "Pilar treliçado"
LIGACAO_DO_VAO = "Ligação do vão da cobertura"
DO_VAO = "das peças do vão"
DA_ESCADA = {SOMA: "da escada marinheiro", NO_CORRIMAO: "do guarda-corpo", OS_DOIS: "da escada marinheiro e do guarda-corpo"}
RESOLVE_NA_ESCADA = ("A força no guarda-corpo ou na escada marinheiro soma-se à torção que esta peça já tem, e ela não aguenta. Use um tubo ou um perfil mais pesado, ou apoie o "
                     "guarda-corpo ou a escada em estrutura própria.")
RESOLVE_NO_VAO = "As peças do contorno do vão torcem esta peça mais do que ela aguenta. Use nela um perfil mais grosso ou de mesa mais larga."
SUPORTE, SUPORTE_DA_LONGARINA = "Suporte de terça", "Suporte de longarina"
CURTO = 0.01                                 # m: a resistência do banzo sem flambagem da barra
SEGURA = 0.3                                 # cosseno: a barra da alma a menos disto do eixo da seção não segura a flambagem nele
GAMA_CONCRETO_NO_LOCAL = 1.35                # Tabela 1: peso próprio moldado no local, quando há laje no caso PP
MEDIA, GRANDE = 1.10, 1.40                   # 4.9.4: limites de Δ2/Δ1 da média e da grande deslocabilidade
REDUCAO_RIGIDEZ = 0.8                        # 4.9.7.1.2, na média deslocabilidade
PERTO_DO_MAIOR = 0.3             # do que a carga concentrada acrescenta: as posições a menos disso da que mais pede também se verificam
NA_BORDA = 0.35                              # m: a peça a até isto da reta entre as pontas do X é a borda do painel
MOMENTO_NA_PONTA = 0.02                      # AS.9g: do maior momento do vão; acima disto a ponta não conta como articulada na viga mista
DE_PISO = ("Viga", "Barra")                  # AS.9h: as peças que descarregam laje numa viga mista
PESO_DO_ACO = 77.0                           # kN/m³
SEM_COMPRESSAO = 1e-3                        # kN: a força média do tirante frouxo, a menos do arredondamento
AXIAL_DE_VIGA = 0.05                         # abaixo disto a viga não é barra comprimida nem tracionada: sem limite de esbeltez
TUBOS = (pf.TUBO_RETANGULAR, pf.TUBO_CIRCULAR)
CRITERIO_DO_ACO = {pf.W_HP: "metalicas_perfil_w", pf.U_LAMINADO: "metalicas_perfil_u_l", pf.CANTONEIRA: "metalicas_perfil_u_l",
                   pf.TUBO_RETANGULAR: "metalicas_perfil_tubo", pf.TUBO_CIRCULAR: "metalicas_perfil_tubo",
                   pf.REDONDA: "metalicas_perfil_redondo", pf.CABO: "metalicas_perfil_cabo",
                   pf.U_DOBRADO: "metalicas_perfil_dobrado", pf.UE_DOBRADO: "metalicas_perfil_dobrado",
                   pf.CAIXAO_U: "metalicas_perfil_dobrado", pf.CAIXAO_UE: "metalicas_perfil_dobrado",
                   **{f: "metalicas_perfil_u_l" for f in (*pf.DUPLA_CANTONEIRA.values(), *pf.DUPLO_U.values(), pf.PAR_EM_U)},
                   **{f: "metalicas_perfil_soldado" for f in pf.SOLDADOS}, pf.T_LAMINADO: "metalicas_perfil_w"}
SEM_FLEXAO_DE_L = "flexão de cantoneira: a barra recebe carga entre as pontas, e a NBR 8800 não traz a flexão da cantoneira simples; troque o perfil"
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

    torcao: float = 0.0                     # KL em z (m)
    mesas: tuple[float, float] = (0.0, 0.0)         # Lb da mesa de cima e da de baixo (m)
    automatico: dict = field(default_factory=dict)          # MET.35d: `modelo.flambagem.CAMPOS` → o que valeria sem os digitados (m)
    digitados: tuple[str, ...] = ()

    banzos: tuple[str, ...] = ()            # do pilar treliçado inteiro: os ids dos banzos, que respondem por ele na tela
    costura: float = 0.0                    # AS.9g, da viga mista: mm²/m de armadura atravessando a viga
    sem_laje: str = ""                      # por que a peça com pinos se verificou só com o perfil
    escorada: bool = False                  # AS.9l, da viga mista
    contraflecha: float = 0.0               # m, a que a peça tem
    sugerida: float = 0.0                   # m, a que o programa sugere (D-4121)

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


@dataclass(frozen=True)
class LigacaoVerificada(PerfilVerificado):
    """AS.9u2: as ligações iguais do contorno de um vão da cobertura; `perfil` é a cantoneira e `banzos`, as outras peças ligadas."""
    quantos: int = 0
    lugares: tuple = ()                              # [(id da peça, id do apoio, `ligacao_requadro.Cantoneira`)], para o 3D (AS.9u4)
    parafuso: tuple = ()                             # (ø em m, classe, m do furo à ponta da peça)


@dataclass(frozen=True)
class DetalheDoSuporte:
    """MET.9m: o que a macro «Suporte de terça» precisa para pôr no 3D a chapa calculada."""
    chapa: object                                    # `suporte_terca.Suporte`
    parafusos: te.Parafusos
    folga: float                                     # m, da mesa da viga à terça
    lugares: tuple[tuple[str, tuple[str, ...]], ...]             # (viga ou banzo, a terça ou as duas) de cada chapa
    tipo: str = SUPORTE                              # a macro: a da terça ou a da longarina
    central: bool = False                            # uma nervura no meio, também com uma terça só (D-4070)


@dataclass(frozen=True)
class SuporteVerificado(PerfilVerificado):
    """MET.9l: as chapas de suporte iguais das terças de uma macro; `perfil` é a chapa e `banzos`, as outras terças."""
    quantos: int = 0
    detalhe: DetalheDoSuporte | None = None


@dataclass
class ResultadoMetalicas:
    perfis: list[PerfilVerificado] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    ligacoes: list[LigacaoVerificada] = field(default_factory=list)         # à parte: não entram no aproveitamento do perfil
    suportes: list[SuporteVerificado] = field(default_factory=list)         # à parte: não entram no aproveitamento do perfil
    chapas: list[PerfilVerificado] = field(default_factory=list)         # MET.22b4: as de nó dos contraventamentos
    soldas: list = field(default_factory=list)       # MET.25c: `aplicacoes.soldas_do_modelo.SoldaVerificada`, das lançadas no modelo
    paineis: list = field(default_factory=list)      # MET.25f: `aplicacoes.alma_do_pilar.Painel`, da alma do pilar entre as mesas das vigas
    vento_nas_telhas: dict[str, ft.NaBarra] = field(default_factory=dict)       # AS.9t: terça ou longarina → vento de cálculo
    fatores_da_telha: fx.Fatores | None = None               # AS.9v

    @property
    def pendente(self) -> bool:
        """Há perfil, suporte, ligação do vão, solda, alma de pilar ou chapa de nó que não atende ou ficou sem verificação."""
        return bool(self.reprovados or self.sem_verificacao or self.suportes_a_ver or self.ligacoes_a_ver) or any(s.pendente for s in (*self.soldas, *self.paineis)) or \
            any(not c.ok for c in getattr(self, "chapas", ()))

    @property
    def reprovados(self) -> list[PerfilVerificado]:
        return [p for p in self.perfis if p.verificado and not p.ok]

    @property
    def sem_verificacao(self) -> list[PerfilVerificado]:
        return [p for p in self.perfis if not p.verificado]

    @property
    def ligacoes_a_ver(self) -> list[LigacaoVerificada]:
        """As que não atendem ou não foram verificadas."""
        return [x for x in self.ligacoes if not x.ok]

    @property
    def suportes_a_ver(self) -> list[SuporteVerificado]:
        """Os que não atendem ou não foram verificados."""
        return [s for s in self.suportes if not s.ok]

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


@dataclass(frozen=True)
class _NoPilar:
    """D-3815: a peça dentro do pilar inteiro. Abscissas (m) contadas do começo dela, que podem cair fora. `planos`: [(direção, vãos entre os pontos que seguram o pilar
    nela)]; `torcao`: os vãos entre os que seguram o giro. Cada vão é (começo, fim, a ponta solta: "i", "j" ou ""). `estacoes`: as desses pontos nas outras peças.
    `ids`: os elementos do pilar. Sem `torcao`, há mais de um perfil no vão e o giro fica sem conta."""
    planos: tuple
    torcao: tuple
    estacoes: tuple = ()
    ids: frozenset = frozenset()


def _das_duas_maneiras(planos: list) -> tuple:
    """Os planos com o topo solto contam também com ele seguro: a peça que chega ao alto pode segurar o pilar sem o critério de travamento a contar, e ali quem flete é o
    vão, e não o balanço, com metade do limite."""
    return tuple((*planos, *((w, tuple((a, b, "") for a, b, _s in vaos)) for w, vaos in planos if any(solta for *_v, solta in vaos))))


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
    segue: dict[int, tuple] = field(default_factory=dict)       # AS.9n: ponta (0 ou -1) → (a peça que continua o trecho, a ponta dela, quanto)
    livre: str = ""                         # pontas sem apoio: "i", "j", "ij" ou ""
    apoios: tuple[float, ...] = ()          # D-3731: abscissas (m) dos pilares por onde a barra passa
    da_trelica: tuple[float, ...] = ()      # D-3736: abscissas (m) do primeiro e do último nó da alma no banzo curvo
    sem_pilar: str = ""                     # D-3731: as pontas "i" e "j" que não descansam num pilar nem num nó preso
    vaos: tuple[_Vao, ...] = ()             # D-3731: os da linha inteira que passam pela peça
    lances: tuple[tuple[str, int], ...] = ()
    carga_no_vao: bool = False              # MET.35: carga lançada que não segue o eixo da peça
    continua: te.Continua | None = None     # MET.9g: a terça com transpasse, a linha inteira numa peça só
    giro: float = 0.0                       # rad: dos perfis curvos em que a peça segue sem outra que a segure (AS.4c)
    giro_na_alma: bool = True               # se a curva deles fica no plano da alma
    linha_livre: bool = False               # a linha em que ela segue termina sem apoio
    motivo: str = ""                        # por que não dá para verificar
    telha: str = SEM_TELHA                  # D-3321: o que a telha faz pela terça
    um_vao: bool = False                    # rotulada nos dois apoios, sem balanço nem emenda
    notas: tuple[str, ...] = ()             # do modelo, para o relatório da peça
    lb: dict[int, float] = field(default_factory=dict)       # D-3509: trecho → Lb (m) de onde Cb = 1: a ponta livre e o que passa da peça
    duvida: bool = False                    # D-3508: chega à emenda uma peça que pode apoiá-la: a flecha também se mede na peça só
    no_pilar: _NoPilar | None = None        # D-3815: no pilar e no banzo do pilar treliçado
    linha: tuple = ()                       # D-3181: na emendada, a `_PontaDaLinha` de cada lado
    esticador: bool = False                 # MET.39b: a barra redonda leva um esticador no meio dela

    lz: float = 0.0                         # KLz digitado; zero: o maior dos outros dois
    mesas: tuple[float | None, float | None] = (None, None)      # D-4311: Lb digitado da mesa de cima e da de baixo; None, o automático
    automatico: dict[str, float] = field(default_factory=dict)   # D-4311: o que valeria sem os digitados
    digitados: tuple[str, ...] = ()
    aberturas: tuple[aa.Abertura, ...] = ()                      # MET.42e: as da alma
    travejamento: tj.NaBarra | None = None                       # MET.14l2h: o lançado entre os dois perfis

    @property
    def L(self) -> float:
        return self.x[-1]

    def massa(self, perfil: str) -> float:
        """kg, com o perfil dado."""
        return bm.massa(self.elemento, perfil) if self.continua else pf.perfil(perfil).massa * self.L

    @property
    def travado_nos_trechos(self) -> float:
        """O maior Lb automático."""
        return max((self.lb.get(k, b - a) for k, (a, b) in enumerate(self.trechos)), default=0.0)

    @property
    def lb_das_mesas(self) -> tuple[float, float]:
        """Da de cima e da de baixo."""
        return tuple(self.travado_nos_trechos if v is None else v for v in self.mesas)

    @property
    def destravado(self) -> float:
        """O maior Lb."""
        return max(self.lb_das_mesas)

    def usar_digitados(self) -> None:
        """D-4311: os comprimentos digitados na barra, na viga ou nos lances do pilar por onde a peça passa tomam o lugar dos automáticos. O KLz que não foi digitado não diminui com os outros: travar a
        flexão não trava o giro."""
        lb = self.travado_nos_trechos
        self.automatico = {fl.KLX: self.lx, fl.KLY: self.ly, fl.KLZ: max(self.lx, self.ly), fl.CIMA: lb, fl.BAIXO: lb}
        e = self.elemento
        if hasattr(e, "lances"):
            plantas = {planta for planta, _oc in self.lances}
            valores = fl.juntos([x.flambagem for x in e.lances if x.pavimento_id in plantas], self.automatico)
        else:
            valores = e.flambagem
        self.digitados = tuple(c for c in fl.CAMPOS if c in valores)
        if valores:
            self.lx, self.ly = valores.get(fl.KLX, self.lx), valores.get(fl.KLY, self.ly)
            self.lz = valores.get(fl.KLZ, max(self.lx, self.ly, self.automatico[fl.KLZ]))
            self.mesas = valores.get(fl.CIMA), valores.get(fl.BAIXO)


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
        self.macro_do_banzo = {i: set(c.barras.values()) for c in edificio.conjuntos_metalicos for i in c.barras.values() if i in self.banzos_de_pilar}
        self.linhas = bm.linhas_de_pilar(edificio)                # D-3180
        self._a_mais_nas_tercas = defaultdict(tuple)              # AS.9d: junto de um vão da cobertura
        for a in aberturas_cobertura.cargas_nas_tercas(edificio):
            self._a_mais_nas_tercas[a.apoio.id] += ((a.x0, a.x1, a.variavel),) if a.variavel else ()
        self.dos_degraus = passo_dos_degraus(edificio)            # D-3631
        self.emendadas: list[str] = []
        self._soltas: dict[tuple, list] = defaultdict(list)       # AS.9n: (nó, tipo) → as peças que se encontram sem apoio de lado
        self.ids_emendadas: set[str] = set()                      # o nome se repete de um pavimento a outro
        self.contidas: list[tv.Contida] = []                      # os pontos travados que contam na flambagem (D-3360)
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

    def direcao_na_ponta(self, b, no: str):
        """Como `direcao`, com a tangente do arco no nó em vez da reta do trecho (AS.4c)."""
        e, o = self.elementos.get(b.origem[0].elemento_id), b.origem[0]
        if not getattr(e, "flecha", 0.0):
            return self.direcao(b)
        return np.array(bm.eixos_em(e, o.intervalo[0 if self.raiz(b.no_i) == self.raiz(no) else 1])[0])

    def funcao(self, b) -> str:
        return getattr(self.elementos.get(b.origem[0].elemento_id), "funcao", "") if b.origem[0].motivo == "barra_metalica" else ""

    def trava(self, no: str, ids, eixo, ligada: bool = False) -> bool:
        """Se chega ao nó uma peça que segura o deslocamento na direção `eixo`. O tirante flexível, só com outro no sentido contrário (D-4302).
        `ligada`: sem contar a que termina solta."""
        return any(abs(float(np.dot(self.direcao(b), eixo))) > 0.5 and (self.funcao(b) not in bm.SECUNDARIAS or self.nas_pecas)
                   and (not self._so_puxa(b) or self._contraventada(no, eixo)) and (not ligada or self._ligada(b, no)) for b in self.outras(no, *ids))

    def _na_outra_ponta(self, b, no: str) -> str:
        """A raiz do nó da outra ponta da barra `b`, que chega a `no`."""
        i, j = self.raiz(b.no_i), self.raiz(b.no_j)
        return j if i == self.raiz(no) else i

    def corrente_segura(self, no: str, eixo) -> bool:
        """D-3147: se a linha de corrente que passa pelo nó da terça ou da longarina (de direção `eixo`) chega a uma corrente inclinada, que a
        leva ao apoio, ou a uma peça que não é terça nem longarina. Linha que só liga umas às outras não segura nenhuma. A de barra flexível só
        puxa para o lado do apoio a que chega: segura quando há apoio dos dois lados (D-4302)."""
        origem, eixo = self.raiz(no), np.asarray(eixo)
        vistos, fila, puxam = set(), [(origem, False)], []

        def segura(ate, frouxa: bool) -> bool:
            if not frouxa:
                return True
            v = np.subtract(self.xyz[ate], self.xyz[origem])
            v = v - float(v @ eixo) * eixo
            puxam.append(v)
            return any(float(v @ w) < 0.0 for w in puxam)
        while fila:
            n, frouxa = fila.pop()
            if n in vistos:
                continue
            vistos.add(n)
            correntes = [b for b in self.chegam[n] if self.funcao(b) == bm.CORRENTE]
            for b in correntes:
                if abs(float(np.dot(self.direcao(b), eixo))) > SEGURA and segura(self._na_outra_ponta(b, n), frouxa or self._so_puxa(b)):
                    return True
            if len(vistos) > 1 and any(self.funcao(b) not in (*NAS_TELHAS, bm.CORRENTE, bm.MAO, bm.BARROTE) for b in self.chegam[n]) and segura(n, frouxa):
                return True
            fila += [(self._na_outra_ponta(b, n), frouxa or self._so_puxa(b)) for b in correntes]
        return False

    def mao_segura(self, o, no: str) -> bool:
        """D-3149: se a mão-francesa `o`, que chega a `no`, vem de uma terça cuja linha chega a um nó do contraventamento da cobertura."""
        longe = self._na_outra_ponta(o, no)
        return any(self.funcao(b) == "Terça" and self._contraventada(longe, self.direcao(b)) for b in self.chegam[longe])

    def linha_de_travamento(self, no: str, eixo) -> tuple[list, list]:
        """D-3360: (barras da reta que passa pelo nó na direção `eixo`, [(diagonal que a segura, nó)])."""
        vistos, fila, retas, diagonais = set(), [self.raiz(no)], {}, {}
        while fila:
            n = fila.pop()
            if n in vistos:
                continue
            vistos.add(n)
            for b in self.chegam[n]:
                cosseno = abs(float(np.dot(self.direcao(b), eixo)))
                if self.funcao(b) in SEM_TRAVAR and cosseno > SEGURA:
                    diagonais[(b.id, n)] = (b, n)
                elif self.funcao(b) not in bm.NAO_CRUZAM and cosseno > 0.98:
                    retas[b.id] = b
                    fila.append(self._na_outra_ponta(b, n))
        return list(retas.values()), list(diagonais.values())

    def linha_de_correntes(self, no: str, eixo) -> tuple[list, list, list]:
        """D-3360: (correntes da linha que passa pelo nó da terça de direção `eixo`, [(corrente inclinada, nó)], nós presos a outra peça)."""
        vistos, fila, retas, inclinadas, presos = set(), [self.raiz(no)], {}, {}, []
        while fila:
            n = fila.pop()
            if n in vistos:
                continue
            vistos.add(n)
            if len(vistos) > 1 and any(self.funcao(b) not in (*NAS_TELHAS, bm.CORRENTE, bm.MAO, bm.BARROTE) for b in self.chegam[n]):
                presos.append(n)
            for b in self.chegam[n]:
                if self.funcao(b) != bm.CORRENTE:
                    continue
                if abs(float(np.dot(self.direcao(b), eixo))) > SEGURA:
                    inclinadas[(b.id, n)] = (b, n)
                else:
                    retas[b.id] = b
                    fila.append(self._na_outra_ponta(b, n))
        return list(retas.values()), list(inclinadas.values()), presos

    def _segue_igual(self, no: str, p: _Peca) -> bool:
        """Se no nó do fim da peça começa outra da mesma função e do mesmo lado do pórtico, como na cumeeira."""
        return any(self.funcao(o) == p.tipo and abs(float(np.dot(self.direcao(o), self.direcao(p.barras[0])))) > 0.7
                   for o in self.outras(no, p.elemento.id))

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
            bs.sort(key=lambda b: b.origem[0].intervalo if getattr(e, "flecha", 0.0) else              # no arco a tangente gira (AS.4c)
                    float(np.dot(self.xyz[b.no_i], eixo)) + float(np.dot(self.xyz[b.no_j], eixo)))
            if motivo == "lance_pilar" or ident in self.linhas:
                continue
            corta = self._apoio_da_viga if motivo == "trecho_viga" else self._apoio_da_terca if e.funcao in NAS_TELHAS else lambda *_: False
            if getattr(e, "transpasses", ()):
                saida.append(self._continua(e, bs))
                continue
            partes = self._partir(bs, lambda no: corta(no, ident))
            primeira = len(saida)
            for k, parte in enumerate(partes, 1):
                p = self._peca(e, "Viga" if motivo == "trecho_viga" else e.funcao, parte)
                p.rotulo = e.nome + (f" vão {k}" if len(partes) > 1 else "")
                self._comprimentos(p, ident)
                saida.append(p)
            if not getattr(e, "flecha", 0.0) and saida[-1].tipo not in (*SEM_TRAVAR, *ALMA, *BANZOS, bm.CORRENTE, bm.MAO) and abs(eixo[2]) < 0.87:
                self._medir_linha(saida[primeira:])
        self._de_uma_agua_a_outra()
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

    def _apoio_da_terca(self, no: str, ident: str, atravessada=None, entre=None) -> bool:
        """`atravessada`: a direção da terça, para só contar a peça que passa atravessada a ela. `entre`: só estas das que chegam ao nó."""
        return bool(self._sob_a_terca(no, ident, atravessada, entre))

    def _passa_o_barrote(self, b, no: str) -> bool:
        """AS.9d: o barrote segura a terça cortada e a travessa que chegam no meio dele; nas pontas é ele que se apoia na terça."""
        return self.funcao(b) == bm.BARROTE and sum(o.origem[0].elemento_id == b.origem[0].elemento_id for o in self.chegam[self.raiz(no)]) > 1

    def _trava_a_terca(self, b, ident: str) -> bool:
        """Se no início da barra `b` da terça chega o que a segura de lado."""
        return self._chega_peca(b, ident) if self.nas_pecas else self.corrente_segura(b.no_i, self.direcao(b))

    def _chega_peca(self, b, ident: str) -> bool:
        """Se no início da barra `b` chega, de través, uma peça que trava. O barrote que acaba ali apoia-se nela, não a trava (AS.9d)."""
        return any(self.funcao(o) not in SEM_TRAVAR and (self.funcao(o) != bm.BARROTE or self._passa_o_barrote(o, b.no_i))
                   and abs(float(np.dot(self.direcao(o), self.direcao(b)))) < 0.87 for o in self.outras(b.no_i, ident))

    def _continua(self, e, bs) -> _Peca:
        """D-3320: a terça com transpasse, do primeiro ao último pórtico."""
        p = self._peca(e, e.funcao, bs)
        p.rotulo, p.perfil = e.nome, e.perfil                      # o do pórtico, no começo, pode ser o do vão extremo
        nos = [bs[0].no_i, *(b.no_i for b in bs[1:]), bs[-1].no_j]
        # a viga que corre junto da terça, como a do beiral, não conta como apoio dela
        apoios = tuple(x for x, no in zip(p.x, nos) if self.raiz(no) in self.apoiados or self._apoio_da_terca(no, e.id, atravessada=self.direcao(bs[0])))
        travados = tuple(p.x[k] for k, b in enumerate(bs[1:], 1) if p.x[k] not in apoios and self._trava_a_terca(b, e.id))
        _x, largura, altura = self.eixos[bs[0].id]
        p.continua = te.Continua(p.L, apoios, travados, e.transpasses, tuple(map(float, altura)), tuple(map(float, largura)), e.carga_variavel, self._a_mais_nas_tercas.get(e.id, ()))
        cortes = sorted({*p.continua.cortes, *travados})
        p.trechos = list(zip(cortes, cortes[1:]))
        self._contida(p, largura, sorted({0.0, p.L, *apoios, *travados}), [(x, no, self._como(p, no)) for x, no in zip(p.x, nos) if x in travados])
        kl = p.continua.flambagem()
        p.lx, p.ly = (max(v[i] for v in kl) for i in (0, 1))
        solta = {x.id for x in bs}
        if any(x not in apoios and [b for b in self.chegam[self.raiz(no)] if b.id not in solta] for x, no in ((0.0, nos[0]), (p.x[-1], nos[-1]))):
            p.motivo = "a terça com transpasse está emendada noutra barra fora do apoio: lance uma barra só"
        return p

    def _sob_a_terca(self, no: str, ident: str, atravessada=None, entre=None) -> list:
        return [b for b in (self.outras(no, ident) if entre is None else entre) if (b.origem[0].motivo != "barra_metalica" or self.funcao(b) in bm.APOIAM_A_TERCA or self._passa_o_barrote(b, no))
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
        """Se a linha reta de peças que passa pelo nó na direção `eixo` chega a uma diagonal que a segura ao longo dela. O tirante flexível sem par em
        X só puxa: ele conta quando há outro que puxe para o lado contrário (D-4302)."""
        vistos, fila, puxam = set(), [self.raiz(no)], set()
        while fila:
            n = fila.pop()
            if n in vistos:
                continue
            vistos.add(n)
            for b in self.chegam[n]:
                sentido = float(np.dot(self.direcao(b), eixo))
                cosseno = abs(sentido)
                if self.funcao(b) in SEM_TRAVAR and cosseno > SEGURA:
                    if not self._so_puxa(b):
                        return True
                    puxam.add((sentido > 0) == (self.raiz(b.no_i) == n))
                    if len(puxam) > 1:
                        return True
                if self.funcao(b) not in bm.NAO_CRUZAM and cosseno > 0.98:
                    fila += [self.raiz(b.no_i), self.raiz(b.no_j)]
        return False

    def _so_puxa(self, b) -> bool:
        """O tirante flexível fora de um par em X."""
        return bool(getattr(self.elementos.get(b.origem[0].elemento_id), "so_tracao", False)) and b.modificadores != MEIA_AREA

    def segura_pilar(self, no: str, dele: set[str], eixo) -> bool:
        """Se ao nó de um pilar treliçado chega, de fora das barras `dele`, uma viga, um contraventamento ou uma barra contraventada na direção
        `eixo`: é o que segura o pilar de um perfil só, com as barras soltas dependendo de contraventamento."""
        for b in self.chegam[self.raiz(no)]:
            if b.origem[0].elemento_id in dele:
                continue
            cosseno, solta = abs(float(np.dot(self.direcao(b), eixo))), b.origem[0].motivo == "barra_metalica"
            if self.funcao(b) in SEM_TRAVAR and cosseno > SEGURA and (not self._so_puxa(b) or self._contraventada(no, eixo)) or cosseno > 0.5 and not self._so_puxa(b) and (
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
        eixos = [self.eixos[b.id] for b in p.barras]                             # no banzo curvo a altura gira com o arco (D-3736)
        nos = [p.barras[0].no_i, *(b.no_i for b in p.barras[1:]), p.barras[-1].no_j]
        if getattr(p.elemento, "flecha", 0.0):
            nos_da_alma = [x for x, no in zip([*p.x[:-1], p.L], nos) if any(self.funcao(o) in ALMA for o in self.outras(no, ident))]
            p.da_trelica = (nos_da_alma[0], nos_da_alma[-1]) if len(nos_da_alma) > 1 else ()
        for nome, qual in (("x", 2), ("y", 1)):
            no_no = [e[qual] for e in (*eixos, eixos[-1])]
            presos = [0.0, *(p.x[k] for k in range(1, len(nos) - 1) if self._segura_o_banzo(nos[k], ident, no_no[k])), p.L]
            da_alma = {k for k in range(1, len(nos) - 1) if p.x[k] in presos and any(
                self.funcao(o) in ALMA and abs(float(np.dot(self.direcao(o), no_no[k]))) > SEGURA for o in self.outras(nos[k], ident))}
            if ident in self.banzos_de_pilar:                    # com o alto, como o pilar de um perfil só
                contam = [k for k, no in enumerate(nos) if self.raiz(no) not in self.apoiados and self.segura_pilar(no, self.macro_do_banzo[ident], no_no[k])]
            else:
                contam = [k for k, no in enumerate(nos) if k not in da_alma and (
                    p.x[k] in presos[1:-1] or nome == "y" and k in (0, len(nos) - 1) and self._segue_igual(no, p) and self._segura_o_banzo(no, ident, no_no[k]))]
            contida = self._contida(p, eixos[len(eixos) // 2][qual], presos, [(p.x[k], nos[k], tv.LINHA) for k in contam], False,
                                    "Pilar" if ident in self.banzos_de_pilar else "")
            trechos = list(zip(presos, presos[1:]))
            for k in (0, len(nos) - 1):
                if nome == "y" and self._segue_igual(nos[k], p) and not self._segura_o_banzo(nos[k], ident, no_no[k]):
                    self._ponta_solta(p, contida, nos, k, presos, True, True)
            soltos = [b - a for a, b in trechos]
            livres, passam = set(), set()
            for q, no, barra in ((0, nos[0], p.barras[0]), (len(trechos) - 1, nos[-1], p.barras[-1])):
                alem, livre = self._alem_do_banzo(p, barra, no, self.eixos[barra.id][qual])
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
                      and (float(np.dot(de_cima(o, no), de_cima(b, no))) < -RETA or reto(b, no, o) < -RETA
                           or getattr(self.elementos.get(o.origem[0].elemento_id), "flecha", 0.0) and o.origem[0].elemento_id == b.origem[0].elemento_id)]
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
                if self._chega_peca(b, ident):
                    cortes.append(p.x[k])
        elif p.tipo in (*NAS_TELHAS, "Viga de cobertura"):
            for k, b in enumerate(p.barras[1:], 1):
                if (self._trava_a_terca(b, ident) if p.tipo in NAS_TELHAS else
                        any(self.funcao(o) == bm.MAO and self.mao_segura(o, b.no_i) for o in self.outras(b.no_i, ident))):
                    cortes.append(p.x[k])
        if ident in self.dos_degraus:                                                       # AS.5 (D-3631)
            n = max(1, math.floor(p.L / self.dos_degraus[ident] + 1e-6))
            cortes += [k * p.L / n for k in range(1, n)]
        cortes = sorted(set(cortes))
        p.trechos = list(zip(cortes, cortes[1:]))
        nos = [p.barras[0].no_i, *(b.no_i for b in p.barras[1:]), p.barras[-1].no_j]
        presos, nas_pontas = set(cortes), {}
        for k in (0, len(nos) - 1) if p.tipo == "Viga de cobertura" else ():
            if self._segue_igual(nos[k], p):
                junto = self._terca_junto(p, nos, k)
                nas_pontas[k if junto is None else junto] = tv.LINHA
                if junto is not None:
                    presos = presos - {p.x[k]} | {p.x[junto]}
        contida = self._contida(p, self.eixos[p.barras[0].id][1], sorted(presos), [(x, no, self._como(p, no)) for k, (x, no) in enumerate(zip(p.x, nos))
                                                                                   if x in cortes[1:-1] and k not in nas_pontas]
                                + [(p.x[k], nos[k], como) for k, como in nas_pontas.items()])
        for k in (0, len(nos) - 1):
            if nas_pontas and k not in nas_pontas and self._segue_igual(nos[k], p):
                self._ponta_solta(p, contida, nos, k, cortes, True)
        for ponta, no in (("i", p.barras[0].no_i), ("j", p.barras[-1].no_j)):
            segue = [b for b in self.chegam[self.raiz(no)] if b.id not in {x.id for x in p.barras}]
            if not segue and self.raiz(no) not in self.apoiados:
                p.livre += ponta
                a, b = p.trechos[0 if ponta == "i" else -1]
                p.lb[0 if ponta == "i" else len(p.trechos) - 1] = b - a           # 5.4.2.3-b
        k = K_FLAMBAGEM[BALANCO] if p.livre else 1.0
        p.lx, p.ly = k * p.L, k * max(b - a for a, b in p.trechos)
        self._emendada(p)

    def _terca_junto(self, p: _Peca, nos, k: int) -> int | None:
        """AS.9n (D-3588): o nó da terça desta água junto da cumeeira, quando a peça acaba entre duas terças e nada a segura na ponta."""
        def presa(no: str) -> bool:
            return any(self.funcao(o) not in bm.NAO_CRUZAM and abs(float(np.dot(self.direcao(o), self.eixos[p.barras[0].id][1]))) > 0.87
                       and self._contraventada(no, self.direcao(o)) for o in self.outras(no, p.elemento.id))
        perto = [q for q in range(1, len(nos) - 1) if abs(p.x[q] - p.x[k]) < cj.VAO_DA_CUMEEIRA / 2 and presa(nos[q])]
        return min(perto, key=lambda q: abs(p.x[q] - p.x[k])) if perto and not presa(nos[k]) else None

    def _como(self, p: _Peca, no: str) -> str:
        """Por onde vai a força do ponto travado no meio da peça."""
        if p.tipo in NAS_TELHAS:
            return tv.CORRENTES if self.corrente_segura(no, self.direcao(p.barras[0])) else tv.LINHA
        return tv.LINHA if self.nas_pecas else tv.MAOS

    def _contida(self, p: _Peca, eixo, presos, pontos, fletida: bool = True, tipo: str = "") -> tv.Contida | None:
        if not pontos:
            return None
        self.contidas.append(tv.Contida(p.rotulo or p.elemento.nome, tipo or p.tipo, p.barras, p.x, np.asarray(eixo, dtype=float), list(presos),
                                        pontos, fletida, self.direcao(p.barras[0])))
        return self.contidas[-1]

    def _ponta_solta(self, p: _Peca, contida, nos, k: int, presos, resolvida: bool = False, medida: bool = False) -> None:
        """AS.9n: guarda, para `_de_uma_agua_a_outra`, a ponta que continua noutra peça e em que nada segura. `resolvida`: a contida já não conta com ela.
        `medida`: o comprimento já passa da ponta, como no banzo (D-3737)."""
        q = min((q for q in range(len(nos)) if p.x[q] in presos and q != k), key=lambda q: abs(p.x[q] - p.x[k]))
        self._soltas[self.raiz(nos[k]), p.tipo].append((p, contida, k, abs(p.x[q] - p.x[k]), nos[q] if 0 < q < len(nos) - 1 else None, resolvida, medida))

    def _de_uma_agua_a_outra(self) -> None:
        """AS.9n (D-3588): com uma terça de cada lado da cumeeira, as peças que se encontram nela estão seguras nas terças ou na mão-francesa de
        uma delas, e não na ponta: o comprimento destravado vai do último ponto seguro de uma ao da outra."""
        for soltas in self._soltas.values():
            junto = cj.VAO_DA_CUMEEIRA / 2
            if len(soltas) != 2 or not any(s[5] or s[3] < junto for s in soltas):
                continue
            for (p, contida, k, d, _no, resolvida, medida), (_p, _c, _k, da_outra, no_dela, *_r) in zip(soltas, soltas[::-1]):
                if not medida:
                    ponta = 0 if k == 0 else -1
                    a, b = p.trechos[ponta]
                    p.trechos[ponta] = (a - da_outra, b) if k == 0 else (a, b + da_outra)
                    p.segue[ponta] = (_p, 0 if _k == 0 else -1, da_outra)
                    p.ly = max(p.ly, d + da_outra)
                if contida is None or resolvida and not medida:
                    continue
                x = p.x[k]
                contida.pontos[:] = [q for q in contida.pontos if q[0] != x]
                if d < junto:
                    contida.presos.remove(x)
                elif no_dela is not None:                    # quem segura esta água é o ponto da outra
                    contida.pontos.append((x, no_dela, tv.LINHA))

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

    def _seguinte(self, no: str, b, fora, arcos: bool = False):
        """A barra que continua `b` na mesma reta por `no`, entre as que não estão em `fora`; a do mesmo elemento vem antes. A corrente,
        a mão-francesa, o tirante e o contraventamento não continuam uma peça rígida. `arcos`: pela tangente no nó, também a do perfil curvo (AS.4c)."""
        fracas = (*SEM_TRAVAR, bm.CORRENTE, bm.MAO)
        def saindo(x):
            return np.asarray(self.direcao_na_ponta(x, no)) * (1.0 if self.raiz(x.no_i) == self.raiz(no) else -1.0)

        def curva(x):
            return bool(getattr(self.elementos.get(x.origem[0].elemento_id), "flecha", 0.0))
        if curva(b) and not arcos:
            return None
        seguem = [o for o in self.chegam[self.raiz(no)] if o.id != b.id and o.id not in fora and (arcos or not curva(o)) and float(np.dot(saindo(o), saindo(b))) <= -RETA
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
            segue = self._seguinte(no, b, ids, arcos=True)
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
        livre, outras, arco = bool(p.livre), {x.id for x in p.barras}, bool(getattr(p.elemento, "flecha", 0.0))
        pontas = []
        for q, no, b in ((0, p.barras[0].no_i, p.barras[0]), (len(p.trechos) - 1, p.barras[-1].no_j, p.barras[-1])):
            solta_de_lado, solta, alem, apoios = True, False, {"x": 0.0, "y": 0.0}, []
            while not self._firme(no):
                chegam = [o for o in self.chegam[self.raiz(no)] if o.id not in outras]
                if all(self.funcao(o) in (bm.CORRENTE, bm.MAO) for o in chegam):
                    solta = self.raiz(no) not in self.apoiados
                    livre |= solta
                    break
                seguinte = self._seguinte(no, b, outras, arcos=True)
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
                e = self.elementos.get(b.origem[0].elemento_id)
                if getattr(e, "flecha", 0.0):                    # AS.4c
                    arco = True
                    if solta_de_lado or not bm.na_altura_da_secao(e):
                        p.giro += trecho / bm.arco_montado(e).raio
                        p.giro_na_alma = bm.na_altura_da_secao(e)
                alem["x"] += trecho
                alem["y"] += trecho if solta_de_lado else 0.0
                no = b.no_j if self.raiz(b.no_i) == self.raiz(no) else b.no_i
            for eixo in linha:
                linha[eixo] += alem[eixo]
            if alem["y"]:                                        # D-3508: na flexão, o trecho destravado passa pela emenda
                p.lb[q] = p.lb.get(q, p.trechos[q][1] - p.trechos[q][0]) + alem["y"]
            pontas.append(self._ponta_da_linha(p, b, no, solta, [*apoios, (self._estacao_no(b, no), alem["x"])]))
        p.linha_livre = livre
        if len(outras) > len(p.barras):
            k = K_FLAMBAGEM[BALANCO] if livre else 1.0
            p.lx = max(p.lx, k * linha["x"])
            if linha["y"] > p.L:
                p.ly = max(p.ly, k * linha["y"])
            p.linha = () if arco else tuple(pontas)
            self.emendadas.append(p.elemento.nome)
            self.ids_emendadas.add(p.elemento.id)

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
        lances, destravados, seguros = {}, [], {}
        for nome, eixo in (("x", altura), ("y", largura)):
            presos = [0, *(k for k in range(1, len(nos)) if self.trava(nos[k], ids, eixo))]
            lances[nome], seguros[nome] = [], [k for k in presos if k == 0 or self.trava(nos[k], ids, eixo, True)]
            if len(presos) > 1:                                  # o alto também: é por ele que o comprimento vai só até ali
                self.contidas.append(tv.Contida(self.elementos[dono(bs[0])].nome, "Pilar", bs, x, np.asarray(eixo, dtype=float), [x[k] for k in presos] + (
                    [x[-1]] if presos[-1] != len(nos) - 1 else []), [(x[k], nos[k], tv.LINHA) for k in presos[1:]], nome == "y", sobe))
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
            p.no_pilar = self._no_pilar(bs, nos, x, ks, desce, ((altura, seguros["x"]), (largura, seguros["y"])), frozenset(ids))
            saida.append(p)
        return saida


    def _no_pilar(self, bs, nos, x, ks, desce: bool, lados, ids) -> _NoPilar:
        """`lados`: [(direção, índices dos nós que seguram o pilar nela)]. O giro fica seguro na base, nos nós seguros nas duas direções e no alto seguro em uma."""
        topo, um, outro = len(nos) - 1, *(set(presos) for _d, presos in lados)
        na_peca = (lambda q: x[ks[-1] + 1] - x[q]) if desce else (lambda q: x[q] - x[ks[0]])

        def vaos(presos):
            pontos = [(a, b, "") for a, b in zip(presos, presos[1:])] + ([(presos[-1], topo, "j")] if presos[-1] != topo else [])
            return [(a, b, solta) for a, b, solta in pontos if a <= ks[-1] and b > ks[0]]

        def medidos(lista):
            return tuple((na_peca(b), na_peca(a), "i" if solta else "") if desce else (na_peca(a), na_peca(b), solta) for a, b, solta in lista)
        planos = [(np.asarray(d, float), vaos(presos)) for d, presos in lados]
        torcao = vaos(sorted({0, *(um & outro), *({topo} & (um | outro))}))
        if len({self.perfil[bs[k].secao_id] for a, b, _s in torcao for k in range(a, b)}) > 1:
            torcao = []
        usados = sorted({q for _d, lista in planos for a, b, _s in lista for q in (a, b)})
        return _NoPilar(_das_duas_maneiras([(d, medidos(lista)) for d, lista in planos]), medidos(torcao),
                        tuple((na_peca(q), self._estacao_no(bs[min(q, len(bs) - 1)], nos[q])) for q in usados), ids)


def perfil_da_secao(s) -> str:
    """O perfil do catálogo de uma `SecaoAnalitica` de aço; vazio nas de concreto."""
    return s.fonte.removeprefix("catalogo_") if s.fonte.startswith("catalogo_") else ""


# --- combinações ----------------------------------------------------------------------------------------------------
def combinacoes(projeto, edificio, snap, resultados, tirantes: tf.Tirantes | None = None) -> tuple[list, list, list[str]]:
    """(últimas já com a 2ª ordem global, raras de serviço, avisos). Com `tirantes`, cada combinação leva as parcelas dos que afrouxam nela
    (D-4300), também no deslocamento do γz; os resultados delas ficam em `tirantes.resultados`."""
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
    if tirantes is None:
        ultimas, mais = _segunda_ordem(snap, resultados, ultimas)
        return ultimas, raras, [*avisos, *mais]
    ultimas = tirantes.somar(ultimas)
    ultimas, mais = _segunda_ordem(snap, tirantes.resultados, ultimas)
    return tirantes.somar(ultimas), tirantes.somar(raras), [*avisos, *mais]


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


def _lista(nomes: list[str], ate: int = 12) -> str:
    return ", ".join(nomes[:ate]) + (f" e mais {len(nomes) - ate}" if len(nomes) > ate else "")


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
    """`em_cima`: o lado comprimido, que só muda a dupla cantoneira, o T e o I de mesas diferentes."""
    return do.flexao_x(s, aco, lb, cb_) if dobrado else ba.flexao_x(s, aco, lb, cb_, comprime_em_cima=em_cima)


@lru_cache(maxsize=4096)
def _m0_dobrado(s: SecaoAco, aco: Aco) -> float:
    """kN·m: o momento de início de escoamento da seção efetiva (NBR 14762, 9.8.2.1), que a 9.8.4 junta com o cortante; o menor dos dois lados."""
    return min(dict(do.flexao_x(s, aco, 0.0, sinal=k).modos)[do.ESCOAMENTO] for k in (1.0, -1.0))


@lru_cache(maxsize=4096)
def _rd_fixas(s: SecaoAco, aco: Aco, dobrado: bool, lx: float, ly: float, lb: float, L: float = 0.0, lz: float = 0.0,
              travejada: tj.NaBarra | None = None) -> dict:
    """As resistências que não dependem da combinação, cada uma ou o motivo de não haver. `L`: o comprimento, que na dupla cantoneira se
    divide pelas ligações intermediárias ou, com `travejada`, pelas que estão lançadas. `lz`: zero, o maior dos outros dois."""
    m = do if dobrado else ba

    def tentar(f):
        try:
            return f()
        except ba.NaoPrevisto as erro:
            return str(erro)
    def comprimida():
        if s.forma == "L" and not dobrado:
            return ba.compressao_por_uma_aba(s, aco, max(lx, ly))
        if s.forma in pf.DE_COSTAS and travejada is not None:
            return tj.compressao(s, aco, lx, ly, lz or None, travejada)
        if s.forma in pf.DE_COSTAS:
            quantas = mono.ligacoes_minimas(s, L, lx, ly, True)
            return mono.compressao_composta(s, aco, lx, ly, L / (quantas + 1), lz or None, quantidade=quantas)
        return m.compressao(s, aco, lx, ly, lz or None)

    def fraca():
        if s.forma == "2L":
            return mono.flexao_y_2l(s, aco, lb)
        return do.flexao_y(s, aco, lb) if dobrado else ba.flexao_y(s, aco)
    return {"C": tentar(comprimida), "T": tentar(lambda: m.tracao(s, aco)),
            "MY": tentar(fraca), "VY": tentar(lambda: m.cortante_y(s, aco)),
            "VX": tentar(lambda: m.cortante_x(s, aco))}


@lru_cache(maxsize=4096)
def _anexo_f(s: SecaoAco, aco: Aco, dobrado: bool, vao: float, um_vao: bool) -> ba.Resistencia | str:
    """Resistência à sucção com a telha na mesa tracionada, ou por que o Anexo F não vale."""
    if not dobrado:
        return "o anexo é só para perfil dobrado"
    if not um_vao:
        return "o anexo pede terça biapoiada ou com transpasse"
    try:
        return do.flexao_sob_telha(s, aco, vao)
    except ba.NaoPrevisto as motivo:
        return str(motivo)


def _kn(v: float) -> str:
    return f"{v:.2f}".replace(".", ",")


def _exigir(r):
    if isinstance(r, str):
        raise ba.NaoPrevisto(r)
    return r


def _cb_sob_a_laje(x, m, a, b) -> float:
    """O da viga mista, de `viga_mista_continua`, com o arredondamento de `_cb`. `m`: o diagrama inteiro, positivo em cima tracionado."""
    return math.floor(min(vmc.cb_sob_a_laje(x, -m, a, b), ba.CB_MAXIMO) * 20 + 1e-9) / 20


def _reforco_em(x, reforco, onde) -> np.ndarray:
    """O momento resistente com as barras nas abscissas `onde`; entre duas estações, o menor delas."""
    return np.array([reforco[perto].max() if (perto := np.abs(x - v) < 1e-9).any() else
                     min(reforco[max(i - 1, 0)], reforco[min(i, len(x) - 1)]) for v in onde for i in (int(np.searchsorted(x, v)),)])


def _cb(s: SecaoAco, x, m, a, b) -> float:
    dentro = (x >= a - 1e-9) & (x <= b + 1e-9)
    na_ponta, ma, mb, mc, na_outra = (float(np.interp(a + k * (b - a) / 4, x, m)) for k in range(5))
    # o trecho menor que o passo das estações pode não ter nenhuma dentro (AS.5k): entram as pontas e os quartos
    maior = max(float(np.abs(m[dentro]).max(initial=0.0)), *map(abs, (na_ponta, ma, mb, mc, na_outra)))
    # arredonda para baixo, a favor da segurança, para reaproveitar a conta
    vira = ba.troca_de_lado(np.array([na_ponta, *m[dentro], na_outra]))
    return math.floor(ba.fator_cb(maior, ma, mb, mc, ba.parametro_rm(s, vira)) * 20 + 1e-9) / 20


def _ligacoes_do_composto(s: SecaoAco, p: _Peca, comprimida: bool, tracionada: bool) -> list[str]:
    """O que a conta do perfil composto supõe entre os dois perfis (D-3501)."""
    if s.forma in pf.DE_COSTAS and p.travejamento is not None:
        return [tj.nota(s, p.travejamento, comprimida)]
    if s.forma in pf.DE_COSTAS and (comprimida or tracionada):
        n = mono.ligacoes_minimas(s, p.L, p.lx, p.ly, comprimida)
        return [f"Conta com {n} chapa{'s' if n > 1 else ''} entre {'as cantoneiras' if s.forma == '2L' else 'os dois U'} ao longo da barra, soldada{'s' if n > 1 else ''} ou com parafusos "
                "protendidos."] if n else []
    if s.forma in do.CAIXAS:
        maior = do.espacamento_da_solda(s, p.L, p.lx, p.ly, comprimida, tracionada)
        return [f"Conta com solda intermitente entre os dois perfis, com até {math.floor(maior * 100 + 1e-6)} cm entre os cordões."]
    return []


def _ligacao_do_travejamento(pior: _Pior, s: SecaoAco, aco: Aco, p: _Peca, nomes: list[str], n: np.ndarray, vx: np.ndarray) -> list[str]:
    """MET.14l2h: a solda ou o parafuso de cada chapa, na combinação em que a compressão e o cortante em x, somados, a carregam mais."""
    if not p.travejamento.quantas:
        return []
    contas = tj.na_ligacao(s, aco, p.ly, p.travejamento, n.max(axis=1), np.abs(vx).max(axis=1))
    if isinstance(contas, str):
        return [f"Ligação do travejamento sem conta: {contas}."]
    for x in contas[1]:
        pior.por(tj.LIGACAO, x.sd, x.rd, x.unidade, nomes[contas[0]], x.titulo, None, x.item, x.passos)
    return []


def _do_esticador(perfil: str) -> ba.Resistencia:
    """A resistência do esticador da barra redonda, da carga de trabalho do catálogo (D-3355)."""
    d, modo = pf.perfil(perfil).b, "Resistência do esticador"
    rd = cv.resistencia_do_esticador(d)
    return ba.Resistencia(rd, modo, ((modo, rd),), (
        ba.Passo("Carga de trabalho", cv.CARGA_DO_ESTICADOR[d] * 4.4482216e-3, "kN"), ba.Passo("Conversão para a resistência de cálculo", 1.5)))


DO_CABO = ("Cabo de aço verificado pela EN 1993-1-11, porque a NBR 8800 não dá a resistência dele: 80 % da carga de ruptura mínima, pelo laço com grampos, "
           "dividida por 1,5. Conta com o cabo esticado pelo esticador; a força dessa montagem não está somada (D-4300 e D-4304).")


def _verificar_redonda(p: _Peca, aco: Aco, nomes: list[str], esf: np.ndarray) -> tuple[_Pior, list[str]]:
    """O tirante de barra redonda (MET.39) ou de cabo: só tração, na barra e na rosca das pontas. A esbeltez não se limita na barra montada esticada (5.2.8)."""
    if not getattr(p.elemento, "so_tracao", False):
        raise ba.NaoPrevisto(f"{pf.o_flexivel(p.perfil)} só trabalha à tração: marque «Só à tração» nos extremos")
    if len(p.barras) > 1:
        raise ba.NaoPrevisto("há outra peça ligada no meio do tirante flexível, que não resiste à flexão: lance um tirante de cada lado dela")
    if p.carga_no_vao:                                          # MET.35: a carga em plano que alguém mandou para o tirante
        raise ba.NaoPrevisto("há carga no vão do tirante flexível, que não resiste à flexão: tire o tirante das peças que recebem a carga")
    pior, n = _Pior(), esf[..., 0].mean(axis=1)
    if n.min() < -SEM_COMPRESSAO:
        c = int(n.argmin())
        pior.por("Compressão", -n[c], 0.0, "kN", nomes[c], "O tirante flexível não resiste à compressão, e sem ele a estrutura não se sustenta", None, "5.3")
    puxa = esf[..., 0].max(axis=1)                               # na ponta de cima, com o peso dela
    c = int(puxa.argmax())
    if pf.do_cabo(p.perfil):                                     # MET.39c
        for nome, r in {"Tração": cabo.tracao(p.perfil, aco), **cabo.terminais(p.perfil)}.items():
            pior.por(nome, max(float(puxa[c]), 0.0), r.rd, "kN", nomes[c], r.modo, None, "EN 1993-1-11, 6.2" if nome == "Tração" else "", r.passos)
        return pior, [DO_CABO]
    r = ba.tracao_rosqueada(secao(p.perfil), aco)
    pior.por("Tração", max(float(puxa[c]), 0.0), r.rd, "kN", nomes[c], r.modo, None, "5.2.7", r.passos)
    notas = ["Conta com a barra montada esticada, " + ("pelo esticador" if p.esticador else "e o desenho não traz como ela se aperta: detalhe à parte")
             + "; a força dessa montagem não está somada (D-4300)."]
    if p.esticador:                                              # MET.39b
        r = _do_esticador(p.perfil)
        pior.por("Esticador", max(float(puxa[c]), 0.0), r.rd, "kN", nomes[c], r.modo, None, "", r.passos)
        notas.append("O esticador é o forjado da ASTM F1145, com 1,5 vez a carga de trabalho do catálogo (D-3355); o de outro fabricante pode resistir a mais.")
    return pior, notas


def _fracoes(p: _Peca) -> tuple[float, float]:
    """As das pontas da peça no perfil de altura variável."""
    if not pf.perfil(p.perfil).alturas:
        return 0.0, 1.0
    return tuple(bm.fracao(p.elemento, b.origem[0].intervalo[k]) for k, b in ((0, p.barras[0]), (1, p.barras[-1])))


def _verificar_peca(p: _Peca, aco: Aco, nomes: list[str], x: np.ndarray, esf: np.ndarray, alem=None, calha=None, direta=None, torcao=None,
                    do_portico=None, sob_a_laje=None, reforco=None) -> tuple[_Pior, list[str]]:
    """`esf`: combinação × estação × (N, Vy, Vz, T, My, Mz) locais; o y local é o x da seção e a tração é positiva. `direta`: (bimomento, T livre, T do
    empenamento) por estação, da torção do guarda-corpo apoiado na peça (D-3724). `torcao`: os mesmos três e o T inteiro, combinação × estação, da torção do pórtico, nas
    combinações sem a escada e o guarda-corpo, que são as primeiras (D-4166). `do_portico`: os três da conta
    das peças que não trabalham como viga e dos perfis que aquela não tem (D-4240). `alem` (AS.9n): as abscissas e os momentos Mx com os do trecho que
    continua na outra peça, para o Cb. `calha` (AS.9p): a torção da calha, das peças do vão, da borda dele e da quebra em planta. `sob_a_laje`: o diagrama inteiro de My da viga
    mista, em que o de `esf` só tem o lado negativo. `reforco`: combinação × estação, o momento negativo resistente com as barras da laje, zero onde elas não contam."""
    if pf.flexivel(p.perfil):
        return _verificar_redonda(p, aco, nomes, esf)
    if calha is not None and (pf.perfil(p.perfil).alturas or getattr(p.elemento, "flecha", 0.0) or secao(p.perfil).forma == "2LU"):
        raise ba.NaoPrevisto(f"a torção {calha.origem} não tem conta neste perfil: use um perfil reto, de altura constante")
    if p.segue and pf.perfil(p.perfil).alturas:                                   # não há seção fora da peça: o que passa da ponta entra só no Lb
        p = replace(p, trechos=[(max(a, 0.0), min(b, p.L)) for a, b in p.trechos],
                    lb={**p.lb, **{q: max(p.lb.get(q, 0.0), b - a) for q, (a, b) in enumerate(p.trechos) if a < 0.0 or b > p.L}})
    if calha is not None and (pf.perfil(p.perfil).alturas or getattr(p.elemento, "flecha", 0.0)):       # a do pórtico sozinha é contra a segurança (D-3900, item 10)
        raise ba.NaoPrevisto("torção da calha: não se verifica em perfil curvo nem de altura variável")
    if pf.perfil(p.perfil).alturas:                                               # AS.4b: Anexo G
        pior, (de, ate) = _Pior(), _fracoes(p)
        av.verificar(pior, p.perfil, aco, nomes, x, esf, fracao=lambda v: de + (ate - de) * v / p.L, comprimento=p.L, lx=round(p.lx, 4),
                     ly=round(p.ly, 4), trechos=p.trechos, viga=p.tipo == "Viga", axial_de_viga=AXIAL_DE_VIGA, destravados=p.lb, lz=round(p.lz, 4), mesas=p.mesas, do_portico=do_portico)
        return pior, []
    if getattr(p.elemento, "flecha", 0.0):                                        # AS.4c
        if p.digitados:
            raise ba.NaoPrevisto("os comprimentos digitados não entram na conta do perfil curvo: volte-os ao automático (D-4311)")
        pior, arco = _Pior(), bm.arco_montado(p.elemento)
        altura = bm.eixos_locais(p.elemento.inicio, p.elemento.fim, p.elemento.angulo)[2]
        return pior, pc.verificar(pior, secao(p.perfil), aco, nomes, x, esf, raio=arco.raio, no_alma=bm.na_altura_da_secao(p.elemento),
                                  desenvolvimento=p.L, lx=round(p.lx, 4), ly=round(p.ly, 4), trechos=p.trechos, viga=p.tipo == "Viga",
                                  axial_de_viga=AXIAL_DE_VIGA, giro=p.giro,
                                  balanco=K_FLAMBAGEM[BALANCO] if p.livre or p.linha_livre else 1.0,
                                  tracao_dentro=-math.copysign(1.0, sum(u * v for u, v in zip(arco.n, altura))),       # My > 0 traciona a face +z
                                  livre_no_comeco=p.livre == "i", no_plano=(p.lx if bm.na_altura_da_secao(p.elemento) else p.ly) if p.tipo in BANZOS else None)
    linha = 0.0                                                                   # m: o Lb da linha com o arco; 0 fora dela
    if p.giro:                                                                    # a reta que segue num arco flamba junto com ele
        eixo, curvada = fl.KLY if p.giro_na_alma else fl.KLX, secao(p.perfil)
        lx, ly = (p.automatico[c] if c in p.digitados else v for c, v in ((fl.KLX, p.lx), (fl.KLY, p.ly)))
        fora = ly if p.giro_na_alma else lx
        k = K_FLAMBAGEM[BALANCO] if p.linha_livre else 1.0
        if curvada.forma not in ("I", "TR", "TC") or curvada.mesas:
            raise ba.NaoPrevisto("segue num perfil curvo que não se verifica (D-3505)")
        if k * p.giro > pc.CURVA_FORTE:
            raise ba.NaoPrevisto("segue num perfil curvo sem contenção lateral, que gira em volta da corda (D-3505)")
        maior = pc.comprimento_de_flambagem(curvada, p.giro_na_alma, fora, fora / (k * p.giro))
        # também na flexão: a emenda não segura de lado (D-3505); com a curva no plano das mesas, vale a linha estendida
        linha = pc.comprimento_destravado(curvada, fora, fora / (k * p.giro)) if p.giro_na_alma else ly
        if eixo not in p.digitados:                                               # D-4311: o digitado vale como está
            p = replace(p, **{"ly" if p.giro_na_alma else "lx": maior}, lz=p.lz if fl.KLZ in p.digitados or not p.lz else max(p.lz, maior))
    s, dobrado = secao(p.perfil), pf.perfil(p.perfil).familia in pf.DOBRADOS
    if s.forma == "2LU":                                                          # as duas soltas, cada uma com metade da força (D-3830)
        pior, avisos = _verificar_peca(replace(p, perfil=pf.componente(pf.perfil(p.perfil)).nome), aco, nomes, x, esf / 2)
        return pior, [*avisos, "As duas cantoneiras em U contam soltas, cada uma com metade da força."]
    n, vx, vy, mx, my = -esf[..., 0], esf[..., 1], esf[..., 2], esf[..., 4], esf[..., 5]
    pior, avisos = _Pior(), []
    lb = max(max(linha, p.travado_nos_trechos) if v is None else v for v in p.mesas)
    r = _rd_fixas(s, aco, dobrado, round(p.lx, 4), round(p.ly, 4), round(lb, 4), round(p.L, 4), round(p.lz, 4), p.travejamento)
    tol = 1e-3                                                                    # kN e kN·m
    if s.forma == "L":
        b = p.elemento
        if not (getattr(b, "articulada_inicio", False) and getattr(b, "articulada_fim", False)) or \
                getattr(b, "carga_permanente", 0.0) or getattr(b, "carga_variavel", 0.0) or p.carga_no_vao:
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
    if p.travejamento is not None and (n.max() > tol or np.abs(vx).max() > tol):
        avisos += _ligacao_do_travejamento(pior, s, aco, p, nomes, n, vx)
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
    com_torcao = [c for c, nome in enumerate(nomes) if (caixao and not nome.endswith(SOMAS) or not caixao and (nome.endswith(SOMAS) or s.forma in tb.TUBOS and torcao is None))
                  and (direta is not None or np.abs(esf[c, :, 3]).max() > tol)] if tb.tem_conta(de_t) and not (calha is not None and calha.com_a_escada) else []
    if do_portico is not None and s.forma in tp.SO_LIVRE:                         # só o cisalhamento
        zeros = np.zeros_like(n)
        corte = sum(np.abs(v) / _exigir(r[chave]).rd if np.abs(v).max() > tol else zeros for v, chave in ((vy, "VY"), (vx, "VX")))
        tp.verificar(pior, TORCAO, tp.Tensoes.so_livre(s), aco, aco.fy / GAMA_A1, do_portico, nomes, x, esf[..., 3], zeros, zeros, corte)
        do_portico = None
    if not (tem_mx or tem_my or com_torcao or torcao is not None or do_portico is not None):
        return pior, avisos
    nc = np.maximum(n, 0.0).max(axis=1)                                           # C.2.2, com a carga no vão (Cm = 1)
    if (nc >= min(nex, ney)).any():
        c = int(nc.argmax())
        pior.por("Axial com flexão", nc[c], min(nex, ney), "kN", nomes[c], "Flambagem elástica da barra", None, "C.2.2", razao=math.inf)
        return pior, avisos
    if s.forma == "2UC":
        avisos.append("Na flexão, os dois U contam soltos, cada um com metade do momento (D-3269).")
    b1x, b1y = (1.0 / (1.0 - nc / ne) for ne in (nex, ney))
    mxa, mya = np.abs(mx) * b1x[:, None], np.abs(my) * b1y[:, None]
    razao_y = mya / r_my.rd if tem_my else np.zeros_like(n)
    if tem_my:
        c, k = np.unravel_index(mya.argmax(), mya.shape)
        pior.por(MY, mya[c, k], r_my.rd, "kN·m", nomes[c], r_my.modo, float(x[k]), "9.8" if dobrado else "5.4.2 e Anexo D", r_my.passos)
    razao_x = np.zeros_like(n)
    telha = p.telha != SEM_TELHA
    sob_telha = _anexo_f(s, aco, dobrado, round(p.L, 4), p.um_vao) if tem_mx and p.telha == TELHA_COM_ANEXO_F else ""
    if telha and tem_mx:
        avisos += te.notas_da_telha(p.telha == TELHA_COM_ANEXO_F, sob_telha if isinstance(sob_telha, str) else "")
    if tem_mx:
        um_eixo = s.forma in ("2L", "T") or bool(s.mesas) or p.mesas != (None, None)      # a resistência muda com o lado comprimido
        for q, (a, b) in enumerate(p.trechos):
            dentro = (x >= a - 1e-9) & (x <= b + 1e-9)
            for c, em_cima in itertools.product(range(len(nomes)), (True, False) if um_eixo else (True,)):
                aqui = dentro & ((mx[c] < 0) == em_cima) if um_eixo else dentro          # My positivo traciona em cima
                # as pontas do trecho podem cair entre estações, e o trecho curto não ter nenhuma (AS.5)
                pontas = [v for v in (a, b) if not um_eixo or (np.interp(v, x, mx[c]) < 0) == em_cima]
                onde = np.array([*x[aqui], *pontas])
                if max(np.interp(onde, x, mxa[c]), default=0.0) <= tol:
                    continue
                sem_cb = linha or q in p.lb or nomes[c].endswith(SOMAS)                    # a envoltória da escada não é um diagrama: Cb = 1 (D-3810)
                lb_do_trecho = max(linha, p.lb.get(q, 0.0), b - a if p.segue else 0.0) or b - a
                cb_ = 1.0 if sem_cb or alem is not None and alem[1] is None else _cb_sob_a_laje(x, sob_a_laje[c], a, b) if sob_a_laje is not None else _cb(s, x, mx[c], a, b) if alem is None else _cb(s, alem[0], alem[1][c], a, b)
                furada = aa.no_trecho(s, p.aberturas, a, b, lb_do_trecho)
                solta = _rd_mx(furada, aco, dobrado, round(lb_do_trecho, 4), cb_, em_cima)
                lados = ((mxa[c], solta),)
                if (digitado := p.mesas[0 if em_cima else 1] if um_eixo else None) is not None:                 # D-4311
                    solta = _rd_mx(furada := aa.no_trecho(s, p.aberturas, a, b, digitado), aco, dobrado, round(digitado, 4), 1.0, em_cima)
                    lados = ((mxa[c], solta),)
                elif telha:                                                       # My negativo comprime a mesa de cima, a da telha
                    # F.4: com o momento mudando de sinal no vão, alguma peça apoia a terça no meio, e em volta dela não é a sucção
                    anexo = not isinstance(sob_telha, str) and not te.tc.trocas_de_sinal(mx[c])
                    presa = _rd_mx(s, aco, dobrado, 0.0, 1.0)
                    lados = ((np.where(mx[c] < 0, mxa[c], 0.0), presa),
                             (np.where(mx[c] > 0, mxa[c], 0.0), max(solta, sob_telha, key=lambda r: r.rd) if anexo else solta))
                conta = any(rd is solta and np.interp(onde, x, momento).max() > tol for momento, rd in lados)
                if furada is not s and conta and aa.NOTA_DO_J not in avisos and solta.rd < (_rd_mx(s, aco, dobrado, round(lb_do_trecho, 4), cb_, em_cima) if digitado is None else
                                                                       _rd_mx(s, aco, dobrado, round(digitado, 4), 1.0, em_cima)).rd * (1 - 1e-9):
                    avisos.append(aa.NOTA_DO_J)
                for momento, rd in lados:
                    valores = np.interp(onde, x, momento)
                    if reforco is not None:                                       # AS.9l5
                        resiste = np.maximum(rd.rd, _reforco_em(x, reforco[c], onde))
                        razao_x[c, aqui] = np.maximum(razao_x[c, aqui], momento[aqui] / np.maximum(rd.rd, reforco[c, aqui]))
                        k = int((valores / resiste).argmax())
                        if valores[k] > tol and (MX not in pior or valores[k] / resiste[k] > pior[MX].aproveitamento):
                            com = resiste[k] > rd.rd
                            pior.por(MX, float(valores[k]), float(resiste[k]), "kN·m", nomes[c], "Perfil com as barras da laje" if com else rd.modo, float(onde[k]),
                                     "L.2.4.1.3" if com else "5.4.2 e Anexo D", (ba.Passo("Perfil sozinho", rd.rd, "kN·m", "5.4.2 e Anexo D"),) if com else rd.passos)
                        continue
                    k = int(valores.argmax())
                    pico = float(valores[k])
                    razao_x[c, aqui] = np.maximum(razao_x[c, aqui], momento[aqui] / rd.rd)
                    if pico > tol and (MX not in pior or pico / rd.rd > pior[MX].aproveitamento):
                        pior.por(MX, pico, rd.rd, "kN·m", nomes[c], rd.modo, float(onde[k]), "9.8" if dobrado else "5.4.2 e Anexo D", rd.passos)
    if calha is not None and calha.flexao is not None and MX in pior:             # D-4041: em qualquer seção, com Cb = 1
        a_mais, rd = calha.flexao[:, None], _rd_mx(aa.com_menos_torcao(s, p.aberturas, lb), aco, dobrado, round(lb, 4), 1.0).rd
        mxa, razao_x = mxa + a_mais, razao_x + a_mais / rd
        c, k = np.unravel_index(razao_x.argmax(), razao_x.shape)
        pior[MX] = replace(pior[MX], solicitante=float(mxa[c, k]), resistente=float(mxa[c, k] / razao_x[c, k]), aproveitamento=float(razao_x[c, k]), combinacao=nomes[c], x=float(x[k]),
                            passos=(*pior[MX].passos, ba.Passo("Momento da torção na quebra em planta", float(a_mais[c, 0]), "kN·m", "D-4046") if DO_VAO not in calha.de else
                                    ba.Passo("Momento das ligações do contorno do vão", float(a_mais[c, 0]), "kN·m", "D-4041")))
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
    if calha is not None:
        corte = sum(np.abs(v) / _exigir(r[chave]).rd for v, chave in ((vy, "VY"), (vx, "VX")))
        if _por_torcao(pior, lambda direta: tdc.verificar(s, aco, p.L, direta, (axial, razao_x, razao_y), (mxa, mya), (_exigir(r["MY"]).rd, corte), calha.origem), calha, s, nomes, x):
            if do_portico is not None:                                            # D-3903: ela fica no lugar da torção da calha no pórtico, de que só sobra a que a calha não explica
                sobra = tuple(np.maximum(np.abs(parte) - np.abs(dela[:len(parte)]), 0.0) for parte, dela in zip(do_portico, calha.sem_a_telha))
                do_portico = sobra if max(q.max() for q in sobra) > tp.RUIDO else None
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
    if torcao is not None:                                                        # AS.2l (D-4166)
        q, aberta = slice(len(torcao[0])), s.forma in tb.ABERTAS
        *por_t, passos = tb.razoes(s, aco, p.L, _exigir(r["MY"]).rd)
        corte = np.zeros_like(axial[q])
        for v, chave in ((vy, "VY"), (vx, "VX")):
            if np.abs(v).max() > tol:
                corte += np.abs(v[q]) / _exigir(r[chave]).rd
        momentos = tb.flexoes(s, aco, razao_x, mxa, razao_y, mya)[q]
        furada = aa.com_menos_torcao(s, p.aberturas, max(lb, CURTO))
        critico = mxa[q] / (1e3 * ba.momento_critico(furada, max(lb, CURTO), 1.0)) if aberta else np.zeros_like(corte)
        if furada is not s and aa.NOTA_DO_J not in avisos:
            avisos.append(aa.NOTA_DO_J)
        soma = tb.do_portico(s, por_t, axial[q], momentos, corte, torcao, critico)
        c, k = np.unravel_index(soma.argmax(), soma.shape)
        if soma[c, k] > 0.0:
            bim, livre, empenada = (float(v[c, k]) for v in torcao[:3])
            partes = (ba.Passo("bimomento", bim, "kN·m²", "D-4166"), ba.Passo("T de Saint-Venant", livre, "kN·m"), ba.Passo("T do empenamento", empenada, "kN·m"),
                      ba.Passo("MSd/Mcr", float(critico[c, k]), "", "D-4166")) if aberta else (ba.Passo("TSd", livre, "kN·m"),)
            pior.por(TORCAO, soma[c, k], 1.0, "", nomes[c], "", float(x[k]), "5.5.2.3" if aberta else "5.5.2.2", (
                *partes, *passos, ba.Passo("Nsd/Nrd", float(axial[c, k])), ba.Passo("ΣMsd/Mrd", float(momentos[c, k])), ba.Passo("ΣVsd/Vrd", float(corte[c, k]))))
    return pior, avisos


def _nas_aberturas(p: _Peca, aco: Aco, nomes: list[str], x: np.ndarray, esf: np.ndarray, pior: _Pior, calha: bool, bimomentos=(), do_corrimao=None) -> str:
    """MET.42e (D-4404): as conferências das aberturas da alma em `pior`; devolve por que ficou alguma sem conta, ou vazio. `esf`: como em `_verificar_peca`, com o momento inteiro.
    `bimomentos` (kN·m²): os da torção do pórtico, cujo T está em `esf`. `do_corrimao`: (bimomento, T livre, T do empenamento) do guarda-corpo, que `esf` não tem (D-3724)."""
    s = secao(p.perfil)
    if s.forma != "I" or s.mesas:
        return f"{p.aberturas[0].nome}: {aa.fora(s, aco, p.aberturas[0])}"
    n, vy, mx, my = -esf[..., 0], esf[..., 2], esf[..., 4], esf[..., 5]
    # no meio do vão o T pode ser zero com o bimomento no máximo: contam os dois, no centro e nas bordas dela
    maior = lambda linhas: max(float(np.abs(np.interp((a.pontas[0], a.x, a.pontas[1]), x, linha)).max()) for a in p.aberturas for linha in np.atleast_2d(linhas))  # noqa: E731
    da_secao = tb.na_aberta(s)
    parte = maior(esf[..., 3]) * max(s.tw, s.tf) / s.j / (600.0 * aco.fy / GAMA_A1) + sum(da_secao.por_bimomento * maior(b) for b in bimomentos) / (aco.fy / GAMA_A1)
    if do_corrimao is not None:
        bim, livre, empenada = (maior(q) for q in do_corrimao)
        parte += da_secao.por_bimomento * bim / (aco.fy / GAMA_A1) + (da_secao.livre * livre + da_secao.empenada * empenada) / (0.6 * aco.fy / GAMA_A1)
    if calha or parte > torcao_ignorada.PEQUENA:
        return "a viga torce ali, e a conta da abertura não tem torção"
    nc = np.maximum(n, 0.0).max(axis=1)
    b1x, b1y = (1.0 / (1.0 - np.minimum(nc / (math.pi ** 2 * E * i / comp ** 2 * 1e3), 0.99)) for i, comp in ((s.ix, p.lx), (s.iy, p.ly)))      # quem flamba já não passa
    apoios = (*p.apoios, *(v for ponta, v in (("i", 0.0), ("j", p.L)) if ponta not in p.livre))
    return aa.verificar(pior, s, aco, list(p.aberturas), nomes, x, n, vy, mx * b1x[:, None], np.abs(my) * b1y[:, None], ba.flexao_y(s, aco).rd, apoios)


@dataclass(frozen=True)
class _DaCalha:
    """AS.9p e AS.9r: a torção da calha na peça, majorada, por combinação e estação."""
    direta: np.ndarray                      # (bimomento, T livre, T do empenamento)
    presa: np.ndarray | None = None         # a mesma, com a telha segurando o giro
    parafusos: tuple | None = None          # (tração, passos) de `telha_no_giro.nos_parafusos`
    na_terca: tg.NaTerca | None = None
    giro: float = 0.0
    conta: bool | None = None               # se a telha entra; None: decide a peça sozinha
    maiores: list = field(default_factory=list)       # o maior aproveitamento (sem a telha, com ela e os parafusos), para a decisão da terça inteira
    flexao: np.ndarray | None = None        # D-4041: por combinação, o momento Mx que a torção das peças do vão ainda dá, e o que segura o giro do apoio
    de: tuple[str, ...] = (tdc.DA_CALHA,)
    sem_a_telha: np.ndarray | None = None   # a `direta` só da calha, quando `presa` existe
    com_a_escada: bool = False              # a `direta` já tem a torção da escada e do guarda-corpo nas combinações deles (D-4131)

    @property
    def origem(self) -> str:
        return " e ".join(self.de)


def _por_torcao(pior: _Pior, conta, calha: _DaCalha, s: SecaoAco, nomes: list[str], x) -> bool:
    """Se a telha entrou na conta."""
    com_telha = False
    soma, passos = conta(calha.direta)
    if calha.presa is not None:                                                   # a telha entra se com ela a terça e os parafusos ficam melhor do que a terça sozinha
        presa, da_presa = conta(calha.presa)
        forca, dos_parafusos = calha.parafusos
        maiores = float(soma.max()), max(float(presa.max()), float(forca.max()) / calha.na_terca.rd)
        calha.maiores.append(maiores)
        if maiores[1] < maiores[0] if calha.conta is None else calha.conta:
            soma, passos, com_telha = presa, da_presa, True
            c, k = np.unravel_index(forca.argmax(), forca.shape)
            pior.por(tg.NOME, forca[c, k], calha.na_terca.rd, "kN", nomes[c], calha.na_terca.modo, float(x[k]), "14762, 10.5.3", dos_parafusos(c, k))
    c, k = np.unravel_index(soma.argmax(), soma.shape)
    if soma[c, k] > 0.0:
        pior.por(tdc.NOME, soma[c, k], 1.0, "", nomes[c], "", float(x[k]), "8800, 5.5.2.2" if s.forma in tdc.tb.TUBOS else "8800, 5.5.2.3", passos(c, k))
    return com_telha


def _se_torce(pior, calha, tipo: str) -> list[str]:
    """AS.9p, AS.9u3 e AS.9u6: o que fazer quando a peça não aguenta a torção da calha ou das peças do vão."""
    if calha is None or all(n not in pior or pior[n].ok for n in (tdc.NOME, tg.NOME)):
        return []
    na_borda = NA_COBERTURA if tipo in ("Terça", bm.BARROTE, "Viga de cobertura", "Banzo") else NO_PISO
    resolve = {DO_VAO: RESOLVE_NO_VAO, DA_BORDA: na_borda, tq.DA_QUEBRA: tq.RESOLVE, tdc.DA_CALHA: tdc.RESOLVE}
    return [resolve.get(d, RESOLVE_NA_ESCADA) for d in calha.de]


def _descidas(p: _Peca, snap, resultados, raras, ests, para=(0.0, 0.0, -1.0)) -> dict | None:
    """Caso → deslocamento (m) em cada estação na direção `para`, de partida a descida; None na barra quase nessa direção, em que não é
    flecha."""
    casos = {n for c in raras for n, _f in c.parcelas}
    if not casos:
        return None
    eixo = resultados[next(iter(casos))].eixos[p.barras[0].id][0]
    if getattr(p.elemento, "flecha", 0.0):
        eixo = bm.arco(p.elemento).x
    if abs(float(np.dot(eixo, para))) > 0.985:
        return None
    w = {}
    for caso in casos:
        r = resultados[caso]
        desl = [(cm.deslocamento_na_estacao(snap, r, e, com_momento=True), r.eixos[e.barra]) for e in ests]
        w[caso] = np.array([sum(d[k] * float(np.dot(ex[k], para)) for k in range(3)) for d, ex in desl])
    return w


def _da_reta(p: _Peca, w: dict, parcelas, x, so_permanentes: dict | None = None):
    """A descida da peça em relação à reta entre os apoios, com todas as parcelas ou, com o tipo de cada caso, só as permanentes."""
    total = sum((f * w[n][:len(x)] for n, f in parcelas if so_permanentes is None or so_permanentes.get(n) == cb.PERMANENTE), np.zeros(len(x)))
    reta = total[-1] if p.livre == "i" else total[0] if p.livre == "j" else total[0] + (total[-1] - total[0]) * x / p.L
    return total - reta


def _descontada(p: _Peca, w: dict, parcelas, x, fator: float, contra) -> np.ndarray:
    """O que a contraflecha tira da descida da peça em cada estação, no perfil do pórtico. `contra`: ver `_flecha`."""
    rel = _da_reta(p, w, parcelas, x) * fator
    return (rel - vmi.com_contraflecha(rel, _da_reta(p, w, parcelas, x, contra[1]) * fator, contra[0], x, p.L)) / fator


def _na_corda(p: _Peca, x) -> tuple[float, np.ndarray]:
    """(vão, posição das estações na reta entre as pontas da peça)."""
    if not getattr(p.elemento, "flecha", 0.0):
        return p.L, x
    s0, s1 = p.barras[0].origem[0].intervalo[0], p.barras[-1].origem[0].intervalo[1]
    pontos = np.array([bm.ponto_em(p.elemento, s0 + (s1 - s0) * v / p.L) for v in x])
    reta = pontos[-1] - pontos[0]
    vao = float(np.linalg.norm(reta))
    return vao, (pontos - pontos[0]) @ reta / vao


def _flecha(p: _Peca, w: dict, raras, x, limite: float, pior: _Pior, fator: float = 1.0, nome: str = "Flecha", escadas=(), contra=None) -> None:
    """`fator`: inércia do perfil do pórtico sobre a do perfil verificado. No perfil curvo o vão é a corda (AS.4c). `escadas`: de cada escada marinheiro, caso × estação,
    que se somam a cada combinação, uma pessoa em cada uma (D-3815). `contra`: (contraflecha em m, tipo de cada caso)."""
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

    def medir(total) -> list[tuple]:
        """[(estações, quanto cada uma sai da reta entre os apoios, vão)], de `total`, a descida em todas as estações."""
        total, extras = total[:len(x)], total[len(x):]                            # depois das estações, as dos vãos e as da linha
        casos, curva = [], bool(getattr(p.elemento, "flecha", 0.0))
        if curva:
            vao, na_corda = _na_corda(p, x)
            L = vao * (2.0 if p.livre else 1.0)                                   # Tabela B.1, nota a
            reta = total[-1] if p.livre == "i" else total[0] if p.livre == "j" else total[0] + (total[-1] - total[0]) * na_corda / vao
            casos.append((np.arange(len(x)), reta, L))
            # D-3736: vão a vão entre os pilares, entre as pontas do treliçado e entre todos eles, e o balanço além do último; vale a pior
            nos_pilares = (*((0.0,) if "i" not in p.sem_pilar else ()), *p.apoios, *((p.L,) if "j" not in p.sem_pilar else ())) if p.apoios else ()
            for onde in dict.fromkeys((nos_pilares, p.da_trelica, tuple(sorted({*nos_pilares, *p.da_trelica})))) if p.tipo in BANZOS else ():
                if not onde:
                    continue
                cs, ws = np.interp(onde, x, na_corda), np.interp(onde, x, total)
                for a, b, wa, wb in zip(cs, cs[1:], ws, ws[1:]):
                    dentro = np.flatnonzero((na_corda > a - 1e-6) & (na_corda < b + 1e-6))
                    if b - a > 1e-6 and len(dentro):
                        casos.append((dentro, wa + (wb - wa) * (na_corda[dentro] - a) / (b - a), float(b - a)))
                for fora, k, balanco in ((na_corda < cs[0] - 1e-6, 0, cs[0]), (na_corda > cs[-1] + 1e-6, -1, vao - cs[-1])):
                    if fora.any():
                        casos.append((np.flatnonzero(fora), ws[k], 2.0 * balanco))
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
        if not curva and (p.duvida or not p.linha):                               # se a emenda estiver apoiada, vale o vão da peça
            casos += medidas(total)
        return [(onde, total[onde] - reta, L) for onde, reta, L in casos]

    mais, menos = [], []                                                          # por trecho medido, o que as escadas somam para cada lado
    for casos in escadas:
        por_trecho = [np.stack([rel for _onde, rel, _L in t]) for t in zip(*(medir(q) for q in casos))]
        mais = [a + r.max(axis=0) for a, r in zip(mais or [0.0] * len(por_trecho), por_trecho)]
        menos = [a + r.min(axis=0) for a, r in zip(menos or [0.0] * len(por_trecho), por_trecho)]
    for c in raras:
        total = sum(f * w[n] for n, f in c.parcelas)
        if contra is not None:
            total[:len(x)] -= _descontada(p, w, c.parcelas, x, fator, contra)
        for i, (onde, rel, L) in enumerate(medir(total)):
            rel = np.maximum(np.abs(rel + mais[i]), np.abs(rel + menos[i])) * fator if mais else np.abs(rel) * fator
            k = int(rel.argmax())
            if rel[k] > 1e-7:
                pior.por(nome, rel[k] * 1e3, L / limite * 1e3, "mm", c.nome + (SOMA if mais else ""), f"vão/{L / rel[k]:.0f}, limite vão/{limite:.0f}", float(x[onde[k]]),
                         "Tabela B.1")


def _nota_da_contraflecha(tem: float, sugerida: float, permanente: float, mista: bool) -> list[str]:
    """AS.9l, D-4121."""
    if tem:
        return [f"Contraflecha de {1000 * tem:.0f} mm no meio do vão, descontada da flecha até a flecha das cargas permanentes (B.3.2)."
                + (f" Essa flecha é de {1000 * permanente:.0f} mm: a viga fica mais alta no meio do que devia." if tem > permanente + 0.0005 else "")]
    if sugerida:
        return [f"Contraflecha sugerida: {1000 * sugerida:.0f} mm no meio do vão." + ("" if mista else " Com ela a flecha atende.")]
    return []


def _em_ordem(pior: dict) -> tuple[Verificacao, ...]:
    return tuple(sorted(pior.values(), key=lambda v: (v.nome == "Esbeltez" and v.ok, -v.aproveitamento)))


def _sem_vento(combs) -> dict[int, float]:
    """D-3320: posição → fator da carga variável das combinações sem vento, as que se repetem com ela em vãos alternados."""
    return {k: f for k, c in enumerate(combs) if not any(n.startswith("Vento") for n, _f in c.parcelas)
            for n, f in c.parcelas if n == te.VARIAVEL and f > 0.0}


def _tercas_com_luz(edificio) -> set[str]:
    """AS.9d: os ids das terças sob uma cobertura com telha translúcida."""
    return {i for c in edificio.conjuntos_metalicos if c.tipo == cj.COBRIR and fc.tem_luz({**cj.padroes(c.tipo), **c.parametros})
            for m in fc.macros_de_apoio(edificio, c) for i in m.barras.values()}


class _NaoSeSepara(Exception):
    """AS.9h: por que a carga de concretagem de quem chega na viga não se conhece."""


def _ao_contrario(obra, comprimento: float) -> tuple:
    """As cargas de obra vistas da outra ponta: a peça corre ao contrário do eixo do elemento."""
    return tuple(replace(q, x0=comprimento - q.x1, x1=comprimento - q.x0) for q in obra)


class Verificador:
    """As peças de aço do pórtico com os esforços das combinações prontos. `peca(k)` verifica a peça com o perfil dela; `peca(k, nome)`, com
    outro perfil e os mesmos esforços, para a escolha do mais leve (MET.21b)."""

    def __init__(self, projeto, edificio, portico, checar=None):
        """`portico`: (snapshot, resultados dos casos, ...) de `portico_resolvido`. `checar`: chamada entre as peças, para cancelar."""
        self.edificio = edificio
        self.snap, self.resultados = snap, resultados = portico[0], portico[1]
        self._projeto, self._edificio = projeto, edificio
        self.checar = checar or (lambda: None)
        self._v = lambda chave: cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor
        um = next(iter(resultados.values()))
        self._juncoes = _Pecas(edificio, snap, um.eixos, self._v("metalicas_travamento_lateral") == NAS_PECAS)
        self.pecas = self._juncoes.todas()
        self._telha_nas_tercas(edificio, self._v("metalicas_telha_nas_tercas"))
        com, vazios, travejados = cargas_nas_barras.fora_do_eixo(snap), aa.no_modelo(edificio), tj.no_modelo(edificio)
        for p in self.pecas:
            if p.elemento.id in travejados and pf.perfil(p.perfil).forma in pf.DE_COSTAS:
                p.travejamento = tj.da_peca(travejados[p.elemento.id], *(np.array(self._juncoes.xyz[no]) for no in (p.barras[0].no_i, p.barras[-1].no_j)))
            if p.elemento.id in vazios:
                ponto = lambda no: np.array(self._juncoes.xyz[no])  # noqa: E731
                p.aberturas = tuple(aa.da_peca(vazios[p.elemento.id], [(p.x[k], ponto(b.no_i), ponto(b.no_j)) for k, b in enumerate(p.barras)]))
            p.usar_digitados()
            p.carga_no_vao = any(b.id in com for b in p.barras)
        if any(p.tipo in bm.PASSAM and pf.flexivel(p.perfil) for p in self.pecas):
            for p in self.pecas:
                p.esticador = p.elemento.id in self.tipicos.esticadas
        self.avisos: list[str] = []
        self._w: dict[int, list] = {}
        self._quebras: dict[int, tq.Eixo | None] = {}
        self._das_quebras: dict[tuple[int, str], tuple] = {}
        self._de_obra: dict[int, tuple] = {}                     # AS.9h
        self._peca_da_barra: dict[str, int] = {}
        self._da_escada: dict[int, tuple] = {}                   # peça → (mínimo, máximo) do que a escada marinheiro soma, por estação (AS.10c)
        self._w_da_escada: dict[tuple[int, str], list] = {}      # (peça, flecha) → por escada, caso em serviço × estação (AS.10g)
        self._andam: dict[int, list] = {}                        # peça → `_andam_com_a_escada` nas estações dela e do pilar
        self._soma_de: dict[int, str] = {}                       # peça → o que se somou a ela, no nome da combinação
        self.marinheiros = NoPortico(edificio, snap, self._gamas_das_escadas())
        self.corrimao = DoCorrimao(edificio, snap, self._v("metalicas_gama_variavel"), self._juncoes, self.pecas)
        self._vento_nas_telhas: dict[str, ft.NaBarra] = {}
        if not self.pecas:
            return
        self._pares(edificio)
        flexiveis = {p.elemento.id: p.barras[0] for k, p in enumerate(self.pecas)
                     if getattr(p.elemento, "so_tracao", False) and k not in self._x and len(p.barras) == 1}
        self.tirantes = tf.Tirantes(snap, resultados, flexiveis) if flexiveis else None          # D-4300
        self.ultimas, self.raras, self.avisos = combinacoes(projeto, edificio, snap, resultados, *([self.tirantes] if flexiveis else []))
        if self.tirantes is not None:
            self.resultados = resultados = self.tirantes.resultados
        self.avisos += (vento_cobertura.avisos_do_edificio(edificio) if vento.ligado(projeto, edificio) else
                        vento_paredes.sem_vento(edificio, motivo="o vento está desligado no pórtico"))
        if vento.ligado(projeto, edificio) and vento_paredes.ligado(edificio):
            self.avisos += vento_paredes.Paredes(edificio, snap).avisos
        self.avisos += [*atravessadas(edificio), *aberturas_cobertura.avisos(edificio), *aberturas_piso.avisos(edificio)]
        if soltas := aa.sem_peca(aa.no_modelo(edificio), [(p.elemento.id, p.aberturas) for p in self.pecas]):
            self.avisos.append(f"Abertura na alma fora do eixo da peça no pórtico, sem conferência: {', '.join(soltas)}.")
        if self._juncoes.emendadas:
            nomes = sorted(set(self._juncoes.emendadas))
            self.avisos.append(f"Barras emendadas em linha, sem apoio certo no nó da emenda: {', '.join(nomes[:8])}{'…' if len(nomes) > 8 else ''}. "
                               "A flambagem, a flexão e a flecha contam a linha até o apoio seguinte (D-3181 e D-3508); uma barra só dá resultado menos conservador.")
        self._calha = tdc.DaCalha(edificio, self._juncoes, self.pecas)             # AS.9p
        self._telha_conta: dict[tuple, bool] = {}
        self._telha_no_giro = self._v("metalicas_telha_no_giro") == SIM            # AS.9r
        self._psi2 = cm.coeficientes_do_projeto(projeto, edificio)[1][2]
        self._tipos = {c.id: c.tipo or cm.TIPO_DO_CASO.get(c.id, cb.VARIAVEL) for c in snap.casos}
        self.edificio = edificio
        self._das_barras, self._gama = None, peso_especifico(projeto, edificio)                                   # AS.9l5
        self._sob_laje = mistas.por_peca(edificio, self._gama) if edificio.conjuntos_metalicos else {}        # AS.9g
        casos = list(resultados)
        self._fatores = np.array([[sum(f for n, f in c.parcelas if n == caso) for caso in casos] for c in self.ultimas])
        grupos = [(b.id, self.corrimao.estacoes(b.id, self.marinheiros.estacoes(b.id, cm.estacoes(snap, b.id, ccp.ESTACOES)))) for p in self.pecas for b in p.barras]
        preparo: dict = {}
        blocos = np.stack([np.asarray(cm.esforcos_em_bloco(snap, resultados[c], grupos, preparo)) for c in casos])     # caso × estação × 6
        self._nomes = [c.nome for c in self.ultimas]
        self._locais = {x.id: q.nome for q in edificio.pavimentos for x in q.vigas}
        local, de_qual = vento_cobertura.com_succao_local(edificio, snap) if vento.ligado(projeto, edificio) else (None, {})
        self._local = (local, cm.resolver_casos(local)) if local is not None else (None, {})
        em_local = np.stack([np.asarray(cm.esforcos_em_bloco(local, self._local[1][c.id], grupos)) for c in local.casos]) if local is not None else None
        self._estacoes, i, g = [], 0, 0
        self._acrescimo: dict[int, np.ndarray] = {}              # terça → caso da sucção local × estação × 6
        self._em_local: list = []                                # peça → caso da sucção local × estação × 6
        for p in self.pecas:
            meus = grupos[g:g + len(p.barras)]
            ests = [e for _b, es in meus for e in es]
            x = np.array([p.x[k] + e.x for k, (_b, es) in enumerate(meus) for e in es])
            self._estacoes.append((ests, x, blocos[:, i:i + len(ests)]))
            self._em_local.append(em_local[:, i:i + len(ests)] if em_local is not None else None)
            if (p.tipo in NAS_TELHAS or p.tipo == bm.BARROTE) and em_local is not None and np.abs(em_local[:, i:i + len(ests)]).max() > 1e-6:
                self._acrescimo[len(self._estacoes) - 1] = em_local[:, i:i + len(ests)]
            g += len(p.barras)
            i += len(ests)
        self._do_conjunto: dict[int, list] = {}                  # peça → (estações, posição no esforço, acréscimo por combinação)
        self._com_succao(de_qual)
        self._vento_nas_telhas = self._dos_fixadores(de_qual)
        self._so_tracao(edificio)
        self._com_carga_concentrada(edificio, grupos, preparo)
        self._trelicados(edificio)
        self._com_marinheiros(grupos)
        self._trelicados_com_escada()
        self._das_outras = tp.DasOutras(self._juncoes, self.pecas, lambda k: self._estacoes[k][1], self._t_do_portico, _fracoes)
        self._travamento = tv.Travamento(self)
        self.avisos += self._travamento.avisos + self.na_borda.avisos

    def _t_do_portico(self, k: int) -> np.ndarray:
        """kN·m, combinação × estação: a torção de todas as combinações do pórtico, com as da sucção local mesmo na peça sem ela e as posições
        da carga concentrada que pedem de alguma peça da barra, para a barra inteira ter as mesmas."""
        t = self._fatores @ self._estacoes[k][2][..., 3]
        locais = t[self._repetidas] + (self._fatores_locais @ self._acrescimo[k][..., 3] if k in self._acrescimo else 0.0)
        partes = [t, locais]
        if k in self._t_moveis:
            partes += [t[self._com_sobrecarga] + self._f_ultimas[self._com_sobrecarga, None] * da_forca for da_forca in self._t_moveis[k][1]]
        return np.concatenate(partes)

    def linhas_da(self, k: int) -> np.ndarray:
        """As linhas de `_t_do_portico` das combinações da peça, na ordem de `_nomes_da`, sem a escada e o guarda-corpo."""
        n, nl, ns = len(self._nomes), len(self._nomes_locais), len(self._com_sobrecarga)
        da_barra = self._t_moveis.get(k, ((),))[0]
        blocos = [np.arange(n + (nl if k in self._acrescimo else 0)),
                  *(n + nl + ns * da_barra.index(c) + np.arange(ns) for c in self._moveis.get(k, ((),))[0])]
        return np.concatenate(blocos * (2 if k in self._do_conjunto else 1))

    def _torcao(self, k: int, p: _Peca):
        """(bimomento, T de Saint-Venant, T do empenamento), combinação × estação, das combinações sem a escada nem o guarda-corpo, da peça que não tem a conta das vigas
        nem a do perfil curvo (D-4240)."""
        if getattr(p.elemento, "flecha", 0.0) or self._torcoes.confere(k, p.perfil):
            return None
        s = na_altura(p.perfil, 0.0) if pf.perfil(p.perfil).alturas else secao(p.perfil)
        if s.forma in tp.SO_LIVRE:
            t = np.abs(self._do_portico(k)[..., 3])
            return (0.0 * t, t, 0.0 * t) if t.max() > tp.RUIDO else None
        if s.forma not in tb.ABERTAS or not tb.tem_conta(s) or (q := self._das_outras.esforcos(k, p)) is None:
            return None
        return tuple(e[self.linhas_da(k)] for e in q)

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

    def alturas(self, k: int) -> tuple[float, float]:
        """m, os níveis do começo e do fim da peça."""
        bs, xyz = self.pecas[k].barras, self._juncoes.xyz
        return xyz[bs[0].no_i][2], xyz[bs[-1].no_j][2]

    def eixos_da_secao(self, k: int) -> np.ndarray:
        """O y e o z locais da peça, no edifício: em torno deles giram o My e o Mz de `_esforcos`."""
        return np.array(self._juncoes.eixos[self.pecas[k].barras[0].id][1:], float)

    def _dos_fixadores(self, de_qual: dict[str, str]) -> dict[str, ft.NaBarra]:
        """AS.9t: o vento em cada terça e longarina que leva telha."""
        if not any(c.tipo in ft.ONDE for c in self.edificio.conjuntos_metalicos):
            return {}
        gamas = dict.fromkeys({n for c in self.ultimas for n, f in c.parcelas if n.startswith("Vento") and f > 0}, self._v("metalicas_gama_vento"))   # sem a 2ª ordem global
        perfis = {b.id: b.perfil for b in self.edificio.barras_metalicas if b.funcao in NAS_TELHAS}
        return ft.do_portico(self.snap, self._local[0], de_qual, gamas, lambda i: buscar_aco(self._v(CRITERIO_DO_ACO[pf.perfil(perfis[i]).familia])).nome if i in perfis else None)

    def _com_carga_concentrada(self, edificio, grupos, preparo: dict) -> None:
        """AS.9i2 (D-4123): as combinações com sobrecarga se repetem com a carga concentrada do piso, uma posição por vez, com o fator da sobrecarga.
        De cada peça ficam as posições que mais pedem dela; as peças que dependem umas das outras (o X só à tração com a borda dele e o pilar treliçado)
        levam as mesmas."""
        self._resolvidos_moveis: dict = {}
        self._moveis: dict[int, tuple[list[str], np.ndarray]] = {}                # peça → (casos, caso × estação × 6)
        self._t_moveis: dict[int, tuple[list[str], np.ndarray]] = {}              # peça → (casos da barra inteira, caso × estação da torção)
        self._com_sobrecarga, self._f_raras = np.zeros(0, dtype=int), np.zeros(0)
        local, self._nomes_moveis, avisos = ccp.no_portico(edificio, self.snap)
        self.avisos += avisos
        if local is None:
            return
        self._f_ultimas, self._f_raras = (np.array([self._da_sobrecarga(c) for c in cs]) for cs in (self.ultimas, self.raras))
        if not self._f_ultimas.any():                                             # sem sobrecarga nenhuma no modelo
            self._f_ultimas[:], self._f_raras[:] = self._v("metalicas_gama_variavel"), 1.0
        self._com_sobrecarga = np.flatnonzero(self._f_ultimas)
        self._movel, self._resolver_movel = local, ResolvedorDeCasos(minimo=0)
        casos = [c.id for c in local.casos]
        blocos = np.stack([np.asarray(cm.esforcos_em_bloco(local, self._resolver_movel(local, c), grupos, preparo)) for c in casos])
        dela, i = [], 0
        for k in range(len(self.pecas)):
            dela.append(blocos[:, i:i + len(self._estacoes[k][0])])
            i += dela[-1].shape[1]
        juntas = self._juntas = {k: {k} for k in range(len(self.pecas))}
        onde = {p.elemento.id: k for k, p in enumerate(self.pecas)}
        for ks in (*(({k, d}) for k, d in self._x.items()), *({k, d} for k, bordas in self._borda.items() for _q, d, _r in bordas),
                   *({onde[x.id] for x in (*q.banzos, *(y[0] for y in q.alma)) if x.id in onde} for q in pilares_trelicados(edificio)[0])):
            ks = {k for k in ks if k in juntas}
            todas = set().union(*(juntas[k] for k in ks))
            for k in todas:
                juntas[k] = todas
        na_barra = defaultdict(set)                                               # a posição, pela barra em que a força está
        for c in local.cargas_concentradas:
            na_barra[c.barra_id].add(casos.index(c.caso))
        escolhidos = {k: self._posicoes_que_pedem(k, dela[k], set().union(*(na_barra.get(b.id, ()) for b in self.pecas[k].barras))) for k in juntas}
        for k, grupo in juntas.items():
            if quais := sorted(set().union(*(escolhidos[j] for j in grupo))):
                self._moveis[k] = [casos[c] for c in quais], dela[k][quais]
        da_barra = defaultdict(list)                                              # a torção se reparte na barra inteira: as peças dela com as mesmas posições
        for k, p in enumerate(self.pecas):
            da_barra[self._dono(p)].append(k)
        for ks in da_barra.values():
            if quais := sorted({casos.index(c) for k in ks for c in self._moveis.get(k, ((),))[0]}):
                self._t_moveis |= {k: ([casos[c] for c in quais], dela[k][quais][..., 3]) for k in ks}

    def _dono(self, p: _Peca) -> tuple:
        """A barra inteira de que a peça é parte, como em `torcao_das_outras_pecas`."""
        return (self._juncoes.linhas.get(p.elemento.id, p.elemento.id),) if p.tipo == "Pilar" else (p.elemento.id, p.barras[0].origem[0].ocorrencia)

    def _posicoes_que_pedem(self, k: int, meu: np.ndarray, na_peca: set[int]) -> set[int]:
        """As posições da carga (linhas de `meu`) a verificar: todas as de cima da peça (`na_peca`), as dos extremos de cada esforço e, em cada
        combinação, as de soma de axial com flexão perto da maior. A soma é estimada com Cb = 1 e só com o perfil; a folga cobre o que falta nela."""
        if np.abs(meu).max() <= 1e-3:
            return set()
        base, saida = np.tensordot(self._fatores, self._estacoes[k][2], axes=(1, 0)), set(na_peca)
        for q in range(6):
            pico = np.unravel_index(np.abs(base[..., q]).argmax(), base.shape[:2])[1]
            for v in (meu[..., q], meu[:, [pico], q]):
                saida |= {int(np.unravel_index(f(v), v.shape)[0]) for f in (np.argmax, np.argmin) if np.abs(v).max() > 1e-3}
        p, aco, _f = self._com(k, "")
        if pf.flexivel(p.perfil):                                                 # só à tração: bastam as dos extremos
            return saida
        s = na_altura(p.perfil, 0.0) if pf.perfil(p.perfil).alturas else secao(p.perfil)
        escoa, lb = aco.fy / ba.GAMA_A1 * 1e3, max(y - x for x, y in p.trechos)
        nt, my, nc, mx = s.area * escoa, s.wy * escoa, s.area * escoa, s.wx * escoa
        dobrado = pf.perfil(p.perfil).familia in pf.DOBRADOS
        fixas = _rd_fixas(s, aco, dobrado, round(p.lx, 4), round(p.ly, 4), round(lb, 4))
        nt, nc, my = (r.rd if hasattr(r := fixas.get(chave), "rd") else v for chave, v in (("T", nt), ("C", nc), ("MY", my)))
        try:
            mx = _rd_mx(s, aco, dobrado, round(lb, 4), 1.0).rd
        except ba.NaoPrevisto:
            pass
        for c in self._com_sobrecarga:
            esf = base[c] + self._f_ultimas[c] * np.concatenate([meu, np.zeros_like(meu[:1])])      # posição × estação × 6; a última, sem a carga
            axial = np.where(esf[..., 0] < 0, -esf[..., 0] / nc, esf[..., 0] / nt)
            flexao = np.abs(esf[..., 4]) / mx + np.abs(esf[..., 5]) / my
            uso = (axial + flexao if dobrado else np.where(axial >= 0.2, axial + 8 / 9 * flexao, axial / 2 + flexao)).max(axis=1)
            maior = uso[:-1].max()
            saida |= set(np.flatnonzero(uso[:-1] >= maior - PERTO_DO_MAIOR * max(maior - uso[-1], 0.0) - 1e-12).tolist())
        return saida

    def _da_sobrecarga(self, c) -> float:
        return max((f for n, f in c.parcelas if self._tipos.get(n) == cb.VARIAVEL), default=0.0)

    def _nomes_simples(self, k: int) -> list[str]:
        """As combinações da peça: as do edifício, as repetidas com a sucção local e as repetidas com a carga concentrada."""
        nomes = self._nomes + self._nomes_locais if k in self._acrescimo else self._nomes
        return [*nomes, *(f"{self._nomes[i]} com {self._nomes_moveis[c]}" for c in self._moveis[k][0] for i in self._com_sobrecarga)] if k in self._moveis else nomes

    def _nomes_da(self, k: int) -> list[str]:
        nomes = self._nomes_simples(k) * (2 if k in self._do_conjunto else 1)
        soma = self._soma_de.get(k, SOMA if self.marinheiros else NO_CORRIMAO)
        return nomes + [n + soma for n in nomes] * 2 if k in self._da_escada else nomes

    @property
    def soma(self) -> str:
        """O que a escada marinheiro e o guarda-corpo somam, no nome da combinação que junta várias peças."""
        return OS_DOIS if self.marinheiros and self.corrimao else SOMA if self.marinheiros else NO_CORRIMAO

    def alinhados(self, ks, casos=()) -> list[tuple[list[str], np.ndarray]]:
        """(nomes, esforços) de cada peça de um nó, com as combinações na mesma ordem: se a escada solicita uma delas, as outras as repetem, e as posições da carga
        concentrada que pedem de uma valem para todas. `casos`: as posições, quando já se sabem."""
        casos = list(casos or dict.fromkeys(c for k in ks for c in self._moveis.get(k, ((),))[0]))
        saida = [self._nas_posicoes(k, casos) for k in ks]
        if not any(k in self._da_escada for k in ks):
            return saida
        return [(nomes, esf) if k in self._da_escada else (nomes + [n + self.soma for n in nomes] * 2, np.concatenate([esf] * 3))
                for k, (nomes, esf) in zip(ks, saida)]

    def _nas_posicoes(self, k: int, casos: list[str], ligacoes: bool = False) -> tuple[list[str], np.ndarray]:
        """(nomes, esforços) da peça com a carga concentrada nas posições de `casos`, mesmo as que não pedem dela. No pilar treliçado, cuja 2ª ordem só se fez
        com as dele, as outras somam a força do pórtico à combinação sem ela, com a 2ª ordem desta."""
        ler = self.esforcos_nas_ligacoes if ligacoes else lambda k: (self._esforcos(k), self._nomes_da(k))
        if casos == list(self._moveis.get(k, ((),))[0]):
            return ler(k)[::-1]
        for c in casos:
            self._resolvidos_moveis[c] = self._resolvidos_moveis.get(c) or self._resolver_movel(self._movel, c)
        grupo = self._juntas[k]
        if not any(j in self._do_conjunto for j in grupo):
            with self._com_as_posicoes(k, casos):
                return ler(k)[::-1]
        (esf, inteiros), nomes, onde = ler(k), self._nomes_da(k), {}
        for i, n in enumerate(nomes):
            onde.setdefault(n, []).append(i)
        simples = [*self._nomes_simples(k)[:self._sem_a_carga(k)], *(f"{self._nomes[i]} com {self._nomes_moveis[c]}" for c in casos for i in self._com_sobrecarga)]
        somas, conjunto = ["", *[self._soma_de.get(k, self.soma)] * 2] if k in self._da_escada else [""], 2 if k in self._do_conjunto else 1
        pedidos, linhas, vistos = [n + s for s in somas for _ in range(conjunto) for n in simples], [], Counter()
        fora = {f"{self._nomes[i]} com {self._nomes_moveis[c]}{s}": self._f_ultimas[i] * forca
                for c, forca in zip(casos, self._so_da_forca(k, casos)) for i in self._com_sobrecarga for s in dict.fromkeys(somas)}
        somar = np.zeros((len(pedidos), *esf.shape[1:]))
        for q, n in enumerate(pedidos):
            if (tem := onde.get(n)) is None:
                tem, somar[q] = onde[ccp.sem_a_posicao(n)], fora[n]
            linhas.append(tem[min(vistos[n], len(tem) - 1)])
            vistos[n] += 1
        # nas ligações, as mesmas combinações se repetem em cada sentido da força na borda dos vãos
        blocos = range(0, len(inteiros), len(nomes))
        return [n + inteiros[b][len(nomes[0]):] for b in blocos for n in pedidos], np.concatenate([esf[b:b + len(nomes)][linhas] + somar for b in blocos])

    @cached_property
    def _da_barra_inteira(self) -> dict[object, list[int]]:
        """As peças de cada barra inteira (`_dono`) e as de cada elemento."""
        saida = defaultdict(list)
        for j, p in enumerate(self.pecas):
            saida[self._dono(p)].append(j)
            saida[p.elemento.id].append(j)
        return saida

    @contextmanager
    def _com_as_posicoes(self, k: int, casos: list[str]):
        """A peça `k`, as que dependem dela e as outras da mesma barra, em que a torção se reparte, com a carga concentrada nas posições de `casos`."""
        p = self.pecas[k]
        forcas = {j: self._so_da_forca(j, casos) for j in {*self._juntas[k], *self._da_barra_inteira[self._dono(p)], *self._da_barra_inteira[p.elemento.id]}}
        antes = self._moveis, self._t_moveis, self._das_quebras, self._torcoes._feitas  # noqa: SLF001
        self._moveis = {**self._moveis, **{j: (casos, f) for j, f in forcas.items()}}
        self._t_moveis = {**self._t_moveis, **{j: (casos, f[..., 3]) for j, f in forcas.items()}}
        self._das_quebras, self._torcoes._feitas = {}, {}  # noqa: SLF001
        try:
            yield
        finally:
            self._moveis, self._t_moveis, self._das_quebras, self._torcoes._feitas = antes  # noqa: SLF001

    def nas_ligacoes_em(self, k: int, casos) -> tuple[np.ndarray, list[str]]:
        """`esforcos_nas_ligacoes` com a carga concentrada do piso nas posições de `casos`, as que pedem de alguma das peças do nó."""
        return self._nas_posicoes(k, list(casos), ligacoes=True)[::-1]

    def _so_da_forca(self, k: int, casos: list[str]) -> np.ndarray:
        """Caso × estação × 6, da carga concentrada sozinha."""
        ests = self._estacoes[k][0]
        grupos = [(b.id, [e for e in ests if e.barra == b.id]) for b in self.pecas[k].barras]
        return np.stack([np.asarray(cm.esforcos_em_bloco(self._movel, self._resolvidos_moveis[c], grupos)) for c in casos])

    def _raras_da(self, k: int) -> list:
        raras = self.raras + self._raras_locais if k in self._acrescimo else self.raras
        if k not in self._moveis:
            return raras
        return raras + [replace(c, nome=f"{c.nome} com {self._nomes_moveis[n]}", parcelas=(*c.parcelas, (n, float(f))))
                        for n in self._moveis[k][0] for c, f in zip(self.raras, self._f_raras) if f > 0.0]

    def _pares(self, edificio) -> None:
        """D-3077: peça → a outra diagonal do X."""
        pares = bm.pares_em_x(edificio)
        onde = {p.elemento.id: k for k, p in enumerate(self.pecas) if p.elemento.id in pares}
        frouxas = {k for k in onde.values() if all(b.modificadores == MEIA_AREA for b in self.pecas[k].barras)}
        self._x: dict[int, int] = {onde[a]: onde[b] for a, b in pares.items() if {onde.get(a), onde.get(b)} <= frouxas}

    def _avisar_dos_tirantes(self) -> None:
        t = self.tirantes
        nomes = {p.elemento.id: p.elemento.nome for p in self.pecas}
        if t.presos:
            self.avisos.append(f"Tirante flexível que ficaria comprimido e sem o qual a estrutura não se sustenta: {_lista([nomes[t.ids[k]] for k in sorted(t.presos)])}. "
                               "São verificados também à compressão, a que a barra redonda e o cabo não resistem, e as reações nas fundações contam com ela. Feche o X, ponha outro tirante no sentido contrário ou use "
                               "um perfil que trabalhe à compressão.")
        if t.frouxos:
            self.avisos.append(f"Tirantes que afrouxam em alguma combinação: {_lista([nomes[t.ids[k]] for k in sorted(t.frouxos)])}. Os perfis, as ligações e as "
                               "fundações contam com eles frouxos; os casos simples da planta de cargas são os do pórtico com eles esticados (D-4301).")

    def _so_tracao(self, edificio) -> None:
        """D-3077: no X só à tração, a força da diagonal comprimida passa à outra e às peças da borda do painel. É um estado que se equilibra
        sozinho: +s nas duas diagonais, −s·cos nas travessas e −s·sen nos montantes, com s a compressão que some."""
        self._borda: dict[int, list] = defaultdict(list)         # peça → (estações na borda, uma diagonal, razão dos comprimentos)
        self._flexiveis: set[int] = set()                        # as peças que o pórtico resolve esticadas ou frouxas
        if self.tirantes is not None:
            self._flexiveis = {k for k, p in enumerate(self.pecas) if p.elemento.id in self.tirantes.ids}
            self._avisar_dos_tirantes()
        sozinhas = [p.rotulo for k, p in enumerate(self.pecas) if getattr(p.elemento, "so_tracao", False) and k not in self._x and k not in self._flexiveis and not pf.flexivel(p.perfil)]
        if sozinhas:
            self.avisos.append(f"Só à tração com outra peça ligada entre as pontas, verificadas também à compressão: {_lista(sozinhas)}.")
        if not self._x:
            return
        self.avisos.append("Diagonais só à tração em X: os perfis, as ligações e as fundações contam com a que puxa levando a força inteira a um apoio só; os casos "
                           "simples da planta de cargas são os do pórtico elástico, com as duas (D-4301).")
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
        self._primeira_ordem: dict[str, tuple] = {}              # primeiro banzo do pilar → o que `_normais_do_conjunto` deu do pórtico
        self.conjuntos: list[tuple] = []                         # (Conjunto ou None, PilarTrelicado, motivo, peças dos banzos, acréscimos)
        pilares, desfeitos = pilares_trelicados(edificio)
        if desfeitos:
            self.avisos.append(f"Pilar treliçado com banzo apagado ou mudado de lugar à mão ({', '.join(desfeitos)}): a flambagem do pilar inteiro "
                               "não foi verificada.")
        onde = self._onde = {p.elemento.id: k for k, p in enumerate(self.pecas)}
        for q in pilares:
            ks = [onde.get(b.id) for b in q.banzos]
            if None in ks:
                self.conjuntos.append((None, q, "falta banzo no pórtico", [], []))
                continue
            de_lado = np.cross(q.t, q.eixos[0])
            for k in ks if not q.acima else ():                                         # D-3815
                p = self.pecas[k]
                lados = [(np.asarray(w, float), *self._travamentos(q, ks, w)) for w in (q.eixos[0], de_lado)]
                p.no_pilar = _NoPilar(_das_duas_maneiras([(w, tuple((a, b, "") for a, b in zip(presos, presos[1:])) + (((presos[-1], p.L, "j"),) if solto else ())) for w, presos, solto in lados]),
                                      ((0.0, p.L, ""),), (), frozenset({p.elemento.id}))
            if q.motivo:                                         # D-4623
                self.conjuntos.append((None, q, f"{q.motivo}: fora do cálculo do pilar treliçado", ks, []))
                continue
            if any(pf.perfil(b.perfil).alturas for b in q.banzos):
                self.conjuntos.append((None, q, "banzo de altura variável: fora do cálculo do pilar treliçado", ks, []))
                continue
            presos, livre = (list(lado) for lado in zip(*(self._travamentos(q, ks, w) for w in q.eixos)))
            try:
                c = pt.Conjunto(q, lambda b: secao(b.perfil), presos, livre, K_FLAMBAGEM[BALANCO])
            except ba.NaoPrevisto as erro:
                self.conjuntos.append((None, q, str(erro), ks, []))
                continue
            centros, normais, da_alma = self._primeira_ordem[q.banzos[0].id] = self._normais_do_conjunto(q, ks, lambda k: self._esforcos(k)[..., 0])
            achados = c.acrescimos(normais, centros, da_alma)
            self.conjuntos.append((c, q, "", ks, achados))
            for k, partes in self._do_acrescimo(c, q, ks, achados).items():
                self._do_conjunto.setdefault(k, []).extend(partes)

    def _normais_do_conjunto(self, q, ks, normal_de) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """(meio de cada painel, compressão banzo × combinação × painel, a parte vertical das diagonais). `normal_de(k)`: combinação × estação, da peça `k`."""
        centros = (np.add(q.niveis[1:], q.niveis[:-1]) / 2 if q.niveis else (np.arange(round(q.comprimento / q.painel)) + 0.5) * q.painel)
        normais = np.stack([[np.interp(centros, self._estacoes[k][1], -linha) for linha in normal_de(k)] for k in ks])
        da_alma = np.zeros(normais.shape[1:])
        for b, _eixo, papel in q.alma:
            if papel == "Diagonal" and b.id in self._onde:
                reta = np.subtract(b.fim, b.inicio)
                n = q.painel_em(float(np.dot(np.add(b.inicio, reta / 2) - q.pe, q.t)))
                da_alma[:, n] -= normal_de(self._onde[b.id]).mean(axis=1) * abs(float(np.dot(reta, q.t))) / b.comprimento
        return centros, normais, da_alma

    def _trelicados_com_escada(self) -> None:
        """D-3816: cada combinação se repete com a escada marinheiro e o guarda-corpo, que somam a maior compressão e o maior momento deles em cada painel. O que a 2ª ordem do
        pilar cresce com isso vai às barras junto com a força deles."""
        for i, (c, q, motivo, ks, achados) in enumerate(self.conjuntos):
            if motivo or not any(k in self._da_escada for k in (*ks, *(self._onde[b.id] for b, _e, _p in q.alma if b.id in self._onde))):
                continue
            centros, normais, da_alma = self._primeira_ordem[q.banzos[0].id]
            n, ms = c.forcas(normais, da_alma)
            ms = [np.abs(m) for m in ms]
            # o que o X só à tração passa à borda do painel não está nos casos da escada
            do_x = {k: -self._da_escada[k][0][:, 0] if k in self._da_escada else np.zeros(len(self._estacoes[k][1])) for k in ks}
            for quem in (self.marinheiros, self.corrimao):
                for j in range(len(quem._por_peca[0])):  # noqa: SLF001
                    _x, dela, na_alma = self._normais_do_conjunto(q, ks, lambda k, quem=quem, j=j: quem.na_peca(k)[j][..., 0])
                    a_mais, momentos = c.forcas(dela, na_alma)
                    n = n + np.maximum(a_mais.max(axis=0), 0.0)
                    ms = [m + np.abs(d).max(axis=0) for m, d in zip(ms, momentos)]
                    do_x = {k: x - np.maximum(-quem.na_peca(k)[j][..., 0].min(axis=0), 0.0) for k, x in do_x.items()}
            for k, x in do_x.items():
                aperta = np.interp(centros, self._estacoes[k][1], np.maximum(x, 0.0))
                n, ms = n + aperta, [m + aperta * h0 / 2 for m, h0 in zip(ms, q.h)]
            com = c.por_trecho(n, ms, centros)
            self.conjuntos[i] = (c, q, motivo, ks, [(t, *(np.concatenate(par) for par in zip(antes, depois))) for (t, *antes), (_t, *depois) in zip(achados, com, strict=True)])
            sem, cresce = (self._junto(self._do_acrescimo(c, q, ks, a)) for a in (achados, com))
            for (k, posicao), valor in cresce.items():
                extra = np.maximum(valor - sem.get((k, posicao), 0.0), 0.0).max(axis=0)
                if extra.max() > 1e-9:
                    menos, mais = (x.copy() for x in self._da_escada.get(k, (np.zeros_like(self._estacoes[k][2][0]),) * 2))
                    menos[:, posicao] -= extra
                    mais[:, posicao] += extra
                    self._da_escada[k] = menos, mais
                    self._soma_de.setdefault(k, self.soma)

    @staticmethod
    def _junto(partes: dict[int, list]) -> dict[tuple[int, int], np.ndarray]:
        """{(peça, posição no esforço): combinação × estação} do que `_do_acrescimo` devolve."""
        saida: dict[tuple[int, int], np.ndarray] = {}
        for k, lista in partes.items():
            for dentro, posicao, valor in lista:
                saida[k, posicao] = saida.get((k, posicao), 0.0) + np.where(dentro, valor[:, None] if valor.ndim == 1 else valor, 0.0)
        return saida

    def _travamentos(self, q, ks, w) -> tuple[list[float], bool]:
        """Na direção `w` do pilar treliçado: as abscissas seguras de fora, com a base, e se o topo está livre."""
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
        return juntos, juntos[-1] < q.comprimento

    def _do_acrescimo(self, c, q, ks, achados) -> dict[int, list]:
        """Peça → [(estações, posição no esforço, valor por combinação)] do que a 2ª ordem do pilar inteiro acrescenta ao pórtico."""
        nb, nc, onde, saida = len(ks), len(achados[0][1]) if achados else 0, self._onde, {}

        def somar(k, dentro, posicao, valor):
            if dentro.any() and np.abs(valor).max() > 1e-9:
                saida.setdefault(k, []).append((dentro, posicao, valor))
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
            if k is None or papel == "Montante" and not q.so_travessas and not q.travessas_levam:
                continue
            z = float(np.dot(np.subtract([(u + v) / 2 for u, v in zip(b.inicio, b.fim)], q.pe), q.t))
            for t, _n, _m1, curva, mais, _fora in achados:
                if t.eixo != eixo or not t.x0 - 1e-6 <= z <= t.x1 + 1e-6:
                    continue
                v, h0, tudo = t.cortante(curva + mais) / c.lados, q.h[eixo], np.ones(len(self._estacoes[k][1]), dtype=bool)
                if papel == "Diagonal" or not q.so_travessas:          # a travessa entre duas diagonais leva o cortante inteiro: o comprimento dela é h0
                    somar(k, tudo, 0, v * b.comprimento / h0)
                    continue
                _i, iv, im = pt.no_plano(b, q.t, secao(b.perfil))
                somar(k, tudo, iv, v * q.painel / h0)
                somar(k, tudo, im, v * q.painel / 2)
        return saida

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
                curto = mono.compressao_sem_flambagem(s, aco) if s.forma in pf.DE_COSTAS else _exigir(_rd_fixas(s, aco, dobrado, CURTO, CURTO, CURTO)["C"])
                area, rd0 = area + s.area * aco.fy * 1e3, rd0 + curto.rd
                r1 = _exigir(_rd_fixas(s, aco, dobrado, round(p.lx, 4), round(p.ly, 4), round(p.destravado, 4), round(p.L, 4), round(p.lz, 4), p.travejamento)["C"])
                rd1 = min(rd1, r1.rd)
        except ba.NaoPrevisto as erro:
            return PerfilVerificado(**dados, motivo=str(erro))
        nomes = self._nomes_simples(ks[0])
        nomes = nomes + [n + self.soma for n in nomes]                   # a segunda metade só existe com a escada (D-3816)
        for t, n, m1, curva, mais, fora in achados:
            if n.max() <= 1e-3:
                continue
            plano = "" if len(q.h) == 1 else f" ({'largura' if t.eixo == 0 else 'profundidade'})"
            lam0 = math.sqrt(area / t.ncr)
            chi, i = ba.fator_chi(lam0), int(n.argmax())
            passos = (ba.Passo("KL", t.kl, "m"), ba.Passo("Ne sem a alma", t.ne, "kN", "EN 1993-1-1, 6.4.2"),
                      ba.Passo("Sv", t.sv, "kN", "EN 1993-1-1, 6.4"), ba.Passo("Ne", t.ncr, "kN", "5.3.6.4"), ba.Passo("λ0", lam0, "", "5.3.3.2"),
                      ba.Passo("χ", chi, "", "5.3.3.1"), ba.Passo("Rd dos banzos sem flambagem", rd0, "kN"))
            pior.por("Compressão do conjunto", n[i], chi * rd0, "kN", nomes[i], f"Flambagem no plano do treliçado{plano}", None, "5.3.6.4", passos,
                     math.inf if fora.any() else None)
            pior.por("Esbeltez", math.pi * math.sqrt(E * 1e3 * sum(secao(x.perfil).area for x in q.banzos) / t.ncr), 200.0, "", "—", "", None, "5.3.7")
            banzo = n / len(ks) + (m1 + curva + mais) / (q.h[t.eixo] * c.lados)
            i = int(banzo.argmax())
            passos = (ba.Passo("N", float(n[i]), "kN"), ba.Passo("M do pórtico", float(m1[i]), "kN·m"),
                      ba.Passo("M da curvatura inicial", float(curva[i]), "kN·m", "EN 1993-1-1, 6.4.1"),
                      ba.Passo("M da 2ª ordem do pilar", float(mais[i]), "kN·m", "EN 1993-1-1, 6.4.1"))
            pior.por("Banzo mais comprimido", banzo[i], rd1, "kN", nomes[i], "Com a curvatura inicial e a 2ª ordem do pilar", None, "5.3",
                     passos, math.inf if fora.any() else None)
        return PerfilVerificado(**dados, verificacoes=tuple(sorted(pior.values(), key=lambda v: (v.nome == "Esbeltez" and v.ok, -v.aproveitamento))))

    def _aco_do(self, perfil: str) -> Aco:
        familia = pf.perfil(perfil).familia
        a = buscar_aco(self._v(CRITERIO_DO_ACO[familia]))
        return aliviado(a) if familia in TUBOS and self._v("metalicas_tubo_fabricacao") == TUBO_ALIVIADO else a

    def _com(self, k: int, perfil: str) -> tuple[_Peca, Aco, float]:
        """(peça com o perfil pedido, aço dele, fator da descida pela inércia)."""
        p, fator = self.pecas[k], 1.0
        if perfil and perfil != p.perfil:
            antes, depois = secao(p.perfil), secao(perfil)
            fator = antes.ix / depois.ix if not getattr(p.elemento, "angulo", 0.0) or p.tipo == "Viga" else \
                max(antes.ix / depois.ix, antes.iy / depois.iy)
            if p.continua is not None:                       # a linha toda pela razão pior: o vão extremo pode não ter mudado
                de, para = (secao(self._extremo(q)) for q in (p, replace(p, perfil=perfil)))
                fator = max(fator, de.ix / para.ix, de.iy / para.iy if getattr(p.elemento, "angulo", 0.0) else 0.0)
            p = replace(p, perfil=perfil)
        return p, self._aco_do(p.perfil), fator

    @staticmethod
    def _extremo(p: _Peca) -> str:
        """MET.9k: o perfil dos vãos extremos da terça com transpasse."""
        return bm.pecas_da_linha(p.elemento, p.perfil)[0][2]

    def _telha_nas_tercas(self, edificio, telha: str) -> None:
        """D-3321: só na terça com a altura da seção virada para cima, onde a telha fica na mesa de cima."""
        com_luz = _tercas_com_luz(edificio) if telha != SEM_TELHA else set()
        for p in self.pecas if telha != SEM_TELHA else ():
            if p.tipo != "Terça":
                continue
            if self._juncoes.eixos[p.barras[0].id][2][2] <= 0.5:
                p.notas = ("A telha não conta como travamento: a seção está girada, e a mesa de cima não é a da telha.",)
            elif com_luz.intersection(b.origem[0].elemento_id for b in p.barras):
                p.notas = ("A telha não conta como travamento: há telha translúcida entre as de aço, e ela não segura a mesa.",)
            else:
                e = p.elemento
                p.telha = telha
                p.um_vao = bool(e.articulada_inicio and e.articulada_fim) and not p.livre and abs(p.L - e.comprimento) < 1e-3 and p.lx < p.L + 1e-3

    def _parafusos_das_tercas(self) -> te.Parafusos:
        v = self._v
        return te.Parafusos(dict(ptr.DIAMETROS).get(v("metalicas_terca_parafuso"), 0.0), v("metalicas_terca_parafuso_classe"),
                            round(v("metalicas_terca_parafusos_ponta")), round(v("metalicas_terca_parafusos_suporte")),
                            v("metalicas_terca_parafuso_borda") / 1000)

    def _terca_continua(self, k: int, p: _Peca, aco: Aco, fator: float, so_flecha: bool = False) -> tuple[dict, list[str]]:
        """MET.9g: {nome: verificação} da linha inteira e as notas dela."""
        t = te.montar(p.continua, secao(p.perfil), aco, self._parafusos_das_tercas(), p.telha != SEM_TELHA, p.telha == TELHA_COM_ANEXO_F,
                      secao(self._extremo(p)))
        ests, x, blocos = self._estacoes[k]
        pior, notas = (te.bc._Pior(), []) if so_flecha else te.verificar(t, p.continua, self._nomes_da(k), x, self._esforcos(k),
                                                                               self._alternam(k, self.ultimas, self._nomes_locais if k in self._acrescimo else (), self._com_sobrecarga))
        if k not in self._w:
            self._w[k] = [("Flecha", w)] if (w := self._deslocamentos(k, p, ests, (0.0, 0.0, -1.0))) is not None else []
        for _nome, w in self._w[k]:
            raras, casos = self._raras_da(k), list(self.resultados)
            esf = {c: b for c, b in zip(casos, blocos)}
            if k in self._acrescimo:
                esf.update(zip((c.id for c in self._local[0].casos), self._acrescimo[k]))
            esf.update(zip(*self._moveis.get(k, ((), ()))))
            desce, forcas = (np.stack([sum(f * d[n] for n, f in c.parcelas) for c in raras]) for d in (w, esf))
            for v in te.flechas(t, p.continua, [c.nome for c in raras], x, desce, forcas,
                                self._alternam(k, self.raras, self._raras_locais if k in self._acrescimo else (), np.flatnonzero(self._f_raras > 0.0)),
                                self._v("metalicas_flecha_cobertura"), fator).itens.values():
                pior(v)
        if self._v("metalicas_terca_parafuso") != SEM_PARAFUSO and self._v("metalicas_suporte_chapa") == SEM_PARAFUSO:
            notas = [*notas, "A chapa do suporte e a força lateral que ela recebe da terça inclinada não estão verificadas."]
        return pior.itens, notas

    def _alternam(self, k: int, combs, locais, com_sobrecarga) -> dict[int, float]:
        """`_sem_vento` das combinações da peça, com as repetidas com a carga concentrada: posição → fator da carga variável."""
        saida, antes = _sem_vento(combs), len(combs) + len(locais)
        dela = [saida.get(int(i)) for i in com_sobrecarga] * len(self._moveis.get(k, ((),))[0])
        return saida | {antes + i: f for i, f in enumerate(dela) if f}

    def _descidas_da_escada(self, k: int, p: _Peca, ests, para) -> list[np.ndarray]:
        """De cada escada marinheiro, caso em serviço × estação: m na direção `para` (D-3815)."""
        m = self.marinheiros
        if not m.em_servico or k not in self._da_escada:
            return []
        um = [replace(self.raras[0], parcelas=tuple((c.id, 1.0) for c in m._local.casos))]  # noqa: SLF001
        w = _descidas(p, m._local, m._resultados, um, ests, para)  # noqa: SLF001
        return [q.casos @ np.stack([w[c.id] for c in m._local.casos]) for q in m.em_servico] if w is not None else []  # noqa: SLF001

    def _andam_com_a_escada(self, k: int, ests) -> list[np.ndarray]:
        """De cada escada marinheiro, caso em serviço × estação × (x, y, z) globais, m, nas `ests` da peça `k`."""
        if k not in self._andam:
            self._andam[k] = self._andar(ests)
        return self._andam[k]

    def _andar(self, ests) -> list[np.ndarray]:
        m = self.marinheiros
        local, rs = m._local, m._resultados  # noqa: SLF001
        um = np.array([[np.array(cm.deslocamento_na_estacao(local, r := rs[c.id], e, com_momento=True)) @ np.array(r.eixos[e.barra], float) for e in ests] for c in local.casos])
        return [np.tensordot(q.casos, um, axes=(1, 0)) for q in m.em_servico]

    def _movimento(self, k: int, p: _Peca, pior: _Pior) -> None:
        """D-3815: o quanto a face em que a escada marinheiro se prende anda com quem sobe, contra o limite da flecha da peça."""
        limite = self._v("metalicas_flecha_cobertura" if p.tipo in (*COBERTURA, "Pilar") else "metalicas_flecha_viga")
        for escada in self.marinheiros.movimentos(self, k, p) if self.marinheiros.em_servico and p.elemento.id in self.marinheiros.elementos else ():
            for x, u, vao, nomes in escada:
                i = int(u.argmax())
                if u[i] < 1e-7:                                  # no próprio apoio
                    continue
                modo = f"vão/{vao / u[i]:.0f}, limite vão/{limite:.0f}" if u[i] < vao / 10 else f"grande demais para a conta linear, limite vão/{limite:.0f}"
                pior.por(MOVIMENTO, u[i] * 1e3, vao / limite * 1e3, "mm", nomes[i], modo, x, "Tabela B.1")

    def _por_flecha(self, k: int, p: _Peca, fator: float, pior: _Pior) -> None:
        if secao(p.perfil).forma != "L":
            self._movimento(k, p, pior)
        if p.tipo in ("Pilar", *SEM_TRAVAR, *ALMA, bm.CORRENTE, bm.MAO) or not self.raras or secao(p.perfil).forma == "L":
            return
        x = self._estacoes[k][1]
        limite, c = self._limite_da_flecha(p), self._contraflecha(p)
        for nome, w in self._descidas_da(k, p):
            contra = (c, self._tipos) if c and nome == "Flecha" else None
            _flecha(p, w, self._raras_da(k), x, limite, pior, fator, nome, self._w_da_escada.get((k, nome), ()), contra)

    @staticmethod
    def _contraflecha(p: _Peca) -> float:
        """AS.9l: a da viga ou da barra que trabalha como viga, sem balanço."""
        return 0.0 if p.livre or p.tipo not in bm.COM_CONTRAFLECHA else p.elemento.contraflecha

    def _sugerida(self, k: int, p: _Peca, fator: float) -> tuple[float, float]:
        """(D-4121: a sugerida, na viga sem a laje só quando a flecha não atende sem ela; a flecha das permanentes), em m."""
        if p.livre or p.tipo not in bm.COM_CONTRAFLECHA or not self.raras or secao(p.perfil).forma == "L":
            return 0.0, 0.0
        x, limite = self._estacoes[k][1], p.L / self._limite_da_flecha(p)
        w = next((w for nome, w in self._descidas_da(k, p) if nome == "Flecha"), None)
        if w is None:
            return 0.0, 0.0
        flechas = [tuple(_da_reta(p, w, c.parcelas, x, so) * fator for so in (None, self._tipos)) for c in self._raras_da(k)]
        permanente = max(float(q.max()) for _w, q in flechas)
        return vmi.contraflecha_sugerida(p.L, 0.0, permanente, lambda c: vmi.atendem(flechas, c, x, p.L, limite)), permanente

    def _de_lado(self, k: int, p: _Peca, notas: list[str]) -> dict[str, Verificacao]:
        """D-4045: a flecha de lado e o movimento no alto da borda do vão, com a força horizontal em serviço. O que fazer, se não passa, vai a `notas`."""
        pior = _Pior()
        if self.na_borda and p.tipo not in ("Pilar", *SEM_TRAVAR, *ALMA, bm.CORRENTE, bm.MAO) and secao(p.perfil).forma != "L":
            for q in self.na_borda.em_servico(k, p, self._limite_da_flecha(p)):
                pior.por(*q)
        if NO_ALTO in pior and not pior[NO_ALTO].ok and not {NO_PISO, NA_COBERTURA} & set(notas):
            notas.append(SE_MOVE)
        return pior

    def _limite_da_flecha(self, p: _Peca) -> float:
        return self._v("metalicas_flecha_cobertura" if p.tipo in COBERTURA else "metalicas_flecha_viga")

    def _descidas_da(self, k: int, p: _Peca) -> list[tuple[str, dict]]:
        """Nas estações da peça e, depois delas, nas dos apoios dos vãos que passam por ela."""
        ests = [*self._estacoes[k][0], *(e for v in p.vaos for e in (v.inicio, v.fim) if e)]
        if k not in self._w:
            self._w[k] = [(nome, w) for nome, para in self._direcoes(p) if (w := self._deslocamentos(k, p, ests, para)) is not None]
            self._w_da_escada.update({(k, nome): self._descidas_da_escada(k, p, [*ests, *(e for lado in p.linha for e in lado.estacoes)], para) for nome, para in self._direcoes(p)})
        return self._w[k]

    # --- viga mista (AS.9g) ---------------------------------------------------------------------------------------
    def _mista(self, k: int, p: _Peca, aco: Aco) -> tuple[object, str]:
        """(o vão com a laje, "") ou (None, por que a peça com pinos se verifica só com o perfil)."""
        da_peca = self._sob_laje.get((p.elemento.id, p.barras[0].origem[0].ocorrencia))
        if not da_peca:
            return None, ""
        onde = [self._no_eixo(p, da_peca[0], no) for no in (p.barras[0].no_i, p.barras[-1].no_j)]
        presas = self._presas(k)
        vao = mistas.do_vao(da_peca, min(onde), max(onde), vmc.regiao_positiva(presas or (False, False)))
        if vao.laje is None:
            return None, vao.motivo
        if onde[0] > onde[1]:
            vao = replace(vao, linhas=tuple(sorted(p.L - x for x in vao.linhas)), obra=_ao_contrario(vao.obra, p.L))
        s, esf = secao(p.perfil), self._esforcos(k)
        if pf.perfil(p.perfil).familia in pf.DOBRADOS:
            return None, "o perfil é dobrado"
        if not vao.escorada and self._sob_concreto(p):
            return None, "há laje de concreto apoiada na viga, e o peso dela na concretagem não se separa"
        if porque := vmi.fora(s, aco, vao.laje):
            return None, porque
        if p.elemento.id in self.marinheiros.elementos:                           # AS.10g: a flecha com quem sobe é a do perfil sozinho
            return None, "a escada marinheiro se prende na viga"
        if self._juncoes.eixos[p.barras[0].id][2][2] < 0.99:
            return None, "a alma do perfil não está de pé"
        if presas is None:
            return None, "a viga tem ponta em balanço ou não tem momento positivo"
        if np.maximum(-esf[..., 4], 0.0)[:, [0, -1]].max() > MOMENTO_NA_PONTA * np.maximum(-esf[..., 4], 0.0).max():      # D-4127
            return None, "o momento muda de sinal numa ponta, com o vento ou outra força horizontal"
        if any(presas) and self._apoio_que_cede(k):
            return None, "a viga é contínua e a linha dela se apoia em outra viga, que cede"
        if np.abs(esf[..., 0]).max() > AXIAL_DE_VIGA * s.area * aco.fy / ba.GAMA_A1 * 1e3:
            return None, "a viga tem força axial"
        if vao.escorada:                                                          # AS.9l: nada chega no perfil sozinho
            return vao, ""
        try:
            return replace(vao, obra=(*vao.obra, *self._chegadas(k))), ""
        except _NaoSeSepara as erro:
            return None, str(erro)

    def _presas(self, k: int) -> tuple[bool, bool] | None:
        """AS.9l3: se cada ponta da viga tem momento, por ser contínua ou rígida; nada com balanço ou sem momento positivo."""
        m = self._esforcos(k)[..., 4]
        positivo = np.maximum(-m, 0.0).max()
        if self.pecas[k].livre or positivo < 1e-3:
            return None
        return tuple(bool(np.abs(m[:, i]).max() > MOMENTO_NA_PONTA * positivo) for i in (0, -1))

    def _apoio_que_cede(self, k: int) -> bool:
        """D-4127: se a peça, ou uma que segue rígida na linha dela, tem ponta fora de pilar e de apoio do modelo."""
        donas, vistas, fila = self._donas(), set(), [k]
        while fila:
            p = self.pecas[j := fila.pop()]
            vistas.add(j)
            for no, presa, b in zip((p.barras[0].no_i, p.barras[-1].no_j), self._presas(j) or (True, True), (p.barras[0], p.barras[-1])):
                if not self._juncoes._apoio_da_viga(no, p.elemento.id):                              # noqa: SLF001
                    if p.livre:                                                                   # o balanço não depende da rigidez
                        continue
                    return True
                if presa:
                    seguem = (donas.get(o.id) for o in self._juncoes.chegam[self._juncoes.raiz(no)]
                              if abs(float(np.dot(self._juncoes.direcao(o), self._juncoes.direcao(b)))) > 0.7)
                    fila += [i for i in seguem if i is not None and i not in vistas]
        return False

    def _donas(self) -> dict[str, int]:
        self._peca_da_barra = self._peca_da_barra or {b.id: j for j, q in enumerate(self.pecas) for b in q.barras}
        return self._peca_da_barra

    def _biapoiada(self, k: int) -> bool:
        return self._presas(k) == (False, False)

    def _chegadas(self, k: int, acima: tuple[int, ...] = ()) -> tuple:
        """AS.9h: as reações, na concretagem, das vigas que chegam no vão da peça `k`, com o peso do perfil de agora de cada uma."""
        if k in self._de_obra:
            return self._de_obra[k]
        p, saida, donas = self.pecas[k], [], self._donas()
        for x, b in zip(p.x[1:], p.barras[1:]):
            # a que chega quase no sentido da viga carrega, mas não segura a mesa de lado
            trava = self._juncoes.trava(b.no_i, {p.elemento.id}, self._juncoes.eixos[b.id][1])
            for j in dict.fromkeys(donas.get(o.id) for o in self._juncoes.outras(b.no_i, p.elemento.id)):
                saida.append(self._reacao_de_obra(j, x, b.no_i, (*acima, k), trava))
        self._de_obra[k] = tuple(saida)
        return self._de_obra[k]

    def _reacao_de_obra(self, j: int | None, x: float, no: str, acima: tuple[int, ...], trava: bool):
        """O que a peça `j` descarrega no nó na concretagem, como viga biapoiada: o peso dela, a laje e as vigas que chegam nela."""
        q = self.pecas[j] if j is not None else None
        nome = q.rotulo if q is not None else "outra peça"
        pontas = [self._juncoes.raiz(n) for n in (q.barras[0].no_i, q.barras[-1].no_j)] if q is not None else []
        raiz = self._juncoes.raiz(no)
        if q is None or j in acima or q.motivo or q.tipo not in DE_PISO or raiz not in pontas or abs(self._juncoes.direcao(q.barras[0])[2]) > 0.01:
            raise _NaoSeSepara(f"a viga recebe {nome} no vão, e a parte dela na concretagem não se separa")
        if not self._biapoiada(j):
            raise _NaoSeSepara(f"{nome} chega no vão sem estar articulada nas duas pontas, e a parte dela na concretagem não se separa")
        da_peca = self._sob_laje.get((q.elemento.id, q.barras[0].origem[0].ocorrencia), [])
        laje = ()
        if self._sob_concreto(q):
            raise _NaoSeSepara(f"há laje de concreto apoiada em {nome}, que chega no vão, e o peso dela na concretagem não se separa")
        if da_peca:
            onde = [self._no_eixo(q, da_peca[0], n) for n in (q.barras[0].no_i, q.barras[-1].no_j)]
            laje = mistas.da_obra(da_peca, min(onde), max(onde))
            laje = _ao_contrario(laje, q.L) if onde[0] > onde[1] else laje
        soma = [0.0, 0.0, 0.0]
        for c in (*laje, vmi.Obra(0.0, q.L, PESO_DO_ACO * secao(q.perfil).area, 0.0, 0.0), *self._chegadas(j, acima)):
            meio = (c.x0 + c.x1) / 2 / q.L
            parte = (c.x1 - c.x0) * (1 - meio if pontas[0] == raiz else meio)
            soma = [a + parte * v for a, v in zip(soma, (c.aco, c.concreto, c.sobrecarga))]
        return vmi.Chegada.em(x, *soma, trava)

    def _sob_concreto(self, p: _Peca) -> bool:
        return mistas.laje_de_concreto(self.edificio, p.elemento, [self._juncoes.xyz[n] for n in (p.barras[0].no_i, p.barras[-1].no_j)])

    def _no_eixo(self, p: _Peca, t, no: str) -> float:
        """A abscissa do nó no eixo do elemento, pelo trecho reto sob a laje."""
        _peca, eixo = p.elemento, (p.elemento.pontos if hasattr(p.elemento, "pontos") else [p.elemento.inicio[:2], p.elemento.fim[:2]])
        q, soma, melhor = np.array(self._juncoes.xyz[no][:2]), 0.0, (math.inf, 0.0)
        for a, b in zip(eixo, eixo[1:]):
            a, b = np.array(a), np.array(b)
            L = float(np.linalg.norm(b - a))
            if L > 0:
                s = min(max(float((q - a) @ (b - a)) / L, 0.0), L)
                melhor = min(melhor, (float(np.linalg.norm(a + (b - a) * s / L - q)), soma + s))
            soma += L
        return melhor[1]

    def _verificar_mista(self, k: int, p: _Peca, aco: Aco, vao, fator: float) -> tuple[dict[str, Verificacao], list[str], dict, float]:
        s, x = secao(p.perfil), self._estacoes[k][1]
        obra = [*vao.obra, vmi.Obra(0.0, p.L, PESO_DO_ACO * s.area, 0.0, 0.0)]
        ao_longo = vao.laje.ao_longo
        # a chapa ao longo da viga não a prende de lado como a que a atravessa: só as vigas que chegam (D-3802)
        travas = [(q.x0 + q.x1) / 2 for q in vao.obra if isinstance(q, vmi.Chegada) and q.trava] if ao_longo else None
        w = {c: v[:len(x)] for c, v in next((w for nome, w in self._descidas_da(k, p) if nome == "Flecha"), {}).items()}
        blocos = {**dict(zip(self.resultados, self._estacoes[k][2])), **dict(zip(*self._moveis.get(k, ((), ()))))}
        raras, das_raras = [], self._raras_da(k)
        for c in das_raras:
            partes = []
            for fixa in (True, False):
                deles = [(n, f) for n, f in c.parcelas if (self._tipos.get(n) == cb.PERMANENTE) == fixa]
                desce = sum((f * w[n] for n, f in deles if n in w), np.zeros(len(x)))
                partes += [sum((-f * blocos[n][:, 4] for n, f in deles), np.zeros(len(x))),
                           (desce - (desce[0] + (desce[-1] - desce[0]) * x / p.L)) * fator]
            raras.append(vmi.Rara(partes[0], partes[2], partes[1], partes[3]))
        presas = self._presas(k)
        conta, continua = (vmc.verificar, dict(presas=presas, trechos=p.trechos)) if any(presas) else (vmi.verificar, {})
        com = lambda aberturas: conta(s, aco, vao.laje, p.L, vao.linhas, obra, x, self._nomes_da(k), -self._esforcos(k)[..., 4], [c.nome for c in das_raras], raras,  # noqa: E731
                                      self._psi2, self._limite_da_flecha(p), travas=travas, escorada=vao.escorada, contraflecha=self._contraflecha(p), aberturas=aberturas, **continua)
        r = com(p.aberturas)
        if p.aberturas and [v.resistente for v in r.verificacoes] != [v.resistente for v in com(()).verificacoes]:        # D-4404: a flambagem lateral na concretagem
            r.notas = [*r.notas, aa.NOTA_DO_J]
        texto = f"{r.costura / 100:.2f}".replace(".", ",")
        n = len(vao.linhas) * vao.laje.linha
        borda = []
        if vao.borda < mistas.LACO:                                               # L.1.3.7: metade da força dos pinos
            laco = f"{0.5 * vmi.por_linha(vao.laje) / vmi.FSD * 10 / vao.laje.passo:.2f}".replace(".", ",")
            borda = [f"Borda da laje a menos de 30 cm dos pinos: armadura em laço de {laco} cm²/m (CA-50) em volta deles, 2,5 cm ou mais abaixo do topo do "
                     "pino (L.1.3.7)."]
        return {v.nome: v for v in r.verificacoes}, [*borda,
            f"Viga mista com a laje de {vao.macro}: {n} pinos no vão, {'escorada até a cura' if vao.escorada else 'sem escora'}. Armadura de costura de {texto} cm²/m (CA-50) atravessando a viga em cima "
            "da fôrma (L.1.3.4 e L.1.3.6).",
            *(["Escoras encostadas, sem folga, até o concreto chegar a 75 % do fck (L.1.1.2 g); o piso de baixo tem de aguentar a carga delas."]
              if vao.escorada else ["Nervuras ao longo da viga: na concretagem ela só conta com as vigas que chegam para não flambar de lado."] if ao_longo else []),
            f"Prenda a fôrma à mesa a cada 45 cm ou menos ({'L.2.6.3 b' if ao_longo else 'L.2.6.2 b'}). A vibração do piso (Anexo I) sai na janela «Laje de steel deck», com o uso do piso escolhido.", *r.notas], dict(costura=r.costura, escorada=vao.escorada, sugerida=r.sugerida), r.permanente

    def _barras_nos_apoios(self, k: int, p: _Peca, aco: Aco, vao) -> tuple[np.ndarray | None, np.ndarray | float, list[str]]:
        """AS.9l5: (o momento negativo resistente com as barras da laje sobre os pilares, quanto o momento do apoio cresce com
        elas em cada estação, as notas)."""
        presas = self._presas(k)
        if not any(presas):
            return None, 1.0, []
        s, x = secao(p.perfil), self._estacoes[k][1]
        m, total, cresce, notas = -self._esforcos(k)[..., 4], None, np.ones(len(x)), []
        distribuida = not any(isinstance(q, vmi.Chegada) for q in vao.obra) and not vao.escorada
        for ponta, alcance, b in self._barras_da_peca(k, p):
            if not presas[ponta]:
                continue
            texto = f"{b.barra.quantos} ø{b.barra.phi:g} ao longo da viga, em {b.barra.t1 - b.barra.t0:.2f} m de laje".replace(".", ",")
            lado = f"x = {0.0 if ponta == 0 else p.L:.2f} m".replace(".", ",")
            if len(b.pontas) == 2:
                mais = bv.acrescimo(s, b.area, vao.laje.altura - b.topo)
                cresce[x <= p.L / 2 if ponta == 0 else x >= p.L / 2] = mais
                texto += f"; o momento do apoio conta {100 * (mais - 1):.0f} % a mais, que elas puxam para ele" if mais >= 1.005 else ""
            porque, resiste, r = bv.porque_nao(s, aco, b), None, None
            if not porque:
                pinos = bv.forca_dos_pinos(vao.laje, vao.linhas, x, m, p.L, ponta, alcance, b.barra.phi)
                resiste, r = bv.no_apoio(s, aco, vao.laje, x, m, p.L, ponta, b, distribuida, pinos, self._pinos_do_outro_lado(k, p, ponta, b))
                porque = "" if r is not None else ("os pinos dos dois lados do pilar, até onde as barras se ancoram, não dão a força delas, a alma é esbelta ou a mesa de baixo "
                                                   "flamba de lado (L.2.4 e L.2.5)")
            if porque:
                notas.append(f"Barras no apoio em {lado}: {texto}, só para a fissura. Não contam na resistência: {porque}.")
                continue
            total = resiste if total is None else np.maximum(total, resiste)
            notas.append(f"Barras no apoio em {lado}: {texto}, contadas na resistência: {f'{r.forca:.0f}'} kN e MRd = {f'{r.mrd:.1f}'.replace('.', ',')} kN·m (L.2.4). A ligação ao pilar "
                         "não conta com elas.")
        return total, cresce, notas

    def _barras_da_peca(self, k: int, p: _Peca) -> list[tuple]:
        """[(a ponta 0 ou −1 da peça, o que as barras andam no vão dela, as barras)]."""
        if self._das_barras is None:
            self._das_barras = bv.por_ponta(self.edificio, self._gama)
        chave = p.elemento.id, p.barras[0].origem[0].ocorrencia
        if not (dela := self._das_barras.get(chave)):
            return []
        saida = []
        onde = [self._no_eixo(p, self._sob_laje[chave][0], no) for no in (p.barras[0].no_i, p.barras[-1].no_j)]
        for ponta, aqui, outra in ((0, *onde), (-1, *reversed(onde))):
            achada = next((q for q in dela if abs(q[0].x - aqui) < bv.APOIO and (q[0].outra - aqui) * (outra - aqui) > 0), None)
            if achada is not None:
                saida.append((ponta, *achada[1:]))
        return saida

    def _pinos_do_outro_lado(self, k: int, p: _Peca, ponta: int, b) -> np.ndarray:
        """kN que os pinos do vão vizinho passam às mesmas barras, por combinação de `k`; zero se ele não trabalha com a laje."""
        nomes = self._nomes_da(k)
        donos = {(q.id, q.ocorrencia) for q, _a in b.pontas}
        for j, q in enumerate(self.pecas):
            if j == k or not q.barras or q.motivo or q.continua is not None or (q.elemento.id, q.barras[0].origem[0].ocorrencia) not in donos:
                continue
            for dela, alcance, outra in self._barras_da_peca(j, q):
                if outra is not b:
                    continue
                _q, aco, _f = self._com(j, "")
                try:
                    vao, _porque = self._mista(j, q, aco)
                except ba.NaoPrevisto:
                    vao = None
                if vao is None:
                    return np.zeros(len(nomes))
                kn = bv.forca_dos_pinos(vao.laje, vao.linhas, self._estacoes[j][1], -self._esforcos(j)[..., 4], q.L, dela, alcance, b.barra.phi)[:, dela]
                por: dict[str, float] = {}
                for nome, v in zip(self._nomes_da(j), kn):
                    por[nome] = min(v, por.get(nome, math.inf))
                return np.array([por.get(nome, min(kn)) for nome in nomes])
        return np.zeros(len(nomes))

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
        if w is not None and k in self._moveis:
            casos = self._moveis[k][0]
            for n in casos:
                if n not in self._resolvidos_moveis:
                    self._resolvidos_moveis[n] = self._resolver_movel(self._movel, n)
            w.update(_descidas(p, self._movel, self._resolvidos_moveis, [replace(self.raras[0], parcelas=tuple((n, 1.0) for n in casos))], ests, para))
        return w

    def _esforcos(self, k: int) -> np.ndarray:
        """Combinação × estação × (N, Vy, Vz, T, My, Mz), na ordem de `_nomes_da`, com a força horizontal na borda dos vãos."""
        esf = self._sem_a_borda(k)
        return self.na_borda.somar(k, esf) if self.na_borda else esf

    def esforcos_nas_ligacoes(self, k: int) -> tuple[np.ndarray, list[str]]:
        """Os mesmos e os nomes das combinações, com a torção da conta da peça: a do empenamento (D-4166), a da quebra em planta e a da força na borda dos vãos, esta nos dois sentidos, como a normal dela (D-4047)."""
        return self._nas_ligacoes(k, self.pecas[k])

    def _nas_ligacoes(self, k: int, p: _Peca) -> tuple[np.ndarray, list[str]]:
        esf, nomes = self._sem_a_borda(k), list(self._nomes_da(k))
        so_portico = self._em_todas(k, self._do_portico(k))
        da_escada, da_quebra = esf - so_portico, None
        if p.tipo == "Viga" and not p.motivo and not self._com_laje(k, p):
            try:
                da_quebra = self._da_quebra(k, p)
            except ba.NaoPrevisto:                               # a peça já sai como não verificada, com o motivo
                pass
        if da_quebra is not None:
            solta, partes, como = np.abs(esf[..., 4]).max(axis=0) < SEM_MOMENTO, [], []                 # a ponta articulada continua sem momento
            for t, para in zip(da_quebra[2][0], ("menor", "maior")):
                for mx, de in zip(da_quebra[2][1], ("menor", "maior")):
                    x = esf.copy()
                    x[..., 3], x[..., 4] = self._em_todas(k, t) + da_escada[..., 3], np.where(solta, esf[..., 4], self._em_todas(k, -mx) + da_escada[..., 4])
                    partes.append(x)
                    como.append(f"quebra com a {para} torção e o {de} momento")
            esf, nomes = np.concatenate(partes), [f"{n}, {c}" for c in como for n in nomes]
        elif not p.motivo and not self._com_quebra(k) and (da_peca := self.torcao(k, p.perfil)) is not None:
            t = so_portico[..., 3]
            esf = esf.copy()
            esf[..., 3] = np.copysign(np.maximum(np.abs(t), self._em_todas(k, da_peca[3])), t) + da_escada[..., 3]
        return self.na_borda.nas_ligacoes(k, esf, nomes, p) if self.na_borda else (esf, nomes)

    def _com_quebra(self, k: int) -> bool:
        try:
            return self._quebrada(k) is not None
        except ba.NaoPrevisto:                                   # volta sobre si mesma
            return True

    def _em_todas(self, k: int, valores: np.ndarray) -> np.ndarray:
        """O das combinações do pórtico repetido nas em que a escada ou o guarda-corpo se soma a elas, na ordem de `_nomes_da`."""
        return np.concatenate([valores] * 3) if k in self._da_escada else valores

    def _com_laje(self, k: int, p: _Peca) -> bool:
        """Se a peça se verifica como viga mista: a laje com pinos segura o giro."""
        return bool(p.continua is None and self._sob_laje and self._mista(k, p, self._com(k, p.perfil)[1])[0] is not None)

    def _sem_conta_da_borda(self, k: int, p: _Peca) -> np.ndarray:
        """Os esforços para o aviso da torção fora da conta: a da força na borda do vão tem a dela na peça que a recebe (D-4044)."""
        return self._sem_a_borda(k) if self.na_borda and self.na_borda.na_peca(p.elemento.id) else self._esforcos(k)

    def _sem_a_borda(self, k: int) -> np.ndarray:
        esf = self._do_portico(k)
        return np.concatenate([esf, somar(esf, *self._da_escada[k])]) if k in self._da_escada else esf

    def _do_portico(self, k: int) -> np.ndarray:
        """Com as diagonais em X só à tração, sem quem sobe nas escadas marinheiro."""
        esf = self._lineares(k)
        if k in self._x:
            some = self._compressao_que_some(k)
            frouxa = (some > 0.0) & (esf[..., 0].mean(axis=1) <= -some + 1e-9)
            esf[..., 0] = np.where(frouxa[:, None], 0.0, np.maximum(esf[..., 0] + some[:, None], 0.0))
        elif k in self._flexiveis:                               # esticado ou frouxo; o que resta de compressão é do peso próprio dele
            esf[..., 0] = np.where(esf[..., 0].mean(axis=1, keepdims=True) > -SEM_COMPRESSAO, np.maximum(esf[..., 0], 0.0), esf[..., 0])
        for dentro, diagonal, razao in self._borda.get(k, ()):
            some = self._compressao_que_some(diagonal)
            n = len(self._nomes)                                 # as da sucção local ficam entre as do edifício e as da carga concentrada
            some = np.concatenate([some[:n], some[self._repetidas] if k in self._acrescimo else some[:0], some[n:] if k in self._moveis else some[:0]])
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
        com = [esf]
        if k in self._acrescimo:
            com.append(esf[self._repetidas] + np.tensordot(self._fatores_locais, self._acrescimo[k], axes=(1, 0)))
        if k in self._moveis:
            f = self._f_ultimas[self._com_sobrecarga, None, None]
            com += [esf[self._com_sobrecarga] + f * caso for caso in self._moveis[k][1]]
        return np.concatenate(com) if len(com) > 1 else esf

    def esforcos_com_succao(self, k: int) -> np.ndarray:
        """Os esforços da peça nas combinações de `nomes_com_succao`, as mesmas e na mesma ordem em todas as peças."""
        esf = self._do_portico(k)[:self._sem_a_carga(k)]
        if k not in self._acrescimo and len(self._repetidas) and self._em_local[k] is not None:
            esf = np.concatenate([esf, esf[self._repetidas] + np.tensordot(self._fatores_locais, self._em_local[k], axes=(1, 0))])
        if self._da_escada:
            esf = np.concatenate([esf, somar(esf, *self._da_escada[k])]) if k in self._da_escada else np.concatenate([esf] * 3)
        return self.na_borda.somar(k, esf) if self.na_borda else esf

    @property
    def nomes_com_succao(self) -> list[str]:
        """As combinações, depois as da sucção local e, com escada marinheiro ou guarda-corpo, as duas de novo com a força deles nos dois sentidos."""
        nomes = [*self._nomes, *self._nomes_locais]
        return nomes + [n + self.soma for n in nomes] * 2 if self._da_escada else nomes

    def quais_da_succao(self, k: int) -> np.ndarray:
        """Onde estão, em `nomes_com_succao`, as combinações de `_nomes_da(k)`. A com a carga concentrada do piso fica com a mesma sem ela, que não anda na cobertura (D-4123)."""
        inteiro = len(self._nomes) + len(self._nomes_locais)
        dela = np.concatenate([np.arange(self._sem_a_carga(k)), *[self._com_sobrecarga] * len(self._moveis.get(k, ((),))[0])]).astype(int)
        return np.concatenate([q * inteiro + dela for q in range(3 if k in self._da_escada else 1)])

    def _sem_a_carga(self, k: int) -> int:
        """Quantas combinações da peça vêm antes das com a carga concentrada: as do edifício e as da sucção local."""
        return len(self._nomes) + (len(self._nomes_locais) if k in self._acrescimo else 0)

    def _compressao_que_some(self, k: int) -> np.ndarray:
        """Por combinação, a compressão média da diagonal mais comprimida do X de `k`."""
        n = np.minimum(*(self._lineares(i)[..., 0].mean(axis=1) for i in (k, self._x[k])))
        return np.maximum(-n, 0.0)

    def nao_passa(self, k: int, perfil: str, limite: float) -> bool:
        """MET.21b: descarte rápido, sem a flambagem da seção: a flecha ou, no perfil dobrado, o momento com o escoamento da seção bruta,
        que é o teto da resistência. Falso não quer dizer que passa."""
        p, aco, fator = self._com(k, perfil)
        pior = _Pior()
        if p.continua is None and self._sob_laje and self._mista(k, p, aco)[0] is not None:
            return False                                                          # a viga mista se verifica inteira
        if p.continua is not None:
            try:
                pior.update(self._terca_continua(k, p, aco, fator, so_flecha=True)[0] if not p.motivo else {})
            except ba.NaoPrevisto:
                return True
        else:
            self._por_flecha(k, p, fator, pior)
        if any(q.aproveitamento > limite + 1e-6 for q in pior.values()):
            return True
        if pf.perfil(perfil).familia not in pf.DOBRADOS:
            return False
        esf = np.abs(self._esforcos(k))
        partes = [(secao(perfil), esf)]
        if p.continua is not None:
            x, pecas = self._estacoes[k][1], bm.pecas_da_linha(p.elemento, perfil)
            fins, inicios = [0.0, *(b for _a, b, _n in pecas[:-1])], [*(a for a, _b, _n in pecas[1:]), p.L]      # onde cada perfil trabalha sozinho
            partes = [(secao(n), esf[:, (x >= a - 1e-6) & (x <= b + 1e-6)]) for a, b, (_i, _j, n) in zip(fins, inicios, pecas)]
        teto = aco.fy / do.GAMA * 1e3
        return any(max(e[..., 4].max(initial=0.0) / (s.wx * teto), e[..., 5].max(initial=0.0) / (s.wy * teto)) > limite + 1e-6 for s, e in partes)

    def _flete(self, k: int) -> bool:
        """D-4125: se a peça leva à flexão mais do que o peso próprio. Vale a carga de qualquer origem posta de través entre as pontas da barra e, nos
        nós por onde ela segue, o momento acima do que o peso próprio dá. No banzo, o nó com barra da alma é nó de treliça e fica fora."""
        p, snap, ident = self.pecas[k], self.snap, self.pecas[k].elemento.id
        if k in self._acrescimo or k in self._da_escada and max(np.abs(x[:, 4:]).max() for x in self._da_escada[k]) > 1e-3:
            return True                                          # a escada marinheiro e o guarda-corpo somam a força deles por fora do pórtico
        minhas, eixo = {b.id: b for b in p.barras}, np.asarray(self._juncoes.direcao(p.barras[0]))

        def segue(no: str) -> bool:
            return sum(b.origem[0].elemento_id == ident for b in self._juncoes.chegam[self._juncoes.raiz(no)]) > 1

        def de_traves(f) -> bool:
            f = np.asarray(f, dtype=float)
            return float(np.linalg.norm(f - np.dot(f, eixo) * eixo)) > 1e-6
        if any(c.barra_id in minhas and de_traves(c.q) and (c.origem[0].elemento_id, c.origem[0].motivo) != (ident, "peso_proprio")
               for c in snap.cargas):
            return True
        for c in snap.cargas_concentradas:
            b = minhas.get(c.barra_id)
            if b is None:
                continue
            na_ponta = c.posicao < 1e-3 and not segue(b.no_i) or c.posicao > cm._comprimento(snap, b) - 1e-3 and not segue(b.no_j)  # noqa: SLF001
            if any(abs(m) > 1e-6 for m in c.momento) or de_traves(c.forca) and not na_ponta:
                return True
        nos = [p.barras[0].no_i, *(b.no_j for b in p.barras)]
        da_alma = [q for q, no in enumerate(nos) if p.tipo in BANZOS and any(self._juncoes.funcao(o) in ALMA for o in self._juncoes.outras(no, ident))]
        if not any(segue(no) and q not in da_alma for q, no in enumerate(nos)):
            return False
        cortes = [0.0, *(p.x[q] for q in da_alma), p.L]
        vao = max(b - a for a, b in zip(cortes, cortes[1:])) if da_alma else max(q.L for q in self.pecas if q.elemento.id == ident)
        esf = self._esforcos(k)
        do_peso = peso_por_metro(p.perfil) * vao ** 2 / 8
        return float(np.hypot(esf[..., 4], esf[..., 5]).max()) > max(1.5 * do_peso, 1e-3)       # 1,5: acima do coeficiente do peso próprio

    @cached_property
    def tipicos(self):
        """MET.39b: o edifício com as chapas de nó e os esticadores que a prancha detalha."""
        from estructo.aco import fabricacao as fb
        return fb.nos_da_fabricacao(self._edificio, self._projeto.criterios)

    def peca(self, k: int, perfil: str = "") -> PerfilVerificado:
        """A peça com o perfil dela ou com outro, sob os mesmos esforços; a flecha acompanha a inércia."""
        self.checar()
        p, aco, fator = self._com(k, perfil)
        dados = dict(elemento_id=p.elemento.id, nome=p.rotulo, local=self._locais.get(p.elemento.id, ""), tipo=p.tipo, perfil=p.perfil,
                     aco=aco.nome, comprimento=p.L, flambagem=(p.lx, p.ly), destravado=p.destravado,
                     barras=tuple(b.id for b in p.barras), lances=p.lances, torcao=p.lz or max(p.lx, p.ly), mesas=p.lb_das_mesas,
                     automatico=p.automatico, digitados=p.digitados)
        if p.motivo:
            return PerfilVerificado(**dados, motivo=p.motivo)
        try:
            if pf.perfil(p.perfil).forma == "L" and self._flete(k):
                raise ba.NaoPrevisto(SEM_FLEXAO_DE_L)
            if p.continua is not None:
                if p.aberturas:
                    raise ba.NaoPrevisto("a abertura na alma da terça com transpasse não tem conta (D-4404)")
                if p.digitados:
                    raise ba.NaoPrevisto("os comprimentos digitados não entram na conta da terça com transpasse: volte-os ao automático (D-4311)")
                if k in self._da_escada:             # o Cb da linha sai do diagrama, que a envoltória da escada não tem (D-3810)
                    raise ba.NaoPrevisto("apoia guarda-corpo ou escada marinheiro, que a verificação da terça contínua não confere")
                pior, notas = self._terca_continua(k, p, aco, fator)
                calha, da_telha = self._da_calha(k, p, aco)
                if calha is not None:
                    pior = {**pior, **self._torcao_na_continua(k, p, aco, calha)}
                    notas = [*notas, *_se_torce(pior, calha, p.tipo), *([tg.nota(calha.giro)] if tg.NOME in pior else [])]
                notas = [*notas, *da_telha]
                if texto := torcao_ignorada.aviso(p.perfil, aco, self._nomes_da(k), self._sem_conta_da_borda(k, p), pior.values(), continua=True):
                    notas = [*notas, texto]
                pior = {**pior, **self._de_lado(k, p, notas)}
                mais = self._de_travamento(k, p, aco)
                return PerfilVerificado(**dados, verificacoes=_em_ordem({**pior, **mais[0]}), avisos=(*notas, *p.notas, *mais[1]))
            vao, dados["sem_laje"] = self._mista(k, p, aco) if self._sob_laje else (None, "")
            esforcos = self._esforcos(k)
            inteiro = esforcos[..., 4]
            if vao is not None:                                                   # o perfil sozinho responde pelo resto: a sucção do vento e o apoio com momento
                esforcos = esforcos.copy()
                esforcos[..., 4] = np.where(np.abs(inteiro) > MOMENTO_NA_PONTA * np.abs(inteiro).max(), np.maximum(inteiro, 0.0), 0.0)
            reforco, cresce, das_barras = self._barras_nos_apoios(k, p, aco, vao) if vao is not None else (None, 1.0, [])
            if vao is not None:
                esforcos[..., 4] *= cresce
            x = self._estacoes[k][1]
            calha, da_telha = self._da_calha(k, p, aco, com_laje=vao is not None)
            com_quebra = calha is not None and tq.DA_QUEBRA in calha.de           # a conta dela já tem a torção do pórtico
            pior, notas = _verificar_peca(p, aco, self._nomes_da(k), x, esforcos, self._alem(p, x, esforcos[..., 4]), calha,
                                          self.corrimao.direta(k, p, x), None if com_quebra else self.torcao(k, p.perfil), self._torcao(k, p), None if vao is None else inteiro, reforco)
            notas = [*notas, *_se_torce(pior, calha, p.tipo), *da_telha, *([tg.nota(calha.giro)] if tg.NOME in pior else []),
                     *self._da_torcao(k, p, aco, pior, da_telha), *self._da_outra_torcao(k, p, pior)]
            if vao is not None:
                com_a_laje, mais_notas, mais_dados, permanente = self._verificar_mista(k, p, aco, vao, fator)
                mais_notas = [q for q in mais_notas if q != aa.NOTA_DO_J or q not in notas]
                dados.update(mais_dados)
                pior.update(com_a_laje)
                notas = [*notas, *mais_notas, *das_barras]
            else:
                if porque := dados["sem_laje"]:
                    notas = [*notas, f"Viga mista não considerada: {porque}. A verificação é a do perfil sozinho."]
                self._por_flecha(k, p, fator, pior)
                dados["sugerida"], permanente = self._sugerida(k, p, fator)
            dados["contraflecha"] = self._contraflecha(p)
            notas = [*notas, *_nota_da_contraflecha(dados["contraflecha"], dados["sugerida"], permanente, vao is not None)]
            pior.update(self._de_lado(k, p, notas))
            if p.aberturas:                                                       # MET.42e
                delas = _Pior()
                esf = self._esforcos(k).copy()
                esf[..., 4] = np.where(inteiro > 0.0, inteiro * cresce, inteiro)          # o negativo do apoio com as barras da laje cresce (AS.9l5)
                torcoes = (self.torcao(k, p.perfil), self._torcao(k, p))
                falta = _nas_aberturas(p, aco, self._nomes_da(k), x, esf, delas, calha is not None, [q[0] for q in torcoes if q is not None], self.corrimao.direta(k, p, x))
                if vao is not None and any(not v.ok for v in delas.values()):
                    falta, delas = "ela não passa só com o perfil, e a conta da viga mista na abertura não existe", {}
                pior.update(delas)
                if falta and all(v.ok for v in pior.values()):                    # sem a conta da abertura a peça não pode sair como «atende»
                    raise ba.NaoPrevisto(f"abertura na alma sem conta: {falta}")
                notas = [*notas, *([f"Abertura na alma sem conta: {falta}."] if falta else []), aa.NOTA_DA_FLECHA]
        except ba.NaoPrevisto as erro:
            return PerfilVerificado(**dados, motivo=str(erro))
        # D-4140: a viga já tem o aviso da D-4166
        if not self._torcoes.trabalha_como_viga(k) and (texto := torcao_ignorada.aviso(p.perfil, aco, self._nomes_da(k), self._sem_conta_da_borda(k, p), pior.values())):
            notas = [*notas, texto]
        mais = self._de_travamento(k, p, aco)
        return PerfilVerificado(**dados, verificacoes=_em_ordem({**pior, **mais[0]}), avisos=(*notas, *p.notas, *mais[1]))

    @cached_property
    def patamares(self) -> dict:
        """AS.11l: os patamares das escadas em L e em U com a força concentrada no quadro."""
        from estructo.aco.concentrada_no_patamar import dos_patamares
        return dos_patamares(self)

    @cached_property
    def _no_quadro(self) -> set[str]:
        from estructo.aco.concentrada_no_patamar import no_quadro
        return no_quadro(self.edificio)

    def com_concentrada(self, k: int, perfil: str = "", limite: float = math.inf, feita: PerfilVerificado | None = None) -> PerfilVerificado:
        """AS.11m: `peca` com a força concentrada de 2,5 kN, quando ela é do quadro de um patamar (D-4449). Para no primeiro lugar da força em que passa do `limite`.
        `feita`: a `peca`, se já está pronta."""
        r = feita or self.peca(k, perfil)
        if not r.verificado or self.pecas[k].elemento.id not in self._no_quadro:
            return r
        pior = _Pior({q.nome: q for q in r.verificacoes})
        for patamar in self.patamares.values():
            for com, dela in patamar.da_peca(k, perfil):
                if not com.verificado:
                    return com
                for q in dela:
                    if q.nome not in pior or q.aproveitamento > pior[q.nome].aproveitamento:
                        pior[q.nome] = q
                if any(q.aproveitamento > limite + 1e-6 for q in dela):
                    return replace(r, verificacoes=_em_ordem(pior))
        return replace(r, verificacoes=_em_ordem(pior))

    def _telha_melhora(self, p: _Peca, aco: Aco) -> bool | None:
        """D-3903: a mola corre a terça toda, e por isso a telha conta em todos os vãos dela ou em nenhum, pelo pior deles. None na terça de uma peça só."""
        ks, chave = self._calha.pecas_da(p.elemento.id), (p.elemento.id, p.perfil, aco.nome)
        if len(ks) < 2:
            return None
        if chave not in self._telha_conta:
            maiores = []
            try:
                for k in ks:
                    q, x, esf = replace(self.pecas[k], perfil=p.perfil), self._estacoes[k][1], self._esforcos(k)
                    calha, _notas = self._da_calha(k, q, aco, decidir=False)
                    _verificar_peca(q, aco, self._nomes_da(k), x, esf, self._alem(q, x, esf[..., 4]), calha)
                    maiores += calha.maiores
                sem, com = (max(m) for m in zip(*maiores))
                self._telha_conta[chave] = com < sem
            except ba.NaoPrevisto:                                                # um vão sem verificação: fica como sem a telha
                self._telha_conta[chave] = False
        return self._telha_conta[chave]

    @cached_property
    def na_borda(self):
        """AS.9u6: a força horizontal do guarda-corpo e o vento na parede da borda dos vãos."""
        return NaBorda(self, self.edificio, vento.ligado(self._projeto, self.edificio) and vento_cobertura.ligado(self.edificio))

    @cached_property
    def torcao_dos_vaos(self):
        from estructo.aco.torcao_do_requadro import DosVaos
        return DosVaos(self)

    def _da_calha(self, k: int, p: _Peca, aco: Aco, decidir: bool = True, com_laje: bool = False) -> tuple[_DaCalha | None, list[str]]:
        """A torção da calha, a da borda dos vãos e, na viga com quebra em planta que não é mista, a das cargas dela no pórtico (D-4046)."""
        calha, notas = self._da_calha_e_dos_vaos(k, p, aco, decidir)
        com_quebra = p.tipo == "Viga" and not com_laje and self._quebrada(k) is not None
        if p.tipo not in (bm.BARROTE, "Terça") and (com_quebra or self.na_borda and self.na_borda.na_peca(p.elemento.id)):          # nestas a cantoneira já é verificada
            notas = [*notas, *self._torcao_nas_pontas(k, p)]
        if not com_quebra:
            if calha is not None and tdc.DA_CALHA not in calha.de:             # a da borda e a das ligações do contorno somam-se à que o pórtico dá; a da calha já vem com ela
                mais = self._torcao_do_portico(k, p)
                calha = replace(calha, direta=calha.direta + mais, presa=None if calha.presa is None else calha.presa + mais)
            return self._com_a_escada(k, p, calha), notas
        s = secao(p.perfil)
        direta, flexao, _inteiros = self._da_quebra(k, p)
        direta, flexao = np.array([self._em_todas(k, q) for q in direta]), self._em_todas(k, flexao)
        # a força da borda soma-se em módulo, sem a forma do diagrama: entra pela conta dela e, aqui, pela torção que põe na peça
        if self.na_borda:
            direta = direta + tq.no_limite(s, self._esforcos(k)[..., 3] - self._sem_a_borda(k)[..., 3])
        if k in self._da_escada:                             # a da escada e do guarda-corpo também
            direta = direta + tq.no_limite(s, self._sem_a_borda(k)[..., 3] - self._em_todas(k, self._do_portico(k)[..., 3]))
        if (do_corrimao := self.corrimao.direta(k, p, self._estacoes[k][1])) is not None:
            direta = direta + np.array(do_corrimao)[:, None]
        flexao = flexao + (0.0 if calha is None or calha.flexao is None else calha.flexao)
        flexao = flexao if flexao.any() else None
        if calha is None:
            return _DaCalha(direta, flexao=flexao, de=(tq.DA_QUEBRA,)), notas
        return replace(calha, direta=calha.direta + direta, presa=None if calha.presa is None else calha.presa + direta, flexao=flexao, de=(tq.DA_QUEBRA, *calha.de)), notas

    def _com_a_escada(self, k: int, p: _Peca, calha: _DaCalha | None) -> _DaCalha | None:
        """D-4131: nas combinações com a força da escada marinheiro ou do guarda-corpo, a torção deles soma-se em módulo à da calha e à das peças do vão."""
        if calha is None or k not in self._da_escada:
            return calha
        mais = tq.no_limite(secao(p.perfil), self._sem_a_borda(k)[..., 3] - self._em_todas(k, self._do_portico(k)[..., 3]))        # a que não tem conta própria
        if (do_corrimao := self.corrimao.direta(k, p, self._estacoes[k][1])) is not None:
            com_forca = np.arange(mais.shape[1]) >= mais.shape[1] // 3
            mais = mais + np.array(do_corrimao)[:, None] * com_forca[:, None]
        elif self.corrimao and self.corrimao.fora_da_soma(k):
            raise ba.NaoPrevisto("torção do guarda-corpo com outro tipo de seção: mude o perfil no modelo para verificar")
        if self.na_borda and not self.na_borda.na_peca(p.elemento.id):                              # a que chega de uma vizinha com borda de vão
            mais = mais + tq.no_limite(secao(p.perfil), self._esforcos(k)[..., 3] - self._sem_a_borda(k)[..., 3])
        de = (*calha.de, DA_ESCADA[self._soma_de.get(k, self.soma)]) if mais.max() > SEM_MOMENTO else calha.de
        return replace(calha, direta=calha.direta + mais, de=de, com_a_escada=True)

    def _da_quebra(self, k: int, p: _Peca) -> tuple[np.ndarray, np.ndarray, np.ndarray] | None:
        """O de `tq.das_cargas` da peça com o perfil de `p`; None na viga reta."""
        if (eixo := self._quebrada(k)) is None:
            return None
        if not tq.tb.tem_conta(s := secao(p.perfil)):
            raise ba.NaoPrevisto("torção da viga com quebra em planta: só verifica I de mesas iguais, U, Ue e tubo")
        if (k, p.perfil) not in self._das_quebras:
            esf = self._do_portico(k)
            self._das_quebras[k, p.perfil] = tq.das_cargas(s, eixo, self._estacoes[k][1], esf[..., 3], -esf[..., 4], bool(p.livre))
        return self._das_quebras[k, p.perfil]

    def _torcao_nas_pontas(self, k: int, p: _Peca) -> list[str]:
        """O que as ligações das pontas seguram, com o caminho para verificá-las."""
        maior = float(np.abs(self._nas_ligacoes(k, p)[0][:, [0, -1], 3]).max())
        if maior < SEM_MOMENTO:
            return []
        onde = "Ela está nos esforços das «Ligações do projeto»: dimensione-as lá ou, se o encontro não tiver cálculo lá, verifique-as à parte."
        return [f"As ligações das pontas seguram torção de até {formatar_grandeza(maior, 'momento', 2, com_unidade=True)} de projeto. {onde}"]

    def _quebrada(self, k: int) -> tq.Eixo | None:
        if k not in self._quebras:
            self._quebras[k] = tq.da_viga(self, [k])
        return self._quebras[k]

    def _da_calha_e_dos_vaos(self, k: int, p: _Peca, aco: Aco, decidir: bool) -> tuple[_DaCalha | None, list[str]]:
        """A torção da calha, a das peças do contorno dos vãos (D-4041) e a da força horizontal na borda deles (D-4044), somadas em módulo, e as notas."""
        calha, notas = self._com_os_vaos(k, p, aco, decidir)
        if (da_borda := self.na_borda.direta(k, p, self._estacoes[k][1]) if self.na_borda else None) is None:
            return calha, notas
        direta, notas = np.repeat(da_borda[:, None], len(self._nomes_da(k)), axis=1), notas
        a_mais = self.na_borda.momento_da_quebra(k, p)                              # D-4046
        flexao = None if calha is None else calha.flexao
        if a_mais:
            flexao = np.full(direta.shape[1], a_mais) + (0.0 if flexao is None else flexao)
        if calha is None:
            return _DaCalha(direta, flexao=flexao, de=(DA_BORDA,)), notas
        de = calha.de if calha.direta.any() else ()                                # do contorno pode vir só o momento
        return replace(calha, direta=calha.direta + direta, presa=None if calha.presa is None else calha.presa + direta, flexao=flexao, de=(*de, DA_BORDA)), notas

    def _com_os_vaos(self, k: int, p: _Peca, aco: Aco, decidir: bool) -> tuple[_DaCalha | None, list[str]]:
        calha, notas = self._so_da_calha(k, p, aco, decidir)
        dos_vaos, mais = self.torcao_dos_vaos.na_peca(k, p, self._estacoes[k][1], self.quais_da_succao(k))
        if dos_vaos is None:
            return calha, [*notas, *mais]
        direta, flexao = dos_vaos
        if p.continua is not None and not direta.any() and not self.na_borda.na_peca(p.elemento.id):
            valor = f"{flexao.max():.2f}".replace(".", ",")
            mais = [*mais, f"O momento de até {valor} kN·m que as ligações do contorno do vão põem nesta terça não está somado à flexão, porque ela tem transpasse."]
        if calha is None:
            return _DaCalha(direta, flexao=flexao, de=(DO_VAO,)), mais
        return replace(calha, direta=calha.direta + direta, presa=None if calha.presa is None else calha.presa + direta, flexao=flexao, de=(*calha.de, DO_VAO)), [*notas, *mais]

    def _so_da_calha(self, k: int, p: _Peca, aco: Aco, decidir: bool) -> tuple[_DaCalha | None, list[str]]:
        """A torção da calha cheia na peça e, pelo critério, com a telha segurando o giro; e a nota de quando a telha não conta."""
        x = self._estacoes[k][1]
        if (direta := self._calha.direta(k, p, x)) is None:
            return None, []
        casos = list(self.resultados)
        fatores = self._fatores[:, [casos.index(c) for c in tdc.CASOS]]
        if k in self._acrescimo:
            fatores = np.concatenate([fatores, fatores[self._repetidas]])
        if k in self._moveis:
            fatores = np.concatenate([fatores, *[fatores[self._com_sobrecarga]] * len(self._moveis[k][0])])
        fatores = self._em_todas(k, fatores)
        livre = self._com_a_do_portico(k, p, np.einsum("ci,iqe->qce", fatores, direta))
        if k in self._da_escada:                             # nas combinações da escada e do guarda-corpo a do pórtico não tem outra conta
            livre = np.maximum(livre, self._torcao_do_portico(k, p))
        if not self._telha_no_giro:
            return _DaCalha(livre), []
        if any(q in self._da_escada for q in self._calha.pecas_da(p.elemento.id)):                 # os parafusos da telha levariam também a torção deles
            return _DaCalha(livre), ["A telha não conta como trava ao giro: a peça também recebe a força de um guarda-corpo ou de uma escada marinheiro."]
        com, porque = self._calha.com_telha(k, p, x, aco)
        if com is not None and self._juncoes.eixos[p.barras[0].id][2][2] <= 0.5:
            com, porque = None, "a seção está girada, e a mesa de cima não é a da telha"
        if com is None:
            return _DaCalha(livre), [f"A telha não conta como trava ao giro: {porque}."] if porque else []
        parafusos = tg.nos_parafusos(com.na_terca, fatores @ com.momento, self._succao(k, p, x))
        return _DaCalha(livre, self._com_a_do_portico(k, p, np.einsum("ci,iqe->qce", fatores, com.direta)), parafusos, com.na_terca, com.giro, self._telha_melhora(p, aco) if decidir else None, sem_a_telha=livre), []

    def _succao(self, k: int, p: _Peca, x: np.ndarray) -> np.ndarray:
        """Combinação × estação: a maior carga distribuída para cima na peça, kN/m, da inclinação do cortante, e o peso da terça, que alivia o cortante mas não o parafuso."""
        dx = np.diff(x)
        usa = dx > 1e-3
        sobe = np.maximum(-np.diff(self._esforcos(k)[..., 2], axis=1)[:, usa] / dx[usa], 0.0).max(axis=1)
        peso = self._v("metalicas_gama_peso_proprio") * 77.0 * secao(p.perfil).area * (2.0 if p.continua else 1.0)      # no transpasse há dois perfis
        return np.repeat(np.where(sobe > 1e-6, sobe + peso, 0.0)[:, None], len(x), axis=1)

    def _com_a_do_portico(self, k: int, p: _Peca, calha: np.ndarray | None) -> np.ndarray | None:
        """O pórtico já recebe o momento da calha e o verifica na conta dele (D-4166 e D-4240): vale a pior das duas. Com outra carga lançada na terça, que pode
        torcê-la também, as duas somam-se em módulo, a favor da segurança (D-3900)."""
        if calha is None or not getattr(p.elemento, "cargas_3d", None):
            return calha
        return calha + self._torcao_do_portico(k, p)

    def _torcao_do_portico(self, k: int, p: _Peca) -> np.ndarray | float:
        """(bimomento, T de Saint-Venant, T do empenamento) × combinação da peça × estação da torção que o pórtico dá, sem a da borda dos vãos; zero onde ela não conta."""
        if secao(p.perfil).forma in tb.TUBOS:
            t = np.abs(self._do_portico(k)[..., 3])
            partes = np.zeros_like(t), t, np.zeros_like(t)
        else:
            partes = (self.torcao(k, p.perfil) or self._torcao(k, p) or ())[:3]
        return np.array([self._em_todas(k, parte) for parte in partes]) if partes else 0.0

    def _torcao_na_continua(self, k: int, p: _Peca, aco: Aco, calha: np.ndarray) -> dict[str, Verificacao]:
        """A terça com transpasse como se tivesse um perfil só, com a menor resistência à flexão da linha (Cb = 1), a favor da segurança."""
        s, x, esf = secao(p.perfil), self._estacoes[k][1], self._esforcos(k).copy()
        i, maior, onde = te.em_pares(x), np.zeros((4, len(x))), (4, 5, 2, 1)
        linha = te.montar(p.continua, s, aco, te.Parafusos(), extremo=secao(self._extremo(p)))
        for e in te.acrescimos(p.continua, linha, x[i]).values():                 # a sobrecarga em vãos alternados
            for q, m in enumerate((e.mx, e.my, e.vy, e.vx)):
                np.maximum.at(maior[q], i, np.abs(m))
        for c, f in _sem_vento(self.ultimas).items():
            for q, j in enumerate(onde):
                esf[c, :, j] += np.copysign(f * maior[q], esf[c, :, j])
        dobrado = pf.perfil(p.perfil).familia in pf.DOBRADOS
        r = _rd_fixas(s, aco, dobrado, round(p.lx, 4), round(p.ly, 4), round(max(b - a for a, b in p.trechos), 4))
        n = -esf[..., 0]
        axial = np.zeros_like(n)
        for parte, chave in ((n, "C"), (-n, "T")):
            if parte.max() > 1e-3:
                axial = np.maximum(axial, np.maximum(parte, 0.0) / _exigir(r[chave]).rd)
        nc = np.maximum(n, 0.0).max(axis=1)
        nex, ney = (math.pi ** 2 * E * j / comp ** 2 * 1e3 for j, comp in ((s.ix, p.lx), (s.iy, p.ly)))
        mxa, mya = (np.abs(v) / np.maximum(1.0 - nc / ne, 1e-6)[:, None] for v, ne in ((esf[..., 4], nex), (esf[..., 5], ney)))
        my_rd = _exigir(r["MY"]).rd
        if calha.flexao is not None:
            mxa = mxa + calha.flexao[:, None]
        razao_x = mxa / _rd_mx(s, aco, dobrado, round(max(b - a for a, b in p.trechos), 4), 1.0).rd
        corte = sum(np.abs(esf[..., j]) / _exigir(r[chave]).rd for j, chave in ((2, "VY"), (1, "VX")))
        pior = _Pior()
        _por_torcao(pior, lambda direta: tdc.verificar(s, aco, p.L, direta, (axial, razao_x, mya / my_rd), (mxa, mya), (my_rd, corte), calha.origem), calha, s, self._nomes_da(k), x)
        return pior

    def _alem(self, p: _Peca, x: np.ndarray, mx: np.ndarray):
        """AS.9n: o diagrama de Mx da peça com o do trecho comum da outra água. Sem as mesmas combinações nas duas, não há Cb."""
        if not p.segue:
            return None
        for ponta, (outra, dela, quanto) in p.segue.items():
            j = next(j for j, q in enumerate(self.pecas) if q is outra)
            xo, mo = self._estacoes[j][1], self._esforcos(j)[..., 4]
            if len(mo) != len(mx):
                return x, None
            longe = xo if dela == 0 else outra.L - xo
            usa = np.flatnonzero((longe <= quanto + 1e-9) & (longe > 1e-6))
            usa = usa[np.argsort(longe[usa])]
            e, o = (self._juncoes.eixos[q.barras[0].id] for q in (p, outra))
            m = mo[:, usa] * (1.0 if float(np.dot(e[2], o[2])) > 0 else -1.0)      # o eixo da altura para o mesmo lado: o mesmo sinal
            if ponta == 0:
                x, mx = np.concatenate([-longe[usa][::-1], x]), np.concatenate([m[:, ::-1], mx], axis=1)
            else:
                x, mx = np.concatenate([x, p.L + longe[usa]]), np.concatenate([mx, m], axis=1)
        return x, mx

    @cached_property
    def _torcoes(self) -> DoPortico:
        return DoPortico(self)

    def torcao(self, k: int, perfil: str = ""):
        """D-4166: (bimomento, T de Saint-Venant, T do empenamento, T inteiro), combinação do pórtico × estação, da viga; None nas peças que não a verificam."""
        return self._torcoes.da_peca(k, perfil)

    def _da_torcao(self, k: int, p: _Peca, aco: Aco, pior: _Pior, ditas: list[str]) -> list[str]:
        """O que a torção do pórtico deixa para verificar fora da peça ou sem conta nela. `ditas`: as notas que ela já tem."""
        if (t := self._torcoes.sem_conta(k, p.perfil, aco)) > 0.0:
            return [f"Torção de até {_kn(t)} kN·m não verificada: o programa não tem a conta para este perfil."]
        if TORCAO not in pior or self.torcao(k, p.perfil) is None:
            return []
        nas_pontas = self._torcao_nas_pontas(k, p)
        notas = [] if nas_pontas and nas_pontas[0] in ditas else nas_pontas
        return [*notas, "A torção conta do meio do perfil. No U, a carga na alma ou na mesa tem mais ou menos braço até o centro de torção, que fica atrás da alma."] if secao(p.perfil).forma in ("U", "Ue") else notas

    def _de_travamento(self, k: int, p: _Peca, aco: Aco) -> tuple[dict[str, Verificacao], list[str]]:
        """D-3360: a força e a rigidez que a peça tem de ter para travar as outras (NBR 8800:2024, 4.12)."""
        if k not in self._travamento.exigido:
            return {}, []
        dobrado = pf.perfil(p.perfil).familia in pf.DOBRADOS
        if pf.do_cabo(p.perfil):                             # MET.39c
            rds = {"T": cabo.resistencia(p.perfil, aco), "C": "o cabo de aço não resiste à compressão"}
        elif pf.flexivel(p.perfil):                          # MET.39
            rosca, esticador = ba.tracao_rosqueada(secao(p.perfil), aco), _do_esticador(p.perfil)
            rds = {"T": esticador if p.esticador and esticador.rd < rosca.rd else rosca, "C": "a barra redonda não resiste à compressão"}
        else:
            rds = _rd_fixas(secao(p.perfil), aco, dobrado, round(p.lx, 4), round(p.ly, 4), round(p.destravado, 4), round(p.L, 4), round(p.lz, 4), p.travejamento)
        return self._travamento.verificar(k, secao(p.perfil), secao(self.pecas[k].perfil), rds)

    def _da_outra_torcao(self, k: int, p: _Peca, pior: _Pior) -> list[str]:
        """O que a verificação da torção supõe na peça (D-4240)."""
        if TORCAO not in pior or self._torcao(k, p) is None:
            return []
        notas = []
        if pf.perfil(p.perfil).forma in tb.ABERTAS and (motivo := self._das_outras.limite(k)):
            notas.append(f"Torção verificada pelo limite que vale com qualquer ligação nas pontas, porque {motivo}.")
        t, x = np.abs(self._t_do_portico(k)).max(axis=0), self._estacoes[k][1]
        if (do_corrimao := self.corrimao.direta(k, p, x)) is not None:                        # D-4131
            t = t + np.minimum(do_corrimao[1] + do_corrimao[2], self.corrimao.nas_pontas[p.elemento.nome])
        presa = [float(t[np.abs(x - onde).argmin()]) for onde, b, no in ((0.0, p.barras[0], p.barras[0].no_i), (p.L, p.barras[-1], p.barras[-1].no_j))
                 if self._juncoes._gira(b, no)]  # noqa: SLF001
        if max(presa, default=0.0) > SEM_MOMENTO:
            notas.append(f"A ligação da ponta rotulada precisa segurar o giro da peça: {formatar_grandeza(max(presa), 'momento', 3, com_unidade=True)} de torção.")
        return notas

    def da_peca(self, elemento_id: str) -> list[int]:
        return [k for k, p in enumerate(self.pecas) if p.elemento.id == elemento_id]

    def tensao(self, elemento_id: str) -> float:
        """A maior tensão normal do elemento sobre fy, em qualquer seção, com o bimomento da torção do pórtico e da que a escada ou o guarda-corpo faz (D-3813, D-3724, D-4166 e D-4240); 1 sem ele
        no pórtico."""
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
                if (do_portico := self.torcao(k)) is not None:
                    soma[:len(do_portico[0])] += 1e3 * tb.na_aberta(s).por_bimomento * do_portico[0]
                if (das_outras := self._torcao(k, p)) is not None:
                    soma[:len(das_outras[0])] += 1e3 * tp.Tensoes.de(ss).bimomento * das_outras[0]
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

    def na_ponta(self, elemento_id: str, fim: bool) -> tuple[list[str], np.ndarray] | None:
        """Como `no_apoio`, com o momento: combinação × (força x, y, z e momento x, y, z globais, kN e kN·m) que a barra faz no que a segura (AS.11)."""
        ks = self.da_peca(elemento_id)
        if not ks:
            return None
        k = ks[-1 if fim else 0]
        eixos = np.array(self._juncoes.eixos[self.pecas[k].barras[-1 if fim else 0].id], float)
        esf = self._esforcos(k)[:, -1 if fim else 0]
        f = np.hstack([esf[:, :3] @ eixos, esf[:, 3:] @ eixos])
        return self._nomes_da(k), -f if fim else f

    def sem_flambar(self, k: int) -> tuple[Aco, float]:
        """(aço, kN) da peça à compressão sem flambagem global, só com a local."""
        p, aco, _f = self._com(k, "")
        curto = 0.001
        return aco, _exigir(_rd_fixas(secao(p.perfil), aco, pf.perfil(p.perfil).familia in pf.DOBRADOS, curto, curto, curto)["C"]).rd

    def destravada_ate(self, ks: list[int], comprimento: float, passo: float) -> float:
        """m: o maior comprimento destravado, uma fração inteira de `comprimento`, com que todas as peças `ks` ainda resistem, com Cb = 1 e sem
        olhar a esbeltez (4.12.2.3 e 4.12.3.4). Nenhuma serve: o `passo`."""
        def resistem(lb: float) -> bool:
            for k in ks:
                p, aco, _f = self._com(k, "")
                p = replace(p, ly=lb, trechos=[(0.0, p.L)], lb={0: lb}, lz=0.0, mesas=(None, None), digitados=())
                if any(not v.ok for v in _verificar_peca(p, aco, self._nomes_da(k), self._estacoes[k][1], self._esforcos(k), torcao=self.torcao(k, p.perfil), do_portico=self._torcao(k, p))[0].values() if v.nome != "Esbeltez"):
                    return False
            return True
        return next((comprimento / n for n in range(1, math.ceil(comprimento / passo)) if resistem(comprimento / n)), passo)

    def resultado(self) -> ResultadoMetalicas:
        from estructo.aco.ligacoes_do_requadro import ligacoes as do_contorno
        from estructo.aco.suportes_do_edificio import suportes
        from estructo.aco import verificacao_chapas_de_no as vc
        from estructo.aco import verificacao_nos_de_trelica as vt
        chapas, faltam = vc.verificar(self, self._projeto, self._edificio)
        das_trelicas, sem_conta = vt.verificar(self, self._edificio)                        # MET.37g
        from estructo.aco import escadas, requadros                                         # AS.5: fora do pórtico
        do_perfil = lambda nome: sem_alivio(self._aco_do(nome))                             # a curva de 5.2 só nas barras do pórtico (D-4420)
        locais = escadas.verificar(self.edificio, do_perfil, self._gamas_das_escadas(), self.avisos, self)
        ligacoes, dos_requadros = requadros.verificar(self, do_perfil)
        avisos = [*self.avisos, *dos_requadros]
        if faltam:
            avisos.append(f"Contraventamentos com ponta sem a verificação da chapa de nó, por ligação lançada ou por não caber a chapa típica: "
                          f"{', '.join(faltam[:12])}{f' e mais {len(faltam) - 12}' if len(faltam) > 12 else ''}.")
        if sem_conta:
            avisos.append(f"Nós de treliça com chapa sem a verificação da resistência, por a chapa não ficar no U do banzo, ter sido mudada à mão, ser parafusada ou ter perdido uma das peças: "
                          f"{', '.join(sem_conta[:8])}{f' e mais {len(sem_conta) - 8}' if len(sem_conta) > 8 else ''}.")
        pecas = vt.com_as_presilhas(self, [self.peca(k) for k in range(len(self.pecas))])
        avisos += torcao_ignorada.geral(pecas) + aa.geral(pecas)
        return ResultadoMetalicas(pecas
                                  + [self._pilar_inteiro(*c) for c in (self.conjuntos if self.pecas else ())] + locais + ligacoes, avisos, ligacoes=do_contorno(self), suportes=suportes(self), chapas=[*chapas, *das_trelicas],
                                  vento_nas_telhas=self._vento_nas_telhas, fatores_da_telha=fx.Fatores(self._v("metalicas_gama_permanente"), self._v("metalicas_gama_variavel")))


def verificar(projeto, edificio, portico, checar=None) -> ResultadoMetalicas:
    return Verificador(projeto, edificio, portico, checar).resultado()
