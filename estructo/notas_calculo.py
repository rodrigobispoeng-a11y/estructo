"""Notas de cálculo de rotina × avisos que pedem atenção nos relatórios (R.10, 24/12/2026). Sem Qt.

Pedido do Eng. Rodrigo (24/12/2026): otimizar a apresentação dos resultados. No edifício-exemplo as 27 vigas saíam «OK
com avisos» só porque o motor escreve, em quase toda viga, que adotou a armadura mínima, que desprezou a torção residual
e como tomou o αf da flecha. São escolhas normais do cálculo, já visíveis nas tabelas da página; misturadas com os avisos,
escondiam os poucos que pedem uma decisão (o furo que não dispensa a verificação, por exemplo).

A lista é fechada, de propósito: só sai dos avisos o texto que casa por inteiro com um dos padrões; qualquer outro
continua como aviso. Nada se perde: as notas aparecem resumidas no fim da página do elemento.
"""
from __future__ import annotations

import re

_N = r"-?\d+(?:[.,]\d+)?"
_ROTULO = r"(?:(?P<rotulo>[^:.;]{1,40}): )?"

MINIMA, TORCAO, FLECHA = "minima", "torcao", "flecha"
_PADROES = (
    (MINIMA, re.compile(_ROTULO + rf"As calculada \({_N} cm²\) menor que As,min \({_N} cm²\): adotada As,min\.?")),
    (TORCAO, re.compile(_ROTULO + rf"TSd = {_N} kN·m < {_N} % de TRd2 = {_N} kN·m: torção desprezada "
                        r"\(resíduo da torção de compatibilidade, 17\.5\.1\.2; D-1229\)\.?")),
    (FLECHA, re.compile(_ROTULO + rf"Flecha diferida com (?P<fonte>αf por (?:incremento|parcela)[^.;]*?): αf equivalente {_N}\.?")),
)
TITULOS = {MINIMA: "Armadura mínima adotada (As calculada menor que As,mín)",
           TORCAO: "Torção residual de compatibilidade desprezada (17.5.1.2)",
           FLECHA: "Flecha diferida"}


def separar(texto: str) -> tuple[list[tuple[str, str, str]], str]:
    """([(tipo, rótulo, complemento)] das notas de rotina, o resto do texto). O resto vazio: era só rotina."""
    notas, resto = [], str(texto or "")
    for tipo, padrao in _PADROES:
        def tirar(m, tipo=tipo):
            g = m.groupdict()
            notas.append((tipo, (g.get("rotulo") or "").strip(), (g.get("fonte") or "").strip()))
            return " "
        resto = padrao.sub(tirar, resto)
    return notas, re.sub(r"\s{2,}", " ", resto).strip()


def resumir(notas) -> list[str]:
    """Uma linha por tipo de nota (e por complemento), com os trechos em que ela vale: «Armadura mínima adotada (…):
    Vão 1, Vão 2, Apoio P3»."""
    grupos: dict[tuple[str, str], list[str]] = {}
    for tipo, rotulo, complemento in notas:
        onde = grupos.setdefault((tipo, complemento), [])
        rotulo = rotulo[:1].upper() + rotulo[1:]
        if rotulo and rotulo not in onde:
            onde.append(rotulo)
    ordem = list(TITULOS)
    saida = []
    for (tipo, complemento), onde in sorted(grupos.items(), key=lambda x: ordem.index(x[0][0])):
        titulo = TITULOS[tipo] + (f" com {complemento.replace(' como o TQS', '')}" if complemento else "")
        saida.append(titulo + (f": {', '.join(onde)}" if onde else ""))
    return saida


__all__ = ["separar", "resumir", "MINIMA", "TORCAO", "FLECHA"]
