"""MET.22c: as pranchas metálicas do galpão pequeno com parte das ligações dimensionadas e importadas para o 3D.

QT_QPA_PLATFORM=offscreen python tools/bench/capturar_met22c.py <pasta de saída>

As ligações entram com o resultado gravado, sem a análise: as capturas mostram só o que a prancha escreve."""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]

from capturar_pre11d import png  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402
from test_ligacoes_verificadas_met22c import com_base_e_mezanino  # noqa: E402

from estructo.aplicacoes import metalica_desenho as md  # noqa: E402
from estructo.desenho import etapas_detalhamento as ed  # noqa: E402
from estructo.desenho import gerar_folhas as gf  # noqa: E402
from estructo.desenho import saida_folha  # noqa: E402
from estructo.modelo import comandos as cm  # noqa: E402


def main(pasta: Path) -> None:
    app = QApplication.instance() or QApplication([])      # noqa: F841 — as fontes
    pasta.mkdir(parents=True, exist_ok=True)
    g = com_base_e_mezanino()
    p, e = g.projeto, g.e
    r = ed.estrutura_metalica(p, e)
    print("\n".join(r.avisos))
    cm.aplicar(e, r.diferenca)
    f = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    e.folhas += f.novas
    cm.aplicar(e, f.diferenca)
    print({k: v.no_quadro for k, v in md.montar(e, p.criterios).verificadas.items()})
    tmp = Path(tempfile.mkdtemp())
    for k, x in enumerate(e.folhas, 1):
        saida_folha.exportar_pdf(p, e, x, tmp / "f.pdf", p.criterios_pranchas)
        print(k, x.titulo, x.formato)
        png(tmp / "f.pdf", pasta / f"met22c-folha-{k}.png", 130)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
