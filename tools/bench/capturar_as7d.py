"""Capturas da AS.7d (furos, parafusos e chumbadores pela mesma distribuição):
xvfb-run -a -s "-screen 0 1900x1100x24" python tools/bench/capturar_as7d.py <pasta> [números]."""
from __future__ import annotations

import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def main(pasta: str, quais: str = "12345") -> None:
    from capturar_as7 import folha
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from test_ajuste_de_pecas_met34 import chapa
    from test_macros_de_ligacao_met28 import galpao
    from test_recorte_no_encontro_met34 import W310, barra

    from estructo.aplicacoes import lancar_pecas as lp
    from estructo.modelo import pecas_soldadas as ps
    from estructo.modelo import vistas_trabalho as vt
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    g = galpao()
    x, y, z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
    # uma viga com chapa na alma, uma chapa redonda e uma chapa de base, longe do galpão
    b = barra(g, "L1", (20.0, 0.0, 10.0), (21.4, 0.0, 10.0), W310)
    c = chapa(g, "C1", (20.3, -0.0029, 9.875), x, z, [(0, 0), (0.45, 0), (0.45, 0.25), (0, 0.25)], 9.5, ps.FRENTE)
    disco = [(0.2 + 0.2 * math.cos(k * math.pi / 24), 0.2 + 0.2 * math.sin(k * math.pi / 24)) for k in range(48)]
    d = chapa(g, "C2", (24.0, 0.0, 10.0), x, y, disco, 16.0, ps.FRENTE)
    e = chapa(g, "C3", (24.8, 0.0, 10.0), x, y, [(0, 0), (0.4, 0), (0.4, 0.4), (0, 0.4)], 25.0, ps.FRENTE)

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
    v.caixa_nomes.setChecked(False)
    painel = v.painel_pecas

    def abrir(vista, meio, escala: float) -> None:
        v._criar_vista(vista)  # noqa: SLF001
        QTest.qWait(80)
        q = v.quadro_plano
        q._escala, q._centro, q._ajustar = escala, meio, False  # noqa: SLF001
        v.usar(qd.PARAFUSOS)

    def escolher(**valores) -> None:
        for chave, valor in valores.items():
            campo = painel.parafusos[chave]
            campo.setValue(valor) if hasattr(campo, "setValue") else campo.definir_valor(valor)
        painel._ao_mudar()  # noqa: SLF001

    def marcar(*pontos) -> None:
        for p in pontos:
            v.quadro.marcar(v.vista.no_espaco(*p))

    def foto(n: str, nome: str, cursor=None) -> None:
        v.quadro_plano._cursor, v.quadro_plano.captura = cursor, None  # noqa: SLF001
        v.quadro_plano.update()
        if n in quais:
            QTest.qWait(250)
            v.quadro_plano._cursor = cursor  # noqa: SLF001
            v.grab().save(str(saida / f"AS.7d-{n}-{nome}.png"))
    # 1: furos em um retângulo, na chapa e na alma da viga, com o segundo canto no cursor
    abrir(vt.VistaTrabalho("Lado da viga", (20.0, 0.0, 9.8), x, z), (0.55, 0.2), 1500.0)
    escolher(objeto=lp.FUROS, arranjo=lp.NO_RETANGULO, furo=0.018, linhas=2, colunas=4, borda_v=0.05, borda_h=0.05)
    marcar((0.3, 0.075))
    foto("1", "furos-no-retangulo", (0.75, 0.325))
    marcar((0.75, 0.325))
    # 2: parafusos em volta de um centro, com o raio no segundo ponto
    cima = vt.VistaTrabalho("Cima", (24.0, 0.0, 10.0), x, y)
    abrir(cima, (0.6, 0.2), 1000.0)
    escolher(objeto=lp.PARAFUSOS, arranjo=lp.CIRCULAR, medir="Segundo ponto na vista", quantidade=8)
    marcar((0.2, 0.2))
    foto("2", "parafusos-polar", (0.35, 0.2))
    marcar((0.35, 0.2))
    # 3: chumbadores a partir do canto da chapa de base
    escolher(objeto=lp.CHUMBADORES, arranjo=lp.CANTO, linhas=2, colunas=2, passo_v=0.28, passo_h=0.28, borda_v=0.06, borda_h=0.06, embutimento=0.35, graute=0.03)
    foto("3", "chumbadores-do-canto", (0.8, 0.0))
    marcar((0.8, 0.0))
    v.usar(qd.SELECIONAR)
    # 4: os três em perspectiva
    v.abrir_3d()
    QTest.qWait(80)
    camera = v.quadro_3d._camera()  # noqa: SLF001
    camera.giro, camera.altura, camera.alvo, camera.escala = math.radians(-75.0), math.radians(28.0), (24.6, 0.2, 9.85), 850.0
    v.quadro_3d.update()
    foto("4", "em-3d")
    v.close()
    if "5" in quais:
        folha(g.projeto, g.e, [b.id, c.id, d.id, e.id], saida, "A2")
        (saida / "AS.7-6-folha.png").rename(saida / "AS.7d-5-folha.png")


if __name__ == "__main__":
    main(*sys.argv[1:])
