"""Pontas de viga com engastamento parcial (ENGVIG): FOR*M.GRE do TQS × grelha do Estructo (D-2296 a D-2298, 24/12/2026).

O .GRE grava o fator da ponta i e da ponta j no fim da linha da barra (.9000E+00). Para cada ponta com fator no TQS, procura a
viga do Estructo no mesmo lugar e diz se ela tem `momento_imposto` a menos de 35 cm da ponta; lista as que faltam. As pontas
«sem barra» são de outro nível da planta (o .GRE junta os níveis auxiliares). OBRA-8, Térreo: 48 faltavam em 218; ficaram 5.

    python tools/bench/engaste_vigas_gre.py <pasta TQS> <planta> [fator, padrão 0.9]

Dados das obras ficam fora do repositório."""
from __future__ import annotations

import collections
import glob
import math
import os
import re
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
_NO = re.compile(r"\s*(\d+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)")
_BARRA = re.compile(r"\s*(\d+)\s+(\d+)\s+(\d+)\s+\d+\s+\d+\s+\d+\s+[01]{6}\s.*?[01]{6}((?:\s+\.\d+E[+-]\d\d){6,})")


def pontas_com_fator(linhas: list[str], fator: float) -> list[tuple[int, tuple, tuple]]:
    """[(barra, (x, y) da ponta com o fator, (x, y) da outra ponta)] do .GRE."""
    nos: dict[int, tuple[float, float]] = {}
    for t in linhas[next(i for i, t in enumerate(linhas) if t.startswith("NOS")) + 1:]:
        m = _NO.match(t)
        if not m:
            break
        nos[int(m[1])] = (float(m[2]), float(m[3]))
    saida = set()
    for t in linhas:
        m = _BARRA.match(t)
        if not m or int(m[2]) not in nos or int(m[3]) not in nos:
            continue
        valores = [float(x) for x in m[4].split()]
        for k, ponta, outra in ((2, int(m[2]), int(m[3])), (3, int(m[3]), int(m[2]))):
            if abs(valores[k] - fator) < 1e-6:
                saida.add((int(m[1]), nos[ponta], nos[outra]))
    return sorted(saida)


def main() -> None:
    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])
    from estructo.analitico import grelha
    from estructo.geometria.poligonos import distancia_ponto_segmento
    from tools.bench.diag_grelha_regiao import _projeto
    pasta, planta, fator = sys.argv[1], sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 0.9
    gre = sorted(glob.glob(os.path.join(pasta, planta, "FOR*M.GRE")))[0]
    with open(gre, encoding="latin1") as f:
        pontas = pontas_com_fator(f.read().splitlines(), fator)
    projeto, edificio = _projeto(pasta)
    pav = next(p for p in edificio.pavimentos if p.nome.strip().upper() == planta.strip().upper())
    snap = grelha.carregada(projeto, edificio, pav.id, 1)
    nos, nomes = {n.id: (n.x, n.y) for n in snap.nos}, {v.id: v.nome for v in pav.vigas}
    vigas = [(b.origem[0].elemento_id, nos[b.no_i], nos[b.no_j], b) for b in snap.barras if b.tipo == "grelha_viga"]
    com_fator = collections.defaultdict(list)
    for v, a, c, b in vigas:
        com_fator[v] += [q for q, f in ((a, b.momento_imposto_i), (c, b.momento_imposto_j)) if f]
    conta = collections.Counter()
    for barra, q, outra in pontas:
        d = math.dist(q, outra) or 1.0
        t = min(0.3, d / 2) / d                    # um ponto pouco para dentro da barra, para achar a viga certa
        r = (q[0] + t * (outra[0] - q[0]), q[1] + t * (outra[1] - q[1]))
        dist, v = min((distancia_ponto_segmento(r, a, c), v) for v, a, c, _b in vigas)
        if dist > 0.1:
            conta["sem barra"] += 1
        elif any(math.dist(q, z) < 0.35 for z in com_fator[v]):
            conta["igual"] += 1
        else:
            conta["falta"] += 1
            print(f"falta: barra {barra} do .GRE em ({q[0]:.3f}; {q[1]:.3f}), {nomes[v]}")
    print(f"{planta}: {len(pontas)} pontas com {fator:g} no TQS: " + ", ".join(f"{n} {k}" for k, n in conta.items()))


if __name__ == "__main__":
    main()
