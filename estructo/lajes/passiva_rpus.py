"""Armadura passiva das lajes protendidas na planta (VI.10e9, 25/12/2026, D-3100). Sem Qt; m na planta, cm nos trechos.

A elevação da RPU (`elevacao_rpu.armaduras_da_rpu`) dá a passiva em cm²/m ao longo dela. Aqui ela vira barras na planta da laje, com
as faixas que o TQS e o escritório usam nas protendidas (Manual PavPlus, 5.6, e as folhas da OBRA-4):
- positiva de 2 barras em cada nervura, nas duas direções, uma por vão, emendadas nas linhas de pilares (D-3102); na laje maciça, por
  espaçamento, em barras de até 12 m com as emendas desencontradas;
- complementar, em planta própria: 3 barras em cada vão entre nervuras em todo maciço que as interrompe (capitéis, faixa junto da viga) e
  ao longo das linhas de pilares, que levam o aço de cálculo além das 2 barras de cada nervura;
- negativa concentrada sobre cada pilar sem viga: a largura do pilar mais 1,5h de cada lado, pelo menos 4 barras a até 30 cm, até
  1/6 do vão livre além da face (NBR 6118:2023, 20.3.2.6);
- negativa distribuída onde a RPU tem momento negativo sem pilar na faixa dela e sobre a viga entre duas protendidas;
- negativa de borda sobre as vigas do contorno (19.3.3.2) e U na borda livre (20.2);
- reforço dos dois lados do furo que corta barras, e as faces dele como borda livre.

O aço de cada ponto é o total da RPU na estação dividido pela largura de onde ela tira os esforços (a faixa ou a RTE), que é como a
elevação o calcula. A direção da laje sem RPU é calculada do mesmo jeito, como faixa sem protensão (Np = 0).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.concreto import ancoragem as anc
from estructo.desenho import distribuicao as ds
from estructo.desenho.montagem import chave_natural
from estructo.lajes import armacao as am
from estructo.lajes import dimensionamento as dm
from estructo.lajes import furos as fu
from estructo.lajes import macica_recortada as mr

PAPEL_COMPLEMENTAR = "complementar da faixa maciça"
PAPEL_APOIO = "negativo distribuído da protendida"
PAPEL_BORDA = "negativo de borda da protendida"

BARRA_MAX = 12.0                 # m, barra de usina
PASSO = 0.25                     # m, amostragem ao longo das barras
S_MAX_PILAR = 0.30               # m (20.3.2.6)
S_MAX_CORRIDA = 0.30             # m, positiva das faixas e lajes maciças (hipótese D-3100)
S_FOLGADO = 0.15                 # m, espaçamento preferido sobre o pilar: menos barras e mais espaço para o concreto
S_MIN = 0.10                     # m
BARRAS_NO_PILAR = 4              # (20.3.2.6)
MACICO_MINIMO = 0.30             # m: o maciço mais curto que isto, entre a viga e a 1.ª cubeta, fica sem complementar (D-3102)
PONTA_IGUAL = 0.30               # m: as barras vizinhas da nervurada com pontas a menos que isto ficam no mesmo grupo, cada uma com a dela
RHO_MIN_ABSOLUTA = 0.0015        # 17.3.5.2.1
BARRAS_POR_VAO = 3               # complementares no vão entre duas nervuras (D-3102)
BITOLAS_COMPLEMENTAR = (10.0, 12.5, 16.0, 20.0)
BITOLA_NEGATIVA = 8.0            # mm, a menor dos negativos distribuídos e de borda (D-3102)
S_MAX_NEGATIVA = 0.175           # m, idem
SEM_MOMENTO = 0.05               # cm²/m: abaixo disto a passiva de cálculo não pede barra
FURO_DESVIO = 0.50               # m, de través às barras: até aqui elas só se afastam (hipótese D-3100)
ALCANCE_REFORCO = 1.00            # m, da face do furo até a barra de reforço mais longe
COBRE_CUBETA = 0.025            # m, do eixo da barra de reforço à face da cubeta
BARRA_MINIMA = 0.60              # m: a tira mais curta (entre dois furos, na quina de uma viga) fica sem barra própria
LINHAS_IGUAIS = 4                # nervuras (ou vãos entre elas) seguidas com a mesma barra: menos que isto adota a maior da vizinhança
DESENCONTRO = 2.0                # m: na faixa mais estreita as barras se emendam todas na mesma seção, com o traspasse dela (α0t = 2,0)
LARGURA_MINIMA = 0.30            # m: trecho sem RPU mais estreito que isto fica com a RPU vizinha
BALANCO_MAX = 3.0                # m: a borda livre mais longe que isto não é balanço do pilar, é vão que outra direção sustenta
VAO_BORDA = 0.15                 # do vão, além da face (19.3.3.2)


# ------------------------------------------------------------------------------------------------ o aço de cada região

@dataclass
class Regiao:
    """De onde uma RPU (ou a faixa sem RPU) tira os esforços, com o aço ao longo da direção `d`. `u`: coordenada das estações na
    direção; `sup` e `inf`: passiva de cálculo TOTAL na largura (cm²); `rho_sup` e `rho_inf`: taxas mínimas; `largura`: m."""
    nome: str
    d: str
    poligonos: list
    u: np.ndarray
    sup: np.ndarray
    inf: np.ndarray
    rho_sup: np.ndarray
    rho_inf: np.ndarray
    largura: np.ndarray
    sem_solucao: list = field(default_factory=list)          # [(u0, u1, "sup" ou "inf")]
    frageis: list = field(default_factory=list)              # idem: x/d acima do limite (14.6.4.3)
    ap: float = 0.0                                          # cm² da armadura ativa na largura toda
    minima_sup: np.ndarray | None = None                     # cm²/m por estação; None = pela taxa e pela seção T

    def em(self, v: np.ndarray, u) -> float:
        return float(np.interp(u, self.u, v))

    def pico(self, v: np.ndarray, u0: float, u1: float) -> float:
        """O maior valor de `v` em [u0, u1], nas estações de dentro e nas pontas."""
        dentro = v[(self.u > u0) & (self.u < u1)]
        return max(self.em(v, u0), self.em(v, u1), float(np.max(dentro, initial=0.0)))

    def nao_coube(self, face: str, u0: float, u1: float) -> bool:
        return any(q == face and a <= u1 + 1e-6 and b >= u0 - 1e-6 for a, b, q in self.sem_solucao)

    def zonas(self) -> list:
        """Os trechos [(u0, u1)] com passiva negativa de cálculo."""
        ruim = np.array([self.nao_coube("sup", u, u) for u in self.u], bool)
        tem = (self.sup / np.maximum(self.largura, 1e-6) > SEM_MOMENTO) | ruim
        saida, i = [], 0
        while i < len(tem):
            if tem[i]:
                j = i
                while j + 1 < len(tem) and tem[j + 1]:
                    j += 1
                saida.append((float(self.u[i]), float(self.u[j])))
                i = j
            i += 1
        return saida

    def zona(self, u: float) -> tuple[float, float] | None:
        """O trecho com passiva negativa que passa por `u` ou chega a menos de 60 cm dele."""
        perto = [z for z in self.zonas() if z[0] - 0.6 < u < z[1] + 0.6]
        return min(perto, key=lambda z: max(z[0] - u, u - z[1], 0.0), default=None)

    def por_metro(self, v: np.ndarray, u) -> float:
        return self.em(v, u) / max(self.em(self.largura, u), 1e-6)

    def intervalos(self, t: float) -> list:
        """Os trechos (u0, u1) da linha `t` dentro da região."""
        return [i for p in self.poligonos for i in cortar(p, self.d, t)]


def _pt(d: str, u: float, t: float) -> tuple:
    return (u, t) if d == "x" else (t, u)


def cortar(poligono, d: str, t: float) -> list:
    """Os trechos (u0, u1) da linha `t` da direção `d` dentro do polígono (shapely)."""
    from shapely.geometry import LineString
    x0, y0, x1, y1 = poligono.bounds
    a, b = (x0, x1) if d == "x" else (y0, y1)
    c = poligono.intersection(LineString([_pt(d, a - 1.0, t), _pt(d, b + 1.0, t)]))
    k = 0 if d == "x" else 1
    saida = []
    for g in getattr(c, "geoms", [c]):
        if g.geom_type == "LineString" and g.length > 1e-6:
            us = [q[k] for q in g.coords]
            saida.append((min(us), max(us)))
    return sorted(saida)


def _direcao(rpu) -> str:
    (x0, y0), (x1, y1) = rpu.pontos[0][:2], rpu.pontos[-1][:2]
    return "x" if abs(x1 - x0) >= abs(y1 - y0) else "y"


def _poligono(pts):
    from shapely.geometry import Polygon
    p = Polygon([tuple(q[:2]) for q in pts])
    return p if p.is_valid else p.buffer(0)


def _regiao(nome, d, poligonos, us, sup, inf, areas_min_sup, areas_min_inf, secoes, largura_ref) -> Regiao:
    """`sup`, `inf`: cm²/m de `largura_ref`; as mínimas (cm²/m) viram taxas sobre a área da seção da estação."""
    ordem = np.argsort(us)
    us, sup, inf = (np.asarray(q, float)[ordem] for q in (us, sup, inf))
    area = np.array([sc.area * 1e4 for sc in secoes])[ordem]                                  # cm², na largura toda
    rho_s, rho_i = (np.asarray(q, float)[ordem] * largura_ref / area for q in (areas_min_sup, areas_min_inf))
    larg = []
    for u in us:
        larg.append(sum(b - a for p in poligonos for a, b in cortar(p, "y" if d == "x" else "x", float(u))))
    larg = np.array(larg)
    boas = larg > 0.05
    larg = np.interp(us, us[boas], larg[boas]) if boas.any() else np.full(len(us), largura_ref)
    falhas = []
    for v, face in ((sup, "sup"), (inf, "inf")):
        ruins = ~np.isfinite(v)
        falhas += _trechos(us, ruins, face)
        v[ruins] = float(np.max(v[~ruins], initial=0.0))
    return Regiao(nome, d, poligonos, us, sup * largura_ref, inf * largura_ref, rho_s, rho_i, larg, falhas)


def _trechos(us, marcas, face: str) -> list:
    """[(u0, u1, face)] das estações seguidas marcadas."""
    saida: list = []
    for k in np.flatnonzero(marcas):
        if saida and k and marcas[k - 1]:
            saida[-1] = (saida[-1][0], float(us[k]), face)
        else:
            saida.append((float(us[k]), float(us[k]), face))
    return saida


def _calcular(grelha, edificio, pavimento, rpu, central: dict, nome: str, fck: float, protendida: bool = True) -> Regiao:
    from estructo.lajes import detalhar_rpus as dt
    from estructo.lajes import elevacao_rpu as el
    from estructo.lajes import esforcos_rpu as er
    elu = [k.nome for k in grelha.combinacoes if k.finalidade == "ELU"]
    if protendida:
        env, ev, c = dt.elevacao_completa(grelha, edificio, pavimento, rpu, central, especiais=False)
        secoes = ev.secoes
    else:
        env, ev, c = er.envoltoria_da_rpu(grelha, pavimento, rpu), None, central
        secoes = el.secoes_da_rpu(pavimento, rpu, env)
    colunas = [el.momentos_de_projeto(env.por_metro(k), [v[k] for v in env.pico_max], [v[k] for v in env.pico_min],
                                      *el.criterios_de_momento("ELU", c)) for k, n in enumerate(env.combinacoes) if n in elu]
    if not colunas:
        raise ValueError("grelha sem combinações de ELU")
    mx, mn = [max(q) for q in zip(*colunas)], [min(q) for q in zip(*colunas)]
    c_sup, c_inf, fyk = float(c["c_passiva_sup"]), float(c["c_passiva_inf"]), float(c["fyk_passiva"])
    if protendida:
        arm = el.armaduras_da_rpu(ev, rpu, mx, mn, fck, c_sup, c_inf, fyk)
        sup, inf, ms, mi, b = arm.as_sup, arm.as_inf, arm.as_min_sup, arm.as_min_inf, ev.largura
    else:
        b = float(rpu.largura)
        sup = [el.armadura_elu(sc, b, m, 0.0, 0.0, fck, c_sup / 100.0, fyk).as_ if m < -el.MD_NULO else 0.0 for sc, m in zip(secoes, mn)]
        inf = [el.armadura_elu(sc, b, m, 0.0, 0.0, fck, c_inf / 100.0, fyk).as_ if m > el.MD_NULO else 0.0 for sc, m in zip(secoes, mx)]
        ms = [el.as_minima(sc, b, fck, 0.0, negativa=True) for sc in secoes]
        mi = [el.as_minima(sc, b, fck, 0.0, negativa=False) for sc in secoes]
    frageis = [not v for v in arm.ducteis] if protendida else [False] * len(sup)
    d = _direcao(rpu)
    us = [p[0 if d == "x" else 1] for p in env.pontos]
    poligonos = [_poligono(q[0]) for q in er.regioes_da_rpu(pavimento, rpu)]
    r = _regiao(nome, d, poligonos, us, sup, inf, ms, mi, secoes, b)
    ordem = np.argsort(us)
    r.minima_sup = np.asarray(ms, float)[ordem] * b / np.maximum(r.largura, 1e-6)
    r.ap = arm.ap_por_metro * b if protendida else 0.0
    r.frageis = [q for q in _trechos(r.u, np.asarray(frageis, bool)[ordem], "") if not any(r.nao_coube(f, q[0], q[1]) for f in ("sup", "inf"))]
    return r


def _so_nas_lajes(r: Regiao, lajes) -> None:
    """A RPU desenhada além do contorno (laje em L): os esforços dela são só os das barras da laje, e o aço vai todo na largura que existe.
    `lajes`: a união dos contornos."""
    o = "y" if r.d == "x" else "x"
    for i, u in enumerate(r.u):
        dentro = sum(b - a for p in r.poligonos for a, b in cortar(p.intersection(lajes), o, float(u)))
        if LARGURA_MINIMA <= dentro < r.largura[i] - 0.05:
            r.largura[i] = dentro


def fatias(poligono, d: str) -> list:
    """O polígono em retângulos (u0, t0, u1, t1) com o lado comprido em `d`, cortado nos vértices dele."""
    from shapely.geometry import box
    partes = [g for g in getattr(poligono, "geoms", [poligono]) if g.geom_type == "Polygon" and g.area > 1e-6]
    saida = []
    for g in partes:
        k = 1 if d == "x" else 0
        ts = sorted({round(q[k], 3) for q in g.exterior.coords})
        x0, y0, x1, y1 = g.bounds
        for t0, t1 in zip(ts, ts[1:]):
            if t1 - t0 < LARGURA_MINIMA:
                continue
            faixa = box(x0, t0, x1, t1) if d == "x" else box(t0, y0, t1, y1)
            c = g.intersection(faixa)
            for q in getattr(c, "geoms", [c]):
                if q.geom_type != "Polygon" or q.area < 1e-3:
                    continue
                a = q.bounds
                u0, u1 = (a[0], a[2]) if d == "x" else (a[1], a[3])
                if u1 - u0 >= LARGURA_MINIMA:
                    saida.append((u0, t0, u1, t1))
    return saida


def regioes(proc, edificio, pavimento, lajes: list, central: dict) -> tuple[list, list]:
    """(regiões, avisos) das RPUs do pavimento e das partes das `lajes` que ficam sem RPU em cada direção."""
    from shapely.ops import unary_union

    from estructo.lajes import esforcos_rpu as er
    from estructo.modelo import protensao_lajes as pl
    from estructo.vigas import processamento as vpr
    grelha = vpr.grelha_das_rpus(proc)
    fck = float(edificio.fck_do_pavimento(pavimento))
    saida, avisos = [], []
    with er.campos_guardados():
        for rpu in pavimento.rpus:
            if len(rpu.pontos) < 2:
                continue
            try:
                saida.append(_calcular(grelha, edificio, pavimento, rpu, central, rpu.nome, fck))
            except Exception as erro:                         # noqa: BLE001 — a RPU que não calcula vai para o aviso
                avisos.append(f"{rpu.nome}: a passiva não foi calculada ({str(erro)[:120]})")
        for d in ("x", "y"):
            cobertas = [p for r in saida if r.d == d for p in r.poligonos]
            coberta = unary_union(cobertas).buffer(0.02) if cobertas else None
            for la in lajes:
                falta = _poligono(la.contorno)
                falta = falta.difference(coberta) if coberta is not None else falta
                for u0, t0, u1, t1 in fatias(falta, d):
                    tm = (t0 + t1) / 2
                    faixa = pl.RegiaoProtensaoUniforme(nome=f"{la.nome} em {d}", pontos=[_pt(d, u0, tm), _pt(d, u1, tm)], largura=t1 - t0)
                    try:
                        saida.append(_calcular(grelha, edificio, pavimento, faixa, central, faixa.nome, fck, protendida=False))
                    except Exception as erro:                 # noqa: BLE001
                        avisos.append(f"{la.nome}: trecho sem RPU em {d} não calculado ({str(erro)[:120]})")
    contornos = [_poligono(la.contorno) for la in pavimento.lajes if len(la.contorno) >= 3]
    if contornos:
        todas = unary_union(contornos).buffer(0.02)
        for r in saida:
            _so_nas_lajes(r, todas)
    return saida, avisos


# ---------------------------------------------------------------------------------------------------- escolha das barras

def lb_reta(fck: float, phi: float, fyk: float = 500.0, boa: bool = True) -> float:
    return anc.lb(fck, phi, "CA-60" if fyk >= 600 else "CA-50", boa) / 1000.0


def traspasse(fck: float, phi: float, todas: bool = False) -> float:
    """m: ℓ0t = α0t·ℓb ≥ maior(0,3·α0t·ℓb; 15φ; 20 cm) (9.5.2.2.1), com α0t = 1,8 (metade das barras na mesma seção: as linhas
    vizinhas têm as emendas desencontradas) ou 2,0 (`todas` na mesma seção), para cima em múltiplo de 5 cm."""
    v = max((2.0 if todas else 1.8) * lb_reta(fck, phi), 15 * phi / 1000, 0.20)
    return math.ceil(v * 20 - 1e-9) / 20


def rho_min_da_nervura(secao, fck: float, d: float, fyk: float = 500.0) -> float:
    """ρmín da seção T de uma nervura no positivo (17.3.5.2.1): As de Md,mín = 0,8·W0·fctk,sup sobre a área bruta, com pelo menos 0,15 %.
    `secao`: `elevacao_rpu.Secao` de uma nervura; `d` em m. A Tabela 17.3 vale para a seção retangular (D-3102)."""
    from estructo.lajes import elevacao_rpu as el
    w0 = secao.inercia / (secao.cg - secao.fundo)                                             # m³
    md = 0.8 * w0 * 1.3 * el.fctm(fck) * 1e3                                                  # kN·m
    largura = secao.largura_na_face(True)
    as_ = el.armadura_elu(secao, largura, md / largura, 0.0, 0.0, fck, secao.altura - d, fyk).as_ * largura        # cm²
    return max(as_ / (secao.area * 1e4), RHO_MIN_ABSOLUTA)


def barras_por_vao(as_: float) -> tuple[float, int, bool]:
    """(φ, barras, coube) das complementares no vão entre duas nervuras: 3, na menor bitola de `BITOLAS_COMPLEMENTAR` que dá `as_`
    (cm²); se nem ø20 basta, mais barras."""
    for n in range(BARRAS_POR_VAO, 2 * BARRAS_POR_VAO + 1):
        for b in BITOLAS_COMPLEMENTAR:
            if n * dm.area_barra(b) >= as_ - 1e-9:
                return b, n, True
    return BITOLAS_COMPLEMENTAR[-1], 2 * BARRAS_POR_VAO, False


def barras_no_pilar(as_: float, largura: float, bitolas, phi_max: float) -> tuple[float, int, bool]:
    """(φ, quantidade, coube) das barras sobre o pilar numa faixa de `largura` (m): pelo menos 4, a até 30 cm (20.3.2.6) e a não
    menos de 15 cm; sem caber, a não menos de 10 cm. A menor área; na mesma área, menos barras."""
    candidatas = [b for b in sorted(bitolas) if b <= phi_max + 1e-9] or [min(bitolas)]
    n_min = max(BARRAS_NO_PILAR, math.ceil((largura - 0.10) / S_MAX_PILAR - 1e-9) + 1)
    for s_min in (S_FOLGADO, S_MIN):
        n_max = max(n_min, math.floor((largura - 0.10) / s_min + 1e-9) + 1)
        op = [(n * dm.area_barra(b), n, b) for b in candidatas
              for n in (max(n_min, math.ceil(as_ / dm.area_barra(b) - 1e-9)),) if n <= n_max]
        if op:
            _a, n, b = min(op, key=lambda q: (round(q[0], 4), q[1]))
            return b, n, True
    b = candidatas[-1]
    return b, max(n_min, math.floor((largura - 0.10) / S_MIN + 1e-9) + 1), False


def pedacos(comprimento: float, lap: float, dobra_a: float = 0.0, dobra_b: float = 0.0, primeira: float = 0.0) -> list:
    """Os pedaços (início, fim) de uma barra de `comprimento` reto (m) em barras de até 12 m, contadas as dobras das pontas, com
    traspasse `lap`: todos inteiros menos o último, que não fica com menos de 2 m (o penúltimo encolhe). `primeira`: a reta do primeiro
    pedaço, quando ele é mais curto para desencontrar a emenda."""
    if comprimento + dobra_a + dobra_b <= BARRA_MAX + 1e-9:
        return [(0.0, comprimento)]
    saida, a, reta = [], 0.0, min(primeira or BARRA_MAX, BARRA_MAX - dobra_a)
    while not saida or comprimento - a + dobra_b > BARRA_MAX + 1e-9:
        b = min(a + reta, comprimento)
        if comprimento - (b - lap) < 2.0:
            b = comprimento - 2.0 + lap
        saida.append((a, b))
        a, reta = b - lap, BARRA_MAX
    return [*saida, (a, comprimento)]


def desencontradas(p: list, q: list, lap: float) -> bool:
    """Nenhuma emenda de uma série cai na mesma seção de uma da outra: pontas a mais de 0,2 do traspasse (9.5.2.1)."""
    emendas = [[(b[0], a[1]) for a, b in zip(v, v[1:])] for v in (p, q)]
    return all(max(a0 - b1, b0 - a1) >= 0.2 * lap - 1e-9 for a0, a1 in emendas[0] for b0, b1 in emendas[1])


def pedacos_da_outra_serie(comprimento: float, lap: float, dobra_a: float, dobra_b: float) -> list | None:
    """Os pedaços da série vizinha à de `pedacos`: a mesma do avesso ou com o primeiro pedaço mais curto; None se nenhuma desencontra."""
    uma = pedacos(comprimento, lap, dobra_a, dobra_b)
    outra = [(comprimento - f, comprimento - i) for i, f in reversed(pedacos(comprimento, lap, dobra_b, dobra_a))]
    candidatas = [outra]
    for k in range(1, 6):
        corte = math.floor((BARRA_MAX - dobra_a - 1.3 * k * lap) * 20) / 20
        if corte >= 2.0:
            candidatas.append(pedacos(comprimento, lap, dobra_a, dobra_b, corte))
    boas = [q for q in candidatas if desencontradas(uma, q, lap)]
    return min(boas, key=len, default=None)


def quantidade_por_nervura(as_: float, bitolas, barras: int) -> tuple[float, int, bool]:
    """(φ, barras, coube) por nervura: `barras` do critério (ou uma) na menor área; as_ em cm² por nervura."""
    op = [(n * dm.area_barra(b), -n, n, b) for n in range(1, max(barras, 1) + 1) for b in sorted(bitolas) if n * dm.area_barra(b) >= as_ - 1e-9]
    if not op:
        return max(bitolas), max(barras, 1), False
    _a, _m, n, b = min(op, key=lambda q: (round(q[0], 4), q[1]))
    return b, n, True


# ---------------------------------------------------------------------------------------------------------- uma laje

@dataclass(frozen=True)
class Ponta:
    """O fim de uma barra no contorno: `u` do contorno, `alem` (m, com sinal para fora) até onde a barra vai e o apoio."""
    u: float
    alem: float
    apoio: object | None               # `painel.Apoio` ou None (furo)

    @property
    def livre(self) -> bool:
        return self.apoio is None or self.apoio.livre

    @property
    def continua(self) -> bool:
        return self.apoio is not None and bool(self.apoio.vizinha_id)


@dataclass
class Linha:
    """Uma barra corrida: a coordenada `t` e as pontas."""
    t: float
    a: Ponta
    b: Ponta


@dataclass(frozen=True)
class DeCima:
    """Uma faixa de barras de cima: cobre de `t0` a `t1`, vai de `a` a `b` e tem `densidade` cm²/m a cada `s`; `retornos`: se cada ponta
    faz o U da borda livre."""
    t0: float
    t1: float
    a: float
    b: float
    densidade: float
    s: float
    retornos: tuple


class Laje:
    """Uma laje protendida e tudo o que a armação dela pergunta. `opcoes`: `Opcoes`."""

    def __init__(self, lida, contorno: mr.Contorno, regioes_: list, pilares: list, par: dm.ParametrosLaje, opcoes, furos=(), protendidas=(), recebem=None, furos_vizinhos=(), vigas=()):
        from estructo.lajes import nervurada as nv
        self.lida, self.c, self.par, self.op = lida, contorno, par, opcoes
        self.h = float(lida.espessura)
        self.poligono = _poligono(contorno.pts)
        # por direção das barras: o furo de até `FURO_DESVIO` de través não corta as barras, que se afastam para os lados dele (D-3100)
        self.por_direcao = {}
        for d, k in (("x", 1), ("y", 0)):
            q = self.poligono
            for f in furos:
                v = [p[k] for p in f]
                if max(v) - min(v) > FURO_DESVIO:
                    q = q.difference(_poligono(f))
            self.por_direcao[d] = q
        for f in furos:
            self.poligono = self.poligono.difference(_poligono(f))
        self.regioes = {d: [r for r in regioes_ if r.d == d and any(p.intersection(self.poligono).area > 1e-3 for p in r.poligonos)]
                        for d in ("x", "y")}
        self.todas = {d: [r for r in regioes_ if r.d == d] for d in ("x", "y")}         # também as da protendida vizinha
        self.furos = list(furos)
        self.furos_vizinhos = [f for f in furos_vizinhos if f not in self.furos]       # os das outras protendidas
        self.recebem = recebem             # shapely: pilares e vigas, onde a barra cortada no furo pode acabar
        self.pilares, self.protendidas = pilares, set(protendidas)
        n = lida.nervura if getattr(lida, "nervura", None) is not None and lida.nervura.vazios else None
        self.caixas = nv.caixas_das_cubetas(n) if n is not None else []
        self.nervura = n
        self.posicoes: list = []
        self.camadas: list = []
        self.avisos: list = []
        self.vigas = list(vigas)
        self.minimas: set = set()                    # id das `Faixa` de cima sem aço de cálculo
        self.de_cima: dict = {"x": [], "y": []}      # `DeCima`: por onde passam as barras de cima já lançadas
        self.concentrado: dict = {}        # id da região → {faixa maciça da linha de pilares: cm² que ela leva a mais, nas estações da região}

    # --- geometria
    def intereixo(self, d: str) -> float:
        from estructo.lajes import nervurada as nv
        return float(getattr(self.nervura.forma, f"intereixo_{nv.direcao_da_forma(self.nervura, d)}"))

    def area_t(self, d: str) -> float:
        """cm² da seção T de uma nervura."""
        from estructo.lajes import nervurada as nv
        from estructo.modelo.formas_nervura import secao_da_nervura
        s = secao_da_nervura(self.nervura.forma, nv.direcao_da_forma(self.nervura, d), self.nervura.capa)
        return s.area_por_metro * self.intereixo(d) * 1e4

    def _ponta(self, d: str, t: float, u: float, inicio: bool) -> Ponta:
        perto = [q for q in self.c.lados if q.sen(d) > 0.05 and q.ts(d)[0] - 1e-3 <= t <= q.ts(d)[1] + 1e-3 and abs(q.u(d, t) - u) < 2e-2]
        if not perto:                                                                          # furo
            return Ponta(u, -self.par.cobrimento, None)
        ap = perto[0].apoio_na(d)
        if ap.livre:
            return Ponta(u, -self.par.cobrimento, ap)
        return Ponta(u, ap.b / 2 - ap.cobrimento, ap)

    def linhas(self, d: str, t: float) -> list:
        return [Linha(t, self._ponta(d, t, a, True), self._ponta(d, t, b, False)) for a, b in cortar(self.por_direcao[d], d, t) if b - a > BARRA_MINIMA]

    def requisito(self, d: str, t: float, u: float, face: str, area_m: float) -> tuple[float, float]:
        """(cálculo, mínima) em cm²/m no ponto; `area_m`: cm²/m de concreto a que se aplica a taxa mínima."""
        dentro = [r for r in self.regioes[d] if any(a - 1e-3 <= u <= b + 1e-3 for a, b in r.intervalos(t))]
        if not dentro:
            dentro = sorted(self.regioes[d], key=lambda r: min(p.distance(_ponto(_pt(d, u, t))) for p in r.poligonos))[:1]
        if face == "inf" and self.concentrado:
            calc = sum(r.por_metro(r.inf, u) for r in dentro if id(r) not in self.concentrado)
            faixa = next((f for f in self.faixas_dos_pilares(d) if f[0] - 1e-3 <= t <= f[1] + 1e-3), None)
            if faixa is not None:
                calc += self._na_faixa_dos_pilares(d, faixa, u)
        else:
            calc = sum(r.por_metro(getattr(r, face), u) for r in dentro)
        rho = max((r.em(getattr(r, f"rho_{face}"), u) for r in dentro), default=0.0)
        return calc, rho * area_m

    def _maximos(self, d: str, ts, us, area_m: float) -> tuple[float, float]:
        """O maior cálculo e a maior mínima (cm²/m) da face de baixo nos pontos (t, u)."""
        estacoes = {round(float(u), 3) for r in self.regioes[d] for u in r.u if us[0] < u < us[-1]}
        return tuple(max(v) for v in zip(*(self.requisito(d, t, u, "inf", area_m) for t in ts for u in (*us, *estacoes))))

    def _falha(self, d: str, ts, u0: float, u1: float) -> bool:
        """Se o momento positivo não coube na seção em algum ponto das linhas `ts` entre `u0` e `u1`."""
        return any(r.nao_coube("inf", max(u0, a), min(u1, b)) for r in self.regioes[d] if r.sem_solucao for t in ts for a, b in r.intervalos(t)
                   if min(u1, b) > max(u0, a))

    def lb(self, phi: float) -> float:
        """m: ancoragem reta da barra de cima; a mais de 30 cm do fundo da laje, em má aderência (9.3.1)."""
        return lb_reta(self.par.fck, phi, self.par.fyk, boa=self.h - self.par.cobrimento - phi / 1000 <= 0.30)

    # --- positivas
    def faixas_transversais(self, d: str) -> tuple[list, list]:
        """(nervuras: [t], maciças: [(t0, t1)]) da direção: a nervura corre entre duas fileiras de cubetas vizinhas; a faixa em que
        nenhuma cubeta cai em linha nenhuma é maciça de ponta a ponta."""
        k = 1 if d == "x" else 0
        x0, y0, x1, y1 = self.poligono.bounds
        f0, f1 = (y0, y1) if d == "x" else (x0, x1)
        if not self.caixas:
            return [], [(f0, f1)]
        fileiras = self._fileiras(d)
        passo = self.intereixo(d)
        nervuras, macicas = [], []
        for (_a0, b0), (a1, _b1) in zip([(f0, f0), *fileiras], [*fileiras, (f1, f1)]):
            if b0 > f0 + 1e-6 and a1 < f1 - 1e-6 and a1 - b0 <= 0.6 * passo:
                nervuras.append((b0 + a1) / 2)
            elif a1 - b0 > 0.05:
                macicas.append((b0, a1))
        return nervuras, macicas

    def _fileiras(self, d: str) -> list:
        """[(t0, t1)] das fileiras de cubetas ao longo de `d` (as cortadas pelo capitel ou pela viga não mudam a fileira)."""
        k = 1 if d == "x" else 0
        fileiras: list = []
        for a, b in sorted((c[k], c[k + 2]) for c in self.caixas):
            if fileiras and a < fileiras[-1][1] - 1e-3:
                fileiras[-1] = (fileiras[-1][0], max(fileiras[-1][1], b))
            else:
                fileiras.append((a, b))
        return fileiras

    def _amostras(self, u0: float, u1: float) -> list:
        n = max(2, math.ceil((u1 - u0) / PASSO) + 1)
        return list(np.linspace(u0, u1, n))

    def faixas_dos_pilares(self, d: str) -> list:
        """As faixas maciças de ponta a ponta em `d` que passam por um pilar sem viga: é nelas que correm os cabos concentrados."""
        k = 1 if d == "x" else 0
        _nervuras, macicas = self.faixas_transversais(d)
        return [(a, b) for a, b in macicas if any(not p.com_viga and a - 1e-3 <= p.centro[k] <= b + 1e-3 for p in self.pilares)]

    def _largura_da_faixa(self, d: str, faixa: tuple, u: float) -> float:
        """m da faixa maciça que estão dentro da laje em `u`."""
        o = "y" if d == "x" else "x"
        return sum(max(0.0, min(b, faixa[1]) - max(a, faixa[0])) for a, b in cortar(self.por_direcao[d], o, u))

    def _na_faixa_dos_pilares(self, d: str, faixa: tuple, u: float) -> float:
        """cm²/m em `u`: o que todas as RPUs do lado da faixa maciça põem nela, na largura dela (as barras da faixa são iguais)."""
        partes = [(r, self.concentrado[id(r)][faixa]) for r in self.regioes[d] if faixa in self.concentrado.get(id(r), {})]
        # duas RPUs em sequência só se tocam na estação da ponta: ela conta uma vez
        no_trecho = [q for q in partes if q[0].u[0] <= u < q[0].u[-1]] or [q for q in partes if abs(q[0].u[-1] - u) < 1e-6]
        return sum(r.em(v, u) for r, v in no_trecho) / max(self._largura_da_faixa(d, faixa, u), LARGURA_MINIMA)

    def _concentrar(self, d: str, nervuras: list) -> None:
        """D-3102: na nervurada, o aço de cálculo da região que as 2 barras mínimas de cada nervura não cobrem vai para a faixa maciça
        da linha de pilares dela, com os cabos concentrados. A região com alguma estação sem essa faixa fica por igual na largura."""
        faixas = self.faixas_dos_pilares(d)
        tem = {t: self.op.barras_por_nervura * dm.area_barra(self._bitola_da_nervura(d, t)) for t in nervuras}
        o = "y" if d == "x" else "x"
        for r in self.regioes[d]:
            novo = {f: np.zeros(len(r.u)) for f in faixas}
            for i, u in enumerate(r.u):
                na_laje = cortar(self.por_direcao[d], o, float(u))
                trechos = [(max(a, p0), min(b, p1)) for p in r.poligonos for a, b in cortar(p, o, float(u)) for p0, p1 in na_laje if min(b, p1) > max(a, p0)]
                larguras = {f: sum(max(0.0, min(b, f[1]) - max(a, f[0])) for a, b in trechos) for f in faixas}
                falta = r.por_metro(r.inf, u) * sum(b - a for a, b in trechos) - sum(v for t, v in tem.items() if any(a <= t < b for a, b in trechos))
                if falta <= 0.0:
                    continue
                if sum(larguras.values()) < LARGURA_MINIMA:
                    break
                for f, b in larguras.items():
                    novo[f][i] = falta * b / sum(larguras.values())
            else:
                self.concentrado[id(r)] = novo

    def _minima_da_nervura(self, d: str, t: float) -> float:
        """cm² de uma nervura em `t`: ρs ≥ ρmín − 0,5·ρp ≥ 0,5·ρmín (Tabela 19.1), com o ρmín da seção T dela."""
        from estructo.lajes import elevacao_rpu as el
        area, mesa, capa = self.area_t(d), self.intereixo(d), self.nervura.capa
        alma = (area / 1e4 - mesa * capa) / (self.h - capa)
        secao = el.Secao([(mesa, 0.0, capa), (alma, -capa, self.h - capa)])
        rho = rho_min_da_nervura(secao, self.par.fck, self.h - self.par.cobrimento - self.op.bitolas_nervura[0] / 2000, self.par.fyk)
        ativas = [r.ap / max(float(np.max(r.largura)), 1e-6) * mesa / area for r in self.regioes[d] if r.intervalos(t)]
        return max(rho - 0.5 * min(ativas, default=0.0), 0.5 * rho) * area

    def _bitola_da_nervura(self, d: str, t: float) -> float:
        """mm: a menor bitola com que as barras da nervura em `t` cobrem a mínima dela."""
        n, pede = self.op.barras_por_nervura, self._minima_da_nervura(d, t)
        return min((b for b in self.op.bitolas_nervura if n * dm.area_barra(b) >= pede - 1e-9), default=max(self.op.bitolas_nervura))

    def positivas(self) -> None:
        for d in ("x", "y"):
            nervuras, macicas = self.faixas_transversais(d)
            linhas = [q for t in nervuras for q in self.linhas(d, t)]
            if linhas:
                self._concentrar(d, nervuras)
                self._nas_nervuras(d, linhas)
            for t0, t1 in macicas:
                self._nas_macicas(d, t0, t1)
            if self.caixas:
                self._complementares(d)

    def _linhas_de_apoio(self, d: str, t0: float, t1: float) -> list:
        """As coordenadas em `d` das linhas de pilares, em ordem, onde as barras de baixo entre `t0` e `t1` se emendam: as dos pilares da
        própria faixa ou, se nenhum está nela, as de todos os da laje."""
        k = 0 if d == "x" else 1
        us: list = []
        nela = [p for p in self.pilares if p.caixa[1 - k] <= t1 and p.caixa[3 - k] >= t0]
        for u in sorted(p.centro[k] for p in nela or self.pilares):
            if us and u - us[-1][0] < 1.0:
                us[-1].append(u)
            else:
                us.append([u])
        return [float(np.mean(v)) for v in us]

    def _pedacos_nos_apoios(self, d: str, a: float, b: float, phi: float, dobras: tuple, t0: float, t1: float) -> list:
        """[(início, fim)] em `d` das barras de `a` a `b`: até 12 m, todas emendadas na linha de pilares mais longe que a barra alcança
        (traspasse com α0t = 2,0); sem linha ao alcance, onde a barra acaba."""
        lap, (p0, p1) = traspasse(self.par.fck, phi, todas=True), (v / 100 for v in dobras)
        apoios, saida, i, perna = self._linhas_de_apoio(d, t0, t1), [], a, p0
        while b - i + perna + p1 > BARRA_MAX + 1e-9:
            limite = i + BARRA_MAX - perna
            alvo = max((u + lap / 2 for u in apoios if i + 2.0 <= u + lap / 2 <= limite and b - u + lap / 2 >= 2.0), default=limite)
            fim = min(alvo, b - 2.0 + lap)
            saida.append((i, fim))
            i, perna = fim - lap, 0.0
        return [*saida, (i, b)]

    def _dobras(self, d: str, linha: Linha) -> tuple[int, int]:
        """cm: a positiva sobe na viga extrema; na continuidade e na borda livre segue reta (nela há o U)."""
        alto = am._cm(self.h - 2 * self.par.cobrimento - (0.0 if d == "x" else 0.01))
        return tuple(alto if self.op.dobra_extremo and not p.livre and not p.continua else 0 for p in (linha.a, linha.b))

    def _nas_nervuras(self, d: str, linhas: list) -> None:
        passo, area, n = self.intereixo(d), self.area_t(d), self.op.barras_por_nervura
        feitas = []
        for q in linhas:
            a, b = q.a.u - q.a.alem, q.b.u + q.b.alem
            calc, _tabela = self._maximos(d, [q.t], self._amostras(q.a.u, q.b.u), area / passo)
            minimo = self._minima_da_nervura(d, q.t) / passo
            as_calc = max(calc, minimo) * passo
            phi, _um, ok = quantidade_por_nervura(as_calc / n, self.op.bitolas_nervura, 1)
            if not ok:
                self._avisar(f"nervura em {d} a {q.t:.2f} m: {as_calc:.2f} cm² não cabem em {n} barras: aumente a altura ou a protensão")
            feitas.append((q, a, b, phi, n, calc, minimo, self._falha(d, [q.t], q.a.u, q.b.u)))
        for grupo in _grupos(feitas, passo, LINHAS_IGUAIS, PONTA_IGUAL):
            self._por_vaos(d, [grupo], dm.INFERIOR, passo, por_nervura=True)

    def _corridas(self, d: str, grupo: list, papel: str, passo: float, por_nervura: bool) -> None:
        """Um grupo de linhas vizinhas com a mesma barra: os pedaços de até 12 m, com as emendas das linhas pares de um lado e as das
        ímpares do outro."""
        phi, n = grupo[0][3], grupo[0][4]
        dobras = self._dobras(d, grupo[0][0])
        comprimento = max(b - a for _q, a, b, *_r in grupo) + sum(dobras) / 100
        conjuntos = _series(grupo, passo, comprimento)
        g0, g1 = (v / 100 for v in dobras)
        outra = None
        if len(conjuntos) == 2:                                # as duas séries têm as mesmas pontas, para as emendas se conferirem
            a, b = min(r[1] for r in grupo), max(r[2] for r in grupo)
            outra = pedacos_da_outra_serie(b - a, traspasse(self.par.fck, phi), g0, g1)
            conjuntos = conjuntos if outra else [grupo]
        lap = traspasse(self.par.fck, phi, todas=len(conjuntos) == 1)
        frac = 0.25 if d == "x" else 0.75
        for lado, linhas in enumerate(conjuntos):
            em = 1 - frac if lado else frac                    # as barras desenhadas das duas séries ficam afastadas, com lugar para os textos
            rep = linhas[min(len(linhas) - 1, int(em * len(linhas)))]
            q, a, b = rep[0], min(r[1] for r in (grupo if outra else linhas)), max(r[2] for r in (grupo if outra else linhas))
            partes = list(outra) if lado else pedacos(b - a, lap, g0, g1)
            if len(partes) > 1:                                # o pedaço que sobra cresce no traspasse até múltiplo de 5 cm
                k = min((0, -1), key=lambda k: partes[k][1] - partes[k][0])
                i, f = partes[k]
                extra = math.ceil((f - i) * 20 - 1e-6) / 20 - (f - i)
                partes[k] = (i, f + extra) if k == 0 else (i - extra, f)
            varia = max(abs(r[1] - a) + abs(r[2] - b) for r in linhas) > 0.02
            for k, (i, f) in enumerate(partes):
                pernas = (dobras[0] if k == 0 else 0, dobras[1] if k == len(partes) - 1 else 0)
                a0, b0 = a + i, a + f
                if not varia:                                  # as pontas do contorno são as da própria barra
                    a0, b0 = (rep[1] if k == 0 else a0), (rep[2] if k == len(partes) - 1 else b0)
                cada = tuple((r[0].t, r[1] if k == 0 else a0, r[2] if k == len(partes) - 1 else b0) for r in linhas) if varia else ()
                reta = float(np.mean([v - u for _t, u, v in cada])) if cada else b0 - a0
                um = 0.5 if len(partes) == 1 else (0.35 if lado else 0.65)
                m = a0 + um * (b0 - a0)
                faixa = am.Faixa([_pt(d, a0, q.t), _pt(d, b0, q.t)], _pt(d, m, linhas[0][0].t), _pt(d, m, linhas[-1][0].t), len(linhas),
                                 "", d, d, parcial=True, variavel=bool(cada) and any(abs(v - u - reta) > 0.02 for _t, u, v in cada), barras=cada)
                self._por(am.PosicaoLaje(0, papel, dm.INFERIOR, d, phi, passo * (1 if len(conjuntos) == 1 else 2),
                                         [pernas[0], am._cm(reta), pernas[1]], [faixa], por_nervura=n if por_nervura else 0))
        self._camada(papel, d, dm.INFERIOR, phi, passo / max(n, 1), max(r[5] for r in grupo), max(r[6] for r in grupo),
                     falha=any(r[7] for r in grupo))

    def _por_vaos(self, d: str, grupos: list, papel: str, passo: float, por_nervura: bool = False, bitola=None) -> None:
        """Grupos de linhas vizinhas da nervurada: uma barra por vão, com as emendas de todas nas linhas de pilares (D-3102). O pedaço
        igual em grupos vizinhos sai numa faixa só. `bitola(u0, u1)`: a bitola do pedaço, quando ela muda de um vão para o outro."""
        t0, t1 = min(r[0].t for g in grupos for r in g), max(r[0].t for g in grupos for r in g)
        feitos: list = []                                      # [linhas (t, início, fim), dobras, número do pedaço, quantos, bitola, por nervura]
        for grupo in grupos:
            phi, n = grupo[0][3], grupo[0][4]
            dobras = self._dobras(d, grupo[0][0])
            partes = self._pedacos_nos_apoios(d, min(r[1] for r in grupo), max(r[2] for r in grupo), phi, dobras, t0, t1)
            novos = []
            for k, (i, f) in enumerate(partes):
                primeiro, ultimo = k == 0, k == len(partes) - 1
                cada = [(r[0].t, r[1] if primeiro else i, r[2] if ultimo else f) for r in grupo]
                novos.append([[q for q in cada if q[2] - q[1] > 0.05], (dobras[0] if primeiro else 0, dobras[1] if ultimo else 0), k,
                              len(partes), bitola(i, f) if bitola else phi, n])
            for novo in novos:
                igual = next((q for q in feitos if novo[0] and q[0] and q[1] == novo[1] and q[4:] == novo[4:]
                              and abs(novo[0][0][0] - q[0][-1][0]) < 1.5 * passo
                              and all(abs(novo[0][0][v] - q[0][-1][v]) < 0.02 for v in (1, 2))), None)
                if igual is not None:
                    igual[0].extend(novo[0])
                elif novo[0]:
                    feitos.append(novo)
            self._camada(papel, d, dm.INFERIOR, phi, passo / (n if por_nervura else 1), max(r[5] for r in grupo), max(r[6] for r in grupo),
                         falha=any(r[7] for r in grupo))
        for cada, dobras, k, quantos, phi, n in feitos:
            # a linha desenhada alterna de um pedaço para o outro: em sequência pareceriam uma barra só
            ponta = 0.3 if len(cada) * passo > 1.5 else 0.0                    # na faixa estreita, as barras de fora
            frac = 0.5 if quantos == 1 else (ponta if k % 2 else 0.999 - ponta)
            t, i, f = cada[min(len(cada) - 1, int(frac * len(cada)))]
            varia = max(abs(q[1] - i) + abs(q[2] - f) for q in cada) > 0.02
            reta = float(np.mean([v - u for _t, u, v in cada])) if varia else f - i
            m = i + (0.4 if k % 2 else 0.6) * (f - i)
            faixa = am.Faixa([_pt(d, i, t), _pt(d, f, t)], _pt(d, m, cada[0][0]), _pt(d, m, cada[-1][0]), len(cada), "", d, d, parcial=True,
                             variavel=varia and any(abs(v - u - reta) > 0.02 for _t, u, v in cada), barras=tuple(cada) if varia else ())
            self._por(am.PosicaoLaje(0, papel, dm.INFERIOR, d, phi, passo, [dobras[0], am._cm(reta), dobras[1]], [faixa],
                                     por_nervura=n if por_nervura else 0))

    def _nas_macicas(self, d: str, t0: float, t1: float) -> None:
        """A faixa sem cubeta de ponta a ponta (linha de pilares, faixa junto da viga, laje maciça): barras por espaçamento."""
        def muda(t):
            """As barras de um lado e do outro de `t` têm pontas diferentes (uma quina do contorno)."""
            de, para = ([(q.a.u, q.b.u, q.a.livre, q.b.livre) for q in self.linhas(d, t + v)] for v in (-0.02, 0.02))
            if self.caixas:                                    # as barras de cada trecho param nas pontas delas; só a quina que muda o vão corta
                return len(de) != len(para) or any(min(q[1], w[1]) - max(q[0], w[0]) < 0.6 * max(q[1] - q[0], w[1] - w[0]) for q, w in zip(de, para))
            return len(de) != len(para) or any(abs(q[0] - w[0]) + abs(q[1] - w[1]) > 0.10 or q[2:] != w[2:] for q, w in zip(de, para))

        k = 1 if d == "x" else 0
        quinas = {t for q in self.c.lados for t in q.ts(d)} | {v for f in self.furos for v in (min(p[k] for p in f), max(p[k] for p in f))}
        cortes = sorted({t0, t1, *(t for t in quinas if t0 + 0.05 < t < t1 - 0.05 and muda(t))})
        for a0, a1 in zip(cortes, cortes[1:]):
            for q in self.linhas(d, (a0 + a1) / 2):
                f0, f1 = self._faces(d, a0, a1, (q.a.u + q.b.u) / 2)
                if f1 - f0 < 0.10:
                    continue
                area = self.h * 1e4
                varios = list(np.linspace(f0, f1, 2 * max(1, math.ceil((f1 - f0) / 1.0)) + 1)[1::2])    # o meio de cada metro da faixa
                if self.caixas:                                # e o de cada pedaço entre as divisas das RPUs, que podem cair dentro dela
                    divisas = {v for r in self.regioes[d] for p in r.poligonos for v in (p.bounds[k], p.bounds[k + 2]) if f0 + 0.01 < v < f1 - 0.01}
                    pontos = sorted({f0, f1, *divisas})
                    varios += [(v + w) / 2 for v, w in zip(pontos, pontos[1:])]
                # as linhas da faixa que passam desta (uma quina que não a corta) também contam no cálculo
                juntas = [q, *(g for t in varios for g in self.linhas(d, t) if min(g.b.u, q.b.u) - max(g.a.u, q.a.u) > 0.5 * (q.b.u - q.a.u))]
                u0, u1 = min(g.a.u for g in juntas), max(g.b.u for g in juntas)
                calc, minimo = self._maximos(d, varios, self._amostras(u0, u1), area)
                cheia = (a1 - a0) / (f1 - f0) if self.caixas else 1.0      # o aço por metro é o da faixa toda, com o pedaço dentro da viga
                calc *= cheia
                bitola = None
                if self.caixas:                                # a complementar da nervurada (D-3102)
                    (phi, por_vao, ok), modulo = barras_por_vao(max(calc, minimo) * self.intereixo(d)), self.intereixo(d)
                    s, avisos = modulo / por_vao, [] if ok else [f"As = {max(calc, minimo):.2f} cm²/m não cabe"]

                    def bitola(i, f, varios=varios, por_vao=por_vao, modulo=modulo, maior=phi, cheia=cheia):
                        do_calculo, da_minima = self._maximos(d, varios, self._amostras(i, f), area)
                        pede = max(do_calculo * cheia, da_minima) * modulo
                        return min((b for b in BITOLAS_COMPLEMENTAR if por_vao * dm.area_barra(b) >= pede - 1e-9), default=maior)
                else:
                    phi, s, avisos = dm.escolher(max(calc, minimo, 0.01), S_MAX_CORRIDA, self.h * 1000 / 8, self.par, dm.INFERIOR)
                for av in avisos:
                    self._avisar(f"faixa maciça em {d}: {av}")
                falha = self._falha(d, varios, u0, u1)
                feitas = []
                ts = mr._linhas(f0, f1, s)
                if self.caixas:                                # o vão do módulo cheio de barras, também na faixa mais estreita que ele
                    n = math.ceil((f1 - f0) / s - 1e-6)
                    s = (f1 - f0) / n
                    ts = [f0 + (i + 0.5) * s for i in range(n)]
                    s = math.floor(s * 200 + 1e-6) / 200
                for t in ts:
                    for g in self.linhas(d, t):
                        if min(g.b.u, q.b.u) - max(g.a.u, q.a.u) > 0.5 * (q.b.u - q.a.u):
                            feitas.append((g, g.a.u - g.a.alem, g.b.u + g.b.alem, phi, 1, calc, minimo, falha))
                grupos = _grupos(feitas, s + 0.005, tolerancia=PONTA_IGUAL if self.caixas else 0.10)
                if self.caixas and grupos:
                    self._por_vaos(d, grupos, PAPEL_COMPLEMENTAR, s, bitola=bitola)
                for grupo in grupos:
                    if not self.caixas:
                        self._corridas(d, grupo, dm.INFERIOR, s, por_nervura=False)

    def _faces(self, d: str, t0: float, t1: float, u: float) -> tuple[float, float]:
        """A faixa [t0, t1] sem o que está dentro da viga paralela às barras."""
        o = "y" if d == "x" else "x"
        for a, b in cortar(self.por_direcao[d], o, u):
            if b <= t0 or a >= t1:
                continue
            pa, pb = self._ponta(o, u, a, True), self._ponta(o, u, b, False)
            meia = [p.apoio.b / 2 if p.apoio is not None and not p.apoio.livre else self.par.cobrimento for p in (pa, pb)]
            return max(t0, a + meia[0]), min(t1, b - meia[1])
        return t0, t1

    def _complementares(self, d: str) -> None:
        """Em cada fileira de cubetas, no maciço que a interrompe (faixa de pilares, capitel, contorno junto da viga): 3 barras retas por
        vão, de face a face das cubetas ou até a viga, com o que falta para a mínima da seção maciça e para o cálculo (D-3102)."""
        passo, area = self.intereixo(d), self.h * 1e4
        k = 1 if d == "x" else 0
        feitas = []
        for t0, t1 in self._fileiras(d):
            t = (t0 + t1) / 2
            cubetas = sorted((c[1 - k], c[3 - k]) for c in self.caixas if c[k] - 1e-3 < t < c[k + 2] + 1e-3)
            for q in self.linhas(d, t):
                us = [(q.a.u, q.a.u), *[c for c in cubetas if c[1] > q.a.u and c[0] < q.b.u], (q.b.u, q.b.u)]
                for (_x, e0), (e1, _y) in zip(us, us[1:]):
                    na_a, na_b = e0 == q.a.u, e1 == q.b.u
                    na_viga = sum(p.apoio.b / 2 for p, v in ((q.a, na_a), (q.b, na_b)) if v and not p.livre)
                    if na_viga and e1 - e0 - na_viga < MACICO_MINIMO / 2:                      # o maciço é a própria viga, que tem a armadura dela
                        continue
                    if e1 - e0 < max(MACICO_MINIMO, self.intereixo("y" if d == "x" else "x") / 2):              # é a nervura transversal
                        continue
                    a = e0 - q.a.alem if na_a else e0 + self.par.cobrimento
                    b = e1 + q.b.alem if na_b else e1 - self.par.cobrimento
                    calc, minimo = self._maximos(d, [t], self._amostras(e0, e1), area)
                    tem = max((dm.area_barra(p.bitola) * p.por_nervura for p in self.posicoes if p.por_nervura and p.direcao == d and p.face == dm.INFERIOR
                               and any(f.inicio[k] - 1e-3 <= t <= f.fim[k] + 1e-3 and f.eixo[0][1 - k] <= (e0 + e1) / 2 <= f.eixo[1][1 - k]
                                       for f in p.faixas)), default=0.0)
                    pede = max(max(calc, minimo) * passo - tem, 0.0)
                    phi, n, ok = barras_por_vao(pede)
                    if not ok:
                        self._avisar(f"faixa maciça em {d} a {t:.2f} m: faltam {pede:.2f} cm² entre as nervuras")
                    lin = Linha(t, q.a if na_a else Ponta(e0, 0.0, None), q.b if na_b else Ponta(e1, 0.0, None))
                    feitas.append((lin, a, b, phi, n, 0.0, pede / passo, self._falha(d, [t], e0, e1),
                                   not na_a and not na_b and e1 - e0 < 1.5 * self.intereixo("y" if d == "x" else "x") and calc * passo <= tem))
        for grupo in _grupos(feitas, passo, LINHAS_IGUAIS, PONTA_IGUAL):
            if len(grupo) == 1 and grupo[0][8]:                # uma cubeta cheia isolada (passagem de tubo): as nervuras a contornam
                continue
            n = grupo[0][4]
            antes = {id(f) for p in self.posicoes for f in p.faixas}
            self._por_vaos(d, [grupo], PAPEL_COMPLEMENTAR, passo / n)
            for p in [q for q in self.posicoes if q.papel == PAPEL_COMPLEMENTAR]:
                for f in p.faixas:
                    if id(f) not in antes:                     # a faixa conta as n barras de cada vão, da primeira à última
                        f.quantidade *= n
                        f.inicio, f.fim = ((*q[:k], q[k] + v * passo * (n - 1) / (2 * n), *q[k + 1:]) for q, v in ((f.inicio, -1), (f.fim, 1)))

    # --- negativas
    def negativas_nos_pilares(self) -> None:
        for pil in self.pilares:
            for d in ("x", "y"):
                self._no_pilar(d, pil)

    def _no_pilar(self, d: str, pil: "Pilar") -> None:
        k = 0 if d == "x" else 1
        uc, tc = pil.centro[k], pil.centro[1 - k]
        u0, u1, t0, t1 = pil.caixa[k], pil.caixa[k + 2], pil.caixa[1 - k], pil.caixa[3 - k]
        trechos = [q for t in (tc, t0 + 0.02, t1 - 0.02) for q in self.linhas(d, t) if q.a.u - 0.3 <= uc <= q.b.u + 0.3]
        regs = self._regioes_do_pilar(d, uc, tc)
        if not trechos or not regs:
            return
        linha = max(trechos, key=lambda q: q.b.u - q.a.u)
        # o total de cada faixa que passa pelo pilar (na divisa de duas, o das duas), no maior ponto da zona negativa que é dele
        total, falha = 0.0, False
        for r in regs:
            juntos = sum(1 for p in self._pilares_na(d, r) if abs(p.centro[k] - uc) < 1.0)
            a, b = self._janela(d, r, uc, (u0 - 0.1, u1 + 0.1))
            total += r.pico(r.sup, a, b) / max(juntos, 1)
            falha = falha or r.nao_coube("sup", a, b)
        antes, depois = self._vaos(d, pil, linha)
        if not pil.recebe_a_laje:
            if total / max(sum(r.em(r.largura, uc) for r in regs), 1e-6) < SEM_MOMENTO and not falha:
                return
            minimo = 0.0
        else:
            vaos = [v for v, balanco in (antes, depois) if v > 0.5 and not balanco] or [v for v, _b in (antes, depois) if v > 0.5]
            minimo = 0.00075 * self.h * (sum(vaos) / len(vaos) if vaos else 0.0) * 1e4                     # 19.3.3.2, cm²
        f0, f1 = t0 - 1.5 * self.h, t1 + 1.5 * self.h
        o = "y" if d == "x" else "x"
        for a, b in cortar(self.por_direcao[d], o, min(max(uc, linha.a.u + 0.02), linha.b.u - 0.02)):
            if a - 0.3 <= tc <= b + 0.3:
                if total < SEM_MOMENTO and pil.com_viga:       # só a mínima, na viga de borda: a largura que falta de fora vai para dentro
                    f0, f1 = min(f0, b - (f1 - f0)), max(f1, a + (f1 - f0))
                f0, f1 = max(f0, a + self.par.cobrimento), min(f1, b - self.par.cobrimento)
        if pil.recebe_a_laje:
            minimo = max(minimo, max(r.pico(r.rho_sup, u0 - 0.1, u1 + 0.1) for r in regs) * (f1 - f0) * self.h * 1e4)
        as_ = max(total, minimo)
        phi, n, ok = barras_no_pilar(as_, f1 - f0, self.op.bitolas_pilar, self.h * 1000 / 8)
        if not ok:
            self._avisar(f"{pil.nome}: {as_:.1f} cm² de negativo em {d} não cabem na faixa de {(f1 - f0) * 100:.0f} cm sobre o pilar "
                         "(20.3.2.6): aumente a altura, o capitel ou a protensão")
        lb = self.lb(phi)
        zonas = [z for r in regs if (z := r.zona(uc)) is not None]
        pontas = []
        for (vao, balanco), face, borda, sg in ((antes, u0, linha.a, -1), (depois, u1, linha.b, 1)):
            u = face + sg * max(vao / 6.0, lb)
            if balanco and pil.recebe_a_laje:                  # a barra vai até a borda livre
                u = borda.u
            for z in zonas:
                u = min(u, z[0] - self.h - lb) if sg < 0 else max(u, z[1] + self.h + lb)
            pontas.append(u)
        linhas_ = [float(t) for t in np.linspace(f0 + 0.05, f1 - 0.05, n)]
        s = linhas_[1] - linhas_[0] if n > 1 else 0.0
        self._barras_de_cima(dm.NEGATIVA_PILAR, d, linhas_, lambda _t: pontas, lambda _t: (u0, u1), phi, round(s, 3), f"{pil.nome}:{d}", 0.12,
                             so_minima=total <= 0.0 and not falha)
        self._camada(dm.NEGATIVA_PILAR, d, dm.SUPERIOR, phi, (f1 - f0) / n, total / (f1 - f0), minimo / (f1 - f0), lado=pil.nome, falha=falha)

    def _pilares_na(self, d: str, r: Regiao) -> list:
        """Os pilares com o centro dentro da faixa."""
        k = 0 if d == "x" else 1
        return [p for p in self.pilares if any(a <= p.centro[k] <= b for a, b in r.intervalos(p.centro[1 - k]))]

    def _regioes_do_pilar(self, d: str, uc: float, tc: float) -> list:
        """As faixas que contêm o centro do pilar; se nenhuma, a mais solicitada das que passam a menos de 30 cm."""
        p = _ponto(_pt(d, uc, tc))
        perto = [(min(q.distance(p) for q in r.poligonos), r) for r in self.regioes[d]]
        dentro = [r for v, r in perto if v < 1e-3]
        return dentro or sorted((r for v, r in perto if v < 0.30), key=lambda r: -r.por_metro(r.sup, uc))[:1]

    def _janela(self, d: str, r: Regiao, u: float, ao_menos: tuple) -> tuple[float, float]:
        """O trecho da zona negativa em volta de `u` que é do apoio em `u`: até o meio do vão para o próximo pilar da faixa."""
        k = 0 if d == "x" else 1
        z = r.zona(u) or ao_menos
        outros = [p.centro[k] for p in self._pilares_na(d, r) if abs(p.centro[k] - u) >= 1.0]
        lim0 = max(((v + u) / 2 for v in outros if v < u), default=-math.inf)
        lim1 = min(((v + u) / 2 for v in outros if v > u), default=math.inf)
        return min(ao_menos[0], max(z[0], lim0)), max(ao_menos[1], min(z[1], lim1))

    def _vaos(self, d: str, pil: "Pilar", linha: Linha) -> tuple[tuple, tuple]:
        """(vão livre, se é balanço) dos dois lados do pilar na direção `d`: até a face do próximo pilar ou o contorno. No
        balanço, até a borda livre."""
        k = 0 if d == "x" else 1
        uc = pil.centro[k]
        # o apoio seguinte está à frente da barra, e não de lado: de través, até metade da distância
        # e na mesma linha de laje, sem recorte entre os dois
        lados = (pil.caixa[1 - k] - 0.10, pil.caixa[1 - k] + 0.02, pil.caixa[3 - k] - 0.02, pil.caixa[3 - k] + 0.10)
        ate = [(linha.a.u, linha.b.u)] + [(q.a.u, q.b.u) for t in lados for q in self.linhas(d, t)
                                          if q.a.u - 0.3 <= pil.caixa[k + 2] and pil.caixa[k] <= q.b.u + 0.3]
        outros = [p for p in self.pilares if p is not pil and abs(p.centro[k] - uc) > 2 * abs(p.centro[1 - k] - pil.centro[1 - k])
                  and any(a - 0.3 <= p.centro[k] <= b + 0.3 for a, b in ate)]
        antes = max((p.caixa[k + 2] for p in outros if p.centro[k] < uc - 1.0), default=None)
        depois = min((p.caixa[k] for p in outros if p.centro[k] > uc + 1.0), default=None)
        balanco = [q.apoio is not None and q.livre and v <= BALANCO_MAX
                   for q, v in ((linha.a, pil.caixa[k] - linha.a.u), (linha.b, linha.b.u - pil.caixa[k + 2]))]
        a = pil.caixa[k] - (antes if antes is not None else linha.a.u)
        b = (depois if depois is not None else linha.b.u) - pil.caixa[k + 2]
        return (max(a, 0.0), antes is None and balanco[0]), (max(b, 0.0), depois is None and balanco[1])

    def _ate_o_contorno(self, d: str, linha: Linha, a: float, b: float, phi: float, dobrar: bool = True) -> tuple:
        """(a, b, pernas, retornos): a barra de cima entre as pontas da linha; na viga de borda desce, na borda livre faz o U (20.2) e o
        comprimento dentro da laje sobe ao submúltiplo da barra de usina."""
        lim = (linha.a.u - linha.a.alem, linha.b.u + linha.b.alem)
        baixo = am._cm(self.h - 2 * self.par.cobrimento)
        volta = am._cm(max(2 * self.h, self.lb(phi)))
        # a ponta a menos de meio metro do contorno vai até ele
        fim = [a <= lim[0] + 0.5, b >= lim[1] - 0.5]
        a, b = (lim[0] if fim[0] else a), (lim[1] if fim[1] else b)
        pernas, retornos = [0, 0], [0, 0]
        for i, p in enumerate((linha.a, linha.b)):
            if fim[i] and not p.continua:
                pernas[i] = baixo if p.livre else max(baixo, self.op.dobra_viga)
                if p.livre and p.apoio is not None:
                    retornos[i] = volta
        if not all(fim):
            soma = am._cm(b - a) + sum(pernas) + sum(retornos)
            extra = (am.submultiplo_usina(soma, 100) - soma) / 100 if self.op.submultiplo else 0.0
            if fim[0]:
                b = min(b + extra, lim[1])
            elif fim[1]:
                a = max(a - extra, lim[0])
            else:
                e = math.floor(extra * 50) / 100
                a, b = max(a - e, lim[0]), min(b + extra - e, lim[1])
        return a, b, tuple(pernas), tuple(retornos)

    def negativas_distribuidas(self) -> None:
        """Onde a região tem negativo de cálculo sem pilar nela, e sobre a viga entre duas protendidas."""
        for d in ("x", "y"):
            k = 0 if d == "x" else 1
            for r in self.regioes[d]:
                for z0, z1 in r.zonas():
                    if any(z0 - 0.6 <= p.centro[k] <= z1 + 0.6 for p in self._pilares_na(d, r)):
                        continue                                                    # concentrada no pilar
                    self._distribuida(d, r, z0, z1)
        for lado in self.c.lados:
            ap = lado.apoio
            if not (ap.viga_id and ap.vizinha_id in self.protendidas and self.lida.id < ap.vizinha_id):
                continue                                                            # uma vez só, na primeira das duas
            d = "x" if lado.sen("x") > lado.sen("y") else "y"
            t0, t1 = lado.ts(d)
            u, o = lado.u(d, (t0 + t1) / 2), "y" if d == "x" else "x"
            # as faixas das duas lajes que passam pela viga ou acabam nela
            chegam = []
            for r in self.todas[d]:
                for p in r.poligonos:
                    for v in (u - 0.05, u + 0.05):
                        chegam += [(max(a, t0), min(b, t1), v, r) for a, b in cortar(p, o, v) if min(b, t1) - max(a, t0) > 0.02]
            cortes = [t0]
            for t in sorted({q[0] for q in chegam} | {q[1] for q in chegam}):
                if t - cortes[-1] > LARGURA_MINIMA and t1 - t > LARGURA_MINIMA:
                    cortes.append(t)
            for c0, c1 in zip(cortes, [*cortes[1:], t1]):
                daqui = [(v, r) for a, b, v, r in chegam if min(b, c1) - max(a, c0) > 0.02]
                if daqui:
                    self._na_viga_interna(d, daqui, u, c0, c1, ap)

    def _as_distribuida(self, d: str, r: Regiao, us, calculo: bool = True) -> tuple[float, float]:
        densa = r.sup / np.maximum(r.largura, 1e-6)
        return (r.pico(densa, min(us), max(us)) if calculo else 0.0), self._minima_de_cima(d, r, min(us), max(us))

    def _minima_de_cima(self, d: str, r: Regiao, u0: float, u1: float) -> float:
        """cm²/m: a mínima da seção de cada estação, que é cheia junto dos apoios e em T no meio dos vãos."""
        if r.minima_sup is not None:                                            # nunca mais que a da seção cheia
            return min(r.pico(r.minima_sup, u0, u1), r.pico(r.rho_sup, u0, u1) * self.h * 1e4)
        return r.pico(r.rho_sup, u0, u1) * (self.area_t(d) / self.intereixo(d) if self.caixas else self.h * 1e4)

    def _distribuida(self, d: str, r: Regiao, z0: float, z1: float) -> None:
        us = self._amostras(z0, z1)
        calc, minimo = self._as_distribuida(d, r, us)
        um = max(us, key=lambda u: r.por_metro(r.sup, u))
        o = "y" if d == "x" else "x"
        for p in r.poligonos:
            for a, b in cortar(p.intersection(self.por_direcao[d]), o, um):
                if b - a < LARGURA_MINIMA:
                    continue
                linha = next((q for q in self.linhas(d, (a + b) / 2) if q.a.u - 1e-3 <= um <= q.b.u + 1e-3), None)
                if linha is None:
                    continue
                phi, s, avisos = self._escolher_negativo(max(calc, minimo))
                alem = self.h + self.lb(phi)
                encosta = [linha.a.u + 0.3 > z0 and not linha.a.livre, linha.b.u - 0.3 < z1 and not linha.b.livre]
                if any(encosta):                                       # o negativo da viga de borda cuida dele
                    continue
                self._lancar_distribuida(d, r.nome, a, b, z0 - alem, z1 + alem, (z0, z1), phi, s, calc, minimo, avisos, falha=r.nao_coube("sup", z0, z1))

    def _na_viga_interna(self, d: str, regs: list, u: float, t0: float, t1: float, ap) -> None:
        """`regs`: [(lado da viga, faixa)]. O cálculo é o maior dos dois lados, na zona negativa inteira que chega à viga, e a barra a cobre."""
        perto = (u - ap.b / 2 - 0.1, u + ap.b / 2 + 0.1)
        por_lado: dict = {}
        zonas, minimo, falha = [], 0.0, False
        for v, r in regs:
            a, b = self._janela(d, r, u, perto)
            com_pilar = any(a <= p.centro[0 if d == "x" else 1] <= b for p in self._pilares_na(d, r))
            c, m = self._as_distribuida(d, r, perto if com_pilar else (a, b))      # sobre o pilar da viga, o pico é das barras dele
            por_lado[v] = por_lado.get(v, 0.0) + c
            minimo, falha = max(minimo, m), falha or r.nao_coube("sup", a, b)
            z = r.zona(u)
            if z is not None and not com_pilar:
                k = 0 if d == "x" else 1
                ks = [p.bounds for p in r.poligonos]
                zonas.append((max(z[0], min(q[k] for q in ks)), min(z[1], max(q[k + 2] for q in ks))))
        calc = max(por_lado.values())
        phi, s, avisos = self._escolher_negativo(max(calc, minimo))
        linha = next((q for q in self.linhas(d, (t0 + t1) / 2) if min(abs(q.a.u - u), abs(q.b.u - u)) < 0.05), None)
        if linha is None:
            return
        deste = max(min(self.op.fracao_continuidade * (linha.b.u - linha.a.u), 2.0), self.lb(phi))
        alem = self.h + self.lb(phi)
        a = min([u - ap.b / 2 - deste, *(z[0] - alem for z in zonas)])
        b = max([u + ap.b / 2 + deste, *(z[1] + alem for z in zonas)])
        sobra = am.submultiplo_usina(am._cm(b - a), 100) / 100 - (b - a) if b - a < BARRA_MAX else 0.0
        self._lancar_distribuida(d, regs[0][1].nome, t0, t1, a - sobra / 2, b + sobra / 2, (u, u), phi, s, calc, minimo, avisos, livre=True, falha=falha)

    def _escolher_negativo(self, as_: float) -> tuple:
        par = replace(self.par, bitolas=tuple(b for b in self.par.bitolas if b >= BITOLA_NEGATIVA - 1e-9) or self.par.bitolas)
        phi, s, avisos = dm.escolher(max(as_, 0.01), 0.20, self.h * 1000 / 8, par, dm.SUPERIOR)
        return phi, min(s, S_MAX_NEGATIVA, 2 * self.h), avisos

    def _lancar_distribuida(self, d, nome, t0, t1, a, b, toca, phi, s, calc, minimo, avisos, livre: bool = False, falha: bool = False) -> None:
        self._barras_de_cima(PAPEL_APOIO, d, _ao_longo(t0, t1, s), lambda _t: (a, b), lambda _t: toca, phi, s, nome, livre=livre,
                             so_minima=calc <= 0.0 and not falha)
        self._camada(PAPEL_APOIO, d, dm.SUPERIOR, phi, s, calc, minimo, lado=nome, avisos=avisos, falha=falha)

    def _barras_de_cima(self, papel, d, ts: list, pontas, toca, phi, s, chave, onde: float = 0.25, livre: bool = False,
                         so_minima: bool = False) -> None:
        """As barras de cima nas coordenadas `ts`: `pontas(t)` = até onde a barra quer ir, cortada no contorno e nos furos da linha dela;
        `toca(t)` = o apoio (u0, u1) que a barra tem de alcançar. Vizinhas iguais ficam numa faixa só; `livre`: sem contorno (a barra que
        passa sobre a viga para a outra protendida)."""
        feitas: list = []
        for t in ts:
            u0, u1 = toca(t)
            if livre:
                linhas = [q for q in self._livres_dos_furos(d, t) if q.a.u <= u1 + 0.3 and q.b.u >= u0 - 0.3]
            else:
                linhas = [q for q in self.linhas(d, t) if q.a.u <= u1 + 0.3 and q.b.u >= u0 - 0.3]
            if papel == dm.NEGATIVA_PILAR and len(linhas) == 2:             # a laje dos dois lados do pilar: a barra passa direto sobre ele
                p, q = sorted(linhas, key=lambda q: q.a.u)
                if u0 - 0.05 <= p.b.u and q.a.u <= u1 + 0.05 and all(
                        self._recebida(d, float(v), t) for v in np.linspace(p.b.u, q.a.u, 9)):              # sem poço entre as duas
                    linhas = [Linha(t, p.a, q.b)]
            for q in linhas:
                a, b = pontas(t)
                if min(b, q.b.u) - max(a, q.a.u) < BARRA_MINIMA / 2:
                    continue
                feitas.append((t, *self._ate_o_contorno(d, q, a, b, phi)))
        grupos: list = []
        for q in feitas:
            g = next((g for g in grupos if g[-1][3:] == q[3:] and 0 < q[0] - g[-1][0] <= 1.1 * s + 1e-6
                      and abs(q[1] - g[-1][1]) + abs(q[2] - g[-1][2]) < 0.10 and abs((q[2] - q[1]) - (g[0][2] - g[0][1])) < 0.02), None)
            if g is None:
                grupos.append([q])
            else:
                g.append(q)
        for g in self._sem_isoladas(d, grupos, pontas, s):
            self.de_cima[d].append(DeCima(g[0][0] - s / 2, g[-1][0] + s / 2, max(q[1] for q in g), min(q[2] for q in g),
                                          dm.area_barra(phi) / s if s else 0.0, s, tuple(bool(v) for v in g[0][4])))
            t, a, b, pernas, retornos = g[min(len(g) - 1, round(0.6 * (len(g) - 1)))]
            m = a + onde * (b - a)
            anda = max(abs(q[1] - a) for q in g) > 0.02
            faixa = am.Faixa([_pt(d, a, t), _pt(d, b, t)], _pt(d, m, g[0][0]), _pt(d, m, g[-1][0]), len(g), "", d, chave, parcial=True,
                             barras=tuple(q[:3] for q in g) if anda else ())
            if so_minima:
                self.minimas.add(id(faixa))
            self._por(am.PosicaoLaje(0, papel, dm.SUPERIOR, d, phi, s, [pernas[0], am._cm(b - a), pernas[1]], [faixa], retornos=retornos))

    def _sem_isoladas(self, d: str, grupos: list, pontas, s: float) -> list:
        """A barra que sobrou sozinha ao lado de uma faixa igual entra nela: com as pontas da faixa, quando cabem na linha dela; ou, numa
        faixa de 10 ou mais que a cobre, com as da faixa um pouco mais juntas (o mesmo número de barras)."""
        for g in sorted((g for g in grupos if len(g) == 1), key=lambda g: g[0][0]):
            t, a, b = g[0][:3]
            for h in sorted((h for h in grupos if len(h) > 1 and h is not g), key=lambda h: -len(h)):
                fim = h[0] if t < h[0][0] else h[-1]
                if not 0 < min(abs(t - h[0][0]), abs(t - h[-1][0])) <= 1.1 * s + 1e-6 or min(b, fim[2]) - max(a, fim[1]) < 0.5 * (b - a):
                    continue
                # até onde a barra sozinha tem de ir, sem o que ela passa para fechar o comprimento de usina, e com as dobras dela
                a0, b0 = pontas(t)
                folga = [0.20 if fim[3][i] and g[0][3][i] else 0.05 for i in (0, 1)]        # as duas dobram no apoio, a menos do recuo do contorno
                cobre = (fim[1] <= max(a, a0) + folga[0] and fim[2] >= min(b, b0) - folga[1]
                         and all(x >= y for m in (3, 4) for x, y in zip(fim[m], g[0][m])))
                cabe = next((q for q in self.linhas(d, t) if q.a.u - q.a.alem - 0.05 <= fim[1] and fim[2] <= q.b.u + q.b.alem + 0.05), None)
                if cabe is not None and cobre:
                    nova = (t, *fim[1:])
                    h.insert(0, nova) if t < h[0][0] else h.append(nova)
                elif len(h) >= 10 and cobre and all(abs(q[1] - fim[1]) + abs(q[2] - fim[2]) < 0.02 for q in h):
                    h[:] = [(float(v), *fim[1:]) for v in np.linspace(h[0][0], h[-1][0], len(h) + 1)]
                else:
                    continue
                grupos = [q for q in grupos if q is not g]
                break
        return grupos

    def _livres_dos_furos(self, d: str, t: float) -> list:
        """A linha sem o contorno da laje, cortada nos furos maiores que `FURO_DESVIO` desta e das outras protendidas."""
        k = 1 if d == "x" else 0
        cortes = []
        for f in (*self.furos, *self.furos_vizinhos):
            v = [p[k] for p in f]
            if max(v) - min(v) > FURO_DESVIO and min(v) < t < max(v):
                cortes += cortar(_poligono(f), d, t)
        us, saida = -1e6, []
        for a, b in [*sorted(cortes), (1e6, 1e6)]:
            if a > us:
                saida.append(Linha(t, Ponta(us, -self.par.cobrimento if us > -1e6 else 0.0, None), Ponta(a, -self.par.cobrimento if a < 1e6 else 0.0, None)))
            us = max(us, b)
        return saida

    def negativas_de_borda(self) -> None:
        """19.3.3.2: sobre a viga de borda sem continuidade com outra protendida, até 0,15 do vão além da face, com o cálculo da RPU na ponta
        quando não há pilar que o receba."""
        for lado in self.c.lados:
            ap = lado.apoio
            if not ap.viga_id or ap.vizinha_id in self.protendidas or lado.comprimento < LARGURA_MINIMA:
                continue
            for d in ("x", "y"):
                if lado.sen(d) < mr.SEN_DUAS + 1e-6 or not self.regioes[d]:
                    continue
                self._na_borda(d, lado)

    def _na_borda(self, d: str, lado: mr.Lado) -> None:
        t0, t1 = lado.ts(d)
        inicio = lado.nome(d).endswith("0")
        u = lado.u(d, (t0 + t1) / 2)
        f0, f1 = self._faces(d, t0, t1, u + (0.05 if inicio else -0.05))
        linha = next((q for q in self.linhas(d, (t0 + t1) / 2) if abs((q.a if inicio else q.b).u - u) < 0.05), None)
        if linha is None or f1 - f0 < 0.10:
            return
        k = 0 if d == "x" else 1
        ap = lado.apoio_na(d)
        dentro = u + ap.b / 2 if inicio else u - ap.b / 2
        us = [dentro + (1 if inicio else -1) * v for v in (0.0, 0.1, 0.2, 0.3)]
        area = self.area_t(d) / self.intereixo(d) if self.caixas else self.h * 1e4
        ts = self._amostras(f0 + 0.02, f1 - 0.02) if f1 - f0 > 0.1 else [(f0 + f1) / 2]
        com_pilar = [p for p in self.pilares if abs(p.centro[k] - u) < 0.6]
        from estructo.vigas.parametros import rho_min_tabela
        minimo = self.par.minima_borda * rho_min_tabela(self.par.fck) * area
        calc, falha, zonas = 0.0, False, []
        for r in self.regioes[d]:
            passam = [t for t in ts if any(a - 1e-3 <= us[0] <= b + 1e-3 for a, b in r.intervalos(t))]
            na_faixa = self._pilares_na(d, r)
            if not passam or any(p in com_pilar for p in na_faixa):                          # o pilar da borda recebe
                continue
            a, b = self._janela(d, r, dentro, (min(us), max(us)))
            z = r.zona(dentro)
            if z is None or any(z[0] - 0.6 <= p.centro[k] <= z[1] + 0.6 for p in na_faixa):    # a zona é do pilar de dentro
                a, b, z = min(us), max(us), None
            calc = max(calc, r.pico(r.sup / np.maximum(r.largura, 1e-6), a, b))
            falha = falha or r.nao_coube("sup", a, b)
            zonas += [z] if z is not None else []
        if calc < SEM_MOMENTO:
            calc = 0.0
        phi, s, avisos = self._escolher_negativo(max(calc, minimo))
        vao = min([abs(p.centro[k] - u) for p in self.pilares if abs(p.centro[k] - u) > 1.0 and t0 - 1.0 <= p.centro[1 - k] <= t1 + 1.0
                   and (p.centro[k] > u) == inicio] + [linha.b.u - linha.a.u])
        alem = max(VAO_BORDA * vao, self.lb(phi))
        for z in zonas:
            alem = max(alem, (z[1] - dentro if inicio else dentro - z[0]) + self.h + self.lb(phi))

        def pontas(t):
            v = lado.u(d, t)
            return (v - 1.0, v + dentro - u + alem) if inicio else (v + dentro - u - alem, v + 1.0)

        todas = _ao_longo(f0, f1, s)
        faltam = set(self._sem_barra_de_cima(d, todas, dentro, max(calc, minimo)))
        if calc > 0.0:                                     # o aço do pilar é o da faixa dele: na vizinha, o cálculo dela entra inteiro
            do_pilar = [r for r in self.regioes[d] if any(p in com_pilar for p in self._pilares_na(d, r))]
            faltam |= {t for t in todas if not any(a - 1e-3 <= us[0] <= b + 1e-3 for r in do_pilar for a, b in r.intervalos(t))}
        ts = [t for t in todas if t in faltam]
        self._barras_de_cima(PAPEL_BORDA, d, ts, pontas, lambda t: (lado.u(d, t),) * 2, phi, s, lado.nome(d), so_minima=calc <= 0.0)
        self._camada(PAPEL_BORDA, d, dm.SUPERIOR, phi, s, calc, minimo, lado=lado.nome(d), avisos=avisos, falha=falha)

    def _sem_barra_de_cima(self, d: str, ts: list, u: float, as_: float, ate: float | None = None) -> list:
        """As coordenadas `ts` onde nenhuma barra de cima já lançada passa por `u` com `as_` cm²/m (as do pilar bastam na faixa dele) e, se
        `ate` é dado (a borda livre do balanço), chega até lá."""
        us = [u] if ate is None else [u, ate + (0.15 if ate < u else -0.15)]
        return [t for t in ts if not any(q.t0 <= t <= q.t1 and all(q.a - 0.05 <= v <= q.b + 0.05 for v in us) and q.densidade >= as_ - 1e-6
                                         for q in self.de_cima[d])]

    def negativas_sobre_as_vigas(self) -> None:
        """A mínima de cima (Tabela 19.1) onde a mesma laje passa por cima de uma viga e ao longo do balanço, sobre a linha de vigas e
        pilares que o sustenta, mesmo que a protensão baste no ELU (D-3103). Na faixa dos pilares, e onde o cálculo já pôs barras, valem
        as que estão lá."""
        for lado in self.c.lados:
            if lado.apoio.livre and lado.reto and lado.comprimento >= LARGURA_MINIMA:
                d = "x" if lado.sen("x") > lado.sen("y") else "y"
                u = self._apoio_do_balanco(d, lado)
                if u is not None:
                    self._sobre_o_apoio(d, u, u, *lado.ts(d), lado.u(d, 0.0), "balanço")
        for v in self.vigas:
            for d, u, t0, t1 in self._trechos_internos(v) + self._trechos_na_borda_livre(v):
                self._sobre_o_apoio(d, u - v.b / 2, u + v.b / 2, t0, t1, None, v.nome)

    def _apoio_do_balanco(self, d: str, lado: mr.Lado) -> float | None:
        """A coordenada da linha de vigas e pilares paralela à borda livre, a até `BALANCO_MAX` dela: a face de dentro da viga ou a de fora
        do pilar, a que estiver mais longe da borda. None se ela não acompanha pelo menos metade da borda (dois pilares contam)."""
        k = 0 if d == "x" else 1
        borda, sg = lado.u(d, 0.0), 1 if lado.nome(d).endswith("0") else -1
        t0, t1 = lado.ts(d)
        faces, cobre, pilares = [], 0.0, 0
        for v in self.vigas:
            for e, u, a, b in self._trechos_internos(v):
                comum = min(b, t1) - max(a, t0)
                if e == d and comum > 0 and 0.0 < (u - borda) * sg - v.b / 2 <= BALANCO_MAX:
                    faces.append(u + sg * v.b / 2)
                    cobre += comum
        for p in self.pilares:
            a, b = p.caixa[1 - k], p.caixa[3 - k]
            face = p.caixa[k] if sg > 0 else p.caixa[k + 2]
            if min(b, t1) - max(a, t0) > 0 and MACICO_MINIMO < (face - borda) * sg <= BALANCO_MAX:
                faces.append(face)
                cobre += min(b, t1) - max(a, t0)
                pilares += 1
        if not faces or (pilares < 2 and cobre < 0.5 * (t1 - t0)):
            return None
        return max(faces) if sg > 0 else min(faces)

    def _trechos_na_borda_livre(self, viga) -> list:
        """Como `_trechos_internos`, dos trechos da viga por baixo de uma borda que o contorno deixa livre (a laje passa um pouco do eixo)."""
        saida = []
        for d, u, a, b in self._trechos_ortogonais(viga):
            for lado in self.c.lados:
                if not lado.apoio.livre or lado.sen(d) < 0.98:
                    continue
                t0, t1 = lado.ts(d)
                i, j = max(a, t0), min(b, t1)
                if j - i > BARRA_MINIMA and abs(lado.u(d, (i + j) / 2) - u) <= viga.b / 2 + 0.10:
                    saida.append((d, u, i, j))
        return saida

    @staticmethod
    def _trechos_ortogonais(viga) -> list:
        """[(direção de través, u do eixo, t0, t1)] dos trechos da viga paralelos a x ou a y."""
        saida = []
        pts = [tuple(map(float, q[:2])) for q in viga.pontos]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if not viga.b or min(abs(x1 - x0), abs(y1 - y0)) > 0.05 * max(abs(x1 - x0), abs(y1 - y0), 1e-6):
                continue
            d = "x" if abs(x1 - x0) < abs(y1 - y0) else "y"
            u, (a, b) = ((x0 + x1) / 2, sorted((y0, y1))) if d == "x" else ((y0 + y1) / 2, sorted((x0, x1)))
            if saida and saida[-1][:2] == (d, u) and max(a, saida[-1][2]) <= min(b, saida[-1][3]) + 1e-6:      # o mesmo trecho reto
                saida[-1] = (d, u, min(a, saida[-1][2]), max(b, saida[-1][3]))
            else:
                saida.append((d, u, a, b))
        return saida

    def _trechos_internos(self, viga) -> list:
        """Os trechos ortogonais da viga com esta laje dos dois lados."""
        saida, fora = [], viga.b / 2 + 0.10
        for d, u, a, b in self._trechos_ortogonais(viga):
            o = "y" if d == "x" else "x"
            for p0, p1 in cortar(self.por_direcao[d], o, u - fora):
                for q0, q1 in cortar(self.por_direcao[d], o, u + fora):
                    i, j = max(a, p0, q0), min(b, p1, q1)
                    if j - i > BARRA_MINIMA:
                        saida.append((d, u, i, j))
        return saida

    def _sobre_o_apoio(self, d: str, u0: float, u1: float, t0: float, t1: float, borda: float | None, nome: str) -> None:
        """A mínima distribuída entre `t0` e `t1` sobre o apoio de `u0` a `u1`: 1/6 do vão além de cada face, como no pilar
        (20.3.2.6); no balanço, até a `borda` livre."""
        us = (u0 - 0.1, u1 + 0.1)
        o = "y" if d == "x" else "x"
        u = (u0 + u1) / 2
        regs = [r for r in self.regioes[d] if any(min(b, t1) - max(a, t0) > 0.02 for p in r.poligonos for a, b in cortar(p, o, u))]
        if not regs:                                       # nenhuma faixa passa pelo eixo da viga: vale a mais perto
            m = _ponto(_pt(d, u, (t0 + t1) / 2))
            regs = [min(self.regioes[d], key=lambda r: min(p.distance(m) for p in r.poligonos))]
        minimo = max(self._minima_de_cima(d, r, *us) for r in regs)
        phi, s, avisos = self._escolher_negativo(minimo)
        k = 0 if d == "x" else 1
        perto = [p.centro[k] for p in self.pilares if t0 - 1.0 <= p.centro[1 - k] <= t1 + 1.0]

        def pontas(t):
            q = next((q for q in self.linhas(d, t) if q.a.u - 0.05 <= u <= q.b.u + 0.05), None)
            if q is None:
                return u, u
            lb = self.lb(phi)
            vaos = (min([u0 - q.a.u] + [u0 - v for v in perto if v < u0 - 1.0]), min([q.b.u - u1] + [v - u1 for v in perto if v > u1 + 1.0]))
            a, b = (max(v / 6.0, lb) for v in vaos)
            a, b = u0 - a, u1 + b
            if borda is not None:
                a, b = (borda, b) if borda < u else (a, borda)
            return a, b

        f0, f1 = self._faces(d, t0, t1, u)
        ts = self._sem_barra_de_cima(d, _ao_longo(f0, f1, s), u, minimo, borda)
        if ts:
            self._barras_de_cima(PAPEL_APOIO, d, ts, pontas, lambda _t: (u0, u1), phi, s, nome, so_minima=True)
            self._camada(PAPEL_APOIO, d, dm.SUPERIOR, phi, s, 0.0, minimo, lado=nome, avisos=avisos)

    def dispensar_repetidas(self) -> None:
        """Tira a faixa de barras de cima que está lá só pela mínima e que outras cobrem inteira, com pelo menos o mesmo aço por metro e
        nas mesmas pontas (D-3103). A que tem aço de cálculo só sai por outra que ainda não leva cálculo nenhum."""
        def barras(p, f):
            k = 0 if p.direcao == "x" else 1
            if f.barras:
                return [tuple(q) for q in f.barras]
            a, b = sorted(q[k] for q in f.eixo)
            return [(float(t), a, b) for t in np.linspace(f.inicio[1 - k], f.fim[1 - k], f.quantidade)]

        def cobre(q, c, s):
            return min(v[0] for v in c) - s / 2 <= q[0] <= max(v[0] for v in c) + s / 2 and any(
                abs(v[0] - q[0]) <= s / 2 + 1e-6 and v[1] <= q[1] + 0.05 and v[2] >= q[2] - 0.05 for v in c)

        todas = [(p, f, barras(p, f), dm.area_barra(p.bitola) / p.espacamento) for p in self.posicoes
                 if p.papel in (dm.NEGATIVA_PILAR, PAPEL_APOIO, PAPEL_BORDA) and p.espacamento for f in p.faixas]
        fora: set = set()
        for i in sorted(range(len(todas)), key=lambda i: (todas[i][3], len(todas[i][2]))):
            p, f, bs, dens = todas[i]
            so_minima = id(f) in self.minimas
            maiores = [(q[2], q[0].espacamento, id(q[1])) for j, q in enumerate(todas)
                       if j != i and j not in fora and q[0].direcao == p.direcao and q[3] >= dens - 1e-6 and (so_minima or id(q[1]) in self.minimas)]
            usadas = [next((g for c, s, g in maiores if cobre(b, c, s)), None) for b in bs]
            if None not in usadas:
                fora.add(i)
                if not so_minima:                          # as que ficam passam a levar o cálculo desta
                    self.minimas -= set(usadas)
        tirar = {id(todas[i][1]) for i in fora}
        for p in self.posicoes:
            p.faixas = [f for f in p.faixas if id(f) not in tirar]
        self.posicoes = [p for p in self.posicoes if p.faixas]

    def _sem_u_repetido(self, p: am.PosicaoLaje, lado: mr.Lado) -> am.PosicaoLaje | None:
        """O U da borda livre só onde nenhuma barra de cima já faz o U nela, a até 20 cm uma da outra (20.2)."""
        if p.papel != am.PAPEL_U_BORDA_LIVRE:
            return p
        d, i = p.direcao, 0 if lado.nome(p.direcao).endswith("0") else 1
        k = 0 if d == "x" else 1
        ja = [q for q in self.de_cima[d] if q.retornos[i] and 0 < q.s <= 0.20 + 1e-6]
        faixas = []
        for f in p.faixas:
            ts = [float(q[0]) for q in f.barras] or [float(t) for t in np.linspace(f.inicio[1 - k], f.fim[1 - k], f.quantidade)]
            livres = [t for t in ts if not any(q.t0 <= t <= q.t1 and abs((q.a, q.b)[i] - lado.u(d, t)) < 0.15 for q in ja)]
            if len(livres) == len(ts):
                faixas.append(f)
                continue
            passo = abs(ts[1] - ts[0]) if len(ts) > 1 else 0.0
            grupos: list = []
            for t in livres:
                if grupos and abs(t - grupos[-1][-1]) <= 1.01 * passo:
                    grupos[-1].append(t)
                else:
                    grupos.append([t])
            for g in grupos:
                m = g[len(g) // 2]
                anda = lado.u(d, m) - lado.u(d, f.eixo[0][1 - k])
                faixas.append(replace(f, eixo=[_pt(d, q[k] + anda, m) for q in f.eixo], inicio=_pt(d, f.inicio[k], g[0]),
                                      fim=_pt(d, f.fim[k], g[-1]), quantidade=len(g), barras=tuple(q for q in f.barras if q[0] in g)))
        return replace(p, faixas=faixas) if faixas else None

    def bordas_livres(self, painel) -> None:
        """O U e as 2 barras de canto (20.2, figura 20.1) nos lados sem viga e sem pilar, com ø 8 c/20 (hipótese D-3100)."""
        avisos, posicoes = [], []
        for lado in self.c.lados:
            if not lado.apoio.livre or lado.comprimento < LARGURA_MINIMA:
                continue
            d = "x" if lado.sen("x") >= lado.sen("y") else "y"
            cam = dm.Camada(dm.INFERIOR, d, dm.INFERIOR, bitola=8.0, espacamento=0.20, d=self.h - self.par.cobrimento)
            sub = mr._painel_do_lado(painel, self.c, lado, d, 0.3)
            arm = am.ArmacaoLaje(painel, None)
            mr._borda_livre(arm, sub, lado, cam, self.par, self.op.retorno_h, mr._limites_do_lado(self.c, lado, d, getattr(sub, lado.nome(d))))
            avisos += arm.avisos
            posicoes += [q for p in arm.posicoes if (q := self._sem_u_repetido(p, lado)) is not None]
        self.avisos += [a for a in dict.fromkeys(avisos) if a not in self.avisos]
        for p in posicoes:
            self._emendar_reta(p)

    # --- furos
    def _furos_grandes(self) -> list:
        """[(polígono, caixa)] dos furos que cortam barras."""
        saida = []
        for f in self.furos:
            caixa = (min(p[0] for p in f), min(p[1] for p in f), max(p[0] for p in f), max(p[1] for p in f))
            if max(caixa[2] - caixa[0], caixa[3] - caixa[1]) > FURO_DESVIO:
                saida.append((_poligono(f), caixa))
        return saida

    def _recebida(self, d: str, u: float, t: float) -> bool:
        """Se há pilar ou viga no ponto: a barra que acaba aí é recebida por eles (a parede do poço do núcleo)."""
        return self.recebem is not None and self.recebem.distance(_ponto(_pt(d, u, t))) < 0.005

    def _cortadas(self, d: str, face: str, furo) -> tuple[float, float]:
        """(cm² das barras em `d` que acabam na borda do `furo` (polígono), fora as recebidas por pilar ou viga; a bitola maior delas): do
        lado do furo em que há mais aço."""
        k = 0 if d == "x" else 1
        limites = furo.bounds
        area, maior = [0.0, 0.0], 0.0
        for p in self.posicoes:
            if p.direcao != d or p.face != face or p.papel in (am.PAPEL_U_BORDA_LIVRE, am.PAPEL_BORDA_LIVRE, fu.PAPEL_REFORCO):
                continue
            for fx in p.faixas:
                a, b = sorted((fx.eixo[0][k], fx.eixo[1][k]))
                for t, i, j in fx.barras or [(t, a, b) for t in fu.posicoes_na_faixa(fx)]:
                    if not limites[1 - k] < t < limites[3 - k]:
                        continue
                    for u0, u1 in cortar(furo, d, t):
                        for lado, (ponta, borda) in enumerate(((j, u0), (i, u1))):
                            if abs(ponta - borda) < self.par.cobrimento + 0.02 and not self._recebida(d, ponta, t):
                                area[lado] += dm.area_barra(p.bitola) * max(p.por_nervura, 1)
                                maior = max(maior, p.bitola)
        return max(area), maior

    def reforcos_dos_furos(self) -> None:
        """O furo maior que `FURO_DESVIO`: de cada lado dele, na mesma direção e face, metade do aço das barras cortadas (hipótese D-508), pelo
        menos 2 barras, a cada 5 cm no concreto cheio (fora das cubetas) mais perto, passando ℓb (pelo menos 50 cm) além das faces; do lado
        sem laje, tudo vai para o outro. As faces do furo levam o U e as 2 barras da borda livre (20.2)."""
        furos = self._furos_grandes()
        cortes = [(furo, d, face, *self._cortadas(d, face, poligono)) for poligono, furo in furos for d in ("x", "y") for face in (dm.INFERIOR, dm.SUPERIOR)]
        for furo, d, face, area, phi in cortes:
            if area > 0.0:
                self._reforcar(furo, d, face, area, phi)
        for _poligono_do_furo, furo in furos:
            for d in ("x", "y"):
                self._faces_do_furo(furo, d)

    def _reforcar(self, furo: tuple, d: str, face: str, area: float, phi: float) -> None:
        k = 0 if d == "x" else 1
        (u0, u1), (t0, t1) = (furo[k], furo[k + 2]), (furo[1 - k], furo[3 - k])
        ext = max(self.lb(phi) if face == dm.SUPERIOR else lb_reta(self.par.fck, phi, self.par.fyk), fu.ALEM_DA_FACE)
        recuo = self.par.cobrimento + phi / 2000
        livres = [self._lugares(d, base, sinal, u0, u1, ext) for base, sinal in ((t0 - recuo, -1.0), (t1 + recuo, 1.0))]
        lados = [v for v in livres if v]
        onde = f"furo de {(furo[2] - furo[0]) * 100:.0f} × {(furo[3] - furo[1]) * 100:.0f} cm"
        nome = "de baixo" if face == dm.INFERIOR else "de cima"
        n = max(2, math.ceil(area / max(len(lados), 1) / dm.area_barra(phi) - 1e-9))
        if not lados or any(len(v) < n for v in lados):
            self._avisar(f"{onde}: não há lugar no concreto cheio ao lado dele para {n} ø{phi:g} {nome} em {d}: reveja o furo, a viga ou as cubetas")
        curtas = 0
        for v in lados:
            v = sorted(v[:n])
            curtas += sum(u0 - a < ext - 0.02 or b - u1 < ext - 0.02 for _t, a, b in v)
            grupo: list = []
            for q in [*v, None]:
                if grupo and (q is None or q[0] - grupo[-1][0] > fu.ESPACAMENTO_REFORCO + 1e-6 or abs(q[1] - grupo[0][1]) + abs(q[2] - grupo[0][2]) > 0.02):
                    (_t, a, b), meio = grupo[0], (grupo[0][0] + grupo[-1][0]) / 2
                    m = a + 0.2 * (b - a)
                    fx = am.Faixa([_pt(d, a, meio), _pt(d, b, meio)], _pt(d, m, grupo[0][0]), _pt(d, m, grupo[-1][0]), len(grupo), "", d,
                                  f"furo:{face}:{d}", parcial=True)
                    fx.do_furo = True
                    acima = meio > (t0 + t1) / 2                                    # a chamada do lado de fora do furo e no pedaço além dele, em cata-vento
                    fx.lado_do_furo = 1.0 if acima else -1.0
                    alto = acima == (d == "y")
                    fx.fracao_chamada = (((u1 + b) if alto else (a + u0)) / 2 - a) / (b - a)
                    p0, p1 = self._dobras_do_reforco(d, grupo[0][0], a, b)
                    self._por(am.PosicaoLaje(0, fu.PAPEL_REFORCO, face, d, phi, fu.ESPACAMENTO_REFORCO, [p0, am._cm(b - a), p1], [fx]))
                    grupo = []
                if q is not None:
                    grupo.append(q)
        if curtas:
            self._avisar(f"{onde}: o contorno limita o comprimento do reforço {nome} em {d} além da face (menos de {ext * 100:.0f} cm)")

    def _lugares(self, d: str, base: float, sinal: float, u0: float, u1: float, ext: float) -> list:
        """[(t, a, b)] das barras possíveis ao lado do furo, da mais perto para a mais longe, até `ALCANCE_REFORCO`."""
        k, folga = (0 if d == "x" else 1), COBRE_CUBETA
        saida = []
        for i in range(round(ALCANCE_REFORCO / fu.ESPACAMENTO_REFORCO) + 1):
            t = base + sinal * i * fu.ESPACAMENTO_REFORCO
            q = next((q for q in self.linhas(d, t) if q.a.u <= u0 + 0.01 and q.b.u >= u1 - 0.01), None)
            if q is None or not self._fora_das_vigas(d, t, (max(q.a.u, u0) + 0.01, (u0 + u1) / 2, min(q.b.u, u1) - 0.01)):
                continue
            a, b = max(u0 - ext, q.a.u - q.a.alem), min(u1 + ext, q.b.u + q.b.alem)
            if not any(c[1 - k] - folga < t < c[3 - k] + folga and c[k] < b and c[k + 2] > a for c in self.caixas):
                saida.append((t, a, b))
        return saida

    def _dobras_do_reforco(self, d: str, t: float, a: float, b: float) -> list:
        """cm: a ponta que chega à viga do contorno dobra nela, como as barras corridas."""
        alto = am._cm(self.h - 2 * self.par.cobrimento)
        q = next(q for q in self.linhas(d, t) if q.a.u <= (a + b) / 2 <= q.b.u)
        fim = (abs(a - q.a.u + q.a.alem) < 0.01, abs(b - q.b.u - q.b.alem) < 0.01)
        return [alto if f and p.apoio is not None and not p.livre and not p.continua else 0 for f, p in zip(fim, (q.a, q.b))]

    def _fora_das_vigas(self, d: str, t: float, us) -> bool:
        """Se a barra em `t` fica fora das vigas do contorno paralelas a ela, com o cobrimento."""
        o, c = ("y" if d == "x" else "x"), self.par.cobrimento
        for u in us:
            for a, b in cortar(self.poligono, o, u):
                if a - 1e-6 <= t <= b + 1e-6:
                    pontas = (self._ponta(o, u, a, True), self._ponta(o, u, b, False))
                    folga = [c + (p.apoio.b / 2 if p.apoio is not None and not p.apoio.livre else 0.0) for p in pontas]
                    if t < a + folga[0] - 1e-6 or t > b - folga[1] + 1e-6:
                        return False
        return True

    def _faces_do_furo(self, furo: tuple, d: str) -> None:
        """O U perpendicular às faces em `d` e as 2 barras delas, com ø 8 c/20 como na borda livre."""
        k, o = (0, "y") if d == "x" else (1, "x")
        (u0, u1), (t0, t1) = (furo[k], furo[k + 2]), (furo[1 - k], furo[3 - k])
        cob, h, phi, s = self.par.cobrimento, self.h, 8.0, 0.20
        lb = lb_reta(self.par.fck, phi, self.par.fyk)
        aba, perna, meio = am._cm(max(self.op.retorno_h * h, lb)), am._cm(h - 2 * cob), (t0 + t1) / 2
        n = ds.quantidade(max(t1 - t0 - s, 0.0), s) if t1 - t0 > s + 1e-9 else 1
        p0, p1 = (t0 + s / 2, t1 - s / 2) if n > 1 else (meio, meio)
        for lado, ponta, trechos, retornos in ((f"{d}1", u0 - cob, [0, aba, perna], (0, aba)), (f"{d}0", u1 + cob, [perna, aba, 0], (aba, 0))):
            a, b = (ponta - aba / 100, ponta) if lado.endswith("1") else (ponta, ponta + aba / 100)
            fora = u0 - 0.05 if lado.endswith("1") else u1 + 0.05
            tem_laje = any(q.a.u <= a + 1e-6 and q.b.u >= b - 1e-6 + (-cob if lado.endswith("0") else 0.0) for q in self.linhas(d, meio))
            if not tem_laje or self._recebida(d, fora, meio):
                continue
            fx = am.Faixa([_pt(d, a, meio), _pt(d, b, meio)], _pt(d, (a + b) / 2, p0), _pt(d, (a + b) / 2, p1), n, lado, d, f"furo:{lado}", parcial=True)
            fx.do_furo = fx.face_do_furo = True
            self._por(am.PosicaoLaje(0, am.PAPEL_U_BORDA_LIVRE, dm.SUPERIOR, d, phi, s, list(trechos), [fx], retornos=retornos))
            q = next((q for q in self.linhas(o, ponta) if q.a.u < t0 and q.b.u > t1), None)
            ca, cb = (t0 - 2 * h - lb, t1 + 2 * h + lb) if q is None else (max(t0 - 2 * h - lb, q.a.u - q.a.alem), min(t1 + 2 * h + lb, q.b.u + q.b.alem))
            c = _pt(d, ponta, (ca + cb) / 2)
            fb = am.Faixa([_pt(d, ponta, ca), _pt(d, ponta, cb)], c, c, 2, lado, o, f"furo:{lado}:borda")
            fb.do_furo = True
            self._por(am.PosicaoLaje(0, am.PAPEL_BORDA_LIVRE, dm.SUPERIOR, o, phi, 0.0, [0, am._cm(cb - ca), 0], [fb]))

    def _emendar_reta(self, p: am.PosicaoLaje) -> None:
        """As barras retas da borda livre com mais de 12 m saem em pedaços, com traspasse."""
        if p.comprimento_cm <= BARRA_MAX * 100 or p.trechos[0] or p.trechos[2]:
            self.posicoes.append(p)
            return
        for f in p.faixas:
            (x0, y0), (x1, y1) = f.eixo
            L = math.dist(*f.eixo)
            for i, j in pedacos(L, traspasse(self.par.fck, p.bitola)):
                def em(q, v=(i + j) / 2 - L / 2):
                    return q[0] + (x1 - x0) * v / L, q[1] + (y1 - y0) * v / L

                eixo = [(x0 + (x1 - x0) * v / L, y0 + (y1 - y0) * v / L) for v in (i, j)]
                self._por(replace(p, trechos=[0, am._cm(j - i), 0], faixas=[replace(f, eixo=eixo, inicio=em(f.inicio), fim=em(f.fim))]))

    # --- registro
    def _por(self, pos: am.PosicaoLaje) -> None:
        for q in self.posicoes:
            if (q.papel, q.face, q.direcao, q.bitola, q.trechos, q.por_nervura, q.retornos) == (
                    pos.papel, pos.face, pos.direcao, pos.bitola, pos.trechos, pos.por_nervura, pos.retornos) and (
                    pos.por_nervura or q.espacamento == pos.espacamento):          # a chamada da nervura é «C/NERV»
                q.faixas += pos.faixas
                return
        self.posicoes.append(pos)

    def _camada(self, papel, d, face, phi, s, calc, minimo=0.0, lado="", avisos=(), falha: bool = False) -> None:
        c = self.par.cobrimento
        self.camadas.append(dm.Camada(papel, d, face, lado, d=self.h - c - phi / 2000, as_calc=calc, as_min=minimo,
                                      regra_min="NBR 6118:2023, 19.3.3.2 e Tabela 19.1 (ativa não aderente)", bitola=phi, espacamento=s,
                                      avisos=list(avisos), nao_coube=falha))
        for a in avisos:
            self._avisar(f"{papel} em {d}: {a}")

    def _avisar(self, texto: str) -> None:
        texto = f"{self.lida.nome}: {texto}"
        if texto not in self.avisos:
            self.avisos.append(texto)


def _resumidas(camadas: list) -> list:
    """Uma camada por papel, direção, lado e barra: a mais solicitada das iguais (as nervuras e as faixas repetem a mesma barra)."""
    juntas: dict = {}
    for c in camadas:
        juntas.setdefault((c.face != dm.INFERIOR, c.papel, c.direcao, c.lado, c.bitola, round(c.espacamento, 2)), []).append(c)
    saida = []
    for chave in sorted(juntas, key=lambda k: (k[0], k[1] == PAPEL_COMPLEMENTAR, chave_natural(k[3]), k[2], k[4:])):
        grupo = juntas[chave]
        pior = max(grupo, key=lambda c: (c.nao_coube, c.as_necessaria / max(c.as_efetiva, 1e-9)))
        saida.append(replace(pior, avisos=list(dict.fromkeys(a for c in grupo for a in c.avisos))))
    return saida


def _ao_longo(t0: float, t1: float, s: float) -> list:
    """As coordenadas das barras a cada `s` entre as faces `t0` e `t1`, com as sobras iguais nas duas pontas."""
    n = max(ds.quantidade(max(t1 - t0 - s, 0.0), s), 1)
    return [float(t) for t in np.linspace(t0 + s / 2, t1 - s / 2, n)] if n > 1 else [(t0 + t1) / 2]


def _ponto(p):
    from shapely.geometry import Point
    return Point(*p)


def _grupos(feitas: list, passo: float, minimo: int = 1, tolerancia: float = 0.10) -> list:
    """Linhas vizinhas (a até um passo e pouco) com a mesma barra e as mesmas pontas; a ponta que muda com a viga inclinada continua no
    grupo, com comprimento variável. Menos de `minimo` linhas seguidas com uma barra adotam a barra maior da vizinha."""
    juntas: list = []
    for q in sorted(feitas, key=lambda q: (q[0].t, q[1])):
        q0, alvo = q[0], None
        for g in juntas:
            u, p = g[-1], g[0]
            if (0 < q0.t - u[0].t <= 1.1 * passo and abs(q[1] - u[1]) + abs(q[2] - u[2]) < tolerancia
                    and (q[2] - q[1] < BARRA_MAX or abs(q[1] - p[1]) + abs(q[2] - p[2]) < 0.50)
                    and all((x.livre, x.continua) == (y.livre, y.continua) for x, y in ((q0.a, u[0].a), (q0.b, u[0].b)))):
                alvo = g
                break
        if alvo is None:
            juntas.append([q])
        else:
            alvo.append(q)
    return [g for junta in juntas for g in _uniformizar(junta, minimo)]


def _series(grupo: list, passo: float, comprimento: float) -> list:
    """As linhas do grupo que se emendam na mesma seção: todas, ou pares e ímpares quando a faixa é larga e a barra não cabe inteira."""
    if comprimento <= BARRA_MAX + 1e-9 or len(grupo) < LINHAS_IGUAIS or len(grupo) * passo < DESENCONTRO:
        return [grupo]
    return [grupo[::2], grupo[1::2]]


def _uniformizar(linhas: list, minimo: int) -> list:
    """Os trechos de barra igual de `linhas` (em ordem), sem trecho com menos de `minimo` linhas: enquanto houver um, o de menor aço
    entre ele e um vizinho passa para a barra do outro (só sobe)."""
    def area(g):
        return g[0][4] * dm.area_barra(g[0][3])

    trechos: list = []
    for q in linhas:
        if trechos and trechos[-1][0][3:5] == q[3:5]:
            trechos[-1].append(q)
        else:
            trechos.append([q])
    while len(trechos) > 1:
        curto = min((i for i, g in enumerate(trechos) if len(g) < minimo), key=lambda i: area(trechos[i]), default=None)
        if curto is None:
            break
        viz = min((i for i in (curto - 1, curto + 1) if 0 <= i < len(trechos)), key=lambda i: abs(area(trechos[i]) - area(trechos[curto])))
        i, j = sorted((curto, viz))
        phi, n = max((trechos[i][0], trechos[j][0]), key=lambda q: q[4] * dm.area_barra(q[3]))[3:5]
        trechos[i:j + 1] = [[(*q[:3], phi, n, *q[5:]) for q in trechos[i] + trechos[j]]]
        for k in (i + 1, i):                                                   # o trecho novo pode ter ficado igual ao vizinho
            if 0 < k < len(trechos) and trechos[k - 1][0][3:5] == trechos[k][0][3:5]:
                trechos[k - 1:k + 1] = [trechos[k - 1] + trechos[k]]
    return trechos


@dataclass(frozen=True)
class Pilar:
    nome: str
    centro: tuple
    caixa: tuple                  # (x0, y0, x1, y1)
    com_viga: bool
    poligono: tuple = ()          # a seção; vazia = a caixa
    vigas_que_chegam: int = 2     # em quantos sentidos há viga saindo dele

    @property
    def recebe_a_laje(self) -> bool:
        """A laje se apoia direto no pilar, e não só nas vigas que o cruzam ou se encontram nele: com viga num só sentido ele é a ponta
        dela, e do outro lado a laje o alcança sozinha (D-3103)."""
        return not self.com_viga or self.vigas_que_chegam <= 1


@dataclass(frozen=True)
class Opcoes:
    bitolas_nervura: tuple = (6.3, 8.0, 10.0, 12.5, 16.0)
    barras_por_nervura: int = 2
    bitolas_pilar: tuple = (10.0, 12.5, 16.0, 20.0, 25.0)
    dobra_extremo: bool = True
    dobra_viga: int = 15                # cm
    submultiplo: bool = True
    fracao_continuidade: float = 0.25
    retorno_h: float = 2.0


def pilares_da_laje(edificio, pavimento, poligono) -> list:
    """Os pilares que tocam a laje (a até 30 cm do contorno), com a caixa da seção e se chegam vigas neles."""
    from estructo.geometria import poligonos as pg
    from estructo.puncao import do_modelo as pdm
    saida = []
    for p in sorted(edificio.pilares, key=lambda q: q.nome):
        sec = pdm.secao_do_pilar(edificio, pavimento, p)
        if sec is None:
            continue
        poli = [tuple(map(float, q[:2])) for q in sec[0]]
        c = pg.centroide(poli)
        if poligono.distance(_ponto(c)) > 0.30:
            continue
        xs, ys = [q[0] for q in poli], [q[1] for q in poli]
        saida.append(Pilar(p.nome, tuple(c), (min(xs), min(ys), max(xs), max(ys)), bool(pdm.vigas_no_pilar(pavimento, poli)), tuple(poli),
                            sentidos_das_vigas(pavimento.vigas, poli)))
    return saida


def sentidos_das_vigas(vigas, poli) -> int:
    """Em quantos sentidos (a mais de 30° um do outro) saem vigas da seção `poli`."""
    from shapely.geometry import LineString
    secao, sentidos = _poligono(poli).buffer(0.02), []
    for v in vigas:
        if len(v.pontos) < 2:
            continue
        fora = LineString([tuple(map(float, q[:2])) for q in v.pontos]).difference(secao)
        for parte in getattr(fora, "geoms", [fora]):
            if parte.is_empty or parte.length < 0.10:
                continue
            pts = list(parte.coords)
            for p, q in ((pts[0], pts[1]), (pts[-1], pts[-2])):
                ang = math.atan2(q[1] - p[1], q[0] - p[0])
                if secao.distance(_ponto(p)) < 0.05 and all(math.cos(ang - o) < math.cos(math.pi / 6) for o in sentidos):
                    sentidos.append(ang)
    return len(sentidos)


def apoios_no_furo(pilares, vigas):
    """shapely: a seção dos pilares e a faixa das vigas."""
    from shapely.geometry import LineString, box
    from shapely.ops import unary_union
    partes = [_poligono(p.poligono) if p.poligono else box(*p.caixa) for p in pilares]
    partes += [LineString([tuple(map(float, q[:2])) for q in v.pontos]).buffer(v.b / 2, cap_style="flat") for v in vigas if len(v.pontos) >= 2 and v.b]
    return unary_union(partes)


def armar(lida, contorno: mr.Contorno, regioes_: list, pilares: list, par: dm.ParametrosLaje, opcoes: Opcoes, painel, furos=(),
          protendidas=(), vigas=(), furos_vizinhos=()) -> Laje:
    """As barras de uma laje protendida: `posicoes` numeradas, `camadas` e `avisos`."""
    la = Laje(lida, contorno, regioes_, pilares, par, opcoes, furos, protendidas, apoios_no_furo(pilares, vigas), furos_vizinhos, vigas)
    for d in ("x", "y"):
        if not la.regioes[d]:
            raise ValueError(f"{lida.nome}: sem esforços na direção {d}")
        for r in la.regioes[d]:
            for u0, u1, face in r.sem_solucao:
                onde = f"entre {d} = {u0:.2f} e {u1:.2f} m" if u1 - u0 > 0.05 else f"em {d} = {u0:.2f} m"
                la._avisar(f"{r.nome}: o momento {'negativo' if face == 'sup' else 'positivo'} não cabe na seção com armadura simples "
                           f"{onde}: aumente a altura ou a protensão; as barras daí são as do maior momento que coube")
            for u0, u1, _f in r.frageis:
                onde = f"entre {d} = {u0:.2f} e {u1:.2f} m" if u1 - u0 > 0.05 else f"em {d} = {u0:.2f} m"
                la._avisar(f"{r.nome}: seção {onde} com x/d acima do limite de ductilidade (14.6.4.3)")
    la.positivas()
    la.negativas_nos_pilares()
    la.negativas_distribuidas()
    la.negativas_de_borda()
    la.negativas_sobre_as_vigas()
    la.dispensar_repetidas()
    la.reforcos_dos_furos()
    la.bordas_livres(painel)
    la.camadas = _resumidas(la.camadas)
    for i, p in enumerate(la.posicoes, start=1):
        p.marca = i
    la.avisos += [f"{lida.nome}: {a}" for a in am.avisos_corte_dobra(la.posicoes)]
    return la


def armar_no_pavimento(projeto, edificio, pavimento, ocorrencia: int, proc, pendentes: list, par: dm.ParametrosLaje, opcoes: Opcoes,
                       cobrimento_viga, pilares_da_planta: list, furos_de, lambda_lim: float) -> None:
    """Enche cada `LajeProcessada` de `pendentes` [(lp, laje)] com a passiva das RPUs; a que falhar fica com o motivo em `erro`."""
    from estructo.lajes import hiperestatico as hp
    from estructo.modelo import enchimentos as en
    from estructo.modelo import pavimento_tipo as pt
    lidas = {lp.laje_id: pt.ler(laje, pavimento.id, ocorrencia) for lp, laje in pendentes}
    todas = set(lidas)
    central = hp.central(projeto, edificio, pavimento)
    regs, avisos = regioes(proc, edificio, pavimento, list(lidas.values()), central)
    for lp, _laje in pendentes:
        lida = lidas[lp.laje_id]
        try:
            vizinhos = [(a, b, o) for a, b, o in _lados_das_protendidas(lida, lidas)]
            c = mr.contorno(pavimento, lida, cobrimento_viga, par.cobrimento, pilares_da_planta, vizinhos)
            lp.painel = mr.painel_da_laje(lida, c, lambda_lim)
            poligono = _poligono(c.pts)
            feita = armar(lida, c, regs, pilares_da_laje(edificio, pavimento, poligono), par, opcoes, lp.painel, furos_de(lida), todas,
                          pavimento.vigas, [f for o in lidas.values() for f in furos_de(o)])
        except (ValueError, ArithmeticError) as erro:
            lp.painel = None
            lp.erro = f"{lp.nome}: laje protendida sem a armadura passiva das RPUs ({str(erro).removeprefix(lp.nome + ': ')})"
            continue
        lp.contorno_recortado = list(c.pts)
        lp.cubetas = en.cubetas_da_laje(lida) if lida.nervura is not None else []
        lp.dimensionamento = dm.DimensionamentoLaje(lp.painel, None, par, feita.camadas, [])
        lp.armacao = am.ArmacaoLaje(lp.painel, lp.dimensionamento, feita.posicoes, feita.avisos)
        lp.passiva_rpus, lp.erro = feita, None
        lp.avisos += feita.avisos + [a for a in avisos if a not in lp.avisos]


def _lados_das_protendidas(lida, lidas: dict) -> list:
    """[(a, b, laje vizinha)] dos trechos do contorno comuns com as outras protendidas (sobre a viga, a negativa é a mesma nas duas)."""
    pts = [tuple(map(float, q[:2])) for q in lida.contorno]
    saida = []
    for o in lidas.values():
        if o.id == lida.id:
            continue
        outro = [tuple(map(float, q[:2])) for q in o.contorno]
        for a, b in zip(pts, pts[1:] + pts[:1]):
            if math.dist(a, b) < 1e-6:
                continue
            for p, q in zip(outro, outro[1:] + outro[:1]):
                if math.dist(p, q) < 1e-6:
                    continue
                i = mr._intervalo(a, b, p, q)
                if i is not None and i[1] - i[0] >= 0.20:
                    L = math.dist(a, b)
                    saida.append((*(tuple(a[k] + (b[k] - a[k]) * s / L for k in (0, 1)) for s in i), o))
    return saida
