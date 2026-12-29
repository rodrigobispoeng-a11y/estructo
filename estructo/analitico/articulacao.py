"""AT.1 (14/12/2026, D-2290..2293): «Articular um trecho» do Modelador do TQS no pórtico e na grelha.

No TQS (docs.tqs.com.br, doc. 3778, «Articulação em trecho»), cada trecho de viga pode ter uma articulação no início e
uma no fim, total ou parcial, medida por um fator de 0 (totalmente articulado) a 1 (totalmente engastado), escolhida
pela posição do cursor perto do apoio; ela vai para a grelha e para o pórtico espacial (não para a viga contínua).
No Estructo a vinculação fica em `Viga.articulacoes`; aqui ela vira, na ponta da barra do trecho, para cada restrição:

- fator 1 (ou mais): nada, a ponta continua ligada ao nó;
- fator 0 (ou menos): o grau de liberdade da ponta liberado (condensado no elemento, como as rótulas);
- 0 < f < 1: uma mola em série com a barra, pelo fator de fixidez de Monforton e Wu (J. Struct. Div. ASCE 89 (ST6),
  1963; McGuire, Gallagher e Ziemian, *Matrix Structural Analysis*, 2.ª ed., seção 13.3): f = K/(K + k_b), com k_b a
  rigidez de referência da barra naquele grau de liberdade, logo K = f/(1 − f)·k_b. Na flexão k_b = 3·E·I/L (a mesma
  da D-2010, medida no .RSX do TQS); na torção G·J/L. AT.2 (rodada EST-ART-F05 no TQS V26): com f = 0,5 o pórtico do
  TQS grava K = f/(1 − f)·3·E·I/L com L de eixo a eixo dos apoios e o E·I da barra do pórtico (D-2290 confirmada).

GL locais da ponta (nucleo): 0 ux, 1 uy, 2 uz, 3 rx, 4 ry, 5 rz; a ponta j soma 6. A flexão do TQS é o giro em torno do
y local (flexão vertical, `iy`), a flexão lateral em torno do z local (`iz`), a torção em torno do x local. A translação
é a FORÇA NORMAL (x local): AT.2 (rodada EST-ART-TRA, «FX» do LDF, `BeamRestraint` direção 3 = FZ) mostrou no pórtico
do TQS N = 0 na ponta e nada na cortante; ela não tem fator, só liga e desliga (D-2291 revista): abaixo de 0,5 libera.
"""
from __future__ import annotations

import math
from dataclasses import replace

RESTRICOES = ("flexao", "flexao_lateral", "torcao", "translacao")
NOMES = {"flexao": "Flexão", "flexao_lateral": "Flexão lateral", "torcao": "Torção", "translacao": "Translação"}
LADOS = ("inicio", "fim")
# GL local da ponta i para cada restrição (na ponta j, + 6)
GL_DA_RESTRICAO = {"flexao": 4, "flexao_lateral": 5, "torcao": 3, "translacao": 0}
SJ = "sj"                               # MET.43, em `Viga.articulacoes`: kN·m/rad da ligação de aço; o fator de flexão sai dela
# restrições sem fator no TQS (só ligam e desligam): abaixo de 0,5 liberam, senão nada
SO_LIGA_DESLIGA = ("translacao",)
# distância máxima (m) entre o apoio da articulação e a ponta da barra escolhida (meia largura de pilar largo)
TOLERANCIA_PONTA = 1.0


def _fator(valor) -> float:
    try:
        f = float(valor)
    except (TypeError, ValueError):
        return 1.0
    return 1.0 if math.isnan(f) else min(max(f, 0.0), 1.0)


def fatores(art: dict) -> tuple[float, float, float, float]:
    """Os 4 fatores (flexão, flexão lateral, torção, translação) da articulação, em [0, 1]; o que falta vale 1."""
    return tuple(_fator(art.get(nome, 1.0)) for nome in RESTRICOES)


def articulada(art: dict) -> bool:
    """A articulação muda alguma coisa (algum fator abaixo de 1)."""
    return any(f < 1.0 for f in fatores(art))


def rigidez_de_referencia(restricao: str, e: float, g: float, iy: float, iz: float, jt: float, vao: float) -> float:
    """k_b da restrição na ponta da barra (ver o cabeçalho)."""
    if restricao == "flexao":
        return 3.0 * e * iy / vao
    if restricao == "flexao_lateral":
        return 3.0 * e * iz / vao
    if restricao == "torcao":
        return g * jt / vao
    return 0.0                                # translação: sem mola, só liga e desliga (AT.2, D-2291)


def fator_da_mola(sj: float, e: float, iy: float, vao: float) -> float:
    """MET.43 (D-4490): o fator de flexão que dá na ponta a mola de `sj` kN·m/rad, com a inércia e o vão com que o solver a refaz."""
    return sj / (sj + rigidez_de_referencia("flexao", e, 0.0, iy, 0.0, 0.0, vao))


def molas_e_liberacoes(art: tuple, ponta_j: bool, e: float, g: float, iy: float, iz: float,
                       jt: float) -> tuple[set[int], list[tuple[int, float]]]:
    """De `BarraAnalitica.articulacao_i/j` = (f_flexão, f_lateral, f_torção, f_translação, vão): os GL locais
    liberados e as molas (GL local, K em kN/m ou kN·m/rad) da ponta."""
    libs: set[int] = set()
    molas: list[tuple[int, float]] = []
    if len(art) < 5 or not art[4] or art[4] <= 0.0:
        return libs, molas
    vao = float(art[4])
    base = 6 if ponta_j else 0
    for nome, f in zip(RESTRICOES, art[:4]):
        gl = base + GL_DA_RESTRICAO[nome]
        if nome in SO_LIGA_DESLIGA:
            f = 0.0 if f < 0.5 else 1.0
        if f >= 1.0:
            continue
        if f <= 0.0:
            libs.add(gl)
            continue
        kb = rigidez_de_referencia(nome, e, g, iy, iz, jt, vao)
        if kb > 0.0:
            molas.append((gl, f / (1.0 - f) * kb))
    return libs, molas


SOLTA = (True,) * 6                     # os 6 GL da ponta liberados: a barra não trabalha


def barra_no_caso_articulado(b, ate_o_pilar: bool = False):
    """PRE.6a (ADR-0022): a barra como fica nos casos articulados (peso próprio): a ponta marcada (`rotula_caso_*`) gira
    livre na flexão vertical, sem a mola, a fixidez nem o momento imposto dos outros casos. PRE.6j (D-2975): a ponta com
    `liberacoes_caso_*` fica com essas liberações; com `ate_o_pilar`, não: a viga continua até o pilar, articulada nele."""
    campos: dict = {}
    for p in ("i", "j"):
        if no_caso := getattr(b, f"liberacoes_caso_{p}"):
            campos[f"liberacoes_caso_{p}"] = ()
            if not ate_o_pilar:
                campos.update({f"liberacoes_{p}": no_caso, f"fixidez_{p}": (), f"momento_imposto_{p}": (), f"articulacao_{p}": (),
                               f"rotula_caso_{p}": False})
                continue
        if not getattr(b, f"rotula_caso_{p}"):
            continue
        lib = list(getattr(b, f"liberacoes_{p}"))
        lib[GL_DA_RESTRICAO["flexao"]] = True
        campos.update({f"liberacoes_{p}": tuple(lib), f"fixidez_{p}": (), f"momento_imposto_{p}": (), f"rotula_caso_{p}": False})
        art = getattr(b, f"articulacao_{p}")
        if art:
            campos[f"articulacao_{p}"] = (0.0, *art[1:])
    return replace(b, **campos) if campos else b


def no_caso_articulado(snap, ate_o_pilar: bool = False):
    """O snapshot com as barras do caso articulado e sem as marcas; o hash fica o do snapshot dado. `ate_o_pilar`: ver
    `barra_no_caso_articulado`."""
    barras = tuple(barra_no_caso_articulado(b, ate_o_pilar) for b in snap.barras)
    return replace(snap, barras=barras) if any(a is not b for a, b in zip(barras, snap.barras)) else snap


def ponta_interna(ponta: str) -> dict:
    """Campos de uma ponta que nasce ao dividir a barra: contínua, sem nada da ligação com o apoio."""
    return {f"liberacoes_{ponta}": (False,) * 6, f"mola_{ponta}": None, f"fixidez_{ponta}": (), f"articulacao_{ponta}": (),
            f"momento_imposto_{ponta}": (), f"rotula_caso_{ponta}": False, f"liberacoes_caso_{ponta}": ()}


def barra_da_ponta(intervalos, s: float, lado: str, tolerancia: float = TOLERANCIA_PONTA):
    """A barra da viga cuja ponta fica no apoio da articulação: `intervalos` = [(chave, s0, s1)] das barras da viga
    (abscissas ao longo do eixo). «inicio»: a barra que começa mais perto de s (o trecho depois do apoio); «fim»: a que
    termina mais perto de s. Nenhuma a menos de `tolerancia`: None."""
    melhor, dist = None, math.inf
    for chave, s0, s1 in intervalos:
        d = abs((s0 if lado == "inicio" else s1) - s)
        if d < dist - 1e-9:
            melhor, dist = chave, d
    return melhor if dist <= tolerancia else None


def vao_do_trecho(s: float, lado: str, apoios, comprimento: float) -> float:
    """Vão do trecho articulado: do apoio da articulação ao apoio seguinte no sentido do trecho (como o vão da D-2010
    no .POR do TQS); sem apoio adiante, até a ponta da viga."""
    if lado == "inicio":
        adiante = [a for a in apoios if a > s + 1e-6]
        return (min(adiante) if adiante else comprimento) - s
    atras = [a for a in apoios if a < s - 1e-6]
    return s - (max(atras) if atras else 0.0)


def ponta_do_trecho(apoios, comprimento: float, s_clique: float) -> tuple[float, str]:
    """(s, lado) da ponta de trecho escolhida por um clique na abscissa `s_clique` do eixo: o apoio mais perto (as
    pontas da viga contam como apoio) e o lado em que o clique caiu. Na ponta inicial só há «inicio», na final só
    «fim»."""
    candidatos = sorted({0.0, float(comprimento), *(float(a) for a in apoios if 0.0 <= a <= comprimento)})
    s = min(candidatos, key=lambda a: (abs(a - s_clique), a))
    if s <= 1e-6:
        return 0.0, "inicio"
    if s >= comprimento - 1e-6:
        return float(comprimento), "fim"
    return s, ("inicio" if s_clique >= s else "fim")
