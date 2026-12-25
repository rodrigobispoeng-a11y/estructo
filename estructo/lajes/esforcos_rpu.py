"""Extração dos esforços da grelha ao longo de uma RPU (LP.2b, frente «Lajes protendidas», 06/12/2026). Sem Qt.

Como no editor de lajes protendidas do TQS (EAGLPRO, levantamento de 05/12/2026, parafraseado): a RPU recebe os
momentos fletores da grelha das lajes somados numa linha de corte que atravessa a região de onde se extraem os esforços
— a própria faixa da RPU ou, quando há, as RTEs que mandam uma parte dos esforços para ela (divisão em %). O resultado,
em cada estação ao longo da linha da RPU, é o momento total da faixa (absoluto, kN·m) em cada combinação, o momento
por metro de largura da RPU (a média na largura) e os picos por metro ao longo do corte; daí as envoltórias (máximo e
mínimo entre as combinações) que o modo Elevação (LP.3) usa para o traçado e o número de cabos.

Hipóteses (D-1152, conservadoras ou a conferir no TQS):
- O momento por metro de um ponto da laje vem da barra da grelha que passa pelo ponto: a barra em x vale na faixa de
  largura tributária b em torno dela, a barra em y idem; ao longo da barra, interpolação linear entre as estações.
- Grelha de barras sem momento volvente (o torsor das barras não entra): no corte de normal n, o momento por metro é
  m_n = m_x·cos²α + m_y·sen²α (α = ângulo entre n e o eixo x), a transformação do tensor de momentos de placa com
  m_xy = 0 (Timoshenko & Woinowsky-Krieger, «Theory of Plates and Shells», 2.ª ed., 1959, cap. 1, eq. (e) do item 3).
- A linha de corte passa pela estação, perpendicular à RPU girada do ângulo de projeção da RTE (0 = corte
  perpendicular à RPU); a normal do corte é a direção em que o momento se mede.
- A RPU sem RTE recebe 100 % do que cai na própria faixa; com RTE, só o que as RTEs mandam (soma das parcelas).

Convenção de sinal: m > 0 traciona embaixo (a de `lajes.esforcos` e `lajes.visualizar`). Unidades: kN·m e m.
"""
from __future__ import annotations

import math
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Sequence

from estructo.geometria import nucleo
from estructo.geometria.basicas import ponto_no_poligono as _dentro
from estructo.geometria.basicas import caixa as _caixa

Ponto = tuple[float, float]


@dataclass
class CampoBarra:
    """Uma barra de laje da grelha como campo de momentos por metro: `a` → `b` (m) com a largura tributária, as
    abscissas das estações (m, a partir de `a`) e o momento por metro em cada estação e combinação (kN·m/m)."""
    a: Ponto
    b: Ponto
    largura: float
    abscissas: list[float]
    momentos: list[list[float]]          # [estação][combinação]

    def direcao(self) -> tuple[float, float]:
        dx, dy = self.b[0] - self.a[0], self.b[1] - self.a[1]
        n = math.hypot(dx, dy)
        return dx / n, dy / n

    def no_ponto(self, s: float) -> list[float]:
        """Momentos por metro (todas as combinações) na abscissa `s`, interpolados entre as estações."""
        xs = self.abscissas
        if s <= xs[0]:
            return list(self.momentos[0])
        for i in range(1, len(xs)):
            if s <= xs[i]:
                t = 0.0 if xs[i] - xs[i - 1] < 1e-12 else (s - xs[i - 1]) / (xs[i] - xs[i - 1])
                return [m0 + t * (m1 - m0) for m0, m1 in zip(self.momentos[i - 1], self.momentos[i])]
        return list(self.momentos[-1])


@dataclass
class EnvoltoriaRpu:
    """Esforços extraídos ao longo da RPU: estação `s` (m, ao longo da linha de referência), o ponto da estação, o
    momento total da faixa por combinação (kN·m) e os picos por metro no corte (kN·m/m)."""
    rpu_id: str
    largura: float
    combinacoes: list[str]
    s: list[float] = field(default_factory=list)
    pontos: list[Ponto] = field(default_factory=list)
    total: list[list[float]] = field(default_factory=list)          # [estação][combinação], kN·m
    pico_max: list[list[float]] = field(default_factory=list)       # maior m por metro no corte, kN·m/m
    pico_min: list[list[float]] = field(default_factory=list)       # menor m por metro no corte, kN·m/m
    tangentes: list[Ponto] = field(default_factory=list)            # direção da RPU em cada estação (unitária)

    # envoltórias (máximo e mínimo entre as combinações)
    def total_max(self) -> list[float]:
        return [max(v) for v in self.total]

    def total_min(self) -> list[float]:
        return [min(v) for v in self.total]

    def por_metro_max(self) -> list[float]:
        """Média na largura da RPU (momento total ÷ largura), envoltória máxima, kN·m/m."""
        return [v / self.largura for v in self.total_max()]

    def por_metro_min(self) -> list[float]:
        return [v / self.largura for v in self.total_min()]

    def pico_por_metro_max(self) -> list[float]:
        return [max(v) for v in self.pico_max]

    def pico_por_metro_min(self) -> list[float]:
        return [min(v) for v in self.pico_min]

    def por_metro(self, k: int) -> list[float]:
        """Média na largura da RPU na combinação de índice k, kN·m/m."""
        return [v[k] / self.largura for v in self.total]

    def subconjunto(self, nomes) -> "EnvoltoriaRpu":
        """A mesma extração só com as combinações de `nomes` (na ordem desta), por exemplo as quase permanentes."""
        idx = [k for k, c in enumerate(self.combinacoes) if c in set(nomes)]
        return EnvoltoriaRpu(self.rpu_id, self.largura, [self.combinacoes[k] for k in idx], list(self.s),
                             list(self.pontos), [[v[k] for k in idx] for v in self.total],
                             [[v[k] for k in idx] for v in self.pico_max], [[v[k] for k in idx] for v in self.pico_min],
                             list(self.tangentes))


# --- geometria da linha de corte ---------------------------------------------------------------
def _intervalos_no_poligono(origem: Ponto, u: Ponto, poligono: Sequence[Ponto]) -> list[tuple[float, float]]:
    """Trechos [t0, t1] da reta origem + t·u (u unitário) dentro do polígono (simples, qualquer sentido)."""
    ts = []
    n = len(poligono)
    for i in range(n):
        p, q = poligono[i], poligono[(i + 1) % n]
        ex, ey = q[0] - p[0], q[1] - p[1]
        den = u[0] * ey - u[1] * ex
        if abs(den) < 1e-12:
            continue
        wx, wy = p[0] - origem[0], p[1] - origem[1]
        t = (wx * ey - wy * ex) / den
        k = (wx * u[1] - wy * u[0]) / den
        if -1e-12 <= k <= 1.0 + 1e-12:
            ts.append(t)
    ts.sort()
    saida = []
    for t0, t1 in zip(ts, ts[1:]):
        if t1 - t0 < 1e-9:
            continue
        m = (t0 + t1) / 2.0
        if _dentro((origem[0] + m * u[0], origem[1] + m * u[1]), poligono):
            saida.append((t0, t1))
    return saida


_FAIXA_RS = getattr(nucleo.modulo(), "intervalo_na_faixa", None)      # PG.82


def _intervalo_na_faixa(origem: Ponto, u: Ponto, barra: CampoBarra) -> tuple[float, float] | None:
    """Trecho da reta dentro do retângulo de influência da barra (comprimento da barra × largura tributária)."""
    if _FAIXA_RS is not None and (r := _FAIXA_RS(origem, u, barra.a, barra.b, barra.largura)) is not None:
        return r[1:] if r[0] else None
    d = barra.direcao()
    nrm = (-d[1], d[0])
    comp = math.dist(barra.a, barra.b)
    lo, hi = -math.inf, math.inf
    w = (origem[0] - barra.a[0], origem[1] - barra.a[1])
    for eixo, (mn, mx) in ((d, (0.0, comp)), (nrm, (-barra.largura / 2.0, barra.largura / 2.0))):
        p0 = w[0] * eixo[0] + w[1] * eixo[1]
        du = u[0] * eixo[0] + u[1] * eixo[1]
        if abs(du) < 1e-12:
            if not (mn - 1e-12 <= p0 <= mx + 1e-12):
                return None
            continue
        t1, t2 = (mn - p0) / du, (mx - p0) / du
        lo, hi = max(lo, min(t1, t2)), min(hi, max(t1, t2))
    return (lo, hi) if hi - lo > 1e-9 else None


def _sobrepor(a: list[tuple[float, float]], b: tuple[float, float]) -> list[tuple[float, float]]:
    return [(max(t0, b[0]), min(t1, b[1])) for t0, t1 in a if min(t1, b[1]) - max(t0, b[0]) > 1e-9]


def _nas_pontas(antes: list, depois: list) -> list[tuple[float, list[float]]]:
    """[(comprimento, m_n por combinação)] do corte que passa num nó: `antes` e `depois` são os trechos (t0, t1, m_n) das
    barras que acabam e das que começam nele. O corte se parte nas bordas das faixas; em cada parte vale a média dos dois
    lados ou, onde só um tem barra, o valor dele."""
    cortes: list[float] = []
    for t in sorted(t for lado in (antes, depois) for t0, t1, _m in lado for t in (t0, t1)):
        if not cortes or t - cortes[-1] > 1e-6:
            cortes.append(t)
    saida = []
    for t0, t1 in zip(cortes, cortes[1:]):
        tm = (t0 + t1) / 2.0
        lados = [[m for a, b, m in lado if a < tm < b] for lado in (antes, depois)]
        lados = [[sum(v) for v in zip(*ms)] for ms in lados if ms]
        if lados:
            saida.append((t1 - t0, [sum(v) / len(lados) for v in zip(*lados)]))
    return saida


def momento_no_corte(campos: Sequence[CampoBarra], origem: Ponto, normal: Ponto, regiao: Sequence[Ponto],
                     ncomb: int) -> tuple[list[float], list[float], list[float]]:
    """Momento total (kN·m) na linha de corte que passa por `origem` com a `normal` dada (unitária), restrito à
    `regiao`, por combinação; e os picos (máx, mín) por metro m_n ao longo do corte.

    Cada barra entra com o trecho do corte que cai na faixa dela e na região, com m_n = m·cos²α (α entre a barra e
    a normal; D-1152) avaliado no meio do trecho."""
    u = (-normal[1], normal[0])                          # direção da linha de corte
    dentro = _intervalos_no_poligono(origem, u, regiao)
    total = [0.0] * ncomb
    pmax, pmin = [-math.inf] * ncomb, [math.inf] * ncomb
    # o corte que passa exatamente num nó pega as barras que acabam nele e as que começam nele: nos trechos em que as duas
    # cobrem a mesma largura vale a média (`_nas_pontas`), também quando a largura ou a linha muda no nó
    pontas: dict[tuple, tuple[list, list]] = {}

    def soma(comp, mn):
        for k in range(ncomb):
            total[k] += mn[k] * comp
            pmax[k] = max(pmax[k], mn[k])
            pmin[k] = min(pmin[k], mn[k])
    for c in campos:
        faixa = _intervalo_na_faixa(origem, u, c)
        if faixa is None:
            continue
        trechos = _sobrepor(dentro, faixa)
        if not trechos:
            continue
        d = c.direcao()
        cos = d[0] * normal[0] + d[1] * normal[1]
        cos2 = cos ** 2
        if cos2 < 1e-12:
            continue
        comp_barra = math.dist(c.a, c.b)
        for t0, t1 in trechos:
            tm = (t0 + t1) / 2.0
            p = (origem[0] + tm * u[0], origem[1] + tm * u[1])
            s = (p[0] - c.a[0]) * d[0] + (p[1] - c.a[1]) * d[1]
            mn = [m * cos2 for m in c.no_ponto(s)]
            if 1e-6 < s < comp_barra - 1e-6:
                soma(t1 - t0, mn)
                continue
            sinal = 1.0 if cos > 0.0 else -1.0
            chave = (round(sinal * d[0], 6) + 0.0, round(sinal * d[1], 6) + 0.0)
            depois = (s <= 1e-6) == (cos > 0.0)            # a barra fica do lado para onde a normal aponta
            pontas.setdefault(chave, ([], []))[depois].append((t0, t1, mn))
    for lados in pontas.values():
        for comp, mn in _nas_pontas(*lados):
            soma(comp, mn)
    pmax = [0.0 if v == -math.inf else v for v in pmax]
    pmin = [0.0 if v == math.inf else v for v in pmin]
    return total, pmax, pmin


def _comprimento_coberto(campos: Sequence[CampoBarra], origem: Ponto, normal: Ponto, regiao: Sequence[Ponto]) -> float:
    """D-2667: o comprimento (m) da linha de corte dentro da `regiao` e das faixas das barras que ela cruza, sem contar duas
    vezes o que duas barras cobrem (o corte num nó)."""
    u = (-normal[1], normal[0])
    dentro = _intervalos_no_poligono(origem, u, regiao)
    trechos = []
    for c in campos:
        d = c.direcao()
        if (d[0] * normal[0] + d[1] * normal[1]) ** 2 < 1e-12:
            continue
        faixa = _intervalo_na_faixa(origem, u, c)
        if faixa is not None:
            trechos.extend(_sobrepor(dentro, faixa))
    soma, fim = 0.0, -math.inf
    for t0, t1 in sorted(trechos):
        soma += max(0.0, t1 - max(t0, fim))
        fim = max(fim, t1)
    return soma


# --- ao longo da RPU ---------------------------------------------------------------------------
def _estacoes_na_linha(pontos: Sequence[Ponto], passo: float) -> list[tuple[float, Ponto, Ponto]]:
    """(s, ponto, tangente) ao longo da polilinha, com o passo dado e as pontas; nos desvios, a tangente do trecho
    que começa no vértice (no fim, a do último trecho)."""
    saida = []
    s0 = 0.0
    for i, (a, b) in enumerate(zip(pontos, pontos[1:])):
        L = math.dist(a, b)
        if L < 1e-12:
            continue
        t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        n = max(1, math.ceil(L / passo - 1e-9))
        ultimo = i == len(pontos) - 2
        for k in range(n + (1 if ultimo else 0)):
            x = L * k / n
            saida.append((s0 + x, (a[0] + x * t[0], a[1] + x * t[1]), t))
        s0 += L
    return saida


def regioes_da_rpu(pavimento, rpu) -> list[tuple[list[Ponto], float, float]]:
    """[(polígono, fração, ângulo de projeção em graus)] de onde a RPU tira os esforços: as RTEs que a citam na
    divisão (com a % dela) ou, sem nenhuma, a própria faixa com 100 %."""
    from estructo.modelo import protensao_lajes as pl
    saida = [(list(t.contorno), float(t.divisao[rpu.id]) / 100.0, float(t.angulo_projecao))
             for t in getattr(pavimento, "rtes", []) or [] if rpu.id in t.divisao and len(t.contorno) >= 3]
    return saida or [(pl.contorno(rpu), 1.0, 0.0)]


def _na_caixa(campos: Sequence[CampoBarra], poligono: Sequence[Ponto], folga: float = 1e-6) -> list[CampoBarra]:
    """RR.19 (15/12/2026): só as barras cuja faixa de influência (`_intervalo_na_faixa`: comprimento × largura
    tributária) toca a caixa do polígono, na ordem de `campos`. O corte de `momento_no_corte` fica dentro do
    polígono, então uma barra fora da caixa nunca tem trecho nele: o resultado é o mesmo, com uma conta por barra
    perto em vez de uma por barra do pavimento em cada estação (OBRA-7: ~4.000 barras × centenas de estações)."""
    x0, y0, x1, y1 = _caixa(poligono)
    saida = []
    for c in campos:
        d = c.direcao()
        h = c.largura / 2.0
        n = (-d[1] * h, d[0] * h)
        cx0, cy0, cx1, cy1 = _caixa(((c.a[0] + n[0], c.a[1] + n[1]), (c.a[0] - n[0], c.a[1] - n[1]),
                                      (c.b[0] + n[0], c.b[1] + n[1]), (c.b[0] - n[0], c.b[1] - n[1])))
        if cx0 <= x1 + folga and cx1 >= x0 - folga and cy0 <= y1 + folga and cy1 >= y0 - folga:
            saida.append(c)
    return saida


def extrair(campos: Sequence[CampoBarra], combinacoes: Sequence[str], rpu, regioes, passo: float = 0.10) -> EnvoltoriaRpu:
    """Momentos da RPU estação a estação, ao longo do eixo da faixa (linha de referência deslocada para o meio da
    largura), a cada `passo` m. `regioes` como em `regioes_da_rpu`.
    D-2667: com RTE, o pico fica por metro da RPU, como o médio (total ÷ largura da RPU), a força P/b e a seção: pico na laje ×
    (Σ fração·comprimento do corte na RTE)/b. Antes ele ficava por metro de laje e, com a RTE mais larga que a RPU, o «positivo
    máximo» das tensões, dos cabos e da passiva perdia para o médio (contra a segurança)."""
    from estructo.modelo import protensao_lajes as pl
    esq, dir_ = pl.deslocamentos_laterais(rpu)
    eixo = pl.polilinha_deslocada(rpu.pontos, (esq + dir_) / 2.0)
    nc = len(combinacoes)
    env = EnvoltoriaRpu(rpu.id, float(rpu.largura), list(combinacoes))
    perto = [_na_caixa(campos, poligono) for poligono, _f, _a in regioes]          # RR.19
    faixa = [tuple(map(float, q)) for q in pl.contorno(rpu)]
    com_rte = any([tuple(map(float, q)) for q in poligono] != faixa for poligono, _f, _a in regioes)
    for s, p, t in _estacoes_na_linha(eixo, passo):
        total, pmax, pmin, coberto = [0.0] * nc, [-math.inf] * nc, [math.inf] * nc, 0.0
        for (poligono, fracao, angulo), campos_perto in zip(regioes, perto):
            g = math.radians(angulo)
            normal = (t[0] * math.cos(g) - t[1] * math.sin(g), t[0] * math.sin(g) + t[1] * math.cos(g))
            tot, mx, mn = momento_no_corte(campos_perto, p, normal, poligono, nc)
            if com_rte:
                coberto += fracao * _comprimento_coberto(campos_perto, p, normal, poligono)
            for k in range(nc):
                total[k] += fracao * tot[k]
                pmax[k] = max(pmax[k], mx[k])
                pmin[k] = min(pmin[k], mn[k])
        if com_rte:
            pmax, pmin = ([v * coberto / env.largura if math.isfinite(v) else v for v in q] for q in (pmax, pmin))
        env.s.append(s)
        env.pontos.append(p)
        env.tangentes.append(t)
        env.total.append(total)
        env.pico_max.append([0.0 if v == -math.inf else v for v in pmax])
        env.pico_min.append([0.0 if v == math.inf else v for v in pmin])
    return env


def vigas_protendidas(pavimento) -> dict[str, float]:
    """D-2662: {id: largura (m)} das vigas do pavimento marcadas como protendidas (`campos_da_grelha`)."""
    from estructo.modelo.elementos import viga_protendida
    return {str(v.id): float(v.b) for v in getattr(pavimento, "vigas", []) or [] if viga_protendida(v) and float(v.b) > 0.0}


def campos_da_grelha(proc, lajes_ids, finalidade: str | None = "ELU", extras=(),
                     vigas: dict[str, float] | None = None) -> tuple[list[CampoBarra], list[str]]:
    """As barras de laje da grelha resolvida `proc` (`vigas.processamento.ProcessamentoGrelha`) das lajes `lajes_ids`
    como campos de momento por metro, m = −Σ f·My / b em cada combinação da `finalidade` (a mesma conta de
    `lajes.visualizar.diagramas`); `finalidade` None = todas as combinações (ELU e serviço, para o modo Elevação).
    `extras`: combinações a mais, depois das da grelha (HIPER, ATOPRO, ALÍVIO da LP.4b).
    `vigas`: {id: bw} das vigas protendidas (`vigas_protendidas`), cujas barras entram como as de laje, com m = M / bw
    (D-2662): a RPU lançada sobre a viga protendida tira os esforços da viga. A viga armada dentro da região não entra.
    Medido na OBRA-7 (RPU-####.DAT do TQS V26 contra o FOR####M.GRE resolvido): 07-TIPO-01, RPU 26 sobre a V504 (20/80), até
    22,7 tf·m/m de peso próprio; 04-TÉRREO, RPU 5 com a V201 (20/70, armada) na região, só as barras de laje."""
    from estructo.analitico import combinacoes as cm
    from estructo.lajes.esforcos import _direcao
    snap = proc.snapshot
    ids = set(map(str, lajes_ids))
    combs = [c for c in proc.combinacoes if finalidade is None or c.finalidade == finalidade] + list(extras)
    casos = sorted({caso for c in combs for caso, _f in c.parcelas})
    campos = []
    for b in snap.barras:
        if b.tipo == "grelha_viga":
            largura = (vigas or {}).get(str(b.origem[0].elemento_id), 0.0) if b.origem else 0.0
        else:
            largura = float(b.largura_tributaria or 0.0) if b.tipo == "grelha_laje" and \
                str(b.origem[0].elemento_id) in ids and _direcao(b) is not None else 0.0
        if not largura > 0.0:
            continue
        pts, ms = [], []
        for e in cm.estacoes(snap, b.id):
            q = cm.ponto_da_estacao(snap, e)
            my = {caso: float(cm.esforcos_na_estacao(snap, proc.resultados[caso], e)[4]) for caso in casos}
            pts.append((float(q[0]), float(q[1])))
            ms.append([-sum(f * my[caso] for caso, f in c.parcelas) / largura for c in combs])
        if len(pts) < 2 or math.dist(pts[0], pts[-1]) < 1e-9:
            continue
        a = pts[0]
        campos.append(CampoBarra(a, pts[-1], largura, [math.dist(a, q) for q in pts], ms))
    return campos, [c.nome for c in combs]


# RR.19 (15/12/2026): os campos da última grelha pedida, dentro de `campos_guardados()`. Cada RPU do pavimento pedia
# os campos de TODAS as lajes da mesma grelha de novo (OBRA-7, 22 RPUs no tipo: ~100 s de processador no pórtico). A
# chave tem a identidade dos objetos de entrada (guardados aqui, para o id não ser reaproveitado) e o conteúdo das
# combinações; fora do bloco nada fica guardado (a grelha não fica presa na memória). Um bloco por vez em cada processo:
# a memória é do módulo, sem trava (os chamadores de hoje rodam numa linha só).
_CAMPOS: dict = {"ativo": 0, "chave": None, "entradas": None, "valor": None}


@contextmanager
def campos_guardados():
    """Bloco em que as RPUs da mesma grelha reaproveitam os campos de momento (`envoltoria_da_rpu`)."""
    _CAMPOS["ativo"] += 1
    try:
        yield
    finally:
        _CAMPOS["ativo"] -= 1
        if not _CAMPOS["ativo"]:
            _CAMPOS.update(chave=None, entradas=None, valor=None)


def _campos(proc, lajes_ids, finalidade, extras, vigas=None):
    das_vigas = {"vigas": vigas} if vigas else {}
    if not _CAMPOS["ativo"]:
        return campos_da_grelha(proc, lajes_ids, finalidade, extras, **das_vigas)
    extras = list(extras)
    entradas = (proc, proc.snapshot, proc.resultados, proc.combinacoes, tuple(proc.resultados.values()))
    chave = (tuple(id(x) for x in entradas[:4]), tuple(id(x) for x in entradas[4]), tuple(map(str, lajes_ids)), tuple(sorted(das_vigas.get("vigas", {}).items())),
             finalidade, tuple((c.nome, c.finalidade, tuple(c.parcelas)) for c in extras),
             tuple((c.nome, c.finalidade, tuple(c.parcelas)) for c in proc.combinacoes))
    if _CAMPOS["chave"] != chave:
        _CAMPOS.update(chave=None, entradas=None, valor=None)
        valor = campos_da_grelha(proc, lajes_ids, finalidade, extras, **das_vigas)
        _CAMPOS.update(chave=chave, entradas=entradas, valor=valor)
    campos, nomes = _CAMPOS["valor"]
    return list(campos), list(nomes)


def envoltoria_da_rpu(proc, pavimento, rpu, passo: float = 0.10, finalidade: str | None = "ELU",
                      extras=()) -> EnvoltoriaRpu:
    """Atalho: campos da grelha das lajes e das vigas protendidas do pavimento, regiões da RPU (RTEs ou a faixa) e a extração."""
    campos, nomes = _campos(proc, [la.id for la in pavimento.lajes], finalidade, extras, vigas_protendidas(pavimento))
    return extrair(campos, nomes, rpu, regioes_da_rpu(pavimento, rpu), passo)
