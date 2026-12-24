"""VI.11e6 (D-2736): detalhes de punção do modelo EST-OP-LAJES-PUN com a borda na face (antes) e com o contorno aberto (depois), um PNG por pilar.

Uso: python tools/bench/capturar_puncao_bordo.py <saída> [piso] [pilar ...]"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def main(argv=None) -> int:
    args = list(argv or sys.argv[1:])
    saida, piso, pilares = Path(args[0]), args[1] if len(args) > 1 else "Piso 1", args[2:]
    saida.mkdir(parents=True, exist_ok=True)
    from estructo.aplicacoes import puncao_desenho as pd
    from estructo.modelo import Criterio
    from estructo.puncao import do_modelo as dm
    from tools.bench.capturar_ct4 import desenhar
    from tools.obra_padrao_puncao_tqs import projeto_puncao
    for nome, aberto in (("antes", False), ("depois", True)):
        proj = projeto_puncao()
        ed = proj.edificios[0]
        proj.criterios.append(Criterio("puncao_laje_contorno_aberto", aberto, "edifício", ed.id))
        pav = next(p for p in ed.pavimentos if p.nome == piso)
        for p in dm.processar_pavimento(proj, ed, pav.id)[0]:
            if p.detalhamento is not None and (not pilares or p.nome in pilares):
                desenhar(pd.documento(p, 15), saida / f"{p.nome}-{nome}.png")
                print(p.nome, nome, f"C' {p.resultado.c1.tau_sd:.2f}", "colisões:", pd.colisoes(p, 15))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
