"""PRE.23a3: planta de montagem dos painéis π, uma por pavimento e etapa. Sem Qt.

A fôrma do pavimento com os painéis, a marca e o peso de cada um, as alças, as faixas concretadas no local e o quadro com o que a
montagem precisa: comprimento, largura, peso, alças, apoio e contraflecha. O painel é calculado para vencer o vão sozinho, sem escora,
com a capa fresca e a sobrecarga de construção. Com etapas de montagem, cada planta traz os painéis que sobem nela, e os já montados só no contorno
(D-4544).
"""
from __future__ import annotations

import math
from collections import Counter

from shapely.geometry import LineString, Polygon

from estructo.aplicacoes import laje_desenho as ld
from estructo.aplicacoes import montagem_pecas_desenho as mpd
from estructo.aplicacoes import peca_pre_moldada_desenho as pd
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes import trelicada_desenho as td
from estructo import criterios as cr
from estructo.desenho import documento as dd
from estructo.geometria import secao_pi
from estructo.lajes import junta_pi as jp
from estructo.lajes import paineis_alveolares as lpa
from estructo.lajes import paineis_pi as lpi
from estructo.modelo import alveolares as al
from estructo.modelo import montagem_pecas as mp
from estructo.modelo import pavimento_tipo as pt
from estructo.unidades import KN_POR_TF

APLICACAO = "montagem_paineis_pi"
N_PAINEL, N_MARCA = td.N_VIGOTA, td.N_TIPO_VIGOTA
NIVEIS = (*(x for x in ld.NIVEIS if x[0] not in (ld.N_FERRO, ld.N_NUMERO, ld.N_NOME)), (ld.N_NOME, "Nomes das lajes"),
          (N_PAINEL, "Painéis"), (N_MARCA, "Marcas e pesos"), (pd.N_AUXILIAR, "Nervuras, faixas no local e já montado"), (pd.N_ALCA, "Alças"), (pd.N_PINO, "Conectores das mesas"),
          (td.N_TABELA, "Linhas da tabela"), (td.N_TABELA_TEXTO, "Textos da tabela"))
MARCA_MM, PESO_MM, ALCA_MM = 3.0, 2.0, 0.8
TEXTO_MM, NOTA_MM = 2.0, 3.6
CONECTOR_MM = 0.8
TRACO_MM, VAZIO_MM, HACHURA_MM = 2.5, 1.2, 2.0
# (cabeçalho, segunda linha, largura mm)
COLUNAS = (("Painel", "", 14.0), ("Peças", "", 12.0), ("Compr.", "cm", 14.0), ("Largura", "cm", 14.0), ("Altura", "cm", 13.0), ("Peso", "tf", 13.0),
           ("Alça à ponta", "cm", 24.0), ("Força na alça", "tf", 25.0), ("Menor apoio", "cm", 23.0), ("Contraflecha", "cm", 24.0),
           ("Situação", "", 24.0))


def documentos(edificio, criterios=()) -> list[dd.DocumentoDesenho]:
    pecas = {p.nome: p for p in lpi.pecas(edificio, criterios)}
    if not pecas:
        return []
    from estructo.modelo.pecas_pre_moldadas import _criterio
    construcao = _criterio("pre_moldados_vigota_carga_construcao", edificio, criterios)
    saida = []
    for pav in edificio.pavimentos:
        lajes: dict[str, set[int]] = {}
        for pav_id, vez, laje, _i in (x for p in pecas.values() for x in p.posicao.ocorrencias):
            if pav_id == pav.id:
                lajes.setdefault(laje, set()).add(vez)
        if not lajes:
            continue

        def valor(chave, pav=pav):
            return cr.valor_efetivo(chave, criterios, edificio.norma, edificio=edificio.id, pavimento=pav.id).valor
        escala, titulos = int(str(valor("lajes_escala_planta")).split(":")[1]), bool(valor("lajes_titulos_forma"))
        saida += mpd.com_lajes(edificio, pav, lajes, escala, lambda p, etapas, n, pav=pav, titulos=titulos: documento(
            edificio, pav, pecas, construcao, n, titulos, p, etapas))
    return saida


def documento(edificio, pavimento, pecas: dict, construcao: float, escala: int, titulos: bool, da_etapa: mp.LajesDaEtapa,
              etapas: mp.Etapas) -> dd.DocumentoDesenho:
    f = sd._Folha(escala)
    mm, objetos, rotulos = f.mm, f.objetos, []
    ld._forma(objetos, edificio, pavimento.id, mm, titulos, rotulos, da_etapa.fora)
    vez = da_etapa.repeticoes[0]
    marcas: dict[str, dict[int, str]] = {}           # laje → a marca de cada painel dela nesta repetição
    for peca in pecas.values():
        for pav_id, k, laje_id, i in peca.posicao.ocorrencias:
            if (pav_id, k) == (pavimento.id, vez):
                marcas.setdefault(laje_id, {})[i] = peca.nome
    lidas = [pt.ler(x, pavimento.id, vez) for x in pavimento.lajes if x.id in marcas]
    for laje in lidas:
        if laje.id in da_etapa.de_pe:
            for anel in (a for q in laje.nervura.paineis for a in (q.contorno, *q.furos)):
                f.prim(mpd.N_JA, "Polilinha", list(anel), fechada=True)
    lajes = [x for x in lidas if x.id in da_etapa.sobem]
    for laje in lajes:
        for i, q in enumerate(laje.nervura.paineis):
            _painel(f, laje, q, pecas[marcas[laje.id][i]])
        for contorno in laje.nervura.faixas_moldadas:
            _faixa(f, contorno)
        _nome(objetos, laje, mm)
    ld._deslocar_titulos_das_vigas(objetos, rotulos, [], escala, mm, (N_MARCA,))
    _limpar_textos(objetos, mm)
    quantos = Counter(n for x in lajes for n in marcas[x.id].values())
    daqui = [pecas[n] for n in sorted(quantos, key=lambda n: int(n[2:]))]
    x0, y0, _x1, y1 = mpd.quadro_da_etapa(f, edificio, pavimento, da_etapa, titulos)
    linhas = _linhas_do_quadro(daqui, quantos)
    y = td.quadro_simples(objetos, "Montagem dos painéis duplo T", COLUNAS, linhas, x0, y0 - 8.0 * mm, mm)
    _notas(objetos, daqui, lajes, construcao, x0, y, mm, _repeticoes(pavimento.id, pecas, quantos, da_etapa), mpd.notas_da_etapa(pavimento, da_etapa, etapas))
    nome = mpd.titulo_da_etapa(objetos, pavimento, f"{pavimento.nome} - Montagem dos painéis duplo T", da_etapa, etapas, x0, y1, escala)
    doc = dd.DocumentoDesenho(tipo=pd.TIPO, nome=nome, escala=escala, niveis=[dd.NivelDesenho(n, t) for n, t in NIVEIS], objetos=list(objetos))
    doc.pasta, doc.pavimento_id = pd.PASTA, pavimento.id
    doc.aplicacao = {"tipo": APLICACAO, "escala": escala, "lajes": [x.id for x in lajes], "paineis": [p.nome for p in daqui],
                     "objetos": [o.id for o in doc.objetos]}
    return doc


def _painel(f, laje, q, peca: lpi.PecaPi) -> None:
    """Contorno, nervuras tracejadas, alças e, no meio, a marca com o peso embaixo."""
    mm, n = f.mm, laje.nervura
    for anel in (q.contorno, *q.furos):
        f.prim(N_PAINEL, "Polilinha", list(anel), fechada=True)
    m = al.medidas(q, n.angulo)
    (xa, ya), (xb, yb) = m.eixo
    c = math.dist(*m.eixo)
    u = ((xb - xa) / c, (yb - ya) / c)

    def ponto(s, t):
        return xa + u[0] * s - u[1] * t, ya + u[1] * s + u[0] * t
    secao = secao_pi.ler(n.painel.contorno)
    alca = peca.armado.dados.distancia_da_alca if peca.armado is not None else c / 5.0
    for t in (-secao.entre / 2.0, secao.entre / 2.0):
        td._tracejado(f.objetos, pd.N_AUXILIAR, ponto(0.0, t), ponto(c, t), TRACO_MM * mm, VAZIO_MM * mm)
        for s in (alca, c - alca):
            f.prim(pd.N_ALCA, "Círculo", [ponto(s, t)], raio=ALCA_MM * mm)
    conector = peca.armado.conector if peca.armado is not None else None
    vizinhos = [Polygon(x.contorno).buffer(lpa.ENCOSTA, join_style=2) for x in n.paineis if x is not q]
    def no_painel(anel):
        return [((x - xa) * u[0] + (y - ya) * u[1], (y - ya) * u[0] - (x - xa) * u[1]) for x, y in anel]
    meia, bordas = jp.CANTONEIRA[0] / 2, ((-m.largura / 2.0, 1.0), (m.largura / 2.0, -1.0))
    da_peca = Polygon(no_painel(q.contorno), [no_painel(x) for x in q.furos])
    for s, t, sentido in jp.nas_bordas(da_peca, conector, c, bordas).lugares if conector is not None else ():
        a, b, dentro = ponto(s - meia, t), ponto(s + meia, t), t + sentido * CONECTOR_MM * mm
        if any(x.contains(LineString([a, b])) for x in vizinhos):
            f.prim(pd.N_PINO, "Polilinha", [a, b, ponto(s + meia, dentro), ponto(s - meia, dentro)], fechada=True)
    giro = math.remainder(n.angulo, 180.0)
    giro = giro if giro > -90.0 + 1e-9 else 90.0
    a = math.radians(giro)
    para_cima = (-math.sin(a), math.cos(a))
    meio = ponto(c / 2.0, 0.0)
    for texto, h, dy in ((peca.nome, MARCA_MM, 0.6), (f"{lpi._n(peca.posicao.peso / KN_POR_TF)} tf", PESO_MM, -0.9 - PESO_MM)):
        td._txt(f.objetos, N_MARCA, texto, meio[0] + para_cima[0] * dy * mm, meio[1] + para_cima[1] * dy * mm, h, "c", giro, mm)


def _limpar_textos(objetos, mm: float) -> None:
    """O traço de nervura ou de hachura que cruza um texto da planta sai; o contorno do painel já montado fica."""
    from shapely.geometry import box
    caixas = [box(*td._caixa(o.anotacao, mm)).buffer(0.4 * mm) for o in objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    objetos[:] = [o for o in objetos if o.nivel != pd.N_AUXILIAR or o.primitiva.tipo == "Polilinha" or not any(LineString(o.primitiva.pontos).intersects(c) for c in caixas)]


def _faixa(f, contorno) -> None:
    """A faixa concretada no local, hachurada a 45°."""
    p = Polygon(contorno).buffer(0)
    f.prim(N_PAINEL, "Polilinha", list(contorno), fechada=True)
    x0, y0, x1, y1 = p.bounds
    passo, alto = HACHURA_MM * f.mm * math.sqrt(2.0), y1 - y0
    for k in range(1, int((x1 - x0 + alto) / passo) + 1):
        corte = p.intersection(LineString([(x0 - alto + k * passo, y0), (x0 + k * passo, y1)]))
        for g in getattr(corte, "geoms", [corte]):
            if g.geom_type == "LineString" and g.length > 1e-6:
                f.prim(pd.N_AUXILIAR, "Linha", [g.coords[0], g.coords[-1]])


def _nome(objetos, laje, mm: float) -> None:
    """O nome da laje a um quarto do painel do meio, longe da marca."""
    n = laje.nervura
    (xa, ya), (xb, yb) = al.medidas(n.paineis[len(n.paineis) // 2], n.angulo).eixo
    td._nome_horizontal(objetos, laje.nome, f"h={lpi._n(laje.espessura * 100, 1)}", (xa + (xb - xa) * 0.27, ya + (yb - ya) * 0.27), mm)


def _linhas_do_quadro(pecas: list, quantos: Counter) -> list[tuple]:
    def cm(v, casas=0):
        return lpi._n(v * 100, casas)
    saida = []
    for p in pecas:
        x, a = p.posicao, p.armado
        c = secao_pi.ler(x.secao.contorno)
        apoios = [q.apoio for _laje, q in p.paineis]
        situacao = "atende" if p.ok else "NÃO ATENDE" if a is not None or p.falha else "NÃO VERIFICADO"
        if p.ok and any(q.motivo for _laje, q in p.paineis):
            situacao = "ver notas"
        saida.append((p.nome, str(quantos[p.nome]), cm(x.comprimento), cm(x.largura), cm(c.altura), lpi._n(x.peso / KN_POR_TF),
                      cm(a.dados.distancia_da_alca) if a else "", lpi._n(a.alca_kn / KN_POR_TF) if a else "", cm(min(apoios), 1),
                      cm(p.contraflecha, 1) if p.contraflecha > 0.0 else "", situacao))
    return saida


def _repeticoes(pavimento_id: str, pecas: dict, quantos: Counter, da_etapa: mp.LajesDaEtapa) -> list[str]:
    """A planta é a da primeira das repetições dela; a que leva outras peças sai escrita."""
    _primeira, *outras = da_etapa.repeticoes
    if not outras:
        return []
    notas = [] if da_etapa.etapa is not None else [f"O quadro é de um pavimento; a planta se repete em {len(outras) + 1}."]
    for k in outras:
        desta = Counter({p.nome: sum((pav, vez) == (pavimento_id, k) and laje in da_etapa.sobem for pav, vez, laje, _i in p.posicao.ocorrencias)
                         for p in pecas.values()})
        if +desta != quantos:
            notas.append(f"ATENÇÃO: a {k}ª repetição leva outros painéis: " + ", ".join(f"{n} {nome}" for nome, n in desta.items() if n) + ".")
    return notas


def _notas(objetos, pecas, lajes, construcao: float, x0: float, topo: float, mm: float, repeticoes=(), da_etapa=()) -> None:
    from estructo.modelo.pecas_alveolares import kgf
    armados = [p.armado for p in pecas if p.armado is not None]
    capas = " e ".join(dict.fromkeys(lpi._n(x.nervura.capa * 100, 1) for x in lajes if x.nervura.capa > 0.0))
    telas = " e ".join(dict.fromkeys(a.mesa.tela_capa for a in armados if a.mesa.tela_capa))
    notas = [*da_etapa, f"O peso é o de cada peça{', sem a capa' if capas else ''}. Içar pelas quatro alças ao mesmo tempo."]
    alcas = [a.alca for a in armados if a.alca is not None]
    if alcas:
        notas.append(f"Cabos a {lpi._n(max(x.angulo for x in alcas), 0)}° ou mais do painel, com a mesma força nos quatro (balancim ou polia).")
    if any(a.conector is not None and a.conector.espacamento > 0.0 for a in armados):
        notas.append("Nivelar os painéis e soldar os conectores das mesas, dois a dois" + (", antes da capa" if capas else "") + ". Se um cair fora do vizinho, levar a chapa até ele.")
    if armados:
        notas += [f"Montagem sem escoras: os painéis levam sozinhos {'a capa fresca e ' if capas else ''}{kgf(construcao)} kgf/m² de sobrecarga de construção.",
                  f"fck mínimo do painel no içamento e na montagem: {math.ceil(max(a.dados.fck_levantamento for a in armados) - 1e-9)} MPa."]
    notas.append("Apoiar as nervuras sobre almofada de elastômero ou argamassa, com o apoio do quadro ou mais.")
    if any(not x.nervura.capa > 0.0 for x in lajes):
        notas.append("Laje sem capa: os conectores das mesas ligam os painéis." if not capas else "Há laje sem capa neste piso: ver a espessura na planta de fôrmas.")
    if capas:
        notas.append(f"Capa de {capas} cm no local" + (f", com tela {telas} em cima" if telas else "") + ", sobre o painel limpo e molhado.")
    if any(x.nervura.faixas_moldadas for x in lajes):
        notas.append("Faixa hachurada: concretada no local, com fôrma e escora próprias e a altura toda da laje.")
    notas += repeticoes
    for p in pecas:
        if p.armado is None:
            notas.append(f"ATENÇÃO, {p.nome}: {p.falha or 'NÃO VERIFICADO, ' + p.motivo}.")
        elif not p.ok:
            notas.append(f"ATENÇÃO, {p.nome}: NÃO ATENDE, {p.texto_da_falta}.")
        else:
            notas += dict.fromkeys(f"ATENÇÃO, {p.nome} na {laje}: NÃO VERIFICADO, {q.motivo}." for laje, q in p.paineis if q.motivo)
    for n, texto in enumerate(notas):
        td._txt(objetos, td.N_TABELA_TEXTO, texto, x0, topo - (6.0 + NOTA_MM * n) * mm, TEXTO_MM, mm=mm)
