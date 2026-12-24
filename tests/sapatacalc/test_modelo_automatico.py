"""Modelo de contato automático (contact_auto): rígida → base rígida, flexível → placa."""
import pytest
from estructo.fundacoes.sapatas.sapatacalc.analysis import analyze
from estructo.fundacoes.sapatas.sapatacalc.project import example, validate
from estructo.fundacoes.sapatas.sapatacalc import structure as st


def test_flexivel_vai_para_a_placa():
    p = example(); p['contact_auto'] = True            # h = 0,60 m, balanço 1,40 m: flexível
    assert st.classificar(p)['classificacao'] == 'Flexível'
    assert st.resolver_modelo(p) == 'Sapata flexível: placa sobre molas.'
    assert p['rigid_contact'] is False


def test_rigida_vai_para_a_base_rigida():
    p = example(); p['contact_auto'] = True; p['rigid_contact'] = False
    p['footing']['h'] = 1.
    assert st.resolver_modelo(p) == 'Sapata rígida: base rígida (contato afim).'
    assert p['rigid_contact'] is True


def test_flexivel_sem_molas_fica_na_base_rigida():
    p = example(); p['contact_auto'] = True; p['settlement'] = None
    motivo = st.resolver_modelo(p)
    assert p['rigid_contact'] is True
    assert motivo.startswith('Sapata flexível, mas sem molas') and 'perfil do solo' in motivo


def test_sem_contact_auto_nada_muda():
    p = example()
    assert st.resolver_modelo(p) is None and p['rigid_contact'] is True


def test_analise_usa_o_modelo_resolvido_sem_alterar_o_projeto():
    p = example(); p['contact_auto'] = True
    a = analyze(p)
    assert a['model'].startswith('Modelo automático. Sapata flexível: placa sobre molas.')
    assert a['results'][0]['plate'] is not None and a['results'][0]['contact'] is None
    assert p['rigid_contact'] is True                  # o projeto de entrada não muda


def test_contact_auto_invalido():
    p = example(); p['contact_auto'] = 'sim'
    with pytest.raises(ValueError, match='contact_auto'):
        validate(p)


def test_lote_do_sapatacalc_e_recusado_com_mensagem():
    """A verificação em lote não veio para o Estructo: um projeto com ela é recusado com ValueError, não com
    ModuleNotFoundError; sem lote (None) o projeto vale."""
    import pytest

    from estructo.fundacoes.sapatas.sapatacalc import project
    assert project.validate_batch(None) is None
    with pytest.raises(ValueError, match="lote"):
        project.validate_batch({"pilares": []})
