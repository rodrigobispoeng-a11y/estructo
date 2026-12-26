"""Estado-limite último da seção (U.3, ADR-0011, proposta 3.3).

Planos de ruína pelos pivôs dos domínios (NBR 6118:2023, 17.2.2, com εc2 e εcu da 8.2.10.1 e alongamento
último do aço de 10‰), superfície de interação (N, Mx, My), curva Mx-My num N dado, curva N-M numa direção de
momento dada e o aproveitamento de uma solicitação pelas três definições da D-224.

Parâmetro dos planos de ruína numa direção θ (compressão do lado de z = x·cosθ + y·sinθ máximo):
- t ∈ [0, 1], pivô A: barra mais tracionada com −10‰; borda comprimida de −10‰ a εcu (domínios 1 e 2);
- t ∈ [1, 2], pivô B: borda comprimida com εcu; a borda oposta do concreto vai até 0 (domínios 3, 4 e 4a);
- t ∈ [2, 3], pivô C: ponto a (1 − εc2/εcu)·h da borda comprimida com εc2; a borda oposta vai de 0 a εc2
  (domínio 5, compressão uniforme εc2 em t = 3).
Com `SecaoConcreto.divisoes_malha` (D-2626) a borda e o h dos pivôs B e C são os dos centros dos quadros extremos.
Os três trechos se emendam com continuidade (t = 1 e t = 2 dão o mesmo plano dos dois lados).
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass

import numpy as np
from scipy.optimize import brentq

from estructo.concreto.secao.brent_lote import Brent
from estructo.concreto.secao.geometria import SecaoConcreto
from estructo.concreto.secao.integracao import (
    PlanoDeformacao,
    _geometria,
    _resultantes_geo,
    memoria,
    resultantes,
    resultantes_varios,
)

EPS_SU = 10e-3          # alongamento último convencional do aço (17.2.2, pivô A)


@dataclass(frozen=True)
class _R:
    """(N, Mx, My) resistentes de um plano (`integracao.resultantes`)."""
    n: float
    mx: float
    my: float


@dataclass(frozen=True)
class _Faixa:
    z_topo: float       # fibra de concreto mais comprimida
    z_base: float       # fibra de concreto oposta
    z_aco: float        # barra mais tracionada (sem barras: a fibra oposta)


def _faixa(secao: SecaoConcreto, theta: float) -> _Faixa:
    """Faixa da seção na direção θ, guardada na seção (`_ruina`): a mesma direção serve a todos os t e N."""
    return _faixa_em(memoria(secao), secao, theta)


def _faixa_em(mem: dict, secao: SecaoConcreto, theta: float) -> _Faixa:
    chave = ("faixa", theta)
    f = mem.get(chave)
    if f is None:
        f = mem[chave] = _faixa_calculada(secao, theta)
    return f


def _faixa_calculada(secao: SecaoConcreto, theta: float) -> _Faixa:
    c, s = math.cos(theta), math.sin(theta)
    v = secao.fibras_do_limite()                           # os vértices, ou os centros da malha (D-2626)
    z = v[:, 0] * c + v[:, 1] * s
    zb = [b.x * c + b.y * s for b in secao.barras]
    return _Faixa(float(z.max()), float(z.min()), float(min(zb)) if zb else float(z.min()))


def _plano(theta: float, a: float, b: float) -> PlanoDeformacao:
    """ε = a + b·z, z = x·cosθ + y·sinθ ⇒ ε0 = a, φy = b·cosθ (coeficiente de x), φx = b·sinθ (de y)."""
    return PlanoDeformacao(a, phi_x=b * math.sin(theta), phi_y=b * math.cos(theta))


def _pela_reta(z1: float, e1: float, z2: float, e2: float) -> tuple[float, float]:
    b = (e1 - e2) / (z1 - z2)
    return e1 - b * z1, b


def plano_de_ruina(secao: SecaoConcreto, theta: float, t: float) -> PlanoDeformacao:
    """Plano de ruína na direção θ (rad) com o parâmetro t ∈ [0, 3] (ver o cabeçalho do módulo)."""
    if not 0.0 <= t <= 3.0:
        raise ValueError("t fora de [0, 3]")
    return _plano_na_faixa(secao.concreto, _faixa(secao, theta), theta, t)


def _plano_na_faixa(conc, f: _Faixa, theta: float, t: float) -> PlanoDeformacao:
    """`plano_de_ruina` com a faixa da direção já em mãos (M5b: mesma conta, sem buscar a faixa a cada plano)."""
    ecu, ec2 = conc.eps_cu, conc.eps_c2
    h = f.z_topo - f.z_base
    if t <= 1.0:                                           # pivô A
        e_topo = -EPS_SU + t * (ecu + EPS_SU)
        if f.z_topo - f.z_aco < 1e-12:                     # só uma linha de barras no topo: tração uniforme
            return _plano(theta, e_topo, 0.0)
        return _plano(theta, *_pela_reta(f.z_topo, e_topo, f.z_aco, -EPS_SU))
    if t <= 2.0:                                           # pivô B
        a1, b1 = _pela_reta(f.z_topo, ecu, f.z_aco, -EPS_SU) if f.z_topo - f.z_aco > 1e-12 else (-EPS_SU, 0.0)
        e_base_ini = a1 + b1 * f.z_base
        e_base = e_base_ini + (t - 1.0) * (0.0 - e_base_ini)
        return _plano(theta, *_pela_reta(f.z_topo, ecu, f.z_base, e_base))
    z_c = f.z_topo - (1.0 - ec2 / ecu) * h                 # pivô C
    e_base = (t - 2.0) * ec2
    if abs(e_base - ec2) < 1e-15:
        return _plano(theta, ec2, 0.0)
    return _plano(theta, *_pela_reta(z_c, ec2, f.z_base, e_base))


def dominio(secao: SecaoConcreto, theta: float, t: float) -> str:
    """Domínio de deformação (17.2.2) do plano de ruína (θ, t): '1', '2', '3', '4', '4a' ou '5'."""
    p = plano_de_ruina(secao, theta, t)
    f = _faixa(secao, theta)
    c, s = math.cos(theta), math.sin(theta)

    def eps(z):
        return p.e0 + (p.phi_y * c + p.phi_x * s) * z

    if t <= 1.0:
        return "1" if eps(f.z_topo) <= 0.0 else "2"
    if t <= 2.0:
        e_aco = eps(f.z_aco)
        eyd = min((b.aco.eps_yd for b in secao.barras), default=0.0)
        if e_aco <= -eyd:
            return "3"
        return "4" if e_aco < 0.0 else "4a"
    return "5"


# --- superfície e curvas ------------------------------------------------------------------------------------
@dataclass(frozen=True)
class PontoRuina:
    theta: float
    t: float
    n: float
    mx: float
    my: float
    dominio: str


_MEMORIA_MAX = 100_000     # entradas por seção (≈ 25 MB no pior caso); passou disso, a memória recomeça


def _ruina(secao: SecaoConcreto, theta: float, t: float) -> tuple[float, float, float]:
    """`resultantes` do plano de ruína (θ, t), guardado na seção: o dimensionamento dos pilares integra os mesmos
    planos muitas vezes (as amostras de t de uma direção servem a todo N; a direção achada é recalculada no fim).
    Mesmo valor que a conta direta (desempenho, 24/11/2026)."""
    mem = memoria(secao)
    chave = ("ruina", theta, t)
    r = mem.get(chave)
    if r is None:
        if len(mem) > _MEMORIA_MAX:
            mem.clear()
        r = mem[chave] = resultantes(secao, plano_de_ruina(secao, theta, t))
    return r


def _ruina_na_direcao(secao: SecaoConcreto, theta: float):
    """t ↦ `_ruina(secao, theta, t)` com a memória, a faixa e os dados da integração buscados uma vez só (M5b,
    10/12/2026: a busca de t integra milhões de planos de uma mesma direção e cada `_ruina` refazia a chave da
    `_geometria` duas vezes e buscava a faixa). Mesmas contas, mesma memória, mesmos valores bit a bit."""
    geo = _geometria(secao)
    mem = geo[3]
    f = _faixa_em(mem, secao, theta)
    conc = secao.concreto

    def ruina(t: float) -> tuple[float, float, float]:
        chave = ("ruina", theta, t)
        r = mem.get(chave)
        if r is None:
            if not 0.0 <= t <= 3.0:
                raise ValueError("t fora de [0, 3]")
            if len(mem) > _MEMORIA_MAX:
                mem.clear()
            r = mem[chave] = _resultantes_geo(secao, _plano_na_faixa(conc, f, theta, t), geo)
        return r
    return ruina


def _ruinas(secao: SecaoConcreto, theta: float, ts) -> None:
    """Põe na memória da seção as `resultantes` dos planos de ruína (θ, t) de todos os `ts` que faltam, numa conta só
    (`integracao.resultantes_varios`, mesmo valor de `_ruina`, bit a bit). ES.4 (28/11/2026): as amostras de t de uma
    direção saem juntas, em vez de uma integração por amostra."""
    mem = memoria(secao)
    falta = [t for t in ts if ("ruina", theta, t) not in mem]
    if len(falta) < 2:
        return
    if len(mem) + len(falta) > _MEMORIA_MAX:
        mem.clear()
    for t, r in zip(falta, resultantes_varios(secao, [plano_de_ruina(secao, theta, t) for t in falta])):
        mem[("ruina", theta, t)] = r


def _ponto(secao, theta, t) -> PontoRuina:
    r = _R(*_ruina(secao, theta, t))
    return PontoRuina(theta, t, r.n, r.mx, r.my, dominio(secao, theta, t))


def superficie_interacao(secao: SecaoConcreto, n_theta: int = 72, n_t: int = 61) -> np.ndarray:
    """Malha (n_theta × n_t × 3) de pontos (N, Mx, My) da superfície de interação, θ de 0 a 2π (sem repetir)."""
    out = np.empty((n_theta, n_t, 3))
    for i, th in enumerate(np.linspace(0.0, 2.0 * math.pi, n_theta, endpoint=False)):
        for j, t in enumerate(np.linspace(0.0, 3.0, n_t)):
            r = _R(*_ruina(secao, th, t))
            out[i, j] = (r.n, r.mx, r.my)
    return out


def limites_normal(secao: SecaoConcreto) -> tuple[float, float]:
    """(N mínimo, N máximo) resistentes: tração uniforme de 10‰ e compressão uniforme εc2 (t = 0 e t = 3).
    HIPÓTESE CONSERVADORA: com armadura assimétrica, N(t) no pivô C pode ter pico antes de t = 3 (até ~1 % acima
    de N(3) nos casos conferidos); esse excesso é desprezado aqui e nas curvas (D-224)."""
    return (_ruina(secao, 0.0, 0.0)[0], _ruina(secao, 0.0, 3.0)[0])


def _t_para_normal(secao: SecaoConcreto, theta: float, n_alvo: float, amostras: int = 13) -> float | None:
    """Parâmetro t do plano de ruína na direção θ com N = n_alvo (primeira troca de sinal a partir de t = 3,
    o lado mais comprimido; N cresce com t salvo pequenas oscilações do aço acima do pivô C). Guardado na seção
    (`_ruina`): a mesma direção e o mesmo N voltam no fim de cada busca de direção."""
    mem = memoria(secao)
    chave = ("t", theta, n_alvo, amostras)
    if chave not in mem:
        mem[chave] = _t_para_normal_calculado(secao, theta, n_alvo, amostras)
    return mem[chave]


def _t_para_normal_calculado(secao: SecaoConcreto, theta: float, n_alvo: float, amostras: int) -> float | None:
    busca = _inicio_da_busca_de_t(secao, theta, n_alvo, amostras)
    if not isinstance(busca, Brent):
        return busca
    ruina = _ruina_na_direcao(secao, theta)
    while (t := busca.proximo()) is not None:
        busca.receber(ruina(t)[0] - n_alvo)
    return busca.raiz


def _inicio_da_busca_de_t(secao: SecaoConcreto, theta: float, n_alvo: float, amostras: int):
    """Amostras de t de uma direção, vindo de t = 3 até a primeira troca de sinal de N − n_alvo: devolve o t já achado
    (3, uma amostra com N exato, ou None sem troca) ou a busca de Brent no intervalo da troca, com xtol = 1e-12."""
    ts = np.linspace(0.0, 3.0, amostras)
    ns = [None] * amostras                 # a busca vem de t = 3 até a primeira troca de sinal
    _ruinas(secao, theta, [float(t) for t in ts])      # ES.4: as amostras numa conta só (mesmos valores)

    ruina = _ruina_na_direcao(secao, theta)

    def n_em(k):
        if ns[k] is None:
            ns[k] = ruina(float(ts[k]))[0] - n_alvo
        return ns[k]

    if abs(n_em(amostras - 1)) < 1e-9:
        return 3.0
    for k in range(amostras - 1, 0, -1):
        if n_em(k - 1) * n_em(k) <= 0.0:
            if ns[k - 1] == 0.0:
                return float(ts[k - 1])
            return Brent(ts[k - 1], ts[k], ns[k - 1], ns[k], xtol=1e-12)
    return None


def _ts_para_normal(secao: SecaoConcreto, thetas, n_alvo: float, amostras: int = 13) -> None:
    """Põe na memória da seção o t de `_t_para_normal` de todas as direções `thetas` que faltam, com as buscas de
    Brent em passo travado: a cada passo, os planos pedidos por todas as direções vão numa integração só
    (`resultantes_varios`). M5c (10/12/2026): a varredura de 25 direções de cada N era metade do tempo dos pilares,
    com uma integração isolada por passo do brentq. Mesmas abscissas e mesma raiz do brentq do SciPy
    (`brent_lote`, porta linha a linha) e mesmas resultantes de `_ruina` (ES.4): valores iguais bit a bit."""
    mem = memoria(secao)
    buscas: dict = {}
    for th in thetas:
        th = float(th)
        chave = ("t", th, n_alvo, amostras)
        if chave in mem or th in buscas:
            continue
        busca = _inicio_da_busca_de_t(secao, th, n_alvo, amostras)
        if isinstance(busca, Brent):
            buscas[th] = busca
        else:
            mem[chave] = busca
    ativas = list(buscas.items())
    while ativas:
        pedidos, planos = [], []
        for th, busca in ativas:
            t = busca.proximo()
            if t is None:
                continue
            pedidos.append((th, busca, t))
            if ("ruina", th, t) not in mem:
                planos.append((th, t))
        if planos:
            if len(mem) + len(planos) > _MEMORIA_MAX:
                mem.clear()
            calc = resultantes_varios(secao, [plano_de_ruina(secao, th, t) for th, t in planos])
            for (th, t), r in zip(planos, calc):
                mem[("ruina", th, t)] = r
        for th, busca, t in pedidos:
            busca.receber(_ruina(secao, th, t)[0] - n_alvo)
        ativas = [(th, busca) for th, busca, _t in pedidos]
    for th, busca in buscas.items():
        mem[("t", th, n_alvo, amostras)] = busca.raiz


def curva_mx_my(secao: SecaoConcreto, n: float, n_theta: int = 72) -> list[PontoRuina]:
    """Curva Mx-My (contorno da superfície no plano N = n). Vazia se n fora de [N mín, N máx]."""
    pts = []
    ths = np.linspace(0.0, 2.0 * math.pi, n_theta, endpoint=False)
    _ts_para_normal(secao, ths, n)          # M5c: as buscas de t das direções juntas (mesmos valores)
    for th in ths:
        t = _t_para_normal(secao, float(th), n)
        if t is not None:
            pts.append(_ponto(secao, float(th), t))
    return pts


class ForaDaCurva(ValueError):
    """Neste N, a seção não resiste nem a M = 0 em relação à origem das coordenadas (o ponto de referência dos
    momentos, que deve ser o eixo do pilar), ou a direção pedida não existe na curva."""


def _direcao(mx: float, my: float) -> float:
    """Direção do vetor momento no plano (My, Mx), em rad: atan2(Mx, My)."""
    return math.atan2(mx, my)


def _varredura(secao: SecaoConcreto, n: float, n_theta: int = 24):
    """Amostra grossa da curva Mx-My em N = n: θ de 0 a 2π (com o fecho) e os (Mx, My) correspondentes."""
    ths = np.linspace(0.0, 2.0 * math.pi, n_theta + 1)
    _ts_para_normal(secao, ths, n)          # M5c: as buscas de t das direções juntas (mesmos valores)
    ms = []
    for th in ths:
        t = _t_para_normal(secao, float(th), n)
        if t is None:
            raise ForaDaCurva("N fora dos limites resistentes em alguma direção")
        r = _R(*_ruina(secao, float(th), t))
        ms.append((r.mx, r.my))
    return ths, np.array(ms)


def _theta_para_direcao(secao: SecaoConcreto, n: float, beta: float, centro: tuple[float, float] = (0.0, 0.0),
                        varredura=None) -> tuple[float, float]:
    """(θ, t) do ponto da curva Mx-My em N = n na direção β vista do `centro` (Mx, My)."""
    ths, ms = _varredura(secao, n) if varredura is None else varredura
    cmx, cmy = centro
    ang = [_direcao(mx - cmx, my - cmy) for mx, my in ms]
    m = len(ths) - 1

    def dif(th):
        t = _t_para_normal(secao, th, n)
        r = _R(*_ruina(secao, th, t))
        return math.remainder(_direcao(r.mx - cmx, r.my - cmy) - beta, 2.0 * math.pi)

    giro = sum(math.remainder(ang[k + 1] - ang[k], 2.0 * math.pi) for k in range(m))
    if abs(abs(giro) - 2.0 * math.pi) > 1e-6:
        raise ForaDaCurva("a curva Mx-My neste N não envolve o centro (M = 0 fora do núcleo de resistência)")
    d = [math.remainder(a - beta, 2.0 * math.pi) for a in ang]
    for k in range(m):
        if abs(d[k]) < 1e-12:
            return float(ths[k]), _t_para_normal(secao, float(ths[k]), n)
        if d[k] * d[k + 1] < 0.0 and abs(d[k] - d[k + 1]) < math.pi:
            r = _direcao_por_newton(secao, n, beta, centro, ths, d, k)
            if r is not None:
                return r
            th = brentq(dif, ths[k], ths[k + 1], xtol=1e-12)
            return th, _t_para_normal(secao, th, n)
    raise ForaDaCurva("direção de momento não encontrada na curva")


def _direcao_por_newton(secao: SecaoConcreto, n: float, beta: float, centro: tuple[float, float], ths, d, k: int,
                        iteracoes: int = 20) -> tuple[float, float] | None:
    """(θ, t) do ponto da curva Mx-My em N = n na direção β vista do `centro`, entre as direções ths[k] e ths[k+1] da
    amostra, pelo método de Newton nas duas incógnitas juntas: N(θ, t) − n = 0 e o ângulo de (Mx, My) − β = 0 (as
    mesmas equações da busca em dois níveis de `_theta_para_direcao`, brentq em θ com brentq em t dentro). Começo na
    interpolação linear da amostra; jacobiana por diferenças finitas, com os três planos numa integração só
    (`resultantes_varios`, mesmo valor de `resultantes`). Para quando o passo fica abaixo de 1e-12 em θ e em t (o
    xtol dos dois brentq); None quando sai do intervalo da amostra ou de t ∈ [0, 3], não converge ou a jacobiana se
    anula: aí vale a busca em dois níveis. M5 (revisão do código, 10/12/2026): a busca em dois níveis integra ~35
    planos por momento; esta, ~4 integrações de 3 planos. A raiz é a mesma, dentro do mesmo xtol (só o último
    dígito muda, aceito pelo Eng. Rodrigo)."""
    t0, t1 = _t_para_normal(secao, float(ths[k]), n), _t_para_normal(secao, float(ths[k + 1]), n)
    if t0 is None or t1 is None:
        return None
    a, b = float(ths[k]), float(ths[k + 1])
    frac = d[k] / (d[k] - d[k + 1])
    th, t = a + frac * (b - a), t0 + frac * (t1 - t0)
    cmx, cmy = centro
    h = 1e-7
    mem, conc = memoria(secao), secao.concreto

    def avaliar(th, t):
        """Resíduos (N − n, ângulo − β) em (θ, t) e a jacobiana por diferenças finitas, numa integração de 3 planos."""
        ht = h if t + h <= 3.0 else -h
        f0, f1 = _faixa_em(mem, secao, th), _faixa_em(mem, secao, th + h)       # M5b: a faixa sem a chave da seção
        rs = resultantes_varios(secao, [_plano_na_faixa(conc, f0, th, t), _plano_na_faixa(conc, f1, th + h, t),
                                        _plano_na_faixa(conc, f0, th, t + ht)])
        f = [(r[0] - n, math.remainder(_direcao(r[1] - cmx, r[2] - cmy) - beta, 2.0 * math.pi)) for r in rs]
        return f[0], ((f[1][0] - f[0][0]) / h, (f[2][0] - f[0][0]) / ht, (f[1][1] - f[0][1]) / h,
                      (f[2][1] - f[0][1]) / ht)

    f, (j11, j12, j21, j22) = avaliar(th, t)
    escala = abs(j12) or 1.0                    # N em unidades de t, para comparar com o ângulo

    def merito(f):
        return (f[0] / escala) ** 2 + f[1] ** 2

    for _ in range(iteracoes):
        det = j11 * j22 - j12 * j21
        if det == 0.0 or not math.isfinite(det):
            return None
        d_th = -(j22 * f[0] - j12 * f[1]) / det
        d_t = -(-j21 * f[0] + j11 * f[1]) / det
        if abs(d_th) <= 1e-12 and abs(d_t) <= 1e-12:
            th, t = th + d_th, t + d_t
            return (th, t) if a <= th <= b and 0.0 <= t <= 3.0 else None
        lam = 1.0                               # passo amortecido: dentro do intervalo e com o resíduo caindo
        for _ in range(8):
            th1, t1_ = th + lam * d_th, t + lam * d_t
            if a <= th1 <= b and 0.0 <= t1_ <= 3.0:
                f1, j1 = avaliar(th1, t1_)
                if merito(f1) < merito(f):
                    break
            lam *= 0.5
        else:
            return None
        th, t, f, (j11, j12, j21, j22) = th1, t1_, f1, j1
    return None


def _razao_ao_contorno(secao: SecaoConcreto, n: float, mx: float, my: float) -> float:
    """|S − C| / |R − C| no plano N = n, com C o centro da amostra da curva Mx-My (interior, pela convexidade da
    curva) e R o ponto da curva na direção de S vista de C. ≤ 1 dentro, 1 no contorno, > 1 fora; infinito se
    nenhum momento resiste em alguma direção neste N. Não depende de a curva envolver M = 0."""
    en = _elu_nucleo(secao)                      # PG.70: a mesma conta no núcleo compilado, bit a bit
    if en is not None and hasattr(en, "razao_ao_contorno"):
        razao = en.razao_ao_contorno(float(n), float(mx), float(my))
        if razao is not None:
            return razao
    return _razao_ao_contorno_py(secao, n, mx, my)


def _razao_ao_contorno_py(secao: SecaoConcreto, n: float, mx: float, my: float) -> float:
    try:
        v = _varredura(secao, n)
    except ForaDaCurva:
        return math.inf
    c = v[1][:-1].mean(axis=0)
    dm = math.hypot(mx - c[0], my - c[1])
    if dm == 0.0:
        return 0.0
    try:
        th, t = _theta_para_direcao(secao, n, _direcao(mx - c[0], my - c[1]), centro=(c[0], c[1]), varredura=v)
    except ForaDaCurva:                          # curva degenerada junto de N máximo: tratado como fora (conservador)
        return math.inf
    r = _R(*_ruina(secao, th, t))
    return dm / math.hypot(r.mx - c[0], r.my - c[1])


def momento_resistente(secao: SecaoConcreto, n: float, beta: float) -> PontoRuina:
    """Ponto da curva Mx-My em N = n com o momento na direção β (rad, medido de +My para +Mx)."""
    th, t = _theta_para_direcao(secao, n, beta)
    return _ponto(secao, th, t)


def curva_n_m(secao: SecaoConcreto, beta: float, n_pontos: int = 41) -> list[PontoRuina]:
    """Curva N-M com o momento na direção β, de N mínimo a N máximo (pontos internos). Os N em que a curva
    Mx-My não envolve M = 0 (seção assimétrica perto dos limites de N) ficam de fora."""
    n_min, n_max = limites_normal(secao)
    pontos = []
    for n in np.linspace(n_min, n_max, n_pontos + 2)[1:-1]:
        try:
            pontos.append(momento_resistente(secao, float(n), beta))
        except ForaDaCurva:
            pass
    return pontos


# --- aproveitamento (D-224) ---------------------------------------------------------------------------------
def aproveitamento_n_constante(secao: SecaoConcreto, n: float, mx: float, my: float) -> float:
    """|M| / |M resistente| na direção do momento solicitante, com N constante (definição de projeto, D-224).
    Momentos em relação à origem das coordenadas da seção (o eixo do pilar). N fora dos limites resistentes, ou
    um N em que nem M = 0 resiste, dá infinito."""
    n_min, n_max = limites_normal(secao)
    if not n_min < n < n_max:
        return math.inf
    m = math.hypot(mx, my)
    try:
        r = momento_resistente(secao, n, _direcao(mx, my) if m > 0.0 else 0.0)
    except ForaDaCurva:
        return math.inf                         # nem M = 0 resiste neste N: fora da superfície
    if m == 0.0:
        return 0.0
    return m / math.hypot(r.mx, r.my)


def aproveitamentos_n_constante(secao: SecaoConcreto, n: float, momentos) -> list[float]:
    """`aproveitamento_n_constante` para vários (Mx, My) no mesmo N, com uma só varredura da curva Mx-My (U.9c:
    envoltória mínima e seções do lance). Mesmos valores que as chamadas isoladas."""
    return list(aproveitamentos_em_ordem(secao, n, momentos))


def aproveitamentos_em_ordem(secao: SecaoConcreto, n: float, momentos):
    """Os mesmos valores de `aproveitamentos_n_constante`, um a um e na ordem dos momentos (PG.18: a busca do
    arranjo para no primeiro que não passa, sem calcular os momentos seguintes do mesmo N)."""
    momentos = list(momentos)
    en = _elu_nucleo(secao)
    if en is not None:
        yield from _aproveitamentos_no_nucleo(en, secao, n, momentos)
        return
    yield from _aproveitamentos_em_ordem_py(secao, n, momentos)


def _elu_nucleo(secao: SecaoConcreto):
    """G1c (12/12/2026): a verificação ELU da seção no núcleo compilado (`estructo_nucleo.EluNucleo`, com a memória das
    ruínas, dos t e das faixas), guardada com os dados fixos da integração, ou None (fica a conta em Python)."""
    geo = _geometria(secao)
    fixos = geo[4]
    en = fixos.get("elu_nucleo", ...)
    if en is ...:
        en = None
        from estructo.concreto.secao.integracao import _secao_nucleo
        from estructo.geometria import nucleo
        rs = _secao_nucleo(secao, geo)
        if rs is not None and hasattr(nucleo.modulo(), "EluNucleo"):
            v = secao.fibras_do_limite()
            conc = secao.concreto
            # PG.59 (23/12/2026): as duas contas de volta ao Python usam uma cópia da seção com os dados da integração sem
            # o `EluNucleo`. O coletor de lixo não enxerga dentro do objeto do Rust: com a própria seção (seção → dados →
            # EluNucleo → função → seção) nenhuma saía mais da memória. OBRA-7: 8 mil seções e 2 GB num só processo
            molde = copy.copy(secao)
            geo_molde = (*geo[:3], {}, dict(fixos))
            molde.__dict__["_geometria_integracao"] = (secao.__dict__["_geometria_integracao"][0], geo_molde)

            def uniforme(e0, phi_x, phi_y):
                return _resultantes_geo(molde, PlanoDeformacao(e0, phi_x=phi_x, phi_y=phi_y), geo_molde)

            def faixa(theta):
                f = _faixa_calculada(molde, theta)
                return f.z_topo, f.z_base, f.z_aco

            en = nucleo.modulo().EluNucleo(
                rs, ([float(x) for x in v[:, 0]], [float(y) for y in v[:, 1]]),
                ([float(b.x) for b in secao.barras], [float(b.y) for b in secao.barras]),
                (float(conc.eps_cu), float(conc.eps_c2)), np.linspace(0.0, 3.0, 13).tolist(),
                np.linspace(0.0, 2.0 * math.pi, 25).tolist(), uniforme, faixa)
        fixos["elu_nucleo"] = en
    return en


def _aproveitamentos_no_nucleo(en, secao: SecaoConcreto, n: float, momentos):
    """`aproveitamentos_em_ordem` pelo núcleo (mesmos valores, bit a bit; tests/test_elu_rust_g1c.py): ele para no
    primeiro aproveitamento acima de 1 (o que a busca do arranjo pede) e continua se quem chama pedir o seguinte; um
    momento que o núcleo não cobre (busca de reserva do brentq) é feito em Python, e um erro refaz o resto em Python."""
    i = 0
    while i < len(momentos):
        cod, us = en.aproveitamentos(float(n), momentos[i:], 1.0 + 1e-9)
        if cod == 0:
            yield from _aproveitamentos_em_ordem_py(secao, n, momentos[i:])
            return
        yield from us
        i += len(us)
        if cod == 1:
            yield from _aproveitamentos_em_ordem_py(secao, n, momentos[i:i + 1])
            i += 1


def _aproveitamentos_em_ordem_py(secao: SecaoConcreto, n: float, momentos):
    n_min, n_max = limites_normal(secao)
    if not n_min < n < n_max:
        yield from [math.inf] * len(momentos)
        return
    try:
        v = _varredura(secao, n)
    except ForaDaCurva:
        yield from [math.inf] * len(momentos)
        return
    for mx, my in momentos:
        m = math.hypot(mx, my)
        try:
            th, t = _theta_para_direcao(secao, n, _direcao(mx, my) if m > 0.0 else 0.0, varredura=v)
        except ForaDaCurva:
            yield math.inf
            continue
        if m == 0.0:
            yield 0.0
            continue
        r = _R(*_ruina(secao, th, t))
        yield m / math.hypot(r.mx, r.my)


def dentro_da_superficie(secao: SecaoConcreto, n: float, mx: float, my: float) -> bool:
    """Pertinência de (N, Mx, My) à superfície de interação (contorno incluído)."""
    return _razao_ao_contorno(secao, n, mx, my) <= 1.0


def aproveitamento_radial(secao: SecaoConcreto, n: float, mx: float, my: float,
                          origem: tuple[float, float, float] = (0.0, 0.0, 0.0)) -> float:
    """1/λ, com λ tal que origem + λ·(S − origem) está na superfície (D-224: raio da origem ou do ponto de 1ª
    ordem). A origem tem de estar dentro da superfície. A pertinência usa `_razao_ao_contorno`, que vale para
    seção assimétrica em que a curva Mx-My não envolve M = 0."""
    o = np.asarray(origem, dtype=float)
    d = np.array([n, mx, my]) - o
    if not np.any(d):
        return 0.0

    def fora(lam: float) -> float:
        return min(_razao_ao_contorno(secao, *(o + lam * d)), 2.0) - 1.0

    if fora(0.0) > 0.0:
        raise ValueError("a origem do raio está fora da superfície de interação")
    hi = 1.0
    while fora(hi) <= 0.0:
        hi *= 2.0
        if hi > 1e6:
            return 0.0
    lo = hi / 2.0 if hi > 1.0 else 0.0
    lam = brentq(fora, lo, hi, xtol=1e-12, rtol=1e-12)
    return 1.0 / lam
