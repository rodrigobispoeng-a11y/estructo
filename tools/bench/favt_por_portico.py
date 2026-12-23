"""FAVt e MultH de cada vento nos três pórticos do edifício (principal, transição enrijecida e VTN), para conferir com o PORALF
do TQS (D-2623, VI.11d2s8).

Uso (na pasta do repositório; QT_QPA_PLATFORM=offscreen):
    python tools/bench/favt_por_portico.py /tmp/portico.pkl
O pickle é o de `momentos_pilares_rsx.py --guardar`. γf das variáveis 1,4, ψ0 do vento 0,6 e as frações padrão do
deslocamento das verticais (PP 0,5, permanentes 0,75, acidentais 1,0). TRANS-16: ~3 min. M2 em tf·m.
"""
from __future__ import annotations

import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

PORTICOS = (("principal", "snap_principal", "res_principal"), ("transição enrijecida", "snap_enrijecido", "res_enrijecido"),
            ("VTN", "snap", "res"))


def main() -> None:
    from estructo.analitico import combinacoes as cm
    from estructo.analitico import estabilidade as es
    from estructo.fundacoes.blocos import cargas as cb
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    with open(sys.argv[1], "rb") as fh:
        d = pickle.load(fh)
    do_vento: dict = {}
    for nome, k_snap, k_res in PORTICOS:
        snap, res = d.get(k_snap), d.get(k_res)
        if snap is None:
            continue
        print(nome)
        cache = dict(do_vento)
        for vento in [c.id for c in snap.casos if c.tipo == cb.VENTO]:
            for psi in (0.6, 1.0):
                parcelas = tuple((c, 1.4) for c in es.casos_verticais(snap)) + ((vento, 1.4 * psi),)
                f = es.favt_da_combinacao(snap, res, cm.CombinacaoAnalise(vento, cb.ELU, parcelas), 1.4, None, cache)
                favt = f[7]
                texto = "instável" if favt is None else f"FAVt {favt:.4f}  MultH {max(1.0, 0.95 * favt):.4f}"
                print(f"  {psi:.1f} × {vento:<10s} M2 {f[5].delta_m / 9.80665:7.1f}  {texto}", flush=True)
        do_vento = do_vento or {k: v for k, v in cache.items() if not isinstance(k, tuple)}


if __name__ == "__main__":
    main()
