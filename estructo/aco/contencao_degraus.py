"""AS.5g: os degraus da escada metálica como contenção lateral das longarinas (NBR 8800:2024, 4.12; D-3721 e D-3722). Sem Qt.

O degrau não prende a longarina a um ponto fixo: liga uma à outra. São três verificações:
- Flexão: contenção de torção nodal (4.12.3.6), pelo momento e pela rigidez do degrau e da ligação dele.
- Compressão: as duas longarinas e os degraus trabalham como barra composta com presilhas (EN 1993-1-1, 6.4), que flamba de lado inteira.
- As duas longarinas podem ainda tombar juntas, com os degraus sem se deformar: momento crítico do par.
Entradas em mm, kN e kN·m; vãos e inércias em m."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from estructo.aco import barras as ba
from estructo.aco import ligacoes as lg
from estructo.aco.barras import Passo
from estructo.aco.ligacoes import Conferencia
from estructo.aco.ligacoes_escada import cordao, eletrodo
from estructo.aco.materiais import GAMA_A1, E, G, Aco
from estructo.modelo import pecas_soldadas as ps

GAMA_R = 1.35                            # 4.12.2.2 e 4.12.3.3
POISSON = 0.3
DO_PAR = 0.70                            # do momento crítico do par, para a 2ª ordem não contar (AASHTO LRFD, 6.10.3.4.2)
DA_BORDA = 45.0                          # do parafuso à borda da chapa lateral (`macros_escada._prender_degraus`)
FAIXA = 0.01695                          # flecha da faixa apoiada nas duas bordas com força no meio: 0,01695·P·h²/D (Timoshenko e Woinowsky-Krieger, 1959)


@dataclass(frozen=True)
class Degrau:
    """O degrau comum, como a macro o faz. `inercia` (m⁴) é a da flexão vertical do que chega à ligação: na
    grade, só as portantes (`inercia_da_grade`), sem contar com as frentes."""
    vao: float                           # m
    largura: float
    piso: float                          # espessura da chapa ou altura da grade
    frente: float                        # altura
    t: float                             # espessura das frentes
    inercia: float
    lateral: float = 0.0                 # espessura da chapa lateral; zero no degrau soldado
    entre: float = 0.0                   # entre os dois parafusos
    parafuso: float = 0.0
    grade: str = ""

    @property
    def ate_o_piso(self) -> float:
        """Do parafuso, no meio da altura livre, à face de baixo do piso e, igual, à borda de baixo da chapa lateral."""
        return (self.frente - self.piso) / 2

    @property
    def faixa(self) -> float:
        """Da chapa lateral que trabalha com cada parafuso: 1,75 vez a distância de cada lado (6.3.5.2)."""
        return min(1.75 * self.ate_o_piso, DA_BORDA) + min(1.75 * self.ate_o_piso, self.entre / 2)


def portantes(d: Degrau) -> tuple[int, float, float]:
    """(quantas, altura, espessura), mm."""
    alto, tb, passo, _malha = ps.medidas_da_grade(d.grade)
    return math.floor(d.largura / passo + 1e-6), alto, tb


def inercia_da_grade(largura: float, grade: str) -> float:
    """m⁴, só das barras portantes numa `largura` em mm."""
    alto, tb, passo, _malha = ps.medidas_da_grade(grade)
    return math.floor(largura / passo + 1e-6) * tb * alto ** 3 / 12 * 1e-12


# ------------------------------------------------------------------------------------------------ rigidez
def rigidez_da_ligacao(d: Degrau) -> float:
    """kN·m/rad de giro em torno do eixo da longarina: a chapa lateral, balanço do piso ao parafuso, e o piso até as frentes o enrijecerem, em um
    oitavo da largura: com isso a conta fica abaixo do modelo de cascas em todos os casos de `tools/bench/cascas_do_degrau.py`. A grade não tem a
    segunda parcela: as portantes chegam em pé."""
    e, mole = E / 1000, 0.0
    if d.lateral:
        mole += d.ate_o_piso / (e * 2 * d.faixa * d.lateral ** 3 / 12)
    if not d.grade:
        mole += (d.largura / 8) / (e * d.largura * d.piso ** 3 / 12)
    return 1 / mole / 1000 if mole else math.inf


def rigidez_do_degrau(d: Degrau) -> float:
    """kN·m/rad em cada ponta: 2EI/S, com as duas longarinas girando em sentidos contrários. No mesmo sentido são 6EI/S, com uma longarina
    subindo e a outra descendo: é o tombamento do par, verificado à parte."""
    return 1 / (d.vao / (2 * E * 1000 * d.inercia) + 1 / rigidez_da_ligacao(d))


def rigidez_de_lado(d: Degrau, h: float, tw: float) -> float:
    """kN·m/rad em cada ponta, no plano do piso, com os dois giros no mesmo sentido: o degrau em curvatura dupla e a alma da longarina, `h` × `tw`,
    empurrada num parafuso e puxada no outro, com a chapa lateral e o piso que levam a força até ele."""
    e = E / 1000
    if d.grade:                                              # as portantes e as barras de ligação formam um quadro: rigidez ao deslizamento, kN
        (n, alto, tb), (_h, _t, passo, malha) = portantes(d), ps.medidas_da_grade(d.grade)
        barras, ligacao = n * alto * tb ** 3 / 12, (n - 1) * ps.LIGACAO_DA_GRADE ** 4 / 12
        desliza = 1 / (malha ** 2 / (12 * e * barras) + malha * passo / (12 * e * ligacao))
        degrau = d.vao * desliza / 2
    else:
        degrau = 6 * E * 1000 * d.piso * d.largura ** 3 / 12 * 1e-12 / d.vao
    return 1 / (1 / degrau + 1 / mola_de_lado(d, h, tw))


def mola_de_lado(d: Degrau, h: float, tw: float) -> float:
    """kN·m/rad: a alma da longarina, a lateral e o piso, sem o degrau, contra o giro em torno da vertical."""
    e = E / 1000
    placa = e * tw ** 3 / (12 * (1 - POISSON ** 2))
    braco = d.entre or 2 * d.largura / 3
    mole = FAIXA * h ** 2 / placa                             # mm/kN em cada parafuso
    if d.lateral:
        mole += d.ate_o_piso ** 3 / (3 * e * d.faixa * d.lateral ** 3 / 12)
        if not d.grade:
            mole += d.ate_o_piso ** 2 * (d.largura / 8) / (e * d.faixa * d.piso ** 3 / 12)
    return braco ** 2 / (2 * mole) / 1000


def rigidez_da_alma(ho: float, tw: float) -> float:
    """Ssec, kN·m/rad, sem enrijecedor (4.12.3.6); mm."""
    return 3.3 * E / ho * 1.5 * ho * tw ** 3 / 12 / 1e6


# ------------------------------------------------------------------------------------------------ o par de longarinas
def flambagem_do_par(s, comprimento: float, entre: float, passo: float, k: float) -> float:
    """kN: a força crítica de lado das duas longarinas juntas. `entre` eixos e `passo` dos degraus em m; `k`: a rigidez de cada ponta do degrau.
    EN 1993-1-1, 6.4.3.1: 1/Sv soma o degrau, a/(2k), e a longarina entre degraus, a²/(24EI). O que cada uma aguenta sozinha se soma."""
    e, p2 = E * 1000, math.pi ** 2 / comprimento ** 2
    sv = 1 / (passo / (2 * k) + passo ** 2 / (24 * e * s.iy))
    return 2 * p2 * e * s.iy + 1 / (1 / (p2 * e * 2 * s.area * (entre / 2) ** 2) + 1 / sv)


def momento_critico_do_par(s, comprimento: float, entre: float) -> float:
    """kN·m, a soma dos momentos das duas longarinas quando tombam juntas: a flambagem lateral com torção da seção formada pelas duas, com
    I = 2·Iy, J = 2·J e Cw = 2·Ix·(S/2)² (Yura, Helwig, Herman e Zhou, 2008)."""
    e, cw = E * 1000, 2 * s.ix * (entre / 2) ** 2 + 2 * s.cw
    return math.pi / comprimento * math.sqrt(e * 2 * s.iy * (G * 1000 * 2 * s.j + math.pi ** 2 * e * cw / comprimento ** 2))


def fora_do_centro(s) -> float:
    """m, da face em que o degrau encosta ao centro de cisalhamento: no U ele fica para lá das costas; no I, no meio da alma."""
    return s.tw / 2 if s.forma == "I" else abs(s.xg + s.x0)


# ------------------------------------------------------------------------------------------------ a ligação
def da_ligacao(d: Degrau, m: float, de_lado: float, aco: Aco, tw: float, fy_alma: float, reacao: float = 0.0) -> list[Conferencia]:
    """`m` e `de_lado`: kN·m numa ponta do degrau, em torno do eixo da longarina e do eixo vertical. O pior sentido de `m` é o que afasta a parte de
    baixo: só a chapa lateral e o piso trabalham, sem contar com as frentes. `reacao`: kN do degrau, que
    chega junto com o momento dela e vai inteira à borda da frente, a favor da segurança."""
    fy, fw, saida = aco.fy / GAMA_A1 / 1000, eletrodo("E70XX"), []
    passos = (Passo("M", m, "kN·m"), Passo("M de lado", de_lado, "kN·m"), Passo("V", reacao, "kN"))
    m, de_lado = 1000 * m, 1000 * de_lado
    if d.lateral:
        z = d.ate_o_piso
        puxa = m / z / 2 + de_lado / d.entre                 # em cada parafuso
        c = lg.combinados(puxa, reacao * (0.5 + d.largura / 2 / d.entre), d.parafuso, lg.classe("ASTM A325"))
        saida.append(Conferencia("Parafuso do degrau", c.item, c.sd, c.rd, "", passos=(*passos, Passo("braço", z, "mm"), *c.passos)))
        saida.append(Conferencia("Flexão da chapa lateral", "5.4.2", puxa * z / 1000, d.faixa * d.lateral ** 2 / 4 * fy / 1000, "kN·m", passos=(
            Passo("força no parafuso", puxa, "kN"), Passo("do parafuso ao piso", z, "mm"), Passo("largura que trabalha", d.faixa, "mm"))))
    outra = d.lateral or tw
    if d.grade:
        n, alto, tb = portantes(d)                          # soldadas em pé, dos dois lados
        q = 1000 * (3 * m / (n * alto ** 2) + 3 * de_lado / (n * alto * d.largura))
        corre = 1000 * 4 * reacao / (2 * n * alto)
        perna = lg.perna_minima(min(tb, outra))
    else:                                                    # o piso, com um filete de cada lado
        saida.append(Conferencia("Flexão do piso na ligação", "5.4.2", m / 1000, d.largura * d.piso ** 2 / 4 * fy / 1000, "kN·m", passos=(
            Passo("largura", d.largura, "mm"), Passo("t", d.piso, "mm"))))
        q = 1000 * (m / (d.largura * d.piso) + 3 * de_lado / d.largura ** 2)
        corre = 1000 * 4 * reacao / d.largura                # a reação inteira na metade de um filete só, a favor da segurança
        perna = lg.perna_minima(min(d.piso, outra))
    saida.append(cordao("Solda do degrau", math.hypot(q, corre), perna, fw, *passos))
    plastico = tw ** 2 / 4 * fy_alma / GAMA_A1 / 1000        # kN·mm/mm
    if d.lateral:                                            # força concentrada na alma: charneira em leque, 2π·mp
        saida.append(Conferencia("Flexão da alma da longarina", "5.4.2", puxa, 2 * math.pi * plastico, passos=(Passo("força no parafuso", puxa, "kN"), Passo("tw", tw, "mm"))))
    else:
        saida.append(Conferencia("Flexão da alma da longarina", "5.4.2", (m + de_lado) / 1000, d.largura * plastico / 1000, "kN·m", passos=(Passo("tw", tw, "mm"),)))
    return saida


# ------------------------------------------------------------------------------------------------ tudo
@dataclass(frozen=True)
class Par:
    """As duas longarinas iguais de uma escada, do pé ao topo, com os esforços de cálculo."""
    secao: object
    fy: float                            # MPa
    comprimento: float                   # m, desenvolvido
    entre: float                         # m, entre eixos
    passo: float                         # m, dos degraus, na inclinação
    degraus: int
    m: float                             # kN·m: o maior momento numa longarina
    soma: float                          # o das duas juntas
    n: float                             # kN: a maior compressão numa longarina
    esmaga: float                        # kN: a resistência à compressão sem flambagem global
    flexao: float                        # Mx,sd/Mx,rd da longarina, com o Lb dos degraus
    basta: float                         # m: Lqb, o maior comprimento destravado com que a longarina ainda resiste (4.12.3.4)


def conferir(par: Par, d: Degrau, reacao: float, aco: Aco) -> list[Conferencia]:
    """`reacao`: kN de cálculo de uma ponta do degrau, que chega fora do centro de cisalhamento da longarina."""
    s, e, saida = par.secao, E * 1000, []
    tw, ho, lb = 1000 * s.tw, 1000 * (s.h - s.tf), max(par.passo, min(par.basta, par.comprimento))
    comuns = (Passo("Msd", par.m, "kN·m"), Passo("L", par.comprimento, "m"), Passo("n", par.degraus), Passo("Lbb", lb, "m", "4.12.3.4"))
    # --- a força do par de lado, com a curvatura inicial de L/500 e as duas longarinas (4.10.3.3)
    ncr = flambagem_do_par(s, par.comprimento, par.entre, par.passo, rigidez_de_lado(d, ho, tw))
    total, inicial = 2 * par.n, par.comprimento / 500 * math.sqrt(0.5 * (1 + 1 / 2))
    corte = math.pi * total * inicial / par.comprimento / (1 - total / ncr) if total < ncr else math.inf
    # --- flexão: contenção de torção
    mbr, torce = 0.024 * par.m * par.comprimento / (par.degraus * lb), reacao * fora_do_centro(s)
    if math.isfinite(corte):
        for c in da_ligacao(d, mbr + torce, corte * par.passo / 2, aco, tw, par.fy, reacao):
            saida.append(replace(c, passos=(*comuns, Passo("Mbr", mbr, "kN·m", "4.12.3.6"), Passo("da reação fora do centro", torce, "kN·m"), *c.passos)))
    st, ssec = 2.4 * GAMA_R * par.comprimento * par.m ** 2 / (par.degraus * e * s.iy), rigidez_da_alma(ho, tw)
    saida.append(Conferencia("Rigidez à torção", "4.12.3.6", st / (1 - st / ssec) if st < ssec else math.inf, rigidez_do_degrau(d), "kN·m/rad", passos=(
        *comuns, Passo("ST", st, "kN·m/rad"), Passo("Ssec", ssec, "kN·m/rad"), Passo("rigidez da ligação", rigidez_da_ligacao(d), "kN·m/rad"))))
    # --- as duas juntas
    mcr = momento_critico_do_par(s, par.comprimento, par.entre)
    saida.append(Conferencia("Tombamento das duas longarinas", "AASHTO, 6.10.3.4.2", par.soma, DO_PAR * mcr, "kN·m", passos=(
        Passo("Mcr do par", mcr, "kN·m"), Passo("entre eixos", par.entre, "m"), Passo("L", par.comprimento, "m"))))
    if par.n > 1e-3:
        chi = ba.fator_chi(math.sqrt(2 * s.area * par.fy * 1000 / ncr))
        axial = par.n / (chi * par.esmaga)
        saida.append(Conferencia("Flambagem das duas de lado", "5.5.1.2", axial + 8 / 9 * par.flexao if axial >= 0.2 else axial / 2 + par.flexao, 1.0, "", passos=(
            Passo("Nsd de cada", par.n, "kN"), Passo("Ncr do par", ncr, "kN", "EN 1993-1-1, 6.4.3.1"),
            Passo("λ equivalente", math.pi * math.sqrt(e * 2 * s.area / ncr)), Passo("χ", chi), Passo("Nsd/Nrd", axial), Passo("Mx,sd/Mx,rd", par.flexao))))
    return saida
