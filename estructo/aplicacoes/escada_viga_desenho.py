"""D-543: documento de desenho das escadas com viga inclinada (espinha de peixe e balanço), com as regras de desenho da
rotina de escadas do Eng. Rodrigo (lisa.lsp e plissada.lsp 1.9) estendidas. Sem Qt.

- planta: a da lisa (degraus, seta, «SOBE», cotas dos degraus em cadeia, total e largura), a viga do balanço (visível ao
  lado dos degraus; a da espinha fica sob eles e não se desenha), marcas dos cortes A-A e B-B;
- corte A-A, no eixo da viga: a viga e os apoios num contorno só (com os degraus cortados, na espinha); as barras da
  viga inteiras, a faixa dos estribos 4,2 t abaixo do fundo (esc:faixa), as negativas dos degraus cortadas (círculos) e
  a distribuição deles; as barras da viga desenhadas fora, deslocadas na vertical de múltiplos de D = 18 t como na
  lisa (chegada −2D, principal −D, porta-estribos +D, negativa e reforço +2D), com a medida de cada trecho e a chamada;
- corte B-B, no meio do degrau do meio, à direita do A-A: o degrau e a viga num contorno só, o estribo, as barras da
  viga cortadas, a negativa do degrau inteira e a distribuição cortada; a negativa desenhada fora 14 t abaixo;
- embaixo de tudo: o estribo da viga (como o da plissada) e a distribuição dos degraus, reta, chamada em cima.
"""
from __future__ import annotations

import math
from dataclasses import asdict

from estructo.aplicacoes import escada_apoios as eap
from estructo.aplicacoes import escada_desenho as ed
from estructo.aplicacoes import escada_plissada_desenho as epd
from estructo.aplicacoes import sapata_desenho as sd
from estructo.desenho import documento as dd
from estructo.desenho.ferro_desenho import FORMATO_ESCRITORIO


def _uniao(polis):
    import pyclipper
    k = 1e6
    pc = pyclipper.Pyclipper()
    for pol in polis:
        cam = [(round(x * k), round(z * k)) for x, z in pol]
        # todos no mesmo sentido: com sentidos opostos, a parte sobreposta se anula e sobra uma linha dentro do concreto
        pc.AddPath(cam if pyclipper.Orientation(cam) else cam[::-1], pyclipper.PT_SUBJECT, True)
    uniao = pc.Execute(pyclipper.CT_UNION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
    # o arredondamento deixa frestas de 1 µm entre o topo da viga e os triângulos, que estão na mesma reta: viravam uma linha
    # dentro do concreto (D-2805). O contorno cresce e volta 10 µm, que as fecha
    for d_ in (10, -10):
        pco = pyclipper.PyclipperOffset(miter_limit=100.0)
        pco.AddPaths(uniao, pyclipper.JT_MITER, pyclipper.ET_CLOSEDPOLYGON)
        uniao = pco.Execute(d_)
    return [[(x / k, z / k) for x, z in pol] for pol in pyclipper.CleanPolygons(uniao, 2.0) if pol]


def _faixa_da_viga(arm, apoios=()):
    """A viga no corte A-A como a laje da lisa com h = h_v: fundo inclinado primeiro (para `escada_apoios._ligacoes`),
    seguindo pelos patamares com a mesma seção até os apoios. Sem patamar, a viga atravessa a viga de apoio até a face
    de fora dela (como as barras), com o topo limitado ao nível do piso, para o contorno fechar sem degraus (pedido do
    Eng. Rodrigo, 23/11/2026: «verifique essas quebras de continuidade»)."""
    from estructo.aplicacoes import escada_lisa as el
    g = arm.geo
    r, tg, u, hv, dl = g["rotina"], g["tg"], g["u"], g["hv"], g["delta"]
    x0, Xe, ti, ne = r["x0"], r["Xe"], r["topo_i"], r["ne"]
    vi, _t, _l = el._apoios_da_ponta(apoios, "Início")
    vf, _t, _l = el._apoios_da_ponta(apoios, "Fim")
    if not r["temPI"] and vi is not None:
        x0 = min(x0, vi.s0)
    if not r["temPS"] and vf is not None:
        Xe = max(Xe, vf.s1)

    def top(s):
        return dl + s * tg

    def fundo(s):
        return dl + s * tg - hv * u

    p0 = (r["xi"], ti - hv) if r["temPI"] else (x0, fundo(x0))
    # embaixo, sem patamar, a viga é cortada na horizontal no fundo da viga de apoio (pedido de 23/11/2026)
    corte_pe = None
    if not r["temPI"] and vi is not None:
        zf = vi.z_topo - vi.altura
        if fundo(x0) < zf - 1e-9:
            corte_pe = zf
            p0 = ((zf - dl + hv * u) / tg, zf)
    p1 = (r["xs"], ne - hv) if r["temPS"] else (Xe, fundo(Xe))
    pts = [p0, p1]
    if r["temPS"]:
        pts += [(Xe, ne - hv), (Xe, ne), ((ne - dl) / tg, ne)]
    elif top(Xe) > ne + 1e-9:
        pts += [(Xe, ne), ((ne - dl) / tg, ne)]
    else:
        pts += [(Xe, top(Xe))]
    if r["temPI"]:
        pts += [((ti - dl) / tg, ti), (x0, ti), (x0, ti - hv)]
    elif top(x0) > ti + 1e-9:
        pts += [((ti - dl) / tg, ti), (x0, ti)]
    else:
        pts += [(x0, top(x0))]
    if corte_pe is not None:
        pts.append((x0, corte_pe))
    return pts


def concreto_do_corte(arm, apoios) -> list:
    """O concreto cortado no eixo da viga, em (s, z): a viga, os apoios com as ligações deles e, na espinha, os degraus
    e os triângulos, numa peça só."""
    g = arm.geo
    faixa = _faixa_da_viga(arm, apoios)
    polis = [faixa] + [a.retangulo() for a in apoios]
    for ext in dict.fromkeys(a.extremo for a in apoios):
        polis += eap._ligacoes(apoios, faixa, ext)
    if arm.tipo == "Espinha de peixe":
        s_k, e, placa = g["s_k"], g["e"], arm.espessura
        for k in range(g["n"] - 1):
            T = (k + 1) * e
            polis.append([(s_k[k], T - placa), (s_k[k + 1], T - placa), (s_k[k + 1], T), (s_k[k], T)])
            if not g["espelho"]:
                polis.append([(s_k[k], T - placa), (s_k[k + 1], T - placa), (s_k[k], T - placa - e)])
    return _uniao(polis)


def corte_aa(d, arm, apoios) -> None:
    from estructo.aplicacoes import escada_viga as ev
    f, t, g = d.f, d.t, arm.geo
    n0 = len(f.objetos)
    d.ocupacao_desde(n0)
    P = {p.familia: p for p in arm.pecas}
    s_k, e, n = g["s_k"], g["e"], g["n"]
    placa = arm.espessura
    for pol in concreto_do_corte(arm, apoios):
        f.prim(ed.N_FORMA, "Polilinha", pol, fechada=True)
    if arm.tipo == "Balanço":
        # os degraus ficam atrás da viga lateral: a projeção deles em linha pontilhada (pedido de 23/11/2026)
        for k in range(n - 1):
            T = (k + 1) * e
            f.prim(ed.N_PROJECAO, "Polilinha", [(s_k[k], T - placa), (s_k[k + 1], T - placa), (s_k[k + 1], T),
                                                 (s_k[k], T)], fechada=True)
    # barras da viga inteiras
    for p in arm.pecas:
        if p.familia == "viga pele":                      # D-575: uma linha por altura (as duas faces se cobrem)
            with f.no_conjunto(f"N{p.marca}"):
                for linha in g["pele"]["linhas"]:
                    f.prim(ed.N_FERRO, "Polilinha", [tuple(q) for q in linha])
        elif p.familia.startswith("viga"):
            with f.no_conjunto(f"N{p.marca}"):            # o ferro como conjunto (23/11/2026)
                f.prim(ed.N_FERRO, "Polilinha", [tuple(q) for q in p.pontos])
    # negativas dos degraus cortadas e a distribuição embaixo delas
    ng, ds = P["degrau negativa"], P["degrau distribuição"]
    c, q = arm.cobrimento, g["q_degrau"]
    for k in range(n - 1):
        T = (k + 1) * e
        a, b = s_k[k] + c + ng.bitola / 2000, s_k[k + 1] - c - ng.bitola / 2000
        with f.no_conjunto(f"N{ng.marca}"):
            for j in range(q):
                d._ponto(a + (b - a) * j / max(1, q - 1), T - g["ad"], ng.bitola)
        if arm.tipo == "Espinha de peixe":
            z = T - g["ad"] - (ng.bitola + ds.bitola) / 2000 - ev.folga_da_distribuicao(arm)
            with f.no_conjunto(f"N{ds.marca}"):
                f.prim(ed.N_FERRO, "Linha", [(s_k[k] + c, z), (s_k[k + 1] - c, z)])
    # os U da ligação do degrau, de lado (D-2722)
    if "degrau ligação" in P:
        with f.no_conjunto(f"N{P['degrau ligação'].marca}"):
            for alto, baixo in (q_ for d_ in g["ligacao"]["posicoes"] for q_ in d_):
                f.prim(ed.N_FERRO, "Linha", [alto, baixo])
    # faixas dos estribos 4,2 t abaixo do fundo, uma por trecho da viga (lance e patamares: pedido do Eng. Rodrigo de
    # 26/11/2026, «os trechos horizontais também devem receber estribos»), do 1º ao último estribo do trecho
    est = P["estribo viga"]
    al = math.atan(g["tg"])
    rot = f"N{est.marca} ø {est.bitola:g} C/{est.espacamento * 100:g}"
    D = 4.2 * t
    for tr in g.get("estribos", ()):
        k1, k2 = tr["posicoes"][0][0], tr["posicoes"][-1][0]
        with f.no_conjunto(f"N{est.marca}"):
            if tr["tipo"] == "inclinado":
                dirv = (math.sin(al), -math.cos(al))
                pa = (k1[0] + dirv[0] * D, k1[1] + dirv[1] * D)
                pc = (k2[0] + dirv[0] * D, k2[1] + dirv[1] * D)
                d._faixa(k1, k2, pa, pc, dirv, rot)
            else:
                d._faixa_patamar(k1, k2, (0.0, -1.0), rot)
    # barras da viga fora (D = 18 t na vertical, como a lisa)
    Dv = 18.0 * t
    # a pele entre o gabarito e a positiva (Eng. Rodrigo, 27/11/2026, como nas vigas); as positivas descem uma fila
    tem_pele = any(p.familia == "viga pele" for p in arm.pecas)
    desl = {"viga chegada": -2 - tem_pele, "viga inferior": -1 - tem_pele, "viga porta-estribo": 1, "viga negativa": 2,
            "viga reforço": 2, "viga pele": -1}
    for p in arm.pecas:
        if p.familia in desl:
            d._barra_fora(p, [(x, z + desl[p.familia] * Dv) for x, z in p.pontos], None,
                          horizontal=p.familia == "viga reforço")


def corte_bb(d, arm) -> list:
    """Olhando no sentido da subida: x = −y (y na largura, + à esquerda da subida) e z do corte A-A."""
    from estructo.aplicacoes import escada_viga as ev
    f, t, g = d.f, d.t, arm.geo
    n0 = len(f.objetos)
    d.ocupacao_desde(n0)
    P = {p.familia: p for p in arm.pecas}
    b, c, placa = arm.largura, arm.cobrimento, arm.espessura
    T, zt, zb = g["T"], g["zt"], g["zb"]
    yv0, yv1 = -g["faixa"][1], -g["faixa"][0]
    degrau = [(-b / 2, T - placa), (b / 2, T - placa), (b / 2, T), (-b / 2, T)]
    if arm.tipo == "Espinha de peixe":
        viga = [(yv0, zb), (yv1, zb), (yv1, T - placa), (yv0, T - placa)]     # com o triângulo de ligação
    else:
        viga = [(yv0, zb), (yv1, zb), (yv1, zt), (yv0, zt)]
    for pol in _uniao([degrau, viga]):
        f.prim(ed.N_FORMA, "Polilinha", pol, fechada=True)
    zt_v = viga[2][1]
    est, ng, ds = P["estribo viga"], P["degrau negativa"], P["degrau distribuição"]
    ye0, ye1, ze0, ze1 = yv0 + c, yv1 - c, zb + c, zt_v - c
    with f.no_conjunto(f"N{est.marca}"):
        f.prim(ed.N_FERRO, "Polilinha", [(ye0, ze0), (ye1, ze0), (ye1, ze1), (ye0, ze1)], fechada=True)
    # barras da viga: a principal embaixo, os porta-estribos em cima, tangentes ao estribo
    inf, pe = P["viga inferior"], P["viga porta-estribo"]
    for p_, z in ((inf, ze0 + (est.bitola + inf.bitola / 2) / 1000), (pe, ze1 - (est.bitola + pe.bitola / 2) / 1000)):
        r = est.bitola / 1000 + p_.bitola / 2000
        with f.no_conjunto(f"N{p_.marca}"):
            for j in range(p_.quantidade):
                d._ponto(ye0 + r + (ye1 - ye0 - 2 * r) * j / max(1, p_.quantidade - 1), z, p_.bitola)
    # D-575: pele e torção nas faces laterais, encostadas no estribo, nas alturas do cálculo (na perpendicular à rampa)
    pl = P.get("viga pele")
    if pl is not None:
        r = est.bitola / 1000 + pl.bitola / 2000
        with f.no_conjunto(f"N{pl.marca}"):
            for prof in g["pele"]["profs"]:
                for y in (ye0 + r, ye1 - r):
                    d._ponto(y, zt - prof * g["u"], pl.bitola)
    # a negativa do degrau inteira e a distribuição cortada embaixo dela
    pts_ng = [(-y, zz) for y, zz in ng.pontos]
    with f.no_conjunto(f"N{ng.marca}"):
        f.prim(ed.N_FERRO, "Polilinha", pts_ng)
    z = T - g["ad"] - (ng.bitola + ds.bitola) / 2000 - ev.folga_da_distribuicao(arm)
    a, bb = -b / 2 + c + ds.bitola / 2000, b / 2 - c - ds.bitola / 2000
    with f.no_conjunto(f"N{ds.marca}"):
        for y in ev.ys_distribuicao(arm, a, bb):
            d._ponto(-y, z, ds.bitola)
    if "degrau ligação" in P:                                # o U do degrau do meio, de frente (D-2722)
        lig = P["degrau ligação"]
        (_s, z_alto), (_s2, z_baixo) = g["ligacao"]["posicoes"][g["km"]][0]
        with f.no_conjunto(f"N{lig.marca}"):
            f.prim(ed.N_FERRO, "Polilinha", [(ye0, z_baixo), (ye0, z_alto), (ye1, z_alto), (ye1, z_baixo)])
    # a negativa fora, 14 t abaixo do fundo da viga
    off = (zb - 14.0 * t) - min(zz for _y, zz in pts_ng)
    d._barra_fora(ng, [(y, zz + off) for y, zz in pts_ng], None)
    return f.objetos[n0:]


def documento(d, escada, arm, escala) -> dd.DocumentoDesenho:
    f, t, g = d.f, d.t, arm.geo
    vao = ed.VAO * t
    d.planta()
    L, b = arm.vao, arm.largura
    if arm.tipo == "Balanço":                           # a viga lateral, visível ao lado dos degraus
        y0, y1 = g["faixa"]
        f.prim(ed.N_FORMA, "Polilinha", [(0.0, y0), (L, y0), (L, y1), (0.0, y1)], fechada=True)
    # marcas do corte B-B no meio do degrau do meio, fora da planta e das cotas
    sm = g["sm"]
    ys = [-b / 2, b / 2] + list(g["faixa"])
    ya, yb = min(ys), max(ys)
    for y0_, y1_, lado in ((yb + 1.0 * t, yb + 2.6 * t, 1), (ya - 6.4 * t, ya - 8.0 * t, -1)):
        f.prim(ed.N_CORTE, "Linha", [(sm, y0_), (sm, y1_)])
        f.prim(ed.N_CORTE, "Linha", [(sm, y1_ if lado > 0 else y0_), (sm + 0.8 * t, y1_ if lado > 0 else y0_)])
        f.texto(ed.N_CORTE, "B", (sm - 0.9 * t, 0.5 * (y0_ + y1_)), altura_mm=ed.TITULO_MM)
    planta = f.caixa()
    n_aa = len(f.objetos)
    corte_aa(d, arm, d.apoios)
    aa = f.objetos[n_aa:]
    cx = f.caixa(aa)
    sd._mover_croqui(aa, planta[0] - cx[0], planta[1] - 2.5 * vao - cx[3])
    caixa_aa = f.caixa(f.objetos[n_aa:])
    f.texto(ed.N_INDICACAO, "Corte A-A", (caixa_aa[0], caixa_aa[3] + 2.0 * t), altura_mm=ed.TITULO_MM,
            alinhar="esquerda")
    n_bb = len(f.objetos)
    corte_bb(d, arm)
    bb = f.objetos[n_bb:]
    cb = f.caixa(bb)
    sd._mover_croqui(bb, caixa_aa[2] + 2.0 * vao - cb[0], caixa_aa[3] - cb[3])
    caixa_bb = f.caixa(f.objetos[n_bb:])
    f.texto(ed.N_INDICACAO, "Corte B-B", (caixa_bb[0], caixa_bb[3] + 2.0 * t), altura_mm=ed.TITULO_MM,
            alinhar="esquerda")
    # embaixo de tudo: o estribo da viga e a distribuição dos degraus
    P = {p.familia: p for p in arm.pecas}
    y0 = f.caixa()[1] - 4.0 * t
    x0 = caixa_aa[0] + 0.3 * (caixa_aa[2] - caixa_aa[0])
    d.ocupacao_desde(len(f.objetos))
    epd._estribo_fora(d, P["estribo viga"], x0, y0)
    ds = P["degrau distribuição"]
    larg = ds.pontos[1][0]
    xd, yd = x0 + 18.0 * t, y0 - 4.0 * t
    epd._reta_fora(d, ds, [(xd, yd), (xd + larg, yd)], (xd + 0.5 * larg, yd + 0.5 * t), (xd + 0.5 * larg, yd - 1.8 * t))
    lig = P.get("degrau ligação")
    if lig is not None:                                 # D-2722: o U à direita da distribuição, as pernas para baixo
        xl = xd + larg + 14.0 * t
        d._barra_fora(lig, [(xl + x, y0 + z - lig.pontos[1][1]) for x, z in lig.pontos], None,
                      horizontal=True)
    y1 = f.caixa()[3]
    f.texto(ed.N_VISTAS, "PLANTA", (planta[0], y1 + 1.5 * t), altura_mm=ed.TITULO_MM, alinhar="esquerda")
    f.texto(ed.N_VISTAS, f"(ESCALA 1:{escala})", (planta[0], y1 + 4.5 * t), altura_mm=ed.TITULO_MM,
            alinhar="esquerda")
    f.texto(ed.N_TITULO, escada.nome, (planta[0], y1 + 7.0 * t), altura_mm=ed.NOME_MM, alinhar="esquerda")
    doc = dd.DocumentoDesenho(tipo="armadura_escada", nome=escada.nome, escala=escala,
                              niveis=[dd.NivelDesenho(nv, nome) for nv, nome in ed.NIVEIS], objetos=f.objetos)
    doc.aplicacao = {"tipo": "escada", "formato": FORMATO_ESCRITORIO, "escala": escala, "escada_id": escada.id,
                     "pecas": [asdict(p) for p in arm.pecas], "objetos": [o.id for o in doc.objetos]}
    return doc
