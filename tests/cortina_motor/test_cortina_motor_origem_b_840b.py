"""Item 8.40b (auditoria de 2026-11; D-158, revisa a D-146): origem B de Mk/Vk, por decisão do engenheiro em 2026-11-01.

O pé fixo cresce sem limite com a ficha imposta longa (D-90 hip. 5): areia φ' 30°, H 4, q 10, Mk 179,8 → 184,7 /
199,8 / 219,1 kN·m/m com a ficha 1,5× / 2× / 2,5×. Regra em vigor:
    Mk e Vk = equilíbrio-limite com Fp = 1 dos métodos calculados (casos (b1)), em qualquer ficha; o pé fixo e a viga
    sobre molas (cargas características, ficha adotada) só informam, com aviso se o M da viga passar 5 %.
Opção C: Md e Vd = os casos 'fatorado_limite_*', sem o pé fixo.

ORÁCULOS, de fora do programa:
- Mk = 179,80 e Vk = 169,01 no caso C2 da auditoria (`tests/test_oraculo_cortina.py`, solver próprio);
- Md(C) = 477,17 kN·m/m e Md(B) = 393,75 kN·m/m em areia φ' 30°, H 5, à mão, no cabeçalho de
  `tests/test_cortina_origem_mk_p4.py`;
- T1 da especificação (MELHORIAS_CORTINAS P4): Mk(B) = 468,9 kN·m e Md(B) = 656 kN·m, na ficha calculada.
"""
import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import deslocamento as DS
from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
from estructo.fundacoes.cortinas.motor.cortina import processo as PRC
from estructo.fundacoes.cortinas.motor.cortina import verificacao as V
from test_cortina_motor_oraculo import CASOS, Perfil, _app, mk

C1, C2 = CASOS['C1'][0], CASOS['C2'][0]
AREIA = dict(thickness=5., gamma=18., gamma_sat=None, phi=30., c=0.)
ARQ_T1 = Path(__file__).parent / 'dados' / 't1_melhorias_cortina.json'


def _caso(d, fator=None, **crit):
    s = _app(d, **crit)
    if fator:
        s['cortina'].update(ficha_modo='imposta', ficha=FI.ficha_trecho(s).D_adotada * fator)
    fi = FI.ficha_trecho(s)
    return s, fi, ES.esforcos_trecho(s, ficha=fi), fi.largura['espacamento_armadas']


@pytest.mark.parametrize('fator', [None, 1.5, 2., 2.5, 6.])
def test_mk_e_vk_do_equilibrio_limite_em_qualquer_ficha(fator):
    """O oráculo C2 vale na ficha calculada e na imposta longa, sem cair na opção A em estaca muito longa."""
    _, _, e, esp = _caso(C2, fator)
    assert e.origem == 'B' and not e.opcoes['B']['fallback']
    assert e.Mk / esp == pytest.approx(179.80, rel=.005)
    assert e.Vk / esp == pytest.approx(169.01, rel=.005)
    assert e.caso_M == 'pleno' and e.caso_V == 'pleno'
    assert e.Md == pytest.approx(1.4 * e.Mk, rel=1e-12) and e.Vd == pytest.approx(1.4 * e.Vk, rel=1e-12)


@pytest.mark.parametrize('fator', [1.5, 2., 2.5])
def test_pe_fixo_e_viga_ficam_calculados_e_nao_governam(fator):
    _, _, e, _ = _caso(C2, fator)
    assert e.caso('pleno_pe_fixo').Mk > e.Mk
    assert e.caso('viga_molas') is not None
    assert 'viga_molas' in ES.INFORMATIVOS


def test_t1_fica_no_oraculo_da_especificacao():
    raw = json.loads(ARQ_T1.read_text(encoding='utf-8'))
    raw['segments'][0]['criteria']['cortina']['z_fenda_max'] = 'ate_zc'
    b = V.calcular_base(P.validate(copy.deepcopy(raw)), 0)
    e = b['esforcos']
    assert e.Mk == pytest.approx(468.9, rel=.02) and e.Md == pytest.approx(656., rel=.02)
    # a viga passa de 5 % no T1: aviso na tela e na Memória, com o caso das molas por correlação (D-157)
    assert e.caso('viga_molas').Mk > 1.05 * e.Mk
    assert 'viga sobre molas dá M' in e.aviso_viga and 'molas por correlação (D-157)' in e.aviso_viga
    assert e.aviso_viga in V._dimensionar(b)['avisos']


def test_aviso_so_acima_de_5_por_cento():
    _, _, e, _ = _caso(C2)
    assert e.caso('viga_molas').Mk <= 1.05 * e.Mk and e.aviso_viga is None


def test_aviso_diz_a_porcentagem_da_viga():
    # C1 com a ficha 2×: viga com passivo longe do patamar; o texto traz a razão calculada
    _, _, e, _ = _caso(C1, 2.)
    r = e.caso('viga_molas').Mk / e.Mk
    assert r > 1.05 and f'{100 * (r - 1):.0f} %' in e.aviso_viga


def test_aviso_com_molas_informadas_nao_cita_correlacao():
    s = _app(C1)
    s['soil']['nh'] = 2200.
    s['cortina'].update(ficha_modo='imposta', ficha=FI.ficha_trecho(s).D_adotada * 2.)
    e = ES.esforcos_trecho(s)
    assert e.aviso_viga and 'molas informadas' in e.aviso_viga and 'D-157' not in e.aviso_viga


def test_opcoes_a_e_c_nao_avisam():
    s, fi, _, _ = _caso(C1, 2.)
    for op in 'AC':
        assert ES.esforcos_trecho(s, ficha=fi, origem=op).aviso_viga is None


def test_caso_da_viga_e_a_propria_viga_de_winkler():
    """Cargas CARACTERÍSTICAS (q inteiro) e a ficha adotada, por estaca, na unidade da ficha."""
    s, fi, e, _ = _caso(C2, 2.)
    rig = DS.rigidez_estaca(s['cortina']['D'], PRC.parametros_estruturais(s)['fck_calc'],
                            s['criteria']['cortina']['EI_fator'])
    m = DS.carga_e_molas(s, fi.largura, fi.z_pe)
    r = DS.viga_winkler(fi.z_pe, rig['EI'], m['carga'], m['molas'], r_lim_pos=m['lim_pos'], r_lim_neg=m['lim_neg'])
    assert r['convergiu']
    c = e.caso('viga_molas')
    assert c.Mk == pytest.approx(max(abs(x) for x in r['M']), rel=1e-12)
    assert c.Vk == pytest.approx(max(abs(x) for x in r['V']), rel=1e-12)
    assert c.Fp == 1. and c.z_pe == pytest.approx(fi.z_pe)
    assert c.z[0] == 0. and c.z[-1] == pytest.approx(fi.z_pe)
    assert max(b - a for a, b in zip(c.z, c.z[1:])) <= ES.PASSO + 1e-9
    assert max(abs(x) for x in c.M) == pytest.approx(c.Mk, rel=1e-12)    # o pico entra nas listas


def test_ficha_imposta_curta_continua_na_opcao_a():
    """Pé adotado acima do pé do equilíbrio com Fp = 1: fallback conservador (D-146, mantido), sem aviso."""
    s, fi, _, _ = _caso(C2, .5)
    a = ES.esforcos_trecho(s, ficha=fi, origem='A')
    for op in 'BC':
        o = ES.esforcos_trecho(s, ficha=fi, origem=op)
        assert o.opcoes[op]['fallback'] and o.aviso_viga is None
        assert o.Md == pytest.approx(a.Md, rel=1e-12) and o.Vd == pytest.approx(a.Vd, rel=1e-12)


def test_b_sem_o_trecho_a_mao():
    """`esforcos` direto, sem a viga: B = b1; 393,75 kN·m/m à mão, mesmo com a ficha imposta longa."""
    pc = PR.pressoes(5., [AREIA], z_max=40.)
    f = FI.ficha_completa(pc, seguranca='Fp', Fp=1.5, ficha_imposta=20.)
    e = ES.esforcos(f, gamma_f=1.4, pc=pc, origem='B')
    assert not e.opcoes['B']['fallback'] and e.caso_M == 'pleno'
    assert e.Md == pytest.approx(393.75, rel=1e-3)


@pytest.mark.parametrize('crit', [dict(Fp=1.3), dict(Fp=1.2), dict(seguranca='gamma_ficha', gamma_ficha=1.2)])
def test_opcao_c_com_ficha_calculada_nao_cai_na_a(crit):
    """Fp < γf: o pé fatorado passa do adotado. Sem queda na A: Md = γf·Mk(passivo /γf), a equivalência do cabeçalho de
    `test_cortina_origem_mk_p4`, com Mk do oráculo próprio; independe do Fp da ficha."""
    s = _app(C2, **crit)
    e = ES.esforcos_trecho(s, origem='C')
    assert not e.opcoes['C']['fallback'] and e.caso_M == 'fatorado_limite_completo'
    assert e.Md / e.espacamento_armadas == pytest.approx(1.4 * mk(Perfil(**C2), 1.4), rel=.005)
    assert any('ficha adotada mais curta que a do equilíbrio com as ações × γf' in h for h in e.hipoteses)


def _hip_c(e):
    return next(h for h in e.hipoteses if h.startswith('Opção C: ficha adotada mais curta'))


def test_hipotese_da_c_diz_onde_fica_o_vmax():
    e = ES.esforcos_trecho(_app(CASOS['C7'][0], Fp=1.1), origem='C')
    assert e.z_Vmax > e.z_pe and 'Vd de seção abaixo do pé adotado' in _hip_c(e)
    e = ES.esforcos_trecho(_app(C2, Fp=1.3), origem='C')
    assert e.z_Vmax < e.z_pe and e.z_Mmax < e.z_pe and 'Mmáx e Vmáx ficam dentro dela' in _hip_c(e)


def test_hipotese_da_c_com_ficha_imposta_nao_culpa_o_fp():
    s = _app(C2)                                # Fp 1,5 > γf; ficha imposta 2 cm além do pé do equilíbrio com Fp = 1
    D1 = FI.ficha_trecho(s).D_sem_fator
    s['cortina'].update(ficha_modo='imposta', ficha=D1 + .02)
    h = _hip_c(ES.esforcos_trecho(s, origem='C'))
    assert 'ficha adotada mais curta' in h and 'Fp' not in h


@pytest.mark.parametrize('crit', [dict(seguranca='gamma_ficha'), dict(metodo_ficha='maior'), dict(metodo_ficha='blum')])
def test_b_nos_outros_modos_de_ficha(crit):
    s = _app(C2)
    s['criteria']['cortina'].update(crit)
    e = ES.esforcos_trecho(s, origem='B')
    assert not e.opcoes['B']['fallback']
    assert e.Mk / e.espacamento_armadas == pytest.approx(179.80, rel=.005)


@pytest.mark.parametrize('tipo, D, esp', [('ESPACADA', .60, 1.0), ('SECANTE', .60, .50)])
def test_b_nos_outros_tipos_nao_cresce_com_a_ficha(tipo, D, esp):
    s = _app(C2)
    s['cortina'].update(tipo=tipo, D=D, s=esp)
    if tipo == 'SECANTE':
        s['cortina']['D_primaria'] = D
    base = ES.esforcos_trecho(s)
    assert not base.opcoes['B']['fallback']
    s['cortina'].update(ficha_modo='imposta', ficha=12.)
    longa = ES.esforcos_trecho(s)
    assert not longa.opcoes['B']['fallback']
    assert longa.Mk == pytest.approx(base.Mk, rel=1e-9) and longa.Vk == pytest.approx(base.Vk, rel=1e-9)


def test_opcao_a_nao_muda():
    _, _, e, _ = _caso(C2, 2.)
    a = e.opcoes['A']
    assert a['caso_M'] == 'projeto' and a['Mk'] == pytest.approx(e.caso('projeto').Mk, rel=1e-12)


@pytest.mark.parametrize('imp', [None, 20.])
def test_opcao_c_sem_o_pe_fixo(imp):
    """Md(C) à mão = 477,17 kN·m/m na ficha calculada; com a ficha imposta longa não cresce."""
    pc = PR.pressoes(5., [AREIA], z_max=80.)
    f = FI.ficha_completa(pc, seguranca='Fp', Fp=1.5, ficha_imposta=imp)
    e = ES.esforcos(f, gamma_f=1.4, pc=pc, origem='C')
    assert e.Md == pytest.approx(477.17, rel=1e-3)
    assert e.caso_M == 'fatorado_limite_completo' and e.caso_V == 'fatorado_limite_completo'
    assert e.Mk == pytest.approx(e.Md / 1.4, rel=1e-12)


def test_caso_duplo_da_agua_tem_a_viga_nos_dois_cenarios():
    s = _app(dict(H=4., camadas=CASOS['C7'][0]['camadas'], q=10., zw_c=2., zw_e=None))
    nomes = [c.nome for c in ES.esforcos_trecho(s).casos]
    assert 'viga_molas' in nomes and 'viga_molas_agua' in nomes


@pytest.mark.parametrize('primeiro', ['esforcos', 'deslocamento'])
def test_sem_import_circular(primeiro):
    """esforcos ↔ deslocamento: os dois primeiros imports têm de funcionar num processo novo."""
    cod = (f'from estructo.fundacoes.cortinas.motor.cortina import {primeiro}; from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES, deslocamento as DS; '
           'assert ES.esforcos_trecho and DS.deslocamento_trecho')
    subprocess.run([sys.executable, '-c', cod], check=True, cwd=Path(__file__).resolve().parents[2])


def test_textos_da_memoria():
    from estructo.fundacoes.cortinas.motor import memoria_cortina as MC
    assert 'pé fixo' not in ES.NOMES_ORIGEM['B'] and 'pé fixo' not in MC._ROTULO_ORIGEM['B']
    for op in ('B', 'C'):
        assert 'pé fixo' not in MC._FORMULA_ORIGEM[op][0]
    assert 'pé fixo' not in MC.HIPOTESES_CORTINA[146]


def test_memoria_mostra_o_aviso():
    from estructo.fundacoes.cortinas.motor import memoria_cortina as MC
    raw = json.loads(ARQ_T1.read_text(encoding='utf-8'))
    raw['segments'][0]['criteria']['cortina']['z_fenda_max'] = 'ate_zc'
    r = V.analisar_cortina(P.validate(raw), 0)
    assert 'viga sobre molas dá M' in json.dumps(MC._esforcos(r), ensure_ascii=False)
