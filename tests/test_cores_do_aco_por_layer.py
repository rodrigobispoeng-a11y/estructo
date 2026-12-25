"""IU.EX2: os elementos metálicos na cor do layer deles no 3D e nas vistas de trabalho (pedido do Eng. Rodrigo de 25/12/2026)."""
from __future__ import annotations

import pytest
from PySide6.QtGui import QColor
from test_macros_de_ligacao_met28 import fazer, galpao

from estructo.estilo3d import WIREFRAME
from estructo.modelo import comandos as cm
from estructo.modelo import layers_modelo as lm
from estructo.modelo import ligacoes_modelo as lgm
from estructo_ui.vista3d.widget import Vista3D
from tools.exemplo_3d import edificio_exemplo


def rgb(layer: str) -> tuple:
    return QColor(lm.POR_CHAVE[layer].cor).getRgb()[:3]


@pytest.fixture
def g():
    g = galpao()
    fazer(g, lgm.BASE, g.p1)
    return g


@pytest.fixture
def vista(qtbot, g):
    v = Vista3D()
    qtbot.addWidget(v)
    v.carregar(g.e)
    v.desenhar_agora()
    yield v
    v.fechar()


def cores_dos_dados(ator) -> set[tuple]:
    s = ator.GetMapper().GetInput().GetCellData().GetScalars()
    return {tuple(int(c) for c in s.GetTuple(k)) for k in range(s.GetNumberOfTuples())}


def do_tipo(v, tipo):
    return [lote for chave, lote in v.renderer.lotes.items() if chave[1] == tipo]


ESPERADAS = {"Pilar": {"pilares_metalicos"}, "Viga": {"vigas_metalicas"}, "Barra metálica": {"contraventamentos", "vigas_cobertura"},
             "Chapa metálica": {"chapas"}, "Parafusos": {"parafusos"}}


def test_cada_peca_na_cor_do_layer(vista):
    for tipo, layers in ESPERADAS.items():
        achadas = set().union(*(cores_dos_dados(lote.solido) for lote in do_tipo(vista, tipo)))
        assert achadas == {rgb(x) for x in layers}, tipo


def test_no_wireframe_as_linhas_levam_a_cor(vista):
    lotes = [lote for tipo in ESPERADAS for lote in do_tipo(vista, tipo)]
    assert not any(lote.linhas.GetMapper().GetScalarVisibility() for lote in lotes)      # com as faces, a aresta segue escura
    vista.definir_exibicao(WIREFRAME)
    assert all(lote.linhas.GetMapper().GetScalarVisibility() for lote in lotes)
    assert cores_dos_dados(do_tipo(vista, "Chapa metálica")[0].linhas) == {rgb("chapas")}


def test_trocar_a_funcao_troca_a_cor_e_desfazer_volta(vista, g):
    antes = vista.cena.cores_efetivas()[g.d1.id]
    dif = g.h.executar(cm.alterar(g.e, g.d1.id, funcao="Tirante"))
    vista.cena.aplicar(dif)
    assert vista.cena.cores_efetivas()[g.d1.id] == pytest.approx([c / 255 for c in rgb("tirantes")])
    vista.cena.aplicar(g.h.desfazer())
    assert vista.cena.cores_efetivas()[g.d1.id] == antes


def test_cor_dada_pelo_usuario_vence_e_tirar_volta_ao_layer(vista, g):
    vista.cena.definir_cor([g.p1.id], (1.0, 0.0, 1.0))
    assert vista.cena.cores_efetivas()[g.p1.id] == (1.0, 0.0, 1.0)
    vista.cena.definir_cor([g.p1.id], None)
    assert vista.cena.cores_efetivas()[g.p1.id] == pytest.approx([c / 255 for c in rgb("pilares_metalicos")])
    assert vista.cena.cores == {}                                   # a do layer não vai para a vista salva


def test_o_concreto_nao_muda(vista):
    e = edificio_exemplo()
    assert lm.cores_do_aco(e) == {}
    vista.carregar(e)
    assert vista.cena.cores_efetivas() == {}


def test_vistas_de_trabalho(qtbot, g):
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    j = JanelaVistaTrabalho(g.projeto, g.e, g.h.executar)
    qtbot.addWidget(j)
    for abrir in (lambda: None, j.abrir_3d):
        abrir()
        assert j.quadro.cores[g.vc.id] == lm.POR_CHAVE["vigas_cobertura"].cor
        j.quadro.grab()
