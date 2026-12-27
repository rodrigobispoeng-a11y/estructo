"""Compara o ponto em que cada viga começa a deformar no pilar com os nós dos superelementos do TQS (VI.11j8).

    python tools/bench/residuo_com_deslocamentos_tqs.py montar <pasta do edifício> <pórtico.pkl>
    python tools/bench/trechos_rigidos_das_vigas_tqs.py <pasta do edifício> <pórtico.pkl>

Lista as pontas de viga sem nó do TQS no mesmo ponto (4 mm), com a distância dos nós dele ao longo da viga a partir do nosso ponto: 0,18 quer dizer que
o trecho rígido do TQS vai 18 cm mais longe. Achou as D-4233, D-4237 e D-4238. Só Modelo VI (FOR*MSE.GRE). Só lê a pasta do TQS."""
import math
import pickle
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools")]

IGUAL = 0.004                    # m
ALCANCE = 1.2                    # m, ao longo da viga


def nos_do_gre(arquivo):
    linhas = arquivo.read_text(encoding="cp850").splitlines()
    i = next(k for k, t in enumerate(linhas) if t.startswith("NOS"))
    return [tuple(map(float, t.split()[1:3])) for t in linhas[i + 1:i + 1 + int(linhas[i].split()[1])]]


def main(pasta, pkl):
    with open(pkl, "rb") as f:
        _proj, ed, p, vtn, _ = pickle.load(f)
    snap = (vtn or p[:2])[0]
    nos, offs = {n.id: n for n in snap.nos}, {o.id: o for o in snap.offsets}
    vigas = {v.id: (q.nome, v) for q in ed.pavimentos for v in q.vigas}
    pilares = {x.id: x.nome for x in ed.pilares}
    pilar_do_no = {no: pilares[b.origem[0].elemento_id] for b in snap.barras if b.origem and b.origem[0].motivo == "lance_pilar"
                   and b.origem[0].elemento_id in pilares for no in (b.no_i, b.no_j)}
    do_tqs = {q.nome: [x for g in (Path(pasta) / q.nome).glob("FOR0*MSE.GRE") for x in nos_do_gre(g)] for q in ed.pavimentos}
    iguais = 0
    for b in snap.barras:
        planta, viga = vigas.get(b.origem[0].elemento_id if b.origem else None, ("", None))
        if not do_tqs.get(planta):
            continue
        for no, off, outro in ((b.no_i, b.offset_i, b.no_j), (b.no_j, b.offset_j, b.no_i)):
            if no not in pilar_do_no or not off or not (b.mola_i or b.mola_j):
                continue
            x, y = offs[off].ponto_fisico[:2]
            if min(math.hypot(a - x, c - y) for a, c in do_tqs[planta]) < IGUAL:
                iguais += 1
                continue
            L = math.hypot(nos[outro].x - x, nos[outro].y - y) or 1.0
            ux, uy = (nos[outro].x - x) / L, (nos[outro].y - y) / L
            na_viga = sorted(round((a - x) * ux + (c - y) * uy, 3) for a, c in do_tqs[planta] if abs((c - y) * ux - (a - x) * uy) < IGUAL)
            print(f"{planta}: {viga.nome} ({viga.b:.2f} × {viga.h:.2f}) no {pilar_do_no[no]}, ponta em ({x:.3f}; {y:.3f}), "
                  f"nós do TQS a {[t for t in na_viga if abs(t) < ALCANCE]}")
    print(f"{iguais} pontas iguais")


if __name__ == "__main__":
    main(*sys.argv[1:3])
