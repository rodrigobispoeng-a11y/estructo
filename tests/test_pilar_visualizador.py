"""U.12a: tela do visualizador da interação do pilar. A tela não calcula: o teste confere que ela mostra o que o
domínio (`estructo.pilares.vista`) dá, convertido para tf com g = 9,80665 (ADR-0001), e que o 3D desenha."""
import math
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from estructo.concreto.secao import Barra, Concreto, SecaoConcreto
from estructo.pilares import vista as vp


def secao():
    return SecaoConcreto.retangular(Concreto(30), 0.30, 0.30, [Barra(x, y, 20.0) for x in (-0.11, 0.11)
                                                               for y in (-0.11, 0.11)])


def test_tela_mostra_o_dominio():
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo_ui.pilares.visualizador import VisualizadorInteracao
    comb = [("C1", 800.0, 20.0, 10.0, 34.0, 15.0), ("C2", 1200.0, 0.0, 80.0, 0.0, 95.0)]
    v = VisualizadorInteracao(secao(), comb, "P1")
    app.processEvents()
    g = 9.80665
    assert v.tabela.rowCount() == 2
    assert v.tabela.item(0, 1).text() == f"{800.0 / g:.2f}".replace(".", ",")
    u = vp.cena_interacao(secao(), comb[:1], n_theta=8, n_t=5).pontos[0].aproveitamento   # não depende da malha
    assert v.tabela.item(0, 6).text() == f"{u:.3f}".replace(".", ",")
    # curva Mx-My: a do domínio no N de C1, em tf·m (eixo x = My, eixo y = Mx)
    mx, my = vp.curva_mx_my_fechada(secao(), 800.0)
    xs, ys = v.graf_mxmy.itens["curva"].getData()
    assert np.allclose(xs, my / g) and np.allclose(ys, mx / g)
    # plano N-M na direção do momento total de C1 (β de +My para +Mx)
    assert v.curvas(0)[2] == pytest.approx(math.atan2(34.0, 15.0))
    # troca de combinação e de unidade
    v.combinacao.setCurrentIndex(1)
    v.unidade.setCurrentIndex(v.unidade.findData("kN"))
    app.processEvents()
    assert v.tabela.item(1, 1).text() == "1 200,00"
    assert v.curvas(1)[2] == pytest.approx(0.0)                    # só My: β = 0
    # 3D: desenha (fora da tela) e as camadas tiram atores
    img = v.vista3d.imagem(320, 240)
    assert img.width() == 320 and not img.isNull()
    n_todos = v.vista3d.ren.GetViewProps().GetNumberOfItems()
    v.camadas["malha"].setChecked(False)
    v.camadas["setas"].setChecked(False)
    assert v.vista3d.ren.GetViewProps().GetNumberOfItems() < n_todos
