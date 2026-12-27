"""Capturas da MET.25r (o + da solda): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met25r.py <pasta> [trabalho|principal].

`trabalho`: a sequência Soldar, clique, símbolo e Delete no 3D da vista de trabalho, com os quadros para o GIF. `principal`: o 3D da janela principal."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def cena():
    """P1 com três chapas na face dele (uma já soldada pelo clique, duas soltas) e o resto do galpão da MET.25."""
    from capturar_met25 import montar

    from estructo.aplicacoes import lancar_pecas as lp
    p, e, h, v = montar()
    soltas = []
    for z0, z1 in ((0.55, 0.85), (1.05, 1.25)):
        feito = lp.chapa(e, v, lp.retangulo((-0.1, z0), (0.1, z1)), lp.ValoresDaChapa(12.5, onde=lp.FACE_DA_FRENTE, soldar=False))
        h.executar(feito.diferenca)
        soltas += feito.ids
    return p, e, h, v, soltas


def trabalho(saida: Path) -> None:
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    app = QApplication([])
    aplicar_tema(app)
    p, e, h, v, soltas = cena()
    j = JanelaVistaTrabalho(p, e, lambda d: (h.executar(d), True)[1])
    j.resize(1500, 860)
    j.show()
    n = [0]

    def gravar(w=None, vezes: int = 1) -> None:
        QTest.qWait(80)
        imagem = j.grab()
        if w is not None:                                         # a janela «Soldar peças» em cima
            from PySide6.QtGui import QPainter
            pintor = QPainter(imagem)
            pintor.drawPixmap(j.width() - w.width() - 60, 190, w.grab())
            pintor.end()
        for _ in range(vezes):
            n[0] += 1
            imagem.save(str(saida / f"quadro-{n[0]:03d}.png"))

    def ir(ponto, clicar: bool = False) -> None:
        QTest.qWait(80)
        x, y = j.quadro.simbolos.projetar(ponto)
        QTest.mouseMove(j.quadro, QPoint(round(x), round(y)))
        if clicar:
            QTest.mouseClick(j.quadro, Qt.MouseButton.LeftButton, pos=QPoint(round(x), round(y)))
    j.usar(qd.SELECIONAR)
    j.abrir_3d()
    q = j.quadro
    import math
    q.camera.giro, q.camera.altura = math.radians(60.0), math.radians(20.0)
    q._camera()
    q.ir_ate((0.0, 0.0, 1.2), 0.85)
    gravar(vezes=2)
    j.soldar_escolhidas()
    gravar(vezes=2)
    pilar = e.pilares[0].id
    for i in (*soltas, pilar):
        j._pecas_da_solda({i})
        gravar()
    QTest.keyClick(j, Qt.Key.Key_Return)
    gravar()
    for x in (-0.03, 0.02, 0.06, 0.1):
        ir((x, -0.123, 1.05))
        gravar()
    ir((0.1, -0.123, 1.12))
    gravar(vezes=2)
    ir((0.1, -0.123, 1.12), clicar=True)
    gravar(j.janela_soldar, 4)
    j.janela_soldar.soldar()
    j.recarregar()
    j.definir_selecao(())
    gravar(vezes=4)
    from estructo.aplicacoes import simbolos_de_solda as ss
    m = next(m for m in ss.marcas(e) if pilar in m.pecas)
    ir(m.ponto, clicar=True)
    gravar(vezes=4)
    j.apagar_escolhidos()
    j.avisar("Solda apagada")
    j.recarregar()
    gravar(vezes=4)
    h.desfazer()
    j.abrir_vista(v)
    q = j.quadro
    q._ajuste()
    q._centro, q._escala = (0.0, 1.3), 400.0
    QTest.qWait(80)
    j.grab().save(str(saida / "met25r-vista-plana.png"))


def principal(saida: Path) -> None:
    from PySide6.QtWidgets import QApplication, QSplitter

    from estructo.modelo import pecas_soldadas as ps
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    app = QApplication([])
    aplicar_tema(app)
    p, e, _h, _v, soltas = cena()
    j = JanelaPrincipal()
    j.resize(1760, 1000)
    j.show()
    j.definir_projeto(p)

    def girar(n=60):
        for _ in range(n):
            app.processEvents()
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

    def gravar(nome: str) -> None:
        girar()
        v3.desenhar_agora()
        girar(5)
        j.screen().grabWindow(0).save(str(saida / f"met25r-{nome}.png"))
    gravar("3d-inteiro")
    pilar = e.pilares[0].id
    v3.enquadrar(set(soltas) | {e.chapas_metalicas[0].id})
    j._selecionar_do_3d({pilar, *soltas})
    girar()
    assert j.soldar_pecas() is None and v3.simbolos.pedindo
    (x, y), = v3.simbolos.projetar([(0.1, -0.123, 1.12)])[0]
    v3.simbolos.apontar(round(x), round(y))
    gravar("3d-pede-o-ponto")
    v3.clicar(round(x), round(y))
    girar()
    from estructo_ui.janelas.pecas_soldadas import JanelaSoldar
    dialogo = next(d for d in j.findChildren(JanelaSoldar) if d.isVisible())
    dialogo.uniao.definir_valor(ps.FABRICA)
    assert dialogo.soldar()
    girar()
    j._selecionar_do_3d(())
    gravar("3d-soldado")
    (x, y), = v3.simbolos.projetar([(0.1, -0.123, 1.12)])[0]
    ident = v3.clicar(round(x), round(y))
    assert ident in {s.id for s in e.soldas_metalicas} and j._selecao_3d == {ident}, (ident, j._selecao_3d)
    gravar("3d-escolhido")
    antes = len(e.soldas_metalicas)
    assert j.apagar_selecao() and len(e.soldas_metalicas) < antes and len(e.chapas_metalicas) == 7
    gravar("3d-apagado")


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    {"trabalho": trabalho, "principal": principal}[sys.argv[2] if len(sys.argv) > 2 else "trabalho"](pasta)
