"""VI.11h3 (D-2995): sonda no TQS da área com que ele lança as cargas na nervurada de contorno recortado.

Uma planta com doze nervuradas isoladas (fôrma Atex 610, a cada 10 m), cada uma só com as próprias vigas (15 × 50) e um
pilar 20 × 20 em cada canto. O contorno de fora é 8 × 8 m entre eixos; só muda o recorte:

- L1: sem recorte (referência);
- L2, L3, L4: canto recortado de 2 × 2, 4 × 4 e 4 × 2 m;
- L5, L6, L7: em U, com a boca à direita, de 2 × 2, 4 × 2 e 4 × 4 m (profundidade × largura);
- L8: em U com a boca para cima, 4 × 2 m (a L6 girada);
- L9: abertura de 2 × 2 m no meio, sem vigas em volta;
- L10: pilar de 1,00 × 1,00 m no meio;
- L11: em T, dois cantos de 2 × 4 m;
- L12: a L3 com 0,30 m de recuo a mais numa das pernas (degrau pequeno).

O que ler: a acidental e a permanente lançadas e o volume no GREFOR.LST (`tools/bench/area_lancada_nervurada_tqs.py`).
Uso: python -m tools.sonda_nervurada_recortada_tqs ida.json [projeto.estr]
"""
from __future__ import annotations

import json
import sys
from dataclasses import replace

from estructo.geometria.solidos import contorno_do_pilar, faixa_viga
from estructo.modelo import Edificio, Obra, Pavimento, Projeto
from estructo.modelo.elementos import Abertura, CargaAplicada, Laje, NervuraLaje, Pilar, Viga, sincronizar_lances
from estructo.modelo.enchimentos import CriteriosDistribuicao, distribuir
from estructo.tqs import ida
from tools.obra_padrao_comum import TF
from tools.obra_padrao_tqs import CAPA_ATEX, FORMA_ATEX

NOME = "SONDA NERV"                           # no TQS: EST-SONDA-NERV
L, PASSO, POR_LINHA = 8.0, 10.0, 4
PERMANENTE, ACIDENTAL = 0.10, 0.30            # tf/m²
CONTORNOS = {
    1: [(0, 0), (8, 0), (8, 8), (0, 8)],
    2: [(0, 0), (8, 0), (8, 6), (6, 6), (6, 8), (0, 8)],
    3: [(0, 0), (8, 0), (8, 4), (4, 4), (4, 8), (0, 8)],
    4: [(0, 0), (8, 0), (8, 6), (4, 6), (4, 8), (0, 8)],
    5: [(0, 0), (8, 0), (8, 3), (6, 3), (6, 5), (8, 5), (8, 8), (0, 8)],
    6: [(0, 0), (8, 0), (8, 3), (4, 3), (4, 5), (8, 5), (8, 8), (0, 8)],
    7: [(0, 0), (8, 0), (8, 2), (4, 2), (4, 6), (8, 6), (8, 8), (0, 8)],
    8: [(0, 0), (8, 0), (8, 8), (5, 8), (5, 4), (3, 4), (3, 8), (0, 8)],
    9: [(0, 0), (8, 0), (8, 8), (0, 8)],
    10: [(0, 0), (8, 0), (8, 8), (0, 8)],
    11: [(2, 0), (6, 0), (6, 4), (8, 4), (8, 8), (0, 8), (0, 4), (2, 4)],
    12: [(0, 0), (8, 0), (8, 4), (4, 4), (4, 7), (3.7, 7), (3.7, 8), (0, 8)],
}


def projeto() -> Projeto:
    fund = Pavimento("Fundação", 0.0, 0.0, "Fundação")
    piso = Pavimento("Piso 1", 3.0, 3.0, "Tipo")
    e = Edificio(NOME, "Residencial", pavimentos=[fund, piso])
    for k, local in CONTORNOS.items():
        ox, oy = (k - 1) % POR_LINHA * PASSO, (k - 1) // POR_LINHA * PASSO
        c = [(ox + x, oy + y) for x, y in local]
        cantos = [(x, y, 0.20) for x, y in c] + ([(ox + 4.0, oy + 4.0, 1.0)] if k == 10 else [])
        pilares = []
        for x, y, b in cantos:
            p = Pilar(f"P{len(e.pilares) + 1}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=piso.id)
            p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
            sincronizar_lances(e, p)
            for lc in p.lances:
                lc.b = lc.h = b
            e.pilares.append(p)
            pilares += [contorno_do_pilar(p, lc) for lc in p.lances if lc.pavimento_id == piso.id]
        vigas = []
        for a, b in zip(c, c[1:] + c[:1]):
            piso.vigas.append(Viga(f"V{len(piso.vigas) + 1}", b=0.15, h=0.50, pontos=[a, b]))
            vigas.append(faixa_viga(a, b, 0.15))
        furo = [(ox + x, oy + y) for x, y in ((3, 3), (5, 3), (5, 5), (3, 5))] if k == 9 else None
        vazios = distribuir(c, FORMA_ATEX, 0.0, CriteriosDistribuicao(afastamento_borda=0.05), furos=[furo] if furo else [],
                            vigas=vigas, pilares=pilares)
        laje = Laje(f"L{k}", contorno=c, espessura=CAPA_ATEX + FORMA_ATEX.altura)
        laje.tipo = "Nervurada"
        laje.nervura = NervuraLaje(replace(FORMA_ATEX), CAPA_ATEX, 0.0, 0.0, vazios)
        laje.cargas += [CargaAplicada("Permanente", PERMANENTE * TF), CargaAplicada("Variável", ACIDENTAL * TF)]
        piso.lajes.append(laje)
        if furo:
            piso.aberturas.append(Abertura("F1", laje_id=laje.id, contorno=furo))
    return Projeto(obra=Obra("Sonda da nervurada recortada (validação TQS)"), edificios=[e])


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
