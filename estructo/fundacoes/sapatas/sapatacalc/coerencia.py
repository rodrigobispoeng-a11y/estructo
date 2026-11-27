"""Coerência das combinações e variante de N resistente (0.7.26).

Os esforços chegam combinados (do PORLID, pelas combinações geradas em ``combinacoes.gerar``,
ou digitados). Pelo nome da combinação («ELU 1,4·PP + 1,4·PERM + 1,4·Vento (5) 90° -8% + 0,7·ACID»)
lêem-se os fatores; pelas combinações características de fator unitário (ELS PP + PERM, ELS PP +
PERM + ACID, ELS PP + PERM + Vento (i)) obtêm-se as ações básicas G, Q e Vi de cada pilar. Cada
combinação é refeita pelos fatores do nome e comparada com a de entrada em N, Hx, Hy, Mx e My, com
tolerância de máx(1 kN; 0,5 %).

Critério do programa desde a 0.7.20, nas combinações de permanente favorável (finalidade
'favoravel') e de deslizamento: a parcela de N da ação variável entra × 1,0 quando é de compressão
(estabilizante); H e M ficam com o γ da combinação. A NBR 8681:2025 aplica γ à ação inteira e, em
5.1.4.2, manda não considerar a variável que só produz efeito favorável; como o vento traz N
estabilizante junto com H e M desfavoráveis, a ação não pode ser retirada; para a parcela
estabilizante que não pode ser eliminada, 5.1.7.2 adota γqs = 1,0 nas condições de equilíbrio, e
5.1.7.3 estende a regra aos estados-limites das fundações (deslizamento, tombamento; conferido no
texto da norma em 01/11/2026, 1.1.1; antes era apresentado como critério conservador do programa). Nas verificações de resistência o N é solicitante: cada combinação
favorável em que o critério reduziu N ganha uma variante «(N resist.)», com N = N_G + γ·N_V e os
mesmos H e M; a resistência é verificada nas duas (a de N menor pode governar com excentricidade
grande) e a estabilidade só na de N estabilizante."""
from __future__ import annotations

import copy
import re

ESFORCOS = ('N', 'Hx', 'Hy', 'Mx', 'My')
SUFIXO_RESIST = ' (N resist.)'
CRITERIO = ('N da ação variável × 1,0 por ser estabilizante (compressão), com H e M × γ: γqs = 1,0 da '
            'NBR 8681:2025, 5.1.7.2, para a parcela estabilizante que acompanha obrigatoriamente a ação '
            'desestabilizante, aplicável às fundações por 5.1.7.3')
_PREFIXO = re.compile(r'^(ELS|ELU|DESL)\s+(.+)$')
_TERMO = re.compile(r'^(\d+(?:,\d+)?)·(.+)$')
_DUPLICADA = re.compile(r'\s\(\d+\)$')
GAMMA_DESL = 1/1.2


def tolerancia(v: float) -> float:
    return max(1., .005*abs(v))


def termos(case_id: str) -> list[tuple[float, str]] | None:
    """Fatores lidos do nome: [(fator, rótulo)]; None se o nome não segue o padrão."""
    m = _PREFIXO.match(_DUPLICADA.sub('', case_id.strip()))
    if not m:
        return None
    corpo = m.group(2)
    partes = re.split(r'\s([+−])\s', corpo)
    sinais = ['+'] + partes[1::2]
    out = []
    for sinal, t in zip(sinais, partes[0::2]):
        t = t.strip()
        s = -1. if t.startswith('−') else 1.
        t = t.lstrip('−').strip()
        mt = _TERMO.match(t)
        f, rot = (float(mt.group(1).replace(',', '.')), mt.group(2).strip()) if mt else (1., t)
        if not rot:
            return None
        out.append((s*(-1. if sinal == '−' else 1.)*f, rot))
    return out


def _acoes(project):
    out = {}
    for a in project['actions']:
        out.setdefault(a['case'], {})[a['column']] = a
    return out


def basicas(project: dict):
    """(rótulos permanentes, {rótulo: {pilar: {esforço: valor}}}) pelas características de fator
    unitário; None se não houver a combinação só com as permanentes."""
    acoes = _acoes(project)
    unit = {}
    for c in project['cases']:
        if c['nature'] != 'Característica' or c.get('variante') == 'resist':
            continue
        t = termos(c['id'])
        if t and all(abs(f-1.) < 1e-9 for f, _ in t) and c['id'] in acoes:
            unit.setdefault(frozenset(r for _, r in t), c['id'])
    if not unit:
        return None
    base = min(unit, key=len)
    if any(not base <= k for k in unit):
        return None
    pilares = [c['id'] for c in project['columns']]
    g_id = unit[base]

    def vetor(cid):
        return {p: {k: float(acoes[cid][p][k]) for k in ESFORCOS} for p in pilares if p in acoes[cid]}
    G = vetor(g_id)
    if set(G) != set(pilares):
        return None
    out = {}
    for k, cid in unit.items():
        extra = k - base
        if len(extra) == 1:
            v = vetor(cid)
            if set(v) == set(pilares):
                out[next(iter(extra))] = {p: {e: v[p][e]-G[p][e] for e in ESFORCOS} for p in pilares}
    return base, G, out


def _fatores(case, t, permanentes):
    """Fator único das permanentes (o nome mostra 2 casas: 0,83 → o fator de peso próprio 1/1,2)
    e {rótulo variável: fator}; None se as permanentes tiverem fatores diferentes ou faltarem."""
    fg = {r: f for f, r in t if r in permanentes}
    if set(fg) != set(permanentes) or len({round(f, 6) for f in fg.values()}) != 1:
        return None
    g = next(iter(fg.values()))
    swf = case.get('self_weight_factor')
    if swf is not None and abs(g-swf) <= .006:
        g = swf
    return g, {r: f for f, r in t if r not in permanentes}


def recompor(project: dict) -> dict:
    """Por combinação (sem as variantes): dict(estado='ok'|'divergente'|'nao_verificavel', motivo,
    divergencias=[(pilar, esforço, entrada, esperado)], regra=bool (o critério de N reduziu N),
    n_resist={pilar: N com γ inteiro})."""
    b = basicas(project)
    acoes = _acoes(project)
    out = {}
    for c in project['cases']:
        if c.get('variante') == 'resist':
            continue
        cid = c['id']
        t = termos(cid)
        if b is None:
            out[cid] = dict(estado='nao_verificavel', motivo='sem a combinação característica só com as '
                            'permanentes (fatores unitários) para decompor as ações básicas')
            continue
        permanentes, G, V = b
        if t is None:
            out[cid] = dict(estado='nao_verificavel', motivo='nome sem os fatores das ações')
            continue
        fat = _fatores(c, t, permanentes)
        if fat is None:
            out[cid] = dict(estado='nao_verificavel', motivo='permanentes ausentes ou com fatores diferentes')
            continue
        g, fv = fat
        faltam = [r for r in fv if r not in V]
        if faltam:
            out[cid] = dict(estado='nao_verificavel', motivo='sem a característica unitária de ' + ', '.join(faltam))
            continue
        regra_n = c.get('finalidade') in ('favoravel', 'deslizamento')
        div, aplicou, n_resist = [], False, {}
        for p, gp in G.items():
            ent = acoes.get(cid, {}).get(p)
            if ent is None:
                div.append((p, 'N', None, None))
                continue
            esp = {e: g*gp[e] + sum(f*V[r][p][e] for r, f in fv.items()) for e in ESFORCOS}
            n_estab = g*gp['N'] + sum((1. if regra_n and f*V[r][p]['N'] > 0 else f)*V[r][p]['N']
                                      for r, f in fv.items())
            n_ent = float(ent['N'])
            n_resist[p] = n_ent + esp['N'] - n_estab
            for e in ESFORCOS[1:]:
                if abs(float(ent[e])-esp[e]) > tolerancia(esp[e]):
                    div.append((p, e, float(ent[e]), esp[e]))
            lo, hi = sorted((n_estab, esp['N']))
            if not (lo - tolerancia(lo) <= n_ent <= hi + tolerancia(hi)):
                div.append((p, 'N', n_ent, n_estab if regra_n else esp['N']))
            if regra_n and abs(esp['N']-n_ent) > tolerancia(esp['N']):
                aplicou = True
        out[cid] = dict(estado='divergente' if div else 'ok', divergencias=div, regra=aplicou and not div,
                        n_resist=n_resist)
    return out


def expandir(project: dict):
    """Projeto com as variantes «(N resist.)» das combinações favoráveis em que o critério de N
    reduziu N (cópia; o original não muda) e a lista das variantes [dict(case, actions)]."""
    rec = recompor(project)
    alvos = [c for c in project['cases'] if c.get('finalidade') == 'favoravel' and c['nature'] == 'De cálculo'
             and (rec.get(c['id']) or {}).get('regra')]
    if not alvos:
        return project, []
    p = copy.deepcopy(project)
    variantes = []
    casos = []
    for c in p['cases']:
        casos.append(c)
        if any(c['id'] == a['id'] for a in alvos):
            c['variante'] = 'estab'
            n_r = rec[c['id']]['n_resist']
            gemea = dict(c, id=c['id'] + SUFIXO_RESIST, variante='resist', de=c['id'],
                         source=(f'Variante de «{c["id"]}» com N = N_G + γ·N_V (N solicitante, verificações '
                                 'de resistência); H e M iguais. ' + c.get('source', ''))[:1000])
            acoes = [dict(a, case=gemea['id'], N=n_r.get(a['column'], a['N']))
                     for a in p['actions'] if a['case'] == c['id']]
            casos.append(gemea)
            variantes.append(dict(case=gemea, actions=acoes))
    p['cases'] = casos
    p['actions'] = p['actions'] + [a for v in variantes for a in v['actions']]
    return p, variantes


def com_variantes(project: dict, analysis: dict | None) -> dict:
    """O projeto como a análise o viu: com as variantes «(N resist.)» (para o memorial e a auditoria
    acharem os casos e esforços dos resultados). Sem variantes, o próprio projeto."""
    variantes = (analysis or {}).get('variantes') or []
    if not variantes or any(c.get('variante') == 'resist' for c in project['cases']):
        return project
    p = dict(project)
    ids = {v['case']['de'] for v in variantes}
    casos = []
    for c in project['cases']:
        casos.append(dict(c, variante='estab') if c['id'] in ids else c)
        casos += [copy.deepcopy(v['case']) for v in variantes if v['case']['de'] == c['id']]
    p['cases'] = casos
    p['actions'] = list(project['actions']) + [copy.deepcopy(a) for v in variantes for a in v['actions']]
    return p


# «critério conservador do programa»: texto das combinações geradas antes da 1.1.1 (projetos salvos)
MARCAS_GERADAS = ("5.1.7.2", "PORLID", "critério conservador do programa", "G e Q separados")


def geradas_pelo_programa(project: dict) -> bool:
    """As combinações vieram de ``combinacoes.gerar`` (casos do PORLID), pela origem registrada."""
    return any(m in (c.get("source") or "") for c in project["cases"] for m in MARCAS_GERADAS)
