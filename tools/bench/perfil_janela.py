"""Perfil de UMA janela (frente JA, 15/12/2026): monta a janela com a obra aberta, N vezes, mede criar e mostrar sem
perfilador (P50) e, com PERFIL=1, um cProfile da última montagem (cumulativo e próprio). Com a coleta de lixo como no
app.py (`coleta_lixo.instalar` + `congelar_projetos`).

Uso: xvfb-run -a python perfil_janela.py <raiz> <obra.estr> <modulo:Classe> "<expressão com C, p, ed>" [n=5]
Ex.: perfil_janela.py . obra.estr estructo_ui.janelas.criterios:JanelaCriterios "C(p)"
     (p = projeto, ed = 1º edifício, C = a classe)"""
import cProfile, importlib, os, pstats, sys, time
RAIZ, ARQ, ALVO, EXPR = sys.argv[1:5]
N = int(sys.argv[5]) if len(sys.argv) > 5 else 5
sys.path.insert(0, RAIZ); os.chdir(RAIZ)
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from estructo_ui.tema.qt import aplicar_tema
aplicar_tema(app, "claro")
from estructo_ui import coleta_lixo
coleta_lixo.instalar(app)
from estructo.modelo import arquivo

if __name__ == "__main__":
    p = arquivo.abrir(ARQ); ed = p.edificios[0]
    coleta_lixo.congelar_projetos()
    mod, cls = ALVO.split(":"); C = getattr(importlib.import_module(mod), cls)
    criar, mostrar = [], []
    for i in range(N):
        t = time.perf_counter(); j = eval(EXPR); t1 = time.perf_counter(); j.show(); app.processEvents()
        t2 = time.perf_counter(); criar.append((t1 - t) * 1000); mostrar.append((t2 - t1) * 1000)
        j.close(); j.deleteLater(); app.processEvents()
    med = lambda v: sorted(v)[len(v) // 2]
    print(f"criar P50 {med(criar):.0f} ms (1ª {criar[0]:.0f}) | mostrar P50 {med(mostrar):.0f} ms (1ª {mostrar[0]:.0f})")
    if os.environ.get("PERFIL"):
        pr = cProfile.Profile(); pr.enable()
        j = eval(EXPR); j.show(); app.processEvents()
        pr.disable()
        pstats.Stats(pr).sort_stats("cumulative").print_stats(int(os.environ.get("NC", "40")))
        pstats.Stats(pr).sort_stats("tottime").print_stats(15)
    os._exit(0)
