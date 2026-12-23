"""CT.7 (D-2544, D-2545): sonda no TQS da treliçada com blocos de calha transversal e shaft.

O modelo pequeno de lajes (`tools/obra_padrao_lajes_tqs.py --uni`) com as seis lajes do Piso 1 treliçadas, vigotas em x a
cada 49 cm e o bloco bidirecional H12/40/49 (calha de 4,5 cm), distribuído pelo Estructo. Só muda o shaft:

- L1: sem shaft (referência);
- L2: 1,00 × 1,00 m no meio da laje, com região maciça em volta;
- L3: 1,05 × 1,00 m encostado na viga da ponta das vigotas;
- L4: 0,50 × 1,00 m a 1,0 m do começo das vigotas, dentro do negativo;
- L5: 0,60 × 0,60 m no meio;
- L6: 1,00 × 0,80 m perto da viga paralela às vigotas.

O que ler: no .GRE, quais nervuras transversais continuam ao lado do shaft, onde param e a seção delas; se há região
maciça e com que barras; no FAP, o momento por nervura das vigotas vizinhas (`mnerv`) contra o da barra da grelha.
Uso: python -m tools.sonda_trelicada_shaft_tqs ida.json [projeto.estr]
"""
from __future__ import annotations

import json
import sys

from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo import enchimentos as en
from estructo.tqs import ida
from estructo.tqs.catalogo_lajes import Enchimento
from tools import obra_padrao_lajes_tqs as lajes

# H12/40/49 do ENCHTRE.DAT com a calha de 4,5 cm (D-2541); peso em kN/m³
BLOCO = Enchimento("EPS Bidirecional", "H12/40/49", 0.12, 0.36, 0.40, 0.49, 0.045, 0.018 * 9.80665)
NOME = "OP TRE SHAFT"                         # no TQS: EST-OP-TRE-SHAFT
# laje: (x0, y0, x1, y1) do shaft, m, a partir do canto inferior esquerdo da laje de 5 × 5 m
SHAFTS = {"L2": (2.0, 2.0, 3.0, 3.0), "L3": (3.8, 2.0, 4.85, 3.0), "L4": (1.0, 2.0, 1.5, 3.0),
          "L5": (2.2, 2.2, 2.8, 2.8), "L6": (2.0, 0.8, 3.0, 1.6)}


def projeto():
    proj = lajes.projeto_lajes(uni=True)
    ed = proj.edificios[0]
    ed.nome = NOME
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    for k, laje in enumerate(pav.lajes, start=1):
        if laje.nome not in SHAFTS:
            continue
        x, y = min(q[0] for q in laje.contorno), min(q[1] for q in laje.contorno)
        x0, y0, x1, y1 = SHAFTS[laje.nome]
        pav.aberturas.append(el.Abertura(f"A{k}", laje_id=laje.id, contorno=[
            (x + x0, y + y0), (x + x1, y + y0), (x + x1, y + y1), (x + x0, y + y1)]))
    item = en.item_de_enchimento_tqs(BLOCO, 0.13)
    cm.Historico(proj).executar(en.distribuir_nas_lajes(ed, [x.id for x in pav.lajes], item, 0.04, 0.0,
                                                        en.CriteriosDistribuicao()))
    return proj


def main(argv: list[str]) -> int:
    proj = projeto()
    d = ida.pacote(proj.edificios[0], proj)
    with open(argv[1], "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    print(f"Gravado: {argv[1]}; avisos: {d['avisos']}")
    if len(argv) > 2:
        from estructo.modelo import arquivo
        arquivo.salvar(proj, argv[2])
        print(f"Gravado: {argv[2]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
