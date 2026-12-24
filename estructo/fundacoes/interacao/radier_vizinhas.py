"""SE.10c: o efeito mútuo entre o radier e as outras fundações na bacia de recalques (D-2862). Sem Qt; kN, m.

- O que o radier causa: a reação de cada mola do solo, com a carga da combinação, juntada em quadrados de mesma área, no meio elástico em camadas das
  outras bases (`bases`: Steinbrenner, E por faixa de NSPT). O tamanho é o que dá, na média do próprio radier com pressão uniforme, q ÷ kv (D-2843).
  A estaca do radier entra como as dos blocos (Mindlin, D-2799); a que não tem sondagem, como carga no solo, debaixo do radier.
- O que ele recebe: o recalque que as outras causam no solo debaixo dele é imposto às molas, e a laje, com a rigidez dela e sem a do edifício em cima,
  acomoda (K·Δu = k·w). Laje muito rígida: o plano que melhor ajusta o recalque do solo; muito flexível: o próprio recalque do solo. A mola da estaca recebe
  o recalque na ponta dela. No Modelo VI, o nó que junta as molas debaixo da seção do pilar recebe o recalque do solo no eixo dele, sem o giro.
- As cargas não mudam: a redistribuição da reação do solo pelo efeito das vizinhas não volta ao pórtico nem às outras fundações, como nas sapatas.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import numpy as np
from scipy.interpolate import CubicSpline

from estructo.analitico import contrato as ct
from estructo.fundacoes.interacao import bases
from estructo.fundacoes.sapatas.sapatacalc import settlement as st

CELULAS = 150                             # quadrados em que a reação do solo é juntada, no máximo perto disso
PERTO = 3.0                               # lados do quadrado: até aqui ele é um quadrado; além, uma função só da distância
LONGE = 500.0                             # m, da curva do recalque ao longe


@dataclass(frozen=True)
class EstacaDoRadier:
    x: float
    y: float
    diametro: float
    ponta: float                          # m, cota absoluta
    cargas: dict[str, float]              # {combinação: kN, compressão +}
    fonte: object = field(default=None, repr=False)               # `Fonte`; None: sem sondagem que sirva


@dataclass(frozen=True)
class Placa:
    """A laje do radier e as molas dela, soltas do edifício."""
    snap: ct.AnalysisSnapshot
    caso: ct.CasoAnalise                  # dá o conjunto de rigidez
    nos: tuple[str, ...]                  # os da reação do solo, na ordem de `CampoRadier.nos`
    solo: np.ndarray                      # kN/m, a mola do solo em cada um
    estacas: tuple[tuple[str, np.ndarray], ...] = ()              # (nó, forças no nó com 1 m de recalque na ponta) na ordem das estacas

    def acomodar(self, w_solo: np.ndarray, w_pontas: np.ndarray) -> np.ndarray:
        """Quanto cada nó recalca (m, [caso, nó]) com o recalque do solo imposto às molas, [caso, nó] e [caso, estaca]. ValueError quando a laje
        solta do edifício não fecha."""
        from estructo.analitico.solver import nucleo
        from estructo.analitico.solver.snapshot import Bloqueado, deslocamentos_varios
        ativos = [k for k in range(len(w_solo)) if np.abs(w_solo[k]).max(initial=0.0) + np.abs(w_pontas[k]).max(initial=0.0) > 1e-12]
        saida = np.zeros_like(w_solo)
        if not ativos:
            return saida
        cargas, zero = [], (0.0, 0.0, 0.0)
        for k in ativos:
            por_no = {n: np.array([0.0, 0.0, -q, 0.0, 0.0, 0.0]) for n, q in zip(self.nos, self.solo * w_solo[k])}
            for (n, f), w in zip(self.estacas, w_pontas[k]):
                por_no[n] = por_no.get(n, np.zeros(6)) + f * w
            cargas += [ct.CargaNodal(f"V{k}-{i}", f"V{k}", n, (0.0, 0.0, float(f[2])), (float(f[3]), float(f[4]), 0.0) if f[3:5].any() else zero, ())
                       for i, (n, f) in enumerate(por_no.items())]
        casos = tuple(replace(self.caso, id=f"V{k}", descricao="") for k in ativos)
        try:
            us = deslocamentos_varios(replace(self.snap, casos=casos, cargas_nodais=tuple(cargas)), [c.id for c in casos], self.nos)
        except (Bloqueado, nucleo.Mecanismo) as erro:
            raise ValueError(f"a laje solta do edifício não fecha ({erro})") from erro
        for k, u in zip(ativos, us):
            saida[k] = [-u[n][2] for n in self.nos]
        return saida


def placa(snap, laje_id: str, nos, solo, estacas=()) -> Placa:
    """As barras da laje, as molas e as barras rígidas que chegam aos nós dela (a base do pilar, a estaca)."""
    barras = [b for b in snap.barras if any(o.elemento_id == laje_id for o in b.origem)]
    dela = {n for b in barras for n in (b.no_i, b.no_j)} | set(nos)
    ids = {b.id for b in barras}
    barras += [b for b in snap.barras if b.tipo == "elo_rigido" and b.id not in ids and (b.no_i in dela or b.no_j in dela)]
    usados = {n for b in barras for n in (b.no_i, b.no_j)}
    offsets = {i for b in barras for i in (b.offset_i, b.offset_j) if i}
    vinculos = tuple(v for v in snap.vinculos if v.no in dela and v.no in usados)
    sub = replace(snap, nos=tuple(n for n in snap.nos if n.id in usados), barras=tuple(barras), offsets=tuple(o for o in snap.offsets if o.id in offsets),
                  vinculos=vinculos, casos=(), cargas=(), diafragmas=(), cargas_concentradas=(), cascas=(), cargas_de_superficie=(), hash="",
                  cargas_nodais=(), engastamentos=(), deformacoes_impostas=(), diagnosticos=())
    return Placa(sub, snap.casos[0], tuple(nos), np.asarray(solo, dtype=float), tuple(estacas))


def retangulo_equivalente(nome: str, nos, areas, cota: float) -> bases.Base:
    """O retângulo de mesma área e mesma proporção de inércias que as áreas dos nós: a largura que dá a profundidade de influência."""
    centro = areas @ nos / areas.sum()
    d = nos - centro
    inercia = (d.T * areas) @ d / areas.sum() + np.eye(2) * (areas @ areas) / areas.sum() / 12.0
    (menor, maior), eixos = np.linalg.eigh(inercia)
    if maior - menor < 1e-6 * maior:                               # quadrado: qualquer eixo é principal
        eixos = np.eye(2)
    r = math.sqrt(maior / menor)
    area = float(areas.sum())
    return bases.Base(nome, *map(float, centro), cota, math.sqrt(area * r), math.sqrt(area / r), math.degrees(math.atan2(eixos[1, 1], eixos[0, 1])))


class FonteDoRadier:
    """`nos` (n × 2, m), `areas` (m²) e `forcas` ({combinação: kN por nó}) da reação do solo; `solo`: o da `base` equivalente."""

    def __init__(self, base: bases.Base, solo: bases.SoloDaBase, nos, areas, forcas: dict, estacas=()):
        self.base, self.solo, self.estacas = base, solo, tuple(estacas)
        locais = base.locais(nos)
        passo = max(math.sqrt(float(areas.sum()) / CELULAS), math.sqrt(float(np.median(areas))))
        n = np.ceil(np.ptp(locais, axis=0) / passo - 1e-6).clip(1.0)
        casas = np.minimum(((locais - locais.min(axis=0)) / np.maximum(np.ptp(locais, axis=0), 1e-9) * n).astype(int), n.astype(int) - 1)
        _u, qual = np.unique(casas, axis=0, return_inverse=True)
        qual = qual.ravel()

        def juntar(v):
            return np.bincount(qual, weights=v)
        self.areas = juntar(areas)
        self.centros = np.column_stack([juntar(areas * locais[:, i]) / self.areas for i in (0, 1)])
        self.lados = np.sqrt(self.areas)
        self.forcas = {c: juntar(np.maximum(f, 0.0)) for c, f in forcas.items()}
        for e in self.estacas:                                      # sem sondagem que sirva: a carga fica no solo, debaixo do radier
            if e.fonte is None:
                j = int(np.argmin(np.hypot(*(self.centros - base.locais([(e.x, e.y)])[0]).T)))
                for c in self.forcas:
                    self.forcas[c][j] += max(e.cargas[c], 0.0)
        self._curvas: dict = {}
        self.medios = [float(areas @ self._forma(m, locais, 0.0, self.areas[None, :])[0] / areas.sum()) if m.camadas else 0.0 for m in solo.meios]

    def _forma(self, meio, locais, abaixo: float, forcas) -> np.ndarray:
        """m, [caso, ponto], das `forcas` [caso, quadrado] no solo do `meio`, sem o ajuste ao kv."""
        camadas = bases.camadas_abaixo(meio, abaixo)
        if not camadas:
            return np.zeros((len(forcas), len(locais)))
        s0 = float(self.lados.max())
        chave = id(meio), round(abaixo, 6)
        if chave not in self._curvas:                               # 1 kN num quadrado, a 22,5°, onde ele dá a média de volta inteira
            r = np.geomspace(PERTO * s0 * 0.9, LONGE, 60)
            a = math.pi / 8.0
            w = st.recalque_retangulo(np.column_stack((r * math.cos(a), r * math.sin(a))), -s0 / 2.0, s0 / 2.0, -s0 / 2.0, s0 / 2.0, 1.0 / s0 ** 2, camadas,
                                      meio.prof, meio.limite)
            self._curvas[chave] = CubicSpline(np.log(r), w)
        d = locais[None, :, :] - self.centros[:, None, :]           # [quadrado, ponto, eixo]
        r = np.hypot(d[..., 0], d[..., 1])
        w = self._curvas[chave](np.log(np.clip(r, PERTO * s0 * 0.9, LONGE)))
        i, j = np.nonzero(r < PERTO * s0)
        if len(i):
            meia = self.lados[i] / 2.0
            w[i, j] = st.recalque_retangulo(d[i, j], -meia, meia, -meia, meia, 1.0, camadas, meio.prof, meio.limite) / self.areas[i]
        return forcas @ w

    def causado(self, combinacoes, pontos, cota: float | None = None) -> np.ndarray:
        """Recalque (m), [combinação, ponto], fora do radier, na `cota` ou, sem ela, no fundo dele."""
        pontos = np.atleast_2d(np.asarray(pontos, dtype=float))
        forcas, locais = np.array([self.forcas[c] for c in combinacoes]), self.base.locais(pontos)
        abaixo = 0.0 if cota is None else max(self.base.cota - cota, 0.0)
        saida = np.zeros((len(forcas), len(pontos)))
        for m, medio in zip(self.solo.meios, self.medios):
            if medio > 0.0:                                         # na rocha, só debaixo dele; o levantamento longe é artefato da camada finita
                saida += m.peso * np.maximum(self._forma(m, locais, abaixo, forcas), 0.0) / medio / self.solo.kv
        for e in self.estacas:
            if e.fonte is not None:
                saida += e.fonte.no_terreno((e.x, e.y), e.diametro, [e.cargas[c] for c in combinacoes], pontos, e.ponta if cota is None else cota)
        return saida


__all__ = ["EstacaDoRadier", "FonteDoRadier", "Placa", "placa", "retangulo_equivalente"]
