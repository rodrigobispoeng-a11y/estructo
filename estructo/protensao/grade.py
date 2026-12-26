"""Placas de ancoragem e feixes de cordoalhas sempre em grade (Eng. Rodrigo, 23/11/2026, D-535).

Pedido: «organize os feixes sempre em arranjos simétricos quadrados ou retangulares X por Y», «nunca uma cordoalha
solitária», «a regra é só manter em grade ou linha ou coluna se couber» e «o que não quero é essa cordoalha sozinha
fora da grade» (a placa sozinha embaixo do arranjo 4 + 4 + 1 de 9 cordoalhas numa viga de 35 cm). O número de
cordoalhas é o do cálculo (decisão do mesmo dia: 9 ficam 9, em 3 × 3).

O VigaCalc vendorizado (`vigacalc/protensao_detalhe.py`) não é editado: ele enche cada camada de placas com o máximo
que cabe na largura e deixa o resto numa camada incompleta; os feixes no trecho junto seguem as colunas de placas
e um feixe de 3 vira triângulo. Aqui, enquanto o contexto `grade()` está ativo (as funções de `protensao.cabos`
que detalham, desenham e montam o 3D), três funções do módulo do app são trocadas pelas da regra do escritório:

- `arranjo_placas`: X placas por camada × Y camadas com X·Y = n, a grade com menos camadas que cabe na face (a de
  menor excentricidade, como o app escolhe), em pé ou deitada; linha (Y = 1) e coluna (X = 1) valem. Se nenhuma
  grade exata couber nas duas orientações, as camadas do app com as placas repartidas por igual (nunca uma sozinha).
- `arranjo_feixe`: o feixe de m cordoalhas é uma coluna de m, capas encostadas, centrada (espelha a coluna de
  placas de onde vem: a grade de placas X × Y vira, no trecho junto, a grade de cordoalhas X × Y).
- `feixes_alinhados`: um feixe por coluna de placas no z da coluna (regra do app de 02/11/2026); se alguma coluna
  passar de `MAX_FEIXE`, a grade X × Y de cordoalhas com Y ≤ MAX_FEIXE e menos linhas cujas colunas caibam na
  largura, com as colunas distribuídas por igual entre as folgas das placas.
"""

from __future__ import annotations

import functools
import threading
from contextlib import contextmanager

from estructo.protensao.vigacalc import protensao_detalhe as pdet

_ORIGINAIS = {"arranjo_placas": pdet.arranjo_placas, "arranjo_feixe": pdet.arranjo_feixe,
              "feixes_alinhados": pdet.feixes_alinhados}
_TRAVA = threading.RLock()
_ATIVO = [0]

# D-535 decidida (Eng. Rodrigo, 23/11/2026, 18h23 Cuiabá): entre colunas de cordoalhas vizinhas, no mínimo 2,5 cm
# livres entre faces das capas, para a passagem do concreto e dos agregados (4 cm entre eixos com a capa de 1,5 cm).
# Só se aplica quando os feixes não seguem as colunas de placas.
LIVRE_ENTRE_COLUNAS = 2.5


def grades(n: int) -> list[tuple[int, int]]:
    """(X por camada, Y camadas) com X·Y = n, da com menos camadas para a com mais (linha primeiro, coluna por
    último)."""
    return [(n // y, y) for y in range(1, n + 1) if n % y == 0]


def _grade_placas(bw: float, h: float, n: int, ordenada: float, deitada: bool,
                  esp: pdet.Espacamentos) -> pdet.Arranjo | None:
    """A grade X × Y de placas que cabe na face, centrada na largura e na ordenada do cabo médio (empurrada para
    dentro das folgas como no app, D52 a D55), com menos camadas. None se nenhuma grade couber."""
    larg, alt = (pdet.PLACA_ALTURA, pdet.PLACA_LARGURA) if deitada else (pdet.PLACA_LARGURA, pdet.PLACA_ALTURA)
    sh, sv = esp.entre_eixos(deitada)
    por, cam = pdet._capacidade(bw, h, deitada, esp)
    por = min(por, esp.colunas or por)       # o máximo de colunas pedido nos ajustes (19/12/2026, «2x2»)
    omin, omax = esp.folga + alt / 2, h - esp.folga - alt / 2
    for x, y in grades(n):
        if x > por or y > cam:
            continue
        altura = (y - 1) * sv
        if altura > omax - omin + 1e-9:
            continue
        base = ordenada - altura / 2
        base_ok = min(max(base, omin), omax - altura)
        z0 = bw / 2 - (x - 1) * sh / 2
        placas = [(z0 + j * sh, base_ok + (y - 1 - i) * sv) for i in range(y) for j in range(x)]
        return pdet.Arranjo(deitada, placas, deslocado=abs(base_ok - base) > 1e-6, esp=esp)
    return None


def arranjo_placas(bw: float, h: float, n: int, ordenada: float, deitada: bool | None = None,
                   esp: pdet.Espacamentos = pdet.PADRAO) -> pdet.Arranjo:
    """Como `protensao_detalhe.arranjo_placas` (D53: a orientação com menor excentricidade, empate deitada), só
    entre as grades X × Y; sem grade que caiba, o arranjo do app."""
    opcoes = [False, True] if deitada is None else [deitada]
    validos = [a for d in opcoes if (a := _grade_placas(bw, h, n, ordenada, d, esp))]
    if not validos:
        app = _ORIGINAIS["arranjo_placas"](bw, h, n, ordenada, deitada, esp)
        return _equilibrado(app, n)
    return min(validos, key=lambda a: (round(a.excentricidade(ordenada), 6), not a.deitada))


def _equilibrado(app: pdet.Arranjo, n: int) -> pdet.Arranjo:
    """Sem grade exata: as mesmas camadas do app, com as placas repartidas por igual (diferença de no máximo uma,
    as camadas de cima com mais), centradas na largura; a camada incompleta de 1 placa some (11 em 35 cm: 4 + 4 + 3;
    13: 4 + 3 + 3 + 3 em vez de 4 + 4 + 4 + 1)."""
    cam = app.camadas
    sh = app.esp.entre_eixos(app.deitada)[0]
    base, resto = divmod(n, len(cam))
    colunas = app.colunas
    meio = (colunas[0] + colunas[-1]) / 2
    placas = []
    for i, o in enumerate(cam):
        k = base + (1 if i < resto else 0)
        placas += [(meio + (j - (k - 1) / 2) * sh, o) for j in range(k)]
    return pdet.Arranjo(app.deitada, placas, app.deslocado, app.esp)


def arranjo_feixe(m: int) -> list[tuple[float, float]]:
    """Deslocamentos (dz, do) do feixe de m: uma coluna de m cordoalhas com as capas encostadas, de cima para
    baixo, centrada."""
    d = pdet.D_CORDOALHA
    return [(0.0, ((m - 1) / 2 - k) * d) for k in range(m)]


def _zs_colunas(bw: float, x: int) -> list[float] | None:
    """z de x colunas distribuídas por igual entre as folgas das placas (eixo da placa mais externa possível);
    None se a distância entre colunas ficar menor que a capa mais a folga livre."""
    zmin = pdet.FOLGA + pdet.PLACA_LARGURA / 2
    if x == 1:
        return [bw / 2]
    passo = (bw - 2 * zmin) / (x - 1)
    if passo < pdet.D_CORDOALHA + LIVRE_ENTRE_COLUNAS - 1e-9:
        return None
    return [zmin + i * passo for i in range(x)]


def feixes_alinhados(arr: pdet.Arranjo, bw: float, max_feixe: int = pdet.MAX_FEIXE) -> list[tuple[float, int]]:
    """Feixes (z do centro, cordoalhas): um por coluna de placas (regra do app) ou a grade de cordoalhas."""
    colunas: dict[float, int] = {}
    for z, _ in arr.placas:
        colunas[round(z, 3)] = colunas.get(round(z, 3), 0) + 1
    if max(colunas.values()) <= max_feixe:
        return sorted(colunas.items())
    n = len(arr.placas)
    for x, y in grades(n):
        if y <= max_feixe and (zs := _zs_colunas(bw, x)):
            return [(z, y) for z in zs]
    return _ORIGINAIS["feixes_alinhados"](arr, bw, max_feixe)


@contextmanager
def grade():
    """Liga a regra da grade no módulo do app enquanto durar o bloco (reentrante; uma linha de execução por vez)."""
    with _TRAVA:
        if _ATIVO[0] == 0:
            pdet.arranjo_placas, pdet.arranjo_feixe, pdet.feixes_alinhados = (
                arranjo_placas, arranjo_feixe, feixes_alinhados)
        _ATIVO[0] += 1
        try:
            yield
        finally:
            _ATIVO[0] -= 1
            if _ATIVO[0] == 0:
                for k, f in _ORIGINAIS.items():
                    setattr(pdet, k, f)


def com_grade(func):
    """Decorador: a função roda com a regra da grade ligada."""
    @functools.wraps(func)
    def envolvida(*args, **kwargs):
        with grade():
            return func(*args, **kwargs)
    return envolvida
