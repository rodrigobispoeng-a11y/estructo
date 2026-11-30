"""Item 8.40b2 (auditoria de 2026-11; D-160, revisa a D-152): M de serviço do ELS-W pelo equilíbrio-limite com Fp = 1 nas
cargas da combinação frequente, em qualquer ficha; pé fixo e viga sobre molas só informativos.

ORÁCULO: `Perfil`/`mk` de `tests/test_oraculo_cortina.py`, solver próprio, com q·ψ1 = 7 kPa; por estaca, × s = 0,40.
Com a ficha imposta 4×, o pé fixo dava M_ser 105,4 contra Mk 71,9 kN·m por estaca (C2): refeito aqui em `_pe_fixo`, pela
mesma forma da D-90 (F e M até o pé L; h = 3·M/F; Δ' = −2F/h), com as integrais do oráculo.
"""
from scipy.optimize import brentq
import pytest

from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
from estructo.fundacoes.cortinas.motor.cortina import fissuracao_circular as F
from estructo.fundacoes.cortinas.motor.cortina import verificacao as V
from test_cortina_motor_oraculo import CASOS, Perfil, _app, kp_rankine, mk

C2 = CASOS['C2'][0]
S = .40


def _caso(fator=None):
    s = _app(C2)
    if fator:
        s['cortina'].update(ficha_modo='imposta', ficha=FI.ficha_trecho(s).D_adotada * fator)
    return s, F.momento_servico_trecho(s), ES.esforcos_trecho(s)


@pytest.mark.parametrize('fator', [None, 1.5, 2., 4.])
def test_m_ser_e_o_limite_da_frequente_em_qualquer_ficha(fator):
    _, sv, _ = _caso(fator)
    assert sv['origem'] == F.ORIGEM_LIMITE
    assert sv['M_ser'] == pytest.approx(mk(Perfil(**dict(C2, q=7.)), 1.) * S, rel=.005)


@pytest.mark.parametrize('fator', [None, 2., 4.])
def test_m_ser_nao_passa_do_mk(fator):
    _, sv, e = _caso(fator)
    assert sv['M_ser'] <= e.Mk


def _pe_fixo(pf, L):
    """Momento máximo do pé fixo em L (D-90 (b2)), por metro, com o solver do oráculo."""
    sup = lambda z: pf.p_sup(z, 1.)
    F, I = pf.integrais(sup, 0., L)
    Mp = L * F - I
    h = 3 * Mp / F
    d = -2 * F / h
    zt = L - h

    def v(z):
        return pf.integrais(sup, 0., z)[0] + (d * (z - zt) ** 2 / (2 * h) if z > zt else 0.)
    z = None
    # primeira raiz + → − abaixo do fundo: a transição está acima do cortante nulo da ficha 4×
    zs = [pf.H + (L - pf.H) * i / 400 for i in range(401)]
    for a, b in zip(zs, zs[1:]):
        if v(a) > 0 >= v(b):
            z = brentq(v, a, b)
            break
    F2, I2 = pf.integrais(sup, 0., z)
    return z * F2 - I2 + (d * (z - zt) ** 3 / (6 * h) if z > zt else 0.)


def test_ficha_4x_pe_fixo_so_informa():
    s, sv, e = _caso(4.)
    L = FI.ficha_trecho(s).z_pe
    assert sv['M_pe_fixo'] == pytest.approx(_pe_fixo(Perfil(**dict(C2, q=7.)), L) * S, rel=.005)
    assert sv['M_pe_fixo'] > e.Mk > sv['M_ser']
    assert sv['M_viga'] is not None
    tx = F.texto_servico(sv)
    assert 'o pé adotado fixo daria' in tx and 'a viga sobre molas daria' in tx and 'não usado' in tx


def test_viga_informativa_usa_o_pe_do_projeto():
    s = _app(C2)
    sv = F.momento_servico_trecho(s)                             # q > 0: a ficha de serviço é outra
    fi = FI.ficha_trecho(s)
    seg_s, _, _ = F._segmento_frequente(s)
    fs = FI.ficha_trecho(seg_s)
    assert abs(fs.z_pe - fi.z_pe) > 1e-3
    assert sv['M_viga'] == pytest.approx(ES.caso_viga(seg_s, fs, fi.z_pe).Mk, rel=1e-12)


def test_verificacao_usa_o_mesmo_m_ser():
    s = _app(C2)
    s['cortina'].update(ficha_modo='imposta', ficha=FI.ficha_trecho(s).D_adotada * 4., provisoria=False)
    p = P.example()
    p['segments'][0] = s
    p = P.validate(p)
    ck = next(c for c in V.analisar_cortina(p, 0)['estrutura']['checks'] if c['verificacao'] == F.VERIFICACAO)
    assert ck['M_ser'] == pytest.approx(mk(Perfil(**dict(C2, q=7.)), 1.) * S, rel=.005)


def test_memoria_nao_diz_conservadora():
    from estructo.fundacoes.cortinas.motor import memoria_cortina as MC
    s = _app(C2)
    s['cortina']['provisoria'] = False
    frases = MC.hipoteses_obra({152}, s)
    fr = next(x for x in frases if 'momento de serviço do equilíbrio-limite' in x)
    assert 'decisão do engenheiro' in fr and 'conservadora' not in fr


def test_modo_gamma_da_ficha_tem_m_ser():
    """γ da ficha: o único caso com Fp = 1 é o 'projeto'; sem ele o M_ser ficaria "Não verificado"."""
    s = _app(C2, seguranca='gamma_ficha')
    sv = F.momento_servico_trecho(s)
    assert sv['M_ser'] == pytest.approx(mk(Perfil(**dict(C2, q=7.)), 1.) * S, rel=.005)


def test_regra_maior_tem_m_ser():
    s = _app(C2)
    s['criteria']['cortina']['metodo_ficha'] = 'maior'
    assert F.momento_servico_trecho(s)['M_ser'] == pytest.approx(mk(Perfil(**dict(C2, q=7.)), 1.) * S, rel=.005)


DUPLO = dict(H=4., camadas=[(float('inf'), 18., 22., 25., 0.)], q=10., zw_c=1., zw_e=None)
CRIT_DUPLO = dict(Fp=2., delta_passivo='rankine')     # aqui o cenário que governa o momento não é o que governa a ficha


def test_caso_duplo_envolve_os_dois_cenarios():
    """Oráculo: maior Mk entre água no fundo e lado escavado seco (D-108), q·ψ1 = 7 kPa, passivo de Rankine."""
    d = dict(DUPLO, q=7., zw_e=4.)
    fundo, seco = Perfil(**d), Perfil(**d)
    seco.zw_e = None
    fundo.Kp = seco.Kp = [kp_rankine(25.)]
    s = _app(DUPLO, **CRIT_DUPLO)
    sv = F.momento_servico_trecho(s)
    assert FI.ficha_trecho(s).alternativa is not None
    assert sv['M_ser'] == pytest.approx(max(mk(fundo, 1.), mk(seco, 1.)) * S, rel=.005)
    assert sv['caso'].endswith('_agua')                  # o outro cenário governa: sem a envoltória o valor cai 15 %
    assert abs(mk(fundo, 1.) - mk(seco, 1.)) > .1 * mk(fundo, 1.)


def test_viga_informativa_nos_dois_cenarios():
    s = _app(DUPLO, **CRIT_DUPLO)
    sv = F.momento_servico_trecho(s)
    seg_s, _, _ = F._segmento_frequente(s)
    fs = FI.ficha_trecho(seg_s)
    z = FI.ficha_trecho(s).z_pe
    cen = fs.agua_escavado
    outro = next(c for c in ('fundo', 'seco') if c != cen)
    a, b = ES.caso_viga(seg_s, fs, z, cen).Mk, ES.caso_viga(seg_s, fs, z, outro).Mk
    assert b > 1.1 * a
    assert sv['M_viga'] == pytest.approx(b, rel=1e-12)
