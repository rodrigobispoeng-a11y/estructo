"""MET.21d (D-3079): o aço do edifício metálico no pacote de ida (`estructo.tqs.ida`). Sem Qt.

A viga e o lance de pilar em perfil I ou U levam a chave «perfil», com a designação, as medidas (cm), as propriedades (cm², cm⁴) e o aço
(fy e fu, MPa): a montagem os lança como seção de aço com material próprio (`tools/tqs_ponte/aco_no_tqs.py`). O que o Modelador do TQS não recebe como barra de aço fica fora ou vai pela
caixa do perfil, sempre com aviso.
"""
from __future__ import annotations

from typing import Any

from estructo.modelo import perfis_metalicos as pf

FORMAS = ("I", "U")                    # as que a ponte lança como aço (D-3079 e D-3361)
LISTA_MAXIMA = 12                      # nomes por aviso


def como_aco(nome: str) -> bool:
    """A ponte só passa uma largura e uma espessura de mesa: o I de mesas diferentes iria como um I simétrico."""
    p = pf.perfil(nome)
    return p.forma in FORMAS and not p.mesas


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
    from estructo.aco.secoes import secao
    p, a, s = pf.perfil(nome), aco_do_perfil(nome, projeto, edificio), secao(nome)
    return {"nome": p.nome, "familia": p.familia, "forma": p.forma, "h": p.h / 10, "b": p.b / 10, "tw": p.tw / 10, "tf": p.tf / 10,
            "massa": p.massa, "area": s.area * 1e4, "ix": s.ix * 1e8, "iy": s.iy * 1e8, "j": s.j * 1e8, "aco": a.nome, "fy": float(a.fy), "fu": float(a.fu)}


def completar(edificio, projeto, plantas: list[dict], pilares: list[dict], avisos: list[str]) -> None:
    """Põe «perfil» nas vigas e nos lances do pacote e avisa do que não vai como aço."""
    vigas = {v.id: v for pav in edificio.pavimentos for v in pav.vigas if v.perfil}
    caixas: list[str] = []
    em_u: dict[str, float] = {}
    for planta in plantas:
        for d in planta["vigas"]:
            v = vigas.get(d["id"])
            if v is None:
                continue
            if como_aco(v.perfil):
                d["perfil"] = do_perfil(v.perfil, projeto, edificio)
                if desconhecido := getattr(v, "_perfil_tqs", ""):
                    d["perfil"]["fora_do_catalogo"] = desconhecido
            else:
                d["perfil_em_caixa"] = v.perfil
                caixas.append(f"{v.nome} ({v.perfil})")
    por_id = {p.id: p for p in edificio.pilares}
    for d in pilares:
        for lc, lance in zip(por_id[d["id"]].lances, d["lances"], strict=True):
            if not lc.perfil:
                continue
            if como_aco(lc.perfil):
                lance["perfil"] = u = do_perfil(lc.perfil, projeto, edificio)
                if u["forma"] == "U":
                    em_u[d["nome"]] = max(em_u.get(d["nome"], 0.0), (u["b"] - u["tw"]) / 2)
            else:
                lance["perfil_em_caixa"] = lc.perfil
                caixas.append(f"{d['nome']} ({lc.perfil})")
    if caixas:
        avisos.append(f"{_lista(caixas)}: a ponte só lança perfis I de mesas iguais e U como aço em vigas e pilares; vai a caixa de concreto com as medidas de "
                      "fora do perfil. Corrija a seção no TQS antes de usar os resultados")
    com_carga = [x.nome for x in (*edificio.pilares, *(v for pav in edificio.pavimentos for v in pav.vigas)) if x.cargas_3d]           # MET.35
    if com_carga or edificio.cargas_de_plano:
        avisos.append(f"{_lista([*com_carga, *(c.nome for c in edificio.cargas_de_plano)])}: as cargas lançadas na estrutura 3D (em barra e em plano) "
                      "não vão ao TQS. Lance-as lá antes de comparar os resultados")
    if em_u:
        avisos.append(f"{_lista(em_u)}: pilar em U vai ao TQS com a alma no ponto do pilar, onde as vigas chegam, até "
                      + f"{max(em_u.values()):.1f}".replace(".", ",") + " cm fora da posição do Estructo; na volta ele retorna ao lugar")
    if soltas := edificio.barras_metalicas:
        avisos.append(f"{len(soltas)} barra{'s' if len(soltas) > 1 else ''} de aço fora das plantas "
                      f"({_lista(b.nome for b in soltas)}): o Modelador do TQS não tem barra em qualquer posição; ficam no Estructo, com "
                      "o peso, as cargas e o vento que recebem")
