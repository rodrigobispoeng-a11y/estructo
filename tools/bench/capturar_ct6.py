"""CT.6: plantas positiva e negativa da treliçada com blocos de calha e um shaft de 1 × 1 m na L1 (cada nervura transversal
com a armadura dela), em PDF e PNG com as penas da folha. Uso: python tools/bench/capturar_ct6.py <saída> [x0 y0 x1 y1 do shaft, m]"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

SHAFT = [(2.0, 2.0), (3.0, 2.0), (3.0, 3.0), (2.0, 3.0)]


def main(argv=None) -> int:
    args = list(argv or sys.argv[1:])
    saida = Path(args[0])
    shaft = SHAFT
    if len(args) == 5:
        x0, y0, x1, y1 = map(float, args[1:])
        shaft = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    saida.mkdir(parents=True, exist_ok=True)
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.modelo import comandos as cm
    from estructo.modelo import elementos as el
    from estructo.modelo import enchimentos as en
    from tests import test_calha_trelicada_ct3 as ct3
    from tools.bench.capturar_ct4 import desenhar
    proj, ed, pav, _l2 = ct3._edificio(ct3._item())
    l1 = next(x for x in pav.lajes if x.nome == "L1")
    pav.aberturas.append(el.Abertura("A1", laje_id=l1.id, contorno=shaft))
    cm.Historico(proj).executar(en.distribuir_nas_lajes(ed, [l1.id], ct3._item(), 0.04, 0.0, en.CriteriosDistribuicao()))
    docs, avisos = ld.documentos(proj, ed, pavimentos={pav.id})
    for i, doc in enumerate(docs):
        ferros = [o.ferro for o in doc.objetos if o.ferro is not None]
        kg = sum(f.comprimento_cm / 100 * (f.grupos or 1) * (f.faixa[3] if f.faixa else 1) * f.bitola ** 2 * 0.006165
                 for f in ferros if f.por_nervura)
        print(i, doc.nome, f"{len(ferros)} ferros; barras por nervura: {kg:.1f} kg")
        if ferros:
            desenhar(doc, saida / f"ct6-{i}.png")
    print(*avisos, sep="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
