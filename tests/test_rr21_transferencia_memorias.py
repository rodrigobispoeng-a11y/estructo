"""RR.21 (15/12/2026, desempenho da transferência ao pórtico): durante a transferência a memória da geometria e da
rigidez do solver guarda os elementos de todas as grelhas (`nucleo.memorias_ampliadas`). Sem oráculo novo: só memória,
o pórtico transferido tem de sair IGUAL (mesmo hash) com e sem a memória ampliada."""
from __future__ import annotations

import contextlib

import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import portico, transferencia
from estructo.analitico.solver import nucleo as nu
from estructo.analitico.solver import snapshot as ss
from test_determinismo_vi10b5 import edificio


def _limpar():
    for memo in (nu._MEMORIA_GEOMETRIA, nu._MEMORIA_RIGIDEZ, nu._MEMORIA_ELEMENTOS, ss._MEMORIA_EIXOS):
        memo.clear()


def test_limite_ampliado_so_dentro_do_bloco():
    fora = nu._limite(nu.MEMORIA_RIGIDEZ_MAX)
    with nu.memorias_ampliadas(100000):
        assert nu._limite(nu.MEMORIA_RIGIDEZ_MAX) >= 150000
        with nu.memorias_ampliadas(10):                     # bloco de dentro menor não baixa o de fora
            assert nu._limite(nu.MEMORIA_RIGIDEZ_MAX) >= 150000
        nu._MEMORIA_GEOMETRIA.update({("teste", k): None for k in range(fora + 10)})
    assert nu._limite(nu.MEMORIA_RIGIDEZ_MAX) == fora
    assert not any(isinstance(k, tuple) and k[:1] == ("teste",) for k in nu._MEMORIA_GEOMETRIA)


@pytest.mark.usefixtures("area_de_carga_nos_eixos")
def test_transferencia_igual_com_e_sem_memoria_ampliada(monkeypatch):
    proj, ed, _ter = edificio("nomes")
    pt = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    _limpar()
    com = transferencia.transferir_edificio(proj, ed, pt).portico
    monkeypatch.setattr(nu, "memorias_ampliadas", lambda n: contextlib.nullcontext())
    _limpar()
    sem = transferencia.transferir_edificio(proj, ed, pt).portico
    assert com.hash == sem.hash and com == sem


def test_textos_ampliados_so_dentro_do_bloco():
    """RR.22: a memória dos textos do hash guarda mais só dentro do bloco; ao sair, a que passou do limite se apaga
    e o hash de um snapshot é o mesmo com a memória cheia, vazia ou ampliada."""
    from estructo.analitico import contrato as ct
    proj, ed, _ter = edificio("nomes")
    s = portico.gerar(proj, ed)
    ct._ITENS.clear()
    frio = ct.com_hash(s).hash
    fora = ct._ITENS_MAXIMO
    with ct.textos_ampliados(fora * 3):
        assert ct._ITENS_MAXIMO == fora * 3
        assert ct.com_hash(s).hash == frio
        ct._ITENS.update({("teste", k): (None, "") for k in range(fora + 1)})
    assert ct._ITENS_MAXIMO == fora and not ct._ITENS
    with ct.textos_ampliados(1):
        assert ct._ITENS_MAXIMO == fora
    assert ct.com_hash(s).hash == frio
