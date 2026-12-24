"""PG.72: a conferência das vigas que vão para a memória entre globais (`memoria_global._pickle_que_volta_igual`), planta a
planta: tempo, tamanho e o hash do conteúdo do que volta do arquivo (só com `CONTEUDO=1`: usa o `repr` e é lento).

Uso: python conferencia_vigas_pg72.py <raiz do Estructo> <vigas.pk>
`vigas.pk`: pickle de ({id do pavimento: ProcessamentoGrelha}, ...) de uma obra já calculada (pasta privada)."""
import hashlib
import os
import pickle
import re
import sys
import time


def principal(raiz: str, arquivo: str) -> None:
    sys.path.insert(0, raiz)
    sys.setrecursionlimit(100_000)
    from estructo import memoria_global as mg
    with open(arquivo, "rb") as f:
        vigas = pickle.load(f)[0]
    total = 0.0
    for pid, proc in vigas.items():
        t = time.perf_counter()
        dados = mg._pickle_que_volta_igual(proc)
        dt = time.perf_counter() - t
        total += dt
        linha = f"{pid[:8]} {dt:7.2f} s {len(dados or b'') / 2**20:7.1f} MB"
        if dados and os.environ.get("CONTEUDO") == "1":
            texto = re.sub(r"\b\d{12,}: ", "", repr(pickle.loads(dados)))
            linha += " " + hashlib.sha256(texto.encode()).hexdigest()[:12]
        print(linha, flush=True)
    print(f"total {total:.1f} s")


if __name__ == "__main__":
    principal(sys.argv[1], sys.argv[2])
