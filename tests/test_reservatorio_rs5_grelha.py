"""RS.5: as hipóteses que igualam os esforços do reservatório aos do programa de referência (D-2688 e D-2689).

Oráculos: a série de Navier da placa sem torção (à mão), a reta do momento no encontro e a tabela de alojamento.
"""
import math

import numpy as np
import pytest

from estructo.analitico.solver import casca as cs
from estructo.piscinas import analise as an
from estructo.piscinas import dimensionamento as dp
from estructo.piscinas import viga_parede as vp

E, H, L, Q = 2.8e7, 0.12, 3.2, 10.0


def _placa_apoiada(n: int, torcao: float) -> float:
    """Momento no centro da placa quadrada apoiada nas quatro bordas (n × n cascas, ν = 0)."""
    a = L / n
    no = lambda i, j: i * (n + 1) + j
    nos = [(i * a, j * a, 0.0) for i in range(n + 1) for j in range(n + 1)]
    K, F, locais = np.zeros((6 * len(nos),) * 2), np.zeros(6 * len(nos)), []
    for i in range(n):
        for j in range(n):
            c = cs.Casca((no(i, j), no(i + 1, j), no(i + 1, j + 1), no(i, j + 1)), E, 0.0, H, carga=(0.0, 0.0, -Q),
                         f_torcao=torcao)
            loc = cs._Local(c, nos)
            K[np.ix_(loc.gl, loc.gl)] += loc.t.T @ loc.k @ loc.t
            F[loc.gl] += loc.t.T @ loc.f
            locais.append(loc)
    borda = {no(i, j) for i in range(n + 1) for j in range(n + 1) if i in (0, n) or j in (0, n)}
    fixos = {6 * k + g for k in borda for g in (0, 1, 2)} | {6 * k + 5 for k in range(len(nos))}
    livres = np.array(sorted(set(range(6 * len(nos))) - fixos))
    u = np.zeros(6 * len(nos))
    u[livres] = np.linalg.solve(K[np.ix_(livres, livres)], F[livres])
    meio = n // 2
    return abs(np.mean([locais[i * n + j].esforcos(locais[i * n + j].t @ u[locais[i * n + j].gl])["mx"]
                        for i in (meio - 1, meio) for j in (meio - 1, meio)]))


def _navier(torcao: float, x: float) -> float:
    """D·(w,xxxx + 2·f·w,xxyy + w,yyyy) = q (ν = 0; f = fração da rigidez à torção), w = Σ w_mn·sen(mπx/L)·sen(nπy/L),
    q_mn = 16q/(π²mn), m e n ímpares: m_x(x, x) = Σ q_mn·(L/π)²·m²/(m⁴ + 2·f·m²·n² + n⁴)·sen(mπx/L)·sen(nπx/L)."""
    return sum(16 * Q / (math.pi ** 2 * m * n) * (L / math.pi) ** 2 * m * m / (m ** 4 + 2 * torcao * m * m * n * n + n ** 4)
               * math.sin(m * math.pi * x / L) * math.sin(n * math.pi * x / L)
               for m in range(1, 200, 2) for n in range(1, 200, 2))


@pytest.mark.parametrize(("torcao", "no_centro"), [(1.0, 0.0368), (0.01, 0.0766)])
def test_placa_sem_torcao_pela_serie_de_navier(torcao, no_centro):
    """No centro, com torção, m = 0,0368·q·L² (Timoshenko, ν = 0); sem ela a laje vira duas faixas cruzadas e o momento mais
    que dobra. A malha é conferida nos centros das quatro cascas do meio, a a/2 dos eixos."""
    assert _navier(torcao, L / 2) / (Q * L * L) == pytest.approx(no_centro, abs=2e-4)
    n = 12
    assert _placa_apoiada(n, torcao) == pytest.approx(_navier(torcao, L / 2 - L / n / 2), rel=0.02)


def test_fator_de_torcao_fora_da_faixa():
    nos = [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (1.0, 1.0, 0.0), (0.0, 1.0, 0.0)]
    for f in (0.0, 1.5):
        with pytest.raises(ValueError, match="torção"):
            cs._Local(cs.Casca((0, 1, 2, 3), E, 0.2, H, f_torcao=f), nos)


def test_momento_levado_ao_eixo_a_mao():
    """Três cascas de 0,20 em fila; a da esquerda chega a outra peça. Centros em 0,10, 0,30 e 0,50 com ma = 10, 7 e 4: a
    reta dá 10 + (0,10/0,20)·(10 − 7) = 11,5 no encontro; a ponta livre e o meio não mudam."""
    nos = [(0.2 * i, 0.5 * j, 0.0) for i in range(4) for j in range(2)] + [(0.0, 0.0, 0.5), (0.0, 0.5, 0.5)]
    cascas = [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(3)] + [(0, 1, 9, 8)]
    laje = an.Superficie("LR1", "laje", (1.0, 0, 0), (0, 1.0, 0), (0, 0, 1.0), "", 0.2, [0, 1, 2])
    parede = an.Superficie("PAR.1", "parede", (0, 1.0, 0), (0, 0, 1.0), (1.0, 0, 0), "", 0.2, [3])
    m = an.Malha(nos, cascas, [0, 0, 0, 1], [laje, parede], [], [], [])
    el = np.zeros((4, 8))
    el[:3, 0] = (10.0, 7.0, 4.0)
    novo = dp._no_eixo(el, dp.extrapolacao_ao_eixo(m, laje))
    assert novo[:3, 0] == pytest.approx([11.5, 7.0, 4.0])
    assert el[0, 0] == 10.0


def test_tabela_de_alojamento():
    """h = 12: ø até h/8 = 15 mm e espaçamento até 20 cm; só 7,5, 10, 15 e 20, a partir de ø5 (D-2688)."""
    b = dp.barras_candidatas(0.12, dp.BITOLAS_RESERVATORIO, dp.ESPACAMENTOS_RESERVATORIO)
    assert {round(q.espacamento * 100, 1) for q in b} == {7.5, 10.0, 15.0, 20.0}
    assert {q.diametro for q in b} == {5.0, 6.3, 8.0, 10.0, 12.5}
    areas = [q.area for q in b]
    assert areas == sorted(areas)


@pytest.mark.parametrize(("h", "phi", "camadas"), [(1.99, 20.0, 1), (2.29, 12.5, 3), (2.475, 16.0, 2)])
def test_barras_da_viga_parede_como_as_rodadas(h, phi, camadas):
    """Mínimo de 0,15 %·20·h: 5,97, 6,87 e 7,43 cm². A menor área entre 2 ø20 = 6,28, 6 ø12,5 = 7,36 e 4 ø16 = 8,04 que
    cobre cada um: as mesmas barras das cinco rodadas do programa de referência."""
    nec = 0.0015 * 20 * h * 100
    assert vp.escolher_barras(nec, nec) == (phi, camadas, camadas)
