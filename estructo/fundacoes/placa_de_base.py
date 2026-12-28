"""MET.20l: a placa de base do pilar metálico, com os chumbadores, nos dados do detalhe da sapata e do bloco (D-3552). Quem a lê do modelo é
`modelo.placas_de_base`; quem a desenha, `aplicacoes.pilar_de_aco_desenho`. Sem Qt."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, replace


ARRUELA = 0.0095                              # m, a espessura da arruela e da chapa da ponta, como no 3D (`geometria.pecas_de_aco`)


@dataclass(frozen=True)
class Placa:
    """Na planta, em m; as outras medidas em mm."""
    contorno: tuple[tuple[float, float], ...]
    chumbadores: tuple[tuple[float, float], ...]
    espessura: float
    graute: float
    diametro: float
    bitola: str
    embutimento: float
    ponta: float                                             # do concreto à ponta de cima do chumbador
    tipo: str
    raio: float = 0.0                                        # do gancho, no eixo da barra

    def levar(self, ponto) -> Placa:
        """Em outros eixos."""
        return replace(self, contorno=tuple(tuple(ponto(q)) for q in self.contorno), chumbadores=tuple(tuple(ponto(q)) for q in self.chumbadores))

    @property
    def medidas(self) -> tuple[float, float]:
        """mm, os lados da chapa."""
        c = self.contorno
        lados = sorted((math.dist(a, b) for a, b in zip(c, c[1:] + c[:1])), reverse=True)
        (ux, uy) = max(((b[0] - a[0], b[1] - a[1]) for a, b in zip(c, c[1:] + c[:1])), key=lambda d: math.hypot(*d))
        ux, uy = ux / lados[0], uy / lados[0]
        u, v = [x * ux + y * uy for x, y in c], [y * ux - x * uy for x, y in c]
        return 1000 * (max(u) - min(u)), 1000 * (max(v) - min(v))


def para_dict(p: Placa) -> dict:
    return {**asdict(p), "contorno": [list(q) for q in p.contorno], "chumbadores": [list(q) for q in p.chumbadores]}


def de_dict(d: dict) -> Placa:
    pontos = lambda v: tuple((float(x), float(y)) for x, y in v)  # noqa: E731
    return Placa(**{**d, "contorno": pontos(d["contorno"]), "chumbadores": pontos(d["chumbadores"])})
