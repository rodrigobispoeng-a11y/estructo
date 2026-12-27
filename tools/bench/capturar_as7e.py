"""Capturas e GIF da AS.7e (mudar a distribuição de um grupo já lançado; a ferramenta «Furos e parafusos» no 3D), pela janela principal:
QT_SCALE_FACTOR=2 xvfb-run -a -s "-screen 0 3400x2000x24" python tools/bench/capturar_as7e.py <pasta>."""
from __future__ import annotations

import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def main(pasta: str) -> None:
    from PIL import Image
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from test_ajuste_de_pecas_met34 import chapa
    from test_macros_de_ligacao_met28 import galpao
    from test_recorte_no_encontro_met34 import W310, barra

    from estructo.aplicacoes import lancar_pecas as lp
    from estructo.modelo import pecas_soldadas as ps
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    g = galpao()
    x, y, z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
    # uma viga com chapa na alma e uma chapa redonda, longe do galpão
    barra(g, "L1", (20.0, 0.0, 10.0), (21.4, 0.0, 10.0), W310)
    chapa(g, "C1", (20.3, -0.0029, 9.875), x, z, [(0, 0), (0.45, 0), (0.45, 0.25), (0, 0.25)], 9.5, ps.ATRAS)
    disco = [(0.2 + 0.2 * math.cos(k * math.pi / 24), 0.2 + 0.2 * math.sin(k * math.pi / 24)) for k in range(48)]
    chapa(g, "C2", (20.5, -0.75, 9.85), x, y, disco, 16.0, ps.FRENTE)
    w = JanelaPrincipal()
    w.definir_projeto(g.projeto)
    e = w.projeto.edificios[0]
    w._edificio_de_trabalho = lambda: e  # noqa: SLF001
    v = w.abrir_vista_de_trabalho()
    v.setWindowFlag(Qt.WindowType.FramelessWindowHint)
    v.move(0, 0)
    v.resize(1640, 960)
    v.show()
    v.usar(qd.SELECIONAR)
    v.caixa_nomes.setChecked(False)
    v.abrir_3d()
    QTest.qWait(150)
    quadro, painel = v.quadro_3d, v.painel_pecas
    camera = quadro._camera()  # noqa: SLF001
    camera.giro, camera.altura, camera.alvo, camera.escala = math.radians(75.0), math.radians(32.0), (20.72, -0.25, 9.88), 760.0
    quadro.update()
    quadros: list = []

    def filmar(ms: int) -> None:
        QTest.qWait(60)
        im = v.grab().toImage().convertToFormat(QImage.Format.Format_RGB888)
        q = Image.frombuffer("RGB", (im.width(), im.height()), im.constBits(), "raw", "RGB", im.bytesPerLine(), 1).resize((1230, 720), Image.Resampling.LANCZOS)
        quadros.append((q, ms))

    def foto(nome: str) -> None:
        QTest.qWait(200)
        v.grab().save(str(saida / f"AS.7e-{nome}.png"))

    def escolher(**valores) -> None:
        for chave, valor in valores.items():
            campo = painel.parafusos[chave]
            campo.setValue(valor) if hasattr(campo, "setValue") else campo.definir_valor(valor)
        painel._ao_mudar()  # noqa: SLF001

    def apontar(ponto) -> None:
        quadro.apontar(QPointF(quadro._t(ponto)))  # noqa: SLF001

    def clicar(ponto) -> None:
        apontar(ponto)
        QTest.mouseClick(quadro, Qt.MouseButton.LeftButton, pos=QPointF(quadro._t(ponto)).toPoint())  # noqa: SLF001

    def propriedade(chave: str, valor) -> None:
        campo = v.propriedades.campos[chave]
        if hasattr(campo, "definir_valor"):
            campo.definir_valor(valor)
        v.propriedades.aplicado.emit({chave: valor})
        QTest.qWait(150)
    # 1: um retângulo na chapa da alma, na perspectiva
    v.usar(qd.PARAFUSOS)
    escolher(objeto=lp.PARAFUSOS, arranjo=lp.NO_RETANGULO, linhas=2, colunas=3, borda_v=0.045, borda_h=0.045)
    na_chapa = lambda a, b: (20.3 + a, -0.0124, 9.875 + b)  # noqa: E731
    apontar(na_chapa(0.02, 0.02))
    filmar(900)
    clicar(na_chapa(0.0, 0.0))
    for k in range(1, 5):
        apontar(na_chapa(0.11 * k, 0.06 * k))
        filmar(160)
    apontar(na_chapa(0.45, 0.25))
    filmar(900)
    foto("1-retangulo-na-chapa-em-3d")
    clicar(na_chapa(0.45, 0.25))
    quadro.leaveEvent(None)
    filmar(1200)
    grade = e.parafusos_metalicos[-1].id
    # 2: polar na chapa redonda, pelo centro dela
    escolher(objeto=lp.FUROS, arranjo=lp.CIRCULAR, furo=0.022, quantidade=8, circulo=0.3)
    apontar((20.7, -0.55, 9.866))
    filmar(1000)
    foto("2-polar-no-centro-em-3d")
    clicar((20.7, -0.55, 9.866))
    polar = e.parafusos_metalicos[-1].id
    # 3: na mesa da viga, no eixo dela
    escolher(objeto=lp.FUROS, arranjo=lp.RETANGULAR, linhas=2, colunas=1, passo_v=0.09)
    topo = 10.0 + 0.155
    apontar((21.1, 0.0, topo))
    filmar(1000)
    foto("3-furos-na-mesa-da-viga-em-3d")
    clicar((21.1, 0.0, topo))
    quadro.leaveEvent(None)
    # 4 e 5: as propriedades do grupo já lançado
    v.usar(qd.SELECIONAR)
    v.definir_selecao({grade})
    w._selecionar_do_3d_agora({grade})  # noqa: SLF001
    v._ler_propriedades()  # noqa: SLF001
    filmar(1300)
    foto("4-propriedades-do-retangulo")
    propriedade("dist_colunas", 4.0)
    filmar(1300)
    propriedade("dist_linhas", 3.0)
    filmar(1300)
    foto("5-mais-uma-linha-e-uma-coluna")
    v.definir_selecao({polar})
    w._selecionar_do_3d_agora({polar})  # noqa: SLF001
    v._ler_propriedades()  # noqa: SLF001
    filmar(1300)
    propriedade("dist_quantidade", 12.0)
    filmar(1300)
    propriedade("dist_circulo", 340.0)
    filmar(1500)
    foto("6-polar-com-doze")
    telas = [q.quantize(128, dither=Image.Dither.NONE) for q, _ms in quadros]
    telas[0].save(saida / "AS.7e-distribuicao.gif", save_all=True, append_images=telas[1:], duration=[ms for _q, ms in quadros], loop=0)
    v.close()
    w.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
