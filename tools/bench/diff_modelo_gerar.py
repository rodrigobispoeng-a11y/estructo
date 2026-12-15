"""O que o «Gerar detalhamento» muda no conteúdo de cálculo do modelo (RR.12, 15/12/2026): roda o global e o Gerar
(sem render) e lista os caminhos do `memoria_global.conteudo_do_modelo` e das assinaturas (D-16) que mudaram.

    PYTHONHASHSEED=0 QT_QPA_PLATFORM=offscreen python tools/bench/diff_modelo_gerar.py <raiz> <obra.estr>
"""
import os
import pickle
import sys

if __name__ == "__main__":
    raiz, obra = sys.argv[1:3]
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    import multiprocessing
    multiprocessing.set_start_method("spawn", force=True)
    from estructo import memoria_global as mg
    from estructo import processamento as pr
    from estructo.desenho import etapas_detalhamento as ed
    from estructo.modelo import arquivo as arq
    from tools import emitir_obra as eo
    ed.renderizar_perspectivas = lambda *a, **k: 0
    projeto = arq.abrir(obra)
    edificio = projeto.edificios[0]
    j = eo.janela_sem_dialogos(projeto, edificio)
    j.processar_global(tuple(g[0] for g in pr.GRUPOS), edificio=edificio, detalhar=True)
    antes = pickle.loads(mg.conteudo_do_modelo(projeto, edificio))
    assin = pr.assinaturas(edificio, projeto.criterios)
    j.gerar_detalhamento()
    depois = pickle.loads(mg.conteudo_do_modelo(projeto, edificio))
    assin2 = pr.assinaturas(edificio, projeto.criterios)
    nomes = {p.id: p.nome for p in edificio.pavimentos}
    print("assinaturas mudadas:", [nomes.get(k, k) for k in assin if assin[k] != assin2.get(k)])
    achados = []

    def diff(x, y, caminho):
        if len(achados) > 60:
            return
        if type(x) is not type(y):
            achados.append(f"TIPO {caminho}: {type(x).__name__} → {type(y).__name__}")
        elif isinstance(x, dict):
            for k in list(x) + [k for k in y if k not in x]:
                if k not in x or k not in y:
                    achados.append(f"CHAVE {caminho}/{k}")
                else:
                    diff(x[k], y[k], f"{caminho}/{k}")
        elif isinstance(x, (list, tuple)):
            if len(x) != len(y):
                achados.append(f"TAMANHO {caminho}: {len(x)} → {len(y)}")
            for i, (u, v) in enumerate(zip(x, y)):
                diff(u, v, f"{caminho}[{i}]")
        else:
            try:
                igual = bool(x == y) if not hasattr(x, "shape") else (x.shape == y.shape and bool((x == y).all()))
            except Exception:            # noqa: BLE001
                igual = repr(x) == repr(y)
            if not igual and not (x != x and y != y):
                achados.append(f"VALOR {caminho}: {repr(x)[:70]} → {repr(y)[:70]}")
    diff(antes, depois, "")
    print("\n".join(achados) or "conteúdo igual")
    os._exit(0)
