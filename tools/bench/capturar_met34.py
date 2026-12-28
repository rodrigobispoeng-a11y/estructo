"""Capturas da MET.34 (ajuste de perfis e chapas): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met34.py <pasta> [números]."""
from __future__ import annotations

import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def modelo():
    """Duas longarinas, cinco transversinas curtas demais, uma mão inclinada e um pilarete com chapa."""
    from test_vistas_de_trabalho_met20c import _galpao

    from estructo.modelo import barras_metalicas as bm
    p, e = _galpao()

    def barra(nome, a, b, perfil):
        x = bm.BarraMetalica(nome, inicio=a, fim=b, perfil=perfil)
        e.barras_metalicas.append(x)
        return x
    pecas = {"l1": barra("L1", (20.0, 0.0, 3.0), (25.0, 0.0, 3.0), "W 410 × 38,8"), "l2": barra("L2", (20.0, 2.0, 3.0), (25.0, 2.0, 3.0), "W 310 × 38,7")}
    pecas["t"] = [barra(f"T{k + 1}", (20.6 + 0.95 * k, 0.35, 3.055), (20.6 + 0.95 * k, 1.7, 3.055), "W 200 × 15,0") for k in range(5)]
    return p, e, pecas


def main(pasta: str, quais: str = "123456") -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo.modelo import pecas_soldadas as ps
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
        h.executar(dif)
        v.aplicar(dif)
        return True
    v = JanelaVistaTrabalho(p, e, executar)
    v.setWindowFlag(v.windowFlags().FramelessWindowHint)
    v.move(0, 0)
    v.resize(1740, 980)
    v.show()
    v.usar(qd.SELECIONAR)
    v.abrir_3d()
    v.caixa_nomes.setChecked(False)

    def olhar(ponto, escala, giro=60.0, altura=28.0) -> None:
        QTest.qWait(80)
        c = v.quadro_3d._camera()  # noqa: SLF001
        c.giro, c.altura, c.alvo, c.escala = math.radians(giro), math.radians(altura), ponto, escala
        v.quadro_3d.update()

    def foto(n: str, nome: str) -> None:
        if n in quais:
            QTest.qWait(250)
            v.grab().save(str(saida / f"MET.34-{n}-{nome}.png"))
    # 1: estender as cinco até a longarina, com o limite escolhido
    olhar((22.5, 1.0, 3.0), 210.0)
    v.usar(aju.ESTENDER)
    v._pecas_do_ajuste([x["l1"].id])  # noqa: SLF001
    v.painel_ajuste.folga.definir_valor(0.0)
    v._pecas_do_ajuste([t.id for t in x["t"][:3]], janela=True)  # noqa: SLF001
    foto("1", "estender")
    v._pecas_do_ajuste([t.id for t in x["t"][3:]], janela=True)  # noqa: SLF001
    # 2: recortar no encontro, com as mesas
    v._usar_papel(aju.LIMITE)  # noqa: SLF001
    v._pecas_do_ajuste([x["l2"].id])  # noqa: SLF001
    v._pecas_do_ajuste([t.id for t in x["t"]], janela=True)  # noqa: SLF001
    v.usar(lgm.ENCONTRO)
    v._pecas_da_ligacao({x["l1"].id, x["l2"].id, *(t.id for t in x["t"][1:3])}, True)  # noqa: SLF001
    olhar((22.0, 1.75, 3.1), 640.0, 40.0, 35.0)
    foto("2", "recorte-no-encontro")
    v.aplicar_ligacao()
    # 3: o SCU na peça, inclinado, e o enrijecedor
    v.usar(aju.SCU)
    from estructo.modelo import ajuste_de_pecas as aj
    v.scu, v.scu_no_edificio = aj.scu_na_peca(e, x["l1"].id, (24.1, 0.0, 3.0)), False
    v.mudar_scu("girarX", math.radians(30))
    v.usar(aju.ENRIJECER)
    v._pecas_do_ajuste([x["l1"].id])  # noqa: SLF001
    olhar((24.1, 0.0, 3.0), 900.0, 65.0, 18.0)
    foto("3", "enrijecedor-no-scu")
    v.aplicar_ajuste()
    # 4: a chapa da L1 copiada com ajuste para a L2
    v.usar(qd.SELECIONAR)
    v.mudar_scu("edificio")
    c = ps.ChapaMetalica("C1", origem=(20.35, 0.0, 3.0), u=(0.0, 1.0, 0.0), v=(0.0, 0.0, 1.0), espessura=12.5,
                         contorno=[(0.0032, -0.1907), (0.065, -0.1907), (0.16, 0.05), (0.16, 0.1907), (0.0032, 0.1907)])
    executar(cm.criar(e, c))
    v.recarregar()
    v.definir_selecao({c.id})
    v.usar(aju.COM_AJUSTE)
    v._pecas_do_ajuste([x["l1"].id])  # noqa: SLF001
    v._pecas_do_ajuste([x["l2"].id])  # noqa: SLF001
    olhar((20.6, 1.0, 3.0), 420.0, 30.0, 25.0)
    foto("4", "copiar-com-ajuste")
    v.aplicar_ajuste()
    # 5: o conjunto espelhado pelo plano da ponta
    v.scu, v.scu_no_edificio = aj.scu_na_peca(e, x["l1"].id, (25.4, 0.0, 3.0)), False
    v.definir_selecao({x["l1"].id, x["l2"].id, *(t.id for t in x["t"])})
    v.usar(aju.ESPELHAR)
    v.painel_ajuste.plano.definir_valor(aju.XY)
    v._campos_do_ajuste()  # noqa: SLF001
    olhar((25.2, 1.0, 3.0), 118.0, 55.0, 35.0)
    foto("5", "espelhar")
    # 6: copiado duas vezes na altura, com as ligações e as chapas
    v.scu_no_edificio = True
    v.definir_selecao({x["l1"].id, x["l2"].id, *(t.id for t in x["t"])})
    v.usar(aju.COPIAR)
    for campo, valor in zip(v.painel_ajuste.vetor, (0.0, 0.0, 1.2)):
        campo.definir_valor(valor)
    v.painel_ajuste.vezes.setValue(2)
    v.aplicar_ajuste()
    olhar((22.6, 1.0, 4.2), 170.0, 50.0, 20.0)
    foto("6", "copiar")
    v.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
