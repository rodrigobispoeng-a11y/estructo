"""MET.39c: o galpão com contraventamentos de cabo de aço, com os terminais nas folhas da metálica e no 3D da tela.

xvfb-run -a -s "-screen 0 1920x1200x24" python tools/bench/capturar_met39c.py <pasta de saída> [folhas|3d]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import capturar_met39b as b

b.PERFIL, b.PREFIXO = "Cabo 13 mm", "met39c"
b.VISTAS = (("geral", (3.0, 0.0, 2.0), 3.2), ("no-do-pe", (0.65, -0.05, 0.45), 0.55), ("no-de-cima", (5.40, -0.05, 3.60), 0.45), ("cruzamento", (3.0, 0.0, 2.0), 0.35))

if __name__ == "__main__":
    b.main(Path(sys.argv[1]), sys.argv[2:])
