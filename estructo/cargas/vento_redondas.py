"""Coeficientes do vento em cilindros, cúpulas e corpos de seção constante (VN.4, D-4090). Sem Qt; ângulos em graus.

NBR 6123:2023: pressões em cilindro de seção circular (6.2.1, Tabela 13), arrasto de corpos de seção constante (6.2.2, Tabela 14), cúpulas sobre o
terreno (6.2.4.1, Tabela 21 e Figura 9) e sobre paredes cilíndricas (6.2.4.2, Tabela 22 e Figura 10), pressão interna do cilindro de topo aberto
(6.3.2.3). Entre as linhas e as colunas, linear."""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.cargas.vento_cobertura import ForaDaTabela
from estructo.cargas.vento_outras_formas import _entre, area_do_arco, raio_do_arco

LISA, RUGOSA_2, RUGOSA_8 = "lisa", "rugosa_2", "rugosa_8"
SUPERFICIES = {LISA: "Lisa: metal, concreto, reboco", RUGOSA_2: "Com saliências de 2 % do diâmetro", RUGOSA_8: "Com saliências de 8 % do diâmetro"}
REYNOLDS = 70_000.0                       # Re = 70 000·V·d
RE_DAS_PRESSOES = 420_000.0               # acima dele vale a Tabela 13

# β a partir da geratriz de barlavento → cpe na superfície rugosa (h/d = 10; até 2,5) e na lisa (10; até 2,5)
TABELA_13 = {0: (1.0, 1.0, 1.0, 1.0), 10: (0.9, 0.9, 0.9, 0.9), 20: (0.7, 0.7, 0.7, 0.7), 30: (0.4, 0.4, 0.35, 0.35), 40: (0.0, 0.0, 0.0, 0.0),
             50: (-0.5, -0.4, -0.7, -0.5), 60: (-0.95, -0.8, -1.2, -1.05), 70: (-1.25, -1.1, -1.4, -1.25), 80: (-1.2, -1.05, -1.45, -1.3),
             90: (-1.0, -0.85, -1.4, -1.2), 100: (-0.8, -0.65, -1.1, -0.85), 120: (-0.5, -0.35, -0.6, -0.4), 140: (-0.4, -0.3, -0.35, -0.25),
             160: (-0.4, -0.3, -0.35, -0.25), 180: (-0.4, -0.3, -0.35, -0.25)}

ELIPSE, RETANGULO, LOSANGO, PONTA, BASE, POLIGONO = "elipse", "retângulo", "losango", "triângulo de ponta", "triângulo de base", "polígono"
RAZOES = (0.5, 1.0, 2.0, 5.0, 10.0, 20.0, math.inf)      # colunas de h/ℓ1 da Tabela 14


@dataclass(frozen=True)
class Secao:
    nome: str
    forma: str
    raio: float                           # do canto ÷ ℓ1; no losango, ÷ lado
    l2: float                             # ℓ2/ℓ1; no polígono, o número de lados
    linhas: tuple[tuple[float, tuple[float, ...]], ...]        # Re·10⁻⁵ e Ca de cada coluna; uma linha só vale para todo Re


def _s(nome: str, forma: str, raio: float, l2: float, *linhas) -> Secao:
    return Secao(nome, forma, raio, l2, linhas)


CILINDRO = {
    LISA: ((3.5, (0.7, 0.7, 0.7, 0.8, 0.9, 1.0, 1.2)), (4.2, (0.5, 0.5, 0.5, 0.5, 0.5, 0.6, 0.6))),
    RUGOSA_2: ((0.0, (0.7, 0.7, 0.8, 0.8, 0.9, 1.0, 1.2)),),
    RUGOSA_8: ((0.0, (0.8, 0.8, 0.9, 1.0, 1.1, 1.2, 1.4)),)}
SECOES = {
    "elipse_1_2": _s("Elipse, ℓ1/ℓ2 = 1/2", ELIPSE, 0, 2, (4.2, (0.5, 0.5, 0.5, 0.5, 0.6, 0.6, 0.7)), (7.0, (0.2,) * 7)),
    "elipse_2": _s("Elipse, ℓ1/ℓ2 = 2", ELIPSE, 0, 0.5, (7.0, (0.8, 0.8, 0.9, 1.0, 1.1, 1.3, 1.7)), (8.0, (0.8, 0.8, 0.9, 1.0, 1.1, 1.3, 1.5))),
    "quadrado_r3": _s("Quadrado, r/ℓ1 = 1/3", RETANGULO, 1 / 3, 1, (3.5, (0.6, 0.6, 0.6, 0.7, 0.8, 0.8, 1.0)), (4.2, (0.4, 0.4, 0.4, 0.4, 0.5, 0.5, 0.5))),
    "quadrado_r6": _s("Quadrado, r/ℓ1 = 1/6", RETANGULO, 1 / 6, 1, (7.0, (0.7, 0.8, 0.8, 0.9, 1.0, 1.0, 1.3)), (8.0, (0.5, 0.5, 0.5, 0.5, 0.6, 0.6, 0.6))),
    "deitado_r2": _s("Retângulo ℓ1/ℓ2 = 1/2, r/ℓ1 = 1/2", RETANGULO, 1 / 2, 2, (2.0, (0.3,) * 6 + (0.4,)), (3.5, (0.2, 0.2, 0.2, 0.2, 0.3, 0.3, 0.3))),
    "deitado_r6": _s("Retângulo ℓ1/ℓ2 = 1/2, r/ℓ1 = 1/6", RETANGULO, 1 / 6, 2, (0.0, (0.5, 0.5, 0.5, 0.5, 0.6, 0.6, 0.7))),
    "em_pe_r12": _s("Retângulo ℓ1/ℓ2 = 2, r/ℓ1 = 1/12", RETANGULO, 1 / 12, 0.5, (0.0, (0.9, 0.9, 1.0, 1.1, 1.2, 1.5, 1.9))),
    "em_pe_r4": _s("Retângulo ℓ1/ℓ2 = 2, r/ℓ1 = 1/4", RETANGULO, 1 / 4, 0.5, (3.5, (0.7, 0.8, 0.8, 0.9, 1.0, 1.2, 1.6)), (4.2, (0.5, 0.5, 0.5, 0.5, 0.5, 0.6, 0.6))),
    "losango_r3": _s("Quadrado de quina, r/a = 1/3", LOSANGO, 1 / 3, 1, (4.2, (0.8, 0.8, 0.9, 1.0, 1.1, 1.3, 1.5)), (6.0, (0.5, 0.5, 0.5, 0.5, 0.5, 0.6, 0.6))),
    "losango_r12": _s("Quadrado de quina, r/a = 1/12", LOSANGO, 1 / 12, 1, (0.0, (0.9, 0.9, 0.9, 1.1, 1.2, 1.3, 1.6))),
    "losango_r48": _s("Quadrado de quina, r/a = 1/48", LOSANGO, 1 / 48, 1, (0.0, (0.9, 0.9, 0.9, 1.1, 1.2, 1.3, 1.6))),
    "ponta_r4": _s("Triângulo de ponta, r/ℓ1 = 1/4", PONTA, 1 / 4, 1, (7.0, (0.7, 0.7, 0.7, 0.8, 0.9, 1.0, 1.2)), (10.0, (0.4, 0.4, 0.4, 0.4, 0.5, 0.5, 0.5))),
    "ponta_r12": _s("Triângulo de ponta, r/ℓ1 = 1/12", PONTA, 1 / 12, 1, (0.0, (0.8, 0.8, 0.8, 1.0, 1.1, 1.2, 1.4))),
    "ponta_r48": _s("Triângulo de ponta, r/ℓ1 = 1/48", PONTA, 1 / 48, 1, (0.0, (0.7, 0.7, 0.8, 0.9, 1.0, 1.1, 1.3))),
    "base_r4": _s("Triângulo de base, r/ℓ1 = 1/4", BASE, 1 / 4, 1, (5.0, (0.7, 0.7, 0.8, 0.9, 1.0, 1.1, 1.3)), (7.0, (0.4, 0.4, 0.4, 0.4, 0.5, 0.5, 0.5))),
    "base_r12": _s("Triângulo de base, r/ℓ1 de 1/48 a 1/12", BASE, 1 / 12, 1, (0.0, (1.2, 1.2, 1.2, 1.4, 1.6, 1.7, 2.1))),
    "dodecagono": _s("Dodecágono", POLIGONO, 0, 12, (5.0, (0.7, 0.7, 0.8, 0.9, 1.0, 1.1, 1.3)), (12.0, (0.7, 0.7, 0.7, 0.7, 0.8, 0.9, 1.1))),
    "octogono": _s("Octógono", POLIGONO, 0, 8, (0.0, (1.0, 1.0, 1.1, 1.2, 1.2, 1.3, 1.4)))}

TABELA_21 = {1 / 15: (0.1, -0.3, 0.15), 1 / 10: (0.2, -0.3, 0.2), 1 / 8: (0.2, -0.4, 0.2), 1 / 6: (0.3, -0.5, 0.3), 1 / 4: (0.4, -0.6, 0.3),
             1 / 2: (0.6, -1.0, 0.5)}                                       # f/d → sobrepressão, sucção, Cs
SOTAVENTO_NO_TERRENO = -0.4                                                  # a sucção não passa disto atrás da linha de −0,4 da Figura 9
# f/d → h/d → cpe a barlavento, no topo e a sotavento. A última coluna da tabela diz «lateralmente», mas é o valor da borda de sotavento nas
# duas isóbaras da Figura 10; nas bordas laterais, a figura fica perto do valor do topo
TABELA_22 = {1 / 20: {0.25: (-1.4, -0.4, -0.2), 1.0: (-1.4, -0.5, -0.4)}, 1 / 15: {0.25: (-1.4, -0.5, -0.3), 1.0: (-1.5, -0.5, -0.4)},
             1 / 10: {0.25: (-1.2, -0.6, -0.3), 1.0: (-1.7, -0.8, -0.4)}, 1 / 6: {0.25: (-0.1, -0.9, -0.4), 1.0: (-1.4, -1.1, -0.4)},
             1 / 2: {0.25: (0.9, -1.5, -0.4), 0.5: (0.8, -1.7, -0.4), 1.0: (0.8, -1.7, -0.5)}}


def _colunas(tabela: dict, x: float) -> tuple[float, ...]:
    return tuple(_entre(tuple(zip(tabela, c)), x) for c in zip(*tabela.values()))


# --- cilindros e corpos de seção constante ---------------------------------------------------------------------------
def reynolds(v: float, d: float) -> float:
    return REYNOLDS * v * d


def cpe_do_cilindro(razao: float, lisa: bool) -> dict[int, float]:
    """β → cpe. `razao`: h/d, com metade do comprimento quando o vento passa pelos dois extremos. Acima de 10, os valores de 10."""
    k = min(max((razao - 2.5) / 7.5, 0.0), 1.0)
    i = 2 if lisa else 0
    return {b: v[i + 1] + k * (v[i] - v[i + 1]) for b, v in TABELA_13.items()}


def cpi_do_topo_aberto(razao: float) -> float:
    return -0.8 if razao >= 0.3 - 1e-9 else -0.5


def _na_razao(valores: tuple[float, ...], razao: float) -> float:
    if razao <= RAZOES[-2]:
        return _entre(tuple(zip(RAZOES[:-1], valores)), razao)
    return valores[-1] + (valores[-2] - valores[-1]) * RAZOES[-2] / razao       # de 20 ao infinito, linear em ℓ1/h


def ca(linhas, razao: float, re: float) -> float:
    """Ca da Tabela 14 para h/ℓ1 e o número de Reynolds."""
    return _entre(tuple((r * 1e5, _na_razao(v, razao)) for r, v in linhas), re)


def pior_arrasto(linhas, razao: float, l1: float, vk: float) -> tuple[float, float]:
    """(Ca, V) do maior Ca·V² até Vk: com o Ca que cai com o Reynolds, um vento mais fraco pode dar mais força (6.2.2)."""
    def forca(v: float) -> float:
        return ca(linhas, razao, reynolds(v, l1)) * v ** 2
    candidatas = [vk]
    if len(linhas) == 2:
        v1, v2 = (r * 1e5 / (REYNOLDS * l1) for r, _v in linhas)
        candidatas += [v1, v2]
        c1, c2 = (_na_razao(v, razao) for _r, v in linhas)
        if c1 > c2:                                                    # entre as duas linhas, Ca = c1 − k·(V − v1); máximo de Ca·V²
            k = (c1 - c2) / (v2 - v1)
            candidatas.append(min(max(2 * (c1 + k * v1) / (3 * k), v1), v2))
    v = max((x for x in candidatas if x <= vk), key=lambda x: (forca(x), x))
    return ca(linhas, razao, reynolds(v, l1)), v


def contorno(secao: str, passos: int = 8) -> list[tuple[float, float]]:
    """Os pontos da seção com ℓ1 = 1, o vento andando com x, para o desenho."""
    s = SECOES[secao]
    if s.forma == ELIPSE:
        return [(s.l2 / 2 * math.cos(t), math.sin(t) / 2) for t in (2 * math.pi * k / 72 for k in range(72))]
    if s.forma == POLIGONO:
        n, r = int(s.l2), 0.5 / math.cos(math.pi / s.l2)
        return [(r * math.cos(t), r * math.sin(t)) for t in (2 * math.pi * (k + 0.5) / n for k in range(n))]
    raio, h3 = s.raio, math.sqrt(3) / 2
    if s.forma == RETANGULO:
        cantos = [(x * s.l2 / 2, y / 2) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    elif s.forma == LOSANGO:                                           # ℓ1 é a diagonal menos o que o arredondamento tira
        lado = 1.0 / (math.sqrt(2) - 2 * raio * (math.sqrt(2) - 1))
        raio *= lado
        cantos = [(x * lado / math.sqrt(2), y * lado / math.sqrt(2)) for x, y in ((-1, 0), (0, -1), (1, 0), (0, 1))]
    else:
        s1 = 1 if s.forma == PONTA else -1
        cantos = [(-s1 * h3 / 2, 0.0), (s1 * h3 / 2, -0.5 * s1), (s1 * h3 / 2, 0.5 * s1)]
    saida = []
    for (ax, ay), (bx, by), (cx, cy) in zip(cantos[-1:] + cantos[:-1], cantos, cantos[1:] + cantos[:1]):
        u, v = (ax - bx, ay - by), (cx - bx, cy - by)
        nu, nv = math.hypot(*u), math.hypot(*v)
        u, v = (u[0] / nu, u[1] / nu), (v[0] / nv, v[1] / nv)
        meio = math.acos(max(-1.0, min(1.0, u[0] * v[0] + u[1] * v[1]))) / 2
        bis = (u[0] + v[0], u[1] + v[1])
        nb = math.hypot(*bis)
        o = (bx + bis[0] / nb * raio / math.sin(meio), by + bis[1] / nb * raio / math.sin(meio))
        de = math.atan2(by + u[1] * raio / math.tan(meio) - o[1], bx + u[0] * raio / math.tan(meio) - o[0])
        for k in range(passos + 1):                                    # os cantos andam no sentido anti-horário
            t = de + (math.pi - 2 * meio) * k / passos
            saida.append((o[0] + raio * math.cos(t), o[1] + raio * math.sin(t)))
    return saida


# --- cúpulas e coberturas de cilindro --------------------------------------------------------------------------------
def cupula_no_terreno(f_d: float) -> tuple[tuple[float, float, float], float]:
    """((cpe a barlavento, no topo, a sotavento), Cs)."""
    if not 1 / 15 - 1e-9 <= f_d <= 0.5 + 1e-9:
        raise ForaDaTabela("a flecha da cúpula sobre o terreno vai de 1/15 a 1/2 do diâmetro")
    mais, menos, cs = _colunas(TABELA_21, f_d)
    return (mais, menos, max(menos, SOTAVENTO_NO_TERRENO)), cs


def cupula_no_cilindro(f_d: float, h_d: float) -> tuple[float, float, float]:
    """cpe a barlavento, no topo e a sotavento. Fora da faixa da tabela, o valor da ponta dela."""
    return _colunas({f: _colunas(t, h_d) for f, t in TABELA_22.items()}, f_d)


def no_arco(cpes: tuple[float, float, float], s: float) -> float:
    """cpe na posição `s` ao longo do vento, de −1 (barlavento) a 1 (sotavento); 0 é o topo. Linear entre os três valores, como na
    EN 1991-1-4, 7.2.8, com o mesmo valor em cada faixa perpendicular ao vento."""
    bar, topo, sot = cpes
    return topo + (bar - topo) * -s if s < 0 else topo + (sot - topo) * s


def resultantes(cpes: tuple[float, float, float], d: float, f: float, conica: bool = False, n: int = 60) -> tuple[float, float, float]:
    """(para cima, a favor do vento) ÷ (q·πd²/4) das pressões externas na cúpula, ou no cone de mesma altura; e o momento de tombamento da parte
    vertical delas em torno do centro da borda ÷ (q·πd²/4·d)."""
    r = d / 2
    cima = vento = momento = 0.0
    raio = raio_do_arco(d, f) if not conica else 0.0
    aberto = math.asin(min(1.0, r / raio)) if raio else 0.0
    for i in range(n):
        if conica:                                                     # em cada anel, a normal e a área em planta
            rho = r * (i + 0.5) / n
            planta, tg = rho * r / n, f / r
        else:
            fi = aberto * (i + 0.5) / n
            rho = raio * math.sin(fi)
            planta, tg = rho * raio * math.cos(fi) * aberto / n, math.tan(fi)
        for k in range(2 * n):
            cos = math.cos(math.pi * (k + 0.5) / (2 * n))             # meia volta, por simetria
            s = rho * cos / r if conica else math.asin(min(1.0, max(-1.0, rho * cos / raio))) / aberto
            p = no_arco(cpes, s) * planta * math.pi / n                # as duas metades
            cima -= p
            vento -= p * tg * cos
            momento += p * rho * cos
    area = math.pi * d ** 2 / 4
    return cima / area, vento / area, momento / area / d


def frente_da_cobertura(d: float, f: float, conica: bool) -> float:
    """A área que a cobertura mostra ao vento, m²."""
    if f <= 0.0:
        return 0.0
    return d * f / 2 if conica else area_do_arco(d, f)
