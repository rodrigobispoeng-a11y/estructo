"""Frente do modelador (20/12/2026): a conta das vigas da planta (M3, por partes) depois de apagar uma viga, sem tela.
Apaga a viga (com o ajuste das lajes), cronometra `planta._vigas_da_planta_guardadas` n vezes (desfazendo e
reapagando) e, com PERFIL=1, mostra o cProfile das contas (função própria). RODAS=1: vigas na roda / alvos de cada
conta. Uso: vigas_apagar_perfil.py <raiz> <obra.estr> <pavimento> <viga> [n]"""
import cProfile
import gc
import os
import pstats
import statistics
import sys
import time

RAIZ, ARQ, PAV, NOME = sys.argv[1:5]
N = int(sys.argv[5]) if len(sys.argv) > 5 else 10
sys.path.insert(0, RAIZ)
from estructo import planta as pl  # noqa: E402
from estructo.modelo import arquivo, comandos as cm  # noqa: E402
from estructo.modelo.contorno_lajes import ajustar_lajes  # noqa: E402

gc.disable()
projeto = arquivo.abrir(ARQ)
ed = projeto.edificios[0]
pav = next(p for p in ed.pavimentos if p.nome == PAV)
viga = next(v for v in pav.vigas if v.nome == NOME)
h = cm.Historico(projeto)
RODAS = []
if os.environ.get("RODAS"):
    _orig_vp = pl._vigas_da_planta

    def _roda(parte, pilares, alvos=None, **k):
        t = time.perf_counter()
        r = _orig_vp(parte, pilares, alvos=alvos, **k)
        RODAS.append((len(parte.vigas), None if alvos is None else len(alvos), round((time.perf_counter() - t) * 1000, 1)))
        return r
    pl._vigas_da_planta = _roda
perfil = cProfile.Profile() if os.environ.get("PERFIL") else None
ts = []
for _ in range(N):
    pl.figuras_da_planta(ed, pav.id)                      # o estado antes, guardado
    h.executar(ajustar_lajes(ed, cm.apagar(ed, [viga.id], propagar=True)))
    pav = next(p for p in ed.pavimentos if p.nome == PAV)
    pilares = pl._figuras_pilares(ed, pav)
    RODAS.clear()
    if perfil:
        perfil.enable()
    t = time.perf_counter()
    pl._vigas_da_planta_guardadas(pav, pilares)
    ts.append((time.perf_counter() - t) * 1000)
    if perfil:
        perfil.disable()
    h.desfazer()
    pav = next(p for p in ed.pavimentos if p.nome == PAV)
print(f"{PAV} apagar {NOME}: vigas da planta P50 {statistics.median(ts):.1f} ms (mín {min(ts):.1f}) rodas {RODAS}")
if perfil:
    pstats.Stats(perfil).sort_stats("tottime").print_stats(25)
