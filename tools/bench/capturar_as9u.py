"""AS.9u2: as ligações dos vãos da cobertura no relatório «Perfis de aço» e as notas do requadro nas folhas do piso.

QT_QPA_PLATFORM=offscreen python tools/bench/capturar_as9u.py <pasta de saída>"""
import os
import sys
from types import SimpleNamespace

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtGui import QPixmap
    from PySide6.QtWidgets import QApplication, QWidget

    from estructo.aco import relatorio as ra
    from estructo.aplicacoes import metalica_desenho as md
    from estructo.desenho import saida_folha
    from estructo.modelo import produtos_fechamento as pr
    from estructo_ui.janelas.relatorio_global import NavegadorRelatorios
    from estructo_ui.tema.qt import aplicar_tema
    from tests.test_aberturas_cobertura_as9d import _cantos, _com_vao, _das
    from tests.test_aberturas_piso_as9s import _cantos as _cantos_do_piso
    from tests.test_aberturas_piso_as9s import _piso
    from tests.test_ligacao_requadro_as9u import _verificador
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def pagina(html, nome, altura, desce=0):
        janela = QWidget()
        janela.contexto = ctx
        janela.resize(1300, altura)
        w = NavegadorRelatorios(janela)
        w.resize(1300, altura)
        w.setHtml(html)
        janela.show()
        for _ in range(20):
            app.processEvents()
        if desce:
            w.verticalScrollBar().setValue(w.verticalScrollBar().maximum() if desce < 0 else desce)
        foto = QPixmap(2600, 2 * altura)
        foto.setDevicePixelRatio(2.0)
        janela.render(foto)
        foto.save(os.path.join(saida, nome))

    p, e, _t, c = _com_vao(_cantos(1.0, 5.0, 6.0, 9.0))
    ctx = SimpleNamespace(projeto=p, edificio=e, resultado=SimpleNamespace(metalicas=_verificador(p, e).resultado()))
    pagina(ra.pagina(ctx), "AS.9u-relatorio.png", 700, -1)
    pagina(ra.pagina_do_elemento(ctx, _das(e, c)["B2"].id), "AS.9u-barrote.png", 1000, 480)

    q, e, _c, _v = _piso(_cantos_do_piso(0.8, 2.2, 1.2, 3.4), vigas=[1.25 * k for k in range(1, 10) if k != 1],
                         area={"linha": pr.WALL, "produto": "Painel Wall 1,20 × 2,50 m", "espessura": "55 mm"})
    for d in md.documentos(e, q.criterios)[0]:
        if d.nome.startswith("Paginação"):
            saida_folha.exportar_pdf_documento(d, os.path.join(saida, "AS.9u-paineis.pdf"))
    q, e, _c, _v = _piso(_cantos_do_piso(3.8, 5.2, 1.2, 3.4))
    for d in md.documentos(e, q.criterios)[0]:
        if d.nome.startswith("Laje de steel deck"):
            saida_folha.exportar_pdf_documento(d, os.path.join(saida, "AS.9u-laje.pdf"))
