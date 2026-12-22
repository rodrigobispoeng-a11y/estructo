"""IU.F153 (20/12/2026): quanto custa refazer as vigas da planta depois de mover um pilar (a 2ª etapa do redesenho),
sem tela. Para os N pilares do pavimento: move 5 cm em x (o recusado fica de fora), as vigas da planta pela conta por partes
(`planta._vigas_da_planta_guardadas`) com o tempo; desfaz. Uso: pilares_da_roda.py <raiz> <obra.estr> <pavimento> [n] [rep]"""
import gc
import statistics
import sys
import time

RAIZ, ARQ, PAV = sys.argv[1:4]
NP = int(sys.argv[4]) if len(sys.argv) > 4 else 12
REP = int(sys.argv[5]) if len(sys.argv) > 5 else 5
sys.path.insert(0, RAIZ)
from estructo import planta as pl  # noqa: E402
from estructo.modelo import arquivo, comandos as cm  # noqa: E402

gc.disable()
projeto = arquivo.abrir(ARQ)
ed = projeto.edificios[0]
pav = next(p for p in ed.pavimentos if p.nome == PAV)
hist = cm.Historico(projeto)
pilares = [p for p in ed.pilares if any(lc.pavimento_id == pav.id for lc in p.lances)][:NP]
tempos = []
for pilar in pilares:
    for _ in range(REP):
        pl._vigas_da_planta_guardadas(pav, pl._figuras_pilares(ed, pav))
        try:
            hist.executar(cm.mover(ed, [pilar.id], 0.05, 0.0))
        except cm.ComandoRecusado:
            break                                   # encosta num vizinho: fica de fora
        figs = pl._figuras_pilares(ed, pav)
        t = time.perf_counter()
        pl._vigas_da_planta_guardadas(pav, figs)
        tempos.append((time.perf_counter() - t) * 1000)
        hist.desfazer()
print(f"P50 geral {statistics.median(tempos):.1f} P90 {sorted(tempos)[int(len(tempos) * 0.9)]:.1f} de {len(pilares)} pilares")
