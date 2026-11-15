"""Combinações para verificação e dimensionamento de sapatas a partir dos casos do PORLID.

O PORLID traz casos, não combinações (o Nokkentved apenas soma Caso 1 + cada caso, sem
coeficientes). O SapataCalc nunca majora em silêncio: as combinações são geradas aqui de forma
explícita, cada uma com o texto ``source`` dizendo a fórmula e a referência, e o usuário pode
editar os coeficientes (``fatores_padrao``) ou as próprias combinações.

Papéis dos casos (``fatores['papeis']`` sobrepõe a classificação automática, ``papeis``):

* ``base``: Caso 1, todas as permanentes e acidentais dos pavimentos agrupadas (G + Q), com um
  único γ no conjunto;
* ``permanente``: carga permanente G separada (casos «Peso próprio» e «Cargas permanentes» do
  TQS). γg desfavorável ou favorável;
* ``acidental``: carga acidental Q separada («Cargas acidentais», «Sobrecarga»). Ação variável
  independente: principal (γq) ou acompanhante (γq·ψ0) do vento;
* ``acompanhante``: outra ação variável independente (caso não reconhecido, ex.: «Sobrecarga
  reservatório»): como a acidental, com ψ0 próprio;
* ``variavel``: alternativas mutuamente exclusivas: vento (cada direção) e desaprumo (cada
  direção). Duas direções nunca se somam;
* ``empuxo``: empuxo de terra, permanente com γ próprio desfavorável em todas as combinações
  últimas, inclusive na de permanente favorável (é a ação desestabilizadora);
* ``ignorar``: caso excluído das combinações (fica registrado no texto das combinações).

Separação de G e Q (C-01/C-05 da auditoria de 16/10/2026): quando o PORLID traz casos
permanentes **e** acidentais separados, eles substituem o Caso 1, que passa a ``ignorar`` (nunca
é somado de novo). Se os separados não fecham com o Caso 1 (``separacao`` False, conferido em
``porlid.ler_texto``) ou se só uma das parcelas existe, o Caso 1 é mantido e as parcelas ficam em
``ignorar`` (parcela do C1). Com o Caso 1 agrupado não há como separar a parcela permanente
(decisão do usuário em 16/10/2026: exigir os casos separados): a favorável e a de deslizamento
não são geradas e ``pendencias`` registra a falta.

Combinações geradas (A = acidentais e acompanhantes, H = vento, desaprumo e vento + desaprumo):

======================  ===================================================  ==============
Natureza / finalidade    Fórmula                                             Peso próprio
======================  ===================================================  ==============
Característica / geral   P [+ ΣA] [+ Hi]                                     1,0
Característica / fav.    G + E + Hi (só com G e Q separados)                  1,0
De cálculo / geral       γ·P + γq·Aj + Σ γq·ψ0·A + γh·ψ0h·Hi, e              γ do C1 ou G
                         γ·P + γh·Hi + Σ γq·ψ0·A
De cálculo / favorável   γgf·G + γe·E           + γh·Hi (ou γq·Aj)       γgf
De cálculo / desliz.     γgd·G + γe·E           + γh·Hi (ou γq·Aj)       γgd = 1/1,2
======================  ===================================================  ==============

P = C1 (ou G separado) + E; ``finalidade`` em cada combinação: 'geral', 'favoravel' ou
'deslizamento' (a verificação do deslizamento deve usar só as de finalidade 'deslizamento',
cujo N traz a permanente minorada por 1/1,2, como pede a mensagem de ``analysis``).

Referências: combinação última normal, NBR 8681:2025, 5.1.3; combinações de serviço, NBR
8681:2025, 5.1.5; γ e ψ0, NBR 6118:2026, 11.7, Tabelas 11.1 e 11.2 (ψ0 iguais
aos da NBR 8681:2025, 5.1.4.4, Tabela 6); área comprimida e pressões, NBR 6122:2022, 7.6.2.
Simplificações a favor da segurança, declaradas em cada ``source``:

* ψ = 1 nas combinações características (a rara da NBR 8681:2025, 5.1.5.4, usa ψ1 nas
  acompanhantes); os recalques usam as características, como pede a NBR 6122:2022, 6.2.2.1 (a
  quase permanente não é gerada);
* com o Caso 1 agrupado, as acidentais do C1 entram inteiras (ψ0 = 1) junto com o vento;
* nenhuma majoração com vento: a NBR 6122:2022 permite, com o vento como ação variável
  principal, até +15 % na tensão admissível (6.3.2, FSg ≥ 1,6; até +30 % em galpões industriais,
  torres, reservatórios, silos e tanques) e até +10 % na tensão resistente de cálculo (6.3.3); o
  SapataCalc não as aplica (o Nokkentved também deixa ``FATOR_ADM_VENTO = 1,0``).

Vento + desaprumo (NBR 6118:2026, 11.3.3.4.1, p. 59): se 30% do vento supera o
desaprumo, só o vento; se o vento é menor que 30% do desaprumo, só o desaprumo; nos demais casos
combinam-se vento e desaprumo na mesma direção e sentido, como uma única ação variável (γ e ψ0
do vento). O critério é global (momentos na base do edifício) e fica com o usuário:
``vento_desaprumo`` = True (padrão, mais combinações, a favor da segurança) gera também Vi + Dj
de mesma direção; o desaprumo de sentido oposto (180°) é o de 0° com sinal trocado quando o TQS
só exporta 0°/90°."""
import copy
import math

from . import porlid as pr

PAPEIS = ('base', 'permanente', 'acidental', 'acompanhante', 'variavel', 'empuxo', 'ignorar')
FINALIDADES = ('geral', 'favoravel', 'deslizamento')
FORCAS = ('N', 'Hx', 'Hy', 'Mx', 'My', 'Mz')
PENDENCIA_SEPARADOS = ('PORLID só com o Caso 1 agrupado (G + Q): exporte do TQS os casos Peso próprio, '
                      'Cargas permanentes e Cargas acidentais separados para gerar a combinação '
                      'favorável e as de deslizamento')
_GAMMAS = ('gamma_c1', 'gamma_permanente', 'gamma_permanente_favoravel',
           'gamma_permanente_deslizamento', 'gamma_acidental', 'gamma_vento', 'gamma_desaprumo',
           'gamma_outros', 'gamma_empuxo')
_PSIS = ('psi0_acidental', 'psi0_acompanhante', 'psi0_vento', 'psi0_desaprumo')
_BOOLS = ('caracteristicas', 'calculo', 'favoravel', 'deslizamento', 'vento_desaprumo')
_REF_ELS = 'NBR 8681:2025, 5.1.5; NBR 6122:2022, 6.2.2.1 e 7.6.2'
_REF_ELU = 'NBR 8681:2025, 5.1.3; NBR 6118:2026, 11.7 e Tabela 11.1'
_REF_PSI = ('NBR 6118:2026, Tabela 11.2: ψ0 = 0,5 residencial, 0,7 comercial/escritórios, 0,8 '
            'bibliotecas/arquivos/oficinas/garagens, 0,6 vento; mesmos valores na NBR 8681:2025, 5.1.4.4, Tabela 6')
_REF_DESAPRUMO = 'NBR 6118:2026, 11.3.3.4.1, p. 59'
_REF_EMPUXO = 'NBR 8681:2025, 4.2.1.1 (empuxo de terra: ação permanente) e 5.1.4.1 (componentes vertical e horizontal independentes); γ = 1,4 da NBR 6118:2026, Tabela 11.1'
_REF_DESL = 'NBR 6122:2022, 6.2.1.1.2, p. 17-18: permanente favorável × 1/1,2; γm = 1,4 no solo'
_SEM_30 = 'sem a majoração permitida pela NBR 6122:2022, 6.3.2 (σadm até +15 % com o vento como ação variável principal, FSg ≥ 1,6; até +30 % em galpões industriais, torres, reservatórios, silos e tanques) e 6.3.3 (+10 % na tensão resistente de cálculo): a favor da segurança'
_KIND_PAPEL = dict(base='base', peso_proprio='permanente', permanente='permanente',
                   acidental='acidental', empuxo='empuxo', vento='variavel',
                   desaprumo='variavel', outro='acompanhante')


def fatores_padrao():
    """Coeficientes editáveis (todos explícitos; nada é aplicado fora deste dicionário)."""
    return dict(
        caracteristicas=True,          # gera as combinações características (ELS)
        calculo=True,                  # gera as combinações últimas normais (ELU)
        favoravel=True,                # gera γgf·G + γh·Hi (permanente favorável)
        deslizamento=True,             # gera as combinações próprias do deslizamento (γgd·G)
        vento_desaprumo=True,          # gera também vento + desaprumo de mesma direção (C-03)
        gamma_c1=1.4,                  # C1 (G+Q agrupadas, desfavorável): γg = γq = 1,4
        gamma_permanente=1.4,          # G separada desfavorável (NBR 6118, Tabela 11.1)
        gamma_permanente_favoravel=1.0,  # G favorável (NBR 6118, Tabela 11.1)
        gamma_permanente_deslizamento=1/1.2,  # G no deslizamento (mensagem de analysis)
        gamma_acidental=1.4,           # γq da acidental separada
        gamma_vento=1.4,               # γq do vento
        gamma_desaprumo=1.4,           # desaprumo tratado como γq (prática usual; editável)
        gamma_outros=1.4,              # casos não reconhecidos (acompanhantes)
        gamma_empuxo=1.4,              # empuxo desfavorável, também na combinação favorável
        psi0_acidental=0.8,            # NBR 6118:2026, Tabela 11.2: maior ψ0 das acidentais (0,8)
        psi0_acompanhante=1.0,         # variáveis não reconhecidas: 1,0 (NBR 8681:2025, Tabela 6, nota d:
                                       # silos e reservatórios com ψ = 1,0; auditoria ACO-03, a favor da segurança)
        psi0_vento=0.6,                # NBR 6118:2026, Tabela 11.2: vento
        psi0_desaprumo=1.0,            # sem ψ0 tabelado: 1,0 a favor da segurança
        papeis={},                     # {chave do caso: papel} (ver PAPEIS)
    )


def migrar_fatores(f):
    """Completa, no próprio dicionário, as chaves criadas depois da versão salva. O antigo
    ``gamma_c1_favoravel`` (γ sobre o C1 inteiro, não conservador) é descartado: com o Caso 1
    agrupado a combinação favorável não é gerada."""
    if not isinstance(f, dict):
        return f
    f.pop('gamma_c1_favoravel', None)
    f.pop('fracao_permanente', None)
    for k, v in fatores_padrao().items():
        f.setdefault(k, v)
    return f


def validar_fatores(f):
    if not isinstance(f, dict):
        raise ValueError('Fatores das combinações: objeto obrigatório.')
    migrar_fatores(f)
    for k in _BOOLS:
        if type(f.get(k)) is not bool:
            raise ValueError(f'Fatores das combinações: {k} deve ser verdadeiro ou falso.')
    for k in _GAMMAS:
        v = f.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0 or v > 10:
            raise ValueError(f'Fatores das combinações: {k} deve ser um número entre 0 e 10.')
    for k in _PSIS:
        v = f.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0 or v > 1:
            raise ValueError(f'Fatores das combinações: {k} deve ser um número entre 0 e 1.')
    p = f.get('papeis')
    if not isinstance(p, dict) or not all(isinstance(k, str) and v in PAPEIS for k, v in p.items()):
        raise ValueError('Fatores das combinações: papeis deve associar casos a ' +
                         ', '.join(f"'{x}'" for x in PAPEIS) + '.')
    if list(p.values()).count('base') > 1:
        raise ValueError('Fatores das combinações: só um caso pode ter o papel de Caso 1 (base).')
    if not (f['caracteristicas'] or f['calculo']):
        raise ValueError('Fatores das combinações: gere ao menos as características ou as de cálculo.')
    return f


def tipo(meta):
    """Tipo do caso; dados salvos antes do reconhecimento de G/Q/empuxo ('outro') são
    reclassificados pelo título."""
    k = meta.get('kind')
    if k == 'outro' or k not in pr.KINDS:
        return pr.tipo_do_titulo(meta.get('title') or meta['key'])
    return k


def papeis(cases_meta, fatores):
    """{chave: papel} de todos os casos: sobreposição do usuário ou classificação automática."""
    sobre = fatores.get('papeis', {})
    prov = {m['key']: sobre.get(m['key']) or _KIND_PAPEL[tipo(m)] for m in cases_meta}
    base = next((m for m in cases_meta if tipo(m) == 'base'), None)
    tem_g = any(p == 'permanente' for p in prov.values())
    tem_q = any(p == 'acidental' for p in prov.values())
    fecha = base is None or base.get('separacao') is not False
    separado = tem_g and tem_q and fecha
    out = {}
    for m in cases_meta:
        k, t = m['key'], tipo(m)
        if k in sobre:
            out[k] = sobre[k]
        elif t == 'base' and separado:
            out[k] = 'ignorar'   # G e Q separados substituem o Caso 1 (sem dupla contagem)
        elif t in pr.KINDS_G + ('acidental',) and base is not None and prov[base['key']] == 'base' \
                and not separado:
            out[k] = 'ignorar'   # parcela do Caso 1
        else:
            out[k] = prov[k]
    return out


def papel(meta, fatores, cases_meta=None):
    """Papel de um caso (com o conjunto de casos, se dado, para a separação de G e Q)."""
    return papeis(cases_meta or [meta], fatores)[meta['key']]


def _n(v):
    """1.4 → '1,4'; 1.0 → '1,0'; 1.25 → '1,25'; 1.12 → '1,12'."""
    s = f'{v:.2f}'
    return (s[:-1] if s.endswith('0') else s).replace('.', ',')


def _formula(termos, rotulos, servico=False):
    """Termos → texto: '1,4·C1 + 1,4·VT 0°' (cálculo) ou 'C1 + VT 0°' (serviço, fator 1 omitido).
    Fator negativo aparece como subtração."""
    partes = []
    for i, (k, g) in enumerate(termos):
        sinal = '−' if g < 0 else '+'
        a = abs(g)
        txt = rotulos[k] if servico and abs(a - 1) < 1e-12 else f'{_n(a)}·{rotulos[k]}'
        partes.append(txt if i == 0 and g >= 0 else (f'−{txt}' if i == 0 else f' {sinal} {txt}'))
    return ''.join(partes)


def _alternativas_horizontais(cases_meta, pap, fatores, rotulos, titulos):
    """Ações variáveis exclusivas: cada vento, cada desaprumo, cada 'variavel' do usuário e, se
    ``vento_desaprumo``, cada par vento + desaprumo de mesma direção. Cada uma:
    dict(termos=[(caso, sinal)], gamma, psi0, texto)."""
    out = []
    vento, desap = [], []
    for m in cases_meta:
        if pap[m['key']] != 'variavel':
            continue
        t = tipo(m)
        if t == 'vento':
            g, psi, txt = fatores['gamma_vento'], fatores['psi0_vento'], 'vento'
            vento.append(m)
        elif t == 'desaprumo':
            g, psi, txt = fatores['gamma_desaprumo'], fatores['psi0_desaprumo'], 'desaprumo'
            desap.append(m)
        else:
            g, psi, txt = fatores['gamma_outros'], fatores['psi0_acompanhante'], 'variável exclusiva'
        out.append(dict(termos=[(m['key'], 1.)], gamma=g, psi0=psi,
                        texto=f'{rotulos[m["key"]]} = {titulos[m["key"]]} ({txt})'))
    if fatores['vento_desaprumo']:
        def ang(m):
            a = m.get('angle')
            return a if a is not None else pr.angulo_do_titulo(m.get('title') or m['key'])
        for w in vento:
            aw = ang(w)
            if aw is None:
                continue
            par = next(((d, 1.) for d in desap if ang(d) is not None and abs((ang(d) - aw) % 360) < 1e-9), None)
            if par is None:
                par = next(((d, -1.) for d in desap if ang(d) is not None and
                            abs((ang(d) - aw - 180) % 360) < 1e-9), None)
            if par is None:
                continue
            d, s = par
            sent = 'mesmo sentido' if s > 0 else f'desaprumo {rotulos[d["key"]]} com sinal trocado (sentido oposto)'
            out.append(dict(termos=[(w['key'], 1.), (d['key'], s)], gamma=fatores['gamma_vento'],
                            psi0=fatores['psi0_vento'],
                            texto=f'vento + desaprumo na mesma direção ({sent}) como uma única ação '
                                  f'variável, com γ e ψ0 do vento ({_REF_DESAPRUMO}, caso c: só se '
                                  'nenhum dos dois for desprezível pelo critério dos 30%)'))
    return out


def _contexto(cases_meta, fatores):
    fatores = validar_fatores(copy.deepcopy(fatores if fatores is not None else fatores_padrao()))
    chaves = {m['key'] for m in cases_meta}
    for k in fatores['papeis']:
        if k not in chaves:
            raise ValueError(f'Fatores das combinações: o caso «{k}» não existe no PORLID.')
    pap = papeis(cases_meta, fatores)
    bases = [m['key'] for m in cases_meta if pap[m['key']] == 'base']
    if len(bases) > 1:
        raise ValueError('É preciso no máximo um Caso 1 (permanentes e acidentais) para combinar; '
                         f'encontrados {len(bases)}.')
    G = [m['key'] for m in cases_meta if pap[m['key']] == 'permanente']
    if not bases and not G:
        raise ValueError('É preciso o Caso 1 (permanentes e acidentais) ou os casos permanentes '
                         'separados para combinar.')
    tipos = {m['key']: tipo(m) for m in cases_meta}
    Q = [m['key'] for m in cases_meta if pap[m['key']] == 'acidental']
    if bases and fatores['papeis'].get(bases[0]) == 'base' and G and Q and \
            any(tipos[k] in pr.KINDS_G for k in G) and any(tipos[k] == 'acidental' for k in Q):
        raise ValueError('Caso 1 marcado como base junto com os casos G e Q separados: as cargas '
                         'seriam contadas duas vezes. Marque o Caso 1 ou os separados como «ignorar».')
    return fatores, pap, (bases[0] if bases else None), G, Q, tipos


def pendencias(cases_meta, fatores=None):
    """Pendências do conjunto de fatores (texto para o lote e o memorial; vazio se nada falta)."""
    fatores, pap, base, G, Q, _ = _contexto(cases_meta, fatores)
    E = [k for k, p in pap.items() if p == 'empuxo']
    tem_acao = any(p in ('variavel', 'acompanhante', 'acidental') for p in pap.values()) or E
    out = []
    if not tem_acao:
        return out
    if (fatores['favoravel'] or fatores['deslizamento']) and base is not None:
        out.append(PENDENCIA_SEPARADOS)
    if not fatores['favoravel']:
        out.append('Combinação com permanente favorável desligada: levantamento, excentricidade e '
                   'área comprimida não verificados com a carga permanente mínima')
    if not fatores['deslizamento']:
        out.append('Combinações de deslizamento (permanente × 1/1,2) desligadas')
    return out


def gerar(cases_meta, fatores=None):
    """Lista de combinações ``{id, nature, finalidade, self_weight_factor, source, termos:
    [(caso, fator)]}``. Ordem: características, de cálculo, favoráveis e de deslizamento."""
    fatores, pap, base, G, Q, tipos = _contexto(cases_meta, fatores)
    rotulos = {m['key']: m['label'] for m in cases_meta}
    titulos = {m['key']: m.get('title') or m['key'] for m in cases_meta}
    E = [m['key'] for m in cases_meta if pap[m['key']] == 'empuxo']
    S = [m['key'] for m in cases_meta if pap[m['key']] == 'acompanhante']
    ignorados = [m['key'] for m in cases_meta if pap[m['key']] == 'ignorar']
    H = _alternativas_horizontais(cases_meta, pap, fatores, rotulos, titulos)
    A = [(k, fatores['gamma_acidental'], fatores['psi0_acidental']) for k in Q] + \
        [(k, fatores['gamma_outros'], fatores['psi0_acompanhante']) for k in S]

    notas = []
    if base is None:
        notas.append('G e Q separados: ' + ', '.join(f'{rotulos[k]} = {titulos[k]}' for k in G + Q) +
                     '; o Caso 1 não é somado (sem dupla contagem)')
    for k in G + Q:
        if base is not None and tipos[k] in pr.KINDS_G + ('acidental',):
            notas.append(f'atenção: «{titulos[k]}» é parcela do Caso 1 e foi somado a ele por escolha '
                         'do usuário (dupla contagem)')
    for k in G:
        if base is not None and tipos[k] not in pr.KINDS_G:
            notas.append(f'«{titulos[k]}» tratado como permanente somada ao Caso 1 — confira')
    for k in E:
        notas.append(f'«{titulos[k]}» tratado como empuxo permanente, γ = {_n(fatores["gamma_empuxo"])} '
                     f'nas últimas, também na favorável e no deslizamento ({_REF_EMPUXO}); se o empuxo '
                     'for estabilizante, reduza o γ do empuxo')
    for k in S:
        if tipos[k] == 'outro':
            notas.append(f'«{titulos[k]}» não reconhecido: tratado como ação variável independente '
                         f'(acompanhante, ψ0 = {_n(fatores["psi0_acompanhante"])}) — confira')
    for k in ignorados:
        if tipos[k] in pr.KINDS_G + ('acidental',) and base is not None:
            notas.append(f'«{titulos[k]}» ignorado: parcela do Caso 1 (não somado duas vezes)')
        elif tipos[k] == 'base' and base is None:
            pass  # já dito em «G e Q separados»
        else:
            notas.append(f'«{titulos[k]}» excluído das combinações pelo usuário')
    if base is not None and (H or A or E):
        notas.append('combinação favorável e de deslizamento não geradas: ' +
                     PENDENCIA_SEPARADOS)
    sufixo = ('. ' + '; '.join(notas) + '.') if notas else '.'
    c1_txt = ('C1 = todas as permanentes e acidentais do PORLID (G e Q agrupadas)' if base is not None
              else 'G = ' + ' + '.join(rotulos[k] for k in G))

    out, ids, vistos = [], set(), set()

    def add(prefixo, nature, fin, swf, termos, texto, servico=False, fator_n=None):
        assinatura = (nature, fin, round(swf, 12), tuple((k, round(g, 12)) for k, g in termos))
        if assinatura in vistos:
            return
        vistos.add(assinatura)
        cid = f'{prefixo} {_formula(termos, rotulos, servico)}'
        base_id, n = cid, 2
        while cid in ids:
            cid, n = f'{base_id} ({n})', n + 1
        ids.add(cid)
        c = dict(id=cid, nature=nature, finalidade=fin, self_weight_factor=float(swf),
                 source=texto + sufixo, termos=[(k, float(g)) for k, g in termos])
        if fator_n:
            c['fator_n'] = {k: float(v) for k, v in fator_n.items()}
        out.append(c)

    def termos_h(h, fator):
        return [(k, s*fator) for k, s in h['termos']]

    # ------------------------------------------------------------------ características
    if fatores['caracteristicas']:
        P1 = ([(base, 1.)] if base else []) + [(k, 1.) for k in G] + [(k, 1.) for k in E]
        tA = [(k, 1.) for k, _, _ in A]
        ref = f'ψ = 1 a favor da segurança (rara com todas as variáveis inteiras; recalques com as ' \
              f'características, NBR 6122:2022, 6.2.2.1); {_SEM_30}; peso próprio × 1,0 ({_REF_ELS})'
        if A:
            add('ELS', 'Característica', 'geral', 1., P1,
                f'Característica, variáveis ausentes: {_formula(P1, rotulos, True)}; {c1_txt}; {ref}', True)
        add('ELS', 'Característica', 'geral', 1., P1 + tA,
            f'Característica: {_formula(P1 + tA, rotulos, True)}; {c1_txt}; {ref}', True)
        for h in H:
            t = P1 + tA + termos_h(h, 1.)
            add('ELS', 'Característica', 'geral', 1., t,
                f'Característica: {_formula(t, rotulos, True)}; {h["texto"]}; {ref}', True)
            if A:
                t = P1 + termos_h(h, 1.)
                add('ELS', 'Característica', 'geral', 1., t,
                    f'Característica com as variáveis verticais ausentes (favoráveis): '
                    f'{_formula(t, rotulos, True)}; {h["texto"]}; {ref}', True)
    # ------------------------------------------------------------------ de cálculo
    if fatores['calculo']:
        gc1, gg = fatores['gamma_c1'], fatores['gamma_permanente']
        ge = fatores['gamma_empuxo']
        P = ([(base, gc1)] if base else []) + [(k, gg) for k in G] + [(k, ge) for k in E]
        swf = gc1 if base else gg
        pp_txt = f'peso próprio × {_n(swf)}'
        gtxt = (f'{c1_txt}, γg = γq = {_n(gc1)} no conjunto, ψ0 = 1 para as acidentais do C1 a favor '
                f'da segurança' if base else f'{c1_txt}, γg = {_n(gg)}')

        def acomp(excluir=None):
            return [(k, g*psi) for k, g, psi in A if k != excluir]

        def acomp_txt(excluir=None):
            xs = [f'{rotulos[k]} × {_n(g)}·{_n(psi)}' for k, g, psi in A if k != excluir]
            return f'; acompanhantes {", ".join(xs)} (γq·ψ0, {_REF_PSI})' if xs else ''
        if not A:
            add('ELU', 'De cálculo', 'geral', swf, P,
                f'Última normal: {_formula(P, rotulos)}; {gtxt}; {pp_txt} ({_REF_ELU})')
        for k, g, _ in A:
            t = P + [(k, g)] + acomp(k)
            add('ELU', 'De cálculo', 'geral', swf, t,
                f'Última normal, {rotulos[k]} principal (γq = {_n(g)}): {_formula(t, rotulos)}; '
                f'{gtxt}{acomp_txt(k)}; {pp_txt} ({_REF_ELU})')
        for h in H:
            t = P + termos_h(h, h['gamma']) + acomp()
            add('ELU', 'De cálculo', 'geral', swf, t,
                f'Última normal, {h["texto"]} principal (γq = {_n(h["gamma"])}): {_formula(t, rotulos)}; '
                f'{gtxt}{acomp_txt()}; {pp_txt} ({_REF_ELU})')
            if A and base is not None:
                # C1 agrupado: sem a combinação favorável, a horizontal principal também sem as acompanhantes
                # verticais (que podem ser favoráveis: NBR 8681:2025, 5.1.4.2; auditoria ACO-04)
                t = P + termos_h(h, h['gamma'])
                add('ELU', 'De cálculo', 'geral', swf, t,
                    f'Última normal, {h["texto"]} principal (γq = {_n(h["gamma"])}) com as acompanhantes verticais '
                    f'ausentes (favoráveis): {_formula(t, rotulos)}; {gtxt}; {pp_txt} ({_REF_ELU})')
        for k, g, _ in A:
            for h in H:
                t = P + [(k, g)] + acomp(k) + termos_h(h, h['gamma']*h['psi0'])
                add('ELU', 'De cálculo', 'geral', swf, t,
                    f'Última normal, {rotulos[k]} principal (γq = {_n(g)}) e {h["texto"]} acompanhante '
                    f'(γq·ψ0 = {_n(h["gamma"])}·{_n(h["psi0"])}): {_formula(t, rotulos)}; {gtxt}'
                    f'{acomp_txt(k)}; {pp_txt} ({_REF_ELU}; {_REF_PSI})')

        def minimas(fin, gmin, prefixo, explic, ref):
            if base is not None:
                return
            Pm = [(k, gmin) for k in G] + [(k, ge) for k in E]
            ptxt = f'{_n(gmin)}·G'
            # N da variável × 1,0 quando estabiliza (compressão), γq no H, no M e no N que traciona
            # (auditoria ACO-05): γqs = 1,0 da NBR 8681:2025, 5.1.7.2 e 5.1.7.3, para a parcela estabilizante
            # que não pode ser eliminada (conferido na 1.1.1); a resistência usa também a variante de N × γ
            # (coerencia.expandir, 0.7.26)
            vs = [(termos_h(h, h['gamma']), h['texto'], {k: s for k, s in h['termos']}) for h in H] + \
                 [([(k, g)], f'{rotulos[k]} = {titulos[k]} (γq = {_n(g)})', {k: 1.}) for k, g, _ in A]
            if E or not vs:
                vs = [([], 'sem ação variável', None)] + vs
            for tv, txt, fn in vs:
                t = Pm + tv
                add(prefixo, 'De cálculo', fin, gmin, t,
                    f'{explic}: {_formula(t, rotulos)}; {ptxt}; {txt}'
                    + ('; N da ação variável × 1,0 quando estabilizante (compressão): γqs = 1,0 (NBR 8681:2025, '
                       '5.1.7.2 e 5.1.7.3; a resistência também com N × γ, variante «(N resist.)»)'
                       if fn else '')
                    + f'; demais variáveis ausentes (favoráveis); peso próprio e reaterro × {_n(gmin)} ({ref})',
                    fator_n=fn)
        if fatores['favoravel'] and (H or A or E):
            minimas('favoravel', fatores['gamma_permanente_favoravel'], 'ELU',
                    'Última normal com permanente favorável (governa levantamento, excentricidade e '
                    'área comprimida)', _REF_ELU)
        if fatores['deslizamento'] and (H or A or E):
            minimas('deslizamento', fatores['gamma_permanente_deslizamento'], 'DESL',
                    'Deslizamento: permanente favorável minorada por 1/1,2 (só para o deslizamento)',
                    f'{_REF_DESL}; {_REF_ELU}')
    return out


def aplicar(termos, esforcos_elemento, fator_n=None):
    """Σ fator·esforço dos casos → dict dos 6 esforços. Caso ou esforço ausente é erro (nunca 0).
    fator_n: {caso: fator do N} das combinações favorável e de deslizamento; vale quando o N
    resultante do caso é de compressão (estabilizante); com tração, o fator do termo (ACO-05)."""
    total = dict.fromkeys(FORCAS, 0.)
    fator_n = fator_n or {}
    for caso, fator in termos:
        if caso not in esforcos_elemento:
            raise ValueError(f'Caso «{caso}» ausente nos esforços do elemento.')
        esf = esforcos_elemento[caso]
        for k in FORCAS:
            v = esf.get(k)
            if v is None:
                raise ValueError(f'{k} ausente no caso «{caso}» (não informado no PORLID).')
            if k == 'N' and caso in fator_n and fator_n[caso]*v > 0:
                total[k] += fator_n[caso]*v
                continue
            total[k] += fator*v
    return {k: v + 0. for k, v in total.items()}
