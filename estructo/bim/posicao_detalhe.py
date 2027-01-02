"""BIM.8 (28/11/2026): a posição do detalhe no modelo, gravada no documento quando a aplicação o gera.

O sistema local da colocação 3D de cada aplicação (`colisao.colocacao`) é o do elemento no modelo, onde ele é definido
sem ambiguidade (D-930):
- sapata e bloco: origem em `origem`, x local girado de `angulo`, z = 0 no FUNDO (cota da planta − `desnivel_topo` −
  `altura`), como nos contratos dos elementos (`modelo.elementos.Sapata` e `BlocoEstacas`);
- escada: x local ao longo da subida com x = 0 no pé (`pontos[0]`), y local de 0 (lado direito da subida) à largura,
  z = 0 no pé do lance (cota da ocorrência − desnível + deslocamento do concreto, `geometria.solidos.solidos_da_escada`).
- escada em L, em U e helicoidal (K.9d6, D-2803): origem no meio do pé (`pontos[0]`), x local na subida do primeiro lance, z = 0 no piso do
  pé (cota da ocorrência − desnível); o giro para a direita já vem nas barras;
- lances lisos com o patamar que só eles sustentam (VI.10e8, D-3000): como a escada que gira, com o x ao longo do primeiro lance e a
  origem no primeiro espelho dele;
- pilar (BIM.8b): x local ao longo de b, y ao longo de h, o eixo do lance na origem e z na COTA DO EDIFÍCIO
  (`colocacao.barras_pilar`, lances centrados, D-388): origem no centro da seção do lance de baixo, ângulo do pilar,
  z = 0 e `"cota": "edificio"` (as barras vão uma vez, não por ocorrência da planta). Só retangular e circular; o
  pilar poligonal, em L/U/T ou inclinado fica sem posição (a colocação 3D não monta esses, D-930).
- tubulão (SE.6d): eixo do fuste na origem, z = 0 no TOPO do fuste (cota da planta − `desnivel_topo`); os elementos vêm pelos ids de
  `aplicacao["elementos"]`. No detalhe comum a tubulões de comprimentos diferentes, a gaiola é a mesma, contada do topo.
- viga pré-moldada por peça (PRE.13e): a origem no canto de baixo da ponta inicial, x ao longo da peça e y à esquerda, com a cota do
  edifício e uma posição por peça e por repetição (`"chave"`: a do sólido).
- painel π (PRE.13m): a origem no canto de baixo da ponta inicial, x ao longo dele, com a cota do edifício e uma posição por painel e por
  repetição; a peça é a mesma girada de 180°, e o ângulo diz como ela ficou.
- armadura da capa (PRE.13n): os eixos da primeira peça da viga, em cada repetição do pavimento.
Os outros tipos (viga, muro, alavanca, estacas) continuam encaixados pela caixa no IFC (`bim.exportar_ifc`).
Sem Qt."""
from __future__ import annotations

import math

TIPOS = ("sapata", "bloco", "escada", "escada_especial", "pilar", "tubulao")


def _elementos_por_nome(edificio) -> dict:
    """{NOME: (pavimento, elemento, tipo)} das sapatas, blocos e escadas."""
    saida = {}
    for pav in edificio.pavimentos:
        for lista, tipo in (("sapatas", "sapata"), ("blocos", "bloco"), ("escadas", "escada")):
            for el in getattr(pav, lista, None) or ():
                saida.setdefault((tipo, str(el.nome).strip().upper()), (pav, el))
    return saida


def centro_do_lance(pilar, lance) -> tuple[float, float] | None:
    """Centro da seção do lance em planta (o eixo do detalhe, D-388): o do retângulo b × h pela inserção e pelo
    ângulo, ou o do quadrado b × b do circular (`geometria.solidos._contorno_vertical`); None nas outras formas."""
    from estructo.geometria.solidos import retangulo_pilar
    if lance is None or lance.poligono or getattr(lance, "abas", None) or getattr(pilar, "inclinado", False) or \
            getattr(pilar, "forma", "Retangular") not in ("Retangular", "Circular"):
        return None
    h = lance.b if pilar.forma == "Circular" else lance.h
    q = retangulo_pilar(float(pilar.x), float(pilar.y), float(lance.b), float(h), float(pilar.angulo or 0.0),
                        pilar.insercao)
    return sum(c[0] for c in q) / 4, sum(c[1] for c in q) / 4


def posicao_do_elemento(tipo: str, el, lance=None) -> dict | None:
    """{"id", "x", "y", "angulo", "z"} do elemento (z acima da cota da ocorrência da planta; no pilar, a cota do
    edifício, com `"cota": "edificio"`), ou None. `lance`: o lance de baixo do pilar (padrão: o primeiro da lista)."""
    try:
        if tipo == "pilar":
            centro = centro_do_lance(el, lance if lance is not None else (el.lances[0] if el.lances else None))
            if centro is None:
                return None
            return {"id": el.id, "x": centro[0], "y": centro[1], "angulo": float(el.angulo or 0.0), "z": 0.0,
                    "cota": "edificio"}
        if tipo in ("sapata", "bloco"):
            x, y = (float(v) for v in el.origem)
            z = -float(el.desnivel_topo or 0.0) - float(el.altura)
            return {"id": el.id, "x": x, "y": y, "angulo": float(el.angulo or 0.0), "z": z}
        if tipo == "tubulao":
            x, y = (float(v) for v in el.origem)
            return {"id": el.id, "x": x, "y": y, "angulo": float(el.angulo or 0.0), "z": -float(el.desnivel_topo or 0.0)}
        if tipo == "escada":
            from estructo.modelo import escadas as esc
            (x0, y0), _ = el.pontos
            ux, uy = esc.direcao(el)
            meia = float(el.largura) / 2
            # y local 0 no lado direito da subida: origem = pé − n·(largura/2), n à esquerda (−uy, ux)
            return {"id": el.id, "x": float(x0) + uy * meia, "y": float(y0) - ux * meia,
                    "angulo": math.atan2(uy, ux),
                    "z": -float(el.desnivel_inicio) + esc.deslocamento_do_concreto(el)}
        if tipo == "escada_especial":
            (x0, y0), (x1, y1) = el.pontos
            return {"id": el.id, "x": float(x0), "y": float(y0), "angulo": math.atan2(y1 - y0, x1 - x0), "z": -float(el.desnivel_inicio)}
    except (TypeError, ValueError, ZeroDivisionError, AttributeError):
        return None
    return None


def posicao_analitica(edificio, doc) -> dict:
    """A posição do documento pelo modelo de hoje: {"elementos": [...]}; {} quando o tipo não tem sistema local
    definido ou os elementos não estão no modelo."""
    ap = getattr(doc, "aplicacao", None) or {}
    tipo = ap.get("tipo")
    if tipo == "pilar_lance" and ap.get("modelo_3d"):
        return _posicao_das_pecas(edificio, ap)
    if tipo == "viga_peca" and ap.get("modelo_3d"):
        return _posicao_das_vigas(edificio, ap)
    if tipo == "painel_pi" and ap.get("modelo_3d"):
        return _posicao_dos_paineis(edificio, ap)
    if tipo == "viga_capa" and ap.get("modelo_3d"):
        return _posicao_da_capa(edificio, ap["modelo_3d"])
    if tipo not in TIPOS:
        return {}
    if tipo == "pilar":
        return _posicao_dos_pilares(edificio, doc)
    if ap.get("conjunto"):                                 # VI.10e8: dois lances e o patamar, pelo pé do primeiro
        from estructo.aplicacoes import escada_com_patamar as ecp
        c = ecp.da_escada(edificio, ap.get("escada_id"))
        return {"elementos": [ecp.posicao(c)]} if c is not None else {}
    por_nome = _elementos_por_nome(edificio)
    if tipo in ("escada", "escada_especial") and ap.get("escada_id"):
        alvos = [el for pav in edificio.pavimentos for el in getattr(pav, "escadas", None) or ()
                 if el.id == ap["escada_id"]]
    elif tipo == "tubulao":
        ids = set(ap.get("elementos") or ())
        alvos = [t for pav in edificio.pavimentos for t in getattr(pav, "tubuloes", None) or () if t.id in ids]
    else:
        alvos = [por_nome[(tipo, n.strip().upper())][1] for n in str(doc.nome or "").split("=")
                 if (tipo, n.strip().upper()) in por_nome]
    elementos = [p for p in (posicao_do_elemento(tipo, el) for el in alvos) if p is not None]
    return {"elementos": elementos} if elementos else {}


def _posicao_dos_pilares(edificio, doc) -> dict:
    """«P1=P4=P9 Lances 1 - 6» → os pilares P1, P4 e P9, cada um pelo centro do lance de baixo (`trechos_do_pilar`).
    Grava também as seções (b, h) e as cotas dos lances, para `mudou` avisar o pilar alterado depois do detalhe, e
    marca `"excentrico"` quando os lances não têm o mesmo eixo (o detalhe os centra, D-388)."""
    from estructo.modelo import pavimento_tipo as pt
    from estructo.modelo.elementos import trechos_do_pilar
    nomes = str(doc.nome or "").split()[0].split("=") if str(doc.nome or "").split() else []
    por_nome = {str(p.nome).strip().upper(): p for p in getattr(edificio, "pilares", ()) or ()}
    elementos = []
    for n in nomes:
        p = por_nome.get(n.strip().upper())
        if p is None:
            continue
        lances = []
        for t in trechos_do_pilar(edificio, p):
            r = pt.ler(p, t.topo.pavimento_id, t.topo.indice)
            la = r.lance(t.topo.pavimento_id)
            if la is not None:
                lances.append((r, la, t))
        if not lances:
            continue
        pos = posicao_do_elemento("pilar", lances[0][0], lances[0][1])
        if pos is None:
            continue
        centros = [centro_do_lance(r, la) for r, la, _t in lances]
        pos["lances"] = [[round(float(t.z0), 4), round(float(t.z1), 4), round(float(la.b), 4), round(float(la.h), 4)]
                         for _r, la, t in lances]
        if any(c is None or math.dist(c, (pos["x"], pos["y"])) > 0.005 for c in centros):
            pos["excentrico"] = True
        elementos.append(pos)
    return {"elementos": elementos} if elementos else {}


def _posicao_das_pecas(edificio, ap: dict) -> dict:
    """PRE.13d: a armadura única do pilar pré-moldado, da ponta de baixo da peça, no pé do cálice; uma vez por pilar."""
    from estructo.modelo import topo_na_capa
    por_id, elementos = {p.id: p for p in edificio.pilares}, []
    consolos: dict[str, list] = {}
    for c in (c for pav in edificio.pavimentos for c in pav.consolos):
        consolos.setdefault(c.hospedeiro_id, []).append([round(float(v), 4) for v in (c.direcao, c.afastamento, c.rebaixo)])
    for ident in ap.get("elementos") or ():
        pilar = por_id.get(ident)
        prismas = topo_na_capa.solidos(edificio, pilar) if pilar is not None else ()
        pos = posicao_do_elemento("pilar", pilar) if prismas else None
        if pos is None:
            continue
        z0, z1 = min(p.z0 for p in prismas), max(p.z1 for p in prismas)
        lance = pilar.lances[0]
        elementos.append({**pos, "z": z0, "lances": [[round(z0, 4), round(z1, 4), round(float(lance.b), 4), round(float(lance.h), 4)]],
                          **({"consolos": sorted(consolos[ident])} if ident in consolos else {})})
    return {"elementos": elementos} if elementos else {}


def _posicao_das_vigas(edificio, ap: dict) -> dict:
    """PRE.13e: cada peça da viga pré-moldada em cada repetição do pavimento, com a origem no canto da ponta inicial, como em
    `colisao.viga_pre_3d`. A mesma viga tem uma posição por peça: a `chave` é a do sólido dela. A repetição em que a peça tem outra medida
    fica de fora: ela tem o desenho dela."""
    from estructo.geometria import solidos_pecas as sp
    pedidas = {tuple(e) for e in ap.get("elementos") or ()}
    giradas = {tuple(e) for e in ap.get("giradas") or ()}          # PRE.15d: a origem do desenho é o canto oposto da peça
    solidos, elementos = sp.das_vigas(edificio, {ident for ident, _pav, _n in pedidas}), []
    volume = ap["modelo_3d"]["volume"]
    for ident, pavimento, n in sorted(pedidas):
        for q in solidos.get(ident, ()):
            if q.tipo != "Viga" or q.pavimento_id != pavimento or q.id.rpartition(":")[2] != str(n):
                continue
            (x0, y0), (x1, y1) = q.contorno[2:4] if (ident, pavimento, n) in giradas else q.contorno[:2]
            comprimento = math.dist((x0, y0), (x1, y1))
            if abs(comprimento - ap["comprimento"]) > 0.001 or abs(q.volume_exato - volume) > 0.001 * volume:
                continue
            elementos.append({"id": ident, "chave": q.id, "pavimento": pavimento, "x": x0, "y": y0, "z": q.z0, "cota": "edificio",
                              "angulo": math.atan2(y1 - y0, x1 - x0)})
    return {"elementos": elementos} if elementos else {}


def _posicao_da_capa(edificio, d: dict) -> dict:
    """PRE.13n: a viga inteira pela primeira peça dela, em cada repetição em que as peças são as do desenho e ficam em linha."""
    from estructo.geometria import solidos_pecas as sp
    por_vez: dict[int, dict] = {}
    for q in sp.das_vigas(edificio, {d["viga"]}).get(d["viga"], ()):
        if q.tipo == "Viga" and q.pavimento_id == d["pavimento"]:
            por_vez.setdefault(q.ocorrencia, {})[int(q.id.rpartition(":")[2])] = q
    elementos = []
    for _vez, pecas in sorted(por_vez.items()):
        lista = [(p, pecas.get(p["ordem"])) for p in d["pecas"]]
        if any(q is None or q.volume_exato is None or abs(q.volume_exato - p["volume"]) > 0.001 * p["volume"] for p, q in lista):
            continue
        primeira = lista[0][1]
        (x0, y0), (x1, y1) = primeira.contorno[:2]
        angulo = math.atan2(y1 - y0, x1 - x0)
        c, s = math.cos(angulo), math.sin(angulo)
        if any(math.dist(q.contorno[k], (x0 + c * x, y0 + s * x)) > 0.005 or abs(q.z0 - primeira.z0) > 0.005
               for p, q in lista for k, x in ((0, p["x"]), (1, p["x"] + p["comprimento"]))):
            continue
        elementos.append({"id": d["viga"], "chave": f"{primeira.id}:capa", "pavimento": d["pavimento"], "x": x0, "y": y0, "z": primeira.z0,
                          "cota": "edificio", "angulo": angulo})
    return {"elementos": elementos} if elementos else {}


MESMA = 1e-4                       # m²


def _posicao_dos_paineis(edificio, ap: dict) -> dict:
    """PRE.13m: cada painel π da peça em cada repetição da laje. O que mudou de forma depois do desenho fica de fora."""
    from shapely.affinity import rotate, translate
    from shapely.geometry import Polygon

    from estructo.colisao import painel_pi_3d as p3
    from estructo.geometria.solidos import solidos_da_laje_na_vista
    from estructo.geometria.solidos_alveolares import PAINEL
    from estructo.modelo import pavimento_tipo as pt
    planta, elementos = p3.planta(ap["modelo_3d"]), []
    x1, y1 = planta.bounds[2:]
    solidos: dict[tuple, dict] = {}
    for pav_id, vez, laje_id, i in ap.get("elementos") or ():
        pav = next((p for p in edificio.pavimentos if p.id == pav_id), None)
        laje = next((x for x in pav.lajes if x.id == laje_id), None) if pav is not None else None
        if laje is None:
            continue
        if (pav_id, laje_id) not in solidos:
            solidos[pav_id, laje_id] = {(q.ocorrencia, int(q.id.rpartition(":")[2])): q for q in solidos_da_laje_na_vista(edificio, laje, pav_id)
                                        if q.tipo == PAINEL}
        q = solidos[pav_id, laje_id].get((vez, i + 1))
        nervura = pt.ler(laje, pav_id, vez).nervura
        if q is None or nervura is None:
            continue
        local = rotate(Polygon(q.contorno, q.furos), -nervura.angulo, origin=(0, 0))
        a0, b0, a1, b1 = local.bounds
        no_lugar = translate(local, -a0, -b0)
        girado = translate(rotate(local, 180, origin=(0, 0)), a1, b1)
        falta, (a, b), graus = min(((forma.symmetric_difference(planta).area, canto, g) for forma, canto, g in (
            (no_lugar, (a0, b0), nervura.angulo), (girado, (a1, b1), nervura.angulo + 180.0))), key=lambda v: v[0])   # o recorte pequeno também decide
        if falta < 0.001 * (x1 + y1) + MESMA:                                             # as medidas da peça são em mm
            t, w = math.radians(nervura.angulo), math.radians(graus)
            elementos.append({"id": laje_id, "chave": q.id, "pavimento": pav_id, "x": a * math.cos(t) - b * math.sin(t),
                              "y": a * math.sin(t) + b * math.cos(t), "z": q.z0, "cota": "edificio", "angulo": math.atan2(math.sin(w), math.cos(w))})
    return {"elementos": elementos} if elementos else {}


def gravar_posicoes(edificio, documentos) -> None:
    """Grava `posicao_modelo` nos documentos gerados (`aplicacoes.detalhar.gerar`)."""
    for doc in documentos:
        pos = posicao_analitica(edificio, doc)
        if pos:
            doc.posicao_modelo = pos


def mudou(gravada: dict, atual: dict, tolerancia: float = 0.005) -> bool:
    """O elemento saiu do lugar do detalhe (± `tolerancia` m, ou 0,001 rad)?"""
    a = {p.get("chave", p["id"]): p for p in (gravada or {}).get("elementos", ())}
    b = {p.get("chave", p["id"]): p for p in (atual or {}).get("elementos", ())}
    if set(a) != set(b):
        return True
    if any(a[k].get("lances") is not None and b[k].get("lances") is not None and (
            len(a[k]["lances"]) != len(b[k]["lances"]) or any(
                abs(u - v) > tolerancia for la, lb in zip(a[k]["lances"], b[k]["lances"]) for u, v in zip(la, lb)))
           for k in a):
        return True                # pilar: lance a mais ou a menos, seção ou cota diferente
    if any(a[k].get("consolos") != b[k].get("consolos") for k in a):
        return True                # PRE.13f: consolo a mais, a menos ou em outro lugar
    return any(abs(a[k][c] - b[k][c]) > tolerancia for k in a for c in ("x", "y", "z")) or \
        any(abs(math.remainder(a[k]["angulo"] - b[k]["angulo"], 2 * math.pi)) > 1e-3 for k in a)
