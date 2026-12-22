"""Recorte 3D do apagar viga, sem a tela (frente B, IU.F159, 21/12/2026): quantos elementos a `Cena3D.aplicar` manda
recortar (afetados × vizinhos, por tipo), quantos prismas são alvos e o tempo de `recortar_encontros` com esse
`somente`. Python puro, gc desligado. PERFIL=1: com e sem os pilares vizinhos e o cProfile do recorte.
Uso: recorte_apagar_viga.py <obra.estr> <pavimento> [n] [viga]"""
import collections
import gc
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from estructo import cena3d as c3  # noqa: E402
from estructo.geometria import encontros as en  # noqa: E402
from estructo.modelo import arquivo, comandos as cm  # noqa: E402
from estructo.modelo.contorno_lajes import ajustar_lajes  # noqa: E402

ARQ, PAV = sys.argv[1:3]
N = int(sys.argv[3]) if len(sys.argv) > 3 else 8
NOME = sys.argv[4] if len(sys.argv) > 4 else None
projeto = arquivo.abrir(ARQ)
ed = projeto.edificios[0]
pav = next(p for p in ed.pavimentos if PAV.upper() in p.nome.upper())
viga = next(v for v in pav.vigas if v.nome == NOME) if NOME else pav.vigas[len(pav.vigas) // 2]
cena = c3.Cena3D()
cena.carregar(ed)
cena.exibidos  # noqa: B018 (monta e recorta tudo)
cena.recorte_em_segundo_plano = True
hist = cm.Historico(projeto)
gc.disable()
R = collections.defaultdict(list)
for i in range(N + 1):
    dif = ajustar_lajes(ed, cm.apagar(ed, [viga.id], propagar=True))
    hist.executar(dif)
    afetados = cena.aplicar(dif)
    somente = set(cena._recorte[1])
    cena._descartar_recorte()
    prismas = cena.prismas()
    tipos = collections.Counter(p.tipo for p in prismas if p.elemento_id in somente)
    en._ULTIMO.clear()
    t = time.perf_counter(); en.recortar_encontros(prismas, somente); dt = (time.perf_counter() - t) * 1000
    hist.desfazer()
    cena.aplicar(dif)                    # refeito pelo estado atual: serve para o desfazer
    cena._descartar_recorte()
    if i:
        R["recorte ms"].append(dt)
        R["afetados"].append(len(afetados)); R["somente"].append(len(somente))
        R["alvos (prismas)"].append(sum(tipos.values()))
print(f"{PAV} {viga.nome} apagar n={N}; alvos por tipo: {dict(tipos)}")
print("  afetados por tipo:", dict(collections.Counter(type(x.objeto or x.antes or x.depois).__name__
                                                       for x in (*dif.criados, *dif.alterados, *dif.apagados))))
for k, v in R.items():
    print(f"  {k:20s} P50 {statistics.median(v):8.1f}")
if os.environ.get("PERFIL") == "1":
    import cProfile, pstats
    dif = ajustar_lajes(ed, cm.apagar(ed, [viga.id], propagar=True)); hist.executar(dif); cena.aplicar(dif)
    somente = set(cena._recorte[1]); cena._descartar_recorte(); prismas = cena.prismas()
    sem_pilares = {e for e in somente if not any(p.tipo == "Pilar" for p in cena.por_elemento.get(e, ()))}
    for rot, s in (("todos", somente), ("sem pilares", sem_pilares)):
        en._ULTIMO.clear(); t = time.perf_counter(); en.recortar_encontros(prismas, s)
        print(f"  {rot}: {len(s)} ids, {(time.perf_counter() - t) * 1000:.1f} ms")
    en._ULTIMO.clear()
    pr = cProfile.Profile(); pr.enable(); en.recortar_encontros(prismas, somente); pr.disable()
    pstats.Stats(pr).sort_stats("tottime").print_stats(14)
