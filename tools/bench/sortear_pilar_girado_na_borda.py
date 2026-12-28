"""Sorteia um pilar girado junto da viga da borda com o cruzamento de duas linhas da malha a até 2 mm da face dele e conta as grelhas recusadas
por mola G11 sem regra (D-4289).

    python tools/bench/sortear_pilar_girado_na_borda.py [semente] [segundos]

Uma linha por caso recusado; no fim, os casos, os recusados e quantos somam duas molas no nó."""
import math
import random
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

from estructo.modelo import Criterio  # noqa: E402
from test_grelha_pavimento import _caso, _gerar, _pilar  # noqa: E402


def gerar(d):
    proj, ed, cob, _laje = _caso(d["malha"])
    ed.modelo_estrutural = d["modelo"]
    fund = ed.pavimentos[0]
    _pilar(ed, "P9", *d["centro"], fund, fund, b=d["b"], h=d["h"])
    ed.pilares[-1].angulo = d["angulo"]
    proj.criterios += [Criterio(f"grelha_origem_{e}", v, "edifício", ed.id) for e, v in zip("xy", d["origem"])]
    return _gerar(proj, ed, cob)


def sortear():
    b, h = random.choice([(0.20, 0.40), (0.20, 0.60), (0.30, 0.30)])
    a = random.choice([0.3, 0.4, 0.6, 1.0, -0.4])
    x, y = random.choice([3.78, random.uniform(3.4, 3.8)]), random.uniform(0.7, 1.8)
    u, v = random.choice([(random.choice([-1, 1]) * b / 2, random.uniform(-0.45, 0.45) * h),
                          (random.uniform(-0.45, 0.45) * b, random.choice([-1, 1]) * h / 2)])
    c, s = math.cos(a), math.sin(a)
    folga = lambda: random.uniform(-0.002, 0.002)    # noqa: E731
    return {"modelo": random.choice(["IV", "VI"]), "malha": random.choice([0.25, 0.35, 0.50]), "b": b, "h": h, "angulo": a, "centro": (x, y),
            "origem": (x + u * c - v * s + folga(), y + u * s + v * c + folga())}


def main(semente=1, segundos=50.0):
    random.seed(semente)
    comeco, casos, recusados, somam = time.time(), 0, 0, 0
    while time.time() - comeco < segundos:
        d = sortear()
        g = gerar(d)
        casos += 1
        molas = [v.mola_regra for v in g.vinculos if v.mola_regra is not None]
        somam += any(len(m.medidas_g11) > 1 for m in molas)
        if g.erros or any(not m.coeficientes for m in molas):
            recusados += 1
            print(d, sorted({x.codigo for x in g.diagnosticos}))
    print(f"{casos} casos, {recusados} recusados, {somam} com duas molas no nó")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 1, float(sys.argv[2]) if len(sys.argv) > 2 else 50.0)
