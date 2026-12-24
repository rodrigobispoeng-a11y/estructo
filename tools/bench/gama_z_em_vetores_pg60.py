"""PG.60: tempo da 2ª ordem global (γz) do pórtico guardado, em vetores e pelo laço em Python, e a igualdade bit a bit.

Uso: python tools/bench/gama_z_em_vetores_pg60.py <…_volta1> <…_volta1-principal> [combinações pelo laço, padrão 2]
Os dois arquivos são os que `aplicacoes/portico_em_etapas.py` grava na pasta temporária durante o global (copie-os
enquanto ele roda). A comparação usa o mesmo processo e as mesmas combinações: casos verticais e um de vento."""
from __future__ import annotations

import pickle
import sys
import time
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def main() -> int:
    from estructo.analitico import combinacoes as cm
    from estructo.analitico import desaprumo as dp
    from estructo.analitico import gama_z_em_vetores as gv
    from estructo.fundacoes.blocos import cargas as cb
    t0 = time.perf_counter()

    def ate():
        return f"{time.perf_counter() - t0:7.1f} s "
    with open(sys.argv[1], "rb") as f:
        snap = pickle.load(f)[0][0]
    with open(sys.argv[2], "rb") as f:
        _hash, resultados = pickle.load(f)
    quantas = int(sys.argv[3]) if len(sys.argv) > 3 else 2
    hor = dp.horizontais(snap, [k.id for k in snap.casos])
    vert = [k.id for k in snap.casos if k.id not in hor and k.id != "Variável reduzida"]
    combs = [cm.CombinacaoAnalise(f"{v} × {g}", cb.ELU, tuple((n, g) for n in vert) + ((v, 1.4 * p),))
             for v in sorted(hor) for g in (1.4, 1.0) for p in (1.0, 0.6)]
    pares = [(c, None) for c in combs] + [(c, replace(c, parcelas=((c.parcelas[-1][0], 1.0),))) for c in combs]
    print(ate(), "lido;", len(snap.cargas), "cargas;", len(pares), "somas", flush=True)

    def medir(quais):
        with cm.deslocamentos_guardados():
            saida = []
            for c, d in quais:
                saida.append(dp.gama_z(snap, resultados, c, deslocamentos=d))
                print(ate(), saida[-1].combinacao, saida[-1].valor, flush=True)
            return saida
    rapido = medir(pares)
    gv.MINIMO = 10 ** 12
    iguais = repr(medir(pares[:quantas])) == repr(rapido[:quantas])
    print(ate(), "iguais" if iguais else "DIFERENTES", flush=True)
    return 0 if iguais else 1


if __name__ == "__main__":
    raise SystemExit(main())
