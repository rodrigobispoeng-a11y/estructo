"""Fatia 1 de lajes (21/11/2026): plantas de armação positiva e negativa das lajes maciças do pavimento. Sem Qt.

Arranjo do exemplo do TQS (`REF-TQS/DXF EXEMPLOS/L_3_14_Armacao_positiva_de_lajes.DXF` e `L_3_15`, fora do repositório;
resumo em `docs/desenho/LAJES-REFERENCIA.md` 2 e 3), com as regras já firmadas no projeto:

- uma planta por face (positiva e negativa), com a forma do pavimento ao fundo (vigas, pilares com os títulos deles
  «V1 20/60» / «P1» e «20/20» em linha própria, que o critério `lajes_titulos_forma` desliga, e o nome da laje com a espessura «L1 h=10»); vigas em linha fina de 0,15 mm e pilares em 0,2 mm (pedido de 21/11/2026);
- uma barra representativa POR FAIXA (D-140), na posição real em planta, com as dobras rebatidas na planta;
- a faixa de distribuição atravessando a barra, de face a face das vigas, com a SETA ABERTA nas pontas (escolha do
  Eng. Rodrigo, 21/11/2026) e a largura entre parênteses «(680)»;
- a chamada paralela ao trecho reto e centrada nele, do lado oposto às dobras, numa linha «35 N1 ø 8 C/19 C=324»
  quando cabe no trecho reto e em duas («15 N1 ø 5» / «C/19 C=72») quando o ferro é curto (ponto decimal), com o comprimento do trecho reto do outro lado e o de cada dobra junto da ponta
  (L_3_14/L_3_15; pedido do Eng. Rodrigo, 21/11/2026: o texto alinhado com o ferro);
- título «<pavimento> - Armadura positiva» em cima e «(ESCALA 1:50)» em linha própria logo abaixo;
- sem tabela, resumo ou notas no detalhe: só na prancha (regra de 16/11/2026);
- cantos vivos nas dobras das barras de bitola menor que 12.5 mm; arco do pino só a partir de 12.5 (21/11/2026);
- textos dos ferros em Romans no nível «Textos de armação»; ferros no nível «Armaduras» (camada FERRO, cor 160).

Coordenadas do documento: as do modelo (m), em 1:E.
"""
from __future__ import annotations

import math

from estructo.desenho import documento as dd
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.ferro_desenho import FONTE_FERRO, FORMATO_LAJE, Ferro
from estructo.lajes import dimensionamento as dm
from estructo.modelo.elementos import DesenhoPlanta

N_FORMA, N_PILAR, N_FERRO, N_NOME, N_TITULO, N_ESCALA, N_ROTULO = 253, 254, 220, 221, 222, 223, 224
N_ENCHIMENTO = 248                    # blocos da treliçada (o mesmo nível da planta de montagem)
NIVEIS = ((N_FORMA, "Vigas (forma de fundo)"), (N_PILAR, "Pilares"), (N_FERRO, "Armaduras"), (N_NOME, "Nome das lajes"),
          (N_TITULO, "Título"), (N_ESCALA, "Escala do título"), (N_ROTULO, "Títulos de vigas e pilares"))
E = 50
TITULO_MM, ESCALA_MM, NOME_MM, DIM_MM = 4.0, 2.0, 3.0, 2.0
DIMENSAO_MM = DIM_MM              # dimensão de viga e pilar, igual à da laje (2 mm; pedido de 22/11/2026)
AFASTA_TITULO_VIGA_MM = 1.0      # do título da viga até a linha da face
ROTULO_MM = NOME_MM                # título de vigas e pilares, igual ao da laje (3 mm; pedido de 22/11/2026)
ESPACO_TITULO_MM = 6.0           # livre entre o topo do desenho e a base da escala do título (22/11/2026)
ROTULOS = {dm.INFERIOR: "Armadura positiva", dm.SUPERIOR: "Armadura negativa"}
TIPO = "laje"
BITOLA_COM_ARCO = 12.5           # mm: abaixo dela os cantos das dobras ficam vivos na planta (Eng. Rodrigo, 21/11/2026)


def _texto(nivel, texto, ponto, altura_mm, angulo=0.0, fonte=FONTE_FERRO):
    """Texto em Romans (todos os textos dos detalhes, regra de 16/11/2026)."""
    return dd.ObjetoDesenho(nivel=nivel, anotacao=DesenhoPlanta(tipo="Texto", pontos=[tuple(ponto)], texto=texto,
                                                                altura_texto=altura_mm, angulo=angulo, fonte=fonte))


def _forma(objetos, edificio, pavimento_id, mm, titulos: bool = True, rotulos_viga: list | None = None) -> None:
    """Vigas e pilares do pavimento (contornos da planta de fôrmas, sem os vizinhos), com os títulos deles na posição
    da planta de fôrmas («V1 20/60», «P1 20/20»; critério `lajes_titulos_forma`, pedido de 21/11/2026)."""
    from estructo import planta as pl
    from estructo.desenho.fonte_romans import largura_do_texto
    # aberturas (shafts e furos em laje) e furos das lajes: contorno com as duas diagonais, a convenção de vazio da
    # planta de fôrmas (S.5, 22/11/2026: o shaft que corta vigotas da treliçada não aparecia)
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    vazios = [list(a.contorno) for a in getattr(pav, "aberturas", ()) if len(a.contorno) >= 3]
    vazios += [list(f) for laje in getattr(pav, "lajes", ()) for f in laje.furos if len(f) >= 3]
    for v in vazios:
        objetos.append(dd.ObjetoDesenho(nivel=N_FORMA, primitiva=Primitiva("Polilinha", [tuple(p) for p in v],
                                                                           fechada=True)))
        if len(v) == 4:
            for a, b in ((v[0], v[2]), (v[1], v[3])):
                objetos.append(dd.ObjetoDesenho(nivel=N_FORMA, primitiva=Primitiva("Linha", [tuple(a), tuple(b)])))
    for fig in pl.figuras_da_planta(edificio, pavimento_id, vizinhos="Nenhum"):
        if fig.tipo == "Viga":
            for a, b in (fig.arestas or ()):
                objetos.append(dd.ObjetoDesenho(nivel=N_FORMA, primitiva=Primitiva("Linha", [tuple(a), tuple(b)])))
        elif fig.tipo == "Pilar":
            for c in fig.contornos:
                objetos.append(dd.ObjetoDesenho(nivel=N_PILAR, primitiva=Primitiva(
                    "Polilinha", [tuple(p) for p in c], fechada=True)))
        else:
            continue
        rotulo = fig.rotulo
        if not titulos or not rotulo:
            continue
        if fig.tipo == "Pilar" and fig.contornos:
            # pilar: o nome e, em linha própria logo abaixo, a dimensão (22/11/2026), a partir do vértice inferior
            # direito do contorno, para fora do pilar (texto começando à direita do vértice, descendo)
            pts = [p for c in fig.contornos for p in c]
            vx = max(p[0] for p in pts)
            vy = min(p[1] for p in pts)
            base = vy - (0.5 + ROTULO_MM) * mm                       # 0,5 mm abaixo do vértice
            if fig.titulo:
                objetos.append(_texto(N_ROTULO, fig.titulo, (vx + 0.5 * mm, base), ROTULO_MM))
            if fig.dimensao:                         # dimensão menor que o nome (22/11/2026)
                objetos.append(_texto(N_ROTULO, fig.dimensao, (vx + 0.5 * mm, base - (0.6 * ROTULO_MM + DIMENSAO_MM) * mm),
                                      DIMENSAO_MM))
            continue
        ang = math.radians(fig.angulo_rotulo)
        x, y = fig.posicao_rotulo
        # viga: o título afastado da linha da face, para o lado em que já está (pedido de 22/11/2026)
        nrm = (-math.sin(ang), math.cos(ang))
        e0 = fig.eixo[0] if fig.eixo else (x, y)
        lado = 1.0 if (x - e0[0]) * nrm[0] + (y - e0[1]) * nrm[1] >= 0 else -1.0
        x, y = x + lado * nrm[0] * AFASTA_TITULO_VIGA_MM * mm, y + lado * nrm[1] * AFASTA_TITULO_VIGA_MM * mm
        # a anotação «Texto» guarda a inserção à esquerda: centro e fim recuam a largura real da Romans
        # o nome com ROTULO_MM e a dimensão menor (DIMENSAO_MM) na mesma linha, depois de um espaço (22/11/2026)
        partes = [(fig.titulo or rotulo, ROTULO_MM)] + ([(fig.dimensao, DIMENSAO_MM)] if fig.titulo and fig.dimensao
                                                         else [])
        esp = largura_do_texto(" ", ROTULO_MM)
        total = sum(largura_do_texto(t, h) for t, h in partes) + esp * (len(partes) - 1)
        avanco = -{"inicio": 0.0, "fim": 1.0}.get(fig.ancora_rotulo, 0.5) * total
        grupo = {"ang": ang, "origem": (x + avanco * mm * math.cos(ang), y + avanco * mm * math.sin(ang)),
                 "total": total, "partes": [], "eixo": [tuple(p) for p in (fig.eixo or ())]}
        rel = 0.0                                         # mm de papel a partir da origem do grupo
        for t, h in partes:
            grupo["partes"].append((t, h, rel))
            rel += largura_do_texto(t, h) + esp
        if rotulos_viga is None:
            _colocar_rotulo(objetos, grupo, 0.0, mm)
        else:
            rotulos_viga.append(grupo)


def _colocar_rotulo(objetos, grupo, desloc_mm: float, mm) -> None:
    """Título da viga (nome e dimensão) deslocado `desloc_mm` ao longo da face."""
    ang = grupo["ang"]
    c, s_ = math.cos(ang), math.sin(ang)
    x0, y0 = grupo["origem"]
    for t, h, rel in grupo["partes"]:
        d = (rel + desloc_mm) * mm
        objetos.append(_texto(N_ROTULO, t, (x0 + d * c, y0 + d * s_), h, ang))


def _clipa(p, q, u0, u1, v0, v1) -> bool:
    """O segmento p-q (coordenadas locais) toca o retângulo [u0,u1]×[v0,v1]? (Liang-Barsky)"""
    t0, t1 = 0.0, 1.0
    du, dv = q[0] - p[0], q[1] - p[1]
    for pp, qq in ((-du, p[0] - u0), (du, u1 - p[0]), (-dv, p[1] - v0), (dv, v1 - p[1])):
        if abs(pp) < 1e-12:
            if qq < 0:
                return False
            continue
        r = qq / pp
        if pp < 0:
            t0 = max(t0, r)
        else:
            t1 = min(t1, r)
        if t0 > t1:
            return False
    return True


def _caixa_texto(t, mm, centro_base: bool):
    """Os 4 cantos (m) da caixa do texto: `centro_base` = ponto no meio da base (textos de ferro), senão à esquerda."""
    from estructo.desenho.fonte_romans import largura_do_texto
    w = largura_do_texto(t.texto, t.altura_texto) * mm
    h = t.altura_texto * mm
    c, s_ = math.cos(t.angulo), math.sin(t.angulo)
    x, y = t.pontos[0]
    a0 = -w / 2 if centro_base else 0.0
    return [(x + u * c - v * s_, y + u * s_ + v * c) for u, v in ((a0, 0), (a0 + w, 0), (a0 + w, h), (a0, h))]


FOLGA_TEXTO_ENCHIMENTO_MM = 0.8   # livre em volta dos textos onde as linhas dos blocos de EPS são interrompidas


def _intervalo_na_caixa(p, q, caixa, folga):
    """Trecho [t0, t1] (0..1) do segmento p-q dentro da caixa do texto (4 cantos, retângulo girado) ampliada pela
    `folga` (m); None se não toca (Liang-Barsky no sistema local da caixa)."""
    o, a, _, d = caixa
    ex = (a[0] - o[0], a[1] - o[1])
    ey = (d[0] - o[0], d[1] - o[1])
    lx, ly = math.hypot(*ex), math.hypot(*ey)
    if lx < 1e-12 or ly < 1e-12:
        return None
    ux, uy = (ex[0] / lx, ex[1] / lx), (ey[0] / ly, ey[1] / ly)

    def loc(r):
        return ((r[0] - o[0]) * ux[0] + (r[1] - o[1]) * ux[1], (r[0] - o[0]) * uy[0] + (r[1] - o[1]) * uy[1])
    pl, ql = loc(p), loc(q)
    u0, u1, v0, v1 = -folga, lx + folga, -folga, ly + folga
    t0, t1 = 0.0, 1.0
    du, dv = ql[0] - pl[0], ql[1] - pl[1]
    for pp, qq in ((-du, pl[0] - u0), (du, u1 - pl[0]), (-dv, pl[1] - v0), (dv, v1 - pl[1])):
        if abs(pp) < 1e-12:
            if qq < 0:
                return None
            continue
        r = qq / pp
        if pp < 0:
            t0 = max(t0, r)
        else:
            t1 = min(t1, r)
        if t0 >= t1:
            return None
    return t0, t1


def caixas_dos_textos(objetos, escala, mm) -> list:
    """As caixas (4 cantos, m) de todos os textos do documento: anotações (ponto à esquerda da base) e textos dos
    ferros na representação de laje (ponto no meio da base)."""
    from estructo.desenho import ferro_desenho as fd
    caixas = []
    for o in objetos:
        an = o.anotacao
        if an is not None and getattr(an, "texto", None) and an.pontos:
            caixas.append(_caixa_texto(an, mm, False))
        elif o.ferro is not None:
            r = fd.representacao(o.ferro, escala, formato=fd.FORMATO_LAJE)
            caixas += [_caixa_texto(t, mm, True) for t in r.textos if t.texto]
    return caixas


def abrir_enchimentos_nos_textos(objetos, escala, mm, nivel=None) -> None:
    """Pedido do Eng. Rodrigo (22/11/2026): os textos ficam ACIMA das linhas dos blocos de EPS. Cada contorno de bloco
    (nível «Enchimentos») que passa sob um texto é interrompido ali, com FOLGA_TEXTO_ENCHIMENTO_MM em volta; os
    pedaços que sobram viram polilinhas abertas no mesmo nível. Blocos sem texto em cima ficam fechados como antes."""
    nivel = N_ENCHIMENTO if nivel is None else nivel
    caixas = caixas_dos_textos(objetos, escala, mm)
    if not caixas:
        return
    folga = FOLGA_TEXTO_ENCHIMENTO_MM * mm
    novos = []
    for o in objetos:
        pr = o.primitiva
        if o.nivel != nivel or pr is None or pr.tipo not in ("Polilinha", "Linha") or len(pr.pontos) < 2:
            novos.append(o)
            continue
        pts = [tuple(q) for q in pr.pontos]
        if getattr(pr, "fechada", False) and pts[0] != pts[-1]:
            pts.append(pts[0])
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        perto = [c for c in caixas if min(q[0] for q in c) - folga <= max(xs) and max(q[0] for q in c) + folga >= min(xs)
                 and min(q[1] for q in c) - folga <= max(ys) and max(q[1] for q in c) + folga >= min(ys)]
        pedacos, atual, cortou = [], [pts[0]], False
        for p, q in zip(pts, pts[1:]):
            tirar = sorted(i for c in perto if (i := _intervalo_na_caixa(p, q, c, folga)) is not None)
            if not tirar:
                atual.append(q)
                continue
            cortou = True
            t = 0.0
            for t0, t1 in tirar:
                if t0 > t + 1e-9:
                    atual.append((p[0] + (q[0] - p[0]) * t0, p[1] + (q[1] - p[1]) * t0))
                if len(atual) >= 2:
                    pedacos.append(atual)
                t = max(t, t1)
                atual = [(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)]
            if t < 1.0 - 1e-9:
                atual.append(q)
            else:
                atual = [q]
        if not cortou:
            novos.append(o)
            continue
        if len(atual) >= 2:
            if pedacos and getattr(pr, "fechada", False) and pedacos[0][0] == pts[0]:
                pedacos[0] = atual + pedacos[0][1:]          # o fecho junta o último pedaço ao primeiro
            else:
                pedacos.append(atual)
        for pc in pedacos:
            if math.dist(pc[0], pc[-1]) > 1e-9 or len(pc) > 2:
                novos.append(dd.ObjetoDesenho(nivel=o.nivel, primitiva=Primitiva("Polilinha", pc, fechada=False)))
    objetos[:] = novos


FOLGA_TITULO_VIGA_MM = 1.5         # folga em volta do título da viga contra ferros, faixas e textos
PASSO_TITULO_VIGA_MM = 0.5


def _deslocar_titulos_das_vigas(objetos, grupos, ferros, escala, mm, niveis_texto=()) -> None:
    """O título da viga (nome e dimensão) anda ao longo da face da viga até sair de cima de ferros, dobras, faixas e
    textos de armação (pedido do Eng. Rodrigo, 22/11/2026: deslocar ao longo da face resolve todos os casos). Fica
    dentro do comprimento da viga; sem posição livre, fica onde estava. `niveis_texto`: outros níveis de texto a evitar
    (os tipos das vigotas da treliçada)."""
    from estructo.desenho import ferro_desenho as fd
    segs, caixas = [], []
    for f in ferros:
        r = fd.representacao(f, escala, formato=fd.FORMATO_LAJE)
        for pr in list(r.eixo) + list(r.faixa):
            if pr.tipo in ("Linha", "Polilinha"):
                pts = [tuple(p) for p in pr.pontos]
                segs += list(zip(pts, pts[1:]))
            elif pr.tipo in ("Círculo", "Arco"):
                (cx, cy), rr = pr.pontos[0], pr.raio
                caixas.append([(cx - rr, cy - rr), (cx + rr, cy - rr), (cx + rr, cy + rr), (cx - rr, cy + rr)])
        caixas += [_caixa_texto(t, mm, True) for t in r.textos]
    for o in objetos:                                        # títulos de pilares e da laje já postos
        a = getattr(o, "anotacao", None)
        if a is not None and a.tipo == "Texto" and (o.nivel in (N_ROTULO, N_NOME) or o.nivel in niveis_texto):
            caixas.append(_caixa_texto(a, mm, False))
    for cx in caixas:
        segs += list(zip(cx, cx[1:] + cx[:1])) + [(cx[0], cx[2]), (cx[1], cx[3])]
    for g in grupos:
        ang = g["ang"]
        c, s_ = math.cos(ang), math.sin(ang)
        ox, oy = g["origem"]

        def local(p):
            dx, dy = p[0] - ox, p[1] - oy
            return (dx * c + dy * s_) / mm, (-dx * s_ + dy * c) / mm          # mm de papel

        locs = [(local(p), local(q)) for p, q in segs]
        w = g["total"]
        h = max(hh for _t, hh, _r in g["partes"])
        fo = FOLGA_TITULO_VIGA_MM
        us = [local(p)[0] for p in g["eixo"]] or [0.0, w]
        umin, umax = min(us), max(us)

        def livre(d):
            u0, u1 = d - fo, d + w + fo
            return not any(_clipa(p, q, u0, u1, -fo, h + fo) for p, q in locs)

        escolha = 0.0
        if not livre(0.0):
            n = int((umax - umin) / PASSO_TITULO_VIGA_MM) + 1
            for k in range(1, n + 1):
                achou = False
                for d in (k * PASSO_TITULO_VIGA_MM, -k * PASSO_TITULO_VIGA_MM):
                    if umin <= d and d + w <= umax and livre(d):
                        escolha, achou = d, True
                        break
                if achou:
                    break
        _colocar_rotulo(objetos, g, escolha, mm)


def _ferro(faixa, pos, painel, h_dobra, marca) -> Ferro:
    """A barra representativa da faixa: trecho reto na planta e as dobras rebatidas (perpendiculares à barra, no
    sentido fixo do TQS), e a faixa de distribuição de face a face cruzando a barra."""
    (xa, ya), (xb, yb) = faixa.eixo
    d = faixa.direcao or pos.direcao
    # lado das dobras na planta, fixo como no TQS (L_3_14/L_3_15; Eng. Rodrigo, 21/11/2026): positiva com o U para cima
    # na barra horizontal e para a esquerda na vertical; negativa ao contrário (para baixo e para a direita)
    cx, cy = (painel.x0 + painel.x1) / 2, (painel.y0 + painel.y1) / 2
    positiva = pos.face != dm.SUPERIOR
    if d == "x":
        sg = 1.0 if positiva else -1.0
        perna = [(0.0, sg * h_dobra[0]), (0.0, sg * h_dobra[1])]
    else:
        sg = -1.0 if positiva else 1.0
        perna = [(sg * h_dobra[0], 0.0), (sg * h_dobra[1], 0.0)]
    pts = [(xa, ya), (xb, yb)]
    if h_dobra[0] > 0:
        pts.insert(0, (xa + perna[0][0], ya + perna[0][1]))
    if h_dobra[1] > 0:
        pts.append((xb + perna[1][0], yb + perna[1][1]))
    # faixa: na outra direção, de face a face, cruzando a barra a 1/4 (principal) ou 3/4 (secundário) do trecho reto;
    # no negativo, a 0,85 do trecho reto a partir da viga (perto da ponta de dentro): a largura da faixa, escrita junto
    # da ponta direita da faixa vizinha, não passa por cima desta (21/11/2026)
    outra = "y" if d == "x" else "x"
    f0, f1 = painel.faces(outra)
    if pos.papel == dm.NEGATIVA_CONTINUIDADE:
        frac = 0.8          # dentro da laje do lado de coordenada maior, fora da viga comum (fatia 3, 22/11/2026)
    elif pos.face == dm.SUPERIOR:
        dentro_b = math.dist((xb, yb), (cx, cy)) < math.dist((xa, ya), (cx, cy))
        frac = 0.85 if dentro_b else 0.15
    else:
        frac = 0.75 if pos.direcao == painel.direcao_secundaria else 0.25      # também em duas direções
        if not painel.uma_direcao:
            frac = 0.8 if pos.direcao == painel.direcao_secundaria else 0.2
    u = (xa + frac * (xb - xa), ya + frac * (yb - ya))
    if d == "x":
        ini, fim = (u[0], f0), (u[0], f1)
    else:
        ini, fim = (f0, u[1]), (f1, u[1])
    # chamada: ao longo do trecho reto (uma ou duas linhas), centrada nele (ferro_desenho._textos_laje, como o TQS)
    f = Ferro(pontos=pts, bitola=pos.bitola, aco="50A" if pos.bitola > 5.0 else "60A", marca=marca,
              faixa=[ini, fim, pos.espacamento, faixa.quantidade], tipo="generico",
              comprimento_cm=pos.comprimento_cm, arcos=None if pos.bitola >= BITOLA_COM_ARCO else [])
    if pos.papel == dm.NEGATIVA_CONTINUIDADE:
        # o texto não passa sobre as linhas da viga comum (regra de desenho técnico): a chamada e o comprimento do
        # trecho reto no meio da metade de coordenada menor, entre a ponta e a face da viga; a faixa cruza na outra
        k = 0 if d == "x" else 1
        e = (xa + xb) / 2 if d == "x" else (ya + yb) / 2
        b = _largura_viga_comum(painel, pos, faixa)
        lo = min((xa, ya)[k], (xb, yb)[k])
        m0 = (lo + e - b / 2) / 2

        def ponto(c):
            return [c, ya] if d == "x" else [xa, c]
        f.meio_chamada, f.meio_reta, f.vao_chamada = ponto(m0), ponto(m0), (e - b / 2) - lo
    return f


def _largura_viga_comum(painel, pos, faixa) -> float:
    """Largura da viga sob o negativo de continuidade (o lado do painel mais perto do meio da barra)."""
    (xa, ya), (xb, yb) = faixa.eixo
    c = (xa + xb) / 2 if pos.direcao == "x" else (ya + yb) / 2
    lados = painel.lados_da_direcao(pos.direcao)
    eixos = painel.eixos(pos.direcao)
    return painel.apoios[min(zip(lados, eixos), key=lambda t: abs(t[1] - c))[0]].b


FOLGA_TEXTO_FAIXA_MM = 1.0


def _afastar_textos_das_faixas(ferros, mm) -> None:
    """A largura «(L)» de cada faixa fica junto da ponta direita dela (no sentido de leitura); se a faixa de outra
    barra cruza ali, o texto recua até depois do cruzamento (pedido de 21/11/2026: texto da faixa à direita)."""
    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.fonte_romans import largura_do_texto
    alt = fd._altura("texto.faixa")
    linhas = [(f, tuple(f.faixa[0]), tuple(f.faixa[1])) for f in ferros if f.faixa]
    for f, a, b in linhas:
        horizontal = abs(a[1] - b[1]) < 1e-9
        k = 0 if horizontal else 1                     # a coordenada ao longo da faixa (leitura: +x ou +y)
        fim = max(a[k], b[k])
        outro = a[1 - k]
        largura = largura_do_texto(f"({round(math.dist(a, b) * 100):d})", alt)
        for _g, c, d in linhas:
            if _g is f or (abs(c[1] - d[1]) < 1e-9) == horizontal:
                continue
            lo, hi = sorted((c[1 - k], d[1 - k]))
            if not lo - 1e-9 <= outro <= hi + 1e-9:
                continue
            dc = (fim - c[k]) / mm                        # mm de papel da ponta até o cruzamento
            r0 = fd.recuo_texto_faixa_laje_mm(f)
            if r0 - FOLGA_TEXTO_FAIXA_MM <= dc <= r0 + largura + FOLGA_TEXTO_FAIXA_MM:
                f.recuo_texto_faixa_mm += dc + FOLGA_TEXTO_FAIXA_MM - r0


def _reta(f):
    """O trecho reto (o mais longo) da barra representativa."""
    pts = [tuple(p) for p in f.pontos]
    return max(zip(pts, pts[1:]), key=lambda s: math.dist(*s))


def _afastar_chamadas_das_barras(ferros, mm) -> None:
    """A chamada fica centrada no trecho reto; se a barra da outra direção ou uma linha de faixa cruza no meio dela,
    a chamada vai para o meio do maior pedaço livre do trecho (22/11/2026: duas direções, as barras se cruzam perto do centro)."""
    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.fonte_romans import largura_do_texto
    alt = fd._altura("texto.corrente")
    for f in ferros:
        if f.meio_reta is not None:          # negativo de continuidade: posição própria
            continue
        (a, b) = _reta(f)
        horizontal = abs(a[1] - b[1]) < 1e-9
        k = 0 if horizontal else 1
        lo, hi = sorted((a[k], b[k]))
        cruz = []
        # obstáculos: o trecho reto das outras barras e as linhas de faixa (a da própria barra também)
        segs = [_reta(g) for g in ferros if g is not f] + [(tuple(g.faixa[0]), tuple(g.faixa[1])) for g in ferros
                                                            if g.faixa]
        for (c, d) in segs:
            if (abs(c[1] - d[1]) < 1e-9) == horizontal:
                continue
            c_lo, c_hi = sorted((c[1 - k], d[1 - k]))
            if c_lo - 1e-9 <= a[1 - k] <= c_hi + 1e-9 and lo < c[k] < hi:
                cruz.append(c[k])
        if not cruz:
            continue
        cham = fd.texto_chamada(f, formato=fd.FORMATO_LAJE)
        meia = largura_do_texto(cham, alt) / 2 * mm + 3.0 * mm
        meio = (lo + hi) / 2
        if all(abs(x - meio) > meia for x in cruz):
            continue
        cortes = [lo] + sorted(cruz) + [hi]
        i, j = max(zip(cortes, cortes[1:]), key=lambda s: s[1] - s[0])
        if j - i < 2 * meia:                   # nenhum pedaço livre cabe a chamada: fica no meio
            continue
        novo = (i + j) / 2
        f.meio_chamada = [novo, a[1]] if horizontal else [a[0], novo]


def documento(edificio, pavimento, processadas: list, face: str, escala: int = E,
              titulos_forma: bool = True) -> dd.DocumentoDesenho:
    """Documento «armadura_laje» da planta `face` (inferior = positiva, superior = negativa) do `pavimento`, com as
    lajes processadas (`lajes.processamento.LajeProcessada` com armação)."""
    mm = escala / 1000.0
    objetos: list = []
    rotulos_viga: list = []
    _forma(objetos, edificio, pavimento.id, mm, titulos_forma, rotulos_viga)
    xs, ys = [], []
    proxima = 0
    marcas: dict = {}
    for lp in processadas:
        p = lp.painel
        xs += [p.x0, p.x1]
        ys += [p.y0, p.y1]
        # nome e espessura no centro da laje (TQS: NOMELAJE e DIMLAJE), onde as barras representativas não passam
        base = ((p.x0 + p.x1) / 2 - 0.3 * NOME_MM * mm * len(lp.nome), (p.y0 + p.y1) / 2)
        # S.5 (22/11/2026): fora dos shafts e furos (o centro pode cair num deles)
        larg, alto = max(0.6 * NOME_MM * len(lp.nome), 0.6 * DIM_MM * 4) * mm, 2.6 * NOME_MM * mm
        pav_vazios = [list(a.contorno) for a in getattr(pavimento, "aberturas", ()) if len(a.contorno) >= 3] + \
            [list(f) for laje in pavimento.lajes for f in laje.furos if len(f) >= 3]

        def _livre(b):
            x0, x1, y0, y1 = b[0], b[0] + larg, b[1] - 1.6 * NOME_MM * mm, b[1] + NOME_MM * mm
            return not any(x0 < max(q[0] for q in v) + 0.05 and x1 > min(q[0] for q in v) - 0.05
                           and y0 < max(q[1] for q in v) + 0.05 and y1 > min(q[1] for q in v) - 0.05
                           for v in pav_vazios)
        if not _livre(base):
            for fx, fy in ((0.5, 0.25), (0.5, 0.75), (0.75, 0.5), (0.25, 0.5), (0.75, 0.25), (0.25, 0.75)):
                b = (p.x0 + (p.x1 - p.x0) * fx - larg / 2, p.y0 + (p.y1 - p.y0) * fy)
                if _livre(b):
                    base = b
                    break
        objetos.append(_texto(N_NOME, lp.nome, base, NOME_MM))
        objetos.append(_texto(N_NOME, f"h={round(p.h * 100):d}", (base[0], base[1] - 1.6 * NOME_MM * mm), DIM_MM))
        if face == dm.SUPERIOR:
            # pedido do Eng. Rodrigo (22/11/2026 12h47 Cuiabá): a negativa da treliçada mostra os blocos de EPS em
            # cinza claro, como a positiva (nível «Enchimentos», camada BLOCOEPS cor 9 / #C0C0C0)
            for c in getattr(lp, "cubetas", ()) or ():
                objetos.append(dd.ObjetoDesenho(nivel=N_ENCHIMENTO, primitiva=Primitiva(
                    "Polilinha", [tuple(q) for q in c.contorno], fechada=True)))
        for pos in lp.armacao.da_face(face):
            # numeração por planta (como o TQS: N1, N2... na positiva e de novo na negativa), na ordem das lajes
            chave = (pos.face, pos.bitola, tuple(pos.trechos))      # a mesma barra em outra laje: a mesma marca
            if chave not in marcas:
                proxima += 1
                marcas[chave] = proxima
            h_dobra = (pos.trechos[0] / 100, pos.trechos[2] / 100)
            for faixa in pos.faixas:
                hd = h_dobra
                if pos.papel == dm.NEGATIVA_BORDA and faixa.lado in ("x1", "y1"):   # negativo: [viga, reta, laje] a partir
                    hd = h_dobra[::-1]                                       # da viga; no lado 1 a viga fica em b
                objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=_ferro(faixa, pos, p, hd, marcas[chave])))
    _afastar_textos_das_faixas([o.ferro for o in objetos if o.ferro is not None], mm)
    _afastar_chamadas_das_barras([o.ferro for o in objetos if o.ferro is not None], mm)
    _deslocar_titulos_das_vigas(objetos, rotulos_viga, [o.ferro for o in objetos if o.ferro is not None], escala, mm)
    abrir_enchimentos_nos_textos(objetos, escala, mm)
    nome = f"{pavimento.nome} - {ROTULOS[face]}"
    if xs:
        x0 = min(xs)
        # o título e a escala ficam acima de tudo o que já está desenhado (forma, títulos de vigas, ferros e os textos
        # deles), com ESPACO_TITULO_MM livres entre a escala e o desenho (pedido de 22/11/2026: mais espaço)
        y1 = max(ys)
        for o in objetos:
            if o.primitiva is not None:
                y1 = max([y1] + [p[1] + (o.primitiva.raio or 0.0) for p in o.primitiva.pontos])
            elif o.anotacao is not None:
                y1 = max(y1, o.anotacao.pontos[0][1] + o.anotacao.altura_texto * mm)
            elif o.ferro is not None:
                from estructo.desenho import ferro_desenho as fd
                r = fd.representacao(o.ferro, escala, formato=fd.FORMATO_LAJE)
                y1 = max([y1] + [p[1] for pr in list(r.eixo) + list(r.faixa) for p in pr.pontos]
                         + [t.pontos[0][1] + t.altura_texto * mm for t in r.textos])
        base_escala = y1 + ESPACO_TITULO_MM * mm
        objetos.append(_texto(N_ESCALA, f"(ESCALA 1:{escala})", (x0, base_escala), ESCALA_MM))
        objetos.append(_texto(N_TITULO, nome, (x0, base_escala + 2.2 * ESCALA_MM * mm), TITULO_MM))
    doc = dd.DocumentoDesenho(tipo="armadura_laje", nome=nome, escala=escala,
                              niveis=[dd.NivelDesenho(n, t) for n, t in NIVEIS] +
                              ([dd.NivelDesenho(N_ENCHIMENTO, "Enchimentos")]
                               if any(o.nivel == N_ENCHIMENTO for o in objetos) else []), objetos=objetos)
    doc.aplicacao = {"tipo": TIPO, "formato": FORMATO_LAJE, "escala": escala, "face": face,
                     "lajes": [lp.laje_id for lp in processadas], "objetos": [o.id for o in doc.objetos]}
    return doc


def documentos(projeto, edificio) -> tuple[list, list[str]]:
    """As plantas positiva e negativa de cada pavimento com lajes maciças processadas."""
    from estructo import criterios as cr
    from estructo.lajes import processamento as lpr
    from estructo.desenho.montagem import chave_natural
    docs, avisos = [], []
    crit = getattr(projeto, "criterios", ()) or ()
    for pav in sorted(edificio.pavimentos, key=lambda p: p.cota):
        if not pav.lajes:
            continue
        try:
            res = lpr.processar_pavimento(projeto, edificio, pav.id)
        except Exception as erro:          # grelha que não monta: o pavimento fica de fora, com aviso
            avisos.append(f"{pav.nome}: grelha não resolvida ({str(erro)[:160]})")
            continue
        boas = []
        for lp in sorted(res.lajes.values(), key=lambda x: chave_natural(x.nome)):
            if not lp.ok:
                avisos.append(f"{pav.nome} {lp.nome}: não detalhada ({lp.erro})")
                continue
            boas.append(lp)
            avisos += [f"{pav.nome} {lp.nome}: {a}" for a in lp.avisos]
        if not boas:
            continue
        escala = int(str(cr.valor_efetivo("lajes_escala_planta", crit, edificio.norma, edificio=edificio.id,
                                          pavimento=pav.id).valor).split(":")[1])
        titulos = bool(cr.valor_efetivo("lajes_titulos_forma", crit, edificio.norma, edificio=edificio.id,
                                        pavimento=pav.id).valor)
        trel = [lp for lp in boas if getattr(lp, "trelicada", None) is not None]
        do_pav: list = []
        for face in (dm.INFERIOR, dm.SUPERIOR):        # positiva primeiro, como no TQS
            if any(p.face == face for lp in boas for p in lp.armacao.posicoes):
                do_pav.append(documento(edificio, pav, boas, face, escala, titulos))
        # fatia 5 (22/11/2026): treliçadas no padrão das pranchas 015 (positiva: planta, fabricação das vigotas e
        # blocos) e 016 (negativa: tabela de vigotas, aço das vigotas e tela soldada) do escritório
        if trel:
            from estructo.aplicacoes import trelicada_desenho as td
            tela = str(cr.valor_efetivo("lajes_trelicada_tela", crit, edificio.norma, edificio=edificio.id,
                                        pavimento=pav.id).valor)
            tds = td.documentos_trelicadas(edificio, pav, trel, escala, titulos, tela, do_pav)
            negativas = [d for d in do_pav if d.aplicacao.get("face") == dm.SUPERIOR]
            positivas = [d for d in do_pav if d not in negativas]
            n_015 = 3 if len(tds) > 3 and tds[2].aplicacao.get("formato") == "blocos" else 2
            do_pav = positivas + tds[:n_015] + negativas + tds[n_015:]
        for doc in do_pav:
            doc.pavimento_id = pav.id
            docs.append(doc)
    return docs, avisos

