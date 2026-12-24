"""MF.9d: modos de vibração do modelo da calculadora de elementos finitos. Sem Qt.

K·φ = ω²·M·φ com a rigidez da análise estática e a massa das cargas verticais dos casos escolhidos (`Modelo.massa`; sem escolha,
os permanentes inteiros), dividida por g. A massa é concentrada nos nós, só nas translações, como a do SAP2000; a de uma
barra vai metade para cada ponta dos seus trechos, então `Malha.divisoes_barra` a distribui. O P-Δ não entra.

Massa modal participante na direção d: (φᵀ·M·e_d)²/(φᵀ·M·φ), sobre a massa que pode se mover naquela direção (Chopra, *Dynamics of
Structures*, 4.ª ed., 13.2; Clough e Penzien, 2.ª ed., 12-4).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import scipy.linalg as sla
import scipy.sparse as sp
import scipy.sparse.linalg as spl

from estructo.analitico.solver import nucleo as nu
from estructo.mef import analise as an
from estructo.mef import malha as mm
from estructo.mef.modelo import PERMANENTE, Modelo, ModeloInvalido

G = nu.G_PADRAO
DENSO_ATE = 600                 # GL com massa: até aqui, a flexibilidade deles inteira


@dataclass
class ResultadoModal(an.Resultado):
    """Um «caso» por modo, com a forma normalizada pelo maior deslocamento (1 m) e os esforços que ela causa."""
    frequencias: np.ndarray = field(default_factory=lambda: np.zeros(0))          # Hz, crescente
    participacao: np.ndarray = field(default_factory=lambda: np.zeros((0, 3)))    # (modos, X Y Z), 0 a 1
    massa: np.ndarray = field(default_factory=lambda: np.zeros(3))                # t que pode se mover em X, Y e Z

    def nomes(self) -> list[str]:
        return list(self.casos)

    def fatores(self, nome: str) -> np.ndarray:
        if nome not in self.casos:
            raise ModeloInvalido(f"não há o modo «{nome}»")
        return np.array([float(c == nome) for c in self.casos])


def fatores_de_massa(m: Modelo) -> dict[str, float]:
    return dict(m.massa) if m.massa else {c.nome: 1.0 for c in m.casos if c.tipo == PERMANENTE}


def massas_nodais(m: Modelo, g: mm.MalhaGerada) -> np.ndarray:
    """t em cada nó, das cargas verticais para baixo dos casos de `Modelo.massa`."""
    fat = fatores_de_massa(m)
    casos = [c.nome for c in m.casos]
    fora = [k for k in fat if k not in casos]
    if fora:
        raise ModeloInvalido(f"a massa pede o caso «{fora[0]}», que não existe")
    F = np.zeros((6 * len(g.nos), len(casos)))
    lote, _eixos, gama, _grupo = an._lote(m, g)
    pontas = np.array([(t.i, t.j) for t in g.trechos], int).reshape(-1, 2)
    q, dq = an._cargas(m, g, {c: k for k, c in enumerate(casos)}, F, lote, gama, None, pontas)
    f = np.array([fat.get(c, 0.0) for c in casos])
    peso = -(F.reshape(-1, 6, len(casos))[:, 2] @ f)
    if len(pontas):
        L = np.linalg.norm(g.nos[pontas[:, 1]] - g.nos[pontas[:, 0]], axis=1)
        qa, d = -(q[:, 2] @ f), -(dq[:, 2] @ f)
        np.add.at(peso, pontas[:, 0], L * (qa / 2 + d / 6))
        np.add.at(peso, pontas[:, 1], L * (qa / 2 + d / 3))
    if peso.min(initial=0.0) < -1e-6 * max(np.abs(peso).max(initial=0.0), 1e-12):
        raise ModeloInvalido("as cargas escolhidas para a massa puxam algum ponto para cima; tire esse caso da massa")
    if not peso.max(initial=0.0) > 0:
        raise ModeloInvalido("não há carga vertical nos casos escolhidos para a massa")
    return np.maximum(peso, 0.0) / G


def _substituir(kl):
    """x = K⁻¹·b, com a fatoração do solver."""
    fator = nu._fatorar(kl, "auto", False)
    if fator[0] == "superlu":
        return fator[1].solve
    _tipo, cho, perm = fator
    volta = np.argsort(perm)
    return lambda b: sla.cho_solve_banded((cho, False), b[perm], check_finite=False)[volta]


def calcular(m: Modelo, n_modos: int = 12, malha: mm.MalhaGerada | None = None) -> ResultadoModal:
    """Os `n_modos` modos de menor frequência (menos, se não houver tantos GL com massa)."""
    if n_modos < 1:
        raise ModeloInvalido("peça ao menos um modo")
    s = an.montar(m, malha)
    g, il, n = s.g, s.il, len(s.g.nos)
    mt = np.zeros((n, 6))
    mt[:, :3] = massas_nodais(m, g)[:, None]
    mt = np.where(s.ativo, mt.ravel(), 0.0)
    ml = mt[il]
    com = np.flatnonzero(ml > 1e-9 * ml.max(initial=0.0))
    if not len(com):
        raise ModeloInvalido("toda a massa está em pontos presos")
    try:
        inv = _substituir(s.kl)
    except nu.Mecanismo as erro:
        raise ModeloInvalido(an._mecanismo(erro, s.kl, il, g)) from erro
    k = min(n_modos, len(com))
    if len(com) <= max(DENSO_ATE, k + 2):
        # μ·x = M^½·K⁻¹·M^½·x nos GL com massa (μ = 1/ω²)
        E = np.zeros((len(il), len(com)))
        raiz = np.sqrt(ml[com])
        E[com, np.arange(len(com))] = raiz
        flex = inv(E)
        A = raiz[:, None] * flex[com]
        mu, x = sla.eigh((A + A.T) / 2, subset_by_index=(len(com) - k, len(com) - 1))
        w2, phi = 1 / mu[::-1], (flex @ x[:, ::-1])
    else:
        M = sp.diags(ml).tocsr()
        w2, phi = spl.eigsh(s.kl, k=k, M=M, sigma=0.0, which="LM", v0=np.ones(len(il)),
                            OPinv=spl.LinearOperator(s.kl.shape, matvec=inv, matmat=inv, dtype=float))
        ordem = np.argsort(w2)
        w2, phi = w2[ordem], phi[:, ordem]
    mm_ = np.einsum("ik,i,ik->k", phi, ml, phi)                             # massa generalizada
    eixo = il % 6
    total = np.array([ml[eixo == d].sum() for d in range(3)])
    gama = np.array([(ml[eixo == d, None] * phi[eixo == d]).sum(axis=0) for d in range(3)]).T
    with np.errstate(divide="ignore", invalid="ignore"):
        part = np.where(total > 0, gama ** 2 / mm_[:, None] / total, 0.0)
    u = np.zeros((6 * n, k))
    u[il] = phi
    t = u.reshape(n, 6, k)[:, :3]
    maior = np.abs(t).reshape(-1, k).argmax(axis=0)
    u /= t.reshape(-1, k)[maior, np.arange(k)]
    zero = np.zeros((len(g.trechos), 3, k))
    return ResultadoModal(m, g, [f"Modo {i + 1}" for i in range(k)], u.reshape(n, 6, k), np.zeros((n, 6, k)), np.zeros(0, int),
                          **an._esforcos_areas(m, g, s.lote, s.eixos, u, s.grupo),
                          trecho_f=an._forcas_trechos(s.barras, s.pontas, zero, zero, u), trecho_q=zero, trecho_dq=zero,
                          eixos_barra=s.barras.r if s.barras is not None else np.zeros((0, 3, 3)), equilibrio=np.zeros((6, k)),
                          carga_total=np.zeros((6, k)), avisos=list(g.avisos), frequencias=np.sqrt(np.maximum(w2, 0.0)) / (2 * math.pi),
                          participacao=part, massa=total)
