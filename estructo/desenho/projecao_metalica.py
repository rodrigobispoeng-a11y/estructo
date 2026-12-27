"""Do desenho da peça metálica à peça e de volta (MET.30b, 25/12/2026). Sem Qt.

O documento guarda em `aplicacao["projecoes"]` como cada vista dele projeta a peça: {"nome", "direita" e "cima" (eixos da vista em (s, u, v) da
peça), "o": [x, y] (m do documento, onde cai o zero), "k": ampliação sobre a escala do documento, "caixa": [x0, y0, x1, y1] do contorno da peça,
"apagada": o desenho dela foi apagado, "eixo": «x», «y» ou «» e "passos": [[coordenada do documento, mm da peça], ...] na direção interrompida, "faixas": [[de, até], ...] em
`aplicacao["objetos"]`}. A vista criada no editor tem o nome «criada <id>» e os objetos dela em `aplicacao["criadas"]`.

As ferramentas do editor leem daqui onde o clique cai na peça; o refazer do modelo, para onde foi cada ponto quando a peça mudou."""
from __future__ import annotations

import copy
import dataclasses
import json
import math
from types import SimpleNamespace

import numpy as np

from estructo.desenho import comandos_documento as cd
from estructo.desenho.cotas_metalica import APLICACAO, escrever

Ponto = tuple[float, float]

LONGE_DA_VISTA_MM = 60.0                                    # mm de papel: até onde vão as cotas e as marcas de uma vista
CRIADA = "criada "


def projecoes(doc) -> list[dict]:
    return list((doc.aplicacao or {}).get("projecoes") or ())


def criadas(doc) -> list[dict]:
    return list((doc.aplicacao or {}).get("criadas") or ())


def _com_desenho(aplicacao: dict) -> list[dict]:
    """As projeções das vistas que não foram apagadas do desenho."""
    return [v for v in aplicacao.get("projecoes") or () if not v.get("apagada")]


def longe(caixa, p: Ponto) -> float:
    return math.hypot(max(caixa[0] - p[0], p[0] - caixa[2], 0.0), max(caixa[1] - p[1], p[1] - caixa[3], 0.0))


def projecao_no_ponto(doc, p: Ponto, folga_mm: float = LONGE_DA_VISTA_MM) -> dict | None:
    """A vista em que o ponto cai (a menor delas) ou a mais perto, até `folga_mm` de papel do contorno da peça."""
    vs = _com_desenho(doc.aplicacao or {})
    achadas = [(longe(v["caixa"], p), (v["caixa"][2] - v["caixa"][0]) * (v["caixa"][3] - v["caixa"][1]), n) for n, v in enumerate(vs)]
    if not achadas:
        return None
    d, _area, n = min(achadas)
    return vs[n] if d <= folga_mm * doc.escala / 1000.0 else None


def passos_da_peca(v: dict) -> list:
    """Os `passos` sem os que ficam além das pontas da peça, onde a cota de eixo a eixo dos apoios se prende (MET.37)."""
    if not v["passos"] or not v["eixo"]:
        return v["passos"]
    n = "xy".index(v["eixo"])
    return [q for q in v["passos"] if v["caixa"][n] - 2e-5 <= q[0] <= v["caixa"][n + 2] + 2e-5]


def mostrado(doc) -> tuple[float, float]:
    """(quanto da peça comprida aparece, o comprimento dela), mm; zeros no desenho sem vista ao longo da peça."""
    saida = (0.0, 0.0)
    for v in projecoes(doc):
        s = sorted(x for _c, x in passos_da_peca(v))
        if len(s) > 1 and s[-1] - s[0] > saida[1] + 1e-6:
            saida = (sum(b - a for a, b in zip(s[::2], s[1::2])), s[-1] - s[0])
    return saida


def _por_passos(pares, x: float, fora: float) -> float:
    """Linear entre os pares; antes do primeiro e depois do último, com a inclinação `fora`."""
    if x <= pares[0][0]:
        return pares[0][1] + (x - pares[0][0]) * fora
    for (a, va), (b, vb) in zip(pares, pares[1:]):
        if x <= b:
            return va + (vb - va) * (x - a) / (b - a) if b - a > 1e-12 else vb
    return pares[-1][1] + (x - pares[-1][0]) * fora


def na_vista(v: dict, p: Ponto) -> Ponto:
    """O ponto do documento em mm da peça ao longo de `direita` e de `cima`."""
    saida, por_metro = [], 1000.0 / v["k"]
    for n in (0, 1):
        if v["passos"] and v["eixo"] == "xy"[n]:
            saida.append(_por_passos(v["passos"], p[n], por_metro))
        else:
            saida.append((p[n] - v["o"][n]) * por_metro)
    return saida[0], saida[1]


def no_desenho(v: dict, a: float, b: float) -> Ponto:
    """De mm ao longo de `direita` e de `cima` para o documento."""
    saida, por_mm = [], v["k"] / 1000.0
    for n, x in enumerate((a, b)):
        if v["passos"] and v["eixo"] == "xy"[n]:
            saida.append(_por_passos([(s, c) for c, s in v["passos"]], x, por_mm))
        else:
            saida.append(v["o"][n] + x * por_mm)
    return saida[0], saida[1]


def na_peca(v: dict, p: Ponto) -> np.ndarray:
    """O ponto da peça (s, u, v) em mm, no plano que passa pela origem dela."""
    a, b = na_vista(v, p)
    return a * np.array(v["direita"], float) + b * np.array(v["cima"], float)


def da_peca(v: dict, q) -> Ponto:
    q = np.asarray(q, float)
    return no_desenho(v, float(q @ np.array(v["direita"], float)), float(q @ np.array(v["cima"], float)))


def movida(v: dict, dx: float, dy: float) -> dict:
    """A projeção (ou a entrada de `vistas` e de `pecas_no_desenho`) noutro lugar do desenho."""
    v = copy.deepcopy(v)
    x0, y0, x1, y1 = v["caixa"]
    v["caixa"] = [round(x0 + dx, 6), round(y0 + dy, 6), round(x1 + dx, 6), round(y1 + dy, 6)]
    if "o" in v:
        v["o"] = [round(v["o"][0] + dx, 6), round(v["o"][1] + dy, 6)]
    if v.get("passos"):
        d = dx if v["eixo"] == "x" else dy
        v["passos"] = [[round(c + d, 6), s] for c, s in v["passos"]]
    return v


def como_vista(v: dict) -> dict:
    """A projeção no formato de `aplicacao["vistas"]`, por onde as cotas medem."""
    return {"caixa": list(v["caixa"]), "eixo": v["eixo"], "k": v["k"], "passos": copy.deepcopy(v["passos"])}


def _mede_por(x: dict, v: dict) -> bool:
    """A vista `x` já cobre a projeção `v` com a mesma medida (a do corte gerado vem com as cotas em volta)."""
    (a0, b0, a1, b1), (c0, d0, c1, d1), m = x["caixa"], v["caixa"], 2e-5
    return a0 <= c0 + m and b0 <= d0 + m and a1 >= c1 - m and b1 >= d1 - m and all((x.get(c) or p) == (v[c] or p) for c, p in (("eixo", ""), ("k", 1.0), ("passos", [])))


def todas_as_vistas(aplicacao: dict) -> list[dict]:
    """As `vistas` do desenho com uma para cada projeção: com uma vista fora da escala no desenho, a cota perto das outras não pode medir por ela."""
    saida = [*(aplicacao.get("vistas") or ())]
    for v in _com_desenho(aplicacao):
        if not any(_mede_por(x, v) for x in saida):
            saida.append(como_vista(v))
    return saida


def objetos_da_vista(doc, nome: str) -> list[str]:
    """Os ids do que foi gerado para a vista."""
    if nome.startswith(CRIADA):
        return next((list(c["objetos"]) for c in criadas(doc) if CRIADA + c["id"] == nome), [])
    ids = (doc.aplicacao or {}).get("objetos") or []
    v = next((v for v in projecoes(doc) if v["nome"] == nome), None)
    return [i for a, b in v["faixas"] for i in ids[a:b]] if v else []


def vista_do_objeto(doc) -> dict[str, str]:
    """{id gerado: nome da vista dele}; o título, os quadros e as notas não são de nenhuma."""
    return {i: v["nome"] for v in projecoes(doc) for i in objetos_da_vista(doc, v["nome"])}


# --- mover a vista ------------------------------------------------------------------------------------------------------
def _meio(o) -> Ponto | None:
    from estructo.desenho import documento as dd
    c = dd.caixa_objeto(o)
    return None if c is None else ((c[0] + c[2]) / 2, (c[1] + c[3]) / 2)


def da_vista(doc, nome: str) -> list[str]:
    """Os ids do que anda com a vista: o que foi gerado para ela e o que se desenhou à mão mais perto dela do que das outras."""
    do_objeto, vistas = vista_do_objeto(doc), _com_desenho(doc.aplicacao or {})
    gerados = set((doc.aplicacao or {}).get("objetos") or ()) | set(do_objeto)
    saida, folga, escritos = [], LONGE_DA_VISTA_MM * doc.escala / 1000.0, (doc.aplicacao or {}).get("textos_das_vistas") or {}
    for o in doc.objetos:
        if o.id in escritos:                                 # MET.30d: o título e a escala que as propriedades da vista escreveram
            if escritos[o.id] == nome:
                saida.append(o.id)
            continue
        if o.id in gerados:
            if do_objeto.get(o.id) == nome:
                saida.append(o.id)
            continue
        m = _meio(o)
        if m is not None and vistas:
            perto = min(vistas, key=lambda v: (longe(v["caixa"], m), (v["caixa"][2] - v["caixa"][0]) * (v["caixa"][3] - v["caixa"][1])))
            if perto["nome"] == nome and longe(perto["caixa"], m) <= folga:
                saida.append(o.id)
    return saida


def para_dict(o) -> dict:
    """O objeto como o arquivo o grava, para `aplicacao["originais"]`."""
    return json.loads(json.dumps(dataclasses.asdict(o)))


def de_dicts(dados) -> list:
    """Os objetos de `aplicacao["originais"]`, pela mesma leitura do documento."""
    from estructo.desenho import documento as dd
    dados = copy.deepcopy(list(dados))
    if not dados:
        return []
    niveis = [{"numero": n, "nome": str(n)} for n in sorted({x["nivel"] for x in dados})]
    return dd.de_dict({"formato": dd.FORMATO, "versao_formato": dd.VERSAO_FORMATO, "tipo": APLICACAO, "nome": "originais", "niveis": niveis, "objetos": dados}).objetos


def deslocado(o, dx: float, dy: float):
    from estructo.aplicacoes.reaplicar_edicao import _deslocado
    return _deslocado(o, (dx, dy)) if dx or dy else copy.deepcopy(o)


def _dona(aplicacao: dict, x: dict) -> str:
    """A vista de uma entrada de `vistas` ou de `pecas_no_desenho`: a que mais coincide com a caixa dela; na peça, a menor em que ela cabe."""
    def area(c) -> float:
        return max(c[2] - c[0], 1e-6) * max(c[3] - c[1], 1e-6)

    def comum(a, b) -> float:
        return area([max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])]) if min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1]) else 0.0
    vs, c = _com_desenho(aplicacao), x["caixa"]
    if "marca" in x:
        cabe = [v for v in vs if all(a - 2e-4 <= b for a, b in zip(v["caixa"][:2], c[:2])) and all(a + 2e-4 >= b for a, b in zip(v["caixa"][2:], c[2:]))]
        return min(cabe, key=lambda v: area(v["caixa"]))["nome"] if cabe else ""
    melhor = max(vs, key=lambda v: comum(v["caixa"], c) / (area(v["caixa"]) + area(c)), default=None)
    return melhor["nome"] if melhor is not None and comum(melhor["caixa"], c) > 0.0 else ""


# --- a vista apagada ----------------------------------------------------------------------------------------------------
def sem_as_apagadas(aplicacao: dict, objetos) -> dict | None:
    """Os dados do desenho sem as vistas de que não sobrou traço em `objetos`; None se todas estão lá. A gerada pela folha fica marcada, para o
    refazer não a trazer de volta; a criada no editor sai."""
    tracos = {o.id for o in objetos if o.primitiva is not None and not o.conjunto}
    doc = SimpleNamespace(aplicacao=aplicacao)
    mortas = {v["nome"] for v in _com_desenho(aplicacao) if (ids := objetos_da_vista(doc, v["nome"])) and not tracos.intersection(ids)}
    if not mortas:
        return None
    a = copy.deepcopy(aplicacao)
    for campo in ("vistas", "pecas_no_desenho"):
        if campo in a:
            a[campo] = [x for x in a[campo] if _dona(aplicacao, x) not in mortas]
    a["projecoes"] = [{**v, "apagada": True} if v["nome"] in mortas else v for v in a["projecoes"] if v["nome"] not in mortas or not v["nome"].startswith(CRIADA)]
    if "criadas" in a:
        a["criadas"] = [c for c in a["criadas"] if CRIADA + c["id"] not in mortas]
    return a


def com_as_vistas_vivas(doc, dif: cd.DiferencaDocumento) -> cd.DiferencaDocumento:
    """A diferença que apaga a última linha de uma vista também a tira dos dados do desenho: a cota não mede mais por ela."""
    if not dif.apagados or not projecoes(doc) or any(c == "aplicacao" for c, _a, _d in dif.propriedades):
        return dif
    fora = {e.id for e in dif.apagados}
    depois = sem_as_apagadas(doc.aplicacao, [o for o in doc.objetos if o.id not in fora])
    return dif if depois is None else dataclasses.replace(dif, propriedades=(*dif.propriedades, ("aplicacao", copy.deepcopy(doc.aplicacao), depois)))


# --- a escala -----------------------------------------------------------------------------------------------------------
def definir_escala(doc, denominador) -> cd.DiferencaDocumento:
    """`comandos_documento.definir_escala` com o «ESCALA 1:n» das vistas criadas no editor e das que têm escala própria (MET.30d): a
    ampliação delas fica, a escala muda junto."""
    dif = cd.definir_escala(doc, denominador)
    ampliadas = (doc.aplicacao or {}).get("ampliadas") or {}
    if not (criadas(doc) or ampliadas) or not dif.propriedades or dif.propriedades[0][1] == dif.propriedades[0][2]:
        return dif
    n, k = dif.propriedades[0][2], {v["nome"]: float(v["k"]) for v in projecoes(doc)}
    antes, depois = copy.deepcopy(doc.aplicacao), copy.deepcopy(doc.aplicacao)
    feitos, objetos = {e.id: e for e in dif.alterados}, {o.id: o for o in doc.objetos}
    do_editor = [(CRIADA + c["id"], c, c["objetos"]) for c in depois.get("criadas") or ()]
    for nome, c, ids in [*do_editor, *((n, {}, da_vista(doc, n)) for n in ampliadas)]:
        k_da_vista = k.get(nome)
        if not k_da_vista:
            continue
        velho, novo = f"ESCALA 1:{escrever(doc.escala / k_da_vista)}", f"ESCALA 1:{escrever(n / k_da_vista)}"
        if "escala" in c:
            c["escala"] = escala_inteira(n / k_da_vista)
        for i in ids:
            o = objetos.get(i)
            if o is not None and o.anotacao is not None and o.anotacao.texto == velho:
                d = copy.deepcopy(feitos[i].depois if i in feitos else o)
                d.anotacao.texto = novo
                feitos[i] = cd.EntradaDocumento(i, antes=copy.deepcopy(o), depois=d)
    return dataclasses.replace(dif, alterados=tuple(feitos.values()), propriedades=(*dif.propriedades, ("aplicacao", antes, depois)))


def escala_inteira(e: float) -> int | float:
    return round(e) if abs(e - round(e)) < 1e-6 * e else round(e, 9)


def vinculadas(doc, nome: str) -> list[str]:
    """MET.30f: a vista e as que mostram a mesma peça ao lado dela (a de cima, a de frente e a outra mesa), da primeira à última do desenho. A escala
    e a posição ao longo da peça são as mesmas em todas; o corte e a vista criada no editor andam sozinhos."""
    vivas = [v for v in _com_desenho(doc.aplicacao or {}) if v["eixo"] and "plano" not in v and not v["nome"].startswith(CRIADA)]
    esta = next((v for v in vivas if v["nome"] == nome), None)
    if esta is None:
        return [nome]
    juntas = [v for v in vivas if v["eixo"] == esta["eixo"]]
    return [v["nome"] for v in sorted(juntas, key=lambda v: v["caixa"][0] if v["eixo"] == "y" else -v["caixa"][3])]


def mover_com_as_vinculadas(doc, nome: str, dx: float, dy: float) -> cd.DiferencaDocumento:
    """MET.30f: a vista noutro lugar; ao longo da peça, as vinculadas vão junto."""
    nomes = vinculadas(doc, nome)
    if len(nomes) < 2:
        return mover_vista(doc, nome, dx, dy)
    caixas = {v["nome"]: v["caixa"] for v in projecoes(doc)}
    em_pe = next(v["eixo"] for v in projecoes(doc) if v["nome"] == nome) == "y"
    dela, novo, alterados = {n: da_vista(doc, n) for n in nomes}, copy.deepcopy(doc), []
    for n in nomes:
        x, y = (dx, dy) if n == nome else (0.0, dy + caixas[nome][3] - caixas[n][3]) if em_pe else (dx + caixas[nome][0] - caixas[n][0], 0.0)
        if x or y:
            dif = mover_vista(novo, n, x, y, dela[n])
            cd.aplicar(novo, dif)
            alterados += dif.alterados
    return cd.DiferencaDocumento("Mover vista", doc.id, alterados=tuple(alterados),
                                 propriedades=(("aplicacao", copy.deepcopy(doc.aplicacao), copy.deepcopy(novo.aplicacao)),))


def mover_vista(doc, nome: str, dx: float, dy: float, ids: list[str] | None = None) -> cd.DiferencaDocumento:
    """A vista inteira noutro lugar, com as cotas e as marcas dela. O refazer do modelo a põe de novo nesse lugar."""
    ids = da_vista(doc, nome) if ids is None else ids
    if not ids:
        raise cd.ComandoRecusado("clique numa vista da peça")
    dif = cd.mover(doc, ids, dx, dy)
    antes = copy.deepcopy(doc.aplicacao)
    depois = copy.deepcopy(doc.aplicacao)
    v = next(v for v in depois["projecoes"] if v["nome"] == nome)
    for campo in ("vistas", "pecas_no_desenho"):
        if depois.get(campo):
            depois[campo] = [movida(x, dx, dy) if _dona(antes, x) == nome else x for x in depois[campo]]
    depois["projecoes"] = [movida(x, dx, dy) if x is v else x for x in depois["projecoes"]]
    gerados = set(objetos_da_vista(doc, nome))
    if depois.get("originais"):
        depois["originais"] = [para_dict(deslocado(o, dx, dy) if o.id in gerados else o) for o in de_dicts(depois["originais"])]
    for c in depois.get("criadas") or ():                    # a linha do corte e o centro do detalhe andam com a vista mãe
        if c.get("mae") == nome:
            for campo in ("linha", "centro"):
                if campo in c:
                    c[campo] = [[round(q[0] + dx, 6), round(q[1] + dy, 6)] for q in c[campo]]
    if nome in (depois.get("ampliadas") or {}):              # MET.30d: as âncoras dos textos dela vão junto
        k, da_folha, ancoras = depois["ampliadas"][nome]
        depois["ampliadas"] = {**depois["ampliadas"], nome: [k, da_folha, {i: [round(x + dx, 7), round(y + dy, 7)] for i, (x, y) in ancoras.items()}]}
    if not nome.startswith(CRIADA):
        x, y = (depois.get("deslocadas") or {}).get(nome, (0.0, 0.0))
        depois["deslocadas"] = {**(depois.get("deslocadas") or {}), nome: [round(x + dx, 6), round(y + dy, 6)]}
    return cd.DiferencaDocumento("Mover vista", doc.id, alterados=dif.alterados, propriedades=(("aplicacao", antes, depois),))
