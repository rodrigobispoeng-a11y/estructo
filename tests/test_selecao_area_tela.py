"""Seleção por área na janela 3D estilo Trimble (fatia 4, 28/11/2026).

Oráculo independente: os vértices dos prismas levados à tela pelo próprio VTK (`vtkCoordinate`, mundo → display),
sem a matriz da câmera usada pelo código; a janela pega o que tem todos os vértices dentro.
"""
from __future__ import annotations

import pytest

from estructo.cena3d import peca_de


@pytest.fixture
def janela(qtbot):
    from estructo.modelo import arquivo
    from estructo_ui.vista3d.janela import JanelaVista3D
    projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    j = JanelaVista3D(projeto.edificios[0], selecao_propria=True)
    qtbot.addWidget(j)
    j.resize(1200, 800)
    j.show()
    qtbot.waitExposed(j)
    j.vista_padrao(None)
    j.vista.desenhar_agora()
    return j


def _na_tela(vista, p):
    from vtkmodules.vtkRenderingCore import vtkCoordinate
    from estructo.geometria.selecao_area import vertices_do_prisma
    c = vtkCoordinate()
    c.SetCoordinateSystemToWorld()
    saida = []
    for q in vertices_do_prisma(p):
        c.SetValue(*map(float, q))
        saida.append(c.GetComputedDoubleDisplayValue(vista.renderer.ren)[:2])
    return saida


def test_botao_liga_a_area_e_a_camera_desliga(janela):
    b = janela.botoes["selecao_area"]
    assert b.isEnabled() and b.isCheckable() and "construção" not in b.toolTip()
    b.click()
    assert janela.vista.modo_esquerdo == "area" and not janela.botoes["selecao"].isChecked()
    janela.definir_modo_camera("panorama")
    assert janela.vista.modo_esquerdo == "panorama" and not b.isChecked() and janela.botoes["selecao"].isChecked()
    b.click()
    janela.botoes["selecao"].click()
    assert janela.vista.modo_esquerdo == janela.modo_camera


def test_janela_pega_so_os_inteiros_pelo_oraculo_do_vtk(janela):
    v = janela.vista
    largura, altura = v.renderer.ren.GetSize()
    a, b = (largura * 0.30, altura * 0.20), (largura * 0.70, altura * 0.80)     # da esquerda para a direita
    esperado = set()
    grupos: dict[str, list] = {}
    for p in v.cena.mostrados():
        grupos.setdefault(peca_de(p), []).append(p)
    for chave, prismas in grupos.items():
        pts = [q for p in prismas for q in _na_tela(v, p)]
        if all(a[0] <= x <= b[0] and a[1] <= y <= b[1] for x, y in pts):
            esperado.add(chave)
    obtido = set(v.chaves_por_area(a, b))
    assert esperado and obtido == esperado
    cruzando = set(v.chaves_por_area(b, a))                     # da direita para a esquerda: mais (os que tocam)
    assert cruzando > obtido


def test_cruzamento_pega_o_que_esta_sob_o_pixel_e_ignora_o_oculto(janela):
    v = janela.vista
    largura, altura = v.renderer.ren.GetSize()
    cx, cy = largura // 2, altura // 2
    sob = v.escolher_no_pixel(cx, cy)
    assert sob
    chaves = v.chaves_por_area((cx + 3, cy + 3), (cx - 3, cy - 3))
    assert sob in chaves
    v.cena.ocultar([sob])
    assert sob not in v.chaves_por_area((cx + 3, cy + 3), (cx - 3, cy - 3))


def test_selecionar_area_troca_e_ctrl_soma(janela):
    v = janela.vista
    largura, altura = v.renderer.ren.GetSize()
    primeiro = v.selecionar_area((0, 0), (largura * 0.5, altura))
    assert primeiro and v.cena.selecao == frozenset(primeiro)
    segundo = v.selecionar_area((largura * 0.5, 0), (largura, altura))
    assert v.cena.selecao == frozenset(segundo)
    v.selecionar_area((0, 0), (largura * 0.5, altura), aditivo=True)
    assert v.cena.selecao == frozenset(primeiro) | frozenset(segundo)


def test_retangulo_aparece_e_some(janela):
    v = janela.vista
    v._mostrar_area((10, 10), (200, 150))
    assert len(v._atores_area) == 2
    azul = v._atores_area[1].GetProperty().GetColor()
    v._mostrar_area((200, 10), (10, 150))
    verde = v._atores_area[1].GetProperty().GetColor()
    assert azul != verde
    v._mostrar_area(None)
    assert v._atores_area == ()


def test_janela_principal_leva_a_area_para_a_selecao(qtbot):
    from estructo.modelo import arquivo
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    e = jp.projeto.edificios[0]
    j = jp.abrir_vista3d_em_janela(e)
    pecas = sorted({peca_de(p) for p in j.vista.cena.mostrados()})[:2]
    j.vista.areaEscolhida.emit(frozenset(pecas), False)
    assert jp._chaves_3d == frozenset(pecas)
    j.vista.areaEscolhida.emit(frozenset({pecas[0]}), True)
    assert jp._chaves_3d == frozenset(pecas)
    j.close()
