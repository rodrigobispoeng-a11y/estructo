"""Hiperestático das RPUs de cada planta como o pórtico o calcula (`hiperestatico.pavimento_efetivo`), com o tempo da
grelha e o da conta, e um hash das RPUs efetivas para provar resultado igual entre dois ramos (RR.19, 15/12/2026).

    PYTHONHASHSEED=0 python tools/bench/hiperestatico_rpus.py <raiz> <obra.estr> <saída.json> [planta,planta]

A obra entra por parâmetro e as saídas ficam fora do repositório."""
import hashlib
import json
import os
import sys
import time

if __name__ == "__main__":
    raiz, obra, saida = sys.argv[1:4]
    filtro = set(sys.argv[4].split(",")) if len(sys.argv) > 4 else None
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    from estructo.analitico import grelha
    from estructo.lajes import hiperestatico as hp
    from estructo.modelo import arquivo as arq
    projeto = arq.abrir(obra)
    edificio = projeto.edificios[0]
    out = {}
    for pid in hp.a_calcular_no_portico(edificio) if hasattr(hp, "a_calcular_no_portico") else [
            p.id for p in edificio.pavimentos if hp._sem_calculo(p)]:
        pav = next(p for p in edificio.pavimentos if p.id == pid)
        if filtro and pav.nome not in filtro:
            continue
        with grelha.mesas_guardadas():
            t = time.perf_counter()
            grelha.resolver_grelha_completa(projeto, edificio, pid, 1, 0)
            t1 = time.perf_counter() - t
            t = time.perf_counter()
            ef = hp.pavimento_efetivo(projeto, edificio, pav)
            t2 = time.perf_counter() - t
        h = hashlib.sha256(json.dumps([r.hiperestatico for r in ef.rpus], sort_keys=True, default=repr).encode())
        out[pav.nome] = {"grelha": round(t1, 1), "hiperestatico": round(t2, 1), "hash": h.hexdigest()[:12]}
        print(pav.nome, out[pav.nome], flush=True)
    with open(saida, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    os._exit(0)
