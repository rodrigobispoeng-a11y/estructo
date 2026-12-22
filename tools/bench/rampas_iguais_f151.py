"""IU.F151 (20/12/2026): as figuras das lajes (rampa e interrupção incluídas) de todos os pavimentos, no ativo e como
vizinho, para provar que a triagem e a guarda da rampa deixam a planta igual. Rodar na main e no ramo e comparar as
saídas (`cmp`). Uso: `python tools/bench/rampas_iguais_f151.py <raiz> <saida.txt> <obra.estr> [...]`."""
import hashlib
import os
import sys

RAIZ = sys.argv[1]
sys.path.insert(0, RAIZ)

from estructo import planta as pl            # noqa: E402
from estructo.modelo import arquivo          # noqa: E402


def main():
    linhas = []
    for arq in sys.argv[3:]:
        ed = arquivo.abrir(arq).edificios[0]
        for _ in range(2):                   # a 2ª volta lê da guarda
            for pav in ed.pavimentos:
                for camada in ("ativo", "abaixo"):
                    for f in pl._figuras_lajes(pav, camada):
                        h = hashlib.md5(repr((f.contornos, f.rampa, f.interrupcao, f.furos)).encode()).hexdigest()
                        linhas.append(f"{os.path.basename(arq)} | {pav.nome} | {camada} | {f.nome} | {bool(f.rampa)} {h}")
        print(arq, len(linhas), sum(" True " in x for x in linhas), flush=True)
    with open(sys.argv[2], "w", encoding="utf-8") as s:
        s.write("\n".join(linhas) + "\n")


if __name__ == "__main__":
    main()
