"""PRE.17c: planta de montagem dos painéis alveolares, uma por pavimento e etapa. Sem Qt.

A fôrma do pavimento com os painéis, a marca e o peso de cada um, o lado serrado do painel cortado no comprimento, as faixas concretadas no local e o
quadro com o que a montagem precisa: seção, medidas, peso, armação e apoio. É o projeto de montagem que a NBR 14861:2022 pede em 12.3. O que é do
fabricante (içamento, escora na concretagem da capa) sai como nota, sem número (D-4545). Com etapas de montagem, cada planta traz os painéis que
sobem nela, e os já montados só no contorno (D-4544).
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field

from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

from estructo import criterios as cr
from estructo.aplicacoes import laje_desenho as ld
from estructo.aplicacoes import montagem_pecas_desenho as mpd
from estructo.aplicacoes import painel_pi_montagem_desenho as ppm
from estructo.aplicacoes import peca_pre_moldada_desenho as pd
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes import trelicada_desenho as td
from estructo.desenho import documento as dd
from estructo.desenho.fonte_romans import largura_do_texto
from estructo.lajes import paineis_alveolares as lpa
from estructo.modelo import alveolares as al
from estructo.modelo import montagem_pecas as mp
from estructo.modelo import pavimento_tipo as pt
from estructo.modelo import pecas_alveolares as pal
from estructo.modelo import tabelas_alveolares as ta
from estructo.modelo.pecas_pre_moldadas import _nomes, _numero
from estructo.unidades import KN_POR_TF

APLICACAO = "montagem_alveolares"
N_PAINEL, N_MARCA = ppm.N_PAINEL, ppm.N_MARCA
NIVEIS = tuple((n, "Lado serrado, faixas no local e já montado" if n == pd.N_AUXILIAR else t) for n, t in ppm.NIVEIS if n not in (pd.N_ALCA, pd.N_PINO))
SERRADO_MM = 1.0                     # do lado serrado à linha tracejada, por dentro
TITULO_LIVRE_MM, TITULO_ANDA_MM = 0.5, 8     # folga do título do pilar às linhas; até onde ele anda para achá-la
PASSO_DO_TEXTO = 0.05                # m, da procura de lugar para a marca e para o nome da laje
NUMA_LINHA_MM = 7.5                  # o painel mais estreito que isto leva a marca e o peso na mesma linha
# (cabeçalho, segunda linha, largura mm)
COLUNAS = (("Painel", "", 14.0), ("Peças", "", 12.0), ("Seção", "", 22.0), ("Compr.", "cm", 14.0), ("Largura", "cm", 14.0), ("Altura", "cm", 13.0),
           ("Peso", "tf", 13.0), ("Armação", "", 22.0), ("Menor apoio", "cm", 23.0), ("Apoio pedido", "cm", 24.0), ("Situação", "", 28.0))


@dataclass
class DaPlanta:
    """O que os painéis de uma posição têm nas lajes e repetições de uma planta."""
    posicao: pal.PosicaoPainel
    apoios: list[float] = field(default_factory=list)                    # m, o menor de cada painel
    verificados: list[tuple] = field(default_factory=list)               # (nome da laje, motivo da laje inteira, `VerificacaoPainel` ou None)

    @property
    def situacao(self) -> str:
        if any(motivo or v.motivo for _l, motivo, v in self.verificados):
            return "NÃO VERIFICADO"
        return "atende" if all(v.ok for _l, _m, v in self.verificados) else "NÃO ATENDE"

    @property
    def apoio_pedido(self) -> float:
        return max((v.apoio_minimo for _l, _m, v in self.verificados if v is not None), default=0.0)


def documentos(edificio, criterios=(), posicoes=None) -> list[dd.DocumentoDesenho]:
    """`posicoes`: as do edifício, já verificadas (`pecas_alveolares.posicoes`); None: lidas agora."""
    posicoes, saida = pal.posicoes(edificio) if posicoes is None else posicoes, []
    for pav in edificio.pavimentos:
        lajes = mp.lajes_das_posicoes(posicoes, pav.id)
        if not lajes:
            continue

        def valor(chave, pav=pav):
            return cr.valor_efetivo(chave, criterios, edificio.norma, edificio=edificio.id, pavimento=pav.id).valor
        escala, titulos = int(str(valor("lajes_escala_planta")).split(":")[1]), bool(valor("lajes_titulos_forma"))
        saida += mpd.com_lajes(edificio, pav, lajes, escala, lambda p, etapas, n, pav=pav, titulos=titulos: documento(
            edificio, pav, posicoes, n, titulos, p, etapas))
    return saida


def documento(edificio, pavimento, posicoes: list, escala: int, titulos: bool, da_etapa: mp.LajesDaEtapa, etapas: mp.Etapas) -> dd.DocumentoDesenho:
    f = sd._Folha(escala)
    mm, objetos, rotulos = f.mm, f.objetos, []
    ld._forma(objetos, edificio, pavimento.id, mm, titulos, rotulos, da_etapa.fora)
    vez = da_etapa.repeticoes[0]
    marcas, por_nome = mp.marcas_das_lajes(posicoes, pavimento.id, vez), {p.nome: p for p in posicoes}
    lidas = [pt.ler(x, pavimento.id, vez) for x in pavimento.lajes if x.id in marcas]
    ppm._ja_montadas(f, lidas, da_etapa)
    lajes = [x for x in lidas if x.id in da_etapa.sobem]
    serrado = False
    for laje in lajes:
        for i, q in enumerate(laje.nervura.paineis):
            serrado |= _painel(f, laje, q, por_nome[marcas[laje.id][i]])
        for contorno in laje.nervura.faixas_moldadas:
            ppm._faixa(f, contorno)
        _nome(objetos, laje, mm)
    ld._deslocar_titulos_das_vigas(objetos, rotulos, [], escala, mm, (N_MARCA,))
    _afastar_titulos_dos_pilares(objetos, {p.nome for p in edificio.pilares}, mm)
    ppm._limpar_textos(objetos, mm)
    quantos = Counter(n for x in lajes for n in marcas[x.id].values())
    daqui = _da_planta(edificio, pavimento, posicoes, da_etapa)
    x0, y0, _x1, y1 = mpd.quadro_da_etapa(f, edificio, pavimento, da_etapa, titulos)
    y = td.quadro_simples(objetos, "Montagem dos painéis alveolares", COLUNAS, _linhas_do_quadro(daqui, quantos), x0, y0 - 8.0 * mm, mm)
    notas = [*mpd.notas_da_etapa(pavimento, da_etapa, etapas), *_notas(lajes, serrado), *ppm._repeticoes(pavimento.id, posicoes, quantos, da_etapa),
             *_atencoes(daqui)]
    for n, texto in enumerate(notas):
        td._txt(objetos, td.N_TABELA_TEXTO, texto, x0, y - (6.0 + ppm.NOTA_MM * n) * mm, ppm.TEXTO_MM, mm=mm)
    nome = mpd.titulo_da_etapa(objetos, pavimento, f"{pavimento.nome} - Montagem dos painéis alveolares", da_etapa, etapas, x0, y1, escala)
    doc = dd.DocumentoDesenho(tipo=pd.TIPO, nome=nome, escala=escala, niveis=[dd.NivelDesenho(n, t) for n, t in NIVEIS], objetos=list(objetos))
    doc.pasta, doc.pavimento_id = pd.PASTA, pavimento.id
    doc.aplicacao = {"tipo": APLICACAO, "escala": escala, "lajes": [x.id for x in lajes], "paineis": [d.posicao.nome for d in daqui],
                     "objetos": [o.id for o in doc.objetos]}
    return doc


def _da_planta(edificio, pavimento, posicoes: list, da_etapa: mp.LajesDaEtapa) -> list[DaPlanta]:
    """As posições das lajes que sobem, em todas as repetições da planta, na ordem da marca."""
    lidas: dict[tuple, tuple] = {}

    def apoio(vez: int, laje_id: str, i: int) -> float:
        """O da laje sem verificação, que não o traz."""
        if (vez, laje_id) not in lidas:
            laje = pt.ler(next(x for x in pavimento.lajes if x.id == laje_id), pavimento.id, vez)
            lidas[vez, laje_id] = laje.nervura, lpa._apoios(edificio, pavimento.id, laje, vez)
        n, vigas = lidas[vez, laje_id]
        return min(al.medidas(n.paineis[i], n.angulo, vigas).apoios)
    saida = []
    for p in posicoes:
        d = DaPlanta(p)
        for (pav_id, vez, laje_id, i), (nome, motivo, v) in zip(p.ocorrencias, p.verificacoes, strict=True):
            if pav_id == pavimento.id and vez in da_etapa.repeticoes and laje_id in da_etapa.sobem:
                d.apoios.append(v.apoio if v is not None else apoio(vez, laje_id, i))
                d.verificados.append((nome, motivo, v))
        if d.verificados:
            saida.append(d)
    return saida


def _painel(f, laje, q, posicao: pal.PosicaoPainel) -> bool:
    """Contorno, a linha do lado serrado e, no meio, a marca com o peso. Devolve se o painel é cortado no comprimento."""
    mm, n = f.mm, laje.nervura
    for anel in (q.contorno, *q.furos):
        f.prim(N_PAINEL, "Polilinha", list(anel), fechada=True)
    m = al.medidas(q, n.angulo)
    (xa, ya), (xb, yb) = m.eixo
    c = math.dist(*m.eixo)
    u = ((xb - xa) / c, (yb - ya) / c)

    def ponto(s, t):
        return xa + u[0] * s - u[1] * t, ya + u[1] * s + u[0] * t
    # a borda `corte_0` da seção é a de y menor no sistema do painel, à direita de quem olha ao longo dele
    lados = [t for serrado, t in ((q.corte_0 > 1e-3, -1.0), (q.corte_1 < n.painel.largura - 1e-3, 1.0)) if serrado]
    for lado in lados:
        t = lado * (m.largura / 2.0 - SERRADO_MM * mm)
        corte = LineString([ponto(0.0, t), ponto(c, t)]).intersection(Polygon(q.contorno, q.furos))
        for g in getattr(corte, "geoms", [corte]):
            if g.geom_type == "LineString" and g.length > 1e-6:
                td._tracejado(f.objetos, pd.N_AUXILIAR, g.coords[0], g.coords[-1], ppm.TRACO_MM * mm, ppm.VAZIO_MM * mm)
    giro = math.remainder(n.angulo, 180.0)
    giro = giro if giro > -90.0 + 1e-9 else 90.0
    a = math.radians(giro)
    peso = f"{_numero(posicao.peso / KN_POR_TF)} tf"
    linhas = ((posicao.nome, ppm.MARCA_MM, 0.6), (peso, ppm.PESO_MM, -0.9 - ppm.PESO_MM))
    if m.largura < NUMA_LINHA_MM * mm:
        linhas = ((f"{posicao.nome}  {peso}", ppm.PESO_MM, -ppm.PESO_MM / 2.0),)
    meia = max(largura_do_texto(x, h) for x, h, _dy in linhas) * mm / 2.0
    baixo, cima = linhas[-1][2] * mm, (linhas[0][2] + linhas[0][1]) * mm
    sentido = 1.0 if u[0] * math.cos(a) + u[1] * math.sin(a) > 0.0 else -1.0                # o texto pode correr contra o eixo do painel

    def caixa(s):
        return Polygon([ponto(s + x, sentido * y) for x, y in ((-meia, baixo), (meia, baixo), (meia, cima), (-meia, cima))])
    meio = ponto(_perto(c / 2.0, c, lambda s, dentro=Polygon(q.contorno, q.furos): dentro.contains(caixa(s))), 0.0)
    for texto, h, dy in linhas:
        td._txt(f.objetos, N_MARCA, texto, meio[0] - math.sin(a) * dy * mm, meio[1] + math.cos(a) * dy * mm, h, "c", giro, mm)
    return bool(lados)


def _perto(s0: float, c: float, serve) -> float:
    """O ponto do eixo de comprimento `c` mais perto de `s0` que `serve`; sem nenhum, o `s0`."""
    n = int(c / PASSO_DO_TEXTO)
    return next((s for s in sorted((s0 + k * PASSO_DO_TEXTO for k in range(-n, n + 1)), key=lambda s: abs(s - s0)) if 0.0 < s < c and serve(s)), s0)


def _nome(objetos, laje, mm: float) -> None:
    """O nome da laje no painel do meio, a um quarto dele ou no lugar livre de abertura e de marca mais perto daí."""
    n, texto = laje.nervura, f"h={_numero(laje.espessura * 100, 1).removesuffix(',0')}"
    q = n.paineis[len(n.paineis) // 2]
    (xa, ya), (xb, yb) = al.medidas(q, n.angulo).eixo
    c = math.dist((xa, ya), (xb, yb))
    marcas = [box(*td._caixa(o.anotacao, mm)) for o in objetos if o.nivel == N_MARCA]
    de_painel = unary_union([Polygon(x.contorno, x.furos).buffer(lpa.ENCOSTA, join_style=2) for x in n.paineis])
    meia = max(largura_do_texto(laje.nome, td.NOME_LAJE_MM), largura_do_texto(texto, td.H_LAJE_MM)) * mm / 2.0
    alto = (td.ENTRE_NOME_H_MM + td.NOME_LAJE_MM) * mm / 2.0

    def ponto(s):
        return xa + (xb - xa) * s / c, ya + (yb - ya) * s / c

    def livre(s) -> bool:
        x, y = ponto(s)
        caixa = box(x - meia, y - alto, x + meia, y + alto).buffer(TITULO_LIVRE_MM * mm)
        return de_painel.contains(caixa) and not any(caixa.intersects(m) for m in marcas)
    td._nome_horizontal(objetos, laje.nome, texto, ponto(_perto(0.27 * c, c, livre)), mm)


def _afastar_titulos_dos_pilares(objetos, nomes: set[str], mm: float) -> None:
    """O título do pilar que cai sobre uma linha ou outro texto anda o mínimo, à direita e para baixo, até ficar livre; sem lugar, não anda."""
    titulos = [o for o in objetos if o.anotacao is not None and o.nivel == ld.N_ROTULO and o.anotacao.texto in nomes]
    linhas = [LineString([*o.primitiva.pontos, *(o.primitiva.pontos[:1] if o.primitiva.fechada else ())]) for o in objetos
              if o.primitiva is not None and len(o.primitiva.pontos) > 1]
    linhas += [box(*td._caixa(o.anotacao, mm)) for o in objetos if o.anotacao is not None and o.anotacao.tipo == "Texto" and o not in titulos]
    arvore = STRtree(linhas)
    meios = range(2 * TITULO_ANDA_MM + 1)
    passos = sorted(((i / 2.0, j / 2.0) for i in meios for j in meios), key=lambda q: (math.hypot(*q), q))
    for o in titulos:
        x0, y0, x1, y1 = td._caixa(o.anotacao, mm)
        folga = TITULO_LIVRE_MM * mm
        livre = next(((dx * mm, -dy * mm) for dx, dy in passos if not len(arvore.query(
            box(x0 + dx * mm - folga, y0 - dy * mm - folga, x1 + dx * mm + folga, y1 - dy * mm + folga), predicate="intersects"))), (0.0, 0.0))
        o.anotacao.pontos = [(x + livre[0], y + livre[1]) for x, y in o.anotacao.pontos]


def _linhas_do_quadro(daqui: list[DaPlanta], quantos: Counter) -> list[tuple]:
    def cm(v, casas=0):
        return _numero(v * 100, casas)
    return [(p.nome, str(quantos[p.nome]), f"{p.secao.nome} {p.secao.fabricante}".strip(), cm(p.comprimento), cm(p.largura), cm(p.secao.altura),
             _numero(p.peso / KN_POR_TF), p.armacao, cm(min(d.apoios), 1), cm(d.apoio_pedido, 1) if d.apoio_pedido > 0.0 else "", d.situacao)
            for d in daqui for p in (d.posicao,) if quantos[p.nome]]


def _notas(lajes, serrado: bool) -> list[str]:
    """As da montagem; os itens são os da NBR 14861:2022."""
    capas = " e ".join(dict.fromkeys(_numero(x.nervura.capa * 100, 1) for x in lajes if x.nervura.capa > 0.0))
    notas = [f"O peso é o de cada peça{', sem a capa' if capas else ''}. Içar com as garras ou cintas do fabricante, nas distâncias da ponta que ele indicar.",
             "Apoiar o painel sobre almofada de elastômero ou argamassa, com o apoio do quadro ou mais.",
             "Nivelar os painéis: até 1 cm de desnível entre vizinhos de mesmo comprimento. Não encher o desnível com argamassa.",      # 9.1.7 b) e c)
             "Limpar, molhar e encher as juntas entre os painéis" + (" antes da capa" if capas else "") + ", e não carregar a laje durante a cura delas."]  # 9.1.5 a 9.1.7
    if capas:
        notas += [f"Capa de {capas} cm no local, depois da cura das juntas, com os alvéolos tamponados e o painel limpo e molhado.",           # 9.3.1 e 9.3.2
                  "Confirmar com o fabricante se o vão pede escora na concretagem da capa e a sobrecarga de construção que o painel aceita."]  # 7.1.5.2
    if capas and any(not x.nervura.capa > 0.0 for x in lajes):
        notas.append("Há laje sem capa neste piso: ver a espessura na planta de fôrmas.")
    if any((a := ta.armacao_da_tabela(x.nervura.tabela, x.nervura.armacao)) is not None and a.preenchido for x in lajes if x.nervura.tabela is not None):
        notas.append("Alvéolos preenchidos: concretar as pontas dos painéis com essa armação como na tabela do fabricante.")
    if serrado:
        notas.append("Linha tracejada junto da borda: lado serrado do painel; montar com ele desse lado.")
    if any(x.nervura.faixas_moldadas for x in lajes):
        notas.append("Faixa hachurada: concretada no local, com fôrma e escora próprias e a altura toda da laje.")
    return notas


def _atencoes(daqui: list[DaPlanta]) -> list[str]:
    """O que não se verifica, não atende ou tem apoio de menos, uma linha por motivo."""
    onde: dict[str, dict[str, None]] = {}
    for d in daqui:
        for laje, motivo, v in d.verificados:
            painel = f"{d.posicao.nome} na {laje}"
            if motivo:
                onde.setdefault(f"NÃO VERIFICADO, {motivo}", {})[laje] = None
                continue
            if v.motivo:
                onde.setdefault(f"NÃO VERIFICADO, {v.motivo}", {})[painel] = None
            elif not v.ok:
                onde.setdefault(f"NÃO ATENDE, {pal.texto_da_falta(v)}", {})[painel] = None
            if v.apoio_curto:
                onde.setdefault(pal.texto_do_apoio(v), {})[painel] = None
    return [f"ATENÇÃO, {_nomes(list(quem))}: {texto}." for texto, quem in onde.items()]
