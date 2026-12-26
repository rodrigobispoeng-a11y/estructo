"""MET.9q: capturas do suporte da longarina: 3D de perto, painel da macro e pranchas de fabricação do galpão dos testes, com os suportes calculados.

QT_QPA_PLATFORM=xcb QT_SCALE_FACTOR=1.5 xvfb-run -a -s "-screen 0 2700x1700x24" python tools/bench/capturar_met9q.py <pasta de saída> 3d|painel|folhas"""
import os
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def montar(importar: bool = True):
    from estructo.aplicacoes import importar_suportes as sp
    from estructo.modelo import comandos as cm
    from tests.test_suporte_da_longarina_met9q import galpao
    from tests.test_suporte_da_terca_met9m import _resultado
    p, e = galpao()
    if importar:
        r = sp.importar(e, _resultado(p, e))
        print(r.lugares, r.fora)
        cm.Historico(p).executar(r.diferenca)
    return p, e


def folhas(saida: Path) -> None:
    import tempfile

    from estructo.desenho import etapas_detalhamento as ed
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import saida_folha
    from estructo.modelo import comandos as cm
    from tools.bench.capturar_pre11d import png
    p, e = montar()
    r = ed.estrutura_metalica(p, e)
    print("\n".join(r.avisos))
    cm.aplicar(e, r.diferenca)
    g = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    e.folhas += g.novas
    cm.aplicar(e, g.diferenca)
    tmp = Path(tempfile.mkdtemp()) / "f.pdf"
    for k, f in enumerate(e.folhas, 1):
        saida_folha.exportar_pdf(p, e, f, tmp, p.criterios_pranchas)
        print(k, f.titulo, f.formato)
        png(tmp, saida / f"met-9q-folha-{k:02d}.png", 110)


def painel(app, saida: Path) -> None:
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    j.definir_projeto(montar(importar=False)[0])
    v = j.abrir_vista_de_trabalho()
    v.resize(1700, 1000)
    v.acao_rotulos.setChecked(False)
    v.abrir_3d()
    v.usar(lgm.SUPORTE_DA_LONGARINA)
    v._pecas_da_ligacao({b.id for b in j.projeto.edificios[0].barras_metalicas if b.funcao == bm.LONGARINA}, True)
    q = v.quadro_3d
    q.olhar(235.0, 18.0)
    q.grab()
    q._ajustar = False
    q.camera.alvo, q.camera.escala = (0.0, 0.0, 3.0), 500.0
    for _ in range(60):
        app.processEvents()
        time.sleep(0.02)
    v.grab().save(str(saida / "met-9q-painel.png"))


def de_perto(app, saida: Path) -> None:
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.vista3d.widget import Vista3D
    _p, e = montar()
    e.conjuntos_metalicos = [c for c in e.conjuntos_metalicos if c.tipo not in (cj.COBRIR, cj.REVESTIR)]
    pilares = {p.nome: p for p in e.pilares}
    print({n: (p.x, p.y) for n, p in pilares.items()})
    vista = Vista3D(fundo_escuro=False)
    vista.resize(1700, 1050)
    vista.show()
    vista.renderer.malhas_em_segundo_plano = False
    vista.carregar(e)
    for _ in range(40):                                  # o enquadramento da abertura vem antes da câmera daqui
        app.processEvents()
        time.sleep(0.02)
    alturas = sorted({round(b.inicio[2], 3) for b in e.barras_metalicas if b.funcao == "Longarina"})
    z = alturas[len(alturas) // 2]
    for nome, alvo, direcao, longe in (("lateral", (0.0, 5.0, z), (0.75, 0.55, -0.35), 1.6), ("oitao", (6.0, 0.0, z), (0.55, 0.75, -0.35), 1.6),
                                       ("canto", (0.0, 0.0, z), (0.6, 0.7, -0.4), 1.8), ("por-dentro", (0.0, 0.0, z), (-0.7, -0.6, -0.4), 1.8),
                                       ("geral", (6.0, 7.0, 3.0), (0.6, 0.7, -0.35), 24.0)):
        cam = vista.renderer.ren.GetActiveCamera()
        cam.SetFocalPoint(*alvo)
        cam.SetPosition(*(a - d * longe for a, d in zip(alvo, direcao)))
        cam.SetViewUp(0, 0, 1)
        vista.renderer.ren.ResetCameraClippingRange()
        fim = time.perf_counter() + 1.5
        while time.perf_counter() < fim:
            vista.renderer.ren.GetRenderWindow().Render()
            app.processEvents()
            time.sleep(0.05)
        app.primaryScreen().grabWindow(vista.winId()).save(str(saida / f"met-9q-{nome}.png"))


def main(saida: Path, qual: str) -> None:
    saida.mkdir(parents=True, exist_ok=True)
    if qual == "folhas":
        folhas(saida)
        return
    from PySide6.QtWidgets import QApplication

    from estructo_ui.tema.qt import aplicar_tema
    app = QApplication([])
    aplicar_tema(app)
    (painel if qual == "painel" else de_perto)(app, saida)


if __name__ == "__main__":
    sys.path.insert(0, str(RAIZ))
    main(Path(sys.argv[1]), sys.argv[2])
    sys.stdout.flush()
    os._exit(0)
