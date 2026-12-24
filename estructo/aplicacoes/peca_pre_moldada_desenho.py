"""Desenho de fôrma da peça pré-moldada (PRE.4; PRE.16a, D-2788): um por grupo de peças iguais. Sem Qt.

No formato do módulo de pré-moldados do TQS. Viga: planta com as alças, elevação e a seção à direita, no dobro da escala.
Pilar: em pé, em duas vistas, com os níveis, o trecho do cálice hachurado e os cortes. Embaixo, o quadro com a
quantidade, o volume e o peso. Documento «forma_pre_moldado», pasta «Pré-moldados» do edifício. Coordenadas em m do
comprimento da peça; as seções saem multiplicadas pela razão entre as duas escalas, com a cota na medida real.
"""
from __future__ import annotations

import itertools
import math

from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes.sapata_desenho import N_COTA, N_SECAO, N_TITULO
from estructo.desenho import documento as dd
from estructo.desenho.titulos import TITULO_DETALHE_MM
from estructo.geometria import arestas_peca
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.modelo.elementos import DesenhoPlanta
from estructo.unidades import KN_POR_TF

TIPO, APLICACAO, PASTA = "forma_pre_moldado", "peca_pre_moldada", "pre_moldados"
N_AUXILIAR, N_MARCA_CORTE, N_DADOS, N_ALCA, N_CALICE = 240, 241, 242, 232, 231
NIVEIS = ((N_SECAO, "Peça"), (N_AUXILIAR, "Furos e arestas encobertas"), (N_COTA, "Cotas e níveis"),
          (N_MARCA_CORTE, "Marcas dos cortes"), (N_DADOS, "Quadro da peça"), (N_ALCA, "Alças de içamento"),
          (N_CALICE, "Trecho no cálice"), (N_TITULO, "Título"))
SUBTITULO_MM = 2.8
COTA_1, COTA_2, COTA_3 = 4.0, 7.0, 10.0      # afastamento das linhas de cota (em t = 2 mm de papel)
TEXTO_DA_COTA = 1.4                  # altura que o texto ocupa acima da linha de cota (t)
MEDIDA_CURTA = 1.6                   # trecho em que o texto da cota encosta no vizinho (t)
TRACO, VAO_TRACO = 4.0, 2.0          # tracejado (mm de papel)
LINHA = 1.8                          # entrelinha das notas (t)
CORTE_EM = 0.62                      # posição da marca do corte na peça, fora do meio, onde fica o número da cota
ALCA_MM = 1.5                        # raio da alça na elevação (mm de papel)
HACHURA_MM = 1.2
COLUNAS_VIGA = (("Pavimento", ""), ("Quant.", ""), ("Volume", "unit. m³"), ("Volume", "total m³"), ("Peso", "unit. tf"),
                ("Peso", "total tf"))
LARGURAS_MM = (37.0, 16.0, 25.0, 25.0, 25.0, 25.0)
CABECALHO_MM, LINHA_MM = 9.6, 5.0


def documentos(edificio, criterios=(), lista=None) -> list[dd.DocumentoDesenho]:
    """Um documento por grupo de peças iguais, do edifício (sem pavimento), na ordem da folha: pilares e vigas."""
    lista = pc.pecas(edificio, criterios) if lista is None else lista
    if not lista:
        return []
    escala = round(pc._criterio("pre_moldados_escala_forma", edificio, criterios))
    da_secao = round(pc._criterio("pre_moldados_escala_secao", edificio, criterios))
    alca = pc._criterio("pre_moldados_alca_viga", edificio, criterios)
    nomes = {p.id: p.nome + (f" ({len(edificio.instancias_de(p.id))}×)" if len(edificio.instancias_de(p.id)) > 1 else "")
             for p in edificio.pavimentos}
    return [_documento(g, escala, da_secao, alca, nomes, k) for k, g in enumerate(pc.grupos(lista))]


def _cm(v: float) -> str:
    return sd.texto_cm(v).replace(".", ",")


def _documento(grupo, escala: int, da_secao: int, alca: float, pavimentos: dict, ordem: int) -> dd.DocumentoDesenho:
    f = sd._Folha(escala)
    peca, t, k = grupo.peca, f.t, escala / da_secao
    (_viga if peca.elemento == pc.VIGA else _pilar)(f, grupo, k, alca)
    _quadro(f, grupo, pavimentos)
    x0, _y0, _x1, y1 = f.caixa()
    escalas = f"1:{escala}" if da_secao == escala else f"1:{escala}, SEÇÕES 1:{da_secao}"
    f.texto(N_COTA, f"(ESCALA {escalas})", (x0, y1 + 1.8 * t), alinhar="esquerda")
    f.texto(N_TITULO, peca.nome, (x0, y1 + 3.9 * t), altura_mm=TITULO_DETALHE_MM, alinhar="esquerda")
    doc = dd.DocumentoDesenho(tipo=TIPO, nome=peca.nome, escala=escala,
                              niveis=[dd.NivelDesenho(n, nome) for n, nome in NIVEIS], objetos=list(f.objetos))
    doc.pasta = PASTA
    doc.aplicacao = {"tipo": APLICACAO, "peca": peca.nome, "elemento_id": peca.elemento_id, "pecas": grupo.nomes,
                     "quantidade": grupo.quantidade, "ordem_na_folha": ordem, "comprimento": round(peca.comprimento, 6),
                     "volume": round(peca.volume, 6), "peso": round(peca.peso, 6),
                     "objetos": [o.id for o in doc.objetos]}
    return doc


# --- viga -------------------------------------------------------------------------------------------
def _viga(f, grupo, k: float, alca: float) -> None:
    """Planta em cima, elevação embaixo (origem no fundo da ponta inicial) e a seção à direita."""
    peca, t = grupo.peca, f.t
    largura, altura = max(x.u1 for x in peca.trechos), max(x.v1 for x in peca.trechos)
    embaixo_da_planta = COTA_2 if _cadeia(peca) else COTA_1
    y = altura + (embaixo_da_planta + 7.0) * t
    _vista(f, peca, "v", 0.0)
    _vista(f, peca, "u", y)
    _alcas(f, peca, alca, y, largura)
    _furos(f, peca)
    _cotas_do_comprimento(f, peca, y)
    secoes = _secoes_do_corpo(peca)
    for letra, x, s in secoes:
        for yy, sinal in ((y + x.u1, 1.0), (y + x.u0, -1.0)):
            fora = (COTA_1 + 3.6 if sinal > 0.0 else embaixo_da_planta + 3.0) * t
            _marca_da_secao(f, (s, yy + sinal * fora), letra if len(secoes) > 1 else "", sinal)
    x0 = peca.comprimento + (15.0 if peca.dentes[1] else 9.0) * t
    for letra, trecho, _s in secoes:
        x0 = _secao(f, trecho, x0, y + largura, k, f"CORTE {letra}-{letra}" if len(secoes) > 1 else "")


def _cadeia(peca) -> bool:
    return len({round(x.s0, 4) for x in peca.trechos}) > 1


def _secoes_do_corpo(peca) -> list:
    """O primeiro trecho de cada seção fora dos dentes, que já saem cotados na elevação: [(letra, trecho, posição do
    corte)]."""
    fim = peca.comprimento - (peca.dentes[1][0] if peca.dentes[1] else 0.0)
    inicio = peca.dentes[0][0] if peca.dentes[0] else 0.0
    corpo = [x for x in peca.trechos if x.s0 >= inicio - pc.TOL and x.s1 <= fim + pc.TOL] or list(peca.trechos)
    vistos, saida = set(), []
    for x in corpo:
        forma = tuple((round(u - x.u0, 4), round(v - x.v0, 4)) for u, v in x.poligono)
        if forma not in vistos:
            vistos.add(forma)
            saida.append((chr(ord("A") + len(saida) % 26), x, x.s0 + CORTE_EM * (x.s1 - x.s0)))
    return saida


def _marca_da_secao(f, p, letra: str, sinal: float) -> None:
    """A seta para o lado visto (o início da peça), com a perna para a peça."""
    x, y = p
    t = f.t
    f.prim(N_MARCA_CORTE, "Polilinha", [(x, y - sinal * 1.0 * t), (x, y), (x - 1.6 * t, y)])
    f.prim(N_MARCA_CORTE, "Polilinha", [(x - 1.6 * t, y - 0.5 * t), (x - 3.0 * t, y), (x - 1.6 * t, y + 0.5 * t)],
           fechada=True)
    if letra:
        f.texto(N_MARCA_CORTE, letra, (x + 1.2 * t, y), altura_mm=sd.LETRA_CORTE_MM)


def _alcas(f, peca, relativa: float, y: float, largura: float) -> None:
    """As duas alças de içamento, à mesma distância relativa das pontas: tracinho na planta e meia-volta na elevação."""
    c, r = peca.comprimento, ALCA_MM * f.mm
    posicoes = (relativa * c, (1.0 - relativa) * c)
    for s in posicoes:
        trecho = next(x for x in peca.trechos if x.s0 - pc.TOL <= s <= x.s1 + pc.TOL)
        meio = y + (trecho.u0 + trecho.u1) / 2
        f.prim(N_ALCA, "Polilinha", [(s - r, meio - 0.3 * r), (s + r, meio - 0.3 * r), (s + r, meio + 0.3 * r),
                                     (s - r, meio + 0.3 * r)], fechada=True)
        f.prim(N_ALCA, "Polilinha", [(s + r * math.cos(a), trecho.v1 + r * math.sin(a))
                                     for a in (math.pi * n / 8 for n in range(9))])
    topo = y + largura
    for a, b in itertools.pairwise((0.0, *posicoes, c)):
        f.cota((a, topo), (b, topo), (0.0, 1.0), COTA_1 * f.t, b - a)


# --- pilar ------------------------------------------------------------------------------------------
def _pilar(f, grupo, k: float, _alca: float) -> None:
    """O pilar em pé: vista 1 (largura b), vista 2 (altura h) e os cortes à direita. A base fica em y = 0."""
    peca, t = grupo.peca, f.t
    fim, b, h = peca.comprimento, max(x.u1 for x in peca.trechos), max(x.v1 for x in peca.trechos)
    segunda = b + 22.0 * t
    secoes = _secoes_do_corpo(peca)
    for nome, eixo, x0, largura in (("Vista 1", "u", 0.0, b), ("Vista 2", "v", segunda, h)):
        _vista(f, peca, eixo, x0, em_pe=True)
        f.texto(N_COTA, nome, (x0 + largura / 2, fim + 3.2 * t), altura_mm=SUBTITULO_MM)
        if peca.embutimento > pc.TOL:
            u0, u1 = _faces(peca.trechos[0], eixo)
            _hachura(f, x0 + u0, 0.0, x0 + u1, peca.embutimento)
        for letra, _x, s in secoes:
            _marca_do_corte(f, (x0 - (COTA_2 + 5.0) * t, fim if len(secoes) == 1 else s), letra)
    cotas_1 = _cortes_do_comprimento(peca)
    for x, lado in ((0.0, -1.0), (segunda + h, 1.0)):
        for s0, s1 in itertools.pairwise(cotas_1):
            f.cota((x, s0), (x, s1), (lado, 0.0), COTA_1 * t, s1 - s0)
    if len(cotas_1) > 2:
        f.cota((0.0, 0.0), (0.0, fim), (-1.0, 0.0), COTA_2 * t, fim)
    bases = {round(p.cota_base, 4) if p.cota_base is not None else None for p in grupo.pecas}
    if len(bases) == 1 and None not in bases:
        for s in cotas_1:
            _nivel(f, (b + 2.0 * t, s), peca.cota_base + s)
    x = segunda + h + 13.0 * t
    y = fim
    for letra, trecho, _s in secoes:
        y = _corte_do_pilar(f, trecho, x, y, k, letra)


def _hachura(f, x0: float, y0: float, x1: float, y1: float) -> None:
    """Linhas a 45° no trecho que fica dentro do cálice."""
    passo, altura = HACHURA_MM * f.mm * math.sqrt(2.0), y1 - y0
    f.prim(N_CALICE, "Polilinha", [(x0, y1), (x1, y1)])
    a = x0 - altura + passo
    while a < x1 - 1e-9:
        xa, xb = max(a, x0), min(a + altura, x1)
        f.prim(N_CALICE, "Linha", [(xa, y0 + xa - a), (xb, y0 + xb - a)])
        a += passo


def _marca_do_corte(f, p, letra: str) -> None:
    x, y = p
    t = f.t
    f.prim(N_MARCA_CORTE, "Polilinha", [(x - 1.5 * t, y), (x + 3.0 * t, y)])
    _cheio(f, N_MARCA_CORTE, [(x - 1.3 * t, y), (x + 0.1 * t, y), (x - 0.6 * t, y - 1.3 * t)])
    f.texto(N_MARCA_CORTE, letra, (x + 1.2 * t, y - 1.1 * t), altura_mm=sd.LETRA_CORTE_MM)


def _cheio(f, nivel: int, pontos) -> None:
    """Triângulo cheio."""
    f.objetos.append(dd.ObjetoDesenho(nivel=nivel, anotacao=DesenhoPlanta(tipo="Hachura", pontos=list(pontos),
                                                                          padrao_hachura="Sólida", opacidade=1.0)))


def _nivel(f, p, cota: float) -> None:
    """O nível em cm, com o triângulo na linha."""
    x, y = p
    t = f.t
    f.prim(N_COTA, "Polilinha", [(x, y), (x + 4.5 * t, y)])
    _cheio(f, N_COTA, [(x + 3.0 * t, y), (x + 4.2 * t, y), (x + 3.6 * t, y - 0.9 * t)])
    f.texto(N_COTA, pc._numero(cota * 100, 1), (x + 4.4 * t, y + 0.9 * t), alinhar="direita")


def _corte_do_pilar(f, trecho, x: float, y: float, k: float, letra: str) -> float:
    """O corte, como na planta, com o nome em cima e as vistas indicadas; devolve onde começa o corte de baixo."""
    t = f.t
    f.texto(N_MARCA_CORTE, f"Corte {letra}-{letra}", (x, y), altura_mm=SUBTITULO_MM, alinhar="esquerda")
    base = y - 4.0 * t - trecho.h * k
    x += 3.0 * t
    f.prim(N_SECAO, "Polilinha", [(x + (u - trecho.u0) * k, base + (v - trecho.v0) * k) for u, v in trecho.poligono],
           fechada=True)
    f.cota((x, base), (x + trecho.b * k, base), (0.0, -1.0), COTA_1 * t, trecho.b)
    f.cota((x + trecho.b * k, base), (x + trecho.b * k, base + trecho.h * k), (1.0, 0.0), COTA_1 * t, trecho.h)
    f.texto(N_COTA, "Vista 1", (x + trecho.b * k / 2, base - (COTA_1 + 3.0) * t), altura_mm=SUBTITULO_MM)
    f.texto(N_COTA, "Vista 2", (x + trecho.b * k + (COTA_1 + 3.0) * t, base + trecho.h * k / 2), altura_mm=SUBTITULO_MM,
            angulo=math.pi / 2)
    return base - (COTA_1 + 8.0) * t


# --- vistas -----------------------------------------------------------------------------------------
def _faces(trecho, eixo: str) -> tuple[float, float]:
    return (trecho.v0, trecho.v1) if eixo == "v" else (trecho.u0, trecho.u1)


def _vista(f, peca, eixo: str, y: float, em_pe: bool = False) -> None:
    """O contorno da peça vista de lado (`v`) ou de cima (`u`), com o degrau onde a seção muda; deitada, com a altura
    cotada nas pontas."""
    def g(p):
        return (p[1], p[0]) if em_pe else p
    baixo, cima = [], []
    for x in peca.trechos:
        a, b = _faces(x, eixo)
        for lista, valor in ((baixo, y + a), (cima, y + b)):
            for ponto in ((x.s0, valor), (x.s1, valor)):
                if not lista or lista[-1] != ponto:
                    lista.append(ponto)
    f.prim(N_SECAO, "Polilinha", [g(p) for p in _sem_alinhados(baixo) + _sem_alinhados(cima)[::-1]], fechada=True)
    _arestas(f, peca, eixo, y, g)
    if em_pe:
        return
    t, inteira = f.t, max(_faces(x, eixo)[1] for x in peca.trechos)
    for trecho, x, lado, dente in ((peca.trechos[0], 0.0, -1.0, peca.dentes[0]),
                                   (peca.trechos[-1], peca.comprimento, 1.0, peca.dentes[1])):
        a, b = _faces(trecho, eixo)
        rebaixada = eixo == "v" and dente and a > pc.TOL
        if lado > 0.0 and not rebaixada and (a, b) == _faces(peca.trechos[0], eixo):
            continue                                       # as duas pontas iguais: uma cota só
        f.cota((x, y + a), (x, y + b), (lado, 0.0), COTA_1 * t, b - a)
        if rebaixada:                                      # o rebaixo e, na ponta esquerda, a altura inteira
            f.cota((x, y), (x, y + a), (lado, 0.0), COTA_1 * t, a)
            if lado < 0.0 or not peca.dentes[0]:
                f.cota((x, y), (x, y + inteira), (lado, 0.0), COTA_2 * t, inteira)


def _arestas(f, peca, eixo: str, y: float, g) -> None:
    """As arestas dentro do contorno da vista: as das mesas e da alma, ao longo da peça, e as dos degraus entre trechos
    (cheias também em planta, como no TQS)."""
    linhas: list[list] = []                                # [s0, s1, nível, visível]
    for x in peca.trechos:
        for c, visivel in arestas_peca.niveis(x.poligono, eixo).items():
            anterior = next((r for r in linhas if abs(r[1] - x.s0) < pc.TOL and abs(r[2] - c) < pc.TOL
                             and r[3] == visivel), None)
            if anterior is not None:
                anterior[1] = x.s1
            else:
                linhas.append([x.s0, x.s1, c, visivel])
    for s0, s1, c, visivel in linhas:
        _linha(f, g((s0, y + c)), g((s1, y + c)), visivel)
    for a, b in itertools.pairwise(peca.trechos):
        for de, ate, _visivel in arestas_peca.degraus(a.poligono, b.poligono, eixo):
            _linha(f, g((b.s0, y + de)), g((b.s0, y + ate)), True)


def _linha(f, p, q, visivel: bool) -> None:
    """Reta cheia no nível da peça ou, encoberta, tracejada no auxiliar."""
    if visivel:
        f.prim(N_SECAO, "Polilinha", [p, q])
        return
    comprimento = math.dist(p, q)
    u = ((q[0] - p[0]) / comprimento, (q[1] - p[1]) / comprimento)
    s = 0.0
    while s < comprimento - 1e-9:
        fim = min(s + TRACO * f.mm, comprimento)
        f.prim(N_AUXILIAR, "Polilinha", [(p[0] + u[0] * s, p[1] + u[1] * s), (p[0] + u[0] * fim, p[1] + u[1] * fim)])
        s = fim + VAO_TRACO * f.mm


def _sem_alinhados(pontos: list) -> list:
    """A linha sem os vértices do meio de um lado horizontal (dois lances de mesma seção)."""
    return [p for k, p in enumerate(pontos) if k in (0, len(pontos) - 1)
            or not pontos[k - 1][1] == p[1] == pontos[k + 1][1]]


def _furos(f, peca) -> None:
    """Os furos na elevação da viga, numerados; as medidas saem nas notas (`_notas`)."""
    for k, (s, largura, alto, topo, circular) in enumerate(peca.furos, 1):
        trecho = next(x for x in peca.trechos if x.s0 - pc.TOL <= s <= x.s1 + pc.TOL)
        y1 = trecho.v1 - topo
        centro = (s, y1 - alto / 2)
        if circular:
            f.prim(N_AUXILIAR, "Círculo", [centro], raio=largura / 2)
        else:
            f.prim(N_AUXILIAR, "Polilinha", [(s - largura / 2, y1 - alto), (s + largura / 2, y1 - alto),
                                             (s + largura / 2, y1), (s - largura / 2, y1)], fechada=True)
        f.texto(N_COTA, f"F{k}", centro)


def _cortes_do_comprimento(peca) -> list[float]:
    """Onde a cadeia de cotas do comprimento para: pontas, mudanças de seção e topo do cálice."""
    cortes = {0.0, peca.comprimento, *(x.s0 for x in peca.trechos)}
    if peca.embutimento > pc.TOL:
        cortes.add(peca.embutimento)
    cadeia = [0.0]
    for s in sorted(cortes)[1:]:
        if s - cadeia[-1] > pc.TOL:
            cadeia.append(s)
    return cadeia


def _cotas_do_comprimento(f, peca, y: float) -> None:
    """Embaixo da planta: a cadeia dos trechos e, mais afastado, o comprimento da peça."""
    cadeia, fim = _cortes_do_comprimento(peca), peca.comprimento
    if len(cadeia) > 2:
        for a, b in itertools.pairwise(cadeia):
            f.cota((a, y), (b, y), (0.0, -1.0), COTA_1 * f.t, b - a)
    f.cota((0.0, y), (fim, y), (0.0, -1.0), (COTA_2 if len(cadeia) > 2 else COTA_1) * f.t, fim)


# --- seção da viga ----------------------------------------------------------------------------------
def _secao(f, trecho, x: float, y: float, k: float, nome: str) -> float:
    """A seção com o topo em `y`, vista do fim para o início da peça (para onde a seta aponta), com o nome dela embaixo;
    devolve onde começa a seguinte."""
    t = f.t
    contorno = [((u - trecho.u0) * k, (v - trecho.v1) * k) for u, v in trecho.poligono]
    f.prim(N_SECAO, "Polilinha", [(x + u, y + v) for u, v in contorno], fechada=True)
    abaixo, ao_lado = _cotas_da_secao(f, contorno, x, y, k)
    legenda = [nome] if nome else []
    if trecho.secao:
        legenda.append(f"{trecho.secao} {_cm(trecho.b)} × {_cm(trecho.h)}")
    for n, linha in enumerate(legenda):
        f.texto(N_MARCA_CORTE, linha, (x, y - trecho.h * k - abaixo - (2.0 + LINHA * n) * t), alinhar="esquerda")
    return x + max(trecho.b * k + ao_lado, 14.0 * t) + 6.0 * t


def _cotas_da_secao(f, contorno, x: float, y: float, k: float) -> tuple[float, float]:
    """As cotas da seção: a largura em cima; na de catálogo, também as abas e a alma na face mais larga; à direita, as
    mesas, as mísulas e a alma e, por fora, a altura. Devolve quanto elas ocupam embaixo e do lado."""
    t = f.t
    altura, largura = -min(v for _u, v in contorno), max(u for u, _v in contorno)
    faces = [(v0, sinal, min(us), max(us)) for v0, sinal in ((0.0, 1.0), (-altura, -1.0))
             if (us := [u for u, v in contorno if abs(v - v0) < pc.TOL])]
    larga = max(faces, key=lambda c: round(c[3] - c[2], 4))
    todos = _unicos(u for u, _v in contorno)
    cadeia = todos
    if len(faces) == 2:
        outra = faces[1] if larga is faces[0] else faces[0]
        so_da_outra = [u for u in todos if min(abs(u - outra[2]), abs(u - outra[3])) < pc.TOL
                       and min(abs(u - larga[2]), abs(u - larga[3])) > pc.TOL]
        sem = [u for u in todos if u not in so_da_outra]
        cadeia = sem if len(sem) > 2 else todos
    abaixo = 0.0
    for v0, sinal, u0, u1 in faces:
        e_larga = v0 == larga[0]
        if not e_larga and abs((u1 - u0) - (larga[3] - larga[2])) < pc.TOL:
            continue
        por_fora = e_larga and len(cadeia) > 2
        if por_fora:
            for a, b in itertools.pairwise(cadeia):
                f.cota((x + a, y + v0), (x + b, y + v0), (0.0, sinal), COTA_1 * t, (b - a) / k)
        fora = (COTA_2 if por_fora else COTA_1) * t
        f.cota((x + u0, y + v0), (x + u1, y + v0), (0.0, sinal), fora, (u1 - u0) / k)
        if sinal < 0.0:
            abaixo = fora + TEXTO_DA_COTA * t
    alturas, direita, por_fora = _unicos(v for _u, v in contorno), x + largura, COTA_1
    if len(alturas) > 2:
        por_fora = COTA_2
        for a, b in itertools.pairwise(alturas):
            curta = b - a <= MEDIDA_CURTA * t
            f.cota((direita, y + a), (direita, y + b), (1.0, 0.0), COTA_1 * t, (b - a) / k, texto=" " if curta else None)
            if curta:                                      # a mísula curta: o número ao lado da linha
                f.texto(N_COTA, _cm((b - a) / k), (direita + (COTA_1 + 1.1) * t, y + (a + b) / 2), alinhar="esquerda")
    f.cota((direita, y - altura), (direita, y), (1.0, 0.0), por_fora * t, altura / k)
    return abaixo, (por_fora + 1.0) * t


def _unicos(valores) -> list[float]:
    saida: list[float] = []
    for v in sorted(valores):
        if not saida or v - saida[-1] > pc.TOL:
            saida.append(v)
    return saida


# --- quadro -----------------------------------------------------------------------------------------
def _quadro(f, grupo, pavimentos: dict) -> None:
    """Quantidade, volume e peso, por pavimento na viga; embaixo, os nomes das peças e as notas."""
    peca, mm = grupo.peca, f.mm
    e_viga = peca.elemento == pc.VIGA
    v, p = peca.volume, peca.peso / KN_POR_TF

    def linha(nome, n, unitario=True):
        valores = [str(n), pc._numero(v) if unitario else "", pc._numero(v * n), pc._numero(p) if unitario else "",
                   pc._numero(p * n)]
        return [nome, *valores] if e_viga else valores
    if e_viga:
        quantos: dict[str, int] = {}
        for x in grupo.pecas:
            quantos[x.pavimento_id] = quantos.get(x.pavimento_id, 0) + x.quantidade
        linhas = [linha(pavimentos.get(i, i), n) for i, n in quantos.items()]
        linhas.append(linha("Total", grupo.quantidade, unitario=False))
    else:
        linhas = [linha("", grupo.quantidade)]
    colunas = list(zip(COLUNAS_VIGA, LARGURAS_MM))[0 if e_viga else 1:]
    letra = sd.TEXTO_MM * sd.LARGURA_LETRA
    larguras = [max(w, 4.0 + letra * max(len(x[i]) for x in linhas)) * mm for i, (_c, w) in enumerate(colunas)]
    x0, y0, *_ = f.caixa()
    y0 -= 3.0 * f.t
    xs = [x0, *(x0 + w for w in itertools.accumulate(larguras))]
    ys = [y0, *(y0 - (CABECALHO_MM + LINHA_MM * k) * mm for k in range(len(linhas) + 1))]
    for y in ys:
        f.prim(N_DADOS, "Linha", [(xs[0], y), (xs[-1], y)])
    for x in xs:
        f.prim(N_DADOS, "Linha", [(x, ys[0]), (x, ys[-1])])
    for i, ((cima, baixo), _w) in enumerate(colunas):
        for texto, dy in ((cima, 0.28), (baixo, 0.72)):
            if texto:
                f.texto(N_DADOS, texto, (xs[i] + 2.0 * mm, y0 - dy * CABECALHO_MM * mm), alinhar="esquerda")
        for n, valores in enumerate(linhas):
            meio = (ys[n + 1] + ys[n + 2]) / 2
            if e_viga and i == 0:
                f.texto(N_DADOS, valores[i], (xs[i] + 2.0 * mm, meio), alinhar="esquerda")
            elif valores[i]:
                f.texto(N_DADOS, valores[i], ((xs[i] + xs[i + 1]) / 2, meio))
    for n, texto in enumerate(_notas(grupo)):
        f.texto(N_DADOS, texto, (x0, ys[-1] - (1.6 + LINHA * n) * f.t), alinhar="esquerda")


def _notas(grupo) -> list[str]:
    """As peças do grupo e o que o desenho não mostra: os furos e as dobras em planta."""
    peca = grupo.peca
    notas = sd.quebrar(f"Peças: {', '.join(grupo.nomes)}")
    for k, (s, largura, alto, topo, circular) in enumerate(peca.furos, 1):
        medida = f"ø{_cm(largura)}" if circular else f"{_cm(largura)} × {_cm(alto)}"
        notas += sd.quebrar(f"Furo F{k}: {medida} cm, centro a {_cm(s)} cm da ponta esquerda, topo a {_cm(topo)} cm do "
                            "topo da viga")
    if peca.dobras:
        notas += sd.quebrar("Vistas desenvolvidas pelo eixo. Dobra em planta: " + "; ".join(
            f"{_cm(s)} cm da ponta esquerda, {pc._numero(abs(g), 1)}° à {'esquerda' if g > 0 else 'direita'}"
            for s, g in peca.dobras[:3]) + ("; e outras" if len(peca.dobras) > 3 else ""))
    return notas
