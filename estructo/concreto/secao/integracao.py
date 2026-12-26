"""Esforços resistentes de um plano de deformação: integração analítica pelo teorema de Green e fibras. Sem Qt.

ADR-0011 B1. Para um plano ε(x, y) = ε0 + φx·y + φy·x, gira-se o sistema para u na direção do gradiente
(ε = ε0 + g·u) e v perpendicular. Para cada anel do contorno,
    ∫∫ G(u)·v^q dA = −∮ G(u)·v^(q+1)/(q+1) du      (Green, anel anti-horário; furos horários somam com sinal),
e em cada aresta v é linear em u. A aresta é cortada nas deformações em que a expressão da tensão muda
(0 e εc2) e cada trecho é integrado por Gauss-Legendre. Com n inteiro (concreto até C50) o integrando é polinômio
e o resultado é exato; com n fracionário (C55 a C90) usam-se 16 pontos: N e M ficam com erro da ordem de 1e-6
relativo (teste contra integral numérica independente), mas a tangente, cujo integrando (1 − ε/εc2)^(n−1) tem
derivada infinita em εc2, pode errar até ~2e-4 relativo; isso só afeta a velocidade do Newton, não o equilíbrio. As barras entram como pontos.
Conferência: `esforcos_por_fibras` (malha de quadrados), que tem de convergir para o mesmo valor.
"""
from __future__ import annotations

from array import array
from dataclasses import dataclass

import numpy as np

from estructo.concreto.secao.geometria import Barra, SecaoConcreto
from estructo.concreto.secao.materiais import DIAGRAMA_ESTADIO_II, Aco

_GL = {k: np.polynomial.legendre.leggauss(k) for k in (8, 16)}


@dataclass(frozen=True)
class PlanoDeformacao:
    """ε(x, y) = e0 + phi_x·y + phi_y·x; compressão positiva. phi_x produz Mx; phi_y produz My (1/m)."""
    e0: float
    phi_x: float = 0.0
    phi_y: float = 0.0

    def em(self, x, y):
        return self.e0 + self.phi_x * np.asarray(y, dtype=float) + self.phi_y * np.asarray(x, dtype=float)


@dataclass(frozen=True)
class Esforcos:
    """N (kN, compressão positiva), Mx = ∫σ·y dA, My = ∫σ·x dA (kN·m) e a tangente 3×3 em (ε0, φx, φy)."""
    n: float
    mx: float
    my: float
    tangente: np.ndarray


def _geometria(secao: SecaoConcreto):
    """Dados fixos da seção para a integração, guardados nela (desempenho do dimensionamento dos pilares, 24/11/2026):
    a escala, os lados de cada anel (início e fim, sem o `np.roll` a cada plano), as barras por aço e a memória dos
    planos de ruína já integrados (`elu._ruina`). A chave é a identidade do concreto, dos anéis e das barras e o
    desconto do concreto nas barras e a malha do limite (D-2626): trocar qualquer um refaz o cache; alterar um anel no
    lugar não é usado em nenhum ponto do código."""
    chave = (id(secao.concreto), secao.descontar_concreto_nas_barras, secao.divisoes_malha,
             tuple(map(id, secao.contornos)), tuple(map(id, secao.furos)), tuple(map(id, secao.barras)))
    g = secao.__dict__.get("_geometria_integracao")
    if g is not None and g[0] == chave:
        return g[1]
    conteudo = _conteudo(secao)
    dados = _POR_CONTEUDO.get(conteudo) if conteudo is not None else None
    if dados is None:
        pts = secao.extremos()
        escala = float(np.ptp(pts[:, 0]) + np.ptp(pts[:, 1])) or 1.0
        lados = []
        for anel in secao.contornos + secao.furos:
            x0, y0 = np.ascontiguousarray(anel[:, 0], dtype=float), np.ascontiguousarray(anel[:, 1], dtype=float)
            lados.append((x0, y0, np.roll(x0, -1), np.roll(y0, -1)))
        dados = (escala, lados, _agrupar_barras(secao), {}, {})     # [4]: dados fixos do concreto (ES.4), fora da memória que recomeça
        if conteudo is not None:
            if len(_POR_CONTEUDO) >= _POR_CONTEUDO_MAX or _entradas_guardadas() > _POR_CONTEUDO_ENTRADAS_MAX:
                _POR_CONTEUDO.clear()
            _POR_CONTEUDO[conteudo] = dados
    secao.__dict__["_geometria_integracao"] = (chave, dados)
    return dados


# IU.F16 (05/12/2026, desempenho): seções de MESMO conteúdo (concreto, anéis, barras e aço, desconto) dividem os dados
# da integração e a memória dos planos de ruína. O dimensionamento dos pilares monta uma seção nova para cada arranjo
# de cada lance; os pilares iguais do edifício (mesma seção, mesmo concreto, mesmos arranjos candidatos) refaziam as
# mesmas integrações. A chave é o pickle do conteúdo (valores e tipos exatos), então a mesma entrada dá a mesma conta.
_POR_CONTEUDO: dict = {}
_POR_CONTEUDO_MAX = 400
# VI.10d7 (07/12/2026): teto também no total de entradas das memórias divididas. Nos pilares-parede da OBRA-4 cada seção
# guardava ~45 mil planos (~11 MB) e o processo passava de 4 GB antes das 400 seções; com 3 processos faltava memória
# (15 GB) e a obra rodava com 1. Esvaziar a memória não muda nenhum valor (a conta é refeita igual).
_POR_CONTEUDO_ENTRADAS_MAX = 1_000_000        # ≈ 250 MB (≈ 250 bytes por entrada, como o `elu._MEMORIA_MAX`)


def _entradas_guardadas() -> int:
    return sum(len(d[3]) for d in _POR_CONTEUDO.values())


def _conteudo(secao: SecaoConcreto) -> bytes | None:
    import pickle
    try:
        barras = list(secao.barras)
        # PG.70: as barras comuns entram por três vetores de números e pelos aços diferentes (cada um uma vez)
        if all(type(b) is Barra and type(b.x) is float and type(b.y) is float and type(b.bitola_mm) is float
               for b in barras):
            acos: dict = {}
            for b in barras:
                acos.setdefault(id(b.aco), (len(acos), b.aco))
            if len(acos) < 256:
                qual = bytes(acos[id(b.aco)][0] for b in barras)
                barras = (array("d", [v for b in barras for v in (b.x, b.y, b.bitola_mm)]).tobytes(), qual,
                          [a for _, a in acos.values()])
        return pickle.dumps((type(secao), secao.concreto, bool(secao.descontar_concreto_nas_barras),
                             int(secao.divisoes_malha),
                             [(a.dtype.str, a.shape, a.tobytes()) for a in map(np.asarray, secao.contornos)],
                             [(a.dtype.str, a.shape, a.tobytes()) for a in map(np.asarray, secao.furos)],
                             barras), protocol=pickle.HIGHEST_PROTOCOL)
    except Exception:                    # noqa: BLE001 (conteúdo que não serializa: dados só desta seção)
        return None


def _momentos_de_area(secao: SecaoConcreto, geo) -> tuple:
    """`secao.momentos_de_area()` guardado na memória da seção (ES.4: o plano uniforme volta muitas vezes)."""
    m = geo[4].get("momentos de área")
    if m is None:
        m = geo[4]["momentos de área"] = secao.momentos_de_area()
    return m


def _integrais_concreto(secao: SecaoConcreto, plano: PlanoDeformacao, funcao, quebras, grau: int = 2) -> np.ndarray:
    """Devolve I[a, b] = ∫∫ f(ε)·x^a·y^b dA para a + b ≤ `grau` (matriz 3×3 com a, b em 0..2; com grau 1, só N e os
    momentos, os termos de grau 2 ficam zero)."""
    gx, gy = plano.phi_y, plano.phi_x          # gradiente de ε em (x, y)
    g = float(np.hypot(gx, gy))
    I = np.zeros((3, 3))
    geo = _geometria(secao)
    escala, lados = geo[:2]
    if g * escala < 1e-13:                     # deformação uniforme
        A, Sx, Sy, Ixx, Iyy, Ixy = _momentos_de_area(secao, geo)
        s = float(funcao(np.array([plano.e0]))[0])
        I[0, 0], I[1, 0], I[0, 1], I[2, 0], I[0, 2], I[1, 1] = A, Sy, Sx, Iyy, Ixx, Ixy
        return s * I
    c, s_ = gx / g, gy / g                     # u = c·x + s·y ; v = −s·x + c·y
    uq = [(q - plano.e0) / g for q in quebras]
    nos, pesos = _GL[8] if bool(getattr(funcao, "n_inteiro", True)) else _GL[16]
    J = np.zeros((3, 3))                       # J[p, q] = ∫∫ f·u^p·v^q dA
    qs = np.sort(np.asarray(uq, dtype=float))
    for x0, y0, x1, y1 in lados:
        # todos os lados do anel de uma vez (mesma conta do lado a lado: Green por trechos entre as quebras do
        # diagrama, Gauss-Legendre em cada trecho; trecho de comprimento nulo pesa zero)
        u0, v0 = c * x0 + s_ * y0, -s_ * x0 + c * y0
        u1, v1 = c * x1 + s_ * y1, -s_ * x1 + c * y1
        ok = np.abs(u1 - u0) >= 1e-15
        ua, va, ub, vb = u0[ok], v0[ok], u1[ok], v1[ok]
        if ua.size == 0:
            continue
        lo, hi = np.minimum(ua, ub)[:, None], np.maximum(ua, ub)[:, None]
        sobe = (ub > ua)[:, None]
        meio = np.where(sobe, np.clip(qs[None, :], lo, hi), np.clip(qs[::-1][None, :], lo, hi))
        P = np.concatenate([ua[:, None], meio, ub[:, None]], axis=1)
        a_, b_ = P[:, :-1, None], P[:, 1:, None]
        u = 0.5 * (b_ - a_) * nos + 0.5 * (a_ + b_)
        w = 0.5 * (b_ - a_) * pesos
        v = va[:, None, None] + ((vb - va) / (ub - ua))[:, None, None] * (u - ua[:, None, None])
        f = np.asarray(funcao((plano.e0 + g * u).ravel()), dtype=float).reshape(u.shape)
        wf = w * f
        for p in range(grau + 1):
            up = wf * u ** p
            for q in range(grau + 1 - p):
                J[p, q] -= float(np.sum(up * v ** (q + 1))) / (q + 1)
    # x = c·u − s·v ; y = s·u + c·v
    I[0, 0] = J[0, 0]
    I[1, 0] = c * J[1, 0] - s_ * J[0, 1]
    I[0, 1] = s_ * J[1, 0] + c * J[0, 1]
    I[2, 0] = c * c * J[2, 0] - 2 * c * s_ * J[1, 1] + s_ * s_ * J[0, 2]
    I[0, 2] = s_ * s_ * J[2, 0] + 2 * c * s_ * J[1, 1] + c * c * J[0, 2]
    I[1, 1] = c * s_ * J[2, 0] + (c * c - s_ * s_) * J[1, 1] - c * s_ * J[0, 2]
    return I


class _Funcao:
    def __init__(self, f, n_inteiro: bool):
        self.f, self.n_inteiro = f, n_inteiro

    def __call__(self, e):
        return self.f(e)


def _montar(i_sig: np.ndarray, i_tan: np.ndarray) -> tuple[float, float, float, np.ndarray]:
    n, mx, my = i_sig[0, 0], i_sig[0, 1], i_sig[1, 0]
    # base [1, y, x]
    K = np.array([[i_tan[0, 0], i_tan[0, 1], i_tan[1, 0]],
                  [i_tan[0, 1], i_tan[0, 2], i_tan[1, 1]],
                  [i_tan[1, 0], i_tan[1, 1], i_tan[2, 0]]])
    return n, mx, my, K


def _barras(secao: SecaoConcreto, plano: PlanoDeformacao) -> tuple[float, float, float, np.ndarray]:
    """As barras como pontos, em vetor por aço (a mesma conta barra a barra, só agrupada: desempenho, U.10b2h)."""
    n = mx = my = 0.0
    K = np.zeros((3, 3))
    grupos: dict = {}
    for b in secao.barras:
        grupos.setdefault(b.aco, []).append(b)
    for aco, bs in grupos.items():
        x = np.fromiter((b.x for b in bs), float, len(bs))
        y = np.fromiter((b.y for b in bs), float, len(bs))
        a = np.fromiter((b.area for b in bs), float, len(bs))
        e = plano.e0 + plano.phi_x * y + plano.phi_y * x
        sig = np.asarray(aco.tensao(e), dtype=float)
        et = np.asarray(aco.tangente(e), dtype=float)
        if secao.descontar_concreto_nas_barras:
            sig = sig - np.asarray(secao.concreto.tensao(e), dtype=float)
            et = et - np.asarray(secao.concreto.tangente(e), dtype=float)
        f = sig * a
        n, mx, my = n + float(f.sum()), mx + float((f * y).sum()), my + float((f * x).sum())
        k = et * a
        K += np.array([[k.sum(), (k * y).sum(), (k * x).sum()],
                       [(k * y).sum(), (k * y * y).sum(), (k * x * y).sum()],
                       [(k * x).sum(), (k * x * y).sum(), (k * x * x).sum()]])
    return n, mx, my, K


def _integrais_tensao_e_tangente(secao: SecaoConcreto, plano: PlanoDeformacao, quebras,
                                 inteiro: bool) -> tuple[np.ndarray, np.ndarray]:
    """(`_integrais_concreto` da tensão, da tangente) do concreto, grau 2, numa passada só pelos lados (PG.3,
    28/11/2026): a geometria de cada trecho (u, v, pesos e as potências de u e v) é a mesma para as duas funções e
    sai uma vez. Cada operação é a do `_integrais_concreto`, na mesma ordem, sobre os mesmos blocos: o valor é igual
    bit a bit (`tests/test_integracao_rapida.py`). Era o passo mais demorado do método geral dos pilares circulares."""
    conc = secao.concreto
    funcoes = (conc.tensao, conc.tangente)
    gx, gy = plano.phi_y, plano.phi_x
    g = float(np.hypot(gx, gy))
    Is = [np.zeros((3, 3)), np.zeros((3, 3))]
    geo = _geometria(secao)
    escala, lados = geo[:2]
    if g * escala < 1e-13:                     # deformação uniforme
        A, Sx, Sy, Ixx, Iyy, Ixy = _momentos_de_area(secao, geo)
        out = []
        for funcao, I in zip(funcoes, Is):
            s = float(funcao(np.array([plano.e0]))[0])
            I[0, 0], I[1, 0], I[0, 1], I[2, 0], I[0, 2], I[1, 1] = A, Sy, Sx, Iyy, Ixx, Ixy
            out.append(s * I)
        return out[0], out[1]
    c, s_ = gx / g, gy / g
    uq = [(q - plano.e0) / g for q in quebras]
    nos, pesos = _GL[8] if inteiro else _GL[16]
    Js = [np.zeros((3, 3)), np.zeros((3, 3))]
    qs = np.sort(np.asarray(uq, dtype=float))
    qs_d, qs_r = qs[None, :], qs[::-1][None, :]
    for x0, y0, x1, y1 in lados:
        u0, v0 = c * x0 + s_ * y0, -s_ * x0 + c * y0
        u1, v1 = c * x1 + s_ * y1, -s_ * x1 + c * y1
        ok = np.abs(u1 - u0) >= 1e-15
        if ok.all():                           # PG.10: sem a cópia por máscara quando nenhum lado sai (ES.4)
            ua, va, ub, vb = u0, v0, u1, v1
        else:
            ua, va, ub, vb = u0[ok], v0[ok], u1[ok], v1[ok]
            if ua.size == 0:
                continue
        lo, hi = np.minimum(ua, ub)[:, None], np.maximum(ua, ub)[:, None]
        sobe = (ub > ua)[:, None]
        # np.clip(x, a, b) = mínimo(máximo(x, a), b), o mesmo valor (ES.4)
        meio = np.where(sobe, np.minimum(np.maximum(qs_d, lo), hi), np.minimum(np.maximum(qs_r, lo), hi))
        P = np.concatenate([ua[:, None], meio, ub[:, None]], axis=1)
        a_, b_ = P[:, :-1, None], P[:, 1:, None]
        u = 0.5 * (b_ - a_) * nos + 0.5 * (a_ + b_)
        w = 0.5 * (b_ - a_) * pesos
        v = va[:, None, None] + ((vb - va) / (ub - ua))[:, None, None] * (u - ua[:, None, None])
        e = (plano.e0 + g * u).ravel()
        # u**0 = 1 e x·1 = x exatos: o termo p = 0 usa wf direto (PG.10)
        potu = (None, u, u ** 2)
        potv = (v, v ** 2, v ** 3)
        for funcao, J in zip(funcoes, Js):
            wf = w * np.asarray(funcao(e), dtype=float).reshape(u.shape)
            for p in range(3):
                up = wf if p == 0 else wf * potu[p]
                for q in range(3 - p):          # ndarray.sum: a mesma redução do np.sum, sem o despacho
                    J[p, q] -= float((up * potv[q]).sum()) / (q + 1)
    for J, I in zip(Js, Is):
        I[0, 0] = J[0, 0]
        I[1, 0] = c * J[1, 0] - s_ * J[0, 1]
        I[0, 1] = s_ * J[1, 0] + c * J[0, 1]
        I[2, 0] = c * c * J[2, 0] - 2 * c * s_ * J[1, 1] + s_ * s_ * J[0, 2]
        I[0, 2] = s_ * s_ * J[2, 0] + 2 * c * s_ * J[1, 1] + c * c * J[0, 2]
        I[1, 1] = c * s_ * J[2, 0] + (c * c - s_ * s_) * J[1, 1] - c * s_ * J[0, 2]
    return Is[0], Is[1]


def _barras_guardadas(secao: SecaoConcreto, plano: PlanoDeformacao) -> tuple[float, float, float, np.ndarray]:
    """`_barras` com os vetores por aço do cache da seção (`_agrupar_barras`, os mesmos de `_barras`, na mesma ordem) e
    cada soma feita uma vez (a matriz é simétrica: o mesmo float nas duas posições). Mesmo valor, bit a bit (PG.10)."""
    n = mx = my = 0.0
    K = np.zeros((3, 3))
    for aco, (x, y, a) in _geometria(secao)[2].items():
        e = plano.e0 + plano.phi_x * y + plano.phi_y * x
        sig = np.asarray(aco.tensao(e), dtype=float)
        et = np.asarray(aco.tangente(e), dtype=float)
        if secao.descontar_concreto_nas_barras:
            sig = sig - np.asarray(secao.concreto.tensao(e), dtype=float)
            et = et - np.asarray(secao.concreto.tangente(e), dtype=float)
        f = sig * a
        n, mx, my = n + float(f.sum()), mx + float((f * y).sum()), my + float((f * x).sum())
        k = et * a
        ky, kx = k * y, k * x
        s_k, s_ky, s_kx = k.sum(), ky.sum(), kx.sum()
        s_kxy = (kx * y).sum()
        K += np.array([[s_k, s_ky, s_kx],
                       [s_ky, (ky * y).sum(), s_kxy],
                       [s_kx, s_kxy, (kx * x).sum()]])
    return n, mx, my, K


def _secao_nucleo(secao: SecaoConcreto, geo):
    """PG.R2 (11/12/2026, ADR-0017): a seção no núcleo compilado (`estructo_nucleo.SecaoNucleo`), guardada com os dados
    fixos da integração, ou None (sem o núcleo, ou diagrama/expoente que o núcleo não cobre: fica a conta em Python).
    O núcleo repete `esforcos` operação por operação (igual bit a bit; tests/test_nucleo_secao.py)."""
    mem = geo[4]
    rs = mem.get("nucleo", ...)
    if rs is ...:
        rs = mem["nucleo"] = _montar_secao_nucleo(secao, geo)
    return rs


def _montar_secao_nucleo(secao: SecaoConcreto, geo):
    from estructo.geometria import nucleo
    lacos = nucleo.lacos_numpy()
    if lacos is None:
        return None
    conc = secao.concreto
    n = conc.n
    if conc.diagrama == DIAGRAMA_ESTADIO_II or type(n) is not float or n != 2.0:
        return None
    escala, lados, barras = geo[:3]
    barras_rs = []
    for aco, (x, y, a) in barras.items():
        if type(aco) is not Aco:                   # outra lei de aço: fica no Python
            return None
        fyd = aco.fyd
        barras_rs.append((x.tolist(), y.tolist(), a.tolist(), float(aco.es), float(fyd),
                          float(aco.eps_yd), float(aco.es * 1000.0)))
    nos, pesos = _GL[8]
    return nucleo.modulo().SecaoNucleo(
        [(x0.tolist(), y0.tolist(), x1.tolist(), y1.tolist()) for x0, y0, x1, y1 in lados], barras_rs,
        bool(secao.descontar_concreto_nas_barras), float(conc.eps_c2), float(conc.sigma_pico),
        float(conc.sigma_pico * conc.n / conc.eps_c2), [float(q) for q in conc.quebras()],
        nos.tolist(), pesos.tolist(), float(escala), lacos[0], lacos[1])


def esforcos(secao: SecaoConcreto, plano: PlanoDeformacao) -> Esforcos:
    """Esforços resistentes integrados de forma analítica (Green) mais as barras."""
    rs = _secao_nucleo(secao, _geometria(secao))
    if rs is not None:
        r = rs.esforcos(plano.e0, plano.phi_x, plano.phi_y)
        if r is not None:                          # PG.R2: o mesmo valor e o mesmo tipo da conta em Python
            n, mx, my, k = r
            return Esforcos(np.float64(n), np.float64(mx), np.float64(my), np.array(k).reshape(3, 3))
    conc = secao.concreto
    inteiro = float(conc.n).is_integer()
    i_sig, i_tan = _integrais_tensao_e_tangente(secao, plano, conc.quebras(), inteiro)   # PG.3: uma passada só
    n, mx, my, K = _montar(i_sig, i_tan)
    nb, mxb, myb, Kb = _barras_guardadas(secao, plano)
    return Esforcos(n + nb, mx + mxb, my + myb, K + Kb)


def memoria(secao: SecaoConcreto) -> dict:
    """Dicionário da seção para guardar resultados que só dependem dela (zerado quando a seção muda)."""
    return _geometria(secao)[3]


def resultantes(secao: SecaoConcreto, plano: PlanoDeformacao) -> tuple[float, float, float]:
    """(N, Mx, My) de `esforcos` sem a tangente: as mesmas contas da tensão no concreto e nas barras, só sem a
    integral da tangente, que o ELU (curvas e aproveitamentos) não usa (desempenho do dimensionamento do modelo).
    Com aços diferentes a ordem das somas muda e os valores podem diferir de `esforcos` no arredondamento (~1e-16 relativo).
    ES.4 (28/11/2026): o plano inclinado vai por `_resultantes_inclinado`, a mesma conta do `_integrais_concreto` com
    grau 1 sem a sobrecarga (mesmo valor, bit a bit; `tests/test_integracao_rapida.py`)."""
    return _resultantes_geo(secao, plano, _geometria(secao))


def _resultantes_geo(secao: SecaoConcreto, plano: PlanoDeformacao, geo) -> tuple[float, float, float]:
    """`resultantes` com os dados da `_geometria` já em mãos (M5b, 10/12/2026: o ELU chama esta conta milhões de vezes
    e a chave da `_geometria` custava tanto quanto a busca). Mesma conta, bit a bit."""
    rs = _secao_nucleo(secao, geo)
    if rs is not None:                         # PG.R3: o plano inclinado no núcleo (mesma conta, mesmo valor)
        r = rs.resultantes(plano.e0, plano.phi_x, plano.phi_y)
        if r is not None:
            return r
    elif float(np.hypot(plano.phi_y, plano.phi_x)) * geo[0] >= 1e-13:
        return _resultantes_inclinado(secao, plano, geo)
    conc = secao.concreto
    i_sig = _integrais_concreto(secao, plano, _Funcao(conc.tensao, float(conc.n).is_integer()), conc.quebras(), grau=1)
    n, mx, my = i_sig[0, 0], i_sig[0, 1], i_sig[1, 0]
    for aco, (x, y, a) in geo[2].items():
        e = plano.e0 + plano.phi_x * y + plano.phi_y * x
        sig = np.asarray(aco.tensao(e), dtype=float)
        if secao.descontar_concreto_nas_barras:
            sig = sig - np.asarray(conc.tensao(e), dtype=float)
        f = sig * a
        n, mx, my = n + float(f.sum()), mx + float((f * y).sum()), my + float((f * x).sum())
    return float(n), float(mx), float(my)


# --- ES.4 (28/11/2026): as mesmas contas, com menos chamadas ao numpy -------------------------------------------
# Cada conta abaixo repete, na mesma ordem, uma operação de `_integrais_concreto` (grau 1), de `Concreto.tensao`, de
# `Aco.tensao` ou do laço das barras de `resultantes`: np.clip(x, a, b) = mínimo(máximo(x, a), b); u**0 = 1, v**1 = v e
# v**2 = v·v são exatos; 0 − x = −x. As somas são as mesmas reduções do numpy sobre os mesmos blocos contíguos, de
# modo que o valor sai igual bit a bit (o teste compara com a conta original em planos de todas as direções).

def _dados_concreto(secao: SecaoConcreto, geo) -> tuple:
    """(linear, εc2, σ pico, n, quebras, n inteiro) do concreto da seção, guardados com a geometria (a chave do cache
    da `_geometria` inclui a identidade do concreto)."""
    mem = geo[4]
    d = mem.get("concreto")
    if d is None:
        c = secao.concreto
        d = mem["concreto"] = (c.diagrama == DIAGRAMA_ESTADIO_II, c.eps_c2, c.sigma_pico, c.n, c.quebras(),
                                   float(c.n).is_integer())
    return d


def _tensao_concreto(secao: SecaoConcreto, dados: tuple, e: np.ndarray) -> np.ndarray:
    """`Concreto.tensao` (parábola-retângulo) com os dados guardados; o estádio II vai para a original."""
    linear, ec2, pico, n = dados[:4]
    if linear:
        return np.asarray(secao.concreto.tensao(e), dtype=float)
    t = np.minimum(np.maximum(e / ec2, 0.0), 1.0)
    return pico * (1.0 - (1.0 - t) ** n)


def _resultantes_inclinado(secao: SecaoConcreto, plano: PlanoDeformacao, geo) -> tuple[float, float, float]:
    escala, lados, barras = geo[:3]
    dados = _dados_concreto(secao, geo)
    gx, gy = plano.phi_y, plano.phi_x
    g = float(np.hypot(gx, gy))
    e0 = plano.e0
    c, s_ = gx / g, gy / g
    qs = np.sort(np.asarray([(q - e0) / g for q in dados[4]], dtype=float))
    qs_d, qs_r = qs[None, :], qs[::-1][None, :]
    nos, pesos = _GL[8] if dados[5] else _GL[16]
    j00 = j01 = j10 = 0.0
    for x0, y0, x1, y1 in lados:
        u0, v0 = c * x0 + s_ * y0, -s_ * x0 + c * y0
        u1, v1 = c * x1 + s_ * y1, -s_ * x1 + c * y1
        ok = np.abs(u1 - u0) >= 1e-15
        if ok.all():
            ua, va, ub, vb = u0, v0, u1, v1
        else:
            ua, va, ub, vb = u0[ok], v0[ok], u1[ok], v1[ok]
            if ua.size == 0:
                continue
        lo, hi = np.minimum(ua, ub)[:, None], np.maximum(ua, ub)[:, None]
        sobe = (ub > ua)[:, None]
        meio = np.where(sobe, np.minimum(np.maximum(qs_d, lo), hi), np.minimum(np.maximum(qs_r, lo), hi))
        P = np.concatenate([ua[:, None], meio, ub[:, None]], axis=1)
        a_, b_ = P[:, :-1, None], P[:, 1:, None]
        u = 0.5 * (b_ - a_) * nos + 0.5 * (a_ + b_)
        w = 0.5 * (b_ - a_) * pesos
        v = va[:, None, None] + ((vb - va) / (ub - ua))[:, None, None] * (u - ua[:, None, None])
        wf = w * _tensao_concreto(secao, dados, (e0 + g * u).ravel()).reshape(u.shape)
        j00 -= float((wf * v).sum())
        j01 -= float((wf * (v * v)).sum()) / 2
        j10 -= float(((wf * u) * v).sum())
    # x = c·u − s·v ; y = s·u + c·v (os termos de grau 1 do `_integrais_concreto`)
    n, mx, my = j00, s_ * j10 + c * j01, c * j10 - s_ * j01
    for aco, (x, y, a) in barras.items():
        e = e0 + plano.phi_x * y + plano.phi_y * x
        fyd = aco.fyd
        sig = np.minimum(np.maximum(e * aco.es * 1000.0, -fyd), fyd)
        if secao.descontar_concreto_nas_barras:
            sig = sig - _tensao_concreto(secao, dados, e)
        f = sig * a
        n, mx, my = n + float(f.sum()), mx + float((f * y).sum()), my + float((f * x).sum())
    return float(n), float(mx), float(my)


def resultantes_varios(secao: SecaoConcreto, planos) -> list[tuple[float, float, float]]:
    """`resultantes` de vários planos de uma vez (ES.4: as amostras de t de uma direção do ELU). Os planos inclinados
    sem lado paralelo à linha neutra vão numa conta só, vetorizada no eixo dos planos, com as mesmas reduções por plano
    (valor igual ao de `resultantes`, bit a bit); os outros, um a um."""
    planos = list(planos)
    geo = _geometria(secao)
    rs = _secao_nucleo(secao, geo)
    if rs is not None:                         # PG.R3: os planos que o Python faria juntos, no núcleo
        out = rs.resultantes_varios([float(p.e0) for p in planos], [float(p.phi_x) for p in planos],
                                    [float(p.phi_y) for p in planos])
        return [r if r is not None else _resultantes_geo(secao, planos[k], geo) for k, r in enumerate(out)]
    out: list = [None] * len(planos)
    escala, lados, barras = geo[:3]
    e0 = np.array([p.e0 for p in planos], dtype=float)
    fx = np.array([p.phi_x for p in planos], dtype=float)
    fy = np.array([p.phi_y for p in planos], dtype=float)
    g = np.hypot(fy, fx)
    juntos = g * escala >= 1e-13
    with np.errstate(divide="ignore", invalid="ignore"):
        c, s_ = fy / g, fx / g
    for x0, y0, x1, y1 in lados:            # lado paralelo à linha neutra: o plano vai sozinho (o lado sai da conta)
        cc, ss = c[:, None], s_[:, None]
        juntos &= np.all(np.abs((cc * x1 + ss * y1) - (cc * x0 + ss * y0)) >= 1e-15, axis=1)
    idx = np.flatnonzero(juntos)
    for k in np.flatnonzero(~juntos):
        out[k] = resultantes(secao, planos[k])
    if idx.size == 0:
        return out
    if idx.size == 1:
        out[idx[0]] = _resultantes_inclinado(secao, planos[idx[0]], geo)
        return out
    dados = _dados_concreto(secao, geo)
    e0, g, c, s_ = e0[idx], g[idx], c[idx], s_[idx]
    fx, fy = fx[idx], fy[idx]
    qs = np.sort(np.stack([(q - e0) / g for q in dados[4]], axis=1), axis=1)
    qs_d, qs_r = qs[:, None, :], qs[:, ::-1][:, None, :]
    nos, pesos = _GL[8] if dados[5] else _GL[16]
    m = idx.size
    j00, j01, j10 = np.zeros(m), np.zeros(m), np.zeros(m)
    cc, ss = c[:, None], s_[:, None]
    e0_4, g_4 = e0[:, None, None, None], g[:, None, None, None]
    for x0, y0, x1, y1 in lados:
        ua, va = cc * x0 + ss * y0, -ss * x0 + cc * y0
        ub, vb = cc * x1 + ss * y1, -ss * x1 + cc * y1
        lo, hi = np.minimum(ua, ub)[:, :, None], np.maximum(ua, ub)[:, :, None]
        sobe = (ub > ua)[:, :, None]
        meio = np.where(sobe, np.minimum(np.maximum(qs_d, lo), hi), np.minimum(np.maximum(qs_r, lo), hi))
        P = np.concatenate([ua[:, :, None], meio, ub[:, :, None]], axis=2)
        a_, b_ = P[:, :, :-1, None], P[:, :, 1:, None]
        u = 0.5 * (b_ - a_) * nos + 0.5 * (a_ + b_)
        w = 0.5 * (b_ - a_) * pesos
        v = va[:, :, None, None] + ((vb - va) / (ub - ua))[:, :, None, None] * (u - ua[:, :, None, None])
        wf = w * _tensao_concreto(secao, dados, e0_4 + g_4 * u)
        eixos = (1, 2, 3)
        j00 -= (wf * v).sum(axis=eixos)
        j01 -= (wf * (v * v)).sum(axis=eixos) / 2
        j10 -= ((wf * u) * v).sum(axis=eixos)
    n, mx, my = j00, s_ * j10 + c * j01, c * j10 - s_ * j01
    n, mx, my = [float(a) for a in n], [float(a) for a in mx], [float(a) for a in my]
    for aco, (x, y, a) in barras.items():
        e = e0[:, None] + fx[:, None] * y + fy[:, None] * x
        fyd = aco.fyd
        sig = np.minimum(np.maximum(e * aco.es * 1000.0, -fyd), fyd)
        if secao.descontar_concreto_nas_barras:
            sig = sig - _tensao_concreto(secao, dados, e)
        f = sig * a
        sf, sfy, sfx = f.sum(axis=1), (f * y).sum(axis=1), (f * x).sum(axis=1)
        for k in range(m):
            n[k], mx[k], my[k] = n[k] + float(sf[k]), mx[k] + float(sfy[k]), my[k] + float(sfx[k])
    for j, k in enumerate(idx):
        out[k] = (float(n[j]), float(mx[j]), float(my[j]))
    return out


def _barras_por_aco(secao: SecaoConcreto) -> dict:
    """{aço: (x, y, área)} das barras, em vetores (como o `_barras`), do cache da seção."""
    return _geometria(secao)[2]


def _agrupar_barras(secao: SecaoConcreto) -> dict:
    grupos: dict = {}
    for b in secao.barras:
        grupos.setdefault(b.aco, []).append(b)
    return {aco: (np.fromiter((b.x for b in bs), float, len(bs)), np.fromiter((b.y for b in bs), float, len(bs)),
                  np.fromiter((b.area for b in bs), float, len(bs))) for aco, bs in grupos.items()}


def esforcos_por_fibras(secao: SecaoConcreto, plano: PlanoDeformacao, lado: float = 0.005) -> Esforcos:
    """Conferência por fibras quadradas de lado `lado` (m), centro dentro do concreto."""
    pts = secao.extremos()
    x0, y0 = pts.min(axis=0)
    x1, y1 = pts.max(axis=0)
    xs = np.arange(x0 + lado / 2, x1, lado)
    ys = np.arange(y0 + lado / 2, y1, lado)
    X, Y = np.meshgrid(xs, ys)
    dentro = secao.contem(X, Y)
    x, y = X[dentro], Y[dentro]
    e = plano.em(x, y)
    da = lado * lado
    sig = secao.concreto.tensao(e) * da
    et = secao.concreto.tangente(e) * da
    z = np.vstack([np.ones_like(x), y, x])
    K = (z * et) @ z.T
    nb, mxb, myb, Kb = _barras(secao, plano)
    return Esforcos(float(sig.sum()) + nb, float((sig * y).sum()) + mxb, float((sig * x).sum()) + myb, K + Kb)
