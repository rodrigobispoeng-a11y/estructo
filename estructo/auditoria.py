"""Auditoria independente do projeto (pedido do Eng. Rodrigo, 07/11/2026). Sem Qt.

Confere a coerência entre o que o usuário declarou e o modelo. Não calcula nada e não bloqueia o
projeto: cada achado é um AVISO "para verificação" na lista de ocorrências.

Regras de hoje:
- A-01 uso do edifício não informado (o uso alimenta as demais regras);
- A-02 cargas de garagem declaradas num edifício cujo uso não prevê garagem (NBR 6120, cargas de
  uso por destinação do piso);
- A-03 edifício de múltiplos pavimentos sem cargas de vento declaradas (NBR 6123).

As cargas de laje e o vento ainda não existem no modelo (entram com o modelador, G05A, e com as
ações, Fase de cargas). Por isso `auditar` recebe o que estiver declarado como argumento: sem
vento declarado, A-03 aparece em todo edifício de vários pavimentos, o que é a situação real.
"""
from __future__ import annotations

import unicodedata
from collections.abc import Iterable, Mapping

from estructo.modelo import AVISO, Edificio, Problema, Projeto

# Usos em que piso de garagem é esperado e não gera A-02.
USOS_COM_GARAGEM = ("Garagem e estacionamento", "Misto (residencial e comercial)")
_PALAVRAS_GARAGEM = ("garag", "estacion")


def _normalizar(texto: str) -> str:
    decomposto = unicodedata.normalize("NFD", (texto or "").casefold())
    return "".join(c for c in decomposto if unicodedata.category(c) != "Mn")


def e_carga_de_garagem(origem) -> bool:
    """Carga escolhida da biblioteca (`OrigemCarga`) cuja tabela, categoria ou descrição é de garagem."""
    texto = " ".join(_normalizar(getattr(origem, k, "")) for k in ("tabela", "categoria", "descricao"))
    return any(p in texto for p in _PALAVRAS_GARAGEM)


def pavimentos_acima_da_fundacao(edificio: Edificio) -> int:
    """Ocorrências de pavimento (com repetições) que não são do tipo Fundação."""
    tipos = {p.id: p.tipo for p in edificio.pavimentos}
    return sum(1 for i in edificio.instancias() if tipos.get(i.pavimento_id) != "Fundação")


def auditar(projeto: Projeto, cargas_por_edificio: Mapping[str, Iterable] | None = None,
            vento_declarado: Iterable[str] | None = None) -> list[Problema]:
    """Avisos de auditoria. `cargas_por_edificio`: id do edifício → cargas de uso declaradas nas
    lajes (`OrigemCarga`); `vento_declarado`: ids dos edifícios com vento declarado."""
    cargas_por_edificio = cargas_por_edificio or {}
    vento = set(vento_declarado or ())
    achados: list[Problema] = []
    for i, e in enumerate(projeto.edificios):
        base = f"auditoria.edificios[{i}]"
        nome = e.nome or "Edifício"
        if not e.uso:
            achados.append(Problema(AVISO, f"{base}.uso", f"Auditoria A-01: {nome} sem uso definido; "
                                                         "as verificações por uso ficam desligadas."))
        elif e.uso not in USOS_COM_GARAGEM:
            garagem = [c for c in cargas_por_edificio.get(e.id, ()) if e_carga_de_garagem(c)]
            if garagem:
                achados.append(Problema(
                    AVISO, f"{base}.cargas",
                    f"Auditoria A-02: {nome} é de uso {e.uso.lower()}, mas há {len(garagem)} carga(s) de "
                    "garagem declarada(s) nas lajes. Verifique o uso ou as cargas (NBR 6120)."))
        if pavimentos_acima_da_fundacao(e) >= 2 and e.id not in vento:
            achados.append(Problema(
                AVISO, f"{base}.vento",
                f"Auditoria A-03: {nome} tem vários pavimentos e nenhuma carga de vento declarada. "
                "Verifique (NBR 6123)."))
    return achados


def consistencia(projeto: Projeto, memo_documentos: dict | None = None) -> tuple[list[Problema], list[Problema]]:
    """Consistência da planta (D.2J, MOD-04): (impedimentos, observações).

    Impedimentos são os erros da validação do modelo: o processamento só roda sem nenhum.
    Observações são os avisos da validação e os da auditoria: aparecem para verificação e não
    bloqueiam. As verificações geométricas da planta (catálogo do PLANEJAMENTO 7.1) entram com o
    modelador (G05A) e seguem a mesma divisão. `memo_documentos`: o de `validar` (IU.F8, 05/12/2026: a tela passa o
    seu, e a conferência dos documentos não se refaz a cada F5 sem mudança neles)."""
    from estructo.modelo import ERRO, validar
    problemas = validar(projeto, memo_documentos=memo_documentos) + _enchimentos_junto_das_aberturas(projeto)
    impedimentos = [p for p in problemas if p.severidade == ERRO]
    observacoes = [p for p in problemas if p.severidade != ERRO] + auditar(projeto)
    return impedimentos, observacoes


def _enchimentos_junto_das_aberturas(projeto: Projeto) -> list[Problema]:
    """Pedido do Eng. Rodrigo (13/11/2026 14h27, Cuiabá): enchimento (cubeta ou EPS) dentro da faixa maciça em volta de
    abertura ou shaft é erro; o usuário retira o enchimento (Delete) ou redistribui."""
    from estructo.modelo import ERRO
    from estructo.modelo import enchimentos as en
    saida = []
    for i, e in enumerate(projeto.edificios):
        for j, pav in enumerate(e.pavimentos):
            lajes = {l.id: (k, l) for k, l in enumerate(pav.lajes)}
            for laje_id, k, ident in en.enchimentos_na_faixa_das_aberturas(e, pav.id):
                m, laje = lajes[laje_id]
                saida.append(Problema(
                    ERRO, f"edificios[{i}].pavimentos[{j}].lajes[{m}].nervura.vazios[{k}]",
                    f"{laje.nome}-C{k + 1}: enchimento dentro da faixa maciça em volta da abertura ou shaft "
                    f"({pav.nome}). Retire o enchimento (Delete) ou redistribua.", chave=ident))
    return saida
