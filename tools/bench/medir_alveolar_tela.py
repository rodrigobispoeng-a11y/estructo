"""MT.2g: os comandos da laje alveolar no modelador, do comando até o quadro da planta (mediana e pior, em ms) e o que ele deixa
para depois do quadro. Meta: 50 ms até o quadro. TODOS=1 mostra cada volta.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/medir_alveolar_tela.py <raiz> [voltas=7]
A obra é a de `medir_pre_moldado.py`: 8 × 6 vãos e 4 pavimentos, 1.152 painéis. PERFIL=<pasta> grava um .prof de cada comando, até o quadro.
SEM_PLACA=1 tira o Render do VTK da conta: na nuvem ele é feito por software."""
from __future__ import annotations

import cProfile
import gc
import os
import statistics
import sys
import time


def main() -> None:
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QApplication
    app = QApplication([])
    from estructo_ui import coleta_lixo, prioridade_tela
    from estructo_ui.tema.qt import aplicar_tema
    coleta_lixo.instalar(app)
    aplicar_tema(app)
    prioridade_tela.instalar()
    from medir_pre_moldado import obra

    from estructo.modelo import alveolares as al
    from estructo.modelo import comandos as cm
    from estructo_ui.janela_principal import JanelaPrincipal
    voltas, pasta = int(sys.argv[2]) if len(sys.argv) > 2 else 7, os.environ.get("PERFIL")
    if os.environ.get("SEM_PLACA"):
        from estructo_ui.vista3d.renderer_vtk import RendererVTK
        RendererVTK.desenhar = lambda *_a, **_k: None
    projeto, e = obra()
    secao = al.secao_por_medidas("Teste 20", 1.20, 0.20, 6, 0.15, 0.14)
    for pav in e.pavimentos[1:]:
        cm.aplicar(e, al.distribuir_nas_lajes(e, [x.id for x in pav.lajes], secao, 0.05))
    j = JanelaPrincipal()
    j.resize(1700, 950)
    j.show()
    j.definir_projeto(projeto)
    ed = j.projeto.edificios[0]
    pav = ed.pavimentos[1]
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)

    def assentar(s: float) -> None:
        fim = time.perf_counter() + s
        while time.perf_counter() < fim:
            app.processEvents()
            time.sleep(0.002)
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def medir(nome: str, fazer) -> None:
        tempos, resto, perfil = [], [], cProfile.Profile() if pasta else None
        for k in range(voltas):
            assentar(0.6)
            gc.disable()
            if perfil:
                perfil.enable()
            t = time.perf_counter()
            if not j._executar_dominio(fazer(k)):
                raise SystemExit(j.statusBar().currentMessage())
            j.repaint()
            quadro = time.perf_counter()
            if perfil:
                perfil.disable()
            for _ in range(4):
                app.processEvents()
            tempos.append(1000 * (quadro - t))
            resto.append(1000 * (time.perf_counter() - quadro))
            gc.enable()
            assentar(0.6)
            j.desfazer_modelo()
        if perfil:
            os.makedirs(pasta, exist_ok=True)
            perfil.dump_stats(os.path.join(pasta, "".join(c if c.isalnum() else "_" for c in nome) + ".prof"))
        if os.environ.get("TODOS"):
            print("   ", [round(x) for x in tempos])
        print(f"{nome:46s} {statistics.median(tempos):8.1f} {max(tempos):8.1f}   depois {statistics.median(resto):8.1f}", flush=True)

    for vez, arranjo in enumerate(("Só planta", "Planta e 3D")):              # medidas diferentes em cada um: nada sai guardado do anterior
        j.definir_arranjo(arranjo)
        j.barra_topo.pavimento.setCurrentIndex(j.barra_topo.pavimento.findData(pav.id))
        assentar(3.0)
        medir(f"{arranjo}: mover a viga de 16 lajes", lambda k: cm.mover(ed, [pav.vigas[1 + k % 5].id], 0.0, 0.10 + 0.01 * k + 0.003 * vez))
        medir(f"{arranjo}: mudar a capa de 48 lajes", lambda k: al.alterar(ed, [x.id for x in pav.lajes], capa=0.06 + 0.005 * k + 0.002 * vez))
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    raiz = os.path.abspath(sys.argv[1])
    sys.path[:0] = [raiz, os.path.join(raiz, "tests")]
    os.chdir(raiz)
    os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1")
    os.environ.setdefault("ESTRUCTO_PREPARO_FOLHAS", "0")
    main()
