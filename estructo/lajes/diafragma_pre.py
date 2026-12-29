"""PRE.23i e 23l (D-4101, D-4105 e D-4106): o vento no diafragma da laje de painéis pré-moldados (alveolar ou π). Sem Qt.

A laje leva o vento da fachada aos pilares, como uma viga deitada. No pórtico do edifício pré-moldado as vigas são articuladas nas pontas e cada
pórtico fica com o vento da fachada dele: a laje não aparece. Aqui os casos de vento se resolvem de novo com o piso rígido no plano, que manda a
força aos pilares mais rígidos e dá à laje o esforço maior. Entre as meias alturas de baixo e de cima do piso, cada pilar recebe a diferença dos
cortantes dos dois lances e a carga que o vento lhe deu. A do vento chega espalhada na fachada, com carga linear de mesma força e mesmo momento;
a dos cortantes, no eixo dele. Num corte s, paralelo ao vento, com tudo o que fica de um lado:

    V(s) = Σ forças na direção do vento        M(s) = Σ força · braço, no meio do piso

Verificações no ELU (γf·V, γf·M), com o braço z do banzo de viga-parede no trecho contínuo de laje do corte (`braco`):
- junta: v = Vd/z por metro, igual ao fluxo nas juntas paralelas e nas perpendiculares ao vento, só na capa. Até 0,15·fctd·capa dispensa a
  verificação (NBR 9062:2017, 7.2.4.1.4.2); acima, a tela que atravessa a junta leva tudo, As = v/(µ·fyd), com µ = 1,0 e fyd ≤ 435 MPa;
- compressão das bielas da capa: v ≤ 0,27·αv2·fcd·capa (NBR 6118:2023, 17.4.2.2);
- sem capa, a junta passa pelo graute da alveolar, com até 0,10 MPa na altura do painel menos 3,5 cm (EN 1992-1-1:2004, 10.9.3(12)), ou pelos
  conectores das mesas da π, somada à força vertical que eles já levam (`Trecho`);
- borda: As = Md/(z·fyd) nas duas, porque o vento inverte;
- ligação com o pilar: As = Rd/fyd, com R a diferença dos cortantes do pilar no piso, toda ela passando pela laje.

Com o desaprumo no pórtico (critério `desaprumo_no_portico`), ele entra aqui do mesmo jeito (D-4107): sozinho e somado ao vento do mesmo lado, com o mesmo γf.
Cada carga vertical do piso ganha a componente horizontal dela, no lugar em que está, e a laje a recebe espalhada como a do vento.

Na laje em pedaços separados, ou com pilar longe dela, cada pedaço é um corpo rígido (`em_pedacos`): recebe os cortantes e o vento dos pilares dele e as
forças das vigas que o ligam ao resto. O equilíbrio do piso é conferido em cada caso. O que não fecha (pilar em cascas, carga fora dos pilares) sai como NÃO VERIFICADO.

Unidades: m, kN e MPa.
"""
from __future__ import annotations

import copy
import itertools
import math
from dataclasses import dataclass, replace

import numpy as np
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from estructo.analitico import desaprumo as dp
from estructo.analitico import vento as vt
from estructo.concreto import ancoragem as anc
from estructo.geometria.solidos import faixa_viga
from estructo.lajes import junta_pi as jp
from estructo.modelo import alveolares as al
from estructo.modelo.conjuntos_metalicos import fazem_de_pilar
from estructo.unidades import KN_POR_TF

FYD = 500.0 / anc.GAMA_S             # MPa; o da tela CA-60 fica no mesmo valor
MU = 1.0
PASSO = 0.25                         # m, entre os cortes
FECHA = 0.02                         # da força do piso: o erro do equilíbrio que se aceita
PEQUENA = 0.02                       # da força do piso: o cortante que pode sobrar onde não há laje
ENCOSTA = 0.60                       # m, do eixo do pilar à laje: o pilar de canto com a laje na face da viga
NA_LAJE = 0.05                       # m, do nó da viga à laje com as vigas dela
MESMO_NIVEL = 0.01                   # m, entre lajes do mesmo piso
FRESTA = 0.0025                      # m, a metade da folga de desenho entre a laje e a viga que se fecha
TOL = 1e-6
RIGIDO = "portico_diafragma_mestre_escravo"
SEM_CONECTOR = "painel π sem capa com uma junta sem conector que sirva, ou ao lado de faixa concretada ou de viga: ela não passa a força"
TAU_GRAUTE = 0.10                    # MPa, face muito lisa, a da fôrma metálica (EN 1992-1-1:2004, 10.9.3(12))
FUNDO_DA_JUNTA = 0.035               # m, da altura do painel que não conta: o graute não chega ao fundo
GRAUTE, CONECTORES = "graute", "conectores"
SEM_VENTO = "o pórtico não tem casos de vento: ligue as ações horizontais nos critérios"


@dataclass(frozen=True)
class NoPiso:
    """O que um pilar traz ao piso: posição (s: de través ao vento; r: na direção dele), vento, forças do corte dos lances (na direção do vento e de
    s) e o momento de eixo vertical."""
    pilar: str
    s: float
    r: float
    vento: float
    fd: float
    fs: float = 0.0
    mz: float = 0.0
    viga: str = ""                   # PRE.23l: a que liga o pedaço de laje ao resto do piso, no lugar do pilar


@dataclass(frozen=True)
class Trecho:
    """O que as juntas de uma laje levam no plano, por metro."""
    dispensa: float                  # kN/m, sem tela
    limite: float                    # kN/m, com ela: as bielas da capa; sem capa, a própria dispensa
    sem_capa: str = ""               # GRAUTE ou CONECTORES
    deslocado: bool = False          # algum conector saiu do lugar por um recorte ou furo
    conectores: tuple = ()           # (força vertical por metro / resistência, resistência ao longo da junta em kN, distância de agora), de cada painel

    def passo(self, v: float) -> float:
        """m, a distância entre conectores que serve para `v`; 0: nenhuma menor que a de agora."""
        leva = min(1.0 / (a + v / h) for a, h, _s in self.conectores)
        passo = math.floor(min(leva, 2.0 * (leva - jp.DA_PONTA)) / 0.05 + 1e-9) * 0.05
        return round(passo, 2) if jp.PASSO_MINIMO - 1e-9 <= passo < min(s for _a, _h, s in self.conectores) - 1e-9 else 0.0


@dataclass(frozen=True)
class Corte:
    s: float
    v: float                         # kN, o maior em módulo dos dois lados
    m: float                         # kN·m
    sobra: tuple[float, float] = (0.0, 0.0)          # (V, M) logo depois do corte


@dataclass(frozen=True)
class Diafragma:
    """Um piso numa direção do vento, com o maior de cada esforço de cálculo entre os casos dela."""
    pavimento: str
    ocorrencia: int
    direcao: str
    forca: float = 0.0               # kN, a característica do vento no piso, a maior
    vd: float = 0.0                  # kN no corte da junta mais solicitada
    junta: float = 0.0               # kN/m
    dispensa: float = 0.0            # kN/m
    biela: float = 0.0               # kN/m
    tela: float = 0.0                # cm²/m, a atravessar as juntas; 0: dispensada
    md: float = 0.0                  # kN·m no corte da borda mais solicitada
    borda: float = 0.0               # cm² em cada borda
    rd: float = 0.0                  # kN no pilar mais solicitado
    pilar: str = ""
    motivo: str = ""
    pavimento_id: str = ""
    graus: int = 0                   # a direção do vento
    por_pilar: tuple = ()            # PRE.23j: ((id do pilar, ((Fx, Fy) de cálculo em cada caso, kN, …)), …)
    onde_tela: tuple = ()            # PRE.23j: ((s0, s1), …), as faixas de través ao vento em que a junta passa da dispensa
    pedaco: int = 0                  # PRE.23l: 1, 2, … na laje em pedaços separados
    sem_capa: str = ""               # GRAUTE ou CONECTORES, na junta mais solicitada
    deslocado: bool = False          # com conector fora do lugar por um recorte ou furo: a distância que serve não se sabe de antemão
    passo: float = 0.0               # m, entre os conectores, quando os de agora não servem; 0: só com capa
    viga: str = ""                   # a viga mais solicitada entre o pedaço e o resto do piso
    viga_kn: float = 0.0
    por_viga: tuple = ()             # PRE.23t: ((id da viga, ((x, y), (x, y)) da barra, ((Fx, Fy) de cálculo nela em cada caso, kN, …)), …), sem laje
    tem_sem_capa: bool = False       # alguma laje do pedaço
    folga: float | None = None       # PRE.23w: kN/m, a menor sobra entre as juntas de todas as lajes, sem contar tela a mais
    junta_sem_capa: float = 0.0      # e a maior força nas das lajes sem capa
    com_desaprumo: bool = False      # somado ao vento, como no pórtico

    @property
    def ligacao(self) -> float:
        """cm², do piso ao pilar mais solicitado."""
        return self.rd / FYD * 10.0

    @property
    def ok(self) -> bool:
        return not self.motivo and self.junta <= self.biela * (1.0 + TOL)

    @property
    def nome(self) -> str:
        return self.pavimento + (f" ({self.ocorrencia}ª)" if self.ocorrencia > 1 else "") + (f", pedaço {self.pedaco}" if self.pedaco else "")


# --- estática ------------------------------------------------------------------------------------------------------------
def braco(vao: float, altura: float) -> float:
    """m, o de viga-parede biapoiada (Leonhardt e Mönnig, v. 2), até 0,8 da altura."""
    if altura <= 0.0:
        return 0.0
    return min(0.6 * vao if vao <= altura else 0.15 * (vao + 3.0 * altura), 0.8 * altura)


class Fachada:
    """O vento espalhado na fachada: a carga linear com a força e o momento das cargas que o pórtico recebeu nos pilares."""

    def __init__(self, nos: list[NoPiso], extensao: tuple[float, float]):
        self.s0, s1 = min(extensao[0], *(n.s for n in nos)), max(extensao[1], *(n.s for n in nos))
        self.largura = s1 - self.s0
        meio = (self.s0 + s1) / 2.0
        self.media = sum(n.vento for n in nos) / self.largura
        self.inclinacao = 12.0 * sum(n.vento * (n.s - meio) for n in nos) / self.largura ** 3

    def ate(self, s: float) -> tuple[float, float]:
        """(kN, kN·m em relação a s) do trecho até s."""
        x, w = s - self.s0, self.largura
        return self.media * x + self.inclinacao * (x ** 2 - w * x) / 2.0, self.media * x ** 2 / 2.0 + self.inclinacao * (x ** 3 / 6.0 - w * x ** 2 / 4.0)


def cortes(nos: list[NoPiso], extensao: tuple[float, float], outros=()) -> list[Corte]:
    """V e M ao longo do piso, de ponta a ponta, também nos s de `outros`; no último, o que sobra. O momento é tomado no meio dos pilares, na direção do vento."""
    vento = Fachada(nos, extensao)
    r0 = (min(n.r for n in nos) + max(n.r for n in nos)) / 2.0
    n = max(math.ceil(vento.largura / PASSO), 1)
    lugares = sorted({round(float(x), 6) for x in (*np.linspace(vento.s0, vento.s0 + vento.largura, n + 1), *(x.s for x in nos), *(x for x in outros if vento.s0 < x < vento.s0 + vento.largura))})
    saida = []
    for s in lugares:
        v, m = vento.ate(s)
        lados = []
        for deles in ([n for n in nos if n.s < s - TOL], [n for n in nos if n.s <= s + TOL]):
            lados.append((float(v + sum(n.fd for n in deles)), float(m + sum(n.fd * (s - n.s) + n.fs * (n.r - r0) + n.mz for n in deles))))
        saida.append(Corte(s, *(max(x, key=abs) for x in zip(*lados)), sobra=lados[-1]))
    return saida


def resistencias(fck: float, capa: float) -> tuple[float, float]:
    """(kN/m que dispensa a verificação da junta, kN/m das bielas), na capa."""
    alfa_v2 = 1.0 - fck / 250.0
    return jp.LIMITE_DA_JUNTA * anc.fctd(fck) * capa * 1000.0, 0.27 * alfa_v2 * fck / 1.4 * capa * 1000.0


def no_graute(fck: float, altura: float) -> float:
    """kN/m que a junta grauteada da alveolar sem capa leva."""
    return min(jp.LIMITE_DA_JUNTA * anc.fctd(fck), TAU_GRAUTE) * max(altura - FUNDO_DA_JUNTA, 0.0) * 1000.0


def nos_conectores(conectores) -> Trecho | None:
    """`conectores`: (`junta_pi.Conector`, m de junta no mais carregado ou None) de cada painel. A força vertical e a do plano somam-se em
    proporção às resistências: v · a + vh · a/Rh ≤ 1. None sem conector que sirva."""
    if any(x is None or x.espacamento <= 0.0 or x.rd_horizontal <= 0.0 for x, _a in conectores):
        return None
    leva = min(max(1.0 - (a := trecho or x.vd / x.v) * x.v / x.rd_vertical, 0.0) * x.rd_horizontal / a for x, trecho in conectores)
    return Trecho(leva, leva, CONECTORES, any(a for _x, a in conectores), tuple(dict.fromkeys((x.v / x.rd_vertical, x.rd_horizontal, x.espacamento) for x, _a in conectores)))


# --- pórtico -------------------------------------------------------------------------------------------------------------
class Lances:
    """As barras de pilar que cruzam cada cota."""

    def __init__(self, edificio, snap):
        self.snap = snap
        self.nomes = {p.id: p.nome for p in edificio.pilares}
        self.de_pilar = {*self.nomes, *fazem_de_pilar(edificio)}
        offs = {o.id: o.vetor for o in snap.offsets}
        self.barras = []
        for b in snap.barras:
            if b.tipo == "portico" and b.origem and b.origem[0].elemento_id in self.de_pilar:
                (p, _i, _oi), (q, _j, _oj) = dp._pontas(snap, b, offs)  # noqa: SLF001
                if abs(p[2] - q[2]) > TOL:
                    self.barras.append((b, p, q))
        self.offs = offs
        self.dono = {}
        for b, p, q in self.barras:
            for no, z in ((b.no_i, p[2]), (b.no_j, q[2])):
                self.dono.setdefault(no, b.origem[0].elemento_id)

    def cargas_de_barra(self, caso: str, baixo: float | None, cima: float | None, dentro: set[str] | None = None, pilares=None):
        """[(pilar ou "", x, y, Fx, Fy)]: as resultantes das cargas de `caso` nas barras do piso. A do lance é toda do piso de cima dele, porque o corte de
        `forcas` leva a força do pé do lance. `dentro`, `pilares`: os nós e os pilares do pedaço."""
        barras = {b.id: b for b in self.snap.barras}
        soltas = [(x, None, x.q) for x in self.snap.cargas if x.caso == caso]
        soltas += [(x, x.posicao, x.forca) for x in self.snap.cargas_concentradas if x.caso == caso]
        for x, posicao, f in soltas:
            b = barras.get(x.barra_id)
            if b is None:
                continue
            (p, _i, _oi), (q, _j, _oj) = dp._pontas(self.snap, b, self.offs)  # noqa: SLF001
            dono = b.origem[0].elemento_id if b.origem else ""
            lance = dono in self.de_pilar and abs(p[2] - q[2]) > TOL
            comprimento = math.dist(p, q)
            if lance:
                alto = max(p[2], q[2])
                aqui = (baixo is None or alto >= baixo) and (cima is None or alto < cima) and (pilares is None or dono in pilares)
            else:
                meio = (p[2] + q[2]) / 2.0
                aqui = (baixo is None or meio > baixo) and (cima is None or meio <= cima) and (dentro is None or {b.no_i, b.no_j} <= dentro)
            if not aqui or comprimento <= TOL:
                continue
            if posicao is None:
                de, ate = x.trecho if x.trecho else (0.0, comprimento)
                posicao, vezes = (de + ate) / 2.0, ate - de
            else:
                vezes = 1.0
            t = posicao / comprimento
            yield dono if lance else "", p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1]), f[0] * vezes, f[1] * vezes

    def das_vigas(self, resultado, dentro: set[str]):
        """[(viga, x, y, Fx, Fy, Mz)]: o que cada barra que sai do pedaço faz nele. `dentro`: os nós do pedaço."""
        for b in self.snap.barras:
            if b.tipo != "portico" or (b.no_i in dentro) == (b.no_j in dentro) or b.id not in resultado.esforcos:
                continue
            pontas = dp._pontas(self.snap, b, self.offs)  # noqa: SLF001
            e, eixos = resultado.esforcos[b.id], np.array(resultado.eixos[b.id])
            k, p = (0, pontas[0][0]) if b.no_i in dentro else (6, pontas[1][0])
            f, m = -np.array(e[k:k + 3]) @ eixos, -np.array(e[k + 3:k + 6]) @ eixos
            yield b.origem[0].elemento_id if b.origem else "", p[0], p[1], f[0], f[1], m[2]

    def no_pedaco(self, pedaco: Pedaco, baixo: float | None, cima: float | None) -> set[str]:
        """Os nós do pedaço, com os dos pilares dele, entre as meias alturas do piso."""
        z = {n.id: n.z for n in self.snap.nos}
        return {no for no in pedaco.nos | {k for k, dono in self.dono.items() if dono in pedaco.pilares}
                if (baixo is None or z[no] > baixo) and (cima is None or z[no] <= cima)}

    def sem_laje(self, resultado, numero: int, pedacos, baixo: float | None, cima: float | None):
        """[(viga, ((x, y), (x, y)), Fx, Fy, se toca o pedaço)]: a força nas barras de viga do piso que saem do pedaço `numero` ou que não tocam nenhum (de um
        pilar solto a outro)."""
        nos = {p.numero: self.no_pedaco(p, baixo, cima) for p in pedacos}
        todos = set().union(*nos.values())
        for b in self.snap.barras:
            if b.tipo != "portico" or not b.origem or b.origem[0].elemento_id in self.de_pilar or b.id not in resultado.esforcos:
                continue
            pontas = {b.no_i, b.no_j}
            toca = len(pontas & nos[numero]) == 1
            if not toca and pontas & todos:
                continue
            (p, _i, _oi), (q, _j, _oj) = dp._pontas(self.snap, b, self.offs)  # noqa: SLF001
            z = (p[2] + q[2]) / 2.0
            if (baixo is not None and z <= baixo) or (cima is not None and z > cima):
                continue
            f = np.array(resultado.esforcos[b.id][:3]) @ np.array(resultado.eixos[b.id])
            yield b.origem[0].elemento_id, tuple(tuple(round(float(v), 4) for v in x[:2]) for x in (p, q)), f[0], f[1], toca

    def forcas(self, resultado, cota: float):
        """[(pilar, x, y, Fx, Fy, Mz)]: o que a parte de cima faz na de baixo, no corte em `cota`."""
        for b, p, q in self.barras:
            if not min(p[2], q[2]) < cota <= max(p[2], q[2]) or b.id not in resultado.esforcos:
                continue
            e, eixos = resultado.esforcos[b.id], np.array(resultado.eixos[b.id])
            k, ponta = (0, p) if p[2] < q[2] else (6, q)
            f, m = -np.array(e[k:k + 3]) @ eixos, -np.array(e[k + 3:k + 6]) @ eixos
            t = (cota - p[2]) / (q[2] - p[2])
            x, y = p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])
            yield b.origem[0].elemento_id, x, y, f[0], f[1], m[2] + (ponta[0] - x) * f[1] - (ponta[1] - y) * f[0]


def nos_do_piso(lances: Lances, resultado, caso: str, angulo: float, baixo: float | None, cima: float | None, pedaco: Pedaco | None = None) -> list[NoPiso]:
    """`baixo`, `cima`: as meias alturas dos lances; None sem lance. `pedaco`: só o que é dele, com as vigas que o ligam ao resto."""
    d, t = (math.cos(angulo), math.sin(angulo)), vt._transversal(angulo)  # noqa: SLF001
    snap, saida = lances.snap, []
    for cota, sinal in ((baixo, -1.0), (cima, 1.0)):
        for pilar, x, y, fx, fy, mz in lances.forcas(resultado, cota) if cota is not None else ():
            if pedaco is not None and pilar not in pedaco.pilares:
                continue
            saida.append(NoPiso(pilar, x * t[0] + y * t[1], x * d[0] + y * d[1], 0.0, sinal * (fx * d[0] + fy * d[1]), sinal * (fx * t[0] + fy * t[1]), sinal * mz))
    posicao = {n.id: n for n in snap.nos}
    dentro = None
    if pedaco is not None:
        dentro = lances.no_pedaco(pedaco, baixo, cima)
        for viga, x, y, fx, fy, mz in lances.das_vigas(resultado, dentro):
            if viga in lances.de_pilar:
                continue                                  # o lance do pilar já entrou, no corte
            saida.append(NoPiso("", x * t[0] + y * t[1], x * d[0] + y * d[1], 0.0, fx * d[0] + fy * d[1], fx * t[0] + fy * t[1], mz, viga or "viga"))
    for pilar, x, y, fx, fy in lances.cargas_de_barra(caso, baixo, cima, dentro, pedaco.pilares if pedaco else None):
        saida.append(NoPiso(pilar, x * t[0] + y * t[1], x * d[0] + y * d[1], fx * d[0] + fy * d[1], 0.0, fx * t[0] + fy * t[1]))
    for c in snap.cargas_nodais:
        n = posicao[c.no]
        if dentro is not None and c.no not in dentro:
            continue
        if c.caso == caso and (baixo is None or n.z > baixo) and (cima is None or n.z <= cima):
            saida.append(NoPiso(lances.dono.get(c.no, ""), n.x * t[0] + n.y * t[1], n.x * d[0] + n.y * d[1],
                                c.forca[0] * d[0] + c.forca[1] * d[1], 0.0, c.forca[0] * t[0] + c.forca[1] * t[1], c.momento[2]))
    return saida


@dataclass(frozen=True)
class Pedaco:
    """Um corpo rígido do piso partido."""
    numero: int                      # 1, 2, …; 0: a laje é uma só, com pilar longe dela
    pilares: frozenset
    nos: frozenset                   # escravos dele e os presos a eles por elo rígido
    motivo: str = ""                 # por que não se verifica


def em_pedacos(edificio, snap) -> tuple:
    """(snapshot com um diafragma por pedaço de laje, {(pavimento, repetição): [Pedaco]}). Fica como está o piso de laje inteira com todos os
    pilares encostados nela. O pilar e a viga fora dos pedaços ficam soltos no plano: só as barras os ligam."""
    por_id = {p.id: p for p in edificio.pavimentos}
    lances = Lances(edificio, snap)
    posicao, presos = {n.id: n for n in snap.nos}, _presos(snap)
    diafragmas, mestres, pedacos = [], [], {}
    for d in snap.diafragmas:
        pav = por_id.get(d.planta_id)
        if pav is None or not any(al.e_de_paineis(x) for x in pav.lajes):
            diafragmas.append(d)
            continue
        plantas = Piso(edificio, pav, d.ocorrencia).pedacos
        secoes = secoes_dos_pilares(edificio, [i.cota for i in edificio.instancias_de(pav.id) if i.indice == d.ocorrencia])
        grupos: dict[str, list] = {}
        for no in d.escravos:
            grupos.setdefault(presos.get(no, no), []).append(no)
        onde: dict[int, list] = {k: [] for k in range(len(plantas))}
        longe, em_dois = False, {}
        for nos in grupos.values():
            do_pilar = [n for n in nos if n in lances.dono]
            n = posicao[min(do_pilar or nos)]
            distancia, k = min((p.distance(Point(n.x, n.y)), k) for k, p in enumerate(plantas))
            pilar = lances.dono.get(n.id, "")
            tocam = [i for i, p in enumerate(plantas) if pilar in secoes and p.distance(secoes[pilar]) <= NA_LAJE]        # a seção, no pilar-parede
            if tocam or distancia <= (ENCOSTA if do_pilar else NA_LAJE):
                onde[k if k in tocam or not tocam else tocam[0]] += nos
                em_dois.update({i: pilar for i in tocam if len(tocam) > 1})
            else:
                longe = longe or bool(do_pilar)
        if len(plantas) == 1 and not longe:
            diafragmas.append(d)
            continue
        lista = []
        for k, nos in onde.items():
            mestre = d.mestre if k == 0 else f"{d.mestre}.{k + 1}"
            if k:
                mestres.append(replace(posicao[d.mestre], id=mestre, x=plantas[k].centroid.x, y=plantas[k].centroid.y))
            if nos:
                diafragmas.append(replace(d, id=d.id if k == 0 else f"{d.id}.{k + 1}", mestre=mestre, escravos=tuple(sorted(nos))))
            juntos = {presos.get(n, n) for n in nos}
            lista.append(Pedaco(k + 1 if len(plantas) > 1 else 0, frozenset(lances.dono[n] for n in nos if n in lances.dono),
                                frozenset(nos) | {n for n, r in presos.items() if r in juntos},
                                f"o {lances.nomes.get(em_dois[k], 'pilar')} encosta em dois pedaços da laje" if k in em_dois else ""))
        pedacos[d.planta_id, d.ocorrencia] = lista
    usados = {d.mestre for d in diafragmas}
    soltos = {d.mestre for d in snap.diafragmas} - usados
    if not pedacos:
        return snap, {}
    nos = (*(n for n in snap.nos if n.id not in soltos), *(m for m in mestres if m.id in usados))
    return replace(snap, nos=nos, diafragmas=tuple(diafragmas)), pedacos


def secoes_dos_pilares(edificio, cotas) -> dict:
    """{id: contorno em planta} dos pilares que chegam a uma das cotas ou passam por ela."""
    from estructo.geometria.solidos import solidos_do_pilar
    saida = {}
    for q in edificio.pilares:
        aqui = [p for p in solidos_do_pilar(edificio, q) if any(p.z0 - 0.05 <= z <= p.z1 + 0.05 for z in cotas)]
        if aqui:
            saida[q.id] = unary_union([Polygon(p.contorno) for p in aqui])
    return saida


def _presos(snap) -> dict[str, str]:
    """{nó: representante} dos nós unidos por elo rígido."""
    pai: dict[str, str] = {}

    def raiz(a: str) -> str:
        while pai.setdefault(a, a) != a:
            a = pai[a]
        return a
    for b in snap.barras:
        if b.tipo == "elo_rigido":
            a, c = raiz(b.no_i), raiz(b.no_j)
            pai[max(a, c)] = min(a, c)
    return {n: raiz(n) for n in list(pai)}


# --- laje ----------------------------------------------------------------------------------------------------------------
class Piso:
    """As lajes de uma repetição do pavimento, com as vigas entre elas."""

    def __init__(self, edificio, pavimento, ocorrencia: int):
        from estructo.modelo import pavimento_tipo as pt
        lidas = [pt.ler(x, pavimento.id, ocorrencia) for x in pavimento.lajes if x.contorno]
        vazios = unary_union([Polygon(a.contorno).buffer(0) for a in getattr(pavimento, "aberturas", ()) if len(getattr(a, "contorno", ()) or ()) > 2])
        vigas = [Polygon(faixa_viga(*_ate_a_face(a, b, float(v.b)), float(v.b), v.alinhamento, float(v.excentricidade))).buffer(0)
                 for v in (pt.ler(x, pavimento.id, ocorrencia) for x in pavimento.vigas) for a, b in itertools.pairwise(v.pontos)]
        lajes = unary_union([Polygon(x.contorno, x.furos).buffer(0) for x in lidas])
        # a viga une as lajes dos dois lados dela, mas sozinha, sem laje, não é diafragma: a faixa da largura dela sai
        tira = max((float(v.b) for v in pavimento.vigas), default=0.0) / 2.0 + 0.01
        inteira = unary_union([lajes, *vigas]).buffer(FRESTA, join_style=2).buffer(-FRESTA, join_style=2).difference(vazios)
        inteira = inteira.buffer(-tira, join_style=2).buffer(tira, join_style=2)
        self.lajes = [x for x in lidas if al.e_de_paineis(x)]
        self.capas = [(Polygon(x.contorno).buffer(0), float(x.nervura.capa)) for x in self.lajes]
        # a laje solta, sem painel, não participa
        self.tudo = unary_union([q for q in getattr(inteira, "geoms", [inteira]) if any(q.intersects(p) for p, _c in self.capas)])
        self.fck = float(edificio.fck_do_pavimento(pavimento))
        self.rebaixos = [(Polygon(x.contorno).buffer(0), float(x.rebaixo)) for x in lidas]

    @property
    def pedacos(self) -> list:
        """Os corpos separados, da esquerda para a direita e de baixo para cima."""
        return sorted(getattr(self.tudo, "geoms", [self.tudo]), key=lambda p: (round(p.bounds[0], 2), round(p.bounds[1], 2)))

    @property
    def em_niveis(self) -> bool:
        """Se há lajes em níveis diferentes: a junta entre elas é um degrau, e a força não passa de uma à outra no plano."""
        deles = [z for p, z in self.rebaixos if self.tudo.intersection(p).area > 1e-6]
        return bool(deles) and max(deles) - min(deles) > MESMO_NIVEL

    def so(self, numero: int) -> Piso:
        """Só o pedaço `numero` (1, 2, …); 0: o piso inteiro."""
        if not numero:
            return self
        x = copy.copy(self)
        x.tudo = self.pedacos[numero - 1]
        dele = [k for k, (p, _c) in enumerate(self.capas) if x.tudo.intersection(p).area > 1e-6]
        x.lajes, x.capas = [self.lajes[k] for k in dele], [(self.capas[k][0].intersection(x.tudo), self.capas[k][1]) for k in dele]
        return x

    def trechos(self, conectores: dict) -> list[Trecho | None]:
        """Das `lajes`, na ordem. `conectores`: {id da laje π sem capa: [(Conector, m)]}, um por painel. None: junta sem conector que sirva."""
        saida = []
        for x, (_p, capa) in zip(self.lajes, self.capas):
            if capa > 0.0:
                saida.append(Trecho(*resistencias(self.fck, capa)))
            elif al.e_laje_pi(x):
                deles = conectores.get(x.id)
                saida.append(nos_conectores(deles) if deles and not x.nervura.faixas_moldadas else None)
            else:
                leva = no_graute(self.fck, x.nervura.painel.altura)
                saida.append(Trecho(leva, leva, GRAUTE))
        return saida

    def girado(self, angulo: float):
        """(as lajes, [painéis de cada uma]) com s em x e o vento em −y."""
        def girar(p):
            t = vt._transversal(angulo)  # noqa: SLF001
            return affinity.affine_transform(p, [t[0], t[1], -math.cos(angulo), -math.sin(angulo), 0.0, 0.0])
        return girar(self.tudo), [girar(p) for p, _capa in self.capas]


def _ate_a_face(a, b, largura: float) -> tuple:
    """O trecho com meia largura a mais em cada ponta: no canto do piso as duas vigas fecham a quina, onde está o pilar."""
    n = math.dist(a, b)
    if n <= TOL:
        return a, b
    x, y = ((q - p) / n * largura / 2.0 for p, q in zip(a, b))
    return (a[0] - x, a[1] - y), (b[0] + x, b[1] + y)


def _linha(planta, s: float) -> LineString:
    return LineString([(s, planta.bounds[1] - 1.0), (s, planta.bounds[3] + 1.0)])


def quinas(*plantas) -> list[float]:
    """Os s dos vértices da laje e os do meio entre dois seguidos: nenhum rasgo, por estreito que seja, fica entre dois cortes."""
    partes = [q for p in plantas for q in getattr(p, "geoms", [p])]
    s = sorted({round(p[0], 4) for q in partes for anel in (q.exterior, *q.interiors) for p in anel.coords})
    return [*s, *((a + b) / 2.0 for a, b in itertools.pairwise(s))]


def alturas(planta, lugares) -> dict[float, float]:
    """{s: m do maior trecho contínuo de laje no corte}."""
    saida = {}
    for s in lugares:
        x = planta.intersection(_linha(planta, s))
        saida[s] = max((g.length for g in getattr(x, "geoms", [x])), default=0.0)
    return saida


# --- verificação ---------------------------------------------------------------------------------------------------------
def tem_paineis(edificio) -> bool:
    return any(al.e_de_paineis(x) for p in edificio.pavimentos for x in p.lajes)


def desaprumo_ligado(projeto, edificio) -> bool:
    return vt.ligado(projeto, edificio) and float(vt._valor(projeto, edificio, "desaprumo_no_portico")) >= 0.5  # noqa: SLF001


def _com_cargas(projeto, edificio, snap, portico):
    """`snap` com as cargas verticais do pórtico do global (`portico`, um `PorticoResolvido`) ou, sem ele, montadas agora."""
    from estructo import execucao_global as eg
    from estructo.aplicacoes import pilares_do_modelo as pmo
    pronto = portico if portico is not None else eg.portico_guardado(projeto, edificio)
    carregado, falha = pronto.transferido if getattr(pronto, "transferido", None) else pmo.montar_volta(projeto, edificio, "o diafragma", False, None)[1]
    if falha:
        raise ValueError(f"o desaprumo precisa das cargas das lajes, e a transferência delas falhou: {falha[:120]}")
    barras, nos = {b.id for b in snap.barras}, {n.id for n in snap.nos}
    if not {x.barra_id for x in (*carregado.cargas, *carregado.cargas_concentradas)} <= barras or not {x.no for x in carregado.cargas_nodais} <= nos:
        raise ValueError("o pórtico com as cargas não é o mesmo do vento")
    return replace(snap, casos=carregado.casos, cargas=carregado.cargas, cargas_concentradas=carregado.cargas_concentradas, cargas_nodais=carregado.cargas_nodais)


def portico_do_vento(projeto, edificio, portico_do_global=None) -> tuple:
    """(snapshot, {caso: resultado}, {(pavimento, repetição): [Pedaco]}) só dos casos de vento e, com o critério, dos de desaprumo, com cada piso, ou cada pedaço dele, rígido no plano."""
    from estructo.analitico import portico
    from estructo.analitico.solver.casos import ResolvedorDeCasos
    from estructo.modelo import Criterio
    outros = [c for c in projeto.criterios if c.chave != RIGIDO]
    rigido = replace(projeto, criterios=[*outros, Criterio(RIGIDO, 1.0, "edifício", edificio.id)])
    if not vt.ligado(rigido, edificio):
        return None, {}, {}
    snap = portico.gerar(rigido, edificio)
    casos = vt.casos_do_edificio(rigido, edificio)[0]
    if desaprumo_ligado(projeto, edificio):
        snap = vt.desaprumo_do_edificio(rigido, edificio, _com_cargas(projeto, edificio, snap, portico_do_global), casos)[0]
    snap, _avisos = vt.com_vento(snap, edificio, casos, vt.base_no_primeiro_piso(rigido, edificio), vt.faixa_de_cima_no_pe(rigido, edificio))
    snap, pedacos = em_pedacos(edificio, snap)
    resolver = ResolvedorDeCasos()
    return snap, {c: resolver(snap, c) for c in (*(c.nome for c in casos), *_desaprumos(snap))}, pedacos


def _desaprumos(snap) -> list[str]:
    nomes = {dp.nome_do_caso(d) for d in dp.DIRECOES}
    return [c.id for c in snap.casos if c.id in nomes]


def _grupos(casos, resultados, so_os_que_somam: bool = True) -> list[tuple[float, tuple[str, ...]]]:
    """[(ângulo, casos somados)]: cada vento, cada desaprumo e os pares dos dois, como nas combinações do pórtico: com a regra de 30 %, só os que se somam (D-376);
    sem ela, todos (D-215)."""
    desaprumos = [(math.radians(d), dp.nome_do_caso(d)) for d in dp.DIRECOES if dp.nome_do_caso(d) in resultados]
    ventos = [(c.angulo, c.nome) for c in casos]
    return [*((a, (n,)) for a, n in (*ventos, *desaprumos)),
            *((a, (n, m)) for a, n in ventos for b, m in desaprumos if not so_os_que_somam or math.cos(a - b) > 1e-9)]


def verificar(projeto, edificio, portico_do_global=None) -> list[Diafragma]:
    """Vazia sem laje de painéis. `portico_do_global`: o que acabou de ser resolvido, com as cargas que o desaprumo pede."""
    if not tem_paineis(edificio):
        return []
    return do_portico(projeto, edificio, portico_do_vento(projeto, edificio, portico_do_global))


_ULTIMO: list = [None, None]          # PRE.23j: (chave do modelo, resultado), para a prancha avulsa não refazer o pórtico a cada tipo


def do_modelo(projeto, edificio, resultado=None) -> list[Diafragma]:
    """O do modelo como está; `resultado`: o que o global acabou de fazer."""
    if not tem_paineis(edificio):
        return []
    chave = _chave(projeto, edificio)
    if resultado is not None or _ULTIMO[0] != chave:
        _ULTIMO[:] = [chave, resultado if resultado is not None else verificar(projeto, edificio)]
    return _ULTIMO[1]


def guardado(projeto, edificio) -> list[Diafragma] | None:
    """O último calculado, se é deste modelo; None sem ele. O memorial do pilar vê por aqui as bainhas da prancha, sem refazer o pórtico."""
    if _ULTIMO[0] is None or not tem_paineis(edificio):
        return None
    return _ULTIMO[1] if _ULTIMO[0] == _chave(projeto, edificio) else None


def _chave(projeto, edificio) -> str:
    from estructo import processamento as prc
    return repr((edificio.id, prc.assinaturas(edificio, projeto.criterios)))


def do_portico(projeto, edificio, portico) -> list[Diafragma]:
    por_id = {p.id: p for p in edificio.pavimentos}
    instancias = edificio.instancias()
    com = [k for k, i in enumerate(instancias) if any(al.e_de_paineis(x) for x in por_id[i.pavimento_id].lajes)]
    from estructo.analitico.combinacoes import coeficientes_do_projeto, pares_do_projeto
    snap, resultados, pedacos = portico
    casos = [c for c in vt.casos_do_edificio(projeto, edificio)[0] if c.nome in resultados]
    gama = coeficientes_do_projeto(projeto, edificio)[0].gama_q
    grupos = _grupos(casos, resultados, pares_do_projeto(projeto, edificio))
    lances = Lances(edificio, snap) if casos else None
    dos_paineis = _conectores_sem_capa(projeto, edificio)
    saida = []
    for k in com:
        inst = instancias[k]
        pav = por_id[inst.pavimento_id]
        if not casos:
            saida.append(Diafragma(pav.nome, inst.indice, "", motivo=SEM_VENTO, pavimento_id=pav.id))
            continue
        piso = Piso(edificio, pav, inst.indice)
        baixo = (instancias[k - 1].cota + inst.cota) / 2.0 if k else None
        cima = (inst.cota + instancias[k + 1].cota) / 2.0 if k + 1 < len(instancias) else None
        por_direcao: dict[int, list] = {}
        for angulo, somados in grupos:
            por_direcao.setdefault(round(math.degrees(angulo)) % 180, []).append((angulo, somados))
        do_piso = pedacos.get((pav.id, inst.indice)) or [None]
        for pedaco in do_piso:
            numero = pedaco.numero if pedaco else 0
            este = piso.so(numero)
            trechos = este.trechos({k: v for (p, vez, k), v in dos_paineis.items() if (p, vez) == (pav.id, inst.indice)})
            base = Diafragma(pav.nome, inst.indice, "", pavimento_id=pav.id, pedaco=numero, tem_sem_capa=any(c <= 0.0 for _p, c in este.capas),
                             com_desaprumo=any(len(x) > 1 for _a, x in grupos))
            for graus, deles in por_direcao.items():
                saida.append(_da_direcao(este, trechos, lances, resultados, deles, gama, baixo, cima, replace(base, direcao=f"{graus}°", graus=graus), pedaco, do_piso))
    nomes = {v.id: v.nome for p in edificio.pavimentos for v in p.vigas}
    return [replace(d, viga=nomes.get(d.viga, d.viga)) if d.viga else d for d in saida]


def _conectores_sem_capa(projeto, edificio) -> dict:
    """{(pavimento, repetição, laje π sem capa): [(Conector ou None, m de junta no mais carregado)]}, um por painel. O painel sem vizinho não tem conector:
    a junta dele é com a faixa concretada ou com a viga, e nada a segura."""
    if not any(al.e_laje_pi(x) for p in edificio.pavimentos for x in p.lajes):
        return {}
    from estructo.lajes import paineis_pi as lpi
    saida: dict = {}
    for peca in lpi.pecas(edificio, projeto.criterios):
        if min(peca.posicao.capas) > 0.0:
            continue
        x, postos = peca.armado.conector if peca.armado else None, peca.conectores
        trecho = postos.leva / x.v if x and x.v > 0.0 and postos and postos.mudou else None
        for (pav, vez, laje, _i), (_nome, painel) in zip(peca.posicao.ocorrencias, peca.paineis):
            saida.setdefault((pav, vez, laje), []).append((x if painel.vizinho else None, trecho))
    return saida


def _da_direcao(piso: Piso, trechos, lances: Lances, resultados, casos, gama: float, baixo, cima, base: Diafragma, pedaco: Pedaco | None, pedacos=()) -> Diafragma:
    if piso.em_niveis:
        return replace(base, motivo="as lajes do piso estão em níveis diferentes: o degrau entre elas não passa a força no plano")
    if None in trechos:
        return replace(base, motivo=SEM_CONECTOR)
    if pedaco is not None and pedaco.motivo:
        return replace(base, motivo=pedaco.motivo)
    if baixo is None:
        return replace(base, motivo="o piso não tem lance de pilar embaixo: a força vai direto à fundação")
    x, forcas, das_vigas, passam = base, {}, {}, []
    for angulo, somados in casos:
        nos = [n for caso in somados for n in nos_do_piso(lances, resultados[caso], caso, angulo, baixo, cima, pedaco)]
        forca = sum(n.vento for n in nos)
        planta, paineis = piso.girado(angulo)
        extensao = planta.bounds[0], planta.bounds[2]
        # a referência: o vento do piso ou, se for pouco, o cortante que passa pelos pilares
        passa = max(abs(forca), sum(abs(n.fd) for n in nos) / 2.0)
        if not nos or passa <= TOL:
            continue
        esforcos = cortes(nos, extensao, quinas(planta, *paineis))
        v, m = esforcos[-1].sobra
        if abs(v) > FECHA * passa or abs(m) > FECHA * passa * (extensao[1] - extensao[0]):
            return replace(base, motivo="as forças dos pilares não equilibram o vento do piso (pilar em cascas ou carga fora dos pilares)")
        alt = alturas(planta, [e.s for e in esforcos if extensao[0] < e.s < extensao[1]])
        x = replace(x, forca=max(x.forca, abs(forca)))
        for k, e in enumerate(esforcos):
            h = alt.get(e.s, 0.0)
            z = braco(extensao[1] - extensao[0], h)
            if z <= 0.1:
                if max(abs(e.v), abs(e.m) / (extensao[1] - extensao[0])) > PEQUENA * passa and extensao[0] < e.s < extensao[1]:
                    return replace(base, motivo=f"o piso não é contínuo: o corte a {_n(e.s - extensao[0])} m da ponta não tem laje")
                continue
            if gama * abs(e.m) / (z * FYD) * 10.0 > x.borda:
                x = replace(x, md=gama * abs(e.m), borda=gama * abs(e.m) / (z * FYD) * 10.0)
            v = gama * abs(e.v) / z
            for t in dict.fromkeys(t for p, t in zip(paineis, trechos) if p.intersects(_linha(planta, e.s))):
                x = _na_junta(x, t, gama * abs(e.v), v)
                if not t.sem_capa and v > t.dispensa * (1.0 + TOL):
                    passam.append((esforcos[max(k - 1, 0)].s, esforcos[min(k + 1, len(esforcos) - 1)].s))
        por_pilar: dict[str, list[float]] = {}
        for n in nos:
            if n.viga:
                continue
            soma = por_pilar.setdefault(n.pilar, [0.0, 0.0])
            soma[0] += n.fd
            soma[1] += n.fs
        (dx, dy), (tx, ty) = (math.cos(angulo), math.sin(angulo)), vt._transversal(angulo)  # noqa: SLF001
        por_viga: dict[tuple, list] = {}
        for caso in somados if pedaco is not None else ():
            for viga, barra, fx, fy, toca in lances.sem_laje(resultados[caso], pedaco.numero, pedacos, baixo, cima):
                soma = por_viga.setdefault((viga, barra), [0.0, 0.0, toca])
                soma[0] += fx
                soma[1] += fy
        for (viga, barra), (fx, fy, toca) in por_viga.items():
            if math.hypot(fx, fy) <= PEQUENA * passa:
                continue
            das_vigas.setdefault((viga, barra), []).append((float(gama * fx), float(gama * fy)))
            if toca and gama * math.hypot(fx, fy) > x.viga_kn:
                x = replace(x, viga=viga, viga_kn=float(gama * math.hypot(fx, fy)))
        for pilar, (a, b) in por_pilar.items():
            forcas.setdefault(pilar, []).append((float(gama * (a * dx + b * tx)), float(gama * (a * dy + b * ty))))
            if gama * math.hypot(a, b) > x.rd:
                x = replace(x, rd=gama * math.hypot(a, b), pilar=lances.nomes.get(pilar, ""))
    x = replace(x, por_pilar=tuple((k, tuple(v)) for k, v in forcas.items()), onde_tela=_unidas(passam),
                por_viga=tuple((*k, tuple(v)) for k, v in das_vigas.items()))
    return x if max(x.rd, x.viga_kn) > 0.0 else replace(base, motivo="nenhum pilar leva o vento deste piso")


def _na_junta(x: Diafragma, t: Trecho, vd: float, v: float) -> Diafragma:
    """`x` com a junta de `t` sob `v` (kN/m). Fica a que não atende ou, entre as que atendem, a mais perto da dispensa."""
    tela = v / (MU * FYD) * 10.0 if not t.sem_capa and v > t.dispensa * (1.0 + TOL) else 0.0
    sobra = (t.limite if t.sem_capa else t.dispensa) - v
    x = replace(x, tela=max(x.tela, tela), folga=sobra if x.folga is None else min(x.folga, sobra), junta_sem_capa=max(x.junta_sem_capa, v if t.sem_capa else 0.0))

    def ordem(junta, dispensa, limite):
        return junta > limite * (1.0 + TOL), junta / dispensa if dispensa > 0.0 else math.inf
    if (x.dispensa > 0.0 or x.junta > 0.0) and ordem(v, t.dispensa, t.limite) <= ordem(x.junta, x.dispensa, x.biela):
        return x
    falta = t.sem_capa == CONECTORES and v > t.limite * (1.0 + TOL)
    return replace(x, vd=vd, junta=v, dispensa=t.dispensa, biela=t.limite, sem_capa=t.sem_capa, passo=t.passo(v) if falta and not t.deslocado else 0.0, deslocado=t.deslocado)


def _unidas(faixas) -> tuple:
    """As faixas (de, até) que se tocam, juntas."""
    saida: list = []
    for a, b in sorted(faixas):
        if saida and a <= saida[-1][1] + TOL:
            saida[-1] = (saida[-1][0], max(b, saida[-1][1]))
        else:
            saida.append((a, b))
    return tuple(saida)


# --- textos --------------------------------------------------------------------------------------------------------------
def situacao(d: Diafragma) -> str:
    if d.motivo:
        return f"NÃO VERIFICADO: {d.motivo}"
    if not d.ok and d.sem_capa == GRAUTE:
        texto = "não atende: o graute das juntas não leva a força; preveja a capa"
    elif not d.ok and d.sem_capa == CONECTORES:
        texto = ("não atende com os conectores das mesas: " + (f"limite a {_n(d.passo)} m, nos critérios, a distância entre eles" if d.passo else
                 "há conector fora do lugar por recorte ou furo; reduza a distância entre eles, nos critérios, ou preveja a capa" if d.deslocado else "preveja a capa"))
    elif not d.ok:
        texto = "não atende: a capa não leva a compressão; aumente a espessura dela"
    elif d.tela > 0.0:
        texto = f"tela de {_n(d.tela)} cm²/m a mais nas juntas"
    else:
        texto = "atende" + {GRAUTE: ", pelo graute das juntas", CONECTORES: ", pelos conectores das mesas"}.get(d.sem_capa, "")
    return texto


def da_viga(d: Diafragma) -> str:
    """A força da viga que liga o pedaço ao resto do piso, com o aço em `diafragma_viga` (PRE.23t); vazio sem viga."""
    onde = "o pedaço" if d.pedaco else "a laje"
    return f"{d.viga} liga {onde} ao resto do piso com {_n(d.viga_kn / KN_POR_TF)} tf no plano: a ligação está na prancha «Armadura do diafragma»" if d.viga else ""


def avisos(lista: list[Diafragma]) -> list[str]:
    """Do que não se verifica, não atende, pede tela nas juntas ou carrega uma viga entre os pedaços."""
    return [f"{d.nome}: diafragma da laje{f', vento a {d.direcao}' if d.direcao else ''}: {'; '.join(x for x in (situacao(d), da_viga(d)) if x)}" for d in lista if d.motivo or not d.ok or d.tela > 0.0 or d.viga]


def _n(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")
