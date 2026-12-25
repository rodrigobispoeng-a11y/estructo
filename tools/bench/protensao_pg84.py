"""A etapa Protensão do «Gerar detalhamento» sem as grelhas do global (obra aberta e ainda não processada na sessão), com o
tempo, o pico de memória e o hash do que ela devolve (PG.84).

    PYTHONHASHSEED=0 python tools/bench/protensao_pg84.py <raiz do código> <obra.estr> [arquivo de saída]

O arquivo de saída guarda o texto dos cabos e dos documentos, sem os ids sorteados, para comparar dois ramos."""
import dataclasses
import hashlib
import re
import resource
import sys
import time



def _texto(o) -> str:
    """O conteúdo inteiro: o `repr` da `Entrada` não mostra o objeto, o antes nem o depois."""
    if dataclasses.is_dataclass(o):
        return f"{type(o).__name__}({', '.join(f'{f.name}={_texto(getattr(o, f.name))}' for f in dataclasses.fields(o))})"
    if isinstance(o, dict):
        return "{" + ", ".join(f"{_texto(k)}: {_texto(v)}" for k, v in o.items()) + "}"
    if isinstance(o, (list, tuple)):
        return "[" + ", ".join(map(_texto, o)) + "]"
    return repr(o)


if __name__ == "__main__":
    raiz, obra, *saida = sys.argv[1:]
    sys.path.insert(0, raiz)
    from estructo.modelo import arquivo
    from estructo.protensao import gerar_cabos as gc
    projeto = arquivo.abrir(obra)
    grelhas, avisos = {}, []
    t = time.perf_counter()
    dif = gc.do_edificio(projeto, projeto.edificios[0], grelhas=grelhas, aviso=avisos.append)
    t = time.perf_counter() - t
    # os ids e as datas mudam a cada rodada
    texto = "\n".join(_texto(x) for parte in (dif.criados, dif.alterados, dif.apagados, avisos) for x in parte)
    texto = re.sub(r"\d{4}-\d\d-\d\dT[\d:.+-]+|\b[0-9a-f]{12}\b|\b[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}\b|0x[0-9a-f]+", "", texto)
    print(f"{t:.1f} s; {len(grelhas)} grelhas; {len(dif.criados)} criados; pico "
          f"{resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2 ** 20:.1f} GB; {hashlib.sha256(texto.encode()).hexdigest()[:12]}")
    if saida:
        with open(saida[0], "w", encoding="utf-8") as f:
            f.write(texto)
