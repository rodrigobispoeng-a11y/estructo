"""JA.8c (19/12/2026): Esquema de plotagem, Configuração do DWG e Estilos de plotagem com as caixas de cada linha
criadas só quando a linha aparece (`TabelaCaixas`).

Oráculos: a caixa do Qt de verdade (o valor guardado de uma linha sem caixas é o que a caixa daria com o mesmo
`setValue`/`setCurrentText`) e a janela com todas as linhas criadas (o resultado lido é o mesmo)."""
from PySide6.QtWidgets import QComboBox, QDoubleSpinBox, QSpinBox

from estructo.desenho import config_dwg as cd
from estructo.desenho import esquema_plotagem as ep
from estructo_ui.janelas.config_dwg import JanelaConfigDwg
from estructo_ui.janelas.esquema_plotagem import JanelaEsquemaPlotagem
from estructo_ui.janelas.estilos_plotagem import JanelaEstilosPlotagem
from estructo_ui.janelas.tabela_caixas import TabelaCaixas


def _fabrica(_i):
    n = QSpinBox(); n.setRange(1, 10)
    d = QDoubleSpinBox(); d.setRange(0.0, 2.0); d.setDecimals(2)
    c = QComboBox(); c.addItems(["A", "B", "C"])
    return {1: n, 2: d, 3: c}


def test_valor_guardado_igual_ao_da_caixa(qtbot):
    t = TabelaCaixas(50, 4, _fabrica)
    qtbot.addWidget(t)
    casos = [(1, 7), (1, 99), (1, -3), (2, 0.123), (2, 0.125), (2, 5.0), (3, "B"), (3, "inexistente")]
    for k, (j, v) in enumerate(casos):
        t.definir(40, j, v)
        oraculo = _fabrica(0)[j]
        if j == 3:
            for anterior in [x for jj, x in casos[:k] if jj == 3]:
                oraculo.setCurrentText(anterior)
            oraculo.setCurrentText(v)
            esperado = oraculo.currentText()
        else:
            oraculo.setValue(v)
            esperado = oraculo.value()
        assert t.valor(40, j) == esperado and not t.criada(40)
    lidos = {j: t.valor(40, j) for j in (1, 2, 3)}
    t.habilitar(40, 3, False)
    w = t.cellWidget(40, 3)                     # pedir a caixa cria a linha com o que estava guardado
    assert t.criada(40) and not w.isEnabled()
    assert {j: t.valor(40, j) for j in (1, 2, 3)} == lidos
    assert t.valor(41, 1) == 1 and t.valor(41, 3) == "A" and not t.criada(41)     # nunca definidos: o inicial


def test_rolar_cria_as_linhas_que_aparecem(qtbot):
    t = TabelaCaixas(300, 4, _fabrica)
    qtbot.addWidget(t)
    t.resize(400, 300)
    t.show()
    qtbot.waitExposed(t)
    assert t.criada(0) and not t.criada(299)
    t.verticalScrollBar().setValue(t.verticalScrollBar().maximum())
    assert t.criada(299) and t.indexWidget(t.model().index(299, 1)) is not None
    assert sum(t.criada(i) for i in range(300)) < 100


def _todas(t):
    for i in range(t.rowCount()):
        t.cellWidget(i, 3)


def test_esquema_sem_caixas_le_o_mesmo_que_com_todas(qtbot):
    sob = {"partes": {"Pilar": {"contorno": {"formas": {"nivel": 3}}}}}
    preguicosa, cheia = JanelaEsquemaPlotagem(sob), JanelaEsquemaPlotagem(sob)
    qtbot.addWidget(preguicosa); qtbot.addWidget(cheia)
    assert not any(preguicosa.tabela_partes.criada(i) for i in range(preguicosa.tabela_partes.rowCount()))
    _todas(cheia.tabela_partes)
    for k in range(len(ep.ESTADOS)):
        preguicosa.estado.setCurrentIndex(k); cheia.estado.setCurrentIndex(k)
        assert preguicosa.sobreposicao() == cheia.sobreposicao()
    assert preguicosa.sobreposicao() == ep.diferencas(ep.padrao(), ep.do_edificio(sob))


def test_dwg_e_estilos_sem_caixas_leem_o_mesmo(qtbot):
    esquema = ep.padrao()
    a, b = JanelaConfigDwg({}, esquema), JanelaConfigDwg({}, esquema)
    qtbot.addWidget(a); qtbot.addWidget(b)
    _todas(b.tabela)
    assert not any(a.tabela.criada(i) for i in range(a.tabela.rowCount()))
    assert a.configuracao() == b.configuracao() == cd.padrao(esquema)
    i = a.linha_da_parte(*next((o, p) for o, ps in ep.PARTES.items() for p in ps))
    a.tabela.definir(i, 5, 0.70); b.tabela.cellWidget(i, 5).setValue(0.70)
    assert a.sobreposicao() == b.sobreposicao() != {}
    c, d = JanelaEstilosPlotagem({}, "Planta de fôrmas"), JanelaEstilosPlotagem({}, "Planta de fôrmas")
    qtbot.addWidget(c); qtbot.addWidget(d)
    _todas(d.tabela)
    assert c.estilo_da_tabela() == d.estilo_da_tabela()
    assert not any(c.tabela.criada(i) for i in range(c.tabela.rowCount()))
