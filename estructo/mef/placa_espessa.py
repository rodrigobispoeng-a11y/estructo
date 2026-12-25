"""MF.10: a placa espessa da calculadora, em lote. Sem Qt; numpy.

É o «Shell-Thick» do SAP2000: rigidez, momentos e cortantes de um elemento conferem com os do SAP2000 v24 até a 11ª casa, em
quadrado, retângulo, losango e quadrilátero qualquer, com ν de 0 a 0,3 e t de 2 cm a 2 m (`tests/dados/sap2000_placa_espessa.npz`,
tirado pela API com `tools/bench/sap2000_elemento.py --espessa`).

Partida: o quadrilátero DSE de Wilson (*Three-Dimensional Static and Dynamic Analysis of Structures*, 3ª ed., cap. 8). Rotações
bilineares dos cantos mais incrementos quadráticos no meio dos lados, com a curvatura média deles retirada (ensaio da malha), 8
pontos de integração e a distorção constante em cada lado, γL = wj − wi + L/2·t·(βi + βj) + 2/3·L·t·Δβ. O que muda no SAP2000,
que a documentação não descreve e foi identificado na matriz do elemento (D-2651):

- cada lado tem os dois incrementos, normal e tangencial, e há uma bolha (1 − ξ²)·(1 − η²): 10 incógnitas internas, condensadas;
- o giro do campo de rotações, βy,1 − βx,2, tem rigidez de 1000 vezes a soma da diagonal da matriz de flexão. O valor exato é
  zero na placa fina e pequeno na espessa;
- a média das quatro distorções γL, que é a circulação das rotações no contorno, sai de cada lado: não vira cortante;
- os momentos são os dos quatro pontos de integração dos cantos, levados aos nós; o cortante é a média deles, um só no elemento.

Deslocamentos por nó: w, θ1, θ2; u = z·βx e v = z·βy, com βx = θ2 e βy = −θ1.
"""
from __future__ import annotations

import numpy as np

from estructo.analitico.solver.casca import CANTOS, GAUSS, KAPPA

GIRO = 1000.0                                       # × a soma da diagonal da matriz de flexão
_S = np.array(CANTOS, float)
_C, _M = np.sqrt(7 / 9), np.sqrt(7 / 15)
PONTOS = [(_C * a, _C * b, 9 / 49) for a, b in CANTOS] + [(_M, 0.0, 40 / 49), (-_M, 0.0, 40 / 49),
                                                          (0.0, _M, 40 / 49), (0.0, -_M, 40 / 49)]
# dos quatro pontos dos cantos aos de Gauss 2 × 2, pelo campo bilinear que passa neles
_AOS_GAUSS = np.array([[(1 + x * a / _C) * (1 + y * b / _C) / 4 for a, b in CANTOS] for x, y in GAUSS])


def _cantos(x: float, y: float) -> np.ndarray:
    a, b = _S.T
    return np.array([a * (1 + y * b) / 4, b * (1 + x * a) / 4])


def _internas(x: float, y: float) -> np.ndarray:
    """(2, 5): ∂/∂ξ e ∂/∂η das funções quadráticas dos lados 12, 23, 34 e 41 e da bolha."""
    p, q = 1 - x * x, 1 - y * y
    return np.array([[-x * (1 - y), q / 2, -x * (1 + y), -q / 2, -2 * x * q],
                     [-p / 2, -y * (1 + x), p / 2, -y * (1 - x), -2 * y * p]])


def _deformacoes(d: np.ndarray) -> np.ndarray:
    """(m, 4, 2n): βx,1, βy,2, βx,2 + βy,1 e o giro βy,1 − βx,2, pelos pares (βx, βy)."""
    b = np.zeros((len(d), 4, 2 * d.shape[2]))
    b[:, 0, 0::2], b[:, 1, 1::2] = d[:, 0], d[:, 1]
    b[:, 2, 0::2], b[:, 2, 1::2] = d[:, 1], d[:, 0]
    b[:, 3, 0::2], b[:, 3, 1::2] = -d[:, 1], d[:, 0]
    return b


def elementos(xy: np.ndarray, e: np.ndarray, nu: np.ndarray, t: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Rigidez (m, 12, 12), momentos nos pontos de Gauss 2 × 2 (m, 4, 3, 12) e cortantes (m, 2, 12), pelos deslocamentos dos
    nós. Momento positivo traciona a face −3."""
    m = len(t)
    c = np.zeros((m, 4, 4))
    c[:, 0, 0] = c[:, 1, 1] = 1.0
    c[:, 0, 1] = c[:, 1, 0] = nu
    c[:, 2, 2] = (1 - nu) / 2
    c[:, 3, 3] = GIRO * (2 + (1 - nu) / 2)
    c *= (e * t ** 3 / (12 * (1 - nu ** 2)))[:, None, None]
    gt = KAPPA * e / (2 * (1 + nu)) * t
    dos_nos = np.zeros((8, 12))
    for n in range(4):
        dos_nos[2 * n, 3 * n + 2], dos_nos[2 * n + 1, 3 * n + 1] = 1.0, -1.0

    lado = np.zeros((m, 4, 22))                     # γL de cada lado, no sentido 1-2-3-4
    for i in range(4):
        j = (i + 1) % 4
        d = xy[:, j] - xy[:, i]
        lado[:, i, :12] = d @ (dos_nos[2 * i:2 * i + 2] + dos_nos[2 * j:2 * j + 2]) / 2
        lado[:, i, 3 * j] += 1.0
        lado[:, i, 3 * i] -= 1.0
        lado[:, i, 12 + 2 * i:14 + 2 * i] = 2 / 3 * d
    lado -= lado.mean(axis=1, keepdims=True)

    flexao, corte, peso = [], [], []
    for x, y, w in PONTOS:
        dn = _cantos(x, y)
        jac = np.einsum("ij,mjk->mik", dn, xy)
        inv = np.linalg.inv(jac)
        flexao.append(np.concatenate([_deformacoes(inv @ dn) @ dos_nos, _deformacoes(inv @ _internas(x, y))], axis=2))
        corte.append(inv @ np.stack([(1 - y) / 4 * lado[:, 0] - (1 + y) / 4 * lado[:, 2],
                                     (1 + x) / 4 * lado[:, 1] - (1 - x) / 4 * lado[:, 3]], axis=1))
        peso.append(w * np.linalg.det(jac))
    b, bs, peso = np.stack(flexao, axis=1), np.stack(corte, axis=1), np.stack(peso, axis=1)
    b[:, :, :3, 12:] -= np.einsum("mp,mpij->mij", peso / peso.sum(axis=1)[:, None], b[:, :, :3, 12:])[:, None]
    k = np.einsum("mp,mpia,mij,mpjb->mab", peso, b, c, b, optimize=True)
    k += np.einsum("mp,m,mpia,mpib->mab", peso, gt, bs, bs, optimize=True)
    internas = -np.linalg.solve(k[:, 12:, 12:], k[:, 12:, :12])
    rigidez = k[:, :12, :12] + k[:, :12, 12:] @ internas
    tudo = np.concatenate([np.broadcast_to(np.eye(12), (m, 12, 12)), internas], axis=1)
    momentos = -np.einsum("mij,mpja,mab->mpib", c[:, :3, :3], b[:, :4, :3], tudo, optimize=True)
    cortantes = gt[:, None, None] * bs[:, :4].mean(axis=1) @ tudo
    return rigidez, np.einsum("gp,mpib->mgib", _AOS_GAUSS, momentos), cortantes
