"""Coeficientes do vento das formas que não são o galpão de uma ou duas águas (VN.1, D-4010). Sem Qt; ângulos em graus.

NBR 6123:2023: telhados múltiplos (Tabelas 10, 11 e 12), coberturas isoladas (7.2, Tabelas 24 e 25), muros e placas (7.1, Tabela 23), pressão
interna (6.3.2 e 6.3.3), fator topográfico (5.2) e força de atrito (6.1.5). Valores lidos das figuras do PDF da norma. Entre as linhas, linear."""
from __future__ import annotations

import math

from estructo.cargas import vento_cobertura as vc
from estructo.cargas.vento_cobertura import ForaDaTabela

SIMETRICO, SERRA_60, SERRA_VERTICAL = "simétrico", "água menor a 60°", "face vertical"
AGUAS = ("a", "b", "c", "d", "m", "n", "x", "z")

# θ → Ce das águas a*, b*, c*, d*, m*, n*, x*, z* com o vento perpendicular às cumeeiras
TABELA_10 = {5: (-0.9, -0.6, -0.4, -0.3, -0.3, -0.3, -0.3, -0.3), 10: (-1.1, -0.6, -0.4, -0.3, -0.3, -0.3, -0.3, -0.4),
             20: (-0.7, -0.6, -0.4, -0.3, -0.3, -0.3, -0.3, -0.5), 30: (-0.2, -0.6, -0.4, -0.3, -0.2, -0.3, -0.2, -0.5),
             45: (0.3, -0.6, -0.6, -0.4, -0.2, -0.4, -0.2, -0.5)}
TABELA_11 = {False: (0.6, -0.7, -0.7, -0.4, -0.3, -0.2, -0.1, -0.3), True: (-0.5, -0.3, -0.3, -0.3, -0.4, -0.6, -0.6, -0.1)}     # True: vento a 180°
# as duas últimas: a água m* ao lado de d* (nota a) e a n* ao lado de x* (nota b)
TABELA_12 = {False: {10: (0.6, -0.6, -0.5, -0.2, 0.2, -0.2, 0.2, -0.2, 0.2, -0.2), 15: (0.6, -0.7, -0.6, -0.2, 0.1, -0.2, 0.1, -0.3, 0.1, -0.2),
                     30: (0.7, -0.7, -0.6, -0.4, 0.1, -0.2, 0.1, -0.2, -0.3, -0.2)},
             True: {10: (-0.2, -0.1, -0.2, -0.1, -0.2, -0.2, -0.4, -0.2, -0.2, -0.2), 15: (-0.2, -0.1, -0.2, -0.1, -0.2, -0.2, -0.5, -0.2, -0.2, -0.2),
                    30: (-0.2, -0.1, -0.1, -0.1, -0.2, -0.1, -0.6, 0.1, -0.2, -0.5)}}
# θ → Ce das faixas b1, b2 e b3 com o vento ao longo das cumeeiras
AO_LONGO = {SIMETRICO: {0: (-0.8, -0.6, -0.2)}, SERRA_60: {0: (-0.8, -0.6, -0.2)},
            SERRA_VERTICAL: {10: (-0.8, -0.6, -0.2), 15: (-0.8, -0.6, -0.2), 30: (-0.9, -0.6, -0.3)}}
# a/b → platibanda ÷ h → Ce (barlavento, sotavento) no vento perpendicular à calha e (metade de barlavento, a outra) no vento ao longo dela
TABELA_9 = {1.0: {0.05: (-0.6, -0.2, -0.7, -0.1), 0.1: (-0.7, -0.4, -0.7, -0.3)},
            2.0: {0.05: (-0.8, -0.3, -0.4, 0.2), 0.1: (-0.8, -0.5, -0.5, 0.2)}}
CPE_MEDIO_BORDA, CPE_MEDIO_INTERNO = -2.0, -1.5             # hachuras das Tabelas 10 a 12
CP_VEDACAO_ISOLADA = 2.0                                    # 7.2.6, com os dois sinais
ATRITO_ISOLADA = 0.05                                       # 7.2.2; a edição de 2023 traz 0,5 (D-4011, decisão do Eng. Rodrigo)
ABA_PERPENDICULAR, ATRITO_ABA = (1.3, 0.8), 0.05            # 7.2.5: abas a barlavento e a sotavento; as paralelas ao vento
SUPERFICIES = {"lisa, sem nervuras transversais": 0.01, "ondulada": 0.02, "trapezoidal": 0.04}        # 6.1.5: Ct pela nervura transversal ao vento

BARLAVENTO = ((1.0, 0.1), (1.5, 0.3), (2.0, 0.5), (3.0, 0.6), (6.0, 0.8))                              # 6.3.2.1 c)
ALTA_SUCCAO = ((0.25, -0.4), (0.5, -0.5), (0.75, -0.6), (1.0, -0.7), (1.5, -0.8), (3.0, -0.9))


def _g(v: float, casas: int = 1) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _entre(pontos, x: float) -> float:
    if x <= pontos[0][0]:
        return pontos[0][1]
    for (x0, y0), (x1, y1) in zip(pontos, pontos[1:]):
        if x <= x1:
            return y0 + (x - x0) / (x1 - x0) * (y1 - y0)
    return pontos[-1][1]


def _linha(tabela: dict, theta: float) -> tuple[float, ...]:
    colunas = zip(*tabela.values())
    return tuple(_entre(tuple(zip(tabela, c)), theta) for c in colunas)


# --- telhados múltiplos ----------------------------------------------------------------------------------------------
def nomes_das_aguas(tramos: int) -> tuple[str, ...]:
    """As águas na ordem da figura: o primeiro tramo é a*b*, o segundo c*d*, o último x*z* e os do meio m*n*."""
    if tramos < 2:
        raise ForaDaTabela("telhado múltiplo pede ao menos dois tramos")
    meio = ["c", "d"] if tramos > 2 else []
    return ("a", "b", *meio, *("m", "n") * max(tramos - 3, 0), "x", "z")


def multiplo_transversal(tipo: str, theta: float, tramos: int, volta: bool = False) -> tuple[float, ...]:
    """Ce de cada água, da esquerda para a direita da figura. `volta`: vento a 180° (nos simétricos, a mesma tabela espelhada)."""
    nomes = nomes_das_aguas(tramos)
    if tipo == SIMETRICO:
        _faixa(theta, 5, 45)
        v = dict(zip(AGUAS, _linha(TABELA_10, theta)))
        saida = tuple(v[n] for n in nomes)
        return saida[::-1] if volta else saida
    if tipo == SERRA_60:
        v = dict(zip(AGUAS, TABELA_11[volta]))
        return tuple(v[n] for n in nomes)
    _faixa(theta, 10, 30)
    *valores, m_de_d, n_de_x = _linha(TABELA_12[volta], theta)
    v = dict(zip(AGUAS, valores))
    saida = [v[n] for n in nomes]
    if tramos > 3:
        saida[4], saida[-3] = m_de_d, n_de_x
    return tuple(saida)


def _faixa(theta: float, minimo: float, maximo: float) -> None:
    if not minimo - 0.01 <= theta <= maximo + 0.01:
        raise ForaDaTabela(f"inclinação de {_g(theta)}° fora da tabela, que vai de {minimo:g}° a {maximo:g}°")


def multiplo_longitudinal(tipo: str, theta: float, h: float) -> tuple[tuple[float, float], ...]:
    """((distância da ponta de barlavento até onde vale, Ce), …)."""
    b1, b2, b3 = _linha(AO_LONGO[tipo], theta)
    return (h, b1), (2 * h, b2), (math.inf, b3)


def atrito_serra_vertical(theta: float, volta: bool) -> float:
    """Ct sobre a planta inteira do telhado de face vertical, vento perpendicular às cumeeiras (Tabela 12, nota 2)."""
    return 0.001 * theta + 0.02 if volta else 0.1


# --- duas águas com calha central e arco -----------------------------------------------------------------------------
def calha_central(theta: float, a: float, b: float, h: float, platibanda: float) -> tuple[float, float, float, float]:
    """Ce da Tabela 9: vento perpendicular à calha (água de barlavento, de sotavento); vento ao longo dela (metade de barlavento, a outra)."""
    _faixa(theta, 10, 15)
    if a < b - 1e-9:
        raise ForaDaTabela("calha na menor dimensão da planta; a Tabela 9 tem a calha na maior")
    if h > 0.5 * b + 1e-9:
        raise ForaDaTabela("altura maior que a metade do vão; a Tabela 9 só tem h/b = 0,5")
    if platibanda > 0.2 * h + 1e-9:
        raise ForaDaTabela("platibanda maior que 1/5 da altura")
    return _linha({razao: _linha(t, platibanda / h) for razao, t in TABELA_9.items()}, a / b)


def bordas_da_calha(platibanda: float, h: float) -> tuple[float, float, float]:
    """cpe médio (cantos, beirais ao longo da calha, frente e fundos): o mais nocivo dos esquemas da Tabela 9."""
    return (-1.2, -1.2, -1.2) if platibanda >= 0.2 * h - 1e-9 else (-1.8, -1.5, -1.2)


def raio_do_arco(vao: float, flecha: float) -> float:
    return (vao ** 2 / 4 + flecha ** 2) / (2 * flecha)


def divisas_do_arco(vao: float, flecha: float, partes: int = 6) -> list[tuple[float, float]]:
    """(y, altura acima da nascente) dos pontos que dividem o arco em partes de mesmo comprimento."""
    r = raio_do_arco(vao, flecha)
    meio = math.asin(min(1.0, vao / 2 / r))
    angulos = [meio * (2 * k / partes - 1) for k in range(partes + 1)]
    return [(vao / 2 + r * math.sin(t), r * math.cos(t) - (r - flecha)) for t in angulos]


def area_do_arco(vao: float, flecha: float) -> float:
    """Entre o arco e a corda."""
    r = raio_do_arco(vao, flecha)
    meio = math.asin(min(1.0, vao / 2 / r))
    return r ** 2 * (meio - math.sin(meio) * math.cos(meio))


def abatido(vao: float, flecha: float) -> bool:
    return flecha / vao < min(vc.TABELA_15) - 1e-6


def arco_longitudinal(vao: float, flecha: float, l1: float, h: float) -> tuple[tuple[float, float], ...]:
    """Tabela 16, em quatro partes iguais; no arco abatido, o pior entre ela e o telhado plano da Tabela 7 (D-3980)."""
    faixas = [((k + 1) * l1 / 4, ce) for k, ce in enumerate(vc.TABELA_16)]
    if not abatido(vao, flecha):
        return tuple(faixas)
    plano = vc.longitudinal(vc.DUAS_AGUAS, 0.0, l1, vao, h, h / min(l1, vao))
    fins = sorted({min(x, l1) for x, _ce in (*faixas, *plano)})
    return tuple((x, min(next(ce for ate, ce in f if x <= ate + 1e-9) for f in (faixas, plano))) for x in fins)


# --- coberturas isoladas ---------------------------------------------------------------------------------------------
def isolada_uma_agua(tg: float, do_lado_alto: bool) -> tuple[tuple[float, float], ...]:
    """Os carregamentos da Tabela 24: (cp na borda de barlavento, cp na de sotavento). Positivo empurra a cobertura para baixo."""
    if tg > 0.7 + 1e-9:
        raise ForaDaTabela(f"tg θ = {_g(tg, 2)} acima de 0,7")
    sinal = -1.0 if do_lado_alto else 1.0
    casos = [(sinal * 2.0, sinal * tg)]
    if tg <= 0.2 + 1e-9:
        casos.append((-sinal * 2.0, -sinal * tg))
    elif tg < 0.3 - 1e-9:
        casos.append((-sinal * (6.0 - 20.0 * tg), -sinal * (0.6 - 2.0 * tg)))
    return tuple(casos)


def isolada_duas_aguas(tg: float, calha: bool = False) -> tuple[tuple[float, float], ...]:
    """Os dois carregamentos da Tabela 25: (cp da água de barlavento, cp da de sotavento). Positivo empurra para baixo; `calha`: as águas
    descem para o meio, e a tabela inverte o sentido."""
    if not 0.07 - 1e-9 <= tg <= 0.6 + 1e-9:
        raise ForaDaTabela(f"tg θ = {_g(tg, 2)} fora de 0,07 a 0,6")
    um = (min(2.4 * tg + 0.6, 2.0), 3.0 * tg - 0.5 if tg <= 0.4 else 0.7)
    dois = (0.6 * tg - 0.74, -1.0) if tg <= 0.4 else (6.5 * tg - 3.1, 5.0 * tg - 3.0)
    s = -1.0 if calha else 1.0
    return tuple((s * x, s * y) for x, y in (um, dois))


# --- muros e placas --------------------------------------------------------------------------------------------------
# ℓ/ha → (Cf a 90°, Cf na incidência oblíqua, ângulo dela, e/ℓ dela); afastado do solo de 0,25·ha ou mais, e apoiado nele
MURO = {False: ((1.0, 1.15, 1.8, 40.0, 0.4), (10.0, 1.3, 1.6, 50.0, 0.3), (60.0, 2.0, 2.0, 90.0, 0.5)),
        True: ((1.0, 1.1, 1.5, 40.0, 0.4), (10.0, 1.2, 1.5, 50.0, 0.3), (60.0, 1.2, 1.2, 90.0, 0.5))}


def muro(l: float, ha: float, afastamento: float = 0.0, placas_nas_pontas: bool = False) -> tuple[tuple[float, float, float], ...]:
    """((ângulo do vento com o muro, Cf, e em m a partir da borda de barlavento), …)."""
    r = l / ha
    if r < 1.0 - 1e-9:
        raise ForaDaTabela("comprimento menor que a altura")
    if placas_nas_pontas and r >= 10.0:
        r = 60.0
    k = min(max(afastamento / (0.25 * ha), 0.0), 1.0)

    def ler(coluna: int) -> float:
        solo, livre = (_entre(tuple((p[0], p[coluna]) for p in MURO[c]), r) for c in (True, False))
        return solo + k * (livre - solo)
    casos = [(90.0, ler(1), 0.5 * l)]
    if ler(3) < 89.5:                                           # perto de 60, os dois casos são o mesmo
        casos.append((ler(3), ler(2), ler(4) * l))
    return tuple(casos)


# --- pressão interna -------------------------------------------------------------------------------------------------
def cpi_dominante_a_barlavento(proporcao: float) -> float:
    return _entre(BARLAVENTO, proporcao)


def cpi_dominante_em_alta_succao(proporcao: float) -> float:
    return _entre(ALTA_SUCCAO, proporcao)


def cpi_pelas_areas(aberturas) -> float:
    """O Ci que equilibra a vazão (6.3.3): Σ ±A·√|Ce* − Ci| = 0. `aberturas`: pares (área, Ce*)."""
    aberturas = [(a, ce) for a, ce in aberturas if a > 0.0]
    if not aberturas:
        raise ValueError("informe a área de ao menos uma abertura")
    lo, hi = min(ce for _a, ce in aberturas), max(ce for _a, ce in aberturas)
    for _ in range(60):
        c = (lo + hi) / 2
        saldo = sum(a * math.copysign(math.sqrt(abs(ce - c)), ce - c) for a, ce in aberturas)
        lo, hi = (c, hi) if saldo > 0.0 else (lo, c)
    return (lo + hi) / 2


# --- topografia e atrito ---------------------------------------------------------------------------------------------
def s1_no_topo(z: float, theta: float, dt: float) -> float:
    """S1 no ponto B do talude ou morro (5.2 b)."""
    def ate_17(t: float) -> float:
        return max(1.0, 1.0 + (2.5 - z / dt) * math.tan(math.radians(t - 3.0)))
    no_45 = max(1.0, 1.0 + (2.5 - z / dt) * 0.31)
    if theta <= 3.0:
        return 1.0
    if theta < 6.0:
        return 1.0 + (theta - 3.0) / 3.0 * (ate_17(6.0) - 1.0)
    if theta <= 17.0:
        return ate_17(theta)
    if theta < 45.0:
        return ate_17(17.0) + (theta - 17.0) / 28.0 * (no_45 - ate_17(17.0))
    return no_45


def s1_no_ponto(z: float, theta: float, dt: float, x: float, morro: bool) -> float:
    """S1 à distância `x` do ponto B, em planta: negativa na encosta, positiva além do topo. No talude volta a 1 em 4·dt; no morro, no
    outro pé, com a encosta igual."""
    base = dt / math.tan(math.radians(theta)) if theta > 0 else math.inf
    alcance = base if x < 0 or morro else 4.0 * dt
    k = max(0.0, 1.0 - abs(x) / alcance) if math.isfinite(alcance) else 0.0
    return 1.0 + k * (s1_no_topo(z, theta, dt) - 1.0)


def atrito(ct_telhado: float, ct_paredes: float, l1: float, l2: float, h: float) -> float:
    """Ft/q da edificação corrente (6.1.5), em m²; zero quando ℓ2/h e ℓ2/ℓ1 não passam de 4."""
    if max(l2 / h, l2 / l1) <= 4.0:
        return 0.0
    resto = max(0.0, l2 - 4.0 * min(h, l1))
    return ct_telhado * l1 * resto + ct_paredes * 2.0 * h * resto
