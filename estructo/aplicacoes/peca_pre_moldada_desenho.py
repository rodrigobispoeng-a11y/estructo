"""Desenho de fôrma da peça pré-moldada (PRE.4; PRE.16a, D-2788): um por grupo de peças iguais. Sem Qt.

No formato do módulo de pré-moldados do TQS, na arrumação de uma obra detalhada com ele. Viga: elevação com as alças e os
apoios de estoque, planta e a seção, no dobro da escala. Pilar: em pé, em duas vistas, com os níveis contados da base, o
trecho do cálice hachurado e os cortes. Embaixo, o quadro com a quantidade, o volume e o peso. Documento
«forma_pre_moldado», pasta «Pré-moldados» do edifício. Coordenadas em m do comprimento da peça; as seções saem multiplicadas pela razão entre as duas escalas, com a cota na medida real.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, replace

from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes.sapata_desenho import N_COTA, N_SECAO, N_TITULO
from estructo.desenho import documento as dd
from estructo.desenho.titulos import TITULO_DETALHE_MM
from estructo.geometria import arestas_peca, consolo_na_peca, vista_3d_peca
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.modelo.elementos import DesenhoPlanta
from estructo.unidades import KN_POR_TF

TIPO, APLICACAO, PASTA = "forma_pre_moldado", "peca_pre_moldada", "pre_moldados"
N_AUXILIAR, N_MARCA_CORTE, N_DADOS, N_ALCA, N_CALICE, N_FURO, N_PINO = 240, 241, 242, 232, 231, 233, 234
N_ESPERA = 235
N_SUBTITULO = 227                    # títulos das vistas, em cinza (a indicação dos detalhes de pilares)
NIVEIS = ((N_SECAO, "Peça"), (N_AUXILIAR, "Furos e arestas encobertas"), (N_COTA, "Cotas e níveis"),
          (N_MARCA_CORTE, "Marcas dos cortes"), (N_DADOS, "Quadro da peça"), (N_ALCA, "Alças de içamento"),
          (N_CALICE, "Trecho no cálice"), (N_FURO, "Furo de levantamento e bainhas"),
          (N_PINO, "Pinos dos consolos"), (N_ESPERA, "Barras que saem do topo"),
          (N_SUBTITULO, "Títulos das vistas"), (N_TITULO, "Título"))
SUBTITULO_MM = 2.8
COTA_1, COTA_2, COTA_3 = 4.0, 7.0, 10.0      # afastamento das linhas de cota (em t = 2 mm de papel)
TEXTO_DA_COTA = 1.4                  # altura que o texto ocupa acima da linha de cota (t)
MEDIDA_CURTA = 1.6                   # trecho em que o texto da cota encosta no vizinho (t)
TRACO, VAO_TRACO = 4.0, 2.0          # tracejado (mm de papel)
LINHA = 1.8                          # entrelinha das notas (t)
CORTE_EM = 0.62                      # posição da marca do corte na peça, fora do meio, onde fica o número da cota
MARCA_LIVRE = 4.5                    # alturas de texto, entre as marcas de dois cortes
ALCA_MM = 1.5                        # raio da alça na elevação (mm de papel)
HACHURA_MM = 1.2
PONTA_ALEM_DO_FURO = 0.45            # m de peça mostrados além do furo ou do dente, no detalhe da ponta
FURO = 0.05                          # diâmetro do furo de levantamento (m)
COLUNAS_VIGA = (("Pavimento", ""), ("Quant.", ""), ("Volume", "unit. m³"), ("Volume", "total m³"), ("Peso", "unit. tf"),
                ("Peso", "total tf"))
LARGURAS_MM = (37.0, 16.0, 25.0, 25.0, 25.0, 25.0)
CABECALHO_MM, LINHA_MM = 9.6, 5.0
COTA_DA_PONTA = 2.0                  # a altura da ponta do consolo, entre ele e a cadeia do comprimento (t)
COTA_DA_BAINHA = 9.5                 # da face do corte à cota total, por fora dos números atravessados (t)
PASSO_NIVEL = 6.0                    # entre as colunas dos níveis que ficam perto demais (t)
VISTA_3D = 8.0                       # entre as outras vistas e a vista 3D (t)
VISTA_3D_MIN_MM = 70.0               # largura mínima da vista 3D da viga curta, que passa da ponta da peça
CENTRO_MM = 1.3                      # raio do símbolo do centro de gravidade
LISTA_LINHAS = 12                    # peças por coluna na lista de montagem


def documentos(edificio, criterios=(), lista=None) -> list[dd.DocumentoDesenho]:
    """Um documento por grupo de peças iguais, do edifício (sem pavimento), na ordem da folha: pilares e vigas."""
    lista = pc.pecas(edificio, criterios) if lista is None else lista
    if not lista:
        return []
    grupos = pc.grupos(lista)
    return [documento_do_grupo(edificio, g, criterios, k, marca) for k, (g, marca) in enumerate(zip(grupos, pc.marcas(grupos)))]


def documento_do_grupo(edificio, grupo, criterios=(), ordem: int = 0, marca: str = "",
                       com_titulo: bool = True) -> dd.DocumentoDesenho:
    """`marca`: o nome do grupo no título, «FP1» e «FV1» na fôrma sozinha; `com_titulo`: a fôrma ao lado da armadura sai sem
    ele."""
    escala = round(pc._criterio("pre_moldados_escala_forma", edificio, criterios))
    da_secao = round(pc._criterio("pre_moldados_escala_secao", edificio, criterios))
    peca = grupo.peca
    icamento = (pc.alca_da_viga(edificio, peca, criterios)[0] / peca.comprimento if peca.elemento == pc.VIGA
                else pc.pontos_do_pilar(edificio, peca.comprimento, criterios))
    nomes = {p.id: p.nome + (f" ({len(edificio.instancias_de(p.id))}×)" if len(edificio.instancias_de(p.id)) > 1 else "")
             for p in edificio.pavimentos}
    em_3d = pc._criterio("pre_moldados_vista_3d", edificio, criterios) >= 0.5
    furo = pc._criterio("pre_moldados_furo_pino", edificio, criterios)
    return _documento(grupo, escala, da_secao, icamento, nomes, ordem, marca or peca.nome, com_titulo, em_3d, furo)


def lista_de_nomes(nomes) -> list[str]:
    """«P1-P2-P3», em linhas, embaixo do título do pilar."""
    return [linha.replace("- ", "-").replace(" ", "") if " (" not in linha else linha
            for linha in sd.quebrar("- ".join(nomes))]


def caixa(doc) -> tuple:
    """A caixa (m) do desenho, com os textos."""
    f = sd._Folha(doc.escala)
    return f.caixa(doc.objetos)


def _cm(v: float) -> str:
    return sd.texto_cm(v).replace(".", ",")


def _documento(grupo, escala: int, da_secao: int, icamento, pavimentos: dict, ordem: int,
               marca: str, com_titulo: bool, em_3d: bool = True, furo: float = 0.038) -> dd.DocumentoDesenho:
    f = sd._Folha(escala)
    peca, k = grupo.peca, escala / da_secao
    if peca.elemento == pc.VIGA:
        _viga(f, grupo, k, icamento, em_3d, furo)
    else:
        _pilar(f, grupo, k, icamento, em_3d)
    _quadro(f, grupo, pavimentos)
    if com_titulo:
        _titulo(f, grupo, marca, escala, da_secao)
    doc = dd.DocumentoDesenho(tipo=TIPO, nome=peca.nome, escala=escala,
                              niveis=[dd.NivelDesenho(n, nome) for n, nome in NIVEIS], objetos=list(f.objetos))
    doc.pasta = PASTA
    doc.aplicacao = {"tipo": APLICACAO, "peca": peca.nome, "marca": marca, "elemento_id": peca.elemento_id,
                     "pecas": grupo.nomes, "quantidade": grupo.quantidade, "ordem_na_folha": ordem, "comprimento": round(peca.comprimento, 6),
                     "volume": round(peca.volume, 6), "peso": round(peca.peso, 6),
                     "objetos": [o.id for o in doc.objetos]}
    return doc


def _titulo(f, grupo, marca: str, escala: int, da_secao: int) -> None:
    """De baixo para cima: a escala, os nomes dos pilares e o nome do grupo com a repetição ao lado."""
    peca, t = grupo.peca, f.t
    x0, _y0, _x1, y1 = f.caixa()
    escalas = f"1:{escala}" if da_secao == escala else f"1:{escala}, SEÇÕES 1:{da_secao}"
    f.texto(N_COTA, f"(ESCALA {escalas})", (x0, y1 + 1.8 * t), alinhar="esquerda")
    y1 += 4.1 * t
    if peca.elemento == pc.PILAR:                          # na viga, os nomes saem na lista por pavimento
        for linha in reversed(lista_de_nomes(grupo.nomes)):
            f.texto(N_COTA, linha, (x0, y1), altura_mm=SUBTITULO_MM, alinhar="esquerda")
            y1 += 2.3 * t
    f.texto(N_TITULO, marca, (x0, y1 + 0.3 * t), altura_mm=TITULO_DETALHE_MM, alinhar="esquerda")
    if grupo.quantidade > 1:
        f.texto(N_SUBTITULO, f"{grupo.quantidade}X",
                (x0 + (len(marca) + 1) * sd.LARGURA_LETRA * TITULO_DETALHE_MM * f.mm, y1 + 0.3 * t),
                altura_mm=TITULO_DETALHE_MM, alinhar="esquerda")


# --- viga -------------------------------------------------------------------------------------------
def _viga(f, grupo, k: float, alca: float, em_3d: bool = True, furo: float = 0.038) -> None:
    """Elevação em cima (origem no fundo da ponta inicial), planta, os furos das pontas e, embaixo, a seção e a vista 3D."""
    peca, t = grupo.peca, f.t
    em_pe = _furos_em_pe(peca, furo)
    largura, altura = max(x.u1 for x in peca.trechos), max(x.v1 for x in peca.trechos)
    fim = peca.comprimento
    _vista(f, peca, "v", 0.0)
    _alcas(f, peca, alca)
    _furos(f, peca)
    for x in em_pe:
        for s in (x.s - x.raio, x.s + x.raio):
            _linha(f, (s, x.v0), (s, x.v1), False)
    posicoes = (0.0, alca * fim, (1.0 - alca) * fim, fim)
    _corrente(f, posicoes, altura, 1.0, COTA_1)
    f.cota((0.0, altura), (fim, altura), (0.0, 1.0), COTA_2 * t, fim)
    _titulo_da_vista(f, "ELEVAÇÃO", altura + (COTA_2 + 3.2) * t)
    cadeia = _cortes_do_comprimento(peca)
    apoios = COTA_1
    if len(cadeia) > 2:
        _corrente(f, cadeia, 0.0, -1.0, COTA_1)
        apoios = COTA_2 + 1.5
    base = _apoios(f, posicoes, apoios)
    # planta
    titulo = base - 6.0 * t
    y = titulo - (COTA_1 + 7.5) * t - largura
    _titulo_da_vista(f, "PLANTA", titulo)
    _vista(f, peca, "u", y)
    _alcas_em_planta(f, peca, alca, y)
    _corrente(f, posicoes, y + largura, 1.0, COTA_1)
    f.cota((0.0, y), (fim, y), (0.0, -1.0), COTA_1 * t, fim)
    secoes = _secoes_do_corpo(peca)
    for letra, x, s in secoes:
        for yy, sinal, fora in ((y + x.u1, 1.0, COTA_1 + 3.4), (y + x.u0, -1.0, COTA_1 + 3.0)):
            _marca_da_secao(f, (s, yy + sinal * fora * t), letra if len(secoes) > 1 else "", sinal)
    baixo = _chamadas_dos_furos(f, em_pe, y, fim, [s for _l, _x, s in secoes]) if em_pe else y - COTA_1 * t
    if em_pe:
        baixo = _pontas_com_furo(f, peca, em_pe, k, baixo - 6.0 * t)
    # seções
    titulo = baixo - 8.5 * t
    _titulo_da_vista(f, "SEÇÃO" if len(secoes) == 1 else "SEÇÕES", titulo)
    x0 = 0.0
    for letra, trecho, _s in secoes:
        topo = titulo - (COTA_2 + 3.5) * t
        for x in em_pe:
            if x.no_inicio and trecho.u0 < x.u - x.raio and x.u + x.raio < trecho.u1:        # atrás do corte, que olha para o início
                for u in (x.u - x.raio, x.u + x.raio):
                    _linha(f, *((x0 + (u - trecho.u0) * k, topo + (v - trecho.v1) * k) for v in (x.v1, x.v0)), False)
        x0 = _secao(f, trecho, x0, topo, k, f"CORTE {letra}-{letra}" if len(secoes) > 1 else "")
    if em_3d and not peca.dobras:
        x0 += (VISTA_3D - 6.0) * t
        _titulo_da_vista(f, "VISTA 3D", titulo, x0)
        _vista_3d(f, peca, x0, titulo - 2.0 * t, (alca * fim, (1.0 - alca) * fim),
                  largura=max(fim - x0, VISTA_3D_MIN_MM * f.mm))


def _titulo_da_vista(f, texto: str, y: float, x: float = 0.0) -> None:
    f.texto(N_SUBTITULO, texto, (x, y), altura_mm=SUBTITULO_MM, alinhar="esquerda")


# --- vista 3D ---------------------------------------------------------------------------------------
def _vista_3d(f, peca, x0: float, topo: float, alcas, largura: float | None = None, altura: float | None = None) -> None:
    """A peça em 3D, sem escala, com as alças e o centro de gravidade: o canto de cima à esquerda em (`x0`, `topo`), reduzida
    para caber na `largura` ou na `altura` (D-2824)."""
    v3, t = vista_3d_peca, f.t
    vista = v3.Vista(peca)
    linhas = vista.linhas()
    xs, ys = zip(*(p for linha in (*linhas, *vista.pinos()) for p in linha))
    k = min(1.0, *(q / (max(z) - min(z)) for q, z in ((largura, xs), (altura, ys)) if q))
    proj = vista.projecao

    def na_folha(p):
        return x0 + (p[0] - min(xs)) * k, topo + (p[1] - max(ys)) * k
    for a, b in linhas:
        f.prim(N_SECAO, "Linha", [na_folha(a), na_folha(b)])
    for a, b in vista.pinos():
        f.prim(N_PINO, "Linha", [na_folha(a), na_folha(b)])
    r = ALCA_MM * f.mm / k                                 # a alça e o símbolo têm tamanho de papel
    for s in alcas:
        x = _trecho_em(peca, s)
        meia_volta = [(r * math.cos(a), r * math.sin(a)) for a in (math.pi * n / 8 for n in range(9))]
        meio = (x.u0 + x.u1) / 2 + math.copysign(1.0, peca.comprimento / 2 - s) * peca.alcas_fora if peca.elemento == pc.PILAR else v3.lugar_da_alca(peca, x)
        pontos = ([v3.ponto(peca, s + i, meio, x.v0 - j) for i, j in meia_volta] if peca.elemento == pc.PILAR
                  else [v3.ponto(peca, s + i, meio, x.v1 + j) for i, j in meia_volta])
        for a, b in vista.visiveis(itertools.pairwise(pontos)):
            f.prim(N_ALCA, "Linha", [na_folha(a), na_folha(b)])
    s, u, v = v3.centro_de_gravidade(peca)
    x, y = na_folha(proj(v3.ponto(peca, s, u, v)))
    r = CENTRO_MM * f.mm
    f.prim(N_AUXILIAR, "Círculo", [(x, y)], raio=r)
    f.prim(N_AUXILIAR, "Linha", [(x - 1.6 * r, y), (x + 1.6 * r, y)])
    f.prim(N_AUXILIAR, "Linha", [(x, y - 1.6 * r), (x, y + 1.6 * r)])
    fundo = topo - (max(ys) - min(ys)) * k
    notas = ["Centro de gravidade:", f"{_cm(s)} cm da {'base' if peca.elemento == pc.PILAR else 'ponta esquerda'}"]
    if peca.elemento == pc.VIGA:
        notas.append(f"{_cm(v)} cm do fundo")
    for n, nota in enumerate(notas):
        f.texto(N_COTA, nota, (x0, fundo - (2.0 + LINHA * n) * t), alinhar="esquerda")


def _corrente(f, posicoes, y: float, sinal: float, afastamento: float) -> None:
    for a, b in itertools.pairwise(posicoes):
        f.cota((a, y), (b, y), (0.0, sinal), afastamento * f.t, b - a)


def _apoios(f, posicoes, afastamento: float) -> float:
    """Os apoios da peça no estoque e no transporte, embaixo das alças: a cota e as setas para cima. Devolve o fundo."""
    t = f.t
    _corrente(f, posicoes, 0.0, -1.0, afastamento + 2.0)
    y = -(afastamento + 2.0) * t
    for s in posicoes[1:-1]:
        f.prim(N_COTA, "Linha", [(s, y - 1.6 * t), (s, y + 1.4 * t)])
        f.prim(N_COTA, "Polilinha", [(s - 0.4 * t, y + 1.4 * t), (s + 0.4 * t, y + 1.4 * t), (s, y + 2.4 * t)], fechada=True)
    fundo = y - 3.2 * t
    f.texto(N_COTA, "APOIOS NO ESTOQUE/TRANSPORTE", ((posicoes[0] + posicoes[-1]) / 2, fundo))
    return fundo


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


def _alcas(f, peca, relativa: float) -> None:
    """As duas alças de içamento na elevação, à mesma distância relativa das pontas: meia-volta com o nome ao lado."""
    c, r = peca.comprimento, ALCA_MM * f.mm
    for s in (relativa * c, (1.0 - relativa) * c):
        topo = _trecho_em(peca, s).v1
        f.prim(N_ALCA, "Polilinha", [(s + r * math.cos(a), topo + r * math.sin(a))
                                     for a in (math.pi * n / 8 for n in range(9))])
        nome, para_dentro = "Alça de içamento", 1.0 if s < c / 2 else -1.0
        if (1.0 - 2.0 * relativa) * c > 2.4 * sd.LARGURA_LETRA * sd.TEXTO_MM * f.mm * len(nome):
            f.texto(N_COTA, nome, (s + para_dentro * 2.8 * r, topo + 0.8 * f.t),
                    alinhar="esquerda" if para_dentro > 0.0 else "direita")


def _alcas_em_planta(f, peca, relativa: float, y: float) -> None:
    c, r = peca.comprimento, ALCA_MM * f.mm
    for s in (relativa * c, (1.0 - relativa) * c):
        trecho = _trecho_em(peca, s)
        lugar = vista_3d_peca.lugar_da_alca(peca, trecho)
        meio = y + lugar
        f.prim(N_ALCA, "Polilinha", [(s - r, meio - 0.3 * r), (s + r, meio - 0.3 * r), (s + r, meio + 0.3 * r),
                                     (s - r, meio + 0.3 * r)], fechada=True)
        if s > c / 2 and abs(lugar - (trecho.u0 + trecho.u1) / 2) > 0.005:      # fora do meio da largura: cotada na ponta (PRE.11d)
            f.cota((c, y + trecho.u0), (c, meio), (1.0, 0.0), COTA_1 * f.t, lugar - trecho.u0)


def _trecho_em(peca, s: float):
    return next(x for x in peca.trechos if x.s0 - pc.TOL <= s <= x.s1 + pc.TOL)


# --- pilar ------------------------------------------------------------------------------------------
def _pilar(f, grupo, k: float, icamento: tuple[float, float], em_3d: bool = True) -> None:
    """O pilar em pé: vista 1 (largura b), vista 2 (altura h) e os cortes à direita. A base fica em y = 0. O consolo sai nas
    duas vistas, tracejado atrás do pilar, cotado do lado em que aparece, com o nível do topo (PRE.16d, D-2822)."""
    peca, t = grupo.peca, f.t
    fim, b, h = peca.comprimento, max(x.u1 for x in peca.trechos), max(x.v1 for x in peca.trechos)
    consolos = consolo_na_peca.do_pilar(peca)
    esquerda_1, direita_1, lados_1 = _lados_dos_consolos(consolos, "u", b, -1.0)
    esquerda_2, direita_2, lados_2 = _lados_dos_consolos(consolos, "v", h, 1.0)
    niveis = _colunas([*_cortes_do_comprimento(peca), *(c.topo for c in consolos), *(s for s, *_r in peca.bainhas)], 2.0 * t)
    dos_niveis = b + direita_1 + (2.0 + (COTA_1 + 1.5 if lados_1[1.0] else 0.0)) * t
    # o pino do consolo que nasce no topo do pilar passa dele: os títulos sobem
    teto = max([fim, *(c.topo + c.pino.altura for c in consolos if c.pino), *(fim + x.para_fora for x in peca.esperas)])
    segunda = dos_niveis + (20.0 + PASSO_NIVEL * max(coluna for _s, coluna in niveis)) * t + esquerda_2
    secoes = _cortes_do_pilar(peca, consolos, t)
    das_bainhas = _cortes_das_bainhas(peca, len(secoes))
    r = ALCA_MM * f.mm
    ocupados = [(s - r, s + r) for s in (icamento[0], fim - icamento[0], fim - icamento[1])]
    ocupados += [(s - d / 2, s + d / 2) for s, _eixo, _x, d in peca.bainhas]
    if peca.embutimento > pc.TOL:
        ocupados.append((0.0, peca.embutimento))
    for nome, eixo, x0, largura, sobra in (("Vista 1", "u", 0.0, b, esquerda_1), ("Vista 2", "v", segunda, h, esquerda_2)):
        _vista(f, peca, eixo, x0, em_pe=True, consolos=consolos, ocupados=ocupados)
        f.texto(N_COTA, nome, (x0 + largura / 2, teto + 3.2 * t), altura_mm=SUBTITULO_MM)
        if peca.embutimento > pc.TOL:
            u0, u1 = _faces(peca.trechos[0], eixo)
            _hachura(f, x0 + u0, 0.0, x0 + u1, peca.embutimento)
        _bainhas_na_vista(f, peca, eixo, x0)
        for p in _unicos(getattr(x, eixo) for x in peca.esperas):
            f.prim(N_ESPERA, "Linha", [(x0 + p, fim), (x0 + p, fim + peca.esperas[0].para_fora)])
        for letra, _x, marcas, _c in [*secoes, *das_bainhas]:
            for s in marcas:
                _marca_do_corte(f, (x0 - sobra - (COTA_2 + 5.0) * t, s), letra)
    _icamento_do_pilar(f, peca, segunda, segunda + h + direita_2, *icamento)
    # as cadeias de fora saem sempre; as de dentro, só com consolo daquele lado
    for x, lado, dela, sempre in ((-esquerda_1, -1.0, lados_1[-1.0], True), (b + direita_1, 1.0, lados_1[1.0], False),
                                  (segunda - esquerda_2, -1.0, lados_2[-1.0], False),
                                  (segunda + h + direita_2, 1.0, lados_2[1.0], True)):
        cotas = _cortes_do_comprimento(peca, dela) if sempre or dela else []
        for s0, s1 in itertools.pairwise(cotas):
            curta = s1 - s0 <= MEDIDA_CURTA * t            # o número por fora da linha, para não cair no vizinho
            f.cota((x, s0), (x, s1), (lado, 0.0), COTA_1 * t, s1 - s0, texto=" " if curta else None)
            if curta:
                f.texto(N_COTA, _cm(s1 - s0), (x + lado * (COTA_1 + 1.4) * t, (s0 + s1) / 2),
                        alinhar="esquerda" if lado > 0.0 else "direita")
        if len(cotas) > 2 and x == -esquerda_1:
            f.cota((x, 0.0), (x, fim), (lado, 0.0), COTA_2 * t, fim)
    for s, coluna in niveis:
        _nivel(f, (dos_niveis + PASSO_NIVEL * coluna * t, s), s)
    x = segunda + h + direita_2 + 16.0 * t
    y = fim
    if peca.esperas:
        y = _topo_com_esperas(f, peca, x, y, k)
    for letra, trecho, _marcas, dele in secoes:
        y = _corte_do_pilar(f, trecho, x, y, k, letra, dele)
    for letra, trecho, _marcas, dela in das_bainhas:
        y = _corte_da_bainha(f, trecho, x, y, k, letra, dela)
    if em_3d:
        x = f.caixa()[2] + VISTA_3D * t
        f.texto(N_COTA, "Vista 3D", (x, teto + 3.2 * t), altura_mm=SUBTITULO_MM, alinhar="esquerda")
        _vista_3d(f, peca, x, teto, (icamento[0], fim - icamento[0]), altura=teto)


def _lados_dos_consolos(consolos, eixo: str, largura: float, padrao: float) -> tuple[float, float, dict]:
    """(quanto passam da face esquerda, da direita, lado da vista → consolos cotados nele). O do meio vai no lado `padrao`."""
    lados: dict[float, list] = {-1.0: [], 1.0: []}
    esquerda = direita = 0.0
    for c in consolos:
        a, b = c.na_vista(eixo)
        esquerda, direita = max(esquerda, -a), max(direita, b - largura)
        fora = (a + b) / 2 - largura / 2
        lados[padrao if abs(fora) < pc.TOL else math.copysign(1.0, fora)].append(c)
    return esquerda, direita, lados


def _colunas(niveis, altura: float) -> list[tuple[float, int]]:
    """(nível, coluna): o nível perto demais do de baixo passa para a coluna do lado, para um texto não cobrir o outro."""
    ultimos: list[float] = []
    saida = []
    for s in _unicos(niveis):
        coluna = next((n for n, u in enumerate(ultimos) if s - u >= altura), len(ultimos))
        ultimos[coluna:coluna + 1] = [s]
        saida.append((s, coluna))
    return saida


def _cortes_do_pilar(peca, consolos, t: float) -> list[tuple]:
    """[(letra, trecho, posições da marca, consolos)]. Sem consolo, um corte por seção. Com ele, um logo acima de cada nível de
    consolos, olhando para baixo, de cima para baixo; níveis iguais levam a mesma letra."""
    secoes = _secoes_do_corpo(peca)
    if not consolos:
        # a bainha da cinta fica junto do topo (PRE.23n): a marca da seção desce para baixo da marca dela
        perto = [q[0] for q in peca.bainhas if peca.comprimento - q[0] < MARCA_LIVRE * t]
        alto = min(perto) - MARCA_LIVRE * t if perto else peca.comprimento
        return [(letra, x, [alto if len(secoes) == 1 else s], []) for letra, x, s in secoes]
    grupos: list[list] = []
    for c in consolos:                                     # de cima para baixo: os que se cruzam na altura vão juntos
        if grupos and c.topo > min(x.base for x in grupos[-1]) + pc.TOL:
            grupos[-1].append(c)
        else:
            grupos.append([c])

    def forma(trecho):
        return tuple((round(u, 4), round(v, 4)) for u, v in trecho.poligono)
    itens, teto = [], peca.comprimento
    for g in grupos:
        itens.append((min(g[0].topo + 1.5 * t, max(teto, g[0].topo)), g[0].trecho, g))
        teto = min(x.base for x in g)
    ja = {forma(x) for _s, x, _g in itens}
    itens += [(s, x, []) for _letra, x, s in secoes if forma(x) not in ja]
    vistos: dict[tuple, tuple] = {}
    for s, x, g in sorted(itens, key=lambda i: -i[0]):
        chave = (forma(x), frozenset((c.nome, tuple((round(u, 4), round(v, 4)) for u, v in c.planta)) for c in g))
        if chave not in vistos:
            vistos[chave] = (chr(ord("A") + len(vistos) % 26), x, [], g)
        vistos[chave][2].append(s)
    return list(vistos.values())


def _cortes_das_bainhas(peca, ja: int) -> list[tuple]:
    """[(letra, trecho, posições da marca, bainhas)]: um corte por arranjo de bainhas, de cima para baixo; `ja`: as letras usadas."""
    niveis: dict[float, list] = {}
    for b in sorted(peca.bainhas, key=lambda b: -b[0]):
        perto = next((s for s in niveis if s - b[0] < 2 * b[3]), b[0])       # as camadas de uma armadura saem no mesmo corte
        niveis.setdefault(perto, []).append(b)
    vistos: dict[tuple, tuple] = {}
    for s, dela in niveis.items():
        trecho = _trecho_em(peca, s)
        chave = (tuple(trecho.poligono), tuple(sorted({(eixo, round(x, 3), d) for _s, eixo, x, d in dela})))
        if chave not in vistos:
            vistos[chave] = (chr(ord("A") + (ja + len(vistos)) % 26), trecho, [], [b[1:] for b in dela])
        vistos[chave][2].append(s)
    return list(vistos.values())


def _bainhas_na_vista(f, peca, eixo: str, x0: float) -> None:
    """A bainha de frente é um círculo; de lado, duas linhas tracejadas de face a face."""
    de_lado = set()
    for s, ao_longo, x, d in peca.bainhas:
        if ao_longo != eixo:
            f.prim(N_FURO, "Círculo", [(x0 + x, s)], raio=d / 2)
        elif (round(s, 3), d) not in de_lado:
            de_lado.add((round(s, 3), d))
            a, b = _faces(_trecho_em(peca, s), eixo)
            for lado in (-1.0, 1.0):
                _linha(f, (x0 + a, s + lado * d / 2), (x0 + b, s + lado * d / 2), False)


def _cadeia_atravessada(f, cadeia, ponto, lado) -> None:
    """As cotas de trechos curtos, à esquerda ou em cima: o número atravessado na linha, por fora dela."""
    t = f.t
    for a, b in itertools.pairwise(cadeia):
        f.cota(ponto(a), ponto(b), lado, COTA_1 * t, b - a, texto=" ")
        meio, fora = ponto((a + b) / 2), (COTA_1 + 0.8) * t
        f.texto(N_COTA, _cm(b - a), (meio[0] + lado[0] * fora, meio[1] + lado[1] * fora), alinhar="direita" if lado[0] else "esquerda",
                angulo=0.0 if lado[0] else math.pi / 2)


def _corte_da_bainha(f, trecho, x: float, y: float, k: float, letra: str, bainhas) -> float:
    """As bainhas em planta, cotadas entre elas e até as faces, com a chamada embaixo; devolve onde começa o corte de baixo."""
    t = f.t
    f.texto(N_SUBTITULO, f"Corte {letra}-{letra}", (x, y), altura_mm=SUBTITULO_MM, alinhar="esquerda")
    posicoes = {e: _unicos(p for ao_longo, p, _d in bainhas if ao_longo == e) for e in ("u", "v")}
    base = y - (4.0 + (COTA_DA_BAINHA + 1.5 if posicoes["v"] else 0.0)) * t - trecho.h * k
    x += (3.0 + (COTA_DA_BAINHA + 1.5 if posicoes["u"] else COTA_1 + 1.5)) * t

    def g(u, v):
        return x + (u - trecho.u0) * k, base + (v - trecho.v0) * k
    f.prim(N_SECAO, "Polilinha", [g(u, v) for u, v in trecho.poligono], fechada=True)
    for ao_longo, p, d in dict.fromkeys(bainhas):
        for borda in (p - d / 2, p + d / 2):
            pontas = [(trecho.u0, borda), (trecho.u1, borda)] if ao_longo == "u" else [(borda, trecho.v0), (borda, trecho.v1)]
            f.prim(N_FURO, "Linha", [g(*q) for q in pontas])
    for e, (de, ate), ponto, lado in (("u", (trecho.v0, trecho.v1), lambda v: g(trecho.u0, v), (-1.0, 0.0)),
                                      ("v", (trecho.u0, trecho.u1), lambda u: g(u, trecho.v1), (0.0, 1.0))):
        if posicoes[e]:
            _cadeia_atravessada(f, _unicos([de, *posicoes[e], ate]), ponto, lado)
            f.cota(ponto(de), ponto(ate), lado, COTA_DA_BAINHA * t, ate - de)
    if not posicoes["v"]:
        f.cota(g(trecho.u0, trecho.v0), g(trecho.u1, trecho.v0), (0.0, -1.0), COTA_1 * t, trecho.b)
        base -= (COTA_1 + 1.0) * t
    if not posicoes["u"]:
        f.cota(g(trecho.u0, trecho.v0), g(trecho.u0, trecho.v1), (-1.0, 0.0), COTA_1 * t, trecho.h)
    for d in sorted({d for _e, _p, d in bainhas}):
        base -= 2.0 * t
        n = len({(e, p) for e, p, x_ in bainhas if x_ == d})
        f.texto(N_COTA, f"{n}x BAINHA ø{_mm(d)}", (x, base), alinhar="esquerda")
    return base - 5.0 * t


def _topo_com_esperas(f, peca, x: float, y: float, k: float) -> float:
    """O topo em planta, com as barras que saem dele cotadas e o lado para onde cada uma dobra na obra; devolve onde começa o corte de baixo."""
    t, trecho, r = f.t, peca.trechos[-1], max(peca.esperas[0].phi / 2000.0 * k, 0.6 * f.mm)
    f.texto(N_SUBTITULO, "Topo", (x, y), altura_mm=SUBTITULO_MM, alinhar="esquerda")
    base = y - (4.0 + COTA_DA_BAINHA + 1.5) * t - trecho.h * k
    x += (4.5 + COTA_DA_BAINHA) * t

    def g(u, v):
        return x + (u - trecho.u0) * k, base + (v - trecho.v0) * k
    f.prim(N_SECAO, "Polilinha", [g(u, v) for u, v in trecho.poligono], fechada=True)
    for e in peca.esperas:
        c = g(e.u, e.v)
        ux, uy = (e.sentido, 0.0) if e.eixo == "u" else (0.0, e.sentido)
        ponta = (c[0] + ux * 3.0 * t, c[1] + uy * 3.0 * t)
        f.prim(N_ESPERA, "Círculo", [c], raio=r)
        _cheio(f, N_ESPERA, [(c[0] + r * math.cos(a), c[1] + r * math.sin(a)) for a in (math.pi * n / 6 for n in range(12))])
        f.prim(N_ESPERA, "Linha", [c, ponta])
        _cheio(f, N_ESPERA, [ponta, (ponta[0] - ux * t - uy * 0.35 * t, ponta[1] - uy * t + ux * 0.35 * t), (ponta[0] - ux * t + uy * 0.35 * t, ponta[1] - uy * t - ux * 0.35 * t)])
    for (de, ate), valores, ponto, lado in (((trecho.v0, trecho.v1), [e.v for e in peca.esperas], lambda v: g(trecho.u0, v), (-1.0, 0.0)),
                                            ((trecho.u0, trecho.u1), [e.u for e in peca.esperas], lambda u: g(u, trecho.v1), (0.0, 1.0))):
        _cadeia_atravessada(f, _unicos([de, *valores, ate]), ponto, lado)
        f.cota(ponto(de), ponto(ate), lado, COTA_DA_BAINHA * t, ate - de)
    e = peca.esperas[0]
    phi = pc._numero(e.phi, 1).removesuffix(",0")
    for n, linha in enumerate((f"{len(peca.esperas)} barras ø {phi}", f"{_cm(e.para_fora)} cm para fora do topo", "Dobrar na obra, para o lado da seta")):
        f.texto(N_COTA, linha, (x, base - (2.0 + LINHA * n) * t), alinhar="esquerda")
    return base - (2.0 + 3 * LINHA + 3.0) * t


def _icamento_do_pilar(f, peca, segunda: float, borda: float, alca: float, furo: float) -> None:
    """As duas alças de saque na face da frente (tracinho na vista 1, meia-volta na borda da vista 2) e o furo de
    levantamento (círculo na vista 1, passante na 2), cotados a partir da `borda`."""
    fim, r = peca.comprimento, ALCA_MM * f.mm
    for s, lado in ((alca, 1.0), (fim - alca, -1.0)):
        x = _trecho_em(peca, s)
        meio = (x.u0 + x.u1) / 2 + lado * peca.alcas_fora
        f.prim(N_ALCA, "Polilinha", [(meio - 0.3 * r, s - r), (meio + 0.3 * r, s - r), (meio + 0.3 * r, s + r),
                                     (meio - 0.3 * r, s + r)], fechada=True)
        f.prim(N_ALCA, "Polilinha", [(segunda + x.v0 - r * math.sin(a), s + r * math.cos(a))
                                     for a in (math.pi * n / 8 for n in range(9))])
    x, s = _trecho_em(peca, fim - furo), fim - furo
    f.prim(N_FURO, "Círculo", [((x.u0 + x.u1) / 2, s)], raio=FURO / 2)
    for lado in (-1.0, 1.0):
        _linha(f, (segunda + x.v0, s + lado * FURO / 2), (segunda + x.v1, s + lado * FURO / 2), False)
    for a, b in itertools.pairwise((0.0, alca, fim - alca, fim)):
        f.cota((borda, a), (borda, b), (1.0, 0.0), COTA_2 * f.t, b - a)
    f.cota((borda, s), (borda, fim), (1.0, 0.0), COTA_3 * f.t, furo)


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
    """O nível em cm, contado da base da peça, com o triângulo na linha."""
    x, y = p
    t = f.t
    f.prim(N_COTA, "Polilinha", [(x, y), (x + 4.5 * t, y)])
    _cheio(f, N_COTA, [(x + 3.0 * t, y), (x + 4.2 * t, y), (x + 3.6 * t, y - 0.9 * t)])
    f.texto(N_COTA, _cm(cota), (x + 4.4 * t, y + 0.9 * t), alinhar="direita")


def _corte_do_pilar(f, trecho, x: float, y: float, k: float, letra: str, consolos=()) -> float:
    """O corte, como na planta, com o nome em cima, os consolos logo abaixo dele e as vistas indicadas; devolve onde começa o
    corte de baixo."""
    t = f.t
    f.texto(N_SUBTITULO, f"Corte {letra}-{letra}", (x, y), altura_mm=SUBTITULO_MM, alinhar="esquerda")
    contornos = [consolo_na_peca.em_planta(c) for c in consolos]
    us, vs = zip(*trecho.poligono, *(p for c in contornos for p in c))
    # as larguras do consolo que não é da largura do pilar saem na face oposta à das cotas do conjunto
    em_cima, na_esquerda = (_larguras(consolos, trecho, eixo) for eixo in ("u", "v"))
    folga = 0.0 if all(map(_alinhado, consolos)) else ((COTA_2 if any(c.pino for c in consolos) else COTA_1) + 1.5) * t      # a cota do consolo de lado, em volta do corte
    base = y - folga - (4.0 + (COTA_1 + 1.5 if em_cima else 0.0)) * t - (max(vs) - trecho.v0) * k
    x += (3.0 + (COTA_1 + 1.5 if na_esquerda else 0.0)) * t + (trecho.u0 - min(us)) * k

    def g(u, v):
        return x + (u - trecho.u0) * k, base + (v - trecho.v0) * k
    f.prim(N_SECAO, "Polilinha", [g(u, v) for u, v in trecho.poligono], fechada=True)
    for c, contorno in zip(consolos, contornos):
        f.prim(N_SECAO, "Polilinha", [g(*p) for p in contorno], fechada=True)
        angulo = math.remainder(c.direcao, math.pi)
        em_pe = c.b < c.comprimento and abs(abs(angulo) - math.pi / 2) < 0.1
        if c.pino and not _alinhado(c):                    # inclinado, o nome não cabe com o pino: fora, do lado sem cota
            (ux, uy), meia = (math.cos(c.direcao), math.sin(c.direcao)), len(c.nome) * sd.LARGURA_LETRA * sd.TEXTO_MM * f.mm / 2
            (px, py), fora = g(*c.planta[1]), 0.8 * t + meia * abs(uy) + 0.8 * sd.TEXTO_MM * f.mm * abs(ux)
            f.texto(N_COTA, c.nome, (px + uy * fora - ux * meia, py - ux * fora - uy * meia))
        else:
            f.texto(N_COTA, c.nome, g(*_lugar_do_nome(c, contorno, em_pe)), angulo=math.pi / 2 if em_pe else 0.0)
        if c.pino:
            f.prim(N_PINO, "Círculo", [g(*c.pino.centro)], raio=c.pino.diametro / 2 * k)
        if not _alinhado(c):                               # de lado: a largura na ponta e o comprimento ao longo dele
            (ux, uy), (_a, p, q, _d) = (math.cos(c.direcao), math.sin(c.direcao)), c.planta
            f.cota(g(*p), g(*q), (ux, uy), COTA_1 * t, c.b)
            raiz = (q[0] - ux * c.comprimento, q[1] - uy * c.comprimento)
            f.cota(g(*q), g(*raiz), (-uy, ux), (COTA_2 if c.pino else COTA_1) * t, c.comprimento)
            if c.pino:
                ate_a_ponta = (q[0] - c.pino.centro[0]) * ux + (q[1] - c.pino.centro[1]) * uy
                eixo = (q[0] - ux * ate_a_ponta, q[1] - uy * ate_a_ponta)
                f.cota(g(*q), g(*eixo), (-uy, ux), COTA_1 * t, ate_a_ponta)
                f.cota(g(*eixo), g(*raiz), (-uy, ux), COTA_1 * t, c.comprimento - ate_a_ponta)
    baixo, direita = min(vs), max(us)
    dela = [c for c in consolos if _alinhado(c)]
    da_secao_u, da_secao_v = _quinas_da_secao(trecho)
    # a raiz que entra na face curva não é cotada: a cadeia para na face e na ponta
    cadeia_u, cadeia_v = (
        _unicos([*secao, *(v for c in dela if _na_direcao(c, eixo) for v in c.na_vista(eixo)
                           if not secao[0] < v < secao[-1])]) for eixo, secao in (("u", da_secao_u), ("v", da_secao_v)))
    embaixo_de, ao_lado_de = g(0.0, baixo)[1] - folga, g(direita, 0.0)[0] + folga
    pinos_u, pinos_v = (_cadeia_dos_pinos(dela, cadeia, k) for k, cadeia in enumerate((cadeia_u, cadeia_v)))
    for cadeia, p, lado in ((pinos_u, lambda u: (g(u, 0.0)[0], embaixo_de), (0.0, -1.0)),
                            (pinos_v, lambda v: (ao_lado_de, g(0.0, v)[1]), (1.0, 0.0))):
        for a, b in cadeia:                                # a dos pinos fica junto da peça
            f.cota(p(a), p(b), lado, COTA_1 * t, b - a)
    embaixo_de -= (COTA_2 - COTA_1) * t if pinos_u else 0.0
    ao_lado_de += (COTA_2 - COTA_1) * t if pinos_v else 0.0
    for cadeia, p, lado in ((cadeia_u, lambda u: (g(u, 0.0)[0], embaixo_de), (0.0, -1.0)),
                            (cadeia_v, lambda v: (ao_lado_de, g(0.0, v)[1]), (1.0, 0.0))):
        partes = list(itertools.pairwise(cadeia))
        for a, b in partes:
            f.cota(p(a), p(b), lado, COTA_1 * t, b - a)
        if len(partes) > 1:
            f.cota(p(cadeia[0]), p(cadeia[-1]), lado, COTA_2 * t, cadeia[-1] - cadeia[0])
    for a, b in itertools.pairwise(em_cima):
        f.cota(g(a, max(vs)), g(b, max(vs)), (0.0, 1.0), COTA_1 * t, b - a)
    for a, b in itertools.pairwise(na_esquerda):
        f.cota(g(min(us), a), g(min(us), b), (-1.0, 0.0), COTA_1 * t, b - a)
    embaixo, ao_lado = ((COTA_2 if len(c) > 2 else COTA_1) + 3.0 for c in (cadeia_u, cadeia_v))
    f.texto(N_COTA, "Vista 1", (x + trecho.b * k / 2, embaixo_de - embaixo * t), altura_mm=SUBTITULO_MM)
    f.texto(N_COTA, "Vista 2", (ao_lado_de + ao_lado * t, base + trecho.h * k / 2), altura_mm=SUBTITULO_MM,
            angulo=math.pi / 2)
    return embaixo_de - (embaixo + 5.0) * t


def _lugar_do_nome(c, contorno, em_pe: bool) -> tuple[float, float]:
    """O meio do consolo fora do pilar; com pino, o meio do lado maior dele: embaixo ou em cima (à esquerda ou à
    direita, com o texto em pé)."""
    fora = Polygon(contorno)
    if c.pino:
        u, v = c.pino.centro
        u0, v0, u1, v1 = fora.bounds
        r = c.pino.diametro / 2
        lados = (box(u0, v0, u - r, v1), box(u + r, v0, u1, v1)) if em_pe else (box(u0, v0, u1, v - r), box(u0, v + r, u1, v1))
        fora = max((fora.intersection(x) for x in lados), key=lambda x: round(x.area, 6))
    return fora.centroid.x, fora.centroid.y


def _cadeia_dos_pinos(consolos, cadeia, k: int) -> list[tuple[float, float]]:
    """Os trechos cotados de cada lado dos pinos num eixo (`k`: 0 = u, 1 = v), até os limites da cadeia do corte. Os que já
    estão nela não se repetem."""
    pinos = [c.pino.centro[k] for c in consolos if c.pino]
    return [(a, b) for a, b in itertools.pairwise(_unicos([*cadeia, *pinos]))
            if not any(abs(a - p) < pc.TOL and abs(b - q) < pc.TOL for p, q in itertools.pairwise(cadeia))]


def _quinas_da_secao(trecho) -> tuple[list[float], list[float]]:
    """Onde as cotas da seção param em cada eixo: as abas do pilar em L, T ou U e, nas outras formas, só as faces."""
    pontos = trecho.poligono
    if all(min(abs(p[0] - q[0]), abs(p[1] - q[1])) < pc.TOL for p, q in zip(pontos, (*pontos[1:], pontos[0]))):
        return _unicos(u for u, _v in pontos), _unicos(v for _u, v in pontos)
    return [trecho.u0, trecho.u1], [trecho.v0, trecho.v1]


def _na_direcao(c, eixo: str) -> bool:
    """Se o consolo sai ao longo do eixo da seção."""
    return abs(math.sin(c.direcao) if eixo == "u" else math.cos(c.direcao)) < 1e-3


def _alinhado(c) -> bool:
    return _na_direcao(c, "u") or _na_direcao(c, "v")


def _larguras(consolos, trecho, eixo: str) -> list[float]:
    """Os limites da largura dos consolos e do pilar ao longo do eixo; nenhum quando são os mesmos."""
    pilar = _faces(trecho, eixo)
    outra = "v" if eixo == "u" else "u"
    valores = _unicos([*pilar, *(v for c in consolos if _na_direcao(c, outra) for v in c.na_vista(eixo))])
    return valores if len(valores) > 2 else []


# --- vistas -----------------------------------------------------------------------------------------
def _faces(trecho, eixo: str) -> tuple[float, float]:
    return (trecho.v0, trecho.v1) if eixo == "v" else (trecho.u0, trecho.u1)


def _vista(f, peca, eixo: str, y: float, em_pe: bool = False, consolos=(), ocupados=()) -> None:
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
    contorno = [g(p) for p in _sem_alinhados(baixo) + _sem_alinhados(cima)[::-1]]
    if consolos:
        _consolos_na_vista(f, consolos, [(x - y, s) for x, s in contorno], eixo, y, ocupados, peca.trechos)
    else:
        f.prim(N_SECAO, "Polilinha", contorno, fechada=True)
    _arestas(f, peca, eixo, y, g, em_pe)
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


def _consolos_na_vista(f, consolos, contorno, eixo: str, x0: float, ocupados, trechos) -> None:
    """O contorno do pilar com os consolos, numa linha só, as arestas deles e o nome dos que aparecem. `ocupados`: os trechos da
    altura com alça, furo de levantamento ou cálice, de que o nome desvia, como das linhas e dos outros nomes."""
    contornos, cheias, tracejadas = consolo_na_peca.vista(consolos, contorno, eixo)
    for pontos in contornos:
        f.prim(N_SECAO, "Polilinha", [(x0 + x, s) for x, s in pontos], fechada=True)
    for linhas, visivel in ((cheias, True), (tracejadas, False)):
        for linha in linhas:
            for p, q in itertools.pairwise(linha):
                _linha(f, (x0 + p[0], p[1]), (x0 + q[0], q[1]), visivel)
    esquerda, direita = min(x for x, _s in contorno), max(x for x, _s in contorno)
    t, letra = f.t, sd.TEXTO_MM * f.mm
    pinos = [box(h - c.pino.diametro / 2, c.topo, h + c.pino.diametro / 2, c.topo + c.pino.altura) for c in consolos if c.pino
             for h in (consolo_na_peca.na_largura(c.pino.centro, eixo),)]
    for c, pino in zip([c for c in consolos if c.pino], pinos):
        a, _s, b, alto = pino.bounds
        partes = consolo_na_peca.pino_na_vista(c, trechos, eixo)
        for s0, s1, a_vista in partes:                     # o pé fica na linha do consolo
            for x in (a, b):
                _linha(f, (x0 + x, s0), (x0 + x, s1), a_vista, N_PINO)
        _linha(f, (x0 + a, alto), (x0 + b, alto), partes[-1][2], N_PINO)
    cheio = unary_union([LineString(q) for q in (*cheias, *tracejadas)] + pinos + [box(esquerda, a, direita, b) for a, b in ocupados])
    for c in consolos:
        a, b = c.na_vista(eixo)
        fora = [(p, q) for p, q in ((a, min(b, esquerda)), (max(a, direita), b)) if q - p > pc.TOL]
        embaixo, meia = c.base - 1.1 * t, len(c.nome) * sd.LARGURA_LETRA * letra / 2
        if len(fora) == 1:                                 # de lado: o nome sem encostar no pilar e a altura da ponta
            lado = -1.0 if fora[0][0] < esquerda else 1.0
            face, ponta = (esquerda, a) if lado < 0.0 else (direita, b)
            x = lado * max(lado * (face + ponta) / 2, lado * face + 0.8 * t + meia)
            lugares = [(x, embaixo), (x, c.topo + 1.1 * t)]
            if c.h_misula > pc.TOL:
                # o número no lugar certo: a cota o mandaria para cima da cadeia quando ele mal cabe no trecho
                f.cota((x0 + ponta, c.topo - c.h_ponta), (x0 + ponta, c.topo), (lado, 0.0), COTA_DA_PONTA * t, c.h_ponta, texto=" ")
                f.texto(N_COTA, _cm(c.h_ponta), (x0 + ponta + lado * (COTA_DA_PONTA + 0.8) * t, c.topo - c.h_ponta / 2),
                        angulo=math.pi / 2)
        elif consolo_na_peca.na_frente(c, eixo):
            alturas = (embaixo, c.topo - c.h_ponta / 2, c.base + c.h_misula / 2, c.topo + 1.1 * t, embaixo - 1.6 * t,
                       c.topo + 2.7 * t, embaixo - 3.2 * t)
            x, folga = (a + b) / 2, meia + 0.4 * t
            if direita - esquerda > 2 * folga:             # sem encostar nas faces do pilar
                x = min(max(x, esquerda + folga), direita - folga)
            lugares = [(x, s) for s in alturas]
        else:
            continue
        # sem lugar junto dele: por cima do pino e, depois, mais para baixo
        x = lugares[0][0]
        lugares += [(x, c.topo + (c.pino.altura if c.pino else 0.0) + 1.1 * t)] + [(x, embaixo - 1.6 * n * t) for n in range(1, 8)]
        caixas = [box(x - meia, s - 0.8 * letra, x + meia, s + 0.8 * letra) for x, s in lugares]
        n = next((n for n, q in enumerate(caixas) if not q.intersects(cheio)), 0)
        cheio = cheio.union(caixas[n])
        f.texto(N_COTA, c.nome, (x0 + lugares[n][0], lugares[n][1]))


def _arestas(f, peca, eixo: str, y: float, g, em_pe: bool = False, degrau_visivel: bool = True) -> None:
    """As arestas dentro do contorno da vista: as das mesas e da alma, ao longo da peça, e as dos degraus entre trechos
    (cheias também em planta, como no TQS)."""
    def olhado(x):                                         # o pilar é visto de baixo da planta e da direita, como nos cortes
        if not em_pe:
            return x.poligono
        return [(u, -v) if eixo == "u" else (-u, v) for u, v in x.poligono]
    linhas: list[list] = []                                # [s0, s1, nível, visível]
    for x in peca.trechos:
        for c, visivel in arestas_peca.niveis(olhado(x), eixo).items():
            anterior = next((r for r in linhas if abs(r[1] - x.s0) < pc.TOL and abs(r[2] - c) < pc.TOL
                             and r[3] == visivel), None)
            if anterior is not None:
                anterior[1] = x.s1
            else:
                linhas.append([x.s0, x.s1, c, visivel])
    for s0, s1, c, visivel in linhas:
        _linha(f, g((s0, y + c)), g((s1, y + c)), visivel)
    for a, b in itertools.pairwise(peca.trechos):
        for de, ate, _visivel in arestas_peca.degraus(olhado(a), olhado(b), eixo):
            _linha(f, g((b.s0, y + de)), g((b.s0, y + ate)), degrau_visivel)


def _linha(f, p, q, visivel: bool, nivel: int = N_SECAO) -> None:
    """Reta cheia no nível da peça ou, encoberta, tracejada no auxiliar."""
    if visivel:
        f.prim(nivel, "Polilinha", [p, q])
        return
    comprimento = math.dist(p, q)
    # traço nas duas pontas e pelo menos um vão, para a linha curta não parecer cheia
    n = max(2, round((comprimento / f.mm + VAO_TRACO) / (TRACO + VAO_TRACO)))
    passo = comprimento / (n * TRACO + (n - 1) * VAO_TRACO)
    for k in range(n):
        a, b = (k * (TRACO + VAO_TRACO) * passo / comprimento, ((k + 1) * TRACO + k * VAO_TRACO) * passo / comprimento)
        f.prim(N_AUXILIAR, "Polilinha", [(p[0] + (q[0] - p[0]) * x, p[1] + (q[1] - p[1]) * x) for x in (a, b)])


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


@dataclass(frozen=True)
class _FuroEmPe:
    """O furo da viga para o pino do consolo, do fundo ao topo da peça naquele ponto (D-2976)."""
    s: float
    u: float
    raio: float
    v0: float
    v1: float
    no_inicio: bool


def _furos_em_pe(peca, diametro: float) -> list[_FuroEmPe]:
    saida = []
    for s, u, pino in peca.furos_pino:
        faces = arestas_peca._cortes(_trecho_em(peca, s).poligono, u + 1e-6)
        saida.append(_FuroEmPe(s, u, pc.diametro_do_furo(pino, diametro) / 2, faces[0], faces[-1], s < peca.comprimento / 2))
    return saida


def _mm(v: float) -> str:
    return pc._numero(v * 1000, 1).removesuffix(",0")


def _chamadas_dos_furos(f, furos, y: float, fim: float, cortes) -> float:
    """O furo na planta e a chamada de cada um embaixo dela, longe das marcas dos cortes; a que não cabe se soma à primeira.
    Devolve o fundo."""
    t = f.t
    for x in furos:
        f.prim(N_AUXILIAR, "Círculo", [(x.s, y + x.u)], raio=x.raio)
    bainha = "Bainha metálica corrugada"
    largura = (len(bainha) + 1) * sd.LARGURA_LETRA * sd.TEXTO_MM * f.mm
    ocupados = [(s - 3.5 * t, s + (2.5 if len(cortes) > 1 else 0.5) * t) for s in cortes]       # a seta e, à direita, a letra
    vaos = []
    for x in furos:
        lado = 1.0 if x.no_inicio else -1.0
        quina = x.s + lado * 2.5 * t
        a, b = sorted((quina, quina + lado * largura))
        livre = a > -pc.TOL and b < fim + pc.TOL and not any(a < d and c < b for c, d in ocupados)
        vaos.append((x, quina, a, b, livre))
        if livre:
            ocupados.append((a - t, b + t))
    desenhadas = [v for v in vaos if v[-1]] or vaos[:1]
    desce = 0.0 if desenhadas[0][-1] else 4.5             # a peça curta: a chamada passa por baixo das marcas dos cortes
    linha = y - (COTA_1 + 2.8 + desce) * t
    for n, (x, quina, a, b, _livre) in enumerate(desenhadas):
        quantos = 1 + (len(furos) - len(desenhadas) if n == 0 else 0)
        f.prim(N_COTA, "Polilinha", [(x.s, y + x.u), (quina, linha), (b if quina == a else a, linha)])
        f.texto(N_COTA, f"{quantos}x FURO ø{_mm(2 * x.raio)}", (a, linha + 0.9 * t), alinhar="esquerda")
        f.texto(N_COTA, bainha, (a, linha - 0.9 * t), alinhar="esquerda")
    return linha - 1.6 * t


def _pontas_com_furo(f, peca, furos, k: float, titulo: float) -> float:
    """«FUROS INICIAIS» e «FUROS FINAIS»: a ponta em planta, na escala das seções, com o furo cotado. Devolve o fundo."""
    t, fim = f.t, peca.comprimento
    fundo, x0 = titulo, 0.0
    for nome, inicio in (("FUROS INICIAIS", True), ("FUROS FINAIS", False)):
        dela = [x for x in furos if x.no_inicio == inicio]
        if not dela:
            continue
        dente = peca.dentes[0 if inicio else 1]
        ate = max(*(x.s if inicio else fim - x.s for x in dela), dente[0] if dente else 0.0) + PONTA_ALEM_DO_FURO
        a, b = (0.0, min(ate, fim)) if inicio else (max(fim - ate, 0.0), fim)
        trechos = tuple(replace(x, s0=max(x.s0, a), s1=min(x.s1, b)) for x in peca.trechos if x.s0 < b - pc.TOL and x.s1 > a + pc.TOL)
        u0, u1 = min(x.u0 for x in trechos), max(x.u1 for x in trechos)
        if not inicio:
            x0 = max(x0, fim - (b - a) * k)
        y = titulo - (2.4 + COTA_1 + 3.5) * t - (u1 - u0) * k

        def g(p, x0=x0, a=a, y=y, u0=u0):
            return x0 + (p[0] - a) * k, y + (p[1] - u0) * k
        _titulo_da_vista(f, nome, titulo, x0)
        f.texto(N_SUBTITULO, f"({_mm(2 * dela[0].raio)} mm)", (x0, titulo - 2.4 * t), alinhar="esquerda")
        _ponta_cortada(f, trechos, g, inicio)
        _arestas(f, replace(peca, trechos=trechos), "u", 0.0, g, False, degrau_visivel=not dente)       # o dente fica embaixo
        ponta, lado = (a, -1.0) if inicio else (b, 1.0)
        da_ponta = trechos[0 if inicio else -1]
        for x in dela:
            f.prim(N_AUXILIAR, "Círculo", [g((x.s, x.u))], raio=x.raio * k)
            p, q = sorted((ponta, x.s))
            f.cota(g((p, u1)), g((q, u1)), (0.0, 1.0), COTA_1 * t, q - p)
            for c, d in itertools.pairwise((da_ponta.u0, x.u, da_ponta.u1)):
                f.cota(g((ponta, c)), g((ponta, d)), (lado, 0.0), COTA_1 * t, d - c)
        fundo = min(fundo, y)
        x0 += (b - a) * k + (2 * COTA_1 + 6.0) * t
    return fundo - 1.0 * t


def _ponta_cortada(f, trechos, g, inicio: bool) -> None:
    """O contorno da ponta em planta, com a linha de ruptura no lado cortado."""
    baixo = _sem_alinhados([(s, x.u0) for x in trechos for s in (x.s0, x.s1)])
    cima = _sem_alinhados([(s, x.u1) for x in trechos for s in (x.s0, x.s1)])
    corte = trechos[-1 if inicio else 0]
    s, meio, z = corte.s1 if inicio else corte.s0, (corte.u0 + corte.u1) / 2, min(0.02, (corte.u1 - corte.u0) / 8)
    quebra = [(s, meio - z), (s + z, meio - z / 2), (s - z, meio + z / 2), (s, meio + z)]
    f.prim(N_SECAO, "Polilinha", [g(p) for p in (baixo + quebra + cima[::-1] if inicio else baixo + cima[::-1] + quebra[::-1])], fechada=True)


def _cortes_do_comprimento(peca, consolos=()) -> list[float]:
    """Onde a cadeia de cotas do comprimento para: pontas, mudanças de seção, topo do cálice e os consolos (topo e fundo)."""
    cortes = {0.0, peca.comprimento, *(x.s0 for x in peca.trechos)}
    if peca.embutimento > pc.TOL:
        cortes.add(peca.embutimento)
    for c in consolos:
        cortes |= {s for s in (c.topo, c.base) if 0.0 < s < peca.comprimento}
    cadeia = [0.0]
    for s in sorted(cortes)[1:]:
        if s - cadeia[-1] > pc.TOL:
            cadeia.append(s)
    return cadeia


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
def _quadro(f, grupo, pavimentos: dict, notas=None, x0: float | None = None) -> None:
    """Quantidade, volume e peso, por pavimento na viga, com a lista das peças de cada um ao lado; embaixo, as notas."""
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
    esquerda, y0, *_ = f.caixa()
    x0 = esquerda if x0 is None else x0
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
    fundo = ys[-1]
    if e_viga:
        fundo = min(fundo, _lista_por_pavimento(f, grupo, pavimentos, xs[-1] + 5.0 * mm, y0))
    for n, texto in enumerate(_notas(grupo) if notas is None else notas):
        f.texto(N_DADOS, texto, (x0, fundo - (1.6 + LINHA * n) * f.t), alinhar="esquerda")


def _lista_por_pavimento(f, grupo, pavimentos: dict, x: float, topo: float) -> float:
    """Uma lista por pavimento com o nome das peças e o quadrinho para marcar na montagem; devolve o fundo delas."""
    mm, letra = f.mm, sd.TEXTO_MM * sd.LARGURA_LETRA
    por: dict[str, list[str]] = {}
    for p in grupo.pecas:
        por.setdefault(p.pavimento_id, []).append(p.nome)
    fundo = topo
    for i, nomes in por.items():
        titulo = pavimentos.get(i, i)
        for k in range(0, len(nomes), LISTA_LINHAS):
            coluna = nomes[k:k + LISTA_LINHAS]
            marcar = 5.0 * mm
            largura = max((5.0 + letra * len(titulo)) * mm, (4.0 + letra * max(map(len, coluna))) * mm + marcar)
            ys = [topo - LINHA_MM * n * mm for n in range(len(coluna) + 2)]
            for y in ys:
                f.prim(N_DADOS, "Linha", [(x, y), (x + largura, y)])
            for xx, y1 in ((x, topo), (x + largura, topo), (x + largura - marcar, ys[1])):
                f.prim(N_DADOS, "Linha", [(xx, y1), (xx, ys[-1])])
            for texto, y in zip((titulo, *coluna), ys):
                f.texto(N_DADOS, texto, (x + 2.0 * mm, y - LINHA_MM * mm / 2), alinhar="esquerda")
            x += largura + 4.0 * mm
            fundo = min(fundo, ys[-1])
    return fundo


def _unicos_na_ordem(valores) -> list:
    return list(dict.fromkeys(valores))


def _notas(grupo) -> list[str]:
    """O que o desenho não mostra: os furos e as dobras em planta."""
    peca = grupo.peca
    notas: list[str] = []
    for k, (s, largura, alto, topo, circular) in enumerate(peca.furos, 1):
        medida = f"ø{_cm(largura)}" if circular else f"{_cm(largura)} × {_cm(alto)}"
        notas += sd.quebrar(f"Furo F{k}: {medida} cm, centro a {_cm(s)} cm da ponta esquerda, topo a {_cm(topo)} cm do "
                            "topo da viga")
    pinos = _unicos_na_ordem((p[0], p[2]) for p in peca.pinos if p)
    if pinos:
        notas += sd.quebrar("Pino dos consolos, " + "; ".join(
            f"ø{pc._numero(d * 1000, 1).removesuffix(',0')} mm, {_cm(alto)} cm acima do topo" for d, alto in pinos))
    if peca.bainhas:
        notas += sd.quebrar("Bainhas corrugadas de face a face, para a armadura da capa ou da cinta; diâmetro interno. Grautear depois de colocar as barras, com fck "
                            "de pelo menos 30 MPa")
    if peca.esperas:
        notas += sd.quebrar(f"Barras retas saindo {_cm(peca.esperas[0].para_fora)} cm do topo: dobrar na obra, depois de montar as lajes, e concretar na capa do piso")
    if peca.dobras:
        notas += sd.quebrar("Vistas desenvolvidas pelo eixo. Dobra em planta: " + "; ".join(
            f"{_cm(s)} cm da ponta esquerda, {pc._numero(abs(g), 1)}° à {'esquerda' if g > 0 else 'direita'}"
            for s, g in peca.dobras[:3]) + ("; e outras" if len(peca.dobras) > 3 else ""))
    return notas + nota_das_giradas(grupo)


def nota_das_giradas(grupo) -> list[str]:
    """PRE.15d: as vigas do grupo que vão à obra com a ponta esquerda do desenho na ponta final delas."""
    if not grupo.giradas:
        return []
    return sd.quebrar("Montadas giradas 180°, com a ponta esquerda do desenho na ponta final da viga: " + pc._nomes([p.nome for p in grupo.giradas]))
