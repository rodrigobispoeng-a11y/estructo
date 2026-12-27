"""Impõe no pórtico do Estructo os deslocamentos que o TQS calculou e mostra em que nó sobra força (VI.11j6).

    python tools/bench/residuo_com_deslocamentos_tqs.py montar <pasta do edifício> <pórtico.pkl> [critério=valor ...]
    python tools/bench/residuo_com_deslocamentos_tqs.py comparar <pasta do edifício> <pórtico.pkl> [mínimo em kN ou kN·m]

`montar` importa o edifício, resolve o pórtico e o guarda. `comparar` põe em cada nó de pilar os seis deslocamentos do FOR0001.RSX (casos VTN de peso
próprio, permanente e variável), resolve o resto e lista o que falta para o equilíbrio. Com a mesma rigidez e a mesma carga sobra zero: o nó com
resíduo aponta a peça que difere, sem o efeito das vizinhas. Achou as D-4080, D-4081 e D-4084. Só lê a pasta do TQS; o pickle fica fora do repositório."""
import os
import pickle
import struct
import sys
from pathlib import Path

import numpy as np
from scipy.sparse.linalg import splu

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools")]

from estructo.analitico.solver import nucleo as nu, snapshot as ss  # noqa: E402
from estructo.tqs import portico_rsx as pr  # noqa: E402

CASOS = ("PP", "Permanente", "Variável")
IGUAL = 0.004                                   # m: nós do mesmo lugar nos dois pórticos


def montar(pasta, saida, criterios):
    sys.setrecursionlimit(100_000)
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])                      # noqa: F841
    import validar_obra as vo
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.modelo import Criterio, Obra, Projeto
    from estructo.tqs import edificio_pasta as ep
    from estructo.tqs.importar_rpus import criterios_sem_hiperestatico
    fck_vigas, fck_pilares = vo._fck_do_tqs(pasta)
    lido = ep.ler_pasta(pasta)
    ed, _avisos = ep.importar(lido, fck_vigas or 25.0, semente_ids=f"VI.10:{Path(pasta).name}", fck_vigas_por_planta=True)
    if fck_pilares:
        ed.fck_pilares = fck_pilares
    lidos = [*ep.criterios_do_tqs(lido, ed), *criterios_sem_hiperestatico(lido, ed)]
    proj = Projeto(obra=Obra("obra"), edificios=[ed], criterios=[c for c in lidos if c.chave not in criterios] + [
        Criterio(k, vo.criterio_tipado(k, v), "edifício", ed.id) for k, v in criterios.items()])
    p = pm.portico_resolvido(proj, ed, "diagnóstico")
    with open(saida, "wb") as f:
        pickle.dump((proj, ed, tuple(p), p.vtn, p.enrijecido), f)


def deslocamentos_do_tqs(pasta):
    """Os nós do .POR e, por nó, a soma dos seis deslocamentos dos três casos verticais."""
    por_txt, rsx, _ = pr.arquivos(pasta)
    dados, por = rsx.read_bytes(), pr.ler_por(por_txt.read_bytes())
    cab = struct.unpack_from("<15i", dados, 0)
    bloco = sum(cab[11:14])
    casos = [i for i, t in enumerate(por.titulos, 1) if t.endswith("VTN") and not t.startswith("Todas")][:3] or [2, 3, 4]
    return por.nos, {n: sum(np.array(struct.unpack_from("<6d", dados, 60 + (c - 1) * bloco + k * cab[7])) for c in casos)
                     for k, n in enumerate(por.nos)}


def comparar(pasta, pkl, minimo):
    nos_tqs, desl = deslocamentos_do_tqs(pasta)
    with open(pkl, "rb") as f:
        _proj, ed, p, vtn, _ = pickle.load(f)
    snap = (vtn or p[:2])[0]
    nomes = {e.id: e.nome for e in (*ed.pilares, *(v for q in ed.pavimentos for v in (*q.vigas, *q.lajes)))}
    dz = max(c[2] for c in nos_tqs.values()) - max(n.z for n in snap.nos)
    montados = [ss._montar(snap, c, ss.m6118.AGREGADO_PADRAO) for c in CASOS]
    pb = montados[0].problema
    n, _dd, _cc, cargas, mola, ac, k_global = nu._rigidez(pb)
    nu._somar_cargas_nodais(pb, cargas)
    for m in montados[1:]:
        f_caso = nu._rigidez(m.problema)[3]
        nu._somar_cargas_nodais(m.problema, f_caso)
        cargas = cargas + f_caso
    _pre, _ina, t, ind, k, livre = nu._reducao(pb, n, k_global, cargas, mola, ac)
    f, pos = t.T @ cargas, {g: i for i, g in enumerate(ind)}
    pecas = {}
    for b in snap.barras:
        if b.tipo == "portico":
            for q in (b.no_i, b.no_j):
                pecas.setdefault(q, set()).add((b.origem[0].motivo, nomes.get(b.origem[0].elemento_id, "?")))
    alvos, u, preso = [], np.zeros(len(ind)), np.zeros(len(ind), bool)
    for i, q in enumerate(montados[0].nos):
        papel = pecas.get(q.id, set())
        if "lance_pilar" not in {motivo for motivo, _ in papel}:
            continue
        folga = lambda c: max(abs(c[0] - q.x), abs(c[1] - q.y), abs(c[2] - dz - q.z))      # noqa: E731
        par = min(nos_tqs, key=lambda c: folga(nos_tqs[c]))
        gl = [6 * i + j for j in range(6)]
        if folga(nos_tqs[par]) > IGUAL or not all(g in pos and livre[pos[g]] for g in gl):
            continue
        for g, valor in zip(gl, desl[par]):
            preso[pos[g]], u[pos[g]] = True, valor
        alvos.append((q, par, ", ".join(sorted({nome for _, nome in papel})), [pos[g] for g in gl]))
    solto = livre & ~preso
    a = k[solto]
    u[solto] = splu(a[:, solto].tocsc()).solve(f[solto] - a @ u)
    r = k @ u - f
    print(f"{len(alvos)} nós de pilar com os deslocamentos do TQS; resíduo Fx Fy Fz Mx My Mz (kN, kN·m)")
    for q, par, nomes_q, gl in sorted(alvos, key=lambda e: (e[0].z, -np.abs(r[e[3]]).max())):
        if np.abs(r[gl]).max() >= minimo:
            print(f"z {q.z:7.2f}  ({q.x:.3f}; {q.y:.3f})  nó {par} do TQS  {nomes_q}:", *(f"{v:.1f}" for v in r[gl]))


if __name__ == "__main__":
    modo, pasta_, pkl_, *resto = sys.argv[1:]
    if modo == "montar":
        montar(pasta_, pkl_, {k: float(v) for k, v in (a.split("=") for a in resto)})
    else:
        comparar(pasta_, pkl_, float(resto[0]) if resto else 2.0)
