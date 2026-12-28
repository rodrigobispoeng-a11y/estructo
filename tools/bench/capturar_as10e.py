"""AS.10e: capturas da escada marinheiro num pilar alto, com a travessa de mesa a mesa, e fora do eixo do pilar.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as10e.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QSplitter

    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    from tests.test_macros_metalicas_met20d import _galpao, _por
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    projeto, ed = _galpao(2)
    for q in ed.pilares:
        q.lances[0].perfil = "VS 800 × 173"
    no_eixo = _por(ed, cj.MARINHEIRO, [(0.0, 0.0, 0.0), (0.0, 0.0, 6.0)], lado=cj.A_ESQUERDA, fixacao=cj.NO_PERFIL)
    fora = _por(ed, cj.MARINHEIRO, [(12.0, 5.15, 0.0), (12.0, 5.15, 6.0)], lado=cj.A_DIREITA, fixacao=cj.NO_PERFIL)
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
    for nome, c, pecas, de in (("escada-no-pilar", no_eixo, None, (-1, -1, 0.5)), ("travessa-no-eixo", no_eixo, ["TV2"], (-1, -0.8, 0.7)),
                               ("travessa-de-frente", no_eixo, ["TV2"], (-1, 0, 0.05)), ("travessa-fora-do-eixo", fora, ["TV2"], (1, 0, 0.05))):
        v3.orientar(de)
        v3.enquadrar([c.barras[k] for k in pecas] if pecas else [*c.barras.values(), *c.criadas.values()])
        QTest.qWait(800)
        for _ in range(60):
            app.processEvents()
        j.screen().grabWindow(j.winId()).save(os.path.join(saida, f"AS.10e-{nome}.png"))
