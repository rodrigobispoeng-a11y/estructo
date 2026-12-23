"""P·e das RPUs nas barras de 1 cm da face do pilar: o «ENGAST» do TQS contra a regra da D-2596 (VI.11b2c9, 23/12/2026).

Em cada grelha com o hiperestático (FOR*M.GRE e .RSX, só leitura), conta as barras de até 1 cm que tocam uma barra com P·e do
mesmo sentido: as paralelas a X com x_f − x_i ≤ 0,01 em dupla precisão deviam ter zero e as outras o P·e; as paralelas a Y
sempre o P·e. Imprime a contagem por planta e até três exemplos que fogem da regra em X.

    python tools/bench/pe_barra_1cm_tqs.py <pasta do edifício TQS> [outra pasta…]

Dados das obras ficam fora do repositório."""
from __future__ import annotations

import collections
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

MINIMO = 0.02            # tf·m: abaixo disso a barra vizinha não conta como carregada
LIMITE = 0.0101          # m: o mesmo de `hiperestatico._sem_pe_como_tqs`


def conferir(gre: Path) -> tuple[dict, list]:
    from estructo.tqs import rsx_grelha as rg
    from tools.bench.engast_grelha_tqs import engastes
    momentos = engastes(str(gre))
    topo = rg.ler_grelha_tqs(str(gre.with_suffix(".RSX")), str(gre)).topologia

    def sentido(b):
        p, q = topo.nos[b.no_i], topo.nos[b.no_f]
        dx, dy = abs(p[0] - q[0]), abs(p[1] - q[1])
        return "x" if dy < 1e-6 < dx else "y" if dx < 1e-6 < dy else None

    carregados = collections.defaultdict(set)
    for b in topo.barras.values():
        if sentido(b) and max(map(abs, momentos.get(b.id, (0.0, 0.0)))) > MINIMO:
            carregados[b.no_i].add(sentido(b))
            carregados[b.no_f].add(sentido(b))
    conta, fogem = collections.Counter(), []
    for b in topo.barras.values():
        s = sentido(b)
        if s is None or b.secao in (1, 2) or s not in carregados[b.no_i] | carregados[b.no_f]:      # 1 e 2: RIGID
            continue
        p, q = topo.nos[b.no_i], topo.nos[b.no_f]
        k = 0 if s == "x" else 1
        if abs(q[k] - p[k]) > LIMITE:
            continue
        zero = max(map(abs, momentos.get(b.id, (0.0, 0.0)))) < 1e-6
        previsto = s == "x" and abs(round(q[k], 4) - round(p[k], 4)) <= 0.01
        conta[(s, "zero" if zero else "P·e", "como a regra" if zero == previsto else "FOGE")] += 1
        if zero != previsto and len(fogem) < 3:
            fogem.append((p[:2], q[:2], momentos.get(b.id)))
    return dict(conta), fogem


def main(argv: list[str]) -> None:
    for pasta in argv:
        for gre in sorted(Path(pasta).glob("*/FOR*M.GRE")):
            if b"\nENGAST" in gre.read_bytes():
                conta, fogem = conferir(gre)
                print(gre.parent.name, conta, *fogem)


if __name__ == "__main__":
    main(sys.argv[1:])
