"""Capturas da MET.42 (recorte na ponta e corte no SCU): xvfb-run -a -s "-screen 0 1900x1100x24" python tools/bench/capturar_met42.py <pasta> [números]."""
from __future__ import annotations

import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def modelo():
    """Duas vigas soltas, para o dente e para a ponta inclinada, e um U."""
    from test_vistas_de_trabalho_met20c import _galpao

    from estructo.modelo import barras_metalicas as bm
    p, e = _galpao()

    def barra(nome, a, b, perfil):
        x = bm.BarraMetalica(nome, inicio=a, fim=b, perfil=perfil)
        e.barras_metalicas.append(x)
        return x
    return p, e, {"v": barra("V10", (20.0, 0.0, 3.0), (21.0, 0.0, 3.0), "W 310 × 38,7"), "i": barra("V11", (20.0, 0.7, 3.0), (21.0, 0.7, 3.0), "W 310 × 38,7"),
                  "u": barra("V12", (20.0, 1.3, 3.0), (21.0, 1.3, 3.0), 'U 8" × 20,50')}


def main(pasta: str, quais: str = "1234g") -> None:
    from io import BytesIO

    from PIL import Image
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import ajuste_de_pecas as aj
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import ajuste as aju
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

    def olhar(ponto, escala, giro=-60.0, altura=25.0) -> None:
        QTest.qWait(80)
        c = v.quadro_3d._camera()  # noqa: SLF001
        c.giro, c.altura, c.alvo, c.escala = math.radians(giro), math.radians(altura), ponto, escala
        v.quadro_3d.update()
        QTest.qWait(80)

    def imagem():
        b = QBuffer()
        b.open(QIODevice.OpenModeFlag.WriteOnly)
        v.grab().save(b, "PNG")
        return Image.open(BytesIO(bytes(b.data()))).convert("RGB")

    def filmar(ms: int) -> None:
        if "g" in quais:
            QTest.qWait(120)
            im = imagem()
            quadros.append((im.resize((im.width * 2 // 3, im.height * 2 // 3), Image.LANCZOS).quantize(128), ms))

    def foto(n: str, nome: str) -> None:
        if n in quais:
            QTest.qWait(250)
            v.grab().save(str(saida / f"MET.42-{n}-{nome}.png"))

    def clicar(ident, ponto) -> None:
        v.quadro.onde_clicou = v.quadro._ponto_na_tela(ponto)  # noqa: SLF001
        (v._pecas_da_ligacao({ident}, True) if v.tipo_da_ligacao else v._pecas_do_ajuste([ident]))  # noqa: SLF001

    def por(chave, valor) -> None:
        campo = v.painel_ligacao.campos[chave]
        campo.definir_valor(valor) if hasattr(campo, "definir_valor") else campo.setValue(valor)
        v.painel_ligacao._ao_mudar()  # noqa: SLF001
    # 1: o dente em cima e embaixo, com a prévia
    olhar((20.45, 0.6, 3.0), 700.0, giro=215.0)
    filmar(1200)
    v.usar(lgm.NA_PONTA)
    clicar(x["v"].id, (20.1, 0.0, 3.0))
    filmar(1600)
    por("recorte_cima", 45.0)
    por("recorte_comprimento", 160.0)
    por("recorte_baixo", 45.0)
    filmar(1600)
    foto("1", "recorte-na-ponta")
    v.aplicar_ligacao()
    filmar(1600)
    v.usar(lgm.NA_PONTA)
    clicar(x["u"].id, (20.1, 1.3, 3.0))
    por("recorte_cima", 40.0)
    por("inclina_largura", math.radians(-25.0))
    por("recorte_comprimento", 200.0)
    v.aplicar_ligacao()
    v.usar(qd.SELECIONAR)
    v.definir_selecao(())
    # 2: o corte no plano inclinado do SCU
    v.scu, v.scu_no_edificio = aj.scu_na_peca(e, x["i"].id, (20.35, 0.7, 3.0)), False
    v.mudar_scu("girarX", math.radians(35))
    v.usar(aju.CORTAR)
    filmar(1200)
    clicar(x["i"].id, (20.4, 0.7, 3.0))
    filmar(1600)
    foto("2", "cortar-no-scu")
    v.aplicar_ajuste()
    v.usar(qd.SELECIONAR)
    v.mudar_scu("edificio")
    v.definir_selecao(())
    # 3: as três pontas prontas
    filmar(2500)
    foto("3", "pontas-prontas")
    v.close()
    if quadros:
        quadros[0][0].save(saida / "MET.42-recorte-na-ponta.gif", save_all=True, append_images=[im for im, _ms in quadros[1:]],
                           duration=[ms for _im, ms in quadros], loop=0)
    if "4" in quais:
        from capturar_as7 import folha
        folha(p, e, [b.id for b in x.values()], saida, "A2")
        (saida / "AS.7-6-folha.png").rename(saida / "MET.42-4-folha.png")


if __name__ == "__main__":
    main(*sys.argv[1:])
