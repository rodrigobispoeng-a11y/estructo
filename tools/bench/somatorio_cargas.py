"""Somatório de cargas (Cargas › Ler) de todas as plantas e ocorrências de uma obra: tempo e resultado em JSON, para
comparar duas versões (JA.2, 15/12/2026). Sem tela.
Uso: python somatorio_cargas.py <raiz> <obra.estr> <saida.json>"""
import gc, json, os, sys, time
RAIZ, ARQ, SAIDA = sys.argv[1:4]
sys.path.insert(0, RAIZ); os.chdir(RAIZ)
from estructo.modelo import arquivo
from estructo.cargas import somatorios as sm


def _json(x):
    if hasattr(x, "__dataclass_fields__"):
        return {k: _json(getattr(x, k)) for k in x.__dataclass_fields__}
    if isinstance(x, dict):
        return {str(k): _json(v) for k, v in sorted(x.items(), key=lambda kv: str(kv[0]))}
    if isinstance(x, (list, tuple)):
        return [_json(v) for v in x]
    if isinstance(x, float):
        return repr(x)
    return x


if __name__ == "__main__":
    projeto = arquivo.abrir(ARQ); ed = projeto.edificios[0]
    gc.collect(); gc.disable()
    saida, t0 = {}, time.perf_counter()
    memo = {} if os.environ.get("MEMO") else None          # JA.8: como a janela Ler cargas
    for pav in ed.pavimentos:
        for inst in ed.instancias_de(pav.id):
            saida[f"{pav.nome}#{inst.indice}"] = _json(sm.somar(projeto, ed, pav.id, inst.indice, **({"memo": memo} if memo is not None else {})))
    dt = time.perf_counter() - t0
    json.dump({"segundos": round(dt, 2), "somatorios": saida}, open(SAIDA, "w"), indent=0, ensure_ascii=False)
    print(f"{len(saida)} somatórios em {dt:.2f} s")
