"""Fase com apoios e nível d'água no lado contido: os dois cenários de água do lado escavado valem para tudo.

ORÁCULO: a cortina tem de resistir em qualquer um dos cenários (água no fundo da escavação × lado escavado seco). Cada cenário
é rodado sozinho; o resultado da fase é, item a item, o pior dos dois. Um cenário sem equilíbrio reprova a fase. A cortina é a
do caso MOOV (H = 6 m, lajes a 0 e 3 m, com ou sem a do piso), com água no lado contido e o pé dado.
"""
import pytest

import test_cortina_motor_apoios as T
from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import apoios as AP
from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
from estructo.fundacoes.cortinas.motor.cortina import verificacao as VC


def _segmento(phi, piso, z_agua, z_pe):
    s = T._seg_moov(15., piso)
    s['soil']['layers'][1]['phi'] = phi
    s['soil']['gamma_sat'] = 21.
    for camada in s['soil']['layers']:
        camada['gamma_sat'] = camada['gamma'] + 1.
    s['cortina']['na_contido'] = s['base_level'] + 6. - z_agua
    seg = P.validate(T._unico(s))['segments'][0]
    return VC.segmento_fase(seg, P.fases_trecho(seg)[-1], z_pe=z_pe)


def _so(monkeypatch, seg, z_pe, cenario):
    with monkeypatch.context() as m:
        m.setattr(PR, 'caso_duplo_trecho', lambda _s: dict(duplo=True, cenarios=(cenario,)))
        return AP.analise_fase(seg, .8, z_pe)


def test_envoltoria_dos_dois_cenarios(monkeypatch):
    seg = _segmento(28., True, 3., 9.)
    r = AP.analise_fase(seg, .8, 9.)
    f, s = (_so(monkeypatch, seg, 9., c) for c in ('fundo', 'seco'))
    # o momento é do lado seco, mas o passivo que falta é o da água no fundo
    assert s['Mk'] > f['Mk'] and f['passivo']['FS'] < 1.5 < s['passivo']['FS']
    assert r['passivo']['FS'] == pytest.approx(f['passivo']['FS']) and r['passivo']['estado'] == EST.NAO_ATENDE
    assert r['Mk'] == pytest.approx(s['Mk']) and r['Vk'] == pytest.approx(max(f['Vk'], s['Vk']))
    for x, a, b in zip(r['reacoes'], f['reacoes'], s['reacoes']):
        assert x['Rk'] == pytest.approx(max(a['Rk'], b['Rk']))
    # a laje do meio é a que recebe mais no cenário que não governa o momento
    assert f['reacoes'][1]['Rk'] > s['reacoes'][1]['Rk']
    assert r['deslocamento']['delta'] == pytest.approx(max(f['deslocamento']['delta'], s['deslocamento']['delta']))
    assert r['servico']['Mk'] == pytest.approx(max(f['servico']['Mk'], s['servico']['Mk']))


def test_cenario_sem_equilibrio_reprova(monkeypatch):
    seg = _segmento(32., False, 1., 9.)
    assert not _so(monkeypatch, seg, 9., 'fundo')['elu']['convergiu'] and _so(monkeypatch, seg, 9., 'seco')['elu']['convergiu']
    r = AP.analise_fase(seg, .8, 9.)
    assert r['cenario'] == 'fundo' and r['Mk'] is None and r['passivo']['estado'] == EST.NAO_ATENDE
    assert any('sem equilíbrio no cenário' in h for h in r['hipoteses'])
