"""Memória do que lê o pórtico nos pilares e nas fundações do global (PG.65, 24/12/2026): a residente antes e depois de
cada parte do `pilares_do_modelo.esforcos_do_dimensionamento` e das ações nas bases, e um hash do que sai.

    PYTHONHASHSEED=0 python tools/bench/memoria_segunda_ordem_pg65.py <raiz do código> <obra.estr> <portico.pk>

`portico.pk`: o que `pilares_fundacoes_pg64.py rodar` deixa na pasta dele. Só Linux (lê /proc)."""
import hashlib
import os
import sys
import threading
import time


def _mb(campo="VmRSS"):
    with open("/proc/self/status", encoding="ascii") as f:
        return next(int(li.split()[1]) // 1024 for li in f if li.startswith(campo + ":"))


def _hash(x) -> str:
    return hashlib.sha256(repr(x).encode()).hexdigest()[:12]


if __name__ == "__main__":
    raiz, obra, arquivo = sys.argv[1:4]
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    from estructo import memoria_global as mg
    from estructo.analitico import combinacoes as cm
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.fundacoes.blocos import processamento as pb
    from estructo.modelo import arquivo as arq
    t0, pico, nivel = time.perf_counter(), [0], [0]

    def vigiar():
        while True:
            pico[0] = max(pico[0], _mb())
            time.sleep(0.05)
    threading.Thread(target=vigiar, daemon=True).start()

    def nota(texto, p=None):
        print(f"{time.perf_counter() - t0:7.1f} s {_mb():6d} MB {'' if p is None else f'(pico {p:6d})':14s} "
              f"{'  ' * nivel[0]}{texto}", flush=True)

    def medir(mod, nome):
        f = getattr(mod, nome)

        def envolvida(*a, **kw):
            nivel[0] += 1
            antes, pico[0] = pico[0], _mb()
            try:
                return f(*a, **kw)
            finally:
                nivel[0] -= 1
                nota(nome + (f" {a[3]}" if nome == "mapa_do_auxiliar" else ""), pico[0])
                pico[0] = max(antes, pico[0])
        setattr(mod, nome, envolvida)
    for mod, nome in ((pm, "segunda_ordem_do_projeto"), (pm, "mapa_do_auxiliar"), (pm, "esforcos_da_transicao"),
                      (pm, "esforcos_do_vtn"), (cm, "esforcos_de_pilares"), (cm, "acoes_na_fundacao"),
                      (pm, "acoes_das_fundacoes")):
        medir(mod, nome)
    projeto = arq.abrir(obra)
    edificio = projeto.edificios[0]
    nota("obra aberta")
    portico = mg.reler_portico(arquivo)
    nota("pórtico lido")
    pico[0] = 0
    esforcos, avisos, p_delta = pm.esforcos_do_dimensionamento(projeto, edificio, portico)
    nota(f"esforços dos pilares: {len(esforcos)}, P-Δ {p_delta}, hash {_hash((esforcos, avisos))}", pico[0])
    if hasattr(pb, "acoes_do_portico"):
        pico[0] = 0
        acoes = pb.acoes_do_portico(projeto, edificio, portico)
        nota(f"ações nas bases: {len(acoes.acoes)}, hash {_hash((acoes.combinacoes, acoes.acoes, acoes.avisos))}", pico[0])
    contas = pm.soltar_contas_do_portico(portico)
    from estructo import processos_trabalho as pt
    del portico
    pt.soltar_memorias_de_conta()
    nota("pórtico solto")
    sys.stdout.flush()
    os._exit(0)
