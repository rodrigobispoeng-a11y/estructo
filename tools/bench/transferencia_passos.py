"""Tempo de cada passo da transferência das grelhas ao pórtico (RR.23, 15/12/2026), num processo só, e o hash do
pórtico transferido para conferir que uma otimização não muda nada (rodar na main e no ramo e comparar).

    PYTHONHASHSEED=0 python tools/bench/transferencia_passos.py <raiz> <obra.estr> [saída.json]

Antes da transferência resolve todas as grelhas (`grelha.resolver_grelha_completa`, o que os processos de trabalho
fazem no global) dentro de `grelha.mesas_guardadas()`, como o processo do pórtico; o tempo dos passos não inclui isso.
Passos medidos: hiperestático das RPUs, giros da laje, pilares em laje e a transferência propriamente dita.
`CONTAR_RESOLVER=1` conta as chamadas de `snapshot.resolver_snapshot` em cada passo (resolver de novo é o que se
quer cortar). `PERFIL=<passo>` grava o cProfile do passo em `<passo>.prof` na pasta corrente (o perfil infla o tempo). A obra entra por parâmetro e a saída fica fora do repositório."""
import json
import os
import sys
import time

if __name__ == "__main__":
    raiz, obra = sys.argv[1:3]
    saida = sys.argv[3] if len(sys.argv) > 3 else None
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    from estructo.analitico import cargas, grelha, portico, transferencia
    from estructo.analitico.solver import snapshot as ss
    from estructo.lajes import hiperestatico as hp
    from estructo.modelo import arquivo as arq

    projeto = arq.abrir(obra)
    edificio = projeto.edificios[0]
    out = {"passos": {}, "resolver": {}}
    contar = os.environ.get("CONTAR_RESOLVER") == "1"
    chamadas = [0]
    passo = [""]
    if contar:
        original = ss.resolver_snapshot

        def contado(*a, **kw):
            chamadas[0] += 1
            t = time.perf_counter()
            try:
                return original(*a, **kw)
            finally:
                out.setdefault("chamadas", []).append((passo[0], a[0].hash[:10], a[1], len(a[0].barras),
                                                       round(time.perf_counter() - t, 2)))
        ss.resolver_snapshot = contado

    def medir(nome):
        f = getattr(transferencia, nome)

        def envolvida(*a, **kw):
            t, c = time.perf_counter(), chamadas[0]
            anterior, passo[0] = passo[0], nome
            perfil = None
            if os.environ.get("PERFIL") == nome:
                import cProfile
                perfil = cProfile.Profile()
                perfil.enable()
            try:
                return f(*a, **kw)
            finally:
                passo[0] = anterior
                if perfil is not None:
                    perfil.disable()
                    perfil.dump_stats(nome + ".prof")
                out["passos"][nome] = round(out["passos"].get(nome, 0.0) + time.perf_counter() - t, 2)
                out["resolver"][nome] = out["resolver"].get(nome, 0) + chamadas[0] - c
        setattr(transferencia, nome, envolvida)

    for nome in ("_com_hiperestatico", "_giros_da_laje", "_com_pilares_em_laje", "transferir"):
        medir(nome)
    with grelha.mesas_guardadas():
        t = time.perf_counter()
        snap = cargas.carregar_portico(projeto, edificio, portico.gerar(projeto, edificio))
        try:
            snap = hp.portico_com_hiperestatico(projeto, edificio, snap)
        except Exception as erro:                      # noqa: BLE001 (como pilares_do_modelo.portico_resolvido)
            print("sem hiperestático:", erro)
        out["portico"] = round(time.perf_counter() - t, 1)
        t = time.perf_counter()
        for pav, k, nivel in grelha.grelhas_da_transferencia(edificio):
            try:
                grelha.resolver_grelha_completa(projeto, edificio, pav, k, nivel)
            except Exception as erro:                  # noqa: BLE001 (a transferência isola a grelha que falha)
                print("grelha", pav, k, nivel, "falha:", str(erro)[:100])
        out["grelhas"] = round(time.perf_counter() - t, 1)
        chamadas[0] = 0
        t = time.perf_counter()
        tr = transferencia.transferir_edificio(projeto, edificio, snap)
        out["transferir_edificio"] = round(time.perf_counter() - t, 1)
    out["hash_portico"] = tr.portico.hash
    out["fora"] = [list(map(str, f[:3])) for f in tr.fora]
    texto = json.dumps(out, indent=1, ensure_ascii=False)
    print(texto)
    if saida:
        with open(saida, "w", encoding="utf-8") as arquivo:
            arquivo.write(texto)
