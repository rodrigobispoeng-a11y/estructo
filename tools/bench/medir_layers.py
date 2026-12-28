"""MT.2: tempo dos comandos da caixa de layers até a tela pintada: planta, 3D do modelador e vistas de trabalho.

    [PERFIL=<pasta>] [SEM_PLACA=1] xvfb-run -a -s "-screen 0 1700x950x24" python tools/bench/medir_layers.py <raiz> [projeto.estr | projeto.pkl] [voltas=5]
"""
from __future__ import annotations

import cProfile
import gc
import os
import pickle
import statistics
import sys
import time
from pathlib import Path

RAIZ = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(RAIZ))


def main() -> None:
    from PySide6.QtWidgets import QApplication, QMessageBox
    app = QApplication([])
    from estructo.modelo import arquivo
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    QMessageBox.exec = lambda *_a, **_k: QMessageBox.StandardButton.Ok
    if os.environ.get("SEM_PLACA"):                                  # sem o quadro do OpenGL por software
        from estructo_ui.vista3d.renderer_vtk import RendererVTK
        RendererVTK.desenhar = lambda *_a, **_k: None
    caminho = Path(sys.argv[2]) if len(sys.argv) > 2 else RAIZ / "exemplos" / "Edificio-exemplo-completo.estr"
    voltas, pasta = int(sys.argv[3]) if len(sys.argv) > 3 else 5, os.environ.get("PERFIL")
    projeto = pickle.loads(caminho.read_bytes()) if caminho.suffix == ".pkl" else arquivo.abrir(caminho)
    j = JanelaPrincipal()
    j.resize(1700, 950)
    j.show()
    j.definir_projeto(projeto)
    ed = j.projeto.edificios[0]
    ed_layer = ["vigas", "pilares"] if any(p.vigas for p in ed.pavimentos) else ["tercas", "diagonais"]

    def assentar(s: float) -> None:
        fim = time.perf_counter() + s
        while time.perf_counter() < fim:
            app.processEvents()
            time.sleep(0.002)

    def medir(nome: str, fazer, telas) -> None:
        tempos, perfil = [], cProfile.Profile()
        for k in range(voltas):
            assentar(0.4)
            gc.disable()
            t = time.perf_counter()
            if pasta:
                perfil.enable()
            fazer(k)
            for _ in range(3):
                app.processEvents()
            for w in telas():                                         # o quadro que o comando pediu já saiu; na plataforma sem janela, força
                if app.platformName() == "offscreen":
                    w.repaint()
            perfil.disable()
            tempos.append(1000 * (time.perf_counter() - t))
            gc.enable()
        if pasta:
            os.makedirs(pasta, exist_ok=True)
            perfil.dump_stats(os.path.join(pasta, "".join(c if c.isalnum() else "_" for c in nome) + ".prof"))
        print(f"{nome:46s} {statistics.median(tempos):8.1f} {max(tempos):8.1f}{'   ACIMA' if statistics.median(tempos) > 50 else ''}", flush=True)

    def series(onde: str, telas) -> None:
        medir(f"{onde}: ocultar e reexibir um layer", lambda k: j.layers.aplicar("reexibir" if k % 2 else "ocultar", None if k % 2 else ed_layer[:1]), telas)
        j.layers.aplicar("reexibir")
        medir(f"{onde}: isolar e voltar", lambda k: j.layers.aplicar("anterior") if k % 2 else j.layers.aplicar("isolar", ed_layer[1:]), telas)
        j.layers.aplicar("reexibir")
        medir(f"{onde}: congelar e descongelar", lambda k: j.layers.aplicar("descongelar" if k % 2 else "congelar", None if k % 2 else ed_layer[:1]), telas)
        j.layers.aplicar("descongelar")
        medir(f"{onde}: bloquear e desbloquear", lambda k: j.layers.aplicar("desbloquear" if k % 2 else "bloquear", None if k % 2 else ed_layer[:1]), telas)
        j.layers.aplicar("desbloquear")

    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.definir_arranjo("Planta e 3D")
    j.barra_topo.pavimento.setCurrentIndex(j.barra_topo.pavimento.findData(ed.pavimentos[-1 if ed.barras_metalicas else len(ed.pavimentos) // 2].id))
    assentar(6.0)
    medir("abrir a caixa de layers", lambda k: (j.layers.caixa.close() if k and j.layers.caixa else None, j.registro.executar("modelo.layers")), lambda: [j.layers.caixa])
    series("modelador", lambda: [j])
    if ed.barras_metalicas:
        from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
        w = JanelaVistaTrabalho(None, ed, lambda _d: True, layers_de=lambda _e: j.layers.do(ed))
        w.resize(1600, 900)
        w.show()
        w.abrir_3d()
        assentar(2.0)
        original = j.layers.aplicar
        j.layers.aplicar = lambda *a: (original(*a), w.layers_mudaram())
        series("Estrutura 3D", lambda: [w])


if __name__ == "__main__":
    main()
