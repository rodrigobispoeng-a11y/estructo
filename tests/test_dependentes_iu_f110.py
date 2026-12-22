"""IU.F110 (15/12/2026, comandos ≤ 50 ms): `dependentes` monta só os elementos que apontam para o id, na ordem de
sempre. Oráculo: o filtro de antes sobre `elementos_fisicos` inteiro, para todo id do edifício-modelo e de um edifício
com blocos, sapatas, furos e aberturas."""
from pathlib import Path

import pytest

from estructo.modelo import elementos as el

EXEMPLO = Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


def _oraculo(edificio, ident):
    return [e for e in el.elementos_fisicos(edificio) if any(alvo == ident for papel, alvo in e.relacoes
                                                             if papel not in ("nasce_em", "morre_em"))]


def _todos_os_ids(edificio):
    ids = {e.id for e in el.elementos_fisicos(edificio)}
    ids |= {alvo for e in el.elementos_fisicos(edificio) for _, alvo in e.relacoes if isinstance(alvo, str)}
    return sorted(ids) + ["", "nao-existe"]


def _conferir(edificio):
    total = 0
    for ident in _todos_os_ids(edificio):
        esperado = _oraculo(edificio, ident)
        obtido = el.dependentes(edificio, ident)
        assert obtido == esperado
        assert [e.objeto for e in obtido] == [e.objeto for e in esperado]
        total += len(obtido)
    assert total > 0


def test_dependentes_igual_ao_filtro_de_antes_no_exemplo_3d():
    from tools.exemplo_3d import edificio_exemplo
    _conferir(edificio_exemplo())


def test_dependentes_igual_ao_filtro_de_antes_no_edificio_modelo():
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    from estructo.modelo import arquivo
    for ed in arquivo.abrir(str(EXEMPLO)).edificios:
        _conferir(ed)


def test_elementos_fisicos_sem_filtro_iguais():
    from tools.exemplo_3d import edificio_exemplo
    ed = edificio_exemplo()
    assert el.elementos_fisicos(ed, aponta_para=None) == el.elementos_fisicos(ed)
