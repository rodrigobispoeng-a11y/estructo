"""Capturas da AS.8c (cada vão da viga na cor do lote dele): QT_SCALE_FACTOR=2 QT_QPA_PLATFORM=xcb
xvfb-run -a -s "-screen 0 3600x2100x24" python tools/bench/capturar_as8c.py <pasta> [números]."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def modelo():
    """O galpão montado por módulos: o de x = 0 a 6 m no Lote 1 e o de 6 a 12 m no Lote 2; as terças, no Lote 3."""
    from capturar_met21b import galpao

    from estructo.aplicacoes import listas_aco as li
    from estructo.modelo import comandos as cm
    p, e = galpao()
    h = cm.Historico(p)
    todas = li.pecas(e, p.criterios)
    for quais, lote in (([x for x in todas if x.funcao != "Terça" and x.centro[0] < 6.5], "Lote 1"),
                        ([x for x in todas if x.funcao != "Terça" and x.centro[0] >= 6.5], "Lote 2"),
                        ([x for x in todas if x.funcao == "Terça"], "Lote 3")):
        h.executar(li.definir(e, quais, todas, lote=lote))
    return p, e


def main(pasta: str, quais: str = "1234") -> None:
    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.cena3d import Camera
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.navegador import alvo_do_item
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    p, e = modelo()
    for x in (x for pav in e.pavimentos for x in pav.vigas):
        x.cargas = []                                        # a faixa da carga cobre a viga na planta
    j = JanelaPrincipal()
    j.setWindowFlag(j.windowFlags().FramelessWindowHint)
    j.move(0, 0)
    j.resize(1680, 940)
    j.show()
    j.definir_projeto(p)
    j.definir_arranjo("Planta e 3D")
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())

    def foto(w, n: str, nome: str) -> None:
        if n in quais:
            QTest.qWait(1500)
            app.primaryScreen().grabWindow(0, w.x(), w.y(), w.width(), w.height()).save(str(saida / f"AS.8c-{n}-{nome}.png"))
    v = j.vista_principal.vista3d
    for _ in range(300):
        if not v.cena.carga_pendente() and v.cena.por_elemento:
            break
        QTest.qWait(100)
    j.colorir_por("lote")
    v.vista_padrao("iso")
    foto(j, "1", "3d-por-lote")
    if "2" in quais:
        j.pecas_exatas.alternar("pecas", True)
        for _ in range(6000):
            if v.cena.detalhe is not None:
                break
            laco = QEventLoop()                              # o `qWait` segura o interpretador e atrasa a conta da outra linha
            QTimer.singleShot(10, laco.quit)
            laco.exec()
        alvo, meia = (6.0, 0.0, 3.85), 0.75
        v.renderer.definir_camera(Camera(alvo=alvo, posicao=(6.0 + 0.5 * meia, -2.4 * meia, 3.85 + 1.1 * meia), escala_ortogonal=meia))
        v.desenhar()
        foto(j, "2", "3d-no-pilar-do-meio")
        j.pecas_exatas.alternar("pecas", False)
    if "3" in quais:
        j.abrir_editor(alvo_do_item(("pavimento", e.id, e.pavimentos[1].id), j._rotulos))  # noqa: SLF001
        QTest.qWait(1500)
        for w in j._vistas_3d():  # noqa: SLF001
            w.vista_padrao("iso")
        foto(j, "3", "planta-e-3d")
    if "4" in quais:
        t = j.abrir_nos_e_barras()
        t.setWindowFlag(t.windowFlags().FramelessWindowHint)
        t.show()
        t.move(0, 0)
        t.resize(1680, 940)
        t.usar("selecionar")
        t.caixa_nomes.setChecked(False)
        t.acao_rotulos.setChecked(False)
        t.colorir_por("lote")
        t.quadro_3d.enquadrar()
        foto(t, "4", "vista-de-trabalho")
        t.close()
    j.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
