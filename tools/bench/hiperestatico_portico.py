"""Hiperestático das RPUs no pórtico como o processo do pórtico do global o faz (RR.26, 15/12/2026): primeiro todas as
grelhas da transferência resolvidas (`grelha.resolver_grelha_completa`, dentro de `grelha.mesas_guardadas()`), depois
`hiperestatico.portico_com_hiperestatico`, com o tempo de cada planta (`pavimento_efetivo`) e o hash do pórtico.

    PYTHONHASHSEED=0 python tools/bench/hiperestatico_portico.py <raiz> <obra.estr> [saída.json]

`GUARDAR=<arquivo>` grava as grelhas resolvidas (pickle) e `LER=<arquivo>` as lê em vez de resolver (rodadas
seguidas sem os ~6 min das grelhas). A obra entra por parâmetro e a saída fica fora do repositório."""
import hashlib
import json
import os
import pickle
import sys
import time

if __name__ == "__main__":
    raiz, obra = sys.argv[1:3]
    saida = sys.argv[3] if len(sys.argv) > 3 else None
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    from estructo.analitico import cargas, grelha, portico
    from estructo.lajes import hiperestatico as hp
    from estructo.modelo import arquivo as arq

    projeto = arq.abrir(obra)
    edificio = projeto.edificios[0]
    out = {"plantas": {}}
    original = hp.pavimento_efetivo

    def medido(projeto_, edificio_, pav, *a, **kw):
        t = time.perf_counter()
        ef = original(projeto_, edificio_, pav, *a, **kw)
        if ef is not pav:
            h = hashlib.sha256(json.dumps([r.hiperestatico for r in ef.rpus], sort_keys=True, default=repr).encode())
            out["plantas"][pav.nome] = {"s": round(time.perf_counter() - t, 1), "hash": h.hexdigest()[:12]}
            print(pav.nome, out["plantas"][pav.nome], flush=True)
        return ef
    hp.pavimento_efetivo = medido
    with grelha.mesas_guardadas():
        t = time.perf_counter()
        lista = grelha.grelhas_da_transferencia(edificio)
        if os.environ.get("LER"):
            with open(os.environ["LER"], "rb") as f:
                prontas = pickle.load(f)
            for (pav, k, nivel), (s_, r_) in prontas:
                grelha.guardar_grelha(projeto, edificio, pav, k, nivel, s_, r_)
        else:
            prontas = [(g, grelha.resolver_grelha_completa(projeto, edificio, *g)) for g in lista]
            if os.environ.get("GUARDAR"):
                with open(os.environ["GUARDAR"], "wb") as f:
                    pickle.dump(prontas, f, pickle.HIGHEST_PROTOCOL)
            for (pav, k, nivel), (s_, r_) in prontas:
                grelha.guardar_grelha(projeto, edificio, pav, k, nivel, s_, r_)
        prontas = None
        out["grelhas"] = round(time.perf_counter() - t, 1)
        snap = cargas.carregar_portico(projeto, edificio, portico.gerar(projeto, edificio))
        t = time.perf_counter()
        snap = hp.portico_com_hiperestatico(projeto, edificio, snap)
        out["hiperestatico"] = round(time.perf_counter() - t, 1)
    out["hash_portico"] = snap.hash
    texto = json.dumps(out, indent=1, ensure_ascii=False)
    print(texto)
    if saida:
        with open(saida, "w", encoding="utf-8") as arquivo:
            arquivo.write(texto)
    os._exit(0)
