"""Q.9g2: os detalhes de armação das estacas dos blocos de um pavimento, pelo FundaCalc (D-254), para a prancha de
blocos. Estacas iguais (diâmetro, comprimento e carga) num detalhe só, com a quantidade delas («x3» do FundaCalc e a
quantidade na relação geral da folha).

Tipo e comprimento que o modelo ainda não tem: critérios `estacas_tipo` e `estacas_comprimento` (D-255, hipótese).
Carga: a admissível à compressão da estaca, se informada; sem ela, a do FundaCalc (Padm estrutural). Sem Qt.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from estructo.fundacoes.estacas import detalhe as de
from estructo.desenho.montagem import chave_natural


# 10/12/2026 (Eng. Rodrigo, OBRA-7): o detalhe das estacas dos blocos vai em 1:25 na folha da locação das estacas
# (`desenho.locacao_estacas`); o FundaCalc sozinho segue no padrão dele (1:50)
ESCALA = 25
MARCA = "estacas_dos_blocos"        # `aplicacao["detalhe"]`: o detalhe das estacas dos blocos (vai à locação)


def _valor(chave: str, criterios, edificio, elemento: str | None = None):
    from estructo import criterios as cr
    return cr.valor_efetivo(chave, criterios or (), getattr(edificio, "norma", "NBR 6118:2023"),
                            edificio=edificio.id, elemento=elemento).valor


def estacas(edificio, pavimento, criterios=()) -> list[tuple[de.Estaca, list[str]]]:
    """(estaca do detalhe, nomes «B1/E1» das estacas iguais), na ordem dos blocos."""
    grupos: dict[tuple, list[str]] = {}
    tipos: dict[tuple, de.Estaca] = {}
    for b in sorted(getattr(pavimento, "blocos", []) or [], key=lambda b: chave_natural(b.nome)):
        tipo = _valor("estacas_tipo", criterios, edificio, b.id)
        padrao = float(_valor("estacas_comprimento", criterios, edificio, b.id))
        for e in b.estacas:
            est = de.Estaca(float(e.diametro), float(e.comprimento or padrao), tipo, e.adm_compressao)
            chave = (round(est.diametro, 4), round(est.comprimento, 3), est.tipo, est.carga)
            tipos.setdefault(chave, est)
            grupos.setdefault(chave, []).append(f"{b.nome}/{e.id}")
    return [(tipos[k], grupos[k]) for k in grupos]


def documentos(edificio, pavimento, criterios=(), escala: float = ESCALA) -> tuple[list, list[str]]:
    """(documentos, avisos): um detalhe por grupo de estacas iguais, com o `pavimento_id` do pavimento."""
    lista = estacas(edificio, pavimento, criterios)
    diametros = [round(e.diametro, 4) for e, _ in lista]
    docs, avisos = [], []
    disponiveis = tuple(float(b) for b in _valor("bitolas_disponiveis", criterios, edificio))   # otimização, item 6
    for est, nomes in lista:
        nome = f"Estacas Ø{est.diametro * 100:g}"
        if diametros.count(round(est.diametro, 4)) > 1:
            nome += f" L={est.comprimento:g} m"
        try:
            doc, _res, _ra = de.documento(est, len(nomes), nome, escala=escala, disponiveis=disponiveis)
        except (ValueError, KeyError, ZeroDivisionError) as erro:
            avisos.append(f"{nome}: {erro}")
            continue
        doc.pavimento_id = pavimento.id
        doc.aplicacao["detalhe"] = MARCA
        docs.append(doc)
    return docs, avisos


PONTA_VARIAVEL = "VAR."


def parametros(edificio, criterios=()):
    """Os parâmetros do FundaCalc com o comprimento mínimo da gaiola do critério `estacas_armadura_comprimento_min`
    (D-1498): o maior entre ele e o da NBR 6122:2022, tabela 4, de cada tipo."""
    from estructo.fundacoes.estacas.fundacalc import parametros as pm
    par = pm.Parametros()
    minimo = float(_valor("estacas_armadura_comprimento_min", criterios, edificio))
    for tipo in par.tipos.values():
        if tipo.get("comp_arm_min", 0.0) > 0.0:
            tipo["comp_arm_min"] = max(tipo["comp_arm_min"], minimo)
    return par


LETRAS_POR_LINHA = 46                # das estacas embaixo do título, para não sair da largura do detalhe


def lista_das_estacas(numeros) -> tuple[str, ...]:
    """«E1 A E4, E7», com os números da planta de locação, em linhas de até `LETRAS_POR_LINHA`."""
    faixas: list[list[int]] = []
    for n in sorted(numeros):
        if faixas and n == faixas[-1][1] + 1:
            faixas[-1][1] = n
        else:
            faixas.append([n, n])
    linhas = [""]
    for k, (a, b) in enumerate(faixas):
        texto = (f"E{a}" if a == b else f"E{a}, E{b}" if b == a + 1 else f"E{a} A E{b}") + ("," if k < len(faixas) - 1 else "")
        if linhas[-1] and len(linhas[-1]) + 1 + len(texto) > LETRAS_POR_LINHA:
            linhas.append("")
        linhas[-1] = f"{linhas[-1]} {texto}".strip()
    return tuple(linhas)


@dataclass
class _Armacao:
    """As estacas de um detalhe. `ra` None: nenhum arranjo de barras atende."""
    diametro: float                      # m
    res: object                          # da estaca mais comprida
    ra: object
    par: object
    numeros: list[int]                   # os da planta de locação
    comprimentos: set[float]


def _pelo_fundacalc(edificio, bloco, criterios, par, disponiveis, memoria: dict):
    """[(índice, res, ra, par)] das estacas do bloco pela carga admissível, e os avisos."""
    tipo, padrao = _valor("estacas_tipo", criterios, edificio, bloco.id), float(_valor("estacas_comprimento", criterios, edificio, bloco.id))
    saida, avisos = [], []
    for i, e in enumerate(bloco.estacas):
        est = de.Estaca(float(e.diametro), float(e.comprimento or padrao), tipo, e.adm_compressao)
        chave = (round(est.diametro, 4), round(est.comprimento, 3), est.tipo, est.carga)
        if chave not in memoria:
            try:
                memoria[chave] = de.dimensionar(est, par, disponiveis)
            except (ValueError, KeyError, ZeroDivisionError) as erro:
                memoria[chave] = None
                avisos.append(f"Estacas Ø{est.diametro * 100:g} L={est.comprimento:g} m: {erro}")
        if memoria[chave] is not None:
            saida.append((i, *memoria[chave]))
    return saida, avisos


def _pelo_conjunto(conjunto, bloco):
    """[(índice, res, ra ou None, par)] com a armadura da interação solo-estrutura."""
    res, par = conjunto.estaca_calculada(bloco.id)
    armaduras = [conjunto.armadura(bloco.id, i) for i in range(len(bloco.estacas))]
    return [(i, res, a.resultado if a.adotada is not None else None, par) for i, a in enumerate(armaduras)]


def _encurtadas(edificio, bloco, criterios, conjunto) -> list[str]:
    """O aviso da estaca que para na rocha sã, mais curta que a do modelo, que é a da planta de locação e da tabela «FUNDAÇÃO»."""
    from estructo.unidades import formatar_numero as n
    padrao = float(_valor("estacas_comprimento", criterios, edificio, bloco.id))
    comp = conjunto.estaca_calculada(bloco.id)[0].geometria.comprimento
    pedido = max(float(e.comprimento or padrao) for e in bloco.estacas)
    return [] if comp > pedido - 0.01 else [
        f"{bloco.nome}: as estacas param na rocha sã, com {n(comp, 2)} m no detalhe; a planta de locação e a tabela «FUNDAÇÃO» têm {n(pedido, 2)} m: "
        "corrija o comprimento no bloco"]


def documentos_por_armacao(edificio, pavimentos, criterios=(), escala: float = ESCALA, conjunto=None) -> tuple[list, list[str]]:
    """10/12/2026 (OBRA-7, folha 002 da entrega: «ESTACAS Ø40», «Ø60A», «Ø60B»): as estacas dos blocos de todos os
    `pavimentos` num detalhe por ARMAÇÃO (diâmetro, tipo e as mesmas posições de aço do FundaCalc), não por
    comprimento: as de comprimentos diferentes ficam no mesmo detalhe, com o nível da ponta «VAR.» (o comprimento de
    cada uma vai na planta de locação). O detalhe é o da estaca mais comprida do grupo. Mais de uma armação no mesmo
    diâmetro: «Ø60A», «Ø60B»…, com a letra no título e as estacas de cada uma pelos números da locação. Os documentos levam o
    `pavimento_id` do primeiro pavimento.

    SE.8b: `conjunto` (`interacao.modelo_conjunto.ModeloConjunto`), quando a fundação está agregada ao pórtico: os blocos dele saem com a
    armadura do fuste pelos esforços da interação, estaca por estaca; os que ficaram fora, pela carga admissível, com aviso. Estaca que
    nenhum arranjo de barras atende: só a seção, com a tarja «IMPOSSÍVEL DIMENSIONAR»."""
    from estructo.aplicacoes import impossivel_dimensionar as imp
    from estructo.desenho.locacao_estacas import numeros_das_estacas
    disponiveis = tuple(float(b) for b in _valor("bitolas_disponiveis", criterios, edificio))
    par, numeros = parametros(edificio, criterios), numeros_das_estacas(edificio)
    dentro = {e.id for e in conjunto.elementos} if conjunto is not None else set()
    grupos: dict[tuple, _Armacao] = {}
    avisos, memoria = [], {}
    for b in (b for pav in pavimentos for b in sorted(getattr(pav, "blocos", []) or [], key=lambda b: chave_natural(b.nome)) if b.estacas):
        estacas_, novos, motivo = None, [], "fora da interação solo-estrutura" if conjunto is not None else ""
        if b.id in dentro:
            try:
                estacas_, novos = _pelo_conjunto(conjunto, b), _encurtadas(edificio, b, criterios, conjunto)
            except (ValueError, KeyError, ZeroDivisionError, IndexError) as erro:
                motivo = f"sem a armadura da interação solo-estrutura ({erro})"
        if estacas_ is None:
            estacas_, novos = _pelo_fundacalc(edificio, b, criterios, par, disponiveis, memoria)
            if motivo:
                novos.append(f"{b.nome}: {motivo}; estacas armadas pela carga admissível")
        avisos += novos
        for i, res, ra, p in estacas_:
            d, comp = res.estaca.dimensao_cm / 100.0, res.geometria.comprimento
            g = grupos.setdefault((round(d, 4), res.estaca.tipo, None if ra is None else tuple(de.pecas(res, ra, 1))),
                                  _Armacao(d, res, ra, p, [], set()))
            if comp > g.res.geometria.comprimento:
                g.res, g.ra, g.par = res, ra, p
            g.numeros.append(numeros[(b.id, i)])
            g.comprimentos.add(round(comp, 3))
    docs, letras = [], {}
    quantas = Counter(round(g.diametro, 4) for g in grupos.values())
    for g in sorted(grupos.values(), key=lambda g: (g.diametro, g.ra is None, -len(g.numeros))):
        d, letra, quais = round(g.diametro, 4), "", ()
        if quantas[d] > 1:
            letra = _letra(letras.setdefault(d, 0))
            letras[d] += 1
            quais = lista_das_estacas(g.numeros)
        nome = f"Estacas Ø{g.diametro * 100:g}{letra}"
        if g.ra is None:
            motivo = "nenhum arranjo de barras atende aos esforços da interação solo-estrutura"
            avisos.append(f"{nome}: impossível dimensionar ({motivo}): {' '.join(lista_das_estacas(g.numeros)).replace(' A ', ' a ')}")
            doc = imp.de_estacas(g.diametro, letra, (f"x{len(g.numeros)}", *lista_das_estacas(g.numeros)), motivo)
        else:
            try:
                doc = de.documento_de_resultado(g.res, g.ra, g.par, len(g.numeros), nome, escala, ponta=PONTA_VARIAVEL if len(g.comprimentos) > 1 else None,
                                                letra=letra, quais=quais)
            except (ValueError, KeyError, ZeroDivisionError) as erro:
                avisos.append(f"{nome}: {erro}")
                continue
        doc.pavimento_id = pavimentos[0].id if pavimentos else ""
        doc.aplicacao["detalhe"] = MARCA
        doc.aplicacao["numeros"] = sorted(g.numeros)
        docs.append(doc)
    return docs, avisos


def _letra(k: int) -> str:
    """A, B… Z, AA, AB…"""
    return (chr(ord("A") + k // 26 - 1) if k >= 26 else "") + chr(ord("A") + k % 26)
