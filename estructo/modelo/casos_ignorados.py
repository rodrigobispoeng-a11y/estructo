"""Os casos da conferência do modelo de aço que o projetista aceitou (AS.1). Sem Qt.

O caso se reconhece pelo tipo, pelas peças e pelo lugar em relação a elas: mover a estrutura inteira não o traz de volta, mas mudar uma peça
em relação à outra, ou piorar a medida, traz. A conferência é de `aco.conferencia_modelo`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.modelo.elementos import _novo_id

PIORA = 1.0                      # mm a mais que o aceito
MUDOU = 50.0                     # mm entre o ponto do caso e a referência de cada peça


@dataclass
class CasoIgnorado:
    tipo: str = ""
    pecas: list[str] = field(default_factory=list)           # ids, em ordem
    lugares: list[list[float]] = field(default_factory=list)         # mm, por lugar: quanto passava do limite e a distância à referência de cada peça
    id: str = field(default_factory=_novo_id)

    def vale(self, caso) -> bool:
        """`caso`: de `aco.conferencia_modelo`."""
        if self.tipo != caso.tipo or set(self.pecas) != set(caso.pecas):
            return False
        ordem = [self.pecas.index(i) + 1 for i in caso.pecas]        # os ids trocados na cópia do edifício mudam a ordem
        livres = list(self.lugares)
        for medida, *lugar in caso.todos:                            # cada lugar de agora precisa de um aceito só dele
            perto = [x for x in livres if medida <= x[0] + PIORA and all(abs(x[k] - d) <= MUDOU for k, d in zip(ordem, lugar))]
            if not perto:
                return False
            livres.remove(min(perto, key=lambda x: sum(abs(x[k] - d) for k, d in zip(ordem, lugar))))
        return True


def construir_caso_ignorado(dados: dict, construir) -> CasoIgnorado:
    return construir(CasoIgnorado, dados, "caso ignorado")


def validar_casos_ignorados(casos) -> list[str]:
    def numero(x) -> bool:
        return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)
    return ["caso ignorado da conferência do aço com dados inválidos." for x in casos
            if not (isinstance(x.tipo, str) and x.tipo and x.pecas and all(isinstance(i, str) for i in x.pecas) and x.lugares
                    and all(isinstance(q, list) and len(q) == len(x.pecas) + 1 and all(map(numero, q)) for q in x.lugares))]
