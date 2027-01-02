"""BP.4b: telhas, painéis e steel deck do escritório, somados aos de `produtos_fechamento`. Sem Qt.

São os mesmos dados do catálogo de fábrica, digitados do catálogo do fabricante. No steel deck, cada espessura leva também o que o
dimensionamento da laje pede (`catalogo_steel_deck.CAMPOS`); o que ficar em zero sai «não verificado», como nos de fábrica.
Quem guarda e publica é `aco.biblioteca`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from estructo.modelo import produtos_fechamento as pr

LINHAS = tuple(x for x in pr.LINHAS if x != pr.OUTRO)
COM_ONDA = (*pr.TELHAS, pr.DECK)
DE_CHAPA = (pr.TELHA, pr.TERMICA, pr.DECK)
COM_NUCLEO = (pr.TERMICA,)
COBRIMENTO_MINIMO = 0.050                                    # m, concreto sobre a fôrma (NBR 8800:2024, N.5 a)


@dataclass(frozen=True)
class ProdutoProprio(pr.Produto):
    """`deck`: por espessura, na ordem delas, os números de `catalogo_steel_deck.CAMPOS`."""
    deck: tuple[tuple[float, ...], ...] = ()

    def __post_init__(self) -> None:                         # do arquivo vêm listas e dicionários
        listas = {"variantes": lambda v: pr.Variante(**v) if isinstance(v, dict) else v, "deck": lambda x: tuple(x) if isinstance(x, list) else x,
                  "cor": lambda x: x}
        for campo, ler in listas.items():
            if isinstance(getattr(self, campo), (list, tuple)):
                object.__setattr__(self, campo, tuple(ler(x) for x in getattr(self, campo)))


def _numero(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def nome_da_variante(linha: str, e: float, nucleo: float = 0.0, isolante: str = "PIR") -> str:
    """O nome da espessura como nos de fábrica: a chapa com duas casas, a placa e o núcleo sem as que sobram."""
    if linha in (pr.TELHA, pr.DECK):
        return pr._mm(e * 1000)
    mm = f"{(nucleo or e) * 1000:.1f}".removesuffix(".0").replace(".", ",")
    return f"{isolante} {mm} mm" if linha == pr.TERMICA else f"{mm} mm"


def peso_da_bobina(e: float, util: float) -> float:
    """kg/m² da telha simples: a bobina de 1.200 mm sobre a largura útil (D-3580)."""
    return round(e * pr.BOBINA * pr.ACO / util, 2) if util > 0 else 0.0


def concreto_na_onda(altura: float, passo: float, crista: float, rampa: float) -> float:
    """m a tirar da altura total da laje para dar m³ de concreto por m²: a parte da onda que a fôrma ocupa."""
    return round(altura * (crista + rampa) / passo, 6) if passo > 0 else 0.0


def completo(p: ProdutoProprio) -> ProdutoProprio:
    """Com o que sai das medidas: o concreto da onda e, vazia, a altura mínima da laje. Na senoide não há crista onde a borda encostar."""
    if p.borda_na_crista and not p.crista:
        p = replace(p, borda_na_crista=False)
    if p.linha != pr.DECK:
        return p
    return replace(p, concreto=concreto_na_onda(p.altura, p.passo, p.crista, p.rampa), laje_minima=p.laje_minima or round(p.altura + COBRIMENTO_MINIMO, 4))


def problemas(p: ProdutoProprio) -> str:
    """O motivo de as medidas não servirem; vazio se servem. O nome é conferido por `aco.biblioteca`."""
    from estructo.modelo.catalogo_steel_deck import CAMPOS
    if p.linha not in LINHAS:
        return f"tipo de produto desconhecido: {p.linha}"
    if not isinstance(p.fonte, str) or not isinstance(p.isolante, str) or not isinstance(p.variantes, tuple) or not isinstance(p.deck, tuple) or not isinstance(p.borda_na_crista, bool) \
            or not all(isinstance(v, pr.Variante) and isinstance(v.nome, str) and all(map(_numero, (v.e, v.peso, v.apoio, v.nucleo))) for v in p.variantes) \
            or not all(map(_numero, (p.util, p.comprimento, p.altura, p.passo, p.crista, p.rampa, p.concreto, p.laje_minima, p.inclinacao))) \
            or not isinstance(p.cor, tuple) or len(p.cor) != 3 or not all(_numero(c) and 0 <= c <= 1 for c in p.cor):
        return "há um valor inválido"
    if not 0.10 <= p.util <= 5.0:
        return "a largura útil vai de 100 a 5000 mm"
    if not 0.30 <= p.comprimento <= 30.0:
        return "o comprimento vai de 0,30 a 30 m"
    if min(p.altura, p.passo, p.crista, p.rampa, p.concreto, p.laje_minima) < 0:
        return "há uma medida negativa"
    if p.linha in COM_NUCLEO and not 0 < len(p.isolante.strip()) <= 20:
        return "o nome do isolante vai de 1 a 20 letras"
    if not 0 <= p.inclinacao <= 1:
        return "a menor inclinação vai de 0 a 100 %"
    if p.linha in COM_ONDA:
        if not 0.005 <= p.altura <= 0.30:
            return "a altura da onda vai de 5 a 300 mm"
        if not p.altura / 2 <= p.passo <= p.util + 1e-9:
            return "o passo da onda não cabe na largura útil"
        if p.crista and p.crista + 2 * p.rampa >= p.passo:
            return "a crista e as duas rampas não cabem no passo da onda"
        if p.rampa and not p.crista:
            return "informe a crista da onda; com ela e a rampa em zero, a onda é senoidal"
        if p.linha == pr.DECK and not p.crista:
            return "informe a crista da onda da fôrma"
    elif p.altura:
        return "só telha e steel deck têm onda"
    if p.linha == pr.DECK and abs(p.laje_minima) > 1e-9 and p.laje_minima < p.altura + COBRIMENTO_MINIMO - 1e-9:
        return "a laje mínima precisa de 50 mm de concreto sobre a fôrma (NBR 8800:2024, N.5)"
    if not p.variantes:
        return "informe ao menos uma espessura"
    if len({v.nome for v in p.variantes}) < len(p.variantes):
        return "há duas espessuras iguais"
    maior = 0.003 if p.linha in DE_CHAPA else 0.30
    for v in p.variantes:
        if not 0 < v.e <= maior:
            return f"{v.nome}: a espessura {'da chapa ' if maior < 0.01 else ''}vai até {maior * 1000:.0f} mm"
        if p.linha in COM_NUCLEO and not 0 < v.nucleo <= 0.40:
            return "informe a espessura do isolante, até 400 mm"
        if p.linha not in COM_NUCLEO and v.nucleo:
            return "só a telha termoacústica leva a espessura do isolante à parte"
        if not 0 < v.peso <= 300:
            return f"{v.nome}: o peso vai até 300 kg/m²"
        if not 0 <= v.apoio <= 20:
            return f"{v.nome}: a distância entre apoios vai até 20 m"
    if p.deck:
        if p.linha != pr.DECK or len(p.deck) != len(p.variantes) \
                or not all(isinstance(x, tuple) and len(x) == len(CAMPOS) and all(map(_numero, x)) for x in p.deck):
            return "os dados da laje de steel deck estão mal formados"
        for v, x in zip(p.variantes, p.deck):
            d = dict(zip((c for c, _r, _u, _k in CAMPOS), x))
            if motivo := next((r for c, r, _u, _k in CAMPOS if d[c] < 0 and c != "k"), ""):
                return f"{v.nome}: {motivo}: valor negativo"
            if d["gama_sl"] < 1.0:
                return f"{v.nome}: γsl é de 1,0 ou mais"
            if d["t"] > v.e * 1000 + 1e-9:
                return f"{v.nome}: a espessura sem o zinco passa da nominal"
            if d["cg"] >= p.altura * 1000:
                return f"{v.nome}: o centro da fôrma passa da altura da onda"
    return ""


def avisos(p: ProdutoProprio) -> str:
    if not p.fonte.strip():
        return "Sem o catálogo de origem, ninguém confere os valores depois: informe a fonte."
    if p.linha == pr.TELHA and any(abs(v.peso / peso_da_bobina(v.e, p.util) - 1) > 0.15 for v in p.variantes):
        return "Algum peso difere mais de 15 % do da bobina de 1.200 mm: confira a espessura e a largura útil."
    if p.linha == pr.DECK and not any(any(x[:-1]) for x in p.deck):
        return "Sem os dados da laje, o dimensionamento sai «não verificado»."
    return ""


def novo(linha: str, nome: str) -> ProdutoProprio:
    """Um produto de partida da linha, com as medidas do primeiro de fábrica dela e sem fonte."""
    return replace(de_fabrica(next(n for n, p in pr.PRODUTOS.items() if p.linha == linha), nome), fonte="", deck=())


def de_fabrica(nome: str, livre: str) -> ProdutoProprio:
    """Cópia, com o nome `livre`, de um produto de fábrica para o usuário editar."""
    from estructo.modelo.catalogo_steel_deck import CAMPOS, DE_FABRICA, DadosDeck
    p = pr.PRODUTOS[nome]
    deck = tuple(tuple(float(getattr(DE_FABRICA.get((nome, v.nome), DadosDeck()), c)) for c, _r, _u, _k in CAMPOS) for v in p.variantes) if p.linha == pr.DECK else ()
    return ProdutoProprio(**vars(p) | {"nome": livre}, deck=deck)
