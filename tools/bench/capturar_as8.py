"""Capturas da AS.8 (listas, lotes e busca das peças de aço): python tools/bench/capturar_as8.py <pasta>, com QT_SCALE_FACTOR=2 para a mensagem."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def main(pasta: str) -> None:
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from capturar_met25 import montar

    from estructo.modelo.lotes_aco import CondicaoDeBusca
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    p, e, h, _v = montar()

    def gravar(w, nome: str) -> None:
        for _ in range(4):
            app.processEvents()
        w.grab().save(str(saida / f"{nome}.png"))

    def executar(d) -> bool:
        h.executar(d)
        return True
    v = JanelaVistaTrabalho(p, e, executar)
    v.resize(1280, 760)
    v.show()
    v.abrir_3d()
    j = v.abrir_listas_do_aco()
    j.resize(1180, 600)
    # os pilares do eixo da frente no lote 1, fase 1; as vigas do mezanino no lote 2, fase 1
    for quais, lote in ((("P1", "P2", "P3"), "Lote 1"), (("V1", "V2"), "Lote 2")):
        j._marcar(lambda x, q=quais: x.nome in q and x.pavimento != ("Cobertura" if x.funcao == "Viga" else ""))  # noqa: SLF001
        for campo, texto in (("lote", lote), ("fase", "Fase 1")):
            j.campos[campo][0].setEditText(texto)
            j.definir(campo)
    j.escolher([])
    gravar(j, "as8-1-lista")
    j.adicionar(CondicaoDeBusca("Peça", "é", "Viga"))
    j.adicionar(CondicaoDeBusca("Pavimento", "é", "Mezanino"))
    j._mudou_a_busca()  # noqa: SLF001
    j.pedir_nome = lambda _n: "Vigas do mezanino"
    j.salvar()
    j.abrir_busca("Vigas do mezanino")
    gravar(j, "as8-2-busca")
    j.escolher([x.id for x in e.pavimentos[1].vigas[:1]] + [e.pilares[0].id])
    j.mostrar_no_3d()
    gravar(v, "as8-3-centro-no-3d")
    j.abrir_busca("")
    j.pedir_caminho = lambda _n: str(saida / "lista-de-material-exemplo.xlsx")
    j.gravar()
    j.close()
    v.close()


if __name__ == "__main__":
    main(sys.argv[1])
