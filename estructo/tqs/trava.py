"""T.5N2b e T.5N3d: o elemento do modelo dono da armadura importada do TQS de um detalhe (trava do editor). Sem Qt.

O detalhe com a armadura do TQS (viga, pilar, bloco, planta de armação de lajes) fica travado no editor: as ferramentas
que mudam ferros recusam, e «Liberar armadura do TQS» apaga a importação do elemento e refaz o detalhe pelo cálculo do
Estructo. Viga, pilar, bloco e sapata guardam a armadura em `armadura_tqs` (comando de domínio `alterar`); a das lajes fica no
pavimento, por face (`Pavimento.armadura_lajes_tqs`).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ArmaduraDoDetalhe:
    tipo: str               # "viga", "pilar", "bloco", "sapata" ou "laje"
    elemento: Any           # Viga, Pilar, BlocoEstacas ou Pavimento (lajes)
    pavimento: Any          # o pavimento do elemento (None no pilar, que é do edifício)
    dados: dict             # a armadura importada (`armadura_tqs` ou a face de `armadura_lajes_tqs`)
    face: str = ""          # lajes: "inferior" ou "superior"


def _primeiro_nome(nome: str) -> str:
    """«P1», «P1 Lance 2», «P1 Lances 1 - 5», «P1=P2» e «B1=B3» → o nome do primeiro elemento."""
    return (nome or "").split(" ")[0].split("=")[0]


def elemento_do_detalhe(edificio, doc) -> tuple[str, Any, Any, str] | None:
    """(tipo, elemento, pavimento, face) do elemento do modelo de que o detalhe `doc` é a armadura (viga, pilar, bloco
    ou planta de armação de lajes), com ou sem armadura do TQS; None nos outros detalhes."""
    if edificio is None or doc is None:
        return None
    ap = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    pav = next((p for p in edificio.pavimentos if p.id == getattr(doc, "pavimento_id", None)), None)
    if ap.get("viga_id"):
        for p in edificio.pavimentos:
            v = next((v for v in p.vigas if v.id == ap["viga_id"]), None)
            if v is not None:
                return "viga", v, p, ""
        return None
    if doc.tipo == "armadura_pilar":
        nome = _primeiro_nome(doc.nome)
        pil = next((x for x in edificio.pilares if x.nome == nome), None)
        return ("pilar", pil, None, "") if pil is not None else None
    if doc.tipo == "armadura_fundacao" and ap.get("tipo") == "bloco":
        nome = _primeiro_nome(doc.nome)
        for p in ([pav] if pav is not None else edificio.pavimentos):
            b = next((b for b in getattr(p, "blocos", []) if b.nome == nome or b.id == doc.nome), None)
            if b is not None:
                return "bloco", b, p, ""
        return None
    if doc.tipo == "armadura_fundacao" and ap.get("tipo") == "sapata":        # T.5N3e
        nome = _primeiro_nome(doc.nome)
        for p in ([pav] if pav is not None else edificio.pavimentos):
            s = next((s for s in getattr(p, "sapatas", []) if s.nome == nome or s.id == doc.nome), None)
            if s is not None:
                return "sapata", s, p, ""
        return None
    if doc.tipo == "armadura_laje" and pav is not None and ap.get("tipo") != "piscina":   # fundo da piscina: não é do TQS
        return "laje", pav, pav, ap.get("face", "")
    return None


def armadura_do_detalhe(edificio, doc) -> ArmaduraDoDetalhe | None:
    """A armadura do TQS do elemento do detalhe `doc`; None se o detalhe não tem armadura importada."""
    achado = elemento_do_detalhe(edificio, doc)
    if achado is None:
        return None
    tipo, elem, pav, face = achado
    if tipo == "laje":
        dados = (getattr(pav, "armadura_lajes_tqs", None) or {}).get(face)
    else:
        dados = getattr(elem, "armadura_tqs", None)
        if dados and tipo == "sapata":
            # T.5N3e: desenho fora do arranjo importado sai com a armação do Estructo; o detalhe não fica travado
            from estructo.tqs.armadura_sapatas import importavel
            xs, ys = zip(*elem.contorno) if elem.contorno else ((None,), (None,))
            lados = (max(xs) - min(xs), max(ys) - min(ys)) if elem.contorno else (None, None)
            if not importavel(dados, *lados):
                return None
    return ArmaduraDoDetalhe(tipo, elem, pav, dict(dados), face) if dados else None


def lajes_sem_a_face(pavimento, face: str) -> dict:
    """`armadura_lajes_tqs` do pavimento sem a face liberada (a outra face continua a do TQS)."""
    return {k: v for k, v in (getattr(pavimento, "armadura_lajes_tqs", None) or {}).items() if k != face}
