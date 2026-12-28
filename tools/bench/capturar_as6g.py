"""AS.6g: capturas em 3D do grampo junto da ligação do requadro e do canto do rodapé do guarda-corpo. Para o «antes», rodar num worktree da main antiga.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as6g.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.getcwd())
    import numpy as np
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QSplitter

    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    from tests.test_abertura_poligonal_as6e import CIRCULO, _piso
    from tests.test_macros_metalicas_met20d import _por
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def grampo():
        p, e, c = _piso(CIRCULO)
        por_id = {x.id: x for x in e.chapas_metalicas}
        perto = lambda q: np.hypot(q.origem[0] - 1.525, q.origem[1] - 1.05) < 0.09
        return p, e, [i for k, i in c.criadas.items() if k == "A1L1iCH" or "G" in k and i in por_id and perto(por_id[i])], (1.0, -0.9, -0.7)

    def rodape():
        p, e, c = _piso([(1.8, 1.1), (2.7, 1.1), (2.7, 2.0), (1.8, 2.0)])
        g = _por(e, cj.GUARDA_CORPO, base=[c.id])
        return p, e, [g.criadas[k] for k in ("B1.PL1", "B4.PL2") if k in g.criadas] or [i for k, i in g.criadas.items() if "PL" in k][:1], (0.02, 0.0, 1.0)
    for nome, caso in (("grampo", grampo), ("rodape", rodape)):
        projeto, ed, ids, de = caso()
        j = JanelaPrincipal()
        j.resize(1760, 1050)
        j.show()
        j.definir_projeto(projeto)
        j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
        j.abrir_editor(j.vista_principal.alvo)
        j.definir_arranjo("Planta e 3D")
        QTest.qWait(1500)                      # o 3D monta depois da planta
        (v3,) = [v for v in j.findChildren(Vista3D) if v.isVisible()]
        divisor = v3.parentWidget()
        while not isinstance(divisor, QSplitter):
            divisor = divisor.parentWidget()
        v3.definir_modo("edificio")
        divisor.setSizes([60, 1300])
        QTest.qWait(1500)
        v3._concluir_recorte()  # noqa: SLF001
        v3.definir_fundo_escuro(False)
        v3.orientar(de)
        v3.enquadrar(ids)
        QTest.qWait(500)
        for _ in range(60):
            app.processEvents()
        v3.screen().grabWindow(v3.winId()).save(os.path.join(saida, f"AS.6g-{nome}.png"))
        j.hide()
