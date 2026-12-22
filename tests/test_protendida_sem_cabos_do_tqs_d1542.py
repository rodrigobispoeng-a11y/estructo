"""D-1542 (OBRA-2, 10/12/2026): viga «PROTENDIDA» no TQS com o desenho de armadura do TQS e sem cabos do TQS sai
como as vigas comuns (a entrega real põe a V123 da Cobertura, marcada PROTENDIDA no LDF, na folha das vigas, sem
cabos); a marca de protendida do modelo não muda."""
from __future__ import annotations

from types import SimpleNamespace

from estructo.modelo import elementos as el
from estructo.protensao import processamento as ppr


def _viga(nome, protensao="Viga protendida", armadura=False, cabos=False):
    v = el.Viga(nome)
    v.protensao = protensao
    if armadura:
        v.armadura_tqs = {"barras": [{"pos": 1}]}
    if cabos:
        v.protensao_tqs = {"arquivo": "PRO0004E.DXF"}
    return v


def test_desenho_do_tqs_sem_cabos_e_detalhe_de_concreto_armado():
    v = _viga("V123", armadura=True)
    assert el.viga_protendida(v)                      # o modelo continua protendido (ponte sem perda)
    assert el.protendida_detalhada_como_armada(v)
    assert not el.viga_protendida_no_detalhe(v)


def test_com_cabos_do_tqs_ou_sem_desenho_continua_protendida():
    # OBRA-3: VP101/VP102 com cabos do TQS (PRO0004E) e sem desenho; VP201 sem os dois
    for v in (_viga("V901", cabos=True), _viga("V902", armadura=True, cabos=True), _viga("V903")):
        assert not el.protendida_detalhada_como_armada(v)
        assert el.viga_protendida_no_detalhe(v)


def test_viga_comum_com_desenho_do_tqs_nao_muda():
    v = _viga("V1", protensao="Não", armadura=True)
    assert not el.protendida_detalhada_como_armada(v) and not el.viga_protendida_no_detalhe(v)


def test_protendidas_do_pavimento_deixam_a_sem_cabos_de_fora():
    pav = SimpleNamespace(vigas=[_viga("V123", armadura=True), _viga("V801"), _viga("V1", protensao="Não")])
    assert [v.nome for v in ppr.protendidas_do_pavimento(pav)] == ["V801"]
