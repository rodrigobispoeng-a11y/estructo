"""Critérios como objeto (PLANEJAMENTO 7.2), item C.7. Sem Qt.

Cada critério tem definição fixa no catálogo (padrão, faixa válida, unidade, item da norma,
escopos permitidos e resultados afetados). O projeto guarda só as sobrescritas
(`estructo.modelo.Criterio`: chave, valor, escopo, alvo). O valor efetivo segue a precedência
padrão → escritório → edifício → pavimento → elemento: o escopo mais específico que se aplica vence.

Padrões da NBR 6118. Conferidos em 07/11/2026 no texto da NBR 6118:2023 com a Emenda 1:2026 (DUVIDAS D-04):
os padrões do catálogo são os mesmos da 2014; a origem cita a edição do perfil.

Item 8 da revisão de otimização (24/11/2026): o módulo virou pacote. O núcleo (definição, validação, formatação)
está em `base.py`; o catálogo, em `catalogo/`, um arquivo por categoria; aqui ficam a soma do catálogo, a árvore
da Central e o valor efetivo. A interface pública é a mesma de antes.
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.criterios.base import (ESCOPOS, ESCOPOS_SOBRESCRITA, TIPOS, DefinicaoCriterio,  # noqa: F401
                                     faixa_texto, formatar_valor, iguais, ler_valor, mensagem_invalida, normalizar)
from estructo.criterios.catalogo import ARQUIVOS as _ARQUIVOS
from estructo.criterios.catalogo.emissao import SECOES_MEMORIAL  # noqa: F401


# Central de critérios por elemento (pedido do Eng. Rodrigo em 08/11/2026, como a árvore do editor de critérios do
# TQS). Um critério aparece em todas as categorias que ele afeta. Categorias ainda sem critério no catálogo ficam
# na árvore, vazias, e recebem os critérios quando os motores correspondentes chegarem.
CATEGORIAS = ("Gerais", "Análise", "Vigas", "Pilares", "Lajes", "Fundações", "Formas", "Armações", "Desenho",
              "Plotagem",
              # P.8a (regra geral de 13/11/2026): categorias novas para tudo o que é configurável
              "Interface", "Aparência", "Modelagem", "Muros", "Escadas", "Layout", "Emissão", "Preferências do usuário",
              "Piscinas", "Reservatórios",   # PS.1 (28/11/2026) e RS.1 (23/12/2026)
              "Pré-moldados",   # PRE.3 (24/12/2026)
              "Metálicas")      # MET.21 (25/12/2026)
# P.8a: a árvore da Central mostra as categorias dentro de grupos, nesta ordem. Toda categoria está em um só grupo.
GRUPOS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Projeto e norma", ("Gerais",)),
    ("Interface e aparência", ("Interface", "Aparência")),
    ("Modelagem e análise", ("Modelagem", "Análise")),
    ("Elementos", ("Vigas", "Pilares", "Lajes", "Fundações", "Muros", "Escadas", "Piscinas", "Reservatórios",
                   "Pré-moldados", "Metálicas")),
    ("Desenho e detalhamento", ("Formas", "Armações", "Desenho")),
    ("Layout e emissão", ("Layout", "Plotagem", "Emissão")),
    ("Preferências do usuário", ("Preferências do usuário",)),
)

_ELEMENTOS: dict[str, tuple[str, ...]] = {}
for _m in _ARQUIVOS:
    _ELEMENTOS.update(_m.ELEMENTOS)
_CRUS = tuple(d for _m in _ARQUIVOS for d in _m.CRITERIOS)
_repetidas = sorted({d.chave for d in _CRUS if sum(x.chave == d.chave for x in _CRUS) > 1})
if _repetidas:
    raise ValueError(f"critério repetido no catálogo: {', '.join(_repetidas)}")
_sem_criterio = sorted(set(_ELEMENTOS) - {d.chave for d in _CRUS})
if _sem_criterio:
    raise ValueError(f"categorias da Central para critério que não existe: {', '.join(_sem_criterio)}")
CATALOGO: tuple[DefinicaoCriterio, ...] = tuple(
    DefinicaoCriterio(**{**d.__dict__, "elementos": _ELEMENTOS.get(d.chave, ("Gerais",))}) for d in _CRUS)
POR_CHAVE = {d.chave: d for d in CATALOGO}


def da_categoria(categoria: str) -> list[str]:
    """Chaves do catálogo que aparecem na categoria, na ordem do catálogo."""
    if categoria not in CATEGORIAS:
        raise ValueError(f"categoria desconhecida: {categoria}")
    return [d.chave for d in CATALOGO if categoria in d.elementos]


def do_grupo(grupo: str) -> list[str]:
    """Chaves do catálogo que aparecem em alguma categoria do grupo, sem repetição, na ordem do catálogo."""
    categorias = dict(GRUPOS).get(grupo)
    if categorias is None:
        raise ValueError(f"grupo desconhecido: {grupo}")
    return [d.chave for d in CATALOGO if set(d.elementos) & set(categorias)]


def comparar_com_padrao(sobrescritas, norma: str, edificio: str) -> dict[str, tuple]:
    """Para um edifício (id): chave → (valor padrão, valor efetivo no edifício), só onde os dois diferem."""
    diferentes = {}
    for d in CATALOGO:
        efetivo = valor_efetivo(d.chave, sobrescritas, norma, edificio=edificio).valor
        if not iguais(d, efetivo, d.padrao):
            diferentes[d.chave] = (d.padrao, efetivo)
    return diferentes

# Etapa do fluxo (ADR-0003, ACESSO-FERRAMENTAS 3.3) que produz cada resultado. Mudar um critério
# invalida diretamente as etapas dos resultados em `afeta`; o que vem depois (armaduras,
# documentação) segue pela invalidação por dependência (PLANEJAMENTO 8.3), quando houver cálculo.
ETAPA_DO_RESULTADO = {
    "combinações de ações": 3,
    "análise global (esforços)": 4,
    "estabilidade global (γz)": 4,
    "NLFG do pórtico": 5,              # depois do detalhamento: não invalida a análise
    "efeitos de 2ª ordem": 4,
    "dimensionamento de vigas": 5,
    "dimensionamento de pilares": 5,
    "dimensionamento de lajes": 5,
    "verificação de flechas": 5,
    "verificação em situação de incêndio": 5,   # INC.2
    "dimensionamento de blocos": 5,
    "dimensionamento de muros": 5,          # P.6c7c
    "dimensionamento de cortinas": 5,       # P.6h2
    "dimensionamento de sapatas": 5,        # P.6i3d2
    "bacia de recalques": 5,                # D-725
    "dimensionamento de piscinas": 5,       # PS.1
    "verificação de conforto das escadas": 5,   # K.10j: aviso na Central de avisos depois do processamento
    "detalhamento de armaduras": 6,
}


def etapas_invalidadas(chaves) -> list[int]:
    """Etapas que um novo cálculo precisa refazer quando os critérios `chaves` mudam, em ordem."""
    return sorted({ETAPA_DO_RESULTADO[r] for r in afetados(chaves)})


def origem_norma(definicao: DefinicaoCriterio, norma: str) -> str:
    if norma.startswith("NBR 6118:2014"):
        return f"padrão, NBR 6118:2014 {definicao.item}"
    return f"padrão, NBR 6118:2023 {definicao.item}"


@dataclass(frozen=True)
class ValorEfetivo:
    valor: object        # float no tipo número (P.8a: str, bool ou tupla nos demais)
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
    return ValorEfetivo(normalizar(definicao, melhor.valor), melhor.escopo, texto, melhor)


def afetados(chaves) -> list[str]:
    """Resultados invalidados ao mudar os critérios `chaves`, sem repetição, na ordem do catálogo."""
    vistos: list[str] = []
    for d in CATALOGO:
        if d.chave in chaves:
            for r in d.afeta:
                if r not in vistos:
                    vistos.append(r)
    return vistos
