"""S.7e: esforços do muro integrado por faixa, para o dimensionamento e o detalhamento do muro (P.6c8). Sem Qt.

O muro integrado entra no pórtico em cascas (S.7b2, `muro_casca.malha_do_muro`): o fuste em fileiras ao longo da
linha e da altura, a base em linhas da ponta ao talão. Cada casca dá, no centro, os esforços por metro nos eixos locais
dela (`solver.casca.ESFORCOS`: nx, ny, nxy, mx, my, mxy, qx, qy). Aqui eles vão para a direção que o dimensionamento
do L usa (a do MuroCalc, `murocalc/esforcos`: fuste em balanço vertical, ponta e talão em balanço horizontal):

- fuste: t = vertical para cima; a seção é horizontal, na altura y (do fundo da base);
- base: t = horizontal, perpendicular à linha, da ponta para o talão; a seção é vertical, na abscissa x (da ponta).

Componentes na direção t (transformação do tensor de placa, Timoshenko e Woinowsky-Krieger, *Theory of Plates and
Shells*, 2.ª ed., §2 e §9): n_tt = Σ t_i·n_ij·t_j, m_tt = Σ t_i·m_ij·t_j, q_t = q_x·t_1 + q_y·t_2, com
t_1 = t·e1, t_2 = t·e2. Na convenção da casca (MITC4, Bathe), o momento positivo traciona a face +e3 e q_t é a força
em +e3 na face de normal +t.

Sinais de saída (por metro de muro):
- `n` (kN/m): força normal na seção, tração positiva (o peso próprio dá n < 0 no fuste);
- `m` (kN·m/m): fuste, positivo tracionando a face do aterro (o balanço sob o empuxo); base, positivo tracionando a
  face inferior (a ponta sob a tensão do solo);
- `v` (kN/m): fuste, a força horizontal para o lado livre que a parte de cima recebe do aterro (a resultante da
  pressão acima da seção: v > 0 sob o empuxo); base, a resultante para cima das cargas do lado da ponta (tensão do
  solo menos o peso; v > 0 com a ponta comprimida).

O fuste tem e3 do aterro para o lado livre (`malha_do_muro`); a base, e3 para cima.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.analitico import contrato as ct
from estructo.analitico import muro_casca as mc
from estructo.analitico.solver import casca as cs
from estructo.modelo import muros as mu

_N = {k: i for i, k in enumerate(cs.ESFORCOS)}


@dataclass(frozen=True)
class EsforcoMuro:
    """Esforços por metro no centro de uma casca do muro, na direção do dimensionamento (ver o cabeçalho)."""
    casca_id: str
    ocorrencia: int
    parte: str                         # "fuste" | "base"
    trecho: int                        # trecho da linha lançada (0, 1, ...)
    s: tuple[float, float]             # abscissas ao longo do trecho (m), do início dele, da faixa da casca
    intervalo: tuple[float, float]     # fuste: y (m, do fundo da base); base: x (m, da ponta)
    n: float
    m: float
    v: float


def _trecho_e_abscissas(muro, x_secao, pontos):
    """(trecho, (s mínimo, s máximo)) da casca de nós `pontos` (planta): o trecho da paralela à linha lançada na
    abscissa x_secao da seção (a superfície média do fuste, ou o meio da faixa da base) que contém o centro dela, como
    a malha a monta (`muro_casca.malha_do_muro`: esquadria nos vértices). s é a fração ao longo desse trecho da
    paralela vezes o comprimento do trecho lançado, entre 0 e o comprimento dele."""
    par = mu.paralela(muro.pontos, mu.deslocamento_esquerda(muro, x_secao))
    trechos = mu._trechos(muro.pontos)
    c = (sum(p[0] for p in pontos) / len(pontos), sum(p[1] for p in pontos) / len(pontos))

    def projecao(p, a, b):
        d = (b[0] - a[0], b[1] - a[1])
        L2 = d[0] * d[0] + d[1] * d[1]
        return ((p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1]) / L2

    melhor = None
    for k, (a, b) in enumerate(zip(par, par[1:])):
        f = projecao(c, a, b)
        fc = min(1.0, max(0.0, f))
        q = (a[0] + fc * (b[0] - a[0]), a[1] + fc * (b[1] - a[1]))
        dist = math.dist(q, c)
        if melhor is None or dist < melhor[0] - 1e-9:
            melhor = (dist, k, a, b)
    _d, k, a, b = melhor
    L = math.dist(*trechos[k])
    ss = [min(1.0, max(0.0, projecao(p, a, b))) * L for p in pontos]
    return k, (ct.arred(min(ss)), ct.arred(max(ss)))


def _na_direcao(e, eixos, t) -> tuple[float, float, float]:
    """(n_tt, m_tt, q_t) dos esforços locais `e` (tupla de `ESFORCOS`) na direção global t."""
    t1, t2 = float(np.dot(eixos[0], t)), float(np.dot(eixos[1], t))
    nn = e[_N["nx"]] * t1 * t1 + 2.0 * e[_N["nxy"]] * t1 * t2 + e[_N["ny"]] * t2 * t2
    mm = e[_N["mx"]] * t1 * t1 + 2.0 * e[_N["mxy"]] * t1 * t2 + e[_N["my"]] * t2 * t2
    qq = e[_N["qx"]] * t1 + e[_N["qy"]] * t2
    return nn, mm, qq


def esforcos_do_muro(snap: ct.AnalysisSnapshot, cascas: dict[str, tuple[float, ...]], muro: mu.Muro,
                     ocorrencia: int | None = None) -> list[EsforcoMuro]:
    """Esforços por metro de cada casca do muro `muro` no snapshot (todas as ocorrências, ou só `ocorrencia`).
    `cascas` é o `cascas` de um `ResultadoSnapshot` (um caso) ou de um `ResultadoCombinado` (uma combinação)."""
    trechos = mu._trechos(muro.pontos)
    if not trechos:
        return []
    sentido = 1.0 if muro.lado_aterro == "Esquerdo" else -1.0          # x da seção cresce da ponta para o talão
    xm = mc.x_media(muro)
    nos = {n.id: (n.x, n.y, n.z) for n in snap.nos}
    saida = []
    for c in snap.cascas:
        o = c.origem[0]
        if o.elemento_id != muro.id or c.trabalho not in ("muro_fuste", "muro_base"):
            continue
        if ocorrencia is not None and o.ocorrencia != ocorrencia:
            continue
        if c.id not in cascas:
            raise ValueError(f"casca {c.id} do muro {muro.nome} sem resultado")
        x = np.array([nos[n] for n in c.nos], float)
        eixos = cs.eixos(x)
        x_secao = xm if c.trabalho == "muro_fuste" else sum(o.intervalo) / 2.0
        k, s = _trecho_e_abscissas(muro, x_secao, [tuple(p[:2]) for p in x])
        a, b = trechos[k]
        L = math.dist(a, b)
        ponta_talao = sentido * np.array([-(b[1] - a[1]) / L, (b[0] - a[0]) / L, 0.0])   # normal à esquerda × sentido
        if c.trabalho == "muro_fuste":
            t = np.array([0.0, 0.0, 1.0])
            nn, mm, qq = _na_direcao(cascas[c.id], eixos, t)
            if float(np.dot(eixos[2], ponta_talao)) > 0.0:   # e3 do aterro (talão) para o lado livre (`malha_do_muro`)
                mm, qq = -mm, -qq
            # e3 vai do aterro para o lado livre: o momento que traciona a face do aterro (−e3) é −m_tt; a parte de
            # cima tem a face cortada de normal −t, onde a casca dá −q_t·e3: a força do aterro nela é +q_t·e3
            parte, m, v = "fuste", -mm, qq
        else:
            t = ponta_talao
            nn, mm, qq = _na_direcao(cascas[c.id], eixos, t)
            if eixos[2][2] < 0.0:                                     # a base tem e3 para cima (`malha_do_muro`)
                mm, qq = -mm, -qq
            # face inferior = −e3: m_inferior = −m_tt; a parte do lado da ponta tem a face cortada de normal +t,
            # onde a casca dá +q_t·e3: as cargas dela somam −q_t para cima
            parte, m, v = "base", -mm, -qq
        saida.append(EsforcoMuro(c.id, o.ocorrencia, parte, k, s, tuple(o.intervalo), nn, m, v))
    saida.sort(key=lambda r: (r.ocorrencia, r.parte, r.trecho, r.intervalo, r.s))
    return saida


@dataclass(frozen=True)
class Envoltoria:
    """Máximo e mínimo por metro, ao longo do trecho, numa fileira (fuste: altura; base: abscissa da seção)."""
    ocorrencia: int
    parte: str
    trecho: int
    intervalo: tuple[float, float]
    n: tuple[float, float]             # (mínimo, máximo)
    m: tuple[float, float]
    v: tuple[float, float]


def envoltoria(listas) -> list[Envoltoria]:
    """Envoltória por trecho e fileira, sobre as faixas (cascas) do trecho e sobre as listas dadas (casos ou
    combinações de `esforcos_do_muro`), para o dimensionamento por trecho."""
    grupos: dict[tuple, list[EsforcoMuro]] = {}
    for lista in listas:
        for r in lista:
            grupos.setdefault((r.ocorrencia, r.parte, r.trecho, r.intervalo), []).append(r)
    saida = []
    for (oc, parte, k, iv), rs in sorted(grupos.items()):
        saida.append(Envoltoria(oc, parte, k, iv, (min(r.n for r in rs), max(r.n for r in rs)),
                                (min(r.m for r in rs), max(r.m for r in rs)),
                                (min(r.v for r in rs), max(r.v for r in rs))))
    return saida


# --- S.7e2: muro não integrado --------------------------------------------------------------------------------------
@dataclass(frozen=True)
class CargaNoMuro:
    """Carga que uma peça apoiada aplica no muro não integrado (S.7e2, hipótese D-360), para o cálculo isolado dele
    (P.6c8): força (kN) e momento (kN·m) globais no ponto (m), por caso. `origem`: "portico" (viga sobre o muro,
    pilar que nasce no topo) ou "grelha" (laje e viga apoiadas, pela transferência)."""
    id: str
    muro_id: str
    ocorrencia: int
    caso: str
    ponto: tuple[float, float, float]
    forca: tuple[float, float, float]
    momento: tuple[float, float, float]
    origem: str


def cargas_no_muro_isolado(snap: ct.AnalysisSnapshot, resultados, transferidas=()) -> list[CargaNoMuro]:
    """As cargas nos muros não integrados: do pórtico, o contrário da reação de cada vínculo com origem
    "apoio_muro_isolado" em cada caso de `resultados` ({caso: ResultadoSnapshot}); da grelha, as `transferidas`
    (`Transferencia.cargas_muros`)."""
    saida = list(transferidas)
    for v in snap.vinculos:
        o = next((x for x in v.origem if x.motivo == "apoio_muro_isolado"), None)
        if o is None:
            continue
        n = snap.no(v.no)
        for caso in sorted(resultados):
            r = resultados[caso].reacoes[v.no]
            saida.append(CargaNoMuro(ct.id_curto("M", "portico", caso, v.id), o.elemento_id, o.ocorrencia, caso,
                                     (n.x, n.y, n.z), tuple(ct.arred(-float(x)) for x in r[:3]),
                                     tuple(ct.arred(-float(x)) for x in r[3:6]), "portico"))
    saida.sort(key=lambda c: (c.muro_id, c.ocorrencia, c.caso, c.origem, c.ponto, c.id))
    return saida


__all__ = ["EsforcoMuro", "Envoltoria", "CargaNoMuro", "esforcos_do_muro", "envoltoria", "cargas_no_muro_isolado"]
