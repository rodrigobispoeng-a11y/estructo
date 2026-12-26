"""RR.14 (15/12/2026, OBRA-7): planta com erro de modelo (conferência do modelo analítico, «S<n>-…») não impede o 2º
global sem mudança de reaproveitar as vigas das outras; o erro volta igual. Outro erro (memória, exceção qualquer)
continua sem guardar nada. Oráculo: a 1ª rodada (vigas e erros) no próprio teste."""
from __future__ import annotations

import pytest

from estructo import execucao_global as eg
from estructo import memoria_global as mg
from test_global_rapido_pg23 import _caso_duas_plantas, _vigas_iguais
from test_memoria_global_pg56 import _sem_recalcular

ERRO_MODELO = ("S2-MOLA-REGRA: vínculo V1: mola de pilar fictício sem fórmula conferida (G11 sem barra; G7 fora; "
               "D-183, D-375); S2-MOLA-REGRA: vínculo V2: mola (D-375)")


@pytest.fixture
def memoria(tmp_path, monkeypatch):
    monkeypatch.setenv("ESTRUCTO_MEMORIA_GLOBAL", str(tmp_path))
    yield tmp_path
    eg.esquecer_porticos()


def _com_erro_na_1a_planta(monkeypatch, ed, texto):
    from estructo.vigas import processamento as pv
    original = pv.processar_pavimento
    alvo = next(p.id for p in ed.pavimentos if p.vigas)

    def processar(projeto, edificio, pid, *a, **k):
        if pid == alvo:
            raise ValueError(texto)
        return original(projeto, edificio, pid, *a, **k)
    monkeypatch.setattr(pv, "processar_pavimento", processar)
    return alvo


def test_erro_de_modelo_guardado_com_as_outras_plantas(memoria, monkeypatch):
    proj, ed = _caso_duas_plantas()
    grupos = eg.DIMENSIONAR["pilares"]
    with monkeypatch.context() as m:
        alvo = _com_erro_na_1a_planta(m, ed, ERRO_MODELO)
        primeiro = eg.executar(proj, ed, grupos, processos=1)
    assert primeiro.erros_vigas == {alvo: ERRO_MODELO} and primeiro.vigas
    eg.esquecer_porticos()
    with monkeypatch.context() as m:
        _sem_recalcular(m)
        segundo = eg.executar(proj, ed, grupos, processos=1)
    assert segundo.erros_vigas == primeiro.erros_vigas
    _vigas_iguais(primeiro, segundo)


@pytest.mark.parametrize("texto", ["MemoryError", "processo de trabalho encerrado", "Erro: " + ERRO_MODELO])
def test_outro_erro_nao_guarda_as_vigas(memoria, monkeypatch, texto):
    proj, ed = _caso_duas_plantas()
    with monkeypatch.context() as m:
        _com_erro_na_1a_planta(m, ed, texto)
        eg.executar(proj, ed, eg.DIMENSIONAR["pilares"], processos=1)
    assert not [a for a in memoria.iterdir() if a.name.endswith("." + mg.VIGAS)]


def test_erros_de_modelo():
    assert mg.erros_de_modelo({}) and mg.erros_de_modelo({"p": ERRO_MODELO})
    assert not mg.erros_de_modelo({"p": "MemoryError"})
    assert not mg.erros_de_modelo({"p": ERRO_MODELO, "q": "BrokenProcessPool"})
    assert not mg.erros_de_modelo({"p": ""})
