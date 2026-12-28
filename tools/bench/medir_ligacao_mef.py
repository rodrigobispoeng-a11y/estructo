"""MT.1: tempo da ligação metálica por elementos finitos, com o resumo do resultado para comparar duas versões.

    python tools/bench/medir_ligacao_mef.py <raiz do repositório> [TOPO|SOLDADA|...] [1|2 casos]
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))

from estructo.aco import ligacao_mef as lm  # noqa: E402
from estructo.aco import ligacao_tipos as lt  # noqa: E402
from estructo.aco import secoes as se  # noqa: E402

tipo = sys.argv[2] if len(sys.argv) > 2 else "TOPO"
aco = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)
viga = lt.Barra("V", se.secao_i(0.407, 0.178, 0.0077, 0.0128, 0.0102), aco)           # W 410 × 60 e HP 250 × 62
pilar = lt.Barra("P", se.secao_i(0.246, 0.256, 0.0105, 0.0107, 0.0127), aco)
dados = lt.sugerir(getattr(lt, tipo), viga, pilar)
dados.casos = {"A": (0, 0, -60.0, 0, 80.0, 0), "B": (0, 0, 60.0, 0, -70.0, 0)}
if (sys.argv[3] if len(sys.argv) > 3 else "1") == "1":
    del dados.casos["B"]
ligacao = lt.montar(dados)
t = time.perf_counter()
r = lm.calcular(ligacao)
print(f"{tipo}, {len(dados.casos)} caso(s): {time.perf_counter() - t:.1f} s")
for c in r.casos:
    print(f"  {c.caso}: carga {c.fator:.6f}, maior deslocamento {float(abs(c.u[..., :3]).max()):.9g}, flambagem {[round(m.fator, 6) for m in c.flambagem]}")
