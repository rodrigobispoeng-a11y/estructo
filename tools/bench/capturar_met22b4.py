"""MET.22b4: a página «Perfis de aço» com as chapas de nó dos contraventamentos e a conta de uma delas, no galpão da MET.21b.
`forca`: multiplica a normal dos contraventamentos, para ver a chapa que não atende na Central de avisos.

QT_QPA_PLATFORM=offscreen python tools/bench/capturar_met22b4.py <pasta de saída> [forca]"""
import os
import sys
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]

from capturar_met21b import galpao  # noqa: E402
from PySide6.QtCore import QSizeF  # noqa: E402
from PySide6.QtGui import QImage, QPainter, QTextDocument  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from estructo.aco import relatorio as rl  # noqa: E402
from estructo.aco import verificacao_edificio as ve  # noqa: E402
from estructo.aplicacoes.pilares_do_modelo import portico_resolvido  # noqa: E402


def imagem(html: str, destino: Path, largura: int = 1000) -> None:
    d = QTextDocument()
    d.setHtml(html)
    d.setPageSize(QSizeF(largura, 1e6))
    alto = int(d.documentLayout().documentSize().height()) + 20
    i = QImage(2 * largura, 2 * min(alto, 6000), QImage.Format.Format_RGB32)
    i.fill(0xFFFFFFFF)
    p = QPainter(i)
    p.scale(2, 2)
    d.drawContents(p)
    p.end()
    i.save(str(destino))


def main(pasta: Path, forca: float) -> None:
    app = QApplication.instance() or QApplication([])      # noqa: F841 — as fontes
    pasta.mkdir(parents=True, exist_ok=True)
    p, e = galpao()
    antes = ve.Verificador._esforcos
    ve.Verificador._esforcos = lambda s, k, *a, **q: antes(s, k, *a, **q) * (forca if s.pecas[k].tipo == "Contraventamento" else 1)
    r = ve.verificar(p, e, portico_resolvido(p, e, "perfis de aço"))
    ctx = SimpleNamespace(resultado=SimpleNamespace(metalicas=r), projeto=p, edificio=e)
    print(rl.mensagem(r), *(a.mensagem for a in rl.avisos_dos_perfis(p, e, r)), sep="\n")
    imagem(rl.pagina(ctx), pasta / "relatorio.png")
    imagem(rl.pagina_do_elemento(ctx, r.chapas[-1].elemento_id), pasta / "elemento.png")


if __name__ == "__main__":
    main(Path(sys.argv[1]), float(sys.argv[2]) if len(sys.argv) > 2 else 1.0)
