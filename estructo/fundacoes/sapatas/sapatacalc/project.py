"""Contrato JSON v4: unidades kN, m, kPa; ações simultâneas já combinadas.

v2 acrescentou, opcionais e sem valores físicos implícitos: materiais e armadura (`materials`),
perfil do solo para recalques (`settlement`) e opções do modelo de placa sobre molas (`plate`).
v3 acrescenta a cota de apoio Df em `footing.depth` (antes `settlement.depth`), os parâmetros de
resistência do solo para a capacidade de carga (`bearing`) e o Ø das barras dos pilares
(`materials.column_bar_diameter`). Arquivos antigos são migrados explicitamente por `migrate`: os
dados novos entram vazios (None) e as verificações que dependem deles ficam "Não verificado".
v4 acrescenta a forma da sapata (`footing.shape`: retangular ou trapezoidal, com a altura da borda
`h0` e a folga da plataforma em torno do pilar `folga`), a sondagem SPT lida (`boring`) e a
verificação em lote com os esforços do TQS (`batch`); arquivos v3 são abertos como retangulares,
sem sondagem e sem lote."""
import copy
import hashlib
import json
import math
from .geometry import validate_polygon, outline, columns_overlap
from .rules import BITOLAS

NATURES = ('Característica', 'De cálculo')
SHAPES = ('Retangular', 'Circular', 'Poligonal')
SCHEMA_VERSION = 4
FOOTING_SHAPES = ('Retangular', 'Trapezoidal')
KV_MODES = ('Calibrado pelo recalque', 'Informado')


def new_column(name='P1', x=0., y=0.):
    return dict(id=name, shape='Retangular', x=x, y=y, angle=0., width=0.4,
                depth=0.4, diameter=0.4, vertices=[[-.2, -.2], [.2, -.2], [.2, .2], [-.2, .2]])


def new_action(column='P1', case='C1', N=600.):
    return dict(case=case, column=column, N=N, Hx=0., Hy=0., Mx=0., My=0., Mz=0., z=0.)


def new_materials():
    """Concreto C30 e CA-50 com os coeficientes usuais da NBR 6118 (12.4.1); Ø das barras da
    malha inferior para estimar d = h - cobrimento - Ø (média das duas camadas) e Ø das barras
    longitudinais dos pilares (arranque). Armadura transversal (0.7.0): estribos de punção e de
    cortante dimensionados quando a sapata sem armadura não atende, com o Ø informado."""
    return dict(fck=30., fyk=500., gamma_c=1.4, gamma_s=1.15, bar_diameter=12.5, alpha_e=1.,
                column_bar_diameter=16., transverse_reinforcement=True, stirrup_diameter=8.)


def new_info():
    """Identificação da obra para a capa do memorial (textos livres, podem ficar vazios)."""
    return dict(client='', location='', company='', registration='')


def new_bearing():
    """Parâmetros sintéticos de demonstração (areia medianamente compacta); substituir por laudo."""
    return dict(c=0., phi=30., gamma=18., gamma_sat=None, water_depth=None, depth_factors=False,
                source='Parâmetros sintéticos para demonstração; substituir por laudo/ensaio.')


def new_plate():
    return dict(kv_mode='Calibrado pelo recalque', kv=0., kv_source='', elements=40,
                stiffness_factor=1., kv_min_factor=None, kv_max_factor=None)


def new_layer(top=0., bottom=10., E=20., nu=.3, description='Camada 1'):
    return dict(top=top, bottom=bottom, E=E, nu=nu, description=description)


def new_settlement():
    return dict(relief_unit_weight=0., limit=25., distortion_limit=1/500, rotation_limit=1/500,
                max_depth_factor=4.,
                source='Perfil sintético para demonstração; substituir por sondagem/laudo.',
                layers=[new_layer()])


def example(kind='Centrada'):
    p = dict(schema_version=SCHEMA_VERSION, name='Exemplo — '+kind, author='',
             footing=dict(B=2., L=3., h=.6, cover=.04, concrete_weight=25., depth=1.5, shape='Retangular',
                          h0=None, folga=None),
             columns=[new_column()], cases=[dict(id='C1', nature='Característica',
                source='Caso sintético para testes; ações simultâneas na base do pilar.', self_weight_factor=0.)],
             actions=[new_action()], soil=dict(limit=200., nature='Característica',
                source='Valor sintético para demonstração; substituir por laudo.', mode='Admissível'),
             rigid_contact=True, materials=new_materials(), settlement=new_settlement(),
             plate=new_plate(), bearing=new_bearing(), info=new_info(), boring=None, batch=None,
             lever=None)
    # arranque com Ø 12,5 nos exemplos: com o trecho reto real (0.7.22, DET-5) o Ø 16 não ancora em h = 60 cm
    p['materials']['column_bar_diameter'] = 12.5
    if kind == 'Excêntrica':
        p['actions'][0]['My'] = 300.
    if kind == 'Biaxial':
        p['actions'][0].update(My=120., Mx=-180.)
    if kind == 'Trapezoidal':
        p['footing'].update(B=2.4, L=2.4, h=.7, shape='Trapezoidal', h0=.25, folga=.025)
        p['actions'][0]['N'] = 900.
    if kind in ('Associada', 'Associada trapezoidal'):
        p['footing'].update(B=6., L=2.)
        if kind == 'Associada trapezoidal':
            p['footing'].update(shape='Trapezoidal', h0=.4, folga=.05)
        p['columns'] = [new_column('P1', -1.5), new_column('P2', 1.5)]
        p['actions'] = [new_action('P1', N=300.), new_action('P2', N=300.)]
    if kind == 'Viga alavanca':
        # Exemplo 8 de Bastos (2019, 1.10.5): C20, c = 4 cm, σadm = 200 kPa, pilares com Ø 12,5 mm
        from .alavanca import new_lever
        p['lever'] = new_lever()
        p['materials'].update(fck=20., column_bar_diameter=12.5)
        p['soil']['source'] = 'Bastos (2019), Exemplo 8: σadm = 0,02 kN/cm².'
    # combinação de cálculo do mesmo carregamento (γf = 1,4 aplicado aqui, não pelo programa)
    p['cases'].append(dict(id='C2', nature='De cálculo', self_weight_factor=0.,
                           source='Caso sintético: C1 × 1,4, já combinado.'))
    p['actions'] += [dict(a, case='C2', **{k: 1.4*a[k] for k in ('N', 'Hx', 'Hy', 'Mx', 'My', 'Mz')})
                     for a in p['actions']]
    return p


def exemplo_inicial():
    """Projeto com que o programa abre (e o do «Novo projeto»): a sapata 2,00 × 3,00 m do exemplo
    padrão na forma trapezoidal (folga de 2,5 cm), pedido do usuário em 01/11/2026. Mesmas ações e
    solo do exemplo padrão. Altura h = 90 cm no pilar e h0 = 50 cm na borda (1.2.0, pedido do
    usuário): com h = 60 cm a sapata é flexível (balanço 1,30 m > (a − ap)/3), o modelo automático vai
    à placa, a ancoragem não cabe e o pico de pressão passa do limite; com h = 90 cm é rígida, e
    h0 = 50 cm é o menor valor (passo de 5 cm) com as faces até 30°, sem fôrma superior."""
    p = example()
    p['name'] = 'Exemplo — Sapata trapezoidal'
    p['footing'].update(shape='Trapezoidal', h=.9, h0=.5, folga=.025)
    return p


def com_peso_proprio(p):
    """Exemplo para a interface: peso da sapata e do reaterro com 1,0 nas características e 1,4 nas de
    cálculo (auditoria ACO-01: o exemplo sem peso próprio, usado nos testes analíticos, subestimava a
    pressão no solo de quem partia dele)."""
    for c in p['cases']:
        if c.get('finalidade', 'geral') == 'geral' and c['self_weight_factor'] == 0:
            c['self_weight_factor'] = 1. if c['nature'] == 'Característica' else 1.4
    return p


# Dimensões dos exemplos da interface (botão «Exemplos» e examples/*.json) quando o exemplo dos
# testes analíticos fica fora do domínio: com 2,00 × 3,00 × 0,60 m o balanço c = 1,30 m passa de
# (a − ap)/3 = 0,87 m (NBR 6118:2026, 22.6.1), a sapata é flexível e a base rígida forçada deixa a
# flexão «Não verificado»; as excêntricas ainda excediam o limite de pressão. Medidas mínimas (passo
# de 0,20 m em B e L, 0,10 m em h) com que o exemplo atende a todas as verificações.
DIMENSOES_INTERFACE = {
    'Centrada': dict(h=.9),
    'Excêntrica': dict(B=3.4, L=2.2, h=1.),
    'Biaxial': dict(B=2.8, L=2.8, h=.8),
}


def exemplo_da_interface(kind='Centrada'):
    """Exemplo como a interface o carrega: com o peso próprio (com_peso_proprio) e, nos exemplos
    isolados retangulares, as dimensões de DIMENSOES_INTERFACE, para que todo exemplo mostre um
    dimensionamento completo. O example() dos testes analíticos não muda."""
    p = com_peso_proprio(example(kind))
    p['footing'].update(DIMENSOES_INTERFACE.get(kind, {}))
    return p


def migrate(project):
    """v1 → v2 → v3 → v4 sem inventar dados físicos: blocos novos vazios e placa com opções
    padrão; na v3, Df passa de settlement.depth para footing.depth (None se não havia perfil); na
    v4, a sapata fica retangular."""
    if not isinstance(project, dict) or type(project.get('schema_version')) is not int:
        return project
    if project['schema_version'] == 1:
        project = copy.deepcopy(project)
        project['schema_version'] = 2
        project.setdefault('materials', None)
        project.setdefault('settlement', None)
        project.setdefault('plate', new_plate())
    if project['schema_version'] == 2:
        project = copy.deepcopy(project)
        project['schema_version'] = 3
        s = project.get('settlement')
        if isinstance(project.get('footing'), dict):
            project['footing'].setdefault('depth', s.pop('depth', None) if isinstance(s, dict) else None)
        if isinstance(project.get('materials'), dict):
            project['materials'].setdefault('column_bar_diameter', None)
        project.setdefault('bearing', None)
        project.setdefault('info', new_info())
    if project['schema_version'] == 3:
        project = copy.deepcopy(project)
        project['schema_version'] = 4
        if isinstance(project.get('footing'), dict):
            for k, v in (('shape', 'Retangular'), ('h0', None), ('folga', None)):
                project['footing'].setdefault(k, v)
        project.setdefault('boring', None)
        project.setdefault('batch', None)
    if project['schema_version'] == 4 and isinstance(project.get('plate'), dict) and 'kv_min_factor' not in project['plate']:
        # 0.6.1: envoltória de molas opcional, desligada nos arquivos anteriores
        project = copy.deepcopy(project)
        project['plate'].update(kv_min_factor=None, kv_max_factor=None)
    if (project['schema_version'] == 4 and isinstance(project.get('materials'), dict)
            and 'transverse_reinforcement' not in project['materials']):
        # 0.7.0: armadura de punção e de cortante opcional, desligada nos arquivos anteriores
        project = copy.deepcopy(project)
        project['materials'].update(transverse_reinforcement=False, stirrup_diameter=8.)
    if project['schema_version'] == 4 and 'lever' not in project:
        # 0.4.3: viga alavanca opcional (sapata de divisa), ausente nos arquivos anteriores
        project = copy.deepcopy(project)
        project['lever'] = None
    return project


def number(obj, key, lower=None, strict=False):
    v = obj.get(key)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f'{key}: informe um número finito.')
    if lower is not None and (v <= lower if strict else v < lower):
        raise ValueError(f'{key}: valor deve ser {">" if strict else ">="} {lower}.')
    if abs(v) > 1e12:
        raise ValueError(f'{key}: magnitude fora do limite de entrada (1e12).')
    return v


def text(obj, key, required=True):
    value = obj.get(key)
    if not isinstance(value, str) or len(value) > 1000 or (required and not value.strip()):
        raise ValueError(f'{key}: texto inválido ou ausente (máximo 1000 caracteres).')
    return value


def validate(project):
    """Falha fechada: não preenche dados ausentes com zeros ou padrões."""
    if not isinstance(project, dict) or type(project.get('schema_version')) is not int or project['schema_version'] != SCHEMA_VERSION:
        raise ValueError(f'Versão de projeto não suportada; esperado schema_version={SCHEMA_VERSION} (arquivos 1 são migrados ao abrir).')
    try:
        json.dumps(project, allow_nan=False)
    except (ValueError, TypeError, OverflowError, RecursionError) as exc:
        raise ValueError('Projeto contém valores não finitos ou dados não serializáveis.') from exc
    text(project, 'name'); text(project, 'author', False)
    info = project.get('info')
    if not isinstance(info, dict):
        raise ValueError('info: objeto obrigatório (identificação da obra).')
    for key in ('client', 'location', 'company', 'registration'):
        text(info, key, False)
    if info.get('revision') is not None:          # revisão do memorial (opcional; "00" se vazia)
        text(info, 'revision', False)
        if len(info['revision']) > 10:
            raise ValueError('revision: no máximo 10 caracteres.')
    for key in ('footing', 'soil'):
        if not isinstance(project.get(key), dict):
            raise ValueError(f'{key}: objeto ausente.')
    f = project['footing']
    for key in ('B', 'L', 'h', 'concrete_weight'):
        number(f, key, 0, True)
    number(f, 'cover', 0, True)
    if f.get('depth', 'ausente') is not None:
        number(f, 'depth', 0)
    if f.get('backfill_gamma') is not None:      # 1.2.1; ausente = γ do solo de apoio
        number(f, 'backfill_gamma', 0, True)
        if not 5 <= f['backfill_gamma'] <= 30:
            raise ValueError('footing.backfill_gamma: γ do reaterro em kN/m³, entre 5 e 30.')
    if f['cover'] >= f['h']/2:
        raise ValueError('Cobrimento deve ser menor que metade da altura.')
    if f.get('shape') not in FOOTING_SHAPES:
        raise ValueError('footing.shape: forma da sapata desconhecida (Retangular ou Trapezoidal).')
    if f['shape'] == 'Retangular':
        if f.get('h0') is not None or f.get('folga') is not None:
            raise ValueError('Sapata retangular: h0 e folga devem ficar vazios.')
    else:
        number(f, 'h0', 0, True); number(f, 'folga', 0)
        if f['h0'] > f['h']+1e-12:
            raise ValueError('Sapata trapezoidal: a altura da borda h0 não pode passar de h.')
        if f['cover'] >= f['h0']/2:
            raise ValueError('Sapata trapezoidal: o cobrimento deve ser menor que h0/2.')
    if type(project.get('rigid_contact')) is not bool:
        raise ValueError('Declare explicitamente a hipótese de contato rígido.')
    if type(project.get('contact_auto', False)) is not bool:
        raise ValueError('contact_auto: verdadeiro ou falso (modelo de contato pela classificação).')
    for key, maximum in [('columns', 100), ('cases', 200), ('actions', 10000)]:
        if not isinstance(project.get(key), list) or not 1 <= len(project[key]) <= maximum or not all(isinstance(i, dict) for i in project[key]):
            raise ValueError(f'{key}: lista de objetos obrigatória, até {maximum} entradas.')
    columns = project['columns']
    ids = []
    for col in columns:
        ids.append(text(col, 'id'))
        if col.get('shape') not in SHAPES:
            raise ValueError('Formato de pilar desconhecido.')
        for key in ('x', 'y', 'angle'):
            number(col, key)
        if col['shape'] == 'Retangular':
            number(col, 'width', 0, True); number(col, 'depth', 0, True)
        elif col['shape'] == 'Circular':
            number(col, 'diameter', 0, True)
        else:
            validate_polygon(col.get('vertices'))
        if col['shape'] == 'Circular':
            fits = abs(col['x'])+col['diameter']/2 <= f['B']/2+1e-10 and abs(col['y'])+col['diameter']/2 <= f['L']/2+1e-10
        else:
            fits = all(abs(x) <= f['B']/2+1e-10 and abs(y) <= f['L']/2+1e-10 for x, y in outline(col))
        if not fits:
            raise ValueError(f"Pilar {col['id']}: contorno ultrapassa a sapata.")
    if len(set(ids)) != len(ids):
        raise ValueError('IDs de pilares devem ser únicos.')
    if f['shape'] == 'Trapezoidal':
        pts = [q for col in columns for q in outline(col)]
        g = f['folga']
        if (min(x for x, _ in pts)-g < -f['B']/2-1e-10 or max(x for x, _ in pts)+g > f['B']/2+1e-10 or
                min(y for _, y in pts)-g < -f['L']/2-1e-10 or max(y for _, y in pts)+g > f['L']/2+1e-10):
            raise ValueError('Sapata trapezoidal: a plataforma (pilares + folga) ultrapassa a base.')
    for i, a in enumerate(columns):
        for b in columns[i+1:]:
            if columns_overlap(a, b):
                raise ValueError(f"Pilares {a['id']} e {b['id']} sobrepostos ou em contato; use um contorno único.")
    cases = []
    for case in project['cases']:
        cases.append(text(case, 'id'))
        text(case, 'source')
        if case.get('nature') not in NATURES:
            raise ValueError('Natureza da combinação inválida.')
        number(case, 'self_weight_factor', 0)
        if 'finalidade' in case:   # opcional; ausente = 'geral' (combinacoes.FINALIDADES)
            from .combinacoes import FINALIDADES
            if case['finalidade'] not in FINALIDADES:
                raise ValueError(f"Finalidade da combinação inválida (use {', '.join(FINALIDADES)}).")
        if 'wind_principal' in case and type(case['wind_principal']) is not bool:   # 0.7.24; ausente = False
            raise ValueError('wind_principal da combinação: true ou false (vento como ação variável principal).')
    if len(set(cases)) != len(cases):
        raise ValueError('IDs de combinações devem ser únicos.')
    pairs = []
    for action in project['actions']:
        if action.get('column') not in ids or action.get('case') not in cases:
            raise ValueError('Esforço referencia pilar ou combinação inexistente.')
        pairs.append((action['case'], action['column']))
        for key in ('N', 'Hx', 'Hy', 'Mx', 'My', 'Mz', 'z'):
            number(action, key)
    if len(set(pairs)) != len(pairs):
        raise ValueError('Informe uma única linha simultânea por combinação/pilar.')
    if set(pairs) != {(c, i) for c in cases for i in ids}:
        raise ValueError('Falta uma linha de esforços para cada combinação/pilar; zeros devem ser explícitos.')
    soil = project['soil']
    number(soil, 'limit', 0)
    text(soil, 'source', False)
    for key, nome in (('auto', 'tensão admissível'), ('bearing_auto', 'parâmetros do solo de apoio'),
                      ('settlement_auto', 'perfil de recalques')):
        if not isinstance(soil.get(key, False), bool):
            raise ValueError(f'soil.{key}: verdadeiro ou falso ({nome} pela sondagem).')
    if 'wind_factor' in soil:   # 0.7.24; ausente = 1,15 (NBR 6122:2022, 6.3.2)
        v = soil['wind_factor']
        if type(v) not in (int, float) or not math.isfinite(v) or not 1 <= v <= 1.30:
            raise ValueError('soil.wind_factor: entre 1,00 e 1,30 (NBR 6122:2022, 6.3.2).')
    if soil.get('nature') not in NATURES or soil.get('mode') not in ('Admissível', 'Resistência de cálculo'):
        raise ValueError('Tipo de resistência do solo inválido.')
    expected = 'Característica' if soil['mode'] == 'Admissível' else 'De cálculo'
    if soil['nature'] != expected:
        raise ValueError('Tensão admissível exige natureza característica; resistência de cálculo exige natureza de cálculo.')
    validate_materials(project.get('materials', 'ausente'))
    validate_settlement(project.get('settlement', 'ausente'), f.get('depth'))
    validate_bearing(project.get('bearing', 'ausente'))
    validate_plate(project.get('plate'))
    validate_boring(project.get('boring', 'ausente'))
    validate_batch(project.get('batch', 'ausente'))
    validate_lever(project.get('lever', 'ausente'))
    return project


def validate_boring(b):
    """Sondagem SPT lida ou digitada (sapcalc.sondagem); None se não há."""
    if b is None:
        return
    if not isinstance(b, dict):
        raise ValueError('boring: objeto ou null.')
    from .sondagem import validar_sondagem
    validar_sondagem(b)


def validate_batch(b):
    """Verificação em lote com os esforços do TQS (sapcalc.lote); None se não há."""
    if b is None:
        return
    if not isinstance(b, dict):
        raise ValueError('batch: objeto ou null.')
    from .lote import validate_batch as validar
    validar(b)


def validate_lever(lv):
    """Sapata de divisa com viga alavanca (sapcalc.alavanca); None se não há."""
    if lv is None:
        return
    if not isinstance(lv, dict):
        raise ValueError('lever: objeto ou null.')
    from .alavanca import validate_lever as validar
    validar(lv)


def validate_materials(m):
    if m is None:
        return
    if not isinstance(m, dict):
        raise ValueError('materials: objeto ou null.')
    number(m, 'fck', 0, True); number(m, 'fyk', 0, True)
    number(m, 'gamma_c', 1, False); number(m, 'gamma_s', 1, False)
    number(m, 'bar_diameter', 0, True); number(m, 'alpha_e', 0, True)
    if not 20 <= m['fck'] <= 90:
        raise ValueError('fck: domínio da NBR 6118 é C20 a C90.')
    if m['bar_diameter'] > 40:
        raise ValueError('bar_diameter: informe o Ø em mm (até 40).')
    if m.get('column_bar_diameter', 'ausente') is not None:
        number(m, 'column_bar_diameter', 0, True)
        if m['column_bar_diameter'] > 40:
            raise ValueError('column_bar_diameter: informe o Ø em mm (até 40).')
    arr = m.get('arranjos')
    if arr is not None:
        if not isinstance(arr, dict):
            raise ValueError('materials.arranjos: objeto {malha: Ø em mm} ou null.')
        for k, v in arr.items():
            if k not in ('inferior_x', 'inferior_y', 'superior_x', 'superior_y'):
                raise ValueError(f'materials.arranjos: malha desconhecida «{k}».')
            if v is not None and (isinstance(v, bool) or v not in BITOLAS):
                raise ValueError(f'materials.arranjos.{k}: Ø comercial em mm ({", ".join(f"{b:g}" for b in BITOLAS)}).')
    if not isinstance(m.get('ancoragem_reduz_phi', False), bool):     # Estructo (28/11/2026): ver analysis.analyze
        raise ValueError('materials.ancoragem_reduz_phi: verdadeiro ou falso.')
    if m.get('outer_layer', 'x') not in ('x', 'y'):        # Estructo, D-423: barras da camada externa
        raise ValueError("materials.outer_layer: 'x' ou 'y'.")
    if not isinstance(m.get('transverse_reinforcement', False), bool):
        raise ValueError('transverse_reinforcement: verdadeiro ou falso.')
    if m.get('transverse_reinforcement'):
        number(m, 'stirrup_diameter', 0, True)
        if not 5 <= m['stirrup_diameter'] <= 25:
            raise ValueError('stirrup_diameter: Ø do estribo em mm, de 5 a 25.')


def validate_bearing(b):
    if b is None:
        return
    if not isinstance(b, dict):
        raise ValueError('bearing: objeto ou null.')
    number(b, 'c', 0); number(b, 'phi', 0); number(b, 'gamma', 0, True)
    if b['phi'] >= 50:
        raise ValueError('bearing.phi: ângulo de atrito em graus, menor que 50°.')
    if b['phi'] == 0 and b['c'] <= 0:
        raise ValueError('bearing: solo sem resistência (c = 0 e φ = 0).')
    for key in ('gamma_sat', 'water_depth'):
        if b.get(key, 'ausente') is not None:
            number(b, key, 0, key == 'gamma_sat')
    if b.get('adhesion_factor') is not None:      # 0.7.21; ausente = 2/3
        number(b, 'adhesion_factor', 0)
        if b['adhesion_factor'] > 1:
            raise ValueError('bearing.adhesion_factor: fator de adesão entre 0 e 1.')
    if type(b.get('depth_factors')) is not bool:
        raise ValueError('bearing.depth_factors: declare se os fatores de profundidade entram (true/false).')
    text(b, 'source')


def validate_settlement(s, depth):
    if s is None:
        return
    if not isinstance(s, dict):
        raise ValueError('settlement: objeto ou null.')
    if depth is None:
        raise ValueError('O perfil de recalques exige a cota de apoio Df da sapata.')
    number(s, 'relief_unit_weight', 0); number(s, 'limit', 0, True)
    number(s, 'max_depth_factor', 0, True); number(s, 'distortion_limit', 0, True)
    if s.get('rotation_limit') is not None:     # 0.7.19; projetos antigos usam a distorção admissível
        number(s, 'rotation_limit', 0, True)
    if 'sem_vento' in s and type(s['sem_vento']) is not bool:   # 0.7.20; ausente = False
        raise ValueError('settlement.sem_vento: true ou false.')
    if s.get('relief_zero_reason') is not None:   # 0.7.26; ausente = sem justificativa (γ = 0 usa o γ do solo)
        text(s, 'relief_zero_reason', required=False)
    text(s, 'source')
    layers = s.get('layers')
    if not isinstance(layers, list) or not 1 <= len(layers) <= 50 or not all(isinstance(c, dict) for c in layers):
        raise ValueError('settlement.layers: lista de 1 a 50 camadas.')
    previous = None
    for c in layers:
        number(c, 'top', 0); number(c, 'bottom', 0); number(c, 'E', 0, True); number(c, 'nu', 0)
        text(c, 'description', False)
        if c['bottom'] <= c['top']:
            raise ValueError('Camada: a base deve ficar abaixo do topo (cotas em m a partir da superfície).')
        if not c['nu'] < .5:
            raise ValueError('Camada: coeficiente de Poisson deve ser menor que 0,5.')
        # 1.1.1: adensamento primário opcional (Cc, Cr, e0, σ′vm em kPa) e γ da camada (kN/m³)
        ad = [k for k in ('Cc', 'Cr', 'e0', 'sigma_p') if c.get(k) is not None]
        if ad and len(ad) < 4:
            raise ValueError('Camada: para o adensamento informe Cc, Cr, e0 e σ′vm juntos '
                             f"({c.get('description') or 'camada'}).")
        if ad:
            number(c, 'Cc', 0, True); number(c, 'Cr', 0); number(c, 'e0', 0, True); number(c, 'sigma_p', 0, True)
            if c['Cr'] > c['Cc']:
                raise ValueError('Camada: Cr deve ser menor ou igual a Cc.')
        if c.get('gamma') is not None:
            number(c, 'gamma', 10, True)
        if c.get('Eoed') is not None:            # 1.2.1: módulo edométrico; E deve ser o de Young convertido
            number(c, 'Eoed', 0, True)
            from .settlement import young_de_edometrico
            e_conv = young_de_edometrico(c['Eoed'], c['nu'])
            if abs(c['E'] - e_conv) > 1e-3*max(e_conv, 1e-9) + 1e-6:
                raise ValueError(f"Camada {c.get('description') or ''}: com Eoed = {c['Eoed']:g} MPa e ν = {c['nu']:g}, "
                                 f"E = Eoed·(1 + ν)(1 − 2ν)/(1 − ν) = {e_conv:.3f} MPa (informado {c['E']:g}).")
        if previous is not None and abs(c['top']-previous) > 1e-9:
            raise ValueError('Camadas devem ser contíguas e em ordem de profundidade.')
        previous = c['bottom']
    if layers[0]['top'] > depth + 1e-9 or layers[-1]['bottom'] <= depth:
        raise ValueError('O perfil deve cobrir a cota de apoio da sapata e continuar abaixo dela.')


def validate_plate(pl):
    if not isinstance(pl, dict):
        raise ValueError('plate: objeto obrigatório (opções do modelo de placa).')
    if pl.get('kv_mode') not in KV_MODES:
        raise ValueError('plate.kv_mode inválido.')
    number(pl, 'kv', 0); text(pl, 'kv_source', False); number(pl, 'stiffness_factor', 0, True)
    if type(pl.get('elements')) is not int or not 8 <= pl['elements'] <= 80:
        raise ValueError('plate.elements: inteiro de 8 a 80 (elementos no lado maior).')
    if pl['stiffness_factor'] > 1:
        raise ValueError('plate.stiffness_factor: fator de redução de rigidez, até 1.')
    lo, hi = pl.get('kv_min_factor'), pl.get('kv_max_factor')
    if (lo is None) != (hi is None):
        raise ValueError('plate: informe os dois fatores da envoltória de molas (mínimo e máximo) ou nenhum.')
    if lo is not None:
        number(pl, 'kv_min_factor', 0, True); number(pl, 'kv_max_factor', 0, True)
        if not (lo <= 1 <= hi <= 10) or hi - lo < 1e-9:
            raise ValueError('plate: envoltória de molas com 0 < fator mínimo ≤ 1 ≤ fator máximo ≤ 10 (e diferentes).')


def dumps(project):
    validate(project)
    return json.dumps(project, ensure_ascii=False, indent=2, allow_nan=False)


def loads(data):
    if len(data) > 5_000_000:
        raise ValueError('Arquivo excede 5 MB.')
    try:
        result = json.loads(data)
        return validate(migrate(result))
    except (TypeError, KeyError, OverflowError, RecursionError, UnicodeError) as exc:
        raise ValueError('Arquivo de projeto inválido.') from exc


def fingerprint(project):
    validate(project)
    return hashlib.sha256(json.dumps(project, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def clone(project):
    return copy.deepcopy(project)
