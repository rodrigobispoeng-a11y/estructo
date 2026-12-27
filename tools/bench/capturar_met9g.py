"""MET.9g: capturas da terça contínua com transpasse no edifício metálico: macro, relatório geral e página da terça.

QT_QPA_PLATFORM=xcb QT_SCALE_FACTOR=2 xvfb-run -a -s "-screen 0 3520x2200x24" python tools/bench/capturar_met9g.py <pasta de saída>"""
import os
import sys


def galpao(apoio, passo=5.0, **valores):
    """12 m de vão, quatro pórticos a cada `passo`, tesouras, terças com o `apoio` dado e linhas de corrente, com vento e sucção local."""
    from estructo.modelo import conjuntos_metalicos as cj
    from tests import test_macros_metalicas_met20d as base
    from tests.test_macros_metalicas_met20d import _galpao, _por, _superiores, _tesoura
    base.PASSO = passo
    p, e = _galpao()
    e.nome = "Galpão"
    e.vento.v0, e.vento.cobertura, e.vento.paredes = 35.0, True, True
    t = _tesoura(e, afastamento=passo, banzo_superior="U 200 × 75 × 4,75", banzo_inferior="U 200 × 75 × 4,75",
                 diagonal='L 2.1/2" × 1/4"', montante='L 2.1/2" × 1/4"')
    for v in e.pavimentos[-1].vigas:
        v.perfil = "W 200 × 26,6"
    tercas = _por(e, cj.TERCAS, base=_superiores(t), apoio=apoio, **valores)
    _por(e, cj.CORRENTES, base=tercas.barras.values())
    return p, e, tercas


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from types import SimpleNamespace

    from PySide6.QtGui import QTextDocument
    from PySide6.QtWidgets import QApplication, QWidget

    from estructo.aco import relatorio, verificacao_edificio
    from estructo.aplicacoes import pilares_do_modelo as pdm
    from estructo.modelo import conjuntos_metalicos as cj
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
        w.grab().save(os.path.join(saida, f"met-9g-{nome}.png"))
    for apoio in (cj.BIAPOIADAS, cj.COM_TRANSPASSE):
        projeto, ed, macro = galpao(apoio)
        r = verificacao_edificio.verificar(projeto, ed, pdm.portico_resolvido(projeto, ed))
        tercas = [q for q in r.perfis if q.tipo == "Terça"]
        pior = max(tercas, key=lambda q: q.aproveitamento or 0.0)
        print(apoio, len(tercas), pior.nome, pior.perfil, pior.aproveitamento, pior.motivo, [(v.nome, round(v.aproveitamento, 3)) for v in pior.verificacoes])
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
    t.setHtml(relatorio.pagina(ctx))
    t.show()
    achada = t.document().find("Terças", 0, QTextDocument.FindFlag.FindCaseSensitively)
    t.verticalScrollBar().setValue(int(t.document().documentLayout().blockBoundingRect(achada.block()).top()) - 8)
    foto(janela, "relatorio")
    t.setHtml(relatorio.pagina_do_elemento(ctx, pior.elemento_id))
    foto(janela, "terca")
    sys.stdout.flush()
    os._exit(0)
