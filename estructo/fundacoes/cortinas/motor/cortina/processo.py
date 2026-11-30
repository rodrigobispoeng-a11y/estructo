"""Limites do processo executivo da estaca moldada in loco (itens 8.13 e 8.33; ESPECIFICACAO, Cálculo
da cortina; docs/MELHORIAS_CORTINAS.md, P3; D-71, D-95, D-145). Cálculo puro, sem Streamlit.
Unidades: fck em MPa, cobrimento e comprimentos em m.

NBR 6122:2022 (valores da Tabela 4 conferidos pelo engenheiro no texto oficial — D-143 q.7):
- 8.6.2 — "Espessuras de cobrimento para estacas devem obedecer à ABNT NBR 6118 em função da classe
  de agressividade do meio": não há cobrimento mínimo próprio por processo; o mínimo do processo é o
  da NBR 6118:2026, Tab. 7.2 (elemento em contato com o solo), e o programa exige ainda os 45 mm da
  D-84 (nota da Tab. 7.2);
- 8.6.3 — a armadura é dimensionada pela NBR 6118 com fcd = fck/γc, γc "conforme Tabela 4" (1,6 a
  5,0), γs = 1,15; a estaca armada é tratada como pilar de concreto (nota c);
- Tabela 4 "Estacas moldadas in loco e tubulões: parâmetros para dimensionamento" — 13 linhas
  (tipo × CAA, `LINHAS_TAB4`): classe mínima do concreto, γc, armadura mínima 0,4 %, comprimento
  útil mínimo armado ("integral" = toda a estaca) e tensão média abaixo da qual a estaca pode ficar
  sem armadura (só informativa: a estaca de cortina é sempre armada);
  nota a (hélice / de deslocamento / trado segmentado e escavada com fluido): o comprimento da
  armadura é limitado pelo processo executivo → aviso quando o comprimento armado NECESSÁRIO (até o
  ponto de M = 0 abaixo do Mmáx mais a ancoragem) passa do limite de introdução da armadura
  (`criteria['cortina']['comprimento_introducao_armadura']`, padrão 12 m; só aviso);
  nota b (Strauss, Franki): diâmetro = externo do revestimento — o modelo não tem esse dado: o D
  informado é tratado como o diâmetro externo (aviso);
  nota c: espaçamento livre ≥ Ø e ≥ 20 mm (`secao_circular.espacamento_livre_minimo`); As ≤ 8 %·Ac
  (Ø ≤ 310 mm) / ≤ 6 %·Ac (Ø ≥ 400 mm), verificado nas emendas; acima de 6 % só o aço resiste
  (`secao_circular.armadura_maxima`, `nota_c`).

A edição de 2019 não tem "fck máximo de projeto" (a de 2010 tinha 20 MPa com γc = 1,8 na hélice e no
estacão e 15 MPa/1,9 na escavada sem fluido): fixa a classe por CAA e um γc calibrado nela
(30/2,7 = 40/3,6 = 20/1,8 = 11,1 MPa; 25/3,1 ≈ 40/5,0 ≈ 15/1,9 ≈ 8 MPa). Regras adotadas (D-95,
D-145):
- fck,calc = mín(fck do material, classe da linha) — o γc da tabela só vale com a classe dela;
- γc,calc = máx(γc do material, γc da linha) (= o da linha com o γc 1,4 dos materiais; o máximo é a
  hipótese conservadora da D-95, mantida);
- fck do material abaixo da classe → aviso e check "Não atende" (dimensiona-se com o fck do
  material);
- mínimos de armadura (17.3.5.2.1 e 17.4.1.1.1 da NBR 6118:2026, via fctm): fck REAL do material
  (mais fctm → mais armadura); fissuração (wk1 ∝ σs²/fctm, 17.3.3.2): fck,calc (menos fctm → wk
  maior). Os dois lados conservadores;
- valores informados explicitamente (ganchos `fck=`/`gamma_c=` das funções *_trecho) substituem o
  processo (origem 'informado');
- a viga de coroamento continua com o γc dos materiais (1,4: concreto vibrado em fôrma; D-98).
"""
from estructo.fundacoes.cortinas.motor import ancoragem as AN
from estructo.fundacoes.cortinas.motor import dimensionamento as DM
from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import unidades as _U  # item 8.78b: textos no sistema da tela

ATENDE, NAO_ATENDE, NAO_VERIFICADO = EST.ATENDE, EST.NAO_ATENDE, EST.NAO_VERIFICADO
ELEMENTO = 'estaca'
TOL = 1e-9

FONTE_TAB4 = ('NBR 6122:2022, 8.6.3 e Tabela 4 (classe mínima do concreto e γc por tipo de estaca e '
              'CAA; D-71, D-95, D-145)')
FONTE_COB = ('NBR 6122:2022, 8.6.2 (cobrimento pela NBR 6118 conforme a CAA); NBR 6118:2026, '
             'Tab. 7.2 (elemento em contato com o solo) e nota de 45 mm (D-84)')
FONTE_COMPR = 'NBR 6122:2022, 8.6.3 e Tabela 4 (comprimento útil mínimo armado; D-95, D-145)'
FONTE_CAA = 'NBR 6122:2022, 8.6.3 e Tabela 4 (CAA admitidas por tipo de estaca; D-145)'

VERIF_CLASSE = 'Processo executivo — classe do concreto'
VERIF_COBRIMENTO = 'Processo executivo — cobrimento'
VERIF_COMPRIMENTO = 'Processo executivo — comprimento armado'
VERIF_CAA = 'Processo executivo — CAA admitida'

CAAS = ('I', 'II', 'III', 'IV')
_I_II, _III_IV = ('I', 'II'), ('III', 'IV')


def _linha(tipo, caa, classe, gamma_c, comprimento_util_min, tensao_sem_armar):
    return dict(tipo=tipo, caa=caa, classe=classe, gamma_c=gamma_c, rho_min=.004,
                comprimento_util_min=comprimento_util_min, tensao_sem_armar=tensao_sem_armar)


# NBR 6122:2022, 8.6.3 e Tabela 4 — as 13 linhas da especificação (MELHORIAS_CORTINAS, P3).
# classe = fck mínimo (MPa); comprimento_util_min (m; None = "integral"); tensao_sem_armar (MPa;
# None = "—"); armadura mínima 0,4 % em todas
LINHAS_TAB4 = (
    _linha('helice', _I_II, 30., 2.7, 4.0, 6.0),
    _linha('helice', _III_IV, 40., 3.6, 4.0, 6.0),
    _linha('escavada_sem_fluido', _I_II, 25., 3.1, 2.0, 5.0),
    _linha('escavada_sem_fluido', _III_IV, 40., 5.0, 2.0, 5.0),
    _linha('escavada_com_fluido', _I_II, 30., 2.7, 4.0, 6.0),
    _linha('escavada_com_fluido', _III_IV, 40., 3.6, 4.0, 6.0),
    _linha('strauss', _I_II, 20., 2.5, 2.0, 5.0),
    _linha('franki', CAAS, 20., 1.8, None, None),
    _linha('tubulao_nao_encamisado', _I_II, 25., 2.2, 3.0, 5.0),
    _linha('tubulao_nao_encamisado', _III_IV, 40., 3.6, 3.0, 5.0),
    _linha('raiz', CAAS, 20., 1.6, None, None),
    _linha('microestaca', CAAS, 20., 1.8, None, None),
    _linha('trado_vazado_segmentado', CAAS, 20., 1.8, None, None),
)
TIPOS_TAB4 = {
    'helice': 'Hélice contínua / de deslocamento / trado segmentado',
    'escavada_sem_fluido': 'Escavada sem fluido',
    'escavada_com_fluido': 'Escavada com fluido',
    'strauss': 'Strauss',
    'franki': 'Franki',
    'tubulao_nao_encamisado': 'Tubulão não encamisado',
    'raiz': 'Raiz',
    'microestaca': 'Microestaca',
    'trado_vazado_segmentado': 'Estaca trado vazado segmentado',
}
# processo executivo (chave de `project.PROCESSOS_CORTINA`) → tipo da Tabela 4. As três chaves dos
# arquivos anteriores ao 8.33 continuam válidas (D-145)
PROCESSO_TIPO = {
    'helice_continua': 'helice',
    'helice_deslocamento': 'helice',
    'trado_segmentado': 'helice',
    'escavada_sem_fluido': 'escavada_sem_fluido',
    'estacao_fluido': 'escavada_com_fluido',
    'strauss': 'strauss',
    'franki': 'franki',
    'tubulao_nao_encamisado': 'tubulao_nao_encamisado',
    'raiz': 'raiz',
    'microestaca': 'microestaca',
    'trado_vazado_segmentado': 'trado_vazado_segmentado',
}
NOTA_A = ('helice', 'escavada_com_fluido')    # Tab. 4, nota a: comprimento da armadura limitado
NOTA_B = ('strauss', 'franki')                # Tab. 4, nota b: diâmetro externo do revestimento


def notas_tipo(tipo):
    """Notas da Tab. 4 que valem para o tipo: 'a', 'b' e 'c' (a nota c vale para todos)."""
    return tuple(n for n, ok in (('a', tipo in NOTA_A), ('b', tipo in NOTA_B), ('c', True)) if ok)


def linha_tab4(tipo, caa):
    """Linha da Tab. 4 do tipo para a CAA (None se o tipo não é admitido na CAA — Strauss III/IV)."""
    return next((ln for ln in LINHAS_TAB4 if ln['tipo'] == tipo and caa in ln['caa']), None)


# compatibilidade (itens 8.13–8.32): {processo: {CAA: {classe, γc}}}; CAA não admitida fica fora
TABELA_4 = {proc: {caa: dict(classe=ln['classe'], gamma_c=ln['gamma_c'])
                   for caa in CAAS for ln in [linha_tab4(t, caa)] if ln is not None}
            for proc, t in PROCESSO_TIPO.items()}
GAMMA_S_TAB4 = 1.15                        # NBR 6122:2022, 8.6.3
RHO_MIN_TAB4 = .004                        # NBR 6122:2022, Tabela 4 (0,4 %; = pilar, 17.3.5.3.1)
# NBR 6122:2022, Tabela 4: comprimento útil mínimo armado, incluindo a ligação com o bloco (m;
# None = armadura integral)
COMPRIMENTO_ARMADO_MIN = {proc: linha_tab4(t, 'I')['comprimento_util_min']
                          for proc, t in PROCESSO_TIPO.items()}
# NBR 6122:2022, Tabela 4, nota a — texto do aviso genérico (sem os esforços para a conta)
AVISO_HELICE = ('{tipo}: a armadura é introduzida depois da perfuração/concretagem; "o comprimento '
                'máximo da armadura é limitado devido ao processo executivo" (NBR 6122:2022, Tab. 4, '
                'nota a). Na cortina em balanço a armadura de flexão vai até abaixo do ponto de '
                'momento nulo sob o Mmáx, mais a ancoragem: o comprimento necessário é comparado, em '
                'Resultados, ao limite de introdução da armadura de {limite} m (Critérios; D-145).')
AVISO_NOTA_A = ('{tipo}: comprimento armado necessário {L} m (até o ponto de M = 0 abaixo do Mmáx '
                'mais a ancoragem ℓb) > limite de introdução da armadura {limite} m (NBR 6122:2022, '
                'Tab. 4, nota a; Critérios) — confirmar com o executor a introdução da armadura ou '
                'rever o processo (D-145).')
AVISO_NOTA_B = ('{tipo}: a NBR 6122:2022 (Tab. 4, nota b) manda usar o diâmetro externo do '
                'revestimento; o modelo não tem esse dado e o D informado ({D} m) é tratado como o '
                'diâmetro externo do revestimento — conferir com o executor (D-145).')


def _n(v, casas=2):
    return f'{v:.{casas}f}'.replace('.', ',')


def _check(verificacao, estado, valor, limite, detalhe, fonte, memoria=None, **extra):
    return DM._check(ELEMENTO, verificacao, estado, valor, limite, detalhe, fonte, memoria, **extra)


def limites_processo(processo, caa):
    """Linha da Tab. 4 do processo executivo para a CAA (NBR 6122:2022, 8.6.3 e Tab. 4; 8.6.2):
    classe (fck, MPa), γc, γs, cobrimento mínimo (m), comprimento útil mínimo armado (m; None =
    integral), ρ mín., tensão sem armar (MPa; None = —), tipo, notas e `admitida` (False quando o tipo
    não é previsto na CAA — Strauss III/IV: os números são os da linha I/II, só para não parar o
    cálculo, e o check "CAA admitida" reprova; D-145)."""
    if processo not in PROCESSO_TIPO:
        raise ValueError(f'processo executivo inválido: {processo!r} (use {", ".join(PROCESSO_TIPO)}).')
    if caa not in CAAS:
        raise ValueError(f'CAA inválida: {caa!r} (use I, II, III ou IV).')
    tipo = PROCESSO_TIPO[processo]
    ln = linha_tab4(tipo, caa)
    admitida = ln is not None
    if ln is None:
        ln = next(x for x in LINHAS_TAB4 if x['tipo'] == tipo)
    cu = ln['comprimento_util_min']
    return dict(classe=ln['classe'], gamma_c=ln['gamma_c'], gamma_s=GAMMA_S_TAB4,
                cobrimento_min=P.COVER_MIN_SOIL[caa], comprimento_armado_min=cu,
                comprimento_util_min=cu, rho_min=ln['rho_min'],
                tensao_sem_armar=ln['tensao_sem_armar'], tipo=tipo, tipo_nome=TIPOS_TAB4[tipo],
                caa_linha=tuple(ln['caa']), notas=notas_tipo(tipo), admitida=admitida)


# ============================================================================= nota a
def comprimento_armado_necessario(z, M, z_cabeca=0., lb=0., z_pe=None):
    """Comprimento armado necessário pela nota a (NBR 6122:2022, Tab. 4; D-145), m: a armadura de
    flexão vai do arrasamento até o ponto de M = 0 ABAIXO do Mmáx mais a ancoragem ℓb, sem passar do
    pé da estaca. z (m, do topo do terreno contido) e M do diagrama do caso que governa; z(M = 0) =
    primeira troca de sinal de M abaixo do Mmáx (interpolação linear entre os pontos) ou, sem troca,
    o fim do diagrama (no pé, M = 0 pelo equilíbrio). L = mín(z_M0 + ℓb; z_pe) − z_cabeca.
    Devolve {z_Mmax, Mmax, z_M0, lb, z_pe, z_cabeca, L}."""
    z, M = [float(v) for v in z], [float(v) for v in M]
    iM = max(range(len(M)), key=lambda i: abs(M[i]))
    z0 = z[-1]
    for i in range(iM, len(M) - 1):
        a, b = M[i], M[i + 1]
        if a == 0. and i > iM:
            z0 = z[i]
            break
        if a * b < 0.:
            z0 = z[i] + (z[i + 1] - z[i]) * a / (a - b)
            break
    zp = z[-1] if z_pe is None else float(z_pe)
    L = min(z0 + lb, zp) - z_cabeca
    return dict(z_Mmax=z[iM], Mmax=M[iM], z_M0=z0, lb=lb, z_pe=zp, z_cabeca=z_cabeca, L=L)


def aviso_nota_a(processo, L, limite):
    """Texto do aviso da nota a quando o comprimento armado necessário L (m) passa do limite de
    introdução da armadura (m); None se não passa ou se o tipo não tem a nota a."""
    tipo = PROCESSO_TIPO[processo]
    if tipo not in NOTA_A or L is None or L <= limite + TOL:
        return None
    return AVISO_NOTA_A.format(tipo=P.PROCESSOS_CORTINA[processo], L=_n(L), limite=_n(limite))


def limite_introducao(segment):
    """Limite de introdução da armadura (m; criteria['cortina']['comprimento_introducao_armadura'],
    padrão 12 m — item 8.33, D-145)."""
    cc = (segment.get('criteria') or {}).get('cortina') or {}
    return float(cc.get('comprimento_introducao_armadura', P.COMPRIMENTO_INTRODUCAO_PADRAO))


def _nota_a(segment, fck_c, gc_c, esf, z_cabeca, z_pe):
    """Conta da nota a com os esforços (`EsforcosCortina`): ℓb (NBR 6118:2026, 9.4.2.4) das barras
    longitudinais com boa aderência (barras verticais, 9.3.1) e o concreto de cálculo da estaca
    (fck,calc/γc,calc — o mais longo, conservador para o aviso; D-145)."""
    d = getattr(esf, 'estaca', None) or getattr(esf, 'metro', None)
    if d is None or not d.get('z'):
        return None
    m = segment['materials']
    phi = segment['cortina']['armadura']['diameter']
    lb = AN.lb_basico(phi, fck_c, m['fyk'], gc_c, m['gamma_s'], boa=True)
    r = comprimento_armado_necessario(d['z'], d['M'], z_cabeca or 0., lb, z_pe)
    # EC7 DA1-C2 (D-164): o diagrama de C2 vai mais fundo; a armadura cobre os dois
    for c in getattr(esf, 'casos', ()):
        if c.nome.startswith('ec7_c2'):
            r2 = comprimento_armado_necessario(c.z, c.M, z_cabeca or 0., lb, z_pe)
            if r2['L'] > r['L']:
                r = r2
    lim = limite_introducao(segment)
    return dict(r, limite=lim, excede=r['L'] > lim + TOL)


# ============================================================================= parâmetros
def parametros_estruturais(segment, fck=None, gamma_c=None, esf=None, z_cabeca=None, z_pe=None,
                           comprimento_estaca=None):
    """fck e γc de cálculo da estaca de um trecho CORTINA (NBR 6122:2022, 8.6.3 e Tab. 4; D-95,
    D-145): fck,calc = mín(material, classe da linha), γc,calc = máx(material, linha);
    `fck`/`gamma_c` dados substituem o processo (origem 'informado'). Com `esf` (esforços do item
    8.7), `z_cabeca` e `z_pe` (m, do topo do terreno contido) faz a conta da nota a; com
    `comprimento_estaca` (m) confere o comprimento armado "integral". Devolve {fck_calc,
    gamma_c_calc, fcd (MPa), fck_minimos, fck_fissuracao, origem_fck, origem_gamma_c, fck_material,
    gamma_c_material, fck_processo, gamma_c_processo, processo, processo_nome, tipo, tipo_nome, caa,
    cobrimento, cobrimento_min, cobrimento_min_processo, limites, nota_a, avisos, memoria, checks,
    estado}."""
    c, m = segment['cortina'], segment['materials']
    proc, caa = c['processo'], m['exposure_class']
    lim = limites_processo(proc, caa)
    nome = P.PROCESSOS_CORTINA[proc]
    fck_m, gc_m = float(m['fck']), float(m['gamma_c'])
    avisos = []
    if fck is not None:
        fck_c, o_fck = float(fck), 'informado'
    elif fck_m > lim['classe'] + TOL:
        fck_c, o_fck = lim['classe'], 'processo'
        avisos.append(f"fck do material {_n(fck_m, 0)} MPa > classe C{_n(lim['classe'], 0)} da "
                      f"Tab. 4 da NBR 6122:2022 ({nome}, CAA {caa}): "
                      f"dimensionamento com fck limitado a {_n(fck_c, 0)} MPa (D-95).")
    else:
        fck_c, o_fck = fck_m, 'material'
    if fck_m < lim['classe'] - TOL:
        avisos.append(f"fck do material {_n(fck_m, 0)} MPa abaixo da classe mínima "
                      f"C{_n(lim['classe'], 0)} da Tab. 4 da NBR 6122:2022 ({nome}, CAA {caa}): "
                      "especificar o concreto da classe exigida (o cálculo segue com o fck do "
                      "material; D-95, D-145).")
    nota_gamma_c = None                  # só informa uma regra decidida: fora do status do trecho (D-154)
    if gamma_c is not None:
        gc_c, o_gc = float(gamma_c), 'informado'
    elif lim['gamma_c'] > gc_m + TOL:
        gc_c, o_gc = lim['gamma_c'], 'processo'
        nota_gamma_c = (f"γc = {_n(gc_c, 1)} da Tab. 4 da NBR 6122:2022 ({nome}, "
                        f"CAA {caa}) no lugar do γc = {_n(gc_m)} dos materiais (D-95).")
        avisos.append(nota_gamma_c)
    else:
        gc_c, o_gc = gc_m, 'material'
    # nota a: com os esforços, aviso só acima do limite; sem eles, o aviso genérico
    lim_int = limite_introducao(segment)
    na = None
    if lim['tipo'] in NOTA_A:
        if esf is not None:
            na = _nota_a(segment, fck_c, gc_c, esf, z_cabeca, z_pe)
        if na is None:
            avisos.append(AVISO_HELICE.format(tipo=nome, limite=_n(lim_int)))
        elif na['excede']:
            avisos.append(aviso_nota_a(proc, na['L'], na['limite']))
    if lim['tipo'] in NOTA_B:
        avisos.append(AVISO_NOTA_B.format(tipo=nome, D=_n(c['D'])))
    # mínimos com o fck real (mais fctm); fissuração com o fck de cálculo (menos fctm) — D-95
    fck_min = fck_c if fck is not None else max(fck_m, fck_c)
    fck_fis = fck_c

    a = c['armadura']
    cob = a['cobrimento']
    cmin = max(lim['cobrimento_min'], P.CORTINA_COVER_MIN_NOTA)
    cu = lim['comprimento_util_min']
    mem = [f"Tipo de estaca: {lim['tipo_nome']} (processo {nome}), CAA {caa} — NBR 6122:2022, 8.6.3 "
           f"e Tabela 4: classe mínima C{_n(lim['classe'], 0)}, γc = {_n(lim['gamma_c'], 1)}, "
           f"γs = 1,15, armadura mínima 0,4 % em todo o comprimento armado, comprimento útil mínimo "
           + ('integral' if cu is None else f'{_n(cu, 1)} m')
           + (', tensão sem armar ' + ('—' if lim['tensao_sem_armar'] is None else
                                      f"{_n(lim['tensao_sem_armar'], 1)} MPa")),
           f"fck,calc = mín(fck material {_n(fck_m, 0)}; classe {_n(lim['classe'], 0)}) = "
           f"{_n(fck_c, 1)} MPa ({o_fck}); γc,calc = máx({_n(gc_m)}; {_n(lim['gamma_c'], 1)}) = "
           f"{_n(gc_c)} ({o_gc}); fcd = {_n(fck_c / gc_c, 3)} MPa",
           f"Mínimos de armadura com fck = {_n(fck_min, 1)} MPa (real — mais fctm); fissuração com "
           f"fck = {_n(fck_fis, 1)} MPa (de cálculo — menos fctm) (D-95)"]
    if na is not None:
        mem.append(f"Nota a (Tab. 4): comprimento armado necessário = mín(z(M = 0) {_n(na['z_M0'])} "
                   f"+ ℓb {_n(na['lb'])}; pé {_n(na['z_pe'])}) − arrasamento {_n(na['z_cabeca'])} = "
                   f"{_n(na['L'])} m {'>' if na['excede'] else '≤'} limite de introdução "
                   f"{_n(na['limite'])} m (ℓb da NBR 6118:2026, 9.4.2.4, boa aderência, concreto de "
                   "cálculo da estaca; só aviso — D-145)")
    if lim['tipo'] in NOTA_B:
        mem.append('Nota b (Tab. 4): D informado tratado como o diâmetro externo do revestimento '
                   '(D-145)')
    checks = [_check(
        VERIF_CLASSE, DM._estado(fck_m >= lim['classe'] - TOL), fck_m, lim['classe'],
        f"fck do material = {_n(fck_m, 0)} MPa ≥? classe C{_n(lim['classe'], 0)} exigida "
        f"({nome}, CAA {caa}); dimensionamento com fck = {_n(fck_c, 1)} MPa "
        f"e γc = {_n(gc_c)}"
        + ('' if fck_m >= lim['classe'] - TOL else ' — especificar concreto da classe exigida'),
        FONTE_TAB4, mem, fck_calc=fck_c, gamma_c_calc=gc_c),
        _check(
        VERIF_COBRIMENTO, DM._estado(cob >= cmin - TOL), cob, cmin,
        f"c = {_n(cob * 1000, 0)} mm ≥? {_n(cmin * 1000, 0)} mm = máx(Tab. 7.2 CAA {caa} "
        f"{_n(lim['cobrimento_min'] * 1000, 0)} mm — mínimo do processo, NBR 6122:2022 8.6.2; "
        f"45 mm, D-84)", FONTE_COB)]
    if not lim['admitida']:
        checks.append(_check(
            VERIF_CAA, NAO_ATENDE, caa, ', '.join(lim['caa_linha']),
            f"{lim['tipo_nome']} não é prevista na Tab. 4 para a CAA {caa} (só "
            f"{', '.join(lim['caa_linha'])}) — trocar o processo executivo", FONTE_CAA))
    ca = a.get('comprimento_armado')
    if ca is not None:
        if cu is not None:
            checks.append(_check(
                VERIF_COMPRIMENTO, DM._estado(ca >= cu - TOL), ca, cu,
                f"comprimento armado = {_n(ca)} m ≥? {_n(cu, 1)} m (Tab. 4)", FONTE_COMPR))
        elif comprimento_estaca is not None:
            checks.append(_check(
                VERIF_COMPRIMENTO, DM._estado(ca >= comprimento_estaca - TOL), ca, comprimento_estaca,
                f"comprimento armado = {_n(ca)} m ≥? {_n(comprimento_estaca)} m (armadura integral, "
                "Tab. 4)", FONTE_COMPR))
        else:
            checks.append(_check(
                VERIF_COMPRIMENTO, NAO_VERIFICADO, ca, None,
                f"comprimento armado = {_n(ca)} m: a Tab. 4 exige armadura integral e o comprimento "
                "da estaca não está disponível", FONTE_COMPR))
    return dict(fck_calc=fck_c, gamma_c_calc=gc_c, fcd=fck_c / gc_c, fck_minimos=fck_min,
                fck_fissuracao=fck_fis, origem_fck=o_fck, origem_gamma_c=o_gc,
                fck_material=fck_m, gamma_c_material=gc_m, fck_processo=lim['classe'],
                gamma_c_processo=lim['gamma_c'], processo=proc, processo_nome=nome,
                tipo=lim['tipo'], tipo_nome=lim['tipo_nome'], caa=caa, cobrimento=cob,
                cobrimento_min=cmin, cobrimento_min_processo=lim['cobrimento_min'],
                limites=lim, nota_a=na, limite_introducao=lim_int, avisos=avisos, nota_gamma_c=nota_gamma_c, memoria=mem,
                checks=checks, estado=EST.pior_estado(ck['estado'] for ck in checks),
                fonte=FONTE_TAB4)


def verificar_processo(segment, esf=None, z_cabeca=None, z_pe=None, comprimento_estaca=None):
    """Checks "Processo executivo" (classe do concreto, cobrimento, CAA admitida e, se informado,
    comprimento armado) de um trecho CORTINA, com os avisos (notas a e b). Devolve {estado, checks,
    avisos, parametros}."""
    par = parametros_estruturais(segment, esf=esf, z_cabeca=z_cabeca, z_pe=z_pe,
                                 comprimento_estaca=comprimento_estaca)
    return dict(estado=par['estado'], checks=par['checks'], avisos=par['avisos'],
                nota_gamma_c=par['nota_gamma_c'], parametros=par)


def memoria_processo(par, MRd_gamma_c_14=None):
    """Linha de memória para o início dos checks de flexão/cortante/fissuração: tipo, CAA, classe,
    γc e fcd (NBR 6122:2022, 8.6.3 e Tabela 4) e, na flexão, o MRd informativo com γc = 1,4."""
    lim = par['limites']
    txt = (f"Concreto de cálculo da estaca — NBR 6122:2022, 8.6.3 e Tabela 4: {lim['tipo_nome']} "
           f"(processo {par['processo_nome']}), CAA {par['caa']}, classe C{_n(lim['classe'], 0)}; "
           f"fck = {_n(par['fck_calc'], 1)} MPa ({par['origem_fck']}), "
           f"γc = {_n(par['gamma_c_calc'])} ({par['origem_gamma_c']}), fcd = "
           f"{_n(par['fcd'], 3)} MPa")
    if MRd_gamma_c_14 is not None:
        txt += (f"; MRd informativo com γc = 1,4 (concreto vibrado, NBR 6118:2026, Tab. 12.1) = "
                f"{_n(_U.vt(MRd_gamma_c_14, 'momento'), _U.ct(1))} {_U.ut('momento')} — não usado na verificação")
    return txt
