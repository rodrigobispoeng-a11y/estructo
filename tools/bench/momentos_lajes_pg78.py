"""PG.78: a leitura dos momentos das lajes (`lajes.esforcos.momentos`) de uma obra com a leitura das estações no núcleo em
Rust e na referência em Python, na mesma rodada: tempo de cada uma e se os resultados são iguais.

    OPENBLAS_NUM_THREADS=1 python tools/bench/momentos_lajes_pg78.py <obra.estr> [quantas plantas]"""
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))


def principal(obra: str, quantas: str = "99") -> None:
    from estructo.lajes import esforcos as es
    from estructo.lajes import processamento as lpr
    from estructo.modelo import arquivo
    projeto = arquivo.abrir(obra)
    edificio = projeto.edificios[0]
    original, nucleo = es.momentos, es._PICOS_RS
    soma, n, iguais = {"núcleo": 0.0, "referência": 0.0}, 0, True

    def medido(*args, **kw):
        nonlocal n, iguais
        r = {}
        for nome, f in (("referência", None), ("núcleo", nucleo)):
            es._PICOS_RS = f
            t = time.perf_counter()
            r[nome] = original(*args, **kw)
            soma[nome] += time.perf_counter() - t
        n += 1
        iguais &= repr(r["núcleo"]) == repr(r["referência"])
        return r["núcleo"]

    es.momentos = medido
    for p in edificio.pavimentos[:int(quantas)]:
        t = time.perf_counter()
        try:
            lpr.processar_pavimento(projeto, edificio, p.id, 1)
        except Exception as erro:                      # noqa: BLE001 (planta cujas lajes não processam)
            print(f"{p.id}: {str(erro)[:80]}")
        print(f"{p.id}: {time.perf_counter() - t:.1f} s; " + ", ".join(f"{k} {v:.2f} s" for k, v in soma.items())
              + f" em {n} lajes", flush=True)
    print("iguais" if iguais else "DIFERENTES")


if __name__ == "__main__":
    principal(*sys.argv[1:])
