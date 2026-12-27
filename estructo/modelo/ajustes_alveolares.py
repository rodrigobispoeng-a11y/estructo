"""PRE.8d: os ajustes feitos à mão nos painéis alveolares, nos encontros com pilares, vigas, muros e volumes (D-3084). Sem Qt.

Ficam guardados na laje (`NervuraLaje.ajustes`) e entram em toda distribuição, para não se perderem quando o contorno, uma viga
ou um pilar muda. O recorte por elemento acompanha o elemento. Unidade: m.
"""
from __future__ import annotations

import copy
import math

from shapely import affinity
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

from estructo.geometria import poligonos as pg
from estructo.modelo.elementos import AjustePainel, _finito, _pontos_validos

RECORTE, ELEMENTO, PONTA = TIPOS = ("Recorte", "Elemento", "Ponta")
ELEMENTOS = ("Pilar", "Viga", "Muro", "Volume")
MENOR_PAINEL = 0.50          # m: a ponta ajustada deixa ao menos isso de painel
MAIOR_FOLGA = 0.50           # m
SOBRE_OUTRO = 1e-3           # m²: o painel esticado não entra no da laje vizinha


def problemas_do_ajuste(a) -> list[str]:
    if not isinstance(a, AjustePainel) or a.tipo not in TIPOS:
        return ["ajuste de painel desconhecido"]
    if a.tipo == ELEMENTO:
        ok = isinstance(a.elemento_id, str) and a.elemento_id and _finito(a.folga) and 0 <= a.folga <= MAIOR_FOLGA
        return [] if ok else ["o recorte no elemento precisa do elemento e de uma folga de 0 a 50 cm"]
    if not isinstance(a.pontos, list) or not _pontos_validos(a.pontos):
        return ["ajuste com ponto inválido"]
    if a.tipo == PONTA:
        return [] if len(a.pontos) == 2 else ["o ajuste da ponta precisa de dois pontos"]
    return ["o recorte tem contorno inválido"] if pg.problemas_poligono(a.pontos) else []


# --- na distribuição -----------------------------------------------------------------------------------------------------
def contornos(edificio, pavimento, laje) -> dict[str, list]:
    """O contorno na planta de cada elemento em que a laje, ou uma repetição dela, tem recorte."""
    nervuras = [laje.nervura, *(v.get("nervura") for v in (laje.excecoes or {}).values() if isinstance(v, dict))]
    ids = {a.elemento_id for n in nervuras for a in getattr(n, "ajustes", None) or () if a.tipo == ELEMENTO}
    if not ids:
        return {}
    return {i: c for i, (_tipo, c) in _elementos(edificio, pavimento).items() if i in ids}


def _elementos(edificio, pavimento) -> dict[str, tuple[str, list]]:
    """id → (tipo, contornos) do que pode recortar um painel no pavimento."""
    from estructo import planta as pl
    from estructo.geometria.volumetria import projecao_planta
    saida: dict[str, tuple[str, list]] = {}
    for f in pl.figuras_da_planta(edificio, pavimento.id, "Nenhum"):
        if f.camada == "ativo" and f.tipo in ELEMENTOS:
            saida.setdefault(f.elemento_id, (f.tipo, []))[1].extend(list(c) for c in f.contornos if len(c) >= 3)
    for obj in pavimento.volumetria:
        saida[obj.id] = ("Volume", [c for c in projecao_planta(obj) if len(c) >= 3])
    return {i: x for i, x in saida.items() if x[1]}


def resolver(ajustes, elementos: dict) -> list[tuple]:
    """(tipo, geometria): o recorte pronto, o elemento com (contorno, folga), ou a ponta com os dois pontos. O elemento que saiu do
    pavimento não recorta nada."""
    saida = []
    for a in ajustes or ():
        if a.tipo == ELEMENTO:
            partes = [Polygon(c).buffer(0) for c in elementos.get(a.elemento_id, ())]
            if partes:
                saida.append((ELEMENTO, (unary_union(partes), a.folga)))
        elif a.tipo == PONTA:
            saida.append((PONTA, tuple(map(tuple, a.pontos))))
        else:
            saida.append((RECORTE, Polygon(a.pontos).buffer(0)))
    return saida


def recortes(resolvidos) -> list:
    return [g if t == RECORTE else g[0].buffer(g[1], join_style=2) for t, g in resolvidos if t != PONTA]


def elementos(resolvidos) -> list:
    return [g[0] for t, g in resolvidos if t == ELEMENTO]


def pontas(resolvidos) -> list:
    return [g for t, g in resolvidos if t == PONTA]


def folga_do_pilar(contorno, resolvidos, folga: float) -> float:
    """O pilar com recorte próprio usa a folga dele, também quando é menor que a dos critérios."""
    meio = Polygon(contorno).buffer(0).representative_point()
    return 0.0 if any(t == ELEMENTO and g[0].contains(meio) for t, g in resolvidos) else folga


def com_as_pontas(corpo, ajustadas, faixa, onde_cabe, proibido):
    """`corpo` (no sistema dos painéis) com as pontas levadas até o x pedido. `ajustadas`: [(ponto do painel, x)]."""
    for ponto, x in ajustadas:
        partes = [p for p in getattr(corpo, "geoms", [corpo]) if isinstance(p, Polygon) and not p.is_empty]
        k = next((k for k, p in enumerate(partes) if p.buffer(1e-3).contains(ponto)), None)
        if k is None:
            continue
        x0, y0, x1, y1 = partes[k].bounds
        do_fim = x1 - ponto.x <= ponto.x - x0
        if (x - x0 if do_fim else x1 - x) < MENOR_PAINEL:
            continue
        if x0 < x < x1:
            partes[k] = partes[k].intersection(box(x0 - 1, y0, x, y1) if do_fim else box(x, y0, x1 + 1, y1))
        else:
            a, b = (x1 - 1e-4, x) if do_fim else (x, x0 + 1e-4)
            a_mais = box(a, y0, b, y1).intersection(faixa).intersection(onde_cabe).difference(proibido)
            partes[k] = unary_union([partes[k], a_mais])
        corpo = unary_union(partes)
    return corpo


# --- comandos ------------------------------------------------------------------------------------------------------------
def recortar_no_elemento(edificio, pavimento_id: str, elemento_id: str, folga: float = 0.01):
    """«Recortar no elemento»: os painéis das lajes alveolares que tocam o elemento passam a contorná-lo com a folga pedida. Repetir
    no mesmo elemento troca a folga."""
    from estructo.modelo import comandos as cm
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    achado = _elementos(edificio, pav).get(elemento_id)
    if achado is None:
        raise cm.ComandoRecusado("escolha um pilar, uma viga, um muro ou um volume do pavimento")
    novo = AjustePainel(ELEMENTO, elemento_id=elemento_id, folga=float(folga))
    _conferir(novo)
    zona = unary_union([Polygon(c).buffer(0) for c in achado[1]]).buffer(folga + 0.05, join_style=2)
    return _ajustar(edificio, pav, zona, novo, lambda a: a.tipo == ELEMENTO and a.elemento_id == elemento_id,
                    "nenhum painel alveolar encosta nesse elemento", "Recortar painéis no elemento")


def elemento_no_ponto(edificio, pavimento_id: str, ponto) -> str | None:
    """O id do pilar, viga, muro ou volume no ponto da planta; o menor, se houver mais de um."""
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    formas = [(unary_union([Polygon(c).buffer(0) for c in cs]), i) for i, (_t, cs) in _elementos(edificio, pav).items()]
    return min(((f.area, i) for f, i in formas if f.buffer(1e-6).contains(Point(ponto))), default=(0.0, None))[1]


def recortar_painel(edificio, pavimento_id: str, contorno):
    """«Recortar painel»: tira dos painéis a parte dentro do contorno desenhado."""
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    novo = AjustePainel(RECORTE, [(round(float(x), 6), round(float(y), 6)) for x, y in contorno])
    _conferir(novo)
    return _ajustar(edificio, pav, Polygon(novo.pontos).buffer(0), novo, lambda a: a == novo,
                    "o contorno não passa por nenhum painel alveolar", "Recortar painel")


def ajustar_ponta(edificio, pavimento_id: str, no_painel, ate):
    """«Ajustar ponta»: a ponta do painel mais perto do primeiro ponto vai até o segundo, medido ao longo do painel. Encurta, ou
    estica dentro da laje e sobre a viga."""
    from estructo.modelo import alveolares as al
    from estructo.modelo import comandos as cm
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    laje, k = _painel_em(pav, no_painel)
    if laje is None:
        raise cm.ComandoRecusado("clique num painel alveolar, perto da ponta que vai mudar")
    n = laje.nervura
    antes = al._girado(Polygon(n.paineis[k].contorno, n.paineis[k].furos), n.angulo)
    x0, y0, x1, y1 = antes.bounds
    clique, alvo = (al._girado(Point(q), n.angulo) for q in (no_painel, ate))
    do_fim = x1 - clique.x <= clique.x - x0
    if (alvo.x - x0 if do_fim else x1 - alvo.x) < MENOR_PAINEL - 1e-9:
        raise cm.ComandoRecusado("o painel ficaria com menos de 50 cm de comprimento")
    # a marca do painel fica a um quarto dele, longe da ponta: ela ainda o acha quando a viga ou o contorno muda
    livre = antes.buffer(-0.02)
    marca = Point(x1 - (x1 - x0) / 4 if do_fim else x0 + (x1 - x0) / 4, (y0 + y1) / 2)
    if not livre.contains(marca):
        corte = livre.intersection(box(marca.x - 0.01, y0, marca.x + 0.01, y1))
        marca = (corte if not corte.is_empty else livre).representative_point()

    def na_planta(p):
        q = affinity.rotate(p, n.angulo, origin=(0.0, 0.0))
        return round(q.x, 6), round(q.y, 6)
    novo = AjustePainel(PONTA, [na_planta(marca), na_planta(Point(alvo.x, marca.y))])
    _conferir(novo)

    def a_mesma_ponta(a) -> bool:
        if a.tipo != PONTA:
            return False
        p = al._girado(Point(a.pontos[0]), n.angulo)
        return antes.buffer(1e-3).contains(p) and (x1 - p.x <= p.x - x0) == do_fim
    dif = _nas_lajes(edificio, pav, [laje], novo, a_mesma_ponta, "Ajustar ponta do painel")
    if dif is None:
        raise cm.ComandoRecusado("a ponta já está aí, ou não há laje nem viga embaixo dela nesse ponto")
    depois = unary_union([Polygon(q.contorno).buffer(0) for q in dif.alterados[0].depois.nervura.paineis])
    outros = [Polygon(q.contorno) for x in pav.lajes if x.id != laje.id and al.e_de_paineis(x) for q in x.nervura.paineis]
    if any(depois.intersection(q).area > SOBRE_OUTRO for q in outros):
        raise cm.ComandoRecusado("a ponta entraria no painel da laje vizinha: encurte antes a ponta dele")
    return dif


def retirar(edificio, laje_ids):
    """«Retirar ajustes»: os painéis das lajes voltam à distribuição automática."""
    from estructo.modelo import comandos as cm
    pares = [(p, x) for p in edificio.pavimentos for x in p.lajes if x.id in set(laje_ids)]
    com = [(p, x) for p, x in pares if x.nervura is not None and x.nervura.ajustes]
    if not com:
        raise cm.ComandoRecusado("a laje não tem recorte nem ponta ajustada")
    entradas = [e for p, x in com for e in _entradas(edificio, p, [x], lambda _n: [])]
    return cm.Diferenca("Retirar ajustes dos painéis", edificio.id, alterados=tuple(entradas))


def _conferir(a: AjustePainel) -> None:
    from estructo.modelo import comandos as cm
    erros = problemas_do_ajuste(a)
    if erros:
        raise cm.ComandoRecusado(erros[0])


def _painel_em(pav, ponto):
    from estructo.modelo import alveolares as al
    p = Point(ponto)
    achados = [(Polygon(q.contorno, q.furos).distance(p), k, x) for x in pav.lajes if al.e_de_paineis(x)
               for k, q in enumerate(x.nervura.paineis)]
    longe, k, laje = min(achados, key=lambda a: a[0], default=(math.inf, 0, None))
    return (laje, k) if longe <= 0.05 else (None, 0)


def _ajustar(edificio, pav, zona, novo, sai, vazio: str, rotulo: str):
    from estructo.modelo import alveolares as al
    from estructo.modelo import comandos as cm
    tocadas = [x for x in pav.lajes if al.e_de_paineis(x) and (
        any(sai(a) for a in x.nervura.ajustes) or any(Polygon(q.contorno).intersects(zona) for q in x.nervura.paineis))]
    dif = _nas_lajes(edificio, pav, tocadas, novo, sai, rotulo) if tocadas else None
    if dif is None:
        raise cm.ComandoRecusado(vazio)
    return dif


def _nas_lajes(edificio, pav, lajes, novo, sai, rotulo: str):
    """A diferença com `novo` no lugar dos ajustes que `sai` escolhe; None quando nenhum painel muda."""
    from estructo.modelo import comandos as cm
    entradas = _entradas(edificio, pav, lajes, lambda n: [*(a for a in n.ajustes if not sai(a)), copy.deepcopy(novo)])
    entradas = [e for e in entradas if e.antes.nervura.paineis != e.depois.nervura.paineis]
    if not entradas:
        return None
    if any(not e.depois.nervura.paineis for e in entradas):
        raise cm.ComandoRecusado("o recorte tiraria todos os painéis da laje")
    return cm.Diferenca(rotulo, edificio.id, alterados=tuple(entradas))


def _entradas(edificio, pav, lajes, ajustes) -> list:
    from estructo.modelo import alveolares as al
    from estructo.modelo import comandos as cm
    saida = []
    for laje in lajes:
        depois = copy.deepcopy(laje)
        depois.nervura.ajustes = ajustes(depois.nervura)
        al._levar_as_repeticoes(depois)
        em_volta = al.obstaculos(edificio, pav.id, depois)
        al._refazer(depois, *em_volta)
        al._refazer_excecoes(depois, em_volta)
        saida.append(cm.Entrada(laje.id, "Laje", pav.id, antes=copy.deepcopy(laje), depois=depois))
    return saida
