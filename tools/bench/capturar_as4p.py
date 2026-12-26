"""AS.4p: a chapa de nó no banzo curvo, criada pelo painel em cada nó dos dois banzos em arco: o uso (quadros do GIF), o 3D de perto e as folhas.

xvfb-run -a -s "-screen 0 1760x1100x24" env QT_QPA_PLATFORM=xcb python tools/bench/capturar_as4p.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path[:0] = [RAIZ, os.path.join(RAIZ, "tools", "bench"), os.path.join(RAIZ, "tests")]
    import capturar_as4a
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    from tests.test_chapa_de_no_no_banzo_curvo_as4p import PERFIL_I, no, tesoura
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    g = tesoura(PERFIL_I, cj.PARALELO, inferior_do_curvo=PERFIL_I, altura=0.8)
    j = JanelaPrincipal()
    j.definir_projeto(g.projeto)
    w = j.abrir_vista_de_trabalho()
    w.resize(1700, 1000)
    w.acao_rotulos.setChecked(False)
    w.abrir_3d()
    q = w.quadro_3d

    def foto(nome: str) -> None:
        QTest.qWait(700)
        app.primaryScreen().grabWindow(w.winId()).save(os.path.join(saida, f"AS.4p-{nome}.png"))
        print(nome)

    def perto(ponto, escala: float, giro: float = 262.0, altura: float = 8.0) -> None:
        q.olhar(giro, altura)
        q.grab()
        q._ajustar = False                                                           # noqa: SLF001
        q.camera.alvo, q.camera.escala = tuple(ponto), escala
    TESOURA = (6.0, 0.0, 6.6), 118.0
    perto(*TESOURA)
    foto("gif-1")
    passo = 2
    for banzo, xs in (("BS1", (1.5, 3.0, 4.5, 6.0, 7.5, 9.0, 10.5)), ("BI1", (1.5, 3.0, 4.5, 6.0, 7.5, 9.0, 10.5))):
        for x in xs:
            pecas = no(g, banzo, x)
            if len(pecas) < 2:
                continue
            w.usar(lgm.NO)
            w._pecas_da_ligacao({p.id for p in pecas}, True)                         # noqa: SLF001
            if (banzo, x) in (("BS1", 3.0), ("BI1", 6.0)):
                z = max(max(p.inicio[2], p.fim[2]) for p in pecas[1:]) if banzo == "BS1" else min(min(p.inicio[2], p.fim[2]) for p in pecas[1:])
                perto((x, 0.0, z - 0.1 if banzo == "BS1" else z + 0.1), 900.0, 250.0, 12.0)
                foto(f"gif-{passo}")
                passo += 1
            assert w.aplicar_ligacao(), w.statusBar().currentMessage()
            if (banzo, x) in (("BS1", 3.0), ("BI1", 6.0)):
                foto(f"gif-{passo}")
                passo += 1
    w.usar(qd.SELECIONAR)
    w.definir_selecao(())
    perto(*TESOURA)
    foto(f"gif-{passo}")
    perto((3.0, 0.0, 7.2), 420.0, 255.0, 10.0)
    foto("3d-de-perto")
    w.hide()
    capturar_as4a.folhas(g.projeto, g.e, saida, "AS.4p")
    sys.stdout.flush()
    os._exit(0)
