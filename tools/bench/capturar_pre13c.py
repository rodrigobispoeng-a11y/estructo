"""Capturas da PRE.13c: a armadura do consolo com a barra do pino, a fôrma da viga com os furos e a calculadora com o pino.

Uso: python tools/bench/capturar_pre13c.py <pasta de saída> (precisa do pdftoppm)
"""
from __future__ import annotations

import os
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]

from capturar_pre11d import png  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from estructo.aplicacoes import consolos_do_modelo as cm  # noqa: E402
from estructo.aplicacoes import peca_pre_moldada_desenho as pd  # noqa: E402
from estructo.desenho import saida_folha  # noqa: E402
from estructo_ui.janelas.calculadora_consolo import CalculadoraConsolo  # noqa: E402
from tests.test_consolo_global_p12e1c2 import pre_moldado_continuo  # noqa: E402


def main(pasta: Path) -> None:
    app = QApplication.instance() or QApplication([])
    pasta.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp())
    p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, ((0, 0), (1, 180), (1, 0), (2, 180)))
    e.familias_consolo = [replace(f, comprimento=0.25, h_ponta=0.35, h_misula=0.0) for f in e.familias_consolo]
    v = e.pavimentos[1].vigas[0]
    v.dente_inicio_c = v.dente_fim_c = 0.25
    v.dente_inicio_h = v.dente_fim_h = 0.35
    for c in e.pavimentos[1].consolos:
        c.rebaixo = 0.36
    docs, avisos = cm.documentos(p, e, {})
    print("\n".join(avisos))
    viga = next(d for d in pd.documentos(e, p.criterios) if d.nome.startswith("V"))
    for doc, nome in ((docs[0], "consolo"), (viga, "viga")):
        saida_folha.exportar_pdf_documento(doc, tmp / f"{nome}.pdf")
        png(tmp / f"{nome}.pdf", pasta / f"pre-13c-{nome}.png", 150)
    j = CalculadoraConsolo()
    j.usar_pino.setChecked(True)
    j.calcular()
    j.show()
    app.processEvents()
    j.grab().save(str(pasta / "pre-13c-calculadora.png"))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
