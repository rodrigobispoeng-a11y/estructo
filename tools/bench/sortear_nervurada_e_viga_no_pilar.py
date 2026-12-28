"""Sorteia nervuradas bidirecionais recortadas, com viga que passa por um pilar, e confere a grelha com e sem as regras da VI.11j11
(D-4285, D-4286 e D-4287).

    python tools/bench/sortear_nervurada_e_viga_no_pilar.py [semente] [segundos]

Em cada caso: a grelha resolve, a soma das reações do peso próprio e da carga é a mesma (2 %; a malha muda a área lançada) e a flecha máxima
fica entre 0,67 e 1,5 vez a de antes. Uma linha por caso que falha."""
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from estructo.analitico.grelha import _Gerador as G  # noqa: E402
from estructo.analitico.solver import snapshot as ss  # noqa: E402
from estructo.modelo.elementos import Pilar, Viga, sincronizar_lances  # noqa: E402
from estructo.vigas import processamento as vp  # noqa: E402
from tools.sonda_nervurada_recortada_tqs import CONTORNOS, L, PASSO, POR_LINHA, projeto  # noqa: E402

DE_ANTES = {"do_lado_das_celulas": lambda self, *a: True, "sem_toco_da_faixa_em_outra_ponta": lambda self, d, c, trechos, contorno: trechos,
            "_cruza_a_viga_que_passa": lambda self: False}


def montar(d):
    """Projeto com a laje `d["laje"]` da sonda da D-2995, o pilar P9 e a viga V9 que passa por ele de borda a borda."""
    proj = projeto()
    ed = proj.edificios[0]
    ed.modelo_estrutural = "VI"
    piso = ed.pavimentos[1]
    k = d["laje"]
    ox, oy = (k - 1) % POR_LINHA * PASSO, (k - 1) // POR_LINHA * PASSO
    na_laje = lambda x, y: ox - 1 < x < ox + L + 1 and oy - 1 < y < oy + L + 1    # noqa: E731
    piso.lajes = [x for x in piso.lajes if x.nome == f"L{k}"]
    piso.vigas = [v for v in piso.vigas if na_laje(*v.pontos[0])]
    ed.pilares = [p for p in ed.pilares if na_laje(p.x, p.y)]
    piso.aberturas = []
    (x, y), b, h, e = d["centro"], d["b"], d["h"], d["e"]
    x, y = ox + x, oy + y
    n = piso.lajes[0].nervura
    n.vazios = [v for v in n.vazios if not (abs(v.centro[0] - x) < b / 2 + d["capitel"] and abs(v.centro[1] - y) < h / 2 + d["capitel"])
                and abs(v.centro[0] - x - e) > 0.42]
    p = Pilar("P9", x=x, y=y, nasce_pavimento_id=ed.pavimentos[0].id, morre_pavimento_id=piso.id)
    p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
    sincronizar_lances(ed, p)
    for lance in p.lances:
        lance.b, lance.h = b, h
    ed.pilares.append(p)
    piso.vigas.append(Viga("V9", b=0.20, h=0.60, pontos=[(x + e, oy), (x + e, oy + d["altura"])]))
    return proj, ed, piso


def resolver(d, novas=True, modelo="VI"):
    guardadas = {n: getattr(G, n) for n in DE_ANTES}
    try:
        if not novas:
            for n, f in DE_ANTES.items():
                setattr(G, n, f)
        proj, ed, piso = montar(d)
        ed.modelo_estrutural = modelo
        s = vp.grelha_carregada(proj, ed, piso.id)
    finally:
        for n, f in guardadas.items():
            setattr(G, n, f)
    if s.erros:
        return "erro: " + str(s.erros[0])[:120]
    try:
        r = ss.resolver_snapshot(s, "PP")
    except (ss.Bloqueado, ss.nu.Mecanismo, ValueError) as e:
        return str(e)[:120]
    return sum(f[2] for f in r.reacoes.values()), max(abs(u[2]) for u in r.deslocamentos.values()), len(s.barras)


def sortear():
    k = random.choice([1, 2, 3, 4, 8])
    x = random.uniform(1.0, 3.0) if k != 8 else random.uniform(1.0, 2.0)
    topo = max(q[1] for q in CONTORNOS[k])                # a viga em x < 4 vai de borda a borda nessas lajes
    b = random.choice([0.25, 0.40, 0.60, 1.00])
    return {"laje": k, "centro": (x, random.uniform(1.5, 6.5)), "altura": topo, "b": b, "h": random.choice([0.20, 0.40, 0.80, 1.20]),
            "e": random.choice([0.0, 0.0, random.uniform(-0.45, 0.45) * b]), "capitel": random.choice([0.35, 0.65, 1.0])}


def main(semente=1, segundos=50.0):
    random.seed(semente)
    comeco, casos, mudam, falhas = time.time(), 0, 0, 0
    while time.time() - comeco < segundos:
        d = sortear()
        nova, antiga = resolver(d), resolver(d, False)
        casos += 1
        if isinstance(antiga, str) and isinstance(nova, str):
            continue
        ruim = isinstance(nova, str) or isinstance(antiga, str)
        mudam += ruim or nova != antiga
        if ruim or abs(nova[0] - antiga[0]) > 0.02 * abs(antiga[0]) or not 0.67 <= nova[1] / antiga[1] <= 1.5:
            falhas += 1
            print(nova, antiga, d)
    print(f"{casos} casos, {mudam} com a malha mudada, {falhas} a conferir")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 1, float(sys.argv[2]) if len(sys.argv) > 2 else 50.0)
