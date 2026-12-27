"""Capturas da MET.42c (dividir e unir perfis com ligação): xvfb-run -a -s "-screen 0 1900x1100x24" python tools/bench/capturar_met42c.py <pasta> [números]."""
from __future__ import annotations

import math
import sys
from pathlib import Path
from types import SimpleNamespace

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def modelo():
    """Uma viga de 6 m entre dois pilares, com outra viga apoiada nela e enrijecedores; ao lado, uma viga que cruza duas."""
    from test_macros_de_ligacao_met28 import fazer
    from test_vistas_de_trabalho_met20c import _galpao

    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lgm
    p, e = _galpao()

    def barra(nome, a, b, perfil="W 310 × 38,7", funcao="Viga de cobertura"):
        x = bm.BarraMetalica(nome, inicio=a, fim=b, perfil=perfil, funcao=funcao)
        e.barras_metalicas.append(x)
        return x
    p1, p2 = (barra(n, (x, 0.0, 1.2), (x, 0.0, 4.6), "HP 250 × 62,0", "Pilar") for n, x in (("P10", 40.0), ("P11", 46.0)))
    v, w = barra("V10", (40.0, 0.0, 3.0), (46.0, 0.0, 3.0)), barra("V11", (42.5, 0.0, 3.0), (42.5, -1.5, 3.0), "W 200 × 15,0")
    a, t = barra("V12", (40.5, 1.6, 3.0), (45.0, 1.6, 3.0)), barra("V13", (42.0, 0.6, 3.0), (42.0, 2.6, 3.0), "W 200 × 15,0")
    g = SimpleNamespace(p=p, e=e, h=cm.Historico(p))
    fazer(g, lgm.TOPO, v, p1)
    fazer(g, lgm.TOPO, v, p2)
    fazer(g, lgm.SIMPLES, w, v)
    return p, e, {"v": v, "a": a, "t": t}


def main(pasta: str, quais: str = "123g") -> None:
    from io import BytesIO

    from PIL import Image
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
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
            v.grab().save(str(saida / f"MET.42c-{n}-{nome}.png"))

    def clicar(ident, ponto) -> None:
        v.quadro.onde_clicou = v.quadro._ponto_na_tela(ponto)  # noqa: SLF001
        v._pecas_do_ajuste([ident])  # noqa: SLF001
    # 1: dividir no lugar clicado, com as ligações nas pontas e no meio
    olhar((43.2, 0.0, 3.0), 215.0, giro=235.0, altura=28.0)
    filmar(1500)
    v.usar(aju.DIVIDIR)
    clicar(x["v"].id, (44.5, 0.0, 3.0))
    v.painel_ajuste.do_inicio.definir_valor(4.5)
    v.painel_ajuste._ao_mudar()  # noqa: SLF001
    filmar(2200)
    foto("1", "dividir-no-clique")
    v.aplicar_ajuste()
    filmar(1500)
    # 2: na outra peça
    v.painel_ajuste.em.definir_valor(aju.NA_PECA)
    v.painel_ajuste._ao_mudar()  # noqa: SLF001
    clicar(x["t"].id, (42.0, 1.0, 3.6))
    clicar(x["a"].id, (43.0, 1.6, 3.6))
    filmar(2200)
    foto("2", "dividir-na-outra-peca")
    # 3: unir as duas de volta
    v.usar(qd.SELECIONAR)
    v.definir_selecao(())
    v.usar(aju.UNIR)
    outra = next(b for b in e.barras_metalicas if b.inicio == (44.5, 0.0, 3.0))
    clicar(x["v"].id, (41.0, 0.0, 3.0))
    clicar(outra.id, (45.5, 0.0, 3.0))
    filmar(2200)
    foto("3", "unir")
    v.aplicar_ajuste()
    filmar(2000)
    v.close()
    if quadros:
        quadros[0][0].save(saida / "MET.42c-dividir-e-unir.gif", save_all=True, append_images=[im for im, _ms in quadros[1:]],
                           duration=[ms for _im, ms in quadros], loop=0)


if __name__ == "__main__":
    main(*sys.argv[1:])
