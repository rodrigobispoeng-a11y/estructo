"""Janela «Ferros em 3D»: seleção da barra através do concreto, propriedades no painel, brilho de pré-seleção e cores
vivas por bitola (pedidos do Eng. Rodrigo de 27/11/2026).

Caso: a viga biapoiada 20/50 de 5 m do teste da viga em 3D (P.4e3d2), aberta como no editor."""
from __future__ import annotations

import re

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
    j.resize(1200, 800)
    j.show()
    qtbot.waitExposed(j)
    j.vista.vista_padrao("frente")
    j.vista.enquadrar()
    j.vista.desenhar()
    return j


def _pixel_da_barra(j, uso="longitudinal"):
    r = j.vista.renderer
    for b in j.sessao.barras:
        if b.uso != uso:
            continue
        p = b.pontos[len(b.pontos) // 2]
        x, y = (int(round(v)) for v in r.ponto_na_tela(p))
        achado = r.escolher(x, y)
        if achado:
            return b, x, y, achado
    pytest.skip("sem escolha pelo buffer de IDs neste ambiente (OpenGL)")


def test_clique_atravessa_o_concreto_e_mostra_propriedades(janela):
    _b, x, y, achado = _pixel_da_barra(janela)
    assert not achado.startswith(cn.PREFIXO_HOSPEDEIRO)       # antes, o concreto translúcido pegava o clique
    assert janela.vista.clicar(x, y) == achado
    texto = re.sub("<[^>]+>", " ", janela.propriedades.text())
    barra = next(b for b in janela.sessao.barras if b.id == achado)
    assert f"N{barra.marca}" in texto and "Comprimento" in texto and "Peso" in texto
    janela._clicado("", False)
    assert "Clique numa barra" in janela.propriedades.text()


def test_varias_posicoes_somam(janela):
    ids = [b.id for b in janela.sessao.barras[:2]] + [next(b.id for b in janela.sessao.barras if b.uso == "estribo")]
    janela.selecionar_barras(ids)
    texto = re.sub("<[^>]+>", " ", janela.propriedades.text())
    assert "Barras" in texto and "Peso total" in texto


def test_preselecao_brilha_e_apaga(janela):
    r = janela.vista.renderer
    _b, x, y, achado = _pixel_da_barra(janela)
    assert janela.vista.preselecionar_no_pixel(x, y) == achado
    assert r.preselecao == achado and r.lote_preselecao.solido is not None
    assert not r.lote_preselecao.solido.GetPickable()
    cores = {tuple(p.cor) for p in r.lote_preselecao.prismas.values()}
    assert all(min(c) >= cn.COR_ACO[0] for c in cores)              # clareada em direção ao branco
    janela.vista.preselecionar_no_pixel(None)
    assert r.preselecao is None and r.lote_preselecao.solido is None
    janela.vista.clicar(x, y)                                       # o selecionado não ganha pré-seleção
    janela.vista.preselecionar_no_pixel(x, y)
    assert r.preselecao is None


def test_cores_vivas_por_bitola(janela):
    import colorsys
    r = janela.vista.renderer
    assert not r.cores_vivas
    assert not janela.fundo_escuro.isChecked() and not r.escuro
    janela.cor.setCurrentIndex(janela.cor.findData("bitola"))
    assert r.cores_vivas
    assert janela.fundo_escuro.isChecked() and r.escuro                # fundo escuro junto, desligável
    for phi, cor in cn.CORES_BITOLA.items():                          # todas saturadas e claras
        _h, s, v = colorsys.rgb_to_hsv(*cor)
        assert s >= 0.75 and v >= 0.85, phi
    comerciais = sorted(cn.CORES_BITOLA)
    for a, b in zip(comerciais, comerciais[1:]):                        # vizinhas em matizes afastados
        ha, hb = colorsys.rgb_to_hsv(*cn.CORES_BITOLA[a])[0], colorsys.rgb_to_hsv(*cn.CORES_BITOLA[b])[0]
        assert min(abs(ha - hb), 1 - abs(ha - hb)) >= 0.08, (a, b)
    r.atualizar()
    metal = [lote for lote in r.lotes.values() if lote.chave[1] == "Ferro" and lote.solido is not None]
    assert metal and all(lote.solido.GetProperty().GetSpecular() < 0.3 for lote in metal)
    janela.cor.setCurrentIndex(janela.cor.findData("aco"))
    assert not r.cores_vivas and not r.escuro
