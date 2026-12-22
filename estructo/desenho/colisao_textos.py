"""Conferência de textos encostados num documento de detalhe: texto × texto e texto × linha (regra do Eng. Rodrigo de
22/11/2026: textos de chamada afastados das linhas de ferro e de cota em todos os detalhes).

Nasceu no teste das chamadas do pilar em L e U (`tests/test_pilar_l_u_chamadas.py`, P.12d6c/P.12d6d, PRs #1088 e
#1091) e veio para cá em 07/12/2026 para valer também nos detalhes de vigas, blocos e sapatas.

Geometria independente do gerador: cada texto vira o seu retângulo (largura = nº de letras × 0,8 × altura, a letra
média da Romans, ou a largura dada, como a dos traços da Romans em `fonte_romans.largura_do_texto`; âncora como o
desenho grava: canto de baixo à esquerda no texto solto, meio da base no texto do ferro) e cada linha desenhada vira os
seus segmentos. Os ferros são desenhados no formato do documento (`ferro_desenho.formato_dos_ferros`), como o DXF. As
cotas alinhadas desenham o texto sobre a própria linha: ficam de fora, como no DXF modelo DET-PILARES. Sem Qt."""
from __future__ import annotations

import math

from estructo.desenho import ferro_desenho as fd

LETRA = 0.8           # largura média da letra Romans / altura (sapata_desenho.LARGURA_LETRA)


def _retangulo(ponto, texto, altura_m, angulo, centro_base: bool, largura=None):
    w = len(texto) * LETRA * altura_m if largura is None else largura(texto, altura_m)
    h = altura_m
    u0 = -w / 2 if centro_base else 0.0
    c, s = math.cos(angulo), math.sin(angulo)
    return [(ponto[0] + c * u - s * v, ponto[1] + s * u + c * v) for u, v in
            ((u0, 0.0), (u0 + w, 0.0), (u0 + w, h), (u0, h))]


def _encolher(ret, folga):
    """O retângulo com `folga` a menos em cada lado (tolerância de desenho)."""
    cx, cy = sum(p[0] for p in ret) / 4, sum(p[1] for p in ret) / 4
    out = []
    for x, y in ret:
        dx, dy = x - cx, y - cy
        n = math.hypot(dx, dy)
        out.append((x - dx / n * folga * math.sqrt(2), y - dy / n * folga * math.sqrt(2)))
    return out


def textos_e_linhas(doc, largura=None, niveis_fora=(), sobre_vigas_e_pilares=False):
    """[(texto, retângulo)] e [(a, b)] do documento, em metros do desenho. `sobre_vigas_e_pilares`: as linhas das
    vigas e dos pilares (primitivas marcadas `viga_ou_pilar`) ficam fora (Eng. Rodrigo, 08/12/2026: nas plantas de
    armadura os textos podem sobrepor vigas e pilares)."""
    from estructo.desenho.tarja_igualado import N_TARJA_IMPOSSIVEL, N_TARJA_SEM_CABOS
    mm = doc.escala / 1000.0
    formato = fd.formato_dos_ferros(doc) or fd.FORMATO_ESCRITORIO
    textos, linhas = [], []
    for o in doc.objetos:
        if o.nivel in (N_TARJA_IMPOSSIVEL, N_TARJA_SEM_CABOS):
            continue                # a tarja «IMPOSSÍVEL DIMENSIONAR» vai por cima do elemento, de propósito (07/12)
        if o.ferro is not None:
            rep = fd.representacao(o.ferro, doc.escala, formato=formato)
            for t in rep.textos:
                textos.append((t.texto, _retangulo(t.pontos[0], t.texto, t.altura_texto * mm, t.angulo, True,
                                                  largura), None))
            for p in list(rep.eixo) + list(rep.faixa):
                if p.tipo in ("Linha", "Polilinha") and len(p.pontos) >= 2:
                    pts = list(p.pontos) + ([p.pontos[0]] if getattr(p, "fechada", False) else [])
                    linhas += list(zip(pts, pts[1:]))
        elif o.anotacao is not None and o.anotacao.tipo == "Texto" and o.anotacao.texto:
            a = o.anotacao
            chave = (o.nivel, o.conjunto) if o.conjunto else None
            textos.append((a.texto, _retangulo(a.pontos[0], a.texto, a.altura_texto * mm, a.angulo, False, largura),
                           chave))
        elif o.primitiva is not None and o.primitiva.tipo in ("Linha", "Polilinha") and o.nivel not in niveis_fora \
                and not (sobre_vigas_e_pilares and getattr(o.primitiva, "viga_ou_pilar", False)):
            pts = list(o.primitiva.pontos) + ([o.primitiva.pontos[0]] if o.primitiva.fechada else [])
            linhas += list(zip(pts, pts[1:]))
    return _juntar_palavras(textos), linhas


def _juntar_palavras(textos, vao_em_alturas: float = 2.5):
    """As palavras de uma mesma chamada («2», «N3», «ø 10», «C=484», um TEXT cada, como no modelo do escritório) viram
    um texto só: do mesmo conjunto (a posição do ferro) e nível, mesma direção, mesma linha de base e o vão até a
    seguinte de no máximo `vao_em_alturas` alturas (o avanço da chamada deixa uma altura entre as palavras). Sem isso
    uma linha passava pelo vão entre «ø 10» e «C=278» sem acusar choque (V3 do 1º pavimento, 07/12/2026). Textos
    soltos (sem conjunto), como os valores de uma cadeia de cotas, não se juntam: a chamada da cota passa entre eles."""
    grupos: dict = {}
    soltos = []
    for t, r, chave in textos:
        if chave is None:
            soltos.append((t, r))
            continue
        ux, uy = r[1][0] - r[0][0], r[1][1] - r[0][1]
        w = math.hypot(ux, uy)
        h = math.hypot(r[3][0] - r[0][0], r[3][1] - r[0][1])
        if w < 1e-12 or h < 1e-12:
            soltos.append((t, r))
            continue
        ux, uy = ux / w, uy / w
        ang = round(math.degrees(math.atan2(uy, ux)), 3)
        base = r[0][0] * -uy + r[0][1] * ux                 # distância da linha de base à origem
        s0 = r[0][0] * ux + r[0][1] * uy                    # começo ao longo da direção
        grupos.setdefault((chave, ang, round(base, 4), round(h, 6)), []).append((s0, s0 + w, t, r, ux, uy, h))
    saida = list(soltos)
    for _chave, itens in grupos.items():
        itens.sort(key=lambda i: i[0])
        atual = [itens[0]]
        for it in itens[1:]:
            if it[0] - max(x[1] for x in atual) <= vao_em_alturas * it[6]:
                atual.append(it)
            else:
                saida.append(_unir(atual))
                atual = [it]
        saida.append(_unir(atual))
    return saida


def _unir(itens):
    if len(itens) == 1:
        return itens[0][2], itens[0][3]
    s0, s1 = min(i[0] for i in itens), max(i[1] for i in itens)
    _s, _e, _t, r, ux, uy, h = itens[0]
    nx, ny = -uy, ux
    base = r[0][0] * nx + r[0][1] * ny
    p0 = (ux * s0 + nx * base, uy * s0 + ny * base)
    p1 = (ux * s1 + nx * base, uy * s1 + ny * base)
    ret = [p0, p1, (p1[0] + nx * h, p1[1] + ny * h), (p0[0] + nx * h, p0[1] + ny * h)]
    return " ".join(i[2] for i in itens), ret


def _cruza(a, b, c, d) -> bool:
    def o(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return o(a, b, c) * o(a, b, d) < 0 and o(c, d, a) * o(c, d, b) < 0


def _dentro(p, ret) -> bool:
    sinais = [(b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) for a, b in zip(ret, ret[1:] + ret[:1])]
    return all(s > 0 for s in sinais) or all(s < 0 for s in sinais)


def ret_x_segmento(ret, a, b) -> bool:
    return _dentro(a, ret) or _dentro(b, ret) or any(_cruza(p, q, a, b) for p, q in zip(ret, ret[1:] + ret[:1]))


def ret_x_ret(r1, r2) -> bool:
    return any(ret_x_segmento(r1, p, q) for p, q in zip(r2, r2[1:] + r2[:1])) or _dentro(r2[0], r1) or \
        _dentro(r1[0], r2)


def colisoes(doc, folga_mm: float = 0.2, largura=None, niveis_fora=(), sobre_vigas_e_pilares=False) -> list[str]:
    """Pares texto × texto e texto × linha que se tocam (com `folga_mm` de papel de tolerância). `largura(texto,
    altura)` troca a letra média de 0,8 da altura por outra medida da largura (a dos traços da Romans, por exemplo).
    `niveis_fora`: níveis cujas linhas não contam (no pilar, o das vistas, `pilar_desenho.N_VISTAS`)."""
    textos, linhas = textos_e_linhas(doc, largura, niveis_fora, sobre_vigas_e_pilares)
    folga = folga_mm * doc.escala / 1000.0
    rets = [(t, _encolher(r, folga)) for t, r in textos]
    achados = []
    for i, (t1, r1) in enumerate(rets):
        for t2, r2 in rets[i + 1:]:
            if ret_x_ret(r1, r2):
                achados.append(f"«{t1}» × «{t2}»")
        for a, b in linhas:
            if ret_x_segmento(r1, a, b):
                achados.append(f"«{t1}» × linha {a}–{b}")
    return achados
