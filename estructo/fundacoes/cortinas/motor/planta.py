"""Edição do alinhamento em planta (item 2.1) — funções puras, sem Streamlit.

Cada função recebe um projeto, NÃO o altera, e devolve uma cópia validada por
`murocalc.project.validate` (ValueError com mensagem em português se o resultado for inválido,
ex. segmento de comprimento nulo). O editor gráfico da página Planta (interface/editor_planta.py)
só chama `aplicar_edicao`.

Regras de edição (trecho i liga o vértice i ao i+1; na fechada o último liga V(n-1) a V0):
- adicionar: o vértice novo entra no FIM da lista. Aberta: cria o trecho V(n-1) → V(n). Fechada:
  o vértice entra entre V(n-1) e V0; o trecho de fechamento passa a ligar V(n-1) ao vértice novo
  e um trecho novo fecha V(n) → V0. O trecho novo é cópia profunda do ÚLTIMO trecho (seção,
  solo, materiais, ...), com nome único (`nome_novo`);
- mover: muda só as coordenadas; os trechos não mudam;
- excluir Vi: os dois trechos que chegam a Vi viram um só e fica o ANTERIOR (o que chega a Vi),
  com as suas propriedades; some o trecho que sai de Vi. Nas pontas da aberta some o único
  trecho ligado ao vértice (V0 → T1; V(n-1) → o último). Na fechada, o anterior de V0 é o
  trecho de fechamento;
- fechar: cria o trecho de fechamento V(n-1) → V0, cópia do último; abrir: remove-o.
  As duas são idempotentes;
- inverter (item 2.4): troca o lado do aterro do trecho i (fill_side left <-> right, à esquerda
  ou à direita de quem anda de Vi para Vi+1). A seção NÃO muda: ela é definida em relação ao
  aterro (x aponta para o aterro), então numa L-INT o talão passa, em planta, para o outro lado
  do alinhamento junto com o aterro; numa L-EXT a base vai para o lado oposto ao novo aterro.
  Geometria, empuxo e verificações do trecho ficam iguais (docs/DUVIDAS.md D-20);
- mínimo de 2 vértices na aberta e 3 na fechada (exclusão ou fechamento abaixo disso é
  rejeitado com mensagem).

Ângulo no vértice (`angulos_vertices`): ângulo entre os dois segmentos que chegam ao vértice,
pelo produto escalar θ = acos(u·v / (|u|·|v|)), u e v saindo do vértice (geometria analítica).
Na polilinha fechada é o ângulo INTERNO do polígono: se o vértice é côncavo (o giro tem sinal
contrário ao da área orientada — fórmula do laço), interno = 360° − θ. Pontas da aberta: None.

Ângulo editável (item 8.34b, decisão do engenheiro em 2026-10-28, D-149 — `alterar_angulo`): o
valor digitado é o MESMO ângulo do rótulo (`angulos_vertices`: aberta, 0° < θ ≤ 180° entre os dois
trechos; fechada, interno do polígono, 0° < θ < 360°). O vértice Vk e o trecho que CHEGA a ele
(u = V(k−1) − Vk) ficam fixos; o trecho que SAI de Vk gira em torno de Vk até o ângulo novo, com o
mesmo comprimento, e os vértices a jusante giram junto, pelo mesmo ângulo Δ (movimento rígido: os
comprimentos e os ângulos entre eles não mudam). Direção nova do trecho seguinte:
w = R(s·θ)·û, R(φ)(x, y) = (x cos φ − y sen φ, x sen φ + y cos φ) (rotação no plano), com
- aberta: s = sinal de u × w (o trecho seguinte continua do lado em que está); trecho reto (u × w
  = 0) vira à esquerda de quem percorre (s = −1, anti-horário);
- fechada: s = −1 no contorno anti-horário (área orientada > 0) e +1 no horário — o interno fica
  dentro do polígono, como em `angulos_vertices`.
Vértices que giram (V0 é sempre a origem da numeração): aberta, V(k+1)…V(n−1); fechada com
1 ≤ k ≤ n−2, V(k+1)…V(n−1) e o fechamento V(n−1) → V0 absorve a mudança (comprimento e os dois
ângulos dele mudam); fechada com k = 0, V1…V(n−2) (V(n−1) define o trecho que chega; o trecho
V(n−2) → V(n−1) absorve); fechada com k = n−1, só V0 (o trecho seguinte é o fechamento; T1 absorve).
Digitar o valor mostrado no rótulo (uma casa) não muda nada; com mais casas, aplica exato.
Recusas (ValueError, a entrada não muda): ponta da aberta, valor fora da faixa, cruzamento
(`project.validate`) e inversão do sentido do polígono (o ângulo resultante não seria o digitado).
Canto menor que o "Ângulo agudo mínimo" é só AVISO, como no arrasto e nas tabelas (D-21; decisão do
engenheiro em 2026-10-28 04:39Z, D-149).

Comprimento editável (item 8.34b, D-149 — `alterar_comprimento`): o trecho i (Vi → Vi+1) passa a ter
o comprimento digitado L. Vi fica; Vi+1 anda sobre a direção atual do trecho, d = (L − L0)·û
(û = (Vi+1 − Vi)/L0), e os vértices a jusante TRANSLADAM pelo mesmo vetor d (movimento rígido: os
ângulos e os outros comprimentos não mudam). Vértices que andam: aberta, Vi+1…V(n−1); fechada com
i ≤ n−2, Vi+1…V(n−1) e o fechamento V(n−1) → V0 absorve (comprimento e ângulos dele mudam);
fechada com i = n−1 (o próprio fechamento), só V0 anda e T1 absorve (V0 → V1) — mesma regra do
ângulo em V(n−1). Digitar o valor mostrado no rótulo (duas casas) não muda nada; com mais casas,
aplica exato. Recusas: comprimento ≤ 0 ou não numérico, comprimento nulo/cruzamento
(`project.validate`).
"""
import copy
import math

from estructo.fundacoes.cortinas.motor import project as P

ACOES = ('adicionar', 'mover', 'excluir', 'fechar', 'abrir', 'inverter', 'angulo', 'comprimento')


# ----------------------------------------------------------------------------- consultas
def comprimento_total(project):
    """Soma dos comprimentos dos trechos (m)."""
    return sum(P.comprimento_trecho(project, i) for i in range(len(project['segments'])))


def _area_orientada(v):
    """Fórmula do laço (shoelace): > 0 se o contorno é anti-horário."""
    n = len(v)
    return sum(v[k]['x'] * v[(k + 1) % n]['y'] - v[(k + 1) % n]['x'] * v[k]['y'] for k in range(n)) / 2


def angulos_vertices(project):
    """Ângulo (graus) em cada vértice; None nas pontas da polilinha aberta (ver docstring)."""
    al = project['alignment']
    v, fechada = al['vertices'], al['closed']
    n = len(v)
    area = _area_orientada(v) if fechada else 0.
    saida = []
    for k in range(n):
        if not fechada and k in (0, n - 1):
            saida.append(None)
            continue
        a, b, c = v[(k - 1) % n], v[k], v[(k + 1) % n]
        ux, uy = a['x'] - b['x'], a['y'] - b['y']
        wx, wy = c['x'] - b['x'], c['y'] - b['y']
        nu, nw = math.hypot(ux, uy), math.hypot(wx, wy)
        if nu == 0 or nw == 0:
            saida.append(None)
            continue
        cos = max(-1., min(1., (ux * wx + uy * wy) / (nu * nw)))
        theta = math.degrees(math.acos(cos))
        if fechada:
            giro = (b['x'] - a['x']) * (c['y'] - b['y']) - (b['y'] - a['y']) * (c['x'] - b['x'])
            if giro * area < 0:                     # côncavo
                theta = 360. - theta
        saida.append(theta)
    return saida


def _fmt(v, casas=2):
    return f'{v:.{casas}f}'.replace('.', ',')


def _fmt_graus(v):
    """30 -> '30'; 22.5 -> '22,5' (uma casa, sem ',0')."""
    t = _fmt(v, 1)
    return t[:-2] if t.endswith(',0') else t


def limites_agudos(project):
    """Limite do aviso de canto agudo (graus) em cada vértice; None nas pontas da aberta.

    O critério `acute_angle_min` é de cada trecho (murocalc.project.new_criteria; editável em
    Critérios — decisão do engenheiro em 2026-10-22, D-21) e o canto é de DOIS trechos: o que
    chega ao vértice (i − 1) e o que sai dele (i); na fechada, V0 fica entre o último e o
    primeiro. Regra adotada: vale o MAIOR dos dois limites — o mais conservador (avisa mais),
    para o aviso não sumir só porque um dos vizinhos tem limite menor."""
    al, segs = project['alignment'], project['segments']
    n, fechada = len(al['vertices']), al['closed']
    m = len(segs)
    saida = []
    for k in range(n):
        if not fechada and k in (0, n - 1):
            saida.append(None)
            continue
        viz = (segs[(k - 1) % m], segs[k % m])
        saida.append(max(float(s['criteria']['acute_angle_min']) for s in viz))
    return saida


def avisos_planta(project):
    """Avisos da planta (item 2.5; não impedem nada — docs/DUVIDAS.md D-21), na ordem:
    1. ângulo agudo: vértice cujo canto (validacao_planta.angulo_canto, 0° a 180°) é menor que
       o limite do vértice (`limites_agudos`: o maior `acute_angle_min` dos dois trechos que
       chegam a ele; padrão 30°, editável em Critérios — D-21) — a emenda dos sólidos em
       meia-esquadria fica longa e frágil;
    2. trecho curto: comprimento do segmento menor que a largura B da base do próprio trecho —
       as emendas dos cantos nas duas pontas podem se sobrepor.
    Cada aviso: {'tipo': 'angulo'|'curto', 'vertice' ou 'trecho', 'angulo'/'comprimento', 'texto'}.
    Os ERROS (cruzamento, comprimento nulo) são de project.validate, não daqui."""
    from estructo.fundacoes.cortinas.motor.validacao_planta import angulo_agudo, angulo_canto
    saida = []
    for k, (a, lim) in enumerate(zip(angulos_vertices(project), limites_agudos(project))):
        if angulo_agudo(a, lim):
            c = angulo_canto(a)
            saida.append(dict(
                tipo='angulo', vertice=k, angulo=c, limite=lim,
                texto=f'V{k}: canto de {_fmt(c, 1)}° (menor que {_fmt_graus(lim)}°) — a emenda '
                      f'em meia-esquadria fica longa e frágil; confira o detalhe do canto.'))
    for i, s in enumerate(project['segments']):
        L, B = P.comprimento_trecho(project, i), s['section']['B']
        if L < B - P.TOL:
            saida.append(dict(
                tipo='curto', trecho=i, comprimento=L,
                texto=f'{s["name"]}: comprimento {_fmt(L)} m menor que a largura da base '
                      f'B = {_fmt(B)} m — as emendas dos cantos podem se sobrepor.'))
    return saida


def nome_novo(segments):
    """Primeiro 'Tk' livre com k a partir do número de trechos + 1 (nunca repete um nome)."""
    usados = {s['name'] for s in segments}
    k = len(segments) + 1
    while f'T{k}' in usados:
        k += 1
    return f'T{k}'


# ----------------------------------------------------------------------------- edições
def _copia_do_ultimo(segments):
    novo = copy.deepcopy(segments[-1])
    novo['name'] = nome_novo(segments)
    return novo


def _indice(project, i):
    n = len(project['alignment']['vertices'])
    if isinstance(i, bool) or not isinstance(i, int) or not 0 <= i < n:
        raise ValueError(f'Vértice V{i} inexistente (há {n} vértices, V0 a V{n - 1}).')
    return i


def _coord(v, nome):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f'Coordenada {nome} inválida.')
    return float(v)


def _adicionar(q, x, y):
    """Acrescenta o vértice no fim de q (no lugar, sem validar)."""
    al, segs = q['alignment'], q['segments']
    if len(al['vertices']) >= 500:
        raise ValueError('Alinhamento: no máximo 500 vértices.')
    novo = _copia_do_ultimo(segs)
    al['vertices'].append(dict(x=_coord(x, 'x'), y=_coord(y, 'y')))
    segs.append(novo)           # aberta: V(n-1) → Vn; fechada: o novo passa a ser o fechamento


def _excluir(q, i):
    """Exclui o vértice i de q (no lugar, sem validar), com a regra do trecho que some."""
    al, segs = q['alignment'], q['segments']
    i = _indice(q, i)
    n = len(al['vertices'])
    if al['closed'] and n <= 3:
        raise ValueError('A polilinha fechada precisa de ao menos 3 vértices; abra-a para excluir mais.')
    if not al['closed'] and n <= 2:
        raise ValueError('O alinhamento precisa de ao menos 2 vértices.')
    # some o trecho que SAI de Vi (o anterior, que chega a Vi, fica); na ponta final da aberta
    # não há trecho saindo: some o último
    j = i if (al['closed'] or i < n - 1) else n - 2
    del al['vertices'][i]
    del segs[j]


def adicionar_vertice(project, x, y):
    q = P.clone(project)
    _adicionar(q, x, y)
    return P.validate(q)


def mover_vertice(project, i, x, y):
    q = P.clone(project)
    q['alignment']['vertices'][_indice(q, i)] = dict(x=_coord(x, 'x'), y=_coord(y, 'y'))
    return P.validate(q)


def excluir_vertice(project, i):
    q = P.clone(project)
    _excluir(q, i)
    return P.validate(q)


def fechar(project):
    if project['alignment']['closed']:
        return P.validate(project)
    q = P.clone(project)
    if len(q['alignment']['vertices']) < 3:
        raise ValueError('Para fechar a polilinha são necessários ao menos 3 vértices.')
    q['segments'].append(_copia_do_ultimo(q['segments']))
    q['alignment']['closed'] = True
    return P.validate(q)


def abrir(project):
    if not project['alignment']['closed']:
        return P.validate(project)
    q = P.clone(project)
    q['segments'].pop()
    q['alignment']['closed'] = False
    return P.validate(q)


def aplicar_edicao(project, evento):
    """Aplica um evento do editor {'acao', 'i'?, 'x'?, 'y'?}; ValueError se malformado ou se o
    resultado for inválido."""
    if not isinstance(evento, dict) or evento.get('acao') not in ACOES:
        raise ValueError('Edição da planta não reconhecida.')
    acao = evento['acao']
    if acao == 'adicionar':
        return adicionar_vertice(project, evento.get('x'), evento.get('y'))
    if acao == 'mover':
        return mover_vertice(project, evento.get('i'), evento.get('x'), evento.get('y'))
    if acao == 'excluir':
        return excluir_vertice(project, evento.get('i'))
    if acao == 'inverter':
        return inverter_aterro(project, evento.get('i'))
    if acao == 'angulo':
        return alterar_angulo(project, evento.get('i'), evento.get('angulo'))
    if acao == 'comprimento':
        return alterar_comprimento(project, evento.get('i'), evento.get('comprimento'))
    return fechar(project) if acao == 'fechar' else abrir(project)


def _girar(x, y, phi):
    """Rotação no plano: R(φ)(x, y) = (x cos φ − y sen φ, x sen φ + y cos φ) (φ em radianos)."""
    c, s = math.cos(phi), math.sin(phi)
    return x * c - y * s, x * s + y * c


def alterar_angulo(project, k, angulo):
    """Muda o ângulo do vértice k para `angulo` (graus) girando o trecho seguinte e os vértices a
    jusante em torno de Vk (regras e convenção no cabeçalho do módulo; item 8.34b, D-149). Devolve
    cópia validada; ValueError com a mensagem se a edição for recusada. A entrada não muda."""
    k = _indice(project, k)
    al = project['alignment']
    v, fechada = al['vertices'], al['closed']
    n = len(v)
    if not fechada and k in (0, n - 1):
        raise ValueError(f'V{k} é ponta da polilinha aberta: não tem ângulo para editar.')
    if isinstance(angulo, bool) or not isinstance(angulo, (int, float)) or not math.isfinite(angulo):
        raise ValueError(f'V{k}: informe o ângulo em graus (número).')
    novo = float(angulo)
    if not ((0. < novo < 360.) if fechada else (0. < novo <= 180.)):
        faixa = ('entre 0° e 360° (exclusive; interno do polígono)' if fechada
                 else 'entre 0° (exclusive) e 180°')
        raise ValueError(f'V{k}: o ângulo deve ficar {faixa}.')
    atual = angulos_vertices(project)[k]
    if atual is None:
        raise ValueError(f'V{k}: ângulo indefinido (trechos de comprimento nulo).')
    # o rótulo mostra uma casa: digitar o próprio valor mostrado não muda nada
    if round(novo, 1) == novo and round(atual, 1) == novo:
        return P.validate(project)
    # canto abaixo do "Ângulo agudo mínimo": só aviso (avisos_planta), como no arrasto (D-21, D-149)
    a, b, c = v[(k - 1) % n], v[k], v[(k + 1) % n]
    ux, uy = a['x'] - b['x'], a['y'] - b['y']
    wx, wy = c['x'] - b['x'], c['y'] - b['y']
    nu = math.hypot(ux, uy)
    if fechada:
        sinal = -1. if _area_orientada(v) > 0 else 1.
    else:
        sinal = 1. if ux * wy - uy * wx > 0 else -1.     # reto: vira à esquerda (anti-horário)
    dx, dy = _girar(ux / nu, uy / nu, sinal * math.radians(novo))
    delta = math.atan2(dy, dx) - math.atan2(wy, wx)
    if fechada and k == n - 1:
        giram = [0]
    elif fechada and k == 0:
        giram = list(range(1, n - 1))
    else:
        giram = list(range(k + 1, n))
    q = P.clone(project)
    for j in giram:
        gx, gy = _girar(v[j]['x'] - b['x'], v[j]['y'] - b['y'], delta)
        q['alignment']['vertices'][j] = dict(x=b['x'] + gx, y=b['y'] + gy)
    q = P.validate(q)
    obtido = angulos_vertices(q)[k]
    if obtido is None or abs(obtido - novo) > 1e-6:
        raise ValueError(f'V{k}: com {_fmt(novo, 1)}° o polígono inverteria o sentido (o ângulo '
                         'interno passaria para o outro lado); a geometria não mudou.')
    return q


def alterar_comprimento(project, i, comprimento):
    """Muda o comprimento do trecho i para `comprimento` (m): Vi fica, Vi+1 anda sobre a direção do
    trecho e os vértices a jusante transladam pelo mesmo vetor (regras no cabeçalho do módulo; item
    8.34b, D-149). Devolve cópia validada; ValueError se recusada. A entrada não muda."""
    i = validar_trecho(project, i)
    nome = project['segments'][i]['name']
    if isinstance(comprimento, bool) or not isinstance(comprimento, (int, float)) or not math.isfinite(comprimento):
        raise ValueError(f'{nome}: informe o comprimento em metros (número).')
    novo = float(comprimento)
    if novo <= 0:
        raise ValueError(f'{nome}: o comprimento deve ser maior que zero.')
    al = project['alignment']
    v, fechada = al['vertices'], al['closed']
    n = len(v)
    a, b = v[i], v[(i + 1) % n]
    atual = math.hypot(b['x'] - a['x'], b['y'] - a['y'])
    # o rótulo mostra duas casas: digitar o próprio valor mostrado não muda nada
    if round(novo, 2) == novo and round(atual, 2) == novo:
        return P.validate(project)
    ux, uy = (b['x'] - a['x']) / atual, (b['y'] - a['y']) / atual
    dx, dy = (novo - atual) * ux, (novo - atual) * uy
    andam = [0] if (fechada and i == n - 1) else list(range(i + 1, n))
    q = P.clone(project)
    for j in andam:
        q['alignment']['vertices'][j] = dict(x=v[j]['x'] + dx, y=v[j]['y'] + dy)
    return P.validate(q)


# ----------------------------------------------------------------------------- rascunho (item 8.34b)
CAMPOS_TABELA_TRECHOS = ('name', 'base_level', 'wall_height', 'typology', 'fill_side')


def linhas_trechos(project):
    """Linhas da tabela de trechos com os valores do projeto (entrada de aplicar_tabela_trechos)."""
    return [dict(name=s['name'], base_level=s['base_level'], wall_height=s['section']['wall_height'],
                 typology=s['typology'], fill_side=s['fill_side']) for s in project['segments']]


def _trecho_que_some(n, fechada, i):
    """Índice do trecho que some ao excluir o vértice i (a regra de `_excluir`)."""
    return i if (fechada or i < n - 1) else n - 2


def _origem_depois(q, ev, origem):
    """Atualiza `origem` (por trecho do rascunho: índice do trecho no projeto de partida, ou None se
    o trecho é novo) para a edição `ev`, aplicada a `q` (o projeto ANTES da edição). Mesmas regras
    de trechos de `_adicionar`, `_excluir`, `fechar`, `abrir` e `aplicar_tabela_vertices`."""
    acao = ev.get('acao')
    n, fechada = len(q['alignment']['vertices']), q['alignment']['closed']
    if acao == 'adicionar':
        origem.append(None)
    elif acao == 'excluir':
        del origem[_trecho_que_some(n, fechada, ev['i'])]
    elif acao == 'fechar' and not fechada:
        origem.append(None)
    elif acao == 'abrir' and fechada:
        origem.pop()
    elif acao == 'tabela_vertices':
        linhas = list(ev.get('linhas') or ())
        ficam = {int(l['vertice'][1:]) for l in linhas if l.get('vertice') is not None}
        for i in sorted(set(range(n)) - ficam, reverse=True):
            del origem[_trecho_que_some(n, fechada, i)]
            n -= 1
        origem.extend(None for l in linhas if l.get('vertice') is None)


def _por_caminho(d, caminho, valor):
    for k in caminho[:-1]:
        d = d[k]
    d[caminho[-1]] = copy.deepcopy(valor)


def diferencas(a, b, caminho=()):
    """Folhas que mudaram de `a` para `b` (dicionários; listas e valores são folhas):
    [(caminho, valor em b)]. Chave que sumiu em b não conta (validate completa os padrões)."""
    out = []
    for k, vb in b.items():
        va = a.get(k, object()) if isinstance(a, dict) else object()
        if isinstance(va, dict) and isinstance(vb, dict):
            out += diferencas(va, vb, caminho + (k,))
        elif va != vb:
            out.append((caminho + (k,), vb))
    return out


def aplicar_eventos(project, eventos, mensagens=None, origem=None, perdidos=None):
    """Reaplica, em ordem, a fila de edições do rascunho da Planta (item 8.34b, D-149) sobre
    `project` e devolve o projeto resultante, validado a cada passo (ValueError na primeira edição
    recusada). Eventos: os do desenho (`aplicar_edicao`, ACOES); os das tabelas —
    {'acao': 'tabela_vertices', 'linhas'} (aplicar_tabela_vertices) e {'acao': 'tabela_trechos',
    'mudancas': [{campo: valor} por trecho]} (só os campos mudados); e {'acao': 'externo', 'trecho':
    k, 'nome', 'valores': [[caminho, valor], ...]} — mudança feita em OUTRA página no trecho k do
    projeto de partida, guardada na fila na ordem em que aconteceu: a edição mais recente vence,
    seja da Planta ou da outra página. Trecho excluído no rascunho: a mudança externa nele se perde
    e a mensagem vai para `perdidos`, se informada.
    `origem` (lista, se informada) recebe, por trecho do resultado, o índice do trecho no projeto de
    partida (None = trecho novo do rascunho) — o trecho é seguido pela POSIÇÃO, não pelo nome.
    As mensagens da troca de tipologia da ÚLTIMA edição vão para `mensagens`. A entrada não muda."""
    q = P.validate(project)
    ids = list(range(len(q['segments'])))
    for n_ev, ev in enumerate(eventos):
        if not isinstance(ev, dict):
            raise ValueError('Edição da planta não reconhecida.')
        acao = ev.get('acao')
        msgs = mensagens if n_ev == len(eventos) - 1 else None
        antes = q
        if acao == 'tabela_vertices':
            q = aplicar_tabela_vertices(q, list(ev.get('linhas') or ()))
        elif acao == 'tabela_trechos':
            mud = list(ev.get('mudancas') or ())
            linhas = linhas_trechos(q)
            if len(mud) != len(linhas):
                raise ValueError(f'A tabela de trechos deve ter uma linha por segmento ({len(linhas)} trechos).')
            for linha, m in zip(linhas, mud):
                linha.update({c: m[c] for c in CAMPOS_TABELA_TRECHOS if c in (m or {})})
            q = aplicar_tabela_trechos(q, linhas, mensagens=msgs)
        elif acao == 'externo':
            k = ev.get('trecho')
            if k not in ids:
                if perdidos is not None:
                    perdidos.append(f'{ev.get("nome", f"T{k}")} foi excluído no rascunho: as mudanças '
                                    'feitas nele em outra página depois disso se perdem ao aplicar.')
                continue
            q = P.clone(q)
            for caminho, valor in ev.get('valores') or ():
                _por_caminho(q['segments'][ids.index(k)], tuple(caminho), valor)
            q = P.validate(q)
            continue
        else:
            q = aplicar_edicao(q, dict(ev))
        _origem_depois(antes, ev, ids)
    if origem is not None:
        origem[:] = ids
    return q


def inverter_aterro(project, i):
    """Troca o lado do aterro do trecho i (left <-> right) e valida; a seção não muda (ver o
    cabeçalho do módulo e D-20). ValueError se o trecho não existe. A entrada não muda."""
    q = P.clone(project)
    i = validar_trecho(q, i)
    s = q['segments'][i]
    s['fill_side'] = 'right' if s.get('fill_side') == 'left' else 'left'
    return P.validate(q)


# ----------------------------------------------------------------------------- tabelas (item 2.2)
def _finito(v):
    return not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(v)


def aplicar_tabela_vertices(project, linhas):
    """Aplica a tabela de vértices editada: linhas = [{'vertice': 'Vk' ou None, 'x', 'y'}, ...] na
    ordem da tabela. 'Vk' = vértice k do projeto atual (a coluna não é editável); None = linha
    nova, acrescentada no fim. As MESMAS regras do editor gráfico:
    1. vértices ausentes da tabela são excluídos (regra de `excluir_vertice`), do maior índice
       para o menor, para os índices continuarem válidos;
    2. os restantes recebem x e y da tabela (mover não muda trechos);
    3. as linhas novas são acrescentadas no fim, na ordem (regra de `adicionar_vertice`).
    Valida uma vez no fim (passos intermediários podem não ser válidos sozinhos). Devolve cópia
    validada; ValueError com a mensagem se inválido. A entrada não muda."""
    q = P.clone(project)
    n = len(q['alignment']['vertices'])
    existentes, novos = [], []
    for k, l in enumerate(linhas):
        nome = l.get('vertice')
        x, y = l.get('x'), l.get('y')
        rotulo = nome or f'linha nova {len(novos) + 1}'
        if not (_finito(x) and _finito(y)):
            raise ValueError(f'{rotulo}: informe x e y (números).')
        if nome is None:
            novos.append((float(x), float(y)))
            continue
        if novos:
            raise ValueError('Linhas novas só podem ser acrescentadas no fim da tabela.')
        if not (isinstance(nome, str) and nome.startswith('V') and nome[1:].isdigit() and int(nome[1:]) < n):
            raise ValueError(f'{nome}: vértice inexistente (há {n} vértices, V0 a V{n - 1}).')
        existentes.append((int(nome[1:]), float(x), float(y)))
    indices = [i for i, _, _ in existentes]
    if indices != sorted(set(indices)):
        raise ValueError('A tabela mudou a ordem ou repetiu vértices: a ordem dos vértices é a do alinhamento.')
    if len(indices) + len(novos) < 2:
        raise ValueError('O alinhamento precisa de ao menos 2 vértices.')
    for i in sorted(set(range(n)) - set(indices), reverse=True):
        _excluir(q, i)
    for k, (_, x, y) in enumerate(existentes):
        q['alignment']['vertices'][k] = dict(x=x, y=y)
    for x, y in novos:
        _adicionar(q, x, y)
    return P.validate(q)


LADOS = ('left', 'right')


def aplicar_tabela_trechos(project, linhas, mensagens=None):
    """Aplica a tabela de trechos editada: uma linha por trecho, na ordem, com 'name',
    'base_level', 'wall_height', 'typology' ('L-INT'/'L-EXT'/'CORTINA') e 'fill_side'
    ('left'/'right'). Trocar a tipologia usa a regra do item 1.5 (murocalc.secao.trocar_tipologia,
    D-16; para/de CORTINA a seção do muro fica guardada, D-64/D-109). Mudar
    h_muro faz h_solo, NA, camadas e h frente acompanharem (murocalc.secao.acompanhar_altura,
    proposta de UX); se o trecho ainda ficar inválido, ValueError com a mensagem da validação.
    Trecho que vira CORTINA com o bloco da cortina ainda de fábrica recebe o pré-dimensionamento
    (item 8.20a, D-111); as mensagens da troca vão para a lista `mensagens`, se informada (a tela
    mostra). Devolve cópia validada; a entrada não muda."""
    from estructo.fundacoes.cortinas.motor.secao import trocar_tipologia
    q = P.clone(project)
    segs = q['segments']
    if len(linhas) != len(segs):
        raise ValueError(f'A tabela de trechos deve ter uma linha por segmento ({len(segs)} trechos).')
    for k, (s, l) in enumerate(zip(segs, linhas)):
        rot = f'Trecho {s["name"]}'
        nome = l.get('name')
        if not isinstance(nome, str) or not nome.strip():
            raise ValueError(f'{rot}: name — informe o nome do trecho.')
        for campo, rotulo in (('base_level', 'cota da base'), ('wall_height', 'h muro')):
            if not _finito(l.get(campo)):
                raise ValueError(f'{rot}: informe {rotulo} (número).')
        if l.get('typology') not in P.TYPOLOGIES:
            raise ValueError(f'{rot}: tipologia inválida (use {" ou ".join(P.TYPOLOGIES)}).')
        if l.get('fill_side') not in LADOS:
            raise ValueError(f'{rot}: lado do aterro inválido (esquerda ou direita).')
        if l['typology'] != s['typology']:
            # item 8.22a (D-118): pré-dimensionamento com o comprimento real do trecho
            msgs = trocar_tipologia(s, l['typology'], comprimento=P.comprimento_trecho(q, k))
            if mensagens is not None:
                mensagens.extend(msgs or ())
        s['name'] = nome.strip()
        s['base_level'] = float(l['base_level'])
        if float(l['wall_height']) != s['section']['wall_height']:
            # proposta de UX: h solo/NA/h frente acompanham h muro (murocalc.secao.acompanhar_altura)
            from estructo.fundacoes.cortinas.motor.secao import acompanhar_altura
            acompanhar_altura(s, float(l['wall_height']))
        s['fill_side'] = l['fill_side']
    return P.validate(q)


# ----------------------------------------------------------------------------- seleção e cópia (item 2.3)
def validar_trecho(project, i):
    """Índice do trecho i (0 = T1) se existir; ValueError com a mensagem se não. Usado pela
    seleção de trecho no desenho da planta (clicar no segmento)."""
    n = len(project['segments'])
    if isinstance(i, bool) or not isinstance(i, int) or not 0 <= i < n:
        raise ValueError(f'Trecho {i} inexistente (há {n} trechos).')
    return i


# Grupos do "copiar seção para os trechos…" (docs/DUVIDAS.md D-19, decisão do engenheiro em
# 2026-10-22): grupo -> chaves do trecho. A TIPOLOGIA é um grupo próprio (antes ia com a seção).
GRUPOS_COPIA = {
    'secao': ('section',),
    'tipologia': ('typology',),
    'solo': ('soil',),
    'materiais': ('materials',),
    'armadura': ('reinforcement', 'armadura_auto'),      # item 8.59: o estado de cada posição vai junto
    'fundacao': ('foundation', 'foundation_soil'),   # solo de fundação junto (4.4c, D-33)
    'drenagem': ('drainage',),
    'criterios': ('criteria',),
    'cortina': ('cortina',),       # bloco da cortina de estacas (Fase 8, item 8.1)
}
# próprios de cada trecho, NUNCA copiados: nome, cota da base (nível do terreno de cada trecho)
# e lado do aterro (depende do sentido do segmento na planta; inverter_aterro, item 2.4)
NUNCA_COPIADOS = ('name', 'base_level', 'fill_side')


def _solos_perfil(s):
    return {a: s['cortina'][a] for a in ('solos', 'perfil') if a in (s.get('cortina') or {})}


def _gravar_solos_perfil(s, dados):
    if isinstance(s.get('cortina'), dict):
        for a in ('solos', 'perfil'):
            s['cortina'].pop(a, None)
        s['cortina'].update(dados)


def copiar_secao(project, origem, destinos, grupos=tuple(GRUPOS_COPIA), mensagens=None):
    """Copia (cópia profunda) os grupos `grupos` (chaves de GRUPOS_COPIA) do trecho `origem` para
    os trechos `destinos` (índices, 0 = T1). Nome, cota da base e lado do aterro nunca são
    copiados. Regras da decisão do engenheiro em 2026-10-22 (D-19):
    1. tipologia é grupo próprio. A geometria da seção depende dela (L-EXT exige a + t_base = B;
       L-INT exige talão), então a tipologia FINAL do destino é a da origem se o grupo
       'tipologia' foi marcado, senão a do próprio destino; se a seção que ficou no destino
       (copiada ou a dele) é de outra tipologia, ela passa por murocalc.secao.trocar_tipologia
       (regra do item 1.5, D-16: mantém B e t, ajusta `a`; L-INT sem base fora do fuste ->
       erro). Ex.: seção de um L-INT copiada sem a tipologia para um L-EXT continua L-EXT com
       a = B − t_base; só a tipologia copiada para um trecho = trocar a tipologia dele;
    2. h muro (section.wall_height) vai com a seção SÓ se a cota da base (base_level) da origem e
       a do destino forem iguais (até project.TOL); com cotas diferentes o destino mantém o seu
       h muro (o degrau de fundação muda a altura do muro);
    3. tudo ou nada: valida o projeto resultante e, se algum destino ficar inválido, levanta
       ValueError com a mensagem que nomeia o trecho, sem aplicar nada.
    4. (item 8.21) a troca de tipologia de um destino para CORTINA com o bloco da cortina ainda de
       fábrica aplica o pré-dimensionamento (item 8.20a, D-111): as mensagens dessa troca vão para
       a lista `mensagens`, se informada (a tela mostra), como em `aplicar_tabela_trechos`; com o
       grupo 'cortina' copiado junto, o bloco copiado vale como está (sem pré-dimensionamento, D-113).
    5. (item 8.40e, D-162) destino que termina em muro com camadas de cortina (as dele ou as copiadas): passam a somar h solo.
    A entrada não muda; devolve a cópia validada."""
    from estructo.fundacoes.cortinas.motor.secao import camadas_para_muro, trocar_tipologia
    validar_trecho(project, origem)
    msgs = []
    if isinstance(destinos, (str, bytes)) or not hasattr(destinos, '__iter__'):
        raise ValueError('Destinos da cópia: informe a lista de trechos.')
    destinos = list(destinos)
    if not destinos:
        raise ValueError('Escolha ao menos um trecho de destino.')
    for d in destinos:
        validar_trecho(project, d)
    if origem in destinos:
        raise ValueError('O trecho de origem não pode ser também destino da cópia.')
    grupos = list(grupos) if not isinstance(grupos, str) else [grupos]
    if not grupos:
        raise ValueError('Escolha ao menos um grupo de dados para copiar.')
    for g in grupos:
        if g not in GRUPOS_COPIA:
            raise ValueError(f'Grupo de cópia desconhecido: {g!r} (use {", ".join(GRUPOS_COPIA)}).')
    q = P.clone(project)
    fonte = q['segments'][origem]
    for d in dict.fromkeys(destinos):
        alvo = q['segments'][d]
        tipologia_final = fonte['typology'] if 'tipologia' in grupos else alvo['typology']
        h_muro_alvo = alvo['section']['wall_height']
        era_cortina = alvo['typology'] == 'CORTINA'
        for g in grupos:
            if g == 'tipologia':
                continue                            # tratada abaixo, depois da seção
            for k in GRUPOS_COPIA[g]:
                ficam = _solos_perfil(alvo)
                alvo[k] = copy.deepcopy(fonte[k])
                # item 8.53d: solos e perfil moram na cortina, mas são do grupo do solo
                if k == 'cortina' and 'solo' not in grupos:
                    _gravar_solos_perfil(alvo, ficam)
            if g == 'solo':
                _gravar_solos_perfil(alvo, copy.deepcopy(_solos_perfil(fonte)))
                alvo.pop('sondagem', None)      # item 8.57: a origem dos valores vai junto
                if fonte.get('sondagem'):
                    alvo['sondagem'] = copy.deepcopy(fonte['sondagem'])
        if 'secao' in grupos:
            alvo['typology'] = fonte['typology']    # tipologia para a qual a seção copiada vale
            if abs(fonte['base_level'] - alvo['base_level']) > P.TOL:
                alvo['section']['wall_height'] = h_muro_alvo
        if alvo['typology'] != tipologia_final:
            try:
                # bloco da cortina copiado junto: é o que o usuário quer no destino — sem o
                # pré-dimensionamento da troca (item 8.21, D-113)
                msgs.extend(trocar_tipologia(alvo, tipologia_final,
                                             predimensionar_cortina=False if 'cortina' in grupos else None,
                                             comprimento=P.comprimento_trecho(q, d))
                            or ())
            except ValueError as exc:
                raise ValueError(f'Cópia não aplicada (nenhum trecho mudou). Trecho {alvo["name"]}: '
                                 f'{exc}') from exc
        if alvo['typology'] != 'CORTINA' and (era_cortina or ('solo' in grupos and fonte['typology'] == 'CORTINA')):
            msgs.extend(camadas_para_muro(alvo))
    try:
        validado = P.validate(q)
    except ValueError as exc:
        raise ValueError(f'Cópia não aplicada (nenhum trecho mudou). {exc}') from exc
    if mensagens is not None:
        mensagens.extend(msgs)
    return validado
