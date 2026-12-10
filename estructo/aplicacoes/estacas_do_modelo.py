"""Q.9g2: os detalhes de armação das estacas dos blocos de um pavimento, pelo FundaCalc (D-254), para a prancha de
blocos. Estacas iguais (diâmetro, comprimento e carga) num detalhe só, com a quantidade delas («x3» do FundaCalc e a
quantidade na relação geral da folha).

Tipo e comprimento que o modelo ainda não tem: critérios `estacas_tipo` e `estacas_comprimento` (D-255, hipótese).
Carga: a admissível à compressão da estaca, se informada; sem ela, a do FundaCalc (Padm estrutural). Sem Qt.
"""
from __future__ import annotations

from estructo.fundacoes.estacas import detalhe as de
from estructo.desenho.montagem import chave_natural


# 10/12/2026 (Eng. Rodrigo, BOTANIQUE): o detalhe das estacas dos blocos vai em 1:25 na folha da locação das estacas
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
