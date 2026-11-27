"""Item 8.47k: por que a cadeia por etapas do Caso GEO5-A não fecha com os padrões. Troca um fator por vez a partir do padrão do programa. Só leitura. Rodar da raiz do repositório."""
import copy
import logging
import sys

sys.path.insert(0, '.')
sys.path.insert(0, 'docs/validacao-geo5')
from caso_geo5a_nbr import projeto
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import apoios as AP
from estructo.fundacoes.cortinas.motor.cortina import geometria as G
from estructo.fundacoes.cortinas.motor.cortina import verificacao as V


def cadeia(pr, **kw):
    seg = pr['segments'][0]
    fases = P.fases_trecho(seg)
    s = G.geometria_trecho(pr, 0)['s']
    segs = [V.segmento_fase(seg, f, z_pe=18.3) for f in fases]
    return AP.analise_etapas(segs, s, 18.3, **kw)


def variante(fn):
    pr = copy.deepcopy(projeto())
    fn(pr['segments'][0])
    return P.validate(pr)


def coesao(g):
    for f in g['cortina']['fases']:
        f['criterio_coesao'] = 'integral'


def mefp(g):
    g['criteria']['cortina']['mefp'] = P.MEFP_SIGMA


def coulomb(g):
    g['criteria']['method'] = 'Coulomb'
    g['soil']['delta'] = 13.5


def sobre(g):
    g['criteria']['cortina']['sobreescavacao'] = False


def porm(g):
    g['cortina'].update(tipo='JUSTAPOSTA', D=1., s=1.)
    g['cortina']['viga']['b'] = 1.2


def kh(g):
    for c, k in zip(g['soil']['layers'], (14700., 25240., 45490., 148500., 302680.)):
        c['kh'] = k


def todos(g):
    for fn in (coesao, mefp, coulomb, sobre, porm, kh):
        fn(g)


VAR = [('Padrão do programa', None, {}), ('Coesão integral em todas as fases', coesao, {}), ('Mínimo 0,20·σz no lugar da MEFP', mefp, {}), ('Coulomb, δ 13,5°', coulomb, {}), ('Sem sobreescavação', sobre, {}),
       ('Por metro, D 1,00, s 1,00', porm, {}), ('kh do memorial', kh, {}), ('Sempre no ativo', None, dict(dois_lados=False)), ('Molas lineares', None, dict(patamar=False)),
       ('EI do memorial por estaca, 62 750·0,5', None, dict(EI=31375.)), ('Todos os fatores de geometria e solo neutros', todos, {})]

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    logging.disable(logging.WARNING)
    for nome, fn, kw in VAR:
        try:
            pr = variante(fn) if fn else projeto()
            c = cadeia(pr, **kw)
            print(f"{nome}: {'fecha' if c['convergiu'] else 'NÃO FECHA'}; mecanismo {c.get('mecanismo')}; {c['mensagem'][:140]}")
        except Exception as e:      # noqa: BLE001
            print(f'{nome}: EXCEÇÃO {type(e).__name__}: {str(e)[:140]}')
