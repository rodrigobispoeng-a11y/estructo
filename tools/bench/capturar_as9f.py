"""AS.9f: capturas da laje de steel deck: painel da macro com a carga, verificação, catálogo do fabricante e relatório.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as9f.py <pasta de saída>

A tabela de cargas da captura é inventada, só para mostrar a tela."""
import os
import sys
from dataclasses import replace


def piso():
    """Galpão de 12 × 15 m com vigas a cada 3 m; três áreas de 5 m: uma com a chapa certa, uma sem dado e uma com vãos de 6 m sem escora."""
    from estructo.modelo import catalogo_steel_deck as ct
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import elementos as el
    from tests.test_macros_metalicas_met20d import H, _galpao, _por
    p, e = _galpao()
    cobertura = e.pavimentos[-1]
    for y in (0.0, 5.0, 10.0, 15.0):
        cobertura.vigas.append(el.Viga(nome=f"V{len(cobertura.vigas) + 1}", pontos=[(0.0, y), (12.0, y)], perfil="W 310 × 38,7"))
    for x, y1 in ((3.0, 10.0), (6.0, 15.0), (9.0, 10.0)):
        cobertura.vigas.append(el.Viga(nome=f"V{len(cobertura.vigas) + 1}", pontos=[(x, y) for y in (0.0, 5.0, 10.0, 15.0) if y <= y1], perfil="W 200 × 15,0"))
    for k, espessura in enumerate(("0,95 mm", "0,80 mm", "0,95 mm")):
        y0, y1 = 5.0 * k, 5.0 * (k + 1)
        _por(e, cj.AREA, [(0.0, y0, H), (12.0, y0, H), (12.0, y1, H), (0.0, y1, H)], normal=(0.0, 0.0, 1.0), espessura=espessura,
             sentido=cj.HORIZONTAL_DA_VISTA)
    tabela = tuple((h, v, q) for h, qs in ((0.14, (9.0, 6.5, 4.5, 3.0)), (0.15, (9.8, 7.0, 5.0, 3.4))) for v, q in zip((2.5, 3.0, 3.5, 4.0), qs))
    e.catalogo_steel_deck = ct.com_mudanca(e, "MF-75", "0,95 mm", replace(ct.DE_FABRICA["MF-75", "0,95 mm"], tabela=tabela))
    return p, e


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from types import SimpleNamespace

    from PySide6.QtWidgets import QApplication, QTextBrowser

    from estructo.aco import relatorio as ra
    from estructo.aco.verificacao_edificio import ResultadoMetalicas
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.laje_mista import JanelaLajeMista
    from estructo_ui.tema.qt import aplicar_tema
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome):
        for _ in range(60):
            app.processEvents()
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"AS.9f-{nome}.png"))
    projeto, ed = piso()
    j = JanelaPrincipal()
    j.resize(1760, 1050)
    j.show()
    j.definir_projeto(projeto)
    v = j.abrir_macro_metalica(cj.AREA)
    v.resize(1750, 1000)
    v.abrir_vista(next(x for x in v.vistas if x.nome == "Cobertura"))
    v.abrir_macro(ed.conjuntos_metalicos[0].id)
    foto(v, "macro-em-cima")
    barra = v.painel.rolagem.verticalScrollBar()
    barra.setValue(barra.maximum())
    foto(v, "macro")
    v.hide()
    w = JanelaLajeMista(projeto, ed, lambda _novo: None)
    w.show()
    foto(w, "verificacao")
    w.areas.setCurrentCell(2, 0)
    foto(w, "nao-atende")
    w.abas.setCurrentIndex(2)
    foto(w, "catalogo")
    w.hide()
    t = QTextBrowser()
    t.resize(1060, 900)
    t.setHtml(ra.pagina(SimpleNamespace(projeto=projeto, edificio=ed, resultado=SimpleNamespace(metalicas=ResultadoMetalicas()))))
    t.show()
    foto(t, "relatorio")
    sys.stdout.flush()
    os._exit(0)
