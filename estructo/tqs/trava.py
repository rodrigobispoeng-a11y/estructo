"""T.5N2b e T.5N3d: o elemento do modelo dono da armadura importada do TQS de um detalhe (trava do editor). Sem Qt.

O detalhe com a armadura do TQS (viga, pilar, bloco, planta de armação de lajes) fica travado no editor: as ferramentas
que mudam ferros recusam, e «Liberar armadura do TQS» apaga a importação do elemento e refaz o detalhe pelo cálculo do
Estructo. Viga, pilar e bloco guardam a armadura em `armadura_tqs` (comando de domínio `alterar`); a das lajes fica no
pavimento, por face (`Pavimento.armadura_lajes_tqs`).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ArmaduraDoDetalhe:
    tipo: str               # "viga", "pilar", "bloco" ou "laje"
    elemento: Any           # Viga, Pilar, BlocoEstacas ou Pavimento (lajes)
    pavimento: Any          # o pavimento do elemento (None no pilar, que é do edifício)
    dados: dict             # a armadura importada (`armadura_tqs` ou a face de `armadura_lajes_tqs`)
    face: str = ""          # lajes: "inferior" ou "superior"


def _primeiro_nome(nome: str) -> str:
    """«P1», «P1 Lance 2», «P1 Lances 1 - 5», «P1=P2» e «B1=B3» → o nome do primeiro elemento."""
    return (nome or "").split(" ")[0].split("=")[0]


def armadura_do_detalhe(edificio, doc) -> ArmaduraDoDetalhe | None:
    """A armadura do TQS do elemento do detalhe `doc`; None se o detalhe não tem armadura importada."""
    if edificio is None or doc is None:
        return None
    ap = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    pav = next((p for p in edificio.pavimentos if p.id == getattr(doc, "pavimento_id", None)), None)
    if ap.get("viga_id"):
        for p in edificio.pavimentos:
            v = next((v for v in p.vigas if v.id == ap["viga_id"]), None)
            if v is not None:
                return ArmaduraDoDetalhe("viga", v, p, dict(v.armadura_tqs)) if v.armadura_tqs else None
        return None
    if doc.tipo == "armadura_pilar":
        nome = _primeiro_nome(doc.nome)
        pil = next((x for x in edificio.pilares if x.nome == nome), None)
        if pil is not None and getattr(pil, "armadura_tqs", None):
            return ArmaduraDoDetalhe("pilar", pil, None, dict(pil.armadura_tqs))
        return None
    if doc.tipo == "armadura_fundacao" and ap.get("tipo") == "bloco":
        nome = _primeiro_nome(doc.nome)
        for p in ([pav] if pav is not None else edificio.pavimentos):
            b = next((b for b in getattr(p, "blocos", []) if b.nome == nome or b.id == doc.nome), None)
            if b is not None:
                return ArmaduraDoDetalhe("bloco", b, p, dict(b.armadura_tqs)) if b.armadura_tqs else None
        return None
    if doc.tipo == "armadura_laje" and pav is not None:
        face = ap.get("face", "")
        dados = (getattr(pav, "armadura_lajes_tqs", None) or {}).get(face)
        return ArmaduraDoDetalhe("laje", pav, pav, dict(dados), face) if dados else None
    return None


def lajes_sem_a_face(pavimento, face: str) -> dict:
    """`armadura_lajes_tqs` do pavimento sem a face liberada (a outra face continua a do TQS)."""
    return {k: v for k, v in (getattr(pavimento, "armadura_lajes_tqs", None) or {}).items() if k != face}
