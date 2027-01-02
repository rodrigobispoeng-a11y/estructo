"""PRE.17: planta de montagem das vigas e dos pilares pré-moldados, uma por pavimento e etapa. Sem Qt.

Cada planta traz o que sobe nela, cheio, com o nome da peça na obra («FV1-a») e o peso. O que já está de pé sai só no contorno, e o que ainda não
subiu não aparece. O pilar sobe na planta em que nasce; nas outras o nome dele sai menor. Os eixos, ou os centros dos pilares, saem cotados. As
repetições do pavimento em que sobem as mesmas peças na mesma etapa saem numa planta só, com a letra de cada uma (D-4542).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from itertools import pairwise

from shapely.geometry import Polygon, box

from estructo import criterios as cr
from estructo.aplicacoes import laje_desenho as ld
from estructo.aplicacoes import peca_pre_moldada_desenho as pd
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes import trelicada_desenho as td
from estructo.desenho import documento as dd
from estructo.desenho.fonte_romans import largura_do_texto
from estructo.modelo import etapas_montagem as em
from estructo.modelo import montagem_pecas as mp
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.modelo.elementos import DesenhoPlanta
from estructo.unidades import KN_POR_TF

APLICACAO = "montagem_pecas"
N_PECA, N_NOME, N_JA, N_CHEIO = td.N_VIGOTA, td.N_TIPO_VIGOTA, pd.N_AUXILIAR, 247
NIVEIS = ((ld.N_PILAR, "Pilares"), (N_PECA, "Peças desta planta"), (N_CHEIO, "Hachura do concreto"), (N_NOME, "Nomes e pesos"), (N_JA, "Já montado, moldado no local e eixos"),
          (sd.N_COTA, "Cotas"), (td.N_TABELA, "Linhas da tabela"), (td.N_TABELA_TEXTO, "Textos da tabela"), (ld.N_TITULO, "Título"),
          (ld.N_ESCALA, "Escala do título"))
NOME_MM, DADO_MM, TEXTO_MM, NOTA_MM = 3.0, 2.0, 2.0, 3.6
PONTO_MM = 0.9                      # raio do ponto da ponta esquerda
ENTRE_LINHAS_MM = 1.6               # a perna do «g» não encosta na linha de baixo
AFASTA_MM = 1.0                     # do texto à face da peça
COTA_MM, EIXO_MM, BOLHA_MM, EIXO_TEXTO_MM = 9.0, 16.0, 8.0, 4.0        # da planta à linha de cota, ao fim do eixo; raio do círculo do eixo
PASSO_COTA_MM = 8.0                 # menor distância entre duas linhas cotadas
TRACO_MM, VAZIO_MM = 2.5, 1.2
COLUNAS = (("Fôrma", "", 16.0), ("Letras", "", 22.0), ("Peças", "", 12.0), ("Seção", "cm", 24.0), ("Compr.", "cm", 15.0), ("Volume", "m³", 15.0),
           ("Peso unit.", "tf", 17.0), ("Peso total", "tf", 17.0))


@dataclass(frozen=True)
class Planta:
    """O que sobe numa etapa em algumas repetições iguais de um pavimento."""
    vista: object                   # o edifício como lido nelas
    pavimento: object
    terminam: frozenset
    etapa: int | None
    repeticoes: tuple[int, ...]
    pecas: tuple[mp.PecaMontada, ...]
    vezes: int                      # repetições do pavimento no edifício


def plantas(edificio, montadas: list[mp.PecaMontada]) -> list[Planta]:
    """Na ordem dos pavimentos e, em cada um, das etapas."""
    por_piso: dict[tuple[str, int], list[mp.PecaMontada]] = {}
    for x in montadas:
        por_piso.setdefault((x.piso.pavimento_id, x.piso.indice), []).append(x)
    saida = []
    for pav in sorted(edificio.pavimentos, key=lambda p: p.cota):
        vezes, dele = len(edificio.instancias_de(pav.id)), []
        for vista, planta, terminam, indices in pc.leituras(edificio, pav):
            iguais: dict[tuple, list[int]] = {}
            for k in indices:
                do_piso = por_piso.get((pav.id, k), [])
                for etapa in sorted({x.etapa for x in do_piso}, key=lambda t: -1 if t is None else t):
                    chave = etapa, frozenset((x.peca.elemento_id, x.peca.ordem) for x in do_piso if x.etapa == etapa)
                    iguais.setdefault(chave, []).append(k)
            for (etapa, _quais), ks in iguais.items():
                pecas = tuple(x for k in ks for x in por_piso[pav.id, k] if x.etapa == etapa)
                dele.append(Planta(vista, planta, terminam, etapa, tuple(ks), pecas, vezes))
        saida += sorted(dele, key=lambda x: (-1 if x.etapa is None else x.etapa, x.repeticoes))
    return saida


def documentos(edificio, criterios, lista) -> list[dd.DocumentoDesenho]:
    """`lista`: as peças com a fôrma da prancha (`ligacoes_do_pilar.das_formas`), de que vêm as marcas."""
    montadas = mp.pecas_montadas(edificio, lista)
    if not montadas:
        return []
    etapas, folga = mp.Etapas(edificio), pc._criterio("pre_moldados_folga_viga", edificio, criterios)

    def na_escala(p: Planta, menor: int) -> dd.DocumentoDesenho:
        for n in sorted({menor, *(x for x in ld.ESCALAS_PLANTA_LAJES if x > menor)}):
            doc = documento(edificio, p, montadas, etapas, folga, n)
            if ld._cabe_na_folha(doc):
                break
        return doc

    def pedida(p: Planta) -> int:
        return int(str(cr.valor_efetivo("lajes_escala_planta", criterios, edificio.norma, edificio=edificio.id, pavimento=p.pavimento.id).valor).split(":")[1])
    das_etapas = plantas(edificio, montadas)
    saida = [na_escala(p, pedida(p)) for p in das_etapas]
    # as plantas da obra na mesma escala, a da que precisa da maior
    maior = max(d.escala for d in saida)
    return [d if d.escala == maior else na_escala(p, maior) for p, d in zip(das_etapas, saida)]


def documento(edificio, p: Planta, montadas, etapas: mp.Etapas, folga: float, escala: int) -> dd.DocumentoDesenho:
    from estructo import planta as pl
    from estructo.geometria import solidos_pecas as sp
    f = sd._Folha(escala)
    mm = f.mm
    desta = {(x.peca.elemento_id, x.peca.ordem) for x in p.pecas}
    giradas = {(x.peca.elemento_id, x.peca.ordem) for x in p.pecas if x.girada}
    nomes = _nomes(p.pecas)
    antes = _antes(p, montadas)
    bordas = sp.na_planta(p.vista, p.pavimento, p.terminam, folga)
    for chave, (direita, esquerda) in bordas.items():
        if chave in desta or chave in antes:
            contorno = [*direita, *reversed(esquerda)]
            if chave in desta:
                _cheio(f, contorno)
            f.prim(N_PECA if chave in desta else N_JA, "Polilinha", contorno, fechada=True)
            if chave in desta:
                _ponto_da_esquerda(f, direita, esquerda, chave in giradas)
    # pré-moldada nesta leitura do pavimento: numa repetição, a viga pode ser moldada no local
    pre_moldados = {viga_id for viga_id, _n in bordas} | {x.peca.elemento_id for x in montadas if x.peca.elemento == pc.PILAR}
    todas = pl.figuras_da_planta(p.vista, p.pavimento.id, vizinhos="Nenhum")
    figuras = _figuras(p, todas, antes, pre_moldados)
    for fig, no_local in figuras:
        for c in fig.contornos:
            if no_local:
                for a, b in zip(c, (*c[1:], c[0])):
                    td._tracejado(f.objetos, N_JA, a, b, TRACO_MM * mm, VAZIO_MM * mm)
            else:
                if (fig.elemento_id, 0) in desta:
                    _cheio(f, list(c))
                f.prim(ld.N_PILAR if (fig.elemento_id, 0) in desta else N_JA, "Polilinha", list(c), fechada=True)
    das_vigas = {k: Polygon([*d, *reversed(e)]).buffer(0) for k, (d, e) in bordas.items() if k in desta or k in antes}
    ocupados = [Polygon(c).buffer(0) for fig, _l in figuras for c in fig.contornos]
    pesos = {(x.peca.elemento_id, x.peca.ordem): x.peca.peso / KN_POR_TF for x in p.pecas}
    for chave, (direita, esquerda) in bordas.items():
        if chave in desta:
            _nome_da_viga(f, nomes[chave], pesos[chave], direita, esquerda, ocupados,
                          [x for k, x in das_vigas.items() if k != chave])
    ocupados += das_vigas.values()
    pilares = {fig.elemento_id: fig for fig, _l in figuras if fig.tipo == "Pilar"}
    for x in p.pecas:
        if x.peca.elemento == pc.PILAR and x.peca.elemento_id in pilares:
            _nome_do_pilar(f, ((nomes[x.peca.elemento_id, x.peca.ordem], NOME_MM),
                               (f"{_secao(x.peca)}  {pc._numero(x.peca.peso / KN_POR_TF)} tf", DADO_MM)), pilares[x.peca.elemento_id], ocupados)
    for x in montadas:                       # o nome dos que já estão de pé, para achar o apoio de cada viga
        if x.peca.elemento == pc.PILAR and x.peca.elemento_id in pilares and (x.peca.elemento_id, x.peca.ordem) not in desta:
            _nome_do_pilar(f, ((x.nome, DADO_MM),), pilares[x.peca.elemento_id], ocupados)
    # o quadro é o do pavimento inteiro, com o que ainda não subiu: as plantas das etapas ficam iguais nele
    da_obra = [_caixa(c) for fig in todas if fig.tipo in ("Pilar", "Viga") for c in fig.contornos]
    quadro = tuple(g(c[k] for c in da_obra) for k, g in enumerate((min, min, max, max)))
    _eixos_e_cotas(f, edificio, p.pavimento, [_caixa(x.contornos[0]) for x in todas if x.tipo == "Pilar"], quadro)
    x0, y0, _x1, y1 = f.caixa()
    y = td.quadro_simples(f.objetos, "Peças a montar", COLUNAS, _linhas(p.pecas), x0, y0 - 8.0 * mm, mm)
    for n, texto in enumerate(_notas(edificio, p, etapas, any(no_local for _f, no_local in figuras))):
        td._txt(f.objetos, td.N_TABELA_TEXTO, texto, x0, y - (6.0 + NOTA_MM * n) * mm, TEXTO_MM, mm=mm)
    nome = f"{p.pavimento.nome} - Montagem das peças{_complemento(p, etapas)}"
    base = y1 + ld.ESPACO_TITULO_MM * mm
    f.objetos.append(ld._texto(ld.N_ESCALA, f"(ESCALA 1:{escala})", (x0, base), ld.ESCALA_MM))
    f.objetos.append(ld._texto(ld.N_TITULO, ld.titulo_da_planta(p.pavimento, nome), (x0, base + 2.2 * ld.ESCALA_MM * mm), ld.TITULO_MM))
    doc = dd.DocumentoDesenho(tipo=pd.TIPO, nome=nome, escala=escala, niveis=[dd.NivelDesenho(n, t) for n, t in NIVEIS], objetos=list(f.objetos))
    doc.pasta, doc.pavimento_id = pd.PASTA, p.pavimento.id
    doc.aplicacao = {"tipo": APLICACAO, "escala": escala, "etapa": etapas.nome(p.etapa), "repeticoes": list(p.repeticoes),
                     "elementos": sorted({x.peca.elemento_id for x in p.pecas}), "nomes": [x.nome for x in p.pecas], "objetos": [o.id for o in doc.objetos]}
    return doc


def _cheio(f, contorno) -> None:
    f.objetos.append(dd.ObjetoDesenho(nivel=N_CHEIO, anotacao=DesenhoPlanta(tipo="Hachura", pontos=list(contorno), padrao_hachura="Sólida",
                                                                         cor=sd.COR_PILAR, opacidade=1.0)))


def _ponto_da_esquerda(f, direita, esquerda, girada: bool) -> None:
    """PRE.15d: o ponto na ponta da viga que é a esquerda no desenho dela, para montar a peça no sentido certo."""
    mm, fim = f.mm, -1 if girada else 0
    ponta, dentro = [((d[0] + e[0]) / 2, (d[1] + e[1]) / 2) for d, e in ((direita[fim], esquerda[fim]), (direita[-2 if girada else 1], esquerda[-2 if girada else 1]))]
    comp = math.dist(ponta, dentro) or 1.0
    raio = min(PONTO_MM * mm, math.dist(direita[fim], esquerda[fim]) / 4)
    cx, cy = (ponta[k] + (dentro[k] - ponta[k]) / comp * (1.5 * mm + raio) for k in (0, 1))
    f.objetos.append(dd.ObjetoDesenho(nivel=N_PECA, anotacao=DesenhoPlanta(tipo="Hachura", padrao_hachura="Sólida", opacidade=1.0, cor="#000000", pontos=[
        (cx + raio * math.cos(math.tau * k / 16), cy + raio * math.sin(math.tau * k / 16)) for k in range(16)])))


def _complemento(p: Planta | mp.LajesDaEtapa, etapas: mp.Etapas) -> str:
    """«, Etapa 1 (repetições 1 e 2)»."""
    partes = f", {etapas.nome(p.etapa)}" if p.etapa is not None else ""
    if len(p.repeticoes) == p.vezes:
        return partes
    return partes + f" ({'repetição' if len(p.repeticoes) == 1 else 'repetições'} {_e(p.repeticoes)})"


def com_lajes(edificio, pavimento, lajes, escala: int, fazer) -> list[dd.DocumentoDesenho]:
    """D-4544: as plantas de painéis ou de vigotas do `pavimento`, uma por etapa em que sobe alguma das `lajes` (como em `das_lajes`; no dicionário,
    o dos painéis, também uma por desenho das repetições), todas na mesma escala: a primeira, a partir de `escala`, em que cabem na folha. `fazer(planta, etapas, escala)` desenha uma (`montagem_pecas.LajesDaEtapa`)."""
    etapas = mp.Etapas(edificio)
    das_etapas, docs = mp.das_lajes(edificio, pavimento, lajes, etapas), []
    if isinstance(lajes, dict):
        das_etapas = mp.de_desenho_igual(edificio, pavimento, das_etapas, lajes)
    for n in sorted({escala, *(x for x in ld.ESCALAS_PLANTA_LAJES if x > escala)}):
        docs = [fazer(p, etapas, n) for p in das_etapas]
        if all(map(ld._cabe_na_folha, docs)):
            break
    for p, doc in zip(das_etapas, docs):
        if p.etapa is not None:
            doc.aplicacao |= {"etapa": etapas.nome(p.etapa), "repeticoes": list(p.repeticoes), "de_pe": sorted(p.de_pe)}
    return docs


def quadro_da_etapa(f, edificio, pavimento, p: mp.LajesDaEtapa, titulos: bool) -> tuple[float, float, float, float]:
    """A caixa do desenho; com etapas, a do pavimento inteiro, para o título e a tabela ficarem no mesmo lugar em todas."""
    caixa = f.caixa()
    if p.etapa is None:
        return caixa
    inteiro: list = []
    ld._forma(inteiro, edificio, pavimento.id, f.mm, titulos, [])
    outra = f.caixa(inteiro)
    return tuple(g(a, b) for g, a, b in zip((min, min, max, max), caixa, outra))


def titulo_da_etapa(objetos, pavimento, nome: str, p: mp.LajesDaEtapa, etapas: mp.Etapas, x0: float, topo: float, escala: int) -> str:
    """O título em cima do desenho, com a etapa numa linha só dela: a planta de uma etapa é mais estreita que o título inteiro. Devolve o nome do documento."""
    mm, complemento = escala / 1000.0, _complemento(p, etapas)
    y = topo + ld.ESPACO_TITULO_MM * mm
    objetos.append(ld._texto(ld.N_ESCALA, f"(ESCALA 1:{escala})", (x0, y), ld.ESCALA_MM))
    y += 2.2 * ld.ESCALA_MM * mm
    if complemento:
        objetos.append(ld._texto(ld.N_TITULO, complemento.removeprefix(",").strip(), (x0, y), ld.TITULO_MM))
        y += 1.6 * ld.TITULO_MM * mm
    objetos.append(ld._texto(ld.N_TITULO, ld.titulo_da_planta(pavimento, nome), (x0, y), ld.TITULO_MM))
    return nome + complemento


def notas_da_etapa(pavimento, p: mp.LajesDaEtapa, etapas: mp.Etapas) -> list[str]:
    if p.etapa is None:
        return []
    notas = []
    if len(p.repeticoes) > 1:
        notas.append(f"O quadro é de um piso; a planta vale para {len(p.repeticoes)} ({_e(etapas.pisos[pavimento.id, k].nome for k in p.repeticoes)}).")
    if p.de_pe:
        notas.append("Com o nome da laje, o que se monta nesta etapa; só o contorno, o que já está montado.")
    if p.fora:
        notas.append("As peças que sobem depois desta etapa não aparecem.")
    return notas


def _e(valores) -> str:
    textos = [str(x) for x in valores]
    return textos[0] if len(textos) == 1 else ", ".join(textos[:-1]) + f" e {textos[-1]}"


def _nomes(pecas) -> dict[tuple[str, int], str]:
    """{(elemento, número da peça): o nome, com a letra de cada repetição}."""
    letras: dict[tuple, tuple[str, list[str]]] = {}
    for x in pecas:
        letras.setdefault((x.peca.elemento_id, x.peca.ordem), (x.marca, []))[1].append(x.letra)
    return {k: mp.nome_das_letras(marca, v) for k, (marca, v) in letras.items()}


def _antes(p: Planta, montadas) -> set[tuple[str, int]]:
    """O que já está de pé na planta: as vigas dela de etapas anteriores, em todas as repetições que ela mostra, e os pilares já montados."""
    agora, daqui = -1 if p.etapa is None else p.etapa, {}
    for x in montadas:
        chave, ja = (x.peca.elemento_id, x.peca.ordem), x.etapa is None or x.etapa < agora or x.peca.elemento == pc.PILAR and x.etapa <= agora
        if x.peca.elemento == pc.PILAR or (x.piso.pavimento_id == p.pavimento.id and x.piso.indice in p.repeticoes):
            daqui[chave] = daqui.get(chave, True) and ja
    return {k for k, ja in daqui.items() if ja}


def _figuras(p: Planta, todas, antes, pre_moldados) -> list[tuple]:
    """[(figura da planta, se é moldada no local)]: os pilares que estão de pé e as vigas que não são pré-moldadas."""
    desta = {x.peca.elemento_id for x in p.pecas}
    saida = []
    for fig in todas:
        if fig.tipo not in ("Pilar", "Viga") or (fig.tipo == "Viga" and fig.elemento_id in pre_moldados):
            continue
        if fig.elemento_id not in pre_moldados:
            saida.append((fig, True))
        elif fig.elemento_id in desta or (fig.elemento_id, 0) in antes:
            saida.append((fig, False))
    return saida


def _caixa(contorno) -> tuple[float, float, float, float]:
    xs, ys = zip(*contorno)
    return min(xs), min(ys), max(xs), max(ys)


def _lugar(candidatos, ocupados, folga: float):
    """A `folga` (m) do que está em volta: o primeiro dos `candidatos` (lugar, polígonos dos textos nele) que não cruza nada; se todos cruzam, o que cruza menos."""
    def cruzado(caixas) -> float:
        return sum(c.intersection(o).area for c in (x.buffer(folga, join_style="mitre") for x in caixas) for o in ocupados if c.intersects(o))
    melhor = None
    for lugar, caixas in candidatos:
        area = cruzado(caixas)
        if melhor is None or area < melhor[0] - 1e-9:
            melhor = area, lugar, caixas
        if area <= 1e-9:
            break
    ocupados += melhor[2]
    return melhor[1]


def _nome_da_viga(f, nome: str, peso: float, direita, esquerda, ocupados, outras) -> None:
    """O nome em cima da peça e o peso embaixo, no meio dela; na que cruza outra, o lugar livre mais perto do meio."""
    mm, meio = f.mm, len(direita) // 2
    a, b = [((d[0] + e[0]) / 2, (d[1] + e[1]) / 2) for d, e in ((direita[meio - 1], esquerda[meio - 1]), (direita[meio], esquerda[meio]))]
    comp, meia = math.dist(a, b), math.dist(direita[meio], esquerda[meio]) / 2
    giro = math.remainder(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])), 180.0)
    giro = giro if giro > -90.0 + 1e-6 else 90.0
    ang = math.radians(giro)
    u, v = (math.cos(ang), math.sin(ang)), (-math.sin(ang), math.cos(ang))
    centro = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    textos = ((nome, NOME_MM, meia + AFASTA_MM * mm), (f"{pc._numero(peso)} tf", DADO_MM, -meia - (AFASTA_MM + DADO_MM) * mm))

    def caixas(s):
        saida = []
        for texto, h, dy in textos:
            w = largura_do_texto(texto, h) * mm
            saida.append(Polygon([(centro[0] + u[0] * (s + x) + v[0] * (dy + y), centro[1] + u[1] * (s + x) + v[1] * (dy + y))
                                  for x, y in ((-w / 2, 0.0), (w / 2, 0.0), (w / 2, h * mm), (-w / 2, h * mm))]))
        return saida
    lugares = [(x, caixas(x)) for x in (0.0, *(sinal * k * comp / 20 for k in range(1, 9) for sinal in (1, -1)))]
    nomes = ocupados + outras
    s = _lugar(lugares, nomes, AFASTA_MM / 2 * mm)
    ocupados += nomes[len(ocupados) + len(outras):]
    for texto, h, dy in textos:
        td._txt(f.objetos, N_NOME, texto, centro[0] + u[0] * s + v[0] * dy, centro[1] + u[1] * s + v[1] * dy, h, "c", giro, mm)


def _secao(peca) -> str:
    secoes = list(dict.fromkeys(f"{pc._numero(t.b * 100, 0)}/{pc._numero(t.h * 100, 0)}" for t in pc.fora_dos_dentes(peca)))
    return secoes[0] if len(secoes) == 1 else "variável"


def _nome_do_pilar(f, linhas, fig, ocupados) -> None:
    """As `linhas` (texto, altura) num canto do pilar: à direita e embaixo, ou no primeiro lugar livre, cada vez mais longe dele."""
    mm, (x0, y0, x1, y1) = f.mm, _caixa(fig.contornos[0])
    w, h = max(largura_do_texto(t, k) for t, k in linhas) * mm, sum(k * mm for _t, k in linhas) + ENTRE_LINHAS_MM * mm * (len(linhas) - 1)
    lugares = []
    for d in (AFASTA_MM * mm * k for k in (1, 2, 4, 6, 9)):
        for x, y in ((x1 + d, y0 - d - h), (x1 + d, y1 + d), (x0 - d - w, y0 - d - h), (x0 - d - w, y1 + d)):
            lugares.append(((x, y), [box(x, y, x + w, y + h)]))
    x, y = _lugar(lugares, ocupados, AFASTA_MM / 2 * mm)
    for texto, k in reversed(linhas):
        td._txt(f.objetos, N_NOME, texto, x, y, k, mm=mm)
        y += (k + ENTRE_LINHAS_MM) * mm


def _eixos_e_cotas(f, edificio, pavimento, pilares, quadro) -> None:
    """Os eixos de locação com as distâncias entre eles; sem eixos no projeto, as distâncias entre os centros dos `pilares` (caixas). `quadro`: a
    caixa do pavimento."""
    mm, (x0, y0, x1, y1) = f.mm, quadro
    eixos = [e for e in getattr(edificio, "eixos", None) or [] if pavimento.id not in (getattr(e, "ocultos", None) or []) and len(e.pontos) >= 2]
    em_pe, deitados, soltos = {}, {}, []
    for e in eixos:
        (xa, ya), (xb, yb) = e.pontos[0], e.pontos[-1]
        if len(e.pontos) == 2 and abs(xa - xb) < 1e-6:
            em_pe[round(xa, 4)] = e.nome
        elif len(e.pontos) == 2 and abs(ya - yb) < 1e-6:
            deitados[round(ya, 4)] = e.nome
        else:
            soltos.append(e)
    centros = [((c[0] + c[2]) / 2, (c[1] + c[3]) / 2) for c in pilares]
    for nomes, k, lado, face in ((em_pe, 0, (0.0, 1.0), y1), (deitados, 1, (-1.0, 0.0), x0)):
        posicoes = []
        for v in sorted(nomes or {round(c[k], 4) for c in centros}):
            if not posicoes or v - posicoes[-1] >= PASSO_COTA_MM * mm:
                posicoes.append(v)

        def ponto(v, afasta, k=k, lado=lado, face=face):
            return (v, face + afasta) if k == 0 else (face - afasta, v)
        for a, b in pairwise(posicoes):
            f.cota(ponto(a, 2.0 * mm), ponto(b, 2.0 * mm), lado, (COTA_MM - 2.0) * mm, b - a)
        ultimo: dict[int, float] = {}                # por fila de círculos, o eixo do último: os eixos juntos sobem de fila
        for v in sorted(nomes):
            fila = next(n for n in range(len(nomes)) if v - ultimo.get(n, -math.inf) >= (2 * BOLHA_MM + 1.0) * mm)
            ultimo[fila] = v
            fim = (EIXO_MM + fila * (2 * BOLHA_MM + 1.0)) * mm
            _traco_e_ponto(f, ponto(v, fim), (v, y0 - 3.0 * mm) if k == 0 else (x1 + 3.0 * mm, v))
            _bolha(f, nomes[v], ponto(v, fim + BOLHA_MM * mm))
    for e in soltos:                                 # inclinados e quebrados: pelo que foi lançado, sem cota
        for a, b in pairwise(e.pontos):
            _traco_e_ponto(f, a, b)
        (xa, ya), (xb, yb) = e.pontos[0], e.pontos[1]
        comp = math.dist((xa, ya), (xb, yb)) or 1.0
        _bolha(f, e.nome, (xa - (xb - xa) / comp * BOLHA_MM * mm, ya - (yb - ya) / comp * BOLHA_MM * mm))


def _bolha(f, nome: str, centro) -> None:
    f.prim(N_JA, "Círculo", [centro], raio=BOLHA_MM * f.mm)
    td._txt(f.objetos, N_NOME, nome, centro[0], centro[1] - EIXO_TEXTO_MM / 2 * f.mm, EIXO_TEXTO_MM, "c", mm=f.mm)


def _traco_e_ponto(f, a, b) -> None:
    comp, mm = math.dist(a, b), f.mm
    if comp < 1e-9:
        return
    u, s = ((b[0] - a[0]) / comp, (b[1] - a[1]) / comp), 0.0
    while s < comp:
        for de, ate in ((0.0, 8.0), (9.5, 10.5)):
            p, q = s + de * mm, min(s + ate * mm, comp)
            if p < q:
                f.prim(N_JA, "Linha", [(a[0] + u[0] * p, a[1] + u[1] * p), (a[0] + u[0] * q, a[1] + u[1] * q)])
        s += 12.0 * mm


def _linhas(pecas) -> list[tuple]:
    """Uma linha por fôrma, com as letras das peças desta planta, e a do total."""
    grupos: dict[str, list[mp.PecaMontada]] = {}
    for x in pecas:
        grupos.setdefault(x.marca, []).append(x)
    n, saida = pc._numero, []
    for marca, xs in grupos.items():
        q = xs[0].peca
        saida.append((marca, mp.resumo_das_letras([x.letra for x in xs]), str(len(xs)), _secao(q), n(q.comprimento * 100, 0), n(q.volume),
                      n(q.peso / KN_POR_TF), n(len(xs) * q.peso / KN_POR_TF)))
    if len(saida) > 1:
        saida.append(("Total", "", str(len(pecas)), "", "", n(sum(x.peca.volume for x in pecas)), "", n(sum(x.peca.peso for x in pecas) / KN_POR_TF)))
    return saida


def _notas(edificio, p: Planta, etapas: mp.Etapas, no_local: bool) -> list[str]:
    pesada = max(p.pecas, key=lambda x: round(x.peca.peso, 6))
    notas = [f"O peso é o de cada peça, sem a capa. A mais pesada desta planta é a {pesada.nome}, com {pc._numero(pesada.peca.peso / KN_POR_TF)} tf."]
    if len(p.repeticoes) > 1:
        notas.append(f"A planta vale para {len(p.repeticoes)} pisos ({_e(etapas.pisos[p.pavimento.id, k].nome for k in p.repeticoes)}); "
                     "as letras de cada peça sobem com o piso.")
    if p.etapa is not None and p.etapa < len(etapas.tabela):
        etapa = etapas.tabela[p.etapa]
        niveis = [f"{r.nome}, até {em.nome_do_piso(edificio, k)}" for r in edificio.pre_moldado.regioes
                  if (k := etapa.solidarizada_ate(r.id)) > 0 and any(x.regiao == r.nome for x in p.pecas)]
        if niveis:
            notas.append(f"Ligações já solidarizadas nesta etapa: {'; '.join(niveis)}.")
    if p.etapa or any(x.peca.elemento == pc.VIGA for x in p.pecas):
        notas.append("Cheio, o que se monta nesta planta; só o contorno, o que já está montado.")
    if any(x.peca.elemento == pc.VIGA for x in p.pecas):
        notas.append("O ponto na viga marca a ponta que é a esquerda na prancha de fôrma dela.")
    if no_local:
        notas.append("Tracejado: moldado no local.")
    if _com_planta_propria(p.pavimento):
        notas.append("Os painéis e as vigotas das lajes têm planta própria.")
    return notas


def _com_planta_propria(pavimento) -> bool:
    from estructo.modelo import alveolares as al
    return any(al.e_laje_pi(x) or x.tipo == "Treliçada" for x in pavimento.lajes)
