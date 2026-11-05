"""Critérios como objeto (PLANEJAMENTO 7.2), item C.7. Sem Qt.

Cada critério tem definição fixa no catálogo (padrão, faixa válida, unidade, item da norma,
escopos permitidos e resultados afetados). O projeto guarda só as sobrescritas
(`estructo.modelo.Criterio`: chave, valor, escopo, alvo). O valor efetivo segue a precedência
padrão → escritório → edifício → pavimento → elemento: o escopo mais específico que se aplica vence.

Padrões da NBR 6118:2014. No perfil NBR 6118:2026 os mesmos valores são usados até a conferência
(docs/DUVIDAS.md, D-04), e a origem diz isso.

C.10.1: cada definição tem `tipo_elemento` (só para agrupar) e `codigo` permanente ("CR" + número
sequencial global, C.10.1b). O código não entra no texto de origem (a tela o mostra em coluna
própria, C.10.2). As sobrescritas continuam referenciando `chave`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

# Tipos de elemento (C.10), na ordem da janela. Só agrupam os critérios; não entram no código.
TIPOS_ELEMENTO_CRITERIO = ("Gerais", "Estabilidade global", "Vigas", "Pilares", "Lajes", "Fundações",
                           "Reservatórios", "Muros de arrimo")
# Código = "CR" + número sequencial global (decisão do Eng. Rodrigo, 05/11/2026, item C.10.1b).
# Único e permanente: nunca renumerar nem reaproveitar o número de um critério removido; critério
# novo recebe o próximo número (o teste de registro congelado em tests/test_criterios.py protege isso).
FORMATO_CODIGO_CRITERIO = r"^CR[1-9]\d*$"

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
    tipo_elemento: str = ""  # um de TIPOS_ELEMENTO_CRITERIO
    codigo: str = ""         # identificação permanente (C.10); `chave` segue como referência das sobrescritas

    def valido(self, valor) -> bool:
        return (isinstance(valor, (int, float)) and not isinstance(valor, bool) and math.isfinite(valor)
                and self.minimo <= valor <= self.maximo)


_TODOS = ESCOPOS_SOBRESCRITA
_DIM = ("dimensionamento de vigas", "dimensionamento de pilares", "dimensionamento de lajes")
_GLOBAL = ("análise global (esforços)", "estabilidade global (γz)")

CATALOGO: tuple[DefinicaoCriterio, ...] = (
    DefinicaoCriterio("gama_c", "γc (concreto, combinações normais)", "Coeficientes de ponderação",
                      1.4, 1.0, 2.0, "adimensional", "12.4.1, tabela 12.1", _TODOS, _DIM,
                      "Gerais", "CR1"),
    DefinicaoCriterio("gama_s", "γs (aço, combinações normais)", "Coeficientes de ponderação",
                      1.15, 1.0, 1.5, "adimensional", "12.4.1, tabela 12.1", _TODOS, _DIM,
                      "Gerais", "CR2"),
    DefinicaoCriterio("gama_f", "γf (ações, combinações normais)", "Coeficientes de ponderação",
                      1.4, 1.0, 2.0, "adimensional", "11.7.1, tabela 11.1", ("escritório", "edifício"),
                      ("combinações de ações",) + _GLOBAL + _DIM, "Gerais", "CR3"),
    DefinicaoCriterio("inercia_pilares", "Redução de rigidez: pilares", "Análise global",
                      0.8, 0.1, 1.0, "adimensional", "15.7.3", ("escritório", "edifício", "pavimento"), _GLOBAL,
                      "Pilares", "CR4"),
    DefinicaoCriterio("inercia_vigas", "Redução de rigidez: vigas", "Análise global",
                      0.4, 0.1, 1.0, "adimensional", "15.7.3", ("escritório", "edifício", "pavimento"), _GLOBAL,
                      "Vigas", "CR5"),
    DefinicaoCriterio("inercia_lajes", "Redução de rigidez: lajes", "Análise global",
                      0.3, 0.1, 1.0, "adimensional", "15.7.3", ("escritório", "edifício", "pavimento"), _GLOBAL,
                      "Lajes", "CR6"),
    DefinicaoCriterio("gama_z_nos_fixos", "Limite de γz para nós fixos", "Análise global",
                      1.1, 1.0, 1.3, "adimensional", "15.5.3", ("escritório", "edifício"),
                      ("estabilidade global (γz)", "efeitos de 2ª ordem"), "Estabilidade global", "CR7"),
    # Flecha limite visual (13.3, tabela 13.3): um critério por tipo de elemento, com sobrescritas
    # independentes (DUVIDAS D-06, decisão do Eng. Rodrigo em 05/11/2026). CR8 (lajes) mantém a chave
    # antiga; sobrescritas antigas dela são copiadas para vigas na leitura (arquivo_provisorio).
    DefinicaoCriterio("flecha_denominador", "Flecha limite em lajes: vão / n (aceitabilidade visual)", "Serviço",
                      250.0, 100.0, 1000.0, "adimensional", "13.3, tabela 13.3", _TODOS,
                      ("verificação de flechas de lajes",), "Lajes", "CR8"),
    DefinicaoCriterio("flecha_denominador_vigas", "Flecha limite em vigas: vão / n (aceitabilidade visual)",
                      "Serviço", 250.0, 100.0, 1000.0, "adimensional", "13.3, tabela 13.3", _TODOS,
                      ("verificação de flechas de vigas",), "Vigas", "CR9"),
)

# Migração D-06: até o formato provisório versão 1 a sobrescrita de `flecha_denominador` valia
# para vigas e lajes. Ao ler um arquivo dessa versão, ela é copiada para a chave de vigas.
CHAVE_FLECHA_ANTIGA = "flecha_denominador"
CHAVE_FLECHA_VIGAS = "flecha_denominador_vigas"
POR_CHAVE = {d.chave: d for d in CATALOGO}
POR_CODIGO = {d.codigo: d for d in CATALOGO}


def definicao_por_codigo(codigo: str) -> DefinicaoCriterio:
    """Definição do critério de código `codigo` (ex.: "CR1"). KeyError se não existe."""
    return POR_CODIGO[codigo]


def criterios_por_tipo(tipo: str) -> list[DefinicaoCriterio]:
    """Critérios do tipo de elemento `tipo`, na ordem do catálogo (lista vazia se ainda não há).
    ValueError se `tipo` não está em TIPOS_ELEMENTO_CRITERIO."""
    if tipo not in TIPOS_ELEMENTO_CRITERIO:
        raise ValueError(f"tipo de elemento desconhecido: {tipo!r}")
    return [d for d in CATALOGO if d.tipo_elemento == tipo]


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
