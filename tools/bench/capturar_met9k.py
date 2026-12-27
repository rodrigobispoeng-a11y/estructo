"""MET.9k: capturas dos vãos extremos da terça com a chapa mais grossa: macro, 3D da emenda e página da terça no relatório.

QT_QPA_PLATFORM=xcb QT_SCALE_FACTOR=2 xvfb-run -a -s "-screen 0 3520x2200x24" python tools/bench/capturar_met9k.py <pasta de saída>"""
import os
import sys
import time

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from types import SimpleNamespace

    from PySide6.QtWidgets import QApplication, QWidget

    from estructo.aco import relatorio, verificacao_edificio
    from estructo.aplicacoes import pilares_do_modelo as pdm
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import vistas_trabalho as vt
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.relatorio_global import NavegadorRelatorios
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    from tools.bench.capturar_met9g import galpao
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome, segundos=1.0):
        fim = time.perf_counter() + segundos
        while time.perf_counter() < fim:
            app.processEvents()
        w.grab().save(os.path.join(saida, f"met-9k-{nome}.png"))
    projeto, ed, macro = galpao(cj.COM_TRANSPASSE, perfil="Ue 200 × 75 × 20 × 2,00", chapa_extremo="4,75 mm")
    r = verificacao_edificio.verificar(projeto, ed, pdm.portico_resolvido(projeto, ed))
    pior = max((q for q in r.perfis if q.tipo == "Terça"), key=lambda q: q.aproveitamento or 0.0)
    print(pior.nome, pior.perfil, pior.aproveitamento, pior.motivo, [(v.nome, round(v.aproveitamento, 3)) for v in pior.verificacoes], flush=True)
    ed.vistas_trabalho.append(vt.por_tres_pontos((0.0, 0.0, 6.5), (0.0, 15.0, 6.5), (6.0, 0.0, 7.1), "Água A"))
    j = JanelaPrincipal()
    j.resize(1700, 1000)
    j.show()
    j.definir_projeto(projeto)
    w = j.abrir_macro_metalica(macro.tipo)
    w.resize(1500, 900)
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Água A"))
    w._mostrar_macro(macro, True)
    foto(w, "macro")
    w.hide()
    ctx = SimpleNamespace(projeto=projeto, edificio=ed, resultado=SimpleNamespace(metalicas=r))
    janela = QWidget()
    janela.contexto = ctx
    janela.resize(1100, 1050)
    t = NavegadorRelatorios(janela)
    t.resize(1100, 1050)
    janela.show()
    t.setHtml(relatorio.pagina_do_elemento(ctx, pior.elemento_id))
    foto(janela, "terca")
    janela.hide()
    vista = Vista3D(fundo_escuro=False)
    vista.resize(1200, 750)
    vista.show()
    vista.renderer.malhas_em_segundo_plano = False
    vista.carregar(ed)
    terca = next(b for b in ed.barras_metalicas if b.id == macro.barras[sorted(macro.barras)[2]])
    ponta = tuple(a + (b - a) * (5.0 + 0.6) / 15.0 for a, b in zip(terca.inicio, terca.fim))      # fim do primeiro perfil
    def desenhar(segundos):
        fim = time.perf_counter() + segundos
        while time.perf_counter() < fim:
            vista.renderer.ren.GetRenderWindow().Render()
            app.processEvents()
            time.sleep(0.05)
    vista.enquadrar()
    desenhar(1.5)                                    # o primeiro enquadramento termina antes de a câmera mudar
    cam = vista.renderer.ren.GetActiveCamera()
    cam.SetFocalPoint(*ponta)
    cam.SetPosition(ponta[0] + 0.45, ponta[1] + 0.75, ponta[2] + 0.30)
    cam.SetViewUp(0, 0, 1)
    vista.renderer.ren.ResetCameraClippingRange()
    desenhar(1.5)
    app.primaryScreen().grabWindow(vista.winId()).save(os.path.join(saida, "met-9k-emenda.png"))
    sys.stdout.flush()
    os._exit(0)
