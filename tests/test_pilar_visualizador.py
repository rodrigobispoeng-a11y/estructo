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


def test_abas_da_secao_e_do_metodo_geral():
    """U.12b: a aba da seção mostra o plano de equilíbrio do ELU do domínio com Md,tot; a do método geral, a
    deformada e os momentos do resultado dado (M1 linear entre base e topo)."""
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.pilares.metodo_geral import LeiElastica, analisar_barra
    from estructo_ui.pilares.visualizador import VisualizadorInteracao
    r = analisar_barra(LeiElastica(5000.0), n=300.0, comprimento=4.0, m_base=20.0, m_topo=10.0)
    d = vp.DeformadaLance("C1", "My", r, 20.0, 10.0)
    assert d.m1()[0] == pytest.approx(20.0) and d.m1()[-1] == pytest.approx(10.0)
    comb = [("C1", 800.0, 20.0, 10.0, 34.0, 15.0), ("C2", 2500.0, 0.0, 0.0, 0.0, 0.0)]
    v = VisualizadorInteracao(secao(), comb, "P1", deformadas={"C1": d})
    app.processEvents()
    cs = v.cena_secao(0)
    ref = vp.plano_elu(secao(), 800.0, 34.0, 15.0)
    assert (cs.plano.e0, cs.plano.phi_x, cs.plano.phi_y) == pytest.approx((ref.e0, ref.phi_x, ref.phi_y))
    assert "ELU" in v.secao_elu.info.text() and v.secao_elu.grafico.imagem is not None
    # mapa de cores: o padrão vem do critério de Pilares (0, Estructo); trocar na janela redesenha com a escala
    from estructo.criterios import POR_CHAVE
    assert v.mapa_cores.currentIndex() == 0 and POR_CHAVE["pilares_mapa_cores_tensoes"].padrao == "Estructo"
    v.mapa_cores.setCurrentIndex(1)
    app.processEvents()
    g = v.secao_elu.grafico
    assert g.indice_mapa == 1 and g.barra.isVisible() and len(g.isolinhas) == 3
    assert g.barra.levels()[1] == pytest.approx(cs.sigma_c_max / 1000.0, rel=0.05)
    assert VisualizadorInteracao(secao(), comb[:1], "P1", mapa_cores=2).secao_elu.grafico.indice_mapa == 2
    curvas = [i for i in v.deformada.momento.getPlotItem().listDataItems()]
    assert len(curvas) == 2
    assert np.allclose(curvas[1].getData()[0], r.momento / 9.80665)       # total, em tf·m
    v.combinacao.setCurrentIndex(1)                                     # fora da superfície: sem plano e sem deformada
    app.processEvents()
    assert v.cena_secao(1) is None and v.secao_elu.info.text() == ""
    assert v.deformada.momento.getPlotItem().listDataItems() == []


def test_superficie_3d_envoltoria_e_combinacao():
    """U.12g (pedido do Eng. Rodrigo, 13/11): na envoltória a superfície é colorida (translúcida desde 14/11), colorida por N com o mapa do critério
    (Turbo: Nmáx no vermelho, Nmín no azul) e com a malha nas arestas; na combinação ela fica translúcida e os planos
    Mx-My no N, N-Mx e N-My entram como cortes preenchidos. O cubo de orientação segue a câmera."""
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.criterios import POR_CHAVE
    from estructo_ui.pilares.visualizador import VisualizadorInteracao

    assert POR_CHAVE["pilares_mapa_cores_superficie"].padrao == "Turbo"
    v = VisualizadorInteracao(secao(), [("C1", 800.0, 20.0, 10.0, 34.0, 15.0)], "P1")
    app.processEvents()
    v3 = v.vista3d
    assert v3.modo == "envoltoria"
    topo, base = v3._cor_n(1.0), v3._cor_n(0.0)
    assert topo[0] > 0.4 and topo[2] < 0.2 and base[2] > base[0]       # vermelho em cima, azul embaixo

    def superficie():
        return next(a for a in _atores(v3) if a.GetMapper() is not None and a.GetMapper().GetScalarVisibility())

    sup = superficie()
    # 14/11 (pedido do Eng. Rodrigo): translúcida pelo critério (padrão 0,6), ajustável no controle da janela
    assert POR_CHAVE["pilares_opacidade_superficie"].padrao == 0.6
    assert sup.GetProperty().GetOpacity() == pytest.approx(0.6) and sup.GetProperty().GetEdgeVisibility()
    v.opacidade.setValue(100)
    assert superficie().GetProperty().GetOpacity() == 1.0 and v.rotulo_opacidade.text() == "100 %"
    v.opacidade.setValue(60)
    n_env = v3.ren.GetViewProps().GetNumberOfItems()
    v.modo_3d.setCurrentIndex(1)
    for k in ("plano_nmx", "plano_nmy"):
        v.camadas[k].setChecked(True)
    assert v3.modo == "combinacao"
    opacas = [a.GetProperty().GetOpacity() for a in _atores(v3)]
    assert min(opacas) < 0.5
    # a curva Mx-My da envoltória (1 ator) vira 3 cortes com preenchimento e contorno (6): + 5
    assert v3.ren.GetViewProps().GetNumberOfItems() == n_env + 5
    v3.imagem(320, 240)
    # rótulos do cubo só em ASCII (o vtkVectorText descarta o "−" tipográfico e "−Mx" sairia "Mx")
    from estructo_ui.pilares.superficie3d import CUBO_FACES
    assert all(t.isascii() for _, t in CUBO_FACES) and len({t for _, t in CUBO_FACES}) == 6
    cubo_ator = v3.ren_cubo.GetViewProps().GetItemAsObject(0)
    assert cubo_ator.GetYMinusFaceText() == "-Mx" and cubo_ator.GetXPlusFaceText() == "+My"
    cam, cubo = v3.ren.GetActiveCamera(), v3.ren_cubo.GetActiveCamera()
    d1 = np.subtract(cam.GetPosition(), cam.GetFocalPoint())
    d2 = np.subtract(cubo.GetPosition(), cubo.GetFocalPoint())
    assert np.allclose(d1 / np.linalg.norm(d1), d2 / np.linalg.norm(d2), atol=1e-9)


def _atores(v3):
    props = v3.ren.GetViewProps()
    props.InitTraversal()
    out = []
    for _ in range(props.GetNumberOfItems()):
        a = props.GetNextProp()
        if a.IsA("vtkActor"):
            out.append(a)
    return out


def test_malha_da_superficie_e_fundo_seguem_o_tema():
    """Pedido do Eng. Rodrigo (14/11 16h58): linhas da malha da superfície em cinza médio no tema claro e cinza claro
    no escuro (antes eram brancas); no escuro o fundo da vista acompanha o tema. O cubo segue o ViewCube do AutoCAD (referência do Eng. Rodrigo): cinza, sem o anel de bússola (15/11)."""
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo_ui.pilares.superficie3d import COR_MALHA
    from estructo_ui.pilares.visualizador import VisualizadorInteracao
    from estructo_ui.tema import definir_tema

    def sup(v3):
        return next(a for a in _atores(v3) if a.GetMapper() is not None and a.GetMapper().GetScalarVisibility())

    claro, escuro = COR_MALHA["claro"], COR_MALHA["escuro"]
    assert 0.4 <= min(claro) and max(claro) <= 0.6 and min(escuro) >= 0.7 and max(escuro) < 0.95
    try:
        for tema, cor in (("claro", claro), ("escuro", escuro)):
            definir_tema(tema)
            v = VisualizadorInteracao(secao(), [("C1", 800.0, 20.0, 10.0, 34.0, 15.0)], "P1")
            app.processEvents()
            v3 = v.vista3d
            assert sup(v3).GetProperty().GetEdgeColor() == pytest.approx(cor)
            fundo = v3.ren.GetBackground()
            assert (sum(fundo) > 2.9) if tema == "claro" else (sum(fundo) < 0.6)
            assert v3.ren_cubo.GetViewProps().GetNumberOfItems() == 1          # só o cubo (15/11: sem o anel)
    finally:
        definir_tema("claro")
