"""CA.1 (pedido do Eng. Rodrigo, 10/12/2026): as cadeias da cotagem automática no nível das entregas reais do
escritório e do TQS. Sem Qt. Regras em `docs/desenho/REGRAS-COTAGEM-FORMAS.md` (R1–R9); dúvidas D-1480..D-1489.

Duas peças, ambas sobre os «sólidos» da planta (pilares, vigas e muros do pavimento, como a fôrma os desenha):

1. `envoltoria(...)`: a cadeia externa de um lado da planta (R2). Olhando a planta daquele lado, entram as faces dos
   pilares que se veem (nenhum sólido na frente deles) e os degraus do contorno (onde a face mais de fora muda de
   alinhamento), como a 1ª linha externa das fôrmas do TQS e das entregas (OBRA-1 010 e OBRA-3 009: os 4 lados).
2. `cadeias_internas(...)`: as cadeias corridas por dentro da planta (R4), como a «Cotagem automática geral» do TQS
   (o comando reconhece os painéis de laje e passa cadeias contínuas por eles): cada linha atravessa painéis vizinhos
   de uma vez, com a largura de cada viga ou pilar cortado e o vão livre entre eles; as linhas são escolhidas para
   que todo painel seja atravessado por uma linha em cada direção, com o menor número de linhas, longe dos títulos e
   das outras linhas.

Os pontos medidos são devolvidos com a coordenada e, quando há, a âncora paramétrica (`cotas.mapa_de_ancoras`) do
vértice que está ali; ponto sem vértice (a face cortada por uma linha interna) fica solto (âncora vazia) e é refeito ao
cotar de novo, como o vão livre das vigas internas (D-1124)."""
from __future__ import annotations

from dataclasses import dataclass

TOL = 1e-4                    # m: coordenadas iguais
FOLGA_FECHAR = 0.005         # m: sólidos a menos disso fecham um painel
TOL_FACE = 0.01               # m: face do pilar a menos disso da face mais de fora ainda «se vê» (D-1480)
DEGRAU_MINIMO = 0.10          # m: degrau do contorno menor que isso não entra na cadeia externa (D-1484: o TQS
#                               ignora os degraus pequenos entre vigas desalinhadas; OBRA-1 010: «245 14 281»)
PROFUNDIDADE_MAXIMA = 5.0     # m: elemento mais para dentro que isso, a partir da face mais de fora do lado, não entra
#                               na cadeia externa daquele lado (D-1484; TQS «distância máxima para alinhamento de
#                               cotas»: OBRA-1 010/011/012 cotam até 4,25 m e deixam de fora 5,9 m e mais) ...
PROFUNDIDADE_PONTAS = 8.0     # ... menos as pontas da planta (o primeiro e o último sólido na direção medida), que
#                               entram até esta profundidade (OBRA-1 010: a cadeia de baixo começa no P14, a 7,6 m)
FRACAO_VISTA = 0.75           # o pilar entra na cadeia externa se pelo menos esta fração da largura se vê (D-1484)
PERTO_DO_PILAR = 0.40         # m: degrau de viga mais perto que isso de uma face de pilar não entra (D-1484)
MEDIDA_MINIMA = 0.01          # m: «distância mínima para cotagem» do TQS: pontos mais perto que isso viram um
SOLIDO_AO_LONGO_MM = 18.0     # mm de papel: trecho sólido mais comprido que isso na linha interna é uma viga deitada
#                               ao longo da linha (a linha corta a cadeia ali em vez de medir o comprimento da viga)
MARGEM_PAINEL = 0.18          # fração da altura do painel livre de cada lado da linha interna
MARGEM_PAINEL_MM = 4.0        # e no mínimo isto, em mm de papel, das faces do painel
SEPARACAO_MM = 6.0            # mm de papel entre duas linhas internas paralelas
PAINEL_MINIMO_MM = 9.0        # mm de papel: painel mais estreito que isso (folga entre vigas duplas) não pede linha
PASSO_CANDIDATO_MM = 1.0      # mm de papel entre as posições testadas para cada linha interna
PESO_TEXTO = 0.6              # painéis que um texto atravessado «custa» na escolha da linha interna
ALVO_PAINEL = 1 / 3           # posição preferida da linha no painel (das entregas: entre 1/4 e 1/2)

# Títulos (medidos no DXF da folha, 1:50, 10/12/2026): pilar = nome com 3,2 mm e seção com 2,4 mm logo abaixo, a partir
# do ponto do título para a direita e para baixo; viga = nome e seção na mesma linha, 3,2 mm, a partir do ponto
# (encostados na face do lado de fora); laje = 3 linhas centradas.
ALTURA_TITULO_MM = 3.2
ALTURA_DIMENSAO_MM = 2.4
ALTURA_COTA_MM = 2.0          # cota da fôrma (estilos_cota.FORMA)


@dataclass(frozen=True)
class PontoMedido:
    c: float                  # coordenada na direção medida
    ponto: tuple[float, float]
    ancora: str = ""


def _poly(anel):
    from shapely.geometry import Polygon
    try:
        p = Polygon(anel)
        if not p.is_valid:
            p = p.buffer(0)
        return p if not p.is_empty and p.area > 1e-8 else None
    except (ValueError, TypeError):
        return None


def solidos(figuras):
    """[(tipo, elemento_id, polígono, anel)] dos pilares, vigas e muros do pavimento."""
    saida = []
    for f in figuras:
        if f.camada != "ativo" or f.tipo not in ("Pilar", "Viga", "Muro") or not f.contornos:
            continue
        for anel in f.contornos:
            p = _poly(anel)
            if p is not None:
                saida.append((f.tipo, f.elemento_id, p, tuple((float(x), float(y)) for x, y in anel)))
    return saida


def com_bordas(sol, figuras):
    """Os sólidos e as lajes do pavimento: a laje que passa da face das vigas (balanço, beiral) entra na cadeia externa
    pelas pontas e degraus dela (TQS: «71» do beiral na Cobertura da OBRA-1), mas não esconde pilar nenhum."""
    saida = list(sol)
    for f in figuras:
        if f.camada == "ativo" and f.tipo == "Laje" and f.contornos:
            p = _poly(f.contornos[0])
            if p is not None:
                saida.append(("Laje", f.elemento_id, p, tuple((float(x), float(y)) for x, y in f.contornos[0])))
    return saida


def caixas_de_texto(figuras, m: float):
    """Retângulos (shapely) que os títulos de pilares, vigas e lajes ocupam na planta (`m` = metros por mm de papel)."""
    from shapely.affinity import rotate
    from shapely.geometry import box
    from estructo.desenho.cotas import largura_do_texto_mm
    saida = []
    for f in figuras:
        if f.camada != "ativo" or not f.titulo or f.tipo not in ("Pilar", "Viga", "Laje"):
            continue
        x, y = f.posicao_rotulo
        if f.tipo == "Pilar":
            w = max(largura_do_texto_mm(f.titulo, ALTURA_TITULO_MM),
                    largura_do_texto_mm(f.dimensao or "", ALTURA_DIMENSAO_MM)) * m
            r = box(x - 0.5 * m, y - 8.5 * m, x + w + 1.0 * m, y - 0.5 * m)
        elif f.tipo == "Viga":
            w = (largura_do_texto_mm(f.titulo, ALTURA_TITULO_MM) + 2.0
                 + largura_do_texto_mm(f.dimensao or "", ALTURA_DIMENSAO_MM)) * m
            if f.ancora_rotulo == "centro":
                x0 = x - w / 2
            elif f.ancora_rotulo == "fim":
                x0 = x - w
            else:
                x0 = x
            r = box(x0 - 0.5 * m, y, x0 + w + 0.5 * m, y + 4.5 * m)
            if abs(f.angulo_rotulo) > 1e-6:
                r = rotate(r, f.angulo_rotulo, origin=(x, y))
        else:
            w = max(largura_do_texto_mm(f.titulo, ALTURA_TITULO_MM), 14.0) * m
            r = box(x - w / 2 - 1 * m, y - 9 * m, x + w / 2 + 1 * m, y + 5 * m)
            # a marca de nível da laje: a gravada, ou a automática 9 mm abaixo do título (planta.MARCA_NIVEL_ABAIXO_MM);
            # símbolo no ponto e o nível à direita, em cima do traço («+3,45 m», ~18 mm)
            if f.tipo == "Laje" and getattr(f, "nivel", None) is not None:
                marcas = f.marcas_nivel if getattr(f, "marcas_nivel", None) is not None else ((x, y - 9 * m),)
                for mx, my in marcas:
                    saida.append(box(mx - 2.5 * m, my - 2.5 * m, mx + 20 * m, my + 4 * m))
        saida.append(r)
    return saida


# --- R2: cadeia externa de um lado ------------------------------------------------------------------------------------
def _ancora_no(mapa, ponto, ident=None, tol=1e-3):
    """A âncora de vértice (pilar «|n4v0», faixa de viga «|n2f0v1») que está em `ponto`, a do elemento `ident` antes."""
    achadas = []
    for a, q in mapa.items():
        cauda = a.rsplit("|", 1)[-1]
        if not cauda.startswith("n") or "v" not in cauda or "h" in cauda:
            continue
        if max(abs(q[0] - ponto[0]), abs(q[1] - ponto[1])) <= tol:
            achadas.append((0 if ident is not None and a.startswith(ident + "|") else 1, a))
    return min(achadas)[1] if achadas else ""


def envoltoria(sol, k: int, outro: int, sinal: int, mapa=None, degrau: float = DEGRAU_MINIMO,
               profundidade: float = PROFUNDIDADE_MAXIMA,
               profundidade_pontas: float = PROFUNDIDADE_PONTAS) -> list[PontoMedido]:
    """Os pontos da cadeia externa vista do lado `sinal` (−1: de baixo/da esquerda; +1: de cima/da direita) na
    direção `outro`, medindo em `k`. Ordenados por k."""
    from shapely.geometry import box
    if not sol:
        return []
    mapa = mapa or {}
    cortes = sorted({round(q[k], 6) for _t, _i, _p, anel in sol for q in anel})
    big = 1e6
    faixas = []         # (a, b, extremo, indice do sólido) por faixa elementar
    extremos = []       # todos os (extremo, índice) de cada faixa
    for a, b in zip(cortes, cortes[1:]):
        if b - a < TOL:
            continue
        tira = box(a, -big, b, big) if k == 0 else box(-big, a, big, b)
        melhor = None
        todos = []
        for j, (_t, _i, p, _anel) in enumerate(sol):
            if not p.intersects(tira):
                continue
            g = p.intersection(tira)
            if g.is_empty or g.area <= 1e-9:
                continue
            x0, y0, x1, y1 = g.bounds
            ext = (y0 if outro == 1 else x0) if sinal < 0 else (y1 if outro == 1 else x1)
            todos.append((ext, j))
            if melhor is None or sinal * (ext - melhor[0]) > 0:
                melhor = (ext, j)
        faixas.append((a, b, None if melhor is None else melhor[0], None if melhor is None else melhor[1]))
        extremos.append(todos)
    valores = [e for _a, _b, e, _j in faixas if e is not None]
    if not valores:
        return []
    mais_fora = min(valores) if sinal < 0 else max(valores)
    cheias = [i for i, f in enumerate(faixas) if f[2] is not None]
    pontas = {cheias[0], cheias[-1]}
    faixas = [(a, b, e, j) if e is not None and abs(e - mais_fora) <= (
        profundidade_pontas if i in pontas else profundidade) else (a, b, None, None)
        for i, (a, b, e, j) in enumerate(faixas)]
    pontos: dict[float, PontoMedido] = {}
    de_pilar: set[float] = set()

    def por(c, ext, ident, pilar=False):
        q = (c, ext) if k == 0 else (ext, c)
        chave = round(c, 4)
        if chave not in pontos:
            pontos[chave] = PontoMedido(c, q, _ancora_no(mapa, q, ident))
        if pilar:
            de_pilar.add(chave)

    # pilares vistos: o extremo dele é o extremo da envoltória em alguma faixa que ele cobre
    for j, (t, ident, p, anel) in enumerate(sol):
        if t != "Pilar":
            continue
        lo, hi = min(q[k] for q in anel), max(q[k] for q in anel)
        ext_p = min(q[outro] for q in anel) if sinal < 0 else max(q[outro] for q in anel)
        # visto onde nenhum outro sólido passa à frente da face mais de fora dele (pilar redondo dentro da viga se
        # vê inteiro, embora a curva fique atrás da face da viga nas bordas)
        visto = sum(b - a for (a, b, e, _j), todos in zip(faixas, extremos)
                    if e is not None and a >= lo - TOL and b <= hi + TOL and abs(ext_p - mais_fora) <= profundidade
                    and not any(jj != j and sol[jj][0] != "Laje" and sinal * (x - ext_p) > TOL_FACE for x, jj in todos))
        if visto >= FRACAO_VISTA * (hi - lo):
            for c in (lo, hi):
                vs = [q for q in anel if abs(q[k] - c) <= TOL]
                q = min(vs, key=lambda q: sinal * -q[outro])
                por(c, q[outro], ident, True)
    # degraus do contorno e pontas; onde a envoltória some (nada visto ou fundo demais) a cadeia segue direto até o
    # próximo ponto visto, sem marcar a borda do trecho (OBRA-1 010: «266» da ponta esquerda ao P15)
    cheias = [f for f in faixas if f[2] is not None]
    if cheias:
        a, _b, e, j = cheias[0]
        por(a, e, sol[j][1])
        _a, b, e, j = cheias[-1]
        por(b, e, sol[j][1])
    anterior = None
    for a, b, e, j in faixas:
        if e is not None and anterior is not None and anterior[2] is not None and abs(e - anterior[2]) > degrau:
            # o ponto fica no sólido mais de fora dos dois
            if sinal * (e - anterior[2]) > 0:
                por(a, e, sol[j][1])
            else:
                por(a, anterior[2], sol[anterior[3]][1])
        anterior = (a, b, e, j)
    # D-1484: a face do pilar manda; degrau de viga a menos de `PERTO_DO_PILAR` de uma face de pilar sai (o TQS
    # cota «245» da face do P2 à do P9, sem o degrau da V5 a 16 cm do P9), menos as pontas da cadeia
    ordem = sorted(pontos)

    def frente(c):
        return sinal * pontos[c].ponto[outro]
    # D-1488: degrau bem à frente da face de pilar mais perto dele (mais que `RECUO_MINIMO` para fora) é quem fica: a
    # face do pilar recuado cede (OBRA-1 Térreo, entrega: «296 31 443», a face direita do P29, 2 m atrás e a 17 cm do
    # BC2, sai). Degrau no mesmo alinhamento ou atrás continua cedendo ao pilar (D-1484).
    vistos, ganhou = [], []         # degraus a menos de 5 cm um do outro são um só (viga e pilar redondo na ponta)
    for c in ordem:
        if c not in pontos or c in (ordem[0], ordem[-1]) or any(abs(c - v) < TRECHO_EIXO_MINIMO for v in vistos):
            continue
        vistos.append(c)
        perto = [d for d in ordem if d in de_pilar and d in pontos and d != c and abs(c - d) < PERTO_DO_PILAR]
        if perto:
            d = min(perto, key=lambda d: abs(c - d))
            if frente(c) - frente(d) > RECUO_MINIMO and not any(abs(d - x) < abs(c - d) for x in ordem
                                                         if x != d and x in pontos and frente(x) >= frente(d) - TOL
                                                         and min(c, d) < x < max(c, d)):
                de_pilar.discard(d)
                del pontos[d]
                ganhou.append(c)
    ordem = sorted(pontos)
    pil = [c for c in ordem if c in de_pilar]
    saida = []
    for i, c in enumerate(ordem):
        ponta = i in (0, len(ordem) - 1)
        if c not in de_pilar and not ponta and not any(abs(c - g) < TRECHO_EIXO_MINIMO for g in ganhou) \
                and any(abs(c - d) < PERTO_DO_PILAR for d in pil):
            continue
        # pontos a menos de 1 cm viram um; e degrau a menos de 5 cm de outro ponto que não é de pilar também (OBRA-10
        # Superior: «11,4 4,7» entre dois degraus de viga), menos entre duas faces de pilar
        junto = MEDIDA_MINIMA if (c in de_pilar and saida and saida[-1][0] in de_pilar) else TRECHO_EIXO_MINIMO
        if saida and c - saida[-1][0] < junto:
            if c in de_pilar and saida[-1][0] not in de_pilar:
                saida[-1] = (c, pontos[c])
            continue
        saida.append((c, pontos[c]))
    # ponta de viga a menos de um degrau mínimo da face de pilar vizinha: a cadeia termina no pilar (TQS: «270 19»
    # até o topo do P4, sem os 3 cm da V2)
    for i, j in ((0, 1), (-1, -2)):
        if len(saida) > 2 and saida[i][0] not in de_pilar and saida[j][0] in de_pilar \
                and abs(saida[i][0] - saida[j][0]) < degrau:
            saida.pop(i)
    return [p for _c, p in saida]


def extremo_dos_titulos(caixas, sinal: int, outro: int, base: float) -> float:
    """O extremo, do lado `sinal`, dos títulos que passam da planta (a 1ª linha externa fica além deles)."""
    ext = base
    for r in caixas:
        x0, y0, x1, y1 = r.bounds
        v = (y0 if outro == 1 else x0) if sinal < 0 else (y1 if outro == 1 else x1)
        if sinal * (v - ext) > 0:
            ext = v
    return ext


# --- R7: cadeias internas corridas ------------------------------------------------------------------------------------
def paineis(sol, figuras, m: float):
    """Os painéis da planta: os vazios fechados por pilares, vigas e muros e as lajes (menos os sólidos), cada um
    como (polígono, caixa). Sem os estreitos demais (folga entre vigas duplas)."""
    from shapely.ops import unary_union
    from shapely.geometry import Polygon
    if not sol:
        return [], None
    uniao = unary_union([p for _t, _i, p, _a in sol])
    # as figuras das vigas param na face do apoio com folgas de décimos de mm: fechadas com 5 mm para achar os vazios
    fechada = unary_union([p.buffer(FOLGA_FECHAR) for _t, _i, p, _a in sol])
    pecas = []
    for g in getattr(fechada, "geoms", [fechada]):
        for anel in getattr(g, "interiors", ()):
            pecas.append(Polygon(anel))
    for f in figuras:
        if f.camada == "ativo" and f.tipo == "Laje" and f.contornos:
            p = _poly(f.contornos[0])
            if p is not None:
                resto = p.difference(uniao)
                pecas += [g for g in getattr(resto, "geoms", [resto]) if g.area > 1e-6]
    saida = []
    for p in pecas:
        x0, y0, x1, y1 = p.bounds
        if min(x1 - x0, y1 - y0) < PAINEL_MINIMO_MM * m:
            continue
        # painel repetido (a laje que é o próprio vazio): fica o primeiro
        if any(abs(q.area - p.area) < 1e-4 and q.symmetric_difference(p).area < 1e-3 for q, _b in saida):
            continue
        saida.append((p, (x0, y0, x1, y1)))
    interior = unary_union([p for p, _b in saida]) if saida else None
    return saida, (uniao, interior)


def _intervalos_solidos(uniao, k: int, pos: float, lo: float, hi: float):
    """Os trechos (a, b) da linha `outro = pos`, de lo a hi, dentro dos sólidos."""
    from shapely.geometry import LineString
    linha = LineString([(lo, pos), (hi, pos)] if k == 0 else [(pos, lo), (pos, hi)])
    g = uniao.intersection(linha)
    trechos = []
    for s in getattr(g, "geoms", [g]):
        if s.is_empty or s.geom_type not in ("LineString", "LinearRing"):
            continue
        cs = [c[k] for c in s.coords]
        trechos.append((min(cs), max(cs)))
    trechos.sort()
    juntos = []
    for a, b in trechos:
        if juntos and a - juntos[-1][1] <= MEDIDA_MINIMA:
            juntos[-1] = (juntos[-1][0], max(b, juntos[-1][1]))
        else:
            juntos.append((a, b))
    return juntos


def _corridas(uniao, interior, k: int, pos: float, lo: float, hi: float, m: float):
    """As cadeias da linha `pos`: listas de coordenadas (faces cortadas), cada uma de uma face de sólido até outra,
    com os vãos entre elas dentro de painéis (vão por fora da planta ou sólido deitado ao longo da linha cortam a
    cadeia)."""
    from shapely.geometry import Point
    trechos = _intervalos_solidos(uniao, k, pos, lo, hi)
    # sólido inclinado (viga em diagonal): a face cortada anda com a linha e a medida até ela é um número qualquer
    # («27,2 51,4» na viga inclinada da OBRA-9); a viga inclinada se cota pelas pontas, não pelo meio, então ele
    # corta a cadeia como o sólido deitado ao longo da linha (D-1487)
    perto = _intervalos_solidos(uniao, k, pos + PASSO_INCLINACAO, lo, hi)

    def inclinado(a, b):
        for x in (a, b):
            viz = [c for t in perto for c in t if abs(c - x) <= 20 * PASSO_INCLINACAO]
            if viz and min(abs(c - x) for c in viz) > INCLINACAO_MINIMA * PASSO_INCLINACAO:
                return True
        return False
    corridas, atual = [], []
    for i, (a, b) in enumerate(trechos):
        deitado = b - a > SOLIDO_AO_LONGO_MM * m or inclinado(a, b)
        if deitado:
            if len(atual) >= 3:
                corridas.append(atual)
            atual = []
            continue
        if atual:
            meio = (atual[-1] + a) / 2
            q = (meio, pos) if k == 0 else (pos, meio)
            if interior is None or not interior.contains(Point(q)):
                if len(atual) >= 3:
                    corridas.append(atual)
                atual = []
        if not atual:
            atual = [a, b]
        else:
            atual += [a, b]
    if len(atual) >= 3:
        corridas.append(atual)
    return corridas


def cadeias_internas(sol, figuras, k: int, outro: int, m: float, caixas=(), proibidas=(), divisao=None):
    """As linhas internas que medem em `k` (cadeias paralelas a k, em `outro` constante). Devolve [(pos, [coords])],
    na ordem de escolha. `proibidas`: posições (em `outro`) já usadas por outras linhas (a separação vale para elas).
    `divisao`: o `paineis(sol, figuras, m)` já feito."""
    import numpy as np
    import shapely
    from shapely.geometry import LineString, Point
    pns, uni = divisao or paineis(sol, figuras, m)
    if not pns:
        return []
    uniao, interior = uni
    gx0, gy0, gx1, gy1 = uniao.bounds
    lo, hi = ((gx0, gx1) if k == 0 else (gy0, gy1))
    lo, hi = lo - 1.0, hi + 1.0
    faixas = []
    for p, bb in pns:
        a, b = (bb[1], bb[3]) if outro == 1 else (bb[0], bb[2])
        mg = max(MARGEM_PAINEL * (b - a), MARGEM_PAINEL_MM * m)
        if b - a - 2 * mg <= 0:
            mg = (b - a) / 3
        faixas.append((a + mg, b - mg, a, b))
    faltam = set(range(len(pns)))
    escolhidas = []
    medidos: set[tuple[int, int]] = set()          # trechos já cotados (mm), para não repetir (TQS: «eliminar projeções
    #                                                de cotas repetidas»)
    # o texto da cota fica ao lado da linha: os títulos a menos de ~3 mm dela também atrapalham
    caixas_texto = np.array(list(caixas), dtype=object)
    caixas = np.array([r.buffer(3.0 * m) for r in caixas], dtype=object)
    usadas = list(proibidas)
    passo = PASSO_CANDIDATO_MM * m
    candidatos = sorted({round(fa + i * passo, 4) for fa, fb, _a, _b in faixas
                         for i in range(int((fb - fa) / passo) + 1)})

    # GD.23 (22/12/2026): cada candidato volta a cada linha escolhida; o que só depende da posição é contado uma vez
    memo, atravessados = {}, {}
    # GD.32 (24/12/2026): quais painéis cada candidato atravessa, contados de uma vez
    pares = [(i, pos) for i, (fa, fb, _a, _b) in enumerate(faixas) for pos in candidatos if fa - TOL <= pos <= fb + TOL]
    linhas = shapely.linestrings([[(lo, pos), (hi, pos)] if k == 0 else [(pos, lo), (pos, hi)] for _i, pos in pares])
    dentro = shapely.length(shapely.intersection(np.array([pns[i][0] for i, _pos in pares], dtype=object), linhas))
    cruzados = {par for par, comprimento in zip(pares, dentro) if comprimento > PAINEL_MINIMO_MM * m}

    def titulos_na_linha(pos) -> int:
        if pos not in atravessados:
            linha = LineString([(lo, pos), (hi, pos)] if k == 0 else [(pos, lo), (pos, hi)])
            tocados = caixas[shapely.intersects(caixas, linha)] if len(caixas) else caixas
            atravessados[pos] = int((shapely.length(shapely.intersection(tocados, linha)) > 0).sum()) if len(
                tocados) else 0
        return atravessados[pos]

    def choques(pos, novos):
        """Quantos textos da cadeia que a linha `pos` daria nos painéis `novos` caem sobre um título."""
        if pos not in memo:
            segs = []
            for c in _corridas(uniao, interior, k, pos, lo, hi, m):
                for c1, c2 in zip(c, c[1:]):
                    r = _caixa_do_texto(c1, c2, pos, k, m)
                    meio = (c1 + c2) / 2
                    q = Point((meio, pos) if k == 0 else (pos, meio))
                    dono = next((j for j, (pp, _b) in enumerate(pns) if pp.contains(q)), None)
                    segs.append((dono, c1, c2, bool(shapely.intersects(caixas_texto, r).any())
                                 if len(caixas_texto) else False))
            memo[pos] = segs
        segs = memo[pos]
        faixa = [(c1, c2) for dono, c1, c2, _h in segs if dono in novos]
        if not faixa:
            return 0
        a, b = min(f[0] for f in faixa), max(f[1] for f in faixa)
        return sum(1 for _d, c1, c2, h in segs if h and c1 >= a - 0.5 and c2 <= b + 0.5)

    while faltam:
        possiveis = []
        for pos in candidatos:
            if any(abs(pos - u) < SEPARACAO_MM * m for u in usadas):
                continue
            novos = [i for i in faltam if (i, pos) in cruzados]
            if not novos:
                continue
            # perto de 1/3 dos painéis novos (das entregas)
            desvio = sum(abs((pos - faixas[i][2]) / max(faixas[i][3] - faixas[i][2], TOL) - ALVO_PAINEL)
                         for i in novos) / len(novos)
            possiveis.append((len(novos), -desvio, pos, novos))
        # GD.32: os textos só tiram pontos: da maior nota sem eles para a menor, e o que nem assim alcança a melhor não
        # precisa dos textos contados (OBRA-7, garagem: era metade do tempo da cotagem). No empate, a menor posição
        possiveis.sort(key=lambda x: (-x[0], -x[1], x[2]))
        melhor = None
        for quantos, perto, pos, novos in possiveis:
            if melhor is not None and (quantos, perto) < melhor[0]:
                break
            # cada título atravessado pesa mais que meio painel: melhor uma linha a mais que um texto sobre outro
            textos = titulos_na_linha(pos)
            if melhor is not None and (quantos - PESO_TEXTO * textos, perto) < melhor[0]:
                continue
            textos += 2 * choques(pos, set(novos))      # texto da cota em cima de um título pesa mais
            nota = (quantos - PESO_TEXTO * textos, perto)
            if melhor is None or nota > melhor[0] or (nota == melhor[0] and pos < melhor[1]):
                melhor = (nota, pos, novos)
        if melhor is None:
            break
        _nota, pos, novos = melhor
        corridas = [c for c in _corridas(uniao, interior, k, pos, lo, hi, m)]
        # só o pedaço de cada corrida que atravessa painéis novos (da face antes do primeiro à face depois do último):
        # o resto da linha já foi cotado por outra (OBRA-3: linhas de cima a baixo da planta repetiam os mesmos vãos)
        uteis = []
        for c in corridas:
            novos_vaos = []
            for i in range(1, len(c) - 1, 2):
                meio = (c[i] + c[i + 1]) / 2
                q = Point((meio, pos) if k == 0 else (pos, meio))
                if any(pns[j][0].contains(q) for j in novos):
                    novos_vaos.append(i)
            if novos_vaos:
                uteis.append(c[novos_vaos[0] - 1:novos_vaos[-1] + 3])
        for i in novos:
            faltam.discard(i)
        # painéis que a linha também atravessa ficam atendidos
        for i in list(faltam):
            if (i, pos) in cruzados:
                faltam.discard(i)
        usadas.append(pos)
        novas = []
        for c in uteis:
            trechos = [(c[i], c[i + 1]) for i in range(len(c) - 1)]
            chaves = [(round(a * 100), round(b * 100)) for a, b in trechos]
            if all(ch in medidos for ch in chaves):
                continue                    # a cadeia inteira já está cotada em outra linha
            medidos.update(chaves)
            novas.append(c)
        if novas:
            escolhidas.append((pos, novas))
    return escolhidas


def _caixa_do_texto(c1, c2, pos, k, m):
    """O retângulo do texto da cota de c1 a c2 na linha `pos`: no meio, dos dois lados da linha."""
    from shapely.geometry import box
    from estructo.desenho.cotas import largura_do_texto_mm
    texto = f"{round((c2 - c1) * 100, 1):g}"
    w = (largura_do_texto_mm(texto, ALTURA_COTA_MM) + 1.0) * m
    meio, h = (c1 + c2) / 2, (ALTURA_COTA_MM + 1.5) * m
    return (box(meio - w / 2, pos - h, meio + w / 2, pos + h) if k == 0
            else box(pos - h, meio - w / 2, pos + h, meio + w / 2))


def caixas_das_cotas(internas, k: int, m: float):
    """Os retângulos que os textos das cadeias `internas` (as de `cadeias_internas`) ocupam: no meio de cada trecho,
    dos dois lados da linha (o desenho põe o texto de um lado ou, se não cabe, ao lado)."""
    from shapely.geometry import box
    from estructo.desenho.cotas import largura_do_texto_mm
    saida = []
    for pos, corridas in internas:
        for cs in corridas:
            for c1, c2 in zip(cs, cs[1:]):
                texto = f"{round((c2 - c1) * 100, 1):g}"
                w = (largura_do_texto_mm(texto, ALTURA_COTA_MM) + 1.0) * m
                meio, h = (c1 + c2) / 2, (ALTURA_COTA_MM + 1.5) * m
                saida.append(box(meio - w / 2, pos - h, meio + w / 2, pos + h) if k == 0
                             else box(pos - h, meio - w / 2, pos + h, meio + w / 2))
    return saida


# --- R8: todo pilar localizado nas duas direções -----------------------------------------------------------------------
AFASTAMENTO_PILAR_MM = (3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 12.0, 15.0)   # mm de papel da face do pilar às posições testadas da linha
PASSO_INCLINACAO = 0.005       # m: a linha ao lado para ver se a face cortada é inclinada (D-1487)
INCLINACAO_MINIMA = 0.05       # 1:20; face mais inclinada que isso é de sólido em diagonal
RECUO_MINIMO = 1.0             # m: face de pilar recuada mais que isso cede ao degrau da frente perto dela (D-1488)
TRECHO_EIXO_MINIMO = 0.05    # m: eixo mais perto que isso da face do pilar excêntrico não entra na cadeia das faces
TRECHO_MIUDO = 0.15          # m: trecho menor que isso aperta o texto; a cadeia do pilar evita
VIZINHA_MINIMA = 0.03        # m: face vizinha mais perto que isso do pilar (viga desalinhada 1 cm) não prende a cadeia
ALCANCE_FORA = 3.0            # m: linha por fora da planta prende-se a uma coordenada cotada até esta distância do pilar


def _miudas(cs):
    """Quantos trechos da cadeia são miúdos (menos de TRECHO_MIUDO): texto apertado junto ao pilar."""
    return sum(1 for a, b in zip(cs, cs[1:]) if b - a < TRECHO_MIUDO)


def _medido(c, medidos):
    return any(abs(c - v) <= MEDIDA_MINIMA for v in medidos)


def cadeias_dos_pilares(sol, figuras, k: int, outro: int, m: float, medidos, caixas=(), linhas=(), divisao=None):
    """R8 (CA.1, D-1485): o pilar que nenhuma cadeia de `k` localiza (as duas faces dele em `k` fora de toda cadeia, as
    externas e as internas) ganha uma cadeia curta ao lado dele, dentro do painel vizinho: das faces já cotadas mais
    próximas (ou das faces dos sólidos que a linha corta) até as faces do pilar, projetadas na linha. As entregas
    fazem isso com as cadeias «25 39» e «35 14» ao lado dos pilares no meio das vigas (OBRA-1, folha 010).
    Devolve [(pos, [coords])]; `medidos` (coordenadas em `k` já cotadas) cresce com as cadeias novas."""
    from shapely import STRtree
    from shapely.geometry import LineString, Point, Polygon
    from shapely.ops import unary_union
    if not sol:
        return []
    _pns, uni = divisao or paineis(sol, figuras, m)
    if uni is None or uni[1] is None:            # planta sem painel nenhum (topo da fundação): só por fora
        uni = (unary_union([p for _t, _i, p, _a in sol]), Polygon())
    uniao, interior = uni
    gx0, gy0, gx1, gy1 = uniao.bounds
    lo, hi = ((gx0, gx1) if k == 0 else (gy0, gy1))
    lo, hi = lo - 1.0, hi + 1.0
    caixas = STRtree([r.buffer(1.0 * m) for r in caixas])          # GD.32: só os títulos perto de cada texto
    medidos = medidos if isinstance(medidos, set) else set(medidos)
    pilares = sorted((p.bounds, i) for t, i, p, _a in sol if t == "Pilar")
    saida = []
    for bb, _ident in pilares:
        f1, f2 = (bb[0], bb[2]) if k == 0 else (bb[1], bb[3])
        o1, o2 = (bb[1], bb[3]) if k == 0 else (bb[0], bb[2])
        if _medido(f1, medidos) and _medido(f2, medidos):
            continue
        melhor = None
        for d in AFASTAMENTO_PILAR_MM:
            for pos in (o2 + d * m, o1 - d * m):
                meio = (f1 + f2) / 2
                q = Point((meio, pos) if k == 0 else (pos, meio))
                if uniao.contains(q):
                    continue                    # a linha passa no painel vizinho (ou por fora), fora dos sólidos
                if interior.contains(q):
                    corrida = next((c for c in _corridas(uniao, interior, k, pos, lo, hi, m)
                                    if c[0] - TOL <= f1 and f2 <= c[-1] + TOL), None)
                    faces = sorted({*(corrida or ()), f1, f2})
                else:                           # por fora da planta: presa à coordenada cotada mais próxima
                    faces = sorted({f1, f2, *(v for v in medidos if f1 - ALCANCE_FORA <= v <= f2 + ALCANCE_FORA)})
                    d += 100                    # só se não há painel vizinho
                # com uma face já cotada, basta a largura do pilar (TQS: «14», «30»); sem nenhuma, a face vizinha
                # mais perto (a do sólido cortado, ou o ponto já cotado) prende o pilar: «25 39», «35 14»
                # face a menos de TRECHO_MIUDO do pilar (viga ou degrau quase alinhado) não prende: o texto apertaria
                antes = [c for c in faces if c < f1 - TRECHO_MIUDO]
                depois = [c for c in faces if c > f2 + TRECHO_MIUDO]
                if _medido(f1, medidos) or _medido(f2, medidos):
                    cs, presa = [f1, f2], True
                else:
                    # de cada lado, até a primeira face já cotada (a cadeia fica presa ao resto); sem nenhuma, só a
                    # vizinha mais perto
                    opcoes = []
                    for lado in (antes[::-1], depois):
                        ate = next((i for i, c in enumerate(lado) if _medido(c, medidos)), None)
                        pedaco = lado[:ate + 1] if ate is not None else lado[:1]
                        if pedaco:
                            opcoes.append((ate is not None, sorted({*pedaco, f1, f2})))
                    if not opcoes:
                        continue                    # nada a que prender a cadeia
                    presa, cs = min(opcoes, key=lambda o: (not o[0], _miudas(o[1]), o[1][-1] - o[1][0]))
                linha = LineString([(cs[0], pos), (cs[-1], pos)] if k == 0 else [(pos, cs[0]), (pos, cs[-1])])
                textos = len(caixas.query(linha, "intersects"))
                textos += 2 * sum(1 for c1, c2 in zip(cs, cs[1:]) if _sem_lugar(c1, c2, pos, k, m, caixas))
                # presa ao resto, sem texto atravessado, sem trecho miúdo, a mais curta, a mais perto
                nota = (not presa, textos, _miudas(cs), round(cs[-1] - cs[0]), d)
                if melhor is None or nota < melhor[0]:
                    melhor = (nota, pos, cs)
        if melhor is None:
            continue
        _n, pos, cs = melhor
        cs = [c for i, c in enumerate(cs) if i == 0 or c - cs[i - 1] >= VIZINHA_MINIMA]
        if len(cs) < 2:
            continue
        medidos.update(cs)
        # na mesma linha de outra cadeia de pilar e encostada nela: uma cadeia só
        junta = next((j for j, (p2, (c2,)) in enumerate(saida)
                      if abs(p2 - pos) <= TOL and cs[0] <= c2[-1] + TOL and c2[0] <= cs[-1] + TOL), None)
        if junta is None:
            saida.append((pos, [cs]))
        else:
            c2 = sorted({*saida[junta][1][0], *cs})
            saida[junta] = (pos, [[c for i, c in enumerate(c2) if i == 0 or c - c2[i - 1] >= VIZINHA_MINIMA]])
    saida += _fileiras(pilares, k, m, medidos, [*linhas, *((p2, c2[0], c2[-1]) for p2, (c2,) in saida)], caixas)
    return saida


def _toca(texto, caixas) -> bool:
    """O retângulo `texto` toca algum dos títulos da árvore (`STRtree`) `caixas`."""
    return len(caixas.query(texto, "intersects")) > 0


def _sem_lugar(c1, c2, pos, k: int, m: float, caixas) -> bool:
    """O número do trecho c1–c2 na linha `pos` cai sobre um título: no meio, se cabe entre as chamadas; se não cabe,
    nas duas posições por fora, logo depois das pontas (para onde `deslocamento_livre` o levaria)."""
    from estructo.desenho.cotas import largura_do_texto_mm
    w = (largura_do_texto_mm(f"{round((c2 - c1) * 100, 1):g}", ALTURA_COTA_MM) + 0.6) * m
    if w <= c2 - c1:
        return _toca(_caixa_do_texto(c1, c2, pos, k, m), caixas)
    fora = (c2 - c1) / 2 + w / 2 + 1.0 * m
    return all(_toca(caixa_do_numero(c1, c2, pos, k, m, s * fora), caixas) for s in (1, -1))


def _fileiras(pilares, k: int, m: float, medidos, linhas, caixas):
    """Os pilares que ainda ficaram sem cota (soltos, sem painel nem coordenada cotada perto, como no topo da
    fundação): uma cadeia pela fileira deles, ao lado, com as faces de todos os pilares alinhados (os que encostam na
    faixa do pilar) e presa à coordenada já cotada mais perto, como a locação dos pilares das entregas."""
    saida = []
    for bb, _i in pilares:
        f1, f2 = (bb[0], bb[2]) if k == 0 else (bb[1], bb[3])
        if _medido(f1, medidos) and _medido(f2, medidos):
            continue
        o1, o2 = (bb[1], bb[3]) if k == 0 else (bb[0], bb[2])
        fila = [b2 for b2, _j in pilares
                if (b2[1] if k == 0 else b2[0]) < o2 - TOL and (b2[3] if k == 0 else b2[2]) > o1 + TOL]
        faces = sorted({c for b2 in fila for c in ((b2[0], b2[2]) if k == 0 else (b2[1], b2[3]))})
        if not any(_medido(c, medidos) for c in faces) and medidos:
            perto = min(medidos, key=lambda v: min(abs(v - f1), abs(v - f2)))
            faces = sorted({*faces, perto})
        cs = [c for j, c in enumerate(faces) if j == 0 or c - faces[j - 1] >= VIZINHA_MINIMA]
        if len(cs) < 2:
            continue
        base = max((b2[3] if k == 0 else b2[2]) for b2 in fila)
        # longe das linhas de cota de pilar que já correm ali (OBRA-7 Telhado: duas linhas a 1 mm, números um
        # sobre o outro; OBRA-7 topo da fundação: fileira sobre a cadeia externa) e, entre as posições testadas, a
        # primeira sem número sobre título (OBRA-8 1º Lazer)
        linhas = list(linhas)

        def livre(pos):
            return not any(abs(pos - p2) < SEPARACAO_MM * m and a2 < cs[-1] and cs[0] < b2 for p2, a2, b2 in linhas)

        def toca(pos):
            return sum(1 for c1, c2 in zip(cs, cs[1:]) if _toca(_caixa_do_texto(c1, c2, pos, k, m), caixas))
        livres = [base + d * m for d in AFASTAMENTO_PILAR_MM[1:] if livre(base + d * m)]
        if not livres:
            pos = base + AFASTAMENTO_PILAR_MM[1] * m
            while not livre(pos):
                pos += SEPARACAO_MM * m
            livres = [pos]
        pos = min(livres, key=lambda p: (toca(p), p - base))
        linhas.append((pos, cs[0], cs[-1]))
        medidos.update(cs)
        saida.append((pos, [cs]))
    return saida


# --- R10: número da cota fora dos títulos e dos outros números (D-1486) ------------------------------------------------
PESO_LEVE = 0.1               # linha de cota da outra direção: cruzá-la pesa menos que tocar um título
PASSO_DESLOCAMENTO_MM = 1.0   # mm de papel entre as posições testadas do texto ao longo da linha


def caixa_do_numero(c1, c2, pos, k: int, m: float, deslocamento: float = 0.0):
    """O retângulo do número da cota de c1 a c2 na linha `pos` como o desenho o põe (estilo FORMA: 2 mm a 1 mm da
    linha, em cima; na vertical, à esquerda), com o meio deslocado de `deslocamento` ao longo da linha."""
    from shapely.geometry import box
    from estructo.desenho.cotas import largura_do_texto_mm
    texto = f"{round((c2 - c1) * 100, 1):g}"
    w = largura_do_texto_mm(texto, ALTURA_COTA_MM) * m
    meio = (c1 + c2) / 2 + deslocamento
    a, b = pos + 1.0 * m, pos + (1.0 + ALTURA_COTA_MM) * m
    return (box(meio - w / 2, a, meio + w / 2, b) if k == 0
            else box(2 * pos - b, meio - w / 2, 2 * pos - a, meio + w / 2))


def deslocamento_livre(c1, c2, pos, k: int, m: float, ocupadas, leves=()) -> float:
    """O deslocamento (m do modelo, ao longo da linha, a partir do meio) que tira o número da cota de cima de um título
    ou de outro número já posto, dentro das linhas de chamada (ou, sem lugar ali, logo depois de uma ponta, por fora);
    0 se no meio está livre; sem lugar livre, a posição de menor área coberta. A
    caixa escolhida entra em `ocupadas` (o número seguinte desvia dele)."""
    from estructo.desenho.cotas import largura_do_texto_mm
    texto = f"{round((c2 - c1) * 100, 1):g}"
    w = (largura_do_texto_mm(texto, ALTURA_COTA_MM) + 0.6) * m
    folga = (c2 - c1 - w) / 2
    escolhido = 0.0
    passo = PASSO_DESLOCAMENTO_MM * m
    opcoes = [0.0] + ([s * i * passo for i in range(1, int(folga / passo) + 1) for s in (1, -1)] if folga > 0 else [])
    # sem lugar entre as chamadas: o número logo depois de uma das pontas, por fora (cota apertada, como no CAD)
    fora = (c2 - c1) / 2 + w / 2 + 1.0 * m
    opcoes += [s * (fora + i * passo) for i in range(0, 4) for s in (1, -1)]
    # sem posição livre: a de menor área coberta. Cruzar a linha fina de outra cota cobre pouco e pesa menos que
    # ficar sobre um título ou outro número (OBRA-8 1º Lazer: «99,5» ficava no meio, sobre o título)
    melhor = None
    for d in opcoes:
        r = caixa_do_numero(c1, c2, pos, k, m, d)
        area = sum(r.intersection(o).area for o in ocupadas if r.intersects(o))
        area += sum(PESO_LEVE * r.intersection(o).area for o in leves if r.intersects(o))
        if area <= (0.2 * m) ** 2:
            melhor = (0.0, d)
            break
        if melhor is None or area < melhor[0] - 1e-12:
            melhor = (area, d)
    if melhor is not None:
        escolhido = melhor[1]
    ocupadas.append(caixa_do_numero(c1, c2, pos, k, m, escolhido))
    return round(escolhido, 4)

