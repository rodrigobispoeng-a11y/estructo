"""GD.32 (24/12/2026): as cotas automáticas de todos os pavimentos de cada obra, nas escalas 1:50, 1:75 e 1:100, com o tempo e a
impressão digital delas: rodado com a raiz de duas versões do programa, as linhas têm de dizer a mesma impressão.
Uso: python tools/bench/cotas_iguais_gd32.py <raiz do repo> <obra.estr> [...]"""
import hashlib
import os
import sys
import time

if __name__ == "__main__":
    sys.path.insert(0, os.path.abspath(sys.argv[1]))
    from estructo.desenho import cotagem_automatica as ca
    from estructo.modelo import arquivo
    for caminho in sys.argv[2:]:
        for ed in arquivo.abrir(caminho).edificios:
            for p in ed.pavimentos:
                for escala in (50, 75, 100):
                    t = time.perf_counter()
                    cotas = ca.cotas_da_planta(ed, p, escala / 1000.0, ca.ESPECIES)
                    t = time.perf_counter() - t
                    marca = hashlib.sha256(repr(cotas).encode()).hexdigest()[:12]
                    print(f"{os.path.basename(caminho)} {p.nome} 1:{escala} {len(cotas)} cotas {marca} | {t:.2f} s",
                          flush=True)
