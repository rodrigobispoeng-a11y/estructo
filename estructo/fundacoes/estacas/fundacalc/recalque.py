"""Recalque da estaca: Aoki & Lopes (1975) com Steinbrenner até o indeslocável, mais o encurtamento elástico do fuste.

Portado do FundaCalc (`analise.py`, mesmo autor; ordem do Eng. Rodrigo de 15/11/2026: estaca pelo motor do FundaCalc)
SEM mudar o cálculo: as funções abaixo são as do FundaCalc, com os imports do Estructo. Os testes de oráculo do
FundaCalc vieram juntos (`tests/test_recalque_estacas_fundacalc.py`). Acrescentado no Estructo (28/11/2026, bacia de
recalques): `recalques_do_bloco`, a mesma superposição de Mindlin com as estacas reais do bloco, cada uma com a sua carga.

O esforço normal é transferido ao solo proporcionalmente às resistências do método adotado (atrito por trecho e ponta),
as cargas são discretizadas e o recalque no ponto logo abaixo da ponta sai da solução de Mindlin, com o artifício de
Steinbrenner até o indeslocável. Unidades: m, kN, kPa.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.fundacoes.estacas.fundacalc import calculo as calc
from estructo.fundacoes.estacas.fundacalc import parametros as pm

TOL = 1e-9
KGF_CM2_KPA = 98.0665


def _solo_em(z: float, camadas: list[calc.Camada]) -> str:
    if not camadas:
        raise calc.ErroEntrada("Informe as camadas de solo.")
    for c in camadas:
        if c.topo - TOL <= z <= c.base + TOL:
            return c.solo
    return max(camadas, key=lambda c: c.base).solo


def _spt_topo(z: float, trechos: list[calc.Trecho]) -> float:
    """NSPT lido na cota do topo do intervalo (maior leitura com cota ≤ z; 0 acima da 1ª)."""
    lidos = [t for t in trechos if t.z_inf <= z + TOL]
    return lidos[-1].n if lidos else 0.0


def modulo_solo(solo: str, n: float, tipo: str, par: pm.Parametros) -> tuple[float, float]:
    """Es (kPa) e ν: Es = α·K·N (Cintra & Aoki, 2010), K de Aoki-Velloso do solo (o equivalente,
    na rocha, com N = Nmáx), α pelo tipo de estaca; N ≥ 1. ν pela classe do solo."""
    if solo in pm.ROCHAS:
        solo, n = calc.solo_equivalente(solo, par), par.n_max
    alfa = par.alfa_es[pm.GRUPO_ES[tipo]]
    es = alfa * par.solos[solo]["K"] * 1000 * max(min(n, par.n_max), 1.0)
    return es, par.nu_solo[par.classe_solo(solo)]


def _cotas(a: float, b: float, trechos: list[calc.Trecho], camadas: list[calc.Camada]) -> list[float]:
    """Cotas de a a b: extremos, cotas inteiras do SPT e divisas de camadas."""
    cotas = {a, b}
    cotas |= {t.z_inf for t in trechos if a + TOL < t.z_inf < b - TOL}
    cotas |= {z for c in camadas for z in (c.topo, c.base) if a + TOL < z < b - TOL}
    return sorted(cotas)


def transferencia(res: calc.Resultado) -> tuple[list[tuple[float, float, float]], float, float]:
    """Atrito último por trecho (z_sup, z_inf, ΔR em kN), resistência de ponta e total do método
    adotado (menor carga admissível; média dos métodos se o critério for a média; o
    escolhido, se houver)."""
    ao, dq = res.aoki, res.decourt

    def trecho(l: calc.LinhaFuste) -> tuple[float, float]:
        fim = min(l.trecho.z_inf, res.estaca.ponta)
        return fim - l.dl, fim

    def de_aoki():
        return [(*trecho(l), l.delta_r) for l in ao.linhas]

    def de_decourt():
        return [(*trecho(l), l.coef1 * dq.rl * res.geometria.u * l.dl) for l in dq.linhas]

    def de_teixeira():
        tx = res.teixeira
        return [(*trecho(l), tx.rl * res.geometria.u * l.dl) for l in tx.linhas]

    metodos = {pm.AOKI: (ao, de_aoki), pm.DECOURT: (dq, de_decourt)}
    if res.teixeira is not None:
        metodos[pm.TEIXEIRA] = (res.teixeira, de_teixeira)
    if res.tracao.criterio == "média dos métodos":
        listas = [f() for _, f in metodos.values()]
        atrito = [(x[0][0], x[0][1], sum(t[2] for t in x) / len(x)) for x in zip(*listas)]
        k = len(metodos)
        return (atrito, sum(r.Rp for r, _ in metodos.values()) / k,
                sum(r.R for r, _ in metodos.values()) / k)
    r, f = metodos.get(res.metodo_unico) or min(metodos.values(), key=lambda m: m[0].padm)
    return f(), r.Rp, r.R


def mindlin(q: float, c: float, r: float, z: float, es: float, nu: float) -> float:
    """Recalque (m) no ponto a profundidade z e distância horizontal r de uma carga vertical q
    (kN) aplicada à profundidade c num semiespaço (Es em kPa)."""
    r1 = math.sqrt(r * r + (z - c) ** 2)
    r2 = math.sqrt(r * r + (z + c) ** 2)
    a = 3 - 4 * nu
    termo = (a / r1 + (8 * (1 - nu) ** 2 - a) / r2 + (z - c) ** 2 / r1 ** 3
             + (a * (z + c) ** 2 - 2 * c * z) / r2 ** 3 + 6 * c * z * (z + c) ** 2 / r2 ** 5)
    return q * (1 + nu) / (8 * math.pi * es * (1 - nu)) * termo


@dataclass
class ResultadoRecalque:
    carga: float                  # kN (característica)
    qp: float                     # kN transmitida pela ponta
    ws: float                     # m, recalque do solo abaixo da ponta
    wp: float                     # m, encurtamento elástico
    camadas: list[dict] = field(default_factory=list)  # z_sup, z_inf, solo, NSPT, Es, ν
    # grupo (Aoki & Lopes com as cargas de todas as estacas): ws é o da estaca mais recalcada
    ws_isolada: float = 0.0       # m, a mesma estaca sozinha
    ws_estacas: list[float] = field(default_factory=list)  # m, recalque do solo em cada estaca
    estaca_critica: int = 0       # índice (em grupo.posicoes) da estaca mais recalcada

    @property
    def w(self) -> float:
        return self.ws + self.wp

    @property
    def w_isolada(self) -> float:
        return (self.ws_isolada or self.ws) + self.wp

    @property
    def fator_grupo(self) -> float:
        """Recalque do grupo / recalque da estaca isolada (mesma carga por estaca)."""
        return self.w / self.w_isolada if self.w_isolada > 0 else 1.0


def largura_bloco(res: calc.Resultado) -> float:
    """Menor largura (m) do bloco envolvente das estacas (0 sem grupo)."""
    if res.grupo is None:
        return 0.0
    xs = [p[0] for p in res.grupo.posicoes]
    ys = [p[1] for p in res.grupo.posicoes]
    return min(max(xs) - min(xs), max(ys) - min(ys)) + res.geometria.d


def profundidade_indeslocavel(res: calc.Resultado, par: pm.Parametros) -> float:
    """Distância da ponta ao indeslocável: a informada, ao menos até o fim da sondagem (se
    marcado nos Parâmetros) e, no grupo, ao menos k·B (menor largura do bloco), pois o bulbo de
    tensões do grupo vai mais fundo que o da estaca isolada."""
    prof = max(par.indeslocavel_m, 0.0)
    if par.indeslocavel_fim_sondagem:
        prof = max(prof, res.trechos[-1].z_inf - res.estaca.ponta)
    if res.grupo is not None:
        prof = max(prof, par.indeslocavel_grupo * largura_bloco(res))
    return prof


def recalque(res: calc.Resultado, camadas: list[calc.Camada], par: pm.Parametros,
             carga: float, n1: int = 4, n2: int = 40, passo: float = 0.02) -> ResultadoRecalque:
    """Aoki & Lopes (1975) no ponto do eixo logo abaixo da ponta, com Steinbrenner até o
    indeslocável (par.indeslocavel_m abaixo da ponta), mais o encurtamento elástico do fuste.

    Com efeito de grupo (res.grupo), cada estaca recebe a mesma carga e o recalque do solo sob
    uma estaca soma as parcelas de Mindlin das cargas de todas as estacas do bloco (as das
    vizinhas aplicadas à distância entre os eixos) — a superposição do próprio método de Aoki &
    Lopes. Vale o recalque da estaca mais recalcada."""
    e, geo = res.estaca, res.geometria
    if carga <= 0:
        return ResultadoRecalque(carga, 0.0, 0.0, 0.0)
    atrito, rp, r_total = transferencia(res)
    fator = carga / r_total
    qp = rp * fator
    raio, raio_p = geo.d / 2, geo.d_ponta / 2        # Franki: carga de ponta na base alargada
    cargas = []  # (q, c, r)
    for a, b, d in atrito:
        partes = max(1, math.ceil((b - a) / passo))
        for k in range(partes):
            cargas.append((d * fator / partes, a + (k + 0.5) * (b - a) / partes, raio))
    for k in range(n2):  # anéis de mesma largura radial na ponta; n1 setores: mesmo r no eixo
        r_in, r_out = raio_p * k / n2, raio_p * (k + 1) / n2
        area = r_out ** 2 - r_in ** 2
        r_c = 2 / 3 * (r_out ** 3 - r_in ** 3) / area
        cargas.append((qp * area / raio_p ** 2, e.ponta, r_c))
    base = e.ponta + profundidade_indeslocavel(res, par)
    fim_spt = res.trechos[-1].z_inf
    zs = _cotas(e.ponta, base, res.trechos, camadas) if base <= fim_spt + TOL else \
        sorted(set(_cotas(e.ponta, fim_spt, res.trechos, camadas)) | {base})
    subcamadas = []
    for a, b in zip(zs, zs[1:]):
        solo = _solo_em((a + b) / 2, camadas)
        nspt = min(_spt_topo(a, res.trechos), par.n_max)
        subcamadas.append((a, b, solo, nspt, *modulo_solo(solo, nspt, e.tipo, par)))

    def recalque_solo(distancias: list[float]) -> tuple[float, list[dict]]:
        """Recalque sob uma estaca, com as vizinhas às distâncias dadas (a própria: r da carga)."""
        fontes = cargas + [(q, c, dist) for dist in distancias for q, c, _ in cargas]
        ws, tabela = 0.0, []
        for a, b, solo, nspt, es, nu in subcamadas:
            dw = sum(mindlin(q, c, r, a, es, nu) - mindlin(q, c, r, b, es, nu)
                     for q, c, r in fontes)
            ws += dw
            tabela.append({"z_sup": a, "z_inf": b, "solo": solo, "n": nspt,
                           "es": es / KGF_CM2_KPA, "nu": nu, "dw": dw})
        return ws, tabela

    ws, tabela = recalque_solo([])
    ws_isolada, ws_estacas, critica = 0.0, [], 0
    if res.grupo is not None:
        ws_isolada = ws
        pos = res.grupo.posicoes
        vizinhas = [sorted(round(math.dist(p, q), 6) for j, q in enumerate(pos) if j != i)
                    for i, p in enumerate(pos)]
        calculados: dict[tuple, tuple[float, list[dict]]] = {}   # estacas simétricas: uma vez
        for dists in vizinhas:
            if tuple(dists) not in calculados:
                calculados[tuple(dists)] = recalque_solo(dists)
        ws_estacas = [calculados[tuple(d)][0] for d in vizinhas]
        critica = max(range(len(pos)), key=lambda i: ws_estacas[i])
        ws, tabela = calculados[tuple(vizinhas[critica])]
    # encurtamento elástico: ∫N dz/(A·E)
    ecs = calc.modulo_concreto(res.estrutural.fck_concreto, par) * 1000
    zs_fuste = _cotas(e.topo, e.ponta, res.trechos, camadas)
    integral = 0.0
    for a, b in zip(zs_fuste, zs_fuste[1:]):
        n_a = carga * (1 - _acumulado(atrito, a) / r_total)
        n_b = carga * (1 - _acumulado(atrito, b) / r_total)
        integral += (n_a + n_b) / 2 * (b - a)
    wp = integral / (geo.ac * ecs)
    return ResultadoRecalque(carga, qp, ws, wp, tabela, ws_isolada, ws_estacas, critica)


def _acumulado(atrito: list[tuple[float, float, float]], z: float) -> float:
    return sum(d * min(max((z - a) / (b - a), 0.0), 1.0) for a, b, d in atrito if b > a)


# ---------------------------------------------------------------- acrescentado no Estructo (28/11/2026)
def resposta_do_grupo(res: calc.Resultado, camadas: list[calc.Camada], par: pm.Parametros,
                      estacas: list[tuple[float, float]], n2: int = 40, passo: float = 0.02, *,
                      resistencias=None, modulo=None):
    """(g, wp) para 1 kN: g(dist) = recalque do solo (m) sob a estaca pela carga na estaca a `dist` (None: a própria),
    com a memória das distâncias já calculadas; wp = encurtamento do fuste (m). As posições (x, y) só fixam o
    indeslocável do grupo (ver `recalques_do_bloco`). `resistencias`: (atrito por trecho, ponta, total) no lugar da
    `transferencia`; `modulo(solo, a, b)`: (Es em kPa, ν) da subcamada no lugar de `modulo_solo` (SE.9)."""
    e, geo = res.estaca, res.geometria
    atrito, rp, r_total = resistencias or transferencia(res)
    fator = 1.0 / r_total
    raio, raio_p = geo.d / 2, geo.d_ponta / 2
    unit = []
    for a, b, d in atrito:
        partes = max(1, math.ceil((b - a) / passo))
        for k in range(partes):
            unit.append((d * fator / partes, a + (k + 0.5) * (b - a) / partes, raio))
    qp = rp * fator
    for k in range(n2):
        r_in, r_out = raio_p * k / n2, raio_p * (k + 1) / n2
        area = r_out ** 2 - r_in ** 2
        r_c = 2 / 3 * (r_out ** 3 - r_in ** 3) / area
        unit.append((qp * area / raio_p ** 2, e.ponta, r_c))
    prof = profundidade_indeslocavel(res, par)
    if len(estacas) > 1:
        xs, ys = [p[0] for p in estacas], [p[1] for p in estacas]
        prof = max(prof, par.indeslocavel_grupo * (min(max(xs) - min(xs), max(ys) - min(ys)) + geo.d))
    base = e.ponta + prof
    fim_spt = res.trechos[-1].z_inf
    zs = _cotas(e.ponta, base, res.trechos, camadas) if base <= fim_spt + TOL else \
        sorted(set(_cotas(e.ponta, fim_spt, res.trechos, camadas)) | {base})
    sub = []
    for a, b in zip(zs, zs[1:]):
        solo = _solo_em((a + b) / 2, camadas)
        nspt = min(_spt_topo(a, res.trechos), par.n_max)
        sub.append((a, b, *(modulo(solo, a, b) if modulo else modulo_solo(solo, nspt, e.tipo, par))))
    resposta: dict[float | None, float] = {}

    def g(dist):
        """Recalque (m) sob a estaca por carga unitária na estaca a `dist` (None: a própria)."""
        if dist not in resposta:
            resposta[dist] = sum(mindlin(q, c, r if dist is None else dist, a, es, nu)
                                 - mindlin(q, c, r if dist is None else dist, b, es, nu)
                                 for a, b, es, nu in sub for q, c, r in unit)
        return resposta[dist]
    ecs = calc.modulo_concreto(res.estrutural.fck_concreto, par) * 1000
    zs_fuste = _cotas(e.topo, e.ponta, res.trechos, camadas)
    integral = 0.0
    for a, b in zip(zs_fuste, zs_fuste[1:]):
        integral += (2 - (_acumulado(atrito, a) + _acumulado(atrito, b)) / r_total) / 2 * (b - a)
    wp_unit = integral / (geo.ac * ecs)
    return g, wp_unit


def flexibilidade_do_grupo(res: calc.Resultado, camadas: list[calc.Camada], par: pm.Parametros,
                           estacas: list[tuple[float, float]]) -> list[list[float]]:
    """P.12e6: matriz de flexibilidade (m/kN) das cabeças das estacas iguais nas posições dadas: linha i, coluna j, o
    recalque da estaca i com 1 kN só na j (com o encurtamento do fuste na diagonal)."""
    g, wp = resposta_do_grupo(res, camadas, par, estacas)
    return [[g(None) + wp if i == j else g(round(math.dist(a, b), 6)) for j, b in enumerate(estacas)]
            for i, a in enumerate(estacas)]


def recalques_do_bloco(res: calc.Resultado, camadas: list[calc.Camada], par: pm.Parametros,
                       estacas: list[tuple[float, float, float]], n2: int = 40,
                       passo: float = 0.02) -> list[tuple[float, float]]:
    """(ws, wp) em m de cada estaca do bloco real, dada como (x, y, carga em kN): a mesma superposição de Mindlin do
    `recalque` com efeito de grupo, mas com as posições reais e a carga de cada estaca (a do FundaCalc supõe a mesma
    carga em todas, no arranjo típico). Mindlin é linear na carga: a resposta de uma carga unitária a cada distância
    entre eixos é calculada uma vez. Indeslocável: o do `profundidade_indeslocavel`, e no grupo ao menos
    `par.indeslocavel_grupo` × a menor largura do bloco envolvente das estacas (como o FundaCalc). Estaca tracionada ou
    sem carga: não recalca e não carrega as vizinhas (o método é de compressão)."""
    g, wp_unit = resposta_do_grupo(res, camadas, par, [e[:2] for e in estacas], n2, passo)
    saida = []
    for i, (xi, yi, ci) in enumerate(estacas):
        ws = 0.0
        for j, (xj, yj, cj) in enumerate(estacas):
            if cj <= 0:
                continue
            ws += cj * g(None if i == j else round(math.dist((xi, yi), (xj, yj)), 6))
        saida.append((ws if ci > 0 else 0.0, max(ci, 0.0) * wp_unit))
    return saida
