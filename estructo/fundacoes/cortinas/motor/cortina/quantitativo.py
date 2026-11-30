"""Quantitativo da cortina de estacas (item 8.24) — cálculo puro, sem Streamlit. m, m², m³, kg.

Por trecho CORTINA (para o comprimento L do trecho) e consolidado no projeto. Lê o projeto e a
ficha adotada (`detalhamento.contexto`, a mesma de `verificacao.calcular_base`); nenhuma fórmula de
cálculo nova (D-120 a D-122, docs/DUVIDAS.md):

- CONCRETO DAS ESTACAS (m³) = Σ π·D²/4 · L_estaca − Σ (área da lente de interseção das estacas
  vizinhas · menor L dos dois), SEM CONTAR DUAS VEZES a sobreposição das secantes: área da lente de
  dois círculos de raios r1, r2 com centros a d, A = r1²·acos(a1/r1) + r2²·acos(a2/r2) − d·h, com
  a1 = (d² + r1² − r2²)/(2d), a2 = d − a1, h = √(r1² − a1²) (geometria analítica,
  `geometria.area_lente`); para r1 = r2 = r: A = 2r²·acos(d/2r) − (d/2)·√(4r² − d²). A estaca de
  canto comum a dois trechos conta uma vez (no primeiro). L_estaca = ficha adotada + H − profundidade
  do arrasamento (`FichaAdotada.comprimento`); sem sobreconsumo de concreto (D-120);
- CONCRETO DA VIGA (m³) = b·h·Lv (Lv = L + e0 + e1, `detalhamento.extensoes_viga`) e da VEDAÇÃO de
  concreto projetado (m³) = Hw·(e·L − (n − 1)·A_seg), A_seg = segmento circular de flecha e (a parte
  da estaca que entra na espessura da parede rente à face, D-96) — `detalhamento.area_segmento`;
- PERFURAÇÃO (m) = Σ (L_estaca + trecho entre a plataforma, no topo do terreno contido, e o
  arrasamento, que também é perfurado); todas as estacas, inclusive as primárias das secantes;
- AÇO por aço e Ø (m e kg): posições de `detalhamento.detalhar_trecho` (longitudinais e espiral das
  estacas, viga, tela), massa linear da NBR 7480:2007 (Tab. 1; ≈ 0,00617·Ø² kg/m, Ø em mm), perda
  opcional (`perda`, prática de obra, +10 %, não normativa);
- FÔRMA DA VIGA (m²) = 2·h·Lv + b·h por extremidade livre (ponta): faces laterais e cabeceiras; topo e
  fundo não contam — a regra do muro (D-47). A vedação (concreto projetado) e as estacas
  (escavadas, concretadas contra o solo) não têm fôrma.

Estrutura devolvida (`quantitativo_trecho`): nome, comprimento, quantificado, motivo, estacas {n,
n_armadas, n_primarias, D, Dp, comprimento, volume_cilindros, volume_lentes, volume, perfuracao},
viga {b, h, comprimento, volume, forma}, vedacao (None sem vedação) {espessura, altura, volume,
volume_sem_desconto}, concreto {estacas, viga, vedacao, total}, forma {viga, total}, perfuracao,
aco {linhas, comprimento, massa, massa_com_perda, por_elemento}, posicoes (tabela de aço do
trecho), pendencias.
"""
import math

from estructo.fundacoes.cortinas.motor import detalhamento as DT
from estructo.fundacoes.cortinas.motor.cortina import detalhamento as DC
from estructo.fundacoes.cortinas.motor.cortina import geometria as G
from estructo.fundacoes.cortinas.motor.cortina import tirantes as TI

TOL = 1e-9
ELEMENTOS_ROTULO = dict(estaca='Estacas (longitudinais e espiral)', viga='Viga de coroamento',
                        vedacao='Tela da vedação')

HIPOTESES = [
    'Concreto das estacas: π·D²/4 · comprimento (ficha adotada + H − profundidade do arrasamento), '
    'menos a lente de interseção das estacas vizinhas (secantes e estacas que se cortam), sem '
    'sobreconsumo de concreto (D-120).',
    'Perfuração: comprimento da estaca mais o trecho da plataforma (topo do terreno contido) ao '
    'arrasamento, em todas as estacas, inclusive as primárias das secantes (D-120).',
    'Viga: b·h·(L + b/2 em cada ponta); nos cantos entre trechos de cortina o fim avança até a face externa do seguinte, ou até cobrir a estaca de canto, se '
    'ela for mais larga (decisão do engenheiro), e o início recua até a face do anterior; fôrma = faces laterais e cabeceiras, topo e fundo não contam (D-47, D-122).',
    'Vedação de concreto projetado: parede rente à face escavada, do arrasamento ao fim da vedação, '
    'sem fôrma; o volume desconta o segmento de cada estaca que entra na espessura (D-96, D-122).',
    'Aço: posições N1… da cortina (estacas no padrão FundaCalc, D-124): comprimento de corte, massa linear da NBR '
    '7480:2007; aço dos cantos da viga entre trechos não detalhado; perda opcional.',
    'Taxa de aço da cortina sobre todo o concreto do trecho (estacas, viga e vedação), ao contrário '
    'do muro, onde as estacas ficam de fora (D-123).',
    'Tirantes: n = menor inteiro com L/n ≤ espaçamento; comprimento = livre + bulbo, sem a ponta de protensão; aço pela área A_s, 7850 kg/m³, fora da taxa de aço. Longarina em b·h·L, com fôrma lateral e de cabeceira, na linha abaixo da viga; a armadura dela não é detalhada nem quantificada, e o concreto dela fica fora da taxa de aço.',
]


# ============================================================================= fórmulas
def volume_estaca(D, L):
    """π·D²/4 · L (m³): cilindro da estaca de diâmetro D e comprimento L."""
    return math.pi * D * D / 4. * L


def intersecao_planta(Da, Db, d):
    """Área em planta (m²) comum a duas estacas de diâmetros Da, Db com eixos a d: a lente de
    interseção (`geometria.area_lente`); se uma contém a outra (d ≤ |ra − rb|), o círculo menor
    inteiro, π·r_min² (como `geometria.planta_cortina`); 0 sem contato."""
    ra, rb = Da / 2., Db / 2.
    if d >= ra + rb - TOL:
        return 0.
    if d <= abs(ra - rb) + TOL:
        return math.pi * min(ra, rb) ** 2
    return G.area_lente(ra, rb, d)


def _comprimento_estaca(ctx, numero):
    """Comprimento da estaca `numero` (m): da cota do arrasamento do trecho dono ao pé mais fundo
    entre os trechos que a compartilham (D-120)."""
    return ctx['comprimento_estaca'].get(numero)


# ============================================================================= trecho
def quantitativo_trecho(project, i, ctx=None, perda=0., detalhe=None):
    """Quantitativo do trecho CORTINA i (projeto validado). `ctx` = `detalhamento.contexto(project)`
    e `detalhe` = `detalhamento.detalhar_trecho(project, i, ctx)` evitam recalcular."""
    seg = project['segments'][i]
    if seg.get('typology') != 'CORTINA':
        raise ValueError(f'Trecho {seg.get("name", i)}: não é CORTINA.')
    ctx = ctx or DC.contexto(project)
    t = ctx['trechos'][i]
    det = detalhe or DC.detalhar_trecho(project, i, ctx)
    c = seg['cortina']
    L = t['L']
    g = t['geometria']
    base = dict(nome=t['nome'], tipologia='CORTINA', tipo=c['tipo'], comprimento=L,
                quantificado=det['quantificado'], motivo=det.get('motivo'), geometria=g,
                pendencias=list(det['pendencias']))
    if not det['quantificado']:
        zero = dict(estacas=None, viga=None, vedacao=None, concreto=None, forma=None,
                    perfuracao=None, aco=dict(linhas=[], comprimento=None, massa=None,
                                              massa_com_perda=None, por_elemento={}),
                    posicoes=[], taxa_aco=None, taxa_aco_m=None)
        base.update(zero)
        return base
    # ---- estacas: cilindros próprios menos as lentes dos pares vizinhos do trecho
    nums = ctx['planta']['trechos'][i]
    est = ctx['planta']['estacas']
    cil = sum(volume_estaca(e['D'], e['comprimento']) for e in t['estacas'])
    lentes = 0.
    for a, b in zip(nums, nums[1:]):
        ea, eb = est[a - 1], est[b - 1]
        d = math.hypot(ea['x'] - eb['x'], ea['y'] - eb['y'])
        La, Lb = _comprimento_estaca(ctx, a), _comprimento_estaca(ctx, b)
        lentes += intersecao_planta(ea['D'], eb['D'], d) * min(La, Lb)
    vol_est = cil - lentes
    z_cab = t['z_cabeca']
    extra_perf = max(z_cab, 0.)
    perf = sum(e['comprimento'] + extra_perf for e in t['estacas'])
    estacas = dict(n=len(t['estacas']), n_total_trecho=g['n'],
                   n_armadas=sum(e['armada'] for e in t['estacas']),
                   n_primarias=sum(not e['armada'] for e in t['estacas']), D=g['D'], Dp=g['Dp'],
                   comprimento=t['comprimento'], z_cabeca=z_cab, volume_cilindros=cil,
                   volume_lentes=lentes, volume=vol_est, perfuracao=perf,
                   rotulos=[e['rotulo'] for e in t['estacas']])
    # ---- viga
    v = c['viga']
    e0, e1, pontas = DC.extensoes_viga(project, i)
    Lv = L + e0 + e1
    viga = dict(b=v['b'], h=v['h'], comprimento=Lv, e0=e0, e1=e1, pontas=pontas,
                volume=v['b'] * v['h'] * Lv, forma=2. * v['h'] * Lv + v['b'] * v['h'] * pontas)
    # ---- vedação
    Hw = DC.altura_vedacao(seg)
    vedacao = None
    if Hw > TOL:
        ve = c['vedacao']
        esp = ve['espessura']
        seg_a = DC.area_segmento(g['D'] / 2., esp)
        bruto = Hw * esp * L
        vol = Hw * (esp * L - (g['n'] - 1) * seg_a)
        vedacao = dict(espessura=esp, altura=Hw, comprimento=L, area_segmento=seg_a,
                       volume_sem_desconto=bruto, volume=max(vol, 0.))
    tir = TI.pecas_quantitativo(seg, L, g)
    if tir['longarina_volume'] > 0.:
        base['pendencias'].append(f"{t['nome']}: armadura da longarina não detalhada nem quantificada; o aço total sai sem ela.")
    conc = dict(estacas=vol_est, viga=viga['volume'], vedacao=0. if vedacao is None else vedacao['volume'], longarina=tir['longarina_volume'])
    conc['total'] = conc['estacas'] + conc['viga'] + conc['vedacao'] + conc['longarina']
    forma = dict(viga=viga['forma'], longarina=tir['longarina_forma'], total=viga['forma'] + tir['longarina_forma'])
    # ---- aço
    por_el = {}
    for p in det['posicoes']:
        cc, mm = por_el.get(p['elemento'], (0., 0.))
        por_el[p['elemento']] = (cc + p['comprimento_total'], mm + p['massa'])
    linhas = [dict(aco=r['aco'], phi=r['phi'], comprimento=r['comprimento'],
                   massa_linear=r['massa_linear'], massa=r['massa'],
                   massa_com_perda=r['massa'] * (1. + perda)) for r in det['resumo']]
    massa = sum(r['massa'] for r in linhas)
    aco = dict(linhas=linhas, comprimento=sum(r['comprimento'] for r in linhas), massa=massa,
               massa_com_perda=massa * (1. + perda),
               por_elemento={k: dict(comprimento=a, massa=b) for k, (a, b) in por_el.items()})
    base.update(estacas=estacas, viga=viga, vedacao=vedacao, concreto=conc, forma=forma,
                perfuracao=perf, aco=aco, posicoes=det['tabela'], tirantes=tir,
                taxa_aco=massa / (conc['total'] - conc['longarina']) if conc['total'] > 0 else None,
                taxa_aco_m=massa / L if L > 0 else None)
    return base


def quantitativo_projeto(project, perda=0., ctx=None, detalhes=None):
    """Quantitativo de todos os trechos CORTINA do projeto e a soma. {'trechos': {i: quantitativo
    do trecho}, 'total': {...}, 'ctx'}. A soma: concreto (estacas, viga, vedação, total), fôrma da
    viga, perfuração (m), aço por (aço, Ø) e por elemento, comprimento L e nº de estacas; trecho
    não quantificado fica de fora da soma (`parcial`, `trechos_sem_quantificacao`)."""
    ctx = ctx or DC.contexto(project)
    tr = {i: quantitativo_trecho(project, i, ctx, perda, (detalhes or {}).get(i))
          for i in ctx['trechos']}
    ok = [q for q in tr.values() if q['quantificado']]
    acc = {}
    el = {}
    for q in ok:
        for r in q['aco']['linhas']:
            cc, mm = acc.get((r['aco'], r['phi']), (0., 0.))
            acc[(r['aco'], r['phi'])] = (cc + r['comprimento'], mm + r['massa'])
        for k, r in q['aco']['por_elemento'].items():
            cc, mm = el.get(k, (0., 0.))
            el[k] = (cc + r['comprimento'], mm + r['massa'])
    linhas = [dict(aco=a, phi=f, comprimento=cc, massa=mm, massa_linear=DT.massa_linear(f),
                   massa_com_perda=mm * (1. + perda)) for (a, f), (cc, mm) in sorted(acc.items())]
    massa = sum(r['massa'] for r in linhas)
    conc = {k: sum(q['concreto'][k] for q in ok) for k in ('estacas', 'viga', 'vedacao', 'longarina', 'total')}
    L = sum(q['comprimento'] for q in tr.values())
    total = dict(
        comprimento=L, n_estacas=sum(q['estacas']['n'] for q in ok), concreto=conc,
        forma=dict(viga=sum(q['forma']['viga'] for q in ok), longarina=sum(q['forma']['longarina'] for q in ok), total=sum(q['forma']['total'] for q in ok)),
        tirantes={k: sum(q['tirantes'][k] for q in ok) for k in ('n', 'comprimento', 'massa', 'perfuracao')},
        perfuracao=sum(q['perfuracao'] for q in ok),
        aco=dict(linhas=linhas, comprimento=sum(r['comprimento'] for r in linhas), massa=massa,
                 massa_com_perda=massa * (1. + perda),
                 por_elemento={k: dict(comprimento=a, massa=b) for k, (a, b) in el.items()}),
        parcial=len(ok) < len(tr),
        trechos_sem_quantificacao=[q['nome'] for q in tr.values() if not q['quantificado']])
    return dict(trechos=tr, total=total, ctx=ctx)
