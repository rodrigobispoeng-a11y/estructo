"""IU.F116 (15/12/2026): quanto custa refazer as vigas da planta depois do grip numa viga (a 2ª etapa do redesenho).

Sem tela. Para cada viga do pavimento (ou as N mais compridas): grip na 1ª ponta (5 cm), as vigas da planta pela
conta por partes (`planta._vigas_da_planta_guardadas`), com o tamanho das voltas (refeitas, roda) e o tempo; desfaz.
ESTICAR=1 (IU.F118): o grip estica a viga 5 cm na mesma reta (o +5 cm em x encurta as vigas que começam à esquerda e,
no OBRA-7 LAZER, abre a laje do lado: a laje inteira muda e a conta por partes desiste com razão).
MOVER=1 (IU.F125): em vez do grip, move a viga inteira 5 cm em y (o «mover viga» do medir_modelador); RODAS=1 mostra o
tamanho de cada conta de vigas (vigas na roda / alvos) e o tempo dela.
Uso: vigas_da_roda.py <raiz> <obra.estr> <pavimento> [n_vigas] [repeticoes]"""
import gc
import os
import statistics
import sys
import time

RAIZ, ARQ, PAV = sys.argv[1:4]
NV = int(sys.argv[4]) if len(sys.argv) > 4 else 12
REP = int(sys.argv[5]) if len(sys.argv) > 5 else 5
sys.path.insert(0, RAIZ)
from estructo import planta as pl  # noqa: E402
from estructo.modelo import arquivo, comandos as cm  # noqa: E402

gc.disable()
projeto = arquivo.abrir(ARQ)
ed = projeto.edificios[0]
pav = next(p for p in ed.pavimentos if PAV.upper() in p.nome.upper())
h = cm.Historico(projeto)
from estructo.modelo.contorno_lajes import ajustar_lajes  # noqa: E402
TAM = {}
_orig = pl._vigas_perto_do_que_mudou


def _contar(pavimento, pilares, velho, sig_vigas, caixas, lajes, sig_pilares):
    r = _orig(pavimento, pilares, velho, sig_vigas, caixas, lajes, sig_pilares)
    TAM["n"] = None if r is None else len(r)
    return r


pl._vigas_perto_do_que_mudou = _contar
RODAS: list = []
_orig_vp = pl._vigas_da_planta


def _roda(parte, pilares, alvos=None, **k):
    t = time.perf_counter()
    r = _orig_vp(parte, pilares, alvos=alvos, **k)
    RODAS.append((len(parte.vigas), None if alvos is None else len(alvos), (time.perf_counter() - t) * 1000))
    return r


if os.environ.get("RODAS"):
    pl._vigas_da_planta = _roda
pl.figuras_da_planta(ed, pav.id)
pilares = pl._figuras_pilares(ed, pav)


def comprimento(v):
    return sum(((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5 for a, b in zip(v.pontos, v.pontos[1:]))


vigas = sorted(pav.vigas, key=comprimento, reverse=True)[:NV]
linhas = []
for v in vigas:
    x, y = v.pontos[0]
    gx, gy = x + 0.05, y
    if os.environ.get("ESTICAR"):
        (bx, by) = v.pontos[1]
        d = max(((x - bx) ** 2 + (y - by) ** 2) ** 0.5, 1e-9)
        gx, gy = x + (x - bx) / d * 0.05, y + (y - by) / d * 0.05
    ts = []
    for _ in range(REP):
        try:
            if os.environ.get("MOVER"):
                dif = ajustar_lajes(ed, cm.mover(ed, [v.id], 0.0, 0.05))
            else:
                dif = ajustar_lajes(ed, cm.mover_vertice(ed, v.id, 0, (gx, gy), pav.id))
            h.executar(dif)
        except cm.ComandoRecusado:
            break
        pil = pl._figuras_pilares(ed, pav)
        RODAS.clear()
        t = time.perf_counter()
        pl._vigas_da_planta_guardadas(pav, pil)
        ts.append((time.perf_counter() - t) * 1000)
        rodas = [(n, a, round(ms, 1)) for n, a, ms in RODAS]
        h.desfazer()
        pl._vigas_da_planta_guardadas(pav, pl._figuras_pilares(ed, pav))
    if not ts:
        continue
    linhas.append((v.nome, round(comprimento(v), 1), round(statistics.median(ts), 1)))
    print(f"{v.nome:8s} L={comprimento(v):6.1f} m  vigas da planta P50 {statistics.median(ts):6.1f} ms"
          + (f"  rodas {rodas}" if os.environ.get("RODAS") else ""), flush=True)
if os.environ.get("PERFIL"):
    import cProfile
    import pstats
    v = vigas[0]
    x, y = v.pontos[0]
    h.executar(ajustar_lajes(ed, cm.mover_vertice(ed, v.id, 0, (x + 0.05, y), pav.id)))
    pil = pl._figuras_pilares(ed, pav)
    pr = cProfile.Profile()
    pr.enable()
    pl._vigas_da_planta_guardadas(pav, pil)
    pr.disable()
    pstats.Stats(pr).sort_stats(os.environ["PERFIL"]).print_stats(30)
print("P50 geral", round(statistics.median(t for *_, t in linhas), 1), "de", len(pav.vigas), "vigas")
