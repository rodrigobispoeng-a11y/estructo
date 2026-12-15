"""Global e «Gerar detalhamento» de um .estr gravado (RR.3, 15/12/2026, obra do Ronaldo), com o tempo de cada passo.

    PYTHONHASHSEED=0 ESTRUCTO_MEMORIA_LANCES=<pasta vazia> python global_gd.py <raiz> <obra.estr> <saída> [GD=0]

- tempos.json: passos do global (`ResultadoGlobal.duracao`), total do global, do Gerar detalhamento e da 2ª chamada
  (memória quente); `PERFIL=1` grava global.prof e gerar.prof (cProfile só do processo principal).
- `SEM_GERAR=1` só o global; `DE_NOVO=1` roda o global outra vez (o 2º global sem mudança).
A obra entra por parâmetro e as saídas ficam fora do repositório."""
import json
import os
import sys
import time

if __name__ == "__main__":
    raiz, obra, saida = sys.argv[1:4]
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    os.makedirs(saida, exist_ok=True)
    import multiprocessing
    multiprocessing.set_start_method("spawn", force=True)
    from estructo import processamento as pr
    from estructo.geometria import nucleo
    from estructo.modelo import arquivo as arq
    from tools import emitir_obra as eo
    T = {"nucleo_rust": nucleo.DISPONIVEL, "cpus": os.cpu_count()}

    def gravar():
        with open(os.path.join(saida, "tempos.json"), "w", encoding="utf-8") as f:
            json.dump(T, f, indent=1, ensure_ascii=False)

    def medir(rotulo, funcao):
        perfil = None
        if os.environ.get("PERFIL"):
            import cProfile
            perfil = cProfile.Profile()
            perfil.enable()
        t = time.perf_counter()
        r = funcao()
        T[rotulo] = round(time.perf_counter() - t, 1)
        if perfil is not None:
            perfil.disable()
            perfil.dump_stats(os.path.join(saida, f"{rotulo}.prof"))
        print(rotulo, T[rotulo], flush=True)
        gravar()
        return r

    t = time.perf_counter()
    projeto = arq.abrir(obra)
    edificio = projeto.edificios[0]
    T["abrir"] = round(time.perf_counter() - t, 1)
    T["pavimentos"] = len(edificio.pavimentos)
    for nome in ("pilares", "vigas", "lajes"):
        T[nome] = sum(len(getattr(p, nome, None) or ()) for p in [edificio, *edificio.pavimentos])
    j = eo.janela_sem_dialogos(projeto, edificio)
    grupos = tuple(g[0] for g in pr.GRUPOS)
    r = medir("global", lambda: j.processar_global(grupos, edificio=edificio, detalhar=True))
    T["global_passos"] = {str(k): round(v, 1) for k, v in (getattr(r, "duracao", {}) or {}).items()}
    T["global_erros"] = {str(k): str(v)[:200] for k, v in (getattr(r, "erros", {}) or {}).items()}
    gravar()
    if os.environ.get("DE_NOVO"):
        medir("global_2", lambda: j.processar_global(grupos, edificio=edificio, detalhar=True))
    if not os.environ.get("SEM_GERAR"):
        medir("gerar", j.gerar_detalhamento)
        medir("gerar_2", j.gerar_detalhamento)
    print(json.dumps(T, ensure_ascii=False), flush=True)
    os._exit(0)
