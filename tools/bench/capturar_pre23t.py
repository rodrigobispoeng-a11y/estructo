"""Capturas da PRE.23t: a planta do diafragma com as vigas que ligam os pedaços da laje, com capa e sem capa, e a fôrma de um pilar com as bainhas.

Uso: QT_QPA_PLATFORM=offscreen python tools/bench/capturar_pre23t.py <pasta de saída> (precisa do pdftoppm)
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]

from capturar_pre23 import png  # noqa: E402
from capturar_pre23j import montar  # noqa: E402

from estructo.modelo import alveolares as al  # noqa: E402
from estructo.modelo.comandos import Historico  # noqa: E402


def main(pasta: Path) -> None:
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import detalhar
    from estructo.desenho import saida_folha
    app = QApplication([])
    pasta.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp())
    for caso in ("com-capa", "sem-capa"):
        p, e = montar(v0=45.0 if caso == "com-capa" else 30.0, parede=0.80)
        for pav in e.pavimentos[1:]:
            if caso == "sem-capa":
                secao = al.secao_por_medidas("LA20", 1.20, 0.20, 6, 0.15, 0.15)
                Historico(p).executar(al.distribuir_nas_lajes(e, [x.id for x in pav.lajes], secao, 0.0, 0.0, al.CriteriosPaineis(ate=al.ENTRADA, apoio=0.18)))
            del pav.lajes[1]                                    # o vão do meio sem laje
        docs, avisos = detalhar.gerar(p, e, ("diafragma", "pecas"))
        print(caso, *avisos, sep="\n")
        for doc in docs:
            planta = doc.aplicacao["tipo"] == "diafragma"
            if planta or doc.nome.startswith("P2"):
                nome = f"pre-23t-{caso}-{'planta' if planta else 'forma'}-{doc.nome.split(' - ')[0].replace(' ', '-')}"
                saida_folha.exportar_pdf_documento(doc, tmp / "d.pdf")
                png(tmp / "d.pdf", pasta / f"{nome}.png", 170)
    del app


if __name__ == "__main__":
    main(Path(sys.argv[1]))
