"""Combinações geradas a partir dos casos do PORLID: lista, coeficientes e aplicação."""
import pytest

from estructo.fundacoes.sapatas.sapatacalc import combinacoes as cb

META = [dict(key='PERM_ACC', title='Todas permanentes e acidentais', label='C1', kind='base'),
        dict(key='VENTO_0', title='Vento (1) 0°', label='VT 0°', kind='vento'),
        dict(key='VENTO_90', title='Vento (2) 90°', label='VT 90°', kind='vento'),
        dict(key='DESAPRUMO_0', title='Desaprumo (1) 0°', label='DP 0°', kind='desaprumo'),
        dict(key='Empuxo de terra', title='Empuxo de terra', label='Empuxo de terra', kind='outro'),
        dict(key='Sobrecarga X', title='Sobrecarga X', label='Sobrecarga X', kind='outro')]
E = 'Empuxo de terra'


def test_fatores_padrao():
    f = cb.fatores_padrao()
    assert f['gamma_c1'] == 1.4 and f['gamma_permanente'] == 1.4 and f['gamma_permanente_favoravel'] == 1.0
    assert f['gamma_vento'] == 1.4 and f['gamma_desaprumo'] == 1.4 and f['gamma_outros'] == 1.4
    assert f['gamma_empuxo'] == 1.4 and f['gamma_permanente_deslizamento'] == pytest.approx(1/1.2)
    assert f['psi0_vento'] == .6 and f['psi0_acidental'] == .8 and f['psi0_acompanhante'] == 1.  # 0.7.19: NBR 8681:2025, Tab. 6, nota d (ACO-03)
    assert 'fracao_permanente' not in f and 'gamma_c1_favoravel' not in f  # opção removida (exigir G e Q separados)
    assert f['caracteristicas'] and f['calculo'] and f['favoravel'] and f['deslizamento']
    assert f['vento_desaprumo'] and f['papeis'] == {}
    assert cb.fatores_padrao() is not f  # cópia nova a cada chamada


def test_lista_de_combinacoes_c1_agrupado_sem_separados():
    f = dict(cb.fatores_padrao(), vento_desaprumo=False)
    cs = cb.gerar(META, f)
    H = ['VENTO_0', 'VENTO_90', 'DESAPRUMO_0']
    S = 'Sobrecarga X'
    els = [[('PERM_ACC', 1.), (E, 1.)], [('PERM_ACC', 1.), (E, 1.), (S, 1.)]]
    for v in H:
        els += [[('PERM_ACC', 1.), (E, 1.), (S, 1.), (v, 1.)], [('PERM_ACC', 1.), (E, 1.), (v, 1.)]]
    psi_h = {'VENTO_0': 1.4*.6, 'VENTO_90': 1.4*.6, 'DESAPRUMO_0': 1.4*1.}
    elu = [[('PERM_ACC', 1.4), (E, 1.4), (S, 1.4)]]
    for v in H:   # ψ0 = 1,0 (ACO-03) e a mesma sem a acompanhante vertical (ACO-04)
        elu += [[('PERM_ACC', 1.4), (E, 1.4), (v, 1.4), (S, 1.4*1.)], [('PERM_ACC', 1.4), (E, 1.4), (v, 1.4)]]
    elu += [[('PERM_ACC', 1.4), (E, 1.4), (S, 1.4), (v, psi_h[v])] for v in H]
    termos = [[(k, pytest.approx(g)) for k, g in c['termos']] for c in cs]
    assert termos == els + elu
    assert [c['nature'] for c in cs] == ['Característica']*8 + ['De cálculo']*10
    assert [c['self_weight_factor'] for c in cs] == [1.]*8 + [1.4]*10
    assert {c['finalidade'] for c in cs} == {'geral'}  # C1 agrupado: sem favorável nem deslizamento
    assert cs[0]['id'] == 'ELS C1 + Empuxo de terra'
    assert cs[9]['id'] == 'ELU 1,4·C1 + 1,4·Empuxo de terra + 1,4·VT 0° + 1,4·Sobrecarga X'
    assert len({c['id'] for c in cs}) == len(cs)
    for c in cs:
        chaves = [k for k, _ in c['termos']]
        assert sum(k.startswith(('VENTO', 'DESAPRUMO')) for k in chaves) <= 1
        assert E in chaves  # empuxo permanente em todas
        assert 'NBR' in c['source'] and 'Sobrecarga X' in c['source'] and 'confira' in c['source']
        assert 'não geradas' in c['source'] and 'separados' in c['source']
    assert cb.pendencias(META, f) == [cb.PENDENCIA_SEPARADOS]


def test_fatores_editaveis_e_papeis():
    f = cb.fatores_padrao()
    f.update(gamma_vento=1.5, gamma_c1=1.35, favoravel=False, deslizamento=False, caracteristicas=False,
             papeis={E: 'ignorar', 'Sobrecarga X': 'permanente'})
    cs = cb.gerar(META, f)
    assert [c['termos'] for c in cs] == [
        [('PERM_ACC', 1.35), ('Sobrecarga X', 1.4)],
        [('PERM_ACC', 1.35), ('Sobrecarga X', 1.4), ('VENTO_0', 1.5)],
        [('PERM_ACC', 1.35), ('Sobrecarga X', 1.4), ('VENTO_90', 1.5)],
        [('PERM_ACC', 1.35), ('Sobrecarga X', 1.4), ('DESAPRUMO_0', 1.4)],
        [('PERM_ACC', 1.35), ('Sobrecarga X', 1.4), ('VENTO_0', 1.5), ('DESAPRUMO_0', 1.5)]]  # par vento + desaprumo: γ do vento
    assert cs[1]['id'] == 'ELU 1,35·C1 + 1,4·Sobrecarga X + 1,5·VT 0°'
    assert all(c['self_weight_factor'] == 1.35 for c in cs)
    assert 'excluído' in cs[0]['source'] and 'somada ao Caso 1' in cs[0]['source']
    assert len(cb.pendencias(META, f)) == 2  # favorável e deslizamento desligados: registrados
    f['papeis'] = {E: 'variavel'}
    f['caracteristicas'], f['calculo'] = True, False
    ids = [c['id'] for c in cb.gerar(META, f)]
    assert 'ELS C1 + Empuxo de terra' in ids and 'ELS C1' in ids


def test_validacao_dos_fatores():
    for mudanca in (dict(gamma_c1=-1), dict(gamma_vento='1,4'), dict(favoravel=1),
                    dict(papeis={'VENTO_0': 'acidentalx'}), dict(caracteristicas=False, calculo=False),
                    dict(papeis={'VENTO_0': 'base'}), dict(psi0_vento=1.2), dict(vento_desaprumo=None)):
        f = dict(cb.fatores_padrao(), **mudanca)
        with pytest.raises(ValueError):
            cb.gerar(META, f)
    with pytest.raises(ValueError, match='não existe'):
        cb.gerar(META, dict(cb.fatores_padrao(), papeis={'X': 'ignorar'}))
    with pytest.raises(ValueError, match='Caso 1'):
        cb.gerar(META[1:])
    # chaves antigas da opção removida: descartadas na migração (sem erro, sem efeito)
    f = dict(cb.fatores_padrao(), fracao_permanente=0.6, gamma_c1_favoravel=0.9)
    assert cb.gerar(META, f) == cb.gerar(META)
    m = cb.migrar_fatores(dict(f))
    assert 'fracao_permanente' not in m and 'gamma_c1_favoravel' not in m


def test_aplicar():
    esf = {'PERM_ACC': dict(N=100., Hx=1., Hy=2., Mx=3., My=4., Mz=5.),
           'VENTO_0': dict(N=-10., Hx=5., Hy=0., Mx=0., My=20., Mz=0.)}
    r = cb.aplicar([('PERM_ACC', 1.4), ('VENTO_0', 1.4)], esf)
    assert r == pytest.approx(dict(N=126., Hx=8.4, Hy=2.8, Mx=4.2, My=33.6, Mz=7.))
    with pytest.raises(ValueError, match='ausente'):
        cb.aplicar([('DESAPRUMO_0', 1.)], esf)
    esf['VENTO_0']['Mz'] = None
    with pytest.raises(ValueError, match='Mz'):
        cb.aplicar([('VENTO_0', 1.)], esf)
