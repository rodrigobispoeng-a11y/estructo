"""RR.16: o pórtico das mesas da grelha guardado no processo pelo conteúdo do modelo, entre os blocos de
`mesas_guardadas()` (uma tarefa dos processos de trabalho do global = um bloco). Oráculo: o pórtico gerado do zero
(`portico.gerar`) e a grelha gerada sem nada guardado; contagem das gerações do pórtico."""
import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import grelha, portico
from estructo.modelo import Criterio
from tests.test_pilar_nasce_laje_ip2 import _caso


@pytest.fixture
def contar(monkeypatch):
    grelha._MESAS_DO_PROCESSO.clear()
    chamadas = []
    original = portico.gerar
    monkeypatch.setattr(portico, "gerar", lambda p, e: chamadas.append(id(e)) or original(p, e))
    yield chamadas
    grelha._MESAS_DO_PROCESSO.clear()


def _texto(s):
    return ct.texto_canonico(s) if hasattr(ct, "texto_canonico") else repr(s)


def test_dois_blocos_geram_o_portico_das_mesas_uma_vez(contar):
    proj, ed, piso, _cob, _p3 = _caso()
    with grelha.mesas_guardadas():
        a = grelha._portico_das_mesas(proj, ed)
    externas = len(contar)
    with grelha.mesas_guardadas():
        b = grelha._portico_das_mesas(proj, ed)
    assert len(contar) == externas            # o 2º bloco (outra tarefa) não gera de novo
    assert b is a
    assert _texto(a) == _texto(portico.gerar(proj, ed))


def test_grelha_igual_com_o_portico_guardado(contar):
    proj, ed, piso, _cob, _p3 = _caso()
    with grelha.mesas_guardadas():
        grelha.gerar(proj, ed, piso.id, 1)
    with grelha.mesas_guardadas():
        segunda = grelha.gerar(proj, ed, piso.id, 1)
    grelha._MESAS_DO_PROCESSO.clear()
    with grelha.mesas_guardadas():
        do_zero = grelha.gerar(proj, ed, piso.id, 1)
    assert _texto(segunda) == _texto(do_zero)


def test_modelo_ou_criterio_diferente_gera_de_novo(contar):
    proj, ed, piso, _cob, p3 = _caso()
    with grelha.mesas_guardadas():
        a = grelha._portico_das_mesas(proj, ed)
    n = len(contar)
    p3.lances[0].b = 0.30                      # o mesmo objeto, conteúdo diferente
    with grelha.mesas_guardadas():
        b = grelha._portico_das_mesas(proj, ed)
    assert len(contar) > n and b is not a
    n = len(contar)
    proj.criterios.append(Criterio("inercia_lajes", 1.0, "edifício", ed.id))
    with grelha.mesas_guardadas():
        grelha._portico_das_mesas(proj, ed)
    assert len(contar) > n


def test_fora_do_bloco_nada_guardado(contar):
    proj, ed, *_ = _caso()
    grelha._portico_das_mesas(proj, ed)
    n = len(contar)
    grelha._portico_das_mesas(proj, ed)
    assert len(contar) == 2 * n and not grelha._MESAS_DO_PROCESSO


def test_no_maximo_dois_modelos(contar):
    proj, ed, piso, _cob, p3 = _caso()
    for b in (0.20, 0.25, 0.30):
        p3.lances[0].b = b
        with grelha.mesas_guardadas():
            grelha._portico_das_mesas(proj, ed)
    assert len(grelha._MESAS_DO_PROCESSO) <= grelha.MESAS_DO_PROCESSO_MAX


def test_criterios_iguais_com_outro_id_reaproveitam(contar):
    """As tarefas montam o projeto do cálculo com critérios novos (id sorteado): o mesmo conteúdo reaproveita."""
    import copy
    from dataclasses import replace
    proj, ed, *_ = _caso()
    proj.criterios.append(Criterio("inercia_lajes", 0.25, "edifício", ed.id))
    with grelha.mesas_guardadas():
        a = grelha._portico_das_mesas(proj, ed)
    n = len(contar)
    outro = copy.copy(proj)
    outro.criterios = [Criterio(c.chave, c.valor, c.escopo, c.alvo, c.autor, c.data) for c in proj.criterios]
    assert [c.id for c in outro.criterios] != [c.id for c in proj.criterios]
    with grelha.mesas_guardadas():
        assert grelha._portico_das_mesas(outro, ed) is a
    assert len(contar) == n
    outro.criterios = [replace(c, valor=0.5) for c in outro.criterios]
    with grelha.mesas_guardadas():
        assert grelha._portico_das_mesas(outro, ed) is not a
