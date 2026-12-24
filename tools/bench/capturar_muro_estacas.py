"""AUD (24/12/2026): detalhe do muro sobre estacas (T1 do `test_muro_p6c8a`, trecho de 5,90 m, estacas a cada 2,00 m) em PNG.

Uso: python tools/bench/capturar_muro_estacas.py <saída.png> [comprimento do trecho] [altura da base]
O «antes» sai com o mesmo roteiro num worktree da revisão anterior."""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def main(argv=None) -> int:
    args = list(argv or sys.argv[1:])
    L = float(args[1]) if len(args) > 1 else 5.9
    hb = float(args[2]) if len(args) > 2 else 0.4
    from estructo.aplicacoes import do_modelo as dmo
    from estructo.aplicacoes import muro as am
    from estructo.aplicacoes import muro_desenho as md
    from estructo.fundacoes.muros import central as mc
    from estructo.modelo import muros as mu
    from tests.test_muro_p6c8a import _caso
    from tools.bench.capturar_ct4 import desenhar
    ed, m = _caso(estacas=mu.EstacasMuro(compressao=300.0, horizontal=60.0), altura_base=hb)
    (x0, y0), m.pontos = m.pontos[0], m.pontos[:1]
    m.pontos.append((x0 + L, y0))
    dados = dmo.dados_do_muro(m, mc.calcular_muro(None, ed, m))
    det = am.detalhar_muro(dados)[0]
    desenhar(md.documento(dados), Path(args[0]))
    print("estacas por linha:", len(det.estacas), [round(x, 3) for x in det.estacas])
    for p in det.posicoes:
        print(f"{p.N:4} {p.quantidade:4} Ø{p.phi:g} C={p.comprimento_cm:5} {p.descricao}")
    print("avisos:", det.avisos, det.pendencias)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
