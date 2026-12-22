"""Referências do snap da planta (o 1º movimento depois de um comando as refaz): tempo de cada parte, mediana de n.
  QT_QPA_PLATFORM=offscreen python tools/bench/refs_snap.py <raiz> <obra.estr> <pav,pav> [n]
IGUAL=1 (IU.F139): confere também, em cada pavimento (pav vazio = todos), as referências e as matrizes contra a conta
inteira (`planta._referencias_de_snap_inteiras`)."""
import sys, os, time, gc, statistics
RAIZ, ARQ, PAVS = sys.argv[1:4]
N = int(sys.argv[4]) if len(sys.argv) > 4 else 15
sys.path.insert(0, RAIZ); os.chdir(RAIZ)
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from estructo import planta as pl

from estructo.modelo import arquivo
from estructo_ui.planta import VistaPlanta
obra = arquivo.abrir(ARQ); ed = obra.edificios[0]
gc.disable()
nomes = PAVS.split(",") if PAVS else [p.nome for p in ed.pavimentos]
for nome in nomes:
    pav = next(p for p in ed.pavimentos if nome.upper() in p.nome.upper())
    v = VistaPlanta(None); v.resize(1600, 900); v.carregar(ed, pav.id); v.enquadrar(); app.processEvents()
    partes = {
        "figuras visíveis": lambda: [f for f in v.figuras if v.visivel_no_modelo(f.tipo)],
        "referencias_de_snap": lambda: pl.referencias_de_snap([f for f in v.figuras if v.visivel_no_modelo(f.tipo)]),
        "eixos": lambda: v._segmentos_dos_eixos() if v.visivel_no_modelo("Eixo") else [],
        "desenhos": lambda: v._referencias_dos_desenhos(),
        "tudo (_referencias_com_linhas)": lambda: v._referencias_com_linhas(),
    }
    print(pav.nome, "figuras", len(v.figuras), flush=True)
    for rot, f in partes.items():
        ts = []
        for _ in range(N):
            t = time.perf_counter(); f(); ts.append((time.perf_counter() - t) * 1000)
        print(f"  {rot:34s} P50 {statistics.median(ts):7.2f} ms  min {min(ts):7.2f}", flush=True)
    if os.environ.get("IGUAL") == "1":
        sys.path.insert(0, os.path.join(RAIZ, "tests"))
        from test_matrizes_snap_iu_f111 import _iguais
        figs = [f for f in v.figuras if v.visivel_no_modelo(f.tipo)]
        r = pl.referencias_de_snap(figs)
        assert r == pl._referencias_de_snap_inteiras(figs), pav.nome
        _iguais(r)
        print("  igual à conta inteira", flush=True)
