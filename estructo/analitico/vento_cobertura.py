"""Vento na cobertura do edifício metálico: das terças para o pórtico (MET.21c2, D-3078). Sem Qt; kN, m.

O telhado sai das terças lançadas: entre duas vizinhas paralelas há um pano de telha, e cada uma recebe a metade dele. A pressão
(Ce − cpi)·q age perpendicular ao pano (`estructo.cargas.vento_cobertura`, NBR 6123:2023, 6.1 a 6.3), no mesmo caso do vento que já traz a
força de arrasto dos pisos. Cada caso se desdobra pelos dois cpi do edifício."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.analitico import barras_soltas
from estructo.analitico import contrato as ct
from estructo.analitico import vento_paredes as vpa
from estructo.analitico.desaprumo import VENTO_NA_COBERTURA
from estructo.cargas import forcas_vento as fv
from estructo.cargas import vento_cobertura as vc
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import pre_moldado as pm
from estructo.modelo.conjuntos_metalicos import pilares_trelicados
from estructo.modelo.ids import ordem_estavel

TERCA = "Terça"
CAIBROS = ("Viga de cobertura", "Banzo", "Barra")
VAO_DA_TELHA = 4.0          # m em planta: mais longe que isto só é o mesmo pano com uma viga de cobertura que passe pelas duas
COBERTO = 0.97              # parte do retângulo do telhado que os panos têm de cobrir
JUNTAS = 0.05               # m: terças lado a lado na mesma linha
FORA_DO_EIXO = 0.50         # m: diferença de cota entre a terça e a peça que a apoia
EMENDA = 0.30               # m: folga entre as pontas de duas terças seguidas
MESMA_AGUA = 3.0            # graus: diferença de inclinação dentro da mesma água
LINHAS_DO_ARCO = 5          # linhas de terça para ler um arco: com quatro, o telhado de topo plano também cabe num círculo
PANOS_DO_ARCO = 4           # inclinações diferentes: com três é o telhado de topo plano; com quatro pode ser mansarda, e sai um aviso
PANO_LONGO = 0.2            # parte do vão num pano reto só, a partir da qual o arco pode ser mansarda ou topo plano
FORA_DO_ARCO = 0.08         # parte da flecha: quanto a terça pode sair do círculo (a do banzo reto entre nós fica na corda)
ARCO_CENTRADO = 0.05        # parte do vão: quanto o ponto mais alto pode sair do meio
CLASSE = "A"                # telhas e terças são peças de vedação: S2 da classe A (5.3.2), também a favor da segurança nos pórticos


@dataclass(frozen=True)
class _Terca:
    id: str
    nome: str
    t0: float
    t1: float
    s: float
    z: float


@dataclass(frozen=True)
class Pano:
    """A metade do pano que cabe a uma terça, no trecho [t0, t1] ao longo dela."""
    terca_id: str
    t0: float
    t1: float
    s: float                # onde o pedaço está, na transversal
    largura: float          # m, medida na inclinação
    rampa: float            # dz/ds


@dataclass(frozen=True)
class Cobertura:
    u: tuple[float, float]  # direção das terças (cumeeira), em planta
    forma: str
    theta: float            # graus, a maior das águas
    a: float
    b: float
    h: float                # até a ponta do beiral (Detalhe I da Tabela 7): nas duas águas, a mais alta dos dois lados; na uma água, a baixa. No arco, até a terça mais baixa
    z: float                # até o ponto mais alto, onde se toma o S2
    t0: float
    t1: float
    s_meio: float           # a cumeeira ou o meio do telhado de uma água
    sobe: int               # uma água: +1 quando sobe com s
    panos: tuple[Pano, ...]
    inclinacoes: tuple[float, float]         # das águas antes e depois da cumeeira
    coberto: float = 1.0                     # área dos panos em planta ÷ retângulo a × b
    paredes: tuple[float, float, float, float] | None = None        # (t0, t1, s0, s1) dos pilares; fora disso é beiral
    s0: float = 0.0         # as bordas do telhado, com o beiral
    s1: float = 0.0
    raio: float = 0.0       # do telhado em arco (AS.4p), com o centro em s_meio
    poligonal: bool = False # telhado em arco de poucos panos retos, que as terças não distinguem de uma mansarda

    @property
    def v(self) -> tuple[float, float]:
        return -self.u[1], self.u[0]

    @property
    def nome(self) -> str:
        if self.forma == vc.EM_ARCO:
            return (f"cobertura em arco, flecha de {_n(self.flecha, 2)} m no vão de {_n(self.vao, 1)} m (f/ℓ2 = {_n(self.flecha / self.vao, 3)}), "
                    f"comprimento de {_n(self.t1 - self.t0, 1)} m")
        return f"cobertura de {self.forma}, {_n(self.theta, 1)}°, {_n(self.a, 1)} × {_n(self.b, 1)} m"

    @property
    def h_b(self) -> float:
        """A altura relativa. Fora do arco, b é a distância entre paredes, sem os beirais (cortes da Tabela 7)."""
        if self.forma == vc.EM_ARCO or self.paredes is None:
            return self.h / self.b
        return self.h / min(self.paredes[1] - self.paredes[0], self.paredes[3] - self.paredes[2])

    def no_lado_alto(self, s: float) -> bool:
        """Uma água: se `s` está na metade alta."""
        return (s < self.s_meio) == (self.sobe < 0)

    def locais(self, s: float) -> tuple[float, float, float, float | None]:
        """cpe médio de cada zona (`vento_cobertura.cpes_locais`) no lado do telhado em que está `s`. Com a cumeeira na menor dimensão, fora da figura da norma, o dos oitões em toda
        a borda (D-3983)."""
        theta = self.theta if self.forma == vc.UMA_AGUA else self.inclinacoes[0 if s < self.s_meio else 1]
        oitao, perto, longe, alto = vc.cpes_locais(self.forma, theta, self.h_b, self.no_lado_alto(s))
        return (oitao, perto, longe, alto) if self.t1 - self.t0 >= 0.95 * self.a else (oitao, oitao, oitao, alto)

    def locais_mais_nocivos(self) -> tuple[float, float, float, float | None]:
        """O pior dos dois lados do telhado em cada zona."""
        aguas = [self.locais(self.s_meio + d) for d in (-1e-6, 1e-6)]
        return tuple(min((v for v in zona if v is not None), default=None) for zona in zip(*aguas))

    @property
    def x(self) -> float:
        """m: até onde vai, a partir do oitão, o primeiro trecho dos beirais. Nas duas águas é a faixa das partes E e G (figura da Tabela 7); na uma
        água, b (figura da Tabela 8)."""
        if self.forma == vc.UMA_AGUA:
            return self.b
        return vc.faixa_de_barlavento(max(self.t1 - self.t0, self.b), self.b, self.h)

    @property
    def vao(self) -> float:
        """ℓ2 do telhado em arco."""
        return self.s1 - self.s0

    @property
    def abertura(self) -> float:
        """rad: metade do ângulo central do arco."""
        return math.asin(min(1.0, self.vao / (2 * self.raio)))

    @property
    def flecha(self) -> float:
        return self.raio * (1.0 - math.cos(self.abertura))

    @property
    def ponta(self) -> float:
        """m: a largura das partes A1 e D1 do telhado em arco (Figura 7-b), que lá tem ℓ1 como o vão, porque o vento corre ao longo da geratriz."""
        return min(vc.LARGURA_DA_PONTA * self.vao, (self.t1 - self.t0) / 2)

    @property
    def abatido(self) -> bool:
        """Arco sem linha na Tabela 15, entre o de 1/10 e o telhado plano."""
        return self.forma == vc.EM_ARCO and self.flecha / self.vao < min(vc.TABELA_15) - vc.FOLGA

    def nas_partes(self, s: float, meia: float) -> tuple[float, ...]:
        """Quanto do trecho s ± meia cai em cada uma das seis partes iguais do arco, no sentido de s; soma 1."""
        def onde(x):
            return 3.0 * (1.0 + math.asin(max(-1.0, min(1.0, (x - self.s_meio) / self.raio))) / self.abertura)
        meia = max(meia, 1e-6)
        a, b = (min(6.0, max(0.0, onde(x))) for x in (s - meia, s + meia))
        if b - a < 1e-12:
            return tuple(1.0 if k == min(5, int(a)) else 0.0 for k in range(6))
        return tuple(max(0.0, min(b, k + 1.0) - max(a, float(k))) / (b - a) for k in range(6))

    def fora_da_parede(self, p: Pano, coef: "Coeficientes") -> float:
        """A parte da largura do pano que é beiral do lado de onde vem o vento perpendicular à cumeeira."""
        if self.paredes is None or coef.ao_longo:
            return 0.0
        meia = _em_planta(p) / 2
        passa = self.paredes[2] - (p.s - meia) if coef.sentido > 0 else p.s + meia - self.paredes[3]
        return min(1.0, max(0.0, passa) / (2 * meia)) if passa > JUNTAS else 0.0

    def ce(self, angulo: float) -> "Coeficientes":
        """Os coeficientes com o vento em `angulo` (rad). Vento oblíquo: a direção principal mais próxima."""
        d = (math.cos(angulo), math.sin(angulo))
        du, dv = (d[0] * e[0] + d[1] * e[1] for e in (self.u, self.v))
        ao_longo = abs(du) > abs(dv) + 1e-9
        inclinado = math.degrees(math.asin(min(1.0, min(abs(du), abs(dv)))))
        a_45 = self.forma == vc.UMA_AGUA and inclinado > 22.5
        return Coeficientes(self, ao_longo and not a_45, 1 if (du if ao_longo and not a_45 else dv) >= 0 else -1, inclinado > 10 and not a_45, a_45)


@dataclass(frozen=True)
class Coeficientes:
    cobertura: Cobertura
    ao_longo: bool
    sentido: int            # +1: o vento anda com t (ou com s)
    obliquo: bool
    a_45: bool = False      # uma água com o vento a 45°, que tem coluna própria

    def com_beiral(self, p: Pano, cpi: float, fora: float):
        """(t0, t1, Ce, coeficiente da face de baixo): o cpi e, no beiral de barlavento, o da parede (Tabela 7, nota 1)."""
        c = self.cobertura
        parede = vc.parede_a_barlavento(c.h_b)
        for t0, t1, ce in self.faixas(p.s, _em_planta(p) / 2):
            if not self.ao_longo or c.paredes is None:
                yield t0, t1, ce, cpi + fora * max(0.0, parede - cpi)
                continue
            corte = c.paredes[0] if self.sentido > 0 else c.paredes[1]
            for a, b, fim in ((t0, min(t1, corte), self.sentido > 0), (max(t0, corte), t1, self.sentido < 0)):
                if b > a:
                    yield a, b, ce, max(cpi, parede) if fim else cpi

    def _da_agua(self, s: float) -> float:
        c = self.cobertura
        if c.forma == vc.UMA_AGUA:
            return c.theta
        return c.inclinacoes[0 if s < c.s_meio else 1]

    def _faixas_do_arco(self, s: float, meia: float) -> tuple[tuple[float, float, float], ...]:
        c = self.cobertura
        if not self.ao_longo:
            ces = vc.arco_transversal(c.flecha / c.vao, c.h / c.vao, c.h_b)[::self.sentido]
            return ((-math.inf, math.inf, sum(k * ce for k, ce in zip(c.nas_partes(s, meia), ces))),)
        total = c.t1 - c.t0
        faixas = [((k + 1) * total / 4, ce) for k, ce in enumerate(vc.TABELA_16)]
        plano = vc.longitudinal(vc.DUAS_AGUAS, 0.0, max(total, c.b), c.b, c.h) if c.abatido else ()
        cortes = sorted({x for x, _ce in (*faixas, *plano) if x < total - 1e-6} | {0.0, total})
        partes = []
        for x0, x1 in zip(cortes, cortes[1:]):
            ce = min(next(ce for x, ce in fs if (x0 + x1) / 2 < x) for fs in (faixas, plano) if fs)
            if partes and partes[-1][2] == ce:
                x0 = partes.pop()[0]
            partes.append((x0, x1, ce))
        return tuple((c.t0 + a, c.t0 + b, ce) if self.sentido > 0 else (c.t1 - b, c.t1 - a, ce) for a, b, ce in partes)

    def faixas(self, s: float, meia: float = 0.0) -> tuple[tuple[float, float, float], ...]:
        """(t0, t1, Ce) ao longo da cumeeira, no lado do telhado em que está `s`; no arco, a média das partes no trecho s ± meia."""
        c = self.cobertura
        if c.forma == vc.EM_ARCO:
            return self._faixas_do_arco(s, meia)
        antes, theta = s < c.s_meio, self._da_agua(s)
        if not self.ao_longo:
            barlavento = antes == (self.sentido > 0)
            if self.a_45:
                alto = c.no_lado_alto(s)
                return ((-math.inf, math.inf, vc.a_45(theta, c.h_b, barlavento == alto, alto)),)
            return ((-math.inf, math.inf, vc.transversal(c.forma, theta, c.h_b, barlavento, lado_alto=c.no_lado_alto(s))),)
        saida, x0 = [], 0.0
        for ate, ce in vc.longitudinal(c.forma, theta, max(c.t1 - c.t0, c.b), c.b, c.h, c.h_b):
            if ate > x0:
                t = (c.t0 + x0, c.t0 + ate) if self.sentido > 0 else (c.t1 - ate, c.t1 - x0)
                saida.append((*t, ce))
            x0 = max(x0, ate)
        return tuple(saida)

    def texto(self) -> str:
        c = self.cobertura
        if self.ao_longo:
            uma = self.faixas(c.s_meio - 1e-6)
            total = c.t1 - c.t0
            partes, x0 = [], 0.0
            for t0, t1, ce in uma:
                x1 = min(total, (t1 - c.t0) if self.sentido > 0 else (c.t1 - t0))
                if x1 > x0 + 1e-6:
                    partes.append(f"{_c(ce)} de {_n(x0, 1)} a {_n(x1, 1)} m")
                x0 = max(x0, x1)
            return f"ao longo da {'geratriz' if c.forma == vc.EM_ARCO else 'cumeeira'}: " + "; ".join(partes)
        if c.forma == vc.EM_ARCO:
            return ("perpendicular à geratriz, nas seis partes iguais do arco a partir de barlavento: "
                    + "; ".join(_c(ce) for ce in vc.arco_transversal(c.flecha / c.vao, c.h / c.vao, c.h_b)))
        lados = [self.faixas(c.s_meio + d)[0][2] for d in ((-1e-6, 1e-6) if self.sentido > 0 else (1e-6, -1e-6))]
        return f"{'a 45° da' if self.a_45 else 'perpendicular à'} cumeeira: {_c(lados[0])} a barlavento e {_c(lados[1])} a sotavento"


def _n(v: float, casas: int) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _c(v: float) -> str:
    return f"{v:+.2f}".replace(".", ",")


# --- o telhado ------------------------------------------------------------------------------------------------------
def _grupos(edificio) -> tuple[list, list[str]]:
    """[(u, [_Terca])] por direção em planta e os nomes das terças que não são horizontais."""
    grupos, fora = [], []
    for b in sorted(edificio.barras_metalicas, key=ordem_estavel):
        if b.funcao != TERCA:
            continue
        dx, dy = b.fim[0] - b.inicio[0], b.fim[1] - b.inicio[1]
        n = math.hypot(dx, dy)
        if n < 1e-6 or abs(b.fim[2] - b.inicio[2]) > 0.05 * n:
            fora.append(b.nome)
            continue
        d = (dx / n, dy / n)
        if d[0] < -1e-9 or (abs(d[0]) <= 1e-9 and d[1] < 0):
            d = (-d[0], -d[1])
        for g in grupos:
            if abs(g[0][0] * d[1] - g[0][1] * d[0]) < math.sin(math.radians(2)):
                break
        else:
            g = (d, [])
            grupos.append(g)
        u, v = g[0], (-g[0][1], g[0][0])
        ts = sorted(p[0] * u[0] + p[1] * u[1] for p in (b.inicio, b.fim))
        s = sum(p[0] * v[0] + p[1] * v[1] for p in (b.inicio, b.fim)) / 2
        g[1].append(_Terca(b.id, b.nome, *ts, s, (b.inicio[2] + b.fim[2]) / 2))
    return grupos, fora


def _caibros(edificio, u) -> list[tuple[float, tuple[tuple[float, float], ...]]]:
    """(t, ((s, z), …) da ponta baixa em s à outra) das peças que passam sob as terças; a curva, em trechos (AS.4c)."""
    v, saida = (-u[1], u[0]), []
    for b in edificio.barras_metalicas:
        if b.funcao not in CAIBROS:
            continue
        linha = [(p[0] * u[0] + p[1] * u[1], p[0] * v[0] + p[1] * v[1], p[2]) for p in bm.linha(b)]
        if linha[0][1] > linha[-1][1]:
            linha.reverse()
        ts = [p[0] for p in linha]
        if (linha[-1][1] - linha[0][1] > 0.05 and max(ts) - min(ts) <= 0.1 * (linha[-1][1] - linha[0][1])
                and all(q[1] > p[1] for p, q in zip(linha, linha[1:]))):
            saida.append(((ts[0] + ts[-1]) / 2, tuple(p[1:] for p in linha)))
    return saida


def _cota_no_caibro(k, s: float) -> float:
    """A cota do eixo da peça em `s`, com a ponta prolongada na reta dela."""
    pts = k[1]
    (s0, z0), (s1, z1) = next((par for par in zip(pts, pts[1:]) if s <= par[1][0]), pts[-2:])
    return z0 + (z1 - z0) * (s - s0) / (s1 - s0)


def _sob(k, x: _Terca) -> bool:
    """A terça se apoia na peça `k`."""
    t, pts = k
    return (x.t0 - 0.1 <= t <= x.t1 + 0.1 and pts[0][0] - 0.05 <= x.s <= pts[-1][0] + 0.05
            and abs(_cota_no_caibro(k, x.s) - x.z) <= FORA_DO_EIXO)


def _ate_a_ponta(k, s: float, lado: int) -> tuple[float, float]:
    """(quanto a peça passa de `s` para o `lado`, rampa dali até a ponta)."""
    ponta, z = k[1][-1 if lado > 0 else 0]
    passa = lado * (ponta - s)
    if passa < 1e-6:
        (s0, z0), (s1, z1) = k[1][-2:] if lado > 0 else k[1][:2]
        return passa, (z1 - z0) / (s1 - s0)
    return passa, (z - _cota_no_caibro(k, s)) / (ponta - s)


def _panos(edificio, u, tercas) -> tuple[list[Pano], dict[str, str]]:
    """Os panos de cada terça e o telhado de que ela faz parte (id → id do chefe)."""
    chefe = {x.id: x.id for x in tercas}

    def raiz(i):
        while chefe[i] != i:
            i = chefe[i]
        return i

    def juntar(i, j):
        chefe[raiz(j)] = raiz(i)
    caibros = _caibros(edificio, u)
    apoiadas = [[x for x in tercas if _sob(k, x)] for k in caibros]
    for k, xs in enumerate(apoiadas):
        for y in xs[1:]:
            juntar(xs[0].id, y.id)
        for m in range(k):                      # as duas vigas que se encontram na cumeeira
            (t, pts), (tt, outros) = caibros[k], caibros[m]
            if xs and apoiadas[m] and abs(t - tt) <= 0.1 and any(math.dist(p, q) <= EMENDA for p in (pts[0], pts[-1]) for q in (outros[0], outros[-1])):
                juntar(xs[0].id, apoiadas[m][0].id)
    mesmo = {frozenset((x.id, y.id)) for xs in apoiadas for x in xs for y in xs}
    panos = []
    for x in tercas:
        for y in tercas:                        # a terça do vão seguinte
            if abs(y.s - x.s) <= JUNTAS and abs(y.z - x.z) <= FORA_DO_EIXO and min(x.t1, y.t1) - max(x.t0, y.t0) >= -EMENDA:
                juntar(x.id, y.id)
        outras = [y for y in tercas if y is not x and min(x.t1, y.t1) - max(x.t0, y.t0) > 0.01
                  and (abs(y.s - x.s) <= VAO_DA_TELHA or frozenset((x.id, y.id)) in mesmo)]
        sob = [k for k, xs in zip(caibros, apoiadas) if x in xs]
        cortes = sorted({x.t0, x.t1, *(t for y in outras for t in (y.t0, y.t1) if x.t0 + 0.01 < t < x.t1 - 0.01)})
        for t0, t1 in zip(cortes, cortes[1:]):
            if t1 - t0 < 0.01:
                continue
            aqui = [y for y in outras if y.t0 <= (t0 + t1) / 2 <= y.t1]
            na_linha = 1 + sum(abs(y.s - x.s) <= JUNTAS and abs(y.z - x.z) <= FORA_DO_EIXO for y in aqui)
            for lado in (-1, 1):
                perto = min((y for y in aqui if lado * (y.s - x.s) > JUNTAS), key=lambda y: (math.hypot(y.s - x.s, y.z - x.z), y.t0), default=None)
                # até onde vai a viga de cobertura além da terça, e a rampa dela
                passa, rampa = max((_ate_a_ponta(k, x.s, lado) for k in sob if t0 - 0.1 <= k[0] <= t1 + 0.1), default=(0.0, 0.0))
                if perto is not None:
                    vao, m = abs(perto.s - x.s), (perto.z - x.z) / (perto.s - x.s)
                    if not (JUNTAS < passa < vao - JUNTAS and abs(math.atan(rampa) - math.atan(m)) > math.radians(MESMA_AGUA)):
                        passa, rampa = vao / 2, m            # senão há uma cumeeira entre as duas: cada uma vai até ela
                    juntar(x.id, perto.id)
                if passa > 1e-6:
                    panos.append(Pano(x.id, t0, t1, x.s + lado * passa / 2, passa * math.hypot(1.0, rampa) / na_linha, rampa))
    return panos, {i: raiz(i) for i in chefe}


def coberturas(edificio) -> tuple[list[Cobertura], list[str]]:
    """Os telhados lidos das terças e os avisos do que ficou sem vento."""
    grupos, fora = _grupos(edificio)
    avisos = [f"Terças fora da horizontal sem vento na cobertura: {', '.join(fora[:5])}{'…' if len(fora) > 5 else ''}."] if fora else []
    if not grupos and not fora and any(b.funcao in CAIBROS for b in edificio.barras_metalicas):
        avisos.append("Cobertura sem terças: o vento no telhado não entra. Lance as terças, que levam a pressão às vigas de cobertura.")
    base = min((i.cota for i in edificio.instancias()), default=0.0)
    saida = []
    for u, tercas in grupos:
        panos, chefe = _panos(edificio, u, tercas)
        for c in sorted(set(chefe.values()), key=lambda i: min((x.s, x.t0) for x in tercas if chefe[x.id] == i)):
            minhas = [x for x in tercas if chefe[x.id] == c]
            meus = [p for p in panos if chefe[p.terca_id] == c]
            achada = _cobertura(edificio, u, minhas, meus, base)
            if isinstance(achada, str):
                avisos.append(f"Vento na cobertura das terças {minhas[0].nome} a {minhas[-1].nome} não calculado: {achada}."
                              if len(minhas) > 1 else f"Terça {minhas[0].nome} sem vento na cobertura: {achada}.")
            else:
                saida.append(achada)
    return saida, avisos


def _em_planta(p: Pano) -> float:
    return p.largura / math.hypot(1.0, p.rampa)


def _linhas(tercas) -> list[_Terca]:
    """Uma terça de cada linha, na ordem de s."""
    linhas: list[_Terca] = []
    for x in sorted(tercas, key=lambda x: x.s):
        if not linhas or x.s - linhas[-1].s > JUNTAS:
            linhas.append(x)
    return linhas


def _circulo(tercas) -> tuple[float, float, bool] | None:
    """(centro em s, raio, se é de poucos panos retos) do arco das terças, por mínimos quadrados em s² + z² = 2·s·sc + 2·z·zc + k; None quando elas não formam um."""
    linhas = _linhas(tercas)
    if len(linhas) < LINHAS_DO_ARCO:
        return None
    s = np.array([x.s for x in linhas])
    z = np.array([x.z for x in linhas])
    ms, mz = s.mean(), z.mean()
    s, z = s - ms, z - mz
    (sc, zc, k), *_resto, sv = np.linalg.lstsq(np.column_stack((2 * s, 2 * z, np.ones_like(s))), s * s + z * z, rcond=None)
    if sv[-1] < 1e-6 * sv[0] or zc >= z.max():                       # numa reta só, ou com a concavidade para cima
        return None
    raio = math.sqrt(k + sc * sc + zc * zc)
    if np.any(np.abs(s - sc) >= raio):
        return None
    # todas as terças, também as dos outros vãos: o telhado pode mudar de forma ao longo do comprimento
    todas = np.array([(x.s - ms, x.z - mz) for x in tercas])
    if np.any(np.abs(todas[:, 0] - sc) >= raio):
        return None
    fora = np.abs(zc + np.sqrt(raio * raio - (todas[:, 0] - sc) ** 2) - todas[:, 1]).max()
    if fora > FORA_DO_ARCO * (z.max() - z.min()):
        return None
    # duas águas com terças mal distribuídas passam perto de um círculo, mas cada água tem uma inclinação só
    angulo = np.arcsin((s - sc) / raio)
    do_circulo, de_fato = (angulo[1:] + angulo[:-1]) / 2, -np.arctan(np.diff(z) / np.diff(s))
    for lado in (s[1:] <= sc + JUNTAS, s[:-1] >= sc - JUNTAS):
        if np.count_nonzero(lado) > 1 and np.ptp(de_fato[lado]) < 0.5 * np.ptp(do_circulo[lado]):
            return None
    # os panos retos, sem o trecho curto entre as terças duplas da cumeeira ou de uma quebra
    muda, largos = min(math.radians(1.0), 0.3 * (angulo[-1] - angulo[0]) / len(de_fato)), np.diff(s)
    retos: list[list[float]] = []                                    # [inclinação, largura, trechos]
    for m, largo in zip(de_fato, largos):
        if largo < 0.5 * np.median(largos):
            continue
        if retos and abs(m - retos[-1][0]) <= muda:
            retos[-1][1:] = retos[-1][1] + largo, retos[-1][2] + 1
        else:
            retos.append([m, largo, 1])
    if len(retos) < PANOS_DO_ARCO:                                   # com três é o topo plano entre duas águas
        return None
    longo = any(n > 1 and largo >= PANO_LONGO * largos.sum() for _m, largo, n in retos)
    return float(sc + ms), float(raio), longo or len(retos) == PANOS_DO_ARCO


def _ponta_do_beiral(tercas, panos, paredes, borda: float, lado: int) -> float:
    """A cota do telhado na ponta do beiral de um lado, ou a 0,1·b da parede quando ele é maior que o do Detalhe I da Tabela 7."""
    s = borda
    if paredes is not None:
        limite = 0.1 * min(paredes[1] - paredes[0], paredes[3] - paredes[2])
        s = max(borda, paredes[2] - limite) if lado < 0 else min(borda, paredes[3] + limite)
    da_terca = {x.id: x for x in tercas}
    return min(da_terca[p.terca_id].z + p.rampa * (s - da_terca[p.terca_id].s) for p in panos if abs(p.s + lado * _em_planta(p) / 2 - borda) <= JUNTAS)


def _cobertura(edificio, u, tercas, panos, base):
    if len(tercas) < 2 or not panos:
        return f"não há outra terça a menos de {VAO_DA_TELHA:.0f} m"
    graus = {p: math.degrees(math.atan(p.rampa)) for p in panos}
    s0, s1 = min(p.s - _em_planta(p) / 2 for p in panos), max(p.s + _em_planta(p) / 2 for p in panos)
    t0, t1 = min(x.t0 for x in tercas), max(x.t1 for x in tercas)
    sobem, descem = [p for p in panos if graus[p] > 1.0], [p for p in panos if graus[p] < -1.0]
    planos = [p for p in panos if abs(graus[p]) <= 1.0]
    meio, raio, poligonal = (s0 + s1) / 2, 0.0, False
    arco = _circulo(tercas) if sobem and descem else None
    if arco and abs(arco[0] - meio) > ARCO_CENTRADO * (s1 - s0):
        return "arco com um lado mais alto que o outro, fora das tabelas de telhado em arco"
    for agua in () if arco else (sobem, descem):
        valores = [abs(graus[p]) for p in agua]
        if valores and max(valores) - min(valores) > MESMA_AGUA:
            if len(_linhas(tercas)) < LINHAS_DO_ARCO:
                return f"inclinação que varia dentro da mesma água; para ler um telhado em arco são precisas {LINHAS_DO_ARCO} linhas de terça"
            return "inclinação que varia dentro da mesma água sem formar um arco de círculo, fora das tabelas"
    if arco:
        forma, raio, poligonal = vc.EM_ARCO, *arco[1:]
    elif sobem and descem:
        cumeeira = (max(p.s for p in sobem) + min(p.s for p in descem)) / 2
        if max(p.s for p in sobem) > min(p.s for p in descem):
            return "calha entre águas ou telhado múltiplo, com coeficientes próprios na norma"
        if planos and max(p.s + _em_planta(p) / 2 for p in planos) - min(p.s - _em_planta(p) / 2 for p in planos) > max(1.0, 0.1 * (s1 - s0)):
            return "topo plano entre as duas águas, fora das tabelas"
        forma, meio = vc.DUAS_AGUAS, cumeeira
    elif (sobem or descem) and not planos:
        forma = vc.UMA_AGUA
    elif sobem or descem:
        return "parte plana e parte inclinada, fora das tabelas"
    else:
        forma = vc.DUAS_AGUAS                                       # θ = 0 na Tabela 7
    pilares = [(p.x * u[0] + p.y * u[1], p.y * u[0] - p.x * u[1]) for p in edificio.pilares]
    pilares += [(b.inicio[0] * u[0] + b.inicio[1] * u[1], b.inicio[1] * u[0] - b.inicio[0] * u[1])
                for q in pilares_trelicados(edificio)[0] for b in q.banzos]
    pilares = [(t, s) for t, s in pilares if t0 - 0.5 <= t <= t1 + 0.5 and s0 - 0.5 <= s <= s1 + 0.5]
    paredes = (min(t for t, _s in pilares), max(t for t, _s in pilares), min(s for _t, s in pilares), max(s for _t, s in pilares)) if len(pilares) > 1 else None
    if paredes and (paredes[1] - paredes[0] < 0.5 or paredes[3] - paredes[2] < 0.5):
        paredes = None                                               # uma fila só de pilares não diz onde está a parede
    media = [sum(abs(graus[p]) for p in agua) / len(agua) if agua else 0.0 for agua in (sobem, descem)]
    lados = (t1 - t0, s1 - s0)
    if forma == vc.EM_ARCO:
        h = min(x.z for x in tercas) - base
    else:
        h = (max if forma == vc.DUAS_AGUAS else min)(_ponta_do_beiral(tercas, panos, paredes, s0, -1), _ponta_do_beiral(tercas, panos, paredes, s1, 1)) - base
    if h <= 0.0:
        return "beiral abaixo do piso mais baixo"
    c = Cobertura(u, forma, max(media), max(lados), min(lados), h, max(x.z for x in tercas) - base, t0, t1, meio, 1 if sobem else -1,
                  tuple(panos), tuple(media), sum(_em_planta(p) * (p.t1 - p.t0) for p in panos) / (lados[0] * lados[1]), paredes, s0, s1, raio, poligonal)
    try:
        for angulo in (math.atan2(u[1], u[0]), math.atan2(u[0], -u[1])):
            for s in (s0, s1):
                c.ce(angulo).faixas(s)
    except vc.ForaDaTabela as erro:
        return str(erro)
    return c


def _ressalvas_do_arco(c: Cobertura) -> list[str]:
    prop = (c.t1 - c.t0) / c.vao
    saida = [f"Vento na {c.nome}: com vento oblíquo, a sucção local nas pontas do telhado chega a cpe {_c(vc.PONTA_DO_ARCO)}. As terças são verificadas "
             f"com ela em {_n(c.ponta, 1)} m de cada extremidade; confira à parte as telhas e as fixações. A norma dá estes coeficientes "
             "como orientação e pede estudo especial em edificação de grandes dimensões."]
    if not vc.ENSAIADO[0] < prop < vc.ENSAIADO[1]:
        saida.append(f"Vento na {c.nome}: o comprimento é {_n(prop, 1)} vez(es) o vão, fora da faixa ensaiada, de 0,5 a 3.")
    if c.poligonal:
        saida.append(f"Vento na {c.nome}: as terças formam poucos panos retos, lidos como arco. Em telhado de mansarda ou de topo plano estes coeficientes "
                     "não valem.")
    if c.abatido:
        saida.append(f"Vento na {c.nome}: arco mais abatido que 1/10 do vão, sem linha na tabela. Usada a maior sucção entre a linha de 1/10 e o telhado plano; "
                     f"nas terças, telhas e fixações junto às bordas, cpe {_c(vc.cpe_medio(vc.DUAS_AGUAS, 0.0, c.h / c.b))}.")
    return saida


def _ressalvas(c: Cobertura) -> list[str]:
    if c.forma == vc.EM_ARCO:
        saida = _ressalvas_do_arco(c)
        if c.coberto < COBERTO:
            saida.append(f"Vento na {c.nome}: as terças cobrem {100 * c.coberto:.0f} % do retângulo do telhado. Confira se faltam terças.")
        return saida
    saida = [f"Vento na {c.nome}: na faixa de {_n(faixa_local(c), 1)} m junto às bordas, a sucção local chega a "
             f"cpe {_c(min(v for v in c.locais_mais_nocivos() if v is not None))}. As terças são verificadas com ela; confira à parte as telhas e as fixações."]
    if c.coberto < COBERTO:
        saida.append(f"Vento na {c.nome}: as terças cobrem {100 * c.coberto:.0f} % do retângulo do telhado. Telhado recortado ou de quatro águas não está nas "
                     "tabelas de planta retangular: confira os coeficientes e se faltam terças.")
    if c.t1 - c.t0 < 0.95 * c.b or c.t1 - c.t0 < 0.95 * c.a:
        saida.append(f"Vento na {c.nome}: a cumeeira está na menor dimensão; os coeficientes da norma são para a cumeeira na maior.")
    if c.forma == vc.DUAS_AGUAS and min(c.inclinacoes) > 0 and abs(c.inclinacoes[0] - c.inclinacoes[1]) > MESMA_AGUA:
        saida.append(f"Vento na {c.nome}: águas com inclinações diferentes; a tabela é de telhado simétrico e cada água usou a sua inclinação.")
    return saida


# --- as cargas ------------------------------------------------------------------------------------------------------
def nome_com_cpi(caso: str, cpi: float) -> str:
    return f"{caso} cpi {_c(cpi)}"


def pressao_dinamica(edificio, c: Cobertura) -> float:
    v = edificio.vento
    return fv.q(fv.vk(v.v0, v.s1, fv.s2(c.z, v.categoria, CLASSE), v.s3))


def ligado(edificio) -> bool:
    return pm.e_metalico(edificio) and edificio.vento.cobertura and edificio.vento.informado


def com_cpi(edificio) -> bool:
    """Se os casos de vento se desdobram pelos cpi: pelo telhado, pelas paredes ou pelos dois."""
    return ligado(edificio) or vpa.ligado(edificio)


def avisos_do_edificio(edificio) -> list[str]:
    if not ligado(edificio):
        return vpa.avisos_do_edificio(edificio)
    achadas, avisos = coberturas(edificio)
    for c in achadas:
        avisos += _ressalvas(c)
        if c.forma == vc.UMA_AGUA and not any(c.ce(k.angulo).a_45 for k in edificio.vento.casos):
            avisos.append(f"Vento na {c.nome}: a norma tem coeficientes próprios, em parte maiores, para o vento a 45°. Acrescente esses casos na aba Vento.")
        if any(c.ce(k.angulo).obliquo for k in edificio.vento.casos):
            avisos.append(f"Vento oblíquo na {c.nome}: usados os coeficientes da direção principal mais próxima.")
    return avisos + vpa.avisos_do_edificio(edificio)


def com_vento_na_cobertura(edificio, snap: ct.AnalysisSnapshot, angulos: dict[str, float]) -> tuple[ct.AnalysisSnapshot, list[str]]:
    """Desdobra cada caso de vento (`angulos`: nome → rad) pelos cpi e põe a pressão do telhado nas barras das terças e a das paredes nos
    pilares (MET.21e)."""
    if not com_cpi(edificio) or not angulos:
        return snap, []
    achadas, avisos = coberturas(edificio)[0] if ligado(edificio) else [], avisos_do_edificio(edificio)
    paredes = vpa.Paredes(edificio, snap) if vpa.ligado(edificio) else None
    if paredes is not None:
        avisos += paredes.avisos
    if not achadas and not (paredes and paredes.fachadas):
        return snap, avisos
    inicio = {round(math.degrees(k.angulo), 6): k.cota_inicial for k in edificio.vento.casos}
    nos_pilares = list(snap.cargas_concentradas)
    cpis = sorted({edificio.vento.cpi_max, edificio.vento.cpi_min}, reverse=True)
    barras = _barras_das_tercas(snap)
    novos, nodais, cargas = [], [x for x in snap.cargas_nodais if x.caso not in angulos], list(snap.cargas)
    for caso in snap.casos:
        if caso.id not in angulos:
            novos.append(caso)
            continue
        for cpi in cpis:
            nome = nome_com_cpi(caso.id, cpi)
            novos.append(replace(caso, id=nome, descricao=f"{caso.descricao}; pressão interna com cpi = {_c(cpi)}", tipo=cb.VENTO))
            nodais += [replace(x, id=ct.id_curto("CV", nome, x.no), caso=nome) for x in snap.cargas_nodais if x.caso == caso.id]
            for c in achadas:
                cargas += _cargas(c, pressao_dinamica(edificio, c), nome, angulos[caso.id], cpi, barras)
            if paredes is not None:
                uniformes, no_no = paredes.cargas(nome, angulos[caso.id], cpi, inicio.get(round(math.degrees(angulos[caso.id]), 6)))
                cargas += uniformes
                nos_pilares += no_no
    return replace(snap, casos=tuple(novos), cargas_nodais=tuple(nodais), cargas=tuple(cargas), cargas_concentradas=tuple(nos_pilares),
                   hash=""), avisos


# --- sucção local (MET.21e, D-3110) ---------------------------------------------------------------------------------
def faixa_local(c: Cobertura) -> float:
    """m: a largura da faixa de sucção alta junto às bordas e à cumeeira, o menor entre h e 0,15·b (figura da Tabela 7)."""
    return min(c.h, 0.15 * c.b)


def _na_faixa(p: Pano, a: float, b: float) -> float:
    """A parte da largura do pano entre `a` e `b` na transversal."""
    meia = _em_planta(p) / 2
    return max(0.0, min(p.s + meia, b) - max(p.s - meia, a)) / (2 * meia)


def _acrescimos_do_arco(c: Cobertura, p: Pano, coef: Coeficientes):
    """Tabela 17: as partes A1 e D1, nas duas extremidades do comprimento (D-3981). No arco abatido, também as bordas do telhado plano."""
    y = faixa_local(c) if c.abatido else 0.0
    borda = vc.cpe_medio(vc.DUAS_AGUAS, 0.0, c.h / c.b) if c.abatido else 0.0
    no_beiral = min(1.0, _na_faixa(p, c.s0, c.s0 + y) + _na_faixa(p, c.s1 - y, c.s1))
    cortes = sorted({c.t0, c.t0 + y, c.t0 + c.ponta, c.t1 - c.ponta, c.t1 - y, c.t1})
    for f0, f1, ce in coef.faixas(p.s, _em_planta(p) / 2):
        for t0, t1 in zip(cortes, cortes[1:]):
            a, b = max(p.t0, f0, t0), min(p.t1, f1, t1)
            if b - a < 1e-6:
                continue
            meio = (a + b) / 2
            longe = min(meio - c.t0, c.t1 - meio)                       # do oitão mais próximo
            ponta = min(0.0, vc.PONTA_DO_ARCO - ce) if longe < c.ponta else 0.0
            na_borda = min(ponta, borda - ce)
            mais = na_borda if longe < y else no_beiral * na_borda + (1.0 - no_beiral) * ponta
            if mais < 0.0:
                yield a, b, mais


def _acrescimos(c: Cobertura, p: Pano, coef: Coeficientes):
    """(t0, t1, ΔCe médio na largura do pano) da sucção local sobre a do caso de vento; ΔCe negativo."""
    if c.forma == vc.EM_ARCO:
        yield from _acrescimos_do_arco(c, p, coef)
        return
    y, x = faixa_local(c), c.x
    oitao, perto, longe, cumeeira = c.locais(p.s)
    no_beiral = min(1.0, _na_faixa(p, c.s0, c.s0 + y) + _na_faixa(p, c.s1 - y, c.s1))
    no_alto = min(1.0 - no_beiral, _na_faixa(p, c.s_meio - y, c.s_meio + y)) if cumeeira is not None else 0.0
    cortes = sorted({min(max(t, c.t0), c.t1) for t in (c.t0, c.t0 + y, c.t0 + x, c.t1 - x, c.t1 - y, c.t1)})
    for f0, f1, ce in coef.faixas(p.s):
        for t0, t1 in zip(cortes, cortes[1:]):
            a, b = max(p.t0, f0, t0), min(p.t1, f1, t1)
            if b - a < 1e-6:
                continue
            do_oitao = min((a + b) / 2 - c.t0, c.t1 - (a + b) / 2)
            if do_oitao < y:                                                     # junto ao oitão, o pano inteiro
                yield a, b, min(0.0, oitao - ce)
            else:
                yield a, b, no_beiral * min(0.0, (perto if do_oitao < x else longe) - ce) + (no_alto * min(0.0, cumeeira - ce) if no_alto else 0.0)


def com_succao_local(edificio, snap: ct.AnalysisSnapshot) -> tuple[ct.AnalysisSnapshot | None, dict[str, str]]:
    """O pórtico só com o que a sucção local acrescenta às terças e às longarinas, um caso por direção de vento, e {caso de vento: caso do
    acréscimo}. Serve a elas e a mais nenhuma peça (6.1.1). (None, {}) quando não há."""
    if not com_cpi(edificio):
        return None, {}
    from estructo.analitico.vento import nome_do_caso
    achadas, barras = coberturas(edificio)[0] if ligado(edificio) else [], _barras_das_tercas(snap)
    paredes = vpa.Paredes(edificio, snap) if vpa.ligado(edificio) and any(b.funcao == bm.LONGARINA for b in edificio.barras_metalicas) else None
    casos, cargas, de_qual = [], [], {}
    for k in edificio.vento.casos:
        direcao = nome_do_caso(k.angulo, 0)
        meus = [x for x in snap.casos if x.tipo == cb.VENTO and x.id.startswith(f"{direcao} ")]
        if not meus:
            continue
        nome, novas = f"{direcao} sucção local", []
        for c in achadas:
            novas += _cargas_nas_tercas(c, pressao_dinamica(edificio, c), nome, barras, lambda p, c=c, coef=c.ce(k.angulo): _acrescimos(c, p, coef))
        if paredes is not None:
            novas += paredes.succao_local(nome, k.angulo, k.cota_inicial)
        if novas:
            casos.append(replace(meus[0], id=nome, descricao="o que a sucção local acrescenta às terças e às longarinas"))
            cargas += novas
            de_qual.update((x.id, nome) for x in meus)
    if not casos:
        return None, {}
    return replace(snap, casos=tuple(casos), cargas=tuple(cargas), cargas_concentradas=(), cargas_nodais=(), cargas_de_superficie=(),
                   engastamentos=(), deformacoes_impostas=(), hash=""), de_qual


def _barras_das_tercas(snap) -> dict[str, list]:
    """elemento → [(barra, ponta i, ponta j do trecho deformável)]."""
    from estructo.analitico.cargas import _Geometria
    geo, saida = _Geometria(snap), {}
    for b in snap.barras:
        if b.origem and b.origem[0].motivo == barras_soltas.MOTIVO:
            pi, pj, _comp = geo.trecho(b.id)
            saida.setdefault(b.origem[0].elemento_id, []).append((b, pi, pj))
    return saida


def _cargas(c: Cobertura, q: float, caso: str, angulo: float, cpi: float, barras) -> list[ct.CargaBarra]:
    coef = c.ce(angulo)
    return _cargas_nas_tercas(c, q, caso, barras, lambda p: ((t0, t1, ce - dentro) for t0, t1, ce, dentro in
                                                             coef.com_beiral(p, cpi, c.fora_da_parede(p, coef))))


def _cargas_nas_tercas(c: Cobertura, q: float, caso: str, barras, trechos) -> list[ct.CargaBarra]:
    """`trechos(pano)`: (t0, t1, coeficiente de pressão para dentro do telhado) ao longo da terça."""
    v, juntas = c.v, {}
    for p in c.panos:
        cos = 1.0 / math.hypot(1.0, p.rampa)
        normal = (-p.rampa * cos * v[0], -p.rampa * cos * v[1], cos)                 # para fora do telhado
        pressoes = tuple(trechos(p))
        for barra, pi, pj in barras.get(p.terca_id, ()):
            ti, tj = (x[0] * c.u[0] + x[1] * c.u[1] for x in (pi, pj))
            comp = math.dist(pi, pj)
            for f0, f1, cp in pressoes:
                a, b = max(p.t0, f0, min(ti, tj)), min(p.t1, f1, max(ti, tj))
                if b - a < 1e-6:
                    continue
                xa, xb = sorted(abs(t - ti) / abs(tj - ti) * comp for t in (a, b))
                trecho = None if xa < 1e-6 and xb > comp - 1e-6 else (ct.arred(xa), ct.arred(xb))
                soma = juntas.setdefault((barra.id, trecho), [barra, 0.0, 0.0, 0.0])
                for k in range(3):
                    soma[k + 1] -= cp * q * p.largura * normal[k]
    return [ct.CargaBarra(ct.id_curto("CVC", caso, bid, trecho), caso, bid, tuple(ct.arred(x) for x in soma[1:]),
                          (replace(soma[0].origem[0], papel="carga", motivo=VENTO_NA_COBERTURA),), trecho)
            for (bid, trecho), soma in juntas.items() if any(abs(x) > 1e-9 for x in soma[1:])]


def _texto_local(c: Cobertura) -> str:
    def beiral(perto: float, longe: float) -> str:
        if _c(perto) == _c(longe) or 2 * c.x >= c.t1 - c.t0:
            return _c(perto)
        return f"{_c(perto)} até {_n(c.x, 1)} m do oitão, {_c(longe)} no resto"
    oitao, perto, longe, alto = c.locais_mais_nocivos()
    if c.forma == vc.UMA_AGUA:
        lados = {c.no_lado_alto(c.s_meio + d): beiral(*c.locais(c.s_meio + d)[1:3]) for d in (-1e-6, 1e-6)}
        onde = f"nos beirais: {lados[True]}" if lados[True] == lados[False] else f"no beiral alto: {lados[True]}; no beiral baixo: {lados[False]}"
    else:
        onde = f"nos beirais: {beiral(perto, longe)}"
    return f"cpe médio na faixa de {_n(faixa_local(c), 1)} m junto às bordas. Oitões: {_c(oitao)}; {onde}" + (f"; cumeeira: {_c(alto)}" if alto is not None else "")


def quadro(edificio) -> list[tuple[str, list[tuple[str, str]]]]:
    """[(telhado e pressão, [(direção do vento, coeficientes)])] para a tela e o relatório."""
    saida = []
    for c in coberturas(edificio)[0] if ligado(edificio) else ():
        q = pressao_dinamica(edificio, c)
        titulo = f"{c.nome[0].upper()}{c.nome[1:]}, beiral a {_n(c.h, 1)} m: q = {_n(q, 2)} kN/m²"
        por_texto: dict[str, list[str]] = {}
        for k in edificio.vento.casos:
            por_texto.setdefault(c.ce(k.angulo).texto(), []).append(f"{round(math.degrees(k.angulo), 6):g}°")
        if c.forma == vc.EM_ARCO:
            local = f"cpe {_c(vc.PONTA_DO_ARCO)} em {_n(c.ponta, 1)} m de cada extremidade, com vento oblíquo"
            if c.abatido:
                local += f"; {_c(vc.cpe_medio(vc.DUAS_AGUAS, 0.0, c.h / c.b))} na faixa de {_n(faixa_local(c), 1)} m junto às bordas"
            saida.append((titulo, [*((" e ".join(angulos), texto) for texto, angulos in por_texto.items()), ("Só as terças", local)]))
            continue
        saida.append((titulo, [*((" e ".join(angulos), texto) for texto, angulos in por_texto.items()), ("Só as terças", _texto_local(c))]))
    return saida
