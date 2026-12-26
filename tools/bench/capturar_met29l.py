"""Capturas da MET.29l (tubos no nó de treliça): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met29l.py <pasta> [perfil] [3d ou -] [banzo] [item].

Com «3d», só a janela principal, com o nó em 3D cheio. `banzo`: o perfil do banzo em tubo (MET.29m); `item`: o começo do nome dos arquivos.

O pilar treliçado dos testes, sem dados de obra, com as diagonais em tubo. Calcula os nós do meio e leva o detalhe ao 3D.
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def principal(j, app, x, arquivo: Path, de=(-0.75, -1.0, 0.3), longe: float = 1.0) -> None:
    import os
    from dataclasses import replace

    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QSplitter

    from estructo_ui.vista3d.widget import Vista3D
    j.resize(1760, 1000)
    j.show()
    j.trocar_etapa(2)
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.definir_arranjo("Planta e 3D")
    QTest.qWait(1500)
    (v3,) = [v for v in j.findChildren(Vista3D) if v.isVisible()]
    divisor = v3.parentWidget()
    while not isinstance(divisor, QSplitter):
        divisor = divisor.parentWidget()
    divisor.setSizes([200, 1200])
    v3.definir_modo("edificio")
    QTest.qWait(1500)
    e = j.projeto.edificios[0]
    chapa = min(e.chapas_metalicas, key=lambda c: sum((a - b) ** 2 for a, b in zip(c.origem, x.ponto)))
    v3.orientar(de)
    v3.enquadrar({chapa.id})
    cam = v3.renderer.camera()
    v3.renderer.definir_camera(replace(cam, posicao=tuple(a + longe * (p - a) for a, p in zip(cam.alvo, cam.posicao))))
    v3.desenhar()
    QTest.qWait(1500)
    app.primaryScreen().grabWindow(j.winId()).save(str(arquivo))
    os._exit(0)


def main(pasta: str, perfil: str = "TC 73,00 × 3,75", modo: str = "-", banzo: str = "W 150 × 22,5", item: str = "met29l") -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from test_no_de_trelica_no_3d_met29h import com_pilar, nos
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import nos_metalicos as nm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    qual = (perfil if item == "met29l" else banzo).split()[0].lower()

    def foto(janela, nome: str) -> None:
        janela.raise_()
        QTest.qWait(900)
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"{item}-{qual}-{nome}.png"))

    j, g = JanelaPrincipal(), com_pilar(diagonal=perfil, banzo=banzo, travessa=perfil if banzo[0] == "T" else 'L 2" × 3/16"')
    e = g.e
    k = 1.0 if item == "met29l" else 0.6
    e.nos_metalicos += [nm.NoMetalico(ponto=(20.0 + s * 0.3, 0.0, 6.0), cargas=[nm.CargaNoNo(fx=30.0 * k, fz=-60.0 * k)]) for s in (-1, 1)]
    j.definir_projeto(g.projeto)
    meio = [x for x in nos(g) if 0.1 < x.ponto[2] < 5.9]
    if modo == "3d":
        from test_ligacoes_do_projeto_met29 import importar, leitura
        from test_no_de_trelica_no_3d_met29h import aprovada

        from estructo.aplicacoes import ligacoes_do_projeto as lj
        aprovada(g, lj.nova(leitura(g), meio))
        importar(g)
        j.definir_projeto(g.projeto)
        principal(j, app, meio[4], saida / f"{item}-{qual}-5-principal.png")
    aberta = j.ligacoes.criar(meio)
    calc = aberta.calc
    calc.resize(1700, 960)
    calc.elemento.setValue(25.0)
    calc.modos.setCurrentIndex(0)
    calc.escolher_item("barras" if item == "met29l" else "pilar")
    foto(calc, "1-calculadora")
    calc.calcular()
    foto(calc, "2-tensoes")
    aberta.importar()
    print(*[(x.nome, len(x.lugares), x.resultado) for x in e.ligacoes_projeto], j.statusBar().currentMessage(), sep="\n")
    vista = j.abrir_nos_e_barras()
    vista.resize(1700, 960)
    vista.acao_rotulos.setChecked(False)
    q = vista.quadro_3d
    onde = min((x.ponto for x in meio), key=lambda p: abs(p[2] - 3.0))
    for nome, alvo, giro, escala in (("3-3d-no", onde, 235.0, 1300.0), ("4-3d-pilar", (20.0, 0.0, 3.0), 250.0, 240.0)):
        q.olhar(giro, 18.0)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        q.camera.alvo, q.camera.escala = alvo, escala
        foto(vista, nome)
    j.ligacoes.fechar()


if __name__ == "__main__":
    main(*sys.argv[1:6])
