"""O pórtico do processo do global (`pilares_do_modelo.portico_resolvido`, com as duas voltas do D-2335) com as grelhas
da transferência já resolvidas, e o tempo de cada passo em cada volta (RR.27, 16/12/2026): montagem, hiperestático,
giros, pilares em laje, transferir, casos e extras; e o hash do pórtico para conferir que uma otimização não muda nada.

    PYTHONHASHSEED=0 LER=<grelhas.pk> python tools/bench/portico_voltas.py <raiz> <obra.estr> [saída.json]

As grelhas vêm de `hiperestatico_portico.py` com `GUARDAR=<grelhas.pk>`. `CONTAR_RESOLVER=1` conta as resoluções de
grelha em cada passo. `PERFIL=<passo>` grava o cProfile do passo (todas as voltas) em `<passo>.prof`. A obra entra por
parâmetro e a saída fica fora do repositório."""
import json
import os
import pickle
import sys
import time

if __name__ == "__main__":
    raiz, obra = sys.argv[1:3]
    saida = sys.argv[3] if len(sys.argv) > 3 else None
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    from estructo.analitico import cargas, grelha, transferencia
    from estructo.analitico.solver import snapshot as ss
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.modelo import arquivo as arq

    projeto = arq.abrir(obra)
    edificio = projeto.edificios[0]
    out = {"voltas": []}
    volta = [None]
    chamadas = [0]
    if os.environ.get("CONTAR_RESOLVER") == "1":
        original = ss.resolver_snapshot

        def contado(*a, **kw):
            chamadas[0] += 1
            return original(*a, **kw)
        ss.resolver_snapshot = contado
    perfil_de = os.environ.get("PERFIL")
    perfil = None
    if perfil_de:
        import cProfile
        perfil = cProfile.Profile()

    def medir(mod, nome, rotulo=None):
        f = getattr(mod, nome)
        rotulo = rotulo or nome

        def envolvida(*a, **kw):
            t, c = time.perf_counter(), chamadas[0]
            if perfil is not None and perfil_de == rotulo:
                perfil.enable()
            try:
                return f(*a, **kw)
            finally:
                if perfil is not None and perfil_de == rotulo:
                    perfil.disable()
                v = volta[0]
                if v is not None:
                    v["passos"][rotulo] = round(v["passos"].get(rotulo, 0.0) + time.perf_counter() - t, 2)
                    v["resolver"][rotulo] = v["resolver"].get(rotulo, 0) + chamadas[0] - c
        setattr(mod, nome, envolvida)

    original_montar, original_resolver = pm.montar_volta, pm.resolver_volta

    def montar_volta(*a, **kw):                 # a volta começa aqui e acaba no `resolver_volta` dela
        volta[0] = {"passos": {}, "resolver": {}, "inicio": time.perf_counter()}
        return original_montar(*a, **kw)

    def resolver_volta(*a, **kw):
        try:
            return original_resolver(*a, **kw)
        finally:
            volta[0]["total"] = round(time.perf_counter() - volta[0].pop("inicio"), 1)
            out["voltas"].append(volta[0])
            volta[0] = None
    pm.montar_volta, pm.resolver_volta = montar_volta, resolver_volta
    medir(cargas, "carregar_portico")
    for nome in ("_com_hiperestatico", "_giros_da_laje", "_com_pilares_em_laje", "transferir"):
        medir(transferencia, nome)
    for nome in ("_enrijecido", "_vtn"):
        medir(pm, nome)
    with grelha.mesas_guardadas():
        with open(os.environ["LER"], "rb") as f:
            prontas = pickle.load(f)
        for (pav, k, nivel), (s_, r_) in prontas:
            grelha.guardar_grelha(projeto, edificio, pav, k, nivel, s_, r_)
        prontas = None
        t = time.perf_counter()
        p = pm.portico_resolvido(projeto, edificio, "processamento global", extras=True, soltar_grelhas=True)
        out["portico_resolvido"] = round(time.perf_counter() - t, 1)
    out["hash_portico"] = p[0].hash
    if perfil is not None:
        perfil.dump_stats(perfil_de + ".prof")
    texto = json.dumps(out, indent=1, ensure_ascii=False)
    print(texto)
    if saida:
        with open(saida, "w", encoding="utf-8") as arquivo:
            arquivo.write(texto)
    os._exit(0)
