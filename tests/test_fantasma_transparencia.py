"""Modo fantasma e transparência de todos os modelos (fatia 2 da vista 3D estilo Trimble, 28/11/2026).

Oráculos (à mão): fantasma = OPACIDADE_FANTASMA (0,08) vezes o fator dos modelos; elemento transparente pelo usuário
(0,35) com os modelos a 50 % fica com 0,35 × 0,5 = 0,175; elemento opaco a 50 % fica com 0,5; IFC de arquitetura
(opacidade do estilo 0,35) a 50 % fica com 0,175; esmaecido (0,25) a 50 % fica com 0,125.
"""
from __future__ import annotations

import pytest

from estructo.cena3d import OPACIDADE_FANTASMA, Cena3D


def test_cena_avisa_o_renderer_e_limita_a_opacidade():
    from estructo.modelo import arquivo
    cena = Cena3D()
    cena.carregar(arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO).edificios[0])
    a = sorted(cena.por_elemento)[0]
    cena.ocultar([a])
    assert cena.fantasmas() == frozenset()                 # desligado: nada de fantasma
    cena.definir_fantasma(True)
    assert cena.renderer.fantasma is True and cena.fantasmas() == {a}
    assert cena.definir_opacidade_modelos(0.0) == 0.05 and cena.renderer.opacidade_modelos == 0.05
    assert cena.definir_opacidade_modelos(2) == 1.0
    assert cena.definir_opacidade_modelos(0.5) == 0.5


@pytest.fixture
def janela(qtbot):
    from estructo.modelo import arquivo
    from estructo_ui.vista3d.janela import JanelaVista3D
    projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    j = JanelaVista3D(projeto.edificios[0])
    qtbot.addWidget(j)
    j.resize(1200, 800)
    j.show()
    qtbot.waitExposed(j)
    j.vista.desenhar_agora()
    return j


def test_botoes_da_fatia_2_ligados_com_dica(janela):
    for chave in ("fantasma", "transparencia"):
        b = janela.botoes[chave]
        assert b.isEnabled() and "construção" not in b.toolTip()
    assert janela.botoes["fantasma"].isCheckable()
    assert janela.botoes["transparencia"].menu() is janela.menu_transparencia


def test_fantasma_desenha_o_oculto_quase_invisivel_e_fora_do_clique(janela):
    v = janela.vista
    r = v.renderer
    a = sorted(v.cena.por_elemento)[0]
    v.cena.ocultar([a])
    v.desenhar_agora()
    assert not any(p.elemento_id == a for p in r.lote_contexto.prismas.values())
    janela.botoes["fantasma"].click()
    v.desenhar_agora()
    assert v.cena.fantasma and janela.botoes["fantasma"].isChecked()
    fantasmas = [p for p in r.lote_contexto.prismas.values() if p.elemento_id == a]
    assert fantasmas and all(r._alfa(p) == pytest.approx(OPACIDADE_FANTASMA) for p in fantasmas)
    assert r.lote_contexto.solido is not None and not r.lote_contexto.solido.GetPickable()
    assert a not in v.cena.selecionar([a])                        # o fantasma não se escolhe
    janela.botoes["fantasma"].click()
    v.desenhar_agora()
    assert not any(p.elemento_id == a for p in r.lote_contexto.prismas.values())


def test_transparencia_dos_modelos_multiplica_a_opacidade(janela, tmp_path):
    from tests.test_ifc_disciplinas import IFC_PAREDE_MM
    v = janela.vista
    r = v.renderer
    ids = sorted(v.cena.por_elemento)
    b = ids[1]
    v.cena.definir_transparencia([b], True)
    caminho = tmp_path / "ARQ.ifc"
    caminho.write_text(IFC_PAREDE_MM, encoding="ascii")
    m = janela.carregar_ifc(str(caminho), "EST × ARQ")            # estilo padrão da arquitetura: 0,35
    menu = janela.menu_transparencia
    menu.sincronizar()
    assert menu.regua.value() == 100 and menu.valor.text() == "100%"
    menu.regua.setValue(50)
    v.desenhar_agora()
    assert v.cena.opacidade_modelos == 0.5 and menu.valor.text() == "50%"
    assert janela.botoes["transparencia"].isChecked()
    por_id = {p.elemento_id: p for p in r.lote_transparente.prismas.values()}
    assert set(por_id) >= set(ids) - set(v.cena.escondidos())    # todo visível foi para o lote transparente
    assert r._alfa(por_id[b]) == pytest.approx(0.35 * 0.5)
    assert r._alfa(por_id[ids[0]]) == pytest.approx(0.5)
    faces, _arestas = janela.camada_ifc.atores[m.id]
    assert faces.GetProperty().GetOpacity() == pytest.approx(0.35 * 0.5)
    janela.reinicializar()
    v.desenhar_agora()
    assert v.cena.opacidade_modelos == 1.0 and not janela.botoes["transparencia"].isChecked()
    assert faces.GetProperty().GetOpacity() == pytest.approx(0.35)
    assert not r.lote_transparente.prismas


def test_esmaecido_tambem_segue_a_transparencia(janela):
    from estructo_ui.vista3d.renderer_vtk import OPACIDADE_ESMAECIDA
    v = janela.vista
    pav = sorted(v.cena.edificio.pavimentos, key=lambda p: p.cota)[2].id
    v.cena.definir_modo("vizinhos", pav)
    janela.definir_opacidade_modelos(0.5)
    v.desenhar_agora()
    esmaecidos = [lote for lote in v.renderer.lotes.values()
                  if v.renderer.estados.get(lote.chave[0]) == "esmaecido" and lote.solido is not None]
    assert esmaecidos
    assert all(l.solido.GetProperty().GetOpacity() == pytest.approx(OPACIDADE_ESMAECIDA * 0.5) for l in esmaecidos)


def test_vista_salva_guarda_fantasma_e_transparencia(janela):
    janela.definir_fantasma(True)
    janela.definir_opacidade_modelos(0.4)
    vs = janela.salvar_vista()
    assert vs.estado["fantasma"] is True and vs.estado["opacidade_modelos"] == pytest.approx(0.4)
    janela.reinicializar()
    assert not janela.vista.cena.fantasma
    janela.aplicar_vista(vs.id)
    assert janela.vista.cena.fantasma and janela.botoes["fantasma"].isChecked()
    assert janela.vista.cena.opacidade_modelos == pytest.approx(0.4)
