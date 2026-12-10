"""Leitor de laudos de sondagem SPT do motor da cortina: reexporta a cópia única `estructo.fundacoes.sondagem`.

Revisão do código, item M2 (10/12/2026): antes era uma cópia de 1.300 linhas do leitor do SapataCalc, igual a
menos do nome do bloco nas mensagens. Aqui o bloco gravado no projeto se chama `sondagem.furo`, por isso as
mensagens de `validar_sondagem` começam com 'furo'.
"""

from estructo.fundacoes import sondagem as _comum
from estructo.fundacoes.sondagem import *  # noqa: F401,F403


def validar_sondagem(d) -> dict:
    """`estructo.fundacoes.sondagem.validar_sondagem` com as mensagens do bloco 'furo'."""
    return _comum.validar_sondagem(d, bloco="furo")
