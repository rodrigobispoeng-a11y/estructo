"""AB.3 (06/12/2026, thread «APARÊNCIA E BOTÕES»): figura viva em cada calculadora (viga, laje, escada, estaca e
sapata). As figuras não calculam nada: desenham a entrada e o resultado do núcleo. Os testes conferem que cada
calculadora tem a sua figura, que ela acompanha os campos (antes do Calcular) e que pinta nos dois temas."""
from PySide6.QtGui import QColor, QImage

from estructo_ui import tema
from estructo_ui.janelas import croqui_calculadora as cc


def _pinta(w) -> int:
    """Renderiza o croqui e devolve quantas cores distintas aparecem numa amostra (fundo liso = 1)."""
    w.resize(380, 320)
    img = QImage(w.size(), QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    w.render(img)
    cores = {img.pixel(x, y) for x in range(0, 380, 3) for y in range(0, 320, 3)}
    return len(cores)


def test_viga_mostra_secao_e_barras(qtbot):
    from estructo_ui.janelas.calculadora_viga import JanelaCalculadoraViga
    j = JanelaCalculadoraViga(perfil="TQS")
    qtbot.addWidget(j)
    j.recalcular()
    assert isinstance(j.croqui, cc.CroquiSecaoViga)
    assert j.croqui.resultado is j.resultado
    caixa = j.croqui.caixa()
    assert caixa.width() > j.croqui.dados.bw * 100           # bw mais a folga das cotas
    assert _pinta(j.croqui) > 20


def test_laje_acompanha_os_lados_sem_calcular(qtbot):
    from estructo_ui.janelas.calculadora_laje import CalculadoraLaje
    j = CalculadoraLaje()
    qtbot.addWidget(j)
    j.lados["y1"].setCurrentIndex(2)                       # engaste perfeito
    assert j.croqui.lados["y1"] == "engaste"
    j.vao_x.setValue(6.0)
    assert j.croqui.lx == 600
    assert _pinta(j.croqui) > 10


def test_escada_patamar_e_armadura(qtbot):
    from estructo_ui.janelas.calculadora_escada import CalculadoraEscada
    j = CalculadoraEscada()
    qtbot.addWidget(j)
    sem = j.croqui.caixa().width()
    assert j.croqui.principal.startswith("Ø")              # o Calcular da abertura traz a armadura
    j.patamar.setValue(1.20)
    assert j.croqui.caixa().width() == sem + 120            # o patamar entra na figura na hora
    assert j.croqui.principal == ""                         # dados mudaram: sem armadura antiga na figura
    j.calcular()
    assert "armadura principal" in j.croqui.rodape()[-1][0]
    n, _e = j.croqui.rodape()[0][0].split(" degraus")
    assert int(n) == round(300 / 28)
    assert _pinta(j.croqui) > 10


def test_estaca_perfil_acompanha_ponta_e_na(qtbot):
    from estructo_ui.janelas.calculadora_estaca import CalculadoraEstaca
    j = CalculadoraEstaca()
    qtbot.addWidget(j)
    assert j.croqui.dados.ponta == j.ponta.value()
    j.ponta.setValue(9.5)
    assert j.croqui.dados.ponta == 9.5
    assert j.croqui.caixa().height() >= 10.5               # a figura desce até 1 m abaixo da ponta
    j.com_na.setChecked(True)
    assert j.croqui.dados.nivel_agua == j.na.value()
    assert "fim da sondagem 10,00 m" in j.croqui.rodape()[0][0]
    assert _pinta(j.croqui) > 10


def test_sapata_planta_e_corte(qtbot):
    from estructo_ui.sapatas.calculadora import CalculadoraSapata
    j = CalculadoraSapata()
    qtbot.addWidget(j)
    assert j.croqui.folga == 5.0                            # folga da sapata do modelo, em cm
    j.B.setValue(2.6)
    caixa = j.croqui.caixa()
    assert caixa.width() == 260 + 20
    j.com_df.setChecked(True)
    assert "Df = 1,50 m" in j.croqui.rodape()[0][0]
    assert _pinta(j.croqui) > 10


def test_sem_dados_mostra_aviso_sem_erro(qtbot):
    for classe in (cc.CroquiSecaoViga, cc.CroquiLaje, cc.CroquiEscada, cc.CroquiEstaca, cc.CroquiSapata):
        w = classe()
        qtbot.addWidget(w)
        assert w.caixa() is None
        assert _pinta(w) >= 1


def test_pinta_no_tema_escuro(qtbot):
    from estructo_ui.janelas.calculadora_escada import CalculadoraEscada
    from estructo_ui.janelas.calculadora_estaca import CalculadoraEstaca
    anterior = tema.tema_atual()
    try:
        tema.definir_tema("escuro")
        for classe in (CalculadoraEscada, CalculadoraEstaca):
            j = classe()
            qtbot.addWidget(j)
            assert _pinta(j.croqui) > 10
    finally:
        tema.definir_tema(anterior)
