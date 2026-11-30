"""Lances do pilar no editor de armaduras (pedido do Eng. Rodrigo, 24/11/2026: «navegar entre os lances e copiar a
armadura de um lance para outro», como o «Copiar lance» do editor de pilares do TQS). Sem Qt.

Navegar: o pilar se divide em documentos («P1 Lances 1 - 6», «P1 Lances 7 - 8», ou um por lance no modelo do lance
isolado); a lista de lances do pilar junta os de todos os documentos, de baixo para cima. No documento do pilar a
ordenada do desenho É a cota do nível (m): o gerador escreve o nível em cota·100/E cm de papel e o papel vira m do
documento por E/100 (`aplicacoes.pilar_detalhe._Det.p`), então o lance ocupa y ∈ [base, topo] e o editor enquadra essa
faixa.

Copiar: a armadura de um lance (o alojamento das barras, os grampos e as ferramentas de seção gravadas no pilar) vai
para outro lance de seção igual. O alojamento copiado passa a ser o ÚNICO aceito no lance de destino
(`pilares.alojamento.aceita_do_pilar`); se ele não atende aos esforços de lá, o lance não dimensiona e o erro vai à
Central, como no «Escolher alojamento».
"""
from __future__ import annotations

import copy

TIPO_DOCUMENTO = "armadura_pilar"
MARGEM_VERTICAL = 0.12          # fração da altura do lance acima e abaixo dele ao enquadrar
MARGEM_MINIMA_M = 0.30


def nome_do_pilar(doc) -> str:
    """O pilar do documento («P1», «P1 Lance 2», «P1 Lances 7 - 8», «P1=P2»: P1)."""
    ap = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    return str(ap.get("pilar") or doc.nome).split(" Lance")[0].split("=")[0].strip()


def lances_do_documento(doc) -> list[dict]:
    """[{"lance", "nivel", "base", "topo"}] dos lances desenhados no documento, de baixo para cima. Os documentos
    gravados antes de 24/11/2026 não têm a lista: sai dos símbolos das barras na seção (`barras_secao`)."""
    ap = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    if ap.get("lances"):
        lista = [dict(x) for x in ap["lances"]]
    else:
        vistos: dict = {}
        for v in (ap.get("barras_secao") or {}).values():
            vistos.setdefault(v["lance"], {"lance": v["lance"], "nivel": v.get("nivel", v["lance"]),
                                           "base": v.get("base"), "topo": v.get("topo")})
        lista = list(vistos.values())
    return sorted((x for x in lista if x.get("base") is not None and x.get("topo") is not None),
                  key=lambda x: float(x["base"]))


def lances_do_pilar(documentos, doc) -> list[tuple[str, dict]]:
    """[(id do documento, lance)] de todos os documentos do mesmo pilar de `doc`, de baixo para cima. `doc` entra
    como está (a cópia em edição), no lugar do gravado com o mesmo id."""
    nome = nome_do_pilar(doc)
    docs = {doc.id: doc}
    for d in documentos or ():
        if d.id not in docs and getattr(d, "tipo", "") == TIPO_DOCUMENTO and nome_do_pilar(d) == nome:
            docs[d.id] = d
    saida, vistos = [], set()
    for d in docs.values():
        for la in lances_do_documento(d):
            if la["lance"] not in vistos:
                vistos.add(la["lance"])
                saida.append((d.id, la))
    return sorted(saida, key=lambda x: float(x[1]["base"]))


def indice(lista, doc_id: str, lance: str | None) -> int:
    """A posição do lance atual na lista do pilar; sem lance escolhido, o primeiro lance do documento."""
    for k, (d, la) in enumerate(lista):
        if d == doc_id and (lance is None or la["lance"] == lance):
            return k
    return next((k for k, (d, _la) in enumerate(lista) if d == doc_id), 0)


def vizinho(lista, doc_id: str, lance: str | None, passo: int):
    """(id do documento, lance) do lance `passo` acima (+1) ou abaixo (−1) do atual; None fora do pilar."""
    if not lista:
        return None
    k = indice(lista, doc_id, lance) + int(passo)
    return lista[k] if 0 <= k < len(lista) else None


def caixa_do_lance(lance: dict, caixa_total) -> tuple[float, float, float, float]:
    """A caixa (x0, y0, x1, y1) do lance no documento: a largura toda do desenho e a faixa das cotas do lance, com uma
    folga acima e abaixo para o nome dos níveis."""
    base, topo = float(lance["base"]), float(lance["topo"])
    folga = max(MARGEM_VERTICAL * (topo - base), MARGEM_MINIMA_M)
    return float(caixa_total[0]), base - folga, float(caixa_total[2]), topo + folga


# --------------------------------------------------------------------------------------------------- copiar lance
def _planta(lance_id: str) -> str:
    return str(lance_id).partition("#")[0]


def secao_do_lance(pilar, lance_id: str):
    """O `LancePilar` (seção) do lance: o da planta do lance («planta» ou «planta#n» no pavimento tipo)."""
    planta = _planta(lance_id)
    return next((la for la in getattr(pilar, "lances", ()) if la.pavimento_id == planta), None)


def secoes_iguais(pilar, origem: str, destino: str) -> bool:
    a, b = secao_do_lance(pilar, origem), secao_do_lance(pilar, destino)
    if a is None or b is None:
        return False
    return (abs(a.b - b.b) <= 1e-6 and abs(a.h - b.h) <= 1e-6 and a.poligono == b.poligono and a.abas == b.abas)


def campos_da_copia(pilar, origem: str, destino: str, arranjo: dict | None) -> dict:
    """Os campos do pilar (comando `alterar`) com a armadura do lance `origem` copiada no `destino`: o alojamento
    (`arranjo`, o dict de `pilares.alojamento.como_dict` do arranjo atual da origem), os grampos e as ferramentas de
    seção. ValueError se não dá: mesmo lance, seções diferentes ou seção sem alojamento retangular."""
    if origem == destino:
        raise ValueError("escolha lances diferentes")
    if secao_do_lance(pilar, origem) is None or secao_do_lance(pilar, destino) is None:
        raise ValueError("lance não encontrado no pilar")
    if not secoes_iguais(pilar, origem, destino):
        raise ValueError("as seções dos dois lances são diferentes; a armadura não cabe igual")
    if not arranjo:
        raise ValueError("só a seção retangular tem alojamento para copiar")
    aloj = {**copy.deepcopy(pilar.alojamentos or {}), destino: dict(arranjo)}
    grampos = copy.deepcopy(pilar.grampos_editor or {})
    secao = copy.deepcopy(pilar.secao_editor or {})
    for alvo in (grampos, secao):
        if origem in alvo:
            alvo[destino] = copy.deepcopy(alvo[origem])
        else:
            alvo.pop(destino, None)
    return {"alojamentos": aloj, "grampos_editor": grampos, "secao_editor": secao}
