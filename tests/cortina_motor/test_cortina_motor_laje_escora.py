"""Lajes da cortina como escoras (perguntas do Eng. Rodrigo, 13/11/2026), com os padrões atuais da cortina."""
import copy

import pytest

from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import verificacao as VC
from test_cortina_motor_apoios import _seg_moov, _unico


def test_laje_instalada_depois_da_escavacao_completa_nao_recebe_carga():
    """Pergunta do Eng. Rodrigo (13/11/2026): "os momentos não deveriam levar em conta o apoio pela laje?"
    Oráculo (superposição por etapas, Ou, *Deep Excavation*, cap. 7; D-? hipótese do 8.37b): o apoio só reage ao
    deslocamento POSTERIOR à instalação. Escavação completa em balanço e lajes só na etapa final, sem nenhum
    acréscimo de carga depois -> reação das lajes = 0 e Md da final = Md do balanço. Com as lajes desde a primeira
    escavação (uma etapa só), elas trabalham e o Md cai muito."""
    ap = [dict(cota=0., tipo='laje'), dict(cota=2., tipo='laje')]
    bal = dict(nome='balanço', final=False, verificar_ELS=False, tipo_empuxo='ativo', criterio_coesao='zero',
               gamma_f=1.4, apoios=[])
    fin = dict(nome='final', final=True, criterio_coesao='zero', gamma_f=1.4, apoios=ap)

    def fases(fs):
        seg = _seg_moov(15., False)
        seg['cortina']['fases'] = copy.deepcopy(fs)
        return VC.analisar_cortina(P.validate(_unico(seg)), 0)['resumo']['fases']

    f_bal, f_fin = fases([bal, fin])
    assert f_fin['Md'] == pytest.approx(f_bal['Md'], rel=1e-3)
    assert all(abs(x['Rk']) < 1e-6 * max(1., f_bal['Md']) for x in f_fin['reacoes'])
    so_final = fases([fin])[0]
    assert so_final['Md'] < 0.3 * f_bal['Md']
    assert sum(x['Rk'] for x in so_final['reacoes']) > 0


def test_laje_sem_carga_nao_avisa_tracao():
    """O aviso "Laje em z = … tracionada (−0,0 …)" vinha de um resíduo numérico (R ~ 1e-4 kN): sem aviso."""
    ap = [dict(cota=0., tipo='laje'), dict(cota=2., tipo='laje')]
    bal = dict(nome='balanço', final=False, verificar_ELS=False, tipo_empuxo='ativo', criterio_coesao='zero',
               gamma_f=1.4, apoios=[])
    fin = dict(nome='final', final=True, criterio_coesao='zero', gamma_f=1.4, apoios=ap)
    seg = _seg_moov(15., False)
    seg['cortina']['fases'] = [bal, fin]
    r = VC.analisar_cortina(P.validate(_unico(seg)), 0)
    assert not any('tracionada' in a for a in _avisos(r))


def _avisos(x, vistos=None):
    """Todos os textos sob chaves 'avisos' do resultado (str(r) inteiro é lento demais: arrays grandes)."""
    vistos = set() if vistos is None else vistos
    if id(x) in vistos:
        return []
    vistos.add(id(x))
    out = []
    if isinstance(x, dict):
        for k, v in x.items():
            if k == 'avisos' and isinstance(v, (list, tuple)):
                out += [a for a in v if isinstance(a, str)]
            elif isinstance(v, (dict, list, tuple)):
                out += _avisos(v, vistos)
    elif isinstance(x, (list, tuple)):
        for v in x:
            if isinstance(v, (dict, list, tuple)):
                out += _avisos(v, vistos)
    return out
