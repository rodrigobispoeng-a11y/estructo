"""AS.9u6: a força horizontal no guarda-corpo e o vento na parede da borda dos vãos: a macro no piso e na cobertura e o relatório da barra, com o piso solto e preso.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as9u6.py <pasta de saída>"""
import copy
import os
import sys
from types import SimpleNamespace

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtGui import QPixmap
    from PySide6.QtWidgets import QApplication, QWidget

    from estructo.aco import relatorio as ra
    from estructo.modelo import comandos as cm
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.relatorio_global import NavegadorRelatorios
    from estructo_ui.tema.qt import aplicar_tema
    from tests.test_aberturas_cobertura_as9d import VAO, _com_vao, _das
    from tests.test_aberturas_piso_as9s import GRANDE, _com_vigas_de_borda
    from tests.test_ligacao_requadro_as9u import _verificador
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome):
        for _ in range(40):
            app.processEvents()
        q = QPixmap(2 * w.width(), 2 * w.height())
        q.setDevicePixelRatio(2.0)
        w.render(q)
        q.save(os.path.join(saida, nome))

    def macro(projeto, conjunto, nome):
        j = JanelaPrincipal()
        j.show()
        j.definir_projeto(projeto)
        w = j.abrir_macro_metalica(conjunto.tipo)
        w.resize(1500, 1000)
        w.show()
        w.abrir_vista(next(v for v in w.vistas if v.nome == "Cobertura"))
        w.abrir_macro(conjunto.id)
        w._atualizar_previa()  # noqa: SLF001
        for _ in range(20):
            app.processEvents()
        w.painel.rolagem.verticalScrollBar().setValue(w.painel.campos["borda_baixo"].y() - 60)
        foto(w, nome)
        w.hide()
        j.hide()

    guarda = dict.fromkeys(cj.BORDAS, cj.GUARDA_CORPO_NA_BORDA)
    for k, (nome, perfil, valores) in enumerate((("solto", "W 410 × 38,8", {}), ("preso", "W 410 × 38,8", dict(piso_segura=True)), ("tubo", "TQ 200 × 8,00", {}))):
        p, e, (a,) = _com_vigas_de_borda(GRANDE, meio="W 410 × 38,8")
        a = copy.deepcopy(a)
        a.parametros.update(perfil=perfil, **guarda, **valores)
        cm.aplicar(e, cj.lancar(e, a))
        if not k:
            macro(p, a, "AS.9u6-piso.png")
        ctx = SimpleNamespace(projeto=p, edificio=e, resultado=SimpleNamespace(metalicas=_verificador(p, e).resultado()))
        janela = QWidget()
        janela.contexto = ctx
        janela.resize(1300, 760)
        w = NavegadorRelatorios(janela)
        w.resize(1300, 760)
        w.setHtml(ra.pagina_do_elemento(ctx, _das(e, a)["B1"].id))
        janela.show()
        foto(janela, f"AS.9u6-relatorio-{nome}.png")

    p, e, _t, c = _com_vao(VAO, borda_baixo=cj.PAREDE, borda_esquerda=cj.PAREDE, borda_cima=cj.GUARDA_CORPO_NA_BORDA, borda_direita=cj.GUARDA_CORPO_NA_BORDA, parede="Drywall", parede_altura=0.8)
    macro(p, c, "AS.9u6-cobertura.png")
    sys.stdout.flush()
    os._exit(0)
