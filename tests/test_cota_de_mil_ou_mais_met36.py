"""A cota de 1.000 mm ou mais no desenho da ligação: o ponto de milhar não é vírgula. Antes, «1.200» com Enter virava 1,2 mm."""
import pytest

from estructo.aplicacoes.ligar_pecas import candidatas
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from test_ligar_por_cliques_met36 import vista  # noqa: F401 — fixture
from test_macros_de_ligacao_met28 import g, tela  # noqa: F401 — fixtures


def test_cota_de_mil_ou_mais(vista):  # noqa: F811
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtTest import QTest
    e, v = vista
    p1 = next(q for q in ps.pecas(e).values() if q[1].nome == "P1")[1]
    assert v.executor(lgm.lancar(e, candidatas(e, lgm.BASE, [p1.id], {**lgm.padroes(lgm.BASE), "comprimento": 1200.0, "largura": 600.0})))
    v.recarregar()
    v.usar("selecionar")
    [x] = e.ligacoes_metalicas
    v._mostrar_ligacao(x, escolher=True)
    editor = v.quadro.editor
    vale = lambda: e.ligacoes_metalicas[0].parametros["comprimento"]  # noqa: E731
    cota = lambda: next(m for m in editor.edicao.medidas if m.chave == "comprimento")  # noqa: E731
    editor.abrir_campo(cota(), QRectF(200, 200, 60, 20))
    assert editor.campo.text() == "1200"
    QTest.keyClick(editor.campo, Qt.Key.Key_Return)
    assert vale() == 1200.0                                   # Enter sem mudar não muda a chapa
    avisos = []
    v.avisar = avisos.append
    v._cota_digitada(cota(), "1.300")                         # poderia ser 1,3: não adivinha
    assert vale() == 1200.0 and "ambíguo" in avisos[0]
    v._cota_digitada(cota(), "1.300,5 mm")
    assert vale() == pytest.approx(1300.5)
    v._cota_digitada(cota(), "1250")
    assert vale() == 1250.0
