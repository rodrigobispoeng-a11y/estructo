"""Capturas da MET.22f (chapas, parafusos, chumbadores e nomes dos nós no 3D da tela):
QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met22f.py <pasta> [projeto.estructo]."""
from __future__ import annotations

import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]


def main(pasta: str, arquivo: str = "") -> None:
    from capturar_met21b import galpao
    from PySide6.QtCore import QEventLoop, QPoint, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    if arquivo:
        from estructo.modelo.arquivo import abrir
        p = abrir(arquivo)
    else:
        p, _e = galpao()
    j = JanelaPrincipal()
    j.resize(1680, 940)
    j.show()
    j.definir_projeto(p)
    e = j.projeto.edificios[0]
    j.definir_arranjo("Planta e 3D")
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    v = j.vista_principal.vista3d

    def esperar(condicao, limite: float = 120.0) -> float:
        t = time.perf_counter()
        while not condicao() and time.perf_counter() - t < limite:
            laco = QEventLoop()                     # o `qWait` segura o interpretador e atrasa a conta da outra linha
            QTimer.singleShot(10, laco.quit)
            laco.exec()
        return time.perf_counter() - t

    def foto(nome: str) -> None:
        QTest.qWait(1200)
        v.desenhar_agora()
        QTest.qWait(300)
        app.primaryScreen().grabWindow(j.winId()).save(str(saida / f"met22f-{nome}.png"))
    esperar(lambda: not v.cena.carga_pendente() and v.cena.por_elemento)
    foto("antes")
    c = j.pecas_exatas
    c.alternar("pecas", True)
    print(f"ligar: {esperar(lambda: v.cena.detalhe is not None):.2f} s; {len(v.cena.detalhe.solidos)} sólidos, "
          f"{len(v.cena.detalhe.trocados)} elementos trocados, {len(v.cena.detalhe.rotulos)} nós")
    c.alternar("nomes", True)
    foto("depois")
    no = min((r for r in v.cena.detalhe.rotulos), key=lambda r: (r.ponto[1], r.ponto[0], -r.ponto[2]))

    def perto(ponto, meia: float) -> None:
        from estructo.cena3d import Camera
        x, y, z = ponto
        v.renderer.definir_camera(Camera(alvo=ponto, posicao=(x + 1.6 * meia, y - 2.2 * meia, z + 1.1 * meia), escala_ortogonal=meia))
        v.desenhar()
    perto(no.ponto, 1.0)
    foto("no")
    menu = v.menu_pecas_exatas()
    menu.popup(v.botao_exatas.mapToGlobal(v.botao_exatas.rect().topLeft()) - QPoint(0, menu.sizeHint().height()))
    foto("menu")
    menu.close()
    pilar = min(e.pilares, key=lambda q: (q.y, q.x))
    perto((pilar.x, pilar.y, min(q.z0 for q in v.cena.por_elemento[pilar.id]) + 0.1), 1.0)
    foto("base")
    v.vista_padrao("iso")
    for nome, pecas, nomes in (("tudo", True, True), ("sem os nomes", True, False), ("o modelo", False, False)):
        c.alternar("pecas", pecas)
        c.alternar("nomes", nomes)
        QTest.qWait(1500)
        v.desenhar_agora()
        t = []
        for _k in range(9):
            a = time.perf_counter()
            v.janela.Render()
            t.append(time.perf_counter() - a)
        print(f"quadro com {nome}: {1000 * sorted(t)[4]:.0f} ms")


if __name__ == "__main__":
    main(*sys.argv[1:])
