"""Fases do muro em L (item 10.1; docs/propostas/10-moldura-geo5.md, D-215, D-216).

Como no GEO5 (fases de construção): geometria, materiais e armadura são do trecho e não mudam; cada fase
guarda só o que muda nela, e o campo `None` herda da fase anterior (ou do trecho, na primeira):

    segment['fases_muro'] = [{nome, h_aterro (m, acima da face inferior da base, como soil.h_soil),
                              beta (graus), q (kPa), na ({enabled, y} | None; y como soil.water_level),
                              situacao ('permanente' | 'transitoria'), fs ({tombamento, deslizamento,
                              capacidade} | None)}]

Lista vazia = uma fase só, igual ao trecho (sem regressão). O cálculo de cada fase é o de sempre
(`estabilidade.verificar_trecho`, `dimensionamento.dimensionar_trecho`) sobre o trecho derivado por
`segmento_fase`; nenhuma fórmula muda aqui.

Aterro parcial: o aterro é lançado de baixo para cima, então a fase com h_aterro < h_solo tem a parte de
BAIXO do perfil de solo (o topo do perfil ainda não foi lançado): o perfil (item 8.66) ou as camadas são
cortados do topo em (h_solo − h_aterro).

Situação transitória (D-216): a NBR 11682 não traz FS reduzido para construção; sem `fs` próprio, a fase
transitória usa os FS dos Critérios (hipótese conservadora). Sem Streamlit.
"""
from __future__ import annotations

import copy

CAMPOS = ('h_aterro', 'beta', 'q', 'na', 'situacao', 'fs')
SITUACOES = ('permanente', 'transitoria')
FASES_MAX = 20
TOL = 1e-6
_FS_CRITERIOS = (('tombamento', 'fs_overturning'), ('deslizamento', 'fs_sliding'), ('capacidade', 'fs_bearing'))


def nova_fase(nome: str) -> dict:
    """Fase nova: tudo herdado (None)."""
    return dict(nome=nome, **{k: None for k in CAMPOS})


def fases(segment: dict) -> list:
    """Fases gravadas do trecho ([] = uma fase igual ao trecho)."""
    return segment.get('fases_muro') or []


def n_fases(segment: dict) -> int:
    return max(len(fases(segment)), 1)


def nome_fase(segment: dict, k: int) -> str:
    fs = fases(segment)
    return fs[k]['nome'] if k < len(fs) else 'Única'


def _do_trecho(segment: dict) -> dict:
    so, cr = segment['soil'], segment['criteria']
    na = so.get('water_level')
    return dict(h_aterro=so['h_soil'], beta=so.get('beta') or 0., q=so.get('q') or 0.,
                na=dict(enabled=na is not None, y=na if na is not None else 0.), situacao='permanente',
                fs={a: cr[b] for a, b in _FS_CRITERIOS})


def origem(segment: dict, k: int, campo: str) -> int | None:
    """Índice da fase de onde vem o valor efetivo do campo na fase k (None = do trecho)."""
    fs = fases(segment)
    for j in range(min(k, len(fs) - 1), -1, -1):
        if fs[j].get(campo) is not None:
            return j
    return None


def valores(segment: dict, k: int) -> dict:
    """Valores efetivos da fase k: o último não-None entre as fases 0..k, senão o do trecho."""
    base, fs = _do_trecho(segment), fases(segment)
    out = {}
    for c in CAMPOS:
        j = origem(segment, k, c)
        out[c] = copy.deepcopy(fs[j][c]) if j is not None else base[c]
    if out['situacao'] == 'permanente':
        out['fs'] = base['fs']             # D-216: FS próprio só na transitória
    return out


def cota_topo_aterro(segment: dict, k: int | None = None) -> float:
    """Cota absoluta (Z global, m) do topo do aterro junto ao fuste na fase k (None = a última, a obra pronta): cota da base +
    h aterro da fase (h_solo e h_aterro medidos da face inferior da base, como `base_level`)."""
    k = n_fases(segment) - 1 if k is None else k
    return float(segment['base_level']) + float(valores(segment, k)['h_aterro'])


def cota_topo_frente(segment: dict) -> float | None:
    """Cota absoluta (Z global, m) do topo do solo à frente da ponta; None sem solo à frente."""
    hf = float(segment['soil'].get('h_front') or 0.)
    return float(segment['base_level']) + hf if hf > 0 else None


def _cortar_topo(lista: list, corte: float) -> list:
    """Tira `corte` (m) do topo de uma lista de camadas {thickness, ...} medida do topo para baixo."""
    return _cortar_topo_n(lista, corte)[0]


def _cortar_topo_n(lista: list, corte: float) -> tuple[list, int]:
    """Como `_cortar_topo`, e quantas camadas do topo saíram inteiras (a tela edita a camada certa do perfil)."""
    out, falta = [dict(k) for k in lista], corte
    while out and falta > TOL:
        t = out[0]['thickness']
        if t <= falta + TOL:
            falta -= t
            out.pop(0)
        else:
            out[0]['thickness'] = round(t - falta, 9)
            falta = 0.
    return out, len(lista) - len(out)


def segmento_fase(segment: dict, k: int) -> dict:
    """Trecho derivado da fase k (cópia), com h_solo, β, q, NA e FS da fase. Sem fases: cópia do trecho."""
    from estructo.fundacoes.cortinas.motor import project as _P             # import tardio: project chama validar_fases
    s = copy.deepcopy(segment)
    s.pop('fases_muro', None)
    if not fases(segment):
        return s
    v, so = valores(segment, k), s['soil']
    corte = so['h_soil'] - v['h_aterro']
    if corte > TOL:
        if so.get('perfil'):
            so['perfil'], s['_perfil_offset'] = _cortar_topo_n(so['perfil'], corte)
        elif so.get('layers'):
            camadas, s['_perfil_offset'] = _cortar_topo_n(so['layers'], corte)
            so['layers'] = camadas if len(camadas) > 1 else []
            if len(camadas) == 1:
                so.update(gamma=camadas[0]['gamma'], phi=camadas[0]['phi'], c=camadas[0].get('c') or 0.)
    so['h_soil'] = v['h_aterro']
    if so.get('perfil') is not None:
        _P._derivar_do_perfil(s, '')
    so['beta'] = v['beta']
    so['q'] = v['q']
    so['water_level'] = v['na']['y'] if v['na'] and v['na'].get('enabled') else None
    s['criteria'] = dict(s['criteria'], **{b: v['fs'][a] for a, b in _FS_CRITERIOS})
    s['_fase_muro'] = k
    return s


def validar_fases(segment: dict, w: str = '') -> None:
    """Regras das fases do muro em L (chamada por project._validate_segment, só no L-INT/L-EXT)."""
    from estructo.fundacoes.cortinas.motor import project as _P
    fs = segment.get('fases_muro')
    if fs is None:
        return
    if not isinstance(fs, list):
        raise ValueError(f'{w}fases: lista.')
    if len(fs) > FASES_MAX:
        raise ValueError(f'{w}no máximo {FASES_MAX} fases.')
    nomes = []
    H = segment['section']['wall_height']
    for j, f in enumerate(fs):
        if not isinstance(f, dict):
            raise ValueError(f'{w}fase {j + 1}: objeto obrigatório.')
        for c in CAMPOS:
            f.setdefault(c, None)
        wf = f'{w}fase {j + 1}: '
        if not isinstance(f.get('nome'), str) or not f['nome'].strip():
            raise ValueError(f'{wf}nome obrigatório.')
        nomes.append(f['nome'].strip())
        if f['h_aterro'] is not None:
            _P.number(f, 'h_aterro', where=wf)
            if not 0. < f['h_aterro'] <= H + TOL:
                raise ValueError(f'{wf}altura do aterro entre 0 e a altura do muro.')
        if f['beta'] is not None:
            _P.number(f, 'beta', where=wf)
        if f['q'] is not None:
            _P.number(f, 'q', where=wf)
            if f['q'] < 0:
                raise ValueError(f'{wf}sobrecarga não pode ser negativa.')
        if f['na'] is not None:
            if not isinstance(f['na'], dict) or not isinstance(f['na'].get('enabled'), bool):
                raise ValueError(f"{wf}nível d'água: {{enabled, y}}.")
            _P.number(f['na'], 'y', 0, where=wf + "nível d'água: ")
        if f['situacao'] is not None and f['situacao'] not in SITUACOES:
            raise ValueError(f'{wf}situação de projeto: permanente ou transitória.')
        if f['fs'] is not None:
            if not isinstance(f['fs'], dict):
                raise ValueError(f'{wf}FS: objeto.')
            for a, _ in _FS_CRITERIOS:
                _P.number(f['fs'], a, 0, True, wf + 'FS: ')
    if len(set(nomes)) != len(nomes):
        raise ValueError(f'{w}o nome de cada fase tem de ser único.')
    for j in range(len(fs)):
        v = valores(segment, j)
        if v['na'] and v['na'].get('enabled') and v['na']['y'] > v['h_aterro'] + TOL:
            raise ValueError(f"{w}fase {j + 1}: o nível d'água não pode ficar acima do aterro da fase.")
        if v['na'] and v['na'].get('enabled') and segment['soil'].get('gamma_sat') is None and not segment['soil'].get('layers') \
                and not segment['soil'].get('perfil'):
            raise ValueError(f"{w}fase {j + 1}: com nível d'água, informe γsat.")
