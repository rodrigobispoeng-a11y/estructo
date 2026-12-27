"""MET.9h: capturas da telha como travamento das terças: critério, lista de terças e página de uma delas.

QT_QPA_PLATFORM=xcb QT_SCALE_FACTOR=2 xvfb-run -a -s "-screen 0 3520x2200x24" python tools/bench/capturar_met9h.py <pasta de saída> [perfil]"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from types import SimpleNamespace

    from PySide6.QtWidgets import QApplication, QWidget

    from estructo.aco import relatorio, verificacao_edificio
    from estructo.aplicacoes import pilares_do_modelo as pdm
    from estructo.criterios.catalogo.metalicas import SEM_TELHA, TELHA_COM_ANEXO_F, TELHA_NA_MESA
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janelas.criterios import JanelaCriterios
    from estructo_ui.janelas.relatorio_global import NavegadorRelatorios
    from estructo_ui.tema.qt import aplicar_tema
    from tools.bench.capturar_met9g import galpao
    saida, perfil = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "Ue 250 × 85 × 25 × 3,00"
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome):
        for _ in range(60):
            app.processEvents()
        w.grab().save(os.path.join(saida, f"met-9h-{nome}.png"))
    for apoio in (cj.COM_TRANSPASSE, cj.BIAPOIADAS):
        projeto, ed, macro = galpao(apoio, 7.0)
        ed.conjuntos_metalicos = [c for c in ed.conjuntos_metalicos if c.tipo != cj.CORRENTES]
        ed.barras_metalicas = [b for b in ed.barras_metalicas if b.funcao != "Corrente"]
        tercas = set(macro.barras.values())
        for b in ed.barras_metalicas:
            b.perfil = perfil if b.id in tercas else b.perfil
        portico = pdm.portico_resolvido(projeto, ed)
        for telha in (SEM_TELHA, TELHA_NA_MESA, TELHA_COM_ANEXO_F):
            next(c for c in projeto.criterios if c.chave == "metalicas_telha_nas_tercas").valor = telha
            r = verificacao_edificio.verificar(projeto, ed, portico)
            pior = max((q for q in r.perfis if q.tipo == "Terça"), key=lambda q: q.aproveitamento or 0.0)
            print(apoio, telha, pior.nome, round(pior.aproveitamento, 3), [(v.nome, v.modo, round(v.aproveitamento, 3)) for v in pior.verificacoes[:3]])
    j = JanelaCriterios(projeto)
    j.resize(1300, 800)
    j.busca.setText("terças")
    j.show()
    foto(j, "criterio")
    j.hide()
    ctx = SimpleNamespace(projeto=projeto, edificio=ed, resultado=SimpleNamespace(metalicas=r))
    janela = QWidget()
    janela.contexto = ctx
    janela.resize(1100, 900)
    t = NavegadorRelatorios(janela)
    t.resize(1100, 900)
    janela.show()
    t.setHtml(relatorio.pagina_do_elemento(ctx, pior.elemento_id))
    t.show()
    foto(janela, "terca")
    sys.stdout.flush()
    os._exit(0)
