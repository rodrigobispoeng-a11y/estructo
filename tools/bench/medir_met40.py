"""MET.40: o que custa passar o mouse sobre as ligações numa obra metálica grande, na janela 3D e na vista de trabalho.

python tools/bench/medir_met40.py [projeto.estructo | vãos em x,vãos em y,pisos = 10,5,3]
Mede a conta de cada passo do mouse e, quando a caixa muda, o quadro. Não toca no mouse do Windows. As janelas abrem fora da área de trabalho, sem foco."""
from __future__ import annotations

import os
import statistics
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
PASSOS = 24                       # do caminho do mouse, em cada direção da janela


def resumo(tempos: list[float]) -> str:
    if not tempos:
        return "nenhum"
    t = sorted(tempos)
    return f"{len(t)} passos, mediana {statistics.median(t):.1f} ms, 95 % até {t[int(0.95 * (len(t) - 1))]:.1f}, pior {t[-1]:.1f}"


def main(qual: str) -> None:
    from PySide6.QtCore import QEventLoop, QPointF, Qt, QTimer
    from PySide6.QtWidgets import QApplication
    app = QApplication([])

    def esperar(ms: int) -> None:
        laco = QEventLoop()                  # o QTest.qWait não avisa que a tela parou, e a linha de fundo cede 2 s por peça
        QTimer.singleShot(ms, laco.quit)
        laco.exec()
    from medir_pecas_exatas import malha

    from estructo.geometria import ligacoes_metalicas as gl
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo.modelo.arquivo import abrir
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.vista3d.widget import Vista3D
    from estructo_ui.vista_trabalho.quadro import SELECIONAR
    p = abrir(qual) if qual.endswith(".estructo") else malha(*map(int, qual.split(",")))
    j = JanelaPrincipal()
    j.definir_projeto(p)
    e = j.projeto.edificios[0]
    if not e.ligacoes_metalicas:
        vigas = [x.id for pav in e.pavimentos for x in pav.vigas]
        novas = gl.candidatas(e, lgm.TOPO, [*(x.id for x in e.pilares), *vigas], {})
        j._executar_dominio(lgm.lancar(e, novas))  # noqa: SLF001
    print(f"{len(e.pilares)} pilares, {sum(len(x.vigas) for x in e.pavimentos)} vigas, {len(e.ligacoes_metalicas)} ligações", flush=True)

    def fora_da_tela(w) -> None:
        w.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        if sys.platform == "win32":
            w.move(-20000, 0)
        w.resize(1680, 940)
        w.show()
        esperar(1500)

    v = Vista3D()
    fora_da_tela(v)
    v.carregar(e)
    inicio, fim = time.perf_counter(), time.perf_counter() + 300
    while (v.cena.carga_pendente() or v.renderer.malhas_pendentes()) and time.perf_counter() < fim:
        esperar(50)
    if v.cena.carga_pendente() or v.renderer.malhas_pendentes():
        print("a cena não terminou de carregar: os números da janela 3D não valem", flush=True)
    print(f"a cena com as chapas chegou em {time.perf_counter() - inicio:.0f} s", flush=True)
    r = v.renderer
    print(*(x for x in v.janela.ReportCapabilities().splitlines() if "renderer string" in x.lower()))
    t = time.perf_counter()
    v._todas_as_caixas.achar(e, r.pontos_na_tela, (0, 0), 4)  # noqa: SLF001
    print(f"montar as caixas ao abrir: {1000 * (time.perf_counter() - t):.0f} ms", flush=True)
    tempos = []
    for _ in range(5):
        v._esquecer_caixas()  # noqa: SLF001
        t = time.perf_counter()
        v._todas_as_caixas.achar(e, r.pontos_na_tela, (0, 0), 4)  # noqa: SLF001
        tempos.append(1000 * (time.perf_counter() - t))
    print(f"depois de um comando: {statistics.median(tempos):.0f} ms", flush=True)

    def passear(rotulo: str) -> None:
        r.desenhar()
        largura, altura = r.ren.GetSize()
        sem, com, mudou, acesas = [], [], [], set()
        original, tocou = r.ponto_na_superficie, []
        r.ponto_na_superficie = lambda *a, **k: (tocou.append(1), original(*a, **k))[1]
        for i in range(PASSOS):
            for k in range(PASSOS):
                antes, x, y = v.apontada, int((k + 0.5) * largura / PASSOS), int((i + 0.5) * altura / PASSOS)
                tocou.clear()
                t = time.perf_counter()
                v.apontar_caixa(x, y)
                v.janela.WaitForCompletion()
                t = 1000 * (time.perf_counter() - t)
                (mudou if v.apontada != antes else com if tocou else sem).append(t)
                if v.apontada is not None:
                    acesas.add(v.apontada.ligacao)
        r.ponto_na_superficie = original
        v.apontar_caixa(None)
        print(f"janela 3D, {rotulo} ({len(acesas)} ligações acesas)\n  fora de caixa ou na mesma: {resumo(sem)}\n  procurando a face sob o mouse: {resumo(com)}"
              f"\n  a caixa mudou, com o quadro: {resumo(mudou)}", flush=True)

    passear("prédio inteiro")
    x = e.ligacoes_metalicas[len(e.ligacoes_metalicas) // 2]
    v.enquadrar([i for i in x.criadas.values() if v.cena.existe(i)])
    camera = r.ren.GetActiveCamera()
    camera.SetParallelScale(8 * camera.GetParallelScale())
    camera.Dolly(1 / 8)
    r.ren.ResetCameraClippingRange()
    passear("de perto")
    v.hide()

    w = j.abrir_vista_de_trabalho()
    fora_da_tela(w)
    w.abrir_3d()
    w.usar(SELECIONAR)
    q = w.quadro
    q.grab()
    q.editor.apontar_caixa(QPointF(1, 1))
    conta, quadro = [], []
    for i in range(PASSOS):
        for k in range(PASSOS):
            antes = q.editor.apontada
            t = time.perf_counter()
            q.editor.apontar_caixa(QPointF((k + 0.5) * q.width() / PASSOS, (i + 0.5) * q.height() / PASSOS))
            conta.append(1000 * (time.perf_counter() - t))
            if q.editor.apontada != antes:
                q.repaint()
                quadro.append(1000 * (time.perf_counter() - t))
    print(f"vista de trabalho em 3D, prédio inteiro\n  a conta: {resumo(conta)}\n  a caixa mudou, com o quadro: {resumo(quadro)}", flush=True)
    app.processEvents()


if __name__ == "__main__":
    sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]
    main(sys.argv[1] if len(sys.argv) > 1 else "10,5,3")
    sys.stdout.flush()
    os._exit(0)
