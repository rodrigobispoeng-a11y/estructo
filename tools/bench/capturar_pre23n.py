"""Capturas da PRE.23n: a planta do diafragma da laje alveolar sem capa, a fôrma de um pilar do meio e a janela com capa zero.

Uso: QT_QPA_PLATFORM=offscreen python tools/bench/capturar_pre23n.py <pasta de saída> (precisa do pdftoppm)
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
    from estructo_ui.janelas.paineis_alveolares import JanelaPaineis
    app = QApplication([])
    pasta.mkdir(parents=True, exist_ok=True)
    p, e = montar(v0=40.0, parede=0.80)
    secao = al.secao_por_medidas("LA20", 1.20, 0.20, 6, 0.15, 0.15)
    for pav in e.pavimentos[1:]:
        Historico(p).executar(al.distribuir_nas_lajes(e, [x.id for x in pav.lajes], secao, 0.0, 0.0, al.CriteriosPaineis(ate=al.ENTRADA, apoio=0.18)))
    docs, avisos = detalhar.gerar(p, e, ("diafragma", "pecas"))
    print("\n".join(avisos))
    tmp = Path(tempfile.mkdtemp())
    for doc in docs:
        planta = doc.aplicacao["tipo"] == "diafragma"
        if planta or doc.nome.startswith("P2"):
            saida_folha.exportar_pdf_documento(doc, tmp / "d.pdf")
            png(tmp / "d.pdf", pasta / f"pre-23n-{'planta' if planta else 'forma'}-{doc.nome.split(' - ')[0].replace(' ', '-')}.png", 170)
    janela = JanelaPaineis([], [secao], capa=0.0, criterios=al.CriteriosPaineis(ate=al.ENTRADA, apoio=0.18))
    janela.show()
    app.processEvents()
    janela.grab().save(str(pasta / "pre-23n-janela.png"))
    del app


if __name__ == "__main__":
    main(Path(sys.argv[1]))
