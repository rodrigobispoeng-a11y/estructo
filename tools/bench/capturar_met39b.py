"""MET.39b: o galpão com contraventamentos de barra redonda, com a chapa de ponta e o esticador nas folhas da metálica e no 3D da tela.

xvfb-run -a -s "-screen 0 1920x1200x24" python tools/bench/capturar_met39b.py <pasta de saída> [folhas|3d]"""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench"), str(RAIZ / "tests")]
PERFIL, PREFIXO = 'Ø 3/4"', "met39b"                # outro roteiro os troca (`capturar_met39c`)
VISTAS = ()


def obra():
    from tests.test_pontas_do_tirante_met39b import galpao
    p, e, *_ = galpao(PERFIL)
    return p, e


def folhas(pasta: Path) -> None:
    from capturar_pre11d import png

    from estructo.desenho import etapas_detalhamento as ed
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import saida_folha
    from estructo.modelo import comandos as cm
    p, e = obra()
    cm.aplicar(e, ed.estrutura_metalica(p, e).diferenca)
    g = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    print("\n".join(g.resumo), "não couberam:", g.nao_couberam)
    e.folhas += g.novas
    cm.aplicar(e, g.diferenca)
    tmp = Path(tempfile.mkdtemp())
    for k, f in enumerate(e.folhas, 1):
        saida_folha.exportar_pdf(p, e, f, tmp / "f.pdf", p.criterios_pranchas)
        print(k, f.titulo)
        png(tmp / "f.pdf", pasta / f"{PREFIXO}-folha-{k:02d}.png", 110)


def main(pasta: Path, quais: list[str]) -> None:
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    pasta.mkdir(parents=True, exist_ok=True)
    if not quais or "folhas" in quais:
        folhas(pasta)
    if not quais or "3d" in quais:
        no_3d(app, pasta)


def no_3d(app, pasta: Path) -> None:
    import time

    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtTest import QTest

    from estructo.aco import fabricacao as fb
    from estructo.cena3d import Camera
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    p, _e = obra()
    j = JanelaPrincipal()
    j.resize(1680, 940)
    j.show()
    j.definir_projeto(p)
    e = j.projeto.edificios[0]
    j.definir_arranjo("Planta e 3D")
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    v = j.vista_principal.vista3d

    def esperar(condicao, limite: float = 60.0) -> None:
        t = time.perf_counter()
        while not condicao() and time.perf_counter() - t < limite:
            laco = QEventLoop()
            QTimer.singleShot(10, laco.quit)
            laco.exec()
    esperar(lambda: not v.cena.carga_pendente() and v.cena.por_elemento)
    j.pecas_exatas.alternar("pecas", True)
    esperar(lambda: v.cena.detalhe is not None)
    vistas = VISTAS
    if not vistas:
        centro = next(iter(fb.nos_da_fabricacao(e, p.criterios).esticadas.values()))[0]
        vistas = (("geral", (3.0, 0.0, 2.0), 3.2), ("no-do-pe", (0.25, 0.0, 0.2), 0.4), ("esticador", tuple(x / 1000 for x in centro), 0.35),
                  ("cruzamento", (3.0, 0.0, 2.0), 0.35))
    for nome, alvo, meia in vistas:
        x, y, z = alvo
        v.renderer.definir_camera(Camera(alvo=alvo, posicao=(x + 1.2 * meia, y - 2.6 * meia, z + 0.9 * meia), escala_ortogonal=meia))
        v.desenhar()
        QTest.qWait(1000)
        v.desenhar_agora()
        QTest.qWait(300)
        app.primaryScreen().grabWindow(v.winId()).save(str(pasta / f"{PREFIXO}-3d-{nome}.png"))


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2:])
