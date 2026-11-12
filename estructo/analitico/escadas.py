"""K.9b2 (D-114, D-115): a escada como carga nos apoios, até o K.3d. Sem Qt e sem solver.

O lance não entra no modelo de barras. Ele é lido como viga biapoiada em projeção horizontal, com carga uniforme (peso
próprio e cargas lançadas, do somatório, K.9b1): metade do total de cada caso vai a cada ponta. Cada ponta é uma linha
na largura do lance (perpendicular à linha de subida), na cota da ponta (pé: cota − desnível do pé; topo: cota −
desnível do topo). A linha vai à grelha cuja cota é a da ponta (planta ou nível auxiliar de qualquer planta e
ocorrência do edifício), onde a carga se reparte pelas barras perto dela como a carga linear na laje (K.4d, D-111):
sobre uma viga, às barras da viga; senão, às da laje. Ponta sem grelha na cota: aviso, a metade fica fora.
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.modelo import desnivel_do_nivel
from estructo.modelo import escadas as esc
from estructo.modelo import pavimento_tipo as pt

TOL_COTA = 1e-3           # m: a ponta está na cota da grelha


@dataclass(frozen=True)
class PontaEscada:
    escada_id: str
    nome: str
    revisao: int
    pavimento_id: str     # planta da escada
    ocorrencia: int       # ocorrência da planta da escada
    ponta: str            # "pé" ou "topo"
    pontos: tuple[tuple[float, float], tuple[float, float]]   # linha na largura do lance, m
    z: float              # cota da ponta, m
    grelha: tuple[str, int, int] | None    # (planta, ocorrência, nível) da grelha na cota da ponta


def _grelhas(edificio) -> list[tuple[float, str, int, int]]:
    """(cota, planta, ocorrência, nível) de todas as grelhas do edifício: a de cada ocorrência e a de cada nível
    auxiliar da planta."""
    pavs = {p.id: p for p in edificio.pavimentos}
    saida = []
    for inst in edificio.instancias():
        pav = pavs[inst.pavimento_id]
        niveis = [0] + [n.numero for n in pav.niveis_auxiliares if isinstance(n.numero, int) and n.numero > 0]
        saida += [(inst.cota - desnivel_do_nivel(pav, n), pav.id, inst.indice, n) for n in niveis]
    return saida


def pontas(edificio) -> list[PontaEscada]:
    """As duas pontas de cada escada de cada ocorrência, com a grelha da cota de cada uma (ou None)."""
    grelhas = _grelhas(edificio)
    saida = []
    for pav in edificio.pavimentos:
        for escada in getattr(pav, "escadas", ()):
            for inst in edificio.instancias_de(pav.id):
                r = pt.ler(escada, pav.id, inst.indice)
                try:
                    q = esc.contorno(r)
                except (TypeError, ValueError, ZeroDivisionError, IndexError):
                    continue
                for nome, linha, desnivel in (("pé", (q[0], q[3]), r.desnivel_inicio),
                                              ("topo", (q[1], q[2]), r.desnivel_fim)):
                    z = inst.cota - float(desnivel)
                    alvo = min(((abs(zg - z), (p, k, n)) for zg, p, k, n in grelhas if abs(zg - z) <= TOL_COTA),
                               default=(None, None))[1]
                    saida.append(PontaEscada(escada.id, r.nome, escada.revisao, pav.id, inst.indice, nome,
                                             (tuple(linha[0]), tuple(linha[1])), z, alvo))
    return saida
