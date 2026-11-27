"""Fichas dos Manuais 4 e 5 do GEO5, como comparação da mecânica (`docs/validacao-geo5/LEIA-ME.md`, `Caso-GEO5-B.md`). Os números do GEO5 são os das telas dos Manuais, nunca ajustados.

As tolerâncias marcam a diferença registrada no Caso GEO5-B; não dizem que o caso está validado. O passivo do programa é menor que o do GEO5 (D-79: δ ≤ φ'/3, contra Caquot-Kerisel), então a ficha é comparada só por baixo, no cenário de água que o programa adota (D-108), e os valores de T_h do Manual 5 são regressão, não oráculo.
"""
import dataclasses
import math

import pytest

from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import secao as S
from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
from estructo.fundacoes.cortinas.motor.cortina import tirantes as TI
from estructo.fundacoes.cortinas.motor.cortina.pressoes import Diagrama

CAM = [(1.5, 17.5, 29.5, 0.), (1., 18.5, 27., 8.), (30., 21., 19., 12.)]
DA3 = 1.25


def _red(f, fat):
    return math.degrees(math.atan(math.tan(math.radians(f)) / fat))


def _seg(H, fat=1., na=1.):
    p = P.example()
    p['alignment'] = dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.)], closed=False)
    g = p['segments'][0]
    S.trocar_tipologia(g, 'CORTINA', predimensionar_cortina=False)
    g['base_level'] = 0.
    g['cortina'].update(H=H, tipo='JUSTAPOSTA', D=.5, s=.5, na_contido=H - na, na_escavado=None)
    g['soil'].update(q=0., delta=_red(14., fat), phi=_red(19., fat), c=12. / fat, gamma_sat=21.)
    g['soil']['layers'] = [dict(thickness=h, gamma=y, gamma_sat=y, phi=_red(f, fat), c=c / fat) for h, y, f, c in CAM]
    g['criteria']['method'] = 'Coulomb'
    g['criteria']['cortina'].update(delta_passivo='coulomb_phi3', Fp=1., seguranca='Fp', mefp=P.MEFP_SIGMA, metodo_ficha='completo')
    p['segments'] = [g]
    return P.validate(p)['segments'][0]


def _passivo_pleno(H, fat):
    # só para isolar a causa: Coulomb com δ pleno em CL/CI, mais perto do Caquot-Kerisel; o programa não oferece
    f, d, c = _red(19., fat), _red(14., fat), 12. / fat
    k = PR.kp_coulomb(f, d) * math.cos(math.radians(d))
    t = 2. * c * math.sqrt(k)
    return Diagrama.de_pontos([(0., 0.), (H, 0.), (H + 1e-9, t), (40., t + k * 21. * (40. - H))])


def _blum(sup, H, V0=0., M0=0., dz=.002):
    """Integração direta, sem `ficha`: C é o ponto em que o momento volta a zero."""
    V, M, z, Mm, Vm = V0, M0, 0., abs(M0), abs(V0)
    while z < 30.:
        V += sup.valor(z + dz / 2) * dz
        M += V * dz
        z += dz
        Mm, Vm = max(Mm, abs(M)), max(Vm, V)
        if z > H and M < 0.:
            return dict(z0=z - H, C=-V, M=Mm, V=Vm)
    raise AssertionError('sem ponto de rotação')


def _perm(fat, cen):
    return PR.pressoes_trecho(_seg(2.75, fat=fat), agua_escavado=cen, z_max=40.)


def _cheia():
    # água 1,0 m acima do topo, sem água na frente: u = 10·(z + 1); acima do topo, 5,00 kN/m e 1,67 kN·m/m, como na tela do Manual 4
    g = _seg(2.75, na=0.)
    pc = PR.pressoes_trecho(g, agua_escavado=PR.caso_duplo_trecho(g)['cenarios'][-1], z_max=40.)
    return dataclasses.replace(pc, u_contido=pc.u_contido + Diagrama.de_pontos([(0., 10.), (40., 10.)]), u_escavado=Diagrama.nulo(0., 40.))


def test_m4_permanente_com_os_fatores_do_manual():
    # GEO5: z0 2,41; C 73,09; ficha 2,79; V 25,74
    for cen in ('fundo', 'seco'):
        pc = _perm(DA3, cen)
        assert FI.equilibrio(pc, 1.).z_pe - 2.75 >= 2.79
        assert _blum(FI._diagramas(pc, 1.)[0], 2.75)['V'] == pytest.approx(25.74, rel=.13)
    assert FI.equilibrio_blum(_perm(DA3, 'fundo'), 1., 1.).C == pytest.approx(73.09, rel=.03)


def test_m4_permanente_a_causa_e_o_passivo():
    # sem água na frente e com δ pleno: z0 sai a 3 % dos 2,41 do GEO5, contra 17,5 % com o passivo do programa
    pc = _perm(DA3, 'seco')
    com_programa = FI.equilibrio_blum(pc, 1., 1.).z0 - 2.75
    com_pleno = FI.equilibrio_blum(dataclasses.replace(pc, passivo=_passivo_pleno(2.75, DA3)), 1., 1.).z0 - 2.75
    assert com_pleno == pytest.approx(2.41, rel=.03) and com_programa > com_pleno


def test_m4_cheia_a_causa_e_o_passivo():
    # GEO5: z0 3,68; C 215,82; M 178,81; V 72,84
    pc = _cheia()
    prog = _blum(FI._diagramas(pc, 1.)[0], 2.75, 5., 5. / 3.)
    pleno = _blum(FI._diagramas(dataclasses.replace(pc, passivo=_passivo_pleno(2.75, 1.)), 1.)[0], 2.75, 5., 5. / 3.)
    assert prog['z0'] > 3.68 and prog['M'] > 178.81
    assert pleno['z0'] == pytest.approx(3.68, rel=.03)
    assert pleno['M'] == pytest.approx(178.81, rel=.09)
    assert pleno['C'] == pytest.approx(215.82, rel=.09) and pleno['V'] == pytest.approx(72.84, rel=.07)


def test_m5_forca_da_tela_e_por_tirante():
    # 370,34 kN é por tirante, inclinado: 370,34·cos 15°/2,5 = 143,09 kN/m, o salto do cortante na tela (121,31 + 21,77 = 143,08). Fixa: 301,99 → 116,68 (94,91 + 21,77)
    assert 370.34 * math.cos(math.radians(15.)) / 2.5 == pytest.approx(121.31 + 21.77, abs=.02)
    assert 301.99 * math.cos(math.radians(15.)) / 2.5 == pytest.approx(94.91 + 21.77, abs=.02)


def test_m5_ficha_nao_sai_menor_e_a_diferenca_de_t_fica_registrada():
    # GEO5, rotulada, com redistribuição e ativo aumentado: ficha 3,61; T_h 143,09. O programa não redistribui (D-177): T_h 98,52 e 86,32, ~31 % e ~40 % abaixo
    r = {cen: TI.apoio_livre(PR.pressoes_trecho(_seg(5., fat=DA3), agua_escavado=cen, z_max=40.), 1.5, 1.) for cen in ('fundo', 'seco')}
    # o programa adota a água no fundo (D-108), que governa; sem água na frente a ficha daria 3,30
    assert r['fundo']['z_pe'] - 5. >= 3.61
    assert r['fundo']['T_h'] == pytest.approx(98.52, abs=.05) and r['seco']['T_h'] == pytest.approx(86.32, abs=.05)
