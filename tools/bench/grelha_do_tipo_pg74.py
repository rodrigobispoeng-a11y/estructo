"""Tempo das grelhas da transferência ao pórtico com e sem a grelha única dos andares iguais do pavimento-tipo (PG.74,
24/12/2026), pelo caminho do global: cada grelha num processo de trabalho e todas abertas como o processo do pórtico as
abre.

    OPENBLAS_NUM_THREADS=1 python tools/bench/grelha_do_tipo_pg74.py <raiz> <obra> [processos]

`obra`: um `.estr` ou um modelo do repositório, `modulo:funcao[:argumento]` de `tools` (`obra_padrao_cargas_tqs:
projeto_cargas:16`). `MODO=com` ou `MODO=sem` mede só um dos lados (obra grande); sem ele, mede os dois e mostra a maior
diferença relativa de deslocamento e de esforço entre as grelhas de cada andar. A obra entra por parâmetro e nada é
gravado."""
import os
import sys
import time


def abrir(nome: str):
    if nome.endswith(".estr"):
        from estructo.modelo import arquivo
        return arquivo.abrir(nome)
    import importlib
    modulo, funcao, *args = nome.split(":")
    return getattr(importlib.import_module("tools." + modulo), funcao)(*[int(a) for a in args])


def grelhas(projeto, processos: int, por_andar: bool):
    """(segundos até todas prontas, segundos para abri-las, [(chave, (grelha, resultados))], quantas repetidas)."""
    from concurrent.futures import ProcessPoolExecutor

    from estructo import execucao_global as eg
    from estructo.analitico import grelha
    from estructo.vigas import processamento as pv
    os.environ["ESTRUCTO_GRELHA_POR_ANDAR"] = "1" if por_andar else ""
    edificio = projeto.edificios[0]
    lista = grelha.grelhas_da_transferencia(edificio)
    with ProcessPoolExecutor(processos, initializer=pv.iniciar_processo, initargs=(projeto,)) as ex:
        t0 = time.perf_counter()
        futs = eg._com_a_de_origem(lista, [ex.submit(eg._grelha_no_processo, edificio.id, *g) for g in lista])
        prontas = [(g, f.result()) for g, f in zip(lista, futs)]
        t1 = time.perf_counter()
    t2 = time.perf_counter()
    abertas = list(eg._abertas(prontas))
    return t1 - t0, time.perf_counter() - t2, abertas, sum(isinstance(g, eg.GrelhaRepetida) for _c, g in prontas)


def numeros(snap, r) -> tuple[list, list]:
    """Deslocamentos por nó e esforços por barra, na ordem da geometria (os ids levam a cota)."""
    xy = {n.id: (n.x, n.y) for n in snap.nos}
    desl = sorted((xy[i], *map(float, d)) for i, d in r.deslocamentos.items())
    esf = sorted((xy[b.no_i], xy[b.no_j], b.tipo, *map(float, r.esforcos[b.id])) for b in snap.barras
                 if b.id in r.esforcos)
    return [x[1:] for x in desl], [x[3:] for x in esf]


def diferenca(a: list, b: list) -> float:
    if len(a) != len(b):
        return float("inf")
    maior = max((abs(v) for x in b for v in x), default=0.0) or 1.0
    return max((abs(u - v) for x, y in zip(a, b) for u, v in zip(x, y)), default=0.0) / maior


if __name__ == "__main__":
    raiz, obra = sys.argv[1:3]
    processos = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    projeto = abrir(obra)
    modo = os.environ.get("MODO", "")
    lados = {}
    for nome, por_andar in (("sem", True), ("com", False)):
        if modo in ("", nome):
            t, abrir_s, abertas, repetidas = grelhas(projeto, processos, por_andar)
            lados[nome] = dict(abertas)
            print(f"{nome} reaproveitar: {len(abertas)} grelhas ({repetidas} repetidas) em {t:.1f} s com {processos} "
                  f"processos; abrir no pórtico {abrir_s:.1f} s", flush=True)
    if len(lados) == 2:
        pior_d = pior_e = 0.0
        for chave, (snap, res) in lados["com"].items():
            propria, res_p = lados["sem"][chave]
            if set(res) != set(res_p):
                raise SystemExit(f"casos diferentes na grelha {chave[1:]}")
            for caso, r in res.items():
                (da, ea), (db, eb) = numeros(snap, r), numeros(propria, res_p[caso])
                pior_d, pior_e = max(pior_d, diferenca(da, db)), max(pior_e, diferenca(ea, eb))
        print(f"maior diferença relativa: deslocamentos {pior_d:.1e}, esforços {pior_e:.1e}")
