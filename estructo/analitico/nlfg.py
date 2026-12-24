"""NLFG.1 (VI.12, D-2271): pórtico com não linearidade física e geométrica, verificação de ELU depois do detalhamento.
Sem Qt; kN, m.

Em vez dos redutores aproximados (0,4·EIc nas vigas e 0,8·EIc nos pilares, NBR 6118:2023, 15.7.3), cada barra recebe a
rigidez à flexão EI = M/(1/r) da relação N-M-1/r da seção com a armadura detalhada (15.3.1), e o equilíbrio é procurado na
posição deslocada (P-Δ). Vãos e lances são subdivididos, e a deformada entre os nós dá também a 2ª ordem local.

Passos por combinação de ELU (`analisar`):
1. pórtico subdividido (`subdividir`): lances em barras de até 0,50 m e vigas de até 1,00 m; cargas nas mesmas posições;
2. esforços iniciais lineares com a rigidez do modelo (15.7.3) e a soma da combinação;
3. EI de cada barra pela média dos esforços das duas pontas dela (como o TQS; a parcela qℓ²/8 do pedaço, pequena com barras
   de até 1 m, fica fora da rigidez e entra na verificação), no diagrama de 2ª ordem com pico 1,10·fcd (15.3.1). Pilares: curva
   traçada com N/γf3 e lida em Md; com `momento_por_gama_f3`, em Md/γf3 (Figura 15.1; a leitura em Md dá curvatura maior
   e EI menor). Vigas: N e M de cálculo inteiros, com a força normal do pórtico. Curva oblíqua (a curvatura vetorial do
   par Mx, My) ou reta (rigidez secante em MRd/γf3 nos pilares e em MRd nas vigas, uma direção de cada vez);
4. casos resolvidos com essa EI e K + KG(N/γf3), com o N atualizado até os deslocamentos pararem;
5. verificação da seção (flexão composta, 17.2) com os esforços finais: nas pontas das barras de pilar e em cinco pontos
   de cada barra de viga, com a armadura de cada ponto.

γf3 na matriz geométrica: com as ações ÷ γf3 e os efeitos × γf3 (15.3.1), M = γf3·(M1/γf3 + N/γf3·v) = M1 + (N/γf3)·v',
v' = γf3·v: resolver com as ações de cálculo inteiras e KG(N/γf3) dá os esforços finais certos, e o deslocamento físico é
v'/γf3 (`deslocamentos` já sai dividido).

Barra sem armadura detalhada (ou cujo equilíbrio não fecha) fica com a rigidez inicial, com aviso. Direção com
|Md| < 1 kN·m no meio da barra (ponto de momento nulo) não tem curvatura que defina a secante: fica com EIc (D-2744).
A área, a torção e a rigidez lateral das vigas não mudam. Cortante, torção e o momento
lateral das vigas não são verificados aqui.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico import desaprumo as dp
from estructo.analitico import vtn as vt
from estructo.analitico.modelo_vi import _cargas_nos_pedacos
from estructo.analitico.solver import nucleo as nu
from estructo.analitico.solver import snapshot as ss
from estructo.concreto.secao.materiais import DIAGRAMA_SEGUNDA_ORDEM

VIGA, PILAR = "viga", "pilar"
M_NULO = 0.980665            # kN·m de cálculo (0,1 tf·m): abaixo disso a secante da direção não se define (D-2744)
MAX_ITERACOES = 30
ESTACOES_VIGA = (0.0, 0.25, 0.5, 0.75, 1.0)


class Cancelado(Exception):
    """O usuário parou a análise."""


class Instavel(ValueError):
    """Sem posição de equilíbrio na combinação: K + KG deixa de ser positiva definida ou os deslocamentos crescem."""


@dataclass(frozen=True)
class CriteriosNLFG:
    compr_viga: float = 1.0          # m, comprimento máximo da barra de viga
    compr_pilar: float = 0.5         # m, da barra de pilar
    nlf_vigas: bool = True
    nlf_pilares: bool = True
    nlg: bool = True
    curva_obliqua: bool = True       # False: secante em MRd/γf3, uma direção de cada vez («reta»)
    multiplicador_vigas: float = 1.0
    multiplicador_pilares: float = 1.0
    fluencia: float = 0.0            # φ: deformações do concreto × (1 + φ)
    desaprumo_x: float = 0.0         # rad, imperfeição global: os nós saem de prumo com a cota
    desaprumo_y: float = 0.0
    momento_minimo: bool = True      # confere também a envoltória do M1d,mín (11.3.3.4.3) nos pilares
    verificar: bool = True
    gama_f3: float = 1.1             # 15.3.1 (pilares e matriz geométrica)
    # 1: EI pelos esforços iniciais; n > 1: refeita com os esforços finais até n vezes (ou até EI variar menos de 0,1 %)
    voltas_rigidez: int = 1
    momento_por_gama_f3: bool = False   # pilares: ponto da curva em Md/γf3 (True) ou em Md

    def __post_init__(self):
        if self.compr_viga <= 0.0 or self.compr_pilar <= 0.0:
            raise ValueError("NLFG: comprimento máximo das barras tem de ser positivo")
        if min(self.multiplicador_vigas, self.multiplicador_pilares) <= 0.0 or self.fluencia < 0.0:
            raise ValueError("NLFG: multiplicador de rigidez positivo e fluência ≥ 0")
        if self.gama_f3 < 1.0 or self.voltas_rigidez < 1:
            raise ValueError("NLFG: γf3 ≥ 1 e ao menos uma volta de rigidez")


@dataclass(frozen=True)
class SecaoArmada:
    """Seção com a armadura detalhada no trecho da barra. `secao`: `SecaoConcreto` com a origem no centroide do concreto;
    eixos (u, v): nos pilares, os da planta girados de `rotacao` graus; nas vigas, v para cima e u horizontal."""
    secao: object
    tipo: str
    rotacao: float = 0.0
    # ((posição na barra, 0 a 1; seção armada ali), ...) da verificação; vazio = `secao` nas estações padrão
    estacoes: tuple = ()

    def verificacao(self) -> tuple:
        return self.estacoes or tuple((x, self.secao) for x in (ESTACOES_VIGA if self.tipo == VIGA else (0.0, 1.0)))


@dataclass
class ResultadoCombinacao:
    combinacao: str
    # barra → (EIy, EIz), só as com armadura; EIz None nas vigas (a rigidez lateral é a do modelo)
    rigidez: dict[str, tuple[float, float | None]] = field(default_factory=dict)
    esforcos: dict[str, tuple[float, ...]] = field(default_factory=dict)      # barra → 12 esforços locais das pontas
    esforcos_iniciais: dict[str, tuple[float, ...]] = field(default_factory=dict)
    deslocamentos: dict[str, tuple[float, ...]] = field(default_factory=dict)  # nó → 6 GL (÷ γf3)
    aproveitamento: dict[str, float] = field(default_factory=dict)            # barra → maior S/R das duas pontas
    iteracoes: int = 0
    erro: str | None = None

    @property
    def rompidas(self) -> list[str]:
        return [b for b, a in self.aproveitamento.items() if a > 1.0 + 1e-6]


@dataclass
class ResultadoNLFG:
    snapshot: ct.AnalysisSnapshot                 # o pórtico subdividido (as barras dos resultados)
    tipos: dict[str, str]                         # barra → viga | pilar
    ei_bruta: dict[str, tuple[float, float]]      # barra → (EIc,y, EIc,z)
    combinacoes: list[ResultadoCombinacao]
    avisos: list[str]
    elementos: dict[str, tuple[str, str, str]] = field(default_factory=dict)  # barra → (tipo, elemento, lance ou planta)

    @property
    def fora(self) -> list[str]:
        """Barras de viga e de pilar sem verificação em alguma combinação resolvida."""
        feitas = [r.aproveitamento.keys() for r in self.combinacoes if r.erro is None]
        return [b for b in self.tipos if not all(b in f for f in feitas)]

    @property
    def ok(self) -> bool:
        """Todas as barras verificadas em todas as combinações, sem ruptura. Com barra `fora`, False: não se atesta."""
        return (bool(self.combinacoes) and all(r.erro is None and not r.rompidas for r in self.combinacoes)
                and not self.fora)

    def media(self, tipo: str, combinacao: str | None = None) -> float | None:
        """Média de EI/EIc das barras do tipo (nas vigas só a flexão vertical), de uma combinação ou de todas."""
        v = []
        for r in self.combinacoes:
            if combinacao is not None and r.combinacao != combinacao:
                continue
            for b, (ey, ez) in r.rigidez.items():
                if self.tipos.get(b) == tipo:
                    by, bz = self.ei_bruta[b]
                    v += [ey / by] if tipo == VIGA else [ey / by, ez / bz]
        return sum(v) / len(v) if v else None


# --- subdivisão -------------------------------------------------------------------------------------------------------
def tipo_da_barra(b: ct.BarraAnalitica) -> str | None:
    """«pilar», «viga» ou None (elos rígidos, barras de laje e outras, que ficam como estão)."""
    if b.tipo != "portico" or not b.origem:
        return None
    if b.origem[0].motivo == "lance_pilar":
        return PILAR
    return VIGA if any(o.papel == "barra" for o in b.origem) else None


def pontas(snap, b, offsets: dict) -> list[tuple[float, float, float]]:
    """Pontas do trecho deformável da barra; `offsets` = {id: vetor}."""
    saida = []
    for no, off in ((b.no_i, b.offset_i), (b.no_j, b.offset_j)):
        n, v = snap.no(no), offsets[off] if off else (0.0, 0.0, 0.0)
        saida.append((n.x + v[0], n.y + v[1], n.z + v[2]))
    return saida


def subdividir(snap: ct.AnalysisSnapshot, crit: CriteriosNLFG) -> tuple[ct.AnalysisSnapshot, dict[str, str]]:
    """(pórtico com as barras de viga e de pilar divididas em partes iguais até o comprimento máximo, {barra nova: a de
    origem}). Os nós das pontas, as ligações, as liberações e os trechos rígidos são os mesmos; no elástico de 1ª ordem o
    resultado nos nós originais não muda. Com `desaprumo_x`/`desaprumo_y`, todos os nós andam θ·(z − z da base)."""
    nos = {n.id: n for n in snap.nos}
    offsets = {o.id: o.vetor for o in snap.offsets}
    barras, novos, pedacos, dona = [], [], {}, {}
    livre = (False,) * 6
    for b in snap.barras:
        tipo = tipo_da_barra(b)
        dona[b.id] = b.id
        if tipo is None or b.momento_imposto_i or b.momento_imposto_j:
            barras.append(b)
            continue
        pi_, pj = pontas(snap, b, offsets)
        comp = math.dist(pi_, pj)
        n = max(1, math.ceil(comp / (crit.compr_pilar if tipo == PILAR else crit.compr_viga) - 1e-6))
        if n == 1:
            barras.append(b)
            continue
        del dona[b.id]
        no_i = nos[b.no_i]
        ids = [b.no_i]
        for k in range(1, n):
            p = tuple(pi_[q] + k / n * (pj[q] - pi_[q]) for q in range(3))
            novo = ct.NoAnalitico(ct.id_curto("N", "nlfg", b.id, k), *p, (True,) * 6, no_i.corpo, no_i.planta_id,
                                  no_i.ocorrencia, ())
            novos.append(novo)
            ids.append(novo.id)
        ids.append(b.no_j)
        lista = []
        for k in range(n):
            nova = ct.id_curto("B", "nlfg", b.id, k)
            lista.append((k / n, (k + 1) / n, nova))
            dona[nova] = b.id
            prim, ult = k == 0, k == n - 1
            origem = tuple(o if o.intervalo is None else replace(o, intervalo=(
                o.intervalo[0] + k / n * (o.intervalo[1] - o.intervalo[0]),
                o.intervalo[0] + (k + 1) / n * (o.intervalo[1] - o.intervalo[0]))) for o in b.origem)
            barras.append(replace(
                b, id=nova, no_i=ids[k], no_j=ids[k + 1], origem=origem,
                offset_i=b.offset_i if prim else None, offset_j=b.offset_j if ult else None,
                liberacoes_i=b.liberacoes_i if prim else livre, liberacoes_j=b.liberacoes_j if ult else livre,
                mola_i=b.mola_i if prim else None, mola_j=b.mola_j if ult else None,
                fixidez_i=b.fixidez_i if prim else (), fixidez_j=b.fixidez_j if ult else (),
                articulacao_i=b.articulacao_i if prim else (), articulacao_j=b.articulacao_j if ult else ()))
        pedacos[b.id] = (comp, lista)
    todos = tuple(snap.nos) + tuple(novos)
    if crit.desaprumo_x or crit.desaprumo_y:
        z0 = min(n.z for n in todos)
        todos = tuple(replace(n, x=n.x + crit.desaprumo_x * (n.z - z0), y=n.y + crit.desaprumo_y * (n.z - z0))
                      for n in todos)
    return replace(snap, nos=todos, barras=tuple(barras), hash="", **_cargas_nos_pedacos(snap, pedacos)), dona


# --- rigidez pela relação N-M-1/r -------------------------------------------------------------------------------------
def _versores(sec: SecaoArmada, eixos) -> tuple[np.ndarray, np.ndarray]:
    """(a, b) = (v × x, u × x): Mx = ∫σ·v = −M·a e My = ∫σ·u = −M·b (compressão positiva; M o vetor momento que o trecho
    da frente aplica no de trás). No pilar vertical, a = u e b = −v, a passagem do `pilares.contrato`."""
    x = np.array(eixos[0], dtype=float)
    if sec.tipo == PILAR:
        t = math.radians(sec.rotacao)
        u = np.array([math.cos(t), math.sin(t), 0.0])
        if x[2] < 0.0:                    # eixo da barra para baixo: a frente é o trecho de baixo
            x = -x
            v = np.cross(x, u)
            return -np.cross(v, x), -np.cross(u, x)
        v = np.cross(x, u)
        return np.cross(v, x), np.cross(u, x)
    v = np.array(eixos[2], dtype=float)
    v = v if v[2] >= 0.0 else -v
    u = np.cross(v, x)
    return np.cross(v, x), np.cross(u, x)


def _secao_da_rigidez(sec: SecaoArmada, crit: CriteriosNLFG):
    c = replace(sec.secao.concreto, diagrama=DIAGRAMA_SEGUNDA_ORDEM, fluencia=crit.fluencia, pico_1_10_fcd=True)
    return replace(sec.secao, concreto=c)


def curvaturas(secao, n: float, mx: float, my: float) -> tuple[float, float] | None:
    """(φx, φy) do equilíbrio da seção em (N, Mx, My), ou None fora da capacidade ou além dos limites da 17.2.2."""
    from estructo.concreto.secao.equilibrio import equilibrio
    from estructo.concreto.secao.momento_curvatura import _excesso
    r = equilibrio(secao, n, mx, my)
    if not r.convergiu or _excesso(secao, r.plano) > 1e-6:
        return None
    return r.plano.phi_x, r.plano.phi_y


def rigidez_da_barra(sec: SecaoArmada, secao, esforco, eixos, ei_c: tuple[float, float], iyz: bool,
                     crit: CriteriosNLFG, fator: float = 1.0) -> tuple[float, float | None] | None:
    """(EIy, EIz) da barra nos eixos locais (EIz None na viga: a lateral fica a do modelo), com `esforco` = (N tração +, My, Mz) de cálculo no meio dela; None quando o
    equilíbrio não fecha. `secao`: a de `_secao_da_rigidez`. `fator` (D-2744): 1,0197 põe os esforços na curva a 10 kN por
    tf, como o TQS (tensões em tf/m² a 10 kN, esforços em tf de 9,80665 kN); a EI sai na mesma base da EIc do modelo."""
    n, my_l, mz_l = (fator * q for q in (-esforco[0], esforco[1], esforco[2]))
    nulo_abaixo = fator * M_NULO
    a, b = _versores(sec, eixos)
    y, z = np.array(eixos[1], dtype=float), np.array(eixos[2], dtype=float)
    vetor = my_l * y + mz_l * z
    if sec.tipo == VIGA:
        mx = -float(vetor @ a)
        if abs(mx) < nulo_abaixo:
            return ei_c[0], None
        if crit.curva_obliqua:
            c = curvaturas(secao, n, mx, 0.0)
            ei = None if c is None or c[0] * mx <= 0.0 else mx / c[0]
        else:
            ei = _na_reta(secao, n, math.copysign(math.pi / 2.0, mx), 1.0)
        return None if ei is None else (ei * crit.multiplicador_vigas, None)
    g = crit.gama_f3
    if not crit.curva_obliqua:
        # uma direção de cada vez, no sentido do momento da barra
        eix = _na_reta(secao, n, math.copysign(math.pi / 2.0, -float(vetor @ a) or 1.0), g)
        eiy = _na_reta(secao, n, 0.0 if -float(vetor @ b) >= 0.0 else math.pi, g)
        if eix is None or eiy is None:
            return None
        eis = [1.0 / (float(e @ a) ** 2 / eix + float(e @ b) ** 2 / eiy) for e in (y, z)]
        if iyz:                                     # um fator só (abaixo), o menor
            f = min(eis[0] / ei_c[0], eis[1] / ei_c[1])
            eis = [f * ei_c[0], f * ei_c[1]]
    else:
        m = (my_l, mz_l)
        g_m = g if crit.momento_por_gama_f3 else 1.0
        nulo = [abs(q) < nulo_abaixo for q in m]
        if all(nulo):
            return ei_c
        c = curvaturas(secao, n / g, -float(vetor @ a) / g_m, -float(vetor @ b) / g_m)
        if c is None:
            return None
        kappa = -(c[0] * a + c[1] * b)
        k = (float(kappa @ y), float(kappa @ z))
        if iyz:                                     # seção com Iyz: um fator só, para os eixos principais não girarem
            trabalho = (m[0] * k[0] + m[1] * k[1]) * g_m
            if trabalho <= 0.0:
                return None
            f = (m[0] ** 2 / ei_c[0] + m[1] ** 2 / ei_c[1]) / trabalho
            eis = [f * ei_c[0], f * ei_c[1]]
        else:
            if any(not z0 and q * kq <= 0.0 for z0, q, kq in zip(nulo, m, k)):
                return None
            eis = [e if z0 else q / g_m / kq for z0, q, kq, e in zip(nulo, m, k, ei_c)]
    return eis[0] * crit.multiplicador_pilares, eis[1] * crit.multiplicador_pilares


def _na_reta(secao, n: float, beta: float, gama_f3: float) -> float | None:
    from estructo.concreto.secao.elu import ForaDaCurva
    from estructo.concreto.secao.momento_curvatura import SemEquilibrio, rigidez_secante
    try:
        return rigidez_secante(secao, n, beta, gama_f3).ei_sec
    except (SemEquilibrio, ForaDaCurva, ValueError):
        return None


# --- verificação ------------------------------------------------------------------------------------------------------
def _duas_simetrias(secao) -> bool:
    if len(secao.contornos) != 1 or len(secao.contornos[0]) != 4 or secao.furos:
        return False
    pontos = {(round(float(x), 5), round(float(y), 5), 0.0) for x, y in secao.contornos[0]}
    pontos |= {(round(b.x, 5), round(b.y, 5), b.bitola_mm) for b in secao.barras}
    return all((-x + 0.0, y, f) in pontos and (x, -y + 0.0, f) in pontos for x, y, f in pontos)


def _aproveitamento(secao, tipo: str, n: float, mx: float, my: float, crit: CriteriosNLFG, memo: dict) -> float:
    """S/R da seção em (N, Mx, My) com N constante (17.2) e, nos pilares, também o da envoltória do M1d,mín
    (11.3.3.4.3), guardado em `memo` por seção e N arredondado para cima ao kN (as barras do lance têm quase o mesmo N)."""
    from estructo.concreto.secao.elu import ForaDaCurva, aproveitamento_n_constante
    from estructo.pilares.esbeltez import envoltoria_minima, momento_minimo

    def de(n, pontos):
        try:
            return max(aproveitamento_n_constante(secao, n, x, y) for x, y in pontos)
        except (ForaDaCurva, ValueError):
            return math.inf

    # as duas barras que chegam ao mesmo nó dão o mesmo ponto
    chave = (id(secao), round(n, 3), round(mx, 3), round(my, 3))
    if chave not in memo:
        memo[chave] = de(n, [(mx, my)])
    pior = memo[chave]
    if tipo == PILAR and crit.momento_minimo and n > 0.0:
        nd = float(math.ceil(n))
        chave = (id(secao), nd)
        if chave not in memo:
            e = secao.extremos()
            bx, hy = (float(e[:, k].max() - e[:, k].min()) for k in (0, 1))
            pontos = envoltoria_minima(momento_minimo(nd, hy), momento_minimo(nd, bx), 16)
            # seção com dois eixos de simetria: um quadrante basta
            memo[chave] = de(nd, pontos[:5] if _duas_simetrias(secao) else pontos)
        pior = max(pior, memo[chave])
    return pior


# --- análise ----------------------------------------------------------------------------------------------------------
def _com_rigidez(snap, rigidez: dict, ei_1: dict) -> ct.AnalysisSnapshot:
    """As barras de `rigidez` com os fatores de Iy e Iz trocados em todos os conjuntos (área, torção e, nas vigas, a
    lateral do conjunto)."""
    barras = []
    for b in snap.barras:
        if b.id in rigidez:
            (ey, ez), (by, bz) = rigidez[b.id], ei_1[b.id]
            fy, fz = ey / by, None if ez is None else ez / bz
            if fz is not None and math.isclose(fy, fz, rel_tol=1e-9):
                fz = fy                             # a seção com Iyz exige o mesmo fator, dígito a dígito (`_giravel`)
            b = replace(b, inercia_faixas=None, modificadores=tuple(
                (c, (f[0], fy, f[2] if fz is None else fz, f[3])) for c, f in b.modificadores))
        barras.append(b)
    return replace(snap, barras=tuple(barras), hash="")


def _somar(partes) -> dict:
    saida: dict = {}
    for f, d in partes:
        for k, v in d.items():
            w = f * np.asarray(v, dtype=float)
            saida[k] = w if k not in saida else saida[k] + w
    return saida


def _normais(esf: dict) -> dict[str, float]:
    return {b: float(-e[0] + e[6]) / 2.0 for b, e in esf.items()}


def _meio(e) -> tuple[float, float, float]:
    """(N, My, Mz) no meio da barra, média das pontas: S = −F na ponta i e S = +F na j (ação da frente na de trás)."""
    return float(-e[0] + e[6]) / 2.0, float(-e[4] + e[10]) / 2.0, float(-e[5] + e[11]) / 2.0


def _rotulo(snap, b) -> str:
    i, j = snap.no(b.no_i), snap.no(b.no_j)
    return f"{tipo_da_barra(b)} em ({(i.x + j.x) / 2:.2f}; {(i.y + j.y) / 2:.2f}; {(i.z + j.z) / 2:.2f})"


def _vezes(v, f: float):
    return None if v is None else tuple(f * x for x in v)


def _mesclar(snap: ct.AnalysisSnapshot, comb) -> ct.AnalysisSnapshot:
    """O snapshot com um caso só por conjunto de rigidez, com as cargas da combinação já fatoradas. Com a rigidez e o N da
    combinação fixos, a soma das cargas dá a soma das respostas, e são duas ou três soluções em vez de uma por caso. O
    hiperestático de protensão fica à parte (rigidez axial própria, D-2023)."""
    de = {c.id: c for c in snap.casos}
    fator, novo, casos = {}, {}, {}
    for caso, f in comb.parcelas:
        c = de[caso]
        prot = caso in vt.CASOS_SEM_MULAXI                   # o `vtn.resolver_casos` o acha pelo nome
        ident = caso if prot else f"NLFG|{c.conjunto_id}"
        fator[caso], novo[caso] = fator.get(caso, 0.0) + f, ident
        casos.setdefault(ident, replace(c, id=ident, descricao=comb.nome, tipo=c.tipo if prot else "", psi=None))

    def com(cargas, *vetores, escalares=()):
        return tuple(replace(c, caso=novo[c.caso], **{v: _vezes(getattr(c, v), fator[c.caso]) for v in vetores},
                             **{e: getattr(c, e) * fator[c.caso] for e in escalares}) for c in cargas if c.caso in fator)

    return replace(snap, casos=tuple(casos.values()), cargas=com(snap.cargas, "q"), hash="",
                   cargas_concentradas=com(snap.cargas_concentradas, "forca", "momento"),
                   cargas_nodais=com(snap.cargas_nodais, "forca", "momento"),
                   cargas_de_superficie=com(snap.cargas_de_superficie, "pressao", "q"),
                   engastamentos=com(snap.engastamentos, "momento", "momento_j"),
                   deformacoes_impostas=com(snap.deformacoes_impostas, "curvatura", escalares=("eps",)))


def _resolver(mesclado: ct.AnalysisSnapshot, crit: CriteriosNLFG, normais: dict, f_kg: float) -> tuple[dict, dict, int, list]:
    """Deslocamentos, esforços, iterações e resultados por conjunto da combinação com K + KG(N·f_kg), N atualizado até a posição de equilíbrio."""
    antes = None
    for it in range(1, MAX_ITERACOES + 1):
        kg = {b: n * f_kg for b, n in normais.items()} if crit.nlg else None
        try:
            rs = list(vt.resolver_casos(mesclado, lambda s, c, kg=kg: ss.resolver_snapshot(s, c, normais=kg)).values())
        except nu.Mecanismo as erro:
            raise Instavel(f"sem posição de equilíbrio ({erro})") from erro
        desl = _somar((1.0, r.deslocamentos) for r in rs)
        esf = _somar((1.0, r.esforcos) for r in rs)
        if not crit.nlg:
            return desl, esf, it, rs
        u = np.array([v[:3] for v in desl.values()])
        if antes is not None and np.max(np.abs(u - antes)) <= 1e-4 * max(np.max(np.abs(u)), 1e-9):
            return desl, esf, it, rs
        antes, normais = u, _normais(esf)
    raise Instavel(f"os deslocamentos não param em {MAX_ITERACOES} iterações")


@dataclass
class _Preparo:
    """O que todas as combinações usam, calculado uma vez; vai em pickle para os processos de trabalho."""
    crit: CriteriosNLFG
    snap: ct.AnalysisSnapshot                     # o subdividido
    final: ct.AnalysisSnapshot                    # o da 2ª ordem (sem o enrijecimento da transição)
    armadas: dict                                 # barra → (SecaoArmada, seção da rigidez)
    ei_1: dict
    iyz: dict
    eixos: dict
    elasticos: dict                               # caso → esforços do pórtico linear
    f_kg: float
    fator_tf: float                               # `desaprumo.fator_modulo_tf_tqs`: 1,0197 como o TQS, 1 sem ele
    memo: dict = field(default_factory=dict)


def analisar(snap: ct.AnalysisSnapshot, combinacoes, secao_de: Callable[[ct.AnalysisSnapshot, ct.BarraAnalitica, str], object],
             crit: CriteriosNLFG = CriteriosNLFG(), andamento=None,
             elastico: ct.AnalysisSnapshot | None = None, processos: int = 1,
             cancelar: Callable[[], bool] | None = None) -> ResultadoNLFG:
    """A análise do cabeçalho para cada combinação de ELU. `secao_de(snapshot subdividido, barra, id da barra original)`
    devolve a `SecaoArmada` da barra ou None (sem armadura detalhada).

    `elastico`: o pórtico sem o enrijecimento das vigas de transição, quando `snap` é o enrijecido. O enrijecido dá só os
    esforços iniciais: na 2ª ordem as vigas que ficam sem EI pela armadura voltam à rigidez delas, e o hiperestático de
    protensão é o do elástico também no começo (D-1848).

    `processos` > 1: as combinações, que não dependem umas das outras, em processos de trabalho (resultado idêntico).
    `cancelar()` verdadeiro: `Cancelado`, sem esperar as combinações que faltam."""
    snap2, dona = subdividir(snap, crit)
    tipos = {b.id: t for b in snap2.barras if (t := tipo_da_barra(b)) is not None}
    secoes = {s.id: s for s in snap2.secoes}
    mats = {m.id: m for m in snap2.materiais}
    armadas, ei_1, iyz, sem = {}, {}, {}, {VIGA: 0, PILAR: 0}
    for b in snap2.barras:
        t = tipos.get(b.id)
        if t is None:
            continue
        s, m = secoes[b.secao_id], mats[b.material_id]
        e = ss.modulos(m.fck)[0] * m.fator_e
        ei_1[b.id] = (e * s.iy, e * s.iz)
        iyz[b.id] = ss._com_iyz(s)
        if not (crit.nlf_vigas if t == VIGA else crit.nlf_pilares):
            continue
        a = secao_de(snap2, b, dona[b.id])
        if a is None:
            sem[t] += 1
        else:
            armadas[b.id] = (a, _secao_da_rigidez(a, crit))
    avisos = [f"NLFG-SEM-ARMADURA: {n} barra(s) de {t} sem seção ou armadura detalhada: ficam com a rigidez inicial e "
              "fora da verificação" for t, n in sem.items() if n]
    # matriz geométrica consistente sempre: a corda perderia parte do efeito dentro de cada pedaço
    snap2 = replace(snap2, parametros=tuple(x for x in snap2.parametros if x.chave != "p_delta_matriz_consistente")
                    + (ct.Parametro("p_delta_matriz_consistente", 1.0, "NLFG"),))
    fator_tf = dp.fator_modulo_tf_tqs(snap2)
    f_kg = fator_tf / crit.gama_f3                               # D-1961 e D-2600, como o P-Δ
    linear = cm.resolver_casos(snap2)
    final = snap2
    if elastico is not None:
        mods = {b.id: b.modificadores for b in elastico.barras}
        final = replace(snap2, hash="", barras=tuple(
            replace(b, modificadores=mods[dona[b.id]]) if tipos.get(b.id) == VIGA else b for b in snap2.barras))
        sem_mulaxi = [c.id for c in snap2.casos if c.id in vt.CASOS_SEM_MULAXI]
        if sem_mulaxi:
            linear.update(vt.resolver_casos(final, ss.resolver_snapshot, sem_mulaxi))
    p = _Preparo(crit, snap2, final, armadas, ei_1, iyz, next(iter(linear.values())).eixos,
                 {c: r.esforcos for c, r in linear.items()}, f_kg, fator_tf)
    del linear
    saida: list[ResultadoCombinacao] = []
    for r, novos in _combinacoes(p, list(combinacoes), processos, andamento, cancelar or (lambda: False)):
        saida.append(r)
        avisos += novos
    return ResultadoNLFG(snap2, tipos, ei_1, saida, avisos, _elementos(snap, tipos, dona))


def _elementos(snap, tipos: dict, dona: dict) -> dict[str, tuple[str, str, str]]:
    """{barra: (tipo, id do elemento, lance do pilar ou planta da viga)}, pelo pórtico antes da subdivisão."""
    lances = {b.id: chave for chave, bs in cm._barras_de_pilar(snap).items() for b in bs}
    originais = {b.id: b for b in snap.barras}
    saida = {}
    for bid, t in tipos.items():
        b = originais[dona[bid]]
        el, local = lances[b.id] if t == PILAR else (b.origem[0].elemento_id, snap.no(b.no_j).planta_id)
        saida[bid] = (t, el, local)
    return saida


def _combinacoes(p: _Preparo, combinacoes: list, processos: int, andamento, cancelar) -> list:
    """[(resultado, avisos)] na ordem das combinações."""
    total = len(combinacoes)

    def passo(n: int) -> None:
        if cancelar():
            raise Cancelado
        if andamento is not None:
            andamento(n, total)

    passo(0)
    if min(processos, total) <= 1:
        saida = []
        for k, c in enumerate(combinacoes):
            saida.append(_uma_combinacao(p, c))
            passo(k + 1)
        return saida
    import pickle
    import tempfile
    from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
    from pathlib import Path
    from estructo import processos_trabalho as pt
    pt.limitar_fios_de_algebra()
    # o preparo vai uma vez para um arquivo, não uma vez por processo pela linha de quem chama (GD.10b)
    with tempfile.TemporaryDirectory(prefix="estructo-nlfg-", ignore_cleanup_errors=True) as pasta:
        arquivo = Path(pasta) / "preparo.pkl"
        with open(arquivo, "wb") as f:
            pickle.dump(p, f, protocol=pickle.HIGHEST_PROTOCOL)
        ex = ProcessPoolExecutor(min(processos, total), initializer=_iniciar_processo, initargs=(str(arquivo),))
        try:
            futuros = [ex.submit(_no_processo, c) for c in combinacoes]
            faltam = set(futuros)
            while faltam:
                feitos, faltam = wait(faltam, timeout=0.5, return_when=FIRST_COMPLETED)
                for f in feitos:
                    f.result()                    # a exceção de uma combinação para todas
                passo(total - len(faltam))
            return [f.result() for f in futuros]
        finally:
            ex.shutdown(wait=True, cancel_futures=True)


_PREPARO: _Preparo | None = None


def _iniciar_processo(arquivo: str) -> None:
    global _PREPARO
    import pickle
    from estructo.processos_trabalho import preparar_processo_de_trabalho
    preparar_processo_de_trabalho()
    with open(arquivo, "rb") as f:
        _PREPARO = pickle.load(f)


def _no_processo(comb):
    return _uma_combinacao(_PREPARO, comb)


def _uma_combinacao(p: _Preparo, comb) -> tuple[ResultadoCombinacao, list[str]]:
    crit, snap2, armadas, ei_1, eixos = p.crit, p.snap, p.armadas, p.ei_1, p.eixos
    r, avisos = ResultadoCombinacao(comb.nome), []
    barra_de = {b.id: b for b in snap2.barras}
    esf = _somar((f, p.elasticos[c]) for c, f in comb.parcelas)
    r.esforcos_iniciais = {b: tuple(map(float, v)) for b, v in esf.items()}
    falhas: list[str] = []
    mesclado = _mesclar(p.final, comb)
    try:
        for _volta in range(crit.voltas_rigidez):
            nova, falhas = {}, []
            for bid, (a, sr) in armadas.items():
                ei = rigidez_da_barra(a, sr, _meio(esf[bid]), eixos[bid], ei_1[bid], p.iyz[bid], crit, p.fator_tf)
                if ei is None:
                    falhas.append(bid)
                else:
                    nova[bid] = ei
            if r.rigidez and nova.keys() == r.rigidez.keys() and all(
                    abs(u / v - 1.0) < 1e-3 for b in nova for u, v in zip(nova[b], r.rigidez[b]) if u is not None):
                break
            if _volta and _volta == crit.voltas_rigidez - 1:
                avisos.append(f"NLFG-VOLTAS: {comb.nome}: a rigidez não parou em {crit.voltas_rigidez} voltas (perto "
                              "do limite de estabilidade ou poucas voltas); esforços da última volta")
            r.rigidez = nova
            resolvido = _com_rigidez(mesclado, nova, ei_1)
            desl, esf, r.iteracoes, rs = _resolver(resolvido, crit, _normais(esf), p.f_kg)
    except Instavel as erro:
        r.erro = f"NLFG-INSTAVEL: {comb.nome}: {erro}"
        return r, avisos + [r.erro]
    if falhas:
        avisos.append(f"NLFG-RIGIDEZ-INICIAL: {comb.nome}: {len(falhas)} barra(s) sem equilíbrio na relação N-M-1/r "
                      "ficaram com a rigidez do pórtico: " + ", ".join(_rotulo(snap2, barra_de[b]) for b in falhas[:6])
                      + (" e outras" if len(falhas) > 6 else ""))
    r.esforcos = {b: tuple(map(float, v)) for b, v in esf.items()}
    g = (crit.gama_f3 if crit.nlg else 1.0) / p.fator_tf          # os deslocamentos com o módulo a 10 kN por tf
    r.deslocamentos = {n: tuple(float(x) / g for x in v) for n, v in desl.items()}
    if crit.verificar:
        for bid, (a, _sr) in armadas.items():
            va, vb = _versores(a, eixos[bid])
            y, z = np.array(eixos[bid][1]), np.array(eixos[bid][2])
            e, pior = esf[bid], 0.0
            for x, secao in a.verificacao():
                if x <= 0.0:
                    s = -e[:6]
                elif x >= 1.0:
                    s = e[6:]
                else:
                    est = cm.Estacao(bid, x * cm._comprimento(resolvido, barra_de[bid]), "dir")
                    s = sum(np.asarray(cm.esforcos_na_estacao(resolvido, q, est)) for q in rs)
                vet = s[4] * y + s[5] * z
                mx, my = -float(vet @ va), -float(vet @ vb)
                pior = max(pior, _aproveitamento(secao, a.tipo, -float(s[0]), mx, 0.0 if a.tipo == VIGA else my,
                                                 crit, p.memo))
            r.aproveitamento[bid] = pior
    return r, avisos


__all__ = ["Cancelado", "CriteriosNLFG", "Instavel", "PILAR", "ResultadoCombinacao", "ResultadoNLFG", "SecaoArmada", "VIGA",
           "analisar", "curvaturas", "pontas", "rigidez_da_barra", "subdividir", "tipo_da_barra"]
