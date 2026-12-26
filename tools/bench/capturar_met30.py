"""Capturas da MET.30 (editor de desenho das peças metálicas) no galpão de exemplo: python tools/bench/capturar_met30.py <pasta>.

`capturar_met30.py <pasta> 3d` (com `xvfb-run -a -s "-screen 0 1760x1000x24"`): a janela principal com o botão direito na peça."""
from __future__ import annotations

import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def editor(pasta: str) -> None:
    from capturar_met25 import montar
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import metalica_desenho as md
    from estructo.desenho import comandos_documento as cd
    from estructo.desenho import ferramentas_metalica as fm
    from estructo.desenho import simbolos_metalica as sm
    from estructo_ui.folha.editor_documento import janela_do_documento
    from estructo_ui.folha.editor_metalica import SOLDA
    from estructo_ui.janelas.desenho_metalica import JanelaSolda
    from estructo_ui.tema.qt import aplicar_tema
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    p, e, _h, _v = montar()
    docs = {d.nome: d for d in md.documentos(e, p.criterios)[0]}

    def gravar(w, nome: str) -> None:
        for _ in range(8):
            app.processEvents()
        w.grab().save(os.path.join(pasta, f"met30-{nome}.png"))

    def abrir(doc):
        w = janela_do_documento(doc, projeto=p, edificio=e)
        w.showNormal()
        w.resize(1760, 1000)
        for _ in range(8):
            app.processEvents()
        w.vista.enquadrar()
        return w

    def fazer(w, nome: str, *pontos, **opcoes) -> None:
        assert w.vista.iniciar_ferramenta(nome, **opcoes), nome
        for q in pontos:
            w.vista.concluir_ferramenta() if q is None else w.vista.clicar_ponto(q)
        w.vista.ativar_selecionar()
    M = fm.PREFIXO
    w = abrir(md.peca_simples(e, p.criterios, "PL3"))
    gravar(w, "3-peca-simples")
    # o conjunto: a corrente escolhida com os grips, a solda, a nota da peça e a vista de detalhe da chapa
    w = abrir(docs["PL3"])
    doc = w.vista.doc
    x0, _y0, x1, _y1 = doc.aplicacao["vistas"][0]["caixa"]
    meio = (x0 + x1) / 2
    a, c, b, d = max((x["caixa"] for x in doc.aplicacao["pecas_no_desenho"] if x["marca"] == "CH1"), key=lambda q: (q[2] - q[0]) * (q[3] - q[1]) - q[0])
    espec = sm.solda(sm.lado("Filete", tamanho="6"), sm.lado("Filete", tamanho="6"), contorno=True, cauda="E70XX")
    centro, lugar = (b - 0.04, d - 0.04), (x0 - 0.85, d - 0.1)
    fazer(w, M + "Vista de detalhe", centro, (centro[0] + 0.1, centro[1]), lugar, fator=2.5)

    def no_detalhe(x: float, y: float) -> tuple[float, float]:
        return lugar[0] + 2.5 * (x - centro[0]), lugar[1] + 2.5 * (y - centro[1])
    canto, furo = no_detalhe(b, d - 0.05), no_detalhe(b - 0.045, d - 0.05)
    fazer(w, SOLDA, canto, (canto[0] + 0.24, canto[1] + 0.2), espec=espec, altura=2.5)
    fazer(w, M + "Nota associativa", no_detalhe(b - 0.09, d), (lugar[0] - 0.34, lugar[1] + 0.27), texto="<marca> <tipo>", moldura="Hexágono", altura=2.5)
    fazer(w, M + "Cota horizontal", furo, canto, None, (furo[0], lugar[1] - 0.17))
    fazer(w, M + "Cota horizontal", (meio - 0.128, c), (a, c), (b, c), (meio + 0.128, c), None, (meio, c - 0.06))
    cota = next(o for o in reversed(doc.objetos) if o.anotacao is not None and o.anotacao.tipo.startswith("Cota"))
    assert not cd.dd.validar(doc)
    w.vista.enquadrar()
    w.vista.selecionar([cota.id])
    gravar(w, "2-conjunto")
    w.vista.enquadrar(caixa=(lugar[0] - 0.5, lugar[1] - 0.45, x1 + 0.1, lugar[1] + 0.45))
    gravar(w, "6-aproximado")
    j = JanelaSolda(espec, 2.0)
    j.show()
    gravar(j, "4-solda")


def principal(pasta: str) -> None:
    from capturar_met25 import montar
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QApplication, QSplitter

    from estructo.modelo import vistas_trabalho as vt
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    app = QApplication([])
    aplicar_tema(app)
    p, e, h, _v = montar()

    def girar(n=60):
        for _ in range(n):
            app.processEvents()
    j = JanelaPrincipal()
    j.resize(1760, 1000)
    j.show()
    j.definir_projeto(p)
    j.trocar_etapa(2)
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.definir_arranjo("Planta e 3D")
    girar()
    (v3,) = [v for v in j.findChildren(Vista3D) if v.isVisible()]
    divisor = v3.parentWidget()
    while not isinstance(divisor, QSplitter):
        divisor = divisor.parentWidget()
    divisor.setSizes([300, 1100])
    v3.definir_modo("edificio")
    girar()
    pilar = e.pilares[0]
    v3.enquadrar({pilar.id})
    j._selecionar_do_3d([pilar.id])
    girar()

    def com_menu(menu, onde, nome: str) -> None:
        menu.popup(onde)
        girar()
        j.screen().grabWindow(0).save(os.path.join(pasta, f"met30-{nome}.png"))
        menu.close()
    com_menu(j.menu_do_3d(v3, pilar.id), v3.mapToGlobal(QPoint(v3.width() // 2 + 20, v3.height() // 2)), "1-botao-direito-3d")
    w = j.abrir_vista_de_trabalho()
    w.setGeometry(0, 0, 1760, 1000)
    w.abrir_vista(next(v for v in vt.prontas(e) if v.grupo == vt.ALINHAMENTO))
    girar()
    q = w.quadro
    peca = next(x for x in q.conteudo.pecas if x.peca.id == pilar.id and x.situacao != "fora")
    lugar = q.na_tela(((peca.a[0] + peca.b[0]) / 2, (peca.a[1] + peca.b[1]) / 2)).toPoint()
    com_menu(j.menu_da_vista_de_trabalho(w, pilar.id), q.mapToGlobal(lugar), "5-botao-direito-vista")
    os._exit(0)


if __name__ == "__main__":
    os.makedirs(sys.argv[1], exist_ok=True)
    principal(sys.argv[1]) if "3d" in sys.argv[2:] else editor(sys.argv[1])
