"""MT.2: do comando de mover um pilar até o 3D do modelador em dia, num galpão metálico (mediana e pior, em ms). Meta: 50 ms.

xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/medir_3d_apos_comando.py <raiz> [porticos=13] [voltas=12]
O Render do VTK fica de fora: na nuvem ele é feito por software."""
import os
import statistics
import sys
import time


def main() -> None:
    porticos, voltas = (int(sys.argv[k]) if len(sys.argv) > k else d for k, d in ((2, 13), (3, 12)))
    from PySide6.QtWidgets import QApplication
    app = QApplication([])
    from estructo.modelo import comandos as cm
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.vista3d.renderer_vtk import RendererVTK
    from tests.test_macros_metalicas_met20d import _galpao, _por, _superiores, _tesoura
    quadros: list[float] = []
    RendererVTK.desenhar = lambda *_a, **_k: quadros.append(time.perf_counter())
    projeto, e = _galpao(porticos)
    t = _tesoura(e, quantidade=porticos)
    _por(e, cj.TERCAS, base=_superiores(t))
    j = JanelaPrincipal()
    j.resize(1700, 950)
    j.show()
    j.definir_projeto(projeto)
    ed = j.projeto.edificios[0]
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.definir_arranjo("Planta e 3D")

    def assentar(s: float) -> None:
        fim = time.perf_counter() + s
        while time.perf_counter() < fim:
            app.processEvents()
            time.sleep(0.0005)
    assentar(3.0)
    tempos = []
    for k in range(voltas):
        assentar(0.4)
        quadros.clear()
        comeco = time.perf_counter()
        if not j._executar_dominio(cm.mover(ed, [ed.pilares[k % len(ed.pilares)].id], 0.05, 0.0)):
            raise SystemExit(j.statusBar().currentMessage())
        assentar(0.5)
        tempos.append(1000 * (quadros[-1] - comeco))
    print(f"{len(ed.pilares)} pilares, {len(ed.barras_metalicas)} barras: 3D em dia {statistics.median(tempos):.1f} (pior {max(tempos):.1f}) ms", flush=True)
    os._exit(0)


if __name__ == "__main__":
    raiz = os.path.abspath(sys.argv[1])
    sys.path[:0] = [raiz]
    os.chdir(raiz)
    os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1")
    os.environ.setdefault("ESTRUCTO_PREPARO_FOLHAS", "0")
    main()
