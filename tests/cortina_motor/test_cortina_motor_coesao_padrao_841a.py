"""Item 8.41a (decisão do engenheiro em 01/11/2026; D-163, revê a D-28 na cortina): c' no empuxo ativo como padrão novo, com a MEFP
de 5 kPa/m e água na fenda até o fundo de cálculo. Arquivo com o valor gravado o mantém.

ORÁCULO: solver próprio (`PerfilCoesivo`, sem importar o programa), sobre `tests/test_oraculo_cortina.py`, com a envoltória
σa + u_f = máx[máx(Ka·(q + σ'v) − 2c'·√Ka; 0) + u_f; 5·z] (CIRIA C580; Das, cap. 7) e u_f = γw·z até mín(z_c; H).
Caso c-φ em duas camadas: H 4,06, q 20, 0 a 2,45 m γ 17,7 φ' 18° c' 35; abaixo γ 18,7 φ' 24° c' 30; δ = 0 (Rankine), justaposta
D = s = 0,40, Fp 1,5. A conta à mão de um ponto: em z = 3, σv = 20 + 43,365 + 10,285 = 73,65; Ka(24°) = 0,42173; 2c'√Ka = 38,97;
σa,ef = 31,06 − 38,97 < 0 → 0; u_f = 30; 5·z = 15 → 30 kPa.
"""
import copy
import math

import pytest
from scipy.optimize import brentq

from estructo.fundacoes.cortinas.motor import memoria as M
from estructo.fundacoes.cortinas.motor import memoria_cortina as MC
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
from test_cortina_motor_oraculo import FP, GAMMA_W, MEFP, Perfil, _app, _uma, completo, ka_rankine, kp_rankine, mk, vk

CASO = dict(H=4.06, camadas=[(2.45, 17.7, None, 18., 35.), _uma(18.7, 24., 30.)], q=20.)


class PerfilCoesivo(Perfil):
    """c' no ativo dos dois lados, MEFP e água na fenda até mín(z_c; H), passivo de Rankine (δ = 0)."""

    def __init__(self, **d):
        super().__init__(das=True, **d)         # das: Kp de Rankine e c' no ativo; a envoltória é a daqui
        self.das = False
        H = d['H']
        ef = self._ef
        self.z_c = H if ef(H) <= 0 else brentq(ef, 1e-6, H) if ef(1e-6) <= 0 else 0.
        self.pontos = sorted({*self.pontos, *([self.z_c] if self.z_c > 0 else [])})

    def _ef(self, z):
        k = self.camadas[self._i(z)]
        return ka_rankine(k[3]) * (self.sv(z, 0., None) + self.q) - 2 * k[4] * math.sqrt(ka_rankine(k[3]))

    def sa_contido(self, z):
        u = GAMMA_W * z if z < self.z_c else 0.
        return max(max(self._ef(z), 0.) + u, MEFP * z)

    def sa_escavado(self, z):
        k = self.camadas[self._i(z)]
        s = ka_rankine(k[3]) * self.sv(z, self.H, None) - 2 * k[4] * math.sqrt(ka_rankine(k[3]))
        return max(max(s, 0.), MEFP * (z - self.H))


def test_kp_do_oraculo_e_rankine_e_ponto_a_mao():
    pf = PerfilCoesivo(**CASO)
    assert pf.Kp == [pytest.approx(kp_rankine(18.)), pytest.approx(kp_rankine(24.))]
    assert pf.sa_contido(3.) == pytest.approx(30., rel=1e-9)
    assert 3.9 < pf.z_c < 4.06


def _seg(caso=CASO, **crit):
    # o oráculo é o da água em toda a zona de tração; desde o 8.41d, é a opção 'todas', e o padrão tem oráculo em test_cortina_agua_fenda_841d.py
    return _app(caso, delta=0., **{'coesao_ativo': True, 'agua_fenda_camadas': 'todas', **crit})


def test_padrao_novo_e_coesao_com_mefp():
    cc = P.new_criteria_cortina()
    assert cc['coesao_ativo'] is True and cc['mefp'] == 'se_coesivo' and cc['z_fenda_max'] == 'ate_H'


def test_caso_c_phi_confere_o_oraculo():
    s = _seg()
    assert s['criteria']['cortina']['coesao_ativo'] is True
    fi = FI.ficha_trecho(s)
    e = ES.esforcos_trecho(s, ficha=fi)
    esp = fi.largura['espacamento_armadas']
    pf = PerfilCoesivo(**CASO)
    assert fi.D_adotada == pytest.approx(completo(pf, FP)['zp'] - CASO['H'], rel=.005)
    assert e.Mk / esp == pytest.approx(mk(pf, 1.), rel=.005)
    assert e.Vk / esp == pytest.approx(vk(pf, 1.), rel=.005)


def test_pressoes_do_programa_conferem_o_oraculo():
    s = _seg()
    pc = PR.pressoes_trecho(s, z_max=20.)
    pf = PerfilCoesivo(**CASO)
    for z in (1., 2., 3., 4.5, 6., 8.):
        assert pc.ativo.valor(z) + pc.u_contido.valor(z) == pytest.approx(pf.sa_contido(z), rel=1e-6)
    assert pc.ativo_escavado.valor(6.) == pytest.approx(pf.sa_escavado(6.), rel=1e-6)


def test_ficha_menor_que_sem_coesao():
    com, sem = FI.ficha_trecho(_seg()), FI.ficha_trecho(_seg(coesao_ativo=False))
    assert com.D_adotada < sem.D_adotada


def test_com_cprime_alto_a_agua_na_fenda_pode_aumentar_a_ficha():
    """Fenda até H: acima do fundo, 10·z no lugar de Ka·γ·z ≈ 6·z (H 4, φ' 30°, c' 25, γ 18). O padrão novo nem sempre alivia."""
    caso = dict(H=4., camadas=[_uma(18., 30., 25.)], q=0.)
    pf = PerfilCoesivo(**caso)
    assert pf.z_c == 4. and pf.sa_contido(4. - 1e-9) == pytest.approx(40., rel=1e-6)
    com = FI.ficha_trecho(_seg(caso))
    assert com.D_adotada == pytest.approx(completo(pf, FP)['zp'] - 4., rel=.005)
    assert com.D_adotada > FI.ficha_trecho(_seg(caso, coesao_ativo=False)).D_adotada


def test_arquivo_com_valor_gravado_mantem_e_sem_a_chave_recebe_o_padrao():
    p = P.example()
    cc = p['segments'][0]['criteria']['cortina']
    cc['coesao_ativo'] = False
    assert P.validate(copy.deepcopy(p))['segments'][0]['criteria']['cortina']['coesao_ativo'] is False
    del cc['coesao_ativo']
    assert P.validate(p)['segments'][0]['criteria']['cortina']['coesao_ativo'] is True


def _texto_memoria(s):
    p = P.example()
    p['segments'][0] = s
    return str(MC.memoria_trecho_cortina(P.validate(p), 0))


def _sem_marca_em_perfil(tx):
    i = tx.index('perfil de camadas com a última camada prolongada')
    return M.PREFIXO_HIPOTESE not in tx[max(i - 60, 0):i]


def test_memoria_nao_afirma_coesao_em_solo_sem_coesao():
    caso = dict(H=3., camadas=[_uma(18., 30., 0.)], q=0.)
    tx = _texto_memoria(_seg(caso))
    assert "nenhuma camada com c' > 0: sem coesão no empuxo ativo" in tx and "Rankine; nenhuma camada com c' > 0" in tx
    assert "c' característico" not in tx and "c' considerado" not in tx and 'Fendas de tração e pressão mínima' not in tx
    assert "sem efeito neste trecho (nenhuma camada com c' > 0, sem zona de tração)" in tx
    assert _sem_marca_em_perfil(tx)
    com, sem = FI.ficha_trecho(_seg(caso)), FI.ficha_trecho(_seg(caso, coesao_ativo=False))
    assert com.D_adotada == pytest.approx(sem.D_adotada, rel=1e-9)


def test_coulomb_usa_a_chave_de_coesao():
    # item 8.46d: com Coulomb, c' entra no ativo, como no Rankine, e a chave desliga
    def s(**c):
        seg = copy.deepcopy(_seg(**c))
        seg['criteria']['method'] = 'Coulomb'
        return seg
    a, b = PR.pressoes_trecho(s(), z_max=20.), PR.pressoes_trecho(s(coesao_ativo=False), z_max=20.)
    assert a.ativo.resultante(0., 8.) < b.ativo.resultante(0., 8.)
    assert not any("Coulomb: c' desprezado" in h for h in a.hipoteses)
    tx = _texto_memoria(s())
    assert "c' considerado no empuxo ativo" in tx and 'sen(φ' in tx and _sem_marca_em_perfil(tx)


@pytest.mark.parametrize('crit', [dict(), dict(coesao_ativo=False)])
def test_fp_na_coesao_do_passivo_segue_dito_a_favor_da_seguranca(crit):
    tx = _texto_memoria(_seg(**crit))
    assert 'Fp aplicado também à coesão do passivo (a favor da segurança)' in tx and _sem_marca_em_perfil(tx)


def test_memoria_diz_a_hipotese():
    tx = _texto_memoria(_seg())
    assert "c' característico (cauteloso); MEFP 5 kPa/m e água na fenda" in tx
    assert "c' característico (cauteloso)" not in _texto_memoria(_seg(coesao_ativo=False))
