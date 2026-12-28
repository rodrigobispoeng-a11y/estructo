"""MET.22b: as folhas do galpão exemplo com as chapas de nó dos contraventamentos e as tesouras cortadas; `chapas`: com chapa de nó em todos os
nós das tesouras, com os banzos de pé; MET.22b2: `k` e `x`, tesouras de banzos paralelos com esses treliçados, e `tubo`, o galpão da MET.21b com contraventamentos em tubo;
`seis`: com seis chumbadores por base (MET.20r).

QT_QPA_PLATFORM=offscreen python tools/bench/capturar_met22b.py <pasta de saída> [chapas] [seis] [k|x|tubo]"""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]

from capturar_pre11d import png  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from estructo.aco import nos_tipicos as nt  # noqa: E402
from estructo.modelo import Criterio  # noqa: E402
from estructo.desenho import etapas_detalhamento as ed  # noqa: E402
from estructo.desenho import gerar_folhas as gf  # noqa: E402
from estructo.desenho import saida_folha  # noqa: E402
from estructo.modelo import comandos as cm  # noqa: E402
from estructo.modelo import conjuntos_metalicos as cj  # noqa: E402
from tests.test_macros_metalicas_met20d import _completo, _galpao, _tesoura  # noqa: E402


def obra(qual: str, chapas: bool = False):
    if qual in ("k", "x"):
        p, e = _galpao()
        _tesoura(e, contorno=cj.PARALELOS, trelicado=qual.upper(), altura=1.2)
        return p, e
    if qual == "tubo":
        from capturar_met21b import galpao
        return galpao()
    p, e, *_ = _completo(alma="De pé" if chapas else cj.AUTOMATICA)
    return p, e


def main(pasta: Path, chapas: bool, qual: str = "", seis: bool = False) -> None:
    app = QApplication.instance() or QApplication([])      # noqa: F841 — as fontes
    pasta.mkdir(parents=True, exist_ok=True)
    p, e = obra(qual, chapas)
    if chapas:
        p.criterios[:] = [c for c in p.criterios if c.chave != "metalicas_detalhe_no_trelica"] + [Criterio("metalicas_detalhe_no_trelica", nt.EM_TODOS, "edifício", e.id)]
    if seis:
        p.criterios[:] = [c for c in p.criterios if c.chave != "metalicas_detalhe_chumbadores"] + [Criterio("metalicas_detalhe_chumbadores", "6", "edifício", e.id)]
    cm.aplicar(e, ed.estrutura_metalica(p, e).diferenca)
    g = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    print("\n".join(g.resumo), "não couberam:", g.nao_couberam)
    e.folhas += g.novas
    cm.aplicar(e, g.diferenca)
    tmp = Path(tempfile.mkdtemp())
    for k, f in enumerate(e.folhas, 1):
        saida_folha.exportar_pdf(p, e, f, tmp / "f.pdf", p.criterios_pranchas)
        nome = f"met22b-{qual + '-' if qual else ''}{'chapas-' if chapas else ''}{'seis-' if seis else ''}{k:02d}"
        print(nome, f.titulo)
        png(tmp / "f.pdf", pasta / f"{nome}.png", 110)


if __name__ == "__main__":
    main(Path(sys.argv[1]), "chapas" in sys.argv[2:], next((a for a in sys.argv[2:] if a not in ("chapas", "seis")), ""), "seis" in sys.argv[2:])
