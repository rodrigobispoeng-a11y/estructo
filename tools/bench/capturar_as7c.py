"""Capturas da AS.7c (furo oblongo no perfil e na chapa de ligação):
xvfb-run -a -s "-screen 0 1900x1100x24" python tools/bench/capturar_as7c.py <pasta> [números]."""
from __future__ import annotations

import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def main(pasta: str, quais: str = "123") -> None:
    from capturar_as7 import folha
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from test_macros_de_ligacao_met28 import chapa, fazer, galpao

    from estructo.modelo import ligacoes_modelo as lgm
    from estructo.modelo import trabalho_em_chapas as tc
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import chapas as ch
    from estructo_ui.vista_trabalho import quadro as qd
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    g = galpao()
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, espessura=16.0, sobra_cima=20.0, sobra_baixo=20.0, largura=180.0, linhas=3, borda=70.0, passos="80; 120")
    c = chapa(g, x, "CH")

    def executar(dif) -> bool:
        g.h.executar(dif)
        v.aplicar(dif)
        return True
    v = JanelaVistaTrabalho(g.projeto, g.e, executar)
    v.setWindowFlag(v.windowFlags().FramelessWindowHint)
    v.move(0, 0)
    v.resize(1840, 1040)
    v.show()
    v.usar(qd.SELECIONAR)
    v.abrir_3d()
    v.caixa_nomes.setChecked(False)
    QTest.qWait(80)
    camera = v.quadro_3d._camera()  # noqa: SLF001

    def olhar(giro: float, altura: float) -> None:
        camera.giro, camera.altura, camera.alvo, camera.escala = math.radians(giro), math.radians(altura), (0.0, 0.0, 3.85), 1700.0
        v.quadro_3d.update()

    def foto(n: str, nome: str) -> None:
        if n in quais:
            QTest.qWait(250)
            v.grab().save(str(saida / f"AS.7c-{n}-{nome}.png"))
    # 1: o pilar, pela face de trás da alma, com a prévia dos seis furos
    olhar(200.0, 15.0)
    painel = v.painel_chapas
    v.usar(ch.OBLONGO)
    painel.todos_os_furos.setChecked(True)
    painel.furo.definir_valor(tc.MUITO_ALONGADO)
    painel._ao_mudar()  # noqa: SLF001
    v._pecas_do_ajuste([g.p1.id])  # noqa: SLF001
    foto("1", "oblongo-no-pilar")
    v.aplicar_ajuste()
    # 2: a chapa de topo, atravessada
    v._pecas_do_ajuste([g.p1.id])  # noqa: SLF001
    v._pecas_do_ajuste([c.id])  # noqa: SLF001
    painel.direcao.definir_valor(math.radians(90.0))
    painel._ao_mudar()  # noqa: SLF001
    olhar(20.0, 15.0)
    foto("2", "oblongo-na-chapa-de-ligacao")
    v.aplicar_ajuste()
    v.close()
    if "3" in quais:
        folha(g.projeto, g.e, [g.p1.id, c.id], saida, "A2")
        (saida / "AS.7-6-folha.png").rename(saida / "AS.7c-3-folha.png")


if __name__ == "__main__":
    main(*sys.argv[1:])
