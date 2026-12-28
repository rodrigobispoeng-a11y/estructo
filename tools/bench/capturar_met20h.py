"""MET.20h: capturas das portas e janelas no fechamento, na vista de trabalho, no 3D, na aba Vento e no relatório.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_met20h.py <pasta de saída>"""
import os
import sys


def galpao():
    """O galpão da MET.20e com um portão no oitão, duas janelas em cada lateral e uma porta."""
    from estructo.modelo import conjuntos_metalicos as cj
    from tests.test_macros_metalicas_met20d import _por
    from tools.bench.capturar_met20e import galpao as fechado
    p, e = fechado()
    lateral = dict(u=(0.0, 1.0, 0.0), normal=(1.0, 0.0, 0.0))

    def vao(y0, y1, z0, z1):
        return [(0.0, y0, z0), (0.0, y1, z0), (0.0, y1, z1), (0.0, y0, z1)]
    _por(e, cj.ABERTURA, [(4.0, 0.0, 0.0), (8.0, 0.0, 0.0), (8.0, 0.0, 4.2), (4.0, 0.0, 4.2)], ombreiras=cj.INTEIRAS, folha=cj.FOLHA_NOS_LADOS, aberta=True)
    _por(e, cj.ABERTURA, vao(6.5, 8.5, 1.6, 2.6), **lateral, quantidade=2, afastamento=12.0)
    _por(e, cj.ABERTURA, vao(11.5, 13.5, 2.0, 3.4), **lateral)
    _por(e, cj.ABERTURA, vao(8.9, 9.8, 0.0, 2.1), **lateral)
    return p, e


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from types import SimpleNamespace

    from PySide6.QtWidgets import QApplication, QWidget

    from estructo.aco import relatorio, verificacao_edificio
    from estructo.analitico import vento_paredes as vpa
    from estructo.aplicacoes import pilares_do_modelo as pdm
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.relatorio_global import NavegadorRelatorios
    from estructo_ui.janelas.vento_cobertura import GrupoVentoCobertura
    from estructo_ui.tema.qt import aplicar_tema
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome):
        for _ in range(60):
            app.processEvents()
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"MET.20h-{nome}.png"))
    projeto, ed = galpao()
    j = JanelaPrincipal()
    j.resize(1760, 1050)
    j.show()
    j.definir_projeto(projeto)
    por_nome = {c.nome: c for c in ed.conjuntos_metalicos}
    w = None
    for nome, pilares, arquivo in (("AB1", ("P1", "P2"), "portao-no-oitao"), ("AB3", ("P1", "P7"), "janela-na-lateral"),
                                   ("AB4", ("P1", "P7"), "porta-na-lateral")):
        w = j.abrir_macro_metalica(cj.ABERTURA)
        w.resize(1750, 950)
        w.abrir_vista(next(v for v in w.vistas if v.nome.startswith("Pilares") and set(pilares) <= set(v.nome.replace(",", " ").split())))
        w._mostrar_macro(por_nome[nome], True)
        foto(w, arquivo)
    w.abrir_3d()
    foto(w, "3d")
    w.hide()
    grupo = GrupoVentoCobertura(ed.vento)
    grupo.resize(620, 760)
    grupo.mostrar(ed, ed.vento)
    grupo.aberturas.setCurrentIndex(grupo.aberturas.count() - 2)
    ed.vento.cpi_max, ed.vento.cpi_min = grupo.valores()[1:3]
    grupo.mostrar(ed, ed.vento)
    grupo.show()
    foto(grupo, "aba-vento")
    grupo.hide()
    ed.vento.cpi_max, ed.vento.cpi_min = vpa.cpi_a_adotar(ed)
    r = verificacao_edificio.verificar(projeto, ed, pdm.portico_resolvido(projeto, ed))
    print(*r.avisos, sep="\n")
    print([(q.nome, round(q.aproveitamento, 2), q.governante if hasattr(q, "governante") else "") for q in r.perfis if q.nome[:2] == "AB" or "-O" in q.nome])
    ctx = SimpleNamespace(projeto=projeto, edificio=ed, resultado=SimpleNamespace(metalicas=r))
    janela = QWidget()
    janela.contexto = ctx
    janela.resize(1300, 1050)
    t = NavegadorRelatorios(janela)
    t.resize(1300, 1050)
    janela.show()
    t.setHtml(relatorio.pagina_do_elemento(ctx, por_nome["AB1"].barras["V"]))
    t.show()
    foto(janela, "verga")
    sys.stdout.flush()
    os._exit(0)
