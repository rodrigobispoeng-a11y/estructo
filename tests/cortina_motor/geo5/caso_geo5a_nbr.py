"""Caso GEO5-A pelos padrões do programa (NBR): mesma geometria, solo, tirantes e etapas, nada neutralizado. Só leitura. Rodar da raiz do repositório."""
import logging
import sys

sys.path.insert(0, '.')
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import secao as S
from estructo.fundacoes.cortinas.motor.cortina import verificacao as V

CAM = [dict(thickness=1., gamma=19., gamma_sat=19., phi=30., c=0., E=9000., nu=.3), dict(thickness=6., gamma=16., gamma_sat=16., phi=27., c=10., E=13500., nu=.3), dict(thickness=5., gamma=17.5, gamma_sat=17.5, phi=27., c=15., E=21000., nu=.3),
       dict(thickness=2., gamma=18., gamma_sat=18., phi=28., c=20., E=51000., nu=.3), dict(thickness=30., gamma=18., gamma_sat=18., phi=28., c=20., E=87000., nu=.3)]
LIN = [dict(z=2.5, alpha=20., s_t=3., L_l=10.5, L_b=7.5, D_b=.15, q_s=200., A_s=804., E_s=205., f_yk=1050., P0=240., carater='permanente', fixacao='rosca'),
       dict(z=5.87, alpha=20., s_t=2., L_l=8.5, L_b=10.5, D_b=.15, q_s=200., A_s=1018., E_s=205., f_yk=1050., P0=400., carater='permanente', fixacao='rosca'),
       dict(z=10.97, alpha=20., s_t=2., L_l=6., L_b=10., D_b=.15, q_s=200., A_s=1018., E_s=205., f_yk=1050., P0=400., carater='permanente', fixacao='rosca')]
ETA = [(3.3, []), (3.3, [1]), (6.67, [1]), (6.68, [1, 2]), (11.77, [1, 2]), (11.77, [1, 2, 3]), (14.27, [1, 2, 3])]


def projeto():
    p = P.example()
    p['alignment'] = dict(vertices=[dict(x=0., y=0.), dict(x=30., y=0.)], closed=False)
    g = p['segments'][0]
    S.trocar_tipologia(g, 'CORTINA', predimensionar_cortina=False)
    g['base_level'] = 0.
    g['cortina'].update(H=14.27, tipo='ESPACADA', D=.4, s=.5, ficha_modo='imposta', ficha=4.03, linhas_tirante=LIN)
    g['cortina']['viga']['b'] = .6
    g['cortina']['fases'] = [dict(nome=f'{k + 1}', final=k == len(ETA) - 1, cota_escavacao=h, apoios=[dict(tipo='tirante', linha=j) for j in ln]) for k, (h, ln) in enumerate(ETA)]
    g['soil'].update(q=20., phi=27., c=10., gamma=16., gamma_sat=16., layers=CAM)
    p['segments'] = [g]
    return P.validate(p)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    logging.disable(logging.WARNING)
    r = V.analisar_cortina(projeto(), 0)
    print('chaves do check:', sorted(r['geotecnia']['checks'][0].keys()))
    for k in r['geotecnia']['checks'] + r['estrutura']['checks']:
        vf = k['verificacao']
        if 'Tirante' in vf or 'Flexão' in vf or 'tração diagonal' in vf or 'Mobilização' in vf:
            print(' ', vf, '|', k.get('estado'), '|', k.get('valor'), '|', k.get('limite'), '|', (k.get('detalhe') or '')[:220])
    for a in r['geotecnia']['avisos']:
        if 'etapas' in a or 'equil' in a or 'mecanismo' in a:
            print('  AVISO:', a[:260])
