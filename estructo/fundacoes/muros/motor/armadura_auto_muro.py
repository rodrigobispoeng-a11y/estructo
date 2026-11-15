"""Armadura automática do muro em L (item 8.59): pré-dimensionamento a cada edição, edição livre com aviso.

Cada posição de `reinforcement` (fuste face do aterro e face livre, base face superior e inferior, distribuição) tem o estado em
`segment['armadura_auto'][posição]`: True = automática, False = informada pelo usuário. Só as automáticas são escolhidas aqui; as
informadas ficam como estão e, se ficarem abaixo da necessária, `faltas` devolve o aviso. Nada bloqueia o cálculo.

Escolha (decisão do Eng. Rodrigo de 03/11/2026, limites a confirmar em D-192):
1. Candidatas: bitolas e regras de `predimensionamento.candidatos_barra` (Ø ≤ h/8, NBR 6118:2026, 20.1; s ≤ mín(20 cm; 2h),
   20.1; distribuição com Ø ≤ Ø da principal e s ≤ 25 cm, D-37), com os espaçamentos padronizados ESPACAMENTOS, para as faces
   ligadas se alinharem. A necessária de cada posição é a maior As,nec das verificações que ela resolve (`predimensionamento._ALVOS`).
2. Solução de menor peso: em cada grupo, a menor área que atende.
3. Solução homogênea: o menor conjunto de configurações (Ø, s) que serve todos os grupos automáticos do projeto, cada grupo com
   no máximo EXCESSO_GRUPO acima da sua necessária (ou com a sua menor opção, se já passar disso). Entre os conjuntos do mesmo
   tamanho: menos bitolas, mais pares fuste face do aterro e base face superior com o mesmo espaçamento (barras ligadas
   alinhadas), menor peso. Só vale se o peso total ficar até EXCESSO_GLOBAL acima do menor; senão, mais uma configuração.
4. A escolha é refeita com a necessária da nova armadura (o d muda com o Ø), até três vezes.

Peso: aço das posições automáticas, As × comprimento da peça × comprimento do trecho × 7850 kg/m³ (fuste: h do muro; base: B;
distribuição: os dois), sem ganchos nem traspasses — serve para comparar soluções, não é o quantitativo."""
from __future__ import annotations

import copy
import itertools
import math

from estructo.fundacoes.muros.motor import dimensionamento as _D
from estructo.fundacoes.muros.motor import predimensionamento as PD
from estructo.fundacoes.muros.motor.armadura import area_por_metro

GRUPOS = ('stem_soil', 'stem_free', 'base_top', 'base_bottom', 'distribution')
PRINCIPAIS = GRUPOS[:4]
ESPACAMENTOS = (.10, .125, .15, .20)       # m: padronizados, múltiplos entre si quando possível (D-192)
EXCESSO_GRUPO = .10                        # área até 10 % acima da necessária, por grupo, para homogeneizar (D-192)
EXCESSO_GLOBAL = .05                       # peso total até 5 % acima do menor (D-192)
MAX_CONFIGS = 4                            # busca exaustiva até 4 configurações; acima, a de menor peso
RHO_ACO = 7850.                            # kg/m³
TOL = 1e-9


def estados(seg: dict) -> dict:
    """{posição: True (automática) | False (informada)}; ausente = informada. Só as cinco posições do muro."""
    a = seg.get('armadura_auto') or {}
    return {p: bool(a.get(p, False)) for p in GRUPOS}


def estados_estribo(seg: dict) -> bool:
    """Item 8.60: o estribo do bloco é automático (e há estacas)?"""
    return bool((seg.get('armadura_auto') or {}).get('bloco_estribo')) and (seg.get('foundation') or {}).get('type') == 'piles'


def e_muro(seg: dict) -> bool:
    return seg.get('typology') != 'CORTINA'


def _necessarias(seg: dict) -> dict:
    """{posição: As,nec (m²/m)} pela maior As,nec das verificações que a posição resolve, com a armadura atual."""
    dim = _dimensionar(seg)
    out = {}
    for p in GRUPOS:
        elementos, nomes = PD._ALVOS[p]
        nec = [c['As_nec'] for c in PD._sel(dim['checks'], elementos, nomes) if c.get('As_nec') is not None]
        out[p] = max(nec) if nec else 0.
    return out


def _comprimento(seg: dict, p: str) -> float:
    sec = seg['section']
    if p.startswith('stem'):
        return float(sec['wall_height'])
    if p.startswith('base'):
        return float(sec['B'])
    return float(sec['wall_height']) + float(sec['B'])


def _candidatas(seg: dict, p: str) -> list[tuple]:
    """(Ø mm, s m, As m²/m) válidas pela regra de detalhamento, só nos espaçamentos padronizados."""
    lst = PD._lista_posicao(p, seg)
    out = sorted({(c['diameter'], round(c['spacing'], 4), c['As']) for c in lst if any(abs(c['spacing'] - s) < 1e-6 for s in ESPACAMENTOS)},
                 key=lambda c: (c[2], -c[1], c[0]))
    return out


def _peso(seg_ou_L, As: float) -> float:
    return As * seg_ou_L * RHO_ACO


def escolher(grupos: list[dict]) -> dict:
    """Escolha para os grupos [{id, nec (m²/m), cands [(Ø, s, As)], L (m), par (id do grupo ligado ou None)}].
    Devolve {escolha: {id: (Ø, s)}, peso, peso_min, sem_opcao: [id], configs: [(Ø, s)]}."""
    sem, viaveis = [], {}
    for g in grupos:
        v = [c for c in g['cands'] if c[2] >= g['nec'] - TOL]
        if not v:
            sem.append(g['id'])
            v = g['cands'][-1:]                     # a maior área possível; a espessura fica para `espessura_necessaria`
        viaveis[g['id']] = v
    por_id = {g['id']: g for g in grupos}
    minimo = {i: v[0] for i, v in viaveis.items()}
    peso_min = sum(_peso(por_id[i]['L'], c[2]) for i, c in minimo.items())
    aceitas = {}
    for i, v in viaveis.items():
        teto = max(por_id[i]['nec'] * (1. + EXCESSO_GRUPO), v[0][2])
        aceitas[i] = [c for c in v if c[2] <= teto + TOL]
    universo = sorted({(c[0], c[1]) for v in aceitas.values() for c in v})
    limite = peso_min * (1. + EXCESSO_GLOBAL) + TOL

    def peso_de(esc):
        return sum(_peso(por_id[i]['L'], c[2]) for i, c in esc.items())

    def chave_de(esc):
        usados = {(c[0], c[1]) for c in esc.values()}
        ligados = sum(1 for i, g in por_id.items() if g.get('par') in esc and esc[i][1] == esc[g['par']][1])
        return (len(usados), len({c[0] for c in esc.values()}), -ligados, peso_de(esc))
    validas = [minimo]
    # exaustiva nos conjuntos pequenos
    for k in range(1, min(MAX_CONFIGS, len(universo)) + 1):
        if math.comb(len(universo), k) > 20000:
            break
        for conjunto in itertools.combinations(universo, k):
            cj = set(conjunto)
            esc = {}
            for i, v in aceitas.items():
                c = next((c for c in v if (c[0], c[1]) in cj), None)
                if c is None:
                    break
                esc[i] = c
            else:
                if peso_de(esc) <= limite:
                    validas.append(esc)
    # gulosa: a configuração que serve mais grupos ainda sem escolha (empate: bitola já usada, espaçamento do grupo ligado,
    # menor peso por grupo); depois, se o peso passar do limite, os grupos de maior excesso voltam à sua menor opção
    esc, faltam = {}, set(aceitas)
    while faltam:
        melhor = None
        for cfg in universo:
            cob = [i for i in faltam if any((c[0], c[1]) == cfg for c in aceitas[i])]
            if not cob:
                continue
            bit_nova = cfg[0] not in {c[0] for c in esc.values()}
            alinhados = sum(1 for i in cob if (por_id[i].get('par') in esc and esc[por_id[i]['par']][1] == cfg[1])
                            or any(g.get('par') == i and j in esc and esc[j][1] == cfg[1] for j, g in por_id.items()))
            peso_medio = sum(_peso(por_id[i]['L'], next(c for c in aceitas[i] if (c[0], c[1]) == cfg)[2]) for i in cob) / len(cob)
            chave = (-len(cob), bit_nova, -alinhados, peso_medio)
            if melhor is None or chave < melhor[0]:
                melhor = (chave, cfg, cob)
        _, cfg, cob = melhor
        for i in cob:
            esc[i] = next(c for c in aceitas[i] if (c[0], c[1]) == cfg)
            faltam.discard(i)
    for i in sorted(esc, key=lambda i: -_peso(por_id[i]['L'], esc[i][2] - minimo[i][2])):
        if peso_de(esc) <= limite:
            break
        esc[i] = minimo[i]
    validas.append(esc)
    esc = min(validas, key=chave_de)
    return dict(escolha={i: (c[0], c[1]) for i, c in esc.items()}, peso=sum(_peso(por_id[i]['L'], c[2]) for i, c in esc.items()),
                peso_min=peso_min, sem_opcao=sem, configs=sorted({(c[0], c[1]) for c in esc.values()}))


def _comprimento_trecho(project: dict, i: int) -> float:
    """Comprimento do trecho na planta (m); sem alinhamento (cálculo de um trecho só), 1 m."""
    try:
        from estructo.fundacoes.muros.motor.trecho import comprimento_trecho
        return float(comprimento_trecho(project, i))
    except Exception:
        return 1.


_MEMO: dict = {}          # (trecho em JSON, posição, candidata) → atende? (o mesmo trecho não é recalculado entre edições)
MEMO_MAX = 20000


def _falhas_posicao(seg: dict, p: str) -> list[str]:
    """Verificações que a posição resolve (`predimensionamento._ALVOS`) com Não atende, com a armadura do trecho."""
    elementos, nomes = PD._ALVOS[p]
    return [c['verificacao'] for c in PD._sel(_dimensionar(seg)['checks'], elementos, nomes) if c['estado'] == _D.NAO_ATENDE]


def _atende(seg: dict, p: str, cand: tuple) -> bool:
    """A candidata, com o resto do trecho como está, deixa todas as verificações da posição sem Não atende? Confere o estado e não
    só a As,nec: seção insuficiente, x/d, fissuração, detalhamento e ancoragem também (revisão do 8.59)."""
    import json
    chave = (json.dumps(seg, sort_keys=True, default=str), p, cand[:2], _D.ficha_esforcos())   # P.6c9b: esforços de fora
    if chave not in _MEMO:
        if len(_MEMO) > MEMO_MAX:
            _MEMO.clear()
        antes = seg['reinforcement'][p]
        seg['reinforcement'][p] = dict(diameter=float(cand[0]), spacing=float(cand[1]))
        try:
            _MEMO[chave] = not _falhas_posicao(seg, p)
        finally:
            seg['reinforcement'][p] = antes
    return _MEMO[chave]


def _viaveis(seg: dict, p: str, nec: float) -> list[tuple]:
    """Candidatas que atendem, em ordem de área: a primeira que atende e as que ficam até EXCESSO_GRUPO acima dela (as que a
    homogeneização pode usar). Lista vazia: nenhuma barra resolve a posição."""
    out, teto = [], None
    for c in _candidatas(seg, p):
        if c[2] < .9 * nec:                      # atalho: bem abaixo da As,nec não atende
            continue
        if teto is not None and c[2] > teto + TOL:
            break
        if _atende(seg, p, c):
            out.append(c)
            if teto is None:
                teto = c[2] * (1. + EXCESSO_GRUPO)
    return out


def _grupos(project: dict, idx: list[int], posicoes: tuple) -> tuple[list[dict], dict]:
    out, sem = [], {}
    for i in idx:
        seg = project['segments'][i]
        Lt = _comprimento_trecho(project, i)
        auto = estados(seg)
        nec = _necessarias(seg)
        for p in posicoes:
            if not auto[p]:
                continue
            todas = _candidatas(seg, p)
            if not todas:
                continue
            ok = _viaveis(seg, p, nec[p])
            if not ok:                            # nenhuma barra resolve: a maior, e o motivo para a espessura
                maior = todas[-1]
                antes = seg['reinforcement'][p]
                seg['reinforcement'][p] = dict(diameter=float(maior[0]), spacing=float(maior[1]))
                sem[(i, p)] = _falhas_posicao(seg, p)
                seg['reinforcement'][p] = antes
                ok = [maior]
            out.append(dict(id=(i, p), nec=ok[0][2], cands=ok, L=_comprimento(seg, p) * Lt,
                            par=(i, 'base_top') if p == 'stem_soil' else None))
    return out, sem


# ---------------------------------------------------------------- estribo do bloco sobre estacas (item 8.60, D-193)
BITOLAS_ESTRIBO = (6.3, 8., 10., 12.5)    # sem o Ø5: é CA-60 na NBR 7480, e o bloco é verificado com o fyk do projeto


def _vigas(seg: dict) -> list[dict]:
    dim = _dimensionar(seg)
    return ((dim.get('elementos') or {}).get('bloco') or {}).get('longitudinal') or []


def _estribo_viavel(seg: dict, vigas: list, cand: tuple) -> bool:
    """(Ø, s, ramos) atende às duas linhas pelo modelo I (`bloco_estacas.verificar_estribos`), com o d de cada viga corrigido
    pelo Ø do estribo candidato. Linha com VSd ≤ VRd1 não pede estribo; viga-parede não admite o modelo I."""
    from estructo.fundacoes.muros.motor import bloco_estacas as BE
    phi, s, n = cand
    m, sec = seg['materials'], seg['section']
    if not BE.estribo_cabe(sec['B'], sec['base_height'], m['cover_soil'], phi, n, m['fyk']):
        return False
    fe0 = BE.estribo_bloco(seg['reinforcement'])['diameter'] / 1000.
    xs = BE.pernas_estribo(sec['B'], m['cover_soil'], phi / 1000., n)
    st = (xs[-1] - xs[0]) / (n - 1)
    xm = next((v['b'] for v in vigas if v.get('linha') == 'frente'), sec['B'] / 2.)
    for v in vigas:
        d = v['d'] + fe0 - phi / 1000.
        # D-218: o cortante de cálculo na seção a d/2 da face da estaca (17.4.1.2.1), com o d deste Ø
        V_calc, V_face = BE.cortante_calculo(v['V'], v['q'], seg['foundation']['piles']['diameter'], d)
        if V_calc <= _vrd1(seg, v, d) + 1e-9:          # VRd1 com o d deste Ø (revisão: senão alterna a cada edição)
            continue
        if v.get('viga_parede'):
            return False
        na_faixa = sum(1 for x in xs if (x <= xm + 1e-9) == (v['linha'] == 'frente'))
        ve = BE.verificar_estribos(V_calc, v['b'], d, m['fck'], m['fyk'], m['gamma_c'], m['gamma_s'], phi, s, na_faixa, st)
        if not ve['ok'] or V_face > ve['VRd2'] + 1e-9:
            return False
    return True


def _vrd1(seg: dict, v: dict, d: float) -> float:
    """VRd1 da viga longitudinal com outro d (as mesmas corridas): 19.4.1, `dimensionamento.vrd1_laje`."""
    m = seg['materials']
    return _D.vrd1_laje(d, max(v.get('As_fornecida_total') or 0., 1e-12), m['fck'], m['gamma_c'], bw=v['b'])['VRd1']


def _peso_estribo(seg: dict, cand: tuple) -> float:
    """Volume de aço dos estribos por metro de muro (m³/m): Asw de um estribo × perímetros (externo e internos) / s. `escolher`
    multiplica pelo comprimento do trecho e por 7850 kg/m³, como faz com As × comprimento nas outras posições."""
    from estructo.fundacoes.muros.motor import bloco_estacas as BE
    phi, s, n = cand
    m, sec = seg['materials'], seg['section']
    xs = BE.pernas_estribo(sec['B'], m['cover_soil'], phi / 1000., n)
    h_util = sec['base_height'] - 2. * m['cover_soil']
    st = (xs[-1] - xs[0]) / (n - 1)
    perim = 2. * (xs[-1] - xs[0]) + 2. * h_util + (n - 2) / 2 * (2. * st + 2. * h_util)
    return math.pi * (phi / 1000.) ** 2 / 4. / s * perim


def _grupos_estribo(project: dict, idx: list[int]) -> tuple[list[dict], dict, dict]:
    """Grupos do estribo do bloco para `escolher`: candidatas (Ø, s, peso por metro), com o menor número de ramos que atende
    para cada Ø e s. Sem linha acima de VRd1: o estribo de antes (Ø e s da distribuição, 2 ramos), fixo."""
    from estructo.fundacoes.muros.motor.trecho import BITOLAS
    out, sem, ramos = [], {}, {}
    for i in idx:
        seg = project['segments'][i]
        if not estados_estribo(seg):
            continue
        # Estructo: só fundação direta (o bloco sobre estacas do app ficou fora da cópia); com estacas, o import falha
        from estructo.fundacoes.muros.motor import bloco_estacas as BE
        vigas = _vigas(seg)
        Lt = _comprimento_trecho(project, i)
        d_ = seg['reinforcement']['distribution']
        fe0 = BE.estribo_bloco(seg['reinforcement'])['diameter'] / 1000.
        if all(v.get('rigido_longitudinal') or v['V'] <= _vrd1(seg, v, v['d'] + fe0 - d_['diameter'] / 1000.) + 1e-9
               for v in vigas):                    # item 8.67: bloco rígido — estribo construtivo, 2 ramos (D-199)
            c = (d_['diameter'], d_['spacing'], 2)        # sem necessidade: o estribo de sempre, com o d dele
            ramos[(i, (c[0], c[1]))] = 2
            out.append(dict(id=(i, 'bloco_estribo'), nec=0., cands=[(c[0], c[1], _peso_estribo(seg, c))], L=Lt, par=None))
            continue
        cands = []
        for phi in BITOLAS_ESTRIBO:
            if phi not in BITOLAS:
                continue
            for s in ESPACAMENTOS:
                n = next((n for n in range(2, RAMOS_MAX_ESTRIBO + 1, 2) if _estribo_viavel(seg, vigas, (phi, s, n))), None)
                if n is not None:
                    ramos[(i, (phi, s))] = n
                    cands.append((phi, s, _peso_estribo(seg, (phi, s, n))))
        cands.sort(key=lambda c: (c[2], -c[1], c[0]))
        if not cands:                 # nenhum resolve (viga-parede, VSd > VRd2, não cabe): o estribo de sempre, e o aviso
            c = (d_['diameter'], d_['spacing'], 2)
            ramos[(i, c[:2])] = 2
            sem[(i, 'bloco_estribo')] = [v['linha'] for v in vigas if v['V'] > v['VRd1'] + 1e-9]
            cands = [(c[0], c[1], _peso_estribo(seg, c))]
        out.append(dict(id=(i, 'bloco_estribo'), nec=cands[0][2], cands=cands, L=Lt, par=None))
    return out, sem, ramos


RAMOS_MAX_ESTRIBO = 16

# desempenho (05/11/2026): dentro de UMA chamada de `aplicar`, o mesmo trecho (mesma JSON) não é dimensionado duas vezes — numa
# edição, os trechos que não mudaram e as barras já testadas saem do cache. O cache nasce e morre com a chamada (nada de
# resultado velho entre edições nem entre testes que trocam constantes do módulo); o resultado é idêntico ao sem cache.
import contextvars as _cv
import json as _json

_CACHE_DIM = _cv.ContextVar('murocalc_cache_dimensionar', default=None)


def _dimensionar(seg: dict) -> dict:
    cache = _CACHE_DIM.get()
    if cache is None:
        return _D.dimensionar_trecho(seg)
    try:
        k = (_json.dumps(seg, sort_keys=True, default=str), _D.ficha_esforcos())   # P.6c9b: esforços de fora
    except (TypeError, ValueError):
        return _D.dimensionar_trecho(seg)
    if k not in cache:
        cache[k] = _D.dimensionar_trecho(seg)
    return cache[k]                 # os usos deste módulo só leem o resultado (sem cópia)


def aplicar(project: dict, trechos: list[int] | None = None) -> tuple[dict, dict]:
    """Cópia do projeto com as posições automáticas escolhidas, e o relatório {peso, peso_min, sem_opcao: [(i, posição)],
    motivos: {(i, posição): [verificações]}, configs}. `trechos`: só esses (None = todos os muros em L). Repete até a escolha não
    mudar (o d e a distribuição dependem das outras posições), no máximo 5 vezes. Sem posição automática, o projeto volta igual."""
    tok = _CACHE_DIM.set({}) if _CACHE_DIM.get() is None else None
    try:
        return _aplicar(project, trechos)
    finally:
        if tok is not None:
            _CACHE_DIM.reset(tok)


def _aplicar(project: dict, trechos: list[int] | None = None) -> tuple[dict, dict]:
    q = copy.deepcopy(project)
    idx = [i for i, s in enumerate(q['segments']) if e_muro(s) and (any(estados(s).values()) or estados_estribo(s)) and (trechos is None or i in trechos)]
    rel = dict(peso=0., peso_min=0., sem_opcao=[], motivos={}, configs=[])
    if not idx:
        return q, rel
    for _ in range(5):
        antes = [copy.deepcopy(q['segments'][i]['reinforcement']) for i in idx]
        g_main, sem_main = _grupos(q, idx, PRINCIPAIS)
        r_main = escolher(g_main)
        for (i, p), (phi, s) in r_main['escolha'].items():
            q['segments'][i]['reinforcement'][p] = dict(diameter=float(phi), spacing=float(s))
        g_dist, sem_dist = _grupos(q, idx, ('distribution',))
        r_dist = escolher(g_dist)
        for (i, p), (phi, s) in r_dist['escolha'].items():
            q['segments'][i]['reinforcement'][p] = dict(diameter=float(phi), spacing=float(s))
        g_est, sem_est, ramos = _grupos_estribo(q, idx)
        r_est = escolher(g_est)
        for (i, p), (phi, s) in r_est['escolha'].items():
            q['segments'][i]['reinforcement']['bloco_estribo'] = dict(diameter=float(phi), spacing=float(s), ramos=int(ramos[(i, (phi, s))]))
        motivos = {**sem_main, **sem_dist, **sem_est}
        rel = dict(peso=r_main['peso'] + r_dist['peso'] + r_est['peso'], peso_min=r_main['peso_min'] + r_dist['peso_min'] + r_est['peso_min'],
                   sem_opcao=sorted(motivos), motivos=motivos, configs=sorted(set(r_main['configs'] + r_dist['configs'] + r_est['configs'])))
        if [q['segments'][i]['reinforcement'] for i in idx] == antes:
            break
    return q, rel


def faltas(seg: dict) -> list[dict]:
    """Posições com As,ef < As,nec, ou com outra verificação da posição em Não atende (fissuração, x/d, seção insuficiente,
    detalhamento, ancoragem): [{posicao, automatica, As_ef, As_nec (cm²/m), texto}]."""
    if not e_muro(seg):
        return []
    dim = _dimensionar(seg)
    auto, out = estados(seg), []
    for p in GRUPOS:
        elementos, nomes = PD._ALVOS[p]
        alvo = PD._sel(dim['checks'], elementos, nomes)
        n = max([c['As_nec'] for c in alvo if c.get('As_nec') is not None], default=0.) * 1e4
        bar = seg['reinforcement'][p]
        ef = area_por_metro(bar['diameter'], bar['spacing'])
        outras = [c['verificacao'] for c in alvo if c['estado'] == _D.NAO_ATENDE]
        if ef < n - 1e-6:
            texto = f"armadura menor que a necessária: As,ef {_cm(ef)} < As,nec {_cm(n)} cm²/m"
        elif outras:
            texto = "não atende: " + "; ".join(dict.fromkeys(outras))
        else:
            continue
        out.append(dict(posicao=p, automatica=auto[p], As_ef=ef, As_nec=n, texto=texto))
    # item 8.60: estribos do bloco abaixo do necessário
    for c in dim['checks']:
        if c['estado'] == _D.NAO_ATENDE and c['verificacao'].startswith('Viga longitudinal') and c['verificacao'].endswith('cortante'):
            txt = (f"estribos menores que os necessários: Asw/s {_cm(c['Asw_s'] * 1e4)} < {_cm(c['Asw_s_nec'] * 1e4)} cm²/m ou espaçamentos acima "
                   "do máximo" if c.get('Asw_s') is not None else "cortante acima do que o bloco resiste (ver Resultados)")
            out.append(dict(posicao='bloco_estribo', automatica=bool((seg.get('armadura_auto') or {}).get('bloco_estribo')), As_ef=None,
                            As_nec=None, texto=f"{c['verificacao'].removeprefix('Viga longitudinal sobre a ')}: {txt}"))
    return out


def _cm(v: float) -> str:
    return f"{v:.2f}".replace('.', ',')


# ---------------------------------------------------------------- quando a armadura não resolve: espessura
ELEMENTO_DIMENSAO = {'fuste': 'fuste', 'ponta': 'base', 'talão': 'base', 'base': 'base'}


def _falhas_elemento(dim: dict, peca: str) -> list:
    """Verificações estruturais da peça em Não atende (todas as do elemento; a ancoragem do fuste na base conta para a base)."""
    alvo = [e for e, p_ in ELEMENTO_DIMENSAO.items() if p_ == peca]
    out = []
    for c in dim['checks']:
        if c['estado'] != _D.NAO_ATENDE:
            continue
        ancoragem = c['verificacao'].startswith('Ancoragem')
        if (peca == 'base' and ancoragem) or (c.get('elemento') in alvo and not (peca == 'fuste' and ancoragem)):
            out.append(c)
    return out


def _com_espessura(seg: dict, peca: str, h: float) -> dict:
    s = copy.deepcopy(seg)
    sec = s['section']
    if peca == 'fuste':
        if sec.get('tapered'):
            sec['t_base'] = h
        else:
            sec['t_top'] = sec['t_base'] = h
    else:
        sec['base_height'] = h
    return s


def espessura_necessaria(seg: dict, peca: str, h_max: float | None = None) -> float | None:
    """Menor espessura (m, a cada 1 cm) do fuste (t na base do fuste) ou da base (h) com que flexão e cortante da peça atendem,
    com a armadura automática refeita para cada espessura e o resto da geometria igual (esforços recalculados com a espessura
    nova). None se nem h_max resolve. Busca por bisseção, supondo que a folga cresce com a espessura."""
    sec = seg['section']
    h0 = float(sec['t_base'] if peca == 'fuste' else sec['base_height'])
    h_max = h_max or max(2. * h0, h0 + .5)

    def atende(h):
        s = _com_espessura(seg, peca, h)
        proj = dict(segments=[dict(s, armadura_auto={p: True for p in GRUPOS})])
        q, _ = aplicar(proj)
        return not _falhas_elemento(_dimensionar(q['segments'][0]), peca)
    if atende(h0):
        return h0
    if not atende(h_max):
        return None
    lo, hi = int(round(h0 * 100)), int(math.ceil(h_max * 100))
    while hi - lo > 1:
        meio = (lo + hi) // 2
        if atende(meio / 100.):
            hi = meio
        else:
            lo = meio
    return hi / 100.
