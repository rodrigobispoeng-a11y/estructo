"""PG.73: as flechas das vigas e a leitura das lajes de cada planta de uma obra já calculada, sem refazer o global: tempo e
hash do resultado, para comparar dois ramos.

    PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 python flechas_vigas_pg73.py <raiz> <obra.estr> <vigas.pk> [começo do id do pavimento]

`vigas.pk`: pickle de ({id do pavimento: ProcessamentoGrelha}, ...) da mesma obra (pasta privada). Comparar com a mesma
base da main e com o mesmo núcleo Rust dos dois lados."""
import hashlib
import pickle
import re
import sys
import time


def _hash(valor) -> str:
    return hashlib.sha256(re.sub(r" at 0x[0-9a-f]+", "#", repr(valor)).encode()).hexdigest()[:12]


def principal(raiz: str, obra: str, arquivo: str, filtro: str = "") -> None:
    sys.path.insert(0, raiz)
    sys.setrecursionlimit(100_000)
    from estructo.lajes import processamento as lpr
    from estructo.modelo import arquivo as arq
    from estructo.vigas import processamento as pv
    projeto = arq.abrir(obra)
    edificio = projeto.edificios[0]
    with open(arquivo, "rb") as f:
        vigas = pickle.load(f)[0]
    soma = [0.0, 0.0]
    for pid, proc in vigas.items():
        if not pid.startswith(filtro):
            continue
        t = time.perf_counter()
        try:
            lajes = lpr.processar_pavimento(projeto, edificio, proc.pavimento_id, 1, proc=proc)
            lajes = {k: v for k, v in vars(lajes).items() if v is not proc}
        except Exception as erro:                      # noqa: BLE001 (planta cujas lajes não processam)
            lajes = repr(erro)
        t_lajes = time.perf_counter() - t
        arm = pv.armaduras_das_lajes(proc, projeto, edificio, 1)
        t = time.perf_counter()
        r = pv.flechas_do_pavimento(proc.snapshot, proc.combinacoes, projeto, edificio, pv._dados_das_vigas(proc), 1, arm)
        t_flechas = time.perf_counter() - t
        soma = [soma[0] + t_lajes, soma[1] + t_flechas]
        print(f"{pid[:8]} {len(proc.snapshot.nos):6d} nós; lajes {t_lajes:6.1f} s {_hash(lajes)}; "
              f"flechas {t_flechas:6.1f} s {_hash(sorted((k, repr(v)) for k, v in r.items()))}", flush=True)
    print(f"total: lajes {soma[0]:.1f} s, flechas {soma[1]:.1f} s")


if __name__ == "__main__":
    principal(*sys.argv[1:])
