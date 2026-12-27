"""AS.10d: capturas da escada helicoidal ligada na viga do piso de cima, de concreto e de aço, e das forças dela nos dois pisos.

QT_QPA_PLATFORM=xcb QT_SCALE_FACTOR=1 xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as10d.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from types import SimpleNamespace

    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QSplitter, QWidget

    from estructo.aco import relatorio, verificacao_edificio
    from estructo.aplicacoes import pilares_do_modelo as pdm
    from estructo.modelo import vistas_trabalho as vt
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.relatorio_global import NavegadorRelatorios
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    from tests.test_escada_helicoidal_piso_as10d import PERFIL, _alinhada, _predio
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome):
        for _ in range(60):
            app.processEvents()
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"AS.10d-{nome}.png"))
    for sufixo, perfil, meia in (("concreto", "", 0.1), ("aco", PERFIL, 0.0825)):
        projeto, ed = _predio(perfil)
        c = _alinhada(ed, meia)
        j = JanelaPrincipal()
        j.resize(1760, 1050)
        j.show()
        j.definir_projeto(projeto)
        j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
        j.abrir_editor(j.vista_principal.alvo)
        j.definir_arranjo("Planta e 3D")
        QTest.qWait(1500)                  # o 3D monta depois da planta
        (v3,) = [v for v in j.findChildren(Vista3D) if v.isVisible()]
        divisor = v3.parentWidget()
        while not isinstance(divisor, QSplitter):
            divisor = divisor.parentWidget()
        v3.definir_modo("edificio")
        divisor.setSizes([60, 1300])
        QTest.qWait(1500)
        v3._concluir_recorte()  # noqa: SLF001
        v3.definir_fundo_escuro(False)
        v3.orientar((-1, -1, 0.7))
        QTest.qWait(1000)
        foto(j, f"{sufixo}-3d")
        ids = {x.nome.partition(".")[2]: x.id for x in (*ed.chapas_metalicas, *ed.barras_metalicas)}
        n = max(int(k[2:]) for k in ids if k.startswith("DG"))
        for nome, pecas, de in (("escada", list(ids.values()), (-1, -1, 0.5)), ("chegada", [ids[f"DG{n}"], ids[f"EX{n}A"]], (-0.8, -1, 1.1)),
                                ("ligacao", [ids[f"EX{n}A"]], (-0.7, -1, -0.7))):
            v3.orientar(de)
            v3.enquadrar(pecas)
            QTest.qWait(500)
            foto(j, f"{sufixo}-{nome}")
        w = j.abrir_macro_metalica("Escada helicoidal")
        w.resize(1600, 950)
        x, y, _z = c.pontos[0]
        w.abrir_vista(vt.por_dois_pontos((x, y - 1.5, 0.0), (x, y + 2.0, 0.0), "Escada"))
        w._mostrar_macro(c, True)  # noqa: SLF001
        foto(w, f"{sufixo}-painel")
        w.hide()
        r = verificacao_edificio.verificar(projeto, ed, pdm.portico_resolvido(projeto, ed))
        ctx = SimpleNamespace(projeto=projeto, edificio=ed, resultado=SimpleNamespace(metalicas=r))
        janela = QWidget()
        janela.contexto = ctx
        janela.resize(1300, 1050)
        t = NavegadorRelatorios(janela)
        t.resize(1300, 1050)
        janela.show()
        t.setHtml(relatorio.pagina(ctx))
        t.show()
        foto(janela, f"{sufixo}-relatorio")
        t.setHtml(relatorio.pagina_do_elemento(ctx, next(p for p in r.perfis if p.nome == "EH1-chegada").elemento_id))
        foto(janela, f"{sufixo}-contas")
        janela.hide()
        j.hide()
    sys.stdout.flush()
    os._exit(0)
