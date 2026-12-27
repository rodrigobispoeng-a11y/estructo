"""Capturas da MET.42b (recorte e encontro de chapas): xvfb-run -a -s "-screen 0 1900x1100x24" python tools/bench/capturar_met42b.py <pasta> [números]."""
from __future__ import annotations

import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def modelo():
    """Uma chapa de piso com um pilar curto passando, e uma chapa inclinada entre a de piso e uma em pé."""
    from test_vistas_de_trabalho_met20c import _galpao

    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import pecas_soldadas as ps
    p, e = _galpao()

    def chapa(nome, origem, u, v, lx, ly, t):
        c = ps.ChapaMetalica(nome, origem=origem, u=u, v=v, contorno=[(0.0, 0.0), (lx, 0.0), (lx, ly), (0.0, ly)], espessura=t)
        e.chapas_metalicas.append(c)
        return c
    pilar = bm.BarraMetalica("P20", inicio=(20.35, 0.35, 2.7), fim=(20.35, 0.35, 3.45), perfil="HP 250 × 62,0")
    e.barras_metalicas.append(pilar)
    a = math.radians(35.0)
    return p, e, {"pilar": pilar, "piso": chapa("C1", (20.0, 0.0, 3.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), 1.2, 0.7, 16.0),
                  "pe": chapa("C2", (22.1, 0.1, 2.9), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), 0.5, 0.7, 25.0),
                  "inclinada": chapa("C3", (21.6, 0.2, 3.0), (math.cos(a), 0.0, math.sin(a)), (0.0, 1.0, 0.0), 0.4, 0.3, 25.0)}


def main(pasta: str, quais: str = "1234g") -> None:
    from io import BytesIO

    from PIL import Image
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo.modelo import recorte_de_chapas as rc
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import chapas as ch
    from estructo_ui.vista_trabalho import quadro as qd
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    p, e, x = modelo()
    h = cm.Historico(p)

    def executar(dif) -> bool:
        dif = lgm.ajustar_ligacoes(e, dif)
        h.executar(dif)
        v.aplicar(dif)
        return True
    v = JanelaVistaTrabalho(p, e, executar)
    v.setWindowFlag(v.windowFlags().FramelessWindowHint)
    v.move(0, 0)
    v.resize(1840, 1040)
    v.show()
    v.usar(qd.SELECIONAR)
    v.abrir_3d()
    v.caixa_nomes.setChecked(False)
    quadros: list = []
    painel = v.painel_chapas

    def olhar(ponto, escala, giro=-60.0, altura=25.0) -> None:
        QTest.qWait(80)
        c = v.quadro_3d._camera()  # noqa: SLF001
        c.giro, c.altura, c.alvo, c.escala = math.radians(giro), math.radians(altura), ponto, escala
        v.quadro_3d.update()
        QTest.qWait(80)

    def filmar(ms: int) -> None:
        if "g" in quais:
            QTest.qWait(120)
            b = QBuffer()
            b.open(QIODevice.OpenModeFlag.WriteOnly)
            v.grab().save(b, "PNG")
            im = Image.open(BytesIO(bytes(b.data()))).convert("RGB")
            quadros.append((im.resize((im.width * 2 // 3, im.height * 2 // 3), Image.LANCZOS).quantize(128), ms))

    def foto(n: str, nome: str) -> None:
        if n in quais:
            QTest.qWait(250)
            v.grab().save(str(saida / f"MET.42b-{n}-{nome}.png"))

    def clicar(quem, ponto=(0.0, 0.0, 0.0)) -> None:
        v.quadro.onde_clicou = v.quadro._ponto_na_tela(ponto)  # noqa: SLF001
        v._pecas_do_ajuste([x[quem].id])  # noqa: SLF001

    def por(**valores) -> None:
        for nome, valor in valores.items():
            getattr(painel, nome).definir_valor(valor)
        painel._ao_mudar()  # noqa: SLF001
    # 1: em volta do pilar
    olhar((20.55, 0.35, 3.05), 760.0, giro=-62.0, altura=38.0)
    filmar(1000)
    v.usar(ch.RECORTAR)
    por(recorte=ch.EM_VOLTA, folga_em_volta=0.010, raio_do_recorte=0.010)
    clicar("piso")
    filmar(1200)
    clicar("pilar")
    filmar(1800)
    foto("1", "em-volta-do-pilar")
    v.aplicar_ajuste()
    # um rasgo na borda e um círculo
    por(recorte=ch.RETANGULO, largura=0.30, altura_do_recorte=0.24, raio_do_recorte=0.02)
    clicar("piso", (20.85, 0.35, 3.0))
    por(recorte_x=0.85, recorte_y=0.0)
    filmar(1600)
    v.aplicar_ajuste()
    por(recorte=ch.CIRCULO, diametro_do_recorte=0.16)
    clicar("piso", (21.0, 0.35, 3.0))
    por(recorte_x=0.95, recorte_y=0.35)
    filmar(1600)
    v.aplicar_ajuste()
    filmar(1400)
    # 2: a chapa inclinada em bisel na que está em pé
    olhar((21.75, 0.35, 3.15), 900.0, giro=-78.0, altura=12.0)
    v.usar(ch.ENCONTRO)
    por(encontro=rc.RENTE)
    clicar("inclinada", tuple(x["inclinada"].ponto(0.39, 0.15)))
    filmar(1200)
    clicar("pe")
    filmar(1800)
    foto("2", "encontro-em-bisel")
    v.aplicar_ajuste()
    # e em meia-esquadria com a de piso
    por(encontro=rc.MEIA_ESQUADRIA)
    clicar("inclinada", tuple(cm.localizar(e, x["inclinada"].id)[3].ponto(0.01, 0.15)))
    clicar("piso")
    filmar(1800)
    v.aplicar_ajuste()
    v.usar(qd.SELECIONAR)
    v.definir_selecao(())
    olhar((21.05, 0.35, 3.15), 560.0, giro=-62.0, altura=24.0)
    filmar(2500)
    foto("3", "chapas-prontas")
    v.close()
    if quadros:
        quadros[0][0].save(saida / "MET.42b-recorte-de-chapas.gif", save_all=True, append_images=[im for im, _ms in quadros[1:]],
                           duration=[ms for _im, ms in quadros], loop=0)
    if "4" in quais:
        from capturar_as7 import folha
        folha(p, e, [x[k].id for k in ("piso", "inclinada")], saida, "A2")
        (saida / "AS.7-6-folha.png").rename(saida / "MET.42b-4-folha.png")


if __name__ == "__main__":
    main(*sys.argv[1:])
