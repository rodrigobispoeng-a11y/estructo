"""Capturas da PRE.11e: a prancha de armadura de duas vigas pré-moldadas com capa, uma retangular e uma com mesa em cima.

Uso: python tools/bench/capturar_pre11e.py <pasta de saída> <nome: antes ou depois> (precisa do pdftoppm). Para o «antes», rodar esta
cópia com PYTHONPATH apontando para a árvore anterior à correção.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RAIZ = Path(os.environ.get("ESTRUCTO_RAIZ") or Path(__file__).resolve().parents[2])
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

from PySide6.QtWidgets import QApplication  # noqa: E402
from test_viga_peca_armadura_pre16c import _edificio  # noqa: E402

from estructo.aplicacoes import detalhar  # noqa: E402
from estructo.desenho import saida_folha  # noqa: E402
from estructo.geometria import secoes_pecas as sp  # noqa: E402
from estructo.modelo import elementos as el  # noqa: E402

SEM_DENTE = dict(dente_inicio_c=0.0, dente_inicio_h=0.0, dente_fim_c=0.0, dente_fim_h=0.0)
# largura e altura da viga, dados da peça e da capa, e (permanente, variável) em kN/m
CASOS = {"retangular": (0.30, 0.50, dict(capa_h=0.05, capa_b=0.90, capa_alma_h=0.15), (0.0, 0.0)),
         "mesa-em-cima": (0.80, 0.60, dict(secao_peca=sp.T, capa_h=0.10, capa_b=0.80), (18.0, 9.0))}


def main(pasta: Path, nome: str) -> None:
    app = QApplication.instance() or QApplication([])                # noqa: F841 (as fontes dos desenhos)
    pasta.mkdir(parents=True, exist_ok=True)
    for caso, (b, h, campos, (perm, var)) in CASOS.items():
        p, e = _edificio((0.0, 8.0), b, h, **SEM_DENTE, **campos)
        e.pavimentos[1].vigas[0].cargas += [el.CargaAplicada("Permanente", perm), el.CargaAplicada("Variável", var)]
        docs, avisos = detalhar.gerar(p, e, ("vigas",))
        print(caso, docs[0].aplicacao.get("ligacao"), docs[0].aplicacao.get("pontas"), *avisos, sep="\n  ")
        pdf = Path(tempfile.mkdtemp()) / "v.pdf"
        saida_folha.exportar_pdf_documento(docs[0], pdf)
        subprocess.run(["pdftoppm", "-png", "-singlefile", "-r", "170", str(pdf), str(pasta / f"pre-11e-{caso}-{nome}")], check=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2])
