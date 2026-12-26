"""Capturas da MET.30d (cortes do mesmo tamanho, moldura e propriedades da vista): python tools/bench/capturar_met30d.py <pasta>."""
from __future__ import annotations

import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def capturar(pasta: str) -> None:
    from capturar_met25 import montar
    from PySide6.QtCore import QPointF
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import metalica_desenho as md
    from estructo.aplicacoes import metalica_propriedades as mp
    from estructo.desenho import folha as fl
    from estructo.desenho import projecao_metalica as pj
    from estructo_ui.folha.editor_documento import janela_do_documento
    from estructo_ui.folha.editor_metalica import CORTE, SECAO
    from estructo_ui.janelas.desenho_metalica import JanelaPropriedadesDaVista
    from estructo_ui.tema.qt import aplicar_tema
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    p, e, _h, _v = montar()
    doc = next(d for d in md.documentos(e, p.criterios)[0] if d.nome == "VG1")

    def gravar(w, nome: str) -> None:
        for _ in range(8):
            app.processEvents()
        w.grab().save(os.path.join(pasta, f"met30d-{nome}.png"))
    w = janela_do_documento(doc, projeto=p, edificio=e)
    w.showNormal()
    w.resize(1760, 1000)
    w.confirmar = lambda texto: print(texto) or True
    v = w.vista
    a = next(x["caixa"] for x in pj.projecoes(v.doc) if x["nome"] == "alma")
    x0, y0, _x1, _y1 = fl.caixa_ocupada(v.doc)
    for k, x in enumerate((0.1, 0.25)):
        assert v.iniciar_ferramenta(CORTE, peca=w.peca_do_modelo())
        for q in ((a[0] + x, a[1] - 0.02), (a[0] + x, a[3] + 0.02), (a[0], a[1]), (x0 + 0.25 + 0.5 * k, y0 - 0.3)):
            v.clicar_ponto(q)
    v.ativar_selecionar()
    v.selecionar([])
    v.enquadrar()
    for _ in range(8):
        app.processEvents()

    def passar(nome: str) -> None:
        c = v.molduras()[nome]
        v.mover_cursor(QPointF(v.canvas.mapFromScene(QPointF((c[0] + c[2]) / 2, (c[1] + c[3]) / 2))))
    passar("corte A")
    gravar(w, "1-moldura-no-corte")
    nome = pj.CRIADA + v.doc.aplicacao["criadas"][0]["id"]
    j = JanelaPropriedadesDaVista(mp.ler(v.doc, nome), mp.como_se_chama(v.doc, nome), int(v.doc.escala))
    j.show()
    gravar(j, "2-propriedades")
    w.perguntar_propriedades_da_vista = lambda _p, _n: {"titulo": "CORTE A-A: CHAPA DE TOPO", "escala": 2.0, "escala_escrita": True}
    assert w.propriedades_da_vista("corte A")
    v.enquadrar()
    passar("corte A")
    gravar(w, "3-corte-em-1-2")
    # MET.30e: 1 100 mm da peça à vista, com 10 mm de papel na interrupção
    j = JanelaPropriedadesDaVista(mp.ler(v.doc, "alma"), mp.como_se_chama(v.doc, "alma"), int(v.doc.escala))
    j.quanto.setCurrentIndex(1)
    j.mostrada.setValue(1100.0)
    j.vao.setValue(10.0)
    j.show()
    gravar(j, "4-quanto-da-peca")
    w.perguntar_propriedades_da_vista = lambda _p, _n: j.valores()
    assert w.propriedades_da_vista("alma")
    v.enquadrar()
    passar("alma")
    gravar(w, "5-1100-mm-da-peca")
    # MET.30f e MET.30g: a caixa de escopo do corte de seção e as vistas de cima e de frente na mesma escala
    w = janela_do_documento(doc, projeto=p, edificio=e)
    w.showNormal()
    w.resize(1760, 1000)
    v = w.vista
    v.enquadrar()
    w.botoes[SECAO].click()
    v.clicar_ponto((a[0] + 0.12, (a[1] + a[3]) / 2))
    v._mostrar_previa((a[0] + 0.24, (a[1] + a[3]) / 2))
    gravar(w, "6-caixa-de-escopo")
    v.clicar_ponto((a[0] + 0.24, (a[1] + a[3]) / 2))
    v.clicar_ponto((x0 + 0.25, y0 - 0.3))
    v.ativar_selecionar()
    w.perguntar_propriedades_da_vista = lambda _p, _n: {"titulo": "", "escala": 4.0, "escala_escrita": True}
    assert w.propriedades_da_vista("alma")
    v.selecionar([])
    v.enquadrar()
    passar("alma")
    gravar(w, "7-vistas-vinculadas")


if __name__ == "__main__":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    capturar(sys.argv[1])
