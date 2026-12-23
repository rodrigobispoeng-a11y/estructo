"""CT.4: plantas positiva e negativa da treliçada com blocos de calha (Piso 1 da sonda EST-OP-TRE-BIDIR4), em PDF e PNG
com as penas da folha. Uso: python tools/bench/capturar_ct4.py <saída> [ângulo]"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def desenhar(doc, destino: Path, dpi: int = 200) -> None:
    from estructo.desenho import saida_folha as sf
    pdf = destino.with_suffix(".pdf")
    sf.exportar_pdf_documento(doc, pdf)
    subprocess.run(["pdftoppm", "-png", "-r", str(dpi), "-singlefile", str(pdf), str(destino.with_suffix(""))],
                   check=True)


def main(argv=None) -> int:
    args = list(argv or sys.argv[1:])
    saida, angulo = Path(args[0]), float(args[1]) if len(args) > 1 else 0.0
    saida.mkdir(parents=True, exist_ok=True)
    from estructo.aplicacoes import laje_desenho as ld
    from tests import test_calha_trelicada_ct3 as ct3
    proj, ed, pav, _l2 = ct3._edificio(ct3._item(), angulo)
    docs, avisos = ld.documentos(proj, ed, pavimentos={pav.id})
    for i, doc in enumerate(docs):
        print(i, doc.nome, [(o.ferro.marca, o.ferro.bitola, o.ferro.faixa[3] if o.ferro.faixa else None,
                             o.ferro.comprimento_cm) for o in doc.objetos if o.ferro is not None])
        if any(o.ferro is not None for o in doc.objetos):
            desenhar(doc, saida / f"ct4-{angulo:g}-{i}.png")
    print(avisos)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
