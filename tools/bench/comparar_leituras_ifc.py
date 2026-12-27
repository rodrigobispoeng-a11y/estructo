"""AS.2d: a leitura de um IFC de fabricação e a releitura dele mesmo: tempo, marcas e peças. Uso: comparar_leituras_ifc.py arquivo.ifc"""
import collections
import sys
import time

from estructo.bim import leitura_aco_ifc as la


def marcas(lida):
    return collections.Counter((p.elemento, p.marca, tuple(sorted(x.marca for x in p.partes)), len(p.lugares)) for p in lida.detalhamento.pecas)


if __name__ == "__main__":
    t = time.perf_counter()
    crua = la.ler_sem_marcas(sys.argv[1])
    print(f"leitura {time.perf_counter() - t:.1f} s; {len(crua.detalhamento.pecas)} peças, {len(crua.pilares)} pilares, {len(crua.vigas)} vigas")
    t = time.perf_counter()
    a = la.dar_marcas(crua)
    print(f"marcas {time.perf_counter() - t:.1f} s")
    t = time.perf_counter()
    b = la.dar_marcas(crua, a.detalhamento)
    print(f"marcas com a revisão anterior {time.perf_counter() - t:.1f} s; mudaram {sum((marcas(a) - marcas(b)).values())}; "
          f"aposentadas {b.detalhamento.aposentadas}")
    print("\n".join(a.avisos)[:1500])
