"""Recalque imediato de fundação rasa pela teoria da elasticidade em meio estratificado.

Método: solução de Steinbrenner (1934) para o canto de um retângulo flexível uniformemente
carregado sobre camada de espessura finita, na forma de Bowles (1996, eq. 5-16), somada por
superposição de retângulos (ponto qualquer sob a sapata) e por diferença de profundidades (cada
camada contribui com q·B′·(1 − ν²)/E · [Is(z_base) − Is(z_topo)]). Es de cada camada pelo SPT
(Teixeira & Godoy, 1996) ou informado.

O recalque da sapata rígida é tomado como a média do recalque da área carregada flexível (aproximação
usual, Velloso & Lopes, 2010). É a favor da segurança: a solução da sapata rígida fica cerca de 8 %
a 16 % abaixo da média flexível (rígida/média ≈ 0,82/0,95 na tabela de Terzaghi/Schleicher apud Das;
0,88/0,95 em Bowles, 1996; 0,925 exato para o círculo); o número não é reduzido.

Profundidade da base indeslocável (cota abaixo da superfície): o menor entre o fim do perfil
informado (o usuário termina o perfil no indeslocável quando ele é conhecido) e
Df + k(L/B)·B, B = menor lado, com k(L/B) = k₁·[1 + (mín(L/B, 10) − 1)/9]: k₁ é o fator informado
para a sapata quadrada (padrão 4) e cresce linearmente até 2·k₁ na corrida (L/B ≥ 10), na mesma
proporção da profundidade de influência de Schmertmann, Hartman & Brown (1978), 2B (quadrada) →
4B (corrida). Com k₁ = 4: 4B na quadrada, 8B na corrida, como sugerido pela auditoria (o bulbo de
10 % de Boussinesq vai de ≈ 2B a ≈ 6B). As mesmas funções dão o campo de recalques em planta usado para
calibrar as molas de Winkler da placa (coeficiente de reação kv = q/w em cada ponto).

Interação entre sapatas vizinhas (``recalque_retangulo``, ``recalque_induzido``): o recalque em um ponto
qualquer, dentro ou fora da área carregada, sai do método do canto com sinais (Bowles, 1996, cap. 5;
Velloso & Lopes, 2010): o retângulo [x1, x2] × [y1, y2] é a soma com sinal dos quatro retângulos que têm
canto no ponto, e um retângulo de lado com sinal negativo entra subtraindo. O recalque médio da sapata i
pela pressão da vizinha j é a média desse campo na área de i; o total é w_i = w_ii + Σ_j w_ij
(superposição elástica). A base indeslocável de cada parcela é a da sapata carregada j (a profundidade de
influência é do bulbo de j).

Unidades: m, kPa, MPa; recalque em m.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class CamadaSolo:
    """Camada do perfil, com cotas medidas a partir da superfície do terreno (m)."""
    topo: float
    base: float
    es: float        # MPa
    nu: float
    descricao: str = ""


def _f1_f2(m: np.ndarray | float, n: np.ndarray | float):
    """Fatores F1 e F2 de Steinbrenner para o canto de um retângulo B′ × L′ (M = L′/B′) sobre
    camada de espessura H (N = H/B′)."""
    m = np.asarray(m, dtype=float)
    n = np.asarray(n, dtype=float)
    a0 = m * np.log((1.0 + np.sqrt(m ** 2 + 1.0)) * np.sqrt(m ** 2 + n ** 2)
                    / (m * (1.0 + np.sqrt(m ** 2 + n ** 2 + 1.0))))
    a1 = np.log((m + np.sqrt(m ** 2 + 1.0)) * np.sqrt(1.0 + n ** 2)
                / (m + np.sqrt(m ** 2 + n ** 2 + 1.0)))
    a2 = m / (n * np.sqrt(m ** 2 + n ** 2 + 1.0))
    f1 = (a0 + a1) / math.pi
    f2 = n / (2.0 * math.pi) * np.arctan(a2)
    return f1, f2


def fator_canto(bl: float, ll: float, h: float, nu: float) -> float:
    """B′·Is para o canto de um retângulo bl × ll sobre camada de espessura h (m). Devolve
    B′·(1 − ν²)·[F1 + (1 − 2ν)/(1 − ν)·F2], o recalque por unidade de q/E."""
    if bl <= 1e-9 or ll <= 1e-9 or h <= 1e-9:
        return 0.0
    b, lado = min(bl, ll), max(bl, ll)
    f1, f2 = _f1_f2(lado / b, h / b)
    return float(b * (1.0 - nu ** 2) * (f1 + (1.0 - 2.0 * nu) / (1.0 - nu) * f2))


def recalque_ponto(x: float, y: float, largura: float, comprimento: float, q: float,
                   camadas: list[CamadaSolo], cota_apoio: float, limite: float) -> float:
    """Recalque (m) no ponto (x, y) de uma área retangular largura × comprimento (m, centrada na
    origem) com pressão uniforme q (kPa), apoiada na cota cota_apoio (m), em meio estratificado
    limitado em profundidade por `limite` (cota abaixo da superfície, base indeslocável)."""
    if q <= 0.0:
        return 0.0
    # quatro retângulos com canto no ponto (o ponto deve estar dentro da área ou na borda)
    xs = (largura / 2.0 - x, largura / 2.0 + x)
    ys = (comprimento / 2.0 - y, comprimento / 2.0 + y)
    total = 0.0
    for c in camadas:
        z0 = max(c.topo, cota_apoio) - cota_apoio
        z1 = min(c.base, limite) - cota_apoio
        if z1 <= z0 + 1e-9:
            continue
        soma = 0.0
        for a in xs:
            for b in ys:
                soma += fator_canto(a, b, z1, c.nu) - fator_canto(a, b, z0, c.nu)
        total += q * soma / (c.es * 1000.0)
    return total


def _canto_vetor(a: np.ndarray, b: np.ndarray, h, nu: float) -> np.ndarray:
    """fator_canto vetorizado, com sinal: sinal(a)·sinal(b)·B′·Is(|a|, |b|, h); h escalar ou
    vetor compatível com a e b."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    lo, hi = np.minimum(np.abs(a), np.abs(b)), np.maximum(np.abs(a), np.abs(b))
    lo, hi, h = np.broadcast_arrays(lo, hi, np.asarray(h, dtype=float))
    out = np.zeros(lo.shape)
    ok = (lo > 1e-9) & (h > 1e-9)
    if not ok.any():
        return out
    f1, f2 = _f1_f2(hi[ok] / lo[ok], h[ok] / lo[ok])
    out[ok] = lo[ok] * (1.0 - nu ** 2) * (f1 + (1.0 - 2.0 * nu) / (1.0 - nu) * f2)
    return np.sign(a) * np.sign(b) * out


class _Canto:
    """SE.10e: `_canto_vetor` de um canto em várias profundidades: o que não depende dela é feito uma vez, e a divisa entre duas camadas
    serve às duas. As mesmas operações na mesma ordem: igual bit a bit."""

    def __init__(self, a: np.ndarray, b: np.ndarray):
        lo, hi = np.minimum(np.abs(a), np.abs(b)), np.maximum(np.abs(a), np.abs(b))
        self.ok = lo > 1e-9
        self.sinal = np.sign(a) * np.sign(b)
        self.lo = lo[self.ok]
        self.m = hi[self.ok] / self.lo
        self.m2 = self.m ** 2
        self.raiz = np.sqrt(self.m2 + 1.0)
        self.f: dict[float, tuple] = {}

    def _f1_f2(self, h: float):
        if h not in self.f:
            m, n = self.m, h / self.lo
            n2 = n ** 2
            r = self.m2 + n2
            s = np.sqrt(r + 1.0)
            a0 = m * np.log((1.0 + self.raiz) * np.sqrt(r) / (m * (1.0 + s)))
            a1 = np.log((m + self.raiz) * np.sqrt(1.0 + n2) / (m + s))
            self.f[h] = (a0 + a1) / math.pi, n / (2.0 * math.pi) * np.arctan(m / (n * s))
        return self.f[h]

    def fator(self, h: float, nu: float) -> np.ndarray:
        out = np.zeros(len(self.ok))
        if h > 1e-9 and len(self.lo):
            f1, f2 = self._f1_f2(h)
            out[self.ok] = self.lo * (1.0 - nu ** 2) * (f1 + (1.0 - 2.0 * nu) / (1.0 - nu) * f2)
        return self.sinal * out


def recalque_retangulo(pontos: np.ndarray, x1: float, x2: float, y1: float, y2: float, q: float,
                       camadas: list[CamadaSolo], cota_apoio: float, limite: float) -> np.ndarray:
    """Recalque (m) nos pontos (n × 2, m) pela pressão uniforme q (kPa) no retângulo
    [x1, x2] × [y1, y2] (m) apoiado na cota cota_apoio, com a base indeslocável na cota `limite`.
    Vale para pontos dentro, na borda ou fora da área (método do canto com sinais)."""
    pts = np.atleast_2d(np.asarray(pontos, dtype=float))
    total = np.zeros(len(pts))
    if q <= 0.0:
        return total
    px, py = pts[:, 0], pts[:, 1]
    cantos = [(sx * sy, _Canto(xx - px, yy - py)) for xx, sx in ((x2, 1.0), (x1, -1.0)) for yy, sy in ((y2, 1.0), (y1, -1.0))]
    for c in camadas:
        z0 = max(c.topo, cota_apoio) - cota_apoio
        z1 = min(c.base, limite) - cota_apoio
        if z1 <= z0 + 1e-9:
            continue
        soma = np.zeros(len(pts))
        for sinal, canto in cantos:
            soma += sinal * (canto.fator(z1, c.nu) - canto.fator(z0, c.nu))
        total += q * soma / (c.es * 1000.0)
    return total


def grade(cx: float, cy: float, largura: float, comprimento: float, divisoes: int = 8) -> np.ndarray:
    """Centros das células de uma grade divisoes × divisoes na área (m)."""
    n = max(2, divisoes)
    xs = cx + (np.arange(n) + 0.5) / n * largura - largura / 2.0
    ys = cy + (np.arange(n) + 0.5) / n * comprimento - comprimento / 2.0
    return np.array([(a, b) for a in xs for b in ys])


def recalque_induzido(alvo: tuple, fonte: tuple, q: float, camadas: list[CamadaSolo],
                      cota_apoio: float, limite: float, divisoes: int = 8) -> float:
    """Recalque médio (m) da área alvo = (cx, cy, B, L) pela pressão q (kPa) na área fonte =
    (cx, cy, B, L); B ao longo de x. limite: base indeslocável da fonte. Uma média negativa
    (levantamento longe da carga, artefato da camada finita na solução de Steinbrenner) é tomada
    como zero."""
    return float(recalques_induzidos(alvo, [(*fonte, q, cota_apoio, limite)], camadas, divisoes)[0])


def recalques_induzidos(alvo: tuple, fontes: list[tuple], camadas: list[CamadaSolo],
                        divisoes: int = 8) -> np.ndarray:
    """recalque_induzido de várias fontes de uma vez (m, uma média por fonte, ≥ 0). Cada fonte:
    (cx, cy, B, L, q, cota_apoio, limite)."""
    if not fontes:
        return np.zeros(0)
    pts = grade(*alvo, divisoes=divisoes)
    f = np.asarray(fontes, dtype=float)
    cx, cy, b, lado, q, cota, lim = (f[:, k][:, None] for k in range(7))
    px, py = pts[:, 0][None, :], pts[:, 1][None, :]
    total = np.zeros((len(f), len(pts)))
    for c in camadas:
        z0 = np.maximum(c.topo, cota) - cota
        z1 = np.minimum(c.base, lim) - cota
        h1 = np.where(z1 > z0 + 1e-9, z1, 0.)
        h0 = np.where(z1 > z0 + 1e-9, z0, 0.)
        soma = np.zeros_like(total)
        for xx, sx in ((cx + b / 2.0, 1.0), (cx - b / 2.0, -1.0)):
            for yy, sy in ((cy + lado / 2.0, 1.0), (cy - lado / 2.0, -1.0)):
                u, v = xx - px, yy - py
                soma += sx * sy * (_canto_vetor(u, v, h1, c.nu) - _canto_vetor(u, v, h0, c.nu))
        total += soma / (c.es * 1000.0)
    return np.maximum(0.0, np.where(q > 0, q, 0.)[:, 0] * total.mean(axis=1))


def rigidez_base_rigida(largura: float, comprimento: float, camadas: list[CamadaSolo],
                        cota_apoio: float, limite: float, divisoes: int = 12) -> dict:
    """Rigidezes da base rígida retangular (largura ao longo de x) no meio estratificado:
    vertical Kv (kN/m), à rotação em torno de y Ky (kN·m/rad, giro por My, w = θ·x) e em torno de x
    Kx (giro por Mx, w = θ·y). Método: matriz de flexibilidade de Steinbrenner entre as células de
    uma grade divisoes × divisoes (recalque no centro da célula i por pressão unitária na célula j,
    método do canto com sinais) e imposição do deslocamento de corpo rígido (Poulos & Davis, 1974,
    cap. 7; o mesmo meio do recalque). Na semiespaço reproduz Bowles (1996, eq. 5-19, Iθ) e Gazetas
    (1991) em ±10 % (auditoria GEO-01). Memorizada: a mesma base no mesmo perfil não é refeita (as
    combinações de uma sapata e o lote repetem a conta)."""
    chave = (round(largura, 6), round(comprimento, 6), tuple(camadas), round(cota_apoio, 6), round(limite, 6),
             divisoes)
    if chave in _RIGIDEZ:
        return dict(_RIGIDEZ[chave])
    pts = grade(0., 0., largura, comprimento, divisoes)
    dx, dy = largura / max(2, divisoes), comprimento / max(2, divisoes)
    flex = np.zeros((len(pts), len(pts)))
    for j, (x, y) in enumerate(pts):
        flex[:, j] = recalque_retangulo(pts, x - dx / 2, x + dx / 2, y - dy / 2, y + dy / 2, 1.0,
                                        camadas, cota_apoio, limite)
    da = dx * dy
    sol = np.linalg.solve(flex, np.column_stack([np.ones(len(pts)), pts[:, 0], pts[:, 1]]))
    k = dict(Kv=float(sol[:, 0].sum() * da), Ky=float((sol[:, 1] * pts[:, 0]).sum() * da),
             Kx=float((sol[:, 2] * pts[:, 1]).sum() * da))
    if len(_RIGIDEZ) > 512:
        _RIGIDEZ.clear()
    _RIGIDEZ[chave] = k
    return dict(k)


_RIGIDEZ: dict = {}


def campo_recalques(pontos: np.ndarray, largura: float, comprimento: float, q: float,
                    camadas: list[CamadaSolo], cota_apoio: float, limite: float) -> np.ndarray:
    """Recalque em cada ponto (n × 2, m) da área carregada."""
    return np.array([recalque_ponto(float(px), float(py), largura, comprimento, q, camadas,
                                    cota_apoio, limite) for px, py in pontos])


@dataclass
class ResultadoRecalque:
    q: float                    # kPa, pressão líquida usada
    centro: float               # mm, área flexível
    canto: float                # mm, área flexível
    medio: float                # mm, área flexível (≈ sapata rígida)
    limite: float               # m, cota da base indeslocável adotada
    parcelas: list[tuple[str, float, float, float, float]]  # (descrição, topo, base, Es, w mm)
    limite_regra: float | None = None   # m, Df + k(L/B)·B
    fundo_perfil: float | None = None   # m, fim do perfil informado
    fator_efetivo: float | None = None  # k(L/B)


FONTE_PROFUNDIDADE = ('Base indeslocável: mín(fim do perfil informado; Df + k(L/B)·B), '
                      'k(L/B) = k₁·[1 + (mín(L/B, 10) − 1)/9], razão corrida/quadrada = 2 de '
                      'Schmertmann, Hartman & Brown (1978), J. Geotech. Eng. Div. ASCE 104(GT8) '
                      '(não consultado nesta etapa)')


def fator_profundidade_efetivo(fator_quadrada: float, largura: float, comprimento: float) -> float:
    """k(L/B) = k₁·[1 + (mín(L/B, 10) − 1)/9]: k₁ na quadrada, 2·k₁ na corrida (L/B ≥ 10)."""
    razao = max(largura, comprimento) / min(largura, comprimento)
    return fator_quadrada * (1.0 + (min(razao, 10.0) - 1.0) / 9.0)


def _limites(camadas_fundo: float, cota_apoio: float, fator_quadrada: float, largura: float,
             comprimento: float) -> tuple[float, float, float]:
    k = fator_profundidade_efetivo(fator_quadrada, largura, comprimento)
    regra = cota_apoio + k * min(largura, comprimento)
    return min(camadas_fundo, regra), regra, k


def recalque_sapata(largura: float, comprimento: float, q: float, camadas: list[CamadaSolo],
                    cota_apoio: float, fator_profundidade: float,
                    divisoes: int = 8) -> ResultadoRecalque:
    """Recalques no centro, no canto e médio (sapata rígida) da área largura × comprimento (m).
    fator_profundidade: k₁ da sapata quadrada; a base indeslocável é a de _limites."""
    fundo = max((c.base for c in camadas), default=cota_apoio)
    limite, regra, k = _limites(fundo, cota_apoio, fator_profundidade, largura, comprimento)
    centro = recalque_ponto(0.0, 0.0, largura, comprimento, q, camadas, cota_apoio, limite)
    canto = recalque_ponto(largura / 2.0, comprimento / 2.0, largura, comprimento, q, camadas,
                           cota_apoio, limite)
    # média em uma grade de pontos centrais de células (área flexível)
    n = max(2, divisoes)
    xs = (np.arange(n) + 0.5) / n * largura - largura / 2.0
    ys = (np.arange(n) + 0.5) / n * comprimento - comprimento / 2.0
    # simetria: um quadrante basta
    xq, yq = xs[xs >= 0], ys[ys >= 0]
    pts = np.array([(a, b) for a in xq for b in yq])
    medio = float(np.mean(campo_recalques(pts, largura, comprimento, q, camadas, cota_apoio,
                                          limite)))
    parcelas = []
    for c in camadas:
        w = recalque_ponto(0.0, 0.0, largura, comprimento, q, [c], cota_apoio, limite)
        if c.base > cota_apoio and c.topo < limite:
            parcelas.append((c.descricao, max(c.topo, cota_apoio), min(c.base, limite), c.es,
                             w * 1000.0))
    return ResultadoRecalque(q, centro * 1000.0, canto * 1000.0, medio * 1000.0, limite,
                             parcelas, regra, fundo, k)


def young_de_edometrico(eoed: float, nu: float) -> float:
    """Módulo de Young E (MPa) a partir do módulo edométrico (confinado) Eoed e de ν, pela
    elasticidade linear isótropa: E = Eoed·(1 + ν)(1 − 2ν)/(1 − ν). Ex.: ν = 0,3 → E = 0,743·Eoed.
    O método de Steinbrenner usa E; o Eoed de laudos e de programas edométricos (GEO5) entra convertido."""
    return eoed*(1.0 + nu)*(1.0 - 2.0*nu)/(1.0 - nu)


def layers_of(settlement: dict) -> list[CamadaSolo]:
    return [CamadaSolo(c['top'], c['bottom'], c['E'], c['nu'], c.get('description', ''))
            for c in settlement['layers']]


def depth_limit(settlement: dict, B: float, L: float) -> float:
    fundo = settlement['layers'][-1]['bottom']
    return _limites(fundo, settlement['depth'], settlement['max_depth_factor'], B, L)[0]


def kv_calibrated(settlement: dict, B: float, L: float, points: np.ndarray,
                  q0: float = 100.) -> np.ndarray:
    """Coeficiente de reação em cada ponto (kN/m³): kv = q0/w(x, y), com w da área flexível
    uniformemente carregada no meio estratificado (Velloso & Lopes, 2010: calibração das molas
    pelo recalque de um modelo de meio contínuo). Elástico linear: kv não depende de q0. Os
    pontos de canto e de borda recebem molas mais rígidas, como no meio contínuo."""
    camadas = layers_of(settlement)
    limite = depth_limit(settlement, B, L)
    # simetria dupla: calcula um quadrante e espelha (os pontos da malha são simétricos)
    w = campo_recalques(np.abs(points), B, L, q0, camadas, settlement['depth'], limite)
    if np.any(w <= 0):
        raise ValueError('Recalque nulo em algum ponto: confira o perfil do solo.')
    return q0/w


# ---------------------------------------------------------------- adensamento primário (1.1.1)

FONTE_ADENSAMENTO = ('Adensamento primário unidimensional de Terzaghi por subcamadas (Das, Fundamentos de '
                     'engenharia geotécnica, cap. 11; Velloso & Lopes, 2010): ρ = H/(1 + e0)·[Cr·log(σ′vm/σ′v0) '
                     '+ Cc·log(σ′vf/σ′vm)], só o trecho de recompressão quando σ′vf ≤ σ′vm; Δσ sob o centro da '
                     'área carregada por Boussinesq (método do canto, Newmark), com a pressão líquida; parâmetros '
                     'de ensaio de adensamento informados pelo projetista')


def tensao_canto(m: float, n: float) -> float:
    """Fator de influência Iσ de Boussinesq sob o canto de um retângulo m·z × n·z (Newmark):
    Δσ = q·Iσ. Iσ = [2mn√V/(V + m²n²)·(V + 1)/V + atan2(2mn√V, V − m²n²)]/(4π), V = m² + n² + 1."""
    V = m*m + n*n + 1.0
    a = 2.0*m*n*math.sqrt(V)
    return (a/(V + m*m*n*n)*(V + 1.0)/V + math.atan2(a, V - m*m*n*n))/(4.0*math.pi)


def acrescimo_centro(largura: float, comprimento: float, q: float, z: float) -> float:
    """Δσ (kPa) a z (m) abaixo do centro da área uniformemente carregada (4 cantos)."""
    if z <= 1e-9:
        return q
    return 4.0*q*tensao_canto(largura/2.0/z, comprimento/2.0/z)


def tem_adensamento(settlement: dict | None) -> bool:
    return bool(settlement) and any(c.get('Cc') is not None for c in settlement.get('layers', []))


def tensao_efetiva(z: float, camadas: list[dict], gama_padrao: float, nivel_agua: float | None) -> float:
    """σ′v0 (kPa) na cota z, somando γ de cada camada (o da camada ou o γ padrão) e γ − γw abaixo do N.A."""
    s, topo = 0.0, 0.0
    lista = sorted(camadas, key=lambda c: c['top'])
    if lista and lista[0]['top'] > 0:
        lista = [dict(top=0.0, bottom=lista[0]['top'])] + lista
    for c in lista:
        if c['top'] >= z:
            break
        g = c.get('gamma') or gama_padrao
        a, b = max(c['top'], topo), min(c['bottom'], z)
        if nivel_agua is None or b <= nivel_agua:
            s += g*(b - a)
        elif a >= nivel_agua:
            s += (g - 10.0)*(b - a)
        else:
            s += g*(nivel_agua - a) + (g - 10.0)*(b - nivel_agua)
        topo = b
    if z > topo:
        g = gama_padrao
        s += g*(z - topo) if nivel_agua is None or z <= nivel_agua else (
            g*max(nivel_agua - topo, 0.) + (g - 10.0)*(z - max(nivel_agua, topo)))
    return s


def recalque_adensamento(largura: float, comprimento: float, q: float, camadas: list[dict],
                         cota_apoio: float, gama_padrao: float, nivel_agua: float | None,
                         espessura_sub: float = .5) -> dict:
    """Recalque por adensamento primário (mm) sob o centro da sapata, somado nas camadas com
    Cc, Cr, e0 e σ′vm informados, em subcamadas de até `espessura_sub` m abaixo da cota de apoio."""
    parcelas, total, avisos = [], 0.0, []
    for c in camadas:
        if c.get('Cc') is None:
            continue
        topo, base = max(c['top'], cota_apoio), c['bottom']
        if base <= topo + 1e-9:
            continue
        n = max(1, math.ceil((base - topo)/espessura_sub - 1e-9))
        hs = (base - topo)/n
        w = 0.0
        sp = c['sigma_p']
        for i in range(n):
            z = topo + (i + .5)*hs
            s0 = tensao_efetiva(z, camadas, gama_padrao, nivel_agua)
            if s0 <= 0:
                continue
            ds = acrescimo_centro(largura, comprimento, max(q, 0.), z - cota_apoio)
            sf = s0 + ds
            spi = sp
            if spi < s0 - 1e-6:
                spi = s0
                if not any(c.get('description', '') in x for x in avisos):
                    avisos.append(f"{c.get('description') or 'Camada'}: σ′vm = {sp:.1f} kPa < σ′v0 = {s0:.1f} kPa "
                                  "(solo em adensamento?): adotado σ′vm = σ′v0")
            if sf <= spi:
                de = c['Cr']*math.log10(sf/s0)
            elif s0 >= spi:
                de = c['Cc']*math.log10(sf/s0)
            else:
                de = c['Cr']*math.log10(spi/s0) + c['Cc']*math.log10(sf/spi)
            w += hs/(1.0 + c['e0'])*de
        parcelas.append(dict(descricao=c.get('description', ''), topo=topo, base=base, w=w*1000.0,
                             Cc=c['Cc'], Cr=c['Cr'], e0=c['e0'], sigma_p=sp))
        total += w
    return dict(w=total*1000.0, parcelas=parcelas, avisos=avisos)
