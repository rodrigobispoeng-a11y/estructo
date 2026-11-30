"""Seção do talude gerada do trecho (item 8.48d; `docs/ESPEC-8.48-talude.md`). Sem Streamlit.

Cortina: x = 0 na parede, lado contido em x < 0, z = 0 no topo do terreno contido; a parede é uma linha, sem peso próprio; fundo de cálculo, com a sobreescavação. Muro em L: x e z como em `secao`, z = 0 na face inferior da base. Hipóteses na D-178.
"""
import hashlib
import json
import math

from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import secao as S
from estructo.fundacoes.cortinas.motor.cortina import cortante_circular as CC
from estructo.fundacoes.cortinas.motor.cortina import largura as LG
from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
from estructo.fundacoes.cortinas.motor.cortina import verificacao as V
from estructo.fundacoes.cortinas.motor.project import cota_topo_cortina


def _camada(k, base):
    c = dict(base=base, gamma=float(k['gamma']), phi=float(k['phi']), c=float(k.get('c') or 0.))
    if k.get('gamma_sat') is not None:
        c['gamma_sat'] = float(k['gamma_sat'])
    return c


def _espacamento(segment, s=None):
    """Espaçamento das estacas armadas: na SECANTE, 2·s (D-70). `s` é o real do trecho, se dado."""
    c = segment['cortina']
    return float(LG.larguras(c, float(c['s']) if s is None else float(s), segment['criteria']['cortina'].get('passivo_3d'))['espacamento_armadas'])


def reacao_lateral(segment, z_pe, n=60, s=None):
    """Reação lateral por metro em cada profundidade de corte: ∫σp dz, do corte, ou do fundo se o corte está acima dele, até o pé, na largura de cálculo da estaca, dividida pelo espaçamento e por Fp (especificação do 8.48, Q3; hipótese a confirmar, D-178). Devolve [(z, F)], z crescente, com z = −profundidade."""
    c, cc = segment['cortina'], segment['criteria']['cortina']
    s = float(c['s']) if s is None else float(s)
    arm = _espacamento(segment, s)
    pc = PR.pressoes_trecho(segment, z_max=max(float(z_pe) + 1., 4. * float(c['H'])))
    pc = LG.por_estaca(pc, LG.larguras(c, s, cc.get('passivo_3d')))
    zf = float(pc.z_fundo)
    Fp = float(cc.get('gamma_ficha') if cc.get('seguranca', 'Fp') == 'gamma_ficha' else cc['Fp'])
    out = []
    for i in range(n + 1):
        z = float(z_pe) * i / n
        a = max(z, zf)
        m = 40
        F = 0.
        if float(z_pe) > a:
            dz = (float(z_pe) - a) / m
            F = sum(pc.passivo.valor(a + (j + .5) * dz) for j in range(m)) * dz / (arm * Fp)
        out.append((-z, F))
    return sorted(out)


def modelo_cortina(segment, z_pe, v_rd=None, s=None):
    """Etapa final da cortina. `z_pe`: pé, do topo do terreno contido. `v_rd`: cortante resistente da estaca, kN; None = 0 no corte, a favor da segurança, com aviso. Devolve dict(secao, avisos, z_min)."""
    # item 8.53a: a obra pronta: o NA e a sobrecarga da etapa final; as etapas intermediárias não são verificadas aqui (D-183)
    segment = P.com_etapa_final(segment)
    c, so = segment['cortina'], segment['soil']
    d = PR.caso_duplo_trecho(segment)
    pc = PR.pressoes_trecho(segment, z_max=float(z_pe) + 1.)
    zf = float(pc.z_fundo)
    L = max(5. * float(z_pe), 40.)
    camadas, t = [], 0.
    lista = PR.camadas_trecho(segment)
    for i, k in enumerate(lista):
        ult = i == len(lista) - 1
        t += 0. if ult else float(k['thickness'])
        camadas.append(_camada(k, None if ult else [(-L, -t), (L, -t)]))
    sec = dict(terreno=[(-L, 0.), (0., 0.), (0., -zf), (L, -zf)], camadas=camadas)
    topo = cota_topo_cortina(segment)
    if c.get('na_contido') is not None:
        zw = topo - float(c['na_contido'])
        ze = zw if d.get('z') is None else float(d['z'])
        sec['na'] = [(-L, -zw), (0., -zw), (0., -ze), (L, -ze)]
    if float(so.get('q') or 0.) > 0.:
        sec['cargas'] = [dict(x1=-L, x2=0., q=float(so['q']))]
    avisos = []
    if v_rd is None:
        avisos.append('Cortante resistente da estaca não disponível: sem força nas superfícies internas, a favor da segurança.')
    sec['reforcos'] = [dict(x=0., z_topo=0., z_pe=-float(z_pe), V_max=0. if v_rd is None else float(v_rd) / _espacamento(segment, s), reacao=reacao_lateral(segment, z_pe, s=s))]
    tir = _tirantes(segment)
    if tir:
        sec['tirantes'] = tir
    return dict(secao=sec, avisos=avisos, z_min=None)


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


def modelo_muro(segment):
    """Muro em L. A superfície não corta o concreto. Solo de fundação pelos parâmetros, se informados; senão, a última camada do aterro, com aviso. Devolve dict(secao, avisos, z_min)."""
    sc, so = segment['section'], segment['soil']
    H, hb, a, tt, B = (float(sc[k]) for k in ('wall_height', 'base_height', 'a', 't_top', 'B'))
    hs, hf = float(so['h_soil']), float(so.get('h_front') or 0.)
    L = max(5. * H, 30.)
    xf = S.x_face_aterro(sc, hs)
    beta = float(so.get('beta') or 0.)
    # terrapleno inclinado até 3·H da face e plano depois: hipótese, D-178
    pts = [(-L, hf)]
    pts += [(a, hf)] if hf >= hb else [(0., hf), (0., hb), (a, hb)]
    pts += [(a, H), (a + tt, H)]
    avisos = []
    if hs < H:
        pts.append((xf, hs))
    else:
        hs = H
        xf = a + tt
    if beta > 0.:
        dx = 3. * H
        pts += [(xf + dx, hs + dx * math.tan(math.radians(beta))), (xf + L, hs + dx * math.tan(math.radians(beta)))]
    else:
        pts.append((xf + L, hs))
    x0, x1 = pts[0][0], pts[-1][0]
    camadas, t = [], hs
    lista = so.get('layers') or [dict(gamma=so['gamma'], gamma_sat=so.get('gamma_sat'), phi=so['phi'], c=so.get('c') or 0.)]
    fs = segment.get('foundation_soil') or {}
    com_fundacao = (fs.get('mode') == 'parameters' or bool(so.get('perfil'))) and fs.get('phi') is not None \
        and fs.get('gamma') is not None                  # item 8.66: com perfil, a camada na cota da base
    for i, k in enumerate(lista):
        ult = i == len(lista) - 1
        if ult:
            base = [(x0, 0.), (x1, 0.)] if com_fundacao else None
        else:
            t -= float(k['thickness'])
            base = [(x0, t), (x1, t)]
        camadas.append(_camada(k, base))
    if com_fundacao:
        camadas.append(_camada(dict(gamma=fs['gamma'], gamma_sat=fs.get('gamma_sat'), phi=fs['phi'], c=fs.get('c') or 0.), None))
    else:
        avisos.append('Solo de fundação sem parâmetros: o modelo prolonga o aterro abaixo da base. Informe os parâmetros ou confira a hipótese.')
    gc = float(segment['materials']['concrete_weight'])
    sec = dict(terreno=pts, camadas=camadas, blocos=[dict(pontos=list(p['pontos']), gamma=gc) for p in S.poligonos_concreto(sc).values()])
    zw = so.get('water_level')
    if zw is not None:
        zw = float(zw)
        fr = min(zw, hf)
        sec['na'] = [(x0, fr), (a, fr), (a, zw), (x1, zw)]
    if float(so.get('q') or 0.) > 0.:
        sec['cargas'] = [dict(x1=xf, x2=x1, q=float(so['q']))]
    fu = segment.get('foundation') or {}
    if fu.get('type') != 'direct' and fu.get('piles'):
        pl = fu['piles']
        comp = float(pl['length'])
        cap = pl.get('horizontal')
        if cap is None:
            avisos.append('Capacidade horizontal das estacas não informada: sem força nas superfícies internas, a favor da segurança.')
        refs = []
        for x, esp in ((pl['x_front'], pl.get('spacing_front') or pl['spacing']), (pl['x_back'], pl.get('spacing_back') or pl['spacing'])):
            refs.append(dict(x=float(x), z_topo=0., z_pe=-comp, V_max=0. if cap is None else float(cap) / float(esp), reacao=None))
        sec['reforcos'] = refs
    return dict(secao=sec, avisos=avisos, z_min=None)


def modelo_trecho(project, i):
    """Seção do trecho i, como está no projeto validado."""
    seg = project['segments'][i]
    if seg.get('typology') != 'CORTINA':
        return modelo_muro(seg)
    z = V.pe_envoltoria_fases(project, i)
    if z is not None:
        z_pe = float(z['z_pe'])
    else:
        z_pe = V.pe_trecho(project, i)
    if z_pe is None:
        raise ValueError(f"Trecho {seg.get('name', i + 1)}: sem pé da cortina; a ficha não tem solução.")
    v, s = None, None
    try:
        an = V.analisar_cortina(project, i)
        s = an['base'].get('s')
        v = CC.cortante_trecho(seg, esf=an['base'].get('esforcos')).get('VRd3')
    except (ValueError, KeyError, TypeError):
        pass
    return modelo_cortina(seg, z_pe, v, s)


def assinatura(project, i):
    """Identifica as entradas de um resultado: o trecho inteiro, sem a ordem das chaves. Muda quando o projeto muda (página: "Desatualizado")."""
    return hashlib.sha256(json.dumps(project['segments'][i], sort_keys=True, default=str).encode('utf-8')).hexdigest()


def modelo_estabilidade(project, i):
    """A seção que a página verifica: a do trecho ou a do talude livre, com fenda e terreno rompido do bloco `estabilidade`. Devolve dict(secao, avisos, z_min, n, origem)."""
    e = P.estabilidade_trecho(project['segments'][i])
    if e['origem'] == 'livre':
        sec = dict(terreno=[tuple(p) for p in e['terreno']], camadas=[])
        for k in e['camadas']:
            c = dict(base=None if k.get('base') is None else [tuple(p) for p in k['base']], gamma=k['gamma'], phi=k['phi'], c=k['c'])
            if k.get('gamma_sat') is not None:
                c['gamma_sat'] = k['gamma_sat']
            sec['camadas'].append(c)
        if e.get('na'):
            sec['na'] = [tuple(p) for p in e['na']]
        if e.get('q') and e.get('q_x1') is not None and e.get('q_x2') is not None:
            sec['cargas'] = [dict(x1=e['q_x1'], x2=e['q_x2'], q=e['q'])]
        m = dict(secao=sec, avisos=[], z_min=None)
    else:
        m = modelo_trecho(project, i)
    m['grade'] = {k: v for k, v in (e.get('grade') or {}).items() if v is not None} or None
    if e.get('fenda'):
        m['secao']['fenda'] = dict(z=float(e['fenda']), agua=bool(e.get('fenda_agua')))
    if e.get('rompido'):
        m['secao']['rompido'] = True
    m.update(n=int(e['n']), origem=e['origem'])
    return m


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
