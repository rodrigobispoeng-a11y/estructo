"""07/12/2026 (Eng. Rodrigo): «para todas as calculadoras: ao se editar a geometria, os croquis com o esquema da
geometria devem se atualizar automaticamente, sem precisar clicar em calcular». O cálculo continua só no Calcular
(regra de 06/12): editar a geometria redesenha a figura, não troca o resultado e marca o que depende dele como
pendente. Laje, escada, estaca, sapata, muro, punção e chumbamento já eram vivos (AB.3, test_croquis_calculadoras_ab3).
Oráculo: as medidas digitadas (a figura mostra exatamente o que o campo recebeu)."""
from estructo_ui.janelas import croqui_calculadora as cc


def _digitar(campo, texto: str) -> None:
    """Como o usuário: o texto entra no editor e o campo emite valorAlterado."""
    campo.editor.setText(texto)
    campo.editor.textEdited.emit(texto)


def test_viga_redesenha_a_secao_sem_calcular(qtbot):
    from estructo_ui.janelas.calculadora_viga import JanelaCalculadoraViga
    j = JanelaCalculadoraViga(perfil="TQS")
    qtbot.addWidget(j)
    antes = j.resultado
    assert antes is not None and j.croqui.pendente == ""
    _digitar(j.bw, "40")
    _digitar(j.h, "80")
    assert j.resultado is antes                                    # nada calculado
    assert abs(j.croqui.dados.bw - 0.40) < 1e-9 and abs(j.croqui.dados.h - 0.80) < 1e-9
    assert j.croqui.resultado is None                              # barras antigas fora da figura nova
    assert "Calcular" in j.croqui.pendente
    j.recalcular()
    assert j.croqui.resultado is j.resultado and j.croqui.pendente == ""


def test_pilar_redesenha_a_secao_sem_calcular(qtbot):
    from estructo_ui.janelas.calculadora_pilar import JanelaCalculadoraPilar
    j = JanelaCalculadoraPilar(perfil="TQS")
    qtbot.addWidget(j)
    antes = j.resultado
    _digitar(j.b, "60")
    assert j.resultado is antes
    sec = j.resumo.desenho.secao
    xs = [p[0] for c in sec.contornos for p in c]
    assert abs((max(xs) - min(xs)) - 0.60) < 1e-9
    assert not sec.barras and "Calcular" in j.resumo.desenho.legenda
    j.forma.setCurrentIndex([j.forma.itemData(i) for i in range(j.forma.count())].index("circular"))
    assert len(j.resumo.desenho.secao.contornos[0]) > 8            # o círculo na hora
    j.recalcular()
    assert j.resumo.desenho.secao.barras and j.resumo.desenho.legenda == ""


def test_protendida_redesenha_secao_e_cabo_sem_calcular(qtbot):
    from estructo_ui.janelas.calculadora_protendida import JanelaCalculadoraProtendida
    j = JanelaCalculadoraProtendida(perfil="TQS")
    qtbot.addWidget(j)
    antes = j.resultado
    _digitar(j.h, "120")
    _digitar(j.y_cabo, "12")
    assert j.resultado is antes and j.diagrama.resultado is None
    sp, y_cabo = j.diagrama.geometria
    assert abs(sp.sec.h - 120) < 1e-9 and abs(y_cabo - 0.12) < 1e-9
    j.diagrama.resize(600, 300)
    j.diagrama.grab()                                              # pinta sem resultado
    j.recalcular()
    assert j.diagrama.resultado is j.resultado and j.diagrama.geometria is None


def test_obliqua_redesenha_a_secao_sem_calcular(qtbot):
    from estructo_ui.janelas.secao_obliqua import JanelaSecaoObliqua
    j = JanelaSecaoObliqua(perfil="TQS")
    qtbot.addWidget(j)
    antes = j.secao
    _digitar(j.b, "80")
    assert j.secao is antes                                        # a do último cálculo
    xs = [p[0] for c in j.desenho.secao.contornos for p in c]
    assert abs((max(xs) - min(xs)) - 0.80) < 1e-9


def test_bloco_tem_croqui_vivo(qtbot):
    from estructo_ui.blocos.calculadora import CalculadoraBloco
    j = CalculadoraBloco()
    qtbot.addWidget(j)
    assert isinstance(j.croqui, cc.CroquiBloco)
    vis = j.visualizador
    assert len(j.croqui.bloco.estacas) == 4
    j.n.setCurrentIndex([j.n.itemData(i) for i in range(j.n.count())].index(5))
    j.diametro.setValue(0.50)
    assert j.visualizador is vis                                   # nada recalculado
    assert len(j.croqui.bloco.estacas) == 5
    assert all(abs(e.diametro - 0.50) < 1e-9 for e in j.croqui.bloco.estacas)
    j.croqui.resize(300, 360)
    assert not j.croqui.grab().isNull()
