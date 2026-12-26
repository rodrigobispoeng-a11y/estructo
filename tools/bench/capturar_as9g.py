"""AS.9g: capturas da viga mista: painel da macro, verificação das vigas, pinos no 3D, prancha e relatório.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as9g.py <pasta de saída>"""
import os
import sys


def piso():
    """Mezanino de 12 × 15 m: vigas principais a cada 5 m e secundárias articuladas a cada 3 m, com MF-75 e pinos nas três áreas."""
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import elementos as el
    from tests.test_macros_metalicas_met20d import H, _galpao, _por
    from tests.test_viga_mista_as9g import ARTICULADA
    p, e = _galpao()
    c = e.pavimentos[-1]
    for y in (0.0, 5.0, 10.0, 15.0):
        c.vigas.append(el.Viga(nome=f"V{len(c.vigas) + 1}", pontos=[(0.0, y), (12.0, y)], perfil="W 460 × 52,0"))
    for k, y in enumerate((0.0, 5.0, 10.0)):
        for x in (3.0, 6.0, 9.0):
            c.vigas.append(el.Viga(nome=f"V{len(c.vigas) + 1}", pontos=[(x, y), (x, y + 5.0)], perfil="W 200 × 15,0" if k == 2 else "W 310 × 28,3",
                                   articulacoes=[dict(a) for a in ARTICULADA]))
        _por(e, cj.AREA, [(-0.2, y, H), (12.2, y, H), (12.2, y + 5, H), (-0.2, y + 5, H)], normal=(0.0, 0.0, 1.0), espessura="0,95 mm",
             sentido=cj.HORIZONTAL_DA_VISTA, viga_mista=True)
    return p, e


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from types import SimpleNamespace

    from PySide6.QtWidgets import QApplication, QTextBrowser

    from estructo.aco import relatorio as ra
    from estructo.aplicacoes import metalica_desenho as md
    from estructo.desenho import saida_folha
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.laje_mista import JanelaLajeMista
    from estructo_ui.janelas.lista_chapas import ListaChapas
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.janela import JanelaVista3D
    from tests.test_macros_metalicas_met20d import H
    from tests.test_verificacao_metalica_met21 import _verificar
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome):
        for _ in range(60):
            app.processEvents()
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"AS.9g-{nome}.png"))
    projeto, ed = piso()
    doc = next(d for d in md.documentos(ed, projeto.criterios)[0] if d.nome == "Vigas mistas")
    saida_folha.exportar_pdf_documento(doc, os.path.join(saida, "AS.9g-prancha.pdf"))
    r = _verificar(projeto, ed)
    t = QTextBrowser()
    t.resize(1200, 900)
    t.setHtml(ra._mistas(r)[0] + "".join(ra._mistas(r)[1:]) + ra.pagina_do_elemento(SimpleNamespace(projeto=projeto, edificio=ed, resultado=SimpleNamespace(metalicas=r)),
              next(p.elemento_id for p in r.perfis if p.costura)))
    t.show()
    foto(t, "relatorio")
    t.hide()
    w = JanelaLajeMista(projeto, ed, lambda _novo: None, metalicas=r)
    w.abas.setCurrentIndex(1)
    w.show()
    foto(w, "vigas")
    w.hide()
    w = ListaChapas(ed)
    w.show()
    foto(w, "lista")
    w.hide()
    v3 = JanelaVista3D(ed)
    v3.resize(1600, 900)
    v3.show()
    camera = v3.vista.renderer.ren.GetActiveCamera()
    for _ in range(60):
        app.processEvents()
    alvo = (6.0, 5.0, H)
    camera.SetFocalPoint(*alvo)
    camera.SetPosition(alvo[0] - 5.0, alvo[1] - 7.0, alvo[2] + 5.0)
    camera.SetParallelScale(1.1)
    v3.vista.renderer.ren.ResetCameraClippingRange()
    v3.vista.desenhar_agora()
    foto(v3, "3d")
    v3.hide()
    j = JanelaPrincipal()
    j.resize(1760, 1050)
    j.show()
    j.definir_projeto(projeto)
    v = j.abrir_macro_metalica(cj.AREA)
    v.resize(1750, 1000)
    v.abrir_vista(next(x for x in v.vistas if x.nome == "Cobertura"))
    v.abrir_macro(ed.conjuntos_metalicos[0].id)
    barra = v.painel.rolagem.verticalScrollBar()
    for _ in range(20):
        app.processEvents()
    barra.setValue(barra.maximum())
    foto(v, "macro")
    sys.stdout.flush()
    os._exit(0)
