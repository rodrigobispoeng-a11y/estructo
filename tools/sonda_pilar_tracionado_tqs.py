"""VI.11f4h (D-3131): sonda no TQS da armadura do pilar tracionado.

Um piso com um pilar 19 × 30 isolado por caso (a cada 5 m), engastado na base. No topo, duas vigas em cruz com cargas
concentradas para cima e para baixo nas pontas: a soma dá a tração, e a diferença entre as pontas dá o momento em cada
direção, um de cada vez. Um pilar comprimido de 60 × 60 mantém a soma das cargas do edifício para baixo.

CASOS: (Nd, Md na direção dos 19 cm, Md na direção dos 30 cm), em kN e kN·m, no topo, com γf = 1,4.
O que ler: o ASnec e os esforços de cada lance no LISPIL.LST (PILAR/LISPIL.LST).
Uso: python -m tools.sonda_pilar_tracionado_tqs ida.json [projeto.estr]
"""
from __future__ import annotations

import json
import sys

from estructo.modelo import Edificio, Obra, Pavimento, Projeto
from estructo.modelo.elementos import CargaPontual, Pilar, Viga, sincronizar_lances
from estructo.tqs import ida

NOME = "SONDA TRAC"                           # no TQS: EST-SONDA-TRAC
B, H, PASSO, POR_LINHA = 0.19, 0.30, 5.0, 5
BRACO, PONTA, GF = 0.90, 1.00, 1.4            # m, m, γf
PP = 25.0 * (2 * 0.19 * 0.50 * 2 * PONTA - 0.19 * 0.19 * 0.50)      # kN das duas vigas (o nó contado uma vez)
CASOS = [(-43, 0, 0), (-43, 5, 0), (-43, 0, 5), (-43, 0, 1), (-43, 5, 1), (-43, 5, 5), (-43, 10, 0), (-43, 0, 10),
         (-43, 20, 0), (-43, 0, 20), (-5, 5, 1), (-20, 5, 1), (-80, 5, 1), (-200, 0, 0), (-200, 5, 0)]


def cargas_do_caso(nd: float, mx: float, my: float) -> list[tuple[float, float, float]]:
    """(dx, dy, FZ para baixo em kN) das quatro pontas, para Nd (compressão +) e os dois momentos de cálculo no topo."""
    f = (nd / GF - PP) / 4
    ex, ey = mx / GF / (2 * BRACO), my / GF / (2 * BRACO)
    return [(BRACO, 0.0, f + ex), (-BRACO, 0.0, f - ex), (0.0, BRACO, f + ey), (0.0, -BRACO, f - ey)]


def projeto() -> Projeto:
    fund = Pavimento("Fundação", 0.0, 0.0, "Fundação")
    piso = Pavimento("Piso 1", 3.0, 3.0, "Tipo")
    e = Edificio(NOME, "Residencial", pavimentos=[fund, piso])
    for k, caso in enumerate([*CASOS, None]):
        x, y = k % POR_LINHA * PASSO, k // POR_LINHA * PASSO
        p = Pilar(f"P{k + 1}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=piso.id)
        p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
        sincronizar_lances(e, p)
        for lc in p.lances:
            lc.b, lc.h = (B, H) if caso else (0.60, 0.60)
        e.pilares.append(p)
        for a, b in (((x - PONTA, y), (x + PONTA, y)), ((x, y - PONTA), (x, y + PONTA))):
            piso.vigas.append(Viga(f"V{len(piso.vigas) + 1}", b=0.19, h=0.50, pontos=[a, b]))
        for dx, dy, fz in cargas_do_caso(*caso) if caso else [(BRACO, 0, 300), (-BRACO, 0, 300)]:
            piso.cargas_pontuais.append(CargaPontual(f"C{len(piso.cargas_pontuais) + 1}", pontos=[(x + dx, y + dy)],
                                                     permanente=[0.0, 0.0, fz, 0.0, 0.0]))
    return Projeto(obra=Obra("Sonda do pilar tracionado (validação TQS)"), edificios=[e])


def main(argv: list[str]) -> int:
    proj = projeto()
    d = ida.pacote(proj.edificios[0], proj)
    with open(argv[1], "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    print(f"Gravado: {argv[1]}; avisos: {d['avisos']}")
    if len(argv) > 2:
        from estructo.modelo import arquivo
        arquivo.salvar(proj, argv[2])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
