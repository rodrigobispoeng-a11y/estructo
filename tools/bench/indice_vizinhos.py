"""IU.F130 (16/12/2026): vizinhos do recorte 3D pelo índice de caixas (`encontros.IndiceVizinhos`) × a conta de antes
(`encontros._vizinhos` sobre os prismas da cena), numa obra real: cada elemento do pavimento (vigas, pilares, lajes)
como alterado, antes e depois (o mesmo prisma duas vezes, como o mover de 0 cm); confere o conjunto e mede os dois.
Depois troca cada laje pelos próprios prismas no índice (a linha antiga morre) e confere de novo.
Uso: indice_vizinhos.py <raiz> <obra.estr> <pavimento>"""
import gc
import statistics
import sys
import time

sys.path.insert(0, sys.argv[1])
from estructo.geometria import encontros as en  # noqa: E402
from estructo.geometria.solidos import solidos_do_edificio  # noqa: E402
from estructo.modelo import arquivo  # noqa: E402

ed = arquivo.abrir(sys.argv[2]).edificios[0]
pav = next(p for p in ed.pavimentos if sys.argv[3].upper() in p.nome.upper())
por = solidos_do_edificio(ed)
prismas = [p for lista in por.values() for p in lista]
t = time.perf_counter()
indice = en.IndiceVizinhos(por)
print(f"prismas {len(prismas)}  índice montado em {(time.perf_counter() - t) * 1000:.0f} ms", flush=True)
gc.disable()
idents = [v.id for v in pav.vigas] + [la.id for la in pav.lajes] + [p.id for p in ed.pilares]
antes, depois, diferentes, n = [], [], 0, 0
for ident in idents:
    alt = list(por.get(ident, ())) * 2
    if not alt:
        continue
    n += 1
    t = time.perf_counter()
    a = en._vizinhos(prismas, alt)
    antes.append((time.perf_counter() - t) * 1000)
    t = time.perf_counter()
    b = indice.vizinhos(alt)
    depois.append((time.perf_counter() - t) * 1000)
    diferentes += a != b
print(f"{n} elementos; diferentes {diferentes}; conta de antes P50 {statistics.median(antes):.2f} máx {max(antes):.1f} ms;"
      f" índice P50 {statistics.median(depois):.2f} máx {max(depois):.1f} ms", flush=True)
for la in pav.lajes:
    indice.trocar(la.id, por.get(la.id, ()))
diferentes = sum(en._vizinhos(prismas, list(por.get(i, ())) * 2) != indice.vizinhos(list(por.get(i, ())) * 2)
                 for i in idents if por.get(i))
print(f"depois de trocar as lajes: diferentes {diferentes}", flush=True)
