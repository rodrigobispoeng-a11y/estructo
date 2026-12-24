"""Seção do talude gerada do trecho (item 8.48d; `docs/ESPEC-8.48-talude.md`). Sem Streamlit.

Cortina: x = 0 na parede, lado contido em x < 0, z = 0 no topo do terreno contido; a parede é uma linha, sem peso próprio; fundo de cálculo, com a sobreescavação. Muro em L: x e z como em `secao`, z = 0 na face inferior da base. Hipóteses na D-178.
"""
import hashlib
import json
import math

from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import largura as LG


def _camada(k, base):
    c = dict(base=base, gamma=float(k['gamma']), phi=float(k['phi']), c=float(k.get('c') or 0.))
    if k.get('gamma_sat') is not None:
        c['gamma_sat'] = float(k['gamma_sat'])
    return c


def _espacamento(segment, s=None):
    """Espaçamento das estacas armadas: na SECANTE, 2·s (D-70). `s` é o real do trecho, se dado."""
    c = segment['cortina']
    return float(LG.larguras(c, float(c['s']) if s is None else float(s), segment['criteria']['cortina'].get('passivo_3d'))['espacamento_armadas'])


def _tirantes(segment):
    """Linhas de tirantes da cortina, por metro. Contido em x < 0: o tirante desce para x < 0. Carga de trabalho = pré-carga P0: a força final da viga, maior, não entra, a favor da segurança (hipótese, D-178). Aderência: π·D·q_s, pelo FS do caráter, NBR 5629:2018, B.2.4.1."""
    c = segment['cortina']
    crit = segment['criteria']['cortina']['tirantes']
    out = []
    for l in c.get('linhas_tirante') or ():
        a = math.radians(float(l['alpha']))
        st_ = float(l['s_t'])
        fs = crit['fs_arr_permanente'] if l['carater'] == 'permanente' else crit['fs_arr_provisoria']
        out.append(dict(x=-1e-6, z=-float(l['z']), dx=-math.cos(a), dz=-math.sin(a), L_l=float(l['L_l']), L_b=float(l['L_b']),
                        T=float(l['P0']) / st_, f_b=math.pi * float(l['D_b']) * float(l['q_s']) / (float(fs) * st_)))
    return out


def assinatura(project, i):
    """Identifica as entradas de um resultado: o trecho inteiro, sem a ordem das chaves. Muda quando o projeto muda (página: "Desatualizado")."""
    return hashlib.sha256(json.dumps(project['segments'][i], sort_keys=True, default=str).encode('utf-8')).hexdigest()


NOME_EXTERNAS = 'Estabilidade do talude — superfícies externas'
NOME_INTERNAS = 'Estabilidade do talude — superfícies internas'
FONTE_TALUDE = 'NBR 11682:2009, Tabela 3 e texto após a Tabela 2; Bishop (1955)'


def origem_fs(segment):
    """De onde vem o FS exigido, para a tela e a Memória."""
    c = segment.get('cortina') or {}
    if segment.get('typology') == 'CORTINA' and c.get('provisoria') and c.get('linhas_tirante'):
        return 'NBR 5629:2018, B.2.2: obra provisória com tirantes, os níveis da Tabela 3 não se aplicam'
    return 'NBR 11682:2009, Tabela 3, pelos níveis do trecho; o nível é do responsável técnico'


def fs_exigido(segment):
    """FS da Tabela 3 da NBR 11682:2009 pelos níveis do trecho, com +10 % se marcado (Nota 1). Cortina provisória com tirantes: o mínimo da NBR 5629:2018, B.2.2."""
    tl = segment['criteria']['cortina']['talude']
    c = segment.get('cortina') or {}
    if segment.get('typology') == 'CORTINA' and c.get('provisoria') and c.get('linhas_tirante'):
        return float(tl['fs_provisoria_tirantes'])
    return P.fs_minimo_talude(tl['nivel_vidas'], tl['nivel_danos'], tl['variabilidade'])


def _estado(fs, exigido):
    if fs is None:
        return 'Não verificado'
    return 'Atende' if fs >= exigido - 1e-9 else 'Não atende'


def resumo(segment, modelo, r, tempo=None):
    """Resultado em tipos simples, para o estado e a Memória (o que a página guarda sem as nuvens). `r`: `talude.verificar`."""
    ex = fs_exigido(segment)
    sec = modelo['secao']

    def grupo(g):
        if g is None:
            return None
        s = g['superficie']
        return dict(fs=g['fs'], estado=_estado(g['fs'], ex), n_validas=g['n_validas'], n_descartadas=g['n_descartadas'], avisos=list(g['avisos']), borda=g['borda'], secao_curta=g.get('secao_curta', False),
                    superficie=None if s is None else dict(xc=s['xc'], zc=s['zc'], R=s['R'], x_e=s['x_e'], x_s=s['x_s'], fellenius=s['fellenius'], cortes=list(s['cortes']), tirantes=list(s['tirantes']), M_agua_fenda=s['M_agua_fenda'],
                                                            fatias=[{k: f[k] for k in ('x', 'b', 'W', 'u', 'alpha', 'l', 'phi', 'c')} for f in s['fatias']]))
    return dict(exigido=ex, origem_fs=origem_fs(segment), terreno=[list(p) for p in sec['terreno']], pol_na=[list(p) for p in sec.get('na') or ()], externa=grupo(r['externa']), interna=grupo(r['interna']), fs=r['fs'], governa=r['governa'], avisos=list(modelo['avisos']), origem=modelo['origem'], n=modelo['n'], tempo=tempo,
                na=sec.get('na') is not None, cargas=[dict(q) for q in sec.get('cargas') or ()], fenda=sec.get('fenda'), rompido=bool(sec.get('rompido')),
                camadas=[dict(gamma=k['gamma'], gamma_sat=k.get('gamma_sat'), phi=k['phi'], c=k['c']) for k in sec['camadas']])


def checks(res):
    """As verificações do trecho, no formato de `estabilidade._check`. Só com resultado atual; quem chama confere a assinatura."""
    out = []
    for nome, g in ((NOME_EXTERNAS, res['externa']), (NOME_INTERNAS, res['interna'])):
        if g is None:
            continue
        d = ('Sem superfície válida no grupo.' if g['fs'] is None else f"FS {g['fs']:.2f} ≥ {res['exigido']:.2f}" if g['estado'] == 'Atende' else f"FS {g['fs']:.2f} < {res['exigido']:.2f}").replace('.', ',')
        out.append(dict(verificacao=nome, estado=g['estado'], valor=g['fs'], limite=res['exigido'], detalhe=d, fonte=FONTE_TALUDE, memoria=[d]))
    return out


def externas_restantes(ext):
    """Com o talude calculado e atual: o aviso externo sai da estabilidade global; a ruptura de fundo da cortina continua externa."""
    out = []
    for c in ext:
        if 'ruptura de fundo' in c['verificacao'].lower():
            txt = 'Não calculada pelo MuroCalc: em argila mole, verificar à parte a ruptura de fundo (Bjerrum-Eide), em análise não drenada, e a segurança da escavação pela NBR 9061. A estabilidade global está calculada na página Estabilidade.'
            out.append(dict(c, verificacao='Ruptura de fundo — verificação externa', detalhe=txt, memoria=[txt]))
    return out
