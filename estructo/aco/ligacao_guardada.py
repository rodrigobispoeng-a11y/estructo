"""MET.29: a entrada da calculadora «Ligação metálica» como dicionário do arquivo do projeto, e de volta. Sem Qt.

Perfis e aços vão pelo nome, para o projeto acompanhar o catálogo. Campo que falta no arquivo fica com o padrão de `Parametros`.
"""
from __future__ import annotations

import copy
from dataclasses import fields, replace

from estructo.aco import ancoragem as anc
from estructo.aco import base_pilar as bp
from estructo.aco import ligacao_tipos as lt
from estructo.aco.ligacao_mef import Aco, LigacaoInvalida
from estructo.aco.ligacao_portico import Portico
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import na_altura, secao

LIMITE, VAO = 5.0, 5.0                               # %, m: os de partida da calculadora
ESPECIAIS = ("viga", "pilar", "aco_chapa", "furos", "furos_mesa", "ancoragem", "diagonais", "casos", "vao", "outra", "portico", "cone_outro", "vizinhas", "nos", "cantos_vivos")
DA_DIAGONAL = tuple(f.name for f in fields(lt.Diagonal) if f.name != "barra")


def barra(nome: str, perfil: str, aco: str, ponta: int = 0, comprimento: float = 0.0, altura: float = 0.0, reta: str = lt.CIMA, sobe: float = 0.0) -> lt.Barra:
    a = buscar_aco(aco)
    return lt.barra_do_perfil(nome, perfil, Aco(a.nome, a.fy, a.fu), ponta, comprimento, altura, reta, sobe)


def da_barra(b: lt.Barra | None) -> dict | None:
    if b is None:
        return None
    return {"nome": b.nome, "perfil": b.secao.nome, "aco": b.aco.nome, **({"ponta": b.ponta, "comprimento": b.comprimento} if b.comprimento else {}),
            **({"reta": b.reta} if b.comprimento and b.reta != lt.CIMA else {}),
            **({"sobe": b.sobe} if b.sobe else {}),
            **({"altura": round(1000 * b.secao.h, 2)} if b.comprimento and abs(b.secao.h - na_altura(b.secao.nome, float(b.ponta)).h) > 5e-5 else {})}


def guardar(p: lt.Parametros, limite: float = LIMITE, vao: float = VAO) -> dict:
    """`limite` em % e `vao` em m, os da análise; o vão da viga do outro lado é o dela, em `p.outra`."""
    def dos(f):
        return {"d": f.d, "classe": f.classe, "folga": f.folga, "atrito": f.atrito, "posicoes": [list(q) for q in f.posicoes]}
    if p.tipo in lt.SEM_VIGA:                        # o que o tipo não usa fica no padrão: a tela o preenche com qualquer coisa
        p = replace(p, viga=None)
    if p.tipo not in lt.COM_PILAR:
        p = replace(p, pilar=None)
    if p.tipo not in lt.EMENDAS:
        p = replace(p, cone_outro=None)
    if p.tipo == lt.SOLDADA:
        p = replace(p, furos=lt.Furacao())
    if p.tipo not in (lt.EMENDA_TALAS, lt.CANTONEIRAS):
        p = replace(p, furos_mesa=lt.Furacao())
    a = p.ancoragem
    if a is not None:
        a = replace(a, nrk_p=a.nrk_p if a.tipo == anc.PARABOLT else 0.0, tau=a.tau if a.tipo == anc.QUIMICO else anc.Ancoragem.tau)
    d = {f.name: getattr(p, f.name) for f in fields(p) if f.name not in ESPECIAIS}
    d.update(viga=da_barra(p.viga), pilar=da_barra(p.pilar), aco_chapa=p.aco_chapa.nome, furos=dos(p.furos), furos_mesa=dos(p.furos_mesa),
             casos={k: [float(x) for x in v] for k, v in p.casos.items()}, limite=float(limite), vao=float(vao),
             ancoragem={**{f.name: getattr(a, f.name) for f in fields(a) if f.name != "aco"}, "aco": a.aco.nome, "tau": list(a.tau)} if a is not None else None)
    if p.tipo != lt.TRELICA or not p.passo_chapa:            # a guardada antes de haver o critério não o tem, e fica com as medidas exatas
        d.pop("passo_chapa")
    if p.tipo == lt.TRELICA:
        d["diagonais"] = [{**da_barra(q.barra), **{c: getattr(q, c) for c in DA_DIAGONAL}} for q in p.diagonais]
    if not p.mesa_de_baixo:                          # as entradas já guardadas não têm o campo, e a assinatura delas não muda
        d.pop("mesa_de_baixo")
    if p.cone_outro is not None:
        d["cone_outro"] = p.cone_outro
    if p.portico is not None:
        q = p.portico
        d["portico"] = {**{f.name: getattr(q, f.name) for f in fields(q)}, "misula_perfil": q.misula_perfil and q.misula_perfil.nome}
    for campo in ("bloco_dx", "bloco_dy"):          # os que nasceram depois só vão ao arquivo com valor: o resultado das antigas continua valendo
        if not d[campo]:
            del d[campo]
    if p.vizinhas:
        d["vizinhas"] = [[{"nome": v.nome, "x": v.x, "y": v.y, "giro": v.giro, "placa": list(v.placa) if v.placa else None,
                           "chumbadores": [list(q) for q in v.chumbadores]} for v in no] for no in p.vizinhas]
    if p.nos:
        d["nos"] = [{"nome": n.nome, "contorno": [list(q) for q in n.contorno], "t": n.t, "aco": n.aco.nome, "perna": n.perna, "barras": [
            {"nome": b.nome, "eixo": list(b.eixo), "direcao": list(b.direcao), "inicio": list(b.inicio), "lados": list(b.lados), "forcas": dict(b.forcas),
             **({"vista": {f.name: list(x) if isinstance(x := getattr(b.vista, f.name), tuple) else x for f in fields(b.vista)}} if b.vista else {})}
            for b in n.barras]} for n in p.nos]
    if p.outra is not None:
        d["outra"] = guardar(replace(p.outra, mesa_de_baixo=False), limite, p.outra.vao or vao)          # a mesa dela sai da desta (`lt.na_outra_mesa`)
    return d


def ler(d: dict) -> lt.Parametros:
    conhecidos = {f.name for f in fields(lt.Parametros)}
    v = {k: x for k, x in d.items() if k in conhecidos and k not in ESPECIAIS}

    def da(x):
        return barra(x["nome"], x["perfil"], x["aco"], x.get("ponta", 0), x.get("comprimento", 0.0), x.get("altura", 0.0), x.get("reta", lt.CIMA), x.get("sobe", 0.0)) if x else None

    def dos(x):
        campos = {f.name for f in fields(lt.Furacao)}
        return lt.Furacao(**{**{k: q for k, q in x.items() if k in campos}, "posicoes": [tuple(q) for q in x.get("posicoes", ())]}) if x else lt.Furacao()
    try:
        v.update(viga=da(d.get("viga")), pilar=da(d.get("pilar")), furos=dos(d.get("furos")), furos_mesa=dos(d.get("furos_mesa")),
                 casos={k: tuple(x) for k, x in d.get("casos", {}).items()}, cone_outro=d.get("cone_outro"),
                 diagonais=[lt.Diagonal(da(x), **{c: x[c] for c in DA_DIAGONAL if c in x}) for x in d.get("diagonais", ())])
        if d.get("aco_chapa"):
            a = buscar_aco(d["aco_chapa"])
            v["aco_chapa"] = Aco(a.nome, a.fy, a.fu)
        if a := d.get("ancoragem"):
            campos = {f.name for f in fields(anc.Ancoragem)}
            aco = next(x for x in (*anc.ACOS[a["tipo"]], bp.A36) if x.nome == a["aco"])
            v["ancoragem"] = anc.Ancoragem(**{**{k: q for k, q in a.items() if k in campos}, "aco": aco, "tau": tuple(a["tau"])})
        v["vizinhas"] = tuple(tuple(lt.Vizinha(q["nome"], q["x"], q["y"], q["giro"], q["placa"] and tuple(q["placa"]), tuple(map(tuple, q["chumbadores"])))
                                    for q in no) for no in d.get("vizinhas", ()))
        v["nos"] = tuple(lt.NoNaBase(n["nome"], tuple(map(tuple, n["contorno"])), n["t"], Aco(a.nome, a.fy, a.fu), n["perna"], tuple(
            lt.BarraNaBase(b["nome"], *(tuple(b[k]) for k in ("eixo", "direcao", "inicio", "lados")), {k: float(x) for k, x in b["forcas"].items()},
                           lt.PontaNaVista(**{k: tuple(x) if isinstance(x, list) else x for k, x in b["vista"].items()}) if b.get("vista") else None) for b in n["barras"]))
            for n in d.get("nos", ()) for a in (buscar_aco(n["aco"]),))
        if outra := d.get("outra"):
            v["outra"] = replace(ler(outra), vao=outra.get("vao", VAO))
        if q := d.get("portico"):
            campos = {f.name for f in fields(Portico)}
            v["portico"] = Portico(**{**{k: x for k, x in q.items() if k in campos}, "misula_perfil": secao(q["misula_perfil"]) if q.get("misula_perfil") else None})
        return lt.Parametros(**v)
    except (KeyError, StopIteration, TypeError, ValueError) as erro:
        raise LigacaoInvalida(f"a ligação guardada não se lê mais: {erro}") from None


def casos_da_outra(d: dict) -> dict:
    return (d.get("outra") or {}).get("casos", {})


def por_a_outra(d: dict, casos: dict, detalhe_proprio: bool = False) -> None:
    """Os esforços da viga do outro lado do apoio. Com o mesmo perfil e nível ela tem o mesmo detalhe: é a entrada `d` com os esforços dela, e sem casos `d` fica de um
    lado só. Com `detalhe_proprio`, o que já está em `d["outra"]` continua, e só os esforços mudam."""
    if detalhe_proprio:
        d["outra"]["casos"] = {k: [float(x) for x in casos.get(k, (0.0,) * 6)] for k in d["casos"]}
        return
    d.pop("outra", None)
    if casos:
        if d.get("apoio") == lt.ALMA:                # atrás da alma do pilar está a outra viga
            d["enrijecedores"] = 0.0
        d["outra"] = {**copy.deepcopy(d), "casos": {k: [float(x) for x in casos.get(k, (0.0,) * 6)] for k in d["casos"]}}
        d["outra"].pop("mesa_de_baixo", None)


def montar(d: dict):
    """A `Ligacao` pronta para o cálculo, como a calculadora a monta."""
    g = lt.montar(ler(d))
    g.limite, g.vao = d.get("limite", LIMITE) / 100, d.get("vao", VAO)
    return g
