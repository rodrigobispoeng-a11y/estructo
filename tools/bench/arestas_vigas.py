"""IU.F119 (15/12/2026): as arestas (faces vistas, ocultas e degraus) das vigas de todas as plantas de uma obra, num
JSON, para comparar dois ramos (o que muda no desenho das vigas). Sem tela.
Uso: arestas_vigas.py <raiz> <obra.estr> <saida.json>; comparar: arestas_vigas.py --comparar <a.json> <b.json>"""
import json
import sys

if sys.argv[1] == "--comparar":
    a, b = (json.load(open(x)) for x in sys.argv[2:4])
    n = 0
    for chave in sorted(a.keys() | b.keys()):
        if a.get(chave) != b.get(chave):
            n += 1
            print("DIFERE", chave)
            print("   antes ", a.get(chave))
            print("   depois", b.get(chave))
    print("vigas diferentes:", n, "de", len(a))
    sys.exit(0)
RAIZ, ARQ, SAIDA = sys.argv[1:4]
sys.path.insert(0, RAIZ)
from estructo import planta as pl  # noqa: E402
from estructo.modelo import arquivo  # noqa: E402

ed = arquivo.abrir(ARQ).edificios[0]
saida = {}
for pav in ed.pavimentos:
    if not pav.vigas:
        continue
    nomes = {v.id: v.nome for v in pav.vigas}
    for f in pl._vigas_da_planta(pav, pl._figuras_pilares(ed, pav)):
        r = [[[round(c, 4) for c in q] for q in seg] for seg in (*f.arestas, *(getattr(f, "arestas_ocultas", ()) or ()))]
        saida[f"{pav.nome} {nomes.get(f.elemento_id, f.elemento_id)}"] = r
json.dump(saida, open(SAIDA, "w"))
print(len(saida), "vigas")
