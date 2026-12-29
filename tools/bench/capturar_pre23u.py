"""Capturas da PRE.23u: a planta do diafragma da laje π sem capa e a prancha dos painéis com as barras das pontas.

Uso: QT_QPA_PLATFORM=offscreen python tools/bench/capturar_pre23u.py <pasta de saída> (precisa do pdftoppm)
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]

from capturar_pre23 import png  # noqa: E402
from capturar_pre23j import montar  # noqa: E402

from estructo.modelo import Criterio  # noqa: E402


def main(pasta: Path) -> None:
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import detalhar
    from estructo.desenho import saida_folha
    app = QApplication([])
    pasta.mkdir(parents=True, exist_ok=True)
    p, e = montar(v0=25.0, parede=0.80)
    for pav in e.pavimentos[1:]:
        for laje in pav.lajes:
            laje.nervura.capa = 0.0
            for carga in laje.cargas:                             # leve, para sobrar conector para o vento
                carga.valor = 1.0
        for v in pav.vigas:
            v.capa_h, v.capa_b, v.capa_alma_h, v.capa_alma_b = 0.05, 0.60, 0.45, 0.20
    p.criterios.append(Criterio("pre_moldados_pi_conector", 0.30, "edifício", e.id))
    docs, avisos = detalhar.gerar(p, e, ("diafragma", "pecas"))
    print("\n".join(avisos))
    tmp = Path(tempfile.mkdtemp())
    for doc in docs:
        if doc.aplicacao["tipo"] in ("diafragma", "painel_pi"):
            saida_folha.exportar_pdf_documento(doc, tmp / "d.pdf")
            png(tmp / "d.pdf", pasta / f"pre-23u-{doc.nome.split(' - ')[0].replace(' ', '-')}.png", 170)
    del app


if __name__ == "__main__":
    main(Path(sys.argv[1]))
