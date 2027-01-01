"""MET.37g: a folha da treliça com as presilhas entre as cantoneiras de costas e a com as chapas nas abas, e o quadro das chapas de nó no relatório da verificação.

QT_QPA_PLATFORM=offscreen python tools/bench/capturar_met37g.py <pasta de saída>"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]

from capturar_pre11d import png  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from estructo.aplicacoes import metalica_desenho as md  # noqa: E402
from estructo.desenho import saida_folha  # noqa: E402
from estructo.modelo import conjuntos_metalicos as cj  # noqa: E402
from tests.test_macros_metalicas_met20d import _completo  # noqa: E402

BANZO = "U 200 × 75 × 4,75"           # o de fábrica, U 150 × 60 × 3,00, não passa na verificação deste galpão


def main(pasta: Path) -> None:
    app = QApplication.instance() or QApplication([])      # noqa: F841 — as fontes
    pasta.mkdir(parents=True, exist_ok=True)
    for nome, cantoneiras in (("1-de-costas-com-presilhas", cj.DUAS_DE_COSTAS), ("2-chapas-nas-abas", cj.DUAS_NAS_ABAS)):
        p, e, *_ = _completo(alma=cj.AUTOMATICA, inferior=cj.PARALELO, altura=0.7, banzo_superior=BANZO, banzo_inferior=BANZO, perfil_apoio=cj.IGUAL_AO_BANZO, cantoneiras=cantoneiras)
        for d in md.documentos(e, p.criterios)[0]:
            if str(d.aplicacao.get("marca", "")).startswith("TS"):
                saida_folha.exportar_pdf_documento(d, pasta / f"{nome}.pdf")
                png(pasta / f"{nome}.pdf", pasta / f"{nome}.png", 150)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
