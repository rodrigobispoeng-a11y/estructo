"""T.5N3: as posições do «Ferro Inteligente» do desenho do pilar do TQS viram a armação do pilar do Estructo. Sem Qt.

O desenho do pilar (``<edifício>\\PILAR\\<projeto><lance><nn>.DWG``, o lance em que o desenho começa e um número de ordem;
o pilar é o do título, «P101 Lances 3 - 4», T.7b; lido por `dwg_ferros`) tem a
elevação em escala própria, com o número de cada piso (0 = fundação, 1, 2...) escrito na linha do nível; o lance j vai
do piso j − 1 ao piso j (formato em docs/inventario/TQS-DWG-FERROS.md):
- reto (código 0): uma representação por lance, com o y do pé do lance; abaixo do primeiro pé é o arranque;
- poligonal (código 4): o estribo (4 vértices, retângulo) e o grampo (2 vértices) desenhados na seção de cada lance;
  o vão dos vértices é a medida externa (P1 20/50, c = 2,5: estribo 45 × 15, grampo 15);
- linha de distribuição (código 5): as faixas de estribos de cada lance, com o espaçamento.

Correspondência com `armacao.PosicaoPilar`: os números de posição e as quantidades por lance são os do TQS; o C= do
reto é o do TQS (reto + dobras); o do estribo e do grampo é o da tabela de ferros do TQS (D-4520), ou, sem ela, o
calculado pelo Estructo com as medidas do TQS (D-524). O piso j do TQS é a j-ésima instância do edifício do Estructo
(a importação do TQS cria uma por piso, na mesma ordem); o lance do Estructo que termina nela recebe as barras, o
estribo e o arranjo do lance j do TQS.
Grampo do código 3 no pilar (3 peças no topo do P1) ainda sem leitura conferida: fica fora, com aviso (D-525).
"""

from __future__ import annotations

import copy
import math
import re
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

from estructo.desenho import ferros as fe
from estructo.tqs import so_tqs
from estructo.tqs.dwg_ferros import DesenhoTQS, ErroDWGTQS, ler_dwg_tqs
from estructo.tqs.tabela_ferros import aco_da_tabela, c_da_tabela, titulo_do_pilar

ORIGEM = "TQS"
TOL_Y = 1.0      # unidades do desenho


def _titulo(desenho: DesenhoTQS):
    return next((t for t in (titulo_do_pilar(x.texto) for x in desenho.textos) if t is not None), None)


def _escala(desenho: DesenhoTQS) -> float | None:
    """cm da obra por unidade do desenho na elevação: a razão entre as escalas escritas («1:50» da elevação sobre «1:25» da
    seção, que é a do desenho, = 2; no Mod-Padrão 1:35 sobre 1:20 = 1,75)."""
    ns = _escalas(desenho)
    return max(ns) / min(ns) if ns else None


def _escalas(desenho: DesenhoTQS) -> list[int]:
    return sorted({int(t.texto.strip()[2:]) for t in desenho.textos
                   if t.texto.strip().startswith("1:") and t.texto.strip()[2:].isdigit()} - {0})


def _niveis(desenho: DesenhoTQS) -> list[list[float]]:
    """[[número do piso, y]]: os números escritos na linha de cada nível, alinhados com o do nível de baixo: o «0» da
    fundação ou, no pilar que nasce acima (T.7b), o piso do lance anterior ao primeiro do título («P101 Lances 3 - 4»
    começa no «2»), sempre em y = 0."""
    zero = next((t for t in desenho.textos if t.texto.strip() == "0"), None)
    if zero is None and (titulo := _titulo(desenho)) is not None:
        base = str(titulo.inicio - 1)
        zero = next((t for t in desenho.textos if t.texto.strip() == base and abs(t.y) < TOL_Y), None)
    if zero is None:
        return []
    return sorted([int(t.texto), t.y] for t in desenho.textos
                  if t.texto.strip().isdigit() and abs(t.x - zero.x) < TOL_Y)


def dados_do_pilar(desenho: DesenhoTQS, arquivo: str = "") -> dict:
    """Forma serializável das posições, das faixas e dos níveis lidos, para gravar em `Pilar.armadura_tqs`."""
    ferros, faixas = [], []
    for f in desenho.ferros:
        if f.codigo_tipo == 5:
            faixas += [[a.y1, a.y2, a.espacamento] for a in f.faixas]
            continue
        ferros.append({
            "n": f.posicao, "tipo": f.tipo, "codigo": f.codigo_tipo, "qtd": f.quantidade, "mult": f.multiplicador,
            "phi": f.bitola, "reto": f.comprimento_reto, "dobra_ini": f.dobra_inicio, "dobra_fim": f.dobra_fim,
            "y": f.linhas[0].y if f.linhas else None, "poligono": [list(p) for p in f.poligono],
            "grampo_reto": f.grampo_reto, "grampo_dobra": f.grampo_dobra, "esp": f.espacamento,
            **({"opostos": _opostos(f)} if f.codigo_tipo == 4 and len(f.poligono) == 4 else {}),
            **({"secao": secao} if (secao := _secao_lida(desenho, f)) else {}),
        })
    titulo = _titulo(desenho)
    secoes = [s for s in secoes_do_desenho(desenho) if _forma_da_secao(s["contorno"]) != "retangular"]
    return {"origem": ORIGEM, "arquivo": arquivo, "ferros": ferros, "faixas": sorted(faixas),
            "niveis": _niveis(desenho), "avisos": list(desenho.avisos),
            **({"lances_tqs": [titulo.inicio, titulo.fim]} if titulo else {}), "escala": _escala(desenho),
            "escalas": _escalas(desenho),
            "cobrimento": next((f.cobrimento for f in desenho.ferros if f.cobrimento), None),
            **({"secoes": secoes} if secoes else {})}


# --- T.7f: a seção em L, U, T ou poligonal ----------------------------------------------------------------------------
def secoes_do_desenho(desenho: DesenhoTQS) -> list[dict]:
    """As seções do pilar no desenho, em cm e com a origem no canto de baixo à esquerda da caixa de cada uma (o TQS desenha a
    seção em verdadeira grandeza): {"lance": o número do nível de cima dele, "contorno": [[x, y]...], "barras": [[x, y]...],
    "estribos": [[n, [[x, y]...]]...], "grampos": [[n, xa, ya, xb, yb]...]}. O contorno é a polilinha fechada com símbolos de
    barra dentro; o estribo e o grampo são o polígono do ferro, girado e posto em cada inserção dele dentro do contorno (a
    cópia ao lado da seção fica fora)."""
    from estructo.geometria import poligonos as pg
    contornos: list[list] = []
    for p in desenho.polilinhas:
        pts = _distintos(p)
        if len(p) < 4 or len(pts) < 3 or math.dist(p[0], p[-1]) > 0.01 or any(_mesmo_anel(pts, c) for c in contornos):
            continue
        if any(pg.ponto_no_poligono((x, y), pts) != "fora" for x, y, _c in desenho.simbolos):
            contornos.append(pts)
    contornos = [c for c in contornos if not any(o is not c and all(pg.ponto_no_poligono(q, c) != "fora" for q in o)
                                                 for o in contornos)]                       # a moldura da folha, em volta de tudo
    pecas = []                                              # (índice do ferro, número, pontos, no desenho)
    for k, f in enumerate(desenho.ferros):
        if f.codigo_tipo != 4 or len(f.poligono) < 2:
            continue
        for li in f.linhas:
            co, se = math.cos(math.radians(li.angulo)), math.sin(math.radians(li.angulo))
            pecas.append((k, f.posicao, [(li.x + co * x - se * y, li.y + se * x + co * y) for x, y in _distintos(f.poligono)]))
    saida = []
    for c in contornos:
        x0, y0 = min(p[0] for p in c), min(p[1] for p in c)

        def nela(pts, x0=x0, y0=y0):
            return [[round(x - x0, 3), round(y - y0, 3)] for x, y in pts]
        dentro = [(k, n, pts) for k, n, pts in pecas if pg.ponto_no_poligono(
            (sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts)), c) != "fora"]
        saida.append({"lance": _lance_da_secao(desenho, {k for k, _n, _p in dentro}), "contorno": nela(c),
                      "barras": nela([s[:2] for s in desenho.simbolos if pg.ponto_no_poligono(s[:2], c) != "fora"]),
                      "estribos": [[n, nela(pts)] for _k, n, pts in dentro if len(pts) > 2],
                      "grampos": [[n, *(v for q in nela(pts) for v in q)] for _k, n, pts in dentro if len(pts) == 2]})
    return saida


def _mesmo_anel(a, b) -> bool:
    return len(a) == len(b) and all(math.dist(p, q) < 0.01 for p, q in zip(a, b))


def _lance_da_secao(desenho: DesenhoTQS, ferros: set[int]) -> int | None:
    """O nível de cima do lance da seção: no desenho de um lance, o único; no de vários, o do estribo posto nela."""
    marcas = _niveis(desenho)
    if len(marcas) == 2:
        return marcas[-1][0]
    lances = [_lance_do_tqs(f.linhas[0].y, marcas) for k, f in enumerate(desenho.ferros) if k in ferros and f.linhas]
    lances = [j for j in lances if j]
    return max(set(lances), key=lances.count) if lances else None


def _forma_da_secao(contorno) -> str:
    """"retangular", "L", "U" ou "T" (`poligono_equivalente.reconhecer`); "poligonal" nas outras."""
    from estructo.pilares.poligono_equivalente import reconhecer
    r = reconhecer([(x / 100.0, y / 100.0) for x, y in contorno])
    return r.forma if r is not None else "poligonal"


def _secao_por_lance(dados: dict, marcas: list, vao) -> dict[int, dict]:
    """{índice do lance do Estructo: a seção lida}. A seção guarda o número escrito no nível de cima dela; `marcas` são os
    níveis que ficaram, às vezes com outro número, com o mesmo y."""
    y_escrito = {int(k): y for k, y in dados.get("niveis") or []}
    saida: dict[int, dict] = {}
    for s in dados.get("secoes") or []:
        y = y_escrito.get(s["lance"])
        j = next((k for k, ym in marcas[1:] if y is not None and ym >= y - TOL_Y), None)
        for i in vao(j) if j is not None else ():
            saida.setdefault(i, s)
    return saida


def _campos_da_secao(s: dict, cobrimento_cm: float) -> dict:
    """Os campos do `LanceArmacao` com a seção lida, em m."""
    def m(pts):
        return tuple((x / 100.0, y / 100.0) for x, y in pts)
    c = cobrimento_cm or min((v for _n, pts in s["estribos"] for q in pts for v in q), default=0.0)
    caixas = []
    for _n, pts in s["estribos"]:
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        caixas.append(tuple(v / 100.0 for v in (min(xs) - c, min(ys) - c, max(xs) + c, max(ys) + c)))
    contorno = m(s["contorno"])
    return {"forma": _forma_da_secao(s["contorno"]), "b": max(x for x, _y in contorno), "h": max(y for _x, y in contorno),
            "arranjo": None, "origem": (0.0, 0.0), "caixas": tuple(caixas), "barras_xy": m(s["barras"]), "contorno": contorno,
            "estribos_xy": tuple((n, m(pts)) for n, pts in s["estribos"]),
            "grampos_xy": tuple((g[0], *(v / 100.0 for v in g[1:])) for g in s["grampos"])}


def _no_desenho(f, linha) -> list[tuple[float, float]]:
    """Os vértices do polígono do ferro na inserção `linha` (unidades do desenho)."""
    a = math.radians(linha.angulo)
    return [(linha.x + x * math.cos(a) - y * math.sin(a), linha.y + x * math.sin(a) + y * math.cos(a)) for x, y in f.poligono]


TOL_FACE = 0.3       # cm: barras da mesma face da seção
ALCANCE_GRAMPO = 4.0      # cm: da ponta do grampo (por fora do gancho) à barra que ele prende


def _secao_lida(desenho: DesenhoTQS, f) -> dict | None:
    """T.7j: as barras e os grampos da seção em volta da qual está o estribo `f`: {"lados": [l, a] do estribo em cm, "arranjo":
    [barras na face de cima, barras na face do lado], "grampos": na notação de `LanceArmacao.grampos_extra`}, com x e y do
    desenho. Cada barra é uma inserção de bloco no centro dela; o estribo e os grampos são postos primeiro no croqui e depois
    na seção. None: outro tipo de seção (L, U, circular) ou barras fora das faces do retângulo."""
    n = max(1, f.multiplicador)
    if f.codigo_tipo != 4 or len(_distintos(f.poligono)) != 4 or len(f.linhas) != 2 * n:
        return None
    cantos = [p for li in f.linhas[n:] for p in _no_desenho(f, li)]
    (x0, y0), (x1, y1) = (min(v) for v in zip(*cantos)), (max(v) for v in zip(*cantos))
    dentro = [(x, y) for x, y, _camada in desenho.simbolos if x0 < x < x1 and y0 < y < y1]
    if len(dentro) < 4:
        return None
    bx0, bx1 = min(x for x, _y in dentro), max(x for x, _y in dentro)
    by0, by1 = min(y for _x, y in dentro), max(y for _x, y in dentro)
    xs = sorted(x for x, y in dentro if abs(y - by1) <= TOL_FACE)
    ys = sorted(y for x, y in dentro if abs(x - bx1) <= TOL_FACE)
    eixos = [(x, y) for x in xs for y in (by0, by1)] + [(x, y) for y in ys[1:-1] for x in (bx0, bx1)]
    if len(eixos) != len(dentro) or any(min(math.dist(e, b) for b in dentro) > 2 * TOL_FACE for e in eixos):
        return None                                                  # barras que não são as das quatro faces

    def perto(p):
        i, j = (min(range(len(v)), key=lambda k: abs(v[k] - c)) for v, c in ((xs, p[0]), (ys, p[1])))
        return (i, j) if math.dist((xs[i], ys[j]), p) <= ALCANCE_GRAMPO else None
    grampos = []
    for g in desenho.ferros:
        if g.codigo_tipo != 4 or len(g.poligono) != 2:
            continue
        for li in g.linhas[1:]:
            a, b = _no_desenho(g, li)
            if not all(x0 - 1.0 <= x <= x1 + 1.0 and y0 - 1.0 <= y <= y1 + 1.0 for x, y in (a, b)):
                continue                                             # a seção de outro lance, na mesma folha
            pa, pb = perto(a), perto(b)
            if pa is None or pb is None or pa == pb:
                return None
            if pa[0] == pb[0]:
                grampos.append(["x", pa[0]])
            elif pa[1] == pb[1]:
                grampos.append(["y", pa[1]])
            else:
                grampos.append(["d", *min(pa, pb), *max(pa, pb)])
    return {"lados": [round(x1 - x0, 1), round(y1 - y0, 1)], "arranjo": [len(xs), len(ys)], "grampos": sorted(grampos)}


def ler_pilar(caminho: str | Path) -> dict:
    caminho = Path(caminho)
    return dados_do_pilar(ler_dwg_tqs(caminho), caminho.name)


def mapa_de_pilares(pasta_pilar: str | Path) -> dict[str, Path]:
    """Nome do pilar → DWG, pelo título escrito em cada desenho ``<projeto><lance><nn>.DWG`` («P101 Lances 3 - 4»,
    «P102=P110 Lances 3 - 4»). O ``nn`` é só um número de ordem: nos pilares numerados em seguida desde o primeiro ele é o
    do NUMPIL.DAT, nos outros não (T.7b, OBRA-3: P101 em 00010328, PB1 em 00010139). Dois desenhos do mesmo pilar: o
    que começa no lance mais baixo (detalhado lance a lance); no mesmo lance, o do grupo igualado, que é o da prancha
    (D-1019), e depois o de número maior, o último gravado.
    Desenho sem título legível fica pelo NUMPIL.DAT (linhas alternadas número / nome)."""
    return {nome: arqs[0] for nome, arqs in desenhos_dos_pilares(pasta_pilar)[0].items()}


def desenhos_dos_pilares(pasta_pilar: str | Path) -> tuple[dict[str, list[Path]], dict[Path, dict], dict[int, float]]:
    """T.7c: ({pilar: os desenhos dele, de baixo para cima}, {desenho: `dados_do_pilar`}, {lance do TQS: altura em cm}).
    O pilar detalhado lance a lance («P1 Lance 1», «P1 Lance 2»...) tem um desenho por lance: entram todos, sem repetir
    lance (a escolha entre dois do mesmo lance é a de `mapa_de_pilares`). A altura do lance é a mais comum nos desenhos
    da pasta: serve para o pilar que o TQS não desenha num lance (P1 da OBRA-7, lance 3 de 50 cm)."""
    from collections import Counter
    pasta = Path(pasta_pilar)
    numpil = pasta / "NUMPIL.DAT"
    if not numpil.exists():
        return {}, {}, {}
    linhas = [ln.strip() for ln in numpil.read_text(encoding="cp1252", errors="replace").splitlines() if ln.strip()]
    desenhos = {p.stem.upper(): p for p in pasta.iterdir() if p.suffix.upper() == ".DWG" and len(p.stem) == 8}
    projetos = {s[:4] for s in desenhos if s[4:6] == "01"}
    if len(projetos) != 1:
        return {}, {}, {}
    projeto = projetos.pop()
    lidos: dict[Path, dict] = {}
    do_pilar: dict[str, list[tuple[tuple, int, int, Path]]] = {}
    alturas: dict[int, Counter] = {}
    com_titulo = set()
    for k, (stem, arq) in enumerate(sorted(desenhos.items())):
        # o lance e o número de ordem; do 100º pilar em diante o número leva letra («000124AU» é o P912 da OBRA-7)
        if stem[:4] != projeto or not re.fullmatch(r"\d\d[0-9A-Z]{2}", stem[4:]):
            continue
        try:
            desenho = ler_dwg_tqs(arq)
        except (OSError, ErroDWGTQS):
            continue
        titulo = _titulo(desenho)
        if titulo is None:
            continue
        com_titulo.add(arq)
        lidos[arq] = dados = dados_do_pilar(desenho, arq.name)
        marcas = dados["niveis"]
        if titulo.inicio == titulo.fim and len(marcas) == 2 and (cm := _cm_por_unidade(dados)):
            alturas.setdefault(titulo.fim, Counter())[round((marcas[1][1] - marcas[0][1]) * cm)] += 1
        for nome in titulo.nomes:
            do_pilar.setdefault(nome, []).append(((titulo.inicio, -len(titulo.nomes), -k), titulo.inicio, titulo.fim, arq))
    saida: dict[str, list[Path]] = {}
    for num, nome in zip(linhas[0::2], linhas[1::2]):
        if num.isdigit() and int(num) < 100:
            arq = desenhos.get(f"{projeto}01{int(num):02d}")
            if arq is not None and arq not in com_titulo:
                saida[nome] = [arq]
    for nome, achados in do_pilar.items():
        saida[nome], ate = [], 0
        for _ordem, ini, fim, arq in sorted(achados):
            if ini > ate:
                saida[nome].append(arq)
                ate = fim
            elif fim > ate:                      # «Lances 1 - 3» e «Lances 3 - 5»: não se sabe repartir o segundo
                lidos[saida[nome][0]]["avisos"].append(
                    f"{nome}: desenho {arq.name} (lances {ini} a {fim}) repete lance de outro desenho; não importado")
    return saida, lidos, {j: float(c.most_common(1)[0][0]) for j, c in alturas.items()}


def ler_pilares(pasta_pilar: str | Path) -> tuple[dict[str, dict], list[str]]:
    """({pilar: a armadura para `Pilar.armadura_tqs`}, avisos), com os desenhos de todos os lances juntos (T.7c)."""
    mapa, lidos, alturas = desenhos_dos_pilares(pasta_pilar)
    saida, avisos = {}, []
    for nome, arqs in mapa.items():
        try:
            partes = [copy.deepcopy(lidos[a]) if a in lidos else ler_pilar(a) for a in arqs]
        except (OSError, ErroDWGTQS) as erro:
            avisos.append(f"armadura de {nome} não lida do {arqs[0].name} ({erro})")
            continue
        saida[nome] = partes[0] if len(partes) == 1 else juntar_lances(partes, alturas)
    return saida, avisos


# --- T.7c: o pilar detalhado lance a lance ---------------------------------------------------------------------------
def _cm_por_unidade(dados: dict) -> float | None:
    """cm da obra por unidade do desenho na elevação. A razão das escalas escritas não diz qual delas é a da elevação (OBRA-4:
    1:35 na seção e 1:25 na elevação, 0,71 e não 1,4): vale a razão que fecha com os estribos, quantidade × espaçamento
    sobre o comprimento das faixas; sem estribo, a de `_escala`."""
    escritas = dados.get("escalas") or []
    candidatas = {a / b for a in escritas for b in escritas}
    faixas = sum((b - a) / s for a, b, s in dados.get("faixas", []) if s > 0)
    por_n: dict[int, int] = {}
    for f in dados.get("ferros", []):
        if f["codigo"] == 4 and len(f.get("poligono") or []) == 4:
            por_n[f["n"]] = por_n.get(f["n"], 0) + int(f["qtd"])
    if candidatas and faixas > 1e-6 and por_n:
        return min(candidatas, key=lambda c: (abs(math.log(max(por_n.values()) / faixas / c)), c))
    return dados.get("escala")


def _mesma_posicao(f: dict, pe_cm: int, alt_cm: float, desenho: int) -> tuple:
    """O que faz dois ferros de desenhos diferentes serem a mesma posição: a bitola, a forma e, na barra em pé, a altura do pé
    acima do nível, com a que nasce no alto e passa dele à parte (é espera do lance de cima). A barra com desvio (código 1)
    não traz medida nenhuma no desenho: fica sempre com o número dela, porque o C só vem da tabela. O estribo desenhado com
    «2 ×» pode ser um dos dois em U: não é o mesmo do desenhado com «1 ×»."""
    longa = f["codigo"] in (0, 1)
    espera = longa and pe_cm > 0.5 * alt_cm and pe_cm + f["reto"] + f["dobra_ini"] + f["dobra_fim"] > alt_cm
    fechado = f["codigo"] == 4 and len(f.get("poligono") or []) == 4
    v = sorted(round(x, 1) for x in _vao(f["poligono"])) if f.get("poligono") else []
    return (f["codigo"], f["phi"], f["reto"], f["dobra_ini"], f["dobra_fim"], len(_distintos(f.get("poligono") or [])), *v,
            f.get("grampo_reto"), f.get("grampo_dobra"), pe_cm if longa else 0, espera,
            (f["mult"], bool(f.get("opostos"))) if fechado else 0, desenho if f["codigo"] == 1 else -1)


def juntar_lances(partes: list[dict], alturas: dict[int, float] | None = None) -> dict:
    """Os desenhos de cada lance do pilar num só, com o y em cm a partir da base do primeiro. As quantidades, bitolas e
    formas são as dos desenhos; cada desenho do TQS recomeça a numeração em N1, então as posições levam um número
    corrido e a repetida (mesma bitola e mesma forma) fica com um número só (D-4522). `partes` guarda o de → para de
    cada desenho, para a tabela de ferros do TQS (`tabela_dos_lances`)."""
    alturas = alturas or {}
    media = sorted(alturas.values())[len(alturas) // 2] if alturas else 300.0
    ferros, faixas, niveis, avisos, de_para, secoes = [], [], [], [], [], []
    numeros: dict[tuple, list[int]] = {}
    ultimo = 0
    base, ate = 0.0, None
    for k, d in enumerate(partes):
        ini, fim = d["lances_tqs"]
        cm = _cm_por_unidade(d) or 1.0
        marcas = d["niveis"]
        avisos += d["avisos"]
        if len(marcas) < 2:
            avisos.append(f"lances {ini} a {fim}: desenho {d['arquivo']} sem as marcas de nível; não importado")
            continue
        if ate is not None and ini > ate + 1:
            base += sum(alturas.get(j, media) for j in range(ate + 1, ini))
            niveis.append([ini - 1, base])
            avisos.append(f"lance {ate + 1}{f' a {ini - 1}' if ini - 1 > ate + 1 else ''}: sem desenho no TQS")
        y0, y1 = marcas[0][1], marcas[-1][1]
        novas = [[n, round(base + (y - y0) * cm, 3)] for n, y in marcas]
        novas[-1][0] = max(novas[-1][0], fim)
        niveis += novas if not niveis else novas[1:]
        faixas += [[round(base + (a - y0) * cm, 3), round(base + (b - y0) * cm, 3), s] for a, b, s in d["faixas"]]
        aqui: dict[int, int] = {}
        for f in d["ferros"]:
            y = f["y"]
            if y is not None and f["codigo"] == 4 and ini == fim:
                y = min(max(y, y0 + 0.3 * (y1 - y0)), y0 + 0.9 * (y1 - y0))      # a seção sai ao lado, às vezes fora do lance
            elif y is not None and f["codigo"] != 3:
                y = min(y, y1 - 0.02 * (y1 - y0)) if f["codigo"] == 4 else y
                y = max(y, y0) if de_para else y                                 # só o primeiro desenho tem arranque
            if f["n"] not in aqui:
                iguais = numeros.setdefault(_mesma_posicao(f, round(((y or 0.0) - y0) * cm), (y1 - y0) * cm, k), [])
                livre = next((n for n in iguais if n not in aqui.values()), None)      # duas posições do mesmo desenho
                if livre is None:                                                     # continuam duas, mesmo iguais
                    ultimo += 1
                    livre = ultimo
                    iguais.append(livre)
                aqui[f["n"]] = livre
            n = aqui[f["n"]]
            ferros.append({**f, "n": n, "y": None if y is None else round(base + (y - y0) * cm, 3)})
        for s in d.get("secoes") or []:
            no_topo = s["lance"] is None or s["lance"] == marcas[-1][0]
            secoes.append({**s, "lance": novas[-1][0] if no_topo else s["lance"],
                           "estribos": [[aqui[n], pts] for n, pts in s["estribos"]],
                           "grampos": [[aqui[g[0]], *g[1:]] for g in s["grampos"]]})
        de_para.append({"lances": [ini, fim], "arquivo": d["arquivo"], "n": [[a, b] for a, b in sorted(aqui.items())]})
        base, ate = novas[-1][1], fim
    usadas = [p for p in partes if any(p["arquivo"] == x["arquivo"] for x in de_para)] or partes[:1]
    arquivos = [d["arquivo"] for d in usadas]
    return {"origem": ORIGEM, "arquivo": f"{arquivos[0]} a {arquivos[-1]}" if len(arquivos) > 1 else arquivos[0],
            "ferros": ferros, "faixas": sorted(faixas), "niveis": niveis, "avisos": avisos,
            "lances_tqs": [usadas[0]["lances_tqs"][0], usadas[-1]["lances_tqs"][1]], "escala": 1.0,
            "cobrimento": next((d["cobrimento"] for d in usadas if d.get("cobrimento")), None), "partes": de_para,
            **({"secoes": secoes} if secoes else {})}


def _lance_do_tqs(y: float, niveis: list) -> int | None:
    """Número do lance do TQS que contém y (o lance j vai do piso j − 1 ao piso j); 0 = abaixo do piso 0 (arranque)."""
    if not niveis or y < niveis[0][1] - TOL_Y:
        return 0
    j = None
    for (_k0, y0), (k1, _y1) in pairwise(niveis):
        if y >= y0 - TOL_Y:
            j = k1
    return j


def _lances_dos_estribos(ferros: list, marcas: list, y_do_piso: dict, faixas=()) -> dict[int, int]:
    """T.10c: {índice do ferro: lance do TQS} dos estribos e grampos (código 4) desenhados logo acima do nível de baixo.
    O TQS desenha a seção do estribo do primeiro lance um pouco acima do piso 1 (aceite do G11T, OBRA-1 P1: N3 7 ø6,3
    em y = 43 com o piso 1 em 35,7 e o N3 24 ø6,3 do lance 2 em y = 149): duas representações da mesma posição no
    mesmo lance, com o lance de baixo sem nenhuma, são a do lance de baixo (a mais baixa) e a do lance (a outra). Só
    quando a mais baixa fica no quarto de baixo do lance; senão fica o lance pelo y."""
    por_lance: dict[tuple[int, int], list[tuple[float, int]]] = {}
    for k, f in enumerate(ferros):
        if f.get("codigo") != 4 or f.get("y") is None:
            continue
        j = _lance_do_tqs(f["y"], marcas)
        if j is not None:
            por_lance.setdefault((int(f["n"]), j), []).append((f["y"], k))
    saida: dict[int, int] = {}
    # a seção desenhada abaixo do piso 0, dentro da faixa de estribos que sobe até o lance 1 (OBRA-1 P19: N3 9 ø5 em
    # y = −11,1 com a faixa c/12 de −34,3 a 35,7), com o lance 1 sem nenhuma: é a do lance 1
    y_1 = y_do_piso.get(0, 0.0)
    for (n, j), reps in por_lance.items():
        if j != 0 or (n, 1) in por_lance:
            continue
        for y, k in reps:
            # a faixa pode vir partida no piso 0 (OBRA-2 P30: de −25,7 a 0 e de 0 a 35,7): vale a que continua a de baixo
            if any(a - TOL_Y <= y <= b + TOL_Y and (b > y_1 + TOL_Y or any(abs(a2 - b) < TOL_Y < b2 - y_1
                                                                         for a2, b2, _s2 in faixas))
                   for a, b, _s in faixas):
                saida[k] = 1
    for (n, j), reps in por_lance.items():
        # o lance de baixo é o da marca anterior do desenho, que pode pular um piso (OBRA-10 P1: marcas 0, 1, 3 e 4)
        abaixo = max((k for k in y_do_piso if k < j), default=0)
        if len(reps) < 2 or abaixo < 1 or (n, abaixo) in por_lance:
            continue
        if abaixo == 1 and any(k in saida for _y, k in por_lance.get((n, 0), [])):
            continue                                    # o lance 1 já tem a dele (a de baixo do piso 0)
        y0, y1 = y_do_piso.get(abaixo), y_do_piso.get(j)
        y_baixo, k = min(reps)
        if y0 is None or y1 is None or y1 - y0 <= 1e-6 or (y_baixo - y0) > 0.25 * (y1 - y0):
            continue
        saida[k] = abaixo
    return saida


def _base_do_lance(y_do_piso: dict, j: int) -> float:
    """y de baixo do lance j do TQS; o primeiro desce abaixo do piso 0 (a faixa do P1 da OBRA-1 começa em −32 com o piso 0
    em 0: o pilar nasce no fundo do bloco), então fica aberto embaixo."""
    return -1e9 if j <= 1 else y_do_piso.get(j - 1, -1e9)


def _atravessada(y_marca: float, dados: dict) -> bool:
    """T.7b: a marca de piso fica dentro de uma faixa de estribos e nenhum ferro está desenhado acima dela."""
    return (any(a < y_marca - TOL_Y and b > y_marca + TOL_Y for a, b, _s in dados.get("faixas", []))
            and all(f.get("y") is None or f["y"] < y_marca - TOL_Y for f in dados.get("ferros", [])))


def _espacamento(dados: dict, y0: float, y1: float) -> float | None:
    """Espaçamento da faixa mais comprida entre y0 e y1 (a do meio do lance; as curtas são as do traspasse)."""
    dentro = [(b - a, s) for a, b, s in dados.get("faixas", []) if a >= y0 - TOL_Y and b <= y1 + TOL_Y and s > 0]
    return max(dentro)[1] if dentro else None


def _distintos(pontos, tol: float = 0.01) -> list:
    """Os vértices sem as repetições seguidas (o polígono fechado do TQS repete o primeiro ou um vértice)."""
    out = []
    for p in pontos:
        if not out or abs(p[0] - out[-1][0]) > tol or abs(p[1] - out[-1][1]) > tol:
            out.append(p)
    if len(out) > 1 and abs(out[0][0] - out[-1][0]) <= tol and abs(out[0][1] - out[-1][1]) <= tol:
        out.pop()
    return out


def _vao(pontos) -> tuple[float, float]:
    xs, ys = [p[0] for p in pontos], [p[1] for p in pontos]
    return max(xs) - min(xs), max(ys) - min(ys)


def _lados(pts) -> tuple[float, float]:
    """(largura, altura) do estribo de 4 lados: as da caixa quando ele está nos eixos; girado, a média dos lados opostos."""
    lados = [math.dist(a, b) for a, b in zip(pts, pts[1:] + pts[:1])]
    w, h = _vao(pts)
    if abs(w * h - _area(pts)) <= 0.05 * w * h:
        return w, h
    return (lados[0] + lados[2]) / 2.0, (lados[1] + lados[3]) / 2.0


def _area(pts) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))) / 2.0


def _arranjo(la, n: int, grampos_por_camada: int) -> tuple[int, int]:
    """(nx, ny) do lance retangular com n barras: os grampos por camada são as barras intermediárias da face comprida
    (P1: 6 barras e 1 grampo → 3 × 2; P5 120/20: 12 barras e 4 grampos → 6 × 2); sem grampo, 4 barras nos cantos ou
    a metade em cada face comprida."""
    if grampos_por_camada > 0:
        comprida = grampos_por_camada + 2
    else:
        comprida = 2 if n <= 4 else n // 2
    comprida = max(2, min(comprida, n // 2))         # grampos a mais (inclinados, dos cantos) não abrem outra barra
    curta = max(2, n // 2 - comprida + 2)
    if curta > 2 and min(la.b, la.h) < 0.25:      # face curta estreita: as barras ficam nas faces compridas (hipótese)
        comprida, curta = n // 2, 2
    return (comprida, curta) if la.b >= la.h else (curta, comprida)


def _secao_do_lance(la, n: int, secao: dict | None, grampos_por_camada: int, medidas: set) -> dict:
    """T.7j: o arranjo e os grampos do lance retangular com `n` barras, como campos de `LanceArmacao`. Valem os da seção lida do
    desenho do TQS (`_secao_lida`). Sem ela (obra importada antes), o arranjo deduzido de `_arranjo`; aí os grampos só se sabem
    quando há um em cada barra intermediária da face comprida, todos do mesmo comprimento: é onde o TQS os põe. HIPÓTESE: na
    seção quadrada o desenho do TQS está na posição do pilar do Estructo (os lados iguais não dizem se ele foi girado)."""
    if secao and 2 * sum(secao["arranjo"]) - 4 == n:
        nx, ny = secao["arranjo"]
        gs = [tuple(g) for g in secao["grampos"]]
        if (secao["lados"][0] >= secao["lados"][1]) != (la.b >= la.h):        # o desenho tem a seção deitada
            nx, ny = ny, nx
            gs = [(g[0], g[2], g[1], g[4], g[3]) if len(g) == 5 else ("y" if g[0] == "x" else "x", g[1]) for g in gs]
        return {"arranjo": (nx, ny), "grampos_lidos": tuple(gs)}
    nx, ny = _arranjo(la, n, grampos_por_camada)
    if grampos_por_camada and grampos_por_camada == max(nx, ny) - 2 and len(medidas) == 1:
        eixo = "x" if nx >= ny else "y"
        return {"arranjo": (nx, ny), "grampos_lidos": tuple((eixo, k) for k in range(1, max(nx, ny) - 1))}
    return {"arranjo": (nx, ny)}


# EO.5 (07/12/2026, OBRA-3): o desenho do TQS numera só os pisos em que o pilar tem lance; o pavimento que
# ele atravessa sem se ligar (o 03-HALL entre o 02-SUPERIOR e a 03-COBERTURA) não tem marca, e o lance do TQS vai do
# 02-SUPERIOR à 03-COBERTURA de uma vez. O Estructo corta o pilar em toda ocorrência, então um lance do TQS pode cobrir
# dois do Estructo. O piso j do desenho vai para o lance do Estructo pela ALTURA: a escala vertical do desenho (cm do
# edifício por unidade do desenho) é a mesma em todos os lances de cima, e o casamento que deixa as razões mais iguais
# é o certo (P1: 345/172,5 = 2,0 e 325/162,5 = 2,0 pondo o piso 3 na 03-COBERTURA; 225/162,5 = 1,38 no 03-HALL).
DESVIO_ESCALA = 1.5          # a escala escrita só vale perto da dos níveis: outro detalhe com «1:10» na folha a mudaria
FOLGA_ESCALA = 0.05          # razão máx./mín. aceita como a mesma escala (o topo pode subir até a viga, T.10h)
LIMITE_ESCALA = 1.25         # acima disso nenhum casamento é confiável: fica o pelo nome


def _espalhamento(razoes: list[float]) -> float:
    if not razoes or min(razoes) <= 0:
        return math.inf
    return max(razoes) / min(razoes)


def _razoes(lances, y_do_piso: dict, mapa: dict[int, int]) -> list[float]:
    """cm do edifício por unidade do desenho em cada lance do TQS a partir do segundo piso marcado (o primeiro pode
    descer abaixo do nível da fundação, DFS)."""
    marcas = sorted(mapa)
    saida = []
    for a, b in pairwise(marcas):
        dy = y_do_piso[b] - y_do_piso[a]
        if dy <= 1e-6:
            return [-1.0]
        saida.append((lances[mapa[b]].cota_topo - lances[mapa[a]].cota_topo) * 100.0 / dy)
    return saida


def mapa_dos_pisos(lances, y_do_piso: dict, padrao: dict[int, int | None]) -> dict[int, int]:
    """{piso marcado no desenho (≥ 1): índice do lance do Estructo que termina nele}. `padrao`: o casamento pelo nome
    da ocorrência (piso j = j-ésima ocorrência do edifício). Fica o padrão quando ele é completo, crescente e de escala
    única; senão, entre os casamentos crescentes que levam o primeiro piso ao lance do padrão (ou ao primeiro), o de
    razões mais iguais, se a razão máx./mín. dele não passa de LIMITE_ESCALA."""
    from itertools import combinations
    marcas = sorted(k for k in y_do_piso if k >= 1)
    valido = all(padrao.get(k) is not None for k in marcas) and all(
        padrao[a] < padrao[b] for a, b in pairwise(marcas))
    base = {k: padrao[k] for k in marcas} if valido else {}
    e_base = _espalhamento(_razoes(lances, y_do_piso, base)) if valido and len(marcas) >= 3 else math.inf
    if valido and (len(marcas) < 3 or e_base <= 1.0 + FOLGA_ESCALA):
        return base
    primeiro = padrao.get(marcas[0])
    primeiro = 0 if primeiro is None else primeiro
    if len(marcas) < 3:
        # uma razão só não escolhe nada: os pisos seguem os lances em ordem a partir do primeiro (o lance de cima com o
        # topo acima do nível fica com o id no nome, T.10h, e não casa pelo nome; OBRA-3 P2)
        return {k: primeiro + n for n, k in enumerate(marcas) if primeiro + n < len(lances)}
    melhor, e_melhor = None, math.inf
    for resto in combinations(range(primeiro + 1, len(lances)), len(marcas) - 1):
        mapa = dict(zip(marcas, (primeiro, *resto)))
        e = _espalhamento(_razoes(lances, y_do_piso, mapa))
        if e < e_melhor - 1e-9:
            melhor, e_melhor = mapa, e
    if melhor is not None and e_melhor <= LIMITE_ESCALA and e_melhor < e_base - FOLGA_ESCALA:
        return melhor
    return base if valido else {k: v for k, v in padrao.items() if v is not None}


def dividir(quantidade: int, alturas: list[float]) -> list[int]:
    """`quantidade` peças repartidas pelas alturas (maiores restos primeiro), somando a quantidade."""
    total = sum(alturas)
    if len(alturas) <= 1 or total <= 0:
        return [quantidade] + [0] * (len(alturas) - 1)
    exatas = [quantidade * h / total for h in alturas]
    partes = [math.floor(x) for x in exatas]
    for k in sorted(range(len(alturas)), key=lambda k: (-(exatas[k] - partes[k]), k))[:quantidade - sum(partes)]:
        partes[k] += 1
    return partes


def _opostos(f) -> bool:
    """T.7c: o ferro desenhado com «2 ×» em duas inserções giradas de 180° uma da outra na mesma seção."""
    giros = sorted({round(li.angulo) % 360 for li in f.linhas})
    return f.multiplicador == 2 and len(giros) == 2 and giros[1] - giros[0] == 180


def _dois_em_u(dados: dict, f: dict, largura: float, altura: float, aco: str) -> bool:
    """T.7c (Eng. Rodrigo, 30/12/2026: «os estribos de pilares não estão com o mesmo comprimento da seção»): no pilar comprido o
    TQS põe na camada dois estribos em U, do comprimento da seção, um virado para o outro (OBRA-7 P1: costas de 164, pernas de
    23,6 e C=231 na tabela), a mesma peça desenhada duas vezes a 180°. No desenho lido antes de gravar os giros, vale a tabela:
    dois em U quando o C dela fecha com o U e não com o estribo fechado."""
    from estructo.pilares import armacao as ap
    from estructo.tqs.tabela_ferros import c_do_estribo_aceito
    if int(f["mult"]) != 2:
        return False
    if "opostos" in f:
        return bool(f["opostos"])
    phi, (menor, maior) = float(f["phi"]), sorted((largura / 100.0, altura / 100.0))
    linha = next((t for t in dados.get("tabela") or () if int(t[1]) == int(f["n"]) and abs(float(t[2]) - phi) < 1e-6), None)

    def fecha(c: int) -> bool:
        return c_do_estribo_aceito(phi, min(c, int(linha[4])), max(c, int(linha[4])))
    return linha is not None and fecha(ap._comprimento_estribo_aberto_cm(maior, menor, phi, aco)) and not fecha(
        ap._comprimento_estribo_cm(maior, menor, phi, aco))


def armacao_importada(lances, arm, dados: dict, niveis: list[str], aco_estribo: str = "CA-60"):
    """(lances, `ArmacaoPilar` com as posições do TQS, avisos). `lances` e `arm`: os da armação do Estructo (as
    emendas, o arranque e a geometria ficam os dela); `niveis`: nomes das instâncias do edifício, de baixo para cima.
    Os lances do TQS trocam no lance do Estructo as barras, a bitola, o estribo, o espaçamento e o arranjo."""
    from estructo.pilares import armacao as ap
    aco = {"CA-50": "50A", "CA-60": "60A"}.get(aco_estribo, "60A")
    avisos = [f"armadura importada do TQS ({dados.get('arquivo') or 'DWG'})"]
    avisos += [f"TQS: {a}" for a in dados.get("avisos", [])]
    marcas = dados.get("niveis") or []
    por_nivel = {la.nivel: i for i, la in enumerate(lances)}
    pisos = [int(k) for k, _y in marcas]
    casados = [por_nivel.get(niveis[j]) if 0 < j < len(niveis) else None for j in pisos[1:]]
    em_ordem = False
    acima: list[int] = []
    acima_i: list[tuple[int, int]] = []      # (marca do desenho, lance do Estructo)
    desenhadas: list = []
    if marcas and pisos[0] > 0:
        # T.7b: o pilar que nasce numa viga ou laje: as marcas viram 0 (a base), 1, 2..., e `acima` guarda o piso do
        # edifício de cada uma. A última é o piso do último lance do título, mesmo com outro número escrito na linha
        # (OBRA-3 P101 «Lances 3 - 4»: marcas 2 e 3, a 3 na Cobertura, que é o piso 4; o Hall no meio não tem marca)
        acima = pisos[:-1] + [max(pisos[-1], (dados.get("lances_tqs") or [0, 0])[1])]
        desenhadas = [[k, y] for k, (_n, y) in enumerate(marcas)]
        por_piso = len(lances) == acima[-1] - acima[0]      # um lance do Estructo por piso, mesmo com o nome com o id
        for n, piso in enumerate(acima[1:], start=1):       # (topo fora do nível, T.10h)
            i = por_nivel.get(niveis[piso]) if piso < len(niveis) else None
            if i is None:
                i = piso - acima[0] - 1 if por_piso else len(lances) - 1 if n == len(acima) - 1 else None
            if i is not None:
                acima_i.append((n, i))
        # a marca do meio de uma faixa de estribos, sem ferro nenhum desenhado dali para cima, sai também: o lance é um só
        # na armação (P109: N1 e N3 desenhados abaixo do Hall, com a faixa c/12 da base à Cobertura)
        acima_i = [(n, i) for n, i in acima_i if n == acima_i[-1][0] or not _atravessada(desenhadas[n][1], dados)]
        # a marca sem lance do Estructo sai: o lance dele passa direto por ela (P108: o TQS corta no Hall, o Estructo não)
        marcas = [[k, desenhadas[n][1]] for k, n in enumerate([0] + [n for n, _i in acima_i])]
    elif marcas and pisos[0] == 0 and len(pisos) - 1 == len(lances) and (
            None in casados or len(set(casados)) != len(casados)):
        # D-1360 (EO.5, OBRA-3 P1): o TQS numera os níveis do desenho em ordem (0, 1, 2, 3) e o lance contínuo que
        # atravessa o Hall sem travamento vai do piso 2 ao 3 = COBERTURA, não ao 3º pavimento do edifício (03-HALL);
        # com o mesmo número de lances dos dois lados e o nome que não fecha, os lances casam na ordem
        marcas = [[k, y] for k, (_n, y) in enumerate(marcas)]
        em_ordem = True
    y_do_piso = {int(k): y for k, y in marcas}

    def pelo_nome(j: int) -> int | None:
        if em_ordem:
            return j - 1 if 0 < j <= len(lances) else None
        if acima:
            return acima_i[j - 1][1] if 0 < j <= len(acima_i) else None
        return por_nivel.get(niveis[j]) if 0 < j < len(niveis) else None

    mapa = mapa_dos_pisos(lances, y_do_piso, {k: pelo_nome(k) for k in y_do_piso if k >= 1})
    if any(mapa.get(k) != pelo_nome(k) for k in mapa):
        avisos.append("pisos do desenho do TQS casados com os lances do Estructo pela altura: "
                      + ", ".join(f"{k} → {lances[i].nivel}" for k, i in sorted(mapa.items())) + " (EO.5)")

    def lance_estructo(j: int) -> int | None:
        return mapa.get(j)

    def vao(j: int) -> list[int]:
        """Os lances do Estructo dentro do lance j do TQS: do de cima do piso marcado abaixo até o do piso j."""
        i = mapa.get(j)
        if i is None:
            return []
        abaixo = [mapa[k] for k in mapa if k < j]
        return list(range(max(abaixo) + 1, i + 1)) if abaixo else list(range(0 if acima else i, i + 1))

    compostas = {i: s for i, s in _secao_por_lance(dados, marcas, vao).items() if lances[i].forma != "circular"}      # T.7f

    def piso_do_lance(nivel: str) -> int | None:
        """O piso do desenho do TQS no topo do lance do TQS que contém o lance do Estructo."""
        i = por_nivel.get(nivel)
        cobre = [k for k in mapa if i is not None and mapa[k] >= i]
        return min(cobre, key=lambda k: mapa[k]) if cobre else None

    # quantos estribos o TQS põe em cada lance (o primeiro estribo do lance): o grampo segue as camadas dele
    def _j_do(k_f, f):
        return lance_do_ferro.get(k_f, _lance_do_tqs(f["y"], marcas)) if f.get("y") is not None else None

    grupos: dict[int, dict] = {}
    topo: list = []
    secoes: dict[str, dict] = {}             # T.7j: a seção lida do desenho, por lance do Estructo
    lance_do_ferro = _lances_dos_estribos(dados.get("ferros", []), marcas, y_do_piso, dados.get("faixas", []))
    estribos_do_lance: dict[int, int] = {}
    for k_f, f in enumerate(dados.get("ferros", [])):
        if f.get("codigo") == 4 and len(f.get("poligono") or []) == 4:
            estribos_do_lance.setdefault(_j_do(k_f, f), int(f["qtd"]))              # camadas
    for k_f, f in enumerate(dados.get("ferros", [])):
        n, y = int(f["n"]), f.get("y")
        if f["codigo"] == 3:
            # grampo de topo em U sobre as barras do último lance (P1 N7 3 ø5 c/22,5: pernas 40 e largura 15, C = 2 ·
            # 40 + 15 = 95 como no desenho do TQS enviado pelo Eng. Rodrigo, 24/11/2026; mesma conta do N12 da V8)
            perna, larg = f.get("grampo_reto"), f.get("grampo_dobra")
            k = next((k for k, yk in y_do_piso.items() if y is not None and abs(yk - y) < 1.0), None)
            i = lance_estructo(k) if k else None
            if not perna or not larg or i is None:
                avisos.append(f"N{n}: grampo do pilar sem forma ou fora de um nível do desenho do TQS; não importado")
                continue
            qtd = int(f["qtd"]) * max(1, int(f["mult"]))
            topo.append(ap.PosicaoPilar(n, "grampo_topo", float(f["phi"]), round(2 * perna + larg), qtd,
                                        [lances[i].nivel], (round(perna, 1), round(larg, 1)), f.get("esp"), [qtd]))
            continue
        dobrada = None
        if f["codigo"] == 1:
            # T.7c: a barra com desvio na emenda (OBRA-7 P1 lance 5: N2 15 ø25 C=441 ao lado da N1 reta C=440). O desenho não traz
            # a medida lida; o C é o da tabela de ferros do TQS e a barra sai reta na elevação (D-4522)
            linha = next((t for t in dados.get("tabela") or () if int(t[1]) == n and abs(float(t[2]) - float(f["phi"])) < 1e-6), None)
            dobrada = int(linha[4]) if linha else None
            if dobrada:
                avisos.append(f"N{n}: barra com desvio no TQS, desenhada reta com o C da tabela dele")
        if f["codigo"] not in (0, 4) and not dobrada:
            avisos.append(f"N{n}: ferro do tipo {f['codigo']} do TQS ainda não importado no pilar (D-524)")
            continue
        if y is None:
            avisos.append(f"N{n}: sem representação no desenho do TQS; não importado")
            continue
        j = lance_do_ferro.get(k_f, _lance_do_tqs(y, marcas))
        arranque = j == 0
        i = (0 if acima and mapa else lance_estructo(1)) if arranque else lance_estructo(j or 0)
        if i is None:
            avisos.append(f"N{n}: lance {j} do TQS sem lance correspondente no Estructo; não importado")
            continue
        la, secao = lances[i], compostas.get(i)
        qtd = int(f["qtd"]) * max(1, int(f["mult"]))
        phi = float(f["phi"])
        aco_f = aco if phi in fe.BITOLAS[aco] else "50A"      # ø6,3 e maiores só no CA-50 (NBR 7480)
        # o aço escrito na tabela do TQS (OBRA-2 P35 N3 ø8 CA-50: a bitola existe nos dois aços)
        da_tabela = aco_da_tabela(dados, n, phi)
        if da_tabela in fe.BITOLAS and phi in fe.BITOLAS[da_tabela]:
            aco_f = da_tabela
        sobe, em_u = 0, False
        if f["codigo"] == 0 or dobrada:
            tipo = "arranque" if arranque else "longitudinal"
            c = dobrada or round(f["reto"] + f["dobra_ini"] + f["dobra_fim"])
            medidas, esp = (), None
            # EO.5a (Eng. Rodrigo, 07/12/2026, OBRA-3 P1): o TQS desenha o N5 φ10 C=295 do lance contínuo Superior →
            # Cobertura (325) com o pé 30 cm acima do Superior e o fim no topo; partindo do nível, sobrava um vão de
            # 30 cm sob a Cobertura. O pé fica onde o TQS o desenha (y do ferro × escala dos níveis do desenho)
            y0, y1 = y_do_piso.get(j - 1) if j else None, y_do_piso.get(j) if j else None
            if not arranque and y0 is not None and y1 is not None and y1 - y0 > 1e-6:
                sobe = round((y - y0) * (la.cota_topo - la.cota_base) * 100.0 / (y1 - y0))
                alt = (la.cota_topo - la.cota_base) * 100.0
                if dados.get("partes") and sobe > 0.5 * alt and sobe + c > alt:
                    # T.7c: a barra que nasce no alto do lance para emendar as do lance de cima (OBRA-7 PE3 lance 5: 5 ø12,5
                    # C=100 com o pé a 50 cm do piso de cima) não conta na seção do lance, como o chumbador do escritório
                    tipo, sobe = "chumbador", 0
                    abaixo = round(alt - (y - y0) * alt / (y1 - y0))
                    medidas = (abaixo, c - abaixo)
                sobe = sobe if 1 <= sobe < c else 0
        else:
            pts = f.get("poligono") or []
            if la.forma == "circular" and not arranque and len(_distintos(pts)) >= 6:
                # OBRA-9 P23 (11/12/2026, D-1986): no pilar circular o TQS desenha o estribo como um polígono de 10
                # lados; é o estribo circular do lance, com o diâmetro externo D − 2c do Estructo (hipótese: o
                # polígono do desenho só representa o círculo; sem o cobrimento no desenho, o vão do polígono)
                cob = dados.get("cobrimento")
                diam = la.b * 100.0 - 2.0 * cob if cob else max(_vao(pts))
                tipo, medidas = "estribo", (round(diam, 1),)
                # T.7e: o C da tabela do TQS (OBRA-2 P901, Ø25: 101 cm; o nosso, 94), até um traspasse de 20φ de diferença
                c = c_da_tabela(dados, n, phi, ap._comprimento_estribo_circular_cm(diam / 100.0, phi, aco_f), 2.0 * phi)
                esp = _espacamento(dados, _base_do_lance(y_do_piso, j), y_do_piso.get(j, 1e9))
            elif len(pts) not in (2, 4) or arranque:
                avisos.append(f"N{n}: ferro poligonal do TQS fora do lance ou com {len(pts)} vértices; não importado")
                continue
            else:
                w, h = _vao(pts)
                if len(pts) == 4:
                    tipo = "estribo"
                    if secao or la.forma != "retangular":      # T.7f: cada perna tem o seu estribo, na direção dela
                        largura, altura = _lados(pts)
                        if secao and f.get("opostos"):
                            avisos.append(f"N{n}: dois estribos em U na seção que não é retângulo, desenhados fechados (D-4526)")
                    else:
                        largura, altura = (max(w, h), min(w, h)) if la.b >= la.h else (min(w, h), max(w, h))
                        em_u = _dois_em_u(dados, f, largura, altura, aco_f)
                    if em_u:                                   # (costas, perna), como o do pilar-parede do Estructo
                        largura, altura = max(largura, altura), min(largura, altura)
                    medidas = (round(largura, 1), round(altura, 1))
                    comprimento = ap._comprimento_estribo_aberto_cm if em_u else ap._comprimento_estribo_cm
                    c = c_da_tabela(dados, n, phi, comprimento(largura / 100.0, altura / 100.0, phi, aco_f))
                else:
                    tipo = "grampo"
                    comprido = math.dist(*pts)                 # o inclinado também (T.7j): não é o maior vão da caixa dele
                    medidas = (round(comprido, 1),)
                    c = c_da_tabela(dados, n, phi, ap._comprimento_grampo_cm(comprido / 100.0, phi, aco_f))
                esp = _espacamento(dados, _base_do_lance(y_do_piso, j), y_do_piso.get(j, 1e9))
        g = grupos.setdefault(n, {"tipo": tipo, "phi": phi, "c": c, "medidas": medidas, "esp": esp, "lances": [],
                                  "qtds": [], "y": y, "j": j, "sobe": sobe, "aco": aco_f, "aberto": em_u,
                                  "trechos": [_lance_do_tqs(y, desenhadas) if desenhadas else None]})
        if (g["tipo"], g["phi"], g["c"]) != (tipo, phi, c):
            avisos.append(f"N{n}: representações diferentes no TQS ({g['tipo']} C={g['c']} e {tipo} C={c}); "
                          "fica a primeira")
            continue
        trecho = _lance_do_tqs(y, desenhadas) if desenhadas else None
        if la.nivel in g["lances"]:
            if (dados.get("partes") or secao) and tipo in ("estribo", "grampo"):
                # T.7c: no desenho de um lance só, a posição em dois lugares da seção soma (OBRA-7 P13 lance 3, N5: 13 × 24 duas
                # vezes = 624 na tabela do TQS)
                g["qtds"][g["lances"].index(la.nivel)] += qtd
            elif tipo in ("estribo", "grampo") and trecho not in g["trechos"]:
                # dois lances do TQS dentro de um do Estructo (P108 N1: 29 até o Hall e 9 dele à Cobertura): soma
                g["qtds"][g["lances"].index(la.nivel)] += qtd
                g["trechos"].append(trecho)
            continue                       # a mesma posição desenhada duas vezes no lance
        partes = [i] if arranque else vao(j)
        if tipo == "estribo" and f.get("secao"):
            for k in partes or [i]:
                secoes.setdefault(lances[k].nivel, f["secao"])
        if len(partes) > 1:
            # o lance do TQS cobre vários do Estructo (EO.5): a barra passa por todos (as mesmas barras, contadas uma
            # vez); estribos e grampos repartidos pela altura de cada um, o grampo pelas camadas do estribo
            alturas = [lances[k].cota_topo - lances[k].cota_base for k in partes]
            if tipo == "longitudinal":
                qs = [qtd] * len(partes)
                g.setdefault("passa", []).extend(lances[k].nivel for k in partes[1:])
                g["repetidas"] = g.get("repetidas", 0) + qtd * (len(partes) - 1)
            elif tipo == "grampo" and estribos_do_lance.get(j) and qtd % estribos_do_lance[j] == 0:
                qs = [qtd // estribos_do_lance[j] * q for q in dividir(estribos_do_lance[j], alturas)]
            else:
                m_c = max(1, int(f["mult"]))                                  # as camadas é que se repartem
                qs = [m_c * q for q in dividir(qtd // m_c, alturas)]
            for k, q in zip(partes, qs):
                if q > 0 and lances[k].nivel not in g["lances"]:
                    g["lances"].append(lances[k].nivel)
                    g["qtds"].append(q)
            continue
        g["lances"].append(la.nivel)
        g["qtds"].append(qtd)
    # T.10c2 (aceite do G11T, OBRA-3 P21/P22: o N6 12,5 C=282,5 desenhado no lance 3 sobe pelo 4, que não tem barra
    # nenhuma desenhada nele): o TQS desenha a barra no lance em que ela nasce; o lance de cima sem longitudinal fica
    # com a barra que vem de baixo, quando ela cobre mais da metade dele (do pé do lance em que nasce, pelas cotas do
    # Estructo)
    ordem_lances = list(lances)
    # EO.5 (OBRA-3 P22: N4 4 ø10 C=234,5 em y = 266,5, 44 unidades acima do piso 2): a barra nasce no y dela, não no pé
    # do lance; com a escala do desenho, 13,95 + 44 · 2,0 / 100 + 2,345 = 17,175 m, passa do meio da 03-COBERTURA
    previas = sorted(r for r in _razoes(lances, y_do_piso, mapa) if r > 0)
    escala_previa = previas[len(previas) // 2] if previas else None
    com_longas = {nv for g in grupos.values() if g["tipo"] == "longitudinal" for nv in g["lances"]}
    for n, g in sorted(grupos.items()):
        if g["tipo"] != "longitudinal" or len(g["lances"]) != 1:
            continue
        i0 = next((i for i, la in enumerate(ordem_lances) if la.nivel == g["lances"][0]), None)
        if i0 is None:
            continue
        abaixo = [k for k in mapa if k < (g.get("j") or 0)] or ([0] if 0 in y_do_piso else [])
        sobe = 0.0
        if escala_previa and abaixo and g.get("y") is not None:
            sobe = max(0.0, g["y"] - y_do_piso[max(abaixo)]) * escala_previa / 100.0
        fim = ordem_lances[i0].cota_base + sobe + g["c"] / 100.0
        for la in ordem_lances[i0 + 1:]:
            if la.nivel in com_longas or fim < 0.5 * (la.cota_base + la.cota_topo):
                break
            g["lances"].append(la.nivel)
            g["qtds"].append(g["qtds"][0])
            g["fisicas"] = g["qtds"][0]       # as mesmas barras: a relação conta uma vez
            com_longas.add(la.nivel)
            avisos.append(f"N{n}: desenhada no lance {g['lances'][0]} e sobe pelo {la.nivel}, que não tem barra "
                          "desenhada no TQS; vale nos dois (T.10c2)")
    # duas posições longitudinais no mesmo lance e menos barras no de cima: a mais curta morre no topo do lance (P5
    # N2, C=333 no lance de 335; regra das barras sem par acima, Eng. Rodrigo 19/11/2026)
    ordem = [la.nivel for la in lances]
    morrem = set()
    for nivel in ordem:
        aqui = [(g["c"], n) for n, g in grupos.items() if g["tipo"] == "longitudinal" and g["lances"] == [nivel]]
        if len(aqui) > 1:
            morrem |= {n for _c, n in sorted(aqui)[:-1]}
    def _um_pe(g) -> bool:
        # um lance só, ou a mesma barra subindo pelo de cima (T.10c2, «fisicas»): o pé é um só, no lance de baixo.
        # OBRA-3 R02 P21/P22 (Eng. Rodrigo, 08/12/2026: «no P22 a barra não deve ir até a cobertura?»): o N6 φ10
        # C=234,5 nasce 88 cm acima do Superior (y 266,5 no desenho, piso 2 em 222,5, escala 2) e chega ao topo da
        # Cobertura; sem o pé, partia do Superior e parava 9 cm acima do Hall
        return len(g["lances"]) == 1 or "fisicas" in g

    # o pé acima do nível vai como o grupo da emenda alternada (FR.2b, D-1160: medidas_cm = (quanto sobe,)), que o
    # detalhe e a colocação já desenham assim, cotado à esquerda
    posicoes = tuple(ap.PosicaoPilar(n, g["tipo"], g["phi"], int(g["c"]),
                                     g.get("fisicas", sum(g["qtds"]) - g.get("repetidas", 0)),
                                     list(g["lances"]),
                                     (g["sobe"],) if g.get("sobe") and (_um_pe(g) or dados.get("partes")) else g["medidas"],
                                     g["esp"], list(g["qtds"]), morre=n in morrem,
                                     alternada=bool(g.get("sobe")) and (_um_pe(g) or bool(dados.get("partes"))),
                                     aberto=g.get("aberto", False), passa=tuple(g.get("passa", ())))
                     for n, g in sorted(grupos.items())) + tuple(topo)
    # lances sem armadura no desenho do TQS (P2 «Pilar sem dimensionamento» no lance 1): ficam as posições do Estructo
    # nesses lances, numeradas depois das do TQS
    if so_tqs.ativo() and dados.get("partes"):
        # T.7c: o lance sem desenho no pilar detalhado lance a lance (OBRA-7 P1, lance 3 de 50 cm) não tem estribo: a barra que
        # vem de baixo passa por ele, mas ele fica fora do detalhe, como no TQS, que também não o desenha
        com_estribo = {nv for p in posicoes if p.tipo == "estribo" for nv in p.lances}
        posicoes = tuple(replace(p, lances=[nv for nv in p.lances if nv in com_estribo],
                                 quantidades=[q for nv, q in zip(p.lances, p.quantidades) if nv in com_estribo])
                         for p in posicoes if any(nv in com_estribo for nv in p.lances))
    com_tqs = {nv for p in posicoes for nv in p.lances}
    sem_tqs = [la.nivel for la in lances if la.nivel not in com_tqs]
    if so_tqs.ativo() and not com_tqs:
        # T.7e: só com as armaduras do TQS, o lance que ele não desenhou sai do detalhe em vez de levar a do Estructo (no
        # meio do pilar, a prumada se parte nele: `pilar_detalhe`)
        raise so_tqs.ErroSoTQS("sem armadura do TQS lida nos lances")
    proximo = max([int(f["n"]) for f in dados.get("ferros", [])] + [0]) + 1     # sem repetir nenhum N do TQS
    extras = []
    for p in arm.posicoes if not so_tqs.ativo() else ():
        pares = [(nv, q) for nv, q in zip(p.lances, p.quantidades) if nv in sem_tqs]
        if pares and (p.tipo != "arranque" or not any(q.tipo == "arranque" for q in posicoes)):
            extras.append(replace(p, numero=proximo, lances=[nv for nv, _q in pares],
                                  quantidades=[q for _nv, q in pares], quantidade=sum(q for _nv, q in pares)))
            proximo += 1
    posicoes = posicoes + tuple(extras)
    novos = []
    for i_la, la in enumerate(lances):
        def doz(tipo, nivel=la.nivel):
            return [(p, q) for p in posicoes if p.tipo == tipo for nv, q in zip(p.lances, p.quantidades)
                    if nv == nivel]
        longas, estribos, grampos = doz("longitudinal"), doz("estribo"), doz("grampo")
        estribos.sort(key=lambda pq: not pq[0].aberto)
        if not longas:
            # OBRA-3 R02 P16 (Eng. Rodrigo, 08/12/2026): lance 1 sem longitudinal própria no desenho do TQS; as barras
            # dele são as do arranque, que passa o lance inteiro (N1 C=190 de y=−20 no térreo de 1,00 m). Sem isto a
            # seção ficava com o arranjo do dimensionamento do Estructo (26 barras)
            longas = doz("arranque")
        elif dados.get("partes"):
            # T.7c (OBRA-7 P14: N1 18 ø25 C=380 com o pé 100 abaixo do piso e N2 2 ø25 C=275 a partir dele, no lance de 180):
            # a barra da fundação que passa do topo do lance conta na seção com a que parte do nível
            # (as medidas são as do desenho do TQS, em cm: o lance do Estructo pode ter outra altura até o fim desta função)
            pes = {int(f["n"]): f["y"] for f in dados["ferros"] if f["codigo"] == 0 and f.get("y") is not None and f["y"] < marcas[0][1]}
            topo = marcas[1][1] if len(marcas) > 1 else math.inf
            longas = longas + [(p, q) for p, q in doz("arranque") if pes.get(p.numero, -math.inf) + p.comprimento_cm > topo + 1.0]
        if la.nivel in sem_tqs:
            avisos.append(f"lance {la.nivel}: sem armadura no desenho do TQS; "
                          + ("fora do detalhe" if so_tqs.ativo() else "fica a do Estructo"))
            novos.append(la)
            continue
        if so_tqs.ativo() and i_la not in compostas and la.forma not in ("retangular", "circular"):
            raise so_tqs.ErroSoTQS(f"a seção do lance {la.nivel} não foi lida do desenho do TQS: importe de novo o projeto do TQS")
        mud = {}
        if longas:
            n_tqs = sum(q for _p, q in longas)
            bitolas = {p.bitola_mm for p, _q in longas}
            if len(bitolas) > 1:
                avisos.append(f"lance {la.nivel}: bitolas {sorted(bitolas)} no TQS; a seção do Estructo usa a maior")
            mud.update(n_barras=n_tqs, bitola_mm=max(bitolas), bitola_canto_mm=None)
            if i_la in compostas:
                mud.update(_campos_da_secao(compostas[i_la], float(dados.get("cobrimento") or 0.0)))
                if (simbolos := len(mud["barras_xy"])) != n_tqs:
                    avisos.append(f"lance {la.nivel}: {simbolos} símbolos de barra na seção do TQS e {n_tqs} barras na relação")
            elif la.forma == "retangular":
                camadas = estribos[0][1] // (2 if estribos[0][0].aberto else 1) if estribos else 0
                g_camada = round(sum(q for _p, q in grampos) / camadas) if camadas else 0
                mud.update(_secao_do_lance(la, n_tqs, secoes.get(la.nivel), g_camada, {p.medidas_cm[0] for p, _q in grampos}))
        if estribos:
            p_e = estribos[0][0]
            mud["estribo_mm"] = p_e.bitola_mm
            aco_e = grupos.get(p_e.numero, {}).get("aco") or ("60A" if p_e.bitola_mm in fe.BITOLAS["60A"] else "50A")
            mud["aco_estribo"] = "CA-60" if aco_e == "60A" else "CA-50"
            j = piso_do_lance(la.nivel)
            esp = _espacamento(dados, _base_do_lance(y_do_piso, j), y_do_piso.get(j, 1e9)) if j else None
            if esp or p_e.espacamento_cm:            # o do lance (P3: c/14 no lance 1, c/12 nos de cima)
                mud["s_estribo"] = (esp or p_e.espacamento_cm) / 100.0
        novos.append(replace(la, **mud))
    # escala da elevação (1:35 numa folha 1:20 no Mod-Padrão): altura do lance do Estructo / vão entre os pisos no
    # desenho, nos lances de cima (o primeiro pode descer abaixo do nível da fundação, DFS do pilar no LDF)
    razoes = []
    # (EO.5) pelos pisos marcados e casados: o lance do TQS vai do piso marcado abaixo ao de cima
    for a, b in pairwise(sorted(mapa)):
        if y_do_piso[b] - y_do_piso[a] > 1e-6:
            razoes.append((lances[mapa[b]].cota_topo - lances[mapa[a]].cota_topo) * 100.0 / (y_do_piso[b] - y_do_piso[a]))
    if (acima or not razoes) and 1 in mapa and 0 in y_do_piso and y_do_piso[1] - y_do_piso[0] > 1e-6:
        # T.7b: a base do pilar que nasce acima é um piso do edifício, então o primeiro trecho também dá a escala; no
        # pilar de um lance só da fundação ele é o único (sem escala, o arranque saía com o embutimento zero)
        razoes.append((lances[mapa[1]].cota_topo - lances[0].cota_base) * 100.0 / (y_do_piso[1] - y_do_piso[0]))
    escala = sorted(razoes)[len(razoes) // 2] if razoes else None
    lida = float(dados.get("escala") or 0.0)
    if acima and escala and 1 in mapa and 1 / DESVIO_ESCALA < lida / escala < DESVIO_ESCALA:
        # o pilar que nasce numa viga acima ou abaixo do nível do piso: vale a altura do desenho (OBRA-3 P108: 265 cm, a
        # barra de 270 passa 5 do topo; com os 325 do nível do Superior ela parava 55 cm antes)
        escala = lida
        base = lances[mapa[1]].cota_topo - (y_do_piso[1] - y_do_piso[0]) * escala / 100.0
        la = novos[0]
        if abs(base - la.cota_base) > 0.005 and base < la.cota_topo - 0.05:
            avisos.append(f"lance {la.nivel}: o pilar nasce {abs(base - la.cota_base) * 100:.0f} cm "
                          f"{'acima' if base > la.cota_base else 'abaixo'} do nível do piso no desenho do TQS; fica o do TQS")
            novos[0] = replace(la, cota_base=round(base, 4))
    i1 = None if acima else lance_estructo(1)
    if escala and i1 is not None and 0 in y_do_piso and 1 in y_do_piso:
        # P1 do Mod-Padrão: 335 no TQS (300 de pé-direito e o DFS 35 do pilar na fundação), 300 no Estructo
        alt = round((y_do_piso[1] - y_do_piso[0]) * escala)
        la = novos[i1]
        if la.nivel not in sem_tqs and abs(alt - (la.cota_topo - la.cota_base) * 100.0) > 0.5:
            avisos.append(f"lance {la.nivel}: {alt} cm no desenho do TQS e {(la.cota_topo - la.cota_base) * 100:.0f} "
                          "no Estructo (o pilar nasce abaixo do nível da fundação); fica o do TQS")
            novos[i1] = replace(la, cota_base=la.cota_topo - alt / 100.0)
    extra_arm = {"numeracao_fixa": True}
    ys_arr = [f["y"] for f in dados.get("ferros", []) if f["codigo"] == 0 and f.get("y") is not None
              and _lance_do_tqs(f["y"], marcas) == 0]
    if escala and ys_arr and 0 in y_do_piso:
        # no pilar desenhado lance a lance o desenho já está em cm (T.7c): a altura do lance do Estructo não entra na conta
        cm = 1.0 if dados.get("partes") else escala
        # arranque do TQS: embutimento = o quanto a barra desce abaixo do piso 0 (P1: 41 cm, C=81); estribos e grampos
        # dentro da fundação pelas faixas abaixo do piso 0 (P1: c/12 de −36 a 0 → 3, somados no lance 1 pelo TQS)
        # T.7j: o gancho do pé é o do TQS; reto lá, reto aqui (saía com os 20 cm do critério, e o topo 20 cm mais baixo). A
        # armação guarda um gancho só: vale o do arranque de mais barras
        maior = max((f for f in dados["ferros"] if f["codigo"] == 0 and f.get("y") is not None
                     and _lance_do_tqs(f["y"], marcas) == 0), key=lambda f: int(f["qtd"]))
        extra_arm["gancho_arranque_cm"] = round(maior.get("dobra_ini") or 0.0)
        extra_arm["embutimento_arranque"] = round((y_do_piso[0] - min(ys_arr)) * cm) / 100.0
        n_fund = 0
        for y1, y2, esp in dados.get("faixas", []):
            if esp and y1 < y_do_piso[0] - 1e-6:
                n_fund += math.ceil(round((min(y2, y_do_piso[0]) - y1) * cm) / esp - 1e-6)   # cm inteiros
        extra_arm["estribos_fundacao"] = n_fund
        extra_arm["grampos_fundacao"] = True
    if so_tqs.ativo():
        novos = [la for la in novos if la.nivel not in sem_tqs]
    return novos, replace(arm, posicoes=posicoes, pendencias=tuple(arm.pendencias) + tuple(avisos),
                          **extra_arm), avisos
