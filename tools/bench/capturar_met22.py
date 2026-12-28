"""MET.22: as folhas da estrutura metálica do galpão exemplo (o da MET.21b, ou `tesoura`: com tesouras, terças e contraventamentos).

QT_QPA_PLATFORM=offscreen python tools/bench/capturar_met22.py <pasta de saída> [tesoura]"""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]

from capturar_met21b import galpao  # noqa: E402
from capturar_pre11d import png  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from estructo.desenho import etapas_detalhamento as ed  # noqa: E402
from estructo.desenho import gerar_folhas as gf  # noqa: E402
from estructo.desenho import saida_folha  # noqa: E402
from estructo.modelo import comandos as cm  # noqa: E402


def main(pasta: Path, tesoura: bool) -> None:
    app = QApplication.instance() or QApplication([])      # noqa: F841 — as fontes
    pasta.mkdir(parents=True, exist_ok=True)
    if tesoura:
        from tests.test_macros_metalicas_met20d import _completo
        p, e, *_ = _completo(alma="Automática")
    else:
        p, e = galpao()
    r = ed.estrutura_metalica(p, e)
    print("\n".join(r.avisos))
    cm.aplicar(e, r.diferenca)
    g = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    print("\n".join(g.resumo), "não couberam:", g.nao_couberam)
    e.folhas += g.novas
    cm.aplicar(e, g.diferenca)
    tmp = Path(tempfile.mkdtemp())
    for k, f in enumerate(e.folhas, 1):
        saida_folha.exportar_pdf(p, e, f, tmp / "f.pdf", p.criterios_pranchas)
        nome = f"MET22-{'tesoura-' if tesoura else ''}{k:02d}"
        print(nome, f.titulo, f.formato)
        png(tmp / "f.pdf", pasta / f"{nome}.png", 100)


if __name__ == "__main__":
    main(Path(sys.argv[1]), "tesoura" in sys.argv[2:])
