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

from estructo.geometria import nucleo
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


NIVEIS_FERRO = frozenset({220, 224, 239})   # DT.2d: barra (com o gancho) não é linha de chamada


def _e_ferro(origem) -> bool:
    from estructo.desenho import padrao_tipicos as pt
    camada, cor, tipo_linha = origem[0], origem[1], origem[2]
    return pt.nivel_da_camada(camada, texto=False, cor=cor, tipo_linha=tipo_linha, hachura=False) in NIVEIS_FERRO


def _abertas(brutos):
    """Índices das linhas e polilinhas abertas (as dos ferros ficam de fora: DT.2d, a barra N4 com gancho do
    DET-ANCORAGEM-QUIMICA virava chamada)."""
    return [k for k, (tipo, obj, o) in enumerate(brutos)
            if tipo == "prim" and (obj.tipo == "Linha" or (obj.tipo == "Polilinha" and not obj.fechada))
            and len(obj.pontos) >= 2 and not _e_ferro(o)]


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
        if len(vertices) >= 3 and math.dist(ponta, vertices[1]) < SETA_MAX * h:
            continue                                    # DT.2d: símbolo de nível (traço sob o texto e triângulo)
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


# --- DT.2d: afastamento (pedido do Eng. Rodrigo de 07/12/2026 17h13 Cuiabá: «Não deve haver sobreposição nem poluição
# das linhas de chamada sobre o texto do detalhe») ------------------------------------------------------------------
AFASTAMENTO_MM = 0.8         # mm de papel entre texto e linha (regra de textos afastados das linhas, 22/11/2026)
PASSO_MM = 0.25              # mm de papel de cada tentativa de deslocamento
TEXTO_MAX_MM = 20.0          # o texto da chamada anda até 20 mm ao longo do patamar para sair de cima das linhas
PERNA_MAX_MM = 4.0           # a perna da ponta anda até 4 mm de lado para não passar sobre outro texto
LIVRE_MAX_MM = 30.0          # último recurso: o texto vai até 30 mm para qualquer lado, para uma área livre
LIVRE_PASSO_MM = 1.0


def _retangulo(p, texto, altura_mm, angulo, alinhar, mm, folga):
    """Retângulo do texto (linha de base em `p`), com `folga` (m) a mais em volta."""
    from estructo.desenho.fonte_romans import largura_do_texto
    w, h = largura_do_texto(texto, altura_mm) * mm, altura_mm * mm
    u0 = {"esquerda": 0.0, "direita": -w, "centro": -w / 2}.get(alinhar, 0.0)
    c, s = math.cos(angulo), math.sin(angulo)
    return [(p[0] + c * u - s * v, p[1] + s * u + c * v)
            for u, v in ((u0 - folga, -folga), (u0 + w + folga, -folga), (u0 + w + folga, h + folga),
                         (u0 - folga, h + folga))]


def _cruza(a, b, c, d) -> bool:
    def o(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return o(a, b, c) * o(a, b, d) < 0 and o(c, d, a) * o(c, d, b) < 0


def _dentro(p, ret) -> bool:
    sinais = [(b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) for a, b in zip(ret, ret[1:] + ret[:1])]
    return all(s > 0 for s in sinais) or all(s < 0 for s in sinais)


def _ret_x_seg(ret, a, b) -> bool:
    return _dentro(a, ret) or _dentro(b, ret) or any(_cruza(p, q, a, b) for p, q in zip(ret, ret[1:] + ret[:1]))


def _ret_x_ret(r1, r2) -> bool:
    return any(_ret_x_seg(r1, p, q) for p, q in zip(r2, r2[1:] + r2[:1])) or _dentro(r2[0], r1) or _dentro(r1[0], r2)


def _encolhido(ret, folga):
    """O retângulo alinhado aos eixos com `folga` a menos (o texto do outro, sem a folga em volta). Vale também para o
    texto girado (a caixa envolvente)."""
    x0, x1 = min(p[0] for p in ret), max(p[0] for p in ret)
    y0, y1 = min(p[1] for p in ret), max(p[1] for p in ret)
    return [(x0 + folga, y0 + folga), (x1 - folga, y0 + folga), (x1 - folga, y1 - folga), (x0 + folga, y1 - folga)]


def _segmentos_da_chamada(a, escala):
    from estructo.desenho.dxf_documento import chamada_no_papel
    segs = []
    for pr in chamada_no_papel(a, escala):
        if pr.tipo in ("Linha", "Polilinha") and len(pr.pontos) >= 2:
            pts = list(pr.pontos) + ([pr.pontos[0]] if pr.fechada else [])
            segs += list(zip(pts, pts[1:]))
    return segs


def _textos_da(a, escala, folga):
    from estructo.desenho.dxf_documento import textos_da_chamada
    mm = escala / 1000.0
    return [_retangulo(p, t, a.altura_texto, 0.0, al, mm, folga)
            for t, p, al in textos_da_chamada(a, escala) if t.strip()]


TEXTO_SOBE_MM = 6.0          # e sobe ou desce até 6 mm (a dobra desliza no seu trecho)


def _tentativas():
    """(dx, dy) em mm de papel, do menor deslocamento para o maior: ao longo do patamar até 20 mm e, se preciso,
    para cima ou para baixo até 6 mm."""
    n, m = int(TEXTO_MAX_MM / PASSO_MM), int(TEXTO_SOBE_MM / PASSO_MM)
    cands = [(i * PASSO_MM, j * PASSO_MM * sinal) for i in range(n + 1) for j in range(m + 1)
             for sinal in ((1.0,) if j == 0 else (1.0, -1.0)) if i or j]
    return sorted(cands, key=lambda c: abs(c[0]) + 2 * abs(c[1]))


def _mover_quebra(pts, d, e):
    """Os pontos com a quebra deslocada de (d, e); a última dobra desliza no seu trecho para o patamar seguir
    horizontal. None quando a dobra não tem como acompanhar (trecho horizontal antes dela)."""
    novos = [tuple(q) for q in pts]
    qx, qy = novos[-1]
    novos[-1] = (qx + d, qy + e)
    if e:
        if len(novos) >= 3:
            a_, b_ = novos[-3], novos[-2]
            if abs(b_[1] - a_[1]) < 1e-9:
                return None
            t = (b_[1] + e - a_[1]) / (b_[1] - a_[1])
            if t <= 0.05:
                return None
            novos[-2] = (a_[0] + t * (b_[0] - a_[0]), b_[1] + e)
        elif abs(e) > 0:
            pass                                       # chamada reta: só o fim anda (o trecho inclina um pouco)
    return novos

_OBSTACULOS_RS = getattr(nucleo.modulo(), "obstaculos_do_texto", None)      # PG.83


def afastar(det) -> int:
    """Tira as chamadas de cima dos textos e os textos das chamadas de cima das linhas (DT.2d). Para cada chamada:
    1) o texto que cai sobre uma linha do desenho, outra chamada ou outro texto anda ao longo do patamar, para fora,
    até 20 mm (o patamar cresce junto); 2) a linha que passa sobre um texto: a ponta recua no primeiro trecho, se é só
    ela que encosta, senão a perna da ponta anda de lado até 4 mm (com dobra, na direção do trecho seguinte, que fica
    horizontal). Devolve quantas chamadas mudaram; o que não se resolve fica como está."""
    mm = det.escala / 1000.0
    folga = AFASTAMENTO_MM * mm
    from estructo.desenho import padrao_tipicos as pt
    niveis = list(det.nivel_objetos or [])
    linhas, hachuras = [], []        # as linhas das hachuras: o texto sai de cima delas quando dá (preferência)
    for i, p in enumerate(det.primitivas):
        # as linhas das hachuras (concreto, solo) ficam de fora: o texto sobre a hachura é o do original
        hachura = i < len(niveis) and "HACHURA" in pt.nome_do_nivel(niveis[i]).upper()
        if p.tipo in ("Linha", "Polilinha") and len(p.pontos) >= 2:
            pts = [tuple(map(float, q)) for q in p.pontos] + ([tuple(map(float, p.pontos[0]))] if p.fechada else [])
            (hachuras if hachura else linhas).extend(zip(pts, pts[1:]))
    soltos = [_retangulo(a.pontos[0], a.texto, a.altura_texto, a.angulo, "esquerda", mm, folga)
              for a in det.anotacoes if a.tipo == "Texto" and a.texto.strip()]
    chamadas = [a for a in det.anotacoes if a.tipo == "Chamada"]
    mudou = 0
    for a in chamadas:
        outras = [c for c in chamadas if c is not a]
        # só o que fica a até 40 mm de papel da chamada e do texto dela entra na conta (pranchas grandes)
        caixa = [q for q in a.pontos] + [p_ for r in _textos_da(a, det.escala, 0.0) for p_ in r]
        raio = (40.0 + LIVRE_MAX_MM) * mm
        bx0, bx1 = min(q[0] for q in caixa) - raio, max(q[0] for q in caixa) + raio
        by0, by1 = min(q[1] for q in caixa) - raio, max(q[1] for q in caixa) + raio

        def na_caixa(pts_):
            return any(bx0 <= q[0] <= bx1 and by0 <= q[1] <= by1 for q in pts_) or (
                min(q[0] for q in pts_) <= bx1 and max(q[0] for q in pts_) >= bx0
                and min(q[1] for q in pts_) <= by1 and max(q[1] for q in pts_) >= by0)
        perto_c = [c for c in outras if na_caixa(list(c.pontos))]
        segs_fixos = [s for s in linhas if na_caixa(s)] + [s for c in perto_c
                                                          for s in _segmentos_da_chamada(c, det.escala)]
        rets_fixos = [r for r in soltos if na_caixa(r)] + [r for c in perto_c for r in _textos_da(c, det.escala, folga)]

        def perto(ret, segs):
            x0, x1 = min(p[0] for p in ret), max(p[0] for p in ret)
            y0, y1 = min(p[1] for p in ret), max(p[1] for p in ret)
            return [s for s in segs if not (max(s[0][0], s[1][0]) < x0 or min(s[0][0], s[1][0]) > x1
                                            or max(s[0][1], s[1][1]) < y0 or min(s[0][1], s[1][1]) > y1)]

        segs_hachura = [s for s in hachuras if na_caixa(s)]

        def sobre_hachura(x):
            rets = _textos_da(x, det.escala, folga)
            return sum(1 for r in rets for s in perto(r, segs_hachura) if _ret_x_seg(r, *s))

        no_nucleo = None if _OBSTACULOS_RS is None else _OBSTACULOS_RS(segs_fixos, [_encolhido(o, folga) for o in rets_fixos])

        def textos_ruins(x):
            rets = _textos_da(x, det.escala, folga)
            if no_nucleo is not None and (n := no_nucleo.tocados(rets)) is not None:
                return n
            return sum(1 for r in rets for s in perto(r, segs_fixos) if _ret_x_seg(r, *s)) + sum(
                1 for r in rets for o in rets_fixos if _ret_x_ret(r, _encolhido(o, folga)))

        def linha_ruim(x):
            segs = _segmentos_da_chamada(x, det.escala)
            return sum(1 for r in rets_fixos for s in perto(r, segs) if _ret_x_seg(r, *s))

        original = [tuple(q) for q in a.pontos]
        if textos_ruins(a) or linha_ruim(a) or sobre_hachura(a):
            pts = [tuple(q) for q in a.pontos]
            lado = 1.0 if pts[-1][0] >= pts[-2][0] else -1.0
            antes = textos_ruins(a)
            melhor = None
            for exigir_hachura in ((True, False)):
                for dx_mm, dy_mm in _tentativas():
                    d, e = lado * dx_mm * mm, dy_mm * mm
                    a.pontos = _mover_quebra(pts, d, e)
                    if (a.pontos is not None and textos_ruins(a) == 0 and linha_ruim(a) == 0
                            and (not exigir_hachura or sobre_hachura(a) == 0)):
                        melhor = a.pontos
                        break
                if melhor:
                    break
            a.pontos = melhor or pts
            if melhor is None and antes:
                a.pontos = pts
        if linha_ruim(a):
            pts = [tuple(q) for q in a.pontos]
            base_textos = textos_ruins(a)                  # o texto não pode piorar (o que já era, fica)
            melhor = None
            (ax, ay), (bx, by) = pts[0], pts[1]
            comp = math.dist(pts[0], pts[1])
            ux, uy = (bx - ax) / comp, (by - ay) / comp
            for k in range(1, 41):                       # a ponta recua até metade do primeiro trecho
                t = k * PASSO_MM * mm
                if t > comp / 2:
                    break
                a.pontos = [(ax + ux * t, ay + uy * t)] + pts[1:]
                if linha_ruim(a) == 0 and textos_ruins(a) <= base_textos:
                    melhor = a.pontos
                    break
            if melhor is None:
                if len(pts) >= 3:
                    dx, dy = pts[2][0] - pts[1][0], pts[2][1] - pts[1][1]
                    n = math.hypot(dx, dy) or 1.0
                    vx, vy = dx / n, dy / n                # anda na direção do trecho seguinte
                else:
                    vx, vy = -uy, ux                       # chamada reta: anda de lado
                for k in range(1, int(PERNA_MAX_MM / PASSO_MM) + 1):
                    for sinal in (1.0, -1.0):
                        d = sinal * k * PASSO_MM * mm
                        novos = [(pts[0][0] + vx * d, pts[0][1] + vy * d)]
                        if len(pts) >= 3:
                            novos.append((pts[1][0] + vx * d, pts[1][1] + vy * d))
                            novos += pts[2:]
                        else:
                            novos.append(pts[1])
                        a.pontos = novos
                        volta = len(novos) >= 3 and (novos[-1][0] - novos[-2][0]) * (pts[-1][0] - pts[-2][0]) <= 0
                        if (linha_ruim(a) == 0 and textos_ruins(a) <= base_textos and not volta
                                and math.dist(novos[-2], novos[-1]) > 1e-6):
                            melhor = novos
                            break
                    if melhor:
                        break
            a.pontos = melhor or pts
        if textos_ruins(a) or linha_ruim(a):
            # 3) ainda sobrepõe (revisão de 07/12/2026: zero sobreposição, mesmo onde o original já sobrepunha): o
            # texto vai para a área livre mais próxima, até LIVRE_MAX_MM, para qualquer lado; a ponta fica onde está
            # e a perna é refeita até o novo lugar (o patamar mantém o comprimento)
            pts = [tuple(q) for q in a.pontos]
            ponta, cotovelo, quebra = pts[0], pts[-2], pts[-1]
            patamar = (quebra[0] - cotovelo[0], quebra[1] - cotovelo[1])
            reta = len(pts) == 2
            # a ponta que cai sobre outro texto (o nome da viga escrito ao longo dela) desliza na direção desse
            # texto até passar do fim dele: continua apontando o mesmo elemento
            pontas = [ponta]
            margem = 2.0 * mm
            for r in rets_fixos:
                ux, uy = r[1][0] - r[0][0], r[1][1] - r[0][1]
                comp_r = math.hypot(ux, uy)
                if comp_r < 1e-9:
                    continue
                ux, uy = ux / comp_r, uy / comp_r
                alt_r = math.dist(r[1], r[2])
                u = (ponta[0] - r[0][0]) * ux + (ponta[1] - r[0][1]) * uy
                v = -(ponta[0] - r[0][0]) * uy + (ponta[1] - r[0][1]) * ux
                if -margem < u < comp_r + margem and -margem < v < alt_r + margem:
                    for alvo in (comp_r + margem, -margem):
                        pontas.append((ponta[0] + (alvo - u) * ux, ponta[1] + (alvo - u) * uy))
            pontas = [pontas[0]] + sorted(pontas[1:], key=lambda q: math.dist(q, ponta))
            melhor = None
            passo = LIVRE_PASSO_MM * mm
            n = int(LIVRE_MAX_MM / LIVRE_PASSO_MM)
            cands = sorted(((i, j) for i in range(-n, n + 1) for j in range(-n, n + 1) if i or j),
                           key=lambda c: c[0] * c[0] + c[1] * c[1])
            for i, j, ponta in ((i, j, p_) for p_ in pontas for i, j in [(0, 0)] + cands):
                for espelhar in (False, True):
                    dx, dy = (-patamar[0], patamar[1]) if espelhar else patamar
                    if reta:
                        novo_q = (quebra[0] + i * passo, quebra[1] + j * passo)
                        if math.dist(ponta, novo_q) < 1e-6:
                            continue
                        novos = [ponta, novo_q]
                    else:
                        c = (cotovelo[0] + i * passo, cotovelo[1] + j * passo)
                        novos = [ponta, c, (c[0] + dx, c[1] + dy)]
                        if math.dist(ponta, c) < 2 * mm or (i == j == 0 and ponta == pts[0]):
                            continue
                    a.pontos = novos
                    if textos_ruins(a) == 0 and linha_ruim(a) == 0:
                        melhor = novos
                        break
                if melhor:
                    break
            a.pontos = melhor or pts
        if [tuple(q) for q in a.pontos] != original:
            mudou += 1
    return mudou
