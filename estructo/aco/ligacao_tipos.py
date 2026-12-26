"""MET.14: ligações prontas, por parâmetros, que viram peças, parafusos e soldas de `ligacao_mef`. Sem Qt.
O pilar fica no eixo Z, com as mesas voltadas para ±X, ou para ±Y quando a viga chega à alma dele; na viga em viga, a de apoio corre no eixo Y. A viga
chega pelo lado +X, com o meio da altura em Z = 0. Na placa de base, o concreto fica embaixo de Z = 0. Parâmetros em mm, geometria do modelo em m."""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.aco import ancoragem as anc
from estructo.aco import base_pilar as bp
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacoes as lig
from estructo.aco.ligacao_mef import Aco, Ligacao, LigacaoInvalida, Parafuso, Peca, Solda
from estructo.aco.secoes import SecaoAco

X, Y, Z = np.eye(3)
MESAS_DO_PILAR = "mesa ligada", "mesa de trás"
MESAS_NA_BASE = "mesa direita", "mesa esquerda"
ABAS_NA_BASE = "aba da alma", "aba da mesa"                 # da cantoneira em pé: a que vai na direção X e a da Y
FORMAS_NA_BASE = "I", "U", "L"
TOPO, CHAPA_SIMPLES, SOLDADA, EMENDA_TOPO, EMENDA_TALAS = "topo", "simples", "soldada", "emenda_topo", "emenda_talas"
CANTONEIRAS, BASE, TRELICA = "cantoneiras", "base", "trelica"
COM_PILAR = (TOPO, SOLDADA, CHAPA_SIMPLES, CANTONEIRAS, BASE, TRELICA)
SEM_VIGA = (BASE, TRELICA)
MESA, ALMA, VIGA = "mesa", "alma", "viga"                    # onde a ligação se apoia (MET.14f, D-3234)
APOIOS = {MESA: "Mesa do pilar", ALMA: "Alma do pilar", VIGA: "Alma de outra viga"}
APOIOS_DO_TIPO = {TOPO: (MESA, ALMA), SOLDADA: (MESA, ALMA), CHAPA_SIMPLES: (MESA, ALMA, VIGA), CANTONEIRAS: (MESA, ALMA, VIGA), TRELICA: (MESA, ALMA)}
DOS_DOIS_LADOS = (TOPO, SOLDADA, CHAPA_SIMPLES, CANTONEIRAS)  # os que aceitam outra viga do outro lado do apoio (MET.14g, D-3236)
OUTRO = " (outro lado)"
ENTRE_ENRIJECEDORES = 50.0                                  # mm, o mínimo para soldar os de duas vigas de alturas diferentes
CHANFRO, RAIO_DO_RECORTE = 25.0, 20.0                       # mm, do enrijecedor e do canto do recorte: os que o CYPE Connect propõe
FOLGA_DO_RECORTE = 10.0                                     # mm, entre a viga recortada e a mesa da que a apoia
CHAPA_DE_NO = "Chapa de nó"
COSTAS = (-1, "esq."), (1, "dir.")                          # as duas peças de uma barra composta, uma de cada lado da chapa
FORA_DO_PLANO = (False, True, False, True, False, True)     # as duas cantoneiras seguem unidas pelas chapas espaçadoras
TIPOS = {
    TOPO: "Chapa de topo na mesa do pilar",
    SOLDADA: "Viga soldada na mesa do pilar",
    CHAPA_SIMPLES: "Chapa simples na alma da viga",
    CANTONEIRAS: "Cantoneiras na alma da viga",
    EMENDA_TOPO: "Emenda de viga com chapas de topo",
    EMENDA_TALAS: "Emenda de viga com talas",
    BASE: "Placa de base com chumbadores",
    TRELICA: "Nó de treliça com chapa",
}


@dataclass
class Barra:
    nome: str
    secao: SecaoAco
    aco: Aco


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
    """Barra de duas peças iguais, uma de cada lado da chapa de nó, ou de uma só, na frente dela: cantoneira de abas iguais ou perfil U, este com a alma na
    chapa. `Parametros.furos` traz o diâmetro e a classe dos parafusos."""
    barra: Barra                                            # a seção é a de uma peça
    angulo: float                                           # graus com a perpendicular ao pilar ou banzo, para cima positivo
    n: int = 2                                              # parafusos por fila
    gabarito: float | None = None                           # mm, da quina à linha dos furos (nada = 0,55 da aba); no U, entre as duas filas, 0 = uma só no meio
    pecas: int = 2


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
    sobra_sup: float = 10.0                                 # chapa de topo além da mesa de cima, da de baixo e dos lados
    sobra_inf: float = 10.0
    sobra_lat: float = 10.0
    altura_chapa: float = 200.0                             # chapa simples, tala da alma e cantoneiras
    largura_chapa: float = 100.0                            # da chapa simples, da face do pilar; da tala da alma, para cada lado; aba das cantoneiras
    t_tala: float = 12.5                                    # talas das mesas
    folga: float = 10.0                                     # entre as pontas (emenda) ou da viga à face do pilar
    solda_mesa: float = 5.0                                 # gargantas
    solda_alma: float = 4.0
    fw: float = 485.0
    furos: Furacao = field(default_factory=Furacao)
    furos_mesa: Furacao = field(default_factory=Furacao)    # talas das mesas: (x, y) da ponta da viga; cantoneiras no pilar: (y, z)
    enrijecedores: float = 0.0                              # espessura dos enrijecedores do pilar nas mesas da viga; 0 = sem
    chanfro: float = 0.0                                    # dos cantos do enrijecedor junto da alma do pilar, que livra o raio de concordância; 0 = vivos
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
    # nó de treliça: `altura_chapa` é o comprimento soldado, `folga` separa as barras entre si e da mesa
    diagonais: list[Diagonal] = field(default_factory=list)
    entre_furos: float = 50.0
    ponta: float = 40.0                                     # do último furo à ponta da cantoneira e à borda da chapa
    no_x: float = 0.0                                       # do encontro dos eixos das barras à face do pilar ou banzo, para dentro dele
    # banzo de duas cantoneiras ou de dois perfis U, um de cada lado da chapa e parafusado nela com os furos `furos`; o de perfil I leva a chapa soldada na mesa
    n_banzo: int = 4                                        # parafusos por fila
    gabarito_banzo: float | None = None                     # da quina à linha dos furos na cantoneira; entre as duas filas no U, 0 = uma só no meio
    # apoio na alma do pilar ou de outra viga; `pilar` é o perfil de apoio em todos os casos
    apoio: str = MESA
    dentro: bool = False                                    # chapa simples na alma do pilar: a viga entra entre as mesas dele; senão para antes delas
    chapa_z: float = 0.0                                    # do meio da viga ao meio da chapa simples ou das cantoneiras, para cima
    desnivel: float = 0.0                                   # do topo da viga ao topo da viga de apoio, para cima
    recorte_cima: float = 0.0                               # altura tirada da viga, do topo e do fundo dela; 0 = sem recorte
    recorte_baixo: float = 0.0
    recorte_comprimento: float = 0.0                        # da face da alma de apoio ao fim do recorte
    recorte_raio: float = 0.0                               # do canto de dentro do recorte; 0 = vivo
    casos: dict[str, tuple[float, ...]] = field(default_factory=dict)       # N, Vy, Vz, Mx, My, Mz na viga ou no pilar da placa de base; na treliça, N por barra
    distancia: float | None = None                          # do nó ao ponto de aplicação dos esforços; nada = face do pilar
    elemento: float = 35.0
    vao: float | None = None                                # m, da viga, para a classe da rigidez
    # a viga do outro lado do apoio, com a ligação dela: perfil, medidas, furos, recortes, esforços (nos mesmos casos) e `distancia`. O tipo, o apoio e `pilar`
    # são os daqui, e `desnivel` conta do mesmo topo: o da viga de apoio ou, no pilar, o desta viga
    outra: Parametros | None = None


def _faixa(p0, p1, v) -> np.ndarray:
    """Retângulo do segmento p0–p1 até ele mais `v`."""
    p0, p1, v = (np.asarray(x, float) for x in (p0, p1, v))
    return np.array([p0, p1, p1 + v, p0 + v])


def _faixas(canto, v, lado, livre: float, largura: float) -> list[np.ndarray]:
    """A aba da cantoneira: o trecho `livre` em faixas de cerca de `FAIXA` e o resto, com os furos, numa peça só."""
    n = max(0, round(livre / FAIXA)) if livre < largura else 0
    x = [*(livre * j / n for j in range(n)), livre, largura] if n else [0.0, largura]
    return [_faixa(canto + a * v, canto + b * v, lado) for a, b in zip(x, x[1:])]


def perfil_i(b: Barra, a: np.ndarray, c: np.ndarray, y: np.ndarray, z: np.ndarray,
             mesas: tuple[str, str] = ("mesa superior", "mesa inferior")) -> list[Peca]:
    """Mesas e alma de um I de `a` a `c` (no centro da altura), com a alma na direção `z` e as mesas na `y`. Cada mesa em duas metades,
    para a alma casar com ela na malha."""
    s = b.secao
    if s.forma != "I":
        raise LigacaoInvalida(f"a barra «{b.nome}» tem de ser um perfil I ou H")
    (bs, ts), (bi, ti) = s.mesas or ((s.b, s.tf), (s.b, s.tf))
    a, c = np.asarray(a, float), np.asarray(c, float)
    zs, zi = (s.h / 2 - ts / 2) * z, (-s.h / 2 + ti / 2) * z
    return [Peca(f"{b.nome} {mesas[0]}", [_faixa(a + zs, c + zs, k * bs / 2 * y) for k in (1, -1)], ts, b.aco, lm.PERFIL, b.nome),
            Peca(f"{b.nome} {mesas[1]}", [_faixa(a + zi, c + zi, k * bi / 2 * y) for k in (1, -1)], ti, b.aco, lm.PERFIL, b.nome),
            Peca(f"{b.nome} alma", [_faixa(a + zi, c + zi, zs - zi)], s.tw, b.aco, lm.PERFIL, b.nome)]


def pe_do_perfil(p: Parametros, b: Barra, pe: np.ndarray, topo: np.ndarray, na: str) -> tuple[list[Peca], list[Solda], np.ndarray]:
    """(peças, filetes na peça `na`, centro de gravidade no plano) do pilar em pé, com a alma em X e as mesas em Y. Como no 3D, o meio da seção fica no eixo:
    o U tem a alma para +Y, e a cantoneira, a quina para −X e +Y (o Y daqui é o contrário da largura da seção no 3D). Os filetes vão dos dois lados de cada chapa (D-3555)."""
    s = b.secao
    if s.forma == "I":
        return perfil_i(b, pe, topo, Y, X, MESAS_NA_BASE), soldas_de_topo(p, b, pe, na, "", X, MESAS_NA_BASE), np.zeros(3)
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
        return pecas, soldas, (s.xg - s.b / 2) * W
    quina = costas - xm * X
    for nome, ate, fora, d, t, perna in ((ABAS_NA_BASE[0], s.h / 2 * X + costas, -W, X, s.tw, p.solda_alma), (ABAS_NA_BASE[1], ponta - xm * X, -X, W, s.tf, p.solda_mesa)):
        pecas.append(peca(nome, quina, ate, t))
        soldas += [solda(nome, "por fora", quina, ate, fora, perna), solda(nome, "por dentro", quina + (t / 2 + s.raio) * d, ate, -fora, perna)]
    return pecas, soldas, (s.xg - s.b / 2) * W + (s.yg - s.h / 2) * X


def soldas_de_topo(p: Parametros, b: Barra, ponta: np.ndarray, na: str, prefixo: str, alma: np.ndarray = Z,
                   mesas: tuple[str, str] = ("mesa superior", "mesa inferior")) -> list[Solda]:
    """Filetes em volta do I cortado em `ponta` contra a face da peça `na`: por fora e por dentro das mesas e dos dois lados da alma, que tem
    a direção `alma`."""
    s, r = b.secao, []
    (bs, ts), (bi, ti) = s.mesas or ((s.b, s.tf), (s.b, s.tf))
    raio = s.raio
    for nome, larg, z0, k in ((mesas[0], bs, s.h / 2 - ts / 2, 1), (mesas[1], bi, -s.h / 2 + ti / 2, -1)):
        c, peca = ponta + z0 * alma, f"{b.nome} {nome}"
        r.append(Solda(f"{prefixo}{nome}, por fora", peca, na, c - larg / 2 * Y, c + larg / 2 * Y, k * alma, p.solda_mesa, p.fw))
        for lado, txt in ((-1, "esquerda"), (1, "direita")):
            r.append(Solda(f"{prefixo}{nome}, por dentro, {txt}", peca, na, c + lado * (s.tw / 2 + raio) * Y, c + lado * larg / 2 * Y, -k * alma,
                           p.solda_mesa, p.fw))
    for lado, txt in ((-1, "esquerda"), (1, "direita")):
        r.append(Solda(f"{prefixo}alma, {txt}", f"{b.nome} alma", na, ponta - (s.h / 2 - ti - raio) * alma, ponta + (s.h / 2 - ts - raio) * alma, lado * Y,
                       p.solda_alma, p.fw))
    return r


def _mesas(s: SecaoAco) -> tuple[tuple[float, float], tuple[float, float]]:
    """(largura, espessura) da mesa de cima e da de baixo."""
    return s.mesas or ((s.b, s.tf), (s.b, s.tf))


def _reta(s: SecaoAco) -> tuple[float, float]:
    """A parte reta da alma, a partir do meio da altura: (embaixo, em cima), em m."""
    (_, ts), (_, ti) = _mesas(s)
    return -s.h / 2 + ti + s.raio, s.h / 2 - ts - s.raio


def _face(p: Parametros) -> float:
    """x da face em que a ligação encosta."""
    return p.pilar.secao.h / 2 if p.apoio == MESA else p.pilar.secao.tw / 2


def _aba(p: Parametros) -> float:
    """m, quanto as mesas do apoio passam da face da alma dele."""
    return (max(b for b, _ in _mesas(p.pilar.secao)) - p.pilar.secao.tw) / 2 if p.apoio != MESA else 0.0


def _meio_do_apoio(p: Parametros) -> float:
    """z do meio da viga de apoio."""
    return (p.viga.secao.h - p.pilar.secao.h) / 2 + p.desnivel / 1000


def _caber_entre_as_mesas(p: Parametros, largura: float, o_que: str) -> None:
    """Na alma do pilar, o que encosta nela tem de caber na parte reta."""
    baixo, cima = _reta(p.pilar.secao)
    if p.apoio == ALMA and largura / 2 > min(-baixo, cima) + 1e-6:
        raise LigacaoInvalida(f"{o_que} ({1000 * largura:.0f} mm) não cabe entre as mesas do pilar: a parte reta da alma tem {1000 * (cima - baixo):.0f} mm")


def _apoiar(p: Parametros, g: Ligacao) -> float:
    """O perfil de apoio, preso nas duas pontas, com 1,25 altura dele para cada lado da ligação; devolve o x da face em que ela encosta."""
    s, nome = p.pilar.secao, p.pilar.nome
    h = p.altura_chapa / 1000 if p.viga is None else max(b for b, _ in _mesas(p.viga.secao)) if p.apoio == VIGA else p.viga.secao.h
    if p.outra is not None and p.apoio == VIGA:
        h = max(h, *(b for b, _ in _mesas(p.outra.viga.secao)))
    elif p.outra is not None:
        h = max(h, p.outra.viga.secao.h + 2 * abs(altura_da_outra(p)))
    H = max(h + 2 * 1.25 * s.h, 0.0 if p.apoio == VIGA else 4 * s.h) / 2
    if p.apoio == MESA:
        eixo, alma, mesas, meio = Z, X, MESAS_DO_PILAR, 0 * Z
    elif p.apoio == ALMA:
        eixo, alma, mesas, meio = Z, Y, MESAS_NA_BASE, 0 * Z
    else:
        eixo, alma, mesas, meio = Y, Z, ("mesa superior", "mesa inferior"), _meio_do_apoio(p) * Z
    largura = Y if p.apoio == MESA else X
    g.pecas += perfil_i(p.pilar, meio - H * eixo, meio + H * eixo, largura, alma, mesas)
    y = largura if p.apoio == MESA else np.cross(alma, eixo)
    z = np.cross(eixo, y)
    g.extremos += [lm.Extremo(nome, meio + H * eixo, np.array([eixo, y, z]), True), lm.Extremo(nome, meio - H * eixo, np.array([-eixo, -y, z]), True)]
    if p.enrijecedores > 0 and p.viga is not None and p.apoio != VIGA:
        (_, ts), (_, ti) = _mesas(p.viga.secao)
        hv = p.viga.secao.h
        for onde, z0 in (("superior", hv / 2 - ts / 2), ("inferior", -hv / 2 + ti / 2)):
            (_enrijecer_a_mesa if p.apoio == MESA else _enrijecer_a_alma)(p, g, onde, z0)
    return _face(p)


def _enrijecedor(p: Parametros, nome: str, a: np.ndarray, c: np.ndarray, fora: np.ndarray, soldas_em) -> tuple[Peca, list[Solda]]:
    """A chapa do pé `a`–`c` na alma até a borda livre, `fora`, com os dois cantos da alma chanfrados e cordões nos dois lados. `soldas_em`: a peça da
    alma, a mesa em `c` e a em `a`, cada uma com o texto do cordão."""
    q, larg = p.chanfro / 1000, float(np.linalg.norm(fora))
    ao_longo, para_fora = (c - a) / np.linalg.norm(c - a), fora / larg
    if q > min(larg - 0.020, np.linalg.norm(c - a) / 2 - 0.020):
        raise LigacaoInvalida(f"o chanfro de {p.chanfro:.0f} mm não deixa lugar para a solda do enrijecedor: diminua-o")
    pol = [a + q * ao_longo, c - q * ao_longo, c + q * para_fora, c + fora, a + fora, a + q * para_fora] if q else [a, c, c + fora, a + fora]
    (alma, onde_alma), (mesa_c, onde_c), (mesa_a, onde_a) = soldas_em
    soldas = []
    for k, face in ((1, "em cima"), (-1, "embaixo")):
        for na, onde, x, y in ((alma, onde_alma, a + q * ao_longo, c - q * ao_longo), (mesa_c, onde_c, c + q * para_fora, c + fora),
                               (mesa_a, onde_a, a + q * para_fora, a + fora)):
            soldas.append(Solda(f"{nome}, {onde}, {face}", nome, na, x, y, k * Z, p.solda_alma, p.fw))
    return Peca(nome, [np.array(pol)], p.enrijecedores / 1000, p.aco_chapa), soldas


def _enrijecer_a_mesa(p: Parametros, g: Ligacao, nome: str, z0: float) -> None:
    """Duas chapas entre as mesas do pilar, uma de cada lado da alma."""
    s = p.pilar.secao
    for lado, txt in ((-1, "esquerdo"), (1, "direito")):
        larg, alt = (s.b - s.tw) / 2, s.h / 2 - s.tf
        peca = f"Enrijecedor {nome} {txt}"
        a, c, y0 = -alt * X + z0 * Z, alt * X + z0 * Z, lado * s.tw / 2 * Y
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


def _ponta_da_viga(p: Parametros, g: Ligacao, x0: float, face: float) -> None:
    """A viga de x0 até uma altura e meia depois do nó, com os esforços aplicados na `distancia`."""
    _livrar_as_mesas(p, x0, face)
    recorte = p.apoio == VIGA and (p.recorte_cima > 0 or p.recorte_baixo > 0)
    x1 = x0 + max(1.1 * p.viga.secao.h, 0.25) + (p.recorte_comprimento / 1000 if recorte else 0.0)
    g.pecas += _viga_recortada(p, x0, x1, face + p.recorte_comprimento / 1000) if recorte else perfil_i(p.viga, x0 * X, x1 * X, Y, Z)
    apl = face if p.distancia is None else p.distancia / 1000
    g.extremos.append(lm.Extremo(p.viga.nome, x1 * X, np.eye(3), False, apl * X, dict(p.casos)))


def _viga_recortada(p: Parametros, x0: float, x1: float, xr: float) -> list[Peca]:
    """O I de x0 a x1 sem a mesa e o pedaço de alma que o recorte tira, de x0 a xr, com os cantos de dentro no raio pedido."""
    s, nome = p.viga.secao, p.viga.nome
    (_, ts), (_, ti) = _mesas(s)
    cima, baixo = p.recorte_cima / 1000, p.recorte_baixo / 1000
    for corte, t, onde in ((cima, ts, "de cima"), (baixo, ti, "de baixo")):
        if 0 < corte < t - 1e-6:
            raise LigacaoInvalida(f"o recorte {onde} ({1000 * corte:.0f} mm) tem de tirar a mesa inteira da viga, de {1000 * t:.1f} mm".replace(".", ","))
    if cima + baixo > s.h - 0.060:
        raise LigacaoInvalida("os recortes tiram quase toda a alma da viga")
    if xr < x0 + 0.005:
        raise LigacaoInvalida("o recorte tem de passar da ponta da viga: aumente o comprimento dele")
    if xr > x1 - 0.20:
        raise LigacaoInvalida("o recorte é comprido demais para o trecho da análise")
    raio = p.recorte_raio / 1000
    if raio and (raio > min(q - t for q, t in ((cima, ts), (baixo, ti)) if q) + 1e-6 or raio > xr - x0 - 0.005):
        raise LigacaoInvalida(f"o raio de {p.recorte_raio:.0f} mm não cabe no canto do recorte: ele vai no máximo da alma até a mesa da viga")

    def canto(z: float, sinal: int) -> list[tuple[float, float]]:
        """Da ponta para dentro, o canto na altura `z`; `sinal` diz para que lado fica a mesa."""
        voltas = np.linspace(0, np.pi / 2, 7)
        return [(xr - raio + raio * math.sin(v), z + sinal * raio * (1 - math.cos(v))) for v in voltas] if raio else [(xr, z)]
    inteira = perfil_i(p.viga, x0 * X, x1 * X, Y, Z)
    menores = perfil_i(p.viga, xr * X, x1 * X, Y, Z)
    zs, zi = s.h / 2 - ts / 2, -s.h / 2 + ti / 2
    topo, fundo = s.h / 2 - cima, -s.h / 2 + baixo
    c = [(x0, topo if cima else zs), *([(x0, fundo), *canto(fundo, -1), (xr, zi)] if baixo else [(x0, zi)]), (x1, zi), (x1, zs),
         *([(xr, zs), *canto(topo, 1)[::-1]] if cima else [])]
    return [menores[0] if cima else inteira[0], menores[1] if baixo else inteira[1],
            Peca(f"{nome} alma", [np.array([x * X + z * Z for x, z in c])], s.tw, p.viga.aco, lm.PERFIL, nome)]


def _altura_livre(p: Parametros) -> tuple[float, float]:
    """(z de baixo, z de cima), em m, em que a chapa ou a cantoneira cabe na alma da viga e na do apoio."""
    baixo, cima = _reta(p.viga.secao)
    if p.apoio == VIGA:
        h, m, (b2, c2) = p.viga.secao.h / 2, _meio_do_apoio(p), _reta(p.pilar.secao)
        baixo, cima = max(baixo, -h + p.recorte_baixo / 1000, m + b2), min(cima, h - p.recorte_cima / 1000, m + c2)
    return baixo, cima


def _conferir_altura(p: Parametros, o_que: str) -> None:
    baixo, cima = _altura_livre(p)
    z, h = p.chapa_z / 1000, p.altura_chapa / 2000
    if z - h < baixo - 1e-6 or z + h > cima + 1e-6:
        if p.apoio == VIGA or p.chapa_z:
            raise LigacaoInvalida(f"{o_que} sai da parte reta das almas, que vai de {1000 * baixo:.0f} a {1000 * cima:.0f} mm do meio da viga")
        raise LigacaoInvalida(f"{o_que} é mais alta que a parte reta da alma da viga")


def _livrar_as_mesas(p: Parametros, x0: float, face: float) -> None:
    """A viga não pode bater nas mesas da que a apoia."""
    if p.apoio != VIGA:
        return
    s, a, m = p.viga.secao, p.pilar.secao, _meio_do_apoio(p)
    xr = face + p.recorte_comprimento / 1000
    for (b, t), sinal, corte, onde in zip(_mesas(a), (1, -1), (p.recorte_cima, p.recorte_baixo), ("de cima", "de baixo")):
        z0, z1 = sorted((m + sinal * a.h / 2, m + sinal * (a.h / 2 - t)))
        cheia = not corte or xr < b / 2 - 1e-6                          # a mesa do apoio alcança a parte inteira da viga
        cima, baixo = (0.0 if cheia and sinal > 0 else p.recorte_cima / 1000), (0.0 if cheia and sinal < 0 else p.recorte_baixo / 1000)
        if x0 < b / 2 - 1e-6 and -s.h / 2 + baixo < z1 - 1e-6 and s.h / 2 - cima > z0 + 1e-6:
            raise LigacaoInvalida(f"a viga bate na mesa {onde} da viga de apoio: aumente o recorte {onde} ou o comprimento dele")


def _chapa_de_topo(p: Parametros, nome: str, x: float) -> Peca:
    s = p.viga.secao
    b = max([s.b, *(m[0] for m in s.mesas)]) / 2 + p.sobra_lat / 1000
    inf, sup = -s.h / 2 - p.sobra_inf / 1000, s.h / 2 + p.sobra_sup / 1000
    return Peca(nome, [_faixa(x * X - b * Y + inf * Z, x * X + b * Y + inf * Z, (sup - inf) * Z)], p.t_chapa / 1000, p.aco_chapa)


ABAS_COMERCIAIS = (50.8, 63.5, 76.2, 88.9, 101.6, 127.0, 152.4, 203.2)                  # cantoneiras de abas iguais
VAO = 2.0                                                   # m, trecho das barras da treliça que não pode cruzar o das outras
FAIXA = 0.010                                               # m, elementos na dobra da cantoneira
CHAPAS_COMERCIAIS = (6.3, 8.0, 9.5, 12.5, 16.0, 19.0, 22.4, 25.0, 31.5, 37.5)


def _chapa(t: float) -> float:
    return next((c for c in CHAPAS_COMERCIAIS if c >= t - 0.05), CHAPAS_COMERCIAIS[-1])


def sugerir(tipo: str, viga: Barra, pilar: Barra | None = None, d_max: float = 22.2, diagonais: list[Diagonal] | None = None,
            apoio: str = MESA, desnivel: float = 0.0, dentro: bool = False) -> Parametros:
    """Ponto de partida para os perfis: medidas usuais de chapas, furos e pernas. Não é dimensionamento; quem decide é o cálculo."""
    if tipo == BASE:
        return _sugerir_base(pilar)
    if tipo == TRELICA:
        return _sugerir_trelica(pilar, diagonais or [], apoio)
    if tipo in (EMENDA_TOPO, EMENDA_TALAS):
        pilar = None
    s = viga.secao
    p = Parametros(tipo=tipo, viga=viga, pilar=pilar, apoio=apoio, desnivel=desnivel, dentro=dentro)
    if apoio == VIGA:
        _sugerir_recortes(p)
    na_mesa, entre_as_mesas = pilar is not None and apoio == MESA, 1000 * (_reta(pilar.secao)[1] - _reta(pilar.secao)[0]) if apoio == ALMA else math.inf
    h, tf, tw, b = 1000 * s.h, 1000 * s.tf, 1000 * s.tw, 1000 * s.b
    alma = max(1000 * (s.tw / 2 + s.raio), 1000 * (pilar.secao.tw / 2 + pilar.secao.raio) if na_mesa else 0)
    largura = min(b, 1000 * pilar.secao.b) if na_mesa else min(b, entre_as_mesas)
    for d in (22.2, 19.05, 15.9, 12.7):                                                  # o maior que cabe na mesa
        if d > d_max:
            continue
        gabarito = max(5 * round(0.55 * largura / 5), 2 * 5 * round((alma + 0.9 * d + 4) / 5 + 0.49))
        if d <= (15.9 if h < 230 else 19.05 if h < 450 else 22.2) and gabarito + 2 * lig.borda_minima(d) <= largura:
            break
    borda = 5 * round(1.75 * d / 5 + 0.49)
    entre = 5 * round(3 * d / 5 + 0.49)
    p.t_chapa, p.solda_mesa, p.solda_alma = 16.0, max(5.0, round(0.7 * tf)) / 2 ** 0.5, max(5.0, round(0.7 * tw)) / 2 ** 0.5
    baixo, cima = (1000 * z for z in _altura_livre(p)) if pilar is not None else (tf + 1000 * s.raio - h / 2, h / 2 - tf - 1000 * s.raio)
    reta = cima - baixo
    if tipo in (TOPO, EMENDA_TOPO):
        p.t_chapa = _chapa(0.8 * d)
        p.sobra_sup, p.sobra_inf, p.sobra_lat = 2 * borda + 10.0, 20.0, max(0.0, min(10.0, 5.0 * ((entre_as_mesas - b) // 10) if apoio == ALMA else 10.0))
        dentro = 5 * round((h / 2 - tf - borda - 10) / 5)
        zs = [-dentro, dentro, 5 * round((h / 2 + borda + 10) / 5)]
        if 2 * dentro < entre:
            zs = zs[2:] + [-zs[2]]
            p.sobra_inf = p.sobra_sup
        p.furos = Furacao(d, posicoes=[(y, z) for z in zs for y in (-gabarito / 2, gabarito / 2)])
    elif tipo in (CHAPA_SIMPLES, EMENDA_TALAS, CANTONEIRAS):
        n = max(1, min(6, int((reta - 2 * borda - 5) // entre) + 1))
        zs = [entre * (k - (n - 1) / 2) for k in range(n)]
        p.altura_chapa = (n - 1) * entre + 2 * borda
        p.t_chapa = _chapa(max(tw, 6.3) if tipo == CHAPA_SIMPLES else max(0.6 * tw, 6.3))
        p.largura_chapa = 10.0 + 2 * borda + 5
        x = borda if tipo == EMENDA_TALAS else 10.0 + borda
        if tipo == CHAPA_SIMPLES and apoio == ALMA and not dentro:                                          # a chapa passa das mesas do pilar
            x = 5.0 * math.ceil((1000 * _aba(p) + x) / 5 - 1e-9)
            p.largura_chapa = x + borda + 5
        if apoio == VIGA:                                                                   # no meio da viga ou o mais perto dele que o recorte deixa
            de, ate = baixo + p.altura_chapa / 2, cima - p.altura_chapa / 2
            p.chapa_z = 5.0 * math.ceil(de / 5 - 1e-9) if de > 0 else min(0.0, 5.0 * math.floor(ate / 5 + 1e-9))
            zs = [z + p.chapa_z for z in zs]
        p.furos = Furacao(d, posicoes=[(float(x), z) for z in zs])
        if tipo == CANTONEIRAS:
            y = 5 * round((tw / 2 + max(x, p.t_chapa + 1.67 * d + 1)) / 5 + 0.49)
            if 2 * (y + lig.borda_minima(d)) > (1000 * pilar.secao.b if na_mesa else entre_as_mesas) and d > 12.7:       # apoio estreito: parafuso menor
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
    return p


def sugerir_outra(p: Parametros, viga: Barra | None = None, desnivel: float | None = None) -> Parametros:
    """`p` com a viga do outro lado. A ligação dela é a mesma, quando o perfil e a altura são os mesmos; senão, a usual da viga, com os parafusos que
    atravessam a alma do apoio no lugar dos de `p`. Dos de `p` saem as filas que bateriam nas mesas da outra viga."""
    viga, desnivel = viga or p.viga, p.desnivel if desnivel is None else desnivel
    casos, igual = {c: (0.0,) * 6 for c in p.casos}, viga.secao == p.viga.secao and desnivel == p.desnivel
    p = replace(p, outra=None, enrijecedores=0.0 if p.apoio == ALMA else p.enrijecedores)
    if igual:
        o = replace(p, viga=viga, distancia=None, furos=replace(p.furos, posicoes=list(p.furos.posicoes)), furos_mesa=replace(p.furos_mesa, posicoes=list(p.furos_mesa.posicoes)))
    else:
        na_alma = p.apoio != MESA and p.tipo in (TOPO, CANTONEIRAS)
        o = sugerir(p.tipo, viga, p.pilar, (p.furos_mesa if p.tipo == CANTONEIRAS else p.furos).d if na_alma else 22.2, None, p.apoio, desnivel, p.dentro)
        o.enrijecedores = p.enrijecedores and o.enrijecedores
        dz = 1000 * altura_da_outra(replace(p, outra=o))
        if na_alma:
            p = (_casar_cantoneiras if p.tipo == CANTONEIRAS else _casar_chapas_de_topo)(p, o, dz)
        elif p.apoio == MESA:
            _livrar_dos_enrijecedores(p, o, dz)
    o.casos = casos
    return replace(p, outra=o)


def _meio_das_mesas(s: SecaoAco, dz: float = 0.0) -> list[tuple[float, float]]:
    """(altura, espessura) de cada mesa, em mm, com o meio da viga em `dz`."""
    (_, ts), (_, ti) = _mesas(s)
    return [(dz + 500 * (s.h - ts), 1000 * ts), (dz - 500 * (s.h - ti), 1000 * ti)]


def _livre_de(z: float, d: float, chapas) -> bool:
    """A cabeça ou a porca em `z` não toca as chapas horizontais (altura, espessura), com 2 mm de sobra."""
    return all(abs(z - q) >= 0.866 * d + t / 2 + 2 for q, t in chapas)


def _casar_cantoneiras(p: Parametros, o: Parametros, dz: float) -> Parametros:
    """As filas de `p` que cabem na outra viga e, com o mesmo passo, as que ainda cabem além delas."""
    baixo, cima = (1000 * z for z in _altura_livre(o))
    daqui, d = sorted({z - dz for _, z in p.furos_mesa.posicoes}), p.furos_mesa.d
    borda, passo = 5 * round(1.75 * d / 5 + 0.49), min((b - a for a, b in zip(daqui, daqui[1:])), default=5 * round(3 * d / 5 + 0.49))
    cabe = lambda z: baixo + borda - 1e-6 <= z <= cima - borda + 1e-6  # noqa: E731
    zs = [z for z in daqui if cabe(z)]
    if not zs:
        raise LigacaoInvalida("nenhuma fila de parafusos desta viga cabe na alma da do outro lado: mude o desnível ou a altura das cantoneiras")
    while len(zs) < 6 and cabe(zs[0] - passo):
        zs.insert(0, zs[0] - passo)
    while len(zs) < 6 and cabe(zs[-1] + passo):
        zs.append(zs[-1] + passo)
    o.altura_chapa, o.chapa_z = zs[-1] - zs[0] + 2 * borda, (zs[0] + zs[-1]) / 2
    x = min(x for x, _ in o.furos.posicoes)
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
    d, h, borda = p.furos.d, 500 * o.viga.secao.h, 5 * round(1.75 * p.furos.d / 5 + 0.49)
    ys = sorted({y for y, _ in p.furos.posicoes})
    inf, sup = -500 * p.viga.secao.h - p.sobra_inf - dz, 500 * p.viga.secao.h + p.sobra_sup - dz
    ficam = [(y, z) for y, z in p.furos.posicoes if _livre_de(z, d, _meio_das_mesas(o.viga.secao, dz))]
    daqui = sorted({z - dz for _, z in ficam})
    for z in daqui:                                         # a fila que pega a borda da outra chapa entra nela
        if h < z < h + o.sobra_sup + d:
            o.sobra_sup = max(o.sobra_sup, z + borda - h)
        elif -h - o.sobra_inf - d < z < -h:
            o.sobra_inf = max(o.sobra_inf, -h - z + borda)
    zs = [z for z in daqui if -h - o.sobra_inf < z < h + o.sobra_sup]
    zs += [z for z in sorted({z for _, z in o.furos.posicoes}) if (z < inf - d or z > sup + d) and all(abs(z - q) >= 2.7 * d for q in zs)]
    if len(zs) < 2 or len(daqui) < 2:
        raise LigacaoInvalida("sobra menos de duas filas de parafusos em comum nas chapas dos dois lados: mude o desnível")
    o.furos = replace(p.furos, posicoes=[(y, z) for z in sorted(zs) for y in ys])
    o.sobra_lat = max(o.sobra_lat, ys[-1] + borda - 500 * max(b for b, _ in _mesas(o.viga.secao)))
    return replace(p, furos=replace(p.furos, posicoes=ficam))


def _livrar_dos_enrijecedores(p: Parametros, o: Parametros, dz: float) -> None:
    """Nas mesas do pilar: a outra viga fica sem enrijecedores quando os de `p` estão logo ao lado ou os dela bateriam nos parafusos de `p`, e a fila dela que
    bateria nos de `p` sai do lugar."""
    furos = lambda q: q.furos if q.tipo == TOPO else q.furos_mesa if q.tipo == CANTONEIRAS else Furacao()  # noqa: E731
    dela, daqui = [(z, o.enrijecedores) for z, _ in _meio_das_mesas(o.viga.secao, dz)], [(z, p.enrijecedores) for z, _ in _meio_das_mesas(p.viga.secao)]
    if o.enrijecedores:
        t = max(p.enrijecedores, o.enrijecedores)
        sozinhos = [(z, e) for z, e in dela if all(abs(z - q) > t / 2 for q, _ in daqui)]
        if any(abs(z - q) < ENTRE_ENRIJECEDORES for z, _ in sozinhos for q, _ in daqui) or not all(_livre_de(z, furos(p).d, sozinhos) for _, z in furos(p).posicoes):
            o.enrijecedores = 0.0
    if o.tipo != TOPO or not p.enrijecedores:
        return
    d, borda, feitas = o.furos.d, 5 * round(1.75 * o.furos.d / 5 + 0.49), {}
    fixas, mesas = [(z - dz, t) for z, t in daqui], [z for z, _ in _meio_das_mesas(o.viga.secao)]
    linhas = sorted({z for _, z in o.furos.posicoes})
    for z in linhas:
        outras = [feitas.get(q, q) for q in linhas if q != z]
        feitas[z] = next((c for k in range(16) for c in (z + 5 * k, z - 5 * k) if _livre_de(c, d, fixas) and all(abs(c - q) >= 2.7 * d for q in outras)
                          and all((c - q) * (z - q) > 0 and abs(c - q) >= 1.5 * d for q in mesas)), z)
    o.furos.posicoes = [(y, feitas[z]) for y, z in o.furos.posicoes]
    h = 500 * o.viga.secao.h
    o.sobra_sup, o.sobra_inf = max(o.sobra_sup, max(feitas.values()) + borda - h), max(o.sobra_inf, borda - h - min(feitas.values()))


def _sugerir_recortes(p: Parametros) -> None:
    """O que as mesas da viga de apoio pedem, de 5 em 5 mm, com `FOLGA_DO_RECORTE`: a mesma regra da macro do modelo."""
    v, a, m = p.viga.secao, p.pilar.secao, 1000 * _meio_do_apoio(p)
    h, ha, acima = 500 * v.h, 500 * a.h, lambda x: 5.0 * math.ceil(x / 5 - 1e-9)
    ((_, ts), (_, ti)), ((_, tvs), (_, tvi)) = _mesas(a), _mesas(v)
    cima, baixo = m + ha - 1000 * ts - FOLGA_DO_RECORTE, m - ha + 1000 * ti + FOLGA_DO_RECORTE          # até onde a viga pode ir
    p.recorte_cima = acima(max(h - cima, 1000 * tvs)) if h > cima and -h < m + ha else 0.0
    p.recorte_baixo = acima(max(h + baixo, 1000 * tvi)) if -h < baixo and h > m - ha else 0.0
    p.recorte_comprimento = acima(1000 * _aba(p) + FOLGA_DO_RECORTE) if p.recorte_cima or p.recorte_baixo else 0.0
    cabe = min((q - 1000 * t for q, t in ((p.recorte_cima, tvs), (p.recorte_baixo, tvi)) if q), default=0.0)
    p.recorte_raio = min(RAIO_DO_RECORTE, 5.0 * math.floor(cabe / 5 + 1e-9))
    if p.recorte_cima + p.recorte_baixo > 2 * h - 60:
        raise LigacaoInvalida("a viga de apoio é baixa demais: os recortes tirariam quase toda a alma da viga")


def _conferir_ancoragem(a: anc.Ancoragem, posicoes) -> None:
    if a.d not in anc.DIAMETROS[a.tipo]:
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


def _sugerir_trelica(pilar: Barra, diagonais: list[Diagonal], apoio: str = MESA) -> Parametros:
    s = pilar.secao
    chapas = [d.barra.secao for d in diagonais] + [s] * (s.forma == "L")                 # as abas ou almas que levam os furos
    aba, t = min(1000 * (c.h - 2 * c.tf if c.forma == "U" else c.b) for c in chapas), max(1000 * c.tw for c in chapas)
    d = 12.7 if aba < 60 else 15.9 if aba < 75 else 19.05
    p = Parametros(tipo=TRELICA, pilar=pilar, diagonais=diagonais, t_chapa=_chapa(max(8.0, 1.25 * t)), folga=15.0, solda_alma=6.0 / 2 ** 0.5,
                   furos=Furacao(d), entre_furos=5.0 * math.ceil(3 * d / 5), ponta=5.0 * math.ceil(1.75 * d / 5), no_x=500 * s.h, apoio=apoio)
    if banzo_parafusado(p):
        p.apoio = MESA
        p.no_x, p.gabarito_banzo = 1000 * _costas_do_banzo(s)[1], None
        x = filas_do_banzo(p)
        p.gabarito_banzo, p.n_banzo = 1000 * (x[0] + s.yg if s.forma == "L" else x[-1] - x[0]), max(2, math.ceil(max(d.n for d in diagonais) * 1.5 / len(x)))
        return p
    p.no_x = 1000 * _face(p)
    z = [b for q in _barras_na_chapa(p, _face(p)) for b in q.contorno().bounds[1::2]]
    p.altura_chapa = max(100.0, 10.0 * round(80 * (max(z) - min(z))))
    return p


def _media_da_solda(b: Barra) -> float:
    """m, o comprimento de verificação da solda: 50 e 60 mm nos relatórios da referência; h/5 é a regra deduzida deles (D-3053)."""
    return min(0.060, max(0.050, b.secao.h / 5))


def montar(p: Parametros) -> Ligacao:
    """As peças da ligação pronta; `LigacaoInvalida` com o motivo quando os parâmetros não fecham."""
    if p.tipo not in TIPOS:
        raise LigacaoInvalida(f"tipo de ligação desconhecido: {p.tipo}")
    if (p.viga is None and p.tipo not in SEM_VIGA) or (p.pilar is None and p.tipo in COM_PILAR):
        raise LigacaoInvalida("escolha os perfis da ligação")
    if p.pilar is not None and p.tipo in APOIOS_DO_TIPO and p.apoio not in APOIOS_DO_TIPO[p.tipo]:
        raise LigacaoInvalida(f"«{TIPOS[p.tipo]}» não se faz com o apoio «{APOIOS.get(p.apoio, p.apoio)}»")
    if not p.casos:
        raise LigacaoInvalida("informe ao menos um caso de carga")
    if p.outra is not None:
        _conferir_a_outra(p)
    barra = p.pilar if p.tipo in SEM_VIGA else p.viga
    g = Ligacao(casos=list(p.casos), elemento=p.elemento / 1000, media_solda=_media_da_solda(barra))
    g.vao = p.vao or g.vao
    montador = {TOPO: _topo, SOLDADA: _soldada, CHAPA_SIMPLES: _simples, CANTONEIRAS: _cantoneiras, EMENDA_TOPO: _emenda_topo, EMENDA_TALAS: _emenda_talas,
                BASE: _base_de_pilar, TRELICA: _trelica}[p.tipo]
    montador(p, g)
    if p.outra is not None:
        _outro_lado(p, g, montador)
    if p.tipo not in (SOLDADA, BASE) and not g.parafusos:
        raise LigacaoInvalida("a ligação não tem parafusos")
    return g


def altura_da_outra(p: Parametros) -> float:
    """m, do meio desta viga ao meio da do outro lado, para cima."""
    return (p.viga.secao.h - p.outra.viga.secao.h) / 2 + (p.desnivel - p.outra.desnivel) / 1000


def _conferir_a_outra(p: Parametros) -> None:
    if p.tipo not in DOS_DOIS_LADOS:
        raise LigacaoInvalida(f"«{TIPOS[p.tipo]}» não recebe viga do outro lado")
    if p.outra.viga is None:
        raise LigacaoInvalida("escolha o perfil da viga do outro lado")
    if set(p.outra.casos) - set(p.casos):
        raise LigacaoInvalida("a viga do outro lado tem esforços de um caso que a deste lado não tem")
    if p.apoio == ALMA and (p.enrijecedores > 0 or p.outra.enrijecedores > 0):
        raise LigacaoInvalida("com viga dos dois lados da alma do pilar não há lugar para os enrijecedores atrás dela: tire-os")


def _outro_lado(p: Parametros, g: Ligacao, montador) -> None:
    """A segunda viga e a ligação dela: montadas como as da primeira e giradas 180° em volta do eixo vertical, com o apoio em comum. Na alma do apoio, os
    parafusos que coincidem viram um só, que atravessa as chapas dos dois lados."""
    casos = {c: p.outra.casos.get(c, (0.0,) * 6) for c in p.casos}
    o = replace(p.outra, tipo=p.tipo, apoio=p.apoio, pilar=p.pilar, casos=casos, outra=None, viga=replace(p.outra.viga, nome=p.viga.nome))
    b = Ligacao(casos=g.casos)
    try:
        montador(o, b)
    except LigacaoInvalida as erro:
        raise LigacaoInvalida(f"do outro lado: {erro}") from erro
    dz, gira = altura_da_outra(p) * Z, np.diag([-1.0, -1.0, 1.0])
    do_apoio = {q.nome for q in b.pecas if q.barra == p.pilar.nome}
    da_viga = lambda barra: p.viga.nome + OUTRO if barra == p.viga.nome else barra and barra + OUTRO  # noqa: E731
    novo = {q.nome: q.nome if q.nome in do_apoio else da_viga(q.barra) + q.nome[len(q.barra):] if q.barra == p.viga.nome else q.nome + OUTRO for q in b.pecas}
    if p.apoio == MESA:                                     # a mesa ligada de uma viga é a de trás da outra
        de_ca, de_la = (f"{p.pilar.nome} {m}" for m in MESAS_DO_PILAR)
        novo[de_ca], novo[de_la] = de_la, de_ca
    comuns = _enrijecedores_em_comum(p, g, b, float(dz[2]))
    leva = lambda x: x @ gira + dz  # noqa: E731
    g.pecas += [replace(q, nome=novo[q.nome], poligonos=[leva(a) for a in q.poligonos], barra=da_viga(q.barra)) for q in b.pecas if q.nome not in do_apoio | comuns]
    g.soldas += [replace(q, nome=f"Outro lado: {q.nome}", de=novo[q.de], na=novo[q.na], a=leva(q.a), b=leva(q.b), lado=q.lado @ gira, media=_media_da_solda(o.viga))
                 for q in b.soldas if q.de not in comuns]
    g.contatos += [(novo[x], novo[y]) for x, y in b.contatos]
    g.extremos += [replace(x, barra=da_viga(x.barra), origem=leva(x.origem), eixos=x.eixos @ gira, aplicacao=leva(x.aplicacao), vao=o.vao) for x in b.extremos
                   if x.barra != p.pilar.nome]
    _parafusos_do_outro_lado(p, g, [replace(q, centro=leva(q.centro), eixo=q.eixo @ gira, pecas=tuple(novo[x] for x in q.pecas)) for q in b.parafusos])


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
    return f"{p.pilar.nome} {MESAS_DO_PILAR[0] if p.apoio == MESA else 'alma'}"


def _parafusos(p: Furacao, g: Ligacao, origem, u, v, eixo, pecas, prefixo: str = "P", feitos: int | None = None) -> None:
    """`feitos`: quantos vêm antes na numeração; nada = todos os da ligação."""
    n = len(g.parafusos) if feitos is None else feitos
    for k, (a, b) in enumerate(p.posicoes):
        if any(np.hypot(a - c, b - d) < p.d + p.folga for c, d in p.posicoes[:k]):
            raise LigacaoInvalida(f"há dois furos no mesmo lugar ou um sobre o outro ({a:g}; {b:g} mm): confira as filas e as colunas".replace(".", ","))
        g.parafusos.append(Parafuso(f"{prefixo}{n + k + 1}", origem + a / 1000 * u + b / 1000 * v, eixo, pecas, p.d, p.classe, p.folga, atrito=p.atrito))


def _topo(p: Parametros, g: Ligacao) -> None:
    face, t = _apoiar(p, g), p.t_chapa / 1000
    _caber_entre_as_mesas(p, max(b for b, _ in _mesas(p.viga.secao)) + 2 * p.sobra_lat / 1000, "a chapa de topo")
    mesa = _no_apoio(p)
    g.pecas.append(_chapa_de_topo(p, "Chapa de topo", face + t / 2))
    _ponta_da_viga(p, g, face + t, face)
    g.contatos.append((mesa, "Chapa de topo"))
    g.soldas += soldas_de_topo(p, p.viga, (face + t) * X, "Chapa de topo", "")
    _parafusos(p.furos, g, np.zeros(3), Y, Z, -X, ("Chapa de topo", mesa))


def _soldada(p: Parametros, g: Ligacao) -> None:
    face = _apoiar(p, g)
    _caber_entre_as_mesas(p, max(b for b, _ in _mesas(p.viga.secao)), "a viga")
    _ponta_da_viga(p, g, face, face)
    g.soldas += soldas_de_topo(p, p.viga, face * X, _no_apoio(p), "")


def _simples(p: Parametros, g: Ligacao) -> None:
    face, t, sv = _apoiar(p, g), p.t_chapa / 1000, p.viga.secao
    h, larg = p.altura_chapa / 1000, p.largura_chapa / 1000
    _conferir_altura(p, "a chapa")
    entra = p.apoio != ALMA or p.dentro
    if entra:
        _caber_entre_as_mesas(p, max(b for b, _ in _mesas(sv)), "a viga")
    _ponta_da_viga(p, g, face + p.folga / 1000 + (0.0 if entra else _aba(p)), face)
    y = (sv.tw + t) / 2
    a = face * X + y * Y + p.chapa_z / 1000 * Z
    g.pecas.append(Peca("Chapa simples", [_faixa(a - h / 2 * Z, a + larg * X - h / 2 * Z, h * Z)], t, p.aco_chapa))
    g.contatos.append((f"{p.viga.nome} alma", "Chapa simples"))
    for lado, txt in ((-1, "esquerda"), (1, "direita")):
        g.soldas.append(Solda(f"Chapa simples, {txt}", "Chapa simples", _no_apoio(p), a - h / 2 * Z, a + h / 2 * Z, lado * Y, p.solda_alma, p.fw))
    _parafusos(p.furos, g, face * X, X, Z, Y, (f"{p.viga.nome} alma", "Chapa simples"))


def _cantoneiras(p: Parametros, g: Ligacao) -> None:
    """Duas cantoneiras de abas iguais, parafusadas na alma da viga e no apoio. Cada uma são duas chapas unidas no canto, sem o raio.
    Do canto ao aperto do parafuso a aba dobra num trecho curto: ele vai à malha em faixas, para a charneira não sair rígida demais."""
    face, t, sv = _apoiar(p, g), p.t_chapa / 1000, p.viga.secao
    h, aba = p.altura_chapa / 1000, p.largura_chapa / 1000
    _conferir_altura(p, "a cantoneira")
    _caber_entre_as_mesas(p, max(*(b for b, _ in _mesas(sv)), sv.tw + 2 * aba), "a viga com as cantoneiras")
    if aba <= 2 * t:
        raise LigacaoInvalida("a aba da cantoneira tem de ser maior que o dobro da espessura")
    if not p.furos.posicoes or not all(any(k * y > 0 for y, _ in p.furos_mesa.posicoes) for k in (1, -1)):
        raise LigacaoInvalida("as cantoneiras pedem parafusos na alma da viga e dos dois lados dela no pilar")
    _ponta_da_viga(p, g, face + p.folga / 1000, face)
    alma, mesa, no = f"{p.viga.nome} alma", _no_apoio(p), "na viga de apoio" if p.apoio == VIGA else "no pilar"
    for k, lado in ((-1, "esq."), (1, "dir.")):
        canto = (face + t / 2) * X + k * (sv.tw + t) / 2 * Y + (p.chapa_z / 1000 - h / 2) * Z
        furo_viga = min((x for x, _ in p.furos.posicoes), default=1000 * aba) / 1000 - t / 2
        furo_pilar = min((k * y for y, _ in p.furos_mesa.posicoes if k * y > 0), default=1000 * aba) / 1000 - (sv.tw + t) / 2
        for nome, v, outra, furo in (("na viga", X, alma, furo_viga), (no, k * Y, mesa, furo_pilar)):
            peca = f"Aba {nome}, {lado}"
            g.pecas.append(Peca(peca, _faixas(canto, v, h * Z, furo - 0.75 * p.furos.d / 1000, aba - t / 2), t, p.aco_chapa, barra=f"Cantoneira {lado}"))
            g.contatos.append((outra, peca))
    _parafusos(p.furos, g, face * X, X, Z, Y, ("Aba na viga, esq.", alma, "Aba na viga, dir."), "A")
    for k, lado in ((-1, "esq."), (1, "dir.")):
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

    def contorno(self, alem: float = 0.0):
        """A aba vista de lado, no plano (x, z), com mais `alem` metros além da chapa."""
        from shapely.geometry import Polygon
        lo, hi = _altura_na_chapa(self.diagonal.barra.secao)
        a, b = self.no + self.r * self.u, self.no + (self.r + self.liga + alem) * self.u
        return Polygon([(q[0], q[2]) for q in (a + lo * self.n, b + lo * self.n, b + hi * self.n, a + hi * self.n)])


def _altura_na_chapa(s: SecaoAco) -> tuple[float, float]:
    """m, do eixo da barra às bordas dela vistas de lado; a quina da cantoneira fica em cima."""
    return (s.yg - s.b, s.yg) if s.forma == "L" else (-s.h / 2, s.h / 2)


def _barras_na_chapa(p: Parametros, face: float) -> list[_NaChapa]:
    """Cada barra começa no primeiro ponto do eixo dela em que fica à `folga` da mesa e das barras já postas."""
    if not p.diagonais:
        raise LigacaoInvalida("a treliça não tem barras")
    if len({d.barra.nome for d in p.diagonais}) < len(p.diagonais):
        raise LigacaoInvalida("há duas barras da treliça com o mesmo nome")
    r, folga = [], p.folga / 1000
    for d in p.diagonais:
        s, a, nome = d.barra.secao, math.radians(d.angulo), d.barra.nome
        if s.forma != "U" and (s.forma != "L" or abs(s.h - s.b) > 1e-6):
            raise LigacaoInvalida(f"a barra «{nome}» tem de ser cantoneira de abas iguais ou perfil U")
        if d.pecas not in (1, 2):
            raise LigacaoInvalida(f"a barra «{nome}» tem de ter uma peça ou duas")
        if abs(d.angulo) > 85:
            raise LigacaoInvalida(f"o ângulo da barra «{nome}» tem de ficar entre −85° e 85°")
        if d.n < 2:
            raise LigacaoInvalida(f"a barra «{nome}» precisa de pelo menos dois parafusos: com um só ela gira na chapa")
        q = _NaChapa(d, (face - p.no_x / 1000) * X, np.array([math.cos(a), 0, math.sin(a)]), np.array([-math.sin(a), 0, math.cos(a)]),
                     (2 * p.ponta + (d.n - 1) * p.entre_furos) / 1000, max(2.0 * s.b, s.h, 0.10))
        while q.contorno().bounds[0] < face + folga - 1e-9 or any(q.contorno(VAO).distance(o.contorno(VAO)) < folga - 1e-9 for o in r):
            q.r += 0.0025
            if q.r > VAO / 2:
                raise LigacaoInvalida(f"a barra «{nome}» não cabe entre a mesa e as outras barras: mude o ângulo dela")
        r.append(q)
    return r


def _trelica(p: Parametros, g: Ligacao) -> None:
    """A chapa de nó no plano da alma, soldada na mesa do pilar ou banzo I ou parafusada no banzo de peças duplas, e as barras de cantoneira ou U
    parafusadas nela, em corte duplo quando são de duas peças. A linha dos furos fica fora do eixo da barra, e essa excentricidade entra no cálculo."""
    from shapely.geometry import LineString, box
    from shapely.ops import unary_union
    t = p.t_chapa / 1000
    if banzo_parafusado(p):
        tras, face = _costas_do_banzo(p.pilar.secao)
        barras, meio = _barras_na_chapa(p, face), (2 * p.ponta + (p.n_banzo - 1) * p.entre_furos) / 2000
        contorno = unary_union([*(q.contorno() for q in barras), box(max(tras, filas_do_banzo(p)[0] - p.ponta / 1000), -meio, face, meio)]).convex_hull
        g.pecas.append(Peca(CHAPA_DE_NO, [np.array([x * X + z * Z for x, z in contorno.simplify(1e-4).exterior.coords[:-1]])], t, p.aco_chapa))
        _banzo(p, g, max(abs(contorno.bounds[1]), abs(contorno.bounds[3])))
        _barras_da_trelica(p, g, barras)
        return
    face, h = _apoiar(p, g), p.altura_chapa / 1000
    for d in p.diagonais:                                   # a mais larga para um dos lados da chapa
        _caber_entre_as_mesas(p, t + 2 * d.barra.secao.b, f"a barra «{d.barra.nome}»")
    barras = _barras_na_chapa(p, face)
    meio = float(np.mean([(q.no + q.r * q.u)[2] for q in barras]))
    contorno = unary_union([*(q.contorno() for q in barras), LineString([(face, meio - h / 2), (face, meio + h / 2)])]).convex_hull
    pe = [face * X + (meio + k * h / 2) * Z for k in (-1, 1)]
    if abs(meio) + h / 2 > g.extremos[0].origem[2]:
        raise LigacaoInvalida("a chapa de nó sai do trecho de pilar da análise: diminua o ângulo das barras")
    g.pecas.append(Peca(CHAPA_DE_NO, [np.array([x * X + z * Z for x, z in contorno.simplify(1e-4).exterior.coords[:-1]])], t, p.aco_chapa))
    for lado, txt in ((-1, "esquerda"), (1, "direita")):
        g.soldas.append(Solda(f"{CHAPA_DE_NO}, {txt}", CHAPA_DE_NO, _no_apoio(p), *pe, lado * Y, p.solda_alma, p.fw))
    _barras_da_trelica(p, g, barras)


def banzo_parafusado(p: Parametros) -> bool:
    return p.tipo == TRELICA and p.pilar.secao.forma in ("L", "U")


def _costas_do_banzo(s: SecaoAco) -> tuple[float, float]:
    """x (m) da borda de trás e da borda do lado das barras, a partir do eixo do banzo: o da cantoneira passa a `yg` da quina, que fica para trás."""
    return (-s.yg, s.b - s.yg) if s.forma == "L" else (-s.h / 2, s.h / 2)


def filas_do_banzo(p: Parametros) -> list[float]:
    """x (m) de cada fila de parafusos, a partir do eixo do banzo."""
    s = p.pilar.secao
    x = _filas(s, p.gabarito_banzo)
    return [-x[0]] if s.forma == "L" else x                 # a quina do banzo fica para trás


def _filas(s: SecaoAco, q: float | None) -> list[float]:
    """m, do eixo da barra a cada fila de parafusos, para cima. `q`: o gabarito em mm; nada = o usual."""
    if s.forma == "L":
        return [s.yg - (gabarito_da_aba(s) if q is None else q / 1000)]
    q = (0.0 if s.h < 0.150 else 0.005 * round(0.55 * s.h / 0.005)) if q is None else q / 1000
    return [-q / 2, q / 2] if q else [0.0]


def _banzo(p: Parametros, g: Ligacao, meia_chapa: float) -> None:
    """O banzo contínuo de duas cantoneiras ou dois U, preso nas duas pontas, com 1,25 altura dele além da chapa."""
    b, t = p.pilar, p.t_chapa / 1000
    s = b.secao
    if s.forma == "L" and abs(s.h - s.b) > 1e-6:
        raise LigacaoInvalida(f"o banzo «{b.nome}» tem de ser cantoneira de abas iguais")
    if p.n_banzo < 2:
        raise LigacaoInvalida(f"o banzo «{b.nome}» precisa de pelo menos dois parafusos por fila")
    H = meia_chapa + 1.25 * s.h
    na_chapa = _encostar(b, g, -H * Z, H * Z, -X if s.forma == "L" else X, t, COSTAS, ("de dentro", "de fora"))
    z0 = -(p.n_banzo - 1) * p.entre_furos / 2
    furos = replace(p.furos, posicoes=[(z0 + i * p.entre_furos, 1000 * x) for i in range(p.n_banzo) for x in filas_do_banzo(p)])
    _parafusos(furos, g, np.zeros(3), Z, X, Y, (na_chapa[0], CHAPA_DE_NO, na_chapa[1]), f"{b.nome}-", 0)
    eixos = np.array([Z, Y, -X])
    g.extremos += [lm.Extremo(b.nome, H * Z, eixos, True), lm.Extremo(b.nome, -H * Z, -eixos, True)]


def _encostar(b: Barra, g: Ligacao, a, c, n, t: float, lados, mesas: tuple[str, str] = ("de cima", "de baixo")) -> list[str]:
    """As peças da barra, de `a` a `c` no eixo dela, encostadas na chapa de espessura `t`, uma em cada um dos `lados`. A quina da cantoneira, ou a primeira das
    `mesas` do U, fica para o lado `n`. Devolve a aba ou a alma de cada uma, que é a que encosta."""
    s, r = b.secao, []
    for lado, txt in lados:
        y, parte = lado * (t + s.tw) / 2 * Y, "aba na chapa" if s.forma == "L" else "alma"
        lugar = f", {txt}" if txt else ""
        r.append(f"{b.nome} {parte}{lugar}")
        if s.forma == "L":
            quina = (s.yg - s.tw / 2) * n + y                                                  # encontro dos planos médios das duas abas
            g.pecas += [Peca(r[-1], [_faixa(a + quina, c + quina, (s.tw / 2 - s.b) * n)], s.tw, b.aco, lm.PERFIL, b.nome),
                        Peca(f"{b.nome} aba livre{lugar}", [_faixa(a + quina, c + quina, lado * (s.b - s.tw / 2) * Y)], s.tw, b.aco, lm.PERFIL, b.nome)]
        else:
            x = (s.h - s.tf) / 2 * n
            g.pecas.append(Peca(r[-1], [_faixa(a - x + y, c - x + y, 2 * x)], s.tw, b.aco, lm.PERFIL, b.nome))
            for k, mesa in zip((1, -1), mesas):
                g.pecas.append(Peca(f"{b.nome} mesa {mesa}{lugar}", [_faixa(a + k * x + y, c + k * x + y, lado * (s.b - s.tw / 2) * Y)], s.tf, b.aco,
                                    lm.PERFIL, b.nome))
        g.contatos.append((CHAPA_DE_NO, r[-1]))
    return r


def _barras_da_trelica(p: Parametros, g: Ligacao, barras: list[_NaChapa]) -> None:
    t = p.t_chapa / 1000
    for k, q in enumerate(barras):
        barra, u, n, so = q.diagonal.barra, q.u, q.n, q.diagonal.pecas == 1
        s, nome, a, c = barra.secao, barra.nome, q.no + q.r * u, q.no + (q.r + q.liga + q.livre) * u
        lados = ((COSTAS[0][0], ""),) if so else COSTAS
        abas = _encostar(barra, g, a, c, n, t, lados)
        furos = replace(p.furos, posicoes=[(p.ponta + i * p.entre_furos, 1000 * v) for i in range(q.diagonal.n) for v in _filas(s, q.diagonal.gabarito)])
        _parafusos(furos, g, a, u, n, Y, (abas[0], CHAPA_DE_NO, *abas[1:]), f"{nome}-", 0)
        # a força corre no centro de gravidade da barra: na de uma peça só, ao lado da chapa (D-3235)
        fora = lados[0][0] * (t / 2 + (s.yg if s.forma == "L" else s.xg)) * Y if so else 0 * Y
        g.extremos.append(lm.Extremo(nome, c + fora, np.array([u, np.cross(n, u), n]), False, q.no + fora,
                                     {caso: (v[k] if k < len(v) else 0.0, 0.0, 0.0, 0.0, 0.0, 0.0) for caso, v in p.casos.items()}, FORA_DO_PLANO))


def gabarito_da_aba(s: SecaoAco) -> float:
    """m, da quina à linha dos furos."""
    return 0.005 * round(0.55 * s.b / 0.005)


def _outra_viga(p: Parametros, g: Ligacao, x0: float) -> Barra:
    """A viga do outro lado da emenda, presa na ponta."""
    b = Barra(f"{p.viga.nome} (outro lado)", p.viga.secao, p.viga.aco)
    x1 = x0 - max(1.1 * b.secao.h, 0.25)
    g.pecas += perfil_i(b, x1 * X, x0 * X, Y, Z)
    g.extremos.append(lm.Extremo(b.nome, x1 * X, np.diag([-1.0, -1.0, 1.0]), True))
    return b


def _emenda_topo(p: Parametros, g: Ligacao) -> None:
    t = p.t_chapa / 1000
    b = _outra_viga(p, g, -t)
    g.pecas += [_chapa_de_topo(p, "Chapa de topo", t / 2), _chapa_de_topo(p, "Chapa de topo (outro lado)", -t / 2)]
    _ponta_da_viga(p, g, t, 0.0)
    g.contatos.append(("Chapa de topo", "Chapa de topo (outro lado)"))
    g.soldas += soldas_de_topo(p, p.viga, t * X, "Chapa de topo", "") + soldas_de_topo(p, b, -t * X, "Chapa de topo (outro lado)", "Outro lado: ")
    _parafusos(p.furos, g, np.zeros(3), Y, Z, -X, ("Chapa de topo", "Chapa de topo (outro lado)"))


def _emenda_talas(p: Parametros, g: Ligacao) -> None:
    """Uma tala em cada mesa, por fora, e duas na alma. As posições dos furos são da ponta de cada viga e repetem-se do outro lado."""
    s, meia, t, tm = p.viga.secao, p.folga / 2000, p.t_chapa / 1000, p.t_tala / 1000
    b = _outra_viga(p, g, -meia)
    _ponta_da_viga(p, g, meia, 0.0)
    if p.furos_mesa.posicoes:
        comp = meia + max(x for x, _ in p.furos_mesa.posicoes) / 1000 + 1.75 * p.furos_mesa.d / 1000
        for k, nome in ((1, "superior"), (-1, "inferior")):
            z0 = k * (s.h / 2 + tm / 2) * Z
            tala = f"Tala {nome}"
            g.pecas.append(Peca(tala, [_faixa(-comp * X - s.b / 2 * Y + z0, comp * X - s.b / 2 * Y + z0, s.b * Y)], tm, p.aco_chapa))
            for lado, v in ((1, p.viga), (-1, b)):
                mesa = f"{v.nome} mesa {nome}"
                g.contatos.append((tala, mesa))
                _parafusos(p.furos_mesa, g, lado * meia * X, lado * X, Y, -k * Z, (tala, mesa), "M")
    if p.furos.posicoes:
        comp = meia + max(x for x, _ in p.furos.posicoes) / 1000 + 1.75 * p.furos.d / 1000
        h = p.altura_chapa / 1000
        if h > s.h - 2 * s.tf - 2 * s.raio:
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
        if any(max(abs(c[1]), abs(c[3])) > 1e-9 for c in p.casos.values()):
            raise LigacaoInvalida("a placa de cisalhamento só leva o cortante na direção da alma: com Vy ou Mx, escolha o atrito ou os chumbadores")
        if any(abs(x) < (p.chave_t + medida.furo) / 2 and abs(y) < (p.chave_largura + medida.furo) / 2 for x, y in p.furos.posicoes):
            raise LigacaoInvalida("há chumbador no lugar da placa de cisalhamento: afaste-o ou diminua a largura dela")
        chave = bp.Chave(p.chave_altura, p.chave_largura, p.chave_t, p.aco_chapa.fy)
    placa = "Placa de base"
    g.base = bp.Base(placa, p.placa_x, p.placa_y, p.t_chapa, p.bloco_x, p.bloco_y, p.bloco_h, p.fck, p.argamassa, p.cortante, [
        bp.Chumbador(f"B{k + 1}", x / 1000 * X + y / 1000 * Y, (placa,), d, p.embutimento, a) for k, (x, y) in enumerate(p.furos.posicoes)], chave, s.h * 1000, a,
        tuple(1000 * v for v in max(s.mesas or ((s.b, s.tf),))), p.bloco_dx, p.bloco_dy, vizinhas)
    alto = max((z for no in p.nos for _x, _y, z in no.contorno), default=0.0) / 1000
    H = t + max(1.1 * s.h, 0.25, alto + s.h / 2 if p.nos else 0.0)
    pecas, soldas, cg = pe_do_perfil(p, p.pilar, t * Z, H * Z, placa)
    g.pecas += [Peca(placa, [_faixa(-lx / 2 * X - ly / 2 * Y + t / 2 * Z, lx / 2 * X - ly / 2 * Y + t / 2 * Z, ly * Y)], t, p.aco_chapa), *pecas]
    g.soldas += soldas
    casos = {k: np.array(v, float) for k, v in p.casos.items()}
    for no in p.nos:
        _no_na_base(p, g, no, [q for q in pecas if q.barra == p.pilar.nome], cg, casos)
    g.extremos.append(lm.Extremo(p.pilar.nome, H * Z + cg, EIXOS_DA_BASE, False, cg, {k: tuple(map(float, v)) for k, v in casos.items()}))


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
