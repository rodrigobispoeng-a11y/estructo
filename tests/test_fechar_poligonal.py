"""Pedido de 10/11/2026 00h11: na Linha, na Polilinha, no Fechamento de bordo e na Viga, os vértices já clicados da
poligonal em andamento (inclusive o primeiro) dão snap; com três pontos ou mais, a tecla C liga o último ao primeiro
e conclui. Oráculos à mão: as coordenadas clicadas e o fechamento no primeiro ponto."""
from __future__ import annotations

from PySide6.QtCore import Qt

from tests.apoios_de_teste import pilares_em
from tests.test_cortes_edicao import _janela, _pixel


def _fechar(qtbot, janela):
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_c_fecha_o_bordo_e_o_primeiro_ponto_da_snap(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    assert janela.iniciar_bordo() and planta.comando == "bordo"
    for p in ((30.0, 40.0), (34.0, 40.0), (34.0, 43.0)):
        planta.ponto_escolhido(p)
    # o primeiro vértice entra no snap enquanto o bordo está em andamento
    assert (30.0, 40.0) in planta._referencias_do_cursor().pontos
    ponto, snap = planta.resolver_ponto(_pixel(planta, 30.02, 40.01))
    assert snap is not None and ponto == (30.0, 40.0)
    qtbot.keyClick(planta.canvas, Qt.Key.Key_C)
    assert len(tipo.bordos) == 1
    assert tipo.bordos[0].pontos == [(30.0, 40.0), (34.0, 40.0), (34.0, 43.0), (30.0, 40.0)]
    assert planta.comando == "bordo" and planta.pontos_viga == []
    _fechar(qtbot, janela)


def test_c_com_dois_pontos_nao_fecha(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.iniciar_bordo()
    avisos = []
    planta.cursorMudou.connect(avisos.append)
    planta.ponto_escolhido((30.0, 40.0))
    planta.ponto_escolhido((34.0, 40.0))
    qtbot.keyClick(planta.canvas, Qt.Key.Key_C)
    assert tipo.bordos == [] and len(planta.pontos_viga) == 2
    assert any("três pontos" in a for a in avisos)
    _fechar(qtbot, janela)


def test_c_fecha_a_linha_e_a_polilinha(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.registro.executar("desenho.linha")
    for p in ((50.0, 0.0), (52.0, 0.0), (52.0, 2.0)):
        planta.ponto_escolhido(p)
    qtbot.keyClick(planta.canvas, Qt.Key.Key_C)
    assert planta.linhas_temporarias[-1] == ((52.0, 2.0), (50.0, 0.0)) and planta.base is None
    assert len(planta.linhas_temporarias) == 3
    janela.registro.executar("desenho.polilinha")
    for p in ((60.0, 0.0), (62.0, 0.0), (62.0, 2.0), (60.0, 2.0)):
        planta.ponto_escolhido(p)
    qtbot.keyClick(planta.canvas, Qt.Key.Key_C)
    assert planta.linhas_temporarias[-1] == ((60.0, 2.0), (60.0, 0.0)) and planta.cliques_forma == []
    assert len(planta.linhas_temporarias) == 7
    _fechar(qtbot, janela)


def test_c_na_viga_fecha_com_uma_viga_de_fechamento(qtbot):
    """Revisor M1: o domínio não aceita viga em anel; o C lança a viga aberta e a viga do último ao primeiro ponto."""
    janela, planta, ed, tipo = _janela(qtbot)
    pilares_em(ed, (40.0, 40.0))                                  # apoio das vigas (C-04, 10/11/2026)
    n = len(tipo.vigas)
    janela.iniciar_comando("modelagem.viga")
    for p in ((40.0, 40.0), (44.0, 40.0), (44.0, 43.0)):
        planta.ponto_escolhido(p)
    qtbot.keyClick(planta.canvas, Qt.Key.Key_C)
    assert len(tipo.vigas) == n + 2
    assert tipo.vigas[-2].pontos == [(40.0, 40.0), (44.0, 40.0), (44.0, 43.0)]
    assert tipo.vigas[-1].pontos == [(44.0, 43.0), (40.0, 40.0)]
    _fechar(qtbot, janela)


def test_clicar_no_primeiro_e_c_nao_repete_o_ponto(qtbot):
    """Revisor m1: com o primeiro vértice clicado de novo, o C só conclui (sem trecho de comprimento zero)."""
    janela, planta, ed, tipo = _janela(qtbot)
    janela.iniciar_bordo()
    for p in ((30.0, 40.0), (34.0, 40.0), (34.0, 43.0), (30.0, 40.0)):
        planta.ponto_escolhido(p)
    qtbot.keyClick(planta.canvas, Qt.Key.Key_C)
    assert tipo.bordos[0].pontos == [(30.0, 40.0), (34.0, 40.0), (34.0, 43.0), (30.0, 40.0)]
    janela.registro.executar("desenho.linha")
    for p in ((50.0, 0.0), (52.0, 0.0), (52.0, 2.0), (50.0, 0.0)):
        planta.ponto_escolhido(p)
    qtbot.keyClick(planta.canvas, Qt.Key.Key_C)
    assert all(a != b for a, b in planta.linhas_temporarias) and len(planta.linhas_temporarias) == 3
    _fechar(qtbot, janela)


def test_c_fecha_o_contorno_da_laje(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.iniciar_comando("modelagem.laje")
    for p in ((60.0, 60.0), (64.0, 60.0), (64.0, 63.0)):
        planta.ponto_escolhido(p)
    qtbot.keyClick(planta.canvas, Qt.Key.Key_C)
    assert planta.vazio_escolhido == [(60.0, 60.0), (64.0, 60.0), (64.0, 63.0)] and planta.fase_laje == "titulo"
    _fechar(qtbot, janela)
