"""MET.22f: as chapas e os parafusos no 3D da tela: quanto demoram a aparecer, o giro com e sem eles, e o comando com eles ligados.

python tools/bench/medir_pecas_exatas.py [projeto.estructo | vãos em x,vãos em y,pisos = 10,5,3]
A janela abre fora da área de trabalho, sem tomar o foco: dá para medir com o computador em uso. Na nuvem, sob o xvfb, o OpenGL é por software e
do giro só vale a comparação."""
from __future__ import annotations

import itertools
import os
import statistics
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def malha(nx: int, ny: int, pisos: int):
    """Um prédio de aço com viga em todos os eixos e uma viga secundária por vão."""
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto
    from estructo.modelo import elementos as el
    from estructo.modelo import pre_moldado as pm
    pavs = [Pavimento("Fundação", 0.0, 1.0, "Fundação")]
    pavs += [Pavimento(f"Piso {k}", 4.0 * k, 4.0, "Cobertura" if k == pisos else "Tipo") for k in range(1, pisos + 1)]
    e = Edificio("Malha", "Residencial", tipo_estrutura=pm.METALICA, pavimentos=pavs)
    xs, ys = [6.0 * k for k in range(nx + 1)], [8.0 * k for k in range(ny + 1)]
    for k, (x, y) in enumerate([(x, y) for y in ys for x in xs], 1):
        p = el.Pilar(nome=f"P{k}", x=x, y=y, nasce_pavimento_id=pavs[0].id, morre_pavimento_id=pavs[-1].id)
        p.lances = [el.LancePilar(z.id, perfil="W 310 × 52,0") for z in pavs[1:]]
        e.pilares.append(p)
    for pav in pavs[1:]:
        linhas = [((a, y), (b, y), "W 360 × 44,6") for y in ys for a, b in itertools.pairwise(xs)]
        linhas += [((x, a), (x, b), "W 360 × 44,6") for x in xs for a, b in itertools.pairwise(ys)]
        linhas += [(((a + b) / 2, c), ((a + b) / 2, d), "W 310 × 38,7") for a, b in itertools.pairwise(xs) for c, d in itertools.pairwise(ys)]
        for k, (a, b, perfil) in enumerate(linhas, 1):
            pav.vigas.append(el.Viga(nome=f"V{k}", pontos=[a, b], perfil=perfil))
    return Projeto(obra=Obra("Medida"), edificios=[e])


def main(qual: str) -> None:
    from PySide6.QtCore import QEventLoop, Qt, QTimer
    from PySide6.QtGui import QSurfaceFormat
    from PySide6.QtWidgets import QApplication
    formato = QSurfaceFormat.defaultFormat()
    formato.setSwapInterval(0)
    QSurfaceFormat.setDefaultFormat(formato)
    app = QApplication([])
    from estructo.modelo import comandos as cm
    from estructo.modelo.arquivo import abrir
    from estructo_ui.janela_principal import JanelaPrincipal
    p = abrir(qual) if qual.endswith(".estructo") else malha(*map(int, qual.split(",")))
    j = JanelaPrincipal()
    j.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
    j.setWindowFlag(Qt.WindowType.WindowDoesNotAcceptFocus, True)
    if sys.platform == "win32":
        j.move(-20000, 0)
    j.resize(1680, 940)
    j.show()
    j.definir_projeto(p)
    e = j.projeto.edificios[0]
    j.definir_arranjo("Planta e 3D")
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    v, c = j.vista_principal.vista3d, j.pecas_exatas
    r = v.renderer

    def esperar(condicao, limite: float = 180.0) -> float:
        t = time.perf_counter()
        while not condicao():
            if time.perf_counter() - t > limite:
                raise TimeoutError("a medida não terminou")
            laco = QEventLoop()
            QTimer.singleShot(5, laco.quit)
            laco.exec()
        return time.perf_counter() - t

    def parado(segundos: float) -> None:
        fim = time.perf_counter() + segundos
        esperar(lambda: time.perf_counter() > fim)

    def quadro() -> None:
        v.desenhar_agora()
        v.janela.WaitForCompletion()

    def giro() -> str:
        camera, tempos = r.ren.GetActiveCamera(), []
        for _ in range(65):
            t = time.perf_counter()
            camera.Azimuth(4)
            r.ren.ResetCameraClippingRange()
            quadro()
            tempos.append(1000 * (time.perf_counter() - t))
        tempos = tempos[5:]
        return f"{statistics.median(tempos):.1f} ms por quadro (pior {max(tempos):.1f})"

    def mudar() -> str:
        """Trocar o perfil de uma viga, do comando ao quadro na tela."""
        viga, tempos = e.pavimentos[-1].vigas[0], []
        outros = [q for q in ("W 310 × 52,0", "W 360 × 44,6") if q != viga.perfil]
        for perfil in [outros[0], viga.perfil] * 5:
            t = time.perf_counter()
            j._executar_dominio(cm.alterar(e, viga.id, perfil=perfil))
            quadro()
            tempos.append(1000 * (time.perf_counter() - t))
            if next(q for q in e.pavimentos[-1].vigas if q.id == viga.id).perfil != perfil:
                raise RuntimeError("o comando foi recusado")
            parado(0.15)
        return f"{statistics.median(tempos[2:]):.0f} ms (pior {max(tempos[2:]):.0f})"

    def em_dia() -> bool:
        return not v.cena.detalhe_em_falta and c._conta is None and not c._espera.isActive() and not r.malhas_pendentes()
    esperar(lambda: not v.cena.carga_pendente() and v.cena.por_elemento and not r.malhas_pendentes())
    parado(4.0)
    if hasattr(v.janela, "SetSwapControl"):
        v.janela.MakeCurrent()
        v.janela.SetSwapControl(0)                           # sem esperar o monitor: o quadro inteiro, e não múltiplos de 1/60 s
    placa = [x for x in v.janela.ReportCapabilities().splitlines() if "renderer string" in x.lower()]
    print(*placa)
    print(f"{len(e.pilares)} pilares, {sum(len(x.vigas) for x in e.pavimentos)} vigas; janela 3D {v.width()} × {v.height()}")
    print("sem as peças: giro", giro())
    print("sem as peças: trocar o perfil de uma viga", mudar(), flush=True)
    t = time.perf_counter()
    c.alternar("pecas", True)
    c.alternar("nomes", True)
    esperar(em_dia)
    quadro()
    d = v.cena.detalhe
    print(f"as peças aparecem em {time.perf_counter() - t:.1f} s ({len(d.solidos)} sólidos, {sum(len(s.triangulos) for s in d.solidos)} triângulos, "
          f"{len(d.rotulos)} nomes)", flush=True)
    parado(3.0)
    print("com as peças e os nomes: giro", giro())
    c.alternar("nomes", False)
    print("com as peças, sem os nomes: giro", giro())
    c.alternar("nomes", True)
    print("com as peças: trocar o perfil de uma viga", mudar(), flush=True)
    t = time.perf_counter()
    esperar(em_dia)
    print(f"as peças voltam {time.perf_counter() - t:.1f} s depois da última edição")
    t = time.perf_counter()
    c.alternar("pecas", False)
    c.alternar("nomes", False)
    quadro()
    print(f"desligar: {1000 * (time.perf_counter() - t):.0f} ms", flush=True)
    app.processEvents()


if __name__ == "__main__":
    sys.path.insert(0, str(RAIZ))
    main(sys.argv[1] if len(sys.argv) > 1 else "10,5,3")
    sys.stdout.flush()
    os._exit(0)
