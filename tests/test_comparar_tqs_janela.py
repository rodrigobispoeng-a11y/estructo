"""Revisão de 26/12/2026: a janela da comparação não mostra nem exporta o que é de outra planta."""
from __future__ import annotations

import pytest

from estructo.tqs import comparar_vigas as cv


@pytest.fixture
def janela(qtbot, tmp_path):
    from estructo_ui.janelas.comparar_tqs import JanelaCompararTQS
    for planta in ("Tipo", "Cobertura"):
        (tmp_path / planta / "VIGAS").mkdir(parents=True)
        (tmp_path / planta / "VIGAS" / "VGESFS.LST").write_text("")
    linha = cv.Linha("V1", 1, "Esforços", "Mk máx", "kN·m", 10.0, 20.0, situacao=cv.FORA)
    volta = {"r": ([cv.ComparacaoViga("V1", linhas=[linha])], [])}
    j = JanelaCompararTQS(lambda *a: volta["r"], [("p1", "Tipo"), ("p2", "Cobertura")], str(tmp_path), "p1")
    qtbot.addWidget(j)
    j.volta = volta
    assert j.planta.currentText() == "Tipo" and j.executar() and j.tabela.rowCount() == 1
    return j


def _vazia(j) -> bool:
    return (not j.comparacoes and not j.lista.count() and not j.tabela.rowCount() and j.grafico.comparacao is None
            and not j.exportar.isEnabled())


def test_trocar_a_planta_ou_o_pavimento_tira_a_comparacao(janela):
    janela.planta.setCurrentText("Cobertura")
    assert _vazia(janela) and janela.resumo.text() == ""
    assert janela.executar() and janela.exportar.isEnabled()
    janela.pavimento.setCurrentIndex(1)
    assert _vazia(janela)
    assert janela.executar()
    janela.pasta.setText(janela.pasta.text() + "x")
    assert _vazia(janela)


def test_sair_do_campo_da_pasta_sem_mudar_guarda_a_comparacao(janela):
    janela.pasta.editingFinished.emit()
    assert janela.planta.currentText() == "Tipo" and janela.tabela.rowCount() == 1 and janela.exportar.isEnabled()


def test_comparacao_vazia_diz_o_motivo(janela):
    janela.volta["r"] = ([], ["Nenhuma viga com o mesmo eixo"])
    assert janela.executar() and _vazia(janela)
    assert "Nenhuma viga com o mesmo eixo" in janela.resumo.text()
