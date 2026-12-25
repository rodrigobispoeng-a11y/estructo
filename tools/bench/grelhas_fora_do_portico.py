"""Grelhas que ficam fora do pórtico (S3-GRELHA-FORA) e onde está o mecanismo (D-2296 e D-2297, OBRA-8, 24/12/2026).

Para cada planta da pasta do TQS: os erros de montagem da grelha e, se ela não resolve, os nós que mais giram ou descem no
modo de rigidez quase nula (autovetores da matriz de rigidez reduzida), com o elemento e as barras de cada um. Uma planta
fora do pórtico leva junto a carga dela: comece por aqui quando o ΣFZ do placar ficar abaixo do TQS.

    python tools/bench/grelhas_fora_do_portico.py <pasta TQS> [planta]

Dados das obras ficam fora do repositório."""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def modos_soltos(snap, quantos: int = 6, limite: float = 1e-8) -> list[tuple[float, list]]:
    """[(autovalor relativo, [(nó, deslocamentos relativos ao maior)])] dos modos de rigidez quase nula da grelha."""
    import numpy as np
    import scipy.sparse as sp
    import scipy.sparse.linalg as spl

    from estructo.analitico.solver import nucleo as nu
    from estructo.analitico.solver import snapshot as ss
    guardado: dict = {}
    montar, fatorar = nu._montar, nu._fatorar

    def _montar(*a, **k):
        guardado["montado"] = montar(*a, **k)
        return guardado["montado"]

    def _fatorar(rigidez, *a):
        guardado["rigidez"] = rigidez
        return fatorar(rigidez, *a)
    nu._montar, nu._fatorar = _montar, _fatorar
    try:
        ss.resolver_snapshot(snap, snap.casos[0].id)
        return []
    except Exception as erro:                 # Mecanismo ou Bloqueado: o modo sai da matriz guardada
        if "rigidez" not in guardado:
            raise erro
    finally:
        nu._montar, nu._fatorar = montar, fatorar
    transformacao, reduzida, livre = guardado["montado"][8], guardado["montado"][10], guardado["montado"][12]
    k = guardado["rigidez"].tocsc()
    d = k.diagonal()
    s = sp.diags(1 / np.sqrt(d))
    lu = spl.splu((s @ k @ s + 1e-11 * sp.identity(len(d))).tocsc(), permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=0.0,
                  options={"SymmetricMode": True})
    x = np.random.default_rng(0).standard_normal((len(d), quantos))
    for _ in range(6):
        x = np.linalg.qr(lu.solve(x))[0]
    w, v = np.linalg.eigh(x.T @ (s @ k @ s @ x))
    nos, saida = ss._nos_em_ordem(snap), []
    for j in np.flatnonzero(w < limite):
        cheio = np.zeros(reduzida.shape[0])
        cheio[np.flatnonzero(livre)] = (x @ v[:, j]) / np.sqrt(d)
        u = np.abs(np.asarray(transformacao @ cheio).ravel()[: 6 * len(nos)]).reshape(-1, 6)
        maiores = np.argsort(-u.max(1))[:12]
        saida.append((float(w[j]), [(nos[i], u[i] / u.max()) for i in maiores]))
    return saida


def main() -> None:
    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])
    from estructo.analitico import grelha
    from tools.bench.diag_grelha_regiao import _projeto
    projeto, edificio = _projeto(sys.argv[1])
    nomes = {p.id: p.nome for p in edificio.pilares}
    for pav in edificio.pavimentos:
        nomes.update({x.id: x.nome for x in (*pav.vigas, *pav.lajes)})
    for pav in edificio.pavimentos:
        if len(sys.argv) > 2 and sys.argv[2].upper() not in pav.nome.upper():
            continue
        snap = grelha.carregada(projeto, edificio, pav.id, 1)
        erros = [d.mensagem for d in snap.diagnosticos if d.gravidade == "erro"]
        if erros or not snap.barras:
            print(f"{pav.nome}: {'não monta: ' + '; '.join(erros) if erros else 'sem barras'}")
            continue
        modos = modos_soltos(snap)
        print(f"{pav.nome}: {'mecanismo' if modos else 'resolve'}")
        for w, nos in modos:
            print(f"  modo com autovalor {w:.1e}")
            for no, u in nos:
                donos = sorted({nomes.get(o.elemento_id, o.elemento_id[:8]) for o in no.origem})
                print(f"    ({no.x:.3f}; {no.y:.3f}) {', '.join(donos)}  " + " ".join(f"{x:.2f}" for x in u))


if __name__ == "__main__":
    main()
