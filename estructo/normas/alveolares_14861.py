"""NBR 14861:2022, laje alveolar: repartição transversal das cargas concentradas e lineares (8.5) e apoio mínimo (7.9.2). Sem Qt.

Os percentuais foram lidos nas curvas das Figuras 25 a 27 (docs/normas/ficha-14861-2022.md), nos vãos de 4 a 14 m; entre eles a
interpolação é linear. Hipóteses do programa em D-3085 e D-3086. Unidades: m, kN e MPa.
"""
from __future__ import annotations

import math

VAOS = (4.0, 6.0, 8.0, 10.0, 12.0, 14.0)                 # m, abscissas lidas
# %. Carga no centro: o painel carregado, o 1º e o 2º vizinhos (de cada lado); na lateral: o carregado e os quatro ao lado
LINEAR_CENTRO = ((27.9, 25.7, 24.0, 22.7, 21.6, 21.3), (21.4, 21.4, 21.4, 20.9, 20.3, 20.1), (13.7, 14.8, 15.4, 16.2, 16.8, 17.0))
LINEAR_LATERAL = ((50.9, 39.9, 32.4, 27.1, 24.3, 23.1), (25.0, 25.0, 24.0, 22.3, 20.9, 20.1), (12.7, 14.9, 16.6, 18.0, 19.1, 19.7),
                  (6.7, 10.3, 13.7, 16.0, 16.8, 17.0), (4.8, 8.3, 11.6, 14.3, 15.6, 16.2))                                   # Figura 25
PONTUAL_CENTRO = ((31.0, 26.1, 23.3, 22.0, 21.4, 21.3), (22.4, 21.7, 21.1, 20.7, 20.7, 20.6), (12.4, 15.1, 17.2, 18.5, 19.1, 19.2))  # 26
PONTUAL_LATERAL = ((51.0, 40.3, 33.3, 28.5, 26.4, 25.5), (30.0, 27.2, 25.5, 24.3, 23.2, 23.0), (12.5, 15.5, 17.6, 18.7, 18.9, 19.0),
                   (5.6, 9.6, 12.8, 15.1, 16.3, 16.7), (1.3, 5.6, 9.5, 12.5, 14.3, 15.1))                                    # Figura 27
CARGA_MAXIMA = 100.0             # kN, concentrada que as figuras cobrem (8.5.2)
CENTRADA = 3.0                   # m da lateral do pavimento (8.5.2 a)
MEIO, APOIO = 2.0, 20.0          # l/x no meio do vão e perto do apoio (8.5.2 b)
APOIO_DIRETO = 0.6               # σRd/fcd, concreto em concreto (7.9.2)
GAMA_C = GAMA_F = 1.4            # NBR 6118:2023, Tabelas 12.1 e 11.1


def _no_vao(curvas, vao: float) -> list[float]:
    """Frações lidas no `vao`. Abaixo de 4 m o carregado sobe até 100 % no vão nulo; acima de 14 m vale o de 14 m (D-3085)."""
    if vao < VAOS[0]:
        t = max(vao, 0.0) / VAOS[0]
        return [(1.0 - t if k == 0 else 0.0) + t * c[0] / 100.0 for k, c in enumerate(curvas)]
    for i in range(len(VAOS) - 1):
        if vao <= VAOS[i + 1]:
            t = (vao - VAOS[i]) / (VAOS[i + 1] - VAOS[i])
            return [(c[i] + t * (c[i + 1] - c[i])) / 100.0 for c in curvas]
    return [c[-1] / 100.0 for c in curvas]


def repartir(vao: float, da_lateral: float, do_apoio: float | None, larguras_da_borda=(), larguras_de_dentro=()) -> list[list[float]]:
    """[[carregado], para o lado da lateral mais próxima, para o outro lado]: a fração da carga em cada painel, somando 1.

    `da_lateral`: da carga à lateral do pavimento; `do_apoio`: da carga pontual ao apoio mais próximo, None na carga linear do vão.
    `larguras_…`: a largura de cada painel vizinho sobre a do inteiro, do mais próximo ao mais distante; só entram os que existem. O que
    a figura dá a painel que não existe volta para os outros, na proporção deles."""
    centro, lateral = (LINEAR_CENTRO, LINEAR_LATERAL) if do_apoio is None else (PONTUAL_CENTRO, PONTUAL_LATERAL)
    centro, lateral = _no_vao(centro, vao), _no_vao(lateral, vao)
    w = min(max(da_lateral / CENTRADA, 0.0), 1.0)                                                                   # 8.5.2 a
    centro += [0.0] * (len(lateral) - len(centro))
    dentro = [w * c + (1.0 - w) * b for c, b in zip(centro, lateral)]
    partes = [[dentro[0]], [w * c * b for c, b in zip(centro[1:3], larguras_da_borda)],
              [c * b for c, b in zip(dentro[1:], larguras_de_dentro)]]
    soma = sum(map(sum, partes))
    t = 0.0
    if do_apoio is not None:                                                                                        # 8.5.2 b
        l_x = vao / do_apoio if do_apoio > vao / APOIO else APOIO
        t = min(max((l_x - MEIO) / (APOIO - MEIO), 0.0), 1.0)
    partes = [[(1.0 - t) * p / soma for p in lado] for lado in partes]
    partes[0][0] += t
    return partes


def apoio_minimo(reacao_d: float, largura: float, fck: float, cobrimento: float, vao_livre: float, pre_moldado: bool = True) -> float:
    """m, comprimento de apoio da ponta do painel (7.9.2), concreto sobre concreto: a = a1 + √(a2² + a3² + t2² + t3²).

    `reacao_d` em kN, `fck` em MPa (o menor entre o painel e a viga), `cobrimento` da viga em m. a2 entra sempre com o cobrimento
    (conservador: a norma o pede com σSd > 0,4·fcd); a3 = 0, com os fios do painel cortados à vista na ponta."""
    a1 = reacao_d / (0.5 * largura * APOIO_DIRETO * fck * 1000.0 / GAMA_C)
    t2 = 0.015 if pre_moldado else 0.020
    return a1 + math.sqrt(cobrimento ** 2 + t2 ** 2 + (vao_livre / 2500.0) ** 2)


def apoio_recomendado(altura: float) -> float:
    """m: metade da altura do painel (7.9.2, nota)."""
    return altura / 2.0
