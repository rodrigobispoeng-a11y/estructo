"""Somatório de reações no visualizador de esforços (TQS V26, captura 12).

Oráculo independente, cálculo à mão: o pilar em balanço de `test_visualizador_esforcos` (L = 3 m, engastado na base,
carga lateral uniforme Q = 2 kN/m em Y, ELU1 = 1,4 × Lateral). Equilíbrio de forças: a reação no engaste vale
Fy = −1,4·Q·L = −8,4 kN (oposta à carga) e não há Fx nem Fz. O painel e a linha «Σ» da tabela trazem esse valor, e a
soma da coluna Fy dos apoios é igual à linha Σ.
"""
from __future__ import annotations

import pytest

from estructo import unidades as un
from test_visualizador_esforcos import L, Q, _janela


def _escolher_comb(j, tipo):
    for i in range(j.combinacao.count()):
        if j.combinacao.itemData(i)[0] == tipo:
            j.combinacao.setCurrentIndex(i)
            return
    raise AssertionError(tipo)


def test_somatorio_de_reacoes_no_balanco(qtbot):
    from estructo_ui.janelas.visualizador_esforcos import apresentar_fisica
    j, _p, _b = _janela(qtbot)
    assert j.acao_somatorio.isCheckable() and not j.acao_somatorio.isChecked()
    # na envoltória não há uma reação única: o painel pede uma combinação
    j.acao_somatorio.setChecked(True)
    assert j.combinacao.currentData()[0] == "env"
    assert j.somatorio() is None and "somatorio" in j._atores
    assert "escolha uma combinação" in j.titulo_dados.text().lower()
    _escolher_comb(j, "comb")
    s = j.somatorio()
    assert s.fy == pytest.approx(-1.4 * Q * L, rel=1e-9)
    assert s.fx == pytest.approx(0.0, abs=1e-9) and s.fz == pytest.approx(0.0, abs=1e-9)
    assert s.apoios == 1
    # tabela: um apoio e a linha Σ; a coluna Fy (tf) soma o Σ
    col = [j.tabela.horizontalHeaderItem(c).text() for c in range(j.tabela.columnCount())].index(
        f"Fy ({un.unidade_de_apresentacao('forca')})")
    ultima = j.tabela.rowCount() - 1
    assert j.tabela.item(ultima, 0).text() == "Σ"
    fy_apoios = sum(un.ler_numero(j.tabela.item(r, col).text()) for r in range(ultima))
    assert fy_apoios == pytest.approx(un.ler_numero(j.tabela.item(ultima, col).text()), abs=0.011)
    assert un.ler_numero(j.tabela.item(ultima, col).text()) == pytest.approx(
        apresentar_fisica(-1.4 * Q * L, "forca")[0], abs=0.006)
    texto = j._atores["somatorio"][0].GetInput()
    assert "Somatório de reações" in texto and "Fy =" in texto and "Momentos em" in texto
    # desligado: some o painel e a tabela volta ao elemento
    j.acao_somatorio.setChecked(False)
    assert "somatorio" not in j._atores
