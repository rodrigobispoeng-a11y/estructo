"""Critérios como objeto (PLANEJAMENTO 7.2), item C.7. Sem Qt.

Cada critério tem definição fixa no catálogo (padrão, faixa válida, unidade, item da norma,
escopos permitidos e resultados afetados). O projeto guarda só as sobrescritas
(`estructo.modelo.Criterio`: chave, valor, escopo, alvo). O valor efetivo segue a precedência
padrão → escritório → edifício → pavimento → elemento: o escopo mais específico que se aplica vence.

Padrões da NBR 6118:2014. No perfil NBR 6118:2023 + Emenda 2026 os mesmos valores são usados até a conferência
(docs/DUVIDAS.md, D-04), e a origem diz isso.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

ESCOPOS = ("padrão", "escritório", "edifício", "pavimento", "elemento")
ESCOPOS_SOBRESCRITA = ESCOPOS[1:]


@dataclass(frozen=True)
class DefinicaoCriterio:
    chave: str
    rotulo: str
    grupo: str
    padrao: float
    minimo: float
    maximo: float
    grandeza: str            # grandeza de estructo.unidades
    item: str                # só o número do item/tabela, nunca o texto da norma
    escopos: tuple[str, ...]
    afeta: tuple[str, ...]   # resultados invalidados quando o critério muda

    def valido(self, valor) -> bool:
        return (isinstance(valor, (int, float)) and not isinstance(valor, bool) and math.isfinite(valor)
                and self.minimo <= valor <= self.maximo)


_TODOS = ESCOPOS_SOBRESCRITA
_DIM = ("dimensionamento de vigas", "dimensionamento de pilares", "dimensionamento de lajes")
_GLOBAL = ("análise global (esforços)", "estabilidade global (γz)")

CATALOGO: tuple[DefinicaoCriterio, ...] = (
    DefinicaoCriterio("gama_c", "γc (concreto, combinações normais)", "Coeficientes de ponderação",
                      1.4, 1.0, 2.0, "adimensional", "12.4.1, tabela 12.1", _TODOS, _DIM),
    DefinicaoCriterio("gama_s", "γs (aço, combinações normais)", "Coeficientes de ponderação",
                      1.15, 1.0, 1.5, "adimensional", "12.4.1, tabela 12.1", _TODOS, _DIM),
    DefinicaoCriterio("gama_f", "γf (ações, combinações normais)", "Coeficientes de ponderação",
                      1.4, 1.0, 2.0, "adimensional", "11.7.1, tabela 11.1", ("escritório", "edifício"),
                      ("combinações de ações",) + _GLOBAL + _DIM),
    DefinicaoCriterio("inercia_pilares", "Redução de rigidez: pilares", "Análise global",
                      0.8, 0.1, 1.0, "adimensional", "15.7.3", ("escritório", "edifício", "pavimento"), _GLOBAL),
    DefinicaoCriterio("inercia_vigas", "Redução de rigidez: vigas", "Análise global",
                      0.4, 0.1, 1.0, "adimensional", "15.7.3", ("escritório", "edifício", "pavimento"), _GLOBAL),
    DefinicaoCriterio("inercia_lajes", "Redução de rigidez: lajes", "Análise global",
                      0.3, 0.1, 1.0, "adimensional", "15.7.3", ("escritório", "edifício", "pavimento"), _GLOBAL),
    DefinicaoCriterio("gama_z_nos_fixos", "Limite de γz para nós fixos", "Análise global",
                      1.1, 1.0, 1.3, "adimensional", "15.5.3", ("escritório", "edifício"),
                      ("estabilidade global (γz)", "efeitos de 2ª ordem")),
    DefinicaoCriterio("flecha_denominador", "Flecha limite: vão / n (aceitabilidade visual)", "Serviço",
                      250.0, 100.0, 1000.0, "adimensional", "13.3, tabela 13.3", _TODOS,
                      ("verificação de flechas",)),
)
POR_CHAVE = {d.chave: d for d in CATALOGO}

# Etapa do fluxo (ADR-0003, ACESSO-FERRAMENTAS 3.3) que produz cada resultado. Mudar um critério
# invalida diretamente as etapas dos resultados em `afeta`; o que vem depois (armaduras,
# documentação) segue pela invalidação por dependência (PLANEJAMENTO 8.3), quando houver cálculo.
ETAPA_DO_RESULTADO = {
    "combinações de ações": 3,
    "análise global (esforços)": 4,
    "estabilidade global (γz)": 4,
    "efeitos de 2ª ordem": 4,
    "dimensionamento de vigas": 5,
    "dimensionamento de pilares": 5,
    "dimensionamento de lajes": 5,
    "verificação de flechas": 5,
}


def etapas_invalidadas(chaves) -> list[int]:
    """Etapas que um novo cálculo precisa refazer quando os critérios `chaves` mudam, em ordem."""
    return sorted({ETAPA_DO_RESULTADO[r] for r in afetados(chaves)})


def origem_norma(definicao: DefinicaoCriterio, norma: str) -> str:
    if norma.startswith("NBR 6118:2014"):
        return f"padrão, NBR 6118:2014 {definicao.item}"
    return f"padrão, NBR 6118:2014 {definicao.item} (perfil {norma}: a conferir, DUVIDAS D-04)"


@dataclass(frozen=True)
class ValorEfetivo:
    valor: float
    escopo: str          # um de ESCOPOS
    origem: str          # texto para a tela: de onde vem o valor
    sobrescrita: object | None = None


def _se_aplica(c, edificio: str | None, pavimento: str | None, elemento: str | None) -> bool:
    if c.escopo == "escritório":
        return True
    if c.escopo == "edifício":
        return edificio is not None and c.alvo == edificio
    if c.escopo == "pavimento":
        return pavimento is not None and c.alvo == pavimento
    if c.escopo == "elemento":
        return elemento is not None and c.alvo == elemento
    return False


def valor_efetivo(chave: str, sobrescritas, norma: str, *, edificio: str | None = None,
                  pavimento: str | None = None, elemento: str | None = None,
                  nomes: dict[str, str] | None = None) -> ValorEfetivo:
    """Valor de `chave` num ponto do edifício (ids de edifício, pavimento e elemento).

    `nomes` traduz ids em nomes para o texto de origem. Sobrescrita inválida é ignorada (a
    validação do projeto acusa)."""
    definicao = POR_CHAVE[chave]
    melhor = None
    for c in sobrescritas:
        if c.chave != chave or c.escopo not in definicao.escopos or not definicao.valido(c.valor):
            continue
        if _se_aplica(c, edificio, pavimento, elemento):
            if melhor is None or ESCOPOS.index(c.escopo) > ESCOPOS.index(melhor.escopo):
                melhor = c
    if melhor is None:
        return ValorEfetivo(definicao.padrao, "padrão", origem_norma(definicao, norma))
    alvo = (nomes or {}).get(melhor.alvo, melhor.alvo)
    texto = melhor.escopo + (f" ({alvo})" if alvo else "")
    if getattr(melhor, "autor", ""):
        texto += f", por {melhor.autor}"
    if getattr(melhor, "data", ""):
        texto += f" em {melhor.data}"
    return ValorEfetivo(float(melhor.valor), melhor.escopo, texto, melhor)


def afetados(chaves) -> list[str]:
    """Resultados invalidados ao mudar os critérios `chaves`, sem repetição, na ordem do catálogo."""
    vistos: list[str] = []
    for d in CATALOGO:
        if d.chave in chaves:
            for r in d.afeta:
                if r not in vistos:
                    vistos.append(r)
    return vistos
