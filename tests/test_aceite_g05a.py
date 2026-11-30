"""J.7: o ensaio do aceite do G05A (cenário da 5.3) roda no caminho real e não acha divergência entre planta, 3D (as
três vistas: Estrutura 3D, 3D e Elevação do modelador), árvore e inspector em nenhum passo.

Oráculos à mão: 20 pilares (5 × 4), 30 vigas (16 em x + 12 em y + 2 na linha de x = 20 m) e 12 lajes (4 × 3). Prismas
com o tipo simples (D-590: o lance fica na planta a que chega, e o pilar chega ao Tipo): 20 pilares × 1 lance + 30
vigas + 12 lajes = 62; com 10 repetições: 10 × (20 + 30 + 12) = 620. Os tempos só valem no hardware de referência: aqui só a mecânica."""
import pytest

pytest.importorskip("vtkmodules")


def test_cenario_da_5_3_sem_divergencia(monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from tools.ensaio_g05a.aceite import LIMITES_MS, executar, relatorio

    def pergunta(*_a, **_k):
        raise AssertionError("o ensaio não pode abrir caixa de diálogo")
    monkeypatch.setattr(QMessageBox, "question", staticmethod(pergunta))
    r = executar(repeticoes=2, largura=320, altura=200)
    assert r["vistas"] == 3
    passos = {p["passo"]: p for p in r["passos"]}
    assert all(p["divergencias"] == [] for p in r["passos"]), [p["divergencias"] for p in r["passos"]]
    lancado = passos["Tipo lançado (20 pilares, 30 vigas, 12 lajes)"]
    assert (lancado["pilares"], lancado["vigas"], lancado["lajes"], lancado["prismas"]) == (20, 30, 12, 62)
    assert lancado["recusados"] == []
    assert passos["Tipo replicado em 10 pavimentos"]["prismas"] == 620
    assert passos["Pilar P8 editado só na ocorrência 5"]["excecoes"] == 1
    vazio = passos["Ctrl+Z do modelo até o fim"]                     # J.8: o desfazer tudo chega ao edifício vazio
    assert (vazio["pilares"], vazio["vigas"], vazio["lajes"], vazio["prismas"], vazio["repeticoes"]) == (0, 0, 0, 0, 10)
    fim = r["passos"][-1]                                             # e o refazer tudo devolve tudo, com a exceção
    assert (fim["pilares"], fim["prismas"], fim["repeticoes"], fim["excecoes"]) == (20, 620, 10, 1)
    assert set(r["cenarios"]) == set(LIMITES_MS) and all(c["n"] >= 1 for c in r["cenarios"].values())
    assert "| nenhuma |" in relatorio(r)
