"""Capturas da AS.2n (marca da peça escolhida no painel e no 3D): xvfb-run python tools/bench/capturar_as2n.py <pasta> [obra.estructo], com
QT_SCALE_FACTOR=2 para a mensagem. Sem arquivo, o galpão dos testes. As capturas de uma obra não vão para o repositório."""
from __future__ import annotations

import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(pasta: str, arquivo: str = "") -> None:
    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtWidgets import QApplication, QSplitter
    app = QApplication.instance() or QApplication([])
    from test_vistas_de_trabalho_met20c import _galpao

    from estructo.cena3d import Camera
    from estructo.modelo.arquivo import abrir
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    if arquivo:
        p = abrir(arquivo)
        p = p[0] if isinstance(p, tuple) else p
    else:
        p, _e = _galpao()

    def pausa(ms: int) -> None:
        """Pelo laço de eventos, que larga o interpretador para as outras linhas; o `QTest.qWait` não larga."""
        laco = QEventLoop()
        QTimer.singleShot(ms, laco.quit)
        laco.exec()

    def esperar(pronto) -> None:
        fim = time.monotonic() + 40.0
        while not pronto() and time.monotonic() < fim:
            pausa(20)
    j = JanelaPrincipal()
    j.resize(1500, 860)
    j.show()
    j.definir_projeto(p)
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.definir_arranjo("Planta e 3D")
    e = p.edificios[0]
    esperar(lambda: any(x.isVisible() and x.cena.por_elemento and not x.cena.carga_pendente() for x in j.findChildren(Vista3D)))
    v = next(x for x in j.findChildren(Vista3D) if x.isVisible())
    divisor = v.parentWidget()
    while not isinstance(divisor, QSplitter):
        divisor = divisor.parentWidget()
    divisor.setSizes([60, 1300])
    v.definir_modo("edificio")
    pausa(1500)
    v._concluir_recorte()  # noqa: SLF001

    def quadro(nome: str, ids, perto: float) -> None:
        t = time.perf_counter()
        j._selecionar_do_3d(ids)  # noqa: SLF001
        clique = time.perf_counter() - t
        esperar(j.marcas._em_dia)  # noqa: SLF001
        print(f"{nome}: clique {1000 * clique:.0f} ms, marca à vista em {1000 * (time.perf_counter() - t):.0f} ms; "
              f"{j.inspector.marca.marca.text()} | {j.inspector.marca.detalhe.text()}")
        c = [q.centro for q in j.marcas.escolha.pecas if q.centro]
        mira = tuple(sum(x[k] for x in c) / len(c) for k in range(3))
        v.renderer.definir_camera(Camera(alvo=mira, posicao=tuple(a + perto * d for a, d in zip(mira, (0.6, -1.4, 0.8)))))
        v.desenhar()
        pausa(1200)
        v.desenhar_agora()
        pausa(300)
        app.primaryScreen().grabWindow(j.winId()).save(str(saida / f"as2n-{nome}.png"))
    pilar = next(x for x in e.pilares if x.lances[0].perfil)
    vigas = [x for pav in e.pavimentos for x in pav.vigas if x.perfil]
    perto_do_pilar = sorted(vigas, key=lambda x: min(abs(q[0] - pilar.x) + abs(q[1] - pilar.y) for q in x.pontos))
    quadro("1-pilar", {pilar.id}, 7.0)
    quadro("2-viga", {perto_do_pilar[0].id}, 7.0)
    quadro("3-varias", {pilar.id, *(x.id for x in perto_do_pilar[:4])}, 10.0)
    j._selecionar_do_3d({perto_do_pilar[0].id})  # noqa: SLF001
    j.marcas.escolher_iguais()
    quadro("4-iguais", j._selecao_3d, 28.0)  # noqa: SLF001
    j.hide()


if __name__ == "__main__":
    main(*sys.argv[1:])
