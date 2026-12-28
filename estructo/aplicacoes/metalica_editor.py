"""As ações do editor de desenho metálico que olham o desenho inteiro (MET.30): marcar todas as peças e arrumar as marcas. Sem Qt."""
from __future__ import annotations

import copy
import math

from estructo.aplicacoes.metalica_folha import N_MARCA
from estructo.aplicacoes.metalica_vistas import Ocupado
from estructo.desenho import comandos_documento as cd
from estructo.desenho import cotas_metalica as cm
from estructo.desenho import documento as dd
from estructo.desenho import simbolos_metalica as sm
from estructo.desenho.fonte_romans import largura_do_texto
from estructo.modelo.elementos import DesenhoPlanta

DISTANCIAS_MM = (5.0, 7.0, 9.5, 12.0, 15.0, 19.0, 24.0)


# --- o que está marcado ---------------------------------------------------------------------------------------------------
def _textos_das_marcas(doc) -> list[str]:
    saida = []
    for o in doc.objetos:
        d = o.anotacao
        if d is not None and (d.tipo in ("Marca", "Chamada") or d.tipo == "Texto" and o.conjunto.startswith(cm.MARCA)):
            saida.append(d.texto)
    return saida


def _citada(marca: str, textos) -> bool:
    """A marca aparece como palavra num dos textos: «2x CH1 (L.A.)» cita CH1, não CH11."""
    def palavras(t: str) -> str:
        return f" {' '.join(t.replace('(', ' ').replace(')', ' ').replace(',', ' ').split())} "
    return any(palavras(marca) in palavras(t) for t in textos)          # a do perfil soldado na chapa tem várias: «L 1.1/2" × 1/8" C=880»


def pecas(doc) -> list[dict]:
    """Uma linha por marca do desenho: {marca, tipo, solda, quantas vezes aparece, marcada}."""
    textos, por = _textos_das_marcas(doc), {}
    for x in (doc.aplicacao or {}).get("pecas_no_desenho") or ():
        q = por.setdefault(x["marca"], {"marca": x["marca"], "tipo": x["tipo"], "solda": x.get("solda"), "vezes": 0, "caixa": x["caixa"]})
        q["vezes"] += 1
    return [{**q, "marcada": _citada(q["marca"], textos)} for q in por.values()]


# --- onde cabe --------------------------------------------------------------------------------------------------------------
def _ocupado(doc, fora=frozenset()) -> Ocupado:
    oc, mm = Ocupado(), doc.escala / 1000.0
    for o in doc.objetos:
        if o.id in fora:
            continue
        q, d = o.primitiva, o.anotacao
        if q is not None and q.tipo in ("Linha", "Polilinha"):
            pts = [tuple(x) for x in q.pontos]
            for a, b in zip(pts, [*pts[1:], pts[0]] if q.fechada else pts[1:]):
                oc.reta(a, b)
        elif d is not None:
            partes = cm.partes(doc, d)
            for linha in partes.linhas if partes is not None else ():
                for a, b in zip(linha, linha[1:]):
                    oc.reta(a, b)
            textos = partes.textos if partes is not None else [(d.texto, tuple(d.pontos[0]), d.altura_texto, "esquerda", d.angulo)] if d.tipo == "Texto" else []
            for t, (x, y), h, alinhar, angulo in textos:
                w = largura_do_texto(t, h) * mm
                u0 = {"centro": -w / 2, "direita": -w}.get(alinhar, 0.0)
                c, s = math.cos(angulo), math.sin(angulo)
                pts = [(x + c * u - s * v, y + s * u + c * v) for u in (u0, u0 + w) for v in (0.0, h * mm)]
                oc.caixa(min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))
        elif (c := dd.caixa_objeto(o)) is not None:
            oc.caixa(*c)
    return oc


def caixa_da_marca(d, mm: float) -> tuple:
    p = sm.partes(d, mm)
    pts = []
    for t, (x, y), h, alinhar, _a in p.textos:
        w = largura_do_texto(t, h) * mm
        u0 = x + {"centro": -w / 2, "direita": -w}.get(alinhar, 0.0)
        pts += [(u0, y), (u0 + w, y + h * mm)]
    if d.conteudo.get("moldura") not in (sm.MOLDURAS[0], sm.MOLDURAS[1]) and d.tipo == "Marca" and p.linhas:
        pts += p.linhas[0]
    if d.tipo == "Solda":                                   # o símbolo todo, com a linha de referência; a de chamada, não
        joelho = tuple(d.pontos[-1])
        de = max((k for k, x in enumerate(p.linhas) if tuple(x[0]) == joelho and abs(x[1][1] - joelho[1]) < 1e-9), default=0)     # a de chamada vem antes
        pts += [q for x in p.linhas[de:] for q in x]
    if not pts:
        pts = [q for x in p.linhas for q in x]
    f = 0.8 * mm
    return min(q[0] for q in pts) - f, min(q[1] for q in pts) - f, max(q[0] for q in pts) + f, max(q[1] for q in pts) + f


def melhor_lugar(doc, d, oc: Ocupado, das_linhas: float = 1.0) -> tuple[float, tuple]:
    """(peso, joelho) do lugar mais livre em volta da ponta da anotação; peso perto de 0: nada ali. `das_linhas`: quanto pesa cada linha do
    desenho sob a anotação."""
    mm, alvo, melhor = doc.escala / 1000.0, tuple(d.pontos[0]), None
    teste, pontas = copy.deepcopy(d), [tuple(q) for q in d.pontos[:sm.setas(d)]]
    for n, dist in enumerate(DISTANCIAS_MM):
        for k in range(16):
            a = math.pi / 8 * k + math.pi / 16
            joelho = (alvo[0] + dist * mm * math.cos(a), alvo[1] + dist * mm * math.sin(a))
            teste.pontos = [*pontas, joelho]
            caixa = caixa_da_marca(teste, mm)
            v = oc.peso(caixa) + (das_linhas - 1.0) * oc.linhas(caixa) + 1.5 * sum(oc.cruza(q, joelho) for q in pontas) + 0.35 * n
            v += 0.15 * (1 - (math.cos(a) + math.sin(a)) / 1.42) + 0.2 * (abs(math.cos(a)) < 0.25)
            if melhor is None or v < melhor[0]:
                melhor = (v, joelho)
        if melhor[0] < 1.0:
            break
    return melhor


def reservar(doc, d, oc: Ocupado) -> None:
    """A anotação, no lugar em que está, passa a ocupar o desenho."""
    oc.caixa(*caixa_da_marca(d, doc.escala / 1000.0))
    for q in d.pontos[:sm.setas(d)]:
        oc.reta(tuple(q), tuple(d.pontos[-1]))


def lugar_livre(doc, d, oc: Ocupado) -> tuple:
    """O joelho da anotação no lugar mais livre em volta da ponta dela; reserva o lugar em `oc`."""
    _v, joelho = melhor_lugar(doc, d, oc)
    posta = copy.deepcopy(d)
    posta.pontos = [*(tuple(q) for q in d.pontos[:sm.setas(d)]), joelho]
    reservar(doc, posta, oc)
    return joelho


# --- as ações ---------------------------------------------------------------------------------------------------------------
def marcar_todas(doc, moldura: str = "", com_solda: bool = False) -> cd.DiferencaDocumento:
    """A marca de cada peça que ainda não tem uma no desenho; `com_solda`: o símbolo de solda de cada peça soldada que não o tem."""
    oc, novos = _ocupado(doc), []
    if com_solda:
        ids = {o.id for o in doc.objetos}
        no_corte = {m for m, i in ((doc.aplicacao or {}).get("soldas_dos_cortes") or {}).items() if i in ids}       # MET.37: já indicadas num corte
        ja = [x for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Solda" for x in o.anotacao.pontos[:sm.setas(o.anotacao)]]
        faltam = [q for q in pecas(doc) if q["solda"] and q["marca"] not in no_corte and not any(q["caixa"][0] - 1e-4 <= x <= q["caixa"][2] + 1e-4 and q["caixa"][1] - 1e-4 <= y <= q["caixa"][3] + 1e-4
                                                                 for x, y in ja)]
    else:
        faltam = [q for q in pecas(doc) if not q["marcada"]]
    if not faltam:
        raise cd.ComandoRecusado("todas as peças soldadas deste desenho já têm o símbolo" if com_solda else "todas as peças deste desenho já têm marca")
    from estructo.aplicacoes.metalica_folha import N_SOLDA
    for q in faltam:
        x0, y0, x1, y1 = q["caixa"]
        comum = {"altura_texto": 2.0, "id": dd._novo_id()}
        if com_solda:                                        # a ponta na borda de baixo da peça, onde está o filete
            d = DesenhoPlanta(tipo="Solda", pontos=[(x1, y0), (x1 + 1.0, y0)], conteudo=copy.deepcopy(q["solda"]), **comum)
        else:
            alvo = (x0 + 0.5 * (x1 - x0), y0 + 0.75 * (y1 - y0))
            d = DesenhoPlanta(tipo="Marca", pontos=[alvo, (alvo[0] + 1.0, alvo[1])], texto=q["marca"],
                              conteudo={"moldura": moldura or sm.MOLDURAS[0], "origem": "peca", "modelo": "<marca>"}, **comum)
        d.pontos = [d.pontos[0], lugar_livre(doc, d, oc)]
        novos.append(dd.ObjetoDesenho(nivel=N_SOLDA if com_solda else N_MARCA, anotacao=d))
    dif = cd.criar(doc, novos)
    return cd.DiferencaDocumento("Símbolos de solda do modelo" if com_solda else "Marcar todas as peças", doc.id, criados=dif.criados)


def arrumar_marcas(doc, ids=()) -> cd.DiferencaDocumento:
    """As marcas e os símbolos de solda (os escolhidos, ou todos os do editor) no lugar mais livre; a ponta não sai de onde está."""
    escolhidos = set(ids)
    alvo = [o for o in doc.editaveis() if o.anotacao is not None and o.anotacao.tipo in ("Marca", "Solda") and len(o.anotacao.pontos) > 1
            and not o.conjunto and (not escolhidos or o.id in escolhidos)]
    if not alvo:
        raise cd.ComandoRecusado("não há marcas com linha para arrumar; as da folha entram na conta quando você as edita")
    oc, alterados = _ocupado(doc, {o.id for o in alvo}), []
    for o in alvo:
        depois = copy.deepcopy(o)
        if depois.anotacao.tipo == "Solda":                  # no lugar novo, o trecho sai para longe da ponta
            depois.anotacao.conteudo.pop("sentido", None)
        depois.anotacao.pontos = [*(tuple(q) for q in o.anotacao.pontos[:sm.setas(o.anotacao)]), lugar_livre(doc, depois.anotacao, oc)]
        if math.dist(depois.anotacao.pontos[-1], o.anotacao.pontos[-1]) > 1e-6:
            alterados.append(cd.EntradaDocumento(o.id, antes=copy.deepcopy(o), depois=depois))
    if not alterados:
        raise cd.ComandoRecusado("as marcas já estão no lugar mais livre")
    return cd.DiferencaDocumento("Arrumar marcas", doc.id, alterados=tuple(alterados))
