"""PG.60: tempo de montar o pórtico grande (transferência das grelhas, vento e desaprumo) e o hash dele, sem o global.

Uso: python tools/bench/montar_volta_pg60.py <obra.estr> <…_volta1> <…_contexto>
Os dois arquivos são os que `aplicacoes/portico_em_etapas.py` grava na pasta temporária durante o global de uma obra em
duas voltas (copie-os enquanto ele roda): o pórtico carregado e as grelhas resolvidas. Confere o hash com o da volta 1."""
from __future__ import annotations

import pickle
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def main() -> int:
    from estructo.analitico import grelha, transferencia, vento
    from estructo.analitico import sobrecarga_reduzida as sr
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.modelo import arquivo
    t0 = time.perf_counter()
    projeto = arquivo.abrir(sys.argv[1])
    edificio = projeto.edificios[0]
    with open(sys.argv[2], "rb") as f:
        montado, carregado = pickle.load(f)
    esperado = montado[0].hash
    del montado
    for mod, nome in ((transferencia, "transferir_edificio"), (vento, "acoes_horizontais"), (sr, "com_variavel_reduzida")):
        original = getattr(mod, nome)

        def contado(*a, _o=original, _n=nome, **kw):
            t = time.perf_counter()
            r = _o(*a, **kw)
            print(f"{time.perf_counter() - t0:7.1f} s  {_n}: {time.perf_counter() - t:.1f} s", flush=True)
            return r
        setattr(mod, nome, contado)
    with grelha.mesas_guardadas():
        grelha.contexto_do_arquivo(edificio, sys.argv[3])
        print(f"{time.perf_counter() - t0:7.1f} s  lido", flush=True)
        snap = pm.montar_volta(projeto, edificio, "medida", True, None, carregado=carregado)[0]
    igual = snap.hash == esperado
    print(f"{time.perf_counter() - t0:7.1f} s  montado; {'mesmo hash' if igual else 'HASH DIFERENTE'}", flush=True)
    return 0 if igual else 1


if __name__ == "__main__":
    raise SystemExit(main())
