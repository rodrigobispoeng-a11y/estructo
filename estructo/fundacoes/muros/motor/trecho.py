"""Construtores do trecho de muro em L (o `dict` que o motor lê), copiados de `murocalc/project.py` do MuroCalc
(mesmo autor, commit c4b71cf de 14/11/2026), só a parte do muro em L com fundação direta: sem cortina, estacas,
contrafortes, planta e validação do projeto. `validar` (P.6c8a) faz só o que o motor precisa, com as faixas do
`project.validate` do app. Sem Qt."""
import copy
import math

TOL = 1e-9
SCHEMA_VERSION = 1                 # `project.SCHEMA_VERSION` do MuroCalc (o projeto mínimo do pré-dimensionamento)
FORMAT = 'MuroCalc'
FYK_VALUES = (250., 500., 600.)    # NBR 7480: categorias CA-25, CA-50, CA-60 (fyk em MPa)
FCK_MIN = {'I': 20., 'II': 25., 'III': 30., 'IV': 40.}   # NBR 6118:2026, Tab. 7.1: classe mínima (MPa) por CAA
# NBR 6118:2026, Tabela 7.2 (Δc = 10 mm): cobrimento nominal mínimo (m)
#   viga/pilar (face livre do fuste):             I 25, II 30, III 40, IV 50 mm
#   elementos estruturais em contato com o solo:  I 30, II 30, III 40, IV 50 mm
COVER_MIN_FREE = {'I': .025, 'II': .030, 'III': .040, 'IV': .050}
COVER_MIN_SOIL = {'I': .030, 'II': .030, 'III': .040, 'IV': .050}
BITOLAS = (5., 6.3, 8., 10., 12.5, 16., 20., 25., 32., 40.)   # NBR 7480: Ø nominais comerciais (mm)
SITUACOES_DRENAGEM = ('aterro', 'corte')
REINFORCEMENT_POSITIONS = ('stem_soil', 'stem_free', 'base_top', 'base_bottom', 'distribution')
# limite padrão do aviso de canto agudo na planta (graus; D-21, editável em Critérios)
ACUTE_ANGLE_MIN = 30.
PILE_LENGTH_DEFAULT = 4.0          # m, valor inicial do comprimento da estaca (hipótese; D-56)
PILE_DIAMETER_DEFAULT = 0.30       # m, Ø padrão das estacas do binário (item 8.34a, D-148)
# item 8.61 (decisão do engenheiro em 2026-11-03): solo à frente de 40 cm como padrão de trecho novo
H_FRONT_PADRAO = 0.40
# pedido do Eng. Rodrigo (05/11/2026): peso específico padrão do solo = 1,90 tf/m³ no projeto com que o app abre e no
# "Projeto novo" (`projeto_inicial`), em kN/m³ (1 tf = 9,80665 kN, ISO 80000-4). `new_segment` e o `example()` guardam
# 18 kN/m³: são a base dos oráculos à mão dos testes.
GAMMA_SOLO_PADRAO = 1.90 * 9.80665
FOUNDATION_SOIL_MODES = ('sigma_adm', 'parameters')


def new_criteria():
    """Critérios de cálculo. FS mínimos da NBR 11682:2009 (estabilidade de encostas — estruturas de
    contenção): tombamento 2,0; deslizamento 1,5; capacidade de carga da fundação 3,0. O número da
    tabela/seção da norma não foi conferido no texto original: ver docs/DUVIDAS.md (D-07).
    fs_bearing só se aplica à capacidade de carga calculada por parâmetros do solo; com σadm não
    há FS adicional (D-06, decisão final no item 4.4).
    e/B máximo = 1/6 (resultante no núcleo central, base inteiramente comprimida) — hipótese
    conservadora, ver docs/DUVIDAS.md (D-02).
    Combinações dos esforços (item 4.5, murocalc/esforcos.py, D-34): coeficientes de ponderação
    do ELU normal da NBR 6118:2026, Tab. 11.1 (NBR 8681:2003): permanentes — peso próprio, peso do
    solo e empuxo de terra (ação permanente direta, NBR 6118:2026, 11.3.2) — γg = 1,4
    desfavorável / 1,0 favorável; EMPUXO DE TERRA com campo próprio `gamma_earth` = 1,4
    desfavorável / `gamma_earth_fav` = 1,0 (NBR 6118:2026, Tab. 11.1, ações permanentes agrupadas
    — decisão do engenheiro em 2026-10-22, D-34; o campo continua editável em Critérios, ex. 1,5
    da NBR 8681:2003 para empuxos considerados separadamente). Arquivos antigos SEM o campo
    recebem 1,4 (via `_merge` em `_normalize_segment`); arquivos que já gravaram um valor (ex.
    1,5, padrão até a v0.5.0) mantêm o valor gravado — escolha salva não é sobrescrita.
    Variável (sobrecarga q e o seu
    empuxo) γq = 1,4 (favorável: 0); água (empuxo
    hidrostático e subpressão no NA de cálculo) γ = 1,4 / 1,0 (hipótese conservadora, D-34).
    Fatores de redução da sobrecarga para o ELS (NBR 6118:2026, Tab. 11.2):
    ψ1 = 0,7 (combinação frequente, ELS-W) e ψ2 = 0,6 (quase permanente) — valores de
    "bibliotecas, arquivos, oficinas e garagens", os maiores da tabela para cargas acidentais de
    edifícios (conservador para a sobrecarga do terrapleno — D-34).
    Planta (item 2.5, D-21 — decisão do engenheiro em 2026-10-22): `acute_angle_min` = limite
    (graus) do AVISO de canto agudo na planta, padrão 30° (emenda em meia-esquadria de
    1/sen(15°) = 3,9 vezes a espessura). Não é limite normativo e não entra no cálculo; faixa
    aceita 0° <= θ <= 90° (0 desliga o aviso; 90° avisa todo canto agudo no sentido geométrico).
    Arquivos antigos sem o campo recebem 30° (via `_merge` em `_normalize_segment`)."""
    return dict(method='Rankine', fs_overturning=2.0, fs_sliding=1.5, fs_bearing=3.0,
                e_max_ratio=1 / 6, gamma_g=1.4, gamma_g_fav=1.0, gamma_earth=1.4,
                gamma_earth_fav=1.0, gamma_q=1.4, gamma_water=1.4,
                gamma_water_fav=1.0, psi1=0.7, psi2=0.6, acute_angle_min=ACUTE_ANGLE_MIN,
                # item 8.74 (D-206, decisão do engenheiro de 2026-11-04): c' no empuxo ativo do muro em L por padrão, com a
                # pressão mínima de fluido equivalente k_min·z (kPa/m; 0 = sem) nas camadas com c' > 0 e água na fenda
                # só nas camadas não drenadas (φ' = 0) — as regras da cortina (D-144, D-163)
                coesao_ativo_muro=True, mefp_muro=5.0)



def new_travamento():
    """Topo da haste travado no muro em L (item 8.50, D-174): `y` None = o topo; `empuxo` 'repouso' (K0, padrão) ou 'ativo'; `sequencia` 'reaterro_apos' (padrão) ou 'reaterro_antes'."""
    return dict(enabled=False, y=None, empuxo='repouso', sequencia='reaterro_apos')



def new_key():
    """Dente de deslizamento (opcional, padrão desligado = L normal). `position` = x da face do
    dente mais próxima da origem; `width` na direção x; `height` abaixo da face inferior da base."""
    return dict(enabled=False, width=0.30, height=0.30, position=0.0)



def new_drainage():
    """Drenagem (imagem 03). Valores usuais de projeto, não normativos (editáveis): barbacã Ø 75 mm
    a cada 1,5 m; dreno de brita de 30 cm no tardoz, 30 cm abaixo do topo, com filtro de areia de
    10 cm (`sand_thickness`, valor inicial da imagem 03, editável, não normativo — DUVIDAS D-14);
    dreno de fundo com tubo perfurado Ø 100 mm envolto em 30 cm de brita; impermeabilização da
    face em contato com o solo.
    Manta geocomposta (`geotextile`, decisão do engenheiro em 2026-10-22 — D-14/D-25): envolve a
    brita do lado do solo/areia; padrão DESLIGADA e SEM gramatura (`weight_gm2` = None, g/m²: dado
    do projeto/fornecedor, nada inventado). Ligada exige gramatura > 0.
    Transpasse (decisão do engenheiro em 2026-10-22, D-25): `overlap` = largura do transpasse
    entre panos (m) e `roll_width` = largura do rolo (m), ambos SEM valor inicial (None = não
    informado: o transpasse não é quantificado e o 3D avisa); overlap >= 0 (0 = sem transpasse);
    com overlap > 0 a largura do rolo é obrigatória e > overlap (regra em
    murocalc/drenagem3d.area_transpasse).
    `situacao` ('aterro' | 'corte', padrão 'aterro'; decisão do engenheiro em 2026-10-22, D-14):
    escolhe a variante do DETALHE TÍPICO de drenagem das folhas DXF (06 = aterro, 07 = corte, com
    as estacas da fundação). Não entra no cálculo nem no quantitativo. A manta é o GEOCOMPOSTO
    drenante (MacDrain 2L do detalhe típico) e envolve a brita E o tubo (sem luva separada)."""
    return dict(situacao=SITUACOES_DRENAGEM[0], weep_holes=dict(enabled=True, diameter=0.075, spacing=1.5),
                back_drain=dict(enabled=True, thickness=0.30, top_gap=0.30, sand_filter=True,
                                sand_thickness=0.10),
                bottom_drain=dict(enabled=True, pipe_diameter=0.10, gravel=0.30),
                waterproofing=True,
                geotextile=dict(enabled=False, weight_gm2=None, overlap=None, roll_width=None))



def new_reinforcement():
    """Armadura adotada por posição: Ø (mm, NBR 7480) e espaçamento (m). Ponto de partida para o
    dimensionamento; os valores calculados virão do módulo estrutural.
    `key` (opcional, item 5.1, D-41): armadura do dente de deslizamento {diameter, spacing}; AUSENTE
    (ou null no arquivo, descartado na normalização) = não informada: o dente ligado fica sem
    posição de armadura e com pendência. Não faz parte de REINFORCEMENT_POSITIONS (as telas de
    armadura e o pré-dimensionamento tratam só as cinco); use `reinforcement.get('key')`."""
    return dict(stem_soil=dict(diameter=10., spacing=0.15),
                stem_free=dict(diameter=8., spacing=0.20),
                base_top=dict(diameter=10., spacing=0.15),
                base_bottom=dict(diameter=10., spacing=0.15),
                distribution=dict(diameter=6.3, spacing=0.20))



def new_foundation_soil():
    """Solo de fundação (item 4.4c, D-33): modo 'sigma_adm' (padrão; usa soil.sigma_adm) ou
    'parameters' (c', φ', γ; capacidade de carga com FS). Parâmetros sem padrão (None = não
    informado): nada é inventado."""
    return dict(mode='sigma_adm', gamma=None, gamma_sat=None, phi=None, c=None,
                gamma_front=None, phi_front=None)



def new_foundation():
    return dict(type='direct', piles=None)



def new_piles():
    """Estacas em binário (dados de projeto). x_front e x_back = posição das duas linhas de
    estacas na seção (eixo x da convenção), DERIVADAS de Ø e B pela folga de 0,10 m (item 8.34a,
    D-148; `validate` as reescreve — os valores abaixo são os de B = 2,0 m); `informar` = medida
    que o usuário informa na tela ('B' largura da base | 'e' distância entre eixos). Ø 0,30 m
    (padrão da D-148). `spacing` = espaçamento longitudinal comum;
    `spacing_front`/`spacing_back` = espaçamento próprio de cada linha (None = `spacing`, item
    6.3a). `length` = comprimento da estaca (m; valor inicial 4,0 m — hipótese de valor usual,
    editável, D-56; não entra no cálculo do binário).
    As capacidades ADMISSÍVEIS por estaca (kN, com o FS; D-54) — compressão, tração e horizontal —
    vêm do projeto geotécnico e NÃO têm padrão: None = não informada (verificação das estacas
    "Não verificado"; docs/DUVIDAS.md D-12). Geometria inicial editável, não normativa."""
    return dict(kind='Hélice contínua', diameter=PILE_DIAMETER_DEFAULT, spacing=2.0, spacing_front=None,
                spacing_back=None, x_front=0.25, x_back=1.75, informar='B', length=PILE_LENGTH_DEFAULT,
                compression=None, tension=None, horizontal=None)



def new_materials():
    """CAA II (urbana) com C30 e CA-50; γc = 1,4 e γs = 1,15 (NBR 6118:2026, Tab. 12.1, combinações
    normais); concreto armado 25 kN/m³ (NBR 6118:2026, 8.2.2).
    Cobrimento de 45 mm nas faces em contato com o solo (nota da Tab. 7.2 da NBR 6118:2026: c_nom >= 45 mm
    nas peças em contato com o solo junto aos elementos de fundação) e 30 mm na face livre (Tab. 7.2, CAA II):
    padrão decidido pelo engenheiro em 2026-11-03 (item 8.61; antes 50 mm, D-03), editável na tela.
    CA-50, γc, γs e o peso específico ficam fixos na tela (item 8.61): são os da norma e não se editam."""
    return dict(fck=30., fyk=500., exposure_class='II', cover_soil=0.045, cover_free=0.03,
                gamma_c=1.4, gamma_s=1.15, concrete_weight=25.)



def exigir_muro(segment):
    """Recusa (ValueError) um trecho que não é muro em L nas funções de cálculo do muro."""
    if segment.get('typology') == 'CORTINA':
        raise ValueError(f'Trecho {segment.get("name", "")}: tipologia CORTINA (cortina de estacas) — '
                         'as verificações do muro em L não se aplicam; a cortina é verificada por '
                         'murocalc.cortina.verificacao (item 8.19); a memória da cortina entra no item '
                         '8.23 (Fase 8).')



def new_segment(name='T1', wall_height=3.0, base_level=0.0):
    """Trecho L-INT com valores plausíveis de demonstração (não é laudo): solo arenoso
    γ = 18 kN/m³, φ' = 30°, c' = 0, δ = 2/3 φ' (usado só no método de Coulomb), sobrecarga 10 kPa."""
    H = wall_height
    return dict(
        name=name, typology='L-INT', fill_side='left', base_level=base_level,
        section=dict(wall_height=H, t_top=0.20, t_base=0.20, tapered=False, base_height=0.30, travamento=new_travamento(),
                     B=2.0, a=0.30, key=new_key()),
        soil=dict(h_soil=H, gamma=18., gamma_sat=None, phi=30., c=0., delta=20., beta=0., q=10.,
                  water_level=None, passive=False, h_front=H_FRONT_PADRAO, sigma_adm=200., layers=[]),
        materials=new_materials(), reinforcement=new_reinforcement(), foundation=new_foundation(),
        foundation_soil=new_foundation_soil(), drainage=new_drainage(), criteria=new_criteria(),
        armadura_auto={p: True for p in REINFORCEMENT_POSITIONS + ('bloco_estribo',)})     # item 8.59: trecho novo nasce com a armadura automática




def example():
    """O exemplo de 3 trechos do MuroCalc (`project.example`), base dos oráculos dos testes vindos do app."""
    t1 = new_segment('T1')
    t2 = new_segment('T2')
    t3 = new_segment('T3', wall_height=3.5, base_level=-0.5)
    t3['section'].update(base_height=0.35, B=2.3)
    for t in (t1, t2, t3):
        t['armadura_auto'] = {p: False for p in REINFORCEMENT_POSITIONS + ('bloco_estribo',)}
        t['materials']['cover_soil'] = 0.05
        t['soil']['h_front'] = 0.0
        t['soil']['gamma'] = 18.
    return dict(schema_version=1, format='MuroCalc', name='Exemplo — muro em L de 3 trechos', author='',
                alignment=dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.), dict(x=10., y=6.),
                                         dict(x=13., y=10.)], closed=False),
                segments=[t1, t2, t3])


LAYER_SUM_TOL = 1e-3       # m: `project.LAYER_SUM_TOL` do MuroCalc


def _validar_camadas(so, wso):
    """Camadas do aterro (P.6c8c2): as regras do `project._validate_layers` do MuroCalc para o muro (sem a cortina e
    sem as molas de Winkler, que o muro em L não usa), com as mesmas mensagens. Lista do topo para baixo, a partir de
    h_solo; a soma das espessuras é h_solo; γsat obrigatório na camada com parte abaixo do NA."""
    layers = so.get('layers') or []
    if len(layers) > 20:
        raise ValueError(f'{wso}camadas: no máximo 20.')
    topo = so['h_soil']
    for i, k in enumerate(layers):
        wl = f'{wso}camada {i + 1}: '
        if not (k['thickness'] > 0 and k['gamma'] > 0 and k.get('c', 0.) >= 0):
            raise ValueError(f'{wl}espessura e γ positivos; c\' não negativo.')
        if not 0 <= k['phi'] < 50:
            raise ValueError(f"{wl}φ' deve estar entre 0° (inclusive) e 50° (exclusive).")
        if k['phi'] == 0 and k.get('c', 0.) <= 0:
            raise ValueError(f"{wl}com φ' = 0 (análise não drenada) informe a coesão c > 0.")
        if so.get('beta', 0.) > k['phi'] + TOL or so['delta'] > k['phi'] + TOL:
            raise ValueError(f"{wl}β e δ não podem passar do φ' da camada.")
        base = topo - k['thickness']
        if k.get('gamma_sat') is not None:
            if not k['gamma_sat'] > 10:
                raise ValueError(f'{wl}gamma_sat deve ser maior que 10.')
        elif so['water_level'] is not None and base < so['water_level'] - TOL:
            raise ValueError(f"{wl}a camada fica abaixo do nível d'água: informe γsat.")
        topo = base
    if layers and abs(topo) > LAYER_SUM_TOL:
        soma = so['h_soil'] - topo
        raise ValueError(f'{wso}a soma das espessuras das camadas ({soma:.2f} m) deve ser igual a '
                         f'h_solo ({so["h_soil"]:.2f} m).'.replace('.', ','))


def _validar_materiais(s, w, tt, hb):
    """O bloco de materiais do `project.validate` do MuroCalc (P.6c8b), com as mesmas mensagens."""
    m = s['materials']
    wm = w + 'materiais: '
    for k in ('fck', 'fyk', 'cover_soil', 'cover_free', 'concrete_weight'):
        if not (isinstance(m[k], (int, float)) and math.isfinite(m[k]) and m[k] > 0):
            raise ValueError(f'{wm}{k} deve ser positivo.')
    for k in ('gamma_c', 'gamma_s'):
        if not (isinstance(m[k], (int, float)) and math.isfinite(m[k]) and m[k] >= 1):
            raise ValueError(f'{wm}{k} deve ser >= 1.')
    caa = m.get('exposure_class')
    if caa not in FCK_MIN:
        raise ValueError(f'{wm}classe de agressividade ambiental deve ser I, II, III ou IV.')
    if not 20 <= m['fck'] <= 90:
        raise ValueError(f'{wm}fck: domínio da NBR 6118 é C20 a C90.')
    if m['fck'] < FCK_MIN[caa]:
        raise ValueError(f'{wm}CAA {caa} exige concreto >= C{FCK_MIN[caa]:g} (NBR 6118:2026, Tab. 7.1).')
    if m['fyk'] not in FYK_VALUES:
        raise ValueError(f'{wm}fyk deve ser 250, 500 ou 600 MPa (CA-25, CA-50, CA-60).')
    if m['cover_soil'] < COVER_MIN_SOIL[caa] - TOL or m['cover_free'] < COVER_MIN_FREE[caa] - TOL:
        raise ValueError(f'{wm}cobrimento abaixo do mínimo da NBR 6118:2026 Tab. 7.2 para CAA {caa} '
                         f'(contato com o solo {COVER_MIN_SOIL[caa] * 1000:g} mm, '
                         f'face livre {COVER_MIN_FREE[caa] * 1000:g} mm).')
    if m['cover_soil'] + m['cover_free'] >= tt - TOL:
        raise ValueError(f'{wm}os cobrimentos não cabem na espessura do topo do fuste.')
    if 2 * m['cover_soil'] >= hb - TOL:
        raise ValueError(f'{wm}os cobrimentos não cabem na altura da base.')


def validar_trecho(s):
    """As regras do `project.validate` do MuroCalc que o motor pressupõe (seção, dente, solo, NA, camadas, materiais e
    Ø da armadura), com as
    mesmas mensagens; ValueError no primeiro problema. Não normaliza nada (o trecho vem do adaptador ou dos testes)."""
    w = f"Trecho {s.get('name', '')}: "
    if s.get('typology') not in ('L-INT', 'L-EXT'):
        raise ValueError(f'{w}tipologia L-INT ou L-EXT (o motor do Estructo só tem o muro em L).')
    f = s['foundation']
    if f['type'] not in ('direct', 'piles'):
        raise ValueError(f'{w}fundação: tipo deve ser direct (sapata corrida) ou piles (estacas).')
    if f['type'] == 'piles':
        # P.6c10 (17/11/2026): as regras do `project.validate` do app para as estacas, numa só implementação
        # (`estacas.geometria_estacas` e `capacidades_estacas`, item 6.3a do app)
        from estructo.fundacoes.muros.motor import estacas as _EST
        if not isinstance(f.get('piles'), dict):
            raise ValueError(f'{w}fundação: com estacas, informe os dados das estacas.')
        try:
            g = _EST.geometria_estacas(f['piles'], s['section']['B'])
            _EST.capacidades_estacas(s)
        except ValueError as exc:
            raise ValueError(f'{w}estacas: {exc}') from None
        # as duas normalizações do `project.validate` do app que o motor das estacas pressupõe (exceção à regra
        # «não normaliza»): eixos derivados pela folga de 0,10 m (item 8.34a, D-148) e o estribo do bloco padrão
        # (item 8.60, D-193: o da distribuição, 2 ramos)
        f['piles']['x_front'], f['piles']['x_back'] = g['x_front'], g['x_back']
        f['piles'].pop('capacity_basis', None)       # campo antigo do app (6.2a): a capacidade é sempre admissível (D-54)
        r = s['reinforcement']
        if r.get('bloco_estribo') is None:
            d_ = r['distribution']
            r['bloco_estribo'] = dict(diameter=d_['diameter'], spacing=d_['spacing'], ramos=2)
        else:
            r['bloco_estribo'].setdefault('ramos', 2)
            n = r['bloco_estribo']['ramos']
            if isinstance(n, bool) or not isinstance(n, (int, float)) or n != int(n) or not 2 <= n <= 16 or int(n) % 2:
                raise ValueError(f'{w}armadura bloco_estribo: ramos: número par de 2 a 16.')
            r['bloco_estribo']['ramos'] = int(n)
    sec, so = s['section'], s['soil']
    ws = w + 'seção: '
    for k in ('wall_height', 't_top', 't_base', 'base_height', 'B'):
        if not (isinstance(sec[k], (int, float)) and math.isfinite(sec[k]) and sec[k] > 0):
            raise ValueError(f'{ws}{k} deve ser positivo.')
    H, tt, tb, hb, B, a = (sec[k] for k in ('wall_height', 't_top', 't_base', 'base_height', 'B', 'a'))
    if a < 0:
        raise ValueError(f'{ws}a não pode ser negativo.')
    if sec['tapered']:
        if tt > tb + TOL:
            raise ValueError(f'{ws}fuste trapezoidal exige t_top <= t_base.')
    elif abs(tt - tb) > TOL:
        raise ValueError(f'{ws}fuste prismático exige t_base = t_top (ligue "fuste trapezoidal" para variar).')
    if hb >= H - TOL:
        raise ValueError(f'{ws}a altura da base h deve ser menor que a altura do muro h_muro.')
    if a + tb > B + TOL:
        raise ValueError(f'{ws}o fuste sai da base: a + t_base = {a + tb:.3f} m > B = {B:.3f} m.')
    if s['typology'] == 'L-INT' and a + tb >= B - 1e-6:
        raise ValueError(f'{ws}L-INT exige talão sob o aterro: a + t_base deve ser menor que B '
                         f'(talão = B - a - t_base > 0).')
    if s['typology'] == 'L-EXT' and abs(a + tb - B) > 1e-6:
        raise ValueError(f'{ws}L-EXT (divisa) não tem talão sob o vizinho: exige a + t_base = B '
                         f'(a = {B - tb:.3f} m).')
    key = sec['key']
    if key['enabled'] and (key['width'] <= 0 or key['height'] <= 0 or key['position'] < 0
                           or key['position'] + key['width'] > B + TOL):
        raise ValueError(f'{ws}dente: largura e altura positivas, dentro da base.')
    wso = w + 'solo: '
    if not so['h_soil'] > 0 or not so['gamma'] > 0 or so['c'] < 0 or so['q'] < 0 or so['delta'] < 0:
        raise ValueError(f"{wso}h_solo e γ positivos; c', δ e q não negativos.")
    if not 0 <= so['phi'] < 50:
        raise ValueError(f"{wso}φ' deve estar entre 0° (inclusive) e 50° (exclusive).")
    if so['phi'] == 0 and so['c'] <= 0:
        raise ValueError(f"{wso}com φ' = 0 (análise não drenada) informe a coesão c > 0.")
    if so['delta'] > so['phi'] + TOL:
        raise ValueError(f"{wso}δ (atrito solo-muro) não pode passar de φ'.")
    if so.get('beta', 0.) > so['phi'] + TOL:
        raise ValueError(f"{wso}inclinação do terrapleno β não pode passar de φ'.")
    if so['h_soil'] > H + TOL:
        raise ValueError(f'{wso}h_solo não pode passar da altura do muro.')
    if so['water_level'] is not None:
        if so['water_level'] > so['h_soil'] + TOL:
            raise ValueError(f"{wso}o nível d'água não pode ficar acima do solo arrimado (h_solo).")
        if so['gamma_sat'] is None and not so.get('layers'):
            raise ValueError(f"{wso}com nível d'água, informe γsat.")
    _validar_camadas(so, wso)
    _validar_materiais(s, w, tt, hb)
    r = s['reinforcement']
    for k in REINFORCEMENT_POSITIONS + tuple(x for x in ('key', 'bloco_estribo') if r.get(x) is not None):
        wr = f'{w}armadura {k}: '
        bar = r[k]
        if not (bar['diameter'] > 0 and bar['spacing'] > 0):
            raise ValueError(f'{wr}diameter e spacing devem ser positivos.')
        if bar['diameter'] not in BITOLAS:
            raise ValueError(f'{wr}Ø comercial em mm ({", ".join(f"{b:g}" for b in BITOLAS)}; NBR 7480).')
    return s


def validate(project):
    """Os trechos do projeto validados por `validar_trecho` (o nome do app, para os testes vindos dele)."""
    p = copy.deepcopy(project)
    for s in p['segments']:
        validar_trecho(s)
    return p
