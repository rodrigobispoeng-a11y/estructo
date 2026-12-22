"""VI.11d3c9 (D-2454): o yg do cortante do CAD/Vigas do TQS (d = h − yg, por faixa do vão).

O TQS calcula Vc, VRd2 e Asw com o CG estimado da armadura de flexão que os momentos da própria faixa pedem, não com o d
fixo nem com o arranjo real. A lei abaixo foi tirada do RELDTVeT de vigas isoladas processadas no TQS V26 (22/12/2026,
`tools/vigas_yg_tqs.py`): b de 14 a 40, h de 40 a 80, fck 25 a 40 e cobrimento de 2,5 a 4,0 cm. É REGRESSÃO das leituras
(±0,02 cm), não fórmula de norma nem de manual; o fck não entra.

- Com uma camada de barras φ, yg = c + 0,63 + φ/2, para φ = 1,25; 1,6; 2,0 e 2,5 cm.
- Cada φ serve até o momento M(φ) da área que cabe na largura: n = (b − c − 3,66 + s)/(φ + s) barras, com s = 2,28 cm
  (2,87 no ø25), As = n·π·φ²/4 e M(φ) = 1,084·As·fyd·d/1,4. Daí ao φ seguinte o yg cresce em reta, até 1,0985·M(φ).
- Acima de M(ø25) entram mais camadas: yg cresce (M/M(ø25) − 1)·(2,50 + 6,36/(b − c − 3,09)).

Com b < 14 cm a lei não vale (a 12 × 50 do TQS tem outro patamar, 4,72 cm): fora do que foi medido.
Unidades deste módulo: cm e tf·cm; M característico, em módulo. A borda em kN e m é `yg_das_faixas`. Sem Qt.
"""
from __future__ import annotations

import math

BITOLAS = (1.25, 1.6, 2.0, 2.5)                  # cm
ESPACO, ESPACO_25 = 2.28, 2.87                   # cm
FOLGA_LARGURA, FATOR_MOMENTO, RAMPA = 3.66, 1.084, 0.0985
CAMADAS_A, CAMADAS_B, CAMADAS_B0 = 2.50, 6.36, 3.09
FYD = 5.0 / 1.15                                 # tf/cm²: o CA-50 do TQS, 5000 kgf/cm²
GAMA_F = 1.4                                     # o do CAD/Vigas do TQS
TF_CM = 9.80665 / 100.0                          # kN·m por tf·cm
LARGURA_MINIMA = 14.0                            # cm: a menor largura medida


def momentos_das_bitolas(b: float, h: float, c: float) -> list[float]:
    """M(φ) (tf·cm) até onde cada bitola serve, na seção b × h (cm) com cobrimento c (cm)."""
    saida = []
    for phi in BITOLAS:
        s = ESPACO_25 if phi == BITOLAS[-1] else ESPACO
        n = (b - c - FOLGA_LARGURA + s) / (phi + s)
        d = h - c - 0.63 - phi / 2.0
        saida.append(FATOR_MOMENTO * n * math.pi * phi ** 2 / 4.0 * FYD * d / GAMA_F)
    return saida


def yg(m: float, b: float, h: float, c: float) -> float:
    """yg (cm) do momento característico m (tf·cm, em módulo) na seção b × h com cobrimento c (cm)."""
    limites = momentos_das_bitolas(b, h, c)
    y = c + 0.63 + BITOLAS[0] / 2.0
    for k, lim in enumerate(limites[:-1]):
        y += (BITOLAS[k + 1] - BITOLAS[k]) / 2.0 * min(max((m / lim - 1.0) / RAMPA, 0.0), 1.0)
    return y + max(0.0, m / limites[-1] - 1.0) * (CAMADAS_A + CAMADAS_B / (b - c - CAMADAS_B0))


def yg_nas_faixas(xs, ygs, divisas, a_l: float) -> list[float]:
    """O yg de cada faixa a partir do yg das seções `xs`. Faixa da ponta: o maior das seções dela, até o eixo efetivo do
    apoio. Faixa interna: o maior das seções dela e das duas a `a_l` além das divisas, em reta (o momento decalado,
    17.4.2.2 c). `divisas`: os limites das faixas, das faces de um apoio à do outro. Mesma unidade em todas."""
    def interp(x):
        x = min(max(x, xs[0]), xs[-1])
        for x0, x1, y0, y1 in zip(xs, xs[1:], ygs, ygs[1:]):
            if x <= x1:
                return y0 + (y1 - y0) * (x - x0) / (x1 - x0) if x1 > x0 else max(y0, y1)
        return ygs[-1]
    n = len(divisas) - 1
    saida = []
    for k in range(n):
        a, b = divisas[k], divisas[k + 1]
        ini = xs[0] if k == 0 else a
        fim = xs[-1] if k == n - 1 else b
        valores = [y for x, y in zip(xs, ygs) if ini - 1e-9 <= x <= fim + 1e-9]
        if 0 < k < n - 1:
            valores += [interp(a - a_l), interp(b + a_l)]
        saida.append(max(valores) if valores else max(interp(ini), interp(fim)))
    return saida
