"""Detalhamento da cortina de estacas (item 8.24): posições N1, N2… por trecho CORTINA — cálculo
puro, sem Streamlit. Unidades: m, mm (Ø), kg.

As posições saem do projeto e do resultado do cálculo (nenhuma medida é digitada à mão): D, Dp, s
REAL (L/n_vãos, D-82), ficha ADOTADA (`ficha.ficha_trecho`, a mesma de `verificacao.calcular_base`),
arrasamento, armadura da estaca, espiral, viga de coroamento e vedação do bloco `cortina`. Mesmo
formato do muro (`murocalc.detalhamento`): cada posição tem N, descricao, aco, phi, quantidade,
comprimento (unitário de corte: round em cm nas marcas da estaca, como o FundaCalc; para cima
em cm na viga e na tela, como o muro), comprimento_total, massa_linear (NBR 7480:2007,
Tab. 1) e massa; `tabela_aco`/`resumo_bitolas` do muro são reaproveitadas. Convenções, com a dúvida
D-120 (docs/DUVIDAS.md):

COMPRIMENTO DA ESTACA = o da geometria da ficha (`FichaAdotada.comprimento`): do arrasamento (face
inferior da viga) ao pé, z_pé = H + ficha adotada contado do topo do terreno contido; se o
arrasamento fica acima do topo, a parte acima entra (z_cabeça < 0). Estaca de canto comum a dois
trechos (D-82) pertence ao PRIMEIRO trecho em que aparece e tem o maior comprimento dos dois.

ARMADURA DA ESTACA no PADRÃO DE DETALHE DO FUNDACALC (decisão do engenheiro, 2026-10-27, D-124;
referência `FundaCalc/armadura.py` e `dxf_armadura.py`, lidos sem cópia de código). Só estacas
armadas: ESPACADA/JUSTAPOSTA todas; SECANTE só as secundárias (as primárias não levam armadura,
D-70). Marcas e regras, em cm como no FundaCalc (comprimentos inteiros por `round`, SEM ganchos e
SEM traspasses):
- N1 estribo helicoidal (espiral), C/passo: uma peça por estaca, comprimento
  n_voltas·√((π·d_esp)² + passo²) com n_voltas = (comp − cone)/passo e d_esp = 2·r_est,
  r_est = D/2 − c − Øt/2 (eixo do fio); o FundaCalc fecha o estribo por traspasse soldado e nota
  "sem ganchos e traspasses": nenhuma emenda nem gancho é somado (a espiral é uma bobina: sem aviso de barra > 12 m; só a N2 avisa);
- N2 longitudinais: n barras por estaca de comprimento round(arranque + comp), arranque = 40·Øl
  arredondado para cima a 5 cm para dentro da viga de coroamento (no lugar da ancoragem reta ℓ_disp
  do D-121 original), comp = trecho armado (`comprimento_armado`, None = estaca inteira) a partir do
  arrasamento;
- N3 enrijecedores em X (2 barras de Øl por X): n_x = 0 se comp < 150 cm, senão
  máx(1 se comp < 300 cm senão 2; round(comp/450)); cada barra com 2·20 + √(80² + (2·r_bar)²) cm
  (pernas de 20 cm soldadas, altura vencida de 80 cm); r_bar = raio do eixo das barras;
- cone de 100 cm na ponta (estaca moldada in loco, exceto a escavada sem fluido, e comp ≥ 200 cm):
  N4 anel final Ø8 de raio r4 = r_ponta − Øl/2 − 0,4 cm (r_ponta = round(0,6·r_bar; 1)), comprimento
  round(2π·r4); N5 estribos de comprimento VAR (Øt, no passo da espiral, do fim da espiral até
  antes do anel, raio do eixo diminuindo linearmente de r_est a r_ponta): quantidade, maior peça e
  soma em `soma_cm`.

VIGA DE COROAMENTO (comprimento Lv = L + e0 + e1, e = +b/2 numa ponta, até a face externa do seguinte (ou até cobrir a estaca de canto, se mais larga) no fim e depois da face do anterior no início de
um canto com outro trecho CORTINA — sem sobreposição do volume no canto a 90°; D-120):
- longitudinais superiores/inferiores, pele (n por face, 2 faces; só h > 60 cm), retas de
  Lv − 2c, c = cobrimento da viga (`viga.cobrimento`), emenda por traspasse acima de 12 m, aderência pela
  9.3.1 (pele: má);
- estribo fechado; com 4 ramos, dois estribos fechados iguais, sobrepostos e deslocados (D-165), no padrão do
  estribo fechado do bloco do muro (`detalhamento._estribo_fechado`): pino da Tab. 9.2, ponta
  ≥ máx(10Ø; 7 cm) (9.4.6.1), n = ⌊(Lv − 2(c + Øt/2))/st⌋ + 1.

TELA DA VEDAÇÃO (só ESPACADA com concreto projetado): uma tela centrada, barras Ø c/ s nas duas
direções, altura do arrasamento ao fim da vedação (`cota_fim`; None = fundo da escavação) e
comprimento L; barras de Lw − 2c (horizontais) e Hw − 2c (verticais), n = ⌊(vão − 2(c + Ø/2))/s⌋ + 1
(a regra do muro, `detalhamento._estacoes`), emenda acima de 12 m.
"""
import copy
import math

from estructo.fundacoes.cortinas.motor import ancoragem as A
from estructo.fundacoes.cortinas.motor import detalhamento as DT
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
from estructo.fundacoes.cortinas.motor.cortina import geometria as G
from estructo.fundacoes.cortinas.motor.cortina import processo as PRC
from estructo.fundacoes.cortinas.motor.cortina import viga_coroamento as VG

TOL = 1e-9
BARRA_COMERCIAL = DT.BARRA_COMERCIAL
ELEMENTOS = ('estaca', 'viga', 'vedacao')

# ordem fixa das posições (as ausentes são puladas): estaca, viga, vedação
ORDEM_PAPEIS = ('estaca_espiral', 'estaca_long', 'estaca_enrijecedor', 'estaca_anel',
                'estaca_estribo_var', 'viga_sup', 'viga_inf', 'viga_pele',
                'viga_estribo', 'viga_estribo2', 'tela_horizontal', 'tela_vertical')

# padrão do FundaCalc (dxf_armadura.py)
ARRANQUE_PHI = 40      # arranque na viga: 40·Øl
X_ALTURA = 80.         # cm: altura vencida pela diagonal do enrijecedor N3
X_PERNA = 20.          # cm: pernas do enrijecedor soldadas nas barras
CONE = 100.            # cm: cone da ponta da armadura
PHI_ANEL = 8.          # mm: estribo final N4
# a armadura entra antes da concretagem (ou é o próprio tubo/barra): sem cone. Item 8.33 (D-145):
# os tipos novos da Tab. 4 com armadura colocada antes do concreto — hipótese, a confirmar
SEM_CONE = frozenset({'escavada_sem_fluido', 'strauss', 'franki', 'tubulao_nao_encamisado', 'raiz',
                      'microestaca'})

HIPOTESES = [
    'Comprimento da estaca = o da ficha adotada (arrasamento ao pé = H + ficha − profundidade do '
    'arrasamento); sem sobreconsumo de concreto nem trecho de arrasamento (D-120).',
    'Estacas secantes: primárias sem armadura (D-70); estaca de canto comum a dois trechos contada '
    'uma vez, no primeiro trecho, com o maior comprimento (D-82, D-120).',
    'Armadura da estaca no padrão de detalhe do FundaCalc, por decisão do engenheiro: N1 espiral, '
    'N2 longitudinais com arranque de 40·Øl na viga, N3 enrijecedores em X, N4 anel e N5 estribos '
    'variáveis no cone de 100 cm; comprimentos sem ganchos nem traspasses (D-124).',
]


# ============================================================================= fórmulas
def diametro_espiral(D, cobrimento, phi_espiral_mm):
    """Diâmetro do eixo do fio da espiral (m): D − 2c − Øt (face externa do fio a c da face da
    estaca; mesma geometria de `viga_coroamento.raio_barras_estaca`, que usa r_s = D/2 − c − Øt − Ø/2)."""
    return D - 2. * cobrimento - phi_espiral_mm / 1000.


def comprimento_volta(d_espiral, passo):
    """Comprimento de uma volta da hélice (m): √((π·d)² + p²) — a hipotenusa da volta desenvolvida
    (π·d na horizontal, o passo p na vertical)."""
    return math.hypot(math.pi * d_espiral, passo)


def comprimento_espiral(comprimento_armado, d_espiral, passo):
    """Comprimento da hélice da espiral (m): n_voltas·√((π·d)² + p²), n_voltas = L_armado/p."""
    return comprimento_armado / passo * comprimento_volta(d_espiral, passo)


def area_segmento(R, h):
    """Área do segmento circular de flecha h (m²) num círculo de raio R: R²·acos((R − h)/R) −
    (R − h)·√(2Rh − h²) (geometria analítica; 0 ≤ h ≤ 2R). É a parte da estaca que entra numa faixa
    de espessura h encostada à sua face (a vedação rente à face escavada, D-96)."""
    if h <= 0.:
        return 0.
    h = min(h, 2. * R)
    u = max(-1., min(1., (R - h) / R))
    return R * R * math.acos(u) - (R - h) * math.sqrt(max(2. * R * h - h * h, 0.))


# ============================================================================= contexto
def _cortinas(project):
    return [s.get('typology') == 'CORTINA' for s in project['segments']]


def _pe_envoltoria(project, i, s):
    """`verificacao.pe_envoltoria_fases` (import tardio: verificacao importa este módulo).
    None sem `fases` — o caminho de sempre, sem conta nova."""
    if not (project['segments'][i].get('cortina') or {}).get('fases'):
        return None
    from estructo.fundacoes.cortinas.motor.cortina import verificacao as VC
    return VC.pe_envoltoria_fases(project, i, s=s)


def contexto(project, bases=None):
    """Dados comuns do projeto para o detalhamento e o quantitativo da cortina:
    {'planta': `geometria.planta_cortina`, 'trechos': {i: {...}}}. Por trecho CORTINA i: nome, L,
    geometria (s real), ficha (`FichaAdotada`), `comprimento` (m, arrasamento ao pé), `z_cabeca`,
    `perfuracao_extra` (m, trecho da plataforma ao arrasamento perfurado além do comprimento),
    estacas próprias (as que o trecho possui: primeira ocorrência; comprimento = da cota do arrasamento dele ao pé mais fundo entre os trechos que a compartilham) e erro
    (texto; None se calculou). `bases` = {i: `verificacao.calcular_base`} reaproveita a geometria e a
    ficha já calculadas (os mesmos resultados; senão calcula só essas duas etapas)."""
    planta = G.planta_cortina(project)
    out = {}
    for i in planta['trechos']:
        seg = project['segments'][i]
        t = dict(i=i, nome=seg.get('name', f'T{i + 1}'), L=P.comprimento_trecho(project, i),
                 geometria=planta['geometria'][i], ficha=None, comprimento=None, z_cabeca=None,
                 erro=None)
        try:
            if bases and bases.get(i):
                b = bases[i]
                if b.get('ficha') is None:
                    raise ValueError(f"ficha indisponível: {b['erros'].get('ficha', '—')}")
                fi = b['ficha']
            else:
                fi = FI.ficha_trecho(seg, s=t['geometria']['s'])
            # item 8.37a (P2.9; D-153): com `fases`, a estaca vai ao pé da ENVOLTÓRIA das fases (a
            # mesma de `verificacao.analisar_cortina`) — a ficha é refeita com esse pé imposto
            # (desenhos, quantitativo, DXF, IFC). Revisão 2: também quando ele é mais RASO que o do
            # trecho como informado (desenho = memória). Item 8.37b: as fases com apoios são
            # calculadas com o mesmo pé (`verificacao.pe_fases_apoios`: o da envoltória se abaixo do
            # fundo de cálculo delas, senão o do trecho — e então `pe_envoltoria_fases` é None).
            t['fase_pe'] = None
            env = _pe_envoltoria(project, i, t['geometria']['s'])
            if env is not None and (fi.z_pe is None or abs(env['z_pe'] - float(fi.z_pe)) > 1e-9):
                seg_e = copy.deepcopy(seg)
                seg_e['cortina'].update(ficha_modo='imposta',
                                        ficha=env['z_pe'] - float(seg['cortina']['H']))
                fi = FI.ficha_trecho(seg_e, s=t['geometria']['s'])
                t['fase_pe'] = env['fase']
                t['aviso_fases'] = (f'Comprimento da estaca pelo pé da envoltória das situações de '
                                    f'projeto: z = {DT._br(env["z_pe"], 2)} m, exigido pela fase '
                                    f'"{env["fase"]}" (item 8.37a; D-153).')
            if fi.comprimento is None:
                raise ValueError(f'ficha sem solução: {fi.mensagem}')
            t.update(ficha=fi, comprimento=float(fi.comprimento), z_cabeca=float(fi.z_cabeca))
        except ValueError as e:
            t['erro'] = str(e)
        out[i] = t
    # cotas do pé e do arrasamento de cada trecho: a estaca de canto vai ao PRIMEIRO trecho (a cabeça
    # é a dele) e desce até o pé mais fundo dos trechos que a compartilham (D-120, revisão 1)
    for i, t in out.items():
        if t['ficha'] is not None:
            seg = project['segments'][i]
            t['cota_pe'] = P.cota_topo_cortina(seg) - float(t['ficha'].z_pe)
            t['cota_arr'] = P.cota_arrasamento(seg)
    comp_estaca = {}
    for e in planta['estacas']:
        dono = out[e['trechos'][0]]
        pes = [out[j]['cota_pe'] for j in e['trechos'] if out[j].get('cota_pe') is not None]
        if dono.get('cota_arr') is not None and pes:
            comp_estaca[e['numero']] = dono['cota_arr'] - min(pes)
    for i, t in out.items():
        proprias = []
        for k in planta['trechos'][i]:
            e = planta['estacas'][k - 1]
            if e['trechos'][0] != i:
                continue
            proprias.append(dict(numero=k, rotulo=e['rotulo'], D=e['D'], armada=bool(e['armada']),
                                 tipo=e['tipo'], trechos=list(e['trechos']),
                                 comprimento=comp_estaca.get(k)))
        t['estacas'] = proprias
    return dict(planta=planta, trechos=out, comprimento_estaca=comp_estaca)


def d_canto(a, b):
    """Diâmetro da estaca de canto entre dois trechos CORTINA: o maior D dos dois, o da planta (D-85)."""
    return max(a['cortina']['D'], b['cortina']['D'])


def aviso_canto_viga(project, i):
    """Aviso do item 8.45b: só a viga do trecho que chega ao canto cobre o vértice. A estaca usa o maior D (D-85); mais larga que essa viga, a cabeça passa da face dela."""
    seg = project['segments'][i]
    cort = _cortinas(project)
    n = len(cort)
    j = i + 1 if i < n - 1 else (0 if project['alignment']['closed'] else None)
    if j is None or j == i or not cort[j]:
        return []
    D, b = d_canto(seg, project['segments'][j]), seg['cortina']['viga']['b']
    if D <= b + 1e-9:
        return []
    def num(v):
        return f'{v:.2f}'.replace('.', ',')
    return [f'Estaca de canto com {project["segments"][j]["name"]}: D = {num(D)} m passa da face da viga deste trecho, de b = {num(b)} m. '
            'Rever as larguras da viga no canto: a cabeça da estaca fica fora.']


def extensoes_viga(project, i):
    """(e0, e1, pontas) da viga do trecho CORTINA i (m): quanto passa do comprimento L no início e no
    fim e o número de extremidades livres (cabeceiras de fôrma). Ponta: +b/2; fim num canto com
    outro trecho CORTINA: + máx(b do seguinte/2; D da estaca de canto/2), até a face externa dele, sem deixar a
    cabeça da estaca de fora; início num canto com o trecho CORTINA anterior: − b do anterior/2, depois da face dele. A 90°, a
    união das duas vigas não repete volume nem deixa folga, mesmo com larguras diferentes (item 8.45b; D-122)."""
    seg = project['segments'][i]
    b = seg['cortina']['viga']['b']
    cort = _cortinas(project)
    nseg = len(cort)
    fechada = project['alignment']['closed']
    ant = i - 1 if i > 0 else (nseg - 1 if fechada else None)
    seg_ = i + 1 if i < nseg - 1 else (0 if fechada else None)
    ant_c = ant is not None and ant != i and cort[ant]
    seg_c = seg_ is not None and seg_ != i and cort[seg_]
    segs = project['segments']
    e0 = -segs[ant]['cortina']['viga']['b'] / 2. if ant_c else b / 2.
    e1 = max(segs[seg_]['cortina']['viga']['b'], d_canto(seg, segs[seg_])) / 2. if seg_c else b / 2.
    return e0, e1, (0 if ant_c else 1) + (0 if seg_c else 1)


# ============================================================================= peças e posições
def _arred(x):
    return DT.arred(x)


def _pecas(Ll, phi_mm, fck, fyk, gc, gs, boa):
    """Peças de uma linha de comprimento Ll (m): 1 se cabe numa barra comercial; senão n peças com
    traspasse ℓ0t (como `detalhamento._linhas`). Devolve (n, comprimento exato por peça, ℓ0t)."""
    lb = A.lb_basico(phi_mm, fck, fyk, gc, gs, boa)
    nec = A.lb_necessario(lb, phi_mm, 1., 1.)
    l0t = A.traspasse_tracao(lb, nec, phi_mm, 1.)['l0t']
    if Ll <= BARRA_COMERCIAL + TOL:
        return 1, Ll, l0t
    if BARRA_COMERCIAL - l0t < .5:
        raise ValueError(f'traspasse ℓ0t = {l0t:.2f} m não cabe numa barra de {BARRA_COMERCIAL:g} m')
    n = int(math.ceil((Ll - l0t) / (BARRA_COMERCIAL - l0t) - 1e-9))
    return n, (Ll + (n - 1) * l0t) / n, l0t


def _pos(papel, elemento, descricao, face, aco, phi_mm, espacamento, quantidade, forma,
         comprimento_exato, comprimento, colocacao, avisos=None, **extra):
    return dict(papel=papel, elemento=elemento, descricao=descricao, face=face, aco=aco,
                phi=phi_mm, espacamento=espacamento, quantidade=int(quantidade), forma=forma,
                comprimento_exato=comprimento_exato, comprimento=comprimento, colocacao=colocacao,
                avisos=list(avisos or []), **extra)


def _reta(C):
    return dict(tipo='reta', segmentos=[dict(tipo='reta', comprimento=C, p0=(0., 0.), p1=(C, 0.))],
                dimensoes_cm=[int(round(C * 100.))])


def _linha_reta(papel, elemento, desc, face, phi_mm, espacamento, n_linhas, Ll, mat, boa, **col):
    """Posição de `n_linhas` linhas retas de comprimento Ll (com emenda acima de 12 m)."""
    n_pec, unit, l0t = _pecas(Ll, phi_mm, mat['fck'], mat['fyk'], mat['gc'], mat['gs'], boa)
    C = _arred(unit)
    av = []
    if n_pec > 1:
        av.append(f'linha de {DT._br(Ll, 2)} m > barra comercial de {BARRA_COMERCIAL:g} m: {n_pec} '
                  f'peças por linha com traspasse ℓ0t = {DT._br(l0t * 100., 1)} cm (NBR 6118:2026, '
                  '9.5.2.2.1; α0t = 2,0)')
    return _pos(papel, elemento, desc, face, mat['aco'], phi_mm, espacamento, n_linhas * n_pec,
                _reta(C), unit, C,
                dict(tipo='linhas', linhas=n_linhas, pecas_por_linha=n_pec, traspasse=l0t,
                     comprimento_linha=Ll, **col), av)


def _material(seg, fck=None, gc=None):
    m = seg['materials']
    return dict(fck=m['fck'] if fck is None else fck, fyk=m['fyk'],
                gc=m['gamma_c'] if gc is None else gc, gs=m['gamma_s'],
                aco=DT.categoria_aco(m['fyk']))


def ancoragem_na_viga(seg):
    """Ancoragem reta das barras da estaca na viga, como `viga_coroamento.verificar_viga` (padrão
    D-98: razão As,calc/As,ef = 1, sem gancho, ℓ_disp = h − c − Øt − Ø_sup). Devolve o dict de
    `ancoragem_estaca` (l_disp, lb_nec, ok…)."""
    c, m = seg['cortina'], seg['materials']
    v, a = c['viga'], c['armadura']
    desc = (v['estribo']['diameter'] + v['long_sup']['diameter']) / 1000.
    return VG.ancoragem_estaca(a['diameter'], v['h'], P.cobrimento_viga(seg), m['fck'], m['fyk'],
                               m['gamma_c'], m['gamma_s'], razao=1., gancho=False,
                               cob_lateral=None, desconto=desc)


def _acima(v, passo=5.):
    """Para cima em múltiplos de `passo` cm (o `_acima` do FundaCalc)."""
    return math.ceil(v / passo - 1e-9) * passo


def arranque_cm(phi_l_mm):
    """Arranque das longitudinais N2 da estaca na viga (cm), padrão do FundaCalc (D-124): 40·Øl
    para cima a múltiplo de 5 cm (Ø16 → 64 → 65 cm). Usado também pelo pré-dimensionamento da viga
    (item 8.25a, D-129: ℓ_disp ≥ arranque)."""
    return _acima(ARRANQUE_PHI * phi_l_mm / 10.)


def armacao_estaca(D, Lp, a, processo):
    """Geometria da armação de UMA estaca armada, em cm, pelo padrão do FundaCalc
    (`dxf_armadura.detalhe`): D e Lp (comprimento da estaca, arrasamento ao pé) em m; `a` = bloco
    `cortina.armadura` ({n, diameter, espiral {diameter, passo}, cobrimento, comprimento_armado});
    `processo` = chave de `project.PROCESSOS_CORTINA`. Devolve {d, L, comp, arranque, total, r_est,
    r_bar, cone, r_ponta, passo, n_est, c_helice, n_voltas, c_long, n_x, c_x, y_x, z_cone,
    c_cone [comprimentos N5], r4, c_anel}."""
    d, L = D * 100., Lp * 100.
    ca = a.get('comprimento_armado')
    comp = L if ca is None else min(ca * 100., L)
    phi_l, phi_t = a['diameter'], a['espiral']['diameter']
    cob, passo = a['cobrimento'] * 100., a['espiral']['passo'] * 100.
    arranque = arranque_cm(phi_l)
    total = arranque + comp
    d_barras = d - 2. * cob - 2. * phi_t / 10. - phi_l / 10.
    r_est = d / 2. - cob - phi_t / 20.
    r_bar = d_barras / 2.
    cone = CONE if processo not in SEM_CONE and comp >= 2. * CONE else 0.
    r_ponta = round(0.6 * r_bar, 1)
    n_est = int((comp - cone) // passo) + 1
    n_voltas = (comp - cone) / passo
    helice = n_voltas * math.hypot(math.pi * 2. * r_est, passo)
    n_x = 0 if comp < 150. else max(1 if comp < 300. else 2, round(comp / 450.))
    c_x = round(2. * X_PERNA + math.hypot(X_ALTURA, 2. * r_bar))
    util, vao = total - cone, X_ALTURA + 2. * X_PERNA
    lo, hi = arranque + 50. + vao / 2., util - vao / 2.
    if n_x == 0 or hi < lo:
        y_x = []
    elif n_x == 1:
        y_x = [round((lo + hi) / 2.)]
    else:
        y_x = [round(lo + (hi - lo) * k / (n_x - 1)) for k in range(n_x)]
    z_cone, c_cone = [], []
    if cone:
        z = (n_est - 1) * passo + passo
        while z < comp - passo / 2.:
            z_cone.append(z)
            t = min(max((z - (comp - cone)) / cone, 0.), 1.)
            c_cone.append(round(2. * math.pi * (r_est - (r_bar - r_ponta) * t)))
            z += passo
    r4 = r_ponta - phi_l / 20. - PHI_ANEL / 20.
    return dict(d=d, L=L, comp=comp, arranque=arranque, total=total, r_est=r_est, r_bar=r_bar,
                cone=cone, r_ponta=r_ponta, passo=passo, n_est=n_est, n_voltas=n_voltas,
                c_helice=helice, c_long=round(total), n_x=len(y_x), c_x=c_x, y_x=y_x,
                z_cone=z_cone, c_cone=c_cone, r4=r4, c_anel=round(2. * math.pi * r4))


def _marca(papel, desc, face_phi, aco, esp, quant, unit_cm, forma, colocacao, soma_cm=None,
           avisos=None, grupo=0, **extra):
    """Posição da estaca no formato do FundaCalc (`unit_cm` inteiro em cm; `soma_cm` só nas de
    comprimento variável) e no do muro (comprimento em m)."""
    return _pos(papel, 'estaca', desc, 'estaca', aco, face_phi, esp, quant,
                dict(tipo=forma, segmentos=[], dimensoes_cm=[int(unit_cm)]), unit_cm / 100., unit_cm / 100.,
                colocacao, avisos, unit_cm=int(unit_cm), soma_cm=soma_cm, variavel=soma_cm is not None,
                grupo=grupo, **extra)


def _estaca(seg, t, posicoes, pend):
    """N1…N5 das estacas armadas do trecho `t` (do `contexto`) no padrão do FundaCalc."""
    c = seg['cortina']
    a = c['armadura']
    mat = _material(seg)
    por_L = {}
    for e in t['estacas']:
        if e['armada']:
            # agrupa pelo comprimento já arredondado a 1 cm (o das marcas): estacas que diferem de
            # menos que isso, como a de canto, formam um só jogo de marcas
            por_L.setdefault((round(e['comprimento'] * 100.), round(e['D'] * 100., 4)), []).append(e)
    if not por_L:
        return
    phi_l, phi_t, passo = a['diameter'], a['espiral']['diameter'], a['espiral']['passo']
    anc = ancoragem_na_viga(seg)
    for g, (_, grupo) in enumerate(sorted(por_L.items())):
        Lp, D = max(e['comprimento'] for e in grupo), grupo[0]['D']
        q = len(grupo)
        ar = armacao_estaca(D, Lp, a, c['processo'])
        suf = '' if len(por_L) == 1 else f' (L = {DT._br(Lp, 3)} m, D = {DT._br(D * 100., 0)} cm)'
        col = dict(tipo='estaca_fundacalc', estacas=q, rotulos=[e['rotulo'] for e in grupo],
                   **{k: ar[k] for k in (
            'd', 'L', 'comp', 'arranque', 'total', 'r_est', 'r_bar', 'cone', 'r_ponta', 'n_est', 'y_x',
            'z_cone')})
        if ar['arranque'] / 100. > anc['l_disp'] + TOL and g == 0:
            pend.append(f"{t['nome']}: o arranque de 40·Ø = {DT._br(ar['arranque'], 0)} cm das barras da "
                        f"estaca passa do comprimento disponível na viga (ℓ_disp = h − c − Øt − Ø_sup = "
                        f"{DT._br(anc['l_disp'] * 100., 1)} cm, o da verificação da viga) — aumentar h da "
                        'viga ou reduzir o arranque (D-124).')
        marcas = [_marca('estaca_espiral', 'ESTRIBO HELICOIDAL' + suf, phi_t, mat['aco'], passo, q,
                         round(ar['c_helice']), 'helice',
                         dict(col, tipo='helice', diametro_eixo=2. * ar['r_est'], passo=ar['passo'],
                              n_voltas=ar['n_voltas'], comprimento_helice=ar['c_helice']),
                         grupo=g, comprimento_helice=ar['c_helice'] / 100.),
                  _marca('estaca_long', 'LONGITUDINAL' + suf, phi_l, mat['aco'], 0., q * int(a['n']),
                         ar['c_long'], 'reta', dict(col, tipo='longitudinal', arranque=ar['arranque']),
                         grupo=g, n_por_estaca=int(a['n']), trecho_armado=ar['comp'] / 100.,
                         arranque_viga=ar['arranque'] / 100., comprimento_estaca=Lp)]
        if ar['n_x']:
            marcas.append(_marca('estaca_enrijecedor', 'ENRIJECEDOR' + suf, phi_l, mat['aco'], 0.,
                                 2 * ar['n_x'] * q, ar['c_x'], 'X', dict(col, tipo='enrijecedor'),
                                 grupo=g))
        if ar['cone']:
            marcas.append(_marca('estaca_anel', f"ANEL r={DT._br(round(ar['r4']), 0)}" + suf, PHI_ANEL,
                                 mat['aco'], 0., q, ar['c_anel'], 'anel',
                                 dict(col, tipo='anel', r4=ar['r4']), grupo=g))
            if ar['z_cone']:
                cs = ar['c_cone']
                marcas.append(_marca('estaca_estribo_var', 'ESTRIBO VAR' + suf, phi_t, mat['aco'],
                                     passo, len(cs) * q, max(cs), 'anel',
                                     dict(col, tipo='estribo_var', c_cone=cs), soma_cm=sum(cs) * q,
                                     grupo=g))
        for m in marcas:
            if m['unit_cm'] > BARRA_COMERCIAL * 100. + TOL and m['papel'] in ('estaca_long',):
                m['avisos'].append(f"C = {m['unit_cm']} cm passa da barra comercial de {BARRA_COMERCIAL:g} m; "
                                   'emenda não detalhada (padrão FundaCalc: sem traspasses)')
        posicoes.extend(marcas)


def _viga(project, i, seg, t, posicoes, pend):
    c = seg['cortina']
    v = c['viga']
    m = seg['materials']
    mat = _material(seg)
    b, h, cv = v['b'], v['h'], P.cobrimento_viga(seg)
    e0, e1, _ = extensoes_viga(project, i)
    Lv = t['L'] + e0 + e1
    Ll = Lv - 2. * cv
    pt = v['estribo']['diameter']
    for papel, chave, nome in (('viga_sup', 'long_sup', 'superiores'), ('viga_inf', 'long_inf', 'inferiores')):
        bar = v[chave]
        if not bar['n']:
            continue
        y = (h - cv - pt / 1000. - bar['diameter'] / 2000.) if papel == 'viga_sup' else \
            (cv + pt / 1000. + bar['diameter'] / 2000.)
        posicoes.append(_linha_reta(
            papel, 'viga', f'Viga — longitudinais {nome}', 'viga', bar['diameter'],
            0., int(bar['n']), Ll, mat, A.boa_aderencia(0., y, h)))
    pele = v.get('pele') or {}
    if h > VG.H_PELE + TOL and pele.get('n'):
        posicoes.append(_linha_reta(
            'viga_pele', 'viga', 'Viga — armadura de pele (2 faces)', 'viga',
            pele['diameter'], 0., 2 * int(pele['n']), Ll, mat, False))
    # estribo fechado; com 4 ramos, dois iguais, sobrepostos e deslocados: ramos a st = (x1 − x0)/3, cada estribo com 2·st (D-165)
    es = v['estribo']
    st = es['spacing']
    phi = pt / 1000.
    Dp_ = A.pino_estribo(pt, m['fyk'])
    if Dp_ is None:
        Dp_ = A.pino_dobramento(pt, m['fyk']) or 8. * phi
    rr = Dp_ / 2. + phi / 2.
    leg = A.perna_gancho_estribo(pt, '90')
    x0, x1 = cv + phi / 2., b - cv - phi / 2.
    y0, y1 = cv + phi / 2., h - cv - phi / 2.
    ts, av_ts = DT._estacoes(Lv, ('ponta', 'ponta'), st, cv, pt)
    quatro = int(es.get('ramos', 2)) == 4
    w = VG.largura_estribo(b, cv, pt, es['ramos'])
    if w < 4. * rr + TOL or y1 - y0 - leg < 2. * rr + TOL:
        pend.append(f"{t['nome']}: seção da viga pequena demais para o cobrimento/Ø/gancho do estribo "
                    '— estribos não quantificados (D-122).')
        return
    ov = 2. * phi
    faixas = [('viga_estribo', x0, 'Viga — estribo fechado' + (' (1 de 2)' if quatro else ''), av_ts)]
    if quatro:
        faixas.append(('viga_estribo2', x1 - w, 'Viga — estribo fechado (2 de 2)', []))
    # o gancho fica no maior vão entre as barras superiores do próprio estribo, para não atravessar uma barra (D-165); não muda o comprimento
    xs_sup = VG.posicoes_barras(b, cv, pt, int(v['long_sup']['n']), v['long_sup']['diameter'], int(es.get('ramos', 2)))
    for papel, xe0, nome, av in faixas:
        xe1 = xe0 + w
        xc = VG.x_gancho(xe0, xe1, xs_sup, ov, rr, ultimo=papel != 'viga_estribo')
        xa, xb = xc + ov / 2., xc - ov / 2.
        cantos = [(xa, y1 - leg), (xa, y1), (xe0, y1), (xe0, y0), (xe1, y0), (xe1, y1), (xb, y1),
                  (xb, y1 - leg)]
        pf = DT.perfil(cantos, [rr] * 6)
        C = DT.comprimento_corte(pf['segmentos'])
        posicoes.append(_pos(
            papel, 'viga', nome, 'viga', mat['aco'], pt, st, len(ts),
            dict(tipo='estribo', segmentos=pf['segmentos'],
                 dimensoes_cm=[math.ceil(DT._cm(s['comprimento']) - 1e-6) for s in pf['segmentos']
                               if s['tipo'] == 'reta']),
            pf['comprimento_exato'], C,
            dict(tipo='perfil', perfil=[list(p) for p in pf['pontos']], raios=[rr] * 6,
                 estacoes=list(ts)), av))


def altura_vedacao(seg):
    """Altura da vedação (m): do arrasamento ao fim da vedação (`cota_fim`; None = fundo da
    escavação, `base_level`). 0 se a vedação não existe (só ESPACADA com concreto projetado)."""
    c = seg['cortina']
    ve = c['vedacao']
    if c['tipo'] != 'ESPACADA' or ve['tipo'] != 'concreto_projetado':
        return 0.
    fim = seg['base_level'] if ve.get('cota_fim') is None else ve['cota_fim']
    return max(P.cota_arrasamento(seg) - fim, 0.)


def _tela(seg, t, posicoes, pend):
    c = seg['cortina']
    ve = c['vedacao']
    Hw = altura_vedacao(seg)
    if c['tipo'] != 'ESPACADA' or ve['tipo'] != 'concreto_projetado':
        return
    if Hw <= TOL:
        pend.append(f"{t['nome']}: vedação sem altura (cota do fim da vedação acima do arrasamento) "
                    '— tela não quantificada (D-122).')
        return
    mat = _material(seg)
    bar = ve['barras']
    phi_mm, s = bar['diameter'], bar['spacing']
    cv = seg['materials']['cover_soil']
    L = t['L']
    ev = cv + phi_mm / 2000.
    n_h = int(math.floor((Hw - 2. * ev) / s + 1e-9)) + 1
    n_v = int(math.floor((L - 2. * ev) / s + 1e-9)) + 1
    if n_h < 1 or n_v < 1 or L - 2. * cv <= TOL or Hw - 2. * cv <= TOL:
        pend.append(f"{t['nome']}: vedação pequena demais para o cobrimento — tela não quantificada "
                    '(D-122).')
        return
    boa = A.boa_aderencia(0., ve['espessura'] / 2., ve['espessura'])
    posicoes.append(_linha_reta('tela_horizontal', 'vedacao', 'Tela da vedação — horizontais',
                                'vedacao', phi_mm, s, n_h, L - 2. * cv, mat, boa))
    posicoes.append(_linha_reta('tela_vertical', 'vedacao', 'Tela da vedação — verticais',
                                'vedacao', phi_mm, s, n_v, Hw - 2. * cv, mat, boa))


def detalhar_trecho(project, i, ctx=None):
    """Posições de armadura do trecho CORTINA i do projeto validado. Devolve o mesmo formato de
    `detalhamento.detalhar_trecho`: {trecho, comprimento, posicoes, tabela, resumo, massa,
    comprimento_total, avisos, pendencias, hipoteses} e `quantificado` (False com `motivo` se a ficha
    do trecho não pôde ser calculada: sem comprimento da estaca não há posições)."""
    seg = project['segments'][i]
    if seg.get('typology') != 'CORTINA':
        raise ValueError(f'Trecho {seg.get("name", i)}: não é CORTINA.')
    ctx = ctx or contexto(project)
    t = ctx['trechos'][i]
    pend, posicoes = [], []
    if t['erro'] is not None:
        return dict(trecho=t['nome'], comprimento=t['L'], posicoes=[], tabela=[], resumo=[],
                    massa=None, comprimento_total=None, avisos=[], pendencias=[t['erro']],
                    hipoteses=list(HIPOTESES), quantificado=False, motivo=t['erro'], contexto=t)
    _estaca(seg, t, posicoes, pend)
    _viga(project, i, seg, t, posicoes, pend)
    _tela(seg, t, posicoes, pend)
    posicoes.sort(key=lambda p: (p.get('grupo', 99), ORDEM_PAPEIS.index(p['papel'])))
    for k, p in enumerate(posicoes, start=1):
        p['N'] = f'N{k}'
        p['id'] = f"{t['nome']}/N{k}"
        p['trecho'] = t['nome']
        p['pos'] = str(k)
        p['comprimento_total'] = (p['soma_cm'] / 100. if p.get('variavel')
                                  else p['quantidade'] * p['comprimento'])
        p['massa_linear'] = DT.massa_linear(p['phi'])
        p['massa'] = p['comprimento_total'] * p['massa_linear']
        c_txt = 'VAR' if p.get('variavel') else DT._br(DT._cm(p['comprimento']), 0)
        p['rotulo'] = (f"{p['quantidade']} {p['N']} Ø{DT._bitola(p['phi'])} "
                       + (f"C/{DT._br(p['espacamento'] * 100., 1)} " if p['espacamento'] else '')
                       + f"C={c_txt}")
    det = dict(trecho=t['nome'], comprimento=t['L'], posicoes=posicoes,
               avisos=[a for p in posicoes for a in p['avisos']], pendencias=pend,
               hipoteses=list(HIPOTESES), quantificado=True, motivo=None, contexto=t)
    det.update(DT.tabela_aco(det))
    for lin, pos in zip(det['tabela'], posicoes):    # colunas do FundaCalc: VAR e soma em cm
        lin.update(pos=pos['pos'], variavel=bool(pos.get('variavel')),
                   total_cm=pos['soma_cm'] if pos.get('variavel') else lin['total_cm'])
    return det
