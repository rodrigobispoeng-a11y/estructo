"""Item 8.46d (decisão do Eng. Rodrigo em 02/11/2026): c' no empuxo ativo de Coulomb, com as regras do Rankine para a fenda, a água na fenda (D-163) e a MEFP.

ORÁCULO à mão, cunha de Coulomb com coesão c no plano de ruptura, sem adesão na parede, parede vertical, terrapleno horizontal. Com o plano a θ da horizontal:
P = [W·sen(θ − φ) − c·H·cos φ/sen θ]/cos(θ − φ − δ), P_h = P·cos δ. A parcela de c é mínima em módulo quando sen θ·cos(θ − φ − δ) é máximo, ½·(1 + sen(φ + δ)):
σ_c = 2c·cos φ·cos δ/(1 + sen(φ + δ)). Com δ = 0, é 2c·√Ka de Rankine.

ORÁCULO externo, Caso GEO5-A, tabela Ta,z da etapa 1 (`docs/validacao-geo5/Caso-GEO5-A.md`), φ' 27°, δ 13,5°: reduz 10,51 kPa com c 10 e 15,77 com c 15. φ' 28°, δ 14°, c 20: 20,56.
"""
import math

import pytest

from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import secao as S
from estructo.fundacoes.cortinas.motor.cortina import fenda as FE
from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR


@pytest.mark.parametrize('phi,delta,c,red', [(27., 13.5, 10., 10.51), (27., 13.5, 15., 15.77), (28., 14., 20., 20.56)])
def test_parcela_contra_o_memorial_externo(phi, delta, c, red):
    assert PR.termo_c_ativo(phi, delta, 'Coulomb') * c == pytest.approx(red, abs=.05)


@pytest.mark.parametrize('phi', [0., 20., 30.])
def test_sem_atrito_na_parede_e_rankine(phi):
    assert PR.termo_c_ativo(phi, 0., 'Coulomb') == pytest.approx(2. * math.tan(math.radians(45. - phi / 2.)))
    assert PR.termo_c_ativo(phi, 15., 'Rankine') == pytest.approx(2. * math.tan(math.radians(45. - phi / 2.)))


def _ka_h(phi, delta):
    f, d = math.radians(phi), math.radians(delta)
    return math.cos(f) ** 2 / (1. + math.sqrt(math.sin(f + d) * math.sin(f) / math.cos(d))) ** 2


def _pressao(camadas, q=50., delta=15., metodo='Coulomb', H=4., **kw):
    return PR.pressoes(H, camadas, q=q, metodo=metodo, delta=delta, coesao_ativo=True, **kw)


def test_pressao_a_mao():
    # φ' 30°, δ 15°, c 5, γ 18, q 50: Ka·cos δ = 0,2912; σ_c = 2·5·cos 30°·cos 15°/(1 + sen 45°) = 4,902
    pc = _pressao([dict(thickness=30., gamma=18., gamma_sat=None, phi=30., c=5.)], mefp=False)
    assert _ka_h(30., 15.) == pytest.approx(.2912, abs=2e-4)
    assert pc.ativo.valor(0.) == pytest.approx(.2912 * 50. - 4.902, abs=.01)
    assert pc.ativo.valor(4.) == pytest.approx(.2912 * (50. + 72.) - 4.902, abs=.01)


def test_cunha_numerica_nao_passa_da_conta():
    # a soma da parcela do peso e da de c, cada uma na sua pior cunha, fica do lado da segurança e perto da cunha única
    phi, d, c, g, q, H = math.radians(30.), math.radians(15.), 5., 18., 50., 4.

    def P_h(t):
        W = .5 * g * H ** 2 / math.tan(t) + q * H / math.tan(t)
        return (W * math.sin(t - phi) - c * H * math.cos(phi) / math.sin(t)) / math.cos(t - phi - d) * math.cos(d)
    cunha = max(P_h(math.radians(a / 10.)) for a in range(310, 890))
    pc = _pressao([dict(thickness=30., gamma=18., gamma_sat=None, phi=30., c=5.)], mefp=False)
    conta = pc.ativo.resultante(0., H)
    assert conta >= cunha - 1e-6 and conta == pytest.approx(cunha, rel=.02)


def test_fenda_e_agua_iguais_ao_rankine_em_argila():
    # φ' = 0: Coulomb e Rankine coincidem, com a mesma zona de tração, água e MEFP (D-163)
    cam = [dict(thickness=30., gamma=18., gamma_sat=None, phi=0., c=40.)]
    kw = dict(q=0., mefp='se_coesivo', fenda_camadas='nao_drenadas', z_max=20.)
    a, b = _pressao(cam, metodo='Coulomb', **kw), _pressao(cam, metodo='Rankine', **kw)
    for z in (1., 3.9, 4.5, 5.9, 7., 12.):
        assert a.ativo.valor(z) == pytest.approx(b.ativo.valor(z)) and a.u_contido.valor(z) == pytest.approx(b.u_contido.valor(z))
    assert a.fendas == b.fendas and a.fendas


def test_mefp_vale_como_no_rankine():
    # φ' 27°, δ 13,5°, c 30, q 0: tração no topo; abaixo, 5·z até o solo passar
    pc = _pressao([dict(thickness=30., gamma=16., gamma_sat=None, phi=27., c=30.)], q=0., delta=13.5, mefp='se_coesivo', fenda_camadas='nao_drenadas')
    assert pc.ativo.valor(2.) == pytest.approx(10.) and pc.u_contido.valor(2.) == pytest.approx(0.)


def _proj(metodo='Coulomb', coes=True):
    p = P.example()
    p['alignment'] = dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.)], closed=False)
    s = p['segments'][0]
    S.trocar_tipologia(s, 'CORTINA', predimensionar_cortina=False)
    s['soil'].update(q=20., c=20., phi=27., delta=13.5)
    s['criteria']['method'] = metodo
    s['criteria']['cortina'].update(coesao_ativo=coes)
    p['segments'] = [s]
    return P.validate(p)


def test_trecho_e_criterio():
    com = PR.pressoes_trecho(_proj()['segments'][0])
    sem = PR.pressoes_trecho(_proj(coes=False)['segments'][0])
    assert com.ativo.valor(3.) < sem.ativo.valor(3.)
    assert not any("c' desprezado no empuxo ativo" in h for h in com.hipoteses)
    assert FE.coesao_no_ativo(_proj()['segments'][0])
