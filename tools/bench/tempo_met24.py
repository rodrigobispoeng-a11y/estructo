"""MET.24f: tempo e fator de colapso das barras por elementos finitos: a terça contínua e os casos da tabela da D-3190.

    python tools/bench/tempo_met24.py [terca | tabela]
"""
from __future__ import annotations

import sys
import time
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from estructo.aco import barra_carregada as bc  # noqa: E402
from estructo.aco import perfil_mef as pf  # noqa: E402

TERCA = bc.DadosBarra(nome="T1", perfil="Ze 200 × 75 × 20 × 2,00", aco="NBR 6650 CF-30", esquema=bc.CONTINUA, vao=6.0, travamentos=1,
                      transpasses=(0.35, 0.35, 0.35), espessura_extremo=0.00265, permanente=bc.Carga(q=0.4), variavel=bc.Carga(q=1.5))
SO_Q = {"peso_proprio": False, "permanente": bc.Carga(), "travamentos": 0, "gama_q": 1.0}
TABELA = [({"perfil": "W 360 × 39,0", "vao": 3.0, "variavel": bc.Carga(q=80.0)}, 1.27), ({"perfil": "W 360 × 39,0", "vao": 6.0, "variavel": bc.Carga(q=12.0)}, 1.00),
          ({"perfil": "W 360 × 39,0", "vao": 4.0, "variavel": bc.Carga(qx=17.0)}, 0.81), ({"perfil": "W 360 × 39,0", "vao": 3.0, "variavel": bc.Carga(n=700.0)}, 0.83),
          ({"perfil": "W 360 × 39,0", "vao": 6.0, "variavel": bc.Carga(n=500.0)}, 0.34),
          ({"perfil": 'U 8" × 17,10', "aco": "ASTM A36", "vao": 2.0, "variavel": bc.Carga(n=200.0)}, 0.96),
          ({"perfil": "TQ 100 × 3,00", "aco": "ASTM A36", "vao": 3.0, "variavel": bc.Carga(n=100.0)}, 2.02),
          ({"perfil": "W 200 × 26,6", "esquema": bc.BALANCO, "vao": 2.0, "posicao_p": 2.0, "variavel": bc.Carga(p=30.0)}, 1.51)]


def caso(k: int) -> str:
    dados, tabela = TABELA[k]
    inicio = time.perf_counter()
    r = pf.verificar(bc.DadosBarra(**(SO_Q | dados)))
    return f"{dados['perfil']}, {dados['vao']:.0f} m: {r.critica.colapso.fator:.3f} (D-3190: {tabela:.2f}), {time.perf_counter() - inicio:.0f} s"


if __name__ == "__main__":
    if "tabela" not in sys.argv:
        inicio = time.perf_counter()
        r = pf.verificar(TERCA, avanco=lambda texto, parte: print(f"{time.perf_counter() - inicio:5.0f} s  {100 * parte:3.0f} %  {texto}", flush=True))
        print(f"terça de três vãos, {len(r.malha.quads)} elementos: {time.perf_counter() - inicio:.0f} s; colapso {r.critica.colapso.fator:.4f}, {r.critica.colapso.parada}")
    if "terca" not in sys.argv:
        with Pool(3) as p:
            for linha in p.imap(caso, range(len(TABELA))):
                print(linha, flush=True)
