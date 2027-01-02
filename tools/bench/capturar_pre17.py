"""PRE.17: capturas das plantas de montagem, do relatório das peças e da planilha delas no edifício de duas regiões da PRE.9b.

Uso: QT_QPA_PLATFORM=offscreen python tools/bench/capturar_pre17.py <pasta> [quantas plantas] [eixos]
"""
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]

from capturar_pre9b import edificio
from capturar_pre23 import png


def main(pasta: Path, quantas: int = 99) -> None:
    from PySide6.QtWidgets import QApplication, QTextBrowser

    from estructo import relatorios_resultados as rr
    from estructo.aplicacoes import detalhar
    from estructo.aplicacoes import planilha_pecas as pp
    from estructo.desenho import saida_folha
    app = QApplication([])
    pasta.mkdir(parents=True, exist_ok=True)
    pdf = Path(tempfile.mkdtemp()) / "d.pdf"
    projeto, e = edificio()
    if "eixos" in sys.argv:
        from estructo.modelo import elementos as el
        e.eixos = [el.Eixo(n, pontos=[(x, -1.0), (x, 29.0)]) for n, x in zip("ABC", (0.0, 8.0, 16.0))]
        e.eixos += [el.Eixo(str(k), pontos=[(-1.0, y), (17.0, y)]) for k, y in enumerate((0.0, 7.0, 14.0, 21.0, 28.0), 1)]
    for k, doc in enumerate(detalhar._montagem_das_pecas(projeto, e), 1):
        print(k, doc.nome, {c: v for c, v in doc.aplicacao.items() if c not in ("elementos", "objetos")})
        if k <= quantas:
            saida_folha.exportar_pdf_documento(doc, pdf)
            png(pdf, pasta / f"pre-17-{k:02d}.png", 130)
    ctx = rr.Contexto(e, None, projeto=projeto)
    tela = QTextBrowser()
    tela.setHtml(rr.pagina("pecas", ctx))
    tela.resize(1200, 1500)
    tela.show()
    app.processEvents()
    tela.grab().save(str(pasta / "pre-17-relatorio.png"))
    print(pp.gravar(ctx, pasta / "pecas.xlsx", projeto.obra.nome))


if __name__ == "__main__":
    main(Path(sys.argv[1]), *map(int, sys.argv[2:3]))
