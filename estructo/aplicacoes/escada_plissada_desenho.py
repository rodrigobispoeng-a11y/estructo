"""D-542: documento de desenho da escada PLISSADA como o `pl:desenha-item` da rotina de escadas do Eng. Rodrigo
(plissada.lsp 1.9), um lance, com alt = t (texto de 2 mm de papel). Sem Qt.

- corte: o concreto da rotina (lance, vigas e lajes de piso num contorno só); estribos e barras das pontas; o nome do
  estribo dentro dele (em pé nos espelhos, deitado nos pisos, altura mín(t; 0,75·(h − 2c))); em cada dobra, 3 círculos
  (raio mín(0,2 t; 0,22·(h − 2c))) nos cantos do quadrado comum aos estribos, sem o canto interno, com a linha de
  chamada de 4 t na normal ao lance e «3 Nk øf»; os pontos e as faixas dos patamares;
- pontas desenhadas fora, deslocadas 14 t (a de cima para cima e para a esquerda, a de baixo para baixo e para a
  direita), com a medida de cada trecho e a chamada embaixo do trecho mais longo (`escada_desenho._barra_fora`);
- um estribo de espelho por altura e o dos pisos, a 30 % do lance e abaixo de tudo (22 t abaixo do piso, 5 t abaixo
  do desenho), a cada 24 t, com o gancho de fechamento no canto de cima à direita, a largura em cima, a altura à
  direita e a chamada 2 t abaixo; as transversais retas 16 t e 21 t abaixo, chamada em cima e comprimento embaixo;
- a planta do lance em cima (como a lisa, sem faixas: a rotina não tem planta) e os títulos do Estructo.
"""
from __future__ import annotations

import math
from functools import wraps
from dataclasses import asdict

from estructo.aplicacoes import escada_desenho as ed
from estructo.aplicacoes import sapata_desenho as sd
from estructo.desenho import documento as dd
from estructo.desenho.ferro_desenho import FORMATO_ESCRITORIO, Ferro


def _polar(p, ang, d):
    return (p[0] + d * math.cos(ang), p[1] + d * math.sin(ang))


def _texto(d, nivel, texto, base, ang=0.0, alt=None, just=1):
    """esc:tx: `base` na linha de base; just 0 = esquerda, 1 = centro."""
    f, t = d.f, d.t
    a = t if alt is None else alt
    cima = (-math.sin(ang), math.cos(ang))
    c = (base[0] + cima[0] * a / 2, base[1] + cima[1] * a / 2)
    f.texto(nivel, texto, c, angulo=ang, altura_mm=a / f.mm, alinhar="centro" if just == 1 else "esquerda")


def corte(d, arm) -> None:
    f, t, g = d.f, d.t, arm.geo
    n0 = len(f.objetos)
    d.ocupacao_desde(n0)
    P = {p.marca: p for p in arm.pecas}
    por_fam = lambda fam: [p for p in arm.pecas if p.familia == fam]
    dd_ = g["dd"]
    f.prim(ed.N_FORMA, "Polilinha", [tuple(q) for q in g["conc"]], fechada=True)
    # o ferro como conjunto (pedido de 23/11/2026): cada barra no corte com o nome dela
    a = min(t, 0.75 * dd_)
    for r, mk in zip(g["er"], g["er_marca"]):
        with f.no_conjunto(f"N{mk}"):
            f.prim(ed.N_FERRO, "Polilinha", [tuple(q) for q in r], fechada=True)
    for r in g["et"]:
        with f.no_conjunto(f"N{g['et_marca']}"):
            f.prim(ed.N_FERRO, "Polilinha", [tuple(q) for q in r], fechada=True)
    for r, p_ in zip(g["pI"] + g["pS"], por_fam("ponta inferior") + por_fam("ponta superior")):
        with f.no_conjunto(f"N{p_.marca}"):
            f.prim(ed.N_FERRO, "Polilinha", [tuple(q) for q in r])
    # nomes dos estribos dentro
    for r, mk in zip(g["er"], g["er_marca"]):
        with f.no_conjunto(f"N{mk}"):
            _texto(d, ed.N_COTA, f"N{mk}", (r[0][0] + 0.5 * (dd_ + a), 0.5 * (r[0][1] + r[2][1])), math.pi / 2, a)
    for r in g["et"]:
        with f.no_conjunto(f"N{g['et_marca']}"):
            _texto(d, ed.N_COTA, f"N{g['et_marca']}",
                   (0.5 * (r[0][0] + r[2][0] + dd_), 0.5 * (r[0][1] + r[2][1]) - 0.5 * a), 0.0, a)
    # transversais: 3 por dobra
    tr = por_fam("transversal")[0]
    raio = min(0.2 * t, 0.22 * dd_)
    # pontos e faixas dos patamares (antes das chamadas das dobras, que desviam delas)
    tp = por_fam("transversal patamar")
    with f.no_conjunto(f"N{tp[0].marca}" if tp else None):
        for (x, y), lado in g["dots"]:
            f.prim(ed.N_CIRCULO, "Círculo", [(x, y + lado * raio)], raio=raio)
        if tp:
            rot = f"N{tp[0].marca} ø {tp[0].bitola:g} C/{tp[0].espacamento * 100:g}"
            for fx in (g["fxI"], g["fxS"]):
                if fx is not None:
                    d._faixa_patamar(tuple(fx[0]), tuple(fx[1]), (0.0, -1.0 if fx[2] < 0 else 1.0), rot)
    ang = math.atan2(g["ee"], g["pp"])
    _transversais(d, g, tr, raio, ang)

    # pontas desenhadas fora
    off = 14.0 * t
    for fam in ("ponta inferior", "ponta superior"):
        for k, p in enumerate(por_fam(fam)):
            dx, dy = (-off, off) if k == 0 else (off, -off)
            d._barra_fora(p, [(x + dx, z + dy) for x, z in p.pontos], None)
    # estribos e transversais abaixo do lance
    cx = f.caixa(f.objetos[n0:])
    x0 = g["X1"] + 0.3 * (g["Xn"] - g["X1"])
    y0 = min(0.0 - 22.0 * t, cx[1] - 5.0 * t)
    ers = por_fam("estribo espelho")
    for k, p in enumerate(ers):
        _estribo_fora(d, p, x0 + k * 24.0 * t, y0)
    for p in por_fam("estribo piso"):
        k = len(ers)
        _estribo_fora(d, p, x0 + max(1, k) * 24.0 * t - 10.0 * t * (0 if k > 1 else 1), y0)
    for p, yy in ((tr, 16.0), (tp[0] if tp else None, 21.0)):
        if p is None:
            continue
        larg = p.pontos[1][0]
        y = y0 - yy * t
        _reta_fora(d, p, [(x0, y), (x0 + larg, y)], (x0 + 0.5 * larg, y + 0.5 * t), (x0 + 0.5 * larg, y - 1.8 * t))


def _transversais(d, g, tr, raio, ang) -> None:
    """As transversais nas dobras (3 por dobra) com a linha de chamada, no conjunto da posição (23/11/2026)."""
    f, t = d.f, d.t
    with f.no_conjunto(f"N{tr.marca}"):
        for (x1, y1), (x2, y2), ex, lado in g["sq"]:
            cantos = [(x1 + raio, y1 + raio), (x1 + raio, y2 - raio), (x2 - raio, y2 - raio), (x2 - raio, y1 + raio)]
            for k, q in enumerate(cantos):
                if k != ex:
                    f.prim(ed.N_CIRCULO, "Círculo", [q], raio=raio)
            c0 = (0.5 * (x1 + x2), 0.5 * (y1 + y2))
            # a linha de chamada de 4 t da rotina; se o texto cair sobre alguma linha (a faixa do patamar, outra
            # chamada), a linha cresce de 1 t em 1 t até ele ficar livre (23/11, texto nunca sobre a geometria)
            rot3, an = f"3 N{tr.marca} ø{tr.bitola:g}", ang + lado * 0.5 * math.pi
            oc = d._ocupacao()
            cand = []
            for comp in (4.0, 5.0, 6.0, 7.0, 8.0, 9.0):
                off = _polar(c0, an, comp * t)
                cand.append((_polar(off, an, (0.4 if lado > 0 else 1.4) * t), 0.0))
            base, _a = oc.escolher(rot3, cand)
            comp = 4.0 + [c_[0] for c_ in cand].index(base)
            off = _polar(c0, an, comp * t)
            f.prim(ed.N_COTA, "Linha", [c0, off])
            oc.segs.append((c0, off))
            oc.reservar(rot3, base, 0.0)
            _texto(d, ed.N_COTA, rot3, base)


def _da_posicao(fn):
    """O que a função desenha é do conjunto da posição (2º argumento, «N<marca>», pedido de 23/11/2026)."""
    @wraps(fn)
    def g(d, p, *a, **k):
        with d.f.no_conjunto(f"N{p.marca}"):
            return fn(d, p, *a, **k)
    return g


@_da_posicao
def _estribo_fora(d, p, x_esq, y_topo) -> None:
    """O croqui do estribo igual ao estribo padrão de vigas (pedido do Eng. Rodrigo, 23/11/2026: «ajuste o formato do
    estribo (estribo igual ao de viga)»; o mesmo do dente do muro, `muro_desenho._ficha_estribo_viga`): o retângulo
    com o gancho em cima à esquerda, a altura girada à esquerda, a largura sobre o lado inclinado, medidas externas
    (eixo + ø) e a chamada embaixo em duas linhas, com a quebra depois do espaçamento. Canto de cima à esquerda do
    retângulo em (x_esq, y_topo)."""
    f, t, mm = d.f, d.t, d.f.mm
    r = p.pontos
    W, H = r[2][0] - r[0][0], r[2][1] - r[0][1]
    ox, oy = x_esq, y_topo - H
    wg = min(W, 4.0 * mm)
    g = min(0.35 * wg, 1.4 * mm)
    loc = [(g, H), (0.0, H), (0.0, 0.0), (W, 0.0), (W, H), (0.065 * wg, H + 0.35 * wg), (-0.06 * wg, H + 0.2 * mm)]
    q = [(ox + x, oy + y) for x, y in loc]
    f.objetos.append(dd.ObjetoDesenho(nivel=ed.N_FERRO, ferro=Ferro(
        pontos=q, bitola=p.bitola, aco="50A" if p.bitola >= 6.3 else "60A", marca=p.marca,
        quantidade=p.quantidade, grupos=p.grupos, comprimento_cm=p.comprimento_cm, uso="estribo",
        espacamento_chamada=p.espacamento or None, chamada=[ox + W / 2, oy - 1.0 * t],
        chamada_quebra_no_comprimento=True, esquematico=True, arcos=[])))
    fi = p.bitola / 1000.0
    ww, hh = str(int(math.floor((W + fi) * 100 + 0.5))), str(int(math.floor((H + fi) * 100 + 0.5)))
    f.texto(ed.N_COTA, hh, (ox - 1.0 * mm - 0.5 * t, oy + H / 2), angulo=math.pi / 2)
    xa, ya, xb, yb = W, H, 0.065 * wg, H + 0.35 * wg
    ang = math.atan2(ya - yb, xa - xb)
    nx, ny = -math.sin(ang), math.cos(ang)
    f.texto(ed.N_COTA, ww, (ox + (xa + xb) / 2 + (0.6 * mm + 0.5 * t) * nx,
                            oy + (ya + yb) / 2 + (0.6 * mm + 0.5 * t) * ny), angulo=ang)


@_da_posicao
def _reta_fora(d, p, pts, base_rot, base_comp) -> None:
    f = d.f
    f.objetos.append(dd.ObjetoDesenho(nivel=ed.N_FERRO, ferro=Ferro(
        pontos=pts, bitola=p.bitola, aco="50A" if p.bitola >= 6.3 else "60A", marca=p.marca, quantidade=p.quantidade,
        tipo="reto", comprimento_cm=p.comprimento_cm, espacamento_chamada=p.espacamento or None,
        chamada=[base_rot[0], base_rot[1] + ed.TEXTO_MM * f.mm], chamada_uma_linha=True)))
    _texto(d, ed.N_COTA, str(p.comprimento_cm), base_comp)


def _ceil_cm(v_m: float) -> int:
    from estructo.aplicacoes import escada_lisa as el
    return el._ceil_rotina(v_m * 100.0 - 0.05)


def documento(d, escada, arm, escala) -> dd.DocumentoDesenho:
    f, t = d.f, d.t
    vao = ed.VAO * t
    d.planta()
    planta = f.caixa()
    n_aa = len(f.objetos)
    corte(d, arm)
    aa = f.objetos[n_aa:]
    cx = f.caixa(aa)
    sd._mover_croqui(aa, planta[0] - cx[0], planta[1] - 2.5 * vao - cx[3])
    caixa_aa = f.caixa(f.objetos[n_aa:])
    f.texto(ed.N_INDICACAO, "Corte A-A", (caixa_aa[0], caixa_aa[3] + 2.0 * t), altura_mm=ed.TITULO_MM,
            alinhar="esquerda")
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
