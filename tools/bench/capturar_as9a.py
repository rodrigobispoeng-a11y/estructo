"""AS.9a: capturas das telhas e dos painéis na vista de trabalho, no 3D e na lista de chapas.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as9a.py <pasta de saída>"""
import os
import sys


def galpao():
    """O galpão da MET.20h coberto e fechado: telha 40/980 no telhado e nas laterais, Isofachada nos oitões e um mezanino de steel deck."""
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import produtos_fechamento as pr
    from tests.test_macros_metalicas_met20d import _por
    from tools.bench.capturar_met20h import galpao as aberto
    p, e = aberto()
    por_nome = {c.nome: c for c in e.conjuntos_metalicos}
    base = {n: list(por_nome[n].barras.values()) for n in ("TR1", "FE1", "FE2")}
    longarinas = {b.id for b in e.barras_metalicas if b.funcao == "Longarina"}
    _por(e, cj.COBRIR, base=base["TR1"])
    _por(e, cj.REVESTIR, base=[i for i in base["FE1"] if i in longarinas])
    _por(e, cj.REVESTIR, base=[i for i in base["FE2"] if i in longarinas], linha=pr.ISOTERMICO, produto="Isofachada 1100", espessura="50 mm")
    return p, e


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtWidgets import QApplication

    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.lista_chapas import ListaChapas
    from estructo_ui.tema.qt import aplicar_tema
    from tests.test_macros_metalicas_met20d import _por
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome):
        for _ in range(60):
            app.processEvents()
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"AS.9a-{nome}.png"))
    projeto, ed = galpao()
    j = JanelaPrincipal()
    j.resize(1760, 1050)
    j.show()
    j.definir_projeto(projeto)
    foto(j, "janela")
    w = j.abrir_macro_metalica(cj.REVESTIR)
    w.resize(1750, 950)
    por_nome = {c.nome: c for c in ed.conjuntos_metalicos}
    for nome, pilares, arquivo in (("TP1", ("P1", "P7"), "parede-lateral"), ("TP2", ("P1", "P2"), "oitao")):
        w.abrir_vista(next(v for v in w.vistas if v.nome.startswith("Pilares") and set(pilares) <= set(v.nome.replace(",", " ").split())))
        w.abrir_macro(por_nome[nome].id)
        foto(w, arquivo)
    piso = _por(ed, cj.AREA, [(0.0, 0.0, 6.0), (12.0, 0.0, 6.0), (12.0, 15.0, 6.0), (0.0, 15.0, 6.0)], normal=(0.0, 0.0, 1.0))
    w.recarregar()
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Cobertura"))
    w.abrir_macro(piso.id)
    foto(w, "steel-deck")
    w.hide()
    lista = ListaChapas(ed)
    lista.show()
    foto(lista, "lista")
    sys.stdout.flush()
    os._exit(0)
