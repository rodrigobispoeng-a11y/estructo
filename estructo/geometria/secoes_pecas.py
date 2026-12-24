"""Seções das vigas pré-moldadas (PRE.4b, D-2787): I, T, L e calha, e o recorte do dente na ponta. Sem Qt.

Coordenadas (u, v) em m, dentro da caixa b × h da viga: v do fundo para cima e u da direita para a esquerda de quem olha
do início para o fim da viga (a normal à esquerda do eixo, como em `solidos.deslocamento_do_centroide`). A largura b é
sempre a da mesa mais larga; área, centroide e inércia saem de `secoes.propriedades_poligono`.
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.geometria.secoes import SecaoInvalida

RETANGULAR, I, T, T_INVERTIDO, L, L_INVERTIDO, CALHA = FORMAS = (
    "Retangular", "I", "T", "T invertido", "L", "L invertido", "Calha")
DIREITA, ESQUERDA = LADOS = ("Direita", "Esquerda")
# medidas que cada forma usa (os campos `peca_…` da viga, sem o prefixo)
MEDIDAS = {
    RETANGULAR: (),
    I: ("alma", "bs", "hs", "ms", "bi", "hi", "mi", "macico"),
    T: ("alma", "hs", "ms"),
    T_INVERTIDO: ("alma", "hi"),
    L: ("alma", "hs", "ms", "lado"),
    L_INVERTIDO: ("alma", "hi", "lado"),
    CALHA: ("alma", "hi"),
}
TOL = 1e-6


@dataclass(frozen=True)
class SecaoPeca:
    """As medidas da seção, em m. `bs` e `bi` em branco = a largura b. `lado`: onde fica a aba do L."""
    forma: str = RETANGULAR
    alma: float = 0.12              # espessura da alma; na calha, a de cada parede
    bs: float | None = None         # mesa de cima
    hs: float = 0.10
    ms: float = 0.05                # altura da mísula, da mesa até a alma
    bi: float | None = None         # mesa de baixo; na calha, `hi` é a espessura do fundo
    hi: float = 0.10
    mi: float = 0.05
    macico: float = 0.0             # só no I: comprimento em que a alma é engrossada, em cada ponta
    lado: str = DIREITA


def da_viga(viga) -> SecaoPeca:
    return SecaoPeca(getattr(viga, "secao_peca", RETANGULAR), viga.peca_alma, viga.peca_bs, viga.peca_hs, viga.peca_ms,
                     viga.peca_bi, viga.peca_hi, viga.peca_mi, viga.peca_macico, viga.peca_lado)


def contorno(sec: SecaoPeca, b: float, h: float, ponta: bool = False) -> tuple[tuple[float, float], ...]:
    """Os vértices da seção na caixa b × h, no sentido anti-horário. `ponta`: a seção cheia da extremidade, em que a alma
    do I tem a largura da mesa mais estreita e a calha é maciça."""
    validar(sec, b, h)
    if sec.forma == RETANGULAR or (ponta and sec.forma == CALHA):
        return ((0.0, 0.0), (b, 0.0), (b, h), (0.0, h))
    a = sec.alma
    if sec.forma == CALHA:
        return ((0.0, 0.0), (b, 0.0), (b, h), (b - a, h), (b - a, sec.hi), (a, sec.hi), (a, h), (0.0, h))
    bs, hs, ms = _mesas(sec, b)[0]
    bi, hi, mi = _mesas(sec, b)[1]
    if ponta and sec.forma == I:
        a = min(bs, bi)
    if sec.forma in (L, L_INVERTIDO):
        # a aba do lado direito fica em u menor: a alma encosta na esquerda
        faixas = [(b - x, b) if sec.lado == DIREITA else (0.0, x) for x in (bi, a, bs)]
    else:
        faixas = [((b - x) / 2, (b + x) / 2) for x in (bi, a, bs)]
    lados = []
    for k in (0, 1):
        baixo, alma, cima = (f[k] for f in faixas)
        lados.append([(baixo, 0.0), (baixo, hi), (alma, hi + (mi if abs(baixo - alma) > TOL else 0.0)),
                      (alma, h - hs - (ms if abs(cima - alma) > TOL else 0.0)), (cima, h - hs), (cima, h)])
    return _limpo(lados[1] + lados[0][::-1])


def _mesas(sec: SecaoPeca, b: float) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """(largura, espessura, mísula) da mesa de cima e da de baixo; sem mesa, a largura da alma e zero."""
    nada = (sec.alma, 0.0, 0.0)
    if sec.forma == I:
        return (sec.bs or b, sec.hs, sec.ms), (sec.bi or b, sec.hi, sec.mi)
    if sec.forma in (T, L):
        return (b, sec.hs, sec.ms), nada
    return nada, (b, sec.hi, 0.0)


def validar(sec: SecaoPeca, b: float, h: float) -> None:
    """`SecaoInvalida` com o campo quando as medidas não cabem em b × h."""
    if sec.forma not in FORMAS:
        raise SecaoInvalida(f"forma desconhecida: {sec.forma}", "forma")
    if sec.forma == RETANGULAR:
        return
    usa = MEDIDAS[sec.forma]
    for campo, nome in (("alma", "a espessura da alma"), ("hs", "a espessura da mesa superior"),
                        ("hi", "a espessura do fundo" if sec.forma == CALHA else "a espessura da mesa inferior"),
                        ("bs", "a largura da mesa superior"), ("bi", "a largura da mesa inferior")):
        valor = getattr(sec, campo)
        if campo in usa and not (valor is None and campo in ("bs", "bi")) and not (valor or 0.0) > 0.0:
            raise SecaoInvalida(f"{nome} deve ser maior que zero", campo)
    if min(sec.ms, sec.mi, sec.macico) < 0.0:
        raise SecaoInvalida("as mísulas e a alma engrossada não podem ser negativas", "ms")
    if "lado" in usa and sec.lado not in LADOS:
        raise SecaoInvalida(f"lado desconhecido: {sec.lado}", "lado")
    if sec.forma == CALHA:
        if 2 * sec.alma >= b - TOL:
            raise SecaoInvalida("as duas paredes não cabem na largura da viga", "alma")
        if sec.hi >= h - TOL:
            raise SecaoInvalida("o fundo é mais alto que a viga", "hi")
        return
    (bs, hs, ms), (bi, hi, mi) = _mesas(sec, b)
    if max(bs, bi) > b + TOL or max(bs, bi) < b - TOL:
        raise SecaoInvalida("a mesa mais larga deve ter a largura da viga", "bs")
    if sec.alma >= (min(bs, bi) if sec.forma == I else b) - TOL:
        raise SecaoInvalida("a alma deve ser mais estreita que a mesa", "alma")
    if hs + ms + hi + mi >= h - TOL:
        raise SecaoInvalida("as mesas e as mísulas não cabem na altura da viga", "hs" if hs else "hi")


def altura_da_capa(viga) -> float:
    """m, do concreto moldado no local sobre a peça: da face de cima dela ao topo da mesa (D-2788)."""
    return max(float(getattr(viga, "capa_alma_h", None) or 0.0), float(getattr(viga, "capa_h", 0.0)))


def acima_de(pontos, v: float) -> tuple[tuple[float, float], ...]:
    """A parte da seção acima de `v`: o dente que sobra do rebaixo na ponta (Sutherland-Hodgman, um semiplano)."""
    saida = []
    for (u0, v0), (u1, v1) in zip(pontos, (*pontos[1:], pontos[0])):
        if v0 >= v - TOL:
            saida.append((u0, v0))
        if (v0 - v) * (v1 - v) < -TOL * TOL:
            saida.append((u0 + (u1 - u0) * (v - v0) / (v1 - v0), v))
    return _limpo(saida)


def area(pontos) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pontos, (*pontos[1:], pontos[0])))) / 2


def _limpo(pontos) -> tuple[tuple[float, float], ...]:
    """Sem pontos repetidos nem alinhados."""
    pts = [p for k, p in enumerate(pontos) if max(abs(p[0] - pontos[k - 1][0]), abs(p[1] - pontos[k - 1][1])) > TOL]
    return tuple(q for p, q, r in zip([pts[-1], *pts], pts, [*pts[1:], pts[0]])
                 if abs((q[0] - p[0]) * (r[1] - q[1]) - (q[1] - p[1]) * (r[0] - q[0])) > TOL * TOL)
