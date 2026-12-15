"""Tempo e saída da colisão cabo × passiva da Central (`colisao_passiva.avisos_de_colisao`) num .estr (RR.5).

    python colisao_central.py <raiz> <obra.estr> <saída.json>"""
import json
import sys
import time

if __name__ == "__main__":
    raiz, obra, saida = sys.argv[1:4]
    sys.path.insert(0, raiz)
    from estructo.lajes import colisao_passiva as cp
    from estructo.modelo import arquivo as arq
    projeto = arq.abrir(obra)
    e = projeto.edificios[0]
    t = time.perf_counter()
    avisos = cp.avisos_de_colisao(projeto, e)
    dt = time.perf_counter() - t
    linhas = sorted(repr(a) for a in avisos)
    with open(saida, "w", encoding="utf-8") as f:
        json.dump({"segundos": round(dt, 2), "avisos": linhas}, f, ensure_ascii=False, indent=0)
    print(round(dt, 2), len(linhas))
