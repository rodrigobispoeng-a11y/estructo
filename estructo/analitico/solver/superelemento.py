"""VI.1 (ADR-0016): superelemento por condensação estática dos nós internos (Modelo VI: laje dentro do pórtico).

O sub-problema (a grelha reduzida da laje de uma planta, com as barras, molas, apoios e ligações dela) é montado pelo
mesmo `nucleo._montar`. Os GL independentes livres se dividem em ligação (b: os 6 GL de cada nó de ligação) e internos
(i). Com K·u = F particionada (Guyan, «Reduction of stiffness and mass matrices», AIAA J. 3(2), 1965; Soriano,
*Análise de Estruturas: Formulação Matricial*, cap. 5, subestruturação; Przemieniecki, 1968, cap. 9):

    K_c = K_bb − K_bi·K_ii⁻¹·K_ib          F_c = F_b − K_bi·K_ii⁻¹·F_i
    u_i = K_ii⁻¹·(F_i − K_ib·u_b)          (recuperação dos internos)

Sem massa, a condensação é exata: o pórtico com o superelemento dá os mesmos deslocamentos e esforços do modelo
completo. Unidades do ADR-0001 (kN, m, rad).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import scipy.sparse.linalg as spl

from estructo.analitico.solver import nucleo
from estructo.analitico.solver.nucleo import Problema


@dataclass
class Montado:
    """O superelemento no problema global: `nos` = índices globais dos nós de ligação, na ordem da condensação."""
    nos: tuple[int, ...]
    k: np.ndarray          # 6m × 6m
    f: np.ndarray          # 6m


@dataclass
class Superelemento:
    ligacao: tuple[int, ...]           # nós de ligação (índices do sub-problema)
    k: np.ndarray                      # rigidez condensada, 6 GL por nó de ligação (GL inativo: linha e coluna nulas)
    f: np.ndarray                      # cargas condensadas
    _rec: dict = field(default_factory=dict, repr=False)

    def no_global(self, nos_globais) -> Montado:
        nos_globais = tuple(int(n) for n in nos_globais)
        if len(nos_globais) != len(self.ligacao):
            raise ValueError("um nó global para cada nó de ligação do superelemento")
        return Montado(nos_globais, self.k, self.f)


def condensar(sub: Problema, ligacao) -> Superelemento:
    """Condensa `sub` nos nós de `ligacao`. Nó de ligação não pode ser escravo de ligação rígida nem ter GL preso."""
    ligacao = tuple(int(n) for n in ligacao)
    if len(set(ligacao)) != len(ligacao):
        raise ValueError("nó de ligação repetido")
    n, _dados, _cascas, _F, _mola, _acop, preso, inativo, T, ind, Kr, Fr, livre = nucleo._montar(sub)
    pos = {int(g): k for k, g in enumerate(ind)}
    gl_b = [6 * no + k for no in ligacao for k in range(6)]
    if any(g not in pos for g in gl_b):
        raise ValueError("nó de ligação escravo de uma ligação rígida dentro do superelemento")
    if any(preso[g] and not inativo[g] for g in gl_b):
        raise ValueError("GL preso num nó de ligação do superelemento (o apoio fica no problema global)")
    ativo_b = np.array([not inativo[g] for g in gl_b])
    rb = np.array([pos[g] for g in gl_b])[ativo_b]
    eh_b = np.zeros(len(ind), dtype=bool)
    eh_b[rb] = True
    ri = np.flatnonzero(livre & ~eh_b)
    Kr = Kr.tocsr()
    Kbb = Kr[rb][:, rb].toarray()
    Kbi = Kr[rb][:, ri]
    Kib = Kr[ri][:, rb].toarray()
    Fb, Fi = Fr[rb], Fr[ri]
    if len(ri):
        try:
            lu = spl.splu(Kr[ri][:, ri].tocsc())
        except RuntimeError as erro:          # matriz singular: parte interna sem apoio pelos nós de ligação
            raise nucleo.Mecanismo("superelemento com parte interna sem rigidez") from erro
        x = lu.solve(np.column_stack([Kib, Fi]))
        if not np.all(np.isfinite(x)):
            raise nucleo.Mecanismo("superelemento com parte interna sem rigidez")
        kc = Kbb - Kbi @ x[:, :-1]
        fc = Fb - Kbi @ x[:, -1]
    else:
        lu = None
        kc, fc = Kbb, Fb
    m = 6 * len(ligacao)
    k = np.zeros((m, m))
    f = np.zeros(m)
    a = np.flatnonzero(ativo_b)
    k[np.ix_(a, a)] = 0.5 * (kc + kc.T)       # simetria exata (arredondamento da LU)
    f[a] = fc
    rec = {"n": n, "T": T, "ind": ind, "rb": rb, "ri": ri, "lu": lu, "Kib": Kib, "Fi": Fi, "ativo_b": ativo_b}
    return Superelemento(ligacao, k, f, rec)


def recuperar(se: Superelemento, u_ligacao) -> dict[int, tuple[float, ...]]:
    """Deslocamentos (6 GL globais) dos nós que não são de ligação, a partir dos 6 GL de cada nó de ligação."""
    r = se._rec
    ub = np.asarray(u_ligacao, float).ravel()
    if ub.size != 6 * len(se.ligacao):
        raise ValueError("6 GL por nó de ligação")
    ur = np.zeros(len(r["ind"]))
    ur[r["rb"]] = ub[r["ativo_b"]]
    if r["lu"] is not None:
        ur[r["ri"]] = r["lu"].solve(r["Fi"] - r["Kib"] @ ur[r["rb"]])
    u = r["T"] @ ur
    lig = set(se.ligacao)
    return {k: tuple(u[6 * k:6 * k + 6]) for k in range(r["n"]) if k not in lig}
