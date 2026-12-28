"""MET.15: flambagem elástica das chapas a partir do estado da análise plástica. Sem Qt; numpy e scipy.

(K + α·KG)·φ = 0, com K a rigidez elástica das chapas e dos ligadores que trabalham no fim da análise (contato aberto não segura, haste comprimida
também não) e KG a das forças de membrana desse estado, por ∫ ∇Nᵀ·n·∇N (Przemieniecki, 1968, cap. 15; Cook et al., *Concepts and Applications of
Finite Element Analysis*, 4.ª ed., cap. 18). α é quantas vezes a carga aplicada cabe antes de as chapas flambarem, com o aço elástico.
"""
from __future__ import annotations

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import ArpackNoConvergence, LinearOperator, eigsh, splu

from estructo.mef import analise as an


def fatores(s: an.Montagem, casca, lotes, presos: np.ndarray, quantos: int = 5) -> list[tuple[float, np.ndarray]]:
    """Os menores fatores α > 0 e a forma (nós, 6) de cada um, com o maior deslocamento igual a 1. `presos`: nós que não se movem na flambagem."""
    n = len(s.ativo)
    K = s.K
    for lote in lotes:
        K = K + an._espalhar(lote.gl, lote.rigidez_do_estado() - lote.rigidez_inicial, n)
    membrana = np.zeros((len(s.g.quads), 4, 3))
    membrana[casca.quais] = np.einsum("ml,mgli->mgi", casca.p, casca.tensao)
    KG = an._geometrica_das_areas(s.lote, s.g.quads, membrana, n)
    fixo = np.zeros(n, bool)
    fixo[(6 * np.asarray(presos, int)[:, None] + np.arange(6)).ravel()] = True
    il = s.il[~fixo[s.il]]
    K = (K + sp.diags(np.where(s.ativo, s.mola, 0.0))).tocsr()[il][:, il]
    G = -KG.tocsr()[il][:, il]
    K, G = ((x + x.T) / 2 for x in (K, G))
    K = K + sp.diags(1e-9 * K.diagonal())                                    # giro no plano de nó sem outra chapa
    try:
        lu = splu(K.tocsc(), permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=0.0, options={"SymmetricMode": True})
        w, v = eigsh(G, k=min(quantos, len(il) - 1), M=K, Minv=LinearOperator(K.shape, lu.solve), which="LA", tol=1e-5, v0=np.ones(len(il)),
                     maxiter=200)                                        # peça só puxada não flamba, e a busca não converge
    except ArpackNoConvergence as erro:
        w, v = erro.eigenvalues, erro.eigenvectors
    except RuntimeError:                                                     # sem os contatos, alguma peça fica solta: não há fator a dar
        return []
    r = []
    for j in np.argsort(-w):
        if w[j] > 1e-9:
            u = np.zeros(n)
            u[il] = v[:, j]
            u = u.reshape(-1, 6)
            r.append((1 / float(w[j]), u / np.linalg.norm(u[:, :3], axis=1).max()))
    return r
