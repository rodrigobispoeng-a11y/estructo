"""Sorteia um pilar e uma viga junto dele na laje e confere a grelha com e sem as regras da VI.11j6 (D-4082, D-4083 e D-3917).

    python tools/bench/sortear_pilar_e_viga_na_grelha.py [semente] [segundos] [lisa]

Com `lisa`: laje sem viga de 6 × 5 m com quatro pilares junto do bordo livre (a até 10 cm dele, faceados ou no meio), a D-4083 dos toques e do bordo.

Em cada caso: a grelha resolve, a soma das reações do peso próprio é a mesma (0,1 %), e a flecha máxima não passa de 1,5 vez a da regra antiga. Uma linha por caso que falha."""
import random
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

from estructo.analitico import cargas, grelha  # noqa: E402
from estructo.analitico.solver import snapshot as ss  # noqa: E402
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto, elementos as el  # noqa: E402
from test_grelha_pavimento import _caso, _pilar  # noqa: E402

NOVAS = ("grelha_cruzamento_toco_pilar_viga", "grelha_pilar_circular_poligono", "portico_vigas_sem_contato_soltas")


def resolver(d, ligado):
    proj, ed, cob, _laje = _caso(d["malha"])
    fund = ed.pavimentos[0]
    _pilar(ed, "P9", *d["centro"], fund, fund)
    p = ed.pilares[-1]
    p.forma, p.angulo = d["forma"], d["angulo"]
    for lance in p.lances:
        lance.b, lance.h = d["b"], d["b"] if d["forma"] == "Circular" else d["h"]
    for k, (pontos, dfs) in enumerate(d["vigas"]):
        cob.vigas.append(el.Viga(f"VX{k}", b=0.19, h=0.50, pontos=pontos, dfs=dfs))
    proj.criterios += [Criterio(c, ligado, "edifício", ed.id) for c in NOVAS]
    proj.criterios += [Criterio("grelha_origem_x", d["origem"][0], "edifício", ed.id), Criterio("grelha_origem_y", d["origem"][1], "edifício", ed.id)]
    s = grelha.gerar(proj, ed, cob.id, 1)
    if s.erros:
        return "erro: " + str(s.erros[0])[:120]
    try:
        r = ss.resolver_snapshot(cargas.carregar_grelha(proj, ed, s, cob.id), "PP")
    except (ss.Bloqueado, ss.nu.Mecanismo, ValueError) as e:
        return str(e)[:120]
    return sum(f[2] for f in r.reacoes.values()), max(abs(u[2]) for u in r.deslocamentos.values())


def resolver_lisa(d, ligado):
    proj, ed = Projeto(), Edificio("Sorteio", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Piso", 3.0, 3.0, "Cobertura")])
    ed.modelo_estrutural = "VI"
    proj.edificios.append(ed)
    fund, piso = ed.pavimentos
    for k, (x, y, forma, b, h) in enumerate(d["pilares"], start=1):
        _pilar(ed, f"P{k}", x, y, fund, fund)
        p = ed.pilares[-1]
        p.forma = forma
        for lance in p.lances:
            lance.b, lance.h = b, h
    piso.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (6.0, 0.0), (6.0, 5.0), (0.0, 5.0)], espessura=0.20))
    proj.criterios += [Criterio(c, ligado, "edifício", ed.id) for c in NOVAS]
    s = grelha.gerar(proj, ed, piso.id, 1)
    if s.erros:
        return "erro: " + str(s.erros[0])[:120]
    try:
        r = ss.resolver_snapshot(cargas.carregar_grelha(proj, ed, s, piso.id), "PP")
    except (ss.Bloqueado, ss.nu.Mecanismo, ValueError) as e:
        return str(e)[:120]
    return sum(f[2] for f in r.reacoes.values()), max(abs(u[2]) for u in r.deslocamentos.values())


def sortear_lisa():
    pilares = []
    for qx, qy in ((0, 0), (1, 0), (1, 1), (0, 1)):
        forma, b, h = random.choice(["Circular", "Circular", "Retangular"]), random.choice([0.25, 0.30, 0.40, 0.50]), random.choice([0.20, 0.50])
        h = b if forma == "Circular" else h
        rx, ry = (random.choice([0.0, random.uniform(0.0, 0.10), random.uniform(0.0, 1.2)]) for _ in range(2))
        x, y = b / 2 + rx, h / 2 + ry
        pilares.append((round(6.0 - x if qx else x, 4), round(5.0 - y if qy else y, 4), forma, b, h))
    return {"pilares": pilares}


def sortear():
    x, y = random.uniform(0.6, 3.4), random.uniform(0.5, 2.0)
    d = {"malha": random.choice([0.25, 0.35, 0.5]), "origem": (random.uniform(0.0, 0.3), random.uniform(0.0, 0.3)), "centro": (x, y),
         "forma": random.choice(["Circular", "Circular", "Retangular"]), "b": random.choice([0.20, 0.30, 0.40]), "h": random.choice([0.20, 0.50]),
         "angulo": random.choice([0.0, 0.0, 0.3, 0.7854]), "vigas": []}
    e = random.uniform(-0.45, 0.45)
    if random.random() < 0.8:
        d["vigas"].append(([(0.0, y + e), (random.choice([4.0, 4.0, x]), y + e)], 0.0))
    if random.random() < 0.6:
        a = x + random.uniform(-0.45, 0.45)
        d["vigas"].append(([(a, 0.0), (a, 2.5)], random.choice([0.0, 0.5, 0.7])))
    return d


def main(semente=1, segundos=50.0, lisa=False):
    random.seed(semente)
    comeco, casos, falhas = time.time(), 0, 0
    while time.time() - comeco < segundos:
        d = sortear_lisa() if lisa else sortear()
        nova, antiga = (resolver_lisa(d, 1.0), resolver_lisa(d, 0.0)) if lisa else (resolver(d, 1.0), resolver(d, 0.0))
        casos += 1
        if isinstance(antiga, str) and isinstance(nova, str):
            continue
        if isinstance(nova, str) or isinstance(antiga, str) or abs(nova[0] - antiga[0]) > 1e-3 * abs(antiga[0]) or nova[1] > 1.5 * antiga[1]:
            falhas += 1
            print(nova, antiga, d)
    print(f"{casos} casos, {falhas} a conferir")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 1, float(sys.argv[2]) if len(sys.argv) > 2 else 50.0, "lisa" in sys.argv[3:])
