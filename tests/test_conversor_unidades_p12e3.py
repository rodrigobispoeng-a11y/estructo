"""P.12e3: conversor de unidades. Oráculos: valores à mão com g = 9,80665 m/s² e coerência dimensional pelo nome."""
from __future__ import annotations

import re

import pytest

from estructo import conversor as cv
from estructo import unidades as un

# base independente (N e mm), escrita aqui e não lida do módulo
_F = {"N": 1.0, "kN": 1e3, "MN": 1e6, "kgf": 9.80665, "tf": 9806.65, "lbf": 4.4482216152605}
_L = {"mm": 1.0, "cm": 10.0, "m": 1e3, "km": 1e6, "pol": 25.4, "pé": 304.8}
_DERIVADAS = {"kPa": 1e-3, "MPa": 1.0, "GPa": 1e3, "bar": 0.1, "psi": 4.4482216152605 / 25.4 ** 2, "MPa/m": 1e-3}
_EXP = {"²": 2, "³": 3, "⁴": 4}


def _pelo_nome(unidade: str) -> float:
    if unidade in _DERIVADAS:
        return _DERIVADAS[unidade]
    total = 1.0
    for i, parte in enumerate(unidade.split("/")):
        for termo in parte.split("·"):
            base, e = re.fullmatch(r"([^²³⁴]+)([²³⁴]?)", termo).groups()
            v = {**_F, **_L}[base] ** _EXP.get(e, 1)
            total = total * v if i == 0 else total / v
    return total


@pytest.mark.parametrize("c", cv.CATEGORIAS, ids=lambda c: c.nome)
def test_fatores_coerentes_com_o_nome_da_unidade(c):
    ref = c.padrao
    for u, f in c.fatores.items():
        assert f / c.fatores[ref] == pytest.approx(_pelo_nome(u) / _pelo_nome(ref), rel=1e-12), u


@pytest.mark.parametrize("valor, nome, de, para, esperado", [
    (1.0, "Força", "tf", "kN", 9.80665), (1.0, "Momento", "tf·m", "kN·cm", 980.665),
    (250.0, "Pressão e tensão", "kgf/cm²", "MPa", 24.516625), (1.0, "Pressão e tensão", "kgf/cm²", "tf/m²", 10.0),
    (25.0, "Peso específico", "kN/m³", "tf/m³", 2.549290), (1.0, "Carga por metro", "tf/m", "N/mm", 9.80665),
    (1.0, "Coeficiente de reação", "kgf/cm³", "tf/m³", 1000.0), (5.0, "Área de aço por metro", "cm²/m", "mm²/m", 500.0),
    (1.0, "Área de aço", "pol²", "cm²", 6.4516), (1.0, "Inércia", "m⁴", "cm⁴", 1e8),
    (1.0, "Pressão e tensão", "MPa", "psi", 145.0377)])
def test_valores_a_mao(valor, nome, de, para, esperado):
    assert cv.converter(valor, nome, de)[para] == pytest.approx(esperado, rel=1e-6)


def test_as_unidades_do_projeto_concordam_com_o_conversor():
    for g, nome in (("forca", "Força"), ("momento", "Momento"), ("pressao", "Pressão e tensão"),
                    ("forca_por_comprimento", "Carga por metro"), ("peso_especifico", "Peso específico")):
        for u, f in un.grandeza(g).fatores.items():
            assert cv.categoria(nome).fatores[u] == pytest.approx(f, rel=1e-12), u


def test_escrever():
    assert [cv.escrever(v) for v in (0.0, 1.0, 9806.65, 0.0980665, -2.5, 1e6, 123456789.0)] == [
        "0", "1", "9.806,65", "0,0980665", "-2,5", "1.000.000", "123.456.789"]
    assert cv.escrever(1e12) == "1 × 10^12" and cv.escrever(2.5e-9) == "2,5 × 10^-9"


def test_erros():
    with pytest.raises(ValueError, match="não serve"):
        cv.converter(1.0, "Força", "MPa")
    with pytest.raises(ValueError, match="desconhecida"):
        cv.converter(1.0, "Cor", "m")


@pytest.fixture
def tela(qtbot):
    from estructo_ui.janelas.conversor_unidades import ConversorUnidades
    t = ConversorUnidades()
    qtbot.addWidget(t)
    return t


def _linha(t, unidade: str) -> str:
    return next(t.tabela.item(i, 0).text() for i in range(t.tabela.rowCount()) if t.tabela.item(i, 1).text() == unidade)


def test_tela_converte_ao_digitar_e_guarda_cada_grandeza(tela):
    from PySide6.QtGui import QGuiApplication
    tela.valor.setText("2,5")
    assert _linha(tela, "kN") == "24,51662"
    tela.mostrar(2)
    tela.unidade.setCurrentText("MPa")
    tela.valor.setText("25")
    assert _linha(tela, "kN/cm²") == "2,5"
    tela.mostrar(0)
    assert tela.valor.text() == "2,5" and _linha(tela, "kgf") == "2.500"
    tela.copiar(1)
    assert QGuiApplication.clipboard().text() == "2.500"


def test_tela_com_texto_invalido_nao_mostra_valor(tela):
    for texto in ("abc", ""):
        tela.valor.setText(texto)
        assert tela.tabela.rowCount() == 0 and tela.erro.text()


def test_botao_abre_o_conversor(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.registro.executar("calculadora.unidades")
    qtbot.addWidget(j._conversor_unidades)
    assert j._conversor_unidades.isVisible()
