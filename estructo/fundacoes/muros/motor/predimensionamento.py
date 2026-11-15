"""Pré-dimensionamento automático do muro em L (item 4.8) — cálculo puro, sem Streamlit.

Sugere B, a (ponta), h (espessura da base) e t (espessura do fuste) de um trecho a partir de
h_muro, dos dados de solo/materiais/critérios do próprio trecho e das verificações já
implementadas: estabilidade (`estabilidade.verificar_trecho`, itens 4.4a–c) e dimensionamento
estrutural (`dimensionamento.dimensionar_trecho`, itens 4.6 e 4.7). Opcionalmente sugere as
armaduras (Ø e espaçamento de cada posição) que fazem todas as verificações estruturais atender.

Convenções (CLAUDE.md, murocalc/project.py): x horizontal para o aterro, y para cima, origem na
aresta inferior externa da base; unidades kN, m, kPa; Ø em mm. Nada aqui altera a entrada.

1. PROPORÇÕES INICIAIS (ponto de partida e memória) — Das, B. M., *Principles of Foundation
   Engineering*, 7ª ed., seção 8.2 "Proportioning Retaining Walls", Fig. 8.3b (muro de flexão,
   "cantilever wall"): topo do fuste >= 0,3 m ("for proper placement of concrete"); espessura do
   fuste no pé ≈ 0,1H; ponta ≈ 0,1H; espessura da base ≈ 0,1H; largura da base B = 0,5H a 0,7H;
   profundidade D da base >= 0,6 m. Valores da figura conferidos em reproduções de notas de
   aula (o texto de Das foi conferido; a figura é imagem — D-37). L-EXT (divisa, sem talão): Das
   não trata; adota-se B inicial = 0,7H (limite superior da faixa, porque não há solo sobre o
   talão) e a = B − t_base (D-05) — hipótese D-37. Arredondamento a 5 cm PARA CIMA.

2. BUSCA (gulosa, documentada na D-37), em passos de 5 cm:
   a. t (pé do fuste) e h (base) partem das proporções de Das (0,1H), nunca abaixo dos mínimos
      t_mín = 0,30 m (Das, topo do fuste) e h_mín = 0,30 m (hipótese conservadora D-37), e só
      aumentam (opção espessuras='minimas': partem dos mínimos — menos concreto e mais aço);
      fuste prismático por padrão (opção 'trapezoidal': t_topo = t_mín e só t_base é buscado);
   b. para (t, h) fixos o volume de concreto por metro, B·h + t·(H − h) (+ dente), só cresce com
      B: procura-se o MENOR B (de t + 5 cm até B_máx = 1,5H) para o qual alguma posição do fuste
      atende às 4 verificações de estabilidade com os critérios do trecho; no L-INT, entre as
      posições a ∈ {a_mín; a_mín + 0,05; ...; B − t − 0,05} (a_mín = 0,1H de Das por padrão;
      0 como opção) que atendem com esse B, escolhe-se a de menor
      taxa de utilização máxima (mais folgada); no L-EXT a = B − t (D-05);
   c. com (B, a) achados, dimensiona-se a armadura (se pedida) e verificam-se todas as
      verificações estruturais; falha que armadura não resolve (cortante sem estribo, x/d acima
      do limite, As > 4 %, ancoragem que não cabe, fissuração sem bitola possível) aumenta t (se
      for do fuste) ou h (se for da base) em 5 cm e volta ao passo b;
   d. termina quando tudo atende ou quando t > t_máx = máx(t_mín; 0,25H), h > h_máx =
      máx(h_mín; 0,25H) — limites da busca, hipótese D-37.
   Se nada atende (ex.: L-EXT sem dente/passivo, que não desliza com segurança), devolve a MELHOR
   tentativa (menor taxa de utilização máxima; empate: menor volume) com a lista do que falha e
   sugestões (dente com passivo, estacas) — NUNCA liga dente, passivo ou estacas sozinho.

3. ARMADURA (opcional, `opcoes['armadura']`): para cada posição, a primeira opção (Ø, s) em
   ordem crescente de área (empate: menor Ø) que faz as verificações daquela posição atender
   em `dimensionar_trecho` — fuste/face do aterro: flexão, fissuração, detalhamento (20.1),
   ancoragem (4.7); face livre: armadura construtiva; base: flexão e fissuração de cada face;
   distribuição: Tab. 19.1. Bitolas da sugestão do 4.6 (8 a 25 mm, s de 10 a 20 cm a cada
   2,5 cm, Ø <= h/8); face livre e distribuição admitem também Ø 6,3. Prática (D-37): na
   distribuição Ø <= Ø da principal de cada peça e s <= 25 cm (norma: 33 cm).
   Duas passadas (a distribuição por fora e a malha inferior mudam d e a ancoragem).

API: `proporcoes_iniciais(H, tipologia)`, `predimensionar(segment, opcoes)`,
`aplicar_sugestao(project, i, sugestao)`. A troca de tipologia (`secao.trocar_tipologia`, regra
1/3–2/3 da D-16) NÃO foi alterada: o item 4.10 pode oferecer um botão "pré-dimensionar".
"""
import contextvars as _cv
import copy
import math

from estructo.fundacoes.muros.motor import dimensionamento as _D
from estructo.fundacoes.muros.motor import estabilidade as _S
from estructo.fundacoes.muros.motor import trecho as _P
from estructo.fundacoes.muros.motor.armadura import area_por_metro

ATENDE, NAO_ATENDE, NAO_VERIFICADO = _S.ATENDE, _S.NAO_ATENDE, _S.NAO_VERIFICADO

FONTE_DAS = ('Das, B. M., Principles of Foundation Engineering, 7ª ed., seção 8.2 '
             '(Proportioning Retaining Walls), Fig. 8.3b — muro de flexão')

# Das, Fig. 8.3b (muro de flexão): proporções em fração de H (altura total do muro)
DAS_T_TOPO_MIN = 0.30      # m — topo do fuste >= 0,3 m ("proper placement of concrete")
DAS_T_PE = 0.10            # t no pé do fuste ≈ 0,1H
DAS_PONTA = 0.10           # ponta ≈ 0,1H
DAS_H_BASE = 0.10          # espessura da base ≈ 0,1H
DAS_B_MIN, DAS_B_MAX = 0.50, 0.70   # B = 0,5H a 0,7H
DAS_D_MIN = 0.60           # m — profundidade mínima da face inferior da base

PASSO = 0.05               # m — passo da busca e arredondamento (5 cm)


def opcoes_padrao():
    """Opções da busca (D-37; todas editáveis):
    passo 0,05 m; B_max_razao 1,5 (B <= 1,5H); t_min 0,30 m (Das); h_min 0,30 m (hipótese
    conservadora); t_max_razao e h_max_razao 0,25 (t, h <= máx(mínimo; 0,25H)); fuste
    'prismatico' ou 'trapezoidal'; espessuras 'das' (t e h partem de 0,1H de Das, nunca abaixo
    dos mínimos, e só aumentam) ou 'minimas' (partem de t_min/h_min — menos concreto, mais aço);
    armadura True (sugere Ø/espaçamento); emenda_fuste None (= padrão do 4.7, barra contínua);
    a_min None = ponta mínima 0,1H arredondada a 5 cm para cima (Das, Fig. 8.3b: ponta ≈ 0,1H;
    prática de obra) no L-INT — informe 0 para liberar a ponta nula; ignorada no L-EXT."""
    return dict(passo=PASSO, B_max_razao=1.5, t_min=DAS_T_TOPO_MIN, h_min=0.30,
                t_max_razao=0.25, h_max_razao=0.25, fuste='prismatico', espessuras='das',
                armadura=True, emenda_fuste=None, a_min=None)


def _n(v, casas=2):
    return f'{v:.{casas}f}'.replace('.', ',')


def arred_cima(v, passo=PASSO):
    """Arredonda para cima ao múltiplo de `passo` (o round evita 0,30 virar 0,35 por erro de
    ponto flutuante)."""
    return round(math.ceil(round(v / passo, 6)) * passo, 4)


# ============================================================================= 1. proporções
def proporcoes_iniciais(H, tipologia='L-INT'):
    """Proporções iniciais de Das (Fig. 8.3b) para a altura total H (m), arredondadas a 5 cm
    para cima: {t_top, t_base, h, a, B, B_faixa (0,5H; 0,7H), D_min, fonte, notas}.
    L-INT: B = 0,6H (meio da faixa de Das), a = 0,1H. L-EXT: B = 0,7H (sem solo sobre o talão,
    o limite superior da faixa — D-37) e a = B − t_base (D-05)."""
    if not H > 0:
        raise ValueError('h_muro deve ser > 0.')
    t_top = DAS_T_TOPO_MIN
    t_base = max(t_top, arred_cima(DAS_T_PE * H))
    h = arred_cima(DAS_H_BASE * H)
    faixa = (arred_cima(DAS_B_MIN * H), arred_cima(DAS_B_MAX * H))
    notas = [f'Topo do fuste >= 0,30 m; pé do fuste ≈ 0,1H; ponta ≈ 0,1H; base ≈ 0,1H; '
             f'B = 0,5H a 0,7H; D >= 0,60 m ({FONTE_DAS})']
    if tipologia == 'L-EXT':
        B = faixa[1]
        a = round(B - t_base, 4)
        notas.append('L-EXT (divisa): Das não trata; B = 0,7H (limite superior, sem solo sobre o '
                     'talão) e a = B − t_base (D-05) — hipótese D-37')
    else:
        B = arred_cima(0.6 * H)
        a = arred_cima(DAS_PONTA * H)
        if a + t_base >= B:
            B = arred_cima(a + t_base + PASSO)
    return dict(t_top=t_top, t_base=t_base, h=h, a=a, B=B, B_faixa=faixa, D_min=DAS_D_MIN,
                fonte=FONTE_DAS, notas=notas)


# ============================================================================= utilidades
def _projeto_unico(segment):
    """Projeto mínimo (1 trecho reto de 10 m) para validar um trecho pela regra do modelo."""
    return dict(schema_version=_P.SCHEMA_VERSION, format=_P.FORMAT, name='pré-dimensionamento',
                author='', alignment=dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.)],
                                          closed=False),
                segments=[segment])


def validar_trecho(segment):
    """Cópia validada do trecho (ValueError se inválido). Estructo: `trecho.validar_trecho`, sem normalizar."""
    return _P.validar_trecho(copy.deepcopy(segment))


def _geometria(seg, B, a, t, h, t_top=None):
    """Altera a seção de `seg` (cópia de trabalho) para B, a, t (pé), h; t_top = t se None.
    Dente: sob o fuste (posição = a antiga) acompanha o fuste; senão mantém a posição, limitada
    a B − largura (mesma regra da troca de tipologia, D-16)."""
    sec = seg['section']
    a_antes = sec['a']
    sec.update(B=round(B, 4), a=round(a, 4), t_base=round(t, 4), base_height=round(h, 4),
               t_top=round(t if t_top is None else t_top, 4))
    sec['tapered'] = sec['t_top'] < sec['t_base'] - 1e-9
    key = sec['key']
    if key['enabled']:
        if abs(key['position'] - a_antes) < 1e-9:
            key['position'] = sec['a']
        key['position'] = round(max(0., min(key['position'], sec['B'] - key['width'])), 4)
    return seg


def volume_concreto(section):
    """Volume de concreto por metro de muro (m³/m): base + fuste (trapézio) + dente."""
    H, hb, B = section['wall_height'], section['base_height'], section['B']
    v = B * hb + (section['t_top'] + section['t_base']) / 2. * (H - hb)
    k = section.get('key') or {}
    if k.get('enabled'):
        v += k['width'] * k['height']
    return v


def utilizacao(check):
    """Taxa de utilização (demanda/capacidade; <= 1 atende) de um check de estabilidade:
    FS → limite/FS; e/B e σmáx → valor/limite. "Não verificado" → None. "Não atende" com
    utilização <= 1 (ex.: regra dos 2/3·B, D-32) → ligeiramente acima de 1."""
    if check['estado'] == NAO_VERIFICADO or check['valor'] is None or check['limite'] is None:
        return None
    v, lim = check['valor'], check['limite']
    if check['verificacao'].startswith('FS') or check['verificacao'] == 'Capacidade de carga':
        u = math.inf if v <= 0 else (0. if math.isinf(v) else lim / v)
    else:
        u = math.inf if math.isinf(v) else abs(v) / lim
    if check['estado'] == NAO_ATENDE and u <= 1.:
        u = 1. + 1e-6
    return u


def _u_max(checks):
    us = [u for u in (utilizacao(c) for c in checks) if u is not None]
    return max(us) if us else 0.


def _atende(checks):
    return all(c['estado'] != NAO_ATENDE for c in checks)


# ============================================================================= 2b. estabilidade
def _posicoes_a(seg, B, t, passo, a_min=0.):
    """Posições do fuste a buscar: L-EXT a = B − t (D-05); L-INT a de a_min a B − t − passo
    (talão >= 1 passo)."""
    if seg['typology'] == 'L-EXT':
        return [round(B - t, 4)]
    k0 = int(math.ceil(round(a_min / passo, 6)))
    n = int(round((B - t - passo) / passo + 1e-9))
    return [round(k * passo, 4) for k in range(k0, n + 1)]


def buscar_base(seg, t, h, opc, t_top=None):
    """Menor B (passo de 5 cm) que atende à estabilidade com t e h fixos; no L-INT a posição a de
    menor utilização entre as que atendem com esse B. Devolve {B, a, ok, u, checks, melhor}:
    `melhor` é a candidata de menor utilização (empate: menor volume) de toda a faixa, usada
    quando nada atende."""
    H, passo = seg['section']['wall_height'], opc['passo']
    B_max = round(math.floor(round(opc['B_max_razao'] * H / passo, 6)) * passo, 4)
    B = arred_cima(t + passo + (opc.get('a_min') or 0.) * (seg['typology'] == 'L-INT'), passo)
    melhor = None
    while B <= B_max + 1e-9:
        ok_B = []
        for a in _posicoes_a(seg, B, t, passo, opc.get('a_min') or 0.):
            cand = _geometria(copy.deepcopy(seg), B, a, t, h, t_top)
            v = _S.verificar_trecho(cand)
            u = _u_max(v['checks'])
            item = dict(B=B, a=a, u=u, checks=v['checks'], ok=_atende(v['checks']),
                        vol=volume_concreto(cand['section']))
            if melhor is None or (u, item['vol']) < (melhor['u'], melhor['vol']):
                melhor = item
            if item['ok']:
                ok_B.append(item)
        if ok_B:
            esc = min(ok_B, key=lambda it: (it['u'], it['a']))
            return dict(esc, melhor=melhor)
        B = round(B + passo, 4)
    return dict(melhor or dict(B=None, a=None, u=math.inf, checks=[], ok=False, vol=None),
                ok=False, melhor=melhor)


# ============================================================================= 3. armadura
BITOLAS_PRINCIPAL = _D.BITOLAS_SUGESTAO               # 8 a 25 mm (sugestão do 4.6)
BITOLAS_SECUNDARIA = (6.3,) + _D.BITOLAS_SUGESTAO     # face livre e distribuição


# Estructo (P.6c8b): as bitolas do escritório (critério `bitolas_disponiveis`) restringem as candidatas; None = as do
# app. ContextVar: vale só dentro de `bitolas_permitidas(...)` (o adaptador `fundacoes.muros.dimensionamento`).
_BITOLAS_PERMITIDAS = _cv.ContextVar('estructo_bitolas_permitidas', default=None)


class bitolas_permitidas:
    """`with bitolas_permitidas(lista):` as candidatas de `candidatos_barra` ficam nas Ø da lista."""
    def __init__(self, lista):
        self.lista = None if lista is None else tuple(float(b) for b in lista)

    def __enter__(self):
        self._tok = _BITOLAS_PERMITIDAS.set(self.lista)
        return self

    def __exit__(self, *exc):
        _BITOLAS_PERMITIDAS.reset(self._tok)
        return False


def candidatos_barra(h, bitolas, s_max, passo=.025, s_min=.10):
    """Opções (Ø, s) com Ø <= h/8 (NBR 6118:2026, 20.1) e s de s_min a s_max a cada 2,5 cm,
    em ordem crescente de área (empate: menor Ø). Estructo: só as Ø de `bitolas_permitidas`, se houver."""
    permitidas = _BITOLAS_PERMITIDAS.get()
    if permitidas is not None:
        bitolas = tuple(b for b in bitolas if any(abs(b - p) < 1e-9 for p in permitidas))
    out = []
    n = int(round((s_max - s_min) / passo + 1e-9))
    for phi in bitolas:
        if phi > h * 1000. / 8. + 1e-9:
            continue
        for k in range(n + 1):
            s = round(s_min + k * passo, 4)
            if s > s_max + 1e-9:
                break
            out.append(dict(diameter=phi, spacing=s, As=area_por_metro(phi, s) / 1e4))
    out.sort(key=lambda c: (round(c['As'], 10), c['diameter']))
    return out


def _sel(checks, elementos, nomes):
    return [c for c in checks if c['elemento'] in elementos and
            any(c['verificacao'].startswith(n) for n in nomes)]


# posição → (elementos, verificações que a armadura da posição resolve)
_ALVOS = dict(
    # item 8.67: com contrafortes, a haste é laje e a armadura vertical do fuste é a dela nas duas faces (as verificações
    # "vertical" do elemento 'haste (laje)'); antes o automático não as via e deixava Não atende
    stem_soil=(('fuste', 'haste (laje)'), ('Flexão — face do aterro', 'Fissuração (ELS-W)',
                                           'Detalhamento', 'Ancoragem fuste→base', 'Emenda do arranque (traspasse)',     # 8.77d
                                           'Flexão — vertical na base, face do aterro',
                                           'Fissuração — vertical na base, face do aterro')),
    stem_free=(('fuste', 'haste (laje)'), ('Face livre', 'Flexão — face livre', 'Flexão — vertical no vão, face livre',
                                           'Fissuração — vertical no vão, face livre')),
    base_bottom=(('ponta', 'talão', 'base'), ('Flexão — face inferior',
                                              'Fissuração (ELS-W) — face inferior',
                                              'Detalhamento (Ø, espaçamento, As máx.) — face inferior')),
    base_top=(('ponta', 'talão', 'base', 'bloco'), ('Flexão — face superior',
                                           'Fissuração (ELS-W) — face superior',
                                           'Detalhamento (Ø, espaçamento, As máx.) — face superior')),
    # item 8.77d: com o arranque, a distribuição do fuste é a armadura transversal da emenda (NBR 6118:2026, 9.5.2.4.1)
    distribution=(('fuste', 'base'), ('Armadura de distribuição', 'Emenda do arranque — armadura transversal')),
)


def _dimensionar(seg, opc):
    return _D.dimensionar_trecho(seg, emenda_fuste=opc.get('emenda_fuste'))


S_MAX_DIST_PRATICA = .25   # m — prática (D-37): distribuição a no máximo 25 cm (norma: 33 cm)


def _lista_posicao(pos, seg):
    sec, r = seg['section'], seg['reinforcement']
    t_min = min(sec['t_top'], sec['t_base'])
    if pos == 'stem_soil':
        return candidatos_barra(t_min, BITOLAS_PRINCIPAL, min(_D.S_MAX_PRINCIPAL, 2 * t_min))
    if pos == 'stem_free':
        return candidatos_barra(t_min, BITOLAS_SECUNDARIA, min(_D.S_MAX_PRINCIPAL, 2 * t_min))
    if pos in ('base_top', 'base_bottom'):
        hb = sec['base_height']
        return candidatos_barra(hb, BITOLAS_PRINCIPAL, min(_D.S_MAX_PRINCIPAL, 2 * hb))
    # distribuição: Ø <= Ø da principal de cada peça (fuste: face do aterro; base: a face de
    # maior área, como na D-35) e s <= 25 cm — prática (D-37), além da Tab. 19.1/20.1
    h = min(t_min, sec['base_height'])
    base_pr = max((r['base_top'], r['base_bottom']),
                  key=lambda b: area_por_metro(b['diameter'], b['spacing']))
    phi_max = min(r['stem_soil']['diameter'], base_pr['diameter'])
    bit = tuple(b for b in BITOLAS_SECUNDARIA if b <= phi_max + 1e-9)
    return candidatos_barra(h, bit, S_MAX_DIST_PRATICA)


def sugerir_armadura(seg, opc):
    """Escolhe Ø/espaçamento de cada posição (item 3 do docstring). Devolve
    (reinforcement, dimensionamento, posições sem opção que atenda)."""
    seg = copy.deepcopy(seg)
    r = seg['reinforcement']
    sem_opcao = set()
    for _ in range(2):
        for pos in ('stem_soil', 'stem_free', 'base_bottom', 'base_top', 'distribution'):
            elementos, nomes = _ALVOS[pos]
            escolhido = None
            # atalho de desempenho: pula as opções com área bem abaixo da As,nec já calculada
            # (90 % dela — a As,nec muda pouco com o Ø pelo d); a verificação é sempre a completa
            dim0 = _dimensionar(seg, opc)
            nec = [x.get('As_nec') for x in _sel(dim0['checks'], elementos, nomes)
                   if x.get('As_nec') is not None]
            piso = .9 * max(nec) if nec else 0.
            for c in _lista_posicao(pos, seg):
                if c['As'] < piso:
                    continue
                r[pos] = dict(diameter=c['diameter'], spacing=c['spacing'])
                dim = _dimensionar(seg, opc)
                alvo = _sel(dim['checks'], elementos, nomes)
                if all(x['estado'] != NAO_ATENDE for x in alvo):
                    escolhido = dict(r[pos])
                    break
            if escolhido is None:
                sem_opcao.add(pos)
                lst = _lista_posicao(pos, seg)
                if lst:                                   # fica com a maior área possível
                    c = lst[-1]
                    r[pos] = dict(diameter=c['diameter'], spacing=c['spacing'])
            else:
                sem_opcao.discard(pos)
                r[pos] = escolhido
    dim = _dimensionar(seg, opc)
    return r, dim, sem_opcao


# falhas estruturais → espessura a aumentar
def _espessura_a_aumentar(checks, sem_opcao):
    """'t', 'h' ou None conforme as verificações estruturais que não atendem: fuste → t; ponta,
    talão, base → h; ancoragem do fuste na base → h (o comprimento vertical vem da base); dente
    → nenhuma (fica na lista de falhas, com sugestão)."""
    # o dente (altura/largura) não é variável da busca: falha dele não muda t nem h
    falhas = [c for c in checks if c['estado'] == NAO_ATENDE and c['elemento'] != 'dente']
    if any(c['elemento'] == 'fuste' and c['verificacao'] == 'Ancoragem fuste→base'
           for c in falhas):
        return 'h'
    if any(c['elemento'] == 'fuste' for c in falhas) or sem_opcao & {'stem_soil', 'stem_free'}:
        return 't'
    if falhas or sem_opcao:
        return 'h'
    return None


# ============================================================================= API
def _resumo_check(c, origem):
    return dict(origem=origem, elemento=c.get('elemento', 'estabilidade'),
                verificacao=c['verificacao'], estado=c['estado'], valor=c['valor'],
                limite=c['limite'], detalhe=c['detalhe'])


def predimensionar(segment, opcoes=None):
    """Pré-dimensionamento de um trecho validado (item 4.8). `opcoes` completa
    `opcoes_padrao()`. Devolve {estado ('Atende' | 'Não atende' | 'Não verificado'), atende,
    proporcoes (Das), section (seção sugerida, completa), reinforcement (sugerida ou None),
    estabilidade (checks de verificar_trecho), dimensionamento (checks de dimensionar_trecho),
    FS {tombamento, deslizamento}, volume (m³/m), falhas [texto], sugestoes [texto], avisos,
    historico [texto pt-BR], opcoes}. A entrada não é alterada."""
    opc = opcoes_padrao()
    opc.update(opcoes or {})
    if opc['fuste'] not in ('prismatico', 'trapezoidal'):
        raise ValueError("opcoes['fuste'] deve ser 'prismatico' ou 'trapezoidal'.")
    if opc['espessuras'] not in ('das', 'minimas'):
        raise ValueError("opcoes['espessuras'] deve ser 'das' ou 'minimas'.")
    seg = validar_trecho(segment)
    sec0 = seg['section']
    H, tip, passo = sec0['wall_height'], seg['typology'], opc['passo']
    prop = proporcoes_iniciais(H, tip)
    hist = [f'Trecho {seg["name"]} ({tip}), h_muro = {_n(H)} m.',
            f'Proporções iniciais (Das, Fig. 8.3b): t topo {_n(prop["t_top"])} m, t pé '
            f'{_n(prop["t_base"])} m, base {_n(prop["h"])} m, ponta {_n(prop["a"])} m, B '
            f'{_n(prop["B"])} m (faixa {_n(prop["B_faixa"][0])}–{_n(prop["B_faixa"][1])} m).']

    if seg['foundation']['type'] != 'direct':
        hist.append('Fundação em estacas: o pré-dimensionamento por estabilidade não se aplica '
                    '(binário — Fase 6); seção mantida.')
        return dict(estado=NAO_VERIFICADO, atende=False, proporcoes=prop,
                    section=copy.deepcopy(sec0), reinforcement=None, estabilidade=[],
                    dimensionamento=[], FS=None, volume=volume_concreto(sec0),
                    falhas=['Fundação em estacas: pré-dimensionamento não aplicável (Fase 6).'],
                    sugestoes=[], avisos=[], historico=hist, opcoes=opc)

    if tip == 'L-EXT':
        opc['a_min'] = 0.
    elif opc['a_min'] is None:
        opc['a_min'] = prop['a']                    # Das: ponta ≈ 0,1H (D-37)
    elif not opc['a_min'] >= 0:
        raise ValueError("opcoes['a_min'] deve ser >= 0.")
    t_min = max(opc['t_min'], arred_cima(seg['materials']['cover_soil']
                                         + seg['materials']['cover_free'] + passo, passo))
    h_min = max(opc['h_min'], arred_cima(2 * seg['materials']['cover_soil'] + passo, passo))
    t_max = max(t_min, opc['t_max_razao'] * H)
    h_max = min(max(h_min, opc['h_max_razao'] * H), H - passo)
    trap = opc['fuste'] == 'trapezoidal'
    t_top = t_min if trap else None
    if opc['espessuras'] == 'das':
        # ponto de partida = proporções de Das (t pé ≈ 0,1H; base ≈ 0,1H), nunca abaixo dos
        # mínimos; só aumentam na busca (D-37)
        t, h = max(t_min, prop['t_base']), min(max(h_min, prop['h']), h_max)
    else:
        t, h = t_min, h_min
    hist.append(f'Busca: t de {_n(t_min)} a {_n(t_max)} m, h de {_n(h_min)} a {_n(h_max)} m, B '
                f'até {_n(opc["B_max_razao"])}·H = {_n(opc["B_max_razao"] * H)} m, passo '
                f'{_n(passo * 100, 0)} cm; ponta a >= {_n(opc["a_min"])} m; fuste {"trapezoidal (t topo = " + _n(t_min) + " m)" if trap else "prismático"}; '
                'critério: menor B (menor volume com t e h fixos), depois a de menor utilização (D-37).')

    tentativas = []
    final = None
    while t <= t_max + 1e-9 and h <= h_max + 1e-9:
        bb = buscar_base(seg, t, h, opc, t_top)
        if not bb['ok']:
            m = bb['melhor']
            falhas = [c['verificacao'] for c in (m['checks'] if m else []) if c['estado'] == NAO_ATENDE]
            hist.append(f't = {_n(t)} m, h = {_n(h)} m: nenhum B até {_n(opc["B_max_razao"] * H)} m '
                        f'atende à estabilidade (falha: {", ".join(falhas) or "—"}).')
            tentativas.append(dict(t=t, h=h, B=m['B'] if m else None, a=m['a'] if m else None,
                                   u=m['u'] if m else math.inf, vol=m['vol'] if m else math.inf,
                                   estab_ok=False))
            # aumentar t/h só ajuda o peso; se nada atende com o maior peso possível a busca
            # para (ver abaixo); aqui tenta-se ainda h maior (mais peso) até o limite
            if h + passo <= h_max + 1e-9:
                h = round(h + passo, 4)
                continue
            break
        cand = _geometria(copy.deepcopy(seg), bb['B'], bb['a'], t, h, t_top)
        hist.append(f't = {_n(t)} m, h = {_n(h)} m: menor B que atende à estabilidade = '
                    f'{_n(bb["B"])} m com a = {_n(bb["a"])} m (utilização máx. {_n(bb["u"], 3)}).')
        if opc['armadura']:
            r, dim, sem = sugerir_armadura(cand, opc)
            cand['reinforcement'] = r
        else:
            dim, sem = _dimensionar(cand, opc), set()
        ajuste = _espessura_a_aumentar(dim['checks'], sem)
        tentativas.append(dict(t=t, h=h, B=bb['B'], a=bb['a'], u=bb['u'],
                               vol=volume_concreto(cand['section']), estab_ok=True,
                               estrut_ok=ajuste is None, seg=cand, dim=dim))
        if ajuste is None:
            final = cand
            hist.append('Verificações estruturais (4.6/4.7) atendem com a armadura sugerida.'
                        if opc['armadura'] else 'Verificações estruturais (4.6/4.7) atendem.')
            break
        falhas = sorted({f"{c['elemento']}: {c['verificacao']}" for c in dim['checks']
                         if c['estado'] == NAO_ATENDE} | {f'sem bitola para {p}' for p in sem})
        hist.append(f'Estrutura não atende ({"; ".join(falhas)}) → aumentar '
                    f'{"t (fuste)" if ajuste == "t" else "h (base)"} em {_n(passo * 100, 0)} cm.')
        if ajuste == 't':
            t = round(t + passo, 4)
        else:
            h = round(h + passo, 4)

    if final is None:
        hist.append('Nenhuma combinação dentro dos limites atende a tudo: devolvida a melhor '
                    'tentativa (menor utilização; empate: menor volume).')
        com_seg = [x for x in tentativas if x.get('seg') is not None]
        if com_seg:
            final = min(com_seg, key=lambda x: (
                not x.get('estrut_ok', False),
                sum(c['estado'] == NAO_ATENDE for c in x['dim']['checks']), x['vol']))['seg']
        else:
            x = min(tentativas, key=lambda x: (x['u'], x['vol'])) if tentativas else None
            if x is None or x['B'] is None:
                final = copy.deepcopy(seg)
            else:
                final = _geometria(copy.deepcopy(seg), x['B'], x['a'], x['t'], x['h'], t_top)
                if opc['armadura']:
                    final['reinforcement'], _, _ = sugerir_armadura(final, opc)

    final = validar_trecho(final)
    est = _S.verificar_trecho(final)
    dim = _dimensionar(final, opc)
    checks_e = [_resumo_check(c, 'estabilidade') for c in est['checks']]
    checks_d = [_resumo_check(c, 'dimensionamento') for c in dim['checks']]
    todos = checks_e + checks_d
    estado = _S.pior_estado(c['estado'] for c in todos)
    falhas = [f"{c['elemento']}: {c['verificacao']} — {c['detalhe']}" for c in todos
              if c['estado'] == NAO_ATENDE]
    sug, avisos = _sugestoes(final, est, dim), list(est['avisos'])
    if (final['soil'].get('h_front') or 0.) < DAS_D_MIN - 1e-9:
        avisos.append(f'Das recomenda a face inferior da base a >= {_n(DAS_D_MIN)} m de '
                      'profundidade (solo à frente); o modelo não exige — verificar no projeto.')
    fs = {c['verificacao']: c['valor'] for c in est['checks']}
    s = final['section']
    hist.append(f'Sugestão: B = {_n(s["B"])} m, a = {_n(s["a"])} m, h = {_n(s["base_height"])} m, '
                f't = {_n(s["t_top"])}/{_n(s["t_base"])} m; volume {_n(volume_concreto(s), 3)} '
                f'm³/m; FS tombamento {_n(fs.get("FS tombamento", 0.))}, deslizamento '
                f'{_n(fs.get("FS deslizamento", 0.))}; estado: {estado}.')
    return dict(estado=estado, atende=estado != NAO_ATENDE, proporcoes=prop,
                section=copy.deepcopy(s),
                reinforcement=copy.deepcopy(final['reinforcement']) if opc['armadura'] else None,
                estabilidade=checks_e, dimensionamento=checks_d,
                FS=dict(tombamento=fs.get('FS tombamento'), deslizamento=fs.get('FS deslizamento')),
                volume=volume_concreto(s), falhas=falhas, sugestoes=sug, avisos=avisos,
                historico=hist, opcoes=opc)


def _sugestoes(seg, est, dim):
    """Sugestões em texto (nada é ligado automaticamente)."""
    out = []
    nomes = {c['verificacao'] for c in est['checks'] if c['estado'] == NAO_ATENDE}
    so, key = seg['soil'], seg['section']['key']
    if 'FS deslizamento' in nomes:
        if not so.get('passive'):
            out.append('Deslizamento: ligar o empuxo passivo (só se o solo à frente for '
                       'garantido) e o dente de deslizamento — sem passivo o dente não acrescenta '
                       'resistência (D-31). Não ligado automaticamente.')
        elif not key.get('enabled'):
            out.append('Deslizamento: ligar o dente de deslizamento (valores iniciais da D-15) '
                       'ou aumentar a altura do dente. Não ligado automaticamente.')
        else:
            out.append('Deslizamento: aumentar a altura do dente ou rever o solo de fundação.')
    if nomes & {'Excentricidade e/B', 'Tensão na base σmáx', 'Capacidade de carga',
                'FS tombamento'}:
        if seg['typology'] == 'L-EXT':
            out.append('Muro de divisa (L-EXT): a resultante sai do núcleo central — considerar '
                       'fundação em estacas (binário, Fase 6). Não alterado automaticamente.')
        else:
            out.append('Estabilidade da base: aumentar o limite de B (opção B_max_razao) ou '
                       'considerar fundação em estacas.')
    if 'FS deslizamento' in nomes and seg['typology'] == 'L-EXT':
        out.append('L-EXT sem talão: o peso estabilizante é só o concreto — estacas em binário '
                   '(Fase 6) costumam ser a solução.')
    if any(c['estado'] == NAO_ATENDE and c['elemento'] == 'dente' for c in dim['checks']):
        out.append('Dente: largura/altura não são variáveis da busca — ajustar o dente à mão '
                   '(cortante sem estribo pede largura maior).')
    if any(c['estado'] == NAO_ATENDE and c['elemento'] != 'dente' for c in dim['checks']):
        out.append('Estrutura: aumentar os limites de t/h (opções t_max_razao, h_max_razao) ou '
                   'o fck.')
    return out


def aplicar_sugestao(project, i, sugestao):
    """Novo projeto validado com a seção (e a armadura, se houver) da sugestão no trecho i. Não
    altera `project` nem `sugestao`."""
    p = _P.validate(project)
    if not 0 <= i < len(p['segments']):
        raise IndexError(f'Trecho {i} inexistente.')
    seg = p['segments'][i]
    seg['section'] = copy.deepcopy(sugestao['section'])
    if sugestao.get('reinforcement'):
        key = seg['reinforcement'].get('key')           # armadura do dente não é sugerida: mantém
        seg['reinforcement'] = copy.deepcopy(sugestao['reinforcement'])
        if key is not None:
            seg['reinforcement'].setdefault('key', copy.deepcopy(key))
    return _P.validate(p)
