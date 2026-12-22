"""IU.F120: duração de cada passo da miniatura da planta do Início (`miniaturas_modelo.passos_da_imagem_planta`),
com e sem a planta aberta emprestando as figuras. O Início anda um passo por volta do laço; passo longo = tela parada.
Uso: passos_miniatura.py <raiz> <obra.estr> <pavimento> [repeticoes]"""
import os, sys, time
RAIZ, ARQ, PAV = sys.argv[1:4]
REP = int(sys.argv[4]) if len(sys.argv) > 4 else 3
sys.path.insert(0, RAIZ); os.chdir(RAIZ)
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from estructo_ui.tema.qt import aplicar_tema
aplicar_tema(app, "claro")
from estructo.modelo import arquivo
from estructo_ui.principal import miniaturas_modelo as mm
import gc; gc.disable()
proj = arquivo.abrir(ARQ); ed = proj.edificios[0]
pav = next(p for p in ed.pavimentos if PAV.upper() in p.nome.upper())
abertas = []
if os.environ.get("EMPRESTAR") == "1":
    from estructo_ui.planta.vista import VistaPlanta
    v = VistaPlanta(None, False); v.resize(1400, 800); v.show(); app.processEvents()
    v.carregar(ed, pav.id) if hasattr(v, "carregar") else None; app.processEvents(); abertas = [v]
for r in range(REP):
    g = mm.passos_da_imagem_planta(ed, pav.id, False, plantas_abertas=abertas)
    tempos = []
    try:
        while True:
            t = time.perf_counter(); next(g); tempos.append((time.perf_counter() - t) * 1000)
    except StopIteration:
        tempos.append((time.perf_counter() - t) * 1000)
    grandes = sorted(((round(x, 1), i) for i, x in enumerate(tempos)), reverse=True)[:6]
    print(f"rodada {r}: {len(tempos)} passos, soma {sum(tempos):.0f} ms, maiores (ms, nº do passo) {grandes}", flush=True)
os._exit(0)
