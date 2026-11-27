"""Memória de cálculo estruturada (item 5.7) — cálculo puro, sem Streamlit.

Monta, a partir da análise que a API já devolve, uma memória rastreável por trecho e o resumo do
projeto, como listas de SEÇÕES com BLOCOS que a tela (interface/pagina_memoria.py) e o PDF
(murocalc/pdf_memoria.py) só desenham. Nada é recalculado de forma diferente da API: os números
saem de `estabilidade.verificar_trecho`, `esforcos.esforcos_trecho`,
`dimensionamento.dimensionar_trecho`, `detalhamento.detalhar_trecho` e `quantitativo.quantitativo`
(as linhas `memoria`, `hipoteses`, `avisos` e `pendencias` de cada uma), apenas formatadas em pt-BR.

Seções do trecho: 1 dados do projeto e do trecho; 2 empuxo; 3 forças e momentos; 4 estabilidade
(com a estabilidade global como "Verificação externa" — item 7.5, sempre presente e fora do pior estado);
5 esforços ELU/ELS; 6 dimensionamento NBR 6118:2026; 7 armaduras adotadas e quantitativo;
8 hipóteses adotadas e pendências. Resumo do projeto: quadro dos trechos com o pior estado,
quantitativo consolidado, pendências e hipóteses conservadoras.

As referências internas do desenvolvimento (números de dúvida, caminhos de arquivo, itens do
plano de trabalho) saem do texto (`limpar`); as dúvidas citadas pela API viram frases de obra
("Hipótese conservadora adotada: ...", `HIPOTESES_OBRA`) na seção 8.

Blocos (dicionários JSON, para o cache da tela):
- {'tipo': 'paragrafo', 'texto'}           - {'tipo': 'aviso', 'texto'}
- {'tipo': 'chave_valor', 'pares': [[rótulo, valor]]}
- {'tipo': 'formulas', 'linhas': [[expressão com números, referência]]}
- {'tipo': 'tabela', 'colunas', 'linhas', 'estado': índice da coluna de estado | None, 'total': bool}
- {'tipo': 'verificacao', 'nome', 'estado', 'linhas', 'fonte', 'subtitulo'}
- {'tipo': 'subtitulo', 'texto'}            - {'tipo': 'lista', 'itens'}
- {'tipo': 'figura', 'trecho': i}          - {'tipo': 'referencias', 'itens'}
"""
from __future__ import annotations

from estructo.fundacoes.cortinas.motor import empuxo as _EMP  # item 8.74: texto da coesão na memória
import math
import re

from estructo.fundacoes.cortinas.motor import __version__
from estructo.fundacoes.cortinas.motor import detalhamento as DT
from estructo.fundacoes.cortinas.motor import dimensionamento as DM
from estructo.fundacoes.cortinas.motor import esforcos as EF
from estructo.fundacoes.cortinas.motor import estabilidade as ES
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import quantitativo as Q
from estructo.fundacoes.cortinas.motor import unidades as _U

ATENDE, NAO_ATENDE, NAO_VERIFICADO = 'Atende', 'Não atende', 'Não verificado'
ORDEM = (NAO_ATENDE, NAO_VERIFICADO, ATENDE)
# estado próprio da estabilidade global (item 7.5): fora de ORDEM, não entra no pior estado (D-62)
VERIFICACAO_EXTERNA = ES.VERIFICACAO_EXTERNA

# mesmo texto de interface/comum.py (o PDF não importa a interface)
AUTORIA = ("Software desenvolvido pelo Eng. Rodrigo de Almeida Bispo | CREA 1218830239 - "
           "Todos os direitos Reservados")
PROGRAMA = f"MuroCalc v{__version__}"

TITULOS = ('Dados do projeto e do trecho', 'Empuxo', 'Forças e momentos', 'Estabilidade',
           'Esforços solicitantes (ELU e ELS)', 'Dimensionamento (NBR 6118:2026)',
           'Armaduras adotadas e quantitativo', 'Hipóteses adotadas e pendências')
TITULOS_RESUMO = ('Resumo dos trechos', 'Quantitativo consolidado', 'Pendências do projeto',
                  'Hipóteses conservadoras adotadas')

REFERENCIAS = (
    'ABNT NBR 11682:2009 — Estabilidade de encostas (estruturas de contenção; fatores de '
    'segurança mínimos).',
    'ABNT NBR 6118:2026 — Projeto de estruturas de concreto.',
    'ABNT NBR 6122:2022 — Projeto e execução de fundações.',
    'ABNT NBR 8681:2003 — Ações e segurança nas estruturas.',
    'ABNT NBR 7480:2007 — Aço destinado a armaduras para estruturas de concreto armado (massa '
    'linear das barras).',
    'DAS, B. M. Principles of Foundation Engineering. 7. ed. Cengage, 2011 (cap. 7 e 8).',
    'BOWLES, J. E. Foundation Analysis and Design. 5. ed. McGraw-Hill, 1996 (cap. 11 e 12).',
    'MOLITERNO, A. Caderno de muros de arrimo. 2. ed. Blucher, 1994.',
    'MARCHETTI, O. Muros de arrimo. Blucher, 2008.',
    'BASTOS, P. S. S. Ancoragem e emenda de armaduras. Apostila. Bauru: UNESP, 2019.',
    'ALONSO, U. R. Dimensionamento de fundações profundas. 3. ed. Blucher, 2019 (blocos e '
    'estaqueamentos).',
    'BLÉVOT, J.; FRÉMY, R. Semelles sur pieux. Annales de l\'ITBTP, n. 230, 1967.',
    'JIMÉNEZ MONTOYA, P.; GARCÍA MESEGUER, A.; MORÁN CABRÉ, F. Hormigón armado. Gustavo Gili '
    '(encepados rígidos sobre pilotes).',
    'LEONHARDT, F.; MÖNNIG, E. Construções de concreto, vol. 2. Interciência, 1978 (vigas-parede).',
)

# ---------------------------------------------------------------- hipóteses em linguagem de obra
# Uma frase por dúvida registrada no desenvolvimento, sem o número: a seção 8 cita só as dúvidas
# que a API referenciou no trecho. Todas são as hipóteses MAIS conservadoras adotadas enquanto o
# responsável técnico não decide (a decisão final pode afrouxá-las).
HIPOTESES_OBRA = {
    1: 'alturas (h muro, h solo, NA e solo à frente) medidas a partir da face inferior da base; o '
       'empuxo atua em toda essa altura.',
    2: 'excentricidade máxima da resultante e/B = 1/6 (base inteiramente comprimida), editável em '
       'Critérios.',
    3: 'cobrimento de 50 mm nas faces em contato com o solo, acima do mínimo da NBR 6118:2026, '
       'Tab. 7.2.',
    6: 'com tensão admissível informada, verifica-se σmáx ≤ σadm sem fator de segurança adicional '
       '(a σadm já contém a segurança).',
    7: 'fatores de segurança mínimos da NBR 11682:2009 (tombamento 2,0; deslizamento 1,5; '
       'capacidade de carga 3,0); o item exato da norma deve ser conferido pelo responsável técnico.',
    8: 'fuste trapezoidal com a face do aterro inclinada e a face livre vertical; na divisa, a cunha '
       'de solo sobre a face inclinada não é contada como peso estabilizante.',
    9: 'terrapleno inclinado partindo da face do fuste; o solo além do fim do talão não pesa sobre '
       'o muro (plano vertical virtual).',
    10: 'solo sobre a ponta desprezado como peso estabilizante (pode ser escavado durante a vida '
        'útil do muro ou na obra vizinha).',
    11: 'γsat inicial de 20 kN/m³ é valor usual, não normativo — confirmar por ensaio ou sondagem.',
    13: 'sem dreno no tardoz ou sem saída de água (barbacãs ou dreno de fundo), o aterro é '
        'considerado saturado (NA no topo do aterro).',
    17: 'sobrecarga sobre o talão não é contada como peso estabilizante; entra só onde é '
        'desfavorável (tensões na base, e/B, esforços).',
    22: 'cantos entre trechos em meia-esquadria, com o concreto de ligação contado no quantitativo.',
    25: 'drenagem conforme o detalhe típico; quantidades de brita, areia, tubo e manta pelo modelo 3D.',
    27: 'sobreposição entre trechos não vizinhos não é descontada do quantitativo.',
    28: 'empuxo no plano vertical pelo fim do talão (Rankine), com o atrito no plano limitado ao do '
        'terrapleno; coesão do aterro desprezada (a fenda de tração pode encher de água).',
    29: 'peso específico da água 10 kN/m³; abaixo do NA, empuxo do solo com o peso submerso mais a '
        'pressão hidrostática integral; subpressão linear sob a base.',
    30: 'água considerada por tensões totais: peso saturado do solo sobre o talão, com a subpressão '
        'descontada das forças verticais.',
    206: 'coesão do aterro considerada no empuxo ativo do muro em L (padrão desde 04/11/2026), com '
         'fenda de tração, pressão mínima de fluido equivalente nas camadas com coesão e água na fenda '
         'só em solo não drenado; pode ser desligada nos Critérios.',
    31: 'atrito na base com tg(2/3·φ\') e coesão na base desprezada; empuxo passivo só com o solo à '
        'frente garantido, reduzido à metade; subpressão na forma mais desfavorável no tombamento.',
    32: 'tensão na base comparada pela tensão total de contato (inclui a pressão da água), no pior '
        'caso com e sem a sobrecarga.',
    205: 'capacidade de carga pela menor entre a equação de Meyerhof (Das) e a do EN 1997-1, Anexo D (sapata corrida, '
         'sem profundidade); o fator de segurança segue sobre a tensão máxima na base.',
    33: 'capacidade de carga (quando por parâmetros do solo) pela equação geral de Meyerhof, com '
        'FS = qu/σmáx e sem embutimento se o solo à frente puder ser escavado.',
    34: 'esforços na face do fuste e da base, sem redução da cortante; empuxo majorado por 1,4 '
        '(NBR 6118:2026, Tab. 11.1); cada grupo de ações com o seu fator favorável ou desfavorável, '
        'na envoltória.',
    35: 'armadura mínima por face, face livre do fuste com armadura construtiva, cortante sem '
        'estribos com a menor armadura das faces e abertura de fissuras na combinação frequente.',
    36: 'ancoragem do fuste contada a partir do topo da base, com o pé apoiado na malha inferior; '
        'barra do fuste contínua, sem emenda por traspasse, salvo indicação.',
    38: 'diferenças em relação aos exemplos de livro decorrem das hipóteses conservadoras acima.',
    41: 'comprimento de corte das barras pelo eixo, arredondado para cima em cm; o aço da região '
        'dos cantos não é quantificado (detalhar à parte).',
    47: 'fôrma medida nas faces laterais do concreto (inclui o dente); topo e fundo não contam.',
    48: 'escavação, reaterro, lastro, escoramento e juntas não são quantificados.',
    49: 'aço por bitola sem perdas (perda de +10 % opcional, prática de obra).',
    53: 'estacas: todo o carregamento vai às estacas (reação do solo sob a base desprezada); '
        'empuxo horizontal repartido igualmente entre as estacas, sem atrito do bloco nem passivo '
        'à frente.',
    54: 'estacas: capacidade admissível (já com o fator de segurança do projeto geotécnico) '
        'comparada com a combinação característica (NBR 6122:2022); sem capacidade horizontal '
        'informada, a absorção do empuxo pelas estacas fica não verificada; ancoragem e armadura '
        'da estaca não são verificadas.',
    55: 'bloco sobre estacas: rígido pelo maior balanço do fuste; no rígido, biela e tirante com '
        'braço 0,85·d e nós limitados a 0,85 e 0,72·αv2·fcd; no flexível, flexão, cortante sem '
        'estribos e punção da estaca; na direção longitudinal, viga contínua sobre as estacas '
        '(M = q·s²/8) sem contar a rigidez do fuste; armadura mínima em todas as faces '
        'tracionadas.',
    57: 'detalhamento do bloco sobre estacas: o esforço de tração por estaca vira um feixe '
        'concentrado sobre a estaca (faixa de ≈1,2Ø), em U e ancorado com gancho a partir da face '
        'interna da estaca; a malha fica só entre as faixas; corridas longitudinais (C=COR) '
        'dimensionadas para a viga sobre as estacas e estribo fechado na bitola/espaçamento da '
        'distribuição; estacas por trecho com borda mínima nas extremidades e vãos '
        'arredondados para cima.',
    62: 'estabilidade global (ruptura geral do maciço) não calculada pelo programa: indicada em '
        'todos os trechos como verificação externa, a fazer à parte por análise de estabilidade de '
        'taludes com o fator de segurança mínimo da NBR 11682:2009 para o nível de segurança da '
        'obra; não entra no estado das verificações calculadas.',
}
PREFIXO_HIPOTESE = 'Hipótese conservadora adotada: '
PREFIXO_NEUTRA = 'Hipótese adotada: '
# hipóteses de critério/escopo, que não são "a favor da segurança"
NAO_CONSERVADORAS = {22, 25, 48, 49, 62, 206}


# ---------------------------------------------------------------- formatação


def n(v, casas: int = 2) -> str:
    """Número no formato brasileiro (vírgula decimal, ponto nos milhares)."""
    if v is None:
        return '—'
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return str(v)
    v = float(v)
    if not math.isfinite(v):
        return '∞' if v > 0 else '—'
    if round(v, casas) == 0:
        v = 0.
    return f'{v:,.{casas}f}'.replace(',', 'X').replace('.', ',').replace('X', '.').replace('-', '−')


def _cm2(v_m2, casas=2):
    return '—' if v_m2 is None else n(v_m2 * 1e4, casas)


def nt(v, grandeza: str, casas: int = 2) -> str:
    """Item 8.78b: valor do cálculo (kN...) no sistema dos textos (`unidades.atual_texto`), uma casa a mais em tf."""
    return n(_U.vt(v, grandeza), _U.ctg(casas, grandeza))


def nu(v, grandeza: str, casas: int = 2) -> str:
    """`nt` com a unidade ("12,34 kN/m"; em tf, "1,258 tf/m")."""
    return f'{nt(v, grandeza, casas)} {_U.ut(grandeza)}'


def ru(texto: str, grandeza: str) -> str:
    """Rótulo com a unidade da grandeza no sistema dos textos ("V (kN/m)" → "V (tf/m)")."""
    return _U.trocar_unidade(texto, grandeza, _U.atual_texto())


def _bitola(phi):
    return 'Ø' + f'{phi:g}'.replace('.', ',')


_D = r'D-\d{1,3}(?:\s+ite(?:m|ns)\s+\d+[a-z]?(?:\s*(?:,|e)\s*\d+[a-z]?)*)?'
_D_GRUPO = re.compile(rf'{_D}(?:\s*(?:/|,|;|\be\b)\s*{_D})*')
# itens do plano de trabalho ("(item 5.1)", "do item 4.5"): duas casas no máximo; os itens das
# normas são citados sem a palavra "item" (ex. "NBR 6118:2026, 9.4.2.4")
_ITEM = re.compile(r'\s*\((?:no |do |ver o )?ite(?:m|ns) \d{1,2}\.\d{1,2}[a-c]?\)'
                   r'|\s*\b(?:no|do|ao|pelo|nos|dos|até o)\s+ite(?:m|ns) \d{1,2}\.\d{1,2}[a-c]?(?![\d.])')

# nomes internos do código que aparecem nas linhas da API, trocados por palavras de obra
_TERMOS = ((r'\s+do 4\.\d{1,2}[a-c]?\b', ''),
           (r'sólidos de drenagem3d', 'sólidos do modelo 3D da drenagem'),
           (r'"abaixo_da_base_sem_sobrecarga"', '"abaixo da base, sem sobrecarga"'),
           (r'"abaixo_da_base"', '"abaixo da base"'))


def duvidas_citadas(texto: str) -> set[int]:
    """Números das dúvidas citadas num texto da API (ex. "(D-31, D-33)" → {31, 33})."""
    return {int(x) for x in re.findall(r'D-(\d{1,3})', str(texto))}


def limpar(texto) -> str:
    """Tira do texto da API as referências internas do desenvolvimento — números de dúvida
    ("D-31"), caminhos ("docs/…") e itens do plano de trabalho ("item 4.5") — e arruma a
    pontuação que sobra. Os números, as normas e os livros ficam."""
    s = str(texto)
    s = re.sub(r'docs/DUVIDAS\.md', 'o registro de hipóteses', s)
    s = re.sub(r'\s*\(?docs/[\w./-]+\)?', '', s)
    s = _D_GRUPO.sub('§', s)
    s = re.sub(r'\s*\(\s*§\s*\)', '', s)
    s = re.sub(r'\s*[;,]\s*§', '', s)
    s = re.sub(r'\s*[—–]\s*§', '', s)
    s = re.sub(r'§\s*[;,]\s*', '', s)
    s = re.sub(r'\s*§\s*', ' ', s)
    s = re.sub(r'\(\s*\)', '', s)
    s = _ITEM.sub('', s)
    for padrao, troca in _TERMOS:
        s = re.sub(padrao, troca, s)
    s = re.sub(r'\(\s+', '(', s)
    s = re.sub(r'\s+\)', ')', s)
    s = re.sub(r'\(\s*[;,]\s*', '(', s)
    s = re.sub(r'\s*[;,]\s*\)', ')', s)
    s = re.sub(r'\(\s*\)', '', s)
    s = re.sub(r'\s+([.,;:])', r'\1', s)
    s = re.sub(r'\s{2,}', ' ', s)
    return s.strip()


def pior(estados) -> str:
    estados = set(estados)
    return next((e for e in ORDEM if e in estados), ATENDE)


# ---------------------------------------------------------------- blocos


def _par(texto):
    return dict(tipo='paragrafo', texto=texto)


def _aviso(texto):
    return dict(tipo='aviso', texto=texto)


def _sub(texto):
    return dict(tipo='subtitulo', texto=texto)


def _descricoes_muro(seg):
    from estructo.fundacoes.cortinas.motor.cortina import fases_descricao as DE
    return DE.descricoes_muro(seg)


def _kv(pares):
    return dict(tipo='chave_valor', pares=[[a, b] for a, b in pares])


def _eq(linhas):
    return dict(tipo='formulas', linhas=[[a, b] for a, b in linhas])


def _tab(colunas, linhas, estado=None, total=False, larguras=None, colorir=()):
    """Tabela; `estado` = coluna do estado que pinta a linha (falha/aviso); `colorir` = outras
    colunas de estado só com o texto colorido."""
    return dict(tipo='tabela', colunas=list(colunas), linhas=[list(l) for l in linhas], estado=estado,
                total=total, larguras=list(larguras) if larguras else None, colorir=list(colorir))


def _lista(itens):
    return dict(tipo='lista', itens=list(itens))


def _verif(nome, estado, linhas, fonte='', subtitulo=''):
    return dict(tipo='verificacao', nome=nome, estado=estado, linhas=list(linhas), fonte=fonte,
                subtitulo=subtitulo)


def _secao(titulo, blocos, estado=None):
    return dict(titulo=titulo, estado=estado, blocos=blocos)


def _cada_texto(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if k in ('tipo', 'figura'):
                continue
            yield from _cada_texto(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _cada_texto(v)


def textos(mem) -> list[str]:
    """Todos os textos de uma memória (trecho ou projeto) — usado pelos testes e pela busca."""
    return list(_cada_texto({k: mem[k] for k in ('titulo', 'secoes') if k in mem}))


def _limpar_tudo(obj, refs: set):
    """Limpa recursivamente os textos (in place) e junta as dúvidas citadas em `refs`."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == 'tipo':
                continue
            if isinstance(v, str):
                refs |= duvidas_citadas(v)
                obj[k] = limpar(v)
            else:
                _limpar_tudo(v, refs)
    elif isinstance(obj, list):
        for j, v in enumerate(obj):
            if isinstance(v, str):
                refs |= duvidas_citadas(v)
                obj[j] = limpar(v)
            else:
                _limpar_tudo(v, refs)


# ---------------------------------------------------------------- análise (só chama a API)


def analisar_trecho(segment) -> dict:
    """Mesmas chamadas da tela (interface.comum._analisar_trecho) mais os esforços: ValueError
    (dado faltando, ex. γsat) vira o texto da pendência, sem levantar."""
    out = dict(estab=None, esforcos=None, estrut=None, erro_estab=None, erro_esforcos=None,
               erro_estrut=None)
    try:
        out['estab'] = ES.verificar_trecho(segment)
    except ValueError as exc:
        out['erro_estab'] = str(exc)
    try:
        out['esforcos'] = EF.esforcos_trecho(segment)
    except ValueError as exc:
        out['erro_esforcos'] = str(exc)
    try:
        out['estrut'] = DM.dimensionar_trecho(segment, esforcos=out['esforcos'])
    except ValueError as exc:
        out['erro_estrut'] = str(exc)
    return out


# ---------------------------------------------------------------- 1. dados


_TIPOLOGIA = {'L-INT': 'L-INT — talão sob o aterro', 'L-EXT': 'L-EXT — divisa, sem talão'}
_FUNDACAO = {'direct': 'direta (sapata corrida)', 'piles': 'estacas em binário'}
_SITUACAO = {'aterro': 'muro de aterro', 'corte': 'muro de corte'}
_POS_ARM = (('stem_soil', 'Fuste — face do aterro (principal)'),
            ('stem_free', 'Fuste — face livre'),
            ('base_top', 'Base — face superior'),
            ('base_bottom', 'Base — face inferior'),
            ('distribution', 'Distribuição (fuste e base)'))


def _sim(v):
    return 'sim' if v else 'não'


def blocos_sondagem(seg) -> list:
    """Item 8.57: origem dos parâmetros do perfil, valor a valor (correlação com a fonte, ou informado)."""
    from estructo.fundacoes.cortinas.motor import sondagem_projeto as SP
    m = SP.marcas(seg)
    if not m:
        return []
    campos = [c for c in SP.CAMPOS if seg.get('typology') == 'CORTINA' or c != 'E']
    un = {'gamma': ru('γ (kN/m³)', 'peso_especifico'), 'gamma_sat': ru('γsat (kN/m³)', 'peso_especifico'), 'phi': "φ' (°)",
          'c': ru("c' (kPa)", 'pressao'), 'E': 'E (MPa)'}
    g = {'gamma': 'peso_especifico', 'gamma_sat': 'peso_especifico', 'c': 'pressao'}
    linhas = [[f"{n(k['de'])} a {'pé' if k['ate'] is None else n(k['ate'])}", k['tipo'] or k['nome'] or '—', n(k['n'], 1)]
              + [nt(k['valores'][c], g[c], 1) if c in g else n(k['valores'][c], 1) for c in campos] for k in m]
    origens = [[f"{n(k['de'])} a {'pé' if k['ate'] is None else n(k['ate'])}", SP.origem_da_camada(k)] for k in m]
    tf = _U.texto_fixo                 # item 8.78b: "Su = 50 kPa", "daria 55–82 kPa" gravados na importação
    origens = [[a, tf(b)] for a, b in origens]
    return [_sub('Sondagem e origem dos parâmetros'), _par(tf(SP.descricao_furo(seg['sondagem'], seg))),
            _tab(['Camada (m)', 'Tipo', 'N médio'] + [un[c] for c in campos], linhas),
            _tab(['Camada (m)', 'Origem de cada valor'], origens, larguras=[.16, .84]),
            _aviso('Correlações semiempíricas, não normativas: sugestões conferidas pelo usuário, a confirmar com ensaios. Valor editado depois da importação consta como informado (D-190).'),
            *([_lista([tf(a) for a in seg['sondagem']['avisos']])] if seg['sondagem'].get('avisos') else []),
            _lista([tf(r) for r in SP.referencias(seg)] or ['Nenhum valor por correlação em uso.'])]


def _origem_fundacao(seg) -> str:
    """Item 8.66: de onde vem o solo de fundação — a camada do perfil na cota da base (D-198)."""
    from .project import camada_de_apoio
    ap = camada_de_apoio(seg) if seg['foundation']['type'] == 'direct' else None
    if ap is None:
        return ''
    j, ext = ap
    k = seg['soil']['perfil'][j]
    txt = f"; camada {j + 1} do perfil ({k.get('name') or 'sem nome'}), na cota da base"
    return txt + (f", estendida {n(ext)} m até a base (D-198)" if ext > 1e-6 else '')


def _dados(project, i, seg, L) -> list:
    sec, so, mat, crit = seg['section'], seg['soil'], seg['materials'], seg['criteria']
    fs = seg.get('foundation_soil') or {}
    key = sec.get('key') or {}
    talao = sec['B'] - sec['a'] - sec['t_base']
    b = [_par(f"Unidades: {_U.ut('forca')}, m, {_U.ut('pressao')}; forças e momentos por metro de muro ({_U.ut('forca_m')}, {_U.ut('momento_m')}); fck e fyk "
              'em MPa; áreas de aço em cm²/m. Convenção da seção: x horizontal para o aterro, y '
              'vertical para cima, origem na aresta inferior externa da ponta.'),
         _kv([('Obra', project.get('name') or '—'), ('Trecho', seg['name']),
              ('Comprimento L', f'{n(L)} m'), ('Tipologia', _TIPOLOGIA.get(seg['typology'], seg['typology'])),
              ('Lado do aterro', 'esquerda' if seg.get('fill_side') == 'left' else 'direita'),
              ('Cota da base', f'{n(seg.get("base_level") or 0.)} m'),
              ('Fundação', _FUNDACAO.get(seg['foundation']['type'], seg['foundation']['type'])),
              ('Situação', _SITUACAO.get(seg['drainage'].get('situacao'), '—'))]),
         # item 8.56 (D-189): a sequência executiva do muro travado, em que a ordem muda o que se verifica
         *([_sub('Sequência executiva'),
            _tab(['Fase', 'Serviço', 'O que se verifica'], [[str(d['numero']), d['texto'], d['verifica']] for d in _descricoes_muro(seg)])]
           if (sec.get('travamento') or {}).get('enabled') else []),
         _sub('Geometria da seção'),
         _kv([('h muro (altura total)', f'{n(sec["wall_height"])} m'),
              ('Fuste', 'trapezoidal' if sec.get('tapered') else 'prismático'),
              ('t topo; t base', f'{n(sec["t_top"])} m; {n(sec["t_base"])} m'),
              ('h (altura da base)', f'{n(sec["base_height"])} m'),
              ('B (largura da base)', f'{n(sec["B"])} m'),
              ('a (ponta); talão', f'{n(sec["a"])} m; {n(talao)} m'),
              ('Dente', (f'{n(key["width"])} × {n(key["height"])} m a {n(key["position"])} m da ponta'
                         if key.get('enabled') else 'não'))]),
         dict(tipo='figura', trecho=i),
         _sub('Solo arrimado e cargas'),
         _kv([('h solo', f'{n(so["h_soil"])} m'), ('γ; γsat', f"{nu(so['gamma'], 'peso_especifico', 1)}; "
              + (nu(so['gamma_sat'], 'peso_especifico', 1) if so.get('gamma_sat') is not None else 'γsat não informado')),
              ("φ'; c'", f"{n(so['phi'], 1)}°; {nu(so['c'], 'pressao', 1)}"),
              ('δ; β', f'{n(so["delta"], 1)}°; {n(so["beta"], 1)}°'),
              ('Sobrecarga q', nu(so['q'], 'pressao', 1)),
              ('Nível d\'água', 'não informado' if so.get('water_level') is None else f'{n(so["water_level"])} m'),
              ('Solo à frente', f'{n(so.get("h_front") or 0.)} m'),
              ('Empuxo passivo', 'considerado' if so.get('passive') else 'não considerado'),
              ('σadm', '—' if so.get('sigma_adm') is None else nu(so['sigma_adm'], 'pressao', 1)),
              ('Solo de fundação', ('por tensão admissível' if fs.get('mode', 'sigma_adm') == 'sigma_adm'
               else f"por parâmetros: γ = {nu(fs.get('gamma'), 'peso_especifico', 1)}; φ' = {n(fs.get('phi'), 1)}°; "
                    f"c' = {nu(fs.get('c'), 'pressao', 1)}") + _origem_fundacao(seg))])]
    camadas = so.get('layers') or []
    if camadas:
        b.append(_tab(['Camada', 'Espessura (m)', ru('γ (kN/m³)', 'peso_especifico'), ru('γsat (kN/m³)', 'peso_especifico'),
                       "φ' (°)", ru("c' (kPa)", 'pressao')],
                      [[str(k + 1), n(c['thickness']), nt(c['gamma'], 'peso_especifico', 1),
                        nt(c.get('gamma_sat'), 'peso_especifico', 1),
                        n(c['phi'], 1), nt(c.get('c', 0.), 'pressao', 1)] for k, c in enumerate(camadas)]))
    b += blocos_sondagem(seg)
    b += [_sub('Materiais'),
          _kv([('Concreto', f"fck = {n(mat['fck'], 0)} MPa; γc = {n(mat['gamma_c'])}; "
                            f"fcd = fck/γc = {n(mat['fck'] / mat['gamma_c'])} MPa"),
               ('Aço', f"{DT.categoria_aco(mat['fyk'])}: fyk = {n(mat['fyk'], 0)} MPa; γs = {n(mat['gamma_s'])}; "
                       f"fyd = fyk/γs = {n(mat['fyk'] / mat['gamma_s'], 1)} MPa"),
               ('Classe de agressividade', f"CAA {mat['exposure_class']} (NBR 6118:2026, Tab. 6.1)"),
               ('Cobrimentos', f"solo {n(mat['cover_soil'] * 100, 1)} cm; face livre "
                               f"{n(mat['cover_free'] * 100, 1)} cm (NBR 6118:2026, Tab. 7.2)"),
               ('Peso específico do concreto', nu(mat['concrete_weight'], 'peso_especifico', 1))]),
          _sub('Armaduras informadas'),
          _tab(['Posição', 'Barra', 'Origem'],
               [[rot, f"{_bitola(seg['reinforcement'][k]['diameter'])} c/ "
                      f"{n(seg['reinforcement'][k]['spacing'] * 100, 1)} cm",
                 'pré-dimensionada automaticamente' if (seg.get('armadura_auto') or {}).get(k) else 'informada pelo usuário']
                for k, rot in _POS_ARM]
               # item 8.60: estribo do bloco sobre estacas
               + ([['Estribo do bloco (estacas)', f"{_bitola(seg['reinforcement']['bloco_estribo']['diameter'])} c/ "
                    f"{n(seg['reinforcement']['bloco_estribo']['spacing'] * 100, 1)} cm, "
                    f"{seg['reinforcement']['bloco_estribo'].get('ramos', 2)} ramos",
                    'pré-dimensionado automaticamente' if (seg.get('armadura_auto') or {}).get('bloco_estribo') else 'informado pelo usuário']]
                  if seg['foundation']['type'] == 'piles' and seg['reinforcement'].get('bloco_estribo') else []),
               larguras=[.45, .25, .3]),
          _sub('Critérios e combinações'),
          _kv([('Método do empuxo', crit['method']),
               ('FS mínimos (NBR 11682:2009)', f"tombamento {n(crit['fs_overturning'])}; deslizamento "
                                               f"{n(crit['fs_sliding'])}; capacidade de carga {n(crit['fs_bearing'])}"),
               ('e/B máximo', n(crit['e_max_ratio'], 3)),
               ('ψ1; ψ2 (sobrecarga)', f"{n(crit['psi1'])}; {n(crit['psi2'])}")]),
          _tab(['Ação', 'γf desfavorável', 'γf favorável', 'Referência'],
               [['Permanentes (concreto, solo)', n(crit['gamma_g']), n(crit['gamma_g_fav']),
                 'NBR 6118:2026, Tab. 11.1; NBR 8681'],
                ['Empuxo de terra', n(crit['gamma_earth']), n(crit['gamma_earth_fav']),
                 'NBR 6118:2026, Tab. 11.1 (permanentes agrupadas)'],
                ['Sobrecarga (e o seu empuxo)', n(crit['gamma_q']), '0,00', 'NBR 6118:2026, Tab. 11.1 (variável)'],
                ['Água (empuxo e subpressão)', n(crit['gamma_water']), n(crit['gamma_water_fav']),
                 'hipótese conservadora (sem fator próprio na norma)']], larguras=[.32, .14, .14, .40]),
          _par('Estabilidade com as ações características (γf = 1,0) e os FS globais da NBR 11682; '
               'dimensionamento no ELU com os γf acima e ELS nas combinações rara (ψ = 1), frequente '
               '(ψ1) e quase permanente (ψ2) — NBR 6118:2026, 11.7 e 11.8.3.')]
    return b


# ---------------------------------------------------------------- 2. empuxo


def _empuxo(seg, an) -> tuple[list, str | None]:
    r = an['estab']
    if r is None:
        return [_aviso(f"Empuxo não calculado: {an['erro_estab']}")], NAO_VERIFICADO
    e = r.get('empuxo')
    if e is None:
        return [_aviso('Empuxo não disponível no resultado da estabilidade.')], NAO_VERIFICADO
    so = seg['soil']
    rank = e['metodo'] == 'Rankine'
    b = [_par(f"Método de {e['metodo']}, no {e['plano']['descricao']}; altura do plano H = {n(e['H'], 3)} m. "
              f"NA de cálculo: {e['na_motivo']}."
              + (f" Coesão: {e['coesao_motivo']}"
                 + (f"; fenda de tração até z_c = {n(e['z_c'], 3)} m" if e.get('coesao') and e.get('z_c') else '')
                 + '.' if e.get('coesao_motivo') and _EMP.COESAO_MURO_874 else ''))]
    eqs = []
    if rank and abs(e['beta']) < 1e-9:
        eqs.append((f"Ka = tg²(45° − φ'/2) = tg²(45° − {n(so['phi'], 1)}°/2) = {n(e['Ka'], 3)}",
                    'Rankine; Das, cap. 7'))
    elif rank:
        eqs.append((f"Ka = cos β·(cos β − √(cos²β − cos²φ'))/(cos β + √(cos²β − cos²φ')) com β = "
                    f"{n(e['beta'], 1)}°, φ' = {n(so['phi'], 1)}°: Ka = {n(e['Ka'], 3)}", 'Rankine; Das, cap. 7'))
    else:
        eqs.append((f"Ka (Coulomb; φ' = {n(so['phi'], 1)}°, δ = {n(e['delta'], 1)}°, β = {n(e['beta'], 1)}°, "
                    f"θ = {n(e['theta'], 1)}°) = {n(e['Ka'], 3)}", 'Coulomb; Das, cap. 7, Eq. 7.26'))
    if len(e.get('Ka_camadas') or []) > 1:
        eqs.append(('Ka por camada = ' + '; '.join(n(k, 3) for k in e['Ka_camadas']), 'camadas horizontais'))
    eqs.append(('σa(z) = Ka·(q + γ·z) [abaixo do NA: Ka·(q + γ·z_w + γ\'·(z − z_w)) + γw·(z − z_w)]',
                'Das, cap. 7; NBR 11682'))
    if e.get('coesao'):                    # item 8.74 (D-206): c' no ativo e a pressão mínima
        eqs.append(("com c': σa(z) = máx[Ka·(q + σ'v) − 2c'·√Ka; 0], e nas camadas com c' > 0 σa = máx(σa; k_min·z − u_fenda)",
                    'Das, cap. 7; CIRIA C580 (D-206)'))
    pts = e['pontos']
    if pts:
        eqs.append((f"σa(topo) = {nu(pts[0]['sigma'], 'pressao')};   σa(pé) = {nu(pts[-1]['sigma'], 'pressao')}", ''))
    for nome, pc in (e.get('parcelas') or {}).items():
        if isinstance(pc, dict) and 'E' in pc:
            rot = {'solo': 'E solo = ½·Ka·γ·H²', 'sobrecarga': 'E sobrecarga = Ka·q·H'}.get(nome, f'E {nome}')
            eqs.append((f"{rot} = {nu(pc['E'], 'forca_m')} (y = {n(pc.get('y'), 3)} m)", ''))
    eqs.append((f"E = {nu(e['E'], 'forca_m')};   Eh = {nu(e['Eh'], 'forca_m')};   Ev = {nu(e['Ev'], 'forca_m')}", 'resultante do diagrama'))
    eqs.append((f"Ponto de aplicação: x = {n(e['x_ap'], 3)} m; y = {n(e['y_ap_secao'], 3)} m acima da face inferior da base", ''))
    ag = e['agua']
    if ag['U'] > 0:
        eqs.append((f"Água: U = ½·γw·hw² = {nu(ag['U'], 'forca_m')} a y = {n(ag['y_ap_secao'], 3)} m", _U.texto_fixo('γw = 10 kN/m³')))
    eqs.append((f"ΣEh (solo + água) = {nu(e['total']['Eh'], 'forca_m')} a y = {n(e['total']['y_ap'], 3)} m",
                'empuxo característico'))
    b.append(_eq(eqs))
    if pts:
        b.append(_tab(['z (m)', 'y (m)', ru('σa (kPa)', 'pressao'), ru('σh (kPa)', 'pressao')],
                      [[n(p['z'], 3), n(p['y'], 3), nt(p['sigma'], 'pressao'), nt(p['sigma_h'], 'pressao')] for p in pts]))
        b.append(_par('Diagrama no plano de cálculo: z medido do topo do plano para baixo; y acima da '
                      'face inferior da base.'))
    return b, None


# ---------------------------------------------------------------- 3. forças


_USO = {'sempre': 'estabilizante', 'so_desfavoravel': 'só onde desfavorável', 'desprezado': 'desprezado'}


def _forcas(an) -> tuple[list, str | None]:
    r = an['estab']
    if r is None:
        return [_aviso(f"Forças não calculadas: {an['erro_estab']}")], NAO_VERIFICADO
    if not r.get('direta'):
        return _forcas_estacas(r), None
    fs, e = r['fs'], r['empuxo']
    linhas = [[f['nome'], nt(f['V'], 'forca_m'), n(f['x'], 3), nt(f['M'], 'momento_m') if f['uso'] == 'sempre' else '—',
               _USO.get(f['uso'], f['uso'])] for f in r['forcas']]
    linhas.append(['ΣV estabilizante', nt(fs['deslizamento']['V'], 'forca_m'), '', nt(fs['tombamento']['M_estab'], 'momento_m'), ''])
    b = [_eq([('M = V·x (momento em torno da aresta inferior externa da ponta, x = 0; y = 0)', 'Das, cap. 8'),
              ('Peso próprio = A·γc; solo = A·γ (γsat abaixo do NA)', 'NBR 6118:2026, 8.2.2; NBR 6120')]),
         _tab(['Força', ru('V (kN/m)', 'forca_m'), 'x (m)', ru('M (kN·m/m)', 'momento_m'), 'Uso'], linhas, total=True,
              larguras=[.38, .13, .12, .15, .22]),
         _tab(['Ação horizontal', 'Valor', 'Braço y (m)', ru('M tombador (kN·m/m)', 'momento_m')],
              [['Empuxo ativo + água (ΣEh)', nu(e['total']['Eh'], 'forca_m'), n(e['total']['y_ap'], 3),
                nt(fs['tombamento']['M_tomb'], 'momento_m')]]
              + ([['Subpressão U (para cima)', nu(fs['subpressao']['U'], 'forca_m'),
                   f"x = {n(fs['subpressao']['x_ap'], 3)}", nt(fs['tombamento']['M_sub'], 'momento_m')]]
                 if fs['subpressao'] and fs['subpressao']['U'] > 0 else []))]
    return b, None


_ROT_COMB_EST = {'CARACTERISTICA': 'Característica', 'ELU': 'ELU'}


def _forcas_estacas(r):
    """Fundação em estacas: forças por metro e esforço por estaca do binário (estacas.py)."""
    b = r['estacas']['binario']
    est = b['estacas']
    linhas = [[f['nome'], nt(f['V'], 'forca_m'), n(f['x'], 3)] for f in b['acoes']['dados']['forcas']]
    env = []
    for k, c in b['combinacoes'].items():
        env.append([_ROT_COMB_EST.get(k, k), nt(c['frente']['P_max'], 'forca'), nt(c['frente']['P_min'], 'forca'),
                    nt(c['tardoz']['P_max'], 'forca'), nt(c['tardoz']['P_min'], 'forca'), nt(c['H_estaca_max'], 'forca')])
    return [
        _par(f"Fundação em estacas ({est['tipo']}, Ø {n(est['diametro'])} m): duas linhas, frente em "
             f"x = {n(est['x_front'], 3)} m (s = {n(est['s_front'])} m) e tardoz em "
             f"x = {n(est['x_back'], 3)} m (s = {n(est['s_back'])} m). Todo o carregamento vai às "
             'estacas; a reação do solo sob a base é desprezada.'),
        _eq([('x_c = Σn·x/Σn;   M_c = M_O − N·x_c;   P = N/Σn + M_c·e/Σ(n·e²),   n = 1/s',
              'bloco rígido, estacas só axiais (Alonso; Velloso & Lopes; NBR 6122:2022)'),
             (f'Momentos em torno de {b["ponto_referencia"]}', ''),
             ('H por estaca = H/Σn (mesma rigidez lateral)', '')]),
        _tab(['Força', ru('V (kN/m)', 'forca_m'), 'x (m)'], linhas, larguras=[.6, .2, .2]),
        _tab(['Combinação'] + [ru(t, 'forca') for t in ('Frente P máx (kN)', 'Frente P mín (kN)', 'Tardoz P máx (kN)',
              'Tardoz P mín (kN)', 'H por estaca (kN)')], env),
        _par('Esforço por estaca: compressão positiva, tração negativa; envoltória dos casos de '
             'cada combinação (característica com ψ = 1; ELU com cada grupo favorável ou '
             'desfavorável — NBR 8681:2003). As estacas são verificadas com a característica '
             '(capacidade admissível × combinação característica); o ELU serve ao bloco.')] + _cunha_estacas(b)


def _cunha_estacas(b):
    """Item 8.72 (D-203): a variante da cunha do talão na envoltória das estacas e qual variante
    governa cada extremo."""
    cu = b.get('cunha')
    if cu is None:
        return []
    from estructo.fundacoes.cortinas.motor import estacas as EST
    linhas = []
    for k, c in b['combinacoes'].items():
        for lado, txt in (('frente', 'Frente'), ('tardoz', 'Tardoz')):
            linhas.append([f"{_ROT_COMB_EST.get(k, k)} — {txt}",
                           f"{nt(c[lado]['P_max'], 'forca')}: {EST.ROTULO_VARIANTE[c[lado]['variante_max']]}",
                           f"{nt(c[lado]['P_min'], 'forca')}: {EST.ROTULO_VARIANTE[c[lado]['variante_min']]}"])
    return [
        _par(f"Envoltória com duas variantes das ações (D-203): (1) solo sobre o talão inteiro, com a "
             f"sobrecarga do talão; (2) solo só da cunha do talão, sem a sobrecarga do talão "
             f"(variável favorável = 0, NBR 8681:2003). Cunha entre o fuste e o plano que sai do fim "
             f"do talão a θ = 45° − φ'/2 = {n(cu['theta'], 1)}° da vertical (Das, muros de flexão): "
             f"{nu(cu['V'], 'forca_m')} em x = {n(cu['x'], 3)} m."),
        _tab(['Combinação — linha', ru('P máx (kN): governa', 'forca'), ru('P mín (kN): governa', 'forca')], linhas,
             larguras=[.24, .38, .38])]


# ---------------------------------------------------------------- 4. estabilidade


# (casas, grandeza da unidade ou None) — item 8.78b: no sistema dos textos
_VALOR = {'FS tombamento': (2, None), 'FS deslizamento': (2, None), 'Excentricidade e/B': (3, None),
          'Tensão na base σmáx': (1, 'pressao'), 'Capacidade de carga': (2, None),
          'Estacas — compressão (linha da frente)': (1, 'forca'),
          'Estacas — compressão (linha do tardoz)': (1, 'forca'),
          'Estacas — tração (linha da frente)': (1, 'forca'),
          'Estacas — tração (linha do tardoz)': (1, 'forca'),
          'Estacas — esforço horizontal': (1, 'forca')}


def _valor_check(c):
    casas, g = _VALOR.get(c['verificacao'], (2, None))
    fmt = (lambda x: n(x, casas)) if g is None else (lambda x: nu(x, g, casas))
    v = '—' if c.get('valor') is None else fmt(c['valor'])
    lim = '—' if c.get('limite') is None else fmt(c['limite'])
    return v, lim


def externas(seg, an) -> list[dict]:
    """Verificações externas do trecho (item 7.5: estabilidade global, D-62) — as de
    `estabilidade.verificar_trecho` ou, se o cálculo do trecho falhou, a mesma montada direto."""
    r = an.get('estab')
    return list(r.get('externas') or []) if r else [ES.estabilidade_global(seg)]


def _linha_externa(c):
    return [c['verificacao'], '—', '—', c['estado']]


def _blocos_externas(ext) -> list:
    """Subseção da estabilidade global (item 7.5): texto de obra, a norma e o estado próprio
    "Verificação externa" — não entra no estado da seção (D-62)."""
    b = []
    for c in ext:
        b += [_sub(c['verificacao']), _verif(c['verificacao'], c['estado'], c['memoria'], c['fonte'])]
    return b


def _estabilidade(seg, an) -> tuple[list, str]:
    r = an['estab']
    ext = externas(seg, an)
    if r is None:
        msg = an['erro_estab']
        return [_aviso(f'Não verificado: {msg}'),
                _tab(['Verificação', 'Valor', 'Limite', 'Estado'],
                     [[nome, '—', '—', NAO_VERIFICADO] for nome in
                      ('FS tombamento', 'FS deslizamento', 'Excentricidade e/B', 'Tensão na base σmáx')]
                     + [_linha_externa(c) for c in ext],
                     estado=3), *_blocos_externas(ext)], NAO_VERIFICADO
    linhas = [[c['verificacao'], *_valor_check(c), c['estado']] for c in r['checks']]
    linhas += [_linha_externa(c) for c in ext]
    b = [_tab(['Verificação', 'Valor', 'Limite', 'Estado'], linhas, estado=3, larguras=[.4, .2, .2, .2])]
    if not r.get('direta'):
        b.append(_par('Fundação em estacas: tombamento, deslizamento e tensões no solo da fundação '
                      'direta não se aplicam — o equilíbrio do bloco é feito pelo binário de estacas '
                      'e a reação do solo sob a base é desprezada. Verificam-se as estacas com as '
                      'capacidades admissíveis informadas (já com o fator de segurança do projeto '
                      'geotécnico): capacidade admissível × combinação característica '
                      '(NBR 6122:2022).'))
        b.append(_eq([('P máx ≤ R_c,adm;   |P mín| ≤ R_t,adm (se P mín < 0);   '
                       'H por estaca ≤ R_h,adm — esforços da combinação característica',
                       'NBR 6122:2022'),
                      ('aproveitamento = solicitação característica / capacidade admissível', '')]))
        for c in r['checks']:
            linhas_m = list(c.get('memoria') or [c['detalhe']])
            if c.get('memoria') and c['detalhe'] not in linhas_m:
                linhas_m.append(c['detalhe'])
            b.append(_verif(c['verificacao'], c['estado'], linhas_m, c['fonte']))
        b += _blocos_externas(ext)
        b += [_aviso(a) for a in r['avisos']]
        return b, r['estado']
    fs, ten, cap = r['fs'], r['tensoes'], r['capacidade']
    crit = seg['criteria']
    eqs = {
        'FS tombamento': [(f"FS = ΣM estab / M tomb ≥ {n(crit['fs_overturning'])}",
                           'NBR 11682:2009; Das, cap. 8, Eq. 8.10')],
        'FS deslizamento': [(f"FS = [N·tg(k1·φ') + k2·c'·B + Pp/FSp] / ΣEh ≥ {n(crit['fs_sliding'])}; "
                             'N = ΣV − U; k1 = k2 = 2/3', 'NBR 11682:2009; Das, cap. 8, Eq. 8.11')],
        'Excentricidade e/B': [('e = B/2 − (ΣM estab − M tomb − M_U)/N;   |e|/B ≤ '
                                f"{n(crit['e_max_ratio'], 3)}", 'Das, cap. 8; NBR 6122:2022')],
        'Tensão na base σmáx': [('σ = N/B·(1 ± 6e/B) se |e| ≤ B/6;   σmáx = 2N/[3·(B/2 − |e|)] se |e| > B/6',
                                 'Das, cap. 8; Bowles; Moliterno'),
                                ('σmáx ≤ σadm', 'NBR 6122:2022')],
        'Capacidade de carga': [("qu = c'·Nc·Fcd·Fci + q·Nq·Fqd·Fqi + ½·γ·B'·Nγ·Fγd·Fγi;   B' = B − 2e;   "
                                 'FS = qu/σmáx', 'Das, cap. 3 e 8 (Meyerhof; Hansen)')],
    }
    memorias = {'FS tombamento': fs['tombamento'], 'FS deslizamento': fs['deslizamento'],
                'Excentricidade e/B': ten['excentricidade'], 'Tensão na base σmáx': ten['tensao'],
                'Capacidade de carga': cap}
    for c in r['checks']:
        nome = c['verificacao']
        b.append(_sub(nome))
        b.append(_eq(eqs.get(nome, [])))
        linhas_m = list((memorias.get(nome) or {}).get('memoria') or [c['detalhe']])
        if nome == 'Tensão na base σmáx' and c.get('valor') is not None:
            linhas_m.append(f"σmáx = {nu(c['valor'], 'pressao', 1)} ≤ σadm = {nu(c['limite'], 'pressao', 1)} → {c['estado']}"
                            if c['estado'] == ATENDE else
                            f"σmáx = {nu(c['valor'], 'pressao', 1)} > σadm = {nu(c['limite'], 'pressao', 1)} → {c['estado']}")
        b.append(_verif(nome, c['estado'], linhas_m, c['fonte']))
    if seg['soil'].get('sigma_adm') is not None and (seg.get('foundation_soil') or {}).get('mode') == 'parameters':
        b.append(_verif('Tensão na base σmáx (informativa)', ten['tensao']['estado'], ten['tensao']['memoria'],
                        'NBR 6122:2022'))
    b += _blocos_externas(ext)
    b += [_aviso(a) for a in r['avisos']]
    return b, r['estado']


# ---------------------------------------------------------------- 5. esforços


_COMB = (('ELU', 'ELU (normal)'), ('RARA', 'ELS rara'), ('FREQUENTE', 'ELS frequente'),
         ('QUASE_PERMANENTE', 'ELS quase permanente'))


def _esforcos(seg, an) -> tuple[list, str | None]:
    es = an['esforcos']
    if es is None:
        return [_aviso(f"Esforços não calculados: {an['erro_esforcos']}")], NAO_VERIFICADO
    crit = seg['criteria']
    fu = es['fuste']
    b = [_eq([(f"Fd = Σγg·Gk + γe·Ek + γq·Qk + γw·Wk (γg = {n(crit['gamma_g'])}/{n(crit['gamma_g_fav'])}; "
               f"γe = {n(crit['gamma_earth'])}/{n(crit['gamma_earth_fav'])}; γq = {n(crit['gamma_q'])}/0; "
               f"γw = {n(crit['gamma_water'])}/{n(crit['gamma_water_fav'])})", 'NBR 8681; NBR 6118:2026, Tab. 11.1'),
              (f"Fd,ser = ΣGk + ψ·Qk (rara ψ = 1; frequente ψ1 = {n(crit['psi1'])}; quase permanente "
               f"ψ2 = {n(crit['psi2'])})", 'NBR 6118:2026, 11.8.3; Tab. 13.4')]),
         _sub('Fuste — console engastado no topo da base' + (' (esforços só de referência: com contrafortes, a haste é verificada em faixas)' if (seg['section'].get('contrafortes') or {}).get('enabled') else '')),
         _par(f"Altura carregada {n(fu['comprimento'])} m; engaste em y = {n(fu['y_engaste'])} m; "
              f"d no engaste = {n(fu['d_base'] * 100, 2)} cm; N no engaste (peso próprio, informativo) = "
              f"{nu(fu['N_base'], 'forca_m')}."),
         _tab(['Combinação', 'γ empuxo', 'γ sobrecarga', 'γ água', ru('M base (kN·m/m)', 'momento_m'), ru('V base (kN/m)', 'forca_m')],
              [[rot, n(fu['combinacoes'][k]['fatores'].get('empuxo_solo')),
                n(fu['combinacoes'][k]['fatores'].get('sobrecarga_empuxo')),
                n(fu['combinacoes'][k]['fatores'].get('agua')),
                nt(fu['combinacoes'][k]['M_base'], 'momento_m'), nt(fu['combinacoes'][k]['V_base'], 'forca_m')]
               for k, rot in _COMB if k in fu['combinacoes']])]
    ba = es['base']
    if ba.get('direta'):
        b += [_sub('Base — ponta e talão como consoles engastados nas faces do fuste' + (' (talão só de referência: com contrafortes, verificado em faixas)' if (seg['section'].get('contrafortes') or {}).get('enabled') else '')),
              _par(f"d ponta = {n(es['base']['d_ponta'] * 100, 2)} cm; d talão = {n(es['base']['d_talao'] * 100, 2)} cm. "
                   'M > 0 traciona a face inferior; M < 0 traciona a face superior. Envoltória de todas as '
                   'combinações de fatores favoráveis/desfavoráveis por grupo de ações.')]
        linhas = []
        for k, rot in _COMB:
            c = ba['combinacoes'].get(k)
            if not c:
                continue
            po, ta = c['ponta'], c.get('talao')
            linhas.append([rot, nt(po['M_max'], 'momento_m'), nt(po['V'], 'forca_m'),
                           '—' if not ta else nt(ta['M_min'], 'momento_m'), '—' if not ta else nt(ta['V'], 'forca_m')])
        b.append(_tab(['Combinação', ru('Ponta M máx (kN·m/m)', 'momento_m'), ru('Ponta V (kN/m)', 'forca_m'),
                       ru('Talão M mín (kN·m/m)', 'momento_m'), ru('Talão V (kN/m)', 'forca_m')], linhas))
    else:
        b += _esforcos_bloco(es)
    b += [_aviso(a) for a in es['avisos']]
    return b, None


_ROT_CONS = {'ponta': 'Ponta', 'talao': 'Talão'}


def _esforcos_bloco(es) -> list:
    """Fundação em estacas: a base como bloco sobre as duas linhas de estacas (bloco_estacas.py):
    classificação, envoltórias da ponta e do talão e seções críticas (ELU) — só formata a API."""
    ba = es['base']
    bl = ba['bloco']
    cl, est = bl['classificacao'], bl['estacas']
    b = [_sub('Base — bloco corrido sobre as duas linhas de estacas'),
         _par(f"Viga transversal (faixa de 1 m) apoiada nas linhas de estacas em x = {n(est['x_front'])} e "
              f"{n(est['x_back'])} m (Ø {n(est['diametro'])} m), com as reações do binário em cada "
              'combinação; ponta e talão em balanço a partir das faces do fuste, seções tomadas de fora '
              'para dentro. M > 0 traciona a face inferior.'),
         _kv([('Classificação (NBR 6118:2026, 22.7.1)',
               f"{'rígido' if cl['rigido'] else 'flexível'} — {cl['criterio']}"),
              ('Modelo', 'biela e tirante (Blévot; Montoya: z = 0,85·d)' if cl['rigido'] else
               'flexão, cortante sem estribos e punção (viga/laje)'),
              ('d (face inferior; face superior)',
               f"{n(ba['d_ponta'] * 100, 2)} cm; {n(ba['d_talao'] * 100, 2)} cm")])]
    linhas = []
    for k, rot in _COMB:
        c = ba['combinacoes'].get(k)
        if not c:
            continue
        po, ta = c.get('ponta'), c.get('talao')
        linhas.append([rot, '—' if not po else nt(po['M_max'], 'momento_m'), '—' if not po else nt(po['M_min'], 'momento_m'),
                       '—' if not po else nt(po['V'], 'forca_m'), '—' if not ta else nt(ta['M_max'], 'momento_m'),
                       '—' if not ta else nt(ta['M_min'], 'momento_m'), '—' if not ta else nt(ta['V'], 'forca_m')])
    b.append(_tab(['Combinação', 'Ponta M máx', 'Ponta M mín', 'Ponta V', 'Talão M máx', 'Talão M mín',
                   'Talão V'], linhas))
    b.append(_par(f"Momentos em {_U.ut('momento_m')} e cortantes em {_U.ut('forca_m')}: envoltória de todas as seções e de todas as "
                  'combinações de fatores favoráveis/desfavoráveis por grupo de ações.'))
    if bl['secoes_criticas']:
        b.append(_tab(['Console', 'Seção', 'x (m)', 'M máx ELU', 'M mín ELU', 'V ELU'],
                      [[_ROT_CONS[c['console']], c['rotulo'], n(c['x'], 3), nt(c['M_max'], 'momento_m'), nt(c['M_min'], 'momento_m'),
                        nt(c['V'], 'forca_m')] for c in bl['secoes_criticas']]))
    lin = bl['linhas']
    b.append(_tab(['Linha', 'x (m)', 's (m)', ru('F máx ELU (kN/m)', 'forca_m'), ru('F mín ELU (kN/m)', 'forca_m'),
                   ru('P máx ELU (kN)', 'forca')],
                  [[('Frente' if k == 'frente' else 'Tardoz'), n(v['x']), n(v['s']), nt(v['F_max'], 'forca_m'),
                    nt(v['F_min'], 'forca_m'), nt(v['P_max'], 'forca')] for k, v in lin.items()]))
    if cl['rigido'] and bl['no']:
        b.append(_par('Nó do modelo de biela e tirante no centro da metade do fuste voltada para cada '
                      'console; momento na seção do nó (ELU): '
                      + '; '.join(f"{_ROT_CONS[k].lower()} x = {n(v['x'], 3)} m, M_S = {nu(v['M_S'], 'momento_m')}"
                                  for k, v in bl['no'].items()) + '.'))
    return b


# ---------------------------------------------------------------- 6. dimensionamento


_ELEMENTOS = (('fuste', 'Fuste'), ('haste (laje)', 'Haste entre contrafortes'), ('contraforte', 'Contraforte'), ('talão (laje)', 'Talão entre contrafortes'), ('viga de ancoragem', 'Viga de ancoragem'), ('ponta', 'Ponta'), ('talão', 'Talão'), ('base', 'Base (ponta e talão)'),
              ('bloco', 'Bloco sobre estacas'), ('dente', 'Dente'), ('trecho', 'Trecho'))


def _dimensionamento(an) -> tuple[list, str]:
    d = an['estrut']
    if d is None:
        return [_aviso(f"Não verificado: {an['erro_estrut']}")], NAO_VERIFICADO
    b = [_eq([('fcd = fck/γc;   fyd = fyk/γs;   faixa b = 1 m', 'NBR 6118:2026, 12.3'),
              ('Md = γn·M;   x/d ≤ 0,45;   As = Md/[fyd·(d − λx/2)]', 'NBR 6118:2026, 17.2.2; 14.6.4.3'),
              ('As,mín = ρmín·b·h; balanço sempre com a mínima', 'NBR 6118:2026, 17.3.5.2.1; Tab. 17.3'),
              ('VSd ≤ VRd1 = τRd·k·(1,2 + 40ρ1)·b·d (laje sem armadura transversal)', 'NBR 6118:2026, 19.4.1'),
              ('wk = mín[Ø·σs·3σs/(12,5η1·Es·fctm); Ø·σs·(4/ρr + 45)/(12,5η1·Es)] ≤ wk,lim',
               'NBR 6118:2026, 17.3.3.2; Tab. 13.4'),
              ('ℓb = (Ø/4)·(fyd/fbd) ≥ 25Ø;   ℓb,nec = α·ℓb·As,calc/As,ef ≥ ℓb,mín', 'NBR 6118:2026, 9.4.2.4; 9.4.2.5')]),
         _tab(['Elemento', 'Verificação', 'Estado', 'Resultado'],
              [[c.get('elemento', ''), c['verificacao'], c['estado'], c['detalhe']] for c in d['checks']],
              estado=2, larguras=[.11, .27, .14, .48])]
    for chave, nome in _ELEMENTOS:
        doel = [c for c in d['checks'] if c.get('elemento') == chave]
        if not doel:
            continue
        b.append(_sub(nome))
        for c in doel:
            b.append(_verif(c['verificacao'], c['estado'], c.get('memoria') or [c['detalhe']], c['fonte']))
    b += [_aviso(a) for a in d['avisos']]
    return b, d['estado']


# ---------------------------------------------------------------- 7. armaduras e quantitativo


_ELEMENTO_DET = {'distribuicao': 'distribuição', 'talao': 'talão'}


def _armaduras(det, falha, qt) -> list:
    b = []
    if det is None:
        b.append(_aviso(f'Aço do trecho não quantificado: {falha}'))
    else:
        b.append(_par(f"Posições de armadura do trecho (comprimento efetivo {n(det['comprimento_efetivo'])} m, "
                      'massa linear da NBR 7480:2007, sem perdas).'))
        b.append(_tab(['N', 'Elemento', 'Descrição', 'Aço', 'Ø (mm)', 'Quant.', 'C unit. (cm)', 'C total (cm)'],
                      [[l['N'], _ELEMENTO_DET.get(l['elemento'], l['elemento']), l['descricao'], l['aco'], n(l['phi'], 1), str(l['quantidade']),
                        n(l['unit_cm'], 0), n(l['total_cm'], 0)] for l in det['tabela']],
                      larguras=[.06, .13, .35, .08, .07, .07, .12, .12]))
        res = [[r['aco'], n(r['phi'], 1), n(r['comprimento'], 2), n(r['massa_linear'], 3), n(r['massa'], 1)]
               for r in det['resumo']]
        res.append(['TOTAL', '', n(det['comprimento_total'], 2), '', n(det['massa'], 1)])
        b.append(_tab(['Aço', 'Ø (mm)', 'Comprimento (m)', 'Massa linear (kg/m)', 'Massa (kg)'], res, total=True))
    if qt is not None:
        c, f, dr = qt['concreto'], qt['forma'], qt['drenagem']
        b += [_sub('Quantitativo do trecho'),
              _tab(['Item', 'Base', 'Fuste', 'Dente', 'Ligação de canto', 'Total'],
                   [['Concreto (m³)', *(n(c[k], 3) for k in ('base', 'fuste', 'dente', 'ligacao', 'total'))],
                    ['Fôrma (m²)', *(n(f[k], 2) for k in ('base', 'fuste', 'dente', 'ligacao', 'total'))]]),
              _kv([('Aço', ('não quantificado' if not qt['aco']['quantificado'] else f"{n(qt['aco']['massa'], 1)} kg")),
                   ('Taxa de aço', '—' if qt['taxa_aco'] is None else f"{n(qt['taxa_aco'], 1)} kg/m³"),
                   ('Brita; areia', f"{n(dr['brita'], 3)} m³; {n(dr['areia'], 3)} m³"),
                   ('Tubo de drenagem', f"{n(dr['comprimento_tubo'], 2)} m"
                    + ('' if dr.get('tubo_phi') is None else f" (Ø {n(dr['tubo_phi'], 0)} mm)")),
                   ('Barbacãs', str(dr['barbacas'])), ('Impermeabilização', f"{n(dr['impermeabilizacao'], 2)} m²"),
                   ('Manta (total)', f"{n(dr['manta_m2'], 2)} m²")])]
    return b


# ---------------------------------------------------------------- 8. hipóteses e pendências


def _frase(t):
    t = t.strip()
    return t[0].upper() + t[1:] if t else t


def _hipoteses_obra(refs) -> list[str]:
    out = []
    for d in sorted(refs):
        txt = _U.texto_fixo(HIPOTESES_OBRA.get(d))      # item 8.78b: "10 kN/m³" no sistema dos textos
        if txt:
            out.append((PREFIXO_NEUTRA if d in NAO_CONSERVADORAS else PREFIXO_HIPOTESE) + txt)
    return out


def _dedup(itens):
    vistos, out = set(), []
    for x in itens:
        k = limpar(x)
        if k and k not in vistos:
            vistos.add(k)
            out.append(x)
    return out


def _pend_trecho(nome, an, det_falha, qt_pend, det) -> list[str]:
    p = []
    for k, rot in (('erro_estab', 'Estabilidade não verificada'), ('erro_esforcos', 'Esforços não calculados'),
                   ('erro_estrut', 'Dimensionamento não verificado')):
        if an.get(k):
            p.append(f'{rot}: {an[k]}')
    if det_falha:
        p.append(f'Aço do trecho não quantificado: {det_falha}')
    for grupo in ('estab', 'estrut'):
        r = an.get(grupo)
        if r:
            for c in r['checks']:
                if c['estado'] in (NAO_ATENDE, NAO_VERIFICADO):
                    rot = (f"{c['elemento']} · " if c.get('elemento') else '') + c['verificacao']
                    p.append(f"{rot} — {c['estado']}: {c['detalhe']}")
    if an.get('estrut'):
        p += an['estrut']['pendencias']
    if det:
        p += det['pendencias'] + det['avisos']
    p += qt_pend
    return _dedup(p)


def _hipoteses_secao(an, det, qt_hip, refs_antes) -> tuple[list, set]:
    hip = []
    for k in ('estab', 'esforcos', 'estrut'):
        if an.get(k):
            hip += an[k].get('hipoteses') or []
    if det:
        hip += det['hipoteses']
    hip += qt_hip
    return _dedup(hip), refs_antes


# ---------------------------------------------------------------- trecho


def _quant_pend_trecho(q, nome) -> list[str]:
    if q is None:
        return []
    padrao = re.compile(rf'\b{re.escape(nome)}\b')
    # as pendências do quantitativo da cortina (tipo "Cortina…") ficam no resumo do projeto: o
    # capítulo do muro vizinho não muda (item 8.24)
    return [p['texto'] for p in q['pendencias']
            if not p['tipo'].startswith('Cortina') and padrao.search(p['texto'])]


def memoria_trecho(project, i, analise=None, detalhe=None, quant=None) -> dict:
    """Memória do trecho i do projeto validado. `analise` = `analisar_trecho(seg)` (ou o dicionário
    da tela com estab/estrut/erro_*), `detalhe` = `quantitativo._detalhar(project)` e `quant` =
    `quantitativo.quantitativo(project, detalhe=detalhe)` evitam recalcular quando a memória do
    projeto inteiro é montada. Devolve {nome, titulo, estado, secoes, duvidas, figura}."""
    seg = project['segments'][i]
    if seg.get('typology') == 'CORTINA':
        # item 8.23: memória própria da cortina (murocalc.memoria_cortina, a partir de
        # murocalc.cortina.verificacao.analisar_cortina — a mesma análise da tela)
        from estructo.fundacoes.cortinas.motor import memoria_cortina as MC
        return MC.memoria_trecho_cortina(project, i)
    # em estacas, o espaçamento REAL (estacas tiradas por não caberem) é o que vale (D-57)
    an = dict(analisar_trecho(DT.segmento_do_projeto(project, i)))
    # a análise da tela: estab/estrut iguais aos da API
    if analise is not None:
        for k in ('estab', 'estrut', 'erro_estab', 'erro_estrut'):
            if k in analise:
                an[k] = analise[k]
    if detalhe is None:
        detalhe = Q._detalhar(project)
    if quant is None:
        try:
            quant = Q.quantitativo(project, detalhe=detalhe)
        except ValueError:
            quant = None
    det = detalhe['trechos'][i]
    falha = detalhe['falhas'].get(i)
    qt = quant['trechos'][i] if quant else None
    L = P.comprimento_trecho(project, i)

    s_emp, e_emp = _empuxo(seg, an)
    s_for, e_for = _forcas(an)
    s_est, e_est = _estabilidade(seg, an)
    s_esf, e_esf = _esforcos(seg, an)
    s_dim, e_dim = _dimensionamento(an)
    secoes = [_secao(TITULOS[0], _dados(project, i, seg, L)),
              _secao(TITULOS[1], s_emp, e_emp),
              _secao(TITULOS[2], s_for, e_for),
              _secao(TITULOS[3], s_est, e_est),
              _secao(TITULOS[4], s_esf, e_esf),
              _secao(TITULOS[5], s_dim, e_dim),
              _secao(TITULOS[6], _armaduras(det, falha, qt),
                     NAO_VERIFICADO if det is None else None)]
    hip, _ = _hipoteses_secao(an, det, quant['hipoteses'] if quant else [], set())
    pend = _pend_trecho(seg['name'], an, falha, _quant_pend_trecho(quant, seg['name']), det)
    # item 7.5 (D-62): a estabilidade global fica SEMPRE como pendência externa do trecho
    ext = externas(seg, an)
    pend += [f"{c['verificacao']}: {c['detalhe']}" for c in ext]
    refs: set[int] = set()
    _limpar_tudo(secoes, refs)
    for t in hip + pend:
        refs |= duvidas_citadas(t)
    hip = [limpar(h) for h in hip]
    pend = [limpar(x) for x in pend]
    obra = _hipoteses_obra(refs)
    estado = pior([e for e in (e_est, e_dim) if e] or [ATENDE])
    secoes.append(_secao(TITULOS[7], [
        _sub('Hipóteses do cálculo'), _lista(hip or ['—']),
        _sub('Hipóteses conservadoras a confirmar pelo responsável técnico'),
        _par('Pontos que as normas não fixam: adotou-se a opção a favor da segurança, que o responsável '
             'técnico pode rever.'),
        _lista(obra or ['Nenhuma hipótese adicional.']),
        _sub('Pendências'),
        _lista(pend or ['Nenhuma: todas as verificações aplicáveis atendem.']),
        _sub('Referências normativas e bibliográficas'),
        dict(tipo='referencias', itens=list(REFERENCIAS))]))
    e = (an['estab'] or {}).get('empuxo') if an['estab'] else None
    figura = None if not e else dict(
        solo=[[p['x'], p['y'], p['sigma']] for p in e['pontos']],
        agua=[[p['x'], p['y'], p['u']] for p in e['agua']['pontos']] if e['agua']['U'] > 0 else [],
        E=e['E'], y_E=e['y_ap_secao'], U=e['agua']['U'], y_U=e['agua'].get('y_ap_secao', 0.),
        metodo=e['metodo'], Ka=e['Ka'])
    return dict(nome=seg['name'], titulo=f"Trecho {seg['name']}", indice=i, L=L,
                tipologia=seg['typology'], estado=estado, estado_estab=e_est or ATENDE,
                estado_estrut=e_dim or ATENDE, secoes=secoes, duvidas=sorted(refs),
                pendencias=pend, figura=figura, analise_resumo=_resumo_checks(an),
                externas=[dict(verificacao=c['verificacao'], estado=c['estado'],
                               detalhe=limpar(c['detalhe']), fonte=limpar(c['fonte'])) for c in ext])


def _resumo_checks(an) -> dict:
    """Valores do quadro-resumo do projeto (FS, e/B, σ) já formatados."""
    r = an['estab']
    c = {x['verificacao']: x for x in (r['checks'] if r else [])}
    out = {}
    for nome in ('FS tombamento', 'FS deslizamento', 'Excentricidade e/B', 'Tensão na base σmáx',
                 'Capacidade de carga'):
        out[nome] = _valor_check(c[nome])[0] if nome in c else '—'
    return out


# ---------------------------------------------------------------- projeto


def _secao_talude(seg, res) -> dict:
    """Seção do talude (item 8.48f), com o que a NBR 11682:2009, 7.3.6, pede: seções, parâmetros, método e fórmulas, NA e poropressões, sobrecargas, sismo e fases."""
    from estructo.fundacoes.cortinas.motor import talude_modelo as TM
    b = [_kv([('Origem da seção', 'Trecho do projeto' if res['origem'] == 'trecho' else 'Talude livre, informado na página'),
              ('Método', f"Bishop simplificado, superfície circular, {res['n']} fatias; Fellenius só para comparação"),
              ('Água', 'Linha piezométrica; u = γw·h vertical, sem cos²θ' if res['na'] else 'Sem NA'),
              ('Sobrecarga', '; '.join(f"{nu(q['q'], 'pressao', 1)} de x {n(q['x1'])} a {n(q['x2'])} m" for q in res['cargas']) or 'Sem sobrecarga'),
              ('Fenda de tração', '—' if not res['fenda'] else f"{n(res['fenda']['z'])} m, " + ('cheia' if res['fenda']['agua'] else 'seca')),
              ('Terreno rompido', 'Sim, coesão nula (7.3.6 b)' if res['rompido'] else 'Não'),
              ('Sismo', 'Não considerado'),
              ('Fase', 'Etapa final da seção; fases executivas não verificadas nesta seção'),
              ('Aplicação', 'Solo; a Tabela 3 não cobre rastejo, voçorocas, ravinas, queda de blocos nem blocos rochosos'),
              ('Terreno, x;z (m)', ' '.join(f"{n(a)};{n(c_)}" for a, c_ in res['terreno'])),
              ('Linha piezométrica, x;z (m)', ' '.join(f"{n(a)};{n(c_)}" for a, c_ in res['pol_na']) or '—'),
              ('FS exigido', f"{n(res['exigido'])} ({res['origem_fs']})")]),
         _tab([ru("γ (kN/m³)", 'peso_especifico'), ru('γsat (kN/m³)', 'peso_especifico'), "φ' (°)", ru("c' (kPa)", 'pressao')],
              [[nt(k['gamma'], 'peso_especifico', 1), '—' if k.get('gamma_sat') is None else nt(k['gamma_sat'], 'peso_especifico', 1),
                n(k['phi'], 1), nt(k['c'], 'pressao', 1)] for k in res['camadas']]),
         _eq([("FS = [Σ (c'·b + (W − u·b)·tg φ')/m_α + Σ F·d/R] / [Σ W·sen α + M_água/R − M_tirante/R];   m_α = cos α + sen α·tg φ'/FS", 'Bishop (1955)')])]
    linhas = []
    for nome, g in ((TM.NOME_EXTERNAS, res['externa']), (TM.NOME_INTERNAS, res['interna'])):
        if g is None:
            linhas.append([nome, '—', '—', '—', 'Não aplicável'])
            continue
        s = g['superficie']
        fel = '—' if not s or s['fellenius'] is None else n(s['fellenius'])
        linhas.append([nome, '—' if g['fs'] is None else n(g['fs']), fel, n(res['exigido']), g['estado']])
    b.append(_tab(['Grupo', 'FS Bishop', 'FS Fellenius', 'FS exigido', 'Estado'], linhas, estado=4))
    gov = res.get(res['governa']) if res['governa'] else None
    if gov and gov['superficie']:
        s = gov['superficie']
        b += [_sub('Superfície crítica'),
              _par(f"Grupo {res['governa']}: centro ({n(s['xc'])}; {n(s['zc'])}) m, R = {n(s['R'])} m, de x = {n(s['x_e'])} a {n(s['x_s'])} m."),
              _tab(['x (m)', 'b (m)', ru('W (kN/m)', 'forca_m'), 'α (°)', 'l (m)', ru('u (kPa)', 'pressao'), "φ' (°)", ru("c' (kPa)", 'pressao')],
                   [[n(f['x']), n(f['b']), nt(f['W'], 'forca_m', 1), n(math.degrees(f['alpha']), 1), n(f['l']), nt(f['u'], 'pressao', 1),
                     n(f['phi'], 1), nt(f['c'], 'pressao', 1)] for f in s['fatias']])]
        if s['tirantes']:
            b.append(_par('Tirante cortado, com a força como parcela do esforço atuante (NBR 5629:2018, B.2.2): ' + '; '.join(f"z = {n(c['z'])} m, F = {nu(c['F'], 'forca_m', 1)}" for c in s['tirantes']) + '.'))
        if s['cortes']:
            b.append(_par('Estaca cortada: ' + '; '.join(f"z = {n(c['z'])} m, F = {nu(c['F'], 'forca_m', 1)}" for c in s['cortes']) + '.'))
    b += [_aviso(a) for g in (res['externa'], res['interna']) if g for a in g['avisos']] + [_aviso(a) for a in res['avisos']]
    b += [_sub('Hipóteses'), _lista(['m_α abaixo de 0,2 descarta a superfície, com contagem no aviso, exceto com φ = 0.',
                                     'Superfície que corta o concreto fica fora dos grupos.',
                                     'Estaca no corte: força horizontal limitada ao menor entre o cortante resistente por metro e a reação lateral, a confirmar pelo responsável técnico.',
                                     'Superfície que sai da seção fica fora; o programa avisa quando ela daria FS menor.',
                                     'Cortina: parede como linha, sem peso, com o fundo de cálculo; tirante com a pré-carga P0, limitada à aderência do bulbo além da superfície.',
                                     'Muro: NA informado, sem o efeito da drenagem; terrapleno inclinado até 3·H da face e plano depois; sem parâmetros do solo de fundação, o aterro se prolonga abaixo da base.'])]
    return _secao('Estabilidade do talude', b, pior([g['estado'] for g in (res['externa'], res['interna']) if g] or [NAO_VERIFICADO]))


def _aplicar_talude(t, seg, res):
    """Com o resultado atual: entra a seção calculada e sai o aviso externo da estabilidade global; a ruptura de fundo da cortina continua externa."""
    from estructo.fundacoes.cortinas.motor import talude_modelo as TM
    velhas = [c['verificacao'] for c in t['externas']]
    t['externas'] = TM.externas_restantes(t['externas'])
    for s in t['secoes']:
        novos = []
        tinha = any(bl.get('tipo') == 'verificacao' and bl.get('nome') in velhas for bl in s['blocos'])
        for bl in s['blocos']:
            if (bl.get('tipo') == 'subtitulo' and bl.get('texto') in velhas) or (bl.get('tipo') == 'verificacao' and bl.get('nome') in velhas):
                continue
            if bl.get('tipo') == 'tabela':
                bl = dict(bl, linhas=[l for l in bl['linhas'] if not (l and l[0] in velhas)])
            if bl.get('tipo') == 'lista':
                # a pendência e a hipótese conservadora do aviso externo saem da seção de hipóteses
                bl = dict(bl, itens=[x for x in bl['itens'] if not (any(str(x).startswith(v) for v in velhas) or 'estabilidade global (ruptura geral' in str(x))])
            novos.append(bl)
        # a ruptura de fundo da cortina fica no lugar do aviso, com o texto novo
        s['blocos'] = novos + (_blocos_externas(t['externas']) if tinha else [])
    t['pendencias'] = [x for x in t['pendencias'] if not any(x.startswith(v) for v in velhas)] + [f"{c['verificacao']}: {c['detalhe']}" for c in t['externas']]
    sec = _secao_talude(seg, res)
    t['secoes'].insert(len(t['secoes']) - 1, sec)
    t['estado_estab'] = pior([t['estado_estab'], sec['estado']])
    t['estado'] = pior([t['estado'], sec['estado']])


def memoria_projeto(project, analise=None, talude=None) -> dict:
    """Memória do projeto validado: a de cada trecho e o resumo (quadro dos trechos com o pior
    estado, quantitativo consolidado, pendências e hipóteses conservadoras). `analise` = a da
    tela (interface.comum.analise: {'trechos': [{estab, estrut, erro_estab, erro_estrut}]}). `talude` = {i: resumo} do talude com resultado ATUAL (item 8.48f); o trecho sem ele continua com o aviso externo."""
    detalhe = Q._detalhar(project)
    try:
        quant = Q.quantitativo(project, detalhe=detalhe)
    except ValueError:
        quant = None
    trechos = [memoria_trecho(project, i, analise['trechos'][i] if analise else None, detalhe, quant)
               for i in range(len(project['segments']))]
    for i, res in (talude or {}).items():
        _aplicar_talude(trechos[i], project['segments'][i], res)
    sem_talude = [t['nome'] for i, t in enumerate(trechos) if i not in (talude or {})]
    linhas = []
    for t in trechos:
        rs = t['analise_resumo']
        cap = rs['Capacidade de carga'] if rs['Capacidade de carga'] != '—' else rs['Tensão na base σmáx']
        linhas.append([t['nome'], n(t['L']), t['tipologia'], rs['FS tombamento'], rs['FS deslizamento'],
                       rs['Excentricidade e/B'], cap, t['estado_estab'], t['estado_estrut'], t['estado']])
    estado = pior(t['estado'] for t in trechos)
    resumo = [_par(f"{len(trechos)} trecho(s); comprimento total {n(sum(t['L'] for t in trechos))} m. "
                   f'Pior estado do projeto: {estado}.'),
              _tab(['Trecho', 'L (m)', 'Tipo', 'FS tomb.', 'FS desl.', 'e/B', 'σmáx / FS cap.',
                    'Estabilidade', 'Estrutura', 'Pior estado'], linhas, estado=9, colorir=(7, 8),
                   larguras=[.09, .07, .08, .08, .08, .07, .12, .14, .13, .14]),
              _par('Pior estado de cada grupo de verificações; a memória de cada trecho traz os cálculos.')] + ([
              _aviso(('Estabilidade global — verificação externa em todos os trechos: o programa não '
                      if not talude else f"Estabilidade global — verificação externa nos trechos {', '.join(sem_talude)}, sem resultado atual na página Estabilidade: o programa não ")
                     + 'calcula a ruptura geral do maciço (muro, aterro, terreno de fundação e lençol); '
                     'verificar à parte por análise de estabilidade de taludes, com o fator de '
                     'segurança mínimo da NBR 11682:2009 para o nível de segurança da obra. Esta '
                     'pendência não entra no pior estado acima.')] if sem_talude else [])
    # item 8.23: trechos de cortina no mesmo projeto (quadro próprio); o quantitativo deles (item 8.24)
    # entra no quadro do quantitativo e no total
    cortinas = [t for t in trechos if t.get('cortina')]
    if cortinas:
        resumo[2] = _par('Pior estado de cada grupo de verificações (na cortina, "Estabilidade" = '
                         'verificações geotécnicas: ficha, contraforça, ruptura hidráulica, vedação, '
                         'secantes, deslocamento e espaçamento real); a memória de cada trecho traz '
                         'os cálculos.')
        resumo[3:3] = [_sub('Trechos de cortina de estacas'),
                       # 8 colunas (cabe em 1366 px): geotecnia e estrutura já estão no quadro geral
                       _tab(['Trecho', 'Tipo', 'D; s real (m)', 'Ficha (m)', ru('Md / MRd (kN·m)', 'momento'),
                             'Armadura', 'δ topo (mm)', 'Pior estado'],
                            [[t['nome'], t['resumo_cortina']['tipo'],
                              f"{t['resumo_cortina']['D']}; {t['resumo_cortina']['s']}",
                              t['resumo_cortina']['ficha'],
                              f"{t['resumo_cortina']['Md']} / {t['resumo_cortina']['MRd']}",
                              t['resumo_cortina']['armadura'], t['resumo_cortina']['delta'], t['estado']]
                             for t in cortinas],
                            estado=7, larguras=[.08, .12, .14, .1, .16, .12, .13, .15]),
                       _par('Ficha medida do fundo da escavação; Md e MRd por estaca armada (Md / MRd > 1: '
                            'flexão não atende); δ = deslocamento estimado do topo (aviso acima do limite, '
                            '"Não atende (ELS)" acima de 3 × o limite, salvo "não governa"). Geotecnia e estrutura de cada trecho no quadro acima.')]
        resumo.append(_aviso('Cortinas — estabilidade global do conjunto cortina + maciço e ruptura de '
                             'fundo em argila mole: verificação externa, não calculada (NBR 11682:2009; '
                             'NBR 9061). Não entra no pior estado acima.'))
    quadro = []
    if quant:
        for t in quant['trechos'] + [quant['total']]:
            a = t['aco']
            quadro.append([t['nome'], n(t['comprimento']), n(t['concreto']['total'], 3), n(t['forma']['total'], 2),
                           ('não quantificado' if a.get('quantificado') is False or a.get('massa') is None
                            else n(a['massa'], 1)),
                           '—' if t['taxa_aco'] is None else n(t['taxa_aco'], 1)])
        bit = [[r['aco'], n(r['phi'], 1), n(r['comprimento'], 2), n(r['massa'], 1)]
               for r in quant['total']['aco']['linhas']]
        quant_blocos = [_tab(['Trecho', 'L (m)', 'Concreto (m³)', 'Fôrma (m²)', 'Aço (kg)', 'Taxa (kg/m³)'],
                             quadro, total=True),
                        _sub('Aço por bitola (todos os trechos)'),
                        _tab(['Aço', 'Ø (mm)', 'Comprimento (m)', 'Massa (kg)'], bit)]
        sem_aco = list(quant['total']['aco'].get('trechos_sem_aco') or [])
        if quant['total']['aco'].get('parcial') and sem_aco:
            quant_blocos.insert(0, _aviso('Aço PARCIAL: faltam os trechos ' + ', '.join(sem_aco) + '.'))
        if cortinas:
            # item 8.24: quantitativo da cortina (estacas sem contar duas vezes a sobreposição das
            # secantes, perfuração, viga, vedação, fôrma da viga) e o aço por elemento
            lin_c = []
            for t in quant['trechos']:
                c = t.get('cortina')
                if not c:
                    continue
                if not c['quantificado']:
                    lin_c.append([t['nome'], 'não quantificado', '—', '—', '—', '—', '—'])
                    continue
                lin_c.append([t['nome'], f"{c['estacas']['n']} ({c['estacas']['n_armadas']} armadas)",
                              n(c['perfuracao'], 1), n(c['concreto']['estacas'], 3),
                              n(c['concreto']['viga'], 3), n(c['concreto']['vedacao'], 3),
                              n(c['forma']['viga'], 2)])
            quant_blocos += [_sub('Quantitativo da cortina de estacas'),
                             _tab(['Trecho', 'Estacas (un)', 'Perfuração (m)', 'Concreto das estacas (m³)',
                                   'Viga (m³)', 'Vedação (m³)', 'Fôrma da viga (m²)'], lin_c),
                             _par('Concreto das estacas sem contar duas vezes a sobreposição das secantes '
                                  '(área da lente de interseção); perfuração da plataforma ao pé de cada '
                                  'estaca; aço das estacas (longitudinais e espiral), da viga de coroamento '
                                  'e da tela da vedação, incluído no quadro e na tabela por bitola acima.')]
        pend_q = [f"{p['tipo']}: {p['texto']}" for p in quant['pendencias']]
        hip_q = list(quant['hipoteses'])
    else:
        quant_blocos, pend_q, hip_q = [_aviso('Quantitativo não calculado.')], [], []
    pend = []
    for t in trechos:
        n_falhas = sum(1 for l in t['pendencias'] if '— Não atende' in l)
        n_nv = sum(1 for l in t['pendencias'] if '— Não verificado' in l)
        n_av = len(t.get('alertas') or [])          # cortina: "Atende" com aviso (deslocamento)
        if n_falhas or n_nv:
            pend.append(f"Trecho {t['nome']}: {n_falhas} verificação(ões) não atendida(s) e {n_nv} não "
                        'verificada(s)' + (f' e {n_av} com aviso' if n_av else '')
                        + ' — ver a memória do trecho.')
        elif n_av:
            pend.append(f"Trecho {t['nome']}: {n_av} verificação(ões) com aviso — ver a memória do trecho.")
    pend += pend_q
    # item 7.5 (D-62): pendência externa comum a todos os trechos
    if sem_talude:
        pend.append(('Estabilidade global (todos os trechos): ' if not talude else f"Estabilidade global (trechos {', '.join(sem_talude)}): ") + 'verificação externa, não calculada pelo '
                    'programa — análise de estabilidade de taludes com o FS mínimo da NBR 11682:2009; '
                    + ('ver a seção Estabilidade de cada trecho.' if not cortinas else
                       'ver a seção Estabilidade (muros) ou Verificação externa (cortinas) de cada trecho.'))
    secoes = [_secao(TITULOS_RESUMO[0], resumo, estado),
              _secao(TITULOS_RESUMO[1], quant_blocos),
              _secao(TITULOS_RESUMO[2], [_lista(_dedup(pend) or ['Nenhuma.'])])]
    refs: set[int] = set()
    _limpar_tudo(secoes, refs)
    for x in hip_q:
        refs |= duvidas_citadas(x)
    for t in trechos:
        refs |= set(t['duvidas'])
    if cortinas:
        # item 8.23: hipóteses agrupadas por tipologia — as do muro (dos trechos de muro e do
        # quantitativo) e as de cada trecho de cortina (com os valores dos seus Critérios; trechos
        # com a mesma lista ficam juntos)
        refs_muro = set()
        for x in hip_q:
            refs_muro |= duvidas_citadas(x)
        for t in trechos:
            if not t.get('cortina'):
                refs_muro |= set(t['duvidas'])
        blocos_h = [_par('Pontos que as normas não fixam, adotados a favor da segurança ou por decisão '
                         'registrada (a confirmar pelo responsável técnico), por tipologia:')]
        if len(cortinas) < len(trechos):
            blocos_h += [_sub('Muros em L'), _lista(_hipoteses_obra(refs_muro) or ['Nenhuma.'])]
        grupos = {}
        for t in cortinas:
            grupos.setdefault(tuple(t['hipoteses_obra']), []).append(t['nome'])
        for lista, nomes in grupos.items():
            blocos_h += [_sub('Cortinas de estacas — ' + ('trecho ' if len(nomes) == 1 else 'trechos ')
                              + ', '.join(nomes)), _lista(list(lista) or ['Nenhuma.'])]
        if quant and quant.get('hipoteses_cortina'):      # item 8.24
            blocos_h += [_sub('Quantitativo da cortina de estacas'),
                         _lista([limpar(h) for h in quant['hipoteses_cortina']])]
        secoes.append(_secao(TITULOS_RESUMO[3], blocos_h))
    else:
        secoes.append(_secao(TITULOS_RESUMO[3], [
            _par('Pontos que as normas não fixam, adotados a favor da segurança em todos os trechos '
                 '(a confirmar pelo responsável técnico):'),
            _lista(_hipoteses_obra(refs) or ['Nenhuma.'])]))
    return dict(titulo='Resumo do projeto', obra=project.get('name') or '', autor=project.get('author') or '',
                estado=estado, secoes=secoes, trechos=trechos, duvidas=sorted(refs), versao=__version__)
