"""AS.6j: o que o piso metálico guarda e o que ele avisa quando se refaz por causa de outra peça, com os parâmetros de antes. Sem Qt.

O que foi mudado à mão nas chapas (D-4436), a cota das barras do requadro (D-4434), o grampo que ficou sem lugar (D-4435) e se alguma barra foi virada
no edifício (D-4438).
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import pecas_soldadas as ps

DA_PECA = re.compile(r"PL\d+\.\d+")
FIXACAO = re.compile(r"(PL\d+\.\d+)(?:PF|CB)")
DO_REQUADRO = re.compile(r"A\d+([LT])\d+")
PERTO = 0.05                     # m, da borda da chapa de antes em que a refeita ainda é a mesma
IGUAL = 1e-4                     # m
NERVURA = "N"
MUDAM_NA_MAO = ("furos", "oblongos", "escareados")


@dataclass
class Recado:
    """O que o comando que refaz macros tem a contar a quem o deu, e o que ele mesmo mudou."""
    edificio: object = None                                          # como estava antes do comando
    textos: dict[str, None] = field(default_factory=dict)            # em ordem e sem repetir
    sem_lugar: dict[str, set[str]] = field(default_factory=dict)     # id do piso → as peças com uma ponta sem grampo ou parafuso
    levadas: set[str] = field(default_factory=set)                   # as barras cuja cota o próprio comando mudou

    def dizer(self, texto: str) -> None:
        self.textos[texto] = None


def grupo(chave: str) -> str:
    """O tipo da chapa na macro: "PL" a peça do piso, "R" o rodapé, "G" a chapinha do grampo, "N" a nervura e "CH" a chapa do requadro."""
    resto = DA_PECA.sub("", chave, count=1)
    return re.sub(r"\d", "", resto) if resto != chave and resto else "PL" if resto != chave else "CH"


# --- a cota ------------------------------------------------------------------------------------------------------------------------
def subida(velhas: dict, novas: dict) -> float:
    """m que as peças do piso sobem das chapas `velhas` às `novas` (chave → chapa): o mais comum, que uma pode ter sido movida à mão."""
    zs = Counter(round(novas[k].origem[2] - q.origem[2], 4) for k, q in velhas.items() if k in novas and grupo(k) == "PL")
    return zs.most_common(1)[0][0] if zs else 0.0


# --- as chapas mudadas à mão -------------------------------------------------------------------------------------------------------
def _meio(c) -> np.ndarray:
    p = np.array(c.contorno, float)
    return np.array(c.origem, float) + np.array([c.u, c.v]).T @ ((p.min(axis=0) + p.max(axis=0)) / 2)


def _no_plano(c, ponto) -> tuple[float, float, float]:
    """(x, y, distância ao plano) do `ponto` nos eixos da chapa `c`."""
    w = np.asarray(ponto, float) - c.origem
    return float(w @ c.u), float(w @ c.v), float(w @ np.asarray(c.normal, float))


def _mesmos_eixos(a, b) -> bool:
    return float(np.dot(a.u, b.u)) > 0.999 and float(np.dot(a.v, b.v)) > 0.999


def _era(nova, velhas: list, sobe: float):
    """A chapa de antes, das `velhas`, que estava no lugar da `nova`; None em lugar novo."""
    meio, achadas = _meio(nova) - (0.0, 0.0, sobe), []
    for q in velhas:
        x, y, z = _no_plano(q, meio)
        p = np.array(q.contorno, float)
        (x0, y0), (x1, y1) = p.min(axis=0) - PERTO, p.max(axis=0) + PERTO
        if x0 <= x <= x1 and y0 <= y <= y1 and abs(z) <= PERTO:
            achadas.append((math.dist(_meio(q), meio), len(achadas), q))
    return min(achadas)[2] if achadas else None


def _mesma_forma(a, b, sobe: float = 0.0) -> bool:
    """Se a chapa `b` é a `a` levada `sobe` m para cima."""
    return len(a.contorno) == len(b.contorno) and _mesmos_eixos(a, b) and not a.dobras and not b.dobras \
        and math.dist((*a.origem[:2], a.origem[2] + sobe), b.origem) < IGUAL and all(math.dist(p, q) < IGUAL for p, q in zip(a.contorno, b.contorno))


def _mesmo_contorno(a, b, sobe: float = 0.0) -> bool:
    """Idem, pelos cantos no espaço: a chapa do piso espelhado tem outros eixos e outra chave na macro refeita."""
    if len(a.contorno) != len(b.contorno) or a.dobras or b.dobras:
        return False
    p, q = (np.array([c.ponto(*x) for x in c.contorno]) + (0.0, 0.0, mais) for c, mais in ((a, sobe), (b, 0.0)))
    if np.abs(p.min(axis=0) - q.min(axis=0)).max() > IGUAL or np.abs(p.max(axis=0) - q.max(axis=0)).max() > IGUAL:
        return False
    longe = np.linalg.norm(p[:, None] - q[None], axis=2)
    return bool(longe.min(axis=0).max() < IGUAL and longe.min(axis=1).max() < IGUAL)


def _nos_eixos_da(nova, velha, campo: str, resto: list) -> list:
    """O que segue o centro de um furo da `velha`, nos eixos da `nova`: o oblongo aponta para o mesmo lado e o escareado fica na mesma face do piso."""
    if campo == "oblongos":
        largura, comprimento, angulo = resto
        rumo = math.cos(math.radians(angulo)) * np.array(velha.u) + math.sin(math.radians(angulo)) * np.array(velha.v)
        return [largura, comprimento, round(math.degrees(math.atan2(float(rumo @ nova.v), float(rumo @ nova.u))) % 180.0, 6) % 180.0]
    if campo == "escareados" and np.dot(velha.normal, nova.normal) < 0:
        return [*resto[:-1], ps.CHANFRO_ATRAS if resto[-1] == ps.CHANFRO_NA_FRENTE else ps.CHANFRO_NA_FRENTE]
    return resto


def _levar_furos(velhas: dict, novas: dict, sobe: float) -> list[str]:
    """Põe nas `novas` os furos abertos à mão nas `velhas`, no mesmo lugar do piso; devolve os nomes das chapas que perderam algum."""
    from shapely.geometry import Point, Polygon
    perderam = []
    contornos = {k: Polygon(q.contorno) for k, q in novas.items()} if any(getattr(q, campo) for q in velhas.values() for campo in MUDAM_NA_MAO) else {}
    for campo in MUDAM_NA_MAO:
        if any(getattr(q, campo) for q in novas.values()):               # estes são da macro
            continue
        for velha in velhas.values():
            for x, y, *resto in getattr(velha, campo):
                raio = (resto[1] if campo == "oblongos" else resto[0]) / 2000.0
                onde = np.array(velha.origem) + x * np.array(velha.u) + y * np.array(velha.v) + (0.0, 0.0, sobe)
                for k, nova in novas.items():
                    a, b, z = _no_plano(nova, onde)
                    if abs(z) <= PERTO and abs(np.dot(velha.normal, nova.normal)) > 0.999 and contornos[k].contains(Point(a, b).buffer(raio)):
                        setattr(nova, campo, [*getattr(nova, campo), (round(a, 7), round(b, 7), *_nos_eixos_da(nova, velha, campo, resto))])
                        break
                else:
                    perderam.append(velha.nome)
    return perderam


def _formas_perdidas(ident: str, novas: dict, recado: Recado) -> list[str]:
    """Os nomes das peças do piso `ident` que tinham, antes do comando, uma forma que não é a da macro e que não a têm mais: mudadas à mão, ou de quando havia
    outra coisa em volta delas. Só quando alguma peça mudou é que se pede à macro a forma de antes."""
    from estructo.modelo.macros_piso import so_as_pecas
    c = next((x for x in recado.edificio.conjuntos_metalicos if x.id == ident), None) if recado.edificio is not None else None
    if c is None:
        return []
    ids = {i: k for k, i in c.criadas.items() if grupo(k) == "PL"}
    eram = {ids[q.id]: q for q in recado.edificio.chapas_metalicas if q.id in ids}
    sobe = subida(eram, novas)
    pecas = [q for k, q in novas.items() if grupo(k) == "PL"]
    mudaram = [q for q in eram.values() if not any(_mesmo_contorno(q, x, sobe) for x in pecas)]
    macro = so_as_pecas(c, recado.edificio) if mudaram else {}
    return [q.nome for q in mudaram if macro and not any(_mesmo_contorno(q, x) for x in macro.values())]


def guardar_chapas(ident: str, velhas: dict, novas: dict, recado: Recado | None) -> None:
    """As chapas `novas` do piso refeito com o aço, os furos e as bordas que as `velhas` tinham à mão (chave → chapa)."""
    sobe, voltaram = subida(velhas, novas), {"os furos": [], "os chanfros": [], "a espessura": [], "a forma": _formas_perdidas(ident, novas, recado) if recado is not None else []}
    por_grupo: dict[str, tuple[dict, dict]] = {}
    for k, q in velhas.items():
        por_grupo.setdefault(grupo(k), ({}, {}))[0][k] = q
    for k, q in novas.items():
        por_grupo.setdefault(grupo(k), ({}, {}))[1][k] = q
    for qual, (antes, agora) in por_grupo.items():
        if not antes or not agora:
            continue
        voltaram["os furos"] += _levar_furos(antes, agora, sobe)
        acos, da_macro = {q.aco for q in antes.values()}, {q.aco for q in agora.values()}
        grossuras = set() if qual == NERVURA else {q.espessura for q in antes.values()} ^ {q.espessura for q in agora.values()}
        na_borda = any(q.bordas or q.biseis for q in antes.values())
        if acos != da_macro or grossuras or na_borda:
            lista = list(antes.values())
            for nova in agora.values():
                era = _era(nova, lista, sobe)
                if era is None:
                    nova.aco = next(iter(acos)) if len(acos) == 1 else nova.aco
                    continue
                nova.aco = era.aco
                if grossuras and abs(era.espessura - nova.espessura) > 1e-6:
                    voltaram["a espessura"].append(era.nome)
                if na_borda and _mesma_forma(era, nova, sobe):
                    nova.bordas, nova.biseis = nova.bordas or list(era.bordas), nova.biseis or list(era.biseis)
                elif era.bordas or era.biseis:
                    voltaram["os chanfros"].append(era.nome)
    if recado is not None:
        for o_que, nomes in voltaram.items():
            if nomes := list(dict.fromkeys(nomes)):
                quais = ", ".join(nomes[:3]) + (f" e mais {len(nomes) - 3}" if len(nomes) > 3 else "")
                if o_que == "a forma":
                    recado.dizer(f"{quais}: a forma mudou ao refazer o piso. Se ela tinha sido alterada à mão, confira.")
                    continue
                recado.dizer(f"{quais}: {o_que} mudad{'os' if o_que.startswith('os ') else 'a'} à mão se perde{'ram' if o_que.startswith('os ') else 'u'} ao refazer o piso.")


# --- o grampo sem lugar ------------------------------------------------------------------------------------------------------------
def _fixacoes(edificio, ident: str) -> Counter:
    """Peça → quantos parafusos e chumbadores a prendem."""
    grupos, saida = {g.id: g for g in edificio.parafusos_metalicos}, Counter()
    for c in edificio.conjuntos_metalicos:
        for k, i in c.criadas.items() if c.id == ident else ():
            if i in grupos and (m := FIXACAO.fullmatch(k)):
                saida[m[1]] += len(grupos[i].lugares)
    return saida


def com_os_avisos(edificio, dif, recado: Recado, de_antes=()):
    """A diferença com os avisos do `recado` depois dos `de_antes`: das peças do piso com uma ponta sem lugar, só as que perderam algum parafuso agora (D-4435)."""
    from estructo.modelo.guarda_corpo_no_piso import como_fica
    agora = como_fica(edificio, dif) if any(recado.sem_lugar.values()) else None
    existiam = {c.id for c in edificio.conjuntos_metalicos}
    for ident, pecas in recado.sem_lugar.items():
        if not pecas or ident not in existiam:
            continue
        c = next((x for x in agora.conjuntos_metalicos if x.id == ident), None)
        if c is None:
            continue
        antes, depois = _fixacoes(edificio, ident), _fixacoes(agora, ident)
        perderam = {k: antes[k] - depois[k] for k in sorted(pecas) if antes[k] > depois[k]}
        if perderam:
            from estructo.modelo.conjuntos_metalicos import DE_GRADE
            n, nome = sum(perderam.values()), "grampo" if c.parametros.get("piso", DE_GRADE) == DE_GRADE else "parafuso"
            recado.dizer(f"{c.nome} ficou sem lugar para {n} {nome}{'s' if n > 1 else ''} em {', '.join(perderam)}: prenda essa ponta na obra.")
    todos = tuple(dict.fromkeys((*de_antes, *dif.avisos, *recado.textos)))
    return dif if todos == dif.avisos else replace(dif, avisos=todos)


# --- as barras viradas -------------------------------------------------------------------------------------------------------------
def _familia(chave: str) -> str:
    m = DO_REQUADRO.fullmatch(chave)
    return m[1] if m else NERVURA


def nada_virado(antes, agora, minhas: dict, feitas: dict) -> bool:
    """Se dá para ver, sem gerar a macro de `antes` outra vez, que nenhuma das barras dela no edifício (`minhas`: chave → barra) foi virada (D-4438). No piso as
    barras ao longo do vão correm todas para um lado, as travessas todas para outro, e a seção fica em pé: basta comparar com uma da mesma família das
    `feitas`, se os cantos do piso são os mesmos e o vão corre na mesma direção."""
    from estructo.modelo.conjuntos_metalicos import _virada
    if antes.pontos[:4] != agora.pontos[:4] or antes.eixos != agora.eixos:
        return False
    modelos: dict[str, object] = {}
    for k, b in feitas.items():
        modelos.setdefault(_familia(k), b)
    for k, b in minhas.items():
        modelo = modelos.get(_familia(k))
        if modelo is None or bm.de_prumo(b) or bm.ao_contrario(b, modelo) is not False:
            return False
        if any(_virada(b, modelo)):
            return False
    return True
