"""Unidades de exibição (item 8.78, pedido do Eng. Rodrigo em 2026-11-04: "mantenha como padrão as unidades em tf") — cálculo
puro, sem Streamlit.

O cálculo inteiro continua em kN, m, kPa (CLAUDE.md); a conversão é só na tela, nas figuras e nas saídas. Sistemas:
'tf' (padrão) e 'kN'. 1 tf = 1000 kgf = 9,80665 kN — o quilograma-força é definido pela gravidade padrão gn = 9,80665 m/s²
(3ª CGPM, 1901; ISO 80000-4:2019, item 4-9 e Anexo; NBR ISO 80000-4). Todas as grandezas desta tabela têm a força na
primeira potência, então o fator é o mesmo: valor em tf... = valor em kN... / 9,80665. Resistências dos materiais (fck,
fyk, E em MPa) e o módulo E do solo (MPa) não mudam.
"""
KN_POR_TF = 9.80665
SISTEMAS = ('tf', 'kN')
PADRAO = 'tf'

# grandeza → (unidade em kN, unidade em tf)
GRANDEZAS = {
    'forca': ('kN', 'tf'),
    'forca_m': ('kN/m', 'tf/m'),
    'forca_m_m': ('kN/m/m', 'tf/m/m'),          # rigidez de apoio por metro de cortina
    'momento': ('kN·m', 'tf·m'),
    'momento_m': ('kN·m/m', 'tf·m/m'),
    'pressao': ('kPa', 'kPa'),                  # pedido de 05/11/2026: pressões sempre em kPa (forças em tf)
    'peso_especifico': ('kN/m³', 'tf/m³'),
    'gradiente': ('kPa/m', 'kPa/m'),            # pressão por metro (k_min da MEFP), em kPa como as pressões
    'rigidez': ('kN/m³', 'tf/m³'),              # módulo de reação (nh, kh)
    'forca_estaca': ('kN/estaca', 'tf/estaca'),
    'momento_estaca': ('kN·m/estaca', 'tf·m/estaca'),
    'EI': ('kN·m²', 'tf·m²'),
    'mola': ('kN/m²', 'tf/m²'),                 # mola por metro de estaca, k = kh·D (item 8.78b)
}


def sistema(project) -> str:
    """Sistema de unidades do projeto: 'tf' (padrão, também nos arquivos sem a chave) ou 'kN'."""
    s = (project or {}).get('unidades') or PADRAO
    return s if s in SISTEMAS else PADRAO


def fator(sis: str) -> float:
    """Valor na tela = valor no cálculo × fator."""
    return 1. / KN_POR_TF if sis == 'tf' else 1.


# pedido do Eng. Rodrigo (05/11/2026): "os resultados de forças devem ser sempre em tf, exceto pressão, que pode manter em kPa"
EM_KPA = frozenset(('pressao', 'gradiente'))


def fator_g(grandeza: str, sis: str) -> float:
    """Fator da grandeza: as pressões ficam em kPa nos dois sistemas."""
    return 1. if grandeza in EM_KPA else fator(sis)


def para_tela(v, grandeza: str, sis: str):
    """kN... → sistema da tela (None passa)."""
    if grandeza not in GRANDEZAS:
        raise KeyError(grandeza)
    return None if v is None else v * fator_g(grandeza, sis)


def do_usuario(v, grandeza: str, sis: str):
    """Sistema da tela → kN... (None passa)."""
    if grandeza not in GRANDEZAS:
        raise KeyError(grandeza)
    return None if v is None else v / fator_g(grandeza, sis)


def unidade(grandeza: str, sis: str) -> str:
    kn, tf = GRANDEZAS[grandeza]
    return tf if sis == 'tf' else kn


def trocar_unidade(texto: str, grandeza: str, sis: str) -> str:
    """Troca no rótulo a unidade em kN da grandeza pela do sistema (ex. "c' (kPa)" → "c' (tf/m²)")."""
    kn = GRANDEZAS[grandeza][0]
    return texto.replace(kn, unidade(grandeza, sis)) if sis == 'tf' and grandeza not in EM_KPA else texto


# ---------------------------------------------------------------- sistema da execução atual (figuras e textos da tela)
# As figuras recebem o trecho, não o projeto: o sistema da tela vale para a execução (uma por sessão do Streamlit, cada
# uma na sua thread), definido no início de cada execução do app (`app.py`) a partir do projeto aberto.
import contextvars as _cv

_ATUAL = _cv.ContextVar('murocalc_unidades', default=None)


def definir(sis: str | None) -> None:
    _ATUAL.set(sis if sis in SISTEMAS else None)


def atual() -> str:
    return _ATUAL.get() or PADRAO


def v(valor, grandeza: str):
    """Valor do cálculo (kN...) no sistema atual."""
    return para_tela(valor, grandeza, atual())


def u(grandeza: str) -> str:
    """Unidade da grandeza no sistema atual."""
    return unidade(grandeza, atual())


def casas(c: int) -> int:
    """No tf, uma casa a mais (10 kPa = 1,02 tf/m²)."""
    return c + 1 if atual() == 'tf' else c


# ---------------------------------------------------------------- textos do cálculo (item 8.78b)
# Os textos das verificações e da memória convertem na origem, número a número, com a grandeza. Só quando o app define o
# sistema da execução (`definir`, no `app.py`): chamadas diretas do cálculo (testes, scripts) seguem em kN, como os oráculos.
def atual_texto() -> str:
    return _ATUAL.get() or 'kN'


def vt(valor, grandeza: str):
    """Valor do cálculo (kN...) no sistema dos textos."""
    return para_tela(valor, grandeza, atual_texto())


def ut(grandeza: str) -> str:
    return unidade(grandeza, atual_texto())


def ct(c: int) -> int:
    """No tf, uma casa a mais."""
    return c + 1 if atual_texto() == 'tf' else c


def ctg(c: int, grandeza: str) -> int:
    """Casas nos textos pela grandeza: uma a mais no tf, exceto nas pressões (em kPa nos dois sistemas)."""
    return c if grandeza in EM_KPA else ct(c)


def casas_g(c: int, grandeza: str) -> int:
    """Como `casas`, pela grandeza (pressões em kPa não ganham casa)."""
    return c if grandeza in EM_KPA else casas(c)


def gt(valor, grandeza: str) -> str:
    """Para os textos que usam o formato :g ("5·z kPa"): em kN, o mesmo f'{valor:g}'; em tf, o valor convertido com duas
    casas e vírgula (5 kPa/m → "0,51")."""
    if atual_texto() != 'tf' or grandeza in EM_KPA:
        return f'{valor:g}'
    return f'{para_tela(valor, grandeza, "tf"):.2f}'.replace('.', ',')


# grandeza de cada unidade em kN que aparece nos textos fixos, da mais longa para a mais curta
_UN_FIXO = (('kN·m²/estaca', 'EI_estaca'), ('kN·m/estaca', 'momento_estaca'), ('kN/estaca', 'forca_estaca'),
            ('kN·m/m', 'momento_m'), ('kN/m/m', 'forca_m_m'), ('kN/m³', 'peso_especifico'), ('kN/m²', 'pressao'),
            ('kN·m²', 'EI'), ('kN·m', 'momento'), ('kN/m', 'forca_m'), ('kPa/m', 'gradiente'), ('kPa', 'pressao'),
            ('kN', 'forca'))


def texto_fixo(texto: str) -> str:
    """Texto fixo de explicação (hipótese, nota, aviso) no sistema dos textos: cada "<número> <unidade em kN>" (vírgula
    decimal, ex. "10 kN/m³", "2,5 kPa"; também a faixa "55–82 kPa") vira o número convertido com a unidade do sistema;
    em kN, o texto não muda. Número inteiro ganha duas casas no tf (10 kN/m³ → 1,02 tf/m³); decimal, uma casa a mais."""
    if atual_texto() != 'tf' or not texto:
        return texto
    import re
    alt = '|'.join(re.escape(u) for u, g in _UN_FIXO)
    num = r'\d+(?:\.\d{3})*(?:,\d+)?'

    def conv(t):
        dec = len(t.split(',')[1]) if ',' in t else 0
        c = dec + 1 if dec else 2
        v = float(t.replace('.', '').replace(',', '.')) * fator('tf')
        return f'{v:,.{c}f}'.replace(',', 'X').replace('.', ',').replace('X', '.')

    def troca(m):
        a, sep, b, un = m.group(1), m.group(2), m.group(3), m.group(4)
        g = dict(_UN_FIXO)[un]
        if g in EM_KPA:                     # pressões ficam em kPa (05/11/2026)
            return m.group(0)
        faixa = '' if b is None else f'{sep}{conv(b)}'
        return f"{conv(a)}{faixa} {'tf·m²/estaca' if g == 'EI_estaca' else unidade(g, 'tf')}"
    return re.sub(rf'(?<![\d,.])({num})(?:(\s?[–-]\s?|\s+a\s+)({num}))? ({alt})(?![\w²³/·])', troca, texto)
