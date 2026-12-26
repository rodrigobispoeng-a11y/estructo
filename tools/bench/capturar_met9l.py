"""Capturas da MET.9l (suporte das terças no edifício): python tools/bench/capturar_met9l.py <pasta>, com `xvfb-run` no Linux."""
import os
import sys
from types import SimpleNamespace

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

    from PySide6.QtGui import QTextDocument
    from PySide6.QtWidgets import QApplication, QWidget

    from estructo.aco import relatorio, verificacao_edificio
    from estructo.aplicacoes import pilares_do_modelo as pdm
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janelas.relatorio_global import NavegadorRelatorios
    from estructo_ui.tema.qt import aplicar_tema
    from tools.bench.capturar_met9g import galpao
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    projeto, ed, _macro = galpao(cj.COM_TRANSPASSE)
    r = verificacao_edificio.verificar(projeto, ed, pdm.portico_resolvido(projeto, ed))
    print(relatorio.mensagem(r), [(s.nome, s.perfil, s.aproveitamento) for s in r.suportes])
    ctx = SimpleNamespace(projeto=projeto, edificio=ed, resultado=SimpleNamespace(metalicas=r))
    janela = QWidget()
    janela.contexto = ctx
    t = NavegadorRelatorios(janela)

    def foto(html, titulo, nome, altura):
        janela.resize(1100, altura)
        t.resize(1100, altura)
        t.setHtml(html)
        janela.show()
        t.show()
        app.processEvents()
        achada = t.document().find(titulo, 0, QTextDocument.FindFlag.FindCaseSensitively)
        t.verticalScrollBar().setValue(int(t.document().documentLayout().blockBoundingRect(achada.block()).top()) - 8)
        for _ in range(40):
            app.processEvents()
        janela.grab().save(os.path.join(saida, f"met-9l-{nome}.png"))
    foto(relatorio.pagina(ctx), "Suportes das terças", "relatorio", 420)
    foto(relatorio.pagina_do_elemento(ctx, r.suportes[0].elemento_id), "Suportes de", "suporte", 760)
    sys.stdout.flush()
    os._exit(0)
