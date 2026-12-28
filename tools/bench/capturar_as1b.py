"""Capturas da AS.1b (conferir o aço com o concreto e ao emitir): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_as1b.py <pasta>.

O galpão da MET.28 com uma viga de concreto no caminho da V1, uma laje no mezanino e uma barra que a cruza."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def modelo():
    from test_macros_de_ligacao_met28 import fazer, galpao

    from estructo.aplicacao import catalogo as cat
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo.modelo.elementos import Laje, Viga
    from estructo.modelo.emissao import CONTEUDO_METALICA, Folha
    g = galpao()
    e = g.e
    mezanino = e.pavimentos[1]
    for p in e.pilares[:3]:
        cm.aplicar(e, cat.criar_sapata(e, e.pavimentos[0].id, [p.id], b=150.0, l=150.0))
    fazer(g, lgm.BASE, *e.pilares)
    mezanino.lajes.append(Laje("L1", contorno=[(0.0, 0.0), (6.0, 0.0), (6.0, 5.0), (0.0, 5.0)]))
    mezanino.vigas.append(Viga("V9", b=0.20, h=0.50, pontos=[(9.0, -2.0), (9.0, 2.0)]))
    e.barras_metalicas.append(bm.BarraMetalica("B1", inicio=(2.0, 2.5, 3.0), fim=(3.0, 2.5, 5.0), perfil="TQ 80 × 3,00"))
    e.folhas.append(Folha("Estrutura metálica", conteudo=CONTEUDO_METALICA))
    return g.projeto


def main(pasta: str) -> None:
    from PySide6.QtCore import QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)

    def foto(nome: str) -> None:
        app.primaryScreen().grabWindow(0).save(str(saida / f"as1b-{nome}.png"))

    j = JanelaPrincipal()
    j.definir_projeto(modelo())
    j.resize(1740, 960)
    j.move(0, 0)
    j.show()
    j.atualizar_central()
    QTest.qWait(1500)
    foto("1-central")
    e = j.projeto.edificios[0]

    def pergunta() -> None:
        foto("2-emitir")
        app.activeModalWidget().reject()
    original = j.perguntar_erros_do_aco

    def perguntar(texto: str) -> str:
        QTimer.singleShot(1200, pergunta)
        return original(texto)
    j.perguntar_erros_do_aco = perguntar
    print("segue:", j._conferir_aco_antes_de_emitir(e, {f.id for f in e.folhas}))                   # noqa: SLF001
    j.hide()
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1740, 960)
    vista.move(0, 0)
    vista.acao_rotulos.setChecked(False)
    janela = vista.abrir_conferencia()
    print(janela.resumo.text())
    a = janela.arvore
    for k, c in enumerate(c for c in janela.casos if not c.ignorado and c.tipo == "Choque"):
        print(c.tipo, "|", ", ".join(c.nomes), "|", c.texto)
        a.setCurrentItem(a.topLevelItem(0).child(k))
        QTest.qWait(1200)
        foto(f"3-choque-{k + 1}")


if __name__ == "__main__":
    main(sys.argv[1])
