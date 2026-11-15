"""Leitura do arquivo de cargas na fundação do TQS (PORLID.TXT), no mesmo formato aceito pelo
Nokkentved (``nokkentved.ler_esforcos_texto``), convertido para o contrato do SapataCalc.

Formato (texto separado por tabulação ou, se não houver tabulação no cabeçalho, por ``;``):

* linhas de título do relatório antes do cabeçalho são aceitas: o cabeçalho é a linha com Fz, Fx,
  Fy, Mx e My (procurada entre as ``LINHAS_CABECALHO`` primeiras linhas não vazias) e a linha
  imediatamente acima dela;
* linha de títulos: título de cada caso de carregamento na 1ª coluna do seu grupo ('-' nas demais);
* linha de esforços: Fz, Fx, Fy, Mx, My e, se exportado, Mz, com ou sem unidade ("Fz (tf)",
  "Mx (tf.m)", "Fz (kN)"). Se a unidade vier no cabeçalho ela é conferida contra o fator
  informado (tf com fator 1, ou kN com fator diferente de 1, recusam o arquivo: nada é trocado
  em silêncio);
* demais linhas: um elemento (pilar/bloco) por linha, nome na 1ª coluna (P1, BE12, B2+BE54...);
  linhas fora desse padrão (TOTAL, títulos, em branco) são ignoradas. Vírgula ou ponto decimal.

O PORLID traz **casos de carregamento**, não combinações: o Caso 1 («Todas permanentes e
acidentais») reúne as permanentes e acidentais dos pavimentos; os demais são vento em cada
direção, desaprumo, empuxo etc. Títulos reconhecidos (tipo do caso, ``KINDS``):

* «Todas permanentes e acidentais...» → ``base`` (Caso 1, chave ``PERM_ACC``);
* «Vento (1) 90°», «Vento 90° sobrepressão», «Vento X+» → ``vento`` (chave ``VENTO_90``);
* «Desaprumo (1) 0°», «Desaprumo X+», «Desaprumo Y−» → ``desaprumo`` (X+ = 0°, Y+ = 90°,
  X− = 180°, Y− = 270°);
* «Peso próprio», «PP» → ``peso_proprio``; «Cargas permanentes», «Permanentes», «PERM» →
  ``permanente``; «Cargas acidentais», «Acidentais», «ACID», «Sobrecarga» (só a palavra, ou
  «Sobrecarga de utilização») → ``acidental``: parcelas G e Q do próprio Caso 1, que o TQS pode
  exportar separadas (a conferir nas opções do PORLID do usuário). Quando G e Q vêm separados e o
  Caso 1 também, a soma é conferida elemento a elemento (``base['separacao']``);
* «Empuxo...» → ``empuxo``; os demais títulos → ``outro``.

O Nokkentved reconhece só o Caso 1, vento e desaprumo (os demais ficam pelo título). As
combinações são geradas, explícitas e editáveis, em ``combinacoes.py``.

Unidades: o TQS exporta tf e tf·m. Os valores são multiplicados por ``fator``. Padrão
``TF_KN = 9,80665`` kN/tf («g normal», exato por definição da gravidade padrão, CGPM 1901). Se o
modelo do TQS foi lançado com as cargas da NBR 6120 em kN divididas por 10 (prática usual, a
conferir nos critérios do edifício), o fator coerente é ``TF_KN_TQS = 10``: com 9,80665 as cargas
originais ficam 1,93% menores. O fator é escolha explícita do usuário e fica registrado no
resultado (1 se o arquivo já estiver em kN).

Convenção de sinais
-------------------
Nokkentved (``Convencao``, conferida contra a planilha de verificação do bloco B21):

* ``fz = +1``: Fz do TQS positivo = compressão;
* ``my = +1``: My do TQS positivo comprime o lado +x;
* ``mx = −1``: Mx do TQS positivo comprime o lado −y (regra da mão direita);
* Fx, Fy: o Nokkentved transporta Fx/Fy à base somando ``Fx·h`` ao momento que comprime +x e
  ``Fy·h`` ao que comprime +y, ou seja, Fx (Fy) positivo aponta para +x (+y).

SapataCalc (``analysis.transport``/``contact.solve_contact``): F = (Hx, Hy, −N) com z para cima,
M_O = M_P + r×F, ex = My/N e ey = −Mx/N, N > 0 compressão. Então:

* N > 0 é compressão → ``N = +Fz``;
* My > 0 dá ex > 0, resultante deslocada para +x, comprime +x → ``My = +My_TQS``;
* Mx > 0 dá ey < 0, comprime −y, como o Mx positivo do TQS → ``Mx = +Mx_TQS``;
* Hx aplicado a z acima da base soma z·Hx a My (comprime +x quando Hx > 0), como o
  ``+Fx·h`` do Nokkentved → ``Hx = +Fx``; Hy soma −z·Hy a Mx (comprime +y quando Hy > 0),
  como o ``+Fy·h`` → ``Hy = +Fy``;
* Mz: o Nokkentved descarta o Mz, logo não há conferência independente; adota-se a regra da mão
  direita com z para cima, a mesma do SapataCalc (``Mz = +Mz_TQS``). O Mz só entra na verificação
  de torção da interface, que o SapataCalc marca como «Não verificado».

Os sinais (todos +1) ficam em ``Sinais`` e podem ser alterados pelo chamador. Os esforços atuam
no topo da sapata (z = h, cota de saída dos pilares no TQS)."""
import re
from dataclasses import dataclass, asdict

TF_KN = 9.80665  # kN por tf (gravidade padrão, exata por definição) — padrão
TF_KN_TQS = 10.0  # kN por tf quando as cargas foram lançadas no TQS como kN/10 (prática usual)
OPCOES_FATOR = {TF_KN: 'g normal: 1 tf = 9,80665 kN',
                TF_KN_TQS: 'usual no TQS: 1 tf = 10 kN (cargas da NBR 6120 lançadas em kN/10; padrão da tela)',
                1.0: 'arquivo já em kN e kN·m'}
LINHAS_CABECALHO = 10  # linhas não vazias em que o cabeçalho é procurado
REQUERIDOS = ('Fz', 'Fx', 'Fy', 'Mx', 'My')
OPCIONAIS = ('Mz',)
FORCAS = ('N', 'Hx', 'Hy', 'Mx', 'My', 'Mz')
CASO_BASE = 'PERM_ACC'
TIPOS_COM_ANGULO = {'vento': ('VENTO', 'VT'), 'desaprumo': ('DESAPRUMO', 'DP')}
KINDS = ('base', 'vento', 'desaprumo', 'peso_proprio', 'permanente', 'acidental', 'empuxo', 'outro')
KINDS_G = ('peso_proprio', 'permanente')  # parcelas permanentes do Caso 1
ROTULOS_KIND = {'peso_proprio': 'PP', 'permanente': 'PERM', 'acidental': 'ACID'}

_NOME = r"[A-Za-z]+[ _.-]?\d+[A-Za-z0-9_.-]*"
PADRAO_ELEMENTO = re.compile(rf"^({_NOME})(\s*[+/]\s*{_NOME})*$")


@dataclass(frozen=True)
class Sinais:
    """Fator de sinal TQS → SapataCalc de cada esforço (ver a dedução no docstring do módulo)."""
    N: float = +1.0
    Hx: float = +1.0
    Hy: float = +1.0
    Mx: float = +1.0
    My: float = +1.0
    Mz: float = +1.0


# esforço do SapataCalc ← componente do TQS
_ORIGEM = dict(N='Fz', Hx='Fx', Hy='Fy', Mx='Mx', My='My', Mz='Mz')


def decodificar(dados: bytes) -> str:
    """Bytes do arquivo → texto: UTF-8 (com ou sem BOM) e, se falhar, cp1252 (padrão do TQS)."""
    try:
        return dados.decode('utf-8-sig')
    except UnicodeDecodeError:
        return dados.decode('cp1252')


def num(texto: str) -> float:
    t = texto.strip().replace(',', '.')
    if not t:
        raise ValueError('valor vazio')
    return float(t)


_SENTIDOS = {('x', '+'): 0., ('y', '+'): 90., ('x', '-'): 180., ('y', '-'): 270.}


def _fmt_angulo(a: float) -> str:
    return str(int(a)) if float(a).is_integer() else str(a)


def angulo_do_titulo(titulo: str):
    """Ângulo (graus) de um título de vento/desaprumo, ou None. Aceita o ângulo em qualquer
    posição ('Vento (1) 90° sobrepressão'), o último número do título ('Vento (1) 90') e o sentido
    ('Desaprumo X+' = 0°, 'Y+' = 90°, 'X−' = 180°, 'Y−' = 270°)."""
    t = ' '.join(titulo.split())
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*°", t)
    if m:
        return float(m.group(1).replace(',', '.')) % 360
    m = re.search(r"\b([XxYy])\s*([+\-−])", t)
    if m:
        return _SENTIDOS[(m.group(1).lower(), '-' if m.group(2) in '-−' else '+')]
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*$", t)
    if m:
        return float(m.group(1).replace(',', '.')) % 360
    return None


_RE_G_PP = re.compile(r"^(peso\s+pr[oó]prio|pp)\b", re.IGNORECASE)
_RE_G_PERM = re.compile(r"^((cargas?|a[cç](ão|ões))\s+)?(permanentes?|perm)\b", re.IGNORECASE)
_RE_Q = re.compile(r"^((cargas?|a[cç](ão|ões))\s+)?(acidenta(l|is)|acid)\b|"
                   r"^sobrecargas?(\s+(de\s+)?utiliza[cç][aã]o)?\s*(\(.*\))?$", re.IGNORECASE)


def tipo_do_titulo(titulo: str) -> str:
    """Tipo do caso pelo título (ver ``KINDS`` e o docstring do módulo)."""
    t = ' '.join(titulo.split())
    if re.search(r"permanentes?\b.*\bacidentais", t, re.IGNORECASE):
        return 'base'
    for palavra in TIPOS_COM_ANGULO:
        if re.match(rf"{palavra}\b", t, re.IGNORECASE) and angulo_do_titulo(t) is not None:
            return palavra
    if re.search(r"empuxo", t, re.IGNORECASE):
        return 'empuxo'
    if _RE_G_PP.match(t):
        return 'peso_proprio'
    if _RE_G_PERM.match(t):
        return 'permanente'
    if _RE_Q.match(t):
        return 'acidental'
    return 'outro'


def caso_do_titulo(titulo: str) -> str:
    """'Vento (2) 270°' -> VENTO_270; 'Desaprumo (1) 90°' -> DESAPRUMO_90; 'Desaprumo X+' ->
    DESAPRUMO_0; 'Todas permanentes e acidentais...' -> PERM_ACC; outros títulos ficam como estão
    (as mesmas chaves do Nokkentved para os títulos que ele reconhece)."""
    titulo = ' '.join(titulo.split())
    tipo = tipo_do_titulo(titulo)
    if tipo in TIPOS_COM_ANGULO:
        return f"{TIPOS_COM_ANGULO[tipo][0]}_{_fmt_angulo(angulo_do_titulo(titulo))}"
    if tipo == 'base':
        return CASO_BASE
    return titulo


def tipo_do_caso(chave: str) -> str:
    if chave == CASO_BASE:
        return 'base'
    for palavra, (prefixo, _) in TIPOS_COM_ANGULO.items():
        if chave.startswith(prefixo + '_'):
            return palavra
    return tipo_do_titulo(chave)


def rotulo_caso(chave: str) -> str:
    """PERM_ACC -> 'C1'; VENTO_90 -> 'VT 90°'; DESAPRUMO_0 -> 'DP 0°'; demais -> a própria chave."""
    if chave == CASO_BASE:
        return 'C1'
    for prefixo, curto in TIPOS_COM_ANGULO.values():
        m = re.fullmatch(rf"{prefixo}_(\d+(?:\.\d+)?)", chave)
        if m:
            return f"{curto} {m.group(1).replace('.', ',')}°"
    return chave


_RE_COMP = re.compile(r"^\s*([A-Za-z]{2})\s*(?:[\(\[]\s*([^\)\]]*?)\s*[\)\]])?\s*$")
_UNIDADES = {'tf': 'tf', 't': 'tf', 'kn': 'kN', 'tfm': 'tf', 'tm': 'tf', 'knm': 'kN'}


def componente(nome: str):
    """'Fz' -> ('Fz', None); 'Fz (tf)' -> ('Fz', 'tf'); 'Mx (tf.m)' -> ('Mx', 'tf');
    'Mx [kN·m]' -> ('Mx', 'kN'); outras colunas -> (None, None). Unidade desconhecida é erro."""
    m = _RE_COMP.match(nome or '')
    aceitos = {c.lower(): c for c in REQUERIDOS + OPCIONAIS}
    if not m or m.group(1).lower() not in aceitos:
        return None, None
    comp, bruto = aceitos[m.group(1).lower()], m.group(2)
    if bruto is None or not bruto.strip():
        return comp, None
    u = re.sub(r"[\s.·*×\-/]", '', bruto).lower()
    momento = comp.startswith('M')
    if u not in _UNIDADES or (u.endswith('m') and not momento) or (momento and not u.endswith('m')):
        raise ValueError(f'Cabeçalho do PORLID: unidade «{bruto}» não reconhecida em {comp} '
                         '(esperado tf, kN, tf.m ou kN.m).')
    return comp, _UNIDADES[u]


def mapa_colunas(titulos, nomes):
    """([(chave, título, {componente: índice})], avisos) a partir das duas linhas de cabeçalho.
    Exige Fz, Fx, Fy, Mx e My em todos os casos; Mz é opcional; outras colunas são ignoradas.
    A unidade declarada no cabeçalho, se houver, sai em ``unidades_do_cabecalho``."""
    grupos = []
    for j in range(1, max(len(titulos), len(nomes))):
        titulo = titulos[j].strip() if j < len(titulos) else ''
        if titulo not in ('', '-'):
            grupos.append((' '.join(titulo.split()), {}))
        comp = componente(nomes[j])[0] if j < len(nomes) else None
        if comp is not None:
            if not grupos:
                raise ValueError('Cabeçalho do PORLID: esforço antes do título do 1º caso.')
            if comp in grupos[-1][1]:
                raise ValueError(f'Cabeçalho do PORLID: {comp} repetido no caso «{grupos[-1][0]}».')
            grupos[-1][1][comp] = j
    if not grupos:
        raise ValueError('Cabeçalho do PORLID não reconhecido: esperadas a linha de títulos dos '
                         'casos e a linha com Fz, Fx, Fy, Mx, My (Mz).')
    for titulo, cols in grupos:
        falta = [c for c in REQUERIDOS if c not in cols]
        if falta:
            raise ValueError(f'Caso «{titulo}»: faltam as colunas {", ".join(falta)} no cabeçalho.')
    avisos = []
    chaves = [caso_do_titulo(t) for t, _ in grupos]
    tipos = [tipo_do_titulo(t) for t, _ in grupos]
    if chaves.count(CASO_BASE) > 1:
        raise ValueError('Dois casos de permanentes e acidentais no arquivo: não dá para saber qual combinar.')
    separados = any(k in KINDS_G for k in tipos) and 'acidental' in tipos
    if CASO_BASE not in chaves:
        if separados:
            avisos.append('Sem o caso «Todas permanentes e acidentais»: as combinações usam os casos '
                          'separados de cargas permanentes (G) e acidentais (Q). Confira se todos '
                          'foram exportados.')
        else:
            avisos.append(f'Nenhum título de «permanentes e acidentais»: o 1º caso («{grupos[0][0]}») '
                          'foi adotado como Caso 1. Confira.')
            chaves[0] = CASO_BASE
    saida, usadas = [], set()
    for (titulo, cols), chave in zip(grupos, chaves):
        if chave != CASO_BASE and chaves.count(chave) > 1:
            chave = titulo  # mesmo ângulo em dois casos: usa o título
        while chave in usadas:
            chave += "'"
        usadas.add(chave)
        saida.append((chave, titulo, cols))
    saida.sort(key=lambda g: g[0] != CASO_BASE)  # Caso 1 primeiro
    return saida, avisos


def unidades_do_cabecalho(nomes):
    """Conjunto das unidades base declaradas no cabeçalho ({'tf'}, {'kN'}, vazio ou misto)."""
    return {u for u in (componente(n)[1] for n in nomes[1:]) if u}


def localizar_cabecalho(linhas_texto):
    """(índice da linha de títulos, separador) entre as ``LINHAS_CABECALHO`` primeiras linhas
    não vazias: a linha de esforços é a 1ª com Fz, Fx, Fy, Mx e My; a de títulos, a anterior."""
    for i, l in enumerate(linhas_texto[:LINHAS_CABECALHO]):
        sep = '\t' if '\t' in l else (';' if ';' in l else None)
        if sep is None or i == 0:
            continue
        nomes = {m.group(1).capitalize() for m in
                 (re.match(r"^\s*([A-Za-z]{2})\s*(?:[\(\[].*)?$", c) for c in l.split(sep)) if m}
        if set(REQUERIDOS) <= nomes:
            for c in l.split(sep):
                componente(c)  # unidade desconhecida no cabeçalho: erro com a mensagem própria
            return i - 1, sep
    raise ValueError('Cabeçalho do PORLID não encontrado: nas primeiras '
                     f'{LINHAS_CABECALHO} linhas deve haver a linha de títulos dos casos seguida da '
                     'linha com Fz, Fx, Fy, Mx, My (Mz), separadas por tabulação ou «;».')


def _conferir_separacao(elementos, grupos, fator):
    """Elementos em que Σ(G) + Σ(Q) dos casos separados não fecha com o Caso 1 (tolerância de 1%
    do valor do Caso 1 + 0,02 unidade do arquivo, por esforço)."""
    base = [k for k, _, _ in grupos if k == CASO_BASE]
    partes = [k for k, t, _ in grupos if tipo_do_titulo(t) in KINDS_G + ('acidental',) and k != CASO_BASE]
    if not base or not partes:
        return None
    ruins = []
    for nome, casos in elementos.items():
        for k in ('N', 'Hx', 'Hy', 'Mx', 'My'):
            c1 = casos[CASO_BASE][k]
            soma = sum(casos[p][k] for p in partes)
            if abs(soma - c1) > .01*abs(c1) + .02*fator:
                ruins.append(nome)
                break
    return ruins


def ler_texto(texto: str, fator: float = TF_KN, sinais: Sinais = Sinais(), mz_ausente: str = 'erro'):
    """Texto do PORLID → dados em kN e kN·m na convenção do SapataCalc:

    ``{'elements': {elemento: {chave_caso: {N, Hx, Hy, Mx, My, Mz}}}, 'cases': [{key, title, label,
    kind, angle}], 'unit_factor': fator, 'file_unit': 'tf'|'kN'|None, 'signs': {...},
    'warnings': [...]}``. O caso base ganha ``separacao``: None (sem casos G/Q separados), True
    (G + Q fecham com o Caso 1 em todos os elementos) ou False (não fecham: as combinações mantêm
    o Caso 1 e ignoram os separados, ver ``combinacoes``).

    mz_ausente: o que fazer se o arquivo não tiver Mz num caso. 'erro' (padrão) recusa o arquivo;
    'nulo' guarda Mz = None (o elemento fica «Não verificado» no lote); 'zero' adota Mz = 0 por
    escolha explícita, registrada em ``warnings``. Nenhum outro valor ausente vira zero."""
    if isinstance(fator, bool) or not isinstance(fator, (int, float)) or not fator > 0:
        raise ValueError('Fator de unidade deve ser um número positivo (kN por unidade do arquivo).')
    if mz_ausente not in ('erro', 'nulo', 'zero'):
        raise ValueError("mz_ausente: use 'erro', 'nulo' ou 'zero'.")
    brutas = [l.rstrip('\r\n') for l in texto.splitlines() if l.strip()]
    if len(brutas) < 3:
        raise ValueError('Arquivo PORLID sem cabeçalho (2 linhas) e elementos.')
    i0, sep = localizar_cabecalho(brutas)
    linhas = [l.split(sep) for l in brutas]
    grupos, avisos = mapa_colunas(linhas[i0], linhas[i0 + 1])
    unid = unidades_do_cabecalho(linhas[i0 + 1])
    if len(unid) > 1:
        raise ValueError('Cabeçalho do PORLID com unidades misturadas (tf e kN): confira a exportação.')
    unidade = next(iter(unid), None)
    if unidade == 'kN' and fator != 1:
        raise ValueError(f'O cabeçalho declara kN e kN·m, mas o fator informado é {fator} kN por unidade: '
                         'use 1 (nada é convertido em silêncio).')
    if unidade == 'tf' and fator == 1:
        raise ValueError('O cabeçalho declara tf e tf·m, mas o fator informado é 1: escolha 9,80665 '
                         '(g normal) ou 10 (usual no TQS) kN por tf.')
    if i0 > 0:
        avisos.append(f'{i0} linha(s) antes do cabeçalho ignorada(s) («{brutas[0][:60]}»).')
    sem_mz = [t for _, t, cols in grupos if 'Mz' not in cols]
    if sem_mz:
        if mz_ausente == 'erro':
            raise ValueError('Sem coluna Mz nos casos: ' + ', '.join(sem_mz) +
                             '. Exporte o Mz ou escolha explicitamente Mz nulo/zero.')
        avisos.append(('Mz adotado = 0 por escolha do usuário' if mz_ausente == 'zero' else
                       'Mz ausente (não verificado)') + ' nos casos: ' + ', '.join(sem_mz) + '.')
    elementos = {}
    for linha in linhas[i0 + 2:]:
        nome = ' '.join(linha[0].split())
        if not PADRAO_ELEMENTO.match(nome):
            continue
        if nome in elementos:
            raise ValueError(f'{nome}: elemento repetido no arquivo do TQS.')
        casos = {}
        for chave, titulo, cols in grupos:
            try:
                bruto = {c: num(linha[j]) for c, j in cols.items()}
            except (IndexError, ValueError):
                raise ValueError(f'{nome}: linha incompleta ou com valor inválido no caso «{titulo}».') from None
            esf = {}
            for k in FORCAS:
                comp = _ORIGEM[k]
                if comp in bruto:
                    esf[k] = getattr(sinais, k)*bruto[comp]*fator + 0.  # +0. evita -0.0
                else:
                    esf[k] = 0. if mz_ausente == 'zero' else None
            casos[chave] = esf
        elementos[nome] = casos
    if not elementos:
        raise ValueError('Nenhum elemento reconhecido no arquivo (nomes como P1, B12, BE3...).')
    cases = []
    tipos = [('base' if k == CASO_BASE else tipo_do_titulo(t)) for k, t, _ in grupos]
    for (k, t, _), tipo in zip(grupos, tipos):
        rot = rotulo_caso(k)
        if tipo in ROTULOS_KIND and tipos.count(tipo) == 1:
            rot = ROTULOS_KIND[tipo]
        meta = dict(key=k, title=t, label=rot, kind=tipo,
                    angle=angulo_do_titulo(t) if tipo in TIPOS_COM_ANGULO else None)
        cases.append(meta)
    ruins = _conferir_separacao(elementos, grupos, fator)
    for m in cases:
        if m['kind'] == 'base':
            m['separacao'] = None if ruins is None else not ruins
    if ruins:
        avisos.append('Os casos separados (peso próprio, permanentes, acidentais) não somam o Caso 1 '
                      f'em {len(ruins)} elemento(s) ({", ".join(ruins[:10])}{"…" if len(ruins) > 10 else ""}): '
                      'as combinações mantêm o Caso 1 e ignoram os casos separados. Confira a exportação.')
    elif ruins == []:
        avisos.append('Casos G e Q separados conferidos: somam o Caso 1 em todos os elementos. As '
                      'combinações usam G e Q separados e não somam o Caso 1 de novo.')
    return dict(elements=elementos, cases=cases, unit_factor=float(fator), file_unit=unidade,
                signs=asdict(sinais), warnings=avisos)


def ler_arquivo(dados: bytes, nome: str = 'PORLID.TXT', fator: float = TF_KN,
                sinais: Sinais = Sinais(), mz_ausente: str = 'erro'):
    """Bytes do arquivo → bloco ``porlid`` do lote: ``{file, unit_factor, data}``."""
    data = ler_texto(decodificar(dados), fator, sinais, mz_ausente)
    return dict(file=nome, unit_factor=data['unit_factor'], data=data)


def chave_elemento(nome: str):
    """Ordem natural: prefixo (P, B, BE...) e número."""
    m = re.match(r"([A-Za-z]+)[ _.-]?(\d+)", nome)
    return (m.group(1).upper(), int(m.group(2)), nome) if m else ('', 0, nome)
