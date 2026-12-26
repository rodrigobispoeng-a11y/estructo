"""Fatia 4 da frente de cargas (22/11/2026, D-469): fatores de redução ψ0, ψ1 e ψ2 das ações variáveis por caso.

Valores da NBR 6118:2023, tabela 11.2 (cargas acidentais de edifícios), as mesmas três linhas que a NBR 8681:2003
(tabela 6) traz para as cargas acidentais de edifícios. Só os números (ψ0, ψ1, ψ2) e um rótulo nosso de cada linha;
o texto da norma não é reproduzido. O padrão do caso do usuário é o mesmo ψ dos critérios do projeto
(`psi0_variavel` etc.), para que um caso novo não mude nada até o usuário escolher outra linha.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CategoriaPsi:
    codigo: str
    rotulo: str
    psi: tuple[float, float, float]          # (ψ0, ψ1, ψ2)


FONTE = "NBR 6118:2023, tabela 11.2"
CATEGORIAS_PSI = (
    CategoriaPsi("RES", "Edifício sem predominância de equipamentos fixos nem de elevada concentração de pessoas "
                        "(residencial)", (0.5, 0.4, 0.3)),
    CategoriaPsi("COM", "Edifício com predominância de equipamentos fixos ou de elevada concentração de pessoas "
                        "(comercial, escritórios, público)", (0.7, 0.6, 0.4)),
    CategoriaPsi("BIB", "Bibliotecas, arquivos, oficinas e garagens", (0.8, 0.7, 0.6)),
)
POR_CODIGO = {c.codigo: c for c in CATEGORIAS_PSI}


def problema(psi) -> str:
    """'' se (ψ0, ψ1, ψ2) é válido: três números entre 0 e 1 com ψ2 ≤ ψ1 ≤ ψ0 (as reduções crescem do ψ0 ao ψ2)."""
    if not (isinstance(psi, (tuple, list)) and len(psi) == 3 and
            all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in psi)):
        return "ψ inválido (três números)"
    p0, p1, p2 = (float(v) for v in psi)
    if not all(0.0 <= v <= 1.0 for v in (p0, p1, p2)):
        return "ψ fora de 0 a 1"
    if not p2 <= p1 <= p0:
        return "ψ fora de ordem (ψ2 ≤ ψ1 ≤ ψ0)"
    return ""
