"""MET.24: o enrugamento da alma do Ue por elementos finitos contra o Anexo D da NBR 14762 (tabela da D-3191).

    python tools/bench/enrugamento_met24.py [espessuras em mm] [--finura 6]
"""
from __future__ import annotations

import argparse
import math
import sys
import time
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from estructo.aco import barra_carregada as bc  # noqa: E402
from estructo.aco import perfil_malha as pm  # noqa: E402
from estructo.aco import perfil_mef as pf  # noqa: E402

COEFICIENTES = {False: (15.8, 0.23, 0.14, 0.01), True: (4.3, 0.14, 0.35, 0.02)}               # α, αr, αc e αh: carga no vão e reação no apoio


def anexo_d(t: float, no_apoio: bool, c: float = 50.0, fy: float = 300.0, h: float = 200.0) -> float:
    """kN, sem γ, com ri = t."""
    alfa, ar, ac, ah = COEFICIENTES[no_apoio]
    return alfa * t ** 2 * fy * (1 - ar) * (1 + ac * math.sqrt(c / t)) * (1 - ah * math.sqrt((h - 4 * t) / t)) / 1e3


def caso(dados: tuple[float, bool, float]) -> str:
    t, no_apoio, finura = dados
    inicio, p = time.perf_counter(), 5.0 * t * t
    apoio = {"apoio": 0.05} if no_apoio else {"apoio_p": 0.05}
    d = bc.DadosBarra(perfil=f"Ue 200 × 75 × 20 × {t:.2f}".replace(".", ","), aco="NBR 6650 CF-30", vao=1.2, posicao_p=0.6, travamentos=1, peso_proprio=False,
                      permanente=bc.Carga(), variavel=bc.Carga(p=p), gama_g=1.0, gama_q=1.0, **apoio)
    m = pf.Modelo(d, pf.Opcoes(ponto_da_carga=pm.SOBRE_A_ALMA, finura=finura))
    f = m.carga({bc.Q: 1.0})
    e = m.esforcos(m.linear(f))
    modos = m.flambagem(e)
    r = m.colapso(f, modos, 0.8)
    kn, norma = r.fator * r.gama * p / (2 if no_apoio else 1), anexo_d(t, no_apoio)
    return (f"t = {t:.1f} mm, {'reação no apoio' if no_apoio else 'carga no vão'}: {kn:.1f} kN; Anexo D {norma:.1f} kN; razão {kn / norma:.2f}; {r.parada}; "
            f"{time.perf_counter() - inicio:.0f} s")


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("espessuras", nargs="*", type=float, default=[1.5, 2.0, 3.0])
    a.add_argument("--finura", type=float, default=6.0)
    o = a.parse_args()
    with Pool(3) as p:
        for linha in p.imap(caso, [(t, onde, o.finura) for onde in (False, True) for t in o.espessuras]):
            print(linha, flush=True)
