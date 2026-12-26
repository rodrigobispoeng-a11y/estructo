"""MET.25e: as soldas no mapa de cores do 3D.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met25e.py <pasta de saída>"""
from __future__ import annotations

import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def main(pasta: Path) -> None:
    from capturar_met25b import montar
    from PySide6.QtWidgets import QApplication

    from estructo import execucao_global as eg
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    pasta.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    g = montar()
    r = eg.executar(g.projeto, g.e, ("metalicas",), processos=1)
    print(len(r.metalicas.soldas), "soldas")
    j = JanelaPrincipal()
    j.resize(1760, 1000)
    j.show()
    j.definir_projeto(g.projeto)
    j.resultado_global = (g.e.id, r, "", 0.0)
    v = Vista3D(j)
    v.cena.carregar(g.e)
    j._vistas_3d = lambda: [v]
    v.setWindowTitle("Modelo 3D")
    v.setParent(None)
    v.resize(1400, 900)
    v.show()

    def girar(n=30):
        for _ in range(n):
            app.processEvents()
            time.sleep(0.01)

    def foto(nome, caixa=None):
        v.cena.enquadrar(caixa=caixa)
        v.desenhar()
        girar()
        v.screen().grabWindow(v.winId()).save(str(pasta / f"met25e-{nome}.png"))
    girar()
    t = time.perf_counter()
    assert j.alternar_mapa(True)
    j.escolher_criterio_do_mapa("soldas")
    print("ligar o mapa: %.0f ms" % (1000 * (time.perf_counter() - t)))
    foto("1-geral")
    for k, (nome, dono) in enumerate((("chapa-de-topo", g.p1), ("enrijecedores", g.p2), ("viga-soldada", g.p3)), 2):
        ids = {i for s in g.e.soldas_metalicas if dono.id in (s.principal, *s.secundarias) for i in s.secundarias}
        caixas = [p.caixa for i in ids for p in v.cena.por_elemento.get(i, ()) if p.elemento_id != dono.id]
        if not caixas:
            continue
        pequenas = [c for c in caixas if max(c[3] - c[0], c[4] - c[1]) < 1.0] or caixas
        c0 = pequenas[0]
        perto = [c for c in pequenas if abs(c[2] - c0[2]) < 0.8]
        m = 0.15
        foto(f"{k}-{nome}", (*(min(c[n] for c in perto) - m for n in range(3)), *(max(c[n] for c in perto) + m for n in range(3, 6))))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
