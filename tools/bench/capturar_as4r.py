"""AS.4r: o nó do apoio da tesoura de banzo curvo e a chapa do contraventamento, criados pelo painel: o uso (quadros do GIF) e o 3D de perto.

xvfb-run -a -s "-screen 0 1760x1100x24" env QT_QPA_PLATFORM=xcb python tools/bench/capturar_as4r.py <pasta de saída>"""
import math
import os
import sys

if __name__ == "__main__":
    RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path[:0] = [RAIZ, os.path.join(RAIZ, "tools", "bench"), os.path.join(RAIZ, "tests")]
    import capturar_as4a
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    from tests.test_no_do_apoio_do_banzo_curvo_as4r import FINO, NO_PILAR, PERFIL_I, TUBO, coberta, no_banzo, tesoura
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    class Cena:
        def __init__(self, g) -> None:
            self.g, self.j = g, JanelaPrincipal()
            self.j.definir_projeto(g.projeto)
            self.w = self.j.abrir_vista_de_trabalho()
            self.w.resize(1700, 1000)
            self.w.acao_rotulos.setChecked(False)
            self.w.abrir_3d()

        def perto(self, ponto, escala: float, giro: float, altura: float) -> None:
            q = self.w.quadro_3d
            q.olhar(giro, altura)
            q.grab()
            q._ajustar = False                                                       # noqa: SLF001
            q.camera.alvo, q.camera.escala = tuple(ponto), escala

        def foto(self, nome: str) -> None:
            QTest.qWait(700)
            app.primaryScreen().grabWindow(self.w.winId()).save(os.path.join(saida, f"AS.4r-{nome}.png"))
            print(nome)

        def ligar(self, tipo: str, *pecas, quadro: str = "") -> None:
            self.w.usar(tipo)
            self.w._pecas_da_ligacao({p.id for p in pecas}, True)                    # noqa: SLF001
            if quadro:
                self.foto(quadro + "a")
            assert self.w.aplicar_ligacao(), self.w.statusBar().currentMessage()
            if quadro:
                self.foto(quadro + "b")

        def limpar(self) -> None:
            self.w.usar(qd.SELECIONAR)
            self.w.definir_selecao(())

    c = Cena(tesoura(montante=FINO, diagonal=FINO))
    b = c.g.b
    c.perto((0.35, 0.0, c.g.z + 0.05), 620.0, 262.0, 8.0)
    c.foto("gif-1")
    c.ligar(lgm.NO, b["M1"], b["BS1"], b["D1"], quadro="gif-2")
    c.limpar()
    c.foto("apoio-tubo-montante")
    c.w.hide()

    c = Cena(tesoura(**NO_PILAR))
    c.ligar(lgm.NO, c.g.pilar, c.g.b["BS1"], c.g.b["D1"])
    c.limpar()
    c.perto((0.35, 0.0, c.g.z), 620.0, 262.0, 8.0)
    c.foto("apoio-tubo-pilar")
    c.w.hide()

    g = tesoura(superior_curvo=PERFIL_I)
    g.b["M1"].angulo = math.pi / 2                                                  # a mesa do montante para o banzo, que não cabe entre as duas (D-4060)
    c = Cena(g)
    c.ligar(lgm.TOPO, c.g.b["BS1"], c.g.b["M1"])
    c.ligar(lgm.NO, c.g.b["M1"], c.g.b["BS1"], c.g.b["D1"])
    c.limpar()
    c.perto((0.35, 0.0, c.g.z + 0.05), 620.0, 250.0, 12.0)
    c.foto("apoio-perfil-i")
    capturar_as4a.folhas(c.g.projeto, c.g.e, saida, "AS.4r")
    c.w.hide()

    for nome, banzo in (("tubo", TUBO), ("perfil-i", PERFIL_I)):
        c = Cena(coberta(banzo))
        z = max(p[2] for q in no_banzo(c.g, 3.0) for p in (q.inicio, q.fim) if abs(p[0] - 3.0) < 0.01)
        alma = [q for k, q in c.g.b.items() if k[:3] in ("1|M", "1|D") and any(math.dist(p, (3.0, 0.0, z)) < 0.01 for p in (q.inicio, q.fim))]
        c.ligar(lgm.NO, c.g.b["1|BS1"], *alma)
        c.ligar(lgm.NO, c.g.b["1|BS1"], *no_banzo(c.g, 3.0))
        c.limpar()
        c.perto((3.0, 0.1, 7.6), 620.0, 235.0, 35.0)
        c.foto(f"contraventamento-{nome}")
        c.w.hide()
    sys.stdout.flush()
    os._exit(0)
