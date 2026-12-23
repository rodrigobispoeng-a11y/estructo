"""Fundação em estacas em binário (item 6.1) — cálculo puro, sem Streamlit.

Tipologias L-INT-EST / L-EXT-EST da especificação: o trecho L-INT ou L-EXT com
`foundation.type = 'piles'`, duas linhas de estacas paralelas ao muro (frente em x_front, tardoz
em x_back), espaçamento longitudinal s em cada linha.

Unidades: kN, m, kPa. Resultantes POR METRO de muro (kN/m, kN·m/m); esforço POR ESTACA em kN.

Convenções (CLAUDE.md, murocalc/project.py, murocalc/estabilidade.py): x horizontal apontando
para o aterro, y vertical para cima, origem O na aresta inferior da base do lado externo
(x = 0, y = 0). Forças verticais V > 0 para baixo; empuxo horizontal H > 0 para fora do aterro
(sentido −x). Momento M_O em torno de O: M_O = Σ V·x − Σ H·y (estabilizante positivo) — o mesmo
M = Mv − Mt de `esforcos.base_caso`. A resultante corta a face inferior da base em x_R = M_O/N.
Cabeça das estacas no plano da face inferior da base (y = 0): é ali que se tomam os momentos.
Esforço axial nas estacas: COMPRESSÃO POSITIVA, TRAÇÃO NEGATIVA.

VERIFICAÇÃO (item 6.2a, `verificar_estacas`) — capacidades ADMISSÍVEIS POR ESTACA (kN) do bloco
`piles`, já com o FS do projeto geotécnico: `compression` (R_c), `tension` (R_t; 0 = não resiste
à tração) e `horizontal` (R_h, opcional), comparadas SÓ com o esforço da combinação
característica — NBR 6122:2022 (decisão do engenheiro, docs/DUVIDAS.md D-54). Capacidade None =
não informada → "Não verificado" (nada é inventado, D-12). Linha que nunca comprime (ou nunca
traciona) atende à compressão (à tração) sem precisar da capacidade.

MODELO — bloco rígido sobre estacas só com esforço axial (Alonso, U. R., *Dimensionamento de
Fundações Profundas*, cap. "Estaqueamentos": método clássico do bloco rígido; Velloso, D. A. &
Lopes, F. R., *Fundações*, vol. 2, cap. "Grupos de estacas"; NBR 6122:2022 — fundações
profundas): estacas da mesma seção e comprimento (mesma rigidez axial), articuladas no bloco.
Por metro de muro a linha i tem n_i = 1/s_i estacas/m:
  x_c = Σ n_i·x_i / Σ n_i                       (centroide do estaqueamento)
  M_c = M_O − N·x_c                             (momento em torno do centroide, mesmo sinal)
  P_i = N/Σ n + M_c·e_i / Σ n_j·e_j²,  e_i = x_i − x_c      (kN por estaca)
  F_i = n_i·P_i = P_i/s_i                       (kN/m da linha)
Com duas linhas o problema por metro é isostático (Σ F = N; Σ F·x = M_O): a fórmula acima
reproduz F_back = (M_O − N·x_front)/(x_back − x_front), qualquer que seja o espaçamento. M_c > 0
(resultante atrás do centroide) comprime mais o tardoz; no muro de divisa (L-EXT) a resultante
fica perto da ponta e o tardoz tende a TRACIONAR.

AÇÕES E COMBINAÇÕES — reaproveita `esforcos.preparar_base` (mesmas forças de
`estabilidade.forcas_verticais`, mesmo empuxo de `empuxo.empuxo_trecho`, mesma subpressão) e
`esforcos.fatores_possiveis` (NBR 8681:2003; NBR 6118:2026, Tab. 11.1/11.2; D-34):
- 'CARACTERISTICA' = fatores da combinação rara (permanentes, empuxo e água × 1,0; sobrecarga
  vertical e empuxo da sobrecarga, cada um × 0 ou 1; cunha da divisa 0 ou 1) — é a combinação
  característica Σ Fgk + Σ Fqk usada com a carga admissível da estaca (NBR 6122:2022, método
  de valores admissíveis; ver VERIFICAÇÃO acima);
- 'ELU' = cada grupo com o fator favorável ou desfavorável, todas as combinações (D-34).
Para cada combinação devolvem-se todos os casos e a envoltória (máximo e mínimo por linha).

HIPÓTESES (docs/DUVIDAS.md D-53; a favor da segurança onde não há regra na norma):
- todo o carregamento vai às estacas: a reação do solo sob o bloco/base é desprezada;
- subpressão U na face inferior da base (tensões totais, D-30) entra com o fator da água;
- solo sobre a ponta (desprezado na fundação direta, D-10) entra como ação "só onde
  desfavorável" (0 ou γg), porque comprime a linha da frente;
- H (empuxo + água) é registrado e repartido IGUALMENTE entre as estacas (mesma rigidez
  lateral): H_estaca = H/Σ n. Empuxo passivo à frente e atrito bloco-solo desprezados. O H por
  estaca é comparado com a capacidade horizontal informada; a flexão/armadura da estaca sob o
  H é do projeto da estaca (D-54);
- espaçamento mínimo entre estacas: SÓ 2,5·Ø (decisão do engenheiro de 2026-10-28 03:25Z, D-148,
  "mantenha apenas 2,5Ø"), entre as linhas (e) e ao longo do muro (s de cada linha) — os antigos
  avisos de prática de 3Ø (D-53 item 8) saíram.

GEOMETRIA TRANSVERSAL PADRONIZADA (item 8.34a; decisão do engenheiro de 2026-10-28, D-148):
- folga face da estaca–face do bloco = 0,10 m na frente e no tardoz → eixos em
  x_front = Ø/2 + 0,10 e x_back = B − (Ø/2 + 0,10) (x medido da face externa da base, x = 0);
- distância entre eixos e = x_back − x_front = B − Ø − 0,20 (uma só medida informada: B ou e;
  a outra é derivada, B = e + Ø + 0,20);
- e >= 2,5·Ø obrigatório (B >= 3,5·Ø + 0,20): a entrada que viola é recusada na tela e um
  arquivo que viola abre com a verificação "Estacas — distância entre eixos" Não atende;
- s >= 2,5·Ø ao longo do muro, em cada linha (mesmo padrão): "Estacas — espaçamento ao longo do
  muro".
Os x_front/x_back gravados no bloco `piles` são derivados (project.validate os reescreve).
"""
import itertools
import math

from estructo.fundacoes.muros.motor import esforcos as _F
from estructo.fundacoes.muros.motor import unidades as _U  # item 8.78b: textos no sistema da tela

COMBINACOES = ('CARACTERISTICA', 'ELU')
_FATORES_DE = dict(CARACTERISTICA='RARA', ELU='ELU')   # fatores de esforcos.fatores_possiveis
G_SOLO_PONTA = 'solo_ponta'                            # grupo extra (0 / γg; D-53)
_NATUREZA = dict(_F.NATUREZA, **{G_SOLO_PONTA: 'g0'})
_TOL = 1e-9

PONTO_REFERENCIA = ('O = aresta inferior da base do lado externo (x = 0, y = 0); M_O = Σ V·x − '
                    'Σ H·y, estabilizante positivo; cabeça das estacas em y = 0')
_FONTE = ('Bloco rígido com estacas só axiais (Alonso, Dimensionamento de Fundações Profundas; '
          'Velloso & Lopes, Fundações, vol. 2; NBR 6122:2022)')

# item 8.72 (D-203, decisão do engenheiro de 2026-11-04: "Envoltória: sem q, só cunha"): casos
# extras para a TRAÇÃO e a compressão mínima, com o solo estabilizante reduzido à cunha do talão
# e a sobrecarga do talão nula; a envoltória das estacas é o pior das duas variantes
ENVOLTORIA_CUNHA = True        # False = só a variante do bloco (o modelo de antes do 8.72; fixture dos testes)
VARIANTE_BLOCO = 'bloco'
VARIANTE_CUNHA = 'cunha'
ROTULO_VARIANTE = {VARIANTE_BLOCO: 'solo sobre o talão inteiro',
                   VARIANTE_CUNHA: 'solo só da cunha do talão e sem q no talão (D-203)'}


def _n(v, casas=2):
    return f'{v:.{casas}f}'.replace('.', ',')


def _finito(nome, v):
    if v is None or isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f'{nome}: número finito obrigatório.')
    return float(v)


# ============================================================================ núcleo
def reacoes_binario(N, M, x_front, x_back, s_front, s_back=None, H=0.):
    """Esforço por estaca de duas linhas sob bloco rígido (estacas só axiais).

    N (kN/m, > 0 para baixo), M = M_O (kN·m/m, em torno de x = 0, y = 0, estabilizante +),
    H (kN/m, horizontal); x_front < x_back (m); s_front, s_back (m, espaçamento longitudinal de
    cada linha; s_back None = s_front).
    P_i = N/Σn + M_c·e_i/Σ n·e² com n_i = 1/s_i, x_c = Σn·x/Σn, M_c = M − N·x_c (Alonso; Velloso
    & Lopes, vol. 2 — ver o cabeçalho). Devolve {n_front, n_back (estacas/m), x_c, e_front,
    e_back, soma_ne2, M_c, x_R, F_front, F_back (kN/m), P_front, P_back (kN; compressão +),
    H, H_estaca (kN)}."""
    N, M, H = _finito('N', N), _finito('M', M), _finito('H', H)
    xf, xb = _finito('x_front', x_front), _finito('x_back', x_back)
    sf = _finito('s_front', s_front)
    sb = sf if s_back is None else _finito('s_back', s_back)
    if sf <= 0 or sb <= 0:
        raise ValueError('Espaçamento longitudinal das estacas deve ser > 0.')
    if xb - xf <= _TOL:
        raise ValueError('A linha do tardoz (x_back) deve ficar além da linha da frente '
                         '(x_front): linhas coincidentes ou invertidas não formam binário.')
    nf, nb = 1. / sf, 1. / sb
    nt = nf + nb
    xc = (nf * xf + nb * xb) / nt
    ef, eb = xf - xc, xb - xc
    sne2 = nf * ef ** 2 + nb * eb ** 2
    Mc = M - N * xc
    Pf = N / nt + Mc * ef / sne2
    Pb = N / nt + Mc * eb / sne2
    return dict(n_front=nf, n_back=nb, x_c=xc, e_front=ef, e_back=eb, soma_ne2=sne2, M_c=Mc,
                x_R=(M / N if abs(N) > _TOL else math.nan), F_front=nf * Pf, F_back=nb * Pb,
                P_front=Pf, P_back=Pb, H=H, H_estaca=H / nt)


def console_da_linha(x, a, xt, lint, tol=1e-9):
    """Console em que o eixo x de uma linha de estacas cai: 'ponta' (x < a), 'talão' (x > a +
    t_base = xt, só se L-INT) ou None (sob o fuste, a <= x <= xt — a reação vai direto ao fuste,
    sem console; item 6.2b/6.3b, D-55/D-57). Usada pelo detalhamento (feixes) e pela
    verificação (dimensionamento, D-57 item 8: face sem estaca sob o console fica "Não
    verificado")."""
    if x < a - tol:
        return 'ponta'
    if lint and x > xt + tol:
        return 'talão'
    return None


# ============================================================================ trecho
COMPRIMENTO_PADRAO = 4.0       # m — valor inicial editável (hipótese de valor usual, não normativo; D-56)
# item 8.34a (decisão do engenheiro de 2026-10-28, D-148): folga padronizada entre a face da estaca
# e a face do bloco, na frente e no tardoz, e distância mínima entre eixos das duas linhas
FOLGA_FACE_ESTACA = 0.10       # m
E_MIN_FATOR = 2.5              # e >= 2,5·Ø


def eixos_estacas(D, B):
    """Eixos das duas linhas pela folga padronizada (D-148): x_front = Ø/2 + 0,10 e x_back =
    B − (Ø/2 + 0,10), medidos da face externa da base (x = 0, convenção do CLAUDE.md)."""
    borda = D / 2. + FOLGA_FACE_ESTACA
    return round(borda, 9), round(B - borda, 9)


def distancia_entre_eixos(D, B):
    """e = x_back − x_front = B − Ø − 2·0,10 (D-148)."""
    return round(B - D - 2. * FOLGA_FACE_ESTACA, 9)


def largura_da_base(e, D):
    """B = e + Ø + 2·0,10 (D-148): a largura da base quando o usuário informa e."""
    return round(e + D + 2. * FOLGA_FACE_ESTACA, 9)


def e_minimo(D):
    """Distância mínima entre eixos das linhas: 2,5·Ø (decisão do engenheiro, D-148)."""
    return round(E_MIN_FATOR * D, 9)


def B_minimo(D):
    """Menor largura de base com e = 2,5·Ø: B = 3,5·Ø + 0,20 (Ø 0,30 → 1,25 m)."""
    return largura_da_base(e_minimo(D), D)


def checar_e_minimo(D, B):
    """Regra de ENTRADA (telas Fundação e Muro): ValueError com a mensagem para o usuário se
    e = B − Ø − 0,20 < 2,5·Ø. O arquivo já gravado que viola a regra não é recusado: a
    verificação `verificar_distancia_eixos` fica "Não atende" (D-148)."""
    e, em = distancia_entre_eixos(D, B), e_minimo(D)
    if e < em - 1e-6:
        raise ValueError(f'distância entre eixos das estacas e = B − Ø − 0,20 = {_n(e)} m menor que '
                         f'2,5·Ø = {_n(em)} m (Ø {_n(D)} m): use B ≥ {_n(B_minimo(D))} m ou e ≥ '
                         f'{_n(em)} m (folga de 10 cm entre a face da estaca e a do bloco — D-148).')


def espacamentos_das_linhas(pl):
    """Espaçamento ao longo do muro de cada linha: {'da frente': s_f, 'do tardoz': s_b}
    (`spacing_front`/`spacing_back` None = `spacing`)."""
    s = pl.get('spacing')
    return {'da frente': s if pl.get('spacing_front') is None else pl['spacing_front'],
            'do tardoz': s if pl.get('spacing_back') is None else pl['spacing_back']}


def checar_s_minimo(D, espacamentos):
    """Regra de ENTRADA: s >= 2,5·Ø ao longo do muro em cada linha (decisão do engenheiro de
    2026-10-28 03:25Z, D-148). ValueError com a mensagem; arquivo gravado que viola abre com a
    verificação `verificar_espacamento_longitudinal` Não atende."""
    sm = e_minimo(D)
    iguais = len({s for s in espacamentos.values()}) == 1
    for nome, s in espacamentos.items():
        # s < Ø (estacas sobrepostas) fica com a mensagem da validação (`geometria_estacas`)
        if s is None or not isinstance(s, (int, float)) or s < D - _TOL:
            continue
        if s < sm - 1e-6:
            onde = 'ao longo do muro' if iguais else f'ao longo do muro da linha {nome}'
            raise ValueError(f'espaçamento {onde} s = {_n(s)} m menor que 2,5·Ø = {_n(sm)} m '
                             f'(Ø {_n(D)} m): use s ≥ {_n(sm)} m ou reduza Ø (D-148).')


def checar_entrada_trecho(segment):
    """Regras de entrada da tela (B na página Muro; B, e, Ø, espaçamentos e troca para estacas na
    página Fundação): e >= 2,5·Ø (`checar_e_minimo`) e s >= 2,5·Ø em cada linha
    (`checar_s_minimo`); nada se a fundação não é em estacas."""
    f = segment.get('foundation') or {}
    if f.get('type') == 'piles' and isinstance(f.get('piles'), dict):
        pl = f['piles']
        checar_e_minimo(pl['diameter'], segment['section']['B'])
        checar_s_minimo(pl['diameter'], espacamentos_das_linhas(pl))


def geometria_estacas(pl, B):
    """Regras de geometria do bloco `piles` (uma só implementação, usada por `dados_estacas` e
    por `murocalc.project.validate`, item 6.3a). Devolve {diametro, s_front, s_back, x_front,
    x_back, comprimento}; ValueError com mensagem para o usuário se inválida.
    - Ø > 0; `spacing` > 0; espaçamento de cada linha (`spacing_front`/`spacing_back`, ausente
      ou None = `spacing`) > 0 e >= Ø (senão as estacas se sobrepõem na linha);
    - eixos DERIVADOS de Ø e B pela folga de 0,10 m (item 8.34a, D-148; `eixos_estacas`): os
      x_front/x_back gravados no bloco são ignorados; e = B − Ø − 0,20 >= Ø (senão as estacas das
      duas linhas se sobrepõem: a base não comporta as duas linhas). e >= 2,5·Ø NÃO é exigido aqui (arquivo que viola abre e a
      verificação fica Não atende; a tela recusa — `checar_e_minimo`);
    - comprimento `length` (m) > 0; ausente/None = não informado (devolvido None).
    s >= 2,5·Ø também não é exigido aqui (mesmo padrão de e: verificação e regra de entrada)."""
    D = _finito('Diâmetro da estaca', pl.get('diameter'))
    if D <= 0:
        raise ValueError('Diâmetro da estaca deve ser > 0.')
    s = _finito('Espaçamento longitudinal', pl.get('spacing'))
    if s <= 0:
        raise ValueError('Espaçamento longitudinal deve ser > 0.')
    linhas = {}
    for chave, nome in (('spacing_front', 'da linha da frente'), ('spacing_back', 'da linha do tardoz')):
        if pl.get(chave) is None:          # linha com o espaçamento comum: a mensagem fala dele
            if s < D - _TOL:
                raise ValueError(f'Espaçamento ao longo do muro ({_n(s)} m) menor que o diâmetro '
                                 f'({_n(D)} m): estacas sobrepostas.')
            linhas[chave] = s
            continue
        v = _finito(f'Espaçamento {nome}', pl[chave])
        if v <= 0:
            raise ValueError(f'Espaçamento longitudinal {nome} deve ser > 0.')
        if v < D - _TOL:
            raise ValueError(f'Espaçamento longitudinal {nome} ({_n(v)} m) menor que o diâmetro '
                             f'({_n(D)} m): estacas sobrepostas.')
        linhas[chave] = v
    B = _finito('Largura da base B', B)
    xf, xb = eixos_estacas(D, B)
    e = round(xb - xf, 9)                          # = B − Ø − 0,20 (distancia_entre_eixos)
    # e < Ø: as estacas das duas linhas se sobrepõem fisicamente (mesma regra do s < Ø ao longo do
    # muro) — recusado na validação; Ø <= e < 2,5·Ø abre com a verificação Não atende (D-148)
    if e < D - _TOL:
        raise ValueError(f'A base não comporta as duas linhas de estacas: com Ø {_n(D)} m e a folga '
                         f'de 0,10 m entre a face da estaca e a do bloco, e = B − Ø − 0,20 = {_n(e)} m '
                         f'< Ø (estacas sobrepostas; precisa ser ≥ 2,5·Ø = {_n(e_minimo(D))} m, '
                         f'B ≥ {_n(B_minimo(D))} m — D-148).')
    L = pl.get('length')
    if L is not None:
        L = _finito('O comprimento da estaca', L)
        if L <= 0:
            raise ValueError('O comprimento da estaca deve ser > 0 (m).')
    return dict(diametro=D, s_front=linhas['spacing_front'], s_back=linhas['spacing_back'],
                x_front=xf, x_back=xb, comprimento=L, e=e, e_min=e_minimo(D),
                folga=FOLGA_FACE_ESTACA)


def dados_estacas(segment):
    """Geometria das estacas de um trecho validado em estacas, com o espaçamento de cada linha
    (`spacing_front`/`spacing_back` opcionais no bloco piles; ausentes ou None = `spacing`) e o
    comprimento (`length`, m; None se ausente). ValueError se a fundação não é em estacas ou a
    geometria é inválida (regras de `geometria_estacas`)."""
    f = segment.get('foundation') or {}
    if f.get('type') != 'piles' or not isinstance(f.get('piles'), dict):
        raise ValueError(f"Trecho {segment.get('name', '')}: fundação não é em estacas — o "
                         'binário só se aplica a fundação em estacas.')
    pl = f['piles']
    B = segment['section']['B']
    g = geometria_estacas(pl, B)
    sf, sb = g['s_front'], g['s_back']
    return dict(tipo=pl.get('kind'), diametro=g['diametro'], x_front=g['x_front'],
                x_back=g['x_back'], s_front=sf, s_back=sb, n_front=1. / sf, n_back=1. / sb, B=B,
                comprimento=g['comprimento'], e=g['e'], e_min=g['e_min'], folga=g['folga'])


def borda_minima_estaca(D):
    """Distância mínima de prática do eixo da estaca à borda (D-53 item 8; D-57 item 6):
    máx(Ø; Ø/2 + 0,15). Usada tanto no aviso transversal (`avisos_geometria`) quanto na
    primeira/última estaca de cada linha ao longo do trecho (`estacas_da_linha`)."""
    return max(D, D / 2. + 0.15)


def estacas_da_linha(L, s, D, e0=0., e1=0., b0=None, b1=None):
    """Estacas de UMA linha ao longo de um trecho de comprimento L (m, linha de referência da
    planta), espaçamento nominal s (m), diâmetro D (m) — regra de ponta (item 6.3b, D-57):
    - a linha ocupa de t = −e0 a t = L + e1: e0/e1 (m, negativos se encurta) são o avanço dessa
      linha além da referência em cada extremo, pela meia-esquadria do canto (D-22;
      `detalhamento.estacas_projeto`); na ponta livre e0 = e1 = 0;
    - a PRIMEIRA e a ÚLTIMA estaca ficam a `b0`/`b1` (m; padrão `borda_minima_estaca`(D)) dos
      extremos DA LINHA, nunca sobre o vértice nem na face do bloco;
    - o vão útil é dividido em ⌈vão/s⌉ vãos iguais, espaçamento real ≤ s; se o real ficasse < D
      (estacas sobrepostas) tiram-se estacas, e o espaçamento real PASSA de s (`acima_nominal`
      True: o chamador deve recalcular o bloco com o s real, D-57);
    - linha curta demais (vão útil ≤ 0): uma estaca a meio da linha.
    Devolve {n, s_real, borda (mínima), b0, b1, ts (m, a partir do vértice inicial),
    acima_nominal}."""
    borda = borda_minima_estaca(D)
    b0 = borda if b0 is None else b0
    b1 = borda if b1 is None else b1
    a, b = -e0, L + e1
    vao = (b - b1) - (a + b0)
    um = dict(n=1, s_real=None, borda=borda, b0=b0, b1=b1, ts=[(a + b) / 2.], acima_nominal=False)
    if vao <= _TOL:
        return um
    vaos = max(1, math.ceil(vao / s - 1e-9))
    while vaos > 1 and vao / vaos < D - _TOL:
        vaos -= 1
    if vao / vaos < D - _TOL:
        return um
    s_real = vao / vaos
    return dict(n=vaos + 1, s_real=s_real, borda=borda, b0=b0, b1=b1,
                ts=[a + b0 + k * s_real for k in range(vaos + 1)],
                acima_nominal=s_real > s + _TOL)


def estacas_do_trecho(est, L, ext=None, b0=None, b1=None):
    """Estacas das duas linhas de um trecho de comprimento L (`estacas_da_linha` por linha, cada
    uma com o seu espaçamento s_front/s_back — D-57). `est` = `dados_estacas`; `ext` =
    {'frente': (e0, e1), 'tardoz': (e0, e1)} avanço de cada linha na meia-esquadria (padrão 0);
    `b0`/`b1` = borda nos extremos (padrão a mínima). Sem `ext`, linhas com o mesmo espaçamento
    têm as MESMAS estações (`comum` True)."""
    D = est['diametro']
    ext = ext or {}
    f = estacas_da_linha(L, est['s_front'], D, *ext.get('frente', (0., 0.)), b0, b1)
    if abs(est['s_front'] - est['s_back']) <= _TOL and ext.get('frente') == ext.get('tardoz'):
        b = f
    else:
        b = estacas_da_linha(L, est['s_back'], D, *ext.get('tardoz', (0., 0.)), b0, b1)
    return dict(frente=f, tardoz=b, comum=b is f, n_total=f['n'] + b['n'])


def avisos_geometria(est):
    """Avisos de prática do espaçamento: NENHUM desde a decisão do engenheiro de 2026-10-28 03:25Z
    (D-148, "mantenha apenas 2,5Ø"). Os avisos de 3Ø (longitudinal e entre as linhas) e de borda
    máx(Ø; Ø/2 + 0,15) da D-53 item 8 saíram; a única regra de espaçamento é 2,5·Ø, como
    verificação (`verificar_distancia_eixos`, `verificar_espacamento_longitudinal`). Mantida (lista
    vazia) para quem lê `binario_trecho()['avisos_geometria']`."""
    return []


def acoes_trecho(segment, subpressao='linear'):
    """Grupos de ações por metro para o binário, a partir de `esforcos.preparar_base`:
    {grupos {grupo: {V, Mv, Mt, H}}, U, M_U, dados}. V > 0 para baixo, Mv = V·x, Mt = H·y
    (tombador), H > 0 para fora do aterro. Acrescenta o solo sobre a ponta (grupo 'solo_ponta',
    só onde desfavorável — D-53)."""
    dados = _F.preparar_base(segment, subpressao)
    emp, emp0 = dados['empuxo'], dados['empuxo_sem_sobrecarga']
    grupos = {g: dict(v, H=0.) for g, v in dados['grupos'].items()}
    grupos[_F.G_EMPUXO]['H'] = emp0['Eh']
    grupos[_F.G_Q_EMPUXO]['H'] = emp['Eh'] - emp0['Eh']
    grupos[_F.G_AGUA]['H'] = emp['agua']['Uh']
    sp = dict(V=0., Mv=0., Mt=0., H=0.)
    for f in dados['forcas']:
        if f['grupo'] == 'solo_ponta':
            sp['V'] += f['V']
            sp['Mv'] += f['M']
    grupos[G_SOLO_PONTA] = sp
    return dict(grupos=grupos, U=dados['U'], M_U=dados['M_U'], dados=dados, topo=dados['topo'])


def recorte_cunha(segment):
    """Recorte da cunha do talão (item 8.72, D-203): função pts → parte do polígono (anti-horário)
    do lado do fuste do plano que sai do fim do talão (x = B, topo da base) e sobe para o fuste a
    θ = 45° − φ'/2 da vertical (45° + φ'/2 da horizontal) — o segundo plano de ruptura de Rankine
    no muro de flexão de talão curto (Das, *Principles of Foundation Engineering*, cap. de muros de
    flexão; a mesma cunha do GEO5 "calcular com inclinação", reconstruída em
    docs/validacao-geo5/cunha_geo5.py e conferida nos casos 1 e 5a). φ' = o MENOR das camadas
    (com camadas; senão o do solo): θ maior, plano mais deitado, cunha menor e tração maior — a
    favor da segurança (revisão do 8.72). Devolve (recortar, θ, φ')."""
    from estructo.fundacoes.muros.motor import estabilidade as _S
    sec, so = segment['section'], segment['soil']
    camadas = so.get('layers') or ()
    phi = min(float(k['phi']) for k in camadas) if camadas else float(so['phi'])
    t = math.tan(math.radians(45. - phi / 2.))
    B, hb = float(sec['B']), float(sec['base_height'])

    def f(p):                                   # > 0 além do plano (lado do aterro)
        return p[0] + (p[1] - hb) * t - B

    def corte(p, q):
        u = f(p) / (f(p) - f(q))
        return (p[0] + u * (q[0] - p[0]), p[1] + u * (q[1] - p[1]))

    def recortar(pts):
        out = _S._recortar([tuple(p) for p in pts], lambda p: f(p) <= 1e-12, corte)
        return out if len(out) >= 3 else []
    return recortar, 45. - phi / 2., phi


def cunha_talao(segment):
    """Solo da cunha sobre o talão (item 8.72, D-203), por metro: o polígono do solo sobre o talão
    (`secao.poligonos_solo`) recortado por `recorte_cunha`, pesado por faixa de camada/NA
    (`estabilidade._pesar_solo`). Devolve {V, M (= ΣV·x, em torno de O), x, theta, phi, pontos}
    ou None (sem talão: L-EXT)."""
    from estructo.fundacoes.muros.motor import empuxo as _E
    from estructo.fundacoes.muros.motor import estabilidade as _S
    from estructo.fundacoes.muros.motor import secao as _G
    sec, so, tip = segment['section'], segment['soil'], segment['typology']
    if tip != 'L-INT':
        return None
    talao = _G.poligonos_solo(sec, tip, so).get('solo_talao')
    if talao is None:
        return None
    recortar, theta, phi = recorte_cunha(segment)
    pts = recortar(talao['pontos'])
    if not pts:
        return None
    na, _ = _E.na_de_calculo(segment)
    fs = _S._pesar_solo(dict(pontos=pts), so, na, 'solo_cunha_talao', 'Cunha de solo sobre o talão',
                        _S.USO_SEMPRE, 'D-203')
    V = sum(x['V'] for x in fs)
    M = sum(x['M'] for x in fs)
    return dict(V=V, M=M, x=M / V if V > _TOL else math.nan, theta=theta, phi=phi, pontos=pts)


def _acoes_cunha(acoes, cunha):
    """Os grupos de `acoes_trecho` com o solo estabilizante só da cunha e a sobrecarga vertical
    do talão nula (ação variável favorável = 0, NBR 8681:2003, 5.1.4) — item 8.72, D-203."""
    g = {k: dict(v) for k, v in acoes['grupos'].items()}
    g[_F.G_SOLO] = dict(V=cunha['V'], Mv=cunha['M'], Mt=0., H=0.)
    g[_F.G_Q_VERTICAL] = dict(V=0., Mv=0., Mt=0., H=0.)
    return dict(acoes, grupos=g)


def _presentes(acoes):
    pres = [g for g, v in acoes['grupos'].items()
            if max(abs(v['V']), abs(v['Mv']), abs(v['Mt']), abs(v['H'])) > 1e-12]
    if acoes['U'] > 1e-12 and _F.G_AGUA not in pres:
        pres.append(_F.G_AGUA)
    return [g for g in _NATUREZA if g in pres]


def casos_binario(acoes, est, criteria, combinacao, variante=VARIANTE_BLOCO):
    """Todos os casos da combinação ('CARACTERISTICA' ou 'ELU'): produto dos fatores possíveis
    de cada grupo presente (esforcos.fatores_possiveis; NBR 8681:2003, D-34). Cada caso leva a
    `variante` das ações (item 8.72: 'bloco' ou 'cunha')."""
    if combinacao not in COMBINACOES:
        raise ValueError(f"Combinação deve ser uma de: {', '.join(COMBINACOES)}.")
    fp = _F.fatores_possiveis(criteria, _FATORES_DE[combinacao])
    gs = _presentes(acoes)
    casos = []
    # P.6c9d (D-2721): e as resultantes extremas das peças no topo do fuste
    for fs, topo in itertools.product(itertools.product(*(fp[_NATUREZA[g]] for g in gs)), _F.topo_resultantes(acoes.get('topo'), fp)):
        fat = dict(zip(gs, fs))
        # N = Σγ·V − γw·U; M_O = Σγ·(Mv − Mt) − γw·M_U; H = Σγ·H (mesma conta da base direta)
        N, M, H = _F.resultantes_caso(acoes['grupos'], acoes['U'], acoes['M_U'], fat)
        N, M = N + topo[0], M + topo[1]
        r = reacoes_binario(N, M, est['x_front'], est['x_back'], est['s_front'], est['s_back'],
                            H=H)
        r.update(fatores=fat, N=N, M_O=M, variante=variante)
        casos.append(r)
    return casos


def _envoltoria(casos):
    def lado(chave):
        imax = max(range(len(casos)), key=lambda i: casos[i][chave])
        imin = min(range(len(casos)), key=lambda i: casos[i][chave])
        return dict(P_max=casos[imax][chave], caso_max=imax,
                    variante_max=casos[imax].get('variante', VARIANTE_BLOCO),
                    P_min=casos[imin][chave], caso_min=imin,
                    variante_min=casos[imin].get('variante', VARIANTE_BLOCO))
    ih = max(range(len(casos)), key=lambda i: abs(casos[i]['H_estaca']))
    return dict(frente=lado('P_front'), tardoz=lado('P_back'),
                H_estaca_max=casos[ih]['H_estaca'], caso_H=ih, H_max=casos[ih]['H'])


def binario_trecho(segment, subpressao='linear'):
    """Binário de estacas de um trecho validado (project.validate) com fundação em estacas.

    Devolve {estacas (geometria, s e n de cada linha), ponto_referencia, U, acoes, cunha
    (`cunha_talao`; None sem talão), combinacoes {'CARACTERISTICA'|'ELU': {casos [{fatores, N,
    H, M_O, x_R, M_c, F_front, F_back, P_front, P_back, H_estaca, variante, ...}] (os da variante
    'cunha' depois dos da 'bloco', item 8.72), frente {P_max, P_min, caso_max, caso_min,
    variante_max, variante_min},
    tardoz {...}, H_estaca_max, H_max, caso_H}}, tracao (alguma linha tracionada em alguma
    combinação), capacidades {compressao, tracao} (como informadas; `verificar_estacas`),
    avisos, avisos_geometria, hipoteses}. Não altera o trecho."""
    est = dados_estacas(segment)
    acoes = acoes_trecho(segment, subpressao)
    cunha = cunha_talao(segment) if ENVOLTORIA_CUNHA else None
    acoes_c = None if cunha is None else _acoes_cunha(acoes, cunha)
    combs = {}
    for nome in COMBINACOES:
        cs = casos_binario(acoes, est, segment['criteria'], nome)
        if acoes_c is not None:         # item 8.72 (D-203): envoltória com a variante da cunha
            cs += casos_binario(acoes_c, est, segment['criteria'], nome, VARIANTE_CUNHA)
        combs[nome] = dict(casos=cs, **_envoltoria(cs))
    av_geo = avisos_geometria(est)
    avisos = list(av_geo)
    tracao = False
    for nome, c in combs.items():
        rot = 'característica' if nome == 'CARACTERISTICA' else 'ELU'
        for lado, txt in (('frente', 'da frente'), ('tardoz', 'do tardoz')):
            if c[lado]['P_min'] < -1e-9:
                tracao = True
                avisos.append(f'Combinação {rot}: estaca {txt} com tração de '
                              f'{_n(_U.vt(-c[lado]["P_min"], 'forca'), _U.ct(2))} {_U.ut('forca')} — ver a verificação à tração; a '
                              'ancoragem da armadura da estaca no bloco não é verificada pelo '
                              'programa (D-54).')
    if segment['typology'] == 'L-EXT' and tracao:
        avisos.append('Muro de divisa (L-EXT): sem solo sobre o talão a resultante fica perto da '
                      'ponta e o binário traciona a linha do tardoz.')
    pl = segment['foundation']['piles']
    hip = ['Bloco rígido, estacas só com esforço axial e mesma rigidez: P = N/Σn ± M_c·e/Σn·e², '
           'n = 1/s estacas por metro em cada linha (Alonso; Velloso & Lopes; NBR 6122:2022)',
           f'Momentos em torno de {PONTO_REFERENCIA}',
           'Todo o carregamento vai às estacas: reação do solo sob a base desprezada (D-53)',
           'Subpressão na face inferior da base com o fator da água (tensões totais, D-30); solo '
           'sobre a ponta só onde desfavorável (D-53)',
           'H repartido igualmente entre as estacas (H/Σn); passivo à frente e atrito '
           'bloco-solo desprezados; H por estaca comparado com a capacidade horizontal '
           'informada (D-53, D-54)',
           'Combinação característica = fatores da rara (ψ = 1); ELU com cada grupo favorável ou '
           'desfavorável, envoltória (NBR 8681:2003; NBR 6118:2026, Tab. 11.1; D-34)']
    if acoes.get('topo'):
        hip.append('Peças apoiadas no topo do fuste nas estacas e no bloco com o maior e o menor N e M por metro ao longo do '
                   'muro (espraiamento a 45° até o engaste, D-381), sem a média do muro inteiro (hipótese conservadora, D-2721)')
    if cunha is not None:
        hip.append(f"Envoltória com uma segunda variante das ações (D-203, item 8.72): solo "
                   f"estabilizante só da cunha do talão (plano do fim do talão a θ = 45° − φ'/2 = "
                   f"{_n(cunha['theta'], 1)}° da vertical; Das, muros de flexão; "
                   f"{_n(_U.vt(cunha['V'], 'forca_m'), _U.ct(2))} {_U.ut('forca_m')} em x = {_n(cunha['x'], 3)} m) e sobrecarga do talão "
                   "nula (variável favorável = 0, NBR 8681:2003); governa a tração e a compressão "
                   "mínima quando é pior")
    return dict(estacas=est, ponto_referencia=PONTO_REFERENCIA, U=acoes['U'], acoes=acoes,
                cunha=cunha, combinacoes=combs, tracao=tracao,
                capacidades=dict(compressao=pl.get('compression'),
                                 tracao=pl.get('tension') if FRACAO_TRACAO_PADRAO is None
                                 else (None if pl.get('compression') is None else FRACAO_TRACAO_PADRAO * pl['compression'])),
                avisos=avisos, avisos_geometria=av_geo, hipoteses=hip, fonte=_FONTE)


# ============================================================================ verificação (6.2a)
# Decisão do Eng. Rodrigo (D-54, 2026-10-23): capacidade ADMISSÍVEL por estaca (já com o FS do
# projeto geotécnico), comparada só com a combinação CARACTERÍSTICA — NBR 6122:2022. O ELU do
# binário não entra nesta verificação (serve ao bloco, item 6.2b).
COMBINACAO_VERIFICACAO = 'CARACTERISTICA'
HIPOTESE_CAPACIDADE = ('Capacidade admissível (já com o FS do projeto geotécnico), comparada com '
                       'a combinação característica — NBR 6122:2022')
_FONTE_V = 'NBR 6122:2022 (capacidade admissível × combinação característica); NBR 8681:2003'
NOME_DISTANCIA_EIXOS = 'Estacas — distância entre eixos'
NOME_ESPACAMENTO_LONGITUDINAL = 'Estacas — espaçamento ao longo do muro'
NOMES_VERIFICACAO = (NOME_DISTANCIA_EIXOS, NOME_ESPACAMENTO_LONGITUDINAL,
                     'Estacas — compressão (linha da frente)',
                     'Estacas — compressão (linha do tardoz)',
                     'Estacas — tração (linha da frente)', 'Estacas — tração (linha do tardoz)',
                     'Estacas — esforço horizontal')


# D-219 (05/11/2026): fração da compressão admissível adotada para a tração quando ela não é informada; None = sem padrão
# (o de antes, D-12; fixture `tracao_sem_padrao_219` dos testes)
FRACAO_TRACAO_PADRAO = 0.70


def capacidades_estacas(segment):
    """Capacidades ADMISSÍVEIS por estaca (kN) do bloco piles, validadas: {compressao, tracao,
    horizontal}. None = não informada. `horizontal` é opcional (tela Fundação, item 6.3a). Um
    `capacity_basis` de arquivo antigo é ignorado (D-54: sempre admissível; project.validate o
    remove). ValueError se inválidas."""
    pl = (segment.get('foundation') or {}).get('piles') or {}

    def cap(chave, nome, estrito):
        v = pl.get(chave)
        if v is None:
            return None
        v = _finito(nome, v)
        if v < 0 or (estrito and v <= 0):
            raise ValueError(f'{nome}: valor deve ser {">" if estrito else ">="} 0.')
        return v
    comp = cap('compression', 'Capacidade admissível à compressão por estaca', True)
    trac = cap('tension', 'Capacidade admissível à tração por estaca', False)
    # pedido do Eng. Rodrigo (05/11/2026, D-219): a tração admissível é SEMPRE 70 % da compressão admissível — sem entrada na
    # tela; um valor gravado em arquivo é ignorado. Com FRACAO_TRACAO_PADRAO = None, a regra de antes (D-12, informada)
    derivada = comp is not None and FRACAO_TRACAO_PADRAO is not None
    if derivada:
        trac = FRACAO_TRACAO_PADRAO * comp
    elif FRACAO_TRACAO_PADRAO is not None:
        trac = None
    out = dict(compressao=comp, tracao=trac, horizontal=cap('horizontal', 'Capacidade admissível horizontal por estaca', False))
    if FRACAO_TRACAO_PADRAO is not None:
        out['tracao_padrao'] = derivada
    return out


def _aproveitamento(S_, R):
    """Aproveitamento S/R_adm (NBR 6122:2022: S_k ≤ R_adm). R não informada → None; R = 0 com
    S > 0 → ∞."""
    if R is None:
        return None
    if R <= _TOL:
        return 0. if S_ <= _TOL else math.inf
    return S_ / R


def _check_estaca(nome, S_, R, simbolo, sem_solicitacao):
    """Uma verificação S_k ≤ R_adm: S_k = solicitação por estaca (>= 0) da combinação
    característica (envoltória), R_adm = capacidade admissível por estaca (NBR 6122:2022; D-54).
    Mesmo formato dos checks da fundação direta (estabilidade._check) + {aproveitamento,
    combinacao, por_combinacao, memoria}."""
    from estructo.fundacoes.muros.motor import estabilidade as _S
    k = COMBINACAO_VERIFICACAO
    u = _aproveitamento(S_, R)
    txt = f'Característica: {simbolo} = {_n(_U.vt(S_, 'forca'), _U.ct(2))} {_U.ut('forca')}'
    if R is not None:
        txt += (f' {"≤" if S_ <= R + _TOL else ">"} R_adm = {_n(_U.vt(R, 'forca'), _U.ct(2))} {_U.ut('forca')} '
                f'(aproveitamento {"∞" if math.isinf(u) else _n(100. * u, 1) + " %"})')
    mem = [txt]
    if S_ <= _TOL:
        estado, det, S_, u = _S.ATENDE, sem_solicitacao, 0., 0.
    elif R is None:
        estado = _S.NAO_VERIFICADO
        det = (f'{simbolo} = {_n(_U.vt(S_, 'forca'), _U.ct(2))} {_U.ut('forca')} (característica); capacidade admissível por estaca não '
               'informada — informe-a na aba Fundação.')
    else:
        estado = _S.ATENDE if S_ <= R + _TOL else _S.NAO_ATENDE
        det = txt
    return dict(verificacao=nome, estado=estado, valor=S_, limite=R, detalhe=det, fonte=_FONTE_V,
                aproveitamento=u, combinacao=k,
                por_combinacao={k: dict(solicitacao=S_, aproveitamento=u)}, memoria=mem)


def _governa(ch, variante, com_cunha):
    """Item 8.72 (D-203): acrescenta ao check qual variante das ações governa ({governa}; na
    memória e no detalhe, só quando governa a variante da cunha)."""
    ch['governa'] = variante
    if com_cunha and variante == VARIANTE_CUNHA and ch['valor'] > _TOL:
        txt = f'Governa a variante: {ROTULO_VARIANTE[variante]}.'
        ch['memoria'].append(txt)
        ch['detalhe'] += ' — ' + txt
    return ch


def verificar_distancia_eixos(est):
    """e >= 2,5·Ø entre os eixos das duas linhas (decisão do engenheiro de 2026-10-28, D-148;
    prática usual de espaçamento mínimo entre estacas — Alonso, *Dimensionamento de Fundações
    Profundas*; Velloso & Lopes, *Fundações*, vol. 2). e = B − Ø − 2·0,10 (folga padronizada).
    Atende/Não atende (geometria; vale para arquivo gravado antes da regra — a tela já recusa)."""
    from estructo.fundacoes.muros.motor import estabilidade as _S
    D, e, em, B = est['diametro'], est['e'], est['e_min'], est['B']
    ok = e >= em - 1e-6
    txt = (f'e = B − Ø − 2·0,10 = {_n(B)} − {_n(D)} − 0,20 = {_n(e)} m {"≥" if ok else "<"} '
           f'2,5·Ø = {_n(em)} m')
    det = txt if ok else (txt + f'; aumente B para ≥ {_n(B_minimo(D))} m ou reduza Ø (D-148)')
    return dict(verificacao=NOME_DISTANCIA_EIXOS, estado=_S.ATENDE if ok else _S.NAO_ATENDE,
                valor=e, limite=em, detalhe=det,
                fonte='Decisão do engenheiro (D-148): folga de 0,10 m e e ≥ 2,5·Ø',
                # geometria, não capacidade: sem aproveitamento (o KPI "Aproveitamento máx." das
                # estacas é o das capacidades — D-54)
                aproveitamento=None, combinacao=None,
                por_combinacao={}, memoria=[txt])


def verificar_espacamento_longitudinal(est):
    """s >= 2,5·Ø ao longo do muro em cada linha (decisão do engenheiro de 2026-10-28 03:25Z, D-148;
    mesma prática de espaçamento mínimo de `verificar_distancia_eixos`). Usa o espaçamento NOMINAL
    de cada linha (o real do detalhamento nunca é menor que o nominal sem ficar >= Ø — D-57).
    Atende/Não atende, sem aproveitamento (geometria)."""
    from estructo.fundacoes.muros.motor import estabilidade as _S
    D, sm = est['diametro'], est['e_min']
    linhas = (('frente', est['s_front']), ('tardoz', est['s_back']))
    ok = all(s >= sm - 1e-6 for _, s in linhas)
    if abs(est['s_front'] - est['s_back']) <= _TOL:
        txt = f's = {_n(est["s_front"])} m {"≥" if ok else "<"} 2,5·Ø = {_n(sm)} m'
    else:
        txt = '; '.join(f's {lin} = {_n(s)} m {"≥" if s >= sm - 1e-6 else "<"} 2,5·Ø = {_n(sm)} m'
                        for lin, s in linhas)
    det = txt if ok else txt + f' — reduza Ø ou aumente s para ≥ {_n(sm)} m (D-148)'
    return dict(verificacao=NOME_ESPACAMENTO_LONGITUDINAL, estado=_S.ATENDE if ok else _S.NAO_ATENDE,
                valor=min(s for _, s in linhas), limite=sm, detalhe=det,
                fonte='Decisão do engenheiro (D-148): espaçamento mínimo 2,5·Ø',
                aproveitamento=None, combinacao=None, por_combinacao={}, memoria=[txt])


def verificar_estacas(segment, subpressao='linear', binario=None):
    """Verificação das estacas do binário com as capacidades ADMISSÍVEIS informadas (item 6.2a;
    D-54, decisão do engenheiro: sempre admissível × combinação característica, NBR 6122:2022).

    `binario` = resultado de `binario_trecho` (calculado se None). Sete verificações, nesta
    ordem (NOMES_VERIFICACAO): a distância entre eixos e >= 2,5·Ø e o espaçamento ao longo do muro
    s >= 2,5·Ø (geometria, item 8.34a, D-148) e, com a envoltória da combinação CARACTERÍSTICA, compressão da frente e do tardoz (P_máx ≤ R_c,adm), tração da frente e do tardoz
    (|P_mín| ≤ R_t,adm, só se P_mín < 0), esforço horizontal (|H/estaca| ≤ R_h,adm).
    Devolve {binario, capacidades, combinacao, checks, estado, avisos, hipoteses}. Cada check:
    {verificacao, estado, valor (kN), limite (kN), detalhe, fonte, aproveitamento (valor/limite;
    None se a capacidade não foi informada), combinacao, por_combinacao, memoria}. Não altera o
    trecho."""
    from estructo.fundacoes.muros.motor import estabilidade as _S
    cap = capacidades_estacas(segment)
    if binario is None:
        binario = binario_trecho(segment, subpressao)
    c = binario['combinacoes'][COMBINACAO_VERIFICACAO]
    checks = [verificar_distancia_eixos(binario['estacas']),
              verificar_espacamento_longitudinal(binario['estacas'])]
    for lado, txt in (('frente', 'da frente'), ('tardoz', 'do tardoz')):
        checks.append(_governa(_check_estaca(
            f'Estacas — compressão (linha {txt})', max(c[lado]['P_max'], 0.), cap['compressao'],
            'P_máx', f'Linha {txt} sem compressão na combinação característica.'),
            c[lado]['variante_max'], binario.get('cunha') is not None))
    for lado, txt in (('frente', 'da frente'), ('tardoz', 'do tardoz')):
        checks.append(_governa(_check_estaca(
            f'Estacas — tração (linha {txt})', max(-c[lado]['P_min'], 0.), cap['tracao'],
            'T = |P_mín|', f'Linha {txt} sem tração na combinação característica.'),
            c[lado]['variante_min'], binario.get('cunha') is not None))
    ch = _check_estaca('Estacas — esforço horizontal', abs(c['H_estaca_max']), cap['horizontal'],
                       'H por estaca', 'Sem esforço horizontal nas estacas.')
    if ch['estado'] == _S.NAO_VERIFICADO:
        ch['detalhe'] = (f"H por estaca = {_n(_U.vt(ch['valor'], 'forca'), _U.ct(2))} {_U.ut('forca')} (característica); capacidade "
                         'admissível horizontal por estaca não informada — a absorção do empuxo '
                         'pelas estacas não está verificada (D-54).')
    checks.append(ch)
    hip = list(binario['hipoteses']) + [
        HIPOTESE_CAPACIDADE + ' (D-54)',
        'Tração: |P_mín| ≤ R_t,adm (R_t = 0: a estaca não resiste à tração); a ancoragem da '
        'armadura da estaca no bloco e a armadura da estaca sob tração e flexão não são '
        'verificadas (D-54)',
        'Horizontal: H/Σn por estaca ≤ capacidade admissível horizontal informada (D-53, D-54)']
    if cap.get('tracao_padrao'):
        hip.append(f"Tração admissível fixada em {_n(FRACAO_TRACAO_PADRAO * 100, 0)} % da compressão admissível (Critérios), "
                   f"R_t = {_n(FRACAO_TRACAO_PADRAO, 2)}·{_n(_U.vt(cap['compressao'], 'forca'), _U.ct(2))} = "
                   f"{_n(_U.vt(cap['tracao'], 'forca'), _U.ct(2))} {_U.ut('forca')} — padrão do engenheiro, a confirmar com o "
                   "projeto geotécnico (D-219)")
    return dict(binario=binario, capacidades=cap, combinacao=COMBINACAO_VERIFICACAO,
                checks=checks, estado=_S.pior_estado(x['estado'] for x in checks),
                avisos=list(binario['avisos']), hipoteses=hip)
