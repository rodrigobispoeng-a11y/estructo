"""MET.14: ligações prontas, por parâmetros, que viram peças, parafusos e soldas de `ligacao_mef`. Sem Qt.
O pilar fica no eixo Z, com as mesas voltadas para ±X, ou para ±Y quando a viga chega à alma dele; na viga em viga, a de apoio corre no eixo Y. A viga
chega pelo lado +X, com o meio da altura em Z = 0. Na placa de base, o concreto fica embaixo de Z = 0. Parâmetros em mm, geometria do modelo em m."""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

import numpy as np

from estructo.aco import ancoragem as anc
from estructo.aco import base_pilar as bp
from estructo.aco import chapa_de_no as cn
from estructo.aco import concordancia
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacoes as lig
from estructo.aco import parede_do_tubo as pt
from estructo.aco.ligacao_mef import Aco, Ligacao, LigacaoInvalida, Parafuso, Peca, Solda
from estructo.aco.secoes import SecaoAco, na_altura, virada
from estructo.geometria import canto_do_recorte, medidas_redondas
from estructo.modelo import perfis_metalicos as pf

if TYPE_CHECKING:
    from estructo.aco.ligacao_assento import Assento
    from estructo.aco.ligacao_contravento import Contravento, PontaDaRedonda
    from estructo.aco.ligacao_emendas import Emenda
    from estructo.aco.ligacao_livres import Corte, Enrijecedor
    from estructo.aco.ligacao_mesas import Mesas
    from estructo.aco.ligacao_portico import Portico
    from estructo.aco.ligacao_reforcos import Reforcos
    from estructo.aco.ligacao_topo_viga import NaViga

X, Y, Z = np.eye(3)
MESAS_DO_PILAR = "mesa ligada", "mesa de trás"
MESAS_NA_BASE = "mesa direita", "mesa esquerda"
ABAS_NA_BASE = "aba da alma", "aba da mesa"                 # da cantoneira em pé: a que vai na direção X e a da Y
FORMAS_NA_BASE = "I", "U", "L"
TOPO, CHAPA_SIMPLES, SOLDADA, EMENDA_TOPO, EMENDA_TALAS = "topo", "simples", "soldada", "emenda_topo", "emenda_talas"
CANTONEIRAS, BASE, TRELICA = "cantoneiras", "base", "trelica"
CHAPAS_DE_MESA = "chapas_de_mesa"                          # montada em `ligacao_mesas` (MET.14i, D-3352)
CRUZAMENTO = "cruzamento"                                   # montado em `ligacao_contravento` (MET.14j, D-3354)
CONTORNO = "contorno"                                       # idem: a chapa horizontal entre duas vigas, em volta do pilar (MET.14j2, D-4021)
ASSENTO, SOBRE = "assento", "sobre"                           # montados em `ligacao_assento` (MET.14k, D-3357)
EMENDA_PILAR, EMENDA_L = "emenda_pilar", "emenda_l"          # montadas em `ligacao_emendas` (MET.14l, D-4270)
JOELHO, CUMEEIRA = "joelho", "cumeeira"                      # montados em `ligacao_portico` (MET.14h, D-3350)
CANTO = "canto"                                             # montado em `ligacao_canto` (AS.4s, D-4063)
COM_PILAR = (TOPO, SOLDADA, CHAPA_SIMPLES, CANTONEIRAS, BASE, TRELICA, JOELHO, CHAPAS_DE_MESA, ASSENTO, SOBRE, CONTORNO, CANTO, EMENDA_PILAR)
COM_DIAGONAIS = (TRELICA, CANTO)                            # as barras são as da treliça
SEM_VIGA = (BASE, TRELICA, CRUZAMENTO)
SO_BARRAS = (TRELICA, CRUZAMENTO, CONTORNO)                           # os esforços são a normal de cada barra
EMENDAS = (EMENDA_TOPO, EMENDA_TALAS)
DE_PORTICO = (JOELHO, CUMEEIRA)
SEM_ALTURA_VARIAVEL = (TRELICA, CANTO, CHAPAS_DE_MESA, CRUZAMENTO, CONTORNO, ASSENTO, SOBRE, EMENDA_PILAR, EMENDA_L)
CIMA, BAIXO, NENHUMA = "cima", "baixo", "nenhuma"            # a mesa que segue reta na viga de altura variável (AS.4j, D-3694)
RETAS = {CIMA: "A de cima", BAIXO: "A de baixo", NENHUMA: "Nenhuma, abre dos dois lados"}
QUEBRA_NA_TALA = 0.005                                      # m/m, 1,5 mm em 300: até aí a tala reta assenta nas duas mesas (D-3695)
CONE_MAXIMO = 0.27                                          # m/m, 15° entre as mesas: mais que isso é engano de comprimento (D-3691)
MESA, ALMA, VIGA = "mesa", "alma", "viga"                    # onde a ligação se apoia (MET.14f, D-3234)
NO_TOPO, NA_MESA_DA_VIGA = "topo_do_pilar", "mesa_da_viga"     # da viga que passa por cima do apoio
APOIOS = {MESA: "Mesa do pilar", ALMA: "Alma do pilar", VIGA: "Alma de outra viga", NO_TOPO: "Topo do pilar", NA_MESA_DA_VIGA: "Mesa de outra viga"}
APOIOS_DO_TIPO = {TOPO: (MESA, ALMA, VIGA), SOLDADA: (MESA, ALMA), CHAPA_SIMPLES: (MESA, ALMA, VIGA), CANTONEIRAS: (MESA, ALMA, VIGA), TRELICA: (MESA, ALMA), CHAPAS_DE_MESA: (MESA,),
                  ASSENTO: (MESA, ALMA), SOBRE: (NO_TOPO, NA_MESA_DA_VIGA)}
DOS_DOIS_LADOS = (TOPO, SOLDADA, CHAPA_SIMPLES, CANTONEIRAS, CHAPAS_DE_MESA)  # os que aceitam outra viga do outro lado do apoio (MET.14g, D-3236)
COM_FIM_DO_PILAR = (*DOS_DOIS_LADOS, ASSENTO)                # onde o pilar pode acabar junto da viga (D-4423)
COM_OUTRA = (*DOS_DOIS_LADOS, JOELHO)                        # e o joelho, montado em `ligacao_portico` (AS.4k, D-3697)
OUTRO = " (outro lado)"
ENTRE_ENRIJECEDORES = 50.0                                  # mm, o mínimo para soldar os de duas vigas de alturas diferentes
CHANFRO = 25.0                                              # mm, do enrijecedor: o que o CYPE Connect propõe
CHAPA_DA_ALMA = "Reforço da alma"                            # as duas da ponta recortada, com o lado depois do nome
REFORCO, PERNA_DO_REFORCO, ENTRE_CORDAO_E_BORDA = 6.3, 6.0, 2.0                       # mm, da chapa na alma recortada
FOLGA_DO_RECORTE = 10.0                                     # mm, entre a viga recortada e a mesa da que a apoia
CHAPA_DE_NO = "Chapa de nó"
COSTAS = (-1, "esq."), (1, "dir.")                          # as duas peças de uma barra composta, uma de cada lado da chapa
TUBOS = ("TR", "TC")
FACES_DO_APOIO = 16, 12, 10, 8                              # do tubo redondo que recebe a chapa: a chapa cai no meio de uma face (D-3522)
TIRA = 0.012                                                # m, elementos ao longo da largura da face que recebe a chapa
FACES_DO_TUBO = 12                                          # do tubo redondo na malha; uma quina fica sobre a chapa, de cada lado (D-3520)
PASSO_DA_CHAPA = 5.0                                        # mm, medidas usuais de corte da chapa de nó
BORDA_ATE_A_FACE = 0.005                                    # m, do canto da chapa junto do tubo até a mesa: ele não entra no pilar
DE_LADO = 0.05                                              # do que a viga travada leva: a força lateral que se admite ir para o travamento
FORA_DO_PLANO = (False, True, False, True, False, True)     # as duas cantoneiras seguem unidas pelas chapas espaçadoras; a viga U travada
TIPOS = {
    TOPO: "Chapa de topo na ponta da viga",
    SOLDADA: "Viga soldada na mesa do pilar",
    CHAPAS_DE_MESA: "Ligação rígida com chapas de mesa",
    CHAPA_SIMPLES: "Chapa simples na alma da viga",
    CANTONEIRAS: "Cantoneiras na alma da viga",
    ASSENTO: "Viga apoiada em assento no pilar",
    SOBRE: "Viga por cima do pilar ou de outra viga",
    EMENDA_TOPO: "Emenda de viga com chapas de topo",
    EMENDA_TALAS: "Emenda de viga com talas",
    EMENDA_PILAR: "Emenda de pilar",
    EMENDA_L: "Emenda de cantoneira",
    BASE: "Placa de base com chumbadores",
    TRELICA: "Nó de treliça com chapa",
    CRUZAMENTO: "Cruzamento de contraventamento em X",
    CONTORNO: "Contraventamento horizontal, chapa em volta do pilar",
    JOELHO: "Joelho de pórtico, com mísula",
    CUMEEIRA: "Cumeeira ou viga quebrada",
    CANTO: "Canto de treliça, com chapa de topo e chapa de nó",
}


@dataclass(frozen=True)
class Cunha:
    """As faces de fora da viga vista de lado, saindo da ligação: a altura `h` (m) no lugar dela, com o meio em z = 0, e quanto cada face sobe por metro."""
    h: float
    sobe_cima: float = 0.0
    sobe_baixo: float = 0.0

    def faces(self, x: float) -> tuple[float, float]:
        """(z de baixo, z de cima) a `x` metros da ligação."""
        return -self.h / 2 + self.sobe_baixo * x, self.h / 2 + self.sobe_cima * x

    def no_trecho(self, x0: float, x1: float) -> tuple[float, float]:
        """(z de baixo, z de cima) da faixa que está dentro da viga em todo o trecho."""
        (a, b), (c, d) = self.faces(x0), self.faces(x1)
        return max(a, c), min(b, d)

    def por_fora(self, x0: float, x1: float) -> tuple[float, float]:
        """(z de baixo, z de cima) da faixa que contém a viga em todo o trecho."""
        (a, b), (c, d) = self.faces(x0), self.faces(x1)
        return min(a, c), max(b, d)


@dataclass
class Barra:
    """Na altura variável, `secao` é a da ponta que chega à ligação e a mesa de fora segue reta; quem se inclina é a de dentro do pórtico (D-3690). Fora do
    pórtico, `reta` diz qual das duas mesas da viga segue reta (D-3694). Na base, a de fora é a esquerda, e `NENHUMA` inclina as duas (D-3960)."""
    nome: str
    secao: SecaoAco
    aco: Aco
    ponta: int = 0                                          # a altura do nome que fica na ligação: 0 = a primeira, 1 = a segunda
    comprimento: float = 0.0                                # m, de uma altura do nome à outra
    reta: str = CIMA
    sobe: float = 0.0                                       # m/m, da viga inclinada de altura constante, saindo da ligação (D-4371)

    @property
    def cone(self) -> float:
        """m/m, quanto a altura cresce saindo da ligação; 0 no perfil de altura constante."""
        h = pf.medidas_do_variavel(self.secao.nome)[:2]
        return (h[1 - self.ponta] - h[self.ponta]) / 1000 / self.comprimento if h and self.comprimento > 0 else 0.0

    @property
    def cunha(self) -> Cunha:
        return Cunha(self.na_face.h, self.sobe, self.sobe) if self.sobe else cunha(self.secao.h, self.cone, self.reta)

    @property
    def na_face(self) -> SecaoAco:
        """A seção no corte a prumo da ponta: na viga inclinada, com as alturas e as espessuras das mesas divididas pelo cosseno."""
        s, k = self.secao, math.hypot(1.0, self.sobe)
        return replace(s, h=s.h * k, tf=s.tf * k, raio=s.raio * k, mesas=tuple((b, t * k) for b, t in s.mesas)) if self.sobe else s


def cunha(h: float, cone: float, reta: str) -> Cunha:
    cima = {CIMA: 0.0, BAIXO: cone, NENHUMA: cone / 2}[reta]
    return Cunha(h, cima, cima - cone)


def barra_do_perfil(nome: str, perfil: str, aco: Aco, ponta: int = 0, comprimento: float = 0.0, altura: float = 0.0, reta: str = CIMA, sobe: float = 0.0) -> Barra:
    """A barra de um perfil do catálogo, com a seção da ponta que chega à ligação. `altura`: mm, a da variável no lugar da ligação, quando não é a do nome."""
    if not pf.medidas_do_variavel(perfil):
        return Barra(nome, na_altura(perfil, 0.5), aco, sobe=sobe)
    if comprimento <= 0:
        raise LigacaoInvalida(f"informe o comprimento da barra «{nome}»: dele sai a inclinação da mesa do perfil de altura variável")
    s = na_altura(perfil, float(ponta))
    return Barra(nome, replace(s, h=altura / 1000) if altura else s, aco, ponta, comprimento, reta)


@dataclass
class Furacao:
    """Parafusos de um grupo: diâmetro, classe e posições (y, z) ou (x, z) em mm, da origem do grupo."""
    d: float = 20.0
    classe: str = "ASTM A325"
    folga: float = 1.5
    posicoes: list[tuple[float, float]] = field(default_factory=list)
    atrito: float = 0.0                                     # μ, com protensão; 0 = por contato


@dataclass
class Diagonal:
    """Barra de duas peças iguais, uma de cada lado da chapa de nó, ou de uma só, na frente dela: cantoneira, com a aba da altura na chapa, ou
    perfil U, com a alma nela. `Parametros.furos` traz o diâmetro e a classe dos parafusos. O tubo é uma peça só, rasgado e soldado na chapa, no plano dela."""
    barra: Barra                                            # a seção é a de uma peça
    angulo: float                                           # graus com a perpendicular ao pilar ou banzo, para cima positivo
    n: int = 2                                              # parafusos por fila
    gabarito: float | None = None                           # mm, da quina à linha dos furos (nada = 0,55 da aba); no U, entre as duas filas, 0 = uma só no meio
    pecas: int = 2
    vira: bool = False                                      # a quina da cantoneira fica para baixo; no tubo retangular, a altura fica perpendicular à chapa
    atras: bool = False                                     # a de uma peça só, na outra face da chapa
    redonda: PontaDaRedonda | None = None                   # a chapa de ponta da barra redonda (MET.14j); as do nó de treliça não têm


@dataclass(frozen=True)
class Vizinha:
    """Outra base de pilar metálico no mesmo concreto (D-3554), em mm e graus: do pilar desta ao dela, nos eixos desta. Sem `placa`, ela tem este mesmo detalhe."""
    nome: str
    x: float
    y: float
    giro: float = 0.0                                       # do eixo x desta ao dela
    placa: tuple[float, float] | None = None
    chumbadores: tuple[tuple[float, float], ...] = ()       # nos eixos dela

    def no_lugar(self, p: Parametros) -> bp.AoLado:
        lx, ly = self.placa or (p.placa_x, p.placa_y)
        c, s = math.cos(math.radians(self.giro)), math.sin(math.radians(self.giro))
        leva = lambda q: np.asarray(q, float).reshape(-1, 2) @ np.array([[c, s], [-s, c]]) + (self.x, self.y)  # noqa: E731
        return bp.AoLado(self.nome, leva([(-lx / 2, -ly / 2), (lx / 2, -ly / 2), (lx / 2, ly / 2), (-lx / 2, ly / 2)]),
                         leva(self.chumbadores if self.placa else p.furos.posicoes))


@dataclass(frozen=True)
class PontaNaVista:
    """O perfil da barra e onde a ponta dela fica, para o 3D: mm e vetores unitários nos eixos da base. `u`, `v`: a largura e a altura da seção; `presa`: o
    comprimento da ligação na chapa."""
    perfil: str
    origem: tuple[float, float, float]
    u: tuple[float, float, float]
    v: tuple[float, float, float]
    presa: float


@dataclass(frozen=True)
class BarraNaBase:
    """A barra presa na chapa de nó, nos eixos da base: mm, com z a partir do topo da placa. `lados`: mm, de um lado e do outro do eixo da ligação, a largura de
    Whitmore em `inicio`, com o plano visto do lado em que o contorno da chapa é anti-horário. `forcas`: caso → kN na barra, tração positiva; o caso que falta passa inteiro pelo pilar."""
    nome: str
    eixo: tuple[float, float, float]                        # um ponto do eixo dela
    direcao: tuple[float, float, float]                     # do nó para dentro dela
    inicio: tuple[float, float, float]                      # onde a ligação começa, do lado do nó
    lados: tuple[float, float]
    forcas: dict[str, float] = field(default_factory=dict)
    vista: PontaNaVista | None = None                       # só do desenho: não entra na conta nem na assinatura do resultado


@dataclass(frozen=True)
class NoNaBase:
    """A chapa de nó do contraventamento soldada no pilar e na placa de base (D-3558), nos eixos de `BarraNaBase`."""
    nome: str
    contorno: tuple[tuple[float, float, float], ...]        # num plano vertical
    t: float
    aco: Aco
    perna: float                                            # dos filetes, dos dois lados dela
    barras: tuple[BarraNaBase, ...]


@dataclass
class Parametros:
    tipo: str = TOPO
    viga: Barra | None = None
    pilar: Barra | None = None
    aco_chapa: Aco = field(default_factory=lambda: Aco("ASTM A572 Gr. 50", 345.0, 450.0))
    t_chapa: float = 16.0
    sobra_sup: float = 10.0                                 # chapa de topo além da mesa de cima, da de baixo e dos lados; negativa no lado recortado
    sobra_inf: float = 10.0
    sobra_lat: float = 10.0
    altura_chapa: float = 200.0                             # chapa simples, tala da alma e cantoneiras
    largura_chapa: float = 100.0                            # da chapa simples, da face do pilar; da tala da alma, para cada lado; aba das cantoneiras
    t_tala: float = 12.5                                    # talas das mesas
    folga: float = 10.0                                     # entre as pontas (emenda) ou da viga à face do pilar
    solda_mesa: float = 5.0                                 # gargantas
    solda_alma: float = 4.0
    fw: float = 485.0
    eletrodo: str = ""                                      # BP.4: o do escritório, pelo nome; vazio = o de fábrica com esse fw
    furos: Furacao = field(default_factory=Furacao)
    furos_mesa: Furacao = field(default_factory=Furacao)    # talas das mesas: (x, y) da ponta da viga; cantoneiras no pilar: (y, z)
    enrijecedores: float = 0.0                              # espessura dos enrijecedores do pilar nas mesas da viga; 0 = sem
    chanfro: float = 0.0                                    # dos cantos do enrijecedor junto da alma do pilar, que livra o raio de concordância; 0 = vivos
    cantos_vivos: bool = False                              # aceita o enrijecedor sem chanfro: só para comparar com outro programa (D-3697); não se guarda
    # placa de base: dimensões na direção da alma (x) e das mesas (y); os chumbadores vão em `furos`, (x, y) do eixo do pilar
    placa_x: float = 400.0
    placa_y: float = 300.0
    embutimento: float = 450.0
    bloco_x: float = 800.0
    bloco_y: float = 800.0
    bloco_h: float = 800.0
    bloco_dx: float = 0.0                                   # do centro da placa ao do bloco
    bloco_dy: float = 0.0
    vizinhas: tuple[tuple[Vizinha, ...], ...] = ()          # as bases ao lado, em cada nó que usa este detalhe
    nos: tuple[NoNaBase, ...] = ()                          # as chapas de nó dos contraventamentos no pé; os `casos` são a reação da base, com a força deles
    fck: float = 25.0
    argamassa: float = 40.0
    cortante: str = bp.ATRITO
    ancoragem: anc.Ancoragem | None = None                  # em J, parabolt ou químico (diâmetro e hef são os de `furos` e `embutimento`); nada = Tabela 18
    chave_altura: float = 120.0
    chave_largura: float = 150.0
    chave_t: float = 19.0
    chave_cruz: bool = False                                # outra placa igual, na direção das mesas, para o cortante nas duas direções (D-4321)
    # nó de treliça: `altura_chapa` é o comprimento soldado, `folga` separa as barras entre si e da mesa
    diagonais: list[Diagonal] = field(default_factory=list)
    entre_furos: float = 50.0
    ponta: float = 40.0                                     # do último furo à ponta da cantoneira e à borda da chapa
    cobre: float = 100.0                                    # comprimento soldado de cada tubo na chapa
    passo_chapa: float = 0.0                                # mm, a chapa de nó, os rasgos e os recuos das barras vão ao múltiplo dele, para fora; 0 = medidas exatas
    uso_do_apoio: float = 0.0                               # %, a maior compressão no banzo ou pilar em tubo junto do nó ÷ fy/γa1 (D-3522)
    no_x: float = 0.0                                       # do encontro dos eixos das barras à face do pilar ou banzo, para dentro dele
    # banzo de duas cantoneiras ou de dois perfis U, um de cada lado da chapa e parafusado nela com os furos `furos`; o de perfil I leva a chapa soldada na mesa
    n_banzo: int = 4                                        # parafusos por fila
    gabarito_banzo: float | None = None                     # da quina à linha dos furos na cantoneira; entre as duas filas no U, 0 = uma só no meio
    # o banzo de duas peças acaba no nó, na cumeeira ou onde ele quebra: `pilar` é a metade que vem de baixo, e a outra é a barra de maior ângulo de `diagonais`, do
    # mesmo perfil. Nos `casos`, depois das normais, o cortante e o momento dela no plano da chapa (D-4460)
    banzo_acaba: bool = False
    # apoio na alma do pilar ou de outra viga; `pilar` é o perfil de apoio em todos os casos
    apoio: str = MESA
    mesa_de_baixo: bool = False                             # o pilar de mesas diferentes recebe a viga na mesa de baixo dele
    dentro: bool = False                                    # chapa simples na alma do pilar: a viga entra entre as mesas dele; senão para antes delas
    chapa_z: float = 0.0                                    # do meio da viga ao meio da chapa simples ou das cantoneiras, para cima
    desnivel: float = 0.0                                   # do topo da viga ao topo da viga de apoio, para cima
    recorte_cima: float = 0.0                               # altura tirada da viga, do topo e do fundo dela; 0 = sem recorte
    recorte_baixo: float = 0.0
    recorte_comprimento: float = 0.0                        # da face da alma de apoio ao fim do recorte
    fim_do_pilar: float | None = None                       # mm, do topo da viga (no nó de treliça, da chapa) ao fim do pilar, para cima; nada = ele segue além do nó (D-4423, D-4461)
    outra_espelhada: bool = False                           # a viga do outro lado é o espelho da que gira 180°: as duas U com as costas do mesmo lado (D-4422)
    travada: bool = False                                   # a viga U com a laje, a telha ou as terças impedindo a torção dela; I não usa (D-3521)
    recorte_raio: float = 0.0                               # do canto de dentro do recorte; 0 = vivo
    reforco: float = 0.0                                    # espessura das chapas coladas na alma recortada, uma de cada lado, na chapa de topo; 0 = sem (D-4048)
    reforco_comprimento: float = 200.0                      # quanto elas passam do fim do recorte, para dentro da viga
    casos: dict[str, tuple[float, ...]] = field(default_factory=dict)       # N, Vy, Vz, Mx, My, Mz na viga ou no pilar da placa de base; na treliça, N por barra
    distancia: float | None = None                          # do nó ao ponto de aplicação dos esforços; nada = face do pilar
    elemento: float = 35.0
    vao: float | None = None                                # m, da viga, para a classe da rigidez
    # cantoneiras soldadas em vez de parafusadas, com a garganta `solda_alma`: na alma da viga, na ponta e nas bordas de cima e de baixo da aba; no apoio, na ponta
    solda_na_viga: bool = False
    solda_no_apoio: bool = False
    # a viga do outro lado do apoio, com a ligação dela: perfil, medidas, furos, recortes, esforços (nos mesmos casos) e `distancia`. O tipo, o apoio, `pilar` e
    # qual aba é soldada são os daqui, e `desnivel` conta do mesmo topo: o da viga de apoio ou, no pilar, o desta viga
    outra: Parametros | None = None
    portico: Portico | None = None                          # joelho e cumeeira
    mesas: Mesas | None = None                              # chapas de mesa; a espessura é `t_tala` e os furos na viga, `furos_mesa`, da face do pilar
    contra: Contravento | None = None                       # chapa de nó das `diagonais` no canto ou no cruzamento; a normal delas vai em `casos` depois dos seis esforços
    assento: Assento | None = None                          # o assento da viga e o que vai em cima do apoio
    reforcos: Reforcos | None = None                        # nervuras e travessas da base; chapas entre as mesas do apoio na chapa simples (MET.38e)
    emenda: Emenda | None = None                            # de pilar, com `viga` em cima e `pilar` embaixo, ou de cantoneira
    na_viga: NaViga | None = None                           # chapa de topo na alma de outra viga: chapas de compensação ou chapa frontal com nervura (MET.14i2)
    reforco_pilar: float = 0.0                              # espessura da chapa deitada na alma do pilar, no painel entre as mesas da viga; 0 = sem
    reforco_pilar_lados: int = 1
    cone_outro: float | None = None                         # emenda: m/m, quanto a altura da outra viga cresce saindo da ligação; nada = a mesma peça que segue
    livres: list[Enrijecedor] = field(default_factory=list)         # enrijecedores e cortes acrescentados à ligação pronta (MET.13d, D-3351)
    cortes: list[Corte] = field(default_factory=list)


def _faixa(p0, p1, v) -> np.ndarray:
    """Retângulo do segmento p0–p1 até ele mais `v`."""
    p0, p1, v = (np.asarray(x, float) for x in (p0, p1, v))
    return np.array([p0, p1, p1 + v, p0 + v])


def _faixas(canto, v, lado, livre: float, largura: float) -> list[np.ndarray]:
    """A aba da cantoneira: o trecho `livre` em faixas de cerca de `FAIXA` e o resto, com os furos, numa peça só."""
    n = max(0, round(livre / FAIXA)) if livre < largura else 0
    x = [*(livre * j / n for j in range(n)), livre, largura] if n else [0.0, largura]
    return [_faixa(canto + a * v, canto + b * v, lado) for a, b in zip(x, x[1:])]


def y_da_alma(s: SecaoAco) -> float:
    """m, do eixo da viga ao meio da alma dela: no U, o eixo lançado fica no meio da largura e as costas, para −Y (D-3521)."""
    return -(s.b - s.tw) / 2 if s.forma == "U" else 0.0


def na_chapa(s: SecaoAco) -> tuple[float, float]:
    """m, da chapa de topo e dos furos dela, sem as sobras: (o meio, no Y da viga; a largura). No U os dois se centram na alma, como na macro do modelo (D-4370)."""
    return (y_da_alma(s), 2 * s.b - s.tw) if s.forma == "U" else (0.0, max([s.b, *(m[0] for m in s.mesas)]))


def perfil_u(b: Barra, a: np.ndarray, c: np.ndarray) -> list[Peca]:
    """A viga U de `a` a `c`, com as peças de nomes iguais às do I. Cada mesa sai da alma para +Y."""
    s = b.secao
    a, c, z, larga = np.asarray(a, float) + y_da_alma(s) * Y, np.asarray(c, float) + y_da_alma(s) * Y, (s.h - s.tf) / 2 * Z, (s.b - s.tw / 2) * Y
    return [Peca(f"{b.nome} alma", [_faixa(a - z, c - z, 2 * z)], s.tw, b.aco, lm.PERFIL, b.nome),      # a alma primeiro: é ela que leva a curva
            *(Peca(f"{b.nome} {mesa}", [_faixa(a + k * z, c + k * z, larga)], s.tf, b.aco, lm.PERFIL, b.nome)
              for k, mesa in ((1, "mesa superior"), (-1, "mesa inferior")))]


def perfil_i(b: Barra, a: np.ndarray, c: np.ndarray, y: np.ndarray, z: np.ndarray,
             mesas: tuple[str, str] = ("mesa superior", "mesa inferior"), apoio: str = "", cresce: float = 0.0) -> list[Peca]:
    """Mesas e alma de um I de `a` a `c` (no centro da altura), com a alma na direção `z` e as mesas na `y`. Cada mesa em duas metades,
    para a alma casar com ela na malha. O T só tem a mesa de cima, e não serve de `apoio` (o nome da barra em que a outra se liga).
    `cresce`: m, quanto a mesa do lado +z se afasta da outra de `a` a `c`."""
    s = b.secao
    if s.forma != "I" and not (s.forma == "T" and b.nome != apoio):
        raise LigacaoInvalida(f"a barra «{b.nome}» tem de ser um perfil I ou H")
    (bs, ts), (bi, ti) = _mesas(s)
    a, c = np.asarray(a, float), np.asarray(c, float)
    zs, zi = (s.h / 2 - ts / 2) * z, (-s.h / 2 + ti / 2) * z
    fim = c + zs + cresce * np.asarray(z, float)
    return [*(Peca(f"{b.nome} {nome}", [_faixa(p0, p1, k * larg / 2 * y) for k in (1, -1)], t, b.aco, lm.PERFIL, b.nome)
              for nome, p0, p1, larg, t in ((mesas[0], a + zs, fim, bs, ts), (mesas[1], a + zi, c + zi, bi, ti)) if t),
            Peca(f"{b.nome} alma", [np.array([a + zi, c + zi, fim, a + zs])], s.tw, b.aco, lm.PERFIL, b.nome)]


def _trecho(b: Barra, q: Cunha, x0: float, x1: float, sentido: int = 1) -> list[Peca]:
    """O perfil de `x0` a `x1` metros da ligação, para +X ou, com `sentido` −1, para −X, com as mesas nas retas de `q`. O U e o tubo não variam de altura."""
    if b.secao.forma == "U":
        return perfil_u(b, sentido * x0 * X, sentido * x1 * X)
    if b.secao.forma in TUBOS:
        from estructo.aco import ligacao_viga_u_e_tubo as ut
        return ut.tubo(b, x0, x1)
    baixo, cima = q.faces(x0)
    na_ponta, z = replace(b, secao=replace(b.secao, h=cima - baixo)), (baixo + cima) / 2
    return perfil_i(na_ponta, sentido * x0 * X + z * Z, sentido * x1 * X + (z + q.sobe_baixo * (x1 - x0)) * Z, Y, Z, cresce=(q.sobe_cima - q.sobe_baixo) * (x1 - x0))


def _soldas_na_ponta(p: Parametros, b: Barra, q: Cunha, x: float, na: str, prefixo: str, sentido: int = 1) -> list[Solda]:
    """`soldas_de_topo` da viga cortada a `x` metros da ligação, com a altura que ela tem ali."""
    baixo, cima = q.faces(x)
    return soldas_de_topo(p, replace(b, secao=replace(b.na_face, h=cima - baixo)), sentido * x * X + (baixo + cima) / 2 * Z, na, prefixo)


def _extremo(b: Barra, q: Cunha, x: float, sentido: int = 1, **k) -> lm.Extremo:
    """O corte a `x` metros da ligação, no meio da altura que a viga tem ali e no esquadro de X."""
    return lm.Extremo(b.nome, sentido * x * X + sum(q.faces(x)) / 2 * Z, np.diag([float(sentido), float(sentido), 1.0]), **k)


def pe_do_perfil(p: Parametros, b: Barra, pe: np.ndarray, topo: np.ndarray, na: str) -> tuple[list[Peca], list[Solda], np.ndarray, np.ndarray]:
    """(peças, filetes na peça `na`, centro de gravidade no plano, ele no corte de cima) do pilar em pé, com a alma em X e as mesas em Y. Como no 3D, o meio da seção fica no eixo:
    o U tem a alma para +Y, e a cantoneira, a quina para −X e +Y (o Y daqui é o contrário da largura da seção no 3D). Os filetes vão dos dois lados de cada chapa (D-3555)."""
    s = b.secao
    if s.forma == "I":
        abre = b.cone * float((topo - pe) @ Z)
        esquerda = -abre / 2 if b.reta == NENHUMA else 0.0                                # onde a mesa esquerda chega em cima
        centro = _no_centroide(s) * X
        return (perfil_i(b, pe, topo + esquerda * X, Y, X, MESAS_NA_BASE, b.nome, abre), soldas_de_topo(p, b, pe, na, "", X, MESAS_NA_BASE), centro,
                topo + centro + (esquerda + abre / 2) * X)
    if s.forma not in FORMAS_NA_BASE:
        raise LigacaoInvalida(f"o pilar «{b.nome}» tem de ser perfil I, H, U ou cantoneira")
    W = -Y                                                                                # a largura da seção no 3D
    costas = (s.tw - s.b) / 2 * W                                                         # o plano médio da alma, ou da aba na direção dela
    ponta, xm = s.b / 2 * W, (s.h - s.tf) / 2
    peca = lambda nome, q0, q1, t: Peca(f"{b.nome} {nome}", [_faixa(pe + q0, topo + q0, q1 - q0)], t, b.aco, lm.PERFIL, b.nome)  # noqa: E731
    solda = lambda nome, lado, q0, q1, n, perna: Solda(f"{nome}, {lado}", f"{b.nome} {nome}", na, pe + q0, pe + q1, n, perna, p.fw)  # noqa: E731
    pecas, soldas = [], []
    if s.forma == "U":
        for nome, k in zip(MESAS_NA_BASE, (1, -1)):
            pecas.append(peca(nome, k * xm * X + costas, k * xm * X + ponta, s.tf))
            soldas += [solda(nome, "por fora", k * xm * X + costas, k * xm * X + ponta, k * X, p.solda_mesa),
                       solda(nome, "por dentro", k * xm * X + costas + (s.tw / 2 + s.raio) * W, k * xm * X + ponta, -k * X, p.solda_mesa)]
        livre = s.h / 2 - s.tf - s.raio
        pecas.append(peca("alma", costas - xm * X, costas + xm * X, s.tw))
        soldas += [solda("alma", lado, costas - livre * X, costas + livre * X, k * W, p.solda_alma) for lado, k in (("por fora", -1), ("por dentro", 1))]
        cg = (s.xg - s.b / 2) * W
        return pecas, soldas, cg, topo + cg
    quina = costas - xm * X
    for nome, ate, fora, d, t, perna in ((ABAS_NA_BASE[0], s.h / 2 * X + costas, -W, X, s.tw, p.solda_alma), (ABAS_NA_BASE[1], ponta - xm * X, -X, W, s.tf, p.solda_mesa)):
        pecas.append(peca(nome, quina, ate, t))
        soldas += [solda(nome, "por fora", quina, ate, fora, perna), solda(nome, "por dentro", quina + (t / 2 + s.raio) * d, ate, -fora, perna)]
    cg = (s.xg - s.b / 2) * W + (s.yg - s.h / 2) * X
    return pecas, soldas, cg, topo + cg


def soldas_de_topo(p: Parametros, b: Barra, ponta: np.ndarray, na: str, prefixo: str, alma: np.ndarray = Z,
                   mesas: tuple[str, str] = ("mesa superior", "mesa inferior")) -> list[Solda]:
    """Filetes em volta do I cortado em `ponta` contra a face da peça `na`: por fora e por dentro das mesas e dos dois lados da alma, que tem
    a direção `alma`. Do lado recortado não há mesa, e os da alma vão até a borda dela ou a da chapa de topo, a que vier antes."""
    s, r = b.secao, []
    if s.forma == "U" or s.forma in TUBOS:
        from estructo.aco import ligacao_viga_u_e_tubo as ut
        return ut.soldas(p, b, ponta, na)
    (bs, ts), (bi, ti) = _mesas(s)
    raio, (sem_cima, sem_baixo) = s.raio, _recortada(p)
    baixo, cima = -(s.h / 2 - (ti + raio if ti else 0.0)), s.h / 2 - ts - raio
    if sem_cima or sem_baixo:
        inf, sup = (z - float(ponta @ alma) for z in _altura_da_chapa(p))
        tira_cima, tira_baixo = _tira(p)
        baixo = max(-s.h / 2 + tira_baixo, inf) if sem_baixo else baixo
        cima = min(s.h / 2 - tira_cima, sup) if sem_cima else cima
    for nome, larg, z0, k, tirada in ((mesas[0], bs, s.h / 2 - ts / 2, 1, sem_cima), (mesas[1], bi, -s.h / 2 + ti / 2, -1, sem_baixo)):
        if tirada or k < 0 and not ti:                      # o T não tem a de baixo
            continue
        c, peca = ponta + z0 * alma, f"{b.nome} {nome}"
        r.append(Solda(f"{prefixo}{nome}, por fora", peca, na, c - larg / 2 * Y, c + larg / 2 * Y, k * alma, p.solda_mesa, p.fw))
        for lado, txt in ((-1, "esquerda"), (1, "direita")):
            r.append(Solda(f"{prefixo}{nome}, por dentro, {txt}", peca, na, c + lado * (s.tw / 2 + raio) * Y, c + lado * larg / 2 * Y, -k * alma,
                           p.solda_mesa, p.fw))
    for lado, txt in ((-1, "esquerda"), (1, "direita")):
        r.append(Solda(f"{prefixo}alma, {txt}", f"{b.nome} alma", na, ponta + baixo * alma, ponta + cima * alma, lado * Y,
                       p.solda_alma, p.fw))
    return r


def _mesas(s: SecaoAco) -> tuple[tuple[float, float], tuple[float, float]]:
    """(largura, espessura) da mesa de cima e da de baixo; no T, a de baixo é a ponta da alma, sem espessura."""
    if s.forma == "T":
        return (s.b, s.tf), (s.tw, 0.0)
    return s.mesas or ((s.b, s.tf), (s.b, s.tf))


def _ate_a_parte_reta(s: SecaoAco) -> float:
    """m, da mesa à parte plana da alma: o raio do laminado ou, no perfil soldado, a perna mínima do filete da alma (NBR 8800:2024, 6.2.6.2.1), como na macro."""
    if s.forma == "U":
        return concordancia.da_secao(s)[0]                  # a tabela do U laminado não traz o raio
    return s.raio or lig.perna_minima(1000 * s.tw) / 1000


def _reta(s: SecaoAco) -> tuple[float, float]:
    """A parte reta da alma, a partir do meio da altura: (embaixo, em cima), em m."""
    (_, ts), (_, ti) = _mesas(s)
    raio = _ate_a_parte_reta(s)
    return -s.h / 2 + (ti + raio if ti else 0.0), s.h / 2 - ts - raio


def _no_centroide(s: SecaoAco) -> float:
    """m, do meio da altura ao centroide, por onde passa a força axial do pórtico."""
    return s.yg - s.h / 2 if s.mesas or s.forma == "T" else 0.0


def _face(p: Parametros) -> float:
    """x da face em que a ligação encosta."""
    s = p.pilar.secao
    if s.forma in TUBOS:
        return (s.h if p.apoio == MESA else s.b) / 2
    return s.h / 2 if p.apoio == MESA else s.tw / 2


def apoio_em_tubo(p: Parametros) -> bool:
    return p.tipo == TRELICA and p.pilar.secao.forma in TUBOS


def _aba(p: Parametros) -> float:
    """m, quanto as mesas do apoio passam da face da alma dele."""
    return (max(b for b, _ in _mesas(p.pilar.secao)) - p.pilar.secao.tw) / 2 if p.apoio != MESA else 0.0


def _meio_do_apoio(p: Parametros) -> float:
    """z do meio da viga de apoio."""
    return (p.viga.na_face.h - p.pilar.secao.h) / 2 + p.desnivel / 1000


def _caber_entre_as_mesas(p: Parametros, largura: float, o_que: str) -> None:
    """Na alma do pilar, o que encosta nela tem de caber na parte reta; na do pilar de altura variável, na altura da viga em que ele é mais estreito."""
    baixo, cima = _reta(p.pilar.secao)
    if p.pilar.cone and p.viga is not None:
        perde = abs(p.pilar.cone) * p.viga.na_face.h / 2
        baixo, cima = baixo + perde, cima - perde
    if p.apoio == ALMA and largura / 2 > min(-baixo, cima) + 1e-6:
        raise LigacaoInvalida(f"{o_que} ({1000 * largura:.0f} mm) não cabe entre as mesas do pilar: a parte reta da alma tem {1000 * (cima - baixo):.0f} mm")


def ligacao_mesas():
    """O módulo das chapas de mesa, que importa este."""
    from estructo.aco import ligacao_mesas as modulo
    return modulo


def ligacao_topo_viga():
    from estructo.aco import ligacao_topo_viga as modulo
    return modulo


def ligacao_contravento():
    from estructo.aco import ligacao_contravento as modulo
    return modulo


def ligacao_assento():
    from estructo.aco import ligacao_assento as modulo
    return modulo


def ligacao_reforcos():
    from estructo.aco import ligacao_reforcos as modulo
    return modulo


def ligacao_emendas():
    from estructo.aco import ligacao_emendas as modulo                                       # tarde: ele importa este
    return modulo


def _apoiar(p: Parametros, g: Ligacao, fim: float | None = None) -> float:
    """O perfil de apoio, preso nas duas pontas, com 1,25 altura dele para cada lado da ligação; devolve o x da face em que ela encosta. `fim`: o z em que
    ele acaba, com a ponta solta."""
    s, nome = p.pilar.secao, p.pilar.nome
    h = p.altura_chapa / 1000 if p.viga is None else max(b for b, _ in _mesas(p.viga.secao)) if p.apoio == VIGA else p.viga.na_face.h
    if p.outra is not None and p.apoio == VIGA:
        h = max(h, *(b for b, _ in _mesas(p.outra.viga.secao)))
    elif p.outra is not None:
        h = max(h, p.outra.viga.na_face.h + 2 * abs(altura_da_outra(p)))
    H = max(h + 2 * 1.25 * s.h, 0.0 if p.apoio == VIGA else 4 * s.h) / 2
    for q, dz in ((p, 0.0), *([(replace(p.outra, tipo=p.tipo, apoio=p.apoio, pilar=p.pilar), abs(altura_da_outra(p)))] if p.outra is not None else [])):
        if q.contra is not None:
            H = max(H, ligacao_contravento().altura(q) + dz + 1.25 * s.h)
    if p.tipo == ASSENTO:
        H = max(H, ligacao_assento().altura_abaixo(p) + 1.25 * s.h)
    if p.apoio == MESA:
        eixo, alma, mesas, meio = Z, X, MESAS_DO_PILAR, 0 * Z
    elif p.apoio == ALMA:
        eixo, alma, mesas, meio = Z, Y, MESAS_NA_BASE, 0 * Z
    else:
        eixo, alma, mesas, meio = Y, Z, ("mesa superior", "mesa inferior"), _meio_do_apoio(p) * Z
    largura = Y if p.apoio == MESA else X
    com_tampa = p.tipo == CHAPAS_DE_MESA and ligacao_mesas().tem_tampa(p)
    if p.viga is not None and (fim := _fim_do_pilar(p)) is not None and fim < p.viga.cunha.faces(0.0)[1] - 1e-4:
        raise LigacaoInvalida("o topo da viga passa do topo do pilar: suba o pilar até ele")
    acaba = com_tampa or fim is not None                    # a ponta do pilar fica solta
    cabo = ligacao_mesas().fim_do_pilar(p) if com_tampa else H if fim is None else min(fim, H)
    topo = meio + cabo * eixo
    g.pecas += _tubo_de_apoio(p, H, cabo) if apoio_em_tubo(p) else perfil_i(p.pilar, meio - H * eixo, topo, largura, alma, mesas, nome)
    y = largura if p.apoio == MESA else np.cross(alma, eixo)
    z = np.cross(eixo, y)
    g.extremos += [lm.Extremo(nome, topo, np.array([eixo, y, z]), True)] * (not acaba) + [lm.Extremo(nome, meio - H * eixo, np.array([-eixo, -y, z]), True)]
    if p.enrijecedores > 0 and p.viga is not None and p.apoio != VIGA:
        for onde, z0 in ligacao_mesas().alturas(p):
            (_enrijecer_a_mesa if p.apoio == MESA else _enrijecer_a_alma)(p, g, onde, z0)
        if fim is not None:                                 # rente ao topo do pilar não há onde fazer o filete de cima do enrijecedor
            g.soldas = [q for q in g.soldas if not (q.de.startswith("Enrijecedor") and q.lado[2] > 0 and _ate_onde_vai(g, q) > fim + 1e-4)]
    return _face(p)


def _ate_onde_vai(g: Ligacao, q: Solda) -> float:
    """z da borda de cima do filete na face em que ele se faz."""
    return max(q.a[2], q.b[2]) + max(q.lado[2], 0.0) * (g.peca(q.de).t / 2 + q.perna / 1000)


def _fim_do_pilar(p: Parametros) -> float | None:
    """m, do meio da viga ao fim do pilar; nada quando ele segue ou não há viga nele."""
    if p.fim_do_pilar is None or p.tipo not in COM_FIM_DO_PILAR or p.viga is None or p.apoio == VIGA or ligacao_mesas().tem_tampa(p):          # a tampa já diz onde ele acaba
        return None
    return p.viga.cunha.faces(0.0)[1] + p.fim_do_pilar / 1000


def _conferir_o_fim_do_pilar(p: Parametros, g: Ligacao) -> None:
    """Todo parafuso e toda solda que chega ao pilar tem de ter o pilar atrás (D-3265)."""
    fim = _fim_do_pilar(p)
    if fim is None:
        return
    dele = {q.nome for q in g.pecas if q.barra == p.pilar.nome}
    alto = max((q.centro[2] + lig.borda_minima(q.d) / 1000 for q in g.parafusos if dele & set(q.pecas)), default=-math.inf)
    if alto > fim + 1e-4:
        raise LigacaoInvalida(f"o pilar acaba {_inteiro(p.fim_do_pilar)} mm acima do topo da viga, e a fila de cima dos parafusos não tem o pilar atrás dela: "
                              f"tire a fila ou suba o pilar mais {math.ceil(1000 * (alto - fim) - 1e-6)} mm")
    # a chapa que se solda ao longo do pilar, e o filete por fora da mesa, que tem a perna dele no pilar
    alto = max((_ate_onde_vai(g, q) for q in g.soldas if q.na in dele and q.de not in dele), default=-math.inf)
    if alto > fim + 1e-4:
        raise LigacaoInvalida(f"o pilar acaba {_inteiro(p.fim_do_pilar)} mm acima do topo da viga, e a solda de cima não tem o pilar atrás dela: "
                              f"suba o pilar mais {math.ceil(1000 * (alto - fim) - 1e-6)} mm")


def ate_o_topo(p: Parametros, fim: float | None) -> Parametros:
    """`p` sugerida, com o pilar que acaba `fim` mm acima do topo da viga: a chapa de topo que não tem o pilar atrás da fila de cima fica sem ela,
    com as filas entre as mesas da viga (D-3265)."""
    if fim is None or p.pilar is None or p.apoio == VIGA or p.viga is None:
        return p
    p = replace(p, fim_do_pilar=float(fim))
    if p.tipo != TOPO:
        return p
    d, zs = p.furos.d, sorted({z for _y, z in p.furos.posicoes})
    topo = 1000 * p.viga.cunha.faces(0.0)[1]
    if zs[-1] + lig.borda_minima(d) <= topo + fim + 0.1:
        return p
    if p.viga.secao.forma in ("TR", "TC"):
        from estructo.aco import ligacao_viga_u_e_tubo as ut
        return ut.ate_o_topo(p, topo + fim)
    borda, entre = 5 * round(1.75 * d / 5 + 0.49), 5 * round(3 * d / 5 + 0.49)
    (fundo, alto), (tf, _) = p.viga.cunha.no_trecho(0.0, p.t_chapa / 1000), [1000 * t for _b, t in _mesas(p.viga.secao)]
    dentro = 5 * math.floor((1000 * alto - tf - borda - 10) / 5)
    ficam = [z for z in zs if z < dentro - entre + 0.1]
    if dentro - entre - entre >= max(ficam, default=-math.inf) and dentro - entre > (1000 * (fundo + alto) / 2):
        ficam.append(dentro - entre)                       # a segunda fila da mesa tracionada, no lugar da que saiu
    if not ficam:
        raise LigacaoInvalida("não cabem duas filas de parafusos na chapa de topo abaixo do topo do pilar: suba o pilar ou use a chapa simples")
    ys = sorted({y for y, _z in p.furos.posicoes})
    return replace(p, sobra_sup=5.0 * math.ceil((p.solda_mesa * 2 ** 0.5 + 5) / 5 - 1e-9), furos=replace(p.furos, posicoes=[(y, float(z)) for z in sorted({*ficam, dentro}) for y in ys]))


def chanfros_que_servem(larg: float, comp: float, raio: float) -> tuple[float, float] | None:
    """(mínimo, máximo) em mm do chanfro de um enrijecedor de `larg` × `comp` na barra de concordância `raio` (m); None quando nenhum serve. O mínimo é o de 25 mm, ou mais se
    o raio pede, ou o que couber, de 5 em 5: com cantos vivos a solda na alma sai até 45 % abaixo da do CYPE (D-3697). Sobram 20 mm de cordão."""
    cabe = 1000 * min(larg - 0.020, comp / 2 - 0.020)
    minimo = min(max(CHANFRO, 5.0 * math.ceil(200 * raio - 1e-6)), 5.0 * math.floor(cabe / 5 + 1e-6))
    return (minimo, cabe) if minimo > 0 and minimo >= 1000 * raio - 1e-3 else None


def _lados_do_apoio(p: Parametros) -> tuple[float, float]:
    """m, do tubo de apoio: a largura da face que recebe a chapa e a profundidade, na direção das barras."""
    s = p.pilar.secao
    return (s.b, s.h) if p.apoio == MESA else (s.h, s.b)


def _tubo_de_apoio(p: Parametros, H: float, cabo: float) -> list[Peca]:
    """O tubo de −H a `cabo` no eixo Z, em paredes planas no plano médio, com a chapa no meio da «face ligada»: quatro no retangular, de cantos vivos, e de 16 a 8 faces de mesma
    área no redondo, quantas deixarem lugar para a chapa e os dois filetes. A face ligada vai em tiras, para a malha pegar a flexão dela."""
    b = p.pilar
    s, ocupa = b.secao, (p.t_chapa + 2 * p.solda_alma * 2 ** 0.5) / 1000
    if s.forma == "TR":
        larga, funda = _lados_do_apoio(p)
        meia, x = (larga - s.tw) / 2, (funda - s.tw) / 2
        cabe, cantos = ocupa <= larga - 2 * max(s.raio, s.tw), [(x, -meia), (x, meia), (-x, meia), (-x, -meia)]
        nomes = "face ligada", "lateral, dir.", "face de trás", "lateral, esq."
    else:
        lado = lambda n: math.pi * (s.h - s.tw) / n  # noqa: E731
        n = next((n for n in FACES_DO_APOIO if ocupa <= lado(n)), FACES_DO_APOIO[-1])
        cabe, raio = ocupa <= lado(n), lado(n) / (2 * math.sin(math.pi / n))
        recuo = (s.h - s.tw) / 2 - raio * math.cos(math.pi / n)                 # a face ligada fica onde está a do tubo de verdade
        cantos = [(recuo + raio * math.cos((2 * k - 1) * math.pi / n), raio * math.sin((2 * k - 1) * math.pi / n)) for k in range(n)]
        nomes = "face ligada", *(f"face {k + 1}" for k in range(1, n))
    if not cabe:
        raise LigacaoInvalida(f"a chapa de {p.t_chapa:.1f} mm e os filetes não cabem na face do tubo «{b.nome}»: use chapa mais fina ou tubo mais largo".replace(".", ",", 1))
    r = []
    for k, (nome, (x0, y0), (x1, y1)) in enumerate(zip(nomes, cantos, cantos[1:] + cantos[:1])):
        q0, q1 = x0 * X + y0 * Y, x1 * X + y1 * Y
        n = max(4, 2 * math.ceil(float(np.linalg.norm(q1 - q0)) / TIRA / 2)) if k == 0 else 1
        r.append(Peca(f"{b.nome} {nome}", [_faixa(q0 + (q1 - q0) * j / n - H * Z, q0 + (q1 - q0) * (j + 1) / n - H * Z, (H + cabo) * Z) for j in range(n)], s.tw, b.aco, lm.PERFIL, b.nome))
    return r


def _enrijecedor(p: Parametros, nome: str, a: np.ndarray, c: np.ndarray, fora: np.ndarray, soldas_em, normal: np.ndarray = Z, secao: SecaoAco | None = None,
                 t: float = 0.0) -> tuple[Peca, list[Solda]]:
    """`normal`, `secao` e `t`: os da chapa, nada = a deitada no pilar, com a espessura dos enrijecedores dele. A chapa do pé `a`–`c` na alma até a borda livre, `fora`, com os dois cantos da alma chanfrados e cordões nos dois lados. `soldas_em`: a peça da
    alma, a mesa em `c` e a em `a`, cada uma com o texto do cordão."""
    q, larg, secao = p.chanfro / 1000, float(np.linalg.norm(fora)), secao or p.pilar.secao
    faces = ((1, "em cima"), (-1, "embaixo")) if abs(normal[2]) > 0.9 else ((1, "de um lado"), (-1, "do outro"))
    ao_longo, para_fora = (c - a) / np.linalg.norm(c - a), fora / larg
    if not (p.cantos_vivos and not q):
        faixa = chanfros_que_servem(larg, float(np.linalg.norm(c - a)), secao.raio)
        if faixa is None:
            raise LigacaoInvalida(f"a barra «{(p.pilar if secao is p.pilar.secao else p.viga).nome}» é estreita demais para o chanfro do enrijecedor e a solda dele: tire o enrijecedor ou troque o perfil")
        if p.chanfro > faixa[1] + 1e-3:
            raise LigacaoInvalida(f"o chanfro de {p.chanfro:.0f} mm não deixa lugar para a solda do enrijecedor: use no máximo {math.floor(faixa[1] + 1e-3)} mm")
        if p.chanfro < faixa[0] - 1e-3:
            raise LigacaoInvalida(f"o enrijecedor precisa de cantos chanfrados, para livrar a concordância do perfil: use ao menos {faixa[0]:.0f} mm de chanfro")
    pol = [a + q * ao_longo, c - q * ao_longo, c + q * para_fora, c + fora, a + fora, a + q * para_fora] if q else [a, c, c + fora, a + fora]
    (alma, onde_alma), (mesa_c, onde_c), (mesa_a, onde_a) = soldas_em
    soldas = []
    for k, face in faces:
        for na, onde, x, y in ((alma, onde_alma, a + q * ao_longo, c - q * ao_longo), (mesa_c, onde_c, c + q * para_fora, c + fora),
                               (mesa_a, onde_a, a + q * para_fora, a + fora)):
            soldas.append(Solda(f"{nome}, {onde}, {face}", nome, na, x, y, k * normal, p.solda_alma, p.fw))
    return Peca(nome, [np.array(pol)], (t or p.enrijecedores) / 1000, p.aco_chapa), soldas


def _enrijecer_a_mesa(p: Parametros, g: Ligacao, nome: str, z0: float, atras: float | None = None) -> None:
    """Duas chapas entre as mesas do pilar, uma de cada lado da alma. `atras`: x da face de dentro da outra mesa, quando a altura varia."""
    s = p.pilar.secao
    (bs, ts), (bi, ti) = _mesas(s)
    for lado, txt in ((-1, "esquerdo"), (1, "direito")):
        larg = (min(bs, bi) - s.tw) / 2
        peca = f"Enrijecedor {nome} {txt}"
        a, c, y0 = (-(s.h / 2 - ti) if atras is None else atras) * X + z0 * Z, (s.h / 2 - ts) * X + z0 * Z, lado * s.tw / 2 * Y
        chapa, soldas = _enrijecedor(p, peca, a + y0, c + y0, lado * larg * Y, (
            (f"{p.pilar.nome} alma", "na alma"), (f"{p.pilar.nome} {MESAS_DO_PILAR[0]}", "na mesa da viga"), (f"{p.pilar.nome} {MESAS_DO_PILAR[1]}", "na outra mesa")))
        g.pecas.append(chapa)
        g.soldas += soldas


def _enrijecer_a_alma(p: Parametros, g: Ligacao, nome: str, z0: float) -> None:
    """Uma chapa por trás da alma, do outro lado da viga, soldada nela e nas duas mesas do pilar."""
    s, peca = p.pilar.secao, f"Enrijecedor {nome}"
    (bs, ts), (bi, ti) = _mesas(s)
    a, c, fora = (-s.h / 2 + ti) * Y - s.tw / 2 * X + z0 * Z, (s.h / 2 - ts) * Y - s.tw / 2 * X + z0 * Z, -(min(bs, bi) - s.tw) / 2 * X
    chapa, soldas = _enrijecedor(p, peca, a, c, fora, ((_no_apoio(p), "na alma"), *((f"{p.pilar.nome} {m}", f"na {m}") for m in MESAS_NA_BASE[:2])))
    g.pecas.append(chapa)
    g.soldas += soldas


def segura_o_empenamento(tipo: str, s: SecaoAco) -> bool:
    """Se a ligação prende as mesas da barra de seção aberta: o empenamento do resto dela chega ali (D-4374). Presa só pela alma, as mesas empenam livres."""
    return s.forma in ("I", "U") and tipo in (TOPO, SOLDADA, CHAPAS_DE_MESA, EMENDA_TOPO, EMENDA_TALAS, JOELHO, CUMEEIRA, BASE)


def segue_a_viga(p: Parametros) -> bool:
    """Se a viga continua além do corte (D-4374). Na ponta recortada sem as chapas da alma só a alma chega à ligação, e solto ela leva menos carga (D-4379)."""
    return segura_o_empenamento(p.tipo, p.viga.secao) and not (any(_recortada(p)) and p.reforco <= 0)


def _ponta_da_viga(p: Parametros, g: Ligacao, x0: float, face: float, minimo: float = 0.0) -> None:
    """A viga de x0 até uma altura e meia depois do nó, ou até `minimo`, com os esforços aplicados na `distancia`. A altura da seção é a que ela tem em `face`."""
    _livrar_as_mesas(p, x0, face)
    if p.viga.sobe:
        from estructo.aco import ligacao_viga_inclinada as vi
        vi.ponta(p, g, x0, face)
        return
    recorte = p.apoio == VIGA and (p.recorte_cima > 0 or p.recorte_baixo > 0)
    depois = max(1.1 * p.viga.secao.h, 0.25, p.reforco_comprimento / 1000 + p.viga.secao.h / 2 if p.reforco > 0 else 0.0)
    x1 = max(minimo, x0 + depois) + (p.recorte_comprimento / 1000 if recorte else 0.0)
    if p.contra is not None:
        x1 = max(x1, ligacao_contravento().comprimento_na_viga(p) + p.viga.secao.h / 2)
    q, s = p.viga.cunha, p.viga.secao
    pecas = _viga_recortada(p, x0 - face, x1 - face, p.recorte_comprimento / 1000) if recorte else _trecho(p.viga, q, x0 - face, x1 - face)
    g.pecas += [replace(k, poligonos=[a + face * X for a in k.poligonos]) for k in pecas] if face else pecas
    apl = face if p.distancia is None else p.distancia / 1000
    travada = p.travada and s.forma == "U"
    for caso, (n, vy, vz, _mx, _my, mz) in p.casos.items() if travada else ():
        if max(abs(vy), abs(mz) / s.h) > DE_LADO * math.hypot(n, vz) + 1e-6:
            raise LigacaoInvalida(f"no caso «{caso}» a viga leva força para o lado (Vy ou Mz), que iria para o travamento sem conferência: desmarque «Travada contra a torção»")
    cg = (s.xg - s.b / 2) * Y if s.forma == "U" else 0 * Y         # a força corre no centro de gravidade do U (D-3521)
    centro = cg + _no_centroide(s) * Z
    e = _extremo(p.viga, q, x1 - face, aplicacao=apl * X + centro, esforcos=dict(p.casos), guia=FORA_DO_PLANO if travada else (), segue=segue_a_viga(p) and not travada)
    g.extremos.append(replace(e, origem=e.origem + face * X + centro))


def conferir_o_recorte(p: Parametros, h: float, comprimento: float) -> None:
    """O recorte de `comprimento` metros a partir da ponta da viga, com a altura `h` que ela tem ali, tira a mesa inteira, deixa alma e aceita o raio do canto."""
    (_, ts), (_, ti) = _mesas(p.viga.secao)
    cima, baixo = p.recorte_cima / 1000, p.recorte_baixo / 1000
    if not cima and not baixo:
        return
    for corte, t, onde in ((cima, ts, "de cima"), (baixo, ti, "de baixo")):
        if 0 < corte < t - 1e-6:
            raise LigacaoInvalida(f"o recorte {onde} ({1000 * corte:.0f} mm) tem de tirar a mesa inteira da viga, de {1000 * t:.1f} mm".replace(".", ","))
    if cima + baixo > h - 0.060:
        raise LigacaoInvalida("os recortes tiram quase toda a alma da viga")
    if comprimento < 0.005:
        raise LigacaoInvalida("o recorte tem de passar da ponta da viga: aumente o comprimento dele")
    raio = p.recorte_raio / 1000
    if raio and (raio > min(q - t for q, t in ((cima, ts), (baixo, ti)) if q) + 1e-6 or raio > comprimento - 0.005):
        raise LigacaoInvalida(f"o raio de {p.recorte_raio:.0f} mm não cabe no canto do recorte: ele vai no máximo até a mesa da viga, na altura, e até a ponta dela, no comprimento")


def _viga_recortada(p: Parametros, x0: float, x1: float, xr: float) -> list[Peca]:
    """O I de x0 a x1 sem a mesa e o pedaço de alma que o recorte tira, de x0 a xr, com os cantos de dentro no raio pedido. A borda do
    recorte corre paralela à mesa que ele tira, como a macro do modelo o faz."""
    s, nome, q = p.viga.secao, p.viga.nome, p.viga.cunha
    (_, ts), (_, ti) = _mesas(s)
    cima, baixo = p.recorte_cima / 1000, p.recorte_baixo / 1000
    conferir_o_recorte(p, min(s.h, float(np.diff(q.faces(xr))[0])), xr - x0)
    if xr > x1 - 0.20:
        raise LigacaoInvalida("o recorte é comprido demais para o trecho da análise")
    raio = p.recorte_raio / 1000

    def canto(z: float, sinal: int) -> list[tuple[float, float]]:
        """Da ponta para dentro, o canto na altura `z`; `sinal` diz para que lado fica a mesa."""
        voltas = np.linspace(0, np.pi / 2, 7)
        return [(xr - raio + raio * math.sin(v), z + sinal * raio * (1 - math.cos(v))) for v in voltas] if raio else [(xr, z)]
    inteira, menores = ([k for k in _trecho(p.viga, q, de, x1) if not k.nome.endswith(" alma")] for de in (x0, xr))        # as mesas
    zs, zi = lambda x: q.faces(x)[1] - ts / 2, lambda x: q.faces(x)[0] + ti / 2
    topo, fundo = q.faces(xr)[1] - cima, q.faces(xr)[0] + baixo
    c = [(x0, q.faces(x0)[1] - cima if cima else zs(x0)), *([(x0, q.faces(x0)[0] + baixo), *canto(fundo, -1), (xr, zi(xr))] if baixo else [(x0, zi(x0))]), (x1, zi(x1)), (x1, zs(x1)),
         *([(xr, zs(xr)), *canto(topo, 1)[::-1]] if cima else [])]
    alma = Peca(f"{nome} alma", [np.array([x * X + y_da_alma(s) * Y + z * Z for x, z in c])], s.tw, p.viga.aco, lm.PERFIL, nome)
    mesas = [menores[0] if cima else inteira[0], *([menores[1] if baixo else inteira[1]] if ti else [])]
    return [alma, *mesas] if s.forma == "U" else [*mesas, alma]


def _altura_livre(p: Parametros) -> tuple[float, float]:
    """(z de baixo, z de cima), em m, em que a chapa ou a cantoneira cabe na alma da viga, na largura toda dela, e na do apoio."""
    (_, ts), (_, ti) = _mesas(p.viga.na_face)
    fundo, topo = p.viga.cunha.no_trecho(0.0, (p.t_chapa if p.viga.sobe else p.largura_chapa) / 1000)
    raio = _ate_a_parte_reta(p.viga.na_face)
    baixo, cima = fundo + (ti + raio if ti else 0.0), topo - ts - raio
    if p.apoio == VIGA:
        m, (b2, c2) = _meio_do_apoio(p), _reta(p.pilar.secao)
        tira_cima, tira_baixo = _tira(p)
        baixo, cima = max(baixo, fundo + tira_baixo, m + b2), min(cima, topo - tira_cima, m + c2)
    return baixo, cima


def _conferir_altura(p: Parametros, o_que: str) -> None:
    baixo, cima = _altura_livre(p)
    z, h = p.chapa_z / 1000, p.altura_chapa / 2000
    if z - h < baixo - 1e-6 or z + h > cima + 1e-6:
        if p.apoio == VIGA or p.chapa_z:
            raise LigacaoInvalida(f"{o_que} sai da parte reta das almas, que vai de {1000 * baixo:.0f} a {1000 * cima:.0f} mm do meio da viga")
        raise LigacaoInvalida(f"{o_que} é mais alta que a parte reta da alma da viga")


def _recortada(p: Parametros) -> tuple[bool, bool]:
    """Se a mesa de cima e a de baixo da viga saem no recorte."""
    return p.apoio == VIGA and p.recorte_cima > 0, p.apoio == VIGA and p.recorte_baixo > 0


def _tira(p: Parametros) -> tuple[float, float]:
    """m, a prumo: o que o recorte tira em cima e embaixo. As medidas dele são no esquadro da viga."""
    k = math.hypot(1.0, p.viga.sobe) / 1000
    return p.recorte_cima * k, p.recorte_baixo * k


def _livrar_as_mesas(p: Parametros, x0: float, face: float) -> None:
    """A viga não pode bater nas mesas da que a apoia."""
    if p.apoio != VIGA:
        return
    a, m, inclina = p.pilar.secao, _meio_do_apoio(p), abs(p.pilar.cone) * max(b for b, _ in _mesas(p.viga.secao)) / 2
    xr, (tira_cima, tira_baixo) = face + p.recorte_comprimento / 1000, _tira(p)
    for (b, t), sinal, corte, onde in zip(_mesas(a), (1, -1), (p.recorte_cima, p.recorte_baixo), ("de cima", "de baixo")):
        z0, z1 = sorted((m + sinal * a.h / 2, m + sinal * (a.h / 2 - t)))
        z0, z1 = z0 - inclina, z1 + inclina
        fundo, topo = p.viga.cunha.por_fora(x0 - face, max(x0, b / 2) - face)
        cheia = not corte or xr < b / 2 - 1e-6                          # a mesa do apoio alcança a parte inteira da viga
        topo -= 0.0 if cheia and sinal > 0 else tira_cima
        fundo += 0.0 if cheia and sinal < 0 else tira_baixo
        if x0 < b / 2 - 1e-6 and fundo < z1 - 1e-6 and topo > z0 + 1e-6:
            raise LigacaoInvalida(f"a viga bate na mesa {onde} da viga de apoio: aumente o recorte {onde} ou o comprimento dele")


def _altura_da_chapa(p: Parametros) -> tuple[float, float]:
    """(z de baixo, z de cima) da chapa de topo, em m."""
    fundo, topo = _faces_na_chapa(p)
    return fundo - p.sobra_inf / 1000, topo + p.sobra_sup / 1000


def _faces_na_chapa(p: Parametros) -> tuple[float, float]:
    """(z de baixo, z de cima) da viga onde ela encosta na chapa de topo, em m."""
    return p.viga.cunha.faces(p.t_chapa / 1000)


def _alma_do_apoio(p: Parametros, meia: float) -> tuple[float, float]:
    """(z de baixo, z de cima), em m, da parte reta da alma da viga de apoio em `meia` metros para cada lado; na altura variável, a mais apertada."""
    m, (baixo, cima), perde = _meio_do_apoio(p), _reta(p.pilar.secao), abs(p.pilar.cone) * meia
    return m + baixo + perde, m + cima - perde


def _conferir_chapa_de_topo(p: Parametros) -> None:
    """Do lado em que a viga tem mesa a chapa a cobre; na alma da viga de apoio, a chapa fica na parte reta dela."""
    inf, sup = _altura_da_chapa(p)
    for sobra, tirada, onde in zip((p.sobra_sup, p.sobra_inf), _recortada(p), ("cima", "baixo")):
        if sobra < 0 and not tirada:
            raise LigacaoInvalida(f"a chapa de topo acaba antes da mesa de {onde} da viga, que se solda nela: aumente a sobra ou recorte a mesa")
        if p.apoio == VIGA and not tirada and sobra < (perna := p.solda_mesa * 2 ** 0.5) - 0.05:
            raise LigacaoInvalida(f"a sobra da chapa de topo em {onde} é menor que a perna de {perna:.0f} mm da solda por fora da mesa: aumente a sobra ou recorte a mesa")
    if p.apoio != VIGA or ligacao_topo_viga().frontal(p):
        return
    if sup - inf < 0.040:
        raise LigacaoInvalida("a chapa de topo tem de ter ao menos 40 mm de altura: aumente as sobras")
    fundo, topo = _faces_na_chapa(p)
    tira_cima, tira_baixo = _tira(p)
    if any(_recortada(p)) and min(sup, topo - tira_cima) - max(inf, fundo + tira_baixo) < 0.040:
        raise LigacaoInvalida("a chapa de topo tem de pegar ao menos 40 mm da alma que sobra no recorte: aumente as sobras ou diminua o recorte")
    centro, largura = na_chapa(p.viga.secao)
    baixo, cima = _alma_do_apoio(p, abs(centro) + largura / 2 + p.sobra_lat / 1000)
    if inf < baixo - 1e-6 or sup > cima + 1e-6:
        raise LigacaoInvalida(f"a chapa de topo sai da parte reta da alma da viga de apoio: a sobra vai no máximo a {_inteiro(1000 * (cima - topo))} mm em cima e a "
                              f"{_inteiro(1000 * (fundo - baixo))} mm embaixo; negativa, a chapa acaba antes da mesa recortada")


def _inteiro(x: float) -> int:
    """Para baixo: o maior valor em mm que ainda serve."""
    return math.floor(x + 1e-6)


def _chapa_de_topo(p: Parametros, nome: str, x: float, faces: tuple[float, float]) -> Peca:
    """`faces`: (z de baixo, z de cima) das vigas soldadas nela; as sobras contam delas."""
    s = p.viga.secao
    centro, largura = na_chapa(s)
    b, c = largura / 2 + p.sobra_lat / 1000, centro * Y
    inf, sup = faces[0] - p.sobra_inf / 1000, faces[1] + p.sobra_sup / 1000
    return Peca(nome, [_faixa(x * X + c - b * Y + inf * Z, x * X + c + b * Y + inf * Z, (sup - inf) * Z)], p.t_chapa / 1000, p.aco_chapa)


ABAS_COMERCIAIS = (50.8, 63.5, 76.2, 88.9, 101.6, 127.0, 152.4, 203.2)                  # cantoneiras de abas iguais
ANGULO_DA_METADE = (45.0, 135.0)                             # graus com a perpendicular à outra metade do banzo; 90 = na mesma reta
VAO = 2.0                                                   # m, trecho das barras da treliça que não pode cruzar o das outras
FAIXA = 0.010                                               # m, elementos na dobra da cantoneira
CHAPAS_COMERCIAIS = (6.3, 8.0, 9.5, 12.5, 16.0, 19.0, 22.4, 25.0, 31.5, 37.5)


def _chapa(t: float) -> float:
    return next((c for c in CHAPAS_COMERCIAIS if c >= t - 0.05), CHAPAS_COMERCIAIS[-1])


def sugerir(tipo: str, viga: Barra, pilar: Barra | None = None, d_max: float = 22.2, diagonais: list[Diagonal] | None = None,
            apoio: str = MESA, desnivel: float = 0.0, dentro: bool = False, mesa_de_baixo: bool = False, cone_outro: float | None = None,
            mesas: Mesas | None = None, assento: Assento | None = None, emenda: Emenda | None = None, reforcos: Reforcos | None = None,
            na_viga: NaViga | None = None, banzo_acaba: bool = False) -> Parametros:
    """Ponto de partida para os perfis: medidas usuais de chapas, furos e pernas. Não é dimensionamento; quem decide é o cálculo. `mesas`, `assento`,
    `emenda`, `reforcos` e `na_viga`: de onde saem as escolhas deles."""
    if tipo in DE_PORTICO:
        from estructo.aco import ligacao_portico
        return ligacao_portico.sugerir(tipo, viga, pilar, mesa_de_baixo=mesa_de_baixo)
    if tipo in (EMENDA_PILAR, EMENDA_L):
        return ligacao_emendas().sugerir(tipo, viga, pilar, emenda, d_max)
    if tipo == BASE:
        p = _sugerir_base(pilar)
        if reforcos is not None and reforcos.nervuras:
            ligacao_reforcos().sugerir_na_base(p, reforcos.nervuras)
        return p
    if tipo == CANTO:
        from estructo.aco import ligacao_canto
        return ligacao_canto.sugerir(viga, pilar, diagonais or [])
    _recusar_o_t(tipo, viga)
    if mesa_de_baixo and pilar is not None and apoio == MESA:
        p = sugerir(tipo, viga, _virado(pilar), d_max, diagonais, apoio, desnivel, dentro, mesas=mesas, assento=assento)
        return replace(p, pilar=pilar, mesa_de_baixo=True) if p.pilar is not None else p
    if tipo == CHAPAS_DE_MESA:
        return ligacao_mesas().sugerir(viga, pilar, d_max, *((mesas.como, mesas.tampa > 0) if mesas is not None else ()))
    if tipo in (ASSENTO, SOBRE):
        return ligacao_assento().sugerir(tipo, viga, pilar, assento, apoio if apoio in APOIOS_DO_TIPO[tipo] else APOIOS_DO_TIPO[tipo][0], d_max)
    if tipo == TRELICA:
        return _sugerir_trelica(pilar, diagonais or [], apoio, banzo_acaba)
    if tipo in (EMENDA_TOPO, EMENDA_TALAS):
        pilar = None
    s = viga.secao
    p = Parametros(tipo=tipo, viga=viga, pilar=pilar, apoio=apoio, desnivel=desnivel, dentro=dentro, cone_outro=cone_outro if tipo in EMENDAS else None)
    if reforcos is not None and tipo == CHAPA_SIMPLES:
        ligacao_reforcos().sugerir_na_simples(p, reforcos)
    if apoio == VIGA and not (p.reforcos and p.reforcos.mesa_a_mesa):
        _sugerir_recortes(p)
    passa = ligacao_reforcos().passa_das_mesas(p)
    na_mesa, entre_as_mesas = pilar is not None and apoio == MESA, 1000 * (_reta(pilar.secao)[1] - _reta(pilar.secao)[0]) if apoio == ALMA else math.inf
    h, tf, tw = 1000 * s.h, 1000 * max(t for _, t in _mesas(s)), 1000 * s.tw
    b = 1000 * (s.b if s.forma == "T" else min(b for b, _ in _mesas(s)))                 # a furação serve às duas mesas
    alma = max(1000 * (s.tw / 2 + s.raio), 1000 * (pilar.secao.tw / 2 + pilar.secao.raio) if na_mesa else 0)
    ligada = 1000 * _mesas(pilar.secao)[0][0] if na_mesa else 0.0
    largura = min(b, ligada) if na_mesa else min(b, entre_as_mesas)
    for d in (22.2, 19.05, 15.9, 12.7):                                                  # o maior que cabe na mesa
        if d > d_max:
            continue
        gabarito = max(5 * round(0.55 * largura / 5), 2 * 5 * round((alma + 0.9 * d + 4) / 5 + 0.49))
        if d <= (15.9 if h < 230 else 19.05 if h < 450 else 22.2) and gabarito + 2 * lig.borda_minima(d) <= largura:
            break
    borda = 5 * round(1.75 * d / 5 + 0.49)
    entre = 5 * round(3 * d / 5 + 0.49)
    p.t_chapa, p.solda_mesa, p.solda_alma = 16.0, _perna_da_mesa(s) / 2 ** 0.5, max(5.0, round(0.7 * tw)) / 2 ** 0.5
    p.largura_chapa = 10.0 + 2 * borda + 5 + (1000 * _aba(p) if passa else 0.0) + (30.0 if tipo == CANTONEIRAS else 0.0)
    if tipo == TOPO and apoio == VIGA and na_viga is not None:
        p.na_viga, p.chanfro = na_viga, max(CHANFRO, 5.0 * math.ceil(200 * max(viga.secao.raio, pilar.secao.raio) - 1e-9))
    if s.forma in TUBOS:                                                                    # um cordão só por parede: a perna que a acompanha na tração
        p.solda_mesa = p.solda_alma = _perna_da_mesa(s) / 2 ** 0.5
    u_ou_tubo = s.forma == "U" or s.forma in TUBOS
    if tipo == TOPO and u_ou_tubo:
        from estructo.aco import ligacao_viga_u_e_tubo as ut
        p = ut.furar(p, d_max)
        if apoio == VIGA:
            return p
    elif tipo == TOPO and apoio == VIGA:
        if na_viga is not None and na_viga.como == ligacao_topo_viga().FRONTAL:
            ligacao_topo_viga().sugerir_frontal(p, d, float(gabarito))
            return p
        _sugerir_chapa_na_viga(p, Furacao(d), float(gabarito))
        if len({z for _, z in p.furos.posicoes}) < 2:                                       # chapa baixa: parafuso menor
            if d <= 12.7:
                raise LigacaoInvalida("não cabem duas filas de parafusos na chapa de topo: mude o desnível ou use a chapa simples")
            return sugerir(tipo, viga, pilar, d - 0.1, None, apoio, desnivel, na_viga=na_viga)
        return p
    baixo, cima = (1000 * z for z in _altura_livre(p)) if pilar is not None else _alma_na_emenda(p, h, tf)
    fora_do_meio = apoio == VIGA or s.forma == "T"                                         # a parte reta da alma não é simétrica
    reta, topo = cima - baixo if fora_do_meio else 2 * min(-baixo, cima), viga.cunha
    if tipo in (TOPO, EMENDA_TOPO) and not u_ou_tubo:
        p.t_chapa = _chapa(0.8 * d)
        p.sobra_sup, p.sobra_inf, p.sobra_lat = 2 * borda + 10.0, 20.0, max(0.0, min(10.0, 5.0 * ((entre_as_mesas - b) // 10) if apoio == ALMA else 10.0))
        (fundo, _), (_, cima) = topo.no_trecho(0.0, p.t_chapa / 1000), topo.por_fora(0.0, p.t_chapa / 1000)
        dentro = 5 * round((1000 * min(-fundo, topo.no_trecho(0.0, p.t_chapa / 1000)[1]) - tf - borda - 10) / 5)
        zs = [-dentro, dentro, 5 * round((1000 * cima + borda + 10) / 5)]
        if viga.sobe:                                                                       # a mesa inclinada chega mais perto da porca
            fundo, cima = bordas_na_chapa(p)
            longe, perto = max(-fundo, cima) + _avanco(viga, d), min(-fundo, cima) - _avanco(viga, d)
            dentro = 5 * round((perto - 1000 * max(t for _, t in _mesas(viga.na_face)) - borda - 10) / 5)
            zs = [-dentro, dentro, 5 * round((longe + borda + 10) / 5)]
            p.sobra_sup, sobra_inf = (2 * borda + 10 + 5.0 * math.ceil((longe - x) / 5 - 1e-6) for x in (cima, -fundo))
        if 2 * dentro < entre:
            zs = zs[2:] + [-zs[2]]
            p.sobra_inf = sobra_inf if viga.sobe else p.sobra_sup
        p.furos = Furacao(d, posicoes=[(y, z) for z in zs for y in (-gabarito / 2, gabarito / 2)])
    elif tipo in (CHAPA_SIMPLES, EMENDA_TALAS, CANTONEIRAS):
        n = max(1, min(6, int((reta - 2 * borda - 5) // entre) + 1))
        zs = [entre * (k - (n - 1) / 2) for k in range(n)]
        p.altura_chapa = (n - 1) * entre + 2 * borda
        p.t_chapa = _chapa(max(tw, 6.3) if tipo == CHAPA_SIMPLES else max(0.6 * tw, 6.3))
        p.largura_chapa = 10.0 + 2 * borda + 5
        x = borda if tipo == EMENDA_TALAS else 10.0 + borda
        if passa:                                                                           # a chapa passa das mesas do apoio
            x = 5.0 * math.ceil((1000 * _aba(p) + x) / 5 - 1e-9)
            p.largura_chapa = x + borda + 5
        if fora_do_meio:                                                                    # no meio da viga ou o mais perto dele que o recorte ou a mesa deixa
            de, ate = baixo + p.altura_chapa / 2, cima - p.altura_chapa / 2
            p.chapa_z = 5.0 * math.ceil(de / 5 - 1e-9) if de > 0 else min(0.0, 5.0 * math.floor(ate / 5 + 1e-9))
            zs = [z + p.chapa_z for z in zs]
        p.furos = Furacao(d, posicoes=[(float(x), z) for z in zs])
        if tipo == CANTONEIRAS:
            y = 5 * round((tw / 2 + max(x, p.t_chapa + 1.67 * d + 1)) / 5 + 0.49)
            if 2 * (y + lig.borda_minima(d)) > (ligada if na_mesa else entre_as_mesas) and d > 12.7:       # apoio estreito: parafuso menor
                return sugerir(tipo, viga, pilar, d - 0.1, None, apoio, desnivel)
            aba = max(x, y - tw / 2) + lig.borda_minima(d)
            p.largura_chapa = next((a for a in ABAS_COMERCIAIS if a >= aba), ABAS_COMERCIAIS[-1])
            p.furos_mesa = Furacao(d, posicoes=[(float(k * y), z) for z in zs for k in (-1, 1)])
        if tipo == EMENDA_TALAS:
            p.t_tala = _chapa(tf)
            p.furos_mesa = Furacao(d, posicoes=[(float(x), y) for x in (borda, borda + entre, borda + 2 * entre) for y in (-gabarito / 2, gabarito / 2)])
    if tipo in (TOPO, SOLDADA):
        p.enrijecedores = _chapa(0.8 * tf)
    p.chanfro = CHANFRO if pilar is None else max(CHANFRO, 5.0 * math.ceil(200 * pilar.secao.raio - 1e-9))
    if p.reforcos is not None:                              # com a espessura da chapa já escolhida
        ligacao_reforcos().sugerir_na_simples(p, p.reforcos)
    if pilar is not None:
        s = pilar.secao
        (bs, ts), (bi, ti) = _mesas(s)
        serve = chanfros_que_servem((min(bs, bi) - s.tw) / 2, s.h - ts - ti, s.raio)
        p.chanfro = serve[0] if serve else p.chanfro
    return p


def _sugerir_chapa_na_viga(p: Parametros, furos: Furacao, gabarito: float) -> None:
    """Chapa de topo na alma de outra viga: da largura da viga e fina, para girar com ela; na altura, até a borda da alma no lado recortado e 15 mm além da
    mesa no outro, se couber: as medidas da macro do modelo (D-3337). As filas ficam na parte reta da alma."""
    d, (de, ate) = furos.d, (1000 * z for z in _alma_do_apoio(p, max(b for b, _ in _mesas(p.viga.secao)) / 2))
    cabe = lambda q: 5.0 * math.floor(q / 5 + 1e-9)  # noqa: E731
    sobra = lambda recorte, livre: cabe(min(-recorte, livre)) if recorte else max(0.0, min(15.0, cabe(livre)))  # noqa: E731
    p.t_chapa, p.sobra_lat = _chapa(max(9.5, (0.5 if p.na_viga is None else 0.8) * d, 1000 * p.viga.secao.tw)), 0.0
    fundo, topo = (1000 * z for z in _faces_na_chapa(p))
    tira_cima, tira_baixo = (1000 * z for z in _tira(p))
    p.sobra_sup, p.sobra_inf = sobra(tira_cima, ate - topo), sobra(tira_baixo, fundo - de)
    if p.na_viga is not None:
        ligacao_topo_viga().sugerir_compensada(p)
    de, ate = _filas_na_chapa(p, d)
    entre = 5 * round(3 * d / 5 + 0.49)
    n = max(1, min(6, int((ate - de) // entre) + 1))
    meio = 5 * round((de + ate) / 10)
    zs = [meio + entre * (k - (n - 1) / 2) for k in range(n)]
    if p.na_viga is not None:                               # leva momento: as filas de fora o mais perto que dá das chapas de compensação
        de, ate = 5.0 * math.ceil(de / 5 - 1e-9), 5.0 * math.floor(ate / 5 + 1e-9)
        n = min(n, 3)
        zs = [de + (ate - de) * k / (n - 1) for k in range(n)] if n > 1 else [meio]
    p.furos = replace(furos, posicoes=[(y, z) for z in zs for y in (-gabarito / 2, gabarito / 2)])


def _filas_na_chapa(p: Parametros, d: float) -> tuple[float, float]:
    """mm, a primeira e a última altura em que cabe uma fila na chapa de topo ligada à alma de outra viga."""
    borda = 5 * round(1.75 * d / 5 + 0.49)
    (baixo, cima), (inf, sup) = _altura_livre(p), _altura_da_chapa(p)
    de, ate = 1000 * max(baixo, inf) + borda, 1000 * min(cima, sup) - borda
    if ligacao_topo_viga().compensada(p):
        livre = ligacao_topo_viga().faixa_livre(p, d)
        de, ate = max(de, livre[0]), min(ate, livre[1])
    return de, ate


def _alma_na_emenda(p: Parametros, h: float, tf: float) -> tuple[float, float]:
    """mm: a faixa reta da alma que a tala encontra nos dois lados, com 200 mm para cada um."""
    raio, perde = 1000 * _ate_a_parte_reta(p.viga.secao), 200.0 * max(abs(p.viga.cunha.sobe_cima), abs(p.viga.cunha.sobe_baixo), abs(cunha_de_la(p).sobe_cima), abs(cunha_de_la(p).sobe_baixo))
    return tf + raio + perde - h / 2, h / 2 - tf - raio - perde


def sugerir_outra(p: Parametros, viga: Barra | None = None, desnivel: float | None = None) -> Parametros:
    """`p` com a viga do outro lado. A ligação dela é a mesma, quando o perfil e a altura são os mesmos; senão, a usual da viga, com os parafusos que
    atravessam a alma do apoio no lugar dos de `p`. Dos de `p` saem as filas que bateriam nas mesas da outra viga."""
    if p.tipo == JOELHO:
        from estructo.aco import ligacao_portico
        return ligacao_portico.sugerir_outra(p, viga, p.desnivel if desnivel is None else desnivel)
    viga, desnivel = viga or p.viga, p.desnivel if desnivel is None else desnivel
    casos = {c: (0.0,) * (6 + len(p.diagonais)) for c in p.casos}
    igual = (viga.secao, viga.cunha) == (p.viga.secao, p.viga.cunha) and desnivel == p.desnivel and not (p.apoio == MESA and p.pilar.secao.mesas)
    p = replace(p, outra=None, enrijecedores=0.0 if p.apoio == ALMA else p.enrijecedores, reforcos=(p.reforcos and replace(p.reforcos, atras=0.0)) or None,
                na_viga=p.na_viga and replace(p.na_viga, atras=False))          # a outra viga fica no lugar da nervura de trás
    if igual:
        o = replace(p, viga=viga, distancia=None, furos=replace(p.furos, posicoes=list(p.furos.posicoes)), furos_mesa=replace(p.furos_mesa, posicoes=list(p.furos_mesa.posicoes)), mesas=p.mesas and replace(p.mesas), reforcos=p.reforcos and replace(p.reforcos), na_viga=p.na_viga and replace(p.na_viga), contra=copy.deepcopy(p.contra), diagonais=copy.deepcopy(p.diagonais))
    else:
        casos = {c: (0.0,) * 6 for c in casos}              # o contraventamento de lá se sugere à parte
        na_alma = p.apoio != MESA and (p.tipo == TOPO and not ligacao_topo_viga().frontal(p) or p.tipo == CANTONEIRAS and not p.solda_no_apoio)
        o = sugerir(p.tipo, viga, p.pilar, (p.furos_mesa if p.tipo == CANTONEIRAS else p.furos).d if na_alma else 22.2, None, p.apoio, desnivel, p.dentro, na_outra_mesa(p), mesas=p.mesas, reforcos=p.reforcos, na_viga=p.na_viga)
        o = replace(ate_o_topo(o, None if p.fim_do_pilar is None else p.fim_do_pilar + desnivel - p.desnivel), fim_do_pilar=None)
        o.mesa_de_baixo = False
        o.enrijecedores = p.enrijecedores and o.enrijecedores
        o.solda_na_viga, o.solda_no_apoio = p.solda_na_viga, p.solda_no_apoio
        dz = 1000 * altura_da_outra(replace(p, outra=o))
        if na_alma:
            p = (_casar_cantoneiras if p.tipo == CANTONEIRAS else _casar_chapas_na_viga if p.apoio == VIGA else _casar_chapas_de_topo)(p, o, dz)
        elif p.apoio == MESA:
            _livrar_dos_enrijecedores(p, o, dz)
    o.casos = casos
    return replace(p, outra=o)


def _meio_das_mesas(s: SecaoAco, dz: float = 0.0) -> list[tuple[float, float]]:
    """(altura, espessura) de cada mesa, em mm, com o meio da viga em `dz`."""
    (_, ts), (_, ti) = _mesas(s)
    return [(dz + 500 * (s.h - ts), 1000 * ts), (dz - 500 * (s.h - ti), 1000 * ti)]


def _avanco(b: Barra, d: float) -> float:
    """mm, quanto a mesa da viga inclinada sobe ou desce ao longo da porca e da ponta do parafuso `d`."""
    return 1.6 * d * abs(b.sobe)


def _mesas_junto_da_porca(p: Parametros, dz: float = 0.0) -> list[tuple[float, float]]:
    """`_meio_das_mesas` da viga de `p` ao longo da porca que fica na chapa de topo dela: na inclinada, a faixa a prumo que cada mesa ocupa ali."""
    if not p.viga.sobe:
        return _meio_das_mesas(p.viga.secao, dz)
    anda = _avanco(p.viga, p.furos.d)
    meio = dz + p.viga.sobe * p.t_chapa + math.copysign(anda / 2, p.viga.sobe)
    return [(z, t + anda) for z, t in _meio_das_mesas(p.viga.na_face, meio)]


def bordas_na_chapa(p: Parametros) -> tuple[float, float]:
    """mm, do eixo da viga ao fundo e ao topo dela, de onde contam as sobras da chapa de topo."""
    if p.viga.sobe:
        fundo, topo = p.viga.cunha.faces(p.t_chapa / 1000)
        return 1000 * fundo, 1000 * topo
    return -500 * p.viga.secao.h, 500 * p.viga.secao.h


def _livre_de(z: float, d: float, chapas) -> bool:
    """A cabeça ou a porca em `z` não toca as chapas horizontais (altura, espessura), com 2 mm de sobra."""
    return all(abs(z - q) >= 0.866 * d + t / 2 + 2 for q, t in chapas)


def _ao_encontro(p: Parametros, serve) -> Parametros:
    """`p` com as cantoneiras no lugar mais perto do delas, de 5 em 5 mm, em que uma fila `serve` à viga baixa do outro lado; o mesmo `p` se não há (D-4200)."""
    baixo, cima = (1000 * z for z in _altura_livre(p))
    meia, zs = p.altura_chapa / 2, {z for _, z in p.furos_mesa.posicoes}
    anda = next((k * 5.0 * sinal for k in range(1, 400) for sinal in (1, -1) if baixo - 1e-6 <= p.chapa_z + k * 5.0 * sinal - meia
                 and p.chapa_z + k * 5.0 * sinal + meia <= cima + 1e-6 and any(serve(z + k * 5.0 * sinal) for z in zs)), 0.0)
    levado = lambda f: replace(f, posicoes=[(x, z + anda) for x, z in f.posicoes])  # noqa: E731
    return replace(p, chapa_z=p.chapa_z + anda, furos=levado(p.furos), furos_mesa=levado(p.furos_mesa))


def _casar_cantoneiras(p: Parametros, o: Parametros, dz: float) -> Parametros:
    """As filas de `p` que cabem na outra viga e, com o mesmo passo, as que ainda cabem além delas."""
    baixo, cima = (1000 * z for z in _altura_livre(o))
    d = p.furos_mesa.d
    borda = 5 * round(1.75 * d / 5 + 0.49)
    cabe = lambda z: baixo + borda - 1e-6 <= z <= cima - borda + 1e-6  # noqa: E731
    if not any(cabe(z - dz) for _, z in p.furos_mesa.posicoes):
        p = _ao_encontro(p, lambda z: cabe(z - dz))
    daqui = sorted({z - dz for _, z in p.furos_mesa.posicoes})
    passo = min((b - a for a, b in zip(daqui, daqui[1:])), default=5 * round(3 * d / 5 + 0.49))
    zs = [z for z in daqui if cabe(z)]
    if not zs:
        raise LigacaoInvalida("nenhuma fila de parafusos desta viga cabe na alma da do outro lado: mude o desnível ou a altura das cantoneiras")
    while len(zs) < 6 and cabe(zs[0] - passo):
        zs.insert(0, zs[0] - passo)
    while len(zs) < 6 and cabe(zs[-1] + passo):
        zs.append(zs[-1] + passo)
    o.altura_chapa, o.chapa_z = zs[-1] - zs[0] + 2 * borda, (zs[0] + zs[-1]) / 2
    x = max(min(x for x, _ in q.furos.posicoes) for q in (o, p))          # o parafuso é o de `p`, e a borda da alma até ele também
    ys = sorted({y for y, _ in p.furos_mesa.posicoes})
    o.furos = replace(p.furos, posicoes=[(x, z) for z in zs])
    o.furos_mesa = replace(p.furos_mesa, posicoes=[(y, z) for z in zs if _livre_de(z, d, _meio_das_mesas(p.viga.secao, -dz)) for y in ys])
    ficam = [(y, z) for y, z in p.furos_mesa.posicoes if _livre_de(z, d, _meio_das_mesas(o.viga.secao, dz))]
    if not ficam or not o.furos_mesa.posicoes:
        raise LigacaoInvalida("os parafusos na alma do apoio batem nas mesas da viga do outro lado: mude o desnível")
    aba = max(x, ys[-1] - 500 * o.viga.secao.tw) + lig.borda_minima(d)
    o.largura_chapa = max(o.largura_chapa, next((a for a in ABAS_COMERCIAIS if a >= aba), ABAS_COMERCIAIS[-1]))
    return replace(p, furos_mesa=replace(p.furos_mesa, posicoes=ficam))


def _casar_chapas_de_topo(p: Parametros, o: Parametros, dz: float) -> Parametros:
    """Na chapa da outra viga, os furos de `p` que ela cobre e os dela que a de `p` não cobre."""
    d, borda, (fundo, topo), (baixo, cima) = p.furos.d, 5 * round(1.75 * p.furos.d / 5 + 0.49), bordas_na_chapa(o), bordas_na_chapa(p)
    ys = sorted({y for y, _ in p.furos.posicoes})
    inf, sup = baixo - p.sobra_inf - dz, cima + p.sobra_sup - dz
    ficam = [(y, z) for y, z in p.furos.posicoes if _livre_de(z, d, _mesas_junto_da_porca(o, dz))]
    daqui = sorted({z - dz for _, z in ficam})
    for z in daqui:                                         # a fila que pega a borda da outra chapa entra nela
        if topo < z < topo + o.sobra_sup + d:
            o.sobra_sup = max(o.sobra_sup, z + borda - topo)
        elif fundo - o.sobra_inf - d < z < fundo:
            o.sobra_inf = max(o.sobra_inf, fundo - z + borda)
    zs = [z for z in daqui if fundo - o.sobra_inf < z < topo + o.sobra_sup]
    zs += [z for z in sorted({z for _, z in o.furos.posicoes}) if (z < inf - d or z > sup + d) and all(abs(z - q) >= 2.7 * d for q in zs)]
    if len(zs) < 2 or len(daqui) < 2:
        raise LigacaoInvalida("sobra menos de duas filas de parafusos em comum nas chapas dos dois lados: mude o desnível")
    o.furos = replace(p.furos, posicoes=[(y, z) for z in sorted(zs) for y in ys])
    o.sobra_lat = max(o.sobra_lat, ys[-1] + borda - 500 * na_chapa(o.viga.secao)[1])
    return replace(p, furos=replace(p.furos, posicoes=ficam))


def _casar_chapas_na_viga(p: Parametros, o: Parametros, dz: float) -> Parametros:
    """Na alma da viga de apoio: a chapa da outra viga recebe as filas de `p` que cabem nela e, com o mesmo passo, as que ainda cabem fora da chapa de `p`;
    de `p` saem as que bateriam na da outra."""
    d, (de, ate) = p.furos.d, _filas_na_chapa(o, p.furos.d)
    livre = da_porca_a_chapa(d)
    daqui = sorted({z - dz for _, z in p.furos.posicoes})
    zs = [z for z in daqui if de - 1e-6 <= z <= ate + 1e-6]
    fora = lambda z, q, desce: not q[0] - livre < z + desce < q[1] + livre  # noqa: E731
    dela, desta = ([1000 * z for z in _altura_da_chapa(q)] for q in (o, p))
    ficam = [(y, z) for y, z in p.furos.posicoes if z - dz in zs or fora(z, dela, -dz)]
    if not zs or len({z for _, z in ficam}) < 2:
        return _repartir_as_filas(p, o, dz)
    passo = min((b - a for a, b in zip(daqui, daqui[1:])), default=5 * round(3 * d / 5 + 0.49))
    for sinal in (-1, 1):
        z = (zs[0] if sinal < 0 else zs[-1]) + sinal * passo
        while de <= z <= ate and len(zs) < 6:
            if fora(z, desta, dz):
                zs = sorted([*zs, z])
            z += sinal * passo
    if len(zs) < 2:
        return _repartir_as_filas(p, o, dz)
    return _com_as_filas(p, o, d, ficam, zs)


def da_porca_a_chapa(d: float) -> float:
    """mm, do eixo do parafuso à borda de uma chapa sem furo para ele: meia porca, na diagonal, e 2 mm."""
    return 0.866 * d + 2


def _com_as_filas(p: Parametros, o: Parametros, d: float, daqui: list[tuple[float, float]], dela: list[float]) -> Parametros:
    """`p` com os furos `daqui` e a outra viga com as filas `dela`, nas mesmas colunas e com a chapa larga o bastante para elas."""
    ys, borda = sorted({y for y, _ in p.furos.posicoes}), 5 * round(1.75 * d / 5 + 0.49)
    o.furos = replace(p.furos, d=d, posicoes=[(y, z) for z in dela for y in ys])
    o.sobra_lat = max(o.sobra_lat, ys[-1] + borda - 500 * na_chapa(o.viga.secao)[1])
    return replace(p, furos=replace(p.furos, d=d, posicoes=daqui))


def _repartir_as_filas(p: Parametros, o: Parametros, dz: float) -> Parametros:
    """Vigas de alturas muito diferentes: as filas de `p` não servem à outra. Onde as duas chapas se cobrem, as filas são comuns e ficam na altura que serve às
    duas; o resto de cada chapa tem as suas, que a outra não alcança. O parafuso só diminui se com o de `p` não houver duas filas em cada chapa (D-4200)."""
    for d in (p.furos.d, *(x for x in (19.05, 15.9, 12.7) if x < p.furos.d - 0.05)):
        faixas, chapas = [], []
        for q, sobe in ((p, 0.0), (o, dz)):
            faixas.append(tuple(z + sobe for z in _filas_na_chapa(q, d)))
            chapas.append(tuple(1000 * z + sobe for z in _altura_da_chapa(q)))
        if filas := filas_dos_dois(d, faixas, chapas):
            ys = sorted({y for y, _ in p.furos.posicoes})
            return _com_as_filas(p, o, d, [(y, z) for z in filas[0] for y in ys], [z - dz for z in filas[1]])
    raise LigacaoInvalida("não cabem duas filas de parafusos em cada uma das chapas dos dois lados: mude o desnível")


def _redonda(de: float, ate: float) -> float:
    """O múltiplo de 5 mm, ou de 1, mais perto do meio da faixa que ainda está nela; sem nenhum, o meio."""
    meio = (de + ate) / 2
    return next((q for m in (5, 1) if de - 1e-6 <= (q := float(m * round(meio / m))) <= ate + 1e-6), meio)


def filas_dos_dois(d: float, faixas, chapas) -> tuple[list[float], list[float]] | None:
    """As filas de cada lado, de baixo para cima, com o maior número delas em comum; None quando um dos lados fica com menos de duas. `faixas`: onde cabe uma
    fila em cada chapa; `chapas`: (borda de baixo, de cima). Tudo em mm, da mesma origem."""
    livre, de, ate = da_porca_a_chapa(d), max(q[0] for q in faixas), min(q[1] for q in faixas)
    for passo in (5 * round(3 * d / 5 + 0.49), 5 * math.ceil(2.7 * d / 5)):                      # o usual e, sem lugar, o mínimo da NBR 8800, 6.3.9
        cabem = min(6, int((ate - de + 1e-6) // passo) + 1) if ate >= de - 1e-6 else 0
        for n in range(cabem, -1, -1):
            comuns = [_redonda(de, ate - passo * (n - 1)) + passo * k for k in range(n)]
            lados = []
            for faixa, outra in zip(faixas, reversed(chapas)):
                filas = list(comuns)
                # abaixo e acima da outra chapa; as mais perto das comuns primeiro
                for sinal, z in ((-1, min([faixa[1], outra[0] - livre, *(q - passo for q in comuns[:1])])), (1, max([faixa[0], outra[1] + livre, *(q + passo for q in comuns[-1:])]))):
                    z = 5.0 * (math.ceil if sinal > 0 else math.floor)(z / 5 + sinal * -1e-9)
                    while len(filas) < 6 and faixa[0] - 1e-6 <= z <= faixa[1] + 1e-6:
                        filas.append(z)
                        z += sinal * passo
                lados.append(sorted(filas))
            if min(map(len, lados)) >= 2:
                return lados[0], lados[1]
    return None


def _livrar_dos_enrijecedores(p: Parametros, o: Parametros, dz: float) -> None:
    """Nas mesas do pilar: a outra viga fica sem enrijecedores quando os de `p` estão logo ao lado ou os dela bateriam nos parafusos de `p`, e a fila dela que
    bateria nos de `p` sai do lugar."""
    furos = lambda q: q.furos if q.tipo == TOPO else q.furos_mesa if q.tipo == CANTONEIRAS else Furacao()  # noqa: E731
    do_lado = lambda q: [(1000 * z, q.enrijecedores) for _, z in ligacao_mesas().alturas(q)]  # noqa: E731
    dela, daqui = [(z + dz, t) for z, t in do_lado(o)], do_lado(p)
    if o.enrijecedores:
        t = max(p.enrijecedores, o.enrijecedores)
        sozinhos = [(z, e) for z, e in dela if all(abs(z - q) > t / 2 for q, _ in daqui)]
        if any(abs(z - q) < ENTRE_ENRIJECEDORES for z, _ in sozinhos for q, _ in daqui) or not all(_livre_de(z, furos(p).d, sozinhos) for _, z in furos(p).posicoes):
            o.enrijecedores = 0.0
    if o.tipo != TOPO or not p.enrijecedores:
        return
    d, borda, feitas = o.furos.d, 5 * round(1.75 * o.furos.d / 5 + 0.49), {}
    # da mesa, 1,5 d do meio da espessura e, na inclinada, o que ela anda ao longo da porca
    fixas = [(z - dz, t) for z, t in daqui]
    mesas = [(z, 1.5 * d + (t - reta) / 2) for (z, t), (_, reta) in zip(_mesas_junto_da_porca(o), _meio_das_mesas(o.viga.secao))]
    linhas = sorted({z for _, z in o.furos.posicoes})
    for z in linhas:
        outras = [feitas.get(q, q) for q in linhas if q != z]
        feitas[z] = next((c for k in range(16) for c in (z + 5 * k, z - 5 * k) if _livre_de(c, d, fixas) and all(abs(c - q) >= 2.7 * d for q in outras)
                          and all((c - q) * (z - q) > 0 and abs(c - q) >= longe for q, longe in mesas)), z)
    o.furos.posicoes = [(y, feitas[z]) for y, z in o.furos.posicoes]
    fundo, topo = bordas_na_chapa(o)
    o.sobra_sup, o.sobra_inf = max(o.sobra_sup, max(feitas.values()) + borda - topo), max(o.sobra_inf, borda + fundo - min(feitas.values()))


def _perna_da_mesa(s: SecaoAco) -> float:
    """mm, a perna usual do filete da mesa do perfil; no tubo, que só tem o de fora, a que acompanha a parede na tração."""
    return max(5.0, math.ceil(1400 * s.tw - 1e-6) if s.forma in TUBOS else round(700 * s.tf))


def _sugerir_recortes(p: Parametros) -> None:
    """O que as mesas da viga de apoio pedem, de 5 em 5 mm, com `FOLGA_DO_RECORTE`: a mesma regra da macro do modelo."""
    v, a, m = p.viga.secao, p.pilar.secao, 1000 * _meio_do_apoio(p)
    ha, acima = 500 * a.h, lambda x: 5.0 * math.ceil(x / 5 - 1e-9)
    if v.forma in TUBOS:
        from estructo.aco import ligacao_viga_u_e_tubo as ut
        ut.desnivel_que_livra(p)
        return
    ((_, ts), (_, ti)), ((_, tvs), (_, tvi)) = _mesas(a), _mesas(v)
    inclina, (fundo, topo) = 500 * abs(p.pilar.cone) * max(b for b, _ in _mesas(v)), (1000 * z for z in p.viga.cunha.por_fora(0.0, _aba(p) + (0.0 if p.viga.sobe else FOLGA_DO_RECORTE / 1000)))
    cima, baixo = m + ha - 1000 * ts - FOLGA_DO_RECORTE - inclina, m - ha + 1000 * ti + FOLGA_DO_RECORTE + inclina          # até onde a viga pode ir
    # a chapa de topo passa da mesa o bastante para a solda por fora, sem subir no raio de concordância do apoio; se não dá, a mesa também sai
    mais = max(0.0, 1000 * a.raio - FOLGA_DO_RECORTE + acima(_perna_da_mesa(v))) if p.tipo == TOPO else 0.0
    p.recorte_cima = acima(max(topo - cima, 1000 * tvs)) if topo > cima - mais + 1e-6 and fundo < m + ha else 0.0
    p.recorte_baixo = acima(max(baixo - fundo, 1000 * tvi)) if fundo < baixo + mais - 1e-6 and topo > m - ha else 0.0
    p.recorte_comprimento = acima(1000 * _aba(p) + FOLGA_DO_RECORTE) if p.recorte_cima or p.recorte_baixo else 0.0
    p.recorte_raio = canto_do_recorte.raio_que_cabe(((p.recorte_cima, 1000 * tvs), (p.recorte_baixo, 1000 * tvi)))
    if p.recorte_cima + p.recorte_baixo > 1000 * v.h - 60:
        raise LigacaoInvalida("a viga de apoio é baixa demais: os recortes tirariam quase toda a alma da viga")


def _conferir_ancoragem(a: anc.Ancoragem, posicoes) -> None:
    if a.d not in anc.diametros(a.tipo, a.aco.nome):
        raise LigacaoInvalida("escolha um dos diâmetros da lista para este tipo de chumbador")
    if not 2 <= len(posicoes) <= 9 or any(len({q[k] for q in posicoes}) > 3 for k in (0, 1)):
        raise LigacaoInvalida("a base tem de ter de 2 a 9 chumbadores, em até três filas por direção: a EN 1992-4 só trata de grupos de até três por três")
    if a.d > a.aco.d_max:
        raise LigacaoInvalida(f"o aço {a.aco.nome} não vale para este diâmetro")
    if a.tipo == anc.GANCHO and a.reto <= 0:
        raise LigacaoInvalida("o embutimento não deixa trecho reto acima do gancho: aumente-o")
    if a.tipo == anc.PARABOLT and a.nrk_p <= 0:
        raise LigacaoInvalida("informe a resistência ao arrancamento do parabolt, do catálogo do fabricante")
    if a.tipo == anc.QUIMICO and not 0 < a.tau[1] <= a.tau[0]:
        raise LigacaoInvalida("a aderência da resina no concreto fissurado tem de ser positiva e não maior que a do concreto sem fissura")


def ancorar(p: Parametros, tipo: str) -> None:
    """Troca os chumbadores da base sugerida para `tipo`, com o diâmetro, o aço e o embutimento usuais dele."""
    if tipo == anc.NBR8800:
        return
    k = 0 if p.furos.d < 25 else 1 if p.furos.d < 30 else 2
    d = {anc.GANCHO: (19.05, 25.4, 31.8), anc.PARABOLT: (16.0, 20.0, 24.0), anc.QUIMICO: (19.05, 25.4, 31.8)}[tipo][k]
    hef = anc.PARABOLTS[d].hef if tipo == anc.PARABOLT else 10.0 * math.ceil((25 if tipo == anc.GANCHO else 12) * d / 10)
    p.ancoragem = anc.Ancoragem(tipo, d, anc.ACOS[tipo][0], hef, nrk_p=anc.PARABOLTS[d].nrk_p[1] if tipo == anc.PARABOLT else 0.0,
                                gama_inst=1.0 if tipo == anc.GANCHO else 1.2)
    p.furos.d, p.furos.classe, p.embutimento = d, p.ancoragem.aco.nome, hef
    p.bloco_h = max(p.bloco_h, 50.0 * math.ceil((hef + 100) / 50))


def _sugerir_base(pilar: Barra) -> Parametros:
    """Quatro chumbadores por fora das mesas (base tipo 1 da NBR 8800), nas medidas da Tabela 18."""
    s = pilar.secao
    h, b = 1000 * s.h, 1000 * max(s.b, *(m[0] for m in s.mesas or ((s.b, 0),)))
    d = 19.05 if h < 230 else 25.4 if h < 400 else 31.8
    q, c5 = bp.TABELA_18[d], lambda v: 5.0 * math.ceil(v / 5 - 1e-9)
    p = Parametros(tipo=BASE, pilar=pilar, t_chapa=_chapa(d - 0.5), argamassa=q.en, embutimento=q.h1, fck=max(25.0, q.fck))
    p.solda_mesa, p.solda_alma = max(5.0, round(700 * s.tf)) / 2 ** 0.5, max(5.0, round(700 * s.tw)) / 2 ** 0.5
    p.placa_x, p.placa_y = c5(h / 2 + 2 * q.a1) * 2, c5(max(b + 25, q.a2 + 2 * q.a1) / 2) * 2
    x, y = p.placa_x / 2 - q.a1, p.placa_y / 2 - q.a1
    p.furos = Furacao(d, bp.A36.nome, posicoes=[(i * x, j * y) for i in (-1, 1) for j in (-1, 1)])
    folga = 2 * (q.a3 - q.a1)
    p.bloco_x, p.bloco_y = max(q.nb, 50 * math.ceil((p.placa_x + folga) / 50)), 50.0 * math.ceil((p.placa_y + folga) / 50)
    p.bloco_h = max(50 * math.ceil((q.h1 + 150) / 50), p.bloco_x)
    p.chave_altura, p.chave_largura, p.chave_t = c5(q.en + 80), c5(0.8 * b), p.t_chapa
    return p


def _sugerir_trelica(pilar: Barra, diagonais: list[Diagonal], apoio: str = MESA, banzo_acaba: bool = False) -> Parametros:
    s = pilar.secao
    chapas = [d.barra.secao for d in diagonais] + [s] * (s.forma == "L")                 # as abas ou almas que levam os furos
    sem_tubo = [c for c in chapas if c.forma not in TUBOS] if any(d.barra.secao.forma in TUBOS for d in diagonais) else chapas
    com_furos = [s] if s.forma in ("L", "U") and sem_tubo != chapas else sem_tubo or chapas              # com as barras em tubo, só o banzo tem parafusos
    aba, t = min(1000 * (c.h - 2 * c.tf if c.forma == "U" else c.h) for c in com_furos), max(1000 * c.tw for c in [*chapas, *com_furos])
    d = 12.7 if aba < 60 else 15.9 if aba < 75 else 19.05
    p = Parametros(tipo=TRELICA, pilar=pilar, diagonais=diagonais, t_chapa=_chapa(max(8.0, 1.25 * t)), folga=15.0, solda_alma=6.0 / 2 ** 0.5,
                   furos=Furacao(d), entre_furos=5.0 * math.ceil(3 * d / 5), ponta=5.0 * math.ceil(1.75 * d / 5), no_x=500 * s.h, apoio=apoio, passo_chapa=PASSO_DA_CHAPA, banzo_acaba=banzo_acaba)
    if apoio_em_tubo(p):                                     # a chapa grossa numa face estreita sai do que as fórmulas da parede cobrem
        cabe = [c for c in CHAPAS_COMERCIAIS if s.forma == "TC" or c <= 200 * _lados_do_apoio(p)[0] + 1e-6]
        p.t_chapa = min(p.t_chapa, max(cabe, default=p.t_chapa))
    if com_tubos(p):
        p.cobre = 5.0 * math.ceil(max(60.0, *(1500 * (q[1] - q[0]) for q in map(_altura_na_chapa, (d for d in diagonais if d.barra.secao.forma in TUBOS)))) / 5 - 1e-9)
    if banzo_parafusado(p):
        p.apoio = MESA
        p.no_x, p.gabarito_banzo = 1000 * _costas_do_banzo(s)[1], None
        x, outra = filas_do_banzo(p), a_outra_metade(p)
        do_no = [d for k, d in enumerate(diagonais) if k != outra] or diagonais
        p.gabarito_banzo, p.n_banzo = 1000 * (x[0] + s.yg if s.forma == "L" else x[-1] - x[0]), max(2, math.ceil(4 / len(x)) if com_tubos(p) else math.ceil(max(d.n for d in do_no) * 1.5 / len(x)))
        if outra is not None:                                # cada metade leva a força inteira do banzo, e não só a diferença: as duas começam iguais
            p.diagonais = [replace(d, n=p.n_banzo, gabarito=p.gabarito_banzo) if k == outra else d for k, d in enumerate(diagonais)]
        return p
    if banzo_t(p):
        p.apoio = MESA
    p.no_x = 1000 * (s.yg if banzo_t(p) else _face(p))                      # os eixos cruzam-se no centroide do T
    z = [b for q in _contorno_da_chapa(p, _barras_na_chapa(p, _face(p))) for b in q.bounds[1::2]]
    p.altura_chapa = max(100.0, 10.0 * round(80 * (max(z) - min(z))))
    return p


def _virado(b: Barra) -> Barra:
    """O apoio com a mesa de baixo do lado +X, o que se liga."""
    return replace(b, secao=virada(b.secao))


def _media_da_solda(b: Barra) -> float:
    """m, o comprimento de verificação da solda: 50 e 60 mm nos relatórios da referência; h/5 é a regra deduzida deles (D-3053)."""
    return min(0.060, max(0.050, b.secao.h / 5))


def _recusar_o_t(tipo: str, viga: Barra | None, contra=None) -> None:
    """O T não tem a mesa de baixo, em que o assento, a chapa de mesa e a chapa de nó se apoiam."""
    vigas = [viga, contra.segunda if contra is not None else None]
    if (tipo in (CHAPAS_DE_MESA, ASSENTO, SOBRE, CONTORNO) or contra is not None and tipo != CRUZAMENTO) and any(b is not None and b.secao.forma == "T" for b in vigas):
        raise LigacaoInvalida("a viga em perfil T não tem mesa de baixo, e esta ligação precisa dela: escolha um perfil I ou outro tipo de ligação")


def montar(p: Parametros) -> Ligacao:
    """As peças da ligação pronta; `LigacaoInvalida` com o motivo quando os parâmetros não fecham."""
    from estructo.aco import ligacao_viga_inclinada as vi
    from estructo.aco import ligacao_viga_u_e_tubo as ut
    if p.mesa_de_baixo and p.pilar is not None and p.apoio == MESA and p.tipo != BASE:
        p = replace(p, pilar=_virado(p.pilar), mesa_de_baixo=False)
    if p.tipo not in TIPOS:
        raise LigacaoInvalida(f"tipo de ligação desconhecido: {p.tipo}")
    if (p.viga is None and p.tipo not in SEM_VIGA) or (p.pilar is None and p.tipo in COM_PILAR):
        raise LigacaoInvalida("escolha os perfis da ligação")
    _recusar_o_t(p.tipo, p.viga, p.contra)
    _conferir_a_altura(p)
    ligacao_reforcos().conferir(p)
    if p.pilar is not None and p.tipo in APOIOS_DO_TIPO and p.apoio not in APOIOS_DO_TIPO[p.tipo]:
        raise LigacaoInvalida(f"«{TIPOS[p.tipo]}» não se faz com o apoio «{APOIOS.get(p.apoio, p.apoio)}»")
    ut.conferir(p)
    vi.conferir(p)
    if p.na_viga is not None:
        ligacao_topo_viga().conferir(p)
    if not p.casos:
        raise LigacaoInvalida("informe ao menos um caso de carga")
    if p.outra is not None:
        _conferir_a_outra(p)
        p = _chanfro_comum(p)
    barra = p.diagonais[0].barra if p.tipo == CRUZAMENTO and p.diagonais else p.pilar if p.tipo in SEM_VIGA else p.viga
    if barra is None:
        raise LigacaoInvalida("o cruzamento não tem diagonais")
    g = Ligacao(casos=list(p.casos), elemento=p.elemento / 1000, media_solda=_media_da_solda(barra), raios=concordancia.da_ligacao(p), eletrodos={q.fw: q.eletrodo for q in (p.outra, p) if q is not None and q.eletrodo})
    if p.tipo == CANTO:
        g.media_solda = 0.060                               # 60 mm em todos os cordões do caso rodado na referência, com viga de 200 mm e uma cantoneira só (D-4065)
    elif p.tipo in SO_BARRAS and any(d.pecas == 1 and d.barra.secao.forma not in TUBOS for d in p.diagonais):
        g.media_solda = min(g.media_solda, 0.025)           # a peça única concentra a força na chapa: é o que chega à solda do programa de referência (D-3235)
    g.vao = p.vao or g.vao
    montador = {TOPO: _topo, SOLDADA: _soldada, CHAPA_SIMPLES: _simples, CANTONEIRAS: _cantoneiras, EMENDA_TOPO: _emenda_topo, EMENDA_TALAS: _emenda_talas,
                BASE: _base_de_pilar, TRELICA: _trelica, JOELHO: _de_portico, CUMEEIRA: _de_portico, CANTO: _de_canto, CHAPAS_DE_MESA: ligacao_mesas().montar,
                ASSENTO: ligacao_assento().montar_assento, SOBRE: ligacao_assento().montar_sobre,
                EMENDA_PILAR: ligacao_emendas().montar_pilar, EMENDA_L: ligacao_emendas().montar_cantoneira,
                CRUZAMENTO: ligacao_contravento().montar_cruzamento, CONTORNO: ligacao_contravento().montar_contorno}[p.tipo]
    _com_o_contravento(p, g, montador)
    if p.tipo in (*EMENDAS, CUMEEIRA):                      # a emenda fica na origem, e a outra barra está presa
        de_la = next(abs(float(x.origem @ x.eixos[0])) for x in g.extremos if x.preso)
        g.extremos = [replace(x, emenda=(abs(float(x.origem @ x.eixos[0])), de_la)) if x.segue else x for x in g.extremos]
    if p.viga is not None:
        ut.marcar(p, g)
    if p.outra is not None and p.tipo != JOELHO:
        _outro_lado(p, g, montador)
    if p.reforco_pilar > 0:
        ligacao_mesas().reforcar(p, g)
    _conferir_o_fim_do_pilar(p, g)
    sem_parafusos = p.tipo in (SOLDADA, BASE) or p.portico and not p.portico.parafusada or p.tipo == CANTONEIRAS and p.solda_na_viga and p.solda_no_apoio
    if not sem_parafusos and not g.parafusos and not g.tubos and not g.da_norma:
        raise LigacaoInvalida("a ligação não tem parafusos")
    if p.livres or p.cortes:
        from estructo.aco import ligacao_livres
        ligacao_livres.aplicar(p, g)
    lm.acertar_gargantas(g)
    return g


def _com_o_contravento(p: Parametros, g: Ligacao, montador) -> None:
    """A ligação de um lado e, no canto dela, as chapas de nó das diagonais."""
    no_canto = p.contra is not None and p.tipo not in SO_BARRAS
    montador(replace(p, casos={c: tuple(v[:6]) for c, v in p.casos.items()}) if no_canto else p, g)
    if no_canto:
        ligacao_contravento().por(p, g)


def _conferir_a_altura(p: Parametros) -> None:
    barras = [b for b in (p.viga if p.tipo not in SEM_VIGA else None, p.pilar if p.tipo in COM_PILAR else None, p.outra.viga if p.outra is not None else None, *(d.barra for d in p.diagonais)) if b is not None]
    for b in barras:
        if not pf.medidas_do_variavel(b.secao.nome):
            continue
        if p.tipo in SEM_ALTURA_VARIAVEL:
            raise LigacaoInvalida(f"«{TIPOS[p.tipo]}» ainda não aceita perfil de altura variável")
        if b is p.pilar and p.tipo in APOIOS_DO_TIPO and p.apoio == MESA:
            raise LigacaoInvalida("o pilar tem altura variável: ligue a viga na mesa dele com o joelho de pórtico")
        if b.comprimento <= 0:
            raise LigacaoInvalida(f"informe o comprimento da barra «{b.nome}»: dele sai a inclinação da mesa do perfil de altura variável")
        if abs(b.cone) > CONE_MAXIMO:
            raise LigacaoInvalida(f"a altura da barra «{b.nome}» varia mais de {100 * CONE_MAXIMO:.0f} cm por metro: confira o comprimento dela")
    if p.tipo in EMENDAS and abs(p.cone_outro or 0.0) > CONE_MAXIMO:
        raise LigacaoInvalida(f"a altura da viga do outro lado da emenda varia mais de {100 * CONE_MAXIMO:.0f} cm por metro")


def _de_portico(p: Parametros, g: Ligacao) -> None:
    from estructo.aco import ligacao_portico
    ligacao_portico.montar(p, g)


def _de_canto(p: Parametros, g: Ligacao) -> None:
    from estructo.aco import ligacao_canto
    ligacao_canto.montar(p, g)


def altura_da_outra(p: Parametros) -> float:
    """m, do meio desta viga ao meio da do outro lado, para cima."""
    return (p.viga.na_face.h - p.outra.viga.na_face.h) / 2 + (p.desnivel - p.outra.desnivel) / 1000


def pilar_de_frente(p: Parametros) -> Barra:
    """O pilar com a mesa que recebe a viga em primeiro lugar."""
    return _virado(p.pilar) if p.mesa_de_baixo else p.pilar


def na_outra_mesa(p: Parametros) -> bool:
    """`mesa_de_baixo` da viga do outro lado: no pilar de mesas diferentes, a mesa dela é a que sobra."""
    return p.apoio == MESA and p.pilar is not None and bool(p.pilar.secao.mesas) and not p.mesa_de_baixo


def da_outra(p: Parametros) -> Parametros:
    """A viga do outro lado do apoio vista do lado dela, como uma ligação só. Em `p.outra` a mesa do pilar não se diz: sai da de `p`."""
    if p.tipo == JOELHO:
        from estructo.aco import ligacao_portico
        return ligacao_portico.do_outro_lado(p).p
    casos = {c: p.outra.casos.get(c, (0.0,) * (6 + len(p.outra.diagonais) * (p.outra.contra is not None))) for c in p.casos}
    return replace(p.outra, tipo=p.tipo, apoio=p.apoio, pilar=p.pilar, casos=casos, outra=None,
                   mesa_de_baixo=na_outra_mesa(p), solda_na_viga=p.solda_na_viga, solda_no_apoio=p.solda_no_apoio)


def sugerir_igual_nas_duas(tipo: str, viga: Barra, pilar: Barra, **k) -> Parametros:
    """Um detalhe só para as vigas dos dois lados: no pilar de mesas diferentes, o que cabe na mais estreita."""
    cima, baixo = _mesas(pilar.secao)
    return replace(sugerir(tipo, viga, pilar, mesa_de_baixo=baixo < cima, **k), mesa_de_baixo=False)


def _conferir_a_outra(p: Parametros) -> None:
    if p.tipo not in COM_OUTRA:
        raise LigacaoInvalida(f"«{TIPOS[p.tipo]}» não recebe viga do outro lado")
    if p.outra.viga is None:
        raise LigacaoInvalida("escolha o perfil da viga do outro lado")
    if set(p.outra.casos) - set(p.casos):
        raise LigacaoInvalida("a viga do outro lado tem esforços de um caso que a deste lado não tem")
    if p.apoio == ALMA and (p.enrijecedores > 0 or p.outra.enrijecedores > 0):
        raise LigacaoInvalida("com viga dos dois lados da alma do pilar não há lugar para os enrijecedores atrás dela: tire-os")


def _outro_lado(p: Parametros, g: Ligacao, montador) -> None:
    """A segunda viga e a ligação dela: montadas como as da primeira e giradas 180° em volta do eixo vertical, com o apoio em comum. Na alma do apoio, os
    parafusos que coincidem viram um só, que atravessa as chapas dos dois lados. Com `outra_espelhada`, a segunda ainda se espelha no plano da alma das vigas: a força
    ao longo de Y troca de lado com o eixo, e os momentos em X e Z, de sinal."""
    from estructo.aco import ligacao_viga_u_e_tubo as ut
    o = da_outra(p)                                         # no pilar de mesas diferentes, a que sobra é a dela
    o = replace(o, pilar=pilar_de_frente(o), mesa_de_baixo=False, viga=replace(o.viga, nome=p.viga.nome),
                fim_do_pilar=None if p.fim_do_pilar is None else p.fim_do_pilar + p.outra.desnivel - p.desnivel)
    b = Ligacao(casos=g.casos)
    try:
        _com_o_contravento(o, b, montador)
    except LigacaoInvalida as erro:
        raise LigacaoInvalida(f"do outro lado: {erro}") from erro
    k = -1.0 if p.outra_espelhada else 1.0
    dz, gira, sinais = altura_da_outra(p) * Z, np.diag([-1.0, -k, 1.0]), (1.0, k, 1.0, k, 1.0, k)
    do_apoio = {q.nome for q in b.pecas if q.barra == p.pilar.nome}
    da_viga = lambda barra: p.viga.nome + OUTRO if barra == p.viga.nome else barra and barra + OUTRO  # noqa: E731
    diagonais = sorted(b.contraventos, key=len, reverse=True)                    # o nome de uma pode ser o começo do da outra
    dona = lambda q: q.barra if q.barra in (p.viga.nome, *diagonais) else next((x for x in diagonais if q.nome.startswith(f"{x} ")), "")  # noqa: E731
    novo = {q.nome: q.nome if q.nome in do_apoio else dona(q) + OUTRO + q.nome[len(dona(q)):] if dona(q) else q.nome + OUTRO for q in b.pecas}
    if p.apoio == MESA:                                     # a mesa ligada de uma viga é a de trás da outra
        de_ca, de_la = (f"{p.pilar.nome} {m}" for m in MESAS_DO_PILAR)
        novo[de_ca], novo[de_la] = de_la, de_ca
    comuns = _enrijecedores_em_comum(p, g, b, float(dz[2]))
    leva = lambda x: x @ gira + dz  # noqa: E731
    ut.marcar(replace(o, viga=replace(o.viga, nome=da_viga(o.viga.nome))), g)
    g.pecas += [replace(q, nome=novo[q.nome], poligonos=[leva(a) for a in q.poligonos], barra=da_viga(q.barra)) for q in b.pecas if q.nome not in do_apoio | comuns]
    g.soldas += [replace(q, nome=f"Outro lado: {q.nome}", de=novo[q.de], na=novo[q.na], a=leva(q.a), b=leva(q.b), lado=q.lado @ gira, media=q.media or _media_da_solda(o.viga))
                 for q in b.soldas if q.de not in comuns]
    g.contatos += [(novo[x], novo[y]) for x, y in b.contatos]
    g.extremos += [replace(x, barra=da_viga(x.barra), origem=leva(x.origem), eixos=np.diag([1.0, k, 1.0]) @ x.eixos @ gira, aplicacao=leva(x.aplicacao), vao=o.vao,
                           esforcos={c: tuple(a * s for a, s in zip(v, sinais)) for c, v in x.esforcos.items()}) for x in b.extremos
                   if x.barra != p.pilar.nome]
    g.contraventos += tuple(da_viga(x) for x in b.contraventos)
    g.tirantes += [replace(x, peca=novo[x.peca], barra=da_viga(x.barra)) for x in b.tirantes]
    parafusos = [replace(q, centro=leva(q.centro), eixo=q.eixo @ gira, pecas=tuple(novo[x] for x in q.pecas)) for q in b.parafusos]
    da_diagonal = lambda q: next((x for x in diagonais if q.nome.startswith(f"{x}-")), "")  # noqa: E731
    _parafusos_do_outro_lado(p, g, [q for q in parafusos if not da_diagonal(q)])
    g.parafusos += [replace(q, nome=x + OUTRO + q.nome[len(x):]) for q in parafusos if (x := da_diagonal(q))]


def _chanfro_comum(p: Parametros) -> Parametros:
    """As duas vigas com o maior dos dois chanfros, quando as duas vigas pedem enrijecedor: os que caem no mesmo lugar são uma chapa só. Quando só a outra pede e o chanfro
    desta não serve, vale o dela, que no joelho é o que se vê na tela junto do enrijecedor."""
    q = max(p.chanfro, p.outra.chanfro)
    if p.enrijecedores > 0 and p.outra.enrijecedores > 0:
        return replace(p, chanfro=q, outra=replace(p.outra, chanfro=q))
    return replace(p, chanfro=q) if p.outra.enrijecedores > 0 and p.chanfro < CHANFRO else p


def _enrijecedores_em_comum(p: Parametros, g: Ligacao, b: Ligacao, dz: float) -> set[str]:
    """Os da outra viga que caem no lugar dos desta, com menos de meia espessura de diferença: ficam só os desta, com a maior das duas espessuras."""
    altura = lambda x: {q.nome: float(q.poligonos[0][0][2]) for q in x.pecas if q.nome.startswith("Enrijecedor ")}  # noqa: E731
    daqui, r, t = altura(g), set(), max(p.enrijecedores, p.outra.enrijecedores) / 1000
    for nome, z in altura(b).items():
        perto = min((abs(z + dz - q) for q in daqui.values()), default=math.inf)
        if perto <= t / 2:
            r.add(nome)
            for q in g.pecas:
                if q.nome in daqui and abs(z + dz - daqui[q.nome]) <= t / 2:
                    q.t = t
        elif perto < ENTRE_ENRIJECEDORES / 1000:
            raise LigacaoInvalida(f"os enrijecedores das duas vigas ficam a {1000 * perto:.0f} mm um do outro, sem lugar para a solda: iguale as alturas das mesas "
                                  "ou tire os de um dos lados")
    return r


def _parafusos_do_outro_lado(p: Parametros, g: Ligacao, lista: list[Parafuso]) -> None:
    from shapely.geometry import Point
    alma = _no_apoio(p) if p.apoio != MESA else ""
    daqui = [q for q in g.parafusos if alma in q.pecas]
    chapas = {q.nome: lm._regiao(q) for q in g.pecas if abs(q.normal @ X) > 0.999 and q.nome != alma} if alma else {}

    def bate(q: Parafuso) -> str:
        """A chapa do outro lado da alma em que a porca de `q` bateria."""
        for nome, (regiao, e, origem) in chapas.items():
            if nome not in q.pecas and nome.endswith(OUTRO) != q.pecas[0].endswith(OUTRO) and \
                    regiao.distance(Point(*((q.centro - origem) @ e[:2].T))) < 0.866 * q.d / 1000:
                return nome
        return ""
    n, juntos = len(g.parafusos), set()
    for q in lista:
        par = next((a for a in daqui if alma in q.pecas and np.linalg.norm(np.cross(q.centro - a.centro, X)) < 0.0005), None)
        if par is None:
            n += 1
            g.parafusos.append(replace(q, nome=f"{q.nome[0]}{n}"))
            continue
        if (par.d, par.classe, par.folga, par.atrito) != (q.d, q.classe, q.folga, q.atrito):
            raise LigacaoInvalida(f"o parafuso {par.nome} atravessa as chapas dos dois lados: use o mesmo diâmetro, a mesma classe e o mesmo aperto nos dois")
        juntos.add(par.nome)
        g.parafusos[g.parafusos.index(par)] = replace(par, pecas=par.pecas + tuple(reversed(q.pecas[:-1])))
    for q in g.parafusos:
        if alma in q.pecas and q.nome not in juntos and (nome := bate(q)):
            raise LigacaoInvalida(f"o parafuso {q.nome} sai na chapa do outro lado («{nome}») sem furo para ele: ponha os furos dos dois lados no mesmo lugar")


def _no_apoio(p: Parametros) -> str:
    """A peça do apoio em que a ligação encosta."""
    if apoio_em_tubo(p):
        return f"{p.pilar.nome} face ligada"
    return f"{p.pilar.nome} {MESAS_DO_PILAR[0] if p.apoio == MESA else 'alma'}"


def _parafusos(p: Furacao, g: Ligacao, origem, u, v, eixo, pecas, prefixo: str = "P", feitos: int | None = None) -> None:
    """`feitos`: quantos vêm antes na numeração; nada = todos os da ligação."""
    n = len(g.parafusos) if feitos is None else feitos
    for k, (a, b) in enumerate(p.posicoes):
        if any(np.hypot(a - c, b - d) < p.d + p.folga for c, d in p.posicoes[:k]):
            raise LigacaoInvalida(f"há dois furos no mesmo lugar ou um sobre o outro ({a:g}; {b:g} mm): confira as filas e as colunas".replace(".", ","))
        g.parafusos.append(Parafuso(f"{prefixo}{n + k + 1}", origem + a / 1000 * u + b / 1000 * v, eixo, pecas, p.d, p.classe, p.folga, atrito=p.atrito))


def _topo(p: Parametros, g: Ligacao) -> None:
    if ligacao_topo_viga().frontal(p):
        ligacao_topo_viga().montar_frontal(p, g)
        return
    face, t = _apoiar(p, g), p.t_chapa / 1000
    from estructo.aco import ligacao_viga_u_e_tubo as ut
    centro, largura = na_chapa(p.viga.secao)
    _caber_entre_as_mesas(p, 2 * abs(centro) + largura + 2 * p.sobra_lat / 1000, "a chapa de topo")
    ut.conferir_furos(p)
    _conferir_chapa_de_topo(p)
    mesa = _no_apoio(p)
    g.pecas.append(_chapa_de_topo(p, "Chapa de topo", face + t / 2, p.viga.cunha.faces(t)))
    _ponta_da_viga(p, g, face + t, face)
    g.contatos.append((mesa, "Chapa de topo"))
    g.soldas += [_levada(s, face) for s in _soldas_na_ponta(p, p.viga, p.viga.cunha, t, "Chapa de topo", "")]
    if p.reforco > 0:
        _reforcar_a_alma(p, g, face)
    _parafusos(p.furos, g, centro * Y, Y, Z, -X, ("Chapa de topo", mesa))
    if p.na_viga is not None:
        ligacao_topo_viga().por_as_chapas(p, g, face)


def com_reforco(p: Parametros, t: float = REFORCO) -> Parametros:
    """O detalhe com a alma recortada reforçada e o cordão que a chapa pede."""
    return replace(p, reforco=t, solda_alma=max(p.solda_alma, PERNA_DO_REFORCO / 2 ** 0.5))


def pode_reforcar(p: Parametros) -> bool:
    return p.tipo == TOPO and p.na_viga is None and p.viga.secao.forma != "U" and any(_recortada(p))


def faixa_do_reforco(baixo: float, cima: float, inf: float, sup: float, perna: float) -> tuple[float, float]:
    """mm: a altura das chapas, de 5 em 5 mm e no meio do que a alma livre (`baixo` a `cima`) e a chapa de topo (`inf` a `sup`) deixam. É a mesma no 3D."""
    borda = perna + ENTRE_CORDAO_E_BORDA
    z0, z1 = max(baixo + borda, inf), min(cima - borda, sup)
    h = 5 * math.floor((z1 - z0) / 5 + 1e-6)
    return (z0 + z1 - h) / 2, (z0 + z1 + h) / 2


def ponta_do_reforco(t: float, recorte: float, passa: float) -> float:
    """mm da face do apoio: onde acabam as chapas que saem da chapa de topo, de espessura `t`, com o comprimento delas de 5 em 5 mm."""
    return t + 5 * math.ceil((recorte + passa - t) / 5 - 1e-9)


def altura_do_reforco(p: Parametros) -> tuple[float, float]:
    """(z de baixo, z de cima), em m, das chapas na alma: dentro da parte reta dela, da borda do recorte e da chapa de topo, com lugar para o cordão em volta. Na viga
    inclinada, no esquadro dela, a contar do eixo."""
    s = p.viga.secao
    (_, ts), (_, ti) = _mesas(s)
    if p.viga.sobe:
        from estructo.aco import ligacao_viga_inclinada as vi
        return vi.altura_do_reforco(p)
    fundo, topo = p.viga.cunha.no_trecho(p.t_chapa / 1000, ponta_do_reforco(p.t_chapa, p.recorte_comprimento, p.reforco_comprimento) / 1000)
    raio = _ate_a_parte_reta(s)
    alma = fundo + (p.recorte_baixo / 1000 or ti + raio), topo - (p.recorte_cima / 1000 or ts + raio)
    r = faixa_do_reforco(*(1000 * z for z in (*alma, *_altura_da_chapa(p))), p.solda_alma * 2 ** 0.5)
    return r[0] / 1000, r[1] / 1000


def _reforcar_a_alma(p: Parametros, g: Ligacao, face: float) -> None:
    """Duas chapas, uma de cada lado da alma, da chapa de topo até `reforco_comprimento` além do recorte, com filete nas quatro bordas. Sem as mesas, a alma sozinha
    quase não leva torção; com as chapas a espessura que torce triplica, e o trecho além do recorte entrega a torção às mesas. Onde elas estão, o cordão da alma na chapa de
    topo não se faz: a força passa toda pelo delas (D-4048)."""
    if not pode_reforcar(p):
        raise LigacaoInvalida("as chapas de reforço da alma são para a ponta recortada com chapa de topo: tire-as ou recorte a viga")
    if p.reforco_comprimento < 50 - 1e-6:
        raise LigacaoInvalida("as chapas de reforço têm de passar ao menos 50 mm do fim do recorte")
    s, t = p.viga.secao, p.reforco / 1000
    baixo, cima = altura_do_reforco(p)
    if cima - baixo < 0.040:
        raise LigacaoInvalida("a chapa de reforço ficaria com menos de 40 mm de altura na alma que sobra do recorte")
    alma, cantos = f"{p.viga.nome} alma", [np.array([face + x, 0.0, z]) for x, z in _cantos_do_reforco(p, baixo, cima)]
    g.soldas = [q for q in g.soldas if q.de != alma]
    ao_longo = (cantos[1] - cantos[0]) / np.linalg.norm(cantos[1] - cantos[0])
    acima = np.cross(ao_longo, Y)
    for k, lado in ((-1, "esquerdo"), (1, "direito")):
        nome, y = f"{CHAPA_DA_ALMA}, {lado}", k * (s.tw + t) / 2 * Y
        a, b, c, d = (q + y for q in cantos)
        g.pecas.append(Peca(nome, [np.array([a, b, c, d])], t, p.aco_chapa))
        g.contatos.append((alma, nome))
        g.soldas += [Solda(f"{nome}, {onde}", nome, na, i, j, fora, p.solda_alma, p.fw) for onde, na, i, j, fora in (
            ("na chapa de topo", "Chapa de topo", a, d, k * Y), ("embaixo", alma, a, b, -acima), ("em cima", alma, d, c, acima), ("ponta", alma, b, c, ao_longo))]


def _cantos_do_reforco(p: Parametros, baixo: float, cima: float) -> list[tuple[float, float]]:
    """(x, z), em m, da face do apoio e do eixo da viga: embaixo na chapa de topo, embaixo na ponta, em cima na ponta e em cima na chapa de topo."""
    if p.viga.sobe:
        from estructo.aco import ligacao_viga_inclinada as vi
        return vi.cantos_do_reforco(p, baixo, cima)
    x0, x1 = p.t_chapa / 1000, ponta_do_reforco(p.t_chapa, p.recorte_comprimento, p.reforco_comprimento) / 1000
    return [(x0, baixo), (x1, baixo), (x1, cima), (x0, cima)]


def _levada(s: Solda, face: float) -> Solda:
    return replace(s, a=s.a + face * X, b=s.b + face * X)


def _soldada(p: Parametros, g: Ligacao) -> None:
    face = _apoiar(p, g)
    _caber_entre_as_mesas(p, max(b for b, _ in _mesas(p.viga.secao)), "a viga")
    _ponta_da_viga(p, g, face, face)
    g.soldas += [_levada(s, face) for s in _soldas_na_ponta(p, p.viga, p.viga.cunha, 0.0, _no_apoio(p), "")]


def _simples(p: Parametros, g: Ligacao) -> None:
    face, sv = _apoiar(p, g), p.viga.secao
    _conferir_altura(p, "a chapa")
    para_antes = ligacao_reforcos().passa_das_mesas(p)
    if p.apoio != ALMA or p.dentro:
        _caber_entre_as_mesas(p, max(b for b, _ in _mesas(sv)), "a viga")
    _ponta_da_viga(p, g, face + p.folga / 1000 + (_aba(p) if para_antes else 0.0), face)
    _chapa_na_alma(p, g, face)


def _chapa_na_alma(p: Parametros, g: Ligacao, face: float) -> None:
    t, sv, h, larg = p.t_chapa / 1000, p.viga.secao, p.altura_chapa / 1000, p.largura_chapa / 1000
    costas, alma = sv.forma == "U", y_da_alma(sv) * Y                       # no U a chapa fica nas costas, sem as mesas no caminho
    a = face * X + alma + (-1 if costas else 1) * (sv.tw + t) / 2 * Y + p.chapa_z / 1000 * Z
    if costas and p.apoio == MESA and abs(a[1]) + t / 2 > p.pilar.secao.b / 2:
        raise LigacaoInvalida("a chapa nas costas da viga U sai da mesa do pilar")
    inteira = p.reforcos is not None and p.reforcos.mesa_a_mesa
    if inteira:
        chapa, soldas = ligacao_reforcos().chapa_simples(p, g, a, Y)
    else:
        chapa, soldas = Peca("Chapa simples", [_faixa(a - h / 2 * Z, a + larg * X - h / 2 * Z, h * Z)], t, p.aco_chapa), [
            Solda(f"Chapa simples, {txt}", "Chapa simples", _no_apoio(p), a - h / 2 * Z, a + h / 2 * Z, lado * Y, p.solda_alma, p.fw) for lado, txt in ((-1, "esquerda"), (1, "direita"))]
    g.pecas.append(chapa)
    g.contatos.append((f"{p.viga.nome} alma", "Chapa simples"))
    g.soldas += soldas
    if p.tipo == CHAPA_SIMPLES and p.reforcos:
        ligacao_reforcos().na_simples(p, g, a, Y)
    atravessa = f"{p.viga.nome} alma", "Chapa simples"
    _parafusos(p.furos, g, face * X + alma, X, Z, Y, atravessa[::-1] if costas else atravessa)             # de −Y para +Y


def _cantoneiras(p: Parametros, g: Ligacao) -> None:
    """Duas cantoneiras de abas iguais, cada aba parafusada ou soldada na alma da viga e no apoio. Cada uma são duas chapas unidas no canto, sem o raio.
    Do canto ao aperto do parafuso ou ao cordão a aba dobra num trecho curto: ele vai à malha em faixas, para a charneira não sair rígida demais."""
    face, t, sv = _apoiar(p, g), p.t_chapa / 1000, p.viga.secao
    h, aba, perna = p.altura_chapa / 1000, p.largura_chapa / 1000, math.sqrt(2) * p.solda_alma / 1000
    largura = sv.tw + 2 * (aba + (perna if p.solda_no_apoio else 0.0))
    _conferir_altura(p, "a cantoneira")
    _caber_entre_as_mesas(p, max(*(b for b, _ in _mesas(sv)), largura), "a viga com as cantoneiras")
    if aba <= 2 * t:
        raise LigacaoInvalida("a aba da cantoneira tem de ser maior que o dobro da espessura")
    if not p.solda_na_viga and not p.furos.posicoes:
        raise LigacaoInvalida("as cantoneiras pedem parafusos na alma da viga")
    if not p.solda_no_apoio and not all(any(k * y > 0 for y, _ in p.furos_mesa.posicoes) for k in (1, -1)):
        raise LigacaoInvalida("as cantoneiras pedem parafusos dos dois lados da viga, no apoio")
    if p.solda_no_apoio and p.apoio == MESA and largura > (ligada := _mesas(p.pilar.secao)[0][0]) + 1e-6:
        raise LigacaoInvalida(f"a viga com as cantoneiras e os cordões ({1000 * largura:.0f} mm) não cabe na mesa do pilar, de {1000 * ligada:.0f} mm")
    if p.solda_na_viga:
        (_, ts), (_, ti) = _mesas(sv)
        cima = sv.h / 2 - (max(ts, p.recorte_cima / 1000) if p.apoio == VIGA else ts) - p.chapa_z / 1000 - h / 2
        baixo = sv.h / 2 - (max(ti, p.recorte_baixo / 1000) if p.apoio == VIGA else ti) + p.chapa_z / 1000 - h / 2
        if min(cima, baixo) < perna - 1e-6:
            raise LigacaoInvalida(f"o cordão {'de cima' if cima < baixo else 'de baixo'} da cantoneira, de {1000 * perna:.0f} mm, não cabe na alma da viga: sobram "
                                  f"{max(0.0, 1000 * min(cima, baixo)):.1f} mm até a mesa ou o recorte. Diminua a altura da cantoneira".replace(".", ",", 1))
    _ponta_da_viga(p, g, face + p.folga / 1000, face)
    alma, mesa, no = f"{p.viga.nome} alma", _no_apoio(p), "na viga de apoio" if p.apoio == VIGA else "no pilar"
    for k, lado in ((-1, "esq."), (1, "dir.")):
        canto = (face + t / 2) * X + k * (sv.tw + t) / 2 * Y + (p.chapa_z / 1000 - h / 2) * Z
        aperto = 0.75 * p.furos.d / 1000
        na_viga = (p.folga / 1000 if p.solda_na_viga else min((x for x, _ in p.furos.posicoes), default=1000 * aba) / 1000 - aperto) - t / 2
        no_pilar = aba - t / 2 - FAIXA if p.solda_no_apoio else \
            min((k * y for y, _ in p.furos_mesa.posicoes if k * y > 0), default=1000 * aba) / 1000 - (sv.tw + t) / 2 - aperto
        for nome, v, outra, livre, soldada in (("na viga", X, alma, na_viga, p.solda_na_viga), (no, k * Y, mesa, no_pilar, p.solda_no_apoio)):
            peca = f"Aba {nome}, {lado}"
            g.pecas.append(Peca(peca, _faixas(canto, v, h * Z, livre, aba - t / 2), t, p.aco_chapa, barra=f"Cantoneira {lado}"))
            if not soldada:                                     # como na referência, a aba soldada não conta o encosto na alma: ele aliviava o cordão de cima (D-3422)
                g.contatos.append((outra, peca))
        ponta, de = canto + (aba - t / 2) * X, (p.folga / 1000 - t / 2) * X                 # na viga, o cordão começa na ponta dela
        cordoes = [("na viga", alma, "ponta", ponta, ponta + h * Z, X), ("na viga", alma, "em cima", canto + de + h * Z, ponta + h * Z, Z),
                   ("na viga", alma, "embaixo", canto + de, ponta, -Z)] if p.solda_na_viga else []
        if p.solda_no_apoio:
            quina = canto + k * (aba - t / 2) * Y
            cordoes.append((no, mesa, "ponta", quina, quina + h * Z, k * Y))
        g.soldas += [Solda(f"Aba {onde}, {lado}, {borda}", f"Aba {onde}, {lado}", na, a, b, fora, p.solda_alma, p.fw) for onde, na, borda, a, b, fora in cordoes]
    if not p.solda_na_viga:
        _parafusos(p.furos, g, face * X, X, Z, Y, ("Aba na viga, esq.", alma, "Aba na viga, dir."), "A")
    for k, lado in ((-1, "esq."), (1, "dir.")) if not p.solda_no_apoio else ():
        deste = replace(p.furos_mesa, posicoes=[q for q in p.furos_mesa.posicoes if q[0] * k > 0])
        _parafusos(deste, g, np.zeros(3), Y, Z, -X, (f"Aba {no}, {lado}", mesa))


@dataclass
class _NaChapa:
    """Uma barra da treliça posta na chapa: `u` sai do nó pelo eixo dela e `n` aponta para a quina."""
    diagonal: Diagonal
    no: np.ndarray                                          # encontro dos eixos
    u: np.ndarray
    n: np.ndarray
    liga: float                                             # m, trecho sobre a chapa
    livre: float                                            # e o que segue além dela
    r: float = 0.0                                          # do nó ao começo da barra

    def contorno(self, alem: float = 0.0, borda: float = 0.0, ate: float = math.inf):
        """A aba vista de lado, no plano (x, z), com mais `alem` metros além da chapa e `borda` de cada lado. `ate`: m do eixo, onde ela para do lado da quina."""
        from shapely.geometry import Polygon
        lo, hi = _altura_na_chapa(self.diagonal)
        hi = min(hi, ate)
        lo, hi = lo - borda, hi + borda
        a, b = self.no + self.r * self.u, self.no + (self.r + self.liga + alem) * self.u
        return Polygon([(q[0], q[2]) for q in (a + lo * self.n, b + lo * self.n, b + hi * self.n, a + hi * self.n)])


def _altura_na_chapa(d: Diagonal) -> tuple[float, float]:
    """m, do eixo da barra às bordas dela vistas de lado; a quina da cantoneira fica em cima."""
    s = d.barra.secao
    return (s.yg - s.h, s.yg) if s.forma == "L" else (-s.b / 2, s.b / 2) if s.forma == "TR" and d.vira else (-s.h / 2, s.h / 2)


def _fora_da_chapa(d: Diagonal) -> float:
    """m, quanto a barra ocupa na direção perpendicular à chapa, sem a espessura dela; o tubo passa pela chapa."""
    s = d.barra.secao
    return (s.h if d.vira else s.b) if s.forma in TUBOS else 2 * s.b


def com_tubos(p: Parametros) -> bool:
    return p.tipo in COM_DIAGONAIS and any(d.barra.secao.forma in TUBOS for d in p.diagonais)


def _borda(p: Parametros) -> float:
    """m, quanto a chapa passa de cada lado dos tubos."""
    return lig.borda_do_tubo(p.solda_alma * 2 ** 0.5) / 1000 if com_tubos(p) else 0.0


def a_outra_metade(p: Parametros) -> int | None:
    """Qual das `diagonais` é a outra metade do banzo que acaba no nó."""
    return max(range(len(p.diagonais)), key=lambda k: p.diagonais[k].angulo) if p.banzo_acaba and p.tipo == TRELICA and p.diagonais else None


def _metades_do_banzo(p: Parametros, face: float) -> list[_NaChapa]:
    """As duas metades do banzo que acaba no nó, a de baixo e a outra, cortadas à mesma distância dele e com a `folga` entre elas. As linhas lançadas se encontram
    a `no_x` da borda do lado das barras; o eixo de cada metade corre ao lado da linha dela."""
    outra = p.diagonais[a_outra_metade(p)]
    if not banzo_parafusado(p):
        raise LigacaoInvalida("só o banzo de duas cantoneiras ou de dois perfis U pode acabar no nó")
    if outra.barra.secao.nome != p.pilar.secao.nome or outra.pecas != 2 or outra.vira:
        raise LigacaoInvalida(f"a barra «{outra.barra.nome}», de maior ângulo, é a outra metade do banzo que acaba no nó: ela tem de ter o perfil dele, em duas peças, "
                              "com a quina ou as costas do mesmo lado")
    if not ANGULO_DA_METADE[0] <= outra.angulo <= ANGULO_DA_METADE[1]:
        raise LigacaoInvalida(f"o ângulo da outra metade do banzo tem de ficar entre {ANGULO_DA_METADE[0]:.0f}° e {ANGULO_DA_METADE[1]:.0f}°")
    no, r = (face - p.no_x / 1000) * X, []
    for d in (Diagonal(p.pilar, -90.0, p.n_banzo, p.gabarito_banzo, vira=True), outra):
        a = math.radians(d.angulo)
        n = (-1 if d.vira else 1) * np.array([-math.sin(a), 0, math.cos(a)])
        r.append(_NaChapa(d, no + (face - p.no_x / 1000) * n, np.array([math.cos(a), 0, math.sin(a)]), n, (2 * p.ponta + (d.n - 1) * p.entre_furos) / 1000, 1.25 * d.barra.secao.h))
    while r[0].contorno().distance(r[1].contorno()) < p.folga / 1000 - 1e-9:
        for q in r:
            q.r += p.passo_chapa / 1000 or 0.0025
    return r


def _bissetriz(p: Parametros) -> float:
    """graus com X: por onde o nó em que o banzo acaba é simétrico; zero nos outros."""
    k = a_outra_metade(p)
    return 0.0 if k is None else (p.diagonais[k].angulo - 90) / 2


def _contorno_da_chapa(p: Parametros, barras: list[_NaChapa]) -> list:
    """O que a chapa cobre de cada barra. No banzo de duas peças ela vai só até a borda dos furos, para não aparecer atrás dele."""
    borda, k = _borda(p), a_outra_metade(p)
    return [_no_banzo(p, q) if i == k else q.contorno(borda=borda if q.diagonal.barra.secao.forma in TUBOS else 0.0) for i, q in enumerate(barras)]


def _no_banzo(p: Parametros, q: _NaChapa):
    """Até a borda dos furos e, na alma do U, a um passo das costas dele: a chapa em medidas redondas não aparece atrás do banzo, onde a terça se apoia."""
    fora = max(filas_da_barra(q.diagonal.barra.secao, q.diagonal.gabarito))
    costas = _altura_na_chapa(q.diagonal)[1] - p.passo_chapa / 1000
    return q.contorno(ate=min(fora + p.ponta / 1000, max(costas, fora + 1.25 * p.furos.d / 1000)))


def _face_da_barra(p: Parametros, d: Diagonal, face: float) -> float:
    """m: até onde a barra chega. Na alma, a mais larga que o vão entre as mesas para na ponta delas, e só a chapa entra até a alma (D-4461)."""
    if p.apoio != ALMA or apoio_em_tubo(p):
        return face
    baixo, cima = _reta(p.pilar.secao)
    larga = _fora_da_chapa(d) + (0.0 if d.barra.secao.forma in TUBOS else p.t_chapa / 1000)
    return face + _aba(p) if larga / 2 > min(-baixo, cima) + 1e-6 else face


def _barras_na_chapa(p: Parametros, face: float) -> list[_NaChapa]:
    """Cada barra começa no primeiro ponto do eixo dela em que fica à `folga` do apoio e das barras já postas."""
    if not p.diagonais:
        raise LigacaoInvalida("a treliça não tem barras")
    if len({d.barra.nome for d in p.diagonais}) < len(p.diagonais):
        raise LigacaoInvalida("há duas barras da treliça com o mesmo nome")
    r, folga, outra = [], p.folga / 1000, a_outra_metade(p)
    metades = [] if outra is None else _metades_do_banzo(p, face)
    com_tubo = com_tubos(p)
    parafusadas = [k for k, d in enumerate(p.diagonais) if d.barra.secao.forma not in TUBOS and k != outra]
    if com_tubo and parafusadas and (banzo_parafusado(p) or any(p.diagonais[k].pecas != 2 for k in parafusadas)):          # no apoio, o banzo de duas peças chega parafusado (D-4461)
        raise LigacaoInvalida("o nó mistura tubos, que são soldados na chapa, com " +
                              ("barras parafusadas: use tubos em todas as barras ou em nenhuma" if banzo_parafusado(p) else "barra de uma peça parafusada: use duas peças ou tubo nela"))
    if com_tubo and p.cobre < (menor := max(40.0, 4 * p.solda_alma * 2 ** 0.5)) - 1e-6:       # NBR 8800, 6.2.6.2.3
        raise LigacaoInvalida(f"o comprimento soldado dos tubos tem de ser de pelo menos {math.ceil(menor - 1e-6)} mm: 40 mm e quatro pernas do filete")
    for k, d in enumerate(p.diagonais):
        s, a, nome = d.barra.secao, math.radians(d.angulo), d.barra.nome
        tubos = s.forma in TUBOS
        if s.forma not in ("U", "L", *TUBOS):
            raise LigacaoInvalida(f"a barra «{nome}» tem de ser cantoneira, perfil U ou tubo")
        if tubos and d.pecas != 1:
            raise LigacaoInvalida(f"a barra «{nome}» é tubo: use uma peça só")
        if d.pecas not in (1, 2):
            raise LigacaoInvalida(f"a barra «{nome}» tem de ter uma peça ou duas")
        if d.n < 2 and not tubos:
            raise LigacaoInvalida(f"a barra «{nome}» precisa de pelo menos dois parafusos: com um só ela gira na chapa")
        if k == outra:
            r.append(metades[1])
            continue
        ate = 85.0 if outra is None else p.diagonais[outra].angulo - 5
        if not -85 <= d.angulo <= ate:
            raise LigacaoInvalida(f"o ângulo da barra «{nome}» tem de ficar entre −85° e {ate:.0f}°")
        q = _NaChapa(d, (face - p.no_x / 1000) * X, np.array([math.cos(a), 0, math.sin(a)]), (-1 if d.vira and not tubos else 1) * np.array([-math.sin(a), 0, math.cos(a)]),
                     (p.cobre if tubos else 2 * p.ponta + (d.n - 1) * p.entre_furos) / 1000, max(2.0 * s.b, s.h, 0.10))
        ate_a_barra = _face_da_barra(p, d, face)
        na_face = lambda: not metades and (q.contorno().bounds[0] < ate_a_barra + folga - 1e-9 or (  # noqa: E731
            tubos and not banzo_parafusado(p) and q.contorno(borda=_borda(p)).bounds[0] < face + BORDA_ATE_A_FACE))
        while na_face() or any(q.contorno(VAO).distance(o.contorno(VAO)) < folga - 1e-9 for o in (*metades, *(o for o in r if not any(o is m for m in metades)))):
            q.r += p.passo_chapa / 1000 or 0.0025
            if q.r > VAO / 2:
                raise LigacaoInvalida(f"a barra «{nome}» não cabe entre a mesa e as outras barras: mude o ângulo dela")
        r.append(q)
    return r


def _em_medidas(p: Parametros, contorno) -> list[tuple[float, float]]:
    """Os cantos (x, z) da chapa de nó, m, em medidas redondas a partir da borda presa no apoio."""
    if not p.passo_chapa:
        return list(contorno.simplify(1e-4).exterior.coords[:-1])
    try:
        cantos = medidas_redondas.em_multiplos([(1000 * x, 1000 * z) for x, z in contorno.exterior.coords[:-1]], p.passo_chapa)
    except ValueError as erro:
        raise LigacaoInvalida(str(erro)) from None
    return [(x / 1000, z / 1000) for x, z in cantos]


def comeco_das_barras(p: Parametros) -> list[float]:
    """mm, do encontro dos eixos ao começo de cada barra."""
    face = _costas_do_banzo(p.pilar.secao)[1] if banzo_parafusado(p) else _face(p)
    return [1000 * q.r for q in _barras_na_chapa(p, face)]


def cantos_da_chapa(p: Parametros) -> list[tuple[float, float]]:
    """mm, da chapa de nó, do encontro dos eixos: para fora do apoio e ao longo dele; no banzo que acaba no nó, pela bissetriz das duas metades e no esquadro dela."""
    face = _costas_do_banzo(p.pilar.secao)[1] if banzo_parafusado(p) else _face(p)
    com_caso = replace(p, casos=p.casos or {"": (0.0,) * len(p.diagonais)})                # a forma não depende deles
    g = math.radians(_bissetriz(p))
    do_no = [(1000 * float(x - face) + p.no_x, 1000 * float(z)) for x, _y, z in montar(com_caso).peca(CHAPA_DE_NO).poligonos[0]]
    return [(math.cos(g) * x + math.sin(g) * z, math.cos(g) * z - math.sin(g) * x) for x, z in do_no]


def sobra_minima(s: SecaoAco) -> float:
    """mm acima da chapa de nó que o apoio que acaba ali tem de ter: no perfil I, nenhum; no tubo e no T, a maior medida da seção, e no tubo redondo mais um quarto dela (D-4461)."""
    return 0.0 if s.forma == "I" else (1250 if s.forma == "TC" else 1000) * max(s.h, s.b)


def _trelica(p: Parametros, g: Ligacao) -> None:
    """A chapa de nó no plano da alma, soldada na mesa do pilar ou banzo I, na parede do que é tubo ou na ponta da alma do banzo T, ou parafusada no banzo de peças duplas, e as
    barras de cantoneira ou U parafusadas nela, em corte duplo quando são de duas peças, ou os tubos rasgados e soldados. A linha dos furos fica fora do eixo da barra, e essa
    excentricidade entra no cálculo."""
    from shapely.geometry import LineString, box
    from shapely.ops import unary_union
    t = p.t_chapa / 1000
    if banzo_parafusado(p):
        tras, face = _costas_do_banzo(p.pilar.secao)
        if p.banzo_acaba:
            _no_que_quebra_o_banzo(p, g, face)
            return
        barras, meio = _barras_na_chapa(p, face), (2 * p.ponta + (p.n_banzo - 1) * p.entre_furos) / 2000
        contorno = unary_union([*_contorno_da_chapa(p, barras), box(max(tras, filas_do_banzo(p)[0] - p.ponta / 1000), -meio, face, meio)]).convex_hull
        cantos = _em_medidas(p, contorno)
        g.pecas.append(Peca(CHAPA_DE_NO, [np.array([x * X + z * Z for x, z in cantos])], t, p.aco_chapa))
        _banzo(p, g, max(abs(z) for _x, z in cantos))
        (_tubos_da_trelica if com_tubos(p) else _barras_da_trelica)(p, g, barras)
        return
    no_t = banzo_t(p)
    face, h = p.pilar.secao.h / 2 if no_t else _face(p), p.altura_chapa / 1000
    barras = _barras_na_chapa(p, face)
    meio = medidas_redondas.arredondar(1000 * float(np.mean([(q.no + q.r * q.u)[2] for q in barras])), p.passo_chapa) / 1000
    contorno = unary_union([*_contorno_da_chapa(p, barras), LineString([(face, meio - h / 2), (face, meio + h / 2)])]).convex_hull
    pe = [face * X + (meio + k * h / 2) * Z for k in (-1, 1)]
    cantos = _em_medidas(p, contorno)
    if p.fim_do_pilar is not None and 0 <= p.fim_do_pilar < sobra_minima(p.pilar.secao):
        raise LigacaoInvalida(f"o apoio acaba {_inteiro(p.fim_do_pilar)} mm acima da chapa de nó: o {'T' if no_t else 'tubo'} tem de passar dela pelo menos "
                              f"{math.ceil(sobra_minima(p.pilar.secao) - 1e-6)} mm, para a parede que recebe a chapa ter continuação (D-4461)")
    if p.fim_do_pilar is not None and p.fim_do_pilar < 0:
        raise LigacaoInvalida("a chapa de nó passa do topo do pilar: suba o pilar até ela")
    (_banzo_t if no_t else _apoiar)(p, g, None if p.fim_do_pilar is None else max(z for _x, z in cantos) + p.fim_do_pilar / 1000)
    if len(g.extremos) == 1 and max(z for _x, z in cantos) + p.fim_do_pilar / 1000 > -g.extremos[-1].origem[2] + 1e-6:
        g.cortado = p.pilar.nome
    if abs(meio) + h / 2 > -g.extremos[-1].origem[2]:
        raise LigacaoInvalida("a chapa de nó sai do trecho de pilar da análise: diminua o ângulo das barras")
    g.pecas.append(Peca(CHAPA_DE_NO, [np.array([x * X + z * Z for x, z in cantos])], t, p.aco_chapa))
    if no_t:
        _continuar_a_alma(p, g, face, meio, h)
    for lado, txt in () if no_t else ((-1, "esquerda"), (1, "direita")):
        g.soldas.append(Solda(f"{CHAPA_DE_NO}, {txt}", CHAPA_DE_NO, _no_apoio(p), *pe, lado * Y, p.solda_alma, p.fw))
    if apoio_em_tubo(p):
        torta = next((d.barra.nome for d in p.diagonais if d.pecas == 1 and d.barra.secao.forma not in TUBOS), "")
        if torta:
            raise LigacaoInvalida(f"a barra «{torta}», de uma peça só, puxa ao lado da chapa e a dobraria na parede do tubo: use duas peças ou tubo")
        s, (larga, funda) = p.pilar.secao, _lados_do_apoio(p)
        g.apoio = lm.ApoioEmTubo(p.pilar.nome, _no_apoio(p), pt.Parede(
            s.forma == "TC", 1000 * larga, 1000 * funda, 1000 * s.tw, p.pilar.aco.fy, p.pilar.aco.fu, p.t_chapa, p.altura_chapa, p.uso_do_apoio / 100),
            face * X + meio * Z, X, Z)
    if not com_tubos(p):
        _barras_da_trelica(p, g, barras)
        return
    _barras_da_trelica(p, g, barras, so=tuple(k for k, d in enumerate(p.diagonais) if d.barra.secao.forma not in TUBOS))
    _tubos_da_trelica(p, g, barras)
    _na_ordem_das_barras(p, g)


def _na_ordem_das_barras(p: Parametros, g: Ligacao) -> None:
    ordem = {d.barra.nome: k for k, d in enumerate(p.diagonais, 1)}
    g.extremos.sort(key=lambda e: ordem.get(e.barra, 0))


def _no_que_quebra_o_banzo(p: Parametros, g: Ligacao, face: float) -> None:
    """As duas metades do banzo acabam na chapa, que passa a força de uma à outra. A de baixo fica presa na ponta de lá, e a outra é uma barra carregada."""
    from shapely.ops import unary_union
    if len(p.diagonais) < 2:
        raise LigacaoInvalida("no nó em que o banzo acaba chega pelo menos uma barra da alma: sem ela, é só uma emenda do banzo")
    if p.n_banzo < 2:
        raise LigacaoInvalida(f"o banzo «{p.pilar.nome}» precisa de pelo menos dois parafusos por fila")
    if p.pilar.nome in {d.barra.nome for d in p.diagonais}:
        raise LigacaoInvalida("as duas metades do banzo têm o mesmo nome")
    barras, a_de_ca = _barras_na_chapa(p, face), _metades_do_banzo(p, face)[0]
    contorno = unary_union([_no_banzo(p, a_de_ca), *_contorno_da_chapa(p, barras)]).convex_hull
    if p.passo_chapa:                                       # a partir da borda de trás, no esquadro da bissetriz das duas metades: a chapa do nó simétrico sai simétrica
        b, no = math.radians(_bissetriz(p)), face - p.no_x / 1000
        para, corre = np.array([math.cos(b), math.sin(b)]), np.array([-math.sin(b), math.cos(b)])
        do_no = [(np.array(c) - (no, 0.0)) @ np.array([para, corre]).T for c in contorno.exterior.coords[:-1]]
        try:
            redonda = np.array(medidas_redondas.pela_bissetriz([1000 * c for c in do_no], p.passo_chapa)) / 1000
        except ValueError as erro:
            raise LigacaoInvalida(str(erro)) from None
        cantos = [(no + x * para[0] + z * corre[0], x * para[1] + z * corre[1]) for x, z in redonda]
    else:
        cantos = _em_medidas(p, contorno)
    g.pecas.append(Peca(CHAPA_DE_NO, [np.array([x * X + z * Z for x, z in cantos])], p.t_chapa / 1000, p.aco_chapa))
    outra = a_outra_metade(p)
    for q in (a_de_ca, barras[outra]):                       # 1,25 altura além da chapa, como no banzo contínuo
        q.livre = max(float((x * X + z * Z - q.no) @ q.u) for x, z in cantos) - q.r - q.liga + 1.25 * q.diagonal.barra.secao.h
    _barras_da_trelica(p, g, [a_de_ca], preso=True)
    if com_tubos(p):
        _barras_da_trelica(p, g, barras, so=(outra,))
        _tubos_da_trelica(p, g, barras)
        _na_ordem_das_barras(p, g)
    else:
        _barras_da_trelica(p, g, barras)


def banzo_parafusado(p: Parametros) -> bool:
    return p.tipo == TRELICA and p.pilar.secao.forma in ("L", "U")


def no_banzo_duplo(p: Parametros, g: Ligacao) -> tuple[float, float]:
    """mm do nó, de onde a onde a chapa fica entre os dois perfis do banzo. No que acaba no nó, até onde ela vai ao longo de cada metade, a de baixo com sinal menos."""
    if p.banzo_acaba:
        cantos = 1000 * g.peca(CHAPA_DE_NO).poligonos[0] - (1000 * _costas_do_banzo(p.pilar.secao)[1] - p.no_x) * X
        a = math.radians(p.diagonais[a_outra_metade(p)].angulo)
        return float(cantos[:, 2].min()), float((cantos @ np.array([math.cos(a), 0.0, math.sin(a)])).max())
    from shapely.geometry import Polygon, box
    dentro = Polygon(g.peca(CHAPA_DE_NO).poligonos[0][:, [0, 2]]).intersection(box(-VAO, -VAO, _costas_do_banzo(p.pilar.secao)[1], VAO))
    return 1000 * dentro.bounds[1], 1000 * dentro.bounds[3]


def banzo_t(p: Parametros) -> bool:
    """A chapa de nó continua a alma do T, no mesmo plano, com penetração total."""
    return p.tipo == TRELICA and p.pilar.secao.forma == "T"


def _banzo_t(p: Parametros, g: Ligacao, fim: float | None = None) -> float:
    """O T do banzo com a mesa para trás, preso nas duas pontas; devolve o x da ponta da alma. `fim`: o z em que ele acaba, com a ponta solta."""
    b, H = p.pilar, max(p.altura_chapa / 1000 + 2 * 1.25 * p.pilar.secao.h, 4 * p.pilar.secao.h) / 2
    g.pecas += perfil_i(b, -H * Z, (H if fim is None else min(fim, H)) * Z, Y, -X)
    eixos = np.array([Z, Y, -X])
    g.extremos += [*([lm.Extremo(b.nome, H * Z, eixos, True)] if fim is None else []), lm.Extremo(b.nome, -H * Z, -eixos, True)]
    return b.secao.h / 2


def _continuar_a_alma(p: Parametros, g: Ligacao, face: float, meio: float, h: float) -> None:
    """Os cantos da chapa entram na borda da alma do T: a malha das duas passa pelos mesmos nós, como numa solda de penetração total."""
    alma = g.peca(f"{p.pilar.nome} alma")
    z = [q[2] for q in alma.poligonos[0]]
    x = [q[0] for q in alma.poligonos[0]]
    alma.poligonos = [np.array([(a, 0.0, b) for a, b in ((min(x), min(z)), (face, min(z)), (face, meio - h / 2), (face, meio + h / 2), (face, max(z)), (min(x), max(z)))])]


def _costas_do_banzo(s: SecaoAco) -> tuple[float, float]:
    """x (m) da borda de trás e da borda do lado das barras, a partir do eixo do banzo: o da cantoneira passa a `yg` da quina, que fica para trás."""
    return (-s.yg, s.h - s.yg) if s.forma == "L" else (-s.h / 2, s.h / 2)


def filas_do_banzo(p: Parametros) -> list[float]:
    """x (m) de cada fila de parafusos, a partir do eixo do banzo."""
    s = p.pilar.secao
    x = filas_da_barra(s, p.gabarito_banzo)
    return [-x[0]] if s.forma == "L" else x                 # a quina do banzo fica para trás


def filas_da_barra(s: SecaoAco, q: float | None) -> list[float]:
    """m, do eixo da barra a cada fila de parafusos, para cima. `q`: o gabarito em mm; nada = o usual."""
    if s.forma == "L":
        return [s.yg - (gabarito_da_aba(s) if q is None else q / 1000)]
    q = (0.0 if s.h < 0.150 else 0.005 * round(0.55 * s.h / 0.005)) if q is None else q / 1000
    return [-q / 2, q / 2] if q else [0.0]


def _banzo(p: Parametros, g: Ligacao, meia_chapa: float) -> None:
    """O banzo contínuo de duas cantoneiras ou dois U, preso nas duas pontas, com 1,25 altura dele além da chapa."""
    b, t = p.pilar, p.t_chapa / 1000
    s = b.secao
    if p.n_banzo < 2:
        raise LigacaoInvalida(f"o banzo «{b.nome}» precisa de pelo menos dois parafusos por fila")
    H = meia_chapa + 1.25 * s.h
    na_chapa = _encostar(b, g, -H * Z, H * Z, -X if s.forma == "L" else X, t, COSTAS, ("de dentro", "de fora"))
    z0 = -(p.n_banzo - 1) * p.entre_furos / 2
    furos = replace(p.furos, posicoes=[(z0 + i * p.entre_furos, 1000 * x) for i in range(p.n_banzo) for x in filas_do_banzo(p)])
    _parafusos(furos, g, np.zeros(3), Z, X, Y, (na_chapa[0], CHAPA_DE_NO, na_chapa[1]), f"{b.nome}-", 0)
    eixos = np.array([Z, Y, -X])
    g.extremos += [lm.Extremo(b.nome, H * Z, eixos, True), lm.Extremo(b.nome, -H * Z, -eixos, True)]


def _encostar(b: Barra, g: Ligacao, a, c, n, t: float, lados, mesas: tuple[str, str] = ("de cima", "de baixo"), chapa: str = CHAPA_DE_NO) -> list[str]:
    """As peças da barra, de `a` a `c` no eixo dela, encostadas na chapa de espessura `t`, uma em cada um dos `lados`. A quina da cantoneira, ou a primeira das
    `mesas` do U, fica para o lado `n`. Devolve a aba ou a alma de cada uma, que é a que encosta."""
    s, r = b.secao, []
    for lado, txt in lados:
        y, parte = lado * (t + s.tw) / 2 * Y, "aba na chapa" if s.forma == "L" else "alma"
        lugar = f", {txt}" if txt else ""
        r.append(f"{b.nome} {parte}{lugar}")
        if s.forma == "L":
            quina = (s.yg - s.tw / 2) * n + y                                                  # encontro dos planos médios das duas abas
            g.pecas += [Peca(r[-1], [_faixa(a + quina, c + quina, (s.tw / 2 - s.h) * n)], s.tw, b.aco, lm.PERFIL, b.nome),
                        Peca(f"{b.nome} aba livre{lugar}", [_faixa(a + quina, c + quina, lado * (s.b - s.tw / 2) * Y)], s.tw, b.aco, lm.PERFIL, b.nome)]
        else:
            x = (s.h - s.tf) / 2 * n
            g.pecas.append(Peca(r[-1], [_faixa(a - x + y, c - x + y, 2 * x)], s.tw, b.aco, lm.PERFIL, b.nome))
            for k, mesa in zip((1, -1), mesas):
                g.pecas.append(Peca(f"{b.nome} mesa {mesa}{lugar}", [_faixa(a + k * x + y, c + k * x + y, lado * (s.b - s.tw / 2) * Y)], s.tf, b.aco,
                                    lm.PERFIL, b.nome))
        if chapa:
            g.contatos.append((chapa, r[-1]))
    return r


def _barras_da_trelica(p: Parametros, g: Ligacao, barras: list[_NaChapa], *, preso: bool = False, so: tuple[int, ...] | None = None, chapa: str = CHAPA_DE_NO) -> None:
    """`so`: quais das `barras`, nada = todas. `preso`: a ponta de lá não se move, e não leva esforço."""
    t, outra = p.t_chapa / 1000, a_outra_metade(p)
    for k, q in enumerate(barras):
        if so is not None and k not in so:
            continue
        barra, u, n, uma = q.diagonal.barra, q.u, q.n, q.diagonal.pecas == 1
        s, nome, a, c = barra.secao, barra.nome, q.no + q.r * u, q.no + (q.r + q.liga + q.livre) * u
        lados = ((COSTAS[q.diagonal.atras][0], ""),) if uma else COSTAS
        abas = _encostar(barra, g, a, c, n, t, lados, chapa=chapa)
        furos = replace(p.furos, posicoes=[(p.ponta + i * p.entre_furos, 1000 * v) for i in range(q.diagonal.n) for v in filas_da_barra(s, q.diagonal.gabarito)])
        atravessa = (chapa, abas[0]) if uma and q.diagonal.atras else (abas[0], chapa, *abas[1:])        # de −Y para +Y
        _parafusos(furos, g, a, u, n, Y, atravessa, f"{nome}-", 0)
        fora = excentrica(q.diagonal, t, lados)
        eixos = np.array([u, np.cross(n, u), n])
        if preso:
            g.extremos.append(lm.Extremo(nome, c, eixos, True))
            continue
        # na metade do banzo que acaba no nó, o cortante e o momento que ela leva no plano da chapa
        plano = len(barras) if k == outra else math.inf
        em = lambda v, i: v[i] if i < len(v) else 0.0  # noqa: E731
        g.extremos.append(lm.Extremo(nome, c + fora, eixos, False, q.no + fora,
                                     {caso: (em(v, k), 0.0, em(v, plano), 0.0, em(v, plano + 1), 0.0) for caso, v in p.casos.items()}, FORA_DO_PLANO))


def excentrica(d: Diagonal, t: float, lados) -> np.ndarray:
    """A força corre no centro de gravidade da barra: na de uma peça só, ao lado da chapa (D-3235)."""
    s = d.barra.secao
    return lados[0][0] * (t / 2 + s.xg) * Y if d.pecas == 1 else 0 * Y


def _tubos_da_trelica(p: Parametros, g: Ligacao, barras: list[_NaChapa], pes=None) -> None:
    """Os tubos rasgados na ponta, com a chapa no plano do eixo e quatro cordões, nos dois lados de cada parede cortada. `pes`: os trechos (a, b) em que a chapa se solda
    nos perfis; nada = o da primeira solda."""
    from shapely.geometry import LineString, Polygon
    t, contorno = p.t_chapa / 1000, g.peca(CHAPA_DE_NO).poligonos[0][:, [0, 2]]
    if pes:
        no_apoio = []
    elif g.soldas:
        no_apoio = [np.array(q)[[0, 2]] for q in (g.soldas[0].a, g.soldas[0].b)]
    elif p.banzo_acaba:                                      # nas duas metades do banzo, a última fila de cada uma
        no_apoio = []
    elif g.parafusos:                                        # no banzo duplo, a última fila dele
        no_apoio = [(max(b.centro[0] for b in g.parafusos), f(b.centro[2] for b in g.parafusos)) for f in (min, max)]
    else:                                                    # no banzo T, a solda de topo na ponta da alma
        no_apoio = [q for q in contorno if q[0] < min(contorno[:, 0]) + 1e-6]
    pes = [tuple(tuple(1000 * np.array(x)[[0, 2]]) for x in q) for q in pes] if pes else [tuple(tuple(1000 * np.array(q)) for q in no_apoio)]
    if p.banzo_acaba:
        face, pes = _costas_do_banzo(p.pilar.secao)[1], []
        for q in (_metades_do_banzo(p, face)[0], barras[a_outra_metade(p)]):
            fila = q.no + min(filas_da_barra(q.diagonal.barra.secao, q.diagonal.gabarito)) * q.n
            pes.append(tuple(tuple(1000 * (fila + x * q.u)[[0, 2]]) for x in (q.r + p.ponta / 1000, q.r + q.liga - p.ponta / 1000)))
    na_conta = cn.Chapa(tuple(map(tuple, 1000 * contorno)), p.t_chapa, p.aco_chapa, tuple(pes), p.solda_alma * 2 ** 0.5)
    for k, q in enumerate(barras):
        if q.diagonal.barra.secao.forma not in TUBOS:
            continue
        barra, u, n = q.diagonal.barra, q.u, q.n
        s, nome, a = barra.secao, barra.nome, q.no + q.r * q.u
        meia = _altura_na_chapa(q.diagonal)[1]
        # a chapa pode seguir além do trecho soldado, quando outras barras a alongam; o rasgo vai até onde ela sai do tubo
        sai = max((float((np.array(v) - a[[0, 2]]) @ u[[0, 2]]) for y in np.linspace(-meia, meia, 9)
                   for x in [LineString([(a + y * n)[[0, 2]], (a + y * n + VAO * u)[[0, 2]]]).intersection(Polygon(contorno))] if not x.is_empty
                   for v in getattr(x, "coords", [])), default=q.liga)
        rasgo = max(sai, q.liga) + lig.ALEM_DO_RASGO / 1000
        if p.passo_chapa:
            rasgo = p.passo_chapa * math.ceil(1000 * rasgo / p.passo_chapa - 1e-4) / 1000
        fim = rasgo + q.livre
        em = lambda x, v, y, a=a, u=u, n=n: a + x * u + v * n + y * Y  # noqa: E731
        paredes = _paredes_do_tubo(q.diagonal, t)
        for j, (v0, y0, v1, y1) in enumerate(paredes):
            corta = y0 * y1 < 0
            cortada = corta or min(abs(y0), abs(y1)) < 1e-9
            lado = "de cima" if v0 + v1 > 1e-9 else "de baixo"
            if s.forma == "TR":
                da_parede = f"{nome} parede {lado}" if corta else f"{nome} lateral, {'dir.' if y0 > 0 else 'esq.'}"
            else:
                da_parede = f"{nome} face {j + 1}"
            if not cortada:
                pol = [em(0, v0, y0), em(fim, v0, y0), em(fim, v1, y1), em(0, v1, y1)]
            elif corta:                                     # a chapa passa pelo meio da parede
                pol = [em(x, v0, y) for x, y in ((0, y0), (fim, y0), (fim, y1), (0, y1), (0, math.copysign(t / 2, y1)), (rasgo, math.copysign(t / 2, y1)),
                                                 (rasgo, math.copysign(t / 2, y0)), (0, math.copysign(t / 2, y0)))]
            else:                                           # a quina do tubo redondo fica na chapa
                (vq, yq), (vf, yf) = ((v0, y0), (v1, y1)) if abs(y0) < abs(y1) else ((v1, y1), (v0, y0))
                c = t / 2 / abs(yf)
                vc, yc = vq + c * (vf - vq), yq + c * (yf - yq)
                pol = [em(0, vf, yf), em(fim, vf, yf), em(fim, vq, yq), em(rasgo, vq, yq), em(rasgo, vc, yc), em(0, vc, yc)]
            g.pecas.append(Peca(da_parede, [np.array(pol)], s.tw, barra.aco, lm.PERFIL, nome))
            if cortada:
                para_cima, ys = 1.0 if v0 + v1 > 0 else -1.0, (-t / 2, t / 2) if corta else (math.copysign(t / 2, yf),)
                for y in ys:
                    v = v0 if corta else vc
                    g.soldas.append(Solda(f"{nome}, solda {lado}, {'dir.' if y > 0 else 'esq.'}", da_parede, CHAPA_DE_NO, em(0, v, y), em(q.liga, v, y),
                                          para_cima * n, p.solda_alma, p.fw))
        largura, fora = 2000 * meia, 1000 * _fora_da_chapa(q.diagonal)
        ec = largura / math.pi if s.forma == "TC" else (fora ** 2 + 2 * fora * largura) / (4 * (fora + largura))
        tubo = cn.Tubo(1e6 * s.area, 1000 * s.tw, ec, p.solda_alma * 2 ** 0.5, barra.aco)
        g.tubos.append(lm.TuboRasgado(nome, g.soldas[-1].de, CHAPA_DE_NO, na_conta, cn.Ponta(tuple(1000 * a[[0, 2]]), tuple(u[[0, 2]]), 1000 * q.liga, largura, tubo=tubo),
                                        1000 * rasgo, s.forma == "TC", fora))
        g.extremos.append(lm.Extremo(nome, a + fim * u, np.array([u, np.cross(n, u), n]), False, q.no,
                                     {caso: (v[k] if k < len(v) else 0.0, 0.0, 0.0, 0.0, 0.0, 0.0) for caso, v in p.casos.items()}, FORA_DO_PLANO))


def _paredes_do_tubo(d: Diagonal, t: float) -> list[tuple[float, float, float, float]]:
    """(n, y, n, y), m: as paredes planas do tubo, no plano médio. No redondo, faces com a mesma área dele."""
    s = d.barra.secao
    pequeno = LigacaoInvalida(f"o tubo «{d.barra.nome}» é estreito demais para a chapa de {1000 * t:.1f} mm".replace(".", ",", 1))
    if s.forma == "TR":
        v, y = _altura_na_chapa(d)[1] - s.tw / 2, (_fora_da_chapa(d) - s.tw) / 2
        if y < t / 2 + 0.005:
            raise pequeno
        return [(v, -y, v, y), (-v, -y, -v, y), (-v, y, v, y), (-v, -y, v, -y)]
    passo = 2 * math.pi / FACES_DO_TUBO
    raio = math.pi * (s.h - s.tw) / (2 * FACES_DO_TUBO * math.sin(passo / 2))
    if raio * math.sin(passo) < t / 2 + 0.002:
        raise pequeno
    p = [(raio * math.cos(k * passo), raio * math.sin(k * passo)) for k in range(FACES_DO_TUBO)]
    p = [tuple(0.0 if abs(x) < 1e-12 else x for x in q) for q in p]
    return [(*a, *b) for a, b in zip(p, p[1:] + p[:1])]


def gabarito_da_aba(s: SecaoAco) -> float:
    """m, da quina à linha dos furos na aba que encosta na chapa, a da altura da seção."""
    return 0.005 * round(0.55 * s.h / 0.005)


def cunha_de_la(p: Parametros) -> Cunha:
    """As mesas da viga do outro lado da emenda, saindo dela. Quando a abertura é a da mesma peça, dentro de `QUEBRA_NA_TALA`, as mesas atravessam a emenda sem quebra."""
    q, cone = p.viga.cunha, p.cone_outro
    if cone is None or abs(cone + p.viga.cone) <= QUEBRA_NA_TALA:
        return Cunha(q.h, -q.sobe_cima, -q.sobe_baixo)
    return cunha(q.h, cone, p.viga.reta)


def _outra_viga(p: Parametros, g: Ligacao, x0: float) -> Barra:
    """A viga do outro lado da emenda, presa na ponta."""
    b, q = Barra(f"{p.viga.nome} (outro lado)", p.viga.secao, p.viga.aco), cunha_de_la(p)
    x1 = x0 + max(1.1 * b.secao.h, 0.25)
    g.pecas += _trecho(b, q, x0, x1, -1)
    g.extremos.append(_extremo(b, q, x1, -1, preso=True))
    return b


def _emenda_topo(p: Parametros, g: Ligacao) -> None:
    t, daqui, de_la = p.t_chapa / 1000, p.viga.cunha, cunha_de_la(p)
    b = _outra_viga(p, g, t)
    (a, c), (d, e) = daqui.faces(t), de_la.faces(t)
    faces = min(a, d), max(c, e)
    g.pecas += [_chapa_de_topo(p, "Chapa de topo", t / 2, faces), _chapa_de_topo(p, "Chapa de topo (outro lado)", -t / 2, faces)]
    _ponta_da_viga(p, g, t, 0.0)
    g.contatos.append(("Chapa de topo", "Chapa de topo (outro lado)"))
    g.soldas += _soldas_na_ponta(p, p.viga, daqui, t, "Chapa de topo", "") + _soldas_na_ponta(p, b, de_la, t, "Chapa de topo (outro lado)", "Outro lado: ", -1)
    _parafusos(p.furos, g, np.zeros(3), Y, Z, -X, ("Chapa de topo", "Chapa de topo (outro lado)"))


def _emenda_talas(p: Parametros, g: Ligacao) -> None:
    """Uma tala em cada mesa, por fora, e duas na alma. As posições dos furos são da ponta de cada viga e repetem-se do outro lado."""
    s, meia, t, tm = p.viga.secao, p.folga / 2000, p.t_chapa / 1000, p.t_tala / 1000
    if s.forma == "T":
        raise LigacaoInvalida("o T não tem as duas mesas para as talas: use a emenda com chapas de topo")
    b, daqui, de_la = _outra_viga(p, g, meia), p.viga.cunha, cunha_de_la(p)
    _ponta_da_viga(p, g, meia, 0.0)
    if p.furos_mesa.posicoes:
        comp = meia + max(x for x, _ in p.furos_mesa.posicoes) / 1000 + 1.75 * p.furos_mesa.d / 1000
        for k, nome, (larg, _) in zip((1, -1), ("superior", "inferior"), _mesas(s)):
            sobe, la = (daqui.sobe_cima, de_la.sobe_cima) if k > 0 else (daqui.sobe_baixo, de_la.sobe_baixo)
            if abs(sobe + la) > QUEBRA_NA_TALA:
                raise LigacaoInvalida(f"a mesa {nome} muda de inclinação na emenda, e a tala teria de ser dobrada: use a emenda com chapas de topo")
            d = np.array([1.0, 0.0, sobe]) / math.hypot(1.0, sobe)                                # a tala acompanha a mesa
            fora = k * np.array([-d[2], 0.0, d[0]])
            z0, na_face = k * s.h / 2 * Z + tm / 2 * fora, k * s.h / 2 * Z
            tala = f"Tala {nome}"
            g.pecas.append(Peca(tala, [_faixa(-comp * d - larg / 2 * Y + z0, comp * d - larg / 2 * Y + z0, larg * Y)], tm, p.aco_chapa))
            for lado, v in ((1, p.viga), (-1, b)):
                mesa = f"{v.nome} mesa {nome}"
                g.contatos.append((tala, mesa))
                _parafusos(p.furos_mesa, g, lado * meia * d + (na_face if sobe else 0 * Z), lado * d, Y, -fora, (tala, mesa), "M")
    if p.furos.posicoes:
        comp = meia + max(x for x, _ in p.furos.posicoes) / 1000 + 1.75 * p.furos.d / 1000
        h = p.altura_chapa / 1000
        (_, ts), (_, ti) = _mesas(s)
        if any(min(cima - ts, -baixo - ti) < h / 2 + _ate_a_parte_reta(s) - 1e-9 for baixo, cima in (daqui.no_trecho(0.0, comp), de_la.no_trecho(0.0, comp))):
            raise LigacaoInvalida("a tala da alma é mais alta que a parte reta da alma")
        for k, nome in ((1, "direita"), (-1, "esquerda")):
            y = k * (s.tw + t) / 2 * Y
            g.pecas.append(Peca(f"Tala da alma, {nome}", [_faixa(-comp * X - h / 2 * Z + y, comp * X - h / 2 * Z + y, h * Z)], t, p.aco_chapa))
            g.contatos += [(f"{v.nome} alma", f"Tala da alma, {nome}") for v in (p.viga, b)]
        for lado, v in ((1, p.viga), (-1, b)):
            _parafusos(p.furos, g, lado * meia * X, lado * X, Z, Y, ("Tala da alma, esquerda", f"{v.nome} alma", "Tala da alma, direita"), "A")


def _base_de_pilar(p: Parametros, g: Ligacao) -> None:
    """O pilar soldado na placa, com os esforços aplicados na face de baixo dela, e o bloco como apoio."""
    s, t, d = p.pilar.secao, p.t_chapa / 1000, p.furos.d
    lx, ly = p.placa_x / 1000, p.placa_y / 1000
    a = p.ancoragem and replace(p.ancoragem, d=d, hef=p.embutimento)
    if a:
        _conferir_ancoragem(a, p.furos.posicoes)
    if a is None and d not in bp.TABELA_18:
        raise LigacaoInvalida("o chumbador tem de ter um dos diâmetros da Tabela 18 da NBR 8800: de 3/4\" a 2\"")
    if not p.furos.posicoes:
        raise LigacaoInvalida("a placa de base não tem chumbadores")
    if a is None and not 4 <= len(p.furos.posicoes) <= 8:
        raise LigacaoInvalida("a base tem de ter de 4 a 8 chumbadores: fora disso a Tabela 18 da NBR 8800 não vale, e com ela o arrancamento")
    if lx < s.h + 2 * p.solda_mesa / 1000 or ly < max(s.b, *(m[0] for m in s.mesas or ((s.b, 0),))):
        raise LigacaoInvalida("a placa de base é menor que o perfil do pilar com a solda")
    if p.bloco_x < p.placa_x or p.bloco_y < p.placa_y:
        raise LigacaoInvalida("o bloco de concreto é menor que a placa de base")
    if p.bloco_x / 2 - abs(p.bloco_dx) < p.placa_x / 2 or p.bloco_y / 2 - abs(p.bloco_dy) < p.placa_y / 2:
        raise LigacaoInvalida("a placa de base passa da borda do bloco de concreto")
    if any(abs(x) >= p.placa_x / 2 or abs(y) >= p.placa_y / 2 for x, y in p.furos.posicoes):
        raise LigacaoInvalida("há chumbador fora da placa de base")
    medida = bp.Chumbador("", np.zeros(3), (), d, p.embutimento, a)
    if any(math.dist(q, w) < medida.arruela[0] for i, q in enumerate(p.furos.posicoes) for w in p.furos.posicoes[:i]):
        raise LigacaoInvalida("as arruelas de dois chumbadores se sobrepõem: afaste-os")
    if p.embutimento > p.bloco_h - 50:
        raise LigacaoInvalida("o chumbador atravessa o bloco: aumente a altura do bloco ou diminua o embutimento")
    vizinhas = tuple(tuple(v.no_lugar(p) for v in no) for no in p.vizinhas)
    for v in (v for no in vizinhas for v in no):
        if not v.divisa(p.placa_x, p.placa_y)[1]:
            raise LigacaoInvalida(f"a placa de base bate na de {v.nome}, ao lado: faça uma placa só para os dois pilares ou diminua as placas")
    chave = None
    if p.cortante == bp.CHAVE:
        if p.chave_altura <= p.argamassa or p.chave_altura >= p.bloco_h:
            raise LigacaoInvalida("a placa de cisalhamento tem de passar da argamassa e caber no bloco")
        if p.chave_largura > p.placa_y:
            raise LigacaoInvalida("a placa de cisalhamento é mais larga que a placa de base")
        if p.chave_cruz and p.chave_largura > p.placa_x:
            raise LigacaoInvalida("a placa de cisalhamento em cruz é mais larga que a placa de base")
        if any(abs(c[3]) > 1e-9 or abs(c[1]) > 1e-9 and not p.chave_cruz for c in p.casos.values()):
            raise LigacaoInvalida("a placa de cisalhamento em cruz não leva a torção Mx: escolha o atrito ou os chumbadores" if p.chave_cruz else
                                  "a placa de cisalhamento só leva o cortante na direção da alma: com Vy, ponha-a em cruz; com Mx, escolha o atrito ou os chumbadores")
        na_placa = lambda u, v: abs(u) < (p.chave_t + medida.furo) / 2 and abs(v) < (p.chave_largura + medida.furo) / 2  # noqa: E731
        if any(na_placa(x, y) or p.chave_cruz and na_placa(y, x) for x, y in p.furos.posicoes):
            raise LigacaoInvalida("há chumbador no lugar da placa de cisalhamento: afaste-o ou diminua a largura dela")
        chave = bp.Chave(p.chave_altura, p.chave_largura, p.chave_t, p.aco_chapa.fy, p.chave_cruz)
    placa = "Placa de base"
    g.base = bp.Base(placa, p.placa_x, p.placa_y, p.t_chapa, p.bloco_x, p.bloco_y, p.bloco_h, p.fck, p.argamassa, p.cortante, [
        bp.Chumbador(f"B{k + 1}", x / 1000 * X + y / 1000 * Y, (placa,), d, p.embutimento, a) for k, (x, y) in enumerate(p.furos.posicoes)], chave, s.h * 1000, a,
        tuple(1000 * v for v in max(s.mesas or ((s.b, s.tf),))), 1000 * max(t for _b, t in s.mesas or ((s.b, s.tf),)), p.bloco_dx, p.bloco_dy, vizinhas)
    do_no = max((z for no in p.nos for _x, _y, z in no.contorno), default=0.0) / 1000
    H = t + max(1.1 * s.h, 0.25, do_no + s.h / 2 if p.nos else 0.0, ligacao_reforcos().altura_na_base(p))
    if p.contra is not None:
        if p.nos:
            raise LigacaoInvalida("a base já tem a chapa de nó do contraventamento do modelo: tire a digitada")
        if s.forma != "I":
            raise LigacaoInvalida("a chapa de nó do contraventamento digitada só vale com pilar I ou H")
        H = max(H, ligacao_contravento().altura(p) + s.h / 2)
    pecas, soldas, cg, alto = pe_do_perfil(p, p.pilar, t * Z, H * Z, placa)
    g.pecas += [Peca(placa, [_faixa(-lx / 2 * X - ly / 2 * Y + t / 2 * Z, lx / 2 * X - ly / 2 * Y + t / 2 * Z, ly * Y)], t, p.aco_chapa), *pecas]
    g.soldas += soldas
    ligacao_reforcos().na_base(p, g, placa)
    casos = {k: np.array(v, float) for k, v in p.casos.items()}
    for no in p.nos:
        _no_na_base(p, g, no, [q for q in pecas if q.barra == p.pilar.nome], cg, casos)
    ligacao_reforcos().dar_lugar_ao_no(p, g, placa)
    g.extremos.append(lm.Extremo(p.pilar.nome, alto, EIXOS_DA_BASE, False, cg, {k: tuple(map(float, v)) for k, v in casos.items()},
                                segue=segura_o_empenamento(p.tipo, s)))


NO_DO_PE = "Chapa do contraventamento"
EIXOS_DA_BASE = np.array([Z, -Y, X])                        # N, Vy e Vz da base: para cima, nas mesas e na alma
PONTA_DA_BARRA = 0.03                                       # m de chapa além da linha em que a força da barra entra
NA_FACE = 0.0006                                            # m


def _no_na_base(p: Parametros, g: Ligacao, no: NoNaBase, pilar: list[Peca], cg: np.ndarray, casos: dict[str, np.ndarray]) -> None:
    """A chapa de nó até a seção de Whitmore de cada barra, onde a força entra, soldada na placa e no pilar. O que a barra traz sai dos `casos` do pilar, que são a
    reação da base inteira: a soma continua a mesma."""
    from shapely.geometry import LineString, Polygon, box
    from shapely.geometry.polygon import orient
    t = p.t_chapa / 1000
    C = np.array(no.contorno, float) / 1000 + t * Z
    n = np.cross(C, np.roll(C, -1, axis=0)).sum(axis=0)
    n /= np.linalg.norm(n)
    if abs(n[2]) > 1e-3:
        raise LigacaoInvalida(f"a chapa de nó «{no.nome}» não está em pé sobre a placa de base")
    e = np.cross(Z, n)                                      # com Z, gira no mesmo sentido do contorno: é dele que os `lados` das barras se contam
    e /= np.linalg.norm(e)
    n, o = np.cross(e, Z), C[0] - (C[0] @ e) * e - C[0, 2] * Z
    plano = lambda q: np.array([np.dot(q, e), q[2]])  # noqa: E731
    leva = lambda q: o + q[0] * e + q[1] * Z  # noqa: E731
    inteira = chapa = Polygon([plano(q) for q in C]).buffer(0)
    cortes, restos = [], []
    barras = []
    for b in no.barras:
        d = plano(np.array(b.direcao, float))
        barras.append((b, d / np.linalg.norm(d), plano(np.array(b.inicio, float) / 1000 + t * Z)))
    for b, d, i in barras:
        w = np.array([-d[1], d[0]])
        alem, lados = Polygon([i - 9 * w, i + 9 * w, i + 9 * (w + d), i + 9 * (d - w)]), [v / 1000 for v in b.lados]
        for outra, d2, i2 in barras:                        # cada barra só até a bissetriz com a do lado: as faixas não se somam onde se cruzam
            if outra is b:
                continue
            q = (d - d2) / max(np.linalg.norm(d - d2), 1e-9)
            meio = i + np.linalg.lstsq(np.array([d, -d2]).T, i2 - i, rcond=None)[0][0] * d
            alem = alem.intersection(Polygon([meio + 99 * (a * np.array([-q[1], q[0]]) + c * q) for a, c in ((-1, 0), (1, 0), (1, 1), (-1, 1))]))
            k = 0 if w @ q > 0 else 1
            if abs(w @ q) > 1e-9:
                lados[k] = min(lados[k], float((i - meio) @ q) / abs(float(w @ q)))
        if min(lados) < NA_FACE:
            raise LigacaoInvalida(f"as barras da chapa de nó «{no.nome}» chegam sobrepostas à placa de base: afaste-as")
        restos.append(inteira.intersection(alem))
        chapa = chapa.difference(alem)
        cortes.append([b, d, w, i - lados[0] * w, i + lados[1] * w])
    if len(cortes) > 1:                                     # sem o fio que os dois cortes deixam na bissetriz
        chapa = chapa.buffer(-NA_FACE / 4, join_style="mitre", mitre_limit=99).buffer(NA_FACE / 4, join_style="mitre", mitre_limit=99)
    if chapa.geom_type != "Polygon" or chapa.is_empty:
        raise LigacaoInvalida(f"a chapa de nó «{no.nome}» não chega à placa de base")
    pontos = [np.array(q) for q in orient(chapa).exterior.coords[:-1]]
    pontos = [q for q, antes in zip(pontos, pontos[-1:] + pontos[:-1]) if math.dist(q, antes) > NA_FACE]        # o corte passa rente aos cantos
    for corte, j in ((x, j) for x in cortes for j in (3, 4)):                # a ponta da faixa vira vértice, para as duas peças casarem na malha
        q = corte[j]
        k = min(range(len(pontos)), key=lambda k: math.dist(q, pontos[k]))
        if math.dist(q, pontos[k]) < NA_FACE:
            corte[j] = pontos[k]
            continue
        k = min(range(len(pontos)), key=lambda k: LineString([pontos[k], pontos[(k + 1) % len(pontos)]]).distance(_ponto(q)))
        pontos.insert(k + 1, q)
    g.pecas.append(Peca(no.nome, [np.array([leva(q) for q in pontos])], no.t / 1000, no.aco))
    g.inteiras[no.nome] = Peca(no.nome, [C], no.t / 1000, no.aco)
    for (b, d, w, a, c), resto in zip(cortes, restos):
        nome = f"{no.nome}, ponta de {b.nome}"
        alem = [np.array([leva(np.array(q)) for q in orient(q).exterior.coords[:-1]]) for q in getattr(resto, "geoms", [resto]) if q.geom_type == "Polygon" and q.area > NA_FACE ** 2]
        g.presas[b.nome] = lm.BarraPresa(nome, alem) if (q := b.vista) is None else \
            lm.BarraPresa(nome, alem, q.perfil, np.array(q.origem, float) / 1000 + t * Z, *(np.array(k, float) for k in (b.direcao, q.u, q.v)), q.presa / 1000)
        x = d[0] * e + d[1] * Z
        meio = (a + c) / 2
        longe = [q + (PONTA_DA_BARRA - float((q - meio) @ d)) * d for q in (c, a)]           # no esquadro com a barra
        g.pecas.append(Peca(nome, [np.array([leva(q) for q in (a, c, *longe)])], no.t / 1000, no.aco, lm.CHAPA, b.nome))
        z = w[0] * e + w[1] * Z
        # a barra segura a chapa fora do plano dela, quando ele é um dos eixos da base
        fora = next(((k == 0, k == 1, False, k != 0, k != 1, True) for k in (0, 1) if abs(n[k]) > 0.9999), ())
        apl = leva(plano(np.array(b.eixo, float) / 1000 + t * Z))              # no plano da chapa, apesar do arredondamento
        g.extremos.append(lm.Extremo(b.nome, leva(meio) + PONTA_DA_BARRA * x, np.array([x, np.cross(z, x), z]), False, apl,
                                     {k: (float(b.forcas.get(k, 0.0)), 0.0, 0.0, 0.0, 0.0, 0.0) for k in casos}, fora))
        for k in casos:
            F = b.forcas.get(k, 0.0) * x
            casos[k] -= np.concatenate([EIXOS_DA_BASE @ F, EIXOS_DA_BASE @ np.cross(apl - cg, F)])
    garganta, soldadas = no.perna / math.sqrt(2), 0
    for a, c in zip(pontos, pontos[1:] + pontos[:1]):
        if max(abs(a[1] - t), abs(c[1] - t)) < NA_FACE:
            trecho = LineString([leva(a)[:2], leva(c)[:2]]).intersection(box(-p.placa_x / 2000, -p.placa_y / 2000, p.placa_x / 2000, p.placa_y / 2000))
            if trecho.is_empty or trecho.length < 0.01:
                continue
            na, (a3, c3) = g.base.placa, (np.array([*q, t]) for q in trecho.coords)
        else:
            a3, c3 = leva(a), leva(c)
            na = next((q.nome for q in pilar if _encosta(q, a3, c3)), "")
            if not na or math.dist(a3, c3) < 0.01:
                continue
            soldadas += 1
        onde = "na placa" if na == g.base.placa else "no pilar"
        g.soldas += [Solda(f"{no.nome} {onde}, {txt}", no.nome, na, a3, c3, k * n, garganta, p.fw) for txt, k in (("frente", 1), ("trás", -1))]
    if not soldadas:
        raise LigacaoInvalida(f"a chapa de nó «{no.nome}» não encosta no pilar")


def _ponto(q):
    from shapely.geometry import Point
    return Point(q)


def _encosta(q: Peca, a: np.ndarray, c: np.ndarray) -> bool:
    """O trecho a–c está na face da peça `q`, em cima dela."""
    n = q.normal
    if any(abs(abs(float(n @ (x - q.poligonos[0][0]))) - q.t / 2) > NA_FACE for x in (a, c)):
        return False
    return lm._na_peca(q, q.projetar((a + c) / 2))
