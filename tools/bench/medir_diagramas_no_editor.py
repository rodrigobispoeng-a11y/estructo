"""Mede o editor da viga com e sem os diagramas embaixo (V.8a): a edição, até o painel pintado, e o zoom.

    QT_QPA_PLATFORM=offscreen python tools/bench/medir_diagramas_no_editor.py [combinações]

Com um número, as combinações do caso são repetidas até ele (obra real: 30 ou mais)."""
import dataclasses as dc
import pathlib
import statistics
import sys
import time

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

from PySide6.QtCore import QPointF  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402


def medir(f, n=25) -> str:
    t = []
    for _ in range(n + 3):
        ini = time.perf_counter()
        f()
        t.append((time.perf_counter() - ini) * 1e3)
    return f"{statistics.median(t[3:]):.1f} ms (máx. {max(t[3:]):.1f})"


def com_combinacoes(dados, n: int):
    dados.combinacoes = [(f"ELU{i + 1}", "ELU") for i in range(n)]
    for g in dados.grandezas.values():
        if g.curvas:
            c = g.curvas[0]
            g.curvas = [dc.replace(c, combinacao=f"ELU{i + 1}", valores=tuple(v * (1 - 0.01 * i) for v in c.valores)) for i in range(n)]
    return dados


def main() -> None:
    app = QApplication([])
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from estructo_ui.janela_principal import JanelaPrincipal
    from test_fatia_viga_continua import caso
    principal = JanelaPrincipal()
    proj, ed, ter = caso(q=45.0)[:3]
    principal.definir_projeto(proj)
    principal.pavimento_atual = ter.id
    principal._edificio_de_trabalho = lambda: ed
    principal.dimensionar_vigas(mostrar=False)
    principal.detalhar_elementos(("vigas",))
    doc = next(d for d in ed.documentos if d.tipo == "armadura_viga")
    dados, aviso = principal.esforcos_para_o_editor(ed, doc.aplicacao["viga_id"])
    if len(sys.argv) > 1:
        dados = com_combinacoes(dados, int(sys.argv[1]))
    w = JanelaDocumentoProjeto(doc, principal, projeto=proj, edificio=ed)
    w.esforcos_da_viga = lambda _viga: (dados, aviso)
    w.show()
    w.showNormal()
    w.resize(1600, 1000)
    QTest.qWait(300)
    passo = [0]

    def zoom():
        passo[0] += 1
        w.vista.zoom_em(QPointF(600, 150), 1.1 if passo[0] % 2 else 1 / 1.1)
        app.processEvents()

    def editar():
        w.vista.documentoMudou.emit()
        app.processEvents()
    for titulo in ("fechados", "abertos"):
        if titulo == "abertos":
            w.alternar_diagramas_da_viga()
            QTest.qWait(300)
        print(f"{len(dados.combinacoes)} combinações, diagramas {titulo}: edição {medir(editar)}; zoom {medir(zoom)}", flush=True)


if __name__ == "__main__":
    main()
