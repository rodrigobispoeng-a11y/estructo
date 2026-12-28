"""Fatia 5 de lajes (22/11/2026): detalhamento das lajes treliçadas no padrão das pranchas do escritório. Sem Qt.

Pedido do Eng. Rodrigo (22/11/2026 10h08, Cuiabá): «faça o detalhamento idêntico ao modelo fornecido». O modelo são as
pranchas 015 (armadura positiva) e 016 (armadura negativa) de laje treliçada do escritório (guardadas só na pasta
privada do projeto, nunca no repositório; D-449). As medidas abaixo foram tiradas dos DXFs delas, em mm de papel:

- planta «Armadura positiva» (015): a forma ao fundo, os blocos de enchimento em linha fina (cinza no PDF), cada vigota
  como retângulo da base entre as faces das vigas e, dentro de cada viga, o apoio (LapE, LapD) em 4 linhas paralelas
  (as bordas e duas internas, ≡); o tipo da vigota («VT1A», 2 mm) em cada vigota, a 6 mm da face de início e a 0,5 mm
  da borda (em cima, ou à esquerda com a vigota em y); nome da laje (3,2 mm) e, embaixo, «h=16» (2,4 mm);
  vigotas justapostas (sob alvenaria, P.14e) lado a lado, cada uma com o seu tipo;
- «Projeto de fabricação de vigotas treliçadas — Sem escala» (015): grade de 3 pares de colunas (26 + 74 mm) e linhas de
  40 mm; em cada célula o tipo (3 mm), a laje e «N Unidades»; o esquema da treliça (base de 55 × 6 mm, banzo inferior
  com 3 mm além da base e pontas de 3 mm, zigue-zague de 16 trechos com 4 mm de altura) e «1 N1 TR12645 - 259»; a
  adicional reta com as dobras de 3 mm, o comprimento reto em cima, «1 N2 ø 5 C=269» embaixo e as dobras («5») de lado;
  a cota LapE | Liv | LapD com tiques a 45°;
- «Relação de blocos de enchimento» e «Estimativa de consumo de blocos» (015): letras A…Z, BA… por medida (inteiros
  primeiro, depois comprimento e largura decrescentes), quantidade e medidas em cm, sob o nome do enchimento;
  inteiros, cortados e total;
- «Tabela de Vigotas Treliçadas» (016): título dentro da moldura, grupos Dados / Vãos-Apoios / Armação Treliçada /
  Armadura Adicional (1), nomes com as unidades embaixo, a laje numa célula só por laje;
- tabela de aço das vigotas (016) pelo módulo único `tabela_aco`: «VT1A   (X7)» com a treliça (POS 1, sem bitola) e a
  adicional (POS 2), e o resumo com a treliça em m e kgf (sem perdas, como a prancha);
- «Detalhe genérico de emenda das telas soldadas» e o resumo da tela (016), com a tela do critério
  `lajes_trelicada_tela` em toda laje treliçada (D-448).

Coordenadas: as do modelo (m), em 1:E; os quadros e tabelas em mm de papel × E/1000.
"""
from __future__ import annotations

import copy
import math
from collections import Counter

from estructo.aplicacoes import laje_desenho as ld
from estructo.desenho import documento as dd
from estructo.desenho import ferros as fe
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.fonte_romans import largura_do_texto

N_VIGOTA, N_TIPO_VIGOTA, N_ENCHIMENTO, N_TABELA, N_TABELA_TEXTO = 245, 246, 248, 230, 231
N_TRELICA, N_TELA = 247, 249
NIVEIS_MONTAGEM = ld.NIVEIS + ((N_VIGOTA, "Vigotas treliçadas"), (N_TIPO_VIGOTA, "Tipos das vigotas"),
                               (N_ENCHIMENTO, "Enchimentos"))
NIVEIS_TABELA = ((N_TABELA, "Linhas da tabela"), (N_TABELA_TEXTO, "Textos da tabela"), (ld.N_TITULO, "Título"),
                 (N_TRELICA, "Treliças e adicionais"), (N_TELA, "Tela soldada"), (N_ENCHIMENTO, "Enchimentos"))
TIPO_MONTAGEM = TIPO_TABELA = "armadura_laje"     # o formato fica em `aplicacao`

# planta (015)
TIPO_VIGOTA_MM = 2.0
AFASTA_TIPO_MM = 0.5            # do texto do tipo até a borda da vigota
INICIO_TIPO_MM = 6.0            # da face de início da vigota até o começo do texto do tipo
NOME_LAJE_MM, H_LAJE_MM, ENTRE_NOME_H_MM = 3.2, 2.4, 4.1
LINHAS_APOIO = 4                # o apoio dentro da viga: as duas bordas e duas linhas internas

# tabela de vigotas (016): colunas (cabeçalho, unidade, largura mm)
COLUNAS_VIGOTAS = (("Laje", "", 15.0), ("Vigota", "", 13.0), ("No", "", 7.0), ("LapE", "cm", 15.0),
                   ("Liv", "cm", 18.0), ("LapD", "cm", 15.0), ("Ltot", "cm", 18.0), ("Treliça", "", 23.0),
                   ("Unit", "cm", 16.0), ("Total", "cm", 20.0), ("No", "bar", 9.0), ("%%c", "mm", 16.0),
                   ("DE", "cm", 11.0), ("DD", "cm", 11.0), ("Unit", "cm", 19.0), ("Total", "cm", 19.5))
GRUPOS_VIGOTAS = (("Dados", 0, 3), ("Vãos / Apoios", 3, 7), ("Armação Treliçada", 7, 10),
                  ("Armadura Adicional (1)", 10, 16))
TITULO_VIGOTAS_MM, GRUPO_MM, CABECALHO_VIGOTAS_MM, LINHA_VIGOTAS_MM = 5.0, 5.0, 7.0, 4.0
TEXTO_MM, TITULO_TABELA_MM = 2.0, 2.5
NOTA_VIGOTAS = "(1) Armadura adicional na base da vigota, reta no comprimento Ltot com dobras DE e DD de 10ø"

# projeto de fabricação (015)
FAB_ROTULO, FAB_DESENHO, FAB_LINHA, FAB_PARES, FAB_TITULO = 26.0, 74.0, 40.0, 3, 10.0
FAB_BASE = (9.43, 64.43)        # x da base da treliça na coluna do desenho
FAB_PONTA = 3.0                 # banzo inferior e adicional além da base; pontas e dobras de 3 mm
FAB_TRECHOS, FAB_ALTURA_ZIGUE = 16, 4.0

# relação de blocos (015)
REL_COLUNAS = (0.0, 27.84, 39.5, 57.5, 75.5, 93.5)
REL_TITULO, REL_CABECALHO, REL_FABRICANTE, REL_LINHA = 7.1, 13.13, 4.37, 3.5
EST_COLUNAS = (0.0, 70.0, 90.0, 110.0, 130.0)
EST_TITULO, EST_CABECALHO, EST_LINHA = 7.1, 6.0, 5.0

# tela soldada (016): designação → (ø mm, espaçamento cm, kg/m²): o catálogo das telas quadradas fica no domínio
# (`lajes.nervurada.TELAS_Q`; Q61 = 0,97 kg/m² confere com a prancha 016, as demais a conferir, D-448)
from estructo.lajes.nervurada import TELAS_Q as TELAS  # noqa: E402


def _linha(nivel, a, b):
    return dd.ObjetoDesenho(nivel=nivel, primitiva=Primitiva("Linha", [tuple(a), tuple(b)]))


def _poli(nivel, pts, fechada=False):
    return dd.ObjetoDesenho(nivel=nivel, primitiva=Primitiva("Polilinha", [tuple(p) for p in pts], fechada=fechada))


def _txt(objetos, nivel, texto, x, y, h, alinhar="e", angulo=0.0, mm=1.0):
    """Texto de base em y; `alinhar`: "e" começa em x, "c" centrado em x, "d" termina em x (ao longo do texto)."""
    if texto in (None, ""):
        return
    texto = str(texto).replace("%%c", "ø")
    w = largura_do_texto(texto, h) * mm
    dx = {"e": 0.0, "c": -w / 2, "d": -w}[alinhar]
    if angulo:
        a = math.radians(angulo)                     # o documento guarda o ângulo em radianos
        objetos.append(ld._texto(nivel, texto, (x + dx * math.cos(a), y + dx * math.sin(a)), h, a))
    else:
        objetos.append(ld._texto(nivel, texto, (x + dx, y), h))


QUADRO_TITULO_MM, QUADRO_LINHA_MM, QUADRO_CABECALHO_MM, QUADRO_TEXTO_MM = 5.0, 4.0, 7.0, 2.0


def quadro_simples(objetos, titulo: str, colunas, linhas, x0: float, topo: float, mm: float) -> float:
    """Quadro com título, `colunas` (cabeçalho, segunda linha, largura mínima em mm) e as `linhas` de textos, com o canto de cima à
    esquerda em (`x0`, `topo`); a linha de primeira célula vazia continua o grupo de cima. Devolve o fundo dele."""
    xs = [0.0]
    for k, (_a, _b, w) in enumerate(colunas):
        xs.append(xs[-1] + max(w, 3.0 + max(largura_do_texto(linha[k], QUADRO_TEXTO_MM) for linha in linhas)))
    y1 = QUADRO_TITULO_MM + QUADRO_CABECALHO_MM
    fundo = y1 + QUADRO_LINHA_MM * len(linhas)

    def reta(a, b):
        objetos.append(_linha(N_TABELA, (x0 + a[0] * mm, topo - a[1] * mm), (x0 + b[0] * mm, topo - b[1] * mm)))
    for y in (0.0, QUADRO_TITULO_MM, y1, *(y1 + QUADRO_LINHA_MM * (k + 1) for k in range(len(linhas)) if k == len(linhas) - 1 or linhas[k + 1][0])):
        reta((0.0, y), (xs[-1], y))
    for x in (xs[0], xs[-1]):
        reta((x, 0.0), (x, fundo))
    for x in xs[1:-1]:
        reta((x, QUADRO_TITULO_MM), (x, fundo))

    def texto(t, x, y, h=QUADRO_TEXTO_MM):
        _txt(objetos, N_TABELA_TEXTO, t, x0 + x * mm, topo - y * mm, h, "c", mm=mm)
    texto(titulo, xs[-1] / 2, QUADRO_TITULO_MM - 1.2, TITULO_TABELA_MM)
    for k, (cima, baixo, _w) in enumerate(colunas):
        meio = (xs[k] + xs[k + 1]) / 2
        if baixo:
            texto(cima, meio, QUADRO_TITULO_MM + 3.0)
            texto(baixo, meio, QUADRO_TITULO_MM + 6.2)
        else:
            texto(cima, meio, QUADRO_TITULO_MM + QUADRO_CABECALHO_MM / 2 + QUADRO_TEXTO_MM / 2)
        for n, linha in enumerate(linhas):
            texto(linha[k], meio, y1 + QUADRO_LINHA_MM * (n + 1) - (QUADRO_LINHA_MM - QUADRO_TEXTO_MM) / 2)
    return topo - fundo * mm


def _tracejado(objetos, nivel, a, b, traco, vazio):
    """Linha tracejada em segmentos (traço e vazio em m)."""
    comp = math.dist(a, b)
    if comp <= 0:
        return
    u = ((b[0] - a[0]) / comp, (b[1] - a[1]) / comp)
    s = 0.0
    while s < comp - 1e-9:
        e = min(s + traco, comp)
        objetos.append(_linha(nivel, (a[0] + u[0] * s, a[1] + u[1] * s), (a[0] + u[0] * e, a[1] + u[1] * e)))
        s = e + vazio


def _forma_da_laje(pavimento, lp):
    laje = next((x for x in pavimento.lajes if x.id == lp.laje_id), None)
    return laje.nervura.forma if laje is not None and laje.nervura is not None else None


def _base_vigota(pavimento, lp) -> float:
    """Largura da vigota NA PLANTA: a nervura em cima, entre os blocos (9 cm na vigota de sapata 13 × 3 cm; Eng.
    Rodrigo, 22/11/2026, e prancha 015). A sapata (base da vigota, intereixo − largura inferior do bloco, D-96) fica
    por baixo dos blocos, que se apoiam nela."""
    forma = _forma_da_laje(pavimento, lp)
    return max(forma.intereixo_x - forma.vazio_superior_x, 0.0) if forma is not None else 0.09


# --------------------------------------------------------------------------------------------- planta (015)
def _faixas_das_justapostas(coords, intereixo: float) -> dict:
    """{coord arredondada: (centro desenhado, largura desenhada)} das vigotas justapostas: encostadas, cada uma com o
    passo do grupo (vão entre os blocos / n), como a planta positiva do TQS (OBRA-2 025, VT105B e VT116E: 3 × 11,7 cm
    no vão de 35 cm; escolha do Eng. Rodrigo no cartão de 10/12/2026). Vigota sozinha fica de fora."""
    cs = sorted({round(c, 4) for c in coords})
    grupos, atual = [], []
    for c in cs:
        if atual and c - atual[-1] < 0.5 * intereixo:
            atual.append(c)
        else:
            if len(atual) > 1:
                grupos.append(atual)
            atual = [c]
    if len(atual) > 1:
        grupos.append(atual)
    saida = {}
    for g in grupos:
        passo = (g[-1] - g[0]) / (len(g) - 1)
        for c in g:
            saida[c] = (c, passo)
    return saida


def _vigota_em_planta(objetos, tr, tipo, coord: float, base: float, mm: float, inicio: float | None = None,
                      desenho: tuple | None = None) -> None:
    """Retângulo da base entre as faces das vigas, o apoio em 4 linhas dentro de cada viga e o tipo ao lado. A vigota
    cortada por shaft (S.5) vai de `inicio` ao fim do vão livre dela, com o apoio dentro da nervura transversal."""
    f0, f1 = tr.painel.faces(tr.direcao)
    if inicio is not None:
        f0, f1 = inicio, inicio + tipo.liv / 100.0
    if desenho is not None:            # justaposta: centro e largura vistos em planta (`_faixas_das_justapostas`)
        coord, base = desenho
    h = base / 2

    def pt(u, v):
        return (u, v) if tr.direcao == "x" else (v, u)

    objetos.append(_poli(N_VIGOTA, [pt(f0, coord - h), pt(f1, coord - h), pt(f1, coord + h), pt(f0, coord + h)],
                         True))
    for i in range(LINHAS_APOIO):
        v = coord - h + i * base / (LINHAS_APOIO - 1)
        if tipo.lap_e > 0:
            objetos.append(_linha(N_VIGOTA, pt(f0 - tipo.lap_e / 100.0, v), pt(f0, v)))
        if tipo.lap_d > 0:
            objetos.append(_linha(N_VIGOTA, pt(f1, v), pt(f1 + tipo.lap_d / 100.0, v)))
    u = f0 + INICIO_TIPO_MM * mm
    # em cima (x) ou à esquerda (y), como na prancha; a vigota encostada na viga desse lado leva o tipo do outro lado,
    # para o texto não entrar na viga
    t0, t1 = tr.painel.faces("y" if tr.direcao == "x" else "x")
    alto = (AFASTA_TIPO_MM + TIPO_VIGOTA_MM) * mm
    if tr.direcao == "x":
        y = coord + h + AFASTA_TIPO_MM * mm
        if coord + h + alto > t1 + 1e-6:
            y = coord - h - alto
        objetos.append(ld._texto(N_TIPO_VIGOTA, tipo.nome, (u, y), TIPO_VIGOTA_MM))
    else:
        x = coord - h - AFASTA_TIPO_MM * mm
        if coord - h - alto < t0 - 1e-6:
            x = coord + h + alto
        objetos.append(ld._texto(N_TIPO_VIGOTA, tipo.nome, (x, u), TIPO_VIGOTA_MM, math.pi / 2))


def _nome_horizontal(objetos, nome: str, h_texto: str | None, centro, mm: float) -> None:
    """Nome da laje com o «h=» embaixo, na horizontal, a caixa do par centrada em `centro` (m)."""
    w = max(largura_do_texto(nome, NOME_LAJE_MM),
            largura_do_texto(h_texto, H_LAJE_MM) if h_texto else 0.0) * mm
    alto = ((ENTRE_NOME_H_MM if h_texto else 0.0) + NOME_LAJE_MM) * mm
    x0, y_h = centro[0] - w / 2, centro[1] - alto / 2
    objetos.append(ld._texto(ld.N_NOME, nome, (x0, y_h + (ENTRE_NOME_H_MM * mm if h_texto else 0.0)), NOME_LAJE_MM))
    if h_texto:
        objetos.append(ld._texto(ld.N_NOME, h_texto, (x0, y_h), H_LAJE_MM))


def _caixa_texto_girado(p, texto: str, tam_mm: float, mm: float, angulo: float) -> tuple:
    """(x0, y0, x1, y1), m, do texto de `tam_mm` (papel) inserido em `p` (canto de baixo à esquerda), girado de `angulo`
    rad; `mm` = m do modelo por mm de papel."""
    w, altura = largura_do_texto(texto, tam_mm) * mm, tam_mm * mm
    c, s = math.cos(angulo), math.sin(angulo)
    cantos = [(p[0] + u * c - v * s, p[1] + u * s + v * c) for u, v in ((0, 0), (w, 0), (0, altura), (w, altura))]
    return (min(q[0] for q in cantos), min(q[1] for q in cantos), max(q[0] for q in cantos), max(q[1] for q in cantos))


def _vigotas_do_tqs(objetos, dados: dict, com_nome: set, mm: float, xs: list, ys: list) -> list:
    """As vigotas e os tipos da planta positiva do TQS (`tqs.vigotas_tqs`, cm da planta → m), e
    o nome e a espessura de toda laje que o TQS detalhou, na posição e no ângulo da planta dele (entrega 017: L101 e L103
    na horizontal; L108 e L113 da OBRA-3 R02 o Estructo nem processa)."""
    from estructo.tqs import vigotas_tqs as vt

    def m(p):
        return (p[0] / 100.0, p[1] / 100.0)
    for v in dados.get("vigotas", ()):
        pts = [m(q) for q in vt.contorno(v)]
        objetos.append(_poli(N_VIGOTA, pts, True))
        xs += [q[0] for q in pts]
        ys += [q[1] for q in pts]
        for a, b in vt.linhas_do_apoio(v, LINHAS_APOIO):
            objetos.append(_linha(N_VIGOTA, m(a), m(b)))
        objetos.append(ld._texto(N_TIPO_VIGOTA, v["nome"], m((v["x"], v["y"])), TIPO_VIGOTA_MM, v["angulo"]))
    # sem as letras e os círculos dos blocos de EPS na planta (pedido do Rodrigo, 09/12/2026): a letra fica só na
    # relação de blocos
    nomes = dados.get("nomes", ())
    do_tqs = {t["laje"] for t in dados.get("tipos", ())}
    grupos = []
    for i, n in enumerate(nomes):
        laje = n["texto"] if n["texto"].startswith("L") else None
        if laje is None or laje not in do_tqs:
            continue
        prox = nomes[i + 1] if i + 1 < len(nomes) else None
        h_txt = prox if prox is not None and prox["texto"].startswith("h=") else None
        # Rodrigo 10/12/2026: título e dimensão SEMPRE na horizontal; o TQS deixa em pé na laje de vigotas em y (OBRA-9
        # L202): o par fica no centro do que o TQS escreveu, deitado
        caixas = [_caixa_texto_girado(m((n["x"], n["y"])), laje, NOME_LAJE_MM, mm, n["angulo"])]
        if h_txt is not None:
            caixas.append(_caixa_texto_girado(m((h_txt["x"], h_txt["y"])), h_txt["texto"], H_LAJE_MM, mm,
                                              h_txt["angulo"]))
        cx = (min(c[0] for c in caixas) + max(c[2] for c in caixas)) / 2
        cy = (min(c[1] for c in caixas) + max(c[3] for c in caixas)) / 2
        grupo: list = []
        _nome_horizontal(grupo, laje, h_txt["texto"] if h_txt is not None else None, (cx, cy), mm)
        objetos += grupo
        grupos.append(grupo)
    return grupos


def _afastar_nomes_dos_ferros(objetos, grupos, mm, folga_mm: float = 1.0, passo_mm: float = 1.0) -> None:
    """O nome e o h= de uma laje (posição da planta do TQS) que caem sobre o texto de um ferro descem ou sobem juntos,
    de 1 em 1 mm, até ficarem livres (OBRA-3 R02 019: «L103» sobre «C=850» da N1, que o Estructo escreve do outro lado
    da barra)."""
    from estructo.desenho import ferro_desenho as fd
    rot = []
    for o in objetos:
        if o.ferro is not None:
            for t in fd.representacao(o.ferro, mm * 1000.0, formato=fd.FORMATO_LAJE).textos:
                pts = ld._caixa_texto(t, mm, True)
                rot.append((min(q[0] for q in pts), min(q[1] for q in pts), max(q[0] for q in pts),
                            max(q[1] for q in pts)))
    f = folga_mm * mm

    def cruza(grupo):
        return any(c[0] < r[2] + f and r[0] - f < c[2] and c[1] < r[3] + f and r[1] - f < c[3]
                   for c in (_caixa(o.anotacao, mm) for o in grupo) for r in rot)
    for grupo in grupos:
        if not cruza(grupo):
            continue
        orig = [o.anotacao.pontos[0] for o in grupo]
        for k in range(1, 61):
            d = (k + 1) // 2 * passo_mm * mm * (-1 if k % 2 else 1)
            for o, (x, y) in zip(grupo, orig):
                o.anotacao.pontos = [(x, y + d)]
            if not cruza(grupo):
                break
        else:
            for o, p in zip(grupo, orig):
                o.anotacao.pontos = [p]


def _caixa(a, mm):
    pts = ld._caixa_texto(a, mm, False)
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def _afastar_tipos_dos_rotulos(objetos, mm, folga_mm: float = 1.0, passo_mm: float = 1.0, base: float = 0.09, ocupados=()) -> None:
    """O tipo da vigota que cai sobre o título de um pilar, ou sobre uma das caixas `ocupados`, anda ao longo da vigota (passos de 1 mm) até
    ficar livre."""
    rot = [_caixa(o.anotacao, mm) for o in objetos
           if o.anotacao is not None and o.anotacao.tipo == "Texto" and o.nivel in (ld.N_ROTULO, ld.N_NOME)] + list(ocupados)
    # S.5: nem sobre os textos dos ferros das nervuras dos shafts
    from estructo.desenho import ferro_desenho as fd
    for o in objetos:
        if o.ferro is not None:
            for t in fd.representacao(o.ferro, mm * 1000.0, formato=fd.FORMATO_LAJE).textos:
                pts = ld._caixa_texto(t, mm, True)
                rot.append((min(q[0] for q in pts), min(q[1] for q in pts), max(q[0] for q in pts),
                            max(q[1] for q in pts)))
    f = folga_mm * mm
    tipos: list = []        # os tipos já postos: só não podem SOBREPOR (encostar pode, como a planta do TQS)

    def cruza(c):
        return any(c[0] < r[2] + f and r[0] - f < c[2] and c[1] < r[3] + f and r[1] - f < c[3] for r in rot) or \
            any(c[0] < r[2] - 1e-9 and r[0] < c[2] - 1e-9 and c[1] < r[3] - 1e-9 and r[1] < c[3] - 1e-9 for r in tipos)
    for o in objetos:
        a = o.anotacao
        if o.nivel != N_TIPO_VIGOTA or a is None:
            continue
        vertical = abs(math.sin(a.angulo)) > 0.5
        x, y = a.pontos[0]
        if cruza(_caixa(a, mm)):
            # S.5: antes de andar, o outro lado da vigota (a chamada de um ferro ocupa o vão daquele lado)
            pulo = base + (2 * AFASTA_TIPO_MM + TIPO_VIGOTA_MM) * mm
            a.pontos = [(x + pulo, y)] if vertical else [(x, y - pulo)]
            if cruza(_caixa(a, mm)):
                a.pontos = [(x, y)]
            else:
                tipos.append(_caixa(a, mm))
                continue
        for _ in range(60):
            if not cruza(_caixa(a, mm)):
                break
            x, y = (x, y + passo_mm * mm) if vertical else (x + passo_mm * mm, y)
            a.pontos = [(x, y)]
        # OBRA-3 R02, 019 (09/12/2026): vigotas coladas (VT103A/VT103B/VT103A a 6 cm) tinham os tipos uns sobre os
        # outros; o tipo já posto passa a contar para os seguintes, que andam ao longo da vigota. Eng. Rodrigo
        # (10/12/2026): o texto fica sobre a própria vigota, como no TQS (VT105B ×3 da OBRA-2 lado a lado): entre tipos
        # só a sobreposição conta, sem a folga de 1 mm
        tipos.append(_caixa(a, mm))


def _caixa_do_texto(o, mm) -> list:
    """Retângulo (planta) ocupado por um texto horizontal ou vertical do documento."""
    from estructo.desenho.fonte_romans import largura_do_texto
    an = o.anotacao
    x, y = an.pontos[0]
    w, h = largura_do_texto(an.texto, an.altura_texto) * mm, an.altura_texto * mm
    if abs(math.sin(an.angulo or 0.0)) > 0.5:
        return [(x - h, y), (x, y), (x, y + w), (x - h, y + w)]
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _caixa_no_vazio(direcao, u, t, w, alto, vazio, folga=0.05) -> bool:
    """A caixa do nome da laje (centro u ao longo das vigotas, t na transversal) encosta no vazio (com folga)?"""
    if direcao == "x":
        x0, x1, y0, y1 = u - w / 2, u + w / 2, t - alto / 2, t + alto / 2
    else:
        x0, x1, y0, y1 = t - alto / 2, t + alto / 2, u - w / 2, u + w / 2
    vx = [q[0] for q in vazio]
    vy = [q[1] for q in vazio]
    return x0 < max(vx) + folga and x1 > min(vx) - folga and y0 < max(vy) + folga and y1 > min(vy) - folga


def nome_positiva(pavimento, docs_existentes=()) -> str:
    """«<pav> - Armadura positiva» (prancha 015); com a positiva das maciças no mesmo pavimento, «… das lajes
    treliçadas»."""
    nome = f"{pavimento.nome} - Armadura positiva"
    if any(getattr(d, "nome", "") == nome for d in docs_existentes):
        return f"{nome} das lajes treliçadas"
    return nome


def documento_montagem(edificio, pavimento, processadas: list, escala: int = ld.E, titulos_forma: bool = True,
                       nome: str | None = None) -> dd.DocumentoDesenho:
    """Planta «Armadura positiva» das lajes treliçadas `processadas` do `pavimento` (planta de montagem, 015)."""
    mm = escala / 1000.0
    objetos: list = []
    distribuicao: dict = {}
    rotulos_viga: list = []
    ld._forma(objetos, edificio, pavimento.id, mm, titulos_forma, rotulos_viga)
    xs, ys = [], []
    vazios = [list(a.contorno) for a in getattr(pavimento, "aberturas", ()) if len(a.contorno) >= 3]
    vazios += [list(f) for laje in pavimento.lajes for f in laje.furos if len(f) >= 3]
    # OBRA-3 R02 (019, cartão de 09/12/2026): a planta importada com as vigotas que o TQS detalhou leva as dele
    from estructo.tqs.vigotas_tqs import CHAVE as VIGOTAS_TQS
    tqs = ((getattr(pavimento, "armadura_lajes_tqs", None) or {}).get(ld.dm.INFERIOR) or {}).get(VIGOTAS_TQS) or {}
    vig_tqs = tqs.get("vigotas") or []
    do_tqs = {t["laje"] for t in tqs.get("tipos", ())}
    nomes_tqs = []
    if vig_tqs:
        nomes_tqs = _vigotas_do_tqs(objetos, tqs, {lp.nome for lp in processadas}, mm, xs, ys)
    for lp in processadas:
        tr, p = lp.trelicada, lp.painel
        xs += [p.x0, p.x1]
        ys += [p.y0, p.y1]
        base = _base_vigota(pavimento, lp)
        for c in lp.cubetas:                   # pegada = a largura de cima do bloco (enchimentos.pegada)
            objetos.append(_poli(N_ENCHIMENTO, c.contorno, True))
        for nerv in getattr(lp, "nervuras_aberturas", ()):     # S.5: nervuras transversais dos shafts
            objetos.append(_poli(N_VIGOTA, nerv, True))
        forma = _forma_da_laje(pavimento, lp)
        juntas = _faixas_das_justapostas([c for t in tr.tipos for c in t.coords],
                                         forma.intereixo_x if forma is not None else 0.49) if not vig_tqs else {}
        for tipo in (() if vig_tqs else tr.tipos):
            inicios = tipo.inicios or [None] * len(tipo.coords)
            for coord, inicio in zip(tipo.coords, inicios):
                _vigota_em_planta(objetos, tr, tipo, coord, base, mm, inicio, juntas.get(round(coord, 4)))
        if vig_tqs and lp.nome in do_tqs:   # o nome e o h= vêm da planta do TQS (`_vigotas_do_tqs`)
            continue
        # nome e espessura dentro do bloco do meio, entre as duas vigotas do meio
        cs = sorted({v.coord for v in tr.vigotas})
        k = max(len(cs) // 2, 1)
        texto = f"h={round(tr.secao.h * 100)}"
        w = max(largura_do_texto(lp.nome, NOME_LAJE_MM), largura_do_texto(texto, H_LAJE_MM)) * mm
        alto = (ENTRE_NOME_H_MM + NOME_LAJE_MM) * mm
        # S.5: o nome fica no meio de um bloco, entre duas vigotas, fora dos shafts, das nervuras transversais e dos
        # tipos das vigotas; sem shaft, o bloco do meio entre as duas vigotas do meio, como antes
        k_u = 0 if tr.direcao == "x" else 1
        f0, f1 = tr.painel.faces(tr.direcao)
        meios = sorted({round((min(q[k_u] for q in c.contorno) + max(q[k_u] for q in c.contorno)) / 2, 4)
                        for c in lp.cubetas}, key=lambda u: abs(u - (f0 + f1) / 2)) or [(f0 + f1) / 2]
        vaos = sorted(range(1, max(len(cs), 2)), key=lambda kk: abs(kk - k))
        tipos_txt = [_caixa_do_texto(o, mm) for o in objetos
                     if o.anotacao is not None and o.nivel == N_TIPO_VIGOTA]
        candidatos = [((cs[kk - 1] + cs[kk]) / 2 if len(cs) > 1 else cs[0] + tr.secao.intereixo / 2, u)
                      for u in meios for kk in vaos]
        t_meio = candidatos[0][0]
        candidatos.sort(key=lambda tu: (abs(tu[1] - (f0 + f1) / 2) > 0.6, abs(tu[0] - t_meio)))

        contorno = next(([tuple(map(float, q)) for q in x.contorno] for x in pavimento.lajes if x.id == lp.laje_id), [])

        def dentro(t, u, folga=0.0):
            x, y = (u, t) if tr.direcao == "x" else (t, u)
            dx, dy = w / 2 + folga, alto / 2 + folga
            return len(contorno) < 3 or ld._cabe_no_contorno((x - dx, y - dy, x + dx, y + dy), contorno)

        def livre(t, u):
            # o texto é horizontal nas duas direções: com vigotas em y a caixa é w em x (t) e alto em y (u)
            cw, ca = (w, alto) if tr.direcao == "x" else (alto, w)
            return dentro(t, u) and not any(_caixa_no_vazio(tr.direcao, u, t, cw, ca, v, folga)
                           for v, folga in [*((v, 0.05) for v in (*vazios, *getattr(lp, "nervuras_aberturas", ()))),
                                            *((v, 0.0) for v in tipos_txt)])
        # na laje em «L» ou «U», primeiro longe das vigas do contorno; sem lugar livre, o primeiro dentro do contorno da laje; se nem
        # isso, o ponto do título da fôrma
        longe = [tu for tu in candidatos if dentro(*tu, 0.25)] if len(contorno) > 4 else []
        livres = [tu for tu in (*longe, *candidatos) if livre(*tu)] or [tu for tu in candidatos if dentro(*tu)]
        meio_t, meio_u = livres[0] if livres else (None, None)
        if meio_t is None:
            from estructo import planta as pl
            meio_u, meio_t = pl.ponto_do_titulo_da_laje(contorno)[::1 if tr.direcao == "x" else -1]
        # Rodrigo 10/12/2026: título e dimensão da laje SEMPRE na horizontal (pode ficar sobre as vigotas)
        cx, cy = (meio_u, meio_t) if tr.direcao == "x" else (meio_t, meio_u)
        _nome_horizontal(objetos, lp.nome, texto, (cx, cy), mm)
    # T.10f (OBRA-3, 02-SUPERIOR, ARP0004 do TQS: 5 posições, 106 kgf): a positiva importada do TQS entra na planta de
    # montagem no lugar das barras das nervuras do Estructo, como na `laje_desenho.documento`. Com a positiva das
    # maciças em outra planta («… das lajes treliçadas»), os ferros do TQS ficam nela (não se contam duas vezes)
    tqs_face = (getattr(pavimento, "armadura_lajes_tqs", None) or {}).get(ld.dm.INFERIOR)
    if tqs_face and not (nome or "").endswith("das lajes treliçadas"):
        from estructo.tqs.armadura_lajes import ferros_da_planta
        objetos += [dd.ObjetoDesenho(nivel=ld.N_FERRO, ferro=f) for f in ferros_da_planta(tqs_face, ld.dm.INFERIOR)]
    else:
        marcas: dict = {}
        textos = [_caixa(o.anotacao, mm) for o in objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
        textos += [ld._limites(v) for v in vazios]
        proxima = 0                           # S.5: barras de baixo e estribos das nervuras dos shafts
        for lp in processadas:
            novos, proxima = ld.ferros_das_nervuras(lp, ld.dm.INFERIOR, proxima, escala)
            objetos += novos
            textos += ld.caixas_dos_textos(novos, escala)
            novos, proxima = ld.ferros_das_tiras(lp, proxima, escala, marcas)                    # CT.9
            objetos += novos
            textos += ld.caixas_dos_textos(novos, escala)
            novos, proxima, dist = ld.ferros_das_transversais(                                         # CT.4
                lp, proxima, escala, marcas, textos,
                [o.ferro for o in objetos if o.ferro is not None and o.ferro.por_nervura])
            objetos += novos
            distribuicao.update(dist)
    _afastar_nomes_dos_ferros(objetos, nomes_tqs, mm)
    if tqs_face and vig_tqs:
        # OBRA-3 R02, folha 019 (09/12/2026): a chamada dos ferros do TQS que encosta em outro texto (N3 × N7 na L109,
        # título do P15) procura outro ponto ao longo da barra, como nas plantas das maciças (L.7c6)
        ld._resolver_choques_finais(objetos, mm)
    _afastar_tipos_dos_rotulos(objetos, mm, base=_base_vigota(pavimento, processadas[0]) if processadas else 0.09)
    ld._deslocar_titulos_das_vigas(objetos, rotulos_viga, [o.ferro for o in objetos if o.ferro is not None], escala,
                                   mm, (N_TIPO_VIGOTA,))
    objetos.sort(key=lambda o: o.nivel != N_ENCHIMENTO)     # blocos de EPS por baixo de tudo (22/11/2026)
    nome = nome or nome_positiva(pavimento)
    if xs:
        y1 = max(ys)
        for o in objetos:
            if o.primitiva is not None:
                y1 = max([y1] + [q[1] for q in o.primitiva.pontos])
            elif o.anotacao is not None:
                y1 = max(y1, o.anotacao.pontos[0][1] + o.anotacao.altura_texto * mm)
        base_escala = y1 + ld.ESPACO_TITULO_MM * mm
        objetos.append(ld._texto(ld.N_ESCALA, f"(ESCALA 1:{escala})", (min(xs), base_escala), ld.ESCALA_MM))
        objetos.append(ld._texto(ld.N_TITULO, ld.titulo_da_planta(pavimento, nome),
                                 (min(xs), base_escala + 2.2 * ld.ESCALA_MM * mm), ld.TITULO_MM))
        if any(o.ferro is not None and o.ferro.chamada_so_marca for o in objetos):
            ld.detalhes_dos_shafts(objetos, pavimento, processadas, escala, min(ys) - 2 * ld.AFASTA_DETALHE_MM * mm, min(xs),
                                   titulo="TIRAS MACIÇAS DO SHAFT")
    doc = dd.DocumentoDesenho(tipo=TIPO_MONTAGEM, nome=nome, escala=escala,
                              niveis=[dd.NivelDesenho(n, t) for n, t in NIVEIS_MONTAGEM], objetos=objetos)
    doc.aplicacao = {"tipo": ld.TIPO, "formato": "montagem", "formato_ferros": ld.FORMATO_LAJE, "escala": escala,
                     "lajes": [lp.laje_id for lp in processadas], "objetos": [o.id for o in doc.objetos],
                     # 3D (P.4e3d2d): as vigotas (treliça e adicional) sobre as nervuras, com a capa
                     "face": ld.dm.INFERIOR, "lajes_3d": [ld._laje_3d(lp, edificio) for lp in processadas]}
    if distribuicao:
        doc.aplicacao["distribuicao_3d"] = distribuicao
    return doc


def _doc(nome, formato, escala, objetos, processadas) -> dd.DocumentoDesenho:
    doc = dd.DocumentoDesenho(tipo=TIPO_TABELA, nome=nome, escala=escala,
                              niveis=[dd.NivelDesenho(n, t) for n, t in NIVEIS_TABELA], objetos=objetos)
    doc.aplicacao = {"tipo": ld.TIPO, "formato": formato, "escala": escala,
                     "lajes": [lp.laje_id for lp in processadas], "objetos": [o.id for o in doc.objetos]}
    return doc


# --------------------------------------------------------------------------------- fabricação (015)
def _cota_fabricacao(objetos, X, Y, y, tipo, mm) -> None:
    """Cota LapE | Liv | LapD da célula em y (mm): tiques a 45°, chamadas de +6 a −1,8 mm, textos 0,6 mm acima;
    LapE e LapD terminam junto do tique à esquerda deles, Liv no meio."""
    b0, b1 = FAB_BASE
    xs = (b0 - FAB_PONTA, b0, b1, b1 + FAB_PONTA)
    objetos.append(_linha(N_TABELA, (X(xs[0] - 1.8), Y(y)), (X(xs[-1] + 1.8), Y(y))))
    for x in xs:
        objetos.append(_linha(N_TABELA, (X(x), Y(y + 6.0)), (X(x), Y(y - 1.8))))
        objetos.append(_linha(N_TABELA, (X(x - 0.53), Y(y - 0.53)), (X(x + 0.53), Y(y + 0.53))))
    yb = Y(y + 0.6)
    _txt(objetos, N_TABELA_TEXTO, tipo.lap_e, X(xs[0] - 0.4), yb, TEXTO_MM, "d", mm=mm)
    _txt(objetos, N_TABELA_TEXTO, tipo.liv, X((b0 + b1) / 2), yb, TEXTO_MM, "c", mm=mm)
    _txt(objetos, N_TABELA_TEXTO, tipo.lap_d, X(b1 - 0.4), yb, TEXTO_MM, "d", mm=mm)


def _celula_fabricacao(objetos, x0, y0, laje, tipo, mm) -> None:
    """Uma célula (par de colunas) com o canto de cima à esquerda em (x0, y0) mm de papel."""
    X = lambda x: (x0 + x) * mm                     # noqa: E731
    Y = lambda y: (y0 + y) * mm                     # noqa: E731
    _txt(objetos, N_TABELA_TEXTO, tipo.nome, X(2.0), Y(-14.75), 3.0, mm=mm)
    _txt(objetos, N_TABELA_TEXTO, laje, X(2.0), Y(-18.2), TEXTO_MM, mm=mm)
    _txt(objetos, N_TABELA_TEXTO, f"{tipo.quantidade} Unidades", X(2.0), Y(-21.65), TEXTO_MM, mm=mm)
    b0, b1 = (FAB_ROTULO + v for v in FAB_BASE)
    p0, p1 = b0 - FAB_PONTA, b1 + FAB_PONTA
    # base da vigota e treliça (banzo inferior com as pontas, zigue-zague e banzo superior)
    objetos.append(_poli(N_TABELA, [(X(b0), Y(-10.17)), (X(b1), Y(-10.17)), (X(b1), Y(-4.17)), (X(b0), Y(-4.17))],
                         True))
    yi, ys = -9.17, -9.17 + FAB_ALTURA_ZIGUE
    objetos.append(_poli(N_TRELICA, [(X(p0), Y(yi + 3)), (X(p0), Y(yi)), (X(p1), Y(yi)), (X(p1), Y(yi + 3))]))
    passo = (p1 - p0) / FAB_TRECHOS
    objetos.append(_poli(N_TRELICA, [(X(p0 + i * passo), Y(ys if i % 2 else yi)) for i in range(FAB_TRECHOS + 1)]))
    objetos.append(_linha(N_TRELICA, (X(p0 + passo), Y(ys)), (X(p1 - passo), Y(ys))))
    cx = (b0 + b1) / 2
    _txt(objetos, N_TABELA_TEXTO, f"1 N1 {tipo.trelica} - {tipo.ltot}", X(cx), Y(-13.17), TEXTO_MM, "c", mm=mm)
    n, phi = tipo.adicional
    y_cota = -20.17
    if n:
        ya = -19.17
        objetos.append(_poli(N_TRELICA, [(X(p0), Y(ya + 3)), (X(p0), Y(ya)), (X(p1), Y(ya)), (X(p1), Y(ya + 3))]))
        _txt(objetos, N_TABELA_TEXTO, tipo.ltot, X(cx), Y(ya + 1.0), TEXTO_MM, "c", mm=mm)
        _txt(objetos, N_TABELA_TEXTO, f"{n} N2 %%c {fe.texto_bitola(phi)} C={tipo.adicional_unit}", X(cx),
             Y(ya - 3.0), TEXTO_MM, "c", mm=mm)
        de = str(tipo.prolongamento)
        _txt(objetos, N_TABELA_TEXTO, de, X(p0 - 1.0), Y(ya), TEXTO_MM, "e", 90.0, mm)
        _txt(objetos, N_TABELA_TEXTO, de, X(p1 + 3.0), Y(ya), TEXTO_MM, "e", 90.0, mm)
        y_cota = -27.17
    _cota_fabricacao(objetos, lambda x: X(x + FAB_ROTULO), Y, y_cota, tipo, mm)


def documento_fabricacao(pavimento, processadas: list, escala: int = ld.E, pares: int = FAB_PARES,
                         linhas: int | None = None) -> dd.DocumentoDesenho:
    """«Projeto de fabricação de vigotas treliçadas — Sem escala»: uma célula por tipo, `pares` por linha (prancha
    015). Com `linhas` (EO.4, folha 027 da entrega real), por coluna: cada par de colunas desce até `linhas` células
    e o resto vai ao par seguinte; a grade de cada par só até a última célula dele."""
    mm = escala / 1000.0
    objetos: list = []
    tipos = [(lp.nome, t) for lp in processadas for t in lp.trelicada.tipos]
    par = FAB_ROTULO + FAB_DESENHO
    n = max(len(tipos), 1)
    if linhas is None:
        linhas = max(1, math.ceil(n / pares))
        lugar = [divmod(k, pares) for k in range(len(tipos))]               # (linha, par)
        por_par = [linhas] * pares
    else:
        pares = max(1, math.ceil(n / linhas))
        lugar = [(k % linhas, k // linhas) for k in range(len(tipos))]
        por_par = [min(linhas, n - j * linhas) for j in range(pares)]
        linhas = max(por_par)
    # quadro do título sobre o primeiro par
    objetos.append(_poli(N_TABELA, [(0, 0), (par * mm, 0), (par * mm, FAB_TITULO * mm), (0, FAB_TITULO * mm)], True))
    _txt(objetos, N_TABELA_TEXTO, "Projeto de fabricação de vigotas treliçadas", 2.2 * mm, (FAB_TITULO - 3.9) * mm,
         TEXTO_MM, mm=mm)
    _txt(objetos, N_TABELA_TEXTO, "Sem escala", 2.1 * mm, 2.0 * mm, TEXTO_MM, mm=mm)
    for j, nl in enumerate(por_par):            # cada par: linhas horizontais e as três verticais até a última célula
        x0, x1 = j * par, (j + 1) * par
        for i in range(nl + 1):
            objetos.append(_linha(N_TABELA, (x0 * mm, -i * FAB_LINHA * mm), (x1 * mm, -i * FAB_LINHA * mm)))
        fundo = -nl * FAB_LINHA
        for x in (x0, x0 + FAB_ROTULO, x1):
            objetos.append(_linha(N_TABELA, (x * mm, 0), (x * mm, fundo * mm)))
    for (laje, t), (i, j) in zip(tipos, lugar):
        _celula_fabricacao(objetos, j * par, -i * FAB_LINHA, laje, t, mm)
    return _doc(f"{pavimento.nome} - Projeto de fabricação de vigotas treliçadas", "fabricacao", escala, objetos,
                processadas)


# ------------------------------------------------------------------------------------ blocos (015)
def letra_do_bloco(i: int) -> str:
    """A, B, …, Z, BA, BB, … (como a prancha 015: depois de Z vem BA)."""
    if i < 26:
        return chr(65 + i)
    a, b = divmod(i - 26, 26)
    return chr(66 + a) + chr(65 + b)


def nome_do_enchimento(forma) -> str:
    """«EPS Unidirecional H12/40/100» (fabricante, tipo e bloco). EO.4: a fôrma importada do TQS chama-se «LDF L302
    H12/40/100» e o fabricante já traz o tipo («EPS Unidirecional»); o nome na relação é o do bloco, como na 028 da
    entrega real, e as lajes com o mesmo bloco somam numa linha só."""
    if forma is None:
        return "Enchimento"
    bloco = forma.nome
    if bloco.startswith("LDF "):
        partes = bloco.split()
        bloco = partes[-1] if len(partes) > 2 else ""
    fab = (forma.fabricante or "").strip()
    tipo = "" if "unidirecional" in fab.lower() else "Unidirecional"
    return " ".join(x for x in (fab, tipo, bloco) if x)


def relacao_blocos(pavimento, processadas: list) -> list[tuple[str, list, int, int]]:
    """Por enchimento: (nome «EPS Unidirecional H12/40/100», [(letra, quantidade, largura cm, comprimento cm)],
    inteiros, cortados). Largura transversal às vigotas, a total (em cima, a da planta: o bloco 40 × 100 do
    escritório aparece com 40); inteiro = a medida cheia do catálogo."""
    por_forma: dict = {}
    for lp in processadas:
        laje = next((x for x in pavimento.lajes if x.id == lp.laje_id), None)
        forma = laje.nervura.forma if laje is not None and laje.nervura is not None else None
        nome = nome_do_enchimento(forma)
        cheio = None if forma is None else (round(max(forma.vazio_inferior_x, forma.vazio_superior_x) * 100),
                                            round(forma.comprimento * 100))
        cont = por_forma.setdefault(nome, [Counter(), cheio])[0]
        for c in lp.cubetas:
            xs = [q[0] for q in c.contorno]
            ys = [q[1] for q in c.contorno]
            dx, dy = max(xs) - min(xs), max(ys) - min(ys)
            larg, comp = (dy, dx) if lp.trelicada.direcao == "x" else (dx, dy)
            cont[(round(larg * 100), round(comp * 100))] += 1
    saida = []
    for nome, (cont, cheio) in por_forma.items():
        medidas = sorted(cont, key=lambda m: (m != cheio, -m[1], -m[0]))
        linhas = [(letra_do_bloco(i), cont[m], m[0], m[1]) for i, m in enumerate(medidas)]
        inteiros = cont.get(cheio, 0) if cheio else 0
        saida.append((nome, linhas, inteiros, sum(cont.values()) - inteiros))
    return saida


def documento_blocos(pavimento, processadas: list, escala: int = ld.E, rel=None) -> dd.DocumentoDesenho:
    """«Relação de blocos de enchimento» e, 5 mm abaixo, a «Estimativa de consumo de blocos». `rel`: a relação já
    pronta (a do TQS, `tqs.vigotas_tqs.relacao_blocos`); sem ela, a das cubetas das `processadas`."""
    mm = escala / 1000.0
    o: list = []
    rel = relacao_blocos(pavimento, processadas) if rel is None else rel
    W = REL_COLUNAS[-1]
    X = lambda x: x * mm                            # noqa: E731
    Y = lambda y: -y * mm                           # noqa: E731

    def H(a, b, y):
        o.append(_linha(N_TABELA, (X(a), Y(y)), (X(b), Y(y))))

    def V(x, a, b):
        o.append(_linha(N_TABELA, (X(x), Y(a)), (X(x), Y(b))))
    H(0, W, 0)
    H(0, W, REL_TITULO)
    _txt(o, N_TABELA_TEXTO, "Relação de blocos de enchimento", X(W / 2), Y(5.16), TITULO_TABELA_MM, "c", mm=mm)
    yc = REL_TITULO
    _txt(o, N_TABELA_TEXTO, "Legenda", X(REL_COLUNAS[2] - 0.6), Y(yc + 3.05), TEXTO_MM, "d", mm=mm)
    _txt(o, N_TABELA_TEXTO, "Quant", X(REL_COLUNAS[2] + 4.0), Y(yc + 3.05), TEXTO_MM, mm=mm)
    _txt(o, N_TABELA_TEXTO, "Dimensões", X((REL_COLUNAS[3] + W) / 2), Y(yc + 3.05), TEXTO_MM, "c", mm=mm)
    H(REL_COLUNAS[3], W, yc + 4.38)
    for k, t in ((3, "Larg"), (4, "Compr")):
        _txt(o, N_TABELA_TEXTO, t, X(REL_COLUNAS[k] + 4.0), Y(yc + 7.82), TEXTO_MM, mm=mm)
        _txt(o, N_TABELA_TEXTO, "cm", X(REL_COLUNAS[k] + 5.0), Y(yc + 11.06), TEXTO_MM, mm=mm)
    y = yc + REL_CABECALHO
    V(REL_COLUNAS[2], yc, y)
    V(REL_COLUNAS[3], yc, y)
    V(REL_COLUNAS[4], yc + 4.38, y)
    for nome, linhas, _i, _c in rel:
        H(0, W, y)
        _txt(o, N_TABELA_TEXTO, nome, X(0.96), Y(y + 3.44), TEXTO_MM, mm=mm)
        y += REL_FABRICANTE
        H(REL_COLUNAS[1], W, y)
        y0 = y
        for letra, q, larg, comp in linhas:
            b = Y(y + 2.75)
            _txt(o, N_TABELA_TEXTO, letra, X((REL_COLUNAS[1] + REL_COLUNAS[2]) / 2), b, TEXTO_MM, "c", mm=mm)
            _txt(o, N_TABELA_TEXTO, q, X(REL_COLUNAS[3] - 0.8), b, TEXTO_MM, "d", mm=mm)
            _txt(o, N_TABELA_TEXTO, larg, X(REL_COLUNAS[3] + 4.0), b, TEXTO_MM, mm=mm)
            _txt(o, N_TABELA_TEXTO, comp, X(REL_COLUNAS[4] + 4.0), b, TEXTO_MM, mm=mm)
            y += REL_LINHA
        for x in REL_COLUNAS[1:-1]:
            V(x, y0, y)
    H(0, W, y)
    V(0, 0, y)
    V(W, 0, y)
    # estimativa, 5 mm abaixo e 8 mm à esquerda (como na prancha)
    x0, e0 = -8.0, y + 5.0
    WE = EST_COLUNAS[-1]
    XE = lambda x: X(x0 + x)                        # noqa: E731
    fim = e0 + EST_TITULO + EST_CABECALHO + EST_LINHA * len(rel)
    for yy in (e0, e0 + EST_TITULO, e0 + EST_TITULO + EST_CABECALHO, fim):
        o.append(_linha(N_TABELA, (XE(0), Y(yy)), (XE(WE), Y(yy))))
    for x in (0.0, WE):
        o.append(_linha(N_TABELA, (XE(x), Y(e0)), (XE(x), Y(fim))))
    for x in EST_COLUNAS[1:-1]:
        o.append(_linha(N_TABELA, (XE(x), Y(e0 + EST_TITULO)), (XE(x), Y(fim))))
    _txt(o, N_TABELA_TEXTO, "Estimativa de consumo de blocos", XE(8.0), Y(e0 + 5.15), 3.0, mm=mm)
    yh = Y(e0 + EST_TITULO + EST_CABECALHO - 2.0)
    for x, t in ((0.76, "Fabricante"), (EST_COLUNAS[1] + 1.28, "Inteiros"), (EST_COLUNAS[2] + 2.0, "Cortados"),
                 (EST_COLUNAS[3] + 2.0, "Total")):
        _txt(o, N_TABELA_TEXTO, t, XE(x), yh, TEXTO_MM, mm=mm)
    for i, (nome, _l, inteiros, cortados) in enumerate(rel):
        b = Y(e0 + EST_TITULO + EST_CABECALHO + EST_LINHA * (i + 1) - 1.56)
        _txt(o, N_TABELA_TEXTO, nome, XE(0.96), b, TEXTO_MM, mm=mm)
        for k, v in enumerate((inteiros, cortados, inteiros + cortados)):
            _txt(o, N_TABELA_TEXTO, v, XE(EST_COLUNAS[k + 2] - 1.0), b, TEXTO_MM, "d", mm=mm)
    return _doc(f"{pavimento.nome} - Relação de blocos de enchimento", "blocos", escala, o, processadas)


# -------------------------------------------------------------------------- tabela de vigotas (016)
def linhas_vigotas(processadas: list) -> list[tuple]:
    """As linhas da tabela de vigotas (valores já em texto), na ordem das lajes e dos tipos."""
    saida = []
    for lp in processadas:
        for i, t in enumerate(lp.trelicada.tipos):
            n, phi = t.adicional
            q = t.quantidade
            adic = (str(n), fe.texto_bitola(phi), str(t.prolongamento), str(t.prolongamento), str(t.adicional_unit),
                    str(q * n * t.adicional_unit)) if n else ("", "", "", "", "", "")
            saida.append((lp.nome if i == 0 else "", t.nome, str(q), str(t.lap_e), str(t.liv), str(t.lap_d),
                          str(t.ltot), t.trelica, str(t.ltot), str(q * t.ltot)) + adic)
    return saida


def _tabela_vigotas(o, processadas, mm) -> float:
    """A tabela com o canto de cima à esquerda em (0, 0); devolve a altura em mm."""
    xs = [0.0]
    for _t, _u, w in COLUNAS_VIGOTAS:
        xs.append(xs[-1] + w)
    W = xs[-1]
    X = lambda x: x * mm                            # noqa: E731
    Y = lambda y: -y * mm                           # noqa: E731

    def H(a, b, y):
        o.append(_linha(N_TABELA, (X(a), Y(y)), (X(b), Y(y))))

    def V(x, a, b):
        o.append(_linha(N_TABELA, (X(x), Y(a)), (X(x), Y(b))))
    y1 = TITULO_VIGOTAS_MM
    y2 = y1 + GRUPO_MM
    y3 = y2 + CABECALHO_VIGOTAS_MM
    for y in (0.0, y1, y2, y3):
        H(0, W, y)
    _txt(o, N_TABELA_TEXTO, "Tabela de Vigotas Treliçadas", X(W / 2), Y(y1 - 1.16), TITULO_TABELA_MM, "c", mm=mm)
    for t, i, j in GRUPOS_VIGOTAS:
        _txt(o, N_TABELA_TEXTO, t, X((xs[i] + xs[j]) / 2), Y(y2 - 1.5), TEXTO_MM, "c", mm=mm)
    for k, (t, u, _w) in enumerate(COLUNAS_VIGOTAS):
        c = (xs[k] + xs[k + 1]) / 2
        if u:
            _txt(o, N_TABELA_TEXTO, t, X(c), Y(y2 + 2.75), TEXTO_MM, "c", mm=mm)
            _txt(o, N_TABELA_TEXTO, u, X(c), Y(y2 + 6.25), TEXTO_MM, "c", mm=mm)
        else:
            _txt(o, N_TABELA_TEXTO, t, X(c), Y(y2 + 4.5), TEXTO_MM, "c", mm=mm)
    V(0, 0, y3)
    V(W, 0, y3)
    bordas = {xs[i] for _t, i, _j in GRUPOS_VIGOTAS}
    for x in xs[1:-1]:
        V(x, y1 if x in bordas else y2, y3)
    y = y3
    for lp in processadas:
        linhas = linhas_vigotas([lp])
        topo = y
        for k, linha in enumerate(linhas):
            b = Y(y + LINHA_VIGOTAS_MM - 1.0)
            for c in range(1, len(linha)):
                if c == 2:
                    _txt(o, N_TABELA_TEXTO, linha[c], X(xs[c + 1] - 0.5), b, TEXTO_MM, "d", mm=mm)
                else:
                    _txt(o, N_TABELA_TEXTO, linha[c], X(xs[c] + 1.2), b, TEXTO_MM, mm=mm)
            y += LINHA_VIGOTAS_MM
            H(xs[1] if k < len(linhas) - 1 else 0.0, W, y)
        _txt(o, N_TABELA_TEXTO, lp.nome, X(xs[1] / 2), Y((topo + y) / 2 + TEXTO_MM / 2), TEXTO_MM, "c", mm=mm)
        for x in xs:
            V(x, topo, y)
    _txt(o, N_TABELA_TEXTO, NOTA_VIGOTAS, X(0.0), Y(y + 1.5 + TEXTO_MM), TEXTO_MM, mm=mm)
    return y + 1.5 + TEXTO_MM


def tabela_aco_vigotas(processadas: list, peso: str = "") -> tuple[list, fe.Resumo]:
    """Blocos da tabela de aço (título «VT1A   (X7)» e as linhas da treliça e da adicional) e o resumo (treliça em m
    e kgf pelo `massa_trelica`, adicional por aço e bitola; sem perdas, como a prancha 016). `peso`: o catálogo do
    critério `lajes_trelicas_peso` (vazio = o padrão)."""
    from estructo.lajes.trelicada import PESO_TQS, massa_trelica
    blocos = []
    comp: dict = {}
    for lp in processadas:
        for t in lp.trelicada.tipos:
            q = t.quantidade
            linhas = [fe.LinhaTabela(t.nome, t.trelica, 1, "", q, t.ltot, q * t.ltot)]
            comp[(t.trelica, "")] = comp.get((t.trelica, ""), 0.0) + q * t.ltot / 100.0
            n, phi = t.adicional
            if n:
                aco = t.aco_adicional
                linhas.append(fe.LinhaTabela(t.nome, aco, 2, fe.texto_bitola(phi), q * n, t.adicional_unit,
                                             q * n * t.adicional_unit))
                chave = (aco, fe.texto_bitola(phi))
                comp[chave] = comp.get(chave, 0.0) + q * n * t.adicional_unit / 100.0
            blocos.append((t.nome + (f"   (X{q})" if q > 1 else ""), linhas))
    linhas_r = []
    for (aco, bit), c in comp.items():
        massa = massa_trelica(aco, peso or PESO_TQS) if not bit else fe.massa_linear(float(bit))
        linhas_r.append(fe.LinhaResumo(aco, bit, c, c * massa))
    linhas_r.sort(key=lambda l: (bool(l.bitola), float(l.bitola) if l.bitola else 0.0, l.aco))
    totais: dict = {}
    for l in linhas_r:
        totais[l.aco] = totais.get(l.aco, 0.0) + l.peso_kgf
    return blocos, fe.Resumo(tuple(linhas_r), totais, 0.0)


def _de_tabela(o, d, mm) -> None:
    """Passa o desenho de `tabela_aco` (textos com o ponto no meio da base) para objetos do documento."""
    for pr in d.linhas:
        o.append(dd.ObjetoDesenho(nivel=N_TABELA, primitiva=pr))
    for t in d.textos:
        x, y = t.pontos[0]
        _txt(o, N_TABELA_TEXTO, t.texto, x, y, t.altura_texto, "c", mm=mm)


def documento_tabela_vigotas(pavimento, processadas: list, escala: int = ld.E) -> dd.DocumentoDesenho:
    """EO.4 (entrega real da OBRA-3, folha 027): só a «Tabela de Vigotas Treliçadas», que vai na folha da positiva."""
    mm = escala / 1000.0
    o: list = []
    _tabela_vigotas(o, processadas, mm)
    return _doc(f"{pavimento.nome} - Tabela de vigotas treliçadas", "tabela", escala, o, processadas)


def documento_aco_vigotas(pavimento, processadas: list, escala: int = ld.E, peso: str = "") -> dd.DocumentoDesenho:
    """EO.4 (entrega real da OBRA-3, folha 028): a tabela de aço das vigotas («VT302A   (X7)», treliça e adicional)
    com o resumo, que vai na folha da negativa."""
    from estructo.desenho import tabela_aco as ta
    mm = escala / 1000.0
    o: list = []
    blocos, resumo = tabela_aco_vigotas(processadas, peso)
    _de_tabela(o, ta.desenho(blocos, resumo, (0.0, 0.0), escala), mm)
    return _doc(f"{pavimento.nome} - Aço das vigotas treliçadas", "aco_vigotas", escala, o, processadas)


# -------------------------------------------------------------------------------- tela soldada (016)
def area_da_tela(processadas: list) -> float:
    """m²: a soma das áreas das lajes treliçadas (painel entre eixos das vigas)."""
    return sum((lp.painel.x1 - lp.painel.x0) * (lp.painel.y1 - lp.painel.y0) for lp in processadas)


def documento_tela(pavimento, processadas: list, tela: str, escala: int = ld.E,
                   nome: str = "Tela soldada das lajes treliçadas",
                   onde: tuple = ("EXISTENTE EM TODAS AS", "LAJES NERVURADAS.")) -> dd.DocumentoDesenho:
    """«Detalhe genérico de emenda das telas soldadas», o detalhe da tela e o resumo (016). `nome` e `onde` (as duas
    linhas abaixo do detalhe): a nervurada usa o mesmo detalhe para a armadura de mesa (D-500 item 11)."""
    mm = escala / 1000.0
    o: list = []
    X = lambda x: x * mm                            # noqa: E731
    Y = lambda y: y * mm                            # noqa: E731
    phi, _s_cm, kg_m2 = TELAS[tela]
    _txt(o, N_TABELA_TEXTO, "DETALHE GENÉRICO DE EMENDA", X(0.0), Y(0.0), 3.2, mm=mm)
    _txt(o, N_TABELA_TEXTO, "DAS TELAS SOLDADAS", X(0.0), Y(-5.44), 3.2, mm=mm)
    # duas telas de 30 × 30 mm com 6 mm de traspasse, a diagonal tracejada e «TELA» a 45°
    for x0 in (14.54, 38.54):
        o.append(_poli(N_TELA, [(X(x0), Y(-42.22)), (X(x0 + 30), Y(-42.22)), (X(x0 + 30), Y(-12.22)),
                                (X(x0), Y(-12.22))], True))
        _tracejado(o, N_TELA, (X(x0), Y(-42.22)), (X(x0 + 13.0), Y(-29.22)), 6.0 * mm, 2.0 * mm)
        # o vão da diagonal cabe o «TELA» inteiro (7,9 mm na Romans), centrado nele (P.12d6f, 07/12/2026: as pontas
        # dos traços encostavam no texto)
        _tracejado(o, N_TELA, (X(x0 + 20.0), Y(-22.22)), (X(x0 + 30), Y(-12.22)), 6.0 * mm, 2.0 * mm)
        _txt(o, N_TABELA_TEXTO, "TELA", X(x0 + 14.6), Y(-29.4), 2.2, "e", 45.0, mm)
    # marcas do corte A (prancha 016): à esquerda «▲A», à direita espelhada «A▲», o triângulo cheio voltado para a
    # vista, sobre a linha de corte (NBR 10067)
    for x_tri, x_a, l0, l1 in ((7.0, 9.5, 6.8, 12.5), (73.5, 71.5, 70.5, 76.0)):
        base, alto = -34.4, 2.0
        o.append(_poli(N_TABELA, [(X(x_tri), Y(base)), (X(x_tri + 2.0), Y(base)), (X(x_tri + 1.0), Y(base + alto))],
                       True))
        for k in range(1, 10):                      # preenchimento do triângulo
            yy = base + alto * k / 10
            meia = (1.0 - k / 10) * 1.0
            o.append(_linha(N_TABELA, (X(x_tri + 1.0 - meia), Y(yy)), (X(x_tri + 1.0 + meia), Y(yy))))
        o.append(_linha(N_TABELA, (X(l0), Y(base)), (X(l1), Y(base))))
        _txt(o, N_TABELA_TEXTO, "A", X(x_a), Y(base + 0.4), TEXTO_MM, mm=mm)
    _txt(o, N_TABELA_TEXTO, f"TELA {tela}", X(10.4), Y(-50.42), 2.4, mm=mm)
    # detalhe circular: blocos e a malha da tela
    cx, cy, r = 41.5, -74.82, 23.29
    n = 72
    for i in range(0, n, 2):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        o.append(_linha(N_TABELA, (X(cx + r * math.cos(a0)), Y(cy + r * math.sin(a0))),
                        (X(cx + r * math.cos(a1)), Y(cy + r * math.sin(a1)))))
    for j in range(6):                              # blocos de 4 × 10 mm (medidas da prancha)
        for k, yb in enumerate((-15.97, -5.97, 4.93)):
            x0, y0 = cx - 13.8 + j * 4.9, cy + yb
            o.append(_poli(N_ENCHIMENTO, [(X(x0), Y(y0)), (X(x0 + 4.0), Y(y0)), (X(x0 + 4.0), Y(y0 + 10.0)),
                                          (X(x0), Y(y0 + 10.0))], True))
    for k in range(10):                             # malha: 10 fios em cada direção, 2,13 mm
        yy = cy - 9.57 + k * 2.128
        o.append(_linha(N_TELA, (X(cx - 11.3), Y(yy)), (X(cx + 11.42), Y(yy))))
        xx = cx - 9.52 + k * 2.128
        o.append(_linha(N_TELA, (X(xx), Y(cy - 11.7)), (X(xx), Y(cy + 11.71))))
    _txt(o, N_TABELA_TEXTO, onde[0], X(cx), Y(-103.9), 2.4, "c", mm=mm)
    _txt(o, N_TABELA_TEXTO, onde[1], X(cx), Y(-107.98), 2.4, "c", mm=mm)
    # resumo (colunas do resumo de aço da família)
    area = area_da_tela(processadas)
    peso = area * kg_m2
    y0 = -114.96
    cols = (0.0, 27.2, 43.3, 76.65, 110.0)
    XX = lambda x: X(-13.0 + x)                     # noqa: E731
    fundo = y0 - 4.37 - 8.75 - 3.5 - 4.38
    for yy in (y0, y0 - 4.37, y0 - 4.37 - 8.75, y0 - 4.37 - 8.75 - 3.5, fundo):
        o.append(_linha(N_TABELA, (XX(0), Y(yy)), (XX(110.0), Y(yy))))
    for x in (0.0, 110.0):
        o.append(_linha(N_TABELA, (XX(x), Y(y0)), (XX(x), Y(fundo))))
    for x in cols[1:-1]:
        o.append(_linha(N_TABELA, (XX(x), Y(y0 - 4.37)), (XX(x), Y(y0 - 4.37 - 8.75 - 3.5))))
    _txt(o, N_TABELA_TEXTO, "RESUMO AÇO CA  50-60", XX(55.0), Y(y0 - 3.43), TITULO_TABELA_MM, "c", mm=mm)
    for k, (t, u) in enumerate((("AÇO", ""), ("BIT", "(mm)"), ("AREA", "(m2)"), ("PESO", "(kg)"))):
        c = (cols[k] + cols[k + 1]) / 2
        _txt(o, N_TABELA_TEXTO, t, XX(c), Y(y0 - 4.37 - 3.45), TITULO_TABELA_MM, "c", mm=mm)
        _txt(o, N_TABELA_TEXTO, u, XX(c), Y(y0 - 4.37 - 7.75), TEXTO_MM, "c", mm=mm)
    yb = Y(y0 - 4.37 - 8.75 - 2.75)
    for k, v in enumerate(("60B", f"{phi:.1f}", f"{area:.1f}".replace(".", ","), f"{peso:.1f}".replace(".", ","))):
        _txt(o, N_TABELA_TEXTO, v, XX((cols[k] + cols[k + 1]) / 2), yb, TEXTO_MM, "c", mm=mm)
    _txt(o, N_TABELA_TEXTO, f"Peso Total TELA {tela}   =", XX(2.93), Y(fundo + 0.94), TITULO_TABELA_MM, mm=mm)
    _txt(o, N_TABELA_TEXTO, f"{peso:.1f}".replace(".", ","), XX(76.57), Y(fundo + 0.94), TITULO_TABELA_MM, mm=mm)
    return _doc(f"{pavimento.nome} - {nome}", "tela", escala, o, processadas)


ENTRE_QUADROS_MM = 10.0


def empilhar(de_cima, de_baixo, escala: int, espaco_mm: float = ENTRE_QUADROS_MM) -> None:
    """EO.4: os objetos de `de_baixo` entram em `de_cima`, alinhados à esquerda e `espaco_mm` abaixo dele (quadros e
    tabelas, só primitivas e anotações). O nome de `de_baixo` entra em `aplicacao["quadros"]`."""
    from estructo.desenho import folha as fl
    a, b = fl.caixa_ocupada(de_cima), fl.caixa_ocupada(de_baixo)
    if a is None or b is None:
        return
    dx, dy = a[0] - b[0], (a[1] - espaco_mm * escala / 1000.0) - b[3]
    for o in de_baixo.objetos:
        for el in (o.primitiva, o.anotacao):
            if el is not None:
                el.pontos = [(q[0] + dx, q[1] + dy, *q[2:]) for q in el.pontos]
        de_cima.objetos.append(o)
    numeros = {n.numero for n in de_cima.niveis}
    de_cima.niveis += [n for n in de_baixo.niveis if n.numero not in numeros]
    ap = dict(de_cima.aplicacao or {})
    ap["objetos"] = [o.id for o in de_cima.objetos]
    ap["quadros"] = [*ap.get("quadros", []), de_baixo.nome]
    de_cima.aplicacao = ap


def ao_lado(esquerda, direita, escala: int, espaco_mm: float = ENTRE_QUADROS_MM) -> None:
    """OBRA-3 R02 (018): os objetos de `direita` entram em `esquerda`, alinhados por cima e `espaco_mm` à direita dele,
    como `empilhar` faz para baixo."""
    from estructo.desenho import folha as fl
    a, b = fl.caixa_ocupada(esquerda), fl.caixa_ocupada(direita)
    if a is None or b is None:
        return
    dx, dy = (a[2] + espaco_mm * escala / 1000.0) - b[0], a[3] - b[3]
    for o in direita.objetos:
        for el in (o.primitiva, o.anotacao):
            if el is not None:
                el.pontos = [(q[0] + dx, q[1] + dy, *q[2:]) for q in el.pontos]
        esquerda.objetos.append(o)
    numeros = {n.numero for n in esquerda.niveis}
    esquerda.niveis += [n for n in direita.niveis if n.numero not in numeros]
    ap = dict(esquerda.aplicacao or {})
    ap["objetos"] = [o.id for o in esquerda.objetos]
    ap["quadros"] = [*ap.get("quadros", []), direita.nome]
    esquerda.aplicacao = ap


# EO.4 (Eng. Rodrigo, 07/12/2026, «Sim, como a entrega real»): as lajes do pavimento com treliçadas saem em duas
# folhas, como as 027 (positiva) e 028 (negativa) da entrega real da OBRA-3. Cada documento leva em `aplicacao` a folha
# (`FOLHA_LAJES`) e a ordem dentro dela (`ORDEM_NA_FOLHA`), que o «Gerar detalhamento» segue
FOLHA_LAJES, ORDEM_NA_FOLHA = "folha_lajes", "ordem_na_folha"
POSITIVA, NEGATIVA = "positiva", "negativa"
COMPLEMENTAR = "complementar"          # D-3102: a folha da positiva complementar das protendidas
CISALHAMENTO = "cisalhamento"          # D-2615: a folha da planta dos estribos


def marcar_folha(doc, folha: str, ordem: int) -> None:
    doc.aplicacao = dict(doc.aplicacao or {})
    doc.aplicacao[FOLHA_LAJES] = folha
    doc.aplicacao[ORDEM_NA_FOLHA] = ordem


def processadas_do_tqs(pavimento, dados: dict) -> list:
    """OBRA-3 R02, folhas 019/020 (09/12/2026, cartão «Dados do TQS, desenho do Estructo»): as lajes treliçadas da
    planta importada com as vigotas que o TQS detalhou (`tqs.vigotas_tqs`), no formato que a fabricação, a tabela de
    vigotas e o aço das vigotas leem (nome, id e `trelicada.tipos`), na ordem da tabela do TQS."""
    from types import SimpleNamespace

    from estructo.tqs.vigotas_tqs import tipos_por_laje
    ids = {laje.nome: laje.id for laje in pavimento.lajes}
    return [SimpleNamespace(nome=nome, laje_id=ids.get(nome, ""), cubetas=[],
                            trelicada=SimpleNamespace(tipos=tipos, direcao="x"))
            for nome, tipos in tipos_por_laje(dados).items()]


def documentos_trelicadas(edificio, pavimento, processadas: list, escala: int, titulos_forma: bool, tela: str,
                          docs_existentes=(), tipicos=(), tqs: dict | None = None, peso: str = "") -> tuple[list, list]:
    """(positiva, negativa): os documentos das treliçadas do pavimento, na ordem das folhas 027 e 028 da entrega real
    (EO.4): na positiva, a planta de montagem, o projeto de fabricação e a tabela de vigotas; na negativa, o aço das
    vigotas, a relação e a estimativa de blocos e a tela soldada (a planta negativa é a das maciças)."""
    # a fabricação com a tabela de vigotas e o detalhe de parede sobre laje embaixo, e o aço das vigotas com os blocos
    # embaixo, numa coluna cada, como na 027/028 (e para caberem ao lado da planta na montagem em linhas da folha). A
    # fabricação preenche por coluna, como na 027: a primeira coluna desce até a altura útil e o resto vai à seguinte;
    # se nem uma linha couber com o detalhe de parede, ele sai desta folha. `tipicos`: [positiva, negativa], None = sem
    tipicos = list(tipicos or ()) + [None, None]
    # a planta importada do TQS com as tabelas dele (TRETAB): a fabricação, a tabela e o aço das vigotas são os do TQS
    tab = processadas_do_tqs(pavimento, tqs) if tqs and tqs.get("tipos") else processadas
    tabela = documento_tabela_vigotas(pavimento, tab, escala)
    n_tipos = max(1, sum(len(lp.trelicada.tipos) for lp in tab))

    def fabricacao(com_tabela: bool):
        for com_tipico in (True, False):
            tipico = tipicos[0] if com_tipico else None
            resto = (_altura_mm(tabela, escala) + ENTRE_QUADROS_MM) if com_tabela else 0.0
            if tipico is not None:
                resto += _altura_mm(tipico, escala) + ENTRE_QUADROS_MM
            linhas = max(1, int((ALTURA_MAXIMA_COLUNA_MM - FAB_TITULO - resto) // FAB_LINHA))
            fab = documento_fabricacao(pavimento, tab, escala, linhas=linhas)
            if _altura_mm(fab, escala) + resto <= ALTURA_MAXIMA_COLUNA_MM or tipico is None:
                return fab, tipico, linhas
        return fab, tipico, linhas
    # OBRA-3 R02 (entrega 017/018, 09/12/2026): a fabricação ocupa o menor número de colunas. A tabela de vigotas e
    # o detalhe de parede ficam embaixo dela só se não a espalham por mais colunas; senão a tabela vai para a folha da
    # negativa, ao lado do aço das vigotas, e o detalhe vira um quadro solto da positiva (como na 017/018; na 027,
    # com menos tipos, tudo coube embaixo)
    def colunas(linhas):
        return math.ceil(n_tipos / linhas)
    fab, tipico, linhas = fabricacao(True)
    tabela_na_positiva, tipico_solto = True, None
    f1, t1, l1 = fabricacao(False)
    linhas_cheia = max(1, int((ALTURA_MAXIMA_COLUNA_MM - FAB_TITULO) // FAB_LINHA))
    if colunas(l1) < colunas(linhas):
        fab, tipico, linhas, tabela_na_positiva = f1, t1, l1, False
    if colunas(linhas_cheia) < colunas(linhas):
        # nem o detalhe de parede embaixo: a fabricação na altura toda, em colunas equilibradas (017: 11 e 10)
        tabela_na_positiva = False
        linhas = math.ceil(n_tipos / colunas(linhas_cheia))
        fab = documento_fabricacao(pavimento, tab, escala, linhas=linhas)
        if tipico is not None or tipicos[0] is not None:
            tipico_solto, tipico = copy.deepcopy(tipicos[0]), None
            # no pé da folha, como a 017 (pedido do Rodrigo, 09/12/2026): as folhas o põem como os detalhes típicos
            # (`gerar_folhas._tipicos_nas_folhas` → `folha.lugar_no_pe`), com o desenho e as cores de antes
            tipico_solto.aplicacao = {**(tipico_solto.aplicacao or {}), NO_PE_DA_FOLHA: True}
    montagem = documento_montagem(edificio, pavimento, processadas, escala, titulos_forma,
                                  nome_positiva(pavimento, docs_existentes))
    # a coluna ao lado da planta tem a largura do quadro mais largo empilhado nela (OBRA-1 Cobertura, 22/12/2026: a
    # tabela de vigotas de 248 mm embaixo da fabricação de 101 mm levava a coluna para uma folha própria)
    coluna = max([_largura_mm(fab, escala)] + ([_largura_mm(tabela, escala)] if tabela_na_positiva else [])
                 + ([_largura_mm(tipico, escala)] if tipico is not None else []))
    abaixo = _fabricacao_abaixo_da_planta(pavimento, tab, escala, montagem, fab, n_tipos, coluna)
    if abaixo is not None:
        # Eng. Rodrigo (10/12/2026, OBRA-1): a fabricação e a tabela de vigotas preferencialmente na folha da
        # positiva, com as linhas e colunas redistribuídas para caberem; a planta larga não deixa a coluna ao lado
        # dela, então a fabricação vai embaixo, em mais pares de colunas (como a 019 da entrega da OBRA-1, 3 × 7)
        fab = abaixo
        if _largura_mm(fab, escala) + ENTRE_QUADROS_MM + _largura_mm(tabela, escala) <= LARGURA_UTIL_MM:
            ao_lado(fab, tabela, escala)
            tabela_na_positiva = True
        else:
            tabela_na_positiva = False
        if tipico is not None and tipico_solto is None:
            tipico_solto, tipico = copy.deepcopy(tipico), None
            tipico_solto.aplicacao = {**(tipico_solto.aplicacao or {}), NO_PE_DA_FOLHA: True}
    elif tabela_na_positiva:
        empilhar(fab, tabela, escala)
    elif _altura_mm(tabela, escala) <= (ALTURA_MAXIMA_COLUNA_MM - _altura_mm(montagem, escala)
                                        - ENTRE_PLANTA_E_QUADRO_MM) \
            and _largura_mm(tabela, escala) <= _largura_mm(montagem, escala):
        # D-1475 (pedido de 10/12/2026: a tabela de vigotas preferencialmente na positiva): sem lugar embaixo da
        # fabricação, ela vai na positiva, embaixo da planta (no mesmo documento), se couber ali (021 da entrega da OBRA-1)
        tabela_na_positiva = True
        empilhar(montagem, tabela, escala, ENTRE_PLANTA_E_QUADRO_MM)
    if tipico is not None:
        empilhar(fab, copy.deepcopy(tipico), escala)
    pos = [montagem, fab]
    if tipico_solto is not None:
        pos.append(tipico_solto)
    aco = documento_aco_vigotas(pavimento, tab, escala, peso)
    blocos = None
    if tqs and tqs.get("blocos"):
        blocos = documento_blocos(pavimento, processadas, escala, [tuple(b) for b in tqs["blocos"]])
    elif any(lp.cubetas for lp in processadas):
        blocos = documento_blocos(pavimento, processadas, escala)
    neg = [aco]
    if not tabela_na_positiva:
        # 018: a tabela de vigotas em cima, o aço das vigotas e os blocos lado a lado embaixo dela (a tabela é larga e
        # a relação de blocos, comprida: em colunas soltas não cabiam ao lado da planta)
        if blocos is not None:
            ao_lado(aco, blocos, escala)
            blocos = None
        empilhar(tabela, aco, escala)
        neg = [tabela]
    if blocos is not None and abaixo is not None:
        # D-1475: com a planta larga, os blocos ao lado do aço das vigotas, embaixo da planta, se couberem
        sobra = ALTURA_MAXIMA_COLUNA_MM - _altura_mm(montagem, escala) - ENTRE_PLANTA_E_QUADRO_MM
        if (_largura_mm(neg[-1], escala) + ENTRE_QUADROS_MM + _largura_mm(blocos, escala) <= LARGURA_UTIL_MM
                and max(_altura_mm(neg[-1], escala), _altura_mm(blocos, escala)) <= sobra):
            ao_lado(neg[-1], blocos, escala)
            blocos = None
    if blocos is not None:
        # embaixo do último quadro da coluna se couber na altura útil; senão numa coluna própria (018: 71 blocos)
        if _altura_mm(neg[-1], escala) + ENTRE_QUADROS_MM + _altura_mm(blocos, escala) <= ALTURA_MAXIMA_COLUNA_MM:
            empilhar(neg[-1], blocos, escala)
        else:
            neg.append(blocos)
    if tela in TELAS:
        neg.append(documento_tela(pavimento, processadas, tela, escala))
    if tipicos[1] is not None:
        empilhar(neg[-1], tipicos[1], escala)
    if abaixo is not None and len(neg) > 1:
        # D-1475: com a planta larga, os quadros da negativa lado a lado embaixo dela, se couberem (a folha de
        # continuação só com o aço das vigotas e os blocos sobrava, como na 020 da entrega da OBRA-1)
        sobra = ALTURA_MAXIMA_COLUNA_MM - _altura_mm(montagem, escala) - ENTRE_PLANTA_E_QUADRO_MM
        largura = sum(_largura_mm(d, escala) for d in neg) + ENTRE_QUADROS_MM * (len(neg) - 1)
        if largura <= LARGURA_UTIL_MM and max(_altura_mm(d, escala) for d in neg) <= sobra:
            for d in neg[1:]:
                ao_lado(neg[0], d, escala)
            neg = neg[:1]
    return pos, neg


ALTURA_MAXIMA_COLUNA_MM = 540.0      # a altura útil da A1 (574 mm de moldura) menos os afastamentos
# a largura útil da A1 sem a coluna das notas e do carimbo (806 mm de moldura − 180 mm − afastamentos)
LARGURA_UTIL_MM = 600.0
ENTRE_PLANTA_E_QUADRO_MM = 20.0      # o espaçamento das vistas nos critérios das pranchas


def _largura_mm(doc, escala: int) -> float:
    from estructo.desenho import folha as fl
    c = fl.caixa_ocupada(doc)
    return 0.0 if c is None else (c[2] - c[0]) * 1000.0 / escala


def _fabricacao_abaixo_da_planta(pavimento, tab, escala: int, montagem, fab, n_tipos: int,
                                  largura_coluna: float | None = None):
    """A fabricação em pares de colunas embaixo da planta (10/12/2026, OBRA-1, D-1475), quando a coluna dela não
    cabe ao lado da planta na largura útil e, embaixo, cabe ao menos uma linha com os pares na largura útil. None
    quando a coluna ao lado cabe (fica como estava) ou quando nem embaixo cabe. `largura_coluna`: a da coluna inteira,
    com os quadros empilhados na fabricação (None: só a fabricação)."""
    larg_planta, alt_planta = _largura_mm(montagem, escala), _altura_mm(montagem, escala)
    if larg_planta + ENTRE_PLANTA_E_QUADRO_MM + (largura_coluna or _largura_mm(fab, escala)) <= LARGURA_UTIL_MM:
        return None
    sobra = ALTURA_MAXIMA_COLUNA_MM - alt_planta - ENTRE_PLANTA_E_QUADRO_MM - FAB_TITULO
    linhas = int(sobra // FAB_LINHA)
    if linhas < 1:
        return None
    pares = math.ceil(n_tipos / linhas)
    if pares * (FAB_ROTULO + FAB_DESENHO) > LARGURA_UTIL_MM:
        return None
    linhas = math.ceil(n_tipos / pares)          # colunas equilibradas
    return documento_fabricacao(pavimento, tab, escala, linhas=linhas)


def _altura_mm(doc, escala: int) -> float:
    from estructo.desenho import folha as fl
    c = fl.caixa_ocupada(doc)
    return 0.0 if c is None else (c[3] - c[1]) * 1000.0 / escala


# EO.4 (folhas 027 e 028 da entrega real): o detalhe típico «Detalhe de parede sobre laje» (vigotas justapostas sob
# a alvenaria) nas duas folhas, da biblioteca do escritório (DT.1, fora do repositório)
TIPICO_PAREDE_SOBRE_LAJE = "LAJ-VIGOTA-JUSTAPOSTA"
NO_PE_DA_FOLHA = "no_pe_da_folha"     # o documento vai ao pé da folha, como os detalhes típicos


def documentos_parede_sobre_laje(pavimento, biblioteca=None) -> list:
    """Dois documentos (um por folha) com o detalhe típico da biblioteca do escritório, ou [] quando ele não está lá."""
    from estructo.desenho import detalhes_tipicos as dt
    from estructo.desenho import tipico_parametrico as tp
    modelo = dt.procurar(biblioteca if biblioteca is not None else dt.biblioteca_do_escritorio(),
                         TIPICO_PAREDE_SOBRE_LAJE)
    if modelo is None:
        return []
    saida = []
    for folha in (POSITIVA, NEGATIVA):
        doc = tp.preencher(modelo, {}, None, nome=f"{pavimento.nome} - Detalhe de parede sobre laje ({folha})")
        doc.tipo = TIPO_TABELA
        doc.aplicacao = {"tipo": ld.TIPO, "formato": "tipico", "modelo": modelo.id, "lajes": [],
                         "objetos": [o.id for o in doc.objetos]}
        saida.append(doc)
    return saida


# níveis da planta positiva das maciças que entram na planta de montagem (EO.4): tudo menos a fôrma, os títulos dela e
# o título da planta, que a montagem já desenha
NIVEIS_FORA_DA_JUNCAO = (ld.N_FORMA, ld.N_PILAR, ld.N_ROTULO, ld.N_TITULO, ld.N_ESCALA, N_ENCHIMENTO)


def juntar_positivas(montagem, positiva, trelicadas: list, com_ferros: bool = True) -> None:
    """EO.4: a planta positiva das maciças entra na planta de montagem das treliçadas (uma planta «Armadura positiva»
    só, como a folha 027 da entrega real). Os objetos dela (ferros, nomes das maciças, tarjas) vão para a montagem com
    os mesmos ids, e os dados de `aplicacao` (lajes, papéis, distribuição e lajes do 3D, recusadas) se somam. O nome
    das treliçadas já está na montagem; `com_ferros` False deixa de fora os ferros (armação do TQS, que a montagem já
    traz inteira)."""
    nomes_trel = {lp.nome for lp in trelicadas} | {f"h={round(lp.painel.h * 100):d}" for lp in trelicadas}
    ap_m, ap_p = dict(montagem.aplicacao or {}), positiva.aplicacao or {}
    ids_trel = {str(lp.laje_id) for lp in trelicadas}
    papeis = ap_p.get("papeis") or {}
    novos, grupos, pula_h = [], [], False
    for o in positiva.objetos:
        if o.nivel in NIVEIS_FORA_DA_JUNCAO or (not com_ferros and o.ferro is not None):
            continue
        papel = papeis.get(o.id)
        if papel and str(papel[0]) in ids_trel:     # barras das nervuras das treliçadas: a montagem já as tem
            continue
        if o.nivel == ld.N_NOME and o.anotacao is not None:
            texto = o.anotacao.texto
            # o nome da treliçada e o h= logo depois dele (a montagem já os tem); o h= das maciças fica (OBRA-3 R02,
            # 019: a L105 maciça perdia o «h=16» porque a treliçada também tinha 16 cm)
            if texto.startswith("h="):
                if pula_h:
                    pula_h = False
                    continue
                if grupos and len(grupos[-1]) == 1:
                    grupos[-1].append(o)
            elif texto in nomes_trel:
                pula_h = True
                continue
            else:
                pula_h = False
                grupos.append([o])
        novos.append(o)
    # CT.4: as marcas das maciças continuam as da montagem (as duas plantas numeram desde N1)
    base = max((o.ferro.marca or 0 for o in montagem.objetos if o.ferro is not None), default=0)
    for o in novos:
        if base and o.ferro is not None and o.ferro.marca:
            o.ferro.marca += base
    # por baixo do título e da escala (os dois últimos da montagem), por cima dos blocos
    corte = len(montagem.objetos) - sum(1 for o in montagem.objetos if o.nivel in (ld.N_TITULO, ld.N_ESCALA))
    montagem.objetos[corte:corte] = novos
    # o nome e o h= das maciças que caem sobre a chamada de um ferro da montagem descem ou sobem juntos (019: L105)
    _afastar_nomes_dos_ferros(montagem.objetos, grupos, (montagem.escala or ld.E) / 1000.0)
    niveis = {n.numero for n in montagem.niveis}
    montagem.niveis += [n for n in positiva.niveis if n.numero not in niveis
                        and n.numero not in NIVEIS_FORA_DA_JUNCAO]
    ap_m["lajes"] = list(dict.fromkeys([*ap_m.get("lajes", []), *ap_p.get("lajes", [])]))
    ap_m["objetos"] = [o.id for o in montagem.objetos]
    ids_3d = {l3.get("id") for l3 in ap_m.get("lajes_3d") or ()}
    ap_m["lajes_3d"] = [*(ap_m.get("lajes_3d") or ()), *(l3 for l3 in ap_p.get("lajes_3d") or ()
                                                          if l3.get("id") not in ids_3d)]
    for chave in ("papeis", "distribuicao_3d"):
        if ap_p.get(chave):
            ap_m[chave] = {**(ap_m.get(chave) or {}), **ap_p[chave]}
    if ap_p.get("impossiveis"):
        ap_m["impossiveis"] = [*ap_m.get("impossiveis", []), *ap_p["impossiveis"]]
    montagem.aplicacao = ap_m
