"""Caso GEO5-A, etapas 1 a 7, e Manual 7, etapas 1 a 11, pela cadeia por etapas do programa, com patamar e com molas lineares. Só leitura; nada ajustado. Rodar da raiz do repositório.
GEO5 parte do repouso e usa Caquot-Kerisel e δ por camada; o programa, ativo no lado contido, Coulomb com δ ≤ φ'/3 no passivo e um δ só no ativo."""
import copy
import logging
import math
import sys

sys.path.insert(0, '.')
sys.stdout.reconfigure(encoding='utf-8')
logging.disable(logging.WARNING)
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import secao as S
from estructo.fundacoes.cortinas.motor.cortina import apoios as AP
from estructo.fundacoes.cortinas.motor.cortina import verificacao as V


def base(H, tipo, D, s, delta, q, camadas, phi, c, gamma, linhas, na=None):
    p = P.example()
    p['alignment'] = dict(vertices=[dict(x=0., y=0.), dict(x=30., y=0.)], closed=False)
    g = p['segments'][0]
    S.trocar_tipologia(g, 'CORTINA', predimensionar_cortina=False)
    g['base_level'] = 0.
    g['cortina'].update(H=H, tipo=tipo, D=D, s=s, ficha_modo='imposta', ficha=1., linhas_tirante=linhas, na_contido=None if na is None else H - na)
    g['cortina']['viga']['b'] = D + .2
    g['soil'].update(q=q, delta=delta, phi=phi, c=c, gamma=gamma, gamma_sat=gamma, layers=camadas)
    g['criteria']['method'] = 'Coulomb'
    g['criteria']['cortina'].update(delta_passivo='coulomb_phi3', Fp=1., seguranca='Fp', mefp=P.MEFP_SIGMA, sobreescavacao=False, passivo_3d='nenhum')
    g['criteria']['cortina']['tirantes']['f_L_b'] = 0.
    p['segments'] = [g]
    return P.validate(p)['segments'][0]


def correr(g, etapas, L, EI, s, patamar, escala=1., dois=False):
    """etapas: [(depth, [linhas], na_escavado ou None)]. Devolve, por etapa, M, V, δ e forças por tirante."""
    out = []
    segs = []
    q = copy.deepcopy(g)
    q['cortina']['fases'] = [dict(nome=f'{k + 1}', final=k == len(etapas) - 1, cota_escavacao=hf, criterio_coesao='integral', apoios=[dict(tipo='tirante', linha=j) for j in ln]) for k, (hf, ln, ne) in enumerate(etapas)]
    fs = P.validate(dict(P.example(), alignment=dict(vertices=[dict(x=0., y=0.), dict(x=30., y=0.)], closed=False), segments=[q]))['segments'][0]
    for f, (hf, ln, ne) in zip(P.fases_trecho(fs), etapas):
        sg = V.segmento_fase(fs, f, z_pe=L)
        if ne is not None:
            sg['cortina']['na_escavado'] = P.cota_topo_cortina(sg) - ne
        segs.append(sg)
    cad = AP.analise_etapas(segs, s, L, EI=EI, patamar=patamar, dois_lados=dois)
    if not cad['convergiu']:
        return None, cad['mensagem']
    for k, f in enumerate(cad['fases']):
        linha = []
        for ca in f['cadeias']:
            e = ca['elu']
            linha.append(dict(cen=ca['cen'], M=max(map(abs, e['M'])) / escala, V=max(map(abs, e['V'])) / escala, d=1e3 * max(map(abs, e['y'])),
                              T=[round(a.get('T', a.get('R', 0.)), 1) for a in e['apoios']]))
        out.append(linha)
    return out, None


def tabela(rot, res, ref, fator):
    for pat in (True, False):
        r, msg = res(pat)
        print(f'{rot}, {"patamar" if pat else "lineares"}: ' + (msg or ''))
        if r is None:
            continue
        for k, lin in enumerate(r):
            # o Manual informa o NA da frente: vale o cenário 'informado', não o limite D-108
            x = next((c_ for c_ in lin if c_['cen'] == 'informado'), lin[0])
            R = ref[k] if k < len(ref) else None
            d = '' if not R else f"  GEO5 M {R[0]}, V {R[1]}, δ {R[2]}: {100 * (x['M'] / R[0] - 1):+.1f} %, {100 * (x['V'] / R[1] - 1):+.1f} %, {100 * (x['d'] / R[2] - 1) if R[2] else 0:+.1f} %"
            # T da viga é horizontal por metro; o GEO5 dá por tirante, inclinado: T·s_t/cos α
            print(f"  {k + 1}: M {x['M']:.2f}; V {x['V']:.2f}; δ {x['d']:.1f}; T {[round(t_ * f_, 1) for t_, f_ in zip(x['T'], fator)]}{d}")


if __name__ == '__main__':
    # ---------------------------------------------------------------- Caso GEO5-A
    CAM_A = [dict(thickness=1., gamma=19., gamma_sat=19., phi=30., c=0., kh=14700.), dict(thickness=6., gamma=16., gamma_sat=16., phi=27., c=10., kh=25240.), dict(thickness=5., gamma=17.5, gamma_sat=17.5, phi=27., c=15., kh=45490.),
             dict(thickness=2., gamma=18., gamma_sat=18., phi=28., c=20., kh=148500.), dict(thickness=30., gamma=18., gamma_sat=18., phi=28., c=20., kh=302680.)]
    LIN_A = [dict(z=2.5, alpha=20., s_t=3., L_l=10.5, L_b=7.5, D_b=.15, q_s=200., A_s=804., E_s=205., f_yk=1050., P0=240., carater='permanente', fixacao='rosca'),
             dict(z=5.87, alpha=20., s_t=2., L_l=8.5, L_b=10.5, D_b=.15, q_s=200., A_s=1018., E_s=205., f_yk=1050., P0=400., carater='permanente', fixacao='rosca'),
             dict(z=10.97, alpha=20., s_t=2., L_l=6., L_b=10., D_b=.15, q_s=200., A_s=1018., E_s=205., f_yk=1050., P0=400., carater='permanente', fixacao='rosca')]
    gA = base(14.27, 'JUSTAPOSTA', 1., 1., 13.5, 20., CAM_A, 27., 10., 16., LIN_A)
    ETA = [(3.3, [], None), (3.3, [1], None), (6.67, [1], None), (6.68, [1, 2], None), (11.77, [1, 2], None), (11.77, [1, 2, 3], None), (14.27, [1, 2, 3], None)]
    REF_A = [(56.56, 31.24, 11.9), (53.21, 54.31, 11.5), (61.74, 49.08, 11.3), (67.00, 102.04, 11.1), (128.07, 123.25, 11.0), (152.04, 168.49, 11.0), (126.28, 135.53, 11.0)]
    print('GEO5-A; T do GEO5 na etapa 7: 260,01 / 457,68 / 451,17 kN por tirante, com s_t 3, 2, 2')
    tabela('GEO5-A, duas molas', lambda pat: correr(gA, ETA, 18.3, 62750., 1., pat, dois=True), REF_A, [3. / math.cos(math.radians(20.)), 2. / math.cos(math.radians(20.)), 2. / math.cos(math.radians(20.))])
    tabela('GEO5-A', lambda pat: correr(gA, ETA, 18.3, 62750., 1., pat, dois=False), REF_A, [3. / math.cos(math.radians(20.)), 2. / math.cos(math.radians(20.)), 2. / math.cos(math.radians(20.))])

    # ---------------------------------------------------------------- Manual 7
    def kh7(z):
        return 2000. * min(z, 5.)     # kN/m³ por z; 10 MN/m³ a 5 m. Por estaca a 2 m: b = 1 no passivo, k por metro × 2

    fat = [(4.5, 19.5, 20., 16.), (1., 19.5, 22., 14.), (10.6, 22., 40., 100.), (4., 19., 24., 20.), (1., 21., 30., 35.), (10., 21., 40., 100.)]
    cam, t = [], 0.
    for h, y, f, c_ in fat:
        fim = t + h
        while t < fim - 1e-9:
            e = min(1. if t < 5. else fim - t, fim - t)
            cam.append(dict(thickness=e, gamma=y, gamma_sat=y, phi=f, c=c_, kh=2. * kh7(t + e / 2.)))
            t += e
    d32 = 804.25
    mk = lambda z, Ll, Lb, a, F: dict(z=z, alpha=a, s_t=4., L_l=Ll, L_b=Lb, D_b=.15, q_s=200., A_s=d32, E_s=210., f_yk=1050., P0=F, carater='permanente', fixacao='rosca')
    LIN7 = [mk(2.5, 13., 6., 15., 300.), mk(5.5, 10., 6., 17.5, 350.), mk(8.5, 7., 6., 20., 400.), mk(11., 6., 4., 22.5, 500.), mk(13., 5., 3., 25., 550.)]
    g7 = base(15., 'ESPACADA', 1., 2., 7.5, 25., cam, 20., 16., 19.5, LIN7, na=10.)
    ETA7 = [(3., [], 10.), (3., [1], 10.), (6.5, [1], 10.), (6.5, [1, 2], 10.), (9., [1, 2], 10.), (9., [1, 2, 3], 10.), (11.5, [1, 2, 3], 12.), (11.5, [1, 2, 3, 4], 12.), (13.5, [1, 2, 3, 4], 15.5), (13.5, [1, 2, 3, 4, 5], 15.5), (15., [1, 2, 3, 4, 5], 15.5)]
    EI7 = 210e6 * 29210e-8        # I 400 (IPN), I = 29 210 cm⁴, por perfil
    print('Manual 7: etapa 11: V 86,41; M 41,03; δ 15,9 mm, por metro; envoltória M 50,73; δ 24,8')
    tabela('M7', lambda pat: correr(g7, ETA7, 21., EI7, 2., pat, escala=2., dois=False), [None] * 10 + [(41.03, 86.41, 15.9)], [4. / math.cos(math.radians(a)) / 2. for a in (15., 17.5, 20., 22.5, 25.)])
    # sem a redução de 0,5 do Manual: por metro, largura 1 em tudo. A redução do programa vale só no passivo; a do Manual, em toda a pressão abaixo do fundo
    for k_ in cam:
        k_['kh'] = k_['kh'] / 2.
    g7m = base(15., 'JUSTAPOSTA', 1., 1., 7.5, 25., cam, 20., 16., 19.5, LIN7, na=10.)
    tabela('M7, por metro, duas molas', lambda pat: correr(g7m, ETA7, 21., EI7 / 2., 1., pat, dois=True), [None] * 10 + [(41.03, 86.41, 15.9)], [4. / math.cos(math.radians(a)) for a in (15., 17.5, 20., 22.5, 25.)])
    tabela('M7, por metro, sem a redução', lambda pat: correr(g7m, ETA7, 21., EI7 / 2., 1., pat, dois=False), [None] * 10 + [(41.03, 86.41, 15.9)], [4. / math.cos(math.radians(a)) for a in (15., 17.5, 20., 22.5, 25.)])
