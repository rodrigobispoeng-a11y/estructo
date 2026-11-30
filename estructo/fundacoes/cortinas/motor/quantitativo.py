"""Quantitativo do projeto (item 5.4) — cálculo puro, sem Streamlit.

Por trecho e consolidado (a soma dos trechos), para o comprimento L de cada trecho:
- CONCRETO (m³) por peça — base, fuste, dente, ligação de canto (D-22) — dos sólidos de
  `murocalc.geometria3d` (a MESMA geometria da vista 3D e do IFC; meias-esquadrias e concreto de
  ligação incluídos). Barbacãs e tubo não são descontados do concreto (a favor da segurança);
  sobreposição de trechos não vizinhos não é descontada (D-27) e vira pendência;
- FÔRMA (m²) = área do concreto em contato com a fôrma, calculada sobre as faces dos mesmos
  sólidos (D-47): contam as faces LATERAIS (inclinadas 45° ou mais em relação à horizontal) —
  as duas faces do fuste, as bordas da base, as do dente e as cabeceiras (extremidades de ponta) —
  e NÃO contam (a) o topo do fuste, o topo da base e o fundo da base/dente (faces quase
  horizontais: concretadas contra o lastro/solo ou acabadas ao ar), nem (b) as faces INTERNAS, isto
  é, a parte de uma face que encosta em face de outro sólido de concreto (plano de meia-esquadria
  entre trechos vizinhos, ligação de canto). Onde há degrau de fundação (D-22) o pedaço do plano
  do canto que sobra sem o vizinho é face de fôrma. Referência de critério: medição de fôrma de
  concreto armado = superfície de concreto em contato com o molde (prática de orçamentação,
  ex.: TCPO; NBR 14931:2004, item 9, sobre fôrmas), com a hipótese de contar as faces do dente
  (concretadas contra o solo) como fôrma (conservadora);
- AÇO por aço (CA-50/CA-60) e Ø (m e kg) de `murocalc.detalhamento.detalhar_projeto`
  (comprimento de corte pelo eixo, massa linear da NBR 7480:2007), com perda opcional
  (`perda`, fração; prática de obra, não normativa). O aço da região de canto NÃO é quantificado
  (D-41) e é listado nas pendências;
- CONCRETO DAS ESTACAS (item 6.3b, fundação em estacas): π·Ø²/4 · L (comprimento da estaca,
  `foundation.piles.length`) × número de estacas do trecho, separado do concreto do bloco/fuste;
  o número de estacas de cada linha sai de `murocalc.estacas.estacas_do_trecho` (regra de
  ponta: uma estaca a `borda` de cada extremidade do trecho, D-57) — sem o comprimento informado, vira
  pendência e o volume fica None;
- DRENAGEM de `murocalc.drenagem3d.geometria_drenagem`: brita e areia (m³), tubo (m), barbacãs
  (un), impermeabilização (m²), manta geocomposta (m² líquida, de transpasse e total; kg);
- TAXAS informativas: kg de aço por m³ de concreto da ESTRUTURA (base/bloco + fuste + dente +
  ligação, `concreto['estrutura']`; as estacas não entram, porque o aço delas não é quantificado)
  e por metro de muro.

- CORTINA DE ESTACAS (item 8.24): o trecho CORTINA NÃO usa a seção de muro guardada (sólidos 3D,
  detalhamento e drenagem do muro); o quantitativo dele vem de `murocalc.cortina.quantitativo`
  (concreto das estacas sem contar duas vezes a sobreposição das secantes, viga, vedação,
  perfuração, aço das posições da cortina e fôrma da viga; D-120 a D-123) e entra no TOTAL. Num
  projeto sem trecho CORTINA nada muda (mesmas chaves e mesmos números).

Fora do escopo (D-48): escavação, reaterro, lastro de concreto magro, escoramento, juntas,
cura e transporte — não são quantificados.

Exportação: `tabelas` (listas de linhas com números), `para_csv` (';' e vírgula decimal, UTF-8 com
BOM, para o Excel pt-BR) e `para_xlsx` (pandas + openpyxl, planilhas Resumo, Por trecho, Aço por
bitola, Drenagem, Pendências e Hipóteses).
"""
from __future__ import annotations

import io
import math
import re

import numpy as np

from estructo.fundacoes.cortinas.motor import detalhamento as DT
from estructo.fundacoes.cortinas.motor import drenagem3d as D3
from estructo.fundacoes.cortinas.motor import estacas as EST
from estructo.fundacoes.cortinas.motor import geometria3d as G
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import detalhamento as CD
from estructo.fundacoes.cortinas.motor.cortina import quantitativo as CQ

PERDA_USUAL = DT.PERDA_USUAL        # +10 % de aço (prática de obra, opcional)
NZ_LIMITE = math.cos(math.radians(45.))     # face com |nz| >= isto é "horizontal": sem fôrma
TOL_PLANO = 1e-6                    # m — coplanaridade de faces de sólidos vizinhos
PECAS = ('base', 'fuste', 'dente', 'ligacao')
ROTULO = dict(base='base', fuste='fuste', dente='dente', ligacao='ligação', contraforte='contraforte')
CASAS = 3                           # casas decimais das tabelas exportadas
ELEMENTO_ROTULO = dict(estaca='estacas', viga='viga', vedacao='tela da vedação')

HIPOTESES = [
    'Concreto: volumes dos sólidos 3D por trecho (meia-esquadria nos cantos e concreto de ligação, '
    'D-22); sem desconto de barbacãs e tubo; sobreposição de trechos não vizinhos não descontada '
    '(D-27).',
    'Fôrma: faces laterais do concreto (≥ 45° da horizontal) menos as faces internas entre '
    'sólidos de concreto; topo do fuste, topo e fundo da base e do dente não contam; faces do '
    'dente contam (D-47).',
    'Aço: comprimento de corte pelo eixo da barra, massa linear da NBR 7480:2007; perda opcional '
    '(+10 % é prática de obra, não normativa); aço da região de canto não quantificado (D-41).',
    'Concreto das estacas (item 6.3b): π·Ø²/4 · comprimento × número de estacas do trecho '
    '(regra de ponta de murocalc.estacas.estacas_da_linha, D-57); sem o comprimento '
    'informado (foundation.piles.length), fica pendente.',
    'Drenagem: sólidos de drenagem3d (brita sem o volume do tubo; tubo e barbacãs pelo prisma de '
    'área equivalente), impermeabilização e manta pelas superfícies do 3D (D-25).',
    'Fora do escopo: escavação, reaterro, lastro de concreto magro, escoramento e juntas (D-48).',
]


def _concreto_estacas(seg, info):
    """Concreto das estacas do trecho (m³, item 6.3b): π·Ø²/4 · comprimento × (n_frente +
    n_tardoz); n de cada linha por `murocalc.estacas.estacas_do_trecho` (regra de ponta
    com borda mínima, cada linha limitada às esquadrias do canto e compatibilizada com o vizinho
    por `detalhamento.estacas_projeto`, cada linha com o seu espaçamento — D-57). Devolve (volume [None sem o comprimento informado], info [None sem estacas])."""
    if info is None:
        return 0., None
    est = info['est']
    tr = info['res']
    n_front, n_back = tr['frente']['n'], tr['tardoz']['n']
    info = dict(diametro=est['diametro'], comprimento=est['comprimento'], n_front=n_front,
                n_back=n_back, n_total=n_front + n_back)
    if est['comprimento'] is None:
        return None, info
    vol = math.pi * est['diametro'] ** 2 / 4. * est['comprimento'] * (n_front + n_back)
    info['volume'] = vol
    return vol, info


# ============================================================================= fôrma
def _faces_laterais(solidos):
    """Faces de fôrma candidatas: [{'s': índice do sólido, 'pts' (n×3), 'n' (normal unitária para
    fora), 'd' (n·p), 'area'}], só as não horizontais (|nz| < cos 45°)."""
    out = []
    for si, s in enumerate(solidos):
        v = np.asarray(s['vertices'], float)
        for f in s['faces']:
            pts = v[list(f)]
            nw = np.zeros(3)
            for k in range(len(pts)):
                nw += np.cross(pts[k], pts[(k + 1) % len(pts)])       # vetor de área (Newell)
            area = float(np.linalg.norm(nw) / 2.0)
            if area < 1e-12:
                continue
            n = nw / (2.0 * area)
            if abs(n[2]) >= NZ_LIMITE:
                continue
            out.append(dict(s=si, pts=pts, n=n, d=float(n @ pts[0]), area=area))
    return out


def _projetar(pts, n):
    """Pontos 3D de uma face de normal n no plano (u, v), com u = z × n e v = n × u
    (u × v = n: anti-horário visto de fora, para uma face orientada para fora)."""
    u = np.cross([0., 0., 1.], n)
    u /= np.linalg.norm(u)
    v = np.cross(n, u)
    return [(float(p @ u), float(p @ v)) for p in pts]


def area_forma_solidos(solidos):
    """Área de fôrma (m²) de cada sólido da lista: faces laterais menos a parte de cada face que
    coincide (mesmo plano, normais opostas) com face de OUTRO sólido de concreto (D-47).
    Devolve uma lista de floats, na ordem de `solidos`."""
    faces = _faces_laterais(solidos)
    caixas = []
    for s in solidos:
        v = np.asarray(s['vertices'], float)
        caixas.append((v.min(axis=0) - TOL_PLANO, v.max(axis=0) + TOL_PLANO))
    livre = [f['area'] for f in faces]
    for a in range(len(faces)):
        fa = faces[a]
        for b in range(a + 1, len(faces)):
            fb = faces[b]
            if fa['s'] == fb['s']:
                continue
            ca, cb = caixas[fa['s']], caixas[fb['s']]
            if np.any(ca[1] < cb[0]) or np.any(cb[1] < ca[0]):
                continue
            if np.linalg.norm(fa['n'] + fb['n']) > 1e-6 or abs(fa['d'] + fb['d']) > TOL_PLANO:
                continue                          # não são o mesmo plano com normais opostas
            pa = _projetar(fa['pts'], fa['n'])
            pb = _projetar(fb['pts'], fa['n'])[::-1]       # b visto do lado de a (anti-horário)
            ov = G.area_intersecao_convexos(pa, pb)
            livre[a] -= ov
            livre[b] -= ov
    out = [0.0] * len(solidos)
    for f, a in zip(faces, livre):
        out[f['s']] += max(a, 0.0)
    return out


# ============================================================================= quantitativo
def _linha_peca(solidos, valores, n):
    """Soma `valores` por trecho e peça ('ligacao' = peças de canto, vertice != None)."""
    acc = [{p: 0.0 for p in PECAS} for _ in range(n)]
    for s, val in zip(solidos, valores):
        ch = 'ligacao' if s['vertice'] is not None else s['peca']
        acc[s['trecho']][ch] = acc[s['trecho']].get(ch, 0.) + val      # 'contraforte' só existe com contrafortes: muro sem eles, idêntico
    for a in acc:
        a['total'] = sum(a.values())
    return acc


def _aco(resumo, perda):
    linhas = [dict(aco=r['aco'], phi=r['phi'], comprimento=r['comprimento'],
                   massa_linear=r['massa_linear'], massa=r['massa'],
                   massa_com_perda=r['massa'] * (1. + perda)) for r in resumo]
    return dict(linhas=linhas, quantificado=True, motivo=None,
                comprimento=sum(r['comprimento'] for r in linhas),
                massa=sum(r['massa'] for r in linhas),
                massa_com_perda=sum(r['massa_com_perda'] for r in linhas))


def _sem_aco(motivo):
    return dict(linhas=[], comprimento=None, massa=None, massa_com_perda=None,
                quantificado=False, motivo=motivo)


def _soma_aco(trechos, perda):
    acc = {}
    for t in trechos:
        for r in t['aco']['linhas']:
            c, m = acc.get((r['aco'], r['phi']), (0., 0.))
            acc[(r['aco'], r['phi'])] = (c + r['comprimento'], m + r['massa'])
    resumo = [dict(aco=a, phi=f, comprimento=c, massa=m, massa_linear=DT.massa_linear(f))
              for (a, f), (c, m) in sorted(acc.items())]
    return _aco(resumo, perda)


def _taxas(aco_kg, concreto, comprimento):
    if aco_kg is None:
        return None, None
    return (aco_kg / concreto if concreto > 0 else None,
            aco_kg / comprimento if comprimento > 0 else None)


CHAVES_DREN = ('brita', 'areia', 'comprimento_tubo', 'barbacas', 'impermeabilizacao',
               'manta_m2_liquida', 'manta_m2_transpasse', 'manta_m2', 'manta_kg')


def _detalhar(project):
    """Detalha trecho a trecho (como `detalhar_projeto`); o trecho cujo dimensionamento falha
    (ValueError, ex.: γsat ausente, D-13) fica com None em `trechos[i]` e o motivo em `falhas[i]`:
    o aço dele NÃO é quantificado e os demais seguem."""
    trechos, falhas = [], {}
    est = DT.estacas_projeto(project)
    for i, seg in enumerate(project['segments']):
        if seg.get('typology') == 'CORTINA':       # item 8.24: quantitativo próprio da cortina
            trechos.append(None)
            continue
        try:
            trechos.append(DT.trecho_do_projeto(project, i, est))
        except ValueError as e:
            trechos.append(None)
            falhas[i] = str(e)
    return dict(trechos=trechos, falhas=falhas, cantos=DT.pendencias_cantos(project))


def quantitativo(project, perda=0.0, detalhe=None, geo=None, dren=None):
    """Quantitativo do projeto validado (`project.validate`). `perda` (fração, ex.: PERDA_USUAL)
    só afeta as massas "com perda". `detalhe`, `geo` e `dren` (resultados de `detalhar_projeto`,
    `geometria_projeto` e `geometria_drenagem` do mesmo projeto) evitam recalcular.

    {'perda', 'trechos': [...], 'total': {...}, 'pendencias': [{'tipo', 'ref', 'texto'}],
     'hipoteses': [...]}. Cada trecho: nome, tipologia, comprimento (m), concreto {base, fuste,
    dente, ligacao, estacas (m³, item 6.3b; None sem o comprimento informado), total} (m³,
    inclui as estacas), forma {idem, sem estacas} (m²), aco {linhas [{aco, phi, comprimento,
    massa_linear, massa, massa_com_perda}], comprimento, massa, massa_com_perda}, taxa_aco
    (kg/m³), taxa_aco_m (kg/m), drenagem {brita, areia, tubo_phi (mm), comprimento_tubo,
    barbacas, impermeabilizacao, manta_m2_liquida, manta_m2_transpasse, manta_m2, manta_kg},
    estacas (None sem fundação em estacas; senão {diametro, comprimento, n_front, n_back,
    n_total, volume}). O total tem as mesmas chaves (comprimento = soma dos L), com o aço
    somado por aço/Ø."""
    geo = geo or G.geometria_projeto(project)
    det = detalhe or _detalhar(project)
    estacas = DT.estacas_projeto(project)
    dren = dren or D3.geometria_drenagem(project)
    segs = project['segments']
    n = len(segs)
    forma_s = area_forma_solidos(geo['solidos'])
    forma = _linha_peca(geo['solidos'], forma_s, n)
    cortinas = [i for i, s in enumerate(segs) if s.get('typology') == 'CORTINA']
    cq = CQ.quantitativo_projeto(project, perda) if cortinas else None   # item 8.24
    trechos = []
    for i, s in enumerate(segs):
        if i in cortinas:
            trechos.append(_trecho_cortina(s, cq['trechos'][i], perda))
            continue
        v = geo['volumes'][i]
        conc = {p: v[p] for p in PECAS}
        if v.get('contraforte'):
            conc['contraforte'] = v['contraforte']
        L = P.comprimento_trecho(project, i)
        vol_est, info_est = _concreto_estacas(s, estacas[i])
        conc['estacas'] = vol_est
        conc['estrutura'] = v['total']          # base/bloco + fuste + dente + ligação, sem estacas
        conc['total'] = v['total'] + (vol_est or 0.)
        dt = det['trechos'][i]
        aco = _aco(dt['resumo'], perda) if dt is not None else _sem_aco(det['falhas'][i])
        r = dren['resumo'][i]
        bd = s['drainage']['bottom_drain']
        dr = {k: r[k] for k in CHAVES_DREN}
        dr['tubo_phi'] = bd['pipe_diameter'] * 1000. if bd.get('enabled') else None
        kv, km = _taxas(aco['massa'], conc['estrutura'], L)
        trechos.append(dict(nome=s['name'], tipologia=s['typology'], comprimento=L, concreto=conc,
                            forma=forma[i], aco=aco, taxa_aco=kv, taxa_aco_m=km, drenagem=dr,
                            estacas=info_est))
        if (s['section'].get('contrafortes') or {}).get('enabled'):
            from estructo.fundacoes.cortinas.motor import contrafortes as _CF
            trechos[-1]['contrafortes'] = _CF.quantidades(s, L)
    conc = {p: sum(t['concreto'][p] for t in trechos) for p in PECAS + ('total', 'estrutura')}
    conc['estacas'] = (None if any(t['concreto']['estacas'] is None for t in trechos) else
                       sum(t['concreto']['estacas'] for t in trechos))
    fo = {p: sum(t['forma'][p] for t in trechos) for p in PECAS + ('total',)}
    if any('contraforte' in t['concreto'] for t in trechos):
        conc['contraforte'] = sum(t['concreto'].get('contraforte', 0.) for t in trechos)
        fo['contraforte'] = sum(t['forma'].get('contraforte', 0.) for t in trechos)
    if cortinas:                                # chaves novas só quando há cortina (muro idêntico)
        for k in ('viga', 'vedacao', 'longarina'):
            conc[k] = sum(t['concreto'].get(k, 0.) for t in trechos)
        fo['viga'] = sum(t['forma'].get('viga', 0.) for t in trechos)
    aco = _soma_aco([t for t in trechos if t['aco']['quantificado']], perda)
    nq = [t['nome'] for t in trechos if not t['aco']['quantificado']]
    aco['parcial'] = bool(nq)
    aco['trechos_sem_aco'] = nq
    if nq and len(nq) == len(trechos):
        aco.update(massa=None, massa_com_perda=None, comprimento=None)
    L = sum(t['comprimento'] for t in trechos)
    dr = {k: sum(t['drenagem'][k] for t in trechos) for k in CHAVES_DREN}
    phis = {t['drenagem']['tubo_phi'] for t in trechos if t['drenagem']['tubo_phi'] is not None}
    dr['tubo_phi'] = phis.pop() if len(phis) == 1 else None
    kv, km = (None, None) if nq else _taxas(aco['massa'], conc['estrutura'] - conc.get('longarina', 0.), L)
    total = dict(nome='TOTAL', tipologia='', comprimento=L, concreto=conc, forma=fo, aco=aco,
                 taxa_aco=kv, taxa_aco_m=km, drenagem=dr)
    if cortinas:
        total['perfuracao'] = sum(t.get('perfuracao') or 0. for t in trechos)
        total['cortina'] = cq['total']
        total['tirantes'] = cq['total']['tirantes']
    pend = pendencias(project, geo, det, dren, cortinas)
    cfs = [t['contrafortes'] for t in trechos if t.get('contrafortes')]
    if cfs:
        total['contrafortes'] = {k: sum(c[k] for c in cfs) for k in ('n', 'volume', 'forma')}
    if cortinas:
        pend += _pendencias_cortina(cq)
    for i, motivo in det['falhas'].items():
        pend.insert(0, dict(tipo='Aço não quantificado', ref='D-49',
                            texto=f"Aço do trecho {segs[i]['name']} não quantificado: {motivo}"))
    if nq:
        pend.insert(0, dict(tipo='Aço PARCIAL', ref='D-49',
                            texto='O total de aço soma só os trechos quantificados (faltam '
                                  + ', '.join(nq) + '); taxa de aço não calculada.'))
    for t in trechos:
        if t['estacas'] is not None and t['estacas']['comprimento'] is None:
            pend.insert(0, dict(tipo='Concreto das estacas não quantificado', ref='D-57',
                                texto=f"{t['nome']}: comprimento da estaca não informado "
                                      '(foundation.piles.length) — o concreto das estacas desse '
                                      'trecho não entra no total.'))
    out = dict(perda=perda, trechos=trechos, total=total, pendencias=pend, hipoteses=list(HIPOTESES))
    if cortinas:
        out['hipoteses_cortina'] = list(CQ.HIPOTESES) + list(CD.HIPOTESES)
    return out


# ============================================================================= cortina (item 8.24)
def _trecho_cortina(seg, q, perda):
    """Registro do trecho CORTINA no formato dos trechos do quantitativo (chaves a mais: `perfuracao`,
    `cortina` = o quantitativo completo do trecho, `concreto['viga'|'vedacao']`, `forma['viga']`).
    As peças do muro (base, fuste, dente, ligação), a drenagem e as estacas da fundação do muro
    ficam zeradas: a seção de muro guardada no trecho não vale para a cortina (D-123)."""
    zero = {p: 0. for p in PECAS}
    dr = {k: 0. for k in CHAVES_DREN}
    dr['tubo_phi'] = None
    if not q['quantificado']:
        conc = dict(zero, estacas=None, viga=0., vedacao=0., estrutura=0., total=0.)
        return dict(nome=q['nome'], tipologia='CORTINA', comprimento=q['comprimento'], concreto=conc,
                    forma=dict(zero, viga=0., total=0.), aco=_sem_aco(q['motivo']), taxa_aco=None,
                    taxa_aco_m=None, drenagem=dr, estacas=None, perfuracao=None, cortina=q)
    c = q['concreto']
    conc = dict(zero, estacas=c['estacas'], viga=c['viga'], vedacao=c['vedacao'], longarina=c['longarina'],
                estrutura=c['total'], total=c['total'])
    aco = _aco(q['aco']['linhas'], perda)
    kv, km = _taxas(aco['massa'], conc['estrutura'] - c['longarina'], q['comprimento'])      # a longarina não tem aço quantificado
    return dict(nome=q['nome'], tipologia='CORTINA', comprimento=q['comprimento'], concreto=conc,
                forma=dict(zero, viga=q['forma']['viga'], total=q['forma']['total']), aco=aco,
                taxa_aco=kv, taxa_aco_m=km, drenagem=dr, estacas=None, perfuracao=q['perfuracao'],
                cortina=q)


def _pendencias_cortina(cq):
    out = []
    for q in cq['trechos'].values():
        if not q['quantificado']:
            out.append(dict(tipo='Cortina não quantificada', ref='D-120',
                            texto=f"{q['nome']}: {q['motivo']} — o trecho não entra no total."))
        for a in q['pendencias']:
            out.append(dict(tipo='Cortina — detalhamento', ref='D-124', texto=a))
    for a in cq['ctx']['planta']['avisos']:
        if a.startswith('Encontro'):
            out.append(dict(tipo='Cortina / encontro com muro', ref='D-82',
                            texto=a + ' O aço e o concreto da transição não são quantificados.'))
    if any(len(e['trechos']) > 1 for e in cq['ctx']['planta']['estacas']):   # canto entre cortinas
        out.append(dict(tipo='Cortina — cantos da viga', ref='D-122',
                        texto='O aço da viga de coroamento nos cantos entre trechos de cortina não é '
                              'detalhado (barras retas por trecho, com cobrimento nas pontas); '
                              'detalhar o canto à parte.'))
    out.append(dict(tipo='Cortina — fora do escopo', ref='D-120',
                    texto='Sobreconsumo de concreto das estacas, concreto de arrasamento, lama '
                          'bentonítica, caixa de cabeça e ensaios das estacas não são quantificados.'))
    return out


def pendencias(project, geo, det, dren, cortinas=()):
    """O que o quantitativo NÃO cobre ou cobre com hipótese: [{'tipo', 'ref', 'texto'}].
    `cortinas` = índices dos trechos CORTINA (item 8.24): o que só diz respeito a trechos de cortina
    (canto entre duas cortinas, sobreposição de cortina, avisos da seção de muro guardada) sai
    daqui — a cortina tem as pendências próprias (`_pendencias_cortina`); o canto entre muro e
    cortina continua, porque o concreto de ligação ainda é contado no trecho de muro (D-123)."""
    out = []
    cort = set(cortinas)
    nomes_c = [project['segments'][i]['name'] for i in cort]
    nomes_m = [s['name'] for i, s in enumerate(project['segments']) if i not in cort]

    def so_cortina(texto):
        cita = lambda n: re.search(rf'(?<![\w]){re.escape(n)}(?![\w])', texto)
        return any(cita(n) for n in nomes_c) and not any(cita(n) for n in nomes_m)

    for c in det['cantos']:                                         # D-41: aço do canto
        if cort and set(c['trechos']) <= cort:
            continue
        out.append(dict(tipo='Aço do canto', ref='D-41', texto=c['texto']))
    for t in (t for t in det['trechos'] if t is not None):          # ancoragem etc. (4.7)
        for a in t['pendencias']:
            out.append(dict(tipo='Detalhamento', ref='D-36', texto=f"{t['trecho']}: {a}"))
    for s in geo['sobreposicoes']:                                  # D-27
        if cort & set(s['trechos']):
            continue                                                # seção de muro guardada na cortina
        out.append(dict(tipo='Sobreposição', ref='D-27', texto=G.texto_sobreposicao(s)))
    for a in geo['avisos']:
        if 'sobrepõem' in a or (cort and so_cortina(a)):
            continue                                                # já listado acima / só cortina
        out.append(dict(tipo='Concreto / cantos', ref='D-22', texto=a))
    for a in dren['avisos']:
        if cort and so_cortina(a):
            continue
        out.append(dict(tipo='Drenagem', ref='D-25', texto=a))
    for i, s in enumerate(project['segments']):
        if i in cort:
            continue
        g = s['drainage'].get('geotextile') or {}
        if g.get('enabled') and not g.get('weight_gm2'):
            out.append(dict(tipo='Dados faltantes', ref='D-25',
                            texto=f'{s["name"]}: gramatura da manta não informada — massa da '
                                  f'manta (kg) não quantificada.'))
    out.append(dict(tipo='Fora do escopo', ref='D-48',
                    texto='Escavação, reaterro, lastro, escoramento e juntas não são quantificados.'))
    return out


# ============================================================================= exportação
def _r(x, casas=CASAS):
    return None if x is None else round(float(x), casas)


def _situacao(t):
    if not t['aco']['quantificado']:
        return 'NÃO QUANTIFICADO'
    if t['aco'].get('parcial'):
        return 'PARCIAL (falta: ' + ', '.join(t['aco']['trechos_sem_aco']) + ')'
    return 'quantificado'


def tabelas(q):
    """Tabelas da exportação: {nome da planilha: [linha (dict colunas → valor), ...]}, números
    em unidades do SI/prática de obra, arredondados a 3 casas. Colunas já com as unidades."""
    tot = q['total']
    resumo = [
        ('Comprimento total dos trechos', tot['comprimento'], 'm'),
        ('Concreto', tot['concreto']['total'], 'm³'),
        ('Concreto das estacas (incluído no total acima)', tot['concreto']['estacas'], 'm³'),
        ('Fôrma', tot['forma']['total'], 'm²'),
        ('Aço' + (' (PARCIAL: só os trechos quantificados)' if tot['aco']['parcial'] else ''),
         tot['aco']['massa'], 'kg'),
        (f'Aço com perda de {q["perda"] * 100:.0f} %', tot['aco']['massa_com_perda'], 'kg'),
        ('Taxa de aço (sobre o concreto da estrutura, sem as estacas)', tot['taxa_aco'], 'kg/m³'),
        ('Taxa de aço por metro de muro', tot['taxa_aco_m'], 'kg/m'),
        ('Brita', tot['drenagem']['brita'], 'm³'),
        ('Areia', tot['drenagem']['areia'], 'm³'),
        ('Tubo de drenagem', tot['drenagem']['comprimento_tubo'], 'm'),
        ('Barbacãs', tot['drenagem']['barbacas'], 'un'),
        ('Impermeabilização', tot['drenagem']['impermeabilizacao'], 'm²'),
        ('Manta líquida', tot['drenagem']['manta_m2_liquida'], 'm²'),
        ('Manta de transpasse', tot['drenagem']['manta_m2_transpasse'], 'm²'),
        ('Manta total', tot['drenagem']['manta_m2'], 'm²'),
        ('Manta', tot['drenagem']['manta_kg'], 'kg'),
    ]
    cort = [t for t in q['trechos'] if t.get('cortina')]
    if cort:                                   # item 8.24: linhas da cortina (só com trecho CORTINA)
        i = next(k for k, (a, _, _) in enumerate(resumo) if a.startswith('Concreto das estacas')) + 1
        resumo[i:i] = [
            ('Concreto da viga de coroamento (incluído no total acima)', tot['concreto']['viga'], 'm³'),
            ('Concreto da vedação (incluído no total acima)', tot['concreto']['vedacao'], 'm³'),
            ('Perfuração das estacas da cortina', tot['perfuracao'], 'm'),
            *([('Tirantes', tot['tirantes']['n'], 'un'), ('Tirantes: comprimento e perfuração', tot['tirantes']['comprimento'], 'm'), ('Tirantes: aço (fora da taxa de aço)', tot['tirantes']['massa'], 'kg'),
               ('Concreto das longarinas (incluído no total acima)', tot['concreto']['longarina'], 'm³')] if tot.get('tirantes', {}).get('n') else []),
            ('Fôrma da viga de coroamento (incluída na fôrma acima)', tot['forma']['viga'], 'm²')]
        resumo = [(('Taxa de aço (sobre o concreto da estrutura; nos trechos de cortina, com as estacas)'
                    if a.startswith('Taxa de aço (sobre') else a), b, c) for a, b, c in resumo]
    if tot.get('contrafortes'):
        cf_ = tot['contrafortes']
        resumo += [('Contrafortes', cf_['n'], 'un')]
    out = {'Resumo': [dict(Item=a, Valor=_r(b), Unidade=c) for a, b, c in resumo]}
    out['Por trecho'] = [{
        'Trecho': t['nome'], 'Tipologia': t['tipologia'], 'L (m)': _r(t['comprimento']),
        **{f'Concreto {ROTULO[p]} (m³)': _r(t['concreto'].get(p, 0.)) for p in PECAS + (('contraforte',) if 'contraforte' in tot['concreto'] else ())},
        'Concreto estacas (m³)': _r(t['concreto']['estacas']),
        'Concreto total (m³)': _r(t['concreto']['total']),
        **{f'Fôrma {ROTULO[p]} (m²)': _r(t['forma'].get(p, 0.)) for p in PECAS + (('contraforte',) if 'contraforte' in tot['forma'] else ())},
        'Fôrma total (m²)': _r(t['forma']['total']),
        'Situação do aço': _situacao(t),
        'Aço (kg)': _r(t['aco']['massa']), 'Aço com perda (kg)': _r(t['aco']['massa_com_perda']),
        'Taxa (kg/m³)': _r(t['taxa_aco']), 'Taxa (kg/m)': _r(t['taxa_aco_m']),
        **({'Concreto viga (m³)': _r(t['concreto'].get('viga')),
            'Concreto vedação (m³)': _r(t['concreto'].get('vedacao')),
            'Fôrma viga (m²)': _r(t['forma'].get('viga')),
            'Perfuração (m)': _r(t.get('perfuracao'))} if cort else {}),
    } for t in q['trechos'] + [tot]]
    aco = []
    for t in q['trechos'] + [tot]:
        for r in t['aco']['linhas']:
            aco.append({'Trecho': t['nome'], 'Aço': r['aco'], 'Ø (mm)': _r(r['phi'], 1),
                        'Comprimento (m)': _r(r['comprimento']),
                        'Massa linear (kg/m)': _r(r['massa_linear']), 'Massa (kg)': _r(r['massa']),
                        'Massa com perda (kg)': _r(r['massa_com_perda'])})
    out['Aço por bitola'] = aco
    out['Drenagem'] = [{
        'Trecho': t['nome'], 'Brita (m³)': _r(t['drenagem']['brita']),
        'Areia (m³)': _r(t['drenagem']['areia']), 'Tubo Ø (mm)': _r(t['drenagem']['tubo_phi'], 1),
        'Tubo (m)': _r(t['drenagem']['comprimento_tubo']), 'Barbacãs (un)': t['drenagem']['barbacas'],
        'Impermeabilização (m²)': _r(t['drenagem']['impermeabilizacao']),
        'Manta líquida (m²)': _r(t['drenagem']['manta_m2_liquida']),
        'Manta transpasse (m²)': _r(t['drenagem']['manta_m2_transpasse']),
        'Manta total (m²)': _r(t['drenagem']['manta_m2']), 'Manta (kg)': _r(t['drenagem']['manta_kg']),
    } for t in q['trechos'] + [tot] if t.get('tipologia') != 'CORTINA']
    if cort:
        out.update(_tabelas_cortina(q, cort))
    out['Pendências'] = [dict(Tipo=p['tipo'], Ref=p['ref'], Descrição=p['texto'])
                         for p in q['pendencias']]
    out['Hipóteses'] = [dict(Nº=k + 1, Hipótese=h) for k, h in enumerate(q['hipoteses'])]
    return out


def _tabelas_cortina(q, cort):
    """Planilhas da cortina (item 8.24): 'Cortina por trecho' (estacas, perfuração, concreto, fôrma
    e aço de cada trecho e o TOTAL) e 'Cortina posições' (tabela de aço N1… de cada trecho)."""
    lin = []
    for t in cort:
        c = t['cortina']
        if not c['quantificado']:
            lin.append({'Trecho': t['nome'], 'Tipo': c['tipo'], 'L (m)': _r(t['comprimento']),
                        'Situação': 'NÃO QUANTIFICADO: ' + str(c['motivo'])})
            continue
        e = c['estacas']
        lin.append({
            'Trecho': t['nome'], 'Tipo': c['tipo'], 'L (m)': _r(t['comprimento']),
            'Estacas (un)': e['n'], 'Armadas (un)': e['n_armadas'], 'D (m)': _r(e['D']),
            'Comprimento da estaca (m)': _r(e['comprimento']),
            'Perfuração (m)': _r(c['perfuracao']),
            'Cilindros (m³)': _r(e['volume_cilindros']), 'Lentes de interseção (m³)': _r(e['volume_lentes']),
            'Concreto estacas (m³)': _r(c['concreto']['estacas']),
            'Concreto viga (m³)': _r(c['concreto']['viga']),
            'Concreto vedação (m³)': _r(c['concreto']['vedacao']),
            'Concreto longarina (m³)': _r(c['concreto']['longarina']),
            'Concreto total (m³)': _r(c['concreto']['total']), 'Fôrma viga (m²)': _r(c['forma']['viga']), 'Fôrma longarina (m²)': _r(c['forma']['longarina']),
            'Tirantes (un)': c['tirantes']['n'], 'Tirantes (m)': _r(c['tirantes']['comprimento']), 'Aço dos tirantes (kg)': _r(c['tirantes']['massa']),
            **{f'Aço {ELEMENTO_ROTULO[k]} (kg)': _r(c['aco']['por_elemento'].get(k, {}).get('massa', 0.))
               for k in CD.ELEMENTOS},
            'Aço (kg)': _r(c['aco']['massa']), 'Aço com perda (kg)': _r(c['aco']['massa_com_perda']),
            'Situação': 'quantificado'})
    ct = q['total']['cortina']
    lin.append({'Trecho': 'TOTAL', 'L (m)': _r(ct['comprimento']), 'Estacas (un)': ct['n_estacas'],
                'Perfuração (m)': _r(ct['perfuracao']),
                'Concreto estacas (m³)': _r(ct['concreto']['estacas']),
                'Concreto viga (m³)': _r(ct['concreto']['viga']),
                'Concreto vedação (m³)': _r(ct['concreto']['vedacao']),
                'Concreto longarina (m³)': _r(ct['concreto']['longarina']),
                'Concreto total (m³)': _r(ct['concreto']['total']),
                'Fôrma viga (m²)': _r(ct['forma']['viga']), 'Fôrma longarina (m²)': _r(ct['forma']['longarina']),
                'Tirantes (un)': ct['tirantes']['n'], 'Tirantes (m)': _r(ct['tirantes']['comprimento']), 'Aço dos tirantes (kg)': _r(ct['tirantes']['massa']),
                **{f'Aço {ELEMENTO_ROTULO[k]} (kg)': _r(ct['aco']['por_elemento'].get(k, {}).get('massa', 0.))
                   for k in CD.ELEMENTOS},
                'Aço (kg)': _r(ct['aco']['massa']), 'Aço com perda (kg)': _r(ct['aco']['massa_com_perda']),
                'Situação': 'PARCIAL (falta: ' + ', '.join(ct['trechos_sem_quantificacao']) + ')'
                if ct['parcial'] else 'quantificado'})
    pos = []
    for t in cort:
        for p in t['cortina']['posicoes']:
            pos.append({'Trecho': t['nome'], 'Posição': p['N'], 'Elemento': ELEMENTO_ROTULO[p['elemento']],
                        'Descrição': p['descricao'], 'Aço': p['aco'], 'Ø (mm)': _r(p['phi'], 1),
                        'Quantidade (un)': p['quantidade'], 'C unitário (cm)': _r(p['unit_cm'], 1),
                        'Comprimento total (m)': _r(p['total_cm'] / 100.),
                        'Massa (kg)': _r(p['total_cm'] / 100. * DT.massa_linear(p['phi']))})
    chaves = list(dict.fromkeys(k for l in lin for k in l))     # mesmas colunas em todas as linhas
    lin = [{k: l.get(k) for k in chaves} for l in lin]
    return {'Cortina por trecho': lin, 'Cortina posições': pos}


def dataframe(q, nome):
    import pandas as pd
    return pd.DataFrame(tabelas(q)[nome])


def para_csv(q, nome='Por trecho'):
    """CSV de uma tabela (`tabelas(q)`): separador ';', vírgula decimal, UTF-8 com BOM (abre
    direto no Excel pt-BR). Devolve bytes."""
    df = dataframe(q, nome)
    texto = df.to_csv(sep=';', decimal=',', index=False, lineterminator=chr(13) + chr(10))
    return texto.encode('utf-8-sig')


def xlsx_disponivel():
    try:
        import openpyxl  # noqa: F401
        return True
    except ImportError:
        return False


def para_xlsx(q):
    """Pasta de trabalho XLSX (bytes) com as planilhas de `tabelas(q)`; requer `openpyxl`
    (`xlsx_disponivel`). Larguras de coluna ajustadas, cabeçalho em negrito, números como
    números."""
    import pandas as pd
    from openpyxl.styles import Font
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine='openpyxl') as w:
        for nome, linhas in tabelas(q).items():
            df = pd.DataFrame(linhas)
            df.to_excel(w, sheet_name=nome, index=False)
            ws = w.sheets[nome]
            for c in ws[1]:
                c.font = Font(bold=True)
            for col in ws.columns:
                larg = max(len(str(c.value)) if c.value is not None else 0 for c in col)
                ws.column_dimensions[col[0].column_letter].width = min(max(10, larg + 2), 110)
    return buf.getvalue()
