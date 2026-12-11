"""Q.9g2: os detalhes de armação das estacas dos blocos de um pavimento, pelo FundaCalc (D-254), para a prancha de
blocos. Estacas iguais (diâmetro, comprimento e carga) num detalhe só, com a quantidade delas («x3» do FundaCalc e a
quantidade na relação geral da folha).

Tipo e comprimento que o modelo ainda não tem: critérios `estacas_tipo` e `estacas_comprimento` (D-255, hipótese).
Carga: a admissível à compressão da estaca, se informada; sem ela, a do FundaCalc (Padm estrutural). Sem Qt.
"""
from __future__ import annotations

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


def documentos_por_armacao(edificio, pavimentos, criterios=(), escala: float = ESCALA) -> tuple[list, list[str]]:
    """10/12/2026 (OBRA-7, folha 002 da entrega: «ESTACAS Ø40», «Ø60A», «Ø60B»): as estacas dos blocos de todos os
    `pavimentos` num detalhe por ARMAÇÃO (diâmetro, tipo e as mesmas posições de aço do FundaCalc), não por
    comprimento: as de comprimentos diferentes ficam no mesmo detalhe, com o nível da ponta «VAR.» (o comprimento de
    cada uma vai na planta de locação). O detalhe é o da estaca mais comprida do grupo. Mais de uma armação no mesmo
    diâmetro: «Ø60A», «Ø60B»… Os documentos levam o `pavimento_id` do primeiro pavimento."""
    disponiveis = tuple(float(b) for b in _valor("bitolas_disponiveis", criterios, edificio))
    par = parametros(edificio, criterios)
    grupos: dict[tuple, list] = {}            # chave da armação → [(estaca, nomes)]
    avisos = []
    for pav in pavimentos:
        for est, nomes in estacas(edificio, pav, criterios):
            try:
                res, ra, _par = de.dimensionar(est, par, disponiveis)
                chave = (round(est.diametro, 4), est.tipo, tuple(de.pecas(res, ra, 1)))
            except (ValueError, KeyError, ZeroDivisionError) as erro:
                avisos.append(f"Estacas Ø{est.diametro * 100:g} L={est.comprimento:g} m: {erro}")
                continue
            grupos.setdefault(chave, []).append((est, nomes))
    por_diametro: dict[float, int] = {}
    for chave in grupos:
        por_diametro[chave[0]] = por_diametro.get(chave[0], 0) + 1
    letras: dict[float, int] = {}
    docs = []
    for chave in sorted(grupos, key=lambda c: (c[0], -len(sum((n for _e, n in grupos[c]), [])))):
        membros = grupos[chave]
        est = max((e for e, _n in membros), key=lambda e: e.comprimento)
        qtd = sum(len(n) for _e, n in membros)
        nome = f"Estacas Ø{est.diametro * 100:g}"
        if por_diametro[chave[0]] > 1:
            letras[chave[0]] = letras.get(chave[0], 0) + 1
            nome += chr(ord("A") + letras[chave[0]] - 1)
        variavel = len({round(e.comprimento, 3) for e, _n in membros}) > 1
        try:
            doc, _res, _ra = de.documento(est, qtd, nome, par=par, escala=escala, disponiveis=disponiveis,
                                          ponta=PONTA_VARIAVEL if variavel else None)
        except (ValueError, KeyError, ZeroDivisionError) as erro:
            avisos.append(f"{nome}: {erro}")
            continue
        doc.pavimento_id = pavimentos[0].id if pavimentos else ""
        doc.aplicacao["detalhe"] = MARCA
        docs.append(doc)
    return docs, avisos
