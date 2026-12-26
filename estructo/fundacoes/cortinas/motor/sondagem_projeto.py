"""Do furo ao trecho: camadas propostas, correlações como sugestão e gravação no projeto (item 8.57).

Fluxo: `propor` monta as linhas da conferência a partir do furo; o usuário edita; `aplicar` grava solos,
perfil e NA do trecho e guarda em `segment['sondagem']` o furo e a proposta original. `marcas` compara o
projeto atual com a proposta: valor igual ao proposto na mesma camada é "correlação: <fonte>"; o resto é
"informado". Assim uma edição posterior na tabela de solos deixa de ser marcada como correlação, sem
estado a mais para manter.

Argilas (D-190): Su = 10·N é resistência NÃO drenada, de curto prazo. Numa contenção permanente, usada como
c com φ = 0, ela reduz muito o empuxo ativo. Por isso a hipótese conservadora: φ' e c' ficam vazios, para
informar, com o Su ao lado como referência; `su_argilas=True` é a escolha explícita do usuário, marcada como
não drenada.

Profundidades: `topo_em` é a profundidade, no furo, do topo do terreno contido (boca do furo = 0). Negativa:
o topo está acima da boca, e esse trecho sai como camada sem dados, a informar."""
from __future__ import annotations

import math

from .sondagem import validar_sondagem

CAMPOS = ("gamma", "gamma_sat", "phi", "c", "E")


def validar_bloco(b, w: str = "") -> None:
    """Falha fechada do bloco `segment['sondagem']`."""
    if not isinstance(b, dict) or {"furo", "topo_em", "arquivo", "z_na", "linhas"} - set(b):
        raise ValueError(f"{w}sondagem: faltam dados do bloco.")
    validar_sondagem(b["furo"])
    for nome in ("topo_em", "z_na"):
        v = b[nome]
        if v is None and nome == "z_na":
            continue
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            raise ValueError(f"{w}sondagem: {nome} deve ser um número finito.")
    if not isinstance(b["arquivo"], str) or not isinstance(b["linhas"], list) or len(b["linhas"]) > 51:
        raise ValueError(f"{w}sondagem: arquivo em texto e até 51 linhas.")
    for k in b["linhas"]:
        if not isinstance(k, dict) or not isinstance(k.get("fontes"), dict):
            raise ValueError(f"{w}sondagem: linha inválida.")
        for c in ("de", "ate"):
            if isinstance(k.get(c), bool) or not isinstance(k.get(c), (int, float)):
                raise ValueError(f"{w}sondagem: {c} deve ser um número finito.")
        for c in ("de", "ate", "n", "su", *CAMPOS):
            v = k.get(c)
            if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)):
                raise ValueError(f"{w}sondagem: {c} deve ser um número finito.")


