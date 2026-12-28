"""Capturas da MET.29h (nó de treliça no 3D): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met29h.py <pasta> [3d].

O pilar treliçado dos testes, sem dados de obra, com 18 kN no topo. Com `3d`, só as vistas da estrutura, com o detalhe sugerido e sem calcular.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(pasta: str, so_3d: bool = False) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from test_no_de_trelica_no_3d_met29h import com_pilar, nos
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import ligacoes_projeto as lgp
    from estructo.modelo import nos_metalicos as nm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)

    def foto(janela, nome: str) -> None:
        janela.raise_()
        QTest.qWait(900)
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"met29h-{nome}.png"))

    j, g = JanelaPrincipal(), com_pilar()
    e = g.e
    e.nos_metalicos.append(nm.NoMetalico(ponto=(19.7, 0.0, 6.0), cargas=[nm.CargaNoNo(fx=18.0)]))
    j.definir_projeto(g.projeto)
    dos_nos = nos(g)
    if so_3d:
        x = j.ligacoes.criar(dos_nos).x
        y = copy.deepcopy(x)
        y.resultado = {"ok": True, "aproveitamento": 0.8, "assinatura": lgp.assinatura(y.entrada)}
        j.ligacoes.guardar(y)
        j.ligacoes.importar()
    else:
        lista = j.ligacoes.abrir_lista()
        lista.resize(1500, 620)
        aberta = j.ligacoes.criar(dos_nos)
        calc = aberta.calc
        calc.resize(1700, 960)
        calc.elemento.setValue(30.0)
        calc.modos.setCurrentIndex(0)
        calc.escolher_item("barras")
        for i in range(2):
            calc.barras.item(i, 3).setText("3")
        foto(calc, "1-calculadora")
        calc.ajustar()
        foto(calc, "2-tensoes")
        aberta.importar()
        foto(calc, "3-no-3d")
        foto(lista, "4-lista")
        print(*[(x.nome, len(x.lugares), x.resultado) for x in e.ligacoes_projeto], j.statusBar().currentMessage(), sep="\n")
    vista = j.abrir_nos_e_barras()
    vista.resize(1700, 960)
    vista.acao_rotulos.setChecked(False)
    q = vista.quadro_3d
    for nome, onde, giro, escala in (("5-3d-no", (20.2, 0.0, 3.0), 250.0, 1500.0), ("6-3d-pilar", (20.0, 0.0, 3.0), 240.0, 190.0)):
        q.olhar(giro, 15.0)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        q.camera.alvo, q.camera.escala = onde, escala
        foto(vista, nome)
    j.ligacoes.fechar()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:] == ["3d"])
