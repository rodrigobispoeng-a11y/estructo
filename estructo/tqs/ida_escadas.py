"""VI.11k (D-3871): a escada INTEIRA na ida ao TQS: lances inclinados, patamares e a viga do patamar no piso auxiliar.

A API do TQS V26 não cria lance inclinado nem deixa extrair as fôrmas de uma planta com piso auxiliar (D-1174). Com
`ida.pacote(..., escada_inteira=True)` esses elementos saem do que a API monta e vão em «escadas_ldf» da planta, já com os
vértices, as marcas de apoio e os rebaixos do LDF do próprio TQS; a montagem os acrescenta ao texto da planta
(`tools/tqs_ponte/escadas_no_tqs.py`). As cargas nas pontas (D-114) não vão: a escada está no modelo.

Convenções lidas no LDF de escadas em U processadas no TQS V26.8.42 (só o formato):
- `INC comprimento largura rebaixo_do_alto rebaixo_do_baixo planta ordem ângulo`: o comprimento é o livre, da face da viga ao patamar; o
  ângulo aponta do alto para o baixo; a planta é a do extremo sobre a viga (na repetida, ela mesma) e a ordem, a do lance na planta.
- O vértice sobre a viga leva APO; o canto junto de um pilar ou de outra viga cai no nó do cruzamento; o outro vira nó «N» da viga.
- No patamar, a borda sobre a viga não leva marca, e a que corre dentro do pilar leva o nome dele.

Cabe na planta repetida, com lances retos lisos e um só piso auxiliar por patamar. Fora disso, `ValueError` com o motivo.
"""
from __future__ import annotations

import math
from typing import Any

from estructo.geometria import poligonos as pg
from estructo.modelo import escadas as esc

TOL = 0.5                      # cm
NUMERO_DO_LANCE = 8001         # L8001 em diante, como o Modelador do TQS


def plantas_com_escada(edificio) -> set[str]:
    return {p.id for p in edificio.pavimentos if getattr(p, "escadas", None)}


def completar(edificio, plantas: list[dict], pilares: list[dict], avisos: list[str], gama: float) -> None:
    """Põe «escadas_ldf» nas plantas com escada e tira de «vigas» e «lajes» os elementos dos pisos auxiliares. `gama` em kN/m³."""
    proximo = NUMERO_DO_LANCE
    por_id = {p["id"]: p for p in plantas}
    for pav in edificio.pavimentos:
        if not getattr(pav, "escadas", None):
            continue
        planta = por_id[pav.id]
        if planta["repeticoes"] < 2:
            raise ValueError(f"{pav.nome}: escada inteira só vai na planta repetida (o pé apoia na viga da própria planta)")
        dados = _da_planta(edificio, pav, planta, pilares, proximo, gama)
        proximo += len(dados["lances"])
        planta["vigas"] = [v for v in planta["vigas"] if not v["nivel_auxiliar"]]
        planta["lajes"] = [lj for lj in planta["lajes"] if not lj["nivel_auxiliar"]]
        planta["escadas_ldf"] = dados
        avisos.append(f"{pav.nome}: escadas {', '.join(d['titulo'] for d in dados['lances'])} vão inteiras no texto da planta, com "
                      f"os patamares {', '.join(d['nome'] for d in dados['patamares'])}; reprocessar as fôrmas pelo gerenciador do "
                      "TQS as apaga (D-3871)")


def _da_planta(edificio, pav, planta: dict, pilares: list[dict], proximo: int, gama: float) -> dict[str, Any]:
    from estructo.tqs.ida import _secoes_na_planta
    secoes = list(zip([pil["nome"] for pil in pilares for lc in pil["lances"] if lc["planta"] == planta["nome"]],
                      _secoes_na_planta(pilares, planta["nome"])))
    centros = {pil["nome"]: lc["centro"] for pil in pilares for lc in pil["lances"] if lc["planta"] == planta["nome"]}
    baixas = [v for v in planta["vigas"] if v["nivel_auxiliar"]]
    altas = [v for v in planta["vigas"] if not v["nivel_auxiliar"]]
    for v in baixas:
        if len(v["pontos"]) != 2 or v["dfs"] or v["apoios"]:
            raise ValueError(f"{planta['nome']}, {v['nome']}: a viga do piso auxiliar vai reta, sem rebaixo nem apoio próprio")
    if fora := [lj["nome"] for lj in planta["lajes"] if lj["nivel_auxiliar"] and (lj["tipo"] != "Maciça" or lj["furos"] or lj["rebaixo"])]:
        raise ValueError(f"{planta['nome']}: patamar {', '.join(fora)} não é laje maciça sem furo e sem rebaixo")
    ordem = {id(e): k for k, e in enumerate(pav.escadas)}
    conjuntos = _conjuntos(pav)
    nos_em_viga: list[dict] = []
    lances = [_lance(edificio, e, planta, altas, centros, dict(secoes), nos_em_viga, proximo + ordem[id(e)], ordem[id(e)],
                     conjuntos.get(e.id, 1), gama) for e in pav.escadas]
    patamares = [_patamar(lj, baixas, secoes, centros, conjuntos.get(lj["id"], 1)) for lj in planta["lajes"] if lj["nivel_auxiliar"]]
    vigas = [{"nome": v["nome"], "nivel": v["nivel_auxiliar"], "b": v["b"], "h": v["h"], "cargas": _uniformes(planta, v),
              "nos": [_ponta_no_pilar(q, secoes, v["nome"]) for q in v["pontos"]]} for v in baixas]
    return {"vigas": vigas, "patamares": patamares, "lances": lances, "nos_em_viga": nos_em_viga}


def _uniformes(planta: dict, v: dict) -> dict[str, float]:
    if any(c.get("trecho") for c in v["cargas"]):
        raise ValueError(f"{planta['nome']}, {v['nome']}: a viga do piso auxiliar só leva carga em todo o comprimento")
    saida: dict[str, float] = {}
    for c in v["cargas"]:
        saida[c["caso"]] = round(saida.get(c["caso"], 0.0) + c["valor"], 6)
    return _so_g_e_q(saida, v["nome"])


def _so_g_e_q(cargas: dict[str, float], nome: str) -> dict[str, float]:
    if outros := sorted(cargas.keys() - {"G", "Q"}):
        raise ValueError(f"{nome}: caso de carga próprio ({', '.join(outros)}) não vai na escada inteira")
    return {k: v for k, v in cargas.items() if v}


def _conjuntos(pav) -> dict[str, int]:
    """Número da escada de cada lance e patamar: os que se tocam por apoio na laje formam uma só."""
    grupos: list[set[str]] = []
    for e in pav.escadas:
        ids = {e.id} | {a.elemento_id for a in e.apoios if a.tipo == "Laje"}
        juntos = [g for g in grupos if g & ids]
        grupos = [g for g in grupos if not g & ids] + [ids.union(*juntos)]
    return {i: k for k, g in enumerate(grupos, start=1) for i in g}


def _ponta_no_pilar(q, secoes, nome: str) -> dict:
    dentro = [pil for pil, contorno in secoes if pg.ponto_no_poligono(q, contorno) != pg.FORA]
    if not dentro:
        raise ValueError(f"{nome}: a ponta ({q[0]:g}; {q[1]:g}) cm não está num pilar")
    return {"xy": list(q), "pilar": dentro[0]}


def _projecao(q, a, b) -> tuple[float, tuple[float, float]]:
    L = math.dist(a, b)
    u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    t = (q[0] - a[0]) * u[0] + (q[1] - a[1]) * u[1]
    p = (a[0] + u[0] * t, a[1] + u[1] * t)
    return (math.dist(q, p) if -TOL <= t <= L + TOL else math.inf), p


def _trechos(viga: dict):
    return list(zip(viga["pontos"], viga["pontos"][1:]))


def _cruzamentos(viga: dict, altas: list[dict], centros: dict, secoes: dict) -> list[tuple[tuple[float, float], float]]:
    """(ponto sobre o eixo da viga, alcance) dos pilares e das outras vigas: o canto a menos do alcance cai nesse nó."""
    saida = []
    for a, b in _trechos(viga):
        for nome, c in centros.items():
            d, p = _projecao(c, a, b)
            if d <= TOL:
                saida.append((p, max(abs(_projecao(q, a, b)[1][0] - p[0]) + abs(_projecao(q, a, b)[1][1] - p[1]) for q in secoes[nome])))
        for v in altas:
            if v is not viga:
                for c, d2 in _trechos(v):
                    if (p := _intersecao(a, b, c, d2)) is not None:
                        saida.append((p, v["b"] / 2))
    return saida


def _intersecao(a, b, c, d):
    ux, uy, vx, vy = b[0] - a[0], b[1] - a[1], d[0] - c[0], d[1] - c[1]
    det = ux * vy - uy * vx
    if abs(det) < 1e-6 * math.hypot(ux, uy) * math.hypot(vx, vy):
        return None
    t = ((c[0] - a[0]) * vy - (c[1] - a[1]) * vx) / det
    s = ((c[0] - a[0]) * uy - (c[1] - a[1]) * ux) / det
    folga_t, folga_s = TOL / math.hypot(ux, uy), TOL / math.hypot(vx, vy)
    if -folga_t <= t <= 1 + folga_t and -folga_s <= s <= 1 + folga_s:
        return (a[0] + ux * t, a[1] + uy * t)
    return None


def _lance(edificio, e, planta: dict, altas, centros, secoes, nos_em_viga, numero: int, ordem: int, conjunto: int, gama: float) -> dict:
    from estructo.tqs.ida import _cm, _tf, _xy, nome_do_caso
    onde = f"{planta['nome']}, escada {e.nome}"
    if e.tipo != "Lisa" or len(e.pontos) != 2 or esc.muda_de_direcao(e):
        raise ValueError(f"{onde}: só o lance reto liso vai inteiro")
    pontas = sorted(((_cm(d), _xy(q)) for d, q in zip((e.desnivel_inicio, e.desnivel_fim), e.pontos)), key=lambda x: x[0])
    (alto, p_alto), (baixo, p_baixo) = pontas
    pe = _cm(planta["pe_direito"])
    no_alto = abs(alto) <= TOL                       # o lance de cima chega à viga da planta; o de baixo parte da de baixo
    if not no_alto and abs(baixo - pe) > TOL:
        raise ValueError(f"{onde}: nenhuma ponta na cota da planta")
    apoio = p_alto if no_alto else p_baixo
    perto = min(((_projecao(apoio, a, b)[0], v) for v in altas for a, b in _trechos(v)), key=lambda x: x[0], default=(math.inf, None))
    if perto[0] > TOL:
        raise ValueError(f"{onde}: a ponta na cota da planta não está no eixo de uma viga")
    viga = perto[1]
    L, larg = math.dist(p_alto, p_baixo), _cm(e.largura)
    u = ((p_baixo[0] - p_alto[0]) / L, (p_baixo[1] - p_alto[1]) / L)          # do alto para o baixo
    n = (-u[1] * larg / 2, u[0] * larg / 2)
    # anti-horário a partir da ponta sobre a viga, como o TQS grava
    fora = p_baixo if no_alto else p_alto
    s = 1 if no_alto else -1
    cantos = [((apoio[0] + s * n[0], apoio[1] + s * n[1]), "APO", True), ((apoio[0] - s * n[0], apoio[1] - s * n[1]), "LIV", True),
              ((fora[0] - s * n[0], fora[1] - s * n[1]), "LIV", False), ((fora[0] + s * n[0], fora[1] + s * n[1]), "LIV", False)]
    nos = _cruzamentos(viga, altas, centros, secoes)
    vertices = []
    for q, marca, na_viga in cantos:
        if na_viga:
            alvo = min(((math.dist(q, p), p) for p, alcance in nos if math.dist(q, p) <= alcance + TOL), default=None)
            if alvo:
                q = alvo[1]
            elif not any(x["viga"] == viga["nome"] and math.dist(x["xy"], q) <= TOL for x in nos_em_viga):
                nos_em_viga.append({"viga": viga["nome"], "xy": _duas(q)})
        dfs = (alto if no_alto else baixo) if na_viga else (baixo if no_alto else alto)
        vertices.append({"xy": _duas(q), "nivel": 0 if na_viga else -1, "marca": marca, "dfs": dfs})
    livre = L - viga["b"] / 2
    cargas: dict[str, float] = {}
    for c in e.cargas:
        nome = nome_do_caso(edificio, c)
        cargas[nome] = round(cargas.get(nome, 0.0) + _tf(c.valor), 6)
    return {"nome": f"L{numero}", "titulo": e.nome, "piso": _cm(e.piso), "espelho": _cm(e.espelho), "espelhos": esc.numero_de_espelhos(e),
            "area": round(livre * larg, 2), "comprimento": round(livre, 2), "largura": larg, "alto": alto, "baixo": baixo, "ordem": ordem,
            "angulo": round(math.degrees(math.atan2(u[1], u[0])) % 360.0, 3), "espessura": _cm(e.espessura), "conjunto": conjunto,
            "vertices": vertices, "cargas": _so_g_e_q(cargas, onde),
            "degraus": round(_tf(gama * esc.degraus_na_area_inclinada(e)), 4)}               # tf/m² na inclinação: o TQS só pesa a laje (D-3872)


def _duas(q) -> list[float]:
    return [round(q[0], 4), round(q[1], 4)]


def _patamar(laje: dict, baixas: list[dict], secoes, centros, conjunto: int) -> dict:
    """Contorno anti-horário. A borda no eixo da viga do piso auxiliar vira canto na face do pilar → nó da ponta da viga →
    nó da outra ponta → canto; sem viga, todas as bordas são livres."""
    pts = [tuple(q) for q in laje["contorno"]]
    if pg.area_assinada(pts) < 0:
        pts.reverse()
    nivel = laje["nivel_auxiliar"]
    vertices: list[dict] = []
    area = abs(pg.area_assinada(pts))
    n = len(pts)
    sobre = [next((v for v in baixas if v["nivel_auxiliar"] == nivel and all(_projecao(q, *v["pontos"])[0] <= TOL for q in (a, b))), None)
             for a, b in zip(pts, pts[1:] + pts[:1])]
    for k in range(n):
        a, b, antes = pts[k], pts[(k + 1) % n], pts[k - 1]
        if sobre[k] is None:
            if sobre[k - 1] is None:
                vertices.append({"xy": _duas(a), "nivel": nivel, "marca": "LIV"})
            continue
        v, depois = sobre[k], pts[(k + 2) % n]
        area -= v["b"] / 2 * math.dist(a, b)
        pontas = sorted(v["pontos"], key=lambda q: math.dist(q, a))
        for ponta, canto, vizinho, entra in ((pontas[0], a, antes, True), (pontas[-1], b, depois, False)):
            pilar, contorno = next(((nome, c) for nome, c in secoes if pg.ponto_no_poligono(ponta, c) != pg.FORA), (None, None))
            if pilar is None or pg.ponto_no_poligono(canto, contorno) == pg.FORA:
                raise ValueError(f"{laje['nome']}: o canto do patamar sobre a {v['nome']} não está no pilar da ponta dela")
            face = {"xy": _duas(_saida(canto, vizinho, contorno)), "nivel": nivel, "marca": pilar if entra else "LIV"}
            no = {"xy": _duas(ponta), "nivel": nivel, "marca": "" if entra else pilar}
            vertices += [face, no] if entra else [no, face]
    return {"nome": laje["nome"], "nivel": nivel, "espessura": laje["espessura"], "area": round(area, 2), "conjunto": conjunto,
            "vertices": vertices, "cargas": _so_g_e_q(dict(laje["cargas"]), laje["nome"])}


def _saida(de, para, contorno) -> tuple[float, float]:
    """Onde o segmento `de` (dentro do contorno) → `para` cruza o contorno."""
    cortes = [p for c, d in zip(contorno, contorno[1:] + contorno[:1]) if (p := _intersecao(de, para, c, d)) is not None and math.dist(p, de) > TOL]
    if not cortes:
        raise ValueError("o patamar cabe inteiro dentro do pilar")
    return min(cortes, key=lambda p: math.dist(p, de))
