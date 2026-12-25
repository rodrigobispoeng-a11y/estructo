"""MET.21d (D-3079): o aço do edifício metálico no pacote de ida (`estructo.tqs.ida`). Sem Qt.

A viga e o lance de pilar em perfil I ou U levam a chave «perfil», com a designação, as medidas (cm) e o aço (fy e fu, MPa): a
montagem os lança como seção I/U com material próprio. O que o Modelador do TQS não recebe como barra de aço fica fora ou vai pela
caixa do perfil, sempre com aviso.
"""
from __future__ import annotations

from typing import Any

from estructo.modelo import perfis_metalicos as pf

FORMAS = ("I", "U")                    # as seções de aço que o Modelador do TQS aceita em viga e pilar
LISTA_MAXIMA = 12                      # nomes por aviso


def _lista(nomes) -> str:
    unicos = list(dict.fromkeys(nomes))
    resto = len(unicos) - LISTA_MAXIMA
    return ", ".join(unicos[:LISTA_MAXIMA]) + (f" e mais {resto}" if resto > 0 else "")


def aco_do_perfil(nome: str, projeto, edificio):
    """O aço da família do perfil, pelos critérios do projeto (sem projeto, o padrão do catálogo)."""
    from estructo import criterios as cr
    from estructo.aco.materiais import aco
    from estructo.aco.verificacao_edificio import CRITERIO_DO_ACO
    chave = CRITERIO_DO_ACO[pf.perfil(nome).familia]
    return aco(cr.valor_efetivo(chave, projeto.criterios if projeto is not None else (), edificio.norma, edificio=edificio.id).valor)


def do_perfil(nome: str, projeto, edificio) -> dict[str, Any]:
    p, a = pf.perfil(nome), aco_do_perfil(nome, projeto, edificio)
    return {"nome": p.nome, "familia": p.familia, "forma": p.forma, "h": p.h / 10, "b": p.b / 10, "tw": p.tw / 10, "tf": p.tf / 10,
            "massa": p.massa, "aco": a.nome, "fy": float(a.fy), "fu": float(a.fu)}


def completar(edificio, projeto, plantas: list[dict], pilares: list[dict], avisos: list[str]) -> None:
    """Põe «perfil» nas vigas e nos lances do pacote e avisa do que não vai como aço."""
    vigas = {v.id: v for pav in edificio.pavimentos for v in pav.vigas if v.perfil}
    caixas: list[str] = []
    for planta in plantas:
        for d in planta["vigas"]:
            v = vigas.get(d["id"])
            if v is None:
                continue
            if pf.perfil(v.perfil).forma in FORMAS:
                d["perfil"] = do_perfil(v.perfil, projeto, edificio)
            else:
                caixas.append(f"{v.nome} ({v.perfil})")
    por_id = {p.id: p for p in edificio.pilares}
    for d in pilares:
        for lc, lance in zip(por_id[d["id"]].lances, d["lances"], strict=True):
            if not lc.perfil:
                continue
            if pf.perfil(lc.perfil).forma in FORMAS:
                lance["perfil"] = do_perfil(lc.perfil, projeto, edificio)
            else:
                caixas.append(f"{d['nome']} ({lc.perfil})")
    if caixas:
        avisos.append(f"{_lista(caixas)}: o TQS só recebe perfis I e U em vigas e pilares; vai a caixa de concreto com as medidas de "
                      "fora do perfil. Corrija a seção no TQS antes de usar os resultados")
    if soltas := edificio.barras_metalicas:
        avisos.append(f"{len(soltas)} barra{'s' if len(soltas) > 1 else ''} de aço fora das plantas "
                      f"({_lista(b.nome for b in soltas)}): o Modelador do TQS não tem barra em qualquer posição; ficam no Estructo, com "
                      "o peso, as cargas e o vento que recebem")
