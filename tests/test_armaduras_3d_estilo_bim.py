"""Estilo «Detalhe BIM» da janela «Ferros em 3D» (Eng. Rodrigo, 30/11/2026): estilo à parte, que se liga e se desfaz,
com ferros pela função, concreto translúcido ou opaco peça a peça e sombra no chão.

Caso: o pilar P39 (3 lances e fundação) do teste do desenho do pilar, aberto como no editor. Oráculos: as cores e
opacidades vêm das constantes do estilo e do papel de cada barra e hospedeiro; a sombra, da projeção à mão
(estructo.geometria.sombra, testada em tests/test_sombra.py)."""
from __future__ import annotations

import pytest

from estructo.colisao import cena as cn


@pytest.fixture
def janela(qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from tests.test_pilar_desenho import _doc
    ed = JanelaDocumentoProjeto(_doc()[2])
    qtbot.addWidget(ed)
    j = ed.abrir_3d()
    qtbot.addWidget(j)
    return j


def _ferros(j):
    return {s.id: s for s in j.solidos_da_vista() if s.tipo == cn.TIPO_BARRA}


def _concreto(j):
    return {s.id[len(cn.PREFIXO_HOSPEDEIRO):]: s for s in j.solidos_da_vista() if s.tipo == cn.TIPO_HOSPEDEIRO}


def test_padrao_continua_o_de_antes(janela):
    from estructo_ui.vista3d import armaduras as ar
    assert janela.estilo.currentData() == "padrao" and not janela.detalhe_bim()
    assert {s.cor for s in _ferros(janela).values()} == {cn.COR_ACO}
    assert all(s.opacidade == pytest.approx(cn.OPACIDADE_HOSPEDEIRO) for s in _concreto(janela).values())
    assert not janela.vista.renderer._atores_sombra and not janela.vista.renderer.detalhe_bim
    assert janela.opacas.isHidden() and ar.ESTILOS[0] == ("padrao", "Padrão")


def test_detalhe_bim_e_volta_ao_padrao(janela):
    from estructo_ui.vista3d import armaduras as ar
    janela.estilo.setCurrentIndex(janela.estilo.findData("bim"))
    papel = {b.id: b.papel for b in janela.sessao.barras}
    ferros = _ferros(janela)
    assert ferros and all(s.cor == (ar.COR_LONGITUDINAL_BIM if papel[k] == "longitudinal" else ar.COR_ESTRIBO_BIM)
                          for k, s in ferros.items())
    assert {"longitudinal", "estribo"} <= set(papel.values())
    # fundação opaca de início, lances translúcidos com a opacidade da barra do concreto
    assert janela.pecas_opacas() == {"P39-fundacao"}
    concreto = _concreto(janela)
    assert concreto["P39-fundacao"].opacidade == 1.0 and concreto["P39-fundacao"].cor == ar.COR_CONCRETO_OPACO_BIM
    assert concreto["P39-TER"].opacidade == pytest.approx(cn.OPACIDADE_HOSPEDEIRO)
    assert concreto["P39-TER"].cor == ar.COR_CONCRETO_BIM
    r = janela.vista.renderer
    from estructo_ui.vista3d.renderer_vtk import FUNDO_BIM
    assert r.detalhe_bim and len(r._atores_sombra) == 2
    assert list(r.ren.GetBackground()) == pytest.approx(list(FUNDO_BIM[0]))
    assert list(r.ren.GetBackground2()) == pytest.approx(list(FUNDO_BIM[1]))
    # o lance do térreo opaco: sai do translúcido
    for k in range(janela.opacas.count()):
        if janela.opacas.item(k).text() == "P39-TER":
            janela.opacas.item(k).setCheckState(__import__("PySide6.QtCore", fromlist=["Qt"]).Qt.CheckState.Checked)
    assert _concreto(janela)["P39-TER"].opacidade == 1.0
    # volta ao Padrão: cor realista, concreto como antes e sem sombra
    janela.estilo.setCurrentIndex(janela.estilo.findData("padrao"))
    assert {s.cor for s in _ferros(janela).values()} == {cn.COR_ACO}
    assert all(s.opacidade == pytest.approx(cn.OPACIDADE_HOSPEDEIRO) for s in _concreto(janela).values())
    assert not r._atores_sombra and not r.detalhe_bim and not janela.opacas.isVisibleTo(janela)


def test_sombra_no_chao_da_fundacao_pela_projecao(janela):
    import numpy as np

    from estructo.geometria.sombra import direcao_sol, projetar
    janela.estilo.setCurrentIndex(janela.estilo.findData("bim"))
    solidos = janela.solidos_da_vista()
    camadas = janela.camadas_da_sombra(solidos)
    z0 = min(s.z0 for s in solidos)                  # há fundação: o chão é a face de baixo dela
    assert z0 == pytest.approx(-0.45)
    assert all(np.allclose(v[:, 2], z0) for v, _t, _c in camadas)
    ter = next(s for s in solidos if s.id == cn.PREFIXO_HOSPEDEIRO + "P39-TER")
    topo = max(ter.vertices, key=lambda p: (p[2], p[0], p[1]))
    esperado = projetar([topo], direcao_sol(), z0)[0]
    v, _t, _c = camadas[0]                             # o concreto translúcido, a camada de baixo
    assert np.min(np.linalg.norm(v - esperado, axis=1)) < 1e-9


# --- chamadas, cotas e envio à prancha (01/12/2026) -----------------------------------------------------------------
def test_chamadas_e_cotas_so_no_detalhe_bim(janela):
    from estructo.colisao import anotacoes3d as an
    assert janela.linha_anotacoes.isHidden() and not janela.camada_bim._atores      # Padrão: nada por cima
    janela.estilo.setCurrentIndex(janela.estilo.findData("bim"))
    janela.vista.renderer.janela.Render()
    camada = janela.camada_bim
    assert [c.texto for c in camada.chamadas] == [c.texto for c in an.chamadas(janela.sessao.barras)]
    assert len(camada.cotas) == 3 * sum(1 for h in janela.sessao.hospedeiros if hasattr(h, "contorno"))
    assert len(camada._atores) == 2                                              # linhas e textos (Romans)
    janela.ver_chamadas.setChecked(False)
    janela.ver_cotas.setChecked(False)
    assert not camada.chamadas and not camada.cotas and not camada._atores
    janela.ver_chamadas.setChecked(True)
    janela.estilo.setCurrentIndex(janela.estilo.findData("padrao"))              # volta: some de novo
    assert not camada.chamadas and not camada._atores


def test_enviar_a_prancha_em_alta_resolucao(janela):
    janela.estilo.setCurrentIndex(janela.estilo.findData("bim"))
    recebido = {}

    def receber(jpeg, w, h, largura_m, nome):
        recebido.update(jpeg=jpeg, w=w, h=h, largura_m=largura_m, nome=nome)
        return "Detalhe 3D na folha X"
    janela.enviar_detalhe = None                                                 # aberta fora do editor da prancha
    assert janela.enviar_a_prancha() is None and "editor da prancha" in janela.proposta.text()
    janela.enviar_detalhe = receber
    tw, th = janela.vista.renderer.janela.GetSize()
    assert janela.enviar_a_prancha() == "Detalhe 3D na folha X"
    assert (recebido["w"], recebido["h"]) == (3 * tw, 3 * th) and recebido["jpeg"][:2] == b"\xff\xd8"
    assert recebido["largura_m"] > 0
    assert not janela.vista.renderer.ren.GetActiveCamera().GetParallelProjection()   # a câmera volta como estava
