"""Janela «Ferros em 3D» (frente «Detalhe de armadura em 3D», 23/11/2026): modos de vista, cor real ou por bitola com
legenda, ocultar e transparência por grupo, seções, elevação, caixa de vista e luz realista.

Caso: a viga biapoiada 20/50 de 5 m do teste da viga em 3D (P.4e3d2), aberta como no editor."""
from __future__ import annotations

import pytest

from estructo.colisao import cena as cn
from estructo.colisao import colocacao as co
from tests.test_armadura_3d_viga import _biap


@pytest.fixture
def janela(qtbot):
    from estructo.aplicacoes import viga_desenho as vd
    from estructo_ui.vista3d.armaduras import JanelaArmaduras3D
    res, arm = _biap()
    c = co.do_documento(vd.documento(res, arm, "V1"))
    j = JanelaArmaduras3D(c.barras, c.hospedeiros, titulo="V1", contatos=c.contatos, pecas=c.pecas, nos=c.nos)
    qtbot.addWidget(j)
    return j


def _ferros(j):
    return [s for s in j.solidos_da_vista() if s.tipo == "Ferro"]


def test_cor_real_e_por_bitola_com_legenda(janela):
    assert {s.cor for s in _ferros(janela)} == {cn.COR_ACO}
    janela.cor.setCurrentIndex(janela.cor.findData("bitola"))
    bitolas = {b.bitola for b in janela.sessao.barras}
    assert {s.cor for s in _ferros(janela)} == {cn.cor_da_bitola(p) for p in bitolas}
    assert not janela.legenda.isHidden()
    for p in bitolas:
        assert f"ø{p:g}".replace(".", ",") in janela.legenda.text()


def test_ocultar_concreto_e_transparencia(janela):
    ver, opac = janela.grupos_vista["concreto"]
    hosp = [s for s in janela.solidos_da_vista() if s.tipo == "Hospedeiro"]
    assert hosp and all(s.opacidade == pytest.approx(0.25) for s in hosp)
    opac.setValue(60)
    assert all(s.opacidade == pytest.approx(0.60) for s in janela.solidos_da_vista() if s.tipo == "Hospedeiro")
    ver.setChecked(False)
    assert not [s for s in janela.solidos_da_vista() if s.tipo == "Hospedeiro"]
    janela.grupos_vista["passiva"][1].setValue(40)
    assert all(s.opacidade == pytest.approx(0.40) for s in _ferros(janela))
    assert "ativa" not in janela.grupos_vista                 # viga sem protensão: sem o grupo da ativa


def test_nos_parcial_secao_elevacao_caixa(janela):
    assert janela.nos and janela.escolha_no.count() == len(janela.nos)
    janela.modo.setCurrentIndex(janela.modo.findData("nos"))
    assert not janela.escolha_no.isHidden()
    janela.modo.setCurrentIndex(janela.modo.findData("parcial"))
    nome = janela.criar_secao(2.5)
    assert nome == "S1" and janela.lista_secoes.count() == 1 and "2,50" in janela.lista_secoes.itemText(0)
    janela.elevacao()
    janela.botao_caixa.setChecked(True)
    assert janela.vista.caixa_corte.isChecked()
    janela.isometrica()
    janela.modo.setCurrentIndex(janela.modo.findData("completa"))


def test_luz_realista_ligada(janela):
    r = janela.vista.renderer
    if not hasattr(r, "definir_realista"):
        pytest.skip("renderer sem VTK")
    assert r.realista
    r.definir_realista(False)
    assert not r.realista


def test_cubo_de_vistas_e_enquadrar(janela):
    """Cubo de navegação no canto superior direito (o modelo único das janelas 3D, 26/11/2026) e o botão Enquadrar."""
    v = janela.vista
    cubo = v.cubo_vistas
    # clique numa face: ortogonal de frente; quina: perspectiva na diagonal (pelo cubo, como o clique do mouse)
    cubo.acionar(("cubo", (0, -1, 0)))
    cam = v.renderer.camera()
    d = [cam.posicao[i] - cam.alvo[i] for i in range(3)]
    assert cam.ortogonal and abs(d[0]) < 1e-9 and d[1] < 0 and abs(d[2]) < 1e-9
    cubo.acionar(("cubo", (0, 0, 1)))
    assert v.renderer.camera().cima == pytest.approx((0.0, 1.0, 0.0))
    cubo.acionar(("cubo", (1, -1, 1)))
    assert not v.renderer.camera().ortogonal
    # o cubo segue a câmera principal
    cam = v.renderer.camera()
    d = [cam.posicao[i] - cam.alvo[i] for i in range(3)]
    n = sum(x * x for x in d) ** 0.5
    assert list(cubo.base()[2]) == pytest.approx([x / n for x in d], abs=1e-6)
    # giro pelas setas: a cena guarda a câmera nova
    antes = v.renderer.camera()
    cubo.acionar(("botao", "esquerda"))
    assert v.cena.camera == v.renderer.camera() != antes
    janela.criar_secao(2.5)
    antes = v.renderer.camera()
    janela.botao_enquadrar.click()
    assert v.renderer.camera() != antes
