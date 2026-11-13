"""P.13a (regra do Eng. Rodrigo de 13/11/2026 14h22 Cuiabá): contrato da Central de avisos e erros.

Erro grave (consistência: laje sem apoio, viga solta) bloqueia o processamento global; erro e aviso vão para a Central
depois do processamento. Oráculo do aviso de conforto (à mão): escada com espelho 0,18 e piso 0,30 → 2e + p = 0,66,
fora de 0,63–0,65; espelho 0,18 e piso 0,30 dentro das faixas da NBR 9050 (0,16–0,18 e 0,28–0,32): um aviso só, com o
Blondel. Com espelho 0,17 e piso 0,30: 2e + p = 0,64, sem aviso.
"""
import pytest

from estructo import avisos as av
from estructo.modelo import Obra, Projeto
from estructo.modelo import elementos as el

from test_escada_k10 import _caso as caso_escada


def _a(cod, grav, origem="vigas", el_id="V1"):
    return av.Aviso(cod, grav, f"mensagem {cod}", el_id, origem)


def test_formato_e_validacao():
    a = av.Aviso("VIG-01", av.ERRO, "V1 não dimensionada", "V1", av.VIGAS, "TER", (1.0, 2.0))
    assert a.chave == "vigas:VIG-01:V1:TER"
    assert av.Aviso.de_dicionario(a.para_dicionario()) == a
    with pytest.raises(ValueError):
        av.Aviso("X", "grave", "m", None, "vigas")               # gravidade fora da lista
    with pytest.raises(ValueError):
        av.Aviso("", av.AVISO, "m", None, "vigas")
    with pytest.raises(ValueError):
        av.Aviso.de_dicionario({**a.para_dicionario(), "extra": 1})


def test_central_por_origem_troca_e_ordena():
    c = av.Central()
    c.registrar("vigas", [_a("VIG-02", av.AVISO), _a("VIG-01", av.ERRO)])
    c.registrar("pilares", [_a("PIL-01", av.ERRO, "pilares", "P1")])
    assert [x.codigo for x in c.avisos()] == ["PIL-01", "VIG-01", "VIG-02"]       # gravidade, origem, código
    assert c.contagem() == {av.ERRO_GRAVE: 0, av.ERRO: 2, av.AVISO: 1}
    c.registrar("vigas", [_a("VIG-03", av.AVISO)])                               # reprocessou: troca, não acumula
    assert [x.codigo for x in c.avisos(origem="vigas")] == ["VIG-03"]
    assert [x.codigo for x in c.avisos(elemento_id="P1")] == ["PIL-01"]
    c.registrar("vigas", [])
    assert c.avisos(origem="vigas") == []
    with pytest.raises(ValueError):
        c.registrar("vigas", [_a("PIL-09", av.AVISO, "pilares")])
    assert av.Central.de_dicionario(c.para_dicionario()).avisos() == c.avisos()
    assert not c.bloqueia_processamento()
    c.registrar("consistência", [_a("C-04", av.ERRO_GRAVE, "consistência")])
    assert c.bloqueia_processamento()


def test_consistencia_vira_erro_grave():
    proj, ed, e = caso_escada(tipo="Espinha de peixe")          # espinha sem apoios: C-09
    avs = av.avisos_de_consistencia(ed)
    c09 = [a for a in avs if a.codigo == "C-09"]
    assert c09 and c09[0].gravidade == av.ERRO_GRAVE and c09[0].elemento_id == "E1" and c09[0].pavimento_id == "TER"
    assert av.bloqueia_processamento(avs)


def test_aviso_de_conforto_das_escadas():
    proj, ed, e = caso_escada()
    e.espelho, e.piso, e.desnivel_inicio, e.desnivel_fim = 0.18, 0.30, 0.18 * 16, 0.0
    e.pontos = [(0.0, 0.0), (4.5, 0.0)]
    (a,) = av.avisos_das_escadas(proj, ed)
    assert (a.codigo, a.gravidade, a.elemento_id, a.origem) == ("ESC-01", av.AVISO, "E1", av.ESCADAS)
    assert "2e + p = 66,0 cm" in a.mensagem and "espelho" not in a.mensagem.split(":")[1]
    e.espelho, e.desnivel_inicio = 0.17, 0.17 * 16
    assert av.avisos_das_escadas(proj, ed) == []
