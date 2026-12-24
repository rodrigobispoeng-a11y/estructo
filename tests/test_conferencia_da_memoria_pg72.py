"""PG.72: a conferência do que vai para a memória entre globais (`memoria_global._mesmo_conteudo`) pelos bytes do pickle sem
identidade. Oráculo: a regra de antes (`repr` igual), que segue no código para o que os bytes não decidem."""
from __future__ import annotations

import pickle
from dataclasses import dataclass, field, replace

import numpy as np
import pytest

from estructo import memoria_global as mg
from estructo.analitico.solver.tabela import compactar


@dataclass
class _Peca:
    nome: str
    x: float
    lista: list = field(default_factory=list)


def _valor():
    texto = "".join(["V", "101"])
    return {"a": [_Peca(texto, 0.1 + 0.2), _Peca("V" + "101", -0.0, [None, True, (1, 2.5)])],
            "t": compactar({f"b{i}": (np.float64(i) / 3, np.float64(-i)) for i in range(100)}),
            "m": np.arange(6.0).reshape(2, 3), "s": np.float64(0.1)}


@pytest.fixture
def sem_repr(monkeypatch):
    def nunca(_valor):
        raise AssertionError("foi ao repr")
    monkeypatch.setattr(mg, "_repr", nunca)


def test_ida_e_volta_confere_sem_o_repr(sem_repr):
    v = _valor()
    volta = pickle.loads(pickle.dumps(v, protocol=5))
    assert mg._mesmo_conteudo(volta, v)
    dados = mg._pickle_que_volta_igual(v)
    assert dados is not None and mg._mesmo_conteudo(pickle.loads(dados), v)


@pytest.mark.parametrize("mudar", [
    lambda v: v["a"].__setitem__(0, replace(v["a"][0], x=0.3)),                   # 0,1 + 0,2 ≠ 0,3 no último algarismo
    lambda v: v["a"][1].lista.append(0),
    lambda v: v["a"].reverse(),
    lambda v: v.__setitem__("s", 0.1),                                            # float do Python no lugar do numpy
    lambda v: v.__setitem__("t", compactar({**dict(v["t"].items()), "b7": (np.float64(7.0), np.float64(0.0))})),
])
def test_qualquer_diferenca_aparece(mudar):
    a, b = _valor(), _valor()
    assert mg._mesmo_conteudo(a, b)
    mudar(b)
    assert not mg._mesmo_conteudo(a, b) and mg._repr(a) != mg._repr(b)


def test_matriz_grande_tambem_e_comparada_numero_a_numero():
    """O `repr` de uma matriz grande do numpy corta o meio dela; os bytes não. Só o que difere de fato vai ao `repr`."""
    a = np.zeros(5000)
    b = a.copy()
    b[2500] = 1.0
    assert mg._resumo_sem_identidade(a) != mg._resumo_sem_identidade(b)
    assert mg._resumo_sem_identidade(a) == mg._resumo_sem_identidade(np.zeros(5000))


def test_ciclo_fica_com_o_repr():
    a, b = [1.0], [1.0]
    a.append(a)
    b.append(b)
    assert mg._mesmo_conteudo(a, b)
    b[0] = 2.0
    assert not mg._mesmo_conteudo(a, b)


def test_marca_de_peca_que_saiu_da_armacao_nao_passa():
    """O pickle da armação perde a marca de uma peça que não está nela; o `repr` a mostrava, e a conferência a vê."""
    from estructo.vigas.armacao import ArmacaoViga
    a = ArmacaoViga.__new__(ArmacaoViga)
    for nome in ("barras", "dobradas_cortante", "dobradas", "grampos", "grampos_ancoragem", "estribos", "furos"):
        setattr(a, nome, [])
    peca, solta = _Peca("N1", 1.0), _Peca("N2", 2.0)
    a.barras = [peca]
    a.marcas = {id(peca): 1}
    volta = pickle.loads(pickle.dumps(a, protocol=5))
    assert mg._resumo_sem_identidade(volta) == mg._resumo_sem_identidade(a)
    a.marcas[id(solta)] = 2
    volta = pickle.loads(pickle.dumps(a, protocol=5))
    assert list(volta.marcas.values()) == [1]
    assert mg._resumo_sem_identidade(volta) != mg._resumo_sem_identidade(a)


def test_vigas_de_um_global_sem_processos_conferem_sem_o_repr(sem_repr):
    """As vigas feitas no próprio processo ainda não passaram por um pickle: a ordem dos atributos da armação é outra."""
    from estructo import execucao_global as eg
    from test_global_rapido_pg23 import _caso_duas_plantas
    proj, ed = _caso_duas_plantas()
    r = eg.executar(proj, ed, eg.DIMENSIONAR["vigas"], processos=1)
    assert r.ok and r.vigas
    for proc in r.vigas.values():
        assert mg._pickle_que_volta_igual(proc) is not None
