"""I.5: o ensaio de latências da vista 3D roda no caminho real e o pilar alvo é achado depois do corte.

Os tempos só valem no hardware de referência (Predator, docs/hardware/latencias-vista3d.md); aqui se confere a
mecânica: cada cenário tem medidas, o limite certo, as duas vistas 3D estão abertas e a seleção acerta (pilar da
fachada da frente em x = 15 m, do lado mantido pelo corte em x = 11 m; viga achada pelo raio; nada no vazio)."""
import pytest

pytest.importorskip("vtkmodules")


def test_ensaio_de_latencias_roda_e_acerta_o_alvo(monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from tools.ensaio_vista3d.latencias import LIMITES_MS, medir, relatorio

    def pergunta(*_a, **_k):    # fora do pytest ninguém responde a caixa: o ensaio travou assim no Windows (09/11)
        raise AssertionError("o ensaio não pode abrir caixa de diálogo")
    monkeypatch.setattr(QMessageBox, "question", staticmethod(pergunta))
    r = medir(repeticoes=3, largura=640, altura=360)
    assert set(r["cenarios"]) == set(LIMITES_MS)
    for chave, est in r["cenarios"].items():
        assert est["n"] >= 3 and est["mediana_ms"] > 0 and est["limite_ms"] == LIMITES_MS[chave]
    assert r["acertos"] == {"selecao_acerto": "3/3", "selecao_raio": "3/3", "selecao_vazio": "3/3"}
    assert r["vistas"] == 2 and r["gpu"]                 # a placa usada fica no relatório (2 placas no Predator)
    texto = relatorio(r)
    assert "Seleção depois de corte: vazio (raio inteiro)" in texto and "| 500 |" in texto
