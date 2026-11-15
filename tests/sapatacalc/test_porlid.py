"""Leitura do PORLID do TQS: formato, unidades e convenção de sinais (oráculos independentes)."""
import sys
from pathlib import Path

import pytest

from estructo.fundacoes.sapatas.sapatacalc import porlid as pr
from estructo.fundacoes.sapatas.sapatacalc.analysis import resultant
from estructo.fundacoes.sapatas.sapatacalc.contact import solve_contact
from estructo.fundacoes.sapatas.sapatacalc.project import example

COMPS = ('Fz', 'Fx', 'Fy', 'Mx', 'My', 'Mz')
TITULOS = ['Todas permanentes e acidentais dos pavimentos', 'Vento (1) 90°', 'Vento (2) 270°',
           'Vento (3) 0°', 'Vento (4) 180°', 'Vento (5) 45°', 'Vento (6) 135°', 'Vento (7) 225°',
           'Vento (8) 315°', 'Desaprumo (1) 0°', 'Desaprumo (2) 90°', 'Empuxo de terra',
           'Sobrecarga especial']


def montar(elementos, titulos=TITULOS, comps=COMPS, extra='Tz'):
    """PORLID sintético: grupos de esforços por caso (com uma coluna extra ignorada), vírgula
    decimal e linha TOTAL. elementos: {nome: [valores por caso (lista na ordem de comps)]}."""
    cab1, cab2 = ['Elemento'], ['-']
    for t in titulos:
        cols = [*comps, extra]
        cab1 += [t] + ['-']*(len(cols)-1)
        cab2 += cols
    linhas = ['\t'.join(cab1), '\t'.join(cab2)]
    for nome, casos in elementos.items():
        vals = []
        for v in casos:
            vals += [f'{x:.3f}'.replace('.', ',') for x in v] + ['9,999']
        linhas.append('\t'.join([nome, *vals]))
    linhas.append('TOTAL\t' + '\t'.join(['0']*(len(cab2)-1)))
    return '\r\n'.join(linhas) + '\r\n'


def casos_padrao(base, k=0.1):
    return [list(base)] + [[k*(i+1)*x for x in base] for i in range(len(TITULOS)-1)]


ELS = {'P1': casos_padrao((100., 1., 2., 8., -6., 0.5)), 'P12A': casos_padrao((50., 0., 0., 0., 0., 0.)),
       'BE3': casos_padrao((20., -1., 0.5, 1., 2., 0.))}


def test_casos_e_metadados():
    d = pr.ler_texto(montar(ELS))
    assert [m['key'] for m in d['cases']] == [
        'PERM_ACC', 'VENTO_90', 'VENTO_270', 'VENTO_0', 'VENTO_180', 'VENTO_45', 'VENTO_135',
        'VENTO_225', 'VENTO_315', 'DESAPRUMO_0', 'DESAPRUMO_90', 'Empuxo de terra', 'Sobrecarga especial']
    kinds = [m['kind'] for m in d['cases']]
    assert kinds == ['base'] + ['vento']*8 + ['desaprumo']*2 + ['empuxo', 'outro']
    assert d['cases'][0]['label'] == 'C1' and d['cases'][1]['label'] == 'VT 90°'
    assert d['cases'][9]['label'] == 'DP 0°' and d['cases'][11]['label'] == 'Empuxo de terra'
    assert d['cases'][1]['title'] == 'Vento (1) 90°'
    assert set(d['elements']) == {'P1', 'P12A', 'BE3'}  # TOTAL ignorado
    assert d['warnings'] == [] and d['unit_factor'] == pr.TF_KN


def test_conversao_de_unidades():
    d = pr.ler_texto(montar(ELS))
    p1 = d['elements']['P1']
    assert p1['PERM_ACC'] == pytest.approx(dict(N=100*9.80665, Hx=9.80665, Hy=2*9.80665, Mx=8*9.80665,
                                                My=-6*9.80665, Mz=.5*9.80665))
    # Vento (2) 270° é o 3º caso: fator 0,2 sobre a base no arquivo sintético
    assert p1['VENTO_270']['N'] == pytest.approx(.2*100*9.80665)
    d10 = pr.ler_texto(montar(ELS), fator=10.)
    assert d10['elements']['P1']['PERM_ACC']['N'] == pytest.approx(1000.)
    assert d10['unit_factor'] == 10.
    d1 = pr.ler_texto(montar(ELS), fator=1)
    assert d1['elements']['BE3']['PERM_ACC']['Hx'] == pytest.approx(-1.)
    with pytest.raises(ValueError):
        pr.ler_texto(montar(ELS), fator=0)


def test_codificacao_utf8_e_cp1252():
    txt = montar(ELS)
    for dados in (txt.encode('cp1252'), txt.encode('utf-8'), b'\xef\xbb\xbf' + txt.encode('utf-8')):
        b = pr.ler_arquivo(dados, 'PORLID.TXT')
        assert b['file'] == 'PORLID.TXT' and b['unit_factor'] == pr.TF_KN
        assert b['data']['cases'][1]['title'] == 'Vento (1) 90°'
    assert pr.decodificar('Vento 90°'.encode('cp1252')) == 'Vento 90°'


def _sapcalc(esf):
    """Sapata 3 × 3 m, sem peso próprio, com os esforços no topo (z = h)."""
    p = example('Centrada')
    p['footing'].update(B=3., L=3.)
    p['cases'] = [p['cases'][0]]
    p['actions'] = [dict(case='C1', column='P1', z=p['footing']['h'], **esf)]
    force, _ = resultant(p, 'C1')
    return solve_contact(3., 3., force['N'], force['Mx'], force['My']), p['footing']['h']


def _um(fz=0., fx=0., fy=0., mx=0., my=0.):
    linha = '\t'.join(f'{v:g}'.replace('.', ',') for v in (fz, fx, fy, mx, my, 0.))
    txt = ('Elemento\tTodas permanentes e acidentais\t-\t-\t-\t-\t-\n-\tFz\tFx\tFy\tMx\tMy\tMz\n'
           f'P1\t{linha}\n')
    return pr.ler_texto(txt, fator=1.)['elements']['P1']['PERM_ACC']


def test_sinais_oraculo_excentricidade():
    # Nokkentved: My do TQS positivo comprime +x; Mx positivo comprime −y; Fz > 0 compressão
    c, _ = _sapcalc(_um(fz=100., my=10.))
    assert c.ex == pytest.approx(.1) and c.ey == pytest.approx(0.)
    c, _ = _sapcalc(_um(fz=100., mx=10.))
    assert c.ey == pytest.approx(-.1) and c.ex == pytest.approx(0.)
    # Fx/Fy positivos para +x/+y: no topo (z = h) deslocam a resultante h·F/N para +x/+y
    c, h = _sapcalc(_um(fz=100., fx=2.))
    assert c.ex == pytest.approx(2*h/100)
    c, h = _sapcalc(_um(fz=100., fy=2.))
    assert c.ey == pytest.approx(2*h/100)


def test_sinais_contra_nokkentved():
    """Mesmo carregamento no Nokkentved (estacas nos cantos) e no SapataCalc: o canto mais
    comprimido tem de ser o mesmo. Gabarito embutido (0.7.22, TST-06; antes dependia de uma pasta
    local do Nokkentved e era sempre pulado): bloco rígido com 4 estacas nos cantos (±1, ±1), convenção
    do Nokkentved documentada em porlid.py (My > 0 comprime +x; Mx > 0 comprime −y):
    R_i = Fz/4 + My·x_i/Σx² − Mx·y_i/Σy², Σx² = Σy² = 4."""
    cantos = [(-1., -1.), (1., -1.), (1., 1.), (-1., 1.)]
    for fz, mx, my in ((100., 10., 0.), (100., 0., 10.), (100., -7., 12.), (100., 9., -4.)):
        r = [fz/4 + my*x/4 - mx*y/4 for x, y in cantos]
        c, _ = _sapcalc(_um(fz=fz, mx=mx, my=my))
        q = [float(c.pressure(1.5*x, 1.5*y)) for x, y in cantos]
        assert max(range(4), key=r.__getitem__) == max(range(4), key=q.__getitem__)
        assert min(range(4), key=r.__getitem__) == min(range(4), key=q.__getitem__)


def test_mz_ausente():
    txt = montar(ELS, comps=COMPS[:5])
    with pytest.raises(ValueError, match='Mz'):
        pr.ler_texto(txt)
    d = pr.ler_texto(txt, mz_ausente='nulo')
    assert d['elements']['P1']['PERM_ACC']['Mz'] is None and d['warnings']
    d = pr.ler_texto(txt, mz_ausente='zero')
    assert d['elements']['P1']['PERM_ACC']['Mz'] == 0. and 'escolha' in d['warnings'][0]


def test_erros_de_formato():
    txt = montar(ELS)
    with pytest.raises(ValueError, match='repetido'):
        pr.ler_texto(txt + txt.splitlines()[2] + '\n')
    linhas = txt.splitlines()
    linhas[2] = linhas[2].replace('100,000', 'abc')
    with pytest.raises(ValueError, match='inválido'):
        pr.ler_texto('\n'.join(linhas))
    with pytest.raises(ValueError, match='Fz'):
        pr.ler_texto(montar(ELS, comps=('Fx', 'Fy', 'Mx', 'My', 'Mz'), extra='X'))
    with pytest.raises(ValueError):
        pr.ler_texto('x\ny\nP1\t1\t2\n')


def test_sem_titulo_de_permanentes_adota_o_primeiro_com_aviso():
    t = ['Carga total', 'Vento (1) 0°']
    d = pr.ler_texto(montar({'P1': [[1.]*6, [2.]*6]}, titulos=t))
    assert [m['key'] for m in d['cases']] == ['PERM_ACC', 'VENTO_0']
    assert 'Carga total' in d['warnings'][0]
