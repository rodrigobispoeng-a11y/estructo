"""Item 8.37f — decisões do engenheiro sobre as hipóteses da D-155 (Rodrigo, 2026-10-29):
1. mantido o desconto do concreto deslocado pelas barras comprimidas (MRd do oráculo = 267,8 kN·m);
2. ηc = (40/fck)^(1/3) também na parábola-retângulo acima de C40 (NBR 6118:2026, 8.2.10.1 / 17.2.2);
3. flexo-compressão verificada AO LONGO da estaca, em cada seção com o seu par (Md, N); governa o
   maior aproveitamento Md/MRd(N);
4. N = viga + peso próprio da estaca só até o FUNDO DA ESCAVAÇÃO (abaixo dele nada se soma — atrito
   lateral desprezado, a favor da segurança), γf = 1,0.

ORÁCULOS (à mão, sem rodar o código):
- C60, γc 1,4: ηc = (40/60)^(1/3) = 0,873580; σcd = 0,85·0,873580·60/1,4 MPa = 31,8233 MPa.
- N do T1 abaixo do fundo (H = 6,20 m, z_arr = 0,75 m, D 0,60, s = 10/14 m): estaca 25·π·0,60²/4·(6,20 −
  0,75) = 7,068583·5,45 = 38,5238 kN; viga 25·0,70·0,75·0,714286 = 9,3750 kN; N = 47,8988 kN — o mesmo
  em z = 6,20, 7,64 e 10,0 m. Acima do fundo, em z = 3,00 m: 7,068583·2,25 + 9,375 = 25,2793 kN.
- Seção governante: varredura EXAUSTIVA de todas as seções do diagrama (Md(z) = |M(z)|·Md/Mk e N(z),
  MRd(N) pela função da seção já conferida no 8.37e) — a escolha do módulo (com poda) tem de dar o mesmo
  máximo de Md/MRd(N).
"""
import json
import math
import types
from pathlib import Path

import pytest

from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import secao_circular as SC
from estructo.fundacoes.cortinas.motor.cortina import verificacao as VC

ARQ_T1 = Path(__file__).parent / 'dados' / 't1_melhorias_cortina.json'


def _t1():
    return P.validate(json.loads(ARQ_T1.read_text(encoding='utf-8')))


# ----------------------------------------------------------------------------- 1. desconto mantido
def test_desconto_do_concreto_deslocado_mantido():
    r = SC.mrd_pior(.50, 14, 20., .045, 8., 30., 500., 2.7, 1.15)
    assert r['MRd'] == pytest.approx(267.8, abs=0.1)


# ----------------------------------------------------------------------------- 2. ηc na parábola
def test_eta_c_na_parabola_acima_de_c40():
    m = SC.materiais(60., 500., 1.4, 1.15)
    assert m['diagrama'] == 'parabola_retangulo'
    assert m['eta_c'] == pytest.approx(.873580, rel=1e-6)
    assert m['sigma_cd'] == pytest.approx(31823.3, rel=1e-5)
    assert SC.materiais(40., 500., 1.4, 1.15)['eta_c'] == 1.


# ----------------------------------------------------------------------------- 4. N até o fundo
def test_n_so_ate_o_fundo_da_escavacao():
    seg = _t1()['segments'][0]
    s = 10 / 14
    for z in (6.20, 7.64, 10.0):
        nn = SC.normal_peso_proprio(seg, z, s)
        assert nn['N_estaca'] == pytest.approx(38.5238, abs=1e-3)
        assert nn['N_viga'] == pytest.approx(9.375, abs=1e-9)
        assert nn['N'] == pytest.approx(47.8988, abs=1e-3)
    assert SC.normal_peso_proprio(seg, 3.0, s)['N'] == pytest.approx(25.2793, abs=1e-3)


# ----------------------------------------------------------------------------- 3. ao longo da estaca
def _varredura(seg, esf, s, mrd):
    e = esf.estaca
    k = e['Md'] / e['Mk'] if e['Mk'] > 0 else 1.
    melhor = None
    pares = [(esf.z_Mmax, e['Md'] / k)] + list(zip(e['z'], e['M']))   # a seção do Md máximo entra sempre
    for z, M in pares:
        Md = abs(M) * k
        N = SC.normal_peso_proprio(seg, z, s)['N']
        u = Md / mrd(N)
        if melhor is None or u > melhor[0]:
            melhor = (u, z, Md, N)
    return melhor


def _mrd_fn(seg, fck, gc):
    c, m = seg['cortina'], seg['materials']
    a = c['armadura']
    return lambda N: SC.mrd_pior(c['D'], a['n'], a['diameter'], a['cobrimento'], a['espiral']['diameter'],
                                 fck, m['fyk'], gc, m['gamma_s'], N=N)['MRd']


def test_t1_secao_governante_igual_a_varredura_exaustiva():
    p = _t1()
    an = VC.analisar_cortina(p, 0)
    seg = p['segments'][0]
    fl = an['estrutura']['elementos']['estaca']['flexao']
    esf, s = an['base']['esforcos'], an['base']['s']
    par = fl['parametros']
    u, z, Md, N = _varredura(seg, esf, s, _mrd_fn(seg, par['fck_calc'], par['gamma_c_calc']))
    sec = fl['secao']
    assert sec['u'] == pytest.approx(u, rel=1e-9) and sec['z'] == pytest.approx(z, abs=1e-9)
    assert fl['Md'] == pytest.approx(Md, rel=1e-9) and fl['N'] == pytest.approx(N, rel=1e-9)
    assert fl['MRd'] == pytest.approx(Md / u, rel=1e-9)
    assert 'ao longo da estaca' in ' '.join(fl['checks'][0]['memoria'])


def test_secao_mais_rasa_com_n_menor_governa():
    """Diagrama sintético com dois picos quase iguais (como com apoios): o mais fundo tem Md 0,33 % maior,
    mas N maior; o raso, com N menor, tem MRd menor e governa se o aproveitamento for maior."""
    seg = _t1()['segments'][0]
    zs = [0., 1., 2., 3., 4., 5., 6., 7., 8., 9.]
    Ms = [0., 50., 150., 300., 150., 100., 200., 301., 150., 0.]
    est = dict(z=zs, M=Ms, Mk=301., Md=301. * 1.4)
    esf = types.SimpleNamespace(estado=SC.ATENDE, estaca=est, z_Mmax=7., espacamento_armadas=10 / 14,
                                mensagem='')
    mrd = _mrd_fn(seg, 30., 1.8)
    u, z, Md, N = _varredura(seg, esf, 10 / 14, mrd)
    g = SC.secao_governante(seg, esf, 10 / 14, mrd)
    assert g['u'] == pytest.approx(u, rel=1e-12) and g['z'] == z
    # o pico raso (z = 3) governa: MRd(N(3)) ≈ 0,9 % menor que MRd(N(7)) supera os 0,33 % de Md
    assert z == 3. and N < SC.normal_peso_proprio(seg, 7., 10 / 14)['N']


# test_hipoteses_decididas_na_duvidas ficou no MuroCalc: lê o docs/DUVIDAS.md do app (D-155), não o motor.


# ----------------------------------------------------------------------------- revisão 1: N desfavorável
def test_gamma_f_do_n_conforme_favoravel_ou_nao():
    """NBR 8681: γf = 1,0 só com o N favorável. Oráculo à mão com funções-modelo: MRd crescente em N
    (concreto abaixo do balanceado) → γf 1,0; decrescente (só aço) → γf 1,4: 100 − 1,4·10 = 86."""
    assert SC.mrd_com_n(lambda N: 100. + N, 10.) == (110., 1.0)
    assert SC.mrd_com_n(lambda N: 100. - N, 10.) == pytest.approx((86., 1.4))
    assert SC.mrd_com_n(lambda N: 100., 0.) == (100., 1.0)


def test_so_aco_compressao_reduz_o_mrd_e_governa_1_4():
    """Ramo só aço (nota c da Tab. 4 da NBR 6122; D 0,30, 10 Ø25 → ρ = 6,9 % > 6 %): sem concreto e com
    barras simétricas, a compressão reduz o MRd — então o N entra com γf 1,4. O oráculo é a TENDÊNCIA e o
    γf que governa; 85,9 → 78,4 kN·m (N = 0 a 300 kN) são valores de REGRESSÃO de `mrd_pior` (não oráculo)."""
    D, n, phi = .30, 10, 25.
    As = n * SC.area_barra(phi)
    assert SC.so_aco(D, As)

    def f(N):
        return SC.mrd_pior(D, n, phi, .045, 8., 30., 500., 1.8, 1.15, so_aco=True, N=N)['MRd']
    assert f(0.) == pytest.approx(85.9, abs=.15) and f(300.) == pytest.approx(78.4, abs=.15)
    R, g = SC.mrd_com_n(f, 50.)
    assert g == 1.4 and R == pytest.approx(f(70.), rel=1e-12)
