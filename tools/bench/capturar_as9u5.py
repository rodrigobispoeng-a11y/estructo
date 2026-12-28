"""AS.9u5: parede e guarda-corpo na borda dos vãos: a macro no piso e na cobertura, o relatório da barra e a folha da laje.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as9u5.py <pasta de saída>"""
import copy
import os
import sys
from types import SimpleNamespace

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PIL import Image
    from PySide6.QtGui import QPixmap
    from PySide6.QtWidgets import QApplication, QWidget

    from estructo.aco import relatorio as ra
    from estructo.aplicacoes import metalica_desenho as md
    from estructo.desenho import saida_folha
    from estructo.modelo import comandos as cm
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.relatorio_global import NavegadorRelatorios
    from estructo_ui.tema.qt import aplicar_tema
    from tests.test_aberturas_cobertura_as9d import VAO, _com_vao, _das
    from tests.test_aberturas_piso_as9s import GRANDE, _com_vigas_de_borda, _piso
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

    def macro(projeto, conjunto, nome, gif=None):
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
        if gif:
            quadros = []
            for feitos in range(5):
                for k, chave in enumerate(cj.BORDAS):
                    campo = w.painel.campos[chave]
                    campo.setCurrentIndex(campo.findData(conjunto.parametros[chave] if k < feitos else cj.NADA_NA_BORDA))
                    campo.activated.emit(campo.currentIndex())
                for _ in range(20):
                    app.processEvents()
                w.painel.rolagem.verticalScrollBar().setValue(w.painel.campos["borda_baixo"].y() - 60)
                app.processEvents()
                quadros.append(Image.fromqpixmap(w.grab()).convert("RGB"))
            quadros[0].save(os.path.join(saida, gif), save_all=True, append_images=quadros[1:], duration=[900] * 4 + [2500], loop=0)
        w.hide()
        j.hide()

    p, e, _c, (a,) = _piso(GRANDE, borda_baixo=cj.PAREDE, borda_esquerda=cj.PAREDE, borda_cima=cj.GUARDA_CORPO_NA_BORDA, borda_direita=cj.GUARDA_CORPO_NA_BORDA,
                           parede_altura=2.80, perfil="W 310 × 28,3")
    macro(p, a, "AS.9u5-piso.png", "AS.9u5-lados.gif")
    for d in md.documentos(e, p.criterios)[0]:
        if d.nome.startswith("Laje de steel deck"):
            saida_folha.exportar_pdf_documento(d, os.path.join(saida, "AS.9u5-laje.pdf"))
    for nome, valores in (("antes", {}), ("depois", dict(dict.fromkeys(cj.BORDAS, cj.PAREDE), parede_altura=2.80))):
        p, e, (a,) = _com_vigas_de_borda(GRANDE, meio="W 410 × 38,8")
        a = copy.deepcopy(a)
        a.parametros.update(perfil="W 360 × 51,0", **valores)
        cm.aplicar(e, cj.lancar(e, a))
        ctx = SimpleNamespace(projeto=p, edificio=e, resultado=SimpleNamespace(metalicas=_verificador(p, e).resultado()))
        janela = QWidget()
        janela.contexto = ctx
        janela.resize(1300, 620)
        w = NavegadorRelatorios(janela)
        w.resize(1300, 620)
        w.setHtml(ra.pagina_do_elemento(ctx, _das(e, a)["B1"].id))
        janela.show()
        foto(janela, f"AS.9u5-relatorio-{nome}.png")

    p, e, _t, c = _com_vao(VAO, **dict.fromkeys(cj.BORDAS, cj.PAREDE), parede="Drywall", parede_altura=1.0)
    macro(p, c, "AS.9u5-cobertura.png")
    sys.stdout.flush()
    os._exit(0)
