"""GD.19 (22/12/2026): `separar_tabela` separa a tabela de consumo sem gravar e ler a planta inteira duas vezes. Oráculo:
o caminho de antes, refeito aqui (duas cópias lidas do texto, apagando a tabela de uma e a planta da outra)."""
from __future__ import annotations

import io

import ezdxf

from estructo.desenho import planta_folha as plf
from tests.test_tabela_consumo_sobre_carimbo_07_12 import _planta_com_tabela


def _texto(dxf) -> str:
    s = io.StringIO()
    dxf.write(s)
    return s.getvalue()


def _pelas_copias(dxf):
    regiao, texto = plf._regiao_da_tabela(dxf), _texto(dxf)
    saida = []
    for da_tabela in (False, True):
        copia = ezdxf.read(io.StringIO(texto))
        msp = copia.modelspace()
        for e in list(msp):
            if plf._na_tabela(e, regiao) is not da_tabela:
                msp.delete_entity(e)
        saida.append(copia)
    return saida


def _entidades(dxf):
    return [e.dxftype() + repr(sorted(e.dxfattribs().items(), key=lambda p: p[0])) for e in dxf.modelspace()]


def test_planta_e_tabela_iguais_as_das_copias():
    dxf = _planta_com_tabela()
    antes = _entidades(dxf)
    esperadas = _pelas_copias(dxf)
    obtidas = plf.separar_tabela(dxf)
    for esperada, obtida in zip(esperadas, obtidas):
        assert _entidades(obtida) and _entidades(obtida) == _entidades(esperada)
        assert plf._assinatura(obtida) == plf._assinatura(esperada)
        assert obtida.header["$INSUNITS"] == esperada.header["$INSUNITS"]
        # o que se guarda na folha é o texto: relido, traz as mesmas entidades
        assert _entidades(ezdxf.read(io.StringIO(_texto(obtida)))) == _entidades(esperada)
    assert _entidades(dxf) == antes                      # a planta da tela fica inteira depois das gravações
    assert not dxf.audit().has_errors


def test_gravacao_que_falha_devolve_a_planta_inteira():
    dxf = _planta_com_tabela()
    antes = _entidades(dxf)
    planta, _tabela = plf.separar_tabela(dxf)

    class Fecha:
        def write(self, _texto):
            raise OSError("disco cheio")
    try:
        planta.write(Fecha())
    except OSError:
        pass
    else:
        raise AssertionError("a falha da gravação tem de subir")
    assert _entidades(dxf) == antes
