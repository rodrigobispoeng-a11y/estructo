"""Desenho de fôrma da peça pré-moldada (PRE.4, D-2786): um por grupo de peças iguais. Sem Qt.

Vista superior, vista lateral (o pilar deitado, com a base à esquerda) e um corte de cada seção, cotados em cm, com a
repetição, as folgas, o volume, o peso, o concreto de cada fase, o cobrimento e as tolerâncias de fabricação
(NBR 9062:2017, 5.2.2 e 5.6). Documento «forma_pre_moldado», pasta «Pré-moldados» do edifício. Coordenadas em m, com a
origem na ponta inicial, no fundo da vista lateral.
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
from estructo.modelo import pre_moldado as pm
from estructo.normas.pre_moldados_9062 import TOLERANCIA_SECAO, tolerancia_comprimento
from estructo.unidades import KN_POR_TF

TIPO, APLICACAO, PASTA = "forma_pre_moldado", "peca_pre_moldada", "pre_moldados"
N_AUXILIAR, N_MARCA_CORTE, N_DADOS = 240, 241, 242
NIVEIS = ((N_SECAO, "Peça"), (N_AUXILIAR, "Furos, embutimento e arestas encobertas"), (N_COTA, "Cotas"), (N_MARCA_CORTE, "Marcas dos cortes"),
          (N_DADOS, "Dados da peça"), (N_TITULO, "Título"))
SUBTITULO_MM = 2.8
COTA_1, COTA_2 = 4.0, 7.0            # afastamento das duas linhas de cota (em t = 2 mm de papel)
TEXTO_DA_COTA = 1.4                  # altura que o texto ocupa acima da linha de cota (t)
MEDIDA_CURTA = 1.6                   # trecho em que o texto da cota encosta no vizinho (t)
ENTRE_VISTAS = 6.5                   # vão entre a vista lateral e a superior, com o rótulo e as marcas do corte (t)
TRACO, VAO_TRACO = 1.5, 1.0          # tracejado (mm de papel)
LINHA = 1.8                          # entrelinha dos dados (t)
CORTE_EM = 0.30                      # posição do corte no trecho, fora do meio, onde fica o número da cota
TITULO = {pc.VIGA: "VIGA PRÉ-MOLDADA", pc.PILAR: "PILAR PRÉ-MOLDADO"}


def documentos(edificio, criterios=(), lista=None) -> list[dd.DocumentoDesenho]:
    """Um documento por grupo de peças iguais, do edifício (sem pavimento), na ordem da folha: pilares e vigas."""
    lista = pc.pecas(edificio, criterios) if lista is None else lista
    if not lista:
        return []
    escala = round(pc._criterio("pre_moldados_escala_forma", edificio, criterios))
    concreto = {e: _concreto(edificio, e, criterios) for e in {p.elemento for p in lista}}
    return [_documento(g, concreto[g.peca.elemento], escala, k) for k, g in enumerate(pc.grupos(lista))]


def _concreto(edificio, elemento: str, criterios) -> list[str]:
    peca = getattr(edificio.pre_moldado, elemento)
    menos, mais = (sd.texto_cm(abs(v) / 1000).replace(".", ",") for v in TOLERANCIA_SECAO)
    return [f"Concreto: C{peca.fck:g}",
            *(f"fck no {nome}: {pm._mpa(pm.fck_da_fase(edificio, elemento, fase, criterios))} MPa"
              for fase, nome in pm.NOME_FASE.items()),
            f"Cobrimento: {pm._mpa(pm.cobrimento_da_peca(edificio, elemento))} mm",
            f"Tolerância da seção: -{menos} / +{mais} cm"]


def _cm(v: float) -> str:
    return sd.texto_cm(v).replace(".", ",")


def _documento(grupo, concreto: list[str], escala: int, ordem: int) -> dd.DocumentoDesenho:
    f = sd._Folha(escala)
    peca, t = grupo.peca, f.t
    largura = max(x.u1 for x in peca.trechos)
    altura = max(x.v1 for x in peca.trechos)
    base_superior = altura + ENTRE_VISTAS * t
    _vista(f, peca, "v", 0.0)
    _vista(f, peca, "u", base_superior)
    _embutimento(f, peca, ((0.0, altura), (base_superior, base_superior + largura)))
    furos = _furos(f, peca, altura)
    _cotas_do_comprimento(f, peca)
    secoes = _secoes_diferentes(peca)
    _marcas_dos_cortes(f, secoes)
    f.texto(N_COTA, "VISTA LATERAL", (0.0, altura + 3.2 * t), altura_mm=SUBTITULO_MM, alinhar="esquerda")
    f.texto(N_COTA, "VISTA SUPERIOR", (0.0, base_superior + largura + 1.6 * t), altura_mm=SUBTITULO_MM,
            alinhar="esquerda")
    _cortes(f, peca, secoes)
    _dados(f, grupo, furos, concreto)
    x0, _y0, _x1, y1 = f.caixa()
    f.texto(N_COTA, f"(ESCALA 1:{escala})", (x0, y1 + 1.8 * t), alinhar="esquerda")
    f.texto(N_TITULO, f"{TITULO[peca.elemento]} {peca.nome} ({grupo.quantidade}×)", (x0, y1 + 3.9 * t),
            altura_mm=TITULO_DETALHE_MM, alinhar="esquerda")
    doc = dd.DocumentoDesenho(tipo=TIPO, nome=peca.nome, escala=escala,
                              niveis=[dd.NivelDesenho(n, nome) for n, nome in NIVEIS], objetos=list(f.objetos))
    doc.pasta = PASTA
    doc.aplicacao = {"tipo": APLICACAO, "peca": peca.nome, "elemento_id": peca.elemento_id, "pecas": grupo.nomes,
                     "quantidade": grupo.quantidade, "ordem_na_folha": ordem, "comprimento": round(peca.comprimento, 6),
                     "volume": round(peca.volume, 6), "peso": round(peca.peso, 6),
                     "objetos": [o.id for o in doc.objetos]}
    return doc


def _faces(trecho, eixo: str) -> tuple[float, float]:
    return (trecho.v0, trecho.v1) if eixo == "v" else (trecho.u0, trecho.u1)


def _vista(f, peca, eixo: str, y: float) -> None:
    """O contorno da peça vista de lado (`v`) ou de cima (`u`), com o degrau onde a seção muda, e a altura cotada."""
    baixo, cima = [], []
    for x in peca.trechos:
        a, b = _faces(x, eixo)
        for lista, valor in ((baixo, y + a), (cima, y + b)):
            for ponto in ((x.s0, valor), (x.s1, valor)):
                if not lista or lista[-1] != ponto:
                    lista.append(ponto)
    f.prim(N_SECAO, "Polilinha", _sem_alinhados(baixo) + _sem_alinhados(cima)[::-1], fechada=True)
    _arestas(f, peca, eixo, y)
    t, inteira = f.t, max(_faces(x, eixo)[1] for x in peca.trechos)
    for trecho, x, lado, dente in ((peca.trechos[0], 0.0, -1.0, peca.dentes[0]),
                                   (peca.trechos[-1], peca.comprimento, 1.0, peca.dentes[1])):
        a, b = _faces(trecho, eixo)
        rebaixada = eixo == "v" and dente and a > pc.TOL
        if lado > 0.0 and not rebaixada and (a, b) == _faces(peca.trechos[0], eixo):
            continue                                       # as duas pontas iguais: uma cota só
        f.cota((x, y + a), (x, y + b), (lado, 0.0), COTA_1 * t, b - a)
        if rebaixada:                                      # o rebaixo e a altura inteira, com o dente
            f.cota((x, y), (x, y + a), (lado, 0.0), COTA_1 * t, a)
            f.cota((x, y), (x, y + inteira), (lado, 0.0), COTA_2 * t, inteira)


def _arestas(f, peca, eixo: str, y: float) -> None:
    """As arestas dentro do contorno da vista: as das mesas e da alma, ao longo da peça, e as dos degraus entre trechos."""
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
        _linha(f, (s0, y + c), (s1, y + c), visivel)
    for a, b in itertools.pairwise(peca.trechos):
        for de, ate, visivel in arestas_peca.degraus(a.poligono, b.poligono, eixo):
            _linha(f, (b.s0, y + de), (b.s0, y + ate), visivel)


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


def _embutimento(f, peca, faixas) -> None:
    """A linha tracejada do fundo do pavimento até onde a peça entra no cálice."""
    if peca.embutimento <= pc.TOL:
        return
    for y0, y1 in faixas:
        _linha(f, (peca.embutimento, y0), (peca.embutimento, y1), False)


def _furos(f, peca, altura: float) -> list[str]:
    """Os furos na vista lateral, numerados e localizados pela cota do centro; devolve as linhas dos dados."""
    linhas = []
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
        medida = f"ø{_cm(largura)}" if circular else f"{_cm(largura)} × {_cm(alto)}"
        linhas.append(f"Furo F{k}: {medida} cm, centro a {_cm(s)} cm da ponta esquerda, topo a {_cm(topo)} cm do topo "
                      "da viga")
    return linhas


def _cotas_do_comprimento(f, peca) -> None:
    """Embaixo da vista lateral: a cadeia dos trechos (e do embutimento) e, mais afastado, o comprimento da peça."""
    fim = peca.comprimento
    cortes = {0.0, fim, *(x.s0 for x in peca.trechos)}
    if peca.embutimento > pc.TOL:
        cortes.add(peca.embutimento)
    cadeia = [0.0]
    for s in sorted(cortes)[1:]:
        if s - cadeia[-1] > pc.TOL:
            cadeia.append(s)
    if len(cadeia) > 2:
        for a, b in itertools.pairwise(cadeia):
            f.cota((a, 0.0), (b, 0.0), (0.0, -1.0), COTA_1 * f.t, b - a)
    f.cota((0.0, 0.0), (fim, 0.0), (0.0, -1.0), (COTA_2 if len(cadeia) > 2 else COTA_1) * f.t, fim)


def _secoes_diferentes(peca) -> list:
    """O primeiro trecho de cada seção, com a letra do corte: [(letra, trecho)]."""
    vistos, saida = set(), []
    for x in peca.trechos:
        forma = tuple((round(u - x.u0, 4), round(v - x.v0, 4)) for u, v in x.poligono)
        if forma not in vistos:
            vistos.add(forma)
            saida.append((chr(ord("A") + len(saida) % 26), x))
    return saida


def _marcas_dos_cortes(f, secoes) -> None:
    t = f.t
    for letra, x in secoes:
        s = x.s0 + CORTE_EM * (x.s1 - x.s0)
        for y, sinal in ((x.v1, 1.0), (x.v0, -1.0)):
            f.prim(N_MARCA_CORTE, "Polilinha", [(s, y + sinal * 0.4 * t), (s, y + sinal * 2.0 * t)])
            f.texto(N_MARCA_CORTE, letra, (s + 1.2 * t, y + sinal * 1.2 * t), altura_mm=sd.LETRA_CORTE_MM)


def _cortes(f, peca, secoes) -> None:
    """As seções à direita da vista lateral, na mesma altura. A da viga sai como se vê do início para o fim da peça; a do
    pilar, como na planta."""
    t = f.t
    x = peca.comprimento + (17.0 if peca.dentes[1] else 14.0) * t
    for letra, trecho in secoes:
        contorno = [((trecho.u1 - u) if peca.elemento == pc.VIGA else (u - trecho.u0), v) for u, v in trecho.poligono]
        f.prim(N_SECAO, "Polilinha", [(x + u, v) for u, v in contorno], fechada=True)
        acima, ao_lado = _cotas_da_secao(f, contorno, x, trecho) if trecho.secao else (0.0, 0.0)
        if not acima:
            f.cota((x, trecho.v0), (x + trecho.b, trecho.v0), (0.0, -1.0), COTA_1 * t, trecho.b)
        f.cota((x, trecho.v0), (x, trecho.v1), (-1.0, 0.0), COTA_1 * t, trecho.h)
        f.texto(N_COTA, f"CORTE {letra}-{letra}", (x, trecho.v1 + 1.6 * t + acima), altura_mm=SUBTITULO_MM,
                alinhar="esquerda")
        x += max(trecho.b, 11.0 * t) + 9.0 * t + ao_lado


def _cotas_da_secao(f, contorno, x: float, trecho) -> tuple[float, float]:
    """As cotas da seção de catálogo: na face mais larga (empate: a de baixo), as abas, a alma e o total; na outra, só a
    largura, se for diferente; à direita, as mesas, as mísulas e a alma. Devolve quanto elas ocupam em cima e do lado."""
    t = f.t
    if len(contorno) == 4:
        return 0.0, 0.0
    faces = [(y, sinal, min(us), max(us)) for y, sinal in ((trecho.v0, -1.0), (trecho.v1, 1.0))
             if (us := [u for u, v in contorno if abs(v - y) < pc.TOL])]
    larga = max(faces, key=lambda c: round(c[3] - c[2], 4))
    outra = faces[1] if larga is faces[0] else faces[0]
    todos = _unicos(u for u, _v in contorno)
    cadeia = [u for u in todos if min(abs(u - outra[2]), abs(u - outra[3])) > pc.TOL
              or min(abs(u - larga[2]), abs(u - larga[3])) < pc.TOL]
    cadeia = cadeia if len(cadeia) > 2 else todos
    acima = 1e-9
    for y, sinal, u0, u1 in faces:
        e_larga = y == larga[0]
        if not e_larga and abs((u1 - u0) - (larga[3] - larga[2])) < pc.TOL:
            continue
        if e_larga:
            for a, b in itertools.pairwise(cadeia):
                f.cota((x + a, y), (x + b, y), (0.0, sinal), COTA_1 * t, b - a)
        fora = (COTA_2 if e_larga else COTA_1) * t
        f.cota((x + u0, y), (x + u1, y), (0.0, sinal), fora, u1 - u0)
        if sinal > 0.0:
            acima = fora + TEXTO_DA_COTA * t
    lado = COTA_1 * t
    for a, b in itertools.pairwise(_unicos(v for _u, v in contorno)):
        if b - a > MEDIDA_CURTA * t:
            f.cota((x + trecho.b, a), (x + trecho.b, b), (1.0, 0.0), COTA_1 * t, b - a)
            continue
        lado = (COTA_2 + 2.4) * t                          # a mísula curta: na linha de fora, com o número ao lado
        f.cota((x + trecho.b, a), (x + trecho.b, b), (1.0, 0.0), COTA_2 * t, b - a, texto=" ")
        f.texto(N_COTA, _cm(b - a), (x + trecho.b + (COTA_2 + 1.5) * t, (a + b) / 2), alinhar="esquerda")
    return acima, lado


def _unicos(valores) -> list[float]:
    saida: list[float] = []
    for v in sorted(valores):
        if not saida or v - saida[-1] > pc.TOL:
            saida.append(v)
    return saida


def _dados(f, grupo, furos: list[str], concreto: list[str]) -> None:
    """Duas colunas embaixo das cotas: a peça e o concreto."""
    peca, t = grupo.peca, f.t
    folgas = sorted({_folga(x) for x in grupo.folgas})
    medidas = sd.quebrar(f"Peças ({grupo.quantidade}): {', '.join(grupo.nomes)}")
    medidas.append(f"Comprimento: {_cm(peca.comprimento)} cm (±{_cm(tolerancia_comprimento(peca.comprimento) / 1000)} cm)")
    if peca.elemento == pc.VIGA:
        medidas.append(f"Folga nas pontas: {'; '.join(folgas)}")
    medidas += _linhas_dos_dentes(peca.dentes)
    if peca.embutimento > pc.TOL:
        medidas.append(f"Embutimento no cálice: {_cm(peca.embutimento)} cm")
    medidas += [f"Volume: {pc._numero(peca.volume)} m³", f"Peso: {pc._numero(peca.peso / KN_POR_TF)} tf"]
    if peca.dobras:
        medidas += sd.quebrar("Vistas desenvolvidas pelo eixo. Dobra em planta: " + "; ".join(
            f"{_cm(s)} cm da ponta esquerda, {pc._numero(abs(g), 1)}° à {'esquerda' if g > 0 else 'direita'}"
            for s, g in peca.dobras[:3]) + ("; e outras" if len(peca.dobras) > 3 else ""))
    medidas += [linha for furo in furos for linha in sd.quebrar(furo)]
    y0 = f.caixa()[1] - 2.5 * t
    x = 0.0
    for coluna in (medidas, concreto):
        for k, linha in enumerate(coluna):
            f.texto(N_DADOS, linha, (x, y0 - k * LINHA * t), alinhar="esquerda")
        x += max(len(linha) for linha in coluna) * sd.LARGURA_LETRA * sd.TEXTO_MM * f.mm + 5.0 * t


def _linhas_dos_dentes(dentes) -> list[str]:
    textos = [f"{_cm(d[0])} × {_cm(d[1])} cm" if d else "" for d in dentes]
    if textos[0] == textos[1]:
        return [f"Dente nas duas pontas (comprimento × altura): {textos[0]}"] if textos[0] else []
    return [f"Dente na ponta {lado} (comprimento × altura): {x}" for lado, x in zip(("esquerda", "direita"), textos) if x]


def _folga(par) -> str:
    a, b = par
    return f"{_cm(a)} cm" if a == b else f"{_cm(a)} e {_cm(b)} cm"
