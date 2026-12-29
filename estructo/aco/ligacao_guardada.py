"""MET.29: a entrada da calculadora «Ligação metálica» como dicionário do arquivo do projeto, e de volta. Sem Qt.

Perfis e aços vão pelo nome, para o projeto acompanhar o catálogo. Campo que falta no arquivo fica com o padrão de `Parametros`.
"""
from __future__ import annotations

import copy
from dataclasses import asdict, fields, replace

from estructo.aco import ancoragem as anc
from estructo.aco import base_pilar as bp
from estructo.aco import ligacao_assento as ass
from estructo.aco import ligacao_contravento as cv
from estructo.aco import ligacao_livres as ll
from estructo.aco import ligacao_tipos as lt
from estructo.aco.ligacao_emendas import Emenda
from estructo.aco.ligacao_mef import Aco, LigacaoInvalida
from estructo.aco.ligacao_mesas import Mesas
from estructo.aco.ligacao_portico import Portico
from estructo.aco.ligacao_reforcos import Reforcos
from estructo.aco.ligacao_topo_viga import NaViga
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import na_altura, secao

LIMITE, VAO = 5.0, 5.0                               # %, m: os de partida da calculadora
ESPECIAIS = ("viga", "pilar", "aco_chapa", "furos", "furos_mesa", "ancoragem", "diagonais", "casos", "vao", "outra", "portico", "mesas", "cone_outro", "livres", "cortes",
             "contra", "assento", "reforcos", "chave_cruz", "emenda", "na_viga", "vizinhas", "nos", "cantos_vivos")
DAS_CHAPAS = ("chapas", "t_topo", "t_pe", "pe", "sobra_topo", "inclinacao_outra")               # do `Assento`, só das duas vigas com chapas de topo em cima do pilar
DA_DIAGONAL = tuple(f.name for f in fields(lt.Diagonal) if f.name not in ("barra", "redonda"))
DA_MET14L2 = ("etapa", "faces", "nas_mesas", "recuo", "divisoria", "gabarito", "na_livre", "sobe")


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
    if p.tipo not in (lt.EMENDA_TALAS, lt.CANTONEIRAS, lt.CHAPAS_DE_MESA, lt.ASSENTO, lt.CANTO, lt.EMENDA_PILAR, lt.EMENDA_L) and not ass.com_chapas(p):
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
    if p.tipo in lt.COM_DIAGONAIS:
        d["diagonais"] = [{**da_barra(q.barra), **{c: getattr(q, c) for c in DA_DIAGONAL}} for q in p.diagonais]
    if not p.mesa_de_baixo:                          # as entradas já guardadas não têm o campo, e a assinatura delas não muda
        d.pop("mesa_de_baixo")
    if not p.outra_espelhada:
        d.pop("outra_espelhada")
    if not p.banzo_acaba or p.tipo != lt.TRELICA:
        d.pop("banzo_acaba")
    if p.fim_do_pilar is None:
        d.pop("fim_do_pilar")
    if p.cone_outro is not None:
        d["cone_outro"] = p.cone_outro
    if p.portico is not None:
        q = p.portico
        d["portico"] = {**{f.name: getattr(q, f.name) for f in fields(q)}, "misula_perfil": q.misula_perfil and q.misula_perfil.nome}
    if p.contra is not None:
        d["contra"] = {**{f.name: getattr(p.contra, f.name) for f in fields(cv.Contravento)}, "furos": dos(p.contra.furos), "segunda": da_barra(p.contra.segunda)}
        d["diagonais"] = [{**da_barra(x.barra), "angulo": x.angulo, "n": x.n, "gabarito": x.gabarito, "pecas": x.pecas, **({"redonda": asdict(x.redonda)} if x.redonda else {})}
                          for x in p.diagonais]
    if p.assento is not None:
        d["assento"] = {c: x for c, x in asdict(p.assento).items() if p.assento.chapas or c not in DAS_CHAPAS}
    if p.na_viga is not None:
        d["na_viga"] = asdict(p.na_viga)
    if p.reforcos:
        d["reforcos"] = asdict(p.reforcos)
    if p.tipo == lt.BASE and p.chave_cruz:
        d["chave_cruz"] = True
    if p.emenda is not None:
        d["emenda"] = asdict(p.emenda)
    if p.mesas is not None:
        d["mesas"] = {**{f.name: getattr(p.mesas, f.name) for f in fields(Mesas)}, "furos_tampa": dos(p.mesas.furos_tampa)}
    if p.emenda is not None:                         # só quando mudados: a assinatura das emendas já guardadas não muda
        d["emenda"] = {k: v for k, v in d["emenda"].items() if k not in DA_MET14L2 or v != getattr(Emenda, k)}
    d.update({nome: [asdict(x) for x in lista] for nome, lista in (("livres", p.livres), ("cortes", p.cortes)) if lista})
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
        d["outra"] = guardar(replace(p.outra, mesa_de_baixo=False, outra_espelhada=False, fim_do_pilar=None), limite, p.outra.vao or vao)          # a mesa dela sai da desta (`lt.na_outra_mesa`)
    if not p.eletrodo:
        d.pop("eletrodo")
    return d


def ler(d: dict) -> lt.Parametros:
    conhecidos = {f.name for f in fields(lt.Parametros)}
    v = {k: x for k, x in d.items() if k in conhecidos and k not in ESPECIAIS}

    def da(x):
        return barra(x["nome"], x["perfil"], x["aco"], x.get("ponta", 0), x.get("comprimento", 0.0), x.get("altura", 0.0), x.get("reta", lt.CIMA), x.get("sobe", 0.0)) if x else None

    def da_lista(nome):
        a = buscar_aco(nome)
        return Aco(a.nome, a.fy, a.fu)

    def dos(x):
        campos = {f.name for f in fields(lt.Furacao)}
        return lt.Furacao(**{**{k: q for k, q in x.items() if k in campos}, "posicoes": [tuple(q) for q in x.get("posicoes", ())]}) if x else lt.Furacao()
    try:
        v.update(viga=da(d.get("viga")), pilar=da(d.get("pilar")), furos=dos(d.get("furos")), furos_mesa=dos(d.get("furos_mesa")),
                 casos={k: tuple(x) for k, x in d.get("casos", {}).items()}, cone_outro=d.get("cone_outro"),
                 diagonais=[lt.Diagonal(da(x), **{c: x[c] for c in DA_DIAGONAL if c in x}) for x in d.get("diagonais", ()) if not d.get("contra")])
        if d.get("aco_chapa"):
            v["aco_chapa"] = da_lista(d["aco_chapa"])
        if a := d.get("ancoragem"):
            campos = {f.name for f in fields(anc.Ancoragem)}
            aco = bp.A36 if a["aco"] == bp.A36.nome and a["tipo"] == anc.PARABOLT else anc.aco_do(a["tipo"], a["aco"])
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
        if m := d.get("mesas"):
            campos = {f.name for f in fields(Mesas)}
            v["mesas"] = Mesas(**{**{k: x for k, x in m.items() if k in campos}, "furos_tampa": dos(m.get("furos_tampa"))})
        if q := d.get("assento"):
            campos = {f.name for f in fields(ass.Assento)}
            v["assento"] = ass.Assento(**{k: x for k, x in q.items() if k in campos})
        if q := d.get("na_viga"):
            campos = {f.name for f in fields(NaViga)}
            v["na_viga"] = NaViga(**{k: x for k, x in q.items() if k in campos})
        if q := d.get("reforcos"):
            campos = {f.name for f in fields(Reforcos)}
            v["reforcos"] = Reforcos(**{k: x for k, x in q.items() if k in campos})
        v["chave_cruz"] = bool(d.get("chave_cruz"))
        if q := d.get("emenda"):
            campos = {f.name for f in fields(Emenda)}
            v["emenda"] = Emenda(**{k: x for k, x in q.items() if k in campos})
        if c := d.get("contra"):
            campos, da_ponta = {f.name for f in fields(cv.Contravento)}, {f.name for f in fields(cv.PontaDaRedonda)}
            v["contra"] = cv.Contravento(**{**{k: x for k, x in c.items() if k in campos}, "furos": dos(c.get("furos")), "segunda": da(c.get("segunda"))})
            v["diagonais"] = [lt.Diagonal(cv.barra(x["nome"], x["perfil"], da_lista(x["aco"])), x["angulo"], x["n"], x.get("gabarito"), x.get("pecas", 2),
                                          redonda=cv.PontaDaRedonda(**{k: q for k, q in x["redonda"].items() if k in da_ponta}) if x.get("redonda") else None) for x in d["diagonais"]]
        for nome, tipo in (("livres", ll.Enrijecedor), ("cortes", ll.Corte)):
            campos = {f.name for f in fields(tipo)}
            v[nome] = [tipo(**{k: q for k, q in x.items() if k in campos}) for x in d.get(nome, ())]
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
        if d.get("reforcos"):                        # o mesmo, atrás da alma da viga
            d["reforcos"]["atras"] = 0.0
        d["outra"] = {**copy.deepcopy({k: v for k, v in d.items() if k not in ("livres", "cortes", "mesa_de_baixo", "outra_espelhada", "fim_do_pilar")}), "casos": {k: [float(x) for x in casos.get(k, (0.0,) * 6)] for k in d["casos"]}}


def montar(d: dict):
    """A `Ligacao` pronta para o cálculo, como a calculadora a monta."""
    g = lt.montar(ler(d))
    g.limite, g.vao = d.get("limite", LIMITE) / 100, d.get("vao", VAO)
    return g
