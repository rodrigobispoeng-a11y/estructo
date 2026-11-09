"""Converter elementos (pedido do Eng. Rodrigo, 09/11/2026 22h45): copiar/matriz em X e Y com número de cópias (distância
0 = sem cópia naquela direção), matriz polar e girar. Oráculos à mão nos comentários."""
from __future__ import annotations

import math

import pytest

from estructo.modelo import Obra, Projeto
from estructo.modelo import comandos as cm
from tests.test_vista_planta import _pav
from tools.exemplo_3d import edificio_exemplo


def _modelo():
    ed = edificio_exemplo()
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[ed])
    return projeto, ed, cm.Historico(projeto)


def _pilar_livre(ed, x=30.0, y=0.0):
    p = ed.pilares[0]
    p.x, p.y, p.angulo, p.insercao = x, y, 0.0, "Centro"
    return p


def test_distancia_zero_numa_direcao_nao_copia_nela():
    projeto, ed, hist = _modelo()
    p = _pilar_livre(ed)
    n = len(ed.pilares)
    hist.executar(cm.matriz(ed, [p.id], 5.0, 2, 0.0, 3))          # Y com distância 0: só as 2 cópias em X
    novos = sorted((q.x, q.y) for q in ed.pilares[n:])
    assert novos == [(35.0, 0.0), (40.0, 0.0)]
    assert len({q.nome for q in ed.pilares}) == len(ed.pilares)       # títulos únicos


def test_matriz_x_e_y():
    projeto, ed, hist = _modelo()
    p = _pilar_livre(ed)
    n = len(ed.pilares)
    hist.executar(cm.matriz(ed, [p.id], 5.0, 1, 4.0, 1))          # (5;0) (0;4) (5;4) a partir de (30; 0)
    assert sorted((q.x, q.y) for q in ed.pilares[n:]) == [(30.0, 4.0), (35.0, 0.0), (35.0, 4.0)]
    hist.desfazer()                                                 # um Ctrl+Z tira as três
    assert len(ed.pilares) == n
    with pytest.raises(cm.ComandoRecusado):
        cm.matriz(ed, [p.id], 0.0, 3, 0.0, 2)


def test_matriz_polar_quatro_itens_a_90_graus():
    """Pilar em (32; 0), centro (30; 0), 4 itens a 90°: cópias em (30; 2), (28; 0), (30; −2) com ângulos 90°, 180°,
    270°."""
    projeto, ed, hist = _modelo()
    p = _pilar_livre(ed, 32.0, 0.0)
    n = len(ed.pilares)
    hist.executar(cm.matriz_polar(ed, [p.id], (30.0, 0.0), 4, math.radians(90)))
    copias = ed.pilares[n:]
    assert [(round(q.x, 9), round(q.y, 9)) for q in copias] == [(30.0, 2.0), (28.0, 0.0), (30.0, -2.0)]
    assert [round(math.degrees(q.angulo)) for q in copias] == [90, 180, 270]
    hist.desfazer()
    hist.executar(cm.matriz_polar(ed, [p.id], (30.0, 0.0), 2, math.radians(90), girar_elementos=False))
    assert ed.pilares[-1].angulo == 0.0


def test_girar_viga_em_volta_do_ponto():
    """V1 (0;0)→(14;0) girada 90° em volta de (0; 0): (0;0)→(0;14)."""
    projeto, ed, hist = _modelo()
    tipo = _pav(ed, "Tipo")
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    dif = cm.girar(ed, [v1.id], (0.0, 0.0), math.radians(90))
    assert dif.alterados[0].depois.pontos == [pytest.approx((0.0, 0.0)), pytest.approx((0.0, 14.0))]
    dif = cm.girar(ed, [v1.id], (0.0, 0.0), math.radians(90), apagar_originais=False)
    assert len(dif.criados) == 1 and dif.criados[0].objeto.id != v1.id


def test_janela_converter_na_planta(qtbot):
    """A janela devolve a operação e os valores; a principal executa (um Ctrl+Z)."""
    from estructo_ui.janelas.converter import JanelaConverter
    from tests.test_cortes_edicao import _janela
    dlg = JanelaConverter(1, (1.0, 2.0))
    qtbot.addWidget(dlg)
    dlg.dx.definir_valor(5.0)
    dlg.nx.setValue(2)
    assert dlg.pedido() == ("Copiar", {"dx": 5.0, "nx": 2, "dy": 0.0, "ny": 1})
    dlg.opcoes["Matriz polar"].setChecked(True)
    assert dlg.paginas.currentIndex() == 2 and dlg.pedido()[1]["centro"] == (1.0, 2.0)
    janela, planta, ed, tipo = _janela(qtbot)
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    n = len(ed.pilares)
    janela._selecionar_do_3d(frozenset({p1.id}))
    janela.abrir_converter = lambda n_sel, centro: ("Copiar", {"dx": 0.0, "nx": 3, "dy": 2.0, "ny": 2})
    assert janela.converter_elementos()
    assert sorted((q.x, q.y) for q in ed.pilares[n:]) == [(0.0, 2.0), (0.0, 4.0)]
    janela.pilha_desfazer.undo()
    assert len(ed.pilares) == n
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()
