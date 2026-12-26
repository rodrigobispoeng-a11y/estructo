"""Leitor de laudos de sondagem SPT do SapataCalc: reexporta a cópia única `estructo.fundacoes.sondagem`.

Revisão do código, item M2 (10/12/2026): a lógica fica num lugar só; aqui o bloco gravado no projeto se chama
'boring' (padrão de `validar_sondagem`).
"""

from estructo.fundacoes.sondagem import *  # noqa: F401,F403
from estructo.fundacoes.sondagem import validar_sondagem  # noqa: F401
