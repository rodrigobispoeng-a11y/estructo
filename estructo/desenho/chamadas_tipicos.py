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
import re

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
        ponta, partes, vertices, terminacao = caminho
        textos_b = [brutos[i][1].texto.strip() for i in blocos[b][0]]
        if _titulo_ou_cota(textos_b, terminacao):
            continue                                    # DT.2c: nome de viga/pilar sobre a linha ou cota, não chamada
        if math.dist(ponta, ordem[0]) < CAMINHO_MIN * h:
            continue
        indices, h, xe, xd, yb, yc = blocos[b]
        textos = [brutos[i][1] for i in indices]
        ligacao, ym, recuo = _ligacao_original(textos, vertices, ponta, h, xe, xd, (yb + yc) / 2, mm_papel,
                                               PATAMAR_MM, FOLGA_MM)
        pontos = _pontos_da_chamada(vertices, ponta, h, xe, xd, ym, recuo)
        chamada = DesenhoPlanta(tipo="Chamada", pontos=pontos, ligacao=ligacao, terminacao=terminacao,
                                alinhamento=_alinhamento(textos, h, mm_papel),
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


def _alinhamento(textos, h, mm_papel) -> str:
    """Alinhamento das linhas do bloco no original (DT.2c): esquerda, direita, centro ou "" (uma linha só)."""
    if len(textos) < 2:
        return ""
    esq = [float(t.pontos[0][0]) for t in textos]
    dir_ = [x + _largura(t.texto, t.altura_texto / mm_papel) for x, t in zip(esq, textos)]
    if max(esq) - min(esq) <= 0.1 * h:
        return "esquerda"
    if max(dir_) - min(dir_) <= 0.3 * h:
        return "direita"
    meios = [(a + b) / 2 for a, b in zip(esq, dir_)]
    return "centro" if max(meios) - min(meios) <= 0.8 * h else "esquerda"


def _ligacao_original(textos, vertices, ponta, h, xe, xd, ym, mm_papel, patamar_mm, folga_mm):
    """(ligação, y da quebra, recuo da quebra até o texto) que deixam o texto onde estava no original (DT.2c). O trecho
    horizontal do original: no meio da linha k → «linha:k»; passando sob o texto (texto apoiado na linha, entre duas
    linhas ou embaixo de todas) → «sob:k», com o texto a 1 mm acima do patamar; ao lado na altura da base da linha k →
    «linha:k» (o texto não encosta na linha); fora disso, o meio do bloco."""
    y = float(vertices[0][1])
    dobra = vertices[1] if len(vertices) > 1 else ponta
    cobre = min(max(vertices[0][0], dobra[0]), xd) - max(min(vertices[0][0], dobra[0]), xe)
    sob = cobre >= 0.5 * (xd - xe)                          # o trecho passa sob metade do texto, ou mais
    bases = [float(t.pontos[0][1]) for t in textos]
    n = len(bases)
    lado_ = (patamar_mm + folga_mm) / mm_papel
    if sob:
        acima = [i for i, base in enumerate(bases) if base >= y - 0.05 * h]   # as linhas acima do trecho
        if acima:
            k = max(acima) + 1
            return f"sob:{k}", bases[k - 1] - folga_mm / mm_papel, folga_mm / mm_papel
    for i, base in enumerate(bases):
        if base - 1.2 * h <= y <= base + 1.05 * h:
            if n == 1:
                return "", base + h / 2, lado_
            return f"linha:{i + 1}", base + h / 2, lado_
    return "", ym, lado_


def _pontos_da_chamada(vertices, ponta, h, xe, xd, ym, recuo):
    """[ponta, *dobras, quebra] da chamada nativa com a forma do original (DT.2c, pedido do Eng. Rodrigo de 07/12/2026:
    patamar a 90° como nos detalhes originais e, onde o original era inclinado, inclinado igual): as dobras são os
    vértices da linha original; a última anda pelo seu trecho até a altura do meio do texto, para o patamar seguir
    horizontal, e a quebra fica no trecho horizontal, do lado do texto. Dobra a menos de `recuo` do texto (linha sob o
    texto) vira a própria quebra: o texto anda até 3 mm, a ponta e o ângulo dos trechos não mudam."""
    from estructo.modelo.elementos import CHAMADA_MAX_PONTOS
    vs = [tuple(map(float, v)) for v in vertices[:-1]] + [tuple(map(float, ponta))]
    vs = vs[::-1]                                          # da ponta para a cauda
    limpos = [vs[0]]
    for v in vs[1:]:
        if math.dist(v, limpos[-1]) > 1e-3 * h:
            limpos.append(v)
    vs = limpos
    k = 1                                                  # tira os vértices alinhados (mesma reta)
    while k < len(vs) - 1:
        (ax, ay), (bx, by), (cx, cy) = vs[k - 1], vs[k], vs[k + 1]
        if abs((bx - ax) * (cy - ay) - (by - ay) * (cx - ax)) <= 0.02 * h * math.dist((ax, ay), (cx, cy)):
            del vs[k]
        else:
            k += 1
    dobras = vs[1:-1][:CHAMADA_MAX_PONTOS - 2]
    ref = dobras[-1] if dobras else vs[0]                  # de onde sai o trecho horizontal até o texto
    if dobras:
        anterior = dobras[-2] if len(dobras) > 1 else vs[0]
        dy = ref[1] - anterior[1]
        if abs(dy) > 1e-9:                                 # desliza a dobra no seu trecho até a altura do texto
            t = (ym - anterior[1]) / dy
            ref = (anterior[0] + t * (ref[0] - anterior[0]), ym)
        else:
            ref = (ref[0], ym)
        dobras[-1] = ref
    lado = 1.0 if ref[0] <= (xe + xd) / 2 else -1.0        # texto do lado oposto à linha
    qx = xe - recuo if lado > 0 else xd + recuo
    if dobras and (qx - ref[0]) * lado <= 1e-3 * h:
        anterior = dobras[-2] if len(dobras) > 1 else vs[0]
        if (ref[0] - anterior[0]) * lado > 1e-3 * h:
            return [vs[0], *dobras]                        # a dobra vira a quebra
        return [vs[0], *dobras, (ref[0] + lado * 1e-3 * h, ym)]   # trecho em pé: o lado do texto fica gravado
    if not dobras and (qx - ref[0]) * lado < 0:
        qx = ref[0] + lado * 1e-3 * h                       # ponta sob o texto: o patamar fica do lado do texto
    return [vs[0], *dobras, (qx, ym)]


def _seguir(brutos, abertas, apagar, k0, pts, h, tol):
    """Da cauda (pts[0]) até a seta: (ponta da seta, índices das partes, vértices da cauda à ponta, terminação) ou None."""
    partes = [k0]
    caminho = list(pts)
    for _salto in range(SALTOS_MAX):
        i = _seta_na_polilinha(caminho, h)
        if i is not None:
            return caminho[i], partes, caminho[:i + 1], "Seta aberta"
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
                if not _seta_simetrica(vs, ponta, anterior, fim, h):
                    continue                            # canto cheio de parede ou pilar, não seta (DT.2c)
                cheia = tipo == "anot" or getattr(obj, "solido", False)
                return ponta, partes + [k], caminho + [ponta], "Seta cheia" if cheia else "Seta vazada"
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
            return fim, partes + par, caminho, "Seta aberta"
        continuas = seguintes + abas
        if not continuas and len(caminho) >= 3 and all(_de_anotacao(brutos[k]) for k in partes):
            return fim, partes, caminho, "Sem ponta"  # chamada sem seta (pisos): linhas de texto, com dobra, ponta solta
        if len(continuas) != 1:
            return None
        k, q = continuas[0]
        partes.append(k)
        caminho += q[1:]
    return None


_NOME_ELEMENTO = re.compile(r"^[VPLB]\d+[A-Z]?$")
_COTA = re.compile(r"^[\d.,/xX+\-= ]+$")


def _titulo_ou_cota(textos, terminacao) -> bool:
    """DT.2c (prancha FUN-SAPATA2): o nome da viga sobre a linha dela («V506») e o valor da cota sobre a linha de cota
    («48.5») não são chamadas; a chamada sem ponta precisa de palavra (as dos pisos)."""
    if len(textos) == 1 and _NOME_ELEMENTO.match(textos[0]):
        return True
    return terminacao == "Sem ponta" and all(_COTA.match(t) for t in textos)


def _seta_simetrica(vs, ponta, anterior, fim, h) -> bool:
    """A seta cheia é um triângulo isósceles com a ponta na direção do caminho (DT.2c: na prancha FUN-SAPATA2 os cantos
    cheios das paredes, triângulos retângulos no fim de linhas de viga, viravam setas de chamadas falsas)."""
    base = [v for v in vs if v is not ponta and math.dist(v, ponta) > 1e-9]
    if len(base) < 2:
        return False
    b1, b2 = base[0], max(base[1:], key=lambda v: math.dist(v, base[0]))
    l1, l2 = math.dist(ponta, b1), math.dist(ponta, b2)
    if abs(l1 - l2) > 0.2 * max(l1, l2):
        return False
    meio = ((b1[0] + b2[0]) / 2, (b1[1] + b2[1]) / 2)
    ax, ay = ponta[0] - meio[0], ponta[1] - meio[1]
    cx, cy = ponta[0] - anterior[0], ponta[1] - anterior[1]
    na, nc = math.hypot(ax, ay), math.hypot(cx, cy)
    return na > 0 and nc > 0 and (ax * cx + ay * cy) / (na * nc) >= math.cos(math.radians(15))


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
