"""J.19 (pedido de 11/11/2026 19h22): os modos de captura do AutoCAD na planta, na barra de estado, na lista e na caixa
de configuração (gravada no programa). O cálculo de cada modo está em tests/test_snaps_autocad.py."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPointF

from estructo.geometria import formas as fm
from tests.test_cortes_edicao import _janela, _pixel


def test_caixa_de_configuracao_liga_os_modos_e_o_raio(qtbot, monkeypatch):
    from estructo_ui.janelas.capturas import JanelaCapturas
    janela, planta, ed, tipo = _janela(qtbot)

    def confirmar(j: JanelaCapturas) -> bool:
        assert set(j.caixas) == set(janela.capturas)
        j.findChild(type(j.caixas["Centro"]), "capturaModo_snap_tangente")   # os modos têm nome próprio
        j.caixas["Tangente"].setChecked(True)
        j.caixas["Extremidade"].setChecked(False)
        j.raio.setValue(15)
        return True
    monkeypatch.setattr(janela, "abrir_janela_capturas", confirmar)
    janela.configurar_capturas()
    assert janela.capturas["Tangente"].isChecked() and not janela.capturas["Extremidade"].isChecked()
    assert "Tangente" in planta.snaps_ativos() and "Extremidade" not in planta.snaps_ativos()
    assert planta.raio_snap_px == 15
    # gravado no programa: uma janela nova abre com os mesmos modos
    from estructo_ui.janela_principal import JanelaPrincipal
    outra = JanelaPrincipal(configuracoes=janela.configuracoes)
    qtbot.addWidget(outra)
    assert outra.capturas["Tangente"].isChecked() and not outra.capturas["Extremidade"].isChecked()
    assert outra.raio_de_captura() == 15


def test_ligar_todos_e_limpar(qtbot):
    from estructo_ui.janela_principal import ICONES_CAPTURA
    from estructo_ui.janelas.capturas import JanelaCapturas
    j = JanelaCapturas(ICONES_CAPTURA, {"Extremidade"}, 10)
    qtbot.addWidget(j)
    j.findChild(type(j.raio).__mro__[0], "capturasRaio")
    from PySide6.QtWidgets import QPushButton
    j.findChild(QPushButton, "capturasTodos").click()
    assert j.ligadas() == set(ICONES_CAPTURA)
    j.findChild(QPushButton, "capturasLimpar").click()
    assert j.ligadas() == set()


def test_lista_da_barra_tem_todos_e_configurar(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    textos = [a.text() for a in janela.menu_capturas.actions() if not a.isSeparator()]
    assert textos[:16] == [("Ortogonal (F10)" if n == "Ortogonal" else n) for n in janela.capturas]
    assert textos[-1] == "Configurar capturas…"


def test_circulo_temporario_da_centro_e_tangente_na_planta(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.definir_capturas({"Centro", "Tangente"})
    planta.enquadrar()
    for _ in range(8):
        planta.zoom_em(_pixel(planta, 20.0, 20.0), 1.25)
    planta.adicionar_forma_temporaria(fm.circulo((20.0, 20.0), (21.0, 20.0)))   # depois do zoom (o zoom as apaga)
    planta.comando = "medir"                    # 04/12/2026: só o Selecionar não captura
    # sobre a curva a 60°: o centro
    planta.mover_cursor(QPointF(_pixel(planta, 20.5, 20.0 + 0.866)))
    assert planta.ultimo_snap.tipo == "Centro" and planta.ultimo_snap.ponto == pytest.approx((20.0, 20.0))


def test_extensao_pela_linha_tocada(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.definir_capturas({"Extensão"})
    planta.enquadrar()
    for _ in range(6):
        planta.zoom_em(_pixel(planta, 32.0, 30.0), 1.25)
    planta.adicionar_forma_temporaria(fm.Forma("Linha", ((30.0, 30.0), (32.0, 30.0))))
    planta.comando = "medir"                    # 04/12/2026: só o Selecionar não captura
    planta.mover_cursor(QPointF(_pixel(planta, 31.0, 30.0)))          # toca a linha: fica adquirida
    planta.mover_cursor(QPointF(_pixel(planta, 33.0, 30.02)))
    # o ponto vai para a reta prolongada (y = 30), na abscissa do cursor (arredondada ao pixel)
    assert planta.ultimo_snap.tipo == "Extensão" and planta.ultimo_snap.ponto[1] == pytest.approx(30.0)
    assert planta.ultimo_snap.ponto[0] == pytest.approx(33.0, abs=2 / planta._escala)


def test_marcadores_de_cada_modo():
    from estructo.geometria.snaps import TIPOS_SNAP
    from estructo_ui.planta.vista import _marcador
    formas = {t: _marcador(t) for t in TIPOS_SNAP if t != "Ortogonal"}
    assert all(not c.isEmpty() for c in formas.values())
    # cada modo tem o símbolo próprio (No eixo e Mais próximo dividem a ampulheta, como nos CADs)
    distintos = {repr([(c.elementAt(k).x, c.elementAt(k).y) for k in range(c.elementCount())]) for c in formas.values()}
    assert len(distintos) == len(formas) - 1


def test_centro_geometrico_de_fabrica_nao_tira_a_ponta_do_eixo_da_viga(qtbot):
    """Revisor J.19, 2ª rodada: viga em U do Tipo com eixo (4,5; 10,5)–(4,5; 12)–(9,5; 12)–(9,5; 10,5); o centroide do
    contorno dela fica a ~24 cm do eixo, dentro da laje. Com as capturas de fábrica e o cursor sobre o eixo em (7; 12),
    a captura tem de ser o próprio eixo (No eixo em (7; 12)), em qualquer zoom."""
    from PySide6.QtCore import QPointF
    from tests.test_cortes_edicao import _janela, _pixel
    janela, planta, ed, tipo = _janela(qtbot)
    assert "Centro geométrico" in planta.snaps_ativos()
    planta.enquadrar()
    planta.comando = "medir"                    # 04/12/2026: só o Selecionar não captura
    for alvo in (35.0, 60.0):                                   # px/m: raio de 0,29 m e de 0,17 m
        planta.zoom_em(_pixel(planta, 7.0, 12.0), alvo / planta._escala)
        planta.mover_cursor(QPointF(_pixel(planta, 7.0, 12.0)))
        s = planta.ultimo_snap
        assert s is not None and s.tipo == "No eixo" and s.ponto == pytest.approx((7.0, 12.0), abs=1e-6)


def test_so_o_selecionar_nao_captura(qtbot):
    """Pedido do Eng. Rodrigo (04/12/2026 19h41 Cuiabá): «elimine a captura automática no modelador quando somente a
    ferramenta de seleção estiver ativada». Oráculo: o mesmo cursor sobre o eixo da viga em (7; 12) do teste acima
    não captura nada no Selecionar (o ponto é o do mouse) e volta a capturar «No eixo» com um comando de clique."""
    from PySide6.QtCore import QPointF
    from tests.test_cortes_edicao import _janela, _pixel
    janela, planta, ed, tipo = _janela(qtbot)
    planta.enquadrar()
    planta.zoom_em(_pixel(planta, 7.0, 12.0), 60.0 / planta._escala)
    pixel = _pixel(planta, 7.0, 12.03)
    assert planta.comando is None
    planta.mover_cursor(QPointF(pixel))
    assert planta.ultimo_snap is None and not planta.marcador.isVisible()
    assert planta.ponto_cursor == pytest.approx(planta._modelo_no_pixel(pixel.x(), pixel.y()))
    planta.comando = "medir"
    planta.mover_cursor(QPointF(pixel))
    assert planta.ultimo_snap is not None and planta.ultimo_snap.tipo == "No eixo"
