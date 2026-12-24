"""Tempo de `grelha._intervalos` ao gerar a grelha de uma planta, com o núcleo em Rust e com a referência em Python (PG.76).

    PYTHONHASHSEED=0 python tools/bench/intervalos_grelha_pg76.py <raiz do código> <obra.estr> <parte do nome da planta> rust|python

Escreve o tempo de gerar a grelha, o das linhas da malha, quantas chamadas ficaram na referência e o hash dos nós e das
barras, para conferir que os dois modos dão a mesma grelha. Um modo por processo."""
import hashlib
import sys
import time

if __name__ == "__main__":
    raiz, obra, parte, modo = sys.argv[1:5]
    sys.path.insert(0, raiz)
    from estructo.analitico import grelha as gr
    from estructo.modelo import arquivo
    projeto = arquivo.abrir(obra)
    edificio = projeto.edificios[0]
    pav = next(p for p in edificio.pavimentos if parte in p.nome)
    conta = {"s": 0.0, "n": 0, "na_referencia": 0}
    rust, original = gr._INTERVALOS_RS, gr._intervalos
    if modo == "python":
        gr._DENTRO_RS = gr._INTERVALOS_RS = None
    elif rust is None:
        sys.exit("sem o núcleo compilado")
    else:
        def contado(*args):
            r = rust(*args)
            conta["na_referencia"] += r is None
            return r
        gr._INTERVALOS_RS = contado

    def cronometrado(*args):
        t = time.perf_counter()
        r = original(*args)
        conta["s"] += time.perf_counter() - t
        conta["n"] += 1
        return r
    gr._intervalos = cronometrado
    t = time.perf_counter()
    g = gr.gerar(projeto, edificio, pav.id)
    print(modo, f"gerar {time.perf_counter() - t:.1f} s", conta, len(g.barras), "barras",
          hashlib.sha256(repr((g.nos, g.barras)).encode()).hexdigest()[:12])
