"""VI.11d3c13 (D-2603): deslocamentos de serviço do modelo-padrão de cargas especiais × TQS, sem o notebook: os
horizontais do vento («Verificações em ELS» do PORALF.LST) e os verticais da grelha elástica (FOR<nnnn>M.GRE/.RSX), que
mostram o módulo do concreto usado (as flechas não lineares do TQS usam o mesmo, GRELHANL.DAT).

Uso (na pasta do repositório; pórtico ~2 min, grelha ~1 min):
    python -m tools.bench.deslocamentos_servico_cargas --portico
    python -m tools.bench.deslocamentos_servico_cargas --grelha "Tipo 1" --gre FOR0005M.GRE --rsx FOR0005M.RSX
"""
from __future__ import annotations

import argparse
from pathlib import Path


def _projeto(tipos: int, pasta: str):
    from estructo.modelo import Criterio
    from tools.bench.gama_z_cargas import CRITERIOS
    from tools.bench.pilares_lance_cargas import _modelo
    proj, e = _modelo(tipos, pasta)
    if not pasta:
        proj.criterios = [Criterio(k, v, "edifício", e.id) for k, v in CRITERIOS.items()]
    return proj, e


def portico(proj, e) -> None:
    from estructo.analitico import estabilidade as es
    for d in es.do_edificio(proj, e).deslocamentos:
        v = d.verificacao
        k, p = max(enumerate(v.pisos, start=1), key=lambda t: abs(t[1].relativo) / t[1].altura)
        print(f"{d.caso}: topo {100 * v.topo:.3f} cm (H/{v.htot / abs(v.topo):.0f}); entre pisos {100 * p.relativo:.3f} cm "
              f"(Hi/{p.altura / abs(p.relativo):.0f}) no piso {k}")


LADO = 1.5          # m


def _pior_quadrado(topo, pares, caso, u) -> float:
    """A maior diferença relativa entre as médias de cada quadrado de LADO, com os nossos deslocamentos × 10/9,80665."""
    from estructo.normas.materiais_6118 import FATOR_KGF_TQS
    q: dict[tuple, list] = {}
    for i, n in pares:
        if n in u:
            x, y = topo.nos[i]
            q.setdefault((x // LADO, y // LADO), []).append((-caso.nos[i - 1][2], -u[n][2] / FATOR_KGF_TQS))
    somas = [(sum(a for a, _b in v), sum(b for _a, b in v), len(v)) for v in q.values()]
    return max((abs(a / b - 1.0) for a, b, n in somas if a / n > 1e-3), default=0.0)


def grelha(proj, e, nome: str, gre: str, rsx: str) -> None:
    from estructo.analitico.solver import snapshot as ss
    from estructo.tqs import rsx_grelha as rg
    from estructo.vigas import processamento as pr
    pav = next(p for p in e.pavimentos if p.nome == nome)
    snap = pr.resolver_grelha(proj, e, pav.id).snapshot
    topo, r = rg.ler_gre(Path(gre).read_bytes()), rg.ler_rsx(rsx)
    nossos = {}
    for n in snap.nos:
        nossos.setdefault((round(n.x, 2), round(n.y, 2)), n.id)
    pares = [(i, nossos[k]) for i, (x, y) in topo.nos.items() if (k := (round(x, 2), round(y, 2))) in nossos]
    print(f"{nome}: {len(topo.nos)} nós no TQS, {len(snap.nos)} no Estructo, {len(pares)} na mesma posição")
    titulos = {"PP": "Peso Pr", "Permanente": "Cargas permanentes", "Variável": "Cargas acidentais"}
    for caso, titulo in titulos.items():
        k = next((i for i, t in enumerate(topo.casos) if titulo in t), None)
        if k is None or not any(c.id == caso for c in snap.casos):
            print(f"  {caso}: sem o caso ({[c.id for c in snap.casos]}; {topo.casos})")
            continue
        u = ss.resolver_snapshot(snap, caso).deslocamentos
        w = [(-1000 * r.casos[k].nos[i - 1][2], -1000 * u[n][2]) for i, n in pares if n in u]
        razao = sum(a * b for a, b in w) / sum(b * b for _a, b in w)
        resto = max(abs(a - razao * b) for a, b in w)
        print(f"  {caso}: máximo {max(a for a, _b in w):.3f} mm no TQS, {max(b for _a, b in w):.3f} no Estructo; TQS/Estructo "
              f"{razao:.4f} (mínimos quadrados), maior resto {resto:.3f} mm; com o módulo do TQS, quadrados de "
              f"{LADO:g} m acima de 1 mm a até {100 * _pior_quadrado(topo, pares, r.casos[k], u):.2f} %")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tipos", type=int, default=16)
    ap.add_argument("--pasta-tqs", default="")
    ap.add_argument("--portico", action="store_true")
    ap.add_argument("--grelha", default="")
    ap.add_argument("--gre", default="")
    ap.add_argument("--rsx", default="")
    a = ap.parse_args(argv)
    proj, e = _projeto(a.tipos, a.pasta_tqs)
    if a.portico:
        portico(proj, e)
    if a.grelha:
        grelha(proj, e, a.grelha, a.gre, a.rsx)


if __name__ == "__main__":
    main()
