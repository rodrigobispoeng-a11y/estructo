"""K.9b2 (D-114, D-115): a escada como carga nos apoios, até o K.3d. Sem Qt e sem solver.

O lance não entra no modelo de barras. Ele é lido como viga biapoiada em projeção horizontal, com carga uniforme (peso
próprio e cargas lançadas, do somatório, K.9b1): metade do total de cada caso vai a cada ponta. Cada ponta é uma linha
na largura do lance (perpendicular à linha de subida), na cota da ponta (pé: cota − desnível do pé; topo: cota −
desnível do topo). A linha vai à grelha cuja cota é a da ponta (planta ou nível auxiliar de qualquer planta e
ocorrência do edifício), onde a carga se reparte pelas barras perto dela como a carga linear na laje (K.4d, D-111):
sobre uma viga, às barras da viga; senão, às da laje. Ponta sem grelha na cota: aviso, a metade fica fora.
K.9b5 (D-116): na espinha de peixe e no balanço a linha da ponta é a largura da viga inclinada (a viga apoia nas pontas);
no balanço a carga fica excêntrica da viga e a torção dela chega à ponta como momento (metade × braço), com aviso.
S.8a (K.10d2): o balanço com pilar no Início e no Fim (`escadas.viga_inclinada`) sai daqui: a viga inclinada é barra do
pórtico entre os pilares (`portico.escadas_em_balanco`), com as cargas e a torção dela (`cargas`).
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
    braco_torcao: float = 0.0             # m (K.9b5, balanço): da viga ao meio da largura, + com a viga à esquerda
    direcao: tuple[float, float] = (1.0, 0.0)    # linha de subida, do pé ao topo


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
                if esc.viga_inclinada(edificio, escada, pav.id, inst.indice) is not None:
                    continue                 # S.8a: o balanço com pilares nas pontas é barra do pórtico, não ponta
                try:
                    q = esc.contorno(r)
                except (TypeError, ValueError, ZeroDivisionError, IndexError):
                    continue
                faixa = esc.faixa_da_viga(r)         # K.9b5: espinha e balanço apoiam pela viga inclinada
                if faixa is not None:
                    (x0, y0), (x1, y1) = r.pontos
                    ux, uy = esc.direcao(r)
                    def na_faixa(px, py):
                        return tuple((px - uy * t, py + ux * t) for t in faixa)
                    linhas = (na_faixa(x0, y0), na_faixa(x1, y1))
                else:
                    linhas = ((q[0], q[3]), (q[1], q[2]))
                for nome, linha, desnivel in (("pé", linhas[0], r.desnivel_inicio),
                                              ("topo", linhas[1], r.desnivel_fim)):
                    z = inst.cota - float(desnivel)
                    alvo = min(((abs(zg - z), (p, k, n)) for zg, p, k, n in grelhas if abs(zg - z) <= TOL_COTA),
                               default=(None, None))[1]
                    braco = sum(faixa) / 2 if faixa is not None and esc.tipo(r) == "Balanço" else 0.0
                    saida.append(PontaEscada(escada.id, r.nome, escada.revisao, pav.id, inst.indice, nome,
                                             (tuple(linha[0]), tuple(linha[1])), z, alvo, braco,
                                             tuple(esc.direcao(r))))
    return saida
