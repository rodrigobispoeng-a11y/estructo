"""RS.2: as posições de armadura do reservatório, parede por parede, das barras do dimensionamento. Sem Qt.

Pedido do Eng. Rodrigo (23/12/2026): «Adote o mesmo estilo de detalhamento» do programa de referência, «até obtermos o
mesmo resultado». As formas e os comprimentos foram conferidos, barra a barra, com o desenho-exemplo dele e com cinco
reservatórios rodados nele (D-2686). Cada
parede tem a sua folha e a sua numeração:

- viga-parede: camadas de 2 barras a cada 5 cm no topo e na base, de face a face, com ganchos de 90°;
- horizontais: as da face externa com ganchos dentro da malha das verticais; as internas dobradas sobre a face externa da
  parede do canto, com dobra de ℓb da vertical;
- mísula do fundo: a diagonal de face a face, com pontas retas de 30ø, da maior armadura do fundo na direção dela;
- laço da ligação com o fundo: abraça a parede e o fundo, 3/4 do traspasse além da mísula;
- verticais: do traspasse dos arranques ao topo, com gancho de face a face;
- arranques da face externa: ℓb + 2c além da mísula (traspasse de ℓb com as verticais);
- cantos: 4 verticais em cada encontro de paredes, com os arranques delas;
- mísulas verticais: a diagonal de cada canto de célula. Contadas na parede paralela a x, para não entrar duas vezes.

Mísulas: a maior das armaduras das duas peças que ligam. ℓb de má aderência (NBR 6118:2023, 9.3.1 e 9.4.2.4), sem reduzir
pelo As efetivo. Medidas em cm inteiro, arredondadas para cima.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.concreto import ancoragem as anc
from estructo.piscinas import analise as an
from estructo.piscinas import dimensionamento as dp
from estructo.piscinas.armacao import (
    ACO,
    ArmacaoPiscina,
    PosicaoPiscina,
    Trecho,
    _caixa,
    cm,
)
from estructo.piscinas.viga_parede import PASSO_CAMADAS

TOL = 1e-6
S_MAX_HORIZONTAL = 0.20        # m, NBR 6118:2023, 20.1


@dataclass
class Encontro:
    """Parede transversal que chega na parede detalhada."""
    nome: str
    s: float                 # m, eixo dela medido da face externa da ponta inicial
    espessura: float
    acima: bool              # há célula do lado +n (y maior, na parede paralela a x)
    abaixo: bool

    @property
    def faces(self) -> tuple[float, float]:
        return self.s - self.espessura / 2, self.s + self.espessura / 2


@dataclass
class GeometriaParede:
    nome: str
    paralela_a_x: bool
    contorno: bool           # água de um lado só
    L: float                 # m, de face externa a face externa
    t: float
    H: float                 # m, da face inferior do fundo ao topo da parede
    fundo: float             # m, espessuras
    tampa: float
    teto: float              # m, da face inferior do fundo à face inferior da tampa (ou ao topo, sem tampa)
    misula: float
    encontros: list[Encontro] = field(default_factory=list)
    lado_agua: float = 1.0   # +1: a água fica do lado +n da parede do contorno

    @property
    def vaos(self) -> list[tuple[float, float]]:
        """Trechos livres (m) entre as paredes transversais."""
        f = [e.faces for e in self.encontros]
        return [(a[1], b[0]) for a, b in zip(f, f[1:]) if b[0] - a[1] > TOL]

    def cantos(self, e: Encontro) -> list[tuple[int, int]]:
        """Os cantos de célula em volta do encontro: (sentido ao longo da parede, sentido da transversal), ±1."""
        esq, dir_ = e.s - e.espessura / 2 > TOL, e.s + e.espessura / 2 < self.L - TOL
        return [(u, v) for v, ha in ((1, e.acima), (-1, e.abaixo)) if ha for u, tem in ((-1, esq), (1, dir_)) if tem]


@dataclass
class BarrasParede:
    """As barras do dimensionamento que a parede usa. `externa` e `interna`: as duas faces (na divisória, «−» e «+»)."""
    h_externa: dp.Barra
    h_interna: dp.Barra
    v_externa: dp.Barra
    v_interna: dp.Barra
    fundo: dp.Barra                   # a maior das duas faces do fundo, na direção transversal à parede
    viga: float                       # mm
    camadas_base: int
    camadas_topo: int
    canto: dp.Barra | None = None     # maior horizontal das paredes transversais; None = só a desta


@dataclass
class PosicaoParede:
    nome: str
    papel: str                        # ver PAPEIS
    diametro: float                   # mm
    pernas: tuple[int, ...]           # cm, na ordem do croqui
    grupos: int                       # «3x2»: 3 grupos de 2 barras
    por_grupo: int
    espacamento: float                # m
    face: str = ""                    # "externa", "interna" ou "" (as duas)
    quantidade_total: int | None = None    # quando os grupos não são iguais (viga-parede, mísulas verticais)

    @property
    def quantidade(self) -> int:
        return self.quantidade_total if self.quantidade_total is not None else self.grupos * self.por_grupo

    @property
    def comprimento(self) -> int:
        return sum(self.pernas)


PAPEIS = ("viga", "horizontal", "misula_fundo", "laco", "vertical", "arranque", "canto", "arranque_canto",
          "misula_vertical")


@dataclass
class ArmacaoParede:
    geometria: GeometriaParede
    posicoes: list[PosicaoParede]
    cobrimento: float
    fck: float
    aco: str
    barras: BarrasParede
    avisos: list[str] = field(default_factory=list)

    def de(self, papel: str, face: str = "") -> PosicaoParede | None:
        return next((p for p in self.posicoes if p.papel == papel and p.face in ("", face or p.face)), None)


def geometria(e: an.EntradaPiscina, p: an.ParedeCalc) -> GeometriaParede:
    """A parede `p` do reservatório, medida da face externa da ponta de menor coordenada."""
    a, b = sorted((p.p0, p.p1))
    em_x = abs(a[1] - b[1]) < TOL
    i, j = (0, 1) if em_x else (1, 0)
    fixo = a[j]
    lj = min(e.lajes, key=lambda q: abs(q.z_media - p.z_base))
    ini, fim = a[i], b[i]
    encontros = []
    for w in e.paredes:
        (wa, wb) = sorted((w.p0, w.p1))
        if w is p or abs(wa[i] - wb[i]) > TOL:             # só as transversais
            continue
        lo, hi = min(wa[j], wb[j]), max(wa[j], wb[j])
        if not (lo - 1e-3 <= fixo <= hi + 1e-3 and ini - 1e-3 <= wa[i] <= fim + 1e-3):
            continue
        # no y de uma parede paralela a y, «acima» é x menor (o lado +n, à esquerda do sentido crescente)
        maior, menor = hi > fixo + 1e-3, lo < fixo - 1e-3
        encontros.append((wa[i], w, maior if em_x else menor, menor if em_x else maior))
    encontros.sort(key=lambda q: q[0])
    e0 = encontros[0][1].espessura / 2 if encontros and abs(encontros[0][0] - ini) < 1e-3 else 0.0
    e1 = encontros[-1][1].espessura / 2 if encontros and abs(encontros[-1][0] - fim) < 1e-3 else 0.0
    off = p.espessura / 2 + an.AFASTAMENTO_LADO
    lados = []
    for sg in (1.0, -1.0):
        tem = False
        for f in (0.1, 0.25, 0.4, 0.6, 0.75, 0.9):
            u, v = ini + f * (fim - ini), fixo + (sg if em_x else -sg) * off
            tem = tem or any(an.dentro((u, v) if em_x else (v, u), r) for r in e.regioes_agua)
        lados.append(tem)
    base = lj.z_fundo
    t = e.tampas[0] if e.tampas else None
    return GeometriaParede(
        p.nome, em_x, lados[0] != lados[1], fim - ini + e0 + e1, p.espessura, p.z_topo - base, lj.espessura,
        t.espessura if t else 0.0, (t.z_fundo if t else p.z_topo) - base, e.misula,
        [Encontro(w.nome, s - ini + e0, w.espessura, ac, ab) for s, w, ac, ab in encontros], 1.0 if lados[0] else -1.0)


def _n(vao: float, s: float) -> int:
    """Barras num trecho livre: uma por espaçamento, sem contar a do canto (que é a vertical do encontro)."""
    return max(1, math.ceil(vao / s - 1e-6))


def _maior(*barras) -> dp.Barra:
    return max((b for b in barras if b is not None), key=lambda b: (b.area, b.diametro))


def _aco(aco: str, phi: float) -> str:
    """ø5 é CA-60 (NBR 7480, Tabela B.1): ancoragem com o η1 dele."""
    return "CA-60" if phi < 6.0 else aco


def armar_parede(g: GeometriaParede, b: BarrasParede, c: float, fck: float, aco: str = "CA-50", gama_c: float = 1.4,
                 gama_s: float = 1.15) -> ArmacaoParede:
    """As posições da parede com o cobrimento `c` (m)."""
    def lb(phi: float) -> float:
        return anc.lb(fck, phi, _aco(aco, phi), False, gama_c, gama_s) / 1000.0

    def lb_cm(phi: float) -> int:
        return round(lb(phi) * 100.0)

    pos: list[PosicaoParede] = []

    def nova(papel, phi, pernas, grupos, n, s, face="", total=None):
        pos.append(PosicaoParede(f"N{len(pos) + 1}", papel, phi, tuple(int(x) for x in pernas), grupos, n, s, face, total))

    reta = round((g.L - 2 * c) * 100)
    dobra = cm(g.t - 2 * c)
    # viga-parede
    gancho = max(dobra, math.floor(1.25 * b.viga + 1e-9) + 1)
    nova("viga", b.viga, (gancho, reta, gancho), b.camadas_base, 2, PASSO_CAMADAS,
         total=2 * (b.camadas_base + b.camadas_topo))
    # horizontais: entre as camadas da viga-parede de cima e de baixo, a primeira a um espaçamento delas
    faixa = g.H - 2 * c - (b.camadas_base + b.camadas_topo - 2) * PASSO_CAMADAS - b.viga / 1000.0
    pv = max(b.v_externa.diametro, b.v_interna.diametro) / 1000.0

    def linhas(s: float) -> int:
        n = max(1, math.floor((faixa - 2 * s) / s + 1e-6) + 1)
        # o que sobra embaixo da camada de cima da viga-parede não passa do espaçamento máximo (D-2686)
        while faixa - n * s > S_MAX_HORIZONTAL + 1e-6:
            n += 1
        return n

    curto = max(cm(g.t - 2 * c - 2 * pv), 5)
    h_ext, h_int = b.h_externa, b.h_interna
    longo = lb_cm(max(b.v_externa.diametro, b.v_interna.diametro))
    if g.contorno:
        nova("horizontal", h_ext.diametro, (curto, reta, curto), 1, linhas(h_ext.espacamento), h_ext.espacamento, "externa")
        nova("horizontal", h_int.diametro, (longo, reta, longo), 1, linhas(h_int.espacamento), h_int.espacamento,
             "interna")
    elif str(h_ext) == str(h_int):
        nova("horizontal", h_int.diametro, (longo, reta, longo), 2, linhas(h_int.espacamento), h_int.espacamento)
    else:
        nova("horizontal", h_ext.diametro, (longo, reta, longo), 1, linhas(h_ext.espacamento), h_ext.espacamento,
             "externa")
        nova("horizontal", h_int.diametro, (longo, reta, longo), 1, linhas(h_int.espacamento), h_int.espacamento,
             "interna")
    # verticais e ligação com o fundo
    lados = 1 if g.contorno else 2
    v_lig = _maior(b.v_interna, b.v_externa)
    livre = [y - x for x, y in g.vaos]

    def ao_longo(s: float) -> int:
        return sum(_n(v, s) for v in livre)

    if g.misula > 0:
        ponta = cm(30 * b.fundo.diametro / 1000.0)
        nova("misula_fundo", b.fundo.diametro, (ponta, _diagonal(g.t, g.fundo, g.misula, c), ponta), lados,
             ao_longo(b.fundo.espacamento), b.fundo.espacamento)
    l0 = {b_.diametro: lb_cm(b_.diametro) / 100.0 + 2 * c for b_ in (b.v_externa, b.v_interna, v_lig)}
    curta = cm(g.fundo + g.misula + 0.75 * l0[v_lig.diametro] - c)
    curta_h = cm(g.t + g.misula + 0.75 * l0[v_lig.diametro] - c)
    folga = math.floor(v_lig.diametro / 10.0 + 1e-9)        # o laço passa por fora da barra da outra peça
    lt, lf = dobra + folga, cm(g.fundo - 2 * c) + folga
    nova("laco", v_lig.diametro, (lt, curta, lt, lf, curta_h, lf), lados, ao_longo(v_lig.espacamento), v_lig.espacamento)
    arr = {d: g.fundo + g.misula + v for d, v in l0.items()}

    def vertical(bar) -> tuple[int, int]:
        z0 = arr[bar.diametro] - lb_cm(bar.diametro) / 100.0
        return round(round((g.H - c - z0) * 100.0, 6)), dobra

    if str(b.v_externa) == str(b.v_interna):
        nova("vertical", b.v_interna.diametro, vertical(b.v_interna), 2, ao_longo(b.v_interna.espacamento),
             b.v_interna.espacamento)
    else:
        nova("vertical", b.v_externa.diametro, vertical(b.v_externa), 1, ao_longo(b.v_externa.espacamento),
             b.v_externa.espacamento, "externa")
        nova("vertical", b.v_interna.diametro, vertical(b.v_interna), 1, ao_longo(b.v_interna.espacamento),
             b.v_interna.espacamento, "interna")
    if g.contorno:
        nova("arranque", b.v_externa.diametro, (cm(arr[b.v_externa.diametro] - c), dobra), 1,
             ao_longo(b.v_externa.espacamento), b.v_externa.espacamento)
    if g.paralela_a_x:                            # os encontros são contados na parede paralela a x
        vc = _maior(b.v_externa, b.v_interna)
        n = len(g.encontros)
        nova("canto", vc.diametro, vertical(vc)[:1], n, 4, 0.10)
        nova("arranque_canto", vc.diametro, (cm(arr[vc.diametro] - 2 * c),), n, 4, 0.10)
        cantos = sum(len(g.cantos(e)) for e in g.encontros)
        if g.misula > 0 and cantos:
            hc = _maior(h_ext, h_int, b.canto)
            ponta = cm(30 * hc.diametro / 1000.0)
            nova("misula_vertical", hc.diametro, (ponta, _diagonal(g.t, _transversal(g), g.misula, c), ponta),
                 cantos, _n(g.teto - g.fundo, hc.espacamento), hc.espacamento)
    avisos = [f"{g.nome} {p.nome}: C = {p.comprimento} cm passa da barra comercial de 12 m; prever emenda."
              for p in pos if p.comprimento > 1200]
    return ArmacaoParede(g, pos, c, fck, aco, b, avisos)


def _transversal(g: GeometriaParede) -> float:
    return max((e.espessura for e in g.encontros), default=g.t)


def cateto(t1: float, t2: float, misula: float, c: float) -> float:
    """Cateto (m) da diagonal da mísula: a reta paralela à face dela, a c para dentro, cortada pelas faces externas das duas
    peças menos o cobrimento. Do canto externo, a face é x + y = t1 + t2 + mísula."""
    return t1 + t2 + misula - math.sqrt(2) * c - 2 * c


def _diagonal(t1: float, t2: float, misula: float, c: float) -> int:
    return cm(math.sqrt(2) * cateto(t1, t2, misula, c))


def _barra(calc, superficie: str, direcao: str, *rotulos) -> dp.Barra | None:
    for a in calc.dimensionamento.armaduras:
        if (a.superficie, a.direcao) == (superficie, direcao) and a.rotulo in rotulos:
            return a.barra
    return None


def barras_da_parede(calc, p: an.ParedeCalc, g: GeometriaParede) -> BarrasParede:
    """As barras de cada face, do dimensionamento. ValueError quando falta alguma (parede que não dimensionou)."""
    ext, inte = (("externa",), ("interna",)) if g.contorno else (("−",), ("+",))
    lj = min(calc.entrada.lajes, key=lambda q: abs(q.z_media - p.z_base))
    v = next(x for x in calc.dimensionamento.vigas_parede if x.superficie == p.nome)
    canto = [_barra(calc, e.nome, "a", *r) for e in g.encontros for r in (("externa", "−"), ("interna", "+"))]
    fundo = [_barra(calc, lj.nome, "b" if g.paralela_a_x else "a", r) for r in ("superior", "inferior")]
    b = BarrasParede(_barra(calc, p.nome, "a", *ext), _barra(calc, p.nome, "a", *inte), _barra(calc, p.nome, "b", *ext),
                     _barra(calc, p.nome, "b", *inte), _maior(*fundo) if all(fundo) else None, v.diametro, v.camadas_base, v.camadas_topo, _maior(*canto) if any(canto) else None)
    if None in (b.h_externa, b.h_interna, b.v_externa, b.v_interna, b.fundo):
        raise ValueError(f"{p.nome}: parede com face sem barra no dimensionamento")
    return b


def armar_paredes(calc, crit: dp.CriteriosDimensionamento | None = None) -> list[ArmacaoParede]:
    """Todas as paredes do reservatório calculado, na ordem dos nomes lançados. Cobrimento: o maior das duas faces."""
    crit = crit or calc.criterios or dp.CriteriosDimensionamento()
    c = crit.cobrimento if calc.entrada.elevada else max(crit.cobrimento, crit.cobrimento_solo)
    aco = ACO.get(round(crit.fyk, 0), "CA-50")
    out = []
    for p in calc.entrada.paredes:
        g = geometria(calc.entrada, p)
        out.append(armar_parede(g, barras_da_parede(calc, p, g), c, calc.entrada.fck, aco, crit.gama_c, crit.gama_s))
    return out


# ------------------------------------------------------------------------------------------------- fundo e tampa

DOBRA_MINIMA = 0.05            # m: a tampa fina não dobra (o gancho não caberia entre as malhas)
AFASTA_REFORCO = 0.05          # m: da borda da abertura à 1.ª barra de reforço, e entre elas
PHI_DIAGONAL = PHI_REFORCO = 10.0            # mm


@dataclass
class ReforcoAbertura:
    """Barras de uma posição em volta de uma abertura, numa face da tampa: as linhas em planta (m)."""
    posicao: str
    face: str                            # "inferior" ou "superior"
    direcao: str                         # "a" (paralela a x), "b" (paralela a y) ou "diagonal"
    abertura: tuple                      # (x, y, lx, ly)
    linhas: list


@dataclass
class ArmacaoLaje:
    """O fundo ou a tampa, detalhado como laje, com a numeração dela."""
    laje: object                         # `an.LajeCalc` ou `an.TampaCalc`
    armacao: ArmacaoPiscina
    reforcos: list[ReforcoAbertura] = field(default_factory=list)


def _linhas_da_malha(ent, laje, direcao: str, c: float) -> dict[tuple[float, float], list[tuple[float, float]]]:
    """{(início, fim) da barra: faixas em que ela se repete} (m), na direção «a» (x) ou «b» (y). As faixas vão de face a
    face das paredes paralelas às barras (sobre elas ficam as barras da viga-parede); a barra que chega a uma abertura
    para a `c` da borda e continua do outro lado (D-2687)."""
    i = 0 if direcao == "a" else 1
    caixa = _caixa(laje.contorno)
    ini, fim = caixa[i] + c, caixa[i + 2] - c
    livres = [(caixa[1 - i], caixa[3 - i])]
    for p in ent.paredes:
        if abs(p.p0[1 - i] - p.p1[1 - i]) > TOL:                 # só as paralelas às barras
            continue
        v, e = p.p0[1 - i], p.espessura / 2
        livres = [q for a, b in livres for q in ((a, min(b, v - e)), (max(a, v + e), b)) if q[1] - q[0] > TOL]
    abert = [((x, y)[i], (lx, ly)[i] / 2, (x, y)[1 - i], (lx, ly)[1 - i] / 2)
             for x, y, lx, ly in getattr(laje, "aberturas", ())]
    saida: dict[tuple[float, float], list[tuple[float, float]]] = {}
    for a, b in livres:
        cotas = sorted({a, b, *(q for _s, _m, t, mt in abert for q in (t - mt, t + mt) if a + TOL < q < b - TOL)})
        for v0, v1 in zip(cotas, cotas[1:]):
            meio, trechos, s = (v0 + v1) / 2, [], ini
            for u, mu, t, mt in sorted(abert):
                if abs(meio - t) < mt:
                    trechos.append((s, u - mu - c))
                    s = u + mu + c
            for q in (*trechos, (s, fim)):
                if q[1] - q[0] > DOBRA_MINIMA:
                    saida.setdefault((round(q[0], 4), round(q[1], 4)), []).append((v0, v1))
    return saida


def _reforcos(laje, malhas: dict, lb, c: float) -> list:
    """(diâmetro, comprimento em cm, face, direção, abertura, linhas) do reforço de cada abertura.

    Paralelas às bordas, ø10 com a área cortada, metade de cada lado (NBR 6118:2023, 13.2.5 e 20.2), com ℓb + 2h além da
    abertura; nos cantos, uma diagonal por face. Limitadas pelo cobrimento da borda da laje (D-2687)."""
    xs, ys = [p[0] for p in laje.contorno], [p[1] for p in laje.contorno]
    lim = (min(xs) + c, min(ys) + c, max(xs) - c, max(ys) - c)
    saida = []
    for ab in laje.aberturas:
        x, y, lx, ly = ab
        for (direcao, face), barra in malhas.items():
            i = 0 if direcao == "a" else 1
            centro, vao, transversal = (x, y)[i], (lx, ly)[i], (lx, ly)[1 - i]
            outro = (x, y)[1 - i]
            cortada = _n(transversal, barra.espacamento) * dp.area_por_metro(barra.diametro, 1.0)
            n = max(1, math.ceil(cortada / 2 / dp.area_por_metro(PHI_REFORCO, 1.0) - TOL))
            alem = lb(PHI_REFORCO, False) + 2 * laje.espessura
            a = max(lim[i], centro - vao / 2 - alem)
            b = min(lim[i + 2], centro + vao / 2 + alem)
            linhas = []
            for sg in (-1.0, 1.0):
                for k in range(n):
                    v = outro + sg * (transversal / 2 + AFASTA_REFORCO * (k + 1))
                    if lim[1 - i] <= v <= lim[3 - i]:
                        linhas.append(((a, v), (b, v)) if i == 0 else ((v, a), (v, b)))
            saida.append((PHI_REFORCO, cm(b - a), face, direcao, ab, linhas))
        for face in sorted({f for _d, f in malhas}):
            meio = lb(PHI_DIAGONAL) * math.sqrt(0.5)
            linhas = []
            for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
                u, v = x + sx * (lx / 2 + AFASTA_REFORCO), y + sy * (ly / 2 + AFASTA_REFORCO)
                linhas.append(((u - sx * meio, v + sy * meio), (u + sx * meio, v - sy * meio)))
            if all(lim[0] <= p[0] <= lim[2] and lim[1] <= p[1] <= lim[3] for ln in linhas for p in ln):
                saida.append((PHI_DIAGONAL, cm(2 * lb(PHI_DIAGONAL)), face, "diagonal", ab, linhas))
    return saida


def armar_lajes(calc, crit: dp.CriteriosDimensionamento | None = None) -> list[ArmacaoLaje]:
    """O fundo e a tampa do reservatório calculado, cada um com a sua numeração."""
    crit = crit or calc.criterios or dp.CriteriosDimensionamento()
    ent = calc.entrada
    c = crit.cobrimento if ent.elevada else max(crit.cobrimento, crit.cobrimento_solo)
    aco = ACO.get(round(crit.fyk, 0), "CA-50")

    def lb(phi: float, boa: bool = True) -> float:
        # laje com menos de 60 cm: as duas malhas com menos de 30 cm de concreto embaixo, boa aderência (9.3.1)
        return anc.lb(ent.fck, phi, _aco(aco, phi), boa, crit.gama_c, crit.gama_s) / 1000.0
    saida = []
    for lj in (*ent.lajes, *ent.tampas):
        x0, y0, x1, y1 = _caixa(lj.contorno)
        dobra = lj.espessura - 2 * c
        grupos: dict[tuple, PosicaoPiscina] = {}
        malhas, avisos = {}, []

        def posicao(phi, forma, pernas, tr, grupos=grupos):
            g = grupos.setdefault((phi, forma, pernas), PosicaoPiscina(f"N{len(grupos) + 1}", phi, forma, pernas, 0, aco,
                                                                      parte="fundo"))
            g.quantidade += tr.quantidade
            g.trechos.append(tr)
            return g
        for a in sorted((a for a in calc.dimensionamento.armaduras if a.superficie == lj.nome),
                        key=lambda q: (q.rotulo != "inferior", q.direcao)):
            if a.barra is None:
                avisos.append(f"{lj.nome} {a.direcao} {a.rotulo}: sem barra no dimensionamento; não detalhada.")
                continue
            u = dobra >= DOBRA_MINIMA - TOL
            for (ini, fim), faixas in _linhas_da_malha(ent, lj, a.direcao, c).items():
                reta = cm(fim - ini)
                inteira = abs(fim - ini - ((x1 - x0) if a.direcao == "a" else (y1 - y0)) + 2 * c) < TOL
                partes = [(faixas, None)] if inteira else [([q], (ini, fim, *q)) for q in faixas]
                for parte, corte in partes:
                    n = sum(_n(q[1] - q[0], a.barra.espacamento) for q in parte)
                    posicao(a.barra.diametro, "U" if u else "reta", (cm(dobra), reta, cm(dobra)) if u else (reta,),
                            Trecho(lj.nome, a.direcao, a.rotulo, n, str(a.barra), corte=corte))
            malhas[a.direcao, a.rotulo] = a.barra
        reforcos = []
        if getattr(lj, "aberturas", ()):
            for phi, comp, face, direcao, ab, linhas in _reforcos(lj, malhas, lb, c):
                p = posicao(phi, "reta", (comp,), Trecho(f"{lj.nome} abertura", direcao, face, len(linhas), f"ø{phi:g}"))
                reforcos.append(ReforcoAbertura(p.nome, face, direcao, ab, linhas))
        for p in grupos.values():
            if p.comprimento > 1200:
                avisos.append(f"{lj.nome} {p.nome}: C = {p.comprimento} cm passa da barra comercial de 12 m; prever emenda.")
        saida.append(ArmacaoLaje(lj, ArmacaoPiscina(calc.nome, list(grupos.values()), c, c, ent.fck, aco, avisos), reforcos))
    return saida
