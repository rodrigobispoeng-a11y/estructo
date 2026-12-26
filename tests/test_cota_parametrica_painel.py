"""Pedido do Eng. Rodrigo (05/12/2026 17h09 Cuiabá): «ao alterar a dimensão do pilar, a cota não acompanhou». Cota
linear paramétrica nos dois cantos de baixo do P1 (20/40 centrado em (0;0)) e a seção mudada pelos caminhos da tela:
painel Propriedades (b, inserção, ângulo), grip do vértice e ocorrência do Tipo. Oráculo à mão: a medida é a distância
entre os dois cantos de baixo depois da mudança."""
import pytest
from PySide6.QtWidgets import QGraphicsSimpleTextItem

from estructo.modelo import comandos as cm
from tests.test_cortes_edicao import _janela


def _textos(planta, ident):
    return [i.text() for i in planta.itens_desenho.get(ident, []) if isinstance(i, QGraphicsSimpleTextItem)]


@pytest.mark.parametrize("caso, esperado", [("b", "40"), ("grip", "30"), ("h", "20"), ("ocorrencia", "20")])
def test_cota_parametrica_segue_a_secao_mudada_na_tela(qtbot, caso, esperado):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.alternar_cota_parametrica(True)
    janela.registro.executar("desenho.cota_linear")
    for q in ((-0.1, -0.2), (0.1, -0.2), (0.0, -0.8)):
        planta.ponto_escolhido(q)
    cota = tipo.desenhos[-1]
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    assert all(a.startswith(p1.id) for a in cota.ancoras) and _textos(planta, cota.id) == ["20"]
    janela._selecionar_do_3d(frozenset({p1.id}))
    if caso == "b":
        janela._aplicar_propriedades({"b": 0.40})
    elif caso == "grip":                       # canto de baixo à direita levado de x = 0,10 a 0,20
        janela._executar_dominio(cm.mover_vertice(ed, p1.id, 1, (0.2, -0.2), tipo.id))
    elif caso == "h":                          # h muda a altura: a largura medida continua 20
        janela._aplicar_propriedades({"h": 0.60})
    else:                                      # só na 3ª ocorrência do Tipo: a planta (1ª ocorrência) não muda
        janela._aplicar_propriedades({"ocorrencia": 3})
        janela._aplicar_propriedades({"b": 0.40})
    assert _textos(planta, cota.id) == [esperado]
