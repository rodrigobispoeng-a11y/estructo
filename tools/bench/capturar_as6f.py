"""AS.6f: capturas em 3D dos encontros das peças do piso metálico: grampos de peças vizinhas, peça da ponta em balanço e cantoneira junto do requadro.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as6f.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    import numpy as np
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QSplitter

    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    from tests.test_abertura_poligonal_as6e import _piso
    from tests.test_macros_metalicas_met20d import _por
    from tests.test_piso_metalico_as6 import _abertura, _mezanino
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def grampos():
        p, e, c = _piso([(1.245, 2.224), (1.572, 2.096), (1.874, 2.252)], divisao=cj.PECAS_IGUAIS)
        por_id = {x.id: x for x in e.chapas_metalicas}
        perto = lambda q: np.hypot(q.origem[0] - 1.5, q.origem[1] - 2.25) < 0.20
        return p, e, [i for k, i in c.criadas.items() if "G" in k and k.startswith("PL3") and perto(por_id[i])], (0.5, -1, 3)

    def emenda():
        p, e = _mezanino((0.0, 3.0, 6.0))
        c = _por(e, cj.PISO, _abertura(0.0, 0.0, 6.5, 4.0), comprimento=6.0)
        return p, e, list(c.criadas.values()), (0.3, -1.2, 1.5)

    def cantoneira():
        p, e, c = _piso([(0.562, 2.195), (1.437, 2.195), (1.437, 2.592), (0.562, 2.592)], piso=cj.DE_XADREZ, nervura=cj.CANTONEIRA, cantoneira='L 3" × 1/4"')
        return p, e, [b.id for b in e.barras_metalicas if b.funcao in (bm.REQUADRO, bm.NERVURA) and b.inicio[0] < 1.4 and 2.55 < b.inicio[1] < 2.8], (0.3, -0.5, -1.6)
    for nome, caso in (("grampos", grampos), ("emenda", emenda), ("cantoneira", cantoneira)):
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
        v3.screen().grabWindow(v3.winId()).save(os.path.join(saida, f"AS.6f-{nome}.png"))
        j.hide()
