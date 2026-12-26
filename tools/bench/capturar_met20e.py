"""MET.20e: capturas das macros de linhas de corrente, fechamento e mão-francesa na vista de trabalho, do galpão no 3D e do relatório.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_met20e.py <pasta de saída>"""
import os
import sys


def galpao():
    """12 × 15 m, pórticos a cada 5 m, tesouras, terças, contraventamentos e as três macros novas, com os valores de partida."""
    from estructo.modelo import conjuntos_metalicos as cj
    from tests.test_macros_metalicas_met20d import _galpao, _por, _superiores, _tesoura
    p, e = _galpao()
    e.nome = "Galpão"
    e.vento.v0, e.vento.cobertura, e.vento.paredes = 35.0, True, True
    t = _tesoura(e, banzo_superior="U 200 × 75 × 4,75", banzo_inferior="U 200 × 75 × 4,75", diagonal='L 2.1/2" × 1/4"', montante='L 2.1/2" × 1/4"')
    for v in e.pavimentos[-1].vigas:
        v.perfil = "W 200 × 26,6"
    tercas = _por(e, cj.TERCAS, base=_superiores(t), cumeeira=cj.DUAS)
    _por(e, cj.COBERTURA, base=_superiores(t), paineis=2, perfil="TQ 60 × 2,00")
    _por(e, cj.VERTICAL, [(0.0, 0.0, 0.0), (0.0, 5.0, 0.0), (0.0, 5.0, 6.0), (0.0, 0.0, 6.0)], u=(0.0, 1.0, 0.0), normal=(1.0, 0.0, 0.0),
         quantidade=2, afastamento=12.0, perfil="TQ 80 × 2,00")
    _por(e, cj.CORRENTES, base=tercas.barras.values())
    _por(e, cj.MAOS, base=_superiores(t))
    _por(e, cj.FECHAMENTO, [(0.0, 0.0, 0.0), (0.0, 15.0, 0.0), (0.0, 15.0, 6.0), (0.0, 0.0, 6.0)], u=(0.0, 1.0, 0.0), normal=(1.0, 0.0, 0.0),
         quantidade=2, afastamento=12.0)
    _por(e, cj.FECHAMENTO, [(0.0, 0.0, 0.0), (12.0, 0.0, 0.0), (12.0, 0.0, 6.0), (0.0, 0.0, 6.0)], quantidade=2, afastamento=15.0)
    return p, e


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from types import SimpleNamespace

    from PySide6.QtWidgets import QApplication, QWidget

    from estructo.aco import relatorio, verificacao_edificio
    from estructo.aplicacoes import pilares_do_modelo as pdm
    from estructo.modelo import vistas_trabalho as vt
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.relatorio_global import NavegadorRelatorios
    from estructo_ui.tema.qt import aplicar_tema
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome):
        for _ in range(60):
            app.processEvents()
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"MET.20e-{nome}.png"))
    projeto, ed = galpao()
    ed.vistas_trabalho.append(vt.por_tres_pontos((0.0, 0.0, 6.5), (0.0, 15.0, 6.5), (6.0, 0.0, 7.1), "Água A"))
    j = JanelaPrincipal()
    j.resize(1760, 1050)
    j.show()
    j.definir_projeto(projeto)
    foto(j, "janela")
    por_tipo = {c.nome: c for c in ed.conjuntos_metalicos}
    w = None
    for nome, vista, arquivo in (("LC1", "Água A", "correntes"), ("FE2", "Pilares P1, P2", "fechamento-oitao"), ("FE1", None, "fechamento-lateral"),
                                 ("MF1", "Pilares P3, P4", "mao-francesa")):
        w = j.abrir_macro_metalica(por_tipo[nome].tipo)
        w.resize(1600, 950)
        escolhida = next((v for v in w.vistas if v.nome == vista), None) or next(v for v in w.vistas if "P1" in v.nome and "P7" in v.nome)
        w.abrir_vista(escolhida)
        w._mostrar_macro(por_tipo[nome], True)
        foto(w, arquivo)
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
    foto(janela, "relatorio")
    fe = por_tipo["FE2"]
    t.setHtml(relatorio.pagina_do_elemento(ctx, fe.barras["1|L2.1"]))
    foto(janela, "longarina")
    sys.stdout.flush()
    os._exit(0)
