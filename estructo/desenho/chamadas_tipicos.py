"""Linhas de chamada dos detalhes típicos do escritório como chamadas nativas do Estructo (DT.2b). Sem Qt.

Pedido do Eng. Rodrigo (07/12/2026 14h49 Cuiabá, thread «Ajustar tracejados e categorias dos detalhes típicos»):
«verifique posições de textos em linhas de chamada» e «substitua por linhas de chamada nativas do estructo». Nos DXFs
da biblioteca do escritório a chamada é desenho solto: uma polilinha (ou linhas encadeadas) que sai do lado do texto,
dobra e termina numa seta (aberta, desenhada na própria polilinha ou em duas linhas curtas, ou cheia, um SOLID), e o
texto em uma ou mais linhas (um TEXT por linha). Com os textos na altura da fôrma (DT.1) eles cresciam a partir da
esquerda e encostavam na linha. Aqui cada conjunto «texto + linha + seta» vira um `DesenhoPlanta` «Chamada» (ponta na
seta, texto depois do patamar, linhas do texto juntas), editável e com os grips como as chamadas desenhadas no Estructo.

Reconhecimento (em unidades do desenho, `h` = altura do texto): bloco de texto = linhas horizontais alinhadas à
esquerda com entrelinha de até 2,4 h; a linha de chamada começa numa ponta solta de linha/polilinha aberta junto do
bloco (até 3 h do lado do texto, ou sob ele); segue pelas linhas encadeadas ponta a ponta, sem bifurcação, até achar a
seta. Sem seta, só a linha com dobra numa camada de texto, indicação ou cota e com a ponta solta (as chamadas dos pisos); as
outras sem seta ficam como desenho. Hipótese D-1316.
"""
from __future__ import annotations

import math

from estructo.modelo.elementos import DesenhoPlanta

ENTRELINHA_MAX = 2.4        # alturas de texto entre linhas de base do mesmo bloco
ALCANCE_LADO = 5.0          # alturas: ponta solta da linha até a borda do bloco
ALCANCE_BAIXO = 1.2         # alturas: abaixo da linha de base da última linha (texto sobre a linha)
SETA_MAX = 1.6              # alturas: tamanho máximo da seta (a do TQS tem 0,75 h)
PRIMEIRO_MIN = 1.5          # alturas: o 1º trecho, horizontal, que sai do texto
CAMINHO_MIN = 3.0           # alturas: comprimento mínimo da cauda até a ponta
SALTOS_MAX = 8              # linhas encadeadas no caminho da chamada


def _largura(texto: str, h: float) -> float:
    from estructo.desenho.fonte_romans import largura_do_texto
    return largura_do_texto(texto, h)


def _blocos_de_texto(brutos, mm_papel):
    """[(índices dos textos de cima para baixo, h, x_esq, x_dir, y_baixo, y_cima)] dos textos horizontais."""
    textos = []
    for k, (tipo, obj, _o) in enumerate(brutos):
        if tipo == "anot" and obj.tipo == "Texto" and obj.texto.strip():
            ang = obj.angulo % (2 * math.pi)
            if min(ang, 2 * math.pi - ang) < 1e-3:
                h = obj.altura_texto / mm_papel
                (x, y) = obj.pontos[0]
                textos.append((k, h, x, y, x + _largura(obj.texto, h)))
    textos.sort(key=lambda t: (-t[3], t[2]))
    usados, blocos = set(), []
    for i, (k, h, x, y, xd) in enumerate(textos):
        if k in usados:
            continue
        bloco, ultimo = [(k, h, x, y, xd)], (k, h, x, y, xd)
        usados.add(k)
        for k2, h2, x2, y2, xd2 in textos[i + 1:]:
            centro, centro2 = (ultimo[2] + ultimo[4]) / 2, (x2 + xd2) / 2
            if k2 in usados or abs(h2 - h) > 0.1 * h or (abs(x2 - x) > 0.8 * h and abs(centro2 - centro) > 0.8 * h):
                continue                                # alinhada à esquerda ou centrada na de cima
            dy = ultimo[3] - y2
            if 0.8 * h <= dy <= ENTRELINHA_MAX * h:
                bloco.append((k2, h2, x2, y2, xd2))
                usados.add(k2)
                ultimo = (k2, h2, x2, y2, xd2)
            elif dy > ENTRELINHA_MAX * h:
                break
        blocos.append(([b[0] for b in bloco], h, min(b[2] for b in bloco), max(b[4] for b in bloco),
                       min(b[3] for b in bloco), max(b[3] for b in bloco) + h))
    return blocos


def _pontos(obj):
    return [tuple(map(float, p)) for p in obj.pontos]


def _abertas(brutos):
    """Índices das linhas e polilinhas abertas."""
    return [k for k, (tipo, obj, _o) in enumerate(brutos)
            if tipo == "prim" and (obj.tipo == "Linha" or (obj.tipo == "Polilinha" and not obj.fechada))
            and len(obj.pontos) >= 2]


def _seta_na_polilinha(pts, h):
    """Seta aberta desenhada na própria polilinha (ponta, aba, ponta, aba): (índice da ponta) ou None."""
    for i in range(1, len(pts)):
        for j in range(i + 1, len(pts)):
            if math.dist(pts[i], pts[j]) <= 1e-6 * max(1.0, h) and all(
                    math.dist(pts[i], q) <= SETA_MAX * h for q in pts[i + 1:]):
                return i
    return None


def converter(brutos, mm_papel: float) -> int:
    """Troca no lugar as linhas de chamada com texto por chamadas nativas; devolve quantas. Cada bloco de texto e cada
    linha entram numa chamada só: os pares mais próximos (cauda junto da borda do texto) primeiro."""
    from estructo.desenho.dxf_documento import FOLGA_MM, PATAMAR_MM
    blocos = _blocos_de_texto(brutos, mm_papel)
    abertas = _abertas(brutos)
    candidatos = []
    for b, (indices, h, xe, xd, yb, yc) in enumerate(blocos):
        tol = 0.05 * h
        for k in abertas:
            pts = _pontos(brutos[k][1])
            for ordem in (pts, pts[::-1]):
                p, q = ordem[0], ordem[1]
                if not (yb - ALCANCE_BAIXO * h <= p[1] <= yc + 0.5 * h):
                    continue
                if not (xe - ALCANCE_LADO * h <= p[0] <= xd + ALCANCE_LADO * h):
                    continue
                dx, dy = q[0] - p[0], q[1] - p[1]
                if abs(dx) < PRIMEIRO_MIN * h or abs(dy) > 0.05 * abs(dx):
                    continue                            # a chamada do escritório sai do texto na horizontal
                dist = min(abs(p[0] - xe), abs(p[0] - xd)) + max(0.0, yb - p[1], p[1] - yc)
                candidatos.append((dist, b, k, ordem, h, tol))
    candidatos.sort(key=lambda c: c[0])
    apagar: set[int] = set()
    usados_b: set[int] = set()
    novas = []
    for _dist, b, k, ordem, h, tol in candidatos:
        if b in usados_b or k in apagar:
            continue
        caminho = _seguir(brutos, abertas, apagar, k, ordem, h, tol)
        if caminho is None:
            continue
        ponta, partes = caminho
        if math.dist(ponta, ordem[0]) < CAMINHO_MIN * h:
            continue
        indices, h, xe, xd, yb, yc = blocos[b]
        lado = 1.0 if ponta[0] <= (xe + xd) / 2 else -1.0   # texto do lado oposto à ponta
        recuo = (PATAMAR_MM + FOLGA_MM) / mm_papel
        qx = xe - recuo if lado > 0 else xd + recuo
        if (qx - ponta[0]) * lado < 0:
            qx = ponta[0] + lado * 1e-3 * h               # ponta sob o texto: o patamar fica do lado do texto
        textos = [brutos[i][1] for i in indices]
        chamada = DesenhoPlanta(tipo="Chamada", pontos=[ponta, (qx, (yb + yc) / 2)],
                                texto="\n".join(t.texto.strip() for t in textos),
                                altura_texto=textos[0].altura_texto, estilo="tag")
        apagar.update(partes)
        apagar.update(indices)
        usados_b.add(b)
        novas.append(("anot", chamada, brutos[indices[0]][2]))
    if not novas:
        return 0
    brutos[:] = [x for i, x in enumerate(brutos) if i not in apagar]
    for x in novas:
        list.append(brutos, x)                       # já com a origem (camada do texto)
    return len(novas)


def _seguir(brutos, abertas, apagar, k0, pts, h, tol):
    """Da cauda (pts[0]) até a seta: (ponta da seta, índices das partes) ou None."""
    partes = [k0]
    caminho = list(pts)
    for _salto in range(SALTOS_MAX):
        i = _seta_na_polilinha(caminho, h)
        if i is not None:
            return caminho[i], partes
        fim = caminho[-1]
        # seta cheia (SOLID) ou triângulo fechado com um canto no fim
        for k, (tipo, obj, _o) in enumerate(brutos):
            if k in apagar or k in partes:
                continue
            fechado = (tipo == "anot" and obj.tipo == "Hachura") or (
                tipo == "prim" and obj.tipo == "Polilinha" and obj.fechada)
            if not fechado or len(obj.pontos) > 4:
                continue
            vs = _pontos(obj)
            if max(math.dist(a, b) for a in vs for b in vs) > SETA_MAX * h:
                continue
            if min(math.dist(v, fim) for v in vs) <= tol + 0.1 * h:
                anterior = caminho[-2]
                ponta = max(vs, key=lambda v: math.dist(v, anterior))
                return ponta, partes + [k]
        # seta aberta em duas linhas curtas saindo do fim
        abas = []
        seguintes = []
        for k in abertas:
            if k in apagar or k in partes:
                continue
            q = _pontos(brutos[k][1])
            for a, b in ((q[0], q[-1]), (q[-1], q[0])):
                if math.dist(a, fim) <= tol:
                    comp = sum(math.dist(u, v) for u, v in zip(q, q[1:]))
                    (abas if comp <= SETA_MAX * h and len(q) == 2 else seguintes).append(
                        (k, q if a is q[0] else q[::-1]))
                    break
        par = _abas_em_v(abas, caminho[-2], fim)
        if par is not None and not seguintes:
            return fim, partes + par
        continuas = seguintes + abas
        if not continuas and len(caminho) >= 3 and all(_de_anotacao(brutos[k]) for k in partes):
            return fim, partes                      # chamada sem seta (pisos): linhas de texto, com dobra, ponta solta
        if len(continuas) != 1:
            return None
        k, q = continuas[0]
        partes.append(k)
        caminho += q[1:]
    return None


def _abas_em_v(abas, anterior, ponta):
    """As duas abas da seta aberta: linhas curtas da ponta para trás, uma de cada lado do caminho, a 5°–40° dele (a
    marca de interrupção «//» e os ferros que cruzam o fim da linha não passam). Índices ou None."""
    vx, vy = anterior[0] - ponta[0], anterior[1] - ponta[1]
    n = math.hypot(vx, vy)
    if n <= 0:
        return None
    lados = {}
    for k, q in abas:
        ax, ay = q[-1][0] - ponta[0], q[-1][1] - ponta[1]
        m = math.hypot(ax, ay)
        if m <= 0:
            continue
        cos = (ax * vx + ay * vy) / (m * n)
        ang = math.degrees(math.acos(max(-1.0, min(1.0, cos))))
        if 5.0 <= ang <= 40.0:
            lados.setdefault(1 if ax * vy - ay * vx > 0 else -1, k)
    return [lados[1], lados[-1]] if len(lados) == 2 else None


NIVEIS_DE_ANOTACAO = frozenset({105, 170, 171, 172, 173, 174, 221})


def _de_anotacao(bruto) -> bool:
    """A linha está numa camada de texto, indicação ou cota (não é contorno, ferro nem hachura)."""
    from estructo.desenho import padrao_tipicos as pt
    camada, cor, tipo_linha = bruto[2][:3]
    return pt.nivel_da_camada(camada, cor=cor, tipo_linha=tipo_linha) in NIVEIS_DE_ANOTACAO
