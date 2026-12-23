"""Memória do processo do pórtico do global, passo a passo (PG.57, 23/12/2026): a residente (RSS) na entrada e na saída de
cada passo do `pilares_do_modelo.portico_resolvido` e de cada resolução, o pico, o tamanho empacotado e o vivo do
pórtico relido, e um hash de tudo o que ele leva (snapshots e resultados, bit a bit) para conferir que nada muda.

    PYTHONHASHSEED=0 LER=<grelhas.pk> python tools/bench/portico_memoria.py <raiz> <obra.estr> [saída.json]

As grelhas vêm de `hiperestatico_portico.py` com `GUARDAR=<grelhas.pk>`. Só Linux (lê /proc). `CENSO=1` conta os
objetos vivos por tipo no fim. A obra entra por parâmetro e a saída fica fora do repositório."""
import gc
import hashlib
import json
import os
import pickle
import struct
import sys
import time


def _mb(campo: str = "VmRSS") -> int:
    with open("/proc/self/status", encoding="ascii") as f:
        return next(int(li.split()[1]) // 1024 for li in f if li.startswith(campo + ":"))


def _bits(v) -> bytes:
    return b"".join((b"n" if type(x).__module__ == "numpy" else b"f") + struct.pack("<d", float(x)) for x in v)


def impressao(portico) -> str:
    """O hash de todos os números dos resultados do pórtico (principal, enrijecido e VTN), com chaves, ordem e tipo."""
    h = hashlib.sha256()
    for nome, par in (("principal", portico[:2]), ("enrijecido", portico.enrijecido), ("vtn", portico.vtn)):
        if par is None:
            h.update((nome + " sem").encode())
            continue
        snap, resultados = par
        h.update((nome + snap.hash).encode())
        for caso, r in resultados.items():
            h.update((caso + r.hash_snapshot + r.conjunto + r.metodo + repr(sorted(r.modulos.items()))).encode())
            for campo in ("deslocamentos", "reacoes", "esforcos", "locais", "cascas"):
                for k, v in getattr(r, campo).items():
                    h.update(k.encode() + _bits(v))
            for campo in ("eixos", "eixos_cascas"):
                for k, v in getattr(r, campo).items():
                    h.update(k.encode() + b"".join(_bits(e) for e in v))
            h.update(repr((r.avisos, sorted(r.normais.items()))).encode())
    h.update(repr(portico[2:]).encode())
    return h.hexdigest()[:16]


if __name__ == "__main__":
    raiz, obra = sys.argv[1:3]
    saida = sys.argv[3] if len(sys.argv) > 3 else None
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    from estructo import processos_trabalho as pt
    from estructo.analitico import cargas, grelha, transferencia
    from estructo.analitico import combinacoes as cm
    from estructo.analitico.solver import nucleo
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.lajes import hiperestatico as hp
    from estructo.modelo import arquivo as arq

    t0 = time.perf_counter()
    nivel = [0]

    def nota(texto):
        print(f"{time.perf_counter() - t0:7.1f} s {_mb():6d} MB (pico {_mb('VmHWM'):6d})  {'  ' * nivel[0]}{texto}", flush=True)

    def medir(mod, nome):
        f = getattr(mod, nome)

        def envolvida(*a, **kw):
            nota(f"+ {nome}")
            nivel[0] += 1
            try:
                return f(*a, **kw)
            finally:
                nivel[0] -= 1
                nota(f"- {nome}")
        setattr(mod, nome, envolvida)
    for mod, nome in ((cargas, "carregar_portico"), (hp, "portico_com_hiperestatico"),
                      (transferencia, "transferir_edificio"), (cm, "resolver_casos"), (pm, "_enrijecido"), (pm, "_vtn"),
                      (pm, "montar_volta"), (pm, "resolver_volta")):
        medir(mod, nome)
    original = nucleo._fatorar

    def fatorar(kl, *a):
        if kl.shape[0] < 50000:                # as grelhas não interessam aqui
            return original(kl, *a)
        nota(f"+ fatorar {kl.shape[0]} GL, {kl.nnz} não nulos")
        r = original(kl, *a)
        nota("- fatorar" + (f" L+U {r[1].nnz}" if r[0] == "superlu" else " banda"))
        return r
    nucleo._fatorar = fatorar

    projeto = arq.abrir(obra)
    edificio = projeto.edificios[0]
    nota("obra aberta")
    with grelha.mesas_guardadas():
        with open(os.environ["LER"], "rb") as f:
            prontas = pickle.load(f)
        for (pav, k, nv), (s_, r_) in prontas:
            grelha.guardar_grelha(projeto, edificio, pav, k, nv, s_, r_)
        prontas = s_ = r_ = None
        nota("grelhas lidas")
        p = pm.portico_resolvido(projeto, edificio, "processamento global", extras=True, soltar_grelhas=True)
    out = {"segundos": round(time.perf_counter() - t0, 1), "pico_mb": _mb("VmHWM")}
    nota("pórtico pronto")
    pt.soltar_memorias_de_conta()
    nota("memórias de conta soltas")
    dados = pickle.dumps(p, pickle.HIGHEST_PROTOCOL)
    out["empacotado_mb"] = len(dados) >> 20
    out["hash"] = impressao(p)
    if os.environ.get("CENSO"):
        from collections import Counter
        conta = Counter(type(o).__name__ for o in gc.get_objects())
        print(conta.most_common(25), flush=True)
    del p
    pt.soltar_memorias_de_conta()
    antes = _mb()
    p = pickle.loads(dados)
    gc.collect()
    out["vivo_relido_mb"] = _mb() - antes
    out["pico_com_o_pickle_mb"] = _mb("VmHWM")
    print(json.dumps(out, indent=1, ensure_ascii=False))
    if saida:
        with open(saida, "w", encoding="utf-8") as arquivo:
            json.dump(out, arquivo, indent=1, ensure_ascii=False)
    os._exit(0)
