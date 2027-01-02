"""PRE.13n (D-3706): a armadura negativa da capa da viga pré-moldada em «Ferros em 3D», no IFC, no Viewer e no Tekla. Sem Qt.

Eixos (m) da primeira peça da viga, como em `viga_pre_3d`: x ao longo dela, y na largura (o u da seção) e z do fundo para cima. Cada barra
fica no lugar do corte do apoio que ela atravessa; a que corre só no meio do vão, nos cantos dos estribos da peça. As emendas engarrafam
como na viga moldada no local (`viga_3d`). Os estribos são os da peça e estão no desenho dela."""
from __future__ import annotations

import math
from dataclasses import replace

from estructo.colisao import barra3d as b3
from estructo.colisao import hospedeiro as hp
from estructo.colisao import viga_3d as v3
from estructo.colisao import viga_pre_3d as vp3

CANTO = 1.0 - 1.0 / math.sqrt(2.0)
MESMO = 1e-6
ENTRE_CAMADAS = 2.0                 # cm, livres
DE_TOPO = 1.0                       # cm


def dados(capa, faixas) -> dict:
    """Da `viga_capa_armadura.CapaArmada` e das `faixas_da_capa` dela, em tipos simples; as barras em cm, no formato de `viga_3d`."""
    ent = capa.dimensionamento.entrada
    pecas = sorted(capa.pecas, key=lambda p: p.no_eixo[0])
    zero = pecas[0].no_eixo[0]
    corpo = max((t for p in pecas for t in p.trechos), key=lambda t: t.s1 - t.s0)
    us = [u for u, _v in corpo.poligono]
    return {"viga": capa.viga_id, "pavimento": capa.pavimento_id, "cobrimento": capa.dimensionamento.parametros.cobrimento,
            "barras": _pecas(capa, (faixas[0][0] + faixas[0][1]) / 2.0, zero, capa.h_peca),
            "pecas": [{"ordem": p.ordem, "x": round(p.no_eixo[0] - zero, 6), "comprimento": round(p.comprimento, 6), "volume": round(p.volume, 6),
                       "trechos": [[t.s0, t.s1, [list(q) for q in t.poligono]] for t in p.trechos]} for p in pecas],
            "capa": [[*map(float, f)] for f in faixas], "x0": round(ent.s_inicio - zero, 6), "x1": round(ent.s_fim - zero, 6),
            "apoios": [[a.nome, round(a.s0 - zero, 6), round(a.s1 - zero, 6)] for a in ent.apoios], "largura": [min(us), max(us)]}


def _pecas(capa, centro: float, zero: float, junta: float) -> list[dict]:
    ent, arm, cob = capa.dimensionamento.entrada, capa.armacao, capa.dimensionamento.parametros.cobrimento
    no_eixo = {a.nome: a.centro for a in ent.apoios}
    largura = min(a.largura for a in capa.apoios)
    dentro = largura <= ent.alma(ent.b) + MESMO                         # os estribos da peça envolvem as barras
    grossa = max(b.phi for b in arm.barras)
    pino = v3.pino_estribo(capa.estribo_mm, "50A", grossa) if dentro else 0.0
    borda = cob + capa.estribo_mm / 1000.0
    usadas: dict[tuple, int] = {}
    saida: list[dict] = []
    so_no_vao: set[str] = set()
    for b in arm.barras:
        marca, r = arm.marca(b), b.phi / 2000.0
        apoio = next((a for a in capa.apoios if b.s0 - MESMO <= no_eixo[a.nome] <= b.s1 + MESMO and sum(q[3] == marca for q in a.posicoes)
                      >= usadas.get((a.nome, marca), 0) + b.qtd), None)
        if apoio is not None:
            ja = usadas.get((apoio.nome, marca), 0)
            usadas[apoio.nome, marca] = ja + b.qtd
            topo = max(y for _x, y, _phi, _n in apoio.posicoes)
            lugares = [(x - apoio.largura / 2, y, y > topo - 0.01) for x, y, _phi, n in apoio.posicoes if n == marca][ja:ja + b.qtd]
        else:                                                           # só no vão: de canto a canto
            meia = largura / 2 - borda - r
            lugares = [(-meia + 2 * meia * (k / (b.qtd - 1) if b.qtd > 1 else 0.5), ent.h - borda - r, True) for k in range(b.qtd)]
        entra = max(0.0, pino / 2000.0 - r) * CANTO                     # a de canto assenta na dobra do estribo (D-383)
        if apoio is None:
            so_no_vao |= {f"N{marca}:superior:{len(saida) + k}" for k in range(b.qtd)}
        canto = largura / 2 - borda - r                                 # o eixo dela encostada na perna do estribo
        # o corte espaça as barras pela mais grossa do apoio: a mais fina do canto fica até a meia diferença dos ø para dentro dele
        sobra = (max((phi for *_q, phi, _n in apoio.posicoes), default=b.phi) - b.phi) / 2000.0 if apoio is not None and dentro else 0.0
        for u, z, da_camada_de_cima in lugares:
            lado = 0.0 if abs(u) < canto - sobra - 0.001 else -math.copysign(1.0, u)
            if lado and dentro:
                u = -lado * (canto - entra)
            if da_camada_de_cima:
                z = (ent.h - borda - r if lado and dentro else z) - entra
            saida.append({"id": f"N{marca}:superior:{len(saida)}", "marca": marca, "phi": b.phi, "aco": arm.aco, "uso": "longitudinal",
                          "papel": "longitudinal", "lado": [0.0, lado, -1.0],
                          "pontos": [[round(v * 100.0, 4) for v in q] for q in _pontos(b, b.s0 - zero, b.s1 - zero, centro + u, z)]})
    _afastar_do_canto([p for p in saida if p["id"] in so_no_vao], saida, centro * 100.0, junta * 100.0)
    v3._recuar_das_pernas(saida)
    for p in saida:
        p["pontos"] = [list(q) for q in p["pontos"]]                    # listas, como o arquivo do edifício as devolve
    _separar_as_de_topo(saida)
    for g in arm.grampos_ancoragem:                                     # em U, deitado, logo abaixo da camada de cima
        marca, env = arm.marca(g), b3.diametro_envolvente(g.phi) / 1000.0
        z = min((p["pontos"][-1][2] / 100.0 - p["phi"] / 2000.0 for p in saida), default=ent.h - borda) - env / 2
        m, r = largura / 2 - borda - env / 2, g.phi / 2000.0
        curva, ponta = (g.s0 + r, g.s1) if g.sentido > 0 else (g.s1 - r, g.s0)
        for i in range(g.qtd):
            pontos = [(x - zero, centro + u, z - i * env) for x, u in ((ponta, -m), (curva, -m), (curva, m), (ponta, m))]
            saida.append({"id": f"N{marca}:grampo:{len(saida)}", "marca": marca, "phi": g.phi, "aco": arm.aco, "uso": "longitudinal", "papel": "longitudinal",
                          "pontos": [[round(v * 100.0, 4) for v in q] for q in pontos], "sem_engarrafar": True, "encosta_face": "superior"})
    return saida


def _env(p: dict) -> float:
    """cm, com as nervuras."""
    return b3.diametro_envolvente(p["phi"]) / 10.0


def _trecho(p: dict) -> tuple[float, float]:
    xs = [q[0] for q in p["pontos"]]
    return min(xs), max(xs)


def _altura(p: dict) -> float:
    return p["pontos"][len(p["pontos"]) // 2][2]


def _afastar_do_canto(do_vao: list[dict], todas: list[dict], centro: float, junta: float) -> None:
    """A barra que corre só no vão sai do canto (cm) quando outra corre inteira ao lado dela ali, ou quando já há duas emendadas: o canto
    recebe uma barra e a emenda dela. Vai para dentro, até a primeira posição com folga para a vizinha e a emenda da vizinha; sem lugar na camada, desce
    para a seguinte, sempre acima da junta com a peça."""
    for p in sorted(do_vao, key=lambda p: (_trecho(p)[1] - _trecho(p)[0])):            # a mais curta é a que sai
        (a, b), y, z = _trecho(p), p["pontos"][0][1], _altura(p)
        no_trecho = [(o, *_trecho(o)) for o in todas if o is not p and min(b, _trecho(o)[1]) > max(a, _trecho(o)[0]) + MESMO]
        no_canto = [(o, c, d) for o, c, d in no_trecho if math.hypot(o["pontos"][0][1] - y, _altura(o) - z) < (_env(o) + _env(p)) / 2]
        inteira = any((c <= a + MESMO and d >= b - MESMO) for _o, c, d in no_canto)
        tres = any(min(b, d, f) > max(a, c, e) + MESMO for k, (_o, c, d) in enumerate(no_canto) for _q, e, f in no_canto[k + 1:])
        if not (inteira or tres):
            continue
        for camada in range(3):
            baixo = z - camada * (ENTRE_CAMADAS + _env(p))
            if baixo - _env(p) / 2 < junta + ENTRE_CAMADAS:
                break
            vizinhas = [(o["pontos"][0][1], (_env(o) + _env(p)) / 2 + min(_env(o), _env(p))) for o, _c, _d in no_trecho if abs(_altura(o) - baixo) < (_env(o) + _env(p)) / 2]
            lugares = (y + math.copysign(0.1 * k, centro - y) for k in range(int(abs(y - centro) / 0.1) + 1))
            novo = next((v for v in lugares if abs(v - centro) >= _env(p) and all(abs(o - v) >= folga for o, folga in vizinhas)), None)
            if novo is not None:                                                        # a simétrica dela vem do outro lado
                for q in p["pontos"]:
                    q[1], q[2] = round(novo, 4), round(q[2] + baixo - z, 4)
                break


def _separar_as_de_topo(barras: list[dict]) -> None:
    """Duas barras em linha, uma começando onde a outra acaba: cada ponta recua até as duas não se tocarem (milímetros, na folga de corte)."""
    for k, p in enumerate(barras):
        for o in barras[k + 1:]:
            if math.hypot(o["pontos"][0][1] - p["pontos"][0][1], _altura(o) - _altura(p)) >= (_env(o) + _env(p)) / 2:
                continue
            esq, dir_ = (p, o) if _trecho(p)[0] <= _trecho(o)[0] else (o, p)
            fim, comeco = _trecho(esq)[1], _trecho(dir_)[0]
            falta = (_env(o) + _env(p)) / 2 + 0.1 - (comeco - fim)
            if falta > 0.0 and fim - comeco <= DE_TOPO:                                  # mais sobrepostas, é emenda
                for q in esq["pontos"]:
                    q[0] -= falta / 2 if q[0] == fim else 0.0
                for q in dir_["pontos"]:
                    q[0] += falta / 2 if q[0] == comeco else 0.0


def _pontos(b, x0: float, x1: float, y: float, z: float) -> list[tuple]:
    """O eixo da barra, com os ganchos (cm, por fora) para baixo."""
    r = b.phi / 2000.0
    a, c = x0 + (r if b.gancho_e else 0.0), x1 - (r if b.gancho_d else 0.0)
    return [*([(a, y, z - b.gancho_e / 100.0 + r)] if b.gancho_e else []), (a, y, z), (c, y, z),
            *([(c, y, z - b.gancho_d / 100.0 + r)] if b.gancho_d else [])]


def colocar(d: dict, nome: str) -> tuple[list, list, set]:
    """(barras, concreto, contatos esperados)."""
    barras, _concreto, contatos = v3.barras({"pecas": d["barras"], "concreto": []})
    return [replace(b, elemento=nome) for b in barras], concreto(d), contatos


def levar_as_pecas(documentos) -> None:
    """D-3882: cada desenho de peça guarda as barras da capa que passam por cima dela, nos eixos da peça, para os ganchos dos estribos as
    evitarem. O desenho de várias peças iguais guarda as de todas."""
    capas = {}
    for doc in documentos:
        ap = doc.aplicacao or {}
        if ap.get("tipo") == "viga_capa" and ap.get("modelo_3d"):
            d = ap["modelo_3d"]
            barras = colocar(d, "capa")[0]
            capas |= {(d["viga"], d["pavimento"], p["ordem"]): (p, barras) for p in d["pecas"]}
    for doc in documentos:
        ap = doc.aplicacao or {}
        if ap.get("tipo") != "viga_peca" or not ap.get("modelo_3d"):
            continue
        guardadas: dict[tuple, None] = {}
        giradas = {tuple(e) for e in ap.get("giradas") or ()}
        larga = max(u for *_s, contorno in ap["modelo_3d"]["trechos"] for u, _v in contorno) if giradas else 0.0
        for elemento in ap.get("elementos") or ():
            p, barras = capas.get(tuple(elemento), ({}, ()))
            for b in barras:
                pontos = tuple((round(x - p["x"], 5), round(y, 5), round(z, 5)) for x, y, z in b.pontos)
                if tuple(elemento) in giradas:                      # PRE.15d: no sentido em que a peça está desenhada
                    pontos = tuple((round(p["comprimento"] - x, 5), round(larga - y, 5), z) for x, y, z in pontos)
                if min(q[0] for q in pontos) < p["comprimento"] and max(q[0] for q in pontos) > 0.0:
                    guardadas[b.bitola, b.aco, pontos] = None
        if guardadas:
            ap["modelo_3d"]["da_capa"] = [[phi, aco, [list(q) for q in pontos]] for phi, aco, pontos in guardadas]


def sobre_a_peca(d: dict) -> list[b3.Barra3D]:
    """As barras da capa guardadas em `modelo_3d` da peça."""
    return [b3.Barra3D(f"capa:{k}", tuple(tuple(q) for q in pontos), bitola=phi, aco=aco, elemento="capa")
            for k, (phi, aco, pontos) in enumerate(d.get("da_capa") or ())]


def concreto(d: dict) -> list[hp.Prisma]:
    """As peças, a capa e o trecho de cada apoio, onde os ganchos descem."""
    saida = []
    for p in d["pecas"]:
        da_peca = vp3.concreto({"nome": f"Peça {p['ordem']}", "comprimento": p["comprimento"], "cobrimento": d["cobrimento"], "trechos": p["trechos"],
                                "capa": []})
        saida += [replace(q, origem=(q.origem[0] + p["x"], 0.0, 0.0)) for q in da_peca]

    def prisma(ident, x0, x1, u0, u1, z0, z1, papel):
        return hp.Prisma(ident, ((u0, z0), (u1, z0), (u1, z1), (u0, z1)), x1 - x0, origem=(x0, 0.0, 0.0), eixo_u=(0.0, 1.0, 0.0),
                         eixo_v=(0.0, 0.0, 1.0), cobrimento=d["cobrimento"], papel=papel)
    saida += [prisma(f"Capa {k}" if k > 1 else "Capa", d["x0"], d["x1"], *f, "viga") for k, f in enumerate(d["capa"], 1)]
    return saida + [prisma(nome, x0, x1, *d["largura"], 0.0, d["capa"][0][2], "pilar") for nome, x0, x1 in d["apoios"] if x1 - x0 > MESMO]
