"""Capturas da AS.7b (furos e dobras das chapas): xvfb-run -a -s "-screen 0 1900x1100x24" python tools/bench/capturar_as7b.py <pasta> [números]."""
from __future__ import annotations

import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def modelo():
    """Uma viga com chapas grossas soltas ao lado, e uma bandeja com abas nos quatro lados."""
    from test_vistas_de_trabalho_met20c import _galpao

    from estructo.modelo import pecas_soldadas as ps
    p, e = _galpao()

    def chapa(nome, x, contorno, esp, z=3.0, **mais):
        c = ps.ChapaMetalica(nome, origem=(x, 0.0, z), u=(1.0, 0.0, 0.0), v=(0.0, 1.0, 0.0), contorno=contorno, espessura=esp, **mais)
        e.chapas_metalicas.append(c)
        return c

    def ret(a, b):
        return [(0.0, 0.0), (a, 0.0), (a, b), (0.0, b)]
    volta = [(0.2 + 0.2 * math.cos(math.pi * k / 24), 0.2 + 0.2 * math.sin(math.pi * k / 24)) for k in range(48)]
    x = {"base": chapa("C1", 20.0, ret(0.40, 0.25), 16.0, furos=[(0.06, 0.06, 21.0), (0.06, 0.19, 21.0), (0.34, 0.06, 21.0), (0.34, 0.19, 21.0)]),
         "flange": chapa("C2", 20.6, volta, 16.0), "outra": chapa("C3", 20.6, volta, 16.0, z=2.984), "bandeja": chapa("C4", 21.2, ret(0.30, 0.20), 8.0)}
    return p, e, x


def main(pasta: str, quais: str = "12345") -> None:
    from capturar_as7 import folha
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.aplicacoes import lancar_pecas as lp
    from estructo.modelo import comandos as cm
    from estructo.modelo import trabalho_em_chapas as tc
    from estructo.modelo import vistas_trabalho as vt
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
    painel = v.painel_chapas

    def achar(ident):
        return cm.localizar(e, ident)[3]

    def olhar(ponto, escala, giro=-60.0, altura=45.0) -> None:
        QTest.qWait(80)
        c = v.quadro_3d._camera()  # noqa: SLF001
        c.giro, c.altura, c.alvo, c.escala = math.radians(giro), math.radians(altura), ponto, escala
        v.quadro_3d.update()
        QTest.qWait(80)

    def clicar(ident, onde) -> None:
        v.quadro.onde_clicou = v.quadro._ponto_na_tela(achar(ident).ponto(*onde))  # noqa: SLF001
        v._pecas_do_ajuste([ident])  # noqa: SLF001

    def foto(n: str, nome: str) -> None:
        if n in quais:
            QTest.qWait(250)
            v.grab().save(str(saida / f"AS.7b-{n}-{nome}.png"))
    base = x["base"].id
    # 1: o furo livre, com as duas medidas
    olhar((20.2, 0.125, 3.0), 2000.0)
    v.usar(ch.FURAR)
    painel.diametro.definir_valor(0.06)
    clicar(base, (0.201, 0.124))
    foto("1", "furar")
    v.aplicar_ajuste()
    # 2: os quatro furos dos parafusos, escareados
    v.usar(ch.ESCAREAR)
    painel.todos_a_escarear.setChecked(False)
    for q in achar(base).furos[:4]:
        clicar(base, q[:2])
    foto("2", "escarear")
    v.aplicar_ajuste()
    # 3: o grupo em círculo na vista de cima
    v.abrir_vista(vt.VistaTrabalho("De cima", (20.6, 0.0, 3.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), grupo=vt.PLANTA))
    v.usar(qd.PARAFUSOS)
    pecas = v.painel_pecas
    pecas.parafusos["arranjo"].definir_valor(lp.CIRCULAR)
    pecas._mostrar_arranjo()  # noqa: SLF001
    pecas.parafusos["quantidade"].setValue(8)
    pecas.parafusos["circulo"].definir_valor(0.30)
    pecas.parafusos["inicio"].definir_valor(math.radians(22.5))
    q = v.quadro
    QTest.qWait(150)
    q._escala, q._cursor = 1800.0, (0.2, 0.2)  # noqa: SLF001
    q._centro = (0.2, 0.2)  # noqa: SLF001
    q.update()
    foto("3", "parafusos-em-circulo")
    v.lancar_peca(qd.PARAFUSOS, [(0.2, 0.2)])
    # 4: metade deles com a cabeça embutida, no 3D
    v.abrir_3d()
    executar(tc.escarear(e, [x["flange"].id], perto={x["flange"].id: [f[:2] for f in _furos(e, achar(x["flange"].id))[:4]]}))
    v.recarregar()
    v.usar(qd.SELECIONAR)
    olhar((20.8, 0.2, 3.0), 2200.0, altura=38.0)
    foto("4", "cabeca-embutida")
    # 5: a bandeja, com uma seção em cada direção, a chapa escareada e o flange, numa folha
    from test_furos_e_dobras_as7b import abas
    bandeja = x["bandeja"].id
    for lado, alto in ((1, 0.1), (3, 0.1), (0, 0.06), (2, 0.06)):
        executar(tc.criar_aba(e, bandeja, abas(achar(bandeja), 0.3, 0.2)[lado], alto, 90.0, 12.0, 0.03))
    v.close()
    if "5" in quais:
        folha(p, e, [bandeja, base, x["flange"].id], saida)
        (saida / "AS.7-6-folha.png").rename(saida / "AS.7b-5-folha.png")


def _furos(e, c) -> list:
    from estructo.geometria.pecas_de_aco import furos_da_chapa
    return furos_da_chapa(e, c)


if __name__ == "__main__":
    main(*sys.argv[1:])
